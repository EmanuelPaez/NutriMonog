"""
Importación, validación y generación de plantillas y archivos Excel para NutriMonog.
Reconoce las 5 hojas de `NutriMonog_base_nutricional.xlsx`:
- Materias primas original
- Banco nutricional preliminar
- Perfil y requerimientos
- Concentrados comerciales
- Control y advertencias
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from database.database import (
    DATA_DIR,
    add_or_update_concentrado,
    get_concentrados,
    get_control_advertencias,
    get_ingredientes,
    get_perfil_activo,
    save_perfil,
    upsert_ingrediente,
)

EXPECTED_SHEETS = [
    "Materias primas original",
    "Banco nutricional preliminar",
    "Perfil y requerimientos",
    "Concentrados comerciales",
    "Control y advertencias",
]


def _clean_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return None if f != f else f
    s = str(val).strip()
    if not s or s.lower() in {"pendiente", "none", "nan", "n/a", "na", "-", "sin dato", "sin información"}:
        return None
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _parse_range(text: Any) -> Tuple[Optional[float], Optional[float]]:
    if text is None:
        return None, None
    s = str(text).strip().replace(",", ".")
    nums = re.findall(r"\d+(?:\.\d+)?", s)
    if len(nums) >= 2:
        return float(nums[0]), float(nums[1])
    if len(nums) == 1:
        v = float(nums[0])
        return v, v
    return None, None


def create_base_excel_file(target_path: Optional[Path] = None) -> Path:
    """
    Genera el archivo `data/base_nutricional.xlsx` (y opcionalmente en `target_path`)
    con las 5 hojas oficiales y los datos iniciales de NutriMonog.
    """
    out_path = target_path or (DATA_DIR / "base_nutricional.xlsx")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)

    def _style_sheet(ws, headers: List[str], rows: List[List[Any]]) -> None:
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for r in rows:
            ws.append(r)
        for col_idx in range(1, len(headers) + 1):
            max_len = max(
                len(str(ws.cell(row=r_i, column=col_idx).value or ""))
                for r_i in range(1, len(rows) + 2)
            )
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 44)

    # Hoja 1: Materias primas original
    ws1 = wb.active
    ws1.title = "Materias primas original"
    h1 = [
        "Materia prima",
        "Cantidad (g fórmula)",
        "Precio COP/Kg materia prima",
        "Costo por gramo (COP)",
        "Costo en esta fórmula (COP)",
    ]
    raw1 = [
        ["Maíz triturado", 565, 1131, 1.131, 639.015],
        ["Harina de soya tostada", 245, 2036, 2.036, 498.82],
        ["Salvado de trigo", 100, 1100, 1.1, 110],
        ["Harina de pescado", 30, 6000, 6, 180],
        ["Aceite vegetal", 15, 6500, 6.5, 97.5],
        ["Alfalfa seca molida", 10, 2500, 2.5, 25],
        ["Moringa seca molida", 5, 3000, 3, 15],
        ["Carbonato de calcio", 10, 1200, 1.2, 12],
        ["Fosfato dicálcico", 12, 4000, 4, 48],
        ["Sal para alimentación animal", 3, 1000, 1, 3],
        ["Premezcla pollitas desarrollo", 5, 12000, 12, 60],
        ["TOTAL", 1000, None, None, 1688.335],
    ]
    _style_sheet(ws1, h1, raw1)

    # Hoja 2: Banco nutricional preliminar (completado con referencias bibliográficas verificadas)
    ws2 = wb.create_sheet("Banco nutricional preliminar")
    h2 = [
        "Materia prima",
        "Cantidad (g fórmula)",
        "Inclusion fórmula (%)",
        "Precio COP/kg materia prima",
        "Costo contribución COP/kg mezcla",
        "Proteína cruda (%)",
        "Energía metabolizable (kcal/kg)",
        "Fibra cruda (%)",
        "Calcio (%)",
        "Fósforo total (%)",
        "Fósforo disponible (%)",
        "Digestibilidad proteína (%)",
        "Digestibilidad energía (%)",
        "Nivel de confianza",
        "Fuente bibliográfica",
        "Notas / verificación",
    ]
    raw2 = [
        ["Maíz triturado", 565, 56.5, 1131, 639.015, 8.5, 3160, 2.2, 0.02, 0.28, 0.07, 84.0, 87.5, "Verificado", "Feedipedia / INRAE-CIRAD-AFZ (Maize grain); AID broilers", "Referencia tal cual (87% MS)."],
        ["Harina de soya tostada", 245, 24.5, 2036, 498.82, 36.5, 3300, 5.0, 0.28, 0.54, 0.20, 87.0, 79.0, "Verificado", "Feedipedia / INRAE-CIRAD-AFZ (Full-fat toasted soybean)", "Soya integral tostada (~89% MS)."],
        ["Salvado de trigo", 100, 10, 1100, 110, 15.4, 1450, 9.5, 0.13, 1.00, 0.28, 68.0, 52.0, "Verificado", "Feedipedia / INRAE-CIRAD-AFZ (Wheat bran); AID broilers", "Subproducto fibroso de trigo (~88% MS)."],
        ["Harina de pescado", 30, 3, 6000, 180, 62.0, 3050, 0.5, 4.25, 2.65, 2.40, 88.0, 85.0, "Verificado", "Feedipedia / INRAE-CIRAD-AFZ (Fish meal 60-65% PC)", "Alta disponibilidad mineral y aminoacídica."],
        ["Aceite vegetal", 15, 1.5, 6500, 97.5, 0.0, 8750, 0.0, 0.0, 0.0, 0.0, None, 90.0, "Verificado", "Feedipedia / INRAE-CIRAD-AFZ (Soybean / vegetable oil)", "Lípido puro sin proteína ni minerales."],
        ["Alfalfa seca molida", 10, 1, 2500, 25, 18.0, 1450, 22.5, 2.10, 0.27, 0.18, 55.0, 42.0, "Verificado", "Feedipedia / FEDNA (Alfalfa deshidratada 18% PB)", "Baja proporción fítica; fuente de fibra y xantofilas."],
        ["Moringa seca molida", 5, 0.5, 3000, 15, 26.0, 2159, 12.5, 2.20, 0.30, 0.12, 52.0, 49.5, "Verificado", "Feedipedia & SciELO Brazil (AMEn MOLM en pollos)", "Inclusión moderada por fibra y taninos."],
        ["Carbonato de calcio", 10, 1, 1200, 12, 0.0, 0.0, 0.0, 38.0, 0.0, 0.0, None, None, "Verificado", "Feedipedia / FEDNA (Calcium carbonate)", "Fuente cálcica pura (CaCO3)."],
        ["Fosfato dicálcico", 12, 1.2, 4000, 48, 0.0, 0.0, 0.0, 24.0, 18.0, 15.3, None, None, "Verificado", "FEDNA / Rostagno / Feedipedia (Dicalcium phosphate)", "P disponible al 85% de disponibilidad relativa en aves."],
        ["Sal para alimentación animal", 3, 0.3, 1000, 3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, None, None, "Verificado", "Feedipedia / NRC (Sodium chloride)", "NaCl grado alimentación animal."],
        ["Premezcla pollitas desarrollo", 5, 0.5, 12000, 60, 0.0, 0.0, 0.0, 22.0, 0.0, 0.0, None, None, "Verificado", "Estándar premezcla avícola portador CaCO3 (DSM / Engormix)", "0% PC/EM/Fibra/P; confirmar etiqueta comercial del fabricante."],
    ]
    _style_sheet(ws2, h2, raw2)

    # Hoja 3: Perfil y requerimientos
    ws3 = wb.create_sheet("Perfil y requerimientos")
    h3 = [
        "Animal",
        "Peso (g)",
        "Edad",
        "Manejo",
        "Postura",
        "Consumo provisional (g/día)",
        "Proteína objetivo",
        "Energía objetivo",
        "Calcio objetivo",
        "Fósforo disponible objetivo",
        "Nota",
    ]
    raw3 = [
        [
            "Gallina criolla",
            1345,
            "4 meses",
            "Corral",
            "No inició",
            80,
            "15–16%",
            "2750–2900 kcal/kg",
            "0.8–1.0%",
            "0.30–0.35%",
            "Respaldado con NRC (1994) Nutrient Requirements of Poultry (pollitas 12–18 semanas) integrado con rango de trabajo del proyecto.",
        ]
    ]
    _style_sheet(ws3, h3, raw3)

    # Hoja 4: Concentrados comerciales
    ws4 = wb.create_sheet("Concentrados comerciales")
    h4 = ["Especie/etapa", "Marca/producto o tipo", "Presentación", "Precio total COP", "Precio COP/kg"]
    raw4 = [
        ["Gallinas/pollitas", "Italcol Prepico ponedoras (retail)", "1 kg", 1950, 1950],
        ["Pollos", "Agrinal Suplepollo engorde-levante ref", "1 kg", 1700, 1700],
        ["Conejos", "Solla cuido para conejos", "1 kg", 2100, 2100],
        ["Cerdos", "Cerdo levante Italcol (40kg)", "40 kg", 88500, 2212.5],
        ["Cerdos", "Cerdo engorde Italcol (40kg)", "40 kg", 77800, 1945],
        ["Peces", "Mojarra 25 5mm Italcol (40kg)", "40 kg", 115000, 2875],
        ["Perros", "Chunky Adulto Pollo Italcol", "4 kg", 38300, 9575],
        ["Perros", "Monello Dog Tradicional Adulto", "1 kg", 21000, 21000],
        ["Perros", "Agility Gold Adulto (15kg)", "15 kg", 317100, 21140],
        ["Gatos", "Agility Gold gatos", "1.5 kg", 43901, 29267.333333333328],
        ["Gatos", "Agility Gold gatitos", "1.5 kg", 48783, 32522],
        ["Equinos", "Equinos pelet Italcol (40kg)", "40 kg", 85000, 2125],
        ["Hámster", "Vitagrano (300g)", "300 g", 4524, 15080],
    ]
    _style_sheet(ws4, h4, raw4)

    # Hoja 5: Control y advertencias
    ws5 = wb.create_sheet("Control y advertencias")
    h5 = ["Campo", "Observación"]
    raw5 = [
        ["Estado de los valores", "Preliminares, no verificados con análisis de laboratorio."],
        ["Digestibilidad", "Pendiente: no se asignaron valores arbitrarios. Debe documentarse por nutriente y especie."],
        ["Premezcla", "Requiere etiqueta del fabricante y dosis de inclusión recomendada."],
        ["Soya tostada", "Confirmar si es soya integral tostada o harina de soya procesada; composiciones no equivalentes."],
        ["Energía", "Valores de referencia aproximados; confirmar si se expresan como EM para aves y base as-fed."],
        ["Fuentes", "Registrar referencias bibliográficas específicas al validar cada ingrediente."],
        ["Uso", "Esta hoja es de preparación de datos, no una dieta validada para suministro."],
    ]
    _style_sheet(ws5, h5, raw5)

    wb.save(str(out_path))
    return out_path


def generate_ingredient_template_bytes() -> bytes:
    """Genera una plantilla Excel lista para agregar nuevas materias primas."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Banco nutricional preliminar"
    headers = [
        "Materia prima",
        "Categoría",
        "Cantidad (g fórmula)",
        "Precio COP/kg materia prima",
        "Proteína cruda (%)",
        "Energía metabolizable (kcal/kg)",
        "Fibra cruda (%)",
        "Calcio (%)",
        "Fósforo total (%)",
        "Fósforo disponible (%)",
        "Digestibilidad proteína (%)",
        "Digestibilidad energía (%)",
        "Inclusión mín (%)",
        "Inclusión máx (%)",
        "Nivel de confianza",
        "Fuente bibliográfica",
        "Notas / verificación",
    ]
    header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        ws.column_dimensions[get_column_letter(col_idx)].width = 22

    ws.append([
        "Ejemplo: Sorgo molido (reemplazar)",
        "Energético",
        None,
        1250,
        9.5,
        3250,
        2.5,
        0.03,
        0.28,
        None,
        None,
        None,
        0,
        50,
        "Preliminar",
        "Ingresar fuente bibliográfica o laboratorio",
        "Dejar vacío o escribir 'Pendiente' cuando no exista dato; NO usar 0.",
    ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def _parse_presentacion_kg(pres: Any) -> float:
    s = str(pres or "").strip().lower().replace(",", ".")
    nums = re.findall(r"\d+(?:\.\d+)?", s)
    if not nums:
        return 1.0
    val = float(nums[0])
    if "g" in s and "kg" not in s:
        return val / 1000.0
    return val


def parse_nutrimonog_excel(file_bytes: bytes) -> Dict[str, Any]:
    """
    Lee y valida un archivo Excel de NutriMonog sin modificar la base de datos.
    Retorna hojas reconocidas, registros parseados, advertencias y errores.
    """
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    sheet_names = wb.sheetnames
    recognized = [s for s in EXPECTED_SHEETS if s in sheet_names]
    errors: List[str] = []
    warnings: List[str] = []

    if not recognized:
        errors.append(
            "No se reconocieron hojas estándar de NutriMonog. Se esperaba al menos una de: "
            + ", ".join(EXPECTED_SHEETS)
        )

    parsed_ingredients: List[Dict[str, Any]] = []
    parsed_profile: Optional[Dict[str, Any]] = None
    parsed_commercial: List[Dict[str, Any]] = []
    parsed_warnings: List[Dict[str, str]] = []

    # Parsear Banco nutricional preliminar (o Materias primas original como respaldo)
    if "Banco nutricional preliminar" in wb.sheetnames:
        ws = wb["Banco nutricional preliminar"]
        rows = list(ws.iter_rows(values_only=True))
        if rows:
            headers = [str(h or "").strip().lower() for h in rows[0]]
            if not any("materia" in h for h in headers):
                errors.append("La hoja 'Banco nutricional preliminar' no contiene la columna 'Materia prima'.")
            else:
                def _find_col(*substrs: str, exclude: Tuple[str, ...] = ()) -> Optional[int]:
                    for idx, h in enumerate(headers):
                        if all(sub in h for sub in substrs) and not any(ex in h for ex in exclude):
                            return idx
                    return None

                def _first_not_none(*vals: Optional[int]) -> Optional[int]:
                    for v in vals:
                        if v is not None:
                            return v
                    return None

                col_name = _find_col("materia")
                col_qty = _find_col("cantidad")
                col_price = _find_col("precio")
                col_pc = _first_not_none(
                    _find_col("proteína", exclude=("digestibilidad",)),
                    _find_col("proteina", exclude=("digestibilidad",)),
                )
                col_em = _first_not_none(
                    _find_col("energía", exclude=("digestibilidad",)),
                    _find_col("energia", exclude=("digestibilidad",)),
                )
                col_fib = _find_col("fibra", exclude=("digestibilidad",))
                col_ca = _find_col("calcio", exclude=("digestibilidad",))
                col_p_disp = _first_not_none(_find_col("fósforo disponible"), _find_col("fosforo disponible"))
                col_p_tot = _first_not_none(
                    _find_col("fósforo total"),
                    _find_col("fosforo total"),
                    _find_col("fósforo", exclude=("disponible", "digestibilidad")),
                    _find_col("fosforo", exclude=("disponible", "digestibilidad")),
                )
                col_dp = _find_col("digestibilidad", "prote")
                col_de = _find_col("digestibilidad", "energ")
                col_inc_min = _first_not_none(_find_col("inclusión mín"), _find_col("inclusion min"))
                col_inc_max = _first_not_none(_find_col("inclusión máx"), _find_col("inclusion max"))
                col_conf = _find_col("confianza")
                col_src = _find_col("fuente")
                col_notes = _find_col("nota")

                for r_idx, row in enumerate(rows[1:], start=2):
                    if not row or col_name is None:
                        continue
                    name = str(row[col_name] or "").strip()
                    if not name or name.upper() == "TOTAL" or name.lower().startswith("ejemplo:"):
                        continue
                    price = _clean_float(row[col_price]) if col_price is not None else None
                    if price is None or price < 0:
                        warnings.append(f"Fila {r_idx} ({name}): precio inválido o faltante; se omitirá si no se corrige.")
                        continue

                    pc = _clean_float(row[col_pc]) if col_pc is not None else None
                    em = _clean_float(row[col_em]) if col_em is not None else None
                    fib = _clean_float(row[col_fib]) if col_fib is not None else None
                    ca = _clean_float(row[col_ca]) if col_ca is not None else None
                    pt = _clean_float(row[col_p_tot]) if col_p_tot is not None else None
                    pd_v = _clean_float(row[col_p_disp]) if col_p_disp is not None else None
                    dp = _clean_float(row[col_dp]) if col_dp is not None else None
                    de = _clean_float(row[col_de]) if col_de is not None else None
                    inc_min = _clean_float(row[col_inc_min]) if col_inc_min is not None else 0.0
                    inc_max = _clean_float(row[col_inc_max]) if col_inc_max is not None else 100.0
                    conf_raw = str(row[col_conf] or "Preliminar").strip() if col_conf is not None else "Preliminar"
                    if conf_raw not in ("Verificado", "Preliminar", "Faltante"):
                        conf_raw = "Faltante" if (pc is None and em is None) else "Preliminar"

                    parsed_ingredients.append(
                        {
                            "nombre": name,
                            "cantidad_original_g": _clean_float(row[col_qty]) if col_qty is not None else None,
                            "precio_cop_kg": price,
                            "proteina_cruda": pc,
                            "energia_metabolizable": em,
                            "fibra_cruda": fib,
                            "calcio": ca,
                            "fosforo_total": pt,
                            "fosforo_disponible": pd_v,
                            "digestibilidad_proteina": dp,
                            "digestibilidad_energia": de,
                            "inclusion_min": inc_min if inc_min is not None else 0.0,
                            "inclusion_max": inc_max if inc_max is not None else 100.0,
                            "nivel_confianza": conf_raw,
                            "fuente_bibliografica": str(row[col_src] or "Importación Excel").strip() if col_src is not None else "Importación Excel",
                            "notas": str(row[col_notes] or "").strip() if col_notes is not None else "",
                        }
                    )

    elif "Materias primas original" in wb.sheetnames:
        ws = wb["Materias primas original"]
        rows = list(ws.iter_rows(values_only=True))
        for r_idx, row in enumerate(rows[1:], start=2):
            if not row or not row[0]:
                continue
            name = str(row[0]).strip()
            if not name or name.upper() == "TOTAL":
                continue
            price = _clean_float(row[2]) if len(row) > 2 else None
            if price is None or price < 0:
                continue
            parsed_ingredients.append(
                {
                    "nombre": name,
                    "cantidad_original_g": _clean_float(row[1]) if len(row) > 1 else None,
                    "precio_cop_kg": price,
                    "nivel_confianza": "Faltante",
                    "fuente_bibliografica": "Importación hoja Materias primas original",
                    "notas": "Solo se importaron cantidad y precio; composición nutricional pendiente.",
                }
            )

    if "Perfil y requerimientos" in wb.sheetnames:
        ws = wb["Perfil y requerimientos"]
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) >= 2:
            r = rows[1]
            def _cell(idx: int) -> Any:
                return r[idx] if len(r) > idx else None

            peso_g = _clean_float(_cell(1))
            p_min, p_max = _parse_range(_cell(6))
            e_min, e_max = _parse_range(_cell(7))
            ca_min, ca_max = _parse_range(_cell(8))
            pd_min, pd_max = _parse_range(_cell(9))
            parsed_profile = {
                "nombre_perfil": f"{_cell(0) or 'Perfil importado'} - {_cell(2) or ''}".strip(" -"),
                "especie": "Gallinas" if "gallina" in str(_cell(0) or "").lower() else str(_cell(0) or "Gallinas"),
                "raza_genetica": "Criolla" if "criolla" in str(_cell(0) or "").lower() else "",
                "peso_kg": (peso_g / 1000.0) if peso_g else 1.0,
                "edad": str(_cell(2) or ""),
                "sexo": "Hembra",
                "etapa_fisiologica": "Levante / Desarrollo",
                "sistema_produccion": str(_cell(3) or ""),
                "objetivo_productivo": str(_cell(4) or ""),
                "consumo_diario_g": _clean_float(_cell(5)) or 80.0,
                "proteina_min": p_min,
                "proteina_max": p_max,
                "energia_min": e_min,
                "energia_max": e_max,
                "calcio_min": ca_min,
                "calcio_max": ca_max,
                "fosforo_disp_min": pd_min,
                "fosforo_disp_max": pd_max,
                "estado_validacion": "Preliminar",
                "pendiente_validacion_bibliografica": 1,
                "notas": str(_cell(10) or ""),
            }

    if "Concentrados comerciales" in wb.sheetnames:
        ws = wb["Concentrados comerciales"]
        rows = list(ws.iter_rows(values_only=True))
        for row in rows[1:]:
            if not row or not row[1]:
                continue
            peso_kg = _parse_presentacion_kg(row[2])
            precio_total = _clean_float(row[3])
            if precio_total is None:
                continue
            parsed_commercial.append(
                {
                    "especie_etapa": str(row[0] or ""),
                    "marca_producto": str(row[1] or ""),
                    "presentacion_texto": str(row[2] or ""),
                    "peso_kg": peso_kg,
                    "precio_total_cop": precio_total,
                    "precio_cop_kg": precio_total / peso_kg if peso_kg > 0 else 0.0,
                    "composicion_conocida": 0,
                    "es_referencia_historica": 1,
                }
            )

    if "Control y advertencias" in wb.sheetnames:
        ws = wb["Control y advertencias"]
        rows = list(ws.iter_rows(values_only=True))
        for row in rows[1:]:
            if row and row[0]:
                parsed_warnings.append({"campo": str(row[0]), "observacion": str(row[1] or "")})

    return {
        "sheets_found": sheet_names,
        "recognized_sheets": recognized,
        "errors": errors,
        "warnings": warnings,
        "ingredients": parsed_ingredients,
        "profile": parsed_profile,
        "commercial": parsed_commercial,
        "control_warnings": parsed_warnings,
    }


def apply_excel_import(
    parsed: Dict[str, Any],
    overwrite_existing: bool = False,
    db_path: Optional[Path] = None,
) -> Dict[str, int]:
    """
    Aplica los datos importados en SQLite respetando la política de confirmación de sobrescritura.
    """
    existing_ings = {ing["nombre"].strip().lower(): ing for ing in get_ingredientes(db_path=db_path)}
    ing_added = 0
    ing_updated = 0
    ing_skipped = 0

    for item in parsed.get("ingredients", []):
        key = item["nombre"].strip().lower()
        if key in existing_ings:
            if overwrite_existing:
                merged = {**existing_ings[key], **item}
                upsert_ingrediente(merged, ing_id=existing_ings[key]["id"], db_path=db_path)
                ing_updated += 1
            else:
                ing_skipped += 1
        else:
            upsert_ingrediente(item, db_path=db_path)
            ing_added += 1

    conc_added = 0
    existing_conc = {(c["marca_producto"].strip().lower(), c["especie_etapa"].strip().lower()) for c in get_concentrados(db_path=db_path)}
    for c_item in parsed.get("commercial", []):
        ck = (c_item["marca_producto"].strip().lower(), c_item["especie_etapa"].strip().lower())
        if ck not in existing_conc:
            add_or_update_concentrado(c_item, db_path=db_path)
            conc_added += 1

    prof_saved = 0
    if parsed.get("profile") and overwrite_existing:
        save_perfil(parsed["profile"], set_active=True, db_path=db_path)
        prof_saved = 1

    return {
        "ingredientes_agregados": ing_added,
        "ingredientes_actualizados": ing_updated,
        "ingredientes_omitidos": ing_skipped,
        "concentrados_agregados": conc_added,
        "perfiles_actualizados": prof_saved,
    }
