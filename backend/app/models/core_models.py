from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy import JSON
from datetime import datetime, timezone

from sqlalchemy import Index, Text, Column, Integer, String, Boolean, ForeignKey, Float, Time, Date, DateTime, UniqueConstraint, func
from app.db.database import Base

class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    correo = Column(String(100), unique=True, index=True, nullable=False)
    cedula = Column(String(15), unique=True, nullable=True)
    rol = Column(String(50), nullable=False)
    password_hash = Column(String(255), nullable=True)
    recuperacion_hash = Column(String(64), unique=True, nullable=True)
    recuperacion_vence = Column(DateTime, nullable=True)
    activo = Column(Boolean, default=True)
    cooperativa_id = Column(Integer, ForeignKey("cooperativas.id"), nullable=True)

class Cooperativa(Base):
    __tablename__ = "cooperativas"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), unique=True, nullable=False)
    logo_url = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=True)
    color_principal = Column(String(7), nullable=True)
    telefono = Column(String(30), nullable=True)
    correo_contacto = Column(String(100), nullable=True)
    direccion = Column(String(255), nullable=True)
    ruc = Column(String(13), nullable=True, unique=True)
    razon_social = Column(String(150), nullable=True)
    representante_legal = Column(String(150), nullable=True)
    permiso_operacion = Column(String(150), nullable=True)
    sitio_web = Column(String(255), nullable=True)
    activo = Column(Boolean, nullable=False, default=True, server_default="1")

class CiudadCatalogo(Base):
    __tablename__ = "ciudades_catalogo"
    id = Column(Integer, primary_key=True)
    nombre = Column(String(100), nullable=False)
    clave = Column(String(100), nullable=False, unique=True)
    provincia_id = Column(String(2), nullable=False)
    activo = Column(Boolean, nullable=False, default=True)


class ImagenCiudad(Base):
    __tablename__ = "imagenes_ciudad"

    ciudad_id = Column(String(150), primary_key=True)
    imagen = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False)


class ModeloBus(Base):
    __tablename__ = "modelos_bus"
    id = Column(Integer, primary_key=True)
    nombre = Column(String(100), nullable=False, unique=True)
    capacidad_asientos = Column(Integer, nullable=False)
    chasis = Column(String(80), nullable=False)
    carroceria = Column(String(80), nullable=False)
    asientos_vip = Column(String(500), nullable=False)
    distribucion = Column(JSON, nullable=True)
    activo = Column(Boolean, nullable=False, default=True)


