import base64

from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from sesame.utils import get_query_string

from eures_beta.candidates import pending, registration
from eures_beta.candidates.forms import KEY
from eures_beta.candidates.models import CandidateDeviceSubscription, CandidateProfile
from eures_beta.users.models import User
from tests.candidates.test_registration import answers

ENDPOINT = 'https://fcm.googleapis.com/fcm/send/fictional-device'


def encode(value):
    return base64.urlsafe_b64encode(value).decode().rstrip('=')


# Public P-256 generator point, only a fixture. No live credentials.
PUBLIC = encode(
    bytes.fromhex(
        '046b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296'
        '4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5'
    )
)
KEYS = {'p256dh': PUBLIC, 'auth': encode(b'0' * 16)}


@override_settings(EMAIL_DELIVERY_ENABLED=False, CANDIDATE_PUSH_PUBLIC_KEY=PUBLIC)
class AgencyCandidateAppTests(TestCase):
    def account(self, email='agency@example.invalid'):
        user = User.objects.create_user(email=email, kind=User.Kind.CANDIDATE)
        registration.create_verified_profile(user, answers(), 'fr', timezone.now())
        return user

    def request_subscription(
        self, action, *, endpoint=ENDPOINT, keys=KEYS, client=None
    ):
        return (client or self.client).post(
            reverse('candidate_app_subscription'),
            {'action': action, 'endpoint': endpoint, 'keys': keys},
            content_type='application/json',
        )

    def test_project_saved_before_installation_and_survives_cross_browser_email(self):
        landing = reverse('candidate_landing', query={'lang': 'en'})
        self.assertRedirects(
            self.client.get(reverse('candidate_agency'), {'lang': 'en'}),
            landing,
            fetch_redirect_response=False,
        )
        welcome = self.client.get(landing)
        self.assertNotContains(welcome, 'source=agency')
        self.assertNotContains(welcome, 'rel="manifest"')
        prepare = reverse('candidate_prepare')
        self.assertEqual(self.client.get(prepare).status_code, 200)
        fields_by_step = (
            {'occupation_references': ['rome:D1102'], 'desired_countries': ['FR']},
            {'mobility': 'discuss', 'language_discuss': 'on'},
            {
                k: v
                for k, v in answers().items()
                if k
                in (
                    'availability',
                    'contract_types',
                    'working_time',
                    'schedule_preference',
                    'working_conditions',
                    'salary_preference',
                )
            },
            {
                'action': 'finish',
                'contact_email': 'new@example.invalid',
                'display_name': 'Fictional candidate',
                'reviewed': 'on',
            },
        )
        for step, fields in enumerate(fields_by_step, start=1):
            response = self.client.post(
                prepare + f'?step={step}&lang=en',
                {
                    'token': self.client.session[KEY]['token'],
                    'action': 'continue',
                    **fields,
                },
            )
            self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('candidate_registration_requested'))
        self.assertFalse(CandidateProfile.objects.exists())
        self.assertEqual(
            self.client.get(reverse('candidate_app_setup')).status_code, 302
        )
        saved = pending.latest_for_email('new@example.invalid')
        confirmation_browser = Client()
        confirm = reverse('candidate_registration_confirm')
        confirmation_browser.get(confirm, {'token': registration.token_for(saved)})
        self.assertFalse(CandidateProfile.objects.exists())
        response = confirmation_browser.post(confirm)
        self.assertRedirects(
            response, reverse('candidate_app_setup'), fetch_redirect_response=False
        )
        self.assertTrue(
            CandidateProfile.objects.filter(user__email=saved.email).exists()
        )
        self.assertFalse(CandidateDeviceSubscription.objects.exists())
        setup = confirmation_browser.get(response.url + '?lang=en')
        self.assertContains(setup, 'Your career plans are saved')
        self.assertContains(setup, 'even when Match Europe is closed')
        self.assertContains(setup, 'If you and the employer both agree')
        self.assertContains(setup, 'Step 1 of 2')
        self.assertContains(setup, 'Step 2 of 2')
        self.assertContains(setup, 'data-manifest-url=')
        self.assertNotContains(setup, 'rel="manifest"')
        self.assertContains(setup, reverse('candidate_profile'))
        self.assertContains(
            confirmation_browser.get(reverse('candidate_profile')),
            'href="/candidate/app/?lang=',
        )

    def test_existing_profile_is_verified_but_not_overwritten_without_review(self):
        user = self.account()
        CandidateProfile.objects.filter(user=user).update(email_verified_at=None)
        request = registration.create_request(user.email, answers(), 'fr')
        confirm = reverse('candidate_registration_confirm')
        self.client.get(confirm, {'token': registration.token_for(request)})
        self.assertIsNone(CandidateProfile.objects.get(user=user).email_verified_at)
        self.assertRedirects(
            self.client.post(confirm),
            reverse('candidate_profile_compare'),
            fetch_redirect_response=False,
        )
        self.assertIsNotNone(CandidateProfile.objects.get(user=user).email_verified_at)
        self.assertRedirects(
            self.client.post(reverse('candidate_profile_compare'), {'action': 'keep'}),
            reverse('candidate_app_setup'),
            fetch_redirect_response=False,
        )
        self.assertFalse(CandidateDeviceSubscription.objects.exists())

    @override_settings(
        LOGIN_EMAIL_ORIGIN='https://match.example.invalid',
        ALLOWED_HOSTS=['testserver', 'match.example.invalid'],
    )
    def test_desktop_handoff_has_generic_qr_and_requires_login(self):
        user = self.account()
        self.client.force_login(user)
        next_url = reverse('candidate_app_setup', query={'lang': 'en'})
        resume_url = 'https://match.example.invalid' + next_url
        setup = self.client.get(next_url)
        self.assertContains(setup, f'href="{resume_url}"')
        self.assertContains(setup, 'data:image/svg+xml')
        self.assertNotContains(setup, user.email)
        self.assertNotContains(setup, 'sesame=')
        mobile = Client()
        response = mobile.get(next_url)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('_auth_user_id', mobile.session)
        login = mobile.get(response.url)
        self.assertEqual(login.status_code, 200)
        self.assertEqual(mobile.session['login_return_path'], next_url)
        mobile.get(reverse('magic_confirm') + get_query_string(user))
        self.assertRedirects(
            mobile.post(reverse('magic_confirm')),
            next_url,
            fetch_redirect_response=False,
        )

    @override_settings(
        DEBUG=True,
        LOGIN_EMAIL_ORIGIN='http://127.0.0.1:9069',
        ALLOWED_HOSTS=['testserver', '127.0.0.1'],
    )
    def test_loopback_handoff_does_not_show_a_misleading_qr(self):
        self.client.force_login(self.account())
        setup = self.client.get(reverse('candidate_app_setup'), {'lang': 'en'})
        self.assertContains(setup, 'A phone link is not available here.')
        self.assertNotContains(setup, 'data:image/svg+xml')

    def test_app_login_return_target_is_role_restricted(self):
        user = self.account()
        url = reverse('magic_confirm') + get_query_string(user)
        self.client.get(url + '&next=' + reverse('candidate_app_open'))
        self.assertRedirects(
            self.client.post(reverse('magic_confirm')),
            reverse('candidate_app_open'),
            fetch_redirect_response=False,
        )

    def test_manifest_and_worker_are_public_and_contain_no_personal_data(self):
        manifest = self.client.get(reverse('candidate_app_manifest')).json()
        self.assertEqual(manifest['start_url'], '/candidate/app/open/')
        self.assertEqual(manifest['display'], 'standalone')
        self.assertEqual(
            [icon['sizes'] for icon in manifest['icons']], ['192x192', '512x512']
        )
        worker = self.client.get(reverse('candidate_app_worker'))
        self.assertEqual(worker.status_code, 200)
        self.assertIn('no-store', worker.headers['Cache-Control'])
        self.assertNotContains(worker, 'caches.open')
        self.assertNotContains(worker, 'event.data')

    def test_only_verified_candidate_and_csrf_can_enrol(self):
        self.assertEqual(self.request_subscription('enable').status_code, 302)
        employer = User.objects.create_user(
            'employer@example.invalid', kind=User.Kind.EMPLOYER
        )
        self.client.force_login(employer)
        self.assertEqual(self.request_subscription('enable').status_code, 403)
        self.assertEqual(
            self.client.get(reverse('candidate_app_setup')).status_code, 403
        )
        user = self.account()
        guarded = Client(enforce_csrf_checks=True)
        guarded.force_login(user)
        self.assertEqual(
            self.request_subscription('enable', client=guarded).status_code, 403
        )
        self.client.force_login(user)
        CandidateProfile.objects.filter(user=user).update(email_verified_at=None)
        self.assertEqual(self.request_subscription('enable').status_code, 403)
        self.assertFalse(CandidateDeviceSubscription.objects.exists())

    def test_device_opt_in_is_idempotent_private_and_revocable(self):
        first, second = self.account(), self.account('second@example.invalid')
        self.client.force_login(first)
        self.assertEqual(self.request_subscription('status').json()['enabled'], False)
        for _ in range(2):
            self.assertEqual(
                self.request_subscription('enable').json()['enabled'], True
            )
        self.assertEqual(
            self.request_subscription('enable', endpoint=ENDPOINT + '2').status_code,
            200,
        )
        self.client.force_login(second)
        self.assertFalse(self.request_subscription('status').json()['enabled'])
        self.assertEqual(self.request_subscription('enable').status_code, 409)
        self.assertEqual(self.request_subscription('disable').status_code, 200)
        self.assertEqual(
            CandidateDeviceSubscription.objects.filter(candidate__user=first).count(), 2
        )
        self.client.force_login(first)
        self.assertEqual(self.request_subscription('disable').status_code, 200)
        self.assertEqual(
            CandidateDeviceSubscription.objects.filter(candidate__user=first).count(), 1
        )

    def test_invalid_key_or_endpoint_does_not_create_row(self):
        self.client.force_login(self.account())
        for endpoint in (
            'https://user@fcm.googleapis.com/a',
            'https://fcm.googleapis.com.evil.invalid/a',
            'https://fcm.googleapis.com:444/a',
            'https://127.0.0.1/a',
        ):
            self.assertEqual(
                self.request_subscription('enable', endpoint=endpoint).status_code, 400
            )
        for bad in ('not-a-key', encode(b'\x04' + bytes(64))):
            self.assertEqual(
                self.request_subscription(
                    'enable', keys={**KEYS, 'p256dh': bad}
                ).status_code,
                400,
            )
        self.assertFalse(CandidateDeviceSubscription.objects.exists())

    @override_settings(CANDIDATE_PUSH_PUBLIC_KEY='')
    def test_missing_service_does_not_prevent_using_profile(self):
        self.client.force_login(self.account())
        setup = self.client.get(reverse('candidate_app_setup'), {'lang': 'en'})
        self.assertContains(setup, 'data-push-key=""')
        self.assertContains(setup, reverse('candidate_profile'))
        self.assertEqual(self.request_subscription('enable').status_code, 400)
        self.assertFalse(CandidateDeviceSubscription.objects.exists())
