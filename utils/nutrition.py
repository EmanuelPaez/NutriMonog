"""
Definiciones nutricionales, control de calidad científica, matriz de
compatibilidad multiespecie y advertencias técnicas para NutriMonog.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

QUALITY_STATES = ("Verificado", "Preliminar", "Faltante")

QUALITY_COLORS = {
    "Verificado": "#2D6A4F",
    "Preliminar": "#C89B3C",
    "Faltante": "#B23A48",
}

NUTRIENT_SPECS = {
    "proteina_cruda": {"label": "Proteína cruda", "unit": "%", "min_key": "proteina_min", "max_key": "proteina_max"},
    "energia_metabolizable": {"label": "Energía metabolizable", "unit": "kcal/kg", "min_key": "energia_min", "max_key": "energia_max"},
    "fibra_cruda": {"label": "Fibra cruda", "unit": "%", "min_key": None, "max_key": "fibra_max"},
    "calcio": {"label": "Calcio", "unit": "%", "min_key": "calcio_min", "max_key": "calcio_max"},
    "fosforo_total": {"label": "Fósforo total", "unit": "%", "min_key": None, "max_key": None},
    "fosforo_disponible": {"label": "Fósforo disponible", "unit": "%", "min_key": "fosforo_disp_min", "max_key": "fosforo_disp_max"},
    "lisina": {"label": "Lisina", "unit": "%", "min_key": "lisina_min", "max_key": None},
    "metionina": {"label": "Metionina", "unit": "%", "min_key": "metionina_min", "max_key": None},
}

CORE_FORMULATION_NUTRIENTS = [
    "proteina_cruda",
    "energia_metabolizable",
    "fibra_cruda",
    "calcio",
    "fosforo_disponible",
]


def format_value(val: Optional[float], unit: str = "", decimals: int = 2) -> str:
    if val is None:
        return "Pendiente / Sin dato"
    return f"{val:,.{decimals}f} {unit}".strip()


def infer_nutrient_state(val: Optional[float], row_confidence: str = "Preliminar") -> str:
    if val is None:
        return "Faltante"
    if row_confidence == "Verificado":
        return "Verificado"
    return "Preliminar"


def generate_scientific_warnings(
    ingredients_used: List[Dict[str, Any]],
    species: str,
    nutrient_summary: Dict[str, Any],
    profile_pending: bool = True,
) -> List[str]:
    warnings: List[str] = []

    if profile_pending:
        warnings.append(
            "Requerimientos del perfil animal marcados como preliminares / pendientes de validación bibliográfica."
        )

    missing_or_partial = [
        spec["label"]
        for key, spec in NUTRIENT_SPECS.items()
        if key in nutrient_summary and not nutrient_summary[key].get("completo", False)
    ]
    if missing_or_partial:
        warnings.append(
            "Datos incompletos (no sustituidos por cero) en: " + ", ".join(missing_or_partial) + "."
        )

    names_lower = " ".join((ing.get("nombre", "") or "").lower() for ing in ingredients_used)
    if "soya" in names_lower:
        warnings.append(
            "Soya: verificar procesamiento térmico (inhibidores de tripsina / actividad ureásica) y confirmar si es integral tostada o torta/harina."
        )
    if "maíz" in names_lower or "maiz" in names_lower or "salvado" in names_lower:
        warnings.append(
            "Granos y subproductos: riesgo de micotoxinas (aflatoxinas, DON, zearalenona, fumonisinas) y variabilidad entre lotes."
        )
    if "moringa" in names_lower or "alfalfa" in names_lower:
        warnings.append(
            "Forrajes (alfalfa/moringa): considerar factores antinutricionales (taninos, saponinas, fibra) y variación según madurez y secado."
        )
    if "premezcla" in names_lower:
        warnings.append(
            "Premezcla vitamínico-mineral: confirmar ficha técnica, dosis exacta del fabricante y aporte real de microminerales/vitaminas."
        )
    if "pescado" in names_lower:
        warnings.append(
            "Harina de pescado: alta variabilidad proteica/mineral según origen y frescura; controlar aminas biógenas y oxidación."
        )

    warnings.append(
        "Balance de aminoácidos esenciales (lisina, metionina+cistina, treonina, triptófano) debe verificarse antes de uso productivo."
    )
    warnings.append(
        f"Especie ({species}): una solución matemática LP no certifica por sí sola aptitud clínica ni seguridad alimentaria para suministro."
    )
    return warnings


def compute_formulation_validation_status(
    profile: Dict[str, Any],
    evaluation: Dict[str, Any],
    active_constraints: List[Dict[str, Any]],
    skipped_constraints: List[Dict[str, Any]],
    is_demo: bool = False,
) -> str:
    """
    Determina de forma estricta el estado científico de validación de una formulación.
    Nunca marca como 'Verificado' si faltan datos, si se omitieron restricciones,
    si hay metas incumplidas, si es un ejemplo demostrativo o si el perfil está pendiente.
    """
    if is_demo:
        return "Preliminar"

    if not active_constraints or skipped_constraints:
        return "Faltante"

    cumplimiento = evaluation.get("cumplimiento", [])
    if not cumplimiento or any(not c.get("Cumple", False) for c in cumplimiento):
        return "Faltante"

    nutrients = evaluation.get("nutrientes", {})
    for core_k in ("proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"):
        info = nutrients.get(core_k, {})
        if not info.get("completo", False):
            return "Faltante"

    if profile.get("estado_validacion") == "Faltante":
        return "Faltante"

    all_ings_verified = all(
        r.get("Confianza") == "Verificado" for r in evaluation.get("ingredientes", [])
    )
    all_core_verified = all(
        nutrients.get(core_k, {}).get("estado") == "Verificado"
        for core_k in ("proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible")
    )
    if (
        profile.get("estado_validacion") == "Verificado"
        and not profile.get("pendiente_validacion_bibliografica", 1)
        and all_ings_verified
        and all_core_verified
    ):
        return "Verificado"

    return "Preliminar"


def _species_tagged_in_text(species_name: str, esp_txt: str) -> bool:
    sp_l = species_name.strip().lower()
    txt_l = (esp_txt or "").lower()
    if "multiespecie" in txt_l:
        return True
    # Coincidencia por palabra completa o raíz específica sin confundir pollitas con pollos
    if sp_l == "gallinas":
        return bool(re.search(r"\b(gallinas?|aves|pollitas?)\b", txt_l))
    if sp_l == "pollos":
        return bool(re.search(r"\b(pollos?|broilers?|aves)\b", txt_l))
    if sp_l == "codornices":
        return bool(re.search(r"\b(codorniz|codornices)\b", txt_l))
    if sp_l == "hámsteres":
        return bool(re.search(r"\b(h[aá]mster(?:es)?)\b", txt_l))
    stem = sp_l.rstrip("es").rstrip("s")
    return bool(re.search(rf"\b{re.escape(stem)}[a-záéíóú]*\b", txt_l))


def build_species_compatibility_matrix(
    species_reqs: List[Dict[str, Any]],
    ingredients: List[Dict[str, Any]],
    digest_records: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Evalúa de forma informativa qué especies cuentan con requerimientos ingresados
    y qué porcentaje de materias primas tienen datos básicos o digestibilidad por especie.
    No afirma seguridad alimentaria automática.
    """
    digest_by_species: Dict[str, set] = {}
    for rec in digest_records:
        sp = (rec.get("especie") or "").strip().lower()
        if sp:
            digest_by_species.setdefault(sp, set()).add(rec.get("ingrediente_id"))

    matrix: List[Dict[str, Any]] = []
    for req in species_reqs:
        sp_name = req["especie"]
        sp_lower = sp_name.lower()
        req_complete = all(
            req.get(k) is not None
            for k in ("proteina_min", "energia_min", "calcio_min", "fosforo_disp_min")
        )
        req_state = req.get("estado_validacion", "Faltante")

        ing_basic_ready = 0
        ing_p_disp_ready = 0
        ing_sp_tagged = 0
        ing_need_data: List[str] = []

        for ing in ingredients:
            has_macro = (
                ing.get("proteina_cruda") is not None
                and ing.get("energia_metabolizable") is not None
                and ing.get("calcio") is not None
            )
            has_p_disp = ing.get("fosforo_disponible") is not None
            if has_macro:
                ing_basic_ready += 1
            else:
                ing_need_data.append(ing["nombre"])
            if has_p_disp:
                ing_p_disp_ready += 1

            esp_txt = ing.get("especies_disponibles") or ""
            has_digest = ing["id"] in digest_by_species.get(sp_lower, set())
            if _species_tagged_in_text(sp_name, esp_txt) or has_digest:
                ing_sp_tagged += 1

        total_ing = len(ingredients) or 1
        if not req_complete:
            status = "Modo exploratorio (faltan requerimientos de la especie)"
        elif ing_p_disp_ready < len(ingredients) * 0.5 or ing_basic_ready < len(ingredients) * 0.6:
            status = "Parcial: requerimientos base existen, faltan datos en materias primas"
        elif req_state == "Preliminar":
            status = "Preliminar (requerimientos e ingredientes pendientes de validación)"
        else:
            status = "Con información preliminar/verificada disponible"

        matrix.append(
            {
                "Especie": sp_name,
                "Etapa": req.get("etapa_fisiologica", ""),
                "Estado requerimientos": req_state,
                "Requerimientos completos": "Sí" if req_complete else "No (Faltante)",
                "Ingredientes con PC+EM+Ca": f"{ing_basic_ready}/{len(ingredients)}",
                "Ingredientes con P disponible": f"{ing_p_disp_ready}/{len(ingredients)}",
                "Ingredientes asociados/digestibilidad": f"{ing_sp_tagged}/{len(ingredients)}",
                "Ingredientes que requieren datos": ", ".join(ing_need_data) if ing_need_data else "Ninguno (revisar P disp.)",
                "Diagnóstico informativo": status,
            }
        )
    return matrix
