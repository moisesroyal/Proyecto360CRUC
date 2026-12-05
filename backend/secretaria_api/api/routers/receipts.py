"""Recibos de matrícula en PDF y datos para vista previa."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ...core.database import get_db
from ...models import (
    DetalleMatricula,
    Estudiante,
    Grupo,
    Horario,
    Matricula,
    Profesor,
    Usuario,
)
from ...services.receipts import receipt_data, render_receipt_pdf
from ..deps import STAFF_ROLES, get_current_user

router = APIRouter(prefix="/receipts", tags=["Recibos"])


def _matricula_query():
    return select(Matricula).options(
        selectinload(Matricula.estudiante).selectinload(Estudiante.usuario),
        selectinload(Matricula.estudiante)
        .selectinload(Estudiante.usuario)
        .selectinload(Usuario.sede),
        selectinload(Matricula.estudiante).selectinload(Estudiante.carrera),
        selectinload(Matricula.estudiante).selectinload(Estudiante.plan),
        selectinload(Matricula.periodo),
        selectinload(Matricula.pagos),
        selectinload(Matricula.detalles).selectinload(DetalleMatricula.grupo).selectinload(Grupo.materia),
        selectinload(Matricula.detalles).selectinload(DetalleMatricula.grupo).selectinload(Grupo.profesor).selectinload(Profesor.usuario),
        selectinload(Matricula.detalles).selectinload(DetalleMatricula.grupo).selectinload(Grupo.sede),
        selectinload(Matricula.detalles).selectinload(DetalleMatricula.grupo).selectinload(Grupo.horarios).selectinload(Horario.aula),
    )


def _obtener_matricula(
    id_matricula: int, usuario: Usuario, db: Session
) -> Matricula:
    matricula = db.scalar(_matricula_query().where(Matricula.id_matricula == id_matricula))
    if not matricula:
        raise HTTPException(status_code=404, detail="Matrícula no encontrada.")
    if usuario.rol.nombre in STAFF_ROLES:
        return matricula
    estudiante = db.scalar(
        select(Estudiante).where(Estudiante.id_usuario == usuario.id_usuario)
    )
    if not estudiante or matricula.id_estudiante != estudiante.id_estudiante:
        raise HTTPException(
            status_code=403, detail="No puede consultar el recibo de otro estudiante."
        )
    return matricula


@router.get("/{id_matricula}/data")
def datos_recibo(
    id_matricula: int,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    matricula = _obtener_matricula(id_matricula, usuario, db)
    return receipt_data(matricula)


@router.get("/{id_matricula}/pdf")
def descargar_recibo(
    id_matricula: int,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    matricula = _obtener_matricula(id_matricula, usuario, db)
    data = receipt_data(matricula)
    pdf = render_receipt_pdf(data)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="recibo-{data["numero_recibo"]}.pdf"'
        },
    )
