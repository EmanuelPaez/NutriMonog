"""
Módulo 3: Banco de materias primas editable.
Preserva valores desconocidos como Pendiente/None (nunca los sustituye por 0),
permite búsqueda, filtros, edición completa, creación, eliminación con confirmación
e importación/plantilla Excel.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import pandas as pd
import streamlit as st

from database.database import delete_ingrediente, get_ingredientes, upsert_ingrediente
from utils.excel_io import apply_excel_import, generate_ingredient_template_bytes, parse_nutrimonog_excel
from utils.ui_helpers import render_module_header
from utils.validations import validate_ingredient_payload


def _opt_input(col, label: str, current: Optional[float], min_v: float = 0.0, max_v: float = 100.0, step: float = 0.1, key_prefix: str = "") -> Optional[float]:
    txt_val = "" if current is None else f"{current}"
    raw = col.text_input(
        label,
        value=txt_val,
        placeholder="Pendiente",
        key=f"{key_prefix}_{label}",
        help="Dejar vacío cuando el dato sea desconocido/pendiente. Nunca escribir 0 si el valor no es realmente cero.",
    )
    s = raw.strip().replace(",", ".")
    if not s or s.lower() in {"pendiente", "none", "nan", "na"}:
        return None
    try:
        return float(s)
    except ValueError:
        col.warning(f"Valor no numérico en '{label}'; se interpretará como inválido.")
        return -9999.0


def render() -> None:
    render_module_header(
        "Banco de Materias Primas",
        "Base nutricional editable. Los valores iniciales son estimaciones preliminares del Excel; datos faltantes permanecen como Pendiente.",
        icon="🌾",
    )

    st.info(
        "Respaldo científico: las materias primas iniciales cuentan con composición, aminoácidos y digestibilidad documentados en fuentes bibliográficas "
        "(Feedipedia / INRAE-CIRAD-AFZ, FEDNA, Rostagno, NRC y ensayos publicados en aves). Verifique siempre análisis bromatológicos de lote en granja."
    )

    ingredientes = get_ingredientes()

    # Barra de búsqueda y filtros
    f1, f2, f3, f4 = st.columns([2, 1.2, 1.2, 1.2])
    search_q = f1.text_input("Buscar materia prima o nota", placeholder="Ej: maíz, soya, moringa...")
    categories = ["Todas"] + sorted({i.get("categoria", "General") for i in ingredientes})
    cat_filter = f2.selectbox("Categoría", categories)
    conf_filter = f3.selectbox("Nivel de confianza", ["Todos", "Verificado", "Preliminar", "Faltante"])
    missing_filter = f4.selectbox("Completitud", ["Todos", "Con datos faltantes", "Macronutrientes básicos completos"])

    filtered = []
    for ing in ingredientes:
        if search_q:
            q = search_q.lower()
            if q not in (ing["nombre"] or "").lower() and q not in (ing.get("notas") or "").lower():
                continue
        if cat_filter != "Todas" and ing.get("categoria") != cat_filter:
            continue
        if conf_filter != "Todos" and ing.get("nivel_confianza") != conf_filter:
            continue
        has_basic = all(
            ing.get(k) is not None
            for k in ("proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_total")
        )
        if missing_filter == "Con datos faltantes" and has_basic and ing.get("fosforo_disponible") is not None:
            continue
        if missing_filter == "Macronutrientes básicos completos" and not has_basic:
            continue
        filtered.append(ing)

    def _fmt(v: Optional[float], dec: int = 2) -> str:
        return "Pendiente" if v is None else f"{v:,.{dec}f}"

    table_rows = [
        {
            "ID": ing["id"],
            "Materia prima": ing["nombre"],
            "Categoría": ing.get("categoria", ""),
            "Precio (COP/kg)": f"{ing['precio_cop_kg']:,.1f}",
            "Cant. Excel (g)": _fmt(ing.get("cantidad_original_g"), 1),
            "PC (%)": _fmt(ing.get("proteina_cruda"), 2),
            "EM (kcal/kg)": _fmt(ing.get("energia_metabolizable"), 0),
            "Fibra (%)": _fmt(ing.get("fibra_cruda"), 2),
            "Calcio (%)": _fmt(ing.get("calcio"), 2),
            "P total (%)": _fmt(ing.get("fosforo_total"), 3),
            "P disp. (%)": _fmt(ing.get("fosforo_disponible"), 3),
            "Incl. mín–máx (%)": f"{ing.get('inclusion_min', 0):.1f}–{ing.get('inclusion_max', 100):.1f}%",
            "Confianza": ing.get("nivel_confianza", "Preliminar"),
            "Activo": "Sí" if ing.get("activo", 1) == 1 else "No",
        }
        for ing in filtered
    ]

    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

    tab_edit, tab_add, tab_excel = st.tabs(
        ["Editar / Eliminar ingrediente", "Agregar nuevo ingrediente", "Importar / Plantilla Excel"]
    )

    with tab_edit:
        if not ingredientes:
            st.info("No hay ingredientes para editar.")
        else:
            ing_map = {f"{i['id']} — {i['nombre']} ({i['nivel_confianza']})": i for i in ingredientes}
            selected_lbl = st.selectbox("Seleccione el ingrediente a editar", list(ing_map.keys()))
            cur = ing_map[selected_lbl]
            kp = f"edit_{cur['id']}"

            with st.form(f"form_edit_ing_{cur['id']}"):
                c1, c2, c3, c4 = st.columns([2, 1.3, 1, 1])
                nombre = c1.text_input("Nombre *", value=cur["nombre"])
                categoria = c2.text_input("Categoría", value=cur.get("categoria") or "General")
                precio_cop_kg = c3.number_input("Precio COP/kg *", min_value=0.0, value=float(cur["precio_cop_kg"]), step=50.0)
                activo = c4.checkbox("Habilitado", value=bool(cur.get("activo", 1)))

                st.markdown("**Composición nutricional (vacío = Pendiente / Desconocido)**")
                n1, n2, n3, n4, n5, n6 = st.columns(6)
                pc = _opt_input(n1, "Proteína cruda (%)", cur.get("proteina_cruda"), key_prefix=kp)
                em = _opt_input(n2, "Energía met. (kcal/kg)", cur.get("energia_metabolizable"), key_prefix=kp)
                fib = _opt_input(n3, "Fibra cruda (%)", cur.get("fibra_cruda"), key_prefix=kp)
                ca = _opt_input(n4, "Calcio (%)", cur.get("calcio"), key_prefix=kp)
                pt = _opt_input(n5, "Fósforo total (%)", cur.get("fosforo_total"), key_prefix=kp)
                pd_v = _opt_input(n6, "Fósforo disp. (%)", cur.get("fosforo_disponible"), key_prefix=kp)

                st.markdown("**Aminoácidos, humedad y digestibilidad resumida**")
                a1, a2, a3, a4, a5, a6 = st.columns(6)
                lis = _opt_input(a1, "Lisina (%)", cur.get("lisina"), key_prefix=kp)
                met = _opt_input(a2, "Metionina (%)", cur.get("metionina"), key_prefix=kp)
                tre = _opt_input(a3, "Treonina (%)", cur.get("treonina"), key_prefix=kp)
                tri = _opt_input(a4, "Triptófano (%)", cur.get("triptofano"), key_prefix=kp)
                hum = _opt_input(a5, "Humedad (%)", cur.get("humedad"), key_prefix=kp)
                ms = _opt_input(a6, "Materia seca (%)", cur.get("materia_seca"), key_prefix=kp)

                d1, d2, d3, d4 = st.columns(4)
                dp = _opt_input(d1, "Digest. proteína (%)", cur.get("digestibilidad_proteina"), key_prefix=kp)
                de = _opt_input(d2, "Digest. energía (%)", cur.get("digestibilidad_energia"), key_prefix=kp)
                dig_otros = d3.text_input("Digestibilidad otros", value=cur.get("digestibilidad_otros") or "")
                cant_orig = _opt_input(d4, "Cantidad Excel orig. (g)", cur.get("cantidad_original_g"), key_prefix=kp)

                l1, l2, l3, l4 = st.columns(4)
                inc_min = l1.number_input("Inclusión mín (%)", min_value=0.0, max_value=100.0, value=float(cur.get("inclusion_min") or 0.0), step=0.5)
                inc_max = l2.number_input("Inclusión máx (%)", min_value=0.0, max_value=100.0, value=float(cur.get("inclusion_max") or 100.0), step=0.5)
                conf = l3.selectbox(
                    "Nivel de confianza",
                    ["Verificado", "Preliminar", "Faltante"],
                    index=["Verificado", "Preliminar", "Faltante"].index(cur.get("nivel_confianza", "Preliminar")),
                )
                fecha_act = l4.text_input("Fecha actualización", value=cur.get("fecha_actualizacion") or datetime.now().strftime("%Y-%m-%d"))

                m1, m2 = st.columns(2)
                especies_disp = m1.text_input("Especies con información", value=cur.get("especies_disponibles") or "")
                fuente_bib = m2.text_input("Fuente bibliográfica", value=cur.get("fuente_bibliografica") or "")
                notas = st.text_area("Notas / verificación", value=cur.get("notas") or "")

                b_save, b_del = st.columns([2, 1])
                save_btn = b_save.form_submit_button("Guardar cambios del ingrediente", type="primary", use_container_width=True)
                del_btn = b_del.form_submit_button("Solicitar eliminación", use_container_width=True)

                if save_btn:
                    payload = {
                        "nombre": nombre.strip(),
                        "categoria": categoria.strip() or "General",
                        "cantidad_original_g": cant_orig,
                        "precio_cop_kg": precio_cop_kg,
                        "proteina_cruda": pc,
                        "energia_metabolizable": em,
                        "fibra_cruda": fib,
                        "calcio": ca,
                        "fosforo_total": pt,
                        "fosforo_disponible": pd_v,
                        "lisina": lis,
                        "metionina": met,
                        "treonina": tre,
                        "triptofano": tri,
                        "digestibilidad_proteina": dp,
                        "digestibilidad_energia": de,
                        "digestibilidad_otros": dig_otros.strip() or None,
                        "humedad": hum,
                        "materia_seca": ms,
                        "inclusion_min": inc_min,
                        "inclusion_max": inc_max,
                        "especies_disponibles": especies_disp.strip(),
                        "fuente_bibliografica": fuente_bib.strip(),
                        "fecha_actualizacion": fecha_act.strip(),
                        "nivel_confianza": conf,
                        "notas": notas.strip(),
                        "activo": 1 if activo else 0,
                    }
                    ok, errs = validate_ingredient_payload(payload)
                    if not ok:
                        for e in errs:
                            st.error(e)
                    else:
                        upsert_ingrediente(payload, ing_id=cur["id"])
                        st.success(f"Ingrediente '{nombre}' actualizado.")
                        st.rerun()

                if del_btn:
                    st.session_state["confirm_delete_ing_id"] = cur["id"]
                    st.session_state["confirm_delete_ing_name"] = cur["nombre"]

            if st.session_state.get("confirm_delete_ing_id") == cur["id"]:
                st.error(f"¿Confirma eliminar permanentemente **{cur['nombre']}** del banco?")
                cd1, cd2 = st.columns(2)
                if cd1.button("Confirmar eliminación", type="primary", key=f"conf_del_{cur['id']}"):
                    delete_ingrediente(cur["id"])
                    st.session_state.pop("confirm_delete_ing_id", None)
                    st.success("Ingrediente eliminado.")
                    st.rerun()
                if cd2.button("Cancelar", key=f"canc_del_{cur['id']}"):
                    st.session_state.pop("confirm_delete_ing_id", None)
                    st.rerun()

    with tab_add:
        kp_add = "add_new"
        with st.form("form_add_ingrediente"):
            c1, c2, c3 = st.columns([2, 1.3, 1])
            nombre_new = c1.text_input("Nombre del nuevo ingrediente *", placeholder="Ej: Torta de palmiste")
            cat_new = c2.text_input("Categoría", value="General")
            precio_new = c3.number_input("Precio COP/kg *", min_value=0.0, value=1500.0, step=50.0)

            n1, n2, n3, n4, n5, n6 = st.columns(6)
            pc_n = _opt_input(n1, "Proteína cruda (%)", None, key_prefix=kp_add)
            em_n = _opt_input(n2, "Energía met. (kcal/kg)", None, key_prefix=kp_add)
            fib_n = _opt_input(n3, "Fibra cruda (%)", None, key_prefix=kp_add)
            ca_n = _opt_input(n4, "Calcio (%)", None, key_prefix=kp_add)
            pt_n = _opt_input(n5, "Fósforo total (%)", None, key_prefix=kp_add)
            pd_n = _opt_input(n6, "Fósforo disp. (%)", None, key_prefix=kp_add)

            l1, l2, l3, l4 = st.columns(4)
            inc_min_n = l1.number_input("Inclusión mín (%)", min_value=0.0, max_value=100.0, value=0.0)
            inc_max_n = l2.number_input("Inclusión máx (%)", min_value=0.0, max_value=100.0, value=100.0)
            conf_n = l3.selectbox("Nivel de confianza", ["Preliminar", "Verificado", "Faltante"])
            esp_n = l4.text_input("Especies disponibles", value="Por definir")

            fuente_n = st.text_input("Fuente bibliográfica", value="Sin fuente asignada")
            notas_n = st.text_area("Notas")

            if st.form_submit_button("Agregar ingrediente al banco", type="primary", use_container_width=True):
                payload = {
                    "nombre": nombre_new.strip(),
                    "categoria": cat_new.strip() or "General",
                    "precio_cop_kg": precio_new,
                    "proteina_cruda": pc_n,
                    "energia_metabolizable": em_n,
                    "fibra_cruda": fib_n,
                    "calcio": ca_n,
                    "fosforo_total": pt_n,
                    "fosforo_disponible": pd_n,
                    "inclusion_min": inc_min_n,
                    "inclusion_max": inc_max_n,
                    "especies_disponibles": esp_n.strip(),
                    "fuente_bibliografica": fuente_n.strip(),
                    "nivel_confianza": conf_n,
                    "notas": notas_n.strip(),
                    "activo": 1,
                }
                ok, errs = validate_ingredient_payload(payload)
                if not ok:
                    for e in errs:
                        st.error(e)
                else:
                    try:
                        upsert_ingrediente(payload)
                        st.success(f"Ingrediente '{nombre_new}' agregado correctamente.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"No se pudo agregar el ingrediente (¿nombre duplicado?): {exc}")

    with tab_excel:
        st.markdown("#### Plantilla Excel para nuevas materias primas")
        st.download_button(
            "Descargar plantilla Excel (.xlsx)",
            data=generate_ingredient_template_bytes(),
            file_name="NutriMonog_plantilla_materias_primas.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        st.divider()
        st.markdown("#### Importar libro Excel (`NutriMonog_base_nutricional.xlsx` o compatible)")
        uploaded = st.file_uploader("Seleccionar archivo .xlsx", type=["xlsx"], key="excel_upload_bank")
        if uploaded is not None:
            parsed = parse_nutrimonog_excel(uploaded.getvalue())
            st.write("Hojas reconocidas:", parsed["recognized_sheets"])
            if parsed["errors"]:
                for err in parsed["errors"]:
                    st.error(err)
            else:
                for w in parsed["warnings"]:
                    st.warning(w)
                st.info(
                    f"Detectados: **{len(parsed['ingredients'])}** ingredientes, "
                    f"**{len(parsed['commercial'])}** concentrados comerciales, "
                    f"perfil animal: **{'Sí' if parsed['profile'] else 'No'}**."
                )
                if parsed["ingredients"]:
                    st.dataframe(pd.DataFrame(parsed["ingredients"]).head(15), use_container_width=True, hide_index=True)
                overwrite = st.checkbox(
                    "Confirmo sobrescribir ingredientes/perfiles existentes con el mismo nombre",
                    value=False,
                    key="confirm_overwrite_bank",
                )
                if st.button("Aplicar importación validada", type="primary"):
                    summary = apply_excel_import(parsed, overwrite_existing=overwrite)
                    st.success(
                        f"Importación completada: {summary['ingredientes_agregados']} agregados, "
                        f"{summary['ingredientes_actualizados']} actualizados, "
                        f"{summary['ingredientes_omitidos']} omitidos (existentes sin sobrescritura), "
                        f"{summary['concentrados_agregados']} concentrados agregados."
                    )
                    st.rerun()
