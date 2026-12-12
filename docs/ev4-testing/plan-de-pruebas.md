# Plan de pruebas de la Evaluación Sumativa IV

- **Proyecto:** SGR Municipalidad de La Serena
- **Rama:** `feature/ev4-testing`
- **Línea base:** `9522aab928e3f68cb24c686d4cd7680dab7a353e`
- **Estado:** Revisión 2 vigente. Los resultados se registran en los informes de ejecución.

| Revisión | Fecha | Cambio y fundamento |
| --- | --- | --- |
| 1 | Línea base histórica | Plan original con PDF como entrada positiva de CN-08. [Copia íntegra](plan-de-pruebas-inicial.md) |
| 2 | 10 de diciembre de 2026 | La regla de negocio confirmada por el usuario exige exclusivamente fotografías JPEG y PNG en Agenda. CN-08 prueba ambos formatos como entradas válidas y usa PDF como entrada negativa. [Reclasificación de EV4-CN-01](hallazgo-ev4-cn-01.md) |

## 1. Objetivo

Verificar que el SGR permita registrar atenciones y actividades, crear y asignar metas y consultar resultados dentro del alcance autorizado. Comprobar que las reglas de cumplimiento, cierre, autenticación y persistencia produzcan los resultados esperados en los límites definidos. Cada caso debe quedar vinculado a un requerimiento, un resultado verificable y una evidencia.

## 2. Alcance y exclusiones

Se planifican 20 casos. Diez recorren la interfaz con Selenium WebDriver y diez comprueban reglas internas o su integración con Django. Se cubren sesión, perfiles, delegaciones, atenciones, metas, actividades con evidencia, períodos, recuperación de contraseña, CSRF y continuidad del registro ante un fallo simulado de Redis.

La ejecución se realiza en local, en un entorno aislado y con datos creados para la evaluación. Quedan fuera AWS, producción, bases y archivos municipales, correo real, carga o estrés, cambios de lógica funcional, navegadores adicionales como requisito de aprobación y una auditoría integral de OWASP o ISO. La revisión 2 afecta al diseño y a la reejecución de CN-08.

## 3. Justificación técnica

| Tipo | Técnica y finalidad |
| --- | --- |
| Caja negra funcional con Selenium WebDriver | Reproduce acciones de los perfiles en un navegador y comprueba resultados visibles. Permite observar renderizado, controles, navegación, mensajes, cambios de sesión y alcance territorial de extremo a extremo. Las aserciones se basarán en la interfaz y sus respuestas observables, sin consultar el ORM. |
| Caja blanca con Django | Selecciona entradas a partir de condiciones conocidas del código. Las pruebas unitarias llaman directamente a una función o método para comprobar ramas y límites. Se usa `TestCase` para unidades que requieren modelos y se conserva `SimpleTestCase` en fórmulas puras existentes. Los casos que atraviesan ORM y varios servicios, cliente HTTP, middleware o publicación posconfirmación se identifican como integración. |

## 4. Estrategia de ejecución

1. Registrar el commit bajo prueba, versiones de Python, Django, navegador y driver, y configuración de aislamiento. Preparar una SQLite desechable para Selenium y la base de pruebas independiente de Django para caja blanca. Enlazar el servidor de navegador solo a `127.0.0.1`. Usar Channels en memoria, correo de pruebas o consola y almacenamiento temporal de archivos.
2. Preparar perfiles y catálogos sintéticos. Usar delegaciones ficticias QA Norte y QA Sur, cuentas de prueba separadas por rol, períodos ficticios sin solapamiento y una tarea evaluable. Generar RUT de prueba y credenciales únicamente para el entorno aislado, sin copiar identificadores, fotos, contraseñas ni registros existentes. Para Agenda, generar imágenes JPEG y PNG para las cargas válidas y un PDF para comprobar el rechazo. Controlar las fechas relevantes para que los casos sigan siendo reproducibles.
3. Ejecutar primero los casos Django seleccionados. Reutilizar los métodos existentes cuando demuestren el mismo resultado. Añadir una aserción o una variante focalizada solo si falta una rama o un resultado del plan. Un método puede aportar evidencia a varios IDs si el informe permite identificar qué comprobación respalda cada uno.
4. Ejecutar los casos Selenium en Edge con un estado inicial conocido por caso, reiniciando la sesión y restaurando los datos de prueba que correspondan. Usar esperas explícitas para mensajes, redirecciones y cambios de estado. Los datos de cada caso se preparan en su propio escenario, sin depender de que otro caso haya pasado.
5. Registrar por intento ID, revisión, entorno, fecha real, responsable real, esperado, observado, estado, evidencia e incidencia si corresponde. Para Selenium, conservar salida del ejecutor y capturas o descargas pertinentes. Para Django, conservar salida que identifique el método, y en caso de fallo la aserción correspondiente. Identificar el intento original y cada reejecución. Omitir credenciales y códigos de recuperación de los artefactos.

