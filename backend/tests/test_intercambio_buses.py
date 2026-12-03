import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pytest
from sqlalchemy import select, func
from app.models.core_models import Boleto, Bus, Frecuencia, Jornada, OcupacionAsiento, Pago, Reserva, Ruta
from app.services.operacion import hoy, bus_disponible, sincronizar_ocupacion
from test_release import entorno, preparar_circuito_reemplazo


def reserva(db, fecha, frecuencia=10, unidad=1, asiento=5, estado='CONFIRMADA'):
    r = Reserva(usuario_id=1, frecuencia_id=frecuencia, bus_asignado_id=unidad, fecha_viaje=fecha,
        asiento=asiento, origen_orden=0, destino_orden=1, precio=20, estado=estado)
    db.add(r); db.flush(); sincronizar_ocupacion(db, r)
    if estado == 'CONFIRMADA':
        db.add(Boleto(reserva_id=r.id, codigo=f'qr-conservado-de-prueba-{r.id:08d}'))
        db.add(Pago(reserva_id=r.id, registrado_por_id=2, metodo_pago='EFECTIVO', monto=20, estado='APROBADO'))
    return r


def test_intercambio_conserva_pago_qr_importe_y_ocupacion(entorno):
    c, sessions, estado = preparar_circuito_reemplazo(entorno)
    with sessions() as db:
        r = reserva(db, hoy()); rid = r.id
        cancelada = reserva(db, hoy(), asiento=99, estado='CANCELADA'); cid = cancelada.id
        db.commit()
        ocupaciones = list(db.execute(select(OcupacionAsiento.id, OcupacionAsiento.asiento, OcupacionAsiento.segmento)))
        codigo = db.scalar(select(Boleto.codigo).where(Boleto.reserva_id == rid))
    response = c.post('/api/v1/jornadas/reemplazo', json={'frecuencia_id':10,'fecha':str(hoy()),'esperado_bus_id':1,'bus_id':4})
    assert response.status_code == 200, response.text
    assert response.json()['reservas_actualizadas'] == 1
    with sessions() as db:
        r = db.get(Reserva, rid)
        assert (r.bus_asignado_id, r.asiento, r.precio, r.estado) == (4, 5, 20, 'CONFIRMADA')
        assert db.get(Reserva, cid).bus_asignado_id == 1
        assert db.scalar(select(Boleto.codigo).where(Boleto.reserva_id == rid)) == codigo
        assert db.scalar(select(Pago.estado).where(Pago.reserva_id == rid)) == 'APROBADO'
        assert list(db.execute(select(OcupacionAsiento.id, OcupacionAsiento.asiento, OcupacionAsiento.segmento))) == ocupaciones
    estado['usuario'] = 1
    assert c.get(f'/api/v1/boletos/{rid}/descarga').status_code == 200
    mapa = c.get('/api/v1/reservas/disponibilidad/10', params={'fecha':str(hoy())}).json()
    assert 5 in mapa['asientos_ocupados']


def test_reserva_fuera_del_intervalo_visible_sigue_al_bus_intercambiado(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    with sessions() as db:
        f = db.get(Frecuencia, 10)
        futuro = next(hoy()+timedelta(days=d) for d in range(16, 24) if bus_disponible(db, f, hoy()+timedelta(days=d)).id == 1)
        r = reserva(db, futuro); rid = r.id; db.commit()
    res = c.post('/api/v1/jornadas/reemplazo', json={'frecuencia_id':10,'fecha':str(hoy()),'esperado_bus_id':1,'bus_id':4})
    assert res.status_code == 200, res.text
    with sessions() as db:
        assert db.get(Reserva, rid).bus_asignado_id == 4
        assert bus_disponible(db, db.get(Frecuencia, 10), futuro).id == 4


def test_capacidad_incompatible_revierte_el_intercambio_completo(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    c.post('/api/v1/jornadas/rotacion', params={'grupo_id':9,'fecha':str(hoy()),'dias':5})
    with sessions() as db:
        db.get(Bus, 4).capacidad_asientos = 6
        reserva(db, hoy(), asiento=5)
        reserva(db, hoy()+timedelta(days=4), asiento=9)
        db.commit()
    antes = c.get('/api/v1/jornadas',params={'fecha':str(hoy()),'dias':5}).json()
    res = c.post('/api/v1/jornadas/reemplazo',json={'frecuencia_id':10,'fecha':str(hoy()),'esperado_bus_id':1,'bus_id':4})
    assert res.status_code == 409 and 'asiento 9' in res.text
    assert c.get('/api/v1/jornadas',params={'fecha':str(hoy()),'dias':5}).json() == antes
    with sessions() as db:
        assert set(db.scalars(select(Reserva.bus_asignado_id))) == {1}


def test_no_degrada_una_plaza_vip(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    with sessions() as db:
        db.get(Bus, 4).asientos_vip = ''
        reserva(db, hoy(), asiento=1); db.commit()
    res = c.post('/api/v1/jornadas/reemplazo',json={'frecuencia_id':10,'fecha':str(hoy()),'esperado_bus_id':1,'bus_id':4})
    assert res.status_code == 409 and 'VIP' in res.text


def test_rechaza_otro_bus_en_salida_sin_alterar_reservas_ni_planificacion(entorno):
    from datetime import time
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    with sessions() as db:
        db.add_all([Ruta(id=3,origen='Ambato',destino='Riobamba',duracion_estimada_horas=1,cooperativa_id=1),
            Ruta(id=4,origen='Riobamba',destino='Ambato',duracion_estimada_horas=1,cooperativa_id=1)])
        db.flush()
        db.add_all([Frecuencia(id=12,ruta_id=3,bus_id=4,grupo_id=9,fecha_inicio=hoy(),hora_salida=time(12),precio=10),
            Frecuencia(id=13,ruta_id=4,bus_id=5,grupo_id=9,fecha_inicio=hoy(),hora_salida=time(14),precio=10)])
        reserva(db, hoy(), 10, 1); reserva(db, hoy(), 12, 4); db.commit()
    antes = c.get('/api/v1/jornadas',params={'fecha':str(hoy()),'dias':3}).json()
    res = c.post('/api/v1/jornadas/reemplazo',json={'frecuencia_id':10,'fecha':str(hoy()),'esperado_bus_id':1,'bus_id':4})
    assert res.status_code == 409 and 'Solo un bus en parada' in res.text
    assert c.get('/api/v1/jornadas',params={'fecha':str(hoy()),'dias':3}).json() == antes
    with sessions() as db:
        assert db.scalar(select(Reserva.bus_asignado_id).where(Reserva.frecuencia_id==10)) == 1
        assert db.scalar(select(Reserva.bus_asignado_id).where(Reserva.frecuencia_id==12)) == 4
        assert bus_disponible(db,db.get(Frecuencia,13),hoy()+timedelta(days=1)).id == 4



@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL','').startswith('mysql'), reason='Requiere bloqueos entre conexiones MySQL')
def test_dos_intercambios_simultaneos_no_pierden_reservas(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    with sessions() as db:
        reserva(db,hoy());db.commit()
    def intercambiar(bus):
        return c.post('/api/v1/jornadas/reemplazo',json={'frecuencia_id':10,'fecha':str(hoy()),'esperado_bus_id':1,'bus_id':bus}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        estados = list(pool.map(intercambiar, [4,5]))
    assert sorted(estados) == [200,409]
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(Reserva)) == 1
        assert db.scalar(select(Reserva.bus_asignado_id)) == bus_disponible(db,db.get(Frecuencia,10),hoy()).id
