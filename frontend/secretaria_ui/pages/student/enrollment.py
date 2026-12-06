"""Sección del estudiante: matrícula guiada por carrera y asignaturas."""
from __future__ import annotations

import asyncio
from functools import partial

from nicegui import app, ui

from ...api_client import ApiError
from ...components import (
    alert,
    badge_html,
    card,
    entity_row,
    esc,
    kpis,
    page_intro,
    raw,
    table,
    tone_for,
)
from ...session import api


async def render_student_enrollment(user: dict) -> None:
    client = api()
    catalog, data = await asyncio.gather(
        client.get("/academic/catalog"), client.get("/dashboard/student")
    )
    periodo = data.get("periodo") or {}
    matricula = data.get("matricula")
    estudiante = data.get("estudiante") or {}
    carrera_estudiante = estudiante.get("id_carrera")
    plan_estudiante = estudiante.get("id_plan")
    perfil_incompleto = not carrera_estudiante or not plan_estudiante
    carreras = [
        c
        for c in catalog.get("carreras", [])
        if c.get("activo") and c.get("id_carrera") == carrera_estudiante
    ]
    carrera_default = carreras[0] if carreras else None
    carrera_id = {"value": carrera_default["id_carrera"] if carrera_default else None}
    seleccion: dict[int, dict] = {}
    contenedores: dict[int, ui.element] = {}
    ofertas: list[dict] = []
    matricula_abierta = bool(periodo.get("matricula_abierta"))
    puede_agregar = (
        matricula_abierta
        and not perfil_incompleto
        and not (matricula and matricula["estado"] == "confirmada")
    )

    page_intro(
        "Elige la carrera cuya oferta deseas consultar, selecciona las asignaturas y "
        "confirma la matrícula. El sistema valida cupos, prerrequisitos, choques de "
        "horario y límite de créditos. Tu expediente conserva la carrera registrada."
    )

    if perfil_incompleto:
        alert(
            "Tu perfil no tiene carrera y plan de estudios asignados. Contacta a la "
            "Secretaría Académica para completar tu expediente.",
            "danger",
        )

    total_credits = matricula["total_creditos"] if matricula else 0
    max_credits = periodo.get("max_creditos", 24)
    kpis(
        [
            ("Créditos inscritos", total_credits, f"Límite {max_credits}"),
            (
                "Créditos disponibles",
                max(0, max_credits - total_credits),
                "Para nuevas asignaturas",
            ),
            ("Carreras disponibles", len(carreras), "Catálogo demostrativo"),
            (
                "Período",
                periodo.get("nombre", "—"),
                "Matrícula " + ("abierta" if matricula_abierta else "cerrada"),
            ),
        ]
    )

    if not matricula_abierta:
        alert(
            "La ventana de matrícula está cerrada. No es posible inscribir nuevas asignaturas.",
            "danger",
        )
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

    async def descargar_recibo(id_matricula: int) -> None:
        try:
            contenido, tipo = await client.request_bytes(f"/receipts/{id_matricula}/pdf")
            ui.download(
                contenido,
                filename=f"recibo-matricula-{id_matricula}.pdf",
                media_type=tipo,
            )
            ui.notify("Recibo descargado.", type="positive")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    async def withdraw(id_detalle: int) -> None:
        try:
            await client.delete(f"/enrollments/detalles/{id_detalle}")
            ui.notify("Asignatura retirada.", type="positive")
            ui.navigate.to("/app/enrollment")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    id_recibo = app.storage.tab.get("ultimo_recibo") or (
        matricula.get("id_matricula") if matricula else None
    )
    if id_recibo:
        with card(
            "Recibo de matrícula",
            "Comprobante generado con tus datos y asignaturas",
            "Disponible",
            "green",
        ):
            ui.button(
                "Descargar PDF",
                icon="download",
                on_click=lambda: descargar_recibo(int(id_recibo)),
            ).props("flat no-caps color=primary")
            ui.label(
                "Incluye estudiante, carrera, materias, créditos y estado de pago."
            ).classes("text-caption text-grey")

    with card(
        "Mi matrícula actual",
        f"{periodo.get('nombre', '—')} · {total_credits} créditos",
        matricula["estado"] if matricula else "Sin matrícula",
        tone_for(matricula["estado"]) if matricula else "blue",
    ):
        table(
            ["Grupo", "Materia", "Créditos", "Profesor", "Horario", "Estado"],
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

    with card(
        "Matrícula guiada",
        "Paso 1: carrera · Paso 2: asignaturas · Paso 3: confirmar",
    ):
        if carreras:
            opciones = {
                c["id_carrera"]: f"{c['codigo']} · {c['nombre']}" for c in carreras
            }
            ui.select(
                opciones,
                label="Carrera disponible",
                value=carrera_id["value"],
                on_change=lambda e: cambiar_carrera(e.value),
            ).props("outlined dense").classes("w-full")
        else:
            ui.label("No hay carreras disponibles en el catálogo.").classes(
                "text-negative"
            )

        lista_ofertas = ui.column().classes("w-full offer-list")
        resumen = ui.label("Selecciona al menos una asignatura.").classes(
            "text-caption text-grey"
        )
        boton_matricular = (
            ui.button(
                "Matricular seleccionadas",
                icon="check",
                on_click=lambda: pedir_confirmacion(),
            )
            .props("flat no-caps color=primary")
            .set_visibility(False)
        )

        def actualizar_resumen() -> None:
            total = sum(item["creditos"] for item in seleccion.values())
            if seleccion:
                resumen.set_text(
                    f"{len(seleccion)} asignatura(s) · {total} créditos seleccionados · "
                    f"{max(0, max_credits - total_credits - total)} créditos disponibles"
                )
            else:
                resumen.set_text("Selecciona al menos una asignatura.")
            boton_matricular.set_visibility(bool(seleccion) and puede_agregar)

        def alternar(oferta: dict, evento) -> None:
            if evento.value:
                total = total_credits + sum(
                    item["creditos"] for item in seleccion.values()
                )
                if total + oferta["creditos"] > max_credits:
                    ui.notify(
                        f"La selección supera el límite de {max_credits} créditos.",
                        type="warning",
                    )
                    evento.sender.set_value(False)
                    return
                seleccion[oferta["id_grupo"]] = oferta
            else:
                seleccion.pop(oferta["id_grupo"], None)
            contenedor = contenedores.get(oferta["id_grupo"])
            if contenedor:
                contenedor.classes(
                    add="selected" if evento.value else None,
                    remove=None if evento.value else "selected",
                )
            actualizar_resumen()

        def render_ofertas() -> None:
            lista_ofertas.clear()
            contenedores.clear()
            with lista_ofertas:
                if not ofertas:
                    ui.html(
                        '<div class="empty">No hay grupos ofertados para esta carrera '
                        "en el período actual.</div>"
                    )
                    return
                for oferta in ofertas:
                    horario = ", ".join(
                        f"{h['dia_semana']} {h['hora_inicio']}-{h['hora_fin']}"
                        for h in oferta.get("horarios", [])
                    ) or "Sin horario"
                    motivo = oferta.get("motivo") or "Disponible"
                    habilitada = oferta["puede_matricular"] and puede_agregar
                    classes = "offer-item" + ("" if habilitada else " offer-unavailable")
                    with ui.element("div").classes(classes) as item:
                        contenedores[oferta["id_grupo"]] = item
                        with ui.element("div").classes("offer-title"):
                            control = ui.checkbox(
                                value=False,
                                on_change=partial(alternar, oferta),
                            ).props("dense")
                            if not habilitada:
                                control.disable()
                            with ui.element("div"):
                                ui.html(
                                    f"<strong>{esc(oferta['codigo'])} · "
                                    f"{esc(oferta['materia'])}</strong>"
                                )
                                ui.html(
                                    f'<div class="offer-meta">{oferta["creditos"]} '
                                    f"créditos · {esc(oferta.get('profesor') or 'Sin docente')} "
                                    f"· {esc(horario)} · cupos "
                                    f"{oferta['cupos_disponibles']}/{oferta['cupo']}</div>"
                                )
                        with ui.element("div").classes("offer-status"):
                            ui.html(
                                badge_html(
                                    "Disponible" if habilitada else motivo,
                                    "green"
                                    if habilitada
                                    else ("yellow" if "cupo" in motivo.lower() else "red"),
                                )
                            )

        async def cambiar_carrera(nuevo_id: int) -> None:
            carrera_id["value"] = nuevo_id
            seleccion.clear()
            ofertas.clear()
            actualizar_resumen()
            if not nuevo_id:
                render_ofertas()
                return
            try:
                ofertas.extend(
                    await client.get(
                        "/academic/ofertas",
                        params={"carrera_id": int(nuevo_id)},
                    )
                )
            except ApiError as exc:
                ui.notify(exc.detail, type="negative")
            render_ofertas()

        async def confirmar_matricula(dialog) -> None:
            dialog.close()
            if not seleccion:
                ui.notify("Selecciona al menos una asignatura.", type="warning")
                return
            if not periodo.get("id_periodo"):
                ui.notify("No hay un período activo para matricular.", type="negative")
                return
            try:
                respuesta = await client.post(
                    "/enrollments",
                    {
                        "periodo_id": int(periodo["id_periodo"]),
                        "grupos": list(seleccion),
                    },
                )
                app.storage.tab["ultimo_recibo"] = respuesta["id_matricula"]
                ui.notify(
                    respuesta.get("mensaje", "Matrícula registrada."), type="positive"
                )
                ui.navigate.to("/app/enrollment")
            except ApiError as exc:
                ui.notify(exc.detail, type="negative")

        def pedir_confirmacion() -> None:
            if not seleccion:
                ui.notify("Selecciona al menos una asignatura.", type="warning")
                return
            total = sum(item["creditos"] for item in seleccion.values())
            with ui.dialog() as dialog, ui.card().classes("card").style(
                "min-width:min(560px, 94vw)"
            ):
                ui.html(
                    '<div class="dialog-heading">'
                    '<h2 class="dialog-title">Confirmar matrícula</h2>'
                    "<p class=\"dialog-subtitle\">Revisa las asignaturas seleccionadas "
                    "antes de registrar la matrícula.</p></div>"
                )
                table(
                    ["Código", "Materia", "Créditos"],
                    [
                        [item["codigo"], item["materia"], item["creditos"]]
                        for item in seleccion.values()
                    ],
                )
                ui.html(
                    f"<p><strong>Total:</strong> {total} créditos. "
                    f"<strong>Límite del período:</strong> {max_credits} créditos.</p>"
                )
                with ui.row().classes("w-full justify-end gap-2"):
                    ui.button("Cancelar", on_click=dialog.close).classes(
                        "secondary-btn"
                    ).props("no-caps")
                    ui.button(
                        "Confirmar matrícula",
                        icon="check",
                        on_click=lambda: confirmar_matricula(dialog),
                    ).classes("primary-btn").props("no-caps unelevated")
            dialog.open()

        if not perfil_incompleto:
            try:
                ofertas.extend(
                    await client.get(
                        "/academic/ofertas",
                        params={"carrera_id": int(carrera_id["value"])}
                        if carrera_id["value"]
                        else None,
                    )
                )
            except ApiError as exc:
                ui.notify(exc.detail, type="negative")
        render_ofertas()
        actualizar_resumen()
