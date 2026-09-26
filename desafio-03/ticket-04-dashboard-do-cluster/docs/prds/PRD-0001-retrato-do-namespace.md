# PRD — Retrato do namespace na tela · Dashboard do cluster da Metacortex

**Feature:** aplicação que roda na máquina de quem opera, usa o kubeconfig que já está lá e
mostra, só lendo, o estado dos objetos de um namespace do cluster do contexto corrente — e
continua útil quando o ambiente não colabora.
**Data:** 2026-09-26
**Fonte:** brainstorm na sessão de 2026-09-26; corrigido após revisão crítica e revisão de
segurança na mesma sessão
**Restringido por:** ADR 002 (tela web só para a máquina local), ADR 004 (atualização por
consulta periódica), ADR 006 (garantia de só leitura) e ADR 009 (forma dos eventos)
**Escopo do documento:** comportamento e regra de negócio. Escolhas de implementação
(linguagem, framework, forma de falar com a API do Kubernetes, mecanismo de atualização da
tela, de qual objeto da API vêm os endereços de um Service e os eventos, como a garantia de só
leitura é imposta, tecnologia da interface) pertencem ao ADR/TRD.

---

## 1. Contexto

**Produto.** Um dashboard local do cluster: quem opera abre a aplicação na própria máquina e vê
o retrato de um namespace — pods, deployments, services e eventos — sem montar esse retrato na
cabeça a partir de vários comandos. Não substitui o terminal; encurta o começo de todo chamado.

**Estado atual.**
- Toda triagem começa com seis a dez comandos de terminal para montar o retrato de um
  namespace (enunciado).
- O kubeconfig da estação de trabalho de quem opera tem mais de um destino (dev, stg, prod), e
  o de prod usa um usuário de leitura restrita (`platform-ro`).
- Não existe hoje nenhuma tela que mostre esse retrato.
- Os clusters do parque têm centenas de objetos; rolar uma lista não resolve.

**Problema de negócio.** Os primeiros minutos de todo chamado vão em reconstruir o mesmo retrato,
à mão, a cada vez. Quem está de plantão com um contexto de leitura restrita tem ainda menos
visibilidade: um comando negado não diz o que os outros tipos de objeto mostrariam.

---

## 2. Atores

| Ator | Papel nesta feature |
|---|---|
| **Operador** | Sobe a aplicação na própria máquina com o contexto que quer olhar já corrente, abre a tela no navegador, escolhe o namespace e busca por nome |
| **Plantão** | Operador fora de hora, frequentemente com contexto de leitura restrita (`platform-ro`); precisa saber o que está vendo e o que não está |
| **Kubeconfig** | Arquivo (ou arquivos) da máquina de quem opera; define o contexto corrente, o cluster e a credencial. A aplicação lê, nunca altera |
| **Apiserver do cluster** | Única fonte do estado dos objetos. Pode não responder, recusar a credencial ou negar a leitura de um tipo de objeto enquanto permite os outros. Registra quem leu o quê, quando a auditoria está ligada |
| **Workloads do cluster** | Donos dos nomes de objetos, mensagens de evento e rótulos que aparecem na tela. O que eles escrevem é dado não confiável |
| **Outras páginas no navegador e outros usuários da máquina** | Não devem conseguir ler a tela nem fazê-la consultar o cluster |

---

## 3. Predicados verificáveis (Dado / Quando / Então)

### Contexto e subida

**P1 — A aplicação usa o contexto corrente e só ele**
- **Dado** um kubeconfig com vários contextos e um contexto corrente definido
- **Quando** a aplicação sobe
- **Então** ela passa a ler exclusivamente o cluster desse contexto, com a credencial e o
  namespace padrão dele; o kubeconfig é localizado como o `kubectl` o localiza (variável
  `KUBECONFIG`, inclusive com vários arquivos, ou o arquivo padrão do usuário); o cabeçalho da
  tela mostra, o tempo todo, o nome do contexto, o endereço do cluster e a marca "somente
  leitura"; não existe na tela nenhum controle para trocar de contexto ou de cluster

**P2 — Troca de contexto por fora não muda a aplicação em execução**
- **Dado** a aplicação rodando sobre o contexto A
- **Quando** o operador torna o contexto B corrente no kubeconfig, por fora
- **Então** a aplicação continua mostrando o cluster de A, e o cabeçalho continua dizendo A;
  para olhar B, o operador reinicia a aplicação
  *(o enunciado fixa o contexto "corrente na hora em que ela
  sobe"; seguir a troca em execução mudaria o destino sem o operador ver, o que é pior numa
  tela que pode estar olhando produção)*

**P3 — Sem contexto utilizável, a aplicação não sobe**
- **Dado** um kubeconfig ausente ou ilegível, sem contexto corrente, com o contexto corrente
  apontando para cluster ou usuário que não existem no arquivo, ou com um plugin de
  autenticação que não é encontrado na máquina
