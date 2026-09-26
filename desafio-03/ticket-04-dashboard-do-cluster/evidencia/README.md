# Evidência — dashboard contra o kind `metacortex-lab`

Coletada em 2026-09-26, entre 22:07 e 22:19 UTC, por `laboratorio/coletar_evidencia.py`, com o
código final. Cluster kind 0.27.0 (Kubernetes 1.32.2, nó único) com auditoria do apiserver;
aplicação sob uma conta de serviço exclusiva (`dashboard-lab/dashboard-app`, papel `view`),
salvo onde o cenário pede outra. Navegador: Chrome 153 em modo headless, pelo Playwright.

O resumo verificável está em `resultado.json`; cada linha abaixo aponta o critério de aceite do
PRD-0001 e o arquivo. A chave de acesso de cada instância foi conferida (uma ocorrência só, na
linha de subida) e depois substituída por `<chave-da-sessao>` nos arquivos.

| Critério (PRD-0001 §7) | Resultado | Arquivos |
|---|---|---|
| Retrato dos dois workloads e cabeçalho com contexto, cluster e "somente leitura" | fake-shop (`orion-stg`) e kube-news (`helio-stg`) | `01-*`, `02-*` |
| Pod com imagem inexistente, processo que sai, OOMKilled, não agendável; deployments abaixo do desejado; cinco estados de endpoint | todos presentes | `03-retrato-cenarios-lab.*` |
| Pronto sem verificação (fake-shop sem readiness, ADR 008) | marcado | `01-*` |
| Busca filtra e sobrevive à atualização automática | sim | `04-busca.*`, `05-*` |
| Mudança feita no terminal aparece sozinha (P15, limite 15 s) | 9,6 s | `05-mudanca-acompanhada.*` |
| Namespace grande: 300 pods, 100 deployments, 100 services, 250 eventos (P14, limites 5 s e 1 s) | tela em 0,54 s; busca em 2,1 ms; "50 ficaram de fora" | `06-namespace-grande.*` |
| Cluster desligado — conexão recusada (P17, limite 10 s) | aviso em 2,1 s da tentativa; retrato anterior marcado com a idade; aviso sumiu sozinho 9,1 s depois do `docker start` | `07-*`, `08-*` |
| Endereço que não responde — tempo esgotado (P17) | tela com aviso em 3,5 s | `09-*` |
| Contexto restrito: namespaces, deployments e endpointslices negados | aviso de namespaces, nome digitado aceito, deployments "sem permissão", endpoint "desconhecido (sem permissão)", pods e eventos lidos | `10-*` |
| Nome de namespace inválido (`../secrets`) | recusado sem consulta | `11-*` |
| Troca do contexto corrente por fora (P2) | a aplicação seguiu no contexto da subida | `12-*` |
| Não sobe: sem contexto, usuário inexistente, kubeconfig ausente, porta ocupada (P3) | código 2 e uma linha em todos | `13-nao-sobe.json` |
| Recusas de chave, destino e origem; cabeçalhos em toda resposta; IP de rede recusado; `FLASK_DEBUG=1`/`FLASK_RUN_HOST=0.0.0.0` sem efeito; caminho com ESC neutralizado no console | 13 recusas, cabeçalhos em todas; escuta só em `127.0.0.1` | `14-seguranca.txt`, `console-app-erro.txt` |
| Credencial fixa vencida (P18) | aviso pedindo renovar e reiniciar, nenhum painel vazio | `15-*` |
| Auditoria filtrada pelas contas da aplicação (I1, I7, P16) | 410 requisições, todas `list` dos seis tipos; a lista de namespaces só nas 11 aberturas de página, fora dos 72 ciclos de atualização (P16); com o agente da aplicação; 0 fora da lista; 0 Secret ou ConfigMap | `16-auditoria.txt` |
| Kubeconfig igual antes e depois (I5) | sim (hash de todos os arquivos) | `resultado.json` |
| Credencial nas saídas (P25): tokens e caminhos dos kubeconfigs em consoles, páginas e respostas | 0 ocorrências | `resultado.json` |

## Não verificado aqui

- **Credencial obtida por plugin de autenticação** (recarga no 401, P18): só em teste
  (`tests/test_leitura.py`); o laboratório usa token fixo.
- **Linux**: a evidência é da máquina Windows de desenvolvimento. Os riscos próprios de Linux
  (linha de comando de outro processo, PIN do depurador) são cobertos por requisito e teste, não
  por execução.
- **Cluster gerenciado e produção:** latência, volume e políticas de um cluster do parque não são
  exercitados por um kind de nó único.
- **Verificação de identidade do cluster desligada (P28):** só em teste (`tests/test_web.py`).
