"""
Motor de optimización matemática por Programación Lineal (SciPy HiGHS) para NutriMonog.
Soporta:
- A. Menor costo
- B. Ajuste nutricional
- C. Equilibrio económico-nutricional
Incluye auditoría de datos faltantes (nunca convierte None en 0) y diagnóstico
automático de restricciones incompatibles cuando un problema es infactible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import linprog

from utils.calculations import evaluate_mixture
from utils.nutrition import NUTRIENT_SPECS


@dataclass
class OptimizationResult:
    feasible: bool
    mode: str
    status_code: int
    message: str
    proportions: List[float] = field(default_factory=list)
    evaluation: Optional[Dict[str, Any]] = None
    active_constraints: List[Dict[str, Any]] = field(default_factory=list)
    skipped_constraints: List[Dict[str, Any]] = field(default_factory=list)
    excluded_ingredients: List[Dict[str, Any]] = field(default_factory=list)
    diagnostics: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    mathematical_summary: str = ""
    objective_value: Optional[float] = None


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def _prepare_constraints(
    ingredients: List[Dict[str, Any]],
    requirements: Dict[str, Any],
    enabled_nutrients: List[str],
    missing_policy: str = "exclude_ingredients",
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Tuple[float, float]]]:
    """
    Audita ingredientes vs restricciones activas.
    `missing_policy`:
      - 'exclude_ingredients': excluye ingredientes sin dato para restricciones activas.
      - 'disable_affected_constraints': mantiene ingredientes y desactiva restricciones sin cobertura total.
      - 'strict_block': marca cualquier falta de cobertura como bloqueo informativo.
    """
    n = len(ingredients)
    bounds: List[Tuple[float, float]] = []
    for ing in ingredients:
        lb = max(0.0, float(ing.get("inclusion_min") or 0.0) / 100.0)
        ub = min(1.0, float(ing.get("inclusion_max") or 100.0) / 100.0)
        bounds.append((lb, ub))

    active_constraints: List[Dict[str, Any]] = []
    skipped_constraints: List[Dict[str, Any]] = []
    excluded_ingredients: List[Dict[str, Any]] = []
    excluded_idx: set = set()

    # Primera pasada: identificar restricciones solicitadas con valores min/max definidos
    requested: List[Dict[str, Any]] = []
    for key in enabled_nutrients:
        spec = NUTRIENT_SPECS.get(key)
        if not spec:
            continue
        min_v = _to_float(requirements.get(spec["min_key"])) if spec.get("min_key") else None
        max_v = _to_float(requirements.get(spec["max_key"])) if spec.get("max_key") else None
        if min_v is None and max_v is None:
            continue
        requested.append(
            {
                "key": key,
                "label": spec["label"],
                "unit": spec["unit"],
                "min": min_v,
                "max": max_v,
            }
        )

    if missing_policy == "exclude_ingredients":
        for req in requested:
            key = req["key"]
            for idx, ing in enumerate(ingredients):
                if bounds[idx][1] <= 0:
                    continue
                if _to_float(ing.get(key)) is None:
                    if idx not in excluded_idx:
                        excluded_idx.add(idx)
                        excluded_ingredients.append(
                            {
                                "nombre": ing["nombre"],
                                "motivo": f"Falta dato de {req['label']}",
                                "inclusion_min_original": bounds[idx][0] * 100.0,
                            }
                        )
                    bounds[idx] = (0.0, 0.0)
            active_constraints.append(req)
    elif missing_policy == "disable_affected_constraints":
        for req in requested:
            key = req["key"]
            missing_names = [
                ing["nombre"]
                for idx, ing in enumerate(ingredients)
                if bounds[idx][1] > 0 and _to_float(ing.get(key)) is None
            ]
            if missing_names:
                skipped_constraints.append(
                    {
                        **req,
                        "motivo": f"Desactivada por datos faltantes en: {', '.join(missing_names)}",
                    }
                )
            else:
                active_constraints.append(req)
    else:  # strict_block
        for req in requested:
            key = req["key"]
            missing_names = [
                ing["nombre"]
                for idx, ing in enumerate(ingredients)
                if bounds[idx][1] > 0 and _to_float(ing.get(key)) is None
            ]
            if missing_names:
                skipped_constraints.append(
                    {
                        **req,
                        "motivo": f"Bloqueada: faltan datos de {req['label']} en {', '.join(missing_names)}",
                    }
                )
            else:
                active_constraints.append(req)

    return active_constraints, skipped_constraints, excluded_ingredients, bounds


def _diagnose_infeasibility(
    ingredients: List[Dict[str, Any]],
    bounds: List[Tuple[float, float]],
    active_constraints: List[Dict[str, Any]],
) -> Tuple[List[str], List[str]]:
    diagnostics: List[str] = []
    suggestions: List[str] = []

    n = len(ingredients)
    if n == 0:
        return ["No hay ingredientes seleccionados."], ["Seleccione al menos un ingrediente."]

    sum_lb = sum(b[0] for b in bounds)
    sum_ub = sum(b[1] for b in bounds)

    for idx, (lb, ub) in enumerate(bounds):
        if lb > ub + 1e-9:
            diagnostics.append(
                f"Inclusión mínima ({lb*100:.2f}%) supera la máxima ({ub*100:.2f}%) en {ingredients[idx]['nombre']}."
            )
    if sum_lb > 1.0 + 1e-6:
        diagnostics.append(
            f"La suma de inclusiones mínimas es {sum_lb*100:.2f}% (> 100%)."
        )
        suggestions.append("Reduzca los porcentajes mínimos de inclusión para que sumen <= 100%.")
    if sum_ub < 1.0 - 1e-6:
        diagnostics.append(
            f"La suma de inclusiones máximas disponibles es {sum_ub*100:.2f}% (< 100%)."
        )
        suggestions.append("Habilite más ingredientes o aumente los límites máximos de inclusión.")

    if diagnostics:
        return diagnostics, suggestions

    # LP elástico: x (n) + slack_min (m) + slack_max (m)
    m = len(active_constraints)
    if m == 0:
        diagnostics.append("Las restricciones de proporción/inclusión no admiten una mezcla al 100%.")
        suggestions.append("Revise los límites mínimos y máximos de cada ingrediente.")
        return diagnostics, suggestions

    num_vars = n + 2 * m
    c = np.zeros(num_vars)
    scales: List[float] = []
    for k, req in enumerate(active_constraints):
        ref = req["min"] if req["min"] is not None else req["max"]
        if req["min"] is not None and req["max"] is not None:
            ref = 0.5 * (req["min"] + req["max"])
        scale = max(abs(float(ref or 1.0)), 1.0)
        scales.append(scale)
        c[n + 2 * k] = 1.0 / scale
        c[n + 2 * k + 1] = 1.0 / scale

    A_eq = np.zeros((1, num_vars))
    A_eq[0, :n] = 1.0
    b_eq = np.array([1.0])

    A_ub_rows: List[np.ndarray] = []
    b_ub_vals: List[float] = []

    for k, req in enumerate(active_constraints):
        key = req["key"]
        vals = [float(_to_float(ing.get(key)) or 0.0) for ing in ingredients]
        if req["min"] is not None:
            row = np.zeros(num_vars)
            row[:n] = [-v for v in vals]
            row[n + 2 * k] = -1.0  # -sum(a*x) - s_min <= -min  => sum(a*x) + s_min >= min
            A_ub_rows.append(row)
            b_ub_vals.append(-float(req["min"]))
        if req["max"] is not None:
            row = np.zeros(num_vars)
            row[:n] = vals
            row[n + 2 * k + 1] = -1.0  # sum(a*x) - s_max <= max
            A_ub_rows.append(row)
            b_ub_vals.append(float(req["max"]))

    var_bounds = list(bounds) + [(0.0, None)] * (2 * m)
    res = linprog(
        c=c,
        A_ub=np.array(A_ub_rows) if A_ub_rows else None,
        b_ub=np.array(b_ub_vals) if b_ub_vals else None,
        A_eq=A_eq,
        b_eq=b_eq,
        bounds=var_bounds,
        method="highs",
    )

    if res.success:
        x_el = res.x[:n]
        for k, req in enumerate(active_constraints):
            s_min = float(res.x[n + 2 * k])
            s_max = float(res.x[n + 2 * k + 1])
            key = req["key"]
            achieved = sum(float(_to_float(ing.get(key)) or 0.0) * float(x_el[i]) for i, ing in enumerate(ingredients))
            if s_min > 1e-4:
                diagnostics.append(
                    f"Restricción incompatible — {req['label']} mínimo ({req['min']} {req['unit']}): "
                    f"con los ingredientes activos se logra aprox. {achieved:.2f} {req['unit']} (déficit de {s_min:.2f} {req['unit']})."
                )
                suggestions.append(
                    f"Agregue materias primas ricas en {req['label']} o flexibilice el límite mínimo de {req['label']}."
                )
            if s_max > 1e-4:
                diagnostics.append(
                    f"Restricción incompatible — {req['label']} máximo ({req['max']} {req['unit']}): "
                    f"con los ingredientes activos se alcanza mínimo aprox. {achieved:.2f} {req['unit']} (exceso de {s_max:.2f} {req['unit']})."
                )
                suggestions.append(
                    f"Incremente ingredientes de menor aporte en {req['label']} o amplíe el máximo permitido."
                )
    if not diagnostics:
        diagnostics.append("Las restricciones nutricionales simultáneas son matemáticamente incompatibles entre sí.")
        suggestions.append("Verifique datos faltantes, rangos mínimos/máximos de nutrientes y límites de inclusión.")

    return diagnostics, suggestions


def solve_diet_optimization(
    ingredients: List[Dict[str, Any]],
    requirements: Dict[str, Any],
    enabled_nutrients: Optional[List[str]] = None,
    mode: str = "menor_costo",
    batch_kg: float = 100.0,
    economic_weight: float = 0.5,
    missing_policy: str = "exclude_ingredients",
    animal_profile: Optional[Dict[str, Any]] = None,
) -> OptimizationResult:
    """
    Resuelve la optimización LP de una dieta monogástrica.
    `mode`:
      - 'menor_costo'
      - 'ajuste_nutricional'
      - 'equilibrio'
    """
    if enabled_nutrients is None:
        enabled_nutrients = ["proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_disponible"]

    if not ingredients:
        return OptimizationResult(
            feasible=False,
            mode=mode,
            status_code=-1,
            message="No hay ingredientes disponibles para optimizar.",
            diagnostics=["Lista de ingredientes vacía."],
            suggestions=["Agregue o habilite materias primas en el Banco de materias primas."],
        )

    active_constraints, skipped_constraints, excluded_ingredients, bounds = _prepare_constraints(
        ingredients=ingredients,
        requirements=requirements,
        enabled_nutrients=enabled_nutrients,
        missing_policy=missing_policy,
    )

    if missing_policy == "strict_block" and skipped_constraints:
        return OptimizationResult(
            feasible=False,
            mode=mode,
            status_code=-2,
            message="Faltan datos nutricionales obligatorios en ingredientes seleccionados (Modo estricto).",
            active_constraints=active_constraints,
            skipped_constraints=skipped_constraints,
            excluded_ingredients=excluded_ingredients,
            diagnostics=[s["motivo"] for s in skipped_constraints],
            suggestions=[
                "Complete los valores faltantes en el Banco de materias primas, "
                "o seleccione 'Excluir ingredientes sin datos para restricciones activas'."
            ],
        )

    n = len(ingredients)
    prices = np.array([float(ing["precio_cop_kg"]) for ing in ingredients], dtype=float)

    # Verificar rápidamente factibilidad básica de cotas de inclusión
    sum_lb = sum(b[0] for b in bounds)
    sum_ub = sum(b[1] for b in bounds)
    if sum_lb > 1.0 + 1e-6 or sum_ub < 1.0 - 1e-6 or any(lb > ub + 1e-9 for lb, ub in bounds):
        diag, sugg = _diagnose_infeasibility(ingredients, bounds, active_constraints)
        return OptimizationResult(
            feasible=False,
            mode=mode,
            status_code=2,
            message="Formulación no viable por límites de inclusión incompatibles.",
            active_constraints=active_constraints,
            skipped_constraints=skipped_constraints,
            excluded_ingredients=excluded_ingredients,
            diagnostics=diag,
            suggestions=sugg,
        )

    # Construcción de matrices LP según el modo
    if mode == "menor_costo":
        A_ub_rows: List[np.ndarray] = []
        b_ub_vals: List[float] = []
        for req in active_constraints:
            key = req["key"]
            vec = np.array([float(_to_float(ing.get(key)) or 0.0) for ing in ingredients], dtype=float)
            if req["min"] is not None:
                A_ub_rows.append(-vec)
                b_ub_vals.append(-float(req["min"]))
            if req["max"] is not None:
                A_ub_rows.append(vec)
                b_ub_vals.append(float(req["max"]))

        A_eq = np.ones((1, n))
        b_eq = np.array([1.0])
        res = linprog(
            c=prices,
            A_ub=np.array(A_ub_rows) if A_ub_rows else None,
            b_ub=np.array(b_ub_vals) if b_ub_vals else None,
            A_eq=A_eq,
            b_eq=b_eq,
            bounds=bounds,
            method="highs",
        )
        math_doc = (
            "Modo A — Menor costo: Minimizar Z = Σ(precio_i × x_i), sujeto a Σ(x_i) = 1, "
            "l_i ≤ x_i ≤ u_i y límites nutricionales [min_k, max_k] mediante método Simplex/HiGHS."
        )
        if not res.success:
            diag, sugg = _diagnose_infeasibility(ingredients, bounds, active_constraints)
            return OptimizationResult(
                feasible=False,
                mode=mode,
                status_code=int(res.status),
                message="La formulación no es viable (solución infactible bajo las restricciones actuales).",
                active_constraints=active_constraints,
                skipped_constraints=skipped_constraints,
                excluded_ingredients=excluded_ingredients,
                diagnostics=diag,
                suggestions=sugg,
                mathematical_summary=math_doc,
            )
        proportions = [max(0.0, float(v)) for v in res.x]
        obj_val = float(res.fun)

    elif mode == "ajuste_nutricional":
        # Variables: x (n), d_minus (m), d_plus (m), v_minus (m), v_plus (m)
        m = len(active_constraints)
        num_vars = n + 4 * m
        c_ref = max(float(np.mean(prices)), 1.0)
        c = np.zeros(num_vars)
        c[:n] = 1e-5 * (prices / c_ref)

        A_eq_rows: List[np.ndarray] = []
        b_eq_vals: List[float] = []
        # Suma = 1
        row_sum = np.zeros(num_vars)
        row_sum[:n] = 1.0
        A_eq_rows.append(row_sum)
        b_eq_vals.append(1.0)

        A_ub_rows = []
        b_ub_vals = []

        for k, req in enumerate(active_constraints):
            key = req["key"]
            vec = np.array([float(_to_float(ing.get(key)) or 0.0) for ing in ingredients], dtype=float)
            if req["min"] is not None and req["max"] is not None:
                target = 0.5 * (req["min"] + req["max"])
            elif req["min"] is not None:
                target = float(req["min"])
            else:
                target = float(req["max"])
            scale = max(abs(target), 1.0)

            idx_dm = n + k
            idx_dp = n + m + k
            idx_vm = n + 2 * m + k
            idx_vp = n + 3 * m + k

            c[idx_dm] = 1.0 / scale
            c[idx_dp] = 1.0 / scale
            c[idx_vm] = 100.0 / scale
            c[idx_vp] = 100.0 / scale

            # sum(a*x) + d_minus - d_plus = target
            eq_row = np.zeros(num_vars)
            eq_row[:n] = vec
            eq_row[idx_dm] = 1.0
            eq_row[idx_dp] = -1.0
            A_eq_rows.append(eq_row)
            b_eq_vals.append(target)

            if req["min"] is not None:
                ub_row = np.zeros(num_vars)
                ub_row[:n] = -vec
                ub_row[idx_vm] = -1.0
                A_ub_rows.append(ub_row)
                b_ub_vals.append(-float(req["min"]))
            if req["max"] is not None:
                ub_row = np.zeros(num_vars)
                ub_row[:n] = vec
                ub_row[idx_vp] = -1.0
                A_ub_rows.append(ub_row)
                b_ub_vals.append(float(req["max"]))

        var_bounds = list(bounds) + [(0.0, None)] * (4 * m)
        res = linprog(
            c=c,
            A_ub=np.array(A_ub_rows) if A_ub_rows else None,
            b_ub=np.array(b_ub_vals) if b_ub_vals else None,
            A_eq=np.array(A_eq_rows),
            b_eq=np.array(b_eq_vals),
            bounds=var_bounds,
            method="highs",
        )
        math_doc = (
            "Modo B — Ajuste nutricional (Programación por metas): Minimizar Σ[(d_k⁻ + d_k⁺)/T_k + 100·(v_k⁻ + v_k⁺)/T_k], "
            "buscando acercarse al punto medio objetivo T_k de cada nutriente dentro de los rangos [min_k, max_k]."
        )
        if not res.success:
            diag, sugg = _diagnose_infeasibility(ingredients, bounds, active_constraints)
            return OptimizationResult(
                feasible=False,
                mode=mode,
                status_code=int(res.status),
                message="No se pudo resolver el ajuste nutricional con los límites actuales.",
                active_constraints=active_constraints,
                skipped_constraints=skipped_constraints,
                excluded_ingredients=excluded_ingredients,
                diagnostics=diag,
                suggestions=sugg,
                mathematical_summary=math_doc,
            )

        proportions = [max(0.0, float(v)) for v in res.x[:n]]
        # Verificar si hubo violaciones fuera de rango
        violated = False
        diag_v: List[str] = []
        for k, req in enumerate(active_constraints):
            vm = float(res.x[n + 2 * m + k])
            vp = float(res.x[n + 3 * m + k])
            if vm > 1e-4:
                violated = True
                diag_v.append(f"Déficit inevitable en {req['label']} de {vm:.2f} {req['unit']} respecto al mínimo.")
            if vp > 1e-4:
                violated = True
                diag_v.append(f"Exceso inevitable en {req['label']} de {vp:.2f} {req['unit']} respecto al máximo.")

        if violated:
            return OptimizationResult(
                feasible=False,
                mode=mode,
                status_code=1,
                message="Ajuste nutricional no factible dentro de los rangos estrictos (se muestran las desviaciones mínimas posibles).",
                proportions=proportions,
                evaluation=evaluate_mixture(ingredients, proportions, batch_kg=batch_kg, animal_profile=animal_profile),
                active_constraints=active_constraints,
                skipped_constraints=skipped_constraints,
                excluded_ingredients=excluded_ingredients,
                diagnostics=diag_v,
                suggestions=["Amplíe los límites nutricionales o incorpore materias primas complementarias."],
                mathematical_summary=math_doc,
                objective_value=float(res.fun),
            )
        obj_val = float(res.fun)

    else:  # equilibrio económico-nutricional
        alpha = max(0.0, min(1.0, float(economic_weight)))
        m = len(active_constraints)
        num_vars = n + 2 * m
        active_prices = [prices[i] for i, b in enumerate(bounds) if b[1] > 0]
        c_ref = max(float(np.mean(active_prices)) if active_prices else 1.0, 1.0)

        c = np.zeros(num_vars)
        c[:n] = alpha * (prices / c_ref)

        A_eq_rows = []
        b_eq_vals = []
        row_sum = np.zeros(num_vars)
        row_sum[:n] = 1.0
        A_eq_rows.append(row_sum)
        b_eq_vals.append(1.0)

        A_ub_rows = []
        b_ub_vals = []

        nutr_weight = (1.0 - alpha) / max(m, 1)
        for k, req in enumerate(active_constraints):
            key = req["key"]
            vec = np.array([float(_to_float(ing.get(key)) or 0.0) for ing in ingredients], dtype=float)
            if req["min"] is not None and req["max"] is not None:
                target = 0.5 * (req["min"] + req["max"])
            elif req["min"] is not None:
                target = float(req["min"])
            else:
                target = float(req["max"])
            scale = max(abs(target), 1.0)

            idx_dm = n + k
            idx_dp = n + m + k
            c[idx_dm] = nutr_weight / scale
            c[idx_dp] = nutr_weight / scale

            eq_row = np.zeros(num_vars)
            eq_row[:n] = vec
            eq_row[idx_dm] = 1.0
            eq_row[idx_dp] = -1.0
            A_eq_rows.append(eq_row)
            b_eq_vals.append(target)

            if req["min"] is not None:
                ub_row = np.zeros(num_vars)
                ub_row[:n] = -vec
                A_ub_rows.append(ub_row)
                b_ub_vals.append(-float(req["min"]))
            if req["max"] is not None:
                ub_row = np.zeros(num_vars)
                ub_row[:n] = vec
                A_ub_rows.append(ub_row)
                b_ub_vals.append(float(req["max"]))

        var_bounds = list(bounds) + [(0.0, None)] * (2 * m)
        res = linprog(
            c=c,
            A_ub=np.array(A_ub_rows) if A_ub_rows else None,
            b_ub=np.array(b_ub_vals) if b_ub_vals else None,
            A_eq=np.array(A_eq_rows),
            b_eq=np.array(b_eq_vals),
            bounds=var_bounds,
            method="highs",
        )
        math_doc = (
            f"Modo C — Equilibrio económico-nutricional (α = {alpha:.2f}): "
            "Minimizar α·(Σ c_i·x_i / C_ref) + (1-α)·(1/|K|)·Σ((d_k⁻ + d_k⁺)/T_k), "
            "sujeto a Σ(x_i)=1 y cumplimiento estricto de rangos nutricionales activos."
        )
        if not res.success:
            diag, sugg = _diagnose_infeasibility(ingredients, bounds, active_constraints)
            return OptimizationResult(
                feasible=False,
                mode=mode,
                status_code=int(res.status),
                message="La formulación equilibrada no es viable bajo las restricciones actuales.",
                active_constraints=active_constraints,
                skipped_constraints=skipped_constraints,
                excluded_ingredients=excluded_ingredients,
                diagnostics=diag,
                suggestions=sugg,
                mathematical_summary=math_doc,
            )
        proportions = [max(0.0, float(v)) for v in res.x[:n]]
        obj_val = float(res.fun)

    # Normalizar mínimamente por redondeo numérico
    s = sum(proportions)
    if s > 0:
        proportions = [p / s for p in proportions]

    evaluation = evaluate_mixture(
        ingredients=ingredients,
        proportions=proportions,
        batch_kg=batch_kg,
        animal_profile=animal_profile,
    )

    return OptimizationResult(
        feasible=True,
        mode=mode,
        status_code=0,
        message="Optimización completada con solución matemática factible.",
        proportions=proportions,
        evaluation=evaluation,
        active_constraints=active_constraints,
        skipped_constraints=skipped_constraints,
        excluded_ingredients=excluded_ingredients,
        mathematical_summary=math_doc,
        objective_value=obj_val,
    )
