"""
Módulo 7: Explorador multiespecies para monogástricos.
Cubre las 9 especies iniciales sin reutilizar automáticamente los requerimientos
de gallinas. Incluye modo exploratorio cuando faltan requerimientos y la función
'¿Qué especies puedo alimentar con mi banco de ingredientes?'.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.database import (
    get_digestibilidad_registros,
    get_ingredientes,
    get_requerimientos_especies,
    save_perfil,
    save_requerimiento_especie,
)
from utils.nutrition import build_species_compatibility_matrix
from utils.ui_helpers import format_species, quality_badge_html, render_module_header


def _opt_float_input(col, label: str, current, key_p: str):
    txt = "" if current is None else f"{current}"
    raw = col.text_input(label, value=txt, placeholder="Pendiente", key=f"{key_p}_{label}")
    s = raw.strip().replace(",", ".")
    if not s or s.lower() in {"pendiente", "none", "nan"}:
        return None
    try:
        return float(s)
    except ValueError:
        col.warning(f"Valor inválido en {label}")
        return None


def render() -> None:
    render_module_header(
        "Explorador Multiespecies",
        "Exploración de requerimientos propios por especie monogástrica y matriz informativa de compatibilidad con el banco de ingredientes.",
        icon="🐾",
    )

    all_reqs = get_requerimientos_especies()
    ingredientes = get_ingredientes()
    digest_records = get_digestibilidad_registros()

    species_names = []
    for r in all_reqs:
        if r["especie"] not in species_names:
            species_names.append(r["especie"])

    tab_explore, tab_matrix = st.tabs(
        ["Explorar / Configurar Especie", "¿Qué especies puedo alimentar con mi banco de ingredientes?"]
    )

    with tab_explore:
        sel_species = st.selectbox("Seleccionar especie monogástrica", species_names, format_func=format_species)
        sp_rows = [r for r in all_reqs if r["especie"] == sel_species]
        stage_map = {f"{r['etapa_fisiologica']} — {r['objetivo_productivo']}": r for r in sp_rows}
        sel_stage_lbl = st.selectbox("Etapa fisiológica y objetivo productivo", list(stage_map.keys()))
        req = stage_map[sel_stage_lbl]

        has_core_reqs = all(
            req.get(k) is not None
            for k in ("proteina_min", "energia_min", "calcio_min", "fosforo_disp_min")
        )

        st.markdown(
            f"**Estado actual de requerimientos:** {quality_badge_html(req.get('estado_validacion', 'Faltante'))}",
            unsafe_allow_html=True,
        )

        if not has_core_reqs:
            st.warning(
                f"MODO EXPLORATORIO ({sel_species}): No existen requerimientos cuantitativos completos para esta especie/etapa. "
                "NutriMonog NO reutiliza los requerimientos de gallinas ni permite afirmar que una formulación esté validada nutricionalmente. "
                "Ingrese abajo los requerimientos bibliográficos específicos para habilitar formulaciones completas."
            )
        elif req.get("estado_validacion") != "Verificado":
            st.info(
                f"Los requerimientos de {sel_species} están marcados como '{req.get('estado_validacion')}'. "
                "Valide con fuente técnica (NRC / FEDNA / FEDIAF / Rostagno) antes de uso productivo."
            )

        st.markdown(f"**Restricciones fisiológicas y notas de la especie:** {req.get('restricciones_especificas') or 'Sin notas'}")

        # Ingredientes disponibles con datos para la especie
        st.markdown("#### Materias primas disponibles en el banco y cobertura para esta especie")
        ing_status_rows = []
        for ing in ingredientes:
            missing = []
            for k, lbl in [
                ("proteina_cruda", "PC"),
                ("energia_metabolizable", "EM"),
                ("calcio", "Ca"),
                ("fosforo_disponible", "P disp."),
            ]:
                if ing.get(k) is None:
                    missing.append(lbl)
            sp_match = sel_species.lower()[:4] in (ing.get("especies_disponibles") or "").lower() or "multiespecie" in (ing.get("especies_disponibles") or "").lower()
            ing_status_rows.append(
                {
                    "Ingrediente": ing["nombre"],
                    "Precio (COP/kg)": ing["precio_cop_kg"],
                    "Asociado a especie": "Sí" if sp_match else "Sin especificar",
                    "Datos faltantes": ", ".join(missing) if missing else "Macronutrientes básicos completos",
                    "Confianza": ing["nivel_confianza"],
                }
            )
        st.dataframe(pd.DataFrame(ing_status_rows), use_container_width=True, hide_index=True)

        st.divider()
        st.markdown("#### Editar o ingresar requerimientos propios de la especie")
        kp = f"sp_{req['id']}"
        with st.form(f"form_req_sp_{req['id']}"):
            c1, c2 = st.columns(2)
            etapa = c1.text_input("Etapa fisiológica", value=req.get("etapa_fisiologica", ""))
            objetivo = c2.text_input("Objetivo productivo", value=req.get("objetivo_productivo", ""))

            n1, n2, n3, n4 = st.columns(4)
            p_min = _opt_float_input(n1, "Proteína mín (%)", req.get("proteina_min"), kp)
            p_max = _opt_float_input(n2, "Proteína máx (%)", req.get("proteina_max"), kp)
            e_min = _opt_float_input(n3, "Energía mín (kcal/kg)", req.get("energia_min"), kp)
            e_max = _opt_float_input(n4, "Energía máx (kcal/kg)", req.get("energia_max"), kp)

            m1, m2, m3, m4 = st.columns(4)
            f_min = _opt_float_input(m1, "Fibra mín (%)", req.get("fibra_min"), kp)
            f_max = _opt_float_input(m2, "Fibra máx (%)", req.get("fibra_max"), kp)
            ca_min = _opt_float_input(m3, "Calcio mín (%)", req.get("calcio_min"), kp)
            ca_max = _opt_float_input(m4, "Calcio máx (%)", req.get("calcio_max"), kp)

            p1, p2, p3 = st.columns(3)
            pd_min = _opt_float_input(p1, "P disp. mín (%)", req.get("fosforo_disp_min"), kp)
            pd_max = _opt_float_input(p2, "P disp. máx (%)", req.get("fosforo_disp_max"), kp)
            estado = p3.selectbox(
                "Estado de validación",
                ["Faltante", "Preliminar", "Verificado"],
                index=["Faltante", "Preliminar", "Verificado"].index(req.get("estado_validacion", "Faltante")),
            )

            restr = st.text_area("Restricciones específicas de la especie", value=req.get("restricciones_especificas") or "")
            fuente = st.text_input("Fuente bibliográfica específica *", value=req.get("fuente") or "")
            notas = st.text_area("Notas", value=req.get("notas") or "")

            b1, b2 = st.columns(2)
            save_sp_btn = b1.form_submit_button("Guardar requerimientos de esta especie", type="primary", use_container_width=True)
            activate_btn = b2.form_submit_button("Enviar como perfil activo al Formulador", use_container_width=True)

            if save_sp_btn or activate_btn:
                payload = {
                    "especie": sel_species,
                    "etapa_fisiologica": etapa.strip(),
                    "objetivo_productivo": objetivo.strip(),
                    "proteina_min": p_min,
                    "proteina_max": p_max,
                    "energia_min": e_min,
                    "energia_max": e_max,
                    "fibra_min": f_min,
                    "fibra_max": f_max,
                    "calcio_min": ca_min,
                    "calcio_max": ca_max,
                    "fosforo_disp_min": pd_min,
                    "fosforo_disp_max": pd_max,
                    "restricciones_especificas": restr.strip(),
                    "fuente": fuente.strip(),
                    "estado_validacion": estado,
                    "notas": notas.strip(),
                }
                save_requerimiento_especie(payload, req_id=req["id"])
                if activate_btn:
                    if not all(v is not None for v in (p_min, e_min, ca_min, pd_min)):
                        st.warning("Se guardó la especie, pero faltan requerimientos cuantitativos mínimos para activar un perfil completo en el Formulador.")
                    else:
                        save_perfil(
                            {
                                "nombre_perfil": f"{sel_species} — {etapa}",
                                "especie": sel_species,
                                "raza_genetica": "Por definir",
                                "peso_kg": 1.0,
                                "edad": "Según etapa",
                                "sexo": "Hembra",
                                "etapa_fisiologica": etapa,
                                "sistema_produccion": "Estándar",
                                "objetivo_productivo": objetivo,
                                "consumo_diario_g": 100.0,
                                "proteina_min": p_min,
                                "proteina_max": p_max,
                                "energia_min": e_min,
                                "energia_max": e_max,
                                "fibra_max": f_max,
                                "calcio_min": ca_min,
                                "calcio_max": ca_max,
                                "fosforo_disp_min": pd_min,
                                "fosforo_disp_max": pd_max,
                                "estado_validacion": estado,
                                "pendiente_validacion_bibliografica": 0 if estado == "Verificado" else 1,
                                "notas": f"Fuente: {fuente}. {notas}",
                            },
                            set_active=True,
                        )
                        st.success(f"Perfil activo actualizado a {sel_species} — {etapa}. Puede ir al Formulador inteligente.")
                else:
                    st.success("Requerimientos de la especie actualizados.")
                    st.rerun()

    with tab_matrix:
        st.markdown("#### ¿Qué especies puedo alimentar con mi banco de ingredientes?")
        st.info(
            "Matriz de compatibilidad informativa basada en la disponibilidad real de datos nutricionales y requerimientos por especie. "
            "No constituye una certificación automática de seguridad alimentaria."
        )
        matrix = build_species_compatibility_matrix(all_reqs, ingredientes, digest_records)
        df_matrix = pd.DataFrame(matrix)
        if not df_matrix.empty and "Especie" in df_matrix.columns:
            df_matrix["Especie"] = df_matrix["Especie"].map(format_species)
        st.dataframe(df_matrix, use_container_width=True, hide_index=True)
