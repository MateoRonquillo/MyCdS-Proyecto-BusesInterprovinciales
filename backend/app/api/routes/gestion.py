"""Catálogos persistentes y administración con alcance por cooperativa."""
from datetime import date, datetime, timedelta
import re
import secrets
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select, delete, func, or_
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.api.routes.destinos import CATALOGO, id_ciudad_base, normalizar, ubicaciones
from app.core.roles import Role, normalize_role
from app.db.database import get_db
from app.models.core_models import Bus, Cooperativa, Frecuencia, Ruta, Parada, Reserva, Jornada, Usuario, Configuracion, Notificacion
from app.models.core_models import CiudadCatalogo, GrupoBus, ImagenCiudad, ModeloBus, PlantillaBus
from app.schemas.gestion import (
    BusDatos, CooperativaAlta, CooperativaDatos, CooperativaPerfil,
    FrecuenciaDatos, RutaDatos, JornadaDatos, TripulacionJornadaDatos, ConfiguracionDatos,
    CiudadDatos, GrupoBusDatos, ModeloBusDatos, PlantillaBusDatos, OficinistaDatos,
    ReemplazoJornadaDatos, RegresoFrecuenciaDatos, ParadasJornadaDatos,
)
from app.services.auth import password_hash
from app.services.operacion import hoy, frecuencias_en_orden, jornadas_automaticas, ocupa_asiento, rutas_de_cooperativa, notificar

from app.services.intercambio_buses import reservas_del_intercambio

router = APIRouter(tags=["gestión"])
GESTORES = (Role.ADMINISTRADOR, Role.USUARIO_COOPERATIVA)
PROVINCIAS = {p["id"] for p in CATALOGO["provincias"]}
CIUDADES_BASE = {
    normalizar(nombre)
    for provincia in CATALOGO["provincias"]
    for ciudad in provincia["ciudades"]
    for nombre in [ciudad["valor"], ciudad["nombre"], *ciudad["alias"]]
}


def serializar(obj):
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


def verificar_alcance(db, user, cooperativa_id):
    if normalize_role(user.rol) != "admin" and (not user.cooperativa_id or user.cooperativa_id != cooperativa_id):
        raise HTTPException(403, "La operación requiere pertenecer a esta cooperativa")


def validar_identificadores_bus(db, nuevo, anterior):
    errores = []
    otros = select(Bus.id).where(Bus.id != anterior.id) if anterior else select(Bus.id)
    if not anterior or nuevo.placa != anterior.placa:
        coincidencia = re.fullmatch(r"([A-Za-z]{3})(?:\s*-\s*|\s*)([0-9]{3,4})", nuevo.placa)
        if not coincidencia or int(coincidencia[2]) == 0:
            errores.append(("placa", "Ingresa tres letras y cuatro dígitos, por ejemplo ABC-0123."))
        else:
            letras, numero = coincidencia.groups()
            letras = letras.upper()
            numero = numero.zfill(4)
            nuevo.placa = f"{letras}-{numero}"
            variantes = {letras + numero}
            if numero.startswith("0"):
                variantes.add(letras + numero[1:])
            clave = func.replace(func.replace(func.upper(Bus.placa), "-", ""), " ", "")
            if db.scalar(otros.where(clave.in_(variantes)).limit(1)):
                errores.append(("placa", "Esta placa ya está registrada."))
    if not anterior or (nuevo.numero_disco, nuevo.cooperativa_id) != (anterior.numero_disco, anterior.cooperativa_id):
        if not re.fullmatch(r"[A-Za-z0-9]{1,10}", nuevo.numero_disco) or not re.search(r"[0-9]", nuevo.numero_disco):
            errores.append(("numero_disco", "Ingresa hasta 10 letras o números con al menos un dígito, por ejemplo 01 o D01."))
        elif db.scalar(otros.where(Bus.cooperativa_id == nuevo.cooperativa_id,
                                   func.upper(Bus.numero_disco) == nuevo.numero_disco.upper()).limit(1)):
            errores.append(("numero_disco", "Este número de disco ya está registrado en la cooperativa."))
    if errores:
        raise RequestValidationError([
            {"loc": ("body", campo), "msg": mensaje, "type": "value_error"} for campo, mensaje in errores
        ])


