# API móvil – SGR Municipalidad de La Serena

Contrato de la API JSON consumida por la PWA móvil (`/movil/`).

Base path: `/api/v1/`
Formato de respuesta: `{"ok": bool, "code": str, "message": str, "errors": {campo: [mensajes]}}`
Autenticación: `Authorization: Bearer <token>` (token de sesión Django).
Todos los textos de la UI y códigos de error están en español de Chile (es-CL).

## Autenticación

`POST /auth/login/` es el único endpoint público. Todos los demás endpoints de
`/api/v1/` requieren un token Bearer vigente. La API no autentica por cookies:
una cookie de sesión web, incluso si es válida, no sustituye el encabezado
Bearer. Las vistas móviles exentas de CSRF dependen de esta autenticación
explícita; la autenticación web continúa usando cookies y protección CSRF.

La PWA no envía cookies (`credentials: "omit"`). El token es una clave de
sesión Django y vence según `SESSION_COOKIE_AGE` (8 horas por defecto en
producción y 14 días en desarrollo). El logout revoca la sesión y el cambio de
contraseña rota la clave; la respuesta del cambio de contraseña incluye el
nuevo token. Tokens inválidos, expirados o revocados reciben `401`; tokens y
contraseñas no se registran en logs.

La PWA conserva el token en `localStorage`, por lo que un XSS en el mismo origen
podría leerlo. El cliente construye el contenido con `textContent` y nodos DOM,
no con `innerHTML`; mantener autoescape, dependencias revisadas y contenido
confiable, y servir la PWA exclusivamente por HTTPS en producción.

El login web y el móvil comparten el bloqueo de cinco intentos fallidos por
identidad e IP durante diez minutos. El quinto fallo y los intentos durante el
bloqueo responden `429` en móvil. El bloqueo se elimina al expirar el período o
tras un login correcto. Los nombres inexistentes, claves incorrectas y cuentas
inactivas reciben la misma respuesta genérica `401`.
El contador usa Redis compartido cuando `REDIS_URL` apunta a Redis. El modo
`REDIS_URL=memory` es solo para desarrollo de un proceso y no ofrece bloqueo
compartido entre workers.

### POST /api/v1/auth/login/
Autentica usuario y devuelve un token de sesión.

**Request:**
```json
{ "username": "usuario o correo", "password": "clave" }
```

**Response (200):**
```json
{
  "ok": true,
  "token": "sesion_django_key",
  "user": { "username", "email", "first_name", "last_name", "full_name", "rut", "role", "scope" },
  "debe_cambiar_clave": false
}
```

**Errores:** 401 `credenciales_invalidas`, 429 `intentos_bloqueados`.

### POST /api/v1/auth/logout/
Cierra la sesión Bearer y revoca el token. Requiere Bearer válido.

**Request:** `POST` con `Authorization: Bearer <token>`

**Response (200):** `{ "ok": true, "message": "Sesión cerrada." }`

### GET /api/v1/auth/user/
Devuelve los datos del usuario autenticado.

**Response (200):**
```json
{ "ok": true, "user": { ... }, "debe_cambiar_clave": false }
```

**Errores:** 401 `no_autenticado`.

### POST /api/v1/auth/cambiar-clave/
Cambia la contraseña del usuario autenticado (requiere clave actual).

**Request:**
```json
{ "clave_actual": "...", "nueva_clave": "...", "confirmar_clave": "..." }
```

**Errores:** 401 `no_autenticado`, 400 `errores_validacion` con `errors.clave_actual`, `errors.nueva_clave`, `errors.confirmar_clave`.
La respuesta correcta incluye el nuevo token de sesión; el anterior queda revocado.

---

## Compromisos (tubos)

Un "compromiso" es una `TubeEntry` cuyo responsable es el usuario autenticado (alcance `own_records`) o que pertenece a la delegación activa del usuario.

### GET /api/v1/compromisos/
Lista paginada de compromisos.

**Query params:**
- `estado`: filtro por estado (`received`, `pending`, `in_progress`, `done`, `not_applicable`)
- `vencidos=1`: solo compromisos abiertos con fecha de compromiso pasada
- `busca`: búsqueda por código o título
- `limit`: tamaño de página (máx. 100, por defecto 20)
- `offset`: desplazamiento (por defecto 0)

**Response (200):**
```json
{
  "ok": true,
  "results": [ { compromiso objeto }, ... ],
  "total": 42,
  "offset": 0,
  "limit": 20,
  "has_more": true
}
```

