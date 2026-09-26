"""As seis listagens e o desfecho de cada uma (spec leitura-do-cluster; design D3, D4).

As listagens pedem o JSON cru (`_preload_content=False`): a tela trabalha com a forma que a
API devolve, onde campo ausente e campo vazio são coisas diferentes (PRD-0001 P9, P10, P11).
Cada lista é reduzida aos campos da tela logo depois de lida (I8).
"""

import json
from dataclasses import dataclass, field

import urllib3
from kubernetes.client.exceptions import ApiException

from . import modelos
from .cliente import TEMPO_LIMITE
from .guarda import RequisicaoProibida

LIDA = "lida"
NEGADA = "negada"
CREDENCIAL = "credencial"
SEM_RESPOSTA = "sem_resposta"
ERRO = "erro"

_TAMANHO_DA_PAGINA = 500
_FALHA_DE_TLS = "falha de TLS: identidade do cluster não confirmada"


@dataclass
class Desfecho:
    tipo: str
    itens: list = field(default_factory=list)
    motivo: str = ""


def _listar_paginas(funcao):
    itens, continuar = [], None
    while True:
        argumentos = {"limit": _TAMANHO_DA_PAGINA, "_preload_content": False,
                      "_request_timeout": TEMPO_LIMITE}
        if continuar:
            argumentos["_continue"] = continuar
        resposta = funcao(**argumentos)
        corpo = json.loads(resposta.data)
        itens.extend(corpo.get("items") or [])
        continuar = (corpo.get("metadata") or {}).get("continue")
        if not continuar:
            return itens


def listar(funcao, reduzir):
    """Executa uma listagem e a reduz; nunca levanta."""
    try:
        brutos = _listar_paginas(funcao)
    except ApiException as erro:
        if erro.status == 401:
            return Desfecho(CREDENCIAL, motivo="credencial recusada")
        if erro.status == 403:
            return Desfecho(NEGADA, motivo="sem permissão")
        if erro.status == 0:
            return Desfecho(ERRO, motivo=_FALHA_DE_TLS)
        return Desfecho(ERRO, motivo=f"o cluster respondeu HTTP {erro.status}")
    except RequisicaoProibida:
        return Desfecho(ERRO, motivo="erro interno: requisição recusada pela guarda")
    except urllib3.exceptions.MaxRetryError as erro:
        # Com Retry(total=0) o urllib3 embrulha o erro de TLS em MaxRetryError: sem separar,
        # certificado trocado ou interceptação apareceriam como cluster fora do ar.
        if isinstance(erro.reason, urllib3.exceptions.SSLError):
            return Desfecho(ERRO, motivo=_FALHA_DE_TLS)
        return Desfecho(SEM_RESPOSTA, motivo="cluster sem resposta")
    except urllib3.exceptions.SSLError:
        return Desfecho(ERRO, motivo=_FALHA_DE_TLS)
    except urllib3.exceptions.HTTPError:
        return Desfecho(SEM_RESPOSTA, motivo="cluster sem resposta")
    except Exception as erro:
        return Desfecho(ERRO, motivo=f"erro interno ({type(erro).__name__})")
    try:
        return Desfecho(LIDA, itens=[reduzir(bruto) for bruto in brutos])
    except Exception as erro:
        return Desfecho(ERRO, motivo=f"erro interno ({type(erro).__name__})")


def _listagens(namespace, com_namespaces):
    """Ordem do ciclo: a lista de namespaces primeiro, depois os painéis do namespace.

    A lista de namespaces só alimenta o seletor do cabeçalho: entra na abertura da página e
    fica fora da atualização periódica, que só troca os painéis (P16).
    """
    listagens = (
        ("namespaces", lambda c, **k: c.core.list_namespace(**k), modelos.reduzir_namespace),
        ("pods", lambda c, **k: c.core.list_namespaced_pod(namespace, **k), modelos.reduzir_pod),
        ("deployments", lambda c, **k: c.apps.list_namespaced_deployment(namespace, **k),
         modelos.reduzir_deployment),
        ("services", lambda c, **k: c.core.list_namespaced_service(namespace, **k),
         modelos.reduzir_service),
        ("endpointslices",
         lambda c, **k: c.discovery.list_namespaced_endpoint_slice(namespace, **k),
         modelos.reduzir_endpointslice),
        ("eventos", lambda c, **k: c.core.list_namespaced_event(namespace, **k),
         modelos.reduzir_evento),
    )
    return listagens if com_namespaces else listagens[1:]


def ler_namespace(cliente, namespace, com_namespaces=True):
    """Um ciclo de listagens. Na primeira sem resposta, as seguintes nem são tentadas."""
    desfechos, recarregou = {}, False
    for nome, funcao, reduzir in _listagens(namespace, com_namespaces):
        anterior = next((d for d in desfechos.values() if d.tipo == SEM_RESPOSTA), None)
        if anterior is not None:
            desfechos[nome] = Desfecho(SEM_RESPOSTA, motivo=anterior.motivo)
            continue
        desfecho = listar(lambda **k: funcao(cliente, **k), reduzir)
        if desfecho.tipo == CREDENCIAL and cliente.contexto.usa_plugin and not recarregou:
            recarregou = True
            try:
                cliente.montar()
            except Exception:
                pass
            else:
                desfecho = listar(lambda **k: funcao(cliente, **k), reduzir)
        desfechos[nome] = desfecho
    return desfechos
