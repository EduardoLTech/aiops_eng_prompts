"""A tela e as camadas de segurança (specs seguranca-da-tela e atualizacao-e-avisos;
PRD-0001 P19–P26, I3, I6)."""

import re
from html.parser import HTMLParser
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from dashboard_cluster import leitura, modelos, retrato
from dashboard_cluster.web import CABECALHOS, criar_app

PORTA = 8765
DESTINO = f"127.0.0.1:{PORTA}"
CHAVE = "chave-de-teste-" + "x" * 30
COOKIE = f"retrato_{PORTA}"
HOSTIL = "<script>alert(1)</script> \x1b[2K ‮oiverni \" onmouseover=alert(2) x=\""

CONTEXTO = SimpleNamespace(nome="lab", servidor="https://127.0.0.1:6443", namespace="orion-stg",
                           usa_plugin=False, verifica_certificado=True)


def _lida(itens):
    return leitura.Desfecho(leitura.LIDA, itens=itens)


def _desfechos(**substituir):
    base = {
        "namespaces": _lida(["orion-stg", "helio-stg"]),
        "pods": _lida([modelos.Pod(nome=f"pod-{HOSTIL}", estado="Running", prontos="1/1",
                                   reinicios=0, criado_em=None, em_falha=True,
                                   motivo_da_falha=HOSTIL, ultimos_terminos=[HOSTIL])]),
        "deployments": _lida([modelos.Deployment("fake-shop", 1, 1, None)]),
        "services": _lida([modelos.Service("fake-shop", "ClusterIP", "80/TCP", True)]),
        "endpointslices": _lida([modelos.EndpointSlice("fake-shop", [("u1", True)])]),
        "eventos": _lida([modelos.Evento("Warning", HOSTIL, f"Pod/{HOSTIL}", HOSTIL, 3,
                                         datetime.now(timezone.utc))]),
    }
    base.update(substituir)
    return base


class _Retratista:
    def __init__(self, desfechos=None, erro=None):
        self.desfechos = desfechos or _desfechos()
        self.erro = erro
        self.chamadas = 0

    def retratar(self, namespace, com_namespaces=True):
        self.chamadas += 1
        self.com_namespaces = com_namespaces
        if self.erro:
            raise self.erro
        return retrato.montar(namespace, self.desfechos)


@pytest.fixture
def tela():
    def montar(retratista=None, contexto=CONTEXTO):
        retratista = retratista or _Retratista()
        app = criar_app(contexto, retratista, CHAVE, PORTA)
        cliente = app.test_client()
        cliente.set_cookie(COOKIE, CHAVE, domain="127.0.0.1")
        return cliente, retratista
    return montar


def _get(cliente, caminho="/", **cabecalhos):
    return cliente.get(caminho, headers={"Host": DESTINO, **cabecalhos})


def _anonimo():
    return criar_app(CONTEXTO, _Retratista(), CHAVE, PORTA).test_client()


# ---------------------------------------------------------------- chave de acesso

@pytest.mark.parametrize("site", [None, "none", "cross-site"])
def test_primeira_visita_vira_cookie_e_redireciona(site):
    retratista = _Retratista()
    cliente = criar_app(CONTEXTO, retratista, CHAVE, PORTA).test_client()
    extra = {"Sec-Fetch-Site": site} if site else {}
    resposta = _get(cliente, f"//outro.exemplo/?chave={CHAVE}&ns=helio-stg", **extra)
    assert resposta.status_code == 200
    html = resposta.get_data(as_text=True)
    assert '<meta http-equiv="refresh" content="0; url=/?ns=helio-stg">' in html.replace("&#39;", "")
    assert CHAVE not in html
    assert retratista.chamadas == 0
    cookie = resposta.headers["Set-Cookie"]
    assert cookie.startswith(f"{COOKIE}={CHAVE}")
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie and "Path=/" in cookie
    assert "Domain" not in cookie


@pytest.mark.parametrize("caminho", ["/", "/painel", "/static/tela.js", "/nao-existe"])
@pytest.mark.parametrize("chave", [None, "", "errada", "chave-da-subida-anterior"])
def test_sem_chave_valida_recusa_toda_rota(caminho, chave):
    retratista = _Retratista()
    cliente = criar_app(CONTEXTO, retratista, CHAVE, PORTA).test_client()
    if chave is not None:
        cliente.set_cookie(COOKIE, chave, domain="127.0.0.1")
    resposta = _get(cliente, caminho)
    assert resposta.status_code == 403
    assert resposta.get_data(as_text=True) == "acesso recusado\n"
    assert retratista.chamadas == 0