**Estados de ejecución:** Pendiente, Aprobado, Fallido o Bloqueado. Un caso está aprobado cuando se cumplen todas sus aserciones. Un prerrequisito incumplido se registra como bloqueo. Las evidencias históricas se usan como referencia de diseño, y el cumplimiento de este plan se acredita con los registros de su propia ejecución.

## 5. Recursos humanos y tecnológicos

| Recurso | Responsabilidad o uso | Estado |
| --- | --- | --- |
| Responsable del plan | Revisar alcance, criterios, datos y trazabilidad. | Por asignar |
| Responsable de automatización Django | Inventariar y reutilizar casos, ejecutar y registrar ramas y resultados. | Por asignar |
| Responsable de automatización Selenium | Preparar el entorno de navegador y registrar evidencias por recorrido. | Por asignar |
| Revisor de evidencias | Contrastar los registros con los resultados esperados y validar el cierre. | Por asignar |
| Git, Python, Django y SQLite | Fijar la revisión y separar las bases de navegación y de pruebas Django. La línea base usa Django 5.2.17. | Disponibles según el diagnóstico |
| Microsoft Edge, Selenium 4 y Edge WebDriver | Ejecutar la caja negra. Confirmar las versiones en el momento de preparar el entorno. | Edge detectado. Selenium y driver pendientes |
| Channels, simulación de fallos y correo de prueba | Aislar servicios y reproducir el fallo controlado de publicación. | Preparación pendiente |

## 6. Cronograma planificado y registro de cumplimiento

Las jornadas son relativas al inicio autorizado de cada siguiente etapa. Las fechas calendario, responsables efectivos y avances se registrarán cuando ocurran.

| Jornada planificada | Actividad y entregable | Fecha real | Responsable efectivo | Cumplimiento y evidencia |
| --- | --- | --- | --- | --- |
| J1 | Revisar el plan y aprobar la matriz, los criterios y el alcance. | Pendiente | Pendiente | Pendiente |
| J2 | Preparar entornos, datos sintéticos y correspondencia con casos existentes. | Pendiente | Pendiente | Pendiente |
| J3 | Ejecutar los diez casos de caja blanca y registrar el resultado por ID. | Pendiente | Pendiente | Pendiente |
| J4 | Ejecutar los diez casos Selenium y conservar sus artefactos. | Pendiente | Pendiente | Pendiente |
| J5 | Revisar incidencias, registrar reejecuciones y emitir balance de cumplimiento. | Pendiente | Pendiente | Pendiente |

Para el cierre, registrar jornadas cumplidas sobre cinco, casos ejecutados y aprobados sobre veinte, bloqueos, incidencias pendientes y referencias a sus evidencias. Comparar la fecha real de cada actividad con el cronograma que el equipo acuerde al iniciar la ejecución.

## 7. Criterios de éxito

| Indicador | Umbral previo a ejecutar |
| --- | --- |
| Cobertura de la matriz | 20/20 casos ejecutados, con 10/10 de cada técnica. Los casos bloqueados no cuentan como ejecutados. |
| Aprobación | 20/20 casos aprobados y cero fallos o bloqueos abiertos al cierre. Informar las incidencias y reejecuciones aunque se resuelvan. |
| Ausencia de acceso o cambios indebidos | Cero registros ajenos visibles en CN-04, cero áreas privadas accesibles en CN-03 y CN-10, y cero cambios del caso rechazado en CB-09. |
| Reglas de negocio | Máximo de siete registros computables por funcionario y día en CB-02, tope de 120,00 % en CB-03, cero asignaciones adicionales por repetición en CB-05 y coincidencia exacta con el resultado histórico en CB-07. |
| Continuidad bajo fallo simulado | En CB-10, recuperación de control con la respuesta normal del registro, una atención ficticia persistida y al menos una advertencia de publicación para la operación. |
| Trazabilidad y aislamiento | 20/20 IDs con evidencia y resultado, un registro de entorno con la revisión ejecutada y cero usos de datos reales, servicios de producción o AWS. |

## 8. Matriz de casos

Los códigos RF identifican requerimientos funcionales y RS, requerimientos de seguridad. Son identificadores de trazabilidad definidos para este plan. Las fichas fijan los datos, pasos y resultados esperados de la matriz.

