"""Compatibilidad de reservas al permutar unidades de una rotación."""
from fastapi import HTTPException
from sqlalchemy import select
from app.models.core_models import Frecuencia, Reserva
from app.services.operacion import ocupa_asiento


def reservas_del_intercambio(db, grupo_id, desde, buses, asignado):
    unidades = {b.id: b for b in buses}
    permuta = dict(zip(unidades, reversed(unidades)))
    reservas = list(db.scalars(select(Reserva).join(Frecuencia).where(
        Frecuencia.grupo_id == grupo_id, Reserva.fecha_viaje >= desde, ocupa_asiento(),
    ).order_by(Reserva.fecha_viaje, Reserva.frecuencia_id, Reserva.id).with_for_update()))
    posiciones, cambios = {}, []
    for reserva in reservas:
        clave = (reserva.frecuencia_id, reserva.fecha_viaje)
        if clave not in posiciones:
            posiciones[clave] = asignado(db.get(Frecuencia, reserva.frecuencia_id), reserva.fecha_viaje)
        origen = posiciones[clave]
        if origen not in permuta:
            if origen is None and reserva.bus_asignado_id in permuta:
                raise HTTPException(409, f'La reserva #{reserva.id} no tiene una salida programada; revisa su jornada antes del intercambio.')
            continue
        destino = unidades[permuta[origen]]
        if reserva.asiento > destino.capacidad_asientos:
            raise HTTPException(409, f'El bus {destino.numero_disco} no dispone del asiento {reserva.asiento} de la reserva #{reserva.id}; selecciona una unidad compatible.')
        vip_origen = {int(n) for n in (unidades[origen].asientos_vip or '').split(',') if n}
        vip_destino = {int(n) for n in (destino.asientos_vip or '').split(',') if n}
        if reserva.asiento in vip_origen and reserva.asiento not in vip_destino:
            raise HTTPException(409, f'El bus {destino.numero_disco} no conserva la categoría VIP del asiento {reserva.asiento} de la reserva #{reserva.id}.')
        cambios.append((reserva, destino))
    return cambios
