"""Sección administrativa: generación controlada de datos de prueba."""
from __future__ import annotations

from nicegui import ui

from ...api_client import ApiError
from ...components import alert, card, kpis, page_intro, table
from ...session import api


async def render_load_test(user: dict) -> None:
    client = api()
    page_intro(
        "Genera estudiantes ficticios de las 10 provincias y los matricula en grupos "
        "con cupo disponible únicamente desde una cuenta de administrador. Los datos "
        "son de prueba y pueden consultarse desde Matrículas."
    )
    if user.get("rol") != "admin":
        alert(
            "La generación de datos de prueba está reservada al rol administrador.",
            "danger",
        )
        return

    resultado: dict = {}
    with card("Configuración de la prueba", "Datos ficticios para demostración"):
        alert(
            "Esta acción crea usuarios de prueba con contraseña password123 y los "
            "matricula en grupos con cupo. No debe ejecutarse en producción.",
            "warning",
        )
        cantidad = (
            ui.number(
                label="Cantidad de estudiantes",
                value=100,
                min=1,
                max=200,
            )
            .props("outlined dense")
            .classes("w-full")
        )
        ui.label(
            "Se distribuyen por rotación entre las carreras activas y las sedes disponibles."
        ).classes("text-caption text-grey")
        with ui.row().classes("w-full justify-end q-mt-sm"):
            boton = (
                ui.button("Generar y matricular", icon="bolt")
                .classes("primary-btn")
                .props("no-caps unelevated")
            )

    async def ejecutar() -> None:
        boton.disable()
        try:
            resultado.clear()
            resultado.update(
                await client.post(
                    "/load-test/students",
                    json={"cantidad": int(cantidad.value or 100)},
                    timeout=180.0,
                )
            )
            ui.notify(
                f"{resultado['matriculados']} matrículas ficticias generadas.",
                type="positive",
            )
            mostrar_resultado.refresh()
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")
        finally:
            boton.enable()

    def confirmar() -> None:
        with ui.dialog() as dialog, ui.card().classes("card").style(
            "min-width:min(480px, 92vw)"
        ):
            ui.html(
                '<div class="dialog-heading">'
                '<h2 class="dialog-title">Confirmar generación de datos</h2>'
                '<p class="dialog-subtitle">Se crearán estudiantes ficticios y '
                "matrículas de prueba en la base de datos actual.</p></div>"
            )
            ui.html(
                f"<p>Se solicitarán <strong>{int(cantidad.value or 100)}</strong> "
                "estudiantes ficticios.</p>"
            )
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).classes(
                    "secondary-btn"
                ).props("no-caps")
                ui.button(
                    "Generar datos",
                    icon="bolt",
                    on_click=lambda: confirmar_ejecucion(dialog),
                ).classes("primary-btn").props("no-caps unelevated")
        dialog.open()

    async def confirmar_ejecucion(dialog: ui.dialog) -> None:
        dialog.close()
        await ejecutar()

    boton.on_click(confirmar)

    @ui.refreshable
    def mostrar_resultado() -> None:
        if not resultado:
            alert(
                "Prueba pendiente: se crearán usuarios con contraseña password123 "
                "y se asignarán a carreras activas por rotación.",
                "info",
            )
            return
        kpis(
            [
                ("Solicitados", resultado["solicitados"], "Estudiantes pedidos"),
                ("Creados", resultado["creados"], "Usuarios nuevos"),
                ("Matriculados", resultado["matriculados"], "Con grupo asignado"),
                ("Duración", f"{resultado['duracion_segundos']}s", resultado["periodo"]),
            ]
        )
        with card(
            "Muestra generada",
            "Primeros registros; el administrador puede ver el detalle completo en Matrículas.",
            badge_text=f"{resultado['provincias']} provincias",
            badge_tone="green",
        ):
            table(
                ["Código", "Estudiante", "Provincia", "Carrera", "Grupo"],
                [
                    [
                        item["codigo"],
                        item["nombre"],
                        item["provincia"],
                        item["carrera"],
                        item["grupo"],
                    ]
                    for item in resultado["muestra"]
                ],
                empty_text="No se generaron registros.",
            )
            ui.link("Abrir matrículas", "/app/enrollments").classes("text-blue-500")
        if resultado["total_errores"]:
            alert(
                f"{resultado['total_errores']} errores: " + "; ".join(resultado["errores"]),
                "negative",
            )

    mostrar_resultado()
