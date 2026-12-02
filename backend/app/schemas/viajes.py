from datetime import date

from pydantic import BaseModel


class CooperativaViaje(BaseModel):
    id: int
    nombre: str
    color_principal: str | None = None
    logo_url: str | None = None
    telefono: str | None = None
    sitio_web: str | None = None


class ParadaViaje(BaseModel):
    ciudad: str
    hora: str


class ViajeResponse(BaseModel):
    id: int  # id de la frecuencia: es el que usa la reserva
    patrocinado: bool = False
    cooperativa: CooperativaViaje
    origen: str
    destino: str
    fecha: date
    hora_salida: str
    hora_llegada: str
    duracion_min: int
    precio: float
    asientos_disponibles: int
    disponibilidad_por_tipo: dict[str, int] = {}
    tipo_bus: str | None = None
    origen_orden: int = 0
    destino_orden: int = 1
    bus_id: int = 0
    placa: str = ""
    numero_disco: str = ""
    chasis: str = ""
    carroceria: str = ""
    fotografia_url: str | None = None
    tipo_viaje: str = "DIRECTO"
    tipos_asiento: list[str] = []
    paradas: list[ParadaViaje] = []
    asientos_vip: list[int] = []


class ViajesResponse(BaseModel):
    items: list[ViajeResponse]
    total: int
