# Informe de caja negra EV4

Inicio UTC: `2026-12-10T15:33:36.195235+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **82.967 s**.
Plan ejecutado: [plan vigente](../../plan-de-pruebas.md) · SHA-256 `f617285a013d4174ad565d517a405a3ef3cb7e28cf466aef93fca65415cb816a`.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **10** | Fallido: **0** | Bloqueado: **0** | Ejecutadas: **10**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| CN-01 | Login válido | Aprobado | 5.521 s | Confidencialidad, autenticación y OWASP A07. |
| CN-02 | Login incorrecto | Aprobado | 6.163 s | Confidencialidad y OWASP A07. |
| CN-03 | Acceso restringido por roles | Aprobado | 7.084 s | Confidencialidad, mínimo privilegio y OWASP A01. |
| CN-04 | Aislamiento entre delegaciones | Aprobado | 7.270 s | Confidencialidad y OWASP A01. |
| CN-05 | Registro de atención válida | Aprobado | 6.847 s | Integridad del registro. |
| CN-06 | Validación de formulario incorrecto | Aprobado | 7.561 s | Integridad y validación de datos. |
| CN-07 | Creación y asignación de metas | Aprobado | 8.379 s | Integridad y autorización de escritura por rol. |
| CN-08 | Actividad con evidencia | Aprobado | 17.033 s | Integridad y separación entre registro y revisión. |
| CN-09 | Consulta de resultados por período | Aprobado | 6.294 s | Integridad de la consulta. |
| CN-10 | Cierre de sesión y protección de rutas | Aprobado | 6.322 s | Confidencialidad, gestión de sesión y OWASP A07. |

## CN-01 · Login válido

- Requerimiento: RF-01, autenticación con credenciales válidas.
- Inicio UTC: `2026-12-10T15:33:40.433562+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "clave": "válida de prueba"}`.
- Esperado: Se llega a `/inicio/` y aparece el nombre del funcionario ficticio en el menú de sesión.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Destino /inicio/. Nombre del menú: Funcionario QA.
- Capturas: [CN-01-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-01-aprobado.png).

## CN-02 · Login incorrecto

- Requerimiento: RS-01, rechazo de credenciales inválidas.
- Inicio UTC: `2026-12-10T15:33:45.974650+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "clave": "incorrecta de prueba"}`.
- Esperado: Se presenta un error de autenticación y la vista privada solicita iniciar sesión.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El usuario o la contraseña no son correctos.
- Observado: /inicio/ redirigió al login con next=/inicio/, sin menú privado.
- Capturas: [CN-02-mensaje](../../evidencias/caja-negra-20261210T153336195235Z/CN-02-mensaje.png) · [CN-02-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-02-aprobado.png).

## CN-03 · Acceso restringido por roles

- Requerimiento: RS-02, autorización por perfil.
- Inicio UTC: `2026-12-10T15:33:52.155187+00:00`.
- Entrada registrada: `{"administrador": "qa-administrador", "funcionario": "qa-funcionario", "ruta": "/roles/", "rol": "Rol de catálogo EV4"}`.
- Esperado: El administrador ve el listado. El funcionario no ve el acceso en el menú y la ruta presenta la página de acceso restringido, sin filas del catálogo.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El administrador vio el rol ficticio en el listado.
- Observado: El menú del funcionario omitió Roles. La ruta respondió 403 sin el rol ficticio.
- Capturas: [CN-03-administrador](../../evidencias/caja-negra-20261210T153336195235Z/CN-03-administrador.png) · [CN-03-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-03-aprobado.png).

## CN-04 · Aislamiento entre delegaciones

- Requerimiento: RS-03, aislamiento territorial.
- Inicio UTC: `2026-12-10T15:33:59.259850+00:00`.
- Entrada registrada: `{"usuario": "qa-delegado", "folio_norte": "ATN-0001", "folio_sur": "ATN-0002"}`.
- Esperado: Se puede consultar la atención de QA Norte. La búsqueda de QA Sur no devuelve filas y el detalle se deniega sin mostrar datos del registro.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: ATN-0001 se pudo listar y consultar.
- Observado: ATN-0002 no apareció en búsqueda. Su detalle respondió HTTP 403.
- Capturas: [CN-04-delegacion-autorizada](../../evidencias/caja-negra-20261210T153336195235Z/CN-04-delegacion-autorizada.png) · [CN-04-busqueda-sin-filas](../../evidencias/caja-negra-20261210T153336195235Z/CN-04-busqueda-sin-filas.png) · [CN-04-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-04-aprobado.png).

## CN-05 · Registro de atención válida

- Requerimiento: RF-02, alta de atención con folio único.
- Inicio UTC: `2026-12-10T15:34:06.549685+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "nombre": "Persona Ficticia Válida", "rut": "99.000.021-2", "contacto": "+56900000001", "tipo": "Orientación QA", "subtipo": "Consulta ficticia", "descripcion": "Solicitud ficticia de orientación EV4"}`.
- Esperado: Aparece exactamente una fila del caso con folio en formato `ATN-####` y su detalle muestra los datos ingresados.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Atención ATN-0003 ingresada correctamente en QANORTE | Delegación QA Norte. La fecha y la hora se asignaron automáticamente.
- Observado: ATN-0003 corresponde a una sola fila. El detalle conserva solicitante, RUT, teléfono, tipo, subtipo y descripción.
- Capturas: [CN-05-busqueda-por-folio](../../evidencias/caja-negra-20261210T153336195235Z/CN-05-busqueda-por-folio.png) · [CN-05-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-05-aprobado.png).

