from datetime import date, time
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.schemas.auth import RegistroRequest
from app.services.comprobantes import validar_comprobante


class Entrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class OficinistaDatos(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str = Field(min_length=2, max_length=100)
    correo: str = Field(max_length=100, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    activo: bool = True
    password: str | None = Field(None, min_length=12, max_length=128)

    @field_validator("nombre", "correo", mode="before")
    @classmethod
    def limpiar(cls, valor):
        return valor.strip() if isinstance(valor, str) else valor

    @field_validator("password")
    @classmethod
    def validar_password(cls, valor):
        if valor is not None and not valor.strip():
            raise ValueError("Ingresa una contraseña que contenga caracteres distintos de espacios.")
        return valor


class DatosLogo(Entrada):
    logo_url: str | None = Field(None, max_length=670_000)

    @field_validator("logo_url")
    @classmethod
    def validar_logo(cls, valor):
        if valor is None or (len(valor) <= 500 and valor.startswith(("https://", "http://"))):
            return valor
        try:
            return validar_comprobante(valor)
        except ValueError as error:
            raise ValueError("Adjunta una imagen de logo válida en formato PNG o JPEG.") from error


class CooperativaPerfil(DatosLogo):
    nombre: str = Field(min_length=2, max_length=100)
    color_principal: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    telefono: str | None = Field(None, min_length=7, max_length=30, pattern=r"^\+?[0-9 ().-]+$")
    correo_contacto: str | None = Field(None, max_length=100, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    direccion: str | None = Field(None, max_length=255)
    ruc: str | None = Field(None, pattern=r"^[0-9]{13}$")
    razon_social: str | None = Field(None, min_length=2, max_length=150)
    representante_legal: str | None = Field(None, min_length=2, max_length=150)
    permiso_operacion: str | None = Field(None, max_length=150)
    sitio_web: str | None = Field(None, max_length=255, pattern=r"^https?://")


class CooperativaDatos(CooperativaPerfil):
    activo: bool = True


class AdministradorCooperativa(RegistroRequest):
    model_config = ConfigDict(extra="forbid")

    @field_validator("nombre", mode="before")
    @classmethod
    def limpiar_nombre(cls, value):
        return value.strip() if isinstance(value, str) else value


class CooperativaAlta(CooperativaDatos):
    administrador: AdministradorCooperativa | None = None


class AsientoDiseno(Entrada):
    piso: int = Field(ge=1, le=2)
    tipo: str = Field(min_length=1, max_length=30)


class ServicioDiseno(Entrada):
    piso: int = Field(ge=1, le=2)
    tipo: Literal["Baño", "Escalera", "Puerta"]
    zona: Literal["Frente", "Centro", "Parte trasera"]


class DistribucionAsientos(Entrada):
    pisos: int = Field(ge=1, le=2)
    tipos: list[str] = Field(default_factory=list, max_length=12)
    asientos: list[AsientoDiseno] = Field(min_length=1, max_length=100)
    servicios: list[ServicioDiseno] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def validar_distribucion(self):
        nombres = [t.casefold() for t in self.tipos]
        if any(not t or len(t) > 30 for t in self.tipos) or len(set(nombres)) != len(nombres) or set(nombres) & {"normal", "vip"}:
            raise ValueError("Usa nombres de tipos distintos, de hasta 30 caracteres")
        if any(a.piso > self.pisos or a.tipo not in {"Normal", "VIP", *self.tipos} for a in self.asientos):
            raise ValueError("Cada asiento debe tener un piso y un tipo de la plantilla")
        if any(s.piso > self.pisos for s in self.servicios):
            raise ValueError("Los servicios deben estar en un piso de la plantilla")
        return self


class PlantillaAsientos(Entrada):
    capacidad_asientos: int = Field(ge=1, le=100)
    chasis: str = Field("", max_length=80)
    carroceria: str = Field("", max_length=80)
    asientos_vip: str = Field("", max_length=500, pattern=r"^\d*(,\d+)*$")
    distribucion: DistribucionAsientos | None = None

    @model_validator(mode="after")
    def validar_asientos(self):
        if self.distribucion:
            self.capacidad_asientos = len(self.distribucion.asientos)
            self.asientos_vip = ",".join(str(n) for n, a in enumerate(self.distribucion.asientos, 1) if a.tipo == "VIP")
        numeros = [int(n) for n in self.asientos_vip.split(",") if n]
        if any(n < 1 or n > self.capacidad_asientos for n in numeros) or len(numeros) != len(set(numeros)):
            raise ValueError("Asientos VIP fuera de capacidad o repetidos")
        return self


class CuentaTripulacion(OficinistaDatos):
    password: str = Field(min_length=12, max_length=128)


class BusDatos(PlantillaAsientos):
    placa: str = Field(min_length=5, max_length=20)
    numero_disco: str = Field(min_length=1, max_length=10)
    cooperativa_id: int | None = Field(None, gt=0)
    activo: bool = True
    fotografia_url: str | None = Field(None, max_length=666_691)
    modelo_id: int | None = Field(None, gt=0)
    grupo_id: int | None = Field(None, gt=0)
    plantilla_id: int | None = Field(None, gt=0)
    chofer: int | CuentaTripulacion | None = None
    ayudante: int | CuentaTripulacion | None = None

    @field_validator("fotografia_url")
    @classmethod
    def validar_fotografia(cls, valor):
        if valor is None or (len(valor) <= 500 and valor.startswith(("https://", "http://"))):
            return valor
        if len(valor) <= 500 and valor.startswith("/") and not valor.startswith("//"):
            return valor
        try:
            return validar_comprobante(valor, max_bytes=500_000)
        except ValueError as error:
            raise ValueError("Adjunta una foto válida en formato PNG o JPEG, de hasta 500 KB.") from error


class PlantillaBusDatos(PlantillaAsientos):
    nombre: str = Field(min_length=2, max_length=100)
    cooperativa_id: int | None = Field(None, gt=0)
    activo: bool = True


class ModeloBusDatos(PlantillaAsientos):
    nombre: str = Field(min_length=2, max_length=100)
    activo: bool = True


class GrupoBusDatos(Entrada):
    nombre: str = Field(min_length=2, max_length=100)
    cooperativa_id: int | None = Field(None, gt=0)
    activo: bool = True
    bus_ids: list[int] = Field(default_factory=list, max_length=500)

    @field_validator("bus_ids")
    @classmethod
    def validar_buses(cls, ids):
        if any(item <= 0 for item in ids) or len(set(ids)) != len(ids):
            raise ValueError("Selecciona unidades válidas y distintas")
        return ids


class CiudadDatos(Entrada):
    nombre: str = Field(min_length=2, max_length=100)
    provincia_id: str = Field(pattern=r"^[0-9]{2}$")
    activo: bool = True


class ParadaDatos(Entrada):
    ciudad: str = Field(min_length=2, max_length=100)
    minutos: int = Field(gt=0)
    proporcion_tarifa: float = Field(gt=0, lt=1)


class RutaDatos(Entrada):
    origen: str = Field(min_length=2, max_length=100)
    destino: str = Field(min_length=2, max_length=100)
    duracion_estimada_horas: float = Field(gt=0, le=48)
    activo: bool = True
    paradas: list[ParadaDatos] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def orden_paradas(self):
        ciudades = [self.origen.casefold(), *[p.ciudad.casefold() for p in self.paradas], self.destino.casefold()]
        if len(set(ciudades)) != len(ciudades):
            raise ValueError("Las ciudades de la ruta deben ser distintas")
        minutos = [0, *[p.minutos for p in self.paradas], self.duracion_estimada_horas * 60]
        tarifas = [0, *[p.proporcion_tarifa for p in self.paradas], 1]
        if any(a >= b for a, b in zip(minutos, minutos[1:])) or any(a >= b for a, b in zip(tarifas, tarifas[1:])):
            raise ValueError("Las paradas deben tener tiempos y proporciones crecientes")
        return self


class FrecuenciaDatos(Entrada):
    ruta_id: int = Field(gt=0)
    bus_id: int = Field(gt=0)
    hora_salida: time
    precio: float = Field(gt=0, le=1000)
    activo: bool = True
    resolucion_ant: str = Field(min_length=3, max_length=150)
    grupo_id: int | None = Field(None, gt=0)
    fecha_inicio: date | None = None

    @model_validator(mode="after")
    def validar_inicio(self):
        if self.grupo_id and self.fecha_inicio is None:
            raise ValueError("Selecciona la fecha de inicio de la frecuencia")
        return self


class JornadaDatos(Entrada):
    fecha: date
    bus_id: int = Field(gt=0)
    frecuencia_id: int | None = Field(None, gt=0)
    chofer_id: int | None = Field(None, gt=0)
    ayudante_id: int | None = Field(None, gt=0)


class ParadasJornadaDatos(Entrada):
    fecha: date
    bus_id: int = Field(gt=0)
    dias: int = Field(2, ge=1, le=14)


class ReemplazoJornadaDatos(Entrada):
    fecha: date
    frecuencia_id: int = Field(gt=0)
    bus_id: int = Field(gt=0)
    esperado_bus_id: int = Field(gt=0)


class RegresoFrecuenciaDatos(Entrada):
    hora_salida: time
    precio: float = Field(gt=0, le=1000)
    resolucion_ant: str = Field(min_length=3, max_length=150)


class TripulacionJornadaDatos(Entrada):
    chofer_id: int | None = Field(None, gt=0)
    ayudante_id: int | None = Field(None, gt=0)


class ConfiguracionDatos(DatosLogo):
    nombre: str = Field(min_length=2, max_length=100)
    color_principal: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    soporte: str = Field("", max_length=150)
    redes_sociales: str = Field("", max_length=500)
    aviso_operativo: str = Field("", max_length=280)
    descripcion_servicio: str = Field("Una mejor forma de planificar tus viajes por Ecuador.", max_length=200)
    titulo_inicio: str = Field("Viaja en bus por Ecuador", min_length=2, max_length=100)
    subtitulo_inicio: str = Field("Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital.", max_length=250)
