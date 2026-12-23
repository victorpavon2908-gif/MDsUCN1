from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import ValidationError
from django import get_version
from django.db import connection, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from appOne.forms import (
    AdminPermisosForm,
    ConfiguracionSistemaForm,
    CrearUsuarioInternoForm,
    MantenimientoActualizacionForm,
    MantenimientoEquipoForm,
)
from appOne.models import (
    BitacoraAuditoria,
    ConfiguracionSistema,
    Dispositivo,
    MantenimientoEquipo,
    PermisosAdministrador,
    Prestamo,
    Usuario,
)
from appOne.permissions import tiene_permiso
from .utils import registrar_auditoria


def _solo_superusuario(request):
    return request.user.is_superuser


def _redirect_configuracion(modulo):
    return redirect(f"{reverse('configuracion')}?tab={modulo}")


def _configuracion_actualizada(request, mensaje, modulo):
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'message': mensaje})
    messages.success(request, mensaje)
    return _redirect_configuracion(modulo)


@login_required
def panel_config(request):
    return render(request, 'appOne/panel_config.html', {
        'es_superusuario': request.user.is_superuser,
        'puede_gestionar_usuarios': tiene_permiso(request.user, 'usuarios'),
        'puede_gestionar_inventario': tiene_permiso(request.user, 'inventario'),
        'puede_ver_reportes': tiene_permiso(request.user, 'reportes'),
    })


@login_required
def config_inicio(request):
    if request.headers.get('x-requested-with') != 'XMLHttpRequest':
        return render(request, 'appOne/panel_config.html')

    context = {
        'es_superusuario': request.user.is_superuser,
        'prestamos_propios': Prestamo.objects.filter(usuario=request.user).count(),
        'puede_gestionar_usuarios': tiene_permiso(request.user, 'usuarios'),
        'puede_gestionar_inventario': tiene_permiso(request.user, 'inventario'),
        'puede_gestionar_prestamos': tiene_permiso(request.user, 'prestamos'),
        'puede_gestionar_actividades': tiene_permiso(request.user, 'actividades'),
        'puede_ver_reportes': tiene_permiso(request.user, 'reportes'),
    }
    if request.user.is_superuser:
        context['sistema'] = ConfiguracionSistema.objects.filter(pk=1).first()
        context.update({
            'total_usuarios': Usuario.objects.count(),
            'total_dispositivos': Dispositivo.objects.count(),
            'total_prestamos': Prestamo.objects.count(),
            'prestamos_aprobados': Prestamo.objects.filter(
                estado=Prestamo.ESTADO_APROBADO
            ).count(),
            'prestamos_pendientes': Prestamo.objects.filter(
                estado=Prestamo.ESTADO_PENDIENTE
            ).count(),
            'prestamos_retirados': Prestamo.objects.filter(
                estado=Prestamo.ESTADO_RETIRADO
            ).count(),
        })
    return render(request, 'appOne/configuracion/inicio.html', context)


@login_required
def config_database(request):
    if not _solo_superusuario(request):
        return JsonResponse({'error': 'No autorizado'}, status=403)
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
        cursor.fetchone()
    motores = {
        'sqlite': 'SQLite',
        'postgresql': 'PostgreSQL',
        'mysql': 'MySQL',
        'oracle': 'Oracle',
    }
    return render(request, 'appOne/configuracion/database.html', {
        'motor_base_datos': motores.get(connection.vendor, connection.vendor),
        'alias_base_datos': connection.alias,
        'total_tablas': len(connection.introspection.table_names()),
        'total_usuarios_bd': Usuario.objects.count(),
        'total_dispositivos_bd': Dispositivo.objects.count(),
        'total_prestamos_bd': Prestamo.objects.count(),
        'total_eventos_auditoria_bd': BitacoraAuditoria.objects.count(),
        'version_django': get_version(),
    })


