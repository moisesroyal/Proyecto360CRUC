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
    if user.get("rol") == "profesor":
        await _render_professor_dashboard(user)
        return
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


async def _render_professor_dashboard(user: dict) -> None:
    detalles = await api().get("/grades/detalles")
    if user.get("id_profesor"):
        detalles = [
            detalle
            for detalle in detalles
            if detalle.get("grupo", {}).get("id_profesor") == user["id_profesor"]
        ]
    else:
        detalles = []

    grupos: dict[int, dict] = {}
    for detalle in detalles:
        grupo = detalle["grupo"]
        item = grupos.setdefault(
            grupo["id_grupo"],
            {
                "codigo": grupo["codigo"],
                "materia": grupo["materia"],
                "periodo": grupo.get("periodo") or "—",
                "sede": grupo.get("sede") or "—",
                "estudiantes": 0,
                "calificados": 0,
            },
        )
        item["estudiantes"] += 1
        if detalle.get("nota_final") is not None:
            item["calificados"] += 1

    con_nota = sum(1 for detalle in detalles if detalle.get("nota_final") is not None)
    page_intro(
        "Panel docente con la carga académica asignada, el avance de calificación "
        "y las asignaturas pendientes de nota final."
    )
    kpis(
        [
            ("Grupos asignados", len(grupos), "Oferta a su cargo"),
            ("Estudiantes", len(detalles), "Detalles de matrícula"),
            ("Calificados", con_nota, "Con nota final"),
            ("Pendientes", len(detalles) - con_nota, "Por calificar"),
        ]
    )

    with card("Mis grupos", "Carga académica asignada"):
        table(
            ["Grupo", "Materia", "Período", "Sede", "Estudiantes", "Calificados"],
            [
                [
                    item["codigo"],
                    item["materia"],
                    item["periodo"],
                    item["sede"],
                    item["estudiantes"],
                    f"{item['calificados']}/{item['estudiantes']}",
                ]
                for item in sorted(grupos.values(), key=lambda value: value["codigo"])
            ],
            empty_text="No tiene grupos asignados en el período.",
        )

    pendientes = [
        detalle for detalle in detalles if detalle.get("nota_final") is None
    ]
    with card(
        "Pendientes de calificar",
        f"{len(pendientes)} detalle(s) sin nota final",
    ):
        if pendientes:
            for detalle in pendientes[:12]:
                grupo = detalle["grupo"]
                entity_row(
                    f"{detalle['estudiante']} · {grupo['codigo_materia']}",
                    f"{grupo['codigo']} · {grupo['materia']} · "
                    f"{detalle['codigo_estudiante']} · {grupo.get('periodo') or '—'}",
                    [("Calificar", lambda d=detalle: ui.navigate.to("/app/grades"), "ok")],
                )
            if len(pendientes) > 12:
                ui.label(
                    f"Se muestran 12 de {len(pendientes)} pendientes. "
                    "Consulte Calificaciones para ver el listado completo."
                ).classes("text-caption text-grey")
        else:
            alert("Todos los estudiantes visibles tienen nota final registrada.", "success")
