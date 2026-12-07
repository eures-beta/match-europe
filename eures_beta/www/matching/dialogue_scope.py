"""Presentation of the inline scope question and explicit profile confirmation."""

from copy import deepcopy
from django import forms
from django.core import signing
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from eures_beta.candidates.forms import ConditionsForm, MobilityForm, ProjectForm
from eures_beta.candidates import registration
from eures_beta.introductions import dialogue_scope as service


def question(row):
    if row['kind'] == 'schedule':
        return _(
            'You cannot work these hours for this offer: %(condition)s. Is that only for this job, or in general?'
        ) % {'condition': row['conversation_expected']}
    return _(
        'This condition does not suit you for this offer: %(condition)s. Is that only for this job, or in general?'
    ) % {'condition': row['conversation_expected']}


def fields_for(row):
    fields = {
        **ProjectForm(partial=True).fields,
        **ConditionsForm().fields,
        **MobilityForm().fields,
    }
    return {
        key: deepcopy(fields[key])
        for key in service.FIELDS.get(row['kind'], ())
        if key in fields
    }


def display_changes(profile, patch, row):
    fields = fields_for(row)
    before = registration.profile_answers(profile)

    def display(field, value):
        choices = dict(getattr(field, 'choices', []))
        if isinstance(value, list):
            return ', '.join(str(choices.get(v, v)) for v in value) or str(_('None'))
        if isinstance(value, bool):
            return str(_('Yes') if value else _('No'))
        return str(choices.get(value, value) or _('Not provided'))

    changes = []
    for key, value in patch.items():
        previous = before.get(key)
        change = {
            'label': str(fields[key].label),
            'before': display(fields[key], previous),
            'after': display(fields[key], value),
        }
        if isinstance(previous, list) and isinstance(value, list):
            removed = [item for item in previous if item not in value]
            added = [item for item in value if item not in previous]
            change.update(
                is_list=True,
                removed=display(fields[key], removed) if removed else '',
                added=display(fields[key], added) if added else '',
            )
            if key == 'working_conditions' and row['kind'] == 'schedule' and added:
                change['reason'] = _(
                    'This addition follows the time slots you selected.'
                )
        changes.append(change)
    return changes


def prepare(review, row, context, prompt, post=None):
    data = service.proposed_data(review, row)
    form = forms.Form(data=post, initial=data)
    form.fields = fields_for(row)
    schedule = row['kind'] == 'schedule'
    if schedule:
        form.fields = {
            key: value
            for key, value in form.fields.items()
            if key.startswith('schedule_')
            and key not in {'schedule_preference', 'schedule_strict'}
        }
    error = ''
    if post is not None:
        if not form.is_valid():
            return {'form': form, 'error': '', 'token': '', 'schedule': schedule}
        data.update(form.cleaned_data)
        if schedule:
            from eures_beta.candidates.schedule_rules import (
                suggested_conditions,
                DERIVED,
            )

            data['working_conditions'] = [
                v for v in data['working_conditions'] if v not in DERIVED
            ] + suggested_conditions(data)
    try:
        token = service.proposal(review, row, data, context, prompt)
        payload = signing.loads(token, salt=service.SALT, max_age=service.MAX_AGE)
        return {
            'token': token,
            'no_change': not payload['patch'],
            'changes': display_changes(review.match.candidate, payload['patch'], row),
        }
    except ValidationError:
        error = _(
            'Please specify the availability or conditions to keep in your profile before confirming. No change has been saved.'
        )
    return {
        'form': form,
        'error': error,
        'token': '',
        'schedule': schedule,
        'no_slots': schedule
        and not any(data.get('schedule_' + day) for day in service.DAYS),
    }
