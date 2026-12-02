from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('candidates', '0011_immutable_candidate_account')]
    operations = [
        migrations.AddField(
            model_name='candidateprofile',
            name='availability_declared_on',
            field=models.DateField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name='candidateprofile',
            name='salary_weekly_hours',
            field=models.DecimalField(
                max_digits=5, decimal_places=2, null=True, blank=True
            ),
        ),
    ]
