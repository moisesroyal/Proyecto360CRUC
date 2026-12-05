"""Sección administrativa: usuarios y permisos."""
from __future__ import annotations

from functools import partial

from nicegui import ui

from ...api_client import ApiError
from ...components import (
    alert,
    badge,
    card,
    esc,
    fmt_date,
    kpis,
    page_intro,
    table,
)
from ...layout import ROLE_LABELS
from ...session import api, can
from .common import _dialog_card, _field, _select


async def render_users(user: dict) -> None:
    client = api()
    users = await client.get("/users")
    roles = await client.get("/users/roles")
    catalog = await client.get("/academic/catalog")
    role_opts = {r["id_rol"]: ROLE_LABELS.get(r["nombre"], r["nombre"]) for r in roles}
    role_name_by_id = {r["id_rol"]: r["nombre"] for r in roles}
    sede_opts = {s["id_sede"]: s["nombre"] for s in catalog["sedes"]}
    carrera_opts = {c["id_carrera"]: c["nombre"] for c in catalog["carreras"]}
    plan_opts = {p["id_plan"]: p["nombre"] for p in catalog["planes"]}
    role_by_name = {r["nombre"]: r["id_rol"] for r in roles}
    can_create = can(user, "usuarios", "C")
    can_update = can(user, "usuarios", "A")

    page_intro(
        "Administración de cuentas, roles y permisos. Use los filtros para localizar "
        "usuarios y revise el estado de acceso antes de activar o desactivar una cuenta."
    )
    counts: dict[str, int] = {}
    for item in users:
        counts[item["rol"]] = counts.get(item["rol"], 0) + 1
    kpis(
        [
            ("Usuarios", len(users), "Cuentas registradas"),
            (
                "Administrativos",
                sum(
                    counts.get(role, 0)
                    for role in ("admin", "admin_facultad", "coordinador", "secretaria")
                ),
                "Personal de gestión",
            ),
            ("Profesores", counts.get("profesor", 0), "Personal docente"),
            ("Estudiantes", counts.get("estudiante", 0), "Cuentas de estudiantes"),
        ]
    )

    if not can_create:
        alert(
            "Su rol puede consultar el directorio y la matriz de permisos, pero no "
            "crear ni modificar cuentas.",
            "info",
        )

    def open_create() -> None:
        dialog, box = _dialog_card(
            "Nuevo usuario",
            "Los campos marcados con * son obligatorios. El expediente académico se "
            "crea automáticamente para estudiantes y profesores.",
        )
        with box:
            nombre = _field("Nombre completo *")
            email = _field("Correo electrónico *")
            cedula = _field("Cédula / identificación *")
            telefono = _field("Teléfono (opcional)")
            password = _field(
                "Contraseña inicial *", password=True, password_toggle_button=True
            )
            rol = _select("Rol *", role_opts, role_by_name.get("estudiante"))
            sede = _select("Sede", sede_opts)
            carrera = _select("Carrera", carrera_opts)
            plan = _select("Plan de estudio", plan_opts)
            codigo = _field("Código de estudiante (opcional)")
            anio = (
                ui.number("Año de ingreso", value=2026, min=2000, max=2100)
                .props("outlined dense")
                .classes("w-full")
            )
            student_fields = [carrera, plan, codigo, anio]

            def on_role(event) -> None:
                visible = role_name_by_id.get(event.value) == "estudiante"
                for item in student_fields:
                    item.set_visibility(visible)

            rol.on_value_change(on_role)
            on_role(type("Event", (), {"value": rol.value})())

            async def save() -> None:
                missing = [
                    label
                    for label, value in (
                        ("nombre", nombre.value),
                        ("correo", email.value),
                        ("cédula", cedula.value),
                        ("contraseña", password.value),
                    )
                    if not (value or "").strip()
                ]
                if missing:
                    ui.notify(
                        "Complete los campos obligatorios: " + ", ".join(missing) + ".",
                        type="warning",
                    )
                    return
                if "@" not in (email.value or "") or "." not in email.value.split("@")[-1]:
                    ui.notify("Ingrese un correo electrónico válido.", type="warning")
                    return
                if len(password.value or "") < 8:
                    ui.notify(
                        "La contraseña debe tener al menos 8 caracteres.",
                        type="warning",
                    )
                    return
                try:
                    payload = {
                        "nombre": nombre.value.strip(),
                        "email": email.value.strip().lower(),
                        "cedula": cedula.value.strip(),
                        "telefono": (telefono.value or "").strip() or None,
                        "password": password.value,
                        "id_rol": int(rol.value),
                        "id_sede": int(sede.value) if sede.value else None,
                    }
                    if role_name_by_id[int(rol.value)] == "estudiante":
                        payload.update(
                            {
                                "id_carrera": int(carrera.value)
                                if carrera.value
                                else None,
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
                ui.button("Cancelar", on_click=dialog.close).classes(
                    "secondary-btn"
                ).props("no-caps")
                ui.button("Guardar", on_click=save).classes("primary-btn").props(
                    "no-caps unelevated"
                )
        dialog.open()

    async def toggle_status(user_id: int, active: bool) -> None:
        try:
            await client.patch(f"/users/{user_id}/status", {"activo": not active})
            ui.notify("Estado del usuario actualizado.", type="positive")
            ui.navigate.to("/app/users")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with card("Directorio de usuarios", "Cuentas, roles y último acceso"):
        with ui.element("div").classes("filter-bar"):
            search = (
                ui.input(placeholder="Buscar por nombre, correo o cédula")
                .props("outlined dense clearable")
                .classes("filter-search")
            )
            role_filter = (
                ui.select(
                    {
                        "": "Todos los roles",
                        **{
                            r["nombre"]: ROLE_LABELS.get(r["nombre"], r["nombre"])
                            for r in roles
                        },
                    },
                    value="",
                    label="Rol",
                )
                .props("outlined dense")
                .classes("filter-select")
            )
            status_filter = (
                ui.select(
                    {"": "Todos", "activo": "Activos", "inactivo": "Inactivos"},
                    value="",
                    label="Estado",
                )
                .props("outlined dense")
                .classes("filter-select")
            )
            if can_create:
                ui.button("Nuevo usuario", icon="person_add", on_click=open_create).classes(
                    "primary-btn"
                ).props("no-caps unelevated")

        page_state = {"value": 1}
        per_page = 18

        @ui.refreshable
        def user_rows() -> None:
            term = (search.value or "").strip().lower()
            selected_role = role_filter.value or ""
            selected_status = status_filter.value or ""
            filtered = []
            for item in users:
                haystack = " ".join(
                    str(item.get(key) or "")
                    for key in ("nombre", "email", "cedula", "rol")
                ).lower()
                if term and term not in haystack:
                    continue
                if selected_role and item["rol"] != selected_role:
                    continue
                if selected_status == "activo" and not item["activo"]:
                    continue
                if selected_status == "inactivo" and item["activo"]:
                    continue
                filtered.append(item)

            if not filtered:
                ui.html('<div class="empty">No hay usuarios que coincidan con el filtro.</div>')
                return

            total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
            page_state["value"] = min(max(1, page_state["value"]), total_pages)
            start = (page_state["value"] - 1) * per_page
            with ui.element("div").classes("user-list"):
                for item in filtered[start : start + per_page]:
                    with ui.element("div").classes("entity-row user-row"):
                        with ui.element("div").classes("entity-main"):
                            with ui.element("div").classes("user-title-line"):
                                ui.html(f"<strong>{esc(item['nombre'])}</strong>")
                                badge(
                                    ROLE_LABELS.get(item["rol"], item["rol"]), "blue"
                                )
                                badge(
                                    "Activo" if item["activo"] else "Inactivo",
                                    "green" if item["activo"] else "red",
                                )
                            ui.html(
                                f"<small>{esc(item['email'])} · cédula "
                                f"{esc(item['cedula'])} · último acceso "
                                f"{fmt_date(item.get('ultimo_acceso'), with_time=True)}</small>"
                            )
                        if can_update and item["id_usuario"] != user.get("id_usuario"):
                            ui.button(
                                "Desactivar" if item["activo"] else "Activar",
                                on_click=partial(
                                    toggle_status, item["id_usuario"], item["activo"]
                                ),
                            ).classes(
                                "mini-btn " + ("danger" if item["activo"] else "ok")
                            ).props("flat no-caps dense")

            if total_pages > 1:
                with ui.row().classes("w-full items-center justify-between q-mt-md"):
                    ui.label(
                        f"Mostrando {start + 1}-{min(start + per_page, len(filtered))} "
                        f"de {len(filtered)} usuarios"
                    ).classes("text-caption text-grey")
                    with ui.row().classes("items-center gap-2"):
                        ui.button(
                            icon="chevron_left",
                            on_click=lambda: cambiar_pagina(-1),
                        ).props("flat round dense").set_enabled(page_state["value"] > 1)
                        ui.label(
                            f"Página {page_state['value']} de {total_pages}"
                        ).classes("text-caption")
                        ui.button(
                            icon="chevron_right",
                            on_click=lambda: cambiar_pagina(1),
                        ).props("flat round dense").set_enabled(
                            page_state["value"] < total_pages
                        )

        def cambiar_pagina(delta: int) -> None:
            page_state["value"] += delta
            user_rows.refresh()

        for control in (search, role_filter, status_filter):
            control.on_value_change(
                lambda _: (page_state.update(value=1), user_rows.refresh())
            )
        user_rows()

    matrix = await client.get("/users/permissions-matrix")
    with card("Matriz de permisos", "Acciones por módulo y rol"):
        table(
            ["Módulo", "Acción", "Roles con permiso"],
            [
                [row["modulo"], row["accion"], ", ".join(row["roles"])]
                for row in matrix["matriz"]
            ],
        )
