"""Private candidate dialogue, with explicit review before any write."""

from django import forms
import secrets
import time
from django.core import signing
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from eures_beta.introductions import (
    offer_review_services as offer_reviews,
    dialogue_services as dialogue,
    dialogue_journey as journey,
)
from eures_beta.www.matching.offer_reviews import (
    AnswerForm,
    entry_candidate,
    display_rows,
    workflow_context,
)
from eures_beta.matching.services import StaleEvaluation
from eures_beta.www.accounts.views import selected_language
from eures_beta.candidates import registration
from eures_beta.candidates.forms import KEY, SCHEMA, SCHEDULE_PERIODS, MobilityForm
from . import dialogue_content, dialogue_scope
from eures_beta.introductions import dialogue_scope as scope_service


class ReplyForm(forms.Form):
    history_token = forms.CharField(
        max_length=16000, required=False, widget=forms.HiddenInput
    )
    key = forms.CharField(max_length=250, widget=forms.HiddenInput)
    fingerprint = forms.CharField(max_length=64, widget=forms.HiddenInput)
    context = forms.CharField(max_length=64, widget=forms.HiddenInput)
    previous = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    text = forms.CharField(
        label=_('Your reply'),
        max_length=2000,
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text=_(
            'Describe work-related details only. Do not include sensitive personal information.'
        ),
    )
    scope = forms.ChoiceField(
        label=_('Does your reply concern this offer or your general profile?'),
        required=False,
        widget=forms.RadioSelect,
        choices=[('offer', _('This offer only')), ('profile', _('My general profile'))],
    )


class AcceptForm(forms.Form):
    remember_profile = forms.BooleanField(
        label=_('Also remember this explicit answer in my profile for future matching'),
        required=False,
    )
    token = forms.CharField(max_length=16000, widget=forms.HiddenInput)
    update_profile = forms.BooleanField(
        label=_('I confirm this change to my general profile'), required=False
    )


