"""Sección del estudiante: courses."""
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


async def render_student_courses(user: dict) -> None:
    client = api()
    data = await client.get("/dashboard/student")
    matriculas = await client.get("/enrollments/me")
    page_intro(
        "Consulta las asignaturas de tu matrícula actual y el historial de matrículas "
        "de períodos anteriores."
    )
    kpis(
        [
            ("Asignaturas actuales", len(data.get("asignaturas", [])), "Período vigente"),
            ("Créditos", data["resumen"]["creditos"], "Carga actual"),
            ("Períodos cursados", len(matriculas), "Historial"),
            ("Índice académico", data["resumen"]["indice"], "Acumulado"),
        ]
    )
    with card("Asignaturas actuales", "Detalle de la matrícula vigente"):
        table(
            ["Código", "Materia", "Grupo", "Créditos", "Profesor", "Sede", "Horarios"],
            [
                [
                    a["codigo_materia"],
                    a["materia"],
                    a["codigo"],
                    a["creditos"],
                    a.get("profesor") or "—",
                    a.get("sede") or "—",
                    ", ".join(
                        f"{h['dia_semana']} {h['hora_inicio']}-{h['hora_fin']} · {h['aula']}"
                        for h in a.get("horarios", [])
                    )
                    or "—",
                ]
                for a in data.get("asignaturas", [])
            ],
        )
    with card("Historial de matrículas", "Períodos anteriores y actuales"):
        for matricula in matriculas:
            with ui.element("div").style("margin-bottom:18px"):
                with ui.element("div").classes("card-header"):
                    ui.html(
                        f"<h3>{esc_html(matricula['periodo']['nombre'])} · "
                        f"{matricula['total_creditos']} créditos</h3>"
                    )
                    badge(matricula["estado"])
                table(
                    ["Grupo", "Materia", "Créditos", "Nota final", "Estado"],
                    [
                        [
                            d["grupo"]["codigo"],
                            f"{d['grupo']['codigo_materia']} · {d['grupo']['materia']}",
                            d["grupo"]["creditos"],
                            d.get("nota_final") if d.get("nota_final") is not None else "—",
                            raw(badge_html(d["estado"])),
                        ]
                        for d in matricula.get("detalles", [])
                    ],
                    empty_text="Sin asignaturas.",
                )
