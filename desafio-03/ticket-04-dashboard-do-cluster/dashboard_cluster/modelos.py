"""Redução dos objetos da API aos campos da tela e derivação dos estados (spec
retrato-do-namespace; PRD-0001 P5–P13, I8).

Funções puras sobre o JSON que a API devolve. Cada `reduzir_*` recebe um objeto bruto e
devolve só o que a tela mostra: nada de especificação completa, variáveis de ambiente ou
anotações sai daqui (I8).
"""

from dataclasses import dataclass, field
from datetime import datetime

LIMITE_DE_EVENTOS = 200

_ESPERAS_NORMAIS = frozenset({"ContainerCreating", "PodInitializing"})


def _data(texto):
    if not texto:
        return None
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None


def _meta(bruto):
    return bruto.get("metadata") or {}


# ---------------------------------------------------------------- namespaces

def reduzir_namespace(bruto):
    return _meta(bruto).get("name", "")


# ---------------------------------------------------------------- pods

@dataclass
class Pod:
    nome: str
    estado: str
    prontos: str
    reinicios: int
    criado_em: datetime | None
    em_falha: bool = False
    motivo_da_falha: str = ""
    ultimos_terminos: list = field(default_factory=list)
    sem_verificacao: list = field(default_factory=list)


def _frase(motivo, mensagem):
    motivo, mensagem = motivo or "", (mensagem or "").strip()
    return f"{motivo} — {mensagem}" if motivo and mensagem else motivo or mensagem


def _estado_do_container(status):
    """(motivo, mensagem, código) do estado atual, se o container não está rodando."""
    estado = status.get("state") or {}
    if "waiting" in estado:
        espera = estado["waiting"] or {}
        return espera.get("reason") or "Waiting", espera.get("message"), None
    if "terminated" in estado:
        termino = estado["terminated"] or {}
        return termino.get("reason") or "Terminated", termino.get("message"), termino.get("exitCode")
    return None


def reduzir_pod(bruto):
    meta = _meta(bruto)
    spec = bruto.get("spec") or {}
    status = bruto.get("status") or {}
    fase = status.get("phase") or "Unknown"
    iniciais = status.get("initContainerStatuses") or []
    principais = status.get("containerStatuses") or []
    todos = iniciais + principais

    estado = None
    if meta.get("deletionTimestamp"):
        estado = "Encerrando"
    elif status.get("reason"):
        estado = status["reason"]
    else:
        for container in todos:
            atual = _estado_do_container(container)
            if atual and not (atual[2] == 0 and container in iniciais):
                estado = atual[0]
                break
    estado = estado or fase

    containers = spec.get("containers") or []
    prontos = sum(1 for c in principais if c.get("ready"))
    reinicios = sum(int(c.get("restartCount") or 0) for c in todos)

    falhas = []
    if status.get("reason"):
        falhas.append(_frase(status["reason"], status.get("message")))
    for container in todos:
        atual = _estado_do_container(container)
        if not atual:
            continue
        motivo, mensagem, codigo = atual
        esperando = codigo is None and "waiting" in (container.get("state") or {})
        if esperando and motivo not in _ESPERAS_NORMAIS:
            falhas.append(_frase(motivo, mensagem))
        elif not esperando and codigo not in (0, None):
            falhas.append(_frase(f"{motivo} (código {codigo})", mensagem))
    if fase == "Pending":
        for condicao in status.get("conditions") or []:
            if condicao.get("type") == "PodScheduled" and condicao.get("status") == "False":
                falhas.append(_frase(condicao.get("reason") or "Unschedulable",
                                     condicao.get("message")))
    if fase in ("Failed", "Unknown") and not falhas:
        falhas.append(_frase(fase, status.get("message")))

    ultimos = []
    for container in todos:
        if int(container.get("restartCount") or 0) > 0:
            termino = (container.get("lastState") or {}).get("terminated")
            if termino:
                ultimos.append(_frase(f"{container.get('name')}: {termino.get('reason') or 'Terminated'}, "
                                      f"código {termino.get('exitCode')}", termino.get("message")))

    com_verificacao = {c.get("name") for c in containers if c.get("readinessProbe")}
    sem_verificacao = [c.get("name") for c in principais
                       if c.get("ready") and c.get("name") not in com_verificacao]

    return Pod(
        nome=meta.get("name", ""),
        estado=estado,
        prontos=f"{prontos}/{len(containers)}",
        reinicios=reinicios,
        criado_em=_data(meta.get("creationTimestamp")),
        em_falha=bool(falhas),
        motivo_da_falha=falhas[0] if falhas else "",
        ultimos_terminos=ultimos,
        sem_verificacao=sem_verificacao,
    )


# ---------------------------------------------------------------- deployments

@dataclass
class Deployment:
    nome: str
    prontas: int
    desejadas: int
    criado_em: datetime | None
    motivo: str = ""

    @property
    def abaixo(self):
        return self.prontas < self.desejadas


