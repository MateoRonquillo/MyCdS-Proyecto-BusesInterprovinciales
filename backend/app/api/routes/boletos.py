import logging

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import get_current_user, require_roles
from app.core.roles import Role, normalize_role
from app.db.database import get_db, SessionLocal
from app.services.operacion import ahora_utc, hoy, puntos_ruta, notificar, asignacion_tripulante
from app.services.correo import correo_configurado, enviar_correo
from app.services.google_wallet import crear_enlace_wallet
from app.services.boleto_pdf import codigo_qr_boleto, generar_boleto_pdf
from app.models.core_models import Abordaje, Bus, Frecuencia, Ruta, Boleto, Pago, Reserva, Usuario

router = APIRouter(prefix="/boletos", tags=["boletos"])
logger = logging.getLogger(__name__)
STAFF_ROLES = (Role.ADMINISTRADOR, Role.OFICINISTA, Role.CHOFER, Role.AYUDANTE)
OWNER_OR_STAFF = {normalize_role(role) for role in STAFF_ROLES}


class ValidarBoletoRequest(BaseModel):
    codigo: str = Field(min_length=20, max_length=64)


def _approved_payment_exists(db: Session, reservation_id: int) -> bool:
    return db.scalar(
        select(Pago.id).where(
            Pago.reserva_id == reservation_id,
            Pago.estado == "APROBADO",
        ).limit(1)
    ) is not None


def obtener_boleto_autorizado(reserva_id, db, user):
    reservation = db.get(Reserva, reserva_id)
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reserva no encontrada")
    if normalize_role(user.rol) not in OWNER_OR_STAFF and reservation.usuario_id != user.id:
        raise HTTPException(status_code=403, detail="No tiene permiso para consultar este boleto")
    if reservation.estado != "CONFIRMADA" or not _approved_payment_exists(db, reservation.id):
        raise HTTPException(status_code=409, detail="El boleto estará disponible cuando el pago sea aprobado")
    ticket = db.scalar(select(Boleto).where(Boleto.reserva_id == reservation.id))
    if ticket is None:
        raise HTTPException(status_code=404, detail="Boleto no encontrado")

    _verificar_personal(db, reservation, user)
    return reservation, ticket


@router.get("/{reserva_id}/qr", summary="Descargar el QR de un boleto pagado")
def get_ticket_qr(reserva_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    _, ticket = obtener_boleto_autorizado(reserva_id, db, user)
    return StreamingResponse(
        codigo_qr_boleto(ticket.codigo),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="boleto-{reserva_id}.png"'},
    )


@router.post("/validar", summary="Validar un boleto en el abordaje")
def validate_ticket(
    payload: ValidarBoletoRequest,
    db: Session = Depends(get_db),
    _user: Usuario = Depends(require_roles(*STAFF_ROLES)),
) -> dict[str, object]:
    ticket = db.scalar(select(Boleto).where(Boleto.codigo == payload.codigo))
    if ticket is None:
        raise HTTPException(status_code=404, detail="Código de boleto inválido")
    reservation = db.get(Reserva, ticket.reserva_id)
    if (
        reservation is None
        or reservation.estado != "CONFIRMADA"
        or not _approved_payment_exists(db, ticket.reserva_id)
    ):
        raise HTTPException(status_code=409, detail="El boleto no está habilitado para abordar")
    _verificar_personal(db, reservation, _user)
    if reservation.fecha_viaje != hoy():
        raise HTTPException(409, "El boleto no corresponde a la fecha de hoy")
    if db.scalar(select(Abordaje.id).where(Abordaje.boleto_id == ticket.id)):
        raise HTTPException(409, "El boleto ya fue utilizado")
    frecuencia = db.get(Frecuencia, reservation.frecuencia_id)
    bus = db.get(Bus, reservation.bus_asignado_id or frecuencia.bus_id)
    puntos = puntos_ruta(db, db.get(Ruta, frecuencia.ruta_id))
    return {
        "pasajero": reservation.pasajero_nombre,
        "tipo_pasajero": reservation.tipo_pasajero,
        "origen": puntos[reservation.origen_orden][0],
        "destino": puntos[reservation.destino_orden][0],
        "bus": f"{bus.numero_disco} · {bus.placa}",
        "valido": True,
        "reserva_id": reservation.id,
        "fecha_viaje": reservation.fecha_viaje,
        "asiento": reservation.asiento,
    }



def _verificar_personal(db, reservation, user):
    rol = normalize_role(user.rol)
    if rol in {"chofer", "ayudante"}:
        frecuencia = db.get(Frecuencia, reservation.frecuencia_id)
        bus = db.get(Bus, reservation.bus_asignado_id or frecuencia.bus_id)
        if not user.cooperativa_id or bus.cooperativa_id != user.cooperativa_id:
            raise HTTPException(403, "El boleto pertenece a otra cooperativa")
        asignado, jornada = asignacion_tripulante(db, bus, frecuencia.id, reservation.fecha_viaje, rol)
        if (jornada and asignado != user.id) or (not jornada and asignado is not None and asignado != user.id):
            raise HTTPException(403, "Este boleto corresponde a una unidad asignada a otra cuenta.")


@router.post("/abordar", status_code=201)
def registrar_abordaje(payload: ValidarBoletoRequest, db: Session = Depends(get_db), user: Usuario = Depends(require_roles(*STAFF_ROLES))):
    datos = validate_ticket(payload, db, user)
    ticket = db.scalar(select(Boleto).where(Boleto.codigo == payload.codigo))
    db.add(Abordaje(boleto_id=ticket.id, registrado_por_id=user.id))
    reserva = db.get(Reserva, ticket.reserva_id)
    notificar(db, reserva.usuario_id, f"Abordaje registrado para reserva {reserva.id}.")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "El boleto ya fue utilizado") from None
    return {**datos, "abordaje_registrado": True}


