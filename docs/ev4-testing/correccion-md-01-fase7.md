# MD-R01 · Corrección residual de cabecera en la fase 7

El defecto histórico D-01 fue corregido inicialmente en `6b8c95baf7540f2baba3f87b2c557c4be5d10096`. El 10 de diciembre de 2026, la revalidación MD-01 sobre `9522aab` detectó una variante residual independiente con códigos largos. Las evidencias originales quedan conservadas. [Primer hallazgo residual](resultados/regresion-metas-20261210T155244573388Z/informe.md) · [Reproducción antes del cambio](resultados/regresion-metas-20261210T171143064051Z/informe.md) · [Captura anterior](evidencias/regresion-metas-20261210T155244573388Z/MD-01-cabecera-largo-320.png)

## Causa raíz y cambio

En `portal/templates/portal/base.html` la cabecera usa un contenedor flex `.top`. Su grupo `.who` contiene dos controles contextuales, avisos y el botón de usuario. El formulario interno de delegación tiene `display:contents`, por lo que el select nativo participa en el flex de su contenedor `.deleg-switch`. Con `flex:none`, ese contenedor reservaba el ancho intrínseco que exigían sus opciones largas. La regla móvil ya permitía reducir el selector de período. Esa reducción por sí sola era insuficiente para absorber el ancho del selector de delegación a 320 px.

La medición previa registró `flex: 0 0 auto` para la delegación. El grupo ocupó 329 px de ancho desplazable y el extremo derecho de `#userMenuBtn` quedó en x=329,39. El cambio aplica `flex:0 1 auto` y `min-width:0` a la delegación dentro del breakpoint existente de 560 px. El select puede reducir su ancho y abre sus opciones completas. El texto del contexto fijo puede repartirse en líneas si hace falta. Los demás controles conservan su lugar y siguen operativos. La plantilla actualiza la versión de caché de la hoja de estilos. El commit no añade reglas de ocultación ni `overflow:hidden`.

**Commit exclusivo:** `be5c8bd81b786e81bd030d3a4e86064f31a8c344`. Incluye únicamente `portal/static/portal/css/sgr.css` y `portal/templates/portal/base.html`. Fecha registrada por Git: 10 de diciembre de 2026, 17:14:12 UTC.

```diff
 .deleg-switch{gap:3px;padding-inline:5px}
+ .deleg-switch:not(.period-switch){flex:0 1 auto;min-width:0}
+ .deleg-switch:not(.period-switch) select{min-width:0;text-overflow:ellipsis}
+ .deleg-switch:not(.period-switch) .ds-tx{min-width:0;white-space:normal;overflow-wrap:anywhere}
```

## Medición de la primera verificación tras aplicar el cambio

| Escenario | Ancho disponible | Ancho desplazable antes → después | Borde derecho del perfil antes → después |
| --- | ---: | ---: | ---: |
| Corto a 320 | 320 | 320 → 320 | 312 → 312 |
| Largo a 320 | 320 | **329 → 320** | **329,39 → 312** |
| Corto a 390 | 390 | 390 → 390 | 382 → 382 |
| Largo a 390 | 390 | 390 → 390 | 382 → 382 |
| Corto y largo, escritorio 1024 | 1009 | 1009 → 1009 | 989 → 989 |
| Corto y largo, escritorio 1440 | 1425 | 1425 → 1425 | 1405 → 1405 |

En escritorio, la barra vertical deja 15 px menos de ancho disponible que la dimensión de ventana configurada. La comprobación usa `document.documentElement.clientWidth` como espacio disponible y exige `scrollWidth <= clientWidth`. La ejecución previa con instrumentación ampliada primero comparó por error el ancho útil con el ancho nominal en escritorio. Sus mediciones se conservaron. El desborde real reproducido fue el de móvil con código largo. [Primera verificación del cambio](resultados/regresion-metas-20261210T171254613256Z/informe.md)

En el retest sobre el commit, los ocho escenarios de cabecera cumplieron la medición y se comprobaron los controles con acciones reales. En móvil se abrió y cerró la navegación. En escritorio se usó el enlace de Inicio. Para ambos se seleccionaron delegación y período, se abrió el menú de perfil y se navegó a Avisos. Al seleccionar la delegación larga también se verificó que no reapareciera el desborde. MD-02, MD-03 y MD-04 aprobaron. [Retest sobre el commit](resultados/regresion-metas-20261210T171658886462Z/informe.md) · [Captura posterior, 320 px](evidencias/regresion-metas-20261210T171658886462Z/MD-01-cabecera-largo-320.png)
