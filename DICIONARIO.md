# Supressão de vegetação nativa e focos de calor no bioma Pantanal

Dicionário de dados — disciplina CSI803 (Banco de Dados Geográficos, UFOP/DECSI).

Todos os números deste documento foram apurados sobre os dados efetivamente
coletados e preparados, e não sobre a descrição da fonte. As contagens conferem
com o WFS do INPE (`GetFeature&resultType=hits`), consultado em 27/11/2026, e
estão registradas em `docs/validacao_gpkg.txt`.

---

## B.1 Visão geral da base

| Campo | Conteúdo |
|---|---|
| **Título** | Supressão de vegetação nativa e focos de calor no bioma Pantanal (`pantanal_desmatamento_fogo`) |
| **Descrição e finalidade** | Base com os limites territoriais do bioma Pantanal (estados, municípios, limite do bioma), as áreas de supressão anual de vegetação nativa detectadas pelo PRODES, a máscara de corpos d'água, as áreas protegidas (unidades de conservação e terras indígenas) e os focos de calor detectados por satélite. Finalidade: apoiar análises espaço-temporais da pressão sobre a vegetação nativa do Pantanal, relacionando supressão, fogo e áreas protegidas. |
| **Fontes** | **PRODES, hidrografia e camadas auxiliares:** INPE – TerraBrasilis / Programa de Monitoramento dos Biomas Brasileiros (BiomasBR), <https://terrabrasilis.dpi.inpe.br/>, conjunto PRODES Pantanal versão `v20260717`.<br>**Focos de calor:** INPE – Programa Queimadas / BDQueimadas, <https://terrabrasilis.dpi.inpe.br/queimadas/bdqueimadas/>, arquivos mensais em <https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/mensal/Brasil/>. |
| **Data de coleta** | 27/11/2026. URL, `Last-Modified`, tamanho e SHA-256 de cada arquivo em `dados/brutos/PROVENIENCIA.md`. |
| **Versão** | PRODES Pantanal `v20260717` (`Last-Modified` da origem: 20/07/2026). Camadas auxiliares: `Last-Modified` 26/01/2024. Focos de calor: arquivos mensais `focos_mensal_br_202608/202609/202610.csv`. |
| **Licença** | Creative Commons **Atribuição-CompartilhaIgual 4.0 Internacional (CC BY-SA 4.0)**, conforme <https://terrabrasilis.dpi.inpe.br/citacoes-e-licenca-de-uso/>. A cláusula *CompartilhaIgual* obriga a redistribuição sob a mesma licença — ver `LICENSE`. Atribuição obrigatória ao INPE. |
| **Cobertura espacial** | Bioma Pantanal: 22 municípios em Mato Grosso do Sul (MS) e Mato Grosso (MT). Extensão apurada nos dados: **59,1408°W a 54,7939°W, 22,1615°S a 15,6468°S**. Área do bioma declarada na camada de limite: **150.961,06 km²**. |
| **Cobertura temporal** | **PRODES (supressão):** polígonos de **2001 a 2025** (a fonte descreve a série como "desde 2004", mas há 11 polígonos anteriores; os anos **2012 e 2015 estão ausentes**). **PRODES (hidrografia):** imagens de **2000 a 2019**, 13 anos distintos — é uma máscara de referência, não uma série anual. **Focos de calor:** 01/08/2026 00:56 a 31/10/2026 04:19 (GMT). |
| **Volume** | **80.595 feições** em 8 tabelas espaciais, carregadas e validadas no PostGIS (mínimo exigido pelo enunciado: 500). |
| **SRID e justificativa** | **EPSG:4674 (SIRGAS 2000).** É o datum oficial do Brasil e o SRC nativo das camadas do TerraBrasilis. Adotá-lo evita reprojetar o maior volume de dados (mais de 72 mil polígonos), preservando as coordenadas como publicadas pela fonte. Detalhe importante: as 5 camadas auxiliares trazem `.prj` com `AUTHORITY["EPSG","4674"]`, mas **as 2 camadas do PRODES trazem `.prj` no estilo ESRI (`GCS_SIRGAS_2000`) sem nenhum código EPSG**. O datum é o mesmo (SIRGAS 2000, esferoide GRS 1980), então o 4674 foi **atribuído**, nunca reprojetado — ver B.6, item 3. Os focos de calor chegam em lat/lon WGS 84; a diferença entre WGS 84 e SIRGAS 2000 no Brasil é subcentimétrica, muito abaixo da precisão do dado (pixel de 375 m a 2 km), então as coordenadas foram adotadas como 4674 sem transformação de datum. Para medidas métricas, as consultas convertem para `geography` ou reprojetam para EPSG:31981/31982 (SIRGAS 2000 / UTM 21S e 22S). |
| **Escala e precisão** | O PRODES é derivado de imagens **Landsat 5/7/8/9 (30 m)**, **Sentinel-2 (10–20 m)** e **ResourceSat-2 (LISS-3, 23 m)** — as colunas `satelite` e `sensor` registram a plataforma de cada polígono. O menor polígono da base tem área declarada de 0,000001 km² e o maior, 71,337 km². Os focos de calor são o centro do pixel do satélite detector, com precisão da ordem de **375 m (VIIRS) a 2 km (GOES)** conforme a plataforma. |
| **Tratamentos aplicados** | Ver seção B.6. |

### Resumo das tabelas

| Tabela | Geometria | SRID | Registros | Arquivo de origem |
|---|---|---|---:|---|
| `estado` | MultiPolygon | 4674 | 2 | `pantanal.gpkg` |
| `municipio` | MultiPolygon | 4674 | 22 | `pantanal.gpkg` |
| `limite_bioma` | MultiPolygon | 4674 | 1 | `pantanal.gpkg` |
| `unidade_conservacao` | MultiPolygon | 4674 | 19 | `pantanal.gpkg` |
| `terra_indigena` | MultiPolygon | 4674 | 8 | `pantanal.gpkg` |
| `desmatamento_anual` | MultiPolygon | 4674 | 37.152 | `pantanal.gpkg` |
| `foco_calor` | **Point** | 4674 | 8.330 | `pantanal.gpkg` |
| `hidrografia` | MultiPolygon | 4674 | 35.061 | `pantanal_hidrografia.gpkg` |
| `classe_ocupacao` | — | — | 2 | domínio, povoado na carga |
| `satelite` | — | — | 20 | domínio, povoado na carga |
| **Total de feições** | | | **80.595** | |

> `hidrografia` fica em um GeoPackage separado porque, num arquivo único, o
> conjunto chegaria a 96,6 MB — perto demais do limite de 100 MB por arquivo do
> GitHub. Separados, os arquivos têm 47,7 MB e 49,0 MB.

---

## B.2 Descrição das tabelas

### Tabela `estado`

