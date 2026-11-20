"""Employer-owned offers, with no external submission."""

from copy import deepcopy
from functools import wraps
from eures_beta.employers.occupation_selection import skill_references
from django import forms
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.views.decorators.cache import never_cache
from eures_beta.employers.offer_validation import (
    clean_data,
    require_priority_selection,
    has_priority_selection,
)
from eures_beta.employers.employer_ownership import (
    identity,
    accessible_offers,
)
from eures_beta.www.employer.forms import EmployerContactForm
from eures_beta.choices import MOBILITY
from eures_beta.employers.models import JobOffer
from eures_beta.www.design_system import bootstrap_form
from django.shortcuts import render as render_template
from eures_beta.employers.offer_ingestion import ImportFailure


def connected(view):
    @wraps(view)
    @never_cache
    def wrapped(request, *args, **kwargs):
        if not identity(request):
            return redirect('magic_login')
        lang = request.GET.get(
            'lang', request.session.get('employer_auth_language', 'fr')
        )
        lang = lang if lang in ('fr', 'en', 'de') else 'fr'
        request.session['employer_auth_language'] = lang
        with translation.override(lang):
            return view(request, *args, **kwargs)

    return wrapped


def render(request, stage, status=200, **context):
    response = page(request, stage, **context)
    response.status_code = status
    return response


def visible(request):
    return accessible_offers(request)


