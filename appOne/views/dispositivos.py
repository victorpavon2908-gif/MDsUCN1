from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.views.decorators.http import require_POST

from appOne.forms import DispositivoForm
from appOne.models import (
    Actividad,
    ConfiguracionSistema,
    Dispositivo,
    EquipoRetiradoActividad,
    MantenimientoEquipo,
    Prestamo,
    BitacoraAuditoria,
)
from .utils import registrar_auditoria, tiene_permiso

# ============================
# --- DISPOSITIVOS (CRUD) ----
# ============================

@login_required
def listardispositivos(request):
    dispositivos_disponibles = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_DISPONIBLE)
    dispositivos_ocupados = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_PRESTADO)
    dispositivos_mantenimiento = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_MANTENIMIENTO)
    dispositivos_danados = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_DANADO)

    prestamos_usuario = Prestamo.objects.filter(usuario=request.user)

    context = {
        "disponibles": dispositivos_disponibles,
        "ocupados": dispositivos_ocupados,
        "mantenimiento": dispositivos_mantenimiento,
        "danados": dispositivos_danados,
        "prestamos_usuario": prestamos_usuario,
        "solicitudes_activas": not ConfiguracionSistema.objects.filter(
            pk=1, solicitudes_prestamo_activas=False
        ).exists(),
    }

    return render(request, "appOne/Dispositivos.html", context)


@login_required
def agregar_dispositivo(request):
    if not tiene_permiso(request.user, 'inventario'):
        messages.error(request, "No tienes permiso para agregar equipos al inventario.")
        return redirect('listardispositivos')

    if request.method == "POST":
        form = DispositivoForm(request.POST, request.FILES)
        if form.is_valid():
            dispositivo = form.save()
            registrar_auditoria(
                request, 
                BitacoraAuditoria.ACCION_CREAR, 
                "Dispositivos", 
                dispositivo.id, 
                f"Nuevo dispositivo creado: {dispositivo.nombre_dispositivo} ({dispositivo.codigo_inventario})"
            )
            messages.success(request, "Dispositivo agregado correctamente.")
            return redirect('listardispositivos')
        else:
            messages.error(request, "Error al guardar el dispositivo. Revisa el código de inventario o los datos ingresados.")
    else:
        form = DispositivoForm()

    return render(request, 'appOne/agregar_dispositivo.html', {'form': form})


@login_required
def editar_dispositivo(request, id):
    if not tiene_permiso(request.user, 'inventario'):
        messages.error(request, "No tienes permiso para editar equipos.")
        return redirect('listardispositivos')

    dispositivo = get_object_or_404(Dispositivo, id=id)

    if request.method == "POST":
        form = DispositivoForm(request.POST, request.FILES, instance=dispositivo)
        if form.is_valid():
            dispositivo_actualizado = form.save()
            if dispositivo_actualizado.estado in (
                Dispositivo.ESTADO_MANTENIMIENTO,
                Dispositivo.ESTADO_DANADO,
            ) and not MantenimientoEquipo.objects.filter(
                dispositivo=dispositivo_actualizado,
                estado__in=[
                    MantenimientoEquipo.ESTADO_PENDIENTE,
                    MantenimientoEquipo.ESTADO_EN_CURSO,
                ],
            ).exists():
                MantenimientoEquipo.objects.create(
                    dispositivo=dispositivo_actualizado,
                    descripcion=(
                        dispositivo_actualizado.observacion
                        or f"Equipo marcado como {dispositivo_actualizado.get_estado_display()} desde el inventario."
                    ),
                    creado_por=request.user,
                )

            registrar_auditoria(
                request, 
                BitacoraAuditoria.ACCION_EDITAR, 
                "Dispositivos", 
                dispositivo.id, 
                f"Edición de dispositivo: {dispositivo.nombre_dispositivo}"
            )
            messages.success(request, "Dispositivo actualizado correctamente.")
            return redirect('listardispositivos')
        else:
            messages.error(request, "Por favor corrija los errores en el formulario.")
    else:
        form = DispositivoForm(instance=dispositivo)

    return render(
        request,
        'appOne/form_editar_dispositivo.html',
        {
            'form': form,
            'dispositivo': dispositivo
        }
    )


@login_required
@require_POST
@transaction.atomic
def eliminar_dispositivo(request, id):
    if not tiene_permiso(request.user, 'inventario'):
        messages.error(request, "No tienes permiso para eliminar equipos.")
        return redirect('listardispositivos')

    dispositivo = get_object_or_404(
        Dispositivo.objects.select_for_update(),
        id=id,
    )
    
    # Validar que no existan préstamos activos con este dispositivo
    if Prestamo.objects.filter(dispositivo=dispositivo).exists():
        messages.error(
            request, 
            f"No se puede eliminar '{dispositivo.nombre_dispositivo}' porque tiene historial de préstamos."
        )
        return redirect('listardispositivos')

    if Actividad.objects.filter(equipos=dispositivo).exists():
        messages.error(
            request,
            f"No se puede eliminar '{dispositivo.nombre_dispositivo}' porque está vinculado a actividades.",
        )
        return redirect('listardispositivos')

    if MantenimientoEquipo.objects.filter(dispositivo=dispositivo).exists():
        messages.error(
            request,
            f"No se puede eliminar '{dispositivo.nombre_dispositivo}' porque tiene historial de mantenimiento.",
        )
        return redirect('listardispositivos')

    if EquipoRetiradoActividad.objects.filter(equipo_retirado=dispositivo).exists():
        messages.error(
            request,
            f"No se puede eliminar '{dispositivo.nombre_dispositivo}' porque tiene una reasignación pendiente.",
        )
        return redirect('listardispositivos')

    detalles = f"Eliminación de dispositivo: {dispositivo.nombre_dispositivo} ({dispositivo.codigo_inventario})"
    disp_id = dispositivo.id
    dispositivo.delete()

    registrar_auditoria(request, BitacoraAuditoria.ACCION_ELIMINAR, "Dispositivos", disp_id, detalles)

    messages.warning(request, "Dispositivo eliminado del sistema.")
    return redirect('listardispositivos')