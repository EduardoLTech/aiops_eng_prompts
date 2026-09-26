"""Subida real do processo (PRD-0001 P3, P21, P22, P24, P25, P27).

Estes testes sobem a aplicação como processo separado, com um kubeconfig que aponta para um
cluster inexistente: a tela sobe, as listagens falham, e o que interessa é o que o processo
escuta e escreve.
"""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

from tests.conftest import KUBECONFIG_VALIDO

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ip_da_maquina():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return None


def _subir(kubeconfig, porta, ambiente_extra=None):
    ambiente = {**os.environ, "KUBECONFIG": str(kubeconfig), **(ambiente_extra or {})}
    return subprocess.Popen([sys.executable, "-m", "dashboard_cluster", "--porta", str(porta)],
                            cwd=PASTA, env=ambiente, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)


def _esperar_linha(processo):
    for _ in range(100):
        linha = processo.stdout.readline().decode("utf-8")
        if "abra http" in linha:
            return linha
    raise AssertionError("a aplicação não imprimiu o endereço")


def _encerrar(processo):
    processo.terminate()
    saida, erro = processo.communicate(timeout=10)
    return saida.decode("utf-8", "replace"), erro.decode("utf-8", "replace")


@pytest.fixture
def arquivo_kubeconfig(tmp_path):
    caminho = tmp_path / "kubeconfig.yaml"
    caminho.write_text(KUBECONFIG_VALIDO.replace("127.0.0.1:6443", "127.0.0.1:9"),
                       encoding="utf-8")
    return caminho


def _pedir(url, cabecalhos=None):
    requisicao = urllib.request.Request(url, headers=cabecalhos or {})
    try:
        with urllib.request.urlopen(requisicao, timeout=15) as resposta:
            return resposta.status, resposta.read().decode("utf-8"), resposta.headers
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read().decode("utf-8"), erro.headers


def test_ambiente_nao_liga_depuracao_nem_muda_endereco(arquivo_kubeconfig):
    porta = _porta_livre()
    processo = _subir(arquivo_kubeconfig, porta, {
        "FLASK_DEBUG": "1", "FLASK_RUN_HOST": "0.0.0.0", "FLASK_ENV": "development",
        "WERKZEUG_DEBUG_PIN": "off"})
    try:
        linha = _esperar_linha(processo)
        assert f"http://127.0.0.1:{porta}/?chave=" in linha
        chave = re.search(r"chave=(\S+)", linha).group(1)
        assert len(chave) >= 43  # 32 bytes em base64 de URL

        ip = _ip_da_maquina()
        if ip and ip != "127.0.0.1":
            with pytest.raises(OSError):
                socket.create_connection((ip, porta), timeout=2).close()

        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
        entrada = opener.open(f"http://127.0.0.1:{porta}/?chave={chave}&ns=orion-stg", timeout=20)
        assert 'url=/?ns=orion-stg' in entrada.read().decode("utf-8")
        resposta = opener.open(f"http://127.0.0.1:{porta}/?ns=orion-stg", timeout=20)
        assert resposta.status == 200
        html = resposta.read().decode("utf-8")
        assert "não respondeu" in html
        assert "Werkzeug Debugger" not in html and "__debugger__" not in html
        for tentativa in ("/?__debugger__=yes&cmd=resource&f=style.css", "/console"):
            status, corpo, _ = _pedir(f"http://127.0.0.1:{porta}{tentativa}",
                                      {"Host": f"127.0.0.1:{porta}"})
            assert status == 403 and "Debugger" not in corpo
        status, _, _ = _pedir(f"http://127.0.0.1:{porta}/%1Bpainel",
                              {"Host": f"127.0.0.1:{porta}"})
        assert status == 403
    finally:
        saida, erro = _encerrar(processo)
    todo = saida + erro + linha
    assert todo.count(chave) == 1, "a chave só aparece na linha de subida"
    assert "token-de-teste-123" not in todo and "Authorization" not in todo
    assert str(arquivo_kubeconfig) not in todo
    assert "Traceback" not in todo
    assert "\x1b" not in erro and "\\x1b" in erro


def test_porta_ocupada_nao_sobe(arquivo_kubeconfig):
    with socket.socket() as ocupante:
        ocupante.bind(("127.0.0.1", 0))
        ocupante.listen()
        porta = ocupante.getsockname()[1]
        processo = _subir(arquivo_kubeconfig, porta)
        saida, erro = processo.communicate(timeout=30)
    assert processo.returncode == 2
    assert f"a porta {porta} está ocupada" in erro.decode("utf-8")
    assert b"chave=" not in saida


def test_sem_contexto_nao_sobe(tmp_path):
    caminho = tmp_path / "k.yaml"
    caminho.write_text(KUBECONFIG_VALIDO.replace("current-context: lab", 'current-context: ""'),
                       encoding="utf-8")
    processo = _subir(caminho, _porta_livre())
    saida, erro = processo.communicate(timeout=30)
    erro = erro.decode("utf-8")
    assert processo.returncode == 2
    assert erro.strip().count("\n") == 0 and "defina o contexto corrente" in erro
    assert "Traceback" not in erro and str(caminho) not in erro
    assert saida == b""