- **Quando** a aplicação é iniciada
- **Então** ela termina sem abrir a tela, com uma mensagem de uma linha que diz qual dos casos
  ocorreu e como resolver por fora (ex.: "defina o contexto corrente"), sem stack trace e com
  código de saída diferente de zero

**P4 — A aplicação se identifica ao cluster**
- **Dado** a aplicação consultando o cluster
- **Quando** o apiserver registra as requisições
- **Então** toda requisição da aplicação carrega uma identificação própria dela, distinta da
  do `kubectl`, para que quem audita o cluster separe o que a tela leu do que o operador fez no
  terminal com a mesma credencial

### O que a tela mostra

**P5 — Namespaces do cluster**
- **Dado** um contexto com permissão para listar namespaces
- **Quando** a tela abre
- **Então** a lista de namespaces do cluster aparece, em ordem alfabética, e o namespace
  selecionado de início é o namespace padrão do contexto (ou `default`, se o contexto não
  define um); o namespace selecionado e o termo de busca fazem parte do endereço da página, de
  modo que recarregar a página ou abrir outra aba mantém o que cada uma mostra; um namespace
  vindo do endereço passa pela mesma validação de nome de P6 antes de qualquer consulta

**P6 — Namespace sem permissão de listar namespaces**
- **Dado** um contexto que não pode listar namespaces (a listagem é de escopo de cluster, e um
  usuário de leitura restrita costuma não ter essa permissão)
- **Quando** a tela abre
- **Então** a tela diz que a lista de namespaces não está disponível para esta credencial,
  seleciona o namespace padrão do contexto e aceita um nome de namespace digitado pelo operador;
  um nome fora do formato de nome de namespace do Kubernetes (até 63 caracteres, minúsculas,
  dígitos e hífen, começando e terminando em letra ou dígito) é recusado com mensagem, sem
  consultar o cluster; os demais painéis funcionam normalmente no namespace escolhido
  *(sem esse caminho, o filtro por namespace morreria junto com
  uma única permissão de cluster)*

**P7 — Pods com estado, reinícios e último término**
- **Dado** um namespace selecionado
- **Quando** o painel de pods é exibido
- **Então** cada pod aparece com nome, estado, containers prontos sobre total (ex.: `0/1`),
  soma de reinícios dos containers e idade. O estado é, na primeira regra que se aplicar:
  "Encerrando", se o pod está marcado para remoção; o motivo do próprio pod, se a API o informa
  (ex.: `Evicted`); o motivo de espera ou de término do primeiro container que não está
  rodando (ex.: `CrashLoopBackOff`, `ImagePullBackOff`, `Error`); a fase do pod (`Running`,
  `Pending`, `Succeeded`, `Failed`). Sempre que um container tem reinícios, o motivo, o código
  e, quando houver, a mensagem de término do último término dele aparecem junto (ex.:
  `último término: OOMKilled, código 137`), mesmo que o pod esteja rodando agora
  *(mensagem de término acrescentada na implementação, 2026-09-26: é o texto que o próprio
  container deixa ao sair, e a informação mais direta sobre por que ele saiu)*

**P8 — Pod em falha e o motivo**
- **Dado** um pod **em falha**: fase `Failed` ou `Unknown`; ou algum container, inclusive de
  inicialização, esperando por motivo diferente de `ContainerCreating` e `PodInitializing`; ou
  algum container terminado com código diferente de zero; ou pod `Pending` que não pôde ser
  agendado
- **Quando** o painel de pods é exibido
- **Então** o pod aparece destacado como em falha e, junto dele, o motivo e a mensagem do
  estado atual (ex.: `CrashLoopBackOff — back-off 5m0s restarting failed container`); para o
  `Pending` não agendado, o motivo e a mensagem vêm da condição de agendamento
  *(a definição de "em falha" é esta lista; o enunciado pede "o
  motivo quando estão em falha" sem definir falha; um pod `Running` que não passa na verificação
  de prontidão fica fora de "em falha", mas aparece nos prontos e no endpoint "não pronto")*

**P9 — Deployments com prontos sobre desejados**
- **Dado** um namespace selecionado
- **Quando** o painel de deployments é exibido
- **Então** cada deployment aparece com nome, réplicas prontas sobre desejadas (ex.: `0/3`) e
  idade; quando a API não informa réplicas prontas, o valor é `0` — ausência do campo não é
  erro nem "desconhecido"; um deployment com prontas abaixo das desejadas aparece destacado,
  com o motivo da condição de disponibilidade quando ela é falsa
  (ex.: `MinimumReplicasUnavailable`)

