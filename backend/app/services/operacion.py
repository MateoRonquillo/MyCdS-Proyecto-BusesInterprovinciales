"""Reglas compartidas para rutas, ocupación por tramo y avisos transaccionales."""
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session

from app.models.core_models import Bus, Cooperativa, Frecuencia, GrupoBus, Jornada, Notificacion, OcupacionAsiento, Parada, Reserva, Ruta


def rutas_de_cooperativa(cooperativa_id):
    """La operación histórica de una ruta no concede su propiedad."""
    if cooperativa_id is None:
        return False
    return Ruta.cooperativa_id == cooperativa_id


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


def clave_ciudad(valor):
    return ''.join(c for c in unicodedata.normalize('NFD', valor.strip().casefold()) if not unicodedata.combining(c))


def frecuencias_en_orden(db, grupo_id):
    consulta = (select(Frecuencia, Ruta).join(Ruta, Ruta.id == Frecuencia.ruta_id)
        .where(Frecuencia.grupo_id == grupo_id, Frecuencia.activo.is_(True), Ruta.activo.is_(True))
        .order_by(Frecuencia.id))
    pendientes = list(db.execute(consulta))
    pares = []
    while pendientes:
        ida, ruta = pendientes.pop(0)
        extremos = (clave_ciudad(ruta.destino), clave_ciudad(ruta.origen))
        inversa = next((i for i, (_, candidata) in enumerate(pendientes)
                        if (clave_ciudad(candidata.origen), clave_ciudad(candidata.destino)) == extremos), None)
        vuelta = pendientes.pop(inversa)[0] if inversa is not None else None
        pares.append((ida, vuelta))
    return pares


def plan_del_grupo(db, grupo_id, fecha):
    """Completa la columna del día a partir del grupo y sus frecuencias."""
    grupo = db.get(GrupoBus, grupo_id)
    if not grupo or not grupo.activo:
        return []
    buses = list(db.scalars(select(Bus.id).where(
        Bus.grupo_id == grupo_id, Bus.activo.is_(True),
    ).order_by(Bus.numero_disco, Bus.id)))
    pares = frecuencias_en_orden(db, grupo_id)
    if any(vuelta is None for _, vuelta in pares):
        return []
    frecuencias = [f for par in pares for f in par if f and f.fecha_inicio and f.fecha_inicio <= fecha]
    if not frecuencias or len(buses) < len(frecuencias):
        return []
    ids = [f.id for f in frecuencias]
    jornadas = list(db.scalars(select(Jornada).where(Jornada.fecha == fecha,
        or_(Jornada.bus_id.in_(buses), Jornada.frecuencia_id.in_(ids))).order_by(Jornada.id)))
    ocupados = {j.bus_id for j in jornadas}
    registradas = {j.frecuencia_id for j in jornadas}
    base = min(f.fecha_inicio for f in frecuencias)
    # Una columna completa registrada es el ancla de la diagonal siguiente.
    # Así una sustitución conserva su nueva posición en los días posteriores.
    previos = list(db.scalars(select(Jornada.fecha).where(
        Jornada.bus_id.in_(buses), Jornada.fecha < fecha, Jornada.fecha >= base,
    ).distinct().order_by(Jornada.fecha.desc()).limit(30)))
    for dia in previos:
        columna = list(db.scalars(select(Jornada).where(Jornada.fecha == dia,
                              Jornada.bus_id.in_(buses)).order_by(Jornada.id)))
        salidas = {j.frecuencia_id: j.bus_id for j in columna if j.frecuencia_id in ids}
        paradas_dia = [j.bus_id for j in columna if j.frecuencia_id is None]
        orden = [salidas.get(f) for f in ids] + paradas_dia
        if (len(columna) == len(buses) and len(orden) == len(buses)
                and None not in orden and set(orden) == set(buses)):
            buses, base = orden, dia
            break
    desplazamiento = (base - fecha).days % len(buses)
    rotados = buses[desplazamiento:] + buses[:desplazamiento]
    filas = ids + [None] * (len(buses) - len(ids))
    # Primero conserva los lugares ideales; después completa los huecos por cambios manuales.
    candidatos = [(f, b) for f, b in zip(filas, rotados) if f is None or f not in registradas]
    retornos = {vuelta.id: ida.id for ida, vuelta in pares if vuelta and vuelta.id in ids}
    paradas = sum(j.frecuencia_id is None for j in jornadas)
    if paradas:
        candidatos = candidatos[:len(candidatos) - min(paradas, len(buses) - len(ids))]
    libres = [b for b in rotados if b not in ocupados]
    previas = {}
    if retornos:
        previas = dict(db.execute(select(Jornada.frecuencia_id, Jornada.bus_id).where(
            Jornada.fecha == fecha - timedelta(days=1), Jornada.frecuencia_id.in_(retornos.values()))).all())
    asignados = {}
    for i, (f, _) in enumerate(candidatos):
        bus = previas.get(retornos.get(f))
        if bus in libres:
            asignados[i] = bus
            libres.remove(bus)
    for i, (f, bus) in enumerate(candidatos):
        if retornos.get(f) not in previas and bus in libres:
            asignados[i] = bus
            libres.remove(bus)
    for i, (f, _) in enumerate(candidatos):
        if i not in asignados and libres and retornos.get(f) not in previas:
            asignados[i] = libres.pop(0)
    return [(f, asignados[i]) for i, (f, _) in enumerate(candidatos) if i in asignados]



