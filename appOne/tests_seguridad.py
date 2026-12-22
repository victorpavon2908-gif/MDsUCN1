from datetime import time, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from appOne.forms import RegistroForm
from appOne.models import Dispositivo, Prestamo, Usuario


class SeguridadTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = Usuario.objects.create_user(
            correo_institucional='admin.seguridad@example.edu',
            username='admin_seguridad',
            nombre_completo='Admin Seguridad',
            codigo='SECUADMIN1',
            rol='Admin',
            password='ClaveAdminFuerte123!',
        )
        self.usuario = Usuario.objects.create_user(
            correo_institucional='usuario.seguridad@example.edu',
            username='usuario_seguridad',
            nombre_completo='Usuario Seguridad',
            codigo='SECUUSER1',
            password='ClaveUsuarioFuerte123!',
        )
        self.dispositivo = Dispositivo.objects.create(
            nombre_dispositivo='Equipo de seguridad',
            marca='UCN',
            codigo_inventario='SECU-EQ-01',
        )
        self.prestamo = Prestamo.objects.create(
            usuario=self.usuario,
            dispositivo=self.dispositivo,
            motivo='Prueba de seguridad',
            fecha_uso=timezone.localdate() + timedelta(days=5),
            hora_inicio=time(9),
            hora_entrega=time(10),
        )

    def test_registro_publico_no_admite_rol_administrador(self):
        form = RegistroForm(data={
            'nombre_completo': 'Cuenta Publica',
            'correo_institucional': 'publica@example.edu',
            'codigo': 'SECU-PUBLICA',
            'rol': 'Admin',
            'password': 'ClaveUnicaSegura987!',
            'confirmar_password': 'ClaveUnicaSegura987!',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('rol', form.errors)

    def test_registro_rechaza_contrasena_debil(self):
        form = RegistroForm(data={
            'nombre_completo': 'Cuenta Publica',
            'correo_institucional': 'debil@example.edu',
            'codigo': 'SECU-DEBIL',
            'rol': 'Docente',
            'password': 'password',
            'confirmar_password': 'password',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('password', form.errors)

    def test_password_con_espacios_se_autentica_sin_alterarse(self):
        self.usuario.set_password(' clave con espacios 987! ')
        self.usuario.save()

        respuesta = self.client.post(reverse('login'), {
            'username': self.usuario.correo_institucional,
            'password': ' clave con espacios 987! ',
        })

        self.assertRedirects(respuesta, reverse('dashboardinicio'))

    def test_login_regresa_a_la_ruta_interna_solicitada(self):
        next_url = reverse('configuracion')
        pagina_login = self.client.get(reverse('login'), {'next': next_url})
        self.assertContains(pagina_login, f'name="next" value="{next_url}"')

        respuesta = self.client.post(reverse('login'), {
            'username': self.usuario.correo_institucional,
            'password': 'ClaveUsuarioFuerte123!',
            'next': next_url,
        })

        self.assertRedirects(respuesta, next_url)

    def test_login_rechaza_redireccion_externa(self):
        respuesta = self.client.post(reverse('login'), {
            'username': self.usuario.correo_institucional,
            'password': 'ClaveUsuarioFuerte123!',
            'next': 'https://example.org',
        })

        self.assertRedirects(respuesta, reverse('dashboardinicio'))

    def test_operaciones_administrativas_rechazan_get(self):
        self.client.force_login(self.admin)
        rutas = [
            ('aprobar_usuario', [self.usuario.pk]),
            ('rechazar_usuario', [self.usuario.pk]),
            ('eliminar_usuario', [self.usuario.pk]),
            ('aprobar_prestamo', [self.prestamo.pk]),
            ('rechazar_prestamo', [self.prestamo.pk]),
            ('devolver_prestamo', [self.prestamo.pk]),
            ('eliminar_dispositivo', [self.dispositivo.pk]),
            ('reemplazar_prestamo', [self.prestamo.pk]),
            ('eliminar_historial_prestamos', []),
            ('restaurar_historial_todos', []),
        ]

        for nombre, argumentos in rutas:
            with self.subTest(ruta=nombre):
                respuesta = self.client.get(reverse(nombre, args=argumentos))
                self.assertEqual(respuesta.status_code, 405)

        self.assertTrue(Usuario.objects.filter(pk=self.usuario.pk).exists())
        self.assertTrue(Dispositivo.objects.filter(pk=self.dispositivo.pk).exists())
        self.prestamo.refresh_from_db()
        self.assertEqual(self.prestamo.estado, Prestamo.ESTADO_PENDIENTE)

    def test_eliminar_registros_con_historial_preserva_los_datos(self):
        self.client.force_login(self.admin)

        respuesta_usuario = self.client.post(
            reverse('eliminar_usuario', args=[self.usuario.pk])
        )
        respuesta_dispositivo = self.client.post(
            reverse('eliminar_dispositivo', args=[self.dispositivo.pk])
        )

        self.assertEqual(respuesta_usuario.status_code, 302)
        self.assertEqual(respuesta_dispositivo.status_code, 302)
        self.assertTrue(Usuario.objects.filter(pk=self.usuario.pk).exists())
        self.assertTrue(
            Dispositivo.objects.filter(pk=self.dispositivo.pk).exists()
        )
        self.assertTrue(Prestamo.objects.filter(pk=self.prestamo.pk).exists())

    def test_modal_no_revela_el_nombre_de_otros_solicitantes(self):
        otro_usuario = Usuario.objects.create_user(
            correo_institucional='otro.seguridad@example.edu',
            username='otro_seguridad',
            nombre_completo='Nombre Privado',
            codigo='SECUOTRO1',
            password='ClaveOtroFuerte123!',
        )
        Prestamo.objects.create(
            usuario=otro_usuario,
            dispositivo=self.dispositivo,
            motivo='Otro préstamo',
            fecha_uso=self.prestamo.fecha_uso,
            hora_inicio=time(11),
            hora_entrega=time(12),
        )
        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse('modal_prestamo', args=[self.dispositivo.pk]),
            {'fecha_uso': self.prestamo.fecha_uso.isoformat()},
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Nombre Privado')
        self.assertContains(respuesta, 'Horario reservado')

    def test_actualizar_perfil_rechaza_correo_invalido(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.post(
            reverse('config_perfil'),
            {'first_name': 'Usuario', 'last_name': 'Seguridad', 'email': 'invalido'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(respuesta.status_code, 400)
        self.usuario.refresh_from_db()
        self.assertEqual(
            self.usuario.correo_institucional,
            'usuario.seguridad@example.edu',
        )

    def test_mutacion_administrativa_requiere_token_csrf(self):
        from django.test import Client

        estado_anterior = self.usuario.is_active
        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(self.admin)

        respuesta = cliente_csrf.post(
            reverse('aprobar_usuario', args=[self.usuario.pk])
        )

        self.assertEqual(respuesta.status_code, 403)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.is_active, estado_anterior)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_recuperacion_usa_el_correo_institucional(self):
        respuesta = self.client.post(reverse('reset_password'), {
            'email': self.usuario.correo_institucional,
        })

        self.assertRedirects(respuesta, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.usuario.correo_institucional])
        self.assertIn('reset/', mail.outbox[0].body)
        self.assertEqual(
            self.client.get(reverse('password_reset_complete')).status_code,
            200,
        )

    def test_login_rechaza_intentos_excesivos(self):
        with patch(
            'django_ratelimit.core.time',
            SimpleNamespace(time=lambda: 1_700_000_000),
        ):
            for _ in range(5):
                respuesta = self.client.post(reverse('login'), {
                    'username': self.usuario.correo_institucional,
                    'password': 'incorrecta',
                })
                self.assertEqual(respuesta.status_code, 200)

            respuesta = self.client.post(reverse('login'), {
                'username': self.usuario.correo_institucional,
                'password': 'incorrecta',
            })
            self.assertEqual(respuesta.status_code, 403)