**P10 — Services e se eles têm endpoint**
- **Dado** um namespace selecionado
- **Quando** o painel de services é exibido
- **Então** cada service aparece com nome, tipo, portas e um de cinco estados de endpoint:
  - **com endpoint** — ao menos um endereço pronto, com a contagem de endpoints prontos
    distintos (o mesmo pod publicado em mais de uma família de endereço conta uma vez);
    endereço sem indicação de prontidão conta como pronto, como a API define;
  - **endpoint não pronto** — há endereços, nenhum pronto;
  - **sem endpoint** — nenhum endereço: tanto quando a lista de endereços vem vazia quanto
    quando ela simplesmente não vem, ou quando não existe objeto de endereços para um service
    com seletor;
  - **não se aplica** — service do tipo `ExternalName`, ou service sem seletor que não tem
    nenhum objeto de endereços associado; um service sem seletor com endereços publicados à mão
    segue os estados acima;
  - **desconhecido** — os endereços não puderam ser lidos (permissão negada, cluster sem
    resposta, credencial recusada ou erro), com o motivo (P19)

  "Sem endpoint" aparece destacado

**P11 — Eventos recentes do namespace**
- **Dado** um namespace selecionado
- **Quando** o painel de eventos é exibido
- **Então** os eventos do namespace aparecem do mais recente para o mais antigo, cada um com
  tipo, motivo, objeto envolvido (tipo e nome), mensagem, contagem e há quanto tempo ocorreu
  pela última vez. O "quando ocorreu pela última vez" é, no primeiro campo presente: última
  ocorrência registrada; última ocorrência da série de repetições; instante do evento; criação
  do objeto evento. A contagem ausente vale 1, ou o número de repetições da série quando
  houver. Eventos `Warning` aparecem destacados. A tela ordena todos os eventos do namespace e
  só depois corta os 200 mais recentes, dizendo quantos ficaram de fora
  *(200 porque mais que isso numa tela de triagem é rolagem,
  que o enunciado diz não ser funcionalidade; o apiserver descarta eventos por idade, não por
  quantidade)*

**P12 — Busca por nome**
- **Dado** um namespace selecionado
- **Quando** o operador digita um trecho de nome
- **Então** os painéis de pods, deployments e services passam a mostrar só os objetos cujo nome
  contém o trecho, sem diferenciar maiúsculas de minúsculas, e o painel de eventos só os eventos
  cujo objeto envolvido contém o trecho; cada painel diz quantos objetos a busca escondeu; a
  busca não dispara nova consulta ao cluster; o termo e a posição de rolagem se mantêm a cada
  atualização da tela
  *(a busca filtra o retrato já carregado; o enunciado pede
  busca por nome, não busca no cluster inteiro; consequência: nos eventos, a busca alcança só os
  200 carregados (P11), e casa com o nome do objeto envolvido, não com o tipo dele)*

**P13 — Pronto não é saudável**
- **Dado** um pod cujo container não declara verificação de prontidão (caso do fake-shop, que o
  enunciado descreve sem endpoint de saúde)
- **Quando** o pod é exibido como pronto
- **Então** a tela marca esse container como "pronto sem verificação: o processo subiu",
  distinto de pronto com verificação; em nenhum lugar a tela usa "saudável" ou equivalente
  para um objeto — ela mostra o que a API afirma, não uma conclusão sobre a aplicação

**P14 — Retrato de um namespace grande**
- **Dado** um namespace com 300 pods, 100 deployments, 100 services e 200 eventos
- **Quando** o operador seleciona o namespace
- **Então** a tela completa aparece em até 5 s e a busca atualiza os painéis em até 1 s por
  tecla
  *("centenas de objetos" do enunciado; 5 s porque acima disso
  o operador volta para o terminal, que é o que a ferramenta existe para evitar)*

### Atualização

**P15 — A tela se atualiza sozinha e diz de quando é o retrato**
- **Dado** a aplicação aberta num namespace, com a aba visível
- **Quando** um objeto do namespace muda no cluster (um pod reinicia, um deployment perde
  réplicas)
- **Então** a mudança aparece na tela em até 15 s sem ação do operador; a tela mostra o
  horário do último retrato; um controle "atualizar agora" traz o retrato na hora
  *(15 s porque a triagem acompanha o efeito de uma ação feita
  no terminal, e esperar mais que isso faz o operador desconfiar da tela; o pior caso é o
  intervalo de 10 s mais a duração de um ciclo, que o tempo limite de P17 mantém abaixo de 5 s)*

**P16 — Só o que está na tela é consultado**
- **Dado** a aplicação aberta num namespace
- **Quando** a tela se atualiza
- **Então** as consultas automáticas são só as listagens dos tipos de objeto dos painéis,
  naquele namespace; a lista de namespaces, que só alimenta o seletor, é consultada ao abrir a
  página ou trocar de namespace; trocar de namespace para as consultas do anterior; com a aba
  oculta, as consultas automáticas param, e voltam com um retrato novo quando ela fica visível
  *(a ferramenta fala com produção, e a carga que ela põe no apiserver precisa ser proporcional
  ao que alguém está olhando; relistar os namespaces a cada ciclo seria uma listagem de cluster
  sem uso e, no contexto restrito, uma recusa a cada 10 s)*

