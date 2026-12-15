"""
Consultas espaciais tematicas: /api/consultas/<id>

Sao as 7 consultas de sql/consultas.sql, portadas sem alterar a semantica.
Cada uma devolve:

  linhas   -- a tabela de resultado, para o painel
  destaque -- quando faz sentido, as feicoes envolvidas, para o mapa realcar

O SQL e mantido igual ao do arquivo original de proposito: a aplicacao
demonstra as consultas da disciplina, nao uma reescrita delas.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from . import db

bp = Blueprint("consultas", __name__, url_prefix="/api/consultas")


# -----------------------------------------------------------------------------
# 1. Area suprimida por ano
# -----------------------------------------------------------------------------
SQL_1 = """
    SELECT ano,
           count(*)                         AS poligonos,
           round(sum(area_km2)::numeric, 2) AS area_km2
      FROM desmatamento_anual
     WHERE origem_registro = 'INPE'
     GROUP BY ano
     ORDER BY ano
"""

# -----------------------------------------------------------------------------
# 2. Area suprimida por municipio -- relacao ESPACIAL, nao chave estrangeira.
#    Poligonos cruzam divisas: ST_Intersection recorta antes de somar, senao
#    a mesma area seria contada em dois municipios.
# -----------------------------------------------------------------------------
SQL_2 = """
    SELECT m.geocodigo,
           m.nome,
           m.sigla_uf,
           count(*) AS poligonos,
           round(
             (sum(ST_Area(ST_Intersection(d.geom, m.geom)::geography)) / 1e6)::numeric,
             2
           ) AS area_suprimida_km2
      FROM municipio m
      JOIN desmatamento_anual d
        ON d.geom && m.geom
       AND ST_Intersects(d.geom, m.geom)
     WHERE d.origem_registro = 'INPE'
     GROUP BY m.geocodigo, m.nome, m.sigla_uf
     ORDER BY area_suprimida_km2 DESC
     LIMIT %s
"""

GEOM_2 = """
    SELECT m.geocodigo, m.nome, m.sigla_uf,
           round((sum(ST_Area(ST_Intersection(d.geom, m.geom)::geography)) / 1e6)::numeric, 2)
               AS area_suprimida_km2,
           ST_Transform(ST_SimplifyPreserveTopology(m.geom, 0.002), %s) AS geom
      FROM municipio m
      JOIN desmatamento_anual d
        ON d.geom && m.geom AND ST_Intersects(d.geom, m.geom)
     WHERE d.origem_registro = 'INPE'
     GROUP BY m.geocodigo, m.nome, m.sigla_uf, m.geom
     ORDER BY area_suprimida_km2 DESC
     LIMIT %s
"""

# -----------------------------------------------------------------------------
# 3. Focos de calor dentro de unidades de conservacao (ST_Within sobre pontos)
# -----------------------------------------------------------------------------
SQL_3 = """
    SELECT uc.id,
           uc.nome,
           uc.categoria,
           count(f.id_foco)                     AS focos,
           round(avg(f.risco_fogo)::numeric, 2) AS risco_fogo_medio,
           round(max(f.frp)::numeric, 1)        AS frp_maximo_mw
      FROM unidade_conservacao uc
      JOIN foco_calor f
        ON ST_Within(f.geom, uc.geom)
     WHERE uc.origem_registro = 'INPE'
       AND f.origem_registro = 'INPE'
     GROUP BY uc.id, uc.nome, uc.categoria
     ORDER BY focos DESC
"""

GEOM_3 = """
    SELECT uc.id, uc.nome, uc.categoria, count(f.id_foco) AS focos,
           ST_Transform(ST_SimplifyPreserveTopology(uc.geom, 0.002), %s) AS geom
      FROM unidade_conservacao uc
      JOIN foco_calor f ON ST_Within(f.geom, uc.geom)
     WHERE uc.origem_registro = 'INPE'
       AND f.origem_registro = 'INPE'
     GROUP BY uc.id, uc.nome, uc.categoria, uc.geom
     ORDER BY focos DESC
"""

# -----------------------------------------------------------------------------
# 4. Supressao a ate 1 km de corpo d'agua.
#
#    O duplo ST_DWithin NAO e redundancia. O cast para geography desativa o
#    indice GiST da coluna geometry, e o cruzamento viraria 37k x 35k. O
#    primeiro ST_DWithin, em graus, usa o indice e ja calcula distancia real;
#    0,0095 grau e um superconjunto seguro de 1.000 m nesta latitude, entao
#    nenhum candidato valido se perde. O segundo mede em metros de verdade.
#    Medido nesta base (so 2025): 276 s / 222 s nas alternativas, 4,4 s assim.
# -----------------------------------------------------------------------------
SQL_4 = """
    SELECT d.ano,
           count(*)                           AS poligonos_proximos,
           round(sum(d.area_km2)::numeric, 2) AS area_km2
      FROM desmatamento_anual d
     WHERE d.origem_registro = 'INPE'
       AND d.ano BETWEEN %s AND %s
       AND EXISTS (
             SELECT 1
               FROM hidrografia h
              WHERE h.origem_registro = 'INPE'
                AND ST_DWithin(d.geom, h.geom, 0.0095)
                AND ST_DWithin(d.geom::geography, h.geom::geography, %s)
           )
     GROUP BY d.ano
     ORDER BY d.ano