def jornadas_automaticas(db, grupo_id, fecha):
    actual = plan_del_grupo(db, grupo_id, fecha)
    if not actual:
        return []
    buses = [b for _, b in actual]
    anteriores = {}
    for delta in (1, 2):
        dia = fecha - timedelta(days=delta)
        plan = plan_del_grupo(db, grupo_id, dia)
        plan += list(db.execute(select(Jornada.frecuencia_id, Jornada.bus_id).where(
            Jornada.fecha == dia, Jornada.bus_id.in_(buses), Jornada.frecuencia_id.is_not(None))))
        for f, b in plan:
            if f and b in buses:
                salida = db.get(Frecuencia, f)
                ruta = db.get(Ruta, salida.ruta_id)
                fin = datetime.combine(dia, salida.hora_salida) + timedelta(hours=ruta.duracion_estimada_horas)
                anteriores[b] = max(fin, anteriores.get(b, fin))
    return [(f, b) for f, b in actual if b not in anteriores or anteriores[b] <= datetime.combine(
        fecha, db.get(Frecuencia, f).hora_salida if f else datetime.min.time())]


def bus_disponible(db, frecuencia, fecha, bloquear=False):
    if frecuencia.fecha_inicio and fecha < frecuencia.fecha_inicio:
        raise HTTPException(409, "La frecuencia aún no ha iniciado")
    bus_id = frecuencia.bus_id
    automatica = False
    if frecuencia.grupo_id:
        grupo = db.get(GrupoBus, frecuencia.grupo_id)
        asignacion = select(Jornada.bus_id).where(Jornada.frecuencia_id == frecuencia.id, Jornada.fecha == fecha)
        bus_id = db.scalar(asignacion.with_for_update() if bloquear else asignacion)
        if bus_id is None and fecha >= hoy() - timedelta(days=1):
            if bloquear:
                db.scalar(select(GrupoBus.id).where(GrupoBus.id == frecuencia.grupo_id).with_for_update())
            bus_id = dict(jornadas_automaticas(db, frecuencia.grupo_id, fecha)).get(frecuencia.id)
            automatica = bus_id is not None
        if not grupo or not grupo.activo or not bus_id:
            raise HTTPException(409, "La salida aún no tiene un bus programado")
    bus = db.get(Bus, bus_id)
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


def asignacion_tripulante(db, bus, frecuencia_id, fecha, rol, bloquear=False):
    """La hoja del día prevalece; el bus fijo solo respalda salidas sin jornada."""
    consulta = select(Jornada).where(Jornada.bus_id == bus.id,
        Jornada.frecuencia_id == frecuencia_id, Jornada.fecha == fecha)
    jornada = db.scalar(consulta.with_for_update() if bloquear else consulta)
    campo = 'chofer_id' if rol == 'chofer' else 'ayudante_id'
    return getattr(jornada if jornada else bus, campo), jornada is not None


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
