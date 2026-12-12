# Resultados Django EV4

- Alcance: caja blanca focal EV4.
- Inicio UTC: `2026-12-10T15:20:29.235782+00:00`.
- Commit del SGR: `9522aab928e3f68cb24c686d4cd7680dab7a353e`.
- Duración con preparación y cierre de Django: **6.367 s**.
- Django: 1 ejecutadas, 1 aprobadas, 0 fallos, 0 errores y 0 omitidas.
- [Sesión de Django](django.log) · [Resultado estructurado](informe.json).

## CB-09 · Aprobado

- `portal.tests.test_crud_attentions.AttentionsTestCase.test_csrf_rechaza_alta_sin_token_y_con_token_persiste` · Aprobado · 0.2642 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `django/middleware/csrf.py::CsrfViewMiddleware.process_view` | 12/21 | 7/14 |
| `django/middleware/csrf.py::CsrfViewMiddleware._check_token` | 16/27 | 5/8 |
| `portal/crud/attentions.py::AttentionCreateView.form_valid` | 15/17 | 2/4 |

## Cobertura de funciones seleccionadas del SGR

- Funciones únicas: 1.
- Líneas: 15/17 (88.24 %).
- Ramas: 2/4 (50.0 %).
- El middleware de Django se informa por separado dentro de CB-09.
