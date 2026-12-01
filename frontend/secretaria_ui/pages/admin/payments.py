"""Sección administrativa: payments."""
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


async def render_payments(user: dict) -> None:
    client = api()
    pagos = await client.get("/payments")
    page_intro(
        "Control de pagos asociados a matrículas. Un pago marcado como pagado "
        "confirma automáticamente la matrícula correspondiente."
    )
    kpis(
        [
            ("Pagos", len(pagos), "Registrados"),
            ("Pagados", sum(1 for p in pagos if p["estado"] == "pagado"), "Confirmados"),
            ("Pendientes", sum(1 for p in pagos if p["estado"] == "pendiente"), "Por cobrar"),
            ("Monto total", fmt_money(sum(p["monto"] for p in pagos)), "Acumulado"),
        ]
    )

    async def change_state(id_pago: int, estado: str) -> None:
        try:
            await client.patch(f"/payments/{id_pago}/estado", {"estado": estado})
            ui.notify("Estado del pago actualizado.", type="positive")
            ui.navigate.to("/app/payments")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with card("Pagos registrados", "Historial"):
        for pago in pagos:
            actions = []
            if pago["estado"] != "pagado":
                actions.append(("Marcar pagado", partial(change_state, pago["id_pago"], "pagado"), "ok"))
            if pago["estado"] != "anulado":
                actions.append(("Anular", partial(change_state, pago["id_pago"], "anulado"), "danger"))
            entity_row(
                f"{pago['estudiante']} · {fmt_money(pago['monto'])} · {pago['estado']}",
                f"{pago['periodo']} · {pago.get('metodo') or '—'} · "
                f"referencia {pago.get('referencia') or '—'} · {fmt_date(pago['fecha'])}",
                actions,
            )
