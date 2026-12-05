"""Estructura visual compartida (sidebar, topbar y contenido)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from nicegui import ui

from .session import ADMIN_ROLES, clear_session

ROLE_LABELS = {
    "admin": "Administrador general",
    "admin_facultad": "Administrador de facultad",
    "coordinador": "Coordinador académico",
    "secretaria": "Secretaría académica",
    "profesor": "Profesor",
    "estudiante": "Estudiante",
}

SECTION_TITLES = {
    "dashboard": "Dashboard",
    "infrastructure": "Estado de nodos",
    "replication": "Red y replicación",
    "architecture": "Arquitectura y diccionario",
    "data": "Distribución de datos",
    "fragmentation": "Fragmentación",
    "transactions": "Monitor 2PC",
    "concurrency": "Concurrencia y bloqueos",
    "queries": "Consultas globales",
    "recovery": "Logs y fallos",
    "users": "Usuarios y permisos",
    "academic": "Estructura académica",
    "periods": "Períodos académicos",
    "groups": "Grupos y horarios",
    "enrollments": "Matrículas",
    "load_test": "Prueba de carga",
    "grades": "Calificaciones",
    "payments": "Pagos",
    "audit": "Auditoría",
    "enrollment": "Mi matrícula",
    "courses": "Mis asignaturas",
    "profile": "Mi perfil",
}

ADMIN_NAV = [
    {
        "title": None,
        "items": [("dashboard", "dashboard", "Dashboard")],
    },
    {
        "title": "Infraestructura",
        "items": [
            ("infrastructure", "dns", "Estado de nodos"),
            ("replication", "sync_alt", "Red y replicación"),
            ("architecture", "schema", "Arquitectura y diccionario"),
        ],
    },
    {
        "title": "Datos distribuidos",
        "items": [
            ("data", "storage", "Distribución de datos"),
            ("fragmentation", "view_column", "Fragmentación"),
        ],
    },
    {
        "title": "Transacciones",
        "items": [
            ("transactions", "swap_horiz", "Monitor 2PC"),
            ("concurrency", "lock_clock", "Concurrencia y bloqueos"),
        ],
    },
    {
        "title": "Consultas y recuperación",
        "items": [
            ("queries", "manage_search", "Consultas globales"),
            ("recovery", "warning", "Logs y fallos"),
        ],
    },
    {
        "title": "Gestión académica",
        "items": [
            ("academic", "account_tree", "Estructura académica"),
            ("periods", "calendar_month", "Períodos"),
            ("groups", "groups", "Grupos y horarios"),
            ("enrollments", "assignment", "Matrículas"),
            ("grades", "grading", "Calificaciones"),
        ],
    },
    {
        "title": "Finanzas",
        "items": [("payments", "payments", "Pagos")],
    },
    {
        "title": "Seguridad y control",
        "items": [
            ("users", "manage_accounts", "Usuarios y permisos"),
            ("audit", "history", "Auditoría"),
        ],
    },
    {
        "title": "Pruebas",
        "items": [("load_test", "bolt", "Prueba de carga")],
    },
]

STUDENT_NAV = [
    {
        "title": None,
        "items": [
            ("dashboard", "dashboard", "Dashboard"),
            ("enrollment", "edit_note", "Mi matrícula"),
            ("courses", "menu_book", "Mis asignaturas"),
            ("grades", "grading", "Calificaciones"),
            ("payments", "payments", "Pagos"),
            ("profile", "person", "Mi perfil"),
        ],
    }
]

PROFESSOR_NAV = [
    {
        "title": "Docencia",
        "items": [
            ("dashboard", "dashboard", "Dashboard"),
            ("grades", "grading", "Calificaciones"),
        ],
    }
]

INFRA_SECTIONS = {
    "infrastructure",
    "replication",
    "architecture",
    "data",
    "fragmentation",
    "transactions",
    "concurrency",
    "queries",
    "recovery",
}

ROLE_SECTIONS = {
    "admin": None,
    "admin_facultad": {
        "dashboard",
        *INFRA_SECTIONS,
        "academic",
        "periods",
        "groups",
        "enrollments",
        "grades",
        "payments",
        "audit",
    },
    "coordinador": {
        "dashboard",
        *INFRA_SECTIONS,
        "academic",
        "periods",
        "groups",
        "enrollments",
        "grades",
    },
    "secretaria": {
        "dashboard",
        *INFRA_SECTIONS,
        "academic",
        "periods",
        "groups",
        "enrollments",
        "grades",
        "payments",
        "users",
    },
}


def nav_for_role(role: str) -> list[dict]:
    """Devuelve sólo las secciones que tienen sentido para el rol."""
    if role == "estudiante":
        return STUDENT_NAV
    if role == "profesor":
        return PROFESSOR_NAV
    if role not in ADMIN_ROLES:
        return [
            {
                "title": None,
                "items": [("dashboard", "dashboard", "Dashboard")],
            }
        ]

    allowed = ROLE_SECTIONS.get(role)
    if allowed is None:
        return ADMIN_NAV

    result: list[dict] = []
    for group in ADMIN_NAV:
        items = [item for item in group["items"] if item[0] in allowed]
        if items:
            result.append({"title": group["title"], "items": items})
    return result


def sections_for_role(role: str) -> set[str]:
    return {section for group in nav_for_role(role) for section, _, _ in group["items"]}


async def _logout() -> None:
    clear_session()
    ui.navigate.to("/login")


def _nav_link(section: str, icon: str, label: str, active: str) -> None:
    classes = "nav-item" + (" active" if section == active else "")
    ui.button(
        label,
        icon=icon,
        on_click=lambda s=section: ui.navigate.to(f"/app/{s}"),
    ).classes(classes).props("flat no-caps align=left")


def build_shell(user: dict, section: str) -> Any:
    role = user.get("rol", "estudiante")
    nav = nav_for_role(role)
    title = SECTION_TITLES.get(section, "Portal")
    panel = (
        "Portal del estudiante"
        if role == "estudiante"
        else "Panel docente"
        if role == "profesor"
        else "Panel administrativo"
    )
    ui.page_title(f"{title} · Universidad Distribuida 360°")

    with ui.element("div").classes("app-shell") as shell:
        with ui.element("aside").classes("sidebar"):
            with ui.element("div").classes("brand"):
                with ui.element("div").classes("brand-icon"):
                    ui.icon("school")
                with ui.element("div").classes("brand-copy"):
                    ui.html("<strong>Universidad<br>Distribuida 360°</strong>")
                    ui.html("<small>Secretaría Virtual · CRUC Coclé</small>")

            with ui.element("nav"):
                for group in nav:
                    with ui.element("div").classes("nav-group"):
                        if group["title"]:
                            ui.html(f'<div class="nav-title">{group["title"]}</div>')
                        for item_section, icon, label in group["items"]:
                            _nav_link(item_section, icon, label, section)

            with ui.element("div").classes("sidebar-footer"):
                ui.html('<span class="online-dot"></span> Sistema en línea')
                ui.html('<small class="sidebar-footer-meta">Entorno local · Demo académica</small>')

        ui.element("div").classes("sidebar-backdrop").on(
            "click", lambda: shell.classes(remove="sidebar-open")
        )

        with ui.element("main").classes("main"):
            with ui.element("header").classes("topbar"):
                with ui.element("div").classes("topbar-heading"):
                    ui.button(
                        icon="menu",
                        on_click=lambda: shell.classes(toggle="sidebar-open"),
                    ).classes("menu-toggle").props("flat round dense color=white")
                    with ui.element("div").classes("topbar-copy"):
                        ui.html(f'<span class="breadcrumb">{panel}</span>')
                        ui.html(f"<h1>{title}</h1>")
                with ui.element("div").classes("user-area"):
                    clock = ui.label("").classes("clock")
                    ui.timer(
                        1.0,
                        lambda: clock.set_text(datetime.now().strftime("%d/%m/%Y · %H:%M")),
                    )
                    ui.html(
                        f'<div class="avatar">{user.get("nombre", "?")[:1].upper()}</div>'
                    )
                    with ui.element("div").classes("user-copy"):
                        ui.html(f'<strong>{user.get("nombre", "")}</strong>')
                        ui.html(f'<small>{ROLE_LABELS.get(role, role)}</small>')
                    ui.button(
                        "Salir", icon="logout", on_click=_logout, color="white"
                    ).classes("logout-btn").props("flat no-caps dense")
            content = ui.element("div").classes("content")
    return content
