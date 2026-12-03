"""Pases de transporte Google Wallet; las credenciales permanecen en el servidor."""
import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import jwt
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from fastapi import HTTPException

TOKEN_URL = "https://oauth2.googleapis.com/token"
OBJECTS_URL = "https://walletobjects.googleapis.com/walletobjects/v1/transitObject"
CLASSES_URL = "https://walletobjects.googleapis.com/walletobjects/v1/transitClass"
SCOPE = "https://www.googleapis.com/auth/wallet_object.issuer"
ECUADOR = ZoneInfo("America/Guayaquil")


def configuracion_wallet():
    issuer = os.getenv("GOOGLE_WALLET_ISSUER_ID", "").strip()
    class_id = os.getenv("GOOGLE_WALLET_CLASS_ID", "").strip()
    archivo = os.getenv("GOOGLE_WALLET_CREDENTIALS_FILE", "").strip()
    try:
        if not re.fullmatch(r"[0-9]+", issuer) or not re.fullmatch(
            re.escape(issuer) + r"\.[\w.-]+", class_id, flags=re.ASCII
        ) or not archivo:
            raise ValueError("Configuración incompleta")
        with Path(archivo).open() as stream:
            credenciales = json.loads(stream.read(1_000_001))
        email = credenciales["client_email"]
        if credenciales.get("type") != "service_account" or not isinstance(email, str) or not email.endswith(".gserviceaccount.com"):
            raise ValueError("Cuenta de servicio inválida")
        key = load_pem_private_key(credenciales["private_key"].encode(), password=None)
        if not isinstance(key, RSAPrivateKey) or key.key_size < 2048:
            raise ValueError("Clave RSA inválida")
        return issuer, class_id, email, key
    except (OSError, ValueError, KeyError, TypeError, AttributeError, UnsupportedAlgorithm):
        raise HTTPException(503, "Google Wallet no está disponible en este momento.") from None


def objeto_boleto(db, reserva, boleto, issuer, class_id):
    from app.models.core_models import Bus, Cooperativa, Frecuencia, Ruta
    from app.services.operacion import puntos_ruta

    frecuencia = db.get(Frecuencia, reserva.frecuencia_id)
    bus = db.get(Bus, reserva.bus_asignado_id or frecuencia.bus_id)
    cooperativa = db.get(Cooperativa, bus.cooperativa_id)
    puntos = puntos_ruta(db, db.get(Ruta, frecuencia.ruta_id))
    origen, destino = puntos[reserva.origen_orden], puntos[reserva.destino_orden]
    inicio = datetime.combine(reserva.fecha_viaje, frecuencia.hora_salida, tzinfo=ECUADOR)
    salida = inicio + timedelta(minutes=origen[1])
    llegada = inicio + timedelta(minutes=destino[1])
    if llegada <= datetime.now(ECUADOR):
        raise HTTPException(409, "Este viaje ya finalizó.")

    def texto(valor):
        return {"defaultValue": {"language": "es-EC", "value": str(valor)}}

    # El código del boleto distingue bases/entornos y reintentos sin exponer IDs de usuario.
    identificador = hashlib.sha256(boleto.codigo.encode()).hexdigest()[:40]
    return {
        "id": f"{issuer}.boleto_{identificador}", "classId": class_id,
        "state": "ACTIVE", "tripType": "ONE_WAY", "passengerType": "SINGLE_PASSENGER",
        "passengerNames": reserva.pasajero_nombre or "Pasajero",
        "ticketNumber": f"{reserva.id:06d}",
        "barcode": {"type": "QR_CODE", "value": json.dumps(
            {"tipo": "boleto-interprovincial", "codigo": boleto.codigo}, separators=(",", ":")
        )},
        "ticketLeg": {
            "originName": texto(origen[0]), "destinationName": texto(destino[0]),
            "departureDateTime": salida.isoformat(), "arrivalDateTime": llegada.isoformat(),
            "transitOperatorName": texto(cooperativa.nombre),
            "ticketSeat": {"seat": str(reserva.asiento)},
        },
        "validTimeInterval": {"end": {"date": llegada.isoformat()}},
        "textModulesData": [
            {"id": "bus", "header": "Bus", "body": f"{bus.numero_disco} · {bus.placa}"},
            {"id": "precio", "header": "Total pagado", "body": f"USD {reserva.precio:.2f}"},
            {"id": "abordaje", "header": "Al abordar", "body": "Presenta este QR y tu documento de identidad."},
        ],
    }


