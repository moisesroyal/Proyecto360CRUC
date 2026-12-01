"""Sección administrativa: grades."""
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


async def render_grades(user: dict) -> None:
    client = api()
    detalles = await client.get("/grades/detalles")
    page_intro(
        "Registro y consulta de calificaciones por asignatura. Al registrar una nota "
        "se recalcula la nota final del detalle y el índice académico del estudiante."
    )
    con_nota = sum(1 for d in detalles if d.get("nota_final") is not None)
    promedio = (
        round(sum(d["nota_final"] for d in detalles if d.get("nota_final") is not None) / con_nota, 1)
        if con_nota
        else 0
    )
    kpis(
        [
            ("Detalles", len(detalles), "Asignaturas matriculadas"),
            ("Calificados", con_nota, "Con nota final"),
            ("Promedio general", promedio, "Sobre 100 puntos"),
            ("Sin calificar", len(detalles) - con_nota, "Pendientes"),
        ]
    )

    def open_grade(detalle: dict) -> None:
        dialog, box = _dialog_card(
            f"Calificar · {detalle['grupo']['codigo_materia']} {detalle['grupo']['materia']}"
        )
        with box:
            ui.html(
                f"<p style='color:var(--muted);font-size:12px'>Estudiante: "
                f"<strong>{esc(detalle['estudiante'])}</strong> · "
                f"{esc(detalle['codigo_estudiante'])}</p>"
            )
            evaluacion = _field("Evaluación", value="Nota final")
            nota = ui.number("Nota (0-100)", value=80, min=0, max=100).props("outlined dense").classes("w-full")
            ponderacion = ui.number("Ponderación (%)", value=100, min=1, max=100).props("outlined dense").classes("w-full")
            observacion = ui.textarea("Observación").props("outlined dense").classes("w-full")

            async def save() -> None:
                try:
                    await client.post(
                        "/grades",
                        {
                            "id_detalle": detalle["id_detalle"],
                            "evaluacion": evaluacion.value,
                            "nota": float(nota.value),
                            "ponderacion": float(ponderacion.value),
                            "observacion": observacion.value or None,
                        },
                    )
                    dialog.close()
                    ui.notify("Calificación registrada.", type="positive")
                    ui.navigate.to("/app/grades")
                except (ApiError, ValueError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar nota", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    with card("Detalles de matrícula", "Calificaciones por asignatura"):
        for detalle in detalles:
            grupo = detalle["grupo"]
            evaluaciones = ", ".join(
                f"{c['evaluacion']}: {c['nota']}" for c in detalle.get("calificaciones", [])
            )
            entity_row(
                f"{detalle['estudiante']} · {grupo['codigo_materia']} {grupo['materia']}",
                f"{grupo['codigo']} · {grupo['periodo']} · nota final "
                f"{detalle.get('nota_final') if detalle.get('nota_final') is not None else 'sin registrar'}"
                + (f" · {evaluaciones}" if evaluaciones else ""),
                [("Registrar nota", partial(open_grade, detalle), "ok")],
            )