@router.get("/{reserva_id}/descarga", summary="Descargar boleto en PDF",
            responses={200: {"content": {"application/pdf": {}}}}, response_class=Response)
def descargar_boleto(reserva_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    reserva, boleto = obtener_boleto_autorizado(reserva_id, db, user)
    return Response(generar_boleto_pdf(db, reserva, boleto), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="boleto-{reserva_id}.pdf"',
                             "Cache-Control": "no-store"})


def entregar_boletos(db, reserva_ids):
    if not correo_configurado():
        raise HTTPException(503, "El envío por correo no está disponible en este momento.")
    compra = db.execute(select(Reserva, Boleto).join(Boleto, Boleto.reserva_id == Reserva.id)
        .where(Reserva.id.in_(reserva_ids), Reserva.estado == "CONFIRMADA",
               select(Pago.id).where(Pago.reserva_id == Reserva.id, Pago.estado == "APROBADO").exists())
        .order_by(Reserva.id).with_for_update()).all()
    if not compra or len(compra) != len(reserva_ids) or len({r.usuario_id for r, _ in compra}) != 1:
        raise HTTPException(409, "Los boletos aún no están disponibles para enviar.")
    comprador = db.get(Usuario, compra[0][0].usuario_id)
    if not comprador or normalize_role(comprador.rol) != Role.CLIENTE:
        return
    correo_comprador = comprador.correo.strip().lower()
    contactos = {}
    for reserva, boleto in compra:
        correo = reserva.pasajero_correo
        if correo and correo != correo_comprador and not boleto.correo_pasajero_enviado_en:
            contactos.setdefault(correo, []).append((reserva, boleto))

    envios = []
    if not any(boleto.correo_enviado_en for _, boleto in compra):
        envios.append((correo_comprador, compra, True))
    envios.extend((correo, boletos, False) for correo, boletos in contactos.items())
    fallos = False
    for correo, boletos, es_compra in envios:
        try:
            cantidad = len(boletos)
            asunto = f"Tu boleto de viaje #{boletos[0][0].id}" if cantidad == 1 else f"Tus {cantidad} boletos de viaje"
            cuerpo = "Adjuntamos tus boletos en PDF. Cada archivo incluye el QR de abordaje."
            if es_compra:
                cuerpo += " También puedes descargarlos desde Mis compras."
            adjuntos = [(f"boleto-{r.id}.pdf", generar_boleto_pdf(db, r, b)) for r, b in boletos]
            enviar_correo(correo, asunto, cuerpo, adjuntos)
        except Exception:
            logger.warning("Falló el envío de boletos para las reservas %s.", [r.id for r, _ in boletos])
            fallos = True
            continue
        enviado_en = ahora_utc()
        for _, boleto in boletos:
            if es_compra:
                boleto.correo_enviado_en = enviado_en
            else:
                boleto.correo_pasajero_enviado_en = enviado_en
    db.commit()
    if fallos:
        raise HTTPException(503, "Algunos boletos no pudieron enviarse.")


def enviar_boletos_emitidos(reserva_ids):
    if not correo_configurado():
        return
    with SessionLocal() as db:
        try:
            entregar_boletos(db, reserva_ids)
        except HTTPException:
            pass


@router.post("/{reserva_id}/wallet/google", summary="Preparar boleto para Google Wallet")
def google_wallet(reserva_id: int, response: Response, db: Session = Depends(get_db),
                  user: Usuario = Depends(require_roles(Role.CLIENTE))):
    reserva, boleto = obtener_boleto_autorizado(reserva_id, db, user)
    if db.scalar(select(Abordaje.id).where(Abordaje.boleto_id == boleto.id)):
        raise HTTPException(409, "El boleto ya fue utilizado")
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return crear_enlace_wallet(db, reserva, boleto)
