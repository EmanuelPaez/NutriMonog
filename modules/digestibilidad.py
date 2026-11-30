"""
Módulo 6: Laboratorio de digestibilidad.
Diferencia digestibilidad de proteína, energía, aminoácidos, disponibilidad de fósforo
y otros nutrientes. Nunca inventa coeficientes: muestra 'Sin información disponible'
cuando faltan datos y grafica comparativas cuando existen valores válidos.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from database.database import (
    add_digestibilidad_registro,
    delete_digestibilidad_registro,
    get_digestibilidad_registros,
    get_ingredientes,
)
from utils.ui_helpers import format_species, quality_badge_html, render_module_header

DIGEST_CATEGORIES = [
    "Digestibilidad de proteína",
    "Digestibilidad de energía",
    "Digestibilidad de aminoácidos (Lisina)",
    "Digestibilidad de aminoácidos (Metionina)",
    "Digestibilidad de aminoácidos (Treonina)",
    "Disponibilidad de fósforo",
    "Digestibilidad de fibra / MS / otros",
]

SPECIES_LIST = [
    "Gallinas",
    "Pollos",
    "Codornices",
    "Cerdos",
    "Conejos",
    "Patos",
    "Perros",
    "Gatos",
    "Hámsteres",
]


def render() -> None:
    render_module_header(
        "Laboratorio de Digestibilidad",
        "Registro bibliográfico y experimental por ingrediente, especie, nutriente y método. Sin valores inventados.",
        icon="🔬",
    )

    ingredientes = get_ingredientes()
    if not ingredientes:
        st.warning("No hay materias primas registradas.")
        return

    registros = get_digestibilidad_registros()

    tab_ficha, tab_add, tab_compare = st.tabs(
        ["Fichas por ingrediente", "Registrar dato bibliográfico / experimental", "Gráficas comparativas"]
    )

    with tab_ficha:
        ing_map = {f"{i['nombre']} ({i['categoria']})": i for i in ingredientes}
        sel_name = st.selectbox("Seleccionar materia prima", list(ing_map.keys()))
        ing = ing_map[sel_name]
        ing_regs = [r for r in registros if r["ingrediente_id"] == ing["id"]]

        st.markdown(
            f"""
            <div class="nm-card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span style="font-size:1.15rem;font-weight:700;color:#1B4332;">Ficha de digestibilidad: {ing['nombre']}</span>
                    {quality_badge_html(ing.get('nivel_confianza', 'Preliminar'))}
                </div>
                <div style="margin-top:8px;font-size:0.9rem;color:#3E4C44;">
                    <b>Digestibilidad proteína (tabla base):</b> {f"{ing['digestibilidad_proteina']}%" if ing.get('digestibilidad_proteina') is not None else "Sin información disponible"} &nbsp;|&nbsp;
                    <b>Digestibilidad energía (tabla base):</b> {f"{ing['digestibilidad_energia']}%" if ing.get('digestibilidad_energia') is not None else "Sin información disponible"} &nbsp;|&nbsp;
                    <b>Disponibilidad fósforo (P disp. / P total):</b> {f"{ing['fosforo_disponible']}% / {ing['fosforo_total']}%" if ing.get('fosforo_disponible') is not None else "Sin información disponible"}
                </div>
                <div style="margin-top:6px;font-size:0.85rem;color:#5C6B62;">
                    <b>Otros nutrientes:</b> {ing.get('digestibilidad_otros') or "Sin información disponible"}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("#### Registros documentados para este ingrediente")
        if not ing_regs:
            st.info("Sin información disponible de coeficientes bibliográficos o experimentales registrados para esta materia prima.")
        else:
            n_bib = sum(1 for r in ing_regs if r.get("tipo_dato") == "Bibliográfico")
            n_exp = sum(1 for r in ing_regs if r.get("tipo_dato") == "Experimental")
            st.caption(f"Registros bibliográficos: **{n_bib}** | Registros experimentales: **{n_exp}**")
            df_r = pd.DataFrame(ing_regs)
            st.dataframe(
                df_r[[
                    "id", "especie", "nutriente", "valor", "unidad",
                    "tipo_dato", "metodo_evaluacion", "fuente", "nivel_confianza", "observaciones", "fecha_registro",
                ]],
                use_container_width=True,
                hide_index=True,
            )
            del_id = st.selectbox(
                "Eliminar registro por ID (si es erróneo)",
                [None] + [r["id"] for r in ing_regs],
                format_func=lambda x: "Seleccione ID..." if x is None else f"Registro #{x}",
            )
            if del_id is not None and st.button("Eliminar registro seleccionado"):
                delete_digestibilidad_registro(int(del_id))
                st.success("Registro de digestibilidad eliminado.")
                st.rerun()

    with tab_add:
        st.markdown("#### Nuevo registro de digestibilidad o disponibilidad")
        with st.form("form_add_digestibilidad"):
            c1, c2, c3 = st.columns(3)
            ing_sel = c1.selectbox("Materia prima *", [i["nombre"] for i in ingredientes])
            especie = c2.selectbox("Especie evaluada *", SPECIES_LIST, format_func=format_species)
            nutriente = c3.selectbox("Nutriente / fracción *", DIGEST_CATEGORIES)

            c4, c5, c6, c7 = st.columns(4)
            valor = c4.number_input("Valor (%)", min_value=0.0, max_value=100.0, value=80.0, step=0.5)
            unidad = c5.text_input("Unidad", value="%")
            tipo_dato = c6.selectbox("Tipo de dato", ["Bibliográfico", "Experimental"])
            confianza = c7.selectbox("Nivel de confianza", ["Verificado", "Preliminar"])

            c8, c9 = st.columns(2)
            metodo = c8.text_input(
                "Método de evaluación *",
                placeholder="Ej: Digestibilidad ileal estandarizada (SID) / Balance fecal aparente",
            )
            fuente = c9.text_input(
                "Fuente bibliográfica o laboratorio *",
                placeholder="Ej: FEDNA (2023) / Rostagno et al. (2017) / Lab. Zootecnia",
            )
            obs = st.text_area("Observaciones (edad del animal, procesamiento, lote, etc.)")

            if st.form_submit_button("Guardar registro de digestibilidad", type="primary", use_container_width=True):
                if not metodo.strip() or not fuente.strip():
                    st.error("Debe especificar el método de evaluación y la fuente bibliográfica o experimental.")
                else:
                    ing_id = next(i["id"] for i in ingredientes if i["nombre"] == ing_sel)
                    add_digestibilidad_registro(
                        {
                            "ingrediente_id": ing_id,
                            "especie": especie,
                            "nutriente": nutriente,
                            "valor": valor,
                            "unidad": unidad.strip() or "%",
                            "tipo_dato": tipo_dato,
                            "metodo_evaluacion": metodo.strip(),
                            "fuente": fuente.strip(),
                            "nivel_confianza": confianza,
                            "observaciones": obs.strip(),
                        }
                    )
                    st.success("Registro de digestibilidad guardado.")
                    st.rerun()

    with tab_compare:
        st.markdown("#### Comparativas de digestibilidad registrada")
        if len(registros) < 2:
            st.info(
                "Sin información disponible suficiente para construir gráficas comparativas "
                "(se requieren al menos 2 registros válidos de digestibilidad). "
                "Registre valores bibliográficos o experimentales en la pestaña anterior."
            )
        else:
            df_all = pd.DataFrame(registros)
            nut_avail = sorted(df_all["nutriente"].unique())
            sel_nut = st.selectbox("Filtrar por nutriente", nut_avail)
            sub = df_all[df_all["nutriente"] == sel_nut]
            if len(sub) < 1:
                st.info("Sin registros para este nutriente.")
            else:
                fig = px.bar(
                    sub,
                    x="ingrediente_nombre",
                    y="valor",
                    color="especie",
                    pattern_shape="tipo_dato",
                    barmode="group",
                    text_auto=".1f",
                    hover_data=["tipo_dato", "metodo_evaluacion", "fuente", "nivel_confianza"],
                    title=f"Comparación (Bibliográfico vs Experimental): {sel_nut}",
                    color_discrete_sequence=["#1B4332", "#C89B3C", "#2D6A4F", "#40916C", "#74C69D"],
                )
                fig.update_layout(
                    yaxis_title="Digestibilidad / Disponibilidad (%)",
                    xaxis_title="Materia prima",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig, use_container_width=True)
                st.dataframe(
                    sub[[
                        "ingrediente_nombre", "especie", "valor", "unidad",
                        "tipo_dato", "metodo_evaluacion", "fuente", "nivel_confianza",
                    ]],
                    use_container_width=True,
                    hide_index=True,
                )
