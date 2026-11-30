"""
Exportación de informes técnicos en Excel (.xlsx) y PDF (.pdf) para NutriMonog.
Distingue claramente entre datos verificados, preliminares/bibliográficos y faltantes.
"""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BASE_DIR = Path(__file__).resolve().parent.parent
LOGO_PATH = BASE_DIR / "assets" / "logo.png"


def export_formulation_excel_bytes(
    formulation_name: str,
    animal_profile: Dict[str, Any],
    evaluation: Dict[str, Any],
    mode_label: str,
    math_summary: str,
    commercial_ref: Optional[Dict[str, Any]],
    digest_records: List[Dict[str, Any]],
    warnings: List[str],
    sources: List[str],
) -> bytes:
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)

    def _add_table(ws, headers: List[str], rows: List[List[Any]]) -> None:
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for r in rows:
            ws.append(r)
        for col_idx in range(1, len(headers) + 1):
            max_len = max(
                len(str(ws.cell(row=ri, column=col_idx).value or ""))
                for ri in range(1, len(rows) + 2)
            )
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 48)

    # Hoja 1: Portada y resumen
    ws1 = wb.active
    ws1.title = "Resumen Técnico"
    ws1.append(["NutriMonog | Laboratorio de Nutrición Animal"])
    ws1["A1"].font = Font(size=14, bold=True, color="1B4332")
    ws1.append(["Eslogan", "Nutrición inteligente, formulación eficiente"])
    ws1.append(["Nombre formulación", formulation_name])
    ws1.append(["Fecha de emisión", datetime.now().strftime("%Y-%m-%d %H:%M")])
    ws1.append(["Método de optimización", mode_label])
    ws1.append(["Descripción matemática", math_summary])
    ws1.append(["Lote (kg)", evaluation.get("batch_kg", 100.0)])
    ws1.append(["Costo por kg (COP/kg)", evaluation.get("costo_cop_kg", 0.0)])
    ws1.append(["Costo total del lote (COP)", evaluation.get("costo_lote_cop", 0.0)])
    if evaluation.get("costo_racion_diaria_cop") is not None:
        ws1.append(["Costo ración diaria (COP/día)", evaluation["costo_racion_diaria_cop"]])
    ws1.append([])
    ws1.append(["DATOS DEL ANIMAL"])
    for k, label in [
        ("especie", "Especie"),
        ("raza_genetica", "Raza/Genética"),
        ("peso_kg", "Peso corporal (kg)"),
        ("edad", "Edad"),
        ("etapa_fisiologica", "Etapa fisiológica"),
        ("sistema_produccion", "Sistema de producción"),
        ("objetivo_productivo", "Objetivo productivo"),
        ("consumo_diario_g", "Consumo diario estimado (g)"),
        ("estado_validacion", "Estado validación perfil"),
    ]:
        ws1.append([label, animal_profile.get(k, "N/D")])
    if commercial_ref:
        ws1.append([])
        ws1.append(["COMPARACIÓN COMERCIAL DE REFERENCIA"])
        ws1.append(["Producto", commercial_ref.get("marca_producto")])
        ws1.append(["Precio referencia (COP/kg)", commercial_ref.get("precio_cop_kg")])
        diff = float(commercial_ref.get("precio_cop_kg", 0)) - float(evaluation.get("costo_cop_kg", 0))
        ws1.append(["Diferencia vs comercial (COP/kg)", round(diff, 2)])
    ws1.column_dimensions["A"].width = 32
    ws1.column_dimensions["B"].width = 65

    # Hoja 2: Ingredientes
    ws2 = wb.create_sheet("Ingredientes y Proporciones")
    ing_rows = [
        [
            r["Ingrediente"],
            r["Categoría"],
            r["Inclusión (%)"],
            r["Cantidad (g/kg)"],
            r["Cantidad lote (kg)"],
            r["Precio (COP/kg)"],
            r["Costo aporte (COP/kg mezcla)"],
            r["Costo lote (COP)"],
            r["Confianza"],
        ]
        for r in evaluation.get("ingredientes", [])
    ]
    _add_table(
        ws2,
        [
            "Ingrediente", "Categoría", "Inclusión (%)", "Cantidad (g/kg)",
            "Cantidad lote (kg)", "Precio (COP/kg)", "Aporte costo (COP/kg)",
            "Costo lote (COP)", "Estado dato",
        ],
        ing_rows,
    )

    # Hoja 3: Composición y cumplimiento
    ws3 = wb.create_sheet("Nutrición y Restricciones")
    nut_rows = []
    for k, info in evaluation.get("nutrientes", {}).items():
        if info.get("valor") is not None:
            val_cell: Any = round(info["valor"], 4)
        elif info.get("valor_parcial") is not None:
            val_cell = f"Parcial: {info['valor_parcial']:.4f} ({info['cobertura_pct']:.1f}% cobertura)"
        else:
            val_cell = "Faltante / Sin dato"
        nut_rows.append([
            info["nutriente"],
            val_cell,
            info["unidad"],
            f"{info['cobertura_pct']:.1f}%",
            info["estado"],
            ", ".join(info["faltantes"]) if info["faltantes"] else "Ninguno",
        ])
    _add_table(
        ws3,
        ["Nutriente", "Valor calculado", "Unidad", "Cobertura datos", "Estado calidad", "Ingredientes sin dato"],
        nut_rows,
    )

    ws4 = wb.create_sheet("Cumplimiento Restricciones")
    comp_rows = [
        [
            c["Nutriente"], c["Mínimo"], c["Máximo"],
            c["Calculado"] if c["Calculado"] is not None else "Sin dato",
            c["Unidad"], c["Estado"], c["Detalle"],
        ]
        for c in evaluation.get("cumplimiento", [])
    ]
    _add_table(ws4, ["Nutriente", "Mínimo", "Máximo", "Calculado", "Unidad", "Estado", "Detalle"], comp_rows)

    ws5 = wb.create_sheet("Digestibilidad y Fuentes")
    dig_rows = [
        [
            d.get("ingrediente_nombre", ""), d.get("especie", ""), d.get("nutriente", ""),
            d.get("valor", ""), d.get("unidad", ""), d.get("tipo_dato", ""),
            d.get("metodo_evaluacion", ""), d.get("fuente", ""), d.get("nivel_confianza", ""),
        ]
        for d in digest_records
    ]
    _add_table(
        ws5,
        ["Ingrediente", "Especie", "Nutriente", "Valor", "Unidad", "Tipo", "Método", "Fuente", "Confianza"],
        dig_rows,
    )

    ws6 = wb.create_sheet("Advertencias y Fuentes")
    adv_rows = [["Advertencia científica", w] for w in warnings] + [["Fuente bibliográfica", s] for s in sources]
    _add_table(ws6, ["Tipo", "Detalle"], adv_rows)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def export_formulation_pdf_bytes(
    formulation_name: str,
    animal_profile: Dict[str, Any],
    evaluation: Dict[str, Any],
    mode_label: str,
    math_summary: str,
    commercial_ref: Optional[Dict[str, Any]],
    digest_records: List[Dict[str, Any]],
    warnings: List[str],
    sources: List[str],
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NutriTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1B4332"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "NutriSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#C89B3C"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "NutriH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1B4332"),
        spaceBefore=10,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "NutriBody",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
    )
    cell_style = ParagraphStyle(
        "NutriCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
    )

    def _p(val: Any) -> Paragraph:
        return Paragraph(xml_escape(str(val if val is not None else "")), cell_style)

    story: List[Any] = []

    # Portada / Encabezado
    if LOGO_PATH.exists():
        try:
            story.append(Image(str(LOGO_PATH), width=2.2 * cm, height=2.2 * cm))
        except Exception:
            pass

    story.append(Paragraph("NutriMonog | Laboratorio de Nutrición Animal", title_style))
    story.append(Paragraph("Nutrición inteligente, formulación eficiente — Informe Técnico de Formulación", subtitle_style))
    story.append(
        Paragraph(
            f"<b>Formulación:</b> {xml_escape(str(formulation_name))}<br/>"
            f"<b>Fecha de emisión:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}<br/>"
            f"<b>Método de optimización:</b> {xml_escape(str(mode_label))}<br/>"
            f"<b>Formulación matemática:</b> {xml_escape(str(math_summary))}",
            body_style,
        )
    )
    story.append(Spacer(1, 8))

    # Datos del animal
    story.append(Paragraph("1. Perfil del Animal y Objetivo Nutricional", h2_style))
    animal_rows = [
        ["Especie / Genética", f"{animal_profile.get('especie', 'N/D')} / {animal_profile.get('raza_genetica', 'N/D')}"],
        ["Peso corporal / Edad", f"{animal_profile.get('peso_kg', 'N/D')} kg | {animal_profile.get('edad', 'N/D')}"],
        ["Etapa / Sistema", f"{animal_profile.get('etapa_fisiologica', 'N/D')} | {animal_profile.get('sistema_produccion', 'N/D')}"],
        ["Objetivo productivo", str(animal_profile.get("objetivo_productivo", "N/D"))],
        ["Consumo diario estimado", f"{animal_profile.get('consumo_diario_g', 'N/D')} g/día"],
        ["Estado validación del perfil", f"{animal_profile.get('estado_validacion', 'Preliminar')}"],
    ]
    t_anim = Table(animal_rows, colWidths=[5.2 * cm, 12.6 * cm])
    t_anim.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5EFE6")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D0C8B8")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(t_anim)

    # Tabla de ingredientes
    story.append(Paragraph("2. Fórmula y Costos por Lote", h2_style))
    ing_table_data = [["Ingrediente", "Inclusión %", "g / kg", "Lote (kg)", "Precio COP/kg", "Aporte COP/kg", "Estado"]]
    for r in evaluation.get("ingredientes", []):
        ing_table_data.append([
            r["Ingrediente"],
            f"{r['Inclusión (%)']:.2f}%",
            f"{r['Cantidad (g/kg)']:.1f}",
            f"{r['Cantidad lote (kg)']:.2f}",
            f"{r['Precio (COP/kg)']:,.0f}",
            f"{r['Costo aporte (COP/kg mezcla)']:,.2f}",
            r["Confianza"],
        ])
    ing_table_data.append([
        "TOTAL",
        f"{evaluation.get('total_proporcion_pct', 100):.2f}%",
        "1000.0",
        f"{evaluation.get('batch_kg', 100):.2f}",
        "—",
        f"{evaluation.get('costo_cop_kg', 0):,.2f}",
        "",
    ])
    t_ing = Table(ing_table_data, colWidths=[4.8 * cm, 2.0 * cm, 1.8 * cm, 2.0 * cm, 2.5 * cm, 2.6 * cm, 2.1 * cm])
    t_ing.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4332")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFE8D8")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (1, 1), (-2, -1), "RIGHT"),
    ]))
    story.append(t_ing)
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"<b>Costo total del lote ({evaluation.get('batch_kg', 100):.1f} kg):</b> {evaluation.get('costo_lote_cop', 0):,.2f} COP | "
            + (
                f"<b>Costo ración diaria:</b> {evaluation['costo_racion_diaria_cop']:,.2f} COP/día"
                if evaluation.get("costo_racion_diaria_cop") is not None
                else ""
            ),
            body_style,
        )
    )

    # Composición nutricional y cumplimiento
    story.append(Paragraph("3. Composición Nutricional Calculada y Control de Calidad", h2_style))
    nut_data = [["Nutriente", "Calculado", "Unidad", "Cobertura", "Estado del dato"]]
    for _, info in evaluation.get("nutrientes", {}).items():
        if info.get("valor") is not None:
            val_txt = f"{info['valor']:.3f}"
        elif info.get("valor_parcial") is not None:
            val_txt = f"Parcial: {info['valor_parcial']:.3f}"
        else:
            val_txt = "Faltante (no estimado)"
        nut_data.append([
            _p(info["nutriente"]),
            _p(val_txt),
            _p(info["unidad"]),
            f"{info['cobertura_pct']:.1f}%",
            _p(info["estado"]),
        ])
    t_nut = Table(nut_data, colWidths=[5.0 * cm, 3.6 * cm, 2.0 * cm, 2.4 * cm, 4.8 * cm])
    t_nut.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2D6A4F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_nut)

    if evaluation.get("cumplimiento"):
        story.append(Paragraph("4. Cumplimiento de Restricciones Nutricionales", h2_style))
        comp_data = [["Nutriente", "Mín", "Máx", "Calculado", "Estado"]]
        for c in evaluation["cumplimiento"]:
            comp_data.append([
                _p(f"{c['Nutriente']} ({c['Unidad']})"),
                str(c["Mínimo"]) if c["Mínimo"] is not None else "—",
                str(c["Máximo"]) if c["Máximo"] is not None else "—",
                str(c["Calculado"]) if c["Calculado"] is not None else "Sin dato completo",
                _p(c["Estado"]),
            ])
        t_comp = Table(comp_data, colWidths=[5.2 * cm, 2.2 * cm, 2.2 * cm, 3.0 * cm, 5.2 * cm])
        t_comp.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4332")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        story.append(t_comp)

    if commercial_ref:
        story.append(Paragraph("5. Comparación con Concentrado Comercial de Referencia", h2_style))
        c_price = float(commercial_ref.get("precio_cop_kg", 0))
        d_price = float(evaluation.get("costo_cop_kg", 0))
        diff = c_price - d_price
        story.append(
            Paragraph(
                f"<b>Referencia comercial:</b> {xml_escape(str(commercial_ref.get('marca_producto')))} — "
                f"{c_price:,.2f} COP/kg (referencia histórica del Excel).<br/>"
                f"<b>Diferencia económica:</b> {'Ahorro de' if diff >= 0 else 'Sobrecosto de'} "
                f"{abs(diff):,.2f} COP/kg frente al concentrado comercial.",
                body_style,
            )
        )

    story.append(Paragraph("6. Digestibilidad Registrada", h2_style))
    if digest_records:
        dig_data = [["Ingrediente", "Especie", "Nutriente", "Valor", "Tipo", "Método / Fuente"]]
        for d in digest_records[:15]:
            dig_data.append([
                _p(d.get("ingrediente_nombre", "")),
                _p(d.get("especie", "")),
                _p(d.get("nutriente", "")),
                f"{d.get('valor', '')} {d.get('unidad', '')}",
                _p(d.get("tipo_dato", "")),
                _p(f"{d.get('metodo_evaluacion', '')} | {d.get('fuente', '')}"),
            ])
        t_dig = Table(dig_data, colWidths=[2.9 * cm, 2.0 * cm, 2.8 * cm, 1.8 * cm, 2.2 * cm, 6.1 * cm])
        t_dig.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2D6A4F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ]))
        story.append(t_dig)
    else:
        story.append(Paragraph("Sin información experimental o bibliográfica de digestibilidad registrada para los ingredientes seleccionados.", body_style))

    story.append(Paragraph("7. Fuentes Bibliográficas, Advertencias y Datos Pendientes", h2_style))
    for w in warnings:
        story.append(Paragraph(f"- <b>Advertencia:</b> {xml_escape(str(w))}", body_style))
    story.append(Spacer(1, 4))
    for s in sources:
        story.append(Paragraph(f"- <b>Fuente:</b> {xml_escape(str(s))}", body_style))

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<b>Autores — Universidad Internacional del Trópico Americano (Medicina Veterinaria y Zootecnia):</b> "
            "Diego Alejendro Bello Gonzales · Sara Sofia Montealegre Quibay · Juan Emanuel Paez Arias",
            cell_style,
        )
    )

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
