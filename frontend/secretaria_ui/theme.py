"""Tema visual del frontend basado en los mockups originales."""
from __future__ import annotations

from pathlib import Path

from nicegui import ui

_ASSETS = Path(__file__).resolve().parent / "assets"

_OVERRIDES = """
.nicegui-content { padding: 0 !important; gap: 0 !important; }
.q-page { min-height: 100vh !important; }
.q-page-container { min-height: 100vh; }
.main { min-height: 100vh; }
.nav-title { display: block; }
.card h2, .card h3 { margin: 0; }
.card-header .q-btn { margin: 0; }
.q-btn.primary-btn .q-btn__content,
.q-btn.secondary-btn .q-btn__content { padding: 1px 2px; }
.auth-panel .q-tab { text-transform: none; }
.auth-panel .q-tab-panels { background: transparent; }
.auth-panel .q-tab-panel { padding: 0; }
"""


def apply_theme() -> None:
    css = (_ASSETS / "style.css").read_text(encoding="utf-8")
    ui.add_css(css + _OVERRIDES, shared=True)
    ui.colors(
        primary="#2c4a72",
        secondary="#0f172a",
        accent="#64748b",
        positive="#16a34a",
        warning="#d97706",
        negative="#dc2626",
    )
