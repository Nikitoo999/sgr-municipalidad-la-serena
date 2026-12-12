# EV4 · Ramas pendientes y metas propuestas

Las metas de esta página son propuestas para una futura ampliación. Se mantienen los criterios de aceptación y las cifras históricas de los planes previos. Coverage.py mide transiciones de código, por lo que dos comportamientos comprobados pueden corresponder a una misma línea.

| Área | Rama o escenario pendiente | Meta justificada |
| --- | --- | --- |
| Permisos, CB-01 | El contexto focal deja sin recorrer el retorno cuando el usuario carece de rol. | Alcanzar 4/4 ramas de `has_permission` con un sujeto ficticio sin rol. Es una frontera de denegación. |
| Cómputo, CB-02 | La interrupción por fecha de corte queda fuera de ese contexto, que mide el límite diario. El corte se comprueba en el cierre histórico. | Medir 6/6 ramas del contador en un escenario que combine límite y fecha de corte, sin duplicar el resultado histórico. |
| Ausencias, CB-04 | Quedan fuera la ruta de días precargados y el caso de cero días hábiles. | Comparar resultados con y sin precarga y añadir un período sin días hábiles. Objetivos: 4/4 ramas de `dias_libres` y 2/2 de `factor_ajuste`. |
| Asignación, CB-05 | El escenario idempotente deja fuera cargo sin matriz y falta de elegibles. | Cubrir los rechazos restantes de `asignar_matriz` y comprobar que ninguno deja asignaciones parciales. Objetivo: 8/8 ramas. |
| Búsqueda, SEG-01 | Se ejerce SQLite. La consulta alternativa de MariaDB queda fuera. | Verificar paridad de búsqueda literal y alcance en una instancia aislada con datos ficticios si esa plataforma se habilita para evaluación. |
| Archivo, SEG-04 | El caso de rechazo por contenido no recorre todos los caminos de permisos, revisión previa y validación. | Añadir fronteras de tamaño y autorización mediante fixtures, y conservar JPEG/PNG en CN-08 como control positivo de navegador. |
| Disponibilidad, SEG-05 | El simulador cubre un fallo del publicador y recuperación de acceso 404. Quedan fuera caídas de infraestructura, capacidad y servicios desplegados. | Mantener regresiones deterministas para fallo y recuperación de dependencias locales. |

Se propone elevar la cobertura focal de ramas de las funciones seleccionadas del SGR a **70 %** tras incorporar esos escenarios de riesgo. El objetivo responde a decisiones concretas y conserva la distinción entre porcentaje técnico y aceptación académica. 
