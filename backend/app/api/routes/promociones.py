"""Contratación por transferencia y publicación de rutas patrocinadas."""
import base64
import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field, field_validator, model_validator
from sqlalchemy import exists, select
from sqlalchemy.orm import Session, defer

from app.api.dependencies import require_roles
from app.api.routes.destinos import id_imagen_localidad, normalizar, ubicaciones
from app.api.routes.gestion import GESTORES, guardar
from app.core.roles import Role, normalize_role
from app.db.database import get_db
from app.models.core_models import Bus, Configuracion, Cooperativa, Frecuencia, ImagenCiudad, PromocionRuta, Ruta, Usuario
from app.schemas.gestion import Entrada
from app.services.comprobantes import validar_comprobante
from app.services.operacion import hoy

router = APIRouter(tags=["promociones"])


class SolicitudPromocion(Entrada):
    ruta_id: int = Field(gt=0)
    desde: date
    hasta: date
    monto: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    referencia: str = Field(min_length=1, max_length=100)
    comprobante: str = Field(max_length=2_700_000)

    @field_validator("comprobante")
    @classmethod
    def imagen_valida(cls, valor):
        return validar_comprobante(valor)


class RevisionPromocion(Entrada):
    estado: Literal["APROBADA", "RECHAZADA", "RETIRADA"]
    motivo: str = Field("", max_length=255)
    comprobante_verificado: bool = False


class PublicacionPromocion(Entrada):
    cooperativa_id: int = Field(gt=0)
    ruta_id: int = Field(gt=0)
    desde: date
    hasta: date
    imagen: str = Field(max_length=666_691)

    @field_validator("imagen")
    @classmethod
    def validar_imagen(cls, valor):
        return validar_comprobante(valor, max_bytes=500_000)


class CondicionesPromocion(Entrada):
    precio_diario: Decimal = Field(ge=0, le=10000, decimal_places=2)
    instrucciones: str = Field("", max_length=500)

    @model_validator(mode="after")
    def validar_instrucciones(self):
        if self.precio_diario and not self.instrucciones:
            raise ValueError("Registra las instrucciones de transferencia para habilitar promociones")
        return self


def ruta_operada(ruta, cooperativa):
    return exists(select(Frecuencia.id).join(Bus).where(
        Frecuencia.ruta_id == ruta, Bus.cooperativa_id == cooperativa,
        Frecuencia.activo.is_(True), Bus.activo.is_(True),
    ))


def datos_promocion(p, nombre, origen, destino):
    return {
        "id": p.id, "ruta_id": p.ruta_id, "cooperativa": nombre, "origen": origen, "destino": destino,
        "desde": p.desde, "hasta": p.hasta, "monto": p.monto, "referencia": p.referencia,
        "estado": p.estado, "motivo": p.motivo, "creado_en": p.creado_en, "revisado_en": p.revisado_en,
    }


@router.get("/promociones/condiciones")
def condiciones(db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES))):
    config = db.get(Configuracion, 1)
    return {
        "precio_diario": config.precio_promocion_diaria if config else 0,
        "instrucciones": config.instrucciones_promocion if config else "",
    }


@router.put("/promociones/condiciones")
def editar_condiciones(
    payload: CondicionesPromocion, db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.ADMINISTRADOR)),
):
    config = db.get(Configuracion, 1)
    if not config:
        config = Configuracion(id=1)
        db.add(config)
    config.precio_promocion_diaria = float(payload.precio_diario)
    config.instrucciones_promocion = payload.instrucciones
    guardar(db)
    return condiciones(db, user)


@router.get("/promociones")
def promociones(db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES))):
    consulta = (
        select(PromocionRuta, Cooperativa.nombre, Ruta.origen, Ruta.destino)
        .join(Cooperativa, PromocionRuta.cooperativa_id == Cooperativa.id)
        .join(Ruta, PromocionRuta.ruta_id == Ruta.id).options(defer(PromocionRuta.comprobante), defer(PromocionRuta.imagen))
        .order_by(PromocionRuta.id.desc())
    )
    if normalize_role(user.rol) != Role.ADMINISTRADOR.value:
        consulta = consulta.where(PromocionRuta.cooperativa_id == (user.cooperativa_id or -1))
    return [datos_promocion(*fila) for fila in db.execute(consulta)]


