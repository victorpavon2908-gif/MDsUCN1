from datetime import datetime, timedelta
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from appOne.models import Actividad, Prestamo
from .utils import tiene_permiso


@login_required
def calendario_reservas(request):
    return redirect('dashboardinicio')


@login_required
def api_reservas_eventos(request):
    """Cada préstamo aparece el día de uso solicitado, no el día de creación."""
    inicio_rango_raw = request.GET.get('start')
    fin_rango_raw = request.GET.get('end')
    inicio_rango = fin_rango = None
    if inicio_rango_raw or fin_rango_raw:
        if not inicio_rango_raw or not fin_rango_raw:
            return JsonResponse({'error': 'El rango requiere inicio y fin.'}, status=400)
        inicio_rango = parse_datetime(inicio_rango_raw)
        fin_rango = parse_datetime(fin_rango_raw)
        if not inicio_rango or not fin_rango:
            return JsonResponse({'error': 'El rango de fechas no es válido.'}, status=400)
        zona = timezone.get_current_timezone()
        if timezone.is_naive(inicio_rango):
            inicio_rango = timezone.make_aware(inicio_rango, zona)
        if timezone.is_naive(fin_rango):
            fin_rango = timezone.make_aware(fin_rango, zona)
        if fin_rango <= inicio_rango:
            return JsonResponse({'error': 'El fin debe ser posterior al inicio.'}, status=400)

    admin = tiene_permiso(request.user, 'prestamos')
    prestamos = Prestamo.objects.select_related('dispositivo', 'usuario')
    if not admin:
        prestamos = prestamos.filter(usuario=request.user)
    if inicio_rango:
        fecha_inicio = timezone.localtime(inicio_rango).date()
        fecha_fin = timezone.localtime(fin_rango - timedelta(microseconds=1)).date()
        prestamos = prestamos.filter(
            fecha_uso__gte=fecha_inicio,
            fecha_uso__lte=fecha_fin,
        )

    colores = {
        'pendiente': '#ed8b16',
        'aprobado': '#15945a',
        'retirado': '#2563eb',
        'rechazado': '#dc3545',
        'devuelto': '#667085',
    }
    eventos = []
    for p in prestamos.order_by('fecha_uso', 'hora_inicio', 'id'):
        if not p.fecha_uso:
            continue
        inicio = datetime.combine(p.fecha_uso, p.hora_inicio)
        fin = datetime.combine(p.fecha_uso, p.hora_entrega)
        nombre = p.usuario.nombre_completo or p.usuario.username
        props = {
            'estado': p.get_estado_display(),
            'estado_codigo': p.estado,
            'dispositivo': p.dispositivo.nombre_dispositivo,
            'codigo_inventario': p.dispositivo.codigo_inventario,
            'marca': p.dispositivo.marca,
            'fecha_uso': p.fecha_uso.strftime('%d/%m/%Y'),
            'hora_inicio': p.hora_inicio.strftime('%H:%M'),
            'hora_entrega': p.hora_entrega.strftime('%H:%M'),
            'motivo': p.motivo,
            'fecha_solicitud': timezone.localtime(p.fecha_solicitud).strftime('%d/%m/%Y %H:%M') if p.fecha_solicitud else '',
            'fecha_aprobacion': timezone.localtime(p.fecha_aprobacion).strftime('%d/%m/%Y %H:%M') if p.fecha_aprobacion else '',
            'fecha_retiro': timezone.localtime(p.fecha_retiro).strftime('%d/%m/%Y %H:%M') if p.fecha_retiro else '',
            'fecha_devolucion_real': timezone.localtime(p.fecha_devolucion_real).strftime('%d/%m/%Y %H:%M') if p.fecha_devolucion_real else '',
            'observaciones_devolucion': p.observaciones_devolucion or '',
        }
        if admin:
            props['usuario'] = nombre
            props['correo'] = p.usuario.correo_institucional
            props['codigo_usuario'] = p.usuario.codigo
        else:
            props['usuario'] = 'Mi solicitud'

        eventos.append({
            'id': p.pk,
            'title': f"{p.dispositivo.nombre_dispositivo} · {p.get_estado_display()}",
            'start': inicio.isoformat(),
            'end': fin.isoformat(),
            'backgroundColor': colores.get(p.estado, '#1874c8'),
            'borderColor': colores.get(p.estado, '#1874c8'),
            'extendedProps': props,
        })

    colores_actividad = {'interna': '#059669', 'externa': '#2563eb'}
    actividades = Actividad.objects.prefetch_related('equipos').order_by('inicio')
    if inicio_rango:
        actividades = actividades.filter(
            inicio__lt=fin_rango,
            fin__gt=inicio_rango,
        )
    for actividad in actividades:
        color = colores_actividad.get(actividad.tipo, '#667085')
        eventos.append({
            'id': f'actividad-{actividad.pk}',
            'title': f'Actividad: {actividad.titulo}',
            'start': timezone.localtime(actividad.inicio).isoformat(),
            'end': timezone.localtime(actividad.fin).isoformat(),
            'backgroundColor': color,
            'borderColor': color,
            'extendedProps': {
                'tipo': actividad.get_tipo_display(),
                'lugar': actividad.lugar,
                'responsable': actividad.responsable,
                'estado': actividad.get_estado_display(),
                'descripcion': actividad.descripcion,
                'equipos': [equipo.nombre_dispositivo for equipo in actividad.equipos.all()],
            },
        })
    return JsonResponse(eventos, safe=False)