### Quando o ambiente não colabora

**P17 — Cluster que não responde**
- **Dado** o contexto corrente apontando para um cluster que não responde — conexão recusada
  (cluster desligado) ou endereço que não responde (rede fora, endereço errado)
- **Quando** a tela abre, se atualiza ou o operador pede "atualizar agora"
- **Então** em até 10 s contados do início daquela tentativa, a tela mostra um aviso que diz
  que o cluster daquele contexto não respondeu e desde quando; se já havia um retrato, ele
  continua visível e marcado com a idade ("retrato de há 2 min — cluster sem resposta"); se não
  havia, os painéis dizem que nada pôde ser lido; a aplicação continua tentando e remove o aviso
  sozinha quando o cluster volta
  *(10 s porque o plantão precisa saber rápido que o problema é
  o acesso e não o workload; contado da tentativa, porque entre a queda e a próxima tentativa
  automática passa até um intervalo de atualização; manter o retrato velho marcado porque
  apagá-lo tira informação e mostrá-lo sem marca engana)*

**P18 — Credencial recusada ou expirada**
- **Dado** um contexto cuja credencial o cluster recusa (expirada, revogada, inválida)
- **Quando** a tela abre ou se atualiza
- **Então** a tela mostra um aviso que diz que a credencial do contexto foi recusada, e nenhum
  painel mostra lista vazia como se o namespace estivesse vazio. O que o aviso pede depende de
  como o contexto autentica:
  - **credencial obtida por plugin de autenticação** (o kubeconfig executa um programa que
    entrega a credencial): a aplicação pede uma credencial nova ao plugin depois de uma recusa,
    no máximo uma vez por atualização da tela (alguns plugins abrem o navegador para login, e
    um cluster que recusa sempre não pode disparar isso a cada ciclo), e o aviso sai sozinho
    quando o plugin entrega uma credencial que o cluster aceita, sem reiniciar;
  - **credencial fixa no kubeconfig** (certificado ou token gravado): o aviso diz para renovar a
    credencial por fora e reiniciar a aplicação

**P19 — Permissão negada para um tipo de objeto**
- **Dado** um contexto que pode ler alguns tipos de objeto do namespace e não outros (caso do
  `platform-ro`)
- **Quando** a tela é exibida
- **Então** cada painel negado mostra "sem permissão para listar <tipo> em <namespace>", e os
  demais painéis mostram seus dados normalmente; se a negação for só da leitura dos endereços
  dos services, o estado de endpoint de cada service aparece como "desconhecido (sem
  permissão)", nunca como "sem endpoint"

**P20 — Nenhum erro chega ao operador como stack trace**
- **Dado** qualquer falha na leitura do cluster ou defeito da própria aplicação
- **Quando** ela ocorre
- **Então** a tela mostra uma mensagem legível no painel ou no cabeçalho afetado, o restante da
  tela continua utilizável, e nem a tela nem o console de quem subiu a aplicação mostram stack
  trace; um defeito não previsto aparece como "erro interno ao ler <tipo>" com o tipo do erro

### Segurança da tela local

**P21 — Só a própria máquina alcança a tela**
- **Dado** a aplicação rodando
- **Quando** outra máquina da rede tenta abrir a tela
- **Então** a conexão é recusada: a aplicação escuta só no endereço literal `127.0.0.1`, e o
  endereço da tela que ela imprime usa esse mesmo literal, nunca `localhost` (que o navegador
  pode resolver para outro endereço local onde outro usuário esteja escutando); se a porta
  estiver ocupada, a aplicação não sobe (P3) em vez de escolher outra em silêncio
  *(a tela mostra produção com a credencial de quem opera e não
  tem autenticação de usuário)*

