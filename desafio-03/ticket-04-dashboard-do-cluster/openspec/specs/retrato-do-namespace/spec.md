# retrato-do-namespace Specification

## Purpose
TBD - created by archiving change retrato-do-namespace. Update Purpose after archive.
## Requirements
### Requirement: Namespaces e namespace selecionado
A tela SHALL listar os namespaces do cluster em ordem alfabética e selecionar de início o
namespace padrão do contexto, ou `default`. O namespace selecionado e o termo de busca MUST fazer
parte do endereço da página. Todo namespace, venha da lista, do endereço ou do campo digitado,
MUST ser validado no formato de nome de namespace (até 63 caracteres, minúsculas, dígitos e
hífen, começando e terminando em letra ou dígito) antes de qualquer consulta (PRD P5, P6).

#### Scenario: Namespace padrão
- **WHEN** a tela abre com um contexto cujo namespace padrão é `orion-stg`
- **THEN** `orion-stg` é o selecionado

#### Scenario: Namespace inválido no endereço
- **WHEN** o endereço traz o namespace `../secrets`
- **THEN** a tela recusa com mensagem, sem consultar o cluster

### Requirement: Namespaces sem permissão
Quando a listagem de namespaces for negada, a tela SHALL dizer que a lista não está disponível
para a credencial, selecionar o namespace padrão do contexto e aceitar um nome digitado; os demais
painéis MUST funcionar no namespace escolhido (PRD P6).

#### Scenario: Contexto restrito
- **WHEN** a credencial não pode listar namespaces
- **THEN** a tela mostra o aviso, o campo para digitar o namespace, e os painéis do namespace
  padrão

### Requirement: Estado e reinícios dos pods
Cada pod SHALL aparecer com nome, estado, containers prontos sobre total, soma dos reinícios e
idade. O estado MUST ser, na primeira regra que se aplicar: "Encerrando" se marcado para remoção;
o motivo do pod, se informado; o motivo de espera ou de término do primeiro container que não
está rodando; a fase. Sempre que um container tiver reinícios, o motivo, o código e a mensagem
de término (se houver) do último término dele MUST aparecer (PRD P7).

#### Scenario: CrashLoopBackOff com OOMKilled
- **WHEN** o container `api` espera em `CrashLoopBackOff`, com 17 reinícios e último término
  `OOMKilled` código 137
- **THEN** o pod aparece com estado `CrashLoopBackOff`, `0/1`, 17 reinícios e "último término:
  OOMKilled, código 137"

#### Scenario: Pod despejado
- **WHEN** o pod está `Failed` com motivo `Evicted`
- **THEN** o estado mostrado é `Evicted`

#### Scenario: Reiniciou e voltou
- **WHEN** o pod está rodando e pronto, com 3 reinícios e último término `Error` código 1
- **THEN** o último término aparece junto do pod

#### Scenario: Em remoção
- **WHEN** o pod tem marca de remoção
- **THEN** o estado mostrado é "Encerrando"

### Requirement: Pod em falha
Um pod MUST aparecer destacado como em falha, com o motivo e a mensagem do estado atual, quando:
a fase for `Failed` ou `Unknown`; algum container, inclusive de inicialização, esperar por motivo
diferente de `ContainerCreating` e `PodInitializing`; algum container estiver terminado com código
diferente de zero; ou o pod estiver `Pending` sem poder ser agendado, caso em que motivo e
mensagem vêm da condição de agendamento (PRD P8).

#### Scenario: Imagem inexistente
- **WHEN** o container espera com `ImagePullBackOff`
- **THEN** o pod aparece destacado, com o motivo e a mensagem da espera

#### Scenario: Não agendável
- **WHEN** o pod está `Pending` com condição de agendamento falsa, motivo `Unschedulable`
- **THEN** o pod aparece destacado, com `Unschedulable` e a mensagem da condição

### Requirement: Deployments com prontos sobre desejados
Cada deployment SHALL aparecer com nome, réplicas prontas sobre desejadas e idade. Réplicas
prontas ausentes na resposta MUST valer `0`. Prontas abaixo de desejadas MUST aparecer
destacadas, com o motivo da condição de disponibilidade quando ela é falsa (PRD P9).

