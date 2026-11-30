"""
Módulo 9: Historial de formulaciones en SQLite.
Permite consultar, comparar, duplicar, editar, eliminar (con confirmación) y exportar.
"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from database.database import (
    delete_formulacion,
    get_concentrados,
    get_digestibilidad_registros,
    get_formulacion,
    get_formulaciones,
    get_ingredientes,
    save_formulacion,
    update_formulacion_meta,
)
from utils.exports import export_formulation_excel_bytes
from utils.ui_helpers import format_species, quality_badge_html, render_module_header


def render() -> None:
    render_module_header(
        "Historial de Formulaciones",
        "Registro persistente en SQLite de dietas formuladas: consulta, comparación, duplicación, edición, eliminación y exportación.",
        icon="🗂️",
    )

    formulaciones = get_formulaciones()
    if not formulaciones:
        st.info(
            "Todavía no hay formulaciones guardadas en la base de datos. "
            "Diríjase al **Formulador inteligente**, ejecute una optimización viable y pulse **Guardar formulación en el historial**."
        )
        return

    df_summary = pd.DataFrame(
        [
            {
                "ID": f["id"],
                "Fecha": f["fecha"],
                "Nombre": f["nombre"],
                "Especie": format_species(f["especie"]),
                "Modo": f["modo_optimizacion"],
                "Lote (kg)": f["lote_kg"],
                "Costo (COP/kg)": round(float(f["costo_cop_kg"]), 2),
                "Costo lote (COP)": round(float(f["costo_lote_cop"]), 0),
                "Validación": f["estado_validacion"],
            }
            for f in formulaciones
        ]
    )
    st.dataframe(df_summary, use_container_width=True, hide_index=True)

    tab_detail, tab_compare, tab_manage = st.tabs(
        ["Consultar y exportar", "Comparar dos formulaciones", "Duplicar / Editar / Eliminar"]
    )

    label_map = {f"#{f['id']} — {f['nombre']} ({f['fecha'][:16]})": f for f in formulaciones}

    with tab_detail:
        sel_lbl = st.selectbox("Seleccionar formulación para consultar", list(label_map.keys()))
        f_obj = label_map[sel_lbl]
        perfil_snap = json.loads(f_obj["perfil_snapshot_json"])
        ings = json.loads(f_obj["ingredientes_json"])
        nuts = json.loads(f_obj["resultados_nutricionales_json"])
        rests = json.loads(f_obj["restricciones_json"])
        advs = json.loads(f_obj.get("advertencias_json") or "[]")

        st.markdown(
            f"**{f_obj['nombre']}** | Especie: **{f_obj['especie']}** | "
            f"Estado: {quality_badge_html(f_obj['estado_validacion'])}",
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("Costo por kg", f"{float(f_obj['costo_cop_kg']):,.2f} COP/kg")
        c2.metric(f"Costo lote ({f_obj['lote_kg']:.1f} kg)", f"{float(f_obj['costo_lote_cop']):,.0f} COP")
        c3.metric("Modo", f_obj["modo_optimizacion"])

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("#### Ingredientes y proporciones")
            st.dataframe(pd.DataFrame(ings), use_container_width=True, hide_index=True)
        with col_b:
            st.markdown("#### Resultados nutricionales")
            nut_rows = [
                {
                    "Nutriente": v["nutriente"],
                    "Valor": (
                        f"{v['valor']:,.3f}"
                        if v.get("valor") is not None
                        else (f"Parcial: {v['valor_parcial']:,.3f}" if v.get("valor_parcial") is not None else "Faltante")
                    ),
                    "Unidad": v["unidad"],
                    "Cobertura (%)": v["cobertura_pct"],
                    "Estado": v["estado"],
                }
                for v in nuts.values()
            ]
            st.dataframe(pd.DataFrame(nut_rows), use_container_width=True, hide_index=True)

        if rests:
            st.markdown("#### Restricciones evaluadas")
            st.dataframe(pd.DataFrame(rests), use_container_width=True, hide_index=True)

        if advs:
            with st.expander("Advertencias registradas"):
                for a in advs:
                    st.markdown(f"- {a}")

        # Exportación directa desde historial
        eval_dict = {
            "batch_kg": float(f_obj["lote_kg"]),
            "total_proporcion_pct": 100.0,
            "costo_cop_kg": float(f_obj["costo_cop_kg"]),
            "costo_lote_cop": float(f_obj["costo_lote_cop"]),
            "costo_racion_diaria_cop": (
                float(f_obj["costo_cop_kg"]) * float(perfil_snap.get("consumo_diario_g") or 0) / 1000.0
                if perfil_snap.get("consumo_diario_g")
                else None
            ),
            "ingredientes": ings,
            "nutrientes": nuts,
            "cumplimiento": rests,
        }
        all_ings = get_ingredientes()
        sources = sorted({i.get("fuente_bibliografica", "") for i in all_ings if i.get("fuente_bibliografica")})
        conc = get_concentrados()
        comm_ref = next((c for c in conc if f_obj["especie"].lower()[:4] in c["especie_etapa"].lower()), conc[0] if conc else None)
        excel_bytes = export_formulation_excel_bytes(
            formulation_name=f_obj["nombre"],
            animal_profile=perfil_snap,
            evaluation=eval_dict,
            mode_label=f_obj["modo_optimizacion"],
            math_summary="Formulación almacenada en historial SQLite de NutriMonog.",
            commercial_ref=comm_ref,
            digest_records=get_digestibilidad_registros(),
            warnings=advs,
            sources=sources,
        )
        d1, d2 = st.columns(2)
        d1.download_button(
            "Exportar formulación a Excel (.xlsx)",
            data=excel_bytes,
            file_name=f"NutriMonog_formulacion_{f_obj['id']}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        d2.download_button(
            "Exportar tabla de ingredientes (.csv)",
            data=pd.DataFrame(ings).to_csv(index=False).encode("utf-8-sig"),
            file_name=f"NutriMonog_ingredientes_{f_obj['id']}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    with tab_compare:
        if len(formulaciones) < 2:
            st.info("Guarde al menos 2 formulaciones para compararlas entre sí.")
        else:
            ca, cb = st.columns(2)
            sel_a = ca.selectbox("Formulación A", list(label_map.keys()), key="hist_cmp_a")
            sel_b = cb.selectbox("Formulación B", list(label_map.keys()), index=1, key="hist_cmp_b")
            fa = label_map[sel_a]
            fb = label_map[sel_b]

            na = json.loads(fa["resultados_nutricionales_json"])
            nb = json.loads(fb["resultados_nutricionales_json"])

            cmp_rows = [
                {
                    "Indicador": "Costo (COP/kg)",
                    fa["nombre"]: f"{float(fa['costo_cop_kg']):,.2f}",
                    fb["nombre"]: f"{float(fb['costo_cop_kg']):,.2f}",
                },
                {
                    "Indicador": "Estado validación",
                    fa["nombre"]: fa["estado_validacion"],
                    fb["nombre"]: fb["estado_validacion"],
                },
            ]
            for k in ("proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_total", "fosforo_disponible"):
                va = na.get(k, {}).get("valor")
                vb = nb.get(k, {}).get("valor")
                lbl = na.get(k, {}).get("nutriente", k)
                unit = na.get(k, {}).get("unidad", "")
                cmp_rows.append(
                    {
                        "Indicador": f"{lbl} ({unit})",
                        fa["nombre"]: f"{va:.3f}" if va is not None else "Faltante",
                        fb["nombre"]: f"{vb:.3f}" if vb is not None else "Faltante",
                    }
                )
            st.dataframe(pd.DataFrame(cmp_rows), use_container_width=True, hide_index=True)

    with tab_manage:
        sel_m = st.selectbox("Seleccionar formulación", list(label_map.keys()), key="hist_manage_sel")
        fm = get_formulacion(label_map[sel_m]["id"])
        if fm:
            with st.form("form_edit_hist"):
                new_name = st.text_input("Nombre", value=fm["nombre"])
                new_status = st.selectbox(
                    "Estado de validación",
                    ["Preliminar", "Verificado", "Faltante"],
                    index=["Preliminar", "Verificado", "Faltante"].index(fm["estado_validacion"])
                    if fm["estado_validacion"] in ("Preliminar", "Verificado", "Faltante")
                    else 0,
                )
                new_notes = st.text_area("Notas", value=fm.get("notas") or "")
                b1, b2, b3 = st.columns(3)
                btn_save = b1.form_submit_button("Guardar edición", type="primary", use_container_width=True)
                btn_dup = b2.form_submit_button("Duplicar formulación", use_container_width=True)
                btn_del = b3.form_submit_button("Solicitar eliminación", use_container_width=True)

                if btn_save:
                    update_formulacion_meta(fm["id"], new_name.strip(), new_status, new_notes.strip())
                    st.success("Formulación actualizada.")
                    st.rerun()

                if btn_dup:
                    save_formulacion(
                        nombre=f"{fm['nombre']} (Copia)",
                        especie=fm["especie"],
                        perfil_id=fm.get("perfil_id"),
                        perfil_snapshot=json.loads(fm["perfil_snapshot_json"]),
                        modo_optimizacion=fm["modo_optimizacion"],
                        lote_kg=float(fm["lote_kg"]),
                        costo_cop_kg=float(fm["costo_cop_kg"]),
                        costo_lote_cop=float(fm["costo_lote_cop"]),
                        ingredientes_list=json.loads(fm["ingredientes_json"]),
                        resultados_nutricionales=json.loads(fm["resultados_nutricionales_json"]),
                        restricciones_list=json.loads(fm["restricciones_json"]),
                        estado_validacion=fm["estado_validacion"],
                        advertencias=json.loads(fm.get("advertencias_json") or "[]"),
                        notas=fm.get("notas") or "",
                    )
                    st.success("Formulación duplicada.")
                    st.rerun()

                if btn_del:
                    st.session_state["confirm_delete_form_id"] = fm["id"]

            if st.session_state.get("confirm_delete_form_id") == fm["id"]:
                st.error(f"¿Confirma eliminar la formulación #{fm['id']} ({fm['nombre']})?")
                dc1, dc2 = st.columns(2)
                if dc1.button("Sí, eliminar definitivamente", type="primary"):
                    delete_formulacion(fm["id"])
                    st.session_state.pop("confirm_delete_form_id", None)
                    st.success("Formulación eliminada.")
                    st.rerun()
                if dc2.button("Cancelar"):
                    st.session_state.pop("confirm_delete_form_id", None)
                    st.rerun()
