# NutriMonog | Laboratorio de Nutrición Animal

> *"Nutrición inteligente, formulación eficiente"*

**NutriMonog** es una plataforma web interactiva desarrollada en Python y Streamlit para formular, analizar, comparar y optimizar dietas de animales monogástricos, integrando programación lineal (`SciPy linprog / HiGHS`), análisis económico, laboratorio de digestibilidad, exploración multiespecies, persistencia en SQLite e informes técnicos en PDF y Excel.

## Características principales

1. **Dashboard principal**: KPIs del laboratorio, distribución de materias primas, comparación de costos y cobertura nutricional.
2. **Perfil del animal**: Ficha editable de especie, raza/genética, peso, edad, sistema de manejo y requerimientos nutricionales (pre-cargado con **Gallina criolla — 4 meses, 1.345 kg, 80 g/día**, marcado como pendiente de validación bibliográfica).
3. **Banco de materias primas**: Base editable en SQLite con los 11 ingredientes iniciales del Excel base (costo original `1,688.335 COP/kg`), búsqueda, filtros, validaciones y preservación estricta de datos desconocidos como `Pendiente` (nunca sustituidos por `0`).
4. **Formulador inteligente**: Programación lineal exacta con 3 modos:
   - **A. Menor costo**
   - **B. Ajuste nutricional** (programación por metas)
   - **C. Equilibrio económico-nutricional**
   Incluye auditoría de datos faltantes y diagnóstico de infactibilidad mediante variables de holgura elásticas.
5. **Comparador de dietas**: Comparación directa entre dieta formulada, fórmula original del Excel y concentrados comerciales históricos (sin atribuir nutrientes ficticios cuando solo se conoce el precio).
6. **Laboratorio de digestibilidad**: Registro bibliográfico y experimental por ingrediente, especie, nutriente y método de evaluación.
7. **Explorador multiespecies**: Soporte inicial para Gallinas, Pollos, Codornices, Cerdos, Conejos, Patos, Perros, Gatos y Hámsteres, sin reutilizar requerimientos de gallinas para otras especies, más la matriz **"¿Qué especies puedo alimentar con mi banco de ingredientes?"**.
8. **Simulador económico**: Simulación de precios, escasez y curvas de sensibilidad económica.
9. **Historial de formulaciones**: Consulta, comparación, duplicación, edición, eliminación y exportación desde SQLite.
10. **Informes y exportaciones**: Reportes técnicos descargables en PDF y Excel, más importación validada de `NutriMonog_base_nutricional.xlsx` y plantilla descargable.

## Estructura del proyecto

```text
NutriMonog/
  app.py
  requirements.txt
  README.md
  database/
    database.py
    schema.sql
  modules/
    dashboard.py
    perfil_animal.py
    materias_primas.py
    formulador.py
    optimizacion.py
    comparador.py
    digestibilidad.py
    multiespecies.py
    simulador.py
    historial.py
    informes.py
  data/
    base_nutricional.xlsx
  utils/
    calculations.py
    validations.py
    excel_io.py
    exports.py
    nutrition.py
    ui_helpers.py
  assets/
    logo.png
    styles.css
  tests/
    test_nutrimonog.py
```

## Requisitos e instalación

1. Asegúrese de contar con **Python 3.10 o superior**.
2. Cree y active un entorno virtual (recomendado):

```bash
python -m venv .venv
# En Windows (PowerShell):
.venv\Scripts\Activate.ps1
# En Linux/macOS:
source .venv/bin/activate
```

3. Instale las dependencias:

```bash
pip install -r requirements.txt
```

## Ejecución

Inicie la aplicación localmente con:

```bash
streamlit run app.py
```

Al iniciar, NutriMonog creará automáticamente la base de datos local `data/nutrimonog.db`, el libro `data/base_nutricional.xlsx` y el logotipo en `assets/logo.png` si aún no existen.

## Pruebas automatizadas

Para ejecutar las pruebas unitarias e integradas de optimización, costos, datos faltantes, Excel y exportaciones:

```bash
pytest -v
```

## Autores

**Programa de Medicina Veterinaria y Zootecnia — Universidad Internacional del Trópico Americano**

- Diego Alejendro Bello Gonzales
- Sara Sofia Montealegre Quibay
- Juan Emanuel Paez Arias

