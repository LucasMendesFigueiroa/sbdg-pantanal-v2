"""
Acesso ao banco geografico.

Regras que valem para todo o pacote:

* Toda consulta espacial roda NO BANCO. O Python monta SQL, liga parametros e
  devolve o resultado -- nunca calcula geometria.
* Parametros sempre ligados com %s. Nada e concatenado na string SQL, nem
  mesmo geometria vinda do desenho do usuario.
* O GeoJSON e montado pelo PostGIS (ST_AsGeoJSON sobre o registro inteiro),
  nao em Python.
"""

from __future__ import annotations

import atexit
import json
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# SRID de armazenamento: SIRGAS 2000, datum oficial do Brasil e nativo das
# camadas do TerraBrasilis.
SRID = 4674

# SRID de saida: o GeoJSON (RFC 7946) exige WGS 84 em graus. A diferenca entre
# 4674 e 4326 no Brasil e subcentimetrica, mas a conversao e feita mesmo assim
# para que o arquivo seja formalmente valido e sem o membro "crs".
SRID_SAIDA = 4326

_pool: ConnectionPool | None = None


def init_pool(min_size: int = 1, max_size: int = 8) -> ConnectionPool:
    """Cria o pool a partir das variaveis PG* do ambiente (lidas do .env)."""
    global _pool
    if _pool is None:
        # conninfo vazio: a libpq resolve por PGHOST/PGPORT/PGDATABASE/PGUSER/
        # PGPASSWORD, entao nenhuma credencial aparece no codigo.
        _pool = ConnectionPool(
            conninfo="",
            min_size=min_size,
            max_size=max_size,
            kwargs={"options": "-c search_path=public"},
            open=True,
        )
        atexit.register(fecha_pool)
    return _pool


def fecha_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def cursor(dicionario: bool = True):
    """Cursor do pool. Por padrao devolve linhas como dicionario."""
    if _pool is None:
        init_pool()
    assert _pool is not None
    with _pool.connection() as conexao:
        with conexao.cursor(row_factory=dict_row if dicionario else None) as cur:
            yield cur


# -----------------------------------------------------------------------------
# Leitura
# -----------------------------------------------------------------------------
def linhas(consulta: str, parametros: tuple = ()) -> list[dict]:
    with cursor() as cur:
        cur.execute(consulta, parametros)
        return cur.fetchall()


def valor(consulta: str, parametros: tuple = ()):
    """Primeira coluna da primeira linha, ou None."""
    with cursor(dicionario=False) as cur:
        cur.execute(consulta, parametros)
        linha = cur.fetchone()
        return linha[0] if linha else None


def geojson(selecao: str, parametros: tuple = (), casas: int = 6) -> dict:
    """
    Envolve um SELECT em uma FeatureCollection montada pelo PostGIS.

    `selecao` deve produzir as colunas de atributo mais UMA coluna de geometria
    chamada `geom`, ja em SRID_SAIDA. ST_AsGeoJSON sobre o registro inteiro
    reconhece a geometria e joga o resto em "properties".

`casas` e o maxdecimaldigits: 6 casas ~ 0,1 m, 5 ~ 1 m, 4 ~ 11 m. Mesmo
    4 casas e mais preciso do que o dado de origem (pixel de 30 m no PRODES,
    375 m a 2 km nos focos), entao vale baixar a precisao em zoom distante:
    o desenho na tela e identico e a resposta encolhe bastante.
    """
    casas = max(1, min(int(casas), 9))
    consulta = f"""
        SELECT json_build_object(
                   'type', 'FeatureCollection',
                   'features', COALESCE(json_agg(ST_AsGeoJSON(sub.*, '', {casas})::json),
                                        '[]'::json)
               )
          FROM ({selecao}) AS sub
    """
    resultado = valor(consulta, parametros)
    return resultado if resultado is not None else {
        "type": "FeatureCollection",
        "features": [],
    }


# -----------------------------------------------------------------------------
# Escrita
# -----------------------------------------------------------------------------
def executa(comando: str, parametros: tuple = ()) -> int:
    """Executa um comando de escrita e devolve o numero de linhas afetadas."""
    with cursor() as cur:
        cur.execute(comando, parametros)
        return cur.rowcount


def insere_retornando(comando: str, parametros: tuple = ()) -> dict | None:
    with cursor() as cur:
        cur.execute(comando, parametros)
        return cur.fetchone()


# -----------------------------------------------------------------------------
# Utilidades de geometria
# -----------------------------------------------------------------------------
def geometria_do_geojson(objeto) -> str:
    """
    Serializa a geometria GeoJSON recebida do cliente para passar como
    parametro. O SQL que a consome faz
    ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326), 4674).
    """
    return json.dumps(objeto)
