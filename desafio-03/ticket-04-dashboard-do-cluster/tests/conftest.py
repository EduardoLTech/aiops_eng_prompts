import json
from pathlib import Path

import pytest

AMOSTRAS = Path(__file__).parent / "amostras"


def amostra(nome):
    """Resposta real da API gravada no laboratório (tarefa 2.6)."""
    return json.loads((AMOSTRAS / f"{nome}.json").read_text(encoding="utf-8"))["items"]


def por_nome(itens, prefixo):
    return next(i for i in itens if i["metadata"]["name"].startswith(prefixo))


@pytest.fixture
def kubeconfig(tmp_path, monkeypatch):
    """Escreve um kubeconfig mínimo e aponta KUBECONFIG para ele."""

    def escrever(texto, nome="config.yaml"):
        caminho = tmp_path / nome
        caminho.write_text(texto, encoding="utf-8")
        monkeypatch.setenv("KUBECONFIG", str(caminho))
        return caminho

    return escrever


KUBECONFIG_VALIDO = """\
apiVersion: v1
kind: Config
current-context: lab
clusters:
  - name: c
    cluster: {server: "https://127.0.0.1:6443", insecure-skip-tls-verify: true}
contexts:
  - name: lab
    context: {cluster: c, user: u, namespace: orion-stg}
users:
  - name: u
    user: {token: "token-de-teste-123"}
"""