@entry_candidate
@sensitive_post_parameters()
@require_http_methods(['GET', 'POST'])
def conversation(request, pk):
    if not dialogue.enabled():
        raise Http404
    obj = get_object_or_404(
        offer_reviews.candidate_reviews(request.user).select_related(
            'match__candidate', 'match__offer'
        ),
        pk=pk,
    )
    language = selected_language(request)
    action = request.POST.get('action')
    entry_error = ''
    if request.method == 'POST' and action in {
        'start_now',
        'start_later',
        'callback',
        'not_interested',
    }:
        try:
            journey.enter(request.user, pk, action, request.POST.get('callback', ''))
            return redirect(
                reverse('candidate_offer_dialogue', args=[pk]) + '?lang=' + language
            )
        except ValidationError:
            entry_error = _(
                'Tell Eric Barthélémy when you would prefer to be contacted.'
            )
    if not journey.started(obj) or entry_error:
        return render(
            request,
            'matching/dialogue_entry.html',
            dict(
                obj=obj,
                page_language=language,
                error=entry_error,
                candidate_adviser_introduction=dialogue_content.ADVISER_INTRODUCTION,
            ),
            status=400 if entry_error else (409 if request.method == 'POST' else 200),
        )
    from eures_beta.matching import description_topics

    if request.method == 'GET':
        description_topics.prepare(obj.match.offer)
    state = offer_reviews.review_state(obj)
    if request.method == 'POST' and action in {
        'show_offer',
        'skip_offer',
        'final_yes',
        'final_no',
        'final_question',
    }:
        try:
            journey.finish(
                request.user,
                pk,
                action,
                request.POST.get('fingerprint', ''),
                question=request.POST.get('question', ''),
            )
            return redirect(
                reverse('candidate_offer_dialogue', args=[pk])
                + '?lang='
                + language
                + '#closing-title'
            )
        except StaleEvaluation:
            return render(
                request,
                'matching/dialogue_error.html',
                {'page_language': language},
                status=409,
            )
        except ValidationError:
            entry_error = _('Check your choice and complete the required fields.')
    rows = dialogue_content.prepare(
        display_rows(state['rows'], language), obj.match.offer
    )
    key = request.POST.get('key') or request.GET.get('question')
    current = (
        next(
            (
                r
                for r in rows
                if r['key'] == key
                and r['askable']
                and r['kind'] != 'employer'
                and not r.get('skip_confirmation')
            ),
            None,
        )
        if key
        else min(
            (
                row
                for row in rows
                if offer_reviews.needs_answer(row)
                and row['kind'] != 'employer'
                and not state['declined']
            ),
            key=offer_reviews.question_order,
            default=None,
        )
    )
    unresolved_availability = next(
        (
            row
            for row in rows
            if row['kind'] == 'availability'
            and row['answer']
            and row['answer'].value == 'no'
            and dialogue.normalise(row['answer'].detail) in {'', 'no', 'non', 'nein'}
            and not row['answer'].dialogue.get('availability_followup')
        ),
        None,
    )
    if not key and not state['declined'] and unresolved_availability:
        current = unresolved_availability
    if state['declined'] and (
        not current or current['key'] != state['declined']['key']
    ):
        current = None
    prompt = dialogue_content.question(current) if current else ''
    batch = dialogue.activity_batch(rows, current) if not key else []
    rows_by_key = {row['key']: row for row in rows}
    answered = []
    for answer in obj.answers.order_by('pk'):
        row = rows_by_key.get(answer.question_key)
        saved_prompt = answer.dialogue.get('prompt')
        if (
            not saved_prompt
            and not answer.dialogue.get('batch_id')
            and (not row or row['answer'] != answer or row == current)
            and not (
                row is current
                and row
                and row['kind'] == 'availability'
                and answer.value == 'no'
            )
        ):
            continue
        label = {
            'yes': _('Yes'),
            'no': _('No'),
            'conditional': _('Under conditions'),
            'changed': _('My situation changed'),
            'clarify': _('More details needed'),
        }[answer.value]
        if answer.dialogue.get('batch_id'):
            item = {
                'label': answer.dialogue['activity_label'],
                'value': label,
                'detail': answer.detail,
            }
            if answered and answered[-1].get('batch_id') == answer.dialogue['batch_id']:
                answered[-1]['activities'].append(item)
            else:
                answered.append(
                    {'batch_id': answer.dialogue['batch_id'], 'activities': [item]}
                )
            continue
        answered.append(
            {
                'answer': answer,
                'prompt': saved_prompt or dialogue_content.question(row),
                'answer_label': label,
                'availability_followup': answer.dialogue.get('availability_followup'),
                'availability_previous_refusal': answer.dialogue.get(
                    'availability_previous_refusal'
                ),
                'availability_parent': answer.dialogue.get('availability_parent'),
            }
        )
    scope_confirmation = None
    scope_prompt = (
        dialogue_scope.question(
            next(r for r in rows if r['key'] == state['scope_pending']['key'])
        )
        if state['scope_pending']
        else ''
    )
    proposal, error, status = None, entry_error, 400 if entry_error else 200
    clarification, turns = '', []
    availability_followup = bool(
        (request.GET.get('availability') == '1' or current is unresolved_availability)
        and current
        and current['kind'] == 'availability'
        and current['answer']
        and current['answer'].value == 'no'
    )
    form = ReplyForm(
        request.POST
        if request.method == 'POST'
        and request.POST.get('action')
        in {'reply', 'availability_reply', 'availability_skip'}
        else None
    )
    if request.method == 'POST':
        try:
            if action in {
                'scope_offer',
                'scope_profile',
                'scope_preview',
                'scope_confirm',
            }:
                if action == 'scope_confirm':
                    payload = signing.loads(
                        request.POST.get('scope_token', ''),
                        salt=scope_service.SALT,
                        max_age=scope_service.MAX_AGE,
                    )
                    row = scope_service.pending(obj, payload['context'])
                    changes = dialogue_scope.display_changes(
                        obj.match.candidate, payload['patch'], row
                    )
                    scope_service.confirm(
                        request.user, pk, request.POST['scope_token'], changes
                    )
                    return redirect(
                        reverse('candidate_offer_dialogue', args=[pk])
                        + '?lang='
                        + language
                    )
                context = request.POST.get('context', '')
                row = scope_service.pending(obj, context)
                if action == 'scope_offer':
                    scope_service.offer_only(request.user, pk, context, scope_prompt)
                    return redirect(
                        reverse('candidate_offer_dialogue', args=[pk])
                        + '?lang='
                        + language
                    )
                scope_confirmation = dialogue_scope.prepare(
                    obj,
                    row,
                    context,
                    scope_prompt,
                    request.POST if action == 'scope_preview' else None,
                )
            if request.POST.get('action') in {'activities_yes', 'activities_save'}:
                payload = signing.loads(
                    request.POST.get('activity_token', ''),
                    salt=dialogue.SALT + '.activities',
                    max_age=dialogue.MAX_AGE,
                )
                size = len(payload['rows'])
                dialogue.confirm_activities(
                    request.user,
                    pk,
                    request.POST['activity_token'],
                    [request.POST.get('activity_' + str(i), '') for i in range(size)],
                    [
                        request.POST.get('activity_detail_' + str(i), '')
                        for i in range(size)
                    ],
                    all_yes=request.POST['action'] == 'activities_yes',
                )
                return redirect(
                    reverse('candidate_offer_dialogue', args=[pk])
                    + '?lang='
                    + language
                    + '#question-title'
                )
            if request.POST.get('action') in {
                'availability_reply',
                'availability_skip',
            }:
                if request.POST.get('action') == 'availability_skip':
                    form.fields['text'].required = False
                if (
                    not current
                    or current['kind'] != 'availability'
                    or not form.is_valid()
                ):
                    availability_followup, status = True, 400
                elif form.cleaned_data['context'] != state['fingerprint']:
                    raise StaleEvaluation
                else:
                    offer_reviews.answer(
                        request.user,
                        pk,
                        current['key'],
                        form.cleaned_data['fingerprint'],
                        'no',
                        (
                            form.cleaned_data['text']
                            if request.POST['action'] == 'availability_reply'
                            else ''
                        ),
                        previous=form.cleaned_data['previous'],
                        dialogue={
                            'prompt': prompt,
                            'scope': 'offer',
                            'availability_followup': True,
                            'availability_discussion': request.POST['action']
                            == 'availability_skip',
                            'availability_previous_refusal': bool(
                                current['answer'] and current['answer'].value == 'no'
                            ),
                            'availability_parent': (
                                current['answer'].pk
                                if current['answer'] and current['answer'].value == 'no'
                                else None
                            ),
                        },
                    )
                    return redirect(
                        reverse('candidate_offer_dialogue', args=[pk])
                        + '?lang='
                        + language
                        + '#question-title'
                    )
            if request.POST.get('action') == 'quick':
                quick_data = request.POST.copy()
                activity = current and current['kind'] in {
                    'skill',
                    'technical_detail',
                    'offer_topic',
                }
                if activity and quick_data.get('value') == 'conditional':
                    quick_data['detail'] = str(
                        _('I would need support or training for this activity.')
                    )
                quick = AnswerForm(quick_data)
                if (
                    not quick.is_valid()
                    or not current
                    or quick.cleaned_data.get('key') != current['key']
                    or quick.cleaned_data['value']
                    not in (('yes', 'no', 'conditional') if activity else ('yes', 'no'))
                    or request.POST.get('detail')
                ):
                    raise ValueError
                if (
                    current
                    and current['kind'] == 'availability'
                    and quick.cleaned_data['value'] == 'no'
                ):
                    if (
                        quick.cleaned_data['key'] != current['key']
                        or quick.cleaned_data['fingerprint'] != current['fingerprint']
                    ):
                        raise StaleEvaluation
                    offer_reviews.answer(
                        request.user,
                        pk,
                        **quick.cleaned_data,
                        dialogue={'prompt': prompt, 'scope': 'offer'},
                    )
                    return redirect(
                        reverse('candidate_offer_dialogue', args=[pk])
                        + '?lang='
                        + language
                        + '#question-title'
                    )
                else:
                    offer_reviews.answer(
                        request.user,
                        pk,
                        **quick.cleaned_data,
                        dialogue={'prompt': prompt, 'scope': ''},
                    )
                    return redirect(
                        reverse('candidate_offer_dialogue', args=[pk])
                        + '?lang='
                        + language
                        + '#question-title'
                    )
            if request.POST.get('action') == 'accept':
                accepted = AcceptForm(request.POST)
                if not accepted.is_valid():
                    raise ValueError
                payload = signing.loads(
                    accepted.cleaned_data['token'],
                    salt=dialogue.SALT,
                    max_age=dialogue.MAX_AGE,
                )
                if payload['patch'] and not accepted.cleaned_data['update_profile']:
                    raise ValueError
                event, patch = dialogue.accept(
                    request.user,
                    pk,
                    accepted.cleaned_data['token'],
                    remember_profile=accepted.cleaned_data['remember_profile'],
                )
                if patch:
                    profile = event.review.match.candidate
                    data = registration.profile_answers(profile)
                    data.update(patch)
                    now = time.time()
                    request.session[KEY] = {
                        'schema': SCHEMA,
                        'created_at': now,
                        'touched_at': now,
                        'token': secrets.token_urlsafe(24),
                        'unlocked': (
                            2
                            if any(name in MobilityForm().fields for name in patch)
                            else 3
                        ),
                        'owner_id': request.user.pk,
                        'editing_user': request.user.pk,
                        'source_profile_updated_at': profile.updated_at.isoformat(),
                        'data': data,
                    }
                    return redirect(
                        '/candidate/prepare/?step='
                        + str(request.session[KEY]['unlocked'])
                        + '&lang='
                        + language
                    )
                target = (
                    reverse('candidate_offer_dialogue', args=[pk]) + '?lang=' + language
                )
                accepted_row = rows_by_key.get(event.question_key)
                if (
                    accepted_row
                    and accepted_row['kind'] == 'availability'
                    and event.value == 'no'
                ):
                    from urllib.parse import urlencode

                    target += (
                        '&'
                        + urlencode(
                            {'question': event.question_key, 'availability': '1'}
                        )
                        + '#question-title'
                    )
                return redirect(target)
            elif request.POST.get('action') == 'reply' and form.is_valid():
                proposed = dialogue.make_proposal(
                    request.user,
                    pk,
                    **form.cleaned_data,
                    language=language,
                    prompt=prompt,
                )
                if proposed:
                    token, result = proposed
                    if result.get('clarification'):
                        clarification, turns = result['clarification'], result['turns']
                        form = ReplyForm(
                            initial={
                                **form.cleaned_data,
                                'text': '',
                                'history_token': result['history_token'],
                            }
                        )
                    else:
                        proposal = dict(
                            result,
                            token=token,
                            explanation=dialogue.explanation(result),
                        )
                else:
                    error = _(
                        'Please clarify the scope of your reply. This simulation only recognises the examples below; use the guided form for other replies.'
                    )
            elif not availability_followup and not scope_confirmation:
                status = 400
        except (StaleEvaluation, signing.BadSignature):
            error, status = (
                _(
                    'The offer, profile or answers changed. Review the current information before confirming.'
                ),
                409,
            )
        except (ValueError, ValidationError, KeyError, TypeError):
            error, status = (
                _('Review the conditions before recording your answer.'),
                400,
            )
        except ObjectDoesNotExist:
            raise Http404
        except dialogue.dialogue_albert.Unavailable:
            error, status = (
                _(
                    'Albert is unavailable or the reply could not be validated. Your profile has not changed. Use the guided form or try again later.'
                ),
                503,
            )
    if not form.is_bound and current and not clarification:
        latest = obj.answers.filter(question_key=current['key']).order_by('-pk').first()
        form = ReplyForm(
            initial={
                'key': current['key'],
                'fingerprint': current['fingerprint'],
                'context': state['fingerprint'],
                'previous': latest.pk if latest else 0,
            }
        )
    if availability_followup:
        form.fields['text'].label = _('Your availability for this offer')
    changes = []
    if proposal and proposal['patch']:
        fields = dialogue.dialogue_albert.profile_fields()
        for name, value in proposal['patch'].items():
            field = fields[name]

            def show(v):
                if isinstance(v, bool):
                    return _('Yes') if v else _('No')
                choices = dict(field.choices) if hasattr(field, 'choices') else {}
                if isinstance(v, list):
                    return ', '.join(str(choices.get(item, item)) for item in v) or str(
                        _('Not specified')
                    )
                return (
                    str(choices.get(v, v))
                    if v not in (None, '')
                    else str(_('Not specified'))
                )

            changes.append(
                dict(
                    label=field.label,
                    before=show(getattr(obj.match.candidate, name)),
                    after=show(value),
                )
            )
    from eures_beta.www.matching.conversations import conversations

    # Keep a follow-up beside the refusal it clarifies, even when resumed later.
    for entry in list(answered):
        parent = entry.get('availability_parent')
        if parent:
            parent_entry = next(
                (r for r in answered if r.get('answer') and r['answer'].pk == parent),
                None,
            )
            if parent_entry is not None:
                answered.remove(entry)
                answered.insert(answered.index(parent_entry) + 1, entry)
    later_answers = []
    if availability_followup and current and current['answer']:
        index = next(
            (
                i
                for i, r in enumerate(answered)
                if r.get('answer') and r['answer'].pk == current['answer'].pk
            ),
            None,
        )
        if index is not None:
            later_answers = answered[index + 1 :]
            answered = answered[: index + 1]

    if request.POST.get('action') == 'activities_save':
        for index, row in enumerate(batch):
            row['selection'] = request.POST.get('activity_' + str(index), '')
            row['selection_detail'] = request.POST.get(
                'activity_detail_' + str(index), ''
            )

    return render(
        request,
        'introductions/dialogue.html',
        dict(
            obj=obj,
            shared_conversation=conversations(request.user)
            .filter(offer_review=obj)
            .first(),
            state=state,
            questions_complete=journey.questions_complete(state),
            offer_step_complete=journey.offer_step_complete(obj, state),
            full_offer_open=journey.questions_complete(state)
            and obj.dialogue_progress.get('offer_opened') == state['fingerprint'],
            closing_reservation_text=dialogue_content.reservation_text(rows),
            rows=rows,
            introduction_skills=next(
                (
                    r['common_skills']
                    for r in rows
                    if r['kind'] == 'occupation' and r.get('common_skills')
                ),
                [],
            ),
            availability_followup=availability_followup,
            current=current,
            activity_batch=batch,
            activity_token=(
                dialogue.activity_token(request.user, obj, state, batch)
                if batch
                else ''
            ),
            activities_declared=all(offer_reviews.declared_activity(r) for r in batch),
            prompt=prompt,
            answered=answered,
            later_answers=later_answers,
            form=form,
            proposal=proposal,
            scope_confirmation=scope_confirmation,
            scope_prompt=scope_prompt,
            changes=changes,
            clarification=clarification,
            turns=turns,
            live_dialogue=dialogue.live(),
            error=error,
            before=[
                dict(SCHEDULE_PERIODS)[value]
                for value in obj.match.candidate.schedule_saturday
            ],
            page_language=language,
            language_question=current['key'] if current else '',
            topic_status=description_topics.current(obj.match.offer)['status'],
            **workflow_context(obj),
        ),
        status=status,
    )