def test_chave_errada_no_endereco_recusa():
    retratista = _Retratista()
    cliente = criar_app(CONTEXTO, retratista, CHAVE, PORTA).test_client()
    assert _get(cliente, "/?chave=errada").status_code == 403
    assert retratista.chamadas == 0


def test_com_cookie_a_tela_abre(tela):
    cliente, retratista = tela()
    assert _get(cliente).status_code == 200
    assert _get(cliente, "/static/tela.js").status_code == 200
    assert retratista.chamadas == 1


# ---------------------------------------------------------------- destino e origem

@pytest.mark.parametrize("host", [
    "evil.example:8765", "localhost:8765", "localhost", "127.0.0.1:9999", "127.0.0.2:8765",
    "localhost.:8765", "foo.localhost:8765", "[::1]:8765", "127.0.0.1", "",
])
def test_outro_destino_recusado(tela, host):
    cliente, retratista = tela()
    assert cliente.get("/", headers={"Host": host}).status_code == 403
    assert retratista.chamadas == 0


def test_destino_original_ignorado(tela):
    cliente, _ = tela()
    resposta = cliente.get("/", headers={"Host": "evil.example:8765",
                                         "X-Forwarded-Host": DESTINO})
    assert resposta.status_code == 403
    resposta = _get(cliente, X_Forwarded_Host="evil.example")
    assert resposta.status_code == 200


@pytest.mark.parametrize("cabecalhos", [
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
    {"Origin": "http://localhost:3000"},
    {"Origin": "http://127.0.0.1:3000"},
    {"Origin": "null"},
])
def test_outra_origem_recusada(tela, cabecalhos):
    cliente, retratista = tela()
    assert _get(cliente, "/painel", **cabecalhos).status_code == 403
    assert retratista.chamadas == 0


@pytest.mark.parametrize("cabecalhos", [
    {"Sec-Fetch-Site": "same-origin"}, {"Sec-Fetch-Site": "none"},
    {"Origin": f"http://{DESTINO}"}, {},
])
def test_mesma_origem_aceita(tela, cabecalhos):
    cliente, _ = tela()
    assert _get(cliente, "/painel", **cabecalhos).status_code == 200


# ---------------------------------------------------------------- cabeçalhos

@pytest.mark.parametrize("caminho, cookie", [
    ("/", True), ("/painel", True), ("/static/tela.css", True), ("/nao-existe", True), ("/", False),
])
def test_cabecalhos_em_toda_resposta(tela, caminho, cookie):
    cliente, _ = tela() if cookie else (_anonimo(), None)
    resposta = _get(cliente, caminho)
    for nome, valor in CABECALHOS.items():
        assert resposta.headers.get(nome) == valor, (caminho, nome)
    assert "Access-Control-Allow-Origin" not in resposta.headers


def test_erro_interno_sem_stack_trace(tela):
    cliente, _ = tela(_Retratista(erro=ValueError("detalhe interno /caminho/secreto")))
    resposta = _get(cliente)
    assert resposta.status_code == 500
    texto = resposta.get_data(as_text=True)
    assert texto == "erro interno (ValueError)\n"
    assert resposta.headers["Content-Security-Policy"] == CABECALHOS["Content-Security-Policy"]


# ---------------------------------------------------------------- texto do cluster

def test_texto_hostil_aparece_literal(tela):
    cliente, _ = tela()
    html = _get(cliente).get_data(as_text=True)
    assert "<script>alert" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "\x1b" not in html and "‮" not in html
    assert "\\x1b[2K" in html and "\\u202e" in html
    assert 'onmouseover=alert(2) x="' not in html
    assert "&#34; onmouseover=alert(2) x=&#34;" in html
    assert re.search(r"<script(?! src=)", html) is None


