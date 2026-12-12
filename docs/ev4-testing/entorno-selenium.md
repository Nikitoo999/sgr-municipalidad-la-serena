# Entorno Selenium para la demostración de la EV4

- **Rama:** `feature/ev4-testing`.
- **Línea base del SGR:** `9522aab928e3f68cb24c686d4cd7680dab7a353e`.
- **Plan vigente:** [Plan de pruebas](plan-de-pruebas.md).
- **Copia previa a la primera ejecución:** [Plan de pruebas inicial](plan-de-pruebas-inicial.md).

La copia inicial conserva el SHA-256 `ccbb55fb6869cc471548be2fc05bc292cd9e2fee504aa7e58407c1de0417565f`. En la fase de configuración, la matriz de veinte casos aún estaba pendiente. Las ejecuciones posteriores se documentan en los informes de [caja negra](caja-negra.md) y [caja blanca](caja-blanca.md).

## Aislamiento

Ejecuta todos los comandos desde el árbol `data/feature-ev4-testing`. La configuración `config.settings_testing` deshabilita la carga de `.env`, fija una SQLite propia en `data/ev4-testing/sgr-selenium.sqlite3` y usa memoria para correo y Channels. Django dispone de una SQLite en memoria separada si, en una etapa posterior, se ejecuta su runner con esta configuración. Los archivos subidos, los estáticos recolectados y la caché de Selenium quedan bajo `data/ev4-testing/` dentro del árbol. El servidor de Selenium escucha en `127.0.0.1:18765`.

La base se crea desde las migraciones. El único contenido cargado por el fixture son las delegaciones ficticias QA Norte y QA Sur. Se verificaron cero usuarios y cero atenciones, pues la prueba de conectividad solo abre y comprueba el formulario.

## Versiones verificadas

| Componente | Versión |
| --- | --- |
| Python | 3.11.9 |
| Django | 5.2.17 |
| Selenium | 4.54.0 |
| Microsoft Edge | 158.0.4370.61 |
| Microsoft Edge WebDriver | 158.0.4370.61 |
| SQLite | 3.45.1 |
| Channels y Daphne | 4.3.2 y 4.2.3 |

`requirements-testing.txt` incluye los requisitos del SGR y fija la versión de Selenium. El [inventario completo](resultados/versiones-entorno.txt) registra las versiones resueltas de los paquetes Python. `pip check` terminó sin conflictos. Selenium Manager descargó y usó el controlador compatible, con caché en `data/ev4-testing/selenium-cache/`. La preparación inicial o una actualización de Edge puede requerir acceso al proveedor del controlador. [Selenium Manager](https://www.selenium.dev/documentation/selenium_manager/) · [Microsoft Edge WebDriver](https://learn.microsoft.com/en-us/microsoft-edge/webdriver-chromium/?tabs=python)

## Demostración en PowerShell

En la primera terminal, desde el árbol `feature/ev4-testing`, preparar el entorno y dejar el servidor en primer plano. Si ya está preparado, basta con ejecutar la última línea.

```powershell
git branch --show-current
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-testing.txt
.\.venv\Scripts\python.exe -m pip check
New-Item -ItemType Directory -Force 'data/ev4-testing' | Out-Null
.\.venv\Scripts\python.exe -B manage.py migrate --settings=config.settings_testing --noinput
.\.venv\Scripts\python.exe -B manage.py loaddata tests/selenium/fixtures/catalogo_ev4.json --settings=config.settings_testing
.\.venv\Scripts\python.exe -B manage.py runserver 127.0.0.1:18765 --settings=config.settings_testing --noreload
```

En una segunda terminal, desde el mismo árbol, ejecutar la comprobación con ventana visible. Edge se cierra cuando termina. Para que se ejecute en segundo plano, omitir `--visible`.

```powershell
.\.venv\Scripts\python.exe -B tests/selenium/smoke_login.py --port 18765 --visible
```

El script abre un perfil temporal de Edge, comprueba la URL, HTTP 200, el encabezado «Iniciar sesión» y que el formulario, los campos y el botón sean visibles. Los recursos HTTPS externos se bloquean durante esta navegación. El formulario y sus recursos locales siguen disponibles. Cada ejecución guarda un JSON en `docs/ev4-testing/resultados/` y, si pasa, una captura PNG en `docs/ev4-testing/evidencias/`. Los nombres incluyen la hora UTC con precisión de microsegundo. La consola imprime `PASSED` o `FAILED` y la ubicación del JSON. Detener el servidor con Ctrl+C en la primera terminal después de mostrar los resultados.

## Registro de la primera ejecución

| Campo | Observación |
| --- | --- |
| Caso | `SMOKE-LOGIN`, conectividad entre Edge y Django local |
| Inicio registrado | 10 de diciembre de 2026, 14:46:15 UTC |
| Dirección verificada | `http://127.0.0.1:18765/login/` |
| Modo | Edge sin ventana |
| Resultado | **Aprobado.** HTTP 200, encabezado «Iniciar sesión», campos y botón visibles. |
| Artefactos | [Captura del login](evidencias/smoke-login-20261210T144615963949Z.png) · [Resultado JSON](resultados/smoke-login-20261210T144615963949Z.json) |

La ejecución terminó en la pantalla de acceso. Los casos de autenticación de la matriz requieren enviar credenciales ficticias en la fase correspondiente.
