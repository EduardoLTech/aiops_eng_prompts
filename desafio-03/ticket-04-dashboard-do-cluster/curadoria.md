# Curadoria — Ticket 04

O que mudou entre o que foi escrito antes do código e o que duas revisões independentes (crítica
e de segurança, sobre os documentos), a implementação e a execução contra o cluster mostraram.
Cada linha aponta onde a correção foi feita. Os documentos foram corrigidos no lugar, com a
marca da correção no próprio texto, porque nenhum deles tinha sido publicado.

## Onde o documento precisou ser corrigido

### Antes do código, pelas revisões

| # | Documento | O que estava escrito | O que a revisão mostrou | Destino |
|---|---|---|---|---|
| 1 | ADR 003, ADR 006 | "Toda requisição HTTP do cliente passa por um único método"; guarda que recusa o que não for GET | Conferido no pacote `kubernetes` 36.0.3: o módulo de fluxo troca o método de requisição por websocket, e o cliente assíncrono usa outra biblioteca HTTP — não há ponto único. E GET não é "só lê o retrato": leitura de Secret, logs, proxy até o pod e início de exec são GET | Lista de permissão das seis listagens, casada pelo caminho inteiro como sai, com parâmetros só `limit`/`continue`; teste de caminho único; auditoria. ADR 006, PRD I1/I2/I7 |
| 2 | ADR 003 | Cliente oficial usado como vem | Os padrões dele contrariam o PRD: grava de volta no kubeconfig a credencial renovada (I5); não tem tempo limite; falha de rede chega como exceção da biblioteca HTTP, não como código; não refaz o plugin `exec` ao receber 401 | Cinco obrigações na Decisão do ADR 003 (sem gravar, tempos, sem nova tentativa nem redirecionamento, recarga no 401, sem depuração) |
| 3 | PRD P18 | O aviso de credencial recusada "sai sozinho sem reiniciar" | Impossível com credencial fixa: nada é relido. Só a credencial de plugin pode ser renovada em execução | P18 dividido em dois casos |
| 4 | PRD P17 | 10 s até o aviso | Sem dizer de quando; e derrubar o nó do kind só exercita conexão recusada, nunca tempo esgotado | Contado da tentativa; contexto de laboratório com endereço que não responde (ADR 007) |
| 5 | PRD P10, P19 | "Um de quatro estados" de endpoint; service sem seletor = "não se aplica" | P19 e I3 criam um quinto ("desconhecido"); service sem seletor pode ter endereços publicados à mão | Cinco estados; "não se aplica" só sem slice. ADR 005 |
| 6 | PRD P11 | Os 200 mais recentes | A listagem da API não vem ordenada por tempo; eventos emitidos pela API nova podem não ter `count` nem `lastTimestamp` | Ordenar tudo, depois cortar; regra de fallback do horário; ADR 009 |
| 7 | PRD P21–P26, ADR 002, ADR 010 | Escuta local, checagem de destino, escape | Revisão de segurança: controles descritos pelo efeito, não pela regra — ciclo de vida da chave, `localhost` resolvido para outro endereço local, página em outra porta da própria máquina tratada como mesmo site, depurador do Werkzeug por fora das checagens do Flask, condições do escape automático, política de conteúdo | Chave por subida que vira cookie; escuta e endereço impresso em `127.0.0.1` literal; recusa por origem; P26 com os cinco cabeçalhos; P27 (ambiente não liga depuração); I8 (objeto reduzido ao que a tela mostra); condições de uso no ADR 010. Decisões do usuário: cookie depois da primeira visita, a aplicação só imprime o endereço, alvo Windows e Linux |

### Na implementação e na execução contra o cluster