Unidades da federação com área no bioma Pantanal.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 2

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `sigla` | char | 2 · `MS`, `MT` | Não | PK | Sigla da unidade da federação. | `MS` |
| `nome` | varchar | 60 | Não | | Nome da unidade da federação. | `Mato Grosso do Sul` |
| `geocodigo` | char | 2 · único | Não | | Código IBGE da UF. | `50` |
| `area_km2` | numeric | (14,3) · ≥ 0 | Sim | | **Derivada:** área da porção no bioma, `ST_Area(geom::geography)/1e6`. | `97409.626` (MS) |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Limite estadual recortado ao bioma. | (geometria) |

### Tabela `municipio`

Municípios com área no bioma Pantanal.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 22

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `geocodigo` | char | 7 dígitos | Não | PK | Código do município no IBGE. | `5003207` |
| `nome` | varchar | 100 | Não | | Nome oficial do município. | `Corumbá` |
| `sigla_uf` | char | 2 · `MS`, `MT` | Não | FK → `estado.sigla` | **Derivada:** UF obtida por junção espacial (`ST_Intersects` sobre `ST_PointOnSurface`); a origem não traz a UF. | `MS` |
| `area_km2` | numeric | (14,3) · ≥ 0 | Sim | | **Derivada:** `ST_Area(geom::geography)/1e6`. | `64074.625` (Corumbá) |
| `ano_referencia` | smallint | 1990–2030 | Sim | | Coluna `anoderefer` da origem. **Vem nula nas 22 feições.** | `NULL` |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Limite municipal recortado ao bioma. | (geometria) |

Os 22 municípios: Aquidauana, Barão de Melgaço, Bodoquena, Cáceres, Corumbá,
Coxim, Curvelândia, Glória D'Oeste, Itiquira, Juscimeira, Ladário, Lambari
D'Oeste, Miranda, Mirassol d'Oeste, Nossa Senhora do Livramento, Poconé, Porto
Esperidião, Porto Murtinho, Rio Verde de Mato Grosso, Rondonópolis, Santo
Antônio do Leverger e Sonora.

### Tabela `limite_bioma`

Limite oficial do bioma Pantanal adotado pelo PRODES.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 1

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id` | integer | — | Não | PK | Identificador da feição na origem. | `6` |
| `bioma` | varchar | 40 | Não | | Nome do bioma. | `Pantanal` |
| `cd_bioma` | integer | — | Não | | Código do bioma na classificação do IBGE. | `6` |
| `area_km2` | numeric | (14,3) · ≥ 0 | Sim | | Área do bioma, coluna `area_km` da origem. | `150961.062` |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Limite do bioma. | (geometria) |

### Tabela `unidade_conservacao`

Unidades de conservação com área no bioma Pantanal.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 19

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id` | integer | — | Não | PK | Identificador da feição na origem. | `141` |
| `nome` | varchar | 150 | Não | | Nome da unidade de conservação. | `PARQUE ESTADUAL ENCONTRO DAS ÁGUAS` |
| `categoria` | varchar | 80 · ver B.4 | Sim | | Categoria de manejo. | `Parque` |
| `grupo` | varchar | 40 · `PI`, `US` | Sim | | Grupo do SNUC: proteção integral ou uso sustentável. | `PI` |
| `esfera` | varchar | 40 · ver B.4 | Sim | | Esfera administrativa responsável. | `estadual` |
| `ano_criacao` | smallint | 1900–2030 | Sim | | Ano de criação; na origem (`ano_cria`) é texto, convertido para inteiro. | `2004` |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Perímetro da unidade. | (geometria) |

### Tabela `terra_indigena`

Áreas indígenas com área no bioma Pantanal.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 8

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id` | integer | — | Não | PK | Identificador da feição na origem. | `77` |
| `codigo_terra` | integer | único | Não | | Código da terra indígena (`terrai_cod`). | `20001` |
| `nome_terra` | varchar | 150 | Não | | Nome da terra indígena (`terrai_nom`). | `Kadiwéu` |
| `etnia` | varchar | 150 | Sim | | Etnia ou etnias associadas, separadas por vírgula (`etnia_nome`). | `Terena,Kadiwéu` |
| `fase` | varchar | 60 · ver B.4 | Sim | | Fase do processo de regularização (`fase_ti`). | `Regularizada` |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Perímetro da terra indígena. | (geometria) |

### Tabela `desmatamento_anual`

PRODES — incremento anual na supressão da vegetação nativa.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 37.152

> A origem traz 37.155 feições; 3 foram descartadas por serem polígonos
> degenerados de área zero na própria fonte (ver B.5).

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id` | serial | gerado | Não | PK | Identificador interno desta base. | `1` |
| `uuid` | uuid | único | Não | | Identificador da feição na origem; chave natural. | `3c74e870-842b-4631-9907-5aac347b5f50` |
| `classe_principal` | varchar | 30 · `DESMATAMENTO` | Não | FK → `classe_ocupacao.codigo` | Classe temática (`main_class` na origem). | `DESMATAMENTO` |
| `classe` | varchar | 20 · `d2001`…`d2025` | Não | | Classe codificada por ano (`class_name`). | `d2023` |
| `ano` | smallint | 2001–2026 | Não | | Ano de referência do incremento. | `2023` |
| `data_imagem` | date | AAAA-MM-DD | Sim | | Data da imagem em que a supressão foi identificada. | `2023-08-04` |
| `dia_juliano` | smallint | 1–366 | Sim | | Dia juliano da imagem (`julian_day`). | `216` |
| `area_km2` | numeric | (14,6) · ≥ 0 | Não | | Área do polígono em km², conforme a origem (`area_km`). | `0.085505` |
| `sigla_uf` | char | 2 · `MS`, `MT` | Sim | | UF declarada na origem (`state`). | `MT` |
| `orbita_ponto` | varchar | 10 | Sim | | Órbita/ponto da cena Landsat (`path_row`). | `22771` |
| `cena` | integer | — | Sim | | Identificador da cena (`scene_id`). | `389` |
| `nuvem` | smallint | 0 ou 1 | Sim | | Indica supressão sob nuvem (`def_cloud`). Nulo em 33.443 dos 37.152 registros (90%), já contados os 2 saneados. | `0` |
| `origem` | varchar | 40 · ver B.4 | Sim | | Projeto/fonte do polígono (`source`), padronizado em maiúsculas. | `PANTANAL` |
| `satelite` | varchar | 30 · ver B.4 | Sim | FK → `satelite.codigo` | Plataforma da imagem. | `Sentinel-2` |
| `sensor` | varchar | 20 · ver B.4 | Sim | | Sensor da imagem. | `MSI` |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Polígono da área suprimida. | (geometria) |

