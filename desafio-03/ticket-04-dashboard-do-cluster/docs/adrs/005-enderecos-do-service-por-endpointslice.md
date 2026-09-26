---
adr_number: "005"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 005: Os endereços de um Service são lidos de EndpointSlice, não de Endpoints

## Contexto
O PRD-0001 exige mostrar se cada Service tem endpoint, em cinco estados (P10), e nunca mostrar
"sem endpoint" quando a leitura foi negada (P19, I3). O enunciado diz que o objeto Endpoints
está a caminho da aposentadoria e que a escolha tem consequência de durabilidade.

Verificado em 2026-09-26 (blog do Kubernetes, "Kubernetes v1.33: Continuing the transition from
Endpoints to EndpointSlices", 2025-04-24): a API Endpoints está deprecada desde o Kubernetes
1.33, e o apiserver devolve aviso a quem a lê; um Service com seletor tem exatamente um objeto
Endpoints, com o mesmo nome, mas pode ter vários EndpointSlices (por exemplo, um por família de
endereço), e recursos novos de Service só existem em EndpointSlice.

## Alternativas Consideradas
- **EndpointSlice** — a API vigente; cada endereço traz condição de pronto, o que dá o estado
  "endpoint não pronto" sem inferência. Contra: a relação Service → endereços deixa de ser por
  nome e passa a ser pelo rótulo do Service no slice; um Service pode ter vários slices, que
  precisam ser combinados sem contar o mesmo pod duas vezes (um slice por família de
  endereço); é mais uma permissão de leitura (grupo de API próprio) que um contexto restrito
  pode não ter.
- **Endpoints** — um objeto por Service, com o mesmo nome, relação trivial; é o que o recorte do
  enunciado mostra. Contra: deprecado, com aviso a cada leitura desde 1.33; o código nasce com
  data de remoção desconhecida; recursos novos de Service não aparecem nele.
- **Deduzir os endereços casando o seletor do Service com os pods já listados** — dispensa a
  permissão extra e uma consulta. Contra: reimplementa, de forma aproximada, o que o controlador
  de endpoints do cluster já decide (prontidão publicada, pods em encerramento, portas
  nomeadas); não enxerga endereços publicados à mão para Service sem seletor. *(alternativa levantada na revisão crítica dos documentos, não no
  brainstorm)*

## Decisão
EndpointSlice. O que pesou foi a durabilidade: escrever hoje sobre uma API deprecada é escolher
retrabalho com data incerta; deduzir pelo seletor troca a fonte oficial por uma aproximação.

Regras que a leitura segue, porque decidem o estado de P10: os slices de um Service são os que
levam o rótulo com o nome dele, inclusive para Service sem seletor (endereços publicados à mão);
endpoints prontos são contados uma vez por pod ou endereço distinto, não por slice; condição de
pronto ausente conta como pronto, como a própria API define.

## Consequências
- **Positivas:** o código não depende de API deprecada; o estado "endpoint não pronto" vem da
  condição que a própria API publica; endereços publicados à mão aparecem.
- **Negativas:** a associação por rótulo e a combinação de vários slices são lógica própria, com
  teste próprio; a leitura dos slices pode ser negada enquanto a de Services é permitida, e a
  tela precisa mostrar "desconhecido (sem permissão)" nesse caso (PRD-0001, P19).
- **Neutras / trade-offs aceitos:** o cluster do laboratório (1.32) ainda não emite o aviso de
  deprecação do Endpoints, então a evidência não mostra o aviso; a decisão não depende dele.
