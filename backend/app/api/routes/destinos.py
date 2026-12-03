"""Selección geográfica del catálogo INEC y recorridos realmente configurados."""
import base64
import json
import unicodedata
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.api.dependencies import require_roles
from app.core.roles import Role
from app.models.core_models import CiudadCatalogo, ImagenCiudad, Ruta, Frecuencia, Bus, Cooperativa, GrupoBus
from app.services.comprobantes import validar_comprobante
from app.services.operacion import puntos_ruta

router = APIRouter(tags=['destinos'])
CATALOGO = json.loads((Path(__file__).resolve().parents[2] / 'data' / 'ubicaciones_ecuador.json').read_text(encoding='utf-8'))

def normalizar(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.strip().casefold()) if unicodedata.category(c) != 'Mn')


def id_ciudad_base(provincia, ciudad):
    return f"base-{provincia['id']}-{ciudad['id']}"


IDS_BASE = {id_ciudad_base(p, c) for p in CATALOGO["provincias"] for c in p["ciudades"]}


def id_imagen_localidad(provincia, ciudad):
    if ciudad["id"].startswith("local-"):
        return ciudad["id"].removeprefix("local-")
    return id_ciudad_base(provincia, ciudad)


class ImagenCiudadDatos(BaseModel):
    model_config = ConfigDict(extra="forbid")
    imagen: str | None = Field(max_length=666_691)

    @field_validator("imagen")
    @classmethod
    def validar_imagen(cls, valor):
        try:
            return validar_comprobante(valor, max_bytes=500_000)
        except ValueError as error:
            raise ValueError("Adjunta una imagen PNG o JPEG válida de hasta 500 KB.") from error


@router.put("/ciudades/{ciudad_id}/imagen", status_code=204, dependencies=[Depends(require_roles(Role.ADMINISTRADOR))])
def guardar_imagen_ciudad(ciudad_id: str, datos: ImagenCiudadDatos, db: Session = Depends(get_db)):
    if ciudad_id not in IDS_BASE:
        if not (ciudad_id.isascii() and ciudad_id.isdecimal() and len(ciudad_id) <= 10
                and str(int(ciudad_id)) == ciudad_id and db.get(CiudadCatalogo, int(ciudad_id))):
            raise HTTPException(404, "Ciudad no encontrada.")
    imagen = db.get(ImagenCiudad, ciudad_id)
    if datos.imagen is None:
        if imagen:
            db.delete(imagen)
    elif imagen:
        imagen.imagen = datos.imagen
    else:
        db.add(ImagenCiudad(ciudad_id=ciudad_id, imagen=datos.imagen))
    db.commit()
    return Response(status_code=204)


@router.get("/ciudades/{ciudad_id}/imagen")
def imagen_ciudad(ciudad_id: str, db: Session = Depends(get_db)):
    imagen = db.get(ImagenCiudad, ciudad_id) if len(ciudad_id) <= 150 else None
    if not imagen:
        raise HTTPException(404, "Ciudad sin imagen.")
    cabecera, contenido = imagen.imagen.split(",", 1)
    return Response(base64.b64decode(contenido), media_type=cabecera.removeprefix("data:").removesuffix(";base64"),
                    headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


@router.get('/ubicaciones')
def ubicaciones(db: Session = Depends(get_db)):
    nuevas = {}
    for ciudad in db.scalars(select(CiudadCatalogo).where(CiudadCatalogo.activo.is_(True)).order_by(CiudadCatalogo.nombre)):
        nuevas.setdefault(ciudad.provincia_id, []).append({
            "id": f"local-{ciudad.id}", "nombre": ciudad.nombre, "valor": ciudad.nombre, "alias": [],
        })
    provincias = [
        {**p, "ciudades": [*p["ciudades"], *nuevas.get(p["id"], [])]}
        for p in CATALOGO["provincias"]
    ]
    return {**CATALOGO, "provincias": provincias}


@router.get('/destinos')
def destinos(db: Session = Depends(get_db)):
    indice = {}
    imagenes = set(db.scalars(select(ImagenCiudad.ciudad_id)))
    for provincia in ubicaciones(db)['provincias']:
        for ciudad in provincia['ciudades']:
            item = {'ciudad_id':ciudad['id'], 'ciudad':ciudad['nombre'], 'provincia_id':provincia['id'], 'provincia':provincia['nombre'], 'imagen_id':id_imagen_localidad(provincia, ciudad), 'tiene_imagen':id_imagen_localidad(provincia, ciudad) in imagenes}
            for alias in [ciudad['valor'], *ciudad['alias']]:
                indice[normalizar(alias)] = item
    rutas = db.scalars(select(Ruta).join(Frecuencia, Frecuencia.ruta_id == Ruta.id)
        .join(Bus, Bus.id == Frecuencia.bus_id).join(Cooperativa, Cooperativa.id == Bus.cooperativa_id)
        .outerjoin(GrupoBus, GrupoBus.id == Frecuencia.grupo_id)
        .where(Ruta.activo.is_(True), Frecuencia.activo.is_(True), Cooperativa.activo.is_(True),
            or_(Frecuencia.grupo_id.is_(None) & Bus.activo.is_(True), GrupoBus.activo.is_(True))).distinct())
    ciudades, conexiones, sin_clasificar = {}, set(), set()
    for ruta in rutas:
        puntos = puntos_ruta(db, ruta)
        for i, p in enumerate(puntos):
            clave = normalizar(p[0])
            if clave not in indice:
                sin_clasificar.add(p[0])
                continue
            ciudades[p[0]] = {**indice[clave], 'valor':p[0]}
            for destino in puntos[i+1:]:
                if normalizar(destino[0]) in indice:
                    conexiones.add((p[0],destino[0]))
    return {'ciudades':sorted(ciudades.values(), key=lambda c:(c['provincia'],c['ciudad'])),
        'conexiones':[{'origen':o,'destino':d} for o,d in sorted(conexiones)],
        'sin_clasificar':sorted(sin_clasificar)}
