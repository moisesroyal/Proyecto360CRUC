"""Sección del estudiante: dashboard."""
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


async def render_student_dashboard(user: dict) -> None:
    data = await api().get("/dashboard/student")
    estudiante = data["estudiante"]
    periodo = data.get("periodo") or {}
    matricula = data.get("matricula")
    resumen = data["resumen"]
    page_intro(
        f"Bienvenido(a), {estudiante['nombre']}. Este es el resumen de tu actividad "
        f"académica en {estudiante['carrera']}."
    )
    kpis(
        [
            ("Créditos inscritos", resumen["creditos"], f"Máximo {periodo.get('max_creditos', '—')}"),
            ("Asignaturas", resumen["asignaturas"], "Matriculadas"),
            ("Índice académico", resumen["indice"], "Escala 0 a 3"),
            ("Estado financiero", resumen["estado_financiero"], "Matrícula actual"),
        ]
    )

    if matricula and matricula["estado"] == "pendiente":
        alert(
            "Tu matrícula está pendiente de confirmación. Realiza el pago para "
            "confirmarla y asegurar tus cupos.",
            "warning",
        )
    if resumen["estado_financiero"].lower().startswith("pago pendiente"):
        alert("Tienes un pago pendiente asociado a tu matrícula actual.", "danger")

    with grid("grid-2"):
        with card("Período y matrícula", "Información vigente"):
            stat_line("Período", periodo.get("nombre", "—"))
            stat_line("Matrícula", f"#{matricula['id_matricula']}" if matricula else "Sin matrícula")
            stat_line("Estado", matricula["estado"] if matricula else "—", tone_for(matricula["estado"]) if matricula else None)
            stat_line("Fecha", fmt_date(matricula["fecha"]) if matricula else "—")
            stat_line("Créditos", matricula["total_creditos"] if matricula else 0)
            stat_line("Matrícula abierta", bool(periodo.get("matricula_abierta")), "green" if periodo.get("matricula_abierta") else "red")
        with card("Mi carrera", "Datos académicos"):
            stat_line("Carrera", estudiante["carrera"])
            stat_line("Plan", estudiante.get("plan") or "—")
            stat_line("Código", estudiante["codigo"])
            stat_line("Año de ingreso", estudiante["anio_ingreso"])
            stat_line("Estado", estudiante["estado"], tone_for(estudiante["estado"]))
            stat_line("Correo", estudiante["email"])

    with grid("grid-2"):
        with card("Horario semanal", "Clases del período actual"):
            table(
                ["Día", "Hora", "Materia", "Grupo", "Aula"],
                [
                    [h["dia"], f"{h['inicio']}-{h['fin']}", f"{h['codigo']} · {h['materia']}", h["grupo"], h["aula"]]
                    for h in data.get("horarios", [])
                ],
                empty_text="No tienes horarios registrados.",
            )
        with card("Asignaturas inscritas", "Carga académica actual"):
            table(
                ["Código", "Materia", "Créditos", "Profesor", "Estado"],
                [
                    [
                        a["codigo_materia"],
                        a["materia"],
                        a["creditos"],
                        a.get("profesor") or "—",
                        raw(badge_html(a.get("estado_detalle") or "inscrito")),
                    ]
                    for a in data.get("asignaturas", [])
                ],
                empty_text="No tienes asignaturas inscritas.",
            )

    with grid("grid-2"):
        with card("Calificaciones recientes", "Últimas evaluaciones"):
            table(
                ["Materia", "Evaluación", "Nota", "Ponderación", "Fecha"],
                [
                    [
                        f"{c['codigo']} · {c['materia']}",
                        c["evaluacion"],
                        c["nota"],
                        f"{c['ponderacion']}%",
                        fmt_date(c["fecha"]),
                    ]
                    for c in data.get("calificaciones", [])
                ],
                empty_text="Aún no tienes calificaciones registradas.",
            )
        with card("Pagos", "Estado financiero"):
            table(
                ["Monto", "Estado", "Método", "Referencia", "Fecha"],
                [
                    [
                        fmt_money(p["monto"]),
                        raw(badge_html(p["estado"])),
                        p.get("metodo") or "—",
                        p.get("referencia") or "—",
                        fmt_date(p["fecha"]),
                    ]
                    for p in data.get("pagos", [])
                ],
                empty_text="No hay pagos registrados.",
            )
