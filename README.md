# SBDG Pantanal — supressão de vegetação nativa e focos de calor

**Projeto Prático · CSI803 — Banco de Dados Geográficos · UFOP/DECSI**
Lucas Mendes Figueiroa

Sistema de Banco de Dados Geográfico sobre o bioma Pantanal, com aplicação web
própria para exibição de mapas, consulta espacial e entrada de dados.

---

## 1. O problema

> **Onde, quando e sob que pressão o Pantanal perdeu vegetação nativa e pegou
> fogo?**

O Pantanal concentra dois processos que os dados públicos descrevem
separadamente: a **supressão anual de vegetação nativa**, medida pelo PRODES, e
os **focos de calor** detectados por satélite. Cada um tem seu portal, seu
formato e seu recorte. Olhados lado a lado, não respondem perguntas simples:

- quanta mata foi suprimida **dentro** de uma unidade de conservação?
- quantos focos caíram **dentro** de uma terra indígena?
- quanta supressão aconteceu a **menos de 1 km** de um corpo d'água?
- num pedaço qualquer do mapa que eu escolher, **o que há ali**?

Nenhuma dessas perguntas se responde com planilha, porque todas dependem de
**relação espacial** — conter, cruzar, distar. É o que um SBDG resolve, e é o
que este sistema faz: as perguntas viram `ST_Within`, `ST_Intersects`,
`ST_Intersection` e `ST_DWithin` executados **dentro do banco**.

---

## 2. A solução

```
Navegador — Leaflet + Chart.js
      │  HTTP · GeoJSON
      ▼
Flask (Python 3.14) + psycopg 3
      │  SQL espacial
      ▼
PostgreSQL 19 + PostGIS 3.7 — banco `pantanal` (EPSG:4674)
```

A aplicação é **cliente do SGBD por driver**. Não é a interface do PostgreSQL,
não é linha de comando e não é o QGIS — é o que o enunciado exige. Nenhum
cálculo geométrico acontece em Python: o Python monta SQL, liga parâmetros e
transporta o resultado.

### O que a aplicação faz

| Aba | O que oferece |
|---|---|
| **Camadas** | 8 camadas ligáveis sobre imagem de satélite, com filtros por ano, UF, município, período, satélite e risco de fogo |
| **Consultas** | As 7 consultas espaciais da disciplina, com resultado em tabela e realce no mapa |
| **Recorte** | Polígono desenhado à mão ou ponto + raio; o PostGIS responde o que há dentro |
| **Registro** | Inserção de **pontos** (focos de calor) e **áreas** (supressão, UCs, TIs e hidrografia) pelo mapa, com restrições de integridade espaciais atuando |
| **Gráficos** | Série histórica, ranking de municípios, composição por satélite, focos por mês e distribuição de risco |

### Um ponto que engana à primeira vista

As camadas de município e estado vêm do INPE **já recortadas pelo limite do
bioma** (`municipalities_pantanal_biome`). A geometria guardada é a parte do
município que está dentro do Pantanal, não o município inteiro — por isso as
formas não coincidem com as de um mapa comum, e Bodoquena aparece com 32 km²
dos seus ~2.500.

A prova de que o recorte é exato: a área do bioma, a soma das áreas dos 22
municípios e a área da união deles dão todas **150.961 km²**. Os municípios
ladrilham o bioma sem sobra nem sobreposição — que é também a razão de a área
suprimida recortada por município bater exatamente com a área bruta do PRODES.

A aplicação sinaliza isso em três lugares: no nome da camada, numa etiqueta
`RECORTE` e numa nota fixa no painel. A coluna chama-se `area_no_bioma_km2`,
não `area_km2`, para que o número diga o que é.

### E são 22 municípios mesmo?

São. Conferido em três níveis independentes:

| Fonte | Resultado |
|---|---|
| Shapefile baixado do INPE, SHA-256 conferido | 22 feições |
| `staging` → tabela `municipio` | 22 → 22, nenhum perdido na carga |
| WFS do TerraBrasilis, consultado hoje | `numberMatched="22"` |