@router.get("/promociones/rutas", dependencies=[Depends(require_roles(Role.ADMINISTRADOR))])
def rutas_para_publicar(db: Session = Depends(get_db)):
    consulta = (select(Ruta.id.label("ruta_id"), Ruta.origen, Ruta.destino,
                      Cooperativa.id.label("cooperativa_id"), Cooperativa.nombre.label("cooperativa"))
                .select_from(Frecuencia).join(Ruta, Ruta.id == Frecuencia.ruta_id)
                .join(Bus, Bus.id == Frecuencia.bus_id).join(Cooperativa, Cooperativa.id == Bus.cooperativa_id)
                .where(Frecuencia.activo.is_(True), Ruta.activo.is_(True), Bus.activo.is_(True), Cooperativa.activo.is_(True))
                .distinct().order_by(Cooperativa.nombre, Ruta.origen, Ruta.destino))
    return [dict(fila) for fila in db.execute(consulta).mappings()]


@router.post("/promociones/publicar", status_code=201)
def publicar_promocion(payload: PublicacionPromocion, db: Session = Depends(get_db),
                      user: Usuario = Depends(require_roles(Role.ADMINISTRADOR))):
    if payload.desde < hoy() or not 1 <= (payload.hasta - payload.desde).days + 1 <= 30:
        raise HTTPException(422, "Selecciona de 1 a 30 días a partir de hoy.")
    ruta = db.get(Ruta, payload.ruta_id)
    coop = db.get(Cooperativa, payload.cooperativa_id)
    if not ruta or not ruta.activo or not coop or not coop.activo or not db.scalar(select(ruta_operada(ruta.id, coop.id))):
        raise HTTPException(422, "Selecciona una ruta con frecuencias activas de la cooperativa.")
    promocion = PromocionRuta(**payload.model_dump(), monto=0, comprobante="", estado="APROBADA",
                             referencia=f"PUBLICACION-{secrets.token_hex(10)}",
                             revisado_por_id=user.id, revisado_en=datetime.now(timezone.utc))
    db.add(promocion)
    guardar(db)
    return datos_promocion(promocion, coop.nombre, ruta.origen, ruta.destino)


def promociones_vigentes():
    fecha = hoy()
    return (PromocionRuta.estado == "APROBADA", PromocionRuta.desde <= fecha, PromocionRuta.hasta >= fecha,
            Ruta.activo.is_(True), Cooperativa.activo.is_(True),
            ruta_operada(PromocionRuta.ruta_id, PromocionRuta.cooperativa_id))


@router.get("/promociones/{item_id}/imagen")
def imagen_promocion(item_id: int, db: Session = Depends(get_db)):
    imagen = db.scalar(select(PromocionRuta.imagen).join(Ruta, Ruta.id == PromocionRuta.ruta_id)
                      .join(Cooperativa, Cooperativa.id == PromocionRuta.cooperativa_id)
                      .where(PromocionRuta.id == item_id, *promociones_vigentes()))
    if not imagen:
        raise HTTPException(404, "Imagen no disponible.")
    cabecera, contenido = imagen.split(",", 1)
    return Response(base64.b64decode(contenido), media_type=cabecera.removeprefix("data:").removesuffix(";base64"),
                    headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


@router.post("/promociones", status_code=201)
def solicitar_promocion(
    payload: SolicitudPromocion, db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.USUARIO_COOPERATIVA)),
):
    cooperativa = db.get(Cooperativa, user.cooperativa_id) if user.cooperativa_id else None
    if not cooperativa or not cooperativa.activo:
        raise HTTPException(403, "La cooperativa debe estar activa")
    dias = (payload.hasta - payload.desde).days + 1
    if payload.desde < hoy() or not 1 <= dias <= 30:
        raise HTTPException(422, "Selecciona de 1 a 30 días a partir de hoy")
    ruta = db.get(Ruta, payload.ruta_id)
    if not ruta or not ruta.activo or not db.scalar(select(ruta_operada(ruta.id, cooperativa.id))):
        raise HTTPException(422, "Selecciona una ruta con frecuencias activas de tu cooperativa")
    config = db.get(Configuracion, 1)
    if not config or not config.precio_promocion_diaria or not config.instrucciones_promocion:
        raise HTTPException(409, "Por ahora no se aceptan nuevas promociones")
    precio = Decimal(str(config.precio_promocion_diaria)).quantize(Decimal("0.01")) * dias
    if payload.monto != precio:
        raise HTTPException(409, f"El total vigente es USD {precio}. Verifica el importe antes de enviar.")
    promocion = PromocionRuta(cooperativa_id=cooperativa.id, **payload.model_dump(exclude={"monto"}), monto=float(precio))
    db.add(promocion)
    guardar(db)
    return datos_promocion(promocion, cooperativa.nombre, ruta.origen, ruta.destino)