@login_required
def config_sistema(request):
    if not _solo_superusuario(request):
        return JsonResponse({'error': 'Solo el superusuario puede modificar la configuración global.'}, status=403)

    configuracion, _ = ConfiguracionSistema.objects.get_or_create(pk=1)
    form = ConfiguracionSistemaForm(request.POST or None, instance=configuracion)
    if request.method == 'POST':
        if form.is_valid():
            configuracion = form.save()
            registrar_auditoria(
                request,
                BitacoraAuditoria.ACCION_EDITAR,
                'Configuración',
                configuracion.pk,
                'Configuración general y modo de mantenimiento actualizados.',
            )
            return _configuracion_actualizada(
                request,
                'La configuración del sistema fue actualizada.',
                'sistema',
            )
        messages.error(request, 'Revisa los campos de configuración.')
    return render(request, 'appOne/configuracion/sistema.html', {
        'form': form,
        'configuracion': configuracion,
        'auditoria_reciente': BitacoraAuditoria.objects.select_related('usuario').filter(
            tabla_afectada__in=[
                'Configuración',
                'Administradores',
                'Permisos de administrador',
            ]
        ).order_by('-fecha_hora')[:6],
    }, status=400 if request.method == 'POST' and form.errors else 200)


@login_required
@transaction.atomic
def config_administradores(request):
    if not _solo_superusuario(request):
        return JsonResponse({'error': 'Solo el superusuario puede administrar cuentas Admin.'}, status=403)

    form_crear = CrearUsuarioInternoForm(allow_admin=True)
    formulario_permisos_con_error = None
    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'crear_admin':
            form_crear = CrearUsuarioInternoForm(request.POST, allow_admin=True)
            if form_crear.is_valid():
                administrador = form_crear.save()
                PermisosAdministrador.objects.create(
                    usuario=administrador,
                    gestionar_usuarios=form_crear.cleaned_data['gestionar_usuarios'],
                    gestionar_inventario=form_crear.cleaned_data['gestionar_inventario'],
                    gestionar_prestamos=form_crear.cleaned_data['gestionar_prestamos'],
                    gestionar_actividades=form_crear.cleaned_data['gestionar_actividades'],
                    ver_reportes=form_crear.cleaned_data['ver_reportes'],
                )
                registrar_auditoria(
                    request,
                    BitacoraAuditoria.ACCION_CREAR,
                    'Administradores',
                    administrador.pk,
                    'Cuenta de administrador creada por el superusuario.',
                )
                return _configuracion_actualizada(
                    request,
                    f'Administrador {administrador.nombre_completo} creado.',
                    'administradores',
                )
        elif accion == 'guardar_permisos':
            administrador = get_object_or_404(
                Usuario.objects.select_for_update(),
                pk=request.POST.get('administrador_id'),
                rol='Admin',
                is_superuser=False,
            )
            permisos = PermisosAdministrador.objects.filter(
                usuario=administrador
            ).first()
            if permisos is None:
                permisos = PermisosAdministrador(
                    usuario=administrador,
                    gestionar_usuarios=True,
                    gestionar_inventario=True,
                    gestionar_prestamos=True,
                    gestionar_actividades=True,
                    ver_reportes=True,
                )
            form_permisos = AdminPermisosForm(
                request.POST,
                instance=permisos,
                prefix=f'admin-{administrador.pk}',
            )
            if form_permisos.is_valid():
                form_permisos.save()
                registrar_auditoria(
                    request,
                    BitacoraAuditoria.ACCION_EDITAR,
                    'Permisos de administrador',
                    administrador.pk,
                    'Permisos de módulos actualizados por el superusuario.',
                )
                return _configuracion_actualizada(
                    request,
                    f'Permisos de {administrador.nombre_completo} actualizados.',
                    'administradores',
                )
            formulario_permisos_con_error = (administrador.pk, form_permisos)
        elif accion == 'cambiar_estado':
            administrador = get_object_or_404(
                Usuario.objects.select_for_update(),
                pk=request.POST.get('administrador_id'),
                rol='Admin',
                is_superuser=False,
            )
            estado_destino = request.POST.get('estado')
            if estado_destino not in ('activar', 'desactivar'):
                message = 'El estado solicitado no es válido.'
                if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'message': message}, status=400)
                messages.error(request, message)
            else:
                nuevo_estado = estado_destino == 'activar'
                if administrador.is_active != nuevo_estado:
                    administrador.is_active = nuevo_estado
                    administrador.save(update_fields=['is_active'])
                    registrar_auditoria(
                        request,
                        BitacoraAuditoria.ACCION_EDITAR,
                        'Administradores',
                        administrador.pk,
                        (
                            'Cuenta de administrador activada.'
                            if nuevo_estado
                            else 'Cuenta de administrador bloqueada por el superusuario.'
                        ),
                    )
                return _configuracion_actualizada(
                    request,
                    (
                        f'Cuenta de {administrador.nombre_completo} activada.'
                        if nuevo_estado
                        else f'Cuenta de {administrador.nombre_completo} bloqueada.'
                    ),
                    'administradores',
                )
        else:
            message = 'Acción de administración no válida.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': message}, status=400)
            messages.error(request, message)

    administradores_query = Usuario.objects.filter(
        rol='Admin',
        is_superuser=False,
    )
    permisos_por_usuario = {
        permiso.usuario_id: permiso
        for permiso in PermisosAdministrador.objects.filter(
            usuario__in=administradores_query
        )
    }
    administradores = []
    for administrador in administradores_query.order_by('nombre_completo'):
        permisos = permisos_por_usuario.get(administrador.pk)
        if permisos is None:
            permisos = PermisosAdministrador(
                usuario=administrador,
                gestionar_usuarios=True,
                gestionar_inventario=True,
                gestionar_prestamos=True,
                gestionar_actividades=True,
                ver_reportes=True,
            )
        formulario = AdminPermisosForm(
            instance=permisos,
            prefix=f'admin-{administrador.pk}',
        )
        if (
            formulario_permisos_con_error
            and formulario_permisos_con_error[0] == administrador.pk
        ):
            formulario = formulario_permisos_con_error[1]
        administradores.append((administrador, formulario))

    return render(request, 'appOne/configuracion/administradores.html', {
        'form_crear': form_crear,
        'administradores': administradores,
        'total_administradores': administradores_query.count(),
        'administradores_activos': administradores_query.filter(is_active=True).count(),
        'administradores_bloqueados': administradores_query.filter(is_active=False).count(),
    }, status=400 if (
        request.method == 'POST'
        and (form_crear.errors or formulario_permisos_con_error)
    ) else 200)


