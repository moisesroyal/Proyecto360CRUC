from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ...core.config import settings
from ...core.database import get_db
from ...core.security import (
    create_access_token,
    create_reset_token,
    decode_reset_token,
    hash_password,
    reset_token_is_current,
    verify_password,
)
from ...models import (
    Carrera,
    Estudiante,
    EstadoActivo,
    Permiso,
    PlanEstudio,
    Rol,
    RolPermiso,
    Usuario,
)
from ...schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from ...services.audit import registrar_auditoria, registrar_evento
from ..deps import get_client_ip, get_current_user
from ..serializers import user_session

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> dict:
    identificador = payload.identifier.strip()
    usuario = db.scalar(
        select(Usuario)
        .where(
            or_(
                func.lower(Usuario.email) == identificador.lower(),
                Usuario.cedula == identificador,
                func.lower(Usuario.nombre) == identificador.lower(),
            )
        )
        .options(selectinload(Usuario.rol), selectinload(Usuario.estudiante), selectinload(Usuario.profesor))
    )
    if not usuario or not verify_password(payload.password, usuario.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas. Verifique sus datos.",
        )
    if not usuario.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta está inactiva. Contacte a la Secretaría Académica.",
        )

    usuario.ultimo_acceso = datetime.now(timezone.utc)
    registrar_auditoria(
        db, usuario, "LOGIN", "usuario", usuario.id_usuario, "Inicio de sesión", get_client_ip(request)
    )
    db.commit()
    db.refresh(usuario)

    token = create_access_token(str(usuario.id_usuario), usuario.rol.nombre)
    return {"access_token": token, "token_type": "bearer", "user": user_session(usuario)}


def _buscar_usuario(db: Session, identificador: str) -> Usuario | None:
    identificador = identificador.strip()
    return db.scalar(
        select(Usuario).where(
            or_(
                func.lower(Usuario.email) == identificador.lower(),
                Usuario.cedula == identificador,
                func.lower(Usuario.nombre) == identificador.lower(),
            )
        )
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)
) -> dict:
    usuario = _buscar_usuario(db, payload.identifier)
    generic_message = (
        "Si los datos coinciden con una cuenta activa, se generó un código de "
        "recuperación válido por unos minutos."
    )
    if not usuario or not usuario.activo:
        return {"message": generic_message}

    token = create_reset_token(usuario.id_usuario, usuario.password_hash)
    registrar_auditoria(
        db,
        usuario,
        "SOLICITAR_RESET",
        "usuario",
        usuario.id_usuario,
        "Solicitud de recuperación de contraseña",
        get_client_ip(request),
    )
    registrar_evento(
        db,
        f"Solicitud de recuperación de contraseña para {usuario.email}.",
        nivel="WARNING",
        origen="auth",
    )
    db.commit()

    response: dict = {"message": generic_message}
    if settings.password_reset_demo:
        response["reset_token"] = token
        response["expires_in_minutes"] = settings.password_reset_expire_minutes
        response["message"] = (
            "Código de recuperación generado en modo demostración. "
            f"Válido por {settings.password_reset_expire_minutes} minutos."
        )
    return response


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)
) -> dict:
    data = decode_reset_token(payload.token)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El código de recuperación es inválido o ya expiró.",
        )
    try:
        user_id = int(data.get("uid", 0))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El código de recuperación es inválido.",
        ) from None

    usuario = db.get(Usuario, user_id, with_for_update=True)
    if not usuario or not usuario.activo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta no está disponible para recuperación.",
        )
    if not reset_token_is_current(data, usuario.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El código ya fue utilizado o la contraseña cambió.",
        )
    if verify_password(payload.password, usuario.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La nueva contraseña debe ser diferente a la actual.",
        )

    usuario.password_hash = hash_password(payload.password)
    registrar_auditoria(
        db,
        usuario,
        "RESET_PASSWORD",
        "usuario",
        usuario.id_usuario,
        "Contraseña restablecida mediante código de recuperación",
        get_client_ip(request),
    )
    registrar_evento(
        db,
        f"Contraseña restablecida para {usuario.email}.",
        nivel="WARNING",
        origen="auth",
    )
    db.commit()
    return {"message": "Contraseña actualizada. Ya puede iniciar sesión."}


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> dict:
    existe = db.scalar(
        select(Usuario).where(
            or_(
                func.lower(Usuario.email) == payload.email.lower(),
                Usuario.cedula == payload.cedula,
            )
        )
    )
    if existe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo o número de cédula ya se encuentran registrados.",
        )

    rol = db.scalar(select(Rol).where(Rol.nombre == "estudiante"))
    if not rol:
        raise HTTPException(status_code=500, detail="El rol de estudiante no está configurado.")

    carrera = None
    if payload.id_carrera:
        carrera = db.get(Carrera, payload.id_carrera)
        if not carrera:
            raise HTTPException(status_code=404, detail="La carrera seleccionada no existe.")
    else:
        carrera = db.scalar(select(Carrera).order_by(Carrera.id_carrera))

    plan = None
    if payload.id_plan:
        plan = db.get(PlanEstudio, payload.id_plan)
        if not plan:
            raise HTTPException(status_code=404, detail="El plan de estudio no existe.")
    elif carrera:
        plan = db.scalar(
            select(PlanEstudio).where(PlanEstudio.id_carrera == carrera.id_carrera)
        )

    usuario = Usuario(
        id_rol=rol.id_rol,
        nombre=payload.nombre.strip(),
        email=payload.email.lower(),
        cedula=payload.cedula.strip(),
        password_hash=hash_password(payload.password),
        telefono=payload.telefono,
        activo=True,
    )
    db.add(usuario)
    db.flush()

    if carrera:
        estudiante = Estudiante(
            id_usuario=usuario.id_usuario,
            id_carrera=carrera.id_carrera,
            id_plan=plan.id_plan if plan else None,
            codigo=f"EST-{datetime.now().year}-{usuario.id_usuario:04d}",
            estado=EstadoActivo.ACTIVO,
            anio_ingreso=datetime.now().year,
        )
        db.add(estudiante)

    registrar_auditoria(
        db,
        usuario,
        "CREAR",
        "usuario",
        usuario.id_usuario,
        "Registro de nuevo estudiante desde el portal",
        get_client_ip(request),
    )
    registrar_evento(db, f"Nuevo estudiante registrado: {usuario.email}", origen="auth")
    db.commit()

    usuario = db.scalar(
        select(Usuario)
        .where(Usuario.id_usuario == usuario.id_usuario)
        .options(selectinload(Usuario.rol), selectinload(Usuario.estudiante), selectinload(Usuario.profesor))
    )
    token = create_access_token(str(usuario.id_usuario), usuario.rol.nombre)
    return {"access_token": token, "token_type": "bearer", "user": user_session(usuario)}


@router.get("/me")
def me(usuario: Usuario = Depends(get_current_user)) -> dict:
    return user_session(usuario)


@router.get("/permissions")
def mis_permisos(
    usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    filas = db.execute(
        select(Permiso.modulo, Permiso.accion)
        .join(RolPermiso, RolPermiso.id_permiso == Permiso.id_permiso)
        .where(RolPermiso.id_rol == usuario.id_rol)
        .order_by(Permiso.modulo, Permiso.accion)
    ).all()
    return {
        "rol": usuario.rol.nombre,
        "permisos": [{"modulo": modulo, "accion": accion} for modulo, accion in filas],
    }
