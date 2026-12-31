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

    def test_present_actual_options_not_an_empty_choice_question(self):
        phrases = [
            'Je cherche un emploi de serveur.',
            'Dans le secteur de Jarny.',
            'Je roule en voiture.',
            'Une heure le matin et une heure le soir.',
            'Trois ans.',
            '2023.',
            'Sans coupure.',
            '2000 euros net mensuel.',
        ]
        history = [{'role': 'candidate', 'text': text} for text in phrases]
        keys = (
            'occupation',
            'home',
            'mobility',
            'travel_limit',
            'experience_duration',
            'experience_recency',
            'hours',
            'salary',
        )
        extracted = {'facts': dict(zip(keys, phrases)), 'intent': 'continue'}
        plan = plan_turn(history, extracted, 'fr')
        self.assertEqual(plan.tool, 'catalogue')
        self.assertIn('Metz', plan.direct)
        self.assertIn('1 911 euros bruts', plan.direct)
        self.assertIn('Esch-sur-Alzette', plan.direct)
        self.assertIn('candidature spontanée', plan.direct)
        self.assertEqual(plan.direct.count('?'), 1)
        self.assertFalse(plan.draft)

    @override_settings(ALBERT_SIMULATED=False)
    @patch('eures_beta.introductions.adviser_lab.complete_json')
    def test_recency_does_not_imply_current_skills(self, call):
        phrases = [
            'Je cherche un emploi de serveur.',
            'Jarny.',
            'Voiture.',
            'Une heure.',
            'Trois ans.',
            '2023.',
        ]
        history = [{'role': 'candidate', 'text': text} for text in phrases]
        keys = (
            'occupation',
            'home',
            'mobility',
            'travel_limit',
            'experience_duration',
            'experience_recency',
        )
        call.side_effect = [
            {'facts': dict(zip(keys, phrases)), 'intent': 'continue'},
            {
                'reply': 'C’est très récent, donc vos compétences sont bien à jour. Quels horaires souhaitez-vous ?'
            },
        ]
        data = answer(history, model_choice='gpt-oss', language='fr')
        self.assertEqual(data['context']['focus'], 'hours')
        self.assertNotIn('compétences', data['reply'])
        self.assertEqual(data['context']['formulation'], 'focused_fallback')

    def test_route_destination_does_not_replace_known_origin(self):
        history = [
            {'role': 'candidate', 'text': 'Je cherche un emploi de serveur.'},
            {'role': 'assistant', 'text': 'Vous cherchez dans quel coin ?'},
            {'role': 'candidate', 'text': 'Dans le secteur de Jarny.'},
            {'role': 'assistant', 'text': 'Vous vous déplacez comment ?'},
            {'role': 'candidate', 'text': 'En voiture.'},
            {'role': 'assistant', 'text': 'Nous regardons le secteur de Metz.'},
            {
                'role': 'candidate',
                'text': 'Comment aller à Metz en train depuis Jarny ?',
            },
        ]
        plan = plan_turn(
            history, {'facts': {'home': 'Metz en train'}, 'intent': 'route'}, 'fr'
        )
        self.assertEqual(plan.facts['home'], 'Jarny')
        self.assertEqual(plan.tool, 'route')

    @override_settings(ALBERT_SIMULATED=False)
    @patch('eures_beta.introductions.adviser_lab.complete_json')
    def test_remove_phatic_acknowledgement_before_question(self, call):
        call.side_effect = [
            {'facts': {'occupation': 'serveur'}},
            {
                'reply': "C'est noté pour le service en salle. Vous cherchez dans quel coin ?"
            },
        ]
        result = answer(
            [{'role': 'candidate', 'text': 'Je cherche un emploi de serveur.'}],
            model_choice='gpt-oss',
            language='fr',
        )
        self.assertNotIn('noté', result['reply'])
        self.assertIn('quel coin', result['reply'])

    def test_experience_is_not_assumed_and_no_skips_past_job_questions(self):
        phrases = [
            'Je cherche un emploi de serveur.',
            'Jarny.',
            'En voiture.',
            'Une heure.',
        ]
        keys = ('occupation', 'home', 'mobility', 'travel_limit')
        facts = {'facts': dict(zip(keys, phrases)), 'intent': 'continue'}
        history = [{'role': 'candidate', 'text': text} for text in phrases]
        plan = plan_turn(history, facts, 'fr')
        self.assertEqual(plan.focus, 'experience_status')
        history.append(
            {
                'role': 'assistant',
                'text': 'Est-ce que vous avez déjà de l’expérience dans ce domaine ?',
            }
        )
        history.append({'role': 'candidate', 'text': 'Non.'})
        plan = plan_turn(history, facts, 'fr')
        self.assertEqual(plan.focus, 'hours')
        self.assertNotIn('experience_duration', plan.facts)
        history[-1]['text'] = 'Oui, tout à fait.'
        plan = plan_turn(history, facts, 'fr')
        self.assertEqual(plan.focus, 'experience_duration')
        history += [
            {
                'role': 'assistant',
                'text': 'Vous avez travaillé combien de temps dans ce domaine ?',
            },
            {'role': 'candidate', 'text': 'Trois ans.'},
        ]
        self.assertEqual(plan_turn(history, facts, 'fr').focus, 'experience_recency')

    @override_settings(ALBERT_SIMULATED=False)
    @patch('eures_beta.introductions.adviser_lab.complete_json')
    def test_requested_wording_is_used_for_presence_question(self, call):
        phrases = [
            'Je cherche un emploi de serveur.',
            'Jarny.',
            'En voiture.',
            'Une heure.',
        ]
        facts = dict(zip(('occupation', 'home', 'mobility', 'travel_limit'), phrases))
        call.return_value = {'facts': facts, 'intent': 'continue'}
        result = answer(
            [{'role': 'candidate', 'text': p} for p in phrases],
            model_choice='gpt-oss',
            language='fr',
        )
        self.assertEqual(
            result['reply'],
            'Est-ce que vous avez déjà de l’expérience dans ce domaine ?',
        )
        self.assertEqual(call.call_count, 1)

    def test_contextual_acknowledgements_are_not_automatically_removed(self):
        from eures_beta.introductions.adviser_lab import clean_spoken_reply

        reply = 'D’accord. Pour voir quels emplois sont accessibles depuis Jarny, vous pourriez vous déplacer en voiture, en train ou les deux ?'
        self.assertEqual(clean_spoken_reply(reply), reply)
        self.assertTrue(
            clean_spoken_reply(
                reply,
                [
                    {
                        'role': 'assistant',
                        'text': 'D’accord. Quel emploi cherchez-vous ?',
                    }
                ],
            ).startswith('Pour voir')
        )
        self.assertEqual(
            clean_spoken_reply('C’est pratique. Vous pourriez prendre le train ?'),
            'Vous pourriez prendre le train ?',
        )

    @override_settings(ALBERT_SIMULATED=False)
    @patch('eures_beta.introductions.adviser_lab.complete_json')
    def test_mobility_question_explains_purpose_from_confirmed_location(self, call):
        call.side_effect = [
            {'facts': {'occupation': 'serveur', 'home': 'Jarny'}, 'intent': 'continue'},
            {'reply': 'Vous pourriez vous déplacer en voiture, en train ou les deux ?'},
        ]
        history = [
            {'role': 'candidate', 'text': 'Je cherche un emploi de serveur.'},
            {
                'role': 'assistant',
                'text': 'On va regarder ensemble, vous cherchez dans quel coin ?',
            },
            {'role': 'candidate', 'text': 'Jarny.'},
        ]
        result = answer(history, model_choice='gpt-oss', language='fr')
        self.assertTrue(result['reply'].startswith('D’accord.'))
        self.assertIn('emplois sont accessibles depuis Jarny', result['reply'])
        self.assertEqual(result['reply'].count('?'), 1)