| # | Documento | O que estava escrito | O que a execução mostrou | Destino |
|---|---|---|---|---|
| 8 | PRD P22/P23, design D6 | Checar a origem antes de tudo; primeira visita responde 303 para o endereço sem a chave | No Chrome real, a navegação aberta a partir de outra aplicação chega com `Sec-Fetch-Site: cross-site` e foi **recusada**. E, mesmo aceita, o 303 herda a marca de outro site: o navegador não mandaria o cookie `SameSite=Strict` na página seguinte, e a tela nunca abriria | A chave válida no endereço é conferida antes da origem (é ela a prova); a resposta é uma página mínima com `meta refresh` para `/` (destino fixo, para não virar redirecionamento aberto). Teste com `cross-site` |
| 9 | ADR 010, design D5 | "O script insere texto vindo do servidor só como texto" | A atualização troca o fragmento dos painéis, que é marcação — gerada pelos modelos com escape | ADR 010: só entra como marcação o que veio pronto dos modelos; texto avulso, só como texto |
| 10 | PRD P7, spec | Último término com motivo e código | A mensagem de término (o texto que o próprio container deixa ao sair) é a informação mais direta sobre o porquê, e é também o texto hostil que P24 cita | P7 e spec incluem a mensagem; o cenário hostil do laboratório escreve nela |
| 11 | PRD P6 (código da tela) | "Aceita um nome digitado" | A coleta de evidência travou: digitar o namespace e apertar Enter não enviava. O HTML só envia por Enter se o formulário tiver botão de envio ou um único campo; o da tela tinha dois campos e o botão era "atualizar agora" (sem envio) | Botão "abrir" ao lado do campo; teste |
| 12 | ADR 009 (premissa) | Eventos do agendador lidos pela `core/v1` "podem vir sem `lastTimestamp` e `count`" | No kind 1.32, o evento do agendador vem **com** os dois. O que vem sem é o evento criado pela API `events.k8s.io/v1` — confirmado criando um: `count` e `lastTimestamp` nulos, `series` e `eventTime` preenchidos | Premissa estreitada; a regra continua necessária; amostra real em `tests/amostras/` |
| 13 | ADR 009 (premissa) | A `core/v1` é o grupo mais provável de estar liberado | Medido: o papel `view` concede `events` na `core/v1` e **não** concede `events.events.k8s.io` | Confirma a escolha |
| 14 | PRD P3 (código de contexto) | Delegar ao carregador do cliente | O carregador aceita **em silêncio** um contexto que aponta para usuário inexistente (sobe sem credencial), e as mensagens de erro dele trazem o caminho do kubeconfig (P25) | Checagem própria de contexto, cluster, usuário e plugin; mensagens da aplicação |
| 15 | ADR 007 (laboratório) | Token de 10 min vence em 10 min | O apiserver aceitou o token 16 s depois do vencimento e recusou 62 s depois: há tolerância de relógio de cerca de um minuto. A primeira coleta capturou a tela ainda com dados | A coleta espera o vencimento mais 75 s |
| 16 | Motivo de falha do pod | — | Pod `Failed` de Job mostrava "Failed", genérico, porque a fase vinha antes do término do container (`Error`, código 1) | Motivo do pod, depois o dos containers, e a fase só se não houver nada melhor |

## O que o agente entendeu diferente do que foi escrito

- **"Ajustar o endpoint de saúde do fake-shop".** O pedido veio assim, sem detalhe. O agente leu
  como remover a readiness no laboratório, por kustomize, deixando o manifest da skill intacto, e
  marcou a leitura como premissa no ADR 008. Na revisão das premissas ela foi mantida, contra
  três leituras descartadas que agora estão no próprio ADR: editar o manifest da execução 04,
  mudar a skill, implementar um endpoint de saúde no fake-shop.
