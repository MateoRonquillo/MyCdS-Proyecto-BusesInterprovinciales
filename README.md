# Gestión de Pasajes Ecuador

Aplicación web para cooperativas de transporte interprovincial, clientes,
oficinistas y personal de abordaje. Versión en preparación: `1.1.0`, sin publicar.

Vue 3, Pinia y Vite en el frontend; FastAPI, SQLAlchemy y Alembic en el backend;
MySQL 8 y Docker Compose para ejecución integrada. Las operaciones usan datos
persistentes por defecto.

## Preparación de 1.1.0

La rama `release/1.1.0` parte de la base histórica de `develop`
`8d44d3d44c0cde947489f36d35d9bfcc8ff6aa93`. Su preparación se registra en
[BUS-17](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-17).
Los metadatos de backend y frontend identifican la versión objetivo; su actualización
no acredita publicación, aprobación ni despliegue.

Antes de publicar:

1. Validar backend, frontend, compilación, migraciones y concurrencia MySQL sobre
   el SHA final de la candidata; registrar evidencias en BUS-17.
2. Revisar las [notas de versión](CHANGELOG.md), el plan de implementación y la
   reversión en el control de cambios. Los reportes históricos no validan esta candidata.
3. Solicitar un PR de `release/1.1.0` a `main`, con los dos revisores requeridos y
   autorización del cambio antes de integrar.
4. Crear el tag `v1.1.0` sobre el commit aprobado en `main` y publicar sus notas.
5. Reintegrar los ajustes de `release/1.1.0` en `develop` mediante PR antes de
   preparar `release/1.2.0` desde el `develop` actualizado.

## Ejecución con Docker

```sh
cp .env.example .env
# Editar .env: contraseñas propias y JWT_SECRET_KEY aleatoria de al menos 32 caracteres.
docker compose up --build -d
```

MySQL se publica en `127.0.0.1:3307` para evitar colisiones con una instalación local.
Interfaz: `http://localhost:8080`. API: `http://localhost:8000/docs`.
El backend aplica las migraciones al iniciar. Para crear la primera cuenta:

```sh
docker compose exec backend python -m app.db.bootstrap --nombre "Administrador" --correo admin@example.com --cedula CEDULA_VALIDA --rol admin
```

La contraseña se solicita sin mostrarla. No se crean cuentas ni claves automáticamente. Para probar todos los roles con
compras precargadas, siga la [carga opcional de demostración](docs/datos-demo.md).
El administrador crea cooperativas, rutas, buses y frecuencias desde `/operacion`.
Las cuentas internas se provisionan con el mismo comando y `--rol oficinista`,
`cooperativa`, `chofer` o `ayudante`; los tres últimos requieren `--cooperativa-id`.
Los clientes pueden registrarse en `/registro`.

## Envío de boletos por Gmail

El pago aprobado genera un correo para la cuenta que realizó la reserva. En una
venta en ventanilla, el oficinista puede ingresar el correo del pasajero. Cada
correo incluye los datos del viaje y el QR de abordaje. Si el pasajero prefiere
no proporcionar correo, el boleto se puede descargar desde el panel de venta.

