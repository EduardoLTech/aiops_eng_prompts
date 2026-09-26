# seguranca-da-tela Specification

## Purpose
TBD - created by archiving change retrato-do-namespace. Update Purpose after archive.
## Requirements
### Requirement: Escuta só local
A aplicação MUST escutar só em `127.0.0.1` e imprimir o endereço da tela com esse literal, nunca
`localhost`. Variáveis de ambiente do framework ou do cliente da API MUST NOT mudar o endereço de
escuta (PRD P21, P27).

#### Scenario: Ambiente pedindo todos os endereços
- **WHEN** a aplicação sobe com a variável de endereço do framework definida para todos os
  endereços
- **THEN** a lista de sockets em escuta mostra só `127.0.0.1:<porta>`

### Requirement: Chave de acesso por subida
A cada subida a aplicação SHALL gerar uma chave de ao menos 128 bits por gerador criptográfico,
nunca gravada em disco nem aceita por argumento ou variável de ambiente, e mostrá-la uma única vez,
no endereço da tela impresso no console. A aplicação MUST NOT abrir o navegador sozinha nem
escrever a chave em outra linha de console ou registro, inclusive o registro de requisições
(PRD P22).

#### Scenario: Chave só na linha de subida
- **WHEN** a aplicação sobe e atende várias requisições
- **THEN** a chave aparece só na linha do endereço impresso na subida

### Requirement: Cookie depois da primeira visita
A primeira requisição com a chave válida no endereço SHALL receber a chave como cookie
inacessível a script, enviado só em navegação do próprio site, sem domínio, com a porta no nome,
e ser redirecionada para o endereço sem a chave por uma página da própria aplicação (não por
redirecionamento HTTP, que herdaria a marca de outro site da navegação original e faria o
navegador não enviar o cookie). A primeira visita com a chave válida SHALL ser aceita venha a
navegação de onde vier. Daí em diante a chave MUST viajar só no cookie (PRD P22).

#### Scenario: Primeira visita
- **WHEN** o navegador abre o endereço impresso com a chave
- **THEN** a resposta define o cookie com essas restrições e redireciona para o endereço sem a
  chave

#### Scenario: Primeira visita a partir de outra aplicação
- **WHEN** o endereço impresso é aberto por um link em outra aplicação, e o navegador marca a
  navegação como de outro site
- **THEN** a primeira visita é aceita, e a página seguinte chega com o cookie

### Requirement: Toda rota exige a chave
Toda rota MUST exigir a chave válida. Toda requisição — página, dado do script, arquivo estático, rota inexistente — sem chave, com
chave errada, com chave de subida anterior ou vazia MUST ser recusada com resposta fixa, sem dado
do cluster e sem consultar o cluster. A comparação MUST levar o mesmo tempo independentemente de
quanto da chave confere (PRD P22).

#### Scenario: Chave da subida anterior
- **WHEN** chega uma requisição com a chave da subida anterior
- **THEN** ela é recusada, e nenhuma listagem é feita ao cluster

#### Scenario: Arquivo estático sem chave
- **WHEN** o script estático da tela é pedido sem chave
- **THEN** a requisição é recusada

### Requirement: Destino e origem da requisição
A aplicação MUST recusar requisição de outro destino ou de outra origem. Toda requisição cujo destino declarado não seja exatamente `127.0.0.1:<porta da aplicação>`, ou
sem destino, MUST ser recusada sem consultar o cluster; cabeçalhos que dizem "o destino original
era outro" MUST ser ignorados. Fora a primeira visita com a chave válida, quando o navegador declarar
o site de origem, só "mesma origem" ou "navegação direta" SHALL ser aceitos; quando declarar a origem, ela MUST ser a da aplicação.
Nenhuma resposta SHALL autorizar leitura por outra origem (PRD P23).

#### Scenario: Nome de outro domínio apontado para a máquina
- **WHEN** chega uma requisição com destino declarado `evil.example:<porta>`
- **THEN** ela é recusada sem consulta ao cluster

#### Scenario: localhost
- **WHEN** chega uma requisição com destino declarado `localhost:<porta>` ou
  `localhost.:<porta>`
- **THEN** ela é recusada

#### Scenario: Outra porta da própria máquina
- **WHEN** uma página servida em outra porta da máquina faz o navegador chamar a tela com o cookie
- **THEN** a requisição, marcada pelo navegador como de outra origem, é recusada

### Requirement: Texto do cluster como texto
Texto externo MUST ser exibido como dado, nunca como marcação ou controle. Todo texto vindo do cluster — nome, rótulo, mensagem de evento, mensagem de término de container
— MUST aparecer literal na tela, com caracteres de controle e de direção visíveis, sem executar
código e sem alterar o layout. O console só recebe a linha de subida, avisos de falha e as
mensagens de não subir, e todo texto externo nelas (cluster, kubeconfig, requisição) MUST ser
neutralizado antes (PRD P24, I6).

#### Scenario: Marcação na mensagem de término
- **WHEN** a mensagem de término de um container é `<img src=x onerror=alert(1)>`
- **THEN** a tela mostra o texto literal, e nenhum script roda

#### Scenario: Injeção em atributo
- **WHEN** o nome de um rótulo contém `" onmouseover=alert(1) x="`
- **THEN** o texto aparece literal, e nenhum atributo novo é criado na página

#### Scenario: Sequência de terminal no console
- **WHEN** o caminho de uma requisição recusada contém o caractere ESC
- **THEN** o console mostra o caractere de forma visível, sem interpretá-lo

### Requirement: Credencial fora da tela e do console
A credencial MUST NOT sair em nenhum canal. Nenhuma página, resposta (inclusive recusa, "não encontrado" e erro interno), saída padrão, saída
de erro ou registro MUST conter certificado, chave, token (fixo ou entregue por plugin), cabeçalho
de autenticação nem o caminho desses arquivos ou do kubeconfig (PRD P25).

#### Scenario: Erro de leitura
- **WHEN** uma listagem falha com erro da API
- **THEN** nem a tela nem o console trazem o cabeçalho de autenticação ou o caminho do kubeconfig

### Requirement: Cabeçalhos de toda resposta
Toda resposta, inclusive erro e arquivo estático, MUST trazer `Cache-Control: no-store`,
`Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` e
`Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self';
img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'`
(PRD P26).

#### Scenario: Resposta de erro
- **WHEN** uma requisição é recusada por destino errado
- **THEN** a resposta traz os cinco cabeçalhos

### Requirement: Depuração nunca ligada
Nenhuma variável de ambiente SHALL ligar depurador interativo, recarregador ou modo de depuração
do cliente da API; um erro interno MUST responder com a mensagem da spec `atualizacao-e-avisos`,
nunca com página de depuração (PRD P27).

#### Scenario: Variável de depuração do framework
- **WHEN** a aplicação sobe com a variável de depuração do framework ligada e um erro interno é
  provocado
- **THEN** a resposta não é página de depuração, e o console não mostra cabeçalho de autenticação

