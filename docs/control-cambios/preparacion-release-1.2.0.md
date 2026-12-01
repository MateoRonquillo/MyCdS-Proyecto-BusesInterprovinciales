# Preparación de release 1.2.0

## Identificación y alcance

- Solicitud: [BUS-18](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-18).
- Rama existente: `release/1.2.0`.
- Base exacta: `02b6aea87df7ff08306b584fa7d367bfd04936ef`, igual a `develop` local
  al iniciar la preparación. No se certifica una actualización de referencias remotas.
- Base histórica de `1.1.0`: `8d44d3d44c0cde947489f36d35d9bfcc8ff6aa93`.
- Estado de `1.2.0`: en preparación, sin publicar.

El alcance adicional ya integrado en la base incluye boletos PDF/QR, descarga y
entrega por correo, venta en ruta y registro de abordaje (BUS-16), junto con los
ajustes de licencia MIT y política de seguridad. Este trabajo prepara los metadatos
y la documentación; no vuelve a implementar esas funcionalidades.

El commit de preparación de `1.1.0` (`d3e0059`) no está integrado en esta base.
Se conserva su referencia en el changelog y se adapta la preparación a `1.2.0`.
Antes de publicar, revisar si existen otras correcciones de estabilización de
`1.1.0` que deban incorporarse, preservando la versión objetivo `1.2.0`.

## Commit propuesto

```text
chore(release): BUS-18 preparar versión 1.2.0
```

Agrupa el cambio de metadatos y su documentación de entrega. Los datos siguientes
son una propuesta para el PR; no acreditan que exista un commit o PR publicado.

## PR propuesto hacia main

Título:

```text
chore(release): BUS-18 preparar versión 1.2.0
```

Descripción para copiar, actualizando las validaciones con la evidencia del SHA final:

```markdown
## Cambios

Prepara 1.2.0 desde 02b6aea87df7ff08306b584fa7d367bfd04936ef en release/1.2.0.

- Unifica los metadatos de la API, el paquete frontend y su lockfile en 1.2.0,
  conservando las dependencias.
- Actualiza README y CHANGELOG y documenta el procedimiento de release.
- Identifica los cambios ya integrados desde la base de 1.1.0: boletos PDF/QR,
  entrega por correo, venta en ruta y abordaje, licencia y política de seguridad.

## Validación

Consultar docs/control-cambios/preparacion-release-1.2.0.md para los resultados locales y sus límites.
Registrar CI, pruebas integrales, migraciones, concurrencia MySQL y aceptación
operativa sobre el SHA final antes de publicar.

## Control de cambios

Solicitud: https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-18
Origen: release/1.2.0. Destino: main.
Requiere dos revisiones técnicas y autorización del cambio antes de integrar.
Tras la integración aprobada, crear v1.2.0 sobre el commit aprobado de main y
reintegrar los ajustes de estabilización a develop mediante PR.
```

## Comprobaciones de preparación

Comprobaciones locales del 1 de diciembre de 2026 sobre los cambios de preparación:

| Comprobación | Resultado |
|---|---|
| Versión de FastAPI, paquete frontend y dos metadatos raíz del lockfile | Coherentes en `1.2.0` |
| Comparación de paquete y lockfile con `HEAD`, excluyendo solo los metadatos de versión | Dependencias y resto del contenido conservados |
| Sintaxis de `backend/app/main.py` mediante AST | Correcta |
| Rama, SHA base y conservación de entrada histórica `1.0.0-rc.1` | Correctos |
| Revisión de espacios y diferencias con `git diff --check` | Correcta |
| Suite backend con SQLite y `TZ=America/Guayaquil` | No pudo iniciar: el Python local no tiene instalado `pytest` |
| Suite frontend y compilación | No pudieron iniciar: Node local falla al cargar `libnode.so.137` por el símbolo `uv_tcp_keepalive_ex` |

Estos bloqueos corresponden al entorno local; no son resultados satisfactorios ni
fallos de pruebas funcionales de la aplicación. Ejecutar las suites y la compilación
en el entorno de CI configurado con Python 3.12 y Node 22. Migraciones, concurrencia
MySQL, revisión operativa y despliegue no se ejecutaron en esta preparación.
Los informes históricos de otras versiones no acreditan esta candidata.

## Publicación y reversión

1. Completar la evaluación operativa, autoridad de aprobación y ventana real en BUS-18.
2. Validar la candidata final y registrar el SHA, resultados de CI y evidencias.
3. Publicar la rama y solicitar el PR hacia `main`, con dos revisores y autorización.
4. Integrar únicamente el cambio autorizado y crear el tag `v1.2.0` sobre el commit
   aprobado de `main`. La versión y el tag siguen propuestos hasta ese momento.
5. Reintegrar las correcciones de `release/1.2.0` a `develop` mediante PR.
6. Si se despliega, registrar entorno, artefactos, fechas reales y aceptación antes
   de cerrar el cambio. Aplicar el [plan de despliegue y reversión](../release/despliegue.md),
   revisando sus referencias históricas de versión y migraciones contra esta candidata.

Para revertir esta preparación, revisar y deshacer únicamente sus cambios de
metadatos y documentación, preservando el trabajo ajeno. Una vez compartido un
commit, revertir ese commit mediante otro commit revisado; no reescribir el historial.
Este ajuste no ejecuta migraciones ni despliega servicios. La reversión de un
despliegue requiere respaldos y un procedimiento validado para el entorno real.
