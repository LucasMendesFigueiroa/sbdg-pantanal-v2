#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
Gera o esquema conceitual OMT-G da base, em SVG.

NOTACAO
-------
Os simbolos deste diagrama foram extraidos das figuras do PDF 7 da disciplina
("Modelagem de Banco de Dados Geograficos - Modelo OMT-G") e reproduzidos aqui:

  Classe georreferenciada ... caixa com celula quadrada no canto superior
                              esquerdo, onde fica o icone da representacao
  Classe convencional ....... caixa UML simples, sem celula de icone
  Geo-campo/Subdiv. Planar .. celulas irregulares (linhas sinuosas)
  Geo-objeto/Poligono ....... quadrado vazado
  Geo-objeto/Ponto .......... estrela vazada
  Associacao simples ........ linha solida, rotulo com seta de leitura
  Rel. espacial topologico .. linha tracejada, rotulo com seta de leitura
  Agregacao espacial ........ losango vazado (no lado do TODO) + tracejado
  Cardinalidade ............. notacao UML: 1, 0..1, 1..*, 0..*

Chaves estrangeiras NAO aparecem: sao artefato do mapeamento para o modelo
fisico (aula 10, etapa E3), nao do esquema conceitual. Elas estao em
docs/der.svg e em docs/mapeamento_conceitual_fisico.md.

Saida: docs/omtg.svg

