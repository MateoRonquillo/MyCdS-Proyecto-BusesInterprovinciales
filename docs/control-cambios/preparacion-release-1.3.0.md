# BUS-25 · Preparación de release 1.3.0

## Identificación

- Solicitud: [BUS-25](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-25).
- Rama: `release/v1.3.0`, creada desde la última revisión de `origin/develop`
  obtenida al iniciar esta preparación: `744ff9101c10a501ffa9171ef9b6c544e42a15b3`.
- Versión anterior de referencia: `v1.2.1`; funcionalidades de esta candidata
  integradas mediante BUS-20, BUS-21, BUS-23 y BUS-24.
- Estado: candidata en preparación. Fecha de publicación, tag, aprobación,
  ventana productiva y PR finales pendientes.

La preparación actualiza metadatos y documentación y amplía la cobertura de CI
para las pruebas MySQL de BUS-24. No añade funcionalidades ni migraciones nuevas.
Los cambios funcionales ya están en la base; su resumen figura en [CHANGELOG](../../CHANGELOG.md).

## Metadatos y compatibilidad

FastAPI/OpenAPI, `frontend/package.json`, las dos versiones raíz de
`frontend/package-lock.json` y `CITATION.cff` se alinean en `1.3.0`.
El resto del paquete y del lockfile se conserva, incluidas todas las dependencias.
La cita conserva autores, título, URL y licencia. `date-released` queda pendiente
hasta conocer la fecha real de publicación de la versión aprobada.

El esquema integrado llega a `b10000000024`. Una base en `b10000000023` recibe
los tres textos públicos de identidad con valores por defecto. Se conserva la
reconciliación de revisiones históricas de jornadas `04/05`. Las bases más antiguas
requieren revisar la secuencia completa de migraciones y validar un respaldo;
no se debe usar `stamp` ni eliminar volúmenes para evitar esa revisión.

## Validación de la candidata

Fecha de preparación: 3 de diciembre de 2026, America/Guayaquil.

Resultados locales sobre los cambios de esta candidata:

| Comprobación | Resultado | Evidencia |
|---|---|---|
| Metadatos, sintaxis API, dependencias sin cambios y enlaces README | Correctos | [metadatos.json](../evidencias/BUS-25/metadatos.json) |
| OpenAPI y configuración Compose de ejemplo | Versión 1.3.0 y configuración válida | [resultados.json](../evidencias/BUS-25/resultados.json) |
| Backend con SQLite temporal | 126 correctas; 8 omitidas por requerir MySQL | [backend-sqlite.xml](../evidencias/BUS-25/backend-sqlite.xml) |
| Backend completo con MySQL 8 aislado | 134 correctas; ninguna omitida ni fallida | [backend-mysql.xml](../evidencias/BUS-25/backend-mysql.xml) |
| Migración con datos heredados y comprobación de esquema | Datos preservados; sin operaciones de upgrade pendientes | [migracion-datos.log](../evidencias/BUS-25/migracion-datos.log) |
| Docker frontend, instalación, pruebas y compilación | 70 pruebas correctas; imagen construida | [frontend-construccion.log](../evidencias/BUS-25/frontend-construccion.log) |
| Docker backend | Imagen construida | [backend-construccion.log](../evidencias/BUS-25/backend-construccion.log) |
| Formulario técnico tras recargar Jira | Submitted; contenido verificado y selector bloqueado declarado | [formulario-verificado.txt](../evidencias/BUS-25/formulario-verificado.txt) |

Se usó Python 3.12, Node 22 y `TZ=America/Guayaquil` en contenedores. Las bases
`bus130_integration_test`, `bus130_legacy_migration_test` y
`bus130_data_migration_test` pertenecen al servidor desechable de verificación,
separado de la demo. No se reiniciaron ni actualizaron los contenedores activos.
Los informes anteriores de BUS-19/21/23/24 son antecedentes y no sustituyen esta
validación. El resultado de CI remoto sobre el SHA final sigue pendiente.

La instalación `npm ci` notificó 4 avisos de auditoría (3 moderados y 1 alto),
registrados en el log. Esta preparación conserva las dependencias; esos avisos
requieren evaluación antes de publicar y no se consideran resueltos por pasar
las pruebas. Las suites backend emitieron avisos de deprecación de TestClient y
longitud de clave en una prueba negativa HS384; están recogidos en sus informes.

