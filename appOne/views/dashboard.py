import json

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.contrib import messages
from django.http import HttpResponse
from django.contrib.staticfiles import finders

from appOne.models import Usuario, Dispositivo, Prestamo
from .utils import tendencia_prestamos_ultimas_12_semanas, tiene_permiso


@login_required
def dashboard(request):
    usuario = request.user

    if not usuario.is_active:
        messages.error(request, "Tu cuenta aún no ha sido aprobada.")
        logout(request)
        return redirect('login')

    return render(request, "appOne/dashboard.html", {
        "perfil": usuario,
    })


@login_required
def layaut_Principal(request):
    # Las cifras de préstamos deben coincidir con las solicitudes visibles para cada rol.
    puede_gestionar_prestamos = tiene_permiso(request.user, 'prestamos')
    puede_gestionar_usuarios = tiene_permiso(request.user, 'usuarios')
    puede_gestionar_inventario = tiene_permiso(request.user, 'inventario')
    prestamos_visibles = (
        Prestamo.objects.all()
        if puede_gestionar_prestamos
        else Prestamo.objects.filter(usuario=request.user)
    )
    total_usuarios = (
        Usuario.objects.filter(is_active=True).count()
        if puede_gestionar_usuarios
        else 0
    )
    prestamos_activos = prestamos_visibles.filter(
        estado=Prestamo.ESTADO_RETIRADO
    ).count()
    dispositivos_disponibles = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_DISPONIBLE).count()
    dispositivos_mantenimiento = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_MANTENIMIENTO).count()
    dispositivos_danados = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_DANADO).count()
    pendientes_count = prestamos_visibles.filter(estado=Prestamo.ESTADO_PENDIENTE).count()
    dias, prestamos_por_dia = tendencia_prestamos_ultimas_12_semanas(prestamos_visibles)

    # Variables para el Topbar y Notificaciones
    prestamos_pendientes_admin = []
    usuarios_pendientes_admin = []
    prestamos_propios = []

    if puede_gestionar_prestamos:
        ultimos_prestamos = Prestamo.objects.select_related('usuario', 'dispositivo').order_by('-fecha_solicitud')[:5]
        prestamos_pendientes_admin = Prestamo.objects.select_related('usuario', 'dispositivo').filter(
            estado=Prestamo.ESTADO_PENDIENTE
        ).order_by('-fecha_solicitud')[:5]
        if puede_gestionar_usuarios:
            usuarios_pendientes_admin = Usuario.objects.filter(
                is_active=False
            ).exclude(rol='Admin').order_by('-id')[:5]
    else:
        ultimos_prestamos = Prestamo.objects.select_related('usuario', 'dispositivo').filter(
            usuario=request.user
        ).order_by('-fecha_solicitud')[:5]
        prestamos_propios = Prestamo.objects.select_related('dispositivo').filter(
            usuario=request.user
        ).order_by('-fecha_solicitud')[:5]

    context = {
        'estadisticas': {
            'usuarios': total_usuarios,
            'prestamos': prestamos_activos,
            'disponibles': dispositivos_disponibles,
            'mantenimiento': dispositivos_mantenimiento,
            'danados': dispositivos_danados,
        },
        'pendientes_count': pendientes_count,
        'ultimos_prestamos': ultimos_prestamos,
        'prestamos_pendientes_admin': prestamos_pendientes_admin,
        'usuarios_pendientes_admin': usuarios_pendientes_admin,
        'prestamos_propios': prestamos_propios,
        'dias_json': json.dumps(dias),
        'prestamos_por_dia_json': json.dumps(prestamos_por_dia),
        'puede_gestionar_usuarios': puede_gestionar_usuarios,
        'puede_gestionar_inventario': puede_gestionar_inventario,
        'puede_gestionar_prestamos': puede_gestionar_prestamos,
        'puede_ver_reportes': tiene_permiso(request.user, 'reportes'),
    }

    return render(request, 'appOne/layaut_Principal.html', context)


def pwa_service_worker(request):
    """Sirve el service worker desde la raíz para habilitar el alcance de toda la app."""
    worker_path = finders.find('appOne/pwa/service-worker.js')
    if not worker_path:
        return HttpResponse('Service worker no disponible', status=404, content_type='text/plain')
    with open(worker_path, 'rb') as worker_file:
        response = HttpResponse(worker_file.read(), content_type='application/javascript; charset=utf-8')
    response['Service-Worker-Allowed'] = '/'
    response['Cache-Control'] = 'no-cache'
    return response
