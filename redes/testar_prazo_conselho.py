# -*- coding: utf-8 -*-
"""Bateria do PRAZO da rodada do Conselho (29/12/2026, aberto 1206-22: `conselho_diario` cortado aos 40 min sem uma linha
de log). Sem rede externa (só um servidor em 127.0.0.1), sem banco e sem IA: tudo por dublê. Cada trava tem o seu controle.

  1. modelos: teto no total da chamada e prazo da rodada (adia, nunca reprova).
  2. lote: vídeo já decidido não é renderizado; parada limpa grava o que decidiu e a rodada seguinte retoma dali.
  3. quieto: linha de estado sai ao vivo, mesmo se o processo for morto; nada fora do alfabeto vaza; teto encerra com 124."""
import http.server
import os
import subprocess
import sys
import tempfile
import threading
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.abspath(__file__))
for p in (RAIZ, os.path.join(RAIZ, "lib"), os.path.join(RAIZ, "video"), os.path.join(RAIZ, "conselho")):
    sys.path.insert(0, p)
import conselho  # noqa: E402
import lote_aprovacao as la  # noqa: E402
import modelos  # noqa: E402

falhas = []


def checar(nome, obtido, esperado):
    ok = obtido == esperado
    print("%s - %s -> %r%s" % ("OK  " if ok else "FALHA", nome, obtido, "" if ok else " (esperado %r)" % (esperado,)))
    if not ok:
        falhas.append(nome)


def erro_de(f):
    try:
        f()
        return "sem erro"
    except Exception as e:
        return type(e).__name__


print("== 1. teto por chamada e prazo da rodada ==")
RESPOSTA = b'{"choices":[{"message":{"content":"{}"}}]}'
pedidos = []


class _Servidor(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        pedidos.append(self.path)
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        try:
            if self.path == "/pinga":  # provedor que manda espaço em branco enquanto "processa"
                for _ in range(40):
                    self.wfile.write(b" ")
                    self.wfile.flush()
                    time.sleep(0.1)
            self.wfile.write(RESPOSTA)
        except OSError:
            pass

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Servidor)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % srv.server_port

t0 = time.monotonic()
checar("resposta que pinga é cortada no teto total", erro_de(lambda: modelos._post(base + "/pinga", {}, {}, timeout=1)), "TimeoutError")
checar("o corte veio no teto, não nos 4 s da resposta", time.monotonic() - t0 < 2.5, True)
checar("CONTROLE: resposta normal passa inteira", modelos._post(base + "/ok", {}, {}, timeout=5)["choices"][0]["message"]["content"], "{}")
checar("CONTROLE: a que pinga passa quando cabe no teto", "choices" in modelos._post(base + "/pinga", {}, {}, timeout=30), True)

_chaves = modelos.GROQ_CHAVE, modelos._CHAMADORES["groq"]
modelos.GROQ_CHAVE = "duble"
modelos._CHAMADORES["groq"] = lambda modelo, msgs, ms: modelos._chamar_reserva("groq", base + "/pinga", "duble", modelo, msgs, ms)
_fb = modelos.FALLBACKS["fato"]
modelos.FALLBACKS["fato"] = (("groq", "duble"),)
MSGS = [{"role": "user", "content": "x"}]
try:
    modelos.definir_prazo(0.8)
    checar("prazo no meio da chamada = PrazoEsgotado (adia)", erro_de(lambda: modelos.conversar("fato", MSGS, cf_disponivel=False)), "PrazoEsgotado")
    n = len(pedidos)
    checar("depois do prazo nada é chamado", (erro_de(lambda: modelos.conversar("fato", MSGS, cf_disponivel=False)), len(pedidos) - n), ("PrazoEsgotado", 0))
    orc = conselho.Orcamento(100)
    r = conselho.avaliar({"peca_id": "p", "texto": "Texto simples de prova.", "formato": "texto"}, orcamento=orc, max_voltas=1,
                         papeis=("fato",), nomes_clientes=[],
                         conversar=lambda papel, msgs, max_saida=None, excluir_provedores=None: modelos.conversar(papel, msgs, cf_disponivel=False))
    if r["decisao"] == "escalado" and "guarda" in r["votos_por_rodada"][0]:
        checar("a peça de prova passa pela guarda", r["motivos"], [])
    checar("a peça fica ADIADA, nunca escalada", r["decisao"], "adiado")
    checar("prazo não zera o orçamento do Workers AI", orc.gasto, 100.0)
    modelos.definir_prazo(None)
    modelos._CHAMADORES["groq"] = lambda modelo, msgs, ms: modelos._chamar_reserva("groq", "http://127.0.0.1:9/fora", "duble", modelo, msgs, ms)
    checar("CONTROLE: sem prazo, provedor fora do ar continua ErroModelo (critério igual)", erro_de(lambda: modelos.conversar("fato", MSGS, cf_disponivel=False)), "ErroModelo")
