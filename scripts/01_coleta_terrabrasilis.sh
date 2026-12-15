#!/usr/bin/env bash
# =============================================================================
# CSI803 - Banco de Dados Geograficos (UFOP/DECSI)
# E1 - Coleta das camadas vetoriais do bioma Pantanal no INPE/TerraBrasilis.
#
# Fonte : INPE - TerraBrasilis (https://terrabrasilis.dpi.inpe.br)
# Licenca: CC BY-SA 4.0 - atribuicao obrigatoria ao INPE.
#
# As URLs abaixo foram obtidas da API de catalogo do proprio TerraBrasilis
# (https://terrabrasilis.dpi.inpe.br/business/api/v1/download/all), porque a
# pagina /downloads/ e renderizada por JavaScript e nao expoe os arquivos no
# HTML. Data da consulta: 27/11/2026.
#
# Uso: bash scripts/01_coleta_terrabrasilis.sh
# =============================================================================
set -euo pipefail

BASE="https://terrabrasilis.dpi.inpe.br"
DEST="dados/brutos/terrabrasilis"
PROV="dados/brutos/PROVENIENCIA.md"

# camada|caminho na origem
CAMADAS=(
  "municipio|/download/dataset/pantanal-aux/vector/municipalities_pantanal_biome.zip"
  "estado|/download/dataset/pantanal-aux/vector/states_pantanal_biome.zip"
  "limite_bioma|/download/dataset/pantanal-aux/vector/biome_border.zip"
  "unidade_conservacao|/download/dataset/pantanal-aux/vector/conservation_units_pantanal_biome.zip"
  "terra_indigena|/download/dataset/pantanal-aux/vector/indigenous_area_pantanal_biome.zip"
  "desmatamento_anual|/download/dataset/pantanal-prodes/vector/yearly_deforestation_biome_pantanal_v20260717.zip"
  "hidrografia|/download/dataset/pantanal-prodes/vector/hydrography_biome_pantanal_v20260717.zip"
)

mkdir -p "$DEST"

{
  echo "# Proveniencia dos dados brutos"
  echo
  echo "Gerado por \`scripts/01_coleta_terrabrasilis.sh\` em $(date -u '+%Y-%m-%d %H:%M:%S UTC')."
  echo
  echo "## INPE - TerraBrasilis"
  echo
  echo "- Portal: <https://terrabrasilis.dpi.inpe.br/>"
  echo "- Catalogo consultado: \`${BASE}/business/api/v1/download/all\`"
  echo "- Licenca: Creative Commons Atribuicao-CompartilhaIgual 4.0 Internacional (CC BY-SA 4.0)"
  echo "- Versao do conjunto PRODES Pantanal: v20260717"
  echo
  echo "| Camada | Arquivo | URL de origem | Last-Modified | Bytes | SHA-256 |"
  echo "|---|---|---|---|---:|---|"
} > "$PROV"

for item in "${CAMADAS[@]}"; do
  nome="${item%%|*}"
  path="${item#*|}"
  arq="$(basename "$path")"
  url="${BASE}${path}"

  echo ">> ${nome}: ${arq}"
  curl -sSL --fail --retry 3 --retry-delay 2 --max-time 600 "$url" -o "${DEST}/${arq}"

  # cabecalhos da origem, para registrar versao e tamanho declarados
  hdr="$(curl -sSI --max-time 60 "$url" | tr -d '\r')"
  lastmod="$(printf '%s\n' "$hdr" | awk -F': ' 'tolower($1)=="last-modified"{print $2}')"
  clen="$(printf '%s\n' "$hdr" | awk -F': ' 'tolower($1)=="content-length"{print $2}')"
  sha="$(sha256sum "${DEST}/${arq}" | cut -d' ' -f1)"
  real="$(wc -c < "${DEST}/${arq}" | tr -d ' ')"

  if [ -n "$clen" ] && [ "$clen" != "$real" ]; then
    echo "   !! AVISO: Content-Length=${clen} difere do arquivo baixado=${real}" >&2
  fi

  printf '| %s | `%s` | <%s> | %s | %s | `%s` |\n' \
    "$nome" "$arq" "$url" "${lastmod:-n/d}" "$real" "$sha" >> "$PROV"
done

echo
echo "Coleta concluida. Proveniencia registrada em ${PROV}"
ls -l "$DEST"