| ID | Requerimiento asociado | Tipo de prueba | Uso previsto de antecedentes |
| --- | --- | --- | --- |
| CN-01 | RF-01 · Autenticar credenciales válidas | Selenium funcional | PF-001 y `test_auth.py` orientan el recorrido |
| CN-02 | RS-01 · Rechazar credenciales inválidas | Selenium funcional | `test_login_credenciales_incorrectas` como referencia |
| CN-03 | RS-02 · Restringir funciones por rol | Selenium funcional | `test_crud_roles.py` como referencia |
| CN-04 | RS-03 · Aislar registros por delegación | Selenium funcional | `test_permission_matrix.py` y `test_crud_attentions.py` como referencia |
| CN-05 | RF-02 · Registrar una atención válida | Selenium funcional | `test_crear_atencion_numero_automatico` como referencia |
| CN-06 | RF-03 · Validar el formulario de atención | Selenium funcional | `test_post_descripcion_corta` como referencia |
| CN-07 | RF-04 · Crear una meta y asignar una matriz | Selenium funcional | Validación visual de metas y `test_metas_dashboard.py` como referencia |
| CN-08 | RF-05 · Registrar y revisar evidencia fotográfica | Selenium funcional | Carga y validación de JPEG y PNG, y rechazo de PDF |
| CN-09 | RF-06 · Consultar resultados por período | Selenium funcional | `test_global_period.py` y evidencia del PR #53 como referencia |
| CN-10 | RS-04 · Cerrar la sesión y proteger vistas privadas | Selenium funcional | `test_logout_solo_post` como referencia |
| CB-01 | RS-02 · Resolver internamente los permisos | Unidad con modelos | Reutilizar la matriz de permisos |
| CB-02 | RF-07 · Limitar registros diarios computables | Integración de cálculo y persistencia | Reutilizar y completar límites si faltan |
| CB-03 | RF-08 · Limitar el cumplimiento al 120 % | Unidad de fórmula e integración del cálculo | Reutilizar fórmula y cálculo global |
| CB-04 | RF-09 · Ajustar metas por ausencias hábiles | Integración de cálculo y persistencia | Reutilizar prueba de ausencias solapadas |
| CB-05 | RF-10 · Mantener asignaciones idempotentes | Integración de servicio, vista y persistencia | Reutilizar asignación individual y masiva |
| CB-06 | RF-11 · Impedir escrituras de metas en períodos cerrados | Integración HTTP y persistencia | Reutilizar el caso de meta cerrada |
| CB-07 | RF-12 · Conservar el resultado del cierre | Integración de cierre, cálculo y persistencia | Reutilizar la prueba de histórico |
| CB-08 | RS-05 · Validar vigencia y uso del código de recuperación | Unidad del modelo | Reutilizar regresiones HTTP y focalizar el límite temporal |
| CB-09 | RS-06 · Rechazar escrituras sin validación CSRF | Integración HTTP, middleware y persistencia | Automatizar la verificación manual PF-048 |
| CB-10 | RS-07 · Mantener el ingreso ante fallo de publicación | Integración HTTP, persistencia y Channels simulado | Reutilizar el fallo simulado existente |

### CN-01 · Login válido

- **Requerimiento asociado:** RF-01, autenticación con credenciales válidas.
- **Objetivo:** Comprobar el acceso al portal con una cuenta activa.
- **Precondiciones:** Navegador sin sesión y funcionario ficticio activo con cambio inicial de clave completado.
- **Datos de entrada:** Usuario QA y contraseña válida de prueba.
- **Pasos:** 1. Abrir `/login/`. 2. Completar el formulario y enviarlo. 3. Comprobar la vista y el perfil activo.
- **Resultado esperado:** Se llega a `/inicio/` y aparece el nombre del funcionario ficticio en el menú de sesión.
- **Función o archivo relacionado:** `PortalLoginView` en `portal/views.py` y `portal/templates/portal/login.html`.
- **Principio de seguridad relacionado:** Confidencialidad, autenticación y OWASP A07.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-02 · Login incorrecto

- **Requerimiento asociado:** RS-01, rechazo de credenciales inválidas.
- **Objetivo:** Confirmar que una contraseña incorrecta no crea una sesión.
- **Precondiciones:** Navegador limpio y cuenta activa ficticia, sin intentos acumulados.
- **Datos de entrada:** Usuario válido de prueba y contraseña incorrecta.
- **Pasos:** 1. Enviar las credenciales desde `/login/`. 2. Observar el mensaje. 3. Abrir `/inicio/` en el mismo navegador.
- **Resultado esperado:** Se presenta un error de autenticación y la vista privada solicita iniciar sesión.
- **Función o archivo relacionado:** `PortalLoginView` y `portal/tests/test_auth.py::test_login_credenciales_incorrectas`.
- **Principio de seguridad relacionado:** Confidencialidad y OWASP A07.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-03 · Acceso restringido por roles

- **Requerimiento asociado:** RS-02, autorización por perfil.
- **Objetivo:** Comprobar la protección del mantenedor de roles.
- **Precondiciones:** Administrador y funcionario base ficticios. Una sesión separada por perfil.
- **Datos de entrada:** Ruta `/roles/` y un rol de catálogo ficticio visible para el administrador.
- **Pasos:** 1. Abrir el mantenedor como administrador y comprobar el registro. 2. Iniciar sesión como funcionario y comprobar su menú. 3. Abrir la misma ruta como funcionario.
- **Resultado esperado:** El administrador ve el listado. El funcionario no ve el acceso en el menú y la ruta presenta la página de acceso restringido, sin filas del catálogo.
- **Función o archivo relacionado:** `portal/crud/roles.py`, `portal/access.py` y `portal/tests/test_crud_roles.py`.
- **Principio de seguridad relacionado:** Confidencialidad, mínimo privilegio y OWASP A01.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-04 · Aislamiento entre delegaciones

