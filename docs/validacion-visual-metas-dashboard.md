# Validación visual y funcional de metas, asignaciones y dashboards

**8 de diciembre de 2026.** Pruebas sobre `feature/metas-dashboard` en Microsoft Edge 158.0.4370.61, con navegador en modo sin ventana y acciones sobre los formularios y controles del portal. Se utilizó una copia SQLite aislada con cuentas de demostración y un período ficticio controlado para los cálculos. Las capturas se tomaron a 1440 × 1050 px en escritorio y a 390 × 844 o 320 × 844 px en móvil. También se verificó la adaptación a 768 × 844 px.

## Matriz de pruebas y evidencia

| Caso | Resultado observado | Capturas |
| --- | --- | --- |
| Dashboard del administrador | Se mostraron las seis delegaciones y el estado del período. | [Administrador](evidencias-metas-dashboard/dashboard-administrador.png) |
| Dashboard del coordinador | Se mostraron las tres delegaciones autorizadas. La ruta de asignación respondió 403 con el perfil base. | [Coordinador](evidencias-metas-dashboard/dashboard-coordinador.png) |
| Dashboard del delegado | Se mostraron 13 filas del equipo de Centro en el trimestre de demostración. La ruta de asignación respondió 403. | [Delegado](evidencias-metas-dashboard/dashboard-delegado.png) |
| Dashboard del funcionario | Se mostraron dos metas en el período ficticio y el compromiso de Centro. El compromiso de Avenida del Mar quedó fuera de su vista. La ruta de asignación respondió 403. | [Funcionario](evidencias-metas-dashboard/dashboard-funcionario.png) |
| Selección de período | El filtro del tablero actualizó el período en la URL y en el selector global. | [Período ficticio seleccionado](evidencias-metas-dashboard/compromisos-personales.png) |
| Crear, editar y desactivar meta | El navegador rechazó un objetivo de cero. Se creó la meta con objetivo 25,00 y se verificó la edición a 30,00 con ponderación 35,00 %. El detalle siguió accesible con el estado desactivado. | [Creación](evidencias-metas-dashboard/meta-creada.png) · [Edición](evidencias-metas-dashboard/meta-editada.png) · [Desactivación](evidencias-metas-dashboard/meta-desactivada.png) |
| Asignar una matriz individualmente | Se asignó al funcionario de Centro. En el reintento se informó cero asignaciones nuevas y una existente. | [Asignación](evidencias-metas-dashboard/asignacion-confirmada.png) · [Reintento](evidencias-metas-dashboard/asignacion-sin-duplicados.png) |
| Asignar una matriz masivamente | Para el mismo cargo y delegación se asignó a un segundo funcionario y se conservó la asignación existente. | [Asignación masiva](evidencias-metas-dashboard/asignacion-masiva-confirmada.png) |
| Validación territorial en el formulario | Se rechazó la combinación de un funcionario de Avenida del Mar con la delegación Centro. | [Error del formulario](evidencias-metas-dashboard/asignacion-rechazada.png) |
| Cumplimiento ponderado y ausencias | Dos días libres de diez redujeron las metas de 5 y 10 a 4,00 y 8,00. Se contaron 7 visitas y 3 informes. El sistema aplicó el límite diario, ignoró evidencias duplicadas y excluyó los registros sin los requisitos de puntuación. El avance esperado fue 100,0 % y el cumplimiento resultó 78,75 %, en amarillo. | [Detalle de cumplimiento](evidencias-metas-dashboard/cumplimiento-ponderado.png) |
| Tope municipal | Un segundo funcionario llegó al 120,00 % final aun con una bonificación de 10 puntos. | [Tope con bonificación](evidencias-metas-dashboard/cumplimiento-tope.png) |
| Cierre y consulta histórica | Se cerró el período ficticio desde el portal. Tras retirar la validación a 14 evidencias en la base ficticia, la consulta del cierre mantuvo el 78,75 % del funcionario. | [Estado del período](evidencias-metas-dashboard/cierre-historico.png) · [Resultado cerrado](evidencias-metas-dashboard/cumplimiento-cerrado.png) |
| Navegación lateral | El submenú se desplegó en escritorio y móvil. En móvil, Escape cerró el panel y devolvió el foco al botón. Al seguir un enlace, el panel se cerró y la opción activa quedó marcada. | [Escritorio](evidencias-metas-dashboard/navegacion-escritorio.png) · [Móvil](evidencias-metas-dashboard/navegacion-movil.png) |
| Diseño responsivo | Se midieron el tablero y los formularios de creación y asignación. El ancho del documento coincidió con el de la ventana a 768, 390 y 320 px, y los controles quedaron dentro del área visible. | [Cabecera antes](evidencias-metas-dashboard/movil-antes-320.png) · [Tablero a 390 px](evidencias-metas-dashboard/dashboard-movil-390.png) · [Creación a 320 px](evidencias-metas-dashboard/creacion-movil-320.png) · [Asignación a 320 px](evidencias-metas-dashboard/asignacion-movil-320.png) |

## Defectos reproducidos y corregidos

- **Cabecera estrecha.** En ventanas de 390 y 320 px el ancho del documento llegó a 453 y 427 px, respectivamente, y el botón de usuario quedaba cortado. Se ajustaron los tamaños y la distribución de la cabecera, manteniendo accesibles la navegación, la delegación, el período, los avisos y el perfil.
- **Controles de formularios.** En 320 px el área de descripción y los selectores de cargo y funcionario sobresalían de la tarjeta. Los dos formularios usan ahora los estilos de campo del portal y ajustan los controles al ancho disponible.
- **Rótulo del cumplimiento personal.** El resultado individual aparecía bajo «Puntaje del equipo». El funcionario accede a su detalle personal y el resumen agregado queda en las vistas de alcance grupal.
- **Rótulo de registros prioritarios.** Al consultar el trimestre de origen recién cerrado, Inicio decía que los dos registros abiertos venían de un trimestre anterior. El rótulo ahora describe los registros abiertos con prioridad, que es lo que mide el contador.

La [salida de las comprobaciones en Edge](evidencias-metas-dashboard/resultados.json) registra **16 casos aprobados** y las medidas de ancho. La regresión Django aprobó las **623 pruebas en 54,871 s**. La validación se realizó con SQLite, en una sesión local de Edge con Windows.
