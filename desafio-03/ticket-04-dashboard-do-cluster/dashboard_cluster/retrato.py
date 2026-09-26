"""Retrato de um namespace a partir dos desfechos (specs retrato-do-namespace e
atualizacao-e-avisos; PRD-0001 P5–P19, I3).

Guarda em memória o último retrato lido de cada namespace, para mostrá-lo marcado com a idade
quando o cluster para de responder (P17).
"""

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import leitura, modelos
from .guarda import nome_de_namespace_valido

TIPOS = {
    "namespaces": "namespaces",
    "pods": "pods",
    "deployments": "deployments",
    "services": "services",
    "endpointslices": "endereços dos services",
    "eventos": "eventos",
}

_GUARDAVEIS = frozenset({leitura.LIDA, leitura.NEGADA})


@dataclass
class Painel:
    nome: str
    lido: bool
    itens: list = field(default_factory=list)
    aviso: str = ""


@dataclass
class Retrato:
    namespace: str
    horario: datetime
    namespaces: Painel
    pods: Painel
    deployments: Painel
    services: Painel
    eventos: Painel
    eventos_fora: int = 0
    sem_resposta_desde: datetime | None = None
    credencial_recusada: bool = False
    antigo: bool = False
    erro_de_namespace: str = ""


def _aviso(nome, namespace, desfecho):
    tipo = TIPOS[nome]
    if desfecho.tipo == leitura.NEGADA:
        onde = "no cluster" if nome == "namespaces" else f"em {namespace}"
        return f"sem permissão para listar {tipo} {onde}"
    if desfecho.tipo == leitura.CREDENCIAL:
        return f"{tipo} não lidos: credencial recusada"
    if desfecho.tipo == leitura.SEM_RESPOSTA:
        return f"{tipo} não lidos: cluster sem resposta"
    return f"erro ao ler {tipo}: {desfecho.motivo}"


def _painel(nome, namespace, desfecho):
    if desfecho.tipo == leitura.LIDA:
        return Painel(nome, True, desfecho.itens)
    return Painel(nome, False, aviso=_aviso(nome, namespace, desfecho))


def montar(namespace, desfechos, agora=None):
    """Monta o retrato; cada painel é independente dos outros (P19)."""
    agora = agora or datetime.now(timezone.utc)
    paineis = {nome: _painel(nome, namespace, d) for nome, d in desfechos.items()}
    paineis.setdefault("namespaces", Painel("namespaces", False))

    if paineis["namespaces"].lido:
        paineis["namespaces"].itens = sorted(paineis["namespaces"].itens)

    pods = paineis["pods"]
    if pods.lido:
        pods.itens = sorted(pods.itens, key=lambda p: p.nome)
    deployments = paineis["deployments"]
    if deployments.lido:
        deployments.itens = sorted(deployments.itens, key=lambda d: d.nome)

    services = paineis["services"]
    fatias = desfechos["endpointslices"]
    if services.lido:
        lidas = fatias.itens if fatias.tipo == leitura.LIDA else None
        motivo = "" if lidas is not None else _motivo_curto(fatias)
        services.itens = [(s, modelos.estado_do_endpoint(s, lidas, motivo))
                          for s in sorted(services.itens, key=lambda s: s.nome)]

    eventos = paineis["eventos"]
    fora = 0
    if eventos.lido:
        eventos.itens, fora = modelos.eventos_recentes(eventos.itens)

    sem_resposta = any(d.tipo == leitura.SEM_RESPOSTA for d in desfechos.values())
    return Retrato(
        namespace=namespace,
        horario=agora,
        namespaces=paineis["namespaces"],
        pods=pods,
        deployments=deployments,
        services=services,
        eventos=eventos,
        eventos_fora=fora,
        sem_resposta_desde=agora if sem_resposta else None,
        credencial_recusada=any(d.tipo == leitura.CREDENCIAL for d in desfechos.values()),
    )


def _motivo_curto(desfecho):
    return {
        leitura.NEGADA: "sem permissão",
        leitura.CREDENCIAL: "credencial recusada",
        leitura.SEM_RESPOSTA: "cluster sem resposta",
    }.get(desfecho.tipo, desfecho.motivo)


def retrato_de_namespace_invalido(namespace, agora=None):
    agora = agora or datetime.now(timezone.utc)
    vazio = Painel("", False, aviso="namespace inválido: nada foi consultado")
    return Retrato(namespace=namespace, horario=agora, namespaces=vazio, pods=vazio,
                   deployments=vazio, services=vazio, eventos=vazio,
                   erro_de_namespace="nome de namespace inválido: até 63 caracteres, minúsculas, "
                                     "dígitos e hífen, começando e terminando em letra ou dígito")


class Retratista:
    """Faz o ciclo de leitura e lembra o último retrato lido de cada namespace."""

    def __init__(self, cliente):
        self._cliente = cliente
        self._trava = threading.Lock()
        self._ultimo = {}
        self._sem_resposta_desde = None

    def retratar(self, namespace, com_namespaces=True):
        if not nome_de_namespace_valido(namespace):
            return retrato_de_namespace_invalido(namespace)
        with self._trava:
            desfechos = leitura.ler_namespace(self._cliente, namespace, com_namespaces)
            retrato = montar(namespace, desfechos)
            if retrato.sem_resposta_desde is None:
                self._sem_resposta_desde = None
                # Painel negado é resposta do cluster, não falha de leitura: sem isso o
                # contexto restrito nunca teria retrato anterior para mostrar (P17).
                if all(d.tipo in _GUARDAVEIS for nome, d in desfechos.items()
                       if nome != "namespaces"):
                    self._ultimo[namespace] = retrato
                return retrato
            self._sem_resposta_desde = self._sem_resposta_desde or retrato.sem_resposta_desde
            anterior = self._ultimo.get(namespace)
            if anterior is None:
                retrato.sem_resposta_desde = self._sem_resposta_desde
                return retrato
            return Retrato(**{**anterior.__dict__, "antigo": True,
                              "namespaces": retrato.namespaces,
                              "sem_resposta_desde": self._sem_resposta_desde})