- **Requerimiento asociado:** RS-03, aislamiento territorial.
- **Objetivo:** Comprobar que el alcance territorial se mantenga en el listado y el detalle.
- **Precondiciones:** Dos atenciones ficticias del mismo período, una en QA Norte y otra en QA Sur. Delegado autorizado solo para QA Norte. Folios y rutas de detalle conocidos por la preparación del caso.
- **Datos de entrada:** Sesión del delegado y los dos folios sintéticos.
- **Pasos:** 1. Abrir `/atenciones/` como delegado. 2. Localizar la atención de QA Norte. 3. Buscar el folio de QA Sur y abrir la ruta de detalle de ese registro ficticio.
- **Resultado esperado:** Se puede consultar la atención de QA Norte. La búsqueda de QA Sur no devuelve filas y el detalle se deniega sin mostrar datos del registro.
- **Función o archivo relacionado:** `attentions_scope()` y `AttentionDetailView` en `portal/crud/attentions.py`.
- **Principio de seguridad relacionado:** Confidencialidad y OWASP A01.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-05 · Registro de atención válida

- **Requerimiento asociado:** RF-02, alta de atención con folio único.
- **Objetivo:** Verificar el recorrido de ingreso y recuperación por folio desde el listado.
- **Precondiciones:** Cuenta con permiso de creación, período abierto, cuota disponible, catálogos activos, solicitante sintético nuevo y semana habilitada.
- **Datos de entrada:** RUT de prueba válido, nombre ficticio, contacto ficticio, tipo y subtipo vinculados y descripción «Solicitud ficticia de orientación EV4».
- **Pasos:** 1. Abrir `/atenciones/nuevo/`. 2. Llenar los campos requeridos y guardar una vez. 3. Ubicar la fila creada y buscar su folio.
- **Resultado esperado:** Aparece exactamente una fila del caso con folio en formato `ATN-####` y su detalle muestra los datos ingresados.
- **Función o archivo relacionado:** `AttentionCreateView`, `AttentionForm` y `portal/tests/test_crud_attentions.py::test_crear_atencion_numero_automatico`.
- **Principio de seguridad relacionado:** Integridad del registro.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-06 · Validación de formulario incorrecto

- **Requerimiento asociado:** RF-03, validación de la descripción de una atención.
- **Objetivo:** Confirmar que una descripción demasiado corta impide el alta.
- **Precondiciones:** Formulario habilitado, usuario con permiso y solicitante de prueba distinguible sin atenciones previas.
- **Datos de entrada:** Descripción `Corta` y demás campos válidos y ficticios.
- **Pasos:** 1. Completar y enviar el formulario. 2. Revisar la validación visible junto a la descripción. 3. Consultar el listado por el solicitante del caso.
- **Resultado esperado:** Se informa el mínimo de diez caracteres, no aparece un folio de éxito y la búsqueda no muestra una atención nueva.
- **Función o archivo relacionado:** `AttentionForm.clean()` en `portal/crud/forms.py` y `test_post_descripcion_corta`.
- **Principio de seguridad relacionado:** Integridad y validación de datos.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-07 · Creación y asignación de metas

- **Requerimiento asociado:** RF-04, gestión de metas institucionales y asignación de matrices.
- **Objetivo:** Verificar los dos recorridos administrativos desde la interfaz.
- **Precondiciones:** Administrador ficticio, período en curso, QA Norte, cargo evaluable con matriz previa y funcionario elegible sin asignación ni ausencias en el período. La meta institucional y la matriz por cargo se preparan como entidades distintas.
- **Datos de entrada:** Meta «Meta EV4 QA», indicador «Visitas QA» con unidad «visitas», valor base 0, objetivo 25,00 y ponderación de meta 35,00 %. Matriz del cargo con objetivo 10,00 para el ítem de prueba.
- **Pasos:** 1. Crear la meta en `/metas-institucionales/nueva/` y abrir su detalle. 2. Ir a Asignar metas, elegir período, delegación, cargo y funcionario y confirmar. 3. Abrir el detalle de cumplimiento del funcionario para el período.
- **Resultado esperado:** El detalle de la meta muestra el indicador con objetivo 25,00. La asignación informa un funcionario nuevo y la columna Meta de Cumplimiento muestra 10,00 para el ítem del funcionario.
- **Función o archivo relacionado:** `InstitutionalGoalView`, `GoalAssignmentView` y `operaciones/metas.py`.
- **Principio de seguridad relacionado:** Integridad y autorización de escritura por rol.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-08 · Actividad con evidencia

