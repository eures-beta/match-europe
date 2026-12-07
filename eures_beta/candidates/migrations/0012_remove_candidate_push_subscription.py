from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('candidates', '0011_immutable_candidate_account')]

    operations = [migrations.DeleteModel(name='CandidatePushSubscription')]