def reduzir_deployment(bruto):
    meta = _meta(bruto)
    spec = bruto.get("spec") or {}
    status = bruto.get("status") or {}
    motivo = ""
    for condicao in status.get("conditions") or []:
        if condicao.get("type") == "Available" and condicao.get("status") == "False":
            motivo = condicao.get("reason") or ""
    desejadas = spec.get("replicas")
    return Deployment(
        nome=meta.get("name", ""),
        prontas=int(status.get("readyReplicas") or 0),
        desejadas=1 if desejadas is None else int(desejadas),
        criado_em=_data(meta.get("creationTimestamp")),
        motivo=motivo,
    )


# ---------------------------------------------------------------- services e endpoints

@dataclass
class Service:
    nome: str
    tipo: str
    portas: str
    tem_seletor: bool


def reduzir_service(bruto):
    spec = bruto.get("spec") or {}
    portas = []
    for porta in spec.get("ports") or []:
        destino = porta.get("targetPort")
        texto = f"{porta.get('port')}"
        if destino is not None and destino != porta.get("port"):
            texto += f"→{destino}"
        portas.append(f"{texto}/{porta.get('protocol') or 'TCP'}")
    return Service(
        nome=_meta(bruto).get("name", ""),
        tipo=spec.get("type") or "ClusterIP",
        portas=", ".join(portas),
        tem_seletor=bool(spec.get("selector")),
    )


@dataclass
class EndpointSlice:
    servico: str
    endpoints: list  # [(chave distinta, pronto)]


def reduzir_endpointslice(bruto):
    rotulos = _meta(bruto).get("labels") or {}
    endpoints = []
    for endpoint in bruto.get("endpoints") or []:
        alvo = endpoint.get("targetRef") or {}
        enderecos = endpoint.get("addresses") or []
        chave = alvo.get("uid") or (f"{alvo.get('kind')}/{alvo.get('name')}" if alvo.get("name")
                                    else ",".join(enderecos))
        pronto = (endpoint.get("conditions") or {}).get("ready")
        endpoints.append((chave, pronto is not False))
    return EndpointSlice(servico=rotulos.get("kubernetes.io/service-name", ""), endpoints=endpoints)


COM_ENDPOINT = "com endpoint"
ENDPOINT_NAO_PRONTO = "endpoint não pronto"
SEM_ENDPOINT = "sem endpoint"
NAO_SE_APLICA = "não se aplica"
DESCONHECIDO = "desconhecido"


@dataclass
class EstadoDoEndpoint:
    estado: str
    prontos: int = 0
    motivo: str = ""

    @property
    def texto(self):
        if self.estado == COM_ENDPOINT:
            return f"{COM_ENDPOINT} ({self.prontos} pronto{'s' if self.prontos != 1 else ''})"
        if self.estado == DESCONHECIDO:
            return f"{DESCONHECIDO} ({self.motivo})"
        return self.estado


def estado_do_endpoint(servico, slices, motivo_se_nao_lido=""):
    """Um dos cinco estados de P10. `slices` None significa que não foram lidos."""
    if servico.tipo == "ExternalName":
        return EstadoDoEndpoint(NAO_SE_APLICA)
    if slices is None:
        return EstadoDoEndpoint(DESCONHECIDO, motivo=motivo_se_nao_lido)
    do_servico = [s for s in slices if s.servico == servico.nome]
    if not servico.tem_seletor and not do_servico:
        return EstadoDoEndpoint(NAO_SE_APLICA)
    distintos = {}
    for fatia in do_servico:
        for chave, pronto in fatia.endpoints:
            distintos[chave] = distintos.get(chave, False) or pronto
    if not distintos:
        return EstadoDoEndpoint(SEM_ENDPOINT)
    prontos = sum(1 for pronto in distintos.values() if pronto)
    if prontos:
        return EstadoDoEndpoint(COM_ENDPOINT, prontos=prontos)
    return EstadoDoEndpoint(ENDPOINT_NAO_PRONTO)


# ---------------------------------------------------------------- eventos

@dataclass
class Evento:
    tipo: str
    motivo: str
    objeto: str
    mensagem: str
    contagem: int
    quando: datetime | None

    @property
    def nome_do_objeto(self):
        """A busca por nome casa com o nome do objeto, não com o tipo (P12)."""
        return self.objeto.partition("/")[2]


def reduzir_evento(bruto):
    serie = bruto.get("series") or {}
    quando = (_data(bruto.get("lastTimestamp")) or _data(serie.get("lastObservedTime"))
              or _data(bruto.get("eventTime")) or _data(_meta(bruto).get("creationTimestamp")))
    contagem = bruto.get("count") or serie.get("count") or 1
    envolvido = bruto.get("involvedObject") or {}
    return Evento(
        tipo=bruto.get("type") or "",
        motivo=bruto.get("reason") or "",
        objeto=f"{envolvido.get('kind', '')}/{envolvido.get('name', '')}",
        mensagem=bruto.get("message") or "",
        contagem=int(contagem),
        quando=quando,
    )


def eventos_recentes(eventos):
    """Ordena todos do mais recente ao mais antigo e só depois corta (P11)."""
    ordenados = sorted(eventos, key=lambda e: e.quando.timestamp() if e.quando else float("-inf"),
                       reverse=True)
    return ordenados[:LIMITE_DE_EVENTOS], max(0, len(ordenados) - LIMITE_DE_EVENTOS)