@login_required
@transaction.atomic
def config_mantenimiento(request):
    if not tiene_permiso(request.user, 'inventario'):
        return JsonResponse({'error': 'No autorizado'}, status=403)

    form_crear = MantenimientoEquipoForm()
    formulario_actualizacion_con_error = None
    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'crear':
            form_crear = MantenimientoEquipoForm(request.POST)
            if form_crear.is_valid():
                dispositivo = Dispositivo.objects.select_for_update().get(
                    pk=form_crear.cleaned_data['dispositivo'].pk
                )
                if dispositivo.estado == Dispositivo.ESTADO_PRESTADO:
                    form_crear.add_error('dispositivo', 'El equipo está prestado y no puede entrar a mantenimiento.')
                elif MantenimientoEquipo.objects.filter(
                    dispositivo=dispositivo,
                    estado__in=[
                        MantenimientoEquipo.ESTADO_PENDIENTE,
                        MantenimientoEquipo.ESTADO_EN_CURSO,
                    ],
                ).exists():
                    form_crear.add_error('dispositivo', 'El equipo ya tiene un mantenimiento abierto.')
                else:
                    mantenimiento = form_crear.save(commit=False)
                    mantenimiento.dispositivo = dispositivo
                    mantenimiento.creado_por = request.user
                    mantenimiento.estado = MantenimientoEquipo.ESTADO_PENDIENTE
                    mantenimiento.save()
                    if dispositivo.estado == Dispositivo.ESTADO_DISPONIBLE:
                        dispositivo.estado = Dispositivo.ESTADO_MANTENIMIENTO
                        dispositivo.save(update_fields=['estado'])
                    registrar_auditoria(
                        request,
                        BitacoraAuditoria.ACCION_CREAR,
                        'Mantenimiento',
                        mantenimiento.pk,
                        f'Mantenimiento creado para {dispositivo.codigo_inventario}.',
                    )
                    return _configuracion_actualizada(
                        request,
                        'Mantenimiento registrado.',
                        'mantenimiento',
                    )
        elif accion == 'actualizar':
            mantenimiento = get_object_or_404(
                MantenimientoEquipo.objects.select_for_update().select_related('dispositivo'),
                pk=request.POST.get('mantenimiento_id'),
            )
            estado_guardado = mantenimiento.estado
            form_actualizar = MantenimientoActualizacionForm(
                request.POST,
                instance=mantenimiento,
                prefix=f'mantenimiento-{mantenimiento.pk}',
            )
            if mantenimiento.estado in (
                MantenimientoEquipo.ESTADO_COMPLETADO,
                MantenimientoEquipo.ESTADO_CANCELADO,
            ):
                form_actualizar.add_error(None, 'Un mantenimiento cerrado no se puede reabrir.')
            if form_actualizar.is_valid():
                estado_anterior = estado_guardado
                estado_nuevo = form_actualizar.cleaned_data['estado']
                transiciones = {
                    MantenimientoEquipo.ESTADO_PENDIENTE: {
                        MantenimientoEquipo.ESTADO_PENDIENTE,
                        MantenimientoEquipo.ESTADO_EN_CURSO,
                        MantenimientoEquipo.ESTADO_COMPLETADO,
                        MantenimientoEquipo.ESTADO_CANCELADO,
                    },
                    MantenimientoEquipo.ESTADO_EN_CURSO: {
                        MantenimientoEquipo.ESTADO_EN_CURSO,
                        MantenimientoEquipo.ESTADO_COMPLETADO,
                        MantenimientoEquipo.ESTADO_CANCELADO,
                    },
                }
                if estado_nuevo not in transiciones.get(estado_anterior, set()):
                    form_actualizar.add_error('estado', 'La transición de estado no está permitida.')
                    formulario_actualizacion_con_error = (
                        mantenimiento.pk,
                        form_actualizar,
                    )
                else:
                    mantenimiento = form_actualizar.save(commit=False)
                    if estado_nuevo in (
                        MantenimientoEquipo.ESTADO_COMPLETADO,
                        MantenimientoEquipo.ESTADO_CANCELADO,
                    ):
                        mantenimiento.cerrado_en = timezone.now()
                    mantenimiento.save()
                    dispositivo = Dispositivo.objects.select_for_update().get(
                        pk=mantenimiento.dispositivo_id
                    )
                    abiertos = MantenimientoEquipo.objects.filter(
                        dispositivo=dispositivo,
                        estado__in=[
                            MantenimientoEquipo.ESTADO_PENDIENTE,
                            MantenimientoEquipo.ESTADO_EN_CURSO,
                        ],
                    ).exists()
                    if (
                        estado_nuevo == MantenimientoEquipo.ESTADO_COMPLETADO
                        and not abiertos
                        and dispositivo.estado in (
                            Dispositivo.ESTADO_MANTENIMIENTO,
                            Dispositivo.ESTADO_DANADO,
                        )
                    ):
                        dispositivo.estado = Dispositivo.ESTADO_DISPONIBLE
                        dispositivo.save(update_fields=['estado'])
                    registrar_auditoria(
                        request,
                        BitacoraAuditoria.ACCION_EDITAR,
                        'Mantenimiento',
                        mantenimiento.pk,
                        f'Estado actualizado de {estado_anterior} a {estado_nuevo}.',
                    )
                    return _configuracion_actualizada(
                        request,
                        'Mantenimiento actualizado.',
                        'mantenimiento',
                    )
            if not form_actualizar.is_valid():
                formulario_actualizacion_con_error = (
                    mantenimiento.pk,
                    form_actualizar,
                )
        else:
            message = 'Acción de mantenimiento no válida.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': message}, status=400)
            messages.error(request, message)

    registros = MantenimientoEquipo.objects.select_related(
        'dispositivo', 'creado_por', 'asignado_a'
    ).order_by('-actualizado_en')
    formularios = [
        (
            mantenimiento,
            formulario_actualizacion_con_error[1]
            if formulario_actualizacion_con_error
            and formulario_actualizacion_con_error[0] == mantenimiento.pk
            else MantenimientoActualizacionForm(
                instance=mantenimiento,
                prefix=f'mantenimiento-{mantenimiento.pk}',
            ),
        )
        for mantenimiento in registros
    ]
    return render(request, 'appOne/configuracion/mantenimiento.html', {
        'form_crear': form_crear,
        'mantenimientos': formularios,
        'ordenes_abiertas': MantenimientoEquipo.objects.filter(
            estado=MantenimientoEquipo.ESTADO_PENDIENTE
        ).count(),
        'ordenes_en_curso': MantenimientoEquipo.objects.filter(
            estado=MantenimientoEquipo.ESTADO_EN_CURSO
        ).count(),
        'ordenes_completadas': MantenimientoEquipo.objects.filter(
            estado=MantenimientoEquipo.ESTADO_COMPLETADO
        ).count(),
    }, status=400 if (
        request.method == 'POST'
        and (form_crear.errors or formulario_actualizacion_con_error)
    ) else 200)


