"""Sección administrativa: transactions."""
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


async def render_transactions(user: dict) -> None:
    transactions = await api().get("/infrastructure/transactions")
    can_simulate = can(user, "infraestructura", "A")
    page_intro(
        "Monitor de transacciones distribuidas con el protocolo de confirmación de "
        "dos fases (2PC). "
        + (
            "Puede simular una transacción exitosa o un rollback."
            if can_simulate
            else "Esta vista es de solo lectura para su rol."
        )
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "Simulación académica del 2PC: las transacciones registradas aquí son "
        "registros de demostración; no coordinan nodos reales ni escriben en "
        "participantes distribuidos."
    )
    kpis(
        [
            ("Transacciones", len(transactions), "Registradas en el monitor"),
            ("COMMIT", sum(1 for t in transactions if t["estado"] == "COMMIT"), "Confirmadas"),
            ("ROLLBACK", sum(1 for t in transactions if t["estado"] == "ROLLBACK"), "Revertidas"),
            ("En curso", sum(1 for t in transactions if t["estado"] == "PREPARE"), "Fase de preparación"),
        ]
    )

    async def simulate(tipo: str, nodes: int, rollback: bool) -> None:
        try:
            await api().post(
                "/infrastructure/transactions/simulate",
                {"tipo": tipo, "nodos": nodes, "forzar_rollback": rollback},
            )
            ui.notify("Transacción simulada correctamente.", type="positive")
            ui.navigate.to("/app/transactions")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with grid("grid-2"):
        with card("Simular transacción 2PC", "Nueva operación distribuida"):
            if can_simulate:
                ui.label("Tipo de operación").style(
                    "font-size:12px;font-weight:700;color:var(--muted)"
                )
                tipo_state = {"value": "Actualización"}
                pill_refs = {}

                def select_tipo(value: str) -> None:
                    tipo_state["value"] = value
                    for option, btn in pill_refs.items():
                        active = option == value
                        btn.classes(
                            add="pill-btn-active" if active else None,
                            remove=None if active else "pill-btn-active",
                        )

                pill_box = ui.element("div").classes("w-full").style(
                    "display:flex;gap:8px;flex-wrap:wrap"
                )
                with pill_box:
                    for option in ("Actualización", "Inserción", "Consulta"):
                        pill_refs[option] = ui.button(
                            option,
                            on_click=lambda v=option: select_tipo(v),
                        ).props("flat no-caps unelevated dense").classes("pill-btn")
                select_tipo("Actualización")

                ui.label("Nodos involucrados").style(
                    "font-size:12px;font-weight:700;color:var(--muted)"
                )
                nodos = (
                    ui.number(value=3, min=1, max=10)
                    .props("outlined dense")
                    .classes("w-full")
                )

                with ui.element("div").classes("w-full").style(
                    "display:flex;align-items:center;justify-content:space-between;gap:12px;"
                    "padding-top:14px;border-top:1px solid var(--border)"
                ):
                    rollback = ui.checkbox("Forzar ROLLBACK en la transacción")
                    ui.button(
                        "Ejecutar simulación",
                        on_click=lambda: simulate(
                            tipo_state["value"], int(nodos.value or 3), bool(rollback.value)
                        ),
                    ).classes("primary-btn").style("margin-top:0").props("no-caps unelevated")
            else:
                alert(
                    "Su rol puede consultar el historial y el modelo 2PC, pero no "
                    "ejecutar simulaciones de transacciones.",
                    "info",
                )
                stat_line("Protocolo", "Confirmación de dos fases (2PC)")
                stat_line("Modo", "Solo lectura")
        with card("Fases del protocolo (modelo)", "Confirmación de dos fases — simulación"):
            timeline(
                [
                    ("Fase 1", "El coordinador envía PREPARE a todos los nodos."),
                    ("Fase 2", "Cada nodo confirma si puede ejecutar la operación."),
                    ("Decisión", "Si todos confirman, el coordinador envía COMMIT."),
                    ("Rollback", "Si un nodo falla, se envía ROLLBACK a todos."),
                ]
            )
            ui.html(
                '<div class="phase-flow"><div class="phase">PREPARE</div>'
                '<span class="arrow">→</span><div class="phase">COMMIT</div>'
                '<span class="arrow">→</span><div class="phase">FIN</div></div>'
            )

    with card("Historial de transacciones", "Últimos registros"):
        table(
            ["Código", "Tipo", "Nodos", "Estado", "Inicio", "Fin", "Detalle"],
            [
                [
                    t["codigo"],
                    t["tipo"],
                    t["nodos_involucrados"],
                    raw(badge_html(t["estado"])),
                    fmt_date(t["iniciada_en"], with_time=True),
                    fmt_date(t["finalizada_en"], with_time=True),
                    t.get("detalle") or "—",
                ]
                for t in transactions
            ],
        )


