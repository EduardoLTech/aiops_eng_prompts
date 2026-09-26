---
adr_number: "003"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 003: A aplicação fala com a API do Kubernetes pelo cliente oficial de Python, não pelo `kubectl` nem por HTTP direto

## Contexto
O enunciado põe três caminhos e diz que cada um resolve autenticação, contexto e tipagem de um
jeito diferente. A aplicação usa o kubeconfig de quem opera, que no parque autentica por
certificado e, em outros clusters da mesma máquina, por plugin externo que gera o token na hora
(`exec`). O cenário central de falha do PRD-0001 é permissão negada para **um** tipo de objeto
enquanto os outros continuam acessíveis (P19), e o PRD exige distinguir cluster sem resposta,
credencial recusada e permissão negada (P17–P19), além de nunca alterar o kubeconfig (I5).

Verificado em 2026-09-26 no pacote `kubernetes` 36.0.3 (PyPI, publicado em 2026-07-13, Python
≥ 3.10, classificador até 3.14), lendo o código do pacote:
- o carregador de kubeconfig executa plugins `exec` e roda o plugin de novo quando o token que
  ele devolveu declara expiração e ela passou; **não** roda de novo ao receber 401;
- o carregador, por padrão, **grava de volta no kubeconfig** a credencial renovada de alguns
  provedores; há opção para não gravar;
- as chamadas comuns passam pela camada REST (urllib3), mas existem outros caminhos no mesmo
  pacote: o módulo de fluxo (exec, attach, port-forward) troca o método de requisição por uma
  conexão websocket, e o cliente assíncrono usa outra biblioteca HTTP;
- não há tempo limite por padrão, as tentativas seguem o padrão do urllib3, e falha de conexão
  ou tempo esgotado chega como exceção da biblioteca HTTP, não como erro da API com código; o
  erro da API (401, 403, 404) chega em exceção própria, com o código.

A tabela de compatibilidade do projeto marca a versão 36 como exata para Kubernetes 1.36 e
"compartilha as APIs comuns" para versões anteriores.

## Alternativas Consideradas
- **Cliente oficial de Python** — lê o kubeconfig, inclusive certificado, token e plugin
  `exec`; devolve objetos tipados, com campo ausente como valor nulo; erro de autorização chega
  com o código, na consulta do tipo que foi negado. Contra: dependência grande; versão do cliente
  anda com a do Kubernetes e precisa acompanhar; os padrões dele (gravar no kubeconfig, sem tempo
  limite, caminhos HTTP paralelos) contrariam o PRD-0001 e precisam ser desligados ou fechados.
- **`kubectl` como subprocesso** — herda toda a autenticação e o contexto de graça, inclusive a
  renovação de credencial ao receber 401, e a garantia de leitura pode ser uma lista de
  subcomandos permitidos. Contra: um processo por consulta, a cada atualização de cada painel; a
  saída é JSON sem tipo e o erro vem como texto no stderr, então distinguir 403 de um tipo, 401
  e cluster sem resposta exige interpretar mensagem, que muda entre versões do `kubectl`; exige o
  `kubectl` instalado e numa versão compatível.
- **HTTP direto com o apiserver** — sem dependência, leitura garantida por construção se só
  houver GET. Contra: reimplementar a leitura do kubeconfig, a validação do certificado do
  cluster, a autenticação por certificado de cliente e a execução de plugins `exec`; é
  exatamente a parte em que um erro vira falha de segurança.

## Decisão
Cliente oficial de Python, usado com estas obrigações:
- carregar o kubeconfig **sem** gravar de volta (PRD-0001, I5);
- configurar tempo limite e tentativas explicitamente, e tratar a exceção de conexão da
  biblioteca HTTP como "cluster sem resposta" (P17);
- ao receber 401 num contexto com plugin `exec`, recarregar a credencial pelo plugin, no máximo
  uma vez por atualização da tela (P18);
- usar só a camada REST comum, dentro do ponto guardado do ADR 006, nunca o módulo de fluxo, o
  de observação contínua (`watch`) nem o cliente assíncrono;
- não seguir redirecionamento do servidor — o cliente não define esse comportamento ao chamar
  a biblioteca HTTP (verificado no 36.0.3 em 2026-09-26), e um redirecionamento seguido levaria
  a requisição a um destino que a guarda não avaliou, com o certificado do cliente;
- modo de depuração do cliente desligado e registros das bibliotecas de cliente e HTTP acima do
  nível de depuração, porque nesse nível elas escrevem cabeçalhos (inclusive o de autenticação)
  e corpos de resposta (PRD-0001, P25, P27, I8).

O que pesou foi o cenário de permissão negada por tipo: com o cliente, o 403 chega como código,
na consulta daquele tipo, e os outros painéis seguem; com o `kubectl`, a mesma distinção depende
de interpretar texto de erro. O HTTP direto foi descartado por reimplementar autenticação.

## Consequências
- **Positivas:** autenticação e contexto iguais aos do `kubectl` da mesma máquina, sem código
  próprio de autenticação; erro de autorização distinguido por código, não por texto.
- **Negativas:** o cliente não vem seguro para este uso — as obrigações da Decisão são
  código e teste da aplicação, e dependem de detalhes internos de uma versão (36.x); trocar a
  versão exige conferir de novo. A recarga no 401 é comportamento que o `kubectl` tem e o
  cliente não. Contra o cluster do laboratório (1.32) vale só o conjunto de APIs comuns, o que é
  suficiente para os tipos estáveis que a tela lê.
- **Neutras / trade-offs aceitos:** a aplicação não usa o `kubectl`, então quem compara a tela
  com o terminal pode ver diferença de formatação, não de dado.
