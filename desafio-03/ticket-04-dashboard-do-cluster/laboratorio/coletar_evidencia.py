"""Coleta a evidência do dashboard contra o kind metacortex-lab (tarefa 6.1–6.2).

Sobe a aplicação em várias instâncias, uma por cenário, com os kubeconfigs de
`kubeconfigs.sh`; navega com Chrome headless (Playwright, canal "chrome"); provoca as falhas
(nó parado, endereço que não responde, token vencido, contexto restrito); e confere depois a
auditoria do apiserver, o kubeconfig e a ausência da credencial em tudo que foi capturado.

Uso (na pasta do ticket, com o Docker e o kind rodando):
    .venv/Scripts/python laboratorio/coletar_evidencia.py
Demora uns 15 minutos: o cenário de credencial vencida espera o token de 10 min vencer.

Grava em `evidencia/`. Tudo que sai de lá é conferido antes contra os tokens e os caminhos dos
kubeconfigs; a chave de acesso da sessão é substituída por `<chave-da-sessao>` depois de
conferida.
"""

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

TICKET = Path(__file__).resolve().parent.parent
EVIDENCIA = TICKET / "evidencia"
KUBECONFIGS = Path.home() / ".kube" / "dashboard-lab"
ADMIN = "kind-metacortex-lab"
NO = "metacortex-lab-control-plane"
PYTHON = sys.executable
USUARIOS = {"system:serviceaccount:dashboard-lab:dashboard-app",
            "system:serviceaccount:dashboard-lab:dashboard-restrito"}
RECURSOS = {"namespaces", "pods", "services", "events", "deployments", "endpointslices"}
AGENTE = "dashboard-cluster/0.1.0"

def _bash():
    """No Windows, criar o processo `bash` acha primeiro o do WSL (a pasta do sistema vem antes
    do PATH); os scripts são para o bash do Git, que `shutil.which` acha pelo PATH."""
    caminho = shutil.which("bash")
    if caminho and "system32" not in caminho.lower():
        return caminho
    return "bash"


BASH = _bash()
notas = []
processos = []
CHAVES = {}


def nota(texto):
    linha = f"[{datetime.now(timezone.utc):%H:%M:%S}Z] {texto}"
    print(linha, flush=True)
    notas.append(linha)


