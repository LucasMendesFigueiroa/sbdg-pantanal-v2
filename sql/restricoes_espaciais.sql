-- =============================================================================
-- CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
-- Restricoes de integridade espaciais R1, R4, R8 e RT
--
-- Implementa, para esta base, as restricoes definidas na aula 9 (Restricoes de
-- Integridade Espaciais). O mapa completo de quais restricoes se aplicam a cada
-- tabela esta em DICIONARIO.md, secao B.7.
--
-- POR QUE ESTE ARQUIVO E SEPARADO DO schema.sql
--   (a) nao altera o schema.sql, ja validado em banco limpo;
--   (b) um trigger por linha com consulta espacial sobre 72 mil poligonos
--       tornaria a carga inviavel. As restricoes protegem as alteracoes
--       POSTERIORES a carga; a carga em si e validada por sql/validacao.sql.
--
-- POR QUE FUNCOES E NAO ASSERTIONS
--   A aula 9 (slide 4) diz que as restricoes "podem ser definidas via triggers
--   e assertions". CREATE ASSERTION faz parte do padrao SQL mas NAO e
--   implementado pelo PostgreSQL. Restricoes que envolvem a tabela inteira
--   - como a cobertura total exigida por R1, R4 e R8 - portanto nao podem ser
--   declaradas, e viraram funcoes de verificacao. As restricoes verificaveis
--   linha a linha viraram triggers de fato.
--
-- Execucao: psql -d pantanal -f sql/restricoes_espaciais.sql
--           (DEPOIS de sql/carga.sql)
-- =============================================================================

-- =============================================================================
-- PARTE 1 - FUNCOES DE VERIFICACAO (substituem as assertions inexistentes)
-- Cada funcao devolve as violacoes encontradas; nenhuma linha = restricao OK.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- R1 (Preenchimento do Plano) + R4 (Subdivisao Planar) sobre municipio
--
-- R4: "Uma subdivisao planar e formada por poligonos que nao se interceptam,
--      nao se sobrepoem, e que cobrem todo o espaco de interesse."
-- R1: "Deve ser possivel determinar um unico valor para o geo-campo em
--      qualquer ponto da regiao de interesse."
--
-- As duas condicoes sao verificadas: (i) nenhum par se sobrepoe, o que garante
-- unicidade (R1); (ii) a uniao recobre o bioma, o que garante existencia (R1)
-- e a cobertura total (R4).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION verifica_r1_r4_municipio()
RETURNS TABLE (restricao text, violacao text, valor numeric)
LANGUAGE plpgsql AS $$
BEGIN
    -- (i) intersecao de interiores entre pares
    --
    -- ATENCAO: NAO se usa ST_Overlaps aqui. A aula 9 (slide 16) define
    --   "A sobrepoe B <=> dim A = dim B = dim(A ^ B) ^ (A ^ B <> A)
    --                                                ^ (A ^ B <> B)"
    -- As duas ultimas condicoes excluem justamente igualdade e contencao:
    -- ST_Overlaps e FALSO para geometrias identicas e para uma contida na
    -- outra. Um municipio duplicado ou contido em outro escaparia.
    --
    -- A condicao correta de R4 e "os poligonos nao se interceptam": o que nao
    -- pode haver e intersecao de INTERIORES. A mascara DE-9IM 'T********'
    -- testa exatamente dim(A interior ^ B interior) <> vazio, e e verdadeira
    -- tambem para contencao e igualdade. Municipios apenas adjacentes tem
    -- interiores disjuntos e nao sao acusados.
    RETURN QUERY
    SELECT 'R4'::text,
           ('interiores se interceptam: ' || a.nome || ' x ' || b.nome)::text,
           round((ST_Area(ST_Intersection(a.geom, b.geom)::geography))::numeric, 2)
      FROM municipio a
      JOIN municipio b
        ON a.geocodigo < b.geocodigo
       AND a.geom && b.geom
       AND ST_Relate(a.geom, b.geom, 'T********')
       AND ST_Area(ST_Intersection(a.geom, b.geom)::geography) > 1000.0;

    -- (ii) cobertura do bioma pela uniao dos municipios
    RETURN QUERY
    WITH u AS (SELECT ST_Union(geom) AS g FROM municipio),
         b AS (SELECT geom AS g FROM limite_bioma)
    SELECT 'R1/R4'::text,
           'area do bioma nao coberta pelos municipios (m2)'::text,
           round((ST_Area(ST_Difference((SELECT g FROM b),
                                        (SELECT g FROM u))::geography))::numeric, 2)
     WHERE ST_Area(ST_Difference((SELECT g FROM b),
                                 (SELECT g FROM u))::geography) > 1000.0;
    -- Tolerancia de 1.000 m2: as camadas vem de fontes com generalizacao
    -- ligeiramente diferente e produzem slivers na fronteira. O valor medido
    -- nesta base e 837 m2 - abaixo da tolerancia. Ver DICIONARIO.md, B.7.5.