class OfferEditForm(forms.Form):
    technicalDetails = forms.JSONField(
        label=_('Job-specific details'),
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_technical_details'}),
    )
    occupationSkills = forms.JSONField(
        label=_('Skills by occupation'),
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_occupation_skills'}),
    )
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    title = forms.CharField(label=_('Job title'), max_length=125, required=False)
    companyName = forms.CharField(
        label=_('Company'),
        max_length=100,
        required=False,
    )
    city = forms.CharField(label=_('Workplace'), max_length=150, required=False)
    country = forms.ChoiceField(
        label=_('Workplace country'),
        required=False,
        choices=[
            ('', _('To clarify')),
            ('FR', _('France')),
            ('LU', _('Luxembourg')),
            ('BE', _('Belgium')),
            ('DE', _('Germany')),
        ],
    )
    contractType = forms.ChoiceField(
        label=_('Contract'),
        required=False,
        choices=[
            ('', _('Please choose')),
            ('PERMANENT_CONTRACT', _('Permanent contract')),
            ('FIXED_TERM_CONTRACT', _('Fixed-term contract')),
            ('TEMPORARY_WORK', _('Temporary work')),
            ('INTERNSHIP', _('Internship')),
            ('APPRENTICESHIP', _('Apprenticeship')),
            ('FREELANCE', _('Freelance')),
            ('TRAINING', _('Training')),
        ],
    )
    description = forms.CharField(
        label=_('Job description'),
        max_length=16000,
        required=False,
        widget=forms.Textarea(attrs={'rows': 8}),
    )
    desiredProfile = forms.CharField(
        label=_('Skills and experience sought'),
        max_length=4000,
        required=False,
        widget=forms.Textarea(attrs={'rows': 5}),
    )
    crossBorder = forms.ChoiceField(
        label=_('Do you accept candidates who keep living in a neighbouring country?'),
        choices=MOBILITY,
        required=False,
    )
    relocation = forms.ChoiceField(
        label=_('Do you accept candidates who move from another country for this job?'),
        choices=MOBILITY,
        required=False,
    )

    def __init__(self, *args, offer, **kwargs):
        self.offer = offer
        super().__init__(
            *args, initial={**offer.data, 'revision': offer.revision}, **kwargs
        )
        original_country = offer.data.get('country', '')
        if original_country and original_country not in dict(
            self.fields['country'].choices
        ):
            self.fields['country'].choices = [
                *self.fields['country'].choices,
                (
                    original_country,
                    _('{country} (please confirm)').format(country=original_country),
                ),
            ]
        labels = {
            'salary': _('Salary'),
            'hours': _('Working hours'),
            'startDate': _('Start date'),
            'frenchLevel': _('Languages and levels'),
            'experience': _('Experience'),
            'commute': _('Access to the workplace'),
        }
        for key, label in labels.items():
            self.fields['clarify_' + key] = forms.CharField(
                label=label,
                max_length=1000,
                required=False,
                initial=offer.data.get('clarifications', {}).get(key, ''),
            )
        choices = {
            'workConditions': [
                ('early', _('Early hours')),
                ('night', _('Night work')),
                ('weekend', _('Weekends')),
                ('variable', _('Variable hours')),
                ('shift', _('Shift work')),
                ('physical', _('Physical work')),
                ('standing', _('Standing work')),
                ('split', _('Split shifts')),
                ('outdoor', _('Outdoor work')),
                ('travel', _('Frequent travel')),
                ('none', _('None')),
                ('unknown', _('To discuss')),
            ],
            'permits': [(x, x) for x in ('B', 'C', 'CE', 'D', 'DE', 'CACES')]
            + [('other', _('Other'))],
            'arrivalAids': [
                ('housing', _('Housing')),
                ('admin', _('Administrative support')),
                ('transport', _('Transport')),
                ('onboarding', _('Onboarding')),
                ('other', _('Other')),
                ('none', _('None')),
                ('unknown', _('To discuss')),
            ],
        }
        req = offer.data.get('requirements', {})
        for key, label in [
            ('workConditions', _('Working conditions')),
            ('permits', _('Driving licences and authorisations')),
            ('arrivalAids', _('Arrival support')),
        ]:
            self.fields[key] = forms.MultipleChoiceField(
                label=label,
                choices=choices[key],
                required=False,
                initial=req.get(key, []),
                widget=forms.CheckboxSelectMultiple,
            )
        self.fields['permitRequired'] = forms.ChoiceField(
            label=_('Is a licence or authorisation required?'),
            choices=MOBILITY[:3],
            required=False,
            initial=req.get('permitRequired', ''),
        )
        for key, label in [
            ('permitOther', _('Other authorisation')),
            ('aidOther', _('Other arrival support')),
        ]:
            self.fields[key] = forms.CharField(
                label=label, required=False, max_length=500, initial=req.get(key, '')
            )
        self.order_fields(
            [
                'revision',
                'title',
                'companyName',
                'city',
                'country',
                'contractType',
                'description',
                'desiredProfile',
                *['clarify_' + key for key in labels],
                'workConditions',
                'permitRequired',
                'permits',
                'permitOther',
                'crossBorder',
                'relocation',
                'arrivalAids',
                'aidOther',
            ]
        )

    def clean(self):
        values = super().clean()
        if self.errors:
            return values
        if values.get('permits') and values.get('permitRequired') != 'yes':
            self.add_error(
                'permitRequired',
                _('Select Yes before choosing required licences or authorisations.'),
            )
            return values
        data = deepcopy(self.offer.data)
        if 'country' not in self.data:
            values['country'] = (
                self.offer.data.get('country', '')
                if values.get('city') == self.offer.data.get('city')
                else ''
            )
        data['occupationSkills'] = values.get('occupationSkills') or {}
        data['technicalDetails'] = values.get('technicalDetails') or {}
        for key in (
            'title',
            'companyName',
            'city',
            'country',
            'contractType',
            'description',
            'desiredProfile',
            'crossBorder',
            'relocation',
        ):
            data[key] = values[key]
        data.setdefault('clarifications', {}).update(
            {key[8:]: val for key, val in values.items() if key.startswith('clarify_')}
        )
        data['requirements'] = {
            key: values[key]
            for key in (
                'workConditions',
                'permits',
                'arrivalAids',
                'permitRequired',
                'permitOther',
                'aidOther',
            )
        }
        if self.offer.data.get('title') != data['title']:
            data.pop('occupation', None)
            data.pop('occupationSkills', None)
            data.pop('technicalDetails', None)
        elif data.get('occupation'):
            # Rebuild metadata for stored historical references, never invent a reference.
            from eures_beta.occupations.catalog import catalog

            data['occupation'] = {
                **data['occupation'],
                'title': data['title'],
                'version': catalog()['manifest']['version'],
                'language': data['occupation'].get('language') or 'fr',
            }
        try:
            cleaned = clean_data(data)
            require_priority_selection(cleaned)
        except ImportFailure as exc:
            if exc.code == 'priority_selection_required':
                raise forms.ValidationError(
                    _(
                        'Choose an occupation from the list, then select at least one skill and one way of working for each occupation (up to 5 skills and 3 ways of working).'
                    )
                ) from None
            raise forms.ValidationError(
                _('Choose either specific conditions or None / To discuss, not both.')
            ) from None
        # Preserve provenance and other original metadata, never accept it from the form.
        data.update(cleaned)
        if data.get('geo', {}).get('query') != data.get('city'):
            data.pop('geo', None)
        if (
            data.get('city') != self.offer.data.get('city')
            and 'country' not in self.data
        ):
            data.pop('country', None)
        self.offer_data = data
        return values