def rodar(*comando, entrada=None, verificar=True):
    resultado = subprocess.run(comando, input=entrada, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
    if verificar and resultado.returncode != 0:
        raise RuntimeError(f"{comando[:3]} falhou: {resultado.stderr[-400:]}")
    return resultado


def kubectl(*argumentos, entrada=None, verificar=True):
    return rodar("kubectl", "--context", ADMIN, *argumentos, entrada=entrada, verificar=verificar)


def sha(caminho):
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()


# ---------------------------------------------------------------- instâncias da aplicação

class Instancia:
    def __init__(self, nome, kubeconfig, porta, ambiente=None):
        self.nome, self.porta = nome, porta
        self.saida = EVIDENCIA / f"console-{nome}.txt"
        self.erro = EVIDENCIA / f"console-{nome}-erro.txt"
        env = {**os.environ, "KUBECONFIG": str(kubeconfig), **(ambiente or {})}
        self.processo = subprocess.Popen(
            [PYTHON, "-m", "dashboard_cluster", "--porta", str(porta)], cwd=TICKET, env=env,
            stdout=open(self.saida, "wb"), stderr=open(self.erro, "wb"))
        processos.append(self.processo)
        for _ in range(100):
            texto = self.saida.read_text(encoding="utf-8", errors="replace")
            achado = re.search(r"abra (http://\S+)", texto)
            if achado:
                self.endereco = achado.group(1)
                self.chave = self.endereco.split("chave=", 1)[1]
                CHAVES[nome] = self.chave
                return
            if self.processo.poll() is not None:
                raise RuntimeError(f"{nome} não subiu: {self.erro.read_text(errors='replace')}")
            time.sleep(0.1)
        raise RuntimeError(f"{nome} não imprimiu o endereço")

    def base(self):
        return f"http://127.0.0.1:{self.porta}"

    def parar(self):
        self.processo.terminate()
        self.processo.wait(timeout=10)


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def entrar(pagina, instancia, namespace):
    pagina.goto(f"{instancia.endereco}&ns={namespace}")
    pagina.wait_for_url(re.compile(r"/\?ns="), timeout=15000)
    pagina.wait_for_selector("#painel", timeout=30000)


def capturar(pagina, nome, pagina_inteira=True):
    pagina.screenshot(path=str(EVIDENCIA / f"{nome}.png"), full_page=pagina_inteira)
    (EVIDENCIA / f"{nome}.html").write_text(pagina.content(), encoding="utf-8")


def texto_do_painel(pagina):
    return pagina.inner_text("#painel")


def esperar_texto(pagina, trecho, limite):
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite:
        if trecho in pagina.inner_text("body"):
            return time.monotonic() - inicio
        time.sleep(0.2)
    return None


# ---------------------------------------------------------------- preparação

def preparar():
    # O README da pasta é escrito à mão, a partir do resultado: só a evidência gerada é refeita.
    EVIDENCIA.mkdir(exist_ok=True)
    for arquivo in EVIDENCIA.iterdir():
        if arquivo.name != "README.md":
            shutil.rmtree(arquivo) if arquivo.is_dir() else arquivo.unlink()
    rodar(BASH, (TICKET / "laboratorio" / "kubeconfigs.sh").as_posix(), KUBECONFIGS.as_posix())
    nota("kubeconfigs gerados (token de 24 h e token de 10 min)")
    carga()


def carga():
    """Namespace no tamanho de P14: 300 pods (pendentes, sem consumir o nó), 100 deployments
    com 0 réplicas, 100 services e 250 eventos."""
    if kubectl("get", "namespace", "carga-lab", verificar=False).returncode == 0:
        return
    documentos = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "carga-lab"}}]
    for i in range(300):
        documentos.append({"apiVersion": "v1", "kind": "Pod",
                           "metadata": {"name": f"pod-{i:03d}", "namespace": "carga-lab"},
                           "spec": {"nodeSelector": {"laboratorio/inexistente": "sim"},
                                    "containers": [{"name": "c", "image": "busybox:1.37"}]}})
    for i in range(100):
        documentos.append({"apiVersion": "apps/v1", "kind": "Deployment",
                           "metadata": {"name": f"deploy-{i:03d}", "namespace": "carga-lab"},
                           "spec": {"replicas": 0, "selector": {"matchLabels": {"d": str(i)}},
                                    "template": {"metadata": {"labels": {"d": str(i)}},
                                                 "spec": {"containers": [
                                                     {"name": "c", "image": "busybox:1.37"}]}}}})
        documentos.append({"apiVersion": "v1", "kind": "Service",
                           "metadata": {"name": f"svc-{i:03d}", "namespace": "carga-lab"},
                           "spec": {"selector": {"d": str(i)}, "ports": [{"port": 80}]}})
    for i in range(250):
        momento = f"2026-09-26T{10 + i // 60:02d}:{i % 60:02d}:00Z"
        documentos.append({"apiVersion": "v1", "kind": "Event",
                           "metadata": {"name": f"evento-{i:03d}", "namespace": "carga-lab"},
                           "involvedObject": {"kind": "Pod", "name": f"pod-{i % 300:03d}",
                                              "namespace": "carga-lab"},
                           "reason": "Carga", "message": f"evento {i}", "type": "Normal",
                           "count": 1, "firstTimestamp": momento, "lastTimestamp": momento,
                           "source": {"component": "laboratorio"}})
    lista = {"apiVersion": "v1", "kind": "List", "items": documentos}
    kubectl("apply", "--server-side", "-f", "-", entrada=json.dumps(lista))
    nota("namespace carga-lab criado: 300 pods, 100 deployments, 100 services, 250 eventos")


# ---------------------------------------------------------------- cenários

