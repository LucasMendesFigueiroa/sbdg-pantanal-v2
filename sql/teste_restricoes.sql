-- Teste negativo dos triggers de integridade espacial.
-- Cada bloco tenta inserir um dado que VIOLA a restricao e espera um ERRO.
-- Tudo dentro de transacoes revertidas: o banco nao e alterado.

\set ON_ERROR_STOP off
\echo ''
\echo '############ TESTES NEGATIVOS DOS TRIGGERS ############'
\echo 'T1 a T8 DEVEM falhar: um INSERT bem-sucedido significa trigger quebrado.'
\echo 'T9 e T10 sao controles: esses DEVEM passar, provando que o trigger'
\echo 'recusa o dado errado sem bloquear o dado certo.'

\echo ''
\echo '--- T1: trg_foco_rt -- foco fora de qualquer municipio do bioma ---'
\echo '    (ponto em Brasilia, longe do Pantanal)'
BEGIN;
INSERT INTO foco_calor
  (id_foco, data_hora_gmt, satelite, cod_municipio, bioma, geom)
VALUES ('00000000-0000-0000-0000-000000000001', '2026-09-01 12:00:00',
        'GOES-19', '5003207', 'Pantanal',
        ST_SetSRID(ST_Point(-47.88, -15.79), 4674));
ROLLBACK;

\echo ''
\echo '--- T2: trg_foco_rt -- foco dentro do bioma mas com cod_municipio errado ---'
\echo '    (ponto em Corumba declarando ser de Caceres)'
BEGIN;
INSERT INTO foco_calor
  (id_foco, data_hora_gmt, satelite, cod_municipio, bioma, geom)
SELECT '00000000-0000-0000-0000-000000000002', '2026-09-01 12:00:00',
       'GOES-19', '5102504', 'Pantanal', ST_PointOnSurface(m.geom)
  FROM municipio m WHERE m.nome = 'Corumbá';
ROLLBACK;

\echo ''
\echo '--- T3: trg_desmatamento_rt -- poligono fora do limite do bioma ---'
BEGIN;
INSERT INTO desmatamento_anual
  (uuid, classe_principal, classe, ano, area_km2, geom)
VALUES ('00000000-0000-0000-0000-000000000003', 'DESMATAMENTO', 'd2025',
        2025, 1.0,
        ST_Multi(ST_SetSRID(ST_MakeEnvelope(-47.9, -15.8, -47.8, -15.7), 4674)));
ROLLBACK;

\echo ''
\echo '--- T4: trg_municipio_r4 -- municipio sobreposto a outro ---'
\echo '    (duplica a geometria de Corumba com outro geocodigo)'
BEGIN;
INSERT INTO municipio (geocodigo, nome, sigla_uf, geom)
SELECT '9999999', 'MUNICIPIO FALSO', m.sigla_uf, m.geom
  FROM municipio m WHERE m.nome = 'Corumbá';
ROLLBACK;

\echo ''
\echo '--- T5: trg_municipio_r8 -- municipio fora do limite do bioma ---'
BEGIN;
INSERT INTO municipio (geocodigo, nome, sigla_uf, geom)
VALUES ('9999998', 'MUNICIPIO FORA', 'MS',
        ST_Multi(ST_SetSRID(ST_MakeEnvelope(-47.9, -15.8, -47.8, -15.7), 4674)));
ROLLBACK;

\echo ''
\echo '--- T6: trg_uc_rt -- unidade de conservacao fora do bioma ---'
\echo '    (retangulo em Brasilia; a UC precisa tocar o limite do Pantanal)'
BEGIN;
INSERT INTO unidade_conservacao (id, nome, categoria, grupo, esfera, geom)
VALUES (nextval('seq_unidade_conservacao_id'), 'UC FALSA', 'Parque',
        'Protecao Integral', 'Federal',
        ST_Multi(ST_SetSRID(ST_MakeEnvelope(-47.9, -15.8, -47.8, -15.7), 4674)));
ROLLBACK;

\echo ''
\echo '--- T7: trg_ti_rt -- terra indigena fora do bioma ---'
BEGIN;
INSERT INTO terra_indigena (id, codigo_terra, nome_terra, etnia, fase, geom)
VALUES (nextval('seq_terra_indigena_id'), nextval('seq_terra_indigena_codigo'),
        'TI FALSA', 'Teste', 'Declarada',
        ST_Multi(ST_SetSRID(ST_MakeEnvelope(-47.9, -15.8, -47.8, -15.7), 4674)));
ROLLBACK;

\echo ''
\echo '--- T8: trg_hidrografia_rt -- corpo d agua fora do bioma ---'
BEGIN;
INSERT INTO hidrografia (uuid, area_km2, geom)
VALUES ('00000000-0000-0000-0000-000000000008', 1.0,
        ST_Multi(ST_SetSRID(ST_MakeEnvelope(-47.9, -15.8, -47.8, -15.7), 4674)));
ROLLBACK;

\echo ''
\echo '--- T9: CONTROLE DE AREA -- UC DENTRO do bioma deve passar ---'
\echo '    (recorte do proprio poligono de Corumba, logo dentro do bioma)'
BEGIN;
INSERT INTO unidade_conservacao (id, nome, categoria, grupo, esfera, geom)
SELECT nextval('seq_unidade_conservacao_id'), 'UC VALIDA DE TESTE', 'Parque',
       'Protecao Integral', 'Federal',
       ST_Multi(ST_Buffer(ST_PointOnSurface(m.geom), 0.01))
  FROM municipio m WHERE m.nome = 'Corumbá';
\echo '    ^ se apareceu INSERT 0 1 acima, o controle de area passou'
ROLLBACK;

\echo ''
\echo '--- T10: CONTROLE -- insercao VALIDA deve passar ---'
\echo '    (foco no centro de Corumba, com o cod_municipio correto)'
BEGIN;
INSERT INTO foco_calor
  (id_foco, data_hora_gmt, satelite, cod_municipio, bioma, geom)
SELECT '00000000-0000-0000-0000-000000000006', '2026-09-01 12:00:00',
       'GOES-19', m.geocodigo, 'Pantanal', ST_PointOnSurface(m.geom)
  FROM municipio m WHERE m.nome = 'Corumbá';
\echo '    ^ se apareceu INSERT 0 1 acima, o controle passou'
ROLLBACK;

\echo ''
\echo '--- Estado final: nada foi alterado ---'
SELECT 'foco_calor' AS tabela, count(*) FROM foco_calor
UNION ALL SELECT 'municipio', count(*) FROM municipio
UNION ALL SELECT 'desmatamento_anual', count(*) FROM desmatamento_anual
UNION ALL SELECT 'unidade_conservacao', count(*) FROM unidade_conservacao
UNION ALL SELECT 'terra_indigena', count(*) FROM terra_indigena
UNION ALL SELECT 'hidrografia', count(*) FROM hidrografia;