E as listas batem **nome a nome e geocódigo a geocódigo** com a do servidor
oficial. Para repetir a conferência:

```bash
python scripts/07_confere_municipios_inpe.py
```

Parece pouco porque os municípios do Pantanal são enormes: **Corumbá sozinho
responde por 64.075 km², 42% do bioma**. Para comparação, a mesma camada do
INPE no Cerrado devolve 1.433 municípios — não há corte artificial, o Pantanal
tem 22 mesmo.

Quem abre o TerraBrasilis e vê mais municípios provavelmente está olhando o
grupo **"Brasil"**, que o site carrega por padrão e que traz camadas de
abrangência nacional. As camadas do bioma ficam no grupo **"Pantanal"**,
marcadas `prodes-pantanal-nb` — o mesmo workspace que este projeto usa.

### Telas

| | |
|---|---|
| ![Mapa e camadas](docs/capturas/01-mapa-camadas.jpg) | ![Consulta com realce](docs/capturas/02-consulta-destaque.jpg) |
| Camadas, filtros e legenda sobre imagem de satélite | Consulta 2 com os municípios realçados no mapa |
| ![Recorte por raio](docs/capturas/03-recorte-raio.jpg) | ![Restrição espacial](docs/capturas/04-restricao-espacial-recusa.jpg) |
| Raio de 25 km medido em metros sobre `geography` | **O trigger recusando um foco fora do bioma** |

Mais em [`docs/capturas/`](docs/capturas/).

O seletor no canto do mapa tem a opção **"Sem mapa base"**: desligada a imagem
de satélite, as 8 camadas continuam na tela — porque vêm do PostGIS, não do
fundo. É também o modo que permite rodar o sistema sem internet.

Os defeitos encontrados durante a construção, o que causava cada um e o
que ainda está em aberto: [`docs/bugs.md`](docs/bugs.md).

---

## Entrega no Moodle

O enunciado pede *"os arquivos (código-fonte, arquivos de configuração, etc.)
do projeto"*. Os dados não são exigidos — e isso resolve um problema prático:
o projeto inteiro tem 261 MB, dos quais 166 MB são os `.zip` brutos do INPE,
acima do que o Moodle costuma aceitar.

```powershell
.\setup\01_empacota_entrega.ps1
```

| Perfil | Tamanho | O que leva |
|---|---:|---|
| `codigo` (padrão) | **1,4 MB** | Código, SQL, documentação, capturas e `PROVENIENCIA.md` |
| `geopackage` | ~95 MB | O acima mais os GeoPackages: recria o banco sem internet |
| `completo` | ~261 MB | Tudo, inclusive os `.zip` originais do INPE |

O perfil padrão deixa os dados de fora mas mantém
`dados/brutos/PROVENIENCIA.md`, com URL e **SHA-256** de cada arquivo — quem
receber baixa do INPE e confere que é o mesmo byte. O script sempre exclui
`.git`, `.venv`, `__pycache__` e o `.env` com as credenciais; o `.env.example`
vai junto como modelo.

Verificado no pacote gerado: 74 arquivos, nenhum `.env`, bibliotecas de
`static/vendor/` incluídas — a aplicação abre sem internet.

---

## 3. A base de dados

| Tabela | Geometria | SRID | Registros | Conteúdo |
|---|---|---|---:|---|
| `estado` | MultiPolygon | 4674 | 2 | UFs com área no bioma (MS, MT) |
| `municipio` | MultiPolygon | 4674 | 22 | Municípios do bioma |
| `limite_bioma` | MultiPolygon | 4674 | 1 | Limite oficial do Pantanal |
| `unidade_conservacao` | MultiPolygon | 4674 | 19 | Áreas protegidas |
| `terra_indigena` | MultiPolygon | 4674 | 8 | Áreas indígenas |
| `desmatamento_anual` | MultiPolygon | 4674 | 37.152 | PRODES, incremento anual 2001–2025 |
| `hidrografia` | MultiPolygon | 4674 | 35.061 | Máscara de corpos d'água |
| `foco_calor` | **Point** | 4674 | 8.330 | Focos de calor, ago–out/2026 |
| `classe_ocupacao` · `satelite` | — | — | 2 · 20 | Tabelas de domínio |

