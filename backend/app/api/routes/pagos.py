from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import secrets
from uuid import uuid4

from fastapi import Body, APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.core.roles import Role, normalize_role
from app.db.database import get_db
from app.services.correo_boletos import encolar_boleto
from app.models.core_models import Boleto, Pago, PagoEstadoHistorial, Reserva, Usuario
from app.services.operacion import ahora_utc, hoy, notificar, vencer_reserva
from app.schemas.pagos import (
    AprobacionPagoRequest,
    EstadoPago,
    PagoCreate,
    PagoLote,
    PagoEstadoHistorialResponse,
    PagoResponse,
    RechazoPagoRequest,
)

router = APIRouter(prefix="/pagos", tags=["pagos"])
STAFF_ROLES = (Role.ADMINISTRADOR, Role.OFICINISTA)
STAFF_ROLE_VALUES = {normalize_role(role) for role in STAFF_ROLES}
CENTAVO = Decimal("0.01")


def _get_payment(db: Session, payment_id: int) -> Pago:
    payment = db.get(Pago, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Pago no encontrado")
    return payment


def _get_reservation_for_update(db: Session, reservation_id: int) -> Reserva:
    reservation = db.scalar(
        select(Reserva).where(Reserva.id == reservation_id).with_for_update()
    )
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reserva no encontrada")
    return reservation


def _obtener_revision(db: Session, payment_id: int):
    pago = _get_payment(db, payment_id)
    filtro = Pago.lote_id == pago.lote_id if pago.lote_id else Pago.id == payment_id
    ids = list(db.scalars(select(Pago.reserva_id).where(filtro).order_by(Pago.reserva_id)))
    reservas = {id_reserva: _get_reservation_for_update(db, id_reserva) for id_reserva in ids}
    pagos = list(db.scalars(select(Pago).where(filtro).order_by(Pago.id)
                           .with_for_update().execution_options(populate_existing=True)))
    if any(p.estado != EstadoPago.PENDIENTE.value for p in pagos):
        raise HTTPException(409, "El pago ya fue revisado")
    if any(r.estado != "PAGO_EN_REVISION" for r in reservas.values()):
        raise HTTPException(409, "La reserva no está en revisión de pago")
    return pago, [(p, reservas[p.reserva_id]) for p in pagos]


def _ensure_payment_access(db: Session, payment: Pago, user: Usuario) -> None:
    if normalize_role(user.rol) in STAFF_ROLE_VALUES:
        return
    reservation = db.get(Reserva, payment.reserva_id)
    if reservation is None or reservation.usuario_id != user.id:
        raise HTTPException(status_code=403, detail="No tiene permiso para consultar este pago")


def _record_status_change(
    db: Session,
    payment: Pago,
    previous_status: str | None,
    changed_by: Usuario,
    reason: str | None = None,
) -> None:
    db.add(
        PagoEstadoHistorial(
            pago_id=payment.id,
            estado_anterior=previous_status,
            estado_nuevo=payment.estado,
            cambiado_por_id=changed_by.id,
            motivo=reason,
        )
    )


@router.post(
    "",
    response_model=PagoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un pago para revisión",
)
def create_payment(
    payload: PagoCreate,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
) -> Pago:
    return registrar_pagos(db, user, payload, [payload.reserva_id])[0]


@router.post("/lote", response_model=list[PagoResponse], status_code=201)
def registrar_lote(
    payload: PagoLote, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user),
):
    return registrar_pagos(db, user, payload, payload.reserva_ids)


def registrar_pagos(db, user, payload, ids):
    reservas = [_get_reservation_for_update(db, id_reserva) for id_reserva in sorted(ids)]
    for reserva in reservas:
        validar_pago(db, user, payload, reserva)

    if len({r.usuario_id for r in reservas}) > 1:
        raise HTTPException(422, "Todas las reservas deben pertenecer a la misma cuenta.")
    compras = {r.compra_id for r in reservas}
    if len(compras) > 1:
        raise HTTPException(422, "Registra el pago de cada compra por separado.")
    compra_id = reservas[0].compra_id
    if compra_id:
        pendientes = set(db.scalars(select(Reserva.id).where(
            Reserva.compra_id == compra_id, Reserva.estado == "PENDIENTE",
        )))
        if pendientes != set(ids):
            raise HTTPException(422, "Incluye todos los boletos pendientes de esta compra.")

    expected = sum(Decimal(str(r.precio)).quantize(CENTAVO, rounding=ROUND_HALF_UP) for r in reservas)
    submitted = payload.monto.quantize(CENTAVO, rounding=ROUND_HALF_UP)
    if submitted != expected:
        raise HTTPException(422, f"El monto debe coincidir con el total de la reserva ({expected})")
    monto_lote = float(expected) if len(reservas) > 1 else None
    lote_id = uuid4().hex if monto_lote is not None else None
    pagos = [agregar_pago(db, user, payload, reserva, monto_lote, lote_id) for reserva in reservas]
    db.commit()
    return pagos


def validar_pago(db, user, payload, reservation):
    is_staff = normalize_role(user.rol) in STAFF_ROLE_VALUES
    if not is_staff and reservation.usuario_id != user.id:
        raise HTTPException(status_code=403, detail="No tiene permiso para pagar esta reserva")
    if reservation.fecha_viaje < hoy():
        raise HTTPException(409, "El viaje ya venció")
    if payload.metodo_pago.value == "EFECTIVO" and not is_staff:
        raise HTTPException(403, "El efectivo solo se registra en ventanilla")
    if reservation.estado != "PENDIENTE":
        raise HTTPException(status_code=409, detail="La reserva no está pendiente de pago")
    if reservation.vence_en and reservation.vence_en <= ahora_utc():
        vencer_reserva(db, reservation)
        db.commit()
        raise HTTPException(409, "Venció el plazo de cinco minutos para registrar el pago")
    pending_payment = db.scalar(
        select(Pago.id).where(
            Pago.reserva_id == reservation.id,
            Pago.estado == EstadoPago.PENDIENTE.value,
        )
    )
    if pending_payment is not None:
        raise HTTPException(status_code=409, detail="La reserva ya tiene un pago en revisión")


