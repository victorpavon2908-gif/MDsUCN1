import json
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count

from appOne.models import Usuario, Dispositivo, Prestamo, BitacoraAuditoria
from .utils import tendencia_prestamos_ultimas_12_semanas, tiene_permiso


@login_required
def reportes(request):
    if not tiene_permiso(request.user, 'reportes'):
        messages.error(request, "No tienes permisos para visualizar reportes consolidados.")
        return redirect('dashboardinicio')

    # 1. KPIs Generales
    total_dispositivos = Dispositivo.objects.count()
    total_usuarios = Usuario.objects.filter(is_active=True).count()
    total_prestamos = Prestamo.objects.count()
    dispositivos_disponibles = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_DISPONIBLE).count()
    dispositivos_mantenimiento = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_MANTENIMIENTO).count()
    dispositivos_danados = Dispositivo.objects.filter(estado=Dispositivo.ESTADO_DANADO).count()
    prestamos_pendientes = Prestamo.objects.filter(estado=Prestamo.ESTADO_PENDIENTE).count()

    # 2. Distribución de Préstamos por Estado
    estados_qs = Prestamo.objects.values('estado').annotate(total=Count('id'))
    estados_labels = [
        dict(Prestamo.ESTADO_CHOICES).get(e['estado'], e['estado'].capitalize())
        for e in estados_qs
    ]
    estados_data = [e['total'] for e in estados_qs]

    # 3. Tendencia de Préstamos (Últimos 7 Días)
    dias, prestamos_por_dia = tendencia_prestamos_ultimas_12_semanas(Prestamo.objects.all())

    # 4. Top 5 Dispositivos más Solicitados
    dispositivos_qs = (
        Prestamo.objects.values('dispositivo__nombre_dispositivo')
        .annotate(total=Count('id'))
        .order_by('-total')[:5]
    )
    dispositivos_labels = [d['dispositivo__nombre_dispositivo'] for d in dispositivos_qs]
    dispositivos_data = [d['total'] for d in dispositivos_qs]

    # 5. Bitácora de Auditoría
    logs = (
        BitacoraAuditoria.objects.select_related('usuario')
        .order_by('-fecha_hora')[:25]
    )

    context = {
        'total_dispositivos': total_dispositivos,
        'total_usuarios': total_usuarios,
        'total_prestamos': total_prestamos,
        'dispositivos_disponibles': dispositivos_disponibles,
        'dispositivos_mantenimiento': dispositivos_mantenimiento,
        'dispositivos_danados': dispositivos_danados,
        'prestamos_pendientes': prestamos_pendientes,
        'estados_labels': estados_labels,
        'estados_data': estados_data,
        'dias': dias,
        'prestamos_por_dia': prestamos_por_dia,
        'dispositivos_labels': dispositivos_labels,
        'dispositivos_data': dispositivos_data,
        'estados_labels_json': json.dumps(estados_labels, ensure_ascii=False),
        'estados_data_json': json.dumps(estados_data),
        'dias_json': json.dumps(dias, ensure_ascii=False),
        'prestamos_por_dia_json': json.dumps(prestamos_por_dia),
        'dispositivos_labels_json': json.dumps(dispositivos_labels, ensure_ascii=False),
        'dispositivos_data_json': json.dumps(dispositivos_data),
        'logs': logs,
    }

    return render(request, 'appOne/reportes.html', context)