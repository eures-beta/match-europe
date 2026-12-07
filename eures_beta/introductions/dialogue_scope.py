"""Explicit in-thread profile corrections, bound to the current offer and answers."""

from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction

from eures_beta.candidates import registration
from eures_beta.candidates.schedule_rules import DAYS, inconsistent_conditions
from . import offer_review_services as reviews
from eures_beta.matching.services import StaleEvaluation

SALT = 'matching.dialogue.scope.v1'
MAX_AGE = 900
FIELDS = {
    'schedule': (
        'schedule_preference',
        'schedule_strict',
        *('schedule_' + day for day in DAYS),
        'working_conditions',
    ),
    'work_condition': ('working_conditions', 'condition_details'),
    'working_time': ('working_time',),
    'contract': ('contract_types', 'contract_details'),
    'salary': (
        'salary_preference',
        'salary_amount',
        'salary_currency',
        'salary_period',
        'salary_basis',
        'salary_weekly_hours',
    ),
    'permit': ('licences_held', 'licence_details'),
    'mobility': (
        'desired_countries',
        'desired_locations',
        'mobility',
        'commute_time',
        'transport_modes',
        'transport_details',
    ),
}


def pending(review, context):
    state = reviews.review_state(review)
    if context != state['fingerprint'] or not state['scope_pending']:
        raise StaleEvaluation
    return state['scope_pending']


def proposed_data(review, row):
    data = registration.profile_answers(review.match.candidate)
    if row['kind'] == 'schedule':
        for slot in row['presented']['expected'].get('slots', []):
            day, period = slot.split(':')
            data['schedule_' + day] = [
                p for p in data['schedule_' + day] if p != period
            ]
        # Show these related changes explicitly in the confirmation; never save silently.
        conflicts = inconsistent_conditions(data)
        data['working_conditions'] = [
            v for v in data['working_conditions'] if v not in conflicts
        ]
    elif row['kind'] in {'contract', 'working_time', 'work_condition', 'permit'}:
        field = {
            'contract': 'contract_types',
            'working_time': 'working_time',
            'work_condition': 'working_conditions',
            'permit': 'licences_held',
        }[row['kind']]
        value = row['reference']
        if row['kind'] == 'working_time':
            value = row['presented']['expected'].get('arrangement')
        data[field] = [v for v in data[field] if v != value]
    return data


def proposal(review, row, data, context, prompt):
    profile = review.match.candidate
    if row['kind'] == 'schedule':
        if data.get('schedule_preference') != 'specific' or any(
            period in data.get('schedule_' + day, [])
            for day, period in (
                slot.split(':')
                for slot in row['presented']['expected'].get('slots', [])
            )
        ):
            raise ValidationError('Specify the remaining available time slots.')
    validated = registration.validated_answers(data, profile.language)
    before = registration.profile_answers(profile)
    patch = {
        key: validated[key]
        for key in FIELDS.get(row['kind'], ())
        if validated.get(key) != before.get(key)
    }
    if not patch:
        field = {
            'work_condition': 'working_conditions',
            'working_time': 'working_time',
            'contract': 'contract_types',
            'permit': 'licences_held',
        }.get(row['kind'])
        expected = row['reference']
        if row['kind'] == 'working_time':
            expected = row['presented']['expected'].get('arrangement')
        already_excluded = (
            field
            and before.get(field)
            and expected not in before[field]
            and not any(v in before[field] for v in ('discuss', 'unknown'))
        )
        if (
            row['kind'] == 'schedule' and not row['presented']['expected'].get('slots')
        ) or (row['kind'] != 'schedule' and not already_excluded):
            raise ValidationError('Specify a change before confirming.')
    return signing.dumps(
        {
            'user': profile.user_id,
            'review': review.pk,
            'context': context,
            'profile': profile.updated_at.isoformat(),
            'key': row['key'],
            'answer': row['answer'].pk,
            'patch': patch,
            'prompt': prompt,
        },
        salt=SALT,
        compress=True,
    )


@transaction.atomic
def offer_only(user, pk, context, prompt):
    review = reviews.locked_review(user, pk)
    row = pending(review, context)
    event = reviews.confirm_scope(
        user, pk, row['key'], row['fingerprint'], row['answer'].pk, 'offer'
    )
    event.dialogue.update(scope_question=prompt, scope_parent=row['answer'].pk)
    event.save(update_fields=['dialogue'])
    return event


@transaction.atomic
def confirm(user, pk, token, changes):
    payload = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    review = reviews.locked_review(user, pk)
    row = pending(review, payload['context'])
    profile = review.match.candidate
    if (
        payload['user'] != user.pk
        or payload['review'] != pk
        or payload['key'] != row['key']
        or payload['answer'] != row['answer'].pk
        or payload['profile'] != profile.updated_at.isoformat()
        or set(payload['patch']) - set(FIELDS.get(row['kind'], ()))
    ):
        raise StaleEvaluation
    source = row['answer']
    if not payload['patch']:
        event = reviews.confirm_scope(
            user, pk, row['key'], row['fingerprint'], source.pk, 'profile'
        )
        event.dialogue.update(
            scope_question=payload['prompt'],
            scope_parent=source.pk,
            profile_unchanged=True,
        )
        event.save(update_fields=['dialogue'])
        return event
    data = {**registration.profile_answers(profile), **payload['patch']}
    registration.update_profile(
        user, data, profile.language, expected_updated_at=payload['profile']
    )
    review = reviews.locked_review(user, pk)
    current = next(
        r
        for r in reviews.review_state(review)['rows']
        if r['key'] == row['key']
        or (
            row['kind'] == r['kind'] == 'contract'
            and r['presented']['expected'] == row['presented']['expected']
        )
    )
    event = reviews.answer(
        user,
        pk,
        current['key'],
        current['fingerprint'],
        source.value,
        source.detail,
        previous=(
            review.answers.filter(question_key=current['key'])
            .order_by('-pk')
            .values_list('pk', flat=True)
            .first()
            or 0
        ),
        dialogue={
            **source.dialogue,
            'scope': 'profile',
            'scope_question': payload['prompt'],
            'scope_parent': source.pk,
            'profile_updated': True,
            'confirmed_changes': changes,
        },
    )
    return event
