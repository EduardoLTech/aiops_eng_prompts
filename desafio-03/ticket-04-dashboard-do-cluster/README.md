# Ticket 04 — Dashboard do cluster

Aplicação que roda na máquina de quem opera, usa o kubeconfig que já está lá e mostra, só
lendo, o retrato de um namespace do cluster do contexto corrente: pods, deployments, services
com estado de endpoint e eventos, com filtro por namespace e busca por nome. Continua útil
quando o ambiente não colabora (cluster sem resposta, credencial recusada, permissão negada
para um tipo de objeto).

| O quê | Onde |
|---|---|
| Comportamento (PRD) | `docs/prds/PRD-0001-retrato-do-namespace.md` |
| Decisões (ADRs) e baseline técnico (TRD) | `docs/adrs/`, `docs/trd.md` |
| Ciclo OpenSpec | `openspec/` |
| Código | `dashboard_cluster/` |
| Testes | `tests/` (amostras reais da API em `tests/amostras/`) |
| Laboratório (kind, identidades, workload, cenários, coleta de evidência) | `laboratorio/` |
| Execução nova da skill de manifests (kube-news) | `execucoes/01-escrita-kube-news-stg/` |
| Evidência de execução real | `evidencia/` |
| O que aconteceu com as skills | `skills-no-ticket.md` |
| Curadoria | `curadoria.md` |

## Instalar

Python 3.11 ou mais novo.

```sh
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[teste]"   # Linux: .venv/bin/python
```

## Rodar

Deixe corrente, por fora, o contexto que quer olhar (`kubectl config use-context ...`), e:

```sh
dashboard-cluster            # ou: python -m dashboard_cluster [--porta 8765]
```

A aplicação imprime uma linha com o contexto e o cluster, e uma com o endereço da tela, que
leva a chave de acesso desta subida. Abra esse endereço no navegador: a chave vira cookie e
some do endereço. A chave muda a cada subida; outra pessoa da mesma máquina, ou uma página de
outro site, não abre a tela sem ela.

- **Só o contexto corrente, e só o da subida.** Para olhar outro cluster, troque o contexto por
  fora e reinicie a aplicação. Não há seletor de contexto na tela.
- **Só leitura.** A aplicação só faz seis listagens (namespaces, pods, deployments, services,
  endereços dos services e eventos), e recusa qualquer outra requisição antes de ela sair da
  máquina (ADR 006). Mesmo assim, **use um contexto com credencial de leitura** (papel `view`
  ou equivalente): é a defesa que não depende do código.
- **Só a própria máquina.** A tela escuta em `127.0.0.1`. Variáveis como `FLASK_DEBUG` ou
  `FLASK_RUN_HOST` não têm efeito.
- A tela se atualiza a cada 10 s enquanto a aba está visível, e no botão "atualizar agora".
  Aba oculta não consulta o cluster.
- Não sobe (código 2, uma linha no stderr) sem kubeconfig, sem contexto corrente, com contexto
  apontando para cluster ou usuário inexistente, com plugin de autenticação ausente, ou com a
  porta ocupada.

## Laboratório de validação (ADR 007, ADR 008)

Em bash (Git Bash no Windows), com Docker e kind:

| Passo | Comando | O que faz |
|---|---|---|
| 1 | `bash laboratorio/criar.sh` | kind `metacortex-lab` com auditoria do apiserver (nível Metadata) |
| 2 | `bash laboratorio/kubeconfigs.sh` | Identidades de laboratório e um kubeconfig por cenário em `~/.kube/dashboard-lab/`, fora do repositório |
| 3 | `kubectl kustomize --load-restrictor LoadRestrictionsNone laboratorio/workload/fake-shop \| kubectl apply -f -` (idem `kube-news`) | Workload com os manifests da skill de manifests, desvios de laboratório por cima |
| 4 | `kubectl apply -f laboratorio/cenarios/estados.yaml` | Um objeto para cada estado da tela, inclusive texto hostil |
| 5 | `.venv/Scripts/python -m pip install -e ".[laboratorio]"` e `.venv/Scripts/python laboratorio/coletar_evidencia.py` | Coleta a evidência (uns 15 min; usa o Chrome instalado, em modo headless) |
| 6 | `bash laboratorio/destruir.sh --confirmo` | Apaga o cluster |

## Testar

```sh
.venv/Scripts/python -m pytest -q
```

A suíte não precisa de cluster: os modelos rodam sobre respostas reais da API gravadas no
laboratório; a guarda de só leitura é testada com o cliente oficial de verdade, interceptado
antes da rede; a tela, com o cliente de teste do Flask; e a subida, como processo separado.