END;
$$;

COMMENT ON FUNCTION verifica_r1_r4_municipio() IS
  'Verifica R1 (preenchimento do plano) e R4 (subdivisao planar) sobre a '
  'camada municipio. Nenhuma linha devolvida = restricoes satisfeitas.';

-- -----------------------------------------------------------------------------
-- R8 (Agregacao Espacial): municipio compoe limite_bioma
--
-- "Cada parte deve estar inteiramente contida no todo, e o todo deve ser
--  inteiramente coberto pelas partes."
-- Formalmente, 3 condicoes: (1) Pi INTERSECT W = Pi; (2) W INTERSECT (uniao Pi)
-- = W; (3) (Pi toca Pj) OU (Pi disjunto Pj) para todo i <> j.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION verifica_r8_agregacao()
RETURNS TABLE (condicao text, violacao text, valor numeric)
LANGUAGE plpgsql AS $$
BEGIN
    -- (1) cada parte inteiramente contida no todo
    RETURN QUERY
    SELECT 'R8(1) parte contida no todo'::text,
           ('municipio fora do bioma: ' || m.nome)::text,
           round((ST_Area(ST_Difference(m.geom, b.geom)::geography))::numeric, 2)
      FROM municipio m, limite_bioma b
     WHERE ST_Area(ST_Difference(m.geom, b.geom)::geography) > 1000.0;

    -- (2) o todo inteiramente coberto pelas partes
    RETURN QUERY
    WITH u AS (SELECT ST_Union(geom) AS g FROM municipio),
         b AS (SELECT geom AS g FROM limite_bioma)
    SELECT 'R8(2) todo coberto pelas partes'::text,
           'area do bioma sem municipio (m2)'::text,
           round((ST_Area(ST_Difference((SELECT g FROM b),
                                        (SELECT g FROM u))::geography))::numeric, 2)
     WHERE ST_Area(ST_Difference((SELECT g FROM b),
                                 (SELECT g FROM u))::geography) > 1000.0;

    -- (3) partes tocam-se ou sao disjuntas, nunca partilham interior
    --     Mesma observacao sobre ST_Overlaps da funcao anterior.
    RETURN QUERY
    SELECT 'R8(3) partes tocam ou disjuntas'::text,
           ('interiores se interceptam: ' || a.nome || ' x ' || b.nome)::text,
           round((ST_Area(ST_Intersection(a.geom, b.geom)::geography))::numeric, 2)
      FROM municipio a
      JOIN municipio b
        ON a.geocodigo < b.geocodigo
       AND a.geom && b.geom
       AND ST_Relate(a.geom, b.geom, 'T********')
       AND ST_Area(ST_Intersection(a.geom, b.geom)::geography) > 1000.0;
END;
$$;

