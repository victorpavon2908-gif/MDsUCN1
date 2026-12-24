
from datetime import datetime, time
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.db.models import Count, Q
from django.db import transaction
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from appOne.disponibilidad import ocupacion_por_hora

from appOne.models import (
    ConfiguracionSistema,
    Usuario,
    Dispositivo,
    MantenimientoEquipo,
    Prestamo,
    BitacoraAuditoria,
    Notificacion,
)
from appOne.reservas_seguras import reemplazos_disponibles
from .utils import registrar_auditoria, tiene_permiso

# ============================
# -------- PRÉSTAMOS ---------
# ============================

@login_required
def modal_prestamo(request, id):
    dispositivo = get_object_or_404(Dispositivo, id=id)
    fecha_str = request.GET.get('fecha_uso', '').strip()
    
    fecha_dt = None
    if fecha_str:
        try:
            fecha_dt = datetime.strptime(fecha_str, '%Y-%m-%d').date()
        except ValueError:
            fecha_str = ''

    reservas = Prestamo.objects.none()
    if fecha_dt:
        reservas = Prestamo.objects.filter(
            dispositivo=dispositivo,
            fecha_uso=fecha_dt,
            estado__in=[
                Prestamo.ESTADO_PENDIENTE,
                Prestamo.ESTADO_APROBADO,
                Prestamo.ESTADO_RETIRADO,
            ]
        ).select_related('usuario').order_by('hora_inicio')

    horarios_tabla = []
    
    for h in range(8, 17) if fecha_dt else []:
        h_inicio = time(h, 0)
        h_fin = time(h + 1, 0)
        
        reserva_coincidente = None
        for r in reservas:
            if r.hora_inicio < h_fin and r.hora_entrega > h_inicio:
                reserva_coincidente = r
                break
        actividad_coincidente = ocupacion_por_hora(
            dispositivo, fecha_dt, h_inicio, h_fin
        )
        
        horarios_tabla.append({
            'rango': f"{h:02d}:00 - {h+1:02d}:00",
            'hora_inicio': h_inicio,
            'hora_fin': h_fin,
            'ocupado': reserva_coincidente is not None or actividad_coincidente is not None,
            'reserva': reserva_coincidente,
            'actividad': actividad_coincidente,
        })

    return render(request, "appOne/modal_prestamo.html", {
        "dispositivo": dispositivo,
        "reservas": reservas,
        "horarios_tabla": horarios_tabla,
        "fecha_seleccionada": fecha_str,
        "puede_ver_detalle_reservas": tiene_permiso(request.user, 'prestamos'),
        "solicitudes_activas": not ConfiguracionSistema.objects.filter(
            pk=1, solicitudes_prestamo_activas=False
        ).exists(),
    })


