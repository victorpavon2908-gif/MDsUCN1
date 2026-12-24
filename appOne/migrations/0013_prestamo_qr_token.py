# QR único para identificar el pase de retiro de cada préstamo.
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('appOne', '0012_ambientacion_global'),
    ]

    operations = [
        migrations.AddField(
            model_name='prestamo',
            name='qr_token',
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True, db_index=True),
        ),
    ]
