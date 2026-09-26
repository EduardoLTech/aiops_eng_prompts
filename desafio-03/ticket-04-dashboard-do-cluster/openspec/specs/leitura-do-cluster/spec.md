# leitura-do-cluster Specification

## Purpose
TBD - created by archiving change retrato-do-namespace. Update Purpose after archive.
## Requirements
### Requirement: Contexto corrente, lido uma vez
A aplicação SHALL localizar o kubeconfig como o `kubectl` (variável `KUBECONFIG`, inclusive com
vários arquivos, ou o arquivo padrão do usuário), usar o contexto corrente na subida — cluster,
credencial e namespace padrão dele — e MUST NOT trocar de contexto em execução, mesmo que o
contexto corrente mude no arquivo (PRD P1, P2).

#### Scenario: Contexto corrente na subida
- **WHEN** o kubeconfig tem os contextos A e B e A é o corrente
- **THEN** toda consulta vai ao cluster de A, com a credencial de A

#### Scenario: Troca por fora não afeta
- **WHEN** a aplicação está rodando sobre A e o contexto corrente passa a ser B no arquivo
- **THEN** as consultas continuam indo ao cluster de A

#### Scenario: Vários arquivos em KUBECONFIG
- **WHEN** `KUBECONFIG` lista dois arquivos e o contexto corrente está definido no segundo
- **THEN** a aplicação usa esse contexto

### Requirement: Não sobe sem contexto utilizável
A aplicação MUST terminar antes de servir a tela, com uma linha no stderr que nomeia o caso e
como resolver por fora, sem stack trace e com código de saída diferente de zero, quando: o
kubeconfig está ausente ou ilegível; não há contexto corrente; o contexto corrente aponta para
cluster ou usuário inexistentes no arquivo; o plugin de autenticação do contexto não é
encontrado; ou a porta da tela está ocupada (PRD P3, P21).

#### Scenario: Sem contexto corrente
- **WHEN** o kubeconfig não define contexto corrente
- **THEN** a aplicação termina com código diferente de zero e uma linha que diz para definir o
  contexto corrente

#### Scenario: Usuário inexistente
- **WHEN** o contexto corrente aponta para um usuário que não existe no arquivo
- **THEN** a aplicação termina com uma linha que nomeia o caso, sem stack trace

#### Scenario: Porta ocupada
- **WHEN** a porta configurada para a tela já está em uso
- **THEN** a aplicação termina com uma linha que diz que a porta está ocupada, sem escolher outra

### Requirement: Kubeconfig nunca é alterado
A aplicação MUST NOT escrever no kubeconfig, nem para gravar credencial renovada (PRD I5).

#### Scenario: Credencial renovada não é gravada
- **WHEN** o carregador do cliente obtém uma credencial renovada
- **THEN** o conteúdo dos arquivos do kubeconfig é o mesmo de antes da subida

### Requirement: Identificação própria
Toda requisição da aplicação ao apiserver MUST carregar uma identificação própria dela (agente de
usuário), distinta da do `kubectl` e da padrão do cliente (PRD P4).

#### Scenario: Agente de usuário
- **WHEN** a aplicação lista pods
- **THEN** a requisição sai com o agente de usuário da aplicação

### Requirement: Só as seis listagens saem da máquina
Toda requisição ao cluster MUST passar por um único ponto que só deixa sair: método GET; host
igual ao endereço do cluster do contexto; caminho, como vai sair e sem decodificação, igual por
inteiro a uma de `/api/v1/namespaces`, `/api/v1/namespaces/{ns}/pods`,
`/api/v1/namespaces/{ns}/services`, `/api/v1/namespaces/{ns}/events`,
`/apis/apps/v1/namespaces/{ns}/deployments` ou
`/apis/discovery.k8s.io/v1/namespaces/{ns}/endpointslices`, com `{ns}` no formato de nome de
namespace; sem `%`, `..`, `//` nem barra final; parâmetros de consulta só `limit` e `continue`.
Qualquer outra requisição MUST ser recusada antes de sair da máquina, com erro próprio da
aplicação. O cliente MUST NOT seguir redirecionamento (PRD I1, I2, I7; ADR 006).

