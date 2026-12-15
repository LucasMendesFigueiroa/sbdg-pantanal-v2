# Mapeamento conceitual → físico

Documento que aplica a esta base o **algoritmo de 9 etapas** da aula 10
(*Mapeamento Conceitual-Físico*, CSI803 — UFOP/DECSI), que deriva um esquema
objeto-relacional a partir de um esquema conceitual OMT-G.

> **Observação honesta sobre a ordem de construção.** O `sql/schema.sql` desta
> base **não** foi derivado de um esquema OMT-G: ele foi construído diretamente
> a partir da estrutura dos dados coletados no INPE. Este documento percorre o
> caminho no sentido inverso — reconstrói o esquema conceitual implícito e
> mostra que o esquema físico existente é exatamente o que as 9 etapas
> produziriam. Onde houver divergência, ela está assinalada.

O esquema conceitual correspondente está em [`omtg.svg`](omtg.svg).

---

## Etapa 1 — Classes, representações e atributos

> *"Para cada classe `C`, presente no esquema OMT-G, crie uma relação `R`.
> Inclua em `R` a representação geográfica simplificada correspondente à
> alternativa de representação OMT-G. Inclua em `R` todos os atributos simples
> de `C`."* (aula 10, slide 7)

### 1.1 Conversão de representação (aula 10, slide 9)

A aula estabelece que *"as únicas representações geográficas disponíveis no
esquema lógico são, considerando a OGC: Ponto (`Point`), Linha (`Linestring`),
Polígono e região poligonal (`Polygon`) e Tesselação (`GeoRaster`). As outras
representações do OMT-G precisam ser adaptadas"* (slide 8).

| Classe | Representação OMT-G | → OpenGIS (sl. 9) | Tipo no `schema.sql` |
|---|---|---|---|
| `estado` | Geo-campo · **Subdivisão Planar** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `municipio` | Geo-campo · **Subdivisão Planar** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `limite_bioma` | Geo-objeto · **Polígono** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `unidade_conservacao` | Geo-objeto · **Polígono** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `terra_indigena` | Geo-objeto · **Polígono** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `desmatamento_anual` | Geo-objeto · **Polígono** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `hidrografia` | Geo-objeto · **Polígono** | `Polygon` | `geometry(MultiPolygon, 4674)` |
| `foco_calor` | Geo-objeto · **Ponto** | `Point` | `geometry(Point, 4674)` |
| `classe_ocupacao` | **Classe convencional** | — | sem geometria |
| `satelite` | **Classe convencional** | — | sem geometria |

**Divergência assinalada:** a aula mapeia tanto Polígono quanto Subdivisão
Planar para `Polygon`. Esta base usa `MultiPolygon` em todas as camadas
poligonais, porque as feições de origem têm ilhas e partes desconexas
(municípios do Pantanal com enclaves, polígonos de supressão fragmentados). É a
adaptação prevista na própria frase do slide 8 — *"as outras representações
precisam ser adaptadas"* — e está coerente com R11 (regiões poligonais com
ilhas e buracos).

### 1.2 Chaves primárias

> *"Escolha um dos atributos de `R` para ser a chave primária. Não é
> obrigatório... Pode-se, opcionalmente, criar uma chave artificial ou utilizar
> um object id automático."* (slide 7)

| Relação | PK | Natureza |
|---|---|---|
| `estado` | `sigla` | natural |
| `municipio` | `geocodigo` | natural (código IBGE) |
| `limite_bioma` | `id` | natural, vinda da origem |
| `unidade_conservacao` | `id` | natural, vinda da origem |
| `terra_indigena` | `id` | natural, vinda da origem |
| `desmatamento_anual` | `id` (serial) | **artificial**, com `UNIQUE (uuid)` preservando a chave natural da origem |
| `hidrografia` | `id` (serial) | **artificial**, idem |
| `foco_calor` | `id_foco` | natural (uuid da origem) |
| `classe_ocupacao` | `codigo` | natural |
| `satelite` | `codigo` | natural |

---

## Etapa 2 — Associações simples 1:1

**Não ocorre nesta base.** Nenhum par de classes tem cardinalidade 1:1.

---

## Etapa 3 — Associações simples 1:N e agregações

> *"Identifique a classe `P` que está do lado da cardinalidade `N` e a classe
> `T`, do lado da cardinalidade 1. Inclua como chave estrangeira em `P`."*
> (slide 12)

| Associação | Lado N | Lado 1 | FK criada |
|---|---|---|---|
| Município pertence a UF | `municipio` | `estado` | `municipio.sigla_uf → estado.sigla` |
| Foco é registrado em município | `foco_calor` | `municipio` | `foco_calor.cod_municipio → municipio.geocodigo` |
| Polígono tem classe temática | `desmatamento_anual` | `classe_ocupacao` | `desmatamento_anual.classe_principal → classe_ocupacao.codigo` |
| Polígono tem classe temática | `hidrografia` | `classe_ocupacao` | `hidrografia.classe_principal → classe_ocupacao.codigo` |
| Polígono vem de uma plataforma | `desmatamento_anual` | `satelite` | `desmatamento_anual.satelite → satelite.codigo` |
| Foco foi detectado por plataforma | `foco_calor` | `satelite` | `foco_calor.satelite → satelite.codigo` |

