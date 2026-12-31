"""Isolated test tool, never a production candidate journey."""

import json
import threading
import time

from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from eures_beta.integrations.albert import AlbertError
from eures_beta.integrations.albert_audio import MAX_WAV_BYTES, transcribe_wav
from eures_beta.introductions.adviser_lab import answer, MODELS, LIMITS
from eures_beta.introductions.adviser_lab_web import finish_web
from eures_beta.users.test_accounts import prepared_user
from eures_beta.www.accounts.test_accounts import require_test_environment

# Shared turn limits: each turn uses at most two model requests.
# The preview runtime has one Gunicorn worker.
# An anonymous visitor cannot issue calls, and demo sessions share this ceiling.
_lock = threading.Lock()
_calls = []
MAX_CALLS_PER_MINUTE = 5
MAX_CALLS_PER_HOUR = 90
_audio_calls = []
MAX_AUDIO_CALLS_PER_MINUTE = 8
MAX_AUDIO_CALLS_PER_HOUR = 120


def authorize(request):
    require_test_environment()
    adviser = prepared_user('adviser')
    if not adviser or request.user.pk != adviser.pk:
        raise Http404


def reserve_call():
    now = time.monotonic()
    with _lock:
        _calls[:] = [stamp for stamp in _calls if now - stamp < 3600]
        if len(_calls) >= MAX_CALLS_PER_HOUR:
            return False
        if sum(now - stamp < 60 for stamp in _calls) >= MAX_CALLS_PER_MINUTE:
            return False
        _calls.append(now)
        return True


@never_cache
@require_GET
def lab(request):
    require_test_environment()
    adviser = prepared_user('adviser')
    if not adviser or request.user.pk != adviser.pk:
        return redirect('test_accounts')
    return render(
        request,
        'adviser/albert_lab.html',
        {
            'available': bool(
                settings.ALBERT_API_KEY and not settings.ALBERT_SIMULATED
            ),
        },
    )


@never_cache
@require_POST
def turn(request):
    authorize(request)
    if not settings.ALBERT_API_KEY or settings.ALBERT_SIMULATED:
        return JsonResponse(
            {'error': _('Albert is not configured for real calls.')}, status=503
        )
    try:
        # Bounded before parsing; no client-supplied system prompt or endpoint.
        if len(request.body) > 128000 or request.content_type != 'application/json':
            raise ValueError
        data = json.loads(request.body)
        if not isinstance(data, dict) or data.get('fictional') is not True:
            raise ValueError
        history = data.get('history')
        # Model calls must be bounded globally before touching the API.
        if not reserve_call():
            return JsonResponse(
                {'error': _('Test limit reached. Try again in a minute.')}, status=429
            )
        model_choice = data.get('model')
        if model_choice not in MODELS:
            raise ValueError
        if data.get('web_token') is not None:
            result = finish_web(
                history,
                data['web_token'],
                data.get('web_evidence'),
                model_choice,
                request.LANGUAGE_CODE,
                MODELS[model_choice] or settings.ALBERT_DIALOGUE_MODEL,
                LIMITS,
            )
        else:
            result = answer(
                history,
                model_choice=model_choice,
                language=request.LANGUAGE_CODE,
                public_tools=data.get('public_tools') is True,
                web_tools=data.get('web_tools') is True,
            )
    except (ValueError, TypeError, UnicodeDecodeError):
        return JsonResponse({'error': _('Invalid test message.')}, status=400)
    except AlbertError as exc:
        # Safe upstream code only; never leak prompts, provider body or keys.
        code = exc.code
        return JsonResponse(
            {'error': _('Albert did not return a usable reply.'), 'code': code},
            status=502,
        )
    return JsonResponse(result)


@never_cache
@require_POST
def transcribe(request):
    authorize(request)
    if not settings.ALBERT_API_KEY or settings.ALBERT_SIMULATED:
        return JsonResponse(
            {'error': _('Albert is not configured for real calls.')}, status=503
        )
    try:
        # Raw bounded WAV only; no form file, no storage, no logging of audio.
        size = int(request.META.get('CONTENT_LENGTH') or 0)
        if (
            request.content_type != 'audio/wav'
            or request.headers.get('X-Lab-Fictional') != '1'
            or not 44 <= size <= MAX_WAV_BYTES
        ):
            raise ValueError
        payload = request.body
        if len(payload) != size:
            raise ValueError
        now = time.monotonic()
        with _lock:
            _audio_calls[:] = [stamp for stamp in _audio_calls if now - stamp < 3600]
            if (
                len(_audio_calls) >= MAX_AUDIO_CALLS_PER_HOUR
                or sum(now - stamp < 60 for stamp in _audio_calls)
                >= MAX_AUDIO_CALLS_PER_MINUTE
            ):
                return JsonResponse(
                    {'error': _('Test limit reached. Try again in a minute.')},
                    status=429,
                )
            _audio_calls.append(now)
        result = transcribe_wav(payload, language=request.LANGUAGE_CODE)
    except (ValueError, TypeError):
        return JsonResponse({'error': _('Invalid test audio.')}, status=400)
    except AlbertError as exc:
        return JsonResponse(
            {'error': _('Albert could not transcribe this audio.'), 'code': exc.code},
            status=502,
        )
    return JsonResponse(result)
