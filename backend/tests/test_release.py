"""Regresiones de los flujos de la release; MySQL opcional con TEST_DATABASE_URL."""
import base64
import os
from datetime import datetime, time, timedelta, timezone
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
from app.api.routes.boletos import entregar_boletos
from app.db.database import Base, get_db
from app.main import create_app
from app.models.core_models import Abordaje, Boleto, Bus, Cooperativa, Frecuencia, Parada, Reserva, Ruta, Usuario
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


def crear_bus(c, datos, **opciones):
    cuentas = {
        rol: {"nombre": f"{rol.title()} de prueba", "correo": f"{rol}.{uuid4().hex}@test.ec",
              "password": "contraseña segura de prueba"}
        for rol in ("chofer", "ayudante")
    }
    return c.post("/api/v1/buses", json={**cuentas, **datos}, **opciones)


def reservar(c, **datos):
    return c.post('/api/v1/reservas', json={"frecuencia_id": 1, "fecha_viaje": str(hoy()), "asiento": 1,
        "pasajero_nombre": "Pasajero", "pasajero_cedula": "1710034065", **datos})


def imagen():
    out = BytesIO()
    Image.new("RGB", (10, 10), "white").save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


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


def test_logos_adjuntos_en_identidad(entorno):
    c, _, estado = entorno
    estado["usuario"] = 4
    logo = imagen()
    perfil = {"nombre": "Cooperativa A", "logo_url": logo}
    assert c.put("/api/v1/mi-cooperativa", json=perfil).status_code == 200
    assert c.get("/api/v1/mi-cooperativa").json()["logo_url"] == logo
    assert c.put("/api/v1/mi-cooperativa", json={**perfil, "logo_url": "data:image/png;base64,AA=="}).status_code == 422
    estado["usuario"] = 5
    config = {"nombre": "Pasajes EC", "color_principal": "#146d83", "logo_url": logo}
    assert c.put("/api/v1/configuracion", json=config).status_code == 200
    assert c.get("/api/v1/configuracion").json()["logo_url"] == logo