COMMENT ON FUNCTION verifica_r8_agregacao() IS
  'Verifica as 3 condicoes de R8 (agregacao espacial) entre municipio e '
  'limite_bioma. Nenhuma linha devolvida = restricao satisfeita.';

-- -----------------------------------------------------------------------------
-- RT (Topologicas): relacionamentos espaciais declarados em B.3 do dicionario
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION verifica_rt()
RETURNS TABLE (relacionamento text, violacoes bigint)
LANGUAGE sql AS $$
    SELECT 'RT: foco_calor WITHIN municipio (FK derivada)'::text,
           count(*)
      FROM foco_calor f
      JOIN municipio m ON m.geocodigo = f.cod_municipio
     WHERE NOT ST_Within(f.geom, m.geom)
    UNION ALL
    SELECT 'RT: foco_calor WITHIN limite_bioma'::text,
           count(*)
      FROM foco_calor f, limite_bioma b
     WHERE NOT ST_Intersects(f.geom, b.geom)
    UNION ALL
    SELECT 'RT: desmatamento_anual INTERSECTS limite_bioma'::text,
           count(*)
      FROM desmatamento_anual d, limite_bioma b
     WHERE NOT ST_Intersects(d.geom, b.geom)
    UNION ALL
    SELECT 'RT: hidrografia INTERSECTS limite_bioma'::text,
           count(*)
      FROM hidrografia h, limite_bioma b
     WHERE NOT ST_Intersects(h.geom, b.geom)
    UNION ALL
    SELECT 'RT: unidade_conservacao INTERSECTS limite_bioma'::text,
           count(*)
      FROM unidade_conservacao uc, limite_bioma b
     WHERE NOT ST_Intersects(uc.geom, b.geom)
    UNION ALL
    SELECT 'RT: terra_indigena INTERSECTS limite_bioma'::text,
           count(*)
      FROM terra_indigena ti, limite_bioma b
     WHERE NOT ST_Intersects(ti.geom, b.geom);
$$;

COMMENT ON FUNCTION verifica_rt() IS
  'Verifica as restricoes topologicas (RT) derivadas dos relacionamentos '
  'espaciais declarados em DICIONARIO.md, secao B.3.';

-- -----------------------------------------------------------------------------
-- R10 / R11 (poligonos simples e regioes poligonais)
--
-- Ja garantidas pelo CHECK (ST_IsValid(geom)) do schema.sql: no PostGIS,
-- ST_IsValid reprova auto-intersecao (R9/R10) e anel mal aninhado (R11).
-- Esta funcao existe para TORNAR A VERIFICACAO EXPLICITA no relatorio, usando
-- tambem ST_IsSimple, que corresponde a condicao de "poligonal simples, sem
-- auto intersecoes" das restricoes R9 e R10 (aula 9, slides 22 e 23).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION verifica_r10_r11()
RETURNS TABLE (tabela text, registros bigint, invalidas bigint, nao_simples bigint)
LANGUAGE sql AS $$
    SELECT t.tabela, count(*),
           count(*) FILTER (WHERE NOT ST_IsValid(t.geom)),
           count(*) FILTER (WHERE NOT ST_IsSimple(t.geom))
      FROM (
            SELECT 'estado'              AS tabela, geom FROM estado
  UNION ALL SELECT 'municipio',                     geom FROM municipio
  UNION ALL SELECT 'limite_bioma',                  geom FROM limite_bioma
  UNION ALL SELECT 'unidade_conservacao',           geom FROM unidade_conservacao
  UNION ALL SELECT 'terra_indigena',                geom FROM terra_indigena
  UNION ALL SELECT 'desmatamento_anual',            geom FROM desmatamento_anual
  UNION ALL SELECT 'hidrografia',                   geom FROM hidrografia
           ) t
     GROUP BY t.tabela
     ORDER BY t.tabela;
$$;

