from django import forms
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import (
    ConfiguracionSistema,
    Dispositivo,
    MantenimientoEquipo,
    PermisosAdministrador,
    Prestamo,
    Usuario,
)


class RegistroForm(forms.ModelForm):
    password = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput(attrs={"placeholder": "Ingrese su contraseña"})
    )
    confirmar_password = forms.CharField(
        label="Confirmar contraseña",
        widget=forms.PasswordInput(attrs={"placeholder": "Repita su contraseña"})
    )

    class Meta:
        model = Usuario
        fields = ['nombre_completo', 'correo_institucional', 'codigo', 'rol']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['rol'].choices = [
            choice for choice in self.fields['rol'].choices
            if choice[0] != 'Admin'
        ]

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirmar = cleaned_data.get("confirmar_password")

        if password and confirmar and password != confirmar:
            self.add_error('confirmar_password', "Las contraseñas no coinciden.")

        if password and all(cleaned_data.get(field) for field in (
            'nombre_completo', 'correo_institucional', 'codigo'
        )):
            candidato = Usuario(
                username=cleaned_data['codigo'],
                nombre_completo=cleaned_data['nombre_completo'],
                correo_institucional=cleaned_data['correo_institucional'],
                codigo=cleaned_data['codigo'],
            )
            try:
                validate_password(password, user=candidato)
            except ValidationError as error:
                self.add_error('password', error)

        return cleaned_data

    def clean_rol(self):
        rol = self.cleaned_data['rol']
        if rol == 'Admin':
            raise ValidationError("No se permite solicitar una cuenta de administrador.")
        return rol

    def save(self, commit=True):
        # Crear instancia del usuario sin guardar aún
        usuario = super().save(commit=False)

        # Asignar el password cifrado
        usuario.set_password(self.cleaned_data.get("password"))

        # Asignar un username automático basado en el código (evita UNIQUE constraint)
        usuario.username = self.cleaned_data.get("codigo")
        usuario.email = self.cleaned_data.get("correo_institucional")

        # Usuario nuevo no está activo hasta aprobación
        usuario.is_active = False

        if commit:
            usuario.save()
        return usuario


class CorreoInstitucionalPasswordResetForm(PasswordResetForm):
    def get_users(self, email):
        usuarios = Usuario.objects.filter(
            correo_institucional__iexact=email,
            is_active=True,
        )
        for usuario in usuarios:
            if usuario.has_usable_password():
                usuario.email = usuario.correo_institucional
                yield usuario