def cenario_retrato(pagina, app, resultado):
    for numero, namespace in (("01", "orion-stg"), ("02", "helio-stg"), ("03", "cenarios-lab")):
        entrar(pagina, app, namespace)
        capturar(pagina, f"{numero}-retrato-{namespace}")
    texto = texto_do_painel(pagina)
    resultado["retrato"] = {
        "cenarios_imagem_inexistente": "ImagePullBackOff" in texto or "ErrImagePull" in texto,
        "cenarios_oomkilled": "OOMKilled, código 137" in texto,
        "cenarios_nao_agendavel": "Unschedulable" in texto,
        "cenarios_estados_de_endpoint": all(e in texto for e in (
            "com endpoint", "endpoint não pronto", "sem endpoint", "não se aplica")),
    }
    entrar(pagina, app, "orion-stg")
    resultado["retrato"]["fake_shop_pronto_sem_verificacao"] = (
        "pronto sem verificação: o processo subiu" in texto_do_painel(pagina))


def cenario_busca_e_atualizacao(pagina, app, resultado):
    entrar(pagina, app, "cenarios-lab")
    pagina.fill("#busca", "nunca")
    visiveis = pagina.eval_on_selector_all("tr[data-nome]", "l => l.filter(r => !r.hidden).length")
    capturar(pagina, "04-busca")
    antes = pagina.inner_text(".situacao")
    kubectl("-n", "cenarios-lab", "scale", "deployment/nunca-pronto", "--replicas=2")
    inicio = time.monotonic()
    segundos = None
    while time.monotonic() - inicio < 30:
        if "0/2" in pagina.inner_text("section[data-painel=deployments]"):
            segundos = time.monotonic() - inicio
            break
        time.sleep(0.5)
    depois_visiveis = pagina.eval_on_selector_all("tr[data-nome]",
                                                  "l => l.filter(r => !r.hidden).length")
    capturar(pagina, "05-mudanca-acompanhada")
    kubectl("-n", "cenarios-lab", "scale", "deployment/nunca-pronto", "--replicas=1")
    resultado["atualizacao"] = {
        "linhas_visiveis_com_busca": visiveis,
        "busca_mantida_apos_atualizar": depois_visiveis >= 1 and pagina.input_value("#busca") == "nunca",
        "retrato_antes": antes, "retrato_depois": pagina.inner_text(".situacao"),
        "segundos_ate_a_mudanca_aparecer": round(segundos, 1) if segundos else None,
        "limite_P15_s": 15,
    }


def cenario_namespace_grande(pagina, app, resultado):
    entrar(pagina, app, "orion-stg")
    inicio = time.monotonic()
    pagina.goto(f"{app.base()}/?ns=carga-lab")
    pagina.wait_for_selector("section[data-painel=eventos]")
    carga_s = time.monotonic() - inicio
    busca_ms = pagina.evaluate("""() => {
        const b = document.getElementById('busca'); const t0 = performance.now();
        b.value = 'pod-15'; b.dispatchEvent(new Event('input'));
        return performance.now() - t0; }""")
    capturar(pagina, "06-namespace-grande")
    texto = texto_do_painel(pagina)
    resultado["namespace_grande"] = {
        "segundos_ate_a_tela_completa": round(carga_s, 2), "limite_P14_s": 5,
        "ms_da_busca_por_tecla": round(busca_ms, 1), "limite_P14_ms": 1000,
        "aviso_de_eventos_fora": "50 ficaram de fora" in texto,
    }


def cenario_cluster_desligado(pagina, app, resultado):
    entrar(pagina, app, "orion-stg")
    rodar("docker", "stop", NO)
    nota("nó do kind parado")
    inicio = time.monotonic()
    pagina.goto(f"{app.base()}/?ns=orion-stg")
    ate_aviso = esperar_texto(pagina, "cluster sem resposta", 15)
    ate_aviso = None if ate_aviso is None else time.monotonic() - inicio
    capturar(pagina, "07-cluster-desligado")
    marcado = "Retrato de há" in pagina.inner_text("#painel")
    rodar("docker", "start", NO)
    religado = time.monotonic()
    nota("nó do kind religado; a tela segue se atualizando sozinha a cada 10 s")
    volta = None
    while time.monotonic() - religado < 120:
        if "sem resposta" not in pagina.inner_text("#painel"):
            volta = time.monotonic() - religado
            break
        time.sleep(1)
    capturar(pagina, "08-cluster-de-volta")
    resultado["cluster_desligado"] = {
        "segundos_da_tentativa_ate_o_aviso": round(ate_aviso, 1) if ate_aviso else None,
        "limite_P17_s": 10,
        "retrato_anterior_marcado_com_idade": marcado,
        "segundos_do_docker_start_ate_o_aviso_sair_sozinho": round(volta, 1) if volta else None,
    }


