"""Deterministic local experiment. No ORM, inference, messaging or side effects."""

from datetime import date
from decimal import Decimal, InvalidOperation

VERSION = 'job-details-confirmations-v9'
# Experimental point budget only: neither calibrated nor used for rejection/ranking.
WEIGHTS = {
    'occupation': 10,
    'skills': 40,
    'languages': 15,
    'mobility': 15,
    'conditions': 15,
    'salary': 5,
}
LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
PERIODS = ('morning', 'afternoon', 'evening', 'night')


def skill_set(value):
    return {
        uri
        for selection in (value or {}).values()
        for uri in selection.get('skills', [])
    }


def occupation_set(references):
    """Only recognised references and the conservative official aliases count."""
    from eures_beta.occupations.unified import canonical

    result = set()
    for reference in references:
        try:
            result.add(canonical(reference))
        except ValueError:
            continue
    return result


def iso_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def related_occupation_codes(desired, offered):
    """Shared official ROME links are discussion evidence, never equivalence."""
    from eures_beta.occupations.catalog import occupation_index, rome_fiches

    jobs, fiches = occupation_index(), rome_fiches()

    def codes(references):
        result = set()
        for reference in references:
            if reference.startswith('rome:'):
                result.add(reference[5:])
            else:
                for link in jobs.get(reference, {}).get('rome', []):
                    if link.get('relation') in (
                        'skos:exactMatch',
                        'skos:closeMatch',
                        'skos:broadMatch',
                        'skos:narrowMatch',
                    ):
                        result.update(link.get('ficheCodes', []))
        return result & fiches.keys()

    return sorted(codes(desired) & codes(offered)) if desired and offered else []


def number(value):
    try:
        result = Decimal(str(value))
        return result if result.is_finite() and result >= 0 else None
    except (InvalidOperation, TypeError, ValueError):
        return None


