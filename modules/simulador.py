"""
Módulo 8: Simulador económico interactivo.
Permite modificar precios de maíz, soya, salvado o cualquier materia prima,
simular escasez o deshabilitación de ingredientes, modificar límites de inclusión,
re-optimizar la dieta y construir curvas de sensibilidad económica.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.database import get_ingredientes, get_perfil_activo
from modules.optimizacion import solve_diet_optimization
from utils.ui_helpers import render_module_header


def render() -> None:
    render_module_header(
        "Simulador Económico y de Escasez",
        "Análisis de sensibilidad ante variaciones de precios, desabastecimiento o sustitución de materias primas.",
        icon="📈",
    )

    perfil = get_perfil_activo()
    if not perfil:
        st.error("No hay perfil animal activo.")
        return

    raw_ings = get_ingredientes(only_active=True)
    if not raw_ings:
        st.error("No hay materias primas activas.")
        return

    base_ings = copy.deepcopy(raw_ings)

    # Restricciones activas
    active_nuts = st.multiselect(
        "Restricciones a mantener en la simulación",
        ["proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_disponible"],
        default=["proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"],
    )
    missing_policy = "exclude_ingredients"
    batch_kg = st.number_input("Tamaño de lote (kg)", min_value=1.0, value=100.0, step=10.0)

    reqs = {
        "proteina_min": perfil.get("proteina_min"),
        "proteina_max": perfil.get("proteina_max"),
        "energia_min": perfil.get("energia_min"),
        "energia_max": perfil.get("energia_max"),
        "fibra_max": perfil.get("fibra_max"),
        "calcio_min": perfil.get("calcio_min"),
        "calcio_max": perfil.get("calcio_max"),
        "fosforo_disp_min": perfil.get("fosforo_disp_min"),
        "fosforo_disp_max": perfil.get("fosforo_disp_max"),
    }

    # Controles rápidos de precios clave (maíz, soya, salvado)
    st.markdown("#### Controles rápidos de mercado y escasez")
    q1, q2, q3 = st.columns(3)
    maiz_delta = q1.slider("Variación precio Maíz (%)", -50, 100, 0, step=5)
    soya_delta = q2.slider("Variación precio Soya (%)", -50, 100, 0, step=5)
    salvado_delta = q3.slider("Variación precio Salvado (%)", -50, 100, 0, step=5)

    sim_rows = []
    for ing in base_ings:
        p = float(ing["precio_cop_kg"])
        nm = ing["nombre"].lower()
        if "maíz" in nm or "maiz" in nm:
            p = p * (1.0 + maiz_delta / 100.0)
        elif "soya" in nm:
            p = p * (1.0 + soya_delta / 100.0)
        elif "salvado" in nm:
            p = p * (1.0 + salvado_delta / 100.0)

        sim_rows.append(
            {
                "id": ing["id"],
                "Disponible": True,
                "Ingrediente": ing["nombre"],
                "Precio base (COP/kg)": float(ing["precio_cop_kg"]),
                "Precio simulado (COP/kg)": round(p, 2),
                "Mín (%)": float(ing.get("inclusion_min") or 0.0),
                "Máx (%)": float(ing.get("inclusion_max") or 100.0),
            }
        )

    st.markdown("#### Escenario detallado por ingrediente (precios, disponibilidad por escasez y límites)")
    edited_sim = st.data_editor(
        pd.DataFrame(sim_rows),
        use_container_width=True,
        hide_index=True,
        disabled=["id", "Ingrediente", "Precio base (COP/kg)"],
        column_config={
            "id": None,
            "Disponible": st.column_config.CheckboxColumn("Disponible", default=True),
            "Precio simulado (COP/kg)": st.column_config.NumberColumn(min_value=0.0, step=50.0, format="%.2f"),
            "Mín (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.5),
            "Máx (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.5),
        },
        key="sim_editor",
    )

    sens_ing_name = st.selectbox(
        "Ingrediente para curva de sensibilidad económica (-40% a +60%)",
        [i["nombre"] for i in base_ings],
    )

    if st.button("Ejecutar simulación y análisis de sensibilidad", type="primary", use_container_width=True):
        # Escenario base
        base_res = solve_diet_optimization(
            ingredients=base_ings,
            requirements=reqs,
            enabled_nutrients=active_nuts,
            mode="menor_costo",
            batch_kg=batch_kg,
            missing_policy=missing_policy,
            animal_profile=perfil,
        )

        # Escenario simulado
        id_map = {i["id"]: copy.deepcopy(i) for i in base_ings}
        sim_ings: List[Dict[str, Any]] = []
        for _, row in edited_sim.iterrows():
            if not bool(row["Disponible"]):
                continue
            item = id_map[int(row["id"])]
            item["precio_cop_kg"] = float(row["Precio simulado (COP/kg)"])
            item["inclusion_min"] = float(row["Mín (%)"])
            item["inclusion_max"] = float(row["Máx (%)"])
            sim_ings.append(item)

        sim_res = solve_diet_optimization(
            ingredients=sim_ings,
            requirements=reqs,
            enabled_nutrients=active_nuts,
            mode="menor_costo",
            batch_kg=batch_kg,
            missing_policy=missing_policy,
            animal_profile=perfil,
        )

        if not base_res.feasible:
            st.error(f"Escenario base infactible: {base_res.message}")
            for d in base_res.diagnostics:
                st.markdown(f"- {d}")
            return

        if not sim_res.feasible:
            st.error(f"Escenario simulado NO VIABLE (infactible): {sim_res.message}")
            for d in sim_res.diagnostics:
                st.markdown(f"- {d}")
            for s in sim_res.suggestions:
                st.markdown(f"- Sugerencia: {s}")
            return

        b_ev = base_res.evaluation
        s_ev = sim_res.evaluation
        diff_kg = s_ev["costo_cop_kg"] - b_ev["costo_cop_kg"]
        diff_batch = s_ev["costo_lote_cop"] - b_ev["costo_lote_cop"]
        pct_change = (diff_kg / b_ev["costo_cop_kg"]) * 100.0 if b_ev["costo_cop_kg"] > 0 else 0.0

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Costo base (COP/kg)", f"{b_ev['costo_cop_kg']:,.2f}")
        k2.metric("Costo simulado (COP/kg)", f"{s_ev['costo_cop_kg']:,.2f}", delta=f"{diff_kg:+,.2f} COP ({pct_change:+.1f}%)", delta_color="inverse")
        k3.metric(f"Impacto lote ({batch_kg:.0f} kg)", f"{s_ev['costo_lote_cop']:,.0f} COP", delta=f"{diff_batch:+,.0f} COP", delta_color="inverse")
        k4.metric("Ahorro / Sobrecosto", "Ahorro" if diff_kg < 0 else ("Sin cambio" if abs(diff_kg) < 0.01 else "Sobrecosto"))

        # Comparación de proporciones
        b_map = {r["Ingrediente"]: r["Inclusión (%)"] for r in b_ev["ingredientes"]}
        s_map = {r["Ingrediente"]: r["Inclusión (%)"] for r in s_ev["ingredientes"]}
        all_names = sorted(set(b_map) | set(s_map))
        comp_rows = [
            {
                "Ingrediente": nm,
                "Base (%)": round(b_map.get(nm, 0.0), 2),
                "Simulado (%)": round(s_map.get(nm, 0.0), 2),
                "Cambio (p.p.)": round(s_map.get(nm, 0.0) - b_map.get(nm, 0.0), 2),
            }
            for nm in all_names
        ]
        df_comp = pd.DataFrame(comp_rows)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Cambio en proporciones")
            st.dataframe(df_comp, use_container_width=True, hide_index=True)
        with c2:
            df_melt = df_comp.melt(id_vars="Ingrediente", value_vars=["Base (%)", "Simulado (%)"], var_name="Escenario", value_name="Inclusión (%)")
            fig_prop = px.bar(
                df_melt,
                x="Ingrediente",
                y="Inclusión (%)",
                color="Escenario",
                barmode="group",
                title="Sustitución de materias primas",
                color_discrete_map={"Base (%)": "#1B4332", "Simulado (%)": "#C89B3C"},
            )
            fig_prop.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis_tickangle=-20)
            st.plotly_chart(fig_prop, use_container_width=True)

        # Cambio en aportes nutricionales
        st.markdown("#### Cambio en aportes nutricionales (Base vs Simulado)")
        nut_cmp_rows = []
        for k in ("proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_total", "fosforo_disponible"):
            nb = b_ev["nutrientes"].get(k, {})
            ns = s_ev["nutrientes"].get(k, {})
            vb = nb.get("valor")
            vs = ns.get("valor")
            nut_cmp_rows.append(
                {
                    "Nutriente": nb.get("nutriente", k),
                    "Unidad": nb.get("unidad", ""),
                    "Base": f"{vb:,.3f}" if vb is not None else (f"Parcial: {nb['valor_parcial']:,.3f}" if nb.get("valor_parcial") is not None else "Faltante"),
                    "Simulado": f"{vs:,.3f}" if vs is not None else (f"Parcial: {ns['valor_parcial']:,.3f}" if ns.get("valor_parcial") is not None else "Faltante"),
                    "Diferencia": f"{vs - vb:+,.3f}" if (vb is not None and vs is not None) else "No comparable (datos parciales/faltantes)",
                }
            )
        st.dataframe(pd.DataFrame(nut_cmp_rows), use_container_width=True, hide_index=True)

        # Curva de sensibilidad económica
        st.markdown(f"#### Curva de sensibilidad económica: {sens_ing_name}")
        target_base = next((i for i in sim_ings if i["nombre"] == sens_ing_name), None)
        if not target_base:
            st.info(f"'{sens_ing_name}' está deshabilitado en el escenario simulado; habilítelo para graficar su curva de sensibilidad.")
        else:
            p0 = float(target_base["precio_cop_kg"])
            factors = np.linspace(0.6, 1.6, 11)
            sens_points = []
            for fac in factors:
                sweep_ings = copy.deepcopy(sim_ings)
                for it in sweep_ings:
                    if it["nombre"] == sens_ing_name:
                        it["precio_cop_kg"] = p0 * float(fac)
                r_sw = solve_diet_optimization(
                    ingredients=sweep_ings,
                    requirements=reqs,
                    enabled_nutrients=active_nuts,
                    mode="menor_costo",
                    batch_kg=batch_kg,
                    missing_policy=missing_policy,
                    animal_profile=perfil,
                )
                if r_sw.feasible:
                    inc_val = next(
                        (x["Inclusión (%)"] for x in r_sw.evaluation["ingredientes"] if x["Ingrediente"] == sens_ing_name),
                        0.0,
                    )
                    sens_points.append(
                        {
                            "Variación (%)": round((fac - 1.0) * 100.0, 0),
                            "Precio ingrediente (COP/kg)": round(p0 * float(fac), 1),
                            "Costo dieta (COP/kg)": r_sw.evaluation["costo_cop_kg"],
                            "Inclusión óptima (%)": inc_val,
                        }
                    )
            if sens_points:
                df_sens = pd.DataFrame(sens_points)
                fig_sens = go.Figure()
                fig_sens.add_trace(
                    go.Scatter(
                        x=df_sens["Precio ingrediente (COP/kg)"],
                        y=df_sens["Costo dieta (COP/kg)"],
                        mode="lines+markers",
                        name="Costo dieta (COP/kg)",
                        line=dict(color="#1B4332", width=3),
                    )
                )
                fig_sens.add_trace(
                    go.Scatter(
                        x=df_sens["Precio ingrediente (COP/kg)"],
                        y=df_sens["Inclusión óptima (%)"],
                        mode="lines+markers",
                        name=f"Inclusión {sens_ing_name} (%)",
                        yaxis="y2",
                        line=dict(color="#C89B3C", width=3, dash="dot"),
                    )
                )
                fig_sens.update_layout(
                    title=f"Sensibilidad del costo e inclusión ante cambios de precio en {sens_ing_name}",
                    xaxis_title=f"Precio de {sens_ing_name} (COP/kg)",
                    yaxis=dict(title="Costo óptimo de dieta (COP/kg)"),
                    yaxis2=dict(title="Inclusión óptima (%)", overlaying="y", side="right"),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_sens, use_container_width=True)
