"""Reglas compartidas para rutas, ocupación por tramo y avisos transaccionales."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, delete, select
from sqlalchemy.orm import Session

from app.models.core_models import Bus, Cooperativa, Frecuencia, GrupoBus, Jornada, Notificacion, OcupacionAsiento, Parada, Reserva, Ruta


def rutas_de_cooperativa(cooperativa_id):
    if cooperativa_id is None:
        return False
    legado = (select(Frecuencia.id).join(Bus, Bus.id == Frecuencia.bus_id)
              .where(Frecuencia.ruta_id == Ruta.id, Bus.cooperativa_id == cooperativa_id)
              .correlate(Ruta).exists())
    return or_(Ruta.cooperativa_id == cooperativa_id, and_(Ruta.cooperativa_id.is_(None), legado))


def hoy():
    return datetime.now(ZoneInfo("America/Guayaquil")).date()


def ahora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def plazo_vencido():
    return and_(Reserva.estado == "PENDIENTE", Reserva.vence_en.is_not(None), Reserva.vence_en <= ahora_utc())


def ocupa_asiento():
    return and_(Reserva.estado.notin_(["CANCELADA", "EXPIRADA"]), ~plazo_vencido())


def vencer_reserva(db, reserva):
    reserva.estado = "EXPIRADA"
    sincronizar_ocupacion(db, reserva)


def liberar_plazos_vencidos(db, frecuencia_id, fecha):
    consulta = select(Reserva).where(
        Reserva.frecuencia_id == frecuencia_id, Reserva.fecha_viaje == fecha, plazo_vencido()
    ).order_by(Reserva.id).with_for_update()
    for reserva in db.scalars(consulta):
        vencer_reserva(db, reserva)
    db.flush()


def puntos_ruta(db: Session, ruta: Ruta):
    paradas = list(db.scalars(select(Parada).where(Parada.ruta_id == ruta.id).order_by(Parada.orden)))
    return [(ruta.origen, 0, 0.0)] + [(p.ciudad, p.minutos, p.proporcion_tarifa) for p in paradas] + [(ruta.destino, round(ruta.duracion_estimada_horas * 60), 1.0)]


def tramo(db, frecuencia, origen=0, destino=None):
    ruta = db.get(Ruta, frecuencia.ruta_id)
    if ruta is None or not ruta.activo:
        raise HTTPException(409, "La ruta no está disponible")
    puntos = puntos_ruta(db, ruta)
    destino = len(puntos) - 1 if destino is None else destino
    if not 0 <= origen < destino < len(puntos):
        raise HTTPException(422, "El tramo de viaje no es válido")
    return puntos, destino


def bus_disponible(db, frecuencia, fecha, bloquear=False):
    bus = db.get(Bus, frecuencia.bus_id)
    coop = db.get(Cooperativa, bus.cooperativa_id) if bus else None
    if not bus or not bus.activo or not coop or not coop.activo:
        raise HTTPException(409, "El bus de esta frecuencia no está disponible")
    if frecuencia.grupo_id and bus.grupo_id != frecuencia.grupo_id:
        raise HTTPException(409, "El bus programado ya no pertenece al grupo de la frecuencia")
    jornadas = list(db.scalars(select(Jornada).where(Jornada.bus_id == bus.id, Jornada.fecha == fecha)))
    if any(j.frecuencia_id is None for j in jornadas) or (jornadas and not any(j.frecuencia_id == frecuencia.id for j in jornadas)):
        raise HTTPException(409, "El bus está en parada o asignado a otra frecuencia ese día")
    if automatica and bloquear:
        db.add(Jornada(fecha=fecha, bus_id=bus.id, frecuencia_id=frecuencia.id))
        db.flush()
    return bus


def sincronizar_ocupacion(db, reserva):
    db.execute(delete(OcupacionAsiento).where(OcupacionAsiento.reserva_id == reserva.id))
    if reserva.estado not in {"CANCELADA", "EXPIRADA"}:
        for segmento in range(reserva.origen_orden, reserva.destino_orden):
            db.add(OcupacionAsiento(reserva_id=reserva.id, frecuencia_id=reserva.frecuencia_id,
                fecha_viaje=reserva.fecha_viaje, asiento=reserva.asiento, segmento=segmento))


def notificar(db, usuario_id, mensaje):
    db.add(Notificacion(usuario_id=usuario_id, mensaje=mensaje))


def cedula_valida(cedula):
    if not cedula or len(cedula) != 10 or not cedula.isascii() or not cedula.isdigit():
        return False
    if not (1 <= int(cedula[:2]) <= 24 or cedula[:2] == "30") or int(cedula[2]) >= 6:
        return False
    total = sum((int(c) * 2 - 9 if int(c) * 2 > 9 else int(c) * 2) if i % 2 == 0 else int(c) for i, c in enumerate(cedula[:9]))
    return (10 - total % 10) % 10 == int(cedula[9])
