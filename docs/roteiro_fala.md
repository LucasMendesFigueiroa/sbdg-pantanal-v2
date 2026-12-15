---

## PÁGINA 12 — AO VIVO: recorte desenhado no mapa · 0:35

**Na tela:** página de deixa.

**FAÇA:**

1. `Alt+Tab` para o navegador
2. Aba **Recorte** → **Desenhar polígono**
3. Desenhe sobre uma região com bastante mancha vermelha (a leste de Corumbá)
4. Feche clicando no primeiro vértice

**FALE:**

> Aqui eu desenho uma área qualquer e o banco responde sobre ela: quantos focos
> caíram dentro, quanta área foi suprimida, quais municípios e unidades de
> conservação são tocados.
>
> O polígono que eu desenhei vai ao banco **como geometria**, por parâmetro
> ligado — nunca concatenado dentro do texto do SQL.

Se sobrar tempo aqui, clique em **Ponto e raio**, deixe os 25.000 metros e
clique no mapa. Se não sobrar, pule: a página 13 já explica.

---

## PÁGINA 13 — Medir certo · 0:20

**Na tela:** parâmetro ligado, raio em metros, o erro dos graus.

**FAÇA:** `Alt+Tab` para os slides.

**FALE:**

> Sobre o raio tem uma decisão que é fácil errar. Ele é medido em **metros**,
> convertendo para `geography`.
>
> Se eu medisse em graus — que é o que sai de graça quando o dado está em 4674 —
> daria errado, porque um grau de longitude encolhe conforme a latitude. Um raio
> de "um grau" em Corumbá não tem o mesmo tamanho que em Brasília. É a diferença
> entre medir e *parecer* que está medindo.

---

## PÁGINA 14 — AO VIVO: o banco recusando dado errado · 0:55

**Na tela:** página de deixa.

> **Esta é a página mais importante da apresentação. Não corte, nem que custe
> outra.** É onde a integridade espacial deixa de ser slide e vira
> comportamento observável.

**FAÇA — primeiro o aceito:**

1. `Alt+Tab` para o navegador
2. Aba **Registro**, modo **Ponto (Foco)**
3. Clique no mapa **dentro do bioma** (sobre Corumbá)
4. Escolha um satélite → **Gravar foco**

**FALE:**

> Agora entrada de dados. Clico dentro do bioma e gravo um foco.
>
> Reparem: eu **não digitei o município**. O banco derivou qual é, por
> `ST_Within`, a partir da coordenada. Quem decide é a geometria, não eu.

**FAÇA — agora a recusa:**

5. Arraste o mapa para fora do bioma e clique lá (Minas Gerais)
6. **Gravar foco**

**FALE:**

> Agora vou tentar gravar um foco fora do Pantanal. Em Minas Gerais.

**Pausa. Deixe o erro aparecer e fique em silêncio um segundo.**

> E o banco recusou: "RT violada, o foco não está dentro de nenhum município do
> bioma".

**Olhe para o professor:**

> E quem recusou não foi a minha aplicação. Foi o trigger, dentro do PostgreSQL.
> Se alguém inserir por outro caminho, por outra aplicação, é recusado do mesmo
> jeito.

**Escolha ponto OU área, nunca os dois** — é a mesma ideia e custa um minuto que
falta no fecho.

---

## PÁGINA 15 — Restrições de integridade espacial · 0:30

**Na tela:** tabela dos 7 gatilhos.

**FAÇA:** `Alt+Tab` para os slides.

**FALE:**

> São sete gatilhos, e cada um recusa no banco, não na tela.

**Pausa — deixe a tabela no ar um instante.**

> Cinco garantem que a feição esteja dentro do bioma, um para cada camada. Os
> outros dois são sobre municípios: subdivisão planar, que proíbe sobreposição, e
> agregação espacial.
>
> No rodapé: oito testes negativos e dois controles positivos. Os controles
> importam — sem eles, um gatilho que recusasse *tudo*, inclusive dado certo,
> passaria nos testes sem ninguém perceber.

