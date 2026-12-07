"""Local candidate dialogue: one explicit question at a time, no external call."""

from functools import wraps
from django import forms
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods
from django.contrib.auth.views import redirect_to_login
from eures_beta.www.accounts.views import selected_language
from eures_beta.www.design_system import bootstrap_form
from eures_beta.candidates.forms import FORMS, SCHEDULE_DAYS, SCHEDULE_PERIODS
from eures_beta.candidates.occupation_choices import resolve_reference
from eures_beta.skills.skills_pilot import catalogue
from eures_beta.matching import access
from eures_beta.introductions import (
    offer_review_services as service,
    dialogue_services,
    review_workflow,
)
from eures_beta.matching.services import StaleEvaluation
from eures_beta.matching.presentation import readable_date

LABELS = {
    'offer_topic': _('Technical mention in the offer — outside the score'),
    'technical_detail': _('Job-specific experience'),
    'occupation': _('Occupation interest'),
    'employer': _('Employer interest'),
    'skill': _('Declared skill'),
    'skills': _('Declared skills'),
    'language': _('Language level'),
    'languages': _('Languages'),
    'mobility': _('Workplace and mobility'),
    'availability': _('Start date'),
    'schedule': _('Required time slots'),
    'permit': _('Required authorisation'),
    'permits': _('Driving licences and authorisations'),
    'work_condition': _('Working condition'),
    'work_conditions': _('Working conditions'),
    'contract': _('Contract'),
    'salary': _('Salary'),
    'working_time': _('Full-time or part-time'),
    'working_time': _('Working time'),
}
ANSWERS = [
    ('yes', _('Yes, this is still correct for this offer')),
    ('conditional', _('Yes, under conditions')),
    ('no', _('No, for this offer')),
    ('changed', _('My situation has changed in general')),
    ('clarify', _('I need more information')),
]


class AnswerForm(forms.Form):
    remember_profile = forms.BooleanField(
        label=_('Also remember this explicit answer in my profile for future matching'),
        required=False,
    )
    key = forms.CharField(max_length=250, widget=forms.HiddenInput)
    fingerprint = forms.CharField(max_length=64, widget=forms.HiddenInput)
    previous = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    value = forms.ChoiceField(
        label=_('Your answer'), choices=ANSWERS, widget=forms.RadioSelect
    )
    detail = forms.CharField(
        label=_('Conditions, correction or information needed'),
        required=False,
        max_length=2000,
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text=_(
            'Describe work-related details only. Do not include sensitive personal information.'
        ),
    )

    def clean(self):
        data = super().clean()
        if data.get('value') in ('conditional', 'changed', 'clarify') and not data.get(
            'detail'
        ):
            self.add_error('detail', _('Please specify your answer.'))
        return data


class AgreementForm(forms.Form):
    reviewed = forms.BooleanField(
        label=_('I have reviewed the summary, including my reservations')
    )
    previous = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    fingerprint = forms.CharField(max_length=64, widget=forms.HiddenInput)
    agreed = forms.ChoiceField(
        label=_(
            'Separate permission to share my profile with this employer for this offer'
        ),
        choices=[
            ('yes', _('I agree to this transmission')),
            ('no', _('I do not agree to this transmission')),
        ],
        widget=forms.RadioSelect,
    )


def destination(pk, language):
    return reverse('candidate_offer_confirmation', args=[pk]) + '?lang=' + language


