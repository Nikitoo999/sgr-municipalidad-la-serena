# EV4 · Ampliación de seguridad, fase 7

**Fecha de definición:** 10 de diciembre de 2026, antes de ejecutar los casos adicionales. Este anexo conserva el [plan inicial](plan-de-pruebas-inicial.md), la [revisión 2](plan-de-pruebas.md), sus umbrales y sus resultados. Los cinco IDs adicionales se informan aparte de los 20 originales.

| ID | Objetivo y datos ficticios | Técnica y criterio previo de aprobación |
| --- | --- | --- |
| SEG-01 | Verificar búsqueda y alcance con nombres de prueba que incluyen apóstrofo y palabras de consulta usadas como texto literal. | Django HTTP y ORM. Una búsqueda conocida devuelve solo la atención propia, una búsqueda ajena devuelve cero, la búsqueda compuesta inexistente devuelve cero y todas las filas conservan sus valores. |
| SEG-02 | Verificar representación de texto con un marcador HTML personalizado inerte en una descripción ficticia. | Selenium Edge. El detalle muestra exactamente el texto del marcador en el campo previsto, sin un nodo del marcador en el DOM. Se verifica el escape de este recorrido mediante un marcador sin código ejecutable. |
| SEG-03 | Comprobar el umbral de cinco intentos consecutivos en una cuenta ficticia. | Django HTTP y caché local. Los cuatro primeros devuelven el aviso normal, el quinto muestra el bloqueo de diez minutos y una credencial válida durante el bloqueo no inicia sesión. |
| SEG-04 | Subir un documento PDF sintético con extensión `.jpg` como evidencia de Agenda. | Django multipart, ORM y almacenamiento temporal. La validación rechaza el contenido, muestra el aviso y conserva sin cambios actividad, evidencias y archivos. |
| SEG-05 | Comprobar acceso local y continuidad después de un error 404 y un fallo controlado del publicador. | Django HTTP, persistencia y capa de canales simulada. Se verifica 200, 404 y 200 para acceso y recuperación. Con el publicador simulado fallando, el alta responde 302, persiste una sola atención y emite una advertencia. |

**Alcance.** Solo el SGR local y bases de pruebas en memoria, con datos sintéticos. Los casos comprueban propiedades defensivas con entradas inocuas y fallos simulados. La ampliación no equivale a una auditoría exhaustiva de inyección, XSS, resiliencia o rendimiento. Referencia de riesgos: A01 para aislamiento, A05 para tratamiento literal y escape, A07 para autenticación y A10 para gestión de fallos. [OWASP Top 10:2025](https://top10.owasp.org/)
