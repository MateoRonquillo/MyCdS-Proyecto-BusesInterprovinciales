"""Regresiones de los flujos de la release; MySQL opcional con TEST_DATABASE_URL."""
import base64
import os
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.api.routes import reservas as reservas_route
from app.api.routes.boletos import entregar_boletos
from app.db.database import Base, get_db
from app.main import create_app
from app.models.core_models import Abordaje, Boleto, Bus, Cooperativa, Frecuencia, Jornada, Parada, Reserva, Ruta, Usuario
from app.services.operacion import hoy


@pytest.fixture
def entorno():
    url = os.getenv("TEST_DATABASE_URL", "sqlite://")
    if not url.startswith('sqlite'):
        from sqlalchemy.engine import make_url
        nombre = make_url(url).database or ''
        if not nombre.endswith(('_integration_test', '_release_test')):
            pytest.fail('TEST_DATABASE_URL debe señalar una base desechable con sufijo _integration_test o _release_test')
    engine = create_engine(url, **({"connect_args": {"check_same_thread": False}, "poolclass": StaticPool} if url.startswith("sqlite") else {}))
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def fk_on(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, autoflush=False)
    with sessions() as db:
        db.add_all([Cooperativa(id=1, nombre="Cooperativa A"), Cooperativa(id=2, nombre="Cooperativa B")])
        db.commit()
        db.add_all([Usuario(id=1, nombre="Cliente", correo="cliente@test.ec", cedula="1710034065", rol="cliente"),
            Usuario(id=2, nombre="Oficinista", correo="oficina@test.ec", cedula="1710034066", rol="oficinista"),
            Usuario(id=3, nombre="Chofer", correo="chofer@test.ec", cedula="1710034067", rol="chofer", cooperativa_id=1),
            Usuario(id=4, nombre="Gestor", correo="gestor@test.ec", cedula="1710034068", rol="cooperativa", cooperativa_id=1),
            Usuario(id=5, nombre="Administrador", correo="admin@test.ec", cedula="1710034069", rol="admin")])
        db.add_all([Bus(id=1, placa="AAA-0001", numero_disco="1", cooperativa_id=1, capacidad_asientos=10, chasis="Volvo", carroceria="Prueba", asientos_vip="1,2"),
            Bus(id=2, placa="BBB-0002", numero_disco="2", cooperativa_id=2, capacidad_asientos=10)])
        db.add(Ruta(id=1, origen="Quito", destino="Cuenca", duracion_estimada_horas=8))
        db.commit()
        db.add(Parada(ruta_id=1, orden=1, ciudad="Latacunga", minutos=90, proporcion_tarifa=0.25))
        db.add(Frecuencia(id=1, ruta_id=1, bus_id=1, hora_salida=time(10), precio=20, resolucion_ant="TEST"))
        db.commit()
    app = create_app()
    estado = {"usuario": 1}
    def get_session():
        with sessions() as db:
            yield db
    def get_user():
        with sessions() as db:
            return db.get(Usuario, estado["usuario"])
    app.dependency_overrides[get_db] = get_session
    app.dependency_overrides[get_current_user] = get_user
    with TestClient(app) as client:
        yield client, sessions, estado
    Base.metadata.drop_all(engine)
    engine.dispose()


def reservar(c, **datos):
    return c.post('/api/v1/reservas', json={"frecuencia_id": 1, "fecha_viaje": str(hoy()), "asiento": 1,
        "pasajero_nombre": "Pasajero", "pasajero_cedula": "1710034065", **datos})


def imagen():
    out = BytesIO()
    Image.new("RGB", (10, 10), "white").save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def test_chofer_vende_lote_durante_su_salida(entorno, monkeypatch):
    c, sessions, estado = entorno
    monkeypatch.setattr("app.api.routes.paneles.hora_operativa", lambda: datetime.combine(hoy(), time(12)))
    with sessions() as db:
        db.get(Bus, 1).chofer_id = 3
        db.commit()
    estado["usuario"] = 3
    url = "/api/v1/ventas/en-ruta"
    assert c.get(url).json()[0]["origen_actual"] == 1
    datos = {"frecuencia_id": 1, "fecha_viaje": str(hoy()), "origen_orden": 1, "destino_orden": 2,
             "clave_operacion": "venta-en-ruta-prueba-001", "pasajeros": [
                 {"pasajero_nombre": "Pasajera uno", "pasajero_cedula": "1710034065"},
                 {"pasajero_nombre": "Pasajera dos", "pasajero_cedula": "1710034073"}]}
    assert c.post(url, json={**datos, "origen_orden": 0}).status_code == 422
    venta = c.post(url, json=datos)
    assert venta.status_code == 201
    assert venta.json()["total"] == 30
    assert len({b["asiento"] for b in venta.json()["boletos"]}) == 2
    assert c.post(url, json=datos).json() == venta.json()
    reservas = {b["reserva_id"] for b in venta.json()["boletos"]}
    manifiesto = c.get("/api/v1/panel/manifiesto?frecuencia_id=1").json()
    assert {r["reserva_id"] for r in manifiesto if r["abordado_en"]} == reservas
    with sessions() as db:
        abordajes = db.execute(select(Abordaje.registrado_por_id, Boleto.codigo).join(Boleto)
            .where(Boleto.reserva_id.in_(reservas))).all()
    assert [usuario for usuario, _ in abordajes] == [3, 3]
    assert c.post("/api/v1/boletos/abordar", json={"codigo": abordajes[0].codigo}).status_code == 409
    pasajeros_invalidos = [datos["pasajeros"][0], {**datos["pasajeros"][1], "pasajero_cedula": "0000000000"}]
    lote_invalido = c.post(url, json={**datos, "clave_operacion": "venta-en-ruta-prueba-003",
        "pasajeros": pasajeros_invalidos})
    assert lote_invalido.status_code == 422
    assert c.get("/api/v1/panel/manifiesto?frecuencia_id=1").json() == manifiesto
    completa = c.post(url, json={**datos,"clave_operacion": "venta-en-ruta-prueba-002","tarifa_completa": True})
    assert completa.json()["total"] == 40
    estado["usuario"] = 2
    assert c.post(url, json=datos).status_code == 403


def test_chofer_vende_para_sus_salidas_del_dia(entorno, monkeypatch):
    c, sessions, estado = entorno
    inicio = hoy()
    ahora = datetime.combine(inicio, time(8))
    monkeypatch.setattr("app.api.routes.paneles.hora_operativa", lambda: ahora)
    with sessions() as db:
        db.get(Bus, 1).chofer_id = 3
        db.add(Frecuencia(id=2, ruta_id=1, bus_id=2, hora_salida=time(8), precio=20))
        db.commit()
    estado["usuario"] = 3
    url = "/api/v1/ventas/en-ruta"
    salidas = c.get(url).json()
    assert [(s["frecuencia_id"], s["fecha_viaje"], s["estado"], s["origen_actual"]) for s in salidas] == [
        (1, str(inicio), "PROGRAMADA", 0),
    ]
    datos = {"frecuencia_id": 1, "fecha_viaje": str(inicio), "origen_orden": 0, "destino_orden": 2,
        "clave_operacion": "venta-del-dia-prueba-001", "pasajeros": [
            {"pasajero_nombre": "Pasajera de prueba", "pasajero_cedula": "1710034065"}]}
    for dias in (-1, 1):
        assert c.post(url, json={**datos, "fecha_viaje": str(inicio + timedelta(days=dias))}).status_code == 409
    assert c.post(url, json={**datos, "frecuencia_id": 2}).status_code == 403
    assert c.post(url, json=datos).status_code == 201
    ahora = datetime.combine(inicio, time(20))
    assert c.get(url).json()[0]["estado"] == "FINALIZADA"
    assert c.post(url, json={**datos, "clave_operacion": "venta-del-dia-prueba-002"}).status_code == 409


def test_consulta_pasajero_por_cedula_para_cliente_y_ventanilla(entorno):
    c, sessions, estado = entorno
    with sessions() as db:
        db.add(Usuario(nombre="Pasajera Registrada", correo="pasajera@test.ec", cedula="1710034073", rol="cliente"))
        db.add(Usuario(nombre="Pasajero Inactivo", correo="inactivo@test.ec", cedula="1700000001", rol="cliente", activo=False))
        db.add(Usuario(nombre="Pasajero Registrado", correo="otro-pasajero@test.ec", cedula="3000000004", rol="cliente"))
        db.commit()
    url = "/api/v1/auth/pasajero-registrado"
    datos = {"cedula": "1710034073"}
    for usuario in (1, 2, 5):
        estado["usuario"] = usuario
        encontrado = c.post(url, json=datos)
        assert encontrado.status_code == 200
        esperado = {"nombre": "Pasajera Registrada"}
        if usuario == 1:
            esperado["correo"] = "pasajera@test.ec"
        assert encontrado.json() == esperado
        assert encontrado.headers["cache-control"] == "no-store"
    assert c.post(url, json={"cedula": "1700000001"}).status_code == 404
    assert c.post(url, json={"cedula": "123"}).status_code == 422
    estado["usuario"] = 1
    assert c.post(url, json={"cedula": " 3000000004 "}).json()["correo"] == "otro-pasajero@test.ec"
    estado["usuario"] = 3
    assert c.post(url, json=datos).status_code == 403