@login_required
def config_estadisticas(request):
    if not tiene_permiso(request.user, 'reportes'):
        return JsonResponse({'error': 'No autorizado'}, status=403)
    return render(request, 'appOne/configuracion/estadisticas.html', {
        'total_usuarios': Usuario.objects.filter(is_active=True).count(),
        'total_dispositivos': Dispositivo.objects.count(),
        'total_prestamos': Prestamo.objects.count(),
        'prestamos_pendientes': Prestamo.objects.filter(
            estado=Prestamo.ESTADO_PENDIENTE
        ).count(),
        'prestamos_retirados': Prestamo.objects.filter(
            estado=Prestamo.ESTADO_RETIRADO
        ).count(),
    })


@login_required
def config_perfil(request):
    if request.method == 'POST':
        user = request.user
        try:
            nombre_completo = forms.CharField(max_length=150).clean(
                request.POST.get('nombre_completo', '')
            )
            email = forms.EmailField(required=False).clean(
                request.POST.get('email', '')
            )
        except ValidationError as error:
            message = error.messages[0]
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': message}, status=400)
            messages.error(request, message)
            return render(request, 'appOne/configuracion/perfil.html', status=400)

        if email and Usuario.objects.exclude(pk=user.pk).filter(
            correo_institucional__iexact=email
        ).exists():
            message = 'El correo ingresado ya está en uso por otro usuario.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': message}, status=400)
            messages.error(request, message)
            return render(request, 'appOne/configuracion/perfil.html', status=400)

        user.nombre_completo = nombre_completo
        partes_nombre = nombre_completo.split(maxsplit=1)
        user.first_name = partes_nombre[0]
        user.last_name = partes_nombre[1] if len(partes_nombre) > 1 else ''
        if email:
            user.correo_institucional = email
            user.email = email
        user.save()
        registrar_auditoria(
            request,
            BitacoraAuditoria.ACCION_EDITAR,
            'Perfil',
            user.pk,
            'Actualización de información de perfil.',
        )

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'message': 'Perfil actualizado correctamente.'})
        messages.success(request, 'Perfil actualizado correctamente.')
    return render(request, 'appOne/configuracion/perfil.html')


