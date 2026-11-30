"""
NutriMonog | Laboratorio de Nutrición Animal
Punto de entrada principal de la aplicación Streamlit.
Ejecución: streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from database.database import DATA_DIR, init_db
from modules import (
    comparador,
    dashboard,
    digestibilidad,
    formulador,
    historial,
    informes,
    materias_primas,
    multiespecies,
    perfil_animal,
    simulador,
)
from utils.excel_io import create_base_excel_file
from utils.ui_helpers import ensure_logo_png, load_custom_css

st.set_page_config(
    page_title="NutriMonog | Laboratorio de Nutrición Animal",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _bootstrap() -> None:
    if not st.session_state.get("_nutrimonog_bootstrapped"):
        init_db(seed=True)
        ensure_logo_png()
        base_xlsx = DATA_DIR / "base_nutricional.xlsx"
        if not base_xlsx.exists():
            create_base_excel_file(base_xlsx)
        st.session_state["_nutrimonog_bootstrapped"] = True


def main() -> None:
    _bootstrap()
    load_custom_css()

    logo_path = ensure_logo_png()

    with st.sidebar:
        col_logo, col_title = st.columns([0.35, 0.65])
        with col_logo:
            if logo_path.exists():
                st.image(str(logo_path), width=64)
        with col_title:
            st.markdown(
                """
                <div style="padding-top:4px;">
                    <div style="font-size:1.18rem;font-weight:700;color:#FFFFFF;line-height:1.1;">NutriMonog</div>
                    <div style="font-size:0.75rem;color:#F3D999;margin-top:3px;">Laboratorio de Nutrición Animal</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div style="font-size:0.78rem;color:#DCE8E0;font-style:italic;margin:6px 0 12px 0;">'
            '"Nutrición inteligente, formulación eficiente"</div>',
            unsafe_allow_html=True,
        )

        menu_items = [
            "1. Dashboard principal",
            "2. Perfil del animal",
            "3. Banco de materias primas",
            "4. Formulador inteligente",
            "5. Comparador de dietas",
            "6. Laboratorio de digestibilidad",
            "7. Explorador multiespecies",
            "8. Simulador económico",
            "9. Historial de formulaciones",
            "10. Informes y exportaciones",
        ]
        selected = st.radio("Navegación principal", menu_items, index=0)

        st.divider()
        st.markdown(
            """
            <div style="font-size:0.75rem;color:#D8E6DD;line-height:1.45;">
                <b>Control Científico:</b><br/>
                • <span style="color:#95D5B2;">Verificado</span>: respaldo documental.<br/>
                • <span style="color:#F3D999;">Preliminar</span>: pendiente de confirmación.<br/>
                • <span style="color:#F5B7B1;">Faltante</span>: nunca asumido como cero.
            </div>
            <hr style="border:none;border-top:1px solid rgba(255,255,255,0.16);margin:10px 0;"/>
            <div style="font-size:0.73rem;color:#E9D8A6;line-height:1.4;">
                <b>Creadores (MVZ · Unitrópico):</b><br/>
                • Diego Alejendro Bello Gonzales<br/>
                • Sara Sofia Montealegre Quibay<br/>
                • Juan Emanuel Paez Arias
            </div>
            """,
            unsafe_allow_html=True,
        )

    routes = {
        "1. Dashboard principal": dashboard.render,
        "2. Perfil del animal": perfil_animal.render,
        "3. Banco de materias primas": materias_primas.render,
        "4. Formulador inteligente": formulador.render,
        "5. Comparador de dietas": comparador.render,
        "6. Laboratorio de digestibilidad": digestibilidad.render,
        "7. Explorador multiespecies": multiespecies.render,
        "8. Simulador económico": simulador.render,
        "9. Historial de formulaciones": historial.render,
        "10. Informes y exportaciones": informes.render,
    }
    routes[selected]()


if __name__ == "__main__":
    main()
