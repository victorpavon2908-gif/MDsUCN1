import logging

from django.db import OperationalError
from django.shortcuts import render

from appOne.models import ConfiguracionSistema


logger = logging.getLogger(__name__)


class ModoMantenimientoMiddleware:
    rutas_publicas = (
        '/',
        '/salir/',
        '/reset_password/',
        '/reset_password_sent/',
        '/reset_password_complete/',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ruta_publica = (
            request.path in self.rutas_publicas
            or request.path.startswith('/reset/')
            or request.path.startswith('/static/')
            or request.path.startswith('/media/')
        )
        if ruta_publica or getattr(request.user, 'is_superuser', False):
            return self.get_response(request)

        try:
            configuracion = ConfiguracionSistema.objects.filter(pk=1).first()
        except OperationalError:
            logger.exception('No se pudo leer la configuración de mantenimiento del sistema.')
            return render(
                request,
                'appOne/mantenimiento.html',
                {
                    'mensaje_mantenimiento': (
                        'La configuración del sistema aún no está disponible. '
                        'El superusuario debe verificar y aplicar las migraciones pendientes.'
                    )
                },
                status=503,
            )
        if (
            configuracion
            and configuracion.mantenimiento_activo
        ):
            return render(
                request,
                'appOne/mantenimiento.html',
                {'mensaje_mantenimiento': configuracion.mensaje_mantenimiento},
                status=503,
            )
        return self.get_response(request)
