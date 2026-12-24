from datetime import datetime, time
import uuid
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models, transaction
from django.core.exceptions import ValidationError
from django.utils import timezone


# ============================
#         ROLES
# ============================

ROLES = (
    ("Docente", "Horario"),
    ("Administrativo", "Planta"),
    ("Admin", "Admin del sistema"),
)


# ============================
#    MANAGER PERSONALIZADO
# ============================

class UsuarioManager(BaseUserManager):

    def create_user(self, correo_institucional, password=None, **extra_fields):
        if not correo_institucional:
            raise ValueError("El usuario debe tener un correo institucional")

        correo_institucional = self.normalize_email(correo_institucional)

        usuario = self.model(
            correo_institucional=correo_institucional,
            **extra_fields
        )
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, correo_institucional, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("rol", "Admin")

        return self.create_user(correo_institucional, password, **extra_fields)


# ============================
#     USUARIO PERSONALIZADO
# ============================

class Usuario(AbstractUser):
    username = models.CharField(max_length=150, unique=True)
    nombre_completo = models.CharField(max_length=150)
    correo_institucional = models.EmailField(unique=True)
    codigo = models.CharField(max_length=20, unique=True)
    rol = models.CharField(max_length=20, choices=ROLES, default="Docente")

    USERNAME_FIELD = "correo_institucional"
    REQUIRED_FIELDS = ["username", "nombre_completo", "codigo"]

    objects = UsuarioManager()

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def __str__(self):
        return f"{self.nombre_completo} ({self.rol})"


# ============================
#        DISPOSITIVOS
# ============================

