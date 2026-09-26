"""Cliente da API com as obrigações do ADR 003 (design D3, D4).

Um único `ApiClient`, montado aqui, com a guarda do ADR 006 no `rest_client`. Recarregar a
credencial do plugin é montar tudo de novo: um carregador novo executa o plugin de novo. A
guarda recebe o servidor lido na subida, não o da releitura: se o kubeconfig for editado com a
aplicação no ar, a leitura não muda de destino por trás do cabeçalho (P2).
"""

import logging

from kubernetes import client
from kubernetes.config import kube_config
from urllib3.util.retry import Retry

from .guarda import ClienteRestGuardado

AGENTE_DE_USUARIO = "dashboard-cluster/0.1.0"
TEMPO_LIMITE = (3, 5)  # conexão, leitura (PRD-0001 P17: aviso em até 10 s)

_REGISTROS_SILENCIADOS = ("kubernetes", "urllib3", "werkzeug")


def silenciar_registros():
    """Bibliotecas em nível de depuração escrevem cabeçalho de autenticação e corpo (P25, P27)."""
    for nome in _REGISTROS_SILENCIADOS:
        logging.getLogger(nome).setLevel(logging.WARNING)


class Cliente:
    def __init__(self, contexto):
        self.contexto = contexto
        self.api = None
        self.montar()

    def montar(self):
        configuracao = client.Configuration()
        kube_config.load_kube_config(
            config_file=self.contexto.arquivos,
            context=self.contexto.nome,
            client_configuration=configuracao,
            persist_config=False,
        )
        configuracao.debug = False
        configuracao.retries = Retry(total=0, redirect=0, raise_on_redirect=True)
        api = client.ApiClient(configuracao)
        api.rest_client = ClienteRestGuardado(configuracao, self.contexto.servidor)
        api.user_agent = AGENTE_DE_USUARIO
        anterior, self.api = self.api, api
        self.core = client.CoreV1Api(api)
        self.apps = client.AppsV1Api(api)
        self.discovery = client.DiscoveryV1Api(api)
        if anterior is not None:
            anterior.close()
        silenciar_registros()
