# Demostración del flujo de compromisos — Fase 3

## Preparación local

Usa una base SQLite aislada y datos de demostración. No apuntes `DB_ENGINE` a MariaDB ni a una base de producción.

```powershell
$env:DB_ENGINE = "django.db.backends.sqlite3"
$env:DB_NAME = "C:\ruta\local\segura\sgr-fase3.sqlite3"
$env:REDIS_URL = "memory"
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

`seed_demo` es idempotente y crea el escenario ficticio:

- Delegación Centro.
- Coordinadora Camila Ortega Rivas (`camila.ortega@example.test`).
- Funcionaria Valentina Soto Araya (`valentina.soto@example.test`).
- Meta trimestral «Espacios públicos iluminados y seguros».
- Compromiso «Mejoramiento de luminarias en la plaza del sector Centro», con una actividad y su tubo vinculado.

La clave de las cuentas de demostración es `Demo2026!`. Es una credencial sintética para uso local; no debe usarse en ningún entorno compartido o de producción.

## Recorrido integral

1. Inicia sesión en el portal como `superadmin@example.test` y abre `/agenda-tareas/`. Crea y asigna un compromiso a Valentina dentro de la meta trimestral. Esto usa las pantallas del portal, no Django Admin.
2. Desde la tarjeta recién creada, agrega una actividad con fecha y, si corresponde, un ítem de la matriz.
3. Abre `/movil/` e inicia sesión como Valentina. El compromiso debe mostrar estado, fecha, responsable y actividad. El código `ACT-…` de la actividad es el código que coordinación solicitará al revisar la evidencia.
4. Sube una imagen desde la PWA. La actividad, tarea y tubo pasan a «En proceso»; la evidencia queda pendiente y no suma a las métricas.
5. Inicia sesión en el portal como Camila y abre `/agenda-tareas/`. Rechaza la evidencia indicando una observación; la funcionaria puede corregirla y reenviarla desde la PWA.
6. Camila aprueba la nueva evidencia usando el código de la actividad. La evidencia aprobada suma una sola vez. La tarea y el tubo permanecen en proceso hasta que coordinación ejecute el cierre final del tubo.
7. El cierre final solo está disponible cuando todas las actividades tienen evidencia aprobada. Al cerrarlo, tarea y tubo pasan a «Completada» y «Realizado», respectivamente.

El escenario se prepara y recorre con comandos y formularios de aplicación. No requiere modificar manualmente la base de datos.
