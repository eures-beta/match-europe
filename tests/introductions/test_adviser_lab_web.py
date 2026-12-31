from unittest.mock import patch
from django.test import SimpleTestCase
from eures_beta.integrations.albert import Limits
from eures_beta.introductions.adviser_lab_context import Plan
from eures_beta.introductions.adviser_lab_web import (
    start_web,
    finish_web,
    sanitize_results,
    public_url,
    financial_arithmetic,
)


class AdviserWebTests(SimpleTestCase):
    def test_signed_employment_search_is_public_and_generic(self):
        h = [
            {
                'role': 'candidate',
                'text': 'Je cherche serveur à Jarny. Mes enfants ont 14 et 16 ans.',
            }
        ]
        plan = Plan(
            'continue',
            'interest',
            'catalogue',
            {
                'home': 'Jarny',
                'occupation': 'serveur',
                'children': 'Mes enfants ont 14 et 16 ans.',
            },
            {},
        )
        req = start_web(plan, h, {}, 'configured', 'fr')
        q = req['web_request']['queries']
        self.assertEqual(len(q), 5)
        self.assertTrue(any('francetravail.fr' in v for v in q))
        self.assertTrue(any('adem.public.lu' in v for v in q))
        self.assertTrue(any('leforem.be' in v for v in q))
        self.assertTrue(any('eures.europa.eu' in v for v in q))
        self.assertTrue(any('labonneboite.francetravail.fr' in v for v in q))
        self.assertNotIn('enfants', ' '.join(q))
        with self.assertRaises(ValueError):
            finish_web(
                h + [{'role': 'candidate', 'text': 'changed'}],
                req['web_token'],
                {},
                'configured',
                'fr',
                'test-model',
                Limits(),
            )

    def test_tonnerre_transport_is_not_restricted_to_job_domains(self):
        h = [
            {
                'role': 'candidate',
                'text': 'Quels sont les transports publics de Tonnerre ?',
            }
        ]
        plan = Plan('route', None, 'route', {'home': 'Tonnerre'}, {})
        req = start_web(plan, h, {}, 'configured', 'fr')
        self.assertTrue(any('Tonnerre' in v for v in req['web_request']['queries']))
        self.assertFalse(any('site:' in v for v in req['web_request']['queries']))

    @patch('eures_beta.introductions.adviser_lab_web.complete_json')
    def test_unread_search_result_is_not_a_fact(self, complete):
        h = [{'role': 'candidate', 'text': 'Quels transports à Tonnerre ?'}]
        plan = Plan('route', None, 'route', {'home': 'Tonnerre'}, {})
        req = start_web(plan, h, {}, 'configured', 'fr')
        q = req['web_request']['queries'][0]
        evidence = {
            'status': 'ok',
            'results': [
                {
                    'query': q,
                    'url': 'https://www.ville-tonnerre.com/vq_navette_urbaine.html',
                    'title': 'Navette',
                    'snippet': 'un horaire',
                    'read_status': 'not_read',
                }
            ],
        }
        result = finish_web(
            h, req['web_token'], evidence, 'configured', 'fr', 'test-model', Limits()
        )
        self.assertIn('pas pu lire', result['reply'])
        self.assertEqual(result['context']['tool'], 'web_search')
        complete.assert_not_called()
        evidence['results'][0].update(
            read_status='ok', excerpt='La navette circule le mercredi.'
        )
        complete.return_value = {'reply': 'La mairie indique une navette le mercredi.'}
        result = finish_web(
            h, req['web_token'], evidence, 'configured', 'fr', 'test-model', Limits()
        )
        self.assertIn('mercredi', result['reply'])
        complete.assert_called_once()

    def test_source_domain_and_private_url_validation(self):
        for url in (
            'http://example.org',
            'https://127.0.0.1',
            'https://a.internal',
            'https://foo@example.org',
            'https://example.org:8080/a',
        ):
            self.assertIsNone(public_url(url))
        query = 'site:candidat.francetravail.fr serveur Metz'
        self.assertEqual(
            sanitize_results(
                {
                    'status': 'ok',
                    'results': [
                        {
                            'title': 'other',
                            'query': query,
                            'url': 'https://indeed.com/job',
                            'read_status': 'ok',
                            'excerpt': 'a',
                        }
                    ],
                },
                [query],
                'offers',
            ),
            [],
        )

    def test_financial_amounts_are_added_only_from_candidate_or_verified_evidence(self):
        h = [
            {
                'role': 'candidate',
                'text': 'Sur une base de 2 200 euros nets, 872 euros d’allocations et 200 euros de transport.',
            }
        ]
        entries = [
            {'label': 'salary_net', 'amount': 2200, 'quote': '2 200 euros nets'},
            {'label': 'benefits', 'amount': 872, 'quote': '872 euros d’allocations'},
            {'label': 'transport', 'amount': 200, 'quote': '200 euros de transport'},
        ]
        self.assertIn('2 872,00 euros', financial_arithmetic(entries, h, [], 'fr'))
        self.assertIn('hypothèses', financial_arithmetic(entries, h, [], 'fr'))
        entries[0] = {
            'label': 'salary_net',
            'amount': 2200,
            'quote': '872 euros d’allocations',
        }
        self.assertEqual(financial_arithmetic(entries, h, [], 'fr'), '')
