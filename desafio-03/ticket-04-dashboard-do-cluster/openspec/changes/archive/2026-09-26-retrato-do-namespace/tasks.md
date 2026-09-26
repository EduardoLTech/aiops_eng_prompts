## 1. Estrutura do projeto

- [x] 1.1 Criar `pyproject.toml` com `kubernetes>=36,<37` e Flask 3.x, pytest como dependência de teste, e ponto de entrada de linha de comando
- [x] 1.2 Criar o pacote `dashboard_cluster/` com os módulos do design (D1), `templates/` e `static/`
- [x] 1.3 Documentar no README do ticket como criar o ambiente, subir a aplicação, recomendar credencial de leitura, e rodar os testes

## 2. Laboratório (pré-requisito da evidência e das amostras de teste)

- [x] 2.1 `laboratorio/kind-config.yaml` e `auditoria.yaml`; `criar.sh` e `destruir.sh` do kind `metacortex-lab`; conferir que o registro de auditoria sai (Docker precisa estar rodando)
- [x] 2.2 `kubeconfigs.sh`: admin, app (SA exclusiva, papel `view`), restrito (sem namespaces, deployments e endpointslices), token de vida curta, endereço que não responde — gravados fora do repositório
- [x] 2.3 Execução nova da skill de manifests para o kube-news (imagem `v1.0.0`), registrada na pasta do ticket com prompt, relatório e o que aconteceu com a skill
- [x] 2.4 `workload/fake-shop` e `workload/kube-news`: kustomize sobre os manifests da skill (imagem de origem, namespace, Secret; fake-shop sem readinessProbe) e aplicação no kind
- [x] 2.5 `cenarios/`: objetos para cada estado das specs (imagem inexistente, processo que sai, não agendável, service sem seletor com e sem slice, ExternalName, texto hostil, carga de P14)
- [x] 2.6 Gravar respostas reais da API (pods, deployments, services, endpointslices, eventos — inclusive evento da API nova) como amostras de teste, sem valores sensíveis

## 3. Contexto e cliente guardado

- [x] 3.1 `contexto.py`: localizar kubeconfig (inclusive `KUBECONFIG` com vários arquivos), carregar com `persist_config=False`, expor nome, servidor, namespace, uso de plugin e verificação de certificado; erros de não subir (P3) com uma linha e código diferente de zero
- [x] 3.2 `guarda.py`: subclasse de `RESTClientObject` com a lista de permissão do ADR 006 (método, host, caminho por inteiro, `%`/`..`/`//`/barra final, parâmetros de consulta)
- [x] 3.3 Testes da guarda sem cluster: escrita, Secret, ConfigMap, log, exec, proxy, `watch=true`, `%2F`, `..`, prefixo válido seguido de outro recurso — todos recusados; as seis listagens aceitas
- [x] 3.4 `cliente.py`: `Configuration` própria, `Retry(total=0, redirect=0)`, tempos (3, 5), `debug` desligado, loggers em `WARNING`, agente de usuário, guarda instalada no `rest_client`
- [x] 3.5 Recarga da credencial do plugin no 401, no máximo uma vez por ciclo (D4), com teste usando plugin de teste
- [x] 3.6 Teste de caminho único: varredura do código da aplicação por usos proibidos fora de `guarda.py`, e prova de que o `rest_client` em uso é o guardado
- [x] 3.7 Teste de kubeconfig inalterado depois de subir e de recarregar credencial

## 4. Leitura e modelos

- [x] 4.1 `leitura.py`: as seis listagens, desfecho por listagem (lida, negada, credencial, sem resposta, erro), ciclo sequencial que corta na primeira "sem resposta"
- [x] 4.2 `modelos.py`: redução de cada objeto aos campos da tela (I8), com teste de variável de ambiente sensível e anotação de manifesto aplicado ausentes do modelo
- [x] 4.3 Estado, reinícios, último término e falha de pod (P7, P8), um teste por cenário da spec
- [x] 4.4 Prontos sobre desejados com campo ausente (P9)
- [x] 4.5 Cinco estados de endpoint por EndpointSlice, com dual-stack, prontidão ausente, service sem seletor com e sem slice, ExternalName e slices negados (P10)
- [x] 4.6 Horário, contagem e ordenação de eventos com a regra de fallback, corte de 200 depois de ordenar (P11)
- [x] 4.7 `retrato.py`: montagem do retrato, último retrato lido por namespace com horário, validação do nome de namespace de qualquer origem

## 5. Tela

- [x] 5.1 `web.py`: checagens antes de toda rota (destino, origem, chave, cookie e página de entrada com `meta refresh`, que substituiu o 303 — curadoria #8) e cabeçalhos de P26 em toda resposta, inclusive 404 e estáticos
- [x] 5.2 Modelos `.html`: cabeçalho (contexto, cluster, namespace, somente leitura, aviso de certificado não verificado), painéis, avisos por painel e de cluster, retrato velho marcado, campo de namespace digitado
- [x] 5.3 `static/tela.js`: atualização a cada 10 s com aba visível, "atualizar agora", troca do fragmento por `DOMParser`, busca no navegador preservada, rolagem restaurada; `tela.css` com quebra de texto longo
- [x] 5.4 Teste estático dos modelos (só `.html`, sem desligar escape, atributos entre aspas)
- [x] 5.5 Testes da tela com o cliente de teste do Flask: recusas de P22 e P23 (lista de casos do PRD), cookie, cabeçalhos, texto hostil em todos os campos, nenhum stack trace, "não lido" nunca vazio
- [x] 5.6 `console.py` e `__main__.py`: servidor por `make_server` em `127.0.0.1`, chave só na linha de subida, porta ocupada como erro, neutralização de texto externo; teste com `FLASK_DEBUG=1` e `FLASK_RUN_HOST=0.0.0.0` definidos

## 6. Validação no laboratório e entrega

- [x] 6.1 `coletar_evidencia.py`: retrato dos dois workloads e de cada cenário, cluster desligado, endereço que não responde, token expirado, contexto restrito, busca, mudança acompanhada, namespace grande, com capturas de tela, respostas e console
- [x] 6.2 Auditoria da sessão filtrada pelo usuário exclusivo da aplicação: só as listagens permitidas; kubeconfig igual antes e depois; busca da credencial em toda saída capturada
- [x] 6.3 Conferir cada critério de aceite do PRD-0001 e marcar com o arquivo de evidência
- [x] 6.4 Registro do que aconteceu com as skills durante o ticket (quais dispararam sozinhas, quais foram chamadas à mão, onde apareceram sem dever, o que foi reexplicado)
- [x] 6.5 Curadoria: correções do documento durante a implementação, o que o agente entendeu diferente, e a justificativa estendida de cada decisão aberta (linguagem e stack, acesso à API, atualização, endereços dos services, primeira fatia) contra ao menos duas alternativas descartadas
- [x] 6.6 Atualizar o TRD por consequência (módulos, rotas, estrutura, testes) e o README de `desafio-03/`
- [x] 6.7 `openspec validate --strict` e arquivar a change
