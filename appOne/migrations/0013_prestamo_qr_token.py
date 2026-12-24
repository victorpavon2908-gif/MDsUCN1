# QR único para identificar el pase de retiro de cada préstamo.
import uuid
from django.db import migrations, models


def generar_tokens_existentes(apps, schema_editor):
    Prestamo = apps.get_model('appOne', 'Prestamo')
    db_alias = schema_editor.connection.alias
    for prestamo in Prestamo.objects.using(db_alias).filter(qr_token__isnull=True).iterator():
        Prestamo.objects.using(db_alias).filter(pk=prestamo.pk).update(qr_token=uuid.uuid4())


class Migration(migrations.Migration):
    dependencies = [
        ('appOne', '0012_ambientacion_global'),
    ]

    operations = [
        migrations.AddField(
            model_name='prestamo',
            name='qr_token',
            field=models.UUIDField(null=True, editable=False),
        ),
        migrations.RunPython(generar_tokens_existentes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='prestamo',
            name='qr_token',
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True, db_index=True),
        ),
    ]
