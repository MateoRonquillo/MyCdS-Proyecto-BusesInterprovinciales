# BUS-21: venta en ruta de chofer y ayudante

Estado final (02-12-2026): implementadas venta para ambos tripulantes, flota,
promociones multiruta por cooperativa sin portada, cambio de bus ida/regreso,
rutas propias y paradas con horas/minutos y porcentaje. Validación repetida:
102 backend aprobadas y 7 omitidas por requerir MySQL; 50 frontend aprobadas y build
correcto. Commits locales de código: `089bafb` y `c2a55e0`.
Formulario técnico resumido, enviado y verificado. Descripción y evidencias de
Jira muestran el alcance final y enlaces puntuales a los adjuntos.

Los apartados siguientes conservan el registro de las etapas anteriores. Las
referencias a ausencia de commits, modalidades de portada y formulario pendiente
describen momentos previos y quedan sustituidas por este estado final.

Solicitud: [BUS-21](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-21).
Fecha de revisión: 02-12-2026, America/Guayaquil.
Rama creada: `feature/BUS-21-venta-en-ruta-tripulacion`, desde
`origin/develop` en `552cd2d`. Destino de integración propuesto: `develop`.
La rama anterior `feature/BUS-20-configuracion-mi-flota` conserva sus commits.
El árbol inicial estaba limpio. No se han creado commits, PR ni tags de BUS-21.

## Diagnóstico y corrección

El ayudante estaba excluido del menú, del router y de las dos operaciones de venta
en ruta. El chofer se autorizaba únicamente mediante la asignación fija del bus,
aunque la hoja de trabajo tuviera otra tripulación. Además se permitía vender una
salida finalizada. Estos fallos se verificaron en el código y con regresiones.
No se atribuye el mensaje vacío de la captura a una causa única: también puede
indicar falta real de asignación, frecuencia inactiva o bus en parada.

Ambos roles tienen ahora acceso a Venta en ruta. La API resuelve el bus efectivo
mediante la planificación y verifica la tripulación de su jornada del día. Esta
prevalece sobre el bus fijo, incluso si el campo está vacío. Solo sin jornada se
conserva el respaldo de la asignación fija. La cooperativa siempre debe coincidir.
La consulta de mis salidas, el manifiesto y la descarga/validación del boleto
respetan la asignación diaria y las rotaciones del grupo.

La fecha válida es hoy en America/Guayaquil. Se mantienen salidas programadas y
en curso; las finalizadas se muestran con venta deshabilitada y la API rechaza
nuevas operaciones. Un reintento válido recupera una venta previa incluso después
de finalizar la salida, sin emitir nuevos documentos.

Se conservan precio calculado por servidor, tarifa por tramo o completa, asientos
libres por segmento, cobro en efectivo, registro de abordaje y lote transaccional.
El frontend conserva la clave y los datos ante una respuesta incierta. No hay
migraciones, cambios de dependencias ni modificaciones de datos de la app activa.

## Validación

- Backend Python 3.12 y SQLite aislado: **90 aprobadas, 7 omitidas**.
  Las omisiones son 4 migraciones MySQL y 3 casos de concurrencia MySQL.
- Frontend Node 22: **35 aprobadas** y compilación Vite satisfactoria.
- MySQL 8 desechable: **46 aprobadas**, incluidos los tres casos de concurrencia.
  Las cuatro pruebas de migraciones no forman parte de esta ejecución MySQL.
- `git diff --check`: sin errores.

Evidencias: [backend](../evidencias/BUS-21/backend.xml),
[frontend](../evidencias/BUS-21/frontend.xml),
[MySQL](../evidencias/BUS-21/mysql.xml).
La primera comprobación frontend mezcló pruebas heredadas de la imagen de
herramientas: se corrigió usando una copia exclusiva de la rama actual. El primer
arranque backend omitía DATABASE_URL y las nuevas fixtures requerían insertar al
ayudante antes de su jornada; se corrigió la preparación y se repitió la suite.
No se presentan estos intentos fallidos como validación satisfactoria.

La nueva prueba MySQL de chofer y ayudante compitiendo por el último asiento se
incluye en CI. Los tests cubren jornada por encima del bus fijo, rotación efectiva,
PDF, manifiesto, reintento, otros días, tramo anterior, cooperativa ajena, capacidad,
precio completo y reversión de lote con cédula inválida.

## Control del cambio y reversión

