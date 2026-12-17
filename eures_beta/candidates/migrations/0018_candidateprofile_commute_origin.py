from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('candidates', '0017_candidatedevicesubscription')]

    operations = [
        migrations.AddField(
            model_name='candidateprofile',
            name='commute_origin_city',
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name='candidateprofile',
            name='commute_origin_postcode',
            field=models.CharField(blank=True, max_length=16),
        ),
    ]
