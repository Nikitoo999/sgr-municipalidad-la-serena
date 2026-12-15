# Informe de seguridad de la API móvil — Fase 2

Fecha de validación: 12 de diciembre de 2026.

## Alcance y respaldo

- Candidato: rama local `release/sgr-final`, basada en `origin/main@98dfce6`.
- Punto de restauración previo a las correcciones: `f2cb187` (integración EV4,
  MD-R01 y evidencia de 651 pruebas).
- Se revisaron las rutas de login, logout, perfil, cambio de contraseña, lista y
  detalle de compromisos, cierre, carga y descarga de evidencias.
- No se modificaron reglas de cálculo de metas ni se añadieron funcionalidades
  de compromisos.

## Controles implementados

- Bearer válido obligatorio en endpoints protegidos; cookies ignoradas en toda
  ruta `/api/v1/`. Logout requiere token. El cambio de clave rota el token y
  devuelve el nuevo valor a la PWA.
- Expiración mediante sesiones Django y revocación por logout/cambio de clave.
  Tokens inválidos y expirados responden 401.
- Bloqueo web/móvil compartido de cinco fallos durante diez minutos, basado en
  una identidad normalizada y la IP. Usa Redis compartido cuando se configura
  `REDIS_URL`; el modo memoria queda limitado a desarrollo de un proceso.
- Respuestas de login genéricas para credenciales incorrectas, cuenta inactiva
  o usuario inexistente.
- Consultas de compromisos limitadas por permisos, delegación activa y
  asignación. Carga de evidencia limitada al funcionario asignado o a usuarios
  con permiso de edición de tareas; cierre requiere permiso de edición del
  módulo de cumplimiento.
- Descargas de imágenes y evidencias autenticadas, asociadas al compromiso y
  comprobadas contra el alcance del usuario. La PWA usa Bearer sin cookies,
  carga imágenes desde blobs temporales y no cachea respuestas API.
- Validación JPEG/PNG real y máximo de 2 MiB reutilizando los validadores
  existentes. El servidor local no entrega directamente medios sensibles sin
  sesión y autorización.
- Contraseñas y tokens no se registran en logs.

## Validación

| Comprobación | Resultado |
|---|---|
| Pruebas API móvil, autenticación web y PWA | 51/51 aprobadas |
| Suite completa del proyecto | 664/664 aprobadas en 42,1 s |
| `manage.py check` | Correcto, sin problemas |
| `makemigrations --check --dry-run` | Correcto, sin cambios |
| `node --check` para `app.js` y `sw.js` | Correcto |
| Smoke test PWA local | Login sintético, carga y visualización de imagen completados; la descarga envió Bearer y no cookies |

Las pruebas automatizadas usaron SQLite en memoria, canales y caché en memoria
y directorios temporales aislados. El smoke test usó una base SQLite temporal y
datos generados por `seed_demo`. No se usaron datos personales reales ni
credenciales de producción.

Advertencias de la suite: dos pruebas construyen fechas ingenuas para
`Employee.deleted_at` y `Task.deleted_at` con `USE_TZ=True`. No hubo fallos.

## Riesgos residuales y verificaciones pendientes

- No se probaron MariaDB, Redis real ni infraestructura AWS. En producción,
  `REDIS_URL` debe apuntar a Redis compartido; `REDIS_URL=memory` no comparte el
  bloqueo entre workers.
- El proxy o almacenamiento de producción debe mantener `MEDIA_ROOT` y las
  carpetas `evidencias/` y `tubos/` privadas. No se verificó infraestructura
  externa ni se realizó despliegue.
- La PWA conserva el token en `localStorage`; un XSS en el origen podría
  exponerlo. Esta fase no cambió la estrategia de almacenamiento del token.