Uso: python scripts/06_gera_omtg.py
"""
from __future__ import annotations

import html
import math
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "docs/omtg.svg"

LARG_CX = 230     # largura da caixa de classe
CAB = 30          # altura da faixa do nome (e lado da celula do icone)
LIN = 18          # altura de cada linha de atributo
PAD = 10          # folga no fim do compartimento de atributos

LARGURA, ALTURA = 1270, 1230

# nome -> (x, y, representacao, [(atributo, marca)])
# representacao: 'subdivisao' | 'poligono' | 'ponto' | 'convencional'
# marca: 'pk' (identificador) | 'der' (derivado) | ''
CLASSES = {
    "estado": (60, 100, "subdivisao", [
        ("sigla", "pk"), ("nome", ""), ("geocodigo", ""), ("area_km2", "der"),
    ]),
    "municipio": (520, 100, "subdivisao", [
        ("geocodigo", "pk"), ("nome", ""), ("sigla_uf", ""),
        ("area_km2", "der"), ("ano_referencia", ""),
    ]),
    "limite_bioma": (980, 100, "poligono", [
        ("id", "pk"), ("bioma", ""), ("cd_bioma", ""), ("area_km2", ""),
    ]),
    "foco_calor": (60, 340, "ponto", [
        ("id_foco", "pk"), ("data_hora_gmt", ""), ("satelite", ""),
        ("cod_municipio", ""), ("bioma", ""), ("dias_sem_chuva", ""),
        ("precipitacao_mm", ""), ("risco_fogo", ""), ("frp", ""),
    ]),
    "desmatamento_anual": (520, 340, "poligono", [
        ("id", "pk"), ("uuid", ""), ("classe_principal", ""), ("classe", ""),
        ("ano", ""), ("data_imagem", ""), ("area_km2", ""), ("sigla_uf", ""),
        ("satelite", ""), ("sensor", ""),
    ]),
    "hidrografia": (980, 340, "poligono", [
        ("id", "pk"), ("uuid", ""), ("classe_principal", ""), ("ano", ""),
        ("area_km2", ""), ("satelite", ""),
    ]),
    "satelite": (60, 640, "convencional", [
        ("codigo", "pk"), ("nome", ""), ("programa", ""),
    ]),
    "classe_ocupacao": (520, 640, "convencional", [
        ("codigo", "pk"), ("descricao", ""),
    ]),
    "unidade_conservacao": (980, 640, "poligono", [
        ("id", "pk"), ("nome", ""), ("categoria", ""), ("grupo", ""),
        ("esfera", ""), ("ano_criacao", ""),
    ]),
    "terra_indigena": (980, 840, "poligono", [
        ("id", "pk"), ("codigo_terra", ""), ("nome_terra", ""),
        ("etnia", ""), ("fase", ""),
    ]),
}

# (tipo, rotulo, pontos, card_inicio, card_fim, xy_rotulo, direcao_seta, todo)
# tipo: 'simples' | 'topologico' | 'agregacao'
# todo: ponta da linha (0 = inicio, 1 = fim) onde vai o losango da agregacao
RELACOES = [
    ("simples", "pertence a",
     [(520, 166), (290, 166)], "1..*", "1", (360, 150), "L", None),

    ("agregacao", "compoe",
     [(750, 166), (980, 166)], "1..*", "1", (812, 150), "R", 1),

    ("simples", "registrado em",
     [(175, 340), (175, 290), (560, 290), (560, 230)],
     "0..*", "1", (300, 278), "R", None),

    ("simples", "detectado por",
     [(175, 542), (175, 640)], "0..*", "1", (186, 596), "D", None),

    ("simples", "imageado por",
     [(600, 560), (600, 600), (380, 600), (380, 687), (290, 687)],
     "0..*", "0..1", (430, 586), "L", None),

    ("simples", "classificado",
     [(680, 560), (680, 640)], "0..*", "1", (690, 604), "D", None),

    ("simples", "classificado",
     [(1095, 488), (1095, 600), (720, 600), (720, 640)],
     "0..*", "1", (880, 588), "L", None),

    ("topologico", "intersects",
     [(700, 340), (700, 230)], "0..*", "0..*", (712, 292), "U", None),

    ("topologico", "within",
     [(290, 460), (430, 460), (430, 820), (1095, 820), (1095, 788)],
     "0..*", "0..*", (700, 808), "R", None),

    ("topologico", "intersects",
     [(750, 520), (865, 520), (865, 900), (980, 900)],
     "0..*", "0..*", (876, 700), "D", None),

    ("topologico", "dwithin 1km",
     [(750, 390), (980, 390)], "0..*", "0..*", (800, 378), "R", None),
]

PRETO = "#000000"
FONTE = "Arial, Helvetica, sans-serif"


def esc(t: str) -> str:
    return html.escape(t, quote=True)


# ---------------------------------------------------------------- icones ----

def icone(rep: str, x: float, y: float, lado: float) -> str:
    """Desenha o icone da representacao dentro da celula (x, y, lado)."""
    p = lado * 0.18
    x0, y0 = x + p, y + p
    x1, y1 = x + lado - p, y + lado - p
    w, h = x1 - x0, y1 - y0

    if rep == "poligono":
        return (f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" '
                f'height="{h:.1f}" fill="none" stroke="{PRETO}" '
                f'stroke-width="1.4"/>')

    if rep == "ponto":
        cx, cy = x + lado / 2, y + lado / 2
        re_, ri = w / 2, w / 2 * 0.40
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            r = re_ if k % 2 == 0 else ri
            pts.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
        return (f'<polygon points="{" ".join(pts)}" fill="none" '
                f'stroke="{PRETO}" stroke-width="1.3" stroke-linejoin="round"/>')

    if rep == "subdivisao":
        # celulas irregulares: linhas sinuosas que dividem o quadro em regioes,
        # como na figura de "Subdivisao planar" do PDF 7
        divisoes = (
            # fronteira sinuosa de cima a baixo
            [(0.17, 0.00), (0.31, 0.20), (0.21, 0.40), (0.34, 0.56),
             (0.19, 0.72), (0.30, 0.88), (0.25, 1.00)],
            # fronteira da regiao superior ate a borda direita
            [(0.27, 0.37), (0.46, 0.25), (0.63, 0.35), (0.81, 0.20),
             (1.00, 0.27)],
            # fronteira da regiao inferior ate a borda direita
            [(0.23, 0.74), (0.45, 0.88), (0.66, 0.74), (0.83, 0.85),
             (1.00, 0.78)],
        )
        tracos = []
        for pontos in divisoes:
            d = " ".join(f"{x0 + a * w:.1f},{y0 + b * h:.1f}" for a, b in pontos)
            tracos.append(f'<polyline points="{d}" fill="none" '
                          f'stroke="{PRETO}" stroke-width="1.15" '
                          f'stroke-linejoin="round" stroke-linecap="round"/>')
        return (f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" '
                f'height="{h:.1f}" fill="none" stroke="{PRETO}" '
                f'stroke-width="1.15"/>' + "".join(tracos))
    return ""


def chave(x: float, y: float) -> str:
    """Glifo de identificador (PK), como o das figuras do PDF 7."""
    return (f'<g stroke="{PRETO}" stroke-width="1.1" fill="none">'
            f'<circle cx="{x + 3:.1f}" cy="{y:.1f}" r="2.6"/>'
            f'<path d="M {x + 5.6:.1f} {y:.1f} H {x + 11.5:.1f}"/>'
            f'<path d="M {x + 8.4:.1f} {y:.1f} V {y + 3:.1f}"/>'
            f'<path d="M {x + 11:.1f} {y:.1f} V {y + 3.4:.1f}"/>'
            f'</g>')


# ---------------------------------------------------------------- classes ---

def altura_classe(nome: str) -> float:
    return CAB + len(CLASSES[nome][3]) * LIN + PAD


def caixa(nome: str) -> str:
    x, y, rep, atrs = CLASSES[nome]
    h = altura_classe(nome)
    geo = rep != "convencional"
    partes = [
        f'<rect x="{x}" y="{y}" width="{LARG_CX}" height="{h:.1f}" '
        f'fill="#ffffff" stroke="{PRETO}" stroke-width="1.6"/>',
        f'<line x1="{x}" y1="{y + CAB}" x2="{x + LARG_CX}" y2="{y + CAB}" '
        f'stroke="{PRETO}" stroke-width="1.6"/>',
    ]
    if geo:
        partes.append(
            f'<line x1="{x + CAB}" y1="{y}" x2="{x + CAB}" y2="{y + CAB}" '
            f'stroke="{PRETO}" stroke-width="1.6"/>')
        partes.append(icone(rep, x, y, CAB))
        cx_nome = x + CAB + (LARG_CX - CAB) / 2
    else:
        cx_nome = x + LARG_CX / 2

    partes.append(
        f'<text x="{cx_nome:.1f}" y="{y + CAB / 2 + 4.5:.1f}" '
        f'text-anchor="middle" font-family="{FONTE}" font-size="13" '
        f'font-weight="bold" fill="{PRETO}">{esc(nome)}</text>')

    ty = y + CAB + 13
    for atr, marca in atrs:
        if marca == "pk":
            partes.append(chave(x + 9, ty - 4))
        rotulo = ("/" + atr) if marca == "der" else atr
        partes.append(
            f'<text x="{x + 24:.1f}" y="{ty:.1f}" font-family="{FONTE}" '
            f'font-size="11.5" fill="{PRETO}">{esc(rotulo)}</text>')
        ty += LIN
    return "".join(partes)


# ------------------------------------------------------------ ligacoes ------

def seta(x: float, y: float, direcao: str, tam: float = 9) -> str:
    """Seta solida de leitura do rotulo."""
    d = {"L": (-1, 0), "R": (1, 0), "U": (0, -1), "D": (0, 1)}[direcao]
    hx, hy = x + d[0] * tam, y + d[1] * tam
    px, py = -d[1], d[0]
    a = f"{hx:.1f},{hy:.1f}"
    b = f"{hx - d[0] * 5 + px * 3.2:.1f},{hy - d[1] * 5 + py * 3.2:.1f}"
    c = f"{hx - d[0] * 5 - px * 3.2:.1f},{hy - d[1] * 5 - py * 3.2:.1f}"
    return (f'<line x1="{x - d[0] * tam:.1f}" y1="{y - d[1] * tam:.1f}" '
            f'x2="{hx:.1f}" y2="{hy:.1f}" stroke="{PRETO}" stroke-width="1.6"/>'
            f'<polygon points="{a} {b} {c}" fill="{PRETO}"/>')


def losango(pa: tuple, pb: tuple) -> tuple:
    """Losango vazado encostado em pa, no sentido de pa para pb.
    Devolve (svg, ponto_onde_a_linha_recomeca)."""
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    comp, meia = 18.0, 7.0
    cx, cy = pa[0] + ux * comp / 2, pa[1] + uy * comp / 2
    px, py = -uy, ux
    pts = [
        (pa[0], pa[1]),
        (cx + px * meia / 2, cy + py * meia / 2),
        (pa[0] + ux * comp, pa[1] + uy * comp),
        (cx - px * meia / 2, cy - py * meia / 2),
    ]
    d = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    return (f'<polygon points="{d}" fill="#ffffff" stroke="{PRETO}" '
            f'stroke-width="1.6"/>', (pa[0] + ux * comp, pa[1] + uy * comp))


def cardinalidade(pa: tuple, pb: tuple, texto: str) -> str:
    """Rotulo de cardinalidade junto a pa, deslocado para fora da linha."""
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    x = pa[0] + ux * 16 - uy * 9
    y = pa[1] + uy * 16 + ux * 9
    return (f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" '
            f'font-family="{FONTE}" font-size="11" fill="{PRETO}">'
            f'{esc(texto)}</text>')


def ligacao(rel: tuple) -> str:
    tipo, rotulo, pts, c0, c1, rxy, dirs, todo = rel
    pts = [tuple(p) for p in pts]
    partes = []
    pontos = list(pts)

    if tipo == "agregacao":
        if todo == 1:
            svg, novo = losango(pontos[-1], pontos[-2])
            pontos[-1] = novo
        else:
            svg, novo = losango(pontos[0], pontos[1])
            pontos[0] = novo
        partes.append(svg)

    traco = ' stroke-dasharray="7 5"' if tipo in ("topologico", "agregacao") else ""
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pontos)
    partes.append(f'<polyline points="{d}" fill="none" stroke="{PRETO}" '
                  f'stroke-width="1.6"{traco}/>')

    partes.append(cardinalidade(pts[0], pts[1], c0))
    partes.append(cardinalidade(pts[-1], pts[-2], c1))

    rx, ry = rxy
    partes.append(seta(rx, ry, dirs))
    if dirs in ("L", "R"):
        tx, ty, anc = rx, ry - 11, "middle"
    else:
        tx, ty, anc = rx + 14, ry + 4, "start"
    partes.append(
        f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anc}" '
        f'font-family="{FONTE}" font-size="11.5" font-style="italic" '
        f'fill="{PRETO}">{esc(rotulo)}</text>')
    return "".join(partes)


# ------------------------------------------------------------- legenda ------

def legenda() -> str:
    x0, y0 = 60, 1010
    larg, alt = 1150, 180
    p = [f'<rect x="{x0}" y="{y0}" width="{larg}" height="{alt}" fill="none" '
         f'stroke="{PRETO}" stroke-width="1" stroke-dasharray="3 3"/>',
         f'<text x="{x0 + 14}" y="{y0 + 22}" font-family="{FONTE}" '
         f'font-size="12" font-weight="bold" fill="{PRETO}">Legenda '
         f'(notacao reproduzida das figuras do PDF 7 da disciplina)</text>']

    # coluna 1: representacoes
    cx, cy = x0 + 16, y0 + 40
    for rep, txt in (("subdivisao", "Geo-campo · Subdivisao Planar"),
                     ("poligono", "Geo-objeto · Poligono"),
                     ("ponto", "Geo-objeto · Ponto")):
        p.append(f'<rect x="{cx}" y="{cy}" width="24" height="24" fill="none" '
                 f'stroke="{PRETO}" stroke-width="1.4"/>')
        p.append(icone(rep, cx, cy, 24))
        p.append(f'<text x="{cx + 34}" y="{cy + 16}" font-family="{FONTE}" '
                 f'font-size="11.5" fill="{PRETO}">{esc(txt)}</text>')
        cy += 34
    p.append(f'<rect x="{cx}" y="{cy}" width="24" height="24" fill="none" '
             f'stroke="{PRETO}" stroke-width="1.4"/>')
    p.append(f'<text x="{cx + 34}" y="{cy + 16}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Classe convencional '
             f'(sem celula de icone)</text>')

    # coluna 2: ligacoes
    cx, cy = x0 + 420, y0 + 48
    p.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + 56}" y2="{cy}" '
             f'stroke="{PRETO}" stroke-width="1.6"/>')
    p.append(f'<text x="{cx + 66}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Associacao simples</text>')
    cy += 34
    p.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + 56}" y2="{cy}" '
             f'stroke="{PRETO}" stroke-width="1.6" stroke-dasharray="7 5"/>')
    p.append(f'<text x="{cx + 66}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Relacionamento espacial '
             f'topologico</text>')
    cy += 34
    svg, novo = losango((cx, cy), (cx + 56, cy))
    p.append(svg)
    p.append(f'<line x1="{novo[0]:.1f}" y1="{cy}" x2="{cx + 56}" y2="{cy}" '
             f'stroke="{PRETO}" stroke-width="1.6" stroke-dasharray="7 5"/>')
    p.append(f'<text x="{cx + 66}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Agregacao espacial '
             f'(losango no lado do todo)</text>')
    cy += 34
    p.append(seta(cx + 20, cy, "R"))
    p.append(f'<text x="{cx + 66}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Sentido de leitura do '
             f'rotulo</text>')

    # coluna 3: convencoes
    cx, cy = x0 + 830, y0 + 48
    p.append(chave(cx, cy - 4))
    p.append(f'<text x="{cx + 20}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Identificador da classe</text>')
    cy += 30
    p.append(f'<text x="{cx}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">/atributo — derivado '
             f'(calculado)</text>')
    cy += 30
    p.append(f'<text x="{cx}" y="{cy + 4}" font-family="{FONTE}" '
             f'font-size="11.5" fill="{PRETO}">Cardinalidade UML: 1, 0..1, '
             f'1..*, 0..*</text>')
    cy += 30
    for linha in ("Chaves estrangeiras nao aparecem no esquema",
                  "conceitual: surgem no mapeamento (aula 10, E3).",
                  "Ver docs/der.svg e mapeamento_conceitual_fisico.md."):
        p.append(f'<text x="{cx}" y="{cy + 4}" font-family="{FONTE}" '
                 f'font-size="10.5" fill="#444444">{esc(linha)}</text>')
        cy += 15
    return "".join(p)


def main() -> None:
    partes = [
        f'<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARGURA}" '
        f'height="{ALTURA}" viewBox="0 0 {LARGURA} {ALTURA}">',
        f'<rect width="{LARGURA}" height="{ALTURA}" fill="#ffffff"/>',
        f'<text x="{LARGURA / 2}" y="44" text-anchor="middle" '
        f'font-family="{FONTE}" font-size="19" font-weight="bold" '
        f'fill="{PRETO}">Esquema conceitual OMT-G — supressao de '
        f'vegetacao nativa e focos de calor no Pantanal</text>',
        f'<text x="{LARGURA / 2}" y="68" text-anchor="middle" '
        f'font-family="{FONTE}" font-size="12" fill="#444444">'
        f'CSI803 · Banco de Dados Geograficos · UFOP/DECSI '
        f'· 10 classes · 6 associacoes simples · '
        f'1 agregacao espacial · 4 relacionamentos espaciais '
        f'topologicos · atributos principais (lista completa no '
        f'DICIONARIO.md)</text>',
    ]
    for rel in RELACOES:
        partes.append(ligacao(rel))
    for nome in CLASSES:
        partes.append(caixa(nome))
    partes.append(legenda())
    partes.append("</svg>")

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text("\n".join(partes), encoding="utf-8")
    print("gerado:", SAIDA)
    print("classes:", len(CLASSES), " ligacoes:", len(RELACOES))


if __name__ == "__main__":
    main()