def cenario_endereco_sem_resposta(navegador, resultado):
    instancia = Instancia("sem-resposta", KUBECONFIGS / "sem-resposta.yaml", porta_livre())
    pagina = navegador.new_page()
    inicio = time.monotonic()
    entrar(pagina, instancia, "orion-stg")
    segundos = time.monotonic() - inicio
    capturar(pagina, "09-endereco-sem-resposta")
    resultado["endereco_sem_resposta"] = {
        "segundos_ate_a_tela_com_aviso": round(segundos, 1), "limite_P17_s": 10,
        "aviso": "não respondeu" in texto_do_painel(pagina),
    }
    pagina.close()
    instancia.parar()


def cenario_restrito(navegador, resultado):
    instancia = Instancia("restrito", KUBECONFIGS / "restrito.yaml", porta_livre())
    pagina = navegador.new_page()
    entrar(pagina, instancia, "orion-stg")
    capturar(pagina, "10-contexto-restrito")
    corpo = pagina.inner_text("body")
    pagina.fill("input[name=ns]", "helio-stg")
    pagina.press("input[name=ns]", "Enter")
    pagina.wait_for_url(re.compile(r"ns=helio-stg"))
    digitado = "helio-stg" in pagina.inner_text(".destino")
    pagina.goto(f"{instancia.base()}/?ns=..%2Fsecrets")
    capturar(pagina, "11-namespace-invalido")
    resultado["contexto_restrito"] = {
        "namespaces_indisponiveis": "A lista de namespaces não está disponível" in corpo,
        "deployments_negados": "sem permissão para listar deployments em orion-stg" in corpo,
        "endpoint_desconhecido": "desconhecido (sem permissão)" in corpo,
        "pods_lidos": "fake-shop-" in corpo,
        "namespace_digitado_aceito": digitado,
        "nome_invalido_recusado": "nome de namespace inválido" in pagina.inner_text("body"),
    }
    pagina.close()
    instancia.parar()


def cenario_troca_de_contexto(navegador, resultado):
    dois = KUBECONFIGS / "dois-contextos.yaml"
    app = (KUBECONFIGS / "app.yaml").read_text(encoding="utf-8")
    restrito = (KUBECONFIGS / "restrito.yaml").read_text(encoding="utf-8")
    contexto_restrito = re.search(r"contexts:\n(  - name: lab-restrito\n.*?)\nusers:", restrito, re.S)
    usuario_restrito = re.search(r"users:\n(  - name: dashboard-restrito\n.*)", restrito, re.S)
    combinado = (app.replace("users:\n", contexto_restrito.group(1) + "\nusers:\n")
                 + usuario_restrito.group(1))
    dois.write_text(combinado, encoding="utf-8")
    instancia = Instancia("dois-contextos", dois, porta_livre())
    pagina = navegador.new_page()
    entrar(pagina, instancia, "orion-stg")
    dois.write_text(combinado.replace("current-context: lab-app", "current-context: lab-restrito"),
                    encoding="utf-8")
    pagina.click("#atualizar-agora")
    time.sleep(3)
    pagina.reload()
    capturar(pagina, "12-troca-de-contexto-por-fora")
    destino = pagina.inner_text(".destino")
    resultado["troca_de_contexto_por_fora"] = {
        "cabecalho_continua_no_contexto_da_subida": "lab-app" in destino and "lab-restrito" not in destino,
        "deployments_continuam_lidos": "sem permissão para listar deployments" not in texto_do_painel(pagina),
    }
    pagina.close()
    instancia.parar()
    dois.unlink()