def test_catalogos_administrativos_flota_y_ficha(entorno):
    c, _, estado = entorno
    estado["usuario"] = 5
    ciudad = {"nombre": "Localidad Piloto", "provincia_id": "17"}
    iniciales = c.get("/api/v1/ciudades").json()
    assert any(r["base"] and r["nombre"] == "Quito" for r in iniciales)
    creada = c.post("/api/v1/ciudades", json=ciudad)
    assert creada.status_code == 201
    assert c.post("/api/v1/ciudades", json={**ciudad, "nombre": "quito"}).status_code == 409
    modelo = c.post("/api/v1/modelos-bus", json={"nombre": "Modelo Piloto", "capacidad_asientos": 25, "asientos_vip": "1,2"})
    assert modelo.status_code == 201
    grupo_ajeno = c.post("/api/v1/grupos-bus", json={"nombre": "Grupo Ajeno", "cooperativa_id": 2}).json()["id"]
    estado["usuario"] = 4
    assert c.post("/api/v1/ciudades", json=ciudad).status_code == 403
    assert c.get("/api/v1/cooperativas/2/ficha").status_code == 403
    ficha = c.put("/api/v1/mi-cooperativa", json={
        "nombre": "Cooperativa A", "ruc": "1790012345001", "razon_social": "Transporte Piloto",
        "representante_legal": "Representante Prueba", "permiso_operacion": "REF-TEST",
    })
    assert ficha.status_code == 200
    grupo_propio = c.post("/api/v1/grupos-bus", json={"nombre": "Flota Sierra", "cooperativa_id": 1}).json()["id"]
    opciones = c.get("/api/v1/panel/opciones").json()
    assert {g["id"] for g in opciones["grupos"]} == {grupo_propio}
    assert opciones["modelos"][0]["capacidad_asientos"] == 25
    bus = {"placa": "CCC-0003", "numero_disco": "3", "cooperativa_id": 1, "capacidad_asientos": 25, "modelo_id": modelo.json()["id"]}
    assert crear_bus(c, {**bus, "grupo_id": grupo_ajeno}).status_code == 422
    assert crear_bus(c, {**bus, "grupo_id": grupo_propio}).status_code == 201
    estado["usuario"] = 5
    ficha = c.get("/api/v1/cooperativas/1/ficha").json()
    assert (ficha["ruc"], ficha["buses_activos"], ficha["administradores"][0]["correo"]) == (
        "1790012345001", 2, "gestor@test.ec",
    )
    ubicaciones = c.get("/api/v1/ubicaciones").json()
    pichincha = next(p for p in ubicaciones["provincias"] if p["id"] == "17")
    assert any(ciudad["nombre"] == "Localidad Piloto" for ciudad in pichincha["ciudades"])
    estado["usuario"] = 5
    assert c.delete(f"/api/v1/ciudades/{creada.json()['id']}").status_code == 204
    listado = c.get("/api/v1/ciudades").json()
    assert any(r["nombre"] == "Localidad Piloto" and not r["base"] and not r["activo"] for r in listado)
    assert c.delete("/api/v1/cooperativas/1").status_code == 204
    assert not c.get("/api/v1/cooperativas/1/ficha").json()["activo"]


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
    assert c.get("/api/v1/rutas-destacadas").json() == [
        {"origen": "Quito", "destino": "Cuenca", "cooperativa_id": 1, "cooperativa": "Cooperativa A"}
    ]
    cuenca = next(c for c in c.get("/api/v1/ciudades").json() if c["base"] and c["nombre"] == "Cuenca")
    imagen_url = f"/api/v1/ciudades/{cuenca['id']}/imagen"
    assert c.put(imagen_url, json={"imagen": "data:image/png;base64,AA=="}).status_code == 422
    assert c.put(imagen_url, json={"imagen": imagen()}).status_code == 204
    assert c.get(imagen_url).headers["content-type"] == "image/png"
    assert c.get("/api/v1/rutas-destacadas").json()[0]["imagen_ciudad_id"] == cuenca["id"]
    estado["usuario"] = 4
    assert c.put(imagen_url, json={"imagen": None}).status_code == 403
    estado["usuario"] = 5
    assert c.put(imagen_url, json={"imagen": None}).status_code == 204
    assert c.get(imagen_url).status_code == 404
    assert c.patch(f"/api/v1/promociones/{id_promo}", json={"estado": "RETIRADA", "motivo": "Fin de prueba"}).status_code == 200
    assert c.get("/api/v1/rutas-destacadas").json() == []


def test_publicacion_directa_muestra_imagen_y_respeta_vigencia(entorno):
    c, _, estado = entorno
    datos = {"ruta_id": 1, "cooperativa_id": 1, "desde": str(hoy()), "hasta": str(hoy()), "imagen": imagen()}
    url = "/api/v1/promociones/publicar"
    estado["usuario"] = 4
    assert c.post(url, json=datos).status_code == 403
    estado["usuario"] = 5
    assert any(r["ruta_id"] == 1 for r in c.get("/api/v1/promociones/rutas").json())
    assert c.post(url, json={**datos, "cooperativa_id": 2}).status_code == 422
    resultado = c.post(url, json=datos)
    assert resultado.status_code == 201
    identificador = resultado.json()["id"]
    assert c.get("/api/v1/rutas-destacadas").json()[0]["imagen_promocion_id"] == identificador
    assert c.get(f"/api/v1/promociones/{identificador}/imagen").headers["content-type"] == "image/png"
    assert c.patch(f"/api/v1/promociones/{identificador}", json={"estado": "RETIRADA", "motivo": "Fin"}).status_code == 200
    assert c.get(f"/api/v1/promociones/{identificador}/imagen").status_code == 404


def test_grupo_usa_cooperativa_de_sesion_y_asigna_buses_propios(entorno):
    c, _, estado = entorno
    estado["usuario"] = 4
    assert c.post("/api/v1/grupos-bus", json={"nombre":"Ajeno", "cooperativa_id":2}).status_code == 403
    assert c.post("/api/v1/grupos-bus", json={"nombre":"Mi Grupo", "bus_ids":[1,2]}).status_code == 422
    assert c.get("/api/v1/grupos-bus").json() == []
    grupo = c.post("/api/v1/grupos-bus", json={"nombre":"Mi Grupo", "bus_ids":[1]})
    assert grupo.status_code == 201
    datos = grupo.json()
    assert datos["cooperativa_id"] == 1
    assert c.get("/api/v1/buses").json()[0]["grupo_id"] == datos["id"]
    assert c.post("/api/v1/grupos-bus", json={"nombre":"Otro grupo", "bus_ids":[1]}).status_code == 409
    alta = {"placa":"TST-0017", "numero_disco":"17", "capacidad_asientos":20, "grupo_id":datos["id"]}
    creado = crear_bus(c, alta)
    assert creado.status_code == 201
    assert creado.json()["cooperativa_id"] == 1
    assert creado.json()["grupo_id"] == datos["id"]