#### Scenario: Nenhuma réplica pronta
- **WHEN** o deployment deseja 3 réplicas e a resposta não traz réplicas prontas, com a condição
  `Available` falsa por `MinimumReplicasUnavailable`
- **THEN** ele aparece como `0/3`, destacado, com `MinimumReplicasUnavailable`

### Requirement: Estado de endpoint dos services
Cada service SHALL aparecer com nome, tipo, portas e um de cinco estados, a partir dos
EndpointSlices com o rótulo do nome do service: **com endpoint** (ao menos um endpoint pronto,
com a contagem de endpoints prontos distintos — o mesmo pod em duas famílias de endereço conta
uma vez; condição de pronto ausente conta como pronto); **endpoint não pronto** (há endereços,
nenhum pronto); **sem endpoint** (nenhum endereço, com lista vazia, lista ausente ou nenhum slice,
para service com seletor); **não se aplica** (`ExternalName`, ou sem seletor e sem nenhum slice);
**desconhecido** (slices não lidos, com o motivo). "Sem endpoint" MUST aparecer destacado (PRD
P10; ADR 005).

#### Scenario: Lista de endereços ausente
- **WHEN** o service `nyx-api` tem seletor e o slice dele não traz o campo de endereços
- **THEN** o estado é "sem endpoint", destacado

#### Scenario: Dual-stack
- **WHEN** o mesmo pod pronto aparece num slice IPv4 e num IPv6 do service
- **THEN** o estado é "com endpoint" com 1 endpoint pronto

#### Scenario: Endereço publicado à mão
- **WHEN** o service não tem seletor e há um slice com o rótulo dele e um endereço pronto
- **THEN** o estado é "com endpoint"

#### Scenario: Slices negados
- **WHEN** a listagem de services é lida e a de EndpointSlices é negada
- **THEN** cada service aparece com "desconhecido (sem permissão)"

### Requirement: Eventos ordenados com regra de horário
Os eventos do namespace SHALL aparecer do mais recente para o mais antigo, com tipo, motivo,
objeto envolvido, mensagem, contagem e há quanto tempo ocorreram pela última vez. O horário MUST
ser o primeiro presente entre: última ocorrência registrada, última ocorrência da série, instante
do evento, criação do objeto. Contagem ausente MUST valer 1, ou o número de repetições da série.
`Warning` aparece destacado. A tela MUST ordenar todos os eventos do namespace antes de cortar os
200 mais recentes, e dizer quantos ficaram de fora (PRD P11; ADR 009).

#### Scenario: Evento da API nova
- **WHEN** um evento vem sem última ocorrência registrada e sem contagem, com instante do evento
  e série de 4 repetições
- **THEN** ele é ordenado pela última ocorrência da série e mostrado com contagem 4

#### Scenario: Mais de 200 eventos
- **WHEN** o namespace tem 250 eventos
- **THEN** os 200 mais recentes aparecem em ordem, e a tela diz que 50 ficaram de fora

### Requirement: Busca por nome
O termo digitado SHALL filtrar pods, deployments e services por nome e eventos por objeto
envolvido, contendo o trecho, sem diferenciar maiúsculas, sem nova consulta ao cluster, com cada
painel dizendo quantos objetos escondeu; o termo e a rolagem MUST se manter a cada atualização
(PRD P12).

#### Scenario: Busca sobrevive à atualização
- **WHEN** o operador busca `nyx` e a tela se atualiza sozinha
- **THEN** os painéis continuam filtrados por `nyx`

### Requirement: Pronto não é saudável
Container pronto sem verificação de prontidão MUST aparecer marcado como "pronto sem verificação:
o processo subiu"; a tela MUST NOT usar "saudável" ou equivalente para nenhum objeto (PRD P13).

#### Scenario: fake-shop sem verificação
- **WHEN** o container do fake-shop está pronto e não declara verificação de prontidão
- **THEN** ele aparece como "pronto sem verificação: o processo subiu"

### Requirement: Namespace grande
Com 300 pods, 100 deployments, 100 services e 200 eventos, a tela completa SHALL aparecer em até
5 s e a busca SHALL atualizar os painéis em até 1 s por tecla (PRD P14).

#### Scenario: Retrato grande
- **WHEN** o operador seleciona um namespace desse tamanho
- **THEN** a tela completa aparece em até 5 s

