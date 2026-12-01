"""Sección administrativa: dashboard."""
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


async def render_admin_dashboard(user: dict) -> None:
    data = await api().get("/dashboard/summary")
    k = data["kpis"]
    period = data.get("periodo") or {}
    page_intro(
        "Panorama general de la universidad distribuida: matrícula, nodos, "
        "replicación y actividad reciente. La infraestructura distribuida es una "
        "simulación académica sobre una única base de datos."
    )
    kpis(
        [
            ("Estudiantes", k["estudiantes"], "Activos en el sistema"),
            ("Matrículas", k["matriculas"], f"{k['pagos_pendientes']} pago(s) pendiente(s)"),
            ("Nodos en línea", f"{k['nodos_online']}/{k['nodos_total']}", f"Latencia {k['latencia_promedio']} ms"),
            ("Oferta académica", k["grupos"], f"{k['materias']} materias · {k['carreras']} carreras"),
        ]
    )

    with grid("grid-2"):
        with card("Mapa de la red", "Nodos regionales y latencia", f"{k['nodos_online']}/{k['nodos_total']} en línea"):
            _map(data["nodos"])
        with card("Período académico", "Ventana de matrícula vigente"):
            if period:
                stat_line("Período", period["nombre"])
                stat_line("Estado", period["estado"], tone_for(period["estado"]))
                stat_line("Matrícula abierta", bool(period["matricula_abierta"]), "green" if period["matricula_abierta"] else "red")
                stat_line("Inicio", fmt_date(period["fecha_inicio"]))
                stat_line("Fin", fmt_date(period["fecha_fin"]))
            else:
                empty("No hay períodos registrados.")
            ui.html("<div style='height:14px'></div>")
            ui.html("<h3 style='font-size:13px;margin-bottom:8px'>Estudiantes por carrera</h3>")
            for item in data.get("carreras", []):
                with ui.element("div").classes("entity-row"):
                    ui.label(item["carrera"]).style("font-size:12px")
                    badge(item["estudiantes"], "blue")
            with ui.element("div").classes("entity-row"):
                ui.label("Profesores registrados").style("font-size:12px")
                badge(k["profesores"], "blue")

    with grid("grid-2"):
        with card("Matrículas recientes", "Últimos movimientos"):
            table(
                ["Estudiante", "Período", "Créditos", "Estado", "Fecha"],
                [
                    [
                        f"{m['estudiante']} ({m['codigo']})",
                        m["periodo"],
                        m["creditos"],
                        raw(badge_html(m["estado"])),
                        fmt_date(m["fecha"]),
                    ]
                    for m in data.get("matriculas_recientes", [])
                ],
                empty_text="Sin matrículas recientes.",
            )
        with card("Estado de nodos", "Disponibilidad y replicación"):
            for node in data["nodos"]:
                with ui.element("div").classes("entity-row"):
                    with ui.element("div").classes("entity-main"):
                        ui.html(f"<strong>{esc(node['nombre'])}</strong>")
                        ui.html(
                            f"<small>{esc(node['rol'])} · {esc(node['host'])}</small>"
                        )
                    with ui.element("div").style("min-width:120px;text-align:right"):
                        badge(node["estado"])
                        ui.label(f"{node['replicacion_pct']}%").style(
                            "font-size:11px;color:var(--muted)"
                        )
                        progress(node["replicacion_pct"])