def test_bus_hereda_diseno_del_modelo_o_usa_plantilla_propia(entorno):
    c, _, estado = entorno
    estado["usuario"] = 5
    predeterminada = {
        "pisos": 2, "tipos": ["Accesible"],
        "asientos": [{"piso": 1, "tipo": "Accesible"}, {"piso": 2, "tipo": "VIP"}],
        "servicios": [{"piso": 1, "tipo": "Baño", "zona": "Parte trasera"}],
    }
    modelo = c.post("/api/v1/modelos-bus", json={
        "nombre": "Dos pisos", "capacidad_asientos": 2, "distribucion": predeterminada,
    })
    assert modelo.status_code == 201
    estado["usuario"] = 4
    grupo = c.post("/api/v1/grupos-bus", json={"nombre": "Interprovincial"})
    assert grupo.status_code == 201
    unidad = {"placa": "LAY-0001", "numero_disco": "12", "capacidad_asientos": 2,
             "grupo_id": grupo.json()["id"], "modelo_id": modelo.json()["id"]}
    bus = crear_bus(c, unidad)
    assert bus.status_code == 201
    assert bus.json()["distribucion"] == predeterminada
    assert bus.json()["asientos_vip"] == "2"

    propia = {"pisos": 1, "tipos": [], "asientos": [{"piso": 1, "tipo": "Normal"}], "servicios": []}
    plantilla = c.post("/api/v1/plantillas-bus", json={
        "nombre": "Distribución propia", "capacidad_asientos": 1, "distribucion": propia,
    })
    assert plantilla.status_code == 201
    url_bus = f"/api/v1/buses/{bus.json()['id']}"
    cambio = c.put(url_bus, json={**unidad, "plantilla_id": plantilla.json()["id"]})
    assert cambio.status_code == 200
    assert cambio.json()["distribucion"] == propia
    assert cambio.json()["capacidad_asientos"] == 1
    assert cambio.json()["modelo_id"] == modelo.json()["id"]
    assert c.put(url_bus, json={**unidad, "plantilla_id": None}).json()["distribucion"] == predeterminada


def test_nuevo_bus_requiere_ambas_cuentas_y_alta_es_atomica(entorno):
    c, sessions, estado = entorno
    estado["usuario"] = 5
    datos = {"placa": "ABC-0222", "numero_disco": "22", "cooperativa_id": 1, "capacidad_asientos": 30}
    url = "/api/v1/buses"
    assert c.post(url, json=datos).status_code == 422
    cuenta = {"nombre": "Personal demo", "correo": "personal@test.ec", "password": "clave inicial segura"}
    assert c.post(url, json={**datos, "chofer": cuenta, "ayudante": cuenta}).status_code == 409
    with sessions() as db:
        assert db.scalar(select(Usuario.id).where(Usuario.correo == cuenta["correo"])) is None
    assert c.post(url, json={**datos, "chofer": 3, "ayudante": 3}).status_code == 422
    alta = c.post(url, json={**datos, "chofer": 3, "ayudante": cuenta})
    assert alta.status_code == 201
    assert alta.json()["chofer_id"] == 3
    with sessions() as db:
        ayudante = db.get(Usuario, alta.json()["ayudante_id"])
        assert (ayudante.rol, ayudante.cooperativa_id) == ("ayudante", 1)


