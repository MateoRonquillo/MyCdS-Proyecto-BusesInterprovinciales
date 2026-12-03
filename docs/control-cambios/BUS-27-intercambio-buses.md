# BUS-27 · Rediseño y ajustes de operación

Solicitud: https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-27

Rama: `feature/rediseno-visual-crm`, base local `744ff91`. El usuario pidió incluir en los commits todos los cambios de rediseño pendientes junto a los ajustes operativos. No se publicaron rama, PR ni tags durante esta preparación.

## Aclaración final: solo sustitutos en parada

El usuario precisó que exclusivamente los buses en parada en la fecha de ida pueden reemplazar a una unidad en funcionamiento. El selector excluye unidades de otras salidas y el backend rechaza esas peticiones con 409 antes de modificar jornadas o reservas. Se conservan los cambios de rotación futura y la transferencia de reservas compatibles.

Esta regla sustituye el alcance anterior que permitía intercambios directos entre dos salidas. Las pruebas y capturas anteriores se conservan como historial, no como aceptación de ese comportamiento. Regresión actual: 39 pruebas backend aprobadas y 2 omitidas por requerir MySQL; 71 pruebas frontend aprobadas y compilación correcta. Se verificó en la demo Ambato–Riobamba del 03-12-2026: el selector ofrece únicamente P105, P106, P107 y P108; P101, en otra salida, queda excluido. Backend/frontend recreados y saludables. Formulario adjunto actualizado y presentado con la regla final.

## Alcance

- Rediseño existente de portada, navegación, búsqueda, filtros, tarjetas, fechas cercanas, reserva, compras y acceso; marca SVG, tipografía Inter, tema claro y estilos compartidos. Incluye ajustes de identidad y navegación administrativa.
- Reemplazar unidades en funcionamiento exclusivamente por buses del mismo grupo/cooperativa en parada en la fecha de ida, incluyendo su rotación futura. Las reservas activas dejan de ser un bloqueo genérico.
- Validar capacidad y plazas VIP, continuidad del regreso anterior, posiciones únicas y cambios concurrentes. Los fallos reales revierten la operación completa. Se revisa de nuevo la tripulación de las jornadas modificadas.
- Transferir el bus asignado en reservas presentes/futuras, conservando asiento, importe, pagos, boleto QR y ocupación por tramo. El correo consulta el bus efectivo, como PDF y Wallet.
- Aplicar `GMAIL_SMTP_USER` y `GMAIL_SMTP_APP_PASSWORD` desde el `.env`, evitando overrides antiguos que ocultaban sus valores. El archivo privado y las credenciales de Wallet quedan fuera del repositorio.

## Datos de prueba

Carga optativa e idempotente dentro del backend:

```sh
python -m app.db.seed_operacion --demo --dias 14
```

Requiere la demo base. Se añadieron 2 cooperativas, 20 buses compatibles, 8 frecuencias (4 pares ida/regreso), 280 jornadas, 15 reservas y 9 boletos. Segunda ejecución: cero registros nuevos; ninguna contraseña ni reserva existente se restablece. No se encolan correos.

La cooperativa demo existente ve `PRUEBA27 Circuitos sierra` con Ambato–Quito y Ambato–Riobamba. Las cuentas sintéticas `cooperativa.prueba27.costa@example.test` y `cooperativa.prueba27.amazonia@example.test` ven Guayaquil–Manta y Puyo–Tena. Usan la contraseña de demostración documentada por la demo base (o `DEMO_PASSWORD` si se establece al crear las cuentas).

## Verificación realizada el 03-12-2026

- Backend MySQL aislado: **141 pruebas aprobadas**, cero omitidas, incluidas migraciones y dos intercambios concurrentes.
- Backend SQLite: **132 aprobadas, 9 omitidas** por requerir MySQL.
- Frontend: **71 pruebas aprobadas** y compilación de producción correcta, incluyendo todo el rediseño pendiente.
- Demo local, desde la interfaz de la cooperativa: salida Ambato–Quito del 04-12-2026, P108 ↔ P102 (otra salida activa), seguida de P102 ↔ P107 (en parada, con salida posterior). Ambas operaciones confirmadas en pantalla y conservan la pareja de regreso y la rotación futura.
- Tras la primera operación, 4 reservas cambiaron de bus. Una huella de las 15 reservas sintéticas, pagos, boletos y ocupaciones —excluyendo únicamente el bus asignado— permaneció idéntica después de ambas operaciones. No se guardan códigos QR ni datos personales en estas evidencias.
- Backend/frontend recreados con imágenes `bus27-rediseno-backend:latest` y `bus27-rediseno-frontend:latest`; ambos saludables. Variables Gmail efectivas coinciden con el Compose vigente, sin imprimir valores. Se conservan conexión y volumen de MySQL y el montaje de Wallet de solo lectura. Respaldo previo privado fuera de Git/Jira.

Evidencias: [directorio BUS-27](../evidencias/BUS-27/). Las capturas muestran los intercambios aplicados y el formulario presentado. Los informes XML incluyen los resultados de las suites.

## Control de cambios y reversión

El formulario adjunto **BUS - Propuesta de cambio técnico** está presentado (`Submitted`), y su contenido se comprobó tras abrir de nuevo la solicitud. Incluye justificación, componentes, riesgos, dependencias, implementación, pruebas, reversión y aceptación. El selector «Responsable técnico» no ofrece opciones; queda pendiente esa selección y el bloqueo está registrado en el propio formulario. Mateo figura como asignado en Jira. La estimación de 3 horas es propuesta, no tiempo imputado.

Se conservaron los valores de estado, evaluaciones y ventana existentes del equipo, sin inventar aprobaciones ni una publicación productiva. No hay migración nueva. Para revertir aplicación, utilizar las imágenes anteriores; para restaurar datos, coordinar el respaldo privado considerando las operaciones posteriores. No eliminar volúmenes ni reservas para resolver un intercambio.