def workflow_context(obj):
    from .dialogue_content import ADVISER_LABEL, ADVISER_INTRODUCTION

    obj.refresh_from_db()
    state = service.review_state(obj)
    profile_prompts = list(review_workflow.prompts(obj))
    for prompt in profile_prompts:
        row = display_rows(
            [
                {
                    'kind': prompt.condition['kind'],
                    'presented': prompt.condition['presented'],
                    'answer': None,
                }
            ],
            selected_prompt_language(obj),
        )
        prompt.label = row[0]['label']
        prompt.expected = row[0]['expected']
    public_actions = list(
        obj.events.exclude(public_message='')
        .order_by('version')
        .values('action', 'public_message', 'created_at')
    )
    latest_adviser_message = next(
        (
            event['public_message']
            for event in reversed(public_actions)
            if event['action'] in review_workflow.DECISIONS
        ),
        '',
    )
    return dict(
        candidate_adviser_label=ADVISER_LABEL,
        candidate_adviser_introduction=ADVISER_INTRODUCTION,
        workflow_current=review_workflow.current(obj, state),
        workflow_complete=review_workflow.completion(state),
        workflow_fingerprint=state['fingerprint'],
        public_actions=public_actions,
        latest_adviser_message=latest_adviser_message,
        profile_prompts=profile_prompts,
        scope_repeated=bool(
            state['scope_pending']
            and any(
                {key: prompt.condition[key] for key in ('kind', 'expected')}
                == review_workflow.condition_identity(
                    state['scope_pending']['presented']
                )
                for prompt in profile_prompts
            )
        ),
    )


def selected_prompt_language(obj):
    from django.utils.translation import get_language

    return get_language() or obj.match.candidate.language


def entry_candidate(view):
    @wraps(view)
    @never_cache
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        with translation.override(selected_language(request)):
            return view(request, *args, **kwargs)

    return wrapped


@entry_candidate
@sensitive_post_parameters()
@require_http_methods(['POST'])
def workflow_reply(request, pk):
    obj = get_object_or_404(service.candidate_reviews(request.user), pk=pk)
    try:
        action = request.POST.get('action')
        if action == 'scope':
            scope = request.POST.get('scope')
            service.confirm_scope(
                request.user,
                pk,
                request.POST.get('key'),
                request.POST.get('fingerprint'),
                int(request.POST.get('previous', '-1')),
                scope,
            )
            if scope == 'profile':
                from eures_beta.www.candidate.registration import edit

                return edit(request)
            return redirect(
                reverse('candidate_offer_dialogue', args=[pk])
                + '?lang='
                + selected_language(request)
            )
        elif action == 'submit':
            review_workflow.submit(
                request.user,
                pk,
                request.POST.get('fingerprint'),
                int(request.POST.get('version', '-1')),
            )
        elif action == 'supplement':
            review_workflow.supplement(
                request.user,
                pk,
                int(request.POST.get('version', '-1')),
                request.POST.get('message', ''),
            )
        elif action in {'keep', 'review'}:
            prompt = get_object_or_404(
                review_workflow.prompts(obj), pk=request.POST.get('prompt')
            )
            review_workflow.resolve_prompt(request.user, prompt.pk, action)
            if action == 'review':
                from eures_beta.www.candidate.registration import edit

                return edit(request)
        else:
            raise ValueError
    except (StaleEvaluation, ValueError, ValidationError, ObjectDoesNotExist):
        return render(
            request,
            'introductions/dialogue_profile_conflict.html',
            {'page_language': selected_language(request)},
            status=409,
        )
    return redirect(destination(pk, selected_language(request)))


@never_cache
@require_http_methods(['POST'])
def invite(request, pk):
    try:
        service.request_offer_review(request.user, pk)
    except ObjectDoesNotExist:
        raise Http404
    return redirect(
        reverse('matching_detail', args=[pk]) + '?lang=' + selected_language(request)
    )


