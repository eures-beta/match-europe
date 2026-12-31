"""Bounded, read-only mobility tools for the non-production pilot.

Road: official IGN routing between public municipality centres, not live traffic.
Rail: dated, direct TER journeys from the official SNCF GTFS (ODbL), not realtime.
No address, conversation, identity or candidate details are sent to these APIs.
"""

import csv
import io
import json
import math
import re
import time
import zipfile
from datetime import date, datetime, timedelta
from functools import lru_cache
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo

from eures_beta.integrations.albert import NoRedirect

GEO = 'https://geo.api.gouv.fr/communes/'
IGN = 'https://data.geopf.fr/navigation/itineraire'
IGN_SOURCE = 'https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-itineraire/'
SNCF = 'https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip'
SNCF_SOURCE = 'https://transport.data.gouv.fr/datasets/horaires-sncf'
STATIONS = {'Jarny': '87192666', 'Metz': '87192039'}


def _get(url, limit, timeout=8):
    start = time.monotonic()
    req = Request(
        url, headers={'User-Agent': 'Match-Europe-disposable-mobility-lab/1.0'}
    )
    with build_opener(NoRedirect()).open(req, timeout=timeout) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit or time.monotonic() - start > timeout + 2:
        raise ValueError('response budget')
    return raw


@lru_cache(maxsize=32)
def _centre(code):
    if re.fullmatch(r'\d{5}|2[AB]\d{3}', code) is None:
        raise ValueError('invalid municipality code')
    data = json.loads(_get(GEO + code + '?fields=nom,centre', 16000))
    coords = data['centre']['coordinates']
    if (
        data['code'] != code
        or len(coords) != 2
        or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in coords)
    ):
        raise ValueError('invalid centre')
    lon, lat = coords
    if not -180 <= lon <= 180 or not -90 <= lat <= 90:
        raise ValueError('invalid centre coordinates')
    return f'{lon},{lat}'


@lru_cache(maxsize=16)
def _road(start_code, end_code, hour):
    params = urlencode(
        dict(
            resource='bdtopo-osrm',
            start=_centre(start_code),
            end=_centre(end_code),
            profile='car',
            optimization='fastest',
            getSteps='false',
            getBbox='false',
            distanceUnit='kilometer',
            timeUnit='minute',
        )
    )
    result = json.loads(_get(IGN + '?' + params, 400000, 10))
    distance, duration = result['distance'], result['duration']
    if (
        result.get('distanceUnit') != 'kilometer'
        or result.get('timeUnit') != 'minute'
        or not all(
            isinstance(v, (int, float)) and math.isfinite(v) and 0 < v < 1000
            for v in (distance, duration)
        )
    ):
        raise ValueError('invalid route')
    return {
        'distance_km': round(distance, 1),
        'duration_minutes': round(duration),
        'resource_version': str(result.get('resourceVersion') or '')[:30],
        'source': IGN_SOURCE,
    }


def road_route(start_code, end_code):
    try:
        return _road(start_code, end_code, int(time.time() // 3600))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def example_date(text, today=None):
    today = today or datetime.now(ZoneInfo('Europe/Paris')).date()
    iso = re.search(r'\b(20\d{2}-\d{2}-\d{2})\b', text)
    if iso:
        try:
            return date.fromisoformat(iso.group(1))
        except ValueError:
            return None
    low = text.casefold()
    if any(w in low for w in ('aujourd’hui', "aujourd'hui", 'today', 'heute')):
        return today
    if any(w in low for w in ('demain', 'tomorrow', 'morgen')):
        return today + timedelta(days=1)
    for i, words in enumerate(
        (
            ('lundi', 'monday', 'montag'),
            ('mardi', 'tuesday', 'dienstag'),
            ('mercredi', 'wednesday', 'mittwoch'),
            ('jeudi', 'thursday', 'donnerstag'),
            ('vendredi', 'friday', 'freitag'),
            ('samedi', 'saturday', 'samstag'),
            ('dimanche', 'sunday', 'sonntag'),
        )
    ):
        if any(re.search(r'\b' + w + r'\b', low) for w in words):
            return today + timedelta(days=(i - today.weekday()) % 7 or 7)
    # Explicitly described as an example, not today's last available train.
    return today + timedelta(days=(-today.weekday()) % 7 or 7)


@lru_cache(maxsize=1)
def _feed(hour):
    return _get(SNCF, 12_000_000, 12)


def _rows(archive, name):
    with archive.open(name) as source:
        yield from csv.DictReader(
            io.TextIOWrapper(source, encoding='utf-8-sig', newline='')
        )


def _minutes(time_text):
    h, m, s = map(int, time_text.split(':'))
    if not 0 <= h < 48 or not 0 <= m < 60 or not 0 <= s < 60:
        raise ValueError('invalid timetable')
    return h * 60 + m + s / 60


@lru_cache(maxsize=8)
def _rail(day, hour):
    """Stream only the two pilot station stops. Never extract files to disk."""
    with zipfile.ZipFile(io.BytesIO(_feed(hour))) as archive:
        if sum(f.file_size for f in archive.infolist()) > 120_000_000:
            raise ValueError('invalid feed length')
        info = next(_rows(archive, 'feed_info.txt'))
        raw_day = day.strftime('%Y%m%d')
        if not info['feed_start_date'] <= raw_day <= info['feed_end_date']:
            return None
        stop_ids = {
            'StopPoint:OCETrain TER-' + code: name for name, code in STATIONS.items()
        }
        calls = {}
        for row in _rows(archive, 'stop_times.txt'):
            station = stop_ids.get(row['stop_id'])
            if station:
                calls.setdefault(row['trip_id'], {}).setdefault(station, []).append(row)
        matching = {k: v for k, v in calls.items() if len(v) == 2}
        trip_service = {
            row['trip_id']: row['service_id']
            for row in _rows(archive, 'trips.txt')
            if row['trip_id'] in matching
        }
        running = {
            row['service_id']
            for row in _rows(archive, 'calendar_dates.txt')
            if row['date'] == raw_day and row['exception_type'] == '1'
        }
        result = {'outbound': set(), 'return': set()}
        for trip, stops in matching.items():
            if trip_service.get(trip) not in running:
                continue
            for a, b, key in [
                ('Jarny', 'Metz', 'outbound'),
                ('Metz', 'Jarny', 'return'),
            ]:
                for dep in stops[a]:
                    for arr in stops[b]:
                        if (
                            int(dep['stop_sequence']) >= int(arr['stop_sequence'])
                            or dep.get('pickup_type') == '1'
                            or arr.get('drop_off_type') == '1'
                        ):
                            continue
                        start, end = _minutes(dep['departure_time']), _minutes(
                            arr['arrival_time']
                        )
                        if 0 < end - start < 180 and start < 1440 and end < 1440:
                            result[key].add(
                                (
                                    dep['departure_time'][:5],
                                    arr['arrival_time'][:5],
                                    round(end - start),
                                )
                            )
        return {
            'date': day.isoformat(),
            'feed_version': info['feed_version'],
            'outbound': sorted(result['outbound']),
            'return': sorted(result['return']),
            'source': SNCF_SOURCE,
        }


def rail_timetable(day):
    if (
        not day
        or day < datetime.now(ZoneInfo('Europe/Paris')).date()
        or day > datetime.now(ZoneInfo('Europe/Paris')).date() + timedelta(days=151)
    ):
        return None
    try:
        return _rail(day, int(time.time() // 3600))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        StopIteration,
        zipfile.BadZipFile,
        csv.Error,
    ):
        return None