### Objeto compromiso

```json
{
  "id": 123,
  "code": "TUB-00123",
  "title": "Título del compromiso",
  "status": "in_progress",
  "status_label": "En proceso",
  "due_date": "2026-12-15",
  "request_date": "2026-11-01",
  "created_at": "2026-11-01T09:00:00-03:00",
  "updated_at": "2026-11-01T09:00:00-03:00",
  "completed_at": null,
  "responsible_name": "Juan Pérez",
  "delegation_name": "Delegación Centro",
  "channel": "delegation",
  "verification_code": "A1B2C3",
  "proof_image_url": "/api/v1/compromisos/123/foto/",
  "es_tarea": false,
  "puede_cerrar": true,
  "motivo_no_cerrable": "",
  "vencida": false,
  "proxima_a_vencer": true,
  "requester": "Vecino Solicitante",
  "territory": "Sector Norte",
  "support_area": "",
  "notes": "",
  "letter_number": "",
  "contact_phone": "+56912345678",
  "organization": "",
  "actividades": [ ... ],
  "historial": [ ... ],
  "comentarios": [ ... ]
}
```

**Campos de vencimiento:** `vencida` (fecha pasada y abierto), `proxima_a_vencer` (dentro de 3 días).
**`puede_cerrar`**: true si el usuario puede cerrar el compromiso desde el móvil. Si false, `motivo_no_cerrable` explica por qué.
**`es_tarea`**: true si el compromiso proviene de una tarea de agenda (no se cierra desde el móvil).

Cada elemento de `actividades` incluye `evidencias`, con `id`, `file_url`,
`is_validated`, `review_status` y `created_at`. Las evidencias borradas
lógicamente no se incluyen. `file_url` es una ruta autenticada de la API, no
una URL pública de `/media/`.

### GET /api/v1/compromisos/<entry_id>/
Detalle completo con actividades, historial y comentarios.

### POST /api/v1/compromisos/<entry_id>/cerrar/
Cierra un compromiso con código de verificación y foto de respaldo.

**Content-Type:** `multipart/form-data`

**Campos:**
- `codigo`: código de verificación (6 caracteres alfanuméricos)
- `foto`: imagen JPEG/PNG (máx. 2 MB)

**Errores:** 400 `errores_validacion` con `errors.codigo`, `errors.foto`.

### POST /api/v1/compromisos/<entry_id>/evidencia/
Sube una foto de evidencia para una actividad del compromiso.

**Content-Type:** `multipart/form-data`

**Campos:**
- `foto`: imagen JPEG/PNG (máx. 2 MB)
- `actividad_id`: ID de la actividad (requerido si hay varias actividades)

**Errores:** 400 `errores_validacion` con `errors.foto`, `errors.actividad_id`.
Solo puede subir el funcionario asignado a la tarea o un usuario con permiso de
edición de tareas y alcance válido. Las imágenes deben ser JPEG/PNG reales de
hasta 2 MiB. En tareas, la carga usa la misma operación transaccional que la web:
la actividad y el tubo pasan a «En proceso». No se admiten cargas duplicadas
mientras exista una evidencia pendiente o aprobada (409); una evidencia
rechazada sí puede corregirse y reenviarse. La evidencia solo se contabiliza
cuando el coordinador la aprueba desde el portal. El cierre de la tarea sigue
siendo una acción web y requiere que todas sus actividades estén aprobadas.

### GET /api/v1/compromisos/<entry_id>/foto/
Entrega la foto de respaldo con Bearer válido y acceso vigente al compromiso.

### GET /api/v1/compromisos/<entry_id>/evidencias/<evidence_id>/
Entrega el archivo de evidencia con Bearer válido. Comprueba que la evidencia
pertenezca a una actividad de la tarea asociada al compromiso y que el usuario
tenga acceso al compromiso.

El acceso a tareas se limita a la delegación activa autorizada. Los funcionarios
solo ven las tareas que tienen asignadas; la carga de evidencia comprueba además
la asignación o un permiso explícito de edición de tareas. El cierre móvil exige
permiso de edición del módulo de cumplimiento y no permite cerrar compromisos
de tareas.

---

## Códigos de error

