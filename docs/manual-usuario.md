# Manual de usuario de la candidata 1.0.0

## Cliente

1. Crear una cuenta desde Ingresar → Regístrate. Usar cédula válida y contraseña
   de al menos 12 caracteres.
2. Escribir el nombre de la ciudad de origen y elegirla de las sugerencias.
   Repetir para el destino y elegir la fecha. En los resultados se puede filtrar
   por cooperativa, horario, precio, asiento, chasis, carrocería y tipo de viaje.
   En móvil, los filtros se abren con «Filtrar salidas». «Ver bus» muestra disco,
   placa y foto.
3. Seleccionar el viaje, elegir un asiento libre por pasajero y completar los
   datos de la persona asignada a cada asiento.
   Los asientos VIP llevan una estrella. El resumen de selección muestra el
   asiento asignado a cada pasajero.
4. Revisar el precio unitario y descuento por boleto, subtotal, IVA y total.
   El servidor calcula la tarifa del tramo. «Reservar y continuar al pago»
   guarda todos los asientos de la compra juntos e inicia el plazo de cinco minutos.
5. Adjuntar la referencia y un comprobante PNG/JPEG de hasta 2 MB en ese plazo.
   Un solo comprobante puede cubrir el total de los boletos de la compra.
   Si se recibe a tiempo, los asientos se conservan durante la revisión manual.
6. Consultar el estado y las notificaciones en Mis compras. Si se rechaza el pago,
   corregir el comprobante si el plazo de la reserva sigue abierto. Una reserva
   expirada libera el asiento.
7. Descargar los boletos en PDF o sus QR por separado al confirmarse el pago. La cuenta
   compradora recibe todos los PDF en un correo. Cada pasajero recibe su propio boleto
   en la dirección indicada durante la compra.
8. Presentar cédula y QR al abordar. «Comprar otro boleto» permite iniciar otra compra.

Se permite cancelar o cambiar el asiento de reservas pendientes mediante la API.
La pantalla de compras ofrece cancelación. El personal revisa el comprobante por
compra, con el importe total y los datos de cada boleto.
Tarjeta de débito y PayPal requieren configurar una pasarela y una cuenta de comercio.

## Oficinista

En Venta en ventanilla buscar un viaje real, seleccionar asiento y registrar nombre,
cédula y categoría. Cobrar el importe mostrado, verificar los documentos si solicita
una tarifa preferencial y pulsar «Confirmar cobro y emitir boleto». El cobro y boleto se registran en una sola transacción; si se pierde la respuesta, «Reintentar la misma venta» recupera la operación sin duplicarla.

En la bandeja se consultan reservas y pagos de clientes. «Ver comprobante» abre
el archivo privado; comprobar monto, referencia y movimiento en la cuenta bancaria
por el procedimiento de la cooperativa. Aprobar emite todos los boletos de la compra. Rechazar exige
un motivo. No registrar dinero recibido basándose únicamente en la imagen.

Si falla un paso de una venta presencial, se muestra el ID de reserva para retomar
el pago desde la bandeja. No repetir la venta sin consultar su estado.

## Administrador y cooperativa

En «Cooperativas → Nueva cooperativa», completa los pasos de empresa, contacto
y revisión. La ficha admite nombre comercial, razón social, RUC,
representante legal, referencia del permiso de operación, teléfono, correo y
dirección administrativos, sitio web, logo y color. El sistema crea la cooperativa
y su cuenta institucional sin cédula personal en la misma operación. Genera un
correo de acceso basado en el nombre y una contraseña segura. Copia la contraseña
en la pantalla de confirmación, donde se muestra por única vez.
«Ver ficha» reúne los datos, cuentas administradoras y cifras de flota y salidas.
«Dar de baja» retira la oferta de la venta y conserva el historial de compras.

