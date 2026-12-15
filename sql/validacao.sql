-- =============================================================================
-- CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
-- Validacao da base carregada. Cada consulta corresponde a um item do
-- "Checklist antes de enviar" do enunciado (p.3).
--
-- Uso: psql -d <banco> -f sql/validacao.sql > docs/validacao.txt
-- =============================================================================

\echo '== 1. Versoes (para o README) =='
SELECT version() AS postgresql;
SELECT postgis_full_version() AS postgis;

\echo ''
\echo '== 2. Tabelas espaciais, tipo geometrico e SRID =='
\echo '   Esperado: >= 3 tabelas espaciais, >= 2 tipos distintos, SRID 4674 em todas.'
SELECT f_table_name AS tabela,
       type         AS tipo_geometrico,
       srid
  FROM geometry_columns
 WHERE f_table_schema = 'public'
 ORDER BY f_table_name;

SELECT count(*)              AS tabelas_espaciais,
       count(DISTINCT type)  AS tipos_geometricos_distintos,
       count(DISTINCT srid)  AS srids_distintos
  FROM geometry_columns
 WHERE f_table_schema = 'public';

\echo ''
\echo '== 3. Volume por tabela e total (minimo exigido: 500 feicoes) =='
SELECT 'estado'              AS tabela, count(*) FROM estado
UNION ALL SELECT 'municipio',           count(*) FROM municipio
UNION ALL SELECT 'limite_bioma',        count(*) FROM limite_bioma
UNION ALL SELECT 'unidade_conservacao', count(*) FROM unidade_conservacao
UNION ALL SELECT 'terra_indigena',      count(*) FROM terra_indigena
UNION ALL SELECT 'desmatamento_anual',  count(*) FROM desmatamento_anual
UNION ALL SELECT 'hidrografia',         count(*) FROM hidrografia
UNION ALL SELECT 'foco_calor',          count(*) FROM foco_calor
 ORDER BY 2 DESC;

SELECT (SELECT count(*) FROM estado)
     + (SELECT count(*) FROM municipio)
     + (SELECT count(*) FROM limite_bioma)
     + (SELECT count(*) FROM unidade_conservacao)
     + (SELECT count(*) FROM terra_indigena)
     + (SELECT count(*) FROM desmatamento_anual)
     + (SELECT count(*) FROM hidrografia)
     + (SELECT count(*) FROM foco_calor) AS total_feicoes;

\echo ''
\echo '== 4. Validade das geometrias =='
\echo '   Esperado: invalidas = 0, vazias = 0, nulas = 0, srids = 1 em TODAS.'
WITH checagem AS (
    SELECT 'estado' AS tabela, geom FROM estado
    UNION ALL SELECT 'municipio',           geom FROM municipio
    UNION ALL SELECT 'limite_bioma',        geom FROM limite_bioma
    UNION ALL SELECT 'unidade_conservacao', geom FROM unidade_conservacao
    UNION ALL SELECT 'terra_indigena',      geom FROM terra_indigena
    UNION ALL SELECT 'desmatamento_anual',  geom FROM desmatamento_anual
    UNION ALL SELECT 'hidrografia',         geom FROM hidrografia
    UNION ALL SELECT 'foco_calor',          geom FROM foco_calor
)
SELECT tabela,
       count(*)                                          AS registros,
       count(*) FILTER (WHERE geom IS NULL)              AS nulas,
       count(*) FILTER (WHERE NOT ST_IsValid(geom))      AS invalidas,
       count(*) FILTER (WHERE ST_IsEmpty(geom))          AS vazias,
       count(DISTINCT ST_SRID(geom))                     AS srids
  FROM checagem
 GROUP BY tabela
 ORDER BY tabela;

\echo ''
\echo '== 5. Integridade referencial (deve retornar 0 linhas) =='
SELECT 'foco_calor -> municipio' AS fk, count(*) AS orfaos
  FROM foco_calor f
  LEFT JOIN municipio m ON m.geocodigo = f.cod_municipio
 WHERE m.geocodigo IS NULL
HAVING count(*) > 0
UNION ALL
SELECT 'municipio -> estado', count(*)
  FROM municipio mu
  LEFT JOIN estado e ON e.sigla = mu.sigla_uf
 WHERE e.sigla IS NULL
HAVING count(*) > 0
UNION ALL
SELECT 'desmatamento -> classe_ocupacao', count(*)
  FROM desmatamento_anual d
  LEFT JOIN classe_ocupacao c ON c.codigo = d.classe_principal
 WHERE c.codigo IS NULL
HAVING count(*) > 0;

\echo ''
\echo '== 6. Nomes fora do padrao snake_case (deve retornar 0 linhas) =='
SELECT table_name, column_name
  FROM information_schema.columns
 WHERE table_schema = 'public'
   AND column_name ~ '[^a-z0-9_]'
 ORDER BY 1, 2;

SELECT table_name
  FROM information_schema.tables
 WHERE table_schema = 'public'
   AND table_type = 'BASE TABLE'
   AND table_name ~ '[^a-z0-9_]'
 ORDER BY 1;

\echo ''
\echo '== 7. Codificacao do servidor (esperado: UTF8) =='
SHOW server_encoding;

\echo ''
\echo '== 8. Indices espaciais GiST (um por tabela espacial) =='
SELECT tablename AS tabela, indexname AS indice
  FROM pg_indexes
 WHERE schemaname = 'public'
   AND indexdef ILIKE '%USING gist%'
 ORDER BY tablename;

\echo ''
\echo '== 9. Cobertura temporal efetiva =='
SELECT min(ano) AS primeiro_ano, max(ano) AS ultimo_ano, count(DISTINCT ano) AS anos
  FROM desmatamento_anual;

SELECT min(data_hora_gmt) AS primeiro_foco,
       max(data_hora_gmt) AS ultimo_foco
  FROM foco_calor;

\echo ''
\echo '== 10. Divergencia entre municipio derivado e o declarado na origem =='
\echo '    (documentar o numero em DICIONARIO.md, secao B.5)'
SELECT count(*) FILTER (WHERE cod_municipio_src IS DISTINCT FROM cod_municipio)
         AS focos_com_municipio_divergente,
       count(*) AS total_focos
  FROM foco_calor;