@login_required
def config_seguridad(request):
    form = PasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            registrar_auditoria(
                request,
                BitacoraAuditoria.ACCION_EDITAR,
                'Seguridad',
                user.pk,
                'Cambio de contraseña exitoso.',
            )
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': 'Contraseña actualizada con éxito.'})
            messages.success(request, 'Contraseña actualizada con éxito.')
            return _redirect_configuracion('seguridad')
        errors = '; '.join(
            f"{', '.join(values)}" for values in form.errors.values()
        )
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'message': errors}, status=400)
        messages.error(request, errors)
    return render(request, 'appOne/configuracion/seguridad.html', {'form': form})


@login_required
def config_diagnostico(request):
    """Diagnóstico técnico de solo lectura; nunca muestra credenciales ni rutas privadas."""
    if not request.user.is_superuser:
        return JsonResponse(
            {'error': 'Solo el superusuario puede consultar el diagnóstico técnico.'},
            status=403,
        )

    import platform
    import secrets
    from django.conf import settings
    from django.core.cache import cache
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    checks = []

    def add_check(area, label, state, detail):
        checks.append({
            'area': area,
            'label': label,
            'state': state,
            'detail': detail,
        })

    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        add_check(
            'Base de datos',
            'Conexión',
            'ok',
            f'Conexión establecida con {connection.vendor}.',
        )
        tablas = len(connection.introspection.table_names())
        add_check('Base de datos', 'Estructura', 'ok', f'{tablas} tablas detectadas.')
        try:
            executor = MigrationExecutor(connection)
            pendientes = executor.migration_plan(executor.loader.graph.leaf_nodes())
            add_check(
                'Base de datos',
                'Migraciones',
                'ok' if not pendientes else 'warning',
                'Todas las migraciones están aplicadas.' if not pendientes
                else f'Hay {len(pendientes)} migraciones pendientes.',
            )
        except Exception:
            add_check('Base de datos', 'Migraciones', 'warning', 'No fue posible verificar el estado de las migraciones.')
    except Exception:
        add_check('Base de datos', 'Conexión', 'error', 'No fue posible establecer conexión con la base de datos.')

    cache_key = f'mdsucn:diagnostico:{secrets.token_hex(8)}'
    try:
        cache.set(cache_key, 'ok', timeout=30)
        cache_ok = cache.get(cache_key) == 'ok'
        cache.delete(cache_key)
        add_check(
            'Servicios',
            'Sistema de caché',
            'ok' if cache_ok else 'error',
            'Lectura y escritura verificadas.' if cache_ok else 'La caché no devolvió el valor esperado.',
        )
    except Exception:
        add_check('Servicios', 'Sistema de caché', 'warning', 'La caché no está disponible o no respondió a la prueba.')

    email_backend = getattr(settings, 'EMAIL_BACKEND', '')
    email_host = getattr(settings, 'EMAIL_HOST', '')
    email_ready = bool(email_backend and (
        'console.EmailBackend' in email_backend
        or 'locmem.EmailBackend' in email_backend
        or email_host
    ))
    add_check(
        'Servicios',
        'Correo electrónico',
        'ok' if email_ready else 'warning',
        'Backend configurado. No se envió ningún correo de prueba.'
        if email_ready else 'Falta configurar el servidor SMTP para enviar correos.',
    )

    debug = bool(getattr(settings, 'DEBUG', True))
    add_check(
        'Seguridad',
        'Modo DEBUG',
        'warning' if debug else 'ok',
        'DEBUG está activado; úsalo únicamente en desarrollo.'
        if debug else 'DEBUG está desactivado.',
    )
    ssl_redirect = bool(getattr(settings, 'SECURE_SSL_REDIRECT', False))
    add_check(
        'Seguridad',
        'Redirección HTTPS',
        'ok' if ssl_redirect else 'warning',
        'La redirección HTTPS está activada.' if ssl_redirect
        else 'HTTPS no está forzado desde Django; verifica el proxy antes de producción.',
    )
    secret_key = getattr(settings, 'SECRET_KEY', '')
    add_check(
        'Seguridad',
        'Clave de aplicación',
        'ok' if len(secret_key) >= 50 else 'warning',
        'Clave presente y con longitud suficiente.' if len(secret_key) >= 50
        else 'Revisa la longitud de la clave secreta en el entorno.',
    )

    media_root = getattr(settings, 'MEDIA_ROOT', None)
    try:
        import os
        media_ok = bool(media_root and os.path.isdir(media_root) and os.access(media_root, os.W_OK))
        add_check(
            'Almacenamiento',
            'Archivos multimedia',
            'ok' if media_ok else 'warning',
            'La carpeta multimedia existe y permite escritura.'
            if media_ok else 'La carpeta multimedia no existe o no permite escritura.',
        )
    except Exception:
        add_check('Almacenamiento', 'Archivos multimedia', 'warning', 'No fue posible verificar el almacenamiento multimedia.')

    total = len(checks)
    errores = sum(item['state'] == 'error' for item in checks)
    advertencias = sum(item['state'] == 'warning' for item in checks)
    return render(request, 'appOne/configuracion/diagnostico.html', {
        'checks': checks,
        'total_checks': total,
        'errores': errores,
        'advertencias': advertencias,
        'estado_general': 'error' if errores else ('warning' if advertencias else 'ok'),
        'version_django': get_version(),
        'version_python': platform.python_version(),
        'zona_horaria': settings.TIME_ZONE,
        'debug_activo': debug,
        'actualizado_en': timezone.localtime(),
    })


