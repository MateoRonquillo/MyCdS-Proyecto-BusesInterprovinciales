# Registro de cambios

## 1.4.0 — en preparación, sin publicar

Control de cambios: [BUS-28](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-28).
Rama: `release/v1.4.0`. Base: `origin/develop` en
`46122065c5249c81700f457518859b13a4d700d5` (PR #53, BUS-27).

### Cambios integrados desde 1.3.0

- Rediseño visual de portada, navegación, búsqueda, filtros, fechas cercanas,
  tarjetas de viajes, reservas, compras y acceso, con marca y tema claro.
- Sustitución de buses con reservas activas conservando asientos, pagos,
  importes, boletos QR, ocupación y asignaciones futuras. Solo un bus en parada
  en la fecha de ida puede reemplazar una unidad en funcionamiento; el selector
  y la API excluyen unidades asignadas a otra salida.
- Validación atómica de capacidad, plazas VIP, continuidad y concurrencia;
  correos de boletos con el bus efectivo y variables Gmail mapeadas desde `.env`.
- Carga demo adicional optativa e idempotente de cooperativas, buses, circuitos,
  jornadas, reservas y boletos sintéticos, sin sobrescribir registros existentes.

### Preparación

- Alinea API, paquete frontend, versiones raíz del lockfile y cita en `1.4.0`,
  sin actualizar dependencias ni añadir migraciones. Se conserva el esquema
  `b10000000024`. Fecha de publicación pendiente.
- Incorpora las regresiones de intercambios y carga demo al job MySQL de CI.
- Documenta validación, reversión y PR propuestos a `main` y `develop`, siguiendo
  la solicitud expresa de preparar esta entrega mediante Gitflow.

Ver [preparación de 1.4.0](docs/control-cambios/preparacion-release-1.4.0.md).
La preparación no acredita aprobación, publicación, tag ni despliegue productivo.

## 1.3.0 — en preparación, sin publicar

Control de cambios: [BUS-25](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-25).
Rama: `release/v1.3.0`. Base: `origin/develop` en
`744ff9101c10a501ffa9171ef9b6c544e42a15b3` (integración de BUS-24).

### Funcionalidades integradas desde 1.2.1

- BUS-20: configuración de flota, grupos y plantillas de asientos; hoja de trabajo
  interactiva, circuitos y reemplazos de ida y vuelta.
- BUS-21: venta en ruta para chofer y ayudante durante la salida asignada,
  cálculo por tramo y gestión de rutas/promociones por cooperativa.
- BUS-23: agregar boletos confirmados a Google Wallet desde Mis compras mediante
  pases firmados en el servidor; configuración y credenciales separadas de Git.
- BUS-24: lectura del QR con cámara frontal/trasera, validación previa y
  confirmación explícita del abordaje, sin NFC ni Smart Tap.
- BUS-24: gestión de oficinistas para administración, identidad con vista previa,
  textos públicos personalizables y venta presencial por ciudades con tarjetas
  de salidas; se retira el apartado Tarifa de promociones.

### Preparación y compatibilidad

- Unifica API, paquete frontend, lockfile y cita académica en `1.3.0`, conservando
  las dependencias. La fecha de publicación de la cita queda pendiente.
- Actualiza las notas de entrega y los enlaces de documentación del README.
- Incluye las pruebas de BUS-24 en la validación MySQL de CI.
- Se conservan las migraciones integradas hasta `b10000000024`, incluida la
  reconciliación histórica de jornadas. Esta preparación no añade migraciones.
- Antes de actualizar, respaldar la base. La reversión desde una instalación
  anterior a las funciones de flota requiere revisar el esquema y usar el
  respaldo correspondiente; no se promete un downgrade general automático.

Ver [procedimiento y resultados de la candidata](docs/control-cambios/preparacion-release-1.3.0.md).
Prueba física de cámara con QR de Wallet, validación de HTTPS y aceptación
operativa pendientes. Esta entrada no acredita aprobación, tag ni publicación.


## 1.2.1 — en preparación, sin publicar

Control de cambios: [BUS-19](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-19).
Base: `main` en `db015d28079c6a166c0cc80a19a9daec671b4eb4` (1.2.0).

- Recupera los identificadores históricos de jornadas 04/05 mediante una rama de compatibilidad y fusión Alembic.
- Reconcilia columnas y restricciones existentes sin duplicarlas ni borrar asignaciones.
- Añade regresiones MySQL desde base vacía, revisiones históricas y esquema 1.2.0.
- Ejecuta CI en ramas hotfix y registra los informes de migración.
- Corrige los metadatos que quedaron en 1.1.0 tras la integración de 1.2.0 y los unifica en 1.2.1, sin cambiar dependencias.

Ver [procedimiento, evidencias y reversión](docs/control-cambios/hotfix-1.2.1.md).

## 1.1.0 — en preparación, sin publicar

Base: `8d44d3d44c0cde947489f36d35d9bfcc8ff6aa93`, en `release/1.1.0`.
Control de cambios: [BUS-17](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-17).

### Preparación

- Unificar en `1.1.0` los metadatos de la API, el paquete frontend y su lockfile,
  conservando las versiones de las dependencias.
- Documentar la base y el flujo de validación, revisión, autorización, publicación
  y reintegración a `develop` en el README.

Validación de la candidata, aprobación, PR, tag y despliegue pendientes.
Esta entrada no incorpora los cambios posteriores de `develop` destinados a `1.2.0`.

## 1.0.0-rc.1 — candidata local, sin publicar

### Funciones

- Catálogos persistentes, gestión por cooperativa y hoja diaria con días de parada.
- Reservas y disponibilidad por segmentos entre paradas, con control de concurrencia.
- Datos del pasajero, asientos NORMAL/VIP y detalle/filtros de bus.
- Registro de clientes, pagos con comprobante y revisión manual del descuento.
- Historial, notificaciones, descarga de boleto HTML/QR y abordaje de un solo uso.
- Nombre, logo, color y contactos de soporte configurables.
- Pantallas de administración y oficina conectadas a la API.

### Paneles y experiencia de uso

- Navegación y resúmenes por rol, formularios con relaciones por nombre y tablas filtrables.
- Selector persistente de tema claro, oscuro y del sistema, aplicado a interfaz pública y paneles.
- Provincia/ciudad en búsquedas, con conexiones y paradas realmente configuradas.
- Venta presencial atómica con clave de reintento y protección ante emisión duplicada.
- Revisión por pago, lista de pasajeros y verificación del QR antes de confirmar el acceso.
- Boleto descargable con diseño de impresión y hora de salida del tramo comprado.
- Pruebas de componentes y de concurrencia ampliadas.

### Entrega

- Frontend servido por Nginx en Docker y comprobaciones de salud de servicios.
- CI para ramas develop/main/release con pruebas MySQL y migración de datos heredados.
- Documentación de operación, matriz de requisitos, licencia MIT propuesta,
  metadatos de cita y plantillas de issues/PR.

### Compatibilidad

- Migración `b10000000001`: preservar respaldo antes de aplicar.
- Frecuencias antiguas sin resolución ANT quedan inactivas hasta completar su revisión.
- Confirmar reservas exige aprobar el pago; no basta cambiar el estado directamente.
- Base anterior incompatible con reservas por segmentos: reversión mediante respaldo.

Ver docs/release/validacion.md para pruebas realizadas y pendientes.