El administrador del sistema también configura las rutas. El formulario ofrece ciudades
agrupadas por provincia y selectores con nombres para cooperativa, ruta y bus.
En «Ciudades» puede complementar el catálogo geográfico con localidades adicionales.
«Añadir parada» incorpora campos de ciudad, horas y minutos desde origen y porcentaje
acumulado de tarifa (mayor que 0 y menor que 100). Los tiempos y porcentajes deben crecer.
Ejemplo: Latacunga, 1 hora y 30 minutos, 25 %. Para una tarifa completa de USD 20,
el primer tramo costará USD 5 y el restante USD 15.

En «Mi cooperativa», su administrador puede actualizar los datos de la empresa,
su contacto y su identidad. En «Mi flota» y «Frecuencias» gestiona sus unidades y
horarios. El administrador general mantiene el catálogo de «Modelos de bus».
Al elegir un modelo en la ficha de un bus se completan la capacidad, el chasis,
la carrocería y los asientos VIP. «Grupos de buses» organiza las unidades dentro
de cada cooperativa.
Registrar la plantilla como capacidad y números VIP separados por comas. Completar
chasis, carrocería y fotografía mediante URL HTTP/HTTPS. La frecuencia requiere
ruta, bus propio, hora, tarifa y referencia de resolución ANT previamente revisada.

En «Promociones», el administrador general configura la tarifa diaria y las
instrucciones de transferencia. La cooperativa selecciona una ruta propia con
salidas activas, indica una vigencia de 1 a 30 días y adjunta el comprobante.
El administrador verifica el abono antes de aprobar. La portada muestra las
promociones aprobadas durante su vigencia con la etiqueta «Patrocinada».
En «Configuración» se puede publicar un aviso operativo para cambios de terminal,
cierres viales o desvíos.

Para programar una flota, crea un grupo y registra sus buses. Puedes aplicar un modelo
del sistema o una plantilla de tu cooperativa. En el mapa del bus, pulsa los asientos
para alternar entre normal y VIP. «Guardar diseño como plantilla» permite reutilizar
la capacidad, el chasis, la carrocería y la distribución VIP en otras unidades.

En «Frecuencias», elige el grupo, un bus de referencia y la fecha de inicio. En la
«Hoja de trabajo», abre una celda para elegir el bus de esa salida. La cuadrícula
muestra siete días consecutivos. Una unidad puede cubrir varias salidas siempre
que los recorridos no se crucen. Una frecuencia agrupada aparece a la venta
cuando se le asigna un bus para el día consultado. «Jornadas y paradas» permite
indicar un día de parada. Las frecuencias anteriores que no tienen grupo mantienen
su bus habitual. No permite una
planificación que deje reservas activas sin su frecuencia. El equipo debe organizar
las jornadas antes de habilitar la venta de la fecha.

«Desactivar» conserva las relaciones históricas. Los itinerarios con frecuencias
y las capacidades/asignaciones con reservas tienen protección para evitar cambiar
viajes vendidos: crear un registro nuevo para una nueva operación.

«Configuración» permite cambiar nombre, logo, color, soporte y redes sociales.
Recargar la aplicación para ver la nueva identidad.

## Chofer o ayudante

Usar Control de abordaje. Un lector QR externo puede escribir el JSON completo o
el código en el campo y enviar Enter. La cámara se ofrece cuando el navegador
admite detección QR y el sitio dispone de HTTPS (o localhost en desarrollo).

«Verificar boleto» muestra al pasajero, asiento y recorrido. Revisar la identidad
y pulsar «Confirmar abordaje» para registrar el acceso. La lista de pasajeros se
filtra por fecha, salida y estado de acceso.

El servidor exige boleto confirmado, pago aprobado, cooperativa de la cuenta,
fecha del viaje y ausencia de abordaje previo. Registra usuario y fecha de acceso.
El segundo intento se rechaza. Se requiere conexión con el servidor.

En **Venta en ruta**, tanto chofer como ayudante pueden emitir boletos para sus
salidas asignadas de hoy, según America/Guayaquil. La tripulación de la hoja del
día prevalece sobre la asignación fija del vehículo; una jornada sin tripulación
no habilita la venta. En salidas antiguas sin jornada se usa la asignación fija.