def guardar(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El registro está duplicado o tiene relaciones que impiden esta operación") from None


def proteger_flota_programada(db, modelo, item_id):
    if modelo == Ruta:
        reserva_activa = db.scalar(select(Reserva.id).join(Frecuencia).where(
            Frecuencia.ruta_id == item_id, Reserva.fecha_viaje >= hoy(), ocupa_asiento(),
        ).limit(1))
        if reserva_activa:
            raise HTTPException(409, "Esta ruta tiene reservas activas para próximas salidas")
        return
    if modelo not in (Bus, GrupoBus):
        return
    alcance = Jornada.bus_id == item_id if modelo == Bus else Frecuencia.grupo_id == item_id
    reserva = db.scalar(select(Reserva.id).join(Frecuencia).join(Jornada, (
        Jornada.frecuencia_id == Frecuencia.id) & (Jornada.fecha == Reserva.fecha_viaje)
    ).where(alcance, Frecuencia.grupo_id.is_not(None), Reserva.fecha_viaje >= hoy(), ocupa_asiento()).limit(1))
    if reserva:
        raise HTTPException(409, "Este registro tiene salidas programadas con reservas activas")


def asignar_tripulacion(db, bus, anterior, payload, datos):
    for rol in (Role.CHOFER, Role.AYUDANTE):
        campo = f"{rol}_id"
        cuenta = getattr(payload, rol)
        if cuenta is None and anterior is not None:
            cuenta = getattr(anterior, campo)
            if cuenta is None:
                continue
        if cuenta is None:
            raise HTTPException(422, "Proporciona una cuenta de chofer y una de ayudante.")
        if isinstance(cuenta, int):
            usuario = db.get(Usuario, cuenta)
            if (not usuario or not usuario.activo or normalize_role(usuario.rol) != rol
                    or usuario.cooperativa_id != bus.cooperativa_id):
                raise HTTPException(422, f"Selecciona una cuenta activa de {rol} de la cooperativa del bus.")
        else:
            usuario = Usuario(nombre=cuenta.nombre, correo=cuenta.correo.lower(), activo=True, rol=rol.value,
                              cooperativa_id=bus.cooperativa_id, password_hash=password_hash.hash(cuenta.password))
            db.add(usuario)
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                raise HTTPException(409, f"El correo de {rol} ya está registrado.") from None
        datos[campo] = usuario.id
        setattr(bus, campo, usuario.id)


def configurar_catalogo(nombre, modelo, esquema, roles):
    def alcance(db, user, obj):
        if modelo in (Bus, GrupoBus, PlantillaBus):
            verificar_alcance(db, user, obj.cooperativa_id)
        elif modelo == Frecuencia:
            bus = db.get(Bus, obj.bus_id)
            if not bus:
                raise HTTPException(422, "Bus no encontrado")
            verificar_alcance(db, user, bus.cooperativa_id)

    def validar_gestor_ruta(user, obj=None):
        if normalize_role(user.rol) == Role.ADMINISTRADOR:
            return
        if normalize_role(user.rol) != Role.USUARIO_COOPERATIVA or not user.cooperativa_id:
            raise HTTPException(403, "Solo una cooperativa puede gestionar sus rutas")
        if obj is not None and obj.cooperativa_id != user.cooperativa_id:
            raise HTTPException(403, "Solo puedes modificar las rutas de tu cooperativa")

    def representar(db, obj):
        datos = serializar(obj)
        if modelo == Ruta:
            datos["paradas"] = [serializar(p) for p in db.scalars(select(Parada).where(Parada.ruta_id == obj.id).order_by(Parada.orden))]
        return datos

    def listar(db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*roles))):
        consulta = select(modelo).order_by(modelo.id)
        if modelo == Ruta and normalize_role(user.rol) != Role.ADMINISTRADOR:
            consulta = consulta.where(rutas_de_cooperativa(user.cooperativa_id))
        objetos = list(db.scalars(consulta))
        if modelo == CiudadCatalogo:
            ciudades = [
                {"id": id_ciudad_base(provincia, ciudad), "nombre": ciudad["nombre"], "provincia_id": provincia["id"],
                 "provincia": provincia["nombre"], "alias": ciudad["alias"], "activo": True, "base": True}
                for provincia in CATALOGO["provincias"] for ciudad in provincia["ciudades"]
            ]
            provincias = {p["id"]: p["nombre"] for p in CATALOGO["provincias"]}
            ciudades.extend({**serializar(c), "provincia": provincias.get(c.provincia_id, c.provincia_id),
                            "base": False} for c in objetos)
            imagenes = set(db.scalars(select(ImagenCiudad.ciudad_id)))
            for ciudad in ciudades:
                ciudad["tiene_imagen"] = str(ciudad["id"]) in imagenes
            return sorted(ciudades, key=lambda c: (normalizar(c["provincia"]), normalizar(c["nombre"])))
        if normalize_role(user.rol) != "admin" and modelo in (GrupoBus, PlantillaBus):
            return [representar(db, o) for o in objetos if o.cooperativa_id == user.cooperativa_id]
        if normalize_role(user.rol) != "admin" and modelo in (Bus, Frecuencia):
            ids = set(db.scalars(select(Bus.id).where(Bus.cooperativa_id == user.cooperativa_id))) if user.cooperativa_id else set()
            objetos = [o for o in objetos if (o.cooperativa_id == user.cooperativa_id if modelo == Bus else o.bus_id in ids)]
        return [representar(db, o) for o in objetos]

    def aplicar(db, user, payload, obj=None):
        datos = payload.model_dump(exclude={"paradas", "bus_ids", "chofer", "ayudante"})
        if modelo == Ruta:
            validar_gestor_ruta(user, obj)
            datos["cooperativa_id"] = obj.cooperativa_id if obj and normalize_role(user.rol) == Role.ADMINISTRADOR else user.cooperativa_id
        if modelo in (Bus, GrupoBus, PlantillaBus) and normalize_role(user.rol) != "admin":
            if datos["cooperativa_id"] is not None:
                verificar_alcance(db, user, datos["cooperativa_id"])
            datos["cooperativa_id"] = user.cooperativa_id
        if modelo == Cooperativa and obj:
            for campo in ("ruc", "razon_social", "representante_legal", "permiso_operacion", "sitio_web"):
                if campo not in payload.model_fields_set:
                    datos.pop(campo)
        if modelo == Bus and obj:
            for campo in ("modelo_id", "grupo_id", "plantilla_id"):
                if campo not in payload.model_fields_set:
                    datos[campo] = getattr(obj, campo)
        if modelo == Bus and "distribucion" not in payload.model_fields_set:
            plantilla = db.get(PlantillaBus, datos["plantilla_id"]) if datos["plantilla_id"] else None
            modelo_bus = db.get(ModeloBus, datos["modelo_id"]) if datos["modelo_id"] else None
            origen = plantilla or modelo_bus
            if obj and (obj.plantilla_id, obj.modelo_id) == (datos["plantilla_id"], datos["modelo_id"]):
                if obj.distribucion:
                    origen = obj
                else:
                    origen = None
            if origen:
                for campo in ("distribucion", "capacidad_asientos", "asientos_vip"):
                    datos[campo] = getattr(origen, campo)
        if modelo == Frecuencia and obj:
            for campo in ("grupo_id", "fecha_inicio"):
                if campo not in payload.model_fields_set:
                    datos[campo] = getattr(obj, campo)
        nuevo = modelo(**datos)
        alcance(db, user, nuevo)
        if obj:
            alcance(db, user, obj)
            if obj.activo and not nuevo.activo:
                proteger_flota_programada(db, modelo, obj.id)
        if modelo in (Bus, GrupoBus, PlantillaBus):
            if not nuevo.cooperativa_id or not db.get(Cooperativa, nuevo.cooperativa_id):
                raise HTTPException(422, "Selecciona una cooperativa válida")
        if modelo in (GrupoBus, PlantillaBus) and obj and obj.cooperativa_id != nuevo.cooperativa_id:
            raise HTTPException(409, "El registro conserva su cooperativa de origen")
        if modelo == CiudadCatalogo:
            if nuevo.provincia_id not in PROVINCIAS:
                raise HTTPException(422, "Selecciona una provincia existente")
            datos["clave"] = nuevo.clave = normalizar(nuevo.nombre)
            if nuevo.clave in CIUDADES_BASE:
                raise HTTPException(409, "La ciudad ya está disponible en el catálogo geográfico")
            if obj and obj.nombre != nuevo.nombre:
                vinculada = db.scalar(select(Ruta.id).where(or_(Ruta.origen == obj.nombre, Ruta.destino == obj.nombre)).limit(1))
                parada = db.scalar(select(Parada.id).where(Parada.ciudad == obj.nombre).limit(1))
                if vinculada or parada:
                    raise HTTPException(409, "La ciudad está vinculada a un itinerario y conserva su nombre")
        if modelo == Bus:
            validar_identificadores_bus(db, nuevo, obj)
            datos["placa"] = nuevo.placa
            if obj and obj.cooperativa_id != nuevo.cooperativa_id and db.scalar(
                select(Frecuencia.id).join(Ruta, Ruta.id == Frecuencia.ruta_id).where(
                    Frecuencia.bus_id == obj.id, Ruta.cooperativa_id.is_not(None),
                    Ruta.cooperativa_id != nuevo.cooperativa_id,
                ).limit(1)
            ):
                raise HTTPException(409, "El bus está vinculado a rutas de su cooperativa de origen")
            if not nuevo.grupo_id and normalize_role(user.rol) != "admin" and (not obj or obj.grupo_id):
                raise HTTPException(422, "Asigna el bus a un grupo de tu cooperativa")
            if nuevo.plantilla_id:
                plantilla_propia = db.get(PlantillaBus, nuevo.plantilla_id)
                if not plantilla_propia or plantilla_propia.cooperativa_id != nuevo.cooperativa_id:
                    raise HTTPException(422, "Selecciona una plantilla de la cooperativa del bus")
                if not plantilla_propia.activo and (not obj or obj.plantilla_id != nuevo.plantilla_id):
                    raise HTTPException(422, "La plantilla está desactivada")
            if nuevo.modelo_id:
                plantilla = db.get(ModeloBus, nuevo.modelo_id)
                if not plantilla or (not plantilla.activo and (not obj or obj.modelo_id != nuevo.modelo_id)):
                    raise HTTPException(422, "El modelo de bus no está disponible")
            if nuevo.grupo_id:
                grupo = db.get(GrupoBus, nuevo.grupo_id)
                if not grupo or grupo.cooperativa_id != nuevo.cooperativa_id:
                    raise HTTPException(422, "El grupo debe pertenecer a la cooperativa del bus")
                if not grupo.activo and (not obj or obj.grupo_id != nuevo.grupo_id):
                    raise HTTPException(422, "El grupo está desactivado")
            if obj and (obj.capacidad_asientos != nuevo.capacidad_asientos or obj.cooperativa_id != nuevo.cooperativa_id
                        or obj.asientos_vip != nuevo.asientos_vip or obj.distribucion != nuevo.distribucion):
                if db.scalar(select(Reserva.id).join(Frecuencia, Frecuencia.id == Reserva.frecuencia_id).where(
                    func.coalesce(Reserva.bus_asignado_id, Frecuencia.bus_id) == obj.id).limit(1)):
                    raise HTTPException(409, "No se puede cambiar capacidad, plantilla o cooperativa de un bus con reservas")
            if obj and obj.grupo_id != nuevo.grupo_id and db.scalar(
                select(Jornada.id).join(Frecuencia).where(Jornada.bus_id == obj.id, Jornada.fecha >= hoy(),
                    Frecuencia.grupo_id.is_not(None)).limit(1)
            ):
                raise HTTPException(409, "Quita primero las asignaciones futuras de este bus")
        if modelo == Frecuencia:
            ruta = db.get(Ruta, nuevo.ruta_id)
            if not ruta:
                raise HTTPException(422, "Ruta no encontrada")
            cooperativa_id = db.get(Bus, nuevo.bus_id).cooperativa_id
            if ruta.cooperativa_id is not None and ruta.cooperativa_id != cooperativa_id:
                raise HTTPException(422, "La ruta y el bus deben pertenecer a la misma cooperativa")
            if not obj or (obj.ruta_id, obj.bus_id) != (nuevo.ruta_id, nuevo.bus_id):
                if not ruta.activo:
                    raise HTTPException(422, "Selecciona una ruta activa")
                if normalize_role(user.rol) != Role.ADMINISTRADOR and not db.scalar(
                    select(Ruta.id).where(Ruta.id == ruta.id, rutas_de_cooperativa(cooperativa_id))
                ):
                    raise HTTPException(422, "Selecciona una ruta de tu cooperativa")
            if not nuevo.grupo_id and normalize_role(user.rol) != "admin" and (not obj or obj.grupo_id):
                raise HTTPException(422, "Asigna un grupo de buses a la frecuencia")
            if nuevo.grupo_id:
                grupo = db.get(GrupoBus, nuevo.grupo_id)
                bus = db.get(Bus, nuevo.bus_id)
                if not grupo or not grupo.activo or bus.grupo_id != grupo.id or bus.cooperativa_id != grupo.cooperativa_id:
                    raise HTTPException(422, "Selecciona un bus de referencia del grupo asignado")
                if not nuevo.fecha_inicio:
                    raise HTTPException(422, "Selecciona la fecha de inicio")
            if obj and any(getattr(obj, c) != datos[c] for c in ("ruta_id", "bus_id", "hora_salida", "precio", "grupo_id", "fecha_inicio")):
                if db.scalar(select(Reserva.id).where(Reserva.frecuencia_id == obj.id).limit(1)):
                    raise HTTPException(409, "La frecuencia tiene reservas; cree otra para cambiar su operación")
                if any(getattr(obj, c) != datos[c] for c in ("ruta_id", "bus_id", "hora_salida", "grupo_id", "fecha_inicio")) and db.scalar(
                    select(Jornada.id).where(Jornada.frecuencia_id == obj.id, Jornada.fecha >= hoy()).limit(1)
                ):
                    raise HTTPException(409, "Retira las asignaciones futuras antes de cambiar la programación")
        if modelo == Ruta:
            actuales = representar(db, obj) if obj else {}
            paradas = [{k: p[k] for k in ("ciudad", "minutos", "proporcion_tarifa")} for p in actuales.get("paradas", [])]
            cambio = not obj or paradas != [p.model_dump() for p in payload.paradas] or any(
                actuales[c] != datos[c] for c in ("origen", "destino", "duracion_estimada_horas"))
            if cambio:
                if obj and db.scalar(select(Frecuencia.id).where(Frecuencia.ruta_id == obj.id).limit(1)):
                    raise HTTPException(409, "El itinerario ya tiene frecuencias; crea otra ruta para modificarlo")
                catalogo = {normalizar(nombre): ciudad["valor"] for provincia in ubicaciones(db)["provincias"]
                    for ciudad in provincia["ciudades"] for nombre in [ciudad["valor"], ciudad["nombre"], *ciudad["alias"]]}
                ciudades = [payload.origen, *[p.ciudad for p in payload.paradas], payload.destino]
                canonicas = [catalogo.get(normalizar(ciudad)) for ciudad in ciudades]
                if None in canonicas:
                    raise HTTPException(422, "El origen, el destino y las paradas deben estar en el catálogo de ciudades")
                if len(set(canonicas)) != len(canonicas):
                    raise HTTPException(422, "El origen, el destino y las paradas deben ser ciudades distintas")
        unidades = []
        if modelo == GrupoBus and payload.bus_ids:
            if not nuevo.activo:
                raise HTTPException(422, "Activa el grupo antes de incorporar buses")
            unidades = list(db.scalars(select(Bus).where(
                Bus.id.in_(payload.bus_ids), Bus.cooperativa_id == nuevo.cooperativa_id,
            ).order_by(Bus.id).with_for_update()))
            if len(unidades) != len(payload.bus_ids):
                raise HTTPException(422, "Selecciona únicamente buses de la cooperativa del grupo")
            if any(not unidad.activo or unidad.grupo_id not in (None, obj.id if obj else None) for unidad in unidades):
                raise HTTPException(409, "Algún bus ya no está disponible. Actualiza la lista y vuelve a seleccionar.")
        if modelo == Bus:
            asignar_tripulacion(db, nuevo, obj, payload, datos)
        if obj is None:
            obj = nuevo
            db.add(obj)
        else:
            for k, v in datos.items():
                setattr(obj, k, v)
        db.flush()
        for unidad in unidades:
            unidad.grupo_id = obj.id
        if modelo == Ruta:
            db.execute(delete(Parada).where(Parada.ruta_id == obj.id))
            for orden, parada in enumerate(payload.paradas, 1):
                db.add(Parada(ruta_id=obj.id, orden=orden, **parada.model_dump()))
        guardar(db)
        db.refresh(obj)
        return representar(db, obj)

    def crear(payload, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*roles))):
        try:
            return aplicar(db, user, payload)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "El registro está duplicado") from None

    def actualizar(item_id: int, payload, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*roles))):
        obj = db.scalar(select(modelo).where(modelo.id == item_id).with_for_update()) if modelo in (Bus, GrupoBus) else db.get(modelo, item_id)
        if not obj:
            raise HTTPException(404, "Registro no encontrado")
        try:
            return aplicar(db, user, payload, obj)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "El registro está duplicado") from None

    def eliminar(item_id: int, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*roles))):
        obj = db.get(modelo, item_id)
        if not obj:
            raise HTTPException(404, "Registro no encontrado")
        if modelo == Ruta:
            validar_gestor_ruta(user, obj)
        alcance(db, user, obj)
        proteger_flota_programada(db, modelo, obj.id)
        # Baja lógica: conserva boletos e historial.
        obj.activo = False
        guardar(db)
        return Response(status_code=204)

    crear.__annotations__["payload"] = esquema
    actualizar.__annotations__["payload"] = esquema
    for endpoint, path, methods, code in [(listar, "", ["GET"], 200), (crear, "", ["POST"], 201), (actualizar, "/{item_id}", ["PUT"], 200), (eliminar, "/{item_id}", ["DELETE"], 204)]:
        if modelo == Cooperativa and endpoint == crear:
            continue
        endpoint.__name__ = f"{endpoint.__name__}_{nombre}"
        router.add_api_route(f"/{nombre}{path}", endpoint, methods=methods, status_code=code)


