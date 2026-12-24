from datetime import datetime

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from appOne.disponibilidad import actividades_en_rango, prestamos_en_rango
from appOne.models import (
    Dispositivo,
    EquipoRetiradoActividad,
    MantenimientoEquipo,
    Notificacion,
    Prestamo,
    Usuario,
)


def reemplazos_disponibles(prestamo):
    """Devuelve equipos disponibles sin conflictos con préstamos o actividades."""
    candidatos = Dispositivo.objects.filter(
        estado=Dispositivo.ESTADO_DISPONIBLE,
    ).exclude(
        mantenimientos__estado__in=[
            MantenimientoEquipo.ESTADO_PENDIENTE,
            MantenimientoEquipo.ESTADO_EN_CURSO,
        ]
    ).exclude(pk=prestamo.dispositivo_id).order_by(
        'nombre_dispositivo', 'codigo_inventario'
    ).distinct()
    zona = timezone.get_current_timezone()
    inicio = timezone.make_aware(
        datetime.combine(prestamo.fecha_uso, prestamo.hora_inicio),
        zona,
    )
    fin = timezone.make_aware(
        datetime.combine(prestamo.fecha_uso, prestamo.hora_entrega),
        zona,
    )

    disponibles = []
    for dispositivo in candidatos:
        if prestamos_en_rango([dispositivo.pk], inicio, fin).exclude(
            pk=prestamo.pk
        ).exists():
            continue
        if actividades_en_rango([dispositivo.pk], inicio, fin).exists():
            continue
        disponibles.append(dispositivo)
    return disponibles


def reemplazos_disponibles_actividad(reasignacion):
    """Devuelve equipos que pueden cubrir el intervalo de una actividad."""
    actividad = reasignacion.actividad
    asignados = actividad.equipos.values_list('pk', flat=True)
    candidatos = Dispositivo.objects.filter(
        estado=Dispositivo.ESTADO_DISPONIBLE,
    ).exclude(
        mantenimientos__estado__in=[
            MantenimientoEquipo.ESTADO_PENDIENTE,
            MantenimientoEquipo.ESTADO_EN_CURSO,
        ]
    ).exclude(
        Q(pk__in=asignados)
    ).order_by('nombre_dispositivo', 'codigo_inventario').distinct()

    disponibles = []
    for dispositivo in candidatos:
        if actividades_en_rango(
            [dispositivo.pk],
            actividad.inicio,
            actividad.fin,
            excluir_actividad=actividad.pk,
        ).exists():
            continue
        if prestamos_en_rango(
            [dispositivo.pk],
            actividad.inicio,
            actividad.fin,
        ).exists():
            continue
        disponibles.append(dispositivo)
    return disponibles


@transaction.atomic
def marcar_reservas_para_reasignacion(dispositivo, motivo):
    """Conserva las solicitudes futuras y señala que necesitan otro equipo."""
    reservas = Prestamo.objects.select_for_update().select_related('usuario').filter(
        dispositivo=dispositivo,
        estado__in=[Prestamo.ESTADO_PENDIENTE, Prestamo.ESTADO_APROBADO],
        fecha_uso__gte=timezone.localdate(),
    )

    administradores = _administradores_con_permiso('prestamos')
    for reserva in reservas:
        if reserva.motivo_reasignacion == motivo:
            continue
        reserva.motivo_reasignacion = motivo
        reserva.save(update_fields=['motivo_reasignacion'])
        fecha = reserva.fecha_uso.strftime('%d/%m/%Y')
        Notificacion.objects.create(
            usuario=reserva.usuario,
            titulo='Equipo requiere sustitución',
            mensaje=(
                f"El equipo '{dispositivo.nombre_dispositivo}' para tu solicitud del "
                f"{fecha} dejó de estar disponible. Tu solicitud conserva su estado y horario. "
                "Un administrador debe asignar un equipo de reemplazo; no necesitas volver a solicitarlo."
            ),
            tipo=Notificacion.TIPO_ALERTA,
        )
        for administrador in administradores:
            Notificacion.objects.create(
                usuario=administrador,
                titulo='Préstamo requiere reemplazo de equipo',
                mensaje=(
                    f"La solicitud #{reserva.pk} de {reserva.usuario.nombre_completo} "
                    f"para el {fecha} está en estado '{reserva.get_estado_display()}'. "
                    f"El equipo '{dispositivo.nombre_dispositivo}' fue marcado como no disponible. "
                    "Revisa la solicitud y asigna un equipo compatible."
                ),
                tipo=Notificacion.TIPO_URGENTE,
            )
    return reservas.count()


