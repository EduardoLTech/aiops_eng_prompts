#!/usr/bin/env bash
# Gera os kubeconfigs de cada cenario do laboratorio (ADR 007), um contexto por arquivo.
# Contem credencial: sao gravados FORA do repositorio.
#
# Uso: bash laboratorio/kubeconfigs.sh [diretorio]   (padrao: ~/.kube/dashboard-lab)
#   app.yaml          SA dashboard-app (view), token de 24h  -> sessao de evidencia
#   restrito.yaml     SA dashboard-restrito, token de 24h    -> P6, P19
#   expira.yaml       SA dashboard-app, token de 10 min      -> P18 (credencial fixa)
#   sem-resposta.yaml endereco 10.255.255.1, nao roteavel    -> P17 (tempo esgotado)
#   sem-contexto.yaml sem current-context                    -> P3
#   sem-usuario.yaml  contexto aponta para usuario inexistente -> P3
# O cluster desligado (conexao recusada) usa app.yaml com o no parado:
#   docker stop metacortex-lab-control-plane
set -euo pipefail
ADMIN=kind-metacortex-lab
DIR="${1:-$HOME/.kube/dashboard-lab}"
umask 077; mkdir -p "$DIR"

kubectl --context "$ADMIN" apply -f "$(dirname "$0")/rbac-laboratorio.yaml" >/dev/null
SERVER="$(kubectl config view --raw -o jsonpath="{.clusters[?(@.name==\"$ADMIN\")].cluster.server}")"
CA="$(kubectl config view --raw -o jsonpath="{.clusters[?(@.name==\"$ADMIN\")].cluster.certificate-authority-data}")"
token() { kubectl --context "$ADMIN" -n dashboard-lab create token "$1" --duration "$2"; }

escreve() { # arquivo contexto servidor usuario token namespace
  cat > "$DIR/$1" <<EOC
apiVersion: v1
kind: Config
current-context: $2
clusters:
  - name: metacortex-lab
    cluster: {server: "$3", certificate-authority-data: "$CA"}
contexts:
  - name: $2
    context: {cluster: metacortex-lab, user: $4, namespace: $6}
users:
  - name: $4
    user: {token: "$5"}
EOC
}
escreve app.yaml          lab-app          "$SERVER" dashboard-app      "$(token dashboard-app 24h)"      orion-stg
escreve restrito.yaml     lab-restrito     "$SERVER" dashboard-restrito "$(token dashboard-restrito 24h)" orion-stg
escreve expira.yaml       lab-expira       "$SERVER" dashboard-app      "$(token dashboard-app 10m)"      orion-stg
escreve sem-resposta.yaml lab-sem-resposta "https://10.255.255.1:6443" dashboard-app "invalido" orion-stg
sed 's/^current-context: .*/current-context: ""/' "$DIR/app.yaml" > "$DIR/sem-contexto.yaml"
sed 's/user: dashboard-app,/user: ninguem,/' "$DIR/app.yaml" > "$DIR/sem-usuario.yaml"
echo "kubeconfigs gravados em $DIR (expira.yaml vence em 10 min)"
