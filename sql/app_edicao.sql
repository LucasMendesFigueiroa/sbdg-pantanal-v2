-- =============================================================================
-- CSI803 - Projeto Pratico: suporte a entrada de dados pela aplicacao.
--
-- A aplicacao permite registrar pontos (foco_calor) e areas (desmatamento_anual,
-- unidade_conservacao, terra_indigena e hidrografia) diretamente pelo mapa.
-- Esses registros NAO sao do INPE, e misturar os dois corromperia qualquer
-- leitura oficial da base -- tanto na tela quanto nas estatisticas.
-- A coluna origem_registro os separa em todas as tabelas editaveis.
--
-- Roda depois de carga.sql. E idempotente.
--
-- Uso: psql -d <banco> -f sql/app_edicao.sql
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Coluna origem_registro, CHECK e indice parcial nas 5 tabelas editaveis
-- -----------------------------------------------------------------------------
DO $$
DECLARE
    t text;
    ck text;
    ix text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'foco_calor',
        'desmatamento_anual',
        'unidade_conservacao',
        'terra_indigena',
        'hidrografia'
    ]
    LOOP
        EXECUTE format(
            'ALTER TABLE %I ADD COLUMN IF NOT EXISTS origem_registro varchar(10) NOT NULL DEFAULT ''INPE''',
            t
        );

        ck := CASE t
            WHEN 'foco_calor'          THEN 'ck_foco_origem_registro'
            WHEN 'desmatamento_anual'  THEN 'ck_desmatamento_origem_registro'
            WHEN 'unidade_conservacao' THEN 'ck_uc_origem_registro'
            WHEN 'terra_indigena'      THEN 'ck_ti_origem_registro'
            WHEN 'hidrografia'         THEN 'ck_hidrografia_origem_registro'
        END;

        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = ck) THEN
            EXECUTE format(
                'ALTER TABLE %I ADD CONSTRAINT %I CHECK (origem_registro IN (''INPE'', ''USUARIO''))',
                t, ck
            );
        END IF;

        EXECUTE format(
            'UPDATE %I SET origem_registro = ''INPE'' WHERE origem_registro IS NULL',
            t
        );

        ix := 'ix_' || t || '_origem';
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON %I (origem_registro) WHERE origem_registro = ''USUARIO''',
            ix, t
        );
    END LOOP;
END $$;

COMMENT ON COLUMN foco_calor.origem_registro IS
  'INPE = foco do Programa Queimadas (carga oficial); USUARIO = foco inserido '
  'pela aplicacao. Mantem separada a base oficial dos registros de demonstracao.';

COMMENT ON COLUMN desmatamento_anual.origem_registro IS
  'INPE = poligono oficial do PRODES; USUARIO = area inserida pela aplicacao.';

COMMENT ON COLUMN unidade_conservacao.origem_registro IS
  'INPE = unidade de conservacao oficial; USUARIO = area inserida pela aplicacao.';

COMMENT ON COLUMN terra_indigena.origem_registro IS
  'INPE = terra indigena oficial; USUARIO = area inserida pela aplicacao.';

COMMENT ON COLUMN hidrografia.origem_registro IS
  'INPE = corpo d''agua oficial do PRODES; USUARIO = area inserida pela aplicacao.';

-- -----------------------------------------------------------------------------
-- 2. Sequences para tabelas sem SERIAL (unidade_conservacao e terra_indigena)
--    Sincronizadas acima do maior identificador existente na carga oficial.
-- -----------------------------------------------------------------------------
CREATE SEQUENCE IF NOT EXISTS seq_unidade_conservacao_id;
SELECT setval(
    'seq_unidade_conservacao_id',
    GREATEST(COALESCE((SELECT max(id) FROM unidade_conservacao), 0), 1),
    true
);

CREATE SEQUENCE IF NOT EXISTS seq_terra_indigena_id;
SELECT setval(
    'seq_terra_indigena_id',
    GREATEST(COALESCE((SELECT max(id) FROM terra_indigena), 0), 1),
    true
);

CREATE SEQUENCE IF NOT EXISTS seq_terra_indigena_codigo;
SELECT setval(
    'seq_terra_indigena_codigo',
    GREATEST(COALESCE((SELECT max(codigo_terra) FROM terra_indigena), 0), 1),
    true
);

-- -----------------------------------------------------------------------------
-- 3. Conferencia
-- -----------------------------------------------------------------------------
SELECT 'foco_calor' AS tabela, origem_registro, count(*) AS registros
  FROM foco_calor GROUP BY 1, 2
UNION ALL
SELECT 'desmatamento_anual', origem_registro, count(*)
  FROM desmatamento_anual GROUP BY 1, 2
UNION ALL
SELECT 'unidade_conservacao', origem_registro, count(*)
  FROM unidade_conservacao GROUP BY 1, 2
UNION ALL
SELECT 'terra_indigena', origem_registro, count(*)
  FROM terra_indigena GROUP BY 1, 2
UNION ALL
SELECT 'hidrografia', origem_registro, count(*)
  FROM hidrografia GROUP BY 1, 2
ORDER BY 1, 2;
