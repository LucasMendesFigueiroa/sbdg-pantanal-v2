# Roteiro da apresentação — 10 minutos

**CSI803 · Projeto Prático · SBDG Pantanal**

O enunciado dá no máximo 10 minutos para explicar o problema e mostrar a
solução. São quatro frentes de funcionalidade e não cabem todas com calma:
**melhor mostrar bem o que prova que é um SBDG do que passar correndo por
tudo.** Este roteiro escolhe.

Antes de gravar: `.venv\Scripts\python servidor.py`, abrir
<http://localhost:5000>, conferir `/api/saude` e deixar o navegador em tela
cheia.

---

## Minuto 0:00–1:00 — O problema

Sem slide de capa longo. Mostrar a tela inicial com o mapa já carregado e dizer:

> O Pantanal perde vegetação nativa e pega fogo, e o INPE publica esses dois
> fenômenos separadamente: o PRODES mede a supressão anual, o Programa
> Queimadas detecta os focos. Lado a lado, eles não respondem perguntas
> simples: quanta mata foi suprimida **dentro** de uma unidade de conservação?
> Quantos focos caíram **dentro** de uma terra indígena? Quanta supressão
> aconteceu a menos de 1 km de um rio?
>
> Nenhuma dessas perguntas se responde com planilha, porque todas dependem de
> relação espacial. É o que este sistema resolve.

Apontar os números do cabeçalho: 16.897 km² suprimidos, 37.152 polígonos,
8.330 focos, 2001–2025.

---

## Minuto 1:00–3:00 — A base e a modelagem

Mostrar `docs/omtg.svg` e `docs/der.svg`.

Pontos a dizer, sem ler a tabela inteira:

- **8 tabelas espaciais, 2 tipos geométricos, 80.595 feições**, todas em
  **EPSG:4674 (SIRGAS 2000)** — o datum oficial do Brasil e o SRC nativo das
  camadas do TerraBrasilis, então adotá-lo evita reprojetar 72 mil polígonos.
- Arquitetura **integrada**: PostgreSQL com extensão espacial, não arquitetura
  dual (aula 4).
- Tipos **tipados por typmod**: `geometry(MultiPolygon, 4674)` e
  `geometry(Point, 4674)` (aula 11).
- Índices **GiST** em todas as colunas geométricas.
- Validação: 0 geometrias inválidas, vazias ou nulas, 0 chaves órfãs.

Se sobrar tempo, mostrar `docs/validacao.txt` por dois segundos.

---

## Minuto 3:00–6:30 — Demonstração ao vivo

É o coração. Três coisas, nesta ordem.

### a) Camadas e filtros (~40 s)

Ligar `Unidades de conservação` e `Terras indígenas`. Filtrar
**Ano da supressão = 2024** e aplicar.

> Cada camada é recortada pela janela do mapa e simplificada conforme o zoom.
> Sem isso, 37 mil polígonos não caberiam na resposta. Nenhuma camada passa de
> dois décimos de segundo.

Aproximar o mapa uma ou duas vezes para mostrar que o detalhe aumenta.

### b) Consulta espacial com realce (~60 s)

Aba **Consultas** → **3. Focos de calor dentro de unidades de conservação**.

> `ST_Within` sobre a tabela de pontos. O Parque Estadual Encontro das Águas
> tem 67 focos, risco médio 0,92. O mapa realça exatamente as unidades que a
> consulta devolveu.

Depois **2. Municípios com maior área suprimida**, e explicar o ponto fino:

> Um polígono do PRODES cruza divisas municipais. Somar a área cheia em cada
> município contaria a mesma mata duas vezes, então a área é recortada por
> `ST_Intersection` antes de somar. É relação **espacial**, não chave
> estrangeira.

### c) Recorte desenhado (~60 s)

Aba **Recorte** → **Desenhar polígono** → desenhar sobre uma área com muita
mancha vermelha.

> O polígono que acabei de desenhar vai ao banco como geometria e o PostGIS
> responde: quantos focos, quanta área suprimida por ano, que municípios e que
> unidades de conservação ele toca.

Se houver tempo, **Ponto e raio** e dizer a frase que vale a pena:

> O raio é medido em **metros**, convertendo para `geography`. Medir raio em
> graus sobre dado geográfico dá errado, porque um grau de longitude encolhe
> conforme a latitude.

---

## Minuto 6:30–8:00 — O banco recusando dado errado

**O melhor momento da apresentação. Não cortar este.**

Aba **Registro**. Clicar **dentro** do bioma, preencher data e satélite,
**Gravar foco**:

> O município não foi digitado por mim: o banco o derivou por `ST_Within`.

Agora clicar **fora** do Pantanal e gravar de novo:

