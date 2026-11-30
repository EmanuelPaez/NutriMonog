-- NutriMonog SQLite Database Schema
-- Scientific quality states: 'Verificado', 'Preliminar', 'Faltante'

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ingredientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    categoria TEXT DEFAULT 'General',
    cantidad_original_g REAL,
    precio_cop_kg REAL NOT NULL,
    proteina_cruda REAL,
    energia_metabolizable REAL,
    fibra_cruda REAL,
    calcio REAL,
    fosforo_total REAL,
    fosforo_disponible REAL,
    lisina REAL,
    metionina REAL,
    treonina REAL,
    triptofano REAL,
    digestibilidad_proteina REAL,
    digestibilidad_energia REAL,
    digestibilidad_otros TEXT,
    humedad REAL,
    materia_seca REAL,
    inclusion_min REAL DEFAULT 0.0,
    inclusion_max REAL DEFAULT 100.0,
    especies_disponibles TEXT DEFAULT 'Gallinas (preliminar)',
    fuente_bibliografica TEXT DEFAULT 'Excel base preliminar (sin fuente verificada)',
    fecha_actualizacion TEXT,
    nivel_confianza TEXT NOT NULL DEFAULT 'Preliminar' CHECK (nivel_confianza IN ('Verificado', 'Preliminar', 'Faltante')),
    notas TEXT,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS perfiles_animales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_perfil TEXT NOT NULL,
    especie TEXT NOT NULL,
    raza_genetica TEXT,
    peso_kg REAL,
    edad TEXT,
    sexo TEXT,
    etapa_fisiologica TEXT,
    sistema_produccion TEXT,
    objetivo_productivo TEXT,
    consumo_diario_g REAL,
    proteina_min REAL,
    proteina_max REAL,
    energia_min REAL,
    energia_max REAL,
    fibra_max REAL,
    calcio_min REAL,
    calcio_max REAL,
    fosforo_disp_min REAL,
    fosforo_disp_max REAL,
    lisina_min REAL,
    metionina_min REAL,
    estado_validacion TEXT NOT NULL DEFAULT 'Preliminar' CHECK (estado_validacion IN ('Verificado', 'Preliminar', 'Faltante')),
    pendiente_validacion_bibliografica INTEGER NOT NULL DEFAULT 1,
    notas TEXT,
    es_activo INTEGER NOT NULL DEFAULT 0,
    fecha_actualizacion TEXT
);

CREATE TABLE IF NOT EXISTS concentrados_comerciales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    especie_etapa TEXT NOT NULL,
    marca_producto TEXT NOT NULL,
    presentacion_texto TEXT,
    peso_kg REAL NOT NULL,
    precio_total_cop REAL NOT NULL,
    precio_cop_kg REAL NOT NULL,
    proteina_declarada REAL,
    energia_declarada REAL,
    fibra_declarada REAL,
    calcio_declarado REAL,
    fosforo_declarado REAL,
    composicion_conocida INTEGER NOT NULL DEFAULT 0,
    es_referencia_historica INTEGER NOT NULL DEFAULT 1,
    notas TEXT,
    fecha_registro TEXT
);

CREATE TABLE IF NOT EXISTS digestibilidad_registros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingrediente_id INTEGER NOT NULL,
    especie TEXT NOT NULL,
    nutriente TEXT NOT NULL,
    valor REAL NOT NULL,
    unidad TEXT NOT NULL DEFAULT '%',
    tipo_dato TEXT NOT NULL DEFAULT 'Bibliográfico' CHECK (tipo_dato IN ('Bibliográfico', 'Experimental')),
    metodo_evaluacion TEXT NOT NULL,
    fuente TEXT NOT NULL,
    nivel_confianza TEXT NOT NULL DEFAULT 'Preliminar' CHECK (nivel_confianza IN ('Verificado', 'Preliminar', 'Faltante')),
    observaciones TEXT,
    fecha_registro TEXT,
    FOREIGN KEY (ingrediente_id) REFERENCES ingredientes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS requerimientos_especies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    especie TEXT NOT NULL,
    etapa_fisiologica TEXT NOT NULL,
    objetivo_productivo TEXT NOT NULL,
    proteina_min REAL,
    proteina_max REAL,
    energia_min REAL,
    energia_max REAL,
    fibra_min REAL,
    fibra_max REAL,
    calcio_min REAL,
    calcio_max REAL,
    fosforo_disp_min REAL,
    fosforo_disp_max REAL,
    restricciones_especificas TEXT,
    fuente TEXT,
    estado_validacion TEXT NOT NULL DEFAULT 'Faltante' CHECK (estado_validacion IN ('Verificado', 'Preliminar', 'Faltante')),
    notas TEXT,
    UNIQUE(especie, etapa_fisiologica, objetivo_productivo)
);

CREATE TABLE IF NOT EXISTS formulaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    fecha TEXT NOT NULL,
    especie TEXT NOT NULL,
    perfil_id INTEGER,
    perfil_snapshot_json TEXT NOT NULL,
    modo_optimizacion TEXT NOT NULL,
    lote_kg REAL NOT NULL DEFAULT 100.0,
    costo_cop_kg REAL NOT NULL,
    costo_lote_cop REAL NOT NULL,
    ingredientes_json TEXT NOT NULL,
    resultados_nutricionales_json TEXT NOT NULL,
    restricciones_json TEXT NOT NULL,
    estado_validacion TEXT NOT NULL,
    advertencias_json TEXT,
    notas TEXT,
    FOREIGN KEY (perfil_id) REFERENCES perfiles_animales(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS control_advertencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campo TEXT NOT NULL,
    observacion TEXT NOT NULL,
    origen TEXT DEFAULT 'Excel base'
);