@connected
@require_GET
def detail(request, id):
    offer = get_object_or_404(visible(request), pk=id)
    form = OfferEditForm(offer=offer)
    rows = []
    for field in form:
        if field.name in ('revision', 'title', 'occupationSkills'):
            continue
        value = field.value()
        choices = dict(getattr(field.field, 'choices', []))
        if isinstance(value, (list, tuple)):
            value = ', '.join(str(choices.get(item, item)) for item in value)
        elif choices and value:
            value = choices.get(value, value)
        if value:
            rows.append((field.label, value))
    from eures_beta.skills.continuous import summary as skills_summary

    skill_text = skills_summary(
        offer.data.get('occupationSkills'), translation.get_language()
    )
    if skill_text:
        rows.append((_('Skills by occupation'), skill_text))

    return render(
        request,
        'offer_detail',
        offer=offer,
        saved=request.GET.get('saved') == '1',
        fields=rows,
        priority_skills_missing=not has_priority_selection(offer.data),
        contact=EmployerContactForm(initial=offer.contact),
        workspace=True,
    )


@connected
@require_http_methods(['GET', 'POST'])
def edit(request, id):
    with transaction.atomic():
        offer = get_object_or_404(
            visible(request).select_for_update(of=('self',)), pk=id
        )
        if offer.search_write_blocked:
            return render(
                request,
                'offer_locked',
                status=409 if request.method == 'POST' else 200,
                offer=offer,
                workspace=True,
            )
        form = OfferEditForm(
            request.POST if request.method == 'POST' else None, offer=offer
        )
        contact = EmployerContactForm(
            request.POST if request.method == 'POST' else None,
            initial={
                **offer.contact,
                'email': offer.employer.email if offer.employer_id else '',
            },
            prefix='contact',
        )
        contact.fields['email'].disabled = True
        if request.method == 'POST':
            valid = form.is_valid() & contact.is_valid()
            if valid and form.cleaned_data['revision'] != offer.revision:
                form.add_error(
                    None,
                    _(
                        'This offer has changed. Your changes have not been saved. Open the current version before trying again.'
                    ),
                )
            elif valid:
                offer.data = form.offer_data
                if 'country' in form.data:
                    offer.structured_requirements = {
                        key: value
                        for key, value in offer.structured_requirements.items()
                        if key != 'country'
                    }
                offer.contact = contact.cleaned_data
                offer.revision += 1
                offer.validated_at = offer.synced_at = None
                offer.sandbox_response = {}
                offer.save(
                    update_fields=[
                        'data',
                        'structured_requirements',
                        'contact',
                        'revision',
                        'validated_at',
                        'synced_at',
                        'sandbox_response',
                        'updated',
                    ]
                )
                from django.urls import reverse
                from eures_beta.matching.services import schedule_offer_matching

                schedule_offer_matching(offer)
                return redirect(reverse('employer_offer', args=[offer.pk]) + '?saved=1')
    return render(
        request,
        'offer_edit',
        offer=offer,
        form=form,
        contact=contact,
        workspace=True,
        skills_occupations=' '.join(skill_references(offer.data.get('occupation', {}))),
    )


@connected
@require_POST
def duplicate(request, id):
    with transaction.atomic():
        original = get_object_or_404(
            visible(request).select_for_update(of=('self',)), pk=id
        )
        if request.POST.get('revision') != str(original.revision):
            return render(
                request, 'offer_conflict', status=409, offer=original, workspace=True
            )
        # Explicit action, new UUID, no publication/search state or external identifier copied.
        data = clean_data(deepcopy(original.data))
        copy = JobOffer.objects.create(
            employer=identity(request),
            duplicated_from=original,
            session_key='',
            contact=deepcopy(original.contact),
            preparation_agreed_at=timezone.now(),
            source_kind='manual',
            source_url='',
            data=data,
            structured_requirements=deepcopy(original.structured_requirements),
        )
    return redirect('employer_offer_edit', id=copy.pk)


def page(request, stage, **context):
    lang = request.GET.get(
        'lang',
        request.session.get(
            'employer_auth_language', translation.get_language() or 'fr'
        ),
    )
    lang = lang if lang in ('fr', 'en', 'de') else 'fr'
    request.session['employer_auth_language'] = lang
    for value in context.values():
        if isinstance(value, forms.BaseForm):
            bootstrap_form(value)
    with translation.override(lang):
        return render_template(
            request,
            'employer_space.html',
            {
                'stage': stage,
                'signed_in': bool(identity(request)),
                'auth_shell': 'employer_auth_shell.html',
                **context,
            },
        )