def token_wallet(client, email, key, instante):
    assertion = jwt.encode({"iss": email, "scope": SCOPE, "aud": TOKEN_URL,
                            "iat": instante, "exp": instante + 3600}, key, algorithm="RS256")
    token = client.post(TOKEN_URL, data={
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion,
    })
    token.raise_for_status()
    access_token = token.json()["access_token"]
    if not isinstance(access_token, str) or not access_token:
        raise ValueError("Token inválido")
    return {"Authorization": f"Bearer {access_token}"}


def crear_clase_wallet(nombre, logo_url):
    """Preparación administrativa explícita; nunca se ejecuta al comprar un boleto."""
    from urllib.parse import urlsplit

    logo = urlsplit(logo_url)
    if not nombre.strip() or logo.scheme != "https" or not logo.hostname or logo.username or logo.password:
        raise HTTPException(422, "Indica un nombre y una URL HTTPS pública para el logo.")
    _, class_id, email, key = configuracion_wallet()
    clase = {
        "id": class_id, "issuerName": nombre.strip(), "transitType": "BUS",
        "reviewStatus": "UNDER_REVIEW", "countryCode": "EC",
        "enableSingleLegItinerary": True,
        "logo": {"sourceUri": {"uri": logo_url}},
    }
    try:
        with httpx.Client(timeout=10, follow_redirects=False) as client:
            headers = token_wallet(client, email, key, int(time.time()))
            respuesta = client.get(f"{CLASSES_URL}/{class_id}", headers=headers)
            if respuesta.status_code == 404:
                respuesta = client.post(CLASSES_URL, json=clase, headers=headers)
                if respuesta.status_code == 409:
                    respuesta = client.get(f"{CLASSES_URL}/{class_id}", headers=headers)
            respuesta.raise_for_status()
            datos = respuesta.json()
            if datos.get("id") != class_id or datos.get("transitType") not in {"BUS", "bus"}:
                raise ValueError("Clase incompatible")
            return {"id": class_id, "reviewStatus": datos.get("reviewStatus")}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "No se pudo configurar la clase de Google Wallet.") from None


def crear_enlace_wallet(db, reserva, boleto):
    issuer, class_id, email, key = configuracion_wallet()
    objeto = objeto_boleto(db, reserva, boleto, issuer, class_id)
    instante = int(time.time())
    try:
        with httpx.Client(timeout=10, follow_redirects=False) as client:
            headers = token_wallet(client, email, key, instante)
            respuesta = client.post(OBJECTS_URL, json=objeto, headers=headers)
            if respuesta.status_code == 409:
                # Misma identidad en reintentos, incluso si la primera respuesta se perdió.
                respuesta = client.patch(f"{OBJECTS_URL}/{objeto['id']}", json=objeto, headers=headers)
            respuesta.raise_for_status()
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        # No devolver respuestas de Google, JWT, claves ni información del pasajero en errores.
        raise HTTPException(502, "No se pudo preparar el boleto en Google Wallet. Intenta nuevamente.") from None

    signed = jwt.encode({"iss": email, "aud": "google", "typ": "savetowallet", "origins": [],
                         "iat": instante, "exp": instante + 600,
                         "payload": {"transitObjects": [{"id": objeto["id"]}]}}, key, algorithm="RS256")
    return {"url": f"https://pay.google.com/gp/v/save/{signed}"}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Crear una clase BUS sin sobrescribir una existente.")
    parser.add_argument("--nombre", required=True)
    parser.add_argument("--logo-url", required=True, help="Logo público HTTPS; para demo puede usarse el del ejemplo oficial.")
    args = parser.parse_args()
    try:
        print(json.dumps(crear_clase_wallet(args.nombre, args.logo_url)))
    except HTTPException as exc:
        parser.exit(1, f"{exc.detail}\n")
