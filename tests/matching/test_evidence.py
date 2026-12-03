from copy import deepcopy
from datetime import date

from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils import translation

from eures_beta.matching.engine import evaluate
from eures_beta.matching.presentation import present


class MatchingEvidenceTests(SimpleTestCase):
    HEATING = (
        'http://data.europa.eu/esco/occupation/7259dc48-004a-4ceb-aa4e-5bbd548c2397'
    )
    HVAC = 'http://data.europa.eu/esco/occupation/3ce9c89d-6f1a-48b5-942d-386e46e2fd06'

    def test_related_heating_occupations_have_five_provisional_points(self):
        candidate = {
            'occupation_references': ['esco:' + self.HEATING],
            'availability': 'now',
            'licences_held': ['B'],
            'contract_types': ['temporary'],
        }
        offer = {
            'occupation': {'uris': [self.HVAC]},
            'contractType': 'TEMPORARY_WORK',
            'requirements': {
                'permitRequired': 'yes',
                'permits': ['B'],
                'workConditions': ['travel'],
            },
        }
        original = deepcopy((candidate, offer))
        raw = evaluate(candidate, offer, {'start_asap': True}, today=date(2026, 12, 2))
        self.assertEqual(raw['established'], 12.5)
        occupation = raw['rows'][0]
        self.assertEqual(raw['dimensions'][0]['unresolved'], 5)
        for value, points in [('yes', 10), ('no', 0)]:
            refined = evaluate(
                candidate,
                offer,
                {'start_asap': True},
                today=date(2026, 12, 2),
                confirmations={'occupation:' + occupation['reference']: value},
            )
            self.assertEqual(refined['dimensions'][0]['established'], points)
        result = present(raw, 'fr')
        self.assertEqual(result['evidence']['match'], 3)
        self.assertEqual(result['evidence']['mismatch'], 0)
        self.assertEqual(result['evidence']['unknown'], 8)
        (row,) = result['evidence']['related_occupations']
        self.assertEqual(row['state'], 'unknown')
        self.assertIn('I1308', row['related_rome_codes'])
        self.assertIn('chauffagiste', row['declared_label'])
        self.assertIn('ventilation', row['expected_label'])
        self.assertEqual(original, (candidate, offer))
        for language in ('fr', 'en', 'de'):
            with self.subTest(language=language), translation.override(language):
                result = present(raw, language)
                html = render_to_string(
                    'matching/evidence.html', {'evidence': result['evidence']}
                )
                self.assertIn('I1308', html)
                self.assertIn('<details>', html)

    def test_exact_occupation_still_earns_points_without_related_warning(self):
        raw = evaluate(
            {'occupation_references': [self.HEATING]},
            {'occupation': {'uris': [self.HEATING]}},
            today=date(2026, 12, 2),
        )
        self.assertEqual(raw['dimensions'][0]['established'], 10)
        self.assertFalse(present(raw, 'en')['evidence']['related_occupations'])

    def test_historical_related_result_does_not_claim_new_provisional_points(self):
        raw = evaluate(
            {'occupation_references': [self.HEATING]},
            {'occupation': {'uris': [self.HVAC]}},
            today=date(2026, 12, 2),
        )
        raw['rows'][0].pop('credit')
        result = present(raw, 'en')
        with translation.override('en'):
            self.assertIn('No occupation points', str(result['rows'][0]['explanation']))

    def test_unknown_open_or_unrelated_projects_do_not_invent_a_link(self):
        for candidate in (
            {},
            {'occupation_references': ['unknown']},
            {'occupation_references': ['rome:A1101']},
            {'project_mode': 'open', 'occupation_references': [self.HEATING]},
        ):
            with self.subTest(candidate=candidate):
                raw = evaluate(
                    candidate,
                    {'occupation': {'uris': [self.HVAC]}},
                    today=date(2026, 12, 2),
                )
                self.assertFalse(present(raw, 'en')['evidence']['related_occupations'])
                self.assertEqual(raw['dimensions'][0]['established'], 0)

    def test_historical_result_without_occupation_comparisons_still_renders(self):
        raw = evaluate({}, {}, today=date(2026, 12, 2))
        row = raw['rows'][0]
        for key in ('expected', 'declared', 'related_rome_codes'):
            row.pop(key, None)
        result = present(raw, 'en')
        self.assertFalse(result['evidence']['related_occupations'])
        self.assertEqual(result['rows'][0]['declared_label'], '')

    def test_missing_and_non_applicable_are_separate_and_never_rescale_score(self):
        raw = evaluate(
            {'desired_countries': ['FR']},
            {},
            {'country': 'FR', 'languages': []},
            today=date(2026, 12, 2),
        )
        original = deepcopy(raw)
        result = present(raw, 'en')
        self.assertEqual(
            result['evidence'],
            {
                'match': 1,
                'mismatch': 0,
                'unknown': 9,
                'not_applicable': 1,
                'assessed': 1,
                'applicable': 10,
                'offer_skills_missing': True,
                'established': 15,
                'related_occupations': [],
            },
        )
        self.assertEqual(result['established'], 15)
        self.assertEqual(raw, original)
        for language, words in (
            ('fr', ('Critères évalués', 'Score partiel', 'Sans objet')),
            ('en', ('Criteria evaluated', 'Partial score', 'Not applicable')),
            ('de', ('Geprüfte Kriterien', 'Teilpunktzahl', 'Nicht zutreffend')),
        ):
            with self.subTest(language=language), translation.override(language):
                html = render_to_string(
                    'matching/evidence.html', {'evidence': result['evidence']}
                )
                for word in words:
                    self.assertIn(word, html)
                visible = html.split('<details>', 1)[0]
                self.assertIn('15 / 100', visible)
                self.assertLess(visible.index('15 / 100'), visible.index(words[0]))

    def test_conflicts_are_counted_without_becoming_missing_information(self):
        raw = evaluate(
            {'availability': 'date', 'available_from': '2027-01-01'},
            {},
            {'latest_start': '2026-12-01', 'start_mandatory': True},
            today=date(2026, 12, 2),
        )
        result = present(raw, 'en')
        self.assertEqual(result['evidence']['mismatch'], 1)
        self.assertEqual(result['evidence']['unknown'], 10)
        self.assertTrue(result['blocked'])

    def test_explicit_schedule_answer_refines_mandatory_condition(self):
        requirements = {'schedule': ['saturday:morning'], 'schedule_mandatory': True}
        for value, state, blocked in [
            ('yes', 'match', False),
            ('no', 'mismatch', True),
            ('clarify', 'unknown', False),
        ]:
            result = evaluate(
                {},
                {},
                requirements,
                today=date(2026, 12, 2),
                confirmations={'schedule:saturday:morning': value},
            )
            row = next(item for item in result['rows'] if item['key'] == 'schedule')
            self.assertEqual(row['state'], state)
            self.assertEqual(result['blocked'], blocked)

    def test_declared_offer_priorities_do_not_trigger_the_missing_offer_warning(self):
        raw = evaluate(
            {},
            {'occupationSkills': {'job': {'skills': ['priority']}}},
            today=date(2026, 12, 2),
        )
        self.assertFalse(present(raw, 'en')['evidence']['offer_skills_missing'])
