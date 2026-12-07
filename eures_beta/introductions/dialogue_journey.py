"""Explicit conversation entry and final introduction permission, without automatic contact."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import offer_review_services as reviews
from eures_beta.matching.services import StaleEvaluation


def started(review):
    return review.dialogue_progress.get('status') == 'started'


def questions_complete(state):
    return (
        not state['scope_pending']
        and all(
            not reviews.needs_answer(row)
            for row in state['rows']
            if row['kind'] != 'employer'
        )
        and not any(
            row['kind'] == 'availability'
            and row['answer']
            and row['answer'].value == 'no'
            and row['answer'].detail.strip().casefold() in {'', 'no', 'non', 'nein'}
            and not row['answer'].dialogue.get('availability_followup')
            for row in state['rows']
        )
    )


def offer_step_complete(review, state):
    progress = review.dialogue_progress
    return state['fingerprint'] in {
        progress.get('offer_opened'),
        progress.get('offer_skipped'),
    }


@transaction.atomic
def enter(user, pk, action, callback=''):
    review = reviews.locked_review(user, pk)
    progress = dict(review.dialogue_progress)
    if action == 'start_now':
        progress.update(status='started', started_at=timezone.now().isoformat())
    elif action == 'start_later':
        progress.update(status='paused')
    elif action == 'callback':
        if not callback.strip() or len(callback) > 500:
            raise ValidationError('Specify a suitable time')
        progress.update(
            status='paused',
            callback=callback.strip(),
            callback_at=timezone.now().isoformat(),
        )
    elif action == 'not_interested':
        state = reviews.review_state(review)
        row = next(r for r in state['rows'] if r['kind'] == 'occupation')
        latest = review.answers.filter(question_key=row['key']).order_by('-pk').first()
        reviews.answer(
            user,
            pk,
            row['key'],
            row['fingerprint'],
            'no',
            previous=latest.pk if latest else 0,
            dialogue={'scope': 'offer'},
        )
        progress.update(status='declined')
    else:
        raise ValidationError('Unknown entry action')
    review.dialogue_progress = progress
    review.save(update_fields=['dialogue_progress'])
    return review


@transaction.atomic
def finish(user, pk, action, fingerprint, *, question=''):
    review = reviews.locked_review(user, pk)
    state = reviews.review_state(review)
    if (
        not started(review)
        or state['fingerprint'] != fingerprint
        or not questions_complete(state)
        or state['declined']
    ):
        raise StaleEvaluation
    progress = dict(review.dialogue_progress)
    if action == 'show_offer':
        progress['offer_opened'] = fingerprint
        progress['offer_opened_source'] = reviews.digest(review.match.offer.data)
    elif action == 'skip_offer':
        progress['offer_skipped'] = fingerprint
        progress['offer_skipped_source'] = reviews.digest(review.match.offer.data)
    elif action == 'final_question':
        if not question.strip() or len(question) > 2000:
            raise ValidationError('Write your question')
        progress.update(
            final_question=question.strip(),
            final_question_at=timezone.now().isoformat(),
        )
    elif action in {'final_yes', 'final_no'}:
        if action == 'final_yes' and not offer_step_complete(review, state):
            raise ValidationError('Choose whether to read the offer before continuing')
        employer = next(r for r in state['rows'] if r['kind'] == 'employer')
        if not employer['askable']:
            raise ValidationError('The employer must be identified')
        latest = (
            review.answers.filter(question_key=employer['key']).order_by('-pk').first()
        )
        reviews.answer(
            user,
            pk,
            employer['key'],
            employer['fingerprint'],
            'yes' if action == 'final_yes' else 'no',
            previous=latest.pk if latest else 0,
            dialogue={'scope': 'offer'},
        )
        state = reviews.review_state(review)
        previous = review.profile_sharings.order_by('-pk').first()
        reviews.agree(
            user,
            pk,
            state['fingerprint'],
            action == 'final_yes',
            previous=previous.pk if previous else 0,
        )
    else:
        raise ValidationError('Unknown final action')
    review.dialogue_progress = progress
    review.save(update_fields=['dialogue_progress'])