**8 tabelas espaciais · 2 tipos geométricos · 80.595 feições.** Validadas:
0 geometrias inválidas, vazias ou nulas, SRID único, 0 chaves órfãs.

A modelagem (OMT-G, DER, mapeamento conceitual→físico), o dicionário de dados e
a proveniência estão em [`DICIONARIO.md`](DICIONARIO.md) e [`docs/`](docs/).

### Origem e licença

Dados do **INPE** — TerraBrasilis/PRODES (versão `v20260717`) e Programa
Queimadas, coletados em 27/11/2026, sob **CC BY-SA 4.0**. URL, `Last-Modified`,
tamanho e SHA-256 de cada arquivo em
[`dados/brutos/PROVENIENCIA.md`](dados/brutos/PROVENIENCIA.md).

A cláusula *CompartilhaIgual* obriga a redistribuir sob a mesma licença: os
dados continuam **CC BY-SA 4.0** e o código é MIT — ver [`LICENSE`](LICENSE).
Ao usar esta base, cite também as fontes originais (seção 7).

---

## 4. Como rodar

### Pré-requisitos

| Componente | Versão testada |
|---|---|
| PostgreSQL | **19.0** (x86_64-windows, msvc-19.44.35230) |
| PostGIS | **3.7.0** — GEOS 3.15.1, PROJ 9.8.1 |
| Python | **3.14.6** |
| GDAL (`ogr2ogr`) com driver PostgreSQL | 3.13 (vem com o QGIS) |

> **Sobre o `ogr2ogr`.** O *bundle* PostGIS para o PostgreSQL 19 traz um GDAL
> **sem** o driver `PostgreSQL` — só `PGDUMP`. O script de carga procura
> sozinho um `ogr2ogr` capaz (no *bundle*, no QGIS, no OSGeo4W ou no PATH) e,
> se não encontrar nenhum, usa a rota `PGDump` + `psql`, que funciona apenas
> com o que o *bundle* oferece. Nos dois casos não há nada a configurar.

Instalação do PostgreSQL e do PostGIS no Windows:
[`docs/INSTALACAO.md`](docs/INSTALACAO.md).

### Passo 1 — Banco de dados

```powershell
.\setup\00_recria_banco.ps1 -Force
```

Um comando faz tudo: cria o banco, instala o PostGIS, aplica o esquema, carrega
os dois GeoPackages em *staging*, move para as tabelas definitivas, cria as
visões materializadas, instala as restrições espaciais e valida.

Leva alguns minutos — quase todo o tempo é a construção das visões
materializadas (seção 5). Os relatórios ficam em `docs/validacao.txt`,
`docs/validacao_agregados.txt` e `docs/validacao_restricoes.txt`.

A senha do PostgreSQL vem de `PGPASSWORD` ou do `pgpass.conf`; nenhuma senha é
gravada no script.

