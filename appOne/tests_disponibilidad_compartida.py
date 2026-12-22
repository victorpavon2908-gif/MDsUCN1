from datetime import datetime, time, timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from appOne.models import Actividad, Dispositivo, Prestamo, Usuario
from appOne.views.actividades import ActividadForm


class ReservasCompartidasTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            correo_institucional='equipo.test@example.edu', username='equipo_test',
            nombre_completo='Docente Ejemplo', codigo='EQTEST1', rol='Docente',
            password='Password1234!'
        )
        self.equipo = Dispositivo.objects.create(
            nombre_dispositivo='Laptop de prueba', marca='Dell', codigo_inventario='TEST-ACT-01'
        )
        self.fecha_uso = timezone.localdate() + timedelta(days=7)
        self.inicio = timezone.make_aware(
            datetime.combine(self.fecha_uso, time(9, 0))
        )
        self.fin = self.inicio + timedelta(hours=3)
        self.actividad = Actividad.objects.create(
            titulo='Entrega de carpetas', tipo='interna', lugar='Auditorio',
            responsable='Coordinación', inicio=self.inicio, fin=self.fin,
            creado_por=self.usuario,
        )
        self.actividad.equipos.add(self.equipo)

    def test_modal_marca_ocupados_los_tres_rangos(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(
            reverse('modal_prestamo', args=[self.equipo.pk]),
            {'fecha_uso': self.fecha_uso.isoformat()},
        )
        self.assertEqual(respuesta.status_code, 200)
        rangos = respuesta.context['horarios_tabla']
        self.assertTrue(all(rangos[h]['ocupado'] for h in [1, 2, 3]))
        self.assertEqual(rangos[1]['actividad'].titulo, 'Entrega de carpetas')
        self.assertFalse(rangos[0]['ocupado'])

    def test_prestamo_no_puede_solaparse_con_actividad(self):
        prestamo = Prestamo(
            usuario=self.usuario, dispositivo=self.equipo, motivo='Clase',
            fecha_uso=self.fecha_uso, hora_inicio=time(10),
            hora_entrega=time(11)
        )
        with self.assertRaises(ValidationError):
            prestamo.full_clean()

    def test_actividad_no_puede_utilizar_equipo_ocupado(self):
        otra = ActividadForm(data={
            'titulo': 'Otra actividad', 'tipo': 'externa', 'lugar': 'Sede',
            'responsable': 'Docente',
            'inicio': (self.inicio + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M'),
            'fin': self.fin.strftime('%Y-%m-%dT%H:%M'), 'estado': 'planificada',
            'equipos': [self.equipo.pk]
        })
        self.assertFalse(otra.is_valid())
        self.assertIn('equipos', otra.errors)

    def test_calendario_muestra_actividad_y_equipo(self):
        self.client.force_login(self.usuario)
        eventos = self.client.get(reverse('api_reservas_eventos')).json()
        self.assertEqual(len(eventos), 1)
        self.assertIn('Entrega de carpetas', eventos[0]['title'])
        self.assertEqual(
            eventos[0]['start'],
            timezone.localtime(self.inicio).isoformat(),
        )

    def test_calendario_filtra_por_rango_y_rechaza_fechas_invalidas(self):
        self.client.force_login(self.usuario)
        fuera_de_rango = self.client.get(
            reverse('api_reservas_eventos'),
            {
                'start': (self.fin + timedelta(hours=1)).isoformat(),
                'end': (self.fin + timedelta(days=1)).isoformat(),
            },
        )
        rango_invalido = self.client.get(
            reverse('api_reservas_eventos'),
            {'start': 'fecha-invalida', 'end': self.fin.isoformat()},
        )

        self.assertEqual(fuera_de_rango.status_code, 200)
        self.assertEqual(fuera_de_rango.json(), [])
        self.assertEqual(rango_invalido.status_code, 400)