| Código | Significado |
|--------|-------------|
| `credenciales_invalidas` | Usuario o contraseña incorrectos |
| `no_autenticado` | Token faltante o inválido (401) |
| `token_invalido` | Token no válido (401) |
| `intentos_bloqueados` | Inicio de sesión bloqueado por intentos fallidos (429) |
| `errores_validacion` | Errores de campo (400) |
| `json_invalido` | Cuerpo JSON mal formado (400) |
| `campos_requeridos` | Faltan campos obligatorios (400) |
| `no_encontrado` | Recurso no encontrado (404) |
| `sin_permiso` | Sin permiso para la operación (403) |
| `ya_cerrado` | El compromiso ya está cerrado (400) |
| `no_cerrable_desde_movil` | Compromiso de tarea, no cierra desde móvil (400) |
| `sin_actividades` | No hay actividades asociadas (400) |
| `actividad_requerida` | Falta especificar actividad_id (400) |
| `actividad_no_pertenece` | La actividad no es de este compromiso (400) |
| `actividad_invalida` | ID de actividad inválido (400) |

---

## Cliente PWA

**Ruta:** `/movil/` — shell de la aplicación PWA (una sola página).

**Instalación:** desde Chrome Android o Safari iOS, usar "Agregar a la pantalla de inicio". El manifiesto (`/movil/manifest.webmanifest`) define `display: standalone`, por lo que se abre como una app nativa sin barra de direcciones.

**Requisito de HTTPS:** para que el service worker funcione y la PWA sea instalable, el sitio debe servirse por HTTPS (excepto `localhost` en desarrollo, que está exento).

**Alcance del service worker:** `/movil/` — se registra desde `/movil/sw.js` con `Service-Worker-Allowed: /movil/`. Cachea solo el shell (HTML, CSS, JS, iconos). NUNCA cachea respuestas de `/api/`.

**Token:** almacenado en `localStorage` bajo la clave `sgr_movil_token`. Se envía como `Authorization: Bearer` en cada petición a la API. El servidor reconoce ese token de sesión y ante un 401 (`token_invalido` o `no_autenticado`) la app borra el token y vuelve al login.

Las imágenes de evidencias se descargan con el encabezado Bearer y se muestran
desde una URL temporal en memoria; no se guardan en la caché del service worker.
Las rutas de medios de `evidencias/` y `tubos/` requieren sesión y alcance
autorizado en desarrollo. En producción, el servidor web o almacenamiento debe
mantener `MEDIA_ROOT` privado y no publicar esas carpetas directamente.

**Cámara:** pantalla de subir evidencia y cierre usan `<input type="file" accept="image/*" capture="environment">` para abrir la cámara del dispositivo.

**Imágenes:** antes de subir, la app valida JPEG/PNG, muestra una vista previa y reduce el lado mayor a aproximadamente 1600 px. Ajusta la calidad JPEG hasta quedar bajo 1,8 MB y conserva la foto seleccionada si ocurre un fallo de red.

## Controles de seguridad y OWASP

| Control implementado | Riesgo mitigado | Referencia |
|---|---|---|
| Bearer obligatorio en todos los endpoints protegidos; cookies ignoradas en `/api/v1/`; logout y cambio de clave requieren token válido. | Autenticación rota y abuso de sesiones. | OWASP Top 10 2021 A07; OWASP API Security 2023 API2 |
| Alcance por rol y delegación activa; tareas de funcionarios limitadas a su asignación; cierre y carga de evidencia requieren permisos específicos. | Acceso a objetos o funciones de otra delegación/usuario. | OWASP Top 10 2021 A01; OWASP API Security 2023 API1 y API5 |
| Descarga de evidencias mediante rutas autenticadas y relación comprobada con el compromiso; no se serializan URLs públicas de medios. | Exposición directa de archivos sensibles. | OWASP Top 10 2021 A01 y A05; OWASP API Security 2023 API1 |
| Bloqueo web/móvil compartido, respuesta genérica para cuentas inexistentes/inactivas, expiración y revocación de sesiones. | Fuerza bruta y enumeración de cuentas. | OWASP Top 10 2021 A07; OWASP API Security 2023 API2 |
| Validación de contenido JPEG/PNG real y máximo de 2 MiB antes de guardar. | Archivos manipulados y consumo excesivo por cargas grandes. | OWASP Top 10 2021 A04; OWASP API Security 2023 API4 |
| Las respuestas de archivos son privadas y no-cacheables; tokens y contraseñas no se registran. | Exposición residual en cachés o registros. | OWASP Top 10 2021 A09 |

