"""
Entrada de dados pela aplicacao: /api/focos (pontos) e /api/areas (poligonos).

O enunciado trata entrada de dados como opcional, mas aqui ela tem um papel
especifico: e o que torna VISIVEL a restricao de integridade espacial.

* Pontos (foco_calor): ao inserir clicando no mapa, o trigger trg_foco_rt
  verifica se o ponto cai dentro (ST_Within) de algum municipio do bioma e se
  o municipio declarado e o que de fato o contem.
* Areas (desmatamento_anual, unidade_conservacao, terra_indigena, hidrografia):
  ao desenhar um poligono no mapa, o banco calcula area_km2 e UF (quando
  aplicavel), valida ST_IsValid e os triggers trg_*_rt exigem que a geometria
  intersecte (ST_Intersects) o limite do bioma Pantanal.

Todos os registros criados aqui ficam marcados com origem_registro = 'USUARIO'
e nunca se misturam aos dados oficiais do INPE.
"""

from __future__ import annotations

import uuid

import psycopg
from flask import Blueprint, jsonify, request

from . import db

bp = Blueprint("edicao", __name__, url_prefix="/api/focos")
bp_areas = Blueprint("edicao_areas", __name__, url_prefix="/api/areas")

PONTO = f"ST_SetSRID(ST_Point(%s, %s), {db.SRID_SAIDA})"
GEOM_AREA = (
    f"ST_Multi(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), {db.SRID_SAIDA}), {db.SRID}))"
)

# Catalogo fechado das camadas poligonais editaveis. Nenhum nome de tabela
# vem do cliente: o cliente escolhe uma chave deste dicionario.
CAMADAS_AREA: dict[str, dict] = {
    "desmatamento_anual": {
        "tabela": "desmatamento_anual",
        "rotulo": "Supressão de vegetação",
        "chave_tipo": "uuid",
        "coluna_chave": "uuid",
        "trigger": "trg_desmatamento_rt",
    },
    "unidade_conservacao": {
        "tabela": "unidade_conservacao",
        "rotulo": "Unidade de conservação",
        "chave_tipo": "int",
        "coluna_chave": "id",
        "trigger": "trg_uc_rt",
    },
    "terra_indigena": {
        "tabela": "terra_indigena",
        "rotulo": "Terra indígena",
        "chave_tipo": "int",
        "coluna_chave": "id",
        "trigger": "trg_ti_rt",
    },
    "hidrografia": {
        "tabela": "hidrografia",
        "rotulo": "Corpo d'água (Hidrografia)",
        "chave_tipo": "uuid",
        "coluna_chave": "uuid",
        "trigger": "trg_hidrografia_rt",
    },
}


# -----------------------------------------------------------------------------
# Helpers de validacao de entrada (sem calculo geometrico)
# -----------------------------------------------------------------------------
def _numero(corpo: dict, chave: str) -> float | None:
    v = corpo.get(chave)
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _inteiro(corpo: dict, chave: str) -> int | None:
    v = corpo.get(chave)
    if v in (None, ""):
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _texto(corpo: dict, chave: str, limite: int) -> str | None:
    v = corpo.get(chave)
    if v is None:
        return None
    s = str(v).strip()
    return s[:limite] if s else None


def _limpa(erro: Exception) -> str:
    """Primeira linha da mensagem do servidor, sem o rastro de CONTEXTO."""
    texto = str(erro).strip()
    return texto.splitlines()[0] if texto else "erro desconhecido"


# =============================================================================
# PONTOS: /api/focos
# =============================================================================
@bp.get("/meus")
def meus_focos():
    """Os focos inseridos pela aplicacao, para listar e permitir remover."""
    colecao = db.geojson(
        """
        SELECT f.id_foco, f.data_hora_gmt, f.satelite, f.cod_municipio,
               f.risco_fogo, f.frp, f.dias_sem_chuva, f.precipitacao_mm,
               f.origem_registro,
               ST_Transform(f.geom, %s) AS geom
          FROM foco_calor f
         WHERE f.origem_registro = 'USUARIO'
         ORDER BY f.data_hora_gmt DESC
        """,
        (db.SRID_SAIDA,),
    )
    return jsonify(colecao)