def display_rows(rows, language):
    cards, skills = catalogue()
    days, periods = dict(SCHEDULE_DAYS), dict(SCHEDULE_PERIODS)
    forms = [
        cls(**({'language': language} if step == 1 else {}))
        for step, cls in FORMS.items()
        if step < 4
    ]
    fields = {name: field for form in forms for name, field in form.fields.items()}

    def text(value):
        if value in (None, '', [], {}):
            return str(_('Not specified'))
        if isinstance(value, bool):
            return str(_('Yes') if value else _('No'))
        if isinstance(value, list):
            return ', '.join(text(item) for item in value)
        return str(value)

    def skill_label(uri):
        from eures_beta.skills.common_source import skill_label as common_skill_label

        return (
            common_skill_label(uri, language)
            or skills.get(uri, {}).get('labels', {}).get(language)
            or str(_('Skill reference needs clarification'))
        )

    def declared(name, value):
        if name == 'technical_details':
            from eures_beta.skills.job_details import summary as detail_summary

            return detail_summary(value, language) or str(_('To clarify'))
        if name == 'available_from' and value:
            return readable_date(str(value))
        if name == 'occupation_references':
            return ', '.join(
                job['label']
                for reference in value or []
                if (job := resolve_reference(reference, language))
            ) or str(_('Not specified'))
        if name in ('acquired_skills', 'learning_activities'):
            return ', '.join(skill_label(uri) for uri in value or []) or str(
                _('Not specified')
            )
        if name == 'occupation_skills':
            from eures_beta.skills.continuous import summary

            return summary(value, language) or str(_('Not specified'))
        if name == 'language_skills':
            return ', '.join(
                item['code'].upper() + ' ' + item['level']
                for item in (value or {}).get('languages', [])
            ) or str(_('Not specified'))
        choices = dict(getattr(fields.get(name), 'choices', []))
        if isinstance(value, list):
            return ', '.join(str(choices.get(item, item)) for item in value) or str(
                _('Not specified')
            )
        return text(choices.get(value, value))

    for row in rows:
        row['label'] = LABELS[row['kind']]
        row['declared'] = [
            (fields[name].label, declared(name, value))
            for name, value in row['presented']['declared'].items()
            if name in fields
        ]
        expected = row['presented']['expected']
        kind = row['kind']
        if kind == 'occupation' and expected:
            job = resolve_reference(expected, language)
            expected = (
                job['label']
                if job
                else row['presented']['context'].get('title') or str(_('Not specified'))
            )
        elif kind == 'skill':
            expected = skill_label(expected)
        elif kind == 'technical_detail':
            from eures_beta.skills.job_details import (
                catalogue as detail_catalogue,
                REQUIREMENTS,
            )

            item = detail_catalogue(expected['occupation'], language).get(
                row.get('reference', row['presented'].get('reference', '')), {}
            )
            expected = (
                str(item.get('label', _('To clarify')))
                + ' · '
                + str(REQUIREMENTS[row['presented']['expected']['requirement']])
            )
        elif kind == 'offer_topic':
            expected = expected['label']
        elif kind == 'working_time' and isinstance(expected, dict):
            # Saved reviews also contain the earlier plain-text representation.
            arrangement = dict(fields['working_time'].choices).get(
                expected['arrangement'], ''
            )
            parts = [expected['text'], str(arrangement)]
            if expected.get('weekly_hours'):
                parts.append(
                    _('%(hours)s hours per week') % {'hours': expected['weekly_hours']}
                )
            expected = ' · '.join(part for part in parts if part)
        elif kind == 'contract':
            from eures_beta.www.employer.workspace import OfferEditForm

            expected = dict(OfferEditForm.base_fields['contractType'].choices).get(
                expected, expected
            )
        elif kind == 'work_condition':
            expected = dict(fields['working_conditions'].choices).get(
                expected, expected
            )
        elif kind == 'schedule':
            parts = [
                str(days[day]) + ' — ' + str(periods[period])
                for slot in expected['slots']
                for day, period in [slot.split(':')]
            ]
            parts.append(expected['text'])
            expected = ' · '.join(str(part) for part in parts if part)
        elif kind == 'availability':
            expected = ' · '.join(
                str(part)
                for part in (
                    (
                        (
                            str(_('Latest start date'))
                            + ': '
                            + readable_date(expected['latest_start'])
                        )
                        if expected['latest_start']
                        else ''
                    ),
                    expected['text'],
                )
                if part
            )
        elif kind == 'mobility':
            countries = dict(fields['desired_countries'].choices)
            expected = ' · '.join(
                str(part)
                for part in (
                    countries.get(expected['country'], expected['country']),
                    expected['city'],
                    expected['commute'],
                )
                if part
            )
        elif kind == 'salary':
            salary = expected['structured']
            parts = [expected['text']]
            if salary:
                parts.append(
                    ' '.join(
                        [
                            str(_('Maximum')),
                            str(salary['maximum']),
                            salary['currency'],
                            str(
                                dict(fields['salary_period'].choices).get(
                                    salary['period'], salary['period']
                                )
                            ),
                            str(
                                dict(fields['salary_basis'].choices).get(
                                    salary['basis'], salary['basis']
                                )
                            ),
                        ]
                    )
                )
            if expected.get('weekly_hours'):
                parts.append(
                    _('%(hours)s hours per week') % {'hours': expected['weekly_hours']}
                )
            expected = ' · '.join(parts).strip(' ·')
        elif kind == 'language':
            expected = expected['code'].upper() + ' ' + expected['level']
        row['common_skills'] = [
            skill_label(uri) for uri in row['presented'].get('common_skills', [])[:2]
        ]
        row['expected'] = text(expected)
        if kind == 'offer_topic':
            row['topic_question'] = service.question_text(row)
        row['answer_label'] = (
            dict(ANSWERS).get(row['answer'].value)
            if row['answer']
            else _('Awaiting confirmation')
        )
        if row.get('skip_confirmation') and not row['answer']:
            row['answer_label'] = _('Not asked: only one language is required')
    return rows


