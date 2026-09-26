"""Contexto corrente do kubeconfig (PRD-0001 P1–P3, I5; ADR 003).

O kubeconfig é localizado como o `kubectl` o localiza e lido uma vez, na subida. As mensagens
de erro são da aplicação: as do carregador do cliente trazem o caminho do arquivo (P25).
"""

import os
import shutil
from dataclasses import dataclass

from kubernetes.config import kube_config

_ARQUIVO_PADRAO = os.path.join("~", ".kube", "config")


class ErroDeSubida(Exception):
    """A aplicação não sobe; a mensagem é uma linha para o operador (P3)."""


@dataclass(frozen=True)
class Contexto:
    nome: str
    servidor: str
    namespace: str
    usa_plugin: bool
    verifica_certificado: bool
    arquivos: str


def _arquivos_do_kubeconfig():
    variavel = os.environ.get("KUBECONFIG", "")
    separador = kube_config.ENV_KUBECONFIG_PATH_SEPARATOR
    caminhos = [c for c in variavel.split(separador) if c] if variavel else [_ARQUIVO_PADRAO]
    existentes = [c for c in caminhos if os.path.isfile(os.path.expanduser(c))]
    if not existentes:
        raise ErroDeSubida(
            "kubeconfig não encontrado: defina KUBECONFIG ou crie o arquivo padrão do usuário"
        )
    return separador.join(existentes)


def _simples(valor):
    """O merger devolve ConfigNode dentro das listas; a leitura usa dicts e listas simples."""
    valor = getattr(valor, "value", valor)
    if isinstance(valor, dict):
        return {chave: _simples(v) for chave, v in valor.items()}
    if isinstance(valor, list):
        return [_simples(v) for v in valor]
    return valor


def _por_nome(itens, nome):
    for item in itens or []:
        if item.get("name") == nome:
            return item
    return None


def carregar_contexto():
    """Lê o kubeconfig e devolve o contexto corrente, ou levanta ErroDeSubida."""
    arquivos = _arquivos_do_kubeconfig()
    try:
        configuracao = kube_config.KubeConfigMerger(arquivos).config
    except Exception as erro:
        raise ErroDeSubida(f"kubeconfig ilegível ({type(erro).__name__})") from None
    if configuracao is None:
        raise ErroDeSubida("kubeconfig ilegível ou vazio")
    configuracao = _simples(configuracao)

    nome = configuracao.get("current-context") or ""
    if not nome:
        raise ErroDeSubida("kubeconfig sem contexto corrente: defina o contexto corrente")
    entrada = _por_nome(configuracao.get("contexts"), nome)
    if entrada is None:
        raise ErroDeSubida(f"o contexto corrente {nome!r} não existe no kubeconfig")
    contexto = entrada.get("context") or {}
    cluster = _por_nome(configuracao.get("clusters"), contexto.get("cluster"))
    if cluster is None:
        raise ErroDeSubida(f"o contexto {nome!r} aponta para um cluster que não existe no kubeconfig")
    usuario = _por_nome(configuracao.get("users"), contexto.get("user"))
    if usuario is None:
        raise ErroDeSubida(f"o contexto {nome!r} aponta para um usuário que não existe no kubeconfig")

    dados_do_cluster = cluster.get("cluster") or {}
    dados_do_usuario = usuario.get("user") or {}
    plugin = dados_do_usuario.get("exec")
    if plugin and not shutil.which(str(plugin.get("command", ""))):
        raise ErroDeSubida(
            f"o plugin de autenticação do contexto {nome!r} não foi encontrado nesta máquina"
        )
    servidor = dados_do_cluster.get("server")
    if not servidor:
        raise ErroDeSubida(f"o cluster do contexto {nome!r} não tem endereço")

    return Contexto(
        nome=nome,
        servidor=servidor,
        namespace=contexto.get("namespace") or "default",
        usa_plugin=bool(plugin),
        verifica_certificado=not dados_do_cluster.get("insecure-skip-tls-verify", False),
        arquivos=arquivos,
    )
