import json
from unittest.mock import patch
from django.contrib.auth import get_user_model

User = get_user_model()
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from eures_beta.employers.models import JobOffer


class EmployerContactTests(TestCase):
    def setUp(self):
        self.staff = {}
        for role in (
            'adviser',
            'other',
            'admin',
            'candidate',
            'employer',
            'unverified',
        ):
            user = User.objects.create_user(
                kind='adviser', email=role + '@example.invalid'
            )
            self.staff[role] = user
        self.contact = {
            'name': 'Fictional Contact',
            'email': 'private-contact@example.invalid',
            'phone': '+33 1 00 00 00 00',
            'function': 'Fictional recruiter',
        }
        self.owner = Client()
        self.owner.force_login(
            User.objects.create_user(email="workspace@example.invalid", kind="employer")
        )
        response = self.owner.post(
            '/api/job-offers/',
            {
                'kind': 'manual',
                'text': 'Fictional offer description.',
                'email': 'workspace@example.invalid',
                'agreement': 'true',
                'contact': json.dumps(self.contact),
            },
        )
        self.assertEqual(response.status_code, 201)
        self.obj = JobOffer.objects.get(pk=response.json()['id'])
        self.obj.adviser = self.staff['adviser']
        self.obj.save()
        self.url = f'/imported-offers/{self.obj.pk}/'

    def login(self, role):
        client = Client()
        client.force_login(self.staff[role])
        return client

    def test_email_is_derived_from_owner_and_not_stored_in_offer(self):
        self.assertEqual(self.obj.employer.email, 'workspace@example.invalid')
        self.assertEqual(
            self.obj.contact,
            {key: value for key, value in self.contact.items() if key != 'email'},
        )
        self.assertNotIn('contact', self.obj.data)
        self.assertEqual(
            self.owner.get(f'/api/job-offers/{self.obj.pk}/').json()['contact'],
            {**self.contact, 'email': self.obj.employer.email},
        )

    def test_contact_required_and_validated_server_side(self):
        for contact in (
            {},
            dict(self.contact, phone='1' * 41),
            [],
            'text',
        ):
            with self.subTest(contact=contact):
                response = self.owner.post(
                    '/api/job-offers/',
                    {
                        'kind': 'manual',
                        'text': 'Fictional offer.',
                        'email': 'fiction@example.invalid',
                        'agreement': 'true',
                        'contact': json.dumps(contact),
                    },
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['error'], 'invalid_contact')

    def test_owner_can_edit_contact_without_external_call_or_offer_invalidation(self):
        self.obj.initial_sent_at = self.obj.validated_at = self.obj.synced_at = (
            timezone.now()
        )
        self.obj.save()
        payload = {
            'action': 'contact',
            'revision': self.obj.revision,
            'contact': dict(self.contact, name='Changed fictional contact'),
        }
        url = f'/api/job-offers/{self.obj.pk}/'
        with patch('eures_beta.www.employer.imports.aglae') as api:
            response = self.owner.post(
                url, json.dumps(payload), content_type='application/json'
            )
            self.assertEqual(response.status_code, 200)
            api.assert_not_called()
        self.obj.refresh_from_db()
        self.assertEqual(self.obj.contact['name'], 'Changed fictional contact')
        self.assertIsNotNone(self.obj.validated_at)
        self.assertEqual(
            self.owner.post(
                url, json.dumps(payload), content_type='application/json'
            ).status_code,
            409,
        )
        other = Client()
        other.force_login(
            User.objects.create_user(email="outsider@example.invalid", kind="employer")
        )
        self.assertEqual(
            other.post(
                url,
                json.dumps(dict(payload, revision=self.obj.revision)),
                content_type='application/json',
            ).status_code,
            404,
        )

    @patch('eures_beta.www.employer.imports.aglae')
    def test_contact_not_sent_to_aglae_initial_or_final(self, api):
        from eures_beta.employers.offer_ingestion import empty_data
        from eures_beta.www.employer.imports import initial_send
        from .priority_fixture import priorities

        data = empty_data()
        data.update(
            title='Fictional job',
            companyName='Fictional company',
            city='Testville',
            description='Fictional description.',
            contractType='PERMANENT_CONTRACT',
            geo={'query': 'Testville', 'latitude': 48, 'longitude': 2},
        )
        data.update(priorities(data['title']))
        self.obj.data = data
        self.obj.save()
        api.return_value = {'id': str(self.obj.pk), 'active': False}
        initial_send(self.obj)
        response = self.owner.post(
            f'/api/job-offers/{self.obj.pk}/',
            json.dumps(
                {
                    'action': 'validate',
                    'revision': self.obj.revision,
                    'data': data,
                    'confirmed': True,
                }
            ),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        serialized = repr(api.call_args_list)
        for value in self.contact.values():
            self.assertNotIn(value, serialized)
        self.assertNotIn('workspace@example.invalid', serialized)

    def test_legacy_draft_can_add_contact_without_reimport(self):
        self.obj.contact = {}
        self.obj.save()
        url = f'/api/job-offers/{self.obj.pk}/'
        self.assertEqual(
            self.owner.get(url).json()['contact'], {'email': self.obj.employer.email}
        )
        response = self.owner.post(
            url,
            json.dumps(
                {
                    'action': 'contact',
                    'revision': self.obj.revision,
                    'contact': self.contact,
                }
            ),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.obj.refresh_from_db()
        self.assertEqual(
            self.obj.contact,
            {key: value for key, value in self.contact.items() if key != 'email'},
        )

    def test_import_cannot_assign_itself_to_an_adviser(self):
        response = self.owner.post(
            '/api/job-offers/',
            {
                'kind': 'manual',
                'text': 'Another fictional draft.',
                'email': 'workspace@example.invalid',
                'agreement': 'true',
                'contact': json.dumps(self.contact),
                'adviser': self.staff['adviser'].pk,
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(JobOffer.objects.get(pk=response.json()['id']).adviser)
