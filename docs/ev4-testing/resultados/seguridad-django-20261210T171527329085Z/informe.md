# Resultados Django EV4

- Alcance: seguridad local.
- Inicio UTC: `2026-12-10T17:15:27.330077+00:00`.
- Commit del SGR: `be5c8bd81b786e81bd030d3a4e86064f31a8c344`.
- Duración con preparación y cierre de Django: **8.750 s**.
- Django: 6 ejecutadas, 6 aprobadas, 0 fallos, 0 errores y 0 omitidas.
- [Sesión de Django](django.log) · [Resultado estructurado](informe.json).

## SEG-01 · Aprobado

- `portal.tests.test_crud_attentions.AttentionsTestCase.test_busqueda_literal_conserva_alcance_y_registros` · Aprobado · 0.4045 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/crud/search.py::apply_search` | 13/15 | 6/8 |
| `portal/crud/attentions.py::attentions_listing_queryset` | 11/16 | 5/10 |

## SEG-03 · Aprobado

- `portal.tests.test_auth.LoginTests.test_login_bloqueo_por_intentos` · Aprobado · 0.0648 s
- `portal.tests.test_auth.LoginTests.test_login_bloqueo_con_clave_correcta_rechazado` · Aprobado · 0.0397 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/views.py::PortalLoginView.form_invalid` | 12/14 | 3/4 |
| `portal/views.py::PortalLoginView._is_locked_out` | 1/1 | Sin ramas |

## SEG-04 · Aprobado

- `portal.tests.test_agenda.AgendaTests.test_pdf_con_extension_jpg_no_persiste` · Aprobado · 0.2797 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/agenda_views.py::EvidenceCreateView.post` | 8/21 | 3/6 |

## SEG-05 · Aprobado

- `portal.tests.test_realtime.AttentionEventEmissionTests.test_atenciones_siguen_disponibles_despues_de_un_404` · Aprobado · 0.256 s
- `portal.tests.test_realtime.AttentionEventEmissionTests.test_sin_redis_la_atencion_igual_se_guarda` · Aprobado · 0.0682 s

| Función medida | Líneas | Ramas |
| --- | ---: | ---: |
| `portal/crud/attentions.py::_broadcast_attention` | 4/4 | Sin ramas |
| `portal/crud/attentions.py::AttentionDetailView.get` | 1/5 | 0/2 |

## Cobertura de funciones seleccionadas del SGR

- Funciones únicas: 7.
- Líneas: 50/76 (65.79 %).
- Ramas: 17/30 (56.67 %).
- El middleware de Django se informa por separado dentro de CB-09.