Distribuição por ano (polígonos): 2001:2 · 2002:7 · 2003:2 · 2004:8.199 ·
2005:3 · 2006:3.583 · 2007:2 · 2008:2.594 · 2009:1 · 2010:2.685 · 2011:1.055 ·
2013:2.340 · 2014:1.179 · 2016:3.045 · 2017:1.550 · 2018:1.495 · 2019:1.317 ·
2020:1.886 · 2021:1.754 · 2022:984 · 2023:894 · 2024:1.336 · 2025:1.239.
**Área total suprimida na série: 16.897,0 km².**

### Tabela `hidrografia`

Máscara de corpos d'água do PRODES.
**Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 35.061

> **Atenção:** são **polígonos de espelho d'água**, não rede de drenagem em
> linha. O esquema de atributos é o mesmo das camadas de supressão do PRODES.
> Esta tabela vem do GeoPackage `pantanal_hidrografia.gpkg`.

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id` | serial | gerado | Não | PK | Identificador interno desta base. | `1` |
| `uuid` | uuid | único | Não | | Identificador da feição na origem. | (uuid) |
| `classe_principal` | varchar | 30 · `HIDROGRAFIA` | Não | FK → `classe_ocupacao.codigo` | Classe temática (`main_class`). | `HIDROGRAFIA` |
| `classe` | varchar | 20 · `hidrografia` | Sim | | Classe detalhada (`class_name`); valor único em toda a tabela. | `hidrografia` |
| `ano` | smallint | 2000–2019 | Sim | | Ano da imagem de referência da máscara. | `2000` |
| `data_imagem` | date | AAAA-MM-DD | Sim | | Data da imagem de referência. | `2000-07-27` |
| `dia_juliano` | smallint | 1–366 | Sim | | Dia juliano da imagem. | `209` |
| `area_km2` | numeric | (14,6) · ≥ 0 | Não | | Área do corpo d'água em km². | `0.005747` |
| `sigla_uf` | char | 2 · `MS`, `MT` | Sim | | UF declarada na origem. | `MT` |
| `orbita_ponto` | varchar | 10 | Sim | | Órbita/ponto da cena. | `22772` |
| `cena` | integer | — | Sim | | Identificador da cena. | `97` |
| `origem` | varchar | 40 | Sim | | Projeto/fonte, padronizado em maiúsculas. | `FA-BIOMAS PANTANAL` |
| `satelite` | varchar | 30 · ver B.4 | Sim | | Plataforma da imagem. **Nula em 2.320 registros.** | `landsat7` |
| `sensor` | varchar | 20 · `ETM`, `TM`, `OLI` | Sim | | Sensor da imagem. **Nulo nos mesmos 2.320 registros.** | `ETM` |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Polígono do corpo d'água. | (geometria) |

### Tabela `foco_calor`

Focos de calor detectados por satélite no bioma Pantanal.
**Geometria:** `Point` · **SRID:** 4674 · **Registros:** 8.330

> Coletados 9.786 focos; 1.456 foram descartados na carga por caírem fora do
> limite do bioma adotado pelo PRODES (ver B.5).

> Única tabela em geometria de ponto. É ela que atende ao requisito de pelo
> menos dois tipos geométricos — **todas** as camadas vetoriais do TerraBrasilis
> são polígonos (ver B.5).

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id_foco` | uuid | — | Não | PK | Identificador do foco na origem (coluna `id`). | `f2bbb489-a717-3669-a1eb-946e8769f5ef` |
| `data_hora_gmt` | timestamp | — | Não | | Data e hora da detecção, em GMT. | `2026-08-01 04:23:00` |
| `satelite` | varchar | 30 · ver B.4 | Não | FK → `satelite.codigo` | Satélite que detectou o foco. | `NOAA-21` |
| `cod_municipio` | char | 7 dígitos | Não | FK → `municipio.geocodigo` | **Derivada:** município obtido por `ST_Within` contra `municipio`. | `5003207` |
| `cod_municipio_src` | char | 7 dígitos | Sim | | Código declarado na origem (`municipio_id`), mantido para conferência. Sem nulos; **diverge de `cod_municipio` em 34 registros**. | `5003207` |
| `bioma` | varchar | 40 · `Pantanal` | Não | | Bioma declarado na origem; define o recorte. | `Pantanal` |
| `dias_sem_chuva` | smallint | ≥ 0 | Sim | | Dias consecutivos sem chuva (`numero_dias_sem_chuva`). Nulo em 53 registros. | `9` |
| `precipitacao_mm` | numeric | (8,2) · ≥ 0 | Sim | | Precipitação estimada em mm. Nula em 53 registros. | `0.00` |
| `risco_fogo` | numeric | (4,2) · 0 a 1 | Sim | | Risco de fogo estimado pelo INPE. **Nulo em 130 registros**, incluindo os que traziam o sentinela `-999` na origem (ver B.5). | `1.00` |
| `frp` | numeric | (10,2) · ≥ 0 | Sim | | *Fire Radiative Power* em MW. **Nulo em 259 registros.** | `1.10` |
| `geom` | geometry | Point, 4674 | Não | | Localização do foco. | `POINT(-57.5 -19.2)` |

### Tabela `classe_ocupacao` (domínio, sem geometria)

Classes temáticas do PRODES. **Registros:** 2 (confirmado na carga)

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `codigo` | varchar | 30 · maiúsculas | Não | PK | Código da classe (interno a esta base). | `DESMATAMENTO` |
| `descricao` | varchar | 120 | Não | | Descrição legível da classe. | `Supressao de vegetacao nativa detectada pelo PRODES` |

### Tabela `satelite` (domínio, sem geometria)

Plataformas orbitais citadas nas duas fontes. **Registros:** 20 (confirmado na carga)

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK/FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `codigo` | varchar | 30 | Não | PK | Código do satélite como aparece na origem. | `landsat8` |
| `nome` | varchar | 60 | Não | | Nome da plataforma. | `Landsat 8` |
| `programa` | varchar | 20 · `PRODES`, `QUEIMADAS`, `AMBOS` | Não | | Programa do INPE em que a plataforma é usada. | `PRODES` |

---

## B.3 Relacionamentos

