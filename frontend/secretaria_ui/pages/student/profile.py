"""Sección del estudiante: profile."""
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


async def render_student_profile(user: dict) -> None:
    client = api()
    me = await client.get("/auth/me")
    data = await client.get("/dashboard/student")
    estudiante = data["estudiante"]
    page_intro("Datos personales y académicos registrados en la universidad.")
    with grid("grid-2"):
        with card("Datos personales", "Información de contacto"):
            stat_line("Nombre", me["nombre"])
            stat_line("Correo", me["email"])
            stat_line("Cédula", me["cedula"])
            stat_line("Rol", me["rol"])
            stat_line("Último acceso", fmt_date(me.get("ultimo_acceso"), with_time=True))
            stat_line("Estado", "Activo" if me["activo"] else "Inactivo", "green" if me["activo"] else "red")
        with card("Datos académicos", "Carrera y plan"):
            stat_line("Código", estudiante["codigo"])
            stat_line("Carrera", estudiante["carrera"])
            stat_line("Plan", estudiante.get("plan") or "—")
            stat_line("Año de ingreso", estudiante["anio_ingreso"])
            stat_line("Índice académico", estudiante["indice_academico"])
            stat_line("Estado", estudiante["estado"], tone_for(estudiante["estado"]))
    with card("Resumen del período", "Matrícula vigente"):
        resumen = data["resumen"]
        stat_line("Créditos", resumen["creditos"])
        stat_line("Asignaturas", resumen["asignaturas"])
        stat_line("Estado financiero", resumen["estado_financiero"], tone_for(resumen["estado_financiero"]))
