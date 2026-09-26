# TRD — Dashboard do cluster

> Documento técnico global do projeto. Granularidade baixa: cobre o que é global e estável.
> Regras finas ficam em ADRs.

## Stack

| Dimensão | Valor |
|---|---|
| Linguagem principal | Python (ADR 001); ≥ 3.11 declarado no `pyproject.toml`, validado em 3.14.3 |
| Runtime/plataforma | Aplicação local na máquina de quem opera, servindo página web só para a própria máquina (ADR 002) |
| Framework principal | Flask ≥ 3.1, < 4 (ADR 010), validado em 3.1.3 com Werkzeug 3.1.8; servidor por `werkzeug.serving.make_server` |
| Banco de dados | Não aplicável — sem persistência (PRD-0001, Fora do escopo) |
| Dependências | Cliente oficial `kubernetes` ≥ 36, < 37 (ADR 003), validado em 36.0.3 com urllib3 2.8.0; os ADRs 003 e 006 dependem de detalhes internos dessa série. Laboratório: Playwright ≥ 1.50 (validado 1.63.0), com o Chrome instalado |
| Ferramentas de build | setuptools, via `pyproject.toml`; ponto de entrada `dashboard-cluster` |
| Gerenciador de pacotes | pip, em ambiente virtual (`.venv`, fora do git); extras `teste` e `laboratorio` |

## Arquitetura

### Padrão arquitetural
Aplicação local de leitura: lê o kubeconfig uma vez na subida, consulta periodicamente o
apiserver do contexto corrente só no namespace selecionado (ADR 004), por um único caminho de
saída que só permite as listagens da tela (ADR 003, ADR 006), e serve o retrato como HTML
gerado no servidor com Flask (ADR 002, ADR 010).

### Estrutura de pastas dominante
```
docs/              PRD, TRD e ADRs
openspec/          ciclo OpenSpec
dashboard_cluster/ código da aplicação; templates/ (modelos .html) e static/ (tela.js, tela.css)
tests/             testes; amostras/ tem respostas reais da API gravadas no laboratório
laboratorio/       kind com auditoria, identidades e kubeconfigs por cenário, workload, cenários
                   e a coleta de evidência (ADR 007, ADR 008)
execucoes/         execução nova da skill de manifests (kube-news)
evidencia/         saídas da coleta contra o laboratório
```

### Módulos / camadas principais

O que fala com o cluster fica em `cliente.py`, `guarda.py` e `leitura.py`; redução dos objetos,
derivação de estados e montagem do retrato são funções puras sobre o JSON da API, testáveis com
respostas gravadas.

| Módulo | Responsabilidade |
|---|---|
| `__main__.py` | Argumentos, subida, servidor em `127.0.0.1`, linha de subida com a chave, códigos de saída |
| `contexto.py` | Localiza e lê o kubeconfig (inclusive `KUBECONFIG` com vários arquivos); dados do contexto corrente; erros de não subir |
| `cliente.py` | Único `ApiClient`: kubeconfig sem regravação, tempos, sem nova tentativa nem redirecionamento, identificação própria, guarda instalada; remontagem para recarregar a credencial do plugin |
| `guarda.py` | `RESTClientObject` com a lista de permissão das seis listagens (ADR 006); único módulo que toca a camada REST |
| `leitura.py` | As seis listagens em JSON cru, paginadas; desfecho de cada uma (falha de TLS separada de cluster sem resposta); ciclo que corta na primeira sem resposta; a lista de namespaces só na abertura da página, fora da atualização periódica; recarga única no 401 |
| `modelos.py` | Redução aos campos da tela (I8); estado de pod, falha, prontos, cinco estados de endpoint, horário e ordem de eventos |
| `retrato.py` | Retrato do namespace a partir dos desfechos; último retrato lido por namespace, para o aviso de cluster sem resposta; painel negado conta como resposta, então o contexto restrito também guarda retrato |
| `web.py` | Flask: checagens de destino, origem e chave antes de toda rota; cabeçalhos de segurança depois de toda resposta; rotas |
| `console.py` | Única saída para o console, com caracteres de controle e de direção tornados visíveis |

### Rotas

Páginas (todas exigem a chave de acesso e o destino `127.0.0.1:<porta>`):

| Método | Rota | Handler |
|---|---|---|
| GET | `/?chave=…` | `conferir_requisicao`: primeira visita; define o cookie e redireciona por `meta refresh` para `/` |
| GET | `/?ns=<namespace>&busca=<termo>` | `pagina`: página completa do retrato |
| GET | `/painel?ns=<namespace>` | `painel`: fragmento dos painéis, pedido pelo script a cada 10 s com a aba visível |
| GET | `/static/tela.js`, `/static/tela.css` | arquivos estáticos do Flask |

### Modelo de dados

Não aplicável — sem persistência. O que a tela mostra é contrato de comportamento e está no
PRD-0001.

## Requisitos Não-Funcionais

| Dimensão | Requisito |
|---|---|
| Performance | Limites definidos no PRD-0001 (P14, P15, P17) |
| Disponibilidade/SLA | Não aplicável — aplicação local, sob demanda de quem opera |
| Escalabilidade | Não aplicável — uma pessoa por instância; carga no apiserver limitada ao namespace selecionado (ADR 004) |
| Segurança | Só leitura (PRD-0001 I1, ADR 006); tela só para a própria máquina, texto do cluster escapado e credencial fora da tela e do console, chave de acesso por subida, sem depurador (PRD-0001 P21–P28, ADR 002, ADR 010); Secrets e ConfigMaps não lidos e objetos reduzidos ao que a tela mostra (PRD-0001 I7, I8) |
| Observabilidade | Não definido |

