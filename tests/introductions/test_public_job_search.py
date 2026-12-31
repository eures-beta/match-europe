"""Mocked regression tests for the disposable adviser-lab public job tool."""

from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from eures_beta.integrations import public_job_search as provider

ID = '123456789'
DETAIL_URL = provider.API + 'AccorHotel/postings/' + ID
PUBLIC_URL = 'https://jobs.smartrecruiters.com/AccorHotel/' + ID + '-serveur'


def posting(**updates):
    data = {
        'id': ID,
        'name': 'Serveur (H/F)',
        'location': {'country': 'fr', 'region': 'Grand Est', 'city': 'Hauconcourt'},
        'releasedDate': '2025-11-05T12:00:00Z',
        'company': {'identifier': 'AccorHotel'},
        'active': True,
        'visibility': 'PUBLIC',
        'postingUrl': PUBLIC_URL,
        # Conflicting vendor id/label; explicit contract and schedule win.
        'typeOfEmployment': {'id': 'permanent', 'label': 'Full-time'},
        'customField': [
            {'fieldLabel': 'Job Type', 'valueLabel': 'Temporary'},
            {'fieldLabel': 'Job Schedule', 'valueLabel': 'Casual'},
        ],
        'creator': {'email': 'nobody@example.invalid'},
        'jobAd': {
            'sections': {'jobDescription': {'text': '<p>Forbidden raw content</p>'}}
        },
    }
    data.update(updates)
    return data


class PublicJobSearchTests(SimpleTestCase):
    @patch.object(provider, '_read_json')
    def test_pilot_deduplicates_verifies_active_offer_and_contract(self, read):
        def payload(url, _deadline):
            if url == DETAIL_URL:
                return posting()
            if '/AccorHotel/' in url:
                return {'content': [posting()], 'totalFound': 1}
            return {'content': [], 'totalFound': 0}

        read.side_effect = payload
        result = provider.search_public_jobs('FR', 'Jarny', 'serveur')
        self.assertEqual(result['status'], 'ok')
        self.assertFalse(result['partial'])
        self.assertEqual(len(result['offers']), 1)
        offer = result['offers'][0]
        self.assertEqual(offer['city'], 'Hauconcourt')
        self.assertEqual(offer['contract'], 'Temporary')
        self.assertEqual(offer['schedule'], 'Casual')
        self.assertEqual(offer['url'], PUBLIC_URL)
        self.assertNotIn('creator', offer)
        self.assertNotIn('jobAd', offer)
        self.assertEqual(
            sum(call.args[0] == DETAIL_URL for call in read.call_args_list), 1
        )

    @patch.object(provider, '_read_json')
    def test_not_eligible_wrong_city_country_title(self, read):
        rows = [
            posting(
                location={'country': 'fr', 'region': 'Grand Est', 'city': 'Strasbourg'}
            ),
            posting(
                location={'country': 'de', 'region': 'Grand Est', 'city': 'Hauconcourt'}
            ),
            posting(name='Chef de partie Cuisine'),
        ]
        read.return_value = {'content': rows, 'totalFound': len(rows)}
        result = provider.search_public_jobs('FR', 'Metz', 'serveur')
        self.assertEqual(result['offers'], [])
        self.assertEqual(result['status'], 'ok')
        self.assertFalse(result['partial'])
        self.assertEqual(read.call_count, 4)

    @patch.object(provider, '_read_json')
    def test_reject_inactive_private_malformed_and_nonprovider_urls(self, read):
        for invalid in (
            posting(active=False),
            posting(visibility='INTERNAL'),
            posting(postingUrl='https://example.invalid/path'),
            posting(postingUrl=PUBLIC_URL + '?email=x'),
            posting(company={'identifier': 'wrong'}),
        ):
            with self.subTest(invalid=invalid):
                read.reset_mock()

                def payload(url, _deadline):
                    if url == DETAIL_URL:
                        return invalid
                    if '/AccorHotel/' in url:
                        return {'content': [posting()], 'totalFound': 1}
                    return {'content': [], 'totalFound': 0}

                read.side_effect = payload
                result = provider.search_public_jobs('FR', 'Jarny', 'serveur')
                self.assertEqual(result['offers'], [])
                self.assertTrue(result['partial'])

    @patch.object(provider, '_read_json')
    def test_distinguish_error_from_no_matching_offers(self, read):
        read.side_effect = TimeoutError
        result = provider.search_public_jobs('LU', 'Luxembourg', 'serveur')
        self.assertEqual(result['status'], 'unavailable')
        self.assertEqual(result['offers'], [])
        self.assertTrue(result['partial'])

        read.side_effect = None
        read.return_value = {'content': [], 'totalFound': 0}
        result = provider.search_public_jobs('LU', 'Luxembourg', 'serveur')
        self.assertEqual(result['status'], 'ok')
        self.assertFalse(result['partial'])
        self.assertEqual(result['offers'], [])

    @patch.object(provider, '_read_json')
    def test_never_sends_freeform_candidate_data_or_unknown_locations(self, read):
        for args in (
            ('FR', 'Jarny', 'je suis Paul, paul@example.invalid'),
            ('FR', '5 rue des exemples', 'serveur'),
            ('https://example.invalid', 'Jarny', 'serveur'),
            ('NO', 'Oslo', 'serveur'),
        ):
            self.assertEqual(
                provider.search_public_jobs(*args)['status'], 'unsupported'
            )
        read.assert_not_called()

    @patch.object(provider, 'build_opener')
    def test_bounded_transport_rejects_oversized_response(self, opener):
        response = MagicMock()
        response.read.return_value = b'x' * (provider.MAX_BYTES + 1)
        opener.return_value.open.return_value.__enter__.return_value = response
        with self.assertRaises(ValueError):
            provider._read_json(DETAIL_URL, provider.time.monotonic() + 10)
        response.read.assert_called_once_with(provider.MAX_BYTES + 1)
        request = opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, DETAIL_URL)
        self.assertEqual(request.get_method(), 'GET')
        self.assertIsNone(request.get_header('Authorization'))