def agregar_pago(db, user, payload, reservation, monto_lote, lote_id):
    payment = Pago(
        reserva_id=reservation.id,
        registrado_por_id=user.id,
        metodo_pago=payload.metodo_pago.value,
        monto=reservation.precio,
        monto_lote=monto_lote,
        lote_id=lote_id,
        referencia=payload.referencia,
        comprobante=payload.comprobante,
        estado=EstadoPago.PENDIENTE.value,
    )
    reservation.estado = "PAGO_EN_REVISION"
    db.add(payment)
    db.flush()
    _record_status_change(db, payment, None, user)
    notificar(db, reservation.usuario_id, f"Pago de reserva {reservation.id} recibido para revisión.")
    return payment


@router.get("", response_model=list[PagoResponse], summary="Listar pagos")
def list_payments(
    estado: EstadoPago | None = Query(default=None),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
) -> list[Pago]:
    query = select(Pago).order_by(Pago.creado_en.desc(), Pago.id.desc())
    if normalize_role(user.rol) not in STAFF_ROLE_VALUES:
        query = query.join(Reserva, Pago.reserva_id == Reserva.id).where(
            Reserva.usuario_id == user.id
        )
    if estado is not None:
        query = query.where(Pago.estado == estado.value)
    return list(db.scalars(query))


@router.get("/{payment_id}", response_model=PagoResponse, summary="Consultar un pago")
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
) -> Pago:
    payment = _get_payment(db, payment_id)
    _ensure_payment_access(db, payment, user)
    return payment


@router.get(
    "/{payment_id}/historial",
    response_model=list[PagoEstadoHistorialResponse],
    summary="Consultar el historial de estados de un pago",
)
def get_payment_status_history(
    payment_id: int,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
) -> list[PagoEstadoHistorial]:
    payment = _get_payment(db, payment_id)
    _ensure_payment_access(db, payment, user)
    query = (
        select(PagoEstadoHistorial)
        .where(PagoEstadoHistorial.pago_id == payment.id)
        .order_by(PagoEstadoHistorial.cambiado_en, PagoEstadoHistorial.id)
    )
    return list(db.scalars(query))


@router.post(
    "/{payment_id}/aprobar",
    response_model=PagoResponse,
    summary="Aprobar un pago y confirmar la reserva",
)
def approve_payment(
    payment_id: int,
    payload: AprobacionPagoRequest = Body(default=AprobacionPagoRequest()),
    db: Session = Depends(get_db),
    reviewer: Usuario = Depends(require_roles(*STAFF_ROLES)),
) -> Pago:
    payment, revision = _obtener_revision(db, payment_id)
    if any(r.fecha_viaje < hoy() for _, r in revision):
        raise HTTPException(409, "El viaje ya venció")
    if not payload.descuento_verificado and any(r.tipo_pasajero != "GENERAL" for _, r in revision):
        raise HTTPException(422, "Verifique la cédula y el respaldo de cada descuento antes de aprobar")
    revisado_en = datetime.now(timezone.utc)
    for pago, reserva in revision:
        pago.estado = EstadoPago.APROBADO.value
        pago.revisado_por_id = reviewer.id
        pago.revisado_en = revisado_en
        reserva.estado = "CONFIRMADA"
        if db.scalar(select(Boleto.id).where(Boleto.reserva_id == reserva.id)) is None:
            db.add(Boleto(reserva_id=reserva.id, codigo=secrets.token_urlsafe(32)))
        propietario = db.get(Usuario, reserva.usuario_id)
        encolar_boleto(db, reserva.id, propietario.correo if propietario else None)
        _record_status_change(db, pago, EstadoPago.PENDIENTE.value, reviewer)
    ids = [r.id for _, r in revision]
    aviso = "Tu boleto está disponible" if len(ids) == 1 else f"Tus {len(ids)} boletos están disponibles"
    notificar(db, revision[0][1].usuario_id, f"Pago aprobado. {aviso} en Mis compras.")
    db.commit()
    db.refresh(payment)
    return payment


@router.post(
    "/{payment_id}/rechazar",
    response_model=PagoResponse,
    summary="Rechazar un pago y devolver la reserva a pendiente",
)
def reject_payment(
    payment_id: int,
    payload: RechazoPagoRequest,
    db: Session = Depends(get_db),
    reviewer: Usuario = Depends(require_roles(*STAFF_ROLES)),
) -> Pago:
    payment, revision = _obtener_revision(db, payment_id)
    revisado_en = datetime.now(timezone.utc)
    for pago, reserva in revision:
        pago.estado = EstadoPago.RECHAZADO.value
        pago.motivo_rechazo = payload.motivo
        pago.revisado_por_id = reviewer.id
        pago.revisado_en = revisado_en
        reserva.estado = "PENDIENTE"
        if reserva.vence_en and reserva.vence_en <= ahora_utc():
            vencer_reserva(db, reserva)
        _record_status_change(db, pago, EstadoPago.PENDIENTE.value, reviewer, payload.motivo)
    notificar(db, revision[0][1].usuario_id, f"Pago rechazado: {payload.motivo}")
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/{payment_id}/comprobante")
def ver_comprobante(payment_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    payment = _get_payment(db, payment_id)
    _ensure_payment_access(db, payment, user)
    if not payment.comprobante:
        raise HTTPException(404, "Este pago no tiene comprobante")
    return {"comprobante": payment.comprobante}
