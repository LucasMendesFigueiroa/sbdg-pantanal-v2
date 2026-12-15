#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
Gera o diagrama entidade-relacionamento em SVG a partir da definicao abaixo,
que espelha sql/schema.sql.

Escrito porque a renderizacao do Mermaid exige baixar o mermaid-cli, o que nao
estava disponivel neste ambiente. O fonte Mermaid equivalente continua em
docs/der.mmd, para quem preferir renderizar por la.

Saida: docs/der.svg  (abra no navegador e exporte como PNG, se quiser der.png)

Uso: python scripts/05_gera_der.py
"""
from __future__ import annotations

import html
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "docs/der.svg"

# (nome, subtitulo, [(coluna, marca)], coluna_x, linha_y)
# marca: 'PK', 'FK', 'UK', 'G' (geometria) ou ''
TABELAS = [
    ("estado", "MultiPolygon · 2", [
        ("sigla", "PK"), ("nome", ""), ("geocodigo", "UK"),
        ("area_km2", ""), ("geom", "G"),
    ], 0, 0),
    ("municipio", "MultiPolygon · 22", [
        ("geocodigo", "PK"), ("nome", ""), ("sigla_uf", "FK"),
        ("area_km2", ""), ("ano_referencia", ""), ("geom", "G"),
    ], 0, 1),
    ("foco_calor", "Point · 8.330", [
        ("id_foco", "PK"), ("data_hora_gmt", ""), ("satelite", "FK"),
        ("cod_municipio", "FK"), ("cod_municipio_src", ""), ("bioma", ""),
        ("dias_sem_chuva", ""), ("precipitacao_mm", ""), ("risco_fogo", ""),
        ("frp", ""), ("geom", "G"),
    ], 0, 2),
    ("satelite", "dominio · 20", [
        ("codigo", "PK"), ("nome", ""), ("programa", ""),
    ], 1, 0),
    ("classe_ocupacao", "dominio · 2", [
        ("codigo", "PK"), ("descricao", ""),
    ], 1, 1),
    ("limite_bioma", "MultiPolygon · 1", [
        ("id", "PK"), ("bioma", ""), ("cd_bioma", ""), ("area_km2", ""),
        ("geom", "G"),
    ], 1, 2),
    ("desmatamento_anual", "MultiPolygon · 37.152", [
        ("id", "PK"), ("uuid", "UK"), ("classe_principal", "FK"),
        ("classe", ""), ("ano", ""), ("data_imagem", ""), ("dia_juliano", ""),
        ("area_km2", ""), ("sigla_uf", ""), ("orbita_ponto", ""), ("cena", ""),
        ("nuvem", ""), ("origem", ""), ("satelite", "FK"), ("sensor", ""),
        ("geom", "G"),
    ], 2, 0),
    ("hidrografia", "MultiPolygon · 35.061", [
        ("id", "PK"), ("uuid", "UK"), ("classe_principal", "FK"),
        ("classe", ""), ("ano", ""), ("data_imagem", ""), ("dia_juliano", ""),
        ("area_km2", ""), ("sigla_uf", ""), ("orbita_ponto", ""), ("cena", ""),
        ("origem", ""), ("satelite", ""), ("sensor", ""), ("geom", "G"),
    ], 2, 1),
    ("unidade_conservacao", "MultiPolygon · 19", [
        ("id", "PK"), ("nome", ""), ("categoria", ""), ("grupo", ""),
        ("esfera", ""), ("ano_criacao", ""), ("geom", "G"),
    ], 3, 0),
    ("terra_indigena", "MultiPolygon · 8", [
        ("id", "PK"), ("codigo_terra", "UK"), ("nome_terra", ""),
        ("etnia", ""), ("fase", ""), ("geom", "G"),
    ], 3, 1),
]

# (tabela_origem, coluna_origem, tabela_destino, coluna_destino, rotulo)
FKS = [
    ("municipio", "sigla_uf", "estado", "sigla", "1:N"),
    ("foco_calor", "cod_municipio", "municipio", "geocodigo", "1:N"),
    ("foco_calor", "satelite", "satelite", "codigo", "1:N"),
    ("desmatamento_anual", "classe_principal", "classe_ocupacao", "codigo", "1:N"),
    ("desmatamento_anual", "satelite", "satelite", "codigo", "1:N"),
    ("hidrografia", "classe_principal", "classe_ocupacao", "codigo", "1:N"),
]

LARG = 232
CAB = 38
LIN = 17
GAP_X = 70
GAP_Y = 46
MARG = 28

COR = {
    "fundo": "#f7f9fb", "borda": "#9fb3c8", "cab": "#2d5f7c",
    "cab_dom": "#6b5b95", "cab_ponto": "#1f7a5a", "texto": "#1a2633",
    "fraco": "#5a6b7c", "pk": "#b8860b", "fk": "#2d5f7c",
    "uk": "#7a5c1f", "geo": "#1f7a5a", "linha": "#7a8fa3",
}


def cor_cabecalho(nome: str, sub: str) -> str:
    if "dominio" in sub:
        return COR["cab_dom"]
    if "Point" in sub:
        return COR["cab_ponto"]
    return COR["cab"]


def main() -> None:
    # posiciona por coluna/linha, empilhando conforme a altura real
    colunas: dict[int, float] = {}
    caixas: dict[str, dict] = {}
    for nome, sub, cols, cx, _cy in TABELAS:
        alt = CAB + len(cols) * LIN + 10
        y = colunas.get(cx, MARG)
        x = MARG + cx * (LARG + GAP_X)
        caixas[nome] = {"x": x, "y": y, "w": LARG, "h": alt,
                        "cols": cols, "sub": sub}
        colunas[cx] = y + alt + GAP_Y

    larg_total = MARG * 2 + 4 * LARG + 3 * GAP_X
    alt_total = max(colunas.values()) + MARG

    p: list[str] = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{larg_total}" '
             f'height="{alt_total}" viewBox="0 0 {larg_total} {alt_total}" '
             f'font-family="Segoe UI, Helvetica, Arial, sans-serif">')
    p.append(f'<rect width="100%" height="100%" fill="white"/>')
    p.append('<defs><marker id="seta" markerWidth="9" markerHeight="9" '
             'refX="8" refY="3" orient="auto">'
             f'<path d="M0,0 L0,6 L8,3 z" fill="{COR["linha"]}"/>'
             '</marker></defs>')

    p.append(f'<text x="{MARG}" y="20" font-size="15" font-weight="600" '
             f'fill="{COR["texto"]}">Supressao de vegetacao nativa e focos de '
             f'calor no bioma Pantanal &#8212; DER</text>')

    # ligacoes primeiro, para ficarem atras das caixas
    for t_o, c_o, t_d, c_d, rot in FKS:
        o, d = caixas[t_o], caixas[t_d]
        i_o = [c[0] for c in o["cols"]].index(c_o)
        i_d = [c[0] for c in d["cols"]].index(c_d)
        y_o = o["y"] + CAB + i_o * LIN + LIN / 2 + 3
        y_d = d["y"] + CAB + i_d * LIN + LIN / 2 + 3
        if o["x"] < d["x"]:
            x_o, x_d = o["x"] + o["w"], d["x"]
        elif o["x"] > d["x"]:
            x_o, x_d = o["x"], d["x"] + d["w"]
        else:
            x_o, x_d = o["x"] + o["w"], d["x"] + d["w"]
        mx = (x_o + x_d) / 2
        p.append(f'<path d="M{x_o},{y_o} C{mx},{y_o} {mx},{y_d} {x_d},{y_d}" '
                 f'fill="none" stroke="{COR["linha"]}" stroke-width="1.3" '
                 f'marker-end="url(#seta)" opacity="0.85"/>')
        p.append(f'<text x="{mx}" y="{(y_o + y_d) / 2 - 3}" font-size="9" '
                 f'fill="{COR["fraco"]}" text-anchor="middle">{rot}</text>')

    # caixas
    for nome, dados in caixas.items():
        x, y, w, h = dados["x"], dados["y"], dados["w"], dados["h"]
        sub = dados["sub"]
        cc = cor_cabecalho(nome, sub)
        p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" '
                 f'fill="{COR["fundo"]}" stroke="{COR["borda"]}" '
                 f'stroke-width="1.2"/>')
        p.append(f'<path d="M{x},{y + 6} a6,6 0 0 1 6,-6 h{w - 12} '
                 f'a6,6 0 0 1 6,6 v{CAB - 6} h-{w} z" fill="{cc}"/>')
        p.append(f'<text x="{x + 10}" y="{y + 16}" font-size="12" '
                 f'font-weight="700" fill="white">'
                 f'{html.escape(nome)}</text>')
        p.append(f'<text x="{x + 10}" y="{y + 30}" font-size="9.5" '
                 f'fill="#dbe7ef">{html.escape(sub)}</text>')

        for i, (col, marca) in enumerate(dados["cols"]):
            ty = y + CAB + i * LIN + 12
            if i % 2 == 0:
                p.append(f'<rect x="{x + 1}" y="{ty - 12}" width="{w - 2}" '
                         f'height="{LIN}" fill="#ffffff" opacity="0.5"/>')
            cor_m = {"PK": COR["pk"], "FK": COR["fk"], "UK": COR["uk"],
                     "G": COR["geo"]}.get(marca, COR["texto"])
            peso = "700" if marca in ("PK", "FK", "G") else "400"
            p.append(f'<text x="{x + 10}" y="{ty}" font-size="10.5" '
                     f'font-family="Consolas, monospace" fill="{COR["texto"]}" '
                     f'font-weight="{peso}">{html.escape(col)}</text>')
            if marca:
                rot = "geom" if marca == "G" else marca
                p.append(f'<text x="{x + w - 10}" y="{ty}" font-size="9" '
                         f'font-weight="700" fill="{cor_m}" '
                         f'text-anchor="end">{rot}</text>')

    # legenda
    ly = alt_total - 10
    itens = [("PK chave primaria", COR["pk"]), ("FK chave estrangeira", COR["fk"]),
             ("UK unica", COR["uk"]), ("geom geometria", COR["geo"])]
    lx = MARG
    for txt, cor in itens:
        p.append(f'<text x="{lx}" y="{ly}" font-size="9.5" fill="{cor}" '
                 f'font-weight="600">{html.escape(txt)}</text>')
        lx += len(txt) * 5.6 + 22
    p.append(f'<text x="{larg_total - MARG}" y="{ly}" font-size="9.5" '
             f'fill="{COR["fraco"]}" text-anchor="end">'
             f'Todas as geometrias em EPSG:4674 (SIRGAS 2000) &#183; '
             f'80.595 feicoes</text>')

    p.append("</svg>")
    SAIDA.write_text("\n".join(p), encoding="utf-8")
    print(f"DER gravado em {SAIDA} ({SAIDA.stat().st_size / 1024:.1f} KB)")
    print(f"{len(TABELAS)} tabelas, {len(FKS)} chaves estrangeiras")


if __name__ == "__main__":
    main()
