"""Estados derivados da API (spec retrato-do-namespace; PRD-0001 P7–P13, I8).

Os objetos do enunciado entram como estão; os do laboratório vêm de `tests/amostras/`.
"""

from datetime import datetime, timedelta, timezone

from dashboard_cluster import modelos
from tests.conftest import amostra, por_nome

# ---------------------------------------------------------------- pods

POD_DO_ENUNCIADO = {
    "kind": "Pod",
    "metadata": {"name": "nyx-api-6b7c9d4f8-4kq2m", "namespace": "nyx-prod"},
    "spec": {"containers": [{"name": "api"}]},
    "status": {
        "phase": "Running",
        "containerStatuses": [{
            "name": "api", "ready": False, "restartCount": 17,
            "state": {"waiting": {"reason": "CrashLoopBackOff",
                                  "message": "back-off 5m0s restarting failed container"}},
            "lastState": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
        }],
    },
}


def test_pod_do_enunciado():
    pod = modelos.reduzir_pod(POD_DO_ENUNCIADO)
    assert pod.estado == "CrashLoopBackOff"
    assert pod.prontos == "0/1" and pod.reinicios == 17
    assert pod.em_falha
    assert pod.motivo_da_falha == "CrashLoopBackOff — back-off 5m0s restarting failed container"
    assert pod.ultimos_terminos == ["api: OOMKilled, código 137"]


def test_pod_despejado():
    pod = modelos.reduzir_pod({"metadata": {"name": "p"}, "spec": {"containers": [{"name": "a"}]},
                               "status": {"phase": "Failed", "reason": "Evicted",
                                          "message": "The node was low on resource: memory."}})
    assert pod.estado == "Evicted" and pod.em_falha
    assert pod.motivo_da_falha.startswith("Evicted — The node was low")


def test_pod_em_remocao():
    bruto = {**POD_DO_ENUNCIADO, "metadata": {"name": "p", "deletionTimestamp": "2026-09-26T20:00:00Z"}}
    assert modelos.reduzir_pod(bruto).estado == "Encerrando"


def test_reiniciou_e_voltou_mostra_ultimo_termino():
    bruto = {"metadata": {"name": "p"}, "spec": {"containers": [{"name": "app"}]},
             "status": {"phase": "Running", "containerStatuses": [{
                 "name": "app", "ready": True, "restartCount": 3, "state": {"running": {}},
                 "lastState": {"terminated": {"reason": "Error", "exitCode": 1}}}]}}
    pod = modelos.reduzir_pod(bruto)
    assert pod.estado == "Running" and not pod.em_falha
    assert pod.ultimos_terminos == ["app: Error, código 1"]


def test_imagem_inexistente_no_laboratorio():
    pod = modelos.reduzir_pod(por_nome(amostra("cenarios-lab-pods"), "imagem-inexistente"))
    assert pod.estado in ("ErrImagePull", "ImagePullBackOff")
    assert pod.em_falha and pod.motivo_da_falha.startswith(pod.estado)


def test_memoria_estourada_no_laboratorio():
    pod = modelos.reduzir_pod(por_nome(amostra("cenarios-lab-pods"), "memoria-estourada"))
    assert pod.reinicios > 0
    assert any("OOMKilled, código 137" in t for t in pod.ultimos_terminos)


def test_mensagem_de_termino_do_container_aparece():
    pod = modelos.reduzir_pod(por_nome(amostra("cenarios-lab-pods"), "processo-que-sai"))
    assert any("Error, código 1" in t and "<img src=x onerror=alert(1)>" in t
               for t in pod.ultimos_terminos)


def test_nao_agendavel_no_laboratorio():
    pod = modelos.reduzir_pod(por_nome(amostra("cenarios-lab-pods"), "nao-agendavel"))
    assert pod.estado == "Pending" and pod.em_falha
    assert pod.motivo_da_falha.startswith("Unschedulable — ")


def test_job_com_erro_mostra_o_termino_do_container():
    pod = modelos.reduzir_pod(por_nome(
        [p for p in amostra("orion-stg-pods") if p["status"]["phase"] == "Failed"],
        "fake-shop-migracao"))
    assert pod.estado == "Error" and pod.em_falha
    assert pod.motivo_da_falha.startswith("Error (código 1)")


def test_pronto_sem_verificacao_no_fake_shop():
    pod = modelos.reduzir_pod(por_nome(amostra("orion-stg-pods"), "fake-shop-5"))
    assert pod.prontos == "1/1"
    assert pod.sem_verificacao == ["web"]


def test_pronto_com_verificacao_no_kube_news():
    pod = modelos.reduzir_pod(por_nome(amostra("helio-stg-pods"), "kube-news-"))
    assert pod.sem_verificacao == []


def test_reducao_nao_guarda_o_que_a_tela_nao_mostra():
    bruto = {
        "metadata": {"name": "p", "annotations": {
            "kubectl.kubernetes.io/last-applied-configuration": "{\"env\": \"manifesto-aplicado\"}"}},
        "spec": {"containers": [{"name": "app", "env": [{"name": "SENHA", "value": "segredo-literal"}]}]},
        "status": {"phase": "Running"},
    }
    texto = repr(modelos.reduzir_pod(bruto))
    assert "segredo-literal" not in texto and "manifesto-aplicado" not in texto
    for bruto_deployment in amostra("orion-stg-deployments"):
        assert "last-applied" not in repr(modelos.reduzir_deployment(bruto_deployment))


# ---------------------------------------------------------------- deployments

