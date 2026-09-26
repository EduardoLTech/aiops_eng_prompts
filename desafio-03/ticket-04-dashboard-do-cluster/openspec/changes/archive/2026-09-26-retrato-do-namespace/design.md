## Context

O comportamento está no PRD-0001 e nas specs desta change; as decisões que atravessam o projeto
estão nos ADRs: Python (001), página web local com HTML gerado no servidor e camadas de defesa
(002), cliente oficial `kubernetes` com obrigações de uso (003), consulta periódica (004),
EndpointSlice (005), lista de permissão de listagens (006), laboratório kind (007), workload
(008), eventos `core/v1` (009) e Flask com condições de uso (010). Este documento decide o que os
ADRs deixaram aberto: estrutura do código, onde a guarda fica no cliente, quem dispara as
consultas, como a tela se atualiza sem script embutido, os tempos, e como o laboratório é montado.

Fatos verificados no pacote `kubernetes` 36.0.3 (2026-09-26) que moldam o desenho:
- `ApiClient` monta a URL como `configuration.host + resource_path`, com parâmetros de caminho
  codificados sem nenhum caractere seguro (`/` vira `%2F`), e passa os parâmetros de consulta
  separados até `RESTClientObject.request(method, url, query_params=...)`;
- `ApiClient.rest_client` é o objeto que faz a chamada ao urllib3; o módulo de fluxo troca
  `ApiClient.request` por websocket, e o cliente assíncrono é outro pacote (`kubernetes.aio`);
- `RESTClientObject` monta o `PoolManager` com `configuration.retries` quando definido, e não
  passa `redirect` nas chamadas.

Restrições: roda em Windows e Linux; uma pessoa por instância; o laboratório é kind 0.27.0 com
Kubernetes 1.32.2, e exige Docker.

## Goals / Non-Goals

**Goals:**
- Separar o que fala com o cluster (contexto, cliente guardado, listagens) do que é puro
  (redução dos objetos, derivação de estados, ordenação de eventos), para que quase todo o
  comportamento das specs seja testável sem cluster, com objetos de API gravados.
- Um único objeto de cliente, com a guarda instalada nele, e um teste que prova que não há outro.
- Nenhuma consulta ao cluster sem uma aba visível pedindo.
- Laboratório reproduzível por script, com cada cenário de falha sob comando.

**Non-Goals:**
- Watch, multicluster, ações sobre objetos, logs (fora do escopo do PRD).
- Servidor para mais de uma pessoa, TLS na tela, empacotamento para distribuição.

## Decisions

### D1 — Estrutura em camadas puras em volta do cliente guardado

```
dashboard_cluster/
  __main__.py    ponto de entrada: argumentos (porta), subida, códigos de saída, captura final
  contexto.py    carga do kubeconfig sem gravar; dados do contexto (nome, servidor, namespace,
                 se usa plugin, se verifica certificado); erros de não subir (P3)
  guarda.py      RESTClientObject com a lista de permissão (D2); a única classe que chama o
                 urllib3
  cliente.py     monta Configuration + ApiClient com a guarda, tempos e identificação (D3);
                 recarga da credencial do plugin (D4)
  leitura.py     as seis listagens; cada uma devolve Desfecho(lida|negada|credencial|
                 sem_resposta|erro, objetos reduzidos ou motivo)
  modelos.py     puro: redução de cada objeto aos campos da tela (I8) e derivação de estado de
                 pod, falha, prontos, endpoint, horário e contagem de evento
  retrato.py     monta o retrato de um namespace a partir dos desfechos; guarda o último retrato
                 lido por namespace, com horário, para P17
  web.py         Flask: checagens antes de toda rota (D5), cabeçalhos depois de toda resposta,
                 rotas da página e do fragmento
  console.py     única saída para o console, com neutralização de texto externo (P24)
  templates/     modelos .html (cabeçalho, página, fragmento dos painéis)
  static/        tela.js (atualização e busca) e tela.css
tests/           unitários com objetos de API gravados do laboratório; testes da guarda e de
                 caminho único; testes da tela com o cliente de teste do Flask
laboratorio/     scripts do kind, kubeconfigs por cenário, kustomize do workload, evidência
```

Por que assim: `modelos.py` e `retrato.py` recebem objetos e devolvem modelos; testam-se com
respostas reais gravadas, sem rede. Alternativa descartada: montar o HTML direto dos objetos da
API — acopla a tela ao formato da API e deixa o objeto inteiro, com dado sensível, chegar ao
modelo de página (I8).

