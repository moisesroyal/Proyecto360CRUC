"""Sección administrativa: enrollments."""
from __future__ import annotations

from functools import partial
from typing import Any

from nicegui import ui

from ...api_client import ApiError
from ...components import (
    alert,
    badge,
    badge_html,
    card,
    empty,
    entity_row,
    esc,
    fmt_date,
    fmt_money,
    grid,
    kpis,
    options,
    page_intro,
    progress,
    raw,
    sim_badge,
    sim_notice,
    stat_line,
    table,
    timeline,
    tone_for,
)
from ...session import api
from .common import DIAS, _dialog_card, _field, _map, _select


async def render_enrollments(user: dict) -> None:
    client = api()
    matriculas = await client.get("/enrollments")
    page_intro(
        "Matrículas registradas en todos los períodos. Secretaría puede confirmar "
        "matrículas pendientes o anularlas según las políticas académicas."
    )
    kpis(
        [
            ("Matrículas", len(matriculas), "Todos los períodos"),
            ("Confirmadas", sum(1 for m in matriculas if m["estado"] == "confirmada"), "Validadas"),
            ("Pendientes", sum(1 for m in matriculas if m["estado"] == "pendiente"), "Por confirmar"),
            ("Créditos", sum(m["total_creditos"] for m in matriculas), "Carga acumulada"),
        ]
    )

    async def confirmar(id_matricula: int) -> None:
        try:
            await client.post(f"/enrollments/{id_matricula}/confirmar")
            ui.notify("Matrícula confirmada.", type="positive")
            ui.navigate.to("/app/enrollments")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    async def anular(id_matricula: int) -> None:
        try:
            await client.delete(f"/enrollments/{id_matricula}")
            ui.notify("Matrícula anulada.", type="positive")
            ui.navigate.to("/app/enrollments")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    for matricula in matriculas:
        with card(
            f"{matricula['estudiante']} · {matricula['periodo']['nombre']}",
            f"{matricula['codigo']} · {matricula['carrera']} · {matricula['total_creditos']} créditos · {fmt_date(matricula['fecha'])}",
            matricula["estado"],
            tone_for(matricula["estado"]),
        ):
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
                empty_text="La matrícula no tiene asignaturas.",
            )
            with ui.element("div").classes("mini-actions").style("margin-top:10px"):
                if matricula["estado"] != "confirmada":
                    ui.button(
                        "Confirmar matrícula",
                        on_click=partial(confirmar, matricula["id_matricula"]),
                    ).classes("mini-btn ok").props("flat no-caps dense")
                if matricula["estado"] != "anulada":
                    ui.button(
                        "Anular matrícula",
                        on_click=partial(anular, matricula["id_matricula"]),
                    ).classes("mini-btn danger").props("flat no-caps dense")
