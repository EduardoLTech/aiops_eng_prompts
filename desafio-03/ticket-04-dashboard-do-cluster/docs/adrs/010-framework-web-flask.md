---
adr_number: "010"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 010: O servidor da tela é escrito com Flask

## Contexto
O ADR 002 decidiu uma página web local com HTML gerado no servidor, e o ADR 001, Python. Falta o
framework do servidor, que o enunciado inclui em "linguagem e stack". A tela é de uma pessoa,
na própria máquina, com poucas páginas e consultas curtas ao cluster; o cliente da API do
Kubernetes escolhido é síncrono (ADR 003). O PRD-0001 exige que todo texto vindo do cluster seja
escapado (P24), cabeçalhos de resposta próprios (P26) e checagem de destino e de chave de acesso
em toda requisição (P22, P23).

Verificado em 2026-09-26 (PyPI): Flask 3.1.3, publicado em 2026-02-19, Python ≥ 3.9.

## Alternativas Consideradas
- **Flask** — pequeno, síncrono como o cliente da API, com modelos de página que escapam o texto
  por padrão e um ponto para checar toda requisição antes da rota e acrescentar cabeçalhos a
  toda resposta. Contra: o servidor embutido é de desenvolvimento; serve a uma pessoa na própria
  máquina, mas não é o servidor que se usaria para mais que isso.
- **FastAPI** — moderno, com validação de parâmetros e documentação automática. Contra: é
  assíncrono por natureza e o cliente da API é síncrono, o que empurra as consultas para threads
  e soma um modelo de concorrência sem ganho; validação de modelo e documentação de API não
  servem a uma tela HTML.
- **Servidor HTTP da biblioteca padrão** — nenhuma dependência nova. Contra: roteamento, escape
  de HTML, cabeçalhos e checagens de requisição feitos à mão — exatamente as partes em que um
  esquecimento vira falha de segurança (P22–P26).

## Decisão
Flask. O que pesou foi ter escape de texto por padrão e um ponto único de checagem de requisição
sem trazer um modelo assíncrono que o cliente da API não usa. *(o framework não foi debatido no brainstorm; foi decidido na correção após a revisão crítica,
porque o enunciado conta o framework como parte da stack)*

Condições de uso que fazem parte da decisão, porque sem elas as vantagens acima não valem:
- **Servidor sem depuração:** o servidor é iniciado pelo código da aplicação, com depurador e
  recarregador desligados explicitamente e o endereço `127.0.0.1` fixo no código; nada disso é
  lido do ambiente, e o comando de linha do framework não é usado para subir a aplicação. O
  depurador interativo do servidor embutido fica **por fora** das checagens de requisição do
  Flask e executa código arbitrário para quem chegar a ele — com o PIN derivável por outro
  usuário local no Linux (PRD-0001, P27). O registro de requisições do servidor não escreve o
  endereço com a chave (P22).
- **Escape que vale:** modelos de página só com extensão `.html` (o escape automático do Flask
  depende da extensão); nenhum marcador que desligue o escape; atributos sempre entre aspas;
  endereços montados pelo gerador de endereços do framework; dado para o script só como JSON
  serializado pelo framework; o script só insere como marcação o que veio pronto dos modelos do
  servidor (com escape), e texto avulso só como texto. Um teste estático sobre os modelos
  confere as três primeiras.
- **Sem script embutido na página:** o script da tela é arquivo estático servido pela
  aplicação, para que a política de conteúdo de P26 não precise permitir script embutido.

*(condições definidas na revisão de segurança dos documentos)*

## Consequências
- **Positivas:** o escape padrão cobre P24 no caminho comum; as checagens de P22 e P23 e os
  cabeçalhos de P26 ficam num lugar só, aplicado a toda rota.
- **Negativas:** as condições acima são disciplina que um teste precisa segurar — um `.j2`, um
  marcador de "texto seguro" ou um `FLASK_DEBUG=1` esquecido desfazem a proteção sem erro
  visível. O servidor embutido não é para uso além de uma pessoa na própria máquina.
- **Neutras / trade-offs aceitos:** trocar de framework mais tarde afeta só a camada da tela;
  leitura do cluster e guarda de só leitura (ADR 003, ADR 006) não dependem dele.
