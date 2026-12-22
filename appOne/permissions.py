PERMISOS_MODULOS = {
    'usuarios': 'gestionar_usuarios',
    'inventario': 'gestionar_inventario',
    'prestamos': 'gestionar_prestamos',
    'actividades': 'gestionar_actividades',
    'reportes': 'ver_reportes',
}


def tiene_permiso(user, modulo):
    """Comprueba el acceso a un módulo; la configuración global es del superusuario."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    if user.rol != 'Admin':
        return False

    campo = PERMISOS_MODULOS.get(modulo)
    if not campo:
        return False

    permisos = getattr(user, '_permisos_modulos_cache', None)
    if permisos is None:
        from appOne.models import PermisosAdministrador

        permisos = PermisosAdministrador.objects.filter(
            usuario_id=user.pk
        ).values(*PERMISOS_MODULOS.values()).first()
        # Admins existentes conservan sus accesos hasta que el superusuario los ajuste.
        user._permisos_modulos_cache = permisos or {
            nombre: True for nombre in PERMISOS_MODULOS.values()
        }
        permisos = user._permisos_modulos_cache
    return bool(permisos.get(campo, False))
