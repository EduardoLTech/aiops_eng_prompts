# atualizacao-e-avisos Specification

## Purpose
TBD - created by archiving change retrato-do-namespace. Update Purpose after archive.
## Requirements
### Requirement: Destino sempre visível
O cabeçalho da tela MUST mostrar, o tempo todo, o nome do contexto, o endereço do cluster, o
namespace e a marca "somente leitura", e MUST NOT oferecer controle para trocar de contexto ou de
cluster. Quando o contexto não verifica o certificado do cluster, o cabeçalho MUST dizer que a
identidade do cluster não está sendo verificada (PRD P1, P28, I4).

#### Scenario: Cabeçalho
- **WHEN** a tela é exibida
- **THEN** contexto, cluster, namespace e "somente leitura" estão visíveis

#### Scenario: Certificado não verificado
- **WHEN** o contexto está configurado para não verificar o certificado do cluster
- **THEN** o cabeçalho mostra o aviso de identidade não verificada

### Requirement: Atualização periódica e manual
Com a aba visível, a tela SHALL refazer as listagens dos painéis do namespace selecionado em
intervalo fixo, sem a lista de namespaces, que só é consultada ao abrir a página ou trocar de
namespace, de modo que uma mudança no cluster apareça em até 15 s; um controle "atualizar
agora" SHALL trazer o retrato na hora; o horário do último retrato MUST estar visível. Com a aba
oculta, as consultas automáticas MUST parar, e voltar com um retrato novo quando a aba ficar
visível. Trocar de namespace MUST parar as consultas do anterior (PRD P15, P16; ADR 004).

#### Scenario: Mudança aparece sozinha
- **WHEN** um deployment perde réplicas no cluster com a tela aberta
- **THEN** a tela mostra a mudança em até 15 s sem ação do operador

#### Scenario: Aba oculta
- **WHEN** a aba fica oculta por um minuto
- **THEN** nenhuma listagem é feita nesse minuto, e uma é feita ao voltar

### Requirement: Não lido nunca aparece como vazio
Um painel cuja listagem não foi lida MUST mostrar que não foi lido e o motivo; MUST NOT mostrar
lista vazia, "sem endpoint", `0/0` nem sumir (PRD I3).

#### Scenario: Negado não é vazio
- **WHEN** a listagem de deployments é negada
- **THEN** o painel de deployments diz "sem permissão para listar deployments em <namespace>",
  não "nenhum deployment"

### Requirement: Cluster que não responde
Quando o cluster não responder (conexão recusada ou tempo esgotado), a tela SHALL mostrar, em até
10 s do início da tentativa, um aviso de cluster sem resposta com o horário desde quando; o
retrato anterior, se houver, MUST continuar visível e marcado com a idade; sem retrato anterior,
os painéis dizem que nada pôde ser lido; a aplicação continua tentando e remove o aviso quando o
cluster volta (PRD P17).

#### Scenario: Cluster desligado com retrato anterior
- **WHEN** o cluster para de responder depois de um retrato bem-sucedido
- **THEN** a tela mostra o aviso e o retrato anterior marcado "retrato de há <idade> — cluster sem
  resposta"

#### Scenario: Cluster volta
- **WHEN** o cluster volta a responder
- **THEN** o aviso some e o retrato é atualizado sem reiniciar a aplicação

### Requirement: Credencial recusada
Quando a credencial for recusada, a tela SHALL mostrar aviso de credencial recusada. Se o contexto
usa plugin de autenticação, o aviso sai sozinho quando a recarga (spec `leitura-do-cluster`)
entrega credencial aceita; se a credencial é fixa, o aviso MUST pedir renovação por fora e
reinício da aplicação (PRD P18).

#### Scenario: Token fixo expirado
- **WHEN** o token fixo do contexto expira com a tela aberta
- **THEN** a tela mostra credencial recusada, pedindo renovação e reinício, e nenhum painel vazio
  como se o namespace estivesse vazio

### Requirement: Permissão negada por tipo
Cada painel negado MUST mostrar "sem permissão para listar <tipo> em <namespace>", e os demais
painéis MUST mostrar seus dados (PRD P19).

#### Scenario: platform-ro
- **WHEN** o contexto pode listar pods, services e eventos, e não pode listar deployments
- **THEN** só o painel de deployments mostra a negação

### Requirement: Nenhum stack trace
Nenhuma falha de leitura nem defeito da aplicação SHALL mostrar stack trace na tela ou no
console; um defeito não previsto aparece como "erro interno ao ler <tipo>" com o tipo do erro, e
o resto da tela continua utilizável (PRD P20).

#### Scenario: Defeito ao interpretar pods
- **WHEN** a interpretação de pods levanta um erro não previsto
- **THEN** o painel de pods mostra "erro interno ao ler pods" com o tipo do erro, e os outros
  painéis seguem