@bp.get("/satelites")
def satelites():
    """Dominio de satelites, para o formulario nao inventar um codigo."""
    programa = (request.args.get("programa") or "").strip().upper()
    if programa in ("QUEIMADAS", "PRODES"):
        return jsonify(db.linhas(
            "SELECT codigo, nome, programa FROM satelite "
            " WHERE programa IN (%s, 'AMBOS') ORDER BY codigo",
            (programa,),
        ))
    return jsonify(db.linhas(
        "SELECT codigo, nome, programa FROM satelite ORDER BY programa DESC, codigo"
    ))


@bp.post("/")
def cria_foco():
    """
    Insere um foco de calor.

    O municipio NAO vem do cliente: e derivado no banco por ST_Within, que e
    exatamente o que o trigger confere depois. Se o ponto cair fora do bioma,
    a derivacao resulta em NULL e o trigger recusa com mensagem propria --
    comportamento desejado, nao falha da aplicacao.

    `cod_municipio_forcado` existe so para a demonstracao: permite declarar um
    municipio errado de proposito e ver a restricao reagir.
    """
    corpo = request.get_json(silent=True) or {}

    try:
        lon = float(corpo["lon"])
        lat = float(corpo["lat"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"erro": "informe 'lon' e 'lat' numericos"}), 400

    data_hora = corpo.get("data_hora_gmt")
    if not data_hora:
        return jsonify({"erro": "informe 'data_hora_gmt' (ex.: 2026-10-15T13:30)"}), 400

    satelite = corpo.get("satelite")
    if not satelite:
        return jsonify({"erro": "informe 'satelite'"}), 400

    forcado = corpo.get("cod_municipio_forcado") or None
    id_foco = str(uuid.uuid4())

    # O municipio sai de ST_Within, salvo quando a demonstracao pede o erro.
    if forcado:
        expr_municipio = "%s"
        param_municipio = [forcado[:7]]
    else:
        expr_municipio = f"""(
            SELECT m.geocodigo
              FROM municipio m
             WHERE m.geom && ST_Transform({PONTO}, {db.SRID})
               AND ST_Within(ST_Transform({PONTO}, {db.SRID}), m.geom)
             LIMIT 1
        )"""
        param_municipio = [lon, lat, lon, lat]

    dias = _numero(corpo, "dias_sem_chuva")
    comando = f"""
        INSERT INTO foco_calor (
            id_foco, data_hora_gmt, satelite, cod_municipio, bioma,
            dias_sem_chuva, precipitacao_mm, risco_fogo, frp,
            origem_registro, geom
        )
        VALUES (
            %s, %s::timestamp, %s, {expr_municipio}, 'Pantanal',
            %s, %s, %s, %s,
            'USUARIO', ST_Transform({PONTO}, {db.SRID})
        )
        RETURNING id_foco, cod_municipio, data_hora_gmt, satelite,
                  risco_fogo, frp, origem_registro
    """
    parametros = (
        [id_foco, data_hora, satelite]
        + param_municipio
        + [
            int(dias) if dias is not None else None,
            _numero(corpo, "precipitacao_mm"),
            _numero(corpo, "risco_fogo"),
            _numero(corpo, "frp"),
            lon, lat,
        ]
    )

    try:
        registro = db.insere_retornando(comando, tuple(parametros))
    except psycopg.errors.ForeignKeyViolation as e:
        return jsonify({
            "ok": False,
            "restricao": "chave estrangeira",
            "mensagem": _limpa(e),
            "explicacao": ("O satelite ou o municipio informado nao existe na "
                           "tabela de dominio."),
        }), 409
    except psycopg.errors.CheckViolation as e:
        return jsonify({
            "ok": False,
            "restricao": "CHECK",
            "mensagem": _limpa(e),
            "explicacao": "Um dos valores esta fora da faixa aceita pelo esquema.",
        }), 409
    except psycopg.Error as e:
        # Aqui caem as violacoes levantadas pelos TRIGGERS espaciais, que usam
        # ERRCODE = integrity_constraint_violation. E o caso interessante.
        return jsonify({
            "ok": False,
            "restricao": "integridade espacial (trigger trg_foco_rt)",
            "mensagem": _limpa(e),
            "explicacao": ("O banco recusou o registro: o ponto nao esta dentro "
                           "de nenhum municipio do bioma Pantanal, ou o "
                           "municipio declarado nao e o que o contem."),
        }), 409

    return jsonify({"ok": True, "foco": registro}), 201