| Origem | Destino | Tipo | Descrição |
|---|---|---|---|
| `municipio.sigla_uf` | `estado.sigla` | FK 1:N | Cada município pertence a uma UF. Derivado por junção espacial. |
| `foco_calor.cod_municipio` | `municipio.geocodigo` | FK 1:N | Cada foco de calor é atribuído a um município. |
| `foco_calor.satelite` | `satelite.codigo` | FK 1:N | Cada foco foi detectado por uma plataforma. |
| `desmatamento_anual.classe_principal` | `classe_ocupacao.codigo` | FK 1:N | Cada polígono tem uma classe temática. |
| `desmatamento_anual.satelite` | `satelite.codigo` | FK 1:N | Cada polígono vem de uma plataforma. |
| `hidrografia.classe_principal` | `classe_ocupacao.codigo` | FK 1:N | Idem para a máscara de água. |
| `foco_calor.geom` | `municipio.geom` | Espacial | `ST_Within(foco_calor.geom, municipio.geom)`: usada para **derivar** `cod_municipio` e conferir contra `cod_municipio_src`. |
| `desmatamento_anual.geom` | `municipio.geom` | Espacial **N:N** | `ST_Intersects`: um polígono de supressão pode cruzar divisas municipais. Por isso **não** é FK; as consultas recortam com `ST_Intersection` para não contar área em duplicidade. |
| `desmatamento_anual.geom` | `unidade_conservacao.geom` | Espacial N:N | `ST_Intersects` / `ST_Intersection`: supressão sobreposta a áreas protegidas. |
| `desmatamento_anual.geom` | `terra_indigena.geom` | Espacial N:N | `ST_Intersects` / `ST_Intersection`: supressão sobreposta a terras indígenas. |
| `desmatamento_anual.geom` | `hidrografia.geom` | Espacial | `ST_DWithin(..., 1000)` sobre `geography`: supressão a até 1 km de corpo d'água. |
| `foco_calor.geom` | `unidade_conservacao.geom` | Espacial | `ST_Within`: focos de calor dentro de áreas protegidas. |
| *todas as tabelas* | `limite_bioma.geom` | Espacial | `ST_Intersects`: restrição de integridade espacial — toda feição deve cair dentro do bioma. Verificada em `sql/consultas.sql` (consulta 7). |

---

## B.4 Domínios e códigos

| Coluna | Valor | Significado | Ocorrências |
|---|---|---|---:|
| `estado.sigla` | `MS` | Mato Grosso do Sul | 1 |
| | `MT` | Mato Grosso | 1 |
| `desmatamento_anual.classe_principal` | `DESMATAMENTO` | Supressão de vegetação nativa | 37.152 |
| `hidrografia.classe_principal` | `HIDROGRAFIA` | Corpo d'água | 35.061 |
| `desmatamento_anual.classe` | `d2001` … `d2025` | Classe codificada pelo ano (`d` + ano) | — |
| `desmatamento_anual.sigla_uf` | `MS` | Polígono em Mato Grosso do Sul | 19.673 |
| | `MT` | Polígono em Mato Grosso | 17.479 |
| `desmatamento_anual.satelite` | `landsat5` | Landsat 5 | 14.783 |
| | `landsat8` | Landsat 8 | 14.562 |
| | `Sentinel-2` | Sentinel-2 | 3.464 |
| | `landsat7` | Landsat 7 | 3.318 |
| | `landsat9` | Landsat 9 | 635 |
| | `resourcesat-2` | ResourceSat-2 | 334 |
| | `landsat` | Landsat não especificado | 33 |
| | `sentinel` | Sentinel não especificado | 23 |
| `desmatamento_anual.sensor` | `OLI` | Operational Land Imager (Landsat 8/9) | 15.232 |
| | `TM` | Thematic Mapper (Landsat 5) | 14.797 |
| | `MSI` | MultiSpectral Instrument (Sentinel-2) | 3.469 |
| | `ETM` | Enhanced Thematic Mapper (Landsat 7) | 3.320 |
| | `LISS 3` | LISS-3 (ResourceSat-2) | 334 |
| `desmatamento_anual.origem` | `FA-BIOMAS PANTANAL` | Mapeamento do programa BiomasBR | 28.099 |
| | `ANTIGO CERRADO` | Polígono herdado do mapeamento do Cerrado | 5.218 |
| | `PANTANAL` | Mapeamento do projeto PRODES Pantanal | 3.536 |
| | `ANTIGO AMAZONIA` | Polígono herdado do mapeamento da Amazônia | 299 |
| `desmatamento_anual.nuvem` | `0` | Supressão identificada sem obstrução de nuvem | 3.709 |
| | `NULL` | Não informado pela origem | 33.441 |
| `hidrografia.satelite` | `landsat7` | Landsat 7 | 27.210 |
| | `landsat5` | Landsat 5 | 5.360 |
| | `NULL` | Não informado pela origem | 2.320 |
| | `landsat8` | Landsat 8 | 171 |
| `hidrografia.origem` | `FA-BIOMAS PANTANAL` | Mapeamento do programa BiomasBR | 32.454 |
| | `ANTIGO AMAZONIA` | Herdado do mapeamento da Amazônia; são exatamente os 2.320 registros sem `satelite` e sem `sensor` | 2.320 |
| | `ANTIGO CERRADO` | Herdado do mapeamento do Cerrado | 287 |
| `foco_calor.satelite` | `GOES-19` | GOES-19 (geoestacionário) | 3.640 |
| | `NOAA-21` | NOAA-21 (VIIRS) | 1.805 |
| | `NOAA-20` | NOAA-20 (VIIRS) | 1.803 |
| | `NPP-375` | Suomi NPP, VIIRS 375 m | 1.326 |
| | `NPP-375D` | Suomi NPP, VIIRS 375 m diurno | 457 |
| | `AQUA_M-T` | Aqua, MODIS passagem da tarde | 258 |
| | `METOP-B` | MetOp-B | 145 |
| | `TERRA_M-M` | Terra, MODIS passagem da manhã | 133 |
| | `METOP-C` | MetOp-C | 116 |
| | `MSG-03` | Meteosat Second Generation 03 | 41 |
| | `TERRA_M-T` | Terra, MODIS passagem da tarde | 32 |
| | `AQUA_M-M` | Aqua, MODIS passagem da manhã | 30 |
| `foco_calor.bioma` | `Pantanal` | Único valor aceito; define o recorte | 9.786 |
| `unidade_conservacao.grupo` | `US` | Uso sustentável (SNUC) | 13 |
| | `PI` | Proteção integral (SNUC) | 6 |
| `unidade_conservacao.esfera` | `estadual` | Gestão estadual | 13 |
| | `federal` | Gestão federal | 4 |
| | `municipal` | Gestão municipal | 2 |
| `terra_indigena.fase` | `Regularizada` | Terra regularizada | 5 |
| | `Declarada` | Terra declarada | 2 |
| | `Homologada` | Terra homologada | 1 |
| `satelite.programa` | `PRODES` | Plataforma usada no mapeamento anual | 8 |
| | `QUEIMADAS` | Plataforma usada na detecção de focos | 12 |

Os códigos de `classe_ocupacao.codigo` e `satelite.codigo` são **internos a esta
base** e derivam dos valores de texto presentes nos arquivos de origem; não
correspondem a códigos oficiais de nenhum catálogo do INPE.

---

## B.5 Qualidade e limitações

### Características da fonte

