---
adr_number: "004"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 004: A tela se atualiza por consulta periódica do namespace selecionado, com atualização manual, e não por watch

## Contexto
O enunciado pede para decidir entre consultar sob demanda, consultar em intervalo fixo ou
observar mudanças (watch), pesando carga no apiserver, complexidade e atraso. O PRD-0001 exige
que uma mudança apareça sozinha dentro de um limite (P15), que só o que está na tela seja
consultado (P16) e que a tela continue útil com contexto de leitura restrita (P6, P19).

No RBAC do Kubernetes, `list` e `watch` são verbos separados. O papel de leitura que o próprio
Kubernetes mantém (`view`) concede os dois; um papel de leitura escrito à mão pode conceder
`list` sem `watch`. O enunciado não diz quais verbos o `platform-ro` tem.

## Alternativas Consideradas
- **Consulta periódica do namespace selecionado, com atualização manual** — a cada intervalo, uma
  listagem por tipo de objeto mostrado e a de namespaces; o botão traz o retrato na hora. Exige
  só `list`. Carga fixa e pequena, proporcional ao que está na tela. Contra: atraso de até um
  intervalo; cada listagem traz o namespace inteiro, mesmo sem mudança.
- **Watch** — o apiserver empurra cada mudança, atraso quase nulo, sem listagem repetida.
  Contra: exige tratar reconexão, versão de recurso expirada e reconstrução do estado local por
  tipo de objeto — uma complexidade que a primeira fatia não pede; e exige o verbo `watch`, que
  um papel de leitura escrito à mão pode não ter.
- **Watch com volta para consulta periódica quando for negado** — atraso quase nulo onde há
  permissão, e funciona onde não há. Contra: soma a complexidade do watch à da consulta
  periódica, com dois caminhos de atualização para testar. *(alternativa levantada na revisão crítica dos documentos, não no brainstorm)*
- **Só sob demanda** — nenhuma carga sem ação do operador, implementação mínima. Contra: a tela
  envelhece sem ninguém perceber, e numa triagem o operador toma um retrato de minutos atrás por
  atual; não atende P15.

## Decisão
Consulta periódica só do namespace selecionado, com atualização manual e com o horário do
retrato visível; as consultas automáticas param quando a aba não está visível. O que pesou foi a
complexidade: um mecanismo só, que exige apenas `list`, atende o limite de P15; o ganho do
watch (atraso quase nulo) não é exigido pelo PRD-0001 e custa reconexão e estado local. O
intervalo é parâmetro de implementação, limitado pelo PRD-0001.

## Consequências
- **Positivas:** um mecanismo só, que funciona com qualquer credencial que liste; carga
  previsível no apiserver; cada tipo de objeto é consultado separadamente, o que faz a negação
  de um tipo afetar só o painel dele (P19).
- **Negativas:** atraso de até um intervalo; listagem repetida mesmo sem mudança, o que num
  namespace grande de produção é custo real no apiserver, multiplicado por aba visível e por
  operador com a tela aberta.
- **Neutras / trade-offs aceitos:** watch fica como evolução possível; adotá-lo é ADR novo,
  porque muda o que a aplicação exige da credencial.