## Dependências Externas

| Serviço / Sistema | Tipo | Constraint relevante | Dono |
|---|---|---|---|
| Apiserver do cluster do contexto corrente | API HTTP do Kubernetes | Só listagens dos tipos da tela (ADR 006); `list` é o único verbo exigido (ADR 004); endereços dos Services pela API EndpointSlice (ADR 005); eventos pela API `core/v1` (ADR 009) | Plataforma |
| Kubeconfig da máquina de quem opera | Arquivo local | Lido, nunca escrito, inclusive credencial renovada (PRD-0001 I5, ADR 003); autenticação por certificado, token ou plugin `exec` (ADR 003) | Operador |
| kind `metacortex-lab` (laboratório de validação) | Cluster local em contêiner | Nó único, Kubernetes 1.32.2 com kind 0.27.0; exige Docker rodando (ADR 007) | Operador do laboratório |

## Padrões

### Testes

| Item | Valor |
|---|---|
| Framework | pytest |
| Comando completo | `.venv/Scripts/python -m pytest -q` (Linux: `.venv/bin/python`), a partir da pasta do ticket |
| Cobertura mínima | Não definida; um teste por cenário das specs |
| Estratégia | Sem cluster: modelos sobre respostas reais gravadas (`tests/amostras/`); guarda com o cliente oficial de verdade, interceptado antes da rede; caminho único por análise do código-fonte; tela pelo cliente de teste do Flask; subida como processo separado. Contra cluster: `laboratorio/coletar_evidencia.py` |

### Estilo de código
- Linter: Não definido
- Formatter: Não definido
- Convenções de nomenclatura: Não definido

### Error handling
Cada listagem termina num desfecho (lida, negada, credencial, sem resposta, erro) e nunca
levanta; o painel mostra o motivo, e os outros seguem (PRD-0001 P17–P20, I3). Erro da API é
classificado pelo código HTTP; falha de rede, pela exceção da biblioteca HTTP. Nenhuma mensagem
repete texto de exceção de terceiros (pode trazer caminho de arquivo); erro não previsto aparece
como "erro interno" com o tipo. Na subida, `ErroDeSubida` vira uma linha no stderr e código 2;
defeito não previsto, código 5.

### Logging
- Formato: linhas de texto simples no console (subida no stdout; recusas, avisos e erros no stderr), com texto externo neutralizado
- Nível padrão: não há log de aplicação; loggers `kubernetes`, `urllib3` e `werkzeug` fixados em WARNING, `app.logger` desligado (ADR 003, ADR 010)
- Biblioteca: `print` em `console.py`; registro de requisições do Werkzeug silenciado (levaria a chave)

### Autenticação / autorização
A aplicação não tem autenticação própria: autentica no apiserver com a credencial do contexto
corrente do kubeconfig (ADR 003) e o alcance da leitura é o da credencial; a tela é servida só
para a própria máquina e exige a chave de acesso gerada na subida (ADR 002).

## Decisões Globais (ADRs)

| # | Título | Data | Status | Link |
|---|---|---|---|---|
| 001 | O dashboard é escrito em Python | 2026-09-26 | aceito | [ADR 001](./adrs/001-linguagem-python.md) |
| 002 | A interface é uma página web servida pela própria aplicação, só para a máquina local e protegida por chave de acesso, com HTML gerado no servidor | 2026-09-26 | aceito | [ADR 002](./adrs/002-interface-web-local.md) |
| 003 | A aplicação fala com a API do Kubernetes pelo cliente oficial de Python, não pelo `kubectl` nem por HTTP direto | 2026-09-26 | aceito | [ADR 003](./adrs/003-acesso-a-api-pelo-cliente-oficial.md) |
| 004 | A tela se atualiza por consulta periódica do namespace selecionado, com atualização manual, e não por watch | 2026-09-26 | aceito | [ADR 004](./adrs/004-atualizacao-por-consulta-periodica.md) |
| 005 | Os endereços de um Service são lidos de EndpointSlice, não de Endpoints | 2026-09-26 | aceito | [ADR 005](./adrs/005-enderecos-do-service-por-endpointslice.md) |
| 006 | A garantia de só leitura é uma lista de permissão de listagens no único caminho de saída para o cluster, provada por teste e pela auditoria do apiserver | 2026-09-26 | aceito | [ADR 006](./adrs/006-garantia-de-so-leitura.md) |
| 007 | O cluster da evidência é o kind local `metacortex-lab`, recriado, com contextos de laboratório para os cenários de falha | 2026-09-26 | aceito | [ADR 007](./adrs/007-laboratorio-cluster-kind.md) |
| 008 | O workload do laboratório é o fake-shop e o kube-news, com manifests da skill de manifests, e o fake-shop sobe sem verificação de prontidão | 2026-09-26 | aceito | [ADR 008](./adrs/008-workload-do-laboratorio.md) |
| 009 | Os eventos são lidos pela API `core/v1`, com regra de horário e contagem que cobre os eventos emitidos pela API nova | 2026-09-26 | aceito | [ADR 009](./adrs/009-eventos-pela-api-core-v1.md) |
| 010 | O servidor da tela é escrito com Flask | 2026-09-26 | aceito | [ADR 010](./adrs/010-framework-web-flask.md) |
