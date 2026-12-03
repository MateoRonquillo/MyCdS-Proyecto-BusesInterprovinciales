Prepara la versión 1.4.0 desde develop 4612206, que incorpora el rediseño BUS-27 y el reemplazo de buses con reservas por unidades exclusivamente en parada.

## Cambios

- Alinea API/OpenAPI, frontend, lockfile y CITATION.cff en 1.4.0.
- Añade las regresiones de intercambios y carga demo idempotente al job MySQL de CI.
- Actualiza changelog, README, procedimiento de entrega y evidencias.
- Conserva dependencias y esquema b10000000024; esta preparación no añade migraciones.

## Validación

- Backend MySQL aislado: 141 aprobadas.
- Backend SQLite: 132 aprobadas y 9 omitidas por requerir MySQL.
- Frontend: 71 aprobadas y compilación correcta.
- Imágenes construidas; migración con datos heredados correcta y esquema consistente.
- OpenAPI 1.4.0; 79 archivos de aplicación/migraciones coinciden con la imagen backend probada; Compose válido.
- Formulario técnico BUS-28 enviado y verificado tras recargar, con Mateo Ronquillo como responsable técnico.

## Pendientes de publicación

CI remoto del SHA final, dos revisiones, evaluación de los avisos npm (3 moderados y 1 alto), prueba física de cámara con QR de Wallet, aceptación operativa y autorización reales. Ventana productiva, tag y fecha de publicación pendientes.

Respaldar base y configuración antes del despliegue autorizado. Para deshacer esta preparación, revertir sus commits; para volver a 1.3.0, restaurar imágenes anteriores y comprobar compatibilidad de datos/esquema. No eliminar volúmenes. Los pases Wallet guardados no se eliminan automáticamente.

Solicitud: https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-28

Origen: release/v1.4.0. Destino: main. Tras integrar, reintegrar los ajustes a develop mediante PR. Esta entrega desde develop es una excepción expresamente solicitada por el usuario; no modifica el flujo general del repositorio.
