from io import StringIO

from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings

from eures_beta.introductions import offer_review_services as reviews
from eures_beta.matching.models import CandidateOfferMatch
from eures_beta.users.test_accounts import prepared_user


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True, DJANGO_ENVIRONMENT='local', EMAIL_DELIVERY_ENABLED=False
)
class DialogueJourneyMigrationTests(TransactionTestCase):
    def migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate([('matching', target)])
        return executor.loader.project_state([('matching', target)]).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_existing_replies_survive_upgrade_and_rollback_without_implicit_start(self):
        call_command('seed_test_accounts', minimal=True, stdout=StringIO())
        call_command('seed_matching_trial', stdout=StringIO())
        adviser = prepared_user('adviser')
        match = CandidateOfferMatch.objects.get(
            candidate__user__email='compatible@matching-trial.invalid'
        )
        review = reviews.request_offer_review(adviser, match.pk)
        row = next(r for r in reviews.questions(review) if r['kind'] == 'schedule')
        answer = reviews.answer(
            match.candidate.user,
            review.pk,
            row['key'],
            row['fingerprint'],
            'conditional',
            'Saturday afternoon only',
            dialogue={'scope': 'offer'},
        )
        self.migrate('0034_merge_employer_review_and_followup')
        apps = self.migrate('0035_candidateofferreview_dialogue_progress')
        historical = apps.get_model('matching', 'CandidateOfferReview').objects.get(
            pk=review.pk
        )
        self.assertEqual(historical.dialogue_progress, {})
        self.assertEqual(
            apps.get_model('matching', 'CandidateOfferReviewAnswer')
            .objects.get(pk=answer.pk)
            .detail,
            'Saturday afternoon only',
        )
        self.migrate('0034_merge_employer_review_and_followup')
        apps = self.migrate('0035_candidateofferreview_dialogue_progress')
        self.assertEqual(
            apps.get_model('matching', 'CandidateOfferReviewAnswer')
            .objects.get(pk=answer.pk)
            .value,
            'conditional',
        )
