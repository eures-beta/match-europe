import io
import zipfile
from datetime import date
from unittest.mock import patch

from django.test import SimpleTestCase
from eures_beta.integrations.public_mobility import _rail, example_date
from eures_beta.introductions.adviser_lab_context import Plan
from eures_beta.introductions.adviser_lab_public import apply_public_tools


class PublicMobilityTests(SimpleTestCase):
    def test_explicit_monday_and_example_date(self):
        today = date(2026, 12, 31)
        self.assertEqual(example_date('samedi', today), date(2027, 1, 2))
        self.assertEqual(example_date('trajet', today), date(2027, 1, 4))
        self.assertEqual(example_date('demain', today), date(2027, 1, 1))

    def test_stream_gtfs_date_and_return(self):
        b = io.BytesIO()
        j = 'StopPoint:OCETrain TER-87192666'
        m = 'StopPoint:OCETrain TER-87192039'
        with zipfile.ZipFile(b, 'w') as z:
            z.writestr(
                'feed_info.txt',
                'feed_start_date,feed_end_date,feed_version\n20261230,20270110,2026-12-30\n',
            )
            z.writestr('trips.txt', 'trip_id,service_id\na,1\nb,1\nno,2\n')
            z.writestr(
                'calendar_dates.txt',
                'service_id,date,exception_type\n1,20270104,1\n2,20270105,1\n',
            )
            z.writestr(
                'stop_times.txt',
                'trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,drop_off_type\n'
                + f'a,07:20:00,07:20:00,{j},1,0,1\na,07:54:00,07:54:00,{m},2,1,0\n'
                + f'b,18:21:00,18:21:00,{m},1,0,1\nb,18:53:00,18:53:00,{j},2,1,0\n'
                + f'no,21:00:00,21:00:00,{m},1,0,1\nno,21:30:00,21:30:00,{j},2,1,0\n',
            )
        with patch(
            'eures_beta.integrations.public_mobility._feed', return_value=b.getvalue()
        ):
            _rail.cache_clear()
            result = _rail(date(2027, 1, 4), 0)
            self.assertEqual(result['outbound'], [('07:20', '07:54', 34)])
            self.assertEqual(result['return'], [('18:21', '18:53', 32)])
            _rail.cache_clear()

    @patch('eures_beta.introductions.adviser_lab_public.rail_timetable')
    @patch('eures_beta.introductions.adviser_lab_public.road_route')
    def test_no_fixture_route_in_public_mode(self, road, rail):
        road.return_value = {
            'distance_km': 41.7,
            'duration_minutes': 47,
            'source': 'https://cartes.gouv.fr/aide/',
        }
        rail.return_value = {
            'date': '2027-01-04',
            'outbound': [('07:20', '07:54', 34)],
            'return': [('18:21', '18:53', 32)],
            'source': 'https://transport.data.gouv.fr/datasets/horaires-sncf',
        }
        plan = Plan(
            'route', None, 'route', {'home': 'Jarny'}, {}, 'Fictitious estimate'
        )
        result = apply_public_tools(
            plan,
            [{'role': 'candidate', 'text': 'Comment aller à Metz ?'}],
            'metz',
            'fr',
        )
        self.assertEqual(result.tool, 'public_mobility')
        self.assertIn('47 minutes', result.direct)
        self.assertIn('18:21', result.direct)
        self.assertNotIn('Fictitious', result.direct)
        self.assertEqual(len(result.data['sources']), 2)
        road.return_value = None
        rail.return_value = None
        result = apply_public_tools(
            plan,
            [{'role': 'candidate', 'text': 'Comment aller à Metz ?'}],
            'metz',
            'fr',
        )
        self.assertIn('ne dispose pas', result.direct)
        self.assertNotIn('34 minutes', result.direct)

    @patch('eures_beta.integrations.public_job_search.search_public_jobs')
    def test_public_offer_never_invents_salary_or_falls_back_to_fixture(self, search):
        search.return_value = {
            'status': 'ok',
            'offers': [
                {
                    'title': 'Serveur en extra',
                    'city': 'Hauconcourt',
                    'source': 'Accor',
                    'contract': 'Temporary',
                    'schedule': 'Casual',
                    'url': 'https://jobs.smartrecruiters.com/AccorHotel/123',
                }
            ],
        }
        p = Plan(
            'continue',
            'interest',
            'catalogue',
            {'home': 'Jarny', 'occupation': 'serveur'},
            {},
            'Fictitious offers',
        )
        result = apply_public_tools(
            p, [{'role': 'candidate', 'text': '2000 euros nets'}], None, 'fr'
        )
        self.assertEqual(result.tool, 'public_jobs')
        self.assertIn('Hauconcourt', result.direct)
        self.assertIn('salaire', result.direct)
        self.assertNotIn('1 911', result.direct)
        self.assertTrue(result.data['sources'])
        search.return_value = {'status': 'unavailable', 'offers': []}
        result = apply_public_tools(
            p, [{'role': 'candidate', 'text': '2000 euros nets'}], None, 'fr'
        )
        self.assertIn('ne vais pas inventer', result.direct)
        self.assertNotIn('Fictitious', result.direct)
