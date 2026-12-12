# Informe de caja negra EV4

Inicio UTC: `2026-12-10T15:32:54.907261+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **20.780 s**.
Plan ejecutado: [plan vigente](../../plan-de-pruebas.md) · SHA-256 `f617285a013d4174ad565d517a405a3ef3cb7e28cf466aef93fca65415cb816a`.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **1** | Fallido: **0** | Bloqueado: **0** | Ejecutadas: **1**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| CN-08 | Actividad con evidencia | Aprobado | 16.241 s | Integridad y separación entre registro y revisión. |

## CN-08 · Actividad con evidencia

- Requerimiento: RF-05, registro de actividad y revisión de evidencia exclusivamente fotográfica en JPEG o PNG.
- Inicio UTC: `2026-12-10T15:32:58.965689+00:00`.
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
- Capturas: [CN-08-jpeg-en-revision](../../evidencias/caja-negra-20261210T153254907261Z/CN-08-jpeg-en-revision.png) · [CN-08-png-en-revision](../../evidencias/caja-negra-20261210T153254907261Z/CN-08-png-en-revision.png) · [CN-08-pdf-rechazado](../../evidencias/caja-negra-20261210T153254907261Z/CN-08-pdf-rechazado.png) · [CN-08-jpeg-validada](../../evidencias/caja-negra-20261210T153254907261Z/CN-08-jpeg-validada.png) · [CN-08-png-validada](../../evidencias/caja-negra-20261210T153254907261Z/CN-08-png-validada.png) · [CN-08-aprobado](../../evidencias/caja-negra-20261210T153254907261Z/CN-08-aprobado.png).