- **Requerimiento asociado:** RF-05, registro de actividad y revisión de evidencia exclusivamente fotográfica en JPEG o PNG.
- **Objetivo:** Verificar la carga y validación de ambos formatos admitidos y el rechazo de un documento PDF en Agenda.
- **Precondiciones:** Tarea abierta con ítem aplicable, período y semana habilitados, funcionario y revisor distintos y autorizados en la misma delegación, y almacenamiento temporal.
- **Datos de entrada:** Tres actividades ficticias del mismo funcionario («Visita EV4 QA JPEG», «Visita EV4 QA PNG» y «Visita EV4 QA PDF»), fecha hábil controlada, contacto sintético, ítem del cargo, una imagen JPEG, una PNG y un PDF válido. Cada archivo pesa menos de 2 MB.
- **Pasos:** 1. Registrar las tres actividades en Agenda como funcionario. 2. Adjuntar JPEG y PNG en sus filas y comprobar enlace y estado «Sin validar». 3. Intentar enviar el PDF en su propia fila y comprobar el rechazo y la ausencia de evidencia. 4. Iniciar sesión como revisor, ingresar los códigos de las actividades fotográficas y validar las dos evidencias. 5. Verificar el estado «Validada» y el enlace de cada foto, y confirmar que la actividad del PDF siga sin evidencia disponible para revisión.
- **Resultado esperado:** El selector anuncia JPEG y PNG. Ambos archivos se guardan con enlace en su actividad y pasan de «Sin validar» a «Validada» tras la revisión. El PDF se rechaza con un mensaje de archivo no válido y su actividad queda sin adjunto ni revisión disponible.
- **Función o archivo relacionado:** `ActivityCreateView`, `EvidenceCreateView` y `EvidenceValidateView` en `portal/agenda_views.py`.
- **Principio de seguridad relacionado:** Integridad y separación entre registro y revisión.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-09 · Consulta de resultados por período

- **Requerimiento asociado:** RF-06, consistencia de los resultados con el período activo.
- **Objetivo:** Comprobar que la selección global actualice Cumplimiento y persista al recargar.
- **Precondiciones:** Dos períodos ficticios para el mismo funcionario y delegación. Preparar resultados distinguibles, por ejemplo 40,00 % y 80,00 %, con un ítem y sin ajustes adicionales.
- **Datos de entrada:** Períodos QA A y QA B, resultado esperado por período y cuenta autorizada.
- **Pasos:** 1. Abrir `/cumplimiento/` y seleccionar QA A. 2. Comprobar el resultado. 3. Cambiar a QA B sin salir de la vista, recargar y verificar el selector y el resultado.
- **Resultado esperado:** QA A muestra 40,00 % y QA B, 80,00 %. Tras recargar permanecen QA B y su resultado.
- **Función o archivo relacionado:** `SwitchPeriodView`, `ComplianceView` y `portal/tests/test_global_period.py`.
- **Principio de seguridad relacionado:** Integridad de la consulta.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CN-10 · Cierre de sesión y protección de rutas

- **Requerimiento asociado:** RS-04, terminación de sesión.
- **Objetivo:** Confirmar que el portal vuelve a exigir autenticación después de cerrar sesión.
- **Precondiciones:** Sesión iniciada como funcionario ficticio y acceso comprobado a `/inicio/` y `/atenciones/`.
- **Datos de entrada:** Acción de cierre desde el menú y las dos rutas previamente accesibles.
- **Pasos:** 1. Seleccionar Cerrar sesión desde el portal. 2. Abrir de nuevo `/inicio/` y `/atenciones/` en el mismo navegador con navegación nueva.
- **Resultado esperado:** Ambas rutas llevan al inicio de sesión y ninguna muestra datos privados.
- **Función o archivo relacionado:** `PortalLogoutView` y mixins de acceso de las vistas privadas.
- **Principio de seguridad relacionado:** Confidencialidad, gestión de sesión y OWASP A07.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-01 · Validación interna de permisos

- **Requerimiento asociado:** RS-02, decisión de autorización por módulo y acción.
- **Objetivo:** Verificar directamente los permisos resueltos por el servicio.
- **Precondiciones:** Base de pruebas con roles base y usuarios sintéticos asociados.
- **Datos de entrada:** Funcionario con permiso `attentions.create`, sin `roles.view`, y superusuario para `roles.view`.
- **Pasos:** 1. Invocar `has_permission()` para cada combinación. 2. Comprobar cada booleano por separado.
- **Ramas internas:** Permiso presente, permiso ausente y retorno privilegiado del superusuario.
- **Resultado esperado:** `True`, `False` y `True`, respectivamente.
- **Función o archivo relacionado:** `portal/access.py::has_permission` y `portal/tests/test_permission_matrix.py::test_matriz_permisos`.
- **Clasificación y reutilización:** Unidad con modelos mediante `TestCase`. Reutilizar la matriz parametrizada y mantener la distinción con sus pruebas HTTP.
- **Principio de seguridad relacionado:** Confidencialidad, integridad y OWASP A01.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-02 · Límite diario de actividades

