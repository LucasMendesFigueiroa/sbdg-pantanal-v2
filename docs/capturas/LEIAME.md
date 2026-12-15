# Capturas de tela

Telas da aplicação, para a apresentação e para o README.

| Arquivo | O que mostra |
|---|---|
| `01-mapa-camadas.jpg` | Tela inicial: 8 camadas sobre imagem de satélite, filtros e legenda. As contagens em laranja avisam que a camada veio truncada. |
| `02-consulta-destaque.jpg` | Consulta 2 (municípios por área suprimida): tabela no painel e os 10 municípios realçados no mapa. Rodou em 0,055 s pela visão materializada. |
| `03-recorte-raio.jpg` | Consulta por raio de 25 km: 2.257 focos, 101,68 km² suprimidos, com o círculo medido em metros sobre `geography`. |
| `04-restricao-espacial-recusa.jpg` | **A captura mais importante.** Foco marcado fora do bioma e a mensagem do trigger `trg_foco_rt` recusando o registro. |
| `05-graficos.jpg` | Série histórica do PRODES com as lacunas de 2012 e 2015, ranking de municípios e composição por satélite. |
| `06-sem-mapa-base.jpg` | Mapa base desligado: a imagem de satélite some e **todos os dados continuam na tela**, porque vêm do PostGIS. É a prova visual de que o mapa é do banco, não do fundo. |
| `07-registro-area.jpg` | Entrada de dados por **área**: a camada de destino escolhida muda o formulário (aqui, unidade de conservação). O polígono desenhado vai ao banco, que calcula a área em km², valida com `ST_IsValid` e exige interseção com o bioma. |
