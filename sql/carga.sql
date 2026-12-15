-- =============================================================================
-- CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
-- E5 - Carga: move os dados das tabelas de staging (criadas pelo ogr2ogr a
--      partir dos GeoPackages em dados/tratados/) para as tabelas definitivas
--      criadas por sql/schema.sql.
--
-- Pre-requisitos, nesta ordem (comandos completos no README.md):
--   1. psql -d <banco> -f sql/schema.sql
--   2. ogr2ogr ... dados/tratados/pantanal.gpkg             -> schema staging
--   3. ogr2ogr ... dados/tratados/pantanal_hidrografia.gpkg -> schema staging
--   4. psql -d <banco> -f sql/carga.sql                     (este arquivo)
--
-- Observacao sobre os nomes em staging: as camadas do PRODES trazem na origem
-- um atributo chamado "fid", reservado pelo GeoPackage para a chave primaria.
-- O preparo o renomeou para "fid_origem", e e esse o nome usado aqui.
--
-- Os INSERT ... SELECT abaixo aplicam, de uma vez:
--   - renomeacao das colunas da origem para snake_case em portugues;
--   - ST_MakeValid + ST_CollectionExtract + ST_Multi (geometrias validas);
--   - descarte de geometrias nulas ou vazias;
--   - normalizacao de texto (trim, caixa) e tratamento de vazios como NULL;
--   - saneamento dos defeitos de origem documentados em DICIONARIO.md (B.5).
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- 0. Funcao auxiliar: saneia poligonos vindos de vetorizacao de raster.
--    ST_MakeValid pode devolver GEOMETRYCOLLECTION; ST_CollectionExtract(...,3)
--    mantem so as partes poligonais e ST_Multi homogeneiza para MULTIPOLYGON.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION pg_temp.saneia_poligono(g geometry)
RETURNS geometry
LANGUAGE sql IMMUTABLE AS $$
    SELECT ST_Multi(ST_CollectionExtract(ST_MakeValid($1), 3));
$$;

-- -----------------------------------------------------------------------------
-- 1. Tabelas de dominio, povoadas a partir dos valores realmente observados
-- -----------------------------------------------------------------------------
INSERT INTO classe_ocupacao (codigo, descricao) VALUES
    ('DESMATAMENTO', 'Supressao de vegetacao nativa detectada pelo PRODES'),
    ('HIDROGRAFIA',  'Corpo de agua na mascara de hidrografia do PRODES')
ON CONFLICT (codigo) DO NOTHING;

-- Rede de seguranca: se a origem trouxer uma classe nova em uma atualizacao,
-- ela entra aqui em vez de quebrar a FK.
INSERT INTO classe_ocupacao (codigo, descricao)
SELECT DISTINCT upper(trim(main_class)),
       'Classe presente na origem, sem descricao catalogada'
  FROM (SELECT main_class FROM staging.desmatamento_anual
        UNION ALL
        SELECT main_class FROM staging.hidrografia) t
 WHERE main_class IS NOT NULL AND trim(main_class) <> ''
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO satelite (codigo, nome, programa) VALUES
    ('landsat5',      'Landsat 5',              'PRODES'),
    ('landsat7',      'Landsat 7',              'PRODES'),
    ('landsat8',      'Landsat 8',              'PRODES'),
    ('landsat9',      'Landsat 9',              'PRODES'),
    ('landsat',       'Landsat (nao especificado)', 'PRODES'),
    ('Sentinel-2',    'Sentinel-2',             'PRODES'),
    ('sentinel',      'Sentinel (nao especificado)', 'PRODES'),
    ('resourcesat-2', 'ResourceSat-2',          'PRODES'),
    ('GOES-19',       'GOES-19',                'QUEIMADAS'),
    ('NOAA-20',       'NOAA-20',                'QUEIMADAS'),
    ('NOAA-21',       'NOAA-21',                'QUEIMADAS'),
    ('NPP-375',       'Suomi NPP (VIIRS 375 m)',    'QUEIMADAS'),
    ('NPP-375D',      'Suomi NPP (VIIRS 375 m, diurno)', 'QUEIMADAS'),
    ('AQUA_M-T',      'Aqua (MODIS, tarde)',    'QUEIMADAS'),
    ('AQUA_M-M',      'Aqua (MODIS, manha)',    'QUEIMADAS'),
    ('TERRA_M-T',     'Terra (MODIS, tarde)',   'QUEIMADAS'),
    ('TERRA_M-M',     'Terra (MODIS, manha)',   'QUEIMADAS'),
    ('METOP-B',       'MetOp-B',                'QUEIMADAS'),
    ('METOP-C',       'MetOp-C',                'QUEIMADAS'),
    ('MSG-03',        'Meteosat Second Generation 03', 'QUEIMADAS')
ON CONFLICT (codigo) DO NOTHING;

