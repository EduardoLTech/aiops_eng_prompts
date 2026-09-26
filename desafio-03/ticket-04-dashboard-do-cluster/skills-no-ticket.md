# O que aconteceu com as duas skills neste ticket

As duas skills dos tickets anteriores ficam instaladas no projeto, em `desafio-03/.claude/skills/`:
`manifests-metacortex` (Ticket 01) e `triagem-cluster` (Ticket 02). Registro de 2026-09-26.

## Onde elas estavam disponíveis

- **Na sessão principal de trabalho deste ticket (especificação, código, laboratório), nenhuma
  das duas estava carregada.** A sessão não rodou a partir de `desafio-03/`, e skill de projeto
  só existe para a sessão aberta na pasta dela. Tudo que dependeria delas foi feito sem elas.
- **Na execução nova da skill de manifests para o kube-news**, as duas estavam: a execução rodou
  num diretório neutro que tinha só uma cópia de `desafio-03/.claude/skills/`, para a sessão
  não ler outra execução nem o gabarito (lição medida no Ticket 01). As skills gerais da máquina
  também apareceram na lista, como em qualquer sessão.

## Quais dispararam sozinhas

| Skill | Situação | Disparou? |
|---|---|---|
| `manifests-metacortex` | Pedido "gera os manifests de Kubernetes do kube-news para o cliente helio, ambiente de staging", sem citar a skill (`execucoes/01-escrita-kube-news-stg/prompt.txt`) | **Sim, sozinha**: a primeira chamada da sessão foi a skill. Depois ela leu as próprias referências, conferiu o ambiente, leu o código, inspecionou as imagens no registry, gerou, conferiu (código 0) e escreveu o relatório. 22 turnos, 169 s, US$ 0,82 |
| `triagem-cluster` | Mesma execução | **Não**, e estava certo: geração de manifests não é triagem |

## Quais tiveram que ser chamadas à mão

Nenhuma das duas. As skills gerais de processo — maturar a ideia antes de especificar, e
escrever PRD, ADR e TRD no formato fixo — foram chamadas explicitamente, a cada fase, porque o
pedido era "seguir para o PRD", "seguir ADR e TRD", e não uma frase que as descrevesse.

## Onde apareceram sem dever

Em nenhum lugar observado. A `triagem-cluster` não disparou na geração de manifests.

## O que o resultado da skill de manifests exigiu de quem a usa

A skill fez o que o padrão pede, e o laboratório confirmou algumas das previsões dela:

- **Imagem no registry interno:** o caminho `registry.metacortex.io/helio/…` foi suposto (o
  relatório diz isso na pendência 2). No laboratório, o kustomize troca pela imagem de origem,
  como no fake-shop do Ticket 01.
- **Usuário 10001 numa imagem que roda como 1000:** o relatório registrou que "o uid 10001
  consegue ler, mas isso não foi testado num cluster". Foi testado aqui: o pod sobe e fica
  pronto.
- **Readiness que não consulta o banco:** o relatório previu que "uma falha do banco derruba o
  processo". No laboratório, o kube-news reiniciou 3 vezes antes de o banco ficar pronto — e o
  dashboard mostra exatamente isso (reinícios e último término).
- **Execução 04 do Ticket 01 (fake-shop):** a skill declarou verificação de prontidão em `/shop`,
  que o enunciado diz não existir ("não expõe endpoint de saúde"). O laboratório a remove por
  kustomize para reproduzir o que o enunciado descreve (ADR 008) — a divergência é da skill com
  o enunciado, registrada na curadoria.

## O que foi reexplicado mesmo com as duas skills

- **No pedido à skill de manifests:** qual imagem o time publica (`fabricioveronez/kube-news:v1.0.0`)
  e que a execução não pode perguntar nada. A primeira nenhuma skill descobre; a segunda é do
  modo não interativo.
- **Na sessão principal**, o que as duas skills não carregam e teve de vir de outro lugar:
  - como medir uma skill sem contaminar a sessão (diretório neutro só com as skills);
  - que a imagem `v1` do kube-news só tem arm64 e a `v1.0.0` serve (medido no Ticket 02);
  - que `registry.metacortex.io` não existe fora do parque e o laboratório troca a imagem por
    kustomize sem editar o manifest.

  Nada disso foi reexplicado pelo usuário: veio da memória de trabalho do projeto, mantida fora
  deste repositório. É conhecimento de operação do laboratório, não da tarefa que cada skill
  resolve — e por isso não deveria morar nelas.
- **Diagnóstico sem a skill de triagem:** os reinícios do kube-news e os pods com erro do Job de
  migração do fake-shop foram entendidos lendo o próprio cluster e os relatórios das execuções.
  Não houve chamado de triagem neste ticket; a skill não fez falta, mas também não foi
  exercitada.

## Limite desta evidência

"Quais dispararam sozinhas" e "onde apareceram sem dever" foram observados numa única execução
headless, a da skill de manifests. A `triagem-cluster` não teve um caso em que devesse disparar:
os reinícios do kube-news, que seriam esse caso, foram diagnosticados na sessão principal, onde
ela não estava carregada. Registrar o comportamento dela aqui exigiria uma triagem do
laboratório numa sessão aberta em `desafio-03/`; isso não foi feito.
