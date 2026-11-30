"""
Validaciones de formularios, consistencia científica y estructura de archivos Excel.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


def validate_ingredient_payload(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    nombre = (data.get("nombre") or "").strip()
    if not nombre:
        errors.append("El nombre del ingrediente es obligatorio.")

    precio = data.get("precio_cop_kg")
    if precio is None or float(precio) < 0:
        errors.append("El precio por kg (COP/kg) debe ser un número mayor o igual a 0.")

    cant_orig = data.get("cantidad_original_g")
    if cant_orig is not None and float(cant_orig) < 0:
        errors.append("La cantidad original (g) debe ser mayor o igual a 0.")

    inc_min = float(data.get("inclusion_min") or 0.0)
    inc_max = float(data.get("inclusion_max") or 100.0)
    if inc_min < 0 or inc_max > 100 or inc_min > inc_max:
        errors.append("Los límites de inclusión deben estar entre 0% y 100%, con mínimo <= máximo.")

    pct_fields = [
        ("proteina_cruda", "Proteína cruda (%)"),
        ("fibra_cruda", "Fibra cruda (%)"),
        ("calcio", "Calcio (%)"),
        ("fosforo_total", "Fósforo total (%)"),
        ("fosforo_disponible", "Fósforo disponible (%)"),
        ("lisina", "Lisina (%)"),
        ("metionina", "Metionina (%)"),
        ("treonina", "Treonina (%)"),
        ("triptofano", "Triptófano (%)"),
        ("digestibilidad_proteina", "Digestibilidad proteica (%)"),
        ("digestibilidad_energia", "Digestibilidad energética (%)"),
        ("humedad", "Humedad (%)"),
        ("materia_seca", "Materia seca (%)"),
    ]
    for key, label in pct_fields:
        val = data.get(key)
        if val is not None and (float(val) < 0 or float(val) > 100):
            errors.append(f"{label} debe estar entre 0 y 100.")

    em = data.get("energia_metabolizable")
    if em is not None and (float(em) < 0 or float(em) > 12000):
        errors.append("Energía metabolizable debe estar entre 0 y 12,000 kcal/kg.")

    hum = data.get("humedad")
    ms = data.get("materia_seca")
    if hum is not None and ms is not None and abs((float(hum) + float(ms)) - 100.0) > 1.0:
        errors.append("Humedad (%) + Materia seca (%) debe aproximarse al 100%.")

    return (len(errors) == 0, errors)


def validate_animal_profile_payload(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    if not (data.get("nombre_perfil") or "").strip():
        errors.append("El nombre del perfil es obligatorio.")
    if not (data.get("especie") or "").strip():
        errors.append("La especie es obligatoria.")
    if data.get("peso_kg") is None or float(data["peso_kg"]) <= 0:
        errors.append("El peso corporal en kg debe ser mayor a 0.")
    if data.get("consumo_diario_g") is None or float(data["consumo_diario_g"]) <= 0:
        errors.append("El consumo diario estimado (g) debe ser mayor a 0.")

    ranges = [
        ("proteina_min", "proteina_max", "Proteína cruda (%)"),
        ("energia_min", "energia_max", "Energía metabolizable (kcal/kg)"),
        ("calcio_min", "calcio_max", "Calcio (%)"),
        ("fosforo_disp_min", "fosforo_disp_max", "Fósforo disponible (%)"),
    ]
    for min_k, max_k, label in ranges:
        v_min = data.get(min_k)
        v_max = data.get(max_k)
        if v_min is not None and float(v_min) < 0:
            errors.append(f"{label} mínimo no puede ser negativo.")
        if v_max is not None and float(v_max) < 0:
            errors.append(f"{label} máximo no puede ser negativo.")
        if v_min is not None and v_max is not None and float(v_min) > float(v_max):
            errors.append(f"En {label}, el valor mínimo no puede superar al máximo.")

    return (len(errors) == 0, errors)