@login_required
def config_preferencias(request):
    if request.headers.get('x-requested-with') != 'XMLHttpRequest':
        return redirect('configuracion')
    return render(request, 'appOne/configuracion/preferencias.html')


@login_required
def api_ambientacion_global(request):
    """Consulta la ambientación común y permite administrarla solo al superusuario."""
    from datetime import datetime
    import json

    temporadas = {
        'christmas', 'newyear', 'valentines', 'easter',
        'mothers', 'patriotic', 'halloween',
    }
    modos = {'auto', 'manual', 'off'}
    configuracion, _ = ConfiguracionSistema.objects.get_or_create(pk=1)

    if request.method == 'GET':
        return JsonResponse({
            'success': True,
            'mode': configuracion.ambientacion_modo,
            'season': configuracion.ambientacion_temporada,
            'ranges': configuracion.ambientacion_fechas or {},
            'updated_at': timezone.localtime(configuracion.actualizado_en).isoformat(),
            'can_manage': request.user.is_superuser,
        })

    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Método no permitido.'}, status=405)
    if not request.user.is_superuser:
        return JsonResponse({'success': False, 'message': 'Solo el superusuario puede modificar la ambientación global.'}, status=403)

    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'success': False, 'message': 'Los datos enviados no tienen un formato válido.'}, status=400)

    mode = payload.get('mode', configuracion.ambientacion_modo)
    season = payload.get('season', configuracion.ambientacion_temporada)
    ranges = payload.get('ranges', configuracion.ambientacion_fechas or {})
    if mode not in modos:
        return JsonResponse({'success': False, 'message': 'Modo de ambientación no válido.'}, status=400)
    if season not in temporadas:
        return JsonResponse({'success': False, 'message': 'Temporada no válida.'}, status=400)
    if not isinstance(ranges, dict) or set(ranges) - temporadas:
        return JsonResponse({'success': False, 'message': 'El calendario contiene temporadas no válidas.'}, status=400)

    for key, value in ranges.items():
        if not isinstance(value, dict) or set(value) != {'start', 'end'}:
            return JsonResponse({'success': False, 'message': f'El rango de {key} está incompleto.'}, status=400)
        try:
            start = datetime.strptime(value['start'], '%Y-%m-%d').date()
            end = datetime.strptime(value['end'], '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return JsonResponse({'success': False, 'message': f'Las fechas de {key} no son válidas.'}, status=400)
        if end < start:
            return JsonResponse({'success': False, 'message': f'La fecha final de {key} no puede ser anterior a la inicial.'}, status=400)

    configuracion.ambientacion_modo = mode
    configuracion.ambientacion_temporada = season
    configuracion.ambientacion_fechas = ranges
    configuracion.save(update_fields=[
        'ambientacion_modo', 'ambientacion_temporada',
        'ambientacion_fechas', 'actualizado_en',
    ])
    registrar_auditoria(
        request,
        BitacoraAuditoria.ACCION_EDITAR,
        'Ambientación global',
        configuracion.pk,
        f'Modo: {mode}; temporada: {season}; calendario actualizado.',
    )
    return JsonResponse({
        'success': True,
        'message': 'Ambientación global guardada para todos los usuarios.',
        'mode': configuracion.ambientacion_modo,
        'season': configuracion.ambientacion_temporada,
        'ranges': configuracion.ambientacion_fechas,
        'updated_at': timezone.localtime(configuracion.actualizado_en).isoformat(),
    })