## CN-06 · Validación de formulario incorrecto

- Requerimiento: RF-03, validación de la descripción de una atención.
- Inicio UTC: `2026-12-10T15:34:13.418168+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "nombre": "Persona Ficticia Negativa", "rut": "99.000.022-0", "contacto": "+56900000001", "tipo": "Orientación QA", "subtipo": "Consulta ficticia", "descripcion": "Corta"}`.
- Esperado: Se informa el mínimo de diez caracteres, no aparece un folio de éxito y la búsqueda no muestra una atención nueva.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Describe la solicitud con al menos 10 caracteres.
- Observado: La búsqueda del solicitante no devolvió filas ni folio.
- Capturas: [CN-06-validacion](../../evidencias/caja-negra-20261210T153336195235Z/CN-06-validacion.png) · [CN-06-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-06-aprobado.png).

## CN-07 · Creación y asignación de metas

- Requerimiento: RF-04, gestión de metas institucionales y asignación de matrices.
- Inicio UTC: `2026-12-10T15:34:20.997605+00:00`.
- Entrada registrada: `{"usuario": "qa-administrador", "periodo": "QA B", "delegacion": "QA Norte", "cargo": "Cargo evaluable QA", "funcionario": "Funcionario QA", "meta": "Meta EV4 QA", "indicador": "Visitas QA", "unidad": "visitas", "base": 0, "objetivo": "25,00", "ponderacion": "35,00 %", "meta_matriz": "10,00"}`.
- Esperado: El detalle de la meta muestra el indicador con objetivo 25,00. La asignación informa un funcionario nuevo y la columna Meta de Cumplimiento muestra 10,00 para el ítem del funcionario.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Visitas QA · 25,00 visitas (línea base 0,00)
- Observado: Meta guardada.
- Observado: Funcionarios asignados: 1. Ya asignados: 0.
- Observado: Cumplimiento muestra Visitas de prueba con meta 10,00.
- Capturas: [CN-07-meta-creada](../../evidencias/caja-negra-20261210T153336195235Z/CN-07-meta-creada.png) · [CN-07-asignacion](../../evidencias/caja-negra-20261210T153336195235Z/CN-07-asignacion.png) · [CN-07-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-07-aprobado.png).

## CN-08 · Actividad con evidencia

