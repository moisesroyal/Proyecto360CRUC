"""Sección administrativa: infrastructure."""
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


async def render_infrastructure(user: dict) -> None:
    nodes = await api().get("/infrastructure/nodes")
    online = sum(1 for n in nodes if n["estado"] == "online")
    avg_latency = round(sum(n["latencia_ms"] for n in nodes) / len(nodes), 1) if nodes else 0
    avg_repl = round(sum(n["replicacion_pct"] for n in nodes) / len(nodes), 1) if nodes else 0
    can_manage = can(user, "infraestructura", "A")
    page_intro(
        "Monitoreo de los nodos que componen la base de datos distribuida. "
        + (
            "Puede alternar la disponibilidad de cada nodo para simular fallos."
            if can_manage
            else "Esta vista es de solo lectura para su rol."
        )
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "Los nodos y sus estados son un modelo lógico de la topología universitaria; "
        "no representan procesos reales corriendo en cada sede."
    )
    kpis(
        [
            ("Nodos en línea", f"{online}/{len(nodes)}", "Disponibilidad de la red"),
            ("Latencia promedio", f"{avg_latency} ms", "Entre sedes"),
            ("Replicación promedio", f"{avg_repl}%", "Sincronización de réplicas"),
            ("Nodos fuera de línea", len(nodes) - online, "Requieren atención"),
        ]
    )

    async def toggle_node(node_id: int) -> None:
        try:
            await api().post(f"/infrastructure/nodes/{node_id}/toggle")
            ui.notify("Estado del nodo actualizado.", type="positive")
            ui.navigate.to("/app/infrastructure")
        except ApiError as exc:
            ui.notify(exc.detail, type="negative")

    with grid("grid-2"):
        with card("Mapa de la red", "Latencia por nodo"):
            _map(nodes)
        with card("Acciones de infraestructura", "Simulación de fallos"):
            if can_manage:
                alert(
                    "Al desconectar un nodo se detiene la replicación y los enlaces se "
                    "marcan como degradados.",
                    "warning",
                )
                for node in nodes:
                    entity_row(
                        f"{node['nombre']} · {node['estado']}",
                        f"{node['host']} · {node['latencia_ms']} ms · réplica {node['replicacion_pct']}%",
                        [
                            (
                                "Conectar" if node["estado"] == "offline" else "Desconectar",
                                partial(toggle_node, node["id_nodo"]),
                                "ok" if node["estado"] == "offline" else "danger",
                            )
                        ],
                    )
            else:
                alert(
                    "Su rol puede consultar el estado de la infraestructura, pero no "
                    "simular fallos ni modificar nodos.",
                    "info",
                )
                for node in nodes:
                    entity_row(
                        f"{node['nombre']} · {node['estado']}",
                        f"{node['host']} · {node['latencia_ms']} ms · réplica {node['replicacion_pct']}%",
                    )

    with card("Detalle de nodos", "Información técnica"):
        table(
            ["Nodo", "Rol", "Host", "Estado", "Latencia", "Replicación", "Última sincronización"],
            [
                [
                    n["nombre"],
                    n["rol"],
                    n["host"],
                    raw(badge_html(n["estado"])),
                    f"{n['latencia_ms']} ms",
                    f"{n['replicacion_pct']}%",
                    fmt_date(n.get("ultima_sincronizacion"), with_time=True),
                ]
                for n in nodes
            ],
        )


async def render_replication(user: dict) -> None:
    data = await api().get("/infrastructure/replication")
    nodes = data["nodos"]
    links = data["enlaces"]
    page_intro(
        "Topología de replicación entre las sedes de Panamá, Coclé y Veraguas, "
        "con el estado de cada enlace de comunicación."
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "La replicación es una simulación lógica: los enlaces y porcentajes se "
        "calculan en el backend sobre una única base de datos, sin sincronización real."
    )
    kpis(
        [
            ("Réplicas activas", sum(1 for n in nodes if n["estado"] == "online"), "Nodos operativos"),
            ("Enlaces", len(links), "Conexiones entre sedes"),
            ("Enlaces degradados", sum(1 for l in links if l["estado"] != "Conectado"), "Requieren revisión"),
            ("Replicación activa", "Sí" if data["replicacion_activa"] else "No", "Estado global"),
        ]
    )
    if not data["replicacion_activa"]:
        alert("La replicación está degradada. Verifique los nodos fuera de línea.", "danger")
    else:
        alert("Todos los nodos están en línea y la replicación se encuentra activa.", "success")

    with grid("grid-2"):
        with card("Enlaces de red", "Latencia y estado"):
            table(
                ["Origen", "Destino", "Latencia", "Estado"],
                [
                    [
                        link["origen"],
                        link["destino"],
                        f"{link['latencia_ms']} ms",
                        raw(badge_html(link["estado"])),
                    ]
                    for link in links
                ],
            )
        with card("Réplicas", "Sincronización por nodo"):
            for node in nodes:
                with ui.element("div").style("margin-bottom:14px"):
                    with ui.element("div").classes("entity-row").style("border-bottom:0;padding-bottom:4px"):
                        ui.label(node["nombre"]).style("font-size:13px;font-weight:700")
                        badge(node["estado"])
                    progress(node["replicacion_pct"])
                    ui.label(f"{node['replicacion_pct']}% sincronizado").style(
                        "font-size:11px;color:var(--muted)"
                    )
    with card("Estrategia de replicación", "Catálogo y matrícula"):
        alert(
            "Modelo lógico de replicación: Panamá mantendría el catálogo institucional "
            "y las sedes regionales replicarían matrícula y calificaciones. En esta "
            "simulación no hay propagación real de datos entre nodos ni 2PC efectivo; "
            "todo reside en una sola base de datos.",
            "warning",
        )


