from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.roles import Role, normalize_role
from app.models.core_models import Cooperativa, Usuario

password_hash = PasswordHash.recommended()


def acceso_cooperativa_activo(db: Session, user: Usuario) -> bool:
    if normalize_role(user.rol) != Role.USUARIO_COOPERATIVA.value or user.cooperativa_id is None:
        return True
    cooperativa = db.get(Cooperativa, user.cooperativa_id)
    return bool(cooperativa and cooperativa.activo)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return password_hash.verify(password, hashed_password)
    except (TypeError, ValueError):
        return False


def authenticate_user(db: Session, correo: str, password: str) -> Usuario | None:
    user = db.scalar(select(Usuario).where(Usuario.correo == correo.strip().lower()))
    if (
        user is None
        or not user.activo
        or user.password_hash is None
        or not verify_password(password, user.password_hash)
    ):
        return None
    if not acceso_cooperativa_activo(db, user):
        return None
    return user
