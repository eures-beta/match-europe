from datetime import date
from django.utils import formats, timezone
from django.utils.translation import gettext_lazy as _, get_language_info, get_language
from eures_beta.candidates.forms import (
    ConditionsForm,
    SCHEDULE_DAYS,
    SCHEDULE_PERIODS,
)
from eures_beta.skills.skills_pilot import catalogue


def readable_date(value):
    parsed = date.fromisoformat(value)
    pattern = 'l j F' if parsed.year == timezone.localdate().year else 'l j F Y'
    label = formats.date_format(parsed, pattern)
    if (get_language() or '').split('-')[0] == 'fr':
        label = label[:1].lower() + label[1:]
    return label


DIMENSIONS = {
    'occupation': _('Occupation interest'),
    'skills': _('Declared skills'),
    'languages': _('Languages'),
    'mobility': _('Mobility'),
    'conditions': _('Availability and conditions'),
    'salary': _('Salary'),
}
STATES = {
    'match': _('Established correspondence'),
    'unknown': _('To verify'),
    'mismatch': _('Explicit incompatibility'),
    'not_applicable': _('No requirement'),
}
STATUSES = {
    'blocked': _('Blocked for this offer'),
    'review': _('Possible correspondence — human review needed'),
    'insufficient': _('More information needed'),
}
DECISIONS = {
    'pending': _('Not reviewed'),
    'retained': _('Retained for review'),
    'refused': _('Refused by the local operator'),
}
KEYS = {
    'occupation': _('Occupation interest'),
    'skills': _('Declared skills'),
    'skill': _('Declared skill'),
    'languages': _('Languages'),
    'language': _('Language level'),
    'mobility': _('Country preference'),
    'availability': _('Start date'),
    'schedule': _('Required time slots'),
    'permits': _('Driving licences and authorisations'),
    'permit': _('Required authorisation'),
    'work_conditions': _('Working conditions'),
    'work_condition': _('Working condition'),
    'contract': _('Contract'),
    'salary': _('Salary'),
    'working_time': _('Full-time or part-time'),
}
REASONS = {
    'confirmed_in_conversation': _(
        'Explicit answer confirmed by the candidate during the conversation.'
    ),
    'declared_gap': _(
        'The candidate explicitly reported a difference. Human review is needed; no automatic rejection.'
    ),
    'confirmation_needed': _(
        'The reply needs clarification and does not establish compatibility.'
    ),
    'working_time_hours': _(
        'The fixed weekly duration is at least 35 hours, so the offer is treated as full-time. Full-time is among the candidate’s choices.'
    ),
    'salary_discuss': _(
        'The candidate explicitly chose to discuss pay: all 5 salary points are awarded. This does not mean the offered salary has been accepted.'
    ),
    'occupation_related': _(
        'The declared occupations share official ROME links: 5 provisional occupation points, pending confirmation of the candidate’s interest. This is not a skills confirmation.'
    ),
    'availability_window': _(
        'Availability within the declared calendar window. An earlier start still needs confirmation; this is not a fixed earliest date.'
    ),
    'working_time': _(
        'The offered full-time or part-time arrangement is among the candidate’s explicit choices.'
    ),
    'working_time_unconfirmed': _(
        'Confirm interest in this full-time or part-time arrangement. An unchecked choice is not a refusal.'
    ),
    'salary_normalized': _(
        'Compared as hourly equivalents using each declared weekly duration, 52 weeks per year and 12 months per year. No currency or gross/net conversion.'
    ),
    'occupation_interest': _(
        'The occupation is among the candidate’s explicit choices. This does not establish skills.'
    ),
    'occupation_unconfirmed': _(
        'Interest in this occupation needs confirmation. Another occupation or an open project is not a refusal.'
    ),
    'missing': _('Comparable information is missing.'),
    'declared': _('Based on explicit declarations, not certification.'),
    'alternative_occupations': _(
        'Several occupations are selected: clarify which skills apply to this position.'
    ),
    'learning': _(
        'The candidate wants to learn this activity; mastery is not confirmed.'
    ),
    'not_declared': _('Not declared does not mean absent. Ask the candidate.'),
    'no_requirement': _(
        'The employer explicitly declares no requirement on this point.'
    ),
    'language_level': _('Declared level compared with the explicitly required level.'),
    'country_preference': _(
        'The country is among the candidate’s choices. The journey still needs checking.'
    ),
    'country_unconfirmed': _(
        'Confirm the workplace and the candidate’s interest in this location.'
    ),
    'start_date': _('Confirmed availability compared with the latest start date.'),
    'date_unconfirmed': _('Clarify the start date and whether it is mandatory.'),
    'schedule': _(
        'Required attendance compared with the candidate’s declared time slots.'
    ),
    'schedule_unconfirmed': _(
        'Confirm exact attendance times and whether they are mandatory.'
    ),
    'other_permit': _(
        'The generic “other” authorisation cannot establish compatibility.'
    ),
    'explicit_absence': _(
        'The candidate explicitly declared not holding this authorisation at the required start date.'
    ),
    'contract_unconfirmed': _(
        'Confirm interest in this contract. An unchecked choice is not a refusal.'
    ),
    'salary_comparison': _(
        'Hourly amounts compared in the same currency and gross/net basis.'
    ),
    'salary_unconfirmed': _(
        'Confirm comparable pay amounts, currency, gross/net basis and working hours.'
    ),
}


