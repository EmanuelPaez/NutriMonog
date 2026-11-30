"""
Pruebas automatizadas de NutriMonog.
Verifica base de datos, cálculos de costos, preservación de datos faltantes,
optimización lineal (A, B, C), diagnóstico de infactibilidad, Excel y exportaciones PDF/XLSX.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from database.database import (
    add_digestibilidad_registro,
    delete_formulacion,
    get_concentrados,
    get_digestibilidad_registros,
    get_formulaciones,
    get_ingredientes,
    get_perfil_activo,
    get_requerimientos_especies,
    init_db,
    save_formulacion,
    upsert_ingrediente,
)
from modules.optimizacion import solve_diet_optimization
from utils.calculations import evaluate_baseline_excel_diet
from utils.excel_io import (
    apply_excel_import,
    create_base_excel_file,
    generate_ingredient_template_bytes,
    parse_nutrimonog_excel,
)
from utils.exports import export_formulation_excel_bytes, export_formulation_pdf_bytes
from utils.nutrition import (
    build_species_compatibility_matrix,
    compute_formulation_validation_status,
    generate_scientific_warnings,
)
from utils.validations import validate_animal_profile_payload, validate_ingredient_payload


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_nutrimonog.db"
    init_db(db_path=db_file, seed=True)
    return db_file


def test_seed_and_baseline_cost(temp_db: Path) -> None:
    ings = get_ingredientes(db_path=temp_db)
    assert len(ings) == 11
    assert all(i["nivel_confianza"] == "Verificado" for i in ings)

    perfil = get_perfil_activo(db_path=temp_db)
    assert perfil is not None
    assert perfil["especie"] == "Gallinas"
    assert perfil["estado_validacion"] == "Verificado"
    assert abs(perfil["peso_kg"] - 1.345) < 1e-6
    assert abs(perfil["consumo_diario_g"] - 80.0) < 1e-6

    conc = get_concentrados(db_path=temp_db)
    assert len(conc) == 13

    especies = get_requerimientos_especies(db_path=temp_db)
    assert len(especies) == 9
    assert all(e["estado_validacion"] == "Verificado" for e in especies)

    dregs = get_digestibilidad_registros(db_path=temp_db)
    assert len(dregs) >= 10
    assert any(d["tipo_dato"] == "Bibliográfico" for d in dregs)
    assert any(d["tipo_dato"] == "Experimental" for d in dregs)

    baseline = evaluate_baseline_excel_diet(ings, animal_profile=perfil, batch_kg=100.0)
    assert baseline is not None
    assert abs(baseline["costo_cop_kg"] - 1688.335) < 1e-2

    # Verificar que con la base bibliográfica completa los macronutrientes y digestibilidad están cubiertos
    em_info = baseline["nutrientes"]["energia_metabolizable"]
    assert em_info["completo"] is True
    assert em_info["cobertura_pct"] == 100.0
    dp_info = baseline["nutrientes"]["digestibilidad_proteina"]
    assert dp_info["completo"] is True
    assert dp_info["valor"] is not None


def test_edit_and_validate_ingredient(temp_db: Path) -> None:
    ings = get_ingredientes(db_path=temp_db)
    maiz = next(i for i in ings if i["nombre"] == "Maíz triturado")
    updated = dict(maiz)
    updated["precio_cop_kg"] = 1200.0
    ok, errs = validate_ingredient_payload(updated)
    assert ok, errs
    upsert_ingrediente(updated, ing_id=maiz["id"], db_path=temp_db)
    ings2 = get_ingredientes(db_path=temp_db)
    maiz2 = next(i for i in ings2 if i["nombre"] == "Maíz triturado")
    assert maiz2["precio_cop_kg"] == 1200.0

    # Validación rechaza valores fuera de rango
    bad = dict(updated)
    bad["proteina_cruda"] = 150.0
    ok_bad, errs_bad = validate_ingredient_payload(bad)
    assert not ok_bad and errs_bad


def test_missing_data_handling_policies(temp_db: Path) -> None:
    ings = copy.deepcopy(get_ingredientes(db_path=temp_db))
    # Simular ingredientes sin dato para verificar que nunca se sustituyen por cero
    ings[2]["energia_metabolizable"] = None  # Salvado sin EM
    ings[10]["fosforo_disponible"] = None  # Premezcla sin P disp
    perfil = get_perfil_activo(db_path=temp_db)
    reqs = {
        "proteina_min": 15.0,
        "proteina_max": 16.0,
        "energia_min": 2750.0,
        "energia_max": 2850.0,
        "calcio_min": 0.80,
        "calcio_max": 0.90,
        "fosforo_disp_min": 0.30,
        "fosforo_disp_max": 0.35,
    }

    # Modo bloqueo estricto debe detenerse cuando faltan EM o P disp.
    res_block = solve_diet_optimization(
        ingredients=ings,
        requirements=reqs,
        enabled_nutrients=["proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"],
        mode="menor_costo",
        missing_policy="strict_block",
        animal_profile=perfil,
    )
    assert res_block.feasible is False
    assert len(res_block.skipped_constraints) > 0

    # Verificar que evaluación de mezcla con dato faltante retorna valor=None y valor_parcial!=None
    ev_partial = evaluate_baseline_excel_diet(ings, animal_profile=perfil)
    assert ev_partial is not None
    assert ev_partial["nutrientes"]["energia_metabolizable"]["valor"] is None
    assert ev_partial["nutrientes"]["energia_metabolizable"]["valor_parcial"] > 2000.0


def test_optimization_modes_with_complete_data(temp_db: Path) -> None:
    ings = get_ingredientes(db_path=temp_db)
    perfil = get_perfil_activo(db_path=temp_db)
    reqs = {
        "proteina_min": 15.0,
        "proteina_max": 16.0,
        "energia_min": 2750.0,
        "energia_max": 2850.0,
        "calcio_min": 0.80,
        "calcio_max": 0.90,
        "fosforo_disp_min": 0.30,
        "fosforo_disp_max": 0.35,
    }
    nuts = ["proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"]

    for mode in ("menor_costo", "ajuste_nutricional", "equilibrio"):
        res = solve_diet_optimization(
            ingredients=ings,
            requirements=reqs,
            enabled_nutrients=nuts,
            mode=mode,
            batch_kg=100.0,
            economic_weight=0.5,
            missing_policy="exclude_ingredients",
            animal_profile=perfil,
        )
        assert res.feasible is True, f"{mode} falló: {res.message} / {res.diagnostics}"
        ev = res.evaluation
        assert abs(ev["total_proporcion_pct"] - 100.0) < 1e-2
        assert 15.0 - 1e-3 <= ev["nutrientes"]["proteina_cruda"]["valor"] <= 16.0 + 1e-3
        assert 2750.0 - 1e-1 <= ev["nutrientes"]["energia_metabolizable"]["valor"] <= 2850.0 + 1e-1
        assert 0.80 - 1e-3 <= ev["nutrientes"]["calcio"]["valor"] <= 0.90 + 1e-3
        assert 0.30 - 1e-3 <= ev["nutrientes"]["fosforo_disponible"]["valor"] <= 0.35 + 1e-3


def test_infeasibility_diagnosis(temp_db: Path) -> None:
    ings = get_ingredientes(db_path=temp_db)
    perfil = get_perfil_activo(db_path=temp_db)
    impossible_reqs = {
        "proteina_min": 50.0,
        "proteina_max": 55.0,
        "energia_min": 3500.0,
        "energia_max": 3600.0,
        "calcio_min": 0.80,
        "calcio_max": 0.90,
        "fosforo_disp_min": 0.30,
        "fosforo_disp_max": 0.35,
    }
    res = solve_diet_optimization(
        ingredients=ings,
        requirements=impossible_reqs,
        enabled_nutrients=["proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"],
        mode="menor_costo",
        animal_profile=perfil,
    )
    assert res.feasible is False
    assert len(res.diagnostics) >= 1
    assert len(res.suggestions) >= 1


def test_excel_roundtrip_and_exports(tmp_path: Path, temp_db: Path) -> None:
    xlsx_path = create_base_excel_file(tmp_path / "NutriMonog_base_nutricional.xlsx")
    assert xlsx_path.exists()

    parsed = parse_nutrimonog_excel(xlsx_path.read_bytes())
    assert not parsed["errors"]
    assert len(parsed["recognized_sheets"]) == 5
    assert len(parsed["ingredients"]) == 11
    assert len(parsed["commercial"]) == 13
    assert parsed["profile"] is not None

    tpl_bytes = generate_ingredient_template_bytes()
    assert len(tpl_bytes) > 1000

    ings = get_ingredientes(db_path=temp_db)
    perfil = get_perfil_activo(db_path=temp_db)
    reqs = {
        "proteina_min": 15.0,
        "proteina_max": 16.0,
        "energia_min": 2750.0,
        "energia_max": 2850.0,
        "calcio_min": 0.80,
        "calcio_max": 0.90,
        "fosforo_disp_min": 0.30,
        "fosforo_disp_max": 0.35,
    }
    res = solve_diet_optimization(
        ingredients=ings,
        requirements=reqs,
        enabled_nutrients=["proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"],
        mode="menor_costo",
        animal_profile=perfil,
    )
    assert res.feasible

    warnings = generate_scientific_warnings(ings, perfil["especie"], res.evaluation["nutrientes"])
    conc = get_concentrados(db_path=temp_db)[0]

    xl_report = export_formulation_excel_bytes(
        formulation_name="Prueba Gallina Criolla",
        animal_profile=perfil,
        evaluation=res.evaluation,
        mode_label="Menor costo",
        math_summary=res.mathematical_summary,
        commercial_ref=conc,
        digest_records=[],
        warnings=warnings,
        sources=["Excel base preliminar NutriMonog"],
    )
    assert len(xl_report) > 3000

    pdf_report = export_formulation_pdf_bytes(
        formulation_name="Prueba Gallina Criolla",
        animal_profile=perfil,
        evaluation=res.evaluation,
        mode_label="Menor costo",
        math_summary=res.mathematical_summary,
        commercial_ref=conc,
        digest_records=[],
        warnings=warnings,
        sources=["Excel base preliminar NutriMonog"],
    )
    assert pdf_report[:4] == b"%PDF"


def test_history_digestibility_and_multispecies(temp_db: Path) -> None:
    ings = get_ingredientes(db_path=temp_db)
    perfil = get_perfil_activo(db_path=temp_db)
    baseline = evaluate_baseline_excel_diet(ings, animal_profile=perfil)
    assert baseline is not None

    fid = save_formulacion(
        nombre="Dieta Test Guardada",
        especie="Gallinas",
        perfil_id=perfil["id"],
        perfil_snapshot=perfil,
        modo_optimizacion="Referencia",
        lote_kg=100.0,
        costo_cop_kg=baseline["costo_cop_kg"],
        costo_lote_cop=baseline["costo_lote_cop"],
        ingredientes_list=baseline["ingredientes"],
        resultados_nutricionales=baseline["nutrientes"],
        restricciones_list=baseline["cumplimiento"],
        estado_validacion="Preliminar",
        advertencias=["Prueba"],
        db_path=temp_db,
    )
    assert len(get_formulaciones(db_path=temp_db)) == 1
    delete_formulacion(fid, db_path=temp_db)
    assert len(get_formulaciones(db_path=temp_db)) == 0

    dregs_before = get_digestibilidad_registros(db_path=temp_db)
    add_digestibilidad_registro(
        {
            "ingrediente_id": ings[0]["id"],
            "especie": "Gallinas",
            "nutriente": "Digestibilidad de proteína",
            "valor": 84.5,
            "unidad": "%",
            "tipo_dato": "Bibliográfico",
            "metodo_evaluacion": "Digestibilidad ileal aparente",
            "fuente": "FEDNA 2023",
            "nivel_confianza": "Verificado",
            "observaciones": "Registro de prueba",
        },
        db_path=temp_db,
    )
    dregs = get_digestibilidad_registros(db_path=temp_db)
    assert len(dregs) == len(dregs_before) + 1

    # Verificar optimización real directa con la base bibliográfica (sin demo patch)
    reqs_real = {
        "proteina_min": 15.0, "proteina_max": 16.0,
        "energia_min": 2750.0, "energia_max": 2900.0,
        "fibra_max": 6.0,
        "calcio_min": 0.80, "calcio_max": 1.00,
        "fosforo_disp_min": 0.30, "fosforo_disp_max": 0.35,
        "lisina_min": 0.60, "metionina_min": 0.25,
    }
    res_real = solve_diet_optimization(
        ings,
        reqs_real,
        enabled_nutrients=["proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio", "fosforo_disponible", "lisina", "metionina"],
        mode="menor_costo",
        animal_profile=perfil,
    )
    assert res_real.feasible is True
    assert compute_formulation_validation_status(perfil, res_real.evaluation, res_real.active_constraints, res_real.skipped_constraints, is_demo=False) == "Verificado"

    matrix = build_species_compatibility_matrix(
        get_requerimientos_especies(db_path=temp_db),
        ings,
        dregs,
    )
    assert len(matrix) == 9
    ok_p, _ = validate_animal_profile_payload(perfil)
    assert ok_p


def test_audit_10_criteria_integrity(tmp_path: Path, temp_db: Path) -> None:
    ings = get_ingredientes(db_path=temp_db)
    perfil = get_perfil_activo(db_path=temp_db)

    # 1. Suma exacta al 100%, costos en COP/kg y cobertura 100% con bibliografía completa
    baseline = evaluate_baseline_excel_diet(ings, animal_profile=perfil, batch_kg=50.0)
    assert baseline is not None
    assert abs(baseline["total_proporcion_pct"] - 100.0) < 1e-4
    assert abs(sum(r["Cantidad (g/kg)"] for r in baseline["ingredientes"]) - 1000.0) < 0.05
    assert abs(baseline["costo_lote_cop"] - baseline["costo_cop_kg"] * 50.0) < 0.05
    assert baseline["nutrientes"]["energia_metabolizable"]["valor"] is not None

    # Y si un ingrediente pierde un dato (None), nunca se interpreta como cero
    ings_partial = copy.deepcopy(ings)
    ings_partial[2]["energia_metabolizable"] = None
    partial_eval = evaluate_baseline_excel_diet(ings_partial, animal_profile=perfil, batch_kg=50.0)
    assert partial_eval["nutrientes"]["energia_metabolizable"]["valor"] is None
    assert partial_eval["nutrientes"]["energia_metabolizable"]["valor_parcial"] > 2000.0

    # 2. Commercial concentrates from Excel have composicion_conocida == 0 (never invented)
    conc = get_concentrados(db_path=temp_db)
    assert all(c["composicion_conocida"] == 0 for c in conc)

    # 3. Species independence: each species has its own independent table/source
    all_sp = get_requerimientos_especies(db_path=temp_db)
    sources_by_sp = {sp["especie"]: sp["fuente"] for sp in all_sp}
    assert "NRC (1994)" in sources_by_sp["Gallinas"]
    assert "NRC (2012)" in sources_by_sp["Cerdos"]
    assert "FEDNA" in sources_by_sp["Conejos"]
    assert "FEDIAF" in sources_by_sp["Gatos"]
    assert "FEDIAF" in sources_by_sp["Perros"]
    assert "NRC (1995)" in sources_by_sp["Hámsteres"]

    # Pollos must NOT falsely match "Gallinas" on Premezcla
    matrix = build_species_compatibility_matrix(all_sp, ings, [])
    pollos_row = next(r for r in matrix if r["Especie"] == "Pollos")
    gallinas_row = next(r for r in matrix if r["Especie"] == "Gallinas")
    assert pollos_row["Ingredientes asociados/digestibilidad"] != gallinas_row["Ingredientes asociados/digestibilidad"]

    # 4. Infeasible inclusion bounds (sum min > 100%)
    over_min = copy.deepcopy(ings)
    for it in over_min[:3]:
        it["inclusion_min"] = 40.0
    res_bounds = solve_diet_optimization(over_min, {}, enabled_nutrients=[], mode="menor_costo")
    assert res_bounds.feasible is False
    assert any("100%" in d for d in res_bounds.diagnostics)

    # 5. Validation status never marks incomplete formulations as Verificado
    reqs = {
        "proteina_min": 15.0, "proteina_max": 16.0,
        "energia_min": 2750.0, "energia_max": 2900.0,
        "calcio_min": 0.80, "calcio_max": 1.00,
        "fosforo_disp_min": 0.30, "fosforo_disp_max": 0.35,
    }
    res_eq = solve_diet_optimization(
        ings, reqs,
        enabled_nutrients=["proteina_cruda", "energia_metabolizable", "calcio", "fosforo_disponible"],
        mode="equilibrio", animal_profile=perfil,
    )
    assert res_eq.feasible is True
    assert compute_formulation_validation_status(perfil, res_eq.evaluation, [], [], is_demo=False) == "Faltante"

    # 6. PDF XML escaping with &, <, > characters
    pdf_special = export_formulation_pdf_bytes(
        formulation_name="Dieta A & B <Prueba>",
        animal_profile=perfil,
        evaluation=res_eq.evaluation,
        mode_label="Equilibrio <α=0.5>",
        math_summary="l_i <= x_i <= u_i & Σx_i = 1",
        commercial_ref=conc[0],
        digest_records=[{
            "ingrediente_nombre": "Maíz triturado",
            "especie": "Gallinas",
            "nutriente": "Digestibilidad de proteína",
            "valor": 85.0,
            "unidad": "%",
            "tipo_dato": "Experimental",
            "metodo_evaluacion": "Ileal & fecal",
            "fuente": "De Blas & Mateos <2020>",
        }],
        warnings=["Revisar fibra < 6% & micotoxinas"],
        sources=["FEDNA & NRC <Test>"],
    )
    assert pdf_special[:4] == b"%PDF"

    # 7. Excel import respects overwrite_existing=False vs True
    xlsx_path = create_base_excel_file(tmp_path / "NutriMonog_base_nutricional.xlsx")
    parsed = parse_nutrimonog_excel(xlsx_path.read_bytes())
    parsed["ingredients"][0]["precio_cop_kg"] = 9999.0
    summary_no = apply_excel_import(parsed, overwrite_existing=False, db_path=temp_db)
    assert summary_no["ingredientes_actualizados"] == 0
    assert summary_no["ingredientes_omitidos"] == 11
    summary_yes = apply_excel_import(parsed, overwrite_existing=True, db_path=temp_db)
    assert summary_yes["ingredientes_actualizados"] == 11
    maiz_after = next(i for i in get_ingredientes(db_path=temp_db) if i["nombre"] == "Maíz triturado")
    assert maiz_after["precio_cop_kg"] == 9999.0