class GrupoBus(Base):
    __tablename__ = "grupos_bus"
    __table_args__ = (UniqueConstraint("cooperativa_id", "nombre", name="uq_grupo_bus_nombre"),)
    id = Column(Integer, primary_key=True)
    cooperativa_id = Column(Integer, ForeignKey("cooperativas.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    activo = Column(Boolean, nullable=False, default=True)


class PlantillaBus(Base):
    __tablename__ = "plantillas_bus"
    __table_args__ = (UniqueConstraint("cooperativa_id", "nombre", name="uq_plantilla_bus_nombre"),)
    id = Column(Integer, primary_key=True)
    cooperativa_id = Column(Integer, ForeignKey("cooperativas.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    capacidad_asientos = Column(Integer, nullable=False)
    chasis = Column(String(80), nullable=False)
    carroceria = Column(String(80), nullable=False)
    asientos_vip = Column(String(500), nullable=False)
    distribucion = Column(JSON, nullable=True)
    activo = Column(Boolean, nullable=False, default=True)


class Bus(Base):
    __tablename__ = "buses"
    chofer_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    ayudante_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)

    id = Column(Integer, primary_key=True, index=True)
    placa = Column(String(20), unique=True, nullable=False)
    numero_disco = Column(String(10), nullable=False)
    capacidad_asientos = Column(Integer, nullable=False)
    cooperativa_id = Column(Integer, ForeignKey("cooperativas.id"), nullable=False)
    activo = Column(Boolean, default=True)

    modelo_id = Column(Integer, ForeignKey("modelos_bus.id"), nullable=True)
    grupo_id = Column(Integer, ForeignKey("grupos_bus.id"), nullable=True)
    plantilla_id = Column(Integer, ForeignKey("plantillas_bus.id"), nullable=True)
    chasis = Column(String(80), nullable=False, default="", server_default="")
    carroceria = Column(String(80), nullable=False, default="", server_default="")
    fotografia_url = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=True)
    asientos_vip = Column(String(500), nullable=False, default="", server_default="")
    distribucion = Column(JSON, nullable=True)

class Ruta(Base):
    __tablename__ = "rutas"

    id = Column(Integer, primary_key=True, index=True)
    cooperativa_id = Column(Integer, ForeignKey("cooperativas.id"), nullable=True, index=True)
    origen = Column(String(100), nullable=False)
    destino = Column(String(100), nullable=False)
    duracion_estimada_horas = Column(Float, nullable=False)
    activo = Column(Boolean, default=True)

class Frecuencia(Base):
    __tablename__ = "frecuencias"

    id = Column(Integer, primary_key=True, index=True)
    ruta_id = Column(Integer, ForeignKey("rutas.id"), nullable=False)
    bus_id = Column(Integer, ForeignKey("buses.id"), nullable=False)
    hora_salida = Column(Time, nullable=False)
    precio = Column(Float, nullable=False)
    activo = Column(Boolean, default=True)

    resolucion_ant = Column(String(150), nullable=True)
    grupo_id = Column(Integer, ForeignKey("grupos_bus.id"), nullable=True)
    fecha_inicio = Column(Date, nullable=True)

class Reserva(Base):
    __tablename__ = "reservas"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, index=True)
    frecuencia_id = Column(Integer, ForeignKey("frecuencias.id"), nullable=False, index=True)
    bus_asignado_id = Column(Integer, ForeignKey("buses.id"), nullable=True)
    fecha_viaje = Column(Date, nullable=False)
    asiento = Column(Integer, nullable=False)
    tipo_pasajero = Column(
        String(30), nullable=False, default="GENERAL", server_default="GENERAL"
    )
    precio = Column(Float, nullable=False)
    estado = Column(String(30), nullable=False, default="PENDIENTE")
    vence_en = Column(DateTime(), nullable=True)
    compra_id = Column(String(32), nullable=True, index=True)

    origen_orden = Column(Integer, nullable=False, default=0, server_default="0")
    destino_orden = Column(Integer, nullable=False, default=1, server_default="1")
    pasajero_nombre = Column(String(100), nullable=True)
    pasajero_cedula = Column(String(15), nullable=True)
    pasajero_correo = Column(String(100), nullable=True)


class Pago(Base):
    __tablename__ = "pagos"

    id = Column(Integer, primary_key=True, index=True)
    reserva_id = Column(Integer, ForeignKey("reservas.id"), nullable=False, index=True)
    registrado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    revisado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    metodo_pago = Column(String(20), nullable=False)
    monto = Column(Float, nullable=False)
    monto_lote = Column(Float, nullable=True)
    lote_id = Column(String(32), nullable=True, index=True)
    referencia = Column(String(100), nullable=True)
    estado = Column(String(20), nullable=False, default="PENDIENTE", index=True)
    motivo_rechazo = Column(String(255), nullable=True)
    comprobante = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    revisado_en = Column(DateTime(timezone=True), nullable=True)


class PagoEstadoHistorial(Base):
    __tablename__ = "pagos_estado_historial"

    id = Column(Integer, primary_key=True, index=True)
    pago_id = Column(Integer, ForeignKey("pagos.id"), nullable=False, index=True)
    estado_anterior = Column(String(20), nullable=True)
    estado_nuevo = Column(String(20), nullable=False)
    cambiado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    motivo = Column(String(255), nullable=True)
    cambiado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Boleto(Base):
    __tablename__ = "boletos"
    correo_enviado_en = Column(DateTime, nullable=True)
    correo_pasajero_enviado_en = Column(DateTime, nullable=True)

    id = Column(Integer, primary_key=True, index=True)
    reserva_id = Column(Integer, ForeignKey("reservas.id"), nullable=False, unique=True, index=True)
    codigo = Column(String(64), nullable=False, unique=True, index=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())



class Parada(Base):
    __tablename__ = "paradas"
    __table_args__ = (UniqueConstraint("ruta_id", "orden", name="uq_parada_orden"),)
    id = Column(Integer, primary_key=True)
    ruta_id = Column(Integer, ForeignKey("rutas.id"), nullable=False)
    orden = Column(Integer, nullable=False)
    ciudad = Column(String(100), nullable=False)
    minutos = Column(Integer, nullable=False)
    proporcion_tarifa = Column(Float, nullable=False)


class OcupacionAsiento(Base):
    __tablename__ = "ocupaciones_asientos"
    __table_args__ = (UniqueConstraint("frecuencia_id", "fecha_viaje", "asiento", "segmento", name="uq_ocupacion_segmento"),)
    id = Column(Integer, primary_key=True)
    reserva_id = Column(Integer, ForeignKey("reservas.id"), nullable=False, index=True)
    frecuencia_id = Column(Integer, ForeignKey("frecuencias.id"), nullable=False)
    fecha_viaje = Column(Date, nullable=False)
    asiento = Column(Integer, nullable=False)
    segmento = Column(Integer, nullable=False)


class Jornada(Base):
    __tablename__ = "jornadas"
    __table_args__ = (
        UniqueConstraint("frecuencia_id", "fecha", name="uq_jornada_frecuencia"),
        UniqueConstraint("chofer_id", "fecha", name="uq_jornada_chofer"),
        UniqueConstraint("ayudante_id", "fecha", name="uq_jornada_ayudante"),
        Index("ix_jornada_bus_fecha", "bus_id", "fecha"),
    )
    id = Column(Integer, primary_key=True)
    fecha = Column(Date, nullable=False)
    bus_id = Column(Integer, ForeignKey("buses.id"), nullable=False)
    frecuencia_id = Column(Integer, ForeignKey("frecuencias.id"), nullable=True)
    chofer_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    ayudante_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)


