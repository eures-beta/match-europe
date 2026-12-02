"""Authenticated employer imports. Account ownership and CSRF are enforced server-side."""

from eures_beta.observability.runtime import stage, timed_stage
import json
import math
import os
import time
import threading
import secrets
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction, connection
from django.http import (
    JsonResponse,
)
from django.utils import timezone
from django.views.decorators.cache import never_cache

from eures_beta.employers.models import JobOffer
from eures_beta.employers.employer_ownership import accessible_offers, identity
from eures_beta.www.employer.forms import EmployerContactForm
from eures_beta.www.employer.access import employer_required
from eures_beta.employers.offer_ingestion import (
    ImportFailure,
    empty_data,
    read_pdf,
    read_url,
    parse_pdf_text,
)

ROOT = Path(__file__).resolve().parents[2]
lock = threading.Lock()
last_geocode = 0.0


def failure(code, status=400):
    return JsonResponse({'error': code}, status=status)


def body(request):
    if len(request.body) > 100000:
        raise ImportFailure('invalid_data')
    try:
        value = json.loads(request.body)
    except (ValueError, UnicodeError):
        raise ImportFailure('invalid_data') from None
    if not isinstance(value, dict):
        raise ImportFailure('invalid_data')
    return value


@never_cache
@employer_required
def read_source(request):
    return read_source_response(request)


def read_source_response(request):
    if request.method != 'POST':
        return failure('method', 405)
    if request.POST.get('agreement') != 'true':
        return failure('agreement_required')
    try:
        from eures_beta.employers.offer_structuring import (
            enabled as albert_enabled,
            prepare as albert_prepare,
        )

        use_albert = albert_enabled()
        url = request.POST.get('url', '').strip()
        kind = request.POST.get('kind', 'url')
        if kind == 'pdf':
            uploads = request.FILES.getlist('document')
            if not uploads:
                raise ImportFailure('missing')
            if (
                len(uploads) > 8
                or sum(upload.size for upload in uploads) > 10 * 1024 * 1024
            ):
                raise ImportFailure('large')
            if len(uploads) > 1 and any(
                not upload.name.lower().endswith(('.png', '.jpg', '.jpeg'))
                for upload in uploads
            ):
                raise ImportFailure('invalid')
            reader_options = {'include_text': True} if use_albert else {}
            documents = (
                [
                    read_pdf(upload, split_sections=False, **reader_options)
                    for upload in uploads
                ]
                if len(uploads) > 1
                else [read_pdf(uploads[0], **reader_options)]
            )
            source_text = '\n'.join(
                document.pop('_sourceText', '') for document in documents
            )
            data = documents[0]
            if len(documents) > 1:
                combined = '\n'.join(document['description'] for document in documents)
                if len(combined) > 16000:
                    raise ImportFailure('large')
                data = parse_pdf_text(combined)
                data['extraction'] = 'document_ocr'
                data['extractionWarnings'].append({'field': 'ocr', 'values': []})
            final = ''
        elif kind == 'url':
            data, final = read_url(url)
        elif kind == 'manual':
            text = request.POST.get('text', '').strip()
            if not text or len(text) > 16000:
                raise ImportFailure('invalid_data')
            data = empty_data()
            data['description'] = text
            data['extraction'] = 'manual'
            source_text = text
            final = ''
        else:
            raise ImportFailure('invalid_data')
        if use_albert and kind in ('pdf', 'manual'):
            if not source_text.strip() or len(source_text) > 16000:
                raise ImportFailure('large')
            data = albert_prepare(source_text)
        token = secrets.token_urlsafe(24)
        request.session['pending_offer_source'] = {
            'owner_id': request.user.pk,
            'kind': kind,
            'token': token,
            'url': url,
            'final': final,
            'data': data,
            'at': time.time(),
        }
        return JsonResponse(
            {
                'token': token,
                'data': data,
                'kind': kind,
                'source': final,
                'stage': 'review',
                'contact': {},
            }
        )
    except ImportFailure as exc:
        return failure(exc.code)


def clean_contact(value):
    if not isinstance(value, dict):
        raise ImportFailure('invalid_contact')
    form = EmployerContactForm(value)
    if not form.is_valid():
        raise ImportFailure('invalid_contact')
    return form.cleaned_data