@login_required
@transaction.atomic
def crear_prestamo(request):
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'

    if request.method == "POST":
        if ConfiguracionSistema.objects.filter(
            pk=1, solicitudes_prestamo_activas=False
        ).exists():
            msg = "Las solicitudes de préstamo están deshabilitadas temporalmente."
            return JsonResponse({"success": False, "message": msg}, status=403) if is_ajax else redirect("listardispositivos")
        dispositivo_id = request.POST.get("dispositivo_id")
        
        if not dispositivo_id:
            msg = "Dispositivo no especificado."
            return JsonResponse({"success": False, "message": msg}, status=400) if is_ajax else redirect("listardispositivos")

        Usuario.objects.select_for_update().get(pk=request.user.pk)
        dispositivo = get_object_or_404(
            Dispositivo.objects.select_for_update(),
            id=dispositivo_id,
        )

        if dispositivo.estado not in [Dispositivo.ESTADO_DISPONIBLE]:
            msg = f"No es posible solicitar este equipo. Estado actual: {dispositivo.get_estado_display()}."
            if is_ajax:
                return JsonResponse({"success": False, "message": msg}, status=400)
            messages.error(request, msg)
            return redirect("listardispositivos")

        motivo = request.POST.get("motivo", "").strip()
        fecha_uso = request.POST.get("fecha_uso")
        hora_inicio = request.POST.get("hora_inicio")
        hora_entrega = request.POST.get("hora_entrega")

        if not all([motivo, fecha_uso, hora_inicio, hora_entrega]):
            msg = "Todos los campos (motivo, fecha de uso, hora inicio y entrega) son obligatorios."
            if is_ajax:
                return JsonResponse({"success": False, "message": msg}, status=400)
            messages.error(request, msg)
            return redirect("listardispositivos")

        nuevo_prestamo = Prestamo(
            usuario=request.user,
            dispositivo=dispositivo,
            motivo=motivo,
            fecha_uso=fecha_uso,
            hora_inicio=hora_inicio,
            hora_entrega=hora_entrega,
            estado=Prestamo.ESTADO_PENDIENTE
        )

        try:
            nuevo_prestamo.full_clean()
            nuevo_prestamo.save()

            registrar_auditoria(
                request, 
                BitacoraAuditoria.ACCION_CREAR, 
                "Préstamos", 
                nuevo_prestamo.id, 
                f"Solicitud de préstamo enviada para el dispositivo: {dispositivo.nombre_dispositivo}"
            )

            # Generar notificación a administradores
            admins = [
                admin for admin in Usuario.objects.filter(
                    Q(rol="Admin") | Q(is_superuser=True),
                    is_active=True,
                )
                if admin.is_superuser or tiene_permiso(admin, 'prestamos')
            ]
            for admin in admins:
                Notificacion.objects.create(
                    usuario=admin,
                    titulo="Nueva Solicitud de Préstamo",
                    mensaje=f"{request.user.nombre_completo} ha solicitado el equipo '{dispositivo.nombre_dispositivo}' para la fecha {fecha_uso}.",
                    tipo=Notificacion.TIPO_ALERTA
                )

            if is_ajax:
                return JsonResponse({"success": True, "message": "Solicitud enviada exitosamente."})

            messages.success(request, "Solicitud enviada correctamente. Notificación generada para el administrador.")
            return redirect("listardispositivos")

        except ValidationError as e:
            if hasattr(e, 'message_dict'):
                mensajes_limpios = []
                for field, msgs in e.message_dict.items():
                    mensajes_limpios.extend(msgs)
                error_msg = " ".join(mensajes_limpios)
            else:
                error_msg = ", ".join(e.messages)

            if is_ajax:
                return JsonResponse({"success": False, "message": error_msg}, status=400)

            messages.error(request, f"Error al procesar la solicitud: {error_msg}")
            return redirect("listardispositivos")

    return redirect("listardispositivos")


@login_required
@require_POST
@transaction.atomic
def aprobar_prestamo(request, id):
    if not tiene_permiso(request.user, 'prestamos'):
        messages.error(request, "No tienes permiso para aprobar solicitudes.")
        return redirect("solicitudes_prestamos")

    prestamo = get_object_or_404(Prestamo.objects.select_for_update(), id=id)
    Dispositivo.objects.select_for_update().get(pk=prestamo.dispositivo_id)

    if prestamo.estado != Prestamo.ESTADO_PENDIENTE:
        messages.warning(request, f"La solicitud ya ha sido procesada previamente ({prestamo.get_estado_display()}).")
        return redirect("solicitudes_prestamos")

    try:
        prestamo.full_clean()
    except ValidationError as e:
        mensajes = e.message_dict if hasattr(e, 'message_dict') else {}
        error_msg = " ".join(
            mensaje
            for lista in mensajes.values()
            for mensaje in lista
        ) if mensajes else " ".join(e.messages)

        prestamo.motivo_reasignacion = error_msg
        prestamo.save(update_fields=['motivo_reasignacion'])

        Notificacion.objects.create(
            usuario=prestamo.usuario,
            titulo='Solicitud requiere revisión',
            mensaje=f'No se pudo aprobar tu solicitud todavía. {error_msg}',
            tipo=Notificacion.TIPO_ALERTA,
        )
        messages.error(request, f"No se puede aprobar la solicitud: {error_msg}")
        return redirect("solicitudes_prestamos")

    if prestamo.dispositivo.estado in [
        Dispositivo.ESTADO_MANTENIMIENTO,
        Dispositivo.ESTADO_DANADO,
    ]:
        prestamo.motivo_reasignacion = (
            f"El equipo fue marcado como {prestamo.dispositivo.get_estado_display()} "
            "y requiere un reemplazo antes de aprobarse."
        )
        prestamo.save(update_fields=['motivo_reasignacion'])
        Notificacion.objects.create(
            usuario=prestamo.usuario,
            titulo='Solicitud requiere un equipo de reemplazo',
            mensaje=prestamo.motivo_reasignacion,
            tipo=Notificacion.TIPO_ALERTA,
        )
        messages.error(request, "No se puede aprobar: el equipo no está disponible.")
        return redirect("solicitudes_prestamos")

    prestamo.estado = Prestamo.ESTADO_APROBADO
    prestamo.fecha_aprobacion = timezone.now()
    prestamo.motivo_reasignacion = ''
    prestamo.save(update_fields=['estado', 'fecha_aprobacion', 'motivo_reasignacion'])

    registrar_auditoria(
        request, 
        BitacoraAuditoria.ACCION_EDITAR, 
        "Préstamos", 
        prestamo.id, 
        f"Aprobación de préstamo de {prestamo.dispositivo.nombre_dispositivo} para {prestamo.usuario.nombre_completo}"
    )

    Notificacion.objects.create(
        usuario=prestamo.usuario,
        titulo="Préstamo Aprobado",
        mensaje=f"Tu reserva de '{prestamo.dispositivo.nombre_dispositivo}' para el {prestamo.fecha_uso} está aprobada. Puedes coordinar el retiro con la administración.",
        tipo=Notificacion.TIPO_INFO
    )

    messages.success(request, f"Préstamo para '{prestamo.usuario.nombre_completo}' aprobado con éxito.")
    return redirect("solicitudes_prestamos")