def present(result, language):
    cards, skills = catalogue()
    conditions = dict(ConditionsForm.base_fields['working_conditions'].choices)
    contracts = dict(ConditionsForm.base_fields['contract_types'].choices)
    days, periods = dict(SCHEDULE_DAYS), dict(SCHEDULE_PERIODS)
    countries = {
        'FR': _('France'),
        'DE': _('Germany'),
        'BE': _('Belgium'),
        'LU': _('Luxembourg'),
    }

    def slots(value):
        result = []
        for slot in value.split(',') if value else []:
            day, period = slot.split(':')
            result.append(str(days[day]) + ' — ' + str(periods[period]))
        return ', '.join(result)

    rows = []
    for row in result['rows']:
        reference = row['reference']
        if row['key'] == 'occupation' and reference:
            from eures_beta.occupations.unified import resolve_reference

            job = resolve_reference(reference, language)
            reference = job['label'] if job else ''
        if row['key'] == 'skill':
            from eures_beta.skills.common_source import skill_label

            reference = skill_label(reference, language) or skills.get(
                reference, {}
            ).get('labels', {}).get(language, '')
        if row['key'] == 'language':
            reference = get_language_info(reference)['name_translated']
        elif row['key'] == 'work_condition':
            reference = conditions.get(reference, '')
        elif row['key'] == 'contract':
            reference = contracts.get(reference, '')
        elif row['key'] == 'mobility':
            reference = countries.get(reference, '')
        expected, declared = row.get('expected', ''), row.get('declared', '')
        if row['key'] == 'occupation':
            from eures_beta.occupations.unified import resolve_reference

            def occupation_labels(values):
                return (
                    ', '.join(
                        job['label']
                        for value in values
                        if (job := resolve_reference(value, language))
                    )
                    if isinstance(values, list)
                    else values
                )

            expected, declared = occupation_labels(expected), occupation_labels(
                declared
            )
        if row['key'] == 'working_time':
            choices = dict(ConditionsForm.base_fields['working_time'].choices)
            expected = choices.get(expected, '')
            declared = ', '.join(
                str(choices.get(key, key)) for key in declared.split(',') if key
            )
        if row['key'] == 'salary':

            def pay_label(value):
                if value == 'discuss':
                    return _('To discuss')
                if not isinstance(value, dict):
                    return value
                periods = dict(ConditionsForm.base_fields['salary_period'].choices)
                bases = dict(ConditionsForm.base_fields['salary_basis'].choices)
                label = f"{value['amount']} · {periods.get(value['period'], '')} · {bases.get(value['basis'], '')}"
                if value.get('weekly_hours') and value['period'] != 'hour':
                    label += ' · ' + _('%(hours)s hours per week') % {
                        'hours': value['weekly_hours']
                    }
                return label

            expected, declared = pay_label(expected), pay_label(declared)
        if row['key'] == 'availability' and expected == declared == 'asap':
            from django.utils.translation import pgettext

            expected = declared = pgettext('employer conditions', 'As soon as possible')
        if row['key'] == 'schedule':
            expected, declared = slots(expected), slots(declared)
        rows.append(
            {
                **row,
                'label': KEYS[row['key']],
                'reference_label': reference,
                'expected_label': expected,
                'declared_label': declared,
                'state_label': STATES[row['state']],
                'explanation': (
                    _(
                        'The declared occupations share official ROME links. This is a lead to examine, not an equivalence or confirmed interest in this position. No occupation points are awarded.'
                    )
                    if row['reason'] == 'occupation_related' and not row.get('credit')
                    else REASONS[row['reason']]
                ),
            }
        )
    counts = {
        state: sum(row['state'] == state for row in rows)
        for state in ('match', 'mismatch', 'unknown', 'not_applicable')
    }
    from eures_beta.skills.job_details import (
        catalogue as detail_catalogue,
        REQUIREMENTS,
        EXPERIENCE,
    )

    details = []
    for row in result.get('technical_details', []):
        item = detail_catalogue(row['expected']['occupation'], language).get(
            row['reference']
        )
        if item:
            details.append(
                {
                    **row,
                    'label': item['label'],
                    'state_label': STATES[row['state']],
                    'expected_label': REQUIREMENTS[row['expected']['requirement']],
                    'declared_label': (
                        REASONS[row['reason']]
                        if row['reason']
                        in (
                            'confirmed_in_conversation',
                            'declared_gap',
                            'confirmation_needed',
                        )
                        else EXPERIENCE.get(row['declared'], _('To clarify'))
                    ),
                }
            )
    return {
        **result,
        'rows': rows,
        'technical_details': details,
        'evidence': {
            **counts,
            'assessed': counts['match'] + counts['mismatch'],
            'applicable': len(rows) - counts['not_applicable'],
            'offer_skills_missing': any(
                row['key'] == 'skills' and row['state'] == 'unknown' for row in rows
            ),
            'established': result['established'],
            'related_occupations': [
                row for row in rows if row['reason'] == 'occupation_related'
            ],
        },
        'strengths': [row for row in rows if row['state'] == 'match'],
        'incompatibilities': [row for row in rows if row['state'] == 'mismatch'],
        'unknowns': [row for row in rows if row['state'] == 'unknown'],
        'status_label': STATUSES[result['status']],
        'dimensions': [
            {**d, 'label': DIMENSIONS[d['key']]} for d in result['dimensions']
        ],
    }