configurar_catalogo("cooperativas", Cooperativa, CooperativaDatos, (Role.ADMINISTRADOR,))
configurar_catalogo("buses", Bus, BusDatos, GESTORES)
configurar_catalogo("rutas", Ruta, RutaDatos, GESTORES)
configurar_catalogo("frecuencias", Frecuencia, FrecuenciaDatos, GESTORES)
configurar_catalogo("ciudades", CiudadCatalogo, CiudadDatos, (Role.ADMINISTRADOR,))
configurar_catalogo("modelos-bus", ModeloBus, ModeloBusDatos, (Role.ADMINISTRADOR,))
configurar_catalogo("grupos-bus", GrupoBus, GrupoBusDatos, GESTORES)
configurar_catalogo("plantillas-bus", PlantillaBus, PlantillaBusDatos, GESTORES)


@router.get("/cooperativas/{item_id}/ficha")
def ficha_cooperativa(
    item_id: int, db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.ADMINISTRADOR)),
):
    cooperativa = db.get(Cooperativa, item_id)
    if not cooperativa:
        raise HTTPException(404, "Cooperativa no encontrada")
    administradores = [
        {"nombre": cuenta.nombre, "correo": cuenta.correo, "activo": cuenta.activo}
        for cuenta in db.scalars(select(Usuario).where(Usuario.cooperativa_id == item_id).order_by(Usuario.nombre))
        if normalize_role(cuenta.rol) == Role.USUARIO_COOPERATIVA.value
    ]
    buses = select(Bus.id).where(Bus.cooperativa_id == item_id, Bus.activo.is_(True))
    return {
        **serializar(cooperativa), "administradores": administradores,
        "buses_activos": db.scalar(select(func.count()).select_from(buses.subquery())),
        "frecuencias_activas": db.scalar(select(func.count(Frecuencia.id)).where(
            Frecuencia.bus_id.in_(buses), Frecuencia.activo.is_(True))),
    }