class Dispositivo(models.Model):

    ESTADO_DISPONIBLE = 'disponible'
    ESTADO_PRESTADO = 'prestado'
    ESTADO_MANTENIMIENTO = 'mantenimiento'
    ESTADO_DANADO = 'danado'

    ESTADO_CHOICES = [
        (ESTADO_DISPONIBLE, 'Disponible'),
        (ESTADO_PRESTADO, 'En Préstamo'),
        (ESTADO_MANTENIMIENTO, 'En Mantenimiento'),
        (ESTADO_DANADO, 'Dañado / Inoperativo'),
    ]

    nombre_dispositivo = models.CharField(max_length=100)
    marca = models.CharField(max_length=50)
    codigo_inventario = models.CharField(max_length=50, unique=True)
    imagen = models.ImageField(upload_to='dispositivos/', blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    accesorios = models.TextField(blank=True, null=True)
    observacion = models.TextField(blank=True, null=True)
    
    estado = models.CharField(
        max_length=20,
        choices=ESTADO_CHOICES,
        default=ESTADO_DISPONIBLE,
        db_index=True
    )

    class Meta:
        verbose_name = 'Dispositivo'
        verbose_name_plural = 'Dispositivos'

    def __str__(self):
        return f"{self.nombre_dispositivo} ({self.codigo_inventario}) - {self.get_estado_display()}"

    @transaction.atomic
    def save(self, *args, **kwargs):
        estado_anterior = None
        if self.pk:
            estado_anterior = type(self).objects.filter(pk=self.pk).values_list('estado', flat=True).first()

        super().save(*args, **kwargs)

        if (
            estado_anterior
            and estado_anterior != self.estado
            and self.estado in ('mantenimiento', 'danado')
        ):
            from appOne.reservas_seguras import (
                marcar_reservas_para_reasignacion,
                retirar_equipos_de_actividades,
            )

            motivo = (
                f"El equipo fue marcado como {self.get_estado_display()} "
                "y no puede utilizarse hasta que vuelva a estar disponible."
            )
            marcar_reservas_para_reasignacion(self, motivo)
            retirar_equipos_de_actividades(self, motivo)
        elif (
            estado_anterior in ('mantenimiento', 'danado')
            and self.estado == self.ESTADO_DISPONIBLE
        ):
            from appOne.reservas_seguras import restaurar_reservas_dispositivo

            restaurar_reservas_dispositivo(self)


# ============================
#          PRÉSTAMOS
# ============================

class Prestamo(models.Model):

    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)

    ESTADO_PENDIENTE = 'pendiente'
    ESTADO_APROBADO = 'aprobado'
    ESTADO_RETIRADO = 'retirado'
    ESTADO_RECHAZADO = 'rechazado'
    ESTADO_DEVUELTO = 'devuelto'

    ESTADO_CHOICES = [
        (ESTADO_PENDIENTE, 'Pendiente de aprobación'),
        (ESTADO_APROBADO, 'Pendiente de retirar'),
        (ESTADO_RETIRADO, 'Pendiente de devolución'),
        (ESTADO_RECHAZADO, 'Rechazado'),
        (ESTADO_DEVUELTO, 'Devuelto'),
    ]

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.PROTECT,
        related_name="prestamos"
    )

    dispositivo = models.ForeignKey(
        Dispositivo,
        on_delete=models.PROTECT,
        related_name="prestamos"
    )

    motivo = models.TextField()
    fecha_uso = models.DateField(db_index=True)
    hora_inicio = models.TimeField()
    hora_entrega = models.TimeField()

    estado = models.CharField(
        max_length=10,
        choices=ESTADO_CHOICES,
        default=ESTADO_PENDIENTE,
        db_index=True
    )

    fecha_solicitud = models.DateTimeField(auto_now_add=True, db_index=True)
    fecha_aprobacion = models.DateTimeField(blank=True, null=True)
    fecha_retiro = models.DateTimeField(blank=True, null=True)

    fecha_devolucion_real = models.DateTimeField(
        blank=True, 
        null=True,
        help_text="Fecha y hora exacta en que se registró la devolución"
    )
    observaciones_devolucion = models.TextField(
        blank=True, 
        null=True,
        help_text="Estado físico en que se recibe el equipo (daños, accesorios faltantes, etc.)"
    )
    motivo_rechazo = models.TextField(
        blank=True,
        default='',
        help_text='Motivo registrado al rechazar una solicitud.'
    )
    motivo_reasignacion = models.TextField(
        blank=True,
        default='',
        help_text='Aviso de indisponibilidad que requiere asignar otro equipo.'
    )

    class Meta:
        verbose_name = 'Préstamo'
        verbose_name_plural = 'Préstamos'

    def clean(self):
        super().clean()

        # 1. Validar que la fecha de uso no sea pasada
        if self.fecha_uso and self.fecha_uso < timezone.localdate():
            raise ValidationError({'fecha_uso': "No es posible programar un préstamo para una fecha pasada."})

        # 2. Validar que la hora de entrega sea posterior a la de inicio
        if self.hora_entrega and self.hora_inicio and self.hora_entrega <= self.hora_inicio:
            raise ValidationError({'hora_entrega': "La hora de entrega debe ser posterior a la hora de inicio."})

        # 3. Validar horario permitido de servicio (08:00 AM a 17:00 PM)
        HORA_INICIO_PERMITIDA = time(8, 0)
        HORA_FIN_PERMITIDA = time(17, 0)

        if self.hora_inicio and self.hora_inicio < HORA_INICIO_PERMITIDA:
            raise ValidationError({'hora_inicio': "La hora de inicio debe ser a partir de las 08:00 AM."})

        if self.hora_entrega and self.hora_entrega > HORA_FIN_PERMITIDA:
            raise ValidationError({'hora_entrega': "La hora de entrega no puede superar las 05:00 PM (17:00)."})

        # 4. Validar disponibilidad del estado físico del dispositivo
        if self.dispositivo_id and self.dispositivo.estado in [Dispositivo.ESTADO_MANTENIMIENTO, Dispositivo.ESTADO_DANADO]:
            raise ValidationError({'dispositivo': f"El equipo no está disponible ({self.dispositivo.get_estado_display()})."})
        if self.dispositivo_id and MantenimientoEquipo.objects.filter(
            dispositivo_id=self.dispositivo_id,
            estado__in=[
                MantenimientoEquipo.ESTADO_PENDIENTE,
                MantenimientoEquipo.ESTADO_EN_CURSO,
            ],
        ).exists():
            raise ValidationError({'dispositivo': 'El equipo tiene una orden de mantenimiento abierta.'})

        # 5. Validar traslape/solapamiento de horario
        if self.dispositivo_id and self.fecha_uso and self.hora_inicio and self.hora_entrega:
            if self.hora_entrega > self.hora_inicio:
                desde = timezone.make_aware(
                    datetime.combine(self.fecha_uso, self.hora_inicio),
                    timezone.get_current_timezone(),
                )
                hasta = timezone.make_aware(
                    datetime.combine(self.fecha_uso, self.hora_entrega),
                    timezone.get_current_timezone(),
                )
                from appOne.disponibilidad import actividades_en_rango

                actividad_conflictiva = actividades_en_rango(
                    [self.dispositivo_id], desde, hasta
                ).first()
                if actividad_conflictiva:
                    raise ValidationError({
                        'dispositivo': (
                            f"El equipo ya está asignado a la actividad "
                            f"«{actividad_conflictiva.titulo}» en ese horario."
                        )
                    })

            prestamos_conflictivos = Prestamo.objects.filter(
                dispositivo=self.dispositivo,
                fecha_uso=self.fecha_uso,
                estado__in=[
                    self.ESTADO_PENDIENTE,
                    self.ESTADO_APROBADO,
                    self.ESTADO_RETIRADO,
                ],
                hora_inicio__lt=self.hora_entrega,
                hora_entrega__gt=self.hora_inicio
            ).exclude(pk=self.pk)

            if prestamos_conflictivos.exists():
                raise ValidationError("El equipo ya cuenta con una reserva o solicitud activa en el horario seleccionado.")

    def __str__(self):
        return f"{self.dispositivo.nombre_dispositivo} - {self.usuario.nombre_completo} ({self.estado})"


