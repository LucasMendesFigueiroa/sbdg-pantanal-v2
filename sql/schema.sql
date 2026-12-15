-- =============================================================================
-- CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
-- Base: Supressao de vegetacao nativa e focos de calor no bioma Pantanal
--
-- Fontes: INPE - TerraBrasilis (PRODES) e INPE - Programa Queimadas
-- Licenca dos dados: CC BY-SA 4.0 - atribuicao obrigatoria ao INPE
--
-- SRID 4674 (SIRGAS 2000): datum oficial do Brasil e SRC nativo de todas as
-- camadas do TerraBrasilis (confirmado no DefaultSRS do WFS, camada a camada).
-- Adotado para nao reprojetar o volume maior de dados. Apenas os focos de calor
-- chegam em EPSG:4326 e sao reprojetados no preparo. Medidas em metro usam
-- cast para geography ou EPSG:31981/31982 (SIRGAS 2000 / UTM 21S e 22S).
--
-- Execucao: psql -d <banco> -f sql/schema.sql
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

-- -----------------------------------------------------------------------------
-- Tabelas de dominio (sem geometria; nao contam para o minimo de 3 espaciais)
-- -----------------------------------------------------------------------------

-- Povoada no preparo a partir dos valores distintos de main_class observados
-- nas camadas do PRODES. Os codigos sao internos a esta base.
CREATE TABLE classe_ocupacao (
    codigo       varchar(30)  NOT NULL,
    descricao    varchar(120) NOT NULL,
    CONSTRAINT pk_classe_ocupacao PRIMARY KEY (codigo),
    CONSTRAINT ck_classe_ocupacao_codigo CHECK (codigo = upper(codigo))
);

COMMENT ON TABLE classe_ocupacao IS
  'Dominio das classes tematicas do PRODES (coluna main_class na origem).';

-- Reune as plataformas do PRODES (landsat8, Sentinel-2, ...) e do Programa
-- Queimadas (GOES-19, NOAA-20, AQUA, ...). Povoada no preparo.
CREATE TABLE satelite (
    codigo       varchar(30)  NOT NULL,
    nome         varchar(60)  NOT NULL,
    programa     varchar(20)  NOT NULL,
    CONSTRAINT pk_satelite PRIMARY KEY (codigo),
    CONSTRAINT ck_satelite_programa
        CHECK (programa IN ('PRODES', 'QUEIMADAS', 'AMBOS'))
);

COMMENT ON TABLE satelite IS
  'Dominio das plataformas orbitais citadas nas duas fontes do INPE.';

-- -----------------------------------------------------------------------------
-- Tabelas espaciais
-- -----------------------------------------------------------------------------

