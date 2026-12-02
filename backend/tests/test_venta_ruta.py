"""BUS-21: permisos diarios y emisión transaccional por ambos tripulantes."""
from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import select, func
from app.models.core_models import Usuario, Bus, Jornada, GrupoBus, Frecuencia, Reserva, Pago, Boleto, Abordaje
from app.services.operacion import hoy
from test_release import entorno

URL = '/api/v1/ventas/en-ruta'


@pytest.fixture(params=['chofer', 'ayudante'])
def tripulacion(entorno, monkeypatch, request):
    c, sessions, estado = entorno
    reloj = {'ahora': datetime.combine(hoy(), time(12))}
    monkeypatch.setattr('app.api.routes.paneles.hora_operativa', lambda: reloj['ahora'])
    rol = request.param
    with sessions() as db:
        db.add(Usuario(id=6, nombre='Ayudante', correo='ayudante@test.ec', rol='ayudante', cooperativa_id=1))
        db.flush()
        # La asignación fija es deliberadamente distinta de la jornada.
        db.add(Jornada(bus_id=1, frecuencia_id=1, fecha=hoy(), chofer_id=3, ayudante_id=6))
        db.commit()
    estado['usuario'] = 3 if rol == 'chofer' else 6
    datos = {'frecuencia_id': 1, 'fecha_viaje': str(hoy()), 'origen_orden': 1, 'destino_orden': 2,
             'clave_operacion': 'bus21-venta-regresion-001', 'pasajeros': [
                 {'pasajero_nombre': 'Pasajero de prueba', 'pasajero_cedula': '1710034065'}]}
    return c, sessions, estado, rol, reloj, datos


def test_asignacion_diaria_venta_pdf_manifiesto_y_reintento(tripulacion):
    c, sessions, estado, rol, reloj, datos = tripulacion
    assert c.get(URL).json()[0]['origen_actual'] == 1
    assert c.get('/api/v1/panel/mis-salidas', params={'fecha': str(hoy())}).json() == [1]
    venta = c.post(URL, json=datos)
    assert venta.status_code == 201, venta.text
    assert venta.json()['total'] == 15
    reserva = venta.json()['boletos'][0]['reserva_id']
    assert c.get(f'/api/v1/boletos/{reserva}/descarga').content.startswith(b'%PDF')
    assert c.get('/api/v1/panel/manifiesto').json()[0]['reserva_id'] == reserva
    # Un reintento recupera la operación aunque la salida haya finalizado.
    reloj['ahora'] = datetime.combine(hoy(), time(20))
    repetida = c.post(URL, json=datos)
    assert repetida.status_code == 200 and repetida.json() == venta.json()
    assert c.post(URL, json={**datos, 'clave_operacion': 'bus21-venta-finalizada-01'}).status_code == 409
    with sessions() as db:
        for modelo in (Reserva, Pago, Boleto, Abordaje):
            assert db.scalar(select(func.count()).select_from(modelo)) == 1
        assert db.scalar(select(Abordaje.registrado_por_id)) == estado['usuario']


def test_rechaza_fecha_tramo_ajeno_y_jornada_sin_tripulante(tripulacion):
    c, sessions, estado, rol, reloj, datos = tripulacion
    for dias in (-1, 1):
        assert c.post(URL, json={**datos, 'fecha_viaje': str(hoy() + timedelta(days=dias))}).status_code == 409
    assert c.post(URL, json={**datos, 'origen_orden': 0}).status_code == 422
    with sessions() as db:
        # El bus fijo no debe conceder acceso si la jornada deja el campo vacío.
        setattr(db.get(Bus, 1), rol + '_id', estado['usuario'])
        setattr(db.scalar(select(Jornada)), rol + '_id', None)
        db.commit()
    assert c.get(URL).json() == []
    assert c.post(URL, json=datos).status_code == 403
    with sessions() as db:
        setattr(db.scalar(select(Jornada)), rol + '_id', estado['usuario'])
        db.get(Usuario, estado['usuario']).cooperativa_id = 2
        db.commit()
    assert c.get(URL).json() == []
    assert c.post(URL, json=datos).status_code == 403