@router.post("/cooperativas", status_code=201)
def crear_cooperativa(
    payload: CooperativaAlta,
    response: Response,
    db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.ADMINISTRADOR)),
):
    administrador = payload.administrador
    cooperativa = Cooperativa(**payload.model_dump(exclude={"administrador"}))
    clave = administrador.password if administrador else secrets.token_urlsafe(24)
    clave_hash = password_hash.hash(clave)
    try:
        db.add(cooperativa)
        db.flush()
        slug = re.sub(r"[^a-z0-9]+", "-", normalizar(cooperativa.nombre)).strip("-")[:45].rstrip("-") or "cooperativa"
        correo = administrador.correo.lower() if administrador else f"admin.{slug}-{cooperativa.id}-{secrets.token_hex(4)}@cooperativas.invalid"
        db.add(Usuario(
            nombre=administrador.nombre if administrador else f"Admin · {cooperativa.nombre}"[:100],
            correo=correo,
            cedula=administrador.cedula if administrador else None,
            password_hash=clave_hash,
            rol=Role.USUARIO_COOPERATIVA.value,
            cooperativa_id=cooperativa.id,
        ))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ya existe una cooperativa con ese nombre o RUC, o un usuario con ese correo o cédula") from None
    datos = serializar(cooperativa)
    if administrador is None:
        response.headers["Cache-Control"] = "no-store"
        datos["credenciales"] = {"correo": correo, "password": clave}
    return datos


def cooperativa_del_usuario(db, user):
    cooperativa = db.get(Cooperativa, user.cooperativa_id) if user.cooperativa_id else None
    if not cooperativa:
        raise HTTPException(404, "Tu cuenta no tiene una cooperativa asignada")
    return cooperativa


oficinistas_admin = [Depends(require_roles(Role.ADMINISTRADOR))]


def ficha_oficinista(cuenta):
    return {campo: getattr(cuenta, campo) for campo in ("id", "nombre", "correo", "activo")}


@router.get("/oficinistas", dependencies=oficinistas_admin)
def listar_oficinistas(db: Session = Depends(get_db)):
    consulta = select(Usuario).where(Usuario.rol == Role.OFICINISTA).order_by(Usuario.nombre, Usuario.id)
    return [ficha_oficinista(usuario) for usuario in db.scalars(consulta)]


def guardar_oficinista(db, cuenta, datos):
    cuenta.nombre = datos.nombre
    cuenta.correo = datos.correo.lower()
    cuenta.activo = datos.activo
    if datos.password is not None:
        cuenta.password_hash = password_hash.hash(datos.password)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ese correo ya está registrado.") from None
    return ficha_oficinista(cuenta)


@router.post("/oficinistas", status_code=201, dependencies=oficinistas_admin)
def crear_oficinista(payload: OficinistaDatos, db: Session = Depends(get_db)):
    if payload.password is None:
        raise HTTPException(422, "Ingresa la contraseña inicial del oficinista.")
    cuenta = Usuario(rol=Role.OFICINISTA.value)
    db.add(cuenta)
    return guardar_oficinista(db, cuenta, payload)


def obtener_oficinista(db, item_id):
    cuenta = db.scalar(select(Usuario).where(Usuario.id == item_id, Usuario.rol == Role.OFICINISTA).with_for_update())
    if not cuenta:
        raise HTTPException(404, "Cuenta de oficinista no encontrada.")
    return cuenta


@router.put("/oficinistas/{item_id}", dependencies=oficinistas_admin)
def editar_oficinista(item_id: int, payload: OficinistaDatos, db: Session = Depends(get_db)):
    return guardar_oficinista(db, obtener_oficinista(db, item_id), payload)


@router.delete("/oficinistas/{item_id}", status_code=204, dependencies=oficinistas_admin)
def desactivar_oficinista(item_id: int, db: Session = Depends(get_db)):
    obtener_oficinista(db, item_id).activo = False
    db.commit()
    return Response(status_code=204)


@router.get("/mi-cooperativa")
def leer_mi_cooperativa(
    db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.USUARIO_COOPERATIVA)),
):
    return serializar(cooperativa_del_usuario(db, user))


@router.put("/mi-cooperativa")
def editar_mi_cooperativa(
    payload: CooperativaPerfil,
    db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.USUARIO_COOPERATIVA)),
):
    cooperativa = cooperativa_del_usuario(db, user)
    for campo, valor in payload.model_dump(exclude_unset=True).items():
        setattr(cooperativa, campo, valor)
    guardar(db)
    return serializar(cooperativa)


