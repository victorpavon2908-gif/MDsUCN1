# Migración poscuántica de Medios UCN

## Estado verificado

La rama `main` inspeccionada no contiene una implementación PQC ni una configuración de TLS híbrido. Django no negocia TLS: esa función pertenece al terminador TLS (Nginx, Caddy, balanceador o proveedor de hosting).

La aplicación sí tiene controles convencionales de Django. En el repositorio, `settings.py` lee variables para HTTPS, cookies seguras y HSTS; `requirements.txt` no incluye una biblioteca PQC. Esto no demuestra qué algoritmo negocia el servidor público: debe comprobarse en el endpoint desplegado.

## Diseño de migración

1. Mantener TLS 1.3 en el terminador TLS.
2. Usar intercambio híbrido X25519 + ML-KEM-768, anunciado como `X25519MLKEM768`, cuando el servidor OpenSSL y el proxy lo soporten.
3. Mantener X25519 como compatibilidad temporal, si se necesita. En ese caso, NO afirmar que todas las conexiones son poscuánticas: clientes que negocien el fallback clásico no tendrán intercambio PQC.
4. Validar la negociación real desde un cliente externo.
5. Para firmas de documentos, diseñar por separado un formato versionado con ML-DSA (FIPS 204), gestión de claves, rotación, revocación, respaldo y verificación. No sustituir firmas existentes sin un plan de migración.

## Requisito de infraestructura

El archivo `deploy/nginx/pqc-tls.conf.example` es un fragmento para un Nginx compilado/enlazado con una versión de OpenSSL que implemente el grupo TLS híbrido `X25519MLKEM768` (por ejemplo, OpenSSL 3.5 o posterior con soporte habilitado). No instalarlo a ciegas: primero verificar `nginx -V`, `openssl version` y `openssl list -tls-groups` en el servidor real.

La configuración de Django por sí sola NO activa PQC. El proveedor de hosting, proxy, CDN y balanceadores deben preservar y soportar la negociación híbrida de extremo a extremo hasta el terminador TLS que protege la conexión del usuario.

## Verificación

Desde una máquina que tenga OpenSSL con soporte para el grupo:

```bash
openssl s_client -connect TU_DOMINIO:443 -servername TU_DOMINIO -tls1_3 -groups X25519MLKEM768
```

Inspeccionar la salida y confirmar que el grupo negociado sea `X25519MLKEM768`. Un handshake exitoso por sí solo no basta: confirmar el campo de grupo negociado. Repetir desde clientes representativos.

Si el servidor rechaza el grupo, no está habilitado o el proveedor termina TLS antes de Nginx, el servicio no está usando PQC aunque la aplicación tenga esta documentación.

## Estándares

- FIPS 203: ML-KEM (establecimiento de claves).
- FIPS 204: ML-DSA (firmas digitales).
- FIPS 205: SLH-DSA (firmas digitales basadas en hash).

Referencias: NIST CSRC, https://csrc.nist.gov/projects/post-quantum-cryptography y OWASP Post Quantum Cryptography Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Post_Quantum_Cryptography_Cheat_Sheet.html

## Estado honesto de esta rama

Esta rama agrega la configuración de referencia y el procedimiento de validación. No activa PQC en producción ni cifra datos de la base de datos con ML-KEM. La activación efectiva requiere acceso al servidor/hosting y una prueba de handshake real. No mostrar una insignia de "PQC activo" en la interfaz hasta que esa prueba sea satisfactoria.
