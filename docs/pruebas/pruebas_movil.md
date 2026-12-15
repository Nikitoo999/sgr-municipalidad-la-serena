# Prueba manual de la PWA móvil

Requisitos:

- Ejecutar `python manage.py seed_demo`.
- Abrir `/movil/` por HTTPS o `http://localhost`.
- Probar con anchos de 320, 360 y 390 px.

## Usuarios

| Usuario | Clave | Validación |
|---|---|---|
| `delegado@example.test` | `Demo2026!` | Cierra un compromiso con código y foto. |
| `funcionario@example.test` | `Demo2026!` | Sube evidencia a una actividad de una tarea. |

## Checklist

- [ ] El login muestra el mensaje de la API y el bloqueo 429.
- [ ] El cambio obligatorio impide navegar a otras pantallas.
- [x] La lista muestra resumen, filtros, búsqueda y carga más.
- [x] El detalle muestra todos los datos, código visible, historial, comentarios y evidencias.
- [x] La cámara acepta solo JPEG/PNG, muestra vista previa y comprime antes de enviar.
- [ ] Un fallo de red conserva la foto y ofrece Reintentar.
- [x] El botón de cierre aparece solo cuando `puede_cerrar` es verdadero.
- [x] Un compromiso de tarea muestra el motivo y nunca ofrece cierre desde móvil.
- [x] Perfil y cerrar sesión eliminan el token local.
- [x] La PWA descarga evidencias con Bearer y no envía cookies a la API.
- [x] No hay scroll horizontal a 320, 360 ni 390 px.
- [ ] La instalación muestra nombre, iconos y abre en modo standalone.

## Resultado local

Validado con Chromium en `http://localhost`:

- `delegado@example.test` cerró `TUB-00001` con código y foto; el resumen pasó
  de 5 a 4 compromisos abiertos.
- `funcionario@example.test` subió una evidencia al compromiso de tarea
  `TUB-00009`; el detalle mostró la foto y el estado pendiente de revisión.
- En el smoke test aislado, la PWA subió una imagen sintética al compromiso
  `TUB-00001` y la volvió a mostrar desde una URL temporal; la descarga envió
  Bearer y no envió cookies.
- El service worker quedó registrado con alcance `/movil/` y caché
  `sgr-movil-v4`.
- Los anchos 320, 360 y 390 px no tuvieron scroll horizontal; los botones
  midieron 48 px y los inputs 16 px.