COMMENT ON FUNCTION verifica_r10_r11() IS
  'Torna explicita a verificacao de R10 (poligonos simples) e R11 (regioes '
  'poligonais), ja garantidas pelo CHECK (ST_IsValid(geom)) do schema.';

-- -----------------------------------------------------------------------------
-- Leitura da matriz DE-9IM entre municipio e limite do bioma
--
-- A aula 9 (Topologia) define a matriz de 9 intersecoes dimensionalmente
-- estendida e da, nos slides 39 a 45, a mascara de cada relacionamento.
-- Esta funcao le a matriz REAL dos dados e confere contra duas mascaras:
--   Within  = T*F**F***   (slide 38)
--   Touches = FT*******   (slide 41)
--
-- Serve para evidenciar o ponto documentado em DICIONARIO.md, B.7.6: os
-- predicados topologicos sao exatos e binarios, sem tolerancia metrica.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION verifica_de9im_municipio()
RETURNS TABLE (municipio text, de9im text, casa_within boolean,
               casa_touches boolean, area_fora_m2 numeric)
LANGUAGE sql AS $$
    SELECT m.nome::text,
           ST_Relate(m.geom, b.geom)::text,
           ST_Relate(m.geom, b.geom, 'T*F**F***'),
           ST_Relate(m.geom, b.geom, 'FT*******'),
           round((ST_Area(ST_Difference(m.geom, b.geom)::geography))::numeric, 4)
      FROM municipio m, limite_bioma b
     ORDER BY 5 DESC, 1;
$$;

COMMENT ON FUNCTION verifica_de9im_municipio() IS
  'Le a matriz DE-9IM municipio x limite_bioma e confere contra as mascaras '
  'de Within e Touches. Evidencia a diferenca entre predicado topologico '
  'exato e tolerancia metrica (DICIONARIO.md, B.7.6).';

-- -----------------------------------------------------------------------------
-- Excecao conhecida a R4 em desmatamento_anual
--
-- Poligonos de supressao do MESMO ano nao deveriam partilhar interior: um
-- "incremento anual" e, por definicao, uma particao. A origem tem 20 pares que
-- violam isso, todos com area de intersecao desprezivel. Esta funcao os lista.
-- Nao ha trigger correspondente: ele rejeitaria dados legitimos do INPE.
-- Ver DICIONARIO.md, B.7.9.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION verifica_r4_desmatamento()
RETURNS TABLE (ano smallint, pares bigint, area_sobreposta_m2 numeric)
LANGUAGE sql AS $$
    SELECT a.ano, count(*),
           round(sum(ST_Area(ST_Intersection(a.geom, b.geom)::geography))::numeric, 2)
      FROM desmatamento_anual a
      JOIN desmatamento_anual b
        ON a.id < b.id
       AND a.ano = b.ano
       AND a.geom && b.geom
       AND ST_Relate(a.geom, b.geom, 'T********')
     GROUP BY a.ano
     ORDER BY a.ano;
$$;

COMMENT ON FUNCTION verifica_r4_desmatamento() IS
  'Lista os pares de poligonos de supressao do mesmo ano que partilham '
  'interior - excecao documentada a R4 (DICIONARIO.md, B.7.9).';

-- =============================================================================
-- PARTE 2 - TRIGGERS (restricoes verificaveis linha a linha)
-- Protegem INSERT e UPDATE posteriores a carga.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- R4: nenhum municipio pode se sobrepor a outro
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_municipio_r4()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_conflito text;
BEGIN
    -- Mascara DE-9IM 'T********': os INTERIORES se interceptam.
    -- Nao se usa ST_Overlaps: ele e falso para geometrias identicas e para
    -- contencao, deixando passar municipio duplicado. Ver comentario completo
    -- em verifica_r1_r4_municipio() e DICIONARIO.md, B.7.8.
    SELECT m.nome INTO v_conflito
      FROM municipio m
     WHERE m.geocodigo <> NEW.geocodigo
       AND m.geom && NEW.geom
       AND ST_Relate(m.geom, NEW.geom, 'T********')
       AND ST_Area(ST_Intersection(m.geom, NEW.geom)::geography) > 1000.0
     LIMIT 1;

    IF v_conflito IS NOT NULL THEN
        RAISE EXCEPTION
            'R4 (subdivisao planar) violada: o interior do municipio % '
            'intercepta o de %',
            NEW.nome, v_conflito
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_municipio_r4 ON municipio;
CREATE TRIGGER trg_municipio_r4
    BEFORE INSERT OR UPDATE OF geom ON municipio
    FOR EACH ROW EXECUTE FUNCTION trgf_municipio_r4();

