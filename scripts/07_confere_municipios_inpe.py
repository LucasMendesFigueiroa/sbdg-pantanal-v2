#!/usr/bin/env python3
"""Confere a camada de municipios contra o servidor oficial do INPE.

Pergunta que este script responde: os 22 municipios da base sao mesmo os que
o INPE publica para o bioma Pantanal, ou perdemos algum no caminho?

Consulta o WFS do TerraBrasilis e compara nome a nome com a tabela municipio.
Nao altera nada: so le e compara.

    python scripts/07_confere_municipios_inpe.py

Precisa de rede. Sem rede, o script diz isso e sai com codigo 2 -- o que nao
significa que a base esteja errada, apenas que nao deu para conferir agora.
"""

import os
import sys
import json
import urllib.request
import urllib.error

WFS = (
    "https://terrabrasilis.dpi.inpe.br/geoserver/ows"
    "?service=WFS&version=2.0.0&request=GetFeature"
    "&typeNames=prodes-pantanal-nb:municipalities_pantanal_biome"
    "&outputFormat=application/json&propertyName=nome,geocodigo"
)


def do_inpe():
    with urllib.request.urlopen(WFS, timeout=90) as r:
        dados = json.load(r)
    return {
        (f["properties"]["geocodigo"].strip(), f["properties"]["nome"].strip())
        for f in dados["features"]
    }


def do_banco():
    import psycopg  # so e necessario aqui

    with psycopg.connect(os.environ.get("DATABASE_URL", "")) as con:
        with con.cursor() as cur:
            cur.execute("SELECT geocodigo, nome FROM municipio")
            return {(g.strip(), n.strip()) for g, n in cur.fetchall()}


def main():
    try:
        inpe = do_inpe()
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        print(f"nao deu para consultar o INPE: {erro}")
        print("sem rede nao da para conferir; isso nao indica erro na base.")
        return 2

    banco = do_banco()

    print(f"INPE (prodes-pantanal-nb): {len(inpe)} municipios")
    print(f"base local (tabela municipio): {len(banco)} municipios")

    faltam = inpe - banco
    sobram = banco - inpe

    if not faltam and not sobram:
        print("\nas duas listas sao identicas, geocodigo e nome.")
        return 0

    for g, n in sorted(faltam):
        print(f"  FALTA na base local: {g} {n}")
    for g, n in sorted(sobram):
        print(f"  SOBRA na base local: {g} {n}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