---

## PÁGINA 16 — A mensagem é do banco · 0:20

**Na tela:** a mensagem do trigger, em destaque.

**FALE:**

> Reforçando o que vocês viram: quem recusou foi o trigger, não o código da
> aplicação. O município não é digitado — o banco deriva por `ST_Within`.
>
> E os registros que eu criar ficam marcados como `USUARIO`, fora das
> estatísticas. A aplicação também não apaga dado do INPE: só remove o que o
> próprio usuário criou.

---

## PÁGINA 17 — A decisão que mais mudou o resultado · 0:30

**Na tela:** tabela com os ganhos da materialização.

**FALE:**

> A consulta dois recorta trinta e sete mil polígonos contra vinte e dois
> municípios. Ao vivo ela levava quarenta e quatro segundos — e não é SQL mal
> escrito, é o preço da operação.
>
> Materializada, cai para cinco milésimos de segundo. Ganho de nove mil vezes.
> Conferi linha a linha: o resultado é idêntico.
>
> E a consulta original continua acessível na aplicação, porque é ela que explica
> o que o sistema faz.

---

## PÁGINA 18 — Outra medição que mudou o código · 0:15

**Na tela:** comparação entre as duas funções de simplificação.

**FALE:**

> Outra medição. O `ST_SimplifyPreserveTopology` dominava o tempo de resposta:
> mil seiscentos milissegundos, contra cento e cinquenta e um do `ST_Simplify`.
>
> Preservar topologia é o certo para gravar. Mas essa geometria é de desenho —
> descartável, e nunca volta para tabela nenhuma. Trocar foi decisão consciente.

---

## PÁGINA 19 — O que o sistema não esconde · 0:25

**Na tela:** três limitações.

**FALE:**

> Três limitações que o sistema não esconde, porque esconder seria pior.
>
> A série do PRODES não tem 2012 nem 2015. O gráfico **interrompe a linha de
> propósito** — ligar os pontos sugeriria um dado que não existe.
>
> São doze satélites, de 375 metros a 2 quilômetros de pixel. Não dá para
> comparar intensidade de fogo entre plataformas, e a aplicação diz isso na tela.
>
> E o `risco_fogo` traz o sentinela menos novecentos e noventa e nove em 87
> registros.

Isso conta a favor: mostra que você conhece o dado.

---

## PÁGINA 20 — Fecho · 0:20

**Na tela:** os quatro pontos de fechamento.

**FALE, olhando para o professor:**

> Para fechar. Todas as consultas espaciais rodam no PostGIS.
>
> A aplicação é cliente do SGBD por driver: não é linha de comando, não é a
> interface do PostgreSQL, e não é o QGIS.
>
> Os dados são do INPE, sob CC BY-SA, com proveniência arquivo a arquivo. E as
> bibliotecas são servidas localmente — a aplicação roda sem internet.
>
> Obrigado.

A frase do meio responde literalmente à restrição do enunciado. Diga devagar.

---

# A RESERVA (páginas 21 a 28)

Você **não passa por aqui** numa apresentação que deu certo. Chegue até elas
pela tecla `O`, que mostra as 28 páginas em grade, e clique na que precisar.

---

## PÁGINA 21 — Divisória da reserva

**Na tela:** só o aviso de que começa a reserva.

**FALE:** nada. É divisória. Se cair nela por engano, siga em frente sem
comentar.

---

## PÁGINA 22 — Captura: camadas e filtros

*Substitui a página 8, se a aplicação não abrir.*

**FALE:**

> Essa é a aplicação com as camadas ligadas: o limite do bioma, os municípios, a
> supressão do PRODES em vermelho e os focos de calor em laranja. À esquerda
> ficam os filtros de ano, UF, município e satélite.

---

## PÁGINA 23 — Captura: consulta com realce no mapa

*Substitui a página 10.*

**FALE:**

