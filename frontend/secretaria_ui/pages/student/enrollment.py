"""Sección del estudiante: enrollment."""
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


async def render_student_enrollment(user: dict) -> None:
    client = api()
    data = await client.get("/dashboard/student")
    ofertas = await client.get("/academic/ofertas")
    periodo = data.get("periodo") or {}
    matricula = data.get("matricula")

    page_intro(
        "Selecciona las asignaturas disponibles para el período vigente. El sistema "
        "valida cupos, prerrequisitos, choques de horario y límite de créditos."
    )

    total_credits = matricula["total_creditos"] if matricula else 0
    max_credits = periodo.get("max_creditos", 24)
    kpis(
        [
            ("Créditos inscritos", total_credits, f"Límite {max_credits}"),
            ("Créditos disponibles", max(0, max_credits - total_credits), "Para nuevas asignaturas"),
            ("Oferta disponible", sum(1 for o in ofertas if o["puede_matricular"]), "Grupos habilitados"),
            ("Período", periodo.get("nombre", "—"), "Matrícula " + ("abierta" if periodo.get("matricula_abierta") else "cerrada")),
        ]
    )

    if not periodo.get("matricula_abierta"):
        alert("La ventana de matrícula está cerrada. No es posible inscribir nuevas asignaturas.", "danger")
    elif matricula and matricula["estado"] == "confirmada":
        alert(
            "Tu matrícula ya está confirmada. Para cambios contacta a la Secretaría Académica.",
            "warning",
        )
    elif matricula and matricula["estado"] == "pendiente":
        alert(
            "Tu matrícula está pendiente. Puedes seguir agregando asignaturas y luego "
            "confirmarla con el pago.",
            "warning",
        )

    async def enroll(id_grupo: int) -> None:
        try:
            response = await client.post(
                "/enrollments",
                {"periodo_id": int(periodo["id_periodo"]), "grupos": [id_grupo]},
            )
            ui.notify(response.get("mensaje", "Matrícula registrada."), type="positive")
            ui.navigate.to("/app/enrollment")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    async def withdraw(id_detalle: int) -> None:
        try:
            await client.delete(f"/enrollments/detalles/{id_detalle}")
            ui.notify("Asignatura retirada.", type="positive")
            ui.navigate.to("/app/enrollment")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with card(
        "Mi matrícula actual",
        f"{periodo.get('nombre', '—')} · {total_credits} créditos",
        matricula["estado"] if matricula else "Sin matrícula",
        tone_for(matricula["estado"]) if matricula else "blue",
    ):
        table(
            ["Grupo", "Materia", "Créditos", "Profesor", "Horario", "Estado", ""],
            [
                [
                    a["codigo"],
                    f"{a['codigo_materia']} · {a['materia']}",
                    a["creditos"],
                    a.get("profesor") or "—",
                    ", ".join(
                        f"{h['dia_semana']} {h['hora_inicio']}-{h['hora_fin']}"
                        for h in a.get("horarios", [])
                    )
                    or "—",
                    raw(badge_html(a.get("estado_detalle") or "inscrito")),
                    raw(
                        '<span style="color:var(--muted);font-size:11px">'
                        "Retira desde la lista de acciones</span>"
                    ),
                ]
                for a in data.get("asignaturas", [])
            ],
            empty_text="Aún no tienes asignaturas inscritas.",
        )
        if matricula and matricula["estado"] == "pendiente" and data.get("asignaturas"):
            ui.html("<div style='height:8px'></div>")
            for asignatura in data["asignaturas"]:
                entity_row(
                    f"{asignatura['codigo_materia']} · {asignatura['materia']}",
                    f"{asignatura['codigo']} · {asignatura['creditos']} créditos",
                    [("Retirar", partial(withdraw, asignatura["id_detalle"]), "danger")],
                )

    with card("Oferta del período", "Grupos disponibles"):
        for oferta in ofertas:
            horario = ", ".join(
                f"{h['dia_semana']} {h['hora_inicio']}-{h['hora_fin']}"
                for h in oferta.get("horarios", [])
            ) or "Sin horario"
            estado = oferta.get("motivo") or "Disponible para matrícula"
            actions = []
            if oferta["puede_matricular"] and periodo.get("matricula_abierta"):
                actions.append(("Matricular", partial(enroll, oferta["id_grupo"]), "ok"))
            entity_row(
                f"{oferta['codigo']} · {oferta['materia']}",
                f"{oferta['creditos']} créditos · {oferta.get('profesor') or 'Sin docente'} · "
                f"{horario} · cupos {oferta['cupos_disponibles']}/{oferta['cupo']} · {estado}",
                actions,
            )
