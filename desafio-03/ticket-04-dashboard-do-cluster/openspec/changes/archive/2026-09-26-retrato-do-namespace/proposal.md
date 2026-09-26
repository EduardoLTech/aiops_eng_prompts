## Why

Toda triagem começa com seis a dez comandos de terminal para montar o retrato de um namespace, e
quem está com um contexto de leitura restrita vê ainda menos. O comportamento esperado de uma
tela que encurte esses primeiros minutos está no PRD-0001, e as decisões técnicas nos ADRs
001–010 (`docs/`); esta change leva isso ao código.

## What Changes

- Nova aplicação local, em Python com Flask, que sobe na máquina de quem opera sobre o contexto
  corrente do kubeconfig e serve, só para a própria máquina, a página do retrato de um namespace.
- Leitura do cluster pelo cliente oficial `kubernetes`, sem gravar no kubeconfig, com tempo
  limite explícito, recarga da credencial do plugin de autenticação na recusa, e por um único
  caminho de saída que só deixa passar seis listagens (namespaces, pods, deployments, services,
  endereços dos services e eventos).
- Painéis de pods (estado, reinícios, último término, motivo da falha), deployments (prontos
  sobre desejados), services (cinco estados de endpoint, por EndpointSlice) e eventos (ordenados
  com a regra de horário que cobre a API nova), com filtro por namespace e busca por nome.
- Atualização por consulta periódica do namespace selecionado, parada com a aba oculta, e avisos
  por painel e por cluster quando o ambiente não colabora (sem resposta, credencial recusada,
  permissão negada), sem nunca mostrar "não li" como "não tem".
- Camadas de segurança da tela local: escuta em `127.0.0.1`, chave de acesso por subida que vira
  cookie, recusa de outro destino e de outra origem, escape e política de conteúdo, cabeçalhos,
  depuração desligada e objetos reduzidos ao que a tela mostra.
- Laboratório de validação fora da aplicação: kind `metacortex-lab` recriado com auditoria,
  kubeconfigs por cenário, fake-shop e kube-news com manifests da skill de manifests (ADR 007,
  ADR 008).

## Capabilities

### New Capabilities

- `leitura-do-cluster`: contexto corrente e kubeconfig, identificação da aplicação, cliente
  guardado por lista de permissão de listagens, classificação do desfecho de cada listagem
  (lida, negada, credencial recusada, sem resposta, erro) e redução dos objetos ao que a tela
  mostra (PRD P1–P4, P16, P18 no que toca à credencial, I1, I2, I5, I7, I8; ADRs 003, 004, 006).
- `retrato-do-namespace`: o que cada painel mostra e como os estados são derivados da API —
  namespaces, pods, deployments, services e endpoint, eventos, busca, "pronto não é saudável" e
  o limite de namespace grande (PRD P5–P14; ADRs 005, 009).
- `atualizacao-e-avisos`: atualização periódica e manual, horário do retrato, aba oculta,
  avisos de cluster sem resposta, credencial recusada e permissão negada por painel, retrato
  velho marcado, nenhum stack trace, destino sempre visível (PRD P15–P20, P28, I3, I4; ADR 004).
- `seguranca-da-tela`: escuta local, chave de acesso e cookie, destino e origem da requisição,
  texto do cluster como texto (tela e console), credencial fora da tela e do console,
  cabeçalhos e política de conteúdo, ambiente que não liga depuração (PRD P21–P27, I6; ADRs 002,
  010).

### Modified Capabilities

Nenhuma — não há specs anteriores neste projeto.

## Impact

- **Código novo:** pacote Python em `ticket-04-dashboard-do-cluster/` (aplicação, modelos de
  página, script estático, testes, `pyproject.toml`).
- **Dependências novas:** `kubernetes` 36.x e Flask 3.x; pytest para testes.
- **Laboratório:** scripts que recriam o kind com auditoria, geram os kubeconfigs de cada
  cenário, aplicam o workload por kustomize sobre os manifests da skill e coletam a evidência.
  Exige o Docker rodando. Os manifests do kube-news saem de uma execução nova da skill de
  manifests, registrada na pasta do ticket.
- **Documentos:** o TRD passa a registrar módulos, rotas, estrutura de pastas e testes quando o
  código existir. Correções que a implementação exigir no PRD entram na curadoria.
