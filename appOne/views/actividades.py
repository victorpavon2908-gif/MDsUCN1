from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from appOne.models import (
    Actividad,
    BitacoraAuditoria,
    ConfiguracionSistema,
    Dispositivo,
    EquipoRetiradoActividad,
    MantenimientoEquipo,
    Notificacion,
)
from appOne.disponibilidad import actividades_en_rango, prestamos_en_rango
from appOne.reservas_seguras import reemplazos_disponibles, reemplazos_disponibles_actividad
from .utils import registrar_auditoria, tiene_permiso


class ActividadForm(forms.ModelForm):
    class Meta:
        model = Actividad
        fields = ['titulo', 'descripcion', 'tipo', 'lugar', 'responsable', 'inicio', 'fin', 'estado', 'equipos']
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
            'inicio': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
            'fin': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
            'equipos': forms.SelectMultiple(attrs={'size': '5'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['inicio'].input_formats = ['%Y-%m-%dT%H:%M']
        self.fields['fin'].input_formats = ['%Y-%m-%dT%H:%M']
        self.fields['equipos'].queryset = Dispositivo.objects.exclude(
            estado__in=['mantenimiento', 'danado']
        ).exclude(
            mantenimientos__estado__in=[
                MantenimientoEquipo.ESTADO_PENDIENTE,
                MantenimientoEquipo.ESTADO_EN_CURSO,
            ]
        ).order_by('nombre_dispositivo')
        for field in self.fields.values():
            field.widget.attrs['class'] = 'actividad-input'

    def clean(self):
        cleaned_data = super().clean()
        equipos = cleaned_data.get('equipos')
        inicio = cleaned_data.get('inicio')
        fin = cleaned_data.get('fin')

        if equipos and inicio and fin:
            equipos_invalidos = [d for d in equipos if d.estado in ('mantenimiento', 'danado')]
            if equipos_invalidos:
                nombres = ', '.join(d.nombre_dispositivo for d in equipos_invalidos)
                raise ValidationError(
                    f"Los equipos seleccionados no están disponibles: {nombres}. "
                    "Elige equipos disponibles o actualiza su estado."
                )

            ids = [d.pk for d in equipos]
            actividad_conflictiva = actividades_en_rango(
                ids,
                inicio,
                fin,
                excluir_actividad=self.instance.pk,
            ).first()
            if actividad_conflictiva:
                self.add_error(
                    'equipos',
                    f"El equipo ya está asignado a la actividad "
                    f"«{actividad_conflictiva.titulo}» en ese horario."
                )


        return cleaned_data


def _equipos_nuevos_confirmados(form, actividad, request):
    if not actividad:
        return 0
    equipos_originales = set(
        actividad.equipos.values_list('pk', flat=True)
    )
    equipos_seleccionados = {
        equipo.pk for equipo in form.cleaned_data.get('equipos', [])
    }
    nuevos = len(equipos_seleccionados - equipos_originales)
    pendientes = actividad.equipos_por_reasignar.count()
    if nuevos and pendientes and request.POST.get(
        'confirmar_compatibilidad_reasignacion'
    ) != 'on':
        form.add_error(
            'equipos',
            'Confirma que el nuevo equipo es compatible antes de usarlo como reemplazo.',
        )
        return 0
    return min(nuevos, pendientes)


@login_required
def actividades(request):
    puede_editar = tiene_permiso(request.user, 'actividades')
    actividad_editar = None
    if request.GET.get('editar') and puede_editar:
        actividad_editar = get_object_or_404(Actividad, pk=request.GET['editar'])
    form = ActividadForm(instance=actividad_editar)

    if request.method == 'POST':
        if not puede_editar:
            messages.error(request, 'No tienes permiso para administrar actividades.')
            return redirect('actividades')
        pk = request.POST.get('actividad_id')
        if not pk and ConfiguracionSistema.objects.filter(
            pk=1, actividades_activas=False
        ).exists():
            messages.error(request, 'La programación de actividades está deshabilitada temporalmente.')
            return redirect('actividades')
        objeto = get_object_or_404(Actividad, pk=pk) if pk else None
        form = ActividadForm(request.POST, instance=objeto)
        if form.is_valid():
            reemplazos_confirmados = _equipos_nuevos_confirmados(
                form, objeto, request
            )
        if form.is_valid() and not form.errors:
            equipos_seleccionados = list(form.cleaned_data['equipos'])
            ids_seleccionados = [equipo.pk for equipo in equipos_seleccionados]
            conflictos = list(prestamos_en_rango(
                ids_seleccionados, form.cleaned_data['inicio'], form.cleaned_data['fin']
            ).select_related('usuario', 'dispositivo').order_by('fecha_uso', 'hora_inicio'))
            alternativas = {}
            if conflictos:
                for prestamo in conflictos:
                    opciones = []
                    for candidato in reemplazos_disponibles(prestamo):
                        if candidato.pk in ids_seleccionados:
                            continue
                        if actividades_en_rango(
                            [candidato.pk], form.cleaned_data['inicio'],
                            form.cleaned_data['fin'], excluir_actividad=objeto.pk if objeto else None
                        ).exists():
                            continue
                        opciones.append(candidato)
                    alternativas[prestamo.pk] = opciones
                if request.POST.get('confirmar_reasignacion_prestamos') != '1':
                    return render(request, 'appOne/actividades.html', {
                        'actividades': Actividad.objects.prefetch_related('equipos', 'equipos_por_reasignar').all(),
                        'form': form, 'editar': objeto, 'puede_editar': puede_editar,
                        'tipo_actual': request.GET.get('tipo', ''),
                        'pendientes_reasignacion': [],
                        'prestamos_a_reasignar': conflictos,
                        'alternativas_prestamos': alternativas,\n                        'prestamos_reasignacion_ui': [(p, alternativas[p.pk]) for p in conflictos],
                        'datos_actividad_pendientes': request.POST,
                    })
                faltantes = [
                    prestamo for prestamo in conflictos
                    if not request.POST.get(f'reemplazo_prestamo_{prestamo.pk}')
                ]
                if faltantes:
                    messages.error(request, 'Selecciona un equipo alternativo para cada préstamo afectado.')
                    return render(request, 'appOne/actividades.html', {
                        'actividades': Actividad.objects.prefetch_related('equipos', 'equipos_por_reasignar').all(),
                        'form': form, 'editar': objeto, 'puede_editar': puede_editar,
                        'tipo_actual': request.GET.get('tipo', ''),
                        'pendientes_reasignacion': [],
                        'prestamos_a_reasignar': conflictos,
                        'alternativas_prestamos': alternativas,
                        'datos_actividad_pendientes': request.POST,
                    })
            equipo_ids = [equipo.pk for equipo in form.cleaned_data['equipos']]
            with transaction.atomic():
                list(
                    Dispositivo.objects.select_for_update()
                    .filter(pk__in=equipo_ids)
                    .order_by('pk')
                )
                if conflictos:
                    reemplazos_elegidos = [
                        request.POST.get(f'reemplazo_prestamo_{prestamo.pk}')
                        for prestamo in conflictos
                    ]
                    if len(reemplazos_elegidos) != len(set(reemplazos_elegidos)):
                        messages.error(request, 'Cada préstamo debe recibir un equipo alternativo diferente.')
                        return redirect('actividades')
                    for prestamo in conflictos:
                        prestamo = type(prestamo).objects.select_for_update().select_related('usuario', 'dispositivo').get(pk=prestamo.pk)
                        nuevo_id = request.POST.get(f'reemplazo_prestamo_{prestamo.pk}')
                        nuevo_equipo = Dispositivo.objects.select_for_update().get(pk=nuevo_id)
                        if nuevo_equipo not in reemplazos_disponibles(prestamo) or nuevo_equipo.pk in equipo_ids:
                            messages.error(request, f'El reemplazo seleccionado para la solicitud #{prestamo.pk} ya no está disponible.')
                            return redirect('actividades')
                        if actividades_en_rango(
                            [nuevo_equipo.pk], form.cleaned_data['inicio'],
                            form.cleaned_data['fin'], excluir_actividad=objeto.pk if objeto else None
                        ).exists():
                            messages.error(request, 'Uno de los equipos alternativos tiene conflicto con la actividad.')
                            return redirect('actividades')
                        anterior = prestamo.dispositivo
                        prestamo.dispositivo = nuevo_equipo
                        prestamo.save(update_fields=['dispositivo'])
                        Notificacion.objects.create(
                            usuario=prestamo.usuario,
                            titulo='Equipo reasignado por actividad universitaria',
                            mensaje=(
                                f'Por una actividad institucional, tu préstamo del '
                                f'{prestamo.fecha_uso:%d/%m/%Y} de {prestamo.hora_inicio:%H:%M} '
                                f'a {prestamo.hora_entrega:%H:%M} cambió de '
                                f'{anterior.nombre_dispositivo} a {nuevo_equipo.nombre_dispositivo}. '
                                'Se conserva tu fecha, horario, estado y pase QR.'
                            ),
                            tipo=Notificacion.TIPO_INFO,
                        )
                        registrar_auditoria(
                            request, BitacoraAuditoria.ACCION_EDITAR, 'Préstamos',
                            prestamo.pk,
                            f'Reasignado por prioridad institucional: {anterior.nombre_dispositivo} -> {nuevo_equipo.nombre_dispositivo}.'
                        )
                if objeto:
                    Actividad.objects.select_for_update().get(pk=objeto.pk)
                form = ActividadForm(request.POST, instance=objeto)
                if form.is_valid():
                    reemplazos_confirmados = _equipos_nuevos_confirmados(
                        form, objeto, request
                    )
                if form.is_valid() and not form.errors:
                    actividad = form.save(commit=False)
                    if not actividad.creado_por_id:
                        actividad.creado_por = request.user
                    actividad.save()
                    form.save_m2m()
                    if reemplazos_confirmados:
                        pendientes = EquipoRetiradoActividad.objects.select_for_update().filter(
                            actividad=actividad
                        ).order_by('pk')[:reemplazos_confirmados]
                        for pendiente in pendientes:
                            pendiente.delete()
                    if actividad.estado in ('finalizada', 'cancelada'):
                        actividad.equipos_por_reasignar.all().delete()
                    registrar_auditoria(
                        request, 'EDITAR' if objeto else 'CREAR',
                        'Actividad',
                        actividad.pk,
                        (
                            f'{actividad.titulo}. Equipos reasignados: '
                            f'{reemplazos_confirmados}.'
                            if reemplazos_confirmados
                            else actividad.titulo
                        ),
                    )
                    messages.success(request, 'Actividad guardada correctamente.')
                    return redirect('actividades')

    tipo = request.GET.get('tipo', '')
    registros = Actividad.objects.prefetch_related(
        'equipos', 'equipos_por_reasignar'
    ).all()
    if tipo in ('interna', 'externa'):
        registros = registros.filter(tipo=tipo)
    pendientes_reasignacion = []
    if puede_editar:
        pendientes_reasignacion = [
            (registro, reemplazos_disponibles_actividad(registro))
            for registro in EquipoRetiradoActividad.objects.select_related(
                'actividad', 'equipo_retirado'
            ).filter(
                actividad__estado__in=('planificada', 'en_curso'),
                actividad__fin__gte=timezone.now(),
            )
        ]
    return render(request, 'appOne/actividades.html', {
        'actividades': registros, 'form': form, 'editar': actividad_editar,
        'puede_editar': puede_editar, 'tipo_actual': tipo,
        'pendientes_reasignacion': pendientes_reasignacion,
    })


@login_required
@require_POST
@transaction.atomic
def reemplazar_equipo_actividad(request, pk):
    if not tiene_permiso(request.user, 'actividades'):
        messages.error(request, 'No tienes permiso para reasignar equipos de actividades.')
        return redirect('actividades')
    if request.POST.get('confirmar_compatibilidad') != 'on':
        messages.error(request, 'Confirma que el equipo elegido es compatible con la actividad.')
        return redirect('actividades')

    reasignacion = get_object_or_404(
        EquipoRetiradoActividad.objects.select_for_update().select_related(
            'actividad', 'equipo_retirado'
        ),
        pk=pk,
    )
    equipo_id = request.POST.get('equipo_id')
    if not equipo_id:
        messages.error(request, 'Selecciona un equipo disponible.')
        return redirect('actividades')

    equipo = get_object_or_404(
        Dispositivo.objects.select_for_update(),
        pk=equipo_id,
    )
    actividad = Actividad.objects.select_for_update().get(
        pk=reasignacion.actividad_id
    )
    if (
        actividad.estado not in ('planificada', 'en_curso')
        or actividad.fin < timezone.now()
    ):
        messages.error(request, 'Esta actividad ya no requiere una reasignación.')
        return redirect('actividades')
    if equipo not in reemplazos_disponibles_actividad(reasignacion):
        messages.error(
            request,
            'El equipo seleccionado no está disponible o tiene un conflicto de horario.',
        )
        return redirect('actividades')
    equipo_anterior = reasignacion.equipo_retirado
    actividad.equipos.add(equipo)
    reasignacion.delete()
    registrar_auditoria(
        request,
        BitacoraAuditoria.ACCION_EDITAR,
        'Actividades',
        actividad.pk,
        f'Equipo {equipo_anterior.codigo_inventario} reemplazado por '
        f'{equipo.codigo_inventario} en {actividad.titulo}.',
    )
    if actividad.creado_por_id:
        Notificacion.objects.create(
            usuario=actividad.creado_por,
            titulo='Equipo reasignado a una actividad',
            mensaje=(
                f"El equipo '{equipo.nombre_dispositivo}' fue asignado a "
                f"'{actividad.titulo}' en lugar de '{equipo_anterior.nombre_dispositivo}'."
            ),
            tipo=Notificacion.TIPO_INFO,
        )
    messages.success(request, f'Equipo {equipo.codigo_inventario} asignado a {actividad.titulo}.')
    return redirect('actividades')


@login_required
@require_POST
def eliminar_actividad(request, pk):
    if not tiene_permiso(request.user, 'actividades'):
        messages.error(request, 'No tienes permiso para eliminar actividades.')
        return redirect('actividades')
    actividad = get_object_or_404(Actividad, pk=pk)
    registrar_auditoria(request, 'ELIMINAR', 'Actividad', actividad.pk, actividad.titulo)
    actividad.delete()
    messages.success(request, 'Actividad eliminada.')
    return redirect('actividades')


@login_required
def api_actividades(request):
    registros = Actividad.objects.prefetch_related('equipos').all()
    tipo = request.GET.get('tipo')
    if tipo in ('interna', 'externa'):
        registros = registros.filter(tipo=tipo)
    colores = {'interna': '#059669', 'externa': '#2563eb'}
    data = [{
        'id': a.pk, 'title': a.titulo,
        'start': a.inicio.isoformat(), 'end': a.fin.isoformat(),
        'backgroundColor': colores[a.tipo], 'borderColor': colores[a.tipo],
        'extendedProps': {
            'tipo': a.get_tipo_display(), 'lugar': a.lugar, 'responsable': a.responsable,
            'estado': a.get_estado_display(), 'descripcion': a.descripcion,
            'equipos': [d.nombre_dispositivo for d in a.equipos.all()],
        },
    } for a in registros]
    return JsonResponse(data, safe=False)