- **Afirmar o que não conferiu.** O ADR 006 nasceu dizendo que o cliente tinha um ponto único de
  saída, a partir de uma leitura rápida do `rest.py`. A revisão leu o pacote inteiro e achou os
  caminhos paralelos. (#1)
- **"Só lê" como "só GET".** A primeira guarda recusava escrita e deixava passar leitura de Secret
  e de log, contra o próprio I7 do PRD escrito na mesma sessão. (#1)
- **Hipótese apresentada como fato.** O ADR 004 descartava watch porque "o contexto restrito não
  teria o verbo". O papel `view` do Kubernetes tem; a decisão se sustenta pela complexidade, e o
  texto foi corrigido para isso.
- **Confiar no carregador e no HTML.** O agente supôs que o carregador do kubeconfig recusaria
  usuário inexistente (#14) e que Enter envia qualquer formulário (#11); só a execução real mostrou.
- **Testes que confirmavam o desenho, não o navegador.** O teste da primeira visita passava com o
  303, porque o cliente de teste do Flask não aplica as regras de cookie do navegador. Foi o Chrome
  real que recusou. (#8)

## Justificativa estendida das decisões abertas

O enunciado pede, para cada decisão aberta, o caminho escolhido contra ao menos dois descartados,
com o que se ganha e o que se perde. O raciocínio de antes do código está nos ADRs; aqui vai o que
a implementação e a evidência acrescentaram.

### Linguagem e stack — Python, Flask, HTML gerado no servidor (ADR 001, 002, 010)

| Caminho | Ganha | Perde |
|---|---|---|
| **Python + Flask + HTML no servidor** (escolhido) | Mesma linguagem das ferramentas dos Tickets 01 e 03, que o mesmo time de infraestrutura mantém; escape automático nos modelos; uma checagem antes de toda rota; nenhuma cadeia de build de frontend | Precisa de um ambiente Python na máquina de quem opera; o servidor embutido só serve para uma pessoa; as condições do escape são disciplina que os testes seguram |
| Go + client-go, binário único | Nada a instalar; o cliente de referência do Kubernetes | Segunda linguagem para o time; fica a um passo de ferramentas que já existem (k9s), e o motivo de escrever uma enfraquece |
| TypeScript/Node com frontend separado | Uma linguagem no servidor e no navegador; interatividade | Terceira linguagem e uma cadeia de build (pacotes, empacotador) que o time não mantém hoje |
| Python com interface de terminal | Fica no terminal; sem superfície web | Quatro painéis com busca e avisos por painel ficam apertados; evidência mais pobre |

O medo com Python era desempenho: a tela completa de um namespace com 300 pods, 100 deployments,
100 services e 250 eventos saiu em 0,54 s (limite de 5 s), com a busca em 2,1 ms por tecla. O custo
real da escolha web apareceu em segurança, não em desempenho: sete camadas (P21–P27) e dois
defeitos que só o navegador real mostrou (#8, #11).

### Como falar com a API — cliente oficial de Python (ADR 003)

| Caminho | Ganha | Perde |
|---|---|---|
| **Cliente oficial** (escolhido) | Autenticação igual à do `kubectl` (certificado, token, plugin); erro de autorização como código, por tipo de objeto — na auditoria, o contexto restrito aparece com 403 só em `namespaces`, `deployments` e `endpointslices`, e 200 no resto, e a tela mostra exatamente isso | Não vem seguro para este uso: foram precisas cinco obrigações (#2) e uma guarda que depende de detalhe interno da série 36.x |
| `kubectl` como subprocesso | Herda autenticação e a renovação da credencial no 401, que o cliente não faz | Seis processos a cada 10 s por aba; distinguir 403 de um tipo, 401 e sem resposta exigiria ler texto de erro, que muda entre versões |
| HTTP direto | Sem dependência; só GET por construção | Reimplementar kubeconfig, certificado do cluster, certificado de cliente e plugins — a parte em que erro vira falha de segurança |

O que a implementação acrescentou: o custo de tornar o cliente seguro foi maior do que o ADR
previa, e o ganho que decidiu (o 403 por tipo) se confirmou na evidência.

### Como manter a tela atualizada — consulta periódica do namespace selecionado (ADR 004)

| Caminho | Ganha | Perde |
|---|---|---|
| **Consulta a cada 10 s, só com a aba visível, mais botão** (escolhido) | Um mecanismo só, que só exige `list`; carga proporcional ao que alguém está olhando; sem estado no servidor — quem dispara é a aba | Atraso de até um intervalo; listagem repetida mesmo sem mudança |
| Watch | Atraso quase nulo, sem listagem repetida | Reconexão, versão de recurso expirada e estado local por tipo de objeto; exige o verbo `watch` |
| Watch com volta para consulta quando negado | O melhor atraso onde há permissão | Dois caminhos de atualização para testar |
| Só sob demanda | Carga zero sem ação | A tela envelhece sem ninguém perceber; não atende P15 |

Medido: uma mudança feita no terminal apareceu sozinha em 9,6 s (limite de 15 s). Custo no
apiserver: cinco listagens por ciclo, com a lista de namespaces só ao abrir a página — na sessão de evidência, 72 ciclos em `orion-stg` e 11 listagens de namespaces, a maior parte com a
aba aberta durante a espera do vencimento do token. No Chrome com a janela fora de foco a aba ficou oculta e **nenhuma** consulta
automática foi feita, como P16 pede.

### Por onde ler os endereços de um Service — EndpointSlice (ADR 005)

O enunciado chama essa escolha de decisão com consequência de durabilidade.

| Caminho | Ganha | Perde |
|---|---|---|
| **EndpointSlice** (escolhido) | API que o Kubernetes mantém; prontidão e encerramento publicados pelo controlador; cobre dual-stack | Um Service pode ter várias fatias: a aplicação agrega e **deduplica** o endereço que aparece em fatias IPv4 e IPv6 (achado na implementação); outro grupo de API, que um papel escrito à mão pode não conceder |
| Endpoints | Forma mais conhecida, um objeto por Service | A caminho da aposentadoria (aviso a partir do 1.33); trunca em 1000 endereços |
| Dedução pelo seletor do Service sobre os pods | Nenhuma listagem a mais | Refaz o que o controlador já decide (prontidão publicada, pods em encerramento, portas nomeadas); não enxerga endereços publicados à mão |

Medido: no contexto restrito, sem permissão para as fatias, o painel de services continua lido
e o endpoint aparece como "desconhecido (sem permissão)" em vez de "sem endpoint"
(`evidencia/10-*`) — a distinção entre "não sei" e "não tem" que P19 pede.

### Quanto entra na primeira fatia (PRD-0001 §6)

| Caminho | Ganha | Perde |
|---|---|---|
| **Os quatro painéis do enunciado + namespaces + busca + os três cenários de falha + segurança da tela** (escolhido) | Atende o mínimo do enunciado e o "normal, não exceção" das falhas; cada item tem critério verificável e evidência | Deixa de fora o que o operador ainda vai buscar no terminal (logs, describe) |
| Fatia maior, com logs, describe e YAML | Triagem mais completa sem sair da tela | Logs trazem dado sensível; cada adição é mais uma exceção na lista de permissão e mais uma permissão pedida à credencial |
| Fatia menor, só os painéis, falhas e segurança depois | Entrega mais rápida | O caso mais interessante do enunciado (permissão negada por tipo) ficaria para depois, e uma tela local sem as defesas expõe produção desde o primeiro dia |
| Todos os namespaces de uma vez | Visão do cluster inteiro | Exige permissão de cluster que o contexto restrito não tem, e multiplica a carga |

## Atrito com o ciclo de spec

- O validador do OpenSpec (1.2.0) exige `SHALL` ou `MUST` já na primeira linha do texto do
  requisito; cinco requisitos precisaram de uma frase normativa na abertura.
- A revisão das 22 premissas (subagente de revisão crítica, depois da primeira coleta de
  evidência) achou, além de texto desatualizado, cinco defeitos que a suíte não pegava, todos
  corrigidos com teste: o contexto restrito nunca guardava retrato anterior, porque um painel
  negado impedia a gravação, e a queda do cluster mostrava "nada pôde ser lido" em vez do retrato
  marcado (P17); falha de TLS chegava embrulhada em `MaxRetryError` e aparecia como "cluster sem
  resposta"; a atualização periódica relistava os namespaces sem uso (P16); a recarga do plugin
  redefinia o destino da guarda a partir do kubeconfig relido (P2); a busca nos eventos casava
  com o tipo do objeto. A evidência foi coletada de novo com o código corrigido.
- O teste com o cliente do Flask não reproduz as regras de cookie e de origem do navegador: o
  defeito #8 passou em toda a suíte. A evidência com navegador real é parte da validação, não
  enfeite.
