from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('matching', '0034_merge_employer_review_and_followup')]
    operations = [
        migrations.AddField(
            model_name='candidateofferreview',
            name='dialogue_progress',
            field=models.JSONField(default=dict, blank=True),
        )
    ]
