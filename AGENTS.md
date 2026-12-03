# Instrucciones del repositorio

## Flujo de ramas obligatorio

El proyecto documenta dos fases en su flujo de control de versiones:

- **Fase 1 (v0.1.0 – v1.3.0, histórica):** construcción inicial bajo GitFlow
  (`develop` -> `release/*` -> `main`).
- **Fase 2 (post v1.3.0 / operación continua, vigente):** modelo **GitHub Flow /
  Trunk-Based sobre `main`** para todas las tareas actuales y futuras:
  - `main`: rama principal estable; todas las ramas nuevas nacen directamente
    desde `main` y se integran mediante Pull Request directo hacia `main`.
  - `feature/BUS-XX-*`: nuevas funcionalidades o mejoras evolutivas, partiendo
    de `main` con PR directo hacia `main`.
  - `chore/BUS-XX-*`: documentación, pruebas, gobernanza y mantenimiento,
    partiendo de `main` con PR directo hacia `main`.
  - `hotfix/*`: correcciones urgentes nacidas desde `main` e integradas en
    `main`.
  - Toda integración en `main` requiere **2 aprobaciones de revisión** y los
    checks aplicables de `.github/workflows/ci.yml` en verde.
  - `develop`: tras integrar en `main`, realizar *back-merge* (`main` ->
    `develop`) para mantener sincronizada la rama de integración.

No utilizar prefijos fuera de los definidos (`feature/BUS-XX-*`,
`chore/BUS-XX-*`, `hotfix/*`). Esta regla incluye los nombres sugeridos en
documentación, comandos y propuestas de PR. Seguir también `CONTRIBUTING.md`.

Mantener agrupaciones de commits revisables según el alcance final del cambio.
No presentar ramas, commits, PR, aprobaciones o tags propuestos como si ya
existieran. Conservar los cambios locales del usuario al trabajar.


## Formulario de control de cambios

Por instrucción explícita del usuario, completar siempre el formulario adjunto
«Proponer un cambio técnico» de la solicitud correspondiente, además de mantener
sus campos y evidencias. Revisar el contenido existente y conservar las aportaciones
del equipo. No sustituir el formulario por la descripción de Jira ni afirmar que
se completó si no se pudo guardar y verificar. Registrar cualquier bloqueo de
acceso y dejar preparado el contenido pendiente. No inventar evaluaciones,
aprobaciones ni ventanas productivas.