- **Requerimiento asociado:** RF-07, tope diario de registros computables por funcionario.
- **Objetivo:** Verificar el límite del cálculo de cumplimiento.
- **Precondiciones:** Funcionario, ítem y período sintéticos con actividades elegibles, realizadas y respaldadas por evidencia aprobada.
- **Datos de entrada:** Ocho actividades del funcionario en un día, con orden distinguible, y una actividad elegible al día siguiente.
- **Pasos:** 1. Llamar a `registros_contados()` tras preparar seis, siete y ocho registros del primer día. 2. Incluir la actividad del segundo día y volver a calcular.
- **Ramas internas:** Contador diario por debajo de siete, admisión del séptimo, descarte del octavo y contador independiente al cambiar la fecha.
- **Resultado esperado:** Los totales del primer día son 6, 7 y 7. Con el segundo día se cuentan ocho en total, siete del primer día y uno del segundo. El cálculo conserva los registros fuente.
- **Función o archivo relacionado:** `operaciones/calculos.py::registros_contados` y `portal/tests/test_cumplimiento.py::test_maximo_siete_actividades_por_dia`.
- **Clasificación y reutilización:** Integración de cálculo y ORM con `TestCase`. Usar el caso existente y ampliar allí las aserciones de frontera si faltan. La cuota de ingreso de atenciones se aplica en otra regla.
- **Principio de seguridad relacionado:** Integridad del indicador.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-03 · Tope del 120 %

- **Requerimiento asociado:** RF-08, máximo de cumplimiento por ítem y en el total.
- **Objetivo:** Verificar el tope de la fórmula y su aplicación al total con bonificación.
- **Precondiciones:** Tope de 1,20, ponderador total de 100 y datos sintéticos de una meta con bonificación válida para la comprobación global.
- **Datos de entrada:** Razones de 1,19, 1,20 y 1,21 con ponderador 100. Para el cálculo global, objetivo 10, 14 registros elegibles distribuidos en dos días y bonificación de 10 puntos.
- **Pasos:** 1. Invocar `puntaje_item()` para las tres razones. 2. Calcular el cumplimiento con la meta y bonificación del caso de integración.
- **Ramas internas:** Razón inferior, igual y superior al tope. En el cálculo global, suma de bonificación que excede el máximo ponderado.
- **Resultado esperado:** Puntajes 119,00, 120,00 y 120,00. El caso global mantiene el resultado final en 120,00 % con bonificación computada de 10 puntos.
- **Función o archivo relacionado:** `operaciones/calculos.py::{puntaje_item,calcular_cumplimiento}`.
- **Clasificación y reutilización:** Unidad de fórmula con `SimpleTestCase` e integración global con `TestCase`. Reutilizar `test_cumplimiento.py::test_tope_de_120_por_ciento` y `test_metas_dashboard.py::test_tope_global_aun_con_bonificaciones`. Completar solo los puntos de frontera que falten.
- **Principio de seguridad relacionado:** Integridad del cálculo.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-04 · Ajuste por ausencias

- **Requerimiento asociado:** RF-09, ajuste proporcional por ausencias hábiles.
- **Objetivo:** Comprobar que los días solapados se cuenten una sola vez.
- **Precondiciones:** Escenario sintético de cinco días hábiles, de lunes a viernes, con una meta base de 10,00.
- **Datos de entrada:** Ausencias lunes a martes y martes a miércoles. Control con el mismo período sin ausencias.
- **Pasos:** 1. Calcular el factor de control. 2. Registrar ambas ausencias y comprobar días libres, factor y meta ajustada.
- **Ramas internas:** Conjunto vacío de ausencias y unión de intervalos con día repetido. Ajuste de la meta ordinaria a partir de días efectivos.
- **Resultado esperado:** El control tiene factor 1 y meta 10,00. Con ausencias hay tres días hábiles libres, factor 0,40 y meta ajustada de 4,00.
- **Función o archivo relacionado:** `dias_libres()`, `factor_ajuste()` y `meta_ajustada()` en `operaciones/calculos.py`.
- **Clasificación y reutilización:** Integración de cálculo y ORM con `TestCase`. Reutilizar `test_ausencias_solapadas_y_limites_del_semaforo` y añadir el control sin ausencias solo si falta en la suite seleccionada.
- **Principio de seguridad relacionado:** Integridad y exactitud del indicador.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-05 · Prevención de asignaciones duplicadas

- **Requerimiento asociado:** RF-10, asignación idempotente por período y funcionario.
- **Objetivo:** Comprobar que repetir una asignación conserve sus valores y no cree filas duplicadas.
- **Precondiciones:** Dos funcionarios elegibles A y B del mismo cargo y delegación en un período abierto. Matriz de un ítem sin asignaciones iniciales.
- **Datos de entrada:** Objetivo 10,00 en la primera asignación individual. Objetivo de matriz actualizado a 15,00 antes de la asignación masiva.
- **Pasos:** 1. Asignar a A. 2. Cambiar el objetivo de matriz. 3. Ejecutar dos veces la asignación masiva. 4. Consultar las asignaciones persistidas del escenario.
- **Ramas internas:** Funcionario nuevo, mezcla de funcionario ya asignado y nuevo, y conjunto compuesto exclusivamente por asignaciones existentes.
- **Resultado esperado:** A conserva 10,00, B recibe 15,00 y la repetición deja exactamente dos filas, una por funcionario e ítem.
- **Función o archivo relacionado:** `operaciones/metas.py::asignar_matriz` y `EmployeeGoalAssignment`.
- **Clasificación y reutilización:** Integración de vista, servicio y persistencia con `TestCase`. Reutilizar `test_asignacion_individual_masiva_idempotente_y_precedencia`.
- **Principio de seguridad relacionado:** Integridad y unicidad.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-06 · Protección de períodos cerrados