@never_cache
@employer_required
def imports(request, id=None):
    return import_response(request, id=id)


def import_response(request, id=None, *, adviser_setup=None):
    if request.method == 'GET':
        if not request.session.session_key:
            return failure('not_found', 404) if id else JsonResponse({'drafts': []})
        qs = accessible_offers(request)
        if id:
            obj = qs.filter(pk=id).first()
            if not obj:
                return failure('not_found', 404)
            return JsonResponse(serialize(obj))
        return JsonResponse(
            {
                'drafts': [
                    {
                        'id': str(x.id),
                        'title': x.data.get('title', ''),
                        'updated': x.updated.isoformat(),
                        'synced': bool(x.synced_at),
                    }
                    for x in qs.order_by('-updated')[:30]
                ]
            }
        )
    if request.method != 'POST':
        return failure('method', 405)
    try:
        if not request.session.session_key:
            request.session.create()
        if id:
            obj = accessible_offers(request).filter(pk=id).first()
            if not obj:
                return failure('not_found', 404)
            payload = body(request)
            return update(request, obj, payload)
        person = request.user if adviser_setup else identity(request)
        email = person.email
        try:
            validate_email(email)
        except ValidationError:
            raise ImportFailure('invalid_email') from None
        if len(email) > 254 or request.POST.get('agreement') != 'true':
            raise ImportFailure('agreement_required')
        if (
            JobOffer.objects.filter(
                **({'adviser': person} if adviser_setup else {'employer': person})
            ).count()
            >= 30
        ):
            raise ImportFailure('limit')
        try:
            submitted_contact = json.loads(request.POST.get('contact', '{}'))
            if isinstance(submitted_contact, dict):
                submitted_contact['email'] = (
                    adviser_setup['email'] if adviser_setup else person.email
                )
            contact = clean_contact(submitted_contact)
        except (ValueError, TypeError):
            raise ImportFailure('invalid_contact') from None
        kind = request.POST.get('kind')
        source = ''
        if kind == 'url':
            source = request.POST.get('url', '').strip()
            pending = request.session.get('pending_offer_source', {})
            if (
                pending.get('owner_id') != person.pk
                or pending.get('kind', 'url') != 'url'
                or pending.get('token') != request.POST.get('sourceToken')
                or pending.get('url') != source
                or time.time() - pending.get('at', 0) > 900
            ):
                raise ImportFailure('unreadable_url')
            data = pending['data']
            source = pending['final']
        elif kind == 'pdf':
            pending = request.session.get('pending_offer_source', {})
            if (
                pending.get('owner_id') != person.pk
                or pending.get('kind') != 'pdf'
                or pending.get('token') != request.POST.get('sourceToken')
                or time.time() - pending.get('at', 0) > 900
            ):
                raise ImportFailure('unreadable')
            data = pending['data']
        elif kind == 'manual':
            text = request.POST.get('text', '').strip()
            if not text or len(text) > 16000:
                raise ImportFailure('invalid_data')
            pending = request.session.get('pending_offer_source', {})
            if (
                pending.get('kind') == 'manual'
                and pending.get('owner_id') == person.pk
                and pending.get('token') == request.POST.get('sourceToken')
                and time.time() - pending.get('at', 0) <= 900
            ):
                data = pending['data']
            else:
                data = empty_data()
                data['description'] = text
                data['extraction'] = 'manual'
        else:
            raise ImportFailure('invalid_data')
        if 'data' in request.POST:
            try:
                corrected = json.loads(request.POST['data'])
            except (ValueError, TypeError):
                raise ImportFailure('invalid_data') from None
            cleaned = clean_data(corrected)
            for key in ('extraction', 'extractionWarnings'):
                if key in data:
                    cleaned[key] = data[key]
            data = cleaned
        # Reading evidence is temporary even when a client saves without sending
        # corrected fields. Never copy the complete source into the durable offer.
        data = {
            key: value
            for key, value in data.items()
            if key
            not in (
                'extractionSource',
                'extractionEvidence',
                'occupationQuery',
                'extractionFailure',
            )
        }
        with stage('import_save'), transaction.atomic():
            obj = JobOffer(
                employer=person,
                session_key='',
                contact=contact,
                preparation_agreed_at=timezone.now(),
                source_kind=kind,
                source_url=source,
                data=data,
            )
            if adviser_setup:
                from eures_beta.employers.adviser_deposit import create, confirm
                from eures_beta.www.adviser.offer_forms import PhoneConfirmationForm

                form = PhoneConfirmationForm(request.POST)
                if not form.is_valid():
                    return failure('phone_confirmation_required')
                try:
                    confirm(obj, person, form.cleaned_data['confirmed_on'])
                except ValidationError as exc:
                    return failure(
                        'priority_selection_required'
                        if exc.code == 'priority_selection_required'
                        else 'required'
                    )
                try:
                    obj = create(
                        obj,
                        person,
                        adviser_setup,
                        language=request.POST.get('language', 'fr'),
                    )
                except ValidationError as exc:
                    return JsonResponse(
                        {
                            'error': 'employer_account_unavailable',
                            'message': exc.messages[0],
                        },
                        status=400,
                    )
            else:
                obj.save()
            from eures_beta.matching.services import schedule_offer_matching

            schedule_offer_matching(obj)
        if adviser_setup:
            from django.urls import reverse

            request.session.pop('adviser_offer_setup', None)
            request.session.pop('pending_offer_source', None)
            return JsonResponse(
                {
                    **serialize(obj),
                    'login_url': reverse('adviser_offer', args=[obj.pk]),
                },
                status=201,
            )
        if kind in ('url', 'pdf', 'manual'):
            request.session.pop('pending_offer_source', None)
        language = request.POST.get('language', '')
        destination = '/accounts/dashboard/'
        if language in ('fr', 'en', 'de'):
            destination += '?' + urlencode({'lang': language})
        return JsonResponse({**serialize(obj), 'login_url': destination}, status=201)
    except ImportFailure as exc:
        return failure(exc.code)


