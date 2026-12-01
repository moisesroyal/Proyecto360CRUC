"""Sección del estudiante: payments."""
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


async def render_student_payments(user: dict) -> None:
    client = api()
    pagos = await client.get("/payments/me")
    page_intro(
        "Consulta y regulariza los pagos asociados a tus matrículas. Al pagar una "
        "matrícula pendiente, esta se confirma automáticamente."
    )
    pendientes = [p for p in pagos if p["estado"] == "pendiente"]
    kpis(
        [
            ("Pagos", len(pagos), "Registrados"),
            ("Pendientes", len(pendientes), "Por regularizar"),
            ("Monto pendiente", fmt_money(sum(p["monto"] for p in pendientes)), "Total a pagar"),
            ("Pagados", sum(1 for p in pagos if p["estado"] == "pagado"), "Confirmados"),
        ]
    )
    if pendientes:
        alert(
            "Tienes pagos pendientes. Puedes simular el pago desde esta pantalla para "
            "confirmar tu matrícula.",
            "warning",
        )

    async def pay(pago: dict) -> None:
        try:
            await client.post(
                "/payments",
                {
                    "id_matricula": pago["id_matricula"],
                    "monto": pago["monto"],
                    "metodo": "tarjeta",
                    "referencia": f"PORTAL-{pago['id_pago']}",
                    "estado": "pagado",
                },
            )
            ui.notify("Pago registrado y matrícula confirmada.", type="positive")
            ui.navigate.to("/app/payments")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with card("Pagos pendientes", "Regulariza tu matrícula"):
        if not pendientes:
            empty("No tienes pagos pendientes.")
        for pago in pendientes:
            entity_row(
                f"{fmt_money(pago['monto'])} · {pago['periodo']}",
                f"Referencia {pago.get('referencia') or '—'} · método {pago.get('metodo') or '—'}",
                [("Pagar ahora", partial(pay, pago), "ok")],
            )
    with card("Historial de pagos", "Todos los períodos"):
        table(
            ["Período", "Monto", "Estado", "Método", "Referencia", "Fecha"],
            [
                [
                    p["periodo"],
                    fmt_money(p["monto"]),
                    raw(badge_html(p["estado"])),
                    p.get("metodo") or "—",
                    p.get("referencia") or "—",
                    fmt_date(p["fecha"]),
                ]
                for p in pagos
            ],
        )
