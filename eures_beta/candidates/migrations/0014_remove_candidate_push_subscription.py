from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('candidates', '0013_candidateprofile_matching_answers_and_more')]

    operations = [migrations.DeleteModel(name='CandidatePushSubscription')]
