"""A tela: checagens de toda requisição, cabeçalhos de toda resposta e as rotas
(spec seguranca-da-tela; ADR 002, ADR 010; design D5, D6).
"""

import hmac
import logging
from datetime import datetime, timezone
from urllib.parse import urlencode

from flask import Flask, Response, render_template, request
from werkzeug.exceptions import HTTPException

from . import console

CABECALHOS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
}

_ORIGENS_DO_NAVEGADOR = frozenset({"same-origin", "none"})


def _idade(momento, agora=None):
    if momento is None:
        return "?"
    segundos = int(((agora or datetime.now(timezone.utc)) - momento).total_seconds())
    if segundos < 60:
        return f"{max(segundos, 0)}s"
    if segundos < 3600:
        return f"{segundos // 60}min"
    if segundos < 86400:
        return f"{segundos // 3600}h"
    return f"{segundos // 86400}d"


def _recusa(motivo):
    console.aviso(f"requisição recusada ({motivo}): {console.visivel(request.path)}")
    return Response("acesso recusado\n", status=403, mimetype="text/plain")


def criar_app(contexto, retratista, chave, porta):
    app = Flask(__name__)
    app.logger.disabled = True
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    app.jinja_env.filters["visivel"] = console.visivel
    app.jinja_env.filters["idade"] = _idade

    destino = f"127.0.0.1:{porta}"
    origem = f"http://{destino}"
    cookie = f"retrato_{porta}"

    @app.before_request
    def conferir_requisicao():
        if request.headers.get("Host", "") != destino:
            return _recusa("destino")

        # Primeira visita: a chave no endereço é a prova de quem abriu, venha a navegação de
        # onde vier (um link clicado em outra aplicação chega marcado como de outro site).
        # A resposta não é um 303: o redirecionamento herdaria a marca de outro site da
        # navegação original e o navegador não mandaria o cookie SameSite=Strict. Uma página
        # mínima com meta refresh faz a navegação seguinte partir da própria origem.
        na_url = request.args.get("chave")
        if na_url is not None:
            if not hmac.compare_digest(na_url.encode(), chave.encode()):
                return _recusa("chave")
            resto = [(k, v) for k, v in request.args.items(multi=True) if k != "chave"]
            limpo = "/" + (f"?{urlencode(resto)}" if resto else "")
            resposta = Response(render_template("entrar.html", destino=limpo), mimetype="text/html")
            resposta.set_cookie(cookie, chave, httponly=True, samesite="Strict", path="/")
            return resposta

        site = request.headers.get("Sec-Fetch-Site")
        if site is not None and site not in _ORIGENS_DO_NAVEGADOR:
            return _recusa(f"origem: Sec-Fetch-Site={console.visivel(site)}")
        vinda_de = request.headers.get("Origin")
        if vinda_de is not None and vinda_de != origem:
            return _recusa(f"origem: Origin={console.visivel(vinda_de)}")
        no_cookie = request.cookies.get(cookie, "")
        if not hmac.compare_digest(no_cookie.encode(), chave.encode()):
            return _recusa("chave")
        return None

    @app.after_request
    def acrescentar_cabecalhos(resposta):
        resposta.headers.update(CABECALHOS)
        return resposta

    def _namespace():
        return request.args.get("ns") or contexto.namespace

    def _dados(retrato):
        return {"contexto": contexto, "retrato": retrato, "agora": datetime.now(timezone.utc),
                "busca": request.args.get("busca", "")}

    @app.get("/")
    def pagina():
        return render_template("pagina.html", **_dados(retratista.retratar(_namespace())))

    @app.get("/painel")
    def painel():
        return render_template("painel.html",
                               **_dados(retratista.retratar(_namespace(), com_namespaces=False)))

    @app.errorhandler(404)
    def nao_encontrado(_erro):
        return Response("não encontrado\n", status=404, mimetype="text/plain")

    @app.errorhandler(Exception)
    def erro_interno(erro):
        if isinstance(erro, HTTPException):
            return Response(f"{erro.code}\n", status=erro.code, mimetype="text/plain")
        console.aviso(f"erro interno ({type(erro).__name__})")
        return Response(f"erro interno ({type(erro).__name__})\n", status=500,
                        mimetype="text/plain")

    return app
