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
logger = logging.getLogger(__name__)


class SolicitudRecuperacion(BaseModel):
    correo: str = Field(max_length=100, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class RestablecerContrasena(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    nueva: str = Field(min_length=12, max_length=128)


def enviar_recuperacion(destino, enlace):
    try:
        enviar_correo(destino, "Restablece tu contraseña",
                      f"Abre este enlace en los próximos 15 minutos para cambiar tu contraseña:\n\n{enlace}\n\n"
                      "Si no solicitaste el cambio, puedes ignorar este correo.")
    except Exception:
        logger.warning("No se pudo entregar un correo de recuperación.")


@router.post("/recuperar", status_code=202)
def recuperar_contrasena(payload: SolicitudRecuperacion, tareas: BackgroundTasks, db: Session = Depends(get_db)):
    base = (os.getenv("PUBLIC_WEB_URL") or "http://localhost:8080").rstrip("/")
    url = urlsplit(base)
    if not correo_configurado() or url.scheme not in ("http", "https") or not url.hostname or url.query or url.fragment:
        raise HTTPException(503, "El servicio de recuperación por correo no está disponible en este momento.")
    usuario = db.scalar(select(Usuario).where(Usuario.correo == payload.correo.lower(),
                                              Usuario.activo.is_(True)).with_for_update())
    ahora = ahora_utc()
    if usuario and (not usuario.recuperacion_vence or usuario.recuperacion_vence <= ahora + timedelta(minutes=13)):
        token = secrets.token_urlsafe(32)
        correo = usuario.correo
        usuario.recuperacion_hash = hashlib.sha256(token.encode()).hexdigest()
        usuario.recuperacion_vence = ahora + timedelta(minutes=15)
        db.commit()
        tareas.add_task(enviar_recuperacion, correo, f"{base}/restablecer-contrasena#{token}")
    return {"mensaje": "Si el correo está registrado, recibirás un enlace para restablecer tu contraseña."}


@router.post("/restablecer", status_code=204)
def restablecer_contrasena(payload: RestablecerContrasena, db: Session = Depends(get_db)):
    if not payload.nueva.strip():
        raise HTTPException(422, "Ingresa una contraseña nueva válida.")
    huella = hashlib.sha256(payload.token.encode()).hexdigest()
    usuario = db.scalar(select(Usuario).where(Usuario.recuperacion_hash == huella, Usuario.activo.is_(True),
                                              Usuario.recuperacion_vence > ahora_utc()).with_for_update())
    if not usuario:
        raise HTTPException(400, "El enlace venció o ya se utilizó. Solicita uno nuevo.")
    usuario.password_hash = password_hash.hash(payload.nueva)
    usuario.recuperacion_hash = usuario.recuperacion_vence = None
    db.commit()
    return Response(status_code=204)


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
from app.schemas.auth import RegistroRequest


@router.post("/registro", response_model=UserResponse, status_code=201)
def registro(payload: RegistroRequest, db: Session = Depends(get_db)):
    # La API pública siempre crea clientes.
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
