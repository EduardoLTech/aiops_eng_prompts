"""Subida da aplicação (PRD-0001 P1, P3, P21, P22, P27; design D7).

O servidor sobe por `make_server` em 127.0.0.1, sem `app.run` nem `flask run`, que leem
variáveis de ambiente e arquivos `.env` capazes de ligar o depurador ou mudar o endereço.
"""

import argparse
import contextlib
import io
import secrets
import sys
import warnings

PORTA_PADRAO = 8765


def main(argv=None):
    warnings.simplefilter("ignore")
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        return _main(argv)
    except KeyboardInterrupt:
        return 0
    except Exception as erro:  # defeito não previsto: uma linha, sem stack trace (P20)
        print(f"erro interno ao subir ({type(erro).__name__})", file=sys.stderr, flush=True)
        return 5


def _main(argv):
    from werkzeug.serving import make_server

    from . import console
    from .cliente import Cliente, silenciar_registros
    from .contexto import ErroDeSubida, carregar_contexto
    from .retrato import Retratista
    from .web import criar_app

    parametros = argparse.ArgumentParser(prog="dashboard-cluster",
                                         description="Retrato de um namespace, só leitura.")
    parametros.add_argument("--porta", type=int, default=PORTA_PADRAO)
    argumentos = parametros.parse_args(argv)
    silenciar_registros()

    try:
        contexto = carregar_contexto()
    except ErroDeSubida as erro:
        console.aviso(f"não subiu: {console.visivel(erro)}")
        return 2
    try:
        cliente = Cliente(contexto)
    except Exception as erro:
        console.aviso(f"não subiu: falha ao carregar a credencial do contexto "
                      f"{console.visivel(contexto.nome)} ({type(erro).__name__})")
        return 2

    chave = secrets.token_urlsafe(32)
    app = criar_app(contexto, Retratista(cliente), chave, argumentos.porta)
    try:
        # Com a porta ocupada, o Werkzeug imprime a mensagem do sistema e chama sys.exit(1)
        # por conta própria; a mensagem ao operador é a desta aplicação (P3).
        with contextlib.redirect_stderr(io.StringIO()):
            servidor = make_server("127.0.0.1", argumentos.porta, app, threaded=True)
    except (OSError, SystemExit):
        console.aviso(f"não subiu: a porta {argumentos.porta} está ocupada")
        return 2
    silenciar_registros()
    console.linha(f"contexto {console.visivel(contexto.nome)} · cluster "
                  f"{console.visivel(contexto.servidor)} · somente leitura")
    console.linha(f"abra http://127.0.0.1:{argumentos.porta}/?chave={chave}")
    servidor.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