@bp.delete("/<id_foco>")
def remove_foco(id_foco: str):
    """
    Remove um foco -- apenas os criados pela aplicacao.

    A clausula origem_registro = 'USUARIO' e a salvaguarda que impede a
    aplicacao de apagar dado oficial do INPE.
    """
    try:
        uuid.UUID(id_foco)
    except ValueError:
        return jsonify({"erro": "identificador invalido"}), 400

    removidos = db.executa(
        "DELETE FROM foco_calor WHERE id_foco = %s AND origem_registro = 'USUARIO'",
        (id_foco,),
    )
    if removidos == 0:
        return jsonify({
            "ok": False,
            "erro": ("nenhum foco removido: ou o identificador nao existe, ou "
                     "o registro e da carga oficial do INPE e a aplicacao nao "
                     "o apaga."),
        }), 404
    return jsonify({"ok": True, "removidos": removidos})


# =============================================================================
# AREAS (POLIGONOS): /api/areas
# =============================================================================
@bp_areas.get("/dominios")
def dominios_areas():
    """Dominios das tabelas de area, para os formularios nao inventarem codigos."""
    return jsonify({
        "camadas": [
            {"id": cid, "rotulo": cfg["rotulo"]}
            for cid, cfg in CAMADAS_AREA.items()
        ],
        "satelites_prodes": db.linhas(
            "SELECT codigo, nome, programa FROM satelite "
            " WHERE programa IN ('PRODES', 'AMBOS') ORDER BY codigo"
        ),
        "sensores": [
            r["sensor"] for r in db.linhas(
                "SELECT DISTINCT sensor FROM desmatamento_anual "
                " WHERE sensor IS NOT NULL ORDER BY sensor"
            )
        ],
        "uc_categorias": [
            r["categoria"] for r in db.linhas(
                "SELECT DISTINCT categoria FROM unidade_conservacao "
                " WHERE categoria IS NOT NULL ORDER BY categoria"
            )
        ],
        "uc_grupos": ["PI", "US"],
        "uc_esferas": ["federal", "estadual", "municipal"],
        "ti_fases": [
            r["fase"] for r in db.linhas(
                "SELECT DISTINCT fase FROM terra_indigena "
                " WHERE fase IS NOT NULL ORDER BY fase"
            )
        ],
    })


@bp_areas.get("/meus")
def minhas_areas():
    """Todas as areas inseridas pela aplicacao nas 4 camadas poligonais."""
    consultas_meus = [
        """
        SELECT 'desmatamento_anual' AS _camada,
               'Supressão de vegetação' AS _rotulo_camada,
               d.uuid::text AS _chave,
               d.ano, d.classe, d.area_km2, d.sigla_uf,
               d.satelite, d.sensor, d.data_imagem, d.origem_registro,
               ST_Transform(d.geom, %s) AS geom
          FROM desmatamento_anual d
         WHERE d.origem_registro = 'USUARIO'
         ORDER BY d.id DESC
        """,
        """
        SELECT 'unidade_conservacao' AS _camada,
               'Unidade de conservação' AS _rotulo_camada,
               u.id::text AS _chave,
               u.id, u.nome, u.categoria, u.grupo, u.esfera, u.ano_criacao,
               round((ST_Area(u.geom::geography) / 1e6)::numeric, 4) AS area_km2,
               u.origem_registro,
               ST_Transform(u.geom, %s) AS geom
          FROM unidade_conservacao u
         WHERE u.origem_registro = 'USUARIO'
         ORDER BY u.id DESC
        """,
        """
        SELECT 'terra_indigena' AS _camada,
               'Terra indígena' AS _rotulo_camada,
               t.id::text AS _chave,
               t.id, t.codigo_terra, t.nome_terra, t.etnia, t.fase,
               round((ST_Area(t.geom::geography) / 1e6)::numeric, 4) AS area_km2,
               t.origem_registro,
               ST_Transform(t.geom, %s) AS geom
          FROM terra_indigena t
         WHERE t.origem_registro = 'USUARIO'
         ORDER BY t.id DESC
        """,
        """
        SELECT 'hidrografia' AS _camada,
               'Corpo d''água (Hidrografia)' AS _rotulo_camada,
               h.uuid::text AS _chave,
               h.ano, h.area_km2, h.sigla_uf,
               h.satelite, h.sensor, h.data_imagem, h.origem_registro,
               ST_Transform(h.geom, %s) AS geom
          FROM hidrografia h
         WHERE h.origem_registro = 'USUARIO'
         ORDER BY h.id DESC
        """,
    ]

    features: list[dict] = []
    for sql in consultas_meus:
        col = db.geojson(sql, (db.SRID_SAIDA,))
        features.extend(col.get("features", []))

    return jsonify({"type": "FeatureCollection", "features": features})


