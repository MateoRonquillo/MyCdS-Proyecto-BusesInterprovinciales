# BUS-19: hotfix de migraciones 1.2.1

Solicitud: [BUS-19](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-19).
Rama creada: `hotfix/BUS-19-migraciones-1.2.1`, desde `main` en
`db015d28079c6a166c0cc80a19a9daec671b4eb4` (PR #43, entrega 1.2.0).
La versión 1.2.1 está en preparación; PR, tag y publicación aún pendientes.
El trabajo se organiza en tres commits locales revisables, descritos más abajo.

## Diagnóstico y corrección

El backend local no alcanzaba su healthcheck y el frontend quedaba bloqueado por
`depends_on: service_healthy`. Los registros mostraron:

```text
Can't locate revision identified by 'b10000000005'
```

El historial de Git confirma que las revisiones originales `b10000000004`
(chofer) y `b10000000005` (ayudante) se renumeraron a `b10000000020` y
`b10000000022`. Las bases que ya tenían los identificadores anteriores quedaron
fuera del grafo, aunque sus columnas y restricciones existieran.

La corrección conserva todos los identificadores actuales y añade los nodos
históricos 04/05 como una rama de compatibilidad desde 03. Sus nodos son vacíos:
las operaciones de esquema se reconcilian en 20/22, conservando las asignaciones
ya existentes y creando solo las columnas o restricciones que falten. Una
definición incompatible de columna o restricción provoca un error explícito.
La nueva revisión `b10000000023` fusiona 17 y 05 en una sola cabeza. El destino
de actualización es siempre `head`, no los nodos intermedios de compatibilidad.

No se usa `stamp`, no se elimina el volumen y no se renumeran otras revisiones.
La reconciliación requiere inspección del esquema y MySQL conectado.
La reversión automática desde 23 se bloquea para evitar eliminar asignaciones
que pertenecen al historial antiguo: usar respaldo probado o corrección hacia adelante.

Además, los metadatos de `main` habían quedado en 1.1.0 tras fusionar 1.2.0.
Se actualizan FastAPI, paquete frontend y los dos metadatos raíz del lockfile a
1.2.1, conservando las dependencias.

## Evidencias del 1 de diciembre de 2026

Validaciones locales sobre el árbol de trabajo del hotfix; no equivalen a CI
remoto de un commit publicado.

| Comprobación | Resultado |
|---|---|
| Reproducción con una base en la revisión histórica 05, antes del cambio | Falló con la misma revisión ausente del backend local |
| Actualización desde base vacía, histórica 04, histórica 05 y esquema 17 de 1.2.0 | Cuatro casos aprobados; preservación de asignaciones, `alembic check` y repetición de `upgrade head` |
| Script existente `scripts/verificar_migracion.py` | Aprobado en MySQL 8, con reservas heredadas y ocupaciones conservadas |
| Backend en la imagen Docker Python 3.12 | 82 aprobadas y 6 omitidas: 4 migraciones y 2 casos concurrentes que se ejecutaron por separado en MySQL |
| Operación y concurrencia MySQL | 37 aprobadas |
| Frontend en Node 22 del Dockerfile | 31 aprobadas y compilación satisfactoria |
| Docker Compose, proyecto aislado `bus19-check` | Base, backend y frontend saludables |
| HTTP de API, interfaz y healthcheck a través de nginx | 200 en los tres casos |
| OpenAPI de la copia aislada | Versión 1.2.1 |

Informes JUnit: [backend Python 3.12](../evidencias/BUS-19/backend-python312.xml),
[migraciones MySQL](../evidencias/BUS-19/migraciones-mysql.xml) y
[operación MySQL](../evidencias/BUS-19/operacion-mysql.xml).
Los tests backend también se ejecutaron en Python 3.14 con el mismo resultado.
El instalador npm informó cuatro vulnerabilidades de dependencias existentes;
no se cambiaron dependencias ni se ejecutó `npm audit fix` en este hotfix.

La copia aislada se verificó con base/volumen propios y correo desactivado, en
`http://localhost:18080` y API `http://localhost:18019/docs`; sus contenedores
auxiliares se detuvieron después de las pruebas.

## Entorno local: volumen nuevo de pruebas

Los registros más recientes también muestran MySQL 1045 (`Access denied`).
Las cuentas de aplicación y administrativa de `.env` fueron rechazadas por la
base persistida, incluso después de la restauración de credenciales comunicada
por el usuario. No se pudo obtener un respaldo válido. El archivo temporal del
intento de respaldo no constituye evidencia de una copia recuperable.

Se recrearon los contenedores por indicación del usuario, conservando el volumen,
y se confirmó que persistía 1045. Cambiar las variables de MySQL en `.env` no
modifica las cuentas de un volumen ya inicializado.

El usuario confirmó después que los datos anteriores eran únicamente de prueba
y autorizó usar volúmenes nuevos. Se añadió `compose.test.yaml` para seleccionar
un volumen de prueba independiente mediante `TEST_DB_VOLUME_NAME`; en el `.env`
local se seleccionaron `COMPOSE_FILE=compose.yaml:compose.test.yaml` y
`TEST_DB_VOLUME_NAME=mycds-bus19-1-2-1-test-data`, conservando las credenciales.
El volumen anterior `mycds-proyecto-busesinterprovinciales_db_data` se conserva
intacto. La nueva base no contiene las cuentas ni los datos de demostración anteriores.

Resultado final: los tres servicios del proyecto original están saludables con
el volumen nuevo; `alembic current` devuelve `b10000000023 (head) (mergepoint)`
y `alembic check` no detecta operaciones pendientes. La interfaz en el puerto
8080, la API en 8000 y el healthcheck a través de nginx responden HTTP 200.
OpenAPI identifica la versión 1.2.1. Esto verifica el arranque limpio con las
credenciales actuales; no certifica una actualización del volumen antiguo.

Para levantar y verificar el entorno de prueba con esta selección:

```sh
docker compose up --build -d --wait
docker compose ps
docker compose logs --tail=80 backend
docker compose exec backend alembic current
docker compose exec backend alembic check
```

Para volver a otro volumen, cambiar la selección local de Compose/volumen y
verificar previamente sus credenciales. Crear cuentas o cargar datos demo de
forma explícita según README; este hotfix no provisionó usuarios automáticamente.

## Flujo de emergencia en Jira

Se creó el tipo de solicitud interno **Solicitar un cambio de emergencia** (18),
asociado al tipo de trabajo **Change** y al flujo **BUS - Gestión de cambios ITIL**.
Permanece oculto en el portal. El formulario de solicitud fija `Change type =
Emergency` mediante un valor predefinido oculto y exige riesgo, impacto y urgencia.
Se asoció el formulario técnico existente para documentar planes sin duplicar campos.

Se verificó el recorrido: Registrado → En evaluación → Pendiente de aprobación
→ Aprobado → En implementación → En validación → Implementado → Cerrado,
con salidas de rechazo, correcciones y reversión. La emergencia debe acelerar
la atención y la decisión humana manteniendo los controles del flujo compartido.
Se publicó la transición **Solicitar aprobación de emergencia** (13), exclusiva
para `Emergency`, de Registrado directamente a Pendiente de aprobación. Permite
evaluar rápidamente sin el paso de estado intermedio; exige datos completos,
formulario adjunto y todos los formularios enviados. La autorización sigue siendo
humana y la implementación exige resultado operativo **Favorable**.

El SLA **Time to first response** tiene un objetivo Emergency de **15 minutos**
con calendario **24/7**. Es una meta operativa configurable, no un plazo impuesto
por ITIL ni un compromiso de aprobación. Los objetivos anteriores excluyen
Emergency y conservan sus demás condiciones y calendarios.

Antes de solicitar aprobación, los validadores exigen: responsable del cambio,
tipo, riesgo, impacto, urgencia, responsable y resultado de evaluación operativa,
inicio y fin previstos, y aprobadores. La transición de aprobación conserva
la regla **Block transition until approval**.

Para BUS-19 se registraron, por indicación del usuario:

- Responsable del cambio: **Mateo Ronquillo**.
- Evaluador operativo: **David Israel Rodriguez Jiménez (Israel)**.
- Ventana prevista: **1 de diciembre de 2026, 17:00–18:00**, Ecuador (UTC-05).
- Aprobadores actuales: David Israel y Mateo; decisiones pendientes.
- Resultado operativo: **Pendiente**; estado **Registrado**.

Se reutilizan los formularios existentes: **BUS - Propuesta de cambio técnico**
ya enviado y **BUS - Evaluación de cambio operativo** adjunto en borrador para
Israel. No se crearon plantillas duplicadas ni se inventó su evaluación.
La automatización habilitada **BUS - Emergencias: adjuntar revisión posterior al
implementar** (`01a2339b-aa31-7eed-874c-849044facd7d`) adjunta el formulario
**Registro interno de ejecución y revisión del cambio** cuando un cambio
Emergency del proyecto BUS alcanza Implementado. Su ejecución se verificará
cuando exista una implementación real; no aprueba cambios automáticamente.
La transición **Cerrar cambio** conserva la exigencia de evidencias y fechas
reales y ahora exige que todos los formularios adjuntos estén enviados. Este
control de cierre se aplica al flujo compartido de cambios del proyecto.

Jira muestra temporalmente agotada la cuota de notificaciones por correo.
Coordinar la disponibilidad de los aprobadores y la respuesta urgente mediante
los canales operativos habituales, sin depender únicamente del correo.
Registrar fechas reales, validación operativa y revisión posterior al finalizar;
conservar las dos revisiones técnicas de CONTRIBUTING.md. La configuración
facilita el flujo urgente; completar las decisiones y evidencias reales sigue
siendo necesario para verificar la aplicación del proceso.

La revisión de configuración confirmó las transiciones 13 (vía Emergency),
4 (aprobación bloqueada hasta decisión), 7 (resultado Favorable) y 11 (evidencias,
fechas reales y formularios enviados). BUS-19 continúa en Registrado con evaluación
Pendiente. El [procedimiento general](flujo-solicitudes.md) documenta ahora este
recorrido y distingue el tipo ITIL de la naturaleza correctiva del cambio.

## Commits locales y PR propuesto

Agrupación del hotfix:

1. `fix(db): BUS-19 recuperar compatibilidad de migraciones históricas`
   (`8317fc8`): grafo Alembic, reconciliación y regresiones MySQL.
2. `chore(ci): BUS-19 validar migraciones históricas en hotfix`
   (`13cc547`): ejecución de CI, bases desechables e informes.
3. `chore(release): BUS-19 preparar 1.2.1 y documentar el cambio de emergencia`:
   metadatos, volumen opcional de pruebas, documentación y evidencias locales.

Título propuesto del PR que agrupa los tres commits:

```text
fix(db): BUS-19 recuperar migraciones históricas y preparar 1.2.1
```

Origen: `hotfix/BUS-19-migraciones-1.2.1`. Destino inicial: `main`.
Tras integrar el cambio autorizado, reintegrar el hotfix a `develop` mediante PR.

Descripción propuesta:

```markdown
## Problema y resultado

Corrige el fallo de arranque de bases que conservan las revisiones históricas
de jornadas b10000000004/05, renumeradas antes de la entrega 1.2.0.

- Conserva los identificadores anteriores mediante una rama de compatibilidad
  y una fusión Alembic en b10000000023.
- Reconcilia las asignaciones sin duplicar columnas/restricciones ni perder datos.
- Añade regresiones desde base vacía, revisiones antiguas y esquema de 1.2.0.
- Activa CI para hotfix y prepara metadatos 1.2.1 sin actualizar dependencias.
- Añade un volumen opcional de pruebas y documenta el procedimiento de emergencia.

## Trazabilidad

- Solicitud: https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-19.
- Responsable: Mateo Ronquillo. Evaluador operativo: David Israel Rodriguez Jiménez.
- Rama: hotfix/BUS-19-migraciones-1.2.1, desde main de 1.2.0.
- Destino: main; reintegración posterior del hotfix a develop mediante PR.
- Decisión real del comité/autoridad de emergencia: pendiente en Jira.

## Validación

Validación local: 82 pruebas backend aprobadas; 4 de migración y 37 de operación
MySQL aprobadas; 31 frontend aprobadas y build correcto; Compose aislado con
los tres servicios saludables. El proyecto local también arranca con un volumen
nuevo de pruebas autorizado por el usuario; el volumen anterior se conserva.
Informes: docs/evidencias/BUS-19/. Los resultados corresponden al árbol de trabajo;
la CI del commit final y la aceptación operativa siguen pendientes.

- [ ] Criterios de aceptación verificados por el evaluador operativo.
- [ ] Migración y respaldo de la base de destino revisados.
- [x] Documentación actualizada.
- [x] Reversión definida.
- [ ] Dos revisores asignados según CONTRIBUTING.md.

## Riesgos y despliegue

Para actualizar ese volumen antiguo siguen siendo necesarias credenciales válidas
y un respaldo probado. La reversión de la revisión 23 bloquea el downgrade
automático: utilizar restauración verificada o una corrección hacia adelante.
La base nueva de pruebas no incluye cuentas ni datos anteriores.

Control de emergencia: BUS-19. Requiere dos revisiones, autorización y ventana
registradas. Publicar v1.2.1 sobre el commit final aprobado y reintegrar a develop.
```