- **Requerimiento asociado:** RF-11, bloqueo de cambios de metas en un período cerrado.
- **Objetivo:** Verificar que cerrar el período retire la edición aunque el usuario conserve su permiso.
- **Precondiciones:** Administrador autorizado, meta sintética con indicador de objetivo 10,00 y período en curso.
- **Datos de entrada:** Objetivo 12,00 para el control con período abierto y 13,00 para el intento sobre la misma meta después del cierre.
- **Pasos:** 1. Comprobar que una edición válida se puede guardar en el período abierto. 2. Cerrar el período en el escenario de prueba. 3. Consultar la vista de edición e intentar guardar un nuevo valor. 4. Recargar la meta y el indicador desde la base de pruebas.
- **Ramas internas:** Búsqueda con `status="En curso"` permite la escritura cuando coincide. Período cerrado renderiza detalle en GET y la búsqueda de período editable falla en POST antes de guardar.
- **Resultado esperado:** El control aplica 12,00. Tras el cierre el GET muestra detalle sin formulario de edición, el POST de cambio devuelve 404 y se conserva 12,00.
- **Función o archivo relacionado:** `InstitutionalGoalView.get()` y `post()` en `portal/institutional_goals.py`.
- **Clasificación y reutilización:** Integración HTTP y persistencia con `TestCase`. Reutilizar `test_meta_con_tareas_y_meta_cerrada_conservan_sus_datos` y completar únicamente la aserción del control abierto o de lectura si falta.
- **Principio de seguridad relacionado:** Integridad del período cerrado.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-07 · Conservación del resultado histórico

- **Requerimiento asociado:** RF-12, conservación de puntaje y alcance del cierre.
- **Objetivo:** Verificar que la consulta histórica lea el resultado registrado al cierre.
- **Precondiciones:** Período origen, destino abierto posterior, funcionario y dos delegaciones ficticias. Reloj controlado en la fecha de corte.
- **Datos de entrada:** Meta de 10 unidades y un registro elegible antes del corte con ponderación total de 100. Un segundo registro posterior al corte.
- **Pasos:** 1. Cerrar el origen y consultar el resultado por su delegación. 2. Cambiar en la base de pruebas el nombre del ítem, la delegación del funcionario y la validación actual de la evidencia. 3. Consultar de nuevo por la delegación de origen y por la nueva.
- **Ramas internas:** Captura al cierre con corte temporal, lectura del resultado guardado con delegación coincidente y exclusión cuando la delegación consultada difiere.
- **Resultado esperado:** Se conserva 10,00 %, el nombre anterior del ítem y solo el registro anterior al corte. La consulta del histórico desde la delegación nueva devuelve vacío para ese funcionario.
- **Función o archivo relacionado:** `cerrar_trimestre()`, `capturar_resultados()` y `calcular_cumplimiento()`.
- **Clasificación y reutilización:** Integración entre servicios y base de pruebas. Reutilizar `test_cierre_conserva_resultado_nombre_y_alcance_historico`.
- **Principio de seguridad relacionado:** Integridad y trazabilidad del histórico.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-08 · Validación de códigos de recuperación

- **Requerimiento asociado:** RS-05, validez de códigos de un solo uso.
- **Objetivo:** Verificar el límite temporal, los intentos y el estado de uso directamente en el modelo.
- **Precondiciones:** Código sintético y reloj fijo, sin envío de correo. Preparar una instancia independiente o restaurar sus campos antes de cada variante.
- **Datos de entrada:** Código sin usar con intentos disponibles, instante anterior, igual y posterior a `expires_at`, código con `used_at` y código con `attempts == max_attempts`.
- **Pasos:** 1. Evaluar `is_valid()` en los tres instantes. 2. Volver a evaluar en un instante vigente con código usado y con intentos agotados.
- **Ramas internas:** `now > expires_at`, retorno temprano por uso o expiración, y comparación estricta `attempts < max_attempts`.
- **Resultado esperado:** El código sin usar y con intentos disponibles es válido antes y en el instante exacto de expiración según la regla de la línea base. Después, usado o con intentos agotados, es inválido.
- **Función o archivo relacionado:** `portal/models.py::PasswordResetCode.is_expired` e `is_valid`.
- **Clasificación y reutilización:** Unidad del modelo Django. Reutilizar como regresión complementaria `test_recovery_codigo_vencido` y `test_recovery_codigo_usado_no_reutilizable`. Agregar solo la cobertura directa de modelo necesaria para las ramas y el instante exacto.
- **Principio de seguridad relacionado:** Confidencialidad y OWASP A07.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-09 · Protección CSRF y ausencia de cambios no autorizados

