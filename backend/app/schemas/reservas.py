from datetime import date, datetime, time, timezone
from email.errors import HeaderParseError
from email.headerregistry import Address

from enum import Enum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.tarifas import TipoPasajero


class ReservaCreate(BaseModel):
    frecuencia_id: int = Field(gt=0)
    fecha_viaje: date
    asiento: int = Field(gt=0)
    tipo_pasajero: TipoPasajero = TipoPasajero.GENERAL
    origen_orden: int = Field(default=0, ge=0)
    destino_orden: int | None = Field(default=None, gt=0)
    pasajero_nombre: str | None = Field(default=None, min_length=3, max_length=100)
    pasajero_cedula: str | None = Field(default=None, min_length=10, max_length=10)


class ReservaConCorreo(ReservaCreate):
    pasajero_correo: str | None = Field(default=None, max_length=100,
                                       pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

    @field_validator("pasajero_correo", mode="before")
    @classmethod
    def validar_correo_contacto(cls, valor):
        if not isinstance(valor, str):
            return valor
        valor = valor.strip().lower()
        if not valor:
            raise ValueError("Ingresa un correo electrónico válido para el pasajero")
        try:
            return Address(addr_spec=valor).addr_spec
        except (ValueError, HeaderParseError):
            raise ValueError("Ingresa un correo electrónico válido para el pasajero") from None


class ReservaUpdate(BaseModel):
    asiento: int = Field(gt=0)


class ReservasLote(BaseModel):
    pasajeros: list[ReservaConCorreo] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def validar_lote(self):
        primero = self.pasajeros[0]
        ruta = (primero.frecuencia_id, primero.fecha_viaje, primero.origen_orden, primero.destino_orden)
        if any((p.frecuencia_id, p.fecha_viaje, p.origen_orden, p.destino_orden) != ruta for p in self.pasajeros):
            raise ValueError("Todos los pasajeros deben viajar en la misma salida y tramo")
        if len({p.asiento for p in self.pasajeros}) != len(self.pasajeros):
            raise ValueError("Elige un asiento distinto por pasajero")
        return self


class PlazoReserva(BaseModel):
    vence_en: AwareDatetime | None = None

    @field_validator("vence_en", mode="before")
    @classmethod
    def fecha_en_utc(cls, valor):
        if isinstance(valor, datetime) and valor.tzinfo is None:
            return valor.replace(tzinfo=timezone.utc)
        return valor


class ReservaResponse(PlazoReserva):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int
    frecuencia_id: int
    fecha_viaje: date
    asiento: int
    tipo_pasajero: TipoPasajero
    precio: float
    estado: str
    origen_orden: int = 0
    destino_orden: int = 1
    pasajero_nombre: str | None = None
    pasajero_cedula: str | None = None
    compra_id: str | None = None

class AsientoEstado(BaseModel):
    numero: int
    ocupado: bool
    tipo: str = "NORMAL"


class DisponibilidadAsientosResponse(BaseModel):
    frecuencia_id: int
    fecha_viaje: date
    capacidad_total: int
    asientos_ocupados: list[int]
    asientos_disponibles: list[int]
    mapa_asientos: list[AsientoEstado]
    distribucion: dict | None = None

class HistorialCompraItem(PlazoReserva):
    model_config = ConfigDict(from_attributes=True)

    reserva_id: int
    compra_id: str | None = None
    pasajero_nombre: str | None = None
    pasajero_cedula: str | None = None
    frecuencia_id: int
    cooperativa: str
    numero_disco: str
    origen: str
    destino: str
    hora_salida: time
    fecha_viaje: date
    asiento: int
    tipo_pasajero: str
    precio: float
    estado: str

class EstadoReserva(str, Enum):
    PENDIENTE = "PENDIENTE"
    PAGO_EN_REVISION = "PAGO_EN_REVISION"
    PAGADA = "PAGADA"
    CONFIRMADA = "CONFIRMADA"
    CANCELADA = "CANCELADA"
    EXPIRADA = "EXPIRADA"

class ReservaEstadoUpdate(BaseModel):
    estado: EstadoReserva
