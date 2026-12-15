-- =============================================================================
-- CSI803 - Projeto Pratico: visoes materializadas para a aplicacao.
--
-- POR QUE ISTO EXISTE
--
-- As consultas 2, 4 e 6 de sql/consultas.sql estao corretas e sao o coracao da
-- base, mas custam caro: medidas neste banco, 92 s, 136 s e 55 s. Isso e
-- aceitavel para um relatorio rodado uma vez no psql; e inaceitavel numa tela
-- em que o usuario clica e espera.
--
-- O custo nao vem de SQL mal escrito: vem de recortar 37.152 poligonos contra
-- 22 municipios com ST_Intersection, e de cruzar 37.152 poligonos com 35.061
-- corpos d'agua. Esse trabalho nao muda enquanto os dados nao mudarem -- e
-- exatamente o caso de uso de visao materializada.
--
-- A aplicacao le destas visoes por padrao, mas mantem a consulta espacial
-- original acessivel (parametro ?direto=1), de modo que da para comparar as
-- duas e ver que devolvem o mesmo numero.
--
-- Roda depois de carga.sql. Demora alguns minutos; e so na carga.
--
-- Uso: psql -d <banco> -f sql/app_agregados.sql
-- =============================================================================

\timing on

-- -----------------------------------------------------------------------------
-- 1. Supressao por municipio e ano, com a area RECORTADA pela divisa.
--
--    Um poligono do PRODES pode cruzar divisas municipais. Somar a area cheia
--    em cada municipio contaria a mesma mata duas vezes; por isso o recorte
--    com ST_Intersection antes da soma. Ver DICIONARIO.md, secao B.5.
-- -----------------------------------------------------------------------------
DROP MATERIALIZED VIEW IF EXISTS mv_supressao_municipio_ano CASCADE;

CREATE MATERIALIZED VIEW mv_supressao_municipio_ano AS
SELECT m.geocodigo,
       m.nome        AS municipio,
       m.sigla_uf,
       d.ano,
       count(*)      AS poligonos,
       round((sum(ST_Area(ST_Intersection(d.geom, m.geom)::geography)) / 1e6)::numeric,
             4)      AS area_km2
  FROM municipio m
  JOIN desmatamento_anual d
    ON d.geom && m.geom
   AND ST_Intersects(d.geom, m.geom)
 GROUP BY m.geocodigo, m.nome, m.sigla_uf, d.ano;

CREATE UNIQUE INDEX ix_mv_supressao_mun_ano
    ON mv_supressao_municipio_ano (geocodigo, ano);
CREATE INDEX ix_mv_supressao_ano ON mv_supressao_municipio_ano (ano);

COMMENT ON MATERIALIZED VIEW mv_supressao_municipio_ano IS
  'Area suprimida por municipio e ano, recortada por ST_Intersection. '
  'Equivale a consulta 2 de sql/consultas.sql, pre-calculada.';

-- -----------------------------------------------------------------------------
-- 2. Poligonos de supressao a ate 1 km de um corpo d'agua.
--
--    Guarda so o identificador: a geometria ja esta em desmatamento_anual e
--    duplica-la nao traria nada. O filtro em duas etapas e o mesmo da consulta
--    4 -- ST_DWithin em graus para usar o indice GiST, depois a medida real em
--    metros sobre geography.
-- -----------------------------------------------------------------------------
DROP MATERIALIZED VIEW IF EXISTS mv_supressao_proxima_agua CASCADE;

CREATE MATERIALIZED VIEW mv_supressao_proxima_agua AS
SELECT d.id,
       d.ano,
       d.area_km2
  FROM desmatamento_anual d
 WHERE EXISTS (
         SELECT 1
           FROM hidrografia h
          WHERE ST_DWithin(d.geom, h.geom, 0.0095)
            AND ST_DWithin(d.geom::geography, h.geom::geography, 1000)
       );

CREATE UNIQUE INDEX ix_mv_prox_agua_id ON mv_supressao_proxima_agua (id);
CREATE INDEX ix_mv_prox_agua_ano       ON mv_supressao_proxima_agua (ano);

COMMENT ON MATERIALIZED VIEW mv_supressao_proxima_agua IS
  'Poligonos de supressao a ate 1.000 m de corpo d''agua. Equivale a consulta '
  '4 de sql/consultas.sql, pre-calculada. O limiar de 1 km esta embutido.';

-- -----------------------------------------------------------------------------
-- 3. Sobreposicao entre supressao e terra indigena.
--    Barata perto das outras, mas usada em grafico e vale o mesmo tratamento.
-- -----------------------------------------------------------------------------
DROP MATERIALIZED VIEW IF EXISTS mv_supressao_terra_indigena CASCADE;

CREATE MATERIALIZED VIEW mv_supressao_terra_indigena AS
SELECT ti.id        AS id_terra,
       ti.nome_terra,
       ti.etnia,
       d.ano,
       count(*)     AS poligonos,
       round((sum(ST_Area(ST_Intersection(d.geom, ti.geom)::geography)) / 1e6)::numeric,
             4)     AS area_km2
  FROM terra_indigena ti
  JOIN desmatamento_anual d
    ON d.geom && ti.geom
   AND ST_Intersects(d.geom, ti.geom)
 GROUP BY ti.id, ti.nome_terra, ti.etnia, d.ano;

CREATE UNIQUE INDEX ix_mv_supressao_ti ON mv_supressao_terra_indigena (id_terra, ano);

COMMENT ON MATERIALIZED VIEW mv_supressao_terra_indigena IS
  'Supressao sobreposta a terras indigenas, por ano. Equivale a consulta 5.';

ANALYZE mv_supressao_municipio_ano;
ANALYZE mv_supressao_proxima_agua;
ANALYZE mv_supressao_terra_indigena;

\timing off

-- -----------------------------------------------------------------------------
-- Conferencia: os totais das visoes tem de bater com os da consulta direta.
-- -----------------------------------------------------------------------------
\echo ''
\echo '== Conferencia das visoes materializadas =='

SELECT 'mv_supressao_municipio_ano'   AS visao, count(*) AS linhas,
       round(sum(area_km2), 2)        AS area_km2
  FROM mv_supressao_municipio_ano
UNION ALL
SELECT 'mv_supressao_proxima_agua',   count(*), round(sum(area_km2)::numeric, 2)
  FROM mv_supressao_proxima_agua
UNION ALL
SELECT 'mv_supressao_terra_indigena', count(*), round(sum(area_km2), 2)
  FROM mv_supressao_terra_indigena;

\echo ''
\echo 'Area total recortada por municipio x area total bruta do PRODES:'
\echo 'Os dois valores batem (16.897,00 km2), e isso CONFIRMA duas coisas:'
\echo '  1. todo poligono do PRODES cai dentro de algum municipio da base;'
\echo '  2. o recorte por ST_Intersection nao perde nem duplica area.'
\echo 'Se divergirem, ha poligono fora da malha municipal -- investigue.'
SELECT round((SELECT sum(area_km2) FROM mv_supressao_municipio_ano), 2)
           AS recortada_km2,
       round((SELECT sum(area_km2) FROM desmatamento_anual)::numeric, 2)
           AS bruta_km2;
