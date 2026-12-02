"""Calendar bounds and pay arithmetic using declared inputs only."""

from calendar import monthrange
from datetime import date
from decimal import Decimal

from eures_beta.employers.offer_requirements import iso_date, number


def availability_bound(candidate):
    months = {'month': 1, 'three_months': 3}.get(candidate.get('availability'))
    anchor = iso_date(candidate.get('availability_declared_on'))
    if not months or not anchor:
        return None
    index = anchor.year * 12 + anchor.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(anchor.day, monthrange(year, month)[1]))


def hourly_ratio(amount, period, hours):
    """Numerator/denominator avoids rounding a threshold before comparison."""
    if period == 'hour':
        return amount, Decimal(1)
    hours = number(hours)
    if period not in ('month', 'year') or hours is None or not 0 < hours <= 168:
        return None
    return amount * (12 if period == 'month' else 1), hours * 52


def pay_comparison(candidate, salary, weekly_hours):
    minimum, maximum = number(candidate.get('salary_amount')), number(
        salary.get('maximum')
    )
    if (
        candidate.get('salary_preference') != 'minimum'
        or minimum is None
        or maximum is None
    ):
        return None
    if any(
        not salary.get(key) or candidate.get('salary_' + key) != salary[key]
        for key in ('currency', 'basis')
    ):
        return None
    # A periodic income floor is not permission to prorate it to another workload.
    if candidate.get('salary_period') != 'hour':
        declared_hours = number(candidate.get('salary_weekly_hours'))
        offered_hours = number(weekly_hours)
        if declared_hours is None or offered_hours != declared_hours:
            return None
    actual = hourly_ratio(
        minimum, candidate.get('salary_period'), candidate.get('salary_weekly_hours')
    )
    offered = hourly_ratio(maximum, salary.get('period'), weekly_hours)
    if not actual or not offered:
        return None
    return actual[0] * offered[1] <= offered[0] * actual[1]
