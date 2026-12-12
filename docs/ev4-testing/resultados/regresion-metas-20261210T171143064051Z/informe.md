# Regresión de metas y tableros · EV4

Inicio UTC: `2026-12-10T17:11:43.064051+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **36.241 s**.
Plan ejecutado: [plan vigente](../../plan-de-pruebas.md) · SHA-256 `f617285a013d4174ad565d517a405a3ef3cb7e28cf466aef93fca65415cb816a`.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **3** | Fallido: **1** | Bloqueado: **0** | Ejecutadas: **4**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| MD-01 | Cabecera estrecha | Fallido | 11.036 s | Usabilidad y acceso a los controles. |
| MD-02 | Controles de formularios | Aprobado | 6.774 s | Usabilidad de los formularios. |
| MD-03 | Rótulo del cumplimiento personal | Aprobado | 7.938 s | Integridad de la presentación. |
| MD-04 | Rótulo de registros prioritarios | Aprobado | 6.238 s | Integridad de los indicadores. |

## MD-01 · Cabecera estrecha

- Requerimiento: Controles de la cabecera accesibles en pantalla estrecha.
- Inicio UTC: `2026-12-10T17:11:46.943465+00:00`.
- Entrada registrada: `{"perfil": "Administrador QA", "anchos_css": [320, 390, 1024, 1440], "codigos": {"canonico": ["DEL01", "DEL02"], "largo": ["QANORTE", "QASUR"]}}`.
- Esperado: A 320 y 390 px no hay desborde horizontal con códigos DELnn y con códigos largos admitidos. Menú, delegación, período, avisos y perfil quedan visibles.
- Estado: **Fallido**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: canonico, 320 px: navegación, delegación, período, avisos y perfil operativos.
- Observado: canonico, 390 px: navegación, delegación, período, avisos y perfil operativos.
- Observado: canonico, 1024 px: página de 1009 px, fuera de ventana: [].
- Observado: canonico, 1440 px: página de 1425 px, fuera de ventana: [].
- Observado: largo, 320 px: página de 329 px, fuera de ventana: ['#userMenuBtn'].
- Observado: largo, 390 px: navegación, delegación, período, avisos y perfil operativos.
- Observado: largo, 1024 px: página de 1009 px, fuera de ventana: [].
- Observado: largo, 1440 px: página de 1425 px, fuera de ventana: [].
- Medidas CSS: `[{"variant": "canonico", "container": {"left": 0, "right": 320}, "controls": {"#ctxSel": {"left": 120, "right": 160, "width": 40}, "#menuBtn": {"left": 8, "right": 44, "width": 36}, "#periodSel": {"left": 183, "right": 239, "width": 56}, "#userMenuBtn": {"left": 280, "right": 312, "width": 32}, ".bell-link": {"left": 244, "right": 276, "width": 32}}, "delegationFlex": "0 0 auto", "page": 320, "viewport": 320}, {"variant": "canonico", "container": {"left": 0, "right": 390}, "controls": {"#ctxSel": {"left": 156.3125, "right": 196.3125, "width": 40}, "#menuBtn": {"left": 8, "right": 44, "width": 36}, "#periodSel": {"left": 219.3125, "right": 309, "width": 89.6875}, "#userMenuBtn": {"left": 350, "right": 382, "width": 32}, ".bell-link": {"left": 314, "right": 346, "width": 32}}, "delegationFlex": "0 0 auto", "page": 390, "viewport": 390}, {"variant": "canonico", "container": {"left": 0, "right": 1009}, "controls": {"#ctxSel": {"left": 553.53125, "right": 593.53125, "width": 40}, "#periodSel": {"left": 633.53125, "right": 726.53125, "width": 93}, "#side a[href='/inicio/']": {"left": 8, "right": 52, "width": 44}, "#userMenuBtn": {"left": 793.53125, "right": 989, "width": 195.46875}, ".bell-link": {"left": 739.53125, "right": 781.53125, "width": 42}}, "delegationFlex": "0 0 auto", "page": 1009, "viewport": 1009}, {"variant": "canonico", "container": {"left": 0, "right": 1425}, "controls": {"#ctxSel": {"left": 969.53125, "right": 1009.53125, "width": 40}, "#periodSel": {"left": 1049.53125, "right": 1142.53125, "width": 93}, "#side a[href='/inicio/']": {"left": 8, "right": 52, "width": 44}, "#userMenuBtn": {"left": 1209.53125, "right": 1405, "width": 195.46875}, ".bell-link": {"left": 1155.53125, "right": 1197.53125, "width": 42}}, "delegationFlex": "0 0 auto", "page": 1425, "viewport": 1425}, {"variant": "largo", "container": {"left": 0, "right": 320}, "controls": {"#ctxSel": {"left": 112.390625, "right": 177.390625, "width": 65}, "#menuBtn": {"left": 8, "right": 44, "width": 36}, "#periodSel": {"left": 200.390625, "right": 256.390625, "width": 56}, "#userMenuBtn": {"left": 297.390625, "right": 329.390625, "width": 32}, ".bell-link": {"left": 261.390625, "right": 293.390625, "width": 32}}, "delegationFlex": "0 0 auto", "page": 329, "viewport": 320}, {"variant": "largo", "container": {"left": 0, "right": 390}, "controls": {"#ctxSel": {"left": 131.3125, "right": 196.3125, "width": 65}, "#menuBtn": {"left": 8, "right": 44, "width": 36}, "#periodSel": {"left": 219.3125, "right": 309, "width": 89.6875}, "#userMenuBtn": {"left": 350, "right": 382, "width": 32}, ".bell-link": {"left": 314, "right": 346, "width": 32}}, "delegationFlex": "0 0 auto", "page": 390, "viewport": 390}, {"variant": "largo", "container": {"left": 0, "right": 1009}, "controls": {"#ctxSel": {"left": 528.53125, "right": 593.53125, "width": 65}, "#periodSel": {"left": 633.53125, "right": 726.53125, "width": 93}, "#side a[href='/inicio/']": {"left": 8, "right": 52, "width": 44}, "#userMenuBtn": {"left": 793.53125, "right": 989, "width": 195.46875}, ".bell-link": {"left": 739.53125, "right": 781.53125, "width": 42}}, "delegationFlex": "0 0 auto", "page": 1009, "viewport": 1009}, {"variant": "largo", "container": {"left": 0, "right": 1425}, "controls": {"#ctxSel": {"left": 944.53125, "right": 1009.53125, "width": 65}, "#periodSel": {"left": 1049.53125, "right": 1142.53125, "width": 93}, "#side a[href='/inicio/']": {"left": 8, "right": 52, "width": 44}, "#userMenuBtn": {"left": 1209.53125, "right": 1405, "width": 195.46875}, ".bell-link": {"left": 1155.53125, "right": 1197.53125, "width": 42}}, "delegationFlex": "0 0 auto", "page": 1425, "viewport": 1425}]`.
- Clasificación: Incidencia visual reproducida.
- Detalle: AssertionError: canonico, 1024 px: página de 1009 px, fuera de ventana: []. canonico, 1440 px: página de 1425 px, fuera de ventana: []. largo, 320 px: página de 329 px, fuera de ventana: ['#userMenuBtn']. largo, 1024 px: página de 1009 px, fuera de ventana: []. largo, 1440 px: página de 1425 px, fuera de ventana: [].
- Capturas: [MD-01-cabecera-canonico-320](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-canonico-320.png) · [MD-01-cabecera-canonico-390](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-canonico-390.png) · [MD-01-cabecera-canonico-1024](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-canonico-1024.png) · [MD-01-cabecera-canonico-1440](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-canonico-1440.png) · [MD-01-cabecera-largo-320](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-largo-320.png) · [MD-01-cabecera-largo-390](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-largo-390.png) · [MD-01-cabecera-largo-1024](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-largo-1024.png) · [MD-01-cabecera-largo-1440](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-cabecera-largo-1440.png) · [MD-01-incidencia](../../evidencias/regresion-metas-20261210T171143064051Z/MD-01-incidencia.png).

## MD-02 · Controles de formularios

- Requerimiento: Formularios de metas utilizables a distintos tamaños.
- Inicio UTC: `2026-12-10T17:11:58.001342+00:00`.
- Entrada registrada: `{"perfil": "Administrador QA", "anchos_css": [320, 390, 768], "rutas": ["/metas-institucionales/nueva/", "/metas-institucionales/asignar/"]}`.
- Esperado: Descripción, cargo y funcionario quedan dentro de la tarjeta a 320, 390 y 768 px.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Creacion a 320 px mantuvo sus campos dentro de la tarjeta.
- Observado: Asignacion a 320 px mantuvo sus campos dentro de la tarjeta.
- Observado: Creacion a 390 px mantuvo sus campos dentro de la tarjeta.
- Observado: Asignacion a 390 px mantuvo sus campos dentro de la tarjeta.
- Observado: Creacion a 768 px mantuvo sus campos dentro de la tarjeta.
- Observado: Asignacion a 768 px mantuvo sus campos dentro de la tarjeta.
- Medidas CSS: `[{"form": "creacion", "container": {"left": 16, "right": 304}, "controls": {"#id_description": {"left": 41, "right": 279, "width": 238}}, "delegationFlex": "0 0 auto", "page": 329, "viewport": 320}, {"form": "asignacion", "container": {"left": 16, "right": 304}, "controls": {"#id_employee": {"left": 41, "right": 279, "width": 238}, "#id_position": {"left": 41, "right": 279, "width": 238}}, "delegationFlex": "0 0 auto", "page": 329, "viewport": 320}, {"form": "creacion", "container": {"left": 16, "right": 374}, "controls": {"#id_description": {"left": 41, "right": 349, "width": 308}}, "delegationFlex": "0 0 auto", "page": 390, "viewport": 390}, {"form": "asignacion", "container": {"left": 16, "right": 374}, "controls": {"#id_employee": {"left": 41, "right": 349, "width": 308}, "#id_position": {"left": 41, "right": 349, "width": 308}}, "delegationFlex": "0 0 auto", "page": 390, "viewport": 390}, {"form": "creacion", "container": {"left": 16, "right": 688}, "controls": {"#id_description": {"left": 41, "right": 663, "width": 622}}, "delegationFlex": "0 0 auto", "page": 768, "viewport": 768}, {"form": "asignacion", "container": {"left": 16, "right": 688}, "controls": {"#id_employee": {"left": 41, "right": 663, "width": 622}, "#id_position": {"left": 41, "right": 663, "width": 622}}, "delegationFlex": "0 0 auto", "page": 768, "viewport": 768}]`.
- Capturas: [MD-02-creacion-320](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-creacion-320.png) · [MD-02-asignacion-320](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-asignacion-320.png) · [MD-02-creacion-390](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-creacion-390.png) · [MD-02-asignacion-390](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-asignacion-390.png) · [MD-02-creacion-768](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-creacion-768.png) · [MD-02-asignacion-768](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-asignacion-768.png) · [MD-02-aprobado](../../evidencias/regresion-metas-20261210T171143064051Z/MD-02-aprobado.png).

## MD-03 · Rótulo del cumplimiento personal

- Requerimiento: Presentación de cumplimiento coherente con el alcance del perfil.
- Inicio UTC: `2026-12-10T17:12:04.794845+00:00`.
- Entrada registrada: `{"periodo": "QA B", "perfiles": ["Funcionario QA", "Administrador QA"]}`.
- Esperado: El funcionario ve su resultado personal. El administrador ve el resumen municipal y el puntaje de equipo.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Funcionario: Cumplimiento: 80,00 % y ausencia del resumen de equipo.
- Observado: Administrador: resumen municipal y «Puntaje del equipo: 80,00 %».
- Capturas: [MD-03-personal](../../evidencias/regresion-metas-20261210T171143064051Z/MD-03-personal.png) · [MD-03-equipo](../../evidencias/regresion-metas-20261210T171143064051Z/MD-03-equipo.png) · [MD-03-aprobado](../../evidencias/regresion-metas-20261210T171143064051Z/MD-03-aprobado.png).

## MD-04 · Rótulo de registros prioritarios

- Requerimiento: El texto de Inicio debe representar el conteo de prioridades del período.
- Inicio UTC: `2026-12-10T17:12:12.752896+00:00`.
- Entrada registrada: `{"periodos": ["QA B en curso", "QA A cerrado"], "registros": ["Atención abierta prioritaria", "Tubo abierto prioritario", "Atención resuelta prioritaria de control"]}`.
- Esperado: Inicio rotula registros abiertos con prioridad, muestra el total del período y ofrece el enlace cuando hay tubos activos.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: QA B (En curso): «Registros abiertos con prioridad · 2 · Ver tubos prioritarios». Tarjeta KPI: 2.
- Observado: QA A (Cerrado): «Registros abiertos con prioridad · 1». Tarjeta KPI: 1.
- Capturas: [MD-04-prioridad-b](../../evidencias/regresion-metas-20261210T171143064051Z/MD-04-prioridad-b.png) · [MD-04-prioridad-a](../../evidencias/regresion-metas-20261210T171143064051Z/MD-04-prioridad-a.png) · [MD-04-aprobado](../../evidencias/regresion-metas-20261210T171143064051Z/MD-04-aprobado.png).
