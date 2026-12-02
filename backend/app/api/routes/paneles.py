"""Consultas operativas y venta presencial transaccional por rol."""
import hashlib
import json
import secrets
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from pydantic import Field, ConfigDict, field_validator, BaseModel
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.roles import Role, normalize_role
from app.db.database import get_db
from app.models.core_models import (Usuario, Cooperativa, Bus, Ruta, Frecuencia, Jornada,
    Reserva, Pago, PagoEstadoHistorial, Boleto, Abordaje, VentaPresencial, CorreoBoleto,
    GrupoBus, PlantillaBus, ModeloBus)
from app.schemas.reservas import ReservaCreate
from app.services.operacion import hoy, tramo, puntos_ruta, bus_disponible, cedula_valida, sincronizar_ocupacion, notificar, liberar_plazos_vencidos, ocupa_asiento, frecuencias_en_orden, asignacion_tripulante, rutas_de_cooperativa
from app.services.correo_boletos import direccion_correo, encolar_boleto
from app.services.tarifas import calcular_pasajero, TipoPasajero

router = APIRouter(tags=["paneles"])
INTERNOS = (Role.ADMINISTRADOR, Role.USUARIO_COOPERATIVA, Role.OFICINISTA, Role.CHOFER, Role.AYUDANTE)


def buses_visibles(db, user):
    query = select(Bus)
    rol = normalize_role(user.rol)
    if rol in {'cooperativa', 'chofer', 'ayudante'}:
        query = query.where(Bus.cooperativa_id == (user.cooperativa_id or -1))
    if rol in {'chofer', 'ayudante'}:
        asignado = Bus.chofer_id if rol == 'chofer' else Bus.ayudante_id
        query = query.where((asignado == user.id) | asignado.is_(None))
    return list(db.scalars(query))


@router.get('/panel/opciones')
def opciones_panel(db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*INTERNOS))):
    buses = buses_visibles(db, user)
    ids = [b.id for b in buses]
    coops = {b.cooperativa_id for b in buses}
    if user.cooperativa_id:
        coops.add(user.cooperativa_id)
    todas = normalize_role(user.rol) in {'admin', 'oficinista'}
    gestor = normalize_role(user.rol) in {Role.ADMINISTRADOR, Role.USUARIO_COOPERATIVA}
    frecuencias = list(db.scalars(select(Frecuencia).where(Frecuencia.bus_id.in_(ids))))
    circuitos = []
    if gestor:
        for grupo_id in sorted({f.grupo_id for f in frecuencias if f.grupo_id}):
            circuitos.append({'grupo_id': grupo_id, 'pares': [
                {'ida_id': ida.id, 'vuelta_id': vuelta.id if vuelta else None}
                for ida, vuelta in frecuencias_en_orden(db, grupo_id)]})
    def catalogo_flota(modelo):
        if not gestor:
            return []
        consulta = select(modelo).order_by(modelo.id)
        if modelo in (GrupoBus, PlantillaBus) and normalize_role(user.rol) != Role.ADMINISTRADOR:
            consulta = consulta.where(modelo.cooperativa_id == (user.cooperativa_id or -1))
        return [{columna.name: getattr(obj, columna.name) for columna in modelo.__table__.columns}
                for obj in db.scalars(consulta)]
    tripulantes = {Role.CHOFER: [], Role.AYUDANTE: []}
    if normalize_role(user.rol) in {Role.ADMINISTRADOR, Role.USUARIO_COOPERATIVA}:
        query = select(Usuario).where(Usuario.rol.in_(tripulantes), Usuario.activo.is_(True))
        if normalize_role(user.rol) != Role.ADMINISTRADOR:
            query = query.where(Usuario.cooperativa_id == (user.cooperativa_id or -1))
        for persona in db.scalars(query):
            tripulantes[persona.rol].append({'id': persona.id, 'nombre': persona.nombre,
                                           'cooperativa_id': persona.cooperativa_id})
    return {
        'choferes': tripulantes[Role.CHOFER],
        'ayudantes': tripulantes[Role.AYUDANTE],
        'tripulacion': [{**persona, 'rol': rol} for rol, personas in tripulantes.items() for persona in personas],
        'grupos': catalogo_flota(GrupoBus),
        'plantillas': catalogo_flota(PlantillaBus),
        'modelos': catalogo_flota(ModeloBus),
        'circuitos': circuitos,
        'cooperativas': [{'id': c.id, 'nombre': c.nombre} for c in db.scalars(select(Cooperativa).where(True if todas else Cooperativa.id.in_(coops)))],
        'buses': [{'id': b.id, 'nombre': f'{b.numero_disco} · {b.placa}', 'cooperativa_id': b.cooperativa_id,
                   'grupo_id': b.grupo_id, 'plantilla_id': b.plantilla_id, 'activo': b.activo} for b in buses],
        'rutas': [{'id': r.id, 'nombre': f'{r.origen} → {r.destino}', 'cooperativa_id': r.cooperativa_id,
                   'activo': r.activo} for r in db.scalars(select(Ruta).where(True if todas else rutas_de_cooperativa(user.cooperativa_id)))],
        'frecuencias': [{'id': f.id, 'bus_id': f.bus_id, 'ruta_id': f.ruta_id, 'hora_salida': f.hora_salida,
                         'grupo_id': f.grupo_id, 'fecha_inicio': f.fecha_inicio, 'activo': f.activo,
                         'precio': f.precio, 'resolucion_ant': f.resolucion_ant}
            for f in frecuencias],
    }


