from django.db import migrations


def normalize_device_subscription(apps, schema_editor):
    model = apps.get_model('candidates', 'CandidateDeviceSubscription')
    table = model._meta.db_table
    connection = schema_editor.connection
    quote = schema_editor.quote_name
    with connection.cursor() as cursor:
        objects = connection.introspection.get_constraints(cursor, table)
    for old, details in objects.items():
        if old.startswith(table + '_') or details['columns'] != ['candidate_id']:
            continue
        if details['foreign_key']:
            new = f'{table}_candidate_id_fk'
            schema_editor.execute(
                f'ALTER TABLE {quote(table)} RENAME CONSTRAINT {quote(old)} TO {quote(new)}'
            )
        elif details['index']:
            new = f'{table}_candidate_id_idx'
            schema_editor.execute(f'ALTER INDEX {quote(old)} RENAME TO {quote(new)}')


class Migration(migrations.Migration):
    dependencies = [
        ('candidates', '0017_candidatedevicesubscription'),
        ('candidates', '0017_partner_qr_attribution'),
    ]
    operations = [
        migrations.RunPython(normalize_device_subscription, migrations.RunPython.noop),
    ]
