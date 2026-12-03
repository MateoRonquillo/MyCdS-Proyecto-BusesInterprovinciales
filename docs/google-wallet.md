# Google Wallet

Solicitud: [BUS-23](https://mycdsbusesinterprovinciales.atlassian.net/browse/BUS-23).
Rama: `feature/BUS-23-google-wallet`, desde `develop`; destino `develop`.

## Uso

La configuración de Google se realiza una vez por la plataforma emisora. Cada
cliente utiliza su propia cuenta de Google para guardar el boleto, sin crear un
proyecto de Cloud ni proporcionar credenciales a la aplicación. La integración
actual utiliza un emisor y una clase compartidos; cada boleto tiene un objeto
independiente. El nombre de la cooperativa se muestra en el trayecto del pase.

Flujo del cliente: comprar → pago aprobado → Mis compras → Agregar a Google
Wallet → continuar en Google → elegir su cuenta y confirmar el guardado.

En **Mis compras**, un boleto confirmado ofrece **Agregar a Google Wallet**.
El primer clic prepara el pase; después se abre Google Wallet para que el cliente
lo guarde en su cuenta. Preparar el enlace no acredita que el usuario lo haya guardado.
Si caduca, **Volver a preparar enlace** genera otro para el mismo pase.

Incluye pasajero, cooperativa, subida/bajada del tramo comprado, fecha y hora local
de Ecuador, asiento, bus, importe y el mismo QR del PDF. No envía cédula, correo ni
comprobante de pago. Solo el comprador con rol cliente puede solicitar el enlace
de un boleto confirmado, con pago aprobado, sin abordaje y cuyo viaje no haya finalizado.
El PDF y QR descargables siguen disponibles por separado.

## Configuración del servidor

1. Entrar a [Google Pay & Wallet Console](https://pay.google.com/business/console/),
   completar el registro de Google Wallet API y el perfil de la organización.
   Copiar el **Issuer ID** de la cuenta de emisor. Este es el identificador de
   Wallet, diferente del Project ID y del número del proyecto de Cloud.
2. En [Google Cloud Console](https://console.cloud.google.com/), seleccionar un
   proyecto y habilitar **Google Wallet API** desde la biblioteca de APIs.
3. En **IAM y administración → Cuentas de servicio**, crear una cuenta dedicada.
   Copiar su correo. En su pestaña **Claves**, elegir **Agregar clave → Crear
   clave nueva → JSON** y guardar el archivo descargado en el servidor.
4. En Wallet Console, entrar a **Users → Invite a user**, ingresar el correo de
   la cuenta de servicio y asignar acceso **Developer**. Es la identidad que usa
   el backend para emitir los pases; no es el correo del cliente comprador.
5. Crear una **TransitClass** de transporte `BUS`, con nombre del emisor y logo
   correspondientes, sin activación manual. Solicitar su aprobación. El identificador
   completo tiene formato `ISSUER_ID.nombre_clase`. En modo demo, registrar las
   cuentas de prueba permitidas; la publicación requiere acceso aprobado por Google.
   La clase se crea mediante [transitclass.insert](https://developers.google.com/wallet/reference/rest/v1/transitclass/insert)
   y actúa como plantilla compartida de los boletos. El backend crea los objetos
   de cada boleto; no crea automáticamente esta plantilla inicial.
6. Instalar `backend/requirements.txt`, que habilita firma RSA en PyJWT, y configurar:

```dotenv
GOOGLE_WALLET_ISSUER_ID=ISSUER_ID
GOOGLE_WALLET_CLASS_ID=ISSUER_ID.nombre_clase
GOOGLE_WALLET_CREDENTIALS_FILE=/ruta/privada/cuenta-servicio.json
```

Ejemplo de valores, a sustituir por los de la cuenta real:

```dotenv
GOOGLE_WALLET_ISSUER_ID=1234567890123456789
GOOGLE_WALLET_CLASS_ID=1234567890123456789.boletos_bus
GOOGLE_WALLET_CREDENTIALS_FILE=/run/secrets/google-wallet.json
```

En Docker, el archivo debe estar montado y la variable debe apuntar a su ruta
**dentro del contenedor**. Ejemplo de override local:

```yaml
services:
  backend:
    environment:
      GOOGLE_WALLET_CREDENTIALS_FILE: /run/secrets/google-wallet.json
    volumes:
      - ./secrets/google-wallet.json:/run/secrets/google-wallet.json:ro
```

El directorio `secrets/` está excluido de Git. Las variables no pertenecen al
frontend ni deben usar prefijo `VITE_`. No copiar el archivo JSON al contexto de
construcción. Reiniciar solo backend/frontend después de configurar; conservar el
volumen de la base de datos. Sin configuración válida, la API responde 503 al
solicitar Wallet y mantiene operativas las compras y la descarga del PDF.

7. Añadir una cuenta de Google como usuario de prueba en Wallet Console y probar
   el guardado con un boleto de demostración confirmado. Las cuentas nuevas de
   emisor están en modo demo: emitir para todos los clientes requiere solicitar
   **publishing access** y obtener la aprobación de Google. No es necesario
   registrar manualmente a cada cliente cuando el emisor tiene ese acceso.

### Crear la clase desde el backend

Una vez configuradas las tres variables y disponible el JSON, ejecutar desde
`backend` con sus dependencias instaladas:

```sh
python -m app.services.google_wallet --nombre BusCompany --logo-url https://tu-dominio.example/logo.png
```

Sustituir la URL de ejemplo por un logo público HTTPS accesible por Google.
El comando crea una clase `BUS` con el identificador configurado y solicita su
revisión; muestra el identificador y el estado devuelto por Google. Si la clase
ya existe, la conserva sin sobrescribirla. Este paso es independiente de
solicitar acceso de publicación del emisor. En Docker, ejecutar el mismo comando
con `docker compose exec backend` delante, después de montar la credencial.

El JSON se descarga una sola vez al crear la clave de servicio. Una clave existente
no se puede volver a descargar. Si se perdió, crear otra desde **Cuentas de
servicio → BUS Google Wallet → Claves → Agregar clave → Crear clave nueva → JSON**.
Conservar la nueva clave fuera de Git y configurar su ruta; revisar las claves
anteriores antes de retirarlas para no interrumpir otros usos.

El archivo JSON contiene una clave privada: no adjuntarlo a Jira, chats ni al
repositorio. Para identificar la configuración basta con el Issuer ID, el Class ID
y la ruta del archivo en el servidor.

### Demo configurada para BUS-23

El 2 de diciembre de 2026 se verificó la credencial de la cuenta
`bus-google-wallet` y el acceso OAuth al emisor. Google aprobó la clase
`3388000000023257307.boletos_bus_demo`, con nombre `BusCompany` y el logo de
demostración del [codelab oficial](https://codelabs.developers.google.com/add-to-wallet-web).
Un pase de compra sintética fue creado y consultado correctamente mediante la API.
El flujo web se comprobó completo en Mis compras con un boleto demo vigente:
seleccionar el boleto, preparar el enlace, elegir la cuenta Google de prueba y
pulsar Agregar. Google confirmó el guardado del boleto 000016 y mostró trayecto,
pasajero, fecha, asiento, importe y QR correctos. La comprobación operativa de
abordaje con el pase guardado sigue pendiente.

En el worktree de BUS-23, la configuración privada está en `.env.wallet.local` y
`compose.wallet.local.yaml`; la clave se encuentra en `secrets/google-wallet.json`
con permisos restringidos. Estos archivos están excluidos de Git. El override
monta la clave como solo lectura y fija las tres variables en el backend. Para
una instancia configurada, se añade con `-f compose.yaml -f compose.wallet.local.yaml`.
BUS-23 está activo en `http://localhost:8080`: se actualizaron frontend y backend
conservando la configuración y los datos locales existentes. El archivo privado
`compose.wallet.active.local.yaml` conserva las variables del backend anterior,
añade Wallet y selecciona las imágenes verificadas de BUS-23. No contiene cambios
de la base de datos y está excluido de Git. No se ha solicitado acceso de publicación.
El guardado de prueba requiere una cuenta autorizada por el emisor en modo demo.

## Flujo técnico

`POST /api/v1/boletos/{reserva_id}/wallet/google`, con la sesión del cliente:

- Valida propiedad, confirmación, pago, uso y vigencia.
- Firma una aserción OAuth con RSA y obtiene un token del servidor de Google.
- Crea un `TransitObject`; si ya existe, lo actualiza con la misma identidad.
- Devuelve un enlace firmado `https://pay.google.com/gp/v/save/...` válido durante
  diez minutos. El JWT referencia únicamente el identificador del objeto.

El identificador deriva del código único del boleto; reintentar o perder una
respuesta no crea otra compra ni otro pase. Respuestas privadas con `no-store`.
Errores de Google y credenciales no se devuelven al navegador.

El QR mantiene la validación en línea y el abordaje de un solo uso. Esta primera
integración no sincroniza automáticamente el aspecto del pase tras una
cancelación, modificación o abordaje; aunque siga visible, el servidor rechaza un
boleto inválido o ya usado. El pase expira en Google al llegar su hora de llegada
estimada. Revertir el código no elimina los pases guardados en cuentas de Google.

## Verificación

Las pruebas usan claves RSA temporales y `httpx.MockTransport`: no requieren
credenciales ni crean pases reales. Cubren firma, propiedad, pago, tramos, horario,
QR/abordaje, duplicados, configuración y fallos del proveedor. El frontend prueba
visibilidad por estado/rol, preparación, errores y enlaces permitidos.

La comprobación real requiere el emisor, clase y credenciales anteriores:
comprar y confirmar un boleto de prueba, guardar el pase en una cuenta demo,
comprobar sus datos y escanear el QR con Control de abordaje. La configuración de
demo y el guardado real en una cuenta de prueba ya se comprobaron. El abordaje
desde el pase guardado sigue pendiente de la validación operativa correspondiente.

## Reversión

Restaurar frontend/backend anteriores y retirar la configuración de Wallet.
Conservar reservas, pagos, boletos y abordajes. No hay migraciones de esquema.

Referencias: [pases de transporte](https://developers.google.com/wallet/reference/rest/v1/transitobject),
[autenticación](https://developers.google.com/wallet/tickets/transit-passes/qr-code/use-cases/auth),
[credenciales de servicio](https://developers.google.com/wallet/tickets/transit-passes/qr-code/getting-started/auth/rest),
[acceso de publicación](https://developers.google.com/wallet/tickets/transit-passes/qr-code/test-and-go-live/request-publishing-access),
[enlace para guardar](https://developers.google.com/wallet/tickets/transit-passes/qr-code/web) y
[botón oficial](https://developers.google.com/wallet/tickets/transit-passes/qr-code/resources/brand-guidelines).
