"""Utilidades compartidas del portal del estudiante."""
from __future__ import annotations


def _horario_text(item: dict) -> str:
    return (
        f"{item['dia']} {item['inicio']}-{item['fin']} · {item['aula']}"
    )


def esc_html(value: str) -> str:
    import html

    return html.escape(str(value))