**P22 — Só quem subiu a aplicação abre a tela**
- **Dado** a aplicação subindo
- **Quando** ela gera a chave de acesso e alguém tenta usar a tela
- **Então**:
  - a chave é nova a cada subida, tem ao menos 128 bits de um gerador criptográfico, nunca é
    gravada em disco nem aceita por argumento ou variável de ambiente;
  - a chave aparece uma única vez, no endereço da tela impresso no console na subida; a
    aplicação não abre o navegador sozinha (o que poria a chave na linha de comando de outro
    processo, legível por outros usuários em alguns sistemas) e não escreve a chave em nenhuma
    outra linha de console ou registro, inclusive o registro de requisições;
  - a primeira visita com a chave no endereço recebe a chave como cookie restrito à aplicação
    (inacessível a script, enviado só em navegação do próprio site, sem domínio, com a porta no
    nome) e é redirecionada para o endereço sem a chave; daí em diante a chave viaja só no
    cookie. A primeira visita é aceita venha de onde vier (um link clicado em outra aplicação
    chega marcado como de outro site): a chave válida é a prova; e o redirecionamento parte de
    uma página da própria aplicação, porque um redirecionamento direto herdaria a marca de outro
    site e o navegador não enviaria o cookie *(corrigido na implementação, 2026-09-26: a
    primeira versão recusava a primeira visita aberta a partir de outra aplicação)*;
  - toda requisição — páginas, dados do script, arquivos estáticos e respostas de "não
    encontrado" — sem a chave válida, com a chave de uma subida anterior ou com chave vazia é
    recusada com resposta fixa, sem nenhum dado do cluster e sem consultar o cluster; a
    comparação da chave não varia de tempo conforme o quanto ela acerta
  *(decidido em 2026-09-26: cookie depois da primeira visita, e a aplicação só imprime o
  endereço)*

**P23 — Requisição de outro destino ou de outra origem é recusada**
- **Dado** a aplicação rodando e o navegador de quem opera aberto em outras páginas
- **Quando** chega uma requisição:
  - cujo destino declarado não é exatamente `127.0.0.1:<porta da aplicação>` (sem destino, com
    outro nome, `localhost` com ou sem porta, outro endereço de loopback, nome com ponto final
    ou subdomínio de `localhost`) — como acontece quando um nome de outro domínio é apontado
    para a própria máquina;
  - que o navegador marca como vinda de outro site ou de outra origem (inclusive de outra porta
    da própria máquina, que o navegador considera o mesmo site e para a qual enviaria o cookie),
    exceto a primeira visita com a chave válida no endereço (P22)
- **Então** a requisição é recusada sem consultar o cluster; cabeçalhos que dizem "o destino
  original era outro" são ignorados, e vale o destino declarado pelo navegador; nenhuma resposta
  autoriza leitura por página de outra origem; a regra vale para toda rota

**P24 — Texto vindo do cluster aparece como texto**
- **Dado** um objeto cujo nome, rótulo, mensagem de evento ou mensagem de término de container
  (texto escrito pelo próprio container) contém marcação de página (ex.: `<script>…</script>`,
  `<img src=x onerror=…>`, `" onmouseover=…`), quebra de linha, sequência de controle de
  terminal ou caractere que inverte a direção do texto
- **Quando** ele é exibido na tela ou chega ao console da aplicação
- **Então** o texto aparece literal, com os caracteres de controle e de direção tornados
  visíveis, nenhum código dele é executado, o layout dos painéis não se altera (texto longo
  quebra dentro da célula) e o terminal de quem subiu a aplicação não é afetado. O que vai ao
  console é só: a linha de subida, os avisos de falha e as mensagens de P3; todo texto externo
  que entra numa dessas linhas (do cluster, do kubeconfig ou da requisição, como o termo de
  busca no registro de requisições) é neutralizado antes

**P25 — Credencial não chega à tela nem ao console**
- **Dado** um contexto autenticado por certificado, chave ou token, inclusive o entregue por
  plugin de autenticação
- **Quando** qualquer página, resposta (inclusive recusa, "não encontrado" e erro interno),
  saída padrão, saída de erro ou registro da aplicação é gerado
- **Então** nenhum deles contém o certificado, a chave, o token, o cabeçalho de autenticação
  nem o caminho desses arquivos ou do kubeconfig

**P26 — Dado de produção não fica no navegador nem roda código alheio**
- **Dado** a tela aberta
- **Quando** o navegador recebe qualquer resposta da aplicação, inclusive erro e arquivo
  estático
- **Então** a resposta traz, sempre: proibição de guardar em cache (`Cache-Control: no-store`);
  proibição de enviar o endereço a outros sites (`Referrer-Policy: no-referrer`); proibição de
  ser exibida dentro de outra página (`X-Frame-Options: DENY`); proibição de o navegador
  adivinhar o tipo do conteúdo (`X-Content-Type-Options: nosniff`); e uma política de conteúdo
  que só permite script, estilo, imagem e conexão da própria aplicação, nenhum script embutido
  na página, nenhum formulário para outro destino e nenhuma exibição dentro de outra página
  (`Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self';
  img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none';
  frame-ancestors 'none'`)

**P27 — Ambiente não liga depuração nem muda o endereço**
- **Dado** a máquina de quem opera com variáveis de ambiente que, no framework ou no cliente da
  API, ligam modo de depuração ou mudam o endereço de escuta
- **Quando** a aplicação sobe
- **Então** ela continua escutando só em `127.0.0.1`, nenhum depurador interativo fica
  disponível (um erro interno responde com a mensagem de P20, não com página de depuração), e
  nada de requisição ou resposta do cluster é escrito no console

