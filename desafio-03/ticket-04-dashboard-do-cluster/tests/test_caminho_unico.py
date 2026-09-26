"""Nenhuma requisição ao cluster tem outro caminho para sair (PRD-0001 I2; ADR 006)."""

import ast
from pathlib import Path

from dashboard_cluster.cliente import Cliente
from dashboard_cluster.contexto import carregar_contexto
from dashboard_cluster.guarda import ClienteRestGuardado
from tests.conftest import KUBECONFIG_VALIDO

PACOTE = Path(__file__).parent.parent / "dashboard_cluster"

PROIBIDOS = (
    "subprocess", "socket", "ssl", "http.client", "urllib.request", "requests", "httpx",
    "aiohttp", "websocket", "kubernetes.stream", "kubernetes.watch", "kubernetes.aio", "pty",
    "multiprocessing",
)
URLLIB3_PERMITIDOS = {"urllib3", "urllib3.util.retry", "urllib3.exceptions"}
CHAMADAS_PROIBIDAS = {"system", "popen", "execv", "execve", "execvp", "execl", "spawnv",
                      "startfile", "create_connection", "stream", "Watch"}


def _modulos_importados(arvore):
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for nome in no.names:
                yield nome.name, [nome.name.rsplit(".", 1)[-1]]
        elif isinstance(no, ast.ImportFrom) and no.module:
            yield no.module, [n.name for n in no.names]


def _proibido(modulo, nomes):
    for proibido in PROIBIDOS:
        if modulo == proibido or modulo.startswith(proibido + "."):
            return True
        if modulo == proibido.rsplit(".", 1)[0] and proibido.rsplit(".", 1)[-1] in nomes:
            return True
    return modulo.startswith("urllib3") and modulo not in URLLIB3_PERMITIDOS


def test_nenhum_modulo_da_aplicacao_usa_caminho_paralelo():
    violacoes = []
    for arquivo in sorted(PACOTE.glob("*.py")):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        for modulo, nomes in _modulos_importados(arvore):
            if _proibido(modulo, nomes):
                violacoes.append(f"{arquivo.name}: import {modulo} {nomes}")
        for no in ast.walk(arvore):
            if isinstance(no, ast.Attribute) and no.attr in CHAMADAS_PROIBIDAS:
                violacoes.append(f"{arquivo.name}: .{no.attr}")
    assert violacoes == []


def test_so_a_guarda_toca_a_camada_rest():
    for arquivo in sorted(PACOTE.glob("*.py")):
        if arquivo.name == "guarda.py":
            continue
        texto = arquivo.read_text(encoding="utf-8")
        assert "RESTClientObject" not in texto, arquivo.name
        assert "pool_manager" not in texto, arquivo.name


def test_cliente_em_uso_tem_a_guarda(kubeconfig):
    kubeconfig(KUBECONFIG_VALIDO)
    cliente = Cliente(carregar_contexto())
    assert type(cliente.api.rest_client) is ClienteRestGuardado
    for api in (cliente.core, cliente.apps, cliente.discovery):
        assert api.api_client is cliente.api
    cliente.montar()
    assert type(cliente.api.rest_client) is ClienteRestGuardado
    assert cliente.core.api_client is cliente.api
