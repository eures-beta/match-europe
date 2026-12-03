import json
from copy import deepcopy
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.urls import reverse

from eures_beta.skills.offer_suggestions import propose
from eures_beta.skills.albert_skills import SuggestionUnavailable
from eures_beta.skills.models import OccupationSkillSuggestion
from eures_beta.users.models import User

SOURCE = {
    'key': 'fixture',
    'skills': {
        'technical': {
            'kind': 'skill',
            'labels': {'fr': 'Entretenir les chaudières', 'en': 'Maintain boilers'},
            'scheme': 'ROME',
        },
        'behaviour': {
            'kind': 'behaviour',
            'labels': {'fr': 'Sens du service'},
            'scheme': 'ROME',
        },
    },
    'relations': {'technical': 'essential', 'behaviour': 'essential'},
}
OFFER = {
    'description': 'Entretenir les chaudières gaz chez les clients.',
    'desiredProfile': 'Sens du service et contact client.',
}
VALID = {
    'skills': [
        {
            'uri': 'technical',
            'field': 'description',
            'quote': 'Entretenir les chaudières gaz',
        }
    ],
    'behaviours': [
        {'uri': 'behaviour', 'field': 'desiredProfile', 'quote': 'Sens du service'}
    ],
}


@override_settings(ALBERT_SIMULATED=False, ALBERT_API_KEY='test-only')
class OfferProposalTests(SimpleTestCase):
    def test_equipment_proposals_need_catalogue_requirement_and_literal_quote(self):
        response = {
            'skills': [],
            'behaviours': [],
            'details': [
                {
                    'uri': 'heating:gas:maintenance',
                    'requirement': 'required',
                    'field': 'description',
                    'quote': 'Entretenir les chaudières gaz',
                }
            ],
        }
        with patch(
            'eures_beta.skills.offer_suggestions.albert.complete_json',
            return_value=response,
        ):
            proposals = propose('rome:I1308', OFFER, 'fr')['proposals']
        self.assertEqual(proposals[0]['group'], 'technical_details')
        self.assertEqual(proposals[0]['requirement'], 'required')
        response['details'][0]['requirement'] = 'invented'
        with (
            patch(
                'eures_beta.skills.offer_suggestions.albert.complete_json',
                return_value=response,
            ),
            self.assertRaises(SuggestionUnavailable),
        ):
            propose('rome:I1308', OFFER, 'fr')

    def test_confirmed_catalogue_proposals_survive_normal_offer_validation(self):
        from eures_beta.skills import common_source
        from eures_beta.employers.offer_validation import (
            clean_data,
            require_priority_selection,
        )

        source = common_source.source_for('rome:I1316')
        technical = common_source.balanced(source, 1)[0]
        behaviour = common_source.ordered(source, 'behaviour')[0]
        context = {
            'description': source['skills'][technical]['labels']['fr'],
            'desiredProfile': source['skills'][behaviour]['labels']['fr'],
        }
        answer = {
            'skills': [
                {
                    'uri': technical,
                    'field': 'description',
                    'quote': context['description'],
                }
            ],
            'behaviours': [
                {
                    'uri': behaviour,
                    'field': 'desiredProfile',
                    'quote': context['desiredProfile'],
                }
            ],
        }
        with patch(
            'eures_beta.skills.offer_suggestions.albert.complete_json',
            return_value=answer,
        ):
            proposals = propose('rome:I1316', context, 'fr')['proposals']
        data = clean_data(
            {
                'title': 'Fictional offer',
                'occupation': {
                    'version': '1.2.1',
                    'title': 'Fictional offer',
                    'language': 'fr',
                    'uris': [],
                    'rome_codes': ['I1316'],
                    'personal': '',
                },
                'occupationSkills': {
                    'rome:I1316': {
                        group: [
                            item['uri'] for item in proposals if item['group'] == group
                        ]
                        for group in ('skills', 'behaviours')
                    }
                },
            }
        )
        require_priority_selection(data)
        selection = next(iter(data['occupationSkills'].values()))
        self.assertEqual(selection['skills'], [technical])
        self.assertEqual(selection['behaviours'], [behaviour])

    def call(self, response):
        with (
            patch(
                'eures_beta.skills.offer_suggestions.common_source.source_for',
                return_value=deepcopy(SOURCE),
            ),
            patch(
                'eures_beta.skills.offer_suggestions.albert.complete_json',
                return_value=response,
            ) as client,
        ):
            result = propose('rome:I1308', OFFER, 'en')
        return result, client

    def test_only_catalogue_choices_with_literal_evidence_are_returned(self):
        before = deepcopy(OFFER)
        result, client = self.call(VALID)
        self.assertEqual(len(result['proposals']), 2)
        self.assertEqual(result['proposals'][0]['label'], 'Maintain boilers')
        self.assertEqual(result['proposals'][1]['language'], 'fr')
        self.assertEqual(OFFER, before)
        sent = json.loads(client.call_args.args[0][1]['content'])
        self.assertEqual(sent['offer'], OFFER)
        self.assertEqual(
            {row['uri'] for row in sent['candidates']}, set(SOURCE['skills'])
        )

    def test_inventions_wrong_kinds_quotes_duplicates_and_excess_are_rejected(self):
        for item in (
            {'uri': 'invented', 'field': 'description', 'quote': 'chaudières'},
            {'uri': 'behaviour', 'field': 'description', 'quote': 'chaudières'},
            {'uri': 'technical', 'field': 'description', 'quote': 'invented words'},
            {'uri': 'technical', 'field': 'desiredProfile', 'quote': 'chaudières'},
            {'uri': 'technical', 'field': [], 'quote': 'chaudières'},
            {'uri': 'technical', 'field': 'description', 'quote': ' '},
        ):
            with self.subTest(item=item), self.assertRaises(SuggestionUnavailable):
                self.call({'skills': [item], 'behaviours': []})
        for amount in (2, 6):
            with self.assertRaises(SuggestionUnavailable):
                self.call({'skills': VALID['skills'] * amount, 'behaviours': []})

    def test_empty_proposals_are_honest_and_missing_service_does_not_invent(self):
        self.assertEqual(
            self.call({'skills': [], 'behaviours': []})[0]['proposals'], []
        )
        with (
            override_settings(ALBERT_API_KEY=''),
            patch(
                'eures_beta.skills.offer_suggestions.common_source.source_for',
                return_value=SOURCE,
            ),
            self.assertRaises(SuggestionUnavailable),
        ):
            propose('rome:I1308', OFFER, 'fr')

    def test_invalid_or_oversized_context_never_calls_albert(self):
        for offer in (
            {},
            {'description': '', 'desiredProfile': ''},
            {**OFFER, 'description': 'x' * 16001},
            {**OFFER, 'email': 'private'},
            {**OFFER, 'desiredProfile': []},
        ):
            with (
                self.subTest(offer=type(offer)),
                patch(
                    'eures_beta.skills.offer_suggestions.albert.complete_json'
                ) as client,
                self.assertRaises(ValueError),
            ):
                propose('rome:I1308', offer, 'fr')
            client.assert_not_called()

    @override_settings(ALBERT_SIMULATED=True)
    def test_simulation_is_explicit_and_never_uses_unrelated_labels(self):
        with (
            patch(
                'eures_beta.skills.offer_suggestions.common_source.source_for',
                return_value=SOURCE,
            ),
            patch('eures_beta.skills.offer_suggestions.albert.complete_json') as client,
        ):
            result = propose('rome:I1308', OFFER, 'fr')
            self.assertTrue(result['simulated'])
            self.assertEqual(len(result['proposals']), 2)
            self.assertFalse(
                propose(
                    'rome:I1308',
                    {'description': 'Aucun détail.', 'desiredProfile': ''},
                    'fr',
                )['proposals']
            )
            client.assert_not_called()