- **`hidrografia` são polígonos, não linhas.** A camada "Hidrografia" do PRODES
  é a **máscara de espelhos d'água**, com o mesmo esquema de atributos das
  camadas de supressão. Não é a rede de drenagem. Constatado por
  `DescribeFeatureType` no WFS do INPE, que retorna
  `gml:MultiPolygonPropertyType` para **todas** as nove camadas vetoriais do
  Pantanal. Para análise de rede hidrográfica, use a base da ANA/SNIRH ou do
  IBGE.
- **Cobertura temporal diverge da descrição da fonte.** O TerraBrasilis
  descreve a série como "desde 2004", mas os dados trazem **11 polígonos de
  2001 a 2003** (2001:2, 2002:7, 2003:2). Além disso, os anos **2012 e 2015
  estão completamente ausentes** da série. O `CHECK` do esquema aceita
  2001–2026 justamente por isso. Note ainda que alguns anos têm contagem
  irrisória (2009:1, 2001:2, 2003:2, 2007:2, 2005:3) ao lado de anos com
  milhares de polígonos — a série **não** é homogênea e não deve ser lida como
  um censo anual comparável ano a ano.
- **A hidrografia não é uma série anual.** Suas imagens de referência vão de
  2000 a 2019, com 13 anos distintos: é um mosaico de máscaras de épocas
  diferentes, e não o espelho d'água de um ano específico. Como o Pantanal é uma
  planície sazonalmente alagável, a extensão de água varia enormemente dentro de
  um mesmo ano, o que limita o uso desta camada como referência hidrológica.
- **Área do bioma: calculada x declarada — as camadas são consistentes.** A
  camada de limite declara **150.961,062 km²** em `area_km`; a união geodésica
  dos 22 municípios, calculada pelo PostGIS sobre `geography`, dá
  **150.961,060 km²**. A diferença é de **2 m²** em 151 mil km². As camadas de
  município, estado e limite do bioma são, portanto, mutuamente consistentes, o
  que confirma R4 e R8 (ver B.7).

  > Correção registrada: uma versão anterior deste documento apontava
  > divergência de 0,3%. Era artefato do cálculo de conferência em Python, que
  > usava esfera autálica; o cálculo elipsoidal do PostGIS elimina a diferença.
- **`.prj` sem código EPSG nas camadas do PRODES.** As duas camadas do PRODES
  trazem `GEOGCS["GCS_SIRGAS_2000",...]` sem `AUTHORITY`, enquanto as cinco
  auxiliares declaram `AUTHORITY["EPSG","4674"]`. O datum é o mesmo; o 4674 foi
  atribuído explicitamente e isso está registrado em `docs/log_preparo.txt`
  camada a camada.
- **Focos de calor de satélites diferentes não são comparáveis entre si.** A
  base reúne 12 plataformas com sensibilidades, resoluções e horários de
  passagem distintos — de GOES-19 (geoestacionário, pixel de ~2 km) a VIIRS
  (375 m). O próprio INPE recomenda usar apenas o *satélite de referência* em
  séries temporais. A coluna `satelite` permite esse filtro, mas a base **não**
  o aplica.
- **`municipio.ano_referencia` vem nulo** nas 22 feições. A coluna foi mantida
  por fidelidade ao dado publicado.
- **Nomes de unidades de conservação com acentuação corrompida na origem.**
  Vários registros trazem conversão de caixa aplicada sobre texto mal
  decodificado, por exemplo `RESERVA PARTICULAR DO PATRIMôNIO NATURAL ALEGRIA`
  e `ÁREA DE PROTEçãO AMBIENTAL BAíA NEGRA` (minúsculas onde deveria haver
  maiúsculas acentuadas). Os nomes foram **mantidos como vieram**: corrigi-los
  exigiria adivinhar o texto original. Ao exibi-los, considere normalizar.
- **`def_cloud` com valores fora do domínio.** Dois registros trazem um **ano**
  (2008 e 2014) no lugar do indicador 0/1. A carga converte para `NULL`
  qualquer valor fora de {0,1}, e o esquema tem `CHECK (nuvem IN (0,1))`.
- **`source` com inconsistência de caixa e erro de digitação.** A origem mistura
  `Pantanal` e `pantanal`, e traz um registro com `ANTIGO AMAZIONA` em vez de
  `ANTIGO AMAZONIA`. A carga padroniza em maiúsculas e corrige o erro de
  digitação.
- **`class_name` divergente de `year` em 1 registro:** um polígono tem
  `class_name = 'd2004'` e `year = 2002`. Ambos foram mantidos como vieram.
- **Atributos nulos:** `nuvem` é nulo em 33.441 dos 37.152 polígonos de
  supressão (90%); `satelite` é nulo em 2.320 dos 35.061 polígonos de
  hidrografia; nos focos de calor, `frp` é nulo em 302 registros e
  `dias_sem_chuva`, `precipitacao_mm` e `risco_fogo` em 97.

### Tratamentos que alteraram a contagem

- **3 polígonos descartados** de `desmatamento_anual` (37.155 → 37.152). Os três
  são degenerados **na origem**: têm de 4 a 5 vértices colineares e área
  assinada exatamente zero, ou seja, não são polígonos válidos. Verificado lendo
  os registros 1680, 15631 e 24419 diretamente do `.shp`. O `ST_MakeValid` do
  PostGIS também os reduziria a vazio.
- **Nenhum foco de calor descartado** por coordenada ausente ou inválida nos
  três meses coletados, e nenhum duplicado entre meses.
- **1.456 focos de calor descartados: os dois produtos do INPE discordam sobre
  o limite do Pantanal.** Dos 9.786 focos que o Programa Queimadas rotula como
  `bioma = 'Pantanal'`, 1.456 (15%) **não caem dentro do limite do bioma adotado
  pelo PRODES** — verificado com `ST_Within` contra `limite_bioma`: nenhum dos
  1.456 está dentro. Distribuem-se por 13 municípios, e os três maiores
  (Cáceres 538, Santo Antônio do Leverger 358, Nossa Senhora do Livramento 295)
  **estão** na camada do TerraBrasilis, mas os focos caem na parte do município
  que fica fora do bioma — a camada de municípios vem recortada ao Pantanal.
  Outros dois, **Cuiabá (170 focos) e Várzea Grande (21)**, o TerraBrasilis
  sequer considera pantaneiros.
  Decisão adotada: descartar, para manter a base inteiramente coerente com o
  recorte do PRODES, que é o limite usado por todas as demais camadas — a
  consulta 7 de `sql/consultas.sql` confirma 0 feições fora do bioma. Quem
  precisar da definição de bioma do Programa Queimadas deve refazer a carga sem
  o `JOIN` espacial com `municipio`.
- **`risco_fogo = -999` é sentinela de "sem dado".** 87 registros trazem esse
  valor. A carga o converte para `NULL` e **mantém o foco**: descartar uma
  geometria válida por causa de um atributo faltante perderia dado. Somados aos
  nulos de origem, `risco_fogo` fica nulo em 130 dos 8.330 focos. O mesmo
  tratamento é aplicado a `precipitacao_mm` e `dias_sem_chuva`.
