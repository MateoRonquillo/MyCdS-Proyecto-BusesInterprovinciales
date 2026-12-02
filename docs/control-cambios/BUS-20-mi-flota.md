# BUS-20: Mi flota, plantillas y rotación de ida y vuelta

Solicitud [BUS-20](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-20),
tipo Normal; riesgo Medium, impacto Moderate / Limited y urgencia Medium,
pendientes de evaluación operativa. Responsable: Mateo Ronquillo. Evaluador:
David Israel Rodriguez Jiménez. No se registra una aprobación ni una ventana
productiva ficticia.

Rama `feature/BUS-20-mi-flota-plantillas`, desde `develop` en `552cd2d`.
Los cambios se agrupan en commits de backend, frontend y documentación.
No se ha creado un PR. Integración propuesta hacia `develop`
con las dos revisiones exigidas por CONTRIBUTING.md. No se publica una versión.

## Alcance implementado

- Desplegable Mi flota para cooperativa: Grupos de Buses, Mis Vehículos y
  Plantillas de asientos. Apertura con teclado, estado expandido y enlace activo.
- Habilitación de las rutas existentes de grupos y plantillas; edición del grupo
  desde su nombre sin navegar a una ruta inexistente.
- Opciones de flota completas para los selectores: grupos y plantillas propios,
  modelos, estado y grupo de vehículos y metadatos de frecuencias. El personal
  sin rol gestor no recibe los catálogos de grupos y plantillas.
- El mapa interpreta pisos, tipos y servicios, conservando los números globales
  de asiento. Mantiene la selección y el bloqueo de asientos ocupados.
- Los asientos Normal muestran únicamente su número; el nombre accesible sigue
  indicando el tipo. VIP y tipos personalizados conservan sus identificadores.
- Servicios con iconos de baño, escalera y puerta, esquema de ubicación,
  indicador de piso, vista sobre el mapa y listado con eliminación individual.
  El panel se sitúa junto al mapa en escritorio y se apila en pantallas estrechas.
- Instrucciones, avisos de estado y validación de capacidad, tipos y pisos.
  El editor se reinicia al abrir otro registro.
- Hoja de trabajo en matriz: ruta y horario en filas, fechas `DD-MM-AAAA` en
  columnas y buses en cada celda. Intervalos de 2, 7 o 14 días, búsqueda por ruta,
  grupo o vehículo, días de parada conservados y asignaciones automáticas
  identificadas. Se preservan las acciones de crear jornadas y retirar registros
  mediante confirmación. La primera columna permanece visible al desplazar fechas.
- Al crear una jornada se pueden elegir frecuencias de ida o vuelta del grupo
  del vehículo, aunque el bus de referencia de la frecuencia sea otro.

- Circuitos por grupo con ida y ruta inversa al día siguiente, ordenados por
  parejas. Cada vehículo avanza diagonalmente por las filas; las paradas
  completan el ciclo. Se pueden guardar rotaciones de 2, 7 o 14 días.
- Configuración explícita del regreso con hora, precio y referencia ANT. La
  planificación automática exige todas las parejas completas y suficientes buses;
  no inventa horarios ni convierte retrospectivamente rutas antiguas.
- Buses en parada en la última fila, con alta por uno o varios días consecutivos.
  Un conflicto revierte la operación completa; repetir un alta existente no duplica.
- Reemplazo confirmado por el usuario: el bus seleccionado cubre la ida y la
  vuelta del día siguiente. Debe estar activo, pertenecer al mismo grupo y estar
  en parada ambos días. Se intercambian también sus posiciones futuras guardadas
  para conservar la diagonal. Las reservas activas afectadas bloquean toda la
  operación. Se limpian las asignaciones de tripulación afectadas para revisarlas.

Se reutilizan los modelos de BUS-10 y se amplían las API operativas. No hay migraciones,
renumeración del historial ni cambios destructivos de datos. Los campos añadidos
a `/api/v1/panel/opciones` amplían su respuesta conservando los anteriores.

