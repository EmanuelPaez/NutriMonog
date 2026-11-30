"""
Módulo 10: Informes técnicos descargables (PDF y Excel) e importación/actualización de Excel.
Distingue claramente entre datos verificados, preliminares y faltantes.
"""

from __future__ import annotations

import json
from typing import Any, Dict

import pandas as pd
import streamlit as st

from database.database import (
    DATA_DIR,
    get_concentrados,
    get_digestibilidad_registros,
    get_formulaciones,
    get_ingredientes,
    get_perfil_activo,
)
from utils.calculations import evaluate_baseline_excel_diet
from utils.excel_io import (
    apply_excel_import,
    create_base_excel_file,
    generate_ingredient_template_bytes,
    parse_nutrimonog_excel,
)
from utils.exports import export_formulation_excel_bytes, export_formulation_pdf_bytes
from utils.nutrition import generate_scientific_warnings
from utils.ui_helpers import render_module_header


def render() -> None:
    render_module_header(
        "Informes y Exportaciones",
        "Generación de informes técnicos en PDF y Excel, e importación validada de NutriMonog_base_nutricional.xlsx.",
        icon="📄",
    )

    tab_rep, tab_imp = st.tabs(
        ["Generar informe técnico (PDF / Excel)", "Importación y actualización de Excel"]
    )

    with tab_rep:
        perfil = get_perfil_activo() or {}
        ingredientes = get_ingredientes()
        formulaciones = get_formulaciones()
        concentrados = get_concentrados()
        digest_records = get_digestibilidad_registros()
        baseline = evaluate_baseline_excel_diet(ingredientes, animal_profile=perfil, batch_kg=100.0)

        source_options: Dict[str, Any] = {}
        opt_payload = st.session_state.get("last_opt_payload")
        if opt_payload and opt_payload["result"].feasible:
            source_options[f"Última optimización en sesión: {opt_payload['name']}"] = ("session", opt_payload)
        for f in formulaciones:
            source_options[f"Historial #{f['id']} — {f['nombre']} ({f['fecha'][:10]})"] = ("db", f)
        if baseline:
            source_options["Fórmula original del Excel (1,000 g — referencia preliminar)"] = ("baseline", baseline)

        if not source_options:
            st.warning("No hay dietas disponibles para generar informe.")
            return

        sel_src = st.selectbox("Seleccionar dieta base para el informe técnico", list(source_options.keys()))
        kind, obj = source_options[sel_src]

        if kind == "session":
            f_name = obj["name"]
            f_profile = obj["profile"]
            f_eval = obj["result"].evaluation
            f_mode = obj["mode_label"]
            f_math = obj["result"].mathematical_summary
            f_warnings = generate_scientific_warnings(
                obj["ingredients_used"],
                f_profile.get("especie", "Monogástrico"),
                f_eval["nutrientes"],
                profile_pending=bool(f_profile.get("pendiente_validacion_bibliografica", 1)),
            )
        elif kind == "db":
            f_name = obj["nombre"]
            f_profile = json.loads(obj["perfil_snapshot_json"])
            ings_l = json.loads(obj["ingredientes_json"])
            nuts_d = json.loads(obj["resultados_nutricionales_json"])
            rest_l = json.loads(obj["restricciones_json"])
            f_warnings = json.loads(obj.get("advertencias_json") or "[]")
            f_mode = obj["modo_optimizacion"]
            f_math = "Formulación almacenada en base de datos SQLite de NutriMonog."
            consumo = f_profile.get("consumo_diario_g")
            f_eval = {
                "batch_kg": float(obj["lote_kg"]),
                "total_proporcion_pct": 100.0,
                "costo_cop_kg": float(obj["costo_cop_kg"]),
                "costo_lote_cop": float(obj["costo_lote_cop"]),
                "costo_racion_diaria_cop": (float(obj["costo_cop_kg"]) * float(consumo) / 1000.0) if consumo else None,
                "ingredientes": ings_l,
                "nutrientes": nuts_d,
                "cumplimiento": rest_l,
            }
        else:
            f_name = "Fórmula original del Excel (Referencia preliminar)"
            f_profile = perfil
            f_eval = obj
            f_mode = "Fórmula original registrada en hoja Excel"
            f_math = "Proporciones fijas originales de 1,000 g del Excel base."
            f_warnings = generate_scientific_warnings(
                ingredientes,
                perfil.get("especie", "Gallinas"),
                f_eval["nutrientes"],
                profile_pending=bool(perfil.get("pendiente_validacion_bibliografica", 1)),
            )

        conc_choices = ["Ninguno"] + [f"{c['especie_etapa']} — {c['marca_producto']} ({c['precio_cop_kg']:,.0f} COP/kg)" for c in concentrados]
        sel_conc = st.selectbox("Concentrado comercial para incluir en la comparación", conc_choices, index=1 if len(conc_choices) > 1 else 0)
        comm_ref = None
        if sel_conc != "Ninguno":
            idx_c = conc_choices.index(sel_conc) - 1
            comm_ref = concentrados[idx_c]

        sources = sorted({i.get("fuente_bibliografica", "") for i in ingredientes if i.get("fuente_bibliografica")})

        st.markdown("#### Vista previa del contenido del informe")
        st.write(f"**Dieta:** {f_name} | **Costo:** {f_eval['costo_cop_kg']:,.2f} COP/kg | **Ingredientes:** {len(f_eval['ingredientes'])}")
        st.dataframe(pd.DataFrame(f_eval["ingredientes"]), use_container_width=True, hide_index=True)

        excel_bytes = export_formulation_excel_bytes(
            formulation_name=f_name,
            animal_profile=f_profile,
            evaluation=f_eval,
            mode_label=f_mode,
            math_summary=f_math,
            commercial_ref=comm_ref,
            digest_records=digest_records,
            warnings=f_warnings,
            sources=sources,
        )
        pdf_bytes = export_formulation_pdf_bytes(
            formulation_name=f_name,
            animal_profile=f_profile,
            evaluation=f_eval,
            mode_label=f_mode,
            math_summary=f_math,
            commercial_ref=comm_ref,
            digest_records=digest_records,
            warnings=f_warnings,
            sources=sources,
        )

        d1, d2 = st.columns(2)
        d1.download_button(
            "Descargar Informe Técnico en PDF (.pdf)",
            data=pdf_bytes,
            file_name="NutriMonog_informe_tecnico.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
        d2.download_button(
            "Descargar Informe Técnico en Excel (.xlsx)",
            data=excel_bytes,
            file_name="NutriMonog_informe_tecnico.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    with tab_imp:
        st.markdown("#### Cargar `NutriMonog_base_nutricional.xlsx` o libro compatible")
        st.caption(
            "Hojas reconocidas: Materias primas original, Banco nutricional preliminar, "
            "Perfil y requerimientos, Concentrados comerciales, Control y advertencias."
        )

        b1, b2 = st.columns(2)
        with b1:
            st.download_button(
                "Descargar plantilla para nuevas materias primas (.xlsx)",
                data=generate_ingredient_template_bytes(),
                file_name="NutriMonog_plantilla_materias_primas.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with b2:
            base_xlsx = DATA_DIR / "base_nutricional.xlsx"
            if not base_xlsx.exists():
                create_base_excel_file(base_xlsx)
            st.download_button(
                "Descargar Excel base inicial (`base_nutricional.xlsx`)",
                data=base_xlsx.read_bytes(),
                file_name="NutriMonog_base_nutricional.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        uploaded = st.file_uploader("Subir archivo Excel (.xlsx) para validar e importar", type=["xlsx"], key="excel_upload_reports")
        if uploaded is not None:
            parsed = parse_nutrimonog_excel(uploaded.getvalue())
            st.write("Hojas encontradas en el archivo:", parsed["sheets_found"])
            st.write("Hojas oficiales reconocidas:", parsed["recognized_sheets"])

            if parsed["errors"]:
                for e in parsed["errors"]:
                    st.error(e)
            else:
                for w in parsed["warnings"]:
                    st.warning(w)
                st.success(
                    f"Validación superada. Registros listos: {len(parsed['ingredients'])} ingredientes, "
                    f"{len(parsed['commercial'])} concentrados comerciales."
                )
                if parsed["ingredients"]:
                    st.dataframe(pd.DataFrame(parsed["ingredients"]), use_container_width=True, hide_index=True)

                confirm_ow = st.checkbox(
                    "Confirmar sobrescritura de ingredientes y perfil animal existentes con el mismo nombre",
                    value=False,
                    key="confirm_ow_reports",
                )
                if st.button("Importar datos al sistema NutriMonog", type="primary"):
                    summary = apply_excel_import(parsed, overwrite_existing=confirm_ow)
                    st.success(
                        f"Resultado: {summary['ingredientes_agregados']} agregados, "
                        f"{summary['ingredientes_actualizados']} actualizados, "
                        f"{summary['ingredientes_omitidos']} omitidos, "
                        f"{summary['concentrados_agregados']} concentrados nuevos."
                    )
                    st.rerun()
