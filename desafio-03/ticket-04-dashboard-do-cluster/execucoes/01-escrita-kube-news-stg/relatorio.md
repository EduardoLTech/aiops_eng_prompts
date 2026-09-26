# kube-news — manifests para helio / staging

Namespace: `helio-stg` · Data: 2026-09-26 · Projeto lido: `C:\estudo\github\desafio03\kube-news`

## Arquivos gerados

| Arquivo | Conteúdo |
|---|---|
| `manifests/kube-news.yaml` | ServiceAccount, ConfigMap, Deployment (`web`), Service `kube-news:80 → 8080` |
| `manifests/kube-news-db.yaml` | ServiceAccount, ConfigMap, StatefulSet PostgreSQL 17 com PVC 1Gi, Service `kube-news-db:5432` |

Conferência: `conferir_manifests.py manifests/` com Trivy 0.74.0 → **código 0**. BARRA 0, OK 14, NÃO SE APLICA 3 (2.3, 2.4, 2.5 valem só em prod), JUSTIFICAR 1 (1.5, sem dono; ver pendências).

## Decisões

**Imagem e registry (3.1, 3.7).** Os manifests usam `registry.metacortex.io/helio/kube-news:v1.0.0@sha256:f86b40ce…734e5`. O digest é o do índice de `fabricioveronez/kube-news:v1.0.0` no Docker Hub (amd64 e arm64), lido pelo `inspecionar_imagem.py`. O banco usa `postgres:17.11-alpine@sha256:b0f9560a…52b24`, digest confirmado nas tags `17.11-alpine` e `17-alpine`. O caminho dentro do registry interno (`helio/…`) foi suposto, porque o Loom não foi consultado.

**Usuário.** A imagem roda como `node` (uid 1000) em `/app`. O manifest força `runAsUser: 10001`. O build copia `src/` e `node_modules` sem `--chown` (histórico da imagem), então os arquivos são do root e têm leitura para todos. O uid 10001 consegue ler, mas isso não foi testado num cluster.

**Porta.** 8080 (`src/server.js:81`, `EXPOSE 8080`). O Service expõe a porta 80 no ClusterIP. Não há Ingress, porque não foi pedido nem há host definido.

**Probes (2.2).**
- Liveness vai em `/health` (`src/system-life.js:22`). A rota responde sem consultar o banco e devolve 500 depois de `PUT /unhealth` por causa do `healthMid` (`system-life.js:43`), o que combina com o papel de liveness.
- Readiness vai em `/ready` (`src/system-life.js:11`). **Ela não consulta o banco**: só compara um horário usado pela simulação de caos. A outra opção seria `/`, que consulta o banco (`server.js:74-77`). Descartei porque a rota é `async` sem `try/catch`. Com o banco fora do ar, a rejeição fica sem tratamento e o Node 22 derruba o processo, então a probe de readiness acabaria reiniciando o container.
- No Postgres, a readiness é `pg_isready` e a liveness é `tcpSocket` na 5432.

**Migração no start.** `sequelize.sync({ alter: true })` roda em todo boot (`src/models/post.js:59`, chamado em `server.js:80`), sem `await`. A chamada fica no código, então não dá para passá-la para um Job só trocando o `command`. Com `replicas: 1` em stg não há migração concorrente, por isso não gerei Job.

**Escrita em disco (3.2).** O código não grava arquivo nenhum: busquei `writeFile`, `createWriteStream` e `/tmp` em `src/` e não achei. Deixei um `emptyDir` em `/tmp` por segurança. No Postgres há `emptyDir` em `/var/run/postgresql` e `/tmp`, e o PVC fica em `/var/lib/postgresql/data` com `PGDATA` num subdiretório `pgdata`. Assim o initdb cria o diretório com dono 10001 e modo 0700 mesmo com `fsGroup`.

**Apiserver (3.4/3.5).** Não há cliente de Kubernetes em `package.json` nem em `package-lock.json`. Cada workload tem ServiceAccount própria, sem RBAC e com `automountServiceAccountToken: false`.

