from copy import deepcopy
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.urls import reverse

from eures_beta.integrations import albert
from eures_beta.introductions import offer_review_services as service
from eures_beta.matching import description_topics as topics
from eures_beta.introductions.models import CandidateProfileSharing
from eures_beta.matching.models import CandidateOfferMatch
from eures_beta.matching.services import calculate, StaleEvaluation
from eures_beta.skills.job_details import reusable, text_topic_reference
from eures_beta.users.models import User

DATA = {
    'description': 'Soudage TIG sur aluminium. Utilisation de QCAD.',
    'desiredProfile': '',
}
ITEM = {
    'label': 'Soudage TIG sur aluminium',
    'field': 'description',
    'quote': 'Soudage TIG sur aluminium.',
}


@override_settings(ALBERT_SIMULATED=False, ALBERT_API_KEY='test-only')
class TopicExtractionTests(SimpleTestCase):
    def test_literal_topics_do_not_require_a_catalogue_or_send_candidate_data(self):
        with patch.object(
            albert, 'complete_json', return_value={'topics': [ITEM]}
        ) as complete:
            result = topics.extract({**DATA, 'country': 'FR', 'private': 'not sent'})
        self.assertEqual(result[0]['label'], ITEM['label'])
        self.assertEqual(result[0]['reference'], text_topic_reference(ITEM['label']))
        self.assertNotIn('private', complete.call_args.args[0][1]['content'])
        self.assertNotIn('country', complete.call_args.args[0][1]['content'])

    def test_inventions_contacts_wrong_sources_and_excess_are_refused(self):
        for item in [
            {**ITEM, 'label': 'Soudage MIG'},
            {**ITEM, 'quote': 'Invented quote'},
            {**ITEM, 'field': 'desiredProfile'},
            {
                **ITEM,
                'label': 'contact@example.invalid',
                'quote': 'contact@example.invalid',
            },
            {**ITEM, 'field': []},
        ]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                topics.validate({'topics': [item]}, DATA)
        with self.assertRaises(ValueError):
            topics.validate({'topics': [ITEM] * 9}, DATA)
        self.assertEqual(len(topics.validate({'topics': [ITEM] * 2}, DATA)), 1)

    def test_identity_retains_materials_and_does_not_infer_equivalence(self):
        self.assertNotEqual(
            text_topic_reference('Schweißnahtmaße'),
            text_topic_reference('Schweißnahtmasse'),
        )
        self.assertEqual(
            text_topic_reference(' Soudage  TIG '), text_topic_reference('soudage tig')
        )
        self.assertNotEqual(
            text_topic_reference('Soudage TIG aluminium'),
            text_topic_reference('Soudage TIG acier'),
        )
        self.assertNotEqual(
            text_topic_reference('Soudage TIG'), text_topic_reference('Soudage MIG')
        )

    @override_settings(ALBERT_SIMULATED=True)
    def test_simulation_is_explicit_and_empty_source_never_calls_a_service(self):
        with patch.object(albert, 'complete_json') as complete:
            self.assertEqual(topics.extract(DATA), [])
            result = topics.extract(
                {
                    'description': 'Technique : Soudage TIG sur aluminium',
                    'desiredProfile': '',
                }
            )
            self.assertEqual(result[0]['label'], ITEM['label'])
            self.assertEqual(topics.extract({}), [])
        complete.assert_not_called()


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True,
    DJANGO_ENVIRONMENT='local',
    EMAIL_DELIVERY_ENABLED=False,
    ALBERT_SIMULATED=False,
    ALBERT_API_KEY='test-only',
)
class TopicConversationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_matching_trial', stdout=StringIO())
        cls.adviser = User.objects.create_user(
            'topic-adviser@sample.example', kind='adviser'
        )

    def setUp(self):
        self.match = CandidateOfferMatch.objects.select_related(
            'candidate__user', 'offer'
        ).get(candidate__user__email='compatible@matching-trial.invalid')
        self.review = service.request_offer_review(self.adviser, self.match.pk)
        self.offer = self.match.offer
        self.offer.data.update(DATA)
        self.offer.save()
        self.user = self.match.candidate.user
        self.client.force_login(self.user)

    def prepare(self):
        with patch.object(albert, 'complete_json', return_value={'topics': [ITEM]}):
            return topics.prepare(self.offer)

    def row(self):
        return next(
            row
            for row in service.questions(self.review)
            if row['kind'] == 'offer_topic'
        )

    def answer(self, row, remember=False):
        with self.captureOnCommitCallbacks(execute=True):
            return service.answer(
                self.user,
                self.review.pk,
                row['key'],
                row['fingerprint'],
                'yes',
                remember_profile=remember,
            )

    def test_prepared_questions_are_unscored_and_do_not_change_either_form(self):
        before = deepcopy(self.offer.data)
        original = calculate(self.match.candidate, self.offer).result
        self.assertEqual(self.prepare()['status'], 'ready')
        row = self.row()
        self.assertEqual(row['presented']['expected']['quote'], ITEM['quote'])
        self.assertNotIn('occupation', row['presented']['expected'])
        self.answer(row)
        after = calculate(self.match.candidate, self.offer).result
        self.assertEqual(original['established'], after['established'])
        self.assertEqual(original['unresolved'], after['unresolved'])
        self.assertEqual(original['rows'], after['rows'])
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.data, before)
        self.match.candidate.refresh_from_db()
        self.assertEqual(self.match.candidate.matching_answers, {})
        self.assertFalse(CandidateProfileSharing.objects.exists())

    def test_answer_can_be_recalled_only_after_explicit_reuse_and_removed(self):
        self.prepare()
        row = self.row()
        self.answer(row, remember=True)
        profile = self.match.candidate
        profile.refresh_from_db()
        self.assertEqual(profile.matching_answers[row['key']]['label'], ITEM['label'])
        self.assertEqual(reusable(profile.matching_answers), profile.matching_answers)
        self.assertEqual(self.row()['remembered']['value'], 'yes')
        # A future offer with the same literal mention can recall, never auto-confirm.
        other = type(self.offer).objects.create(
            employer=self.offer.employer,
            session_key='fixture',
            preparation_agreed_at=self.offer.preparation_agreed_at,
            source_kind='manual',
            data={**self.offer.data, 'title': 'Another fictional offer'},
            validated_at=self.offer.validated_at,
        )
        with patch.object(albert, 'complete_json', return_value={'topics': [ITEM]}):
            topics.prepare(other)
        evaluation = calculate(profile, other)
        other_review = service.request_offer_review(self.adviser, evaluation.match_id)
        other_row = next(
            r
            for r in service.review_state(other_review)['rows']
            if r['kind'] == 'offer_topic'
        )
        self.assertEqual(other_row['remembered']['value'], 'yes')
        self.assertIsNone(other_row['answer'])
        self.offer.data['title'] = 'Another fictional offer context'
        self.offer.save()
        state = service.review_state(self.review)
        new_row = next(row for row in state['rows'] if row['kind'] == 'offer_topic')
        self.assertIsNone(new_row['answer'])
        self.assertEqual(new_row['remembered']['value'], 'yes')
        page = self.client.get(reverse('candidate_profile'))
        self.assertContains(page, ITEM['label'])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse('candidate_profile'),
                {
                    'action': 'forget_answer',
                    'answer_key': row['key'],
                    'updated_at': profile.updated_at.isoformat(),
                },
            )
        self.assertEqual(response.status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.matching_answers, {})
        self.assertEqual(self.review.answers.count(), 1)

    def test_source_edit_invalidates_old_answers_without_changing_other_questions(self):
        self.prepare()
        row = self.row()
        stable = next(
            r for r in service.questions(self.review) if r['kind'] == 'schedule'
        )
        self.answer(row)
        self.offer.data['description'] = 'Soudage MIG sur acier.'
        self.offer.save()
        self.assertFalse(
            any(r['kind'] == 'offer_topic' for r in service.questions(self.review))
        )
        self.assertEqual(
            next(r for r in service.questions(self.review) if r['kind'] == 'schedule')[
                'fingerprint'
            ],
            stable['fingerprint'],
        )
        with self.assertRaises(StaleEvaluation):
            self.answer(row)

    def test_unrelated_source_edit_preserves_the_literal_answer_but_updates_audit(self):
        self.prepare()
        row = self.row()
        event = self.answer(row)
        before = service.review_state(self.review)['fingerprint']
        self.offer.data['description'] += ' A different non-technical paragraph.'
        self.offer.save()
        self.prepare()
        state = service.review_state(self.review)
        current = next(r for r in state['rows'] if r['kind'] == 'offer_topic')
        self.assertEqual(current['fingerprint'], row['fingerprint'])
        self.assertEqual(current['answer'].pk, event.pk)
        self.assertNotEqual(
            current['presented']['expected']['source_fingerprint'],
            event.presented['expected']['source_fingerprint'],
        )
        self.assertNotEqual(state['fingerprint'], before)

    def test_lease_cache_and_source_change_during_call_discard_stale_result(self):
        with patch.object(
            albert, 'complete_json', return_value={'topics': [ITEM]}
        ) as complete:
            self.assertEqual(topics.prepare(self.offer)['status'], 'ready')
            topics.prepare(self.offer)
            complete.assert_called_once()
        self.offer.data['description'] += ' New source text.'
        self.offer.save()

        def changed(*args, **kwargs):
            data = {**self.offer.data, 'description': 'A different source'}
            type(self.offer).objects.filter(pk=self.offer.pk).update(data=data)
            return {'topics': [ITEM]}

        with patch.object(albert, 'complete_json', side_effect=changed):
            self.assertEqual(topics.prepare(self.offer)['status'], 'unprepared')
        self.offer.refresh_from_db()
        self.assertEqual(topics.current(self.offer)['items'], [])

    def test_failure_is_explicit_throttled_and_does_not_invent_a_topic(self):
        with patch.object(
            albert, 'complete_json', side_effect=albert.AlbertError('unavailable')
        ) as complete:
            self.assertEqual(topics.prepare(self.offer)['status'], 'unavailable')
            topics.prepare(self.offer)
            complete.assert_called_once()
        self.assertFalse(
            any(r['kind'] == 'offer_topic' for r in service.questions(self.review))
        )
        page = self.client.get(
            reverse('candidate_offer_confirmation', args=[self.review.pk]),
            {'lang': 'en'},
        )
        self.assertContains(page, 'missing experience remains unknown')

    def test_exact_selected_priority_is_not_asked_twice(self):
        from eures_beta.skills.common_source import source_for

        reference, skill = next(
            (key, row)
            for key, row in source_for('rome:D1108')['skills'].items()
            if row['kind'] == 'skill' and 3 <= len(row['labels']['fr']) <= 160
        )
        label = skill['labels']['fr']
        self.offer.data.update(
            description=label + '.',
            occupation={'rome_codes': ['D1108']},
            occupationSkills={'rome:D1108': {'skills': [reference]}},
        )
        self.offer.save()
        with patch.object(
            albert,
            'complete_json',
            return_value={
                'topics': [
                    {'label': label, 'field': 'description', 'quote': label + '.'}
                ]
            },
        ):
            topics.prepare(self.offer)
        self.assertEqual(len(topics.current(self.offer)['items']), 1)
        self.assertFalse(
            any(row['kind'] == 'offer_topic' for row in service.questions(self.review))
        )

    def test_both_conversation_surfaces_show_sources_in_three_languages(self):
        from eures_beta.introductions.dialogue_journey import enter

        enter(self.user, self.review.pk, 'start_now')
        self.prepare()
        row = self.row()
        for name in ('candidate_offer_confirmation', 'candidate_offer_dialogue'):
            for language in ('fr', 'en', 'de'):
                page = self.client.get(
                    reverse(name, args=[self.review.pk]),
                    {'lang': language, 'question': row['key']},
                )
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, ITEM['quote'])
                if name == 'candidate_offer_dialogue':
                    self.assertNotContains(page, 'remember_profile')
                else:
                    self.assertContains(page, 'remember_profile')
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(
            csrf.post(
                reverse('candidate_offer_confirmation', args=[self.review.pk]), {}
            ).status_code,
            403,
        )
        self.client.force_login(self.adviser)
        with patch.object(topics, 'prepare') as prepare:
            self.assertEqual(
                self.client.get(
                    reverse('candidate_offer_dialogue', args=[self.review.pk])
                ).status_code,
                404,
            )
        prepare.assert_not_called()
