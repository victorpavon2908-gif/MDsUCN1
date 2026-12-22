from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('appOne', '0007_actividad'),
    ]

    operations = [
        migrations.AddField(
            model_name='prestamo',
            name='motivo_rechazo',
            field=models.TextField(
                blank=True,
                default='',
                help_text='Motivo registrado al rechazar automáticamente una reserva.',
            ),
        ),
    ]