"""

GEOM_4 = """
    SELECT d.id, d.ano, d.area_km2,
           ST_Transform(ST_SimplifyPreserveTopology(d.geom, 0.0002), %s) AS geom
      FROM desmatamento_anual d
     WHERE d.origem_registro = 'INPE'
       AND d.ano BETWEEN %s AND %s
       AND EXISTS (
             SELECT 1 FROM hidrografia h
              WHERE h.origem_registro = 'INPE'
                AND ST_DWithin(d.geom, h.geom, 0.0095)
                AND ST_DWithin(d.geom::geography, h.geom::geography, %s)
           )
     ORDER BY d.area_km2 DESC
     LIMIT 1500
"""

# -----------------------------------------------------------------------------
# 5. Supressao sobreposta a terras indigenas (quantifica, nao so detecta)
# -----------------------------------------------------------------------------
SQL_5 = """
    SELECT ti.id,
           ti.nome_terra,
           ti.etnia,
           count(*) AS poligonos,
           round(
             (sum(ST_Area(ST_Intersection(d.geom, ti.geom)::geography)) / 1e6)::numeric,
             3
           ) AS area_suprimida_km2
      FROM terra_indigena ti
      JOIN desmatamento_anual d
        ON ST_Intersects(d.geom, ti.geom)
     WHERE ti.origem_registro = 'INPE'
       AND d.origem_registro = 'INPE'
     GROUP BY ti.id, ti.nome_terra, ti.etnia
     ORDER BY area_suprimida_km2 DESC
"""

GEOM_5 = """
    SELECT ti.id, ti.nome_terra, ti.etnia,
           round((sum(ST_Area(ST_Intersection(d.geom, ti.geom)::geography)) / 1e6)::numeric, 3)
               AS area_suprimida_km2,
           ST_Transform(ST_Union(ST_Intersection(d.geom, ti.geom)), %s) AS geom
      FROM terra_indigena ti
      JOIN desmatamento_anual d ON ST_Intersects(d.geom, ti.geom)
     WHERE ti.origem_registro = 'INPE'
       AND d.origem_registro = 'INPE'
     GROUP BY ti.id, ti.nome_terra, ti.etnia
     ORDER BY area_suprimida_km2 DESC
"""

# -----------------------------------------------------------------------------
# 6. Supressao x focos por municipio e ano -- cruza PRODES (poligono) com
#    Queimadas (ponto). Os focos cobrem so ago-out/2026.
# -----------------------------------------------------------------------------
SQL_6 = """
    WITH supressao AS (
        SELECT m.geocodigo, d.ano,
               round(sum(
                 ST_Area(ST_Intersection(d.geom, m.geom)::geography) / 1e6
               )::numeric, 2) AS area_km2
          FROM municipio m
          JOIN desmatamento_anual d
            ON d.geom && m.geom
           AND ST_Intersects(d.geom, m.geom)
         WHERE d.origem_registro = 'INPE'
         GROUP BY m.geocodigo, d.ano
    ), fogo AS (
        SELECT cod_municipio AS geocodigo,
               extract(year FROM data_hora_gmt)::int AS ano,
               count(*) AS focos
          FROM foco_calor
         WHERE origem_registro = 'INPE'
         GROUP BY 1, 2
    )
    SELECT m.geocodigo,
           m.nome,
           m.sigla_uf,
           g.ano,
           s.area_km2 AS area_suprimida_km2,
           g.focos    AS focos_de_calor
      FROM fogo g
      JOIN municipio m ON m.geocodigo = g.geocodigo
      LEFT JOIN supressao s
             ON s.geocodigo = g.geocodigo AND s.ano = g.ano
     ORDER BY g.focos DESC, m.nome
     LIMIT %s
"""

# -----------------------------------------------------------------------------
# 7. Conferencia do recorte: nada pode cair fora do limite do bioma.
# -----------------------------------------------------------------------------
SQL_7 = """
    SELECT 'desmatamento_anual' AS tabela,
           count(*) AS fora_do_bioma
      FROM desmatamento_anual d, limite_bioma b
     WHERE NOT ST_Intersects(d.geom, b.geom)
    UNION ALL
    SELECT 'foco_calor',
           count(*)
      FROM foco_calor f, limite_bioma b
     WHERE NOT ST_Intersects(f.geom, b.geom)
