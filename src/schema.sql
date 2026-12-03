-- Banco de dados do simulador (SQLite). Modelo conceitual e lógico: docs/mer.* (MER corrigido).
-- Regras importantes são garantidas PELO BANCO (chaves compostas e CHECK), não só pelo código.

PRAGMA foreign_keys = ON;

-- ============ Referências científicas ============
CREATE TABLE IF NOT EXISTS fonte (
    id           INTEGER PRIMARY KEY,
    codigo       TEXT NOT NULL UNIQUE,                 -- identificador curto, ex.: 'lauer2020'
    referencia   TEXT NOT NULL,                        -- citação
    doi_url      TEXT,
    tipo         TEXT NOT NULL CHECK (tipo IN ('artigo', 'dado_oficial', 'relatorio')),
    data_acesso  TEXT                                  -- AAAA-MM-DD; a ABNT exige em fontes online
);

CREATE TABLE IF NOT EXISTS parametro (
    id            INTEGER PRIMARY KEY,
    caminho       TEXT NOT NULL UNIQUE,                -- ex.: 'virus.R0'
    grupo         TEXT NOT NULL,
    rotulo        TEXT NOT NULL,
    unidade       TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL CHECK (status IN ('fonte', 'derivado', 'calibrar', 'cenario')),
    origem_texto  TEXT NOT NULL,
    descricao     TEXT NOT NULL,
    modulo        TEXT                                 -- NULL = núcleo; senão, o módulo opcional
);

-- Associação N:N: um parâmetro tem 0..N fontes e uma fonte sustenta 0..N parâmetros
CREATE TABLE IF NOT EXISTS parametro_fonte (
    parametro_id INTEGER NOT NULL REFERENCES parametro (id) ON DELETE CASCADE,
    fonte_id     INTEGER NOT NULL REFERENCES fonte (id)     ON DELETE RESTRICT,
    PRIMARY KEY (parametro_id, fonte_id)
);