> Aqui uma consulta espacial executada: o resultado aparece na tabela e as
> feições envolvidas são realçadas no mapa ao mesmo tempo. É o `ST_Within`
> devolvendo os focos que caíram dentro das unidades de conservação.

---

## PÁGINA 24 — Captura: recorte por raio

*Substitui a página 12.*

**FALE:**

> Esse é o recorte por raio. O círculo foi definido com um clique no mapa, e o
> raio é medido em metros, convertendo para `geography` — não em graus.

---

## PÁGINA 25 — Captura: o banco recusando o registro

> **Se só der para mostrar uma captura, é esta.**

*Substitui a página 14, que é a mais importante da apresentação.*

**FALE:**

> Essa é a captura que eu mais queria mostrar ao vivo. O ponto foi marcado fora
> do limite do bioma, e o banco recusou o registro.
>
> A mensagem na tela é a do trigger, dentro do PostgreSQL — não é validação da
> minha aplicação. Se alguém tentar inserir por outro caminho, é recusado do
> mesmo jeito.

---

## PÁGINA 26 — Captura: entrada de dados por área

*Substitui a demonstração de área, se tiver escolhido área em vez de ponto.*

**FALE:**

> Além de ponto, a aplicação registra área: o polígono é desenhado no mapa, e o
> banco calcula a área e deriva a UF. Os mesmos gatilhos valem — a área também
> precisa intersectar o bioma.

---

## PÁGINA 27 — Captura: gráficos e limitações

*Substitui a página 19.*

**FALE:**

> Os gráficos reagem aos mesmos filtros. Reparem na série do PRODES: a linha
> está interrompida em 2012 e 2015 de propósito, porque esses anos não existem
> no dado. Ligar os pontos seria inventar.

---

## PÁGINA 28 — Captura: sem mapa base

**Use se perguntarem "mas o mapa não é da Esri?".**

**FALE:**

> O mapa de fundo é um serviço de imagem de satélite de terceiros — é só pano de
> fundo. Aqui eu desliguei ele.
>
> Reparem que **todos os dados continuam na tela**: o bioma, os municípios, a
> supressão, os focos. Eles não vêm da Esri — vêm do meu PostGIS.

---

# SE VOCÊ SE ATRASAR

Corte nesta ordem, conforme o cronômetro:

| Ordem | Página | Por que pode cair |
|---|---|---|
| 1ª | **6** — DER | O OMT-G já mostrou a modelagem |
| 2ª | **18** — Outra medição | A 17 já provou que houve medição |
| 3ª | **4** — SIRGAS 2000 | Decisão boa, mas acessória |
| 4ª | **17** — Materialização | Dói, mas não é exigência do enunciado |

Cortar essas quatro devolve **1:20**.

## As três que não se cortam

1. **Página 2** — "nenhuma dessas perguntas se responde com planilha". Justifica
   o problema, que é o que o enunciado manda definir.
2. **Página 14** — o banco recusando o registro ao vivo. Prova a integridade
   espacial.
3. **Página 20** — "não é linha de comando, não é a interface do PostgreSQL, não
   é o QGIS". Responde à restrição do enunciado.

As outras dezessete são contexto para essas três.

---

# SE DER ERRADO

| Problema | O que fazer |
|---|---|
| **Servidor caiu** | Tecla `O` → páginas 22 a 28. Narre pelas capturas. Nada se perde. |
| **Rede caiu** | Ícone de camadas no mapa → **Sem mapa base**. As 8 camadas continuam, porque vêm do seu banco. Diga isso em voz alta: vira argumento. |
| **Consulta travou** | Fale enquanto espera: "ela está recortando trinta e sete mil polígonos". Passou de 10 s, vá para a página 17. |
| **Cronômetro vermelho** | Pule direto para a página 20. O fecho vale mais que qualquer página do meio. |
| **Erro inesperado** | Não conserte ao vivo. "Vou mostrar pela reserva", tecla `O`, siga. |