Responsable técnico: Mateo Ronquillo. Evaluador operativo: David Israel Rodriguez
Jiménez, siguiendo el responsable establecido en cambios anteriores. Resultado:
Pendiente. Los aprobadores existentes de Jira (David Israel y Mateo) se conservan;
no se ha registrado ninguna decisión en su nombre.

Clasificación técnica inicial: Normal; riesgo Medium por permisos de venta y
concurrencia; impacto Moderate / Limited en operación de tripulación; urgencia
Medium. Motivo New functionality. Entorno Desarrollo/pruebas, sin hardware afectado.
Estimación de implementación: 4 horas, orientativa; no es tiempo ejecutado ni ventana.

Formulario adjunto «BUS - Propuesta de cambio técnico»: sus 14 campos se rellenaron,
se guardaron y se verificaron tras recargar. Se incorporaron los resultados finales
y se envió el formulario técnico completo. Jira muestra Submitted y conserva los
resultados finales (90/35/46 aprobadas); captura en
[formulario-jira.jpg](../evidencias/BUS-21/formulario-jira.jpg). El paquete
BUS-21-evidencias.zip se adjuntó a la solicitud como evidencia (adjunto 10056). Se conserva el enlace al repositorio real: la rama no se ha
publicado y todavía no hay PR. No se inventa un enlace de rama remota.

Las fechas previstas/reales de despliegue, vencimiento, versión de publicación,
servicios de catálogo y grupos adicionales sin designación permanecen sin un valor
inventado. Su situación se registra como pendiente o no aplicable en la solicitud.
No se crean evaluaciones operativas favorables ni autorizaciones productivas.

Antes de producción: revisión de las asignaciones vigentes, respaldo, dos revisiones
técnicas, evaluación real, aprobación y ventana coordinada. Para revertir, restaurar
las imágenes anteriores del frontend/backend. Mantener ventas, pagos, boletos y
abordajes emitidos y conciliar lo realizado. No es necesario revertir esquema.
La versión anterior vuelve a excluir al ayudante de la venta en ruta.

## Verificación de localhost tras la captura del usuario

La primera entrega solo verificó código y contenedores de pruebas; no actualizó
los servicios abiertos en localhost:8080. El usuario confirmó con una nueva captura
que el panel seguía vacío. La inspección de los datos confirmó una segunda causa:
las cuentas demo 5/6 estaban en jornada 2, frecuencia 1 inactiva desde BUS-20; las
frecuencias activas 7/8 de la cooperativa no tenían tripulación del día.

Se construyó un entorno de integración local conservando BUS-20 en `6c39482` y
aplicando los cambios BUS-21 sobre una copia temporal en `/tmp/BUS-21-runtime`.
Se resolvió únicamente la importación compartida de `paneles.py`, incluyendo
`frecuencias_en_orden` y `asignacion_tripulante`. No se fusionaron ramas ni se
incorporaron commits de BUS-20 a esta rama. Las imágenes locales
`bus21-runtime-backend:local` y `bus21-runtime-frontend:local` usan esa combinación.
Validación combinada: **97 backend aprobadas, 7 omitidas; 50 frontend aprobadas y
compilación correcta**. Se recrearon solo backend y frontend mediante el override
`/tmp/BUS-21-runtime/compose.local.yaml`; la base MySQL y su volumen
`mycds-bus19-1-2-1-test-data` se conservaron. No es un despliegue productivo.

Para probar con las cuentas demo se creó la unidad sintética **V21 · DEMO-V21**
(bus 11), frecuencia 9 de Ambato a Quito (ruta 5), precio USD 5, salida hoy
02-12-2026 a las 15:31, duración 2,5 horas, jornada 47. Se retiró exclusivamente la
tripulación 5/6 de la jornada 2 de la frecuencia inactiva y se asignó a la nueva.
No se reactivaron frecuencias ni se alteraron las jornadas del circuito BUS-20.
El estado previo y los IDs nuevos constan en
[asignacion-demo-local.json](../evidencias/BUS-21/asignacion-demo-local.json).

Navegador en localhost: login real de chofer y ayudante; ambos ven Venta en ruta y
la salida vigente V21. Se emitió una venta sintética por cada rol: reservas 11/12,
asientos 1/2, USD 5 cada una, efectivo aprobado, boleto y abordaje registrado por
su usuario. Las diez reservas anteriores se conservaron; ahora hay doce.
Prueba de persistencia en
[ventas-locales.json](../evidencias/BUS-21/ventas-locales.json).

![Venta del chofer](../evidencias/BUS-21/venta-chofer-local.jpg)

![Venta del ayudante](../evidencias/BUS-21/venta-ayudante-local.jpg)

