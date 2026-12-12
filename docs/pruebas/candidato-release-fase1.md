# Evidencia de validación del candidato — Fase 1

Validación del candidato `release/sgr-final` basado en `98dfce6` y con los
cambios EV4 seleccionados y MD-R01.

## Resultados

| Comprobación | Resultado |
|---|---|
| `manage.py check` | Correcto; sin problemas del sistema |
| `makemigrations --check --dry-run` | Correcto; no se detectaron cambios |
| Suite completa de Django | 651 pruebas, todas aprobadas, en 43,7 s |
| API móvil y PWA (`test_api_movil`, `test_movil_pwa`) | 12 pruebas, todas aprobadas |

Las pruebas se ejecutaron con una base SQLite en memoria, canales en memoria y
rutas temporales aisladas para medios y estáticos. No se usaron datos personales
reales ni credenciales de producción.

## Advertencias observadas

- El middleware avisó que el directorio temporal configurado como `STATIC_ROOT`
  no existía.
- Dos pruebas emitieron advertencias por fechas sin zona horaria en
  `Employee.deleted_at` y `Task.deleted_at`.

No hubo fallos de pruebas. El resultado de 651 se compara con las 639 pruebas
registradas en EV4; no es una comparación idéntica, porque EV4 corresponde a un
estado anterior a PR #54 y el candidato incluye las pruebas incorporadas desde
entonces.