@login_required
@require_POST
@transaction.atomic
def rechazar_prestamo(request, id):
    if not tiene_permiso(request.user, 'prestamos'):
        messages.error(request, "No tienes permiso para rechazar solicitudes.")
        return redirect('solicitudes_prestamos')

    prestamo = get_object_or_404(Prestamo.objects.select_for_update(), id=id)

    if prestamo.estado != Prestamo.ESTADO_PENDIENTE:
        messages.warning(request, f"Esta solicitud ya se encontraba en estado {prestamo.get_estado_display()}.")
        return redirect("solicitudes_prestamos")

    prestamo.estado = Prestamo.ESTADO_RECHAZADO
    prestamo.motivo_rechazo = "Solicitud rechazada por el administrador."
    prestamo.motivo_reasignacion = ''
    prestamo.save(update_fields=['estado', 'motivo_rechazo', 'motivo_reasignacion'])

    registrar_auditoria(
        request, 
        BitacoraAuditoria.ACCION_EDITAR, 
        "Préstamos", 
        prestamo.id, 
        f"Rechazo de préstamo de {prestamo.dispositivo.nombre_dispositivo} a {prestamo.usuario.nombre_completo}"
    )

    Notificacion.objects.create(
        usuario=prestamo.usuario,
        titulo="Préstamo Rechazado",
        mensaje=f"Tu solicitud del equipo '{prestamo.dispositivo.nombre_dispositivo}' programada para el {prestamo.fecha_uso} ha sido rechazada.",
        tipo=Notificacion.TIPO_ALERTA
    )

    messages.error(request, f"La solicitud del equipo '{prestamo.dispositivo.nombre_dispositivo}' ha sido rechazada.")
    return redirect('solicitudes_prestamos')


