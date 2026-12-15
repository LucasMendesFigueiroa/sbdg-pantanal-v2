"""
Series para os graficos do painel: /api/stats/*

Toda agregacao e feita no banco. O Python so transporta.

As limitacoes da base (documentadas em DICIONARIO.md, secao B.5) sao devolvidas
junto com os numeros, para que o grafico seja lido com as ressalvas certas em
vez de sugerir uma tendencia que o dado nao sustenta.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from . import db

bp = Blueprint("estatisticas", __name__, url_prefix="/api/stats")


@bp.get("/supressao-por-ano")
def supressao_por_ano():
    """
    Serie historica do PRODES.

    A serie NAO e homogenea: vai de 2001 a 2025, faltam 2012 e 2015, e alguns
    anos tem 1 ou 2 poligonos contra milhares em outros. Os anos ausentes sao
    informados para que o grafico mostre a lacuna em vez de ligar os pontos.
    """
    uf = request.args.get("uf")
    condicao, parametros = " WHERE origem_registro = 'INPE'", []
    if uf:
        condicao += " AND sigla_uf = %s"
        parametros.append(uf.upper()[:2])

    linhas = db.linhas(
        f"""
        SELECT ano,
               count(*)                           AS poligonos,
               round(sum(area_km2)::numeric, 3)   AS area_km2
          FROM desmatamento_anual
          {condicao}
         GROUP BY ano
         ORDER BY ano
        """,
        tuple(parametros),
    )

    anos_presentes = {linha["ano"] for linha in linhas}
    if anos_presentes:
        faixa = range(min(anos_presentes), max(anos_presentes) + 1)
        ausentes = sorted(set(faixa) - anos_presentes)
    else:
        ausentes = []

    return jsonify({
        "linhas": linhas,
        "anos_ausentes": ausentes,
        "ressalva": ("A serie do PRODES nao e homogenea: faltam os anos "
                     f"{ausentes if ausentes else 'nenhum'} e alguns anos tem "
                     "pouquissimos poligonos. Ver DICIONARIO.md, secao B.5."),
    })


@bp.get("/ranking-municipios")
def ranking_municipios():
    """
    Municipios por area suprimida, com recorte espacial.

    ST_Intersection antes de somar: sem isso, um poligono que cruza a divisa
    seria contado inteiro nos dois municipios.
    """
    try:
        limite = min(int(request.args.get("limite", 10)), 22)
        ano_de = request.args.get("ano_de", type=int)
        ano_ate = request.args.get("ano_ate", type=int)
    except ValueError:
        return jsonify({"erro": "parametros numericos invalidos"}), 400

    condicoes, parametros = [], []
    if ano_de:
        condicoes.append("ano >= %s")
        parametros.append(ano_de)
    if ano_ate:
        condicoes.append("ano <= %s")
        parametros.append(ano_ate)
    extra = (" AND " + " AND ".join(condicoes)) if condicoes else ""

    # Le a visao materializada: o recorte por ST_Intersection ja esta feito.
    # A consulta espacial equivalente leva 53 s neste banco (ver
    # sql/app_agregados.sql); aqui sao milissegundos.
    linhas = db.linhas(
        f"""
        SELECT geocodigo, municipio AS nome, sigla_uf,
               sum(poligonos)::int     AS poligonos,
               round(sum(area_km2), 2) AS area_suprimida_km2
          FROM mv_supressao_municipio_ano
         WHERE TRUE {extra}
         GROUP BY geocodigo, municipio, sigla_uf
         ORDER BY area_suprimida_km2 DESC
         LIMIT %s
        """,
        tuple(parametros + [limite]),
    )
    return jsonify({"linhas": linhas})


@bp.get("/focos-por-mes")
def focos_por_mes():
    """Focos por mes. O recorte e ago-out/2026, o pico da estacao seca."""
    linhas = db.linhas(
        """
        SELECT to_char(date_trunc('month', data_hora_gmt), 'YYYY-MM') AS mes,
               count(*) AS focos
          FROM foco_calor
         WHERE origem_registro = 'INPE'
         GROUP BY 1
         ORDER BY 1
        """
    )
    return jsonify({
        "linhas": linhas,
        "ressalva": ("O recorte cobre apenas ago-out/2026, o pico da estacao "
                     "seca. Nao e total anual."),
    })


@bp.get("/focos-por-satelite")
def focos_por_satelite():
    """
    Focos por plataforma orbital.

    Satelites diferentes NAO sao comparaveis entre si: o pixel vai de 375 m
    (VIIRS) a cerca de 2 km (GOES-19). O INPE recomenda usar so o satelite de
    referencia em series temporais. O grafico serve para mostrar a composicao
    da amostra, nao para comparar intensidade de fogo entre plataformas.
    """
    linhas = db.linhas(
        """
        SELECT f.satelite,
               s.nome AS satelite_nome,
               count(*) AS focos,
               round(avg(f.risco_fogo)::numeric, 2) AS risco_fogo_medio
          FROM foco_calor f
          LEFT JOIN satelite s ON s.codigo = f.satelite
         WHERE f.origem_registro = 'INPE'
         GROUP BY f.satelite, s.nome
         ORDER BY focos DESC
        """
    )
    return jsonify({
        "linhas": linhas,
        "ressalva": ("Plataformas com resolucoes muito diferentes (375 m a ~2 km). "
                     "A contagem mostra a composicao da amostra, nao permite "
                     "comparar intensidade entre satelites."),
    })


@bp.get("/distribuicao-risco")
def distribuicao_risco():
    """
    Distribuicao do risco de fogo e dos dias sem chuva.

    risco_fogo = -999 na origem e sentinela de "sem dado" e virou NULL na
    carga (87 registros); por isso a soma das faixas pode nao fechar o total.
    """
    # least(..., 10) prende o valor 1,0 ao ultimo balde. Sem isso o
    # width_bucket o joga no balde 11, que apareceria rotulado como
    # "1,0 a 1,1" -- faixa que nao existe, ja que o risco vai de 0 a 1.
    risco = db.linhas(
        """
        SELECT least(width_bucket(risco_fogo, 0, 1, 10), 10) AS faixa,
               round((least(width_bucket(risco_fogo, 0, 1, 10), 10) - 1) * 0.1, 1) AS de,
               round(least(width_bucket(risco_fogo, 0, 1, 10), 10) * 0.1, 1)        AS ate,
               count(*) AS focos
          FROM foco_calor
         WHERE risco_fogo IS NOT NULL AND origem_registro = 'INPE'
         GROUP BY 1
         ORDER BY 1
        """
    )
    sem_risco = db.valor(
        "SELECT count(*) FROM foco_calor "
        " WHERE risco_fogo IS NULL AND origem_registro = 'INPE'"
    )
    chuva = db.linhas(
        """
        SELECT CASE
                 WHEN dias_sem_chuva IS NULL  THEN 'sem dado'
                 WHEN dias_sem_chuva < 7      THEN '0-6 dias'
                 WHEN dias_sem_chuva < 15     THEN '7-14 dias'
                 WHEN dias_sem_chuva < 30     THEN '15-29 dias'
                 WHEN dias_sem_chuva < 60     THEN '30-59 dias'
                 ELSE '60+ dias'
               END AS faixa,
               count(*) AS focos
          FROM foco_calor
         WHERE origem_registro = 'INPE'
         GROUP BY 1
         ORDER BY min(COALESCE(dias_sem_chuva, -1))
        """
    )
    return jsonify({
        "risco": risco,
        "focos_sem_risco": sem_risco,
        "dias_sem_chuva": chuva,
        "ressalva": ("risco_fogo = -999 na origem indica ausencia de dado e "
                     "virou NULL na carga; esses focos entram em "
                     "'focos_sem_risco'."),
    })


@bp.get("/resumo")
def resumo():
    """Numeros de capa, para o cabecalho do painel."""
    return jsonify(db.linhas(
        """
        SELECT (SELECT count(*) FROM desmatamento_anual
                 WHERE origem_registro = 'INPE')                  AS poligonos_supressao,
               (SELECT round(sum(area_km2)::numeric, 1)
                  FROM desmatamento_anual
                 WHERE origem_registro = 'INPE')                  AS area_suprimida_km2,
               (SELECT count(*) FROM foco_calor
                 WHERE origem_registro = 'INPE')                  AS focos_inpe,
               (SELECT count(*) FROM foco_calor
                 WHERE origem_registro = 'USUARIO')               AS focos_usuario,
               (
                 (SELECT count(*) FROM desmatamento_anual WHERE origem_registro = 'USUARIO')
               + (SELECT count(*) FROM unidade_conservacao WHERE origem_registro = 'USUARIO')
               + (SELECT count(*) FROM terra_indigena WHERE origem_registro = 'USUARIO')
               + (SELECT count(*) FROM hidrografia WHERE origem_registro = 'USUARIO')
               )                                                  AS areas_usuario,
               (SELECT count(*) FROM municipio)                   AS municipios,
               (SELECT count(*) FROM unidade_conservacao
                 WHERE origem_registro = 'INPE')                  AS unidades_conservacao,
               (SELECT count(*) FROM terra_indigena
                 WHERE origem_registro = 'INPE')                  AS terras_indigenas,
               (SELECT min(ano) FROM desmatamento_anual
                 WHERE origem_registro = 'INPE')                  AS primeiro_ano,
               (SELECT max(ano) FROM desmatamento_anual
                 WHERE origem_registro = 'INPE')                  AS ultimo_ano
        """
    )[0])


@bp.get("/dominios")
def dominios():
    """Valores para popular os filtros do painel sem inventar opcao."""
    return jsonify({
        "anos": [linha["ano"] for linha in db.linhas(
            "SELECT DISTINCT ano FROM desmatamento_anual ORDER BY ano")],
        "ufs": db.linhas("SELECT sigla, nome FROM estado ORDER BY sigla"),
        "municipios": db.linhas(
            "SELECT geocodigo, nome, sigla_uf FROM municipio ORDER BY nome"),
        "satelites": db.linhas(
            """SELECT DISTINCT f.satelite AS codigo, s.nome
                 FROM foco_calor f
                 LEFT JOIN satelite s ON s.codigo = f.satelite
                ORDER BY 1"""),
        "periodo_focos": db.linhas(
            """SELECT min(data_hora_gmt)::date AS de,
                      max(data_hora_gmt)::date AS ate
                 FROM foco_calor WHERE origem_registro = 'INPE'""")[0],
    })