def evaluate(
    candidate, offer, requirements=None, facts=None, *, today, confirmations=None
):
    """Use explicit structured declarations only; blank/unchecked is never a refusal.

    requirements/facts are local supplements, not inferred from free text.
    All required schedule slots mean mandatory attendance, not alternative shifts.
    """
    requirements, facts = requirements or {}, facts or {}
    rows = []

    def add(
        key,
        dimension,
        state='unknown',
        reason='missing',
        *,
        blocking=False,
        reference='',
        expected='',
        declared='',
    ):
        rows.append(
            dict(
                key=key,
                dimension=dimension,
                state=state,
                reason=reason,
                blocking=blocking,
                reference=reference,
                expected=expected,
                declared=declared,
            )
        )

    selections = offer.get('occupationSkills') or {}
    from eures_beta.occupations.unified import canonical

    occupation = offer.get('occupation') or {}
    offered_jobs = occupation_set(
        list(occupation.get('uris') or [])
        + ['rome:' + code for code in occupation.get('rome_codes') or []]
    )
    desired_jobs = (
        occupation_set(candidate.get('occupation_references') or [])
        if candidate.get('project_mode', 'occupation') != 'open'
        else set()
    )
    common_jobs = offered_jobs & desired_jobs
    remembered = {
        key: value['value']
        for key, value in (candidate.get('matching_answers') or {}).items()
    }
    remembered_jobs = {
        ref for ref in offered_jobs if remembered.get('occupation:' + ref) == 'yes'
    }
    common_jobs |= remembered_jobs
    related_codes = (
        related_occupation_codes(desired_jobs, offered_jobs) if not common_jobs else []
    )
    add(
        'occupation',
        'occupation',
        'match' if common_jobs else 'unknown',
        (
            'occupation_interest'
            if common_jobs
            else ('occupation_related' if related_codes else 'occupation_unconfirmed')
        ),
        expected=sorted(offered_jobs),
        declared=sorted(desired_jobs),
        reference=next(
            iter(
                sorted(common_jobs or (offered_jobs if len(offered_jobs) == 1 else []))
            ),
            '',
        ),
    )
    rows[-1]['related_rome_codes'] = related_codes
    if related_codes:
        rows[-1]['credit'] = 0.5

    occupations = {}
    for key, selection in selections.items():
        try:
            key = canonical(key)
        except ValueError:
            pass
        occupations.setdefault(key, set()).update(selection.get('skills') or [])
    for key in offered_jobs:
        occupations.setdefault(key, set())
    # Only priorities shared by every selected job are unambiguous here.
    shared_priorities = (
        set.intersection(*occupations.values()) if occupations else set()
    )
    expected = skill_set(selections)
    acquired = set(candidate.get('acquired_skills') or []) | skill_set(
        candidate.get('occupation_skills')
    )
    learning = set(candidate.get('learning_activities') or [])
    if not expected:
        add('skills', 'skills')
    else:
        for uri in sorted(expected):
            # Several occupations can represent alternatives: do not merge requirements.
            if len(occupations) > 1 and uri not in shared_priorities:
                add('skill', 'skills', reason='alternative_occupations', reference=uri)
            elif uri in acquired:
                add('skill', 'skills', 'match', 'declared', reference=uri)
            else:
                add(
                    'skill',
                    'skills',
                    reason='learning' if uri in learning else 'not_declared',
                    reference=uri,
                )

    expected_languages = requirements.get('languages')
    actual_languages = {
        x['code']: x['level']
        for x in candidate.get('language_skills', {}).get('languages', [])
    }
    if expected_languages == []:
        add('languages', 'languages', 'not_applicable', 'no_requirement')
    elif not expected_languages:
        add('languages', 'languages')
    else:
        for item in expected_languages:
            code, level = item['code'], item['level']
            actual = actual_languages.get(code)
            state = (
                'unknown'
                if actual not in LEVELS
                else (
                    'match'
                    if LEVELS.index(actual) >= LEVELS.index(level)
                    else 'mismatch'
                )
            )
            add(
                'language',
                'languages',
                state,
                'language_level',
                reference=code,
                expected=level,
                declared=actual or '',
            )

    country = requirements.get('country')
    if country and country in candidate.get('desired_countries', []):
        add('mobility', 'mobility', 'match', 'country_preference', reference=country)
    else:
        add('mobility', 'mobility', reason='country_unconfirmed')

    deadline = iso_date(requirements.get('latest_start'))
    from .comparability import availability_bound, pay_comparison

    bound = availability_bound(candidate)
    start = (
        iso_date(candidate.get('available_from'))
        if candidate.get('availability') == 'date'
        else (today if candidate.get('availability') == 'now' else None)
    )
    if deadline and bound:
        add(
            'availability',
            'conditions',
            'match' if bound <= deadline else 'unknown',
            'availability_window',
            expected=str(deadline),
            declared=str(bound),
        )
    elif deadline and start:
        conflict = start > deadline
        add(
            'availability',
            'conditions',
            'mismatch' if conflict else 'match',
            'start_date',
            blocking=conflict and requirements.get('start_mandatory') is True,
            expected=str(deadline),
            declared=str(start),
        )
    elif (
        requirements.get('start_asap') is True
        and candidate.get('availability') == 'now'
    ):
        add(
            'availability',
            'conditions',
            'match',
            'declared',
            expected='asap',
            declared='asap',
        )
    else:
        add('availability', 'conditions', reason='date_unconfirmed')

    required_slots = set(requirements.get('schedule') or [])
    declared_slots = {
        day + ':' + slot
        for day in DAYS
        for slot in candidate.get('schedule_' + day, [])
    }
    if required_slots and candidate.get('schedule_preference') == 'specific':
        if required_slots <= declared_slots:
            add(
                'schedule',
                'conditions',
                'match',
                'schedule',
                expected=','.join(sorted(required_slots)),
                declared=','.join(sorted(declared_slots)),
            )
        elif candidate.get('schedule_strict') is True:
            add(
                'schedule',
                'conditions',
                'mismatch',
                'schedule',
                blocking=requirements.get('schedule_mandatory') is True,
                expected=','.join(sorted(required_slots)),
                declared=','.join(sorted(declared_slots)),
            )
        else:
            add('schedule', 'conditions', reason='schedule_unconfirmed')
    else:
        add('schedule', 'conditions', reason='schedule_unconfirmed')

    employer_permits = offer.get('requirements', {})
    permits = set(employer_permits.get('permits') or [])
    held = set(candidate.get('licences_held') or [])
    absent = set(facts.get('licences_not_held_at_start') or []) - held
    if employer_permits.get('permitRequired') == 'no' and not permits:
        add('permits', 'conditions', 'not_applicable', 'no_requirement')
    elif employer_permits.get('permitRequired') == 'yes' and permits:
        for permit in sorted(permits):
            if permit == 'other':
                add('permit', 'conditions', reason='other_permit', reference=permit)
            elif permit in held:
                add('permit', 'conditions', 'match', 'declared', reference=permit)
            elif permit in absent:
                add(
                    'permit',
                    'conditions',
                    'mismatch',
                    'explicit_absence',
                    blocking=permit in requirements.get('mandatory_permits', []),
                    reference=permit,
                )
            else:
                add('permit', 'conditions', reason='not_declared', reference=permit)
    else:
        add('permits', 'conditions')

    expected_conditions = set(employer_permits.get('workConditions') or []) - {
        'unknown',
        'none',
    }
    accepted_conditions = set(candidate.get('working_conditions') or []) - {
        'discuss',
        'none',
    }
    if employer_permits.get('workConditions') == ['none']:
        add('work_conditions', 'conditions', 'not_applicable', 'no_requirement')
    elif expected_conditions:
        for condition in sorted(expected_conditions):
            add(
                'work_condition',
                'conditions',
                'match' if condition in accepted_conditions else 'unknown',
                'declared' if condition in accepted_conditions else 'not_declared',
                reference=condition,
            )
    else:
        add('work_conditions', 'conditions')

    contracts = {
        'PERMANENT_CONTRACT': 'permanent',
        'FIXED_TERM_CONTRACT': 'fixed',
        'TEMPORARY_WORK': 'temporary',
        'APPRENTICESHIP': 'apprenticeship',
    }
    contract = contracts.get(offer.get('contractType'))
    if contract and contract in candidate.get('contract_types', []):
        add('contract', 'conditions', 'match', 'declared', reference=contract)
    else:
        add('contract', 'conditions', reason='contract_unconfirmed')

    working_time = requirements.get('working_time')
    hours = number(requirements.get('weekly_hours'))
    derived_full_time = not working_time and hours is not None and hours >= 35
    if derived_full_time:
        working_time = 'full'
    accepted_time = candidate.get('working_time') or []
    add(
        'working_time',
        'conditions',
        'match' if working_time and working_time in accepted_time else 'unknown',
        (
            ('working_time_hours' if derived_full_time else 'working_time')
            if working_time and working_time in accepted_time
            else 'working_time_unconfirmed'
        ),
        expected=working_time or '',
        declared=','.join(accepted_time),
    )

    salary = requirements.get('salary') or {}
    minimum = number(candidate.get('salary_amount'))
    maximum = number(salary.get('maximum'))
    comparison = pay_comparison(candidate, salary, requirements.get('weekly_hours'))
    if candidate.get('salary_preference') == 'discuss':
        add(
            'salary',
            'salary',
            'match',
            'salary_discuss',
            expected=(
                dict(
                    amount=str(maximum),
                    period=salary.get('period'),
                    basis=salary.get('basis'),
                    weekly_hours=str(requirements.get('weekly_hours') or ''),
                )
                if maximum is not None
                else ''
            ),
            declared='discuss',
            reference=salary.get('currency', ''),
        )
    elif comparison is not None:
        add(
            'salary',
            'salary',
            'match' if comparison else 'mismatch',
            (
                'salary_comparison'
                if candidate.get('salary_period') == salary.get('period') == 'hour'
                else 'salary_normalized'
            ),
            expected=(
                str(maximum)
                if candidate.get('salary_period') == salary.get('period') == 'hour'
                else dict(
                    amount=str(maximum),
                    period=salary.get('period'),
                    basis=salary.get('basis'),
                    weekly_hours=str(requirements.get('weekly_hours') or ''),
                )
            ),
            declared=(
                str(minimum)
                if candidate.get('salary_period') == salary.get('period') == 'hour'
                else dict(
                    amount=str(minimum),
                    period=candidate.get('salary_period'),
                    basis=candidate.get('salary_basis'),
                    weekly_hours=str(candidate.get('salary_weekly_hours') or ''),
                )
            ),
            reference=salary['currency'],
        )
    else:
        add('salary', 'salary', reason='salary_unconfirmed')

    technical_details = []
    from eures_beta.skills.job_details import catalogue as detail_catalogue
    from eures_beta.occupations.unified import canonical

    candidate_details = {
        canonical(ref): values
        for ref, values in (candidate.get('technical_details') or {}).items()
    }
    for ref, values in (offer.get('technicalDetails') or {}).items():
        ref = canonical(ref)
        catalogue = detail_catalogue(ref)
        for key, requirement in values.items():
            if key not in catalogue:
                continue
            experience = candidate_details.get(ref, {}).get(key, '')
            technical_details.append(
                dict(
                    key='technical_detail',
                    reference=key,
                    dimension='details',
                    state=(
                        'match'
                        if experience == 'independent'
                        else (
                            'mismatch' if experience == 'not_practised' else 'unknown'
                        )
                    ),
                    reason='technical_experience',
                    blocking=False,
                    expected={'occupation': ref, 'requirement': requirement},
                    declared=experience,
                )
            )
            technical_details[-1]['confirmation_key'] = (
                'technical_detail:' + key + ':' + ref
            )
    for row in [*rows, *technical_details]:
        key = row['key'] + ':' + row['reference']
        confirmation_key = row.get('confirmation_key', key)
        value = (confirmations or {}).get(confirmation_key, remembered.get(key))
        if row['key'] == 'schedule' and required_slots:
            slot_values = [
                (confirmations or {}).get('schedule:' + slot) for slot in required_slots
            ]
            if 'no' in slot_values:
                value = 'no'
            elif all(item == 'yes' for item in slot_values):
                value = 'yes'
            elif any(slot_values):
                value = 'clarify'
        # A current structured detail declaration takes precedence over an older general reply.
        if (
            row['key'] == 'technical_detail'
            and row['declared']
            and confirmation_key not in (confirmations or {})
        ):
            continue
        if value in ('yes', 'no'):
            row.update(
                state='match' if value == 'yes' else 'mismatch',
                reason=(
                    'confirmed_in_conversation' if value == 'yes' else 'declared_gap'
                ),
                credit=0,
            )
            if value == 'yes':
                row['blocking'] = False
            else:
                row['blocking'] = bool(
                    (
                        row['key'] == 'availability'
                        and requirements.get('start_mandatory')
                    )
                    or (
                        row['key'] == 'schedule'
                        and requirements.get('schedule_mandatory')
                    )
                    or (
                        row['key'] == 'permit'
                        and row['reference']
                        in requirements.get('mandatory_permits', [])
                    )
                )
        elif value in ('conditional', 'clarify', 'changed'):
            row.update(state='unknown', reason='confirmation_needed', blocking=False)
    dimensions = []
    for dimension, weight in WEIGHTS.items():
        group = [row for row in rows if row['dimension'] == dimension]
        active = [row for row in group if row['state'] != 'not_applicable']
        # A missing or inapplicable item never earns points. No renormalisation.
        unit = Decimal(weight) / len(group)
        low = sum(
            (
                (
                    unit
                    if row['state'] == 'match'
                    else unit * Decimal(str(row.get('credit', 0)))
                )
                for row in group
            ),
            Decimal(0),
        )
        unknown = sum(
            (
                unit * (1 - Decimal(str(row.get('credit', 0))))
                for row in group
                if row['state'] == 'unknown'
            ),
            Decimal(0),
        )
        dimensions.append(
            dict(
                key=dimension,
                weight=weight,
                established=float(round(low, 2)),
                unresolved=float(round(unknown, 2)),
                evaluated=sum(row['state'] in ('match', 'mismatch') for row in active),
                applicable=len(active),
            )
        )
    established = round(sum(x['established'] for x in dimensions), 2)
    unresolved = round(sum(x['unresolved'] for x in dimensions), 2)
    blocked = any(row['blocking'] for row in rows)
    matched = sum(row['state'] == 'match' for row in rows)
    provisional = sum(
        row['state'] == 'unknown' and row.get('credit', 0) > 0 for row in rows
    )
    return dict(
        version=VERSION,
        experimental=True,
        rows=rows,
        technical_details=technical_details,
        dimensions=dimensions,
        established=established,
        unresolved=unresolved,
        blocked=blocked,
        matched=matched,
        provisional=provisional,
        status=(
            'blocked'
            if blocked
            else ('review' if matched or provisional else 'insufficient')
        ),
        # These question codes are for later conversation tooling; no messages sent.
        questions=[
            dict(key=row['key'], reference=row['reference'], reason=row['reason'])
            for row in rows
            if row['state'] == 'unknown'
        ],
    )