> `RT violada: o foco não está dentro de nenhum município do bioma.`
>
> Quem recusou não foi a aplicação — foi o **trigger** `trg_foco_rt`, uma
> restrição de integridade espacial da aula 9. A aplicação só mostrou a
> mensagem do banco.

Se der tempo, o terceiro caso: clicar dentro, mas escolher em
**Declarar outro município** um município errado:

> `RT violada: o foco está em 5003207 mas declara cod_municipio = 5102504.`

### Se sobrar tempo: a mesma recusa, agora com área

O botão **Área (Polígono)** registra polígonos em quatro camadas — supressão,
unidade de conservação, terra indígena e hidrografia. Escolher a camada muda o
formulário.

Desenhar um polígono **dentro** do bioma e gravar:

> A área em km² não fui eu que calculei: saiu de `ST_Area` sobre `geography`,
> no banco. A UF também foi derivada por interseção com o estado.

Desenhar **fora** e gravar:

> `RT violada: o polígono não intersecta o limite do bioma Pantanal.`
>
> Outro trigger, `trg_uc_rt`. São **sete** gatilhos de integridade espacial,
> e cada um recusa no banco, não na tela.

**Escolha entre ponto e área, não mostre os dois.** A recusa é a mesma ideia;
repeti-la gasta um minuto que faz falta no fecho. O ponto tem a vantagem de
derivar o município por `ST_Within`; a área mostra que a regra vale para
polígono e que são sete gatilhos, não um.

Fechar dizendo que os registros criados ficam marcados como `USUARIO`, não
entram nas estatísticas, e que a aplicação **não apaga** dado oficial do INPE.

Depois da gravação, remover o registro de teste em **Ver os meus registros**.

---

## Minuto 8:00–9:00 — Desempenho: a decisão de projeto

Aba **Consultas** → marcar **"executar a consulta espacial ao vivo"** →
consulta 2. Enquanto roda (e vai demorar), explicar:

> Essa consulta leva 44 segundos. Não é SQL mal escrito: é o preço de recortar
> 37 mil polígonos contra 22 municípios. Aceitável num relatório, inviável numa
> tela.
>
> Por isso esse trabalho é materializado uma vez, na carga. Desmarcando a
> caixa, a mesma consulta responde em 5 milésimos — **9.413 vezes mais
> rápido**, com resultado idêntico, conferido linha a linha.

Desmarcar e rodar de novo para mostrar a diferença.

> E a consulta original continua ali, acessível, porque é ela que explica o
> que o sistema está fazendo.

---

## Minuto 9:00–10:00 — Limitações e fecho

Aba **Gráficos**, mostrar a série histórica:

> A linha está interrompida em 2012 e 2015 de propósito: a série do PRODES não
> tem esses anos. Ligar os pontos sugeriria um dado que não existe.

E o gráfico de satélites:

> São 12 plataformas, de 375 m a 2 km de pixel. Esse gráfico mostra a
> composição da amostra — não dá para comparar intensidade de fogo entre
> satélites, e a aplicação diz isso ao lado do gráfico.

Fecho:

> Todas as consultas espaciais rodam no PostGIS. A aplicação é cliente do SGBD
> por driver: não é linha de comando, não é a interface do PostgreSQL, não é o
> QGIS. Os dados são do INPE, sob CC BY-SA 4.0, com proveniência registrada
> arquivo a arquivo.

---

## O que deixar de fora se o tempo apertar

Nesta ordem de corte:

1. O terceiro caso do registro (município errado) — o segundo já prova o ponto.
2. **Ponto e raio** — o polígono desenhado já mostra consulta por geometria.
3. Os gráficos de focos por mês e distribuição de risco.
4. O DER (manter o OMT-G).

**Nunca cortar:** o problema (minuto 0), uma consulta com realce no mapa, e o
banco recusando o registro fora do bioma.

---

## Checagem antes de gravar

- [ ] `setup\00_recria_banco.ps1 -Force` rodou e `docs/validacao.txt` está limpo
- [ ] Servidor no ar e `/api/saude` responde `ok: true`
- [ ] Nenhum foco `USUARIO` sobrando de testes anteriores
- [ ] Navegador em tela cheia, zoom da página em 100%
- [ ] Mapa na visão inicial do bioma
- [ ] Cronômetro à vista — são 10 minutos, não 12

- [ ] `psql -f sql/teste_restricoes.sql` passa: **T1–T8 recusados**, T9 e T10
      aceitos, e as 6 contagens finais intactas.
- [ ] Nenhum registro `USUARIO` sobrou de ensaios anteriores — conferir em
      **Ver os meus registros** nas duas abas, Ponto e Área.
- [ ] Decidido se a demonstração de recusa será com **ponto ou área**. Não
      mostre as duas: é a mesma ideia e custa um minuto do fecho.
