#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Escritor de GeoPackage (OGC GeoPackage 1.3) em Python puro.

Escrito porque a maquina de desenvolvimento nao tem GDAL/OGR instalado. Um
GeoPackage e um banco SQLite com tabelas de metadados padronizadas, e o modulo
sqlite3 da biblioteca padrao basta para produzi-lo.

Implementa o subconjunto necessario a esta base:
  - application_id 'GPKG' e user_version 10300;
  - gpkg_spatial_ref_sys, gpkg_contents, gpkg_geometry_columns;
  - tabelas de feicoes com coluna de geometria em GeoPackage Binary;
  - indice R-Tree (gpkg_rtree_index) por tabela.

Referencia: https://www.geopackage.org/spec130/
"""
from __future__ import annotations

import sqlite3
import struct
from pathlib import Path

APPLICATION_ID = 0x47504B47          # 'GPKG'
USER_VERSION = 10300                 # 1.3.0

WKT_4674 = (
    'GEOGCS["SIRGAS 2000",DATUM["Sistema_de_Referencia_Geocentrico_para_las_'
    'AmericaS_2000",SPHEROID["GRS 1980",6378137,298.257222101,AUTHORITY['
    '"EPSG","7019"]],TOWGS84[0,0,0,0,0,0,0],AUTHORITY["EPSG","6674"]],'
    'PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],UNIT["degree",'
    '0.0174532925199433,AUTHORITY["EPSG","9122"]],AUTHORITY["EPSG","4674"]]'
)


def geom_gpkg(wkb: bytes, srs_id: int,
              envelope: tuple[float, float, float, float] | None) -> bytes:
    """Monta um GeoPackage Binary a partir de um WKB.

    Cabecalho: magic 'GP' + versao + flags + srs_id + envelope opcional.
    flags: bit0 = ordem de bytes do cabecalho (1 = little endian),
           bits1-3 = indicador de envelope (1 = [minx,maxx,miny,maxy]).
    """
    if envelope is None:
        flags = 0x01                       # little endian, sem envelope
        cab = struct.pack("<ccBBi", b"G", b"P", 0, flags, srs_id)
    else:
        flags = 0x03                       # little endian, envelope XY
        minx, miny, maxx, maxy = envelope
        cab = (struct.pack("<ccBBi", b"G", b"P", 0, flags, srs_id)
               + struct.pack("<4d", minx, maxx, miny, maxy))
    return cab + wkb


class GeoPackage:
    """Cria e popula um GeoPackage."""

    def __init__(self, caminho: str | Path, srs_id: int = 4674):
        self.caminho = Path(caminho)
        self.srs_id = srs_id
        if self.caminho.exists():
            self.caminho.unlink()
        self.con = sqlite3.connect(self.caminho)
        self.con.execute("PRAGMA journal_mode=OFF")
        self.con.execute("PRAGMA synchronous=OFF")
        self._inicializa()

    # -- estrutura obrigatoria -------------------------------------------
    def _inicializa(self) -> None:
        c = self.con
        c.execute(f"PRAGMA application_id={APPLICATION_ID}")
        c.execute(f"PRAGMA user_version={USER_VERSION}")

        c.execute("""
            CREATE TABLE gpkg_spatial_ref_sys (
                srs_name                 TEXT    NOT NULL,
                srs_id                   INTEGER NOT NULL PRIMARY KEY,
                organization             TEXT    NOT NULL,
                organization_coordsys_id INTEGER NOT NULL,
                definition               TEXT    NOT NULL,
                description              TEXT
            )""")
        c.execute("""
            CREATE TABLE gpkg_contents (
                table_name  TEXT     NOT NULL PRIMARY KEY,
                data_type   TEXT     NOT NULL,
                identifier  TEXT     UNIQUE,
                description TEXT     DEFAULT '',
                last_change DATETIME NOT NULL
                            DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                min_x       DOUBLE,
                min_y       DOUBLE,
                max_x       DOUBLE,
                max_y       DOUBLE,
                srs_id      INTEGER,
                CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id)
                    REFERENCES gpkg_spatial_ref_sys(srs_id)
            )""")
        c.execute("""
            CREATE TABLE gpkg_geometry_columns (
                table_name         TEXT    NOT NULL,
                column_name        TEXT    NOT NULL,
                geometry_type_name TEXT    NOT NULL,
                srs_id             INTEGER NOT NULL,
                z                  TINYINT NOT NULL,
                m                  TINYINT NOT NULL,
                CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
                CONSTRAINT uk_gc_table_name UNIQUE (table_name),
                CONSTRAINT fk_gc_tn FOREIGN KEY (table_name)
                    REFERENCES gpkg_contents(table_name),
                CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id)
                    REFERENCES gpkg_spatial_ref_sys(srs_id)
            )""")

        # Linhas obrigatorias pela especificacao + o SRC desta base.
        c.executemany(
            "INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)",
            [
                ("Undefined cartesian SRS", -1, "NONE", -1, "undefined",
                 "undefined cartesian coordinate reference system"),
                ("Undefined geographic SRS", 0, "NONE", 0, "undefined",
                 "undefined geographic coordinate reference system"),
                ("WGS 84 geodetic", 4326, "EPSG", 4326,
                 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,'
                 '298.257223563,AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG",'
                 '"6326"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],'
                 'UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],'
                 'AUTHORITY["EPSG","4326"]]',
                 "longitude/latitude coordinates in decimal degrees on WGS 84"),
                ("SIRGAS 2000", 4674, "EPSG", 4674, WKT_4674,
                 "Datum oficial do Brasil; SRC nativo das camadas do "
                 "TerraBrasilis"),
            ])
        c.commit()

    # -- criacao de tabela de feicoes ------------------------------------
    def cria_camada(self, nome: str, tipo_geom: str,
                    colunas: list[tuple[str, str]],
                    descricao: str = "") -> None:
        """Cria uma tabela de feicoes.

        colunas: lista de (nome, tipo SQLite) das colunas de atributo.
        """
        defs = ",\n    ".join(f'"{n}" {t}' for n, t in colunas)
        virgula = "," if defs else ""
        self.con.execute(f"""
            CREATE TABLE "{nome}" (
                fid INTEGER PRIMARY KEY AUTOINCREMENT,
                geom BLOB{virgula}
                {defs}
            )""")
        self.con.execute(
            "INSERT INTO gpkg_contents "
            "(table_name, data_type, identifier, description, srs_id) "
            "VALUES (?, 'features', ?, ?, ?)",
            (nome, nome, descricao, self.srs_id))
        self.con.execute(
            "INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, ?, 0, 0)",
            (nome, tipo_geom, self.srs_id))
        self.con.commit()

    def insere(self, nome: str, colunas: list[str],
               linhas: list[tuple]) -> None:
        """Insere feicoes. A primeira coluna de cada linha e o GPKG Binary."""
        campos = ", ".join(['"geom"'] + [f'"{c}"' for c in colunas])
        marcas = ", ".join("?" * (len(colunas) + 1))
        self.con.executemany(
            f'INSERT INTO "{nome}" ({campos}) VALUES ({marcas})', linhas)
        self.con.commit()

    def atualiza_bbox(self, nome: str,
                      bbox: tuple[float, float, float, float]) -> None:
        self.con.execute(
            "UPDATE gpkg_contents SET min_x=?, min_y=?, max_x=?, max_y=? "
            "WHERE table_name=?", (*bbox, nome))
        self.con.commit()

    def cria_rtree(self, nome: str) -> None:
        """Cria o indice espacial R-Tree exigido pela extensao gpkg_rtree_index."""
        c = self.con
        c.execute("""
            CREATE TABLE IF NOT EXISTS gpkg_extensions (
                table_name     TEXT,
                column_name    TEXT,
                extension_name TEXT NOT NULL,
                definition     TEXT NOT NULL,
                scope          TEXT NOT NULL,
                CONSTRAINT ge_tce UNIQUE (table_name, column_name,
                                          extension_name)
            )""")
        c.execute(
            "INSERT OR IGNORE INTO gpkg_extensions VALUES "
            "(?, 'geom', 'gpkg_rtree_index', "
            "'http://www.geopackage.org/spec130/#extension_rtree', "
            "'write-only')", (nome,))
        idx = f"rtree_{nome}_geom"
        c.execute(f'CREATE VIRTUAL TABLE "{idx}" '
                  f"USING rtree(id, minx, maxx, miny, maxy)")
        # Preenche a partir do envelope ja gravado no cabecalho GPKG Binary.
        linhas = []
        for fid, blob in c.execute(f'SELECT fid, geom FROM "{nome}" '
                                   f"WHERE geom IS NOT NULL"):
            flags = blob[3]
            if (flags >> 1) & 0x07:       # tem envelope
                minx, maxx, miny, maxy = struct.unpack("<4d", blob[8:40])
                linhas.append((fid, minx, maxx, miny, maxy))
        if linhas:
            c.executemany(f'INSERT INTO "{idx}" VALUES (?,?,?,?,?)', linhas)
        c.commit()

    def close(self) -> None:
        self.con.execute("VACUUM")
        self.con.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