@router.get('/panel/resumen')
def resumen_panel(fecha: date | None = None, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*INTERNOS))):
    fecha = fecha or hoy()
    buses = buses_visibles(db, user)
    ids = [b.id for b in buses]
    frecuencias = list(db.scalars(select(Frecuencia).where(Frecuencia.bus_id.in_(ids))))
    fids = [f.id for f in frecuencias]
    reservas = list(db.scalars(select(Reserva).where(Reserva.frecuencia_id.in_(fids), Reserva.fecha_viaje == fecha)))
    confirmadas = [r for r in reservas if r.estado == 'CONFIRMADA']
    revisiones = db.scalar(select(func.count(Pago.id)).join(Reserva, Reserva.id == Pago.reserva_id).where(
        Reserva.frecuencia_id.in_(fids), Pago.estado == 'PENDIENTE')) or 0
    abordados = db.scalar(select(func.count(Abordaje.id)).join(Boleto, Boleto.id == Abordaje.boleto_id)
        .join(Reserva, Reserva.id == Boleto.reserva_id).where(Reserva.frecuencia_id.in_(fids), Reserva.fecha_viaje == fecha)) or 0
    salidas = []
    for f in sorted(frecuencias, key=lambda f: f.hora_salida):
        if not f.activo:
            continue
        try:
            bus = bus_disponible(db, f, fecha)
        except HTTPException:
            continue
        ruta = db.get(Ruta, f.ruta_id)
        ocupadas = {r.asiento for r in reservas if r.frecuencia_id == f.id and r.estado not in {'CANCELADA','EXPIRADA'}}
        salidas.append({'id': f.id, 'ruta': f'{ruta.origen} → {ruta.destino}', 'hora': f.hora_salida,
            'bus': f'{bus.numero_disco} · {bus.placa}', 'capacidad': bus.capacidad_asientos,
            'asientos_con_reserva': len(ocupadas), 'precio': f.precio})
    return {'fecha': fecha, 'buses_activos': sum(bool(b.activo) for b in buses),
        'frecuencias_activas': len(salidas), 'reservas': len(reservas), 'boletos_confirmados': len(confirmadas),
        'pagos_por_revisar': revisiones, 'abordados': abordados,
        'importe_confirmado': round(sum(r.precio for r in confirmadas), 2), 'salidas': salidas}


@router.get('/panel/mis-salidas')
def mis_salidas(fecha: date, db: Session = Depends(get_db),
                user: Usuario = Depends(require_roles(Role.CHOFER, Role.AYUDANTE))):
    frecuencias = db.scalars(select(Frecuencia).where(Frecuencia.activo.is_(True)).order_by(Frecuencia.id))
    ids = []
    for frecuencia in frecuencias:
        try:
            salida_del_personal(db, frecuencia, fecha, user, datetime.combine(fecha, datetime.min.time()))
        except HTTPException:
            continue
        ids.append(frecuencia.id)
    return ids


