"""Candidate-facing wording; saved evidence and confirmation fingerprints stay intact."""

from django.utils.translation import gettext as _

from eures_beta.candidates.forms import ConditionsForm
from eures_beta.introductions import offer_review_services
from django.utils.translation import gettext_lazy

ADVISER_LABEL = 'Eric Barthélémy'
ADVISER_INTRODUCTION = gettext_lazy('Eric Barthélémy, France Travail adviser')


def concise(value):
    """Remove repeated segments, retaining the actual employer wording."""
    return ' · '.join(
        dict.fromkeys(part.strip() for part in str(value).split(' · ') if part.strip())
    )


def prepare(rows, offer):
    fields = ConditionsForm.base_fields
    title = offer.data.get('title', '')
    for row in rows:
        value = row['presented']['expected']
        kind = row['kind']
        row['conversation_expected'] = concise(row['expected'])
        if kind == 'occupation':
            row['conversation_expected'] = title or row['expected']
        elif kind == 'working_time' and isinstance(value, dict):
            parts = [
                str(
                    dict(fields['working_time'].choices).get(
                        value.get('arrangement'), ''
                    )
                )
            ]
            if value.get('weekly_hours'):
                parts.append(
                    _('%(hours)s hours per week') % {'hours': value['weekly_hours']}
                )
            row['conversation_expected'] = (
                ' · '.join(filter(None, parts)) or row['expected']
            )
        elif kind == 'mobility' and isinstance(value, dict):
            # The commute note can be “None”; it is not a travel requirement.
            row['conversation_expected'] = (
                ' · '.join(filter(None, [value.get('city'), value.get('country')]))
                or row['expected']
            )
        elif kind == 'technical_detail':
            row['conversation_expected'] = row['expected'].rsplit(' · ', 1)[0]
        elif kind == 'salary' and isinstance(value, dict) and value.get('text'):
            row['conversation_expected'] = concise(value['text'])
        elif kind == 'schedule' and isinstance(value, dict) and not value.get('slots'):
            from eures_beta.employers.matching_requirements import labels

            unused_labels, terms, unused_levels = labels()
            parts = value.get('text', '').split(' · ')
            if (
                len(parts) >= 3
                and terms.get(parts[0].casefold()) == 'exact'
                and terms.get(parts[2].casefold()) == 'hours'
            ):
                row['conversation_expected'] = ' · '.join(
                    [_('%(hours)s hours per week') % {'hours': parts[1]}, *parts[3:]]
                )
        row['conversation_label'] = (
            row['conversation_expected']
            if kind in {'skill', 'technical_detail', 'offer_topic'}
            else row['label']
        )
        if kind == 'language' and isinstance(value, dict):
            from django.utils.translation import get_language_info

            try:
                language = get_language_info(value['code'])['name_translated']
            except KeyError:
                language = value['code']
            descriptions = {
                'A1': _(
                    'understand familiar words and use very simple sentences with help'
                ),
                'A2': _(
                    'understand simple instructions and exchange short messages about routine tasks'
                ),
                'B1': _(
                    'understand the main points of clear speech and explain familiar work situations'
                ),
                'B2': _(
                    'follow detailed discussions in your field and communicate with ease'
                ),
                'C1': _(
                    'understand demanding discussions and express yourself fluently and precisely'
                ),
                'C2': _(
                    'understand virtually everything you hear or read and express subtle differences precisely'
                ),
            }
            row['conversation_expected'] = _(
                '%(language)s: %(description)s (European level %(level)s)'
            ) % {
                'language': language,
                'description': descriptions.get(value['level'], _('level to clarify')),
                'level': value['level'],
            }

    return rows