La demo de hoy finaliza a las 18:01: después se muestra como finalizada y no permite
nuevas ventas. Mañana requiere una nueva jornada; no se deben mover fechas ni
ocultar la restricción diaria para simular disponibilidad.

Reversión local: usar las imágenes previas del proyecto, aún conservadas, y recrear
solo sus servicios con compose.yaml y compose.test.yaml, sin construir ni retirar
volúmenes. Restaurar la tripulación anterior solo cuando la demo no opere y no haya
conflictos de jornada; conservar las dos ventas y sus abordajes para trazabilidad.
Dar de baja la frecuencia/unidad sintética conforme a las protecciones de reservas,
sin borrar historial. Este ajuste es de datos demo, no una migración.

BUS-21 actualizado con el diagnóstico de localhost, datos demo, resultados y el
adjunto **BUS-21-validacion-local.zip** (10057). El formulario conserva sus 14 campos;
se añadieron las comprobaciones locales a implementación, pruebas y reversión,
se envió y se verificó el contenido persistido. Jira generó el PDF actualizado
10058. Se conservó el estado **En evaluación** que ya tenía el equipo y el resultado
operativo Pendiente. Captura del formulario:
[formulario-validacion-local.jpg](../evidencias/BUS-21/formulario-validacion-local.jpg).

## Ampliación acotada: administración y promociones

Por instrucción posterior del usuario se mantiene la misma rama y solicitud BUS-21.
BUS-22 alcanzó a crearse antes de su corrección y quedó identificada como «Sin
 ejecución independiente: alcance trasladado a BUS-21»; no se abrió otra rama ni
se hicieron commits. Su descripción remite al trabajo y evidencias de BUS-21.

El administrador dispone de Mi flota con Grupos de Buses, Mis Vehículos y Plantillas
de asientos. Se reutiliza el desplegable ya presente en cooperativa y se habilitan
sus destinos en el router; el acceso a vehículos conserva /admin/buses.

En la pantalla y endpoint existentes de promociones hay dos modalidades:

- **DESTACADA**: publicación directa con imagen en portada.
- **PATROCINADA**: prioridad de la ruta y cooperativa seleccionadas en búsqueda,
  identificada mediante «Patrocinada». No necesita imagen ni una transferencia.

El modelo existente se conserva sin migración. Las referencias administrativas
PUBLICACION-* mantienen la identificación histórica de portada; las nuevas
PATROCINIO-* identifican el beneficio de búsqueda. La API expone `tipo` sin exigir
que la interfaz interprete esas referencias. Las promociones pagadas anteriores
siguen patrocinadas y mantienen su aparición histórica en portada. El patrocinio
se aplica según vigencia de la campaña hoy en Ecuador, aprobación y coincidencia
exacta de ruta/cooperativa; los filtros de búsqueda siguen excluyendo lo que no
cumple sus condiciones. Dentro de cada bloque se respeta hora, precio o duración.
El retiro o vencimiento elimina la prioridad. Destacar no concede patrocinio.

Se oculta al administrador el aviso de solicitudes pagadas deshabilitadas: ese
ajuste solo controla las solicitudes de cooperativas y no bloquea publicaciones
directas del administrador. No se modificó su tarifa ni su flujo de revisión.

Validación de la rama: **92 backend aprobadas, 7 omitidas; 38 frontend aprobadas y
compilación OK**. Integración local con BUS-20: **99 backend aprobadas, 7 omitidas;
53 frontend aprobadas y compilación OK**. Las omisiones conservan los cuatro casos
de migración MySQL y tres de concurrencia; no se repitió MySQL para este cambio
sin esquema. Se recrearon solo backend/frontend de localhost con las imágenes
combinadas, conservando el volumen MySQL y las ventas anteriores.

Navegador: login de administración, apertura de los tres destinos de flota,
creación de patrocinio demo para DEMO Sierra Centro · Ambato-Quito con vigencia
02-12-2026. Permanece la destacada previa Quito-Loja de DEMO Austro. La demostración
solo añade una promoción del día, no cambia tarifas ni asignaciones de buses.
Para revertir este dato, retirar esa promoción con motivo desde su detalle;
conservar su registro. Para revertir código, restaurar las imágenes previas.
No se necesita migración ni limpieza de referencias existentes.