def serialize(obj):
    return {
        'id': str(obj.id),
        'contact': {
            **obj.contact,
            'email': obj.employer.email if obj.employer_id else '',
        },
        'data': obj.data,
        'revision': obj.revision,
        'source': obj.source_url,
        'kind': obj.source_kind,
        'synced': bool(obj.synced_at),
        'sandbox': obj.sandbox_response,
        'stage': ('review' if obj.initial_sent_at else 'prepare'),
    }


def initial_send(obj, created=False):
    data = obj.data
    if not all(data.get(k) for k in ('title', 'companyName', 'city', 'description')):
        return JsonResponse(serialize(obj), status=201 if created else 200)
    try:
        geo = data.get('geo')
        if not geo or geo.get('query') != data['city']:
            geo = geocode(data['city'])
        data['geo'] = geo
        post = {
            'id': str(obj.id),
            'title': data['title'],
            'companyName': data['companyName'],
            'description': data['description'],
            'desiredProfile': data.get('desiredProfile', ''),
            'workplaceLocation': {
                'city': data['city'][:50],
                'latitude': geo['latitude'],
                'longitude': geo['longitude'],
            },
            'createdAt': obj.created.isoformat(),
            'active': False,
        }
        if data.get('contractType'):
            post['contractType'] = data['contractType']
        aglae('POST', 'job-posting', {'jobPostings': [post]})
        returned = aglae('GET', f'job-posting/{obj.id}')
        if returned.get('id') != str(obj.id) or returned.get('active') is not False:
            raise ImportFailure('sandbox_error')
        for key in (
            'title',
            'companyName',
            'description',
            'desiredProfile',
            'contractType',
        ):
            if returned.get(key) is not None:
                data[key] = returned[key]
        # Keep full source address and geocoding provenance rather than the API's 50-character city limit.
        obj.data = data
        obj.sandbox_response = returned
        obj.initial_sent_at = timezone.now()
        obj.revision += 1
        obj.save()
        return JsonResponse(serialize(obj), status=201 if created else 200)
    except ImportFailure as exc:
        obj.data = data
        obj.save()
        return JsonResponse({'error': exc.code, **serialize(obj)}, status=502)