@router.get('/panel/manifiesto')
def manifiesto(fecha: date | None = None, frecuencia_id: int | None = Query(None, gt=0),
    db: Session = Depends(get_db), user: Usuario = Depends(require_roles(Role.ADMINISTRADOR, Role.OFICINISTA, Role.CHOFER, Role.AYUDANTE))):
    fecha = fecha or hoy()
    personal = normalize_role(user.rol) in {Role.CHOFER, Role.AYUDANTE}
    ids = (list(db.scalars(select(Bus.id).where(Bus.cooperativa_id == (user.cooperativa_id or -1))))
           if personal else [b.id for b in buses_visibles(db, user)])
    query = (select(Reserva, Frecuencia, Bus, Ruta, Abordaje.creado_en)
        .join(Frecuencia, Frecuencia.id == Reserva.frecuencia_id)
        .join(Bus, Bus.id == func.coalesce(Reserva.bus_asignado_id, Frecuencia.bus_id))
        .join(Ruta, Ruta.id == Frecuencia.ruta_id).join(Boleto, Boleto.reserva_id == Reserva.id)
        .outerjoin(Abordaje, Abordaje.boleto_id == Boleto.id)
        .where(Reserva.fecha_viaje == fecha, Reserva.estado == 'CONFIRMADA', Bus.id.in_(ids),
            select(Pago.id).where(Pago.reserva_id == Reserva.id, Pago.estado == 'APROBADO').exists())
        .order_by(Frecuencia.hora_salida, Reserva.asiento))
    if frecuencia_id:
        query = query.where(Reserva.frecuencia_id == frecuencia_id)
    items = []
    for r, f, b, ruta, acceso in db.execute(query):
        if personal:
            asignado, jornada = asignacion_tripulante(db, b, f.id, fecha, normalize_role(user.rol))
            if (jornada and asignado != user.id) or (not jornada and asignado not in {None, user.id}):
                continue
        puntos = puntos_ruta(db, ruta)
        items.append({'reserva_id': r.id, 'frecuencia_id': f.id, 'pasajero': r.pasajero_nombre,
            'cedula': r.pasajero_cedula, 'asiento': r.asiento, 'tipo_pasajero': r.tipo_pasajero,
            'origen': puntos[r.origen_orden][0], 'destino': puntos[r.destino_orden][0],
            'hora_salida': f.hora_salida, 'bus': f'{b.numero_disco} · {b.placa}', 'abordado_en': acceso})
    return items


class VentaRequest(ReservaCreate):
    model_config = ConfigDict(extra='forbid')
    pasajero_nombre: str = Field(min_length=3, max_length=100)
    pasajero_cedula: str = Field(min_length=10, max_length=10)
    clave_operacion: str = Field(min_length=16, max_length=64, pattern=r'^[a-zA-Z0-9-]+$')
    descuento_verificado: bool = False
    pasajero_correo: str | None = None

    @field_validator('pasajero_correo')
    @classmethod
    def validar_correo(cls, value):
        if value is None:
            return None
        if not direccion_correo(value.strip()):
            raise ValueError('Ingresa un correo válido del pasajero')
        return value.strip()


class PasajeroEnRuta(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    pasajero_nombre: str = Field(min_length=3, max_length=100)
    pasajero_cedula: str = Field(pattern=r"^[0-9]{10}$")


class VentaEnRuta(BaseModel):
    model_config = ConfigDict(extra='forbid')
    frecuencia_id: int = Field(gt=0)
    fecha_viaje: date
    origen_orden: int = Field(ge=0)
    destino_orden: int = Field(gt=0)
    tarifa_completa: bool = False
    clave_operacion: str = Field(min_length=16, max_length=60, pattern=r'^[a-zA-Z0-9-]+$')
    pasajeros: list[PasajeroEnRuta] = Field(min_length=1, max_length=10)


def hora_operativa():
    return datetime.now(ZoneInfo("America/Guayaquil")).replace(tzinfo=None)


def salida_del_personal(db, frecuencia, fecha, user, ahora, bloquear=False):
    if not frecuencia or not frecuencia.activo:
        raise HTTPException(404, "Frecuencia no disponible.")
    if fecha != ahora.date():
        raise HTTPException(409, "Solo puedes vender boletos para tus salidas de hoy.")
    puntos, _ = tramo(db, frecuencia)
    bus = bus_disponible(db, frecuencia, fecha, bloquear=bloquear)
    asignado, _ = asignacion_tripulante(db, bus, frecuencia.id, fecha, normalize_role(user.rol), bloquear)
    if not user.cooperativa_id or bus.cooperativa_id != user.cooperativa_id or asignado != user.id:
        raise HTTPException(403, "La salida no está asignada a tu cuenta.")
    salida = datetime.combine(fecha, frecuencia.hora_salida)
    minutos = (ahora - salida).total_seconds() / 60
    if minutos < 0:
        return bus, puntos, 0, "PROGRAMADA"
    if minutos >= puntos[-1][1]:
        return bus, puntos, 0, "FINALIZADA"
    origen_actual = max(i for i, punto in enumerate(puntos[:-1]) if punto[1] <= minutos)
    return bus, puntos, origen_actual, "EN_CURSO"


@router.get('/ventas/en-ruta')
def salidas_en_ruta(db: Session = Depends(get_db), user: Usuario = Depends(require_roles(Role.CHOFER, Role.AYUDANTE))):
    ahora = hora_operativa()
    fecha = ahora.date()
    frecuencias = list(db.scalars(select(Frecuencia).join(Bus, Bus.id == Frecuencia.bus_id)
        .where(Bus.cooperativa_id == user.cooperativa_id, Frecuencia.activo.is_(True))
        .order_by(Frecuencia.hora_salida, Frecuencia.id)))
    salidas = []
    for frecuencia in frecuencias:
        try:
            bus, puntos, actual, estado = salida_del_personal(db, frecuencia, fecha, user, ahora)
        except HTTPException:
            continue
        salidas.append({"frecuencia_id": frecuencia.id, "fecha_viaje": fecha, "disco": bus.numero_disco,
                        "hora": frecuencia.hora_salida, "precio": frecuencia.precio,
                        "origen_actual": actual, "estado": estado,
                        "paradas": [{"ciudad": p[0], "proporcion": p[2]} for p in puntos]})
    return salidas


def respuesta_venta(db, venta):
    reserva = db.get(Reserva, venta.reserva_id)
    resultado = {'reserva_id': reserva.id, 'pago_id': venta.pago_id, 'precio': reserva.precio,
                 'asiento': reserva.asiento, 'estado': reserva.estado}
    correo = db.get(CorreoBoleto, reserva.id)
    if correo:
        resultado['correo_estado'] = correo.estado
    return resultado


@router.post('/ventas/presencial', status_code=201)
def venta_presencial(payload: VentaRequest, response: Response, db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.ADMINISTRADOR, Role.OFICINISTA))):
    return registrar_venta(payload, response, db, user)


