# Instrucciones del repositorio

## Flujo de ramas obligatorio

Por instrucción explícita del usuario, utilizar exclusivamente Gitflow en todas
las tareas futuras de este repositorio:

- `main`: versiones publicadas y estables.
- `develop`: integración del desarrollo.
- `feature/*`: funcionalidades, documentación, pruebas y mantenimiento; partir
  de `develop` y proponer integración a `develop`.
- `release/*`: estabilización de una versión; partir de `develop` y proponer
  integración final a `main` y `develop`.
- `hotfix/*`: correcciones urgentes de producción; partir de `main` y proponer
  integración a `main` y `develop`.

No utilizar ningún otro prefijo de rama. Esta regla incluye los nombres sugeridos
en documentación, comandos y propuestas de PR. Seguir también CONTRIBUTING.md.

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
