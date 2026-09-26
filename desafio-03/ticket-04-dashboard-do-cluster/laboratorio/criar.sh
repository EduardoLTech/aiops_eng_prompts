#!/usr/bin/env bash
# Cria o kind metacortex-lab com auditoria (ADR 007). Precisa do Docker rodando.
# Uso: bash laboratorio/criar.sh
set -euo pipefail
cd "$(dirname "$0")"
if kind get clusters 2>/dev/null | grep -qx metacortex-lab; then
  echo "cluster metacortex-lab ja existe"; exit 0
fi
kind create cluster --config kind-config.yaml --wait 120s
docker exec metacortex-lab-control-plane test -s /var/log/kubernetes/auditoria.log \
  && echo "auditoria ativa: /var/log/kubernetes/auditoria.log no no metacortex-lab-control-plane"
