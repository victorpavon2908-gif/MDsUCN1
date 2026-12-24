from datetime import time, timedelta
from urllib.parse import urlsplit

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from appOne.models import (
    Actividad,
    BitacoraAuditoria,
    ConfiguracionSistema,
    Dispositivo,
    EquipoRetiradoActividad,
    MantenimientoEquipo,
    PermisosAdministrador,
    Prestamo,
    Usuario,
)


class CicloPrestamoTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            correo_institucional='admin.workflow@example.edu',
            username='admin_workflow',
            nombre_completo='Admin Workflow',
            codigo='WFADMIN',
            rol='Admin',
            password='Complejo2026!Abc',
        )
        self.usuario = Usuario.objects.create_user(
            correo_institucional='usuario.workflow@example.edu',
            username='usuario_workflow',
            nombre_completo='Usuario Workflow',
            codigo='WFUSER',
            rol='Docente',
            password='Complejo2026!Abc',
        )
        self.dispositivo = Dispositivo.objects.create(
            nombre_dispositivo='Cámara',
            marca='Marca',
            codigo_inventario='WF-001',
        )
        self.prestamo = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Clase',
            fecha_uso=timezone.localdate() + timedelta(days=3),
            hora_inicio=time(9),
            hora_entrega=time(11),
        )
        self.client.force_login(self.admin)

    def test_bitacora_de_auditoria_renderiza_para_administradores_autorizados(self):
        respuesta = self.client.get(reverse('bitacora_auditoria'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'appOne/bitacora_auditoria.html')

    def test_aprobacion_retiro_y_devolucion_son_etapas_separadas(self):
        aprobado = self.client.post(
            reverse('aprobar_prestamo', args=[self.prestamo.pk])
        )
        self.assertEqual(aprobado.status_code, 302)
        self.prestamo.refresh_from_db()
        self.assertEqual(self.prestamo.estado, Prestamo.ESTADO_APROBADO)
        self.assertIsNotNone(self.prestamo.fecha_aprobacion)

        retiro = self.client.post(
            reverse('retirar_prestamo', args=[self.prestamo.pk])
        )
        self.assertEqual(retiro.status_code, 302)
        self.prestamo.refresh_from_db()
        self.dispositivo.refresh_from_db()
        self.assertEqual(self.prestamo.estado, Prestamo.ESTADO_RETIRADO)
        self.assertIsNotNone(self.prestamo.fecha_retiro)
        self.assertEqual(self.dispositivo.estado, Dispositivo.ESTADO_PRESTADO)

        devolucion = self.client.post(
            reverse('devolver_prestamo', args=[self.prestamo.pk]),
            {
                'estado_dispositivo': Dispositivo.ESTADO_DISPONIBLE,
                'observaciones_devolucion': 'Completo y operativo.',
            },
        )
        self.assertEqual(devolucion.status_code, 302)
        self.prestamo.refresh_from_db()
        self.dispositivo.refresh_from_db()
        self.assertEqual(self.prestamo.estado, Prestamo.ESTADO_DEVUELTO)
        self.assertIsNotNone(self.prestamo.fecha_devolucion_real)
        self.assertEqual(self.dispositivo.estado, Dispositivo.ESTADO_DISPONIBLE)

    def test_no_se_puede_devolver_sin_registrar_retiro(self):
        self.prestamo.estado = Prestamo.ESTADO_APROBADO
        self.prestamo.save(update_fields=['estado'])
        response = self.client.post(
            reverse('devolver_prestamo', args=[self.prestamo.pk]),
            {'estado_dispositivo': Dispositivo.ESTADO_DISPONIBLE},
        )
        self.assertEqual(response.status_code, 302)
        self.prestamo.refresh_from_db()
        self.assertEqual(self.prestamo.estado, Prestamo.ESTADO_APROBADO)

    def test_filtros_de_prestamos_muestran_conteos_y_cambian_el_estado(self):
        prestamo_aprobado = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Reserva aprobada',
            fecha_uso=timezone.localdate() + timedelta(days=5),
            hora_inicio=time(12),
            hora_entrega=time(14),
            estado=Prestamo.ESTADO_APROBADO,
        )
        self.client.force_login(self.admin)

        pendientes = self.client.get(
            reverse('solicitudes_prestamos'),
            {'estado': 'pendiente'},
        )
        self.assertEqual(pendientes.status_code, 200)
        self.assertEqual(pendientes.context['estado_actual'], 'pendiente')
        self.assertEqual(pendientes.context['conteos_estado']['pendiente'], 1)
        self.assertEqual(
            list(pendientes.context['prestamos'].values_list('pk', flat=True)),
            [self.prestamo.pk],
        )
        self.assertContains(pendientes, 'href="/prestamos/?estado=aprobado"')

        aprobados = self.client.get(
            reverse('solicitudes_prestamos'),
            {'estado': 'aprobado'},
        )
        self.assertEqual(aprobados.status_code, 200)
        self.assertEqual(aprobados.context['estado_actual'], 'aprobado')
        self.assertEqual(aprobados.context['conteos_estado']['aprobado'], 1)
        self.assertEqual(
            list(aprobados.context['prestamos'].values_list('pk', flat=True)),
            [prestamo_aprobado.pk],
        )
        self.assertContains(aprobados, 'aria-current="page"')