@login_required
@require_POST
@transaction.atomic
def retirar_prestamo(request, id):
    if not tiene_permiso(request.user, 'prestamos'):
        messages.error(request, "No tienes permisos para registrar retiros.")
        return redirect("solicitudes_prestamos")

    prestamo = get_object_or_404(
        Prestamo.objects.select_for_update().select_related('dispositivo', 'usuario'),
        id=id,
    )
    dispositivo = Dispositivo.objects.select_for_update().get(pk=prestamo.dispositivo_id)
    if prestamo.estado != Prestamo.ESTADO_APROBADO:
        messages.warning(request, 'Solo se puede retirar un préstamo aprobado que aún no se ha entregado.')
        return redirect('solicitudes_prestamos')
    if dispositivo.estado != Dispositivo.ESTADO_DISPONIBLE:
        prestamo.motivo_reasignacion = (
            f'El equipo está {dispositivo.get_estado_display()} y no se puede entregar. '
            'Debe asignarse un reemplazo.'
        )
        prestamo.save(update_fields=['motivo_reasignacion'])
        messages.error(request, 'No se puede registrar el retiro: el equipo no está disponible.')
        return redirect('solicitudes_prestamos')

    prestamo.estado = Prestamo.ESTADO_RETIRADO
    prestamo.fecha_retiro = timezone.now()
    prestamo.motivo_reasignacion = ''
    prestamo.save(update_fields=['estado', 'fecha_retiro', 'motivo_reasignacion'])
    dispositivo.estado = Dispositivo.ESTADO_PRESTADO
    dispositivo.save(update_fields=['estado'])
    registrar_auditoria(
        request,
        BitacoraAuditoria.ACCION_EDITAR,
        'Préstamos',
        prestamo.pk,
        f'Retiro de {dispositivo.nombre_dispositivo} registrado para {prestamo.usuario.pk}.',
    )
    Notificacion.objects.create(
        usuario=prestamo.usuario,
        titulo='Retiro registrado',
        mensaje=f"Se registró la entrega de '{dispositivo.nombre_dispositivo}'. Recuerda devolverlo al finalizar.",
        tipo=Notificacion.TIPO_INFO,
    )
    messages.success(request, f'Retiro de {dispositivo.nombre_dispositivo} registrado.')
    return redirect('solicitudes_prestamos')


@login_required
@require_POST
@transaction.atomic
def devolver_prestamo(request, id):
    if not tiene_permiso(request.user, 'prestamos'):
        messages.error(request, "No tienes permisos para registrar devoluciones.")
        return redirect("solicitudes_prestamos")

    prestamo = get_object_or_404(
        Prestamo.objects.select_for_update().select_related('dispositivo', 'usuario'),
        id=id,
    )
    dispositivo = Dispositivo.objects.select_for_update().get(pk=prestamo.dispositivo_id)

    if prestamo.estado != Prestamo.ESTADO_RETIRADO:
        messages.warning(request, "Este equipo no figura como retirado y pendiente de devolución.")
        return redirect("solicitudes_prestamos")

    if request.method == "POST":
        observaciones = request.POST.get("observaciones_devolucion", "").strip()
        estado_dispositivo = request.POST.get("estado_dispositivo", Dispositivo.ESTADO_DISPONIBLE)
        estados_validos = {
            Dispositivo.ESTADO_DISPONIBLE,
            Dispositivo.ESTADO_MANTENIMIENTO,
            Dispositivo.ESTADO_DANADO,
        }
        if estado_dispositivo not in estados_validos:
            messages.error(request, "Selecciona una condición válida para el equipo devuelto.")
            return redirect("solicitudes_prestamos")

        prestamo.estado = Prestamo.ESTADO_DEVUELTO
        prestamo.fecha_devolucion_real = timezone.now()
        prestamo.observaciones_devolucion = observaciones
        prestamo.save(update_fields=[
            'estado', 'fecha_devolucion_real', 'observaciones_devolucion'
        ])

        dispositivo.estado = estado_dispositivo
        dispositivo.save()
        if estado_dispositivo in (
            Dispositivo.ESTADO_MANTENIMIENTO,
            Dispositivo.ESTADO_DANADO,
        ) and not MantenimientoEquipo.objects.filter(
            dispositivo=dispositivo,
            estado__in=[
                MantenimientoEquipo.ESTADO_PENDIENTE,
                MantenimientoEquipo.ESTADO_EN_CURSO,
            ],
        ).exists():
            MantenimientoEquipo.objects.create(
                dispositivo=dispositivo,
                descripcion=observaciones or (
                    'Equipo reportado dañado al devolver el préstamo.'
                    if estado_dispositivo == Dispositivo.ESTADO_DANADO
                    else 'Mantenimiento preventivo registrado al devolver el equipo.'
                ),
                creado_por=request.user,
            )

        registrar_auditoria(
            request, 
            BitacoraAuditoria.ACCION_EDITAR, 
            "Préstamos", 
            prestamo.id, 
            f"Devolución registrada de {dispositivo.nombre_dispositivo}. Nuevo estado equipo: {estado_dispositivo}"
        )

        Notificacion.objects.create(
            usuario=prestamo.usuario,
            titulo="Devolución Confirmada",
            mensaje=f"Se ha completado la devolución del equipo '{dispositivo.nombre_dispositivo}'. ¡Gracias!",
            tipo=Notificacion.TIPO_INFO
        )

        messages.success(request, f"Devolución completada para '{dispositivo.nombre_dispositivo}'.")
        return redirect("solicitudes_prestamos")

    return redirect("solicitudes_prestamos")