### D2 — A guarda é o `rest_client` do único `ApiClient`

`guarda.py` define uma subclasse de `RESTClientObject` cujo `request` confere, antes de chamar a
implementação original: método `GET`; esquema, host e porta da URL iguais aos do `server` do
contexto; o caminho da URL — já codificado, como sai — casando por inteiro com uma das seis
expressões do ADR 006, com `{ns}` no formato de nome de namespace; nenhum `%`, `..`, `//` nem
barra final; chaves de `query_params` só entre `limit` e `continue`. Qualquer falha levanta
`RequisicaoProibida`, que a leitura trata como defeito (não deveria acontecer em uso).

`cliente.py` cria o `ApiClient` e troca `api_client.rest_client` pela instância guardada. O
teste de caminho único (spec `leitura-do-cluster`) varre os imports e chamadas dos módulos da
aplicação (análise do código-fonte) e confere, por teste, que o `rest_client` do cliente em uso é
da classe guardada.

Alternativa descartada: guardar em `ApiClient.request` — o módulo de fluxo troca exatamente esse
método; e em nível de urllib3 (`PoolManager`) — perderia o controle de qual chamada é de
listagem, já com a URL final.

### D3 — Configuração do cliente

- Kubeconfig carregado com `persist_config=False`, na `Configuration` própria da aplicação (não
  na global do pacote).
- `configuration.retries = Retry(total=0, redirect=0)`: sem nova tentativa dentro do ciclo (a
  próxima atualização é a nova tentativa) e redirecionamento vira erro.
- Tempo por listagem `_request_timeout=(3, 5)` (conexão, leitura), e o ciclo é sequencial: na
  primeira listagem "sem resposta", as seguintes do ciclo recebem o mesmo desfecho sem tentar.
  Pior caso até o aviso: 5 s de leitura mais o processamento, dentro dos 10 s de P17.
- `configuration.debug = False` e loggers `kubernetes`, `urllib3` e `werkzeug` em `WARNING`
  fixados no código, depois de qualquer configuração de log.
- Agente de usuário `dashboard-cluster/<versão>` em `api_client.user_agent`.
- `contexto.py` expõe se o cluster tem `insecure-skip-tls-verify` (P28).

### D4 — Recarga da credencial do plugin no 401

Se uma listagem terminar em 401 e o usuário do contexto tiver `exec`, `cliente.py` carrega o
kubeconfig de novo numa `Configuration` nova (um carregador novo executa o plugin de novo),
monta um `ApiClient` novo com a mesma guarda, e repete aquela listagem uma vez. Um contador por
ciclo impede segunda recarga. Credencial fixa não é recarregada: o desfecho é "credencial" e o
aviso pede renovação e reinício.

### D5 — Quem consulta é a aba visível

Não há laço em segundo plano no servidor. A página carrega com o retrato completo gerado no
servidor; `tela.js` pede `/painel?ns=<ns>` a cada 10 s enquanto a aba está visível (API de
visibilidade da página) e no "atualizar agora". Cada pedido dispara o ciclo de listagens daquele
namespace. Assim P16 (aba oculta não consulta, troca de namespace para as consultas do anterior)
sai do próprio desenho, sem estado de agendamento no servidor.

O fragmento é HTML gerado pelos mesmos modelos com escape; `tela.js` o interpreta com
`DOMParser` (que não executa script) e substitui o contêiner dos painéis; depois reaplica a
busca, que é filtro no navegador sobre as linhas já presentes (P12), e restaura a rolagem.
Inserir o fragmento é inserir marcação que veio pronta dos modelos do servidor — nenhum texto
avulso é inserido como marcação, e a política de conteúdo sem script embutido é a segunda camada.
O ADR 010 foi ajustado para dizer isso.

Alternativa descartada: montar as tabelas no navegador a partir de JSON — tira o HTML do
servidor, contra o ADR 002, e põe o escape de cada campo na mão do script.

### D6 — Checagens de requisição e cookie

Antes de toda rota (inclusive estáticos e 404, por `before_request` e pelo tratamento de 404):
1. destino declarado (`Host`) exatamente `127.0.0.1:<porta>`; `X-Forwarded-*` ignorados;
2. `Sec-Fetch-Site`, se presente, em `same-origin` ou `none`; `Origin`, se presente, igual a
   `http://127.0.0.1:<porta>`;
3. chave: parâmetro `chave` no endereço ou cookie `retrato_<porta>`, comparado com
   `hmac.compare_digest`; com a chave no endereço e válida, a resposta define o cookie
   `HttpOnly`, `SameSite=Strict`, `Path=/`, sem `Domain`, e é uma página mínima com
   `meta refresh` para `/` com os demais parâmetros.