Seleccionar salida, subida, bajada, cantidad y tarifa por tramo o completa;
ingresar nombre y cédula de cada pasajero. El servidor calcula el precio y asigna
asientos libres para ese tramo. **Confirmar cobro y abordaje** registra el efectivo,
los boletos y el ingreso en una sola operación. Descargar los PDF para entregarlos.
Ante un corte de conexión, usar **Reintentar venta**: conserva la operación y evita
emitirla dos veces. Una salida finalizada no admite nuevas ventas; un reintento
puede recuperar una venta ya confirmada.

## Tema y navegación

La cabecera incluye el selector Claro / Oscuro / Sistema. La selección se conserva
en el dispositivo y se aplica tanto al sitio público como a los paneles internos.
En móvil, el botón de menú abre la navegación por rol. Las tablas permiten buscar,
filtrar y desplazarse horizontalmente cuando sea necesario. Ver detalles de las
mejoras en `docs/release/paneles-y-temas.md`.

## Promociones desde administración

En **Mi flota**, abrir **Grupos de Buses**, **Mis Vehículos** o **Plantillas de asientos**.
En **Promociones** se muestran primero las cooperativas con promociones. Abrir una
cooperativa con su nombre o **Ver rutas** para consultar sus rutas, vigencias y estado.
**Todas las cooperativas** regresa al listado inicial.

En **Crear promoción**, seleccionar una cooperativa, marcar una o varias de sus
rutas y una vigencia de 1 a 30 días. El cambio se guarda completo o se rechaza si
alguna ruta no pertenece a la operación activa de esa cooperativa. Repetir la misma
selección y vigencia no duplica las rutas ya aprobadas. Las promociones vigentes
priorizan esas rutas de esa cooperativa en búsqueda, respetando los filtros y el
orden secundario. No existe modalidad ni publicación promocional en portada.
Retirar una aplicación desde **Ver detalle**, indicando el motivo.


### Cambiar un bus en la hoja de trabajo

En Hoja de trabajo, busca la ruta y la columna de la fecha. Pulsa **Cambiar bus** bajo la unidad asignada. El diálogo muestra el bus actual, la fecha de ida y la fecha del regreso del día siguiente. Selecciona un bus del mismo grupo en parada ambos días y confirma el reemplazo. Desde una vuelta se selecciona su ida del día anterior.

El reemplazo actualiza ambos trayectos juntos y conserva la diagonal intercambiando las posiciones futuras de los dos vehículos. No modifica los datos de la ruta. Si hay reservas activas en las salidas afectadas o la disponibilidad cambió, se rechaza toda la operación. Revisa la tripulación tras la sustitución. Si la frecuencia todavía no tiene regreso, configúralo primero en Frecuencias.


### Rutas de la cooperativa

Abre **Rutas** en el menú de la cooperativa y pulsa **Nuevo registro**. Selecciona origen, destino, duración y paradas opcionales. Al guardar, la ruta pertenece automáticamente a la cooperativa de tu sesión. Después, en **Frecuencias → Nuevo registro**, elige esa ruta, un grupo y su bus de referencia, fecha de inicio, horario, tarifa y referencia ANT. No puedes utilizar ni modificar rutas pertenecientes a otra cooperativa. En Rutas y al crear frecuencias solo se muestran rutas cuya propietaria es tu cooperativa. Las rutas sin propietaria o de otra cooperativa se ocultan aunque existan frecuencias históricas relacionadas; se conserva su historial.


En cada parada ingresa el tiempo acumulado desde origen en **Horas** y **Minutos** (0–59). Por ejemplo, 1 hora y 30 minutos. En **Tarifa acumulada (%)**, escribe 25 para representar el 25 % de la tarifa completa, o 33.3 para el 33,3 %. Al editar una ruta, sus tiempos y porcentajes se recuperan en este formato.
