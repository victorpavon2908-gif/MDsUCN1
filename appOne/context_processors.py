from .models import Usuario, Prestamo, Notificacion
from .permissions import tiene_permiso


def notificaciones_globales(request):
    """
    Inyecta las notificaciones del sistema y los conteos de pendientes 
    en todas las plantillas HTML de forma global.
    """
    if not request.user.is_authenticated:
        return {}

    user = request.user
    
    # 1. Notificaciones directas del usuario activo
    notificaciones_usuario = Notificacion.objects.filter(usuario=user)
    notificaciones_no_leidas_count = notificaciones_usuario.filter(leida=False).count()
    notificaciones_recientes = notificaciones_usuario[:5]

    # 2. Préstamos propios
    query_prestamos_propios = Prestamo.objects.filter(
        usuario=user
    ).select_related('dispositivo').order_by('-fecha_solicitud')

    puede_gestionar_prestamos = tiene_permiso(user, 'prestamos')
    puede_gestionar_usuarios = tiene_permiso(user, 'usuarios')
    puede_gestionar_inventario = tiene_permiso(user, 'inventario')
    puede_gestionar_actividades = tiene_permiso(user, 'actividades')
    puede_ver_reportes = tiene_permiso(user, 'reportes')

    if puede_gestionar_prestamos:
        prestamos_pendientes_admin = Prestamo.objects.filter(
            estado=Prestamo.ESTADO_PENDIENTE
        ).select_related('usuario', 'dispositivo').order_by('-fecha_solicitud')
        pendientes_prestamos_count = prestamos_pendientes_admin.count()
    else:
        prestamos_pendientes_admin = Prestamo.objects.none()
        pendientes_prestamos_count = query_prestamos_propios.filter(
            estado=Prestamo.ESTADO_PENDIENTE
        ).count()

    if puede_gestionar_usuarios:
        usuarios_pendientes_admin = Usuario.objects.filter(
            is_active=False,
        ).order_by('-date_joined')
        if not user.is_superuser:
            usuarios_pendientes_admin = usuarios_pendientes_admin.exclude(
                rol='Admin'
            )
        pendientes_usuarios_count = usuarios_pendientes_admin.count()
    else:
        usuarios_pendientes_admin = Usuario.objects.none()
        pendientes_usuarios_count = 0

    pendientes_count = pendientes_prestamos_count + pendientes_usuarios_count

    return {
        # Colecciones para vistas y menús contextuales
        'notificaciones_recientes': notificaciones_recientes,
        'prestamos_pendientes_admin': prestamos_pendientes_admin,
        'usuarios_pendientes_admin': usuarios_pendientes_admin,
        'prestamos_propios': query_prestamos_propios[:5],
        
        # Contadores de alertas y badges
        'notificaciones_no_leidas_count': notificaciones_no_leidas_count,
        'pendientes_count': pendientes_count,
        'puede_gestionar_usuarios': puede_gestionar_usuarios,
        'puede_gestionar_inventario': puede_gestionar_inventario,
        'puede_gestionar_prestamos': puede_gestionar_prestamos,
        'puede_gestionar_actividades': puede_gestionar_actividades,
        'puede_ver_reportes': puede_ver_reportes,
        'es_superusuario': user.is_superuser,
    }