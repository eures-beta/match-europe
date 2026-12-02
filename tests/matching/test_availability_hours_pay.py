from copy import deepcopy
from datetime import date

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import translation
from django.utils.translation import pgettext

from eures_beta.employers.matching_requirements import for_matching, labels
from eures_beta.employers.offer_requirements import validate_requirements
from eures_beta.matching.comparability import availability_bound
from eures_beta.matching.engine import evaluate, WEIGHTS
from eures_beta.matching.presentation import present


class AvailabilityHoursPayTests(SimpleTestCase):
    def test_fixed_weekly_hours_from_35_count_as_full_time(self):
        candidate = {'working_time': ['full']}
        for hours in ('35', '39', '35.01'):
            with self.subTest(hours=hours):
                row = self.row('working_time', candidate, {'weekly_hours': hours})
                self.assertEqual(row['state'], 'match')
                self.assertEqual(row['reason'], 'working_time_hours')
                self.assertEqual(row['expected'], 'full')
        for hours in ('34.99', None):
            self.assertEqual(
                self.row('working_time', candidate, {'weekly_hours': hours})['state'],
                'unknown',
            )
        self.assertEqual(
            self.row(
                'working_time',
                candidate,
                {'weekly_hours': '39', 'working_time': 'part'},
            )['state'],
            'unknown',
        )
        self.assertEqual(
            self.row(
                'working_time', {'working_time': ['part']}, {'weekly_hours': '39'}
            )['state'],
            'unknown',
        )

    def test_old_39_hour_guided_answer_now_matches_full_time(self):
        requirements = for_matching(
            {
                'clarifications': {
                    'hours': 'Nombre d’heures fixe · 39 · Heures par semaine · Journée'
                }
            },
            {},
        )
        row = self.row('working_time', {'working_time': ['full']}, requirements)
        self.assertEqual(row['state'], 'match')
        variable = for_matching(
            {
                'clarifications': {
                    'hours': 'Variable weekly hours · 35–39 · Hours per week'
                }
            },
            {},
        )
        self.assertEqual(
            self.row('working_time', {'working_time': ['full']}, variable)['state'],
            'unknown',
        )

    def test_explicit_salary_discussion_awards_all_five_points(self):
        salary = {
            'maximum': '2600',
            'currency': 'EUR',
            'period': 'month',
            'basis': 'net',
        }
        for requirements in ({}, {'salary': salary, 'weekly_hours': '39'}):
            with self.subTest(requirements=requirements):
                result = evaluate(
                    {'salary_preference': 'discuss'},
                    {},
                    requirements,
                    today=date(2026, 12, 2),
                )
                row = next(row for row in result['rows'] if row['key'] == 'salary')
                self.assertEqual(
                    (row['state'], row['reason']), ('match', 'salary_discuss')
                )
                self.assertEqual(
                    next(d for d in result['dimensions'] if d['key'] == 'salary')[
                        'established'
                    ],
                    5,
                )
                self.assertNotIn(
                    'salary', [question['key'] for question in result['questions']]
                )
                for language in ('fr', 'en', 'de'):
                    with translation.override(language):
                        displayed = next(
                            row
                            for row in present(result, language)['rows']
                            if row['key'] == 'salary'
                        )
                        self.assertTrue(displayed['declared_label'])
                        self.assertIn('5', str(displayed['explanation']))
                        if requirements:
                            self.assertIn('2600', displayed['expected_label'])

    def test_missing_salary_preference_does_not_mean_discussion(self):
        for preference in (None, '', 'minimum'):
            with self.subTest(preference=preference):
                row = self.row('salary', {'salary_preference': preference}, {})
                self.assertEqual(row['state'], 'unknown')

    def row(self, key, candidate, requirements):
        result = evaluate(candidate, {}, requirements, today=date(2026, 12, 2))
        return next(row for row in result['rows'] if row['key'] == key)

    def test_calendar_windows_are_anchored_and_clipped_to_month_end(self):
        for mode, anchor, expected in (
            ('month', '2027-01-31', date(2027, 2, 28)),
            ('month', '2028-01-31', date(2028, 2, 29)),
            ('three_months', '2026-11-30', date(2027, 2, 28)),
        ):
            self.assertEqual(
                availability_bound(
                    {'availability': mode, 'availability_declared_on': anchor}
                ),
                expected,
            )
        self.assertIsNone(availability_bound({'availability': 'month'}))

    def test_window_establishes_later_deadline_but_never_invents_earliest_start(self):
        candidate = {'availability': 'month', 'availability_declared_on': '2026-12-02'}
        for deadline, state in [('2027-01-02', 'match'), ('2027-01-01', 'unknown')]:
            row = self.row(
                'availability',
                candidate,
                {'latest_start': deadline, 'start_mandatory': True},
            )
            self.assertEqual(row['state'], state)
            self.assertFalse(row['blocking'])
            self.assertEqual(row['declared'], '2027-01-02')
        self.assertEqual(
            self.row(
                'availability',
                {'availability': 'month'},
                {'latest_start': '2027-05-01'},
            )['state'],
            'unknown',
        )

    def test_working_time_only_credits_an_explicitly_accepted_arrangement(self):
        for accepted, offered, state in [
            (['full'], 'full', 'match'),
            (['full', 'part'], 'part', 'match'),
            (['full'], 'part', 'unknown'),
            (['discuss'], 'full', 'unknown'),
        ]:
            row = self.row(
                'working_time', {'working_time': accepted}, {'working_time': offered}
            )
            self.assertEqual(row['state'], state)
            self.assertFalse(row['blocking'])
        self.assertEqual(WEIGHTS['conditions'], 15)

    def test_pay_uses_declared_duration_on_each_side_and_no_rounded_threshold(self):
        candidate = {
            'salary_preference': 'minimum',
            'salary_amount': '2600',
            'salary_period': 'month',
            'salary_currency': 'EUR',
            'salary_basis': 'gross',
            'salary_weekly_hours': '40',
        }
        requirements = {
            'weekly_hours': '40',
            'salary': {
                'maximum': '15',
                'period': 'hour',
                'currency': 'EUR',
                'basis': 'gross',
            },
        }
        self.assertEqual(self.row('salary', candidate, requirements)['state'], 'match')
        candidate['salary_amount'] = '2600.01'
        self.assertEqual(
            self.row('salary', candidate, requirements)['state'], 'mismatch'
        )
        candidate.update(salary_amount='15', salary_period='hour')
        requirements.update(
            weekly_hours='20',
            salary={**requirements['salary'], 'maximum': '1300', 'period': 'month'},
        )
        self.assertEqual(self.row('salary', candidate, requirements)['state'], 'match')
        requirements['salary']['maximum'] = '1299.99'
        self.assertEqual(
            self.row('salary', candidate, requirements)['state'], 'mismatch'
        )
        self.assertFalse(self.row('salary', candidate, requirements)['blocking'])

    def test_missing_hours_currency_or_basis_leave_pay_unknown(self):
        candidate = {
            'salary_preference': 'minimum',
            'salary_amount': '2000',
            'salary_period': 'month',
            'salary_currency': 'EUR',
            'salary_basis': 'net',
        }
        salary = {
            'maximum': '3000',
            'period': 'month',
            'currency': 'EUR',
            'basis': 'net',
        }
        self.assertEqual(
            self.row('salary', candidate, {'salary': salary, 'weekly_hours': '35'})[
                'state'
            ],
            'unknown',
        )
        candidate['salary_weekly_hours'] = '35'
        for patch in ({}, {'currency': 'CHF'}, {'basis': 'gross'}):
            state = 'match' if not patch else 'unknown'
            self.assertEqual(
                self.row(
                    'salary',
                    candidate,
                    {'salary': {**salary, **patch}, 'weekly_hours': '35'},
                )['state'],
                state,
            )

    def test_annual_monthly_pay_never_prorates_a_periodic_income_floor(self):
        candidate = {
            'salary_preference': 'minimum',
            'salary_amount': '24000',
            'salary_period': 'year',
            'salary_currency': 'EUR',
            'salary_basis': 'gross',
            'salary_weekly_hours': '40',
        }
        salary = {
            'maximum': '1000',
            'period': 'month',
            'currency': 'EUR',
            'basis': 'gross',
        }
        self.assertEqual(
            self.row('salary', candidate, {'salary': salary, 'weekly_hours': '20'})[
                'state'
            ],
            'unknown',
        )

        salary['maximum'] = '2000'
        self.assertEqual(
            self.row('salary', candidate, {'salary': salary, 'weekly_hours': '40'})[
                'state'
            ],
            'match',
        )
        salary.update(maximum='15', period='hour')
        self.assertEqual(
            self.row('salary', candidate, {'salary': salary})['state'], 'unknown'
        )

    def test_guided_duration_and_arrangement_roundtrip_in_three_languages(self):
        labels.cache_clear()
        for language in ('fr', 'en', 'de'):
            with self.subTest(language=language), translation.override(language):
                term = lambda value: pgettext('employer conditions', value)
                data = {
                    'clarifications': {
                        'hours': f"{term('Fixed weekly hours')} · 35 · {term('Hours per week')} · {term('Full-time')}"
                    }
                }
                before = deepcopy(data)
                self.assertEqual(
                    for_matching(data, {}),
                    {'weekly_hours': '35', 'working_time': 'full'},
                )
                self.assertEqual(data, before)
                data['clarifications']['hours'] = term('Part-time')
                self.assertEqual(for_matching(data, {}), {'working_time': 'part'})
        self.assertEqual(
            for_matching(
                {'clarifications': {'hours': '35 hours, probably full time'}}, {}
            ),
            {},
        )
        variable = {
            'clarifications': {
                'hours': 'Variable weekly hours · 20–30 · Hours per week · Part-time'
            }
        }
        self.assertEqual(for_matching(variable, {}), {'working_time': 'part'})

    def test_invalid_durations_and_working_time_are_rejected(self):
        for value in (0, -1, 169, 'NaN', 'Infinity', True):
            with self.assertRaises(ValidationError):
                validate_requirements({'weekly_hours': value})
        with self.assertRaises(ValidationError):
            validate_requirements({'working_time': '35'})
