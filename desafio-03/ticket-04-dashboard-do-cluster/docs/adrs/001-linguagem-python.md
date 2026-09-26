---
adr_number: "001"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 001: O dashboard é escrito em Python

## Contexto
O enunciado pede que a linguagem seja decisão registrada e lembra que quem mantém a aplicação é
um time de infraestrutura. A aplicação roda na máquina de quem opera, lê o kubeconfig, fala com
a API do Kubernetes e serve uma tela.

As outras ferramentas que o mesmo time opera neste conjunto já são Python: a conferência de
manifests do Ticket 01 e o inventário de VM do Ticket 03 (ADR 001 daquele ticket). A máquina de
quem opera tem Python 3.14.3, Go 1.26.2 e Node 24.14.1.

## Alternativas Consideradas
- **Python** — mesma linguagem das duas ferramentas anteriores, lida sem esforço por um time de
  infraestrutura; tem cliente oficial da API do Kubernetes (ADR 003) e frameworks web pequenos
  que geram HTML no servidor (ADR 010). Contra: exige interpretador e dependências instaladas
  na máquina de quem roda.
- **Go** — gera um binário único, sem runtime na máquina de quem opera, e o client-go é o
  cliente de referência do próprio Kubernetes. Contra: segunda linguagem no conjunto de
  ferramentas do mesmo time, com outra cadeia de build para manter.
- **TypeScript sobre Node** — a mesma linguagem no servidor e no navegador, e cliente oficial da
  API do Kubernetes para JavaScript. Contra: terceira linguagem para o time; o ecossistema puxa
  para cadeia de build e gerenciador de pacotes JavaScript, que o ADR 002 quer evitar; menos
  familiar a um time de infraestrutura que Python ou Go. *(alternativa levantada na revisão crítica dos documentos, não no brainstorm)*

## Decisão
Python. O que pesou foi manter uma linguagem só entre as ferramentas que o mesmo time mantém; a
vantagem do Go (binário único) resolve um problema de distribuição que o enunciado não coloca, e
TypeScript traria uma terceira linguagem e uma cadeia de build de frontend.

## Consequências
- **Positivas:** uma linguagem só para o time manter entre os tickets; o ambiente que roda o
  Ticket 03 roda este.
- **Negativas:** a aplicação depende de um ambiente Python preparado na máquina de quem opera;
  não há "baixar e rodar". O desempenho de uma linguagem interpretada pesa se o retrato de um
  namespace grande for montado no servidor a cada atualização — o limite do PRD-0001 (P14)
  precisa ser medido, não presumido.
- **Neutras / trade-offs aceitos:** se um dia a aplicação precisar ser distribuída a quem não
  tem Python, isso é realidade nova e gera ADR novo.
