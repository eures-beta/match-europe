import io
import json
import wave
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.test import Client, TestCase, SimpleTestCase, override_settings
from django.urls import reverse

from eures_beta.integrations.albert import AlbertError
from eures_beta.integrations.albert_audio import (
    ENDPOINT,
    MODEL,
    MAX_WAV_BYTES,
    transcribe_wav,
    validate_wav,
)
from eures_beta.users.test_accounts import prepared_user
from eures_beta.www.adviser import albert_lab


def wav_bytes(rate=16000, frames=16000, channels=1):
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b'\x11\x00' * frames * channels)
    return output.getvalue()


@override_settings(ALBERT_SIMULATED=False, ALBERT_API_KEY='test-not-a-real-key')
class AudioTransportTests(SimpleTestCase):
    def test_valid_wav(self):
        validate_wav(wav_bytes())
        for data in (
            b'not audio',
            wav_bytes(rate=48000),
            wav_bytes(channels=2),
            wav_bytes(frames=1),
            b'a' * (MAX_WAV_BYTES + 1),
        ):
            with self.assertRaises(ValueError):
                validate_wav(data)

    @patch('eures_beta.integrations.albert_audio.build_opener')
    def test_whisper_multipart_and_bounded_result(self, opener):
        audio = wav_bytes()
        response = MagicMock()
        response.read.return_value = json.dumps(
            {'text': 'Je cherche un emploi de serveur.'}
        ).encode()
        opener.return_value.open.return_value.__enter__.return_value = response
        result = transcribe_wav(audio, language='fr')
        self.assertEqual(result['text'], 'Je cherche un emploi de serveur.')
        self.assertEqual(result['model'], MODEL)
        request = opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, ENDPOINT)
        self.assertIn(audio, request.data)
        self.assertIn(MODEL.encode(), request.data)
        self.assertIn(b'name="language"\r\n\r\nfr', request.data)
        self.assertIn(b'filename="utterance.wav"', request.data)
        self.assertEqual(
            request.get_header('Authorization'), 'Bearer test-not-a-real-key'
        )
        self.assertIn(
            'multipart/form-data; boundary=', request.get_header('Content-type')
        )

    @patch('eures_beta.integrations.albert_audio.build_opener')
    def test_no_network_for_invalid_or_simulated(self, opener):
        with self.assertRaises(ValueError):
            transcribe_wav(b'fake', language='fr')
        with override_settings(ALBERT_SIMULATED=True):
            with self.assertRaises(AlbertError):
                transcribe_wav(wav_bytes(), language='fr')
        opener.assert_not_called()


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True,
    DJANGO_ENVIRONMENT='preview',
    EMAIL_DELIVERY_ENABLED=False,
    ALBERT_SIMULATED=False,
    ALBERT_API_KEY='test-not-a-real-key',
)
class AudioViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_test_accounts', minimal=True, stdout=StringIO())

    def setUp(self):
        self.adviser = prepared_user('adviser')
        self.client.force_login(self.adviser)
        self.endpoint = reverse('adviser_albert_lab_transcribe')
        albert_lab._audio_calls.clear()

    def send(self, client=None, accepted=True, payload=None):
        return (client or self.client).post(
            self.endpoint,
            wav_bytes() if payload is None else payload,
            content_type='audio/wav',
            HTTP_X_LAB_FICTIONAL='1' if accepted else '0',
        )

    @patch('eures_beta.www.adviser.albert_lab.transcribe_wav')
    def test_transcribe_authorized(self, transcribe):
        transcribe.return_value = {'text': 'Bonjour', 'model': MODEL}
        response = self.send()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['text'], 'Bonjour')
        self.assertEqual(transcribe.call_args.args[0], wav_bytes())
        self.assertIn('no-store', response['Cache-Control'])

    @patch('eures_beta.www.adviser.albert_lab.transcribe_wav')
    def test_rejects_production_nonconsent_unauthed_and_csrf(self, transcribe):
        self.assertEqual(self.send(accepted=False).status_code, 400)
        self.assertEqual(self.send(payload=b'bad').status_code, 400)
        with override_settings(DJANGO_ENVIRONMENT='production'):
            self.assertEqual(self.send().status_code, 404)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.adviser)
        self.assertEqual(self.send(client=csrf_client).status_code, 403)
        self.client.logout()
        self.assertEqual(self.send().status_code, 404)
        transcribe.assert_not_called()

    @patch('eures_beta.www.adviser.albert_lab.transcribe_wav')
    def test_rate_limit(self, transcribe):
        transcribe.return_value = {'text': 'Bonjour', 'model': MODEL}
        for _ in range(albert_lab.MAX_AUDIO_CALLS_PER_MINUTE):
            self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send().status_code, 429)