-- 1. estado -------------------------------------------------------------------
CREATE TABLE estado (
    sigla        char(2)      NOT NULL,
    nome         varchar(60)  NOT NULL,
    geocodigo    char(2)      NOT NULL,
    area_km2     numeric(14,3),
    geom         geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_estado PRIMARY KEY (sigla),
    CONSTRAINT uq_estado_geocodigo UNIQUE (geocodigo),
    CONSTRAINT ck_estado_sigla         CHECK (sigla IN ('MS', 'MT')),
    CONSTRAINT ck_estado_area          CHECK (area_km2 IS NULL OR area_km2 >= 0),
    CONSTRAINT ck_estado_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_estado_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE estado IS
  'Unidades da federacao com area no bioma Pantanal (MS e MT).';
COMMENT ON COLUMN estado.area_km2 IS
  'Derivada: ST_Area(geom::geography)/1e6.';

-- 2. municipio ----------------------------------------------------------------
CREATE TABLE municipio (
    geocodigo       char(7)      NOT NULL,
    nome            varchar(100) NOT NULL,
    sigla_uf        char(2)      NOT NULL,
    area_km2        numeric(14,3),
    ano_referencia  smallint,
    geom            geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_municipio PRIMARY KEY (geocodigo),
    CONSTRAINT fk_municipio_estado
        FOREIGN KEY (sigla_uf) REFERENCES estado (sigla),
    CONSTRAINT ck_municipio_geocodigo CHECK (geocodigo ~ '^[0-9]{7}$'),
    CONSTRAINT ck_municipio_area      CHECK (area_km2 IS NULL OR area_km2 >= 0),
    CONSTRAINT ck_municipio_ano
        CHECK (ano_referencia IS NULL OR ano_referencia BETWEEN 1990 AND 2030),
    CONSTRAINT ck_municipio_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_municipio_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE municipio IS
  'Municipios com area no bioma Pantanal (22 feicoes, MS e MT).';
COMMENT ON COLUMN municipio.geocodigo IS
  'Codigo IBGE de 7 digitos. Fecha a FK com foco_calor.cod_municipio.';
COMMENT ON COLUMN municipio.sigla_uf IS
  'Derivada: juncao espacial com estado (a origem nao traz a UF).';
COMMENT ON COLUMN municipio.ano_referencia IS
  'Coluna anoderefer da origem; vem nula em todas as feicoes coletadas.';

-- 3. limite_bioma -------------------------------------------------------------
CREATE TABLE limite_bioma (
    id           integer      NOT NULL,
    bioma        varchar(40)  NOT NULL,
    cd_bioma     integer      NOT NULL,
    area_km2     numeric(14,3),
    geom         geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_limite_bioma PRIMARY KEY (id),
    CONSTRAINT ck_limite_bioma_area          CHECK (area_km2 IS NULL OR area_km2 >= 0),
    CONSTRAINT ck_limite_bioma_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_limite_bioma_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE limite_bioma IS
  'Limite oficial do bioma Pantanal usado pelo PRODES (1 feicao).';

-- 4. unidade_conservacao ------------------------------------------------------
CREATE TABLE unidade_conservacao (
    id            integer      NOT NULL,
    nome          varchar(150) NOT NULL,
    categoria     varchar(80),
    grupo         varchar(40),
    esfera        varchar(40),
    ano_criacao   smallint,
    geom          geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_unidade_conservacao PRIMARY KEY (id),
    CONSTRAINT ck_uc_ano
        CHECK (ano_criacao IS NULL OR ano_criacao BETWEEN 1900 AND 2030),
    CONSTRAINT ck_uc_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_uc_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE unidade_conservacao IS
  'Unidades de conservacao no bioma Pantanal (19 feicoes).';

-- 5. terra_indigena -----------------------------------------------------------
CREATE TABLE terra_indigena (
    id            integer      NOT NULL,
    codigo_terra  integer      NOT NULL,
    nome_terra    varchar(150) NOT NULL,
    etnia         varchar(150),
    fase          varchar(60),
    geom          geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_terra_indigena PRIMARY KEY (id),
    CONSTRAINT uq_terra_indigena_codigo UNIQUE (codigo_terra),
    CONSTRAINT ck_ti_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_ti_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE terra_indigena IS
  'Areas indigenas no bioma Pantanal (8 feicoes).';

-- 6. desmatamento_anual -------------------------------------------------------
CREATE TABLE desmatamento_anual (
    id                serial        NOT NULL,
    uuid              uuid          NOT NULL,
    classe_principal  varchar(30)   NOT NULL,
    classe            varchar(20)   NOT NULL,
    ano               smallint      NOT NULL,
    data_imagem       date,
    dia_juliano       smallint,
    area_km2          numeric(14,6) NOT NULL,
    sigla_uf          char(2),
    orbita_ponto      varchar(10),
    cena              integer,
    nuvem             smallint,
    origem            varchar(40),
    satelite          varchar(30),
    sensor            varchar(20),
    geom              geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_desmatamento_anual PRIMARY KEY (id),
    CONSTRAINT uq_desmatamento_uuid UNIQUE (uuid),
    CONSTRAINT fk_desmatamento_classe
        FOREIGN KEY (classe_principal) REFERENCES classe_ocupacao (codigo),
    CONSTRAINT fk_desmatamento_satelite
        FOREIGN KEY (satelite) REFERENCES satelite (codigo),
    -- A fonte descreve a serie como "desde 2004", mas os dados trazem 11
    -- poligonos de 2001 a 2003, e os anos 2012 e 2015 estao ausentes.
    -- Ver DICIONARIO.md, secao B.5.
    CONSTRAINT ck_desmatamento_ano   CHECK (ano BETWEEN 2001 AND 2026),
    CONSTRAINT ck_desmatamento_area  CHECK (area_km2 >= 0),
    CONSTRAINT ck_desmatamento_dia
        CHECK (dia_juliano IS NULL OR dia_juliano BETWEEN 1 AND 366),
    -- A origem traz 2 registros com um ANO no lugar do indicador 0/1 nesta
    -- coluna; a carga os converte para NULL. Ver DICIONARIO.md, secao B.5.
    CONSTRAINT ck_desmatamento_nuvem
        CHECK (nuvem IS NULL OR nuvem IN (0, 1)),
    CONSTRAINT ck_desmatamento_uf
        CHECK (sigla_uf IS NULL OR sigla_uf IN ('MS', 'MT')),
    CONSTRAINT ck_desmatamento_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_desmatamento_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE desmatamento_anual IS
  'PRODES: incremento anual na supressao da vegetacao nativa, 2004-2025.';
COMMENT ON COLUMN desmatamento_anual.uuid IS
  'Identificador da feicao na origem (coluna uuid); chave natural.';
COMMENT ON COLUMN desmatamento_anual.classe IS
  'Coluna class_name da origem, codificada por ano (ex.: d2021).';
COMMENT ON COLUMN desmatamento_anual.nuvem IS
  'Coluna def_cloud da origem; nula em parte dos registros.';
COMMENT ON COLUMN desmatamento_anual.orbita_ponto IS
  'Coluna path_row: orbita/ponto da cena Landsat de referencia.';

-- 7. hidrografia --------------------------------------------------------------
CREATE TABLE hidrografia (
    id                serial        NOT NULL,
    uuid              uuid          NOT NULL,
    classe_principal  varchar(30)   NOT NULL,
    classe            varchar(20),
    ano               smallint,
    data_imagem       date,
    dia_juliano       smallint,
    area_km2          numeric(14,6) NOT NULL,
    sigla_uf          char(2),
    orbita_ponto      varchar(10),
    cena              integer,
    origem            varchar(40),
    satelite          varchar(30),
    sensor            varchar(20),
    geom              geometry(MultiPolygon, 4674) NOT NULL,
    CONSTRAINT pk_hidrografia PRIMARY KEY (id),
    CONSTRAINT uq_hidrografia_uuid UNIQUE (uuid),
    CONSTRAINT fk_hidrografia_classe
        FOREIGN KEY (classe_principal) REFERENCES classe_ocupacao (codigo),
    CONSTRAINT ck_hidrografia_area CHECK (area_km2 >= 0),
    CONSTRAINT ck_hidrografia_uf
        CHECK (sigla_uf IS NULL OR sigla_uf IN ('MS', 'MT')),
    CONSTRAINT ck_hidrografia_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_hidrografia_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE hidrografia IS
  'Mascara de corpos de agua do PRODES. ATENCAO: sao POLIGONOS de espelho '
  'de agua, nao rede de drenagem em linha.';

-- 8. foco_calor ---------------------------------------------------------------
CREATE TABLE foco_calor (
    id_foco           uuid          NOT NULL,
    data_hora_gmt     timestamp     NOT NULL,
    satelite          varchar(30)   NOT NULL,
    cod_municipio     char(7)       NOT NULL,
    cod_municipio_src char(7),
    bioma             varchar(40)   NOT NULL,
    dias_sem_chuva    smallint,
    precipitacao_mm   numeric(8,2),
    risco_fogo        numeric(4,2),
    frp               numeric(10,2),
    geom              geometry(Point, 4674) NOT NULL,
    CONSTRAINT pk_foco_calor PRIMARY KEY (id_foco),
    CONSTRAINT fk_foco_municipio
        FOREIGN KEY (cod_municipio) REFERENCES municipio (geocodigo),
    CONSTRAINT fk_foco_satelite
        FOREIGN KEY (satelite) REFERENCES satelite (codigo),
    CONSTRAINT ck_foco_bioma  CHECK (bioma = 'Pantanal'),
    CONSTRAINT ck_foco_risco  CHECK (risco_fogo IS NULL OR risco_fogo BETWEEN 0 AND 1),
    CONSTRAINT ck_foco_precip CHECK (precipitacao_mm IS NULL OR precipitacao_mm >= 0),
    CONSTRAINT ck_foco_frp    CHECK (frp IS NULL OR frp >= 0),
    CONSTRAINT ck_foco_dias   CHECK (dias_sem_chuva IS NULL OR dias_sem_chuva >= 0),
    CONSTRAINT ck_foco_geom_valida   CHECK (ST_IsValid(geom)),
    CONSTRAINT ck_foco_geom_naovazia CHECK (NOT ST_IsEmpty(geom))
);

COMMENT ON TABLE foco_calor IS
  'Focos de calor detectados por satelite no bioma Pantanal (Programa '
  'Queimadas). Unica tabela em geometria de ponto.';
COMMENT ON COLUMN foco_calor.cod_municipio IS
  'Municipio obtido por ST_Within(geom, municipio.geom); fecha a FK.';
COMMENT ON COLUMN foco_calor.cod_municipio_src IS
  'Coluna municipio_id da origem, mantida para conferencia. Divergencias '
  'em relacao a cod_municipio estao documentadas no DICIONARIO.md (B.5).';
COMMENT ON COLUMN foco_calor.frp IS
  'Fire Radiative Power (MW). Nulo em parte dos registros da origem.';

-- -----------------------------------------------------------------------------
-- Indices espaciais GiST (todas as tabelas espaciais)
-- -----------------------------------------------------------------------------
CREATE INDEX ix_estado_geom              ON estado              USING GIST (geom);
CREATE INDEX ix_municipio_geom           ON municipio           USING GIST (geom);
CREATE INDEX ix_limite_bioma_geom        ON limite_bioma        USING GIST (geom);
CREATE INDEX ix_unidade_conservacao_geom ON unidade_conservacao USING GIST (geom);
CREATE INDEX ix_terra_indigena_geom      ON terra_indigena      USING GIST (geom);
CREATE INDEX ix_desmatamento_geom        ON desmatamento_anual  USING GIST (geom);
CREATE INDEX ix_hidrografia_geom         ON hidrografia         USING GIST (geom);
CREATE INDEX ix_foco_calor_geom          ON foco_calor          USING GIST (geom);

-- -----------------------------------------------------------------------------
-- Indices GiST sobre o cast para geography
--
-- Consultas de distancia em METROS sobre dados em graus usam
-- ST_DWithin(a::geography, b::geography, metros). O cast impede o uso do
-- indice da coluna geometry, entao sem estes indices funcionais a consulta 4
-- de sql/consultas.sql vira um cruzamento de 37 mil x 35 mil poligonos.
-- -----------------------------------------------------------------------------
CREATE INDEX ix_hidrografia_geog        ON hidrografia        USING GIST ((geom::geography));
CREATE INDEX ix_desmatamento_geog       ON desmatamento_anual USING GIST ((geom::geography));
CREATE INDEX ix_foco_calor_geog         ON foco_calor         USING GIST ((geom::geography));

-- -----------------------------------------------------------------------------
-- Indices de apoio as consultas por atributo
-- -----------------------------------------------------------------------------
CREATE INDEX ix_desmatamento_ano     ON desmatamento_anual (ano);
CREATE INDEX ix_desmatamento_uf      ON desmatamento_anual (sigla_uf);
CREATE INDEX ix_foco_calor_data      ON foco_calor (data_hora_gmt);
CREATE INDEX ix_foco_calor_municipio ON foco_calor (cod_municipio);
CREATE INDEX ix_municipio_uf         ON municipio (sigla_uf);