**P28 — Contexto sem verificação do certificado do cluster é avisado**
- **Dado** um contexto configurado para não verificar o certificado do cluster
- **Quando** a tela é exibida
- **Então** o cabeçalho mostra, o tempo todo, que a identidade do cluster não está sendo
  verificada

---

## 4. Invariantes

- **I1 — Só lê, e só o que a tela mostra.** A aplicação não cria, altera, apaga, escala nem
  reinicia nenhum objeto do cluster, e não faz nenhuma requisição ao apiserver que não seja a
  listagem de um dos tipos de objeto da tela (namespaces, pods, deployments, services,
  endereços dos services, eventos). Isso exclui também leituras que não alteram nada mas vão
  além do retrato: logs, execução ou conexão em container, acesso à aplicação dentro do pod
  por intermédio do apiserver, e perguntar ao apiserver o que a credencial pode fazer. Permissão
  se descobre tentando listar e tratando a negação.
- **I2 — A garantia de só leitura é provada no projeto.** Ela não depende de quem lê o código
  confiar na intenção: há teste, que roda sem cluster, que tenta escrever e tenta ler o que não
  é da tela e prova a recusa antes de a requisição sair da máquina; e há verificação de que
  nenhuma requisição ao cluster tem outro caminho para sair.
- **I3 — "Não sei" nunca vira "não tem".** Um tipo de objeto que não pôde ser lido (negado,
  sem resposta, credencial recusada, erro) aparece como não lido, com o motivo; nunca como lista
  vazia, "sem endpoint", `0/0` ou ausência silenciosa do painel.
- **I4 — O destino é sempre visível.** Em toda tela, o contexto, o endereço do cluster e o
  namespace que estão sendo mostrados aparecem sem ação do operador.
- **I5 — O kubeconfig não é alterado.** A aplicação lê o kubeconfig e não o escreve — nem para
  guardar preferência, nem para gravar credencial renovada.
- **I6 — Dado do cluster é não confiável.** Todo texto vindo do cluster é exibido como dado,
  nunca interpretado como marcação ou comando.
- **I7 — Tipos de objeto sensíveis não são lidos.** A aplicação não lê Secrets nem ConfigMaps,
  nem para contar (caso particular de I1, explícito por ser o de maior dano).
- **I8 — Só o que a tela mostra fica no processo.** As listagens trazem mais do que a tela
  mostra — a especificação completa do pod, com variáveis de ambiente que podem ter valor
  sensível escrito no manifesto, e a anotação com o manifesto aplicado. Logo depois de cada
  listagem, cada objeto é reduzido aos campos que a tela exibe; nenhum objeto da API nem corpo
  de resposta é registrado, exibido ou incluído em mensagem de erro.

---

## 5. Restrições (de negócio / comportamento)

- A aplicação roda na máquina de quem opera, contra o kubeconfig dela, sobre o contexto
  corrente na hora em que sobe (enunciado).
- Multicluster não está no escopo: nada de seletor de cluster, nada de trocar de destino sem
  sair da aplicação (enunciado).
- Quem mantém a aplicação é um time de infraestrutura (enunciado); a escolha de stack é ADR.
- A validação é contra um cluster real, acessível pelo kubeconfig, com workload de verdade: o
  fake-shop e o kube-news, cada um no seu namespace, com manifests gerados pela skill de
  manifests (enunciado; escolha dos dois projetos decidida no brainstorm de 2026-09-26).
- A aplicação mostra o que a API do Kubernetes devolve. Ela não consulta a aplicação dentro do
  pod, não mede CPU nem memória e não infere saúde além do que a API afirma (P13).
- Alvo: a máquina de quem opera é Windows ou Linux (decidido em 2026-09-26); a evidência sai
  da máquina Windows de desenvolvimento, e os riscos específicos de Linux (processos de outros
  usuários, modo de depuração) são cobertos por requisito e teste, não por execução em Linux.
- Premissas de confiança, fora do que a aplicação consegue defender:
  - **processo do mesmo usuário** na máquina de quem opera já lê o kubeconfig e a credencial;
    nenhuma camada da tela muda isso;
  - **extensão de navegador** com permissão sobre todas as páginas lê a tela e o endereço; é
    risco residual declarado — a tela entrega ao navegador dado de produção que a extensão não
    teria de outro modo;
  - **o kubeconfig** é confiável: um plugin de autenticação nele executa um programa, como no
    `kubectl`;
  - **outro servidor em outra porta da própria máquina**, visitado pelo operador, recebe o
    cookie da chave (o navegador não isola cookie por porta); P23 impede que esse servidor use
    a tela, não que ele veja o cookie.

---

## 6. Fora do escopo (com justificativa)

- **Seletor de contexto ou de cluster** — corte explícito do enunciado; quem quer outro cluster
  troca o contexto por fora e reinicia a aplicação (P2).