- **Requerimiento asociado:** RS-06, validación CSRF en operaciones de escritura.
- **Objetivo:** Comprobar el rechazo sin token y la ausencia de escritura del caso rechazado.
- **Precondiciones:** `Client(enforce_csrf_checks=True)`, usuario autorizado para crear atenciones, sesión iniciada, formulario apto, middleware activo y estado de la base de pruebas conocido.
- **Datos de entrada:** Datos ficticios válidos para dos atenciones distinguibles, una sin token y otra con token emitido por el formulario de la misma sesión.
- **Pasos:** 1. Abrir el formulario. 2. Enviar el primer registro omitiendo el token y consultar su existencia. 3. Enviar el segundo con token válido como control.
- **Ramas internas:** El middleware corta la solicitud sin token antes de ejecutar la vista. Con token válido, el middleware deja continuar la solicitud hacia una creación autorizada.
- **Resultado esperado:** La primera solicitud responde 403, no aparece la atención rechazada y el total permanece igual. El control responde 302 y persiste una única atención identificada como la del control.
- **Función o archivo relacionado:** `config/settings.py`, `CsrfViewMiddleware` y `AttentionCreateView`.
- **Clasificación y reutilización:** Integración Django con cliente HTTP y ORM. Convertir PF-048 en regresión automatizada con control de persistencia.
- **Principio de seguridad relacionado:** Integridad y OWASP A01.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

### CB-10 · Persistencia de atenciones ante fallo simulado de Redis

- **Requerimiento asociado:** RS-07, continuidad del ingreso cuando falla la publicación en tiempo real.
- **Objetivo:** Confirmar que el registro sobrevive a un error de publicación y que el incidente es observable.
- **Precondiciones:** Cuenta, catálogo y solicitante ficticios. Cliente Django, base de pruebas y capa de canales simulada. Sin conexión a Redis real.
- **Datos de entrada:** Una atención válida de prueba y simulación de `group_send()` con `ConnectionError`.
- **Pasos:** 1. Sustituir la capa de canales en `portal.crud.attentions`. 2. Enviar el formulario por el cliente Django. 3. Ejecutar los callbacks de confirmación capturados. 4. Comprobar respuesta, bitácora y persistencia del registro identificado.
- **Ramas internas:** Registro correcto y publicación diferida mediante `transaction.on_commit()`. El publicador captura la excepción de la capa de canales y registra una advertencia.
- **Resultado esperado:** La respuesta es 302, existe exactamente una atención del caso y se registra al menos una advertencia de publicación. El caso de emisión normal de la suite sirve como referencia para la rama sin fallo.
- **Función o archivo relacionado:** `portal/crud/attentions.py::{_send_attention_event,_broadcast_attention}` y `portal/tests/test_realtime.py`.
- **Clasificación y reutilización:** Integración HTTP y persistencia con `TestCase` y dependencia simulada. Reutilizar `test_sin_redis_la_atencion_igual_se_guarda` y precisar la aserción de unicidad si hace falta.
- **Principio de seguridad relacionado:** Disponibilidad, trazabilidad y OWASP A10.
- **Resultado obtenido:** Pendiente.
- **Evidencia:** Pendiente.

## 9. Relación con seguridad de la información

| Principio | Qué se comprobará y casos vinculados | Relación OWASP Top 10:2025 |
| --- | --- | --- |
| Confidencialidad | Solo una sesión válida y un perfil autorizado pueden consultar las vistas y los registros de su alcance. CN-01 a CN-04, CN-10, CB-01 y CB-08. | A01, control de acceso. A07, fallos de autenticación. |
| Integridad | Entrada válida, escrituras autorizadas, asignación sin duplicados, límites de cálculo y conservación de resultados. CN-05 a CN-09 y CB-01 a CB-07 y CB-09 según su objetivo. | A01 para autorización y CSRF. El resto se verifica como reglas de negocio y consistencia de datos. |
| Disponibilidad | El ingreso de una atención conserva su comportamiento ante la indisponibilidad simulada del canal de publicación. CB-10. | A10, gestión de condiciones excepcionales. Se observa una advertencia en el registro como evidencia de diagnóstico. |

ISO/IEC 27000 proporciona el marco conceptual de la familia de sistemas de gestión de seguridad de la información. ISO/IEC 27001 vincula la preservación de confidencialidad, integridad y disponibilidad con la gestión de riesgos. Este plan aplica esos principios a controles y comportamientos verificables del SGR. Su alcance es la evaluación del software en el entorno aislado descrito. [ISO/IEC 27000](https://committee.iso.org/standard/27000) · [ISO/IEC 27001](https://www.iso.org/standard/27001) · [OWASP Top 10:2025](https://top10.owasp.org/)

### Antecedentes versionados

- [Matriz funcional anterior](../pruebas/pruebas_funcionales.md), incluidos los casos de acceso y la comprobación manual PF-048.
- [Registro de integración del PR #53](../integracion-pr53.md), con la regresión histórica de Django y las comprobaciones en Edge.
- [Validación visual de metas y tableros](../validacion-visual-metas-dashboard.md), con recorridos de creación, asignación y consulta histórica.