Evidencias de administración adjuntas a BUS-21 en **BUS-21-administracion.zip**
(10059). El formulario técnico mantiene los 14 campos y se ampliaron justificación,
impacto, riesgos, implementación, pruebas, reversión y aceptación sin borrar el
contenido previo; enviado y verificado, PDF generado 10060. Captura:
[formulario-administracion.jpg](../evidencias/BUS-21/formulario-administracion.jpg).
Se conservaron las fechas previstas que el equipo había ingresado (02-12-2026,
16:00–16:30 America/Guayaquil), el estado En evaluación y resultado Pendiente;
estas fechas no se presentan como una aprobación productiva.

## Corrección final: cooperativa y varias rutas por promoción

La última instrucción del usuario sustituye las dos modalidades anteriores. El
panel principal de Promociones muestra cooperativas; abrir una consulta sus rutas
y vigencias. Crear solicita cooperativa, varias rutas y período, sin tipo ni imagen.
La sección promocional de portada se retiró; /rutas-destacadas queda obsoleta y
responde una lista vacía para clientes anteriores. Las imágenes y los registros
históricos no se borraron. Toda aplicación aprobada y vigente mantiene prioridad
para su ruta/cooperativa en búsqueda, incluidas las anteriores publicaciones directas.

Sin migración: se mantiene la asociación PromocionRuta por ruta y cooperativa; una
creación multiruta genera referencias PROMOCION-<token>-<ruta_id> con prefijo común.
El GET incluye cooperativa_id para agrupar con identidad estable. La UI no interpreta
referencias ni modalidades antiguas. Se valida toda la selección antes de escribir,
se bloquea la cooperativa para serializar creaciones y se reutilizan aplicaciones
aprobadas con ruta y período exactos para evitar duplicados en reintentos.

Validaciones: rama 93 backend aprobadas/7 omitidas,39 frontend y compilación OK;
integración con BUS-20:100 backend aprobadas/7 omitidas,54 frontend y compilación OK.
Se conservaron las siete regresiones de BUS-20 del archivo de release al actualizar
sus pruebas de promociones. Las omisiones son las cuatro migraciones y tres casos
de concurrencia MySQL; no se ejecutaron como parte de esta verificación SQLite.

Se mantienen la misma rama feature/BUS-21-venta-en-ruta-tripulacion y solicitud
BUS-21. Sin nuevos commits, PR ni publicación productiva. Solo se actualizan los
servicios frontend/backend de localhost; el volumen MySQL y reservas se conservan.
Se guardaron imágenes anteriores como bus21-before-coop-promos-backend:local y
bus21-before-coop-promos-frontend:local para reversión. Si se usan, la API anterior
puede no entender el nuevo formulario: restaurar siempre ambas juntas. Conservar
las aplicaciones multiruta e historial; no se requiere revertir esquema.

Verificación en navegador del diseño final: el listado inicial muestra DEMO Austro
con una ruta y DEMO Sierra Centro con dos. Abrir Sierra muestra únicamente
Ambato-Quito y Quito-Ambato; volver permite elegir otra cooperativa. Se probó el
formulario con dos rutas seleccionadas y sin modalidad/imagen. En el lote demo
se reutilizó la aplicación 2 existente de Ambato-Quito y se creó la aplicación 3
para Quito-Ambato, ambas de hoy. La base mantiene tres aplicaciones (incluida
Austro) y las doce reservas previas. /rutas-destacadas devuelve [] en localhost.
Estado final: promocion-cooperativa-final.json; capturas promociones-cooperativas.jpg,
promociones-rutas-cooperativa.jpg y crear-promocion-multiruta.jpg en docs/evidencias/BUS-21/.


## Hoja de trabajo: cambio explícito del bus de ida y regreso

El usuario confirmó que cambiar el bus desde una fecha comprende la ida y su regreso. Se reutiliza la implementación de circuitos BUS-20 ya activa en localhost; sus dependencias y regresiones quedan también en esta misma rama de BUS-21 sin fusionar ramas ni perder cambios existentes. Se añade el botón visible «Cambiar bus» en cada salida de un circuito completo, con ruta y fechas explícitas en el diálogo. Se mantiene la validación del mismo grupo/cooperativa, parada ambos días, reservas, actualización atómica y detección de planificación obsoleta. Las posiciones futuras se intercambian para conservar la diagonal y la tripulación debe revisarse.

Validación de la rama final: 100 pruebas backend aprobadas y 7 omitidas (MySQL/concurrencia); 47 frontend aprobadas y build correcto. La imagen frontend combinada conserva las pruebas adicionales de BUS-20 (54 aprobadas). Se actualiza únicamente el frontend local; backend ya contiene el endpoint de reemplazo validado. Sin migraciones, commits ni publicación productiva.

