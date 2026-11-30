"""
Módulo 5: Comparador de dietas.
Compara:
1. Nuestra dieta formulada (historial o última corrida)
2. La dieta original del Excel
3. Un concentrado comercial (referencia histórica del Excel o composición manual ingresada)
Nunca atribuye aportes nutricionales a concentrados cuando solo se conoce el precio.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.database import add_or_update_concentrado, get_concentrados, get_formulaciones, get_ingredientes, get_perfil_activo
from utils.calculations import evaluate_baseline_excel_diet
from utils.ui_helpers import format_species, render_module_header


def _extract_nut(nut_dict: Dict[str, Any], key: str) -> Optional[float]:
    info = nut_dict.get(key, {})
    return info.get("valor")


def _fmt_nut_cell(nut_dict: Dict[str, Any], key: str, suf: str = "") -> str:
    info = nut_dict.get(key, {})
    val = info.get("valor")
    if val is not None:
        return f"{val:,.2f} {suf}".strip()
    val_p = info.get("valor_parcial")
    cov = info.get("cobertura_pct")
    if val_p is not None and cov is not None:
        return f"Parcial: {val_p:,.2f} {suf} ({cov:.0f}% datos)".strip()
    return "Sin dato declarado"


def render() -> None:
    render_module_header(
        "Comparador de Dietas",
        "Contraste económico y nutricional entre la dieta formulada, la fórmula original del Excel y concentrados comerciales.",
        icon="⚖️",
    )

    perfil = get_perfil_activo()
    consumo_g = float(perfil.get("consumo_diario_g") or 80.0) if perfil else 80.0
    ingredientes = get_ingredientes()
    baseline = evaluate_baseline_excel_diet(ingredientes, animal_profile=perfil, batch_kg=100.0)
    formulaciones = get_formulaciones()
    concentrados = get_concentrados()

    c1, c2, c3 = st.columns(3)

    # 1. Dieta formulada
    with c1:
        st.markdown("#### 1. Dieta formulada")
        opt_payload = st.session_state.get("last_opt_payload")
        form_options: Dict[str, Any] = {}
        if opt_payload and opt_payload["result"].feasible:
            form_options[f"Última sesión: {opt_payload['name']}"] = ("session", opt_payload)
        for f in formulaciones:
            form_options[f"#{f['id']} — {f['nombre']} ({f['fecha'][:10]})"] = ("db", f)

        if form_options:
            sel_form = st.selectbox("Seleccionar dieta formulada", list(form_options.keys()))
            src_type, src_obj = form_options[sel_form]
            if src_type == "session":
                ev_f = src_obj["result"].evaluation
                d1_name = src_obj["name"]
                d1_price = float(ev_f["costo_cop_kg"])
                d1_nuts = ev_f["nutrientes"]
                d1_comp = ev_f["cumplimiento"]
            else:
                d1_name = src_obj["nombre"]
                d1_price = float(src_obj["costo_cop_kg"])
                d1_nuts = json.loads(src_obj["resultados_nutricionales_json"])
                d1_comp = json.loads(src_obj["restricciones_json"])
        else:
            st.info("No hay dieta formulada guardada ni en sesión; use el Formulador inteligente para comparar una nueva dieta.")
            d1_name = "Sin dieta formulada"
            d1_price = None
            d1_nuts = {}
            d1_comp = []

    # 2. Dieta original Excel
    with c2:
        st.markdown("#### 2. Dieta original del Excel")
        if baseline:
            d2_name = "Fórmula original Excel (1,000 g)"
            d2_price = float(baseline["costo_cop_kg"])
            d2_nuts = baseline["nutrientes"]
            d2_comp = baseline["cumplimiento"]
            st.metric("Costo original Excel", f"{d2_price:,.3f} COP/kg")
        else:
            d2_name = "No disponible"
            d2_price = None
            d2_nuts = {}
            d2_comp = []

    # 3. Concentrado comercial / genérico
    with c3:
        st.markdown("#### 3. Concentrado comercial")
        conc_mode = st.radio(
            "Fuente comercial",
            ["Seleccionar del Excel/BD", "Ingresar concentrado genérico manual"],
            horizontal=False,
        )
        d3_known_comp = False
        d3_nuts: Dict[str, Any] = {}

        if conc_mode == "Seleccionar del Excel/BD" and concentrados:
            conc_map = {f"#{c['id']} — {format_species(c['especie_etapa'])} — {c['marca_producto']} ({c['precio_cop_kg']:,.0f} COP/kg)": c for c in concentrados}
            sel_c = st.selectbox("Producto comercial", list(conc_map.keys()))
            c_obj = conc_map[sel_c]
            d3_name = c_obj["marca_producto"]
            d3_price = float(c_obj["precio_cop_kg"])
            d3_known_comp = bool(c_obj.get("composicion_conocida"))
            if d3_known_comp:
                d3_nuts = {
                    "proteina_cruda": {"valor": c_obj.get("proteina_declarada")},
                    "energia_metabolizable": {"valor": c_obj.get("energia_declarada")},
                    "fibra_cruda": {"valor": c_obj.get("fibra_declarada")},
                    "calcio": {"valor": c_obj.get("calcio_declarado")},
                    "fosforo_total": {"valor": c_obj.get("fosforo_declarado")},
                }
            else:
                st.caption("Solo se conoce el precio histórico del Excel. No se atribuyen nutrientes sin etiqueta.")
        else:
            with st.form("form_manual_conc"):
                m_nombre = st.text_input("Nombre comercial / genérico", value="Concentrado comercial genérico")
                m_especie = st.text_input("Especie / etapa", value=perfil["especie"] if perfil else "Gallinas")
                m_precio = st.number_input("Precio (COP/kg)", min_value=0.0, value=1950.0, step=50.0)
                m_pc = st.number_input("Proteína declarada (%)", min_value=0.0, max_value=60.0, value=16.0, step=0.5)
                m_em = st.number_input("Energía declarada (kcal/kg)", min_value=0.0, max_value=5000.0, value=2800.0, step=50.0)
                m_fib = st.number_input("Fibra máx (%)", min_value=0.0, max_value=30.0, value=5.0, step=0.5)
                m_ca = st.number_input("Calcio (%)", min_value=0.0, max_value=10.0, value=0.9, step=0.05)
                m_p = st.number_input("Fósforo (%)", min_value=0.0, max_value=5.0, value=0.45, step=0.05)
                save_c = st.form_submit_button("Usar / guardar concentrado manual")
                if save_c:
                    add_or_update_concentrado(
                        {
                            "especie_etapa": m_especie,
                            "marca_producto": m_nombre,
                            "presentacion_texto": "1 kg (manual)",
                            "peso_kg": 1.0,
                            "precio_total_cop": m_precio,
                            "proteina_declarada": m_pc,
                            "energia_declarada": m_em,
                            "fibra_declarada": m_fib,
                            "calcio_declarado": m_ca,
                            "fosforo_declarado": m_p,
                            "composicion_conocida": 1,
                            "es_referencia_historica": 0,
                            "notas": "Composición ingresada manualmente por el usuario.",
                        }
                    )
                    st.success("Concentrado manual guardado en la base de datos.")
                    st.rerun()
            d3_name = m_nombre
            d3_price = m_precio
            d3_known_comp = True
            d3_nuts = {
                "proteina_cruda": {"valor": m_pc},
                "energia_metabolizable": {"valor": m_em},
                "fibra_cruda": {"valor": m_fib},
                "calcio": {"valor": m_ca},
                "fosforo_total": {"valor": m_p},
            }

    st.divider()
    st.markdown(f"#### Tabla comparativa (Consumo diario de referencia: {consumo_g:.1f} g/día)")

    def _fmt_num(v: Optional[float], suf: str = "") -> str:
        if v is None:
            return "Sin dato declarado"
        return f"{v:,.2f} {suf}".strip()

    def _racion_cost(p: Optional[float]) -> Optional[float]:
        return (p * consumo_g / 1000.0) if p is not None else None

    def _comp_summary(comp_list) -> str:
        if not comp_list:
            return "Sin evaluar"
        ok = sum(1 for c in comp_list if c.get("Cumple"))
        return f"{ok}/{len(comp_list)} objetivos"

    rows = [
        {
            "Indicador": "Precio por kilogramo (COP/kg)",
            d1_name: _fmt_num(d1_price, "COP"),
            d2_name: _fmt_num(d2_price, "COP"),
            d3_name: _fmt_num(d3_price, "COP"),
        },
        {
            "Indicador": f"Costo por ración diaria ({consumo_g:.0f} g)",
            d1_name: _fmt_num(_racion_cost(d1_price), "COP"),
            d2_name: _fmt_num(_racion_cost(d2_price), "COP"),
            d3_name: _fmt_num(_racion_cost(d3_price), "COP"),
        },
        {
            "Indicador": "Proteína cruda (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "proteina_cruda", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "proteina_cruda", "%"),
            d3_name: _fmt_num(_extract_nut(d3_nuts, "proteina_cruda"), "%") if d3_known_comp else "Sin datos declarados (solo precio)",
        },
        {
            "Indicador": "Energía metabolizable (kcal/kg)",
            d1_name: _fmt_nut_cell(d1_nuts, "energia_metabolizable", "kcal/kg"),
            d2_name: _fmt_nut_cell(d2_nuts, "energia_metabolizable", "kcal/kg"),
            d3_name: _fmt_num(_extract_nut(d3_nuts, "energia_metabolizable"), "kcal/kg") if d3_known_comp else "Sin datos declarados (solo precio)",
        },
        {
            "Indicador": "Fibra cruda (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "fibra_cruda", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "fibra_cruda", "%"),
            d3_name: _fmt_num(_extract_nut(d3_nuts, "fibra_cruda"), "%") if d3_known_comp else "Sin datos declarados (solo precio)",
        },
        {
            "Indicador": "Calcio (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "calcio", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "calcio", "%"),
            d3_name: _fmt_num(_extract_nut(d3_nuts, "calcio"), "%") if d3_known_comp else "Sin datos declarados (solo precio)",
        },
        {
            "Indicador": "Fósforo total (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "fosforo_total", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "fosforo_total", "%"),
            d3_name: _fmt_num(_extract_nut(d3_nuts, "fosforo_total"), "%") if d3_known_comp else "Sin datos declarados (solo precio)",
        },
        {
            "Indicador": "Fósforo disponible (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "fosforo_disponible", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "fosforo_disponible", "%"),
            d3_name: "Sin dato declarado",
        },
        {
            "Indicador": "Digestibilidad proteína (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "digestibilidad_proteina", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "digestibilidad_proteina", "%"),
            d3_name: "Sin datos declarados",
        },
        {
            "Indicador": "Digestibilidad energía (%)",
            d1_name: _fmt_nut_cell(d1_nuts, "digestibilidad_energia", "%"),
            d2_name: _fmt_nut_cell(d2_nuts, "digestibilidad_energia", "%"),
            d3_name: "Sin datos declarados",
        },
        {
            "Indicador": "Cumplimiento nutricional",
            d1_name: _comp_summary(d1_comp),
            d2_name: _comp_summary(d2_comp),
            d3_name: "Según etiqueta manual" if d3_known_comp else "No evaluable (solo precio)",
        },
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Indicadores de ahorro o sobrecosto
    ref_price = d1_price if d1_price is not None else d2_price
    ref_label = d1_name if d1_price is not None else d2_name
    if ref_price is not None and d3_price is not None and d3_price > 0:
        diff_kg = d3_price - ref_price
        pct_diff = ((ref_price - d3_price) / d3_price) * 100.0
        diff_day = diff_kg * (consumo_g / 1000.0)
        m1, m2, m3 = st.columns(3)
        m1.metric(
            f"{ref_label[:22]} vs Comercial (kg)",
            f"{abs(diff_kg):,.2f} COP/kg",
            delta=f"{'Ahorro' if diff_kg >= 0 else 'Sobrecosto'} ({pct_diff:+.1f}%)",
        )
        m2.metric(
            "Diferencia por ración diaria",
            f"{abs(diff_day):,.2f} COP/día",
            delta=f"{diff_day * 30:,.0f} COP / 30 días por animal",
        )
        if d1_price is not None and d2_price is not None:
            diff_orig = d2_price - d1_price
            m3.metric(
                "Formulada vs Original Excel",
                f"{abs(diff_orig):,.2f} COP/kg",
                delta=f"{((d1_price - d2_price) / d2_price) * 100.0:+.1f}%",
            )

    # Gráficos comparativos
    g1, g2 = st.columns(2)
    with g1:
        cost_items = []
        if d1_price is not None:
            cost_items.append({"Dieta": d1_name[:28], "Precio (COP/kg)": d1_price})
        if d2_price is not None:
            cost_items.append({"Dieta": d2_name[:28], "Precio (COP/kg)": d2_price})
        if d3_price is not None:
            cost_items.append({"Dieta": d3_name[:28], "Precio (COP/kg)": d3_price})

        fig_bar = px.bar(
            pd.DataFrame(cost_items),
            x="Dieta",
            y="Precio (COP/kg)",
            color="Dieta",
            text_auto=",.1f",
            title="Comparación directa de costo por kilogramo",
            color_discrete_sequence=["#1B4332", "#C89B3C", "#52796F"],
        )
        fig_bar.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)

    with g2:
        # Gráfico radar sobre indicadores numéricos disponibles
        radar_axes = [
            ("Proteína (%)", "proteina_cruda", 40.0),
            ("Energía (kcal/100)", "energia_metabolizable", 4000.0),
            ("Fibra (%)", "fibra_cruda", 25.0),
            ("Calcio (%)", "calcio", 5.0),
            ("Fósforo (%)", "fosforo_total", 3.0),
        ]
        fig_rad = go.Figure()

        def _add_radar_trace(name: str, nuts: Dict[str, Any], color: str) -> None:
            vals = []
            labels = []
            for lbl, key, scale in radar_axes:
                v = _extract_nut(nuts, key)
                if v is not None:
                    vals.append(min((v / scale) * 100.0, 120.0))
                    labels.append(lbl)
            if vals:
                vals.append(vals[0])
                labels.append(labels[0])
                fig_rad.add_trace(go.Scatterpolar(r=vals, theta=labels, fill="toself", name=name[:24], line_color=color))

        if d1_nuts:
            _add_radar_trace(d1_name, d1_nuts, "#1B4332")
        if d2_nuts:
            _add_radar_trace(d2_name, d2_nuts, "#C89B3C")
        if d3_known_comp and d3_nuts:
            _add_radar_trace(d3_name, d3_nuts, "#40916C")

        fig_rad.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 110])),
            title="Perfil nutricional normalizado (% escala referencial)",
            paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_rad, use_container_width=True)
        if not d3_known_comp:
            st.caption("El concentrado comercial seleccionado no se incluyó en el radar nutricional porque solo cuenta con dato de precio.")