- **Divergência de município nos focos de calor: 34 de 8.330** (0,4%). O
  `cod_municipio` da base é derivado por `ST_Within`; o declarado na origem fica
  em `cod_municipio_src`. São focos próximos a divisas municipais.
- **4 geometrias corrigidas pelo `ST_MakeValid`**, todas em
  `desmatamento_anual`: 2 com `Hole lies outside shell` e 2 com `Nested shells`
  (as outras 7 tabelas entraram com 0 geometrias inválidas). As quatro são casos
  de **aninhamento de anéis**: o agrupamento feito no preparo decide o que é
  anel externo pela orientação, e não por teste de contenção ponto-em-polígono,
  o que não resolve polígonos aninhados. A causa pode ser tanto defeito da
  origem quanto limitação dessa heurística — não dá para separar os dois sem uma
  biblioteca geométrica. O `ST_MakeValid` resolveu todos os casos, e o
  `CHECK (ST_IsValid(geom))` do esquema garante que nada inválido entre.

### Limites de uso

- **Atribuição município ↔ supressão é N:N.** Um polígono de supressão pode
  cruzar divisas municipais. A relação é espacial, não uma FK; somar `area_km2`
  agrupando por município conta área em duplicidade. Use
  `ST_Area(ST_Intersection(...))`, como em `sql/consultas.sql`.
- **PRODES é um retrato anual** e depende de cobertura de nuvens na janela de
  imageamento. A série muda de sensor ao longo do tempo (Landsat 5 → 7 → 8 → 9,
  Sentinel-2, ResourceSat-2), o que afeta a área mínima detectável nos anos
  iniciais e torna a comparação direta entre anos distantes menos confiável.
- **Escala:** a base é adequada a análises regionais do bioma. Não a use para
  análise cadastral ou de vizinhança em escala detalhada; feições próximas às
  divisas podem ser atribuídas ao município vizinho.
- **Recorte temporal dos focos de calor:** agosto a outubro de 2026, o pico da
  estação seca. Não representa o ano inteiro e não deve ser lido como total
  anual.
- **Dado em reprocessamento na origem:** a página de downloads do TerraBrasilis
  exibe o aviso "Este arquivo está sendo reprocessado e será atualizado em
  breve" para parte dos conjuntos. A versão coletada (`v20260717`) e os
  checksums estão fixados em `dados/brutos/PROVENIENCIA.md`.
- **DETER não foi incluído.** Os alertas DETER para o Pantanal existem e são
  públicos, mas o próprio INPE os declara "dado experimental em fase de testes e
  ajustes e portanto pode ser alterado em parte ou todo", e não há camada
  `deter-pantanal` no WFS. Foram deixados fora do escopo por essa instabilidade.

### Validação estrutural já executada

`docs/validacao_gpkg.txt` registra a conferência, feição a feição, das 82.051
geometrias: nenhuma nula, vazia, com anel aberto, com menos de 4 vértices, de
área zero ou fora da convenção de orientação OGC; tipo, `srs_id` e envelope
conferem em todas; as contagens batem com o WFS do INPE.

Essa validação cobre a **estrutura**. A validação **topológica** foi feita no
PostGIS e está em `docs/validacao.txt`. Resultado da carga em banco limpo
(PostgreSQL 18.7, PostGIS 3.7.0):

| Verificação | Resultado |
|---|---|
| Tabelas espaciais / tipos geométricos / SRIDs distintos | 8 / 2 / 1 |
| Total de feições | 80.595 |
| Geometrias nulas, vazias ou inválidas | **0** em todas as 8 tabelas |
| Chaves estrangeiras órfãs | **0** |
| Nomes fora de `snake_case` | **0** |
| `server_encoding` | UTF8 |
| Índices GiST | 8 (mais 3 sobre o cast `geography`) |
| Feições fora do limite do bioma | **0** |

As 7 consultas de `sql/consultas.sql` também foram executadas sem erro; os
resultados estão em `docs/consultas_resultado.txt`.

---

## B.6 Tratamentos aplicados

1. **Coleta reprodutível.** Download por script
   (`scripts/01_coleta_terrabrasilis.sh` e `scripts/02_coleta_queimadas.py`),
   registrando por arquivo a URL, o `Last-Modified`, o tamanho em bytes e o
   SHA-256 em `dados/brutos/PROVENIENCIA.md`. As URLs do TerraBrasilis foram
   obtidas da API de catálogo do portal
   (`/business/api/v1/download/all`), porque a página de downloads é renderizada
   por JavaScript e não expõe os arquivos no HTML.
2. **Filtro no download dos focos de calor.** De 2.360.252 linhas lidas nos três
   CSV mensais do Brasil, foram gravadas as 9.786 com `bioma == 'Pantanal'`, em
   streaming. Os arquivos brutos somam 371 MB e individualmente chegam a 144 MB,
   acima do limite de 100 MB por arquivo do GitHub.
3. **Inspeção do SRC antes de converter.** O `.prj` de cada shapefile foi lido e
   registrado em `docs/log_preparo.txt`. As camadas em SIRGAS 2000 receberam o
   EPSG:4674 por **atribuição**, nunca por reprojeção. O script interrompe a
   execução se encontrar um `.prj` declarando um EPSG diferente de 4674, para
   não corromper coordenadas silenciosamente.
4. **Focos de calor adotados como EPSG:4674** sem transformação de datum, pelo
   motivo explicado em B.1 (diferença subcentimétrica, muito abaixo da precisão
   do dado).
5. **Padronização de nomes** para `snake_case` em português (`class_name` →
   `classe`, `area_km` → `area_km2`, `satellite` → `satelite`, `image_date` →
   `data_imagem`, `path_row` → `orbita_ponto`, `def_cloud` → `nuvem`,
   `scene_id` → `cena`, `source` → `origem`). Texto em UTF-8. A coluna `fid` das
   camadas do PRODES foi renomeada para `fid_origem` no GeoPackage, por ser um
   nome reservado à chave primária pela especificação GeoPackage.
6. **Saneamento estrutural das geometrias**, no preparo: anéis com menos de 4
   vértices ou área zero descartados; anéis fechados; anéis reorientados para a
   convenção OGC (externo anti-horário, buracos horários); anéis agrupados em
   `MULTIPOLYGON` (externo + buracos); geometrias nulas ou vazias descartadas e
   contabilizadas.
7. **Saneamento topológico das geometrias**, na carga: `ST_MakeValid` +
   `ST_CollectionExtract(..., 3)` + `ST_Multi`, com
   `CHECK (ST_IsValid(geom))` e `CHECK (NOT ST_IsEmpty(geom))` no esquema
   garantindo que nada inválido entre.