CI ya se ejecuta en ramas `release/**`. Se añaden las pruebas de BUS-24 al job de
operación MySQL, reutilizando la base histórica que sus fixtures dejan vacía.
Así se verifica también la preservación de los textos al migrar y revertir en
una base desechable; los datos heredados del script usan otra base separada.

## Condiciones antes de publicar

1. Publicar los commits de preparación y obtener CI correcto sobre su SHA final.
2. Revisar y resolver las observaciones de los dos revisores definidos por el
   equipo. No se inventan sus identidades ni decisiones en este documento.
3. Completar la evaluación y autorización reales del cambio en Jira.
4. Verificar aceptación por rol, HTTPS, correo y configuración operativa del
   entorno de destino. Probar físicamente cámara móvil con QR abierto en Wallet;
   las pruebas automatizadas de medios simulados no acreditan esa comprobación.
5. Confirmar emisor/configuración y permisos de Google Wallet para el entorno
   de destino; la evidencia de guardado en modo demo de BUS-23 no es autorización
   de producción. Mantener JSON y secretos fuera del repositorio.
6. Acordar ventana y responsables de despliegue/reversión y probar el respaldo.

## PR de integración propuesto

Título:

```text
chore(release): BUS-25 preparar versión 1.3.0
```

Descripción para revisar y completar con los SHA y resultados finales:

```markdown
## Problema y resultado

Prepara la versión 1.3.0 desde develop 744ff91. Alinea la versión de la API,
frontend, lockfile y cita; registra los cambios integrados de flota, operación,
Google Wallet y lector QR, y cubre BUS-24 en las verificaciones MySQL de CI.
No modifica las dependencias ni añade migraciones en esta preparación.

## Trazabilidad

- Solicitud: https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-25
- Origen: release/v1.3.0. Destino inicial propuesto: main.
- Responsable técnico: Mateo Ronquillo.
- Decisión del comité: pendiente; registrar el enlace y la fecha reales.

## Validación

Consultar docs/control-cambios/preparacion-release-1.3.0.md y las evidencias
BUS-25. Adjuntar CI del SHA final y aceptación operativa antes de integrar.

## Riesgos y despliegue

Se conservan las migraciones hasta b10000000024. Requiere respaldo de la base,
configuración de correo/Wallet y HTTPS según el entorno de destino.
Prueba física de cámara con QR de Wallet pendiente. Reversión documentada.
Dos revisiones y autorización del cambio pendientes.
```

Tras la aprobación, integrar mediante PR a `main`. Crear el tag propuesto
`v1.3.0` únicamente sobre el commit final aprobado y registrar su fecha real.
Reintegrar también los ajustes de estabilización a `develop` mediante PR,
conservando el esquema y las funcionalidades nuevas de esa rama. La existencia
de este texto no acredita un PR, fusión, tag o release publicados.

## Respaldo y reversión

Antes de un despliegue autorizado, conservar copia de la base y configuración
privada e identificar las imágenes y el commit previos. Ensayar la restauración
en un entorno aislado y mantener el volumen original.

Para deshacer solo esta preparación, revertir sus commits de metadatos, CI y
documentación; no hay DDL nuevo propio de BUS-25. Para revertir el despliegue de
la candidata frente a una versión anterior, comparar también las migraciones y
los datos incorporados por BUS-20/21/24. Si la versión anterior no admite ese
esquema, restaurar el respaldo probado y sus imágenes correspondientes. No se
propone un `alembic downgrade` general de la cadena histórica, ni `down -v`.

## Formulario de control de cambios

El formulario **BUS - Propuesta de cambio técnico** está adjunto a BUS-25.
Se envió y, tras recargar Jira, se verificaron el estado **Submitted**, versión,
base, planes y registro del bloqueo de responsable. Las evidencias se guardan
en `docs/evidencias/BUS-25/`.

Bloqueo observado: el selector **Responsable técnico** muestra `No options`.
Ese campo queda pendiente de que el catálogo ofrezca valores; la asignación de
Jira y el responsable previsto en Dependencias identifican a Mateo Ronquillo.
El bloqueo figura dentro del propio formulario. Estimación técnica propuesta:
2 horas, sin imputar tiempo ejecutado ni inventar una selección o aprobación.
