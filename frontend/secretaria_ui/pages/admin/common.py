"""Utilidades compartidas del portal administrativo."""
from __future__ import annotations

import unicodedata
from typing import Any

from nicegui import ui

from ...components import esc

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"]


def _slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    return value.lower()


def _dialog_card(title: str, subtitle: str | None = None):
    dialog = ui.dialog()
    with dialog, ui.card().classes("card").style(
        "min-width:min(560px, 92vw);max-width:640px;width:100%"
    ):
        with ui.element("div").classes("dialog-heading"):
            ui.html(f'<h2 class="dialog-title">{esc(title)}</h2>')
            if subtitle:
                ui.html(f'<p class="dialog-subtitle">{esc(subtitle)}</p>')
        ui.separator().classes("q-my-sm")
        box = ui.column().classes("w-full gap-3")
    return dialog, box


def _field(label: str, **kwargs) -> ui.input:
    return ui.input(label, **kwargs).props("outlined dense").classes("w-full")


def _select(label: str, opts: dict, value: Any = None) -> ui.select:
    return (
        ui.select(opts, label=label, value=value)
        .props("outlined dense")
        .classes("w-full")
    )


def _map(nodes: list[dict]) -> None:
    positions = {"panama": "panama", "cocle": "cocle", "veraguas": "veraguas"}
    cards = []
    for node in nodes:
        slug = _slug(node["nombre"]).replace("á", "a").replace("é", "e")
        css = next(
            (value for key, value in positions.items() if key in slug),
            "cocle",
        )
        tone = "green" if node["estado"] == "online" else "red"
        cards.append(
            f'<div class="node {css}"><div class="node-icon" style="color:var(--{tone})">◉</div>'
            f'<strong>{esc(node["nombre"])}</strong>'
            f'<small style="color:var(--{tone})">{esc(node["estado"])} · '
            f'{esc(node["latencia_ms"])} ms</small></div>'
        )
    links = '<div class="link l1"></div><div class="link l2"></div><div class="link l3"></div>'
    ui.html(f'<div class="map">{links}{"".join(cards)}</div>')