async def render_concurrency(user: dict) -> None:
    data = await api().get("/infrastructure/concurrency")
    page_intro(
        "Simulación de bloqueos y control de concurrencia sobre las operaciones de "
        "matrícula. Se aplican bloqueos compartidos para evitar condiciones de carrera."
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "La secuencia de bloqueo es ilustrativa; los bloqueos reales aplicados en "
        "matrícula usan SELECT ... FOR UPDATE sobre la base de datos única."
    )
    kpis(
        [
            ("Registros bloqueados", data["registros_bloqueados"], "Detalles de matrícula activos"),
            ("Pasos", len(data["pasos"]), "Secuencia de bloqueo"),
            ("Interbloqueos", 0, "Detección automática"),
            ("Estado", "Sin conflictos", "Última simulación"),
        ]
    )
    with grid("grid-2"):
        with card("Secuencia de bloqueo", "Control de concurrencia"):
            timeline([(f"Paso {i + 1}", step) for i, step in enumerate(data["pasos"])])
        with card("Resultado", "Última simulación"):
            alert(data["mensaje"], "success")
            alert(
                "El bloqueo compartido se libera al confirmar o revertir la transacción. "
                "Las matrículas confirmadas no pueden modificarse.",
                "warning",
            )
            ui.button(
                "Volver a simular",
                on_click=lambda: ui.navigate.to("/app/concurrency"),
            ).classes("secondary-btn").props("no-caps")


async def render_queries(user: dict) -> None:
    page_intro(
        "Ejecute consultas SELECT/WITH sobre el esquema distribuido. Las consultas "
        "globales combinan fragmentos de estudiantes, matrículas y calificaciones."
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "Las consultas se ejecutan sobre la base de datos única; la integración de "
        "fragmentos es parte del modelo simulado, no una consulta distribuida real."
    )
    with card("Editor SQL", "Solo se permiten consultas de lectura (simulación)"):
        sql = ui.textarea(
            "Consulta",
            value=(
                "SELECT e.codigo, u.nombre, m.nombre AS materia, d.nota_final\n"
                "FROM estudiante e\n"
                "JOIN usuario u ON u.id_usuario = e.id_usuario\n"
                "JOIN matricula mt ON mt.id_estudiante = e.id_estudiante\n"
                "JOIN detalle_matricula d ON d.id_matricula = mt.id_matricula\n"
                "JOIN grupo g ON g.id_grupo = d.id_grupo\n"
                "JOIN materia m ON m.id_materia = g.id_materia\n"
                "ORDER BY u.nombre, m.nombre;"
            ),
        ).classes("sql-box").props("outlined")
        result = ui.column().classes("w-full")

        async def run_query() -> None:
            result.clear()
            try:
                data = await api().post("/infrastructure/query", {"sql": sql.value})
                with result:
                    ui.html(f'<div class="alert success">{esc(data["mensaje"])}</div>')
                    if data["filas"]:
                        table(data["columnas"], [[row.get(c) for c in data["columnas"]] for row in data["filas"]])
                    else:
                        empty("La consulta no devolvió filas.")
            except ApiError as exc:
                with result:
                    alert(exc.detail, "danger")

        with ui.element("div").classes("mini-actions"):
            ui.button("Ejecutar consulta", on_click=run_query).classes("primary-btn").props(
                "no-caps unelevated"
            )
            ui.button(
                "Consultar matrículas",
                on_click=lambda: (
                    sql.set_value(
                        "SELECT m.id_matricula, u.nombre, p.nombre AS periodo, m.estado, m.total_creditos "
                        "FROM matricula m JOIN estudiante e ON e.id_estudiante = m.id_estudiante "
                        "JOIN usuario u ON u.id_usuario = e.id_usuario "
                        "JOIN periodo_academico p ON p.id_periodo = m.id_periodo ORDER BY m.id_matricula;"
                    )
                ),
            ).classes("secondary-btn").props("no-caps")
            ui.button(
                "Consultar nodos",
                on_click=lambda: sql.set_value("SELECT nombre, estado, latencia_ms, replicacion_pct FROM nodo ORDER BY id_nodo;"),
            ).classes("secondary-btn").props("no-caps")
        result


async def render_recovery(user: dict) -> None:
    logs = await api().get("/infrastructure/logs")
    page_intro(
        "Registro de eventos del sistema. Los logs permiten reconstruir la actividad "
        "y detectar fallos de nodos, transacciones y procesos de matrícula."
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "La estrategia de recuperación descrita es un modelo teórico de tolerancia "
        "a fallos; no existe conmutación automática de nodos en esta simulación."
    )
    kpis(
        [
            ("Eventos", len(logs), "Últimos registros"),
            ("INFO", sum(1 for log in logs if log["nivel"] == "INFO"), "Operaciones normales"),
            ("WARNING", sum(1 for log in logs if log["nivel"] == "WARNING"), "Eventos a revisar"),
            ("ERROR", sum(1 for log in logs if log["nivel"] == "ERROR"), "Fallos registrados"),
        ]
    )
    with card("Log de eventos", "Orden cronológico inverso"):
        table(
            ["Fecha", "Nivel", "Origen", "Mensaje"],
            [
                [
                    fmt_date(log["fecha"], with_time=True),
                    raw(badge_html(log["nivel"])),
                    log["origen"],
                    log["mensaje"],
                ]
                for log in logs
            ],
            empty_text="No hay eventos registrados.",
        )
    with card("Estrategia de recuperación (modelo teórico)", "Tolerancia a fallos — simulación"):
        timeline(
            [
                ("1. Detección", "El monitor identifica un nodo fuera de línea o una transacción incompleta."),
                ("2. Rollback", "Las transacciones abiertas se revierten para mantener consistencia."),
                ("3. Réplica", "Un nodo en línea asume las consultas de la sede afectada."),
                ("4. Resincronización", "Al volver el nodo, se aplican los logs pendientes."),
            ]
        )
