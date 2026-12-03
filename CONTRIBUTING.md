# Guía de contribución

## 1. Objetivo

Establecer las normas de colaboración y control de cambios para el desarrollo del Sistema de Gestión y Venta de Pasajes Interprovinciales del Ecuador, garantizando una organización adecuada del código, la documentación y las contribuciones del equipo.

## 2. Flujo de trabajo con Git

El historial del repositorio contempla dos fases evolutivas de gestión de ramas:

### Fase 1 (v0.1.0 – v1.3.0): Construcción inicial bajo GitFlow

Durante el desarrollo inicial hasta la publicación de la versión `1.3.0`, el equipo operó bajo **GitFlow**:

- `main`: versiones estables publicadas (`v0.1.0-alpha.1` hasta `v1.3.0`).
- `develop`: rama de integración continua del desarrollo inicial.
- `feature/*`: funcionalidades, documentación y mantenimiento nacidos desde `develop` con integración a `develop`.
- `release/*`: estabilización de versiones desde `develop` hacia `main` y `develop`.
- `hotfix/*`: correcciones urgentes de versiones estables desde `main` hacia `main` y `develop`.

### Fase 2 (post v1.3.0 / operación continua): Flujo directo sobre `main`

A partir de la publicación de `v1.3.0`, el proyecto adopta un flujo **GitHub Flow / Trunk-Based sobre `main`**:

- `main`: rama principal estable y punto único de partida e integración para cada solicitud de cambio aprobada.
- `feature/BUS-XX-*`: nuevas funcionalidades o mejoras evolutivas creadas directamente desde `main`.
- `chore/BUS-XX-*`: tareas de mantenimiento, documentación, pruebas, configuración o gobernanza creadas directamente desde `main`.
- `hotfix/*`: correcciones urgentes sobre producción nacidas desde `main` e integradas en `main` (con posterior sincronización a `develop`).
- `develop`: se conserva sincronizada mediante *back-merge* (`main` -> `develop`) después de integrar cambios relevantes en `main`.

Reglas operativas vigentes:

1. Toda rama de trabajo nueva (`feature/BUS-XX-*` o `chore/BUS-XX-*`) debe partir directamente de `main` actualizado.
2. La integración se realiza mediante Pull Request directo hacia `main`, con al menos **2 aprobaciones de revisión** y los checks aplicables de `.github/workflows/ci.yml` en verde.
3. Tras fusionar el PR en `main`, se ejecuta un *back-merge* (`main` -> `develop`) para mantener alineada la rama de integración histórica.
4. Cada integrante debe trabajar en una rama independiente y evitar realizar commits directos sobre `main` o `develop`.

## 3. Convención de commits

Los commits deben ser descriptivos y seguir el formato de Conventional Commits:

`tipo(alcance): descripción`

Tipos principales:

- `feat`: incorporación de funcionalidades.
- `fix`: corrección de errores.
- `docs`: cambios en la documentación.
- `style`: modificaciones de formato o estilos.
- `refactor`: reorganización del código sin cambiar su comportamiento.
- `test`: incorporación o modificación de pruebas.
- `chore`: tareas de mantenimiento o configuración.

Ejemplos:

- `feat(auth): implementar inicio de sesión`
- `fix(reservas): corregir validación de asientos`
- `docs: actualizar guía de contribución`

## 4. Gestión de solicitudes en Jira

Las actividades y solicitudes de cambio deben registrarse en Jira antes de iniciar su desarrollo.

Cada solicitud debe contener:

- Título y descripción de la actividad.
- Integrante responsable.
- Prioridad y criterios de aceptación.
- Estado de avance y evidencias correspondientes.

Los cambios deben vincularse con su solicitud de Jira para mantener la trazabilidad.

## 5. Pull Requests y revisiones

Para incorporar cambios al proyecto se debe:

1. Actualizar `main` (rama base en Fase 2).
2. Crear la rama de trabajo desde `main` (`feature/BUS-XX-*` o `chore/BUS-XX-*`).
3. Realizar commits funcionales y descriptivos.
4. Publicar la rama en GitHub.
5. Crear un Pull Request directo hacia `main`.
6. Verificar los checks de `.github/workflows/ci.yml` en verde y asignar los dos revisores establecidos en el plan de trabajo.
7. Corregir las observaciones realizadas durante la revisión.
8. Fusionar los cambios en `main` cuando cumplan los criterios de aprobación y realizar *back-merge* (`main` -> `develop`) para mantener sincronizada `develop`.

No se deben fusionar cambios con conflictos pendientes ni sin las revisiones requeridas.

## 6. Normas de colaboración

- Mantener una comunicación respetuosa y profesional.
- Respetar las responsabilidades asignadas a cada integrante.
- No incluir contraseñas, credenciales ni información personal real.
- Documentar los cambios relevantes.
- Verificar el funcionamiento antes de solicitar una revisión.
- Evitar modificar archivos de otros integrantes sin coordinación.
- Cumplir las normas establecidas en `CODE_OF_CONDUCT.md`.

## 7. Resolución de conflictos

Cuando se produzcan conflictos de integración, los integrantes involucrados deben revisar las diferencias, coordinar una solución y verificar que los cambios funcionen correctamente.

Los conflictos relevantes y su resolución deben quedar documentados como parte del control de cambios.