-- Rede de seguranca equivalente para plataformas novas.
INSERT INTO satelite (codigo, nome, programa)
SELECT DISTINCT trim(satellite), trim(satellite), 'PRODES'
  FROM (SELECT satellite FROM staging.desmatamento_anual
        UNION ALL
        SELECT satellite FROM staging.hidrografia) t
 WHERE satellite IS NOT NULL AND trim(satellite) <> ''
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO satelite (codigo, nome, programa)
SELECT DISTINCT trim(satelite), trim(satelite), 'QUEIMADAS'
  FROM staging.foco_calor
 WHERE satelite IS NOT NULL AND trim(satelite) <> ''
ON CONFLICT (codigo) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 2. estado  (area_km2 derivada)
-- -----------------------------------------------------------------------------
INSERT INTO estado (sigla, nome, geocodigo, area_km2, geom)
SELECT trim(sigla),
       trim(nome),
       trim(geocodigo),
       round((ST_Area(pg_temp.saneia_poligono(geom)::geography) / 1e6)::numeric, 3),
       pg_temp.saneia_poligono(geom)
  FROM staging.estado
 WHERE geom IS NOT NULL
   AND NOT ST_IsEmpty(pg_temp.saneia_poligono(geom));

-- -----------------------------------------------------------------------------
-- 3. municipio  (sigla_uf derivada por juncao espacial com estado)
--    ST_PointOnSurface garante um ponto interno, evitando ambiguidade em
--    municipios que apenas tocam a divisa entre MS e MT.
-- -----------------------------------------------------------------------------
INSERT INTO municipio (geocodigo, nome, sigla_uf, area_km2, ano_referencia, geom)
SELECT m.geocodigo, m.nome, e.sigla, m.area_km2, m.ano_referencia, m.geom
  FROM (
        SELECT trim(geocodigo)       AS geocodigo,
               trim(nome)            AS nome,
               anoderefer::smallint  AS ano_referencia,
               round((ST_Area(pg_temp.saneia_poligono(geom)::geography)
                      / 1e6)::numeric, 3) AS area_km2,
               pg_temp.saneia_poligono(geom) AS geom
          FROM staging.municipio
         WHERE geom IS NOT NULL
       ) m
  JOIN estado e
    ON ST_Intersects(e.geom, ST_PointOnSurface(m.geom))
 WHERE NOT ST_IsEmpty(m.geom);

-- -----------------------------------------------------------------------------
-- 4. limite_bioma
-- -----------------------------------------------------------------------------
INSERT INTO limite_bioma (id, bioma, cd_bioma, area_km2, geom)
SELECT id::integer,
       trim(bioma),
       cd_bioma::integer,
       round(area_km::numeric, 3),
       pg_temp.saneia_poligono(geom)
  FROM staging.limite_bioma
 WHERE geom IS NOT NULL
   AND NOT ST_IsEmpty(pg_temp.saneia_poligono(geom));

-- -----------------------------------------------------------------------------
-- 5. unidade_conservacao
-- -----------------------------------------------------------------------------
INSERT INTO unidade_conservacao
       (id, nome, categoria, grupo, esfera, ano_criacao, geom)
SELECT id::integer,
       trim(nome),
       nullif(trim(categoria), ''),
       nullif(trim(grupo), ''),
       nullif(trim(esfera), ''),
       nullif(regexp_replace(coalesce(ano_cria, ''), '\D', '', 'g'), '')::smallint,
       pg_temp.saneia_poligono(geom)
  FROM staging.unidade_conservacao
 WHERE geom IS NOT NULL
   AND NOT ST_IsEmpty(pg_temp.saneia_poligono(geom));

-- -----------------------------------------------------------------------------
-- 6. terra_indigena
-- -----------------------------------------------------------------------------
INSERT INTO terra_indigena
       (id, codigo_terra, nome_terra, etnia, fase, geom)
SELECT id::integer,
       terrai_cod::integer,
       trim(terrai_nom),
       nullif(trim(etnia_nome), ''),
       nullif(trim(fase_ti), ''),
       pg_temp.saneia_poligono(geom)
  FROM staging.terra_indigena
 WHERE geom IS NOT NULL
   AND NOT ST_IsEmpty(pg_temp.saneia_poligono(geom));

-- -----------------------------------------------------------------------------
-- 7. desmatamento_anual  (PRODES, incremento anual)
--
--    Saneamentos especificos, todos documentados em DICIONARIO.md (B.5):
--    - "nuvem": a origem traz 2 registros com um ANO (2008, 2014) no lugar do
--      indicador 0/1. Valores fora de {0,1} viram NULL.
--    - "origem": a origem mistura caixa ('Pantanal' x 'pantanal') e tem um erro
--      de digitacao ('ANTIGO AMAZIONA'). O texto e padronizado em maiusculas e
--      o erro e corrigido, preservando o valor bruto na coluna de origem.
-- -----------------------------------------------------------------------------
INSERT INTO desmatamento_anual
       (uuid, classe_principal, classe, ano, data_imagem, dia_juliano,
        area_km2, sigla_uf, orbita_ponto, cena, nuvem, origem,
        satelite, sensor, geom)