### Passo 2 — Aplicação

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env     # ajuste usuário e senha
.venv\Scripts\python servidor.py
```

Abra **<http://localhost:5000>**.

Para conferir a ligação com o banco: <http://localhost:5000/api/saude>.

---

## 5. Decisões de projeto

As três que mais mudaram o resultado.

### 5.1 Visões materializadas para as consultas caras

As consultas 2, 4 e 6 custam **92 s, 136 s e 55 s** neste banco. Não é SQL mal
escrito: é o preço de recortar 37.152 polígonos contra 22 municípios com
`ST_Intersection` e de cruzá-los com 35.061 corpos d'água. Tolerável num
relatório rodado uma vez; inviável numa tela.

`sql/app_agregados.sql` materializa esse trabalho uma vez, na carga. A
aplicação lê das visões e responde em milissegundos — mas **mantém a consulta
espacial original acessível**: a caixa "executar a consulta espacial ao vivo"
(ou `?direto=1` na API) roda a original e permite comparar.

Conferido pelo script de comparação, as duas rotas devolvem resultado
**idêntico**:

| Consulta | Direta | Visão | Ganho |
|---|---:|---:|---:|
| 2 — área por município | 44,39 s | 0,005 s | 9.413× |
| 4 — supressão a 1 km de água | 48,40 s | 0,007 s | 7.369× |
| 5 — sobreposição com TI | 0,31 s | 0,006 s | 57× |
| 6 — supressão × focos | 41,08 s | 0,010 s | 4.038× |

### 5.2 Recorte por janela, simplificação por zoom

72 mil polígonos não cabem numa resposta. Toda camada é recortada pela janela
do mapa com o operador `&&` — que cai nos índices GiST — e simplificada
conforme o zoom, com a precisão da coordenada reduzida em zoom distante.

Para a simplificação de **desenho** usa-se `ST_Simplify`, não
`ST_SimplifyPreserveTopology`: medido nas 2.000 maiores feições da hidrografia,
**1.653 ms contra 151 ms**, 10×. A geometria simplificada é descartável — serve
para desenhar e nunca volta para nenhuma tabela, então a preservação de
topologia não compra nada aqui. A tolerância fica abaixo de um pixel de tela e,
a partir do zoom 13, é zero.

Resultado: nenhuma camada passa de **0,20 s**.

### 5.3 Entrada de dados como demonstração da integridade espacial

Registrar um foco clicando no mapa não é enfeite: é o que torna visível a
restrição topológica da aula 9. O município **não** é informado pelo usuário —
é derivado no banco por `ST_Within`, e o trigger `trg_foco_rt` confere o
resultado. Três comportamentos:

| Ação | Resposta do banco |
|---|---|
| Clicar dentro do bioma | Aceita e deriva o município (ex.: 5003207, Corumbá) |
| Clicar fora do bioma | `RT violada: o foco ... nao esta dentro de nenhum municipio do bioma` |
| Declarar município errado | `RT violada: o foco ... esta em 5003207 mas declara cod_municipio = 5102504` |

Os registros feitos pela aplicação ficam marcados com
`origem_registro = 'USUARIO'`, aparecem em cor distinta no mapa, são excluídos
das estatísticas e **só eles podem ser apagados** — a aplicação se recusa a
remover dado oficial do INPE.

---

## 6. Estrutura

```
sbdg-pantanal/
├── servidor.py                  # ponto de entrada
├── requirements.txt · .env.example
├── app/
│   ├── __init__.py              # app factory, JSON em ISO 8601
│   ├── db.py                    # pool psycopg, GeoJSON montado pelo PostGIS
│   ├── camadas.py               # /api/camadas  — bbox + simplificação por zoom
│   ├── consultas.py             # /api/consultas — as 7 consultas
│   ├── espacial.py              # /api/espacial — polígono desenhado e raio
│   ├── edicao.py                # /api/focos    — entrada de dados
│   └── estatisticas.py          # /api/stats    — séries dos gráficos
├── static/  ├─ js/mapa.js · js/painel.js  └─ css/estilo.css
├── templates/index.html
├── setup/00_recria_banco.ps1    # recria o banco do zero
├── sql/
│   ├── schema.sql               # tabelas, CHECKs, FKs, índices GiST
│   ├── carga.sql                # staging → definitivo
│   ├── app_edicao.sql           # coluna origem_registro
│   ├── app_agregados.sql        # visões materializadas
│   ├── restricoes_espaciais.sql # R1, R4, R8, RT: funções + triggers
│   ├── validacao.sql · teste_restricoes.sql · consultas.sql
├── dados/   ├─ brutos/ (originais + PROVENIENCIA.md)  └─ tratados/ (GeoPackages)
├── scripts/                     # coleta e preparo (Python puro)
├── DICIONARIO.md                # dicionário de dados
└── docs/                        # DER, OMT-G, mapeamento, validações, roteiro
```

---

## 7. API

| Rota | O que faz |
|---|---|
| `GET /api/camadas/` | Catálogo das camadas |
| `GET /api/camadas/<nome>?bbox=&zoom=&...` | FeatureCollection recortada e simplificada |
| `GET /api/consultas/` · `/<id>?direto=0\|1` | As 7 consultas, com realce no mapa |
| `POST /api/espacial/recorte` | Resumo dentro de um polígono (GeoJSON) |
| `POST /api/espacial/raio` | Resumo dentro de um raio em metros |
| `GET/POST/DELETE /api/focos/...` | Entrada de dados (pontos — focos de calor) |
| `GET/POST/DELETE /api/areas/...` | Entrada de dados (áreas — supressão, UCs, TIs e hidrografia) |
| `GET /api/stats/...` | Séries e domínios |
| `GET /api/saude` | Diagnóstico da conexão |

---

## 8. Limitações conhecidas

A aplicação exibe estas ressalvas junto dos números a que se aplicam. A lista
completa está na seção B.5 do [`DICIONARIO.md`](DICIONARIO.md).

- **A série do PRODES não é homogênea:** 2001–2025, **faltam 2012 e 2015**, e
  alguns anos têm 1 ou 2 polígonos contra milhares em outros. O gráfico
  interrompe a linha nos anos ausentes em vez de ligar os pontos.
- **Satélites diferentes não são comparáveis:** 12 plataformas, de GOES-19
  (pixel ~2 km) a VIIRS (375 m). O gráfico mostra a composição da amostra, não
  intensidade de fogo.
- **Os focos cobrem só ago–out/2026**, pico da estação seca — não é total anual.
- **`hidrografia` são polígonos**, máscara de espelhos d'água do PRODES, não a
  rede de drenagem em linha.
- **Polígonos cruzam divisas municipais.** A relação município ↔ supressão é
  espacial N:N, não chave estrangeira; as consultas recortam com
  `ST_Intersection` para não contar área em duplicidade.
- **1.456 focos descartados na carga:** os dois produtos do INPE discordam
  sobre o limite do Pantanal. A base adota o recorte do PRODES.
- **`risco_fogo = -999` é sentinela de "sem dado"** em 87 focos: a carga a
  converte para `NULL` e mantém o registro. Somados aos nulos que já vinham da
  origem, `risco_fogo` fica nulo em **130 dos 8.330 focos**.
- As visões materializadas **não se atualizam sozinhas**. Se os dados mudarem,
  rode `REFRESH MATERIALIZED VIEW` ou o script de carga de novo.

---

## 9. Como citar

```
FIGUEIROA, Lucas Mendes. SBDG Pantanal: supressão de vegetação nativa e focos
de calor no bioma Pantanal. Universidade Federal de Ouro Preto, disciplina
CSI803 - Banco de Dados Geográficos, 2026.
Dados originais: INPE - TerraBrasilis (PRODES) e INPE - Programa Queimadas.
```

Cite também as fontes originais, como exige a CC BY-SA 4.0:

```
INPE. PRODES - Monitoramento anual da supressão de vegetação nativa, bioma
Pantanal, versão v20260717. TerraBrasilis. <https://terrabrasilis.dpi.inpe.br/>.

INPE. Programa Queimadas - Focos de calor.
<https://terrabrasilis.dpi.inpe.br/queimadas/bdqueimadas/>.

ASSIS, L. F. F. G. et al. TerraBrasilis: A Spatial Data Analytics Infrastructure
for Large-Scale Thematic Mapping. ISPRS International Journal of
Geo-Information, v. 8, n. 11, p. 513, 2019. DOI: 10.3390/ijgi8110513.
```
