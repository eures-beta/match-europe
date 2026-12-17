"""Browser confirmation uses a clean URL, CSRF and a one-time POST."""

import secrets
import time
from django.conf import settings
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_GET
from django.views.decorators.cache import never_cache
from eures_beta.users.models import User
from eures_beta.www.accounts.views import selected_language
from eures_beta.candidates import registration
from eures_beta.candidates.models import CandidateProfile
from django import forms
from django.views.decorators.debug import sensitive_post_parameters
from eures_beta.candidates.skill_choices import FIELDS


def page(request, stage, **context):
    with translation.override(selected_language(request)):
        response = render(
            request, 'candidates/registration.html', {'stage': stage, **context}
        )
    response['Referrer-Policy'] = 'same-origin'
    return response


@never_cache
@require_GET
def requested(request):
    return page(request, 'requested')


@never_cache
@require_http_methods(['GET', 'POST'])
def confirm(request):
    key = 'candidate_confirmation_token'
    if request.method == 'GET':
        if 'token' in request.GET:
            token = request.GET['token']
            request.session.pop(key, None)
            pending = (
                registration.find_registration(token) if len(token) <= 512 else None
            )
            if pending:
                request.session[key] = token
                request.session['login_language'] = pending.language
            response = redirect('candidate_registration_confirm')
            response['Referrer-Policy'] = 'no-referrer'
            return response
        pending = (
            registration.find_registration(request.session[key])
            if request.session.get(key)
            else None
        )
        return page(
            request,
            'confirm' if pending else 'invalid',
            pending_name=pending.answers.get('display_name', '') if pending else '',
        )
    token = request.session.pop(key, '')
    try:
        # Account, profile and token consumption must all commit or all roll back.
        with transaction.atomic():
            result = registration.confirm_registration(token) if token else None
            if result is None:
                return page(request, 'invalid')
            pending = result.pending
            if result.status == 'role':
                restore_draft(request, pending)
                return page(request, 'role')
            auth_login(request, result.user, backend='sesame.backends.ModelBackend')
            request.session['login_language'] = pending.language
            request.session.set_expiry(settings.SESSION_COOKIE_AGE)
            from eures_beta.candidates.forms import KEY

            request.session.pop(KEY, None)
            if result.status == 'review':
                request.session['candidate_profile_proposal'] = {
                    'user': result.user.pk,
                    'answers': pending.answers,
                    'language': pending.language,
                    'expires_at': time.time() + 7200,
                }
                return redirect('candidate_profile_compare')
    except (IntegrityError, ValidationError):
        return page(request, 'invalid')
    return redirect('candidate_app_setup')


def restore_draft(request, pending):
    """Restore answers on this device without granting any account access."""
    from eures_beta.candidates.forms import KEY, SCHEMA

    now = time.time()
    request.session[KEY] = {
        'schema': SCHEMA,
        'created_at': now,
        'touched_at': now,
        'token': secrets.token_urlsafe(24),
        'unlocked': 4,
        'data': {**pending.answers, 'contact_email': pending.email},
    }


@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def compare(request):
    obj = owned_profile(request)
    key = 'candidate_profile_proposal'
    proposal = request.session.get(key, {})
    if (
        proposal.get('user') != request.user.pk
        or proposal.get('expires_at', 0) <= time.time()
    ):
        request.session.pop(key, None)
        return page(request, 'invalid')
    if request.method == 'POST':
        if request.POST.get('action') == 'keep':
            request.session.pop(key, None)
            return redirect('candidate_app_setup')
        if request.POST.get('action') != 'replace':
            raise PermissionDenied
        try:
            registration.update_profile(
                request.user,
                proposal['answers'],
                proposal['language'],
                expected_updated_at=request.POST.get('version', 'missing'),
                availability_confirmed=True,
            )
        except ValidationError:
            return page(request, 'changed')
        request.session.pop(key, None)
        return redirect('candidate_app_setup')
    with translation.override(selected_language(request)):
        old_groups = answer_groups(
            registration.profile_answers(obj), selected_language(request)
        )
        new_groups = answer_groups(proposal['answers'], proposal['language'])
        return render(
            request,
            'candidates/compare.html',
            {
                'version': obj.updated_at.isoformat(),
                'old_groups': old_groups,
                'new_groups': new_groups,
            },
        )


def owned_profile(request):
    if request.user.kind != User.Kind.CANDIDATE or not request.user.is_active:
        raise PermissionDenied
    profile = CandidateProfile.objects.filter(user=request.user).first()
    if profile is None:
        raise Http404()
    return profile