class AdministracionSeguraTests(TestCase):
    def setUp(self):
        self.superusuario = Usuario.objects.create_superuser(
            correo_institucional='root.workflow@example.edu',
            username='root_workflow',
            nombre_completo='Superusuario',
            codigo='ROOTWF',
            password='Complejo2026!Abc',
        )
        self.admin = Usuario.objects.create_user(
            correo_institucional='limited.admin@example.edu',
            username='limited_admin',
            nombre_completo='Admin limitado',
            codigo='LIMITED',
            rol='Admin',
            password='Complejo2026!Abc',
        )
        self.usuario = Usuario.objects.create_user(
            correo_institucional='staff.workflow@example.edu',
            username='staff_workflow',
            nombre_completo='Usuario interno',
            codigo='STAFFWF',
            rol='Docente',
            password='Complejo2026!Abc',
        )

    def test_acceso_sin_sesion_redirige_al_login_real(self):
        respuesta = self.client.get(reverse('configuracion'))

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(urlsplit(respuesta.url).path, reverse('login'))
        self.assertEqual(self.client.get(respuesta.url).status_code, 200)

    def test_permisos_de_admin_se_aplican_en_las_vistas(self):
        PermisosAdministrador.objects.create(
            usuario=self.admin,
            gestionar_prestamos=True,
        )
        self.client.force_login(self.admin)

        self.assertEqual(
            self.client.get(reverse('solicitudes_prestamos')).status_code,
            200,
        )
        self.assertEqual(self.client.get(reverse('panel_usuarios')).status_code, 302)
        self.assertEqual(self.client.get(reverse('reportes')).status_code, 302)
        self.assertEqual(
            self.client.get(reverse('config_administradores')).status_code,
            403,
        )

    def test_solo_superusuario_crea_admin_y_asigna_permisos(self):
        self.client.force_login(self.superusuario)
        response = self.client.post(
            reverse('config_administradores'),
            {
                'accion': 'crear_admin',
                'nombre_completo': 'Admin nuevo',
                'correo_institucional': 'nuevo.admin@example.edu',
                'codigo': 'NEWADM',
                'rol': 'Admin',
                'password': 'Complejo2026!Abc',
                'confirmar_password': 'Complejo2026!Abc',
                'gestionar_prestamos': 'on',
            },
        )
        self.assertEqual(response.status_code, 302)
        nuevo_admin = Usuario.objects.get(correo_institucional='nuevo.admin@example.edu')
        self.assertTrue(nuevo_admin.is_active)
        self.assertFalse(nuevo_admin.is_superuser)
        permisos = PermisosAdministrador.objects.get(usuario=nuevo_admin)
        self.assertTrue(permisos.gestionar_prestamos)
        self.assertFalse(permisos.gestionar_usuarios)

    def test_superusuario_puede_bloquear_y_reactivar_otro_admin(self):
        self.client.force_login(self.superusuario)
        url = reverse('config_administradores')

        bloquear = self.client.post(
            url,
            {
                'accion': 'cambiar_estado',
                'administrador_id': self.admin.pk,
                'estado': 'desactivar',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(bloquear.status_code, 200)
        self.assertTrue(bloquear.json()['success'])
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)
        self.assertTrue(
            BitacoraAuditoria.objects.filter(
                tabla_afectada='Administradores',
                registro_id=self.admin.pk,
                detalles__contains='bloqueada',
            ).exists()
        )

        reactivar = self.client.post(
            url,
            {
                'accion': 'cambiar_estado',
                'administrador_id': self.admin.pk,
                'estado': 'activar',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(reactivar.status_code, 200)
        self.assertTrue(reactivar.json()['success'])
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_modulos_de_configuracion_renderizan_y_ajustes_globales_persisten(self):
        self.client.force_login(self.superusuario)
        for ruta in (
            'configuracion',
            'config_inicio',
            'config_database',
            'config_sistema',
            'config_administradores',
            'config_mantenimiento',
            'config_estadisticas',
        ):
            respuesta = self.client.get(
                reverse(ruta),
                **({'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'} if ruta == 'config_inicio' else {}),
            )
            self.assertEqual(respuesta.status_code, 200, ruta)

        respuesta = self.client.post(
            reverse('config_sistema'),
            {
                'mantenimiento_activo': 'on',
                'mensaje_mantenimiento': 'Ventana programada.',
                'registro_publico_activo': 'on',
                'solicitudes_prestamo_activas': 'on',
                'actividades_activas': 'on',
            },
        )
        self.assertEqual(respuesta.status_code, 302)
        configuracion = ConfiguracionSistema.objects.get(pk=1)
        self.assertTrue(configuracion.mantenimiento_activo)
        self.assertEqual(configuracion.mensaje_mantenimiento, 'Ventana programada.')

    def test_diagnostico_de_base_de_datos_usa_datos_reales_sin_acciones_falsas(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(reverse('config_database'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'SQLite')
        self.assertEqual(respuesta.context['total_usuarios_bd'], Usuario.objects.count())
        self.assertEqual(
            respuesta.context['total_dispositivos_bd'],
            Dispositivo.objects.count(),
        )
        self.assertNotContains(respuesta, '235 MB')
        self.assertNotContains(respuesta, 'Crear Respaldo')
        self.assertNotContains(respuesta, 'Importar SQL')

    def test_guardar_controles_globales_responde_con_resultado_ajax(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.post(
            reverse('config_sistema'),
            {
                'mantenimiento_activo': '',
                'mensaje_mantenimiento': 'Ventana de mantenimiento programada.',
                'registro_publico_activo': '',
                'solicitudes_prestamo_activas': 'on',
                'actividades_activas': 'on',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()['success'])
        configuracion = ConfiguracionSistema.objects.get(pk=1)
        self.assertFalse(configuracion.mantenimiento_activo)
        self.assertFalse(configuracion.registro_publico_activo)
        self.assertTrue(configuracion.solicitudes_prestamo_activas)

    def test_accion_desconocida_de_administradores_reporta_error_ajax(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.post(
            reverse('config_administradores'),
            {'accion': 'accion_invalida'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(respuesta.json()['success'])

    def test_perfil_permite_actualizar_nombre_y_correo_via_ajax(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.post(
            reverse('config_perfil'),
            {
                'nombre_completo': 'Superusuario Actualizado',
                'email': 'root.actualizado@example.edu',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()['success'])
        self.superusuario.refresh_from_db()
        self.assertEqual(self.superusuario.nombre_completo, 'Superusuario Actualizado')
        self.assertEqual(self.superusuario.first_name, 'Superusuario')
        self.assertEqual(self.superusuario.last_name, 'Actualizado')
        self.assertEqual(
            self.superusuario.correo_institucional,
            'root.actualizado@example.edu',
        )

    def test_modo_mantenimiento_reserva_acceso_solo_al_superusuario(self):
        ConfiguracionSistema.objects.create(mantenimiento_activo=True)
        self.client.force_login(self.usuario)
        respuesta_usuario = self.client.get(reverse('dashboardinicio'))
        self.assertEqual(respuesta_usuario.status_code, 503)

        self.client.force_login(self.superusuario)
        respuesta_superusuario = self.client.get(reverse('dashboardinicio'))
        self.assertEqual(respuesta_superusuario.status_code, 200)

    def test_usuario_con_permiso_crea_cuenta_normal_activada(self):
        PermisosAdministrador.objects.create(
            usuario=self.admin,
            gestionar_usuarios=True,
        )
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('crear_usuario'),
            {
                'nombre_completo': 'Cuenta creada',
                'correo_institucional': 'creada@example.edu',
                'codigo': 'CREADA1',
                'rol': 'Docente',
                'password': 'Complejo2026!Abc',
                'confirmar_password': 'Complejo2026!Abc',
            },
        )
        self.assertEqual(response.status_code, 302)
        usuario = Usuario.objects.get(correo_institucional='creada@example.edu')
        self.assertTrue(usuario.is_active)
        self.assertEqual(usuario.rol, 'Docente')


class ReasignacionYMantenimientoTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            correo_institucional='admin.assets@example.edu',
            username='admin_assets',
            nombre_completo='Admin de equipos',
            codigo='ASADMIN',
            rol='Admin',
            password='Complejo2026!Abc',
        )
        self.dispositivo = Dispositivo.objects.create(
            nombre_dispositivo='Proyector',
            marca='Marca A',
            codigo_inventario='AS-001',
        )
        self.reemplazo = Dispositivo.objects.create(
            nombre_dispositivo='Equipo compatible',
            marca='Marca B',
            codigo_inventario='AS-002',
        )
        self.client.force_login(self.admin)

    def test_reasignacion_de_actividad_valida_y_confirma_compatibilidad(self):
        inicio = timezone.now() + timedelta(days=5)
        actividad = Actividad.objects.create(
            titulo='Conferencia',
            tipo='interna',
            lugar='Auditorio',
            responsable='Coordinación',
            inicio=inicio,
            fin=inicio + timedelta(hours=2),
            creado_por=self.admin,
        )
        actividad.equipos.add(self.dispositivo)
        self.dispositivo.estado = Dispositivo.ESTADO_DANADO
        self.dispositivo.save()
        reasignacion = EquipoRetiradoActividad.objects.get(actividad=actividad)

        url = reverse('reemplazar_equipo_actividad', args=[reasignacion.pk])
        response = self.client.post(
            url,
            {'equipo_id': self.reemplazo.pk},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            EquipoRetiradoActividad.objects.filter(pk=reasignacion.pk).exists()
        )

        response = self.client.post(
            url,
            {
                'equipo_id': self.reemplazo.pk,
                'confirmar_compatibilidad': 'on',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(actividad.equipos.filter(pk=self.reemplazo.pk).exists())
        self.assertFalse(
            EquipoRetiradoActividad.objects.filter(pk=reasignacion.pk).exists()
        )

    def test_orden_mantenimiento_retiro_y_cierre_actualizan_equipo(self):
        response = self.client.post(
            reverse('config_mantenimiento'),
            {
                'accion': 'crear',
                'dispositivo': self.dispositivo.pk,
                'descripcion': 'Revisión de batería.',
                'asignado_a': '',
            },
        )
        self.assertEqual(response.status_code, 302)
        mantenimiento = MantenimientoEquipo.objects.get(dispositivo=self.dispositivo)
        self.dispositivo.refresh_from_db()
        self.assertEqual(self.dispositivo.estado, Dispositivo.ESTADO_MANTENIMIENTO)

        response = self.client.post(
            reverse('config_mantenimiento'),
            {
                'accion': 'actualizar',
                'mantenimiento_id': mantenimiento.pk,
                f'mantenimiento-{mantenimiento.pk}-estado': MantenimientoEquipo.ESTADO_COMPLETADO,
                f'mantenimiento-{mantenimiento.pk}-asignado_a': '',
            },
        )
        self.assertEqual(response.status_code, 302, response.content.decode())
        mantenimiento.refresh_from_db()
        self.dispositivo.refresh_from_db()
        self.assertEqual(mantenimiento.estado, MantenimientoEquipo.ESTADO_COMPLETADO)
        self.assertEqual(self.dispositivo.estado, Dispositivo.ESTADO_DISPONIBLE)