#### Scenario: Escrita recusada
- **WHEN** o código tenta criar, alterar ou apagar um objeto pelo cliente da aplicação
- **THEN** a requisição é recusada antes de sair da máquina

#### Scenario: Leitura fora da tela recusada
- **WHEN** o código tenta ler um Secret, um ConfigMap, o log de um pod ou o proxy até um pod
- **THEN** a requisição é recusada antes de sair da máquina

#### Scenario: Observação contínua recusada
- **WHEN** uma listagem de pods sai com o parâmetro `watch=true`
- **THEN** a requisição é recusada antes de sair da máquina

#### Scenario: Caminho forjado recusado
- **WHEN** o namespace contém barra codificada ou `..`, ou o caminho é uma listagem válida
  seguida de outro recurso
- **THEN** a requisição é recusada antes de sair da máquina

#### Scenario: Listagem permitida sai
- **WHEN** a aplicação lista deployments do namespace `orion-stg`
- **THEN** a requisição sai para o cluster do contexto

### Requirement: Caminho único de saída
O código da aplicação, fora do ponto guardado, MUST NOT usar o módulo de fluxo, o de observação
contínua nem o cliente assíncrono do pacote `kubernetes`, abrir conexão por outra biblioteca HTTP
ou por socket, nem executar processo externo; a única execução de processo admitida é a do plugin
de autenticação, feita pelo carregador do kubeconfig. A guarda MUST estar instalada na instância
de cliente que a aplicação usa (PRD I2).

#### Scenario: Verificação estática
- **WHEN** o teste de caminho único percorre o código da aplicação
- **THEN** ele falha se encontrar uso proibido fora do ponto guardado

#### Scenario: Guarda instalada
- **WHEN** a aplicação monta o cliente da API
- **THEN** o cliente que ela usa recusa uma requisição fora da lista

### Requirement: Desfecho de cada listagem
Cada listagem MUST terminar num desfecho entre: lida (com os objetos); negada (403); credencial
recusada (401); sem resposta (conexão recusada ou tempo esgotado, com tempo limite explícito
configurado); erro (qualquer outro, com o tipo do erro). A falha de uma listagem MUST NOT impedir
as outras do mesmo ciclo (PRD P17–P20, I3).

#### Scenario: Negação de um tipo
- **WHEN** a credencial pode listar pods e não pode listar deployments
- **THEN** o desfecho de pods é "lida" e o de deployments é "negada", no mesmo ciclo

#### Scenario: Endereço que não responde
- **WHEN** o cluster do contexto não responde dentro do tempo limite
- **THEN** o desfecho é "sem resposta", sem esperar além do tempo limite configurado

### Requirement: Recarga da credencial do plugin
A aplicação SHALL recarregar a credencial do plugin na recusa, uma vez por ciclo. Quando o contexto obtém a credencial por plugin de autenticação e uma listagem é recusada com
401, a aplicação SHALL pedir credencial nova ao plugin no máximo uma vez por ciclo de atualização
e usá-la nas listagens seguintes, sem reiniciar (PRD P18).

#### Scenario: Plugin renova
- **WHEN** a credencial do plugin é recusada e o plugin entrega uma nova que o cluster aceita
- **THEN** o ciclo seguinte lista normalmente, sem reiniciar a aplicação

#### Scenario: Recusa persistente
- **WHEN** o cluster recusa todas as credenciais
- **THEN** o plugin é chamado no máximo uma vez por ciclo

### Requirement: Objeto reduzido ao que a tela mostra
Logo após cada listagem, cada objeto MUST ser reduzido aos campos que a tela exibe; nenhum objeto
da API nem corpo de resposta SHALL ser registrado, exibido ou incluído em mensagem de erro
(PRD I8).

#### Scenario: Variável de ambiente sensível
- **WHEN** um pod tem no manifesto uma variável de ambiente com valor literal
- **THEN** o valor não está no modelo de exibição do pod, na tela, no console nem em resposta de
  erro

