from django.urls import path, reverse_lazy
from . import views  # Importa las vistas del paquete views/
from django.contrib.auth import views as auth_views
from .forms import CorreoInstitucionalPasswordResetForm

urlpatterns = [
    # =========================
    # AUTH
    # =========================
    path('service-worker.js', views.pwa_service_worker, name='pwa_service_worker'),
    path('', views.login_view, name="login"),
    path('salir/', views.logout_view, name="logout"),
    path('registro/', views.registro, name='registro'),

    # =========================
    # DASHBOARD
    # =========================
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboardinicio/', views.layaut_Principal, name='dashboardinicio'),

    # =========================
    # CALENDARIO & API
    # =========================
    path('calendario/', views.calendario_reservas, name='calendario_reservas'),
    path('api/reservas-eventos/', views.api_reservas_eventos, name='api_reservas_eventos'),

    # =========================
    # ACTIVIDADES UNIVERSITARIAS
    # =========================
    path('actividades/', views.actividades, name='actividades'),
    path('actividades/eventos/', views.api_actividades, name='api_actividades'),
    path('actividades/eliminar/<int:pk>/', views.eliminar_actividad, name='eliminar_actividad'),
    path('actividades/reemplazar-equipo/<int:pk>/', views.reemplazar_equipo_actividad, name='reemplazar_equipo_actividad'),

    # =========================
    # CONTRASEÑAS
    # =========================
    path('mi-contrasena/', views.cambiar_mi_contrasena, name='cambiar_mi_contrasena'),
    path('panel/usuarios/<int:id>/contrasena/', views.admin_cambiar_contrasena, name='admin_cambiar_contrasena'),

    # =========================
    # PANEL ADMIN & AUDITORÍA
    # =========================
    path('panel/usuarios/', views.panel_usuarios, name='panel_usuarios'),
    path('panel/usuarios/crear/', views.crear_usuario, name='crear_usuario'),
    path('panel/usuarios/aprobar/<int:id>/', views.aprobar_usuario, name='aprobar_usuario'),
    path('panel/usuarios/rechazar/<int:id>/', views.rechazar_usuario, name='rechazar_usuario'),
    path('panel/configuracion/', views.panel_config, name='configuracion'),
    path('usuarios/eliminar/<int:id>/', views.eliminar_usuario, name='eliminar_usuario'),
    path('auditoria/', views.bitacora_auditoria, name='bitacora_auditoria'),

    # =========================
    # DISPOSITIVOS
    # =========================
    path('dispositivos/', views.listardispositivos, name='listardispositivos'),
    path('dispositivos/agregar/', views.agregar_dispositivo, name='agregar_dispositivo'),
    path('dispositivos/editar/<int:id>/', views.editar_dispositivo, name='editar_dispositivo'),
    path('dispositivos/eliminar/<int:id>/', views.eliminar_dispositivo, name='eliminar_dispositivo'),

    # =========================
    # PRÉSTAMOS
    # =========================
    path('prestamos/', views.solicitudes_prestamos, name='solicitudes_prestamos'),
    path('prestamos/crear/', views.crear_prestamo, name='crear_prestamo'),
    path('prestamo/modal/<int:id>/', views.modal_prestamo, name="modal_prestamo"),
    path('prestamos/aprobar/<int:id>/', views.aprobar_prestamo, name='aprobar_prestamo'),
    path('prestamos/retirar/<int:id>/', views.retirar_prestamo, name='retirar_prestamo'),
    path('prestamos/pase/<uuid:token>/', views.pase_retiro_qr, name='pase_retiro_qr'),
    path('devolver_prestamo/<int:id>/', views.devolver_prestamo, name='devolver_prestamo'),
    path('prestamos/rechazar/<int:id>/', views.rechazar_prestamo, name='rechazar_prestamo'),
    path('prestamos/reemplazar/<int:id>/', views.reemplazar_prestamo, name='reemplazar_prestamo'),
    path('eliminar-historial/', views.eliminar_historial_prestamos, name='eliminar_historial_prestamos'),
    path('restaurar-historial/', views.restaurar_historial_todos, name='restaurar_historial_todos'),
    path('reportes/', views.reportes, name='reportes'),

    # =========================
    # CONFIGURACIÓN (AJAX)
    # =========================
    path("configuracion/inicio/", views.config_inicio, name="config_inicio"),
    path("configuracion/perfil/", views.config_perfil, name="config_perfil"),
    path("configuracion/preferencias/", views.config_preferencias, name="config_preferencias"),
    path("api/ambientacion-global/", views.api_ambientacion_global, name="api_ambientacion_global"),
    path("configuracion/seguridad/", views.config_seguridad, name="config_seguridad"),
    path("configuracion/database/", views.config_database, name="config_database"),
    path("configuracion/sistema/", views.config_sistema, name="config_sistema"),
    path("configuracion/administradores/", views.config_administradores, name="config_administradores"),
    path("configuracion/mantenimiento/", views.config_mantenimiento, name="config_mantenimiento"),
    path("configuracion/estadisticas/", views.config_estadisticas, name="config_estadisticas"),
    path("configuracion/diagnostico/", views.config_diagnostico, name="config_diagnostico"),

    # =========================
    # PASSWORD RESET (MODAL INTEGRADO)
    # =========================
    path(
        'reset_password/',
        auth_views.PasswordResetView.as_view(
            form_class=CorreoInstitucionalPasswordResetForm,
            template_name='appOne/password_reset_form.html',
            email_template_name='appOne/password_reset_email.html',
            subject_template_name='appOne/password_reset_subject.txt',
            success_url=reverse_lazy('password_reset_done'),
        ),
        name='reset_password'
    ),
    path(
        'reset_password_sent/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='appOne/password_reset_done.html'
        ),
        name='password_reset_done'
    ),
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='appOne/password_reset_confirm.html',
        ),
        name='password_reset_confirm'
    ),
    path(
        'reset_password_complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='appOne/password_reset_complete.html',
        ),
        name='password_reset_complete'
    ),
]