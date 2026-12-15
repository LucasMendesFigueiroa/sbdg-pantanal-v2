# Diagramas da base — Pantanal: supressão de vegetação nativa e focos de calor

CSI803 – Banco de Dados Geográficos (UFOP/DECSI)

Este documento reúne os diagramas da base em **Mermaid**, na forma de blocos de
código que o GitHub renderiza diretamente na página. Nada aqui substitui os
arquivos já existentes — ele os complementa:

| Arquivo | Papel | Relação com este documento |
|---|---|---|
| [`der.mmd`](der.mmd) | Fonte Mermaid do DER | É a **fonte canônica**; a seção 1 abaixo reproduz seu conteúdo |
| [`der.svg`](der.svg) | DER renderizado | Para quem abrir o repositório fora do GitHub |
| [`omtg.svg`](omtg.svg) | Esquema conceitual OMT-G | É o diagrama **normativo** do modelo conceitual; a seção 2 é uma aproximação legível, não um substituto |
| [`mapeamento_conceitual_fisico.md`](mapeamento_conceitual_fisico.md) | As 9 etapas da aula 10 | Explica como a seção 2 se transforma na seção 1 |

> **Por que Mermaid.** O Anexo A.4 do enunciado indica o *Mermaid Live Editor*
> (https://mermaid.live) como ferramenta de apoio para "criação do diagrama
> entidade-relacionamento a partir de texto". Manter o diagrama em texto o torna
> versionável e revisável por *diff* — ao contrário de uma imagem.

---

## 1. Diagrama Entidade-Relacionamento (esquema físico)

As 10 relações do esquema físico, com chaves primárias (PK), estrangeiras (FK) e
únicas (UK). A coluna `geom` traz o tipo geométrico e o SRID entre aspas.

```mermaid
erDiagram
    ESTADO ||--o{ MUNICIPIO : "contem"
    MUNICIPIO ||--o{ FOCO_CALOR : "registra"
    SATELITE ||--o{ FOCO_CALOR : "detecta"
    SATELITE ||--o{ DESMATAMENTO_ANUAL : "imageia"
    CLASSE_OCUPACAO ||--o{ DESMATAMENTO_ANUAL : "classifica"
    CLASSE_OCUPACAO ||--o{ HIDROGRAFIA : "classifica"

    ESTADO {
        char_2 sigla PK
        varchar nome
        char_2 geocodigo UK
        numeric area_km2
        geometry geom "MultiPolygon 4674"
    }
    MUNICIPIO {
        char_7 geocodigo PK
        varchar nome
        char_2 sigla_uf FK
        numeric area_km2
        smallint ano_referencia
        geometry geom "MultiPolygon 4674"
    }
    LIMITE_BIOMA {
        integer id PK
        varchar bioma
        integer cd_bioma
        numeric area_km2
        geometry geom "MultiPolygon 4674"
    }
    UNIDADE_CONSERVACAO {
        integer id PK
        varchar nome
        varchar categoria
        varchar grupo
        varchar esfera
        smallint ano_criacao
        geometry geom "MultiPolygon 4674"
    }
    TERRA_INDIGENA {
        integer id PK
        integer codigo_terra UK
        varchar nome_terra
        varchar etnia
        varchar fase
        geometry geom "MultiPolygon 4674"
    }
    DESMATAMENTO_ANUAL {
        serial id PK
        uuid uuid UK
        varchar classe_principal FK
        varchar classe
        smallint ano
        date data_imagem
        numeric area_km2
        char_2 sigla_uf
        varchar satelite FK
        varchar sensor
        geometry geom "MultiPolygon 4674"
    }
    HIDROGRAFIA {
        serial id PK
        uuid uuid UK
        varchar classe_principal FK
        numeric area_km2
        char_2 sigla_uf
        varchar satelite
        geometry geom "MultiPolygon 4674"
    }
    FOCO_CALOR {
        uuid id_foco PK
        timestamp data_hora_gmt
        varchar satelite FK
        char_7 cod_municipio FK
        char_7 cod_municipio_src
        varchar bioma
        smallint dias_sem_chuva
        numeric precipitacao_mm
        numeric risco_fogo
        numeric frp
        geometry geom "Point 4674"
    }
    CLASSE_OCUPACAO {
        varchar codigo PK
        varchar descricao
    }
    SATELITE {
        varchar codigo PK
        varchar nome
        varchar programa
    }
```

### Por que faltam arestas no DER

`LIMITE_BIOMA`, `UNIDADE_CONSERVACAO` e `TERRA_INDIGENA` aparecem **sem nenhuma
ligação por chave estrangeira**. Isso não é omissão: as relações dessas classes
com as demais são **espaciais**, não referenciais. Pela aula 10 (slide 23), um
relacionamento espacial topológico **não gera tabela nem FK** — gera apenas uma
**restrição de integridade espacial (RT)**, verificada por predicado geométrico.

É o caso de:

- `MUNICIPIO` compõe `LIMITE_BIOMA` → **agregação espacial (R8)**, imposta pelo
  *trigger* `trg_municipio_r8`
- `DESMATAMENTO_ANUAL` × `LIMITE_BIOMA` → **RT**, imposta por `trg_desmatamento_rt`
- `FOCO_CALOR` × `MUNICIPIO` → **RT**, imposta por `trg_foco_rt`

Ver `../sql/restricoes_espaciais.sql` e a seção B.7 do `../DICIONARIO.md`.

---

## 2. Esquema conceitual — classes por tipo OMT-G

> ⚠️ **Esta figura não está em notação OMT-G.** O Mermaid não tem os ícones de
> geo-campo, geo-objeto e agregação espacial que a aula 7 define. O diagrama
> abaixo usa cores e rótulos para indicar o *tipo* de cada classe, servindo como
> leitura rápida dentro desta página.
>
> **O diagrama normativo é [`omtg.svg`](omtg.svg)**, cuja simbologia foi
> extraída das figuras do PDF 7 e reproduzida fielmente: célula de ícone no
> canto superior esquerdo da classe georreferenciada, ícones de subdivisão
> planar / polígono / estrela, linha sólida para associação simples, tracejada
> para relacionamento espacial topológico, losango vazado com tracejado para
> agregação espacial, e cardinalidade UML (`1`, `0..1`, `1..*`, `0..*`).

```mermaid
flowchart TB
    subgraph SP["Geo-campo · Subdivisão Planar"]
        MUN["MUNICIPIO<br/><i>polígono · R1 R4 R10 R11</i>"]
        EST["ESTADO<br/><i>polígono · R1 R4 R10 R11</i>"]
    end

    subgraph GOP["Geo-objeto · Polígono"]
        BIO["LIMITE_BIOMA<br/><i>R8 R10 R11</i>"]
        UC["UNIDADE_CONSERVACAO<br/><i>R10 R11</i>"]
        TI["TERRA_INDIGENA<br/><i>R10 R11</i>"]
        DES["DESMATAMENTO_ANUAL<br/><i>R10 R11 RT</i>"]
        HID["HIDROGRAFIA<br/><i>R10 R11</i>"]
    end

    subgraph GON["Geo-objeto · Ponto"]
        FOC["FOCO_CALOR<br/><i>RT</i>"]
    end

    subgraph CONV["Classe convencional (sem geometria)"]
        CLA["CLASSE_OCUPACAO"]
        SAT["SATELITE"]
    end

    EST -->|"associação simples 1:N"| MUN
    MUN -->|"associação simples 1:N"| FOC
    SAT -->|"associação simples 1:N"| FOC
    SAT -->|"associação simples 1:N"| DES
    CLA -->|"associação simples 1:N"| DES
    CLA -->|"associação simples 1:N"| HID

    MUN ==>|"AGREGAÇÃO ESPACIAL<br/>(R8: todo/parte)"| BIO
    DES -.->|"rel. espacial topológico<br/>(RT: within)"| BIO
    FOC -.->|"rel. espacial topológico<br/>(RT: within)"| MUN
    FOC -.->|"rel. espacial topológico<br/>(consulta)"| UC
    DES -.->|"rel. espacial topológico<br/>(consulta)"| HID

    classDef campo    fill:#d9ead3,stroke:#38761d,color:#000
    classDef objpoly  fill:#cfe2f3,stroke:#1155cc,color:#000
    classDef objponto fill:#fce5cd,stroke:#b45f06,color:#000
    classDef conv     fill:#efefef,stroke:#666666,color:#000

    class MUN,EST campo
    class BIO,UC,TI,DES,HID objpoly
    class FOC objponto
    class CLA,SAT conv
```

### Legenda das arestas

| Traço | Significado | Como é implementado |
|---|---|---|
| `──▶` sólido fino | Associação simples 1:N | **Chave estrangeira** (6 FKs no esquema) |
| `══▶` sólido grosso | **Agregação espacial** (todo/parte) | Restrição **R8** + *trigger* `trg_municipio_r8` |
| `- -▶` tracejado | Relacionamento espacial topológico | Restrição **RT** (*trigger*) ou predicado em consulta — **nunca uma tabela** |

A distinção entre as três é o ponto central do mapeamento conceitual-físico:
apenas a primeira vira estrutura no esquema; as outras duas viram **restrição**
ou **consulta**.

---

## 3. Fluxo de carga

Da fonte pública até as tabelas definitivas, com a etapa de restrições separada.

```mermaid
flowchart LR
    subgraph FONTES["Fontes públicas (INPE)"]
        TB["TerraBrasilis / PRODES<br/>Shapefile · 7 camadas"]
        QM["Programa Queimadas<br/>CSV mensal · focos"]
    end

    subgraph PREP["Preparo (Python puro)"]
        LSHP["lib_shapefile.py<br/>leitura SHP + dBASE"]
        LGPK["lib_geopackage.py<br/>escrita GeoPackage 1.3"]
        GPK[("pantanal.gpkg<br/>pantanal_hidrografia.gpkg")]
    end

    subgraph BANCO["PostgreSQL 18 + PostGIS 3.7"]
        STG[("esquema staging<br/>8 tabelas")]
        PUB[("esquema public<br/>8 espaciais + 2 domínio")]
        RESTR["restricoes_espaciais.sql<br/>7 triggers + 6 funções de verificação"]
    end

    TB --> LSHP
    QM --> LGPK
    LSHP --> LGPK
    LGPK --> GPK
    GPK -->|"ogr2ogr driver PGDUMP<br/>+ psql"| STG
    STG -->|"carga.sql<br/>saneamento + junção espacial"| PUB
    PUB --> RESTR
    RESTR -->|"valida"| PUB

    VAL["validacao.sql<br/>10 verificações"]
    PUB --> VAL
```

> **Nota sobre o `ogr2ogr`.** O GDAL que acompanha o pacote PostGIS usado neste
> projeto **não traz o driver PostgreSQL**. Por isso a carga não é
> `ogr2ogr -f PostgreSQL` direto: gera-se SQL com o driver `PGDUMP` e aplica-se
> com `psql`. Ver `../README.md`, Passo 4.

---

## 4. Como regenerar as imagens

Os blocos acima são renderizados automaticamente pelo GitHub. Para obter
arquivos de imagem:

**Pelo Mermaid Live Editor** (ferramenta indicada no Anexo A.4 do enunciado):

1. Abra https://mermaid.live
2. Cole o conteúdo de [`der.mmd`](der.mmd) — ou qualquer bloco deste documento
3. *Actions → PNG* (ou *SVG*), salvando como `der.png`

**Por linha de comando**, se houver Node.js disponível:

```bash
npx -y @mermaid-js/mermaid-cli -i docs/der.mmd -o docs/der.png -b white -s 2
```

O `omtg.svg` **não** é gerado por Mermaid: sai de `../scripts/06_gera_omtg.py`,
que desenha o SVG diretamente para poder aproximar a notação OMT-G.
