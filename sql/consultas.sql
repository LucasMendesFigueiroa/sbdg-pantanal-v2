-- =============================================================================
-- CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
-- Consultas espaciais de exemplo sobre a base do Pantanal.
--
-- Exercitam os operadores vistos na disciplina: ST_Intersects, ST_Within,
-- ST_DWithin, ST_Intersection, ST_Area e o uso de geography para medidas
-- metricas sobre dados em coordenadas geograficas.
--
-- Uso: psql -d <banco> -f sql/consultas.sql
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Area suprimida por ano no bioma inteiro.
--    Serie historica do PRODES: a leitura mais direta da base.
-- -----------------------------------------------------------------------------
\echo '== 1. Area suprimida por ano =='
SELECT ano,
       count(*)                         AS poligonos,
       round(sum(area_km2)::numeric, 2) AS area_km2
  FROM desmatamento_anual
 GROUP BY ano
 ORDER BY ano;

-- -----------------------------------------------------------------------------
-- 2. Area suprimida por municipio, usando relacao ESPACIAL (nao FK).
--    Um poligono pode cruzar divisas, entao a area e recortada por
--    ST_Intersection antes de somar - caso contrario haveria dupla contagem.
-- -----------------------------------------------------------------------------
\echo ''
\echo '== 2. Dez municipios com maior area suprimida (2004-2025) =='
SELECT m.nome,
       m.sigla_uf,
       count(*) AS poligonos,
       round(
         (sum(ST_Area(ST_Intersection(d.geom, m.geom)::geography)) / 1e6)::numeric,
         2
       ) AS area_suprimida_km2
  FROM municipio m
  JOIN desmatamento_anual d
    ON d.geom && m.geom          -- pre-filtro por indice GiST
   AND ST_Intersects(d.geom, m.geom)
 GROUP BY m.geocodigo, m.nome, m.sigla_uf
 ORDER BY area_suprimida_km2 DESC
 LIMIT 10;

-- -----------------------------------------------------------------------------
-- 3. Focos de calor dentro de unidades de conservacao.
--    ST_Within sobre a tabela de pontos - o 2o tipo geometrico da base.
-- -----------------------------------------------------------------------------
\echo ''
\echo '== 3. Focos de calor dentro de unidades de conservacao =='
SELECT uc.nome,
       uc.categoria,
       count(f.id_foco)                  AS focos,
       round(avg(f.risco_fogo)::numeric, 2) AS risco_fogo_medio,
       round(max(f.frp)::numeric, 1)        AS frp_maximo_mw
  FROM unidade_conservacao uc
  JOIN foco_calor f
    ON ST_Within(f.geom, uc.geom)
 GROUP BY uc.id, uc.nome, uc.categoria
 ORDER BY focos DESC;

-- -----------------------------------------------------------------------------
-- 4. Supressao recente a ate 1 km de um corpo de agua.
--    ST_DWithin sobre geography mede em METROS mesmo com dados em graus.
--    Proxy de pressao sobre areas de preservacao permanente ripariais.
-- -----------------------------------------------------------------------------
\echo ''
\echo '== 4. Supressao 2020-2025 a ate 1 km de corpo de agua =='
-- EXISTS garante que cada poligono entre no maximo uma vez, entao a soma
-- simples ja esta correta - nao se usa SUM(DISTINCT), que somaria valores de
-- area distintos e descartaria poligonos de mesma area.
SELECT d.ano,
       count(*)                         AS poligonos_proximos,
       round(sum(d.area_km2)::numeric, 2) AS area_km2
  FROM desmatamento_anual d
 WHERE d.ano BETWEEN 2020 AND 2025
   AND EXISTS (
         SELECT 1
           FROM hidrografia h
          -- DUAS ETAPAS, e a ordem importa muito.
          --
          -- O cast para geography desativa o indice GiST da coluna geometry,
          -- o que transformaria isto num cruzamento de 37k x 35k poligonos.
          -- Medido nesta base, so para o ano de 2025: 276 s com pre-filtro
          -- por caixa envolvente (&& + ST_Expand), 222 s so com geography,
          -- e 4,4 s com o ST_DWithin em graus abaixo - mesma resposta (349).
          --
          -- ST_DWithin sobre geometry usa o indice GiST E ja calcula distancia
          -- real (nao apenas caixa envolvente), por isso e muito mais seletivo.
          -- O limiar 0,0095 grau e um SUPERCONJUNTO seguro de 1.000 m nesta
          -- latitude: 1 km equivale a 0,00945 grau em longitude a 18 S e a
          -- 0,00899 grau em latitude. Nenhum candidato valido e perdido.
          -- A medida exata em metros vem depois, sobre geography.
          WHERE ST_DWithin(d.geom, h.geom, 0.0095)
            AND ST_DWithin(d.geom::geography, h.geom::geography, 1000)
       )
 GROUP BY d.ano
 ORDER BY d.ano;