@router.get("/jornadas")
def listar_jornadas(fecha: date, dias: int = Query(1, ge=1, le=14), db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES))):
    query = select(Jornada).join(Bus, Bus.id == Jornada.bus_id).where(
        Jornada.fecha >= fecha, Jornada.fecha <= fecha + timedelta(days=dias - 1)
    ).order_by(Jornada.fecha, Jornada.id)
    if normalize_role(user.rol) != "admin":
        query = query.where(Bus.cooperativa_id == (user.cooperativa_id or -1))
    registros = [serializar(j) for j in db.scalars(query)]
    if dias > 1:
        grupos = select(GrupoBus.id).where(GrupoBus.activo.is_(True))
        if normalize_role(user.rol) != "admin":
            grupos = grupos.where(GrupoBus.cooperativa_id == user.cooperativa_id)
        for grupo_id in db.scalars(grupos):
            for i in range(dias):
                dia = fecha + timedelta(days=i)
                if dia >= hoy():
                    registros.extend({"id": None, "fecha": dia, "bus_id": b, "frecuencia_id": f, "automatica": True}
                                     for f, b in jornadas_automaticas(db, grupo_id, dia))
    return registros


def verificar_tripulante(db, usuario_id, bus, frecuencia_id, rol):
    if usuario_id is None:
        return
    persona = db.get(Usuario, usuario_id)
    if (not frecuencia_id or not persona or not persona.activo
            or normalize_role(persona.rol) != rol
            or persona.cooperativa_id != bus.cooperativa_id):
        raise HTTPException(422, f"Seleccione un {rol} activo de la cooperativa del bus y una salida")


@router.patch("/jornadas/{item_id}/chofer")
@router.patch("/jornadas/{item_id}/tripulacion")
def asignar_tripulacion_jornada(item_id: int, payload: TripulacionJornadaDatos, db: Session = Depends(get_db),
                        user: Usuario = Depends(require_roles(*GESTORES))):
    jornada = db.scalar(select(Jornada).where(Jornada.id == item_id).with_for_update())
    if not jornada:
        raise HTTPException(404, "Jornada no encontrada")
    if jornada.fecha < hoy():
        raise HTTPException(409, "No se puede modificar una jornada pasada")
    bus = db.get(Bus, jornada.bus_id)
    verificar_alcance(db, user, bus.cooperativa_id)
    cambios = payload.model_dump(exclude_unset=True)
    for campo, rol in (("chofer_id", Role.CHOFER), ("ayudante_id", Role.AYUDANTE)):
        if campo in cambios:
            verificar_tripulante(db, cambios[campo], bus, jornada.frecuencia_id, rol)
            setattr(jornada, campo, cambios[campo])
    guardar(db)
    return serializar(jornada)


@router.post("/jornadas", status_code=201)
def crear_jornada(payload: JornadaDatos, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES))):
    if payload.frecuencia_id:
        frecuencia = db.get(Frecuencia, payload.frecuencia_id)
        if frecuencia and frecuencia.grupo_id:
            return guardar_jornada(payload, db, user)
    if payload.fecha < hoy():
        raise HTTPException(422, "No se puede planificar en el pasado")
    bus = db.scalar(select(Bus).where(Bus.id == payload.bus_id).with_for_update())
    if not bus or not bus.activo:
        raise HTTPException(422, "Bus no disponible")
    verificar_alcance(db, user, bus.cooperativa_id)
    jornadas = select(Jornada.id).where(Jornada.bus_id == bus.id, Jornada.fecha == payload.fecha)
    if payload.frecuencia_id is not None:
        jornadas = jornadas.where(Jornada.frecuencia_id.is_(None))
    if db.scalar(jornadas.limit(1)) is not None:
        raise HTTPException(409, "Un día de parada no puede coincidir con una salida del mismo bus")
    if payload.frecuencia_id:
        f = db.get(Frecuencia, payload.frecuencia_id)
        if not f or not f.activo or f.bus_id != bus.id:
            raise HTTPException(422, "Seleccione una frecuencia activa asignada a este bus")
    if db.scalar(select(Reserva.id).join(Frecuencia, Frecuencia.id == Reserva.frecuencia_id).where(Frecuencia.bus_id == bus.id, Reserva.fecha_viaje == payload.fecha, Reserva.estado.notin_(["CANCELADA", "EXPIRADA"]), Reserva.frecuencia_id != (payload.frecuencia_id or -1)).limit(1)):
        raise HTTPException(409, "La planificación dejaría reservas existentes sin salida")
    verificar_tripulante(db, payload.chofer_id, bus, payload.frecuencia_id, Role.CHOFER)
    verificar_tripulante(db, payload.ayudante_id, bus, payload.frecuencia_id, Role.AYUDANTE)
    j = Jornada(**payload.model_dump())
    db.add(j)
    guardar(db)
    db.refresh(j)
    return serializar(j)


@router.put("/jornadas/asignacion")
def asignar_jornada(payload: JornadaDatos, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES))):
    if not payload.frecuencia_id:
        raise HTTPException(422, "Selecciona una frecuencia para la celda")
    return guardar_jornada(payload, db, user, reemplazar=True)


@router.post("/jornadas/rotacion")
def planificar_rotacion(
    grupo_id: int = Query(gt=0), fecha: date = Query(), dias: int = Query(7, ge=1, le=14),
    db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES)),
):
    grupo = db.get(GrupoBus, grupo_id)
    if not grupo or not grupo.activo:
        raise HTTPException(422, "Selecciona un grupo activo.")
    verificar_alcance(db, user, grupo.cooperativa_id)
    unidades = list(db.scalars(select(Bus).where(
        Bus.grupo_id == grupo_id, Bus.cooperativa_id == grupo.cooperativa_id, Bus.activo.is_(True),
    ).order_by(Bus.numero_disco, Bus.id)))
    frecuencias = list(db.scalars(select(Frecuencia).where(
        Frecuencia.grupo_id == grupo_id, Frecuencia.activo.is_(True),
    ).order_by(Frecuencia.hora_salida, Frecuencia.id)))
    pares = frecuencias_en_orden(db, grupo_id)
    if any(vuelta is None for _, vuelta in pares):
        raise HTTPException(422, "Configura el regreso de cada ruta antes de generar la rotación de ida y vuelta.")
    if any(vuelta for _, vuelta in pares):
        orden_plan = {f.id: i for i, f in enumerate(f for par in pares for f in par if f)}
        frecuencias.sort(key=lambda f: orden_plan.get(f.id, len(orden_plan)))
    if not frecuencias or len(unidades) < len(frecuencias):
        raise HTTPException(422, "Necesitas un bus activo por cada fila de salida del grupo.")
    if fecha < hoy() or any(f.fecha_inicio and f.fecha_inicio > fecha for f in frecuencias):
        raise HTTPException(422, "Elige una fecha desde la que todas las frecuencias estén habilitadas.")

    filas = [f.id for f in frecuencias] + [None] * (len(unidades) - len(frecuencias))
    ids_unidades = [b.id for b in unidades]

    def orden_del_dia(dia):
        registros = list(db.scalars(select(Jornada).where(
            Jornada.fecha == dia, Jornada.bus_id.in_(ids_unidades),
        ).order_by(Jornada.id)))
        salidas = {j.frecuencia_id: j.bus_id for j in registros if j.frecuencia_id}
        paradas = [j.bus_id for j in registros if j.frecuencia_id is None]
        return [salidas.get(f.id) for f in frecuencias] + (paradas + [None] * len(filas))[:len(filas) - len(frecuencias)]

    orden = orden_del_dia(fecha)
    if not any(orden):
        anterior = orden_del_dia(fecha - timedelta(days=1))
        if None not in anterior and len(set(anterior)) == len(filas):
            orden = anterior[-1:] + anterior[:-1]
    usados = [b for b in orden if b is not None]
    if len(set(usados)) != len(usados):
        raise HTTPException(409, "La rotación requiere que cada bus ocupe una sola fila por día.")
    restantes = iter(b for b in ids_unidades if b not in usados)
    orden = [next(restantes) if b is None else b for b in orden]
    try:
        for dia in range(dias):
            fecha_jornada = fecha + timedelta(days=dia)
            comienzo = (-dia) % len(orden)
            rotados = orden[comienzo:] + orden[:comienzo]
            paradas_existentes = [b for b in orden_del_dia(fecha_jornada)[len(frecuencias):] if b is not None]
            if paradas_existentes != rotados[len(frecuencias):len(frecuencias) + len(paradas_existentes)]:
                raise HTTPException(409, f"El orden de las paradas del {fecha_jornada} ya está asignado.")
            for fila, frecuencia_id in enumerate(filas):
                bus_id = rotados[fila]
                existentes = list(db.scalars(select(Jornada).where(
                    Jornada.fecha == fecha_jornada,
                    or_(Jornada.bus_id == bus_id,
                        Jornada.frecuencia_id == frecuencia_id if frecuencia_id else False),
                )))
                if len(existentes) == 1 and (existentes[0].frecuencia_id, existentes[0].bus_id) == (frecuencia_id, bus_id):
                    continue
                if existentes:
                    raise HTTPException(409, f"La rotación entra en conflicto con una jornada del {fecha_jornada}.")
                guardar_jornada(JornadaDatos(fecha=fecha_jornada, frecuencia_id=frecuencia_id, bus_id=bus_id),
                                db, user, confirmar=False)
        guardar(db)
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "La planificación cambió mientras se guardaba. Actualiza la hoja.") from None
    return {"dias": dias}


