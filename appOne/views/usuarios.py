from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.db import transaction
from django.views.decorators.http import require_POST
from appOne.forms import CrearUsuarioInternoForm
from appOne.models import Prestamo, Usuario, BitacoraAuditoria, Notificacion
from .utils import registrar_auditoria, tiene_permiso


def _puede_gestionar_cuenta(actor, objetivo):
    if objetivo.is_superuser:
        return False
    if objetivo.rol == 'Admin':
        return actor.is_superuser
    return tiene_permiso(actor, 'usuarios')

@login_required
def panel_usuarios(request):
    if not tiene_permiso(request.user, 'usuarios'):
        messages.error(request, "No tienes permisos para acceder a la gestión de usuarios.")
        return redirect('dashboardinicio')

    buscar = request.GET.get('buscar', '').strip()
    rol = request.GET.get('rol', '').strip()
    estado = request.GET.get('estado', '').strip()

    usuarios = Usuario.objects.all()
    if not request.user.is_superuser:
        usuarios = usuarios.exclude(Q(rol='Admin') | Q(is_superuser=True))

    if buscar:
        usuarios = usuarios.filter(
            Q(nombre_completo__icontains=buscar) |
            Q(correo_institucional__icontains=buscar) |
            Q(codigo__icontains=buscar)
        ).distinct()

    if rol:
        usuarios = usuarios.filter(rol=rol)

    if estado == "activo":
        usuarios = usuarios.filter(is_active=True)
    elif estado == "inactivo":
        usuarios = usuarios.filter(is_active=False)

    return render(request, 'appOne/panel_usuarios.html', {
        'usuarios': usuarios,
        'crear_usuario_form': CrearUsuarioInternoForm(),
    })


@login_required
def crear_usuario(request):
    if not tiene_permiso(request.user, 'usuarios'):
        messages.error(request, 'No tienes permiso para crear usuarios.')
        return redirect('dashboardinicio')

    form = CrearUsuarioInternoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        usuario = form.save()
        registrar_auditoria(
            request,
            BitacoraAuditoria.ACCION_CREAR,
            'Usuarios',
            usuario.pk,
            f'Cuenta creada desde el panel por el usuario {request.user.pk}.',
        )
        messages.success(request, f'La cuenta de {usuario.nombre_completo} fue creada y activada.')
        return redirect('panel_usuarios')
    return render(request, 'appOne/crear_usuario.html', {'form': form})


@login_required
@require_POST
def aprobar_usuario(request, id):
    if not tiene_permiso(request.user, 'usuarios'):
        messages.error(request, "No tienes permiso para realizar esta acción.")
        return redirect('dashboardinicio')

    usuario = get_object_or_404(Usuario, id=id)
    if not _puede_gestionar_cuenta(request.user, usuario):
        messages.error(request, 'Solo el superusuario puede administrar cuentas de Admin.')
        return redirect('panel_usuarios')

    if usuario.is_active:
        messages.info(request, f"El usuario '{usuario.nombre_completo}' ya se encuentra activo.")
        return redirect('panel_usuarios')

    usuario.is_active = True
    usuario.save()

    registrar_auditoria(
        request, 
        BitacoraAuditoria.ACCION_EDITAR, 
        "Usuarios", 
        usuario.id, 
        f"Aprobación de usuario: {usuario.nombre_completo}"
    )

    Notificacion.objects.create(
        usuario=usuario,
        titulo="Cuenta Aprobada",
        mensaje="Tu solicitud de acceso ha sido aprobada. Ya puedes utilizar todas las funciones del sistema.",
        tipo=Notificacion.TIPO_INFO
    )

    messages.success(request, f"Usuario '{usuario.nombre_completo}' aprobado exitosamente. Ya puede iniciar sesión.")
    return redirect('panel_usuarios')


@login_required
@require_POST
def rechazar_usuario(request, id):
    if not tiene_permiso(request.user, 'usuarios'):
        messages.error(request, "No tienes permiso para realizar esta acción.")
        return redirect('dashboardinicio')

    usuario = get_object_or_404(Usuario, id=id)
    if not _puede_gestionar_cuenta(request.user, usuario):
        messages.error(request, 'Solo el superusuario puede administrar cuentas de Admin.')
        return redirect('panel_usuarios')

    if usuario == request.user:
        messages.error(request, "No puedes deshabilitar tu propia cuenta.")
        return redirect('panel_usuarios')

    usuario.is_active = False
    usuario.save()

    registrar_auditoria(
        request, 
        BitacoraAuditoria.ACCION_EDITAR, 
        "Usuarios", 
        usuario.id, 
        f"Rechazo/Desactivación de usuario: {usuario.nombre_completo}"
    )

    messages.warning(request, f"La solicitud/cuenta de {usuario.nombre_completo} ha sido inhabilitada.")
    return redirect('panel_usuarios')


@login_required
@require_POST
@transaction.atomic
def eliminar_usuario(request, id):
    if not tiene_permiso(request.user, 'usuarios'):
        messages.error(request, "No tienes permisos para eliminar usuarios.")
        return redirect('dashboardinicio')

    usuario = get_object_or_404(
        Usuario.objects.select_for_update(),
        id=id,
    )

    if usuario == request.user:
        messages.error(request, "No puedes eliminar tu propia cuenta.")
        return redirect('panel_usuarios')

    if not _puede_gestionar_cuenta(request.user, usuario):
        messages.error(request, 'Solo el superusuario puede eliminar cuentas de Admin.')
        return redirect('panel_usuarios')
    if usuario.is_superuser:
        messages.error(request, 'No se pueden eliminar cuentas de superusuario desde este módulo.')
        return redirect('panel_usuarios')

    if Prestamo.objects.filter(usuario=usuario).exists():
        messages.error(
            request,
            "No se puede eliminar esta cuenta porque tiene historial de préstamos.",
        )
        return redirect('panel_usuarios')

    detalles = f"Eliminación de usuario: {usuario.nombre_completo} ({usuario.correo_institucional})"
    usuario_id = usuario.id
    usuario.delete()

    registrar_auditoria(request, BitacoraAuditoria.ACCION_ELIMINAR, "Usuarios", usuario_id, detalles)

    messages.warning(request, "Usuario eliminado correctamente.")
    return redirect('panel_usuarios')