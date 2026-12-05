"""Sección administrativa: academic."""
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


async def render_academic(user: dict) -> None:
    client = api()
    catalog = await client.get("/academic/catalog")
    sedes = await client.get("/academic/sedes")
    facultades = await client.get("/academic/facultades")
    escuelas = await client.get("/academic/escuelas")
    carreras = await client.get("/academic/carreras")
    planes = await client.get("/academic/planes")
    materias = await client.get("/academic/materias")
    periodos = await client.get("/academic/periodos")

    sede_opts = options(sedes, "nombre", "id_sede")
    facultad_opts = options(facultades, "nombre", "id_facultad")
    escuela_opts = options(escuelas, "nombre", "id_escuela")
    carrera_opts = options(carreras, "nombre", "id_carrera")
    plan_opts = options(planes, "nombre", "id_plan")
    materia_opts = {m["id_materia"]: f"{m['codigo']} · {m['nombre']}" for m in materias}

    can_create_structure = can(user, "estructura", "C")
    can_edit_plans = can(user, "planes", "A") or can(user, "planes", "C")
    page_intro(
        "Estructura académica de la universidad: sedes, facultades, escuelas, carreras, "
        "planes de estudio, materias y períodos. Las acciones disponibles dependen de "
        "los permisos del rol."
    )
    kpis(
        [
            ("Sedes", len(sedes), "Presencia regional"),
            ("Carreras", len(carreras), "Oferta académica"),
            ("Materias", len(materias), "Catálogo de asignaturas"),
            ("Períodos", len(periodos), "Calendario académico"),
        ]
    )

    def open_facultad() -> None:
        dialog, box = _dialog_card("Nueva facultad", "Registre la unidad académica y su sede.")
        with box:
            nombre = _field("Nombre")
            codigo = _field("Código")
            sede = _select("Sede", sede_opts)

            async def save() -> None:
                if not (nombre.value or "").strip() or not (codigo.value or "").strip():
                    ui.notify("Complete el nombre y el código de la facultad.", type="warning")
                    return
                if not sede.value:
                    ui.notify("Seleccione la sede de la facultad.", type="warning")
                    return
                try:
                    await client.post(
                        "/academic/facultades",
                        {"nombre": nombre.value.strip(), "codigo": codigo.value.strip(), "id_sede": int(sede.value)},
                    )
                    dialog.close()
                    ui.navigate.to("/app/academic")
                except ApiError as exc:
                    ui.notify(exc.detail, type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    def open_carrera() -> None:
        dialog, box = _dialog_card("Nueva carrera", "La carrera debe pertenecer a una escuela existente.")
        with box:
            nombre = _field("Nombre")
            codigo = _field("Código")
            titulo = _field("Título otorgado")
            escuela = _select("Escuela", escuela_opts)

            async def save() -> None:
                if not (nombre.value or "").strip() or not (codigo.value or "").strip():
                    ui.notify("Complete el nombre y el código de la carrera.", type="warning")
                    return
                if not escuela.value:
                    ui.notify("Seleccione la escuela de la carrera.", type="warning")
                    return
                try:
                    await client.post(
                        "/academic/carreras",
                        {
                            "nombre": nombre.value.strip(),
                            "codigo": codigo.value.strip(),
                            "titulo": (titulo.value or "").strip() or None,
                            "id_escuela": int(escuela.value),
                        },
                    )
                    dialog.close()
                    ui.navigate.to("/app/academic")
                except (ApiError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    def open_materia() -> None:
        dialog, box = _dialog_card("Nueva materia", "Defina el código, la carga horaria y los créditos.")
        with box:
            codigo = _field("Código", placeholder="IS-417")
            nombre = _field("Nombre")
            creditos = ui.number("Créditos", value=3, min=1, max=12).props("outlined dense").classes("w-full")
            teoricas = ui.number("Horas teóricas", value=2, min=0).props("outlined dense").classes("w-full")
            practicas = ui.number("Horas prácticas", value=2, min=0).props("outlined dense").classes("w-full")

            async def save() -> None:
                if not (codigo.value or "").strip() or not (nombre.value or "").strip():
                    ui.notify("Complete el código y el nombre de la materia.", type="warning")
                    return
                try:
                    await client.post(
                        "/academic/materias",
                        {
                            "codigo": codigo.value.strip(),
                            "nombre": nombre.value.strip(),
                            "creditos": int(creditos.value or 3),
                            "horas_teoricas": int(teoricas.value or 0),
                            "horas_practicas": int(practicas.value or 0),
                        },
                    )
                    dialog.close()
                    ui.navigate.to("/app/academic")
                except ApiError as exc:
                    ui.notify(exc.detail, type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    def open_plan() -> None:
        dialog, box = _dialog_card("Nuevo plan de estudio", "El plan agrupa las materias por carrera y nivel.")
        with box:
            nombre = _field("Nombre", placeholder="Plan 2027")
            anio = ui.number("Año", value=2027, min=2000, max=2100).props("outlined dense").classes("w-full")
            carrera = _select("Carrera", carrera_opts)
            creditos = ui.number("Créditos totales", value=220, min=0).props("outlined dense").classes("w-full")

            async def save() -> None:
                if not (nombre.value or "").strip():
                    ui.notify("Ingrese el nombre del plan.", type="warning")
                    return
                if not carrera.value:
                    ui.notify("Seleccione la carrera del plan.", type="warning")
                    return
                try:
                    await client.post(
                        "/academic/planes",
                        {
                            "nombre": nombre.value.strip(),
                            "anio": int(anio.value or 2027),
                            "id_carrera": int(carrera.value),
                            "creditos_totales": int(creditos.value or 0),
                        },
                    )
                    dialog.close()
                    ui.navigate.to("/app/academic")
                except (ApiError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    if can_create_structure:
        with ui.element("div").classes("mini-actions").style("margin-bottom:14px"):
            for label, icon, handler in (
                ("Nueva facultad", "account_balance", open_facultad),
                ("Nueva carrera", "school", open_carrera),
                ("Nueva materia", "menu_book", open_materia),
                ("Nuevo plan", "fact_check", open_plan),
            ):
                ui.button(label, icon=icon, on_click=handler).classes(
                    "primary-btn"
                ).props("no-caps unelevated")
    else:
        alert(
            "Su rol tiene acceso de consulta a la estructura académica. Para crear o "
            "modificar registros, utilice una cuenta con permisos de edición.",
            "info",
        )

    with grid("grid-2"):
        with card("Sedes", "Presencia regional"):
            table(["Sede", "Ciudad", "Provincia", "Activa"], [[s["nombre"], s.get("ciudad"), s.get("provincia"), "Sí" if s["activo"] else "No"] for s in sedes])
        with card("Facultades", "Unidades académicas"):
            table(["Facultad", "Código", "Sede"], [[f["nombre"], f["codigo"], f.get("sede") or "—"] for f in facultades])
    with grid("grid-2"):
        with card("Escuelas", "Dependencias"):
            table(["Escuela", "Código", "Facultad"], [[e["nombre"], e["codigo"], e.get("facultad") or "—"] for e in escuelas])
        with card("Carreras", "Oferta de grado"):
            table(["Carrera", "Código", "Título"], [[c["nombre"], c["codigo"], c.get("titulo") or "—"] for c in carreras])
    with grid("grid-2"):
        with card("Planes de estudio", "Versiones curriculares"):
            table(["Plan", "Año", "Créditos", "Carrera", "Estado"], [[p["nombre"], p["anio"], p["creditos_totales"], p.get("carrera") or "—", raw(badge_html(p["estado"]))] for p in planes])
        with card("Períodos", "Calendario"):
            table(["Período", "Inicio", "Fin", "Estado", "Matrícula"], [[p["nombre"], fmt_date(p["fecha_inicio"]), fmt_date(p["fecha_fin"]), raw(badge_html(p["estado"])), "Abierta" if p["matricula_abierta"] else "Cerrada"] for p in periodos])
    with card("Materias", "Catálogo de asignaturas"):
        table(
            ["Código", "Materia", "Créditos", "Horas T/P", "Prerrequisitos", "Activa"],
            [
                [
                    m["codigo"],
                    m["nombre"],
                    m["creditos"],
                    f"{m['horas_teoricas']}/{m['horas_practicas']}",
                    ", ".join(p["codigo"] for p in m.get("prerequisitos", [])) or "—",
                    "Sí" if m["activo"] else "No",
                ]
                for m in materias
            ],
        )

    if can_edit_plans:
        with card("Agregar materia al plan", "Vincule una materia existente a un plan de estudios"):
            plan_sel = _select("Plan", plan_opts)
            materia_sel = _select("Materia", materia_opts)
            nivel = ui.number("Nivel", value=1, min=1).props("outlined dense").classes("w-full")

            async def add_plan_materia() -> None:
                if not plan_sel.value or not materia_sel.value:
                    ui.notify("Seleccione el plan y la materia.", type="warning")
                    return
                try:
                    await client.post(
                        "/academic/planes/materias",
                        {"id_plan": int(plan_sel.value), "id_materia": int(materia_sel.value), "nivel": int(nivel.value or 1)},
                    )
                    ui.notify("Materia agregada al plan.", type="positive")
                except (ApiError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            ui.button("Agregar al plan", icon="add", on_click=add_plan_materia).classes("primary-btn").props("no-caps unelevated")


async def render_periods(user: dict) -> None:
    client = api()
    periodos = await client.get("/academic/periodos")
    can_create = can(user, "periodos", "C")
    can_update = can(user, "periodos", "A")
    page_intro(
        "Gestión del calendario académico y de la ventana de matrícula. Solo un período "
        "debe permanecer con la matrícula abierta."
    )
    current = next((p for p in periodos if p["matricula_abierta"]), None)
    kpis(
        [
            ("Períodos", len(periodos), "Registrados"),
            ("Abiertos", sum(1 for p in periodos if p["estado"] == "abierto"), "En curso"),
            ("Matrícula abierta", current["nombre"] if current else "Ninguno", "Ventana vigente"),
            ("Planificados", sum(1 for p in periodos if p["estado"] == "planificado"), "Próximos"),
        ]
    )

    async def toggle(id_periodo: int, abrir: bool) -> None:
        try:
            await client.patch(f"/academic/periodos/{id_periodo}/matricula", {"matricula_abierta": abrir})
            ui.notify("Ventana de matrícula actualizada.", type="positive")
            ui.navigate.to("/app/periods")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    def open_create() -> None:
        dialog, box = _dialog_card(
            "Nuevo período", "Defina el calendario y el límite de créditos por estudiante."
        )
        with box:
            nombre = _field("Nombre", placeholder="2027-II")
            anio = ui.number("Año", value=2027, min=2000, max=2100).props("outlined dense").classes("w-full")
            numero = ui.number("Número", value=2, min=1, max=3).props("outlined dense").classes("w-full")
            inicio = _field("Fecha de inicio *", value="2027-08-01")
            inicio.props("type=date")
            fin = _field("Fecha de fin *", value="2027-12-15")
            fin.props("type=date")
            max_creditos = ui.number("Máximo de créditos", value=24, min=1).props("outlined dense").classes("w-full")
            estado = _select("Estado", {"planificado": "planificado", "abierto": "abierto", "cerrado": "cerrado"}, "planificado")

            async def save() -> None:
                if not (nombre.value or "").strip():
                    ui.notify("Ingrese el nombre del período.", type="warning")
                    return
                if not inicio.value or not fin.value:
                    ui.notify("Complete las fechas de inicio y fin.", type="warning")
                    return
                if str(inicio.value) > str(fin.value):
                    ui.notify("La fecha de inicio no puede ser posterior a la fecha de fin.", type="warning")
                    return
                try:
                    await client.post(
                        "/academic/periodos",
                        {
                            "nombre": nombre.value.strip(),
                            "anio": int(anio.value),
                            "numero": int(numero.value),
                            "fecha_inicio": inicio.value,
                            "fecha_fin": fin.value,
                            "estado": estado.value,
                            "matricula_abierta": False,
                            "max_creditos": int(max_creditos.value or 24),
                        },
                    )
                    dialog.close()
                    ui.navigate.to("/app/periods")
                except (ApiError, ValueError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    if can_create:
        ui.button("Nuevo período", icon="add", on_click=open_create).classes(
            "primary-btn"
        ).props("no-caps unelevated")
    else:
        alert(
            "Su rol puede consultar el calendario académico, pero no crear períodos "
            "ni modificar la ventana de matrícula.",
            "info",
        )
    with card("Calendario académico", "Períodos registrados y estado de matrícula"):
        for period in periodos:
            actions = (
                [
                    (
                        "Cerrar matrícula" if period["matricula_abierta"] else "Abrir matrícula",
                        partial(toggle, period["id_periodo"], not period["matricula_abierta"]),
                        "danger" if period["matricula_abierta"] else "ok",
                    )
                ]
                if can_update
                else None
            )
            entity_row(
                f"{period['nombre']} · {period['estado']}",
                f"{fmt_date(period['fecha_inicio'])} al {fmt_date(period['fecha_fin'])} · "
                f"máximo {period['max_creditos']} créditos · matrícula "
                f"{'abierta' if period['matricula_abierta'] else 'cerrada'}",
                actions,
            )