**Participação total:** `municipio.sigla_uf` e `foco_calor.cod_municipio` são
`NOT NULL` — participação total, como a regra recomenda. As FKs para
`classe_ocupacao` e `satelite` admitem nulo em `hidrografia.satelite`, porque a
origem deixa 2.320 registros sem plataforma informada; a regra do slide 12 manda
*"escolher a situação que gerar o menor número de valores NULL"*, e manter a FK
anulável é o que preserva o dado como veio.

### Agregação espacial

> *"Agregação espacial: Associação 1:N + restrição de integridade (`R8`)"*
> (slide 23)

`municipio` **compõe** `limite_bioma` por agregação espacial. Conforme a regra,
isso **não** gera chave estrangeira — gera a restrição R8, implementada em
`sql/restricoes_espaciais.sql` (`verifica_r8_agregacao()` e
`trg_municipio_r8`).

---

## Etapa 4 — Associações M:N e relacionamentos em rede

### 4.1 Associações M:N

> *"Crie uma nova relação `T` para representar o relacionamento `R`... A chave
> primária de `T` será a combinação dessas chaves estrangeiras."* (slide 14)

**Nenhuma tabela de relacionamento foi criada**, e isso é correto pela regra do
slide 23:

> *"Relacionamento espacial topológico → Restrição de integridade relativa ao
> tipo de relacionamento espacial (`RT`)"*

Ou seja, **o relacionamento espacial topológico não gera tabela nem chave
estrangeira — gera apenas uma restrição**. Os relacionamentos N:N desta base são
todos espaciais:

| Relacionamento | Cardinalidade | Tratamento |
|---|---|---|
| `desmatamento_anual` × `municipio` | N:N | `ST_Intersects` — um polígono cruza divisas. **RT**, não tabela |
| `desmatamento_anual` × `unidade_conservacao` | N:N | `ST_Intersects` — **RT** |
| `desmatamento_anual` × `terra_indigena` | N:N | `ST_Intersects` — **RT** |
| `desmatamento_anual` × `hidrografia` | N:N | `ST_DWithin` sobre `geography` — **RT** (relacionamento de proximidade, que a aula 9, sl. 15, chama de *"próximo, dada uma distância"*) |
| `foco_calor` × `unidade_conservacao` | N:N | `ST_Within` — **RT** |

É por isso que somar `area_km2` agrupando por município conta área em
duplicidade: a relação é N:N e exige `ST_Intersection` para recortar. As
consultas 2 e 6 de `sql/consultas.sql` fazem isso.

### 4.2 Relacionamentos em rede arco-nó

**Não ocorre nesta base.** Não há rede: nenhuma camada é linear, consequência de
a "Hidrografia" do PRODES ser máscara de polígonos e não rede de drenagem.
Portanto R6 e R7 não se aplicam (ver `DICIONARIO.md`, B.7.2).

---

## Etapa 5 — Atributos multivalorados

**Não ocorre.** O caso mais próximo é `terra_indigena.etnia`, que a origem
entrega como texto com etnias separadas por vírgula (`'Terena,Kadiwéu'`).

Pela regra do slide 18, isso deveria virar uma relação própria
`terra_indigena_etnia (codigo_terra, etnia)` com PK composta. **A base mantém o
texto como veio**, deliberadamente: normalizar exigiria interpretar o separador
e decidir sobre grafias, o que inventaria estrutura que a fonte não declara.
A decisão está registrada aqui por ser uma divergência consciente da regra.

---

## Etapa 6 — Generalizações e especializações

**Não ocorre.** Nenhuma classe da base é superclasse de outra.

Uma especialização plausível seria `area_protegida` como superclasse de
`unidade_conservacao` e `terra_indigena` — ambas são polígonos de proteção
territorial. Não foi modelada porque as duas camadas vêm de cadastros distintos
(CNUC e FUNAI), com atributos sem interseção útil; a superclasse teria apenas
`id` e `nome`, o que não compensa.

---

## Etapa 7 — Generalizações conceituais

**Não ocorre.**

---

## Etapa 8 — Restrições em atributos

Os 36 `CHECK` do `schema.sql`, agrupados pelas categorias da aula 9
(slides 6–8):

| Categoria (aula 9) | Onde aparece nesta base |
|---|---|
| **Domínio** | `CHECK (sigla IN ('MS','MT'))`; `CHECK (ano BETWEEN 2001 AND 2026)`; `CHECK (risco_fogo BETWEEN 0 AND 1)`; `CHECK (nuvem IN (0,1))`; `CHECK (bioma = 'Pantanal')`; `CHECK (programa IN ('PRODES','QUEIMADAS','AMBOS'))`; `CHECK (geocodigo ~ '^[0-9]{7}$')` |
| **Domínio (não negatividade)** | `CHECK (area_km2 >= 0)` em 5 tabelas; `CHECK (dias_sem_chuva >= 0)`; `CHECK (precipitacao_mm >= 0)`; `CHECK (frp >= 0)` |
| **Chave** | 10 `PRIMARY KEY` + 4 `UNIQUE` (`uuid` em 2 tabelas, `geocodigo` em `estado`, `codigo_terra`) |
| **Valor NULL** | `NOT NULL` em todas as colunas de geometria e nas chaves |
| **Integridade de entidade** | Garantida pelas PKs (PK não aceita NULL) |
| **Integridade referencial** | 6 `FOREIGN KEY` (Etapa 3) |

