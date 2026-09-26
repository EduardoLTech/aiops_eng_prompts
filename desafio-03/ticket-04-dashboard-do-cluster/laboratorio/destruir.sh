#!/usr/bin/env bash
# Destroi o kind metacortex-lab. Exige --confirmo, porque apaga o workload e a auditoria.
set -euo pipefail
[ "${1:-}" = "--confirmo" ] || { echo "uso: bash laboratorio/destruir.sh --confirmo" >&2; exit 2; }
kind delete cluster --name metacortex-lab
