"""Prueba controlada de matrículas masivas con datos ficticios."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.database import get_db
from ...models import Usuario
from ...services.audit import registrar_auditoria
from ...services.load_test import generar_estudiantes
from ..deps import get_client_ip, require_superadmin

router = APIRouter(prefix="/load-test", tags=["Prueba de carga"])


class LoadTestRequest(BaseModel):
    cantidad: int = Field(default=100, ge=1, le=settings.load_test_max_students)


@router.post("/students")
def ejecutar_prueba(
    payload: LoadTestRequest,
    request: Request,
    usuario: Usuario = Depends(require_superadmin),
    db: Session = Depends(get_db),
) -> dict:
    if not settings.load_test_enabled:
        raise HTTPException(
            status_code=403, detail="La prueba de carga está desactivada en este entorno."
        )
    try:
        resultado = generar_estudiantes(
            db, payload.cantidad, ip=get_client_ip(request)
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    registrar_auditoria(
        db,
        usuario,
        "LOAD_TEST",
        "matricula",
        None,
        f"{resultado['matriculados']} matrículas ficticias generadas",
        get_client_ip(request),
    )
    db.commit()
    return resultado
