# API móvil – SGR Municipalidad de La Serena

Contrato de la API JSON consumida por la PWA móvil (`/movil/`).

Base path: `/api/v1/`
Formato de respuesta: `{"ok": bool, "code": str, "message": str, "errors": {campo: [mensajes]}}`
Autenticación: `Authorization: Bearer <token>` (el token es la clave de sesión Django).
Todos los textos de la UI y códigos de error están en español de Chile (es-CL).

## Autenticación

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

**Errores:** 401 `credenciales_invalidas`, 401 `cuenta_inactiva`, 429 (bloqueo por intentos).

### POST /api/v1/auth/logout/
Cierra la sesión y elimina el token.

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

**Errores:** 400 `errores_validacion` con `errors.clave_actual`, `errors.nueva_clave`, `errors.confirmar_clave`.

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
  "proof_image_url": "/media/tubos/...",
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
lógicamente no se incluyen.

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

---

## Códigos de error

| Código | Significado |
|--------|-------------|
| `credenciales_invalidas` | Usuario o contraseña incorrectos |
| `cuenta_inactiva` | La cuenta está desactivada |
| `no_autenticado` | Token faltante o inválido (401) |
| `token_invalido` | Token no válido (401) |
| `errores_validacion` | Errores de campo (400) |
| `json_invalido` | Cuerpo JSON mal formado (400) |
| `campos_requeridos` | Faltan campos obligatorios (400) |
| `no_encontrado` | Recurso no encontrado (404) |
| `sin_acceso` | Sin permiso para el recurso (403) |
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

**Cámara:** pantalla de subir evidencia y cierre usan `<input type="file" accept="image/*" capture="environment">` para abrir la cámara del dispositivo.

**Imágenes:** antes de subir, la app valida JPEG/PNG, muestra una vista previa y reduce el lado mayor a aproximadamente 1600 px. Ajusta la calidad JPEG hasta quedar bajo 1,8 MB y conserva la foto seleccionada si ocurre un fallo de red.

