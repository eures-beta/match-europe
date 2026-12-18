from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def normalize_foreign_keys(apps, schema_editor):
    connection = schema_editor.connection
    quote = schema_editor.quote_name
    for model_name, field_name in (
        ('CandidateProfile', 'registration_qr_code'),
        ('PartnerQRCode', 'created_by'),
    ):
        model = apps.get_model('candidates', model_name)
        table = model._meta.db_table
        column = model._meta.get_field(field_name).column
        with connection.cursor() as cursor:
            objects = connection.introspection.get_constraints(cursor, table)
        for old, details in objects.items():
            if details['columns'] != [column] or old.startswith(table + '_'):
                continue
            if details['foreign_key']:
                new = f'{table}_{column}_fk'
                schema_editor.execute(
                    f'ALTER TABLE {quote(table)} RENAME CONSTRAINT {quote(old)} TO {quote(new)}'
                )
            elif details['index']:
                new = f'{table}_{column}_idx'
                schema_editor.execute(
                    f'ALTER INDEX {quote(old)} RENAME TO {quote(new)}'
                )


class Migration(migrations.Migration):
    dependencies = [
        ('candidates', '0016_partnerqrcode_language'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='partnerqrcode',
            name='created_by',
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=django.db.models.deletion.SET_NULL,
                null=True,
                blank=True,
                editable=False,
                related_name='created_partner_qr_codes',
                limit_choices_to={'kind': 'adviser'},
            ),
        ),
        migrations.AddField(
            model_name='candidateprofile',
            name='registration_qr_code',
            field=models.ForeignKey(
                'candidates.partnerqrcode',
                on_delete=django.db.models.deletion.SET_NULL,
                null=True,
                blank=True,
                editable=False,
                related_name='registered_candidates',
            ),
        ),
        migrations.RunPython(normalize_foreign_keys, migrations.RunPython.noop),
    ]
