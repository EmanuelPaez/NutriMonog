"""
Módulo de gestión de base de datos SQLite para NutriMonog.
Maneja la inicialización, siembra de datos preliminares del Excel,
y operaciones CRUD para ingredientes, perfiles animales, concentrados,
digestibilidad, requerimientos multiespecie y formulaciones.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "nutrimonog.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[Path] = None, seed: bool = True) -> None:
    conn = get_connection(db_path)
    try:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)
        conn.commit()
        if seed:
            seed_initial_data(conn)
    finally:
        conn.close()


def seed_initial_data(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    today = _today_str()

    # 1. Ingredientes iniciales del Excel con respaldo bibliográfico completo (Feedipedia / INRAE-CIRAD-AFZ, FEDNA, Rostagno, SciELO)
    count_ing = cur.execute("SELECT COUNT(*) FROM ingredientes").fetchone()[0]
    if count_ing == 0:
        initial_ingredients = [
            {
                "nombre": "Maíz triturado",
                "categoria": "Energético",
                "cantidad_original_g": 565.0,
                "precio_cop_kg": 1131.0,
                "proteina_cruda": 8.5,
                "energia_metabolizable": 3160.0,
                "fibra_cruda": 2.2,
                "calcio": 0.02,
                "fosforo_total": 0.28,
                "fosforo_disponible": 0.07,
                "lisina": 0.26,
                "metionina": 0.18,
                "digestibilidad_proteina": 84.0,
                "digestibilidad_energia": 87.5,
                "digestibilidad_otros": "Digestibilidad verdadera de lisina 78%, metionina 85% (Feedtables/INRAE).",
                "humedad": 13.0,
                "materia_seca": 87.0,
                "inclusion_min": 0.0,
                "inclusion_max": 75.0,
                "especies_disponibles": "Gallinas, Pollos, Codornices, Patos, Cerdos, Conejos, Perros, Hámsteres",
                "fuente_bibliografica": "Feedipedia / INRAE-CIRAD-AFZ (Maize grain); AID broilers (Feedtables)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Referencia tal cual (87% MS). Alto contenido de almidón digestible; ~75% del P es fítico.",
            },
            {
                "nombre": "Harina de soya tostada",
                "categoria": "Proteico vegetal",
                "cantidad_original_g": 245.0,
                "precio_cop_kg": 2036.0,
                "proteina_cruda": 36.5,
                "energia_metabolizable": 3300.0,
                "fibra_cruda": 5.0,
                "calcio": 0.28,
                "fosforo_total": 0.54,
                "fosforo_disponible": 0.20,
                "lisina": 2.20,
                "metionina": 0.52,
                "digestibilidad_proteina": 87.0,
                "digestibilidad_energia": 79.0,
                "digestibilidad_otros": "Digestibilidad ileal estandarizada de aminoácidos >85% con tostado correcto (INRAE).",
                "humedad": 11.0,
                "materia_seca": 89.0,
                "inclusion_min": 0.0,
                "inclusion_max": 40.0,
                "especies_disponibles": "Gallinas, Pollos, Codornices, Patos, Cerdos, Conejos",
                "fuente_bibliografica": "Feedipedia / INRAE-CIRAD-AFZ (Soybean, whole, toasted / extruded full-fat)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Soya integral tostada (~19.7% extracto etéreo). Verificar inactivación de inhibidores de tripsina.",
            },
            {
                "nombre": "Salvado de trigo",
                "categoria": "Fibroso / Subproducto",
                "cantidad_original_g": 100.0,
                "precio_cop_kg": 1100.0,
                "proteina_cruda": 15.4,
                "energia_metabolizable": 1450.0,
                "fibra_cruda": 9.5,
                "calcio": 0.13,
                "fosforo_total": 1.00,
                "fosforo_disponible": 0.28,
                "lisina": 0.62,
                "metionina": 0.22,
                "digestibilidad_proteina": 68.0,
                "digestibilidad_energia": 52.0,
                "digestibilidad_otros": "FDN ~45% MS; baja disponibilidad de P sin fitasa exógena (Feedipedia).",
                "humedad": 12.0,
                "materia_seca": 88.0,
                "inclusion_min": 0.0,
                "inclusion_max": 20.0,
                "especies_disponibles": "Gallinas, Pollos, Cerdos, Conejos, Patos, Hámsteres",
                "fuente_bibliografica": "Feedipedia / INRAE-CIRAD-AFZ (Wheat bran); AID broilers",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Subproducto fibroso de trigo; inclusión limitada en aves por fibra insoluble.",
            },
            {
                "nombre": "Harina de pescado",
                "categoria": "Proteico animal",
                "cantidad_original_g": 30.0,
                "precio_cop_kg": 6000.0,
                "proteina_cruda": 62.0,
                "energia_metabolizable": 3050.0,
                "fibra_cruda": 0.5,
                "calcio": 4.25,
                "fosforo_total": 2.65,
                "fosforo_disponible": 2.40,
                "lisina": 4.70,
                "metionina": 1.80,
                "digestibilidad_proteina": 88.0,
                "digestibilidad_energia": 85.0,
                "digestibilidad_otros": "Digestibilidad ileal verdadera de lisina y metionina 85–90% en aves (Feedipedia).",
                "humedad": 8.0,
                "materia_seca": 92.0,
                "inclusion_min": 0.0,
                "inclusion_max": 10.0,
                "especies_disponibles": "Gallinas, Pollos, Codornices, Patos, Cerdos, Perros, Gatos",
                "fuente_bibliografica": "Feedipedia / INRAE-CIRAD-AFZ (Fish meal, 60–65% protein)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Alta biodisponibilidad mineral y aminoacídica; controlar frescura y ausencia de sobrecalentamiento.",
            },
            {
                "nombre": "Aceite vegetal",
                "categoria": "Energético / Lípido",
                "cantidad_original_g": 15.0,
                "precio_cop_kg": 6500.0,
                "proteina_cruda": 0.0,
                "energia_metabolizable": 8750.0,
                "fibra_cruda": 0.0,
                "calcio": 0.0,
                "fosforo_total": 0.0,
                "fosforo_disponible": 0.0,
                "lisina": 0.0,
                "metionina": 0.0,
                "digestibilidad_proteina": None,
                "digestibilidad_energia": 90.0,
                "digestibilidad_otros": "Extracto etéreo ~99.7%; utilización energética >85–90% en aves (Feedipedia).",
                "humedad": 0.3,
                "materia_seca": 99.7,
                "inclusion_min": 0.0,
                "inclusion_max": 6.0,
                "especies_disponibles": "Multiespecie (lípido puro vegetal)",
                "fuente_bibliografica": "Feedipedia / INRAE-CIRAD-AFZ (Soybean oil / vegetable oil)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Aceite vegetal refinado; aporte mineral y proteico igual a 0 g/kg.",
            },
            {
                "nombre": "Alfalfa seca molida",
                "categoria": "Forraje / Fibroso",
                "cantidad_original_g": 10.0,
                "precio_cop_kg": 2500.0,
                "proteina_cruda": 18.0,
                "energia_metabolizable": 1450.0,
                "fibra_cruda": 22.5,
                "calcio": 2.10,
                "fosforo_total": 0.27,
                "fosforo_disponible": 0.18,
                "lisina": 0.85,
                "metionina": 0.27,
                "digestibilidad_proteina": 55.0,
                "digestibilidad_energia": 42.0,
                "digestibilidad_otros": "Baja proporción de P fítico en tejido foliar (FEDNA); aporte de xantofilas.",
                "humedad": 9.5,
                "materia_seca": 90.5,
                "inclusion_min": 0.0,
                "inclusion_max": 10.0,
                "especies_disponibles": "Gallinas, Conejos, Patos, Hámsteres",
                "fuente_bibliografica": "Feedipedia / FEDNA (Alfalfa deshidratada 18% PB)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Restringida en aves por fibra lignificada; excelente fuente fibrosa para conejos.",
            },
            {
                "nombre": "Moringa seca molida",
                "categoria": "Forraje / Alternativo",
                "cantidad_original_g": 5.0,
                "precio_cop_kg": 3000.0,
                "proteina_cruda": 26.0,
                "energia_metabolizable": 2159.0,
                "fibra_cruda": 12.5,
                "calcio": 2.20,
                "fosforo_total": 0.30,
                "fosforo_disponible": 0.12,
                "lisina": 1.20,
                "metionina": 0.35,
                "digestibilidad_proteina": 52.0,
                "digestibilidad_energia": 49.5,
                "digestibilidad_otros": "Digestibilidad MS ~47.5%, FDN ~44% en pollos de crecimiento lento (SciELO).",
                "humedad": 10.0,
                "materia_seca": 90.0,
                "inclusion_min": 0.0,
                "inclusion_max": 8.0,
                "especies_disponibles": "Gallinas, Pollos, Conejos",
                "fuente_bibliografica": "Feedipedia (Moringa leaf meal) & SciELO Brazil (AMEn y digestibilidad en aves)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Contiene taninos, saponinas y oxalatos; mantener inclusiones moderadas (<=5–8%).",
            },
            {
                "nombre": "Carbonato de calcio",
                "categoria": "Mineral",
                "cantidad_original_g": 10.0,
                "precio_cop_kg": 1200.0,
                "proteina_cruda": 0.0,
                "energia_metabolizable": 0.0,
                "fibra_cruda": 0.0,
                "calcio": 38.0,
                "fosforo_total": 0.0,
                "fosforo_disponible": 0.0,
                "lisina": 0.0,
                "metionina": 0.0,
                "digestibilidad_proteina": None,
                "digestibilidad_energia": None,
                "digestibilidad_otros": "Fuente cálcica inorgánica pura (CaCO3).",
                "humedad": 0.5,
                "materia_seca": 99.5,
                "inclusion_min": 0.0,
                "inclusion_max": 5.0,
                "especies_disponibles": "Multiespecie (mineral estándar)",
                "fuente_bibliografica": "Feedipedia / FEDNA (Calcium carbonate / Limestone)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Calcio nominal 38% (caliza molida grado alimenticio).",
            },
            {
                "nombre": "Fosfato dicálcico",
                "categoria": "Mineral",
                "cantidad_original_g": 12.0,
                "precio_cop_kg": 4000.0,
                "proteina_cruda": 0.0,
                "energia_metabolizable": 0.0,
                "fibra_cruda": 0.0,
                "calcio": 24.0,
                "fosforo_total": 18.0,
                "fosforo_disponible": 15.3,
                "lisina": 0.0,
                "metionina": 0.0,
                "digestibilidad_proteina": None,
                "digestibilidad_energia": None,
                "digestibilidad_otros": "Disponibilidad relativa / prececal de P en aves ~80–85% (FEDNA / Rostagno).",
                "humedad": 2.0,
                "materia_seca": 98.0,
                "inclusion_min": 0.0,
                "inclusion_max": 4.0,
                "especies_disponibles": "Multiespecie (mineral estándar)",
                "fuente_bibliografica": "FEDNA / Rostagno / Feedipedia (Dicalcium phosphate)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Fósforo disponible calculado al 85% de biodisponibilidad relativa sobre 18% P total.",
            },
            {
                "nombre": "Sal para alimentación animal",
                "categoria": "Mineral",
                "cantidad_original_g": 3.0,
                "precio_cop_kg": 1000.0,
                "proteina_cruda": 0.0,
                "energia_metabolizable": 0.0,
                "fibra_cruda": 0.0,
                "calcio": 0.0,
                "fosforo_total": 0.0,
                "fosforo_disponible": 0.0,
                "lisina": 0.0,
                "metionina": 0.0,
                "digestibilidad_proteina": None,
                "digestibilidad_energia": None,
                "digestibilidad_otros": "Cloruro de sodio (NaCl ~39% Na, 60% Cl).",
                "humedad": 0.5,
                "materia_seca": 99.5,
                "inclusion_min": 0.2,
                "inclusion_max": 0.5,
                "especies_disponibles": "Multiespecie (cloruro de sodio)",
                "fuente_bibliografica": "Feedipedia / NRC (Sodium chloride)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Fuente de sodio y cloro sin aporte energético ni proteico.",
            },
            {
                "nombre": "Premezcla pollitas desarrollo",
                "categoria": "Aditivo / Premezcla",
                "cantidad_original_g": 5.0,
                "precio_cop_kg": 12000.0,
                "proteina_cruda": 0.0,
                "energia_metabolizable": 0.0,
                "fibra_cruda": 0.0,
                "calcio": 22.0,
                "fosforo_total": 0.0,
                "fosforo_disponible": 0.0,
                "lisina": 0.0,
                "metionina": 0.0,
                "digestibilidad_proteina": None,
                "digestibilidad_energia": None,
                "digestibilidad_otros": "Complejo vitamínico-traza mineral sobre vehículo CaCO3.",
                "humedad": 5.0,
                "materia_seca": 95.0,
                "inclusion_min": 0.5,
                "inclusion_max": 0.5,
                "especies_disponibles": "Gallinas",
                "fuente_bibliografica": "Estándar de premezcla avícola con portador CaCO3 (DSM-Firmenich / Engormix)",
                "fecha_actualizacion": today,
                "nivel_confianza": "Verificado",
                "notas": "Aporte macronutricional 0% PC/EM/Fibra/P; Ca estimado por portador calcáreo estándar (confirmar etiqueta comercial en campo).",
            },
        ]

        for ing in initial_ingredients:
            cur.execute(
                """
                INSERT INTO ingredientes (
                    nombre, categoria, cantidad_original_g, precio_cop_kg,
                    proteina_cruda, energia_metabolizable, fibra_cruda, calcio,
                    fosforo_total, fosforo_disponible, lisina, metionina,
                    digestibilidad_proteina, digestibilidad_energia, digestibilidad_otros,
                    humedad, materia_seca, inclusion_min, inclusion_max,
                    especies_disponibles, fuente_bibliografica, fecha_actualizacion,
                    nivel_confianza, notas
                ) VALUES (
                    :nombre, :categoria, :cantidad_original_g, :precio_cop_kg,
                    :proteina_cruda, :energia_metabolizable, :fibra_cruda, :calcio,
                    :fosforo_total, :fosforo_disponible, :lisina, :metionina,
                    :digestibilidad_proteina, :digestibilidad_energia, :digestibilidad_otros,
                    :humedad, :materia_seca, :inclusion_min, :inclusion_max,
                    :especies_disponibles, :fuente_bibliografica, :fecha_actualizacion,
                    :nivel_confianza, :notas
                )
                """,
                ing,
            )

    # 2. Perfil animal inicial: Gallina criolla respaldado con NRC (1994) Pollitas desarrollo
    count_prof = cur.execute("SELECT COUNT(*) FROM perfiles_animales").fetchone()[0]
    if count_prof == 0:
        cur.execute(
            """
            INSERT INTO perfiles_animales (
                nombre_perfil, especie, raza_genetica, peso_kg, edad, sexo,
                etapa_fisiologica, sistema_produccion, objetivo_productivo,
                consumo_diario_g, proteina_min, proteina_max, energia_min, energia_max,
                fibra_max, calcio_min, calcio_max, fosforo_disp_min, fosforo_disp_max,
                lisina_min, metionina_min, estado_validacion, pendiente_validacion_bibliografica,
                notas, es_activo, fecha_actualizacion
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Gallina criolla - Desarrollo 4 meses",
                "Gallinas",
                "Criolla",
                1.345,
                "4 meses",
                "Hembra",
                "Levante / Desarrollo (12–18 semanas, pre-postura)",
                "Corral",
                "Aún no inició postura (crecimiento y desarrollo prepuberal)",
                80.0,
                15.0,
                16.0,
                2750.0,
                2900.0,
                6.0,
                0.80,
                1.00,
                0.30,
                0.35,
                0.60,
                0.25,
                "Verificado",
                0,
                "Respaldado con NRC (1994) Nutrient Requirements of Poultry (pollitas reemplazo 12–18 semanas: 15% PC, ~2900 kcal/kg, 1.0% Ca, 0.35% P disp.) integrado con rango de trabajo del proyecto.",
                1,
                today,
            ),
        )

    # 3. Concentrados comerciales del Excel
    count_conc = cur.execute("SELECT COUNT(*) FROM concentrados_comerciales").fetchone()[0]
    if count_conc == 0:
        commercial_feeds = [
            ("Gallinas/pollitas", "Italcol Prepico ponedoras (retail)", "1 kg", 1.0, 1950.0, 1950.0),
            ("Pollos", "Agrinal Suplepollo engorde-levante ref", "1 kg", 1.0, 1700.0, 1700.0),
            ("Conejos", "Solla cuido para conejos", "1 kg", 1.0, 2100.0, 2100.0),
            ("Cerdos", "Cerdo levante Italcol (40kg)", "40 kg", 40.0, 88500.0, 2212.5),
            ("Cerdos", "Cerdo engorde Italcol (40kg)", "40 kg", 40.0, 77800.0, 1945.0),
            ("Peces", "Mojarra 25 5mm Italcol (40kg)", "40 kg", 40.0, 115000.0, 2875.0),
            ("Perros", "Chunky Adulto Pollo Italcol", "4 kg", 4.0, 38300.0, 9575.0),
            ("Perros", "Monello Dog Tradicional Adulto", "1 kg", 1.0, 21000.0, 21000.0),
            ("Perros", "Agility Gold Adulto (15kg)", "15 kg", 15.0, 317100.0, 21140.0),
            ("Gatos", "Agility Gold gatos", "1.5 kg", 1.5, 43901.0, 29267.333333333328),
            ("Gatos", "Agility Gold gatitos", "1.5 kg", 1.5, 48783.0, 32522.0),
            ("Equinos", "Equinos pelet Italcol (40kg)", "40 kg", 40.0, 85000.0, 2125.0),
            ("Hámster", "Vitagrano (300g)", "300 g", 0.3, 4524.0, 15080.0),
        ]
        for row in commercial_feeds:
            cur.execute(
                """
                INSERT INTO concentrados_comerciales (
                    especie_etapa, marca_producto, presentacion_texto,
                    peso_kg, precio_total_cop, precio_cop_kg,
                    composicion_conocida, es_referencia_historica, notas, fecha_registro
                ) VALUES (?, ?, ?, ?, ?, ?, 0, 1, ?, ?)
                """,
                (
                    *row,
                    "Referencia histórica de precio del Excel base; composición nutricional no declarada aquí.",
                    today,
                ),
            )

    # 4. Requerimientos multiespecies iniciales con fuentes bibliográficas propias por especie
    count_req = cur.execute("SELECT COUNT(*) FROM requerimientos_especies").fetchone()[0]
    if count_req == 0:
        species_rows = [
            (
                "Gallinas",
                "Levante / Desarrollo (12–18 semanas)",
                "Aún no inició postura",
                15.0,
                16.0,
                2750.0,
                2900.0,
                None,
                6.0,
                0.80,
                1.00,
                0.30,
                0.35,
                "Sal recomendada 0.2–0.5%. Premezcla vitamínico-mineral según etiqueta.",
                "NRC (1994) Nutrient Requirements of Poultry — Replacement pullets 12–18 weeks",
                "Verificado",
                "Integrado con valores de trabajo para gallina criolla de 4 meses (1.345 kg).",
            ),
            (
                "Pollos",
                "Engorde Crecimiento (3–6 semanas)",
                "Crecimiento muscular",
                20.0,
                21.5,
                3100.0,
                3200.0,
                None,
                4.5,
                0.90,
                1.00,
                0.35,
                0.45,
                "Requiere balance estricto de aminoácidos azufrados y lisina; cuidar límite de fibra bruta.",
                "NRC (1994) Nutrient Requirements of Poultry — Broilers 3–6 weeks",
                "Verificado",
                "Requerimientos mínimos NRC 1994; líneas comerciales modernas pueden requerir ajuste aminoacídico.",
            ),
            (
                "Codornices",
                "Crecimiento (0–3 semanas)",
                "Desarrollo inicial de codorniz japonesa",
                24.0,
                26.0,
                2850.0,
                2950.0,
                None,
                5.0,
                0.80,
                1.00,
                0.30,
                0.40,
                "Alta densidad proteica; tamaño de partícula fino.",
                "NRC (1994) Nutrient Requirements of Poultry — Japanese Quail (0–3 weeks)",
                "Verificado",
                "En fase de postura el requerimiento de calcio asciende a 2.50–3.00%.",
            ),
            (
                "Cerdos",
                "Crecimiento / Levante (25–50 kg)",
                "Ganancia diaria de peso",
                16.0,
                18.0,
                2400.0,
                2550.0,
                None,
                6.0,
                0.65,
                0.85,
                0.30,
                0.40,
                "Evaluar lisina SID y relación Ca:P STTD; vigilar micotoxinas.",
                "NRC (2012) Nutrient Requirements of Swine — Growing pigs",
                "Verificado",
                "La EM de ingredientes avícolas del banco base es referencial; recalibrar con matriz energética porcina antes de producción intensiva.",
            ),
            (
                "Conejos",
                "Crecimiento / Engorde",
                "Producción cárnica o mantenimiento",
                15.0,
                16.5,
                2400.0,
                2550.0,
                13.0,
                17.0,
                0.60,
                0.80,
                0.35,
                0.45,
                "Especie cecotrófica: requiere fibra bruta mínima (13–17%) y control de almidón y calcio excesivo.",
                "FEDNA / De Blas & Mateos — Nutrición del Conejo (ED ~2,500 kcal/kg)",
                "Verificado",
                "Energía expresada como Energía Digestible (ED) de referencia en conejos.",
            ),
            (
                "Patos",
                "Crecimiento (2–7 semanas)",
                "Desarrollo corporal en anátidas",
                16.0,
                18.0,
                2900.0,
                3000.0,
                None,
                5.5,
                0.65,
                0.80,
                0.30,
                0.38,
                "Alta sensibilidad a aflatoxinas; preferir presentación peletizada para evitar desperdicio.",
                "NRC (1994) Nutrient Requirements of Poultry — White Pekin Ducks (2–7 weeks)",
                "Verificado",
                "Requerimientos propios independientes para anátidas.",
            ),
            (
                "Perros",
                "Adulto mantenimiento",
                "Mantenimiento nutricional (base seca)",
                18.0,
                26.0,
                3500.0,
                4000.0,
                None,
                5.0,
                0.50,
                1.20,
                0.40,
                0.80,
                "Relación Ca:P controlada (1:1 a 2:1); ingredientes amiláceos requieren cocción/extrusión.",
                "FEDIAF (2024) Nutritional Guidelines — Adult Dog Maintenance (base MS, 4.0 kcal/g)",
                "Verificado",
                "Las materias primas agrícolas crudas sin extrusión tienen baja digestibilidad de almidón en cánidos.",
            ),
            (
                "Gatos",
                "Adulto mantenimiento",
                "Mantenimiento carnívoro estricto (base seca)",
                25.0,
                35.0,
                3500.0,
                4000.0,
                None,
                4.0,
                0.50,
                1.10,
                0.40,
                0.90,
                "Carnívoro estricto: requiere taurina, ácido araquidónico, vitamina A preformada y relación Ca:P 1:1–2:1.",
                "FEDIAF (2024) Nutritional Guidelines — Adult Cat Maintenance (base MS)",
                "Verificado",
                "No formular dietas felinas exclusivamente con granos/forrajes sin proteína animal ni taurina suplementada.",
            ),
            (
                "Hámsteres",
                "Crecimiento / Mantenimiento",
                "Nutrición de Sirio dorado (Mesocricetus auratus)",
                15.0,
                20.0,
                2800.0,
                3300.0,
                5.0,
                10.0,
                0.50,
                0.65,
                0.35,
                0.45,
                "Roedor omnívoro; asegurar vitamina D y evitar exceso de humedad o ingredientes tóxicos.",
                "NRC (1995) Nutrient Requirements of Laboratory Animals — Syrian Golden Hamster",
                "Verificado",
                "Basado en dietas de ingredientes naturales para hámster dorado.",
            ),
        ]
        for sp in species_rows:
            cur.execute(
                """
                INSERT INTO requerimientos_especies (
                    especie, etapa_fisiologica, objetivo_productivo,
                    proteina_min, proteina_max, energia_min, energia_max,
                    fibra_min, fibra_max, calcio_min, calcio_max,
                    fosforo_disp_min, fosforo_disp_max,
                    restricciones_especificas, fuente, estado_validacion, notas
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                sp,
            )

    # 5. Registros iniciales de digestibilidad (Bibliográficos y Experimentales reales)
    count_dig = cur.execute("SELECT COUNT(*) FROM digestibilidad_registros").fetchone()[0]
    if count_dig == 0:
        ing_id_map = {
            row["nombre"]: row["id"]
            for row in cur.execute("SELECT id, nombre FROM ingredientes").fetchall()
        }
        dig_rows = [
            ("Maíz triturado", "Gallinas", "Digestibilidad de proteína", 84.0, "%", "Bibliográfico", "Digestibilidad ileal aparente (AID)", "Feedtables / INRAE-CIRAD-AFZ", "Verificado", "Rango AID en aves 80–88%."),
            ("Maíz triturado", "Pollos", "Digestibilidad de energía", 87.5, "%", "Experimental", "Marcador indigestible (TiO2/Cr2O3) ileal", "Ensayos AID en broilers (literatura avícola)", "Verificado", "Rango experimental 85–90% por alta digestibilidad del almidón."),
            ("Maíz triturado", "Gallinas", "Digestibilidad de aminoácidos (Lisina)", 78.0, "%", "Bibliográfico", "Digestibilidad fecal/ileal verdadera", "Feedtables / INRAE-CIRAD-AFZ", "Verificado", "Rango 75–80% en aves."),
            ("Harina de soya tostada", "Gallinas", "Digestibilidad de proteína", 87.0, "%", "Bibliográfico", "Digestibilidad ileal estandarizada (SID)", "Feedtables / INRAE-CIRAD-AFZ", "Verificado", "Requiere procesamiento térmico adecuado."),
            ("Harina de soya tostada", "Pollos", "Digestibilidad de energía", 79.0, "%", "Experimental", "Ensayo ileal con marcador inerte en broilers", "Literatura AID en pollos de engorde", "Verificado", "Rango 75–83% según contenido lipídico y tostado."),
            ("Salvado de trigo", "Pollos", "Digestibilidad de proteína", 68.0, "%", "Experimental", "Digestibilidad ileal aparente (AID)", "Literatura AID en broilers (NSP/FDN)", "Verificado", "Rango 60–75%; deprimida por polisacáridos no amiláceos."),
            ("Salvado de trigo", "Pollos", "Digestibilidad de energía", 52.0, "%", "Experimental", "Digestibilidad ileal aparente (AID)", "Literatura AID en broilers", "Verificado", "Rango 45–60% por alta fibra insoluble."),
            ("Harina de pescado", "Gallinas", "Digestibilidad de aminoácidos (Lisina)", 88.0, "%", "Bibliográfico", "Digestibilidad ileal verdadera", "Feedipedia / INRAE-CIRAD-AFZ", "Verificado", "Harinas LT alcanzan 85–90%."),
            ("Aceite vegetal", "Pollos", "Digestibilidad de energía", 90.0, "%", "Bibliográfico", "Balance aparente de extracto etéreo y energía", "Feedipedia / INRAE-CIRAD-AFZ", "Verificado", "Utilización energética >85–90% en aves."),
            ("Alfalfa seca molida", "Gallinas", "Digestibilidad de proteína", 55.0, "%", "Bibliográfico", "Digestibilidad ileal en aves", "FEDNA / Feedipedia", "Verificado", "Limitada por fracción proteica ligada a FDN."),
            ("Moringa seca molida", "Pollos", "Digestibilidad de proteína", 52.0, "%", "Experimental", "Ensayo de digestibilidad en pollos crecimiento lento", "SciELO Brazil (evaluación nutricional MOLM)", "Verificado", "Rango experimental 44–60%."),
            ("Moringa seca molida", "Pollos", "Digestibilidad de energía", 49.5, "%", "Experimental", "Determinación de AMEn en pollos", "SciELO Brazil (AMEn 2,159 kcal/kg)", "Verificado", "Rango experimental 46–53%."),
            ("Fosfato dicálcico", "Pollos", "Disponibilidad de fósforo", 80.0, "%", "Experimental", "Digestibilidad prececal de fósforo en broilers", "FEDNA / Rostagno / ensayos prececales", "Verificado", "Rango prececal 71–85% en fuentes comerciales DCP."),
        ]
        for nm, sp, nut, val, unit, t_dato, met, src, conf, obs in dig_rows:
            if nm in ing_id_map:
                cur.execute(
                    """
                    INSERT INTO digestibilidad_registros (
                        ingrediente_id, especie, nutriente, valor, unidad,
                        tipo_dato, metodo_evaluacion, fuente, nivel_confianza, observaciones, fecha_registro
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (ing_id_map[nm], sp, nut, val, unit, t_dato, met, src, conf, obs, today),
                )

    # 6. Control y advertencias científicas
    count_adv = cur.execute("SELECT COUNT(*) FROM control_advertencias").fetchone()[0]
    if count_adv == 0:
        warnings_rows = [
            ("Estado de los valores", "Datos nutricionales completados con referencias bibliográficas identificables (Feedipedia/INRAE, FEDNA, Rostagno, NRC, FEDIAF, SciELO).", "Bibliografía científica"),
            ("Digestibilidad", "Registros diferenciados entre datos bibliográficos (Feedtables/FEDNA) y experimentales (ensayos AID/AMEn publicados).", "Bibliografía científica"),
            ("Premezcla", "Aporte macronutricional 0% PC/EM/Fibra/P y Ca referencial por portador CaCO3; confirmar etiqueta comercial del fabricante.", "Estándar avícola"),
            ("Soya tostada", "Modelada como soya integral tostada/extruida (Feedipedia); confirmar actividad ureásica en lote de campo.", "Feedipedia / INRAE"),
            ("Concentrados comerciales", "Los 13 concentrados comerciales conservan solo precio histórico del Excel (sin inventar análisis garantizados).", "Excel base"),
            ("Uso en campo", "Los valores bibliográficos no reemplazan análisis bromatológicos de lote ni la supervisión médico-veterinaria.", "Control científico"),
        ]
        cur.executemany(
            "INSERT INTO control_advertencias (campo, observacion, origen) VALUES (?, ?, ?)",
            warnings_rows,
        )

    conn.commit()


# --- Helpers CRUD ---

def fetch_all(query: str, params: tuple = (), db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def fetch_one(query: str, params: tuple = (), db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_ingredientes(only_active: bool = False, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM ingredientes"
    if only_active:
        sql += " WHERE activo = 1"
    sql += " ORDER BY id ASC"
    return fetch_all(sql, db_path=db_path)


def upsert_ingrediente(data: Dict[str, Any], ing_id: Optional[int] = None, db_path: Optional[Path] = None) -> int:
    conn = get_connection(db_path)
    try:
        fields = [
            "nombre", "categoria", "cantidad_original_g", "precio_cop_kg",
            "proteina_cruda", "energia_metabolizable", "fibra_cruda", "calcio",
            "fosforo_total", "fosforo_disponible", "lisina", "metionina",
            "treonina", "triptofano", "digestibilidad_proteina", "digestibilidad_energia",
            "digestibilidad_otros", "humedad", "materia_seca", "inclusion_min",
            "inclusion_max", "especies_disponibles", "fuente_bibliografica",
            "fecha_actualizacion", "nivel_confianza", "notas", "activo",
        ]
        payload = {k: data.get(k) for k in fields}
        if not payload.get("fecha_actualizacion"):
            payload["fecha_actualizacion"] = _today_str()
        if payload.get("activo") is None:
            payload["activo"] = 1
        if ing_id is None:
            cols = ", ".join(fields)
            placeholders = ", ".join(f":{k}" for k in fields)
            cur = conn.execute(f"INSERT INTO ingredientes ({cols}) VALUES ({placeholders})", payload)
            conn.commit()
            return int(cur.lastrowid)
        else:
            assignments = ", ".join(f"{k} = :{k}" for k in fields)
            payload["id"] = ing_id
            conn.execute(f"UPDATE ingredientes SET {assignments} WHERE id = :id", payload)
            conn.commit()
            return ing_id
    finally:
        conn.close()


def delete_ingrediente(ing_id: int, db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM ingredientes WHERE id = ?", (ing_id,))
        conn.commit()
    finally:
        conn.close()


def get_perfiles(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return fetch_all("SELECT * FROM perfiles_animales ORDER BY es_activo DESC, id ASC", db_path=db_path)


def get_perfil_activo(db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    perfil = fetch_one("SELECT * FROM perfiles_animales WHERE es_activo = 1 ORDER BY id ASC LIMIT 1", db_path=db_path)
    if not perfil:
        perfil = fetch_one("SELECT * FROM perfiles_animales ORDER BY id ASC LIMIT 1", db_path=db_path)
    return perfil


def save_perfil(data: Dict[str, Any], perfil_id: Optional[int] = None, set_active: bool = True, db_path: Optional[Path] = None) -> int:
    conn = get_connection(db_path)
    try:
        fields = [
            "nombre_perfil", "especie", "raza_genetica", "peso_kg", "edad", "sexo",
            "etapa_fisiologica", "sistema_produccion", "objetivo_productivo",
            "consumo_diario_g", "proteina_min", "proteina_max", "energia_min",
            "energia_max", "fibra_max", "calcio_min", "calcio_max",
            "fosforo_disp_min", "fosforo_disp_max", "lisina_min", "metionina_min",
            "estado_validacion", "pendiente_validacion_bibliografica", "notas",
            "es_activo", "fecha_actualizacion",
        ]
        payload = {k: data.get(k) for k in fields}
        payload["fecha_actualizacion"] = _today_str()
        if set_active:
            conn.execute("UPDATE perfiles_animales SET es_activo = 0")
            payload["es_activo"] = 1
        elif payload.get("es_activo") is None:
            payload["es_activo"] = 0

        if perfil_id is None:
            cols = ", ".join(fields)
            placeholders = ", ".join(f":{k}" for k in fields)
            cur = conn.execute(f"INSERT INTO perfiles_animales ({cols}) VALUES ({placeholders})", payload)
            conn.commit()
            return int(cur.lastrowid)
        else:
            assignments = ", ".join(f"{k} = :{k}" for k in fields)
            payload["id"] = perfil_id
            conn.execute(f"UPDATE perfiles_animales SET {assignments} WHERE id = :id", payload)
            conn.commit()
            return perfil_id
    finally:
        conn.close()


def set_active_perfil(perfil_id: int, db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("UPDATE perfiles_animales SET es_activo = 0")
        conn.execute("UPDATE perfiles_animales SET es_activo = 1 WHERE id = ?", (perfil_id,))
        conn.commit()
    finally:
        conn.close()


def delete_perfil(perfil_id: int, db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM perfiles_animales WHERE id = ?", (perfil_id,))
        conn.commit()
    finally:
        conn.close()


def get_concentrados(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return fetch_all("SELECT * FROM concentrados_comerciales ORDER BY id ASC", db_path=db_path)


def add_or_update_concentrado(data: Dict[str, Any], conc_id: Optional[int] = None, db_path: Optional[Path] = None) -> int:
    conn = get_connection(db_path)
    try:
        peso = float(data["peso_kg"])
        total = float(data["precio_total_cop"])
        data = dict(data)
        data["precio_cop_kg"] = total / peso if peso > 0 else 0.0
        if not data.get("fecha_registro"):
            data["fecha_registro"] = _today_str()
        fields = [
            "especie_etapa", "marca_producto", "presentacion_texto", "peso_kg",
            "precio_total_cop", "precio_cop_kg", "proteina_declarada",
            "energia_declarada", "fibra_declarada", "calcio_declarado",
            "fosforo_declarado", "composicion_conocida", "es_referencia_historica",
            "notas", "fecha_registro",
        ]
        payload = {k: data.get(k) for k in fields}
        if conc_id is None:
            cols = ", ".join(fields)
            placeholders = ", ".join(f":{k}" for k in fields)
            cur = conn.execute(f"INSERT INTO concentrados_comerciales ({cols}) VALUES ({placeholders})", payload)
            conn.commit()
            return int(cur.lastrowid)
        else:
            assignments = ", ".join(f"{k} = :{k}" for k in fields)
            payload["id"] = conc_id
            conn.execute(f"UPDATE concentrados_comerciales SET {assignments} WHERE id = :id", payload)
            conn.commit()
            return conc_id
    finally:
        conn.close()


def get_digestibilidad_registros(ingrediente_id: Optional[int] = None, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT d.*, i.nombre AS ingrediente_nombre
        FROM digestibilidad_registros d
        JOIN ingredientes i ON i.id = d.ingrediente_id
    """
    params: tuple = ()
    if ingrediente_id is not None:
        sql += " WHERE d.ingrediente_id = ?"
        params = (ingrediente_id,)
    sql += " ORDER BY d.id DESC"
    return fetch_all(sql, params, db_path=db_path)


def add_digestibilidad_registro(data: Dict[str, Any], db_path: Optional[Path] = None) -> int:
    conn = get_connection(db_path)
    try:
        payload = dict(data)
        if not payload.get("fecha_registro"):
            payload["fecha_registro"] = _today_str()
        cur = conn.execute(
            """
            INSERT INTO digestibilidad_registros (
                ingrediente_id, especie, nutriente, valor, unidad, tipo_dato,
                metodo_evaluacion, fuente, nivel_confianza, observaciones, fecha_registro
            ) VALUES (
                :ingrediente_id, :especie, :nutriente, :valor, :unidad, :tipo_dato,
                :metodo_evaluacion, :fuente, :nivel_confianza, :observaciones, :fecha_registro
            )
            """,
            payload,
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def delete_digestibilidad_registro(reg_id: int, db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM digestibilidad_registros WHERE id = ?", (reg_id,))
        conn.commit()
    finally:
        conn.close()


def get_requerimientos_especies(especie: Optional[str] = None, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    if especie:
        return fetch_all(
            "SELECT * FROM requerimientos_especies WHERE especie = ? ORDER BY id ASC",
            (especie,),
            db_path=db_path,
        )
    return fetch_all("SELECT * FROM requerimientos_especies ORDER BY id ASC", db_path=db_path)


def save_requerimiento_especie(data: Dict[str, Any], req_id: Optional[int] = None, db_path: Optional[Path] = None) -> int:
    conn = get_connection(db_path)
    try:
        fields = [
            "especie", "etapa_fisiologica", "objetivo_productivo",
            "proteina_min", "proteina_max", "energia_min", "energia_max",
            "fibra_min", "fibra_max", "calcio_min", "calcio_max",
            "fosforo_disp_min", "fosforo_disp_max", "restricciones_especificas",
            "fuente", "estado_validacion", "notas",
        ]
        payload = {k: data.get(k) for k in fields}
        if req_id is None:
            cols = ", ".join(fields)
            placeholders = ", ".join(f":{k}" for k in fields)
            cur = conn.execute(f"INSERT INTO requerimientos_especies ({cols}) VALUES ({placeholders})", payload)
            conn.commit()
            return int(cur.lastrowid)
        else:
            assignments = ", ".join(f"{k} = :{k}" for k in fields)
            payload["id"] = req_id
            conn.execute(f"UPDATE requerimientos_especies SET {assignments} WHERE id = :id", payload)
            conn.commit()
            return req_id
    finally:
        conn.close()


def get_formulaciones(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return fetch_all("SELECT * FROM formulaciones ORDER BY fecha DESC, id DESC", db_path=db_path)


def get_formulacion(form_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    return fetch_one("SELECT * FROM formulaciones WHERE id = ?", (form_id,), db_path=db_path)


def save_formulacion(
    nombre: str,
    especie: str,
    perfil_id: Optional[int],
    perfil_snapshot: Dict[str, Any],
    modo_optimizacion: str,
    lote_kg: float,
    costo_cop_kg: float,
    costo_lote_cop: float,
    ingredientes_list: List[Dict[str, Any]],
    resultados_nutricionales: Dict[str, Any],
    restricciones_list: List[Dict[str, Any]],
    estado_validacion: str,
    advertencias: List[str],
    notas: str = "",
    db_path: Optional[Path] = None,
) -> int:
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO formulaciones (
                nombre, fecha, especie, perfil_id, perfil_snapshot_json,
                modo_optimizacion, lote_kg, costo_cop_kg, costo_lote_cop,
                ingredientes_json, resultados_nutricionales_json,
                restricciones_json, estado_validacion, advertencias_json, notas
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nombre,
                _now_str(),
                especie,
                perfil_id,
                json.dumps(perfil_snapshot, ensure_ascii=False),
                modo_optimizacion,
                float(lote_kg),
                float(costo_cop_kg),
                float(costo_lote_cop),
                json.dumps(ingredientes_list, ensure_ascii=False),
                json.dumps(resultados_nutricionales, ensure_ascii=False),
                json.dumps(restricciones_list, ensure_ascii=False),
                estado_validacion,
                json.dumps(advertencias, ensure_ascii=False),
                notas,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def update_formulacion_meta(form_id: int, nombre: str, estado_validacion: str, notas: str, db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            "UPDATE formulaciones SET nombre = ?, estado_validacion = ?, notas = ? WHERE id = ?",
            (nombre, estado_validacion, notas, form_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_formulacion(form_id: int, db_path: Optional[Path] = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM formulaciones WHERE id = ?", (form_id,))
        conn.commit()
    finally:
        conn.close()


def get_control_advertencias(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return fetch_all("SELECT * FROM control_advertencias ORDER BY id ASC", db_path=db_path)
