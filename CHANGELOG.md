# Registro de cambios

## 1.2.0 — en preparación, sin publicar

Base: `02b6aea87df7ff08306b584fa7d367bfd04936ef`, coincidente con `develop` local
al iniciar `release/1.2.0`. Control de cambios:
[BUS-18](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-18).

### Cambios ya integrados respecto a la base de 1.1.0

- Boletos PDF con QR, descarga y entrega por correo electrónico (BUS-16).
- Venta en ruta y registro de abordaje, con pruebas de permisos actualizadas (BUS-16).
- Actualización de la licencia MIT y de la política de seguridad.

### Preparación de la release

- Metadatos de backend, frontend y lockfile unificados en `1.2.0`, sin actualizar dependencias.
- Documentación del alcance, controles pendientes, validaciones y datos propuestos del PR.

Ver [preparación de 1.2.0](docs/control-cambios/preparacion-release-1.2.0.md).
La validación integral, aprobación, publicación y despliegue siguen pendientes.

## 1.1.0 — referencia de preparación

Preparada en `release/1.1.0` desde `8d44d3d44c0cde947489f36d35d9bfcc8ff6aa93`,
con metadatos de versión y documentación asociados a
[BUS-17](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-17).
El commit local de preparación es `d3e0059`. Esta referencia no certifica su publicación
ni supone que los cambios posteriores de `develop` estén incluidos en `1.1.0`.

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