Navegador con cuenta sintética de cooperativa: T201 sustituido por T203, ida Ambato–Quito del 02-12-2026 y vuelta Quito–Ambato del 03-12-2026. Aviso de éxito visible. Estado anterior y posterior en hoja-antes.json/hoja-despues.json; reservas conservadas. Captura cambiar-bus-dialogo.jpg. Reversión funcional: seleccionar T201 desde esa misma ida/regreso, comprobando de nuevo disponibilidad y reservas; nunca borrar el volumen ni ventas existentes. Reversión de interfaz: imagen previa de frontend, conservando datos.

Promociones finales: paquete BUS-21-promociones-cooperativa.zip adjuntado a BUS-21 (10061); reemplaza las modalidades de portada por cooperativa con múltiples rutas, sin duplicar la aplicación existente id2 y creando la id3. Se mantienen las evidencias históricas.


## Rutas propias de cooperativa

Se habilita Rutas en el menú y catálogo de la cooperativa. La API existente asigna la propietaria desde la sesión y permite reutilizarla en frecuencias de esa misma cooperativa. Se filtra /panel/opciones para no ofrecer rutas ajenas; el servidor también rechaza su edición, baja y uso con buses de otra cooperativa. Sin nuevo esquema.

Validación final: 101 backend aprobadas y 7 omitidas (migraciones y concurrencia MySQL), 48 frontend aprobadas y build correcto; imagen frontend integrada con BUS-20: 55 aprobadas y build. La prueba de API crea una ruta con rol cooperativa, comprueba cooperativa_id y su presencia en el selector, crea su frecuencia y rechaza acceso/uso desde otra cooperativa. El navegador local quedó deshabilitado en Work al intentar actualizar el formulario adjunto; no se pudo guardar ni verificar su última revisión. El conector Atlassian no dispone de edición de respuestas del formulario existente. No se declara completado el formulario con estas ampliaciones. Contenido de sus 14 campos preparado en BUS-21-formulario-pendiente.md; conservar las respuestas y aportaciones existentes al aplicarlo, y verificar envío posterior.

Verificación Jira final: descripción y Evidencias del cambio BUS guardadas y releídas; adjuntos 10061 (promociones) y 10062 (hoja/rutas + contenido pendiente de formulario) registrados. Se conserva En evaluación. Bloqueo del formulario explícito en descripción y evidencias; última revisión no enviada. Backend/frontend/MySQL localhost saludables.


## Corrección: solo rutas propietarias, sin respaldo histórico

«Solo consulta» aparecía para rutas con cooperativa_id nulo que se mostraban por estar ligadas a frecuencias de la cooperativa. El usuario confirmó que solo deben verse rutas propias. Se elimina ese respaldo de rutas_de_cooperativa: catálogo, opciones y creación de frecuencias validan pertenencia explícita. No se infiere ni cambia la propiedad de registros históricos, ni se borran rutas/frecuencias/reservas. Las rutas propias continúan editables según protecciones de operación existentes.

Validación final: 102 backend aprobadas / 7 omitidas (MySQL/concurrencia), sin cambios frontend en esta corrección. API localhost, login cooperativa demo: /rutas y /panel/opciones devuelven únicamente ids5/6 de cooperativa1; no ids1/2 sin propietaria. Evidencias backend-rutas-propias.xml y rutas-propias-local.json. Backend local actualizado sin cambios en datos. Misma rama/solicitud BUS-21. Formulario: navegador sigue deshabilitado en Work, comprobado de nuevo; corrección preparada en BUS-21-formulario-pendiente.md, sin declarar guardado.


## Paradas: horas/minutos y tarifa porcentual

Se cambia el formulario compartido de alta/edición de rutas: tiempo desde origen en Horas y Minutos separados; tarifa acumulada (%) en lugar de proporción decimal. Conversión interna conserva el contrato: horas*60+minutos y porcentaje/100. Edición divide minutos en horas/resto y muestra porcentaje, sin cambios de backend ni migraciones. Límites: minutos0–59 (si horas0, al menos1), horas0–47, porcentaje0.1–99.9. Se conserva la comprobación de orden, duración y tarifa del servidor.

Validación: 50 frontend aprobadas y build correcto. Regresiones comprueban carga de 90min/0.25 como1h30/25%, guardado sin alteraciones y cambio a2h15/33.3% como135min/0.333. Backend no se modifica en este ajuste; resultado previo102 aprobadas/7 omitidas. Navegador local sigue deshabilitado en Work; no se realizó comprobación visual ni envío de última revisión del formulario. Contenido pendiente y bloqueo registrados; misma rama y BUS-21.
