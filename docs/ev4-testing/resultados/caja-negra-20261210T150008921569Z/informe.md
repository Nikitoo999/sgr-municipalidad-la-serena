# Informe de caja negra EV4

Inicio UTC: `2026-12-10T15:00:08.921569+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **44.585 s**.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **4** | Fallido: **1** | Bloqueado: **0** | Ejecutadas: **5**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| CN-03 | Acceso restringido por roles | Aprobado | 7.307 s | Confidencialidad, mínimo privilegio y OWASP A01. |
| CN-05 | Registro de atención válida | Aprobado | 7.991 s | Integridad del registro. |
| CN-06 | Validación de formulario incorrecto | Aprobado | 7.423 s | Integridad y validación de datos. |
| CN-08 | Actividad con evidencia | Fallido | 11.579 s | Integridad y separación entre registro y revisión. |
| CN-10 | Cierre de sesión y protección de rutas | Aprobado | 6.193 s | Confidencialidad, gestión de sesión y OWASP A07. |

## CN-03 · Acceso restringido por roles

- Requerimiento: RS-02, autorización por perfil.
- Inicio UTC: `2026-12-10T15:00:12.832249+00:00`.
- Entrada registrada: `{"administrador": "qa-administrador", "funcionario": "qa-funcionario", "ruta": "/roles/", "rol": "Rol de catálogo EV4"}`.
- Esperado: El administrador ve el listado. El funcionario no ve el acceso en el menú y la ruta presenta la página de acceso restringido, sin filas del catálogo.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El administrador vio el rol ficticio en el listado.
- Observado: El menú del funcionario omitió Roles. La ruta respondió 403 sin el rol ficticio.
- Capturas: [CN-03-administrador](../../evidencias/caja-negra-20261210T150008921569Z/CN-03-administrador.png) · [CN-03-aprobado](../../evidencias/caja-negra-20261210T150008921569Z/CN-03-aprobado.png).

## CN-05 · Registro de atención válida

- Requerimiento: RF-02, alta de atención con folio único.
- Inicio UTC: `2026-12-10T15:00:20.161777+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "nombre": "Persona Ficticia Válida", "rut": "99.000.021-2", "contacto": "+56900000001", "tipo": "Orientación QA", "subtipo": "Consulta ficticia", "descripcion": "Solicitud ficticia de orientación EV4"}`.
- Esperado: Aparece exactamente una fila del caso con folio en formato `ATN-####` y su detalle muestra los datos ingresados.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Atención ATN-0001 ingresada correctamente en QANORTE | Delegación QA Norte. La fecha y la hora se asignaron automáticamente.
- Observado: ATN-0001 corresponde a una sola fila. El detalle conserva solicitante y descripción.
- Capturas: [CN-05-busqueda-por-folio](../../evidencias/caja-negra-20261210T150008921569Z/CN-05-busqueda-por-folio.png) · [CN-05-aprobado](../../evidencias/caja-negra-20261210T150008921569Z/CN-05-aprobado.png).

## CN-06 · Validación de formulario incorrecto

- Requerimiento: RF-03, validación de la descripción de una atención.
- Inicio UTC: `2026-12-10T15:00:28.171594+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "nombre": "Persona Ficticia Negativa", "rut": "99.000.022-0", "contacto": "+56900000001", "tipo": "Orientación QA", "subtipo": "Consulta ficticia", "descripcion": "Corta"}`.
- Esperado: Se informa el mínimo de diez caracteres, no aparece un folio de éxito y la búsqueda no muestra una atención nueva.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Describe la solicitud con al menos 10 caracteres.
- Observado: La búsqueda del solicitante no devolvió filas ni folio.
- Capturas: [CN-06-validacion](../../evidencias/caja-negra-20261210T150008921569Z/CN-06-validacion.png) · [CN-06-aprobado](../../evidencias/caja-negra-20261210T150008921569Z/CN-06-aprobado.png).

## CN-08 · Actividad con evidencia

- Requerimiento: RF-05, registro de actividad y revisión de respaldo.
- Inicio UTC: `2026-12-10T15:00:35.612629+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "revisor": "qa-revisor", "actividad": "Visita EV4 QA", "fecha": "2026-12-10", "item": "Visitas de prueba", "contacto": "Contacto QA", "telefono": "+56900000001", "archivo": "evidencia-ficticia-ev4.pdf", "bytes": 597, "control_adicional": "control-ficticio-ev4.png"}`.
- Esperado: La actividad conserva el vínculo con el PDF y el estado cambia de pendiente a aprobado después de la revisión.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Actividad registrada en TAR-00001.
- Observado: Actividad registrada. El selector de Agenda anuncia formatos: image/png,image/jpeg.
- Observado: No se pudo subir la evidencia: Envíe una imagen válida. El fichero que ha enviado no era una imagen o se trataba de una imagen corrupta.
- Observado: Evidencia guardada en TAR-00001.
- Observado: Evidencia de TAR-00001 validada.
- Observado: La evidencia tiene enlace visible y pasó de Sin validar a Validada.
- Clasificación: Divergencia funcional reproducida.
- Detalle: PlannedMismatch: El PDF válido previsto se rechazó: No se pudo subir la evidencia: Envíe una imagen válida. El fichero que ha enviado no era una imagen o se trataba de una imagen corrupta.
- Capturas: [CN-08-pdf-rechazado](../../evidencias/caja-negra-20261210T150008921569Z/CN-08-pdf-rechazado.png) · [CN-08-evidencia-pendiente](../../evidencias/caja-negra-20261210T150008921569Z/CN-08-evidencia-pendiente.png) · [CN-08-control-png-validado](../../evidencias/caja-negra-20261210T150008921569Z/CN-08-control-png-validado.png) · [CN-08-incidencia](../../evidencias/caja-negra-20261210T150008921569Z/CN-08-incidencia.png).

## CN-10 · Cierre de sesión y protección de rutas

- Requerimiento: RS-04, terminación de sesión.
- Inicio UTC: `2026-12-10T15:00:47.212354+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "rutas": ["/inicio/", "/atenciones/"], "accion": "Salir desde el menú de usuario"}`.
- Esperado: Ambas rutas llevan al inicio de sesión y ninguna muestra datos privados.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El cierre se ejecutó con Salir desde el menú, tras verificar acceso a ambas vistas.
- Observado: /inicio/ redirigió al login con next=/inicio/, sin menú privado.
- Observado: /atenciones/ redirigió al login con next=/atenciones/, sin menú privado.
- Capturas: [CN-10-ruta-protegida-1](../../evidencias/caja-negra-20261210T150008921569Z/CN-10-ruta-protegida-1.png) · [CN-10-ruta-protegida-2](../../evidencias/caja-negra-20261210T150008921569Z/CN-10-ruta-protegida-2.png) · [CN-10-aprobado](../../evidencias/caja-negra-20261210T150008921569Z/CN-10-aprobado.png).