## Validación local del 2 de diciembre de 2026

| Comprobación | Resultado |
|---|---|
| Frontend en Node 22 | 46 pruebas aprobadas y compilación correcta |
| Backend en Python 3.12 | 89 aprobadas y 6 omitidas |
| Grupo, plantilla, frecuencia y autorización | Regresión aprobada: dos buses propios, rechazo de buses ajenos, diseño de dos pisos conservado y opciones aisladas por cooperativa |
| Navegador con cuenta cooperativa demo | Apertura con Enter, asignación con barra espaciadora, guardado y reapertura de plantilla, grupo con dos vehículos y filtro de bus por grupo en frecuencia |
| Arranque local | db, backend y frontend saludables |
| Espacios respetando CRLF existentes | `git -c core.whitespace=cr-at-eol diff --check` correcto |

La rotación, alta de paradas, parejas incompletas, reemplazo de ambos trayectos,
conflictos con reservas futuras y reversión transaccional se cubrieron con siete
regresiones aprobadas también en MySQL 8 desechable. Esa base se eliminó tras
la prueba. Las seis omisiones del pase completo corresponden a pruebas de
migración/concurrencia no incluidas en este pase; no se certifican aquí.

En navegador se generaron siete días para el grupo sintético **DEMO BUS-20 ·
Ida, vuelta y paradas**, con cuatro vehículos T201–T204. Se sustituyó T201 por
T203 en la ida del 02-12 y el regreso del 03-12, conservando sus posiciones
posteriores. Se comprobó además el registro idempotente de parada de dos días.
Los registros previos y sus reservas se conservaron. Las rutas antiguas sin
pareja requieren configurar un regreso antes de generar su rotación.

![Ida, vuelta y buses en parada](../evidencias/BUS-20/BUS-20-rotacion-reemplazo.png)

Los resultados corresponden al árbol local, no a CI de un commit publicado.
La comprobación de teclado no constituye una auditoría integral de WCAG.

En la base local de pruebas se dejaron el grupo **DEMO BUS-20 · Sierra**, con
DEMO-001 y DEMO-002, y la plantilla **DEMO BUS-20 · Dos pisos accesible**, con
nueve asientos, dos pisos y dos servicios. No se modificaron las frecuencias
existentes con reservas para convertirlas al nuevo grupo; la asociación de una
nueva frecuencia se verificó en la regresión desechable.

![Asientos y servicios](../evidencias/BUS-20/BUS-20-servicios-visuales.jpg)

![Grupo con dos vehículos](../evidencias/BUS-20/BUS-20-grupo-buses.jpg)

![Selector de frecuencia filtrado por grupo](../evidencias/BUS-20/BUS-20-frecuencia-grupo.jpg)

## Implementación y reversión

Se reconstruyeron y actualizaron los contenedores locales de backend y frontend,
conservando el volumen de pruebas activo y el volumen anterior. No se desplegó
en producción. Antes de producción, respaldar la planificación y revisar el cambio de reglas
operativas: la generación automática ahora requiere parejas completas. Para
revertir código, restaurar las imágenes anteriores de ambos servicios y revisar
las jornadas creadas o intercambiadas con el responsable operativo; no borrar volúmenes ni eliminar datos históricos.

Antes de integrar y desplegar: evaluación operativa real, aprobación del cambio,
ventana coordinada, dos revisiones técnicas y CI de la integración con develop.


## Revisión del panel: datos y selección directa del bus

En la base local de pruebas se desactivaron las frecuencias antiguas 1, 2, 3 y 6
exclusivamente de DEMO Sierra Centro, sin grupo. Eran ejemplos previos con
salidas del mismo trayecto a diferentes horas, sin regreso configurado; no se
fusionaron rutas con diferentes propietarios ni se eliminaron registros.
Se conservaron las diez reservas y las 43 jornadas existentes en toda la base.
El circuito activo de ejemplo mantiene Ambato → Quito (ida), Quito → Ambato
(vuelta al día siguiente) y paradas al final. Los ejemplos antiguos se pueden
consultar activando «Incluir frecuencias inactivas» en la hoja.