from eures_beta.employers.offer_validation import (
    CONTRACTS,
    clean_data,
    require_priority_selection,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


@timed_stage('external_submission')
def aglae(method, path, payload=None):
    # Fixed sandbox origin; never accepted from the browser or a draft.
    keyfile = Path(
        os.environ.get(
            'AGLAE_SANDBOX_KEY_FILE',
            str(Path.home() / '.config/match-europe/aglae-sandbox.key'),
        )
    )
    try:
        key = keyfile.read_text().strip()
    except OSError:
        raise ImportFailure('api_key_missing') from None
    if not key:
        raise ImportFailure('api_key_missing')
    data = (
        json.dumps(payload, ensure_ascii=False).encode()
        if payload is not None
        else None
    )
    req = Request(
        'https://api-sandbox.saas.aglae.ai/v1-beta/' + path,
        method=method,
        data=data,
        headers={
            'X-Aglae-Api-Key': key,
            'Accept': 'application/json',
            'Content-Type': 'application/json',
        },
    )
    try:
        with build_opener(NoRedirect).open(req, timeout=30) as r:
            content = r.read(1024 * 1024)
            return json.loads(content) if content else {}
    except (OSError, HTTPError, URLError, ValueError):
        raise ImportFailure('sandbox_error') from None


@timed_stage('geocode')
def geocode(city):
    global last_geocode
    # Public workplace text only. No employer email or offer description is forwarded.
    query = urlencode({'q': city, 'format': 'jsonv2', 'limit': 1})
    with lock:
        pause = 1.1 - (time.monotonic() - last_geocode)
        if pause > 0:
            time.sleep(pause)
        try:
            text, _ = fetch_geocode(query)
            result = json.loads(text)
        except Exception:
            raise ImportFailure('geocode_error') from None
        finally:
            last_geocode = time.monotonic()
    if not result:
        raise ImportFailure('geocode_error')
    lat = float(result[0]['lat'])
    lon = float(result[0]['lon'])
    if (
        not math.isfinite(lat)
        or not math.isfinite(lon)
        or abs(lat) > 90
        or abs(lon) > 180
    ):
        raise ImportFailure('geocode_error')
    return {
        'latitude': lat,
        'longitude': lon,
        'label': str(result[0].get('display_name', ''))[:500],
        'query': city,
        'attribution': '© OpenStreetMap contributors / Nominatim',
    }


def fetch_geocode(query):
    request = Request(
        'https://nominatim.openstreetmap.org/search?' + query,
        headers={
            'User-Agent': 'MatchEurope-LocalSandbox/1.0 (local employer import test)',
            'Accept': 'application/json',
        },
    )
    with build_opener(NoRedirect).open(request, timeout=15) as r:
        return r.read(200000).decode(), None


def update(request, obj, payload):
    # PostgreSQL session advisory lock spans save + external write + readback.
    # It also serializes retries from another tab without storing API keys in the DB.
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_lock(hashtext(%s))', [str(obj.id)])
    try:
        return update_locked(request, obj, payload)
    finally:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_unlock(hashtext(%s))', [str(obj.id)])


def update_locked(request, obj, payload):
    action = payload.get('action')
    if action not in ('save', 'validate', 'locate', 'prepare', 'contact'):
        raise ImportFailure('invalid_data')
    if action == 'contact':
        submitted_contact = payload.get('contact')
        if isinstance(submitted_contact, dict):
            submitted_contact = {**submitted_contact, 'email': obj.employer.email}
        contact = clean_contact(submitted_contact)
        with transaction.atomic():
            obj = (
                accessible_offers(request).select_for_update().filter(pk=obj.pk).first()
            )
            if obj is None:
                return failure('not_found', 404)
            if obj.search_write_blocked:
                return failure('search_started', 409)
            if payload.get('revision') != obj.revision:
                return failure('conflict', 409)
            obj.contact = {
                key: value for key, value in contact.items() if key != 'email'
            }
            obj.revision += 1
            obj.save(update_fields=['contact', 'revision', 'updated'])
        return JsonResponse(serialize(obj))
    clean = clean_data(payload.get('data'))
    with transaction.atomic():
        obj = accessible_offers(request).select_for_update().filter(pk=obj.pk).first()
        if obj is None:
            return failure('not_found', 404)
        if obj.search_write_blocked:
            return failure('search_started', 409)
        if payload.get('revision') != obj.revision:
            return failure('conflict', 409)
        geo = obj.data.get('geo')
        if clean['city'] == obj.data.get('city') and 'country' not in clean:
            if 'country' in obj.data:
                clean['country'] = obj.data['country']
        if not geo or geo.get('query') != clean['city']:
            geo = None
        clean['extraction'] = obj.data.get('extraction', 'manual')
        clean['extractionWarnings'] = obj.data.get('extractionWarnings', [])
        if action == 'locate':
            geo = geocode(clean['city'])
        if geo:
            clean['geo'] = geo
        if action == 'validate':
            occupation = clean.get('occupation')
            if occupation is not None and not (
                occupation['uris']
                or occupation.get('rome_codes')
                or occupation['personal']
            ):
                raise ImportFailure('occupation_required')
            require_priority_selection(clean)
            clean_contact({**obj.contact, 'email': obj.employer.email})
            if not obj.initial_sent_at:
                raise ImportFailure('initial_required')
            if payload.get('confirmed') is not True or not all(
                clean[k]
                for k in ('title', 'companyName', 'city', 'description', 'contractType')
            ):
                raise ImportFailure('required')
            if not geo:
                geo = geocode(clean['city'])
                clean['geo'] = geo
            # Save corrections before the API call, including if the sandbox later fails.
        obj.data = clean
        if 'country' in payload.get('data', {}):
            obj.structured_requirements = {
                key: value
                for key, value in obj.structured_requirements.items()
                if key != 'country'
            }
        obj.revision += 1
        obj.validated_at = None
        obj.synced_at = None
        obj.sandbox_response = {}
        obj.save()
    if action == 'prepare':
        return initial_send(obj)
    if action != 'validate':
        return JsonResponse(serialize(obj))
    # Record the validated version. Stable UUID makes a retry an update, not a duplicate creation.
    clarification = '\n'.join(
        f'{k}: {v}' for k, v in clean['clarifications'].items() if v
    )
    clarification += '\nCross-border recruitment: ' + (
        clean['crossBorder'] or 'unspecified'
    )
    clarification += '\nRelocation recruitment: ' + (
        clean['relocation'] or 'unspecified'
    )
    clarification += '\nJob conditions, permits and arrival support: ' + json.dumps(
        clean['requirements'], ensure_ascii=False
    )
    post = {
        'id': str(obj.id),
        'title': clean['title'],
        'companyName': clean['companyName'],
        'description': clean['description'],
        'desiredProfile': clean['desiredProfile'],
        'workplaceLocation': {
            'city': clean['city'][:50],
            'latitude': geo['latitude'],
            'longitude': geo['longitude'],
        },
        'contractType': clean['contractType'],
        'createdAt': obj.created.isoformat(),
        'active': False,
    }
    if clarification:
        post['additionalAgentDescription'] = (
            'Match Europe sandbox. Human review required.\n' + clarification
        )[:4000]
    try:
        aglae('POST', 'job-posting', {'jobPostings': [post]})
        # Automatic exclusion deliberately disabled in the external qualification engine.
        # Essential flags remain local for human review; no qualification is started.
        questions = [
            {
                'kind': 'standard',
                'code': f'ME_Q_{i+1}',
                'label': q['question'][:100],
                'question': q['question'],
                'rank': i,
                'isMandatory': False,
                'evaluationGuideline': 'Human review required. Do not reject automatically.',
            }
            for i, q in enumerate(clean['questions'])
        ]
        aglae(
            'PUT',
            f'job-posting/{obj.id}/specific-prerequisites',
            {'specificPrerequisites': questions},
        )
        returned = aglae('GET', f'job-posting/{obj.id}')
    except ImportFailure as exc:
        return JsonResponse({'error': exc.code, **serialize(obj)}, status=502)
    if returned.get('id') != str(obj.id) or returned.get('active') is not False:
        return failure('sandbox_error', 502)
    with transaction.atomic():
        current = JobOffer.objects.select_for_update().get(pk=obj.pk)
        if current.revision != obj.revision:
            return failure('conflict', 409)
        current.validated_at = current.synced_at = timezone.now()
        current.sandbox_response = returned
        current.save()
    return JsonResponse(serialize(current))
