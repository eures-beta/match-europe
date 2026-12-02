from copy import deepcopy
from datetime import date

from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils import translation

from eures_beta.matching.engine import evaluate
from eures_beta.matching.presentation import present


class MatchingEvidenceTests(SimpleTestCase):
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

    def test_declared_offer_priorities_do_not_trigger_the_missing_offer_warning(self):
        raw = evaluate(
            {},
            {'occupationSkills': {'job': {'skills': ['priority']}}},
            today=date(2026, 12, 2),
        )
        self.assertFalse(present(raw, 'en')['evidence']['offer_skills_missing'])
