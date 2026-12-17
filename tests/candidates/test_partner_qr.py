from uuid import uuid4

from django.test import TestCase
from django.urls import reverse

from eures_beta.candidates import registration
from eures_beta.candidates.models import PartnerQRCode
from eures_beta.users.models import User
from tests.candidates.test_registration import answers


class PartnerQRTests(TestCase):
    def test_access_and_download(self):
        url = reverse('partner_qr_codes')
        for role in ('candidate', 'employer', 'adviser'):
            user = User.objects.create_user(email=f'{role}@example.invalid', kind=role)
            self.client.force_login(user)
            if role != 'adviser':
                self.assertEqual(
                    self.client.post(url, {'partner': 'Test'}, secure=True).status_code,
                    403,
                )
        self.client.post(url, {'partner': '   '}, secure=True)
        self.assertRedirects(
            self.client.post(url + '?lang=fr', {'partner': 'Agence test'}, secure=True),
            url + '?lang=fr',
        )
        code = PartnerQRCode.objects.get()
        for lang, title in [
            ('fr', 'Créer un QR code'),
            ('en', 'Create a QR code'),
            ('de', 'QR-Code erstellen'),
        ]:
            page = self.client.get(url + '?lang=' + lang, secure=True)
            self.assertContains(page, title)
            self.assertContains(page, 'Agence test')
        image = reverse('partner_qr_png', args=[code.pk])
        response = self.client.get(image + '?download=1', secure=True)
        self.assertTrue(response.content.startswith(b'\x89PNG'))
        self.assertIn('attachment', response['Content-Disposition'])
        self.client.logout()
        self.assertEqual(self.client.get(image, secure=True).status_code, 403)
        code.refresh_from_db()
        self.assertEqual(code.scans, 0)

    def test_confirmation_only_once(self):
        code = PartnerQRCode.objects.create(partner='Test')
        self.assertEqual(
            self.client.get(
                reverse('partner_qr_scan', args=[uuid4()]), secure=True
            ).status_code,
            404,
        )
        for _ in range(2):
            self.assertRedirects(
                self.client.get(
                    reverse('partner_qr_scan', args=[code.pk]), secure=True
                ),
                '/candidate/?lang=fr',
            )
        pending = registration.create_request(
            'test@example.invalid',
            answers(),
            'fr',
            qr_id=self.client.session['partner_qr'],
        )
        code.refresh_from_db()
        self.assertEqual((code.scans, code.registrations), (2, 0))
        token = registration.token_for(pending)
        self.assertEqual(registration.confirm_registration(token).status, 'created')
        self.assertIsNone(registration.confirm_registration(token))
        second = registration.create_request(
            'test@example.invalid', answers(), 'fr', qr_id=str(code.pk)
        )
        self.assertEqual(
            registration.confirm_registration(registration.token_for(second)).status,
            'review',
        )
        code.refresh_from_db()
        self.assertEqual(code.registrations, 1)