def registrar_venta(payload, response, db, user, en_ruta=False, tarifa_completa=False):
    datos = payload.model_dump(mode='json')
    if payload.pasajero_correo is None:
        datos.pop('pasajero_correo')  # Conserva la huella de ventas anteriores.
    if en_ruta:
        datos['tarifa_completa'] = tarifa_completa
    huella = hashlib.sha256(json.dumps(datos, sort_keys=True).encode()).hexdigest()
    # Serializar ventas del mismo viaje y reintentos en MySQL.
    frecuencia = db.scalar(select(Frecuencia).where(Frecuencia.id == payload.frecuencia_id).with_for_update())
    existente = db.scalar(select(VentaPresencial).where(VentaPresencial.clave == payload.clave_operacion).with_for_update())
    if existente:
        if existente.usuario_id != user.id:
            raise HTTPException(403, 'La operación pertenece a otro usuario')
        if existente.huella != huella:
            raise HTTPException(409, 'La operación ya existe con otros datos; inicie una nueva venta')
        response.status_code = 200
        return respuesta_venta(db, existente)
    if not en_ruta and payload.fecha_viaje < hoy():
        raise HTTPException(422, 'No se puede vender un viaje pasado')
    if not frecuencia or not frecuencia.activo:
        raise HTTPException(404, 'Frecuencia no disponible')
    if not cedula_valida(payload.pasajero_cedula):
        raise HTTPException(422, 'Cédula ecuatoriana inválida')
    if payload.tipo_pasajero != TipoPasajero.GENERAL and not payload.descuento_verificado:
        raise HTTPException(422, 'Verifique la cédula y el respaldo del descuento')
    bus = bus_disponible(db, frecuencia, payload.fecha_viaje, bloquear=True)
    puntos, destino = tramo(db, frecuencia, payload.origen_orden, payload.destino_orden)
    if payload.asiento > bus.capacidad_asientos:
        raise HTTPException(422, 'El asiento supera la capacidad del bus')
    liberar_plazos_vencidos(db, frecuencia.id, payload.fecha_viaje)
    if db.scalar(select(Reserva.id).where(Reserva.frecuencia_id == frecuencia.id,
        Reserva.fecha_viaje == payload.fecha_viaje, Reserva.asiento == payload.asiento,
        ocupa_asiento(), Reserva.origen_orden < destino,
        Reserva.destino_orden > payload.origen_orden)):
        raise HTTPException(409, 'El asiento ya está reservado para este viaje')
    proporcion = 1 if tarifa_completa else puntos[destino][2] - puntos[payload.origen_orden][2]
    _, _, precio = calcular_pasajero(round(frecuencia.precio * proporcion, 2), payload.tipo_pasajero)
    try:
        reserva = Reserva(usuario_id=user.id, frecuencia_id=frecuencia.id, fecha_viaje=payload.fecha_viaje,
            bus_asignado_id=bus.id if frecuencia.grupo_id else None,
            asiento=payload.asiento, origen_orden=payload.origen_orden, destino_orden=destino,
            pasajero_nombre=payload.pasajero_nombre.strip(), pasajero_cedula=payload.pasajero_cedula,
            tipo_pasajero=payload.tipo_pasajero.value, precio=float(precio), estado='CONFIRMADA')
        db.add(reserva)
        db.flush()
        sincronizar_ocupacion(db, reserva)
        pago = Pago(reserva_id=reserva.id, registrado_por_id=user.id, revisado_por_id=user.id,
            metodo_pago='EFECTIVO', monto=float(precio), estado='APROBADO', revisado_en=datetime.now(timezone.utc))
        db.add(pago)
        db.flush()
        boleto = Boleto(reserva_id=reserva.id, codigo=secrets.token_urlsafe(32))
        db.add_all([PagoEstadoHistorial(pago_id=pago.id, estado_anterior=None, estado_nuevo='PENDIENTE', cambiado_por_id=user.id),
            PagoEstadoHistorial(pago_id=pago.id, estado_anterior='PENDIENTE', estado_nuevo='APROBADO', cambiado_por_id=user.id),
            boleto])
        venta = VentaPresencial(clave=payload.clave_operacion, huella=huella, usuario_id=user.id,
            reserva_id=reserva.id, pago_id=pago.id)
        db.add(venta)
        notificar(db, user.id, f'Venta presencial confirmada. Boleto de reserva {reserva.id} disponible.')
        if en_ruta:
            db.flush()
            db.add(Abordaje(boleto_id=boleto.id, registrado_por_id=user.id))
            db.flush()
        else:
            encolar_boleto(db, reserva.id, payload.pasajero_correo)
            db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'El asiento o la operación ya fueron registrados; actualice la disponibilidad') from None
    return respuesta_venta(db, venta)


