from io import StringIO

from django.core.management import call_command
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone

from eures_beta.introductions import offer_review_services as service
from eures_beta.introductions.models import CandidateProfileSharing
from eures_beta.matching.models import CandidateOfferMatch
from eures_beta.matching.services import calculate
from eures_beta.occupations.unified import canonical
from eures_beta.skills.common_source import source_for
from eures_beta.users.models import User


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True, DJANGO_ENVIRONMENT='local', EMAIL_DELIVERY_ENABLED=False
)
class ReusableConfirmationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_matching_trial', stdout=StringIO())
        cls.adviser = User.objects.create_user(
            'adviser-details@sample.example', kind='adviser'
        )

    def setUp(self):
        self.match = CandidateOfferMatch.objects.select_related(
            'candidate__user', 'offer'
        ).get(candidate__user__email='compatible@matching-trial.invalid')
        self.user = self.match.candidate.user
        self.review = service.request_offer_review(self.adviser, self.match.pk)

    def answer(self, row, value='yes', remember=False):
        with self.captureOnCommitCallbacks(execute=True):
            return service.answer(
                self.user,
                self.review.pk,
                row['key'],
                row['fingerprint'],
                value,
                remember_profile=remember,
            )

    def row(self, kind):
        return next(
            row for row in service.questions(self.review) if row['kind'] == kind
        )

    def test_offer_answer_recalculates_but_is_not_automatically_reused(self):
        offer = self.match.offer
        offer.data['occupation'] = {'rome_codes': ['I1308']}
        offer.save()
        before = calculate(self.match.candidate, offer)
        self.assertEqual(before.result['dimensions'][0]['established'], 0)
        self.answer(self.row('occupation'))
        current = self.match.evaluations.latest('pk')
        self.assertEqual(current.result['dimensions'][0]['established'], 10)
        self.match.candidate.refresh_from_db()
        self.assertEqual(self.match.candidate.matching_answers, {})
        self.assertFalse(CandidateProfileSharing.objects.exists())
        offer.data['title'] = 'Changed job context'
        offer.save()
        self.assertEqual(
            calculate(self.match.candidate, offer).result['dimensions'][0][
                'established'
            ],
            0,
        )

    def test_skill_can_be_remembered_reused_and_revoked_by_its_owner(self):
        job = canonical('rome:D1108')
        skill = next(
            key
            for key, row in source_for(job)['skills'].items()
            if row['kind'] == 'skill'
            and key not in self.match.candidate.acquired_skills
        )
        profile = self.match.candidate
        profile.occupation_skills = {}
        profile.save()
        offer = self.match.offer
        offer.data['occupation'] = {'rome_codes': ['D1108']}
        offer.data['occupationSkills'] = {job: {'skills': [skill]}}
        offer.save()
        row = self.row('skill')
        self.answer(row, remember=True)
        profile.refresh_from_db()
        key = 'skill:' + skill
        self.assertEqual(profile.matching_answers[key]['value'], 'yes')
        self.assertEqual(
            calculate(profile, offer).result['dimensions'][1]['established'], 40
        )
        # A new context invalidates the offer answer but keeps the explicit general skill.
        offer.data['title'] = 'Another kitchen job'
        offer.save()
        self.assertEqual(service.confirmed_values(self.review).get(row['key']), None)
        self.assertEqual(
            calculate(profile, offer).result['dimensions'][1]['established'], 40
        )
        self.client.force_login(self.user)
        url = reverse('candidate_profile')
        self.assertContains(self.client.get(url), 'answer_key')
        self.assertEqual(
            self.client.post(
                url,
                {'action': 'forget_answer', 'answer_key': key, 'updated_at': 'invalid'},
            ).status_code,
            409,
        )
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(csrf.post(url, {'action': 'forget_answer'}).status_code, 403)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                url,
                {
                    'action': 'forget_answer',
                    'answer_key': key,
                    'updated_at': profile.updated_at.isoformat(),
                },
            )
        self.assertEqual(response.status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.matching_answers, {})
        self.assertEqual(
            calculate(profile, offer).result['dimensions'][1]['established'], 0
        )

    def test_technical_reply_stays_separate_from_the_weighted_score(self):
        job = canonical('rome:I1308')
        self.match.offer.data.update(
            occupation={'rome_codes': ['I1308']},
            technicalDetails={job: {'heating:gas:maintenance': 'required'}},
        )
        self.match.offer.save()
        row = self.row('technical_detail')
        self.assertIn('heating:gas:maintenance', row['key'])
        initial = calculate(self.match.candidate, self.match.offer).result
        self.answer(row, remember=True)
        current = calculate(self.match.candidate, self.match.offer).result
        self.assertEqual(current['technical_details'][0]['state'], 'match')
        self.assertEqual(current['established'], initial['established'])
        self.assertFalse(current['blocked'])
        self.assertFalse(CandidateProfileSharing.objects.exists())

    def test_schedule_points_follow_the_current_explicit_answer(self):
        row = self.row('schedule')
        self.answer(row)
        current = calculate(self.match.candidate, self.match.offer).result
        schedule = next(item for item in current['rows'] if item['key'] == 'schedule')
        self.assertEqual(schedule['reason'], 'confirmed_in_conversation')

    def test_related_occupation_alone_can_be_reviewed_without_becoming_a_match(self):
        profile = self.match.candidate
        profile.project_mode = 'occupation'
        profile.occupation_references = [
            'esco:http://data.europa.eu/esco/occupation/7259dc48-004a-4ceb-aa4e-5bbd548c2397'
        ]
        profile.save()
        offer = self.match.offer
        offer.data = {
            'title': 'Fictional heating offer',
            'companyName': 'Fictional employer',
            'city': 'Fictional place',
            'description': 'Fictional duties',
            'occupation': {
                'uris': [
                    'http://data.europa.eu/esco/occupation/3ce9c89d-6f1a-48b5-942d-386e46e2fd06'
                ]
            },
        }
        offer.structured_requirements = {}
        offer.save()
        evaluation = calculate(profile, offer)
        self.assertEqual(evaluation.result['matched'], 0)
        self.assertEqual(evaluation.result['established'], 5)
        self.client.force_login(self.adviser)
        page = self.client.get(reverse('matching_detail', args=[self.match.pk]))
        self.assertTrue(page.context['can_retain'])
        from eures_beta.matching.services import decide

        decide(self.match.pk, evaluation.pk, 'retained', by_adviser=self.adviser)
        self.match.refresh_from_db()
        self.assertEqual(self.match.decision, 'retained')
