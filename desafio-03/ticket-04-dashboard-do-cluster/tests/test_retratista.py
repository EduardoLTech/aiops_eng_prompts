"""Retrato anterior guardado e mostrado marcado (spec atualizacao-e-avisos; PRD-0001 P16, P17)."""

from types import SimpleNamespace

from dashboard_cluster import leitura, retrato
from dashboard_cluster.cliente import Cliente


def _ciclo(monkeypatch, desfechos):
    monkeypatch.setattr(leitura, "ler_namespace", lambda *_a, **_k: dict(desfechos))


def _todos(tipo, com_namespaces=True):
    nomes = ["pods", "deployments", "services", "endpointslices", "eventos"]
    if com_namespaces:
        nomes.insert(0, "namespaces")
    return {nome: leitura.Desfecho(tipo) for nome in nomes}


def test_contexto_restrito_mostra_retrato_anterior_quando_o_cluster_cai(monkeypatch):
    retratista = retrato.Retratista(cliente=None)
    restrito = {**_todos(leitura.LIDA), "namespaces": leitura.Desfecho(leitura.NEGADA),
                "deployments": leitura.Desfecho(leitura.NEGADA)}
    _ciclo(monkeypatch, restrito)
    retratista.retratar("orion-stg")

    _ciclo(monkeypatch, _todos(leitura.SEM_RESPOSTA, com_namespaces=False))
    resultado = retratista.retratar("orion-stg", com_namespaces=False)
    assert resultado.antigo and resultado.pods.lido and not resultado.deployments.lido


def test_credencial_recusada_nao_vira_retrato_anterior(monkeypatch):
    retratista = retrato.Retratista(cliente=None)
    _ciclo(monkeypatch, _todos(leitura.CREDENCIAL))
    retratista.retratar("orion-stg")

    _ciclo(monkeypatch, _todos(leitura.SEM_RESPOSTA))
    resultado = retratista.retratar("orion-stg")
    assert not resultado.antigo and not resultado.pods.lido


def test_atualizacao_sem_lista_de_namespaces_monta_o_retrato(monkeypatch):
    _ciclo(monkeypatch, _todos(leitura.LIDA, com_namespaces=False))
    resultado = retrato.Retratista(cliente=None).retratar("orion-stg", com_namespaces=False)
    assert resultado.pods.lido and not resultado.namespaces.lido


def test_guarda_usa_o_servidor_da_subida(monkeypatch):
    contexto = SimpleNamespace(arquivos=None, nome="lab", servidor="https://127.0.0.1:6443")

    def carregar(client_configuration, **_):
        client_configuration.host = "https://10.0.0.9:6443"  # kubeconfig editado no meio

    monkeypatch.setattr("dashboard_cluster.cliente.kube_config.load_kube_config", carregar)
    cliente = Cliente(contexto)
    assert cliente.api.rest_client._servidor == "https://127.0.0.1:6443"