@router.get("/promociones/{item_id}/comprobante")
def comprobante_promocion(
    item_id: int, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES)),
):
    promocion = db.get(PromocionRuta, item_id)
    if not promocion or (normalize_role(user.rol) != "admin" and promocion.cooperativa_id != user.cooperativa_id):
        raise HTTPException(404, "Promoción no encontrada")
    return {"comprobante": promocion.comprobante}


@router.patch("/promociones/{item_id}")
def revisar_promocion(
    item_id: int, payload: RevisionPromocion, db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.ADMINISTRADOR)),
):
    promocion = db.scalar(select(PromocionRuta).where(PromocionRuta.id == item_id).with_for_update())
    if not promocion:
        raise HTTPException(404, "Promoción no encontrada")
    previo = "APROBADA" if payload.estado == "RETIRADA" else "PENDIENTE"
    if promocion.estado != previo:
        raise HTTPException(409, "La promoción ya cambió de estado")
    if payload.estado != "APROBADA" and not payload.motivo:
        raise HTTPException(422, "Registra el motivo del cambio")
    if payload.estado == "APROBADA" and not payload.comprobante_verificado:
        raise HTTPException(422, "Confirma que verificaste el abono de la transferencia")
    ruta = db.get(Ruta, promocion.ruta_id)
    cooperativa = db.get(Cooperativa, promocion.cooperativa_id)
    if payload.estado == "APROBADA" and (
        promocion.hasta < hoy() or not ruta.activo or not cooperativa.activo
        or not db.scalar(select(ruta_operada(ruta.id, cooperativa.id)))
    ):
        raise HTTPException(409, "La vigencia terminó o la ruta dejó de estar disponible")
    promocion.estado = payload.estado
    promocion.revisado_por_id = user.id
    promocion.revisado_en = datetime.now(timezone.utc)
    promocion.motivo = payload.motivo or None
    guardar(db)
    return datos_promocion(promocion, cooperativa.nombre, ruta.origen, ruta.destino)


@router.get("/rutas-destacadas")
def rutas_destacadas(db: Session = Depends(get_db)):
    consulta = (
        select(Ruta.origen, Ruta.destino, Cooperativa.id.label("cooperativa_id"), Cooperativa.nombre.label("cooperativa"),
               PromocionRuta.id.label("promocion_id"), PromocionRuta.imagen.is_not(None).label("tiene_imagen"),
               PromocionRuta.monto)
        .select_from(PromocionRuta).join(Ruta, PromocionRuta.ruta_id == Ruta.id)
        .join(Cooperativa, PromocionRuta.cooperativa_id == Cooperativa.id)
        .where(*promociones_vigentes()).order_by(PromocionRuta.id.desc())
    )
    destacadas, vistas = [], set()
    for fila in db.execute(consulta).mappings():
        clave = (fila["cooperativa_id"], fila["origen"], fila["destino"])
        if clave in vistas:
            continue
        vistas.add(clave)
        ruta = {k: fila[k] for k in ("origen", "destino", "cooperativa_id", "cooperativa")}
        if fila["tiene_imagen"]:
            ruta["imagen_promocion_id"] = fila["promocion_id"]
        if fila["monto"] == 0:
            ruta["publicacion_directa"] = True
        destacadas.append(ruta)
        if len(destacadas) == 6:
            break
    if destacadas:
        imagenes = set(db.scalars(select(ImagenCiudad.ciudad_id)))
        if imagenes:
            localidades = {normalizar(nombre): id_imagen_localidad(provincia, ciudad)
                           for provincia in ubicaciones(db)["provincias"] for ciudad in provincia["ciudades"]
                           for nombre in [ciudad["valor"], ciudad["nombre"], *ciudad["alias"]]}
            for ruta in destacadas:
                ciudad_id = localidades.get(normalizar(ruta["destino"]))
                if ciudad_id in imagenes:
                    ruta["imagen_ciudad_id"] = ciudad_id
    return destacadas
