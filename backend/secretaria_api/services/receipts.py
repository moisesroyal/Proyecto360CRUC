"""Generación del recibo de matrícula en PDF."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ..core.config import settings
from ..models import Matricula

PRIMARY = colors.HexColor("#173a63")
ACCENT = colors.HexColor("#1e88e5")
MUTED = colors.HexColor("#64748b")
LIGHT = colors.HexColor("#eef4fb")
BORDER = colors.HexColor("#d7e1ee")


def _fmt_date(value) -> str:
    if not value:
        return "-"
    if isinstance(value, (date, datetime)):
        return value.strftime("%d/%m/%Y")
    return str(value)


def _fmt_money(value) -> str:
    return f"B/. {float(value or 0):,.2f}"


def _text(value, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(value if value is not None else "-")), style)


def receipt_data(matricula: Matricula) -> dict:
    estudiante = matricula.estudiante
    usuario = estudiante.usuario
    periodo = matricula.periodo
    anio = matricula.fecha.year if matricula.fecha else date.today().year
    pagos = list(matricula.pagos)
    total_abonado = sum(
        (Decimal(str(pago.monto)) for pago in pagos if pago.estado == "pagado"),
        Decimal("0"),
    )
    arancel = (
        Decimal(str(pagos[0].monto))
        if pagos
        else Decimal(str(settings.matricula_fee))
    )
    detalles = []
    for detalle in matricula.detalles:
        grupo = detalle.grupo
        horarios = "; ".join(
            f"{h.dia_semana} {h.hora_inicio.strftime('%H:%M')}-{h.hora_fin.strftime('%H:%M')}"
            for h in grupo.horarios
        )
        detalles.append(
            {
                "codigo": grupo.materia.codigo if grupo.materia else "-",
                "materia": grupo.materia.nombre if grupo.materia else "-",
                "grupo": grupo.codigo,
                "creditos": grupo.materia.creditos if grupo.materia else 0,
                "horarios": horarios or "-",
                "profesor": (
                    grupo.profesor.usuario.nombre
                    if grupo.profesor and grupo.profesor.usuario
                    else "Por asignar"
                ),
                "sede": grupo.sede.nombre if grupo.sede else "-",
                "estado": detalle.estado,
                "nota_final": (
                    float(detalle.nota_final) if detalle.nota_final is not None else None
                ),
            }
        )
    return {
        "numero_recibo": f"REC-{anio}-{matricula.id_matricula:05d}",
        "fecha_emision": _fmt_date(matricula.fecha),
        "estado": matricula.estado,
        "total_creditos": matricula.total_creditos,
        "arancel": float(arancel),
        "total_abonado": float(total_abonado),
        "saldo": float(max(arancel - total_abonado, Decimal("0"))),
        "estudiante": {
            "nombre": usuario.nombre,
            "cedula": usuario.cedula,
            "email": usuario.email,
            "telefono": usuario.telefono,
            "codigo": estudiante.codigo,
            "carrera": estudiante.carrera.nombre if estudiante.carrera else "-",
            "plan": estudiante.plan.nombre if estudiante.plan else "-",
            "indice": float(estudiante.indice_academico or 0),
            "anio_ingreso": estudiante.anio_ingreso,
            "sede": usuario.sede.nombre if usuario.sede else "-",
            "estado": estudiante.estado,
        },
        "periodo": {
            "nombre": periodo.nombre if periodo else "-",
            "inicio": _fmt_date(periodo.fecha_inicio) if periodo else "-",
            "fin": _fmt_date(periodo.fecha_fin) if periodo else "-",
            "max_creditos": periodo.max_creditos if periodo else 0,
        },
        "detalles": detalles,
        "pagos": [
            {
                "referencia": pago.referencia or "-",
                "metodo": pago.metodo,
                "fecha": _fmt_date(pago.fecha),
                "estado": pago.estado,
                "monto": float(pago.monto),
            }
            for pago in pagos
        ],
    }


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "Universidad Distribuida 360° · Secretaría Virtual")
    canvas.drawRightString(letter[0] - 18 * mm, 10 * mm, f"Página {doc.page}")
    canvas.restoreState()


def render_receipt_pdf(data: dict) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"Recibo {data['numero_recibo']}",
        author="Secretaría Virtual Académica",
    )
    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "receipt_title",
        parent=base["Title"],
        fontSize=17,
        leading=20,
        textColor=PRIMARY,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "receipt_subtitle",
        parent=base["Normal"],
        fontSize=9,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "receipt_section",
        parent=base["Heading2"],
        fontSize=11,
        textColor=ACCENT,
        spaceBefore=8,
        spaceAfter=4,
    )
    label_style = ParagraphStyle(
        "receipt_label", parent=base["Normal"], fontSize=8, textColor=MUTED
    )
    value_style = ParagraphStyle(
        "receipt_value", parent=base["Normal"], fontSize=8.5, textColor=PRIMARY
    )
    cell_style = ParagraphStyle(
        "receipt_cell", parent=base["Normal"], fontSize=7.5, leading=9.5
    )
    header_cell_style = ParagraphStyle(
        "receipt_header_cell",
        parent=base["Normal"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.white,
    )
    note_style = ParagraphStyle(
        "receipt_note", parent=base["Normal"], fontSize=7.5, textColor=MUTED, leading=10
    )

    ancho = doc.width
    story = [
        _text("UNIVERSIDAD DISTRIBUIDA 360°", title_style),
        _text("Secretaría Virtual Académica · Centro Regional Universitario de Coclé", subtitle_style),
    ]

    encabezado = Table(
        [[_text(f"RECIBO DE MATRÍCULA · {data['numero_recibo']}", value_style)]],
        colWidths=[ancho],
    )
    encabezado.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([encabezado, Spacer(1, 4 * mm)])

    est = data["estudiante"]
    per = data["periodo"]
    story.append(_text("1. Datos del estudiante", section_style))
    filas_estudiante = [
        [
            _text("Nombre", label_style),
            _text(est["nombre"], value_style),
            _text("Cédula", label_style),
            _text(est["cedula"], value_style),
        ],
        [
            _text("Código", label_style),
            _text(est["codigo"], value_style),
            _text("Correo", label_style),
            _text(est["email"], value_style),
        ],
        [
            _text("Carrera", label_style),
            _text(est["carrera"], value_style),
            _text("Plan", label_style),
            _text(est["plan"], value_style),
        ],
        [
            _text("Sede", label_style),
            _text(est["sede"], value_style),
            _text("Teléfono", label_style),
            _text(est["telefono"], value_style),
        ],
        [
            _text("Índice", label_style),
            _text(est["indice"], value_style),
            _text("Año de ingreso", label_style),
            _text(est["anio_ingreso"], value_style),
        ],
        [
            _text("Período", label_style),
            _text(per["nombre"], value_style),
            _text("Vigencia", label_style),
            _text(f"{per['inicio']} al {per['fin']}", value_style),
        ],
    ]
    tabla_estudiante = Table(
        filas_estudiante,
        colWidths=[26 * mm, 64 * mm, 28 * mm, ancho - 118 * mm],
    )
    tabla_estudiante.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tabla_estudiante)

    story.append(_text("2. Asignaturas matriculadas", section_style))
    filas_materias = [
        [
            _text("Cód.", header_cell_style),
            _text("Materia", header_cell_style),
            _text("Grupo", header_cell_style),
            _text("Créd.", header_cell_style),
            _text("Horario", header_cell_style),
            _text("Docente", header_cell_style),
            _text("Estado", header_cell_style),
        ]
    ]
    for detalle in data["detalles"]:
        filas_materias.append(
            [
                _text(detalle["codigo"], cell_style),
                _text(detalle["materia"], cell_style),
                _text(detalle["grupo"], cell_style),
                _text(detalle["creditos"], cell_style),
                _text(detalle["horarios"], cell_style),
                _text(detalle["profesor"], cell_style),
                _text(detalle["estado"], cell_style),
            ]
        )
    tabla_materias = Table(
        filas_materias,
        colWidths=[18 * mm, 46 * mm, 18 * mm, 12 * mm, 40 * mm, 34 * mm, 12 * mm],
        repeatRows=1,
    )
    tabla_materias.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tabla_materias)

    story.append(_text("3. Información de pago", section_style))
    filas_pagos = [
        [
            _text("Referencia", header_cell_style),
            _text("Método", header_cell_style),
            _text("Fecha", header_cell_style),
            _text("Estado", header_cell_style),
            _text("Monto", header_cell_style),
        ]
    ]
    for pago in data["pagos"]:
        filas_pagos.append(
            [
                _text(pago["referencia"], cell_style),
                _text(pago["metodo"], cell_style),
                _text(pago["fecha"], cell_style),
                _text(pago["estado"], cell_style),
                _text(_fmt_money(pago["monto"]), cell_style),
            ]
        )
    tabla_pagos = Table(
        filas_pagos,
        colWidths=[45 * mm, 32 * mm, 28 * mm, 30 * mm, ancho - 135 * mm],
        repeatRows=1,
    )
    tabla_pagos.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tabla_pagos)

    story.append(Spacer(1, 4 * mm))
    resumen = [
        [_text("Total de créditos", label_style), _text(data["total_creditos"], value_style)],
        [_text("Arancel de matrícula", label_style), _text(_fmt_money(data["arancel"]), value_style)],
        [_text("Total abonado", label_style), _text(_fmt_money(data["total_abonado"]), value_style)],
        [_text("Saldo pendiente", label_style), _text(_fmt_money(data["saldo"]), value_style)],
        [_text("Estado de la matrícula", label_style), _text(data["estado"], value_style)],
    ]
    tabla_resumen = Table(resumen, colWidths=[60 * mm, ancho - 60 * mm])
    tabla_resumen.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.6, ACCENT),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tabla_resumen)
    story.append(Spacer(1, 5 * mm))
    story.append(
        _text(
            "Documento generado automáticamente por la Secretaría Virtual Académica. "
            "Corresponde a una simulación académica y no constituye un comprobante fiscal.",
            note_style,
        )
    )

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
