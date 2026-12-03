from io import StringIO

from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings


@override_settings(
    DEMO_ACCOUNTS_ENABLED=True, DJANGO_ENVIRONMENT='local', EMAIL_DELIVERY_ENABLED=False
)
class ConversationTopicMigrationTests(TransactionTestCase):
    def migrate(self, name):
        executor = MigrationExecutor(connection)
        target = [('employers', name)]
        executor.migrate(target)
        return executor.loader.project_state(target).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_nonempty_offers_keep_their_data_and_no_topics_are_invented(self):
        call_command('seed_matching_trial', stdout=StringIO())
        old = self.migrate('0013_joboffer_confirmed_by_adviser')
        expected = list(
            old.get_model('employers', 'JobOffer').objects.order_by('pk').values()
        )
        self.assertTrue(expected)
        for name in (
            '0014_joboffer_conversation_topics',
            '0013_joboffer_confirmed_by_adviser',
            '0014_joboffer_conversation_topics',
        ):
            apps = self.migrate(name)
            current = list(
                apps.get_model('employers', 'JobOffer').objects.order_by('pk').values()
            )
            self.assertEqual(
                [{key: row[key] for key in expected[0]} for row in current], expected
            )
            if name.startswith('0014'):
                self.assertTrue(
                    all(row['conversation_topics'] == {} for row in current)
                )
