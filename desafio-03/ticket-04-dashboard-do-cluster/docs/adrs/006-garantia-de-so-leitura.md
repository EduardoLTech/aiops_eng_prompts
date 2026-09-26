---
adr_number: "006"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 006: A garantia de só leitura é uma lista de permissão de listagens no único caminho de saída para o cluster, provada por teste e pela auditoria do apiserver

## Contexto
O enunciado exige que a aplicação só leia — nenhum apply, delete ou scale — e que essa garantia
esteja **visível no projeto**, não só na intenção de quem escreveu. A aplicação fala com
produção e usa o contexto corrente, qualquer que seja: não controla se a credencial de quem
opera pode escrever. O PRD-0001 estreita o invariante: só as listagens dos tipos da tela, sem
logs, exec, proxy, Secrets nem ConfigMaps (I1, I7).

Na triagem do Ticket 02 foi medido que a instrução em texto cedeu quando havia escrita
disponível, e que o que segurou foi o RBAC da credencial.

Verificado em 2026-09-26 no código do pacote `kubernetes` 36.0.3 (ADR 003): as chamadas comuns
passam pela camada REST do cliente, mas há caminhos paralelos no mesmo pacote — o módulo de
fluxo (exec, attach, port-forward) usa websocket, e o cliente assíncrono usa outra biblioteca
HTTP. E "método GET" não significa "só lê o retrato": leitura de Secret, de log, o proxy até a
aplicação do pod e o início de exec por websocket são todos GET.

## Alternativas Consideradas
- **Lista de permissão de listagens no único caminho de saída, com testes** — toda requisição
  ao cluster passa por um ponto que só deixa sair GET cujo caminho seja a listagem de um dos
  tipos da tela (namespaces; pods, deployments, services, endereços dos services e eventos de um
  namespace), sem subrecurso; qualquer outra é recusada antes de sair da máquina, com qualquer
  credencial. Contra: é código da própria aplicação, e só vale se for de fato o único caminho —
  o que exige uma segunda verificação.
- **Recusar só o que não for GET** — mais simples. Contra: deixa passar leitura de Secret, logs,
  proxy e início de exec, contrariando I1 e I7; e não cobre os caminhos que não passam pela
  camada REST.
- **Confiar no RBAC da credencial** — é o que segura de verdade quando a credencial é de
  leitura, e não depende do código. Contra: a aplicação usa o contexto que estiver corrente, que
  pode ser de administração; a garantia deixaria de ser da aplicação e passaria a depender de
  como cada operador configurou a máquina — não fica "visível no projeto".
- **Só disciplina de código** (um módulo que expõe apenas funções de listagem) — simples e
  legível. Contra: nada impede uma chamada de escrita fora do módulo; a garantia vira convenção,
  que é "intenção de quem escreveu". *(alternativa levantada
  ao escrever este ADR, a partir da camada "varredura do código" do brainstorm)*
- **Perguntar ao apiserver o que a credencial pode fazer antes de ler** — daria a tela de
  permissões antes de tentar. Contra: é uma requisição de criação (não persiste nada, mas não é
  listagem), e I1 a proíbe.

## Decisão
Lista de permissão de listagens no único caminho de saída para o cluster. A regra de casamento
é parte da decisão, porque uma regra frouxa (por prefixo, ou só olhando o caminho) deixa passar
o que ela existe para barrar:
- a guarda avalia a requisição final, na camada REST: método, host, caminho **como vai sair,
  antes de qualquer decodificação**, e parâmetros de consulta;
- método só GET; host igual ao endereço do cluster do contexto;
- o caminho casa **por inteiro** com uma de seis formas fixas, com `{ns}` validado no formato de
  nome de namespace: `/api/v1/namespaces`, `/api/v1/namespaces/{ns}/pods`,
  `/api/v1/namespaces/{ns}/services`, `/api/v1/namespaces/{ns}/events`,
  `/apis/apps/v1/namespaces/{ns}/deployments` e
  `/apis/discovery.k8s.io/v1/namespaces/{ns}/endpointslices`; caminho com `%`, `..`, `//` ou
  barra final é recusado;
- parâmetros de consulta só `limit` e `continue`; qualquer outro — em especial o que pede
  observação contínua (`watch`) — é recusado.

A prova no projeto tem três partes:
1. teste, sem cluster, que tenta criar, alterar, apagar, ler um Secret, ler log, iniciar exec,
   usar o proxy até o pod, listar com `watch`, listar com namespace contendo barra codificada ou
   `..`, e usar um caminho de listagem válido seguido de outro recurso, e prova que cada uma é
   recusada antes de sair da máquina;
2. teste de caminho único, que falha se algum código da aplicação fora do ponto guardado usar o
   módulo de fluxo, o de observação contínua ou o cliente assíncrono do pacote, abrir conexão
   por outra biblioteca HTTP ou por socket, ou executar processo externo; a única execução de
   processo admitida é a do plugin de autenticação, feita pelo carregador do kubeconfig. O mesmo
   teste confere que a guarda está instalada na instância de cliente que a aplicação usa;
3. na evidência, a auditoria do apiserver com a aplicação rodando sob contas de laboratório
   exclusivas dela, filtrada por essas contas — não pela identificação da aplicação (PRD-0001,
   P4), que uma requisição por caminho paralelo não levaria —, mostrando só as listagens
   permitidas, todas com a identificação da aplicação.

O uso com credencial de leitura é recomendado na documentação, como defesa adicional, não como
a garantia. A permissão se descobre tentando listar e tratando a negação.

O que pesou foi a exigência do enunciado de a garantia ser do projeto: o RBAC é a defesa mais
forte quando existe, mas a aplicação não escolhe a credencial; e "só GET" foi descartado porque
não cobre o que o PRD-0001 proíbe. *(a lista de permissão, a
regra de casamento, o teste de caminho único e a auditoria foram definidos na revisão crítica e
na revisão de segurança dos documentos)*

## Consequências
- **Positivas:** a garantia vale com qualquer contexto, inclusive de administração, e cobre
  também as leituras proibidas, não só a escrita; é testável sem cluster; a auditoria dá prova
  independente do código.
- **Negativas:** acrescentar um tipo de objeto à tela exige mudar a lista de permissão — o que é
  intencional, mas é atrito. A guarda depende de como uma versão do cliente monta as
  requisições; uma versão nova pode abrir outro caminho, e só os dois testes detectam isso. O
  teste de caminho único enxerga o código da aplicação, não o que uma dependência faz por conta
  própria.
- **Neutras / trade-offs aceitos:** a aplicação não sabe de antemão o que a credencial permite;
  descobre painel a painel, ao listar.