def question(row):
    kind, expected = row['kind'], row['conversation_expected']
    if kind == 'occupation':
        context = row['presented'].get('context', {})
        declared = row['presented'].get('declared', {})
        from eures_beta.matching.engine import occupation_set

        known_job = declared.get('project_mode') == 'occupation' and row[
            'reference'
        ] in occupation_set(declared.get('occupation_references') or [])
        introduction = _(
            'Thank you. This is a %(job)s job at %(employer)s in %(place)s.'
        ) % {
            'job': expected,
            'employer': context.get('companyName', ''),
            'place': context.get('city', ''),
        }
        return (
            introduction
            + ' '
            + (
                _(
                    'You had said you were looking for work in this occupation. Is that still the case?'
                )
                if known_job
                else _(
                    'Before we look at the conditions together, is this the kind of job you are currently looking for?'
                )
            )
        )
    if kind == 'technical_detail' and not offer_review_services.declared_activity(row):
        return _(
            'To be more specific about the work involved: %(activity)s. Can you do this independently, or would you need support or training?'
        ) % {'activity': expected}
    if kind in {'skill', 'technical_detail', 'offer_topic'}:
        if offer_review_services.declared_activity(row):
            return _(
                'In your questionnaire, you said you could do this: %(activity)s. Are you still comfortable doing it for this job?'
            ) % {'activity': expected}
        return _(
            'This job also involves %(activity)s. Is this something you have done before, or would you need support?'
        ) % {'activity': expected}
    declared = row['presented'].get('declared', {})
    prior = dict(row.get('declared', []))
    field = {
        'contract': 'contract_types',
        'working_time': 'working_time',
        'permit': 'licences_held',
    }.get(kind)
    if field and declared.get(field):
        from eures_beta.candidates.forms import MobilityForm

        fields = {**ConditionsForm.base_fields, **MobilityForm.base_fields}
        previous = str(prior.get(fields[field].label, ''))
        templates = {
            'contract': _(
                'For contracts, you had said: %(previous)s. This offer is for %(expected)s. Would that suit you for this job?'
            ),
            'working_time': _(
                'You had said you would accept %(previous)s. This job is for %(expected)s. Is that still compatible with what you want?'
            ),
            'permit': _(
                'You declared these licences: %(previous)s. This job requires %(expected)s. Do you have the licence needed for this job?'
            ),
        }
        return templates[kind] % {'previous': previous, 'expected': expected}
    if kind == 'schedule':
        slots = row['presented']['expected'].get('slots', [])
        if slots and all(
            period in declared.get('schedule_' + day, [])
            for day, period in (slot.split(':') for slot in slots)
        ):
            return _(
                'You had said you were available for %(hours)s. The job needs you at those times. Is that still possible?'
            ) % {'hours': expected}
        if slots and declared.get('schedule_preference') == 'specific':
            if declared.get('schedule_strict'):
                return _(
                    'The job requires %(hours)s. You had said you were not available at those times. Would it be possible for you now?'
                ) % {'hours': expected}
            return _(
                'The job requires %(hours)s. You had preferred other time slots. Would these hours still be possible for you?'
            ) % {'hours': expected}
        if slots and declared.get('schedule_preference') == 'varied':
            return _(
                'The job requires %(hours)s. You had said varied schedules suited you. Is that still possible?'
            ) % {'hours': expected}
    if kind == 'work_condition' and row['reference'] in declared.get(
        'working_conditions', []
    ):
        return _(
            'This job involves %(value)s. You had said you would accept this condition. Is that still possible?'
        ) % {'value': expected}
    if kind == 'availability' and declared.get('available_from'):
        from eures_beta.matching.presentation import readable_date

        deadline = row['presented']['expected'].get('latest_start')
        if deadline:
            return _(
                'You had said you could start from %(date)s. This job would need to start by %(deadline)s. Would that work for you?'
            ) % {
                'date': readable_date(str(declared['available_from'])),
                'deadline': readable_date(deadline),
            }

        return _(
            'You had said you could start from %(date)s. The requested start for this job is %(expected)s. Would you be available for that start?'
        ) % {
            'date': readable_date(str(declared['available_from'])),
            'expected': expected,
        }
    if kind == 'availability':
        if row['presented']['expected'].get('latest_start'):
            return offer_review_services.question_text(row)
        return _('The requested start is: %(value)s. Would you be available?') % {
            'value': expected
        }
    if kind == 'schedule' and offer_review_services.short_question(row):
        return str(offer_review_services.short_question(row))
    templates = {
        'schedule': _(
            'The offer states these hours: %(value)s. Would they work for you?'
        ),
        'working_time': _('The job is for %(value)s. Would that suit you?'),
        'work_condition': _('This job involves: %(value)s. Would that suit you?'),
        'contract': _('The contract offered is: %(value)s. Would you accept it?'),
        'salary': _(
            'The advertised pay is: %(value)s. Does that meet your expectations?'
        ),
        'mobility': _(
            'The job is based in %(value)s. Could you travel there for work?'
        ),
        'permit': _('The offer requires this licence: %(value)s. Do you have it?'),
        'language': _(
            'The language level requested is %(value)s. Could you work at that level?'
        ),
        'skill': _('Have you already done this at work: %(value)s?'),
        'technical_detail': _('Have you worked independently on: %(value)s?'),
        'offer_topic': _(
            'The description mentions “%(value)s”. Have you worked on this yourself, or would you need support?'
        ),
        'employer': _(
            '%(value)s is recruiting for this job. Would you like to work for them?'
        ),
    }
    return templates.get(kind, _('%(value)s: would that suit you?')) % {
        'value': expected
    }


def reservation_text(rows):
    """Describe actual reservations; do not turn a conditional answer into a refusal."""
    from eures_beta.candidates.forms import SCHEDULE_DAYS
    from django.utils.translation import get_language

    reservations = [
        r
        for r in rows
        if r.get('answer')
        and r['answer'].value != 'yes'
        and r['kind'] not in {'occupation', 'employer'}
    ]
    weekend_refused = any(
        r['kind'] == 'work_condition'
        and r['reference'] == 'weekend'
        and r['answer'].value == 'no'
        for r in reservations
    )
    points = []
    for row in reservations:
        kind = row['kind']
        expected = row['conversation_expected']
        if row['answer'].value != 'no':
            points.append(
                _('you would like to discuss: %(condition)s') % {'condition': expected}
            )
        elif kind == 'availability':
            points.append(_('you cannot start on the planned date'))
        elif kind == 'work_condition' and row['reference'] == 'weekend':
            points.append(_('you cannot work at weekends'))
        elif kind == 'schedule':
            slots = row['presented']['expected'].get('slots', [])
            if (
                weekend_refused
                and slots
                and all(slot.split(':')[0] in {'saturday', 'sunday'} for slot in slots)
            ):
                continue
            hours = []
            for slot in slots:
                day, period = slot.split(':')
                day_label = str(dict(SCHEDULE_DAYS)[day])
                if (get_language() or '').startswith('fr'):
                    day_label = day_label.lower()
                wording = {
                    'morning': _('on %(day)s mornings'),
                    'afternoon': _('on %(day)s afternoons'),
                    'evening': _('on %(day)s evenings'),
                    'night': _('on %(day)s nights'),
                }[period]
                hours.append(wording % {'day': day_label})
            points.append(
                _('you cannot work %(hours)s') % {'hours': ', '.join(hours) or expected}
            )
        elif kind == 'salary':
            points.append(_('the advertised pay does not suit you'))
        else:
            points.append(
                _('this requirement does not suit you: %(condition)s')
                % {'condition': expected}
            )
    points = list(dict.fromkeys(points))
    if not points:
        return ''
    joined = (
        points[0]
        if len(points) == 1
        else ', '.join(points[:-1]) + _(' and ') + points[-1]
    )
    return _('You told me that %(points)s.') % {'points': joined}
