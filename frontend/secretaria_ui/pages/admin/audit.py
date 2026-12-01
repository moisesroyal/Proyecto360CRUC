"""Sección administrativa: audit."""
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


async def render_audit(user: dict) -> None:
    registros = await api().get("/infrastructure/audit")
    page_intro(
        "Auditoría de las operaciones realizadas en el sistema. Cada acción registra "
        "usuario, entidad, detalle, dirección IP y fecha."
    )
    kpis(
        [
            ("Registros", len(registros), "Últimas operaciones"),
            ("Inicios de sesión", sum(1 for r in registros if r["accion"] == "LOGIN"), "LOGIN"),
            ("Creaciones", sum(1 for r in registros if r["accion"] == "CREAR"), "CREAR"),
            ("Actualizaciones", sum(1 for r in registros if r["accion"] == "ACTUALIZAR"), "ACTUALIZAR"),
        ]
    )
    with card("Registro de auditoría", "Trazabilidad"):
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
                for r in registros
            ],
        )