# ============================
# --- GESTIÓN SOLICITUDES ----
# ============================

@login_required
def solicitudes_prestamos(request):
    estado = request.GET.get("estado", "todos").strip()
    estados_validos = {
        Prestamo.ESTADO_PENDIENTE,
        Prestamo.ESTADO_APROBADO,
        Prestamo.ESTADO_RETIRADO,
        Prestamo.ESTADO_RECHAZADO,
        Prestamo.ESTADO_DEVUELTO,
    }
    if estado != 'todos' and estado not in estados_validos:
        estado = 'todos'

    puede_gestionar = tiene_permiso(request.user, 'prestamos')
    base_queryset = Prestamo.objects.all() if puede_gestionar else Prestamo.objects.filter(
        usuario=request.user
    )
    conteos_estado = dict(
        base_queryset.values('estado')
        .annotate(total=Count('pk'))
        .values_list('estado', 'total')
    )
    conteos_estado = {
        estado_valido: conteos_estado.get(estado_valido, 0)
        for estado_valido, _ in Prestamo.ESTADO_CHOICES
    }

    vista_todos_oculta = (
        puede_gestionar
        and estado == "todos"
        and request.session.get("ocultar_todos", False)
    )

    if vista_todos_oculta:
        prestamos = Prestamo.objects.none()
    else:
        prestamos = base_queryset.select_related('usuario', 'dispositivo')

        if estado != "todos":
            prestamos = prestamos.filter(estado=estado)

        prestamos = prestamos.order_by("-fecha_solicitud")

    if puede_gestionar:
        for prestamo in prestamos:
            if prestamo.estado in [
                Prestamo.ESTADO_PENDIENTE,
                Prestamo.ESTADO_APROBADO,
                Prestamo.ESTADO_RECHAZADO,
            ]:
                prestamo.reemplazos_disponibles = reemplazos_disponibles(prestamo)

    return render(request, "appOne/solicitudes.html", {
        "prestamos": prestamos,
        "estado_actual": estado,
        "conteos_estado": conteos_estado,
        "total_solicitudes": sum(conteos_estado.values()),
        "puede_gestionar_prestamos": puede_gestionar,
        "vista_todos_oculta": vista_todos_oculta,
    })