def test_valida_identificadores_del_bus(entorno):
    c, _, estado = entorno
    estado["usuario"] = 5
    unidad = {"placa": "pbc 123", "numero_disco": "D01", "cooperativa_id": 1, "capacidad_asientos": 4}
    invalido = crear_bus(c, {**unidad, "placa": "PBC-0000", "numero_disco": "D/1"})
    assert invalido.status_code == 422
    assert [detalle["location"][-1] for detalle in invalido.json()["error"]["details"]] == ["placa", "numero_disco"]
    bus = crear_bus(c, unidad)
    assert bus.status_code == 201
    assert bus.json()["placa"] == "PBC-0123"
    assert crear_bus(c, {**unidad, "placa": "PBC0123"}).status_code == 422
    assert crear_bus(c, {**unidad, "placa": "PBC-0124", "numero_disco": "d01"}).status_code == 422
    assert crear_bus(c, {**unidad, "placa": "PBC-0124", "cooperativa_id": 2}).status_code == 201
    assert c.put(f"/api/v1/buses/{bus.json()['id']}", json={**unidad, "placa": "PBC-0123"}).status_code == 200


def test_foto_bus_adjunta_y_validada(entorno):
    c, _, estado = entorno
    estado["usuario"] = 5
    unidad = {"placa": "PIC-0001", "numero_disco": "13", "cooperativa_id": 1, "capacidad_asientos": 4}
    assert crear_bus(c, {**unidad, "fotografia_url": "data:image/png;base64,AA=="}).status_code == 422
    bus = crear_bus(c, {**unidad, "fotografia_url": imagen()})
    assert bus.status_code == 201
    assert bus.json()["fotografia_url"] == imagen()
    url = f"/api/v1/buses/{bus.json()['id']}"
    assert c.put(url, json={**unidad, "fotografia_url": None}).json()["fotografia_url"] is None


def test_cooperativa_crea_y_administra_solo_sus_rutas(entorno):
    c, sessions, estado = entorno
    with sessions() as db:
        db.add(Usuario(nombre="Otro gestor", correo="otro-gestor@test.ec", rol="cooperativa", cooperativa_id=2))
        db.commit()
    url = "/api/v1/rutas"
    datos = {"origen": "Quito", "destino": "Loja", "duracion_estimada_horas": 8}
    estado["usuario"] = 4
    assert c.post(url, json={**datos, "destino": "Ciudad inexistente"}).status_code == 422
    creada = c.post(url, json=datos)
    assert creada.status_code == 201
    ruta = creada.json()
    assert ruta["cooperativa_id"] == 1
    assert ruta["id"] in [r["id"] for r in c.get("/api/v1/panel/opciones").json()["rutas"]]
    assert c.put(f"{url}/{ruta['id']}", json={**datos, "duracion_estimada_horas": 9}).status_code == 200
    estado["usuario"] = 6
    assert c.get(url).json() == []
    assert c.get("/api/v1/panel/opciones").json()["rutas"] == []
    assert c.put(f"{url}/{ruta['id']}", json=datos).status_code == 403
    assert c.delete(f"{url}/{ruta['id']}").status_code == 403
    estado["usuario"] = 5
    assert c.post("/api/v1/frecuencias", json={"ruta_id":ruta["id"], "bus_id":2,
        "hora_salida":"12:00", "precio":20, "resolucion_ant":"TEST"}).status_code == 422


def test_rotacion_diagonal_intercambia_salida_y_parada(entorno):
    c, sessions, estado = entorno
    estado["usuario"] = 4
    grupo = c.post("/api/v1/grupos-bus", json={"nombre": "Rotación", "bus_ids": [1]}).json()
    otro = crear_bus(c, {"placa": "ROT-0002", "numero_disco": "2",
        "grupo_id": grupo["id"], "capacidad_asientos": 10}).json()
    with sessions() as db:
        frecuencia = db.get(Frecuencia, 1)
        frecuencia.grupo_id = grupo["id"]
        frecuencia.fecha_inicio = hoy()
        db.commit()
    url = f"/api/v1/jornadas/rotacion?grupo_id={grupo['id']}&fecha={hoy()}&dias=3"
    automaticas = c.get(f"/api/v1/jornadas?fecha={hoy()}&dias=3").json()
    assert [j["bus_id"] for j in automaticas if j["frecuencia_id"]] == [1, otro["id"], 1]
    assert [j["bus_id"] for j in automaticas if not j["frecuencia_id"]] == [otro["id"], 1, otro["id"]]
    assert all(j["automatica"] for j in automaticas)
    assert c.post(url).status_code == 200
    assert c.post(url).status_code == 200
    jornadas = c.get(f"/api/v1/jornadas?fecha={hoy()}&dias=3").json()
    assert [j["bus_id"] for j in jornadas if j["frecuencia_id"]] == [1, otro["id"], 1]
    assert [j["bus_id"] for j in jornadas if not j["frecuencia_id"]] == [otro["id"], 1, otro["id"]]
    estado["usuario"] = 1
    assert c.post(url).status_code == 403