class OfferProposalAccessTests(TestCase):
    def setUp(self):
        self.endpoint = reverse('occupation_skill_suggestions')
        self.payload = {
            'role': 'employer',
            'occupation': 'rome:I1308',
            'language': 'fr',
            'offer': OFFER,
        }

    def post(self, client=None):
        return (client or self.client).post(
            self.endpoint, json.dumps(self.payload), content_type='application/json'
        )

    @patch(
        'eures_beta.skills.offer_suggestions.propose',
        return_value={'proposals': [], 'simulated': False},
    )
    def test_employers_and_active_advisers_only_without_shared_cache_writes(
        self, propose
    ):
        self.assertEqual(self.post().status_code, 403)
        for kind in ('candidate', 'employer', 'adviser'):
            user = User.objects.create_user(kind + '@example.invalid', kind=kind)
            self.client.force_login(user)
            response = self.post()
            self.assertEqual(response.status_code, 403 if kind == 'candidate' else 200)
        self.assertEqual(propose.call_count, 2)
        self.assertEqual(OccupationSkillSuggestion.objects.count(), 0)
        user.is_active = False
        user.save()
        self.assertEqual(self.post().status_code, 403)

    @patch('eures_beta.skills.offer_suggestions.propose')
    def test_csrf_is_required_and_invalid_input_does_not_generate(self, propose):
        user = User.objects.create_user('employer@example.invalid', kind='employer')
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        self.assertEqual(self.post(client).status_code, 403)
        propose.assert_not_called()
        self.client.force_login(user)
        self.payload['language'] = 'unsupported'
        self.assertEqual(self.post().status_code, 400)
        propose.assert_not_called()
