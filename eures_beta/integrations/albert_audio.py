"""Small bounded Whisper transport for the disposable adviser lab."""

import io
import json
import time
import uuid
import wave
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from django.conf import settings
from django.views.decorators.debug import sensitive_variables

from eures_beta.integrations.albert import AlbertError, NoRedirect

ENDPOINT = 'https://albert.api.etalab.gouv.fr/v1/audio/transcriptions'
MODEL = 'openai/whisper-large-v3'
SAMPLE_RATE = 16000
MAX_SECONDS = 25
MAX_WAV_BYTES = SAMPLE_RATE * MAX_SECONDS * 2 + 4096
MAX_RESPONSE_BYTES = 16000


def validate_wav(payload):
    if not isinstance(payload, bytes) or not 44 <= len(payload) <= MAX_WAV_BYTES:
        raise ValueError('invalid audio size')
    try:
        with wave.open(io.BytesIO(payload), 'rb') as wav:
            if (
                wav.getnchannels() != 1
                or wav.getsampwidth() != 2
                or wav.getframerate() != SAMPLE_RATE
                or wav.getcomptype() != 'NONE'
                or not SAMPLE_RATE // 5 <= wav.getnframes() <= SAMPLE_RATE * MAX_SECONDS
                or len(wav.readframes(wav.getnframes())) != wav.getnframes() * 2
            ):
                raise ValueError('invalid audio format')
    except (wave.Error, EOFError) as exc:
        raise ValueError('invalid WAV') from exc


@sensitive_variables()
def transcribe_wav(payload, *, language):
    validate_wav(payload)
    if settings.ALBERT_SIMULATED or not settings.ALBERT_API_KEY:
        raise AlbertError('albert_unavailable')
    lang = language.split('-')[0]
    if lang not in ('fr', 'en', 'de'):
        raise ValueError('invalid language')
    boundary = uuid.uuid4().hex
    parts = []
    # Small fictional pilot vocabulary, not a giant geographic prompt. The
    # separate catalogue resolves/asks for confirmation of place names.
    prompt = {
        'fr': "Entretien de recherche d'emploi. Serveur, restauration, restaurant, brasserie, bar. Jarny, Metz, Esch-sur-Alzette, Differdange, Liège, Oslo.",
        'en': 'Employment interview. Waiter, restaurant, bar, brasserie. Jarny, Metz, Esch-sur-Alzette, Differdange, Liège, Oslo.',
        'de': 'Arbeitsgespräch. Kellner, Restaurant, Bar, Brasserie. Jarny, Metz, Esch-sur-Alzette, Differdange, Lüttich, Oslo.',
    }[lang]
    for key, value in (
        ('model', MODEL),
        ('language', lang),
        ('response_format', 'json'),
        ('prompt', prompt),
    ):
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
        )
    parts += [
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="utterance.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode(),
        payload,
        f'\r\n--{boundary}--\r\n'.encode(),
    ]
    req = Request(
        ENDPOINT,
        data=b''.join(parts),
        headers={
            'Authorization': 'Bearer ' + settings.ALBERT_API_KEY,
            'Content-Type': 'multipart/form-data; boundary=' + boundary,
        },
        method='POST',
    )
    started = time.monotonic()
    try:
        with build_opener(NoRedirect()).open(req, timeout=25) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES or time.monotonic() - started > 30:
            raise ValueError('oversized response')
        data = json.loads(raw)
        text = data['text']
        if not isinstance(text, str) or not text.strip() or len(text.strip()) > 1000:
            raise AlbertError('albert_invalid_audio')
        return {'text': text.strip(), 'model': MODEL}
    except HTTPError as exc:
        raise AlbertError('albert_http_' + str(exc.code)) from None
    except (OSError, URLError, ValueError, KeyError, TypeError):
        raise AlbertError('albert_unavailable') from None
