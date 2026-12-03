"""Escenarios adicionales optativos e idempotentes para la hoja de trabajo."""
import argparse
import os
import secrets
from datetime import time, timedelta
from pwdlib import PasswordHash
from sqlalchemy import func, select
from app.db.database import SessionLocal
from app.db.seed import DEMO_PASSWORD, _obtener_o_crear, cedula_demo
from app.models.core_models import Boleto, Bus, Cooperativa, Frecuencia, GrupoBus, Jornada, Pago, PagoEstadoHistorial, Reserva, Ruta, Usuario
from app.services.operacion import ahora_utc, bus_disponible, hoy, jornadas_automaticas, sincronizar_ocupacion


def ampliar_demo(db, dias=14, password=DEMO_PASSWORD):
    if not 8 <= dias <= 28 or len(password) < 12:
        raise ValueError('Usa entre 8 y 28 días y una contraseña demo de al menos 12 caracteres.')
    cliente = db.scalar(select(Usuario).where(Usuario.correo == 'cliente.demo@example.test'))
    oficina = db.scalar(select(Usuario).where(Usuario.correo == 'oficinista.demo@example.test'))
    sierra = db.scalar(select(Cooperativa).where(Cooperativa.nombre == 'DEMO Sierra Centro'))
    if cliente is None or oficina is None or sierra is None:
        raise ValueError('Carga primero la demostración base con python -m app.db.seed --demo.')
    modelos = [Cooperativa, Bus, Frecuencia, Jornada, Reserva, Boleto]
    antes = {m.__tablename__: db.scalar(select(func.count()).select_from(m)) for m in modelos}
    planes = [
        (sierra, 'sierra', [('Ambato', 'Quito', 2.5, 5), ('Ambato', 'Riobamba', 1.5, 4)], 8),
        (None, 'costa', [('Guayaquil', 'Manta', 4, 12)], 6),
        (None, 'amazonia', [('Puyo', 'Tena', 2, 6)], 6),
    ]
    for numero, (coop, zona, recorridos, cantidad) in enumerate(planes):
        if coop is None:
            coop = _obtener_o_crear(db, Cooperativa, {'nombre':f'PRUEBA27 {zona.title()}'}, color_principal='#185a4d')
            correo = f'cooperativa.prueba27.{zona}@example.test'
            gestor = db.scalar(select(Usuario).where(Usuario.correo == correo))
            if gestor is None:
                documento = cedula_demo(2700 + numero)
                if db.scalar(select(Usuario.id).where(Usuario.cedula == documento)):
                    raise ValueError('El identificador sintético ya existe; no se sobrescribió la cuenta.')
                db.add(Usuario(nombre=f'Gestión de prueba {zona}', correo=correo, cedula=documento,
                    rol='cooperativa', cooperativa_id=coop.id, password_hash=PasswordHash.recommended().hash(password)))
            elif gestor.rol != 'cooperativa' or gestor.cooperativa_id != coop.id:
                raise ValueError('El correo de prueba ya tiene otro perfil; no se sobrescribió la cuenta.')
        grupo = _obtener_o_crear(db, GrupoBus, {'cooperativa_id':coop.id, 'nombre':f'PRUEBA27 Circuitos {zona}'})
        buses = []
        for i in range(cantidad):
            bus = _obtener_o_crear(db, Bus, {'placa':f'PRB27-{numero+1}{i+1:02d}'},
                numero_disco=f'P{numero+1}{i+1:02d}', cooperativa_id=coop.id, grupo_id=grupo.id,
                capacidad_asientos=40, asientos_vip='1,2,3,4', chasis='DEMO', carroceria='Prueba')
            if bus.cooperativa_id != coop.id or bus.grupo_id != grupo.id:
                raise ValueError('Una unidad de prueba tiene otra asignación; se conserva y se cancela la carga.')
            buses.append(bus)
        idas = []
        for i, (origen, destino, duracion, tarifa) in enumerate(recorridos):
            pareja = []
            for regreso, (desde, hasta) in enumerate([(origen, destino), (destino, origen)]):
                ruta = _obtener_o_crear(db, Ruta, {'cooperativa_id':coop.id, 'origen':desde, 'destino':hasta,
                    'duracion_estimada_horas':duracion})
                frecuencia = _obtener_o_crear(db, Frecuencia,
                    {'resolucion_ant':f'PRUEBA27-SIN-VALIDEZ-{zona}-{i}-{regreso}'},
                    ruta_id=ruta.id, bus_id=buses[2*i+regreso].id, grupo_id=grupo.id,
                    fecha_inicio=hoy(), hora_salida=time(8+2*i+regreso), precio=tarifa)
                if frecuencia.ruta_id != ruta.id or frecuencia.grupo_id != grupo.id:
                    raise ValueError('Una frecuencia de prueba fue modificada; revisa sus datos sin sobrescribirlos.')
                pareja.append(frecuencia)
            idas.append(pareja[0])
        db.flush()
        for delta in range(dias):
            fecha = hoy() + timedelta(days=delta)
            # Solo completa posiciones libres; nunca restablece un intercambio del operador.
            for frecuencia_id, bus_id in jornadas_automaticas(db, grupo.id, fecha):
                db.add(Jornada(fecha=fecha, frecuencia_id=frecuencia_id, bus_id=bus_id))
            db.flush()
        for i, delta in enumerate([1, 3, 7, 1, 3]):
            fecha = hoy() + timedelta(days=delta)
            frecuencia = idas[i % len(idas)]
            etiqueta = f'PRUEBA27 {zona} {fecha} caso {i+1}'
            if db.scalar(select(Reserva.id).where(Reserva.pasajero_nombre == etiqueta)):
                continue
            bus = bus_disponible(db, frecuencia, fecha)
            confirmada = i < 3
            reserva = Reserva(usuario_id=cliente.id, frecuencia_id=frecuencia.id, bus_asignado_id=bus.id,
                fecha_viaje=fecha, asiento=5+i, origen_orden=0, destino_orden=1, precio=frecuencia.precio,
                tipo_pasajero='GENERAL', estado='CONFIRMADA' if confirmada else 'PENDIENTE',
                pasajero_nombre=etiqueta, pasajero_cedula=cliente.cedula,
                vence_en=None if confirmada else ahora_utc()+timedelta(minutes=45))
            db.add(reserva); db.flush(); sincronizar_ocupacion(db, reserva)
            if confirmada:
                pago = Pago(reserva_id=reserva.id, registrado_por_id=oficina.id, revisado_por_id=oficina.id,
                    metodo_pago='EFECTIVO', monto=reserva.precio, estado='APROBADO', referencia=etiqueta)
                db.add(pago); db.flush()
                db.add(PagoEstadoHistorial(pago_id=pago.id, estado_nuevo='APROBADO', cambiado_por_id=oficina.id,
                    motivo='Carga sintética de pruebas, sin transacción real.'))
                db.add(Boleto(reserva_id=reserva.id, codigo=secrets.token_urlsafe(32)))
    db.flush()
    cambios = {m.__tablename__: db.scalar(select(func.count()).select_from(m))-antes[m.__tablename__] for m in modelos}
    db.commit()
    return {'creados':cambios, 'dias':dias, 'datos':'sintéticos', 'correos_encolados':0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--dias', type=int, default=14)
    args = parser.parse_args()
    if not args.demo:
        parser.error('Añade --demo únicamente para un entorno local de pruebas.')
    with SessionLocal() as db:
        try:
            print(ampliar_demo(db, args.dias, os.getenv('DEMO_PASSWORD', DEMO_PASSWORD)))
        except Exception:
            db.rollback()
            raise


if __name__ == '__main__':
    main()