def test_hoja_de_trabajo_conserva_bus_en_el_regreso(entorno):
    c, sessions, estado = entorno
    estado["usuario"] = 4
    grupo = c.post("/api/v1/grupos-bus", json={"nombre": "Ida y vuelta", "bus_ids": [1]}).json()
    otro = crear_bus(c, {"placa": "ROT-0002", "numero_disco": "2",
        "grupo_id": grupo["id"], "capacidad_asientos": 10}).json()
    inicio = hoy()
    with sessions() as db:
        ida = db.get(Frecuencia, 1)
        ida.grupo_id = grupo["id"]
        ida.fecha_inicio = inicio
        ruta = Ruta(origen="Cuenca", destino="Quito", duracion_estimada_horas=8)
        db.add(ruta)
        db.flush()
        vuelta = Frecuencia(ruta_id=ruta.id, bus_id=1, grupo_id=grupo["id"],
            hora_salida=time(9), precio=20, fecha_inicio=inicio)
        db.add(vuelta)
        db.flush()
        vuelta_id = vuelta.id
        db.commit()

    opciones = c.get("/api/v1/panel/opciones").json()["frecuencias"]
    assert {f["id"]: f["orden_plan"] for f in opciones} == {1: 0, vuelta_id: 1}
    respuesta = c.get(f"/api/v1/jornadas?fecha={inicio}&dias=4")
    assert respuesta.status_code == 200
    plan = {(j["frecuencia_id"], j["fecha"]): j["bus_id"] for j in respuesta.json()}
    for i in range(3):
        assert plan[1, str(inicio + timedelta(days=i))] == plan[vuelta_id, str(inicio + timedelta(days=i + 1))]
    assert {plan[1, str(inicio + timedelta(days=i))] for i in range(3)} == {1, otro["id"]}
    cambio = c.put("/api/v1/jornadas/asignacion", json={"frecuencia_id": vuelta_id,
        "fecha": str(inicio + timedelta(days=1)), "bus_id": otro["id"]})
    assert cambio.status_code == 409
    assert "mismo bus" in cambio.json()["error"]["message"]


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
    assert c.post(url, json={**datos, "clave_operacion": "venta-del-dia-prueba-002"}).status_code == 201


