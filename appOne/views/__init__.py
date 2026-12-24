from .utils import registrar_auditoria
from .auth import login_view, logout_view, registro
from .dashboard import dashboard, layaut_Principal, pwa_service_worker
from .usuarios import panel_usuarios, crear_usuario, aprobar_usuario, rechazar_usuario, eliminar_usuario
from .dispositivos import listardispositivos, agregar_dispositivo, editar_dispositivo, eliminar_dispositivo
from .prestamos import (
    modal_prestamo, crear_prestamo, aprobar_prestamo, retirar_prestamo, pase_retiro_qr, rechazar_prestamo,
    devolver_prestamo, solicitudes_prestamos, eliminar_historial_prestamos,
    restaurar_historial_todos, reemplazar_prestamo
)
from .configuracion import (
    panel_config, config_inicio, config_database, config_perfil, config_seguridad,
    config_sistema, config_administradores, config_mantenimiento, config_estadisticas,
    config_diagnostico, config_preferencias, api_ambientacion_global,
)
from .auditoria import bitacora_auditoria
from .reportes import reportes
from .calendario import calendario_reservas, api_reservas_eventos
from .actividades import actividades, api_actividades, eliminar_actividad, reemplazar_equipo_actividad

from .contrasenas import cambiar_mi_contrasena, admin_cambiar_contrasena