@entry_candidate
@require_http_methods(['GET'])
def inbox(request):
    from eures_beta.www.matching.conversations import listed

    entries = candidate_entries(request.user)
    return render(
        request,
        'introductions/offer_review_inbox.html',
        dict(
            entries=entries,
            groups=inbox_groups(entries),
            albert_available=dialogue_services.enabled(),
            shared_conversations=listed(request.user),
            page_language=selected_language(request),
        ),
    )


def candidate_entries(user):
    labels = {
        'not_started': _('To start'),
        'in_progress': _('In progress'),
        'completed': _('Completed'),
        'declined': _('Offer declined'),
    }
    entries = []
    for review in (
        service.candidate_reviews(user)
        .select_related('match__offer', 'match__candidate__user')
        .order_by('-created_at', '-pk')
    ):
        progress, state = service.candidate_progress(review)
        review_summary = not state['pending'] or progress == 'completed'
        target = (
            'candidate_offer_dialogue'
            if dialogue_services.enabled()
            and review.match.decision == 'retained'
            and not review_summary
            else 'candidate_offer_confirmation'
        )
        if progress in ('completed', 'declined'):
            action = _('View my answers')
        elif review_summary:
            action = _('Review and choose what may be shared')
        elif target == 'candidate_offer_confirmation':
            action = _('Use the guided form')
        elif progress == 'not_started':
            action = _('Review this offer with Albert')
        else:
            action = _('Continue with Albert')
        submitted = review_workflow.current(review, state)
        entries.append(
            dict(
                review=review,
                progress=progress,
                status=(
                    review.get_workflow_state_display()
                    if submitted
                    else labels[progress]
                ),
                is_new=progress == 'not_started',
                target=target,
                action=action,
                group=inbox_group(review, progress, submitted),
            )
        )
    return entries


INBOX_GROUPS = (
    ('todo', _('To do')),
    ('waiting', _('Awaiting an adviser')),
    ('done', _('Finished')),
)


def inbox_group(review, progress, submitted):
    """Where the offer sits for the candidate: something to do, waiting, or finished."""
    if progress == 'declined' or (
        submitted and review.workflow_state in ('validated', 'refused')
    ):
        return 'done'
    if submitted and review.workflow_state in ('ready', 'claimed'):
        return 'waiting'
    return 'todo'


