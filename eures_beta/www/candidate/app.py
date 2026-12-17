"""Optional candidate app setup after the project has been saved."""

import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import segno
from django.conf import settings

from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import translation
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST

from eures_beta.candidates.device_subscriptions import (
    application_key,
    decode_key,
    endpoint_value,
)
from eures_beta.candidates.models import CandidateDeviceSubscription
from eures_beta.emails.origins import validate_origin
from eures_beta.www.accounts.views import selected_language
from .registration import owned_profile


def verified_profile(request):
    profile = owned_profile(request)
    if not profile.email_verified_at:
        raise PermissionDenied
    return profile


def phone_resume_url(language):
    """The QR opens an ordinary sign-in route, never an authenticated session."""
    try:
        origin = validate_origin(settings.LOGIN_EMAIL_ORIGIN)
        parsed = urlsplit(origin)
    except (ValidationError, ValueError):
        return ''
    host = parsed.hostname.rstrip('.')
    if parsed.scheme != 'https' or host == 'localhost' or host.endswith('.localhost'):
        return ''
    if host in ('127.0.0.1', '::1'):
        return ''
    return origin + reverse('candidate_app_setup', query={'lang': language})


@lru_cache(maxsize=12)
def resume_qr(url):
    # No external QR service and no token, email or profile data in the payload.
    return segno.make_qr(url).svg_data_uri(dark='#000', light='#fff')


@never_cache
@require_GET
@login_required
def setup(request, *, from_launcher=False):
    verified_profile(request)
    request.session['candidate_app_offered'] = True
    language = selected_language(request)
    resume_url = phone_resume_url(language)
    with translation.override(language):
        return render(
            request,
            'candidates/app_setup.html',
            {
                'push_key': application_key(),
                'from_launcher': from_launcher,
                'resume_url': resume_url,
                'resume_qr': resume_qr(resume_url) if resume_url else '',
            },
        )


@require_GET
def manifest(request):
    return JsonResponse(
        {
            'id': reverse('candidate_app_setup'),
            'name': 'Match Europe',
            'short_name': 'Match Europe',
            'start_url': reverse('candidate_app_open'),
            'scope': '/',
            'display': 'standalone',
            'icons': [
                {
                    'src': staticfiles_storage.url(f'candidate/app/icon-{size}.png'),
                    'sizes': f'{size}x{size}',
                    'type': 'image/png',
                }
                for size in (192, 512)
            ],
        },
        content_type='application/manifest+json',
    )


@never_cache
@require_GET
def worker(request):
    code = Path(__file__).with_name('app_worker.js').read_text(encoding='utf-8')
    return HttpResponse(code, content_type='application/javascript; charset=utf-8')


@never_cache
@require_POST
@login_required
@sensitive_post_parameters()
def subscription(request):
    profile = verified_profile(request)
    if request.content_type != 'application/json' or len(request.body) > 4096:
        return JsonResponse({'ok': False}, status=400)
    try:
        data = json.loads(request.body)
        action = data['action']
        endpoint = endpoint_value(data['endpoint'])
        if action == 'enable' and application_key():
            public_key = decode_key(data['keys']['p256dh'], 65)
            auth_secret = decode_key(data['keys']['auth'], 16)
        elif action not in ('status', 'disable'):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return JsonResponse({'ok': False}, status=400)

    owned = CandidateDeviceSubscription.objects.filter(
        candidate=profile, endpoint=endpoint
    )
    if action == 'status':
        return JsonResponse({'ok': True, 'enabled': owned.exists()})
    if action == 'disable':
        owned.delete()
        return JsonResponse({'ok': True})

    # Do not transfer a device already bound to another candidate account.
    try:
        with transaction.atomic():
            CandidateDeviceSubscription.objects.update_or_create(
                endpoint=endpoint,
                candidate=profile,
                defaults={'public_key': public_key, 'auth_secret': auth_secret},
            )
    except IntegrityError:
        return JsonResponse({'ok': False}, status=409)
    return JsonResponse({'ok': True, 'enabled': True})
