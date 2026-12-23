# Generated for shared seasonal appearance settings.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('appOne', '0011_configuracionsistema_prestamo_fecha_aprobacion_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='configuracionsistema',
            name='ambientacion_modo',
            field=models.CharField(choices=[('auto', 'Automática'), ('manual', 'Manual'), ('off', 'Desactivada')], default='auto', max_length=10),
        ),
        migrations.AddField(
            model_name='configuracionsistema',
            name='ambientacion_temporada',
            field=models.CharField(choices=[('christmas', 'Navidad'), ('newyear', 'Año Nuevo'), ('valentines', 'San Valentín'), ('easter', 'Semana Santa'), ('mothers', 'Día de las Madres'), ('patriotic', 'Fiestas Patrias'), ('halloween', 'Halloween')], default='christmas', max_length=20),
        ),
        migrations.AddField(
            model_name='configuracionsistema',
            name='ambientacion_fechas',
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
