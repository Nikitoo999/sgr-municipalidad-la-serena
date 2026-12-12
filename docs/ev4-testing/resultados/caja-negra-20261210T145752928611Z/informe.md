# Informe de caja negra EV4

Inicio UTC: `2026-12-10T14:57:52.928611+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **108.978 s**.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **5** | Fallido: **5** | Bloqueado: **0** | Ejecutadas: **10**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| CN-01 | Login válido | Aprobado | 5.336 s | Confidencialidad, autenticación y OWASP A07. |
| CN-02 | Login incorrecto | Aprobado | 6.830 s | Confidencialidad y OWASP A07. |
| CN-03 | Acceso restringido por roles | Fallido | 16.369 s | Confidencialidad, mínimo privilegio y OWASP A01. |
| CN-04 | Aislamiento entre delegaciones | Aprobado | 7.549 s | Confidencialidad y OWASP A01. |
| CN-05 | Registro de atención válida | Fallido | 15.520 s | Integridad del registro. |
| CN-06 | Validación de formulario incorrecto | Fallido | 16.440 s | Integridad y validación de datos. |
| CN-07 | Creación y asignación de metas | Aprobado | 9.735 s | Integridad y autorización de escritura por rol. |
| CN-08 | Actividad con evidencia | Fallido | 5.909 s | Integridad y separación entre registro y revisión. |
| CN-09 | Consulta de resultados por período | Aprobado | 5.654 s | Integridad de la consulta. |
| CN-10 | Cierre de sesión y protección de rutas | Fallido | 15.472 s | Confidencialidad, gestión de sesión y OWASP A07. |

## CN-01 · Login válido

- Requerimiento: RF-01, autenticación con credenciales válidas.
- Inicio UTC: `2026-12-10T14:57:56.835249+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "clave": "válida de prueba"}`.
- Esperado: Se llega a `/inicio/` y aparece el nombre del funcionario ficticio en el menú de sesión.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Destino /inicio/. Nombre del menú: Funcionario QA.
- Capturas: [CN-01-aprobado](../../evidencias/caja-negra-20261210T145752928611Z/CN-01-aprobado.png).

## CN-02 · Login incorrecto

- Requerimiento: RS-01, rechazo de credenciales inválidas.
- Inicio UTC: `2026-12-10T14:58:02.190632+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "clave": "incorrecta de prueba"}`.
- Esperado: Se presenta un error de autenticación y la vista privada solicita iniciar sesión.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El usuario o la contraseña no son correctos.
- Observado: /inicio/ redirigió al login con next=/inicio/, sin menú privado.
- Capturas: [CN-02-mensaje](../../evidencias/caja-negra-20261210T145752928611Z/CN-02-mensaje.png) · [CN-02-aprobado](../../evidencias/caja-negra-20261210T145752928611Z/CN-02-aprobado.png).

## CN-03 · Acceso restringido por roles

- Requerimiento: RS-02, autorización por perfil.
- Inicio UTC: `2026-12-10T14:58:09.038037+00:00`.
- Entrada registrada: `{"administrador": "qa-administrador", "funcionario": "qa-funcionario", "ruta": "/roles/", "rol": "Rol de catálogo EV4"}`.
- Esperado: El administrador ve el listado. El funcionario no ve el acceso en el menú y la ruta presenta la página de acceso restringido, sin filas del catálogo.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: El administrador vio el rol ficticio en el listado.
- Clasificación: Pendiente de diagnóstico.
- Detalle: TimeoutException: Message: #loginForm
- Capturas: [CN-03-administrador](../../evidencias/caja-negra-20261210T145752928611Z/CN-03-administrador.png) · [CN-03-incidencia](../../evidencias/caja-negra-20261210T145752928611Z/CN-03-incidencia.png).

## CN-04 · Aislamiento entre delegaciones

- Requerimiento: RS-03, aislamiento territorial.
- Inicio UTC: `2026-12-10T14:58:25.424811+00:00`.
- Entrada registrada: `{"usuario": "qa-delegado", "folio_norte": "ATN-0001", "folio_sur": "ATN-0002"}`.
- Esperado: Se puede consultar la atención de QA Norte. La búsqueda de QA Sur no devuelve filas y el detalle se deniega sin mostrar datos del registro.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: ATN-0001 se pudo listar y consultar.
- Observado: ATN-0002 no apareció en búsqueda. Su detalle respondió HTTP 403.
- Capturas: [CN-04-delegacion-autorizada](../../evidencias/caja-negra-20261210T145752928611Z/CN-04-delegacion-autorizada.png) · [CN-04-busqueda-sin-filas](../../evidencias/caja-negra-20261210T145752928611Z/CN-04-busqueda-sin-filas.png) · [CN-04-aprobado](../../evidencias/caja-negra-20261210T145752928611Z/CN-04-aprobado.png).

## CN-05 · Registro de atención válida

- Requerimiento: RF-02, alta de atención con folio único.
- Inicio UTC: `2026-12-10T14:58:32.998394+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "nombre": "Solicitante EV4 Válido", "rut": "99.000.021-2", "contacto": "+56900000001", "tipo": "Orientación QA", "subtipo": "Consulta ficticia", "descripcion": "Solicitud ficticia de orientación EV4"}`.
- Esperado: Aparece exactamente una fila del caso con folio en formato `ATN-####` y su detalle muestra los datos ingresados.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Clasificación: Pendiente de diagnóstico.
- Detalle: TimeoutException: Message: La atención válida debe volver al listado
- Capturas: [CN-05-incidencia](../../evidencias/caja-negra-20261210T145752928611Z/CN-05-incidencia.png).

