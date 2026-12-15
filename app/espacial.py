"""
Consulta por recorte desenhado no mapa: /api/espacial/*

O usuario desenha um poligono ou define um ponto e um raio; a geometria vai ao
servidor como GeoJSON e e consumida pelo PostGIS como PARAMETRO LIGADO --
nunca concatenada no SQL.

Sobre o raio: a medida e feita em METROS, convertendo para `geography`. Medir
raio em graus sobre dado geografico da errado (um grau de longitude encolhe
com a latitude), e e um erro comum o bastante para merecer o destaque.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from . import db

bp = Blueprint("espacial", __name__, url_prefix="/api/espacial")

# A geometria desenhada chega em WGS 84 (o Leaflet trabalha em lat/lon) e e
# convertida para o SRID de armazenamento antes de tocar nas tabelas.
GEOM_DESENHO = (
    f"ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), {db.SRID_SAIDA}), {db.SRID})"
)

PONTO_RAIO = (
    f"ST_Transform(ST_SetSRID(ST_Point(%s, %s), {db.SRID_SAIDA}), {db.SRID})"
)


def _resumo_por_geometria(expr_geom: str, parametros: list,
                          condicao_extra: str = "", extras: list | None = None):
    """
    Resumo do que existe dentro de um recorte. `expr_geom` e a expressao SQL
    que produz a geometria do recorte; `parametros` sao os valores que ela
    consome, repetidos a cada subconsulta.
    """
    extras = extras or []

    def p(*mais):
        return tuple(parametros + list(mais))

    focos = db.linhas(
        f"""
        SELECT count(*)                           AS focos,
               round(avg(risco_fogo)::numeric, 2) AS risco_fogo_medio,
               round(max(frp)::numeric, 1)        AS frp_maximo_mw,
               min(data_hora_gmt)                 AS primeiro,
               max(data_hora_gmt)                 AS ultimo
          FROM foco_calor f
         WHERE ST_Intersects(f.geom, {expr_geom}) {condicao_extra}
        """,
        p(*extras),
    )

    supressao = db.linhas(
        f"""
        SELECT d.ano,
               count(*) AS poligonos,
               round((sum(ST_Area(
                   ST_Intersection(d.geom, {expr_geom})::geography
               )) / 1e6)::numeric, 3) AS area_no_recorte_km2
          FROM desmatamento_anual d
         WHERE d.geom && {expr_geom}
           AND ST_Intersects(d.geom, {expr_geom})
         GROUP BY d.ano
         ORDER BY d.ano
        """,
        p() + p() + p(),
    )

    municipios = db.linhas(
        f"""
        SELECT m.geocodigo, m.nome, m.sigla_uf,
               round((ST_Area(
                   ST_Intersection(m.geom, {expr_geom})::geography
               ) / 1e6)::numeric, 2) AS area_no_recorte_km2
          FROM municipio m
         WHERE ST_Intersects(m.geom, {expr_geom})
         ORDER BY area_no_recorte_km2 DESC
        """,
        p() + p(),
    )

    unidades = db.linhas(
        f"""
        SELECT uc.nome, uc.categoria, uc.grupo
          FROM unidade_conservacao uc
         WHERE ST_Intersects(uc.geom, {expr_geom})
         ORDER BY uc.nome
        """,
        p(),
    )

    terras = db.linhas(
        f"""
        SELECT ti.nome_terra, ti.etnia, ti.fase
          FROM terra_indigena ti
         WHERE ST_Intersects(ti.geom, {expr_geom})
         ORDER BY ti.nome_terra
        """,
        p(),
    )

    area_recorte = db.valor(
        f"SELECT round((ST_Area({expr_geom}::geography) / 1e6)::numeric, 2)",
        p(),
    )

    total_area = sum(
        float(linha["area_no_recorte_km2"] or 0) for linha in supressao
    )

    return {
        "area_recorte_km2": float(area_recorte or 0),
        "focos": focos[0] if focos else {},
        "supressao_por_ano": supressao,
        "area_suprimida_total_km2": round(total_area, 3),
        "municipios": municipios,
        "unidades_conservacao": unidades,
        "terras_indigenas": terras,
    }


@bp.post("/recorte")
def recorte():
    """Resumo do que cai dentro de um poligono desenhado."""
    corpo = request.get_json(silent=True) or {}
    geometria = corpo.get("geometria")
    if not geometria:
        return jsonify({"erro": "informe 'geometria' (GeoJSON em WGS 84)"}), 400

    texto = db.geometria_do_geojson(geometria)

    valido = db.valor(
        f"SELECT ST_IsValid({GEOM_DESENHO})", (texto,)
    )
    if not valido:
        return jsonify({
            "erro": "o poligono desenhado nao e valido (provavelmente se "
                    "autointercepta). Redesenhe sem cruzar as arestas."
        }), 400

    resultado = _resumo_por_geometria(GEOM_DESENHO, [texto])
    resultado["tipo_recorte"] = "poligono desenhado"
    return jsonify(resultado)


@bp.post("/raio")
def raio():
    """
    Resumo do que cai a ate N metros de um ponto clicado.

    ST_DWithin sobre geography mede em metros de verdade. O recorte e materia-
    lizado com ST_Buffer sobre geography pelo mesmo motivo.
    """
    corpo = request.get_json(silent=True) or {}
    try:
        lon = float(corpo["lon"])
        lat = float(corpo["lat"])
        metros = min(float(corpo.get("raio_m", 10000)), 200000)
    except (KeyError, TypeError, ValueError):
        return jsonify({"erro": "informe 'lon', 'lat' e 'raio_m'"}), 400

    # Buffer sobre geography: o resultado sai em metros corretos, nao em graus.
    expr = (
        f"ST_Transform(ST_Buffer({PONTO_RAIO}::geography, %s)::geometry, {db.SRID})"
    )
    resultado = _resumo_por_geometria(expr, [lon, lat, metros])
    resultado["tipo_recorte"] = f"raio de {metros:.0f} m"
    resultado["centro"] = {"lon": lon, "lat": lat, "raio_m": metros}

    # Devolve o circulo para o cliente desenhar exatamente o que foi medido.
    resultado["geometria_recorte"] = db.geojson(
        f"SELECT ST_Transform({expr}, %s) AS geom",
        (lon, lat, metros, db.SRID_SAIDA),
    )
    return jsonify(resultado)


@bp.post("/focos-no-recorte")
def focos_no_recorte():
    """Os focos individuais dentro do poligono, para plotar no mapa."""
    corpo = request.get_json(silent=True) or {}
    geometria = corpo.get("geometria")
    if not geometria:
        return jsonify({"erro": "informe 'geometria'"}), 400

    texto = db.geometria_do_geojson(geometria)
    colecao = db.geojson(
        f"""
        SELECT f.id_foco, f.data_hora_gmt, f.satelite, f.risco_fogo, f.frp,
               f.origem_registro,
               ST_Transform(f.geom, %s) AS geom
          FROM foco_calor f
         WHERE ST_Intersects(f.geom, {GEOM_DESENHO})
         LIMIT 5000
        """,
        (db.SRID_SAIDA, texto),
    )
    return jsonify(colecao)
