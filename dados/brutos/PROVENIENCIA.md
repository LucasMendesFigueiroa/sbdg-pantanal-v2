# Proveniencia dos dados brutos

Gerado por `scripts/01_coleta_terrabrasilis.sh` em 2026-11-27 15:10:01 UTC.

## INPE - TerraBrasilis

- Portal: <https://terrabrasilis.dpi.inpe.br/>
- Catalogo consultado: `https://terrabrasilis.dpi.inpe.br/business/api/v1/download/all`
- Licenca: Creative Commons Atribuicao-CompartilhaIgual 4.0 Internacional (CC BY-SA 4.0)
- Versao do conjunto PRODES Pantanal: v20260717

| Camada | Arquivo | URL de origem | Last-Modified | Bytes | SHA-256 |
|---|---|---|---|---:|---|
| municipio | `municipalities_pantanal_biome.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-aux/vector/municipalities_pantanal_biome.zip> | Fri, 26 Jan 2024 15:20:32 GMT | 849471 | `a3f95a0934e61f040c9099fb3da022566ee4d5fac1927425d79bc895e86083f7` |
| estado | `states_pantanal_biome.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-aux/vector/states_pantanal_biome.zip> | Fri, 26 Jan 2024 15:20:32 GMT | 514628 | `b277dbce66fa2c26728bd1db38e96b94212087698d5315d6cad8dd21b38e4732` |
| limite_bioma | `biome_border.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-aux/vector/biome_border.zip> | Fri, 26 Jan 2024 15:20:32 GMT | 405403 | `97ebb21755b043f2f98d5b794179e01452fc8a3d86ac3766d0ca3e814e4087be` |
| unidade_conservacao | `conservation_units_pantanal_biome.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-aux/vector/conservation_units_pantanal_biome.zip> | Fri, 26 Jan 2024 15:20:32 GMT | 152747 | `941070c4cad4263de9d27d2a269d05650618a7f67cddb7a28a576f0f94a53164` |
| terra_indigena | `indigenous_area_pantanal_biome.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-aux/vector/indigenous_area_pantanal_biome.zip> | Fri, 26 Jan 2024 15:20:32 GMT | 210038 | `feee39b2a86e03c924f8e132ef32137855392bd0bf3d25e9a06164a9782e76fb` |
| desmatamento_anual | `yearly_deforestation_biome_pantanal_v20260717.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-prodes/vector/yearly_deforestation_biome_pantanal_v20260717.zip> | Mon, 20 Jul 2026 11:55:18 GMT | 18117779 | `07fc3ff5bf2510ceecc22e63882e974ac5e1cbe7415051a18fb99ca99c16b2e6` |
| hidrografia | `hydrography_biome_pantanal_v20260717.zip` | <https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-prodes/vector/hydrography_biome_pantanal_v20260717.zip> | Mon, 20 Jul 2026 11:55:17 GMT | 26719261 | `0732e164b7f3fb9719dfb9613a475825bf14637dd39d0826cd4e7bcd3a7de790` |

## INPE - Programa Queimadas (focos de calor)

- Portal: <https://terrabrasilis.dpi.inpe.br/queimadas/bdqueimadas/>
- Diretorio de origem: <https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil/>
- Licenca: CC BY-SA 4.0
- Filtro aplicado na coleta: `bioma == 'Pantanal'`
- Coletado em: 2026-11-27 15:10:29 UTC
- SRC de origem: EPSG:4326 (lat/lon WGS 84); reprojetado para EPSG:4674 na etapa de preparo.

| Mes | Arquivo gerado | URL de origem | Linhas lidas | Focos no Pantanal | Descartados sem coordenada | SHA-256 |
|---|---|---|---:|---:|---:|---|
| 202608 | `focos_pantanal_202608.csv` | <https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil/focos_mensal_br_202608.csv> | 651243 | 5513 | 0 | `52791b6340d111a3f9c3c01b8cd1eb532226b4c3c88d5025427dcd54a40f28eb` |
| 202609 | `focos_pantanal_202609.csv` | <https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil/focos_mensal_br_202609.csv> | 777214 | 3857 | 0 | `f3291c962022d961d7a4fa66918d7889a6ce8a1a7d4983ba62333effaf586627` |
| 202610 | `focos_pantanal_202610.csv` | <https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil/focos_mensal_br_202610.csv> | 931795 | 416 | 0 | `9de763eeb94ad88ffc5a09b32149eec6fd1cd232e0c40a44b33d65c3b9607b4c` |

**Total:** 2360252 linhas lidas, 9786 focos mantidos, 0 descartados por coordenada ausente/invalida.