# ============================
#        NOTIFICACIONES
# ============================

class Notificacion(models.Model):

    TIPO_INFO = 'INFO'
    TIPO_ALERTA = 'ALERTA'
    TIPO_URGENTE = 'URGENTE'

    TIPO_CHOICES = [
        (TIPO_INFO, 'Información'),
        (TIPO_ALERTA, 'Alerta'),
        (TIPO_URGENTE, 'Urgente / Retraso'),
    ]

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="notificaciones"
    )
    titulo = models.CharField(max_length=100, default="Notificación del sistema")
    mensaje = models.TextField()
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES, default=TIPO_INFO)
    leida = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_creacion']
        verbose_name = 'Notificación'
        verbose_name_plural = 'Notificaciones'

    def __str__(self):
        return f"[{self.get_tipo_display()}] {self.usuario.nombre_completo} - {self.titulo}"


# ============================
#     BITÁCORA DE AUDITORÍA
# ============================

class BitacoraAuditoria(models.Model):

    ACCION_CREAR = 'CREAR'
    ACCION_EDITAR = 'EDITAR'
    ACCION_ELIMINAR = 'ELIMINAR'
    ACCION_LOGIN = 'LOGIN'
    ACCION_LOGOUT = 'LOGOUT'

    ACCION_CHOICES = [
        (ACCION_CREAR, 'Creación'),
        (ACCION_EDITAR, 'Modificación'),
        (ACCION_ELIMINAR, 'Eliminación'),
        (ACCION_LOGIN, 'Inicio de Sesión'),
        (ACCION_LOGOUT, 'Cierre de Sesión'),
    ]

    usuario = models.ForeignKey(
        Usuario, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name="auditorias"
    )
    accion = models.CharField(max_length=20, choices=ACCION_CHOICES)
    tabla_afectada = models.CharField(max_length=100)
    registro_id = models.IntegerField(null=True, blank=True)
    detalles = models.TextField(blank=True, null=True)
    ip_origen = models.GenericIPAddressField(null=True, blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_hora']
        verbose_name = 'Registro de Auditoría'
        verbose_name_plural = 'Bitácora de Auditoría'

    def __str__(self):
        usr = self.usuario.username if self.usuario else "Sistema"
        return f"{self.fecha_hora.strftime('%Y-%m-%d %H:%M:%S')} - {usr} - {self.accion} ({self.tabla_afectada})"

# ============================
#    ACTIVIDADES UNIVERSITARIAS
# ============================
class Actividad(models.Model):
    TIPOS = [('interna', 'Dentro de la universidad'), ('externa', 'Fuera de la universidad')]
    ESTADOS = [('planificada', 'Planificada'), ('en_curso', 'En curso'), ('finalizada', 'Finalizada'), ('cancelada', 'Cancelada')]
    titulo = models.CharField(max_length=180)
    descripcion = models.TextField(blank=True)
    tipo = models.CharField(max_length=10, choices=TIPOS)
    lugar = models.CharField(max_length=200)
    responsable = models.CharField(max_length=150)
    inicio = models.DateTimeField(db_index=True)
    fin = models.DateTimeField(db_index=True)
    estado = models.CharField(max_length=12, choices=ESTADOS, default='planificada')
    equipos = models.ManyToManyField('Dispositivo', blank=True, related_name='actividades')
    creado_por = models.ForeignKey('Usuario', null=True, on_delete=models.SET_NULL, related_name='actividades_creadas')
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['inicio']
        verbose_name = 'Actividad universitaria'
        verbose_name_plural = 'Actividades universitarias'

    def clean(self):
        super().clean()
        if self.inicio and self.fin and self.fin <= self.inicio:
            raise ValidationError({'fin': 'La finalización debe ser posterior al inicio.'})

    def __str__(self):
        return self.titulo


class PermisosAdministrador(models.Model):
    usuario = models.OneToOneField(
        Usuario,
        on_delete=models.CASCADE,
        related_name='permisos_administrador',
    )
    gestionar_usuarios = models.BooleanField(default=False)
    gestionar_inventario = models.BooleanField(default=False)
    gestionar_prestamos = models.BooleanField(default=False)
    gestionar_actividades = models.BooleanField(default=False)
    ver_reportes = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Permiso de administrador'
        verbose_name_plural = 'Permisos de administradores'


class ConfiguracionSistema(models.Model):
    AMBIENTACION_MODOS = [('auto', 'Automática'), ('manual', 'Manual'), ('off', 'Desactivada')]
    AMBIENTACION_TEMPORADAS = [('christmas', 'Navidad'), ('newyear', 'Año Nuevo'), ('valentines', 'San Valentín'), ('easter', 'Semana Santa'), ('mothers', 'Día de las Madres'), ('patriotic', 'Fiestas Patrias'), ('halloween', 'Halloween')]
    ambientacion_modo = models.CharField(max_length=10, choices=AMBIENTACION_MODOS, default='auto')
    ambientacion_temporada = models.CharField(max_length=20, choices=AMBIENTACION_TEMPORADAS, default='christmas')
    ambientacion_fechas = models.JSONField(default=dict, blank=True)
    mantenimiento_activo = models.BooleanField(default=False)
    mensaje_mantenimiento = models.CharField(
        max_length=300,
        default='El sistema está temporalmente en mantenimiento. Intenta nuevamente más tarde.',
    )
    registro_publico_activo = models.BooleanField(default=True)
    solicitudes_prestamo_activas = models.BooleanField(default=True)
    actividades_activas = models.BooleanField(default=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuración del sistema'
        verbose_name_plural = 'Configuración del sistema'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class MantenimientoEquipo(models.Model):
    ESTADO_PENDIENTE = 'pendiente'
    ESTADO_EN_CURSO = 'en_curso'
    ESTADO_COMPLETADO = 'completado'
    ESTADO_CANCELADO = 'cancelado'

    ESTADOS = [
        (ESTADO_PENDIENTE, 'Pendiente'),
        (ESTADO_EN_CURSO, 'En curso'),
        (ESTADO_COMPLETADO, 'Completado'),
        (ESTADO_CANCELADO, 'Cancelado'),
    ]

    dispositivo = models.ForeignKey(
        Dispositivo,
        on_delete=models.PROTECT,
        related_name='mantenimientos',
    )
    descripcion = models.TextField()
    estado = models.CharField(max_length=12, choices=ESTADOS, default=ESTADO_PENDIENTE)
    creado_por = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        related_name='mantenimientos_reportados',
    )
    asignado_a = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mantenimientos_asignados',
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    cerrado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-creado_en']
        constraints = [
            models.UniqueConstraint(
                fields=['dispositivo'],
                condition=models.Q(estado__in=['pendiente', 'en_curso']),
                name='uq_equipo_mantenimiento_abierto',
            ),
        ]
        verbose_name = 'Mantenimiento de equipo'
        verbose_name_plural = 'Mantenimientos de equipos'

    def __str__(self):
        return f'{self.dispositivo.codigo_inventario} · {self.get_estado_display()}'


class EquipoRetiradoActividad(models.Model):
    actividad = models.ForeignKey(
        Actividad,
        on_delete=models.CASCADE,
        related_name='equipos_por_reasignar',
    )
    equipo_retirado = models.ForeignKey(
        Dispositivo,
        on_delete=models.PROTECT,
        related_name='reasignaciones_actividad',
    )
    motivo = models.TextField()
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['creado_en']
        constraints = [
            models.UniqueConstraint(
                fields=['actividad', 'equipo_retirado'],
                name='uq_equipo_retirado_actividad',
            ),
        ]
        verbose_name = 'Equipo pendiente de reasignación'
        verbose_name_plural = 'Equipos pendientes de reasignación'
