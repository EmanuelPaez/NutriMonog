"""
Módulo 2: Perfil del animal y requerimientos nutricionales de trabajo.
Incluye el perfil inicial de Gallina criolla (4 meses, 1.345 kg, 80 g/día)
con edición completa y estado explícito de validación bibliográfica.
"""

from __future__ import annotations

import streamlit as st

from database.database import delete_perfil, get_perfiles, save_perfil, set_active_perfil
from utils.ui_helpers import format_species, quality_badge_html, render_module_header
from utils.validations import validate_animal_profile_payload

SPECIES_OPTIONS = [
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


def _opt_num(val, fallback: float = 0.0) -> float:
    return float(val) if val is not None else fallback


def render() -> None:
    render_module_header(
        "Perfil del Animal",
        "Gestión del animal objetivo, parámetros productivos y requerimientos nutricionales editables.",
        icon="🐔",
    )

    perfiles = get_perfiles()
    if not perfiles:
        st.warning("No hay perfiles registrados. Cree un nuevo perfil a continuación.")
        activo = None
    else:
        activo = next((p for p in perfiles if p.get("es_activo") == 1), perfiles[0])

    col_left, col_right = st.columns([1.15, 1.85], gap="large")

    with col_left:
        st.markdown("#### Ficha del perfil activo")
        if activo:
            pending_txt = (
                "Pendiente de validación bibliográfica"
                if activo.get("pendiente_validacion_bibliografica")
                else "Validado bibliográficamente"
            )
            badge = quality_badge_html(activo.get("estado_validacion", "Preliminar"))
            st.markdown(
                f"""
                <div class="nm-animal-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span style="font-size:1.15rem;font-weight:700;color:#1B4332;">{activo['nombre_perfil']}</span>
                        {badge}
                    </div>
                    <div style="font-size:0.84rem;color:#8A6112;margin-top:4px;font-weight:600;">
                        {pending_txt}
                    </div>
                    <hr style="border:none;border-top:1px solid #DFD6C5;margin:10px 0;"/>
                    <table style="width:100%;font-size:0.9rem;line-height:1.65;">
                        <tr><td><b>Especie:</b></td><td>{format_species(activo.get('especie', '—'))}</td></tr>
                        <tr><td><b>Raza / genética:</b></td><td>{activo.get('raza_genetica') or '—'}</td></tr>
                        <tr><td><b>Peso corporal:</b></td><td>{activo.get('peso_kg', 0):.3f} kg ({activo.get('peso_kg', 0)*1000:,.0f} g)</td></tr>
                        <tr><td><b>Edad / Sexo:</b></td><td>{activo.get('edad') or '—'} | {activo.get('sexo') or '—'}</td></tr>
                        <tr><td><b>Etapa fisiológica:</b></td><td>{activo.get('etapa_fisiologica') or '—'}</td></tr>
                        <tr><td><b>Sistema producción:</b></td><td>{activo.get('sistema_produccion') or '—'}</td></tr>
                        <tr><td><b>Objetivo productivo:</b></td><td>{activo.get('objetivo_productivo') or '—'}</td></tr>
                        <tr><td><b>Consumo provisional:</b></td><td><b>{activo.get('consumo_diario_g', 0):.1f} g/día</b></td></tr>
                    </table>
                    <hr style="border:none;border-top:1px solid #DFD6C5;margin:10px 0;"/>
                    <div style="font-weight:700;color:#1B4332;margin-bottom:4px;">Requerimientos nutricionales objetivo:</div>
                    <ul style="margin:0;padding-left:18px;font-size:0.88rem;line-height:1.6;">
                        <li><b>Proteína cruda:</b> {activo.get('proteina_min') or '—'} – {activo.get('proteina_max') or '—'} %</li>
                        <li><b>Energía metabolizable:</b> {activo.get('energia_min') or '—'} – {activo.get('energia_max') or '—'} kcal/kg</li>
                        <li><b>Calcio:</b> {activo.get('calcio_min') or '—'} – {activo.get('calcio_max') or '—'} %</li>
                        <li><b>Fósforo disponible:</b> {activo.get('fosforo_disp_min') or '—'} – {activo.get('fosforo_disp_max') or '—'} %</li>
                        <li><b>Fibra cruda máx.:</b> {activo.get('fibra_max') if activo.get('fibra_max') is not None else 'Sin límite definido'}</li>
                    </ul>
                    <div style="margin-top:10px;font-size:0.82rem;color:#5C6B62;">
                        <b>Nota:</b> {activo.get('notas') or 'Sin notas adicionales.'}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if activo.get("pendiente_validacion_bibliografica"):
                st.info(
                    "Este perfil está marcado como pendiente de validación bibliográfica. "
                    "Edita y confirma los requerimientos según la fuente técnica de la especie antes de formular para campo."
                )

        if len(perfiles) > 1:
            st.markdown("#### Cambiar perfil activo")
            names = {f"{p['id']} — {p['nombre_perfil']} ({format_species(p['especie'])})": p["id"] for p in perfiles}
            chosen = st.selectbox("Seleccionar perfil guardado", list(names.keys()))
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Activar perfil seleccionado", use_container_width=True):
                    set_active_perfil(names[chosen])
                    st.success("Perfil activo actualizado.")
                    st.rerun()
            with b2:
                if st.button("Eliminar perfil seleccionado", use_container_width=True):
                    st.session_state["confirm_delete_perfil_id"] = names[chosen]

            if st.session_state.get("confirm_delete_perfil_id"):
                pid_del = st.session_state["confirm_delete_perfil_id"]
                st.warning(f"¿Confirma eliminar el perfil ID {pid_del}?")
                cd1, cd2 = st.columns(2)
                with cd1:
                    if st.button("Sí, eliminar perfil", type="primary"):
                        delete_perfil(pid_del)
                        st.session_state.pop("confirm_delete_perfil_id", None)
                        st.success("Perfil eliminado.")
                        st.rerun()
                with cd2:
                    if st.button("Cancelar eliminación"):
                        st.session_state.pop("confirm_delete_perfil_id", None)
                        st.rerun()

    with col_right:
        mode = st.radio(
            "Acción sobre perfil",
            ["Editar perfil activo", "Crear nuevo perfil animal"],
            horizontal=True,
        )
        editing = activo if (mode == "Editar perfil activo" and activo is not None) else {}

        with st.form("form_perfil_animal"):
            st.markdown("#### Datos biológicos y productivos")
            r1c1, r1c2 = st.columns(2)
            nombre_perfil = r1c1.text_input(
                "Nombre del perfil *",
                value=editing.get("nombre_perfil", ""),
                placeholder="Ej: Gallina criolla - Postura inicial",
            )
            especie_default = editing.get("especie", "Gallinas")
            esp_idx = SPECIES_OPTIONS.index(especie_default) if especie_default in SPECIES_OPTIONS else 0
            especie = r1c2.selectbox("Especie *", SPECIES_OPTIONS, index=esp_idx, format_func=format_species)

            r2c1, r2c2, r2c3 = st.columns(3)
            raza_genetica = r2c1.text_input("Raza o genética", value=editing.get("raza_genetica", ""))
            peso_kg = r2c2.number_input(
                "Peso corporal (kg) *",
                min_value=0.01,
                max_value=500.0,
                value=float(editing.get("peso_kg") or 1.345),
                step=0.05,
                format="%.3f",
            )
            edad = r2c3.text_input("Edad", value=editing.get("edad", "4 meses"))

            r3c1, r3c2, r3c3 = st.columns(3)
            sexo_opts = ["Hembra", "Macho"]
            sexo_cur = editing.get("sexo", "Hembra")
            sexo = r3c1.selectbox("Sexo", sexo_opts, index=sexo_opts.index(sexo_cur) if sexo_cur in sexo_opts else 0)
            etapa_fisiologica = r3c2.text_input(
                "Etapa fisiológica",
                value=editing.get("etapa_fisiologica", "Levante / Desarrollo (pre-postura)"),
            )
            sistema_produccion = r3c3.text_input(
                "Sistema de producción",
                value=editing.get("sistema_produccion", "Corral"),
            )

            r4c1, r4c2 = st.columns([1.6, 1.0])
            objetivo_productivo = r4c1.text_input(
                "Objetivo productivo / estado reproductivo",
                value=editing.get("objetivo_productivo", ""),
            )
            consumo_diario_g = r4c2.number_input(
                "Consumo diario estimado (g/día) *",
                min_value=1.0,
                max_value=15000.0,
                value=float(editing.get("consumo_diario_g") or 80.0),
                step=5.0,
            )

            st.markdown("#### Requerimientos nutricionales (0 = Sin definir; no asumir valores de otra especie)")
            n1, n2, n3, n4 = st.columns(4)
            proteina_min = n1.number_input("Proteína mín (%)", min_value=0.0, max_value=60.0, value=_opt_num(editing.get("proteina_min"), 0.0), step=0.5)
            proteina_max = n2.number_input("Proteína máx (%)", min_value=0.0, max_value=60.0, value=_opt_num(editing.get("proteina_max"), 0.0), step=0.5)
            energia_min = n3.number_input("EM mín (kcal/kg)", min_value=0.0, max_value=6000.0, value=_opt_num(editing.get("energia_min"), 0.0), step=25.0)
            energia_max = n4.number_input("EM máx (kcal/kg)", min_value=0.0, max_value=6000.0, value=_opt_num(editing.get("energia_max"), 0.0), step=25.0)

            m1, m2, m3, m4 = st.columns(4)
            calcio_min = m1.number_input("Calcio mín (%)", min_value=0.0, max_value=10.0, value=_opt_num(editing.get("calcio_min"), 0.0), step=0.05)
            calcio_max = m2.number_input("Calcio máx (%)", min_value=0.0, max_value=10.0, value=_opt_num(editing.get("calcio_max"), 0.0), step=0.05)
            fosforo_disp_min = m3.number_input("P disp. mín (%)", min_value=0.0, max_value=5.0, value=_opt_num(editing.get("fosforo_disp_min"), 0.0), step=0.01)
            fosforo_disp_max = m4.number_input("P disp. máx (%)", min_value=0.0, max_value=5.0, value=_opt_num(editing.get("fosforo_disp_max"), 0.0), step=0.01)

            f1, f2, f3 = st.columns(3)
            use_fibra_max = f1.checkbox("Limitar fibra cruda máx.", value=editing.get("fibra_max") is not None)
            fibra_max_val = f2.number_input(
                "Fibra cruda máx (%)",
                min_value=0.0,
                max_value=50.0,
                value=_opt_num(editing.get("fibra_max"), 6.0),
                step=0.5,
            )
            estado_validacion = f3.selectbox(
                "Estado de validación",
                ["Preliminar", "Verificado", "Faltante"],
                index=["Preliminar", "Verificado", "Faltante"].index(editing.get("estado_validacion", "Preliminar")),
            )

            pendiente_val = st.checkbox(
                "Marcar como pendiente de validación bibliográfica",
                value=bool(editing.get("pendiente_validacion_bibliografica", 1)),
            )
            notas = st.text_area("Observaciones técnicas / fuente bibliográfica", value=editing.get("notas", ""))

            submitted = st.form_submit_button("Guardar perfil animal", type="primary", use_container_width=True)
            if submitted:
                payload = {
                    "nombre_perfil": nombre_perfil.strip(),
                    "especie": especie,
                    "raza_genetica": raza_genetica.strip(),
                    "peso_kg": peso_kg,
                    "edad": edad.strip(),
                    "sexo": sexo,
                    "etapa_fisiologica": etapa_fisiologica.strip(),
                    "sistema_produccion": sistema_produccion.strip(),
                    "objetivo_productivo": objetivo_productivo.strip(),
                    "consumo_diario_g": consumo_diario_g,
                    "proteina_min": proteina_min if proteina_min > 0 else None,
                    "proteina_max": proteina_max if proteina_max > 0 else None,
                    "energia_min": energia_min if energia_min > 0 else None,
                    "energia_max": energia_max if energia_max > 0 else None,
                    "fibra_max": fibra_max_val if use_fibra_max else None,
                    "calcio_min": calcio_min if calcio_min > 0 else None,
                    "calcio_max": calcio_max if calcio_max > 0 else None,
                    "fosforo_disp_min": fosforo_disp_min if fosforo_disp_min > 0 else None,
                    "fosforo_disp_max": fosforo_disp_max if fosforo_disp_max > 0 else None,
                    "estado_validacion": estado_validacion,
                    "pendiente_validacion_bibliografica": 1 if pendiente_val else 0,
                    "notas": notas.strip(),
                }
                ok, errs = validate_animal_profile_payload(payload)
                if not ok:
                    for e in errs:
                        st.error(e)
                else:
                    target_id = editing.get("id") if mode == "Editar perfil activo" else None
                    save_perfil(payload, perfil_id=target_id, set_active=True)
                    st.success("Perfil animal guardado y activado correctamente.")
                    st.rerun()