- **Qualquer ação sobre o cluster** (reiniciar pod, escalar, apagar, aplicar) — contraria I1; a
  aplicação fala com produção e o invariante não se negocia.
- **Logs de container, `describe` e YAML completo do objeto** — ficam para depois da primeira
  fatia: o enunciado pede o retrato, e o terminal continua servindo para aprofundar um objeto
  específico. Logs também podem conter dado sensível, o que pede decisão própria; hoje são
  excluídos por I1.
- **StatefulSet, DaemonSet, Job, CronJob, Ingress, PVC e nós** — fora da primeira fatia: o
  mínimo do enunciado são pods, deployments, services e eventos. O banco do fake-shop roda em
  StatefulSet e aparece pelos pods dele.
- **Todos os namespaces de uma vez** — a tela mostra um namespace por vez, como os eventos "do
  namespace selecionado" do enunciado; listar pods de todos os namespaces exige permissão de
  cluster que o usuário restrito não tem e multiplica a carga no apiserver.
- **CPU, memória e métricas** — dependem de um componente de métricas no cluster que não é
  garantido, e a pergunta do enunciado é sobre o estado dos objetos.
- **Secrets e ConfigMaps** — ver I7: não fazem parte do retrato pedido, e ler Secret exigiria
  uma permissão que nenhum contexto de leitura deveria precisar para usar esta tela.
- **Verificar a saúde da aplicação por fora da API** (chamar o endpoint do pod) — exigiria
  alcançar a rede dos pods e mudaria a natureza da ferramenta; P13 cobre o limite do que se pode
  afirmar.
- **Acesso por outras pessoas, contas de usuário e servir para a rede** — a aplicação é de
  quem opera, na própria máquina, com a própria credencial (P21, P22); compartilhar a tela é
  outro produto.
- **Histórico, persistência e alertas** — a tela é o retrato do momento; guardar histórico ou
  avisar sozinha é outra feature.
- **Ambiente de laboratório** (cluster local, workloads, usuário de leitura restrita, credencial
  expirada de propósito, auditoria do apiserver) — é infraestrutura de validação, não
  comportamento da aplicação.

---

## 7. Critérios de aceite (observáveis)

Verificados em 2026-09-26 contra o kind do laboratório (Kubernetes 1.32.2) e pela suíte de
testes; a tabela critério a critério, com os números medidos, está em `../../evidencia/README.md`.
A recarga da credencial de plugin (P18) e o aviso de certificado não verificado (P28) são
provados só em teste.

Os critérios com "auditoria" são conferidos no registro de auditoria do apiserver do
laboratório. Na sessão de evidência a aplicação roda com contas de laboratório exclusivas
dela (uma com leitura completa, outra restrita), e o filtro é por essas contas — não pela identificação da aplicação (P4), porque uma
requisição que escapasse por outro caminho levaria outra identificação e sumiria do filtro.

**Retrato**
- [x] Com o contexto do laboratório corrente, a tela mostra namespaces, pods, deployments,
      services com estado de endpoint e eventos dos namespaces do fake-shop e do kube-news
      (P5, P7, P9, P10, P11), com contexto, cluster e "somente leitura" no cabeçalho (P1, I4).
- [x] Um pod forçado a falhar (imagem inexistente, e processo que termina) aparece destacado com
      motivo; um pod que reiniciou e voltou a rodar mostra o último término; um pod que não pode
      ser agendado mostra o motivo da condição de agendamento; um pod em remoção aparece como
      "Encerrando" (P7, P8).
- [x] Um deployment com réplicas indisponíveis aparece com prontas/desejadas e motivo (P9).
- [x] Services nos cinco estados: com endpoint, endpoint não pronto (readiness que falha), sem
      endpoint (seletor sem pod), não se aplica (`ExternalName`) e desconhecido (P10, P19).
- [x] Namespace com mais de 200 eventos: 200 mais recentes, na ordem certa, e aviso de quantos
      ficaram de fora; um evento sem última ocorrência registrada (emitido pela API nova de
      eventos) aparece com horário e contagem pela regra de P11.
- [x] O container sem verificação de prontidão aparece marcado como "pronto sem verificação"
      (P13).
- [x] Filtro por namespace e busca por nome reduzem os painéis como em P12, e a busca sobrevive
      a uma atualização automática.
- [x] Um namespace povoado no tamanho de P14 abre dentro do limite de P14.
- [x] Uma mudança feita no terminal aparece na tela dentro do limite de P15.

**Contexto e subida**
- [x] Trocar o contexto corrente por fora com a aplicação aberta não muda o que ela mostra (P2).
- [x] Kubeconfig ausente, sem contexto corrente e com contexto apontando para usuário
      inexistente: a aplicação não sobe, mensagem de uma linha, código diferente de zero (P3).