def guardar_jornada(payload, db, user, reemplazar=False, confirmar=True):
    if payload.fecha < hoy():
        raise HTTPException(422, "No se puede planificar en el pasado")
    f = None
    if payload.frecuencia_id:
        f = db.scalar(select(Frecuencia).where(Frecuencia.id == payload.frecuencia_id).with_for_update())
        if not f or not f.activo:
            raise HTTPException(422, "Selecciona una frecuencia activa")
        referencia = db.get(Bus, f.bus_id)
        verificar_alcance(db, user, referencia.cooperativa_id)
    bus = db.scalar(select(Bus).where(Bus.id == payload.bus_id).with_for_update())
    if not bus or not bus.activo:
        raise HTTPException(422, "Bus no disponible")
    verificar_alcance(db, user, bus.cooperativa_id)
    verificar_tripulante(db, payload.chofer_id, bus, payload.frecuencia_id, Role.CHOFER)
    verificar_tripulante(db, payload.ayudante_id, bus, payload.frecuencia_id, Role.AYUDANTE)
    if f and referencia.cooperativa_id != bus.cooperativa_id:
        raise HTTPException(422, "La frecuencia y el bus deben pertenecer a la misma cooperativa")
    if f and f.fecha_inicio and payload.fecha < f.fecha_inicio:
        raise HTTPException(422, "La fecha es anterior al inicio de la frecuencia")
    if f and f.grupo_id:
        grupo = db.get(GrupoBus, f.grupo_id)
        if bus.grupo_id != f.grupo_id or not grupo or not grupo.activo:
            raise HTTPException(422, "Selecciona un bus de un grupo activo de esta frecuencia")
        for ida, vuelta in frecuencias_en_orden(db, f.grupo_id):
            if not vuelta:
                continue
            if vuelta.id == f.id:
                previo = payload.fecha - timedelta(days=1)
                unidad = db.scalar(select(Jornada.bus_id).where(Jornada.frecuencia_id == ida.id, Jornada.fecha == previo))
                if unidad is None:
                    unidad = dict(jornadas_automaticas(db, f.grupo_id, previo)).get(ida.id)
                if unidad is not None and unidad != bus.id:
                    raise HTTPException(409, "La vuelta debe usar el mismo bus que hizo la ida el día anterior.")
            elif ida.id == f.id:
                siguiente = payload.fecha + timedelta(days=1)
                unidad = db.scalar(select(Jornada.bus_id).where(Jornada.frecuencia_id == vuelta.id, Jornada.fecha == siguiente))
                if unidad is not None and unidad != bus.id:
                    raise HTTPException(409, "El regreso del día siguiente ya está asignado a otro bus.")
    elif f and f.bus_id != bus.id:
        raise HTTPException(422, "Selecciona el bus de referencia de la frecuencia")

    actual = db.scalar(select(Jornada).where(
        Jornada.frecuencia_id == f.id, Jornada.fecha == payload.fecha).with_for_update()) if f else None
    if actual and not reemplazar:
        raise HTTPException(409, "La frecuencia ya tiene un bus para esta fecha")
    if actual and actual.bus_id == bus.id:
        return serializar(actual)
    if f and db.scalar(select(Reserva.id).where(
        Reserva.frecuencia_id == f.id, Reserva.fecha_viaje == payload.fecha, ocupa_asiento()).limit(1).with_for_update()):
        raise HTTPException(409, "La salida ya tiene reservas y no puede cambiar de bus")

    jornadas = list(db.scalars(select(Jornada).where(
        Jornada.bus_id == bus.id,
        Jornada.fecha.between(payload.fecha - timedelta(days=2), payload.fecha + timedelta(days=2)),
    ).with_for_update()))
    if any(j.fecha == payload.fecha and (not f or not f.grupo_id or j.frecuencia_id is None) for j in jornadas):
        raise HTTPException(409, "El bus ya tiene una jornada incompatible para ese día")
    if not f or f.grupo_id:
        inicio = datetime.combine(payload.fecha, f.hora_salida if f else datetime.min.time())
        fin = inicio + (timedelta(hours=db.get(Ruta, f.ruta_id).duracion_estimada_horas) if f else timedelta(days=1))
        for jornada in jornadas:
            if jornada.frecuencia_id:
                otra = db.get(Frecuencia, jornada.frecuencia_id)
                desde = datetime.combine(jornada.fecha, otra.hora_salida)
                hasta = desde + timedelta(hours=db.get(Ruta, otra.ruta_id).duracion_estimada_horas)
            else:
                desde = datetime.combine(jornada.fecha, datetime.min.time())
                hasta = desde + timedelta(days=1)
            if inicio < hasta and desde < fin:
                raise HTTPException(409, "El bus está ocupado durante parte de ese recorrido")
    if db.scalar(select(Reserva.id).join(Frecuencia, Frecuencia.id == Reserva.frecuencia_id).where(
        func.coalesce(Reserva.bus_asignado_id, Frecuencia.bus_id) == bus.id, Reserva.fecha_viaje == payload.fecha,
        ocupa_asiento(), Frecuencia.grupo_id.is_(None), Reserva.frecuencia_id != (payload.frecuencia_id or -1)).limit(1)):
        raise HTTPException(409, "La planificación dejaría reservas existentes sin salida")
    if actual:
        actual.bus_id = bus.id
    else:
        actual = Jornada(**payload.model_dump())
        db.add(actual)
    if confirmar:
        guardar(db)
    else:
        db.flush()
    return serializar(actual)


