from io import StringIO

from django.core.management import call_command
from django.db import connection, IntegrityError, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True, DJANGO_ENVIRONMENT='local', EMAIL_DELIVERY_ENABLED=False
)
class JobDetailsMigrationTests(TransactionTestCase):
    def migrate(self, candidate, employer):
        targets = [('candidates', candidate), ('employers', employer)]
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_existing_profiles_and_offers_survive_without_invented_confirmations(self):
        call_command('seed_matching_trial', stdout=StringIO())
        old = self.migrate(
            '0012_availability_anchor_salary_hours', '0012_explicit_user_relations'
        )
        expected = {
            (app, model): list(
                old.get_model(app, model).objects.order_by('pk').values()
            )
            for app, model in [
                ('candidates', 'CandidateProfile'),
                ('employers', 'JobOffer'),
            ]
        }
        self.assertTrue(all(expected.values()))
        for candidate, employer, latest in [
            (
                '0013_candidateprofile_matching_answers_and_more',
                '0013_joboffer_confirmed_by_adviser',
                True,
            ),
            (
                '0012_availability_anchor_salary_hours',
                '0012_explicit_user_relations',
                False,
            ),
            (
                '0013_candidateprofile_matching_answers_and_more',
                '0013_joboffer_confirmed_by_adviser',
                True,
            ),
        ]:
            apps = self.migrate(candidate, employer)
            for (app, model), before in expected.items():
                after = list(apps.get_model(app, model).objects.order_by('pk').values())
                self.assertEqual(
                    [{key: row[key] for key in before[0]} for row in after], before
                )
                if latest:
                    for row in after:
                        if app == 'candidates':
                            self.assertEqual(row['technical_details'], {})
                            self.assertEqual(row['matching_answers'], {})
                        else:
                            self.assertIsNone(row['confirmed_by_adviser_id'])
                    if app == 'employers':
                        Model = apps.get_model(app, model)
                        with self.assertRaises(IntegrityError), transaction.atomic():
                            Model.objects.filter(pk=after[0]['id']).update(
                                confirmed_by_adviser_id=after[0]['employer_id']
                            )