finally:
    modelos.definir_prazo(None)
    modelos.GROQ_CHAVE, modelos._CHAMADORES["groq"] = _chaves
    modelos.FALLBACKS["fato"] = _fb
    srv.shutdown()

print("\n== 2. lote: vídeo decidido não renderiza; parada limpa e retomada ==")
banco, renders, avaliadas, notas, consumo = {}, [], [], [], []


def _peca(pid, video=False):
    return {"_peca_id": pid, "status": "aprovado", "canal": "instagram", "tipo": "video" if video else "institucional",
            "formato": "feed", "_corpo": "corpo", "roteiro": ["a"]}


ESTOQUE = {"qa": [_peca("img-%d" % i) for i in range(6)] + [_peca("vid-velho-%d" % i, True) for i in range(5)] + [_peca("vid-novo", True)]}


def _select(tabela, q, **k):
    if tabela != "ic_redes_publicacao":
        return []
    if q.startswith("status=not.in."):
        d = int(q.split("offset=")[1])
        lim = int(q.split("limit=")[1].split("&")[0])
        return [{"peca_id": x} for x in sorted(banco)][d:d + lim]
    if q.startswith("peca_id=eq."):
        pid = q[len("peca_id=eq."):].split("&")[0]
        return [{"status": banco[pid]}] if pid in banco else []
    return []


def _rpc(nome, corpo=None, **k):
    if nome == "redes_conselho_registrar":
        assert corpo["p_peca_id"] not in banco, "peça registrada duas vezes"
        banco[corpo["p_peca_id"]] = corpo["p_decisao"]
    return {"ok": True}


class _Consumo:
    def flush(self, s):
        consumo.append(len(avaliadas))
        return 0


class _Cache:
    def __init__(self, s):
        pass

    def expurgar(self):
        pass


PAUSA = [0.0]


def _avaliar(pc, **k):
    time.sleep(PAUSA[0])
    avaliadas.append(pc["peca_id"])
    return {"decisao": "aprovado", "rodadas": 1, "neuronios": 0, "motivos": [], "texto_final": "x"}


def _renderizar(m, nomes_clientes=None, so_peca_id=None, **k):
    alvo = [x["_peca_id"] for x in ESTOQUE[m] if x["tipo"] == "video" and so_peca_id in (None, x["_peca_id"])]
    renders.extend(alvo)
    return [{"peca_id": x, "ok": True, "arquivo_mp4": "x.mp4"} for x in alvo]


trocas = [(la.conselho, "pausado", lambda: False), (la.conselho, "avaliar", _avaliar), (la.conselho, "neuronios_hoje", lambda: 0),
          (la.guarda, "clientes_da_base", lambda *a, **k: []), (la.estoque, "listar", lambda m=None: [dict(x) for x in ESTOQUE[m]]),
          (la.estoque, "ler", lambda c: next(dict(x) for x in ESTOQUE["qa"] if x["_peca_id"] == os.path.splitext(os.path.basename(c))[0])),
          (la.renderizar_pendentes, "renderizar", _renderizar), (la.supa, "select", _select), (la.supa, "rpc", _rpc),
          (la.cota.Consumo, "carregar", staticmethod(lambda s: _Consumo())), (la.cota, "Cache", _Cache),
          (la.avisos, "enviar_escaladas", lambda *a, **k: {"escaladas": 0}), (la.arte_sob_demanda, "garantir", lambda *a, **k: []),
          (la.insumos, "quadros_do_video", lambda *a, **k: []), (la.quieto, "anotar", notas.append), (la, "FOLGA_PECA_S", 0.3)]
antigos = [(o, n, o.__dict__[n]) for o, n, _ in trocas]
for o, n, v in trocas:
    setattr(o, n, v)
