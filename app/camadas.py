"""
Camadas do mapa: /api/camadas/<nome>

Cada resposta e uma FeatureCollection recortada pela janela do mapa (bbox) e
simplificada conforme o zoom. Sem isso, `desmatamento_anual` (37.152 poligonos)
e `hidrografia` (35.061) nao cabem em uma resposta utilizavel.

O recorte usa o operador `&&` (caixa envolvente) justamente para cair nos
indices GiST criados em sql/schema.sql.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from . import db

bp = Blueprint("camadas", __name__, url_prefix="/api/camadas")


# -----------------------------------------------------------------------------
# Catalogo. Nenhum nome de tabela ou coluna vem do cliente: o cliente escolhe
# uma CHAVE deste dicionario, e so.
# -----------------------------------------------------------------------------
CATALOGO: dict[str, dict] = {
    "limite_bioma": {
        "tabela": "limite_bioma",
        "colunas": ["id", "bioma", "cd_bioma", "area_km2"],
        "tipo": "poligono",
        "rotulo": "Limite do bioma",
        "simplifica": True,
        # Sem rotulo de proposito: o nome do bioma ja esta no cabecalho, no
        # titulo e na legenda, e a ancora dele cai justamente sobre Corumba --
        # o municipio que lidera todos os rankings da base. Redundancia nao
        # vale o preco de calar a feicao mais importante do mapa.
    },
    "estado": {
        "tabela": "estado",
        "colunas": ["sigla", "nome", "geocodigo",
                    ("area_km2", "area_no_bioma_km2")],
        "tipo": "poligono",
        "rotulo": "Estados (recorte no bioma)",
        "chave": "sigla",
        "aviso": "Recortado pelo limite do bioma: nao e o estado inteiro.",
        "simplifica": True,
        "rotulo_campo": "nome",
        "rotulo_zoom": 5,
    },
    "municipio": {
        "tabela": "municipio",
        "colunas": ["geocodigo", "nome", "sigla_uf",
                    ("area_km2", "area_no_bioma_km2"), "ano_referencia"],
        "tipo": "poligono",
        "rotulo": "Municipios (recorte no bioma)",
        "chave": "geocodigo",
        "aviso": "Recortado pelo limite do bioma: nao e o municipio inteiro. "
                 "Bodoquena aparece com 32 km2 dos seus ~2.500, porque so essa "
                 "parte esta no Pantanal.",
        "simplifica": True,
        "rotulo_campo": "nome",
        "rotulo_zoom": 6,
        "filtros": ["uf", "municipio"],
    },
    "unidade_conservacao": {
        "tabela": "unidade_conservacao",
        "colunas": ["id", "nome", "categoria", "grupo", "esfera", "ano_criacao",
                    "origem_registro"],
        "tipo": "poligono",
        "rotulo": "Unidades de conservacao",
        "simplifica": True,
        "rotulo_campo": "nome",
        "rotulo_zoom": 8,
    },
    "terra_indigena": {
        "tabela": "terra_indigena",
        "colunas": ["id", "codigo_terra", "nome_terra", "etnia", "fase",
                    "origem_registro"],
        "tipo": "poligono",
        "rotulo": "Terras indigenas",
        "simplifica": True,
        "rotulo_campo": "nome_terra",
        "rotulo_zoom": 8,
    },
    "desmatamento_anual": {
        "tabela": "desmatamento_anual",
        "colunas": ["id", "uuid", "ano", "area_km2", "sigla_uf", "classe",
                    "satelite", "sensor", "data_imagem", "origem_registro"],
        "tipo": "poligono",
        "rotulo": "Supressao de vegetacao (PRODES)",
        "simplifica": True,
        "denso": True,
        "filtros": ["ano", "ano_de", "ano_ate", "uf", "municipio"],
    },
    "hidrografia": {
        "tabela": "hidrografia",
        "colunas": ["id", "uuid", "area_km2", "sigla_uf", "origem_registro"],
        "tipo": "poligono",
        "rotulo": "Corpos d'agua",
        "simplifica": True,
        "denso": True,
        "filtros": ["uf"],
    },
    "foco_calor": {
        "tabela": "foco_calor",
        "colunas": ["id_foco", "data_hora_gmt", "satelite", "cod_municipio",
                    "dias_sem_chuva", "precipitacao_mm", "risco_fogo", "frp",
                    "origem_registro"],
        "tipo": "ponto",
        "rotulo": "Focos de calor",
        "simplifica": False,
        "denso": True,
        "filtros": ["data_de", "data_ate", "satelite", "uf", "municipio",
                    "risco_min"],
    },
}

# Teto de feicoes por resposta. Acima disso a resposta vem truncada e o cliente
# e avisado -- melhor um aviso honesto do que o navegador travar.
LIMITE_PADRAO = 4000
LIMITE_MAXIMO = 20000


def casas_por_zoom(zoom: int) -> int:
    """
    Casas decimais da coordenada na resposta.

    Em zoom distante a sexta casa (10 cm) e desperdicio puro: um pixel de tela
    cobre centenas de metros. Baixar para 4 casas (11 m) nao muda o desenho e
    corta a resposta quase pela metade.
    """
    if zoom <= 8:
        return 4
    if zoom <= 11:
        return 5
    return 6


def limite_por_zoom(zoom: int, limite_pedido: int, denso: bool) -> int:
    """
    Teto de feicoes. Em zoom distante, milhares de poligonos minusculos viram
    um borrao: nao ha o que ver, so o que transferir. Como a ordenacao e por
    area decrescente, o que sobra e justamente o que se enxerga.
    """
    if not denso:
        return limite_pedido
    if zoom <= 7:
        return min(limite_pedido, 2000)
    if zoom <= 9:
        return min(limite_pedido, 3000)
    return limite_pedido


def tolerancia_por_zoom(zoom: int) -> float:
    """
    Tolerancia de ST_SimplifyPreserveTopology, em GRAUS (os dados estao em
    coordenadas geograficas).

    A referencia: no equador 1 grau ~ 111 km, entao 0.01 grau ~ 1,1 km. A
    tolerancia e calibrada para ficar abaixo de um pixel de tela em cada zoom,
    de modo que a simplificacao nao seja visivel.
    """
    escala = {
        0: 0.08, 1: 0.08, 2: 0.08, 3: 0.08, 4: 0.05, 5: 0.03,
        6: 0.015, 7: 0.008, 8: 0.004, 9: 0.002, 10: 0.001,
        11: 0.0005, 12: 0.00025,
    }
    if zoom >= 13:
        return 0.0
    return escala.get(zoom, 0.08)


# -----------------------------------------------------------------------------
# Montagem dos filtros
# -----------------------------------------------------------------------------
def monta_filtros(nome: str, args) -> tuple[list[str], list]:
    """
    Traduz os parametros da URL em condicoes SQL com parametros ligados.
    Devolve (condicoes, valores). So aceita os filtros declarados no catalogo.
    """
    permitidos = set(CATALOGO[nome].get("filtros", []))
    condicoes: list[str] = []
    valores: list = []

    def pega(chave):
        v = args.get(chave)
        return v if v not in (None, "") else None

    if "ano" in permitidos and (v := pega("ano")):
        condicoes.append("t.ano = %s")
        valores.append(int(v))

    if "ano_de" in permitidos and (v := pega("ano_de")):
        condicoes.append("t.ano >= %s")
        valores.append(int(v))

    if "ano_ate" in permitidos and (v := pega("ano_ate")):
        condicoes.append("t.ano <= %s")
        valores.append(int(v))

    if "uf" in permitidos and (v := pega("uf")):
        coluna = "t.sigla" if nome == "estado" else "t.sigla_uf"
        condicoes.append(f"{coluna} = %s")
        valores.append(v.upper()[:2])

    if "municipio" in permitidos and (v := pega("municipio")):
        if nome == "municipio":
            condicoes.append("t.geocodigo = %s")
            valores.append(v[:7])
        elif nome == "foco_calor":
            condicoes.append("t.cod_municipio = %s")
            valores.append(v[:7])
        else:
            # Poligonos cruzam divisas: a relacao com municipio e ESPACIAL,
            # nao chave estrangeira. Ver DICIONARIO.md B.5.
            condicoes.append(
                "EXISTS (SELECT 1 FROM municipio m "
                "         WHERE m.geocodigo = %s AND ST_Intersects(t.geom, m.geom))"
            )
            valores.append(v[:7])

    if "data_de" in permitidos and (v := pega("data_de")):
        condicoes.append("t.data_hora_gmt >= %s::timestamp")
        valores.append(v)

    if "data_ate" in permitidos and (v := pega("data_ate")):
        # Data inclusiva: o usuario que escolhe "31/10" espera o dia inteiro.
        condicoes.append("t.data_hora_gmt < (%s::date + 1)")
        valores.append(v)

    if "satelite" in permitidos and (v := pega("satelite")):
        condicoes.append("t.satelite = %s")
        valores.append(v)

    if "risco_min" in permitidos and (v := pega("risco_min")):
        condicoes.append("t.risco_fogo >= %s")
        valores.append(float(v))

    return condicoes, valores


def condicao_bbox(args) -> tuple[str | None, list]:
    """Recorte pela janela do mapa, em WGS 84 (como o Leaflet informa)."""
    bbox = args.get("bbox")
    if not bbox:
        return None, []
    try:
        xmin, ymin, xmax, ymax = (float(p) for p in bbox.split(","))
    except ValueError:
        return None, []
    # && usa a caixa envolvente e cai no indice GiST.
    condicao = (
        "t.geom && ST_Transform("
        "    ST_MakeEnvelope(%s, %s, %s, %s, %s), %s)"
    )
    return condicao, [xmin, ymin, xmax, ymax, db.SRID_SAIDA, db.SRID]


# -----------------------------------------------------------------------------
# Rotas
# -----------------------------------------------------------------------------
@bp.get("/")
def lista_camadas():
    """Catalogo das camadas, para o cliente montar o controle de camadas."""
    return jsonify({
        nome: {
            "rotulo": cfg["rotulo"],
            "tipo": cfg["tipo"],
            "denso": cfg.get("denso", False),
            "filtros": cfg.get("filtros", []),
            "aviso": cfg.get("aviso"),
            "rotulo_campo": cfg.get("rotulo_campo"),
            "rotulo_zoom": cfg.get("rotulo_zoom"),
        }
        for nome, cfg in CATALOGO.items()
    })


@bp.get("/<nome>/extensao/<chave>")
def extensao(nome: str, chave: str):
    """Envolvente de UMA feicao, para o mapa poder voar ate ela.

    Existe por um motivo concreto: no zoom inicial, Rondonopolis ocupa 2,7 x
    5,4 pixels e Juscimeira, 4,8 x 4,7 -- tamanhos que ninguem acha na tela.
    Escolher o municipio no filtro passou a enquadra-lo, e sem isso as feicoes
    pequenas eram inalcancaveis na pratica.

    ST_Extent no banco; o cliente so recebe quatro numeros.
    """
    cfg = CATALOGO.get(nome)
    if cfg is None:
        return jsonify({"erro": f"camada desconhecida: {nome}"}), 404

    coluna = cfg.get("chave")
    if not coluna:
        return jsonify({"erro": f"camada sem chave de busca: {nome}"}), 400

    linha = db.linhas(
        f"""SELECT ST_XMin(e) AS oeste, ST_YMin(e) AS sul,
                   ST_XMax(e) AS leste, ST_YMax(e) AS norte
              FROM (SELECT ST_Extent(ST_Transform(geom, {db.SRID_SAIDA})) AS e
                      FROM {cfg['tabela']} WHERE {coluna} = %s) AS t
             WHERE e IS NOT NULL""",
        (chave,),
    )
    if not linha:
        return jsonify({"erro": "feicao nao encontrada"}), 404

    return jsonify({"camada": nome, "chave": chave, **linha[0]})


@bp.get("/<nome>")
def camada(nome: str):
    cfg = CATALOGO.get(nome)
    if cfg is None:
        return jsonify({"erro": f"camada desconhecida: {nome}"}), 404

    try:
        zoom = int(request.args.get("zoom", 7))
        limite = min(int(request.args.get("limite", LIMITE_PADRAO)), LIMITE_MAXIMO)
    except ValueError:
        return jsonify({"erro": "zoom e limite devem ser inteiros"}), 400

    limite = limite_por_zoom(zoom, limite, cfg.get("denso", False))

    condicoes, valores = monta_filtros(nome, request.args)
    cond_bbox, val_bbox = condicao_bbox(request.args)
    if cond_bbox:
        condicoes.append(cond_bbox)
        valores.extend(val_bbox)

    onde = (" WHERE " + " AND ".join(condicoes)) if condicoes else ""

    # Quantas feicoes atendem ao filtro, antes do corte pelo limite.
    total = db.valor(
        f"SELECT count(*) FROM {cfg['tabela']} AS t{onde}", tuple(valores)
    )

    tolerancia = tolerancia_por_zoom(zoom) if cfg["simplifica"] else 0.0

    # Uma coluna pode vir como par (origem, apelido). Serve para nomear no
    # cliente aquilo que a coluna de fato contem: em municipio e estado,
    # area_km2 e a area DENTRO DO BIOMA, nao a area do municipio -- a origem
    # do INPE ja publica essas camadas recortadas pelo limite do Pantanal.
    def _par(c):
        return c if isinstance(c, tuple) else (c, c)

    colunas = ", ".join(f"t.{o} AS {a}" for o, a in map(_par, cfg["colunas"]))
    nomes_colunas = ", ".join(a for _, a in map(_par, cfg["colunas"]))

    # Ancora do rotulo, calculada NO BANCO com ST_PointOnSurface.
    #
    # Nao serve usar o centro da caixa envolvente (o que o Leaflet daria de
    # graca): municipios do Pantanal sao bem concavos -- Corumba tem a forma de
    # um L -- e o centro da caixa cai FORA do poligono, deixando o nome boiando
    # sobre o vizinho. ST_PointOnSurface garante um ponto dentro da feicao.
    #
    # O ponto sai da geometria ORIGINAL, nao da simplificada, porque a
    # simplificacao e so para desenho.
    rotulo_campo = cfg.get("rotulo_campo")
    expr_rotulo = ""
    if rotulo_campo:
        expr_rotulo = (
            f", ST_X(ST_Transform(ST_PointOnSurface(f.geom), {db.SRID_SAIDA}))"
            " AS _rot_lon"
            f", ST_Y(ST_Transform(ST_PointOnSurface(f.geom), {db.SRID_SAIDA}))"
            " AS _rot_lat"
        )

    # Ordenar as densas priorizando registros inseridos pelo usuario (para que
    # feicoes pequenas recem-adicionadas nao sumam sob truncamento em zoom
    # distante) e depois por area decrescente / data recente.
    ordem = ""
    if cfg.get("denso"):
        if "area_km2" in cfg["colunas"]:
            ordem = " ORDER BY (t.origem_registro = 'USUARIO') DESC, t.area_km2 DESC"
        elif "origem_registro" in cfg["colunas"]:
            ordem = " ORDER BY (t.origem_registro = 'USUARIO') DESC, t.data_hora_gmt DESC"

    # ATENCAO -- a simplificacao fica do lado de FORA da subconsulta, e isso
    # nao e estilo: e desempenho.
    #
    # Com ST_SimplifyPreserveTopology no mesmo SELECT do ORDER BY ... LIMIT, o
    # PostgreSQL projeta a coluna antes de ordenar, ou seja, simplifica as
    # 35.005 geometrias da hidrografia para depois jogar fora 33.005. Medido:
    # 1.598 ms. Filtrando e limitando primeiro, a simplificacao roda so nas
    # linhas que vao mesmo para a resposta.
    if tolerancia > 0:
        # Por que ST_Simplify e nao ST_SimplifyPreserveTopology.
        #
        # O preserva-topologia e o certo para gravar no banco, porque nao
        # produz auto-intersecao -- e o schema exige ST_IsValid. Mas aqui a
        # geometria e DESCARTAVEL: serve para desenhar e nunca volta para
        # nenhuma tabela. Medido nas 2.000 maiores feicoes da hidrografia:
        # 1.653 ms com preserva-topologia contra 151 ms com ST_Simplify, 10x.
        #
        # O risco e cosmetico e sub-pixel: a tolerancia e calibrada abaixo de
        # um pixel de tela, e no zoom >= 13 ela e zero, isto e, no zoom em que
        # um artefato seria visivel nao ha simplificacao nenhuma. O terceiro
        # argumento (preserveCollapsed) evita que feicoes pequenas sumam.
        expr_geom = "ST_Transform(ST_Simplify(f.geom, %s, true), %s) AS geom"
        valores_geom = [tolerancia, db.SRID_SAIDA]
    else:
        expr_geom = "ST_Transform(f.geom, %s) AS geom"
        valores_geom = [db.SRID_SAIDA]

    selecao = f"""
        SELECT {nomes_colunas}, {expr_geom}{expr_rotulo}
          FROM (
                SELECT {colunas}, t.geom
                  FROM {cfg['tabela']} AS t
                  {onde}
                  {ordem}
                 LIMIT %s
               ) AS f
    """
    # Ordem dos parametros: primeiro os da geometria (SELECT externo), depois
    # os do WHERE e o limite, que estao na subconsulta.
    parametros = tuple(valores_geom + valores + [limite])

    colecao = db.geojson(selecao, parametros, casas=casas_por_zoom(zoom))
    colecao["metadados"] = {
        "camada": nome,
        "rotulo": cfg["rotulo"],
        "total_no_filtro": total,
        "retornadas": len(colecao.get("features", [])),
        "truncada": bool(total and total > limite),
        "limite": limite,
        "zoom": zoom,
        "tolerancia_simplificacao_graus": tolerancia,
        "casas_decimais": casas_por_zoom(zoom),
    }
    return jsonify(colecao)