-- ============ Dados de entrada ============
CREATE TABLE IF NOT EXISTS conjunto_dados (
    id             INTEGER PRIMARY KEY,
    nome           TEXT NOT NULL,
    descricao      TEXT NOT NULL DEFAULT '',
    ano            INTEGER,
    fonte_id       INTEGER REFERENCES fonte (id) ON DELETE SET NULL,   -- opcional (0..1)
    hash_conteudo  TEXT NOT NULL UNIQUE,               -- evita gravar o mesmo conjunto duas vezes
    criado_em      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS municipio (
    id                 INTEGER PRIMARY KEY,
    conjunto_dados_id  INTEGER NOT NULL REFERENCES conjunto_dados (id) ON DELETE CASCADE,
    codigo_ibge        TEXT,                           -- liga com os dados do TABNET/DATASUS
    nome               TEXT NOT NULL,
    populacao          INTEGER NOT NULL CHECK (populacao > 0),
    latitude           REAL CHECK (latitude  BETWEEN -90  AND 90),
    longitude          REAL CHECK (longitude BETWEEN -180 AND 180),
    CHECK ((latitude IS NULL) = (longitude IS NULL)),  -- as duas coordenadas juntas, ou nenhuma
    UNIQUE (conjunto_dados_id, id),                    -- alvo das chaves estrangeiras compostas
    UNIQUE (conjunto_dados_id, codigo_ibge),
    UNIQUE (conjunto_dados_id, nome)
);

-- Óbitos reais, para calibrar e validar o modelo
CREATE TABLE IF NOT EXISTS obito_observado (
    municipio_id  INTEGER NOT NULL REFERENCES municipio (id) ON DELETE CASCADE,
    fonte_id      INTEGER NOT NULL REFERENCES fonte (id)     ON DELETE RESTRICT,
    data          TEXT    NOT NULL,                    -- AAAA-MM-DD
    obitos        INTEGER NOT NULL CHECK (obitos >= 0),
    PRIMARY KEY (municipio_id, fonte_id, data)
);

-- ============ Simulação ============
CREATE TABLE IF NOT EXISTS simulacao (
    id                   INTEGER PRIMARY KEY,
    nome                 TEXT NOT NULL,
    criada_em            TEXT NOT NULL DEFAULT (datetime('now')),
    versao_simulador     TEXT NOT NULL,
    data_inicio          TEXT,                         -- liga o dia 0 da simulação a uma data real
    conjunto_dados_id    INTEGER NOT NULL REFERENCES conjunto_dados (id) ON DELETE RESTRICT,
    municipio_origem_id  INTEGER NOT NULL,
    observacao           TEXT NOT NULL DEFAULT '',
    UNIQUE (id, conjunto_dados_id),
    -- o município de origem TEM que ser do mesmo conjunto de dados da simulação
    FOREIGN KEY (conjunto_dados_id, municipio_origem_id)
        REFERENCES municipio (conjunto_dados_id, id)
);

-- N:N entre simulação e parâmetro: o valor de cada parâmetro usado em cada simulação.
-- Guardar todos os valores permite reproduzir a simulação exatamente.
CREATE TABLE IF NOT EXISTS valor_parametro (
    simulacao_id    INTEGER NOT NULL REFERENCES simulacao (id) ON DELETE CASCADE,
    parametro_id    INTEGER NOT NULL REFERENCES parametro (id) ON DELETE RESTRICT,
    valor_numerico  REAL,
    valor_texto     TEXT,
    PRIMARY KEY (simulacao_id, parametro_id),
    CHECK ((valor_numerico IS NULL) <> (valor_texto IS NULL))     -- exatamente um dos dois
);

-- Resultado de uma calibração (a simulação calibrada guarda os parâmetros ajustados)
CREATE TABLE IF NOT EXISTS calibracao (
    id              INTEGER PRIMARY KEY,
    simulacao_id    INTEGER NOT NULL UNIQUE REFERENCES simulacao (id) ON DELETE CASCADE,
    fonte_id        INTEGER NOT NULL REFERENCES fonte (id),       -- série observada usada
    metodo          TEXT NOT NULL,
    metrica         TEXT NOT NULL,
    erro            REAL NOT NULL,
    periodo_inicio  TEXT NOT NULL,
    periodo_fim     TEXT NOT NULL,
    criada_em       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ Resultados ============
-- Agregado da região por dia. É derivável da tabela por município, mas fica guardado
-- (desnormalização intencional) para listar e comparar simulações sem ler a tabela grande.
CREATE TABLE IF NOT EXISTS resultado_regiao_dia (
    simulacao_id      INTEGER NOT NULL REFERENCES simulacao (id) ON DELETE CASCADE,
    dia               INTEGER NOT NULL CHECK (dia >= 0),
    suscetiveis       REAL NOT NULL,                   -- em pessoas
    expostos          REAL NOT NULL,
    infectados        REAL NOT NULL,
    recuperados       REAL NOT NULL,
    mortos            REAL NOT NULL,
    rt                REAL NOT NULL,
    nivel_quarentena  REAL NOT NULL CHECK (nivel_quarentena BETWEEN 0 AND 1),
    PRIMARY KEY (simulacao_id, dia)
);

-- Estado por município e dia (frações da população do município).
-- conjunto_dados_id é repetido DE PROPÓSITO: permite as duas chaves estrangeiras compostas,
-- que garantem que o município pertence ao conjunto de dados da simulação.
CREATE TABLE IF NOT EXISTS resultado_municipio_dia (
    simulacao_id       INTEGER NOT NULL,
    municipio_id       INTEGER NOT NULL,
    dia                INTEGER NOT NULL CHECK (dia >= 0),
    conjunto_dados_id  INTEGER NOT NULL,
    suscetivel         REAL NOT NULL,
    exposto            REAL NOT NULL,
    infectado          REAL NOT NULL,
    recuperado         REAL NOT NULL,
    morto              REAL NOT NULL,
    fadiga             REAL NOT NULL,
    adesao             REAL NOT NULL,
    reducao            REAL NOT NULL,
    PRIMARY KEY (simulacao_id, municipio_id, dia),
    FOREIGN KEY (simulacao_id, conjunto_dados_id)
        REFERENCES simulacao (id, conjunto_dados_id) ON DELETE CASCADE,
    FOREIGN KEY (conjunto_dados_id, municipio_id)
        REFERENCES municipio (conjunto_dados_id, id)
);

CREATE INDEX IF NOT EXISTS ix_municipio_conjunto ON municipio (conjunto_dados_id);
CREATE INDEX IF NOT EXISTS ix_simulacao_conjunto ON simulacao (conjunto_dados_id);
CREATE INDEX IF NOT EXISTS ix_obito_data ON obito_observado (municipio_id, data);
