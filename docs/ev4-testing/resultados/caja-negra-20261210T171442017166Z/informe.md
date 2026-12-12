# Caja negra · EV4

Inicio UTC: `2026-12-10T17:14:42.017166+00:00`.
Revisión base: `be5c8bd81b786e81bd030d3a4e86064f31a8c344`. Duración total: **12.169 s**.
Plan ejecutado: [plan vigente](../../plan-de-pruebas.md) · SHA-256 `f617285a013d4174ad565d517a405a3ef3cb7e28cf466aef93fca65415cb816a`.
Python 3.11.9, Django 5.2.17 y Selenium 4.54.0.
La duración total incluye la preparación y el cierre de la suite Django.

Aprobado: **1** | Fallido: **0** | Bloqueado: **0** | Ejecutadas: **1**

| ID | Caso | Estado | Duración | Seguridad |
| --- | --- | --- | ---: | --- |
| SEG-02 | Escape de texto en el detalle de atención | Aprobado | 7.674 s | Integridad de presentación, OWASP A05. |

## SEG-02 · Escape de texto en el detalle de atención

- Requerimiento: Anexo de fase 7: conservar un marcador HTML inerte como texto.
- Inicio UTC: `2026-12-10T17:14:46.443589+00:00`.
- Entrada registrada: `{"marcador_inerte": "<ev4-marcador data-prueba=\"texto\">Comprobación inocua</ev4-marcador>"}`.
- Esperado: El detalle muestra exactamente el texto y el DOM no contiene un nodo del marcador.
- Estado: **Aprobado**.
- Navegador: Edge 158.0.4370.61, WebDriver 158.0.4370.61 (933a6f1fcbadb6aa7d2048f66b7228145e38e68d).
- Observado: Atención ATN-0001 ingresada correctamente en QANORTE | Delegación QA Norte. La fecha y la hora se asignaron automáticamente.
- Observado: El detalle conservó el marcador como texto literal y no creó un elemento del marcador en el DOM.
- Capturas: [SEG-02-aprobado](../../evidencias/caja-negra-20261210T171442017166Z/SEG-02-aprobado.png).
