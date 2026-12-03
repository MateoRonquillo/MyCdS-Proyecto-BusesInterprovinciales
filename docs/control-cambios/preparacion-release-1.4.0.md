# BUS-28 · Preparación de release 1.4.0

## Alcance y base

La candidata `release/v1.4.0` parte de `origin/develop` en
`46122065c5249c81700f457518859b13a4d700d5` (PR #53, BUS-27).
Por instrucción expresa del usuario, esta entrega utiliza una rama de release
desde develop con PR a main y posterior reintegración a develop. La excepción
no modifica las reglas generales de AGENTS.md y CONTRIBUTING.md.

Se preparan metadatos, CI y documentación para 1.4.0. Las funcionalidades ya
integradas incluyen rediseño visual, reemplazos con reservas conservando
asientos/pagos/QR y asignaciones futuras, sustitutos exclusivamente en parada,
configuración de correo y escenarios demo optativos e idempotentes.

API/OpenAPI, paquete frontend, las dos versiones raíz del lockfile y cita
se alinean en 1.4.0. Dependencias y migraciones se conservan; el esquema sigue
en b10000000024. La fecha de publicación queda pendiente en CITATION.cff.

## Validación

Preparación: 3 de diciembre de 2026, America/Guayaquil.

| Comprobación | Resultado | Evidencia |
|---|---|---|
| Backend MySQL aislado | 141 aprobadas, ninguna omitida | [JUnit](../evidencias/BUS-28/backend-mysql.xml) |
| Backend SQLite | 132 aprobadas, 9 omitidas por requerir MySQL | [JUnit](../evidencias/BUS-28/backend-sqlite.xml) |
| Frontend | 71 aprobadas, compilación e imagen correctas | [Log](../evidencias/BUS-28/frontend.log) |
| Imagen backend | Construcción correcta | [Log](../evidencias/BUS-28/backend-build.log) |
| Migración con datos heredados | Datos preservados y esquema consistente | [Log](../evidencias/BUS-28/migracion-datos.log) |
| Metadatos y Compose | OpenAPI 1.4.0, dependencias intactas, configuración válida | [Resultados](../evidencias/BUS-28/resultados.json) |
| Correspondencia de imagen backend | 79 archivos de aplicación, migraciones y configuración sin diferencias | [Resultados](../evidencias/BUS-28/resultados.json) |

Se retomaron los informes terminados de la preparación parcial en
`/tmp/BUS28-release`, contrastando el código backend con la imagen candidata
`bus140-candidate-backend:local`. La imagen frontend es
`bus140-candidate-frontend:local`. Se registra la integridad de los archivos
fuente en [integridad.json](../evidencias/BUS-28/integridad.json).
Las verificaciones usan entornos aislados; no se actualizaron los contenedores
ni datos de la demo durante esta preparación.

El job MySQL de CI añade `test_intercambio_buses.py` y `test_seed.py` a los
módulos existentes. Las pruebas seed utilizan SQLite temporal por diseño,
aunque se ejecuten en ese job. CI remoto sobre el SHA final sigue pendiente.

La instalación frontend informa 4 vulnerabilidades (3 moderadas y 1 alta).
Su evaluación queda pendiente antes de publicar; pasar pruebas no las resuelve.
Los avisos backend de TestClient y la clave HS384 de una prueba negativa quedan
registrados en los logs. No se actualizan dependencias en esta preparación.

## Implementación y condiciones de publicación

1. Publicar los commits de preparación y abrir PR de release/v1.4.0 a main.
2. Obtener dos revisiones reales y los checks aplicables en verde sobre el SHA final.
3. Completar evaluación y autorización del cambio en Jira. El envío del formulario no equivale a aprobación.
4. Verificar aceptación por rol, sustitución solo con buses en parada, asientos/VIP, pagos/QR, concurrencia y rotación futura.
5. Probar físicamente cámara móvil con un QR de Wallet y comprobar HTTPS, correo y configuración Wallet del entorno de destino.
6. Acordar ventana y responsables de despliegue/reversión, respaldar base y configuración y ensayar restauración en aislamiento.
7. Desplegar las imágenes aprobadas; verificar salud y flujos por rol. Crear tag v1.4.0 sobre el commit aprobado y registrar fecha real.
8. Reintegrar los ajustes a develop mediante PR, conservando cualquier evolución posterior.

No hay PR, tag, publicación o despliegue productivo acreditados por este documento.

## Reversión

Para deshacer solo la preparación, revertir sus commits de metadatos, CI y
documentación; BUS-28 no introduce DDL. Para retroceder el despliegue a 1.3.0,
restaurar las imágenes anteriores y verificar compatibilidad del esquema
b10000000024. Restaurar datos únicamente desde un respaldo probado cuando sea
necesario, considerando las ventas posteriores. Conservar el volumen original;
no usar down -v, stamp ni downgrade general de revisiones históricas.
Los pases Wallet guardados no se eliminan automáticamente al revertir.

## Solicitud y formulario

[BUS-28](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-28) conserva
su descripción original y las asignaciones/aprobadores existentes.
El formulario adjunto BUS - Propuesta de cambio técnico se completó y envió;
tras recargar Jira se verificó el estado Submitted, los planes, componentes,
entorno Pruebas, versión y responsable técnico Mateo Ronquillo.
Estimación propuesta: 2 horas; no representa tiempo imputado ni una ventana.
El enlace GitHub apunta al repositorio existente; la rama y el PR no están publicados.
Las evaluaciones y autorizaciones reales permanecen pendientes.

## Datos del PR

Título: `chore(release): BUS-28 preparar versión 1.4.0`

Origen: `release/v1.4.0`. Destino: `main`.

Descripción lista para copiar: [BUS-28-descripcion-PR.md](BUS-28-descripcion-PR.md).
