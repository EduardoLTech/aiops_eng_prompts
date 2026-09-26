---
adr_number: "008"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 008: O workload do laboratório é o fake-shop e o kube-news, com manifests da skill de manifests, e o fake-shop sobe sem verificação de prontidão

## Contexto
O enunciado pede ao menos dois dos três projetos (kube-news, fake-shop, encontros-tech), em
namespaces separados, com os manifests que a skill do Ticket 01 gerou. Ele descreve o fake-shop
como "par aplicação e banco" que "não expõe endpoint de saúde, então o Kubernetes reporta o pod
como pronto assim que o processo sobe", e pergunta quanto o dashboard pode afirmar sobre saúde.

Estado em 2026-09-26:
- fake-shop: manifests da execução 04 do Ticket 01 (namespace `orion-stg`, aplicação, Job de
  migração, PostgreSQL), já aplicados no kind com troca de imagem pelo kustomize. A skill
  declarou verificação de prontidão numa rota da aplicação (`/shop`), que depende do banco — o
  pod não fica pronto "assim que o processo sobe", ao contrário do que o enunciado descreve.
- encontros-tech: manifests da execução 03 com imagem `:pendente-loom`, que não existe; o
  repositório do projeto não tem Dockerfile.
- kube-news: imagem pública `v1.0.0` (multi-arquitetura; a `v1` só tem arm64, Ticket 02); não
  há manifests gerados pela skill para ele.

## Alternativas Consideradas
- **fake-shop + kube-news, com execução nova da skill para o kube-news** — as duas imagens
  existem; a execução nova da skill é também o registro que o enunciado pede do que acontece com
  as skills neste ticket. Contra: custa mais uma execução da skill, com a conferência dela.
- **fake-shop + encontros-tech** — os manifests já existem. Contra: exige escrever um Dockerfile
  de laboratório para uma aplicação que nunca subiu em contêiner, um risco fora do escopo do
  dashboard.

## Decisão
fake-shop e kube-news, cada um no seu namespace, com manifests gerados pela skill: os do
fake-shop vêm da execução 04; os do kube-news, de uma execução nova. Desvios de laboratório
ficam num kustomize por cima dos manifests, sem editá-los, como no Ticket 01: troca de imagem do
registry interno pela imagem de origem, criação do namespace e do Secret.

No laboratório, o fake-shop sobe **sem verificação de prontidão**, também por kustomize, para
reproduzir o que o enunciado descreve e exercitar a marca "pronto sem verificação" do PRD-0001
(P13). A decisão de ajustar a verificação de saúde do fake-shop é do usuário (2026-09-26); a
verificação de vida em `/metrics` continua. Leituras descartadas de "ajustar":
- **editar o manifest da execução 04** — o laboratório deixaria de usar os manifests que a skill
  gerou, que é o que o enunciado pede;
- **mudar a skill para não declarar prontidão** — piora a skill para produção, onde a
  verificação em `/shop` segura tráfego até a migração terminar;
- **implementar um endpoint de saúde no fake-shop** — altera código de terceiros e desfaz o
  cenário que o enunciado usa para a pergunta sobre saúde.

Sem a verificação, o pod fica pronto e o Service com endpoint antes de a migração terminar,
enquanto `/shop` ainda responde erro: é a demonstração do limite que P13 declara.

O kube-news não sai de uma execução do Ticket 01, porque ela não existe para ele: sai de uma
execução nova da mesma skill. É um desvio da leitura literal ("os manifests que a sua skill
gerou no Ticket 01"), aceito porque a skill é a mesma e o encontros-tech, que tem manifests do
Ticket 01, não tem imagem.

## Consequências
- **Positivas:** o dashboard é exercitado com dois workloads de verdade, um deles na situação
  exata que o enunciado usa para a pergunta sobre saúde; os manifests da skill ficam intactos e o
  desvio fica visível no kustomize.
- **Negativas:** o fake-shop do laboratório difere do que a skill entregaria em produção; quem
  olhar a tela precisa saber que a ausência de verificação é de propósito. A execução nova da
  skill pode produzir manifests que não sobem, e aí o problema é do Ticket 01, a registrar na
  curadoria.
- **Neutras / trade-offs aceitos:** o encontros-tech fica fora do laboratório até existir
  imagem publicada; a contradição entre o enunciado ("sem endpoint de saúde") e o manifest da
  skill (verificação em `/shop`) vai para a curadoria.