@transaction.atomic
def restaurar_reservas_dispositivo(dispositivo):
    reservas = Prestamo.objects.select_for_update().select_related('usuario').filter(
        dispositivo=dispositivo,
        estado__in=[Prestamo.ESTADO_PENDIENTE, Prestamo.ESTADO_APROBADO],
        fecha_uso__gte=timezone.localdate(),
    ).exclude(motivo_reasignacion='')
    for reserva in reservas:
        reserva.motivo_reasignacion = ''
        reserva.save(update_fields=['motivo_reasignacion'])
        Notificacion.objects.create(
            usuario=reserva.usuario,
            titulo='Equipo nuevamente disponible',
            mensaje=(
                f"El equipo '{dispositivo.nombre_dispositivo}' volvió a estar disponible. "
                "Tu solicitud conserva su estado y horario."
            ),
            tipo=Notificacion.TIPO_INFO,
        )
    return reservas.count()


@transaction.atomic
def retirar_equipos_de_actividades(dispositivo, motivo):
    """Retira el equipo y crea una tarea de reasignación para cada actividad afectada."""
    ahora = timezone.now()
    actividades = list(
        dispositivo.actividades.select_for_update().filter(
            estado__in=('planificada', 'en_curso'),
            fin__gte=ahora,
        ).distinct()
    )
    administradores = [
        usuario for usuario in Usuario.objects.filter(
            Q(rol='Admin') | Q(is_superuser=True),
            is_active=True,
        )
        if usuario.is_superuser or _puede_gestionar_actividades(usuario)
    ]

    for actividad in actividades:
        EquipoRetiradoActividad.objects.get_or_create(
            actividad=actividad,
            equipo_retirado=dispositivo,
            defaults={'motivo': motivo},
        )
        actividad.equipos.remove(dispositivo)

        for administrador in administradores:
            Notificacion.objects.create(
                usuario=administrador,
                titulo='Equipo requiere sustitución en una actividad',
                mensaje=(
                    f"El equipo '{dispositivo.nombre_dispositivo}' fue retirado de "
                    f"'{actividad.titulo}'. Motivo: {motivo}"
                ),
                tipo=Notificacion.TIPO_URGENTE,
            )

        from appOne.models import BitacoraAuditoria

        BitacoraAuditoria.objects.create(
            accion=BitacoraAuditoria.ACCION_EDITAR,
            tabla_afectada='Actividades',
            registro_id=actividad.pk,
            detalles=(
                f"{motivo}. Equipo pendiente de reasignación: "
                f"{dispositivo.nombre_dispositivo}. Actividad: {actividad.titulo}"
            ),
        )

    return len(actividades)



def _administradores_con_permiso(permiso):
    """Administradores activos autorizados para gestionar el módulo indicado."""
    from appOne.views.utils import tiene_permiso

    candidatos = Usuario.objects.filter(
        Q(rol='Admin') | Q(is_superuser=True),
        is_active=True,
    ).distinct()
    return [
        usuario for usuario in candidatos
        if usuario.is_superuser or tiene_permiso(usuario, permiso)
    ]

def _puede_gestionar_actividades(usuario):
    from appOne.views.utils import tiene_permiso

    return tiene_permiso(usuario, 'actividades')
