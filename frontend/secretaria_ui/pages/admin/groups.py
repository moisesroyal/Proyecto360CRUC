"""Sección administrativa: groups."""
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
from ...session import api, can
from .common import DIAS, _dialog_card, _field, _map, _select


async def render_groups(user: dict) -> None:
    client = api()
    grupos = await client.get("/academic/grupos")
    catalog = await client.get("/academic/catalog")
    try:
        profesores = await client.get("/users/professors")
    except ApiError:
        profesores = []
    aulas = await client.get("/academic/aulas")
    periodos = await client.get("/academic/periodos")

    materia_opts = {m["id_materia"]: f"{m['codigo']} · {m['nombre']}" for m in catalog["materias"]}
    periodo_opts = options(periodos, "nombre", "id_periodo")
    sede_opts = options(catalog["sedes"], "nombre", "id_sede")
    profesor_opts = {p["id_profesor"]: p["nombre"] for p in profesores}
    aula_opts = {a["id_aula"]: f"{a['nombre']} · {a['sede']}" for a in aulas}

    can_create = can(user, "carga", "C")
    page_intro(
        "Oferta académica por período: grupos, cupos, docentes, aulas y horarios. "
        "La creación de un grupo permite configurar su primer horario."
    )
    kpis(
        [
            ("Grupos", len(grupos), "Oferta total"),
            ("Abiertos", sum(1 for g in grupos if g["estado"] == "abierto"), "Disponibles para matrícula"),
            ("Cupos disponibles", sum(g["cupos_disponibles"] for g in grupos), "Suma de grupos"),
            ("Profesores", len(profesores), "Docentes asignables"),
        ]
    )

    def open_create() -> None:
        dialog, box = _dialog_card("Nuevo grupo", "Configure la materia, el período, el cupo y el primer horario.")
        with box:
            codigo = _field("Código del grupo", placeholder="IS-417-A")
            materia = _select("Materia", materia_opts)
            periodo = _select("Período", periodo_opts)
            sede = _select("Sede", sede_opts)
            profesor = _select("Profesor", profesor_opts)
            cupo = ui.number("Cupo", value=30, min=1).props("outlined dense").classes("w-full")
            aula = _select("Aula", aula_opts)
            dia = _select("Día", {d: d for d in DIAS}, "Lunes")
            inicio = _field("Hora inicio", value="16:00", placeholder="HH:MM")
            fin = _field("Hora fin", value="18:00", placeholder="HH:MM")

            async def save() -> None:
                if not (codigo.value or "").strip():
                    ui.notify("Ingrese el código del grupo.", type="warning")
                    return
                if not materia.value or not periodo.value or not sede.value:
                    ui.notify("Seleccione materia, período y sede.", type="warning")
                    return
                if not aula.value or not inicio.value or not fin.value:
                    ui.notify("Complete el aula y el horario del grupo.", type="warning")
                    return
                if str(inicio.value) >= str(fin.value):
                    ui.notify("La hora de inicio debe ser anterior a la hora de fin.", type="warning")
                    return
                try:
                    payload = {
                        "id_materia": int(materia.value),
                        "id_periodo": int(periodo.value),
                        "id_sede": int(sede.value),
                        "id_profesor": int(profesor.value) if profesor.value else None,
                        "codigo": codigo.value.strip(),
                        "cupo": int(cupo.value or 30),
                        "horarios": [],
                    }
                    if aula.value and inicio.value and fin.value:
                        payload["horarios"].append(
                            {
                                "id_aula": int(aula.value),
                                "dia_semana": dia.value,
                                "hora_inicio": inicio.value,
                                "hora_fin": fin.value,
                            }
                        )
                    await client.post("/academic/grupos", payload)
                    dialog.close()
                    ui.navigate.to("/app/groups")
                except (ApiError, ValueError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    if can_create:
        ui.button("Nuevo grupo", icon="add", on_click=open_create).classes(
            "primary-btn"
        ).props("no-caps unelevated")
    else:
        alert(
            "Su rol puede consultar la oferta académica, pero no crear grupos ni horarios.",
            "info",
        )
    with card("Grupos y horarios", "Oferta por período"):
        table(
            ["Código", "Materia", "Período", "Sede", "Profesor", "Cupos", "Horario", "Estado"],
            [
                [
                    g["codigo"],
                    f"{g['codigo_materia']} · {g['materia']}",
                    g["periodo"],
                    g["sede"],
                    g.get("profesor") or "—",
                    f"{g['cupos_disponibles']}/{g['cupo']}",
                    ", ".join(
                        f"{h['dia_semana']} {h['hora_inicio']}-{h['hora_fin']}"
                        for h in g.get("horarios", [])
                    )
                    or "—",
                    raw(badge_html(g["estado"])),
                ]
                for g in grupos
            ],
        )