@router.post('/frecuencias/{item_id}/regreso', status_code=201)
def configurar_regreso(item_id: int, payload: RegresoFrecuenciaDatos, db: Session = Depends(get_db),
                       user: Usuario = Depends(require_roles(*GESTORES))):
    ida = db.scalar(select(Frecuencia).where(Frecuencia.id == item_id).with_for_update())
    if not ida or not ida.activo or not ida.grupo_id:
        raise HTTPException(422, 'Selecciona una frecuencia activa con un grupo de buses.')
    grupo = db.scalar(select(GrupoBus).where(GrupoBus.id == ida.grupo_id).with_for_update())
    verificar_alcance(db, user, grupo.cooperativa_id)
    if not grupo.activo:
        raise HTTPException(422, 'El grupo está desactivado.')
    pares = frecuencias_en_orden(db, grupo.id)
    if not any(f.id == ida.id and regreso is None for f, regreso in pares):
        raise HTTPException(409, 'Esta frecuencia ya forma parte de un recorrido de ida y vuelta.')
    ruta = db.get(Ruta, ida.ruta_id)
    referencia = db.get(Bus, ida.bus_id)
    if not referencia or referencia.grupo_id != grupo.id or referencia.cooperativa_id != grupo.cooperativa_id:
        raise HTTPException(422, 'El bus de referencia debe pertenecer al grupo de la frecuencia.')
    salida = datetime.combine(hoy(), ida.hora_salida)
    regreso = datetime.combine(hoy() + timedelta(days=1), payload.hora_salida)
    if salida + timedelta(hours=ruta.duracion_estimada_horas) > regreso:
        raise HTTPException(422, 'El recorrido de ida no termina antes del regreso del día siguiente.')
    paradas = list(db.scalars(select(Parada).where(Parada.ruta_id == ruta.id).order_by(Parada.orden)))
    espejos = [(p.ciudad, round(ruta.duracion_estimada_horas * 60 - p.minutos), 1 - p.proporcion_tarifa)
               for p in reversed(paradas)]
    inversa = None
    for candidata in db.scalars(select(Ruta).where(Ruta.origen == ruta.destino, Ruta.destino == ruta.origen,
            Ruta.duracion_estimada_horas == ruta.duracion_estimada_horas,
            Ruta.cooperativa_id == grupo.cooperativa_id, Ruta.activo.is_(True))):
        puntos = list(db.scalars(select(Parada).where(Parada.ruta_id == candidata.id).order_by(Parada.orden)))
        if [(p.ciudad, p.minutos, round(p.proporcion_tarifa, 6)) for p in puntos] == [(c,m,round(t,6)) for c,m,t in espejos]:
            inversa = candidata
            break
    if inversa is None:
        inversa = Ruta(origen=ruta.destino, destino=ruta.origen, cooperativa_id=grupo.cooperativa_id,
                       duracion_estimada_horas=ruta.duracion_estimada_horas)
        db.add(inversa)
        db.flush()
        for i, (ciudad, minutos, proporcion) in enumerate(espejos, 1):
            db.add(Parada(ruta_id=inversa.id, orden=i, ciudad=ciudad, minutos=minutos, proporcion_tarifa=proporcion))
    vuelta = Frecuencia(ruta_id=inversa.id, grupo_id=grupo.id, bus_id=ida.bus_id,
                        hora_salida=payload.hora_salida, precio=payload.precio, activo=True,
                        fecha_inicio=ida.fecha_inicio or hoy(), resolucion_ant=payload.resolucion_ant)
    db.add(vuelta)
    guardar(db)
    db.refresh(vuelta)
    return serializar(vuelta)


@router.post('/jornadas/reemplazo')
def reemplazar_ida_vuelta(payload: ReemplazoJornadaDatos, db: Session = Depends(get_db),
                          user: Usuario = Depends(require_roles(*GESTORES))):
    seleccionada = db.get(Frecuencia, payload.frecuencia_id)
    if not seleccionada or not seleccionada.grupo_id or not seleccionada.activo:
        raise HTTPException(422, 'La sustitución requiere una frecuencia activa con grupo e ida y vuelta.')
    grupo = db.scalar(select(GrupoBus).where(GrupoBus.id == seleccionada.grupo_id).with_for_update())
    verificar_alcance(db, user, grupo.cooperativa_id)
    if not grupo.activo:
        raise HTTPException(422, 'El grupo está desactivado.')
    try:
        # Las reservas bloquean su frecuencia: usar el mismo bloqueo al sustituir.
        list(db.scalars(select(Frecuencia).where(Frecuencia.grupo_id == grupo.id)
                        .order_by(Frecuencia.id).with_for_update()))
    except OperationalError:
        db.rollback()
        raise HTTPException(409, 'La planificación está cambiando. Actualiza la hoja y reintenta.') from None
    par = next(((ida, vuelta) for ida, vuelta in frecuencias_en_orden(db, grupo.id)
                if vuelta and seleccionada.id in (ida.id, vuelta.id)), None)
    if par is None:
        raise HTTPException(422, 'Configura primero el regreso de esta frecuencia.')
    ida, vuelta = par
    fecha_ida = payload.fecha if seleccionada.id == ida.id else payload.fecha - timedelta(days=1)
    if fecha_ida < hoy():
        raise HTTPException(409, 'La ida ya ocurrió; no se puede sustituir retroactivamente el recorrido completo.')
    dias = [(ida, fecha_ida), (vuelta, fecha_ida + timedelta(days=1))]
    buses = list(db.scalars(select(Bus).where(Bus.id.in_([payload.bus_id, payload.esperado_bus_id])).order_by(Bus.id).with_for_update()))
    nuevo = next((b for b in buses if b.id == payload.bus_id), None)
    if not nuevo or not nuevo.activo or nuevo.cooperativa_id != grupo.cooperativa_id or nuevo.grupo_id != grupo.id:
        raise HTTPException(422, 'El reemplazo debe ser un bus activo del mismo grupo y cooperativa.')
    if payload.bus_id == payload.esperado_bus_id:
        raise HTTPException(422, 'Selecciona un bus en parada diferente al asignado.')

    def asignado(frecuencia, dia):
        actual = db.scalar(select(Jornada.bus_id).where(Jornada.frecuencia_id == frecuencia.id, Jornada.fecha == dia))
        if actual is None:
            actual = dict(jornadas_automaticas(db, grupo.id, dia)).get(frecuencia.id)
        return actual

    for frecuencia, dia in dias:
        if asignado(frecuencia, dia) != payload.esperado_bus_id:
            raise HTTPException(409, 'La ida o el regreso cambiaron. Actualiza la hoja antes de reemplazar.')
    if len(buses) != 2:
        raise HTTPException(409, 'Una de las unidades ya no está disponible.')
    ids_buses = list(db.scalars(select(Bus.id).where(Bus.grupo_id == grupo.id, Bus.activo.is_(True))))
    permuta = {payload.esperado_bus_id: nuevo.id, nuevo.id: payload.esperado_bus_id}

    def columna(dia):
        registros = list(db.scalars(select(Jornada).where(Jornada.fecha == dia,
            Jornada.bus_id.in_(ids_buses)).order_by(Jornada.id).with_for_update()))
        automaticas = jornadas_automaticas(db, grupo.id, dia)
        return registros, automaticas

    planes = {dia: columna(dia) for _, dia in dias}
    for _, dia in dias:
        registros, automaticas = planes[dia]
        posiciones = [(j.frecuencia_id, j.bus_id) for j in registros] + automaticas
        for unidad in permuta:
            if sum(bid == unidad for _, bid in posiciones) != 1:
                raise HTTPException(409, 'Una unidad no tiene una única posición en la hoja; revisa sus salidas y paradas.')
    retornos = {regreso.id for _, regreso in frecuencias_en_orden(db, grupo.id) if regreso}
    registros, automaticas = planes[fecha_ida]
    if any(fid in retornos and bid == nuevo.id for fid, bid in
           [(j.frecuencia_id, j.bus_id) for j in registros] + automaticas):
        raise HTTPException(409, 'El bus está cumpliendo el regreso de una ida anterior. Realiza el intercambio desde el inicio de su siguiente circuito.')
    if not any(fid is None and bid == nuevo.id for fid, bid in
               [(j.frecuencia_id, j.bus_id) for j in registros] + automaticas):
        raise HTTPException(409, 'Solo un bus en parada en la fecha de ida puede reemplazar a una unidad en funcionamiento.')
    futuras = list(db.scalars(select(Jornada).where(
        Jornada.bus_id.in_(list(permuta)), Jornada.fecha > fecha_ida + timedelta(days=1),
    ).order_by(Jornada.fecha, Jornada.id).with_for_update()))
    for j in futuras:
        if j.frecuencia_id and db.get(Frecuencia, j.frecuencia_id).grupo_id != grupo.id:
            raise HTTPException(409, 'Un vehículo tiene otra planificación fuera del circuito; no se puede alterar su continuidad.')
    cambios = reservas_del_intercambio(db, grupo.id, fecha_ida, buses, asignado)
    # Fijar también las columnas con reservas fuera del intervalo visible. Así su
    # bus, el manifiesto y el cálculo automático siguen la misma permutación.
    for reserva, _ in cambios:
        if reserva.fecha_viaje not in planes:
            planes[reserva.fecha_viaje] = columna(reserva.fecha_viaje)
    try:
        for dia, (registros, automaticas) in sorted(planes.items()):
            ocupados = {j.bus_id for j in registros}
            for fid, bid in automaticas:
                if bid not in ocupados:
                    registro = Jornada(fecha=dia, bus_id=bid, frecuencia_id=fid)
                    db.add(registro)
                    registros.append(registro)
                    ocupados.add(bid)
        db.flush()
        afectadas = list(db.scalars(select(Jornada).where(
            Jornada.bus_id.in_(list(permuta)), Jornada.fecha >= fecha_ida,
        ).order_by(Jornada.fecha, Jornada.id).with_for_update()))
        for j in afectadas:
            j.bus_id = permuta[j.bus_id]
            j.chofer_id = j.ayudante_id = None
        for reserva, unidad in cambios:
            reserva.bus_asignado_id = unidad.id
            notificar(db, reserva.usuario_id,
                f'Reserva #{reserva.id}: bus actualizado a {unidad.numero_disco}. Conserva tu asiento {reserva.asiento}, recorrido, importe y código de boleto.')
        guardar(db)
    except (HTTPException, IntegrityError, OperationalError) as error:
        db.rollback()
        if isinstance(error, (IntegrityError, OperationalError)):
            raise HTTPException(409, 'La planificación cambió durante el reemplazo. No se modificó el recorrido.') from None
        raise
    resultado = [next(j for j in planes[dia][0] if j.frecuencia_id == frecuencia.id) for frecuencia, dia in dias]
    return {'ida': serializar(resultado[0]), 'vuelta': serializar(resultado[1]),
            'bus_en_parada': payload.esperado_bus_id if any(j.bus_id == payload.esperado_bus_id and j.frecuencia_id is None for j in planes[fecha_ida][0]) else None,
            'reservas_actualizadas': len(cambios)}