-- -----------------------------------------------------------------------------
-- R8: todo municipio deve estar contido no limite do bioma
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_municipio_r8()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_fora double precision;
BEGIN
    SELECT ST_Area(ST_Difference(NEW.geom, b.geom)::geography)
      INTO v_fora
      FROM limite_bioma b
     LIMIT 1;

    IF v_fora IS NOT NULL AND v_fora > 1000.0 THEN
        RAISE EXCEPTION
            'R8 (agregacao espacial) violada: % tem % m2 fora do limite do bioma',
            NEW.nome, round(v_fora::numeric, 2)
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_municipio_r8 ON municipio;
CREATE TRIGGER trg_municipio_r8
    BEFORE INSERT OR UPDATE OF geom ON municipio
    FOR EACH ROW EXECUTE FUNCTION trgf_municipio_r8();

-- -----------------------------------------------------------------------------
-- RT: todo foco de calor deve cair dentro de um municipio da base, e o
--     municipio encontrado deve ser o declarado na coluna cod_municipio
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_foco_rt()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_mun char(7);
BEGIN
    SELECT m.geocodigo INTO v_mun
      FROM municipio m
     WHERE m.geom && NEW.geom
       AND ST_Within(NEW.geom, m.geom)
     LIMIT 1;

    IF v_mun IS NULL THEN
        RAISE EXCEPTION
            'RT violada: o foco % nao esta dentro de nenhum municipio do bioma',
            NEW.id_foco
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;

    IF v_mun <> NEW.cod_municipio THEN
        RAISE EXCEPTION
            'RT violada: o foco % esta em % mas declara cod_municipio = %',
            NEW.id_foco, v_mun, NEW.cod_municipio
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_foco_rt ON foco_calor;
CREATE TRIGGER trg_foco_rt
    BEFORE INSERT OR UPDATE OF geom, cod_municipio ON foco_calor
    FOR EACH ROW EXECUTE FUNCTION trgf_foco_rt();

-- -----------------------------------------------------------------------------
-- RT: todo poligono de supressao deve intersectar o limite do bioma
--
-- Usa INTERSECTS, e nao WITHIN: um poligono de supressao pode legitimamente
-- cruzar a fronteira do bioma, ja que o PRODES mapeia por cena de satelite e
-- nao por limite politico-administrativo.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_desmatamento_rt()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_ok boolean;
BEGIN
    SELECT ST_Intersects(NEW.geom, b.geom) INTO v_ok
      FROM limite_bioma b
     LIMIT 1;

    IF v_ok IS NOT TRUE THEN
        RAISE EXCEPTION
            'RT violada: o poligono % nao intersecta o limite do bioma Pantanal',
            NEW.uuid
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_desmatamento_rt ON desmatamento_anual;
CREATE TRIGGER trg_desmatamento_rt
    BEFORE INSERT OR UPDATE OF geom ON desmatamento_anual
    FOR EACH ROW EXECUTE FUNCTION trgf_desmatamento_rt();

