# BUS-21 — corrección de compilación tras merge

02-12-2026, America/Guayaquil. Rama `feature/BUS-21-venta-en-ruta-tripulacion`,
base `5a20f1d`; destino previsto `develop`.

Se elimina un cierre `</template>` sobrante en OperacionView.vue introducido
por el merge. La reproducción inicial confirmó `Element is missing end tag`,
con 3 tests fallidos y 2 suites sin compilar. El Dockerfile frontend ejecuta
la misma suite, de ahí el fallo adicional de infraestructura.

Validación local después del cambio:

- 57 tests frontend aprobados en 7 archivos; build Vite correcto.
- `docker compose --env-file .env.example config --quiet`: correcto.
- `docker compose --env-file .env.example build`: ambas imágenes construidas;
  incluye tests y compilación frontend dentro del Dockerfile.
- `git diff --check`: correcto.

[Evidencia JUnit](../evidencias/BUS-21/chore-frontend.xml).
Los checks backend y MySQL del commit base ya figuran exitosos en la
[ejecución de GitHub](https://github.com/MateoRonquillo/MyCdS-Proyecto-BusesInterprovinciales/actions/runs/46990078045).
No se atribuye a este commit una nueva ejecución remota ni una repetición local
de backend/MySQL. No se recrearon servicios ni se modificó la base activa.

Formulario técnico: actualización pendiente. El acceso desde este chat sigue
bloqueado según la última comprobación: `Local browser use is disabled in Work settings`;
el conector no permite editar respuestas del formulario existente. No se afirma
que esta revisión se guardó o envió. Texto preparado para incorporar, conservando
las respuestas del equipo:

- Justificación/Implementación: corregir el cierre sobrante de la plantilla Vue
  que impide ejecutar la suite y construir la imagen frontend tras el merge.
- Pruebas: 57 tests aprobados, compilación y construcción Compose correctas;
  adjuntar la evidencia JUnit de esta revisión.
- Reversión: revertir el commit chore si es necesario; ello reintroduce el error
  de compilación, por lo que la versión anterior no queda validada.

Sin nuevas dependencias ni migraciones. Conservar responsables, evaluaciones y
aprobaciones existentes, sin atribuir nuevas decisiones ni ventanas productivas.