def test_compra_en_lote_expiracion_y_transferencia(entorno):
    c, sessions, estado = entorno
    url = "/api/v1/reservas/lote"
    pasajero = {"frecuencia_id": 1, "fecha_viaje": str(hoy())}
    lote = {"pasajeros": [{**pasajero, "asiento": n} for n in (1, 2)]}
    antes = datetime.now(timezone.utc)
    compra = c.post(url, json=lote)
    assert compra.status_code == 201
    primera, segunda = compra.json()
    vence = datetime.fromisoformat(primera["vence_en"])
    assert timedelta(minutes=4, seconds=58) <= vence - antes <= timedelta(minutes=5, seconds=2)
    assert primera["vence_en"] == segunda["vence_en"]
    # El primer asiento libre del segundo lote no se guarda si el siguiente ya está ocupado.
    assert c.post(url, json={"pasajeros": [{**pasajero, "asiento": n} for n in (3, 2)]}).status_code == 409
    assert len(c.get("/api/v1/reservas").json()) == 2

    ids = [primera["id"], segunda["id"]]
    pago = dict(reserva_ids=ids, metodo_pago="TRANSFERENCIA", monto=40, referencia="PRUEBA-LOTE", comprobante=imagen())
    assert c.post("/api/v1/pagos/lote", json={**pago, "monto": 20}).status_code == 422
    envio = c.post("/api/v1/pagos/lote", json=pago)
    assert envio.status_code == 201
    assert [p["monto_lote"] for p in envio.json()] == [40, 40]
    vencida = c.post("/api/v1/reservas", json={**pasajero, "asiento": 4})
    assert vencida.status_code == 201
    id_vencida = vencida.json()["id"]
    with sessions() as db:
        for reserva_id in [*ids, id_vencida]:
            db.get(Reserva, reserva_id).vence_en = (antes - timedelta(seconds=1)).replace(tzinfo=None)
        db.commit()

    disponibilidad = c.get(f"/api/v1/reservas/disponibilidad/1?fecha={hoy()}").json()
    assert disponibilidad["asientos_ocupados"] == [1, 2]
    assert c.post("/api/v1/pagos", json={
        "reserva_id": id_vencida, "metodo_pago": "TRANSFERENCIA", "monto": 20,
        "referencia": "FUERA-DE-PLAZO", "comprobante": imagen(),
    }).status_code == 409
    assert c.post("/api/v1/reservas", json={**pasajero, "asiento": 4}).status_code == 201
    estado["usuario"] = 5
    assert c.post(f"/api/v1/pagos/{envio.json()[0]['id']}/aprobar").status_code == 200
    assert all(c.get(f"/api/v1/reservas/{reserva_id}").json()["estado"] == "CONFIRMADA" for reserva_id in ids)