@bp_areas.post("/<camada>")
def cria_area(camada: str):
    """
    Insere uma area (MultiPolygon) em uma das 4 camadas tematicas.

    A conversao de SRID, ST_Multi, o calculo de area_km2 (em geography) e a
    derivacao da UF acontecem no PostGIS. Os triggers trg_*_rt e os CHECKs
    (incluindo ST_IsValid) garantem a integridade no proprio banco.
    """
    cfg = CAMADAS_AREA.get(camada)
    if cfg is None:
        return jsonify({"erro": f"camada de area invalida: {camada}"}), 404

    corpo = request.get_json(silent=True) or {}
    geometria = corpo.get("geometria")
    if not isinstance(geometria, dict) or geometria.get("type") not in ("Polygon", "MultiPolygon"):
        return jsonify({
            "erro": "informe 'geometria' GeoJSON do tipo Polygon ou MultiPolygon"
        }), 400

    geom_json = db.geometria_do_geojson(geometria)

    try:
        if camada == "desmatamento_anual":
            ano = _inteiro(corpo, "ano")
            if ano is None:
                return jsonify({"erro": "informe 'ano' (inteiro, ex.: 2025)"}), 400
            registro = db.insere_retornando(
                f"""
                WITH g AS (
                    SELECT {GEOM_AREA} AS geom
                ), uf AS (
                    SELECT e.sigla
                      FROM estado e, g
                     WHERE ST_IsValid(g.geom)
                       AND e.geom && g.geom
                       AND ST_Intersects(e.geom, g.geom)
                     ORDER BY ST_Area(ST_Intersection(e.geom, g.geom)::geography) DESC
                     LIMIT 1
                )
                INSERT INTO desmatamento_anual (
                    uuid, classe_principal, classe, ano, data_imagem,
                    area_km2, sigla_uf, origem, satelite, sensor,
                    origem_registro, geom
                )
                SELECT %s, 'DESMATAMENTO', %s, %s, %s::date,
                       round((ST_Area(g.geom::geography) / 1e6)::numeric, 6),
                       (SELECT sigla FROM uf),
                       'USUARIO', %s, %s, 'USUARIO', g.geom
                  FROM g
                RETURNING id, uuid, ano, classe, area_km2, sigla_uf,
                          satelite, sensor, data_imagem, origem_registro
                """,
                (
                    geom_json,
                    str(uuid.uuid4()),
                    f"d{ano}",
                    ano,
                    _texto(corpo, "data_imagem", 10),
                    _texto(corpo, "satelite", 30),
                    _texto(corpo, "sensor", 20),
                ),
            )

        elif camada == "hidrografia":
            ano = _inteiro(corpo, "ano")
            registro = db.insere_retornando(
                f"""
                WITH g AS (
                    SELECT {GEOM_AREA} AS geom
                ), uf AS (
                    SELECT e.sigla
                      FROM estado e, g
                     WHERE ST_IsValid(g.geom)
                       AND e.geom && g.geom
                       AND ST_Intersects(e.geom, g.geom)
                     ORDER BY ST_Area(ST_Intersection(e.geom, g.geom)::geography) DESC
                     LIMIT 1
                )
                INSERT INTO hidrografia (
                    uuid, classe_principal, classe, ano, data_imagem,
                    area_km2, sigla_uf, origem, satelite, sensor,
                    origem_registro, geom
                )
                SELECT %s, 'HIDROGRAFIA', 'hidrografia', %s, %s::date,
                       round((ST_Area(g.geom::geography) / 1e6)::numeric, 6),
                       (SELECT sigla FROM uf),
                       'USUARIO', %s, %s, 'USUARIO', g.geom
                  FROM g
                RETURNING id, uuid, ano, classe, area_km2, sigla_uf,
                          satelite, sensor, data_imagem, origem_registro
                """,
                (
                    geom_json,
                    str(uuid.uuid4()),
                    ano,
                    _texto(corpo, "data_imagem", 10),
                    _texto(corpo, "satelite", 30),
                    _texto(corpo, "sensor", 20),
                ),
            )

        elif camada == "unidade_conservacao":
            nome = _texto(corpo, "nome", 150)
            if not nome:
                return jsonify({"erro": "informe 'nome' da unidade de conservacao"}), 400
            registro = db.insere_retornando(
                f"""
                INSERT INTO unidade_conservacao (
                    id, nome, categoria, grupo, esfera, ano_criacao,
                    origem_registro, geom
                )
                VALUES (
                    nextval('seq_unidade_conservacao_id'),
                    %s, %s, %s, %s, %s, 'USUARIO', {GEOM_AREA}
                )
                RETURNING id, nome, categoria, grupo, esfera, ano_criacao,
                          round((ST_Area(geom::geography) / 1e6)::numeric, 4) AS area_km2,
                          origem_registro
                """,
                (
                    nome,
                    _texto(corpo, "categoria", 80),
                    _texto(corpo, "grupo", 40),
                    _texto(corpo, "esfera", 40),
                    _inteiro(corpo, "ano_criacao"),
                    geom_json,
                ),
            )

        else:  # terra_indigena
            nome_terra = _texto(corpo, "nome_terra", 150)
            if not nome_terra:
                return jsonify({"erro": "informe 'nome_terra' da terra indigena"}), 400
            codigo_terra = _inteiro(corpo, "codigo_terra")
            registro = db.insere_retornando(
                f"""
                INSERT INTO terra_indigena (
                    id, codigo_terra, nome_terra, etnia, fase,
                    origem_registro, geom
                )
                VALUES (
                    nextval('seq_terra_indigena_id'),
                    COALESCE(%s, nextval('seq_terra_indigena_codigo')),
                    %s, %s, %s, 'USUARIO', {GEOM_AREA}
                )
                RETURNING id, codigo_terra, nome_terra, etnia, fase,
                          round((ST_Area(geom::geography) / 1e6)::numeric, 4) AS area_km2,
                          origem_registro
                """,
                (
                    codigo_terra,
                    nome_terra,
                    _texto(corpo, "etnia", 150),
                    _texto(corpo, "fase", 60),
                    geom_json,
                ),
            )

    except psycopg.errors.UniqueViolation as e:
        return jsonify({
            "ok": False,
            "restricao": "chave unica (UNIQUE)",
            "mensagem": _limpa(e),
            "explicacao": "Ja existe um registro com esse identificador unico.",
        }), 409
    except psycopg.errors.ForeignKeyViolation as e:
        return jsonify({
            "ok": False,
            "restricao": "chave estrangeira",
            "mensagem": _limpa(e),
            "explicacao": "Um dos codigos de dominio informados nao existe na tabela de referencia.",
        }), 409
    except psycopg.errors.CheckViolation as e:
        return jsonify({
            "ok": False,
            "restricao": "CHECK (geometria valida ou faixa de valores)",
            "mensagem": _limpa(e),
            "explicacao": ("A geometria desenhada nao e valida (ex.: arestas "
                           "se cruzando) ou algum campo esta fora da faixa "
                           "aceita pelo esquema."),
        }), 409
    except psycopg.Error as e:
        return jsonify({
            "ok": False,
            "restricao": f"integridade espacial (trigger {cfg['trigger']})",
            "mensagem": _limpa(e),
            "explicacao": ("O banco recusou o registro: a area desenhada nao "
                           "intersecta o limite oficial do bioma Pantanal."),
        }), 409

    return jsonify({
        "ok": True,
        "camada": camada,
        "rotulo": cfg["rotulo"],
        "area": registro,
    }), 201


@bp_areas.delete("/<camada>/<chave>")
def remove_area(camada: str, chave: str):
    """Remove uma area -- apenas as criadas pela aplicacao."""
    cfg = CAMADAS_AREA.get(camada)
    if cfg is None:
        return jsonify({"erro": f"camada de area invalida: {camada}"}), 404

    if cfg["chave_tipo"] == "uuid":
        try:
            uuid.UUID(chave)
        except ValueError:
            return jsonify({"erro": "identificador UUID invalido"}), 400
        valor_chave = chave
    else:
        try:
            valor_chave = int(chave)
        except ValueError:
            return jsonify({"erro": "identificador numerico invalido"}), 400

    removidos = db.executa(
        f"DELETE FROM {cfg['tabela']} "
        f" WHERE {cfg['coluna_chave']} = %s AND origem_registro = 'USUARIO'",
        (valor_chave,),
    )
    if removidos == 0:
        return jsonify({
            "ok": False,
            "erro": ("nenhuma area removida: ou o identificador nao existe, ou "
                     "o registro e da carga oficial do INPE e a aplicacao nao "
                     "o apaga."),
        }), 404
    return jsonify({"ok": True, "removidos": removidos})