class Abordaje(Base):
    __tablename__ = "abordajes"
    id = Column(Integer, primary_key=True)
    boleto_id = Column(Integer, ForeignKey("boletos.id"), nullable=False, unique=True)
    registrado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Notificacion(Base):
    __tablename__ = "notificaciones"
    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, index=True)
    mensaje = Column(String(500), nullable=False)
    leida = Column(Boolean, nullable=False, default=False, server_default="0")
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Configuracion(Base):
    __tablename__ = "configuracion"
    id = Column(Integer, primary_key=True)
    nombre = Column(String(100), nullable=False, default="Pasajes EC")
    logo_url = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=True)
    color_principal = Column(String(7), nullable=False, default="#146d83")
    soporte = Column(String(150), nullable=False, default="")
    redes_sociales = Column(String(500), nullable=False, default="")
    aviso_operativo = Column(String(280), nullable=False, default="", server_default="")
    descripcion_servicio = Column(String(200), nullable=False, default="Una mejor forma de planificar tus viajes por Ecuador.", server_default="Una mejor forma de planificar tus viajes por Ecuador.")
    titulo_inicio = Column(String(100), nullable=False, default="Viaja en bus por Ecuador", server_default="Viaja en bus por Ecuador")
    subtitulo_inicio = Column(String(250), nullable=False, default="Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital.", server_default="Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital.")
    precio_promocion_diaria = Column(Float, nullable=False, default=0, server_default="0")
    instrucciones_promocion = Column(String(500), nullable=False, default="", server_default="")


class PromocionRuta(Base):
    __tablename__ = "promociones_ruta"
    __table_args__ = (
        UniqueConstraint("cooperativa_id", "referencia", name="uq_promocion_referencia"),
        Index("ix_promocion_vigencia", "estado", "hasta", "desde"),
    )
    id = Column(Integer, primary_key=True)
    cooperativa_id = Column(Integer, ForeignKey("cooperativas.id"), nullable=False)
    ruta_id = Column(Integer, ForeignKey("rutas.id"), nullable=False)
    desde = Column(Date, nullable=False)
    hasta = Column(Date, nullable=False)
    monto = Column(Float, nullable=False)
    referencia = Column(String(100), nullable=False)
    comprobante = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False)
    imagen = Column(Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=True)
    estado = Column(String(20), nullable=False, default="PENDIENTE")
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    revisado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    revisado_en = Column(DateTime(timezone=True), nullable=True)
    motivo = Column(String(255), nullable=True)


class VentaPresencial(Base):
    __tablename__ = "ventas_presenciales"
    id = Column(Integer, primary_key=True)
    clave = Column(String(64), nullable=False, unique=True)
    huella = Column(String(64), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    reserva_id = Column(Integer, ForeignKey("reservas.id"), nullable=False, unique=True)
    pago_id = Column(Integer, ForeignKey("pagos.id"), nullable=False, unique=True)


class CorreoBoleto(Base):
    __tablename__ = "correos_boletos"
    __table_args__ = (Index("ix_correos_boletos_pendientes", "estado", "disponible_en"),)

    reserva_id = Column(Integer, ForeignKey("reservas.id"), primary_key=True)
    destinatario = Column(String(254), nullable=False)
    estado = Column(String(16), nullable=False, server_default="PENDIENTE")
    intentos = Column(Integer, nullable=False, server_default="0")
    disponible_en = Column(DateTime, nullable=False,
                           default=lambda: datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0))
    reclamo = Column(String(32), nullable=True)
