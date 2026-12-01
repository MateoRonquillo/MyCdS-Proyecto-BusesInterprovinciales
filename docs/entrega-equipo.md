# Entrega al equipo

La entrega base reúne los cambios del panel de cooperativas y la experiencia de
búsqueda de pasajes. El equipo puede usar los siguientes bloques para repartir
la revisión y las aportaciones pendientes según sus responsabilidades acordadas.

| Bloque | Alcance para revisar o ampliar | Verificación |
| --- | --- | --- |
| Operación y datos | Alta conjunta de cooperativa y administrador, migración de contacto y permisos sobre flota y frecuencias | Crear una cooperativa, iniciar sesión con la cuenta nueva y comprobar el alcance de sus operaciones |
| Experiencia pública | Portada, buscador por ciudad, accesos a rutas del catálogo y comparación de salidas | Buscar en escritorio y móvil, probar una ruta sin salidas y ordenar por precio y duración |
| Reservas y validación | Selección de asiento, estado de pago, boleto digital y evidencias de la prueba integral | Recorrer una reserva de prueba hasta confirmar el acceso al boleto |

Cada integrante puede partir de `develop` con su propia rama `feature/*`,
vincular los cambios con su tarea de Jira y abrir un PR a `develop` según
[CONTRIBUTING.md](../CONTRIBUTING.md). Si una aportación depende de otra, conviene
anotar esa dependencia en el PR para acordar el orden de integración. Los commits
deben reflejar las contribuciones reales de cada integrante.