def cenario_nao_sobe(resultado):
    casos = {"sem-contexto": KUBECONFIGS / "sem-contexto.yaml",
             "sem-usuario": KUBECONFIGS / "sem-usuario.yaml",
             "arquivo-ausente": KUBECONFIGS / "nao-existe.yaml"}
    saidas = {}
    for nome, kubeconfig in casos.items():
        r = subprocess.run([PYTHON, "-m", "dashboard_cluster", "--porta", str(porta_livre())],
                           cwd=TICKET, env={**os.environ, "KUBECONFIG": str(kubeconfig)},
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        saidas[nome] = {"codigo": r.returncode, "stderr": r.stderr.strip(), "stdout": r.stdout}
    with socket.socket() as ocupante:
        ocupante.bind(("127.0.0.1", 0))
        ocupante.listen()
        porta = ocupante.getsockname()[1]
        r = subprocess.run([PYTHON, "-m", "dashboard_cluster", "--porta", str(porta)], cwd=TICKET,
                           env={**os.environ, "KUBECONFIG": str(KUBECONFIGS / "app.yaml")},
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    saidas["porta-ocupada"] = {"codigo": r.returncode, "stderr": r.stderr.strip().replace(
        str(porta), "<porta>"), "stdout": r.stdout}
    (EVIDENCIA / "13-nao-sobe.json").write_text(json.dumps(saidas, ensure_ascii=False, indent=2),
                                                encoding="utf-8")
    resultado["nao_sobe"] = {nome: s["codigo"] for nome, s in saidas.items()}


def _pedir(url, cabecalhos):
    requisicao = urllib.request.Request(url, headers=cabecalhos)
    try:
        with urllib.request.urlopen(requisicao, timeout=20) as resposta:
            return resposta.status, dict(resposta.headers)
    except urllib.error.HTTPError as erro:
        return erro.code, dict(erro.headers)


def cenario_seguranca(app, resultado):
    destino = f"127.0.0.1:{app.porta}"
    cookie = {"Cookie": f"retrato_{app.porta}={app.chave}"}
    casos = [
        ("sem chave", "/", {"Host": destino}),
        ("chave errada no cookie", "/", {"Host": destino, "Cookie": f"retrato_{app.porta}=errada"}),
        ("chave vazia", "/", {"Host": destino, "Cookie": f"retrato_{app.porta}="}),
        ("estático sem chave", "/static/tela.js", {"Host": destino}),
        ("rota inexistente sem chave", "/nao-existe", {"Host": destino}),
        ("destino evil.example", "/", {**cookie, "Host": f"evil.example:{app.porta}"}),
        ("destino localhost", "/", {**cookie, "Host": f"localhost:{app.porta}"}),
        ("destino localhost.", "/", {**cookie, "Host": f"localhost.:{app.porta}"}),
        ("destino 127.0.0.2", "/", {**cookie, "Host": f"127.0.0.2:{app.porta}"}),
        ("outro site", "/painel?ns=orion-stg", {**cookie, "Host": destino, "Sec-Fetch-Site": "cross-site"}),
        ("mesmo site, outra porta", "/painel?ns=orion-stg",
         {**cookie, "Host": destino, "Sec-Fetch-Site": "same-site", "Origin": "http://127.0.0.1:3000"}),
        ("destino original forjado", "/", {**cookie, "Host": f"evil.example:{app.porta}",
                                             "X-Forwarded-Host": destino}),
        ("com cookie válido", "/?ns=orion-stg", {**cookie, "Host": destino}),
        ("estático com cookie", "/static/tela.css", {**cookie, "Host": destino}),
        ("caminho com ESC", "/%1Bpainel", {"Host": destino}),
    ]
    linhas, cabecalhos_ok = [], True
    esperados = ("Cache-Control", "Referrer-Policy", "X-Frame-Options", "X-Content-Type-Options",
                 "Content-Security-Policy")
    for nome, caminho, cabecalhos in casos:
        status, recebidos = _pedir(f"{app.base()}{caminho}", cabecalhos)
        faltando = [c for c in esperados if c not in recebidos]
        cabecalhos_ok = cabecalhos_ok and not faltando
        linhas.append(f"{status}  {nome:32} faltando: {', '.join(faltando) or 'nenhum'}")
    ip = None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        except OSError:
            pass
    outra_maquina = "sem IP de rede"
    if ip and ip != "127.0.0.1":
        try:
            socket.create_connection((ip, app.porta), timeout=2).close()
            outra_maquina = f"CONECTOU por {ip} (falha)"
        except OSError:
            outra_maquina = "recusada pelo IP de rede da máquina"
    linhas.append(f"conexão pelo IP de rede da máquina: {outra_maquina}")

    depuracao = Instancia("depuracao-no-ambiente", KUBECONFIGS / "app.yaml", porta_livre(),
                          {"FLASK_DEBUG": "1", "FLASK_RUN_HOST": "0.0.0.0", "FLASK_ENV": "development"})
    escuta = [l.split()[1] for l in rodar("netstat", "-ano", "-p", "TCP").stdout.splitlines()
              if f":{depuracao.porta} " in l and "LISTEN" in l.upper() or
              f":{depuracao.porta} " in l and "ESCUTA" in l.upper()]
    linhas.append(f"FLASK_DEBUG=1 e FLASK_RUN_HOST=0.0.0.0: escuta em {sorted(set(escuta))}")
    status, _ = _pedir(f"{depuracao.base()}/?__debugger__=yes&cmd=resource&f=style.css",
                       {"Host": f"127.0.0.1:{depuracao.porta}"})
    linhas.append(f"pedido ao depurador: {status}")
    depuracao.parar()
    (EVIDENCIA / "14-seguranca.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    resultado["seguranca"] = {"cabecalhos_em_toda_resposta": cabecalhos_ok,
                              "outra_maquina": outra_maquina,
                              "escuta_com_ambiente_de_depuracao": sorted(set(escuta)),
                              "recusas": [l for l in linhas if l.startswith("403")].__len__()}


def cenario_credencial_vencida(navegador, instancia, gerado_em, resultado):
    # O apiserver aceitou o token 16 s depois do vencimento e recusou 62 s depois (medido em
    # 2026-09-26): há tolerância de relógio de cerca de um minuto. Espera-se além dela.
    espera = 600 + 75 - (time.monotonic() - gerado_em)
    if espera > 0:
        nota(f"esperando {int(espera)} s o token de 10 min vencer")
        time.sleep(espera)
    pagina = navegador.new_page()
    entrar(pagina, instancia, "orion-stg")
    capturar(pagina, "15-credencial-vencida")
    texto = pagina.inner_text("body")
    resultado["credencial_vencida"] = {
        "aviso": "credencial do contexto foi recusada" in texto,
        "pede_renovar_e_reiniciar": "Renove a credencial por fora e reinicie a aplicação." in texto,
        "nenhum_painel_vazio": "Nenhum pod" not in texto and "Nenhum deployment" not in texto,
    }
    pagina.close()


# ---------------------------------------------------------------- conferências finais

def auditoria(inicio, namespaces, resultado):
    bruto = rodar("docker", "exec", NO, "cat", "/var/log/kubernetes/auditoria.log").stdout
    eventos = []
    for linha in bruto.splitlines():
        try:
            evento = json.loads(linha)
        except ValueError:
            continue
        if (evento.get("user", {}).get("username") in USUARIOS
                and evento.get("requestReceivedTimestamp", "") >= inicio):
            eventos.append(evento)
    resumo, violacoes = {}, []
    for evento in eventos:
        objeto = evento.get("objectRef", {})
        chave = (evento["user"]["username"].rsplit(":", 1)[-1], evento["verb"],
                 objeto.get("resource"), objeto.get("subresource") or "", objeto.get("namespace") or "",
                 evento.get("userAgent", "").split(" ")[0], evento.get("responseStatus", {}).get("code"))
        resumo[chave] = resumo.get(chave, 0) + 1
        if (evento["verb"] != "list" or objeto.get("resource") not in RECURSOS
                or objeto.get("subresource") or not evento.get("userAgent", "").startswith(AGENTE)
                or (objeto.get("namespace") and objeto["namespace"] not in namespaces)):
            violacoes.append(evento)
    linhas = ["conta · verbo · recurso · subrecurso · namespace · agente · código · quantidade"]
    linhas += [" · ".join(str(c) for c in chave) + f" · {n}" for chave, n in sorted(resumo.items())]
    linhas += ["", f"eventos da aplicação na sessão: {len(eventos)}", f"fora da lista: {len(violacoes)}"]
    linhas += [json.dumps({k: v.get(k) for k in ("verb", "requestURI", "userAgent")}) for v in violacoes]
    (EVIDENCIA / "16-auditoria.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    resultado["auditoria"] = {"eventos": len(eventos), "fora_da_lista": len(violacoes),
                              "segredos_ou_configmaps": sum(1 for v in eventos if v.get(
                                  "objectRef", {}).get("resource") in ("secrets", "configmaps"))}


def credencial_nas_saidas(chaves, resultado):
    segredos = set()
    for arquivo in KUBECONFIGS.glob("*.yaml"):
        segredos.update(re.findall(r'token: "([^"]+)"', arquivo.read_text(encoding="utf-8")))
        segredos.add(str(arquivo))
    segredos.add(str(KUBECONFIGS))
    segredos.discard("invalido")
    achados = []
    for arquivo in EVIDENCIA.iterdir():
        if arquivo.suffix in (".png",):
            continue
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
        achados += [f"{arquivo.name}: {s[:12]}…" for s in segredos if s in texto]
    ocorrencias_da_chave = {}
    for instancia, chave in chaves.items():
        total = sum(p.read_text(encoding="utf-8", errors="replace").count(chave)
                    for p in EVIDENCIA.iterdir() if p.suffix != ".png")
        ocorrencias_da_chave[instancia] = total
    resultado["credencial_nas_saidas"] = {"ocorrencias": achados,
                                          "chave_de_acesso_por_instancia": ocorrencias_da_chave}
    for arquivo in EVIDENCIA.iterdir():
        if arquivo.suffix == ".png":
            continue
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
        for chave in chaves.values():
            texto = texto.replace(chave, "<chave-da-sessao>")
        arquivo.write_text(texto, encoding="utf-8")


def main():
    preparar()
    inicio = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    gerado_em = time.monotonic()
    kubeconfigs = [Path.home() / ".kube" / "config", *sorted(KUBECONFIGS.glob("*.yaml"))]
    hashes = {str(p): sha(p) for p in kubeconfigs}
    resultado = {"inicio_utc": inicio}
    try:
        app = Instancia("app", KUBECONFIGS / "app.yaml", porta_livre())
        vencida = Instancia("credencial-vencida", KUBECONFIGS / "expira.yaml", porta_livre())
        with sync_playwright() as p:
            navegador = p.chromium.launch(channel="chrome", headless=True)
            contexto = navegador.new_context(viewport={"width": 1440, "height": 900})
            pagina = contexto.new_page()
            cenario_retrato(pagina, app, resultado)
            cenario_busca_e_atualizacao(pagina, app, resultado)
            cenario_namespace_grande(pagina, app, resultado)
            cenario_cluster_desligado(pagina, app, resultado)
            cenario_endereco_sem_resposta(contexto, resultado)
            cenario_restrito(contexto, resultado)
            cenario_troca_de_contexto(contexto, resultado)
            cenario_nao_sobe(resultado)
            cenario_seguranca(app, resultado)
            cenario_credencial_vencida(contexto, vencida, gerado_em, resultado)
            navegador.close()
        app.parar()
        vencida.parar()
    finally:
        for processo in processos:
            if processo.poll() is None:
                processo.terminate()
    time.sleep(2)
    auditoria(inicio, {"orion-stg", "helio-stg", "cenarios-lab", "carga-lab"}, resultado)
    resultado["kubeconfig_inalterado"] = all(
        sha(p) == h for p, h in hashes.items() if Path(p).exists() and "dois-contextos" not in p)
    credencial_nas_saidas(CHAVES, resultado)
    resultado["notas"] = notas
    (EVIDENCIA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2),
                                              encoding="utf-8")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