**Ambiente que não colabora**
- [x] Cluster desligado (conexão recusada) e contexto apontando para endereço que não responde:
      aviso em até 10 s da tentativa, retrato anterior marcado com a idade, e volta sozinha
      quando o cluster sobe (P17).
- [x] Credencial fixa expirada: aviso de credencial recusada pedindo renovação e reinício,
      nenhum painel vazio como se o namespace estivesse vazio (P18, I3).
- [x] Contexto de leitura restrita, com namespaces negados e ao menos um tipo de objeto negado:
      painel negado com a mensagem de P19, demais painéis com dados, namespace digitado aceito e
      nome inválido recusado sem consulta (P6, P19, I3).
- [x] Contexto que pode ler services mas não os endereços deles: estado "desconhecido (sem
      permissão)" em cada service (P10, P19).
- [x] Nenhum dos cenários acima mostra stack trace na tela ou no console (P20).

**Segurança**
- [x] Com as variáveis de ambiente de depuração e de endereço do framework definidas (ADR 010),
      a lista de sockets em escuta mostra só `127.0.0.1:<porta>`; um erro interno provocado
      responde sem página de depuração; o console não mostra cabeçalho de autenticação
      (P21, P27).
- [x] O endereço impresso na subida usa `127.0.0.1`, e é a única linha de console com a chave;
      depois de várias requisições, a chave não aparece em nenhuma outra linha (P21, P22).
- [x] Recusadas, sem dado do cluster e sem consulta na auditoria: requisição sem chave, com
      chave errada, com a chave da subida anterior, com chave vazia, e cada uma dessas em
      arquivo estático e em rota inexistente (P22).
- [x] Primeira visita com a chave: resposta define o cookie com as restrições de P22 e redireciona
      para o endereço sem a chave (P22).
- [x] Recusadas, sem consulta na auditoria: destino declarado `evil.example:<porta>`,
      `localhost:<porta>`, `localhost` sem porta, `127.0.0.1:<outra porta>`, `127.0.0.2:<porta>`,
      `localhost.:<porta>`, `foo.localhost:<porta>`, sem destino; requisição marcada como de
      outro site ou de outra origem, inclusive de outra porta da própria máquina; e o cabeçalho
      de destino original com outro valor é ignorado (P23).
- [x] Marcação hostil (inclusive em contexto de atributo), sequência de controle de terminal e
      caractere de inversão de direção no nome de um objeto, na mensagem de um evento e na
      mensagem de término de um container: literais e visíveis na tela, sem execução; e uma
      sequência de controle posta no caminho de uma requisição e num nome de evento chega
      neutralizada ao console, conferido em bytes (P24).
- [x] Busca, em saída padrão, saída de erro e corpo de toda resposta capturada (inclusive recusa,
      "não encontrado" e erro interno), por: o certificado e a chave do cliente em PEM e em
      base64, o token fixo do laboratório, um token entregue por plugin de autenticação de
      teste, o caminho desses arquivos e o do kubeconfig — zero ocorrências (P25).
- [x] Toda resposta, inclusive erro e arquivo estático, traz os cinco cabeçalhos de P26 com os
      valores de P26.
- [x] Contexto sem verificação do certificado do cluster mostra o aviso de P28.

**Só leitura**
- [x] Teste sem cluster que tenta criar, alterar e apagar um objeto, ler um Secret, ler log,
      executar em container, acessar o pod por intermédio do apiserver, listar com observação
      contínua (`watch`), listar com namespace contendo barra codificada ou `..`, e usar um
      caminho de listagem válido seguido de outro recurso: tudo recusado antes de sair da
      máquina (I1, I2, I7).
- [x] Verificação de que a aplicação não tem outro caminho de requisição ao cluster e de que a
      guarda está instalada no cliente que a aplicação usa (I2).
- [x] Auditoria da sessão de evidência, filtrada pelas contas exclusivas da aplicação no
      laboratório: todo evento
      é listagem de um dos tipos da tela, no namespace selecionado ou na lista de namespaces,
      com a identificação da aplicação (P4); nenhuma leitura de Secret ou ConfigMap (I1, I7,
      P16)
      *(é a prova do lado do cluster, independente do código; auditoria ligada no laboratório,
      resultado em `evidencia/16-auditoria.txt`)*.
- [x] O kubeconfig tem o mesmo conteúdo antes e depois da sessão de evidência (I5).
- [x] Um erro provocado na leitura de pods com variável de ambiente de valor conhecido no
      manifesto: o valor não aparece na tela, no console nem na resposta de erro (I8).

## 8. Métricas de sucesso

Não aplicável — esta feature não tem meta de negócio medida. O ganho esperado (encurtar os
primeiros minutos da triagem) exigiria cronometrar triagens reais com e sem a tela, e não há
esse baseline hoje.