SELECT uuid::uuid,
       upper(trim(main_class)),
       trim(class_name),
       year::smallint,
       image_date::date,
       julian_day::smallint,
       area_km::numeric,
       nullif(trim(state), ''),
       nullif(trim(path_row), ''),
       scene_id::integer,
       CASE WHEN def_cloud IN (0, 1) THEN def_cloud::smallint END,
       CASE upper(trim(coalesce(source, '')))
            WHEN 'ANTIGO AMAZIONA' THEN 'ANTIGO AMAZONIA'
            WHEN ''                THEN NULL
            ELSE upper(trim(source))
       END,
       nullif(trim(satellite), ''),
       nullif(trim(sensor), ''),
       pg_temp.saneia_poligono(geom)
  FROM staging.desmatamento_anual
 WHERE geom IS NOT NULL
   AND NOT ST_IsEmpty(pg_temp.saneia_poligono(geom))
   AND uuid IS NOT NULL
   AND year IS NOT NULL
   AND area_km IS NOT NULL
ON CONFLICT (uuid) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 8. hidrografia  (mascara de corpos de agua; POLIGONOS, nao linhas)
--    Vem do GeoPackage separado, por causa do limite de 100 MB do GitHub.
--    "satelite" e nulo em cerca de 2.320 registros da origem.
-- -----------------------------------------------------------------------------
INSERT INTO hidrografia
       (uuid, classe_principal, classe, ano, data_imagem, dia_juliano,
        area_km2, sigla_uf, orbita_ponto, cena, origem, satelite, sensor, geom)
SELECT uuid::uuid,
       upper(trim(main_class)),
       nullif(trim(class_name), ''),
       year::smallint,
       image_date::date,
       julian_day::smallint,
       area_km::numeric,
       nullif(trim(state), ''),
       nullif(trim(path_row), ''),
       scene_id::integer,
       nullif(upper(trim(coalesce(source, ''))), ''),
       nullif(trim(satellite), ''),
       nullif(trim(sensor), ''),
       pg_temp.saneia_poligono(geom)
  FROM staging.hidrografia
 WHERE geom IS NOT NULL
   AND NOT ST_IsEmpty(pg_temp.saneia_poligono(geom))
   AND uuid IS NOT NULL
   AND area_km IS NOT NULL
ON CONFLICT (uuid) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 9. foco_calor  (unica tabela de pontos)
--    cod_municipio e DERIVADO por ST_Within contra municipio, e nao copiado do
--    CSV: a definicao de bioma da origem nao coincide exatamente com a lista de
--    municipios do TerraBrasilis. O valor original fica em cod_municipio_src
--    para conferencia (ver R-6 do plano e B.5 do dicionario).
--    Focos que nao caem em nenhum dos 22 municipios sao descartados aqui.
-- -----------------------------------------------------------------------------
INSERT INTO foco_calor
       (id_foco, data_hora_gmt, satelite, cod_municipio, cod_municipio_src,
        bioma, dias_sem_chuva, precipitacao_mm, risco_fogo, frp, geom)
SELECT DISTINCT ON (f.id_foco)
       f.id_foco, f.data_hora_gmt, f.satelite, m.geocodigo,
       f.cod_municipio_src, f.bioma, f.dias_sem_chuva, f.precipitacao_mm,
       f.risco_fogo, f.frp, f.geom
  FROM (
        SELECT id::uuid                        AS id_foco,
               data_hora_gmt::timestamp        AS data_hora_gmt,
               trim(satelite)                  AS satelite,
               nullif(trim(municipio_id), '')  AS cod_municipio_src,
               trim(bioma)                     AS bioma,
               CASE WHEN numero_dias_sem_chuva::numeric >= 0
                    THEN numero_dias_sem_chuva::numeric::smallint END
                                               AS dias_sem_chuva,
               CASE WHEN precipitacao::numeric >= 0
                    THEN precipitacao::numeric END AS precipitacao_mm,
               -- A origem usa -999 como sentinela de "sem dado" em risco_fogo
               -- (87 registros). Vira NULL; o foco NAO e descartado, porque a
               -- geometria continua valida. Ver DICIONARIO.md, secao B.5.
               CASE WHEN risco_fogo::numeric BETWEEN 0 AND 1
                    THEN risco_fogo::numeric END  AS risco_fogo,
               frp::numeric                    AS frp,
               geom
          FROM staging.foco_calor
         WHERE geom IS NOT NULL
           AND NOT ST_IsEmpty(geom)
           AND id IS NOT NULL
           AND data_hora_gmt IS NOT NULL
       ) f
  JOIN municipio m
    ON ST_Within(f.geom, m.geom)
ON CONFLICT (id_foco) DO NOTHING;

COMMIT;

-- -----------------------------------------------------------------------------
-- 10. Estatisticas para o planejador
-- -----------------------------------------------------------------------------
ANALYZE estado;
ANALYZE municipio;
ANALYZE limite_bioma;
ANALYZE unidade_conservacao;
ANALYZE terra_indigena;
ANALYZE desmatamento_anual;
ANALYZE hidrografia;
ANALYZE foco_calor;