*(corrigido na implementação, 2026-09-26)* A primeira versão fazia a checagem de origem antes
da chave e respondia 303. No navegador real, a navegação aberta a partir de outra aplicação
chega com `Sec-Fetch-Site: cross-site` e foi recusada; e, mesmo aceita, o 303 herda a marca de
outro site e o navegador não envia o cookie `SameSite=Strict` na página seguinte. Agora a
chave válida no endereço é conferida antes da origem (quem tem a chave é quem subiu a
aplicação), e o `meta refresh` faz a navegação seguinte partir da própria origem. O destino do
refresh é sempre `/`, nunca o caminho pedido, para não virar redirecionamento aberto.

Recusa: resposta 403 fixa, sem corpo variável. Chave de `secrets.token_urlsafe(32)` (256 bits),
em memória.

Cabeçalhos de P26 em `after_request`, inclusive respostas de erro e estáticos.

### D7 — Servidor sem `app.run`

O servidor sobe por `werkzeug.serving.make_server("127.0.0.1", porta, app, threaded=True)`, sem
`app.run` nem `flask run`, que leem `FLASK_DEBUG`, `FLASK_RUN_HOST` e arquivos `.env`; o
depurador e o recarregador nem são montados. A linha de subida é a única escrita no console com
a chave. Porta padrão fixa, com argumento `--porta`; porta ocupada é erro de subida (P3).

### D8 — Laboratório

```
laboratorio/
  kind-config.yaml       nó único, apiserver com política de auditoria (nível Metadata) e
                         log em arquivo montado do nó
  auditoria.yaml         política: Metadata para tudo
  criar.sh / destruir.sh cluster metacortex-lab, com confirmação para destruir
  kubeconfigs.sh         gera, fora do repositório: admin; app (SA exclusiva, papel view);
                         restrito (sem namespaces, sem deployments, sem endpointslices);
                         token de vida curta; endereço que não responde (IP não roteável)
  workload/fake-shop/    kustomize sobre os manifests da execução 04: imagem de origem,
                         namespace, Secret, e remoção da readinessProbe (ADR 008)
  workload/kube-news/    kustomize sobre os manifests da execução nova da skill
  cenarios/              objetos para provocar cada estado (imagem inexistente, processo que
                         sai, pod não agendável, service sem seletor, ExternalName, texto hostil,
                         carga para P14)
  coletar_evidencia.py   roda os cenários, captura telas, respostas, console, auditoria
```

Alternativa descartada: um kubeconfig só com troca de usuário por comando — misturaria as
credenciais na mesma sessão e tornaria a auditoria ambígua.

## Risks / Trade-offs

- [A guarda depende de `RESTClientObject.request` e de `ApiClient.rest_client` da série 36.x]
  → teste que monta o cliente real e prova a recusa; versão travada em `>=36,<37`.
- [Uma dependência pode abrir conexão por conta própria, fora do que o teste de caminho único
  enxerga] → auditoria da evidência filtrada pelo usuário exclusivo da aplicação.
- [Inserir o fragmento é inserir marcação] → marcação só dos modelos com escape; teste de texto
  hostil em todos os campos; CSP sem script embutido.
- [Listar todos os eventos para ordenar num namespace ruidoso] → medição no cenário de P14; o
  corte de 200 limita o que vai para a tela.
- [Ciclo sequencial soma tempos] → no cluster saudável, seis listagens locais levam frações de
  segundo; medido na evidência.
- [Cookie enviado a outros servidores da máquina] → risco residual declarado no PRD; a chave
  muda a cada subida.
- [Auditoria no kind 0.27.0 não testada] → resolvido: funcionou em nível Metadata
  (`evidencia/16-auditoria.txt`, ADR 007).

## Open Questions

- O merge de vários arquivos em `KUBECONFIG` pelo carregador do cliente 36.x precisa ser
  conferido em teste (spec `leitura-do-cluster`).
- ~~Como o evento emitido pela API nova chega lido pela `core/v1` no kind 1.32~~ — resolvido:
  o do agendador vem com `count` e `lastTimestamp`; o criado pela `events.k8s.io/v1` vem sem
  eles (ADR 009, amostra em `tests/amostras/`).
- ~~Leitura do ajuste de saúde do fake-shop~~ — resolvido: remoção da readiness no laboratório
  por kustomize, com as leituras descartadas no ADR 008.