def inbox_groups(entries):
    return [
        dict(key=key, label=label, entries=[e for e in entries if e['group'] == key])
        for key, label in INBOX_GROUPS
        if any(e['group'] == key for e in entries)
    ]


@entry_candidate
@sensitive_post_parameters()
@require_http_methods(['GET', 'POST'])
def dialogue(request, pk):
    from eures_beta.introductions.dialogue_journey import questions_complete

    obj = get_object_or_404(
        service.candidate_reviews(request.user).select_related(
            'match__candidate', 'match__offer'
        ),
        pk=pk,
    )
    language = selected_language(request)
    from eures_beta.matching import description_topics

    answers_only = request.GET.get('view') == 'answers'
    if request.method == 'GET' and not answers_only:
        description_topics.prepare(obj.match.offer)
    state = service.review_state(obj)
    error, status = '', 200
    action = request.POST.get('action') if request.method == 'POST' else None
    form = AnswerForm(request.POST if action == 'answer' else None)
    agreement_form = AgreementForm(
        request.POST if action == 'agree' else None,
        initial={
            'fingerprint': state['fingerprint'],
            'previous': obj.profile_sharings.order_by('-pk')
            .values_list('pk', flat=True)
            .first()
            or 0,
        },
    )
    if request.method == 'POST':
        try:
            if action == 'answer' and form.is_valid():
                service.answer(request.user, obj.pk, **form.cleaned_data)
                return redirect(destination(pk, language))
            if action == 'agree' and agreement_form.is_valid():
                service.agree(
                    request.user,
                    pk,
                    agreement_form.cleaned_data['fingerprint'],
                    agreement_form.cleaned_data['agreed'] == 'yes',
                    previous=agreement_form.cleaned_data['previous'],
                )
                return redirect(destination(pk, language))
            status = 400
        except StaleEvaluation:
            error, status = (
                _(
                    'The offer, profile or answers changed. Review the current information before confirming.'
                ),
                409,
            )
        except ObjectDoesNotExist:
            raise Http404
        except (ValueError, ValidationError):
            error, status = (
                _('Review the conditions before recording your answer.'),
                400,
            )
    rows = display_rows(state['rows'], language)
    key = request.GET.get('question')
    current = (
        next((row for row in rows if row['key'] == key and row['askable']), None)
        if key
        else (None if state['declined'] else state['pending'])
    )
    if answers_only and not key:
        current = None
    if state['declined'] and (
        not current or current['key'] != state['declined']['key']
    ):
        current = None
    if current and action != 'answer':
        latest = obj.answers.filter(question_key=current['key']).order_by('-pk').first()
        form = AnswerForm(
            initial={
                'key': current['key'],
                'fingerprint': current['fingerprint'],
                'previous': latest.pk if latest else 0,
                'value': current['answer'].value if current.get('answer') else None,
                'detail': current['answer'].detail if current.get('answer') else '',
            }
        )
    if not current or current['kind'] not in {
        'occupation',
        'skill',
        'technical_detail',
        'offer_topic',
    }:
        form.fields.pop('remember_profile', None)
    return render(
        request,
        'introductions/offer_review_dialogue.html',
        dict(
            obj=obj,
            state=state,
            full_offer_available=questions_complete(state),
            answers_only=answers_only,
            rows=rows,
            current=current,
            form=bootstrap_form(form),
            agreement_form=bootstrap_form(agreement_form),
            error_forms=(form, agreement_form),
            confirmed_count=sum(
                1 for row in rows if row['answer'] and row['answer'].value == 'yes'
            ),
            simulated_dialogue=dialogue_services.enabled(),
            topic_status=description_topics.current(obj.match.offer)['status'],
            live_dialogue=dialogue_services.live(),
            page_language=language,
            error=error,
            **workflow_context(obj),
        ),
        status=status,
    )
