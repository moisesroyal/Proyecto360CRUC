"""Generador de estudiantes ficticios para pruebas de carga académica."""
from __future__ import annotations

import time
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.security import hash_password
from ..models import (
    Carrera,
    Estudiante,
    EstadoActivo,
    EstadoGrupo,
    Grupo,
    Matricula,
    PeriodoAcademico,
    PlanEstudio,
    PlanMateria,
    Prerrequisito,
    Rol,
    Sede,
    Usuario,
)
from .audit import registrar_evento
from .enrollment_service import cupos_disponibles, matricular

PROVINCIAS = [
    ("Panamá", "PA"),
    ("Coclé", "CO"),
    ("Veraguas", "VG"),
    ("Chiriquí", "CH"),
    ("Bocas del Toro", "BT"),
    ("Colón", "CN"),
    ("Darién", "DA"),
    ("Herrera", "HE"),
    ("Los Santos", "LS"),
    ("Panamá Oeste", "PO"),
]

NOMBRES = [
    "Ana", "Carlos", "María", "José", "Lucía", "Andrés", "Sofía", "Luis",
    "Camila", "Jorge", "Valeria", "Miguel", "Mariana", "Alejandro", "Daniela",
    "Ricardo", "Gabriela", "Fernando", "Natalia", "Roberto",
]

APELLIDOS = [
    "Rodríguez", "Gómez", "Pérez", "Batista", "Herrera", "Vargas", "Quintero",
    "Salazar", "Cedeño", "Mendoza", "Ramos", "Fuente", "Sánchez", "Torres",
    "Conte", "Ruiz", "Arias", "Vega", "Moreno", "Castro",
]


def _nombre(index: int) -> str:
    return (
        f"{NOMBRES[(index - 1) % len(NOMBRES)]} "
        f"{APELLIDOS[((index - 1) // len(NOMBRES)) % len(APELLIDOS)]}"
    )


def generar_estudiantes(db: Session, cantidad: int, ip: str = "127.0.0.1") -> dict:
    inicio = time.perf_counter()
    periodo = db.scalar(
        select(PeriodoAcademico)
        .where(PeriodoAcademico.matricula_abierta.is_(True))
        .order_by(PeriodoAcademico.anio.desc(), PeriodoAcademico.numero.desc())
        .limit(1)
    )
    if not periodo:
        raise ValueError("No hay un período con matrícula abierta.")

    rol = db.scalar(select(Rol).where(Rol.nombre == "estudiante"))
    carreras = list(
        db.scalars(
            select(Carrera).where(Carrera.activo.is_(True)).order_by(Carrera.codigo)
        ).all()
    )
    sedes = {sede.provincia: sede for sede in db.scalars(select(Sede)).all()}
    if not rol or not carreras:
        raise ValueError("Faltan roles o carreras activas para la prueba.")

    creados = 0
    matriculados = 0
    omitidos = 0
    errores: list[str] = []
    muestra: list[dict] = []

    for index in range(1, cantidad + 1):
        provincia, codigo_provincia = PROVINCIAS[(index - 1) % len(PROVINCIAS)]
        carrera = carreras[(index - 1) % len(carreras)]
        plan = db.scalar(
            select(PlanEstudio)
            .where(
                PlanEstudio.id_carrera == carrera.id_carrera,
                PlanEstudio.estado == EstadoActivo.ACTIVO,
            )
            .order_by(PlanEstudio.anio.desc())
            .limit(1)
        )
        email = f"carga{index:03d}@{codigo_provincia.lower()}.universidad.local"
        cedula = f"{codigo_provincia}-{index:04d}-2026"
        codigo_estudiante = f"CARGA-2026-{index:04d}"

        try:
            usuario = db.scalar(select(Usuario).where(Usuario.email == email))
            if not usuario:
                usuario = Usuario(
                    id_rol=rol.id_rol,
                    id_sede=sedes[provincia].id_sede if provincia in sedes else None,
                    nombre=_nombre(index),
                    email=email,
                    cedula=cedula,
                    password_hash=hash_password("password123"),
                    activo=True,
                )
                db.add(usuario)
                db.flush()

            estudiante = db.scalar(
                select(Estudiante).where(Estudiante.id_usuario == usuario.id_usuario)
            )
            if not estudiante:
                estudiante = Estudiante(
                    id_usuario=usuario.id_usuario,
                    id_carrera=carrera.id_carrera,
                    id_plan=plan.id_plan if plan else None,
                    codigo=codigo_estudiante,
                    estado=EstadoActivo.ACTIVO,
                    indice_academico=2.0 + (index % 10) / 10,
                    anio_ingreso=2026,
                )
                db.add(estudiante)
                db.flush()
                creados += 1

            ya_matriculado = db.scalar(
                select(Matricula).where(
                    Matricula.id_estudiante == estudiante.id_estudiante,
                    Matricula.id_periodo == periodo.id_periodo,
                )
            )
            if ya_matriculado:
                omitidos += 1
                continue

            candidatos = db.scalars(
                select(Grupo)
                .join(PlanMateria, PlanMateria.id_materia == Grupo.id_materia)
                .where(
                    Grupo.id_periodo == periodo.id_periodo,
                    Grupo.estado == EstadoGrupo.ABIERTO,
                    PlanMateria.id_plan == plan.id_plan if plan else False,
                )
            ).all()
            elegibles = [
                grupo
                for grupo in candidatos
                if cupos_disponibles(db, grupo) > 0
                and not db.scalar(
                    select(func.count())
                    .select_from(Prerrequisito)
                    .where(Prerrequisito.id_materia == grupo.id_materia)
                )
            ]
            if not elegibles:
                errores.append(f"{codigo_estudiante}: sin grupos elegibles en {carrera.codigo}")
                continue
            grupo = max(elegibles, key=lambda item: cupos_disponibles(db, item))
            matricular(db, usuario, periodo.id_periodo, [grupo.id_grupo], ip=ip)
            matriculados += 1
            if len(muestra) < 5:
                muestra.append(
                    {
                        "codigo": codigo_estudiante,
                        "nombre": usuario.nombre,
                        "provincia": provincia,
                        "carrera": carrera.codigo,
                        "grupo": grupo.codigo,
                    }
                )
        except Exception as exc:
            db.rollback()
            errores.append(f"{codigo_estudiante}: {str(exc)[:160]}")

    registrar_evento(
        db,
        f"Prueba de carga: {cantidad} solicitados, {creados} creados, "
        f"{matriculados} matriculados, {omitidos} omitidos, {len(errores)} errores.",
        nivel="INFO",
        origen="load_test",
    )
    db.commit()
    return {
        "solicitados": cantidad,
        "creados": creados,
        "matriculados": matriculados,
        "omitidos": omitidos,
        "errores": errores[:10],
        "total_errores": len(errores),
        "provincias": len(PROVINCIAS),
        "periodo": periodo.nombre,
        "duracion_segundos": round(time.perf_counter() - inicio, 2),
        "muestra": muestra,
        "generado_el": date.today().isoformat(),
    }