def test_planifica_un_bus_del_grupo_en_salidas_sin_cruces(entorno):
    c, _, estado = entorno
    estado["usuario"] = 4
    ruta = c.post("/api/v1/rutas", json={"origen": "Quito", "destino": "Loja", "duracion_estimada_horas": 1}).json()
    grupo = c.post("/api/v1/grupos-bus", json={"nombre": "Grupo Diario", "cooperativa_id": 1}).json()
    plantilla = c.post("/api/v1/plantillas-bus", json={
        "nombre": "Mapa Diario", "cooperativa_id": 1, "capacidad_asientos": 20, "asientos_vip": "1,2",
    })
    assert plantilla.status_code == 201
    datos_bus = {"cooperativa_id": 1, "grupo_id": grupo["id"], "plantilla_id": plantilla.json()["id"],
                 "capacidad_asientos": 20, "asientos_vip": "1,2"}
    base = crear_bus(c, {**datos_bus, "placa":"TST-0003", "numero_disco":"003"}).json()
    alterno = crear_bus(c, {**datos_bus, "placa":"TST-0004", "numero_disco":"004"}).json()
    inicio = hoy() + timedelta(days=1)
    frecuencia = {"ruta_id":ruta["id"], "grupo_id":grupo["id"], "fecha_inicio":str(inicio),
                  "bus_id":base["id"], "precio":12, "resolucion_ant":"TEST"}
    ids = [c.post("/api/v1/frecuencias", json={**frecuencia, "hora_salida":hora}).json()["id"]
           for hora in ("08:00", "10:00", "08:30")]
    asignacion = {"fecha":str(inicio), "bus_id":alterno["id"]}
    ruta_asignar = "/api/v1/jornadas/asignacion"
    assert c.put(ruta_asignar, json={**asignacion, "fecha":str(hoy()), "frecuencia_id":ids[0]}).status_code == 422
    for frecuencia_id in ids[:2]:
        assert c.put(ruta_asignar, json={**asignacion, "frecuencia_id":frecuencia_id}).status_code == 200
    assert c.put(ruta_asignar, json={**asignacion, "frecuencia_id":ids[2]}).status_code == 409
    jornadas = c.get(f"/api/v1/jornadas?fecha={inicio}&dias=7").json()
    assert len(jornadas) == 2
    viajes = c.get(f"/api/v1/viajes?origen=Quito&destino=Loja&fecha={inicio}").json()["items"]
    assert [(v["hora_salida"], v["placa"]) for v in viajes] == [("08:00", "TST-0004"), ("10:00", "TST-0004")]
    estado["usuario"] = 1
    reserva = c.post("/api/v1/reservas", json={"frecuencia_id":ids[0], "fecha_viaje":str(inicio), "asiento":3})
    assert reserva.status_code == 201
    assert c.get("/api/v1/reservas/historial").json()[0]["numero_disco"] == "004"
    estado["usuario"] = 4
    assert c.put(ruta_asignar, json={**asignacion, "bus_id":base["id"], "frecuencia_id":ids[0]}).status_code == 409
    assert c.delete(f"/api/v1/jornadas/{jornadas[0]['id']}").status_code == 409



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


def test_busqueda_tarifa_y_filtros_reales(entorno):
    c, _, _ = entorno
    params = dict(origen="Latacunga", destino="Cuenca", fecha=str(hoy()), tipo_asiento="VIP", chasis="volvo", tipo_viaje="CON_PARADAS")
    r = c.get('/api/v1/viajes', params=params)
    assert r.status_code == 200
    v = r.json()['items'][0]
    assert v['precio'] == 15 and v['asientos_disponibles'] == 2
    assert v['disponibilidad_por_tipo'] == {'NORMAL': 0, 'VIP': 2}
    assert v['hora_salida'] == '11:30'
    assert c.get('/api/v1/viajes', params={**params, 'cantidad_asientos': 2}).json()['total'] == 1
    assert c.get('/api/v1/viajes', params={**params, 'cantidad_asientos': 3}).json()['total'] == 0
    assert c.get('/api/v1/viajes', params={**params, 'cantidad_asientos': 11}).status_code == 422
    assert reservar(c).status_code == 201
    assert c.get('/api/v1/viajes', params={**params, 'cantidad_asientos': 2}).json()['total'] == 0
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
    c, sessions, estado = entorno
    estado['usuario'] = 5
    assert c.put('/api/v1/configuracion', json={'nombre':'Mi sistema','color_principal':'#123456','soporte':'soporte@test.ec'}).status_code == 200
    assert c.get('/api/v1/configuracion').json()['nombre'] == 'Mi sistema'
    assert c.post('/api/v1/rutas', json={'origen':'Quito','destino':'Loja','duracion_estimada_horas':8}).status_code == 403
    with sessions() as db:
        db.get(Ruta, 1).cooperativa_id = 1
        db.commit()
    estado['usuario'] = 4
    assert c.put('/api/v1/rutas/1', json={'origen':'Quito','destino':'Loja','duracion_estimada_horas':8}).status_code == 409
    assert c.post('/api/v1/rutas', json={'origen':'Quito','destino':'Quito','duracion_estimada_horas':8}).status_code == 422
    assert c.post('/api/v1/frecuencias', json={'ruta_id':1,'bus_id':1,'hora_salida':'12:00','precio':20}).status_code == 422
    estado['usuario'] = 1
    n = reservar(c).json()
    avisos = c.get('/api/v1/notificaciones').json()
    assert avisos
    assert c.patch(f"/api/v1/notificaciones/{avisos[0]['id']}/leer").status_code == 204
    assert c.get('/api/v1/notificaciones').json()[0]['leida'] is True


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
