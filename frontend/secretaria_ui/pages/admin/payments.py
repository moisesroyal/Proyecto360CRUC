"""Sección administrativa: pagos."""
from __future__ import annotations

from functools import partial

from nicegui import ui

from ...api_client import ApiError
from ...components import (
    alert,
    card,
    entity_row,
    fmt_date,
    fmt_money,
    kpis,
    page_intro,
)
from ...session import api, can


async def render_payments(user: dict) -> None:
    client = api()
    pagos = await client.get("/payments")
    can_manage = can(user, "pagos", "A")

    page_intro(
        "Control de pagos asociados a matrículas. Un pago marcado como pagado "
        "confirma automáticamente la matrícula correspondiente."
    )
    pagados = [p for p in pagos if p["estado"] == "pagado"]
    pendientes = [p for p in pagos if p["estado"] == "pendiente"]
    kpis(
        [
            ("Pagos", len(pagos), "Registrados"),
            ("Pagados", len(pagados), "Confirmados"),
            ("Pendientes", len(pendientes), "Por cobrar"),
            ("Monto total", fmt_money(sum(p["monto"] for p in pagos)), "Acumulado"),
        ]
    )
    if not can_manage:
        alert(
            "Su rol puede consultar los pagos registrados, pero no modificar su estado.",
            "info",
        )

    async def change_state(id_pago: int, estado: str) -> None:
        try:
            await client.patch(f"/payments/{id_pago}/estado", {"estado": estado})
            ui.notify("Estado del pago actualizado.", type="positive")
            ui.navigate.to("/app/payments")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with card("Búsqueda de pagos", "Filtre por estudiante, período o estado"):
        with ui.element("div").classes("filter-bar"):
            search = (
                ui.input(placeholder="Buscar por estudiante, referencia o período")
                .props("outlined dense clearable")
                .classes("filter-search")
            )
            status_filter = (
                ui.select(
                    {
                        "": "Todos los estados",
                        "pagado": "Pagados",
                        "pendiente": "Pendientes",
                        "anulado": "Anulados",
                    },
                    value="",
                    label="Estado",
                )
                .props("outlined dense")
                .classes("filter-select")
            )

    page_state = {"value": 1}
    per_page = 14

    @ui.refreshable
    def listado() -> None:
        term = (search.value or "").strip().lower()
        estado = status_filter.value or ""
        filtered = []
        for pago in pagos:
            haystack = " ".join(
                str(value or "")
                for value in (
                    pago["estudiante"],
                    pago.get("periodo"),
                    pago.get("referencia"),
                    pago.get("metodo"),
                )
            ).lower()
            if term and term not in haystack:
                continue
            if estado and pago["estado"] != estado:
                continue
            filtered.append(pago)

        if not filtered:
            ui.html(
                '<div class="empty">No hay pagos que coincidan con el filtro.</div>'
            )
            return

        total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
        page_state["value"] = min(max(1, page_state["value"]), total_pages)
        start = (page_state["value"] - 1) * per_page
        with card("Pagos registrados", "Historial de transacciones"):
            for pago in filtered[start : start + per_page]:
                actions = []
                if can_manage and pago["estado"] != "pagado":
                    actions.append(
                        (
                            "Marcar pagado",
                            partial(change_state, pago["id_pago"], "pagado"),
                            "ok",
                        )
                    )
                if can_manage and pago["estado"] != "anulado":
                    actions.append(
                        (
                            "Anular",
                            partial(change_state, pago["id_pago"], "anulado"),
                            "danger",
                        )
                    )
                entity_row(
                    f"{pago['estudiante']} · {fmt_money(pago['monto'])} · {pago['estado']}",
                    f"{pago['periodo']} · {pago.get('metodo') or '—'} · "
                    f"referencia {pago.get('referencia') or '—'} · {fmt_date(pago['fecha'])}",
                    actions or None,
                )

        if total_pages > 1:
            with ui.row().classes("w-full items-center justify-between q-mt-md"):
                ui.label(
                    f"Mostrando {start + 1}-{min(start + per_page, len(filtered))} "
                    f"de {len(filtered)} pagos"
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