El nombre de cada bus es ahora un botón con flecha y nombre accesible. Pulsar
una ida o vuelta abre las opciones de sustitución de la pareja completa; desde
la vuelta se toma la ida del día anterior. Pulsar un bus en parada permite elegir
la salida a sustituir y lo preselecciona como reemplazo. Las operaciones siguen
validando ambos días y las reservas en backend; no se aplicaron nuevos
reemplazos en esta revisión visual.

Frontend: 46 pruebas y compilación aprobadas. Nuevas regresiones cubren historial
inactivo, apertura desde regreso y selección desde parada. Se verificó en
navegador el circuito sin filas antiguas y la selección de T201 desde el regreso
de T203 del 03-12 y desde su parada del 02-12. Backend sin cambios en esta revisión.

Reversión de los datos de esta revisión: reactivar únicamente las frecuencias
1, 2, 3 y 6 de DEMO Sierra Centro, tras comprobar que siguen siendo los mismos
registros demo. Sus datos anteriores de activo=true están respaldados en
`/tmp/BUS-20-frecuencias-demo-antes.json` del contenedor backend actual. No borrar
reservas o jornadas para revertir.

![Hoja ordenada y buses seleccionables](../evidencias/BUS-20/BUS-20-hoja-ordenada.png)

![Selector de sustituto desde el regreso](../evidencias/BUS-20/BUS-20-selector-bus.png)


## Formulario técnico pendiente de guardar

El usuario solicita completar siempre el formulario adjunto «Proponer un cambio
técnico». En esta sesión el conector no expone operaciones para editar ese
formulario y el navegador devuelve «Local browser use is disabled in Work
settings». La descripción y las evidencias de Jira no sustituyen el formulario.
Contenido preparado para trasladar a sus campos, conservando los que ya existan:

- **Objetivo y justificación:** habilitar la gestión de grupos, vehículos y
  plantillas desde Mi flota y organizar la hoja de trabajo por circuitos de ida
  y vuelta al día siguiente, con sustituciones desde buses en parada.
- **Alcance:** navegación accesible, editor de pisos/asientos/servicios, opciones
  aisladas por cooperativa, matriz de fechas, configuración explícita del regreso,
  generación de rotación y reemplazo transaccional de ambos trayectos.
- **Riesgo e impacto:** clasificación inicial Medium / Moderate-Limited, sujeta a
  revisión operativa por afectar jornadas y posiciones futuras. Una sustitución
  requiere parada ambos días; las reservas afectadas bloquean el cambio.
- **Evaluación operativa:** Israel; resultado pendiente. Revisar horarios,
  disponibilidad, continuidad diagonal y tripulación de jornadas sustituidas.
- **Implementación:** integrar feature/BUS-20-mi-flota-plantillas hacia develop
  con dos revisiones; respaldar planificación, reconstruir backend/frontend y
  verificar circuito completo en la ventana que acuerde el equipo. Sin migraciones.
- **Pruebas:** 46 frontend y compilación aprobadas; pase backend previo 89 aprobadas
  y seis omitidas, más siete regresiones MySQL aprobadas. Verificación visual
  de ida/vuelta, paradas y selector desde bus asignado y desde parada.
- **Reversión:** restaurar imágenes anteriores y coordinar la restauración de
  jornadas creadas/intercambiadas desde el respaldo; preservar reservas e historial.
  Para la limpieza local demo, reactivar frecuencias 1, 2, 3 y 6 si corresponde.
- **Revisión posterior:** comprobar continuidad del circuito, reservas, tripulación
  y registros después del despliegue. Resultado pendiente de ejecución real.
- **Responsable:** Mateo Ronquillo. **Ventana y aprobadores:** pendientes de
  coordinación; no se registran decisiones de aprobación ficticias.

El formulario adjunto permanece pendiente de guardar y verificar en Jira.
