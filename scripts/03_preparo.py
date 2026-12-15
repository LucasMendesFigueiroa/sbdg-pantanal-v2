#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
E3 - Preparo: le os shapefiles do TerraBrasilis e os CSV de focos de calor e
     consolida tudo em dados/tratados/pantanal.gpkg (EPSG:4674, UTF-8).

Implementado em Python puro (apenas biblioteca padrao) porque a maquina de
desenvolvimento nao tem GDAL/OGR. O resultado e um GeoPackage valido, que o
ogr2ogr importa normalmente no PostGIS.

SRC (ver R-4 do plano):
  - As 5 camadas auxiliares trazem .prj com AUTHORITY["EPSG","4674"].
  - As 2 camadas do PRODES trazem .prj no estilo ESRI (GCS_SIRGAS_2000) SEM
    codigo EPSG. O datum e o mesmo, entao o 4674 e ATRIBUIDO, nunca
    reprojetado. Cada caso e registrado em docs/log_preparo.txt.
  - Os focos de calor vem em lat/lon WGS 84. A diferenca entre WGS 84 e
    SIRGAS 2000 no Brasil e subcentimetrica, muito abaixo da precisao do dado
    (pixel de 375 m a 2 km), entao as coordenadas sao adotadas como 4674 sem
    transformacao de datum, e isso fica documentado.

Saneamento feito aqui (estrutural):
  - aneis degenerados (< 4 vertices ou area zero) descartados;
  - aneis fechados e reorientados para a convencao OGC;
  - aneis agrupados em MULTIPOLYGON (externo + buracos);
  - geometrias nulas ou vazias descartadas e contabilizadas.
Saneamento topologico (auto-intersecoes) fica para ST_MakeValid em
sql/carga.sql, que e onde ha uma biblioteca geometrica de verdade.

