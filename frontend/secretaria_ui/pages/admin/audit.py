"""Sección administrativa: auditoría."""
from __future__ import annotations

from nicegui import ui

from ...components import badge_html, card, fmt_date, kpis, page_intro, raw, table
from ...session import api


async def render_audit(user: dict) -> None:
    registros = await api().get("/infrastructure/audit")
    page_intro(
        "Auditoría de las operaciones realizadas en el sistema. Cada acción registra "
        "usuario, entidad, detalle, dirección IP y fecha."
    )
    kpis(
        [
            ("Registros", len(registros), "Últimas operaciones"),
            (
                "Inicios de sesión",
                sum(1 for r in registros if r["accion"] == "LOGIN"),
                "LOGIN",
            ),
            (
                "Creaciones",
                sum(1 for r in registros if r["accion"] == "CREAR"),
                "CREAR",
            ),
            (
                "Actualizaciones",
                sum(1 for r in registros if r["accion"] == "ACTUALIZAR"),
                "ACTUALIZAR",
            ),
        ]
    )

    acciones = sorted({r["accion"] for r in registros})
    with card("Filtros de auditoría", "Busque por usuario, entidad o acción"):
        with ui.element("div").classes("filter-bar"):
            search = (
                ui.input(placeholder="Buscar por usuario, entidad, detalle o IP")
                .props("outlined dense clearable")
                .classes("filter-search")
            )
            action_filter = (
                ui.select(
                    {"": "Todas las acciones", **{a: a for a in acciones}},
                    value="",
                    label="Acción",
                )
                .props("outlined dense")
                .classes("filter-select")
            )

    page_state = {"value": 1}
    per_page = 25

    @ui.refreshable
    def listado() -> None:
        term = (search.value or "").strip().lower()
        accion = action_filter.value or ""
        filtered = []
        for registro in registros:
            haystack = " ".join(
                str(value or "")
                for value in (
                    registro.get("usuario"),
                    registro.get("entidad"),
                    registro.get("detalle"),
                    registro.get("ip"),
                    registro.get("accion"),
                )
            ).lower()
            if term and term not in haystack:
                continue
            if accion and registro["accion"] != accion:
                continue
            filtered.append(registro)

        total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
        page_state["value"] = min(max(1, page_state["value"]), total_pages)
        start = (page_state["value"] - 1) * per_page
        with card(
            "Registro de auditoría",
            f"{len(filtered)} registro(s) · página {page_state['value']} de {total_pages}",
        ):
            table(
                ["Fecha", "Usuario", "Acción", "Entidad", "ID", "Detalle", "IP"],
                [
                    [
                        fmt_date(r["fecha"], with_time=True),
                        r["usuario"],
                        raw(badge_html(r["accion"])),
                        r["entidad"],
                        r.get("entidad_id") or "—",
                        r.get("detalle") or "—",
                        r.get("ip") or "—",
                    ]
                    for r in filtered[start : start + per_page]
                ],
                empty_text="No hay registros que coincidan con el filtro.",
            )
        if total_pages > 1:
            with ui.row().classes("w-full items-center justify-between q-mt-md"):
                ui.label(
                    f"Mostrando {start + 1}-{min(start + per_page, len(filtered))} "
                    f"de {len(filtered)} registros"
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

    for control in (search, action_filter):
        control.on_value_change(lambda _: (page_state.update(value=1), listado.refresh()))
    listado()