---

## Etapa 9 — Restrições de integridade espaciais

Mapa completo em [`../DICIONARIO.md`](../DICIONARIO.md), seção **B.7**.
Implementação em [`../sql/restricoes_espaciais.sql`](../sql/restricoes_espaciais.sql).

Anotação por tabela, no formato do slide 22 da aula 10:

```
estado              -> R1, R4, R10, R11
municipio           -> R1, R4, R10, R11
limite_bioma        -> R8, R10, R11
unidade_conservacao -> R10, R11
terra_indigena      -> R10, R11
desmatamento_anual  -> R10, R11, RT
hidrografia         -> R10, R11
foco_calor          -> RT
classe_ocupacao     -> (convencional)
satelite            -> (convencional)
```

---

## Tabela-resumo do mapeamento (aula 10, slide 23)

| Modelo OMT-G | Modelo Objeto-Relacional (regra) | Como ficou nesta base |
|---|---|---|
| Classe Georreferenciada | Relação com representação geométrica + restrições `R1`–`R5` | 8 tabelas com `geometry(...)` tipado; R1 e R4 em `municipio` e `estado` |
| Classe Convencional | Relação entidade | `classe_ocupacao`, `satelite` |
| Associação simples 1:1 ou 1:N | Par {FK, PK} | 6 chaves estrangeiras (Etapa 3) |
| Associação simples M:N | Relação de relacionamento + dois pares {FK, PK} | **Não ocorre**: os N:N desta base são espaciais |
| Relacionamento espacial topológico | Restrição `RT` — **sem tabela e sem FK** | `trg_foco_rt`, `trg_desmatamento_rt`, `verifica_rt()` |
| Relacionamento em rede arco-nó | Dois pares {FK, PK} + `R6` | **Não ocorre** — sem rede |
| Relacionamento em rede arco-arco | Autorrelacionamento + `R7` | **Não ocorre** — sem rede |
| Agregação | Par {FK, PK} entre classe parte e classe todo | **Não ocorre** na forma convencional |
| Agregação espacial | Associação 1:N + restrição `R8` | `municipio` compõe `limite_bioma`; R8 implementada |
| Generalização / Especialização | Restrições entre subclasses e superclasse | **Não ocorre** |
| Generalização conceitual | PKs comuns + restrições | **Não ocorre** |

---

## Composição do Projeto Lógico (aula 10, slide 24)

A aula define o Projeto Lógico como composto por quatro peças. Situação nesta
base:

| Peça exigida | Situação |
|---|---|
| Diagrama objeto-relacional com representações simplificadas e restrições referenciais | [`der.svg`](der.svg) — 10 tabelas, 6 FKs, tipos geométricos e SRID anotados |
| Quadro de restrições convencionais + lista de restrições espaciais | Etapa 8 acima + `DICIONARIO.md` B.7 |
| Lista de métodos a implementar, a partir do diagrama de transformação | **Ausente** — ver nota abaixo |
| Diagrama de apresentação | **Ausente** — ver nota abaixo |

**Nota sobre as duas peças ausentes.** O *Diagrama de Transformação* e o
*Diagrama de Apresentação* fazem parte do Projeto Lógico segundo o slide 24, mas
**não são exigidos pelo enunciado deste trabalho**, que pede apenas
`docs/der.png`. Também não se aplicam bem a esta base: o diagrama de
transformação serve a *múltiplas representações da mesma realidade* (aula 8,
sl. 4), e aqui cada feição tem representação única; o diagrama de apresentação
pertence ao nível de apresentação e depende do SIG adotado (aula 8, sl. 26, 42),
que esta base não fixa — ela é um banco, consumível por qualquer cliente.

---

## Referências

- Aula 10 — *Mapeamento Conceitual-Físico*, CSI803, Prof. Bruno R. Monteiro.
- Aula 9 — *Restrições de Integridade Espaciais*, idem.
- Aula 7 — *Modelagem de Banco de Dados Geográficos: Modelo OMT-G*, idem.
- BORGES, K. A. V.; DAVIS JR., C. A.; LAENDER, A. H. F. Modelagem Conceitual de
  Dados Geográficos. In: *Bancos de Dados Geográficos*. EspaçoGeo, 2005,
  p. 93–146. (indicada no slide 25 da aula 10)
- DAVIS JR., C. A.; BORGES, K. A. V.; LAENDER, A. H. F. Deriving Spatial
  Integrity Constraints from Geographic Application Schemas. Idea Group, 2005,
  p. 176–183.
