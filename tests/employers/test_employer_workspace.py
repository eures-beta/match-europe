from django.contrib.auth import get_user_model
import json
from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch
from django.contrib.sessions.models import Session
from django.test import Client, TestCase
from django.utils import timezone
from django.urls import reverse
from eures_beta.employers.models import (
    JobOffer,
)
from eures_beta.employers.offer_ingestion import empty_data
from .priority_fixture import priorities


class WorkspaceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            kind='employer', email='rh1@fiction.invalid'
        )
        self.other = get_user_model().objects.create_user(
            kind='employer', email='other@fiction.invalid'
        )
        self.login(self.client, self.user)
        self.offer = self.make_offer(self.user, title='Fictional technician')
        self.foreign = self.make_offer(self.other, title='Hidden foreign offer')

    def login(self, client, person):
        client.force_login(person)
        session = client.session
        session['employer_verified_email'] = person.email
        session.save()

    def make_offer(self, owner, title):
        data = empty_data()
        data.update(
            title=title,
            companyName='Company in text',
            city='Metz',
            description='Fictional description',
        )
        data.update(priorities(title))
        return JobOffer.objects.create(
            employer=owner or self.user,
            session_key='',
            contact={'name': 'Contact person', 'email': 'contact@fiction.invalid'},
            data=data,
            preparation_agreed_at=timezone.now(),
            source_kind='manual',
        )

    def url(self, action='employer_offer', offer=None):
        return reverse(action, args=[(offer or self.offer).pk])

    def payload(self, offer=None):
        from eures_beta.www.employer.workspace import OfferEditForm

        offer = offer or self.offer
        form = OfferEditForm(offer=offer)
        payload = {field.name: field.value() or '' for field in form}
        for name in ('workConditions', 'permits', 'arrivalAids'):
            payload[name] = payload[name] or []
        payload.update(
            {
                'contact-name': 'Separate contact',
                'contact-email': 'other-contact@fiction.invalid',
            }
        )
        return payload

    def test_list_is_private_to_the_account(self):
        response = self.client.get('/accounts/dashboard/')
        self.assertContains(response, self.offer.data['title'])
        self.assertNotContains(response, self.foreign.data['title'])
        response = self.client.get('/accounts/dashboard/?company=' + str(self.other.pk))
        self.assertNotContains(response, self.foreign.data['title'])

    def test_offer_missing_priorities_has_an_explicit_action(
        self,
    ):
        self.offer.data['occupationSkills'] = {'job': {'behaviours': ['behaviour']}}
        self.offer.save()
        response = self.client.get(self.url())
        self.assertTrue(response.context['priority_skills_missing'])
        self.assertContains(response, '#offer-priority-skills')
        edit = self.client.get(self.url('employer_offer_edit'))
        self.assertContains(edit, '?offer=' + str(self.offer.pk))
        self.offer.search_started_at = timezone.now()
        self.offer.save()
        response = self.client.get(self.url())
        self.assertNotContains(response, '#offer-priority-skills')

    def test_other_account_has_no_name_or_email_access(self):
        outsider = get_user_model().objects.create_user(
            kind='employer', email='contact@fiction.invalid'
        )
        client = Client()
        self.login(client, outsider)
        self.assertContains(client.get('/accounts/dashboard/'), 'Aucune offre')
        for name in ('employer_offer', 'employer_offer_edit'):
            self.assertEqual(client.get(self.url(name)).status_code, 404)
        self.assertEqual(
            client.post(
                self.url('employer_offer_duplicate'), {'revision': 1}
            ).status_code,
            404,
        )

    def test_edit_requires_both_explicit_selections_and_preserves_offer_on_error(self):
        original = deepcopy(self.offer.data)
        reference = next(iter(original['occupationSkills']))
        for missing in ('skills', 'behaviours', 'both', 'title_change'):
            with self.subTest(missing=missing):
                values = self.payload()
                selections = deepcopy(original['occupationSkills'])
                if missing == 'both':
                    selections = {}
                elif missing == 'title_change':
                    values['title'] = 'Changed title'
                else:
                    selections[reference][missing] = []
                values['occupationSkills'] = json.dumps(selections)
                response = self.client.post(self.url('employer_offer_edit'), values)
                self.assertContains(
                    response, 'au moins une compétence et un savoir-être'
                )
                self.offer.refresh_from_db()
                self.assertEqual(self.offer.data, original)
                self.assertEqual(self.offer.revision, 1)

    def test_detail_edit_preserves_metadata_and_owner(self):
        self.offer.data.update(
            extraction='pdf_text',
            questions=[{'question': 'Fictional question?', 'mandatory': False}],
            custom='preserved',
        )
        self.offer.data['clarifications']['salary'] = '3000 EUR'
        self.offer.save()
        self.assertContains(self.client.get(self.url()), 'Fictional description')
        values = self.payload()
        values['title'] = self.offer.data['title']
        values['companyName'] = 'Other establishment'
        values['company'] = self.other.pk
        values['search_started_at'] = 'ignored'
        response = self.client.post(self.url('employer_offer_edit'), values)
        self.assertEqual(response.status_code, 302)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.data['title'], 'Fictional technician')
        self.assertEqual(self.offer.data['custom'], 'preserved')
        self.assertEqual(self.offer.employer, self.user)
        self.assertNotIn('email', self.offer.contact)
        self.assertEqual(self.offer.employer, self.user)
        self.assertIsNone(self.offer.search_started_at)
        self.assertEqual(self.offer.revision, 2)
        self.assertContains(self.client.get(response.url), 'Modifications enregistrées')

    def test_invalid_contact_and_conflict_do_not_erase(self):
        values = self.payload()
        values['contact-name'] = ''
        self.assertContains(
            self.client.post(self.url('employer_offer_edit'), values),
            'pas été enregistrées',
        )
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.revision, 1)
        values = self.payload()
        self.offer.revision = 2
        self.offer.save()
        self.assertContains(
            self.client.post(self.url('employer_offer_edit'), values),
            'Cette offre a été modifiée',
        )
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.revision, 2)
        self.assertEqual(self.offer.data['title'], 'Fictional technician')

    def test_country_survives_both_editors_but_not_a_workplace_change(self):
        for editor in ('workspace', 'import'):
            with self.subTest(editor=editor):
                self.offer.data.update(country='FR', city='Metz')
                self.offer.save()
                for city in ('Metz', 'Luxembourg'):
                    if editor == 'workspace':
                        payload = self.payload()
                        payload.pop(
                            'country', None
                        )  # Legacy client without a selector.
                        payload['city'] = city
                        response = self.client.post(
                            self.url('employer_offer_edit'), payload
                        )
                        self.assertEqual(response.status_code, 302)
                    else:
                        data = deepcopy(self.offer.data)
                        data.pop('country', None)
                        data['city'] = city
                        response = self.client.post(
                            '/api/job-offers/' + str(self.offer.pk) + '/',
                            json.dumps(
                                {
                                    'action': 'save',
                                    'revision': self.offer.revision,
                                    'data': data,
                                }
                            ),
                            content_type='application/json',
                        )
                        self.assertEqual(response.status_code, 200)
                    self.offer.refresh_from_db()
                    if city == 'Metz':
                        self.assertEqual(self.offer.data['country'], 'FR')
                    else:
                        self.assertNotIn('country', self.offer.data)

    def test_explicit_workplace_country_is_saved_and_used_by_both_editors(self):
        from eures_beta.employers.matching_requirements import for_matching

        for editor in ('workspace', 'import'):
            with self.subTest(editor=editor):
                self.offer.structured_requirements = {'country': 'FR'}
                self.offer.save()
                if editor == 'workspace':
                    payload = self.payload()
                    payload.update(city='Luxembourg', country='LU')
                    response = self.client.post(
                        self.url('employer_offer_edit'), payload
                    )
                    self.assertEqual(response.status_code, 302)
                else:
                    data = {**self.offer.data, 'country': 'LU', 'city': 'Luxembourg'}
                    response = self.client.post(
                        '/api/job-offers/' + str(self.offer.pk) + '/',
                        json.dumps(
                            {
                                'action': 'save',
                                'revision': self.offer.revision,
                                'data': data,
                            }
                        ),
                        content_type='application/json',
                    )
                    self.assertEqual(response.status_code, 200)
                self.offer.refresh_from_db()
                self.assertEqual(self.offer.data['country'], 'LU')
                self.assertEqual(
                    for_matching(self.offer.data, self.offer.structured_requirements)[
                        'country'
                    ],
                    'LU',
                )

    def test_country_select_is_available_and_rejects_an_unknown_new_choice(self):
        response = self.client.get(self.url('employer_offer_edit'))
        self.assertContains(response, 'name="country"')
        payload = self.payload()
        payload['country'] = 'INVALID'
        response = self.client.post(self.url('employer_offer_edit'), payload)
        self.assertEqual(response.status_code, 200)
        self.offer.refresh_from_db()
        self.assertNotEqual(self.offer.data.get('country'), 'INVALID')

    def test_revoked_access_and_expired_session(self):
        values = self.payload()
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.post(self.url('employer_offer_edit'), values).status_code, 404
        )
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        Session.objects.filter(session_key=self.client.session.session_key).update(
            expire_date=timezone.now() - timedelta(seconds=1)
        )
        self.assertRedirects(
            self.client.get('/accounts/dashboard/'),
            '/accounts/login/?next=/accounts/dashboard/',
        )
        self.assertRedirects(
            self.client.post(self.url('employer_offer_edit'), values),
            '/accounts/login/',
        )

    def test_lock_covers_new_editor_and_old_api(self):
        values = self.payload()
        self.offer.search_started_at = timezone.now()
        self.offer.save()
        self.assertNotContains(
            self.client.get(self.url()),
            'href="' + self.url('employer_offer_edit') + '"',
        )
        self.assertEqual(
            self.client.post(self.url('employer_offer_edit'), values).status_code, 409
        )
        for action in ('save', 'contact', 'prepare', 'validate', 'locate'):
            payload = {
                'action': action,
                'revision': 1,
                'data': self.offer.data,
                'contact': self.offer.contact,
            }
            response = self.client.post(
                '/api/job-offers/' + str(self.offer.pk) + '/',
                json.dumps(payload),
                content_type='application/json',
            )
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()['error'], 'search_started')
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.revision, 1)

    def test_workspace_save_schedules_matching_after_commit(self):
        with (
            patch(
                'eures_beta.matching.services.calculate_for_saved_offer'
            ) as calculate,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post(self.url('employer_offer_edit'), self.payload())
        self.assertEqual(response.status_code, 302)
        self.offer.refresh_from_db()
        self.assertIsNone(self.offer.synced_at)
        calculate.assert_called_once_with(self.offer.pk, self.offer.revision)

    def test_sent_or_validated_is_not_search_started(self):
        self.offer.initial_sent_at = self.offer.synced_at = self.offer.validated_at = (
            timezone.now()
        )
        self.offer.save()
        self.assertEqual(
            self.client.post(
                self.url('employer_offer_edit'), self.payload()
            ).status_code,
            302,
        )
        self.offer.refresh_from_db()
        self.assertIsNone(self.offer.search_started_at)

    @patch('eures_beta.www.employer.imports.aglae')
    @patch('eures_beta.www.employer.imports.geocode')
    def test_duplicate_resets_state_and_shares_only_authorised(self, geo, external):
        self.offer.search_started_at = self.offer.initial_sent_at = (
            self.offer.synced_at
        ) = self.offer.validated_at = timezone.now()
        self.offer.sandbox_response = {'external': 'must-not-copy'}
        self.offer.structured_requirements = {
            'languages': [{'code': 'fr', 'level': 'B1'}]
        }
        self.offer.data['geo'] = {'query': 'Metz'}
        self.offer.save()
        original = deepcopy(self.offer.data)
        response = self.client.post(
            self.url('employer_offer_duplicate'), {'revision': 1}
        )
        self.assertEqual(response.status_code, 302)
        copy = JobOffer.objects.get(duplicated_from=self.offer)
        self.assertNotEqual(copy.pk, self.offer.pk)
        self.assertEqual(copy.employer, self.user)
        self.assertEqual(copy.contact, self.offer.contact)
        self.assertEqual(
            copy.structured_requirements, self.offer.structured_requirements
        )
        for field in (
            'search_started_at',
            'initial_sent_at',
            'synced_at',
            'validated_at',
        ):
            self.assertIsNone(getattr(copy, field))
        self.assertEqual(copy.sandbox_response, {})
        self.assertEqual(copy.revision, 1)
        self.assertNotIn('geo', copy.data)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.data, original)
        self.assertContains(self.client.get(self.url(offer=copy)), 'Copiée depuis')
        colleague = get_user_model().objects.create_user(
            kind='employer', email='rh2@fiction.invalid'
        )
        client = Client()
        self.login(client, colleague)
        self.assertEqual(client.get(self.url(offer=copy)).status_code, 404)
        geo.assert_not_called()
        external.assert_not_called()

    def test_duplicate_requires_post_csrf_and_current_revision(self):
        self.assertEqual(
            self.client.get(self.url('employer_offer_duplicate')).status_code, 405
        )
        self.assertEqual(
            self.client.post(
                self.url('employer_offer_duplicate'), {'revision': 0}
            ).status_code,
            409,
        )
        self.assertFalse(JobOffer.objects.filter(duplicated_from=self.offer).exists())
        client = Client(enforce_csrf_checks=True)
        self.login(client, self.user)
        for action in ('employer_offer_duplicate', 'employer_offer_edit'):
            self.assertEqual(
                client.post(self.url(action), self.payload()).status_code, 403
            )

    def test_offers_are_never_shared_with_other_accounts(self):
        private = self.make_offer(self.user, 'Private fictional draft')
        client = Client()
        self.login(client, self.other)
        self.assertNotContains(
            client.get('/accounts/dashboard/'), 'Private fictional draft'
        )
        self.assertEqual(client.get(self.url(offer=private)).status_code, 404)

    def test_languages_and_pagination(self):
        for lang, text in [
            ('fr', 'Vos offres'),
            ('en', 'Your offers'),
            ('de', 'Ihre Stellenangebote'),
        ]:
            self.assertContains(
                self.client.get('/accounts/dashboard/?lang=' + lang), text
            )
        for index in range(26):
            self.make_offer(self.user, 'Fictional ' + str(index))
        self.assertEqual(
            len(self.client.get('/accounts/dashboard/').context['offers']), 25
        )
        self.assertEqual(
            len(
                self.client.get('/accounts/dashboard/?offers_page=2').context['offers']
            ),
            2,
        )

    def test_connected_home_contains_offer_table_and_account(self):
        response = self.client.get('/accounts/dashboard/')
        self.assertContains(response, '<table>', html=False)
        self.assertContains(response, self.offer.data['title'])
        self.assertNotContains(response, self.foreign.data['title'])
        self.assertContains(response, 'Mon compte')
        self.assertContains(response, '/accounts/logout/')
        self.assertNotContains(response, 'Votre adresse email est vérifiée')
        self.assertContains(response, 'scope="col"')

    def test_back_to_offers_uses_canonical_dashboard_in_every_stage_and_language(self):
        from django.utils import translation

        for language in ('fr', 'en', 'de'):
            with translation.override(language):
                label = translation.gettext('Back to offers')
            expected = f'<a href="{reverse("dashboard")}?lang={language}">{label}</a>'
            query = '?lang=' + language
            pages = [
                self.client.get(self.url() + query),
                self.client.get(self.url('employer_offer_edit') + query),
                self.client.post(
                    self.url('employer_offer_duplicate') + query, {'revision': 0}
                ),
            ]
            self.offer.search_started_at = timezone.now()
            self.offer.save(update_fields=['search_started_at'])
            pages.append(self.client.get(self.url('employer_offer_edit') + query))
            self.offer.search_started_at = None
            self.offer.save(update_fields=['search_started_at'])
            for page in pages:
                self.assertContains(
                    page, expected, status_code=page.status_code, html=True
                )
                self.assertNotContains(
                    page, 'href="/employer/offers/"', status_code=page.status_code
                )

    def test_started_search_still_locks_offer_and_duplication_creates_editable_copy(
        self,
    ):
        self.offer.search_started_at = timezone.now()
        self.offer.save(update_fields=['search_started_at'])
        self.assertEqual(
            self.client.post(
                self.url('employer_offer_edit'), self.payload()
            ).status_code,
            409,
        )
        response = self.client.post(
            self.url('employer_offer_duplicate'), {'revision': self.offer.revision}
        )
        self.assertEqual(response.status_code, 302)
        copy = JobOffer.objects.get(duplicated_from=self.offer)
        self.assertFalse(copy.search_write_blocked)
        self.offer.refresh_from_db()
        self.assertTrue(self.offer.search_write_blocked)
