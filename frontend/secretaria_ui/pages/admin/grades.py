"""Sección administrativa: calificaciones."""
from __future__ import annotations

from functools import partial

from nicegui import ui

from ...api_client import ApiError
from ...components import (
    alert,
    card,
    entity_row,
    esc,
    kpis,
    page_intro,
)
from ...session import api, can
from .common import _dialog_card, _field


async def render_grades(user: dict) -> None:
    client = api()
    detalles = await client.get("/grades/detalles")
    if user.get("rol") == "profesor" and user.get("id_profesor"):
        detalles = [
            detalle
            for detalle in detalles
            if detalle.get("grupo", {}).get("id_profesor") == user["id_profesor"]
        ]
    can_edit = can(user, "calificaciones", "C") or can(user, "calificaciones", "A")

    page_intro(
        "Registro y consulta de calificaciones por asignatura. Al registrar una nota "
        "se recalcula la nota final del detalle y el índice académico del estudiante."
    )
    con_nota = sum(1 for d in detalles if d.get("nota_final") is not None)
    promedio = (
        round(
            sum(d["nota_final"] for d in detalles if d.get("nota_final") is not None)
            / con_nota,
            1,
        )
        if con_nota
        else 0
    )
    kpis(
        [
            ("Detalles", len(detalles), "Asignaturas visibles"),
            ("Calificados", con_nota, "Con nota final"),
            ("Promedio general", promedio, "Sobre 100 puntos"),
            ("Sin calificar", len(detalles) - con_nota, "Pendientes"),
        ]
    )
    if not can_edit:
        alert(
            "Su rol tiene acceso de consulta a las calificaciones. El registro de "
            "notas está reservado para docentes y secretaría.",
            "info",
        )

    def open_grade(detalle: dict) -> None:
        grupo = detalle["grupo"]
        dialog, box = _dialog_card(
            f"Calificar · {grupo['codigo_materia']}",
            f"{grupo['materia']} · {detalle['estudiante']} "
            f"({detalle['codigo_estudiante']})",
        )
        with box:
            evaluacion = _field("Evaluación *", value="Nota final")
            nota = (
                ui.number("Nota (0-100) *", value=80, min=0, max=100)
                .props("outlined dense")
                .classes("w-full")
            )
            ponderacion = (
                ui.number("Ponderación (%) *", value=100, min=1, max=100)
                .props("outlined dense")
                .classes("w-full")
            )
            observacion = (
                ui.textarea("Observación (opcional)")
                .props("outlined dense autogrow")
                .classes("w-full")
            )

            async def save() -> None:
                if not (evaluacion.value or "").strip():
                    ui.notify("Ingrese el nombre de la evaluación.", type="warning")
                    return
                if nota.value is None or not 0 <= float(nota.value) <= 100:
                    ui.notify("La nota debe estar entre 0 y 100.", type="warning")
                    return
                if ponderacion.value is None or not 1 <= float(ponderacion.value) <= 100:
                    ui.notify(
                        "La ponderación debe estar entre 1% y 100%.", type="warning"
                    )
                    return
                try:
                    await client.post(
                        "/grades",
                        {
                            "id_detalle": detalle["id_detalle"],
                            "evaluacion": evaluacion.value.strip(),
                            "nota": float(nota.value),
                            "ponderacion": float(ponderacion.value),
                            "observacion": (observacion.value or "").strip() or None,
                        },
                    )
                    dialog.close()
                    ui.notify("Calificación registrada.", type="positive")
                    ui.navigate.to("/app/grades")
                except (ApiError, ValueError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes(
                    "secondary-btn"
                ).props("no-caps")
                ui.button("Guardar nota", icon="save", on_click=save).classes(
                    "primary-btn"
                ).props("no-caps unelevated")
        dialog.open()

    with card("Búsqueda de calificaciones", "Filtre por estudiante, materia o período"):
        with ui.element("div").classes("filter-bar"):
            search = (
                ui.input(placeholder="Buscar por estudiante, código o materia")
                .props("outlined dense clearable")
                .classes("filter-search")
            )
            status_filter = (
                ui.select(
                    {
                        "": "Todos",
                        "calificado": "Con nota final",
                        "pendiente": "Sin calificar",
                    },
                    value="",
                    label="Estado",
                )
                .props("outlined dense")
                .classes("filter-select")
            )

    page_state = {"value": 1}
    per_page = 12

    @ui.refreshable
    def listado() -> None:
        term = (search.value or "").strip().lower()
        estado = status_filter.value or ""
        filtered = []
        for detalle in detalles:
            grupo = detalle["grupo"]
            haystack = " ".join(
                str(value or "")
                for value in (
                    detalle["estudiante"],
                    detalle["codigo_estudiante"],
                    grupo["codigo_materia"],
                    grupo["materia"],
                    grupo.get("periodo"),
                )
            ).lower()
            if term and term not in haystack:
                continue
            if estado == "calificado" and detalle.get("nota_final") is None:
                continue
            if estado == "pendiente" and detalle.get("nota_final") is not None:
                continue
            filtered.append(detalle)

        if not filtered:
            ui.html(
                '<div class="empty">No hay calificaciones que coincidan con el filtro.</div>'
            )
            return

        total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
        page_state["value"] = min(max(1, page_state["value"]), total_pages)
        start = (page_state["value"] - 1) * per_page
        with card("Detalles de matrícula", "Calificaciones por asignatura"):
            for detalle in filtered[start : start + per_page]:
                grupo = detalle["grupo"]
                evaluaciones = ", ".join(
                    f"{c['evaluacion']}: {c['nota']}"
                    for c in detalle.get("calificaciones", [])
                )
                acciones = (
                    [("Registrar nota", partial(open_grade, detalle), "ok")]
                    if can_edit
                    else None
                )
                entity_row(
                    f"{detalle['estudiante']} · {grupo['codigo_materia']} {grupo['materia']}",
                    f"{detalle['codigo_estudiante']} · {grupo['codigo']} · "
                    f"{grupo['periodo']} · nota final "
                    f"{detalle.get('nota_final') if detalle.get('nota_final') is not None else 'sin registrar'}"
                    + (f" · {evaluaciones}" if evaluaciones else ""),
                    acciones,
                )

        if total_pages > 1:
            with ui.row().classes("w-full items-center justify-between q-mt-md"):
                ui.label(
                    f"Mostrando {start + 1}-{min(start + per_page, len(filtered))} "
                    f"de {len(filtered)} detalles"
                ).classes("text-caption text-grey")
                with ui.row().classes("items-center gap-2"):
                    ui.button(
                        icon="chevron_left",
                        on_click=lambda: cambiar_pagina(-1),
                    ).props("flat round dense").set_enabled(page_state["value"] > 1)
                    ui.label(
                        f"Página {page_state['value']} de {total_pages}"
                    ).classes("text-caption")
                    ui.button(
                        icon="chevron_right",
                        on_click=lambda: cambiar_pagina(1),
                    ).props("flat round dense").set_enabled(
                        page_state["value"] < total_pages
                    )

    def cambiar_pagina(delta: int) -> None:
        page_state["value"] += delta
        listado.refresh()

    for control in (search, status_filter):
        control.on_value_change(lambda _: (page_state.update(value=1), listado.refresh()))
    listado()