try:
    banco.update({"vid-velho-%d" % i: "publicado" for i in range(5)})
    PAUSA[0] = 0.25
    r1 = la.rodar("qa", prazo_min=1.0 / 60)
    dec1 = list(avaliadas)
    checar("rodada curta decide alguma e para antes do fim", 0 < len(dec1) < 7, True)
    checar("tudo que foi decidido está gravado", sorted(x for x in banco if not x.startswith("vid-velho")), sorted(dec1))
    checar("o que não coube é contado", r1["sem_tempo"], 7 - len(dec1))
    checar("prazo não vaza para depois da rodada", modelos.segundos_restantes(), float("inf"))
    PAUSA[0] = 0.0
    r2 = la.rodar("qa")
    checar("a rodada seguinte retoma só o que faltou, sem repetir", (sorted(avaliadas), len(set(avaliadas))),
           (sorted(["img-%d" % i for i in range(6)] + ["vid-novo"]), 7))
    checar("CONTROLE: com folga ninguém fica sem tempo", r2["sem_tempo"], 0)
    checar("vídeo já decidido NÃO é renderizado; CONTROLE: o novo é, uma vez", renders, ["vid-novo"])
    r3 = la.rodar("qa")
    checar("fila vazia: nada renderizado, nada avaliado", (len(renders), len(avaliadas), r3["ja_decidida"]), (1, 7, 12))
    checar("uma linha de progresso por peça", sum(" n=" in x for x in notas), 7)
    checar("linhas de progresso cabem no alfabeto público", [x for x in notas if not la.quieto._RESUMO_OK.fullmatch(x)], [])
    checar("e não levam o id da peça", [x for x in notas if "img-" in x or "vid-" in x], [])

    def _cai(tab, q, **k):
        if q.startswith("status=not.in."):
            raise RuntimeError("HTTP 500")
        return _select(tab, q, **k)
    la.supa.select = _cai
    r4 = la.rodar("qa")
    checar("lista de decididas fora do ar: confere peça a peça e nada é refeito", (r4["ja_decidida"], len(renders), len(avaliadas)), (12, 1, 7))
    la.supa.select = _select
    banco.clear()
    avaliadas.clear()
    consumo.clear()
    la.rodar("qa")
    checar("consumo gravado a cada 5 peças e no fim (12 na fila)", consumo, [4, 9, 12])
finally:
    for o, n, v in antigos:
        setattr(o, n, v)

print("\n== 3. quieto: ao vivo, sem vazar, com teto ==")
QUIETO = os.path.join(RAIZ, "quieto.py")
FILHO = ("import sys,time;sys.path.insert(0,%r);import quieto;print('TEXTO PRIVADO');quieto.anotar('conselho n=1 de=2 marca=qa');"
         "quieto.anotar('Nome Proprio da peca');time.sleep(float(sys.argv[1]));sys.exit(3)" % RAIZ)


def _quieto(espera, **amb):
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME") if k in os.environ}  # nenhuma credencial
    env.update(amb, RUNNER_TEMP=tempfile.mkdtemp(prefix="quieto-"), PYTHONIOENCODING="utf-8")
    return subprocess.Popen([sys.executable, QUIETO, "prova", "--", sys.executable, "-c", FILHO, str(espera)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True, encoding="utf-8")


pr = _quieto(20)
linha = pr.stdout.readline()  # chega com o filho ainda dormindo
vivo = pr.poll() is None
pr.kill()  # o corte do Actions
resto = pr.communicate()[0]
checar("a linha sai com o comando ainda rodando", (linha.strip(), vivo), ("conselho n=1 de=2 marca=qa", True))
checar("CONTROLE: o fim do quieto não chegou a rodar (é o corte de verdade)", "exit" in resto, False)
pr = _quieto(0)
fora = pr.communicate(timeout=60)[0]
checar("exit code do comando é preservado sem teto", pr.returncode, 3)
checar("texto privado e nome próprio não vão ao log", ("PRIVADO" in fora, "Nome Proprio" in fora, "1 linha(s) fora do alfabeto" in fora), (False, False, True))
checar("a linha não sai duas vezes", fora.count("conselho n=1"), 1)
t0 = time.monotonic()
pr = _quieto(60, QUIETO_TETO_MIN="0.05")
fora = pr.communicate(timeout=50)[0]
checar("teto encerra com 124, antes do comando acabar", (pr.returncode, time.monotonic() - t0 < 40, "encerrado no teto" in fora), (124, True, True))
pr = _quieto(0, QUIETO_TETO_MIN="5")
pr.communicate(timeout=60)
checar("CONTROLE: teto com folga não muda o exit code", pr.returncode, 3)

print("\n%s" % ("TUDO OK" if not falhas else "FALHAS: %s" % falhas))
sys.exit(1 if falhas else 0)
