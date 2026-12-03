# Gestión de Pasajes Ecuador

Aplicación web para cooperativas de transporte interprovincial, clientes,
oficinistas y personal de abordaje. Versión en preparación: `1.4.0`, sin publicar.

Vue 3, Pinia y Vite en el frontend; FastAPI, SQLAlchemy y Alembic en el backend;
MySQL 8 y Docker Compose para ejecución integrada. Las operaciones usan datos
persistentes por defecto.

## Preparación de 1.4.0

La rama `release/v1.4.0` parte de `origin/develop` en
`46122065c5249c81700f457518859b13a4d700d5`. La preparación se registra en
[BUS-28](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-28).

Incluye la gestión de flota y hoja de trabajo, venta en ruta de la tripulación,
boletos en Google Wallet, lector QR móvil, gestión de oficinistas y editor de
identidad con vista previa. Añade el rediseño de la experiencia pública y el
reemplazo con reservas por buses exclusivamente en parada, junto a escenarios
demo adicionales optativos. Consulte el [procedimiento de release 1.4.0](docs/control-cambios/preparacion-release-1.4.0.md)
para conocer validaciones, compatibilidad, pendientes y reversión.

Se conserva la compatibilidad de las revisiones históricas de jornadas
`b10000000004` / `b10000000005` incorporada por BUS-19. Consulte su
[procedimiento de migraciones](docs/control-cambios/hotfix-1.2.1.md) antes de
actualizar una base existente; no es necesario borrar el volumen ni usar `stamp`.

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

Para usar una base de pruebas nueva conservando el volumen anterior, configure
en su `.env` local `COMPOSE_FILE=compose.yaml:compose.test.yaml` y
`TEST_DB_VOLUME_NAME=pasajes_pruebas_db_data`, y ejecute de nuevo
`docker compose up --build -d --wait`. Use un nombre de volumen diferente para
otra base vacía. Las credenciales de `.env` se aplican al inicializar cada volumen;
no cambian las contraseñas de una base existente. No elimine el volumen anterior
para alternar entre entornos. Consulte el [procedimiento del hotfix](docs/control-cambios/hotfix-1.2.1.md).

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

La integración opcional de boletos con Google Wallet se configura según
[la guía de Google Wallet](docs/google-wallet.md).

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

El boleto se descarga en PDF con los datos del viaje y el QR de abordaje. Si el
correo está habilitado, la confirmación de compra adjunta ese mismo PDF. La cámara de abordaje necesita
HTTPS y permiso de cámara. El lector usa ZXing, permite elegir cámara frontal o
trasera y valida el QR antes de pedir la confirmación del abordaje. Admite el QR
abierto en Google Wallet, boletos impresos y lectores externos; no incluye NFC ni Smart Tap.
Las tarifas preferenciales conservan la política del prototipo (50%); se verifica
la cédula estructuralmente y el oficinista confirma el respaldo documental antes
de aprobar. No existe consulta automática al Registro Civil o a la ANT.

## Documentación y entrega

- [Preparación, validación y reversión de 1.4.0](docs/control-cambios/preparacion-release-1.4.0.md).
- [Preparación histórica de 1.3.0](docs/control-cambios/preparacion-release-1.3.0.md).
- [Registro de cambios](CHANGELOG.md).
- [Datos y credenciales de demostración](docs/datos-demo.md).
- [Manual de usuario](docs/manual-usuario.md).
- [Arquitectura y contratos](docs/arquitectura/release-v1.md).
- [Entrega del equipo](docs/entrega-equipo.md).
- [Integración de Google Wallet](docs/google-wallet.md).
- [Evidencias de operación y lector QR](docs/evidencias/BUS-24/validacion.md).
- [Verificación de infraestructura](docs/pruebas/validacion-staging.md).
- [Contribución y flujo de ramas](CONTRIBUTING.md).

La publicación de `1.4.0` requiere validar el dominio HTTPS, datos operativos,
resoluciones, tarifas y evidencia de aceptación del equipo. Esta preparación no
acredita despliegue productivo ni decisiones de aprobación en Jira/GitHub.

## Licencia y cita

Licencia MIT en [LICENSE](LICENSE); propuesta para revisión del equipo antes de
publicar. Los metadatos de cita están en [CITATION.cff](CITATION.cff). La fecha de
publicación y la versión definitiva deben incorporarse al crear el tag real.
