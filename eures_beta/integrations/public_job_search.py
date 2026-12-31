"""Read-only live employer offers for the disposable adviser-lab pilot.

Public, documented SmartRecruiters Posting API (no authentication for public
postings): https://developers.smartrecruiters.com/docs/endpoints and
https://developers.smartrecruiters.com/docs/customer-overview . This is explicitly
not a PES/EURES connector and is not an exhaustive search of the job market.
No free-form candidate evidence, contacts or identity leave Match Europe.
"""

import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

API = 'https://api.smartrecruiters.com/v1/companies/'
EMPLOYERS = {'AccorHotel': 'Accor', 'relaischateaux': 'Relais & Châteaux'}
MAX_BYTES = 500_000
REQUEST_TIMEOUT = 4
BUDGET_SECONDS = 12
LIST_LIMIT = 12
MAX_OFFERS = 4

# For the Jarny/Metz pilot, a shortlist of nearby named towns; no travel time
# or radius is inferred, and this subset is not comprehensive.
PILOT_CITIES = frozenset(
    {
        'jarny',
        'conflans en jarnisy',
        'metz',
        'moulins les metz',
        'woippy',
        'montigny les metz',
        'hauconcourt',
        'amneville',
        'talange',
        'maizieres les metz',
        'val de briey',
        'briey',
        'thionville',
        'nancy',
        'laxou',
        'pont a mousson',
        'rombas',
        'marly',
        'hayange',
    }
)
SEARCH_TERMS = ('serveur', 'rang')
TITLE_WORDS = re.compile(
    r'\b(?:serveur|serveuse|waiter|waitress|commis de salle|chef de rang|service en salle)\b'
)
KEYWORDS = frozenset(
    {
        'serveur',
        'serveuse',
        'service en salle',
        'restauration en salle',
        'waiter',
        'waitress',
        'restaurant server',
        'chef de rang',
        'commis de salle',
    }
)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _normalize(value):
    if not isinstance(value, str):
        return ''
    decomposed = unicodedata.normalize('NFKD', value.casefold())
    plain = ''.join(c for c in decomposed if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', plain).split())


def _clean(value, length):
    if not isinstance(value, str):
        return None
    # Plain, short display labels only; never transmit raw ad HTML or contacts.
    value = ' '.join(value.split()).strip()
    return value[:length] or None


def _read_json(url, deadline):
    time_left = deadline - time.monotonic()
    if time_left <= 0:
        raise TimeoutError()
    request = Request(url, headers={'Accept': 'application/json'}, method='GET')
    with build_opener(_NoRedirect()).open(
        request, timeout=min(REQUEST_TIMEOUT, time_left)
    ) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or deadline < time.monotonic():
        raise ValueError('Public offer response outside budget')
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError('Invalid public offer response')
    return result


def _posting_url(value, company, job_id):
    if not isinstance(value, str) or len(value) > 400:
        return None
    url = urlsplit(value)
    segments = url.path.strip('/').split('/')
    if (
        url.scheme != 'https'
        or url.netloc != 'jobs.smartrecruiters.com'
        or url.query
        or url.fragment
        or len(segments) != 2
        or segments[0].casefold() != company.casefold()
        or not re.fullmatch(re.escape(job_id) + r'(?:-[A-Za-z0-9_-]+)?', segments[1])
    ):
        return None
    return value


def _custom_label(data, field_name):
    custom = data.get('customField')
    if not isinstance(custom, list):
        return None
    return next(
        (
            _clean(field.get('valueLabel'), 60)
            for field in custom
            if isinstance(field, dict) and field.get('fieldLabel') == field_name
        ),
        None,
    )


def _eligible(data, country, scope):
    if not isinstance(data, dict):
        return False
    loc = data.get('location')
    title = _normalize(data.get('name'))
    if not isinstance(loc, dict) or not TITLE_WORDS.search(title):
        return False
    if _normalize(loc.get('country')) != country:
        return False
    if country == 'fr':
        if _normalize(loc.get('region')) != 'grand est':
            return False
        if scope == 'pilot' and _normalize(loc.get('city')) not in PILOT_CITIES:
            return False
    return bool(_clean(loc.get('city'), 80))


def _detail(data, company, job_id, country, scope):
    if (
        data.get('active') is not True
        or data.get('visibility') != 'PUBLIC'
        or data.get('id') != job_id
        or not _eligible(data, country, scope)
        or not isinstance(data.get('company'), dict)
        or _normalize(data['company'].get('identifier')) != _normalize(company)
    ):
        return None
    url = _posting_url(data.get('postingUrl'), company, job_id)
    published = data.get('releasedDate')
    if not url or not isinstance(published, str):
        return None
    try:
        stamp = datetime.fromisoformat(published.replace('Z', '+00:00'))
        if stamp.tzinfo is None or stamp > datetime.now(timezone.utc):
            return None
        day = stamp.date().isoformat()
    except ValueError:
        return None
    location = data['location']
    return {
        'id': job_id,
        'title': _clean(data.get('name'), 160),
        'city': _clean(location.get('city'), 80),
        'country': country.upper(),
        # Accor's explicit Job Type/Job Schedule labels may differ from the
        # API's typeOfEmployment id; do not infer CDI/CDD or absence of splits.
        'contract': _custom_label(data, 'Job Type'),
        'schedule': _custom_label(data, 'Job Schedule'),
        'published_date': day,
        'url': url,
        'source': f'{EMPLOYERS[company]} (SmartRecruiters)',
    }


def search_public_jobs(country, area, keyword):
    """Return a bounded public-catalogue result, or unsupported/unavailable.

    country: 'FR'/'LU'; area: 'Jarny', 'Metz', 'Grand Est' or 'Luxembourg'.
    keyword: a canonical occupation label, not a candidate's free-form text.
    For the pilot, nearby named towns in Grand Est are filtered locally from
    regional results; the user's travel constraint must be checked separately.
    """
    country, area, keyword = map(_normalize, (country, area, keyword))
    scope = None
    if country in ('fr', 'france'):
        country = 'fr'
        if area in ('jarny', 'metz'):
            scope = 'pilot'
        elif area == 'grand est':
            scope = 'region'
    elif country in ('lu', 'luxembourg'):
        country = 'lu'
        if area in (
            'luxembourg',
            'grand duche du luxembourg',
            'sud du luxembourg',
            'esch sur alzette',
        ):
            scope = 'country'
    result = {
        'status': 'unsupported',
        'offers': [],
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'coverage': 'Offres publiques Accor et Relais & Châteaux uniquement ; pas de couverture exhaustive ni de trajet vérifié.',
        'sources': [],
        'partial': False,
    }
    if not scope or keyword not in KEYWORDS:
        return result
    result['area'] = {
        'pilot': 'Communes pilotes autour de Jarny/Metz',
        'region': 'Grand Est',
        'country': 'Luxembourg (ensemble du pays)',
    }[scope]
    result['keyword'] = 'service en salle'
    deadline = time.monotonic() + BUDGET_SECONDS
    candidates = {}
    successes = 0
    for company, label in EMPLOYERS.items():
        source = {'name': label, 'status': 'ok', 'list_requests_ok': 0}
        result['sources'].append(source)
        for term in SEARCH_TERMS:
            params = {'country': country, 'q': term, 'limit': LIST_LIMIT}
            if country == 'fr':
                params['region'] = 'Grand Est'
            url = API + company + '/postings?' + urlencode(params)
            try:
                data = _read_json(url, deadline)
                content, total = data.get('content'), data.get('totalFound')
                if (
                    not isinstance(content, list)
                    or not isinstance(total, int)
                    or total < 0
                    or len(content) > LIST_LIMIT
                ):
                    raise ValueError('Invalid posting list')
                source['list_requests_ok'] += 1
                successes += 1
                if total > len(content):
                    result['partial'] = True
                for item in content:
                    if not _eligible(item, country, scope):
                        continue
                    job_id = item.get('id')
                    if isinstance(job_id, str) and re.fullmatch(r'\d{1,20}', job_id):
                        candidates[(company, job_id)] = item
            except (OSError, ValueError, TypeError):
                source['status'] = (
                    'partial' if source['list_requests_ok'] else 'unavailable'
                )
                result['partial'] = True
        if source['list_requests_ok'] == 1:
            source['status'] = 'partial'
    if not successes:
        result['status'] = 'unavailable'
        return result
    result['status'] = 'ok'
    # Most recently published first; limit detail calls independently of lists.
    ordered = sorted(
        candidates,
        key=lambda key: _clean(candidates[key].get('releasedDate'), 50) or '',
        reverse=True,
    )
    if len(ordered) > MAX_OFFERS:
        result['partial'] = True
    for company, job_id in ordered[:MAX_OFFERS]:
        try:
            data = _read_json(API + company + '/postings/' + job_id, deadline)
            offer = _detail(data, company, job_id, country, scope)
            if offer:
                result['offers'].append(offer)
            else:
                result['partial'] = True
        except (OSError, ValueError, TypeError):
            result['partial'] = True
    return result