@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def profile(request):
    obj = owned_profile(request)
    if request.method == 'POST':
        if request.POST.get('action') != 'forget_answer':
            raise PermissionDenied
        with transaction.atomic():
            obj = CandidateProfile.objects.select_for_update().get(
                pk=obj.pk, user=request.user
            )
            from django.utils.dateparse import parse_datetime

            try:
                submitted_at = parse_datetime(request.POST.get('updated_at', ''))
            except ValueError:
                submitted_at = None
            if submitted_at != obj.updated_at:
                from django.http import HttpResponse

                return HttpResponse(
                    _(
                        'Your profile changed. Reload before removing a remembered answer.'
                    ),
                    status=409,
                )
            key = request.POST.get('answer_key', '')
            if key not in obj.matching_answers:
                raise Http404
            obj.matching_answers = {
                name: value
                for name, value in obj.matching_answers.items()
                if name != key
            }
            obj.save()
            from eures_beta.matching.services import schedule_candidate_matching

            schedule_candidate_matching(obj)
        return redirect('candidate_profile')
    from eures_beta.www.matching.offer_reviews import candidate_entries

    language = selected_language(request)
    with translation.override(language):
        offers = candidate_entries(request.user)
        from eures_beta.skills.job_details import (
            catalogue as detail_catalogue,
            EXPERIENCE,
        )
        from eures_beta.skills.common_source import skill_label
        from eures_beta.occupations.unified import resolve_reference

        remembered = []
        for key, answer in obj.matching_answers.items():
            if answer['kind'] == 'occupation':
                label = resolve_reference(answer['reference'], language)['label']
            elif answer['kind'] == 'skill':
                label = skill_label(answer['reference'], language)
            elif answer['kind'] == 'offer_topic':
                label = answer['label'] + ' — ' + str(EXPERIENCE['independent'])
            else:
                label = detail_catalogue(answer['occupation'], language)[
                    answer['reference']
                ]['label']
            remembered.append(
                {
                    'key': key,
                    'label': label,
                    'value': _('Yes') if answer['value'] == 'yes' else _('No'),
                }
            )
        return render(
            request,
            'candidates/profile.html',
            {
                'profile': obj,
                'page_language': language,
                'groups': answer_groups(registration.profile_answers(obj), language),
                'remembered_answers': remembered,
                'offer_confirmations_available': bool(offers),
                'new_offer_count': sum(entry['is_new'] for entry in offers),
                'candidate_offers': offers,
            },
        )


def answer_groups(answers, language):
    from eures_beta.candidates.forms import FORMS, TITLES

    groups = [
        (
            _('Name to display'),
            [(_('Name to display'), answers.get('display_name', ''))],
        )
    ]
    for step in (1, 2, 3):
        form = FORMS[step](
            initial=answers, **({'language': language} if step == 1 else {})
        )
        rows = []
        for name, field in form.fields.items():
            if name in (
                'skill_catalogue_version',
                'occupation_query',
                'condition_overrides',
                'auto_conditions',
            ):
                continue
            if name in FIELDS and answers.get('project_mode') != 'open':
                continue
            if (
                name in ('occupation_references', 'desired_occupations')
                and answers.get('project_mode') == 'open'
            ):
                continue
            if name not in answers or answers[name] in ('', None, [], {}):
                continue
            value = answers[name]
            if name == 'occupation_references':
                from eures_beta.candidates.occupation_choices import resolve_reference

                value = '\n'.join(
                    row['label']
                    for item in value
                    if (row := resolve_reference(item, language))
                )
            elif name == 'occupation_skills':
                from eures_beta.skills.continuous import summary as skills_summary

                value = skills_summary(value, language)
            elif name == 'technical_details':
                from eures_beta.skills.job_details import summary as detail_summary

                value = detail_summary(value, language)
            elif name == 'language_skills':
                value = '\n'.join(
                    row['code'] + ' — ' + row['level']
                    for row in value.get('languages', [])
                ) or (_('To discuss') if value.get('status') == 'discuss' else '')
            elif isinstance(value, bool):
                value = _('Yes') if value else _('No')
            elif isinstance(value, list):
                choices = dict(getattr(field, 'choices', ()))
                value = '\n'.join(str(choices.get(item, item)) for item in value)
            elif hasattr(field, 'choices'):
                value = dict(field.choices).get(value, value)
            rows.append((field.label, value))
        groups.append((TITLES[step], rows))
    return groups


@never_cache
@login_required
@require_http_methods(['POST'])
def edit(request):
    obj = owned_profile(request)
    from eures_beta.candidates.forms import KEY, SCHEMA

    now = time.time()
    request.session[KEY] = {
        'schema': SCHEMA,
        'created_at': now,
        'touched_at': now,
        'token': secrets.token_urlsafe(24),
        'unlocked': 4,
        'editing_user': request.user.pk,
        'source_profile_updated_at': obj.updated_at.isoformat(),
        'data': registration.profile_answers(obj),
    }
    return redirect('/candidate/prepare/?step=4&lang=' + selected_language(request))