8. **Correção dos defeitos de origem** listados em B.5: `nuvem` fora de {0,1}
   convertido para `NULL`; `origem` padronizado em maiúsculas e o erro de
   digitação `ANTIGO AMAZIONA` corrigido para `ANTIGO AMAZONIA`.
9. **Tratamento de nulos:** campos vazios de texto convertidos para `NULL` com
   `nullif(trim(...), '')`; nenhum valor foi inventado para preencher lacuna.
10. **Colunas derivadas**, marcadas como tais em B.2: `estado.area_km2`,
    `municipio.area_km2` e `municipio.sigla_uf` (junção espacial com `estado`
    sobre `ST_PointOnSurface`, para evitar ambiguidade em municípios que tocam a
    divisa), e `foco_calor.cod_municipio` (`ST_Within` contra `municipio`).
11. **Tabelas de domínio** (`classe_ocupacao`, `satelite`) povoadas com os
    valores efetivamente observados nos dados, com uma cláusula adicional de
    segurança que insere automaticamente qualquer valor novo que a origem venha
    a trazer, para não quebrar as chaves estrangeiras em uma atualização.
12. **Deduplicação** por `uuid` (PRODES e hidrografia) e por `id_foco` (focos de
    calor), via `ON CONFLICT DO NOTHING`, para tolerar sobreposição entre meses
    coletados.
13. **Separação em dois GeoPackages.** `hidrografia` ficou em arquivo próprio
    porque, reunidas, as camadas somariam 96,6 MB — perto demais do limite de
    100 MB do GitHub. Separadas: 47,7 MB e 49,0 MB.

### Ferramentas

O preparo foi feito com **leitor de Shapefile e escritor de GeoPackage próprios,
escritos em Python puro** (`scripts/lib_shapefile.py` e
`scripts/lib_geopackage.py`, apenas biblioteca padrão), porque a máquina de
desenvolvimento não tinha GDAL/OGR instalado. Os GeoPackages resultantes seguem
a especificação OGC GeoPackage 1.3 e foram conferidos de forma independente por
`scripts/04_valida_gpkg.py`, que relê cada blob com um parser WKB escrito do
zero. A importação no PostGIS continua sendo feita com `ogr2ogr`, conforme o
README.

---

## B.7 Restrições de integridade espaciais (R1–R11 + RT)

Seção redigida segundo a taxonomia da disciplina (aula 9, *Restrições de
Integridade Espaciais*), que define **4 grupos** e **11 restrições numeradas mais
RT**. A prática de anotar cada tabela do esquema físico com as restrições
aplicáveis segue o exemplo do professor na aula 10 (*Mapeamento
Conceitual-Físico*, slide 22, em que `MUNICÍPIO` recebe `R1, R4, R10`).

### B.7.1 Mapa de aplicabilidade

| Tabela | Classe OMT-G | Restrições | Por quê |
|---|---|---|---|
| `estado` | Geo-campo · Subdivisão Planar | **R1, R4, R10, R11** | As 2 UFs recobrem o bioma sem sobreposição e sem vazios |
| `municipio` | Geo-campo · Subdivisão Planar | **R1, R4, R10, R11** | Os 22 municípios recobrem o bioma sem sobreposição e sem vazios |
| `limite_bioma` | Geo-objeto · Polígono | **R8, R10, R11** | É o *todo* da agregação espacial formada pelos municípios |
| `unidade_conservacao` | Geo-objeto · Polígono | **R10, R11** | UCs **podem** se sobrepor em tese (categorias distintas na mesma área), logo **não** se aplica R4 |
| `terra_indigena` | Geo-objeto · Polígono | **R10, R11** | idem |
| `desmatamento_anual` | Geo-objeto · Polígono | **R10, R11, RT** | Polígonos independentes + relacionamento topológico com `limite_bioma` e `municipio` |
| `hidrografia` | Geo-objeto · Polígono | **R10, R11** | idem, sem relacionamento topológico declarado |
| `foco_calor` | Geo-objeto · Ponto | **RT** | Ponto não tem anéis nem fronteira linear: R9, R10 e R11 não se aplicam |
| `classe_ocupacao` | Classe convencional | — | Sem geometria |
| `satelite` | Classe convencional | — | Sem geometria |

### B.7.2 Restrições que NÃO se aplicam a esta base

Registrar a não-aplicabilidade é parte da documentação, não uma lacuna:

| Restrição | Por que não se aplica |
|---|---|
| **R2** Isolinhas | A base não tem geo-campo representado por isolinhas |
| **R3** Tesselação | Nenhuma camada é matricial; o PRODES matricial (GeoTIFF) foi deixado fora do escopo |
| **R5** Rede Triangular Irregular (TIN) | Não há modelagem de superfície |
| **R6** Estrutura arco-nó | Não há rede |
| **R7** Estrutura arco-arco | Não há rede |
| **R9** Linhas | **Não há geometria linear na base.** É consequência direta de a camada "Hidrografia" do PRODES ser máscara de polígonos, e não rede de drenagem — ver B.5 |

### B.7.3 Como cada restrição aplicável é implementada

| Restrição | Enunciado (aula 9) | Implementação nesta base |
|---|---|---|
| **R1** Preenchimento do Plano | "Deve ser possível determinar um único valor para o geo-campo em qualquer ponto da região de interesse" | Função `verifica_r1_r4_municipio()` em `sql/restricoes_espaciais.sql`: confere que a união dos municípios recobre o limite do bioma |
| **R4** Subdivisão Planar | "Polígonos que não se interceptam, não se sobrepõem, e que cobrem todo o espaço de interesse" | Mesma função (parte da sobreposição) **+** `trg_municipio_r4`, que rejeita município novo sobreposto a outro |
| **R8** Agregação Espacial | "Cada parte deve estar inteiramente contida no todo, e o todo deve ser inteiramente coberto pelas partes" | `verifica_r8_agregacao()` **+** `trg_municipio_r8`, que rejeita município não contido em `limite_bioma` |
| **R10** Polígonos Simples | "Polígonos são linhas fechadas", sem auto-interseção, com n > 3 e v₀ = v_{n−1} | `CHECK (ST_IsValid(geom))` no `schema.sql`: no PostGIS, `ST_IsValid` reprova auto-interseção e anel não fechado. **Também verificada antes da carga** por `scripts/04_valida_gpkg.py`, que confere anel a anel o fechamento e o mínimo de 4 vértices |
| **R11** Regiões poligonais | "Polígonos com ilhas e buracos"; P₀ anti-horário, buracos horário | `CHECK (ST_IsValid(geom))` (reprova anel mal aninhado) **+** a orientação é garantida na origem: `scripts/lib_shapefile.py` reorienta os anéis para a convenção OGC — externo anti-horário, buraco horário — que é exatamente a regra de R11 |
| **RT** Topológicas | Restrição derivada do relacionamento espacial topológico | `trg_foco_rt` (foco deve estar dentro de um município) e `trg_desmatamento_rt` (polígono deve intersectar o bioma) |