## CN-06 · Validación de formulario incorrecto

- Requerimiento: RF-03, validación de la descripción de una atención.
- Inicio UTC: `2026-12-10T14:58:48.538364+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "nombre": "Solicitante EV4 Inválido", "rut": "99.000.022-0", "contacto": "+56900000001", "tipo": "Orientación QA", "subtipo": "Consulta ficticia", "descripcion": "Corta"}`.
- Esperado: Se informa el mínimo de diez caracteres, no aparece un folio de éxito y la búsqueda no muestra una atención nueva.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Clasificación: Pendiente de diagnóstico.
- Detalle: TimeoutException: Message: #id_description-e
- Capturas: [CN-06-incidencia](../../evidencias/caja-negra-20261210T145752928611Z/CN-06-incidencia.png).

## CN-07 · Creación y asignación de metas

- Requerimiento: RF-04, gestión de metas institucionales y asignación de matrices.
- Inicio UTC: `2026-12-10T14:59:04.995544+00:00`.
- Entrada registrada: `{"usuario": "qa-administrador", "periodo": "QA B", "delegacion": "QA Norte", "cargo": "Cargo evaluable QA", "funcionario": "Funcionario QA", "meta": "Meta EV4 QA", "indicador": "Visitas QA", "unidad": "visitas", "base": 0, "objetivo": "25,00", "ponderacion": "35,00 %", "meta_matriz": "10,00"}`.
- Esperado: El detalle de la meta muestra el indicador con objetivo 25,00. La asignación informa un funcionario nuevo y la columna Meta de Cumplimiento muestra 10,00 para el ítem del funcionario.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Visitas QA · 25,00 visitas (línea base 0,00)
- Observado: Meta guardada.
- Observado: Funcionarios asignados: 1. Ya asignados: 0.
- Observado: Cumplimiento muestra Visitas de prueba con meta 10,00.
- Capturas: [CN-07-meta-creada](../../evidencias/caja-negra-20261210T145752928611Z/CN-07-meta-creada.png) · [CN-07-asignacion](../../evidencias/caja-negra-20261210T145752928611Z/CN-07-asignacion.png) · [CN-07-aprobado](../../evidencias/caja-negra-20261210T145752928611Z/CN-07-aprobado.png).

## CN-08 · Actividad con evidencia

- Requerimiento: RF-05, registro de actividad y revisión de respaldo.
- Inicio UTC: `2026-12-10T14:59:14.749588+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "revisor": "qa-revisor", "actividad": "Visita EV4 QA", "fecha": "2026-12-10", "item": "Visitas de prueba", "contacto": "Contacto QA", "telefono": "+56900000001", "archivo": "evidencia-ficticia-ev4.pdf", "bytes": 597}`.
- Esperado: La actividad conserva el vínculo con el PDF y el estado cambia de pendiente a aprobado después de la revisión.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Clasificación: Pendiente de diagnóstico.
- Detalle: AssertionError: Fecha de Agenda no ingresada
- Capturas: [CN-08-incidencia](../../evidencias/caja-negra-20261210T145752928611Z/CN-08-incidencia.png).

## CN-09 · Consulta de resultados por período

- Requerimiento: RF-06, consistencia de los resultados con el período activo.
- Inicio UTC: `2026-12-10T14:59:20.678645+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "periodo_a": "QA A", "periodo_b": "QA B", "resultados": ["40,00 %", "80,00 %"]}`.
- Esperado: QA A muestra 40,00 % y QA B, 80,00 %. Tras recargar permanecen QA B y su resultado.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: QA A: Cumplimiento: 40,00 %.
- Observado: QA B: Cumplimiento: 80,00 %.
- Observado: Después de recargar permanecieron QA B y su 80,00 %.
- Capturas: [CN-09-periodo-a](../../evidencias/caja-negra-20261210T145752928611Z/CN-09-periodo-a.png) · [CN-09-periodo-b](../../evidencias/caja-negra-20261210T145752928611Z/CN-09-periodo-b.png) · [CN-09-aprobado](../../evidencias/caja-negra-20261210T145752928611Z/CN-09-aprobado.png).

## CN-10 · Cierre de sesión y protección de rutas

- Requerimiento: RS-04, terminación de sesión.
- Inicio UTC: `2026-12-10T14:59:26.353454+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "rutas": ["/inicio/", "/atenciones/"], "accion": "Salir desde el menú de usuario"}`.
- Esperado: Ambas rutas llevan al inicio de sesión y ninguna muestra datos privados.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Clasificación: Pendiente de diagnóstico.
- Detalle: TimeoutException: Message: #loginForm
- Capturas: [CN-10-incidencia](../../evidencias/caja-negra-20261210T145752928611Z/CN-10-incidencia.png).
