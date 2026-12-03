# BUS-24 · Lector QR y operación

Solicitud: https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-24

Rama local: `feature/BUS-24-lector-movil-y-operacion`, creada desde develop
`1d06abc` y actualizada por fast-forward a `0a1d703`, que incorpora BUS-23.
Destino de integración: develop. Los commits se agrupan en API/migración,
interfaz operativa, lector QR y evidencias. La creación del PR se realiza
mediante la comparación de esta rama con develop.

## Alcance implementado

- Chofer y ayudante: cámara frontal/trasera para leer el QR del boleto abierto
  en Google Wallet, PDF o boleto impreso. ZXing se carga al iniciar la cámara;
  no depende de BarcodeDetector. Sin NFC ni Smart Tap.
- La lectura valida el boleto en el servidor y muestra al pasajero. El abordaje
  exige una confirmación separada. Se liberan cámara y controles al cancelar,
  cambiar de pantalla o pasar al fondo, incluso con permisos pendientes.
- Administración: acceso al catálogo y alta/edición/desactivación de oficinistas
  mediante los permisos y la API existentes. Contraseña inicial de 12 caracteres
  como mínimo; el backend conserva el hash y nunca lo devuelve.
- Identidad: editor con vista previa, logo, paletas, contacto, aviso y tres textos
  nuevos (título y presentación de inicio, descripción de pie). Los cambios se
  aplican tras guardarlos. La URL anterior redirige al editor.
- Se retira el enlace y el editor de Tarifa de promociones. Las promociones de
  rutas y sus solicitudes existentes se conservan.
- Venta presencial: autocompletado de ciudades compartido con el cliente y
  tarjetas de salida con foto de ciudad cuando esté configurada. Los destinos
  exponen identificador/disponibilidad de imagen, sin incorporar el archivo.
  Tarifas, ocupación y emisión siguen validadas por el servidor.

## Verificación del 2 de diciembre de 2026 (America/Guayaquil)

- Frontend antes de incorporar BUS-23: 66 pruebas correctas.
- Construcción Docker final después de incorporar BUS-23: pruebas del frontend
  y compilación correctas (70 pruebas, incluidas 4 de Wallet).
- Backend SQLite: 104 pruebas correctas, 7 omitidas por requerir MySQL.
- Backend MySQL aislado: 112 pruebas correctas, incluidas las revisiones
  históricas, concurrencia y migración de identidad. Sin omisiones.
- Tras incorporar BUS-23: 22 regresiones de Google Wallet correctas en la imagen
  final. No se volvió a guardar un pase real para esta tarea.
- Las pruebas de fecha se ejecutaron con `TZ=America/Guayaquil`: las que usan
  `date.today()` generan un falso fallo al cambiar el día UTC si se omite TZ.
- La migración `b10000000024` preserva nombre/contacto existentes, añade valores
  por defecto y admite downgrade/upgrade en la base MySQL desechable.
- Navegador sobre los contenedores actualizados: entrada de administrador,
  vista previa con cambio de título/paleta y descarte, listado y formulario de
  oficinistas, búsqueda Quito–Loja para el 3 de diciembre y selección hasta mapa
  de asientos. Se comprobó la configuración del lector sin solicitar cámara.
- La prueba física con teléfono y QR de Wallet permanece pendiente. Las pruebas
  automatizadas del lector simulan medios, permisos y resultados; no sustituyen
  la comprobación con el dispositivo.

## Actualización de los contenedores existentes

Proyecto Compose: `mycds-proyecto-busesinterprovinciales`.

Se reconstruyeron `bus24-demo-backend:latest` y `bus24-demo-frontend:latest` y
se recrearon únicamente backend/frontend con `--no-deps --no-build`, conservando
la configuración activa de Wallet, su montaje de credenciales y la base actual.
La base no se recreó. Respaldo local previo fuera de Git:
`/tmp/BUS24-runtime/antes-actualizacion.sql` (directorio privado).
Override local de imágenes: `/tmp/BUS24-runtime/compose.bus24.local.yaml`.

Verificación posterior:

- Backend, frontend y MySQL: healthy.
- `GET http://localhost:8080/api/v1/health`: `{"status":"ok"}`.
- Antes y después: 23 reservas, 16 pagos, 12 boletos.
- Revisión de base: `b10000000023` → `b10000000024`.
- Demo: http://localhost:8080/admin/identidad.

Reversión de aplicación: reutilizar imágenes anteriores
`bus23-wallet-demo-backend:latest` y `bus23-wallet-demo-frontend:latest` con los
mismos archivos Compose, variables y volumen. Las columnas añadidas son
compatibles con la aplicación anterior; conservarlas al revertir la aplicación.
No eliminar volúmenes. La actualización es de la demo local, sin ventana ni
aprobación de producción implícitas.

## Formulario de control de cambios

Se adjuntó y envió el formulario **BUS - Propuesta de cambio técnico** en BUS-24.
Tras recargar Jira se verificaron su estado Submitted, alcance solo QR,
componentes, entorno, justificación, riesgos, planes de implementación/pruebas/
reversión y criterios de aceptación. Estimación técnica propuesta: 12 horas;
no constituye tiempo ejecutado ni aprobación.

Bloqueo observado: el selector **Responsable técnico** no ofrece opciones,
incluso buscando Mateo. Ese campo queda pendiente hasta que el catálogo del
formulario tenga opciones; Mateo Ronquillo figura como asignado de la solicitud
y responsable previsto en Dependencias. No se sustituyó el formulario por la
descripción de Jira ni se inventó una selección o aprobación.

## Capturas

- [Editor de identidad](identidad-contenedores.png)
- [Formulario de oficinista](oficinista-formulario.png)
- [Venta por ciudades](venta-ciudades-contenedores.png)
- [Lector QR](lector-contenedores.png)
- [Formulario técnico guardado](formulario-guardado.png)
