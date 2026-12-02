"""Read exact guided-form values without guessing requirements from offer prose."""

from copy import deepcopy
from functools import lru_cache
import re

from django.utils import translation
from django.utils.translation import get_language_info, pgettext

from eures_beta.candidates.language_choices import LANGUAGE_CODES
from .offer_requirements import LEVELS, iso_date, number, validate_requirements


@lru_cache(maxsize=1)
def labels():
    languages, conditions, names = {}, {}, {}
    for locale in ('fr', 'en', 'de'):
        with translation.override(locale):
            for code in LANGUAGE_CODES:
                try:
                    info = get_language_info(code)
                except KeyError:
                    continue
                for name in (code, info['name'], str(info['name_translated'])):
                    names.setdefault(name.casefold(), set()).add(code)
            languages[
                str(
                    pgettext('employer languages', 'No particular language requirement')
                ).casefold()
            ] = []
            for key, message in (
                ('asap', 'As soon as possible'),
                ('date', 'On a specific date'),
                ('gross', 'Gross'),
                ('net', 'Net'),
                ('hour', 'Per hour'),
                ('month', 'Per month'),
                ('year', 'Per year'),
                ('exact', 'Fixed weekly hours'),
                ('variable', 'Variable weekly hours'),
                ('hours', 'Hours per week'),
                ('full', 'Full-time'),
                ('part', 'Part-time'),
            ):
                conditions[str(pgettext('employer conditions', message)).casefold()] = (
                    key
                )
    return languages, conditions, names


def guided_languages(text):
    none, _, names = labels()
    if text.casefold() in none:
        return []
    rows = []
    for item in text.split(';'):
        parts = item.strip().rsplit(' : ', 1)
        if len(parts) != 2 or parts[1] not in LEVELS:
            return None
        codes = names.get(parts[0].casefold(), set())
        if len(codes) != 1:
            return None
        code = next(iter(codes))
        if any(row['code'] == code for row in rows):
            return None
        rows.append({'code': code, 'level': parts[1]})
    return rows if 0 < len(rows) <= 20 else None


def text(value):
    return value.strip() if isinstance(value, str) else ''


def for_matching(data, explicit):
    """Explicit supplements win. Unrecognised/source-retaining text stays unknown.

    This projection never writes to the offer, calls a service, creates mandatory
    constraints, or derives occupations/skills/countries from titles and prose.
    """
    validate_requirements(explicit)
    result = deepcopy(explicit)
    clar = data.get('clarifications')
    clar = clar if isinstance(clar, dict) else {}
    _, terms, _ = labels()
    if 'languages' not in result:
        rows = guided_languages(text(clar.get('frenchLevel')))
        if rows is not None:
            result['languages'] = rows
    if 'country' not in result and data.get('country') in ('FR', 'LU', 'DE', 'BE'):
        result['country'] = data['country']
    if 'latest_start' not in result and 'start_asap' not in result:
        start = text(clar.get('startDate'))
        if terms.get(start.casefold()) == 'asap':
            result['start_asap'] = True
        else:
            parts = start.split(' · ')
            if (
                len(parts) == 2
                and terms.get(parts[0].casefold()) == 'date'
                and iso_date(parts[1])
            ):
                result['latest_start'] = parts[1]
    if 'salary' not in result:
        parts = text(clar.get('salary')).split(' · ')
        if len(parts) == 4:
            amounts = parts[0].split('–')
            basis, period = terms.get(parts[2].casefold()), terms.get(
                parts[3].casefold()
            )
            if (
                len(amounts) in (1, 2)
                and all(re.fullmatch(r'\d+(?:[.,]\d+)?', value) for value in amounts)
                and number(amounts[-1].replace(',', '.')) <= 10000000
                and number(amounts[0].replace(',', '.'))
                <= number(amounts[-1].replace(',', '.'))
                and parts[1] in ('EUR', 'GBP', 'CHF')
                and basis in ('gross', 'net')
                and period in ('hour', 'month', 'year')
            ):
                result['salary'] = dict(
                    maximum=amounts[-1].replace(',', '.'),
                    currency=parts[1],
                    basis=basis,
                    period=period,
                )
    hours = text(clar.get('hours')).split(' · ')
    if 'working_time' not in result and terms.get(hours[0].casefold()) in (
        'full',
        'part',
    ):
        result['working_time'] = terms[hours[0].casefold()]
    if (
        len(hours) in (3, 4, 5)
        and terms.get(hours[0].casefold()) in ('exact', 'variable')
        and terms.get(hours[2].casefold()) == 'hours'
    ):
        if 'weekly_hours' not in result and terms.get(hours[0].casefold()) == 'exact':
            value = hours[1].replace(',', '.')
            if re.fullmatch(r'\d+(?:\.\d+)?', value) and 0 < number(value) <= 168:
                result['weekly_hours'] = value
        if 'working_time' not in result and len(hours) >= 4:
            kind = terms.get(hours[3].casefold())
            if kind in ('full', 'part'):
                result['working_time'] = kind
    validate_requirements(result)
    return result