Uso: python scripts/03_preparo.py
"""
from __future__ import annotations

import csv
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from lib_geopackage import GeoPackage, geom_gpkg          # noqa: E402
from lib_shapefile import (Shapefile, bbox_de_poligonos,  # noqa: E402
                           wkb_multipoligono, wkb_ponto)

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "dados/brutos/terrabrasilis/extraidos"
FOCOS = RAIZ / "dados/brutos/queimadas"
TRATADOS = RAIZ / "dados/tratados"
SAIDA = TRATADOS / "pantanal.gpkg"
SAIDA_HIDRO = TRATADOS / "pantanal_hidrografia.gpkg"
LOG = RAIZ / "docs/log_preparo.txt"
SRID = 4674

# A hidrografia vai para um GeoPackage proprio: juntas, as camadas passariam
# de 96 MB, perto demais do limite de 100 MB por arquivo do GitHub (R-3 do
# plano). Separadas, cada arquivo fica com folga confortavel.

# camada -> (padrao do shapefile, descricao)
CAMADAS = [
    ("estado", "states_pantanal_biome",
     "Unidades da federacao com area no bioma Pantanal"),
    ("municipio", "municipalities_pantanal_biome",
     "Municipios com area no bioma Pantanal"),
    ("limite_bioma", "biome_border",
     "Limite oficial do bioma Pantanal"),
    ("unidade_conservacao", "conservation_units_pantanal_biome",
     "Unidades de conservacao no bioma Pantanal"),
    ("terra_indigena", "indigenous_area_pantanal_biome",
     "Areas indigenas no bioma Pantanal"),
    ("desmatamento_anual", "yearly_deforestation",
     "PRODES: incremento anual na supressao da vegetacao nativa"),
]

CAMADAS_HIDRO = [
    ("hidrografia", "hydrography",
     "Mascara de corpos de agua do PRODES (poligonos, nao linhas)"),
]

# Mapeia o tipo dBASE para o tipo de coluna no SQLite/GeoPackage
TIPO_SQLITE = {"C": "TEXT", "N": "NUMERIC", "F": "REAL",
               "D": "TEXT", "L": "INTEGER"}

relatorio: list[str] = []


def log(msg: str = "") -> None:
    print(msg, flush=True)
    relatorio.append(msg)


def valor_sqlite(v):
    """Converte o valor lido do dBASE para algo que o sqlite3 aceite."""
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, bool):
        return int(v)
    return v


def converte_camada(gpkg: GeoPackage, destino: str, padrao: str,
                    descricao: str) -> dict:
    """Le um shapefile e grava a camada correspondente no GeoPackage."""
    achados = sorted(BRUTOS.glob(f"*{padrao}*.shp"))
    if not achados:
        log(f"   !! NAO ENCONTRADO: padrao '{padrao}'")
        return {"camada": destino, "erro": "shapefile nao encontrado"}
    caminho = achados[0]

    with Shapefile(caminho.with_suffix("")) as shp:
        epsg = shp.epsg_declarado
        origem_srid = (f"EPSG:{epsg} declarado no .prj" if epsg
                       else "SEM codigo EPSG no .prj -> 4674 ATRIBUIDO")
        log(f"   {destino} <- {caminho.name}")
        log(f"      registros={len(shp)}  tipo={shp.nome_tipo}  "
            f"encoding={shp.encoding}")
        log(f"      SRC: {origem_srid}")
        if epsg is not None and epsg != SRID:
            raise SystemExit(
                f"{destino}: .prj declara EPSG:{epsg}, diferente de {SRID}. "
                f"Seria necessario REPROJETAR - interrompendo para nao "
                f"corromper as coordenadas silenciosamente.")

        # 'fid' e 'geom' sao reservados pelo GeoPackage (PK e geometria).
        # As camadas do PRODES trazem um atributo chamado 'fid', que precisa
        # ser renomeado para nao colidir com a chave primaria da tabela.
        renomeadas: list[str] = []
        colunas = []
        nomes_origem = []
        for n, t, _l, _d in shp.campos:
            novo = n
            if n.lower() in ("fid", "geom"):
                novo = f"{n}_origem"
                renomeadas.append(f"{n} -> {novo}")
            colunas.append((novo, TIPO_SQLITE.get(t, "TEXT")))
            nomes_origem.append(n)
        nomes = [c[0] for c in colunas]
        if renomeadas:
            log(f"      colunas renomeadas: {', '.join(renomeadas)} "
                f"(nome reservado pelo GeoPackage)")
        gpkg.cria_camada(destino, "MULTIPOLYGON", colunas, descricao)

        lote: list[tuple] = []
        gravadas = descartadas = 0
        bbox_geral = None

        for geom, attrs in shp:
            if geom is None:
                descartadas += 1
                continue
            especie, dado = geom
            if especie != "multipolygon":
                descartadas += 1
                continue
            bb = bbox_de_poligonos(dado)
            blob = geom_gpkg(wkb_multipoligono(dado), SRID, bb)
            lote.append(tuple([blob] + [valor_sqlite(attrs.get(n))
                                        for n in nomes_origem]))
            gravadas += 1
            bbox_geral = bb if bbox_geral is None else (
                min(bbox_geral[0], bb[0]), min(bbox_geral[1], bb[1]),
                max(bbox_geral[2], bb[2]), max(bbox_geral[3], bb[3]))
            if len(lote) >= 2000:
                gpkg.insere(destino, nomes, lote)
                lote.clear()

        if lote:
            gpkg.insere(destino, nomes, lote)

        if bbox_geral:
            gpkg.atualiza_bbox(destino, bbox_geral)
        gpkg.cria_rtree(destino)

        anomalias = list(shp.anomalias)

    log(f"      gravadas={gravadas}  descartadas={descartadas}")
    if anomalias:
        log(f"      anomalias ({len(anomalias)}): "
            f"{'; '.join(anomalias[:5])}"
            f"{' ...' if len(anomalias) > 5 else ''}")
    log("")
    return {"camada": destino, "arquivo": caminho.name,
            "registros_origem": len(shp), "gravadas": gravadas,
            "descartadas": descartadas, "epsg_prj": epsg,
            "anomalias": len(anomalias)}


def converte_focos(gpkg: GeoPackage) -> dict:
    """Le os CSV ja filtrados ao Pantanal e grava a camada de pontos."""
    arquivos = sorted(FOCOS.glob("focos_pantanal_*.csv"))
    if not arquivos:
        log("   !! nenhum CSV de focos encontrado")
        return {"camada": "foco_calor", "erro": "CSV nao encontrado"}

    colunas = [
        ("id", "TEXT"), ("data_hora_gmt", "TEXT"), ("satelite", "TEXT"),
        ("municipio", "TEXT"), ("estado", "TEXT"), ("municipio_id", "TEXT"),
        ("estado_id", "TEXT"), ("numero_dias_sem_chuva", "NUMERIC"),
        ("precipitacao", "NUMERIC"), ("risco_fogo", "NUMERIC"),
        ("bioma", "TEXT"), ("frp", "NUMERIC"),
    ]
    nomes = [c[0] for c in colunas]
    gpkg.cria_camada("foco_calor", "POINT", colunas,
                     "Focos de calor no bioma Pantanal (Programa Queimadas)")

    lote: list[tuple] = []
    gravadas = descartadas = 0
    vistos: set[str] = set()
    duplicados = 0
    bbox_geral = None

    for arq in arquivos:
        log(f"   foco_calor <- {arq.name}")
        with arq.open(encoding="utf-8", newline="") as f:
            for linha in csv.DictReader(f):
                try:
                    x = float(linha["lon"])
                    y = float(linha["lat"])
                except (TypeError, ValueError):
                    descartadas += 1
                    continue
                if not (-75 <= x <= -30 and -35 <= y <= 6):
                    # Fora do territorio brasileiro: coordenada corrompida.
                    descartadas += 1
                    continue
                ident = linha["id"]
                if ident in vistos:
                    duplicados += 1
                    continue
                vistos.add(ident)

                bb = (x, y, x, y)
                blob = geom_gpkg(wkb_ponto(x, y), SRID, bb)
                lote.append(tuple([blob] + [linha.get(n) or None
                                            for n in nomes]))
                gravadas += 1
                bbox_geral = bb if bbox_geral is None else (
                    min(bbox_geral[0], x), min(bbox_geral[1], y),
                    max(bbox_geral[2], x), max(bbox_geral[3], y))
                if len(lote) >= 5000:
                    gpkg.insere("foco_calor", nomes, lote)
                    lote.clear()

    if lote:
        gpkg.insere("foco_calor", nomes, lote)
    if bbox_geral:
        gpkg.atualiza_bbox("foco_calor", bbox_geral)
    gpkg.cria_rtree("foco_calor")

    log(f"      gravadas={gravadas}  descartadas={descartadas}  "
        f"duplicados_removidos={duplicados}")
    log("")
    return {"camada": "foco_calor", "arquivos": len(arquivos),
            "gravadas": gravadas, "descartadas": descartadas,
            "duplicados": duplicados}


def main() -> None:
    TRATADOS.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)

    log(f"== Preparo iniciado em "
        f"{datetime.now():%Y-%m-%d %H:%M:%S} ==")
    log(f"Python {sys.version.split()[0]} (sem GDAL; leitor e escritor "
        f"proprios em lib_shapefile.py e lib_geopackage.py)")
    log(f"Saida: {SAIDA.name} e {SAIDA_HIDRO.name}")
    log("")

    resumo = []
    with GeoPackage(SAIDA, SRID) as gpkg:
        log(f"-- {SAIDA.name}: camadas do TerraBrasilis --")
        for destino, padrao, descricao in CAMADAS:
            resumo.append(converte_camada(gpkg, destino, padrao, descricao))
        log(f"-- {SAIDA.name}: focos de calor (Programa Queimadas) --")
        resumo.append(converte_focos(gpkg))

    with GeoPackage(SAIDA_HIDRO, SRID) as gpkg:
        log(f"-- {SAIDA_HIDRO.name}: hidrografia em arquivo proprio "
            f"(limite de 100 MB do GitHub) --")
        for destino, padrao, descricao in CAMADAS_HIDRO:
            resumo.append(converte_camada(gpkg, destino, padrao, descricao))

    log("-- Resumo --")
    total = 0
    for r in resumo:
        if "erro" in r:
            log(f"   {r['camada']:22s} ERRO: {r['erro']}")
            continue
        total += r["gravadas"]
        log(f"   {r['camada']:22s} {r['gravadas']:7d} feicoes "
            f"({r['descartadas']} descartadas)")
    log(f"   {'TOTAL':22s} {total:7d} feicoes")
    log("")
    for arq in (SAIDA, SAIDA_HIDRO):
        tam = arq.stat().st_size / 1e6
        alerta = "  <<< ACIMA DE 100 MB" if tam > 100 else ""
        log(f"   {arq.name:32s} {tam:6.1f} MB{alerta}")
    log("== Preparo concluido ==")

    LOG.write_text("\n".join(relatorio) + "\n", encoding="utf-8")
    print(f"\nLog gravado em {LOG}")


if __name__ == "__main__":
    main()