**Segredos (3.3).** `DB_USERNAME` e `DB_PASSWORD` (app) e `POSTGRES_USER` e `POSTGRES_PASSWORD` (banco) vêm do Secret `helio-kube-news-db` via `secretKeyRef`. `DB_HOST`, `DB_PORT`, `DB_DATABASE` e `DB_SSL_REQUIRE` ficam em ConfigMap, com os nomes exatos que o código lê (`post.js:8-13`). O Trivy acusa `DB_PORT` como sensível no KSV-01010, mas é o falso positivo já conhecido pela casa.

**Banco.** Ninguém informou banco existente, então gerei um StatefulSet PostgreSQL de réplica única no mesmo padrão. Isso é aceito em stg. Em prod barraria na regra 2.3.

**Recursos (2.1).** Os valores são **iniciais, sem medição**: app com 100m/128Mi de request e 500m/256Mi de limit, banco com 100m/256Mi de request e 500m/512Mi de limit.

**SIGTERM (2.6).** O entrypoint `docker-entrypoint.sh` dá `exec` no CMD, então `node server.js` vira PID 1. O código não registra handler de SIGTERM (busquei `process.on` e `SIGTERM` em `src/` sem resultado). Como PID 1 sem handler, o Node ignora o SIGTERM e o pod só morre no SIGKILL, ao fim dos 30s. Mantive o grace padrão em vez de compensar no manifesto. O Postgres trata o sinal de parada, e deixei grace de 60s para o shutdown.

## Pendências (dependem de gente)

1. **Dono (1.5).** Falta a anotação `metacortex.io/owner` no Deployment e no StatefulSet, porque o time dono não foi informado. Até isso chegar, o PR precisa de justificativa.
2. **Publicação pelo Loom.** Falta confirmar que `fabricioveronez/kube-news:v1.0.0` e `postgres:17.11-alpine` foram espelhadas em `registry.metacortex.io` com o caminho `helio/…` e o mesmo digest, e ajustar a `image:` se o caminho for outro.
3. **Criar o Secret** fora do Git, antes do apply:
   ```
   kubectl -n helio-stg create secret generic helio-kube-news-db \
     --from-literal=username=kubedevnews \
     --from-literal=password='<senha-gerada>'
   ```
4. **Limits.** Os valores de recurso são iniciais. Depois de observar o consumo em regime, o limit de memória deve ficar entre 1,5x e 2x esse consumo.
5. **StorageClass e tamanho do PVC.** Usei a classe padrão do cluster e 1Gi, sem confirmação. Também não há backup do banco.
6. **Aplicação (time de desenvolvimento):**
   - tratar SIGTERM (fechar o servidor e o pool do Sequelize), ou rodar com `tini`/`--init`;
   - fazer `/ready` checar o banco (por exemplo `sequelize.authenticate()`) e o fim do `sync`;
   - tirar o `sync({alter:true})` do boot e passar para migração explícita. **Isso bloqueia prod com 2 réplicas ou mais**, porque cada pod alteraria o schema ao mesmo tempo;
   - tratar erro nas rotas `async` e no `sync` sem `await`: hoje uma falha do banco derruba o processo.
7. **TLS com o banco.** `DB_SSL_REQUIRE=false`, porque o banco fica dentro do cluster. Se Segurança exigir TLS, o código aceita `true`, mas usa `rejectUnauthorized: false` (`post.js:22`), ou seja, não valida o certificado.

## Fora do padrão, mas encontrado

- **Rotas de caos sem autenticação:** `PUT /unhealth` (`system-life.js:30`) deixa o pod em 500 até ser reiniciado, e `PUT /unreadyfor/:seconds` (`system-life.js:36`) tira o pod do Service. Qualquer um que alcance o Service consegue fazer isso. Se houver Ingress, bloqueie essas rotas lá, ou desligue-as fora de dev.
- **`POST /api/post` sem autenticação** (`server.js:55`) faz inserção em massa e registra o corpo inteiro no log (`console.log`).
- **`/metrics` exposto** na mesma porta do tráfego (express-prom-bundle).
- **Senha padrão no código:** `DB_PASSWORD` cai em `"Pg#123"` quando a variável falta (`post.js:10`), e o README a documenta. O Secret precisa sempre definir a senha, e o fallback deveria sair do código.
- A imagem traz um `HEALTHCHECK` em `/health`. O Kubernetes ignora esse healthcheck, e as probes acima o substituem.