def test_deployment_do_enunciado():
    deployment = modelos.reduzir_deployment({
        "kind": "Deployment", "metadata": {"name": "orion-web", "namespace": "orion-stg"},
        "spec": {"replicas": 3},
        "status": {"replicas": 3, "unavailableReplicas": 3,
                   "conditions": [{"type": "Available", "status": "False",
                                   "reason": "MinimumReplicasUnavailable"}]}})
    assert (deployment.prontas, deployment.desejadas) == (0, 3)
    assert deployment.abaixo and deployment.motivo == "MinimumReplicasUnavailable"


# ---------------------------------------------------------------- endpoints

def _service(nome, tipo="ClusterIP", seletor=True):
    return modelos.Service(nome=nome, tipo=tipo, portas="80/TCP", tem_seletor=seletor)


def test_service_do_enunciado_sem_campo_de_enderecos():
    fatia = modelos.reduzir_endpointslice({
        "kind": "EndpointSlice",
        "metadata": {"name": "nyx-api-abc", "labels": {"kubernetes.io/service-name": "nyx-api"}}})
    assert modelos.estado_do_endpoint(_service("nyx-api"), [fatia]).estado == modelos.SEM_ENDPOINT
    assert modelos.estado_do_endpoint(_service("nyx-api"), []).estado == modelos.SEM_ENDPOINT


def test_dual_stack_conta_o_pod_uma_vez():
    def fatia(endereco):
        return modelos.reduzir_endpointslice({
            "metadata": {"labels": {"kubernetes.io/service-name": "web"}},
            "endpoints": [{"addresses": [endereco], "conditions": {"ready": True},
                           "targetRef": {"kind": "Pod", "name": "web-1", "uid": "u-1"}}]})
    estado = modelos.estado_do_endpoint(_service("web"), [fatia("10.0.0.1"), fatia("fd00::1")])
    assert estado.estado == modelos.COM_ENDPOINT and estado.prontos == 1


def test_prontidao_ausente_conta_como_pronto():
    fatia = modelos.reduzir_endpointslice({
        "metadata": {"labels": {"kubernetes.io/service-name": "web"}},
        "endpoints": [{"addresses": ["10.0.0.1"]}]})
    assert modelos.estado_do_endpoint(_service("web"), [fatia]).estado == modelos.COM_ENDPOINT


def test_estados_de_endpoint_no_laboratorio():
    fatias = [modelos.reduzir_endpointslice(f) for f in amostra("cenarios-lab-endpointslices")]
    servicos = {s.nome: s for s in map(modelos.reduzir_service, amostra("cenarios-lab-services"))}
    estado = {nome: modelos.estado_do_endpoint(s, fatias).estado for nome, s in servicos.items()}
    assert estado["nunca-pronto"] == modelos.ENDPOINT_NAO_PRONTO
    assert estado["sem-pod"] == modelos.SEM_ENDPOINT
    assert estado["externo"] == modelos.NAO_SE_APLICA
    assert estado["sem-seletor"] == modelos.NAO_SE_APLICA
    assert estado["publicado-a-mao"] == modelos.COM_ENDPOINT


def test_slices_nao_lidos_viram_desconhecido():
    estado = modelos.estado_do_endpoint(_service("web"), None, "sem permissão")
    assert estado.estado == modelos.DESCONHECIDO
    assert estado.texto == "desconhecido (sem permissão)"


def test_external_name_nunca_desconhecido():
    estado = modelos.estado_do_endpoint(_service("x", tipo="ExternalName", seletor=False), None, "x")
    assert estado.estado == modelos.NAO_SE_APLICA


# ---------------------------------------------------------------- eventos

EVENTO_DO_ENUNCIADO = {
    "kind": "Event",
    "metadata": {"name": "nyx-api-6b7c9d4f8-4kq2m.185f2c1a", "namespace": "nyx-prod"},
    "involvedObject": {"kind": "Pod", "name": "nyx-api-6b7c9d4f8-4kq2m"},
    "type": "Warning", "reason": "BackOff",
    "message": "Back-off restarting failed container api", "count": 21,
    "firstTimestamp": "2026-08-07T03:24:11Z", "lastTimestamp": "2026-08-07T04:22:38Z",
}


def test_evento_do_enunciado():
    evento = modelos.reduzir_evento(EVENTO_DO_ENUNCIADO)
    assert evento.contagem == 21 and evento.objeto == "Pod/nyx-api-6b7c9d4f8-4kq2m"
    assert evento.quando == datetime(2026, 8, 7, 4, 22, 38, tzinfo=timezone.utc)


def test_evento_da_api_nova_no_laboratorio():
    evento = modelos.reduzir_evento(por_nome(amostra("cenarios-lab-events"), "evento-api-nova"))
    assert evento.contagem == 4
    assert evento.quando == datetime(2026, 9, 26, 20, 30, tzinfo=timezone.utc)


def test_evento_so_com_criacao():
    evento = modelos.reduzir_evento({"metadata": {"creationTimestamp": "2026-09-26T10:00:00Z"}})
    assert evento.contagem == 1
    assert evento.quando == datetime(2026, 9, 26, 10, 0, tzinfo=timezone.utc)


def test_ordena_antes_de_cortar():
    base = datetime(2026, 9, 26, tzinfo=timezone.utc)
    eventos = [modelos.Evento("Normal", "r", f"Pod/{i}", "", 1, base + timedelta(minutes=i))
               for i in range(250)]
    recentes, fora = modelos.eventos_recentes(list(reversed(eventos[::2])) + eventos[1::2])
    assert fora == 50
    assert [e.objeto for e in recentes[:3]] == ["Pod/249", "Pod/248", "Pod/247"]
    assert recentes[-1].objeto == "Pod/50"
