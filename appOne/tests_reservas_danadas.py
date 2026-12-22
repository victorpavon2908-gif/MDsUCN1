from datetime import date, time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from appOne.models import (
    Actividad,
    Dispositivo,
    EquipoRetiradoActividad,
    MantenimientoEquipo,
    Notificacion,
    Prestamo,
    Usuario,
)


class ReservasEquiposDañadosTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            correo_institucional='admin.danado@example.edu',
            username='admin_danado',
            nombre_completo='Administrador',
            codigo='DAMADMIN',
            rol='Admin',
            password='Prueba1234!',
        )
        self.usuario = Usuario.objects.create_user(
            correo_institucional='usuario.danado@example.edu',
            username='usuario_danado',
            nombre_completo='Usuario Reserva',
            codigo='DAMUSER',
            rol='Docente',
            password='Prueba1234!',
        )
        self.dispositivo = Dispositivo.objects.create(
            nombre_dispositivo='Proyector',
            marca='Marca X',
            codigo_inventario='DAM-001',
        )
        self.reemplazo = Dispositivo.objects.create(
            nombre_dispositivo='Proyector',
            marca='Marca Y',
            codigo_inventario='DAM-002',
        )

    def test_dano_conserva_reserva_y_solicita_reasignacion(self):
        reserva = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Clase',
            fecha_uso=timezone.localdate() + timedelta(days=2),
            hora_inicio=time(9),
            hora_entrega=time(11),
            estado=Prestamo.ESTADO_APROBADO,
        )

        self.dispositivo.estado = Dispositivo.ESTADO_DANADO
        self.dispositivo.save()

        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Prestamo.ESTADO_APROBADO)
        self.assertIn('Dañado', reserva.motivo_reasignacion)
        self.assertTrue(Notificacion.objects.filter(usuario=self.usuario).exists())

    def test_solicitud_pendiente_pasa_a_reemplazo_sin_perder_estado(self):
        reserva = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Clase',
            fecha_uso=timezone.localdate() + timedelta(days=3),
            hora_inicio=time(10),
            hora_entrega=time(12),
            estado=Prestamo.ESTADO_PENDIENTE,
        )

        self.dispositivo.estado = Dispositivo.ESTADO_MANTENIMIENTO
        self.dispositivo.save()
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Prestamo.ESTADO_PENDIENTE)
        self.assertTrue(reserva.motivo_reasignacion)

        self.client.force_login(self.admin)
        respuesta = self.client.post(
            reverse('reemplazar_prestamo', args=[reserva.pk]),
            {
                'reemplazo_id': self.reemplazo.pk,
                'confirmar_compatibilidad': 'on',
            },
        )
        self.assertEqual(respuesta.status_code, 302)
        reserva.refresh_from_db()
        self.assertEqual(reserva.dispositivo, self.reemplazo)
        self.assertEqual(reserva.estado, Prestamo.ESTADO_PENDIENTE)
        self.assertEqual(reserva.motivo_reasignacion, '')

    def test_aprobar_bloquea_equipo_no_disponible(self):
        reserva = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Clase',
            fecha_uso=timezone.localdate() + timedelta(days=1),
            hora_inicio=time(8),
            hora_entrega=time(10),
            estado=Prestamo.ESTADO_PENDIENTE,
        )
        self.dispositivo.estado = Dispositivo.ESTADO_DANADO
        Dispositivo.objects.filter(pk=self.dispositivo.pk).update(estado=Dispositivo.ESTADO_DANADO)
        self.dispositivo.refresh_from_db()

        self.client.force_login(self.admin)
        respuesta = self.client.post(reverse('aprobar_prestamo', args=[reserva.pk]))
        self.assertEqual(respuesta.status_code, 302)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Prestamo.ESTADO_PENDIENTE)
        self.assertTrue(reserva.motivo_reasignacion)

    def test_dano_retirar_equipo_de_actividad_futura(self):
        inicio = timezone.now() + timedelta(days=4)
        actividad = Actividad.objects.create(
            titulo='Taller',
            tipo='interna',
            lugar='Laboratorio',
            responsable='Coordinación',
            inicio=inicio,
            fin=inicio + timedelta(hours=2),
            estado='planificada',
            creado_por=self.admin,
        )
        actividad.equipos.add(self.dispositivo)

        self.dispositivo.estado = Dispositivo.ESTADO_MANTENIMIENTO
        self.dispositivo.save()

        self.assertFalse(actividad.equipos.filter(pk=self.dispositivo.pk).exists())
        self.assertTrue(
            EquipoRetiradoActividad.objects.filter(
                actividad=actividad,
                equipo_retirado=self.dispositivo,
            ).exists()
        )

    def test_editar_dispositivo_a_danado_rechaza_reserva_desde_la_vista(self):
        reserva = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Clase',
            fecha_uso=timezone.localdate() + timedelta(days=2),
            hora_inicio=time(9),
            hora_entrega=time(11),
            estado=Prestamo.ESTADO_APROBADO,
        )

        self.client.force_login(self.admin)
        respuesta = self.client.post(
            reverse('editar_dispositivo', args=[self.dispositivo.pk]),
            {
                'nombre_dispositivo': self.dispositivo.nombre_dispositivo,
                'marca': self.dispositivo.marca,
                'codigo_inventario': self.dispositivo.codigo_inventario,
                'estado': Dispositivo.ESTADO_DANADO,
                'descripcion': '',
                'accesorios': '',
                'observacion': 'Equipo fuera de servicio',
            },
        )
        self.assertEqual(respuesta.status_code, 302)
        self.dispositivo.refresh_from_db()
        reserva.refresh_from_db()
        self.assertEqual(self.dispositivo.estado, Dispositivo.ESTADO_DANADO)
        self.assertEqual(reserva.estado, Prestamo.ESTADO_APROBADO)
        self.assertTrue(reserva.motivo_reasignacion)
        self.assertTrue(Notificacion.objects.filter(usuario=self.usuario).exists())
        self.assertTrue(
            MantenimientoEquipo.objects.filter(
                dispositivo=self.dispositivo,
                estado=MantenimientoEquipo.ESTADO_PENDIENTE,
            ).exists()
        )

    def test_devolucion_marca_mantenimiento_preventivo(self):
        reserva = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Uso de equipo',
            fecha_uso=timezone.localdate(),
            hora_inicio=time(8),
            hora_entrega=time(10),
            estado=Prestamo.ESTADO_RETIRADO,
        )
        self.dispositivo.estado = Dispositivo.ESTADO_PRESTADO
        self.dispositivo.save(update_fields=['estado'])

        self.client.force_login(self.admin)
        respuesta = self.client.post(
            reverse('devolver_prestamo', args=[reserva.pk]),
            {
                'estado_dispositivo': Dispositivo.ESTADO_MANTENIMIENTO,
                'observaciones_devolucion': 'Mantenimiento preventivo programado.',
            },
        )
        self.assertEqual(respuesta.status_code, 302)
        reserva.refresh_from_db()
        self.dispositivo.refresh_from_db()
        self.assertEqual(reserva.estado, Prestamo.ESTADO_DEVUELTO)
        self.assertEqual(self.dispositivo.estado, Dispositivo.ESTADO_MANTENIMIENTO)
        self.assertTrue(
            MantenimientoEquipo.objects.filter(
                dispositivo=self.dispositivo,
                estado=MantenimientoEquipo.ESTADO_PENDIENTE,
            ).exists()
        )

    def test_devolucion_danada_abre_orden_de_mantenimiento(self):
        reserva = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Uso de equipo',
            fecha_uso=timezone.localdate(),
            hora_inicio=time(8),
            hora_entrega=time(10),
            estado=Prestamo.ESTADO_RETIRADO,
        )
        self.dispositivo.estado = Dispositivo.ESTADO_PRESTADO
        self.dispositivo.save(update_fields=['estado'])

        self.client.force_login(self.admin)
        respuesta = self.client.post(
            reverse('devolver_prestamo', args=[reserva.pk]),
            {
                'estado_dispositivo': Dispositivo.ESTADO_DANADO,
                'observaciones_devolucion': 'No enciende.',
            },
        )
        self.assertEqual(respuesta.status_code, 302)
        reserva.refresh_from_db()
        mantenimiento = MantenimientoEquipo.objects.get(dispositivo=self.dispositivo)
        self.assertEqual(reserva.estado, Prestamo.ESTADO_DEVUELTO)
        self.assertIn('No enciende', mantenimiento.descripcion)
