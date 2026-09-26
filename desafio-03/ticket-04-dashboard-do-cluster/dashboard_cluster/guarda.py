"""Guarda de só leitura (ADR 006, design D2).

Toda requisição do cliente da API passa por `RESTClientObject.request`. Esta subclasse é
instalada no `rest_client` do único `ApiClient` da aplicação e só deixa sair GET das seis
listagens da tela, conferindo a URL como ela vai sair, antes de qualquer decodificação.
"""

import re
from urllib.parse import urlsplit

from kubernetes.client import rest

NOME_DE_NAMESPACE = r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?"

CAMINHOS_PERMITIDOS = tuple(
    re.compile(padrao)
    for padrao in (
        r"/api/v1/namespaces",
        rf"/api/v1/namespaces/{NOME_DE_NAMESPACE}/(?:pods|services|events)",
        rf"/apis/apps/v1/namespaces/{NOME_DE_NAMESPACE}/deployments",
        rf"/apis/discovery\.k8s\.io/v1/namespaces/{NOME_DE_NAMESPACE}/endpointslices",
    )
)

PARAMETROS_PERMITIDOS = frozenset({"limit", "continue"})

_PORTA_PADRAO = {"https": 443, "http": 80}


class RequisicaoProibida(Exception):
    """Requisição que a guarda não deixa sair da máquina."""


def nome_de_namespace_valido(nome):
    return isinstance(nome, str) and re.fullmatch(NOME_DE_NAMESPACE, nome) is not None


def _destino(partes):
    return (partes.scheme, partes.hostname, partes.port or _PORTA_PADRAO.get(partes.scheme))


def _chaves_dos_parametros(parametros):
    if not parametros:
        return set()
    if isinstance(parametros, dict):
        return set(parametros)
    return {chave for chave, _ in parametros}


def conferir(metodo, url, parametros, servidor):
    """Levanta RequisicaoProibida se a requisição não for uma das seis listagens."""
    if metodo != "GET":
        raise RequisicaoProibida(f"método {metodo} não é leitura")
    partes = urlsplit(url)
    if _destino(partes) != _destino(urlsplit(servidor)):
        raise RequisicaoProibida("destino diferente do cluster do contexto")
    if partes.query or partes.fragment:
        raise RequisicaoProibida("parâmetros fora do lugar esperado")
    caminho = partes.path
    if "%" in caminho or ".." in caminho or "//" in caminho or caminho.endswith("/"):
        raise RequisicaoProibida("caminho com codificação ou navegação")
    if not any(padrao.fullmatch(caminho) for padrao in CAMINHOS_PERMITIDOS):
        raise RequisicaoProibida("caminho fora das listagens da tela")
    extras = _chaves_dos_parametros(parametros) - PARAMETROS_PERMITIDOS
    if extras:
        raise RequisicaoProibida(f"parâmetros não permitidos: {', '.join(sorted(extras))}")


class ClienteRestGuardado(rest.RESTClientObject):
    """Camada REST do cliente com a lista de permissão aplicada antes de cada chamada."""

    def __init__(self, configuracao, servidor):
        super().__init__(configuracao)
        self._servidor = servidor

    def request(self, method, url, query_params=None, *args, **kwargs):
        conferir(method, url, query_params, self._servidor)
        return super().request(method, url, query_params, *args, **kwargs)