def test_lote_atomico_cupo_y_tarifa_completa(tripulacion):
    c, sessions, estado, rol, reloj, datos = tripulacion
    invalido = {**datos['pasajeros'][0], 'pasajero_cedula': '0000000000'}
    assert c.post(URL, json={**datos, 'pasajeros': datos['pasajeros'] + [invalido]}).status_code == 422
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(Reserva)) == 0
        db.get(Bus, 1).capacidad_asientos = 1
        db.commit()
    assert c.post(URL, json={**datos, 'pasajeros': datos['pasajeros'] * 2}).status_code == 409
    venta = c.post(URL, json={**datos, 'tarifa_completa': True})
    assert venta.status_code == 201 and venta.json()['total'] == 20
    assert c.post(URL, json=datos).status_code == 409


def test_rotacion_usa_bus_y_tripulacion_efectivos(tripulacion):
    c, sessions, estado, rol, reloj, datos = tripulacion
    with sessions() as db:
        db.add(GrupoBus(id=1, nombre='Grupo de prueba', cooperativa_id=1))
        db.flush()
        base, efectivo = db.get(Bus, 1), db.get(Bus, 2)
        base.grupo_id = efectivo.grupo_id = 1
        efectivo.cooperativa_id = 1
        setattr(efectivo, rol + '_id', 4)  # El fijo no coincide con la jornada.
        db.get(Frecuencia, 1).grupo_id = 1
        db.scalar(select(Jornada)).bus_id = 2
        db.commit()
    assert c.get(URL).json()[0]['disco'] == '2'
    assert c.get('/api/v1/panel/mis-salidas', params={'fecha': str(hoy())}).json() == [1]
    venta = c.post(URL, json=datos)
    assert venta.status_code == 201, venta.text
    reserva = venta.json()['boletos'][0]['reserva_id']
    assert c.get(f'/api/v1/boletos/{reserva}/descarga').status_code == 200
    assert c.get('/api/v1/panel/manifiesto').json()[0]['bus'].startswith('2 ·')
    with sessions() as db:
        assert db.get(Reserva, reserva).bus_asignado_id == 2


@pytest.mark.skipif(not __import__('os').getenv('TEST_DATABASE_URL', '').startswith('mysql'),
                    reason='Requiere MySQL para bloqueos entre ventas concurrentes')
def test_chofer_y_ayudante_compiten_por_ultimo_asiento(entorno, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from fastapi.testclient import TestClient
    from app.api.dependencies import get_current_user
    c, sessions, estado = entorno
    monkeypatch.setattr('app.api.routes.paneles.hora_operativa', lambda: datetime.combine(hoy(), time(12)))
    with sessions() as db:
        db.get(Bus, 1).capacidad_asientos = 1
        db.add(Usuario(id=6, nombre='Ayudante', correo='ayudante@test.ec', rol='ayudante', cooperativa_id=1))
        db.flush()
        db.add(Jornada(bus_id=1, frecuencia_id=1, fecha=hoy(), chofer_id=3, ayudante_id=6))
        db.commit()
    # Una identidad por conexión, sin cambiar estado compartido entre solicitudes.
    from fastapi import Request
    def personal(request: Request):
        with sessions() as db:
            return db.get(Usuario, int(request.headers['x-test-user']))
    c.app.dependency_overrides[get_current_user] = personal
    barrera = Barrier(2)
    def vender(uid):
        with TestClient(c.app) as cliente:
            barrera.wait(timeout=10)
            return cliente.post(URL, headers={'x-test-user': str(uid)}, json={
                'frecuencia_id': 1, 'fecha_viaje': str(hoy()), 'origen_orden': 1, 'destino_orden': 2,
                'clave_operacion': f'bus21-concurrencia-{uid:04}',
                'pasajeros': [{'pasajero_nombre': 'Pasajero de prueba', 'pasajero_cedula': '1710034065'}]})
    with ThreadPoolExecutor(max_workers=2) as pool:
        respuestas = list(pool.map(vender, [3, 6]))
    assert sorted(r.status_code for r in respuestas) == [201, 409]
    with sessions() as db:
        for modelo in (Reserva, Pago, Boleto, Abordaje):
            assert db.scalar(select(func.count()).select_from(modelo)) == 1
