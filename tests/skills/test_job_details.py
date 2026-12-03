from datetime import date

from django.test import SimpleTestCase

from eures_beta.occupations.unified import canonical
from eures_beta.skills.job_details import catalogue, clean, reusable
from eures_beta.matching.engine import evaluate


class JobDetailsTests(SimpleTestCase):
    def test_equipment_and_intervention_are_distinct_from_priorities(self):
        job = canonical('rome:I1308')
        rows = catalogue(job, 'fr')
        self.assertIn('heating:gas:maintenance', rows)
        self.assertIn('heating:pellets:installation', rows)
        self.assertNotIn('heating:gas', rows)
        for language in ('fr', 'en', 'de'):
            self.assertTrue(catalogue(job, language)['heating:oil:repair']['label'])
        data = {job: {'heating:gas:maintenance': 'required'}}
        self.assertEqual(clean(data, [job], role='employer'), data)
        for value in (
            {job: {'heating:gas:maintenance': 'independent'}},
            {job: {'invented': 'required'}},
            {'rome:D1108': {'heating:gas:maintenance': 'required'}},
        ):
            with self.assertRaises(ValueError):
                clean(value, [job], role='employer')

    def test_details_are_unscored_and_unknown_is_not_a_gap(self):
        job = canonical('rome:I1308')
        offer = {
            'occupation': {'rome_codes': ['I1308']},
            'technicalDetails': {
                job: {
                    'heating:gas:maintenance': 'required',
                    'heating:oil:repair': 'training',
                }
            },
        }
        baseline = evaluate({}, offer, today=date(2026, 12, 2))
        self.assertEqual(
            [r['state'] for r in baseline['technical_details']], ['unknown', 'unknown']
        )
        for value, state in [
            ('independent', 'match'),
            ('assisted', 'unknown'),
            ('learning', 'unknown'),
            ('not_practised', 'mismatch'),
        ]:
            result = evaluate(
                {'technical_details': {job: {'heating:gas:maintenance': value}}},
                offer,
                today=date(2026, 12, 2),
            )
            self.assertEqual(result['technical_details'][0]['state'], state)
            self.assertEqual(result['established'], baseline['established'])
            self.assertFalse(result['blocked'])

    def test_reusable_answer_must_have_a_catalogue_source(self):
        job = canonical('rome:I1308')
        memory = {
            'technical_detail:heating:gas:maintenance': {
                'kind': 'technical_detail',
                'reference': 'heating:gas:maintenance',
                'occupation': job,
                'value': 'yes',
            }
        }
        self.assertEqual(reusable(memory), memory)
        memory['technical_detail:heating:gas:maintenance']['occupation'] = 'rome:D1108'
        with self.assertRaises(ValueError):
            reusable(memory)
