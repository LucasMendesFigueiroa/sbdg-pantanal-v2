#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
Validacao dos GeoPackages gerados por scripts/03_preparo.py.

Os arquivos foram escritos por codigo proprio (lib_geopackage.py), sem GDAL,
entao precisam ser conferidos de forma independente. Este script releva cada
blob de geometria com um parser WKB escrito do zero e verifica:

  1. cabecalho SQLite: application_id 'GPKG' e user_version;
  2. tabelas obrigatorias da especificacao e coerencia entre elas;
  3. todo blob tem cabecalho GPKG Binary valido e srs_id correto;
  4. todo WKB e estruturalmente integro e do tipo declarado;
  5. aneis fechados, com no minimo 4 vertices e area nao nula;
  6. orientacao OGC (externo anti-horario, buracos horarios);
  7. coordenadas dentro da extensao plausivel do bioma Pantanal;
  8. envelope do cabecalho confere com as coordenadas do WKB;
  9. contagens batem com o esperado (WFS do INPE).

Uso: python scripts/04_valida_gpkg.py
"""
from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVOS = [RAIZ / "dados/tratados/pantanal.gpkg",
            RAIZ / "dados/tratados/pantanal_hidrografia.gpkg"]
RELATORIO = RAIZ / "docs/validacao_gpkg.txt"
SRID = 4674

# Contagens de referencia obtidas em 27/11/2026 no WFS do INPE
# (GetFeature&resultType=hits). 'desmatamento_anual' tem 3 a menos porque
# 3 poligonos sao degenerados na origem (area zero) e foram descartados.
ESPERADO = {
    "estado": 2,
    "municipio": 22,
    "limite_bioma": 1,
    "unidade_conservacao": 19,
    "terra_indigena": 8,
    "desmatamento_anual": 37155 - 3,
    "hidrografia": 35061,
    "foco_calor": None,          # depende da janela coletada
}

# Extensao plausivel do bioma Pantanal, com folga
LIMITES = (-60.0, -24.0, -53.0, -14.0)   # minx, miny, maxx, maxy

linhas: list[str] = []
falhas = 0


def log(msg: str = "") -> None:
    print(msg, flush=True)
    linhas.append(msg)


def erro(msg: str) -> None:
    global falhas
    falhas += 1
    log(f"   FALHA: {msg}")


def area_assinada(anel) -> float:
    t = 0.0
    n = len(anel)
    for i in range(n):
        x1, y1 = anel[i]
        x2, y2 = anel[(i + 1) % n]
        t += x1 * y2 - x2 * y1
    return t / 2.0


def le_wkb(b: bytes, pos: int = 0):
    """Parser WKB minimo. Devolve (tipo, geometria, nova_posicao)."""
    ordem = b[pos]
    e = "<" if ordem == 1 else ">"
    tipo = struct.unpack_from(f"{e}I", b, pos + 1)[0]
    pos += 5

    if tipo == 1:                                  # Point
        x, y = struct.unpack_from(f"{e}dd", b, pos)
        return tipo, (x, y), pos + 16

    if tipo == 3:                                  # Polygon
        (n_aneis,) = struct.unpack_from(f"{e}I", b, pos)
        pos += 4
        aneis = []
        for _ in range(n_aneis):
            (n_pts,) = struct.unpack_from(f"{e}I", b, pos)
            pos += 4
            coords = struct.unpack_from(f"{e}{2 * n_pts}d", b, pos)
            pos += 16 * n_pts
            aneis.append([(coords[i * 2], coords[i * 2 + 1])
                          for i in range(n_pts)])
        return tipo, aneis, pos

    if tipo == 6:                                  # MultiPolygon
        (n_pol,) = struct.unpack_from(f"{e}I", b, pos)
        pos += 4
        pols = []
        for _ in range(n_pol):
            _t, aneis, pos = le_wkb(b, pos)
            if _t != 3:
                raise ValueError(f"MultiPolygon contem tipo {_t}, esperado 3")
            pols.append(aneis)
        return tipo, pols, pos

    raise ValueError(f"tipo WKB {tipo} nao suportado pelo validador")


def valida_arquivo(caminho: Path) -> dict[str, int]:
    log(f"== {caminho.name} ==")
    if not caminho.exists():
        erro(f"arquivo nao existe: {caminho}")
        return {}

    tam = caminho.stat().st_size
    log(f"   tamanho: {tam / 1e6:.1f} MB"
        + ("   <<< ACIMA DE 100 MB" if tam > 100e6 else "   (< 100 MB, ok)"))

    # 1. Cabecalho SQLite / GeoPackage
    cab = caminho.read_bytes()[:100]
    if cab[:16] != b"SQLite format 3\x00":
        erro("nao e um arquivo SQLite")
        return {}
    app_id = struct.unpack(">I", cab[68:72])[0]
    user_ver = struct.unpack(">I", cab[60:64])[0]
    if app_id != 0x47504B47:
        erro(f"application_id = 0x{app_id:08X}, esperado 0x47504B47 ('GPKG')")
    else:
        log("   application_id: 'GPKG' ok")
    log(f"   user_version: {user_ver}")

    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row

    # 2. Tabelas obrigatorias
    tabelas = {r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    for obrig in ("gpkg_spatial_ref_sys", "gpkg_contents",
                  "gpkg_geometry_columns"):
        if obrig not in tabelas:
            erro(f"tabela obrigatoria ausente: {obrig}")
    if not falhas:
        log("   tabelas obrigatorias da especificacao: ok")

    srs = {r["srs_id"] for r in con.execute(
        "SELECT srs_id FROM gpkg_spatial_ref_sys")}
    for obrig in (-1, 0, 4326):
        if obrig not in srs:
            erro(f"gpkg_spatial_ref_sys sem a linha obrigatoria {obrig}")
    if SRID not in srs:
        erro(f"gpkg_spatial_ref_sys sem o SRC da base ({SRID})")
    else:
        log(f"   gpkg_spatial_ref_sys contem EPSG:{SRID}: ok")

    # 3. Coerencia gpkg_contents x gpkg_geometry_columns x tabelas reais
    conteudos = {r["table_name"]: r for r in con.execute(
        "SELECT * FROM gpkg_contents")}
    geoms = {r["table_name"]: r for r in con.execute(
        "SELECT * FROM gpkg_geometry_columns")}
    for t in conteudos:
        if t not in geoms:
            erro(f"{t}: em gpkg_contents mas nao em gpkg_geometry_columns")
        if t not in tabelas:
            erro(f"{t}: declarada em gpkg_contents mas a tabela nao existe")
    log("")

    contagens: dict[str, int] = {}

    # 4. Validacao geometria a geometria
    for nome, meta in sorted(conteudos.items()):
        gmeta = geoms.get(nome)
        if gmeta is None:
            continue
        tipo_decl = gmeta["geometry_type_name"]
        tipo_wkb_esperado = {"MULTIPOLYGON": 6, "POINT": 1}.get(tipo_decl)

        n = con.execute(f'SELECT count(*) FROM "{nome}"').fetchone()[0]
        contagens[nome] = n

        n_nulas = n_vazias = n_tipo = n_srid = 0
        n_anel_aberto = n_anel_curto = n_area_zero = 0
        n_orient = n_fora = n_env = 0
        bbox = None

        for fid, blob in con.execute(f'SELECT fid, geom FROM "{nome}"'):
            if blob is None:
                n_nulas += 1
                continue
            if blob[:2] != b"GP":
                erro(f"{nome} fid={fid}: cabecalho sem magic 'GP'")
                break
            flags = blob[3]
            srs_id = struct.unpack_from("<i", blob, 4)[0]
            if srs_id != SRID:
                n_srid += 1
            ind_env = (flags >> 1) & 0x07
            desloc = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[ind_env]
            env = (struct.unpack_from("<4d", blob, 8)
                   if ind_env == 1 else None)

            try:
                tipo, geo, fim = le_wkb(blob, desloc)
            except Exception as exc:                  # noqa: BLE001
                erro(f"{nome} fid={fid}: WKB ilegivel ({exc})")
                break
            if fim != len(blob):
                erro(f"{nome} fid={fid}: {len(blob) - fim} bytes sobrando "
                     f"apos o WKB")
                break
            if tipo != tipo_wkb_esperado:
                n_tipo += 1

            # coleta de coordenadas
            if tipo == 1:
                pontos = [geo]
                if not geo:
                    n_vazias += 1
            else:
                pontos = []
                if not geo:
                    n_vazias += 1
                for pol in geo:
                    if not pol:
                        n_vazias += 1
                    for i, anel in enumerate(pol):
                        if len(anel) < 4:
                            n_anel_curto += 1
                        if anel and anel[0] != anel[-1]:
                            n_anel_aberto += 1
                        a = area_assinada(anel)
                        if a == 0:
                            n_area_zero += 1
                        # OGC: externo anti-horario (a > 0), buraco horario
                        if i == 0 and a < 0:
                            n_orient += 1
                        if i > 0 and a > 0:
                            n_orient += 1
                        pontos.extend(anel)

            xs = [p[0] for p in pontos]
            ys = [p[1] for p in pontos]
            if xs:
                if (min(xs) < LIMITES[0] or max(xs) > LIMITES[2]
                        or min(ys) < LIMITES[1] or max(ys) > LIMITES[3]):
                    n_fora += 1
                if env is not None:
                    # cabecalho guarda [minx, maxx, miny, maxy]
                    if (abs(env[0] - min(xs)) > 1e-9
                            or abs(env[1] - max(xs)) > 1e-9
                            or abs(env[2] - min(ys)) > 1e-9
                            or abs(env[3] - max(ys)) > 1e-9):
                        n_env += 1
                b = (min(xs), min(ys), max(xs), max(ys))
                bbox = b if bbox is None else (
                    min(bbox[0], b[0]), min(bbox[1], b[1]),
                    max(bbox[2], b[2]), max(bbox[3], b[3]))

        log(f"   {nome}  ({tipo_decl}, {n} feicoes)")
        problemas = [
            ("geometrias nulas", n_nulas),
            ("geometrias vazias", n_vazias),
            ("tipo divergente do declarado", n_tipo),
            ("srs_id divergente", n_srid),
            ("aneis abertos", n_anel_aberto),
            ("aneis com menos de 4 vertices", n_anel_curto),
            ("aneis de area zero", n_area_zero),
            ("orientacao fora da convencao OGC", n_orient),
            ("feicoes fora da extensao do Pantanal", n_fora),
            ("envelope divergente do WKB", n_env),
        ]
        ruins = [(k, v) for k, v in problemas if v]
        if ruins:
            for k, v in ruins:
                erro(f"{nome}: {v} {k}")
        else:
            log("      sem geometrias nulas, vazias, abertas, degeneradas "
                "ou mal orientadas")
            log("      tipo, srs_id e envelope conferem em todas as feicoes")
        if bbox:
            log(f"      extensao: {bbox[0]:.4f}, {bbox[1]:.4f} .. "
                f"{bbox[2]:.4f}, {bbox[3]:.4f}")

        # indice R-Tree
        idx = f"rtree_{nome}_geom"
        if idx in tabelas:
            ni = con.execute(f'SELECT count(*) FROM "{idx}"').fetchone()[0]
            if ni != n - n_nulas:
                erro(f"{nome}: R-Tree com {ni} entradas para "
                     f"{n - n_nulas} geometrias")
            else:
                log(f"      indice R-Tree: {ni} entradas, ok")
        else:
            erro(f"{nome}: indice R-Tree ausente")
        log("")

    con.close()
    return contagens


def main() -> None:
    log("Validacao dos GeoPackages gerados sem GDAL")
    log("=" * 60)
    log("")

    todas: dict[str, int] = {}
    for arq in ARQUIVOS:
        todas.update(valida_arquivo(arq))
        log("")

    log("== Contagens x referencia do WFS do INPE ==")
    for nome, n in sorted(todas.items()):
        ref = ESPERADO.get(nome, "?")
        if ref is None:
            log(f"   {nome:22s} {n:7d}  (sem referencia fixa)")
        elif ref == "?":
            log(f"   {nome:22s} {n:7d}  (tabela inesperada)")
        elif n == ref:
            log(f"   {nome:22s} {n:7d}  == {ref} ok")
        else:
            erro(f"{nome}: {n} feicoes, esperado {ref}")
    log("")
    log(f"   TOTAL {sum(todas.values())} feicoes "
        f"(minimo exigido pelo enunciado: 500)")
    log("")

    log("=" * 60)
    if falhas:
        log(f"RESULTADO: {falhas} falha(s) encontrada(s).")
    else:
        log("RESULTADO: nenhuma falha. Os GeoPackages estao estruturalmente "
            "integros.")
        log("")
        log("Ressalva: este validador cobre a ESTRUTURA (WKB, cabecalhos, "
            "aneis,")
        log("orientacao, envelopes, contagens). Ele NAO detecta "
            "auto-intersecoes")
        log("nem outros problemas topologicos - isso fica por conta do "
            "ST_MakeValid")
        log("em sql/carga.sql e do CHECK (ST_IsValid(geom)) do esquema.")

    RELATORIO.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"\nRelatorio em {RELATORIO}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
