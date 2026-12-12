# Informe de caja negra EV4

Inicio UTC: `2026-12-10T15:03:11.537759+00:00`.
Revisión base: `9522aab928e3f68cb24c686d4cd7680dab7a353e`. Duración total: **9.932 s**.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **1** | Fallido: **0** | Bloqueado: **0** | Ejecutadas: **1**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| CN-01 | Login válido | Aprobado | 5.220 s | Confidencialidad, autenticación y OWASP A07. |

## CN-01 · Login válido

- Requerimiento: RF-01, autenticación con credenciales válidas.
- Inicio UTC: `2026-12-10T15:03:16.132867+00:00`.
- Entrada registrada: `{"usuario": "qa-funcionario", "clave": "válida de prueba"}`.
- Esperado: Se llega a `/inicio/` y aparece el nombre del funcionario ficticio en el menú de sesión.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Destino /inicio/. Nombre del menú: Funcionario QA.
- Capturas: [CN-01-aprobado](../../evidencias/caja-negra-20261210T150311537759Z/CN-01-aprobado.png).