### B.7.4 Escolha de implementação: triggers, e por que não assertions

A aula 9 (slide 4) determina que "as restrições inerentes aos problemas podem ser
definidas via **triggers** e **assertions**".

**`CREATE ASSERTION` faz parte do padrão SQL mas não é implementado pelo
PostgreSQL** (nem por nenhum SGBD de grande porte). Restrições que envolvem a
tabela inteira — como a cobertura total exigida por R1, R4 e R8 — portanto não
podem ser declaradas; foram implementadas como **funções de verificação**, que
devolvem as violações e são chamadas na validação.

Restrições verificáveis linha a linha viraram **triggers** de fato.

As restrições ficam em **`sql/restricoes_espaciais.sql`**, aplicado **depois** de
`sql/carga.sql`, por dois motivos: não alterar o `schema.sql` já validado, e não
submeter a carga de 72 mil polígonos a um teste espacial por linha, o que a
tornaria inviável. Em troca, as restrições protegem as alterações **posteriores**
à carga, não a carga em si — que é validada por `sql/validacao.sql`.

### B.7.5 Resultado da verificação

Medido no banco carregado (ver `docs/validacao_restricoes.txt`):

| Restrição | Verificação | Resultado |
|---|---|---|
| R4 | Pares de municípios sobrepostos | **0** |
| R4 | Pares de estados sobrepostos | **0** |
| R4 / R1 | Área do bioma não coberta pelos municípios | **837 m²** em 151 mil km² (0,0000006%) |
| R8 | Municípios fora do bioma (tolerância 1.000 m²) | **0** — maior sobra: **0,07 m²**; ver B.7.6 |
| R8 | Área de município fora do bioma | **0,000000 km²** |
| RT | Focos de calor fora do município da FK | **0** |
| RT | Feições fora do limite do bioma | **0** (`desmatamento_anual` e `foco_calor`) |
| R10 / R11 | Geometrias inválidas | **0** nas 8 tabelas |

União dos 22 municípios: **150.961,060 km²**; limite do bioma: **150.961,062
km²** — diferença de 2 m². A base é, portanto, uma instância verificada de **R4 (subdivisão planar)**
e **R8 (agregação espacial)**.

### B.7.6 Topologia exata x tolerância métrica

A verificação de R8 revelou um ponto que vale registrar, porque liga diretamente
a aula 9 (*"a topologia é uma geometria qualitativa"*) ao dado real.

**`ST_Within(municipio, limite_bioma)` é VERDADEIRO em apenas 1 dos 22
municípios.** Nos outros 21 é falso — mas a maior área de município que fica
fora do bioma é de **0,07 m²**, sete centésimos de metro quadrado.

A explicação está na matriz **DE-9IM**. A função `verifica_de9im_municipio()`
de `sql/restricoes_espaciais.sql` mostra que a matriz município × bioma é
`212111212` para todos eles, e não a máscara `T*F**F***` que a aula 9
(slide 38) associa a *Within*. A terceira
célula, `dim(A° ∩ B⁻) = 2`, diz que o **interior do município intersecta o
exterior do bioma em área** — e isso é verdade, ainda que essa área seja
microscópica.

Ou seja: **os predicados topológicos são exatos e binários; não têm tolerância.**
Uma sobra de 0,07 m², irrelevante para qualquer uso da base, é suficiente para
`ST_Within` retornar falso.

Consequência prática adotada aqui: as restrições R4, R8 e seus triggers em
`sql/restricoes_espaciais.sql` são formuladas com **tolerância por área**
(`ST_Area(ST_Difference(...)) > 1000 m²`), e **não** com o predicado topológico
puro. Sem isso, os triggers rejeitariam os próprios dados oficiais do INPE. A
tolerância de 1.000 m² está três ordens de grandeza acima da maior sobra
observada e quatro abaixo do menor polígono da base.

### B.7.8 Por que R4 não usa `ST_Overlaps`

Registro de um erro encontrado e corrigido durante a implementação, porque ele
é consequência direta da semântica DE-9IM ensinada na disciplina.

A primeira versão do trigger `trg_municipio_r4` usava `ST_Overlaps` para
detectar municípios sobrepostos. **O teste negativo T4 passou quando deveria
falhar:** inserir um município com geometria *idêntica* à de Corumbá foi aceito.

A causa está na definição do predicado. A aula 9 (slide 16) define *Sobrepõe*
formalmente:

> *A sobrepõe B ⇔ dim A° = dim B° = dim(A° ∩ B°) ∧ (A ∩ B ≠ A) ∧ (A ∩ B ≠ B)*

As duas últimas condições são exatamente o que exclui igualdade e contenção.
Logo:

- `ST_Overlaps(A, A)` é **falso** (todos os pontos em comum);
- `ST_Overlaps(A, B)` é **falso** quando B está contido em A.

Um município duplicado ou contido em outro escapava da restrição.

A condição correta de R4 — *"polígonos que não se interceptam, não se
sobrepõem"* (aula 9, slide 13) — é que a **interseção dos interiores seja
vazia**. Na matriz DE-9IM isso é a máscara **`T********`**, que testa
`dim(A° ∩ B°) ≠ ∅` e é verdadeira também para contenção e igualdade. Municípios
meramente adjacentes têm interiores disjuntos e continuam aceitos, como R8(3)
exige ("toca ou disjunto").

A formulação final, em `sql/restricoes_espaciais.sql`, é:

```sql
ST_Relate(a.geom, b.geom, 'T********')
AND ST_Area(ST_Intersection(a.geom, b.geom)::geography) > 1000.0
```

O segundo termo é a tolerância discutida em B.7.6, sem a qual os slivers de
fronteira dos dados do INPE disparariam a restrição.

Os testes negativos estão em `sql/teste_restricoes.sql` e sua saída em
`docs/validacao_restricoes.txt`: 5 violações distintas rejeitadas e 1 inserção
válida aceita, todas em transações revertidas.

### B.7.9 Exceção documentada: sobreposição no incremento anual

`desmatamento_anual` tem **20 pares de polígonos do mesmo ano que se sobrepõem** (`ST_Overlaps`), o que contraria a semântica de
"incremento anual" — um polígono de supressão de um ano não deveria dividir área
com outro do mesmo ano. A área de interseção de todos eles é inferior a 100 m²,
ou seja, são *slivers* de vetorização, não dupla contagem real. Por isso **não**
foi criado trigger R4 para essa tabela: ele rejeitaria dados legítimos da fonte.
A função `verifica_r4_desmatamento()` de `sql/restricoes_espaciais.sql` lista
os casos: a maior área de sobreposição somada em um ano é de **0,90 m²** (2023);
nos demais anos o total arredonda para zero.
