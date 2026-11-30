"""
Módulo 4: Formulador Inteligente mediante Programación Lineal (SciPy HiGHS).
Implementa los modos:
- A. Menor costo
- B. Ajuste nutricional
- C. Equilibrio económico-nutricional
Maneja explícitamente datos faltantes (sin convertir None en 0), diagnostica
infactibilidad y guarda formulaciones en SQLite.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.database import get_ingredientes, get_perfil_activo, save_formulacion
from modules.optimizacion import solve_diet_optimization
from utils.nutrition import NUTRIENT_SPECS, compute_formulation_validation_status, generate_scientific_warnings
from utils.ui_helpers import format_species, render_module_header


def render() -> None:
    render_module_header(
        "Formulador Inteligente (Programación Lineal)",
        "Optimización matemática exacta de dietas monogástricas sujeta a restricciones nutricionales, límites de inclusión y control científico de datos faltantes.",
        icon="⚗️",
    )

    perfil = get_perfil_activo()
    if not perfil:
        st.error("No existe un perfil animal activo. Configure primero un perfil en el módulo 'Perfil del animal'.")
        return

    raw_ingredients = get_ingredientes(only_active=True)
    if not raw_ingredients:
        st.error("No hay materias primas activas en el banco.")
        return

    with st.expander("Fundamento matemático de la optimización (Programación Lineal)", expanded=False):
        st.markdown(
            """
            Sea $x_i \\in [0, 1]$ la proporción de la materia prima $i$ en la mezcla final ($\\sum_i x_i = 1$).
            Cada restricción nutricional activa $k$ se expresa linealmente:
            $$L_k \\le \\sum_{i=1}^{n} a_{k,i} \\, x_i \\le U_k$$
            junto con los límites de inclusión $l_i \\le x_i \\le u_i$.
            - **A. Menor costo:** $\\min Z = \\sum_{i=1}^{n} c_i \\, x_i$ (COP/kg).
            - **B. Ajuste nutricional:** Minimiza las desviaciones normalizadas respecto a los objetivos nutricionales $T_k$: $\\min \\sum_k \\frac{d_k^- + d_k^+}{T_k}$.
            - **C. Equilibrio económico-nutricional:** Combina costo normalizado y desviación nutricional ponderados por $\\alpha \\in [0, 1]$:
              $$\\min \\; \\alpha \\cdot \\frac{\\sum_i c_i x_i}{C_{\\text{ref}}} + (1-\\alpha) \\cdot \\frac{1}{|K|}\\sum_{k \\in K} \\frac{d_k^- + d_k^+}{T_k}$$
            """
        )

    ingredients_pool = copy.deepcopy(raw_ingredients)

    # Configuración del problema
    col_cfg1, col_cfg2 = st.columns([1.2, 1.3], gap="large")

    with col_cfg1:
        st.markdown(f"#### 1. Perfil y requerimientos ({perfil['nombre_perfil']})")
        st.caption(f"Especie: **{format_species(perfil['especie'])}** | Consumo: **{perfil.get('consumo_diario_g', 80):.1f} g/día** | Estado perfil: **{perfil.get('estado_validacion', 'Preliminar')}**")

        has_p = perfil.get("proteina_min") is not None or perfil.get("proteina_max") is not None
        has_e = perfil.get("energia_min") is not None or perfil.get("energia_max") is not None
        has_ca = perfil.get("calcio_min") is not None or perfil.get("calcio_max") is not None
        has_pd = perfil.get("fosforo_disp_min") is not None or perfil.get("fosforo_disp_max") is not None

        if not all((has_p, has_e, has_ca, has_pd)):
            st.warning(
                f"El perfil activo ({perfil['especie']}) tiene requerimientos sin definir. "
                "NutriMonog NO reutiliza los valores de gallinas para otras especies; defina los rangos propios si desea restringir esos nutrientes."
            )

        r1, r2 = st.columns(2)
        p_min = r1.number_input("Proteína mín (%) [0 = sin mín]", min_value=0.0, max_value=60.0, value=float(perfil.get("proteina_min") or 0.0), step=0.5)
        p_max = r2.number_input("Proteína máx (%) [0 = sin máx]", min_value=0.0, max_value=60.0, value=float(perfil.get("proteina_max") or 0.0), step=0.5)
        e_min = r1.number_input("Energía mín (kcal/kg) [0 = sin mín]", min_value=0.0, max_value=6000.0, value=float(perfil.get("energia_min") or 0.0), step=25.0)
        e_max = r2.number_input("Energía máx (kcal/kg) [0 = sin máx]", min_value=0.0, max_value=6000.0, value=float(perfil.get("energia_max") or 0.0), step=25.0)
        ca_min = r1.number_input("Calcio mín (%) [0 = sin mín]", min_value=0.0, max_value=10.0, value=float(perfil.get("calcio_min") or 0.0), step=0.05)
        ca_max = r2.number_input("Calcio máx (%) [0 = sin máx]", min_value=0.0, max_value=10.0, value=float(perfil.get("calcio_max") or 0.0), step=0.05)
        pd_min = r1.number_input("Fósforo disp. mín (%) [0 = sin mín]", min_value=0.0, max_value=5.0, value=float(perfil.get("fosforo_disp_min") or 0.0), step=0.01)
        pd_max = r2.number_input("Fósforo disp. máx (%) [0 = sin máx]", min_value=0.0, max_value=5.0, value=float(perfil.get("fosforo_disp_max") or 0.0), step=0.01)

        use_fib = st.checkbox("Activar límite máximo de Fibra cruda", value=perfil.get("fibra_max") is not None)
        fib_max = st.number_input("Fibra cruda máx (%)", min_value=0.0, max_value=40.0, value=float(perfil.get("fibra_max") or 6.0), step=0.5) if use_fib else None

        a1, a2 = st.columns(2)
        lys_min = a1.number_input("Lisina mín (%) [0 = sin mín]", min_value=0.0, max_value=5.0, value=float(perfil.get("lisina_min") or 0.0), step=0.05)
        met_min = a2.number_input("Metionina mín (%) [0 = sin mín]", min_value=0.0, max_value=5.0, value=float(perfil.get("metionina_min") or 0.0), step=0.02)

        default_active = []
        if has_p:
            default_active.append("proteina_cruda")
        if has_e:
            default_active.append("energia_metabolizable")
        if has_ca:
            default_active.append("calcio")
        if has_pd:
            default_active.append("fosforo_disponible")
        if use_fib:
            default_active.append("fibra_cruda")
        if lys_min > 0:
            default_active.append("lisina")
        if met_min > 0:
            default_active.append("metionina")

        active_nutrients = st.multiselect(
            "Restricciones nutricionales activas",
            options=["proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_disponible", "lisina", "metionina"],
            default=default_active,
            format_func=lambda k: NUTRIENT_SPECS[k]["label"],
        )

    with col_cfg2:
        st.markdown("#### 2. Método de optimización y política de datos faltantes")
        mode_map = {
            "A. Menor costo": "menor_costo",
            "B. Ajuste nutricional": "ajuste_nutricional",
            "C. Equilibrio económico-nutricional": "equilibrio",
        }
        mode_label = st.radio("Modo de optimización", list(mode_map.keys()))
        mode_code = mode_map[mode_label]

        alpha = 0.5
        if mode_code == "equilibrio":
            alpha = st.slider(
                "Peso del costo económico (α)",
                min_value=0.05,
                max_value=0.95,
                value=0.50,
                step=0.05,
                help="α cercano a 1 prioriza menor costo; α cercano a 0 prioriza cercanía exacta al punto medio nutricional.",
            )

        batch_kg = st.number_input("Cantidad final de pienso a producir (kg)", min_value=1.0, max_value=100000.0, value=100.0, step=10.0)

        policy_map = {
            "Excluir ingredientes sin dato en restricciones activas (Científico estricto)": "exclude_ingredients",
            "Desactivar restricciones con cobertura incompleta (Exploración parcial)": "disable_affected_constraints",
            "Bloquear formulación si falta algún dato requerido": "strict_block",
        }
        policy_label = st.selectbox("Manejo de datos faltantes", list(policy_map.keys()))
        missing_policy = policy_map[policy_label]

        form_name = st.text_input(
            "Nombre de esta formulación",
            value=f"Dieta {perfil['especie']} — {mode_label.split('.')[1].strip()}",
        )

    st.markdown("#### 3. Selección de materias primas y límites de inclusión (%)")
    editor_rows = []
    for ing in ingredients_pool:
        missing_list = [
            NUTRIENT_SPECS[k]["label"]
            for k in active_nutrients
            if ing.get(k) is None
        ]
        editor_rows.append(
            {
                "id": ing["id"],
                "Usar": True,
                "Ingrediente": ing["nombre"],
                "Precio (COP/kg)": float(ing["precio_cop_kg"]),
                "Mín (%)": float(ing.get("inclusion_min") or 0.0),
                "Máx (%)": float(ing.get("inclusion_max") or 100.0),
                "PC (%)": ing.get("proteina_cruda"),
                "EM (kcal/kg)": ing.get("energia_metabolizable"),
                "Ca (%)": ing.get("calcio"),
                "P disp. (%)": ing.get("fosforo_disponible"),
                "Datos faltantes (activos)": ", ".join(missing_list) if missing_list else "Completos",
            }
        )

    edited_df = st.data_editor(
        pd.DataFrame(editor_rows),
        use_container_width=True,
        hide_index=True,
        disabled=["id", "Ingrediente", "Precio (COP/kg)", "PC (%)", "EM (kcal/kg)", "Ca (%)", "P disp. (%)", "Datos faltantes (activos)"],
        column_config={
            "id": None,
            "Usar": st.column_config.CheckboxColumn("Incluir", default=True),
            "Mín (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.5, format="%.2f"),
            "Máx (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.5, format="%.2f"),
        },
        key="formulador_ing_editor",
    )

    if st.button("Ejecutar Optimización Matemática", type="primary", use_container_width=True):
        selected_ingredients: List[Dict[str, Any]] = []
        id_to_ing = {ing["id"]: ing for ing in ingredients_pool}
        for _, row in edited_df.iterrows():
            if not bool(row["Usar"]):
                continue
            ing_copy = dict(id_to_ing[int(row["id"])])
            ing_copy["inclusion_min"] = float(row["Mín (%)"])
            ing_copy["inclusion_max"] = float(row["Máx (%)"])
            selected_ingredients.append(ing_copy)

        reqs = {
            "proteina_min": p_min if p_min > 0 else None,
            "proteina_max": p_max if p_max > 0 else None,
            "energia_min": e_min if e_min > 0 else None,
            "energia_max": e_max if e_max > 0 else None,
            "fibra_max": fib_max,
            "calcio_min": ca_min if ca_min > 0 else None,
            "calcio_max": ca_max if ca_max > 0 else None,
            "fosforo_disp_min": pd_min if pd_min > 0 else None,
            "fosforo_disp_max": pd_max if pd_max > 0 else None,
            "lisina_min": lys_min if lys_min > 0 else None,
            "metionina_min": met_min if met_min > 0 else None,
        }
        profile_for_eval = {**perfil, **reqs}

        with st.spinner("Resolviendo problema de programación lineal..."):
            result = solve_diet_optimization(
                ingredients=selected_ingredients,
                requirements=reqs,
                enabled_nutrients=active_nutrients,
                mode=mode_code,
                batch_kg=batch_kg,
                economic_weight=alpha,
                missing_policy=missing_policy,
                animal_profile=profile_for_eval,
            )

        st.session_state["last_opt_payload"] = {
            "result": result,
            "name": form_name,
            "mode_label": mode_label,
            "profile": profile_for_eval,
            "ingredients_used": selected_ingredients,
        }

    # Mostrar resultados de la última ejecución
    payload = st.session_state.get("last_opt_payload")
    if payload:
        res = payload["result"]
        st.divider()
        st.markdown(f"### Resultados: {payload['name']}")
        st.caption(res.mathematical_summary)

        if res.excluded_ingredients:
            with st.expander("Ingredientes excluidos automáticamente por datos faltantes", expanded=True):
                st.dataframe(pd.DataFrame(res.excluded_ingredients), use_container_width=True, hide_index=True)

        if res.skipped_constraints:
            with st.expander("Restricciones desactivadas / bloqueadas por falta de datos", expanded=True):
                st.dataframe(pd.DataFrame(res.skipped_constraints), use_container_width=True, hide_index=True)

        if not res.feasible:
            st.error(f"FORMULACIÓN NO VIABLE (INFACTIBLE): {res.message}")
            if res.diagnostics:
                st.markdown("**Restricciones incompatibles identificadas:**")
                for d in res.diagnostics:
                    st.markdown(f"- {d}")
            if res.suggestions:
                st.markdown("**Sugerencias de corrección:**")
                for s in res.suggestions:
                    st.markdown(f"- {s}")
            return

        ev = res.evaluation
        st.success(res.message)

        # KPIs de resultado
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Costo por kg", f"{ev['costo_cop_kg']:,.2f} COP/kg")
        k2.metric(f"Costo lote ({ev['batch_kg']:.1f} kg)", f"{ev['costo_lote_cop']:,.2f} COP")
        k3.metric(
            "Costo ración diaria",
            f"{ev['costo_racion_diaria_cop']:,.2f} COP/día" if ev.get("costo_racion_diaria_cop") is not None else "N/D",
        )
        cumplidas = sum(1 for c in ev["cumplimiento"] if c["Cumple"])
        k4.metric("Restricciones cumplidas", f"{cumplidas} / {len(ev['cumplimiento'])}")

        # Tabla de fórmula
        st.markdown("#### Composición de la mezcla óptima")
        df_mix = pd.DataFrame(ev["ingredientes"])
        st.dataframe(
            df_mix[[
                "Ingrediente", "Inclusión (%)", "Cantidad (g/kg)",
                "Cantidad lote (g)", "Cantidad lote (kg)", "Precio (COP/kg)",
                "Costo aporte (COP/kg mezcla)", "Costo lote (COP)", "Confianza",
            ]],
            use_container_width=True,
            hide_index=True,
        )

        # Tabla nutricional y cumplimiento
        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown("#### Aporte nutricional calculado")
            nut_rows = []
            for _, info in ev["nutrientes"].items():
                if info.get("valor") is not None:
                    val_disp = f"{info['valor']:,.3f}"
                elif info.get("valor_parcial") is not None:
                    val_disp = f"Parcial: {info['valor_parcial']:,.3f} ({info['cobertura_pct']:.1f}% datos)"
                else:
                    val_disp = "Faltante"
                nut_rows.append(
                    {
                        "Nutriente": info["nutriente"],
                        "Valor": val_disp,
                        "Unidad": info["unidad"],
                        "Cobertura (%)": f"{info['cobertura_pct']:.1f}%",
                        "Estado": info["estado"],
                    }
                )
            st.dataframe(pd.DataFrame(nut_rows), use_container_width=True, hide_index=True)

        with c_right:
            st.markdown("#### Cumplimiento de restricciones")
            if ev["cumplimiento"]:
                st.dataframe(
                    pd.DataFrame(ev["cumplimiento"])[["Nutriente", "Mínimo", "Máximo", "Calculado", "Estado", "Detalle"]],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("No hubo restricciones activas evaluadas.")

        # Gráficos
        ch1, ch2 = st.columns(2)
        with ch1:
            fig_pie = px.pie(
                df_mix,
                names="Ingrediente",
                values="Inclusión (%)",
                title="Proporción de ingredientes (%)",
                hole=0.42,
                color_discrete_sequence=["#1B4332", "#2D6A4F", "#40916C", "#C89B3C", "#D4A373", "#74C69D", "#52796F"],
            )
            fig_pie.update_layout(paper_bgcolor="rgba(0,0,0,0)", margin=dict(t=40, b=10, l=10, r=10))
            st.plotly_chart(fig_pie, use_container_width=True)

        with ch2:
            if ev["cumplimiento"]:
                comp_df = pd.DataFrame(ev["cumplimiento"])
                comp_df = comp_df[comp_df["Calculado"].notna()].copy()
                if not comp_df.empty:
                    comp_df["Ratio vs Objetivo (%)"] = comp_df.apply(
                        lambda r: (
                            (r["Calculado"] / ((r["Mínimo"] + r["Máximo"]) / 2.0)) * 100.0
                            if (r["Mínimo"] is not None and r["Máximo"] is not None and (r["Mínimo"] + r["Máximo"]) > 0)
                            else ((r["Calculado"] / r["Mínimo"]) * 100.0 if r["Mínimo"] else 100.0)
                        ),
                        axis=1,
                    )
                    fig_bar = px.bar(
                        comp_df,
                        x="Nutriente",
                        y="Ratio vs Objetivo (%)",
                        color="Estado",
                        title="Desempeño nutricional relativo al punto objetivo (100%)",
                        color_discrete_map={"Cumple": "#2D6A4F", "Bajo mínimo": "#B23A48", "Sobre máximo": "#C89B3C"},
                    )
                    fig_bar.add_hline(y=100, line_dash="dash", line_color="#1B4332")
                    fig_bar.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(t=40, b=10, l=10, r=10))
                    st.plotly_chart(fig_bar, use_container_width=True)

        # Advertencias científicas obligatorias
        used_ids = {r["id"] for r in ev["ingredientes"]}
        used_ings = [i for i in payload["ingredients_used"] if i["id"] in used_ids]
        warnings = generate_scientific_warnings(
            used_ings,
            payload["profile"]["especie"],
            ev["nutrientes"],
            profile_pending=bool(payload["profile"].get("pendiente_validacion_bibliografica", 1)),
        )
        if res.skipped_constraints:
            warnings.insert(0, "Se desactivaron restricciones nutricionales por datos faltantes; la dieta NO está validada en esos nutrientes.")

        if not res.active_constraints:
            warnings.insert(0, "ALERTA CRÍTICA: No se aplicó ninguna restricción nutricional activa en el solver; la dieta solo optimizó costo/límites de inclusión y NO está validada.")
        if any(e.get("inclusion_min_original", 0) > 0 for e in res.excluded_ingredients):
            warnings.insert(0, "Al menos un ingrediente con inclusión mínima > 0% (como premezcla/aditivo) fue excluido automáticamente por carecer de datos nutricionales.")

        validation_status = compute_formulation_validation_status(
            profile=payload["profile"],
            evaluation=ev,
            active_constraints=res.active_constraints,
            skipped_constraints=res.skipped_constraints,
            is_demo=False,
        )

        if validation_status != "Verificado":
            st.warning(
                f"Estado científico: **{validation_status}** — Esta formulación NO está validada para suministro en campo "
                "(faltan análisis certificados, datos completos de nutrientes o validación bibliográfica)."
            )

        with st.expander("Advertencias científicas y control de calidad", expanded=True):
            for w in warnings:
                st.markdown(f"- {w}")

        notes_save = st.text_input("Notas para el historial", value="")
        if st.button("Guardar formulación en el historial", type="primary"):
            fid = save_formulacion(
                nombre=payload["name"],
                especie=payload["profile"]["especie"],
                perfil_id=payload["profile"].get("id"),
                perfil_snapshot=payload["profile"],
                modo_optimizacion=payload["mode_label"],
                lote_kg=ev["batch_kg"],
                costo_cop_kg=ev["costo_cop_kg"],
                costo_lote_cop=ev["costo_lote_cop"],
                ingredientes_list=ev["ingredientes"],
                resultados_nutricionales=ev["nutrientes"],
                restricciones_list=ev["cumplimiento"],
                estado_validacion=validation_status,
                advertencias=warnings,
                notas=notes_save,
            )
            st.success(f"Formulación guardada en SQLite con ID #{fid}.")
