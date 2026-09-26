---
adr_number: "007"
status: aceito
created: 2026-09-26
supersedes: ""
superseded_by: ""
---

# ADR 007: O cluster da evidência é o kind local `metacortex-lab`, recriado, com contextos de laboratório para os cenários de falha

## Contexto
O enunciado pede o dashboard funcionando contra um cluster real, acessível pelo kubeconfig, e o
comportamento nos cenários em que o ambiente não colabora: cluster que não responde, credencial
expirada e permissão negada para um tipo de objeto enquanto os outros continuam acessíveis
(como com o `platform-ro`). O PRD-0001 acrescenta a auditoria do apiserver como prova de só
leitura.

Em 2026-09-26 o Docker Desktop estava parado e o kubeconfig da máquina não tinha mais o
contexto `kind-metacortex-lab` usado nos Tickets 01 e 02; restavam um contexto EKS e um GKE. A
conta de serviço de leitura `triagem-leitura` do Ticket 02 e o script que gera o kubeconfig
dela existem. O kind instalado (0.27.0) sobe Kubernetes 1.32.2.

## Alternativas Consideradas
- **kind `metacortex-lab`, recriado** — custo zero, sob controle total: dá para desligar o
  cluster (sem resposta), emitir token de vida curta (credencial expirada), criar uma conta de
  serviço com leitura parcial (permissão negada por tipo) e ligar a auditoria do apiserver. Já
  recebeu os manifests do fake-shop no Ticket 01. Contra: nó único local, versão 1.32 (sem o
  aviso de deprecação do Endpoints, ADR 005); não reproduz latência nem tamanho de um cluster do
  parque.
- **GKE `estudo-dev-gke-cluster`** — cluster gerenciado de verdade, mais próximo do parque.
  Contra: custo por hora; a auditoria do apiserver e o desligamento do cluster não ficam sob
  controle de quem opera do mesmo jeito; a credencial expirada viria do plugin de autenticação da
  nuvem, que renova sozinho e torna o cenário difícil de reproduzir.

## Decisão
kind `metacortex-lab`, recriado por script versionado na pasta do laboratório, com auditoria do
apiserver ligada e com kubeconfigs de laboratório separados para cada cenário: o de
administração (para subir o workload e provocar falhas), o de um usuário exclusivo da aplicação
(para a auditoria da sessão de evidência ser filtrada por ele), o de leitura parcial (sem listar
namespaces, sem ao menos um tipo de objeto da tela e sem os endereços dos services), o de token
de vida curta e o que aponta para um endereço que não responde. O cluster sem resposta é
exercitado de dois jeitos, porque falham de forma diferente: parar o contêiner do nó dá conexão
recusada na hora; o endereço que não responde só falha pelo tempo limite. A escolha do kind é do
usuário (brainstorm de 2026-09-26).

Verificado em 2026-09-26: a auditoria em nível Metadata funciona no kind 0.27.0
(`evidencia/16-auditoria.txt`). O token de 10 min ainda foi aceito 16 s depois do vencimento e
recusado aos 62 s; a coleta de evidência espera o vencimento mais 75 s antes de conferir o
aviso de credencial recusada.

## Consequências
- **Positivas:** todos os cenários de falha do enunciado são reproduzíveis sob comando, sem
  custo; a auditoria dá prova de só leitura do lado do cluster.
- **Negativas:** "cluster real" é um cluster local de nó único; latência, volume e políticas de
  um cluster gerenciado não são exercitados. O limite de P14 do PRD-0001 é medido com objetos
  criados para isso, não com um namespace de produção. A credencial de vida curta é fixa (token),
  então só exercita o caso "renovar e reiniciar" de P18; o caso do plugin de autenticação fica
  provado em teste, não no laboratório. Recriar o cluster exige o Docker rodando.
- **Neutras / trade-offs aceitos:** os kubeconfigs de laboratório ficam fora do repositório (são
  credenciais); o que se versiona é o script que os gera.
