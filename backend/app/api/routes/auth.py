from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.core.roles import Role, normalize_role
from app.core.security import create_access_token
from app.db.database import get_db
from app.models.core_models import Usuario
from app.schemas.auth import LoginRequest, LoginResponse, UserResponse
from app.services.auth import authenticate_user
from app.services.operacion import cedula_valida

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse, summary="Iniciar sesión")
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
) -> LoginResponse:
    user = authenticate_user(db, credentials.correo, credentials.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
        )
    return LoginResponse(
        access_token=create_access_token(str(user.id)),
        usuario=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse, summary="Obtener usuario actual")
def read_current_user(user: Usuario = Depends(get_current_user)) -> Usuario:
    return user


class ConsultaPasajero(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    cedula: str = Field(min_length=10, max_length=10)

    @field_validator("cedula")
    @classmethod
    def validar_cedula(cls, valor):
        if not cedula_valida(valor):
            raise ValueError("Cédula ecuatoriana inválida")
        return valor


@router.post("/pasajero-registrado")
def consultar_pasajero(
    payload: ConsultaPasajero,
    response: Response,
    db: Session = Depends(get_db),
    user: Usuario = Depends(require_roles(Role.CLIENTE, Role.OFICINISTA, Role.ADMINISTRADOR)),
):
    cuenta = db.scalar(select(Usuario).where(Usuario.cedula == payload.cedula, Usuario.activo.is_(True)))
    if not cuenta or normalize_role(cuenta.rol) != Role.CLIENTE:
        raise HTTPException(404, "No encontramos un pasajero registrado con esa cédula.",
                            headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    datos = {"nombre": cuenta.nombre}
    if normalize_role(user.rol) == Role.CLIENTE:
        datos["correo"] = cuenta.correo
    return datos

from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from app.schemas.auth import RegistroRequest


@router.post("/registro", response_model=UserResponse, status_code=201)
def registro(payload: RegistroRequest, db: Session = Depends(get_db)):
    # La API pública siempre crea clientes. Los otros roles se provisionan por CLI.
    usuario = Usuario(nombre=payload.nombre.strip(), correo=payload.correo.strip().lower(), cedula=payload.cedula,
        rol="cliente", password_hash=PasswordHash.recommended().hash(payload.password))
    db.add(usuario)
    try:
        db.commit()
        db.refresh(usuario)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Correo o cédula ya registrados") from None
    return usuario