-- -----------------------------------------------------------------------------
-- RT: todo corpo d'agua (hidrografia) deve intersectar o limite do bioma
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_hidrografia_rt()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_ok boolean;
BEGIN
    SELECT ST_Intersects(NEW.geom, b.geom) INTO v_ok
      FROM limite_bioma b
     LIMIT 1;

    IF v_ok IS NOT TRUE THEN
        RAISE EXCEPTION
            'RT violada: o corpo d''agua % nao intersecta o limite do bioma Pantanal',
            NEW.uuid
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_hidrografia_rt ON hidrografia;
CREATE TRIGGER trg_hidrografia_rt
    BEFORE INSERT OR UPDATE OF geom ON hidrografia
    FOR EACH ROW EXECUTE FUNCTION trgf_hidrografia_rt();

-- -----------------------------------------------------------------------------
-- RT: toda unidade de conservacao deve intersectar o limite do bioma
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_uc_rt()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_ok boolean;
BEGIN
    SELECT ST_Intersects(NEW.geom, b.geom) INTO v_ok
      FROM limite_bioma b
     LIMIT 1;

    IF v_ok IS NOT TRUE THEN
        RAISE EXCEPTION
            'RT violada: a unidade de conservacao % nao intersecta o limite do bioma Pantanal',
            NEW.nome
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_uc_rt ON unidade_conservacao;
CREATE TRIGGER trg_uc_rt
    BEFORE INSERT OR UPDATE OF geom ON unidade_conservacao
    FOR EACH ROW EXECUTE FUNCTION trgf_uc_rt();

-- -----------------------------------------------------------------------------
-- RT: toda terra indigena deve intersectar o limite do bioma
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trgf_ti_rt()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_ok boolean;
BEGIN
    SELECT ST_Intersects(NEW.geom, b.geom) INTO v_ok
      FROM limite_bioma b
     LIMIT 1;

    IF v_ok IS NOT TRUE THEN
        RAISE EXCEPTION
            'RT violada: a terra indigena % nao intersecta o limite do bioma Pantanal',
            NEW.nome_terra
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_ti_rt ON terra_indigena;
CREATE TRIGGER trg_ti_rt
    BEFORE INSERT OR UPDATE OF geom ON terra_indigena
    FOR EACH ROW EXECUTE FUNCTION trgf_ti_rt();

-- =============================================================================
-- PARTE 3 - RELATORIO
-- =============================================================================
\echo ''
\echo '=== R1 / R4: preenchimento do plano e subdivisao planar ==='
\echo '    (nenhuma linha = restricao satisfeita)'
SELECT * FROM verifica_r1_r4_municipio();

\echo ''
\echo '=== R8: agregacao espacial municipio -> limite_bioma ==='
\echo '    (nenhuma linha = restricao satisfeita)'
SELECT * FROM verifica_r8_agregacao();

\echo ''
\echo '=== RT: relacionamentos topologicos ==='
\echo '    (esperado: 0 violacoes em todas as linhas)'
SELECT * FROM verifica_rt();

\echo ''
\echo '=== R10 / R11: poligonos simples e regioes poligonais ==='
\echo '    (esperado: invalidas = 0 e nao_simples = 0)'
SELECT * FROM verifica_r10_r11();

\echo ''
\echo '=== Matriz DE-9IM municipio x bioma (10 maiores sobras) ==='
\echo '    Ver B.7.6: Within e falso apesar de sobras de fracoes de m2'
SELECT * FROM verifica_de9im_municipio() LIMIT 10;

\echo ''
\echo '=== Excecao a R4: supressao do mesmo ano partilhando interior ==='
\echo '    Ver B.7.9: slivers de vetorizacao, nao dupla contagem'
SELECT * FROM verifica_r4_desmatamento();

\echo ''
\echo '=== Triggers instalados ==='
SELECT c.relname AS tabela, t.tgname AS trigger
  FROM pg_trigger t
  JOIN pg_class c ON c.oid = t.tgrelid
 WHERE NOT t.tgisinternal
   AND c.relnamespace = 'public'::regnamespace
 ORDER BY 1, 2;
