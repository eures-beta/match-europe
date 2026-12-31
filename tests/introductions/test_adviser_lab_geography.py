import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from eures_beta.geography.places import exact, suggest, PILOT_IDS
from eures_beta.introductions.adviser_lab import answer
from eures_beta.introductions.adviser_lab_context import plan_turn


class GeographyTests(SimpleTestCase):
    def test_reference_coverage_and_aliases(self):
        # Actual public LAU catalogue included in the disposable test PR.
        for value, country in [
            ('Jarny', 'FR'),
            ('Liège', 'BE'),
            ('Luik', 'BE'),
            ('Differdange', 'LU'),
            ('Oslo', 'NO'),
        ]:
            self.assertTrue(any(p.country == country for p in exact(value)))
        self.assertEqual(exact('Jarny')[0].identifier, 'FR_54273')
        self.assertEqual(suggest('Johnny', priority=PILOT_IDS)[0].name, 'Jarny')
        self.assertEqual(exact('Johnny'), [])

    def test_confirm_location_before_mobility(self):
        history = [
            {'role': 'candidate', 'text': 'Je cherche un emploi de serveur.'},
            {
                'role': 'assistant',
                'text': 'On va regarder ensemble, vous cherchez dans quel coin ?',
            },
            {'role': 'candidate', 'text': 'Johnny.'},
        ]
        extraction = {
            'facts': {'occupation': 'serveur', 'home': 'Johnny'},
            'intent': 'continue',
        }
        p = plan_turn(history, extraction, 'fr')
        self.assertEqual(p.tool, 'location')
        self.assertIn('Jarny', p.direct)
        self.assertIn('Meurthe-et-Moselle', p.direct)
        self.assertNotIn('home', p.facts)
        history += [
            {'role': 'assistant', 'text': p.direct},
            {'role': 'candidate', 'text': 'Oui, tout à fait.'},
        ]
        p = plan_turn(history, extraction, 'fr')
        self.assertEqual(p.facts['home'], 'Jarny')
        self.assertEqual(p.focus, 'mobility')
        history[-1]['text'] = 'Non.'
        p = plan_turn(history, extraction, 'fr')
        self.assertNotIn('home', p.facts)
        self.assertEqual(p.tool, 'location')
        self.assertIn('ne retiens pas', p.direct)

    def test_full_candidate_statement(self):
        history = [
            {
                'role': 'candidate',
                'text': 'J’habite à Jarny et je peux prendre le train.',
            }
        ]
        p = plan_turn(history, {'facts': {'home': history[0]['text']}}, 'fr')
        self.assertEqual(p.facts['home'], 'Jarny')

    def test_natural_area_phrases_from_voice(self):
        for statement, place in (
            ('Dans le secteur de Jarny.', 'Jarny'),
            ('Je cherche dans le secteur de Jarny.', 'Jarny'),
            ("J’habite dans le secteur de Jarny.", 'Jarny'),
            ('Dans les environs de Liège.', 'Liège'),
            ('Du côté de Differdange.', 'Differdange'),
            ('Around Oslo.', 'Oslo'),
        ):
            with self.subTest(statement=statement):
                history = [
                    {'role': 'candidate', 'text': 'Je cherche un emploi de serveur.'},
                    {'role': 'assistant', 'text': 'Vous cherchez dans quel coin ?'},
                    {'role': 'candidate', 'text': statement},
                ]
                plan = plan_turn(history, {'facts': {'home': statement}}, 'fr')
                self.assertEqual(plan.facts['home'], place)
                self.assertEqual(plan.focus, 'mobility')

    def test_natural_area_phonetic_still_requires_confirmation(self):
        history = [
            {'role': 'candidate', 'text': 'Je cherche un emploi de serveur.'},
            {'role': 'assistant', 'text': 'Vous cherchez dans quel coin ?'},
            {'role': 'candidate', 'text': 'Dans le secteur de Johnny.'},
        ]
        plan = plan_turn(history, {'facts': {'home': history[-1]['text']}}, 'fr')
        self.assertNotIn('home', plan.facts)
        self.assertIn('Jarny', plan.direct)