async def render_architecture(user: dict) -> None:
    dictionary = await api().get("/infrastructure/data-dictionary")
    total_columns = sum(len(t["columnas"]) for t in dictionary)
    total_fks = sum(
        1 for t in dictionary for c in t["columnas"] if c.get("fk")
    )
    page_intro(
        "Diccionario de datos generado desde el modelo SQLAlchemy. Describe tablas, "
        "claves primarias, claves foráneas y tipos de datos."
    )
    kpis(
        [
            ("Tablas", len(dictionary), "Entidades del modelo"),
            ("Columnas", total_columns, "Atributos documentados"),
            ("Claves foráneas", total_fks, "Relaciones entre tablas"),
            ("Motor", "PostgreSQL", "SQLAlchemy + Alembic"),
        ]
    )
    for entry in dictionary:
        with ui.expansion(
            f"{entry['tabla']} · {len(entry['columnas'])} columnas",
            value=entry["tabla"] in {"usuario", "estudiante", "matricula"},
        ).classes("card").style("margin-bottom:10px"):
            ui.html(
                f"<div style='margin-bottom:10px;color:var(--muted);font-size:11px'>"
                f"Clave primaria: <strong>{esc(', '.join(entry['pk'])) or '—'}</strong></div>"
            )
            table(
                ["Columna", "Tipo", "Nulable", "PK", "FK"],
                [
                    [
                        c["nombre"],
                        c["tipo"],
                        "Sí" if c["nulable"] else "No",
                        raw('<span class="badge blue">PK</span>') if c["pk"] else "—",
                        c.get("fk") or "—",
                    ]
                    for c in entry["columnas"]
                ],
            )


async def render_data(user: dict) -> None:
    data = await api().get("/infrastructure/fragmentation")
    page_intro(
        "Distribución de los datos entre sedes. La matrícula se fragmenta de forma "
        "horizontal y el catálogo académico se replica desde Panamá."
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "Fragmentación y replicación son un modelo lógico: los fragmentos se "
        "calculan por sede sobre una única base de datos compartida."
    )
    total_students = sum(f["estudiantes"] for f in data["fragmentos"])
    total_groups = sum(f["grupos"] for f in data["fragmentos"])
    kpis(
        [
            ("Fragmentos", len(data["fragmentos"]), "Particiones horizontales"),
            ("Estudiantes distribuidos", total_students, "Suma de fragmentos"),
            ("Grupos distribuidos", total_groups, "Oferta por sede"),
            ("Réplicas", len(data["replicas"]), "Copias del catálogo"),
        ]
    )
    with grid("grid-3"):
        for fragment in data["fragmentos"]:
            with card(
                fragment["sede"],
                fragment["fragmento"],
                f"{fragment['estudiantes']} estudiantes",
            ):
                stat_line("Estudiantes", fragment["estudiantes"])
                stat_line("Grupos", fragment["grupos"])
                stat_line("Estrategia", fragment["estrategia"])
    with grid("grid-2"):
        with card("Réplicas", "Copias mantenidas"):
            for replica in data["replicas"]:
                ui.html(f'<div class="alert success">{esc(replica)}</div>')
        with card("Estrategias de distribución", "Diseño de la base distribuida"):
            for strategy in data["estrategias"]:
                ui.html(
                    f'<div class="fragment-card"><strong>{esc(strategy["tipo"])}</strong>'
                    f'<p>{esc(strategy["descripcion"])}</p></div>'
                )


async def render_fragmentation(user: dict) -> None:
    data = await api().get("/infrastructure/fragmentation")
    page_intro(
        "Detalle de la fragmentación horizontal por sede y de las estrategias "
        "de distribución aplicadas al esquema académico."
    )
    with ui.element("div").classes("mini-actions"):
        sim_badge()
    sim_notice(
        "La fragmentación es una simulación lógica con fines académicos: no existen "
        "fragmentos físicos ni consultas distribuidas reales."
    )
    with card("Fragmentos horizontales", "Estudiantes y grupos por sede"):
        table(
            ["Sede", "Fragmento", "Estudiantes", "Grupos", "Estrategia"],
            [
                [
                    f["sede"],
                    f["fragmento"],
                    f["estudiantes"],
                    f["grupos"],
                    f["estrategia"],
                ]
                for f in data["fragmentos"]
            ],
        )
    with grid("grid-3"):
        for strategy in data["estrategias"]:
            with card(strategy["tipo"], "Estrategia de distribución"):
                ui.html(f"<p style='color:var(--muted);font-size:12px;line-height:1.6'>{esc(strategy['descripcion'])}</p>")
    with card("Réplicas del catálogo", "Sincronización"):
        for replica in data["replicas"]:
            ui.html(f'<div class="alert success">{esc(replica)}</div>')
        alert(
            "En esta simulación, la fragmentación es solo un modelo lógico: cada "
            "sede consultaría localmente sus datos y las consultas globales "
            "integrarían los fragmentos. Actualmente todo reside en una sola BD.",
            "warning",
        )
