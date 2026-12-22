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
