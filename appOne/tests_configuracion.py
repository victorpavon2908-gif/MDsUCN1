from django.test import TestCase
from django.urls import reverse

from appOne.models import Usuario


class DiagnosticoConfiguracionTests(TestCase):
    def crear_usuario(self, correo, superusuario=False):
        return Usuario.objects.create_user(
            correo_institucional=correo,
            password='Clave-Segura-2026!test',
            username=correo.split('@')[0],
            nombre_completo='Usuario de Prueba',
            codigo=f'COD-{correo.split("@")[0]}',
            rol='Admin' if superusuario else 'Docente',
            is_staff=superusuario,
            is_superuser=superusuario,
        )

    def test_diagnostico_requiere_superusuario(self):
        usuario = self.crear_usuario('docente@ucn.edu.ni')
        self.client.force_login(usuario)

        response = self.client.get(reverse('config_diagnostico'))

        self.assertEqual(response.status_code, 403)

    def test_superusuario_puede_consultar_diagnostico(self):
        usuario = self.crear_usuario('root@ucn.edu.ni', superusuario=True)
        self.client.force_login(usuario)

        response = self.client.get(reverse('config_diagnostico'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appOne/configuracion/diagnostico.html')
        self.assertIn('checks', response.context)
        self.assertGreaterEqual(response.context['total_checks'], 1)


class AmbientacionGlobalTests(TestCase):
    def crear_usuario(self, correo, superusuario=False):
        return Usuario.objects.create_user(
            correo_institucional=correo,
            password='Clave-Segura-2026!test',
            username=correo.split('@')[0],
            nombre_completo='Usuario de Prueba',
            codigo=f'COD-{correo.split("@")[0]}',
            rol='Admin' if superusuario else 'Docente',
            is_staff=superusuario,
            is_superuser=superusuario,
        )

    def test_usuario_normal_puede_consultar_pero_no_modificar_ambientacion(self):
        usuario = self.crear_usuario('docente-ambientacion@ucn.edu.ni')
        self.client.force_login(usuario)

        lectura = self.client.get(reverse('api_ambientacion_global'))
        escritura = self.client.post(
            reverse('api_ambientacion_global'),
            data='{"mode":"off","season":"christmas","ranges":{}}',
            content_type='application/json',
        )

        self.assertEqual(lectura.status_code, 200)
        self.assertFalse(lectura.json()['can_manage'])
        self.assertEqual(escritura.status_code, 403)

    def test_superusuario_guarda_ambientacion_compartida(self):
        usuario = self.crear_usuario('root-ambientacion@ucn.edu.ni', superusuario=True)
        self.client.force_login(usuario)

        response = self.client.post(
            reverse('api_ambientacion_global'),
            data='{"mode":"manual","season":"halloween","ranges":{"halloween":{"start":"2026-10-15","end":"2026-10-31"}}}',
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        self.assertEqual(response.json()['mode'], 'manual')
        self.assertEqual(response.json()['season'], 'halloween')
        self.assertEqual(
            response.json()['ranges']['halloween']['start'],
            '2026-10-15',
        )

    def test_rechaza_rango_de_fechas_invertido(self):
        usuario = self.crear_usuario('root-fechas@ucn.edu.ni', superusuario=True)
        self.client.force_login(usuario)

        response = self.client.post(
            reverse('api_ambientacion_global'),
            data='{"mode":"auto","season":"christmas","ranges":{"christmas":{"start":"2026-12-26","end":"2026-12-01"}}}',
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
