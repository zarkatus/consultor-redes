# -*- coding: utf-8 -*-
"""Roda um comando com a saída FORA do log do Actions (02/10/2026: o repositório é público, e o log de run de
repositório público é público). Os scripts do Consultor imprimem texto de peça, motivo do Conselho e da guarda
(inclusive nome de cliente barrado): nada disso pode ir ao log aberto.

    python redes/quieto.py <rotulo> -- <comando> [args...]

No log público sai só "<rotulo>: exit N, L linhas". A saída inteira fica em $RUNNER_TEMP/quieto-<rotulo>.log
(some com o runner). Em falha (ou com QUIETO_LOG_CENTRAL=true), a cauda vai por e-mail à central técnica
(AOP-01) pela RPC ic_email do banco InnConta. Devolve o exit code do comando: o passo falha quando ele falha.
Sem SB_URL/SB_SERVICE_ROLE o e-mail é pulado com aviso (o exit code continua valendo).

Resumo público (13/10/2026): o comando pode deixar linhas de ESTADO no log aberto com `quieto.anotar("chave=valor ...")`
(ex.: `publicar marca=innconta estado=cedo`). Só passa linha no alfabeto de _RESUMO_OK (minúsculas, dígitos, `_ : = - , .`
e espaço), até _RESUMO_MAX linhas: texto de peça, nome próprio e motivo do Conselho não cabem nesse alfabeto. Nasceu de
~40 min de depuração de um "exit 0 sem publicar" que era só o guard de horário.

AO VIVO (29/12/2026, aberto 1206-22): as linhas de estado saem no log na hora em que o comando as anota, não no fim. Job
cortado pelo teto do Actions mata este processo antes do fim: eram 40 min sem uma linha. QUIETO_TETO_MIN (opcional) encerra
o comando antes desse teto com exit 124, então a cauda chega à central e o passo falha com motivo, em vez de sumir."""
import html
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

CENTRAL = "central@innconta.com.br"
CAUDA = 150
_RESUMO_ENV = "QUIETO_RESUMO"
_RESUMO_OK = re.compile(r"[a-z0-9_:=,. -]{1,160}")
_RESUMO_MAX = 400  # uma linha por peça do Conselho cabe
_PAUSA_S = 1.0
EXIT_TETO = 124


def anotar(linha):
    """Chamado pelo comando filho: deixa uma linha de estado para o log público. Fora do quieto.py (sem a variável)
    não faz nada; nunca levanta."""
    arq = os.environ.get(_RESUMO_ENV)
    if not arq:
        return
    try:
        with open(arq, "a", encoding="utf-8") as f:
            f.write(" ".join(str(linha).splitlines()) + chr(10))
    except Exception:
        pass


class _Resumo:
    """Leva ao log público, à medida que aparecem, as linhas de estado que cabem no alfabeto (e só elas)."""

    def __init__(self, arq):
        self.arq, self.pos, self.saiu, self.fora, self.excesso = arq, 0, 0, 0, 0

    def passar(self, fim=False):
        try:
            with open(self.arq, "rb") as f:
                f.seek(self.pos)
                novo = f.read()
        except OSError:
            novo = b""
        corte = len(novo) if fim else novo.rfind(b"\n") + 1  # linha pela metade espera a próxima leitura
        self.pos += corte
        for l in novo[:corte].decode("utf-8", "replace").splitlines():
            if not _RESUMO_OK.fullmatch(l):
                self.fora += 1
            elif self.saiu >= _RESUMO_MAX:
                self.excesso += 1
            else:
                self.saiu += 1
                print("  " + l, flush=True)
        if fim and self.fora:
            print("  resumo: %d linha(s) fora do alfabeto publico, omitida(s)" % self.fora, flush=True)
        if fim and self.excesso:
            print("  resumo: %d linha(s) alem do maximo, omitida(s)" % self.excesso, flush=True)


def _encerrar(proc):
    """Encerra o comando E os filhos dele (bash -> python -> ffmpeg/chromium)."""
    if os.name != "posix":
        proc.kill()
        proc.wait()
        return
    for sinal in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sinal)
        except ProcessLookupError:
            break
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            continue
    proc.wait()