class DispositivoForm(forms.ModelForm):
    class Meta:
        model = Dispositivo
        fields = [
            'nombre_dispositivo', 'marca', 'codigo_inventario', 
            'estado', 'descripcion', 'accesorios', 'observacion', 'imagen'
        ]
        labels = {
            'nombre_dispositivo': 'Nombre del Dispositivo',
            'marca': 'Marca',
            'codigo_inventario': 'Código de Inventario',
            'estado': 'Estado del Dispositivo',
            'descripcion': 'Descripción del Equipo',
            'accesorios': 'Accesorios Incluidos',
            'observacion': 'Observaciones Adicionales',
            'imagen': 'Fotografía del Equipo',
        }
        widgets = {
            'nombre_dispositivo': forms.TextInput(attrs={'placeholder': 'Ej. Laptop Lenovo ThinkPad'}),
            'marca': forms.TextInput(attrs={'placeholder': 'Ej. Lenovo'}),
            'codigo_inventario': forms.TextInput(attrs={'placeholder': 'Ej. INV-2026-001'}),
            'estado': forms.Select(),
            'descripcion': forms.Textarea(attrs={'rows': 3}),
            'accesorios': forms.Textarea(attrs={'rows': 2}),
            'observacion': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Excluir la opción 'prestado' del select de estados
        if 'estado' in self.fields:
            opciones_permitidas = [
                choice for choice in Dispositivo.ESTADO_CHOICES 
                if choice[0] != Dispositivo.ESTADO_PRESTADO
            ]
            self.fields['estado'].choices = opciones_permitidas

    def clean_estado(self):
        estado = self.cleaned_data['estado']
        if estado == Dispositivo.ESTADO_DISPONIBLE and self.instance.pk:
            if MantenimientoEquipo.objects.filter(
                dispositivo=self.instance,
                estado__in=[
                    MantenimientoEquipo.ESTADO_PENDIENTE,
                    MantenimientoEquipo.ESTADO_EN_CURSO,
                ],
            ).exists():
                raise ValidationError(
                    'Cierra o cancela la orden de mantenimiento antes de habilitar el equipo.'
                )
        return estado


class PrestamoForm(forms.ModelForm):
    class Meta:
        model = Prestamo
        fields = [
            'motivo',
            'fecha_uso',
            'hora_inicio',
            'hora_entrega'
        ]
        widgets = {
            'motivo': forms.Textarea(attrs={'rows': 3}),
        }


class CrearUsuarioInternoForm(forms.ModelForm):
    password = forms.CharField(
        label='Contraseña inicial',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    confirmar_password = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    gestionar_usuarios = forms.BooleanField(required=False, label='Usuarios')
    gestionar_inventario = forms.BooleanField(required=False, label='Inventario')
    gestionar_prestamos = forms.BooleanField(required=False, label='Préstamos')
    gestionar_actividades = forms.BooleanField(required=False, label='Actividades')
    ver_reportes = forms.BooleanField(required=False, label='Reportes')

    class Meta:
        model = Usuario
        fields = ['nombre_completo', 'correo_institucional', 'codigo', 'rol']

    def __init__(self, *args, allow_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.allow_admin = allow_admin
        if allow_admin:
            self.fields['rol'].choices = [('Admin', 'Administrador')]
        else:
            self.fields['rol'].choices = [
                choice for choice in self.fields['rol'].choices
                if choice[0] != 'Admin'
            ]
            for field in (
                'gestionar_usuarios',
                'gestionar_inventario',
                'gestionar_prestamos',
                'gestionar_actividades',
                'ver_reportes',
            ):
                self.fields.pop(field)

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirmacion = cleaned_data.get('confirmar_password')
        if password and confirmacion and password != confirmacion:
            self.add_error('confirmar_password', 'Las contraseñas no coinciden.')
        if password and all(cleaned_data.get(field) for field in (
            'nombre_completo', 'correo_institucional', 'codigo'
        )):
            candidato = Usuario(
                username=cleaned_data['codigo'],
                nombre_completo=cleaned_data['nombre_completo'],
                correo_institucional=cleaned_data['correo_institucional'],
                codigo=cleaned_data['codigo'],
            )
            try:
                validate_password(password, user=candidato)
            except ValidationError as error:
                self.add_error('password', error)
        return cleaned_data

    def clean_rol(self):
        rol = self.cleaned_data['rol']
        if rol == 'Admin' and not self.allow_admin:
            raise ValidationError('Solo el superusuario puede crear administradores.')
        return rol

    def clean_codigo(self):
        codigo = self.cleaned_data['codigo'].strip()
        if Usuario.objects.filter(username__iexact=codigo).exists():
            raise ValidationError('El código ya está asociado a otra cuenta.')
        return codigo

    def clean_correo_institucional(self):
        correo = self.cleaned_data['correo_institucional'].strip()
        if Usuario.objects.filter(correo_institucional__iexact=correo).exists():
            raise ValidationError('El correo ya está asociado a otra cuenta.')
        return correo

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.username = self.cleaned_data['codigo']
        usuario.email = self.cleaned_data['correo_institucional']
        usuario.set_password(self.cleaned_data['password'])
        usuario.is_active = True
        usuario.is_staff = False
        usuario.is_superuser = False
        if commit:
            usuario.save()
        return usuario


class AdminPermisosForm(forms.ModelForm):
    class Meta:
        model = PermisosAdministrador
        fields = [
            'gestionar_usuarios',
            'gestionar_inventario',
            'gestionar_prestamos',
            'gestionar_actividades',
            'ver_reportes',
        ]


class ConfiguracionSistemaForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionSistema
        fields = [
            'mantenimiento_activo',
            'mensaje_mantenimiento',
            'registro_publico_activo',
            'solicitudes_prestamo_activas',
            'actividades_activas',
        ]
        widgets = {
            'mensaje_mantenimiento': forms.TextInput(attrs={'maxlength': 300}),
        }


class MantenimientoEquipoForm(forms.ModelForm):
    class Meta:
        model = MantenimientoEquipo
        fields = ['dispositivo', 'descripcion', 'asignado_a']
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['dispositivo'].queryset = Dispositivo.objects.order_by(
            'nombre_dispositivo', 'codigo_inventario'
        )
        self.fields['asignado_a'].queryset = Usuario.objects.filter(
            is_active=True
        ).order_by('nombre_completo')

    def clean(self):
        cleaned_data = super().clean()
        dispositivo = cleaned_data.get('dispositivo')
        if dispositivo and dispositivo.estado == Dispositivo.ESTADO_PRESTADO:
            self.add_error('dispositivo', 'No se puede abrir mantenimiento mientras el equipo está prestado.')
        if dispositivo and MantenimientoEquipo.objects.filter(
            dispositivo=dispositivo,
            estado__in=[
                MantenimientoEquipo.ESTADO_PENDIENTE,
                MantenimientoEquipo.ESTADO_EN_CURSO,
            ],
        ).exists():
            self.add_error('dispositivo', 'Este equipo ya tiene un mantenimiento abierto.')
        return cleaned_data


class MantenimientoActualizacionForm(forms.ModelForm):
    class Meta:
        model = MantenimientoEquipo
        fields = ['estado', 'asignado_a']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['asignado_a'].queryset = Usuario.objects.filter(
            is_active=True
        ).order_by('nombre_completo')
