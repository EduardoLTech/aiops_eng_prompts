"""Só as seis listagens saem da máquina (spec leitura-do-cluster; PRD-0001 I1, I2, I7)."""

import pytest
from kubernetes import client
from kubernetes.client import rest

from dashboard_cluster.guarda import (ClienteRestGuardado, RequisicaoProibida, conferir,
                                      nome_de_namespace_valido)

SERVIDOR = "https://10.255.255.1:6443"


@pytest.fixture
def api(monkeypatch):
    """Cliente real com a guarda; a chamada que passaria pela guarda é interceptada."""
    saidas = []

    def fingir_saida(self, method, url, query_params=None, *args, **kwargs):
        saidas.append((method, url, query_params))
        raise RuntimeError("saiu da guarda")

    monkeypatch.setattr(rest.RESTClientObject, "request", fingir_saida)
    configuracao = client.Configuration(host=SERVIDOR)
    cliente = client.ApiClient(configuracao)
    cliente.rest_client = ClienteRestGuardado(configuracao, SERVIDOR)
    return cliente, saidas


def _recusada(chamada, saidas):
    with pytest.raises(RequisicaoProibida):
        chamada()
    assert saidas == [], "a requisição não pode sair da máquina"


def test_escrita_recusada(api):
    cliente, saidas = api
    core, apps = client.CoreV1Api(cliente), client.AppsV1Api(cliente)
    _recusada(lambda: core.create_namespaced_pod("orion-stg", {"metadata": {"name": "x"}}), saidas)
    _recusada(lambda: apps.patch_namespaced_deployment("fake-shop", "orion-stg",
                                                       {"spec": {"replicas": 0}}), saidas)
    _recusada(lambda: apps.patch_namespaced_deployment_scale("fake-shop", "orion-stg",
                                                             {"spec": {"replicas": 0}}), saidas)
    _recusada(lambda: core.delete_namespaced_service("fake-shop", "orion-stg"), saidas)


def test_leitura_fora_da_tela_recusada(api):
    cliente, saidas = api
    core = client.CoreV1Api(cliente)
    _recusada(lambda: core.read_namespaced_secret("orion-fake-shop-db", "orion-stg"), saidas)
    _recusada(lambda: core.list_namespaced_secret("orion-stg"), saidas)
    _recusada(lambda: core.list_namespaced_config_map("orion-stg"), saidas)
    _recusada(lambda: core.read_namespaced_pod_log("fake-shop-1", "orion-stg"), saidas)
    _recusada(lambda: core.connect_get_namespaced_pod_proxy("fake-shop-1", "orion-stg"), saidas)
    _recusada(lambda: core.connect_get_namespaced_pod_exec("fake-shop-1", "orion-stg",
                                                           command=["sh"]), saidas)
    _recusada(lambda: core.read_namespaced_pod("fake-shop-1", "orion-stg"), saidas)


def test_observacao_continua_recusada(api):
    cliente, saidas = api
    _recusada(lambda: client.CoreV1Api(cliente).list_namespaced_pod("orion-stg", watch=True),
              saidas)


def test_caminho_forjado_recusado(api):
    cliente, saidas = api
    core = client.CoreV1Api(cliente)
    _recusada(lambda: core.list_namespaced_pod("orion-stg/secrets"), saidas)
    _recusada(lambda: core.list_namespaced_pod(".."), saidas)
    _recusada(lambda: core.list_namespaced_pod("Maiusculo"), saidas)


def test_as_seis_listagens_passam_pela_guarda(api):
    cliente, saidas = api
    core = client.CoreV1Api(cliente)
    chamadas = [
        core.list_namespace,
        lambda **k: core.list_namespaced_pod("orion-stg", **k),
        lambda **k: core.list_namespaced_service("orion-stg", **k),
        lambda **k: core.list_namespaced_event("orion-stg", **k),
        lambda **k: client.AppsV1Api(cliente).list_namespaced_deployment("orion-stg", **k),
        lambda **k: client.DiscoveryV1Api(cliente).list_namespaced_endpoint_slice("orion-stg", **k),
    ]
    for chamada in chamadas:
        with pytest.raises(RuntimeError, match="saiu da guarda"):
            chamada(limit=500, _continue="abc")
    assert len(saidas) == 6
    assert all(metodo == "GET" for metodo, _, _ in saidas)


@pytest.mark.parametrize("metodo, url, parametros", [
    ("GET", "https://outro:6443/api/v1/namespaces", None),
    ("GET", "https://10.255.255.1:443/api/v1/namespaces", None),
    ("GET", "http://10.255.255.1:6443/api/v1/namespaces", None),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/", None),
    ("GET", f"{SERVIDOR}/api/v1/namespaces//pods", None),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/a%2Fb/pods", None),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/orion-stg/pods?watch=true", None),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/orion-stg/pods", [("watch", True)]),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/orion-stg/pods", [("resourceVersion", "0")]),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/orion-stg/secrets", None),
    ("GET", f"{SERVIDOR}/api/v1/namespaces/orion-stg/pods/x/log", None),
    ("GET", f"{SERVIDOR}/apis/apps/v1/namespaces/orion-stg/deployments/x/scale", None),
    ("POST", f"{SERVIDOR}/api/v1/namespaces", None),
    ("HEAD", f"{SERVIDOR}/api/v1/namespaces", None),
])
def test_conferir_recusa(metodo, url, parametros):
    with pytest.raises(RequisicaoProibida):
        conferir(metodo, url, parametros, SERVIDOR)


def test_conferir_aceita_porta_padrao():
    conferir("GET", "https://cluster.exemplo/api/v1/namespaces", [("limit", 500)],
             "https://cluster.exemplo:443")


@pytest.mark.parametrize("nome, valido", [
    ("orion-stg", True), ("a", True), ("a" * 63, True), ("a" * 64, False), ("-a", False),
    ("a-", False), ("A", False), ("a_b", False), ("a.b", False), ("", False), ("../x", False),
])
def test_nome_de_namespace(nome, valido):
    assert nome_de_namespace_valido(nome) is valido
