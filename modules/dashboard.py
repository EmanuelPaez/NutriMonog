"""
Módulo 1: Dashboard principal de NutriMonog.
Muestra indicadores clave, mensaje de bienvenida, gráficos de materias primas,
costos, aportes nutricionales y formulaciones recientes.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.database import (
    get_concentrados,
    get_control_advertencias,
    get_formulaciones,
    get_ingredientes,
    get_perfil_activo,
    get_requerimientos_especies,
)
from utils.calculations import evaluate_baseline_excel_diet
from utils.ui_helpers import quality_badge_html, render_kpi_card, render_module_header


def render() -> None:
    render_module_header(
        "Dashboard Principal",
        "Resumen ejecutivo del laboratorio de nutrición animal y estado científico de los datos.",
        icon="🌿",
    )

    st.markdown(
        """
        <div class="nm-hero">
            <div class="nm-hero-title">NutriMonog | Laboratorio de Nutrición Animal</div>
            <div class="nm-hero-slogan">"Nutrición inteligente, formulación eficiente"</div>
            <p class="nm-hero-desc">
                Bienvenido a NutriMonog. Explora, formula y optimiza dietas para animales monogástricos
                mediante herramientas de nutrición y análisis económico.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ingredientes = get_ingredientes()
    especies = get_requerimientos_especies()
    formulaciones = get_formulaciones()
    perfil = get_perfil_activo()
    concentrados = get_concentrados()
    advertencias = get_control_advertencias()
    baseline = evaluate_baseline_excel_diet(ingredientes, animal_profile=perfil, batch_kg=100.0)

    ultima = formulaciones[0] if formulaciones else None
    ultima_nombre = ultima["nombre"] if ultima else "Fórmula original Excel (referencia)"
    ultima_costo = float(ultima["costo_cop_kg"]) if ultima else (baseline["costo_cop_kg"] if baseline else 0.0)
    estado_val = ultima["estado_validacion"] if ultima else (perfil["estado_validacion"] if perfil else "Preliminar")

    # KPIs en 2 filas de 3 columnas
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            render_kpi_card(
                "Materias primas registradas",
                f"{len(ingredientes)}",
                f"Activas: {sum(1 for i in ingredientes if i.get('activo', 1) == 1)}",
            ),
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            render_kpi_card(
                "Especies disponibles",
                f"{len({e['especie'] for e in especies})}",
                "Monogástricos configurados",
            ),
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            render_kpi_card(
                "Formulaciones guardadas",
                f"{len(formulaciones)}",
                "Almacenadas en SQLite local",
                gold=True,
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    c4, c5, c6 = st.columns(3)
    with c4:
        st.markdown(
            render_kpi_card(
                "Última formulación",
                ultima_nombre[:28] + ("..." if len(ultima_nombre) > 28 else ""),
                ultima["fecha"] if ultima else "Base preliminar importada",
            ),
            unsafe_allow_html=True,
        )
    with c5:
        st.markdown(
            render_kpi_card(
                "Costo de la última dieta",
                f"{ultima_costo:,.2f} COP/kg",
                f"Dieta Excel original: {baseline['costo_cop_kg']:,.3f} COP/kg" if baseline else "",
                gold=True,
            ),
            unsafe_allow_html=True,
        )
    with c6:
        st.markdown(
            render_kpi_card(
                "Estado de validación nutricional",
                estado_val,
                "Requiere verificación bibliográfica/lab." if estado_val != "Verificado" else "Respaldado documentalmente",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Gráficos fila 1: Distribución de materias primas + Comparación de costos
    g1, g2 = st.columns(2)
    with g1:
        st.markdown("#### Distribución de materias primas")
        if ingredientes:
            df_ing = pd.DataFrame(ingredientes)
            fig_ing = px.pie(
                df_ing,
                names="categoria",
                title="Materias primas por categoría nutricional",
                color_discrete_sequence=["#1B4332", "#2D6A4F", "#40916C", "#C89B3C", "#D4A373", "#74C69D", "#52796F"],
                hole=0.45,
            )
            fig_ing.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(t=40, b=10, l=10, r=10),
                legend=dict(orientation="h", y=-0.15),
            )
            st.plotly_chart(fig_ing, use_container_width=True)
        else:
            st.info("No hay materias primas registradas.")

    with g2:
        st.markdown("#### Comparación de costos (COP/kg)")
        cost_rows = []
        if baseline:
            cost_rows.append({"Dieta / Referencia": "Fórmula original Excel", "Costo COP/kg": baseline["costo_cop_kg"], "Tipo": "Base Excel"})
        if ultima:
            cost_rows.append({"Dieta / Referencia": f"Última: {ultima['nombre'][:22]}", "Costo COP/kg": float(ultima["costo_cop_kg"]), "Tipo": "Formulada"})
        for c in concentrados[:4]:
            cost_rows.append({"Dieta / Referencia": c["marca_producto"][:26], "Costo COP/kg": float(c["precio_cop_kg"]), "Tipo": "Comercial (ref. histórica)"})

        if cost_rows:
            df_cost = pd.DataFrame(cost_rows)
            fig_cost = px.bar(
                df_cost,
                x="Dieta / Referencia",
                y="Costo COP/kg",
                color="Tipo",
                text_auto=",.0f",
                title="Costo por kg vs referencias comerciales del Excel",
                color_discrete_map={
                    "Base Excel": "#C89B3C",
                    "Formulada": "#1B4332",
                    "Comercial (ref. histórica)": "#6C757D",
                },
            )
            fig_cost.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(t=40, b=10, l=10, r=10),
                xaxis_tickangle=-18,
            )
            st.plotly_chart(fig_cost, use_container_width=True)

    # Gráficos fila 2: Aportes nutricionales + Formulaciones recientes
    g3, g4 = st.columns(2)
    with g3:
        st.markdown("#### Aportes nutricionales conocidos (dieta de referencia)")
        ref_eval = None
        if ultima:
            ref_eval = json.loads(ultima["resultados_nutricionales_json"])
        elif baseline:
            ref_eval = baseline["nutrientes"]

        if ref_eval:
            nut_rows = []
            missing_names_chart = []
            for key in ("proteina_cruda", "fibra_cruda", "calcio", "fosforo_total", "fosforo_disponible"):
                info = ref_eval.get(key)
                if info:
                    val_num = info.get("valor") if info.get("valor") is not None else info.get("valor_parcial")
                    if val_num is None:
                        missing_names_chart.append(info["nutriente"])
                    else:
                        nut_rows.append(
                            {
                                "Nutriente": info["nutriente"],
                                "Valor (%)": val_num,
                                "Cobertura (%)": info["cobertura_pct"],
                                "Estado": info["estado"],
                            }
                        )
            if nut_rows:
                df_nut = pd.DataFrame(nut_rows)
                fig_nut = go.Figure()
                bar_colors = [
                    "#2D6A4F" if s in ("Verificado", "Preliminar") else "#C89B3C"
                    for s in df_nut["Estado"]
                ]
                fig_nut.add_trace(
                    go.Bar(
                        x=df_nut["Nutriente"],
                        y=df_nut["Valor (%)"],
                        name="Aporte conocido (%)",
                        marker_color=bar_colors,
                        text=[
                            f"{v:.2f}% ({c:.0f}% datos)"
                            for v, c in zip(df_nut["Valor (%)"], df_nut["Cobertura (%)"])
                        ],
                        textposition="outside",
                    )
                )
                fig_nut.update_layout(
                    title="Aportes porcentuales con datos disponibles",
                    yaxis_title="Porcentaje (%)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    margin=dict(t=40, b=10, l=10, r=10),
                )
                st.plotly_chart(fig_nut, use_container_width=True)
            if missing_names_chart:
                st.caption(
                    "Sin información disponible (no asumido como cero): " + ", ".join(missing_names_chart) + "."
                )
            st.caption("Nota: Las barras doradas indican aportes parciales donde algún ingrediente carece de dato.")

    with g4:
        st.markdown("#### Formulaciones recientes")
        if formulaciones:
            df_hist = pd.DataFrame(formulaciones[:8])
            fig_hist = px.line(
                df_hist.sort_values("fecha"),
                x="fecha",
                y="costo_cop_kg",
                markers=True,
                title="Evolución de costo de formulaciones guardadas",
                color_discrete_sequence=["#1B4332"],
            )
            fig_hist.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(t=40, b=10, l=10, r=10),
            )
            st.plotly_chart(fig_hist, use_container_width=True)
            st.dataframe(
                df_hist[["fecha", "nombre", "especie", "costo_cop_kg", "estado_validacion"]].rename(
                    columns={
                        "fecha": "Fecha",
                        "nombre": "Formulación",
                        "especie": "Especie",
                        "costo_cop_kg": "Costo (COP/kg)",
                        "estado_validacion": "Validación",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info(
                "Aún no hay formulaciones guardadas en el historial. "
                "Ve al módulo **Formulador inteligente** para ejecutar una optimización y guardarla."
            )
            if baseline:
                st.markdown("**Resumen fórmula original del Excel (1,000 g):**")
                df_b = pd.DataFrame(baseline["ingredientes"])[["Ingrediente", "Inclusión (%)", "Cantidad (g/kg)", "Costo aporte (COP/kg mezcla)"]]
                st.dataframe(df_b, use_container_width=True, hide_index=True)

    with st.expander("Control de calidad científica y advertencias del archivo base", expanded=False):
        if advertencias:
            for adv in advertencias:
                st.markdown(f"- **{adv['campo']}**: {adv['observacion']}")
        if perfil:
            st.markdown(
                f"Perfil activo: **{perfil['nombre_perfil']}** {quality_badge_html(perfil['estado_validacion'])}",
                unsafe_allow_html=True,
            )

    st.divider()
    st.markdown("### Equipo de Desarrollo y Autoría")
    photo_path = Path(__file__).resolve().parent.parent / "assets" / "creadores.jpg"
    col_foto, col_autores = st.columns([1.05, 1.35], gap="large")
    with col_foto:
        if photo_path.exists():
            st.image(
                str(photo_path),
                caption="Creadores de NutriMonog — Medicina Veterinaria y Zootecnia, Universidad Internacional del Trópico Americano",
                use_container_width=True,
            )
    with col_autores:
        creators = [
            "Diego Alejendro Bello Gonzales",
            "Sara Sofia Montealegre Quibay",
            "Juan Emanuel Paez Arias",
        ]
        for creator in creators:
            st.markdown(
                f"""
                <div class="nm-card" style="border-left:4px solid #C89B3C;padding:12px 16px;margin-bottom:10px;">
                    <div style="font-size:1.02rem;font-weight:700;color:#1B4332;">{creator}</div>
                    <div style="font-size:0.88rem;color:#2D6A4F;font-weight:600;">
                        Estudiante de Medicina Veterinaria y Zootecnia
                    </div>
                    <div style="font-size:0.83rem;color:#5C6B62;">
                        Universidad Internacional del Trópico Americano
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