-- -----------------------------------------------------------------------------
-- 5. Sobreposicao entre supressao e terras indigenas.
--    ST_Intersection + ST_Area para quantificar, nao apenas detectar.
-- -----------------------------------------------------------------------------
\echo ''
\echo '== 5. Supressao sobreposta a terras indigenas =='
SELECT ti.nome_terra,
       ti.etnia,
       count(*) AS poligonos,
       round(
         (sum(ST_Area(ST_Intersection(d.geom, ti.geom)::geography)) / 1e6)::numeric,
         3
       ) AS area_suprimida_km2
  FROM terra_indigena ti
  JOIN desmatamento_anual d
    ON ST_Intersects(d.geom, ti.geom)
 GROUP BY ti.id, ti.nome_terra, ti.etnia
 ORDER BY area_suprimida_km2 DESC;

-- -----------------------------------------------------------------------------
-- 6. Fogo sobre area suprimida no mesmo municipio e no mesmo ano.
--    Cruza as duas fontes do INPE: PRODES (poligono) e Queimadas (ponto).
-- -----------------------------------------------------------------------------
\echo ''
\echo '== 6. Supressao x focos de calor por municipio e ano =='
\echo '   Atencao: os focos cobrem apenas ago-out/2026; a supressao do mesmo'
\echo '   ano pode ainda nao estar publicada. Compare com cautela.'
WITH supressao AS (
    SELECT m.geocodigo, d.ano,
           round(sum(
             ST_Area(ST_Intersection(d.geom, m.geom)::geography) / 1e6
           )::numeric, 2) AS area_km2
      FROM municipio m
      JOIN desmatamento_anual d
        ON d.geom && m.geom
       AND ST_Intersects(d.geom, m.geom)
     GROUP BY m.geocodigo, d.ano
), fogo AS (
    SELECT cod_municipio AS geocodigo,
           extract(year FROM data_hora_gmt)::int AS ano,
           count(*) AS focos
      FROM foco_calor
     GROUP BY 1, 2
)
SELECT m.nome,
       m.sigla_uf,
       g.ano,
       s.area_km2 AS area_suprimida_km2,
       g.focos    AS focos_de_calor
  FROM fogo g
  JOIN municipio m ON m.geocodigo = g.geocodigo
  LEFT JOIN supressao s
         ON s.geocodigo = g.geocodigo AND s.ano = g.ano
 ORDER BY g.focos DESC, m.nome
 LIMIT 20;

-- -----------------------------------------------------------------------------
-- 7. Conferencia do recorte: tudo cai dentro do limite do bioma?
--    Util para demonstrar restricao de integridade espacial (aula 9).
-- -----------------------------------------------------------------------------
\echo ''
\echo '== 7. Feicoes fora do limite do bioma Pantanal =='
SELECT 'desmatamento_anual' AS tabela,
       count(*) AS fora_do_bioma
  FROM desmatamento_anual d, limite_bioma b
 WHERE NOT ST_Intersects(d.geom, b.geom)
UNION ALL
SELECT 'foco_calor',
       count(*)
  FROM foco_calor f, limite_bioma b
 WHERE NOT ST_Intersects(f.geom, b.geom);
