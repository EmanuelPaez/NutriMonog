"""
Cálculos reales de costos, aportes nutricionales y evaluación de mezclas.
Regla obligatoria: nunca reemplazar datos desconocidos (None/NaN) por cero.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from utils.nutrition import NUTRIENT_SPECS


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if f != f:  # NaN
            return None
        return f
    except (TypeError, ValueError):
        return None


def evaluate_mixture(
    ingredients: List[Dict[str, Any]],
    proportions: List[float],
    batch_kg: float = 100.0,
    animal_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Evalúa una mezcla definida por `proportions` (fracciones 0..1 que suman ~1.0).
    Calcula costos, cantidades en g/kg, aportes nutricionales con cobertura explícita
    y cumplimiento de restricciones del perfil animal.
    """
    if len(ingredients) != len(proportions):
        raise ValueError("La cantidad de ingredientes y proporciones no coincide.")

    total_prop = sum(proportions)
    if total_prop <= 0:
        raise ValueError("La suma de proporciones debe ser mayor a 0.")

    rows: List[Dict[str, Any]] = []
    cost_per_kg = 0.0

    for ing, prop in zip(ingredients, proportions):
        pct = prop * 100.0
        kg_in_batch = prop * batch_kg
        g_in_kg = prop * 1000.0
        g_in_batch = kg_in_batch * 1000.0
        price = float(ing["precio_cop_kg"])
        cost_contrib_kg = prop * price
        cost_contrib_batch = kg_in_batch * price
        cost_per_kg += cost_contrib_kg

        if prop > 1e-7:
            rows.append(
                {
                    "id": ing.get("id"),
                    "Ingrediente": ing["nombre"],
                    "Categoría": ing.get("categoria", "General"),
                    "Proporción": prop,
                    "Inclusión (%)": round(pct, 4),
                    "Cantidad (g/kg)": round(g_in_kg, 3),
                    "Cantidad lote (g)": round(g_in_batch, 2),
                    "Cantidad lote (kg)": round(kg_in_batch, 4),
                    "Precio (COP/kg)": round(price, 2),
                    "Costo aporte (COP/kg mezcla)": round(cost_contrib_kg, 4),
                    "Costo lote (COP)": round(cost_contrib_batch, 2),
                    "Confianza": ing.get("nivel_confianza", "Preliminar"),
                }
            )

    # Evaluación nutricional sin imputar ceros para valores faltantes
    nutrient_keys = [
        "proteina_cruda",
        "energia_metabolizable",
        "fibra_cruda",
        "calcio",
        "fosforo_total",
        "fosforo_disponible",
        "lisina",
        "metionina",
        "digestibilidad_proteina",
        "digestibilidad_energia",
    ]

    nutrients: Dict[str, Dict[str, Any]] = {}
    for key in nutrient_keys:
        known_prop = 0.0
        known_sum = 0.0
        denom_weight = 0.0
        missing_ings: List[str] = []
        states_used: set = set()

        is_dig_prot = key == "digestibilidad_proteina"
        is_dig_ener = key == "digestibilidad_energia"

        for ing, prop in zip(ingredients, proportions):
            if prop <= 1e-7:
                continue

            # Digestibilidad proteica solo aplica a ingredientes con aporte proteico > 0
            if is_dig_prot:
                pc_ing = _safe_float(ing.get("proteina_cruda"))
                if pc_ing is not None and pc_ing <= 1e-9:
                    continue
                weight_factor = prop * (pc_ing if pc_ing is not None else 1.0)
            elif is_dig_ener:
                em_ing = _safe_float(ing.get("energia_metabolizable"))
                if em_ing is not None and em_ing <= 1e-9:
                    continue
                weight_factor = prop * (em_ing if em_ing is not None else 1.0)
            else:
                weight_factor = prop

            denom_weight += weight_factor
            val = _safe_float(ing.get(key))
            if val is None:
                missing_ings.append(ing["nombre"])
            else:
                known_prop += weight_factor
                known_sum += weight_factor * val
                states_used.add(ing.get("nivel_confianza", "Preliminar"))

        coverage_pct = (known_prop / denom_weight) * 100.0 if denom_weight > 0 else 0.0
        complete = len(missing_ings) == 0 and known_prop > 0
        if known_prop <= 1e-9:
            state = "Faltante"
            val_out = None
            val_partial = None
        elif not complete:
            state = "Parcial / Faltante"
            val_out = None
            val_partial = known_sum / denom_weight
        elif "Preliminar" in states_used:
            state = "Preliminar"
            val_out = known_sum / denom_weight
            val_partial = val_out
        else:
            state = "Verificado"
            val_out = known_sum / denom_weight
            val_partial = val_out

        spec = NUTRIENT_SPECS.get(key, {"label": key, "unit": "%"})
        nutrients[key] = {
            "nutriente": spec["label"],
            "unidad": spec["unit"],
            "valor": val_out,
            "valor_parcial": val_partial,
            "cobertura_pct": round(coverage_pct, 2),
            "completo": complete,
            "faltantes": missing_ings,
            "estado": state,
        }

    # Evaluación frente al perfil animal
    compliance: List[Dict[str, Any]] = []
    if animal_profile:
        for key, spec in NUTRIENT_SPECS.items():
            min_k = spec.get("min_key")
            max_k = spec.get("max_key")
            min_v = _safe_float(animal_profile.get(min_k)) if min_k else None
            max_v = _safe_float(animal_profile.get(max_k)) if max_k else None
            if min_v is None and max_v is None:
                continue

            info = nutrients.get(key, {})
            val = info.get("valor")
            completo = info.get("completo", False)
            cov = info.get("cobertura_pct", 0.0)

            if val is None or not completo:
                cumple = False
                detalle = f"Datos incompletos (cobertura {cov:.1f}%; faltan: {', '.join(info.get('faltantes', []))})"
                status_label = "Pendiente por datos faltantes"
            else:
                ok_min = (min_v is None) or (val >= min_v - 1e-6)
                ok_max = (max_v is None) or (val <= max_v + 1e-6)
                cumple = ok_min and ok_max
                if cumple:
                    status_label = "Cumple"
                    detalle = "Dentro del rango objetivo"
                elif not ok_min:
                    status_label = "Bajo mínimo"
                    detalle = f"Déficit de {min_v - val:.3f} {spec['unit']}"
                else:
                    status_label = "Sobre máximo"
                    detalle = f"Exceso de {val - max_v:.3f} {spec['unit']}"

            compliance.append(
                {
                    "Nutriente": spec["label"],
                    "Unidad": spec["unit"],
                    "Mínimo": min_v,
                    "Máximo": max_v,
                    "Calculado": round(val, 4) if val is not None else None,
                    "Cobertura (%)": cov,
                    "Estado": status_label,
                    "Cumple": cumple,
                    "Detalle": detalle,
                }
            )

    consumo_g = _safe_float(animal_profile.get("consumo_diario_g")) if animal_profile else None
    costo_racion_diaria = (cost_per_kg * (consumo_g / 1000.0)) if consumo_g else None

    return {
        "batch_kg": batch_kg,
        "total_proporcion_pct": round(total_prop * 100.0, 4),
        "costo_cop_kg": round(cost_per_kg, 4),
        "costo_lote_cop": round(cost_per_kg * batch_kg, 2),
        "costo_racion_diaria_cop": round(costo_racion_diaria, 4) if costo_racion_diaria is not None else None,
        "ingredientes": rows,
        "nutrientes": nutrients,
        "cumplimiento": compliance,
    }


def evaluate_baseline_excel_diet(
    ingredients: List[Dict[str, Any]],
    animal_profile: Optional[Dict[str, Any]] = None,
    batch_kg: float = 100.0,
) -> Optional[Dict[str, Any]]:
    """
    Calcula dinámicamente la fórmula original del Excel usando `cantidad_original_g`.
    """
    valid = [ing for ing in ingredients if (_safe_float(ing.get("cantidad_original_g")) or 0) > 0]
    if not valid:
        return None
    total_g = sum(float(ing["cantidad_original_g"]) for ing in valid)
    if total_g <= 0:
        return None
    proportions = [float(ing["cantidad_original_g"]) / total_g for ing in valid]
    res = evaluate_mixture(valid, proportions, batch_kg=batch_kg, animal_profile=animal_profile)
    res["total_g_original"] = total_g
    return res
