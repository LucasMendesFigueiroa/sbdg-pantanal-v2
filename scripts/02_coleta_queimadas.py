#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
E1 - Coleta dos focos de calor do INPE/Programa Queimadas, filtrados ao Pantanal.

Fonte  : INPE - Programa Queimadas / BDQueimadas
         https://terrabrasilis.dpi.inpe.br/queimadas/bdqueimadas/
Arquivos: https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil/
Licenca : CC BY-SA 4.0 - atribuicao obrigatoria ao INPE.

POR QUE FILTRAR NO DOWNLOAD:
Os CSV mensais cobrem o Brasil inteiro e, no pico da estacao seca, passam dos
100 MB que o GitHub aceita por arquivo (ago/2026: 103,7 MB; set: 123,0 MB;
out: 144,1 MB). Este script faz streaming linha a linha e grava apenas os focos
com bioma == 'Pantanal', de modo que o repositorio nunca guarde o bruto inteiro.

Uso:
    python scripts/02_coleta_queimadas.py 202608 202609 202610
    python scripts/02_coleta_queimadas.py --de 202501 --ate 202612
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil"
DEST = Path("dados/brutos/queimadas")
PROV = Path("dados/brutos/PROVENIENCIA.md")
BIOMA_ALVO = "Pantanal"

# Colunas do CSV de origem, conferidas no cabecalho real em 27/11/2026.
COLUNAS = [
    "id", "lat", "lon", "data_hora_gmt", "satelite", "municipio", "estado",
    "pais", "municipio_id", "estado_id", "pais_id", "numero_dias_sem_chuva",
    "precipitacao", "risco_fogo", "bioma", "frp",
]


def meses(args) -> list[str]:
    if args.meses:
        return args.meses
    if not (args.de and args.ate):
        sys.exit("Informe meses (AAAAMM) ou --de/--ate.")
    ini, fim = int(args.de), int(args.ate)
    out, a, m = [], ini // 100, ini % 100
    while a * 100 + m <= fim:
        out.append(f"{a}{m:02d}")
        m += 1
        if m > 12:
            a, m = a + 1, 1
    return out


def baixa_mes(aamm: str) -> tuple[int, int, int, str]:
    """Baixa um mes em streaming e grava so as linhas do bioma alvo.

    Retorna (total_lidas, total_mantidas, descartadas_sem_coord, sha256_saida).
    """
    url = f"{BASE}/focos_mensal_br_{aamm}.csv"
    destino = DEST / f"focos_pantanal_{aamm}.csv"
    DEST.mkdir(parents=True, exist_ok=True)

    lidas = mantidas = sem_coord = 0

    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        fonte = io.TextIOWrapper(resp, encoding="utf-8", newline="")
        leitor = csv.DictReader(fonte)

        faltando = [c for c in COLUNAS if c not in (leitor.fieldnames or [])]
        if faltando:
            sys.exit(f"{aamm}: cabecalho mudou na origem; faltam {faltando}")

        with destino.open("w", encoding="utf-8", newline="") as saida:
            escritor = csv.DictWriter(saida, fieldnames=COLUNAS,
                                      extrasaction="ignore")
            escritor.writeheader()
            for linha in leitor:
                lidas += 1
                if (linha.get("bioma") or "").strip() != BIOMA_ALVO:
                    continue
                # Ha registros truncados na origem (colunas finais ausentes).
                lat = (linha.get("lat") or "").strip()
                lon = (linha.get("lon") or "").strip()
                if not lat or not lon:
                    sem_coord += 1
                    continue
                try:
                    float(lat), float(lon)
                except ValueError:
                    sem_coord += 1
                    continue
                escritor.writerow({c: (linha.get(c) or "").strip()
                                   for c in COLUNAS})
                mantidas += 1

    sha = hashlib.sha256(destino.read_bytes()).hexdigest()
    return lidas, mantidas, sem_coord, sha


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("meses", nargs="*", help="meses no formato AAAAMM")
    p.add_argument("--de", help="mes inicial AAAAMM")
    p.add_argument("--ate", help="mes final AAAAMM")
    args = p.parse_args()

    linhas_prov = []
    tot_lidas = tot_mantidas = tot_sem_coord = 0

    for aamm in meses(args):
        print(f">> {aamm} ...", flush=True)
        lidas, mantidas, sem_coord, sha = baixa_mes(aamm)
        tot_lidas += lidas
        tot_mantidas += mantidas
        tot_sem_coord += sem_coord
        print(f"   {lidas} lidas | {mantidas} no Pantanal | "
              f"{sem_coord} descartadas sem coordenada")
        linhas_prov.append(
            f"| {aamm} | `focos_pantanal_{aamm}.csv` | "
            f"<{BASE}/focos_mensal_br_{aamm}.csv> | {lidas} | {mantidas} | "
            f"{sem_coord} | `{sha}` |"
        )

    with PROV.open("a", encoding="utf-8") as f:
        f.write("\n## INPE - Programa Queimadas (focos de calor)\n\n")
        f.write(f"- Portal: <https://terrabrasilis.dpi.inpe.br/queimadas/bdqueimadas/>\n")
        f.write(f"- Diretorio de origem: <{BASE}/>\n")
        f.write("- Licenca: CC BY-SA 4.0\n")
        f.write(f"- Filtro aplicado na coleta: `bioma == '{BIOMA_ALVO}'`\n")
        f.write(f"- Coletado em: {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S UTC}\n")
        f.write("- SRC de origem: EPSG:4326 (lat/lon WGS 84); reprojetado para "
                "EPSG:4674 na etapa de preparo.\n\n")
        f.write("| Mes | Arquivo gerado | URL de origem | Linhas lidas | "
                "Focos no Pantanal | Descartados sem coordenada | SHA-256 |\n")
        f.write("|---|---|---|---:|---:|---:|---|\n")
        f.write("\n".join(linhas_prov) + "\n\n")
        f.write(f"**Total:** {tot_lidas} linhas lidas, {tot_mantidas} focos "
                f"mantidos, {tot_sem_coord} descartados por coordenada "
                f"ausente/invalida.\n")

    print(f"\nTotal: {tot_mantidas} focos no Pantanal "
          f"(de {tot_lidas} linhas lidas).")
    print(f"Proveniencia anexada em {PROV}")


if __name__ == "__main__":
    main()
