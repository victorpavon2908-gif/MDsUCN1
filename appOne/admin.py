from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from appOne.permissions import tiene_permiso
from .models import (
    Actividad,
    ConfiguracionSistema,
    Dispositivo,
    EquipoRetiradoActividad,
    MantenimientoEquipo,
    PermisosAdministrador,
    Prestamo,
    Usuario,
)


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Información Institucional', {'fields': ('nombre_completo', 'codigo', 'rol')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Información Institucional', {'fields': ('nombre_completo', 'correo_institucional', 'codigo', 'rol')}),
    )
    list_display = ('correo_institucional', 'nombre_completo', 'codigo', 'rol', 'is_active', 'is_staff')
    search_fields = ('correo_institucional', 'nombre_completo', 'codigo')
    ordering = ('correo_institucional',)

    def has_module_permission(self, request, obj=None):
        return request.user.is_superuser

    has_view_permission = has_module_permission
    has_add_permission = has_module_permission
    has_change_permission = has_module_permission
    has_delete_permission = has_module_permission


@admin.register(Dispositivo)
class DispositivoAdmin(admin.ModelAdmin):
    list_display = ('nombre_dispositivo', 'marca', 'codigo_inventario')
    search_fields = ('nombre_dispositivo', 'codigo_inventario', 'marca')

    def has_module_permission(self, request, obj=None):
        return tiene_permiso(request.user, 'inventario')

    has_view_permission = has_module_permission

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Prestamo)
class PrestamoAdmin(admin.ModelAdmin):
    list_display = ('dispositivo', 'usuario', 'fecha_uso', 'hora_inicio', 'hora_entrega', 'estado')
    list_filter = ('estado', 'fecha_uso')
    search_fields = ('dispositivo__nombre_dispositivo', 'usuario__nombre_completo')

    def has_module_permission(self, request, obj=None):
        return tiene_permiso(request.user, 'prestamos')

    has_view_permission = has_module_permission

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Actividad)
class ActividadAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'tipo', 'lugar', 'responsable', 'inicio', 'fin', 'estado')
    list_filter = ('tipo', 'estado', 'inicio')
    search_fields = ('titulo', 'lugar', 'responsable')
    filter_horizontal = ('equipos',)

    def has_module_permission(self, request, obj=None):
        return tiene_permiso(request.user, 'actividades')

    has_view_permission = has_module_permission

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(PermisosAdministrador)
class PermisosAdministradorAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'gestionar_usuarios', 'gestionar_inventario', 'gestionar_prestamos', 'gestionar_actividades', 'ver_reportes')
    search_fields = ('usuario__nombre_completo', 'usuario__correo_institucional')

    def has_module_permission(self, request, obj=None):
        return request.user.is_superuser

    has_view_permission = has_module_permission
    has_add_permission = has_module_permission
    has_change_permission = has_module_permission
    has_delete_permission = has_module_permission


@admin.register(ConfiguracionSistema)
class ConfiguracionSistemaAdmin(admin.ModelAdmin):
    list_display = ('mantenimiento_activo', 'registro_publico_activo', 'solicitudes_prestamo_activas', 'actividades_activas', 'actualizado_en')

    def has_module_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser and not ConfiguracionSistema.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(MantenimientoEquipo)
class MantenimientoEquipoAdmin(admin.ModelAdmin):
    list_display = ('dispositivo', 'estado', 'asignado_a', 'creado_en', 'cerrado_en')
    list_filter = ('estado', 'creado_en')
    search_fields = ('dispositivo__codigo_inventario', 'dispositivo__nombre_dispositivo', 'descripcion')

    def has_module_permission(self, request, obj=None):
        return tiene_permiso(request.user, 'inventario')

    has_view_permission = has_module_permission

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(EquipoRetiradoActividad)
class EquipoRetiradoActividadAdmin(admin.ModelAdmin):
    list_display = ('actividad', 'equipo_retirado', 'creado_en')
    search_fields = ('actividad__titulo', 'equipo_retirado__codigo_inventario')

    def has_module_permission(self, request, obj=None):
        return tiene_permiso(request.user, 'actividades')

    has_view_permission = has_module_permission

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