def test_cinco_boletos_se_revisan_juntos_y_salen_en_un_correo(entorno, monkeypatch):
    c, sessions, estado = entorno
    smtp = MagicMock()
    monkeypatch.setenv("SMTP_ENABLED", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    monkeypatch.setenv("SMTP_FROM", "boletos@test.ec")
    monkeypatch.setenv("SMTP_SECURITY", "none")
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.setattr("app.api.routes.boletos.SessionLocal", sessions)
    monkeypatch.setattr("app.services.correo.smtplib.SMTP", lambda *args, **kwargs: smtp)
    pasajeros = [{"frecuencia_id": 1, "fecha_viaje": str(hoy()), "asiento": n} for n in range(1, 6)]
    pasajeros[-1].update(tipo_pasajero="ADULTO_MAYOR", pasajero_cedula="1710034073")
    compra = c.post("/api/v1/reservas/lote", json={"pasajeros": pasajeros})
    assert compra.status_code == 201
    reservas = compra.json()
    compra_id = reservas[0]["compra_id"]
    assert compra_id and {r["compra_id"] for r in reservas} == {compra_id}
    ids = [r["id"] for r in reservas]
    datos = dict(metodo_pago="TRANSFERENCIA", referencia="DEMO-CINCO", comprobante=imagen())
    assert c.post("/api/v1/pagos", json={**datos, "reserva_id": ids[0], "monto": 20}).status_code == 422
    datos.update(reserva_ids=ids, monto=90)
    envio = c.post("/api/v1/pagos/lote", json=datos)
    assert envio.status_code == 201
    pagos = envio.json()
    assert pagos[0]["lote_id"] and len({p["lote_id"] for p in pagos}) == 1
    assert c.delete(f"/api/v1/reservas/{ids[0]}").status_code == 409
    estado["usuario"] = 2
    assert c.post(f"/api/v1/pagos/{pagos[1]['id']}/rechazar", json={"motivo": "Comprobante ilegible"}).status_code == 200
    assert {c.get(f"/api/v1/pagos/{p['id']}").json()["estado"] for p in pagos} == {"RECHAZADO"}
    estado["usuario"] = 1
    assert {c.get(f"/api/v1/reservas/{reserva_id}").json()["estado"] for reserva_id in ids} == {"PENDIENTE"}
    pagos = c.post("/api/v1/pagos/lote", json=datos).json()
    estado["usuario"] = 2
    revision = f"/api/v1/pagos/{pagos[2]['id']}/aprobar"
    assert c.post(revision).status_code == 422
    smtp.send_message.assert_not_called()
    assert c.post(revision, json={"descuento_verificado": True}).status_code == 200
    assert c.post(f"/api/v1/pagos/{pagos[0]['id']}/aprobar").status_code == 409
    smtp.send_message.assert_called_once()
    correo = smtp.send_message.call_args.args[0]
    assert correo["To"] == "cliente@test.ec"
    adjuntos = {a.get_filename(): a for a in correo.iter_attachments()}
    assert set(adjuntos) == {f"boleto-{r}.pdf" for r in ids}
    for reserva_id in ids:
        pdf = c.get(f"/api/v1/boletos/{reserva_id}/descarga")
        adjunto = adjuntos[f"boleto-{reserva_id}.pdf"]
        assert adjunto.get_content_type() == "application/pdf"
        assert pdf.status_code == 200 and pdf.content == adjunto.get_payload(decode=True)
    assert all(c.get(f"/api/v1/reservas/{reserva_id}").json()["estado"] == "CONFIRMADA" for reserva_id in ids)
    with sessions() as db:
        assert len(list(db.scalars(select(Boleto).where(Boleto.reserva_id.in_(ids))))) == 5


def test_boletos_de_pasajeros_se_envian_a_sus_correos(entorno, monkeypatch):
    c, sessions, estado = entorno
    smtp = MagicMock()
    fallido = "tercero@test.ec"

    def enviar(mensaje):
        if mensaje["To"] == fallido:
            raise OSError("Servidor de correo no disponible")

    smtp.send_message.side_effect = enviar
    monkeypatch.setenv("SMTP_ENABLED", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    monkeypatch.setenv("SMTP_FROM", "boletos@test.ec")
    monkeypatch.setenv("SMTP_SECURITY", "none")
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.setattr("app.api.routes.boletos.SessionLocal", sessions)
    monkeypatch.setattr("app.services.correo.smtplib.SMTP", lambda *args, **kwargs: smtp)

    pasajeros = [
        {"frecuencia_id": 1, "fecha_viaje": str(hoy()), "asiento": asiento, "pasajero_correo": correo}
        for asiento, correo in enumerate((" CLIENTE@TEST.EC ", "segundo@test.ec", fallido), 1)
    ]
    con_correo_invalido = [{**pasajeros[0], "pasajero_correo": "uno@test.ec,dos@test.ec"}]
    assert c.post("/api/v1/reservas/lote", json={"pasajeros": con_correo_invalido}).status_code == 422
    compra = c.post("/api/v1/reservas/lote", json={"pasajeros": pasajeros})
    assert compra.status_code == 201, compra.text
    ids = [r["id"] for r in compra.json()]
    pago = c.post("/api/v1/pagos/lote", json={"reserva_ids": ids, "monto": 60,
        "metodo_pago": "TRANSFERENCIA", "referencia": "DEMO-CORREOS", "comprobante": imagen()})
    assert pago.status_code == 201
    estado["usuario"] = 2
    assert c.post(f"/api/v1/pagos/{pago.json()[0]['id']}/aprobar").status_code == 200

    correos = [llamada.args[0] for llamada in smtp.send_message.call_args_list]
    recibidos = {str(m["To"]): [a.get_filename() for a in m.iter_attachments()] for m in correos}
    assert recibidos == {"cliente@test.ec": [f"boleto-{r}.pdf" for r in ids],
                         "segundo@test.ec": [f"boleto-{ids[1]}.pdf"], fallido: [f"boleto-{ids[2]}.pdf"]}
    assert len(correos) == 3

    smtp.send_message.reset_mock(side_effect=True)
    with sessions() as db:
        entregar_boletos(db, ids)
        entregar_boletos(db, ids)
    smtp.send_message.assert_called_once()
    reenvio = smtp.send_message.call_args.args[0]
    assert str(reenvio["To"]) == fallido
    assert [a.get_filename() for a in reenvio.iter_attachments()] == [f"boleto-{ids[2]}.pdf"]


def test_tramos_no_superpuestos_y_cancelacion(entorno):
    c, sessions, estado = entorno
    uno = reservar(c, origen_orden=0, destino_orden=1)
    dos = reservar(c, origen_orden=1, destino_orden=2)
    assert uno.status_code == dos.status_code == 201
    assert uno.json()['precio'] == 5
    assert dos.json()['precio'] == 15
    assert reservar(c).status_code == 409
    consulta = c.get('/api/v1/reservas/disponibilidad/1', params={"fecha": str(hoy()), "origen_orden": 0, "destino_orden": 1}).json()
    assert consulta['asientos_ocupados'] == [1]
    assert consulta['mapa_asientos'][0]['tipo'] == 'VIP'
    assert c.delete(f"/api/v1/reservas/{uno.json()['id']}").status_code == 204
    assert reservar(c, origen_orden=0, destino_orden=1).status_code == 201
    history = c.get('/api/v1/reservas/historial').json()
    assert any(r['origen'] == 'Latacunga' and r['destino'] == 'Cuenca' for r in history)


def test_cancelacion_usa_fecha_de_ecuador_y_no_zona_del_servidor(entorno, monkeypatch):
    c, _, _ = entorno
    reserva = reservar(c)
    assert reserva.status_code == 201

    class FechaServidor(date):
        @classmethod
        def today(cls):
            return hoy() + timedelta(days=1)

    monkeypatch.setattr(reservas_route, "date", FechaServidor)

    assert c.delete(f"/api/v1/reservas/{reserva.json()['id']}").status_code == 204


def test_busqueda_tarifa_y_filtros_reales(entorno):
    c, _, _ = entorno
    params = dict(origen="Latacunga", destino="Cuenca", fecha=str(hoy()), tipo_asiento="VIP", chasis="volvo", tipo_viaje="CON_PARADAS")
    r = c.get('/api/v1/viajes', params=params)
    assert r.status_code == 200
    v = r.json()['items'][0]
    assert v['precio'] == 15 and v['asientos_disponibles'] == 2
    assert v['hora_salida'] == '11:30'
    assert c.get('/api/v1/viajes', params={**params, 'chasis':'inexistente'}).json()['total'] == 0
    tarifa = c.post('/api/v1/tarifas/calcular', json={"frecuencia_id":1,"origen_orden":1,"destino_orden":2,"cantidad_pasajeros":2}).json()
    assert tarifa['total'] == 30
    assert reservar(c, origen_orden=2, destino_orden=1).status_code == 422


def test_pago_revision_boleto_y_abordaje_unico(entorno, monkeypatch):
    c, sessions, estado = entorno
    smtp = MagicMock()
    monkeypatch.setenv("SMTP_ENABLED", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    monkeypatch.setenv("SMTP_FROM", "boletos@test.ec")
    monkeypatch.setenv("SMTP_SECURITY", "none")
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.setattr("app.api.routes.boletos.SessionLocal", sessions)
    monkeypatch.setattr("app.services.correo.smtplib.SMTP", lambda *args, **kwargs: smtp)
    r = reservar(c).json()
    body = dict(reserva_id=r['id'], metodo_pago='TRANSFERENCIA', monto=20, referencia='REF-1', comprobante=imagen())
    pago = c.post('/api/v1/pagos', json=body)
    assert pago.status_code == 201, pago.text
    assert c.post('/api/v1/pagos', json=body).status_code == 409
    assert c.get(f"/api/v1/boletos/{r['id']}/qr").status_code == 409
    assert c.post(f"/api/v1/pagos/{pago.json()['id']}/aprobar").status_code == 403
    estado['usuario'] = 2
    assert c.get(f"/api/v1/pagos/{pago.json()['id']}/comprobante").json()['comprobante'] == imagen()
    assert c.post(f"/api/v1/pagos/{pago.json()['id']}/aprobar").status_code == 200
    assert c.post(f"/api/v1/pagos/{pago.json()['id']}/aprobar").status_code == 409
    estado['usuario'] = 1
    assert c.get(f"/api/v1/boletos/{r['id']}/qr").headers['content-type'] == 'image/png'
    pdf = c.get(f"/api/v1/boletos/{r['id']}/descarga")
    nombre = f"boleto-{r['id']}.pdf"
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["content-disposition"] == f'attachment; filename="{nombre}"'
    assert pdf.headers["cache-control"] == "no-store"
    smtp.send_message.assert_called_once()
    correo = smtp.send_message.call_args.args[0]
    assert correo["To"] == "cliente@test.ec"
    adjunto, = correo.iter_attachments()
    assert adjunto.get_content_type() == "application/pdf"
    assert adjunto.get_filename() == nombre
    assert adjunto.get_payload(decode=True) == pdf.content
    assert c.post(f"/api/v1/boletos/{r['id']}/correo").status_code == 404
    with sessions() as db:
        codigo = db.scalar(select(Boleto.codigo).where(Boleto.reserva_id == r['id']))
    assert c.post('/api/v1/boletos/abordar', json={'codigo':codigo}).status_code == 403
    estado['usuario'] = 3
    assert c.post('/api/v1/boletos/abordar', json={'codigo':codigo}).status_code == 201
    assert c.post('/api/v1/boletos/abordar', json={'codigo':codigo}).status_code == 409
    with sessions() as db:
        assert len(list(db.scalars(select(Abordaje)))) == 1
    estado['usuario'] = 1
    assert any('Abordaje' in n['mensaje'] for n in c.get('/api/v1/notificaciones').json())


def test_comprobantes_invalidos_y_efectivo_restringido(entorno):
    c, _, _ = entorno
    r = reservar(c).json()
    body = dict(reserva_id=r['id'], metodo_pago='TRANSFERENCIA', monto=20, referencia='REF')
    assert c.post('/api/v1/pagos', json=body).status_code == 422
    assert c.post('/api/v1/pagos', json={**body, 'comprobante':'data:image/png;base64,AAAA'}).status_code == 422
    assert c.post('/api/v1/pagos', json={**body, 'metodo_pago':'EFECTIVO'}).status_code == 403
    assert c.post('/api/v1/pagos', json={**body, 'monto':1, 'comprobante':imagen()}).status_code == 422


def test_rechazo_reintento_y_descuento_con_revision(entorno):
    c, _, estado = entorno
    assert reservar(c, tipo_pasajero='ADULTO_MAYOR', pasajero_cedula='0000000000').status_code == 422
    r = reservar(c, tipo_pasajero='ADULTO_MAYOR').json()
    assert r['precio'] == 10
    body = dict(reserva_id=r['id'], metodo_pago='DEPOSITO', monto=10, referencia='DEP', comprobante=imagen())
    pago = c.post('/api/v1/pagos', json=body).json()
    estado['usuario'] = 2
    assert c.post(f"/api/v1/pagos/{pago['id']}/aprobar").status_code == 422
    assert c.post(f"/api/v1/pagos/{pago['id']}/rechazar", json={'motivo':'Comprobante ilegible'}).status_code == 200
    estado['usuario'] = 1
    nuevo = c.post('/api/v1/pagos', json=body).json()
    estado['usuario'] = 2
    assert c.post(f"/api/v1/pagos/{nuevo['id']}/aprobar", json={'descuento_verificado':True}).status_code == 200


def test_aislamiento_cooperativa_y_baja_logica(entorno):
    c, _, estado = entorno
    assert c.get('/api/v1/buses').status_code == 403
    estado['usuario'] = 4
    assert [b['id'] for b in c.get('/api/v1/buses').json()] == [1]
    assert c.delete('/api/v1/buses/2').status_code == 403
    assert c.post('/api/v1/frecuencias', json={'ruta_id':1,'bus_id':2,'hora_salida':'12:00','precio':20,'resolucion_ant':'TEST'}).status_code == 403
    assert c.put('/api/v1/configuracion', json={'nombre':'Ajeno','color_principal':'#000000'}).status_code == 403
    assert c.delete('/api/v1/buses/1').status_code == 204
    assert reservar(c).status_code in {403,409}


def test_hoja_trabajo_y_dia_parada(entorno):
    c, _, estado = entorno
    estado['usuario'] = 4
    jornada = c.post('/api/v1/jornadas', json={'fecha':str(hoy()),'bus_id':1,'frecuencia_id':None})
    assert jornada.status_code == 201
    assert c.post('/api/v1/jornadas', json={'fecha':str(hoy()),'bus_id':1,'frecuencia_id':1}).status_code == 409
    assert c.get('/api/v1/viajes', params={'origen':'Quito','destino':'Cuenca','fecha':str(hoy())}).json()['total'] == 0
    estado['usuario'] = 1
    assert reservar(c).status_code == 409
    estado['usuario'] = 4
    assert c.delete(f"/api/v1/jornadas/{jornada.json()['id']}").status_code == 204
    estado['usuario'] = 1
    assert reservar(c).status_code == 201
    estado['usuario'] = 4
    assert c.post('/api/v1/jornadas', json={'fecha':str(hoy()),'bus_id':1,'frecuencia_id':None}).status_code == 409


def test_boleto_ajeno_cooperativa_y_fecha(entorno):
    c, sessions, estado = entorno
    r = reservar(c).json()
    estado['usuario'] = 2
    p = c.post('/api/v1/pagos', json={'reserva_id':r['id'],'metodo_pago':'EFECTIVO','monto':20}).json()
    c.post(f"/api/v1/pagos/{p['id']}/aprobar")
    with sessions() as db:
        codigo = db.scalar(select(Boleto.codigo))
        chofer = db.get(Usuario, 3)
        chofer.cooperativa_id = 2
        db.commit()
    estado['usuario'] = 3
    assert c.post('/api/v1/boletos/abordar', json={'codigo':codigo}).status_code == 403
    assert c.get(f"/api/v1/boletos/{r['id']}/qr").status_code == 403
    with sessions() as db:
        db.get(Usuario, 3).cooperativa_id = 1
        db.get(Reserva, r['id']).fecha_viaje = hoy() + timedelta(days=1)
        db.commit()
    assert c.post('/api/v1/boletos/abordar', json={'codigo':codigo}).status_code == 409


def test_configuracion_catalogos_y_proteccion_itinerario(entorno):
    c, _, estado = entorno
    estado['usuario'] = 5
    nueva = {'nombre':'Nueva cooperativa','color_principal':'#123456'}
    assert c.post('/api/v1/cooperativas', json=nueva).status_code == 201
    assert c.post('/api/v1/cooperativas', json=nueva).status_code == 409
    assert c.put('/api/v1/configuracion', json={'nombre':'Mi sistema','color_principal':'#123456','soporte':'soporte@test.ec'}).status_code == 200
    assert c.get('/api/v1/configuracion').json()['nombre'] == 'Mi sistema'
    assert c.put('/api/v1/rutas/1', json={'origen':'Quito','destino':'Loja','duracion_estimada_horas':8}).status_code == 409
    assert c.post('/api/v1/rutas', json={'origen':'Quito','destino':'Quito','duracion_estimada_horas':8}).status_code == 422
    assert c.post('/api/v1/frecuencias', json={'ruta_id':1,'bus_id':1,'hora_salida':'12:00','precio':20}).status_code == 422
    estado['usuario'] = 1
    n = reservar(c).json()
    avisos = c.get('/api/v1/notificaciones').json()
    assert avisos
    assert c.patch(f"/api/v1/notificaciones/{avisos[0]['id']}/leer").status_code == 204
    assert c.get('/api/v1/notificaciones').json()[0]['leida'] is True


@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL', '').startswith('mysql'), reason='Requiere MySQL para verificar bloqueos entre conexiones')
def test_concurrencia_no_duplica_asiento_ni_boleto(entorno):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    c, sessions, estado = entorno
    barrera = Barrier(2)
    def intentar(_):
        barrera.wait(timeout=10)
        return reservar(c).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = sorted(pool.map(intentar, range(2)))
    assert resultados == [201, 409]
    with sessions() as db:
        reserva_id = db.scalar(select(Reserva.id))
    estado['usuario'] = 2
    pago = c.post('/api/v1/pagos', json={'reserva_id':reserva_id,'metodo_pago':'EFECTIVO','monto':20}).json()
    barrera = Barrier(2)
    def aprobar(_):
        barrera.wait(timeout=10)
        return c.post(f"/api/v1/pagos/{pago['id']}/aprobar").status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(aprobar, range(2))) == [200, 409]
    with sessions() as db:
        assert len(list(db.scalars(select(Boleto)))) == 1


def crear_bus(c, datos, **opciones):
    cuentas = {
        rol: {"nombre": f"{rol.title()} de prueba", "correo": f"{rol}.{uuid4().hex}@test.ec",
              "password": "contraseña segura de prueba"}
        for rol in ("chofer", "ayudante")
    }
    return c.post("/api/v1/buses", json={**cuentas, **datos}, **opciones)



def test_recuperacion_envia_enlace_de_un_solo_uso(entorno, monkeypatch):
    c, _, _ = entorno
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    monkeypatch.setenv("SMTP_FROM", "boletos@test.ec")
    monkeypatch.setenv("PUBLIC_WEB_URL", "https://pasajes.test")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters")
    correos = []
    monkeypatch.setattr("app.api.routes.auth.enviar_correo", lambda *args: correos.append(args))
    url = "/api/v1/auth/recuperar"
    desconocido = c.post(url, json={"correo": "ausente@test.ec"})
    conocido = c.post(url, json={"correo": "cliente@test.ec"})
    assert conocido.status_code == desconocido.status_code == 202
    assert conocido.json() == desconocido.json()
    c.post(url, json={"correo": "cliente@test.ec"})
    assert len(correos) == 1 and correos[0][0] == "cliente@test.ec"
    token = correos[0][2].split("restablecer-contrasena#")[1].splitlines()[0]
    entrada = {"token": token, "nueva": "contraseña nueva de prueba"}
    assert c.post("/api/v1/auth/restablecer", json=entrada).status_code == 204
    assert c.post("/api/v1/auth/restablecer", json=entrada).status_code == 400
    assert c.post("/api/v1/auth/login", json={"correo":"cliente@test.ec", "password": entrada["nueva"]}).status_code == 200



def test_cambiar_contrasena_verifica_la_actual_y_actualiza_el_acceso(entorno, monkeypatch):
    from app.services.auth import password_hash

    c, sessions, estado = entorno
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters")
    estado["usuario"] = 4
    actual, nueva = "Original segura 123", "Nueva segura 456"
    with sessions() as db:
        db.get(Usuario, 4).password_hash = password_hash.hash(actual)
        db.commit()
    url = "/api/v1/auth/me/contrasena"
    assert c.put(url, json={"actual": "incorrecta", "nueva": nueva}).status_code == 400
    assert c.put(url, json={"actual": actual, "nueva": actual}).status_code == 422
    assert c.put(url, json={"actual": actual, "nueva": "corta"}).status_code == 422
    assert c.put(url, json={"actual": actual, "nueva": nueva}).status_code == 204
    login = "/api/v1/auth/login"
    assert c.post(login, json={"correo": "gestor@test.ec", "password": actual}).status_code == 401
    assert c.post(login, json={"correo": "gestor@test.ec", "password": nueva}).status_code == 200
    correo_url = "/api/v1/auth/me/correo"
    assert c.put(correo_url, json={"correo": "nuevo@test.ec", "actual": actual}).status_code == 400
    assert c.put(correo_url, json={"correo": "CLIENTE@test.ec", "actual": nueva}).status_code == 409
    cambio = c.put(correo_url, json={"correo": "NUEVO@test.ec", "actual": nueva})
    assert cambio.status_code == 200
    assert cambio.json()["correo"] == "nuevo@test.ec"
    assert c.post(login, json={"correo": "gestor@test.ec", "password": nueva}).status_code == 401
    assert c.post(login, json={"correo": "nuevo@test.ec", "password": nueva}).status_code == 200



def test_administrador_gestiona_cuentas_de_oficinista(entorno, monkeypatch):
    c, _, estado = entorno
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters")
    url = "/api/v1/oficinistas"
    datos = {"nombre": "Oficina nueva", "correo": "VENTANILLA@test.ec", "password": "frase segura de oficina"}
    estado["usuario"] = 4
    assert c.post(url, json=datos).status_code == 403
    estado["usuario"] = 5
    assert c.post(url, json={**datos, "password": None}).status_code == 422
    alta = c.post(url, json=datos)
    assert alta.status_code == 201
    ficha = alta.json()
    assert set(ficha) == {"id", "nombre", "correo", "activo"}
    assert ficha["correo"] == "ventanilla@test.ec"
    cuenta = f"{url}/{ficha['id']}"
    assert c.put(f"{url}/1", json={**datos, "password": None}).status_code == 404
    assert c.put(cuenta, json={**datos, "nombre": "Oficina editada", "password": None}).status_code == 200
    login = {"correo": ficha["correo"], "password": datos["password"]}
    assert c.post("/api/v1/auth/login", json=login).json()["usuario"]["rol"] == "oficinista"
    assert c.delete(cuenta).status_code == 204
    assert c.post("/api/v1/auth/login", json=login).status_code == 401
    assert c.put(cuenta, json={**datos, "activo": True, "password": None}).status_code == 200
    assert c.post("/api/v1/auth/login", json=login).status_code == 200



def test_alta_atomica_y_perfil_de_cooperativa(entorno, monkeypatch):
    c, sessions, estado = entorno
    monkeypatch.setenv("JWT_SECRET_KEY", "clave-exclusiva-de-pruebas-de-cooperativas")
    alta = {
        "nombre": "Nueva cooperativa",
        "color_principal": "#123456",
        "administrador": {
            "nombre": "Persona Gestora",
            "correo": "Nueva.Gestora@test.ec",
            "cedula": "1710034073",
            "password": "clave-inicial-pruebas",
        },
    }
    estado["usuario"] = 4
    assert c.post("/api/v1/cooperativas", json=alta).status_code == 403
    estado["usuario"] = 5
    assert c.post("/api/v1/cooperativas", json={"nombre": alta["nombre"], "ruc": "invalido"}).status_code == 422
    creada = c.post("/api/v1/cooperativas", json=alta)
    assert creada.status_code == 201
    cooperativa_id = creada.json()["id"]
    assert "administrador" not in creada.json()
    assert c.post("/api/v1/cooperativas", json={**alta, "nombre": "Alta duplicada"}).status_code == 409
    with sessions() as db:
        assert db.scalar(select(Cooperativa).where(Cooperativa.nombre == "Alta duplicada")) is None
        usuario = db.scalar(select(Usuario).where(Usuario.correo == "nueva.gestora@test.ec"))
        assert usuario.cooperativa_id == cooperativa_id
        assert usuario.password_hash != alta["administrador"]["password"]

    login = c.post("/api/v1/auth/login", json={
        "correo": alta["administrador"]["correo"],
        "password": alta["administrador"]["password"],
    })
    assert login.status_code == 200
    assert login.json()["usuario"]["rol"] == "cooperativa"
    del c.app.dependency_overrides[get_current_user]
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert c.get("/api/v1/mi-cooperativa", headers=headers).json()["id"] == cooperativa_id
    perfil = {
        "nombre": alta["nombre"], "logo_url": "https://example.test/logo.png", "color_principal": "#445566",
        "telefono": "+593 99 123 4567", "correo_contacto": "contacto@test.ec", "direccion": "Terminal",
    }
    editada = c.put("/api/v1/mi-cooperativa", json=perfil, headers=headers)
    assert editada.status_code == 200
    assert all(editada.json()[campo] == valor for campo, valor in perfil.items())
    assert c.put("/api/v1/mi-cooperativa", json={**perfil, "activo": False}, headers=headers).status_code == 422
    assert c.put("/api/v1/cooperativas/1", json=perfil, headers=headers).status_code == 403
    assert c.get("/api/v1/buses", headers=headers).json() == []
    bus = {"placa": "CCC-0003", "numero_disco": "3", "capacidad_asientos": 25, "chasis": "Volvo"}
    assert crear_bus(c, {**bus, "cooperativa_id": 1}, headers=headers).status_code == 403
    grupo = c.post("/api/v1/grupos-bus", json={"nombre": "Grupo Inicial", "cooperativa_id": cooperativa_id}, headers=headers)
    assert grupo.status_code == 201
    unidad = crear_bus(c, {**bus, "cooperativa_id": cooperativa_id, "grupo_id": grupo.json()["id"]}, headers=headers)
    assert unidad.status_code == 201
    ruta = c.post("/api/v1/rutas", json={"origen": "Quito", "destino": "Cuenca", "duracion_estimada_horas": 8}, headers=headers)
    assert ruta.status_code == 201
    frecuencia = {"ruta_id": ruta.json()["id"], "bus_id": unidad.json()["id"], "grupo_id": grupo.json()["id"], "fecha_inicio": str(hoy()),
                  "hora_salida": "12:00", "precio": 20, "resolucion_ant": "TEST"}
    assert c.post("/api/v1/frecuencias", json=frecuencia, headers=headers).status_code == 201



def test_cooperativa_genera_credenciales_sin_cedula(entorno, monkeypatch):
    c, sessions, estado = entorno
    estado["usuario"] = 5
    monkeypatch.setenv("JWT_SECRET_KEY", "clave-exclusiva-de-pruebas-de-cooperativas")

    for nombre in ("Cooperativa Águilas", "Cooperativa Aguilas Plus"):
        respuesta = c.post("/api/v1/cooperativas", json={"nombre": nombre})
        assert respuesta.status_code == 201
        assert respuesta.headers["Cache-Control"] == "no-store"
        credenciales = respuesta.json()["credenciales"]
        assert credenciales["correo"].startswith("admin.cooperativa-aguilas")
        assert credenciales["correo"].endswith("@cooperativas.invalid")
        assert len(credenciales["password"]) >= 24
        login = c.post("/api/v1/auth/login", json=credenciales)
        assert login.status_code == 200
        assert login.json()["usuario"]["cedula"] is None
        with sessions() as db:
            cuenta = db.get(Usuario, login.json()["usuario"]["id"])
            assert cuenta.cooperativa_id == respuesta.json()["id"]
            assert cuenta.password_hash != credenciales["password"]
        ficha = c.get(f"/api/v1/cooperativas/{respuesta.json()['id']}/ficha").json()
        assert "credenciales" not in ficha
        assert ficha["administradores"][0]["correo"] == credenciales["correo"]


def test_flota_modelos_plantillas_grupos_y_tripulacion(entorno):
    c, sessions, estado = entorno
    estado["usuario"] = 5  # Admin

    # Modelo de bus
    res_mod = c.post("/api/v1/modelos-bus", json={
        "nombre": "Marcopolo Paradiso 1200",
        "capacidad_asientos": 40,
        "chasis": "Mercedes-Benz",
        "carroceria": "Marcopolo",
        "asientos_vip": "1,2,3,4"
    })
    assert res_mod.status_code == 201
    modelo_id = res_mod.json()["id"]

    estado["usuario"] = 4  # Gestor cooperativa 1

    # Plantilla de asientos con distribución
    distribucion = {
        "pisos": 1,
        "tipos": ["Semi Cama"],
        "asientos": [{"piso": 1, "tipo": "VIP"}, {"piso": 1, "tipo": "Semi Cama"}],
        "servicios": [{"piso": 1, "tipo": "Baño", "zona": "Parte trasera"}]
    }
    res_plan = c.post("/api/v1/plantillas-bus", json={
        "nombre": "Plantilla Ejecutiva",
        "cooperativa_id": 1,
        "distribucion": distribucion,
        "capacidad_asientos": 2
    })
    assert res_plan.status_code == 201
    plantilla_id = res_plan.json()["id"]

    # Grupo de buses
    res_grp = c.post("/api/v1/grupos-bus", json={
        "nombre": "Grupo Costa",
        "cooperativa_id": 1,
        "bus_ids": [1]
    })
    assert res_grp.status_code == 201
    grupo_id = res_grp.json()["id"]

    # Validación de fotografía de bus
    foto_valida = imagen()
    res_foto_invalida = c.post("/api/v1/buses", json={
        "placa": "ABC-1234",
        "numero_disco": "10",
        "cooperativa_id": 1,
        "capacidad_asientos": 10,
        "fotografia_url": "data:image/png;base64," + ("A" * 700_000)
    })
    assert res_foto_invalida.status_code == 422

    # Validación de identificadores (placa y disco)
    res_placa_invalida = c.post("/api/v1/buses", json={
        "placa": "invalida",
        "numero_disco": "10",
        "cooperativa_id": 1,
        "capacidad_asientos": 10
    })
    assert res_placa_invalida.status_code == 422

    # Alta de bus con tripulación completa, modelo, plantilla, grupo y fotografía
    bus_payload = {
        "placa": "PAA-1234",
        "numero_disco": "D10",
        "cooperativa_id": 1,
        "capacidad_asientos": 2,
        "modelo_id": modelo_id,
        "plantilla_id": plantilla_id,
        "grupo_id": grupo_id,
        "fotografia_url": foto_valida,
        "chofer": {
            "nombre": "Chofer Asignado",
            "correo": "chofer.asignado@test.ec",
            "password": "contrasena-segura-chofer"
        },
        "ayudante": {
            "nombre": "Ayudante Asignado",
            "correo": "ayudante.asignado@test.ec",
            "password": "contrasena-segura-ayudante"
        }
    }
    res_bus = c.post("/api/v1/buses", json=bus_payload)
    assert res_bus.status_code == 201
    datos_bus = res_bus.json()
    assert datos_bus["placa"] == "PAA-1234"
    assert datos_bus["numero_disco"] == "D10"
    assert datos_bus["grupo_id"] == grupo_id
    assert datos_bus["modelo_id"] == modelo_id
    assert datos_bus["plantilla_id"] == plantilla_id
    assert datos_bus["chofer_id"] is not None
    assert datos_bus["ayudante_id"] is not None

    with sessions() as db:
        chofer_creado = db.get(Usuario, datos_bus["chofer_id"])
        assert chofer_creado.correo == "chofer.asignado@test.ec"
        assert chofer_creado.rol == "chofer"
        ayudante_creado = db.get(Usuario, datos_bus["ayudante_id"])
        assert ayudante_creado.correo == "ayudante.asignado@test.ec"
        assert ayudante_creado.rol == "ayudante"


def test_planificacion_rotacion_cruces_y_asignacion(entorno):
    c, sessions, estado = entorno
    estado["usuario"] = 5  # Admin

    # Ruta de vuelta
    res_ruta = c.post("/api/v1/rutas", json={
        "origen": "Cuenca",
        "destino": "Quito",
        "duracion_estimada_horas": 8,
        "paradas": [{"ciudad": "Riobamba", "minutos": 240, "proporcion_tarifa": 0.5}]
    })
    assert res_ruta.status_code == 201
    ruta_vuelta_id = res_ruta.json()["id"]

    estado["usuario"] = 4  # Gestor cooperativa 1

    # Crear grupo con bus 1
    res_grp = c.post("/api/v1/grupos-bus", json={
        "nombre": "Grupo Rotativo",
        "cooperativa_id": 1,
        "bus_ids": [1]
    })
    assert res_grp.status_code == 201
    grupo_id = res_grp.json()["id"]

    # Crear bus adicional para el grupo
    res_b3 = c.post("/api/v1/buses", json={
        "placa": "PAA-0003",
        "numero_disco": "3",
        "cooperativa_id": 1,
        "capacidad_asientos": 20,
        "grupo_id": grupo_id,
        "chofer": {"nombre": "Chofer Tres", "correo": "chofer3@test.ec", "password": "contrasena-chofer3"},
        "ayudante": {"nombre": "Ayudante Tres", "correo": "ayudante3@test.ec", "password": "contrasena-ayudante3"}
    })
    assert res_b3.status_code == 201
    bus3_id = res_b3.json()["id"]

    estado["usuario"] = 5  # Admin crea las frecuencias iniciales
    res_f1 = c.post("/api/v1/frecuencias", json={
        "ruta_id": 1,
        "bus_id": 1,
        "grupo_id": grupo_id,
        "fecha_inicio": str(hoy()),
        "hora_salida": "08:00",
        "precio": 20.0,
        "resolucion_ant": "ANT-ROT-01"
    })
    assert res_f1.status_code == 201
    f1_id = res_f1.json()["id"]

    res_f2 = c.post("/api/v1/frecuencias", json={
        "ruta_id": ruta_vuelta_id,
        "bus_id": bus3_id,
        "grupo_id": grupo_id,
        "fecha_inicio": str(hoy()),
        "hora_salida": "10:00",
        "precio": 20.0,
        "resolucion_ant": "ANT-ROT-02"
    })
    assert res_f2.status_code == 201
    f2_id = res_f2.json()["id"]

    estado["usuario"] = 4  # Gestor cooperativa 1 planifica rotación

    # Planificar rotación para 3 días
    res_rot = c.post("/api/v1/jornadas/rotacion", params={
        "grupo_id": grupo_id,
        "fecha": str(hoy()),
        "dias": 3
    })
    assert res_rot.status_code == 200
    assert res_rot.json()["dias"] == 3

    # Consultar jornadas y verificar que existen las asignaciones
    res_jornadas = c.get("/api/v1/jornadas", params={"fecha": str(hoy()), "dias": 3})
    assert res_jornadas.status_code == 200
    jornadas = res_jornadas.json()
    assert len(jornadas) >= 6

    # Asignación manual con PUT /jornadas/asignacion
    jornada_existente = next(j for j in jornadas if j["frecuencia_id"] == f1_id and j["fecha"] == str(hoy()))
    res_asig = c.put("/api/v1/jornadas/asignacion", json={
        "fecha": str(hoy()),
        "bus_id": 1,
        "frecuencia_id": f1_id
    })
    assert res_asig.status_code == 200

    # Asignar tripulación a la jornada
    res_trip = c.patch(f"/api/v1/jornadas/{jornada_existente['id']}/tripulacion", json={
        "chofer_id": 3
    })
    assert res_trip.status_code == 200
    assert res_trip.json()["chofer_id"] == 3

    # Conflicto de cruce / solapamiento
    res_conflicto = c.put("/api/v1/jornadas/asignacion", json={
        "fecha": str(hoy()),
        "bus_id": 1,
        "frecuencia_id": f2_id
    })
    assert res_conflicto.status_code in (409, 422)

    # Eliminar jornada
    res_del = c.delete(f"/api/v1/jornadas/{jornada_existente['id']}")
    assert res_del.status_code == 204


def test_promocion_pagada_se_publica_solo_despues_de_revision(entorno):
    c, _, estado = entorno
    estado["usuario"] = 5
    condiciones = {"precio_diario": 5.25, "instrucciones": "Instrucciones de transferencia de prueba"}
    assert c.put("/api/v1/promociones/condiciones", json=condiciones).status_code == 200
    assert "instrucciones_promocion" not in c.get("/api/v1/configuracion").json()
    estado["usuario"] = 4
    recibo = {"ruta_id": 1, "desde": str(hoy()), "hasta": str(hoy() + timedelta(days=1)),
              "monto": 10.50, "referencia": "PROMO-TEST", "comprobante": imagen()}
    assert c.post("/api/v1/promociones", json={**recibo, "monto": 5.25}).status_code == 409
    solicitud = c.post("/api/v1/promociones", json=recibo)
    assert solicitud.status_code == 201
    id_promo = solicitud.json()["id"]
    assert c.get("/api/v1/rutas-destacadas").json() == []

    assert c.patch(f"/api/v1/promociones/{id_promo}", json={"estado": "APROBADA", "comprobante_verificado": True}).status_code == 403
    estado["usuario"] = 5
    assert c.get(f"/api/v1/promociones/{id_promo}/comprobante").json()["comprobante"] == recibo["comprobante"]
    assert c.patch(f"/api/v1/promociones/{id_promo}", json={"estado": "APROBADA"}).status_code == 422
    assert c.patch(f"/api/v1/promociones/{id_promo}", json={"estado": "APROBADA", "comprobante_verificado": True}).status_code == 200
    assert c.get("/api/v1/rutas-destacadas").json() == []
    assert c.get('/api/v1/viajes', params={'origen':'Quito','destino':'Cuenca','fecha':str(hoy())}).json()['items'][0]['patrocinado']
    cuenca = next(c for c in c.get("/api/v1/ciudades").json() if c["base"] and c["nombre"] == "Cuenca")
    imagen_url = f"/api/v1/ciudades/{cuenca['id']}/imagen"
    assert c.put(imagen_url, json={"imagen": "data:image/png;base64,AA=="}).status_code == 422
    assert c.put(imagen_url, json={"imagen": imagen()}).status_code == 204
    assert c.get(imagen_url).headers["content-type"] == "image/png"
    assert c.get("/api/v1/rutas-destacadas").json() == []
    estado["usuario"] = 4
    assert c.put(imagen_url, json={"imagen": None}).status_code == 403
    estado["usuario"] = 5
    assert c.put(imagen_url, json={"imagen": None}).status_code == 204
    assert c.get(imagen_url).status_code == 404
    assert c.patch(f"/api/v1/promociones/{id_promo}", json={"estado": "RETIRADA", "motivo": "Fin de prueba"}).status_code == 200
    assert c.get("/api/v1/rutas-destacadas").json() == []


def test_publicacion_por_cooperativa_respeta_vigencia(entorno):
    c, _, estado = entorno
    datos = {"ruta_ids": [1], "cooperativa_id": 1, "desde": str(hoy()), "hasta": str(hoy())}
    url = "/api/v1/promociones/publicar"
    estado["usuario"] = 4
    assert c.post(url, json=datos).status_code == 403
    estado["usuario"] = 5
    assert c.post(url, json={**datos, "cooperativa_id": 2}).status_code == 422
    assert c.post(url, json={**datos, "hasta": str(hoy()+timedelta(days=30))}).status_code == 422
    resultado = c.post(url, json=datos)
    assert resultado.status_code == 201
    assert resultado.json()['cooperativa_id'] == 1
    identificador = resultado.json()['rutas'][0]['id']
    assert c.get('/api/v1/promociones').json()[0]['cooperativa_id'] == 1
    assert c.get("/api/v1/rutas-destacadas").json() == []
    assert c.patch(f"/api/v1/promociones/{identificador}", json={"estado": "RETIRADA", "motivo": "Fin"}).status_code == 200


def test_mi_flota_grupos_plantillas_y_frecuencias_aislados_por_cooperativa(entorno):
    from app.models.core_models import GrupoBus, PlantillaBus
    c, sessions, estado = entorno
    with sessions() as db:
        db.get(Ruta, 1).cooperativa_id = 1
        db.add(Bus(id=3, placa="AAA-0003", numero_disco="3", cooperativa_id=1, capacidad_asientos=10))
        ajeno = GrupoBus(nombre="Grupo ajeno", cooperativa_id=2)
        plantilla_ajena = PlantillaBus(nombre="Plantilla ajena", cooperativa_id=2, capacidad_asientos=10, chasis="", carroceria="", asientos_vip="")
        db.add_all([ajeno, plantilla_ajena])
        db.commit()
        ajeno_id, plantilla_ajena_id = ajeno.id, plantilla_ajena.id
    estado["usuario"] = 4
    grupos = "/api/v1/grupos-bus"
    plantillas = "/api/v1/plantillas-bus"
    assert c.post(grupos, json={"nombre": "Mezclado", "bus_ids": [1, 2]}).status_code == 422
    grupo = c.post(grupos, json={"nombre": "Grupo propio", "bus_ids": [1, 3]})
    assert grupo.status_code == 201
    grupo_id = grupo.json()["id"]
    buses = c.get("/api/v1/buses").json()
    assert {b["id"] for b in buses if b["grupo_id"] == grupo_id} == {1, 3}
    assert ajeno_id not in {g["id"] for g in c.get(grupos).json()}
    assert c.put(f"{grupos}/{ajeno_id}", json={"nombre": "Intento ajeno"}).status_code == 403
    diseno = {"pisos": 2, "tipos": ["Accesible"],
              "asientos": [{"piso": 1, "tipo": "Normal"}, {"piso": 2, "tipo": "VIP"}, {"piso": 2, "tipo": "Accesible"}],
              "servicios": [{"piso": 2, "tipo": "Baño", "zona": "Parte trasera"}]}
    plantilla = c.post(plantillas, json={"nombre": "Dos pisos", "capacidad_asientos": 3, "distribucion": diseno})
    assert plantilla.status_code == 201
    recuperada = next(p for p in c.get(plantillas).json() if p["id"] == plantilla.json()["id"])
    assert recuperada["distribucion"] == diseno
    assert recuperada["asientos_vip"] == "2"
    opciones = c.get('/api/v1/panel/opciones').json()
    assert {g['id'] for g in opciones['grupos']} == {grupo_id}
    assert {p['id'] for p in opciones['plantillas']} == {plantilla.json()['id']}
    assert opciones['plantillas'][0]['distribucion'] == diseno
    assert {b['id'] for b in opciones['buses'] if b['grupo_id'] == grupo_id} == {1, 3}
    assert plantilla_ajena_id not in {p["id"] for p in c.get(plantillas).json()}
    assert c.put(f"{plantillas}/{plantilla_ajena_id}", json={"nombre": "Ajena", "capacidad_asientos": 10}).status_code == 403
    frecuencia = c.post("/api/v1/frecuencias", json={"ruta_id": 1, "bus_id": 1, "grupo_id": grupo_id,
                       "fecha_inicio": str(hoy()), "hora_salida": "13:00", "precio": 20, "resolucion_ant": "DEMO BUS-20"})
    assert frecuencia.status_code == 201
    assert frecuencia.json()["grupo_id"] == grupo_id
    estado["usuario"] = 1
    assert c.get(grupos).status_code == 403
    assert c.post(plantillas, json={"nombre": "No autorizado", "capacidad_asientos": 2}).status_code == 403
    estado['usuario'] = 3
    opciones_personal = c.get('/api/v1/panel/opciones').json()
    assert opciones_personal['grupos'] == opciones_personal['plantillas'] == []


def preparar_circuito_reemplazo(entorno):
    from app.models.core_models import GrupoBus
    c, sessions, estado = entorno
    with sessions() as db:
        db.add(GrupoBus(id=9, nombre='Circuito ida y vuelta', cooperativa_id=1))
        db.flush()
        db.get(Bus, 1).grupo_id = 9
        db.add_all([Bus(id=i, placa=f'AAA-000{i}', numero_disco=str(i), cooperativa_id=1,
                        grupo_id=9, capacidad_asientos=10) for i in (3, 4, 5)])
        db.add(Ruta(id=2, origen='Cuenca', destino='Quito', duracion_estimada_horas=8, cooperativa_id=1))
        db.flush()
        db.add_all([Frecuencia(id=10, ruta_id=1, bus_id=1, grupo_id=9, fecha_inicio=hoy(), hora_salida=time(8), precio=20, resolucion_ant='TEST IDA'),
                    Frecuencia(id=11, ruta_id=2, bus_id=3, grupo_id=9, fecha_inicio=hoy(), hora_salida=time(10), precio=20, resolucion_ant='TEST VUELTA')])
        db.commit()
    estado['usuario'] = 4
    return c, sessions, estado


def test_reemplazo_ida_vuelta_conserva_diagonal_paradas_y_futuro(entorno):
    from app.services.operacion import jornadas_automaticas
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    inicio = hoy()
    assert c.post('/api/v1/jornadas/rotacion', params={'grupo_id':9,'fecha':str(inicio),'dias':5}).status_code == 200
    antes = c.get('/api/v1/jornadas', params={'fecha':str(inicio),'dias':5}).json()
    reemplazo = c.post('/api/v1/jornadas/reemplazo', json={'frecuencia_id':10,'fecha':str(inicio),'esperado_bus_id':1,'bus_id':4})
    assert reemplazo.status_code == 200, reemplazo.text
    assert reemplazo.json()['ida']['bus_id'] == reemplazo.json()['vuelta']['bus_id'] == 4
    despues = c.get('/api/v1/jornadas', params={'fecha':str(inicio),'dias':5}).json()
    registrados = [j for j in despues if not j.get('automatica')]
    def asignado(datos, dia, frecuencia):
        return next(j['bus_id'] for j in datos if j['fecha']==str(dia) and j['frecuencia_id']==frecuencia)
    assert asignado(registrados, inicio, 10) == 4
    assert asignado(registrados, inicio+timedelta(days=1), 11) == 4
    assert any(j['bus_id']==4 and j['fecha']==str(inicio+timedelta(days=2)) and j['frecuencia_id'] is None for j in registrados)
    # Las posiciones futuras de ambos vehículos se intercambian, sin perder filas.
    for anterior in [j for j in antes if not j.get('automatica')]:
        esperado = {1:4,4:1}.get(anterior['bus_id'], anterior['bus_id'])
        assert any(j['fecha']==anterior['fecha'] and j['frecuencia_id']==anterior['frecuencia_id'] and j['bus_id']==esperado for j in registrados)
    with sessions() as db:
        assert (11,4) in jornadas_automaticas(db,9,inicio+timedelta(days=5))
    # Un segundo envío con la versión vieja de la hoja se rechaza.
    assert c.post('/api/v1/jornadas/reemplazo', json={'frecuencia_id':10,'fecha':str(inicio),'esperado_bus_id':1,'bus_id':4}).status_code == 409


def test_reemplazo_rechaza_reservas_y_no_deja_cambios_parciales(entorno):
    c, sessions, estado = preparar_circuito_reemplazo(entorno)
    inicio = hoy()
    assert c.post('/api/v1/jornadas/rotacion', params={'grupo_id':9,'fecha':str(inicio),'dias':5}).status_code == 200
    with sessions() as db:
        db.add(Reserva(usuario_id=1,frecuencia_id=11,bus_asignado_id=1,fecha_viaje=inicio+timedelta(days=1),asiento=1,
                       origen_orden=0,destino_orden=1,precio=20,estado='PENDIENTE'))
        db.commit()
    antes = c.get('/api/v1/jornadas', params={'fecha':str(inicio),'dias':5}).json()
    res = c.post('/api/v1/jornadas/reemplazo', json={'frecuencia_id':10,'fecha':str(inicio),'esperado_bus_id':1,'bus_id':4})
    assert res.status_code == 409
    assert c.get('/api/v1/jornadas', params={'fecha':str(inicio),'dias':5}).json() == antes
    estado['usuario'] = 1
    assert c.post('/api/v1/jornadas/reemplazo', json={'frecuencia_id':10,'fecha':str(inicio),'esperado_bus_id':1,'bus_id':4}).status_code == 403


def test_regreso_explicito_y_rotacion_exige_pares_completos(entorno):
    from app.models.core_models import GrupoBus
    c, sessions, estado = entorno
    with sessions() as db:
        db.add(GrupoBus(id=9,nombre='Sin regreso',cooperativa_id=1))
        db.flush()
        db.get(Bus,1).grupo_id = 9
        db.add(Bus(id=3,placa='AAA-0003',numero_disco='3',cooperativa_id=1,grupo_id=9,capacidad_asientos=10))
        f=db.get(Frecuencia,1)
        f.grupo_id=9
        f.fecha_inicio=hoy()
        db.commit()
    estado['usuario']=4
    assert c.post('/api/v1/jornadas/rotacion',params={'grupo_id':9,'fecha':str(hoy()),'dias':3}).status_code == 422
    res=c.post('/api/v1/frecuencias/1/regreso',json={'hora_salida':'11:00','precio':20,'resolucion_ant':'TEST REGRESO'})
    assert res.status_code == 201, res.text
    vuelta=res.json()
    opciones=c.get('/api/v1/panel/opciones').json()
    par=next(circuito for circuito in opciones['circuitos'] if circuito['grupo_id']==9)['pares'][0]
    assert par=={'ida_id':1,'vuelta_id':vuelta['id']}
    rutas=c.get('/api/v1/rutas').json()
    inversa=next(r for r in rutas if r['id']==vuelta['ruta_id'])
    assert (inversa['origen'],inversa['destino'])==('Cuenca','Quito')
    assert c.post('/api/v1/frecuencias/1/regreso',json={'hora_salida':'11:00','precio':20,'resolucion_ant':'OTRO REGRESO'}).status_code == 409
    assert c.post('/api/v1/jornadas/rotacion',params={'grupo_id':9,'fecha':str(hoy()),'dias':3}).status_code == 200


def test_paradas_en_intervalo_revierten_si_un_dia_esta_ocupado(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    with sessions() as db:
        db.add(Jornada(bus_id=4,frecuencia_id=10,fecha=hoy()+timedelta(days=1)))
        db.commit()
    res=c.post('/api/v1/jornadas/paradas',json={'bus_id':4,'fecha':str(hoy()),'dias':2})
    assert res.status_code==409
    with sessions() as db:
        assert db.scalar(select(Jornada.id).where(Jornada.bus_id==4,Jornada.fecha==hoy())) is None
    assert c.post('/api/v1/jornadas/paradas',json={'bus_id':2,'fecha':str(hoy()),'dias':2}).status_code==403


def test_reemplazo_rechaza_bus_ocupado_y_reserva_futura_sin_tocar_columna(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    inicio=hoy()
    assert c.post('/api/v1/jornadas/rotacion',params={'grupo_id':9,'fecha':str(inicio),'dias':5}).status_code==200
    datos={'frecuencia_id':10,'fecha':str(inicio),'esperado_bus_id':1,'bus_id':5}
    assert c.post('/api/v1/jornadas/reemplazo',json=datos).status_code==409
    assert c.post('/api/v1/jornadas/reemplazo',json={**datos,'bus_id':2}).status_code==422
    with sessions() as db:
        db.add(Reserva(usuario_id=1,frecuencia_id=10,bus_asignado_id=1,fecha_viaje=inicio+timedelta(days=4),asiento=1,
                       origen_orden=0,destino_orden=1,precio=20,estado='PENDIENTE'))
        db.commit()
    antes=c.get('/api/v1/jornadas',params={'fecha':str(inicio),'dias':5}).json()
    res=c.post('/api/v1/jornadas/reemplazo',json={**datos,'bus_id':4})
    assert res.status_code==409
    assert 'futura' in res.text
    assert c.get('/api/v1/jornadas',params={'fecha':str(inicio),'dias':5}).json()==antes


def test_registrar_bus_en_parada_dos_dias_es_idempotente(entorno):
    c, sessions, _ = preparar_circuito_reemplazo(entorno)
    datos={'bus_id':4,'fecha':str(hoy()),'dias':2}
    assert c.post('/api/v1/jornadas/paradas',json=datos).status_code==201
    assert c.post('/api/v1/jornadas/paradas',json=datos).status_code==201
    with sessions() as db:
        registros=list(db.scalars(select(Jornada).where(Jornada.bus_id==4)))
        assert len(registros)==2
        assert all(j.frecuencia_id is None for j in registros)


def test_cooperativa_crea_ruta_propia_y_frecuencia_sin_acceso_a_rutas_ajenas(entorno):
    from app.models.core_models import GrupoBus
    c, sessions, estado = entorno
    with sessions() as db:
        db.add(GrupoBus(id=9, nombre='Grupo para ruta propia', cooperativa_id=1))
        db.flush()
        db.get(Bus, 1).grupo_id = 9
        db.add(Ruta(id=2, origen='Guayaquil', destino='Loja', duracion_estimada_horas=6, cooperativa_id=2))
        db.commit()
    estado['usuario'] = 4
    datos = {'origen':'Ambato','destino':'Quito','duracion_estimada_horas':2,'paradas':[]}
    creada = c.post('/api/v1/rutas', json=datos)
    assert creada.status_code == 201, creada.text
    ruta = creada.json()
    assert ruta['cooperativa_id'] == 1
    assert ruta['id'] in {r['id'] for r in c.get('/api/v1/rutas').json()}
    opciones = c.get('/api/v1/panel/opciones').json()
    assert ruta['id'] in {r['id'] for r in opciones['rutas']}
    assert 2 not in {r['id'] for r in opciones['rutas']}
    frecuencia = {'ruta_id':ruta['id'],'bus_id':1,'grupo_id':9,'fecha_inicio':str(hoy()),
                  'hora_salida':'18:00','precio':8,'resolucion_ant':'TEST RUTA PROPIA'}
    assert c.post('/api/v1/frecuencias', json=frecuencia).status_code == 201
    assert c.post('/api/v1/frecuencias', json={**frecuencia,'ruta_id':2}).status_code == 422
    assert c.put('/api/v1/rutas/2', json=datos).status_code == 403
    assert c.delete('/api/v1/rutas/2').status_code == 403
    estado['usuario'] = 5
    with sessions() as db:
        db.get(Usuario, 4).cooperativa_id = 2
        db.commit()
    estado['usuario'] = 4
    assert ruta['id'] not in {r['id'] for r in c.get('/api/v1/rutas').json()}
    assert ruta['id'] not in {r['id'] for r in c.get('/api/v1/panel/opciones').json()['rutas']}



def test_rutas_sin_propietaria_o_ajenas_no_se_visibilizan_por_frecuencias(entorno):
    c, sessions, estado = entorno
    with sessions() as db:
        # La ruta 1 ya tiene una frecuencia de la cooperativa 1, pero no propietaria.
        db.add_all([Ruta(id=2, origen='Ambato', destino='Quito', duracion_estimada_horas=2, cooperativa_id=1),
                    Ruta(id=3, origen='Loja', destino='Cuenca', duracion_estimada_horas=4, cooperativa_id=2)])
        db.flush()
        # Incluso un enlace histórico inconsistente a una ruta ajena no da acceso.
        db.add(Frecuencia(id=2, ruta_id=3, bus_id=1, hora_salida=time(20), precio=10, resolucion_ant='HISTORICA'))
        db.commit()
    estado['usuario'] = 4
    assert {r['id'] for r in c.get('/api/v1/rutas').json()} == {2}
    assert {r['id'] for r in c.get('/api/v1/panel/opciones').json()['rutas']} == {2}
    datos={'origen':'Quito','destino':'Cuenca','duracion_estimada_horas':8}
    assert c.put('/api/v1/rutas/1',json=datos).status_code==403
    assert c.delete('/api/v1/rutas/1').status_code==403
    assert c.post('/api/v1/frecuencias',json={'ruta_id':1,'bus_id':1,'hora_salida':'21:00',
                  'precio':10,'resolucion_ant':'RUTA SIN PROPIETARIA'}).status_code==422
    estado['usuario'] = 5
    assert {r['id'] for r in c.get('/api/v1/rutas').json()} == {1,2,3}
