"""Sección del estudiante: grades."""
from __future__ import annotations

from functools import partial

from nicegui import ui

from ...api_client import ApiError
from ...components import (
    alert,
    badge,
    badge_html,
    card,
    empty,
    entity_row,
    fmt_date,
    fmt_money,
    grid,
    kpis,
    page_intro,
    raw,
    stat_line,
    table,
    tone_for,
)
from ...session import api
from .common import esc_html


async def render_student_grades(user: dict) -> None:
    client = api()
    data = await client.get("/dashboard/student")
    calificaciones = await client.get("/enrollments/me/calificaciones")
    page_intro(
        "Consulta tus calificaciones por asignatura y evaluación. La nota final se "
        "calcula con las ponderaciones registradas por el docente."
    )
    notas = [c["nota"] for c in calificaciones]
    promedio = round(sum(notas) / len(notas), 1) if notas else 0
    kpis(
        [
            ("Calificaciones", len(calificaciones), "Evaluaciones registradas"),
            ("Promedio", promedio, "Sobre 100 puntos"),
            ("Índice académico", data["resumen"]["indice"], "Escala 0 a 3"),
            ("Asignaturas actuales", len(data.get("asignaturas", [])), "Período vigente"),
        ]
    )
    with card("Calificaciones registradas", "Historial de evaluaciones"):
        table(
            ["Materia", "Evaluación", "Nota", "Ponderación", "Fecha"],
            [
                [
                    f"{c['codigo']} · {c['materia']}",
                    c["evaluacion"],
                    c["nota"],
                    f"{c['ponderacion']}%",
                    fmt_date(c["fecha"]),
                ]
                for c in calificaciones
            ],
            empty_text="Aún no tienes calificaciones registradas.",
        )
    with card("Carga actual", "Notas pendientes"):
        table(
            ["Código", "Materia", "Créditos", "Nota final", "Profesor"],
            [
                [
                    a["codigo_materia"],
                    a["materia"],
                    a["creditos"],
                    a.get("nota_final") if a.get("nota_final") is not None else "Pendiente",
                    a.get("profesor") or "—",
                ]
                for a in data.get("asignaturas", [])
            ],
        )