@router.post('/jornadas/paradas', status_code=201)
def registrar_paradas(payload: ParadasJornadaDatos, db: Session = Depends(get_db),
                     user: Usuario = Depends(require_roles(*GESTORES))):
    bus = db.get(Bus, payload.bus_id)
    if not bus or not bus.activo:
        raise HTTPException(422, 'Selecciona un vehículo activo.')
    verificar_alcance(db, user, bus.cooperativa_id)
    if bus.grupo_id:
        db.scalar(select(GrupoBus).where(GrupoBus.id == bus.grupo_id).with_for_update())
    db.scalar(select(Bus).where(Bus.id == bus.id).with_for_update())
    if payload.fecha < hoy():
        raise HTTPException(422, 'No se pueden añadir paradas en el pasado.')
    try:
        for delta in range(payload.dias):
            dia = payload.fecha + timedelta(days=delta)
            existente = db.scalar(select(Jornada).where(Jornada.bus_id == bus.id, Jornada.fecha == dia,
                                                        Jornada.frecuencia_id.is_(None)))
            if not existente:
                guardar_jornada(JornadaDatos(fecha=dia, bus_id=bus.id), db, user, confirmar=False)
        guardar(db)
    except HTTPException:
        db.rollback()
        raise
    return {'dias': payload.dias}


@router.delete("/jornadas/{item_id}", status_code=204)
def eliminar_jornada(item_id: int, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*GESTORES))):
    j = db.get(Jornada, item_id)
    if not j:
        raise HTTPException(404, "Jornada no encontrada")
    verificar_alcance(db, user, db.get(Bus, j.bus_id).cooperativa_id)
    if j.fecha < hoy():
        raise HTTPException(409, "No se puede eliminar una jornada pasada")
    if j.frecuencia_id:
        f = db.scalar(select(Frecuencia).where(Frecuencia.id == j.frecuencia_id).with_for_update())
        if f.grupo_id and db.scalar(select(Reserva.id).where(
            Reserva.frecuencia_id == f.id, Reserva.fecha_viaje == j.fecha, ocupa_asiento()).limit(1)
        ):
            raise HTTPException(409, "La salida tiene reservas y debe conservar su asignación")
    db.delete(j)
    guardar(db)
    return Response(status_code=204)


@router.get("/configuracion")
def leer_configuracion(db: Session = Depends(get_db)):
    obj = db.get(Configuracion, 1)
    if obj:
        return {k: v for k, v in serializar(obj).items() if k not in {"precio_promocion_diaria", "instrucciones_promocion"}}
    return dict(id=1, nombre="Pasajes EC", logo_url=None, color_principal="#146d83", soporte="", redes_sociales="", aviso_operativo="", descripcion_servicio="Una mejor forma de planificar tus viajes por Ecuador.", titulo_inicio="Viaja en bus por Ecuador", subtitulo_inicio="Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital.")


@router.put("/configuracion")
def editar_configuracion(payload: ConfiguracionDatos, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(Role.ADMINISTRADOR))):
    obj = db.get(Configuracion, 1)
    if not obj:
        obj = Configuracion(id=1)
        db.add(obj)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    guardar(db)
    return leer_configuracion(db)


@router.get("/notificaciones")
def listar_notificaciones(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return [serializar(n) for n in db.scalars(select(Notificacion).where(Notificacion.usuario_id == user.id).order_by(Notificacion.id.desc()).limit(100))]


@router.patch("/notificaciones/{item_id}/leer", status_code=204)
def leer_notificacion(item_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    n = db.get(Notificacion, item_id)
    if not n or n.usuario_id != user.id:
        raise HTTPException(404, "Notificación no encontrada")
    n.leida = True
    guardar(db)
    return Response(status_code=204)