"""


# -----------------------------------------------------------------------------
# Versoes rapidas, lendo as visoes materializadas de sql/app_agregados.sql.
#
# Devolvem EXATAMENTE o mesmo resultado das consultas acima -- o que muda e so
# quando o trabalho pesado foi feito. Medido neste banco:
#   consulta 2: 92 s direta  ->  0,01 s pela visao
#   consulta 4: 136 s direta ->  0,01 s pela visao
#   consulta 6: 55 s direta  ->  0,02 s pela visao
# A rota aceita ?direto=1 para rodar a consulta espacial ao vivo e comparar.
# -----------------------------------------------------------------------------
MV_2 = """
    SELECT geocodigo,
           municipio AS nome,
           sigla_uf,
           sum(poligonos)::int        AS poligonos,
           round(sum(area_km2), 2)    AS area_suprimida_km2
      FROM mv_supressao_municipio_ano
     GROUP BY geocodigo, municipio, sigla_uf
     ORDER BY area_suprimida_km2 DESC
     LIMIT %s
"""

MV_GEOM_2 = """
    SELECT v.geocodigo, v.municipio AS nome, v.sigla_uf,
           round(sum(v.area_km2), 2) AS area_suprimida_km2,
           ST_Transform(ST_Simplify(m.geom, 0.002, true), %s) AS geom
      FROM mv_supressao_municipio_ano v
      JOIN municipio m ON m.geocodigo = v.geocodigo
     GROUP BY v.geocodigo, v.municipio, v.sigla_uf, m.geom
     ORDER BY area_suprimida_km2 DESC
     LIMIT %s
"""

MV_4 = """
    SELECT ano,
           count(*)                           AS poligonos_proximos,
           round(sum(area_km2)::numeric, 2)   AS area_km2
      FROM mv_supressao_proxima_agua
     WHERE ano BETWEEN %s AND %s
     GROUP BY ano
     ORDER BY ano
"""

MV_GEOM_4 = """
    SELECT d.id, d.ano, d.area_km2,
           ST_Transform(ST_Simplify(d.geom, 0.0002, true), %s) AS geom
      FROM mv_supressao_proxima_agua v
      JOIN desmatamento_anual d ON d.id = v.id
     WHERE v.ano BETWEEN %s AND %s
     ORDER BY d.area_km2 DESC
     LIMIT 1500
"""

MV_5 = """
    SELECT id_terra AS id,
           nome_terra,
           etnia,
           sum(poligonos)::int     AS poligonos,
           round(sum(area_km2), 3) AS area_suprimida_km2
      FROM mv_supressao_terra_indigena
     GROUP BY id_terra, nome_terra, etnia
     ORDER BY area_suprimida_km2 DESC
"""

MV_6 = """
    WITH fogo AS (
        SELECT cod_municipio AS geocodigo,
               extract(year FROM data_hora_gmt)::int AS ano,
               count(*) AS focos
          FROM foco_calor
         WHERE origem_registro = 'INPE'
         GROUP BY 1, 2
    )
    SELECT m.geocodigo,
           m.nome,
           m.sigla_uf,
           g.ano,
           round(v.area_km2, 2) AS area_suprimida_km2,
           g.focos              AS focos_de_calor
      FROM fogo g
      JOIN municipio m ON m.geocodigo = g.geocodigo
      LEFT JOIN mv_supressao_municipio_ano v
             ON v.geocodigo = g.geocodigo AND v.ano = g.ano
     ORDER BY g.focos DESC, m.nome
     LIMIT %s