@login_required
@require_POST
@transaction.atomic
def reemplazar_prestamo(request, id):
    if not tiene_permiso(request.user, 'prestamos'):
        messages.error(request, "No tienes permiso para reemplazar equipos.")
        return redirect("solicitudes_prestamos")

    prestamo = get_object_or_404(Prestamo.objects.select_for_update(), id=id)
    reemplazo_id = request.POST.get("reemplazo_id")
    if request.POST.get('confirmar_compatibilidad') != 'on':
        messages.error(request, 'Confirma que el equipo elegido es compatible con la solicitud de préstamo.')
        return redirect('solicitudes_prestamos')

    if prestamo.estado not in [
        Prestamo.ESTADO_PENDIENTE,
        Prestamo.ESTADO_APROBADO,
        Prestamo.ESTADO_RECHAZADO,
    ]:
        messages.warning(request, "Solo se puede reemplazar una solicitud pendiente, aprobada o rechazada.")
        return redirect("solicitudes_prestamos")

    reemplazo = get_object_or_404(
        Dispositivo.objects.select_for_update(),
        id=reemplazo_id,
    ) if reemplazo_id else None
    if not reemplazo or reemplazo.estado != Dispositivo.ESTADO_DISPONIBLE:
        messages.error(request, "El equipo seleccionado no está disponible.")
        return redirect("solicitudes_prestamos")

    if reemplazo not in reemplazos_disponibles(prestamo):
        messages.error(request, "El equipo seleccionado tiene un conflicto de horario.")
        return redirect("solicitudes_prestamos")

    equipo_anterior = prestamo.dispositivo
    prestamo.dispositivo = reemplazo
    if prestamo.estado == Prestamo.ESTADO_RECHAZADO:
        prestamo.estado = Prestamo.ESTADO_PENDIENTE
    prestamo.motivo_rechazo = ''
    prestamo.motivo_reasignacion = ''
    prestamo.save(update_fields=[
        'dispositivo', 'estado', 'motivo_rechazo', 'motivo_reasignacion'
    ])

    registrar_auditoria(
        request,
        BitacoraAuditoria.ACCION_EDITAR,
        "Préstamos",
        prestamo.id,
        f"Equipo reemplazado de {equipo_anterior.nombre_dispositivo} por {reemplazo.nombre_dispositivo}.",
    )
    fecha_reserva = prestamo.fecha_uso.strftime('%d/%m/%Y')
    estado_reserva = prestamo.get_estado_display()
    Notificacion.objects.create(
        usuario=prestamo.usuario,
        titulo="Reserva con equipo reemplazado",
        mensaje=(
            f"Tu reserva del {fecha_reserva} fue transferida del equipo "
            f"'{equipo_anterior.nombre_dispositivo}' al equipo '{reemplazo.nombre_dispositivo}'. "
            f"Tu solicitud conserva el estado '{estado_reserva}' y el mismo horario."
        ),
        tipo=Notificacion.TIPO_INFO,
    )

    administradores = Usuario.objects.filter(
        Q(rol='Admin') | Q(is_superuser=True),
        is_active=True,
    ).exclude(pk=request.user.pk).distinct()
    administradores = [
        admin for admin in administradores
        if admin.is_superuser or tiene_permiso(admin, 'prestamos')
    ]
    for admin in administradores:
        Notificacion.objects.create(
            usuario=admin,
            titulo="Reemplazo de equipo completado",
            mensaje=(
                f"{request.user.nombre_completo} reemplazó el equipo "
                f"'{equipo_anterior.nombre_dispositivo}' por '{reemplazo.nombre_dispositivo}' "
                f"en la solicitud #{prestamo.pk} de {prestamo.usuario.nombre_completo} "
                f"({fecha_reserva}). Estado conservado: {estado_reserva}."
            ),
            tipo=Notificacion.TIPO_INFO,
        )
    messages.success(request, f"Reserva reemplazada por '{reemplazo.nombre_dispositivo}'.")
    return redirect("solicitudes_prestamos")


@login_required
@require_POST
def eliminar_historial_prestamos(request):
    if not tiene_permiso(request.user, 'prestamos'):
        messages.error(request, "No tienes permisos para cambiar la vista general.")
        return redirect('solicitudes_prestamos')
    request.session["ocultar_todos"] = True
    messages.success(request, "Vista despejada correctamente.")

    return redirect(_safe_return_url(request))


@login_required
@require_POST
def restaurar_historial_todos(request):
    if "ocultar_todos" in request.session:
        del request.session["ocultar_todos"]
        messages.info(request, "Historial restaurado en la vista.")
    return redirect(_safe_return_url(request))


def _safe_return_url(request):
    referer = request.META.get("HTTP_REFERER")
    if referer and url_has_allowed_host_and_scheme(
        referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return referer
    return reverse("solicitudes_prestamos")


@login_required
def pase_retiro_qr(request, token):
    """Muestra el QR al titular y permite al personal autorizado validar el retiro."""
    prestamo = get_object_or_404(
        Prestamo.objects.select_related('usuario', 'dispositivo'),
        qr_token=token,
    )
    puede_gestionar = tiene_permiso(request.user, 'prestamos')
    if request.user.pk != prestamo.usuario_id and not puede_gestionar:
        messages.error(request, 'No tienes permiso para consultar este pase de retiro.')
        return redirect('solicitudes_prestamos')

    return render(request, 'appOne/pase_retiro_qr.html', {
        'prestamo': prestamo,
        'puede_gestionar_prestamos': puede_gestionar,
        'qr_url': request.build_absolute_uri(),
    })
