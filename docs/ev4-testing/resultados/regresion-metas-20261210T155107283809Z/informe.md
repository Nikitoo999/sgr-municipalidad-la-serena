# Regresión de metas y tableros · EV4

Inicio UTC: `2026-12-10T15:51:07.283809+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **29.739 s**.
Plan ejecutado: [plan vigente](../../plan-de-pruebas.md) · SHA-256 `f617285a013d4174ad565d517a405a3ef3cb7e28cf466aef93fca65415cb816a`.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **2** | Fallido: **2** | Bloqueado: **0** | Ejecutadas: **4**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| MD-01 | Cabecera estrecha | Fallido | 5.966 s | Usabilidad y acceso a los controles. |
| MD-02 | Controles de formularios | Fallido | 5.628 s | Usabilidad de los formularios. |
| MD-03 | Rótulo del cumplimiento personal | Aprobado | 7.722 s | Integridad de la presentación. |
| MD-04 | Rótulo de registros prioritarios | Aprobado | 6.096 s | Integridad de los indicadores. |

## MD-01 · Cabecera estrecha

- Requerimiento: Controles de la cabecera accesibles en pantalla estrecha.
- Inicio UTC: `2026-12-10T15:51:11.228598+00:00`.
- Entrada registrada: `{"perfil": "Administrador QA", "anchos_css": [320, 390]}`.
- Esperado: A 320 y 390 px no hay desborde horizontal. Menú, delegación, período, avisos y perfil quedan dentro de la ventana.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Medidas CSS: `[{"container": {"left": 0, "right": 320}, "controls": {"#ctxSel": {"left": 112.390625, "right": 177.390625, "width": 65}, "#menuBtn": {"left": 8, "right": 44, "width": 36}, "#periodSel": {"left": 200.390625, "right": 256.390625, "width": 56}, "#userMenuBtn": {"left": 297.390625, "right": 329.390625, "width": 32}, ".bell-link": {"left": 261.390625, "right": 293.390625, "width": 32}}, "page": 329, "viewport": 320}]`.
- Clasificación: Pendiente de diagnóstico.
- Detalle: AssertionError: {'container': {'left': 0, 'right': 320}, 'controls': {'#ctxSel': {'left': 112.390625, 'right': 177.390625, 'width': 65}, '#menuBtn': {'left': 8, 'right': 44, 'width': 36}, '#periodSel': {'left': 200.390625, 'right': 256.390625, 'width': 56}, '#userMenuBtn': {'left': 297.390625, 'right': 329.390625, 'width': 32}, '.bell-link': {'left': 261.390625, 'right': 293.390625, 'width': 32}}, 'page': 329, 'viewport': 320}
- Capturas: [MD-01-incidencia](../../evidencias/regresion-metas-20261210T155107283809Z/MD-01-incidencia.png).

## MD-02 · Controles de formularios

- Requerimiento: Formularios de metas utilizables a distintos tamaños.
- Inicio UTC: `2026-12-10T15:51:17.214047+00:00`.
- Entrada registrada: `{"perfil": "Administrador QA", "anchos_css": [320, 390, 768], "rutas": ["/metas-institucionales/nueva/", "/metas-institucionales/asignar/"]}`.
- Esperado: Descripción, cargo y funcionario quedan dentro de la tarjeta a 320, 390 y 768 px.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Medidas CSS: `[{"form": "creacion", "container": {"left": 16, "right": 304}, "controls": {"#id_description": {"left": 41, "right": 279, "width": 238}}, "page": 329, "viewport": 320}]`.
- Clasificación: Pendiente de diagnóstico.
- Detalle: AssertionError: {'container': {'left': 16, 'right': 304}, 'controls': {'#id_description': {'left': 41, 'right': 279, 'width': 238}}, 'page': 329, 'viewport': 320}
- Capturas: [MD-02-incidencia](../../evidencias/regresion-metas-20261210T155107283809Z/MD-02-incidencia.png).

## MD-03 · Rótulo del cumplimiento personal

- Requerimiento: Presentación de cumplimiento coherente con el alcance del perfil.
- Inicio UTC: `2026-12-10T15:51:22.860931+00:00`.
- Entrada registrada: `{"periodo": "QA B", "perfiles": ["Funcionario QA", "Administrador QA"]}`.
- Esperado: El funcionario ve su resultado personal. El administrador ve el resumen municipal y el puntaje de equipo.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Funcionario: Cumplimiento: 80,00 % y ausencia del resumen de equipo.
- Observado: Administrador: resumen municipal y «Puntaje del equipo: 80,00 %».
- Capturas: [MD-03-personal](../../evidencias/regresion-metas-20261210T155107283809Z/MD-03-personal.png) · [MD-03-equipo](../../evidencias/regresion-metas-20261210T155107283809Z/MD-03-equipo.png) · [MD-03-aprobado](../../evidencias/regresion-metas-20261210T155107283809Z/MD-03-aprobado.png).

## MD-04 · Rótulo de registros prioritarios

- Requerimiento: El texto de Inicio debe representar el conteo de prioridades del período.
- Inicio UTC: `2026-12-10T15:51:30.602822+00:00`.
- Entrada registrada: `{"periodos": ["QA B en curso", "QA A cerrado"], "registros": ["Atención abierta prioritaria", "Tubo abierto prioritario", "Atención resuelta prioritaria de control"]}`.
- Esperado: Inicio rotula registros abiertos con prioridad, muestra el total del período y ofrece el enlace cuando hay tubos activos.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: QA B (En curso): «Registros abiertos con prioridad · 2 · Ver tubos prioritarios». Tarjeta KPI: 2.
- Observado: QA A (Cerrado): «Registros abiertos con prioridad · 1». Tarjeta KPI: 1.
- Capturas: [MD-04-prioridad-b](../../evidencias/regresion-metas-20261210T155107283809Z/MD-04-prioridad-b.png) · [MD-04-prioridad-a](../../evidencias/regresion-metas-20261210T155107283809Z/MD-04-prioridad-a.png) · [MD-04-aprobado](../../evidencias/regresion-metas-20261210T155107283809Z/MD-04-aprobado.png).