Activa la verificación en dos pasos y crea una
[contraseña de aplicación de Google](https://support.google.com/accounts/answer/185833).
Configura `GMAIL_SMTP_USER` con la dirección completa del remitente y
`GMAIL_SMTP_APP_PASSWORD` con la contraseña de aplicación en `.env`. Docker Compose
inyecta ambas variables al backend. Aplica `alembic upgrade head` antes de iniciar
el backend fuera de Docker. La conexión a `smtp.gmail.com:465` usa TLS.

El envío se registra en la misma transacción que la emisión y se procesa en
segundo plano. Con las variables vacías, los envíos quedan en cola. Los errores
transitorios se reintentan hasta cinco intentos y las ventas permanecen confirmadas.
El sistema descarta entregas de reservas que dejaron de estar confirmadas o cuyo
viaje ya pasó. Los boletos emitidos antes de esta migración conservan su descarga.

En **Hoja de trabajo**, asigna al chofer y al ayudante de la cooperativa a la salida.
Desde **Emitir boleto de mi ruta**, ambos pueden cobrar y emitir boletos para
su frecuencia y fecha asignadas. En el manifiesto, **Registrar ingreso** permite
confirmar a un pasajero tras verificar su identidad y boleto.

## Desarrollo y pruebas

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
# DATABASE_URL debe apuntar a MySQL local; cargar también JWT_SECRET_KEY desde .env.
cd backend
alembic upgrade head
uvicorn app.main:app --reload
```

En otra terminal:

```sh
cd frontend
npm ci
npm run dev
```

Pruebas aisladas y compilación:

```sh
cd backend
DATABASE_URL=sqlite:// python -m pytest -v
cd ../frontend
npm ci
npm test
npm run build
```

SQLite se usa solo para pruebas; las migraciones están dirigidas a MySQL.
Los casos de bloqueo concurrente se ejecutan con `TEST_DATABASE_URL` contra una
base desechable; sus tablas se eliminan al terminar. Nunca usar una base real.

## Funciones

- CRUD con baja lógica de cooperativas, buses, rutas y frecuencias.
- Gestión de buses y frecuencias limitada a la cooperativa de la cuenta.
- Referencia de resolución ANT, paradas ordenadas y hoja de trabajo manual por día.
- Asientos normales/VIP, detalle de bus y filtros de búsqueda.
- Reservas por tramo con disponibilidad y precio proporcionales al recorrido.
- Ventanilla en efectivo; depósito/transferencia con comprobante PNG/JPEG privado.
- Revisión de pagos, historial, notificaciones dentro de la aplicación y boleto descargable.
- QR de un solo uso para registrar el abordaje en la fecha del viaje.
- Nombre, logo, color, redes y soporte configurables.

El boleto se descarga como HTML con información y QR, para conservarlo,
imprimirlo o guardarlo como PDF desde el navegador. La cámara de abordaje necesita
HTTPS y compatibilidad con `BarcodeDetector`; también admite lectores QR externos.
Las tarifas preferenciales conservan la política del prototipo (50%); se verifica
la cédula estructuralmente y el oficinista confirma el respaldo documental antes
de aprobar. No existe consulta automática al Registro Civil o a la ANT.

## Documentación y entrega

- [Revisión de tema oscuro e integridad](docs/release/revision-paneles-2026-11-08.md).
- [Paneles, temas y selección por provincia](docs/release/paneles-y-temas.md).
- [Datos y credenciales de demostración](docs/datos-demo.md).
- [Manual de usuario](docs/manual-usuario.md).
- [Arquitectura y contratos](docs/arquitectura/release-v1.md).
- [Matriz de requisitos del enunciado](docs/release/matriz-requisitos.md).
- [Despliegue, respaldo y reversión](docs/release/despliegue.md).
- [Cambios agrupados en commits propuestos](docs/release/commits-propuestos.md).
- [Validación y limitaciones](docs/release/validacion.md).
- [Informe académico editable](docs/informe/informe-proyecto.md).
- [Guion de defensa](docs/informe/defensa.md).
- [Contribución y Gitflow](CONTRIBUTING.md).

La publicación de `1.2.0` requiere validar el dominio HTTPS, datos operativos,
resoluciones, tarifas y evidencia de aceptación del equipo. Esta preparación no
acredita despliegue productivo ni decisiones de aprobación en Jira/GitHub.

## Licencia y cita

Licencia MIT en [LICENSE](LICENSE); propuesta para revisión del equipo antes de
publicar. Los metadatos de cita están en [CITATION.cff](CITATION.cff). La fecha de
publicación y la versión definitiva deben incorporarse al crear el tag real.
