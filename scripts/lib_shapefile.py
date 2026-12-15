#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Leitor de Shapefile e dBASE em Python puro (somente biblioteca padrao).

Escrito porque a maquina de desenvolvimento nao tem GDAL/OGR instalado. Cobre
apenas o necessario para esta base: geometrias de poligono (tipo 5) e de ponto
(tipo 1), e os tipos de campo dBASE C, N, F, D e L.

Referencias de formato:
  - ESRI Shapefile Technical Description (julho/1998)
  - dBASE III/IV table file format

Uso:
    from lib_shapefile import Shapefile
    with Shapefile('camada') as shp:   # sem extensao
        print(shp.campos, len(shp))
        for geom, attrs in shp:
            ...
"""
from __future__ import annotations

import struct
from datetime import date
from pathlib import Path
from typing import Iterator

# Tipos de geometria do Shapefile usados aqui
SHP_NULL = 0
SHP_POINT = 1
SHP_POLYLINE = 3
SHP_POLYGON = 5

NOMES_TIPO = {
    0: "Null", 1: "Point", 3: "PolyLine", 5: "Polygon",
    8: "MultiPoint", 11: "PointZ", 13: "PolyLineZ", 15: "PolygonZ",
    18: "MultiPointZ", 21: "PointM", 23: "PolyLineM", 25: "PolygonM",
    28: "MultiPointM", 31: "MultiPatch",
}


# =============================================================================
# Geometria
# =============================================================================

def area_assinada(anel: list[tuple[float, float]]) -> float:
    """Area pela formula do shoelace. Positiva = anti-horario (convencao OGC).

    No Shapefile, aneis externos sao horarios (area negativa aqui) e os
    buracos sao anti-horarios (area positiva).
    """
    total = 0.0
    n = len(anel)
    for i in range(n):
        x1, y1 = anel[i]
        x2, y2 = anel[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def monta_multipoligono(
    aneis: list[list[tuple[float, float]]]
) -> list[list[list[tuple[float, float]]]]:
    """Agrupa os aneis do Shapefile em poligonos [externo, buraco, ...].

    Um novo poligono comeca a cada anel externo (horario no Shapefile). Aneis
    anti-horarios sao buracos do poligono externo imediatamente anterior.

    Os aneis sao reorientados para a convencao OGC (externo anti-horario,
    buraco horario), que e a esperada por PostGIS e GeoPackage.
    """
    poligonos: list[list[list[tuple[float, float]]]] = []
    for anel in aneis:
        if len(anel) < 4:          # anel degenerado: descartado
            continue
        a = area_assinada(anel)
        if a == 0:                 # anel sem area: descartado
            continue
        if a < 0:                  # horario no Shapefile -> anel EXTERNO
            poligonos.append([list(reversed(anel))])   # vira anti-horario
        else:                      # anti-horario -> BURACO
            if not poligonos:
                # Buraco sem anel externo anterior: a feicao e promovida a
                # externo para nao ser perdida. Como no Shapefile ela ja esta
                # anti-horaria, que e justamente a convencao OGC para anel
                # externo, NAO se inverte a orientacao aqui.
                poligonos.append([list(anel)])
            else:
                poligonos[-1].append(list(reversed(anel)))  # vira horario
    return poligonos


def wkb_multipoligono(
    poligonos: list[list[list[tuple[float, float]]]]
) -> bytes:
    """Serializa em WKB little-endian: MultiPolygon (tipo 6)."""
    partes = [struct.pack("<BII", 1, 6, len(poligonos))]
    for pol in poligonos:
        partes.append(struct.pack("<BII", 1, 3, len(pol)))   # Polygon
        for anel in pol:
            fechado = anel if anel[0] == anel[-1] else anel + [anel[0]]
            partes.append(struct.pack("<I", len(fechado)))
            for x, y in fechado:
                partes.append(struct.pack("<dd", x, y))
    return b"".join(partes)


def wkb_ponto(x: float, y: float) -> bytes:
    """Serializa em WKB little-endian: Point (tipo 1)."""
    return struct.pack("<BIdd", 1, 1, x, y)


def bbox_de_poligonos(
    poligonos: list[list[list[tuple[float, float]]]]
) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    for pol in poligonos:
        for anel in pol:
            for x, y in anel:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


# =============================================================================
# dBASE (.dbf)
# =============================================================================

class Dbf:
    """Leitor de tabela dBASE III/IV."""

    def __init__(self, caminho: Path, encoding: str = "utf-8"):
        self.caminho = caminho
        self.encoding = encoding
        self._f = caminho.open("rb")

        cab = self._f.read(32)
        (self.versao, aa, mm, dd, self.n_registros,
         self.tam_cabecalho, self.tam_registro) = struct.unpack(
            "<BBBBIHH", cab[:12])

        self.campos: list[tuple[str, str, int, int]] = []  # nome, tipo, tam, dec
        self._f.seek(32)
        while True:
            desc = self._f.read(32)
            if not desc or desc[0] in (0x0D, 0x00):
                break
            nome = desc[:11].split(b"\x00")[0].decode("ascii", "replace").strip()
            tipo = chr(desc[11])
            tam = desc[16]
            dec = desc[17]
            self.campos.append((nome, tipo, tam, dec))

        self._inicio_dados = self.tam_cabecalho

    @property
    def nomes(self) -> list[str]:
        return [c[0] for c in self.campos]

    def _converte(self, bruto: bytes, tipo: str, dec: int):
        texto = bruto.decode(self.encoding, "replace").strip()
        if texto == "":
            return None
        if tipo in ("N", "F"):
            try:
                return float(texto) if dec > 0 else int(texto)
            except ValueError:
                try:
                    return float(texto)
                except ValueError:
                    return None
        if tipo == "D":
            if len(texto) == 8 and texto.isdigit():
                try:
                    return date(int(texto[:4]), int(texto[4:6]), int(texto[6:8]))
                except ValueError:
                    return None
            return None
        if tipo == "L":
            if texto.upper() in ("Y", "T"):
                return True
            if texto.upper() in ("N", "F"):
                return False
            return None
        return texto  # C e demais: texto

    def registros(self) -> Iterator[dict]:
        self._f.seek(self._inicio_dados)
        for _ in range(self.n_registros):
            bruto = self._f.read(self.tam_registro)
            if len(bruto) < self.tam_registro:
                break
            if bruto[:1] == b"*":       # registro marcado como excluido
                continue
            pos = 1
            linha = {}
            for nome, tipo, tam, dec in self.campos:
                linha[nome] = self._converte(bruto[pos:pos + tam], tipo, dec)
                pos += tam
            yield linha

    def close(self) -> None:
        self._f.close()


# =============================================================================
# Shapefile (.shp + .dbf)
# =============================================================================

class Shapefile:
    """Le .shp e .dbf em paralelo, devolvendo (geometria, atributos)."""

    def __init__(self, base: str | Path, encoding: str | None = None):
        self.base = Path(base)
        self.caminho_shp = self.base.with_suffix(".shp")
        self.caminho_dbf = self.base.with_suffix(".dbf")
        self.caminho_prj = self.base.with_suffix(".prj")
        self.caminho_cpg = self.base.with_suffix(".cpg")

        # Encoding: .cpg quando existir, senao o informado, senao utf-8.
        if encoding is None:
            if self.caminho_cpg.exists():
                cpg = self.caminho_cpg.read_text(errors="replace").strip()
                encoding = "utf-8" if cpg.upper().replace("-", "") in (
                    "UTF8", "65001") else cpg
            else:
                encoding = "utf-8"
        self.encoding = encoding

        self._shp = self.caminho_shp.open("rb")
        cab = self._shp.read(100)
        codigo = struct.unpack(">I", cab[0:4])[0]
        if codigo != 9994:
            raise ValueError(f"{self.caminho_shp}: nao e um Shapefile "
                             f"(file code {codigo})")
        self.tipo = struct.unpack("<I", cab[32:36])[0]
        self.bbox = struct.unpack("<4d", cab[36:68])

        self.dbf = Dbf(self.caminho_dbf, self.encoding)
        self.anomalias: list[str] = []

    @property
    def nome_tipo(self) -> str:
        return NOMES_TIPO.get(self.tipo, f"desconhecido({self.tipo})")

    @property
    def campos(self) -> list[tuple[str, str, int, int]]:
        return self.dbf.campos

    @property
    def prj(self) -> str:
        return (self.caminho_prj.read_text(errors="replace").strip()
                if self.caminho_prj.exists() else "")

    @property
    def epsg_declarado(self) -> int | None:
        """EPSG do .prj, quando a AUTHORITY estiver declarada."""
        txt = self.prj
        marca = 'AUTHORITY["EPSG","'
        fim = txt.rfind(marca)
        if fim < 0:
            return None
        resto = txt[fim + len(marca):]
        num = resto.split('"')[0]
        return int(num) if num.isdigit() else None

    def __len__(self) -> int:
        return self.dbf.n_registros

    def _le_geometria(self):
        """Le um registro do .shp. Devolve ('tipo', dado) ou None no fim."""
        cab = self._shp.read(8)
        if len(cab) < 8:
            return None
        _num, tam_palavras = struct.unpack(">II", cab)
        conteudo = self._shp.read(tam_palavras * 2)
        if len(conteudo) < 4:
            return ("null", None)

        tipo = struct.unpack("<I", conteudo[0:4])[0]

        if tipo == SHP_NULL:
            return ("null", None)

        if tipo == SHP_POINT:
            x, y = struct.unpack("<dd", conteudo[4:20])
            return ("point", (x, y))

        if tipo in (SHP_POLYGON, SHP_POLYLINE):
            n_partes, n_pontos = struct.unpack("<II", conteudo[36:44])
            ini = 44
            partes = struct.unpack(f"<{n_partes}I",
                                   conteudo[ini:ini + 4 * n_partes])
            ini += 4 * n_partes
            coords = struct.unpack(f"<{2 * n_pontos}d",
                                   conteudo[ini:ini + 16 * n_pontos])
            pontos = [(coords[i * 2], coords[i * 2 + 1])
                      for i in range(n_pontos)]
            aneis = []
            for i, comeco in enumerate(partes):
                fim = partes[i + 1] if i + 1 < len(partes) else n_pontos
                aneis.append(pontos[comeco:fim])
            return ("rings", aneis)

        return ("naosuportado", tipo)

    def __iter__(self) -> Iterator[tuple[object, dict]]:
        self._shp.seek(100)
        for i, attrs in enumerate(self.dbf.registros()):
            g = self._le_geometria()
            if g is None:
                break
            especie, dado = g
            if especie == "null":
                self.anomalias.append(f"registro {i}: geometria nula")
                yield None, attrs
            elif especie == "point":
                yield ("point", dado), attrs
            elif especie == "rings":
                pols = monta_multipoligono(dado)
                if not pols:
                    self.anomalias.append(
                        f"registro {i}: todos os aneis degenerados")
                    yield None, attrs
                else:
                    yield ("multipolygon", pols), attrs
            else:
                self.anomalias.append(
                    f"registro {i}: tipo {dado} nao suportado")
                yield None, attrs

    def close(self) -> None:
        self._shp.close()
        self.dbf.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