def test_nenhum_script_embutido(tela):
    cliente, _ = tela()
    html = _get(cliente).get_data(as_text=True)
    assert re.findall(r"<script[^>]*>", html) == ['<script src="/static/tela.js" defer>']
    atributos = []

    class Coletor(HTMLParser):
        def handle_starttag(self, tag, attrs):
            atributos.extend(nome for nome, _ in attrs)

    Coletor().feed(html)
    assert not [a for a in atributos if a.startswith("on") or a == "style"]
    assert "onmouseover" not in atributos


# ---------------------------------------------------------------- avisos

def test_nao_lido_nunca_aparece_vazio(tela):
    negado = leitura.Desfecho(leitura.NEGADA, motivo="sem permissão")
    cliente, _ = tela(_Retratista(_desfechos(deployments=negado, endpointslices=negado,
                                             namespaces=negado)))
    html = _get(cliente).get_data(as_text=True)
    assert "sem permissão para listar deployments em orion-stg" in html
    assert "Nenhum deployment" not in html
    assert "desconhecido (sem permissão)" in html
    assert "A lista de namespaces não está disponível para esta credencial" in html
    assert 'name="ns"' in html and 'type="text"' in html
    assert '<button type="submit" id="abrir-namespace">' in html  # Enter só envia com botão de envio


def test_credencial_fixa_pede_renovar_e_reiniciar(tela):
    recusada = leitura.Desfecho(leitura.CREDENCIAL, motivo="credencial recusada")
    cliente, _ = tela(_Retratista({n: recusada for n in _desfechos()}))
    html = _get(cliente).get_data(as_text=True)
    assert "credencial do contexto foi recusada" in html
    assert "Renove a credencial por fora e reinicie a aplicação." in html
    assert "Nenhum pod" not in html


def test_cluster_sem_resposta_sem_retrato_anterior(tela):
    sem = leitura.Desfecho(leitura.SEM_RESPOSTA, motivo="cluster sem resposta")
    cliente, _ = tela(_Retratista({n: sem for n in _desfechos()}))
    html = _get(cliente).get_data(as_text=True)
    assert "O cluster do contexto não respondeu" in html
    assert "pods não lidos: cluster sem resposta" in html


def test_certificado_nao_verificado_avisado(tela):
    contexto = SimpleNamespace(**{**CONTEXTO.__dict__, "verifica_certificado": False})
    cliente, _ = tela(contexto=contexto)
    assert "identidade do cluster não está sendo verificada" in _get(cliente).get_data(as_text=True)


def test_cabecalho_mostra_destino(tela):
    cliente, _ = tela()
    html = _get(cliente, "/?ns=orion-stg").get_data(as_text=True)
    for trecho in ("lab", "https://127.0.0.1:6443", "orion-stg", "somente leitura"):
        assert trecho in html


def test_namespace_invalido_nao_consulta():
    retratista = SimpleNamespace(chamadas=0)
    from dashboard_cluster.retrato import Retratista

    real = Retratista(cliente=None)
    resultado = real.retratar("../secrets")
    assert resultado.erro_de_namespace
    assert retratista.chamadas == 0


# ---------------------------------------------------------------- modelos de página

def test_modelos_de_pagina_so_com_escape():
    pasta = Path(__file__).parent.parent / "dashboard_cluster" / "templates"
    for arquivo in pasta.iterdir():
        assert arquivo.suffix == ".html", arquivo.name
        texto = arquivo.read_text(encoding="utf-8")
        assert "|safe" not in texto and "Markup" not in texto, arquivo.name
        assert "autoescape" not in texto, arquivo.name
        assert re.search(r"=\{\{", texto) is None, f"atributo sem aspas em {arquivo.name}"


def test_atualizacao_periodica_nao_pede_a_lista_de_namespaces(tela):
    cliente, retratista = tela()
    _get(cliente, "/painel?ns=orion-stg")
    assert retratista.com_namespaces is False
    _get(cliente, "/?ns=orion-stg")
    assert retratista.com_namespaces is True


def test_busca_de_eventos_casa_com_o_nome_e_nao_com_o_tipo(tela):
    evento = modelos.Evento("Normal", "Pulled", "Pod/fake-shop-1", "ok", 1, None)
    cliente, _ = tela(_Retratista(_desfechos(eventos=_lida([evento]))))
    html = _get(cliente, "/painel?ns=orion-stg").get_data(as_text=True)
    assert 'data-nome="fake-shop-1"' in html and 'data-nome="Pod/' not in html