"""


CATALOGO = {
    "1": {
        "titulo": "Area suprimida por ano",
        "descricao": "Serie historica do PRODES para o bioma inteiro, 2001-2025.",
        "operadores": ["agregacao"],
        "destaque": None,
    },
    "2": {
        "titulo": "Municipios com maior area suprimida",
        "descricao": ("Relacao espacial, nao chave estrangeira: o poligono e "
                      "recortado por ST_Intersection antes de somar, porque "
                      "poligonos cruzam divisas municipais."),
        "operadores": ["ST_Intersects", "ST_Intersection", "ST_Area", "geography"],
        "destaque": "municipios",
    },
    "3": {
        "titulo": "Focos de calor dentro de unidades de conservacao",
        "descricao": "ST_Within sobre a tabela de pontos, o 2o tipo geometrico da base.",
        "operadores": ["ST_Within"],
        "destaque": "unidades de conservacao",
    },
    "4": {
        "titulo": "Supressao a ate 1 km de corpo d'agua",
        "descricao": ("Proxy de pressao sobre APP ripariais. ST_DWithin em graus "
                      "(usa o indice GiST) filtra os candidatos; a medida em "
                      "metros vem depois, sobre geography."),
        "operadores": ["ST_DWithin", "geography"],
        "destaque": "poligonos de supressao",
        "lenta": True,
    },
    "5": {
        "titulo": "Supressao sobreposta a terras indigenas",
        "descricao": "ST_Intersection + ST_Area quantificam a sobreposicao, nao so a detectam.",
        "operadores": ["ST_Intersects", "ST_Intersection", "ST_Union", "ST_Area"],
        "destaque": "area de sobreposicao",
    },
    "6": {
        "titulo": "Supressao x focos de calor por municipio e ano",
        "descricao": ("Cruza as duas fontes do INPE. Atencao: os focos cobrem "
                      "apenas ago-out/2026, e a supressao do mesmo ano pode "
                      "ainda nao estar publicada."),
        "operadores": ["ST_Intersects", "ST_Intersection", "juncao temporal"],
        "destaque": None,
    },
    "7": {
        "titulo": "Feicoes fora do limite do bioma",
        "descricao": "Conferencia do recorte; deve dar zero nas duas linhas.",
        "operadores": ["ST_Intersects"],
        "destaque": None,
    },
}


@bp.get("/")
def lista():
    return jsonify([
        {"id": i, **{k: v for k, v in cfg.items()}}
        for i, cfg in CATALOGO.items()
    ])


@bp.get("/<identificador>")
def executa(identificador: str):
    cfg = CATALOGO.get(identificador)
    if cfg is None:
        return jsonify({"erro": f"consulta desconhecida: {identificador}"}), 404

    com_geometria = request.args.get("geometria", "1") != "0"

    try:
        limite = min(int(request.args.get("limite", 10)), 50)
        ano_de = int(request.args.get("ano_de", 2020))
        ano_ate = int(request.args.get("ano_ate", 2025))
        distancia = min(float(request.args.get("distancia_m", 1000)), 10000)
    except ValueError:
        return jsonify({"erro": "parametros numericos invalidos"}), 400

    destaque = None
    # Por padrao a aplicacao le as visoes materializadas. ?direto=1 roda a
    # consulta espacial ao vivo -- mais lenta, mesmo resultado.
    direto = request.args.get("direto") == "1"
    import time as _tempo
    inicio = _tempo.perf_counter()

    if identificador == "1":
        linhas = db.linhas(SQL_1)
    elif identificador == "2":
        if direto:
            linhas = db.linhas(SQL_2, (limite,))
            if com_geometria:
                destaque = db.geojson(GEOM_2, (db.SRID_SAIDA, limite))
        else:
            linhas = db.linhas(MV_2, (limite,))
            if com_geometria:
                destaque = db.geojson(MV_GEOM_2, (db.SRID_SAIDA, limite))
    elif identificador == "3":
        linhas = db.linhas(SQL_3)
        if com_geometria:
            destaque = db.geojson(GEOM_3, (db.SRID_SAIDA,))
    elif identificador == "4":
        if direto:
            linhas = db.linhas(SQL_4, (ano_de, ano_ate, distancia))
            if com_geometria:
                destaque = db.geojson(GEOM_4, (db.SRID_SAIDA, ano_de, ano_ate, distancia))
        else:
            # A visao embute o limiar de 1.000 m; outra distancia exige a
            # consulta direta, e a aplicacao avisa em vez de mentir.
            if abs(distancia - 1000) > 0.5:
                linhas = db.linhas(SQL_4, (ano_de, ano_ate, distancia))
                if com_geometria:
                    destaque = db.geojson(GEOM_4, (db.SRID_SAIDA, ano_de, ano_ate, distancia))
                direto = True
            else:
                linhas = db.linhas(MV_4, (ano_de, ano_ate))
                if com_geometria:
                    destaque = db.geojson(MV_GEOM_4, (db.SRID_SAIDA, ano_de, ano_ate))
    elif identificador == "5":
        if direto:
            linhas = db.linhas(SQL_5)
            if com_geometria:
                destaque = db.geojson(GEOM_5, (db.SRID_SAIDA,))
        else:
            linhas = db.linhas(MV_5)
            if com_geometria:
                destaque = db.geojson(GEOM_5, (db.SRID_SAIDA,))
    elif identificador == "6":
        linhas = db.linhas(SQL_6 if direto else MV_6, (max(limite, 20),))
    else:  # "7"
        linhas = db.linhas(SQL_7)

    decorrido = round(_tempo.perf_counter() - inicio, 3)

    return jsonify({
        "id": identificador,
        "titulo": cfg["titulo"],
        "descricao": cfg["descricao"],
        "operadores": cfg["operadores"],
        "linhas": linhas,
        "destaque": destaque,
        "fonte": "consulta espacial direta" if direto else "visao materializada",
        "segundos": decorrido,
    })
