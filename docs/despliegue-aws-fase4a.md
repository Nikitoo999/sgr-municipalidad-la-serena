# Procedimiento propuesto de despliegue AWS

Este procedimiento es una plantilla, no una autorización ni un despliegue
ejecutado. Los nombres `sgr.example.invalid`, rutas, cuentas y certificados son
marcadores ficticios: reemplazarlos por valores aprobados antes de operar.

## Bloqueantes previos

- Validar todas las migraciones y la suite completa contra la versión de
  MariaDB elegida. En la validación Fase 4A no había servidor MariaDB ni Docker.
- Validar Channels, chat y avisos en vivo contra Redis real, incluyendo más de
  un proceso Daphne. Redis tampoco estaba disponible localmente.
- Confirmar dominio público, DNS, certificados, política de HSTS y retención de
  respaldos con el responsable de infraestructura.
- No desplegar hasta cerrar esos puntos y revisar `check --deploy` con el
  `.env` definitivo.

## Resultados medidos en Fase 4A

- Suite completa SQLite: **672/672 aprobada**, frente a la línea base de 671;
  la prueba adicional verifica descargas de evidencia autenticadas y limitadas
  por delegación. Para aislar los tests de servicios locales se ejecutó con
  `DEBUG=True`, SQLite y `REDIS_URL=memory`. Un primer intento usando el Redis
  configurado en el entorno falló en 33 tests al no haber servidor escuchando
  en `127.0.0.1:6379`; esto no se considera validación de Redis.
- `manage.py check`, `makemigrations --check --dry-run` y `pip check` aprobaron.
  Las migraciones SQLite del test runner se aplicaron sobre una base de pruebas
  vacía.
- `collectstatic --noinput`: 150 archivos copiados y 738 procesados; el
  manifiesto incluye el shell móvil, su JavaScript, service worker, manifiesto,
  iconos y recursos principales del portal. `node --check` aprobó para el
  JavaScript de la PWA y el service worker.
- `check --deploy` con configuración ficticia dio dos advertencias: HSTS
  `includeSubDomains` y `preload` están desactivados deliberadamente hasta
  confirmar el dominio y HTTPS de todos sus subdominios. No se suprimieron.
- Versiones disponibles: Python 3.11.9, Django 5.2.17, Channels 4.3.2,
  Daphne 4.2.3, channels-redis 4.3.0, redis-py 8.1.0, mysqlclient 2.3.1 y
  WhiteNoise 6.12.0. El driver instalado no reemplaza un servidor MariaDB.
- Docker, MariaDB y Redis no estaban disponibles. Migraciones y suite MariaDB,
  Redis real/Channels entre procesos, migración desde una versión anterior y
  pruebas de Nginx/systemd reales quedan **bloqueadas**, no aprobadas.

## Configuración e infraestructura

1. Usar una AMI mantenida, Python del mismo major/minor certificado, Nginx y
   systemd. Mantener MariaDB y Redis en red privada; limitar los grupos de
   seguridad a los orígenes y puertos requeridos. No publicar 3306 ni 6379.
2. Instalar el release en `/srv/sgr/releases/<sha>` y usar un symlink
   `/srv/sgr/current`. Mantener `media/` en almacenamiento persistente, fuera
   del directorio reemplazable del release.
3. Guardar `.env` fuera de Git, con dueño root y permisos `0640`, obteniendo la
   clave Django y credenciales desde AWS Secrets Manager o SSM Parameter Store.
   No pasar secretos en argumentos de procesos ni en logs.
4. Completar `DJANGO_SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`,
   `CSRF_TRUSTED_ORIGINS`, `DB_*`, `REDIS_URL`, `STATIC_ROOT`, `MEDIA_ROOT` y
   los ajustes HTTPS del [`.env.example`](../.env.example). Producción rechaza
   clave ausente, SQLite, Redis no configurado y `REDIS_URL=memory`.
5. Aplicar [la plantilla Nginx](../deploy/nginx/sgr.conf.example): HTTPS termina
   en Nginx; Daphne solo escucha en loopback. Nginx sirve únicamente `/static/`.
   `/media/` debe pasar a Django, sin `alias` o `root`, para que la vista
   protegida aplique sesión y alcance de delegación.
6. El proxy debe sobrescribir `X-Forwarded-Proto` con `https` y no aceptar del
   cliente un valor reenviado sin validar. La aplicación confía en ese header
   únicamente detrás de ese proxy.
7. El [servicio systemd](../deploy/sgr.service) deja `MEDIA_ROOT` como única
   ruta escribible: reemplazar `<RUTA_MEDIA>` con la ruta absoluta configurada
   en el `.env`. Crear esa ruta antes de iniciar el servicio. El servicio usa
   `UMask=0077` y activa protecciones del sistema.

La configuración establece HSTS por un año solo en el modo producción
HTTPS (`SECURE_HSTS_SECONDS=31536000`). `includeSubDomains` y `preload` quedan
desactivados hasta confirmar que todos los subdominios están permanentemente
en HTTPS y que el dueño del dominio acepta los efectos duraderos de preload.

## Instalación y smoke test

1. Poner el sitio en mantenimiento o detener escrituras y verificar el release,
   espacio libre, conectividad privada y variables requeridas.
2. Crear el entorno virtual e instalar `requirements.txt`.
3. Antes de migrar, ejecutar:

   ```bash
   python manage.py check --deploy
   python manage.py makemigrations --check --dry-run
   python manage.py migrate --plan
   ```

4. Tras respaldar, ejecutar `python manage.py migrate` y
   `python manage.py collectstatic --noinput`. No ejecutar `seed_demo` en
   producción.
5. Validar `nginx -t`, recargar Nginx, reiniciar `sgr.service` y revisar
   `systemctl status sgr` y el journal sin volcar `.env`.
6. Comprobar HTTPS, redirección HTTP, login/CSRF web, login Bearer, expiración y
   revocación del token, carga y lectura autorizada de evidencias, rechazo de
   descargas anónimas y entre delegaciones, PWA/service worker, chat y avisos.
   Confirmar que no haya rutas estáticas de `/media/` en Nginx.

La PWA requiere HTTPS para instalar el service worker (salvo `localhost` en
desarrollo). Verificar instalación y actualización en Android/iOS después de
publicar el dominio y certificado definitivos.

## Respaldo y rollback

1. Antes de cada release, detener escrituras o habilitar mantenimiento. Guardar
   un dump consistente de MariaDB usando un archivo de opciones protegido, por
   ejemplo:

   ```bash
   mariadb-dump --defaults-extra-file=/root/.mariadb-sgr.cnf \
     --single-transaction --routines --triggers sgr_laserena \
     > /srv/sgr/backups/sgr-<timestamp>.sql
   ```

2. Respaldar también `MEDIA_ROOT` y la configuración sin imprimir secretos.
   Cifrar los respaldos al almacenarlos fuera de la instancia (por ejemplo,
   S3 con SSE-KMS), restringir IAM, activar retención y probar restauraciones
   periódicas.
3. Mantener el release anterior y su symlink. Si falla el smoke test, detener
   escrituras, apuntar el symlink al release anterior y reiniciar Daphne.
4. Revertir el código no revierte el esquema. Si una migración no es compatible
   hacia atrás o hubo escrituras, restaurar coordinadamente el dump y los medios
   del mismo punto de respaldo. Registrar la pérdida de cambios posteriores al
   backup y obtener autorización antes de restaurar datos.

No ejecutar `migrate` hacia atrás en producción como procedimiento genérico:
revisar la migración concreta y su reversibilidad primero.