- Requerimiento: RF-05, registro de actividad y revisión de evidencia exclusivamente fotográfica en JPEG o PNG.
- Inicio UTC: `2026-12-10T15:34:29.401757+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "revisor": "qa-revisor", "fecha": "2026-12-10", "item": "Visitas de prueba", "contacto": "Contacto QA", "telefono": "+56900000001", "archivos": [{"actividad": "Visita EV4 QA JPEG", "formato": "JPEG", "archivo": "foto-ev4.jpeg", "bytes": 708}, {"actividad": "Visita EV4 QA PNG", "formato": "PNG", "archivo": "foto-ev4.png", "bytes": 179}, {"actividad": "Visita EV4 QA PDF", "formato": "PDF", "archivo": "documento-ev4.pdf", "bytes": 597}]}`.
- Esperado: El selector anuncia JPEG y PNG. Ambos archivos se guardan con enlace en su actividad y pasan de «Sin validar» a «Validada» tras la revisión. El PDF se rechaza con un mensaje de archivo no válido y su actividad queda sin adjunto ni revisión disponible.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Actividad registrada en TAR-00001.
- Observado: Actividad registrada en TAR-00001.
- Observado: Actividad registrada en TAR-00001.
- Observado: Evidencia guardada en TAR-00001.
- Observado: JPEG: foto-ev4.jpeg tiene enlace visible y estado «Sin validar».
- Observado: Evidencia guardada en TAR-00001.
- Observado: PNG: foto-ev4.png tiene enlace visible y estado «Sin validar».
- Observado: No se pudo subir la evidencia: Envíe una imagen válida. El fichero que ha enviado no era una imagen o se trataba de una imagen corrupta.
- Observado: La actividad del PDF quedó sin enlace de archivo.
- Observado: La actividad del PDF tampoco ofrece una opción de revisión al verificador.
- Observado: Evidencia de TAR-00001 validada.
- Observado: JPEG: foto-ev4.jpeg tiene enlace visible y estado «Validada».
- Observado: Evidencia de TAR-00001 validada.
- Observado: PNG: foto-ev4.png tiene enlace visible y estado «Validada».
- Capturas: [CN-08-jpeg-en-revision](../../evidencias/caja-negra-20261210T153336195235Z/CN-08-jpeg-en-revision.png) · [CN-08-png-en-revision](../../evidencias/caja-negra-20261210T153336195235Z/CN-08-png-en-revision.png) · [CN-08-pdf-rechazado](../../evidencias/caja-negra-20261210T153336195235Z/CN-08-pdf-rechazado.png) · [CN-08-jpeg-validada](../../evidencias/caja-negra-20261210T153336195235Z/CN-08-jpeg-validada.png) · [CN-08-png-validada](../../evidencias/caja-negra-20261210T153336195235Z/CN-08-png-validada.png) · [CN-08-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-08-aprobado.png).

## CN-09 · Consulta de resultados por período

- Requerimiento: RF-06, consistencia de los resultados con el período activo.
- Inicio UTC: `2026-12-10T15:34:46.454483+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "periodo_a": "QA A", "periodo_b": "QA B", "resultados": ["40,00 %", "80,00 %"]}`.
- Esperado: QA A muestra 40,00 % y QA B, 80,00 %. Tras recargar permanecen QA B y su resultado.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: QA A: Cumplimiento: 40,00 %.
- Observado: QA B: Cumplimiento: 80,00 %.
- Observado: Después de recargar permanecieron QA B y su 80,00 %.
- Capturas: [CN-09-periodo-a](../../evidencias/caja-negra-20261210T153336195235Z/CN-09-periodo-a.png) · [CN-09-periodo-b](../../evidencias/caja-negra-20261210T153336195235Z/CN-09-periodo-b.png) · [CN-09-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-09-aprobado.png).

## CN-10 · Cierre de sesión y protección de rutas

- Requerimiento: RS-04, terminación de sesión.
- Inicio UTC: `2026-12-10T15:34:52.769740+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "rutas": ["/inicio/", "/atenciones/"], "accion": "Salir desde el menú de usuario"}`.
- Esperado: Ambas rutas llevan al inicio de sesión y ninguna muestra datos privados.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El cierre se ejecutó con Salir desde el menú, tras verificar acceso a ambas vistas.
- Observado: /inicio/ redirigió al login con next=/inicio/, sin menú privado.
- Observado: /atenciones/ redirigió al login con next=/atenciones/, sin menú privado.
- Capturas: [CN-10-ruta-protegida-1](../../evidencias/caja-negra-20261210T153336195235Z/CN-10-ruta-protegida-1.png) · [CN-10-ruta-protegida-2](../../evidencias/caja-negra-20261210T153336195235Z/CN-10-ruta-protegida-2.png) · [CN-10-aprobado](../../evidencias/caja-negra-20261210T153336195235Z/CN-10-aprobado.png).
