# MDsUCN1

Plataforma para gestionar usuarios, dispositivos, prestamos y actividades
universitarias.

## Desarrollo local

En Windows, desde la raiz del repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

El modo local usa una clave temporal generada al iniciar y una cache en memoria.
El correo de recuperacion se imprime en la consola; no uses estas opciones en
produccion.

## Despliegue

Configura las variables de entorno del entorno de ejecucion (no guardes secretos
en el repositorio). `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY` (50 caracteres o
mas), `DJANGO_ALLOWED_HOSTS`, `DJANGO_REDIS_URL` y la configuracion SMTP son
obligatorios para produccion. Usa un Redis compartido entre procesos para que el
limite de intentos de inicio de sesion no dependa de una sola instancia.

Configura HTTPS en el proxy antes de habilitar la redireccion SSL y HSTS. Define
`DJANGO_SECURE_PROXY_SSL_HEADER` solo si un proxy de confianza elimina y
reescribe esa cabecera. Activa HSTS unicamente despues de confirmar que el
dominio permanece disponible por HTTPS. Los checks de despliegue avisaran
mientras `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` y
`DJANGO_SECURE_HSTS_PRELOAD` permanezcan desactivados; habilitalos solo si todos
los subdominios cumplen los requisitos HTTPS y de preload. Configura
`DJANGO_CSRF_TRUSTED_ORIGINS` con origenes HTTPS completos cuando sean necesarios.

La base de datos configurada actualmente es SQLite; para despliegues con varias
instancias o escrituras concurrentes, configura una base de datos de servidor y
almacenamiento persistente para archivos subidos antes de publicar el servicio.
Ejecuta `python manage.py check --deploy`, aplica migraciones y recopila archivos
estaticos durante el despliegue.

## Flujos administrativos

Aplica las migraciones antes de iniciar el servidor para habilitar la configuración
persistente, los permisos y las órdenes de mantenimiento. El modo de mantenimiento
global deja pasar únicamente a superusuarios; si la migración de configuración
no está aplicada, el sistema bloquea el acceso normal y registra el error para
evitar omitir esa protección.

Los superusuarios pueden crear administradores y asignarles permisos separados
para usuarios, inventario, préstamos, actividades y reportes. Los administradores
existentes conservan sus permisos actuales hasta que el superusuario los ajuste;
las cuentas nuevas no reciben módulos por defecto. Los usuarios con permiso de
gestión pueden crear cuentas ordinarias activas desde el panel de usuarios.

El préstamo se registra como pendiente de aprobación, pendiente de retiro,
pendiente de devolución y devuelto. Si el equipo deja de estar disponible, la
solicitud conserva su estado y se señala para reasignación. Los reemplazos se
confirman manualmente y se validan contra préstamos, actividades y órdenes de
mantenimiento abiertas. Las actividades también mantienen una tarea visible
cuando se retira un equipo. El módulo de mantenimiento registra responsable,
asignación y cierre; completar una orden devuelve el equipo a disponibilidad.

## Seguridad poscuántica

La aplicación Django no termina TLS por sí misma. La guía de migración PQC y el
fragmento de configuración híbrida para Nginx están en
`docs/SEGURIDAD_POSCUANTICA.md` y `deploy/nginx/pqc-tls.conf.example`.
No se debe declarar PQC activo hasta verificar que el servidor real negocia
`X25519MLKEM768` con TLS 1.3.
