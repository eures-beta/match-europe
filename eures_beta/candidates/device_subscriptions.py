"""Validation for browser-generated Web Push subscription data."""

import base64
import binascii
import re
from urllib.parse import urlsplit

from django.conf import settings

PROVIDERS = {
    'fcm.googleapis.com',
    'updates.push.services.mozilla.com',
    'web.push.apple.com',
}


def endpoint_value(value):
    if (
        not isinstance(value, str)
        or len(value) > 1024
        or re.search(r'[\s\x00-\x1f\x7f\\]', value)
    ):
        raise ValueError
    parsed = urlsplit(value)
    host = parsed.hostname or ''
    if (
        parsed.scheme != 'https'
        or parsed.netloc != host
        or parsed.fragment
        or len(parsed.path) < 2
        or not (
            host in PROVIDERS
            or host.endswith(('.push.apple.com', '.notify.windows.com'))
        )
    ):
        raise ValueError
    return value


def decode_key(value, size):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value):
        raise ValueError
    try:
        raw = base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
    except binascii.Error as exc:
        raise ValueError from exc
    if len(raw) != size or base64.urlsafe_b64encode(raw).decode().rstrip('=') != value:
        raise ValueError
    if size == 65:
        # Validate an uncompressed point on NIST P-256 without a new dependency.
        prime = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
        b = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
        x, y = int.from_bytes(raw[1:33]), int.from_bytes(raw[33:])
        if raw[0] != 4 or max(x, y) >= prime or (y * y - x * x * x + 3 * x - b) % prime:
            raise ValueError
    return value


def application_key():
    try:
        return decode_key(settings.CANDIDATE_PUSH_PUBLIC_KEY, 65)
    except ValueError:
        return ''
