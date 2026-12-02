from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone

from eures_beta.candidates import registration
from eures_beta.candidates.models import CandidateProfile
from eures_beta.users.models import User
from .test_registration import answers


class AvailabilityPayMigrationTests(TransactionTestCase):
    def migrate(self, name):
        executor = MigrationExecutor(connection)
        executor.migrate([('candidates', name)])
        return executor.loader.project_state([('candidates', name)]).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_nonempty_forward_backward_preserves_legacy_answers_without_backfill(self):
        user = User.objects.create_user('migration@sample.example', kind='candidate')
        registration.create_verified_profile(user, answers(), 'fr', timezone.now())
        profile = CandidateProfile.objects.get(user=user)
        old = self.migrate('0011_immutable_candidate_account')
        Model = old.get_model('candidates', 'CandidateProfile')
        expected = Model.objects.values().get(pk=profile.pk)
        for name in (
            '0012_availability_anchor_salary_hours',
            '0011_immutable_candidate_account',
            '0012_availability_anchor_salary_hours',
        ):
            apps = self.migrate(name)
            Model = apps.get_model('candidates', 'CandidateProfile')
            actual = Model.objects.values().get(pk=profile.pk)
            self.assertEqual({key: actual[key] for key in expected}, expected)
            if name.startswith('0012'):
                self.assertIsNone(actual['availability_declared_on'])
                self.assertIsNone(actual['salary_weekly_hours'])
