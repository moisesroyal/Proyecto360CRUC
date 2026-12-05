"""Sección administrativa: matrículas."""
from __future__ import annotations

from functools import partial

from nicegui import ui

from ...api_client import ApiError
from ...components import (
    alert,
    badge_html,
    card,
    esc,
    fmt_date,
    fmt_money,
    kpis,
    page_intro,
    raw,
    table,
    tone_for,
)
from ...session import api, can


async def render_enrollments(user: dict) -> None:
    client = api()
    matriculas = await client.get("/enrollments")
    periodos = await client.get("/academic/periodos")
    can_confirm = can(user, "matricula", "A")
    can_cancel = can(user, "matricula", "B")

    page_intro(
        "Matrículas registradas en todos los períodos. Secretaría puede confirmar "
        "matrículas pendientes o anularlas según las políticas académicas."
    )
    kpis(
        [
            ("Matrículas", len(matriculas), "Todos los períodos"),
            (
                "Confirmadas",
                sum(1 for m in matriculas if m["estado"] == "confirmada"),
                "Validadas",
            ),
            (
                "Pendientes",
                sum(1 for m in matriculas if m["estado"] == "pendiente"),
                "Por confirmar",
            ),
            (
                "Créditos",
                sum(m["total_creditos"] for m in matriculas),
                "Carga acumulada",
            ),
        ]
    )
    if not can_confirm:
        alert(
            "Su rol puede consultar matrículas y descargar recibos, pero no confirmar "
            "ni anular registros.",
            "info",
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

    async def descargar_recibo(id_matricula: int) -> None:
        try:
            contenido, tipo = await client.request_bytes(
                f"/receipts/{id_matricula}/pdf"
            )
            ui.download(
                contenido,
                filename=f"recibo-matricula-{id_matricula}.pdf",
                media_type=tipo,
            )
            ui.notify("Recibo descargado.", type="positive")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    async def ver_recibo(id_matricula: int) -> None:
        try:
            recibo = await client.get(f"/receipts/{id_matricula}/data")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")
            return
        est = recibo["estudiante"]
        per = recibo["periodo"]
        with ui.dialog() as dialog, ui.card().classes("card").style(
            "min-width:min(720px, 94vw);max-width:920px;width:100%"
        ):
            ui.html(
                f'<div class="dialog-heading"><h2 class="dialog-title">'
                f'Recibo {esc(recibo["numero_recibo"])}</h2>'
                f'<p class="dialog-subtitle">Comprobante de matrícula del período '
                f'{esc(per["nombre"])}</p></div>'
            )
            ui.html(
                f"<p><strong>{esc(est['nombre'])}</strong> · {esc(est['cedula'])}<br>"
                f"{esc(est['codigo'])} · {esc(est['carrera'])} · {esc(est['plan'])}<br>"
                f"{esc(est['email'])} · {esc(est['telefono'])} · Sede {esc(est['sede'])}<br>"
                f"Período {esc(per['nombre'])} · {esc(per['inicio'])} al {esc(per['fin'])}</p>"
            )
            table(
                ["Código", "Materia", "Grupo", "Créditos", "Docente", "Estado"],
                [
                    [
                        d["codigo"],
                        d["materia"],
                        d["grupo"],
                        d["creditos"],
                        d["profesor"],
                        raw(badge_html(d["estado"])),
                    ]
                    for d in recibo["detalles"]
                ],
                empty_text="Sin asignaturas.",
            )
            ui.html(
                f"<p><strong>Total de créditos:</strong> {recibo['total_creditos']} · "
                f"<strong>Arancel:</strong> {fmt_money(recibo['arancel'])} · "
                f"<strong>Abonado:</strong> {fmt_money(recibo['total_abonado'])} · "
                f"<strong>Saldo:</strong> {fmt_money(recibo['saldo'])} · "
                f"<strong>Estado:</strong> {esc(recibo['estado'])}</p>"
            )
            ui.button("Cerrar", icon="close", on_click=dialog.close).classes(
                "secondary-btn"
            ).props("no-caps")
        dialog.open()

    def render_matricula(matricula: dict) -> None:
        with card(
            f"{matricula['estudiante']} · {matricula['periodo']['nombre']}",
            f"{matricula['codigo']} · {matricula['carrera']} · "
            f"{matricula['total_creditos']} créditos · {fmt_date(matricula['fecha'])}",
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
                        d.get("nota_final")
                        if d.get("nota_final") is not None
                        else "—",
                        raw(badge_html(d["estado"])),
                    ]
                    for d in matricula.get("detalles", [])
                ],
                empty_text="La matrícula no tiene asignaturas.",
            )
            with ui.element("div").classes("mini-actions").style("margin-top:10px"):
                ui.button(
                    "Ver recibo",
                    icon="visibility",
                    on_click=partial(ver_recibo, matricula["id_matricula"]),
                ).classes("mini-btn").props("flat no-caps dense")
                ui.button(
                    "Descargar PDF",
                    icon="download",
                    on_click=partial(descargar_recibo, matricula["id_matricula"]),
                ).classes("mini-btn ok").props("flat no-caps dense")
                if can_confirm and matricula["estado"] != "confirmada":
                    ui.button(
                        "Confirmar",
                        icon="check",
                        on_click=partial(confirmar, matricula["id_matricula"]),
                    ).classes("mini-btn ok").props("flat no-caps dense")
                if can_cancel and matricula["estado"] != "anulada":
                    ui.button(
                        "Anular",
                        icon="cancel",
                        on_click=partial(anular, matricula["id_matricula"]),
                    ).classes("mini-btn danger").props("flat no-caps dense")

    with card("Búsqueda de matrículas", "Filtre por estudiante, período o estado"):
        with ui.element("div").classes("filter-bar"):
            search = (
                ui.input(placeholder="Buscar por estudiante, código o carrera")
                .props("outlined dense clearable")
                .classes("filter-search")
            )
            period_filter = (
                ui.select(
                    {"": "Todos los períodos", **{p["nombre"]: p["nombre"] for p in periodos}},
                    value="",
                    label="Período",
                )
                .props("outlined dense")
                .classes("filter-select")
            )
            status_filter = (
                ui.select(
                    {
                        "": "Todos los estados",
                        "confirmada": "Confirmadas",
                        "pendiente": "Pendientes",
                        "anulada": "Anuladas",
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
        period = period_filter.value or ""
        estado = status_filter.value or ""
        filtered = []
        for matricula in matriculas:
            haystack = " ".join(
                str(value or "")
                for value in (
                    matricula["estudiante"],
                    matricula["codigo"],
                    matricula["carrera"],
                    matricula["periodo"]["nombre"],
                )
            ).lower()
            if term and term not in haystack:
                continue
            if period and matricula["periodo"]["nombre"] != period:
                continue
            if estado and matricula["estado"] != estado:
                continue
            filtered.append(matricula)

        if not filtered:
            ui.html(
                '<div class="empty">No hay matrículas que coincidan con el filtro.</div>'
            )
            return

        total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
        page_state["value"] = min(max(1, page_state["value"]), total_pages)
        start = (page_state["value"] - 1) * per_page
        for matricula in filtered[start : start + per_page]:
            render_matricula(matricula)

        if total_pages > 1:
            with ui.row().classes("w-full items-center justify-between q-mt-md"):
                ui.label(
                    f"Mostrando {start + 1}-{min(start + per_page, len(filtered))} "
                    f"de {len(filtered)} matrículas"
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

    for control in (search, period_filter, status_filter):
        control.on_value_change(lambda _: (page_state.update(value=1), listado.refresh()))
    listado()