def _executar(cmd, saida, resumo, teto_s):
    """Roda o comando com a saída no arquivo e o resumo ao vivo. Devolve o exit code (EXIT_TETO se passou do teto)."""
    grupo = {"start_new_session": True} if (teto_s and os.name == "posix") else {}
    proc = subprocess.Popen(cmd, stdout=saida, stderr=subprocess.STDOUT, env=dict(os.environ, **{_RESUMO_ENV: resumo}), **grupo)
    publico, inicio = _Resumo(resumo), time.monotonic()
    while True:
        try:
            codigo = proc.wait(timeout=_PAUSA_S)
            break
        except subprocess.TimeoutExpired:
            publico.passar()
            if teto_s and time.monotonic() - inicio >= teto_s:
                _encerrar(proc)
                codigo = EXIT_TETO
                break
    publico.passar(fim=True)
    return codigo


def _email(rotulo, codigo, cauda):
    url = (os.environ.get("SB_URL") or os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SB_SERVICE_ROLE") or os.environ.get("SB_SERVICE") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ""
    if not (url and key):
        print("%s: sem SB_URL/SB_SERVICE_ROLE, cauda do log NAO enviada a central" % rotulo)
        return
    run = "%s/%s/actions/runs/%s" % (os.environ.get("GITHUB_SERVER_URL", ""), os.environ.get("GITHUB_REPOSITORY", ""),
                                     os.environ.get("GITHUB_RUN_ID", ""))
    situacao = "falhou (exit %d)" % codigo if codigo else "rodou (exit 0, log pedido)"
    corpo = {"p_para": CENTRAL,
             "p_assunto": "[%s] Consultor de redes: %s %s" % ("ALERTA" if codigo else "LOG", rotulo, situacao),
             "p_html": ("<p><b>Passo:</b> <code>%s</code> %s.</p><p><b>Run:</b> %s</p>"
                        "<p>Últimas %d linhas (o log público do Actions não traz a saída, repositório público):</p>"
                        "<pre style=\"font-size:12px;white-space:pre-wrap\">%s</pre>")
                       % (html.escape(rotulo), situacao, html.escape(run), CAUDA, html.escape(cauda))}
    req = urllib.request.Request(url + "/rest/v1/rpc/ic_email", method="POST", data=json.dumps(corpo).encode("utf-8"),
                                 headers={"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json",
                                          "User-Agent": "Mozilla/5.0 (innconta-consultor-redes)"})
    try:
        urllib.request.urlopen(req, timeout=30).read()
        print("%s: cauda do log enviada a central" % rotulo)
    except Exception as e:  # o e-mail nunca troca o resultado do passo
        print("%s: envio da cauda a central falhou (%s)" % (rotulo, type(e).__name__))


def main(argv):
    if len(argv) < 3 or argv[1] != "--":
        print(__doc__)
        return 2
    rotulo, cmd = argv[0], argv[2:]
    pasta = os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()
    arq = os.path.join(pasta, "quieto-%s.log" % "".join(c if c.isalnum() or c in "-_" else "_" for c in rotulo))
    resumo = arq[:-4] + ".resumo"
    if os.path.exists(resumo):
        os.remove(resumo)
    teto_s = float(os.environ.get("QUIETO_TETO_MIN") or 0) * 60
    with open(arq, "w", encoding="utf-8", errors="replace") as f:
        codigo = _executar(cmd, f, resumo, teto_s)
    with open(arq, encoding="utf-8", errors="replace") as f:
        linhas = f.read().splitlines()
    if teto_s and codigo == EXIT_TETO:
        print("%s: encerrado no teto de %.0f min (QUIETO_TETO_MIN)" % (rotulo, teto_s / 60))
    print("%s: exit %d, %d linhas (saida fora do log publico)" % (rotulo, codigo, len(linhas)), flush=True)
    if codigo or os.environ.get("QUIETO_LOG_CENTRAL", "").lower() == "true":
        _email(rotulo, codigo, "\n".join(linhas[-CAUDA:]))
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
