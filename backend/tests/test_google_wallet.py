import json
from datetime import timedelta
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select

from app.models.core_models import Abordaje, Boleto, Pago, Reserva, Usuario
from app.services import google_wallet as wallet
from app.services.operacion import hoy
from test_release import entorno

URL = '/api/v1/boletos/1/wallet/google'


@pytest.fixture
def boleto(entorno):
    client, sessions, estado = entorno
    with sessions() as db:
        db.add(Reserva(id=1, usuario_id=1, frecuencia_id=1, bus_asignado_id=1,
            fecha_viaje=hoy() + timedelta(days=1), asiento=2, precio=15,
            origen_orden=1, destino_orden=2, pasajero_nombre='Pasajera de prueba',
            pasajero_cedula='1710034065', estado='CONFIRMADA'))
        db.flush()
        db.add(Boleto(id=1, reserva_id=1, codigo='wallet-prueba-codigo-unico-12345'))
        db.add(Pago(reserva_id=1, registrado_por_id=2, metodo_pago='EFECTIVO', monto=15, estado='APROBADO'))
        db.commit()
    return client, sessions, estado


@pytest.fixture
def google(monkeypatch, tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    credentials = tmp_path / 'service-account.json'
    credentials.write_text(json.dumps({'type': 'service_account',
        'client_email': 'wallet-test@prueba.iam.gserviceaccount.com', 'private_key': pem}))
    monkeypatch.setenv('GOOGLE_WALLET_ISSUER_ID', '123456')
    monkeypatch.setenv('GOOGLE_WALLET_CLASS_ID', '123456.buses')
    monkeypatch.setenv('GOOGLE_WALLET_CREDENTIALS_FILE', str(credentials))
    requests, objects = [], {}
    estado = {'fallo': None, 'clases': {}}
    real_client = httpx.Client

    def responder(request):
        requests.append(request)
        if estado['fallo'] == 'timeout':
            raise httpx.ReadTimeout('detalle privado', request=request)
        if estado['fallo'] == 'oauth':
            return httpx.Response(403, json={'error': 'detalle privado'})
        if str(request.url) == wallet.TOKEN_URL:
            assertion = parse_qs(request.content.decode())['assertion'][0]
            claims = jwt.decode(assertion, key.public_key(), algorithms=['RS256'], audience=wallet.TOKEN_URL)
            assert claims['scope'] == wallet.SCOPE
            return httpx.Response(200, json={'access_token': 'token-solo-pruebas'})
        if estado['fallo'] == 'google':
            return httpx.Response(500, json={'error': 'detalle privado'})
        if str(request.url).startswith(wallet.CLASSES_URL):
            if request.method == 'GET':
                clase = estado['clases'].get(str(request.url).split('/')[-1])
                return httpx.Response(200 if clase else 404, json=clase or {})
            clase = json.loads(request.content)
            assert clase['reviewStatus'] == 'UNDER_REVIEW'
            clase['reviewStatus'] = 'APPROVED'
            estado['clases'][clase['id']] = clase
            return httpx.Response(200, json=clase)
        data = json.loads(request.content)
        assert request.headers['authorization'] == 'Bearer token-solo-pruebas'
        if request.method == 'POST' and data['id'] in objects:
            return httpx.Response(409, json={})
        objects[data['id']] = data
        return httpx.Response(200, json=data)

    monkeypatch.setattr(wallet.httpx, 'Client', lambda **kwargs: real_client(
        **kwargs, transport=httpx.MockTransport(responder)))
    return key, requests, objects, estado


def test_pase_firmado_tramo_hora_asiento_y_reintento(boleto, google):
    client, sessions, _ = boleto
    key, requests, objects, _ = google
    primera = client.post(URL)
    assert primera.status_code == 200
    assert primera.headers['cache-control'] == 'no-store'
    signed = primera.json()['url'].split('/save/')[1]
    claims = jwt.decode(signed, key.public_key(), algorithms=['RS256'], audience='google')
    assert claims['typ'] == 'savetowallet' and claims['exp'] - claims['iat'] == 600
    object_id = claims['payload']['transitObjects'][0]['id']
    assert claims['payload'] == {'transitObjects': [{'id': object_id}]}
    obj = objects[object_id]
    assert obj['classId'] == '123456.buses'
    assert obj['ticketLeg']['originName']['defaultValue']['value'] == 'Latacunga'
    assert obj['ticketLeg']['destinationName']['defaultValue']['value'] == 'Cuenca'
    assert obj['ticketLeg']['departureDateTime'].endswith('T11:30:00-05:00')
    assert obj['ticketLeg']['ticketSeat'] == {'seat': '2'}
    assert obj['passengerNames'] == 'Pasajera de prueba'
    assert json.loads(obj['barcode']['value']) == {
        'tipo': 'boleto-interprovincial', 'codigo': 'wallet-prueba-codigo-unico-12345'}
    assert '1710034065' not in json.dumps(obj)
    assert client.post(URL).status_code == 200
    assert len(objects) == 1
    assert requests[-1].method == 'PATCH'
    with sessions() as db:
        assert len(list(db.scalars(select(Boleto)))) == 1
        assert db.get(Reserva, 1).estado == 'CONFIRMADA'


@pytest.mark.parametrize('estado_reserva', ['PENDIENTE', 'PAGO_EN_REVISION', 'CANCELADA', 'EXPIRADA'])
def test_no_emite_para_reserva_no_confirmada(boleto, google, estado_reserva):
    client, sessions, _ = boleto
    with sessions() as db:
        db.get(Reserva, 1).estado = estado_reserva
        db.commit()
    assert client.post(URL).status_code == 409
    assert google[1] == []


@pytest.mark.parametrize('estado_pago', ['PENDIENTE', 'RECHAZADO'])
def test_exige_pago_aprobado_y_boleto_emitido(boleto, google, estado_pago):
    client, sessions, _ = boleto
    with sessions() as db:
        pago = db.scalar(select(Pago))
        pago.estado = estado_pago
        db.commit()
    assert client.post(URL).status_code == 409
    with sessions() as db:
        db.scalar(select(Pago)).estado = 'APROBADO'
        db.delete(db.get(Boleto, 1))
        db.commit()
    assert client.post(URL).status_code == 404
    assert google[1] == []


def test_aislamiento_comprador_y_roles(boleto, google):
    client, sessions, estado = boleto
    with sessions() as db:
        db.add(Usuario(id=6, nombre='Otro', correo='otro@test.ec', rol='cliente'))
        db.commit()
    for usuario in [2, 3, 4, 5, 6]:
        estado['usuario'] = usuario
        assert client.post(URL).status_code == 403
    estado['usuario'] = 1
    assert client.post('/api/v1/boletos/999/wallet/google').status_code == 404
    assert google[1] == []


def test_no_emite_viaje_finalizado_ni_boleto_utilizado(boleto, google):
    client, sessions, _ = boleto
    with sessions() as db:
        db.get(Reserva, 1).fecha_viaje = hoy() - timedelta(days=1)
        db.commit()
    assert client.post(URL).status_code == 409
    with sessions() as db:
        db.get(Reserva, 1).fecha_viaje = hoy() + timedelta(days=1)
        db.add(Abordaje(boleto_id=1, registrado_por_id=2))
        db.commit()
    assert client.post(URL).status_code == 409
    assert google[1] == []


@pytest.mark.parametrize('fallo', ['oauth', 'google', 'timeout'])
def test_fallo_proveedor_no_expone_datos_ni_altera_compra(boleto, google, fallo):
    client, sessions, _ = boleto
    google[3]['fallo'] = fallo
    respuesta = client.post(URL)
    assert respuesta.status_code == 502
    assert 'detalle privado' not in respuesta.text and 'token-solo-pruebas' not in respuesta.text
    with sessions() as db:
        assert db.get(Reserva, 1).estado == 'CONFIRMADA'
    assert client.get('/api/v1/boletos/1/descarga').status_code == 200


@pytest.mark.parametrize('campo,valor', [
    ('GOOGLE_WALLET_ISSUER_ID', ''), ('GOOGLE_WALLET_CLASS_ID', 'otro.buses'),
    ('GOOGLE_WALLET_CREDENTIALS_FILE', '/inexistente/privado.json'),
])
def test_configuracion_ausente_o_invalida(boleto, google, monkeypatch, campo, valor):
    monkeypatch.setenv(campo, valor)
    respuesta = boleto[0].post(URL)
    assert respuesta.status_code == 503 and 'privado' not in respuesta.text
    assert google[1] == []


def test_qr_wallet_pasa_por_el_abordaje_existente_una_sola_vez(boleto, google, monkeypatch):
    client, sessions, estado = boleto
    assert client.post(URL).status_code == 200
    obj = next(iter(google[2].values()))
    codigo = json.loads(obj['barcode']['value'])['codigo']
    monkeypatch.setattr('app.api.routes.boletos.hoy', lambda: hoy() + timedelta(days=1))
    estado['usuario'] = 2
    datos = {'codigo': codigo}
    assert client.post('/api/v1/boletos/validar', json=datos).status_code == 200
    assert client.post('/api/v1/boletos/abordar', json=datos).status_code == 201
    assert client.post('/api/v1/boletos/abordar', json=datos).status_code == 409
    estado['usuario'] = 1
    assert client.post(URL).status_code == 409


def test_credencial_corrupta_no_expone_contenido(boleto, google, monkeypatch, tmp_path):
    archivo = tmp_path / 'corrupta.json'
    archivo.write_text('{"private_key": "no-es-una-clave"}')
    monkeypatch.setenv('GOOGLE_WALLET_CREDENTIALS_FILE', str(archivo))
    respuesta = boleto[0].post(URL)
    assert respuesta.status_code == 503
    assert 'no-es-una-clave' not in respuesta.text
    assert google[1] == []


def test_crea_clase_bus_y_reutiliza_sin_sobrescribir(google):
    resultado = wallet.crear_clase_wallet('BusCompany', 'https://example.test/logo.png')
    assert resultado == {'id': '123456.buses', 'reviewStatus': 'APPROVED'}
    clase = google[3]['clases']['123456.buses']
    assert clase['issuerName'] == 'BusCompany' and clase['transitType'] == 'BUS'
    clase['issuerName'] = 'Nombre conservado del equipo'
    wallet.crear_clase_wallet('Otro nombre', 'https://example.test/otro.png')
    assert clase['issuerName'] == 'Nombre conservado del equipo'
    assert sum(r.method == 'POST' and str(r.url) == wallet.CLASSES_URL for r in google[1]) == 1


@pytest.mark.parametrize('fallo', ['oauth', 'google', 'timeout'])
def test_clase_oculta_errores_del_proveedor(google, fallo):
    google[3]['fallo'] = fallo
    with pytest.raises(wallet.HTTPException) as error:
        wallet.crear_clase_wallet('BusCompany', 'https://example.test/logo.png')
    assert error.value.status_code == 502
    assert 'detalle privado' not in error.value.detail


def test_clase_rechaza_logo_inseguro_antes_de_contactar_google(google):
    with pytest.raises(wallet.HTTPException) as error:
        wallet.crear_clase_wallet('BusCompany', 'http://example.test/logo.png')
    assert error.value.status_code == 422 and google[1] == []
