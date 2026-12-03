from copy import deepcopy
from datetime import date
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import translation
from django.utils.translation import pgettext

from eures_beta.employers.matching_requirements import for_matching, guided_languages
from eures_beta.employers.offer_validation import clean_data
from eures_beta.matching.engine import evaluate
from eures_beta.matching.presentation import present
from eures_beta.matching import services
from eures_beta.matching.models import CandidateOfferMatch


class DeclaredOfferDataTests(SimpleTestCase):
    def test_malformed_historical_clarifications_stay_unknown(self):
        for clar in (
            None,
            [],
            'source',
            {'frenchLevel': None, 'salary': [], 'startDate': False},
        ):
            with self.subTest(clar=clar):
                self.assertEqual(for_matching({'clarifications': clar}, {}), {})

    def test_guided_values_are_connected_in_every_interface_language(self):
        for language in ('fr', 'en', 'de'):
            with self.subTest(language=language), translation.override(language):
                term = lambda message: pgettext('employer conditions', message)
                data = {
                    'country': 'FR',
                    'clarifications': {
                        'startDate': term('As soon as possible'),
                        'frenchLevel': {
                            'fr': 'français',
                            'en': 'French',
                            'de': 'Französisch',
                        }[language]
                        + ' : C2',
                        'salary': '20–25 · EUR · '
                        + term('Gross')
                        + ' · '
                        + term('Per hour'),
                    },
                }
                before = deepcopy(data)
                req = for_matching(data, {})
                self.assertEqual(req['languages'], [{'code': 'fr', 'level': 'C2'}])
                self.assertEqual(req['country'], 'FR')
                self.assertTrue(req['start_asap'])
                self.assertEqual(
                    req['salary'],
                    {
                        'maximum': '25',
                        'currency': 'EUR',
                        'period': 'hour',
                        'basis': 'gross',
                    },
                )
                result = evaluate(
                    {'availability': 'now'}, data, req, today=date(2026, 12, 2)
                )
                row = next(
                    r
                    for r in present(result, language)['rows']
                    if r['key'] == 'availability'
                )
                self.assertEqual(row['state'], 'match')
                self.assertEqual(row['expected_label'], term('As soon as possible'))
                self.assertEqual(data, before)

    def test_supplements_override_guided_values_including_explicit_no_requirement(self):
        explicit = {
            'languages': [],
            'country': 'LU',
            'latest_start': '2027-01-01',
            'start_mandatory': True,
        }
        before = deepcopy(explicit)
        self.assertEqual(
            for_matching(
                {
                    'country': 'FR',
                    'clarifications': {
                        'frenchLevel': 'French : C2',
                        'startDate': 'As soon as possible',
                    },
                },
                explicit,
            ),
            explicit,
        )
        self.assertEqual(explicit, before)

    def test_free_or_ambiguous_text_never_creates_constraints(self):
        for clar in (
            {'frenchLevel': 'French fluent, C2 preferred'},
            {'frenchLevel': 'French : C2 | Source : English preferred'},
            {'frenchLevel': 'French : C2; French : B1'},
            {'salary': '20–10 · EUR · Gross · Per hour'},
            {'salary': '25 euros par heure'},
            {'startDate': 'ASAP, ideally next week'},
            {'startDate': 'From a flexible date · 2027-01-01'},
        ):
            with self.subTest(clar=clar):
                self.assertEqual(
                    for_matching(
                        {'clarifications': clar, 'city': 'Paris', 'country': 'France'},
                        {},
                    ),
                    {},
                )
        self.assertEqual(guided_languages(''), None)

    def test_no_language_requirement_is_not_a_guessed_language_level(self):
        for language in ('fr', 'en', 'de'):
            with translation.override(language):
                text = pgettext(
                    'employer languages', 'No particular language requirement'
                )
                self.assertEqual(
                    for_matching({'clarifications': {'frenchLevel': text}}, {}),
                    {'languages': []},
                )

    def test_specific_date_is_read_without_inventing_a_mandatory_deadline(self):
        self.assertEqual(
            for_matching(
                {'clarifications': {'startDate': 'On a specific date · 2027-01-01'}}, {}
            ),
            {'latest_start': '2027-01-01'},
        )
        self.assertEqual(
            for_matching(
                {'clarifications': {'startDate': 'On a specific date · 2027-02-31'}}, {}
            ),
            {},
        )

    def test_immediate_preference_never_blocks_a_candidate_available_later(self):
        result = evaluate(
            {'availability': 'date', 'available_from': '2027-01-01'},
            {},
            {'start_asap': True},
            today=date(2026, 12, 2),
        )
        row = next(r for r in result['rows'] if r['key'] == 'availability')
        self.assertEqual(row['state'], 'unknown')
        self.assertFalse(result['blocked'])

    def test_saved_country_code_survives_validation_without_geographic_inference(self):
        self.assertEqual(clean_data({'country': 'FR'})['country'], 'FR')
        self.assertNotIn(
            'country',
            for_matching(
                {'city': 'Paris, France', 'geo': {'label': 'Paris, France'}}, {}
            ),
        )

    def test_heating_example_credits_only_actual_declarations(self):
        candidate = {
            'occupation_references': [
                'esco:http://data.europa.eu/esco/occupation/7259dc48-004a-4ceb-aa4e-5bbd548c2397'
            ],
            'availability': 'now',
            'contract_types': ['temporary'],
            'licences_held': ['B'],
            'desired_countries': ['FR', 'LU'],
            'occupation_skills': {'job': {'skills': ['declared-skill']}},
        }
        offer = {
            'occupation': {'rome_codes': ['I1316']},
            'contractType': 'TEMPORARY_WORK',
            'requirements': {
                'permitRequired': 'yes',
                'permits': ['B'],
                'workConditions': ['travel'],
            },
            'clarifications': {
                'startDate': 'As soon as possible',
                'frenchLevel': 'French : C2',
            },
        }
        result = evaluate(
            candidate, offer, for_matching(offer, {}), today=date(2026, 12, 2)
        )
        self.assertEqual(result['established'], 12.5)
        states = {row['key']: row['state'] for row in result['rows']}
        for key in ('occupation', 'skills', 'language', 'mobility', 'salary'):
            self.assertEqual(states[key], 'unknown')
        self.assertFalse(result['blocked'])


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True, DJANGO_ENVIRONMENT='local', EMAIL_DELIVERY_ENABLED=False
)
class SavedOfferProjectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_matching_trial', stdout=StringIO())

    def test_calculation_reads_saved_clarifications_without_rewriting_objects_or_decisions(
        self,
    ):
        match = CandidateOfferMatch.objects.select_related('candidate', 'offer').get(
            candidate__user__email='compatible@matching-trial.invalid'
        )
        match.offer.structured_requirements = {}
        match.offer.data['clarifications'] = {
            'frenchLevel': 'French : C2',
            'startDate': 'As soon as possible',
        }
        match.offer.data['country'] = 'FR'
        match.offer.save()
        before_offer = deepcopy(match.offer.data)
        before_candidate = {
            field.attname: deepcopy(getattr(match.candidate, field.attname))
            for field in match.candidate._meta.fields
        }
        before_decision = match.decision
        for environment in ('local', 'preview', 'production'):
            with (
                self.subTest(environment=environment),
                self.settings(DJANGO_ENVIRONMENT=environment),
            ):
                data, _ = services.snapshot(match, match.candidate, match.offer)
                self.assertEqual(
                    data['requirements']['languages'], [{'code': 'fr', 'level': 'C2'}]
                )
                self.assertEqual(data['requirements']['country'], 'FR')
                self.assertTrue(data['requirements']['start_asap'])
                evaluation = services.calculate(match.candidate, match.offer)
                self.assertEqual(
                    next(
                        row
                        for row in evaluation.result['rows']
                        if row['key'] == 'language'
                    )['expected'],
                    'C2',
                )
        match.offer.refresh_from_db()
        match.refresh_from_db()
        self.assertEqual(match.offer.data, before_offer)
        self.assertEqual(match.offer.structured_requirements, {})
        match.candidate.refresh_from_db()
        self.assertEqual(
            {
                field.attname: getattr(match.candidate, field.attname)
                for field in match.candidate._meta.fields
            },
            before_candidate,
        )
        self.assertEqual(match.decision, before_decision)
