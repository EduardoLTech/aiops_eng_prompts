---
adr_number: "002"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 002: A interface é uma página web servida pela própria aplicação, só para a máquina local e protegida por chave de acesso, com HTML gerado no servidor

## Contexto
O enunciado pede o retrato "na tela", numa aplicação que roda na máquina de quem opera. A tela
precisa de quatro painéis, filtro por namespace, busca por nome, avisos por painel quando o
ambiente não colabora e atualização sozinha (PRD-0001). A evidência pede a aplicação rodando nos
cenários de falha, o que precisa ser capturável.

Quem mantém é um time de infraestrutura (ADR 001); manter uma cadeia de build de frontend não é
parte do ofício dele. A tela mostra produção com a credencial de quem opera e não tem contas de
usuário. Um servidor HTTP local é alcançável por três vizinhos indesejados: outras máquinas da
rede, outros usuários da mesma máquina e páginas de outros sites abertas no mesmo navegador —
estas últimas podem fazer o navegador chamar a tela, mesmo sem ler a resposta, e com isso
disparar consultas a produção.

## Alternativas Consideradas
- **Página web local, com HTML gerado no servidor** — a aplicação sobe um servidor HTTP na
  própria máquina e o operador abre no navegador; tabelas, destaques e avisos por painel saem com
  recursos simples de página; captura de tela direta para a evidência. Contra: a superfície web
  descrita no Contexto exige defesas (PRD-0001, P21–P26); o operador sai do terminal para o
  navegador.
- **Interface de terminal (TUI)** — fica no terminal, onde o operador já está, sem servidor
  HTTP e sem essa superfície. Contra: quatro painéis com busca e avisos por painel ficam
  apertados no terminal; a evidência sai como texto ou imagem gerada pela biblioteca da TUI; mais
  uma biblioteca de nicho para o time manter.
- **Página web com frontend separado, construído com ferramenta de build JavaScript** — mais
  interatividade no navegador. Contra: segunda linguagem e uma cadeia de build (gerenciador de
  pacotes, empacotador) para um time de infraestrutura manter, sem ganho que o PRD-0001 exija.

## Decisão
Página web local, servida pela própria aplicação, com o HTML gerado no servidor e o mínimo de
script no navegador para atualização e busca. A escolha entre web e terminal é do usuário
(brainstorm de 2026-09-26); a exclusão da cadeia de build JavaScript pesou pela manutenção do
time de infraestrutura.

A superfície web é fechada em camadas, cada uma para um vizinho (requisitos verificáveis em
PRD-0001, P21–P27):
- **outras máquinas:** escutar só no literal `127.0.0.1`, e imprimir o endereço da tela com esse
  literal — `localhost` pode ser resolvido pelo navegador para outro endereço local, onde outro
  usuário da máquina receberia a requisição com a chave;
- **outros usuários da máquina e páginas de outros sites:** chave de acesso aleatória, nova a
  cada subida, que aparece só no endereço impresso no console. A aplicação não abre o navegador
  sozinha, porque isso poria a chave na linha de comando de outro processo, legível por outros
  usuários no Linux. Na primeira visita a chave vira cookie restrito à aplicação e o navegador
  é redirecionado para o endereço sem ela, o que a tira do histórico e das capturas de tela;
- **página em outra porta da própria máquina**, que o navegador trata como o mesmo site e para
  a qual enviaria o cookie: recusar requisição que o navegador marque como de outro site ou de
  outra origem;
- **nome de outro domínio apontado para a máquina:** recusar destino declarado diferente de
  `127.0.0.1:<porta>`;
- **conteúdo hostil vindo do cluster:** escape de todo texto e política de conteúdo sem script
  embutido — o script da tela é arquivo estático servido pela própria aplicação;
- **dado de produção no navegador:** instruções de não guardar em cache, não embutir e não
  repassar o endereço.

Escolhas do usuário em 2026-09-26: chave por cookie depois da primeira visita, em vez de na URL
e num cabeçalho do script; a aplicação só imprime o endereço; alvo Windows e Linux. As camadas
foram definidas pela revisão crítica e pela revisão de segurança dos documentos.

## Consequências
- **Positivas:** os painéis, destaques e avisos do PRD-0001 cabem sem esforço; evidência por
  captura de tela; uma linguagem só no projeto, sem cadeia de build de frontend.
- **Negativas:** a aplicação passa a ter superfície web, e cada camada da Decisão é código e
  teste a manter; esquecer uma delas expõe produção. A chave de acesso muda a cada subida, então
  o endereço da tela não pode ser guardado como favorito. O cookie é enviado pelo navegador
  também a outros servidores da própria máquina que o operador visitar (cookie não é isolado por
  porta) — risco residual declarado no PRD-0001. Uma extensão de navegador com acesso a todas as
  páginas lê a tela; nenhuma camada da aplicação impede isso. Interatividade fica limitada ao que
  o servidor entrega, sem script embutido na página.
- **Neutras / trade-offs aceitos:** o operador alterna entre terminal e navegador; a aplicação
  não serve a mais de uma pessoa, e isso é deliberado (PRD-0001, Fora do escopo).