@router.post('/ventas/en-ruta', status_code=201)
def vender_en_ruta(datos: VentaEnRuta, response: Response, db: Session = Depends(get_db),
                   user: Usuario = Depends(require_roles(Role.CHOFER, Role.AYUDANTE))):
    claves = [f"{datos.clave_operacion}-{n}" for n in range(1, len(datos.pasajeros) + 1)]
    frecuencia = db.scalar(select(Frecuencia).where(Frecuencia.id == datos.frecuencia_id).with_for_update())
    existentes = {v.clave: v for v in db.scalars(select(VentaPresencial).where(
        VentaPresencial.clave.startswith(datos.clave_operacion + '-')).with_for_update())}
    if existentes and (set(existentes) != set(claves) or any(v.usuario_id != user.id for v in existentes.values())):
        raise HTTPException(409, "La clave de venta ya se utilizó.")

    if existentes:
        asientos = [db.get(Reserva, existentes[k].reserva_id).asiento for k in claves]
    else:
        bus, puntos, actual, estado = salida_del_personal(db, frecuencia, datos.fecha_viaje, user, hora_operativa(), bloquear=True)
        if estado == "FINALIZADA":
            raise HTTPException(409, "La salida ya finalizó; actualiza tus salidas.")
        if not actual <= datos.origen_orden < datos.destino_orden < len(puntos):
            raise HTTPException(422, "Selecciona un tramo a partir de la parada actual.")
        liberar_plazos_vencidos(db, frecuencia.id, datos.fecha_viaje)
        ocupados = set(db.scalars(select(Reserva.asiento).where(
            Reserva.frecuencia_id == frecuencia.id, Reserva.fecha_viaje == datos.fecha_viaje, ocupa_asiento(),
            Reserva.origen_orden < datos.destino_orden, Reserva.destino_orden > datos.origen_orden)))
        asientos = [n for n in range(1, bus.capacidad_asientos + 1) if n not in ocupados][:len(claves)]
        if len(asientos) < len(claves):
            raise HTTPException(409, "El tramo no tiene suficientes asientos libres.")
    boletos = []
    for pasajero, asiento, clave in zip(datos.pasajeros, asientos, claves):
        venta = VentaRequest(frecuencia_id=datos.frecuencia_id, fecha_viaje=datos.fecha_viaje,
                             origen_orden=datos.origen_orden, destino_orden=datos.destino_orden,
                             asiento=asiento, clave_operacion=clave, **pasajero.model_dump())
        boletos.append(registrar_venta(venta, response, db, user, en_ruta=True, tarifa_completa=datos.tarifa_completa))
    db.commit()
    return {"boletos": boletos, "total": round(sum(b["precio"] for b in boletos), 2)}
