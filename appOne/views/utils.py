from datetime import timedelta

from django.utils import timezone

from appOne.models import BitacoraAuditoria
from appOne.permissions import tiene_permiso
# ============================
#     HELPERS DE UTILIDAD
# ============================

def tendencia_prestamos_ultimas_12_semanas(prestamos, hoy=None):
    hoy = hoy or timezone.localdate()
    primer_dia = hoy - timedelta(days=83)
    totales = [0] * 12

    fechas = prestamos.filter(
        fecha_uso__gte=primer_dia,
        fecha_uso__lte=hoy,
    ).values_list('fecha_uso', flat=True)

    for fecha in fechas:
        semana = (fecha - primer_dia).days // 7
        totales[semana] += 1

    dias = []
    for semana in range(12):
        fecha = primer_dia + timedelta(days=semana * 7)
        dias.append(f'{fecha.day}/{fecha.month}')

    return dias, totales


def registrar_auditoria(request, accion, tabla_afectada, registro_id=None, detalles=None):
    """Registra una acción realizada por el usuario en la bitácora de auditoría."""
    ip = request.META.get('HTTP_X_FORWARDED_FOR')
    if ip:
        ip = ip.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')

    user = request.user if request.user.is_authenticated else None

    BitacoraAuditoria.objects.create(
        usuario=user,
        accion=accion,
        tabla_afectada=tabla_afectada,
        registro_id=registro_id,
        detalles=detalles,
        ip_origen=ip
    )
