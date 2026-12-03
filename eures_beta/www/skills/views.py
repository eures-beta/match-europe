import json
import secrets
import time
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from eures_beta.skills import continuous, albert_skills, common_suggestions
from eures_beta.occupations import unified
from eures_beta.skills.skills_pilot import choices
from eures_beta.skills.job_details import catalogue as detail_catalogue


@never_cache
@require_POST
def suggestions(request):
    if len(request.body) > 100000:
        return JsonResponse({'error': 'invalid_data'}, status=400)
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError()
        uri, role, language = (
            payload['occupation'],
            payload['role'],
            payload['language'],
        )
        if not isinstance(uri, str) or language not in ('fr', 'en', 'de'):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        return JsonResponse({'error': 'invalid_data'}, status=400)
    if role == 'employer':
        from eures_beta.employers.employer_ownership import identity

        adviser = (
            request.user.is_authenticated
            and request.user.is_active
            and request.user.kind == 'adviser'
        )
        if not identity(request) and not adviser:
            return JsonResponse({'error': 'forbidden'}, status=403)
    elif role == 'candidate':
        from eures_beta.candidates.forms import KEY, TTL

        draft = request.session.get(KEY, {})
        token = payload.get('token', '')
        if (
            not draft
            or ('owner_id' in draft and draft['owner_id'] != request.user.pk)
            or (draft.get('editing_user') and draft['editing_user'] != request.user.pk)
            or time.time() - draft.get('touched_at', 0) > TTL
            or not isinstance(token, str)
            or not secrets.compare_digest(token, draft.get('token', ''))
        ):
            return JsonResponse({'error': 'expired'}, status=403)
    else:
        return JsonResponse({'error': 'invalid_data'}, status=400)
    if 'offer' in payload:
        if role != 'employer':
            return JsonResponse({'error': 'forbidden'}, status=403)
        from eures_beta.skills.offer_suggestions import propose

        try:
            return JsonResponse(propose(uri, payload['offer'], language))
        except ValueError:
            return JsonResponse({'error': 'invalid_data'}, status=400)
        except (albert_skills.SuggestionUnavailable, KeyError, OSError):
            return JsonResponse({'error': 'unavailable'}, status=503)
    if len(request.body) > 4000:
        return JsonResponse({'error': 'invalid_data'}, status=400)
    try:
        card = common_suggestions.card(uri, selection=payload.get('selection'))
    except (albert_skills.SuggestionUnavailable, ValueError, KeyError, OSError):
        return JsonResponse({'error': 'unavailable'}, status=503)
    return JsonResponse(
        {
            'jobDetails': list(detail_catalogue(uri, language).values()),
            'occupation': card['occupation']['uri'],
            'label': card['occupation']['labels'][language],
            'labelLanguage': unified.resolve_reference(uri, language)['labelLanguage'],
            'skills': choices(card, 'keySkills', language),
            'behaviours': choices(card, 'behaviours', language),
            'simulated': bool(card.get('simulated')),
            'generated': bool(card.get('generated')),
            'mixed': True,
            'unavailable': bool(card.get('unavailable')),
            'shortlistMethod': card.get('shortlistMethod'),
            'choiceLanguages': {
                key: (language if language in row['labels'] else 'fr')
                for key, row in card['_skills'].items()
            },
            'provenance': (
                {
                    key: value['sources']
                    for key, value in card.get('_skills', {}).items()
                }
                if card.get('mixed')
                else {}
            ),
        }
    )
