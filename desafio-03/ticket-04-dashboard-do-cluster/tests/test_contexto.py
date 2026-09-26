"""Contexto corrente, não subir sem contexto utilizável, kubeconfig intocado (PRD-0001 P1–P3, I5)."""

import pytest

from dashboard_cluster.cliente import Cliente
from dashboard_cluster.contexto import ErroDeSubida, carregar_contexto
from tests.conftest import KUBECONFIG_VALIDO


def test_contexto_corrente(kubeconfig):
    kubeconfig(KUBECONFIG_VALIDO)
    contexto = carregar_contexto()
    assert contexto.nome == "lab"
    assert contexto.servidor == "https://127.0.0.1:6443"
    assert contexto.namespace == "orion-stg"
    assert contexto.usa_plugin is False
    assert contexto.verifica_certificado is False


def test_namespace_padrao_quando_o_contexto_nao_define(kubeconfig):
    kubeconfig(KUBECONFIG_VALIDO.replace(", namespace: orion-stg", ""))
    assert carregar_contexto().namespace == "default"


def test_varios_arquivos_em_kubeconfig(tmp_path, monkeypatch):
    primeiro = tmp_path / "a.yaml"
    primeiro.write_text(KUBECONFIG_VALIDO.replace("current-context: lab", 'current-context: ""'),
                        encoding="utf-8")
    segundo = tmp_path / "b.yaml"
    segundo.write_text(KUBECONFIG_VALIDO.replace("name: lab", "name: outro")
                       .replace("current-context: lab", "current-context: outro"),
                       encoding="utf-8")
    from kubernetes.config.kube_config import ENV_KUBECONFIG_PATH_SEPARATOR as separador
    monkeypatch.setenv("KUBECONFIG", f"{primeiro}{separador}{segundo}")
    assert carregar_contexto().nome == "outro"


@pytest.mark.parametrize("alteracao, trecho", [
    (lambda t: t.replace("current-context: lab", 'current-context: ""'), "sem contexto corrente"),
    (lambda t: t.replace("current-context: lab", "current-context: sumiu"), "não existe"),
    (lambda t: t.replace("{cluster: c,", "{cluster: nenhum,"), "cluster que não existe"),
    (lambda t: t.replace("user: u,", "user: ninguem,"), "usuário que não existe"),
    (lambda t: t.replace('{token: "token-de-teste-123"}',
                         "{exec: {apiVersion: client.authentication.k8s.io/v1, "
                         "command: plugin-que-nao-existe-xyz}}"), "plugin de autenticação"),
])
def test_nao_sobe_sem_contexto_utilizavel(kubeconfig, alteracao, trecho):
    caminho = kubeconfig(alteracao(KUBECONFIG_VALIDO))
    with pytest.raises(ErroDeSubida) as erro:
        carregar_contexto()
    assert trecho in str(erro.value)
    assert str(caminho) not in str(erro.value)
    assert "token-de-teste-123" not in str(erro.value)


def test_kubeconfig_ausente(tmp_path, monkeypatch):
    monkeypatch.setenv("KUBECONFIG", str(tmp_path / "nao-existe.yaml"))
    with pytest.raises(ErroDeSubida, match="não encontrado"):
        carregar_contexto()


def test_kubeconfig_ilegivel(kubeconfig):
    kubeconfig("isto: [nao e yaml valido")
    with pytest.raises(ErroDeSubida, match="ilegível"):
        carregar_contexto()


def test_kubeconfig_nao_e_alterado(kubeconfig):
    caminho = kubeconfig(KUBECONFIG_VALIDO)
    antes = caminho.read_bytes()
    cliente = Cliente(carregar_contexto())
    cliente.montar()
    assert caminho.read_bytes() == antes
