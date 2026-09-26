"""Desfecho de cada listagem e o ciclo (spec leitura-do-cluster; PRD-0001 P17–P19, I3)."""

import json
from types import SimpleNamespace

import urllib3
from kubernetes.client.exceptions import ApiException

from dashboard_cluster import leitura
from dashboard_cluster.guarda import RequisicaoProibida


def _resposta(itens, continuar=None):
    corpo = {"items": itens, "metadata": {"continue": continuar} if continuar else {}}
    return SimpleNamespace(data=json.dumps(corpo).encode())


def _falha(erro):
    def funcao(**_):
        raise erro
    return funcao


def test_lida_com_paginas():
    paginas = iter([_resposta([{"n": 1}], "seguinte"), _resposta([{"n": 2}])])
    recebidos = []

    def funcao(**argumentos):
        recebidos.append(argumentos)
        return next(paginas)

    desfecho = leitura.listar(funcao, lambda bruto: bruto["n"])
    assert desfecho.tipo == leitura.LIDA and desfecho.itens == [1, 2]
    assert recebidos[1]["_continue"] == "seguinte"
    assert all(a["_preload_content"] is False for a in recebidos)
    assert all(a["_request_timeout"] == (3, 5) for a in recebidos)


def test_desfechos_por_tipo_de_falha():
    casos = [
        (ApiException(status=401), leitura.CREDENCIAL),
        (ApiException(status=403), leitura.NEGADA),
        (ApiException(status=500), leitura.ERRO),
        (ApiException(status=0), leitura.ERRO),
        (urllib3.exceptions.MaxRetryError(None, "/", "recusada"), leitura.SEM_RESPOSTA),
        (urllib3.exceptions.MaxRetryError(None, "/", urllib3.exceptions.SSLError("cert")),
         leitura.ERRO),
        (urllib3.exceptions.SSLError("cert"), leitura.ERRO),
        (urllib3.exceptions.ReadTimeoutError(None, "/", "tempo"), leitura.SEM_RESPOSTA),
        (RequisicaoProibida("x"), leitura.ERRO),
        (ValueError("x"), leitura.ERRO),
    ]
    for erro, esperado in casos:
        assert leitura.listar(_falha(erro), lambda b: b).tipo == esperado, erro


def test_erro_ao_reduzir_nao_derruba():
    desfecho = leitura.listar(lambda **_: _resposta([{}]), lambda b: 1 / 0)
    assert desfecho.tipo == leitura.ERRO and "ZeroDivisionError" in desfecho.motivo


class _Api:
    def __init__(self, comportamento):
        self._comportamento = comportamento

    def __getattr__(self, nome):
        return lambda *a, **k: self._comportamento(nome)


class _Cliente:
    def __init__(self, comportamento, usa_plugin=False):
        self.contexto = SimpleNamespace(usa_plugin=usa_plugin)
        self.montagens = 0
        self._comportamento = comportamento
        self._aplicar()

    def _aplicar(self):
        api = _Api(lambda nome: self._comportamento(nome, self.montagens))
        self.core = self.apps = self.discovery = api

    def montar(self):
        self.montagens += 1
        self._aplicar()


def test_negacao_de_um_tipo_nao_afeta_os_outros():
    def comportamento(nome, _):
        if nome == "list_namespaced_deployment":
            raise ApiException(status=403)
        return _resposta([])

    desfechos = leitura.ler_namespace(_Cliente(comportamento), "orion-stg")
    assert desfechos["deployments"].tipo == leitura.NEGADA
    assert {n for n, d in desfechos.items() if d.tipo == leitura.LIDA} == {
        "namespaces", "pods", "services", "endpointslices", "eventos"}


def test_primeira_sem_resposta_encerra_o_ciclo():
    chamadas = []

    def comportamento(nome, _):
        chamadas.append(nome)
        raise urllib3.exceptions.MaxRetryError(None, "/", "recusada")

    desfechos = leitura.ler_namespace(_Cliente(comportamento), "orion-stg")
    assert chamadas == ["list_namespace"]
    assert all(d.tipo == leitura.SEM_RESPOSTA for d in desfechos.values())


def test_plugin_recarregado_uma_vez_por_ciclo():
    def comportamento(_nome, montagens):
        if montagens == 0:
            raise ApiException(status=401)
        return _resposta([])

    cliente = _Cliente(comportamento, usa_plugin=True)
    desfechos = leitura.ler_namespace(cliente, "orion-stg")
    assert cliente.montagens == 1
    assert all(d.tipo == leitura.LIDA for d in desfechos.values())


def test_recusa_persistente_nao_recarrega_mais_de_uma_vez():
    cliente = _Cliente(lambda *_: (_ for _ in ()).throw(ApiException(status=401)), usa_plugin=True)
    desfechos = leitura.ler_namespace(cliente, "orion-stg")
    assert cliente.montagens == 1
    assert all(d.tipo == leitura.CREDENCIAL for d in desfechos.values())


def test_credencial_fixa_nao_recarrega():
    cliente = _Cliente(lambda *_: (_ for _ in ()).throw(ApiException(status=401)))
    leitura.ler_namespace(cliente, "orion-stg")
    assert cliente.montagens == 0


def test_falha_de_tls_nao_vira_cluster_sem_resposta():
    erro = urllib3.exceptions.MaxRetryError(None, "/", urllib3.exceptions.SSLError("cert"))
    desfecho = leitura.listar(_falha(erro), lambda b: b)
    assert desfecho.tipo == leitura.ERRO and "TLS" in desfecho.motivo


def test_atualizacao_nao_lista_namespaces():
    chamadas = []

    def comportamento(nome, _):
        chamadas.append(nome)
        return _resposta([])

    desfechos = leitura.ler_namespace(_Cliente(comportamento), "orion-stg", com_namespaces=False)
    assert "list_namespace" not in chamadas and "namespaces" not in desfechos
    assert all(d.tipo == leitura.LIDA for d in desfechos.values())
