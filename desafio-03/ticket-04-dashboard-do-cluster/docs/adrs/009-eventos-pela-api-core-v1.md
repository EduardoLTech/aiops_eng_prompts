---
adr_number: "009"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 009: Os eventos são lidos pela API `core/v1`, com regra de horário e contagem que cobre os eventos emitidos pela API nova

## Contexto
O painel de eventos (PRD-0001, P11) precisa ordenar do mais recente para o mais antigo e mostrar
contagem e "há quanto tempo". O mesmo objeto Event é servido por duas APIs: a `core/v1`, cuja
forma é a do recorte do enunciado (`involvedObject`, `count`, `firstTimestamp`,
`lastTimestamp`), e a `events.k8s.io/v1` (`regarding`, `note`, `series`, `eventTime`).

Verificado em 2026-09-26 (referência da API `events.k8s.io/v1` do Kubernetes): nessa API, os
campos equivalentes a `count` e `lastTimestamp` existem só como `deprecatedCount` e
`deprecatedLastTimestamp`, mantidos para compatibilidade com a `core/v1`, e `eventTime` é
obrigatório. Componentes que emitem pela API nova produzem eventos que, lidos pela `core/v1`,
podem vir sem `lastTimestamp` e sem `count`, com `eventTime` e `series` preenchidos — a mesma
armadilha de campo ausente que o enunciado aponta para Endpoints e Deployment.

Verificado no kind 1.32.2 em 2026-09-26: o evento do agendador chega pela `core/v1` com `count`
e `lastTimestamp`; um evento criado pela `events.k8s.io/v1` chega com os dois nulos e
`eventTime`/`series` preenchidos (amostra em `tests/amostras/`). A regra de fallback continua
necessária para esse segundo caso.

Os eventos também são o tipo de objeto mais provável de ser concedido pela `core/v1` num papel
de leitura: o papel `view` do Kubernetes lista "eventos" entre os recursos que concede, e o RBAC
do Ticket 02 foi escrito sobre ele. Medido no laboratório em 2026-09-26: o papel `view` concede
`events` na `core/v1` e **não** concede `events.events.k8s.io`.

## Alternativas Consideradas
- **`core/v1`** — forma igual à do recorte do enunciado e à que o operador vê no terminal; o
  grupo de API é o mesmo de pods e services, o que reduz a chance de o contexto restrito negar só
  os eventos. Contra: para eventos emitidos pela API nova, horário e contagem ficam em campos
  diferentes (`eventTime`, `series`), e a aplicação precisa de uma regra de fallback.
- **`events.k8s.io/v1`** — a API para onde o Kubernetes está levando os eventos; `eventTime` é
  sempre presente. Contra: para eventos emitidos pela API antiga, o horário e a contagem ficam em
  campos marcados como deprecados, então a regra de fallback existe do mesmo jeito, só invertida;
  é outro grupo de API, que um papel escrito à mão pode não conceder.

## Decisão
`core/v1`, com a regra de P11: horário da última ocorrência pelo primeiro campo presente entre
última ocorrência registrada, última ocorrência da série, instante do evento e criação do
objeto; contagem ausente vale 1 ou o tamanho da série. A ordenação é feita pela aplicação sobre
todos os eventos do namespace, e o corte dos mais recentes vem depois — a listagem da API não
devolve os mais recentes primeiro. O que pesou foi que o fallback é necessário nas duas APIs, e
a `core/v1` tem a forma que o enunciado mostra e o grupo de API mais provável de estar liberado.
*(decisão tomada na correção após a revisão crítica, não no
brainstorm)*

## Consequências
- **Positivas:** o painel lê a mesma forma que o recorte do enunciado; eventos antigos e novos
  aparecem na mesma ordem, com horário e contagem.
- **Negativas:** a regra de fallback é lógica própria, com teste próprio; listar todos os eventos
  do namespace para ordenar custa mais num namespace ruidoso do que pedir uma página — aceito
  porque o apiserver descarta eventos por idade e o PRD-0001 limita o que se mostra.
- **Neutras / trade-offs aceitos:** se a `core/v1` de Event for deprecada, isso é realidade nova
  e gera ADR novo; não foi encontrado anúncio de deprecação na consulta desta data.
