"""Sección administrativa: users."""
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


async def render_users(user: dict) -> None:
    client = api()
    users = await client.get("/users")
    roles = await client.get("/users/roles")
    catalog = await client.get("/academic/catalog")
    role_opts = {r["id_rol"]: r["nombre"] for r in roles}
    sede_opts = options(catalog["sedes"], "nombre", "id_sede")
    carrera_opts = options(catalog["carreras"], "nombre", "id_carrera")
    plan_opts = options(catalog["planes"], "nombre", "id_plan")
    role_by_name = {r["nombre"]: r["id_rol"] for r in roles}

    page_intro(
        "Administración de usuarios y permisos. Puede crear cuentas, activar o "
        "desactivar usuarios y consultar la matriz de permisos por rol."
    )
    counts = {}
    for u in users:
        counts[u["rol"]] = counts.get(u["rol"], 0) + 1
    kpis(
        [
            ("Usuarios", len(users), "Cuentas registradas"),
            ("Administrativos", sum(counts.get(r, 0) for r in ("admin", "admin_facultad", "coordinador", "secretaria")), "Personal de gestión"),
            ("Profesores", counts.get("profesor", 0), "Personal docente"),
            ("Estudiantes", counts.get("estudiante", 0), "Cuentas de estudiantes"),
        ]
    )

    def open_create() -> None:
        dialog, box = _dialog_card("Nuevo usuario")
        with box:
            nombre = _field("Nombre completo")
            email = _field("Correo electrónico")
            cedula = _field("Cédula / identificación")
            password = _field("Contraseña", password=True, password_toggle_button=True)
            rol = _select("Rol", role_opts, role_by_name.get("estudiante"))
            sede = _select("Sede", sede_opts)
            carrera = _select("Carrera", carrera_opts)
            plan = _select("Plan de estudio", plan_opts)
            codigo = _field("Código de estudiante (opcional)")
            anio = ui.number("Año de ingreso", value=2026, min=2000, max=2100).props("outlined dense").classes("w-full")
            student_fields = [carrera, plan, codigo, anio]

            def on_role(event) -> None:
                visible = role_opts.get(event.value) == "estudiante"
                for item in student_fields:
                    item.set_visibility(visible)

            rol.on_value_change(on_role)

            async def save() -> None:
                try:
                    payload = {
                        "nombre": nombre.value.strip(),
                        "email": email.value.strip().lower(),
                        "cedula": cedula.value.strip(),
                        "password": password.value,
                        "id_rol": int(rol.value),
                        "id_sede": int(sede.value) if sede.value else None,
                    }
                    if role_opts[int(rol.value)] == "estudiante":
                        payload.update(
                            {
                                "id_carrera": int(carrera.value) if carrera.value else None,
                                "id_plan": int(plan.value) if plan.value else None,
                                "codigo": codigo.value.strip() or None,
                                "anio_ingreso": int(anio.value or 2026),
                            }
                        )
                    await client.post("/users", payload)
                    dialog.close()
                    ui.notify("Usuario creado correctamente.", type="positive")
                    ui.navigate.to("/app/users")
                except (ApiError, ValueError, TypeError) as exc:
                    ui.notify(str(getattr(exc, "detail", exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes("secondary-btn").props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    async def toggle_status(user_id: int, active: bool) -> None:
        try:
            await client.patch(f"/users/{user_id}/status", {"activo": not active})
            ui.notify("Estado del usuario actualizado.", type="positive")
            ui.navigate.to("/app/users")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with ui.element("div").classes("mini-actions").style("margin-bottom:14px"):
        ui.button("Nuevo usuario", on_click=open_create).classes("primary-btn").props(
            "no-caps unelevated"
        )
        ui.button(
            "Ver matriz de permisos",
            on_click=lambda: ui.navigate.to("/app/users"),
        ).classes("secondary-btn").props("no-caps")

    with card("Usuarios registrados", "Cuentas y roles"):
        for item in users:
            entity_row(
                f"{item['nombre']} · {item['rol']}",
                f"{item['email']} · cédula {item['cedula']} · "
                f"{'activo' if item['activo'] else 'inactivo'} · "
                f"último acceso {fmt_date(item.get('ultimo_acceso'), with_time=True)}",
                [
                    (
                        "Desactivar" if item["activo"] else "Activar",
                        partial(toggle_status, item["id_usuario"], item["activo"]),
                        "danger" if item["activo"] else "ok",
                    )
                ],
            )

    matrix = await client.get("/users/permissions-matrix")
    with card("Matriz de permisos", "Acciones por módulo y rol"):
        table(
            ["Módulo", "Acción", "Roles con permiso"],
            [
                [row["modulo"], row["accion"], ", ".join(row["roles"])]
                for row in matrix["matriz"]
            ],
        )
