# -*- coding: utf-8 -*-
"""Prova por MOCK (sem rede, sem tocar o banco, sem forjar data em produção) da regra de
elegibilidade para PUBLICAR (redes/publicar.py::elegivel_para_publicar).

23/09/2026 (diretriz do CVO — Roveda é Diretor Comercial, não operador de redes; publicar é
tarefa do consultor): este arquivo testava a seleção do extinto "kit de 1 clique ao Roveda"
(kit_roveda.py::elegivel_para_kit — data <= amanhã E kit_enviado_em nulo). Vira a prova da
seleção do passo diário 'publicar' (redes/publicar.py), regra mais estrita: `data_publicacao
<= HOJE` (nunca amanhã — publicar não adianta a data agendada) E `publicado_em` nulo. Roda
`python3 redes/testar_kit_selecao.py` a partir da raiz do repo; sai com código != 0 se qualquer
prova falhar (mesmo padrão de redes/testar_guarda.py — gate real, não decorativo)."""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publicar  # noqa: E402

FALHAS = []
HOJE = datetime.date(2026, 9, 23)  # data fixa — teste determinístico, não depende do relógio
ONTEM = (HOJE - datetime.timedelta(days=1)).isoformat()
AMANHA = (HOJE + datetime.timedelta(days=1)).isoformat()
DEPOIS = "2026-10-07"  # mesma data real das peças de outubro já aprovadas, bem no futuro


def checar(nome, row, esperado):
    got = publicar.elegivel_para_publicar(row, hoje=HOJE)
    print(("OK  " if got == esperado else "FALHA") + " - %s -> elegivel=%s (esperado=%s)" % (nome, got, esperado))
    if got != esperado:
        FALHAS.append(nome)


print("== controle POSITIVO: peça aprovada, data = hoje, nunca publicada -> ENTRA ==")
checar("data=hoje, publicado_em=null", {
    "status": "aprovado", "data_publicacao": HOJE.isoformat(), "publicado_em": None,
}, True)

print("\n== controle POSITIVO: data = ontem (atrasada, ainda não publicada) -> ENTRA ==")
checar("data=ontem, publicado_em=null", {
    "status": "aprovado", "data_publicacao": ONTEM, "publicado_em": None,
}, True)

print("\n== controle NEGATIVO: data = amanhã (agendada, mas o dia ainda não chegou) -> NÃO "
      "ENTRA (diferente do antigo kit, que saía na véspera — publicar não adianta a data) ==")
checar("data=amanha, publicado_em=null", {
    "status": "aprovado", "data_publicacao": AMANHA, "publicado_em": None,
}, False)

print("\n== controle NEGATIVO: peça aprovada, data em 07/10 (bem no futuro) -> NÃO ENTRA "
      "(exatamente o caso real das peças de outubro já aprovadas) ==")
checar("data=2026-10-07, publicado_em=null", {
    "status": "aprovado", "data_publicacao": DEPOIS, "publicado_em": None,
}, False)

print("\n== controle NEGATIVO: peça aprovada, SEM data (calendário ainda não rodou) -> NÃO ENTRA ==")
checar("data=null", {
    "status": "aprovado", "data_publicacao": None, "publicado_em": None,
}, False)

print("\n== controle NEGATIVO: data = hoje MAS já foi publicada -> NÃO ENTRA de novo "
      "(idempotência: uma peça publicada nunca é publicada 2x) ==")
checar("data=hoje, publicado_em já preenchido", {
    "status": "aprovado", "data_publicacao": HOJE.isoformat(), "publicado_em": "2026-09-23T09:00:00Z",
}, False)

print("\n== controle NEGATIVO: data = hoje mas status ainda não é 'aprovado' -> NÃO ENTRA ==")
checar("status=aguardando, data=hoje", {
    "status": "aguardando", "data_publicacao": HOJE.isoformat(), "publicado_em": None,
}, False)

print("\n== reprodução do cenário real de 23/09/2026 (12 peças aprovadas, todas com data de "
      "outubro) -> NENHUMA entra hoje (é exatamente por isso que a rodada de hoje publica 0) ==")
pecas_reais_hoje = [
    {"status": "aprovado", "data_publicacao": DEPOIS, "publicado_em": None}
    for _ in range(12)
]
elegiveis = [p for p in pecas_reais_hoje if publicar.elegivel_para_publicar(p, hoje=HOJE)]
print(("OK  " if len(elegiveis) == 0 else "FALHA") + " - 12 peças de outubro -> %d elegíveis (esperado 0)" % len(elegiveis))
if len(elegiveis) != 0:
    FALHAS.append("cenário real das 12 peças de outubro deveria dar 0 elegíveis")

print("\n== teto diario (26/10/2026): atraso de 16 pecas nunca sai em rajada ==")
IG = lambda i: {"id": "ig%d" % i, "canal": "instagram"}
LI = {"id": "li", "canal": "linkedin_pagina"}
casos = [
    ("16 vencidas, teto 1, 0 hoje -> sai 1 (a mais antiga)", ([IG(i) for i in range(16)], 1, 0), (["ig0"], 15)),
    ("teto 1 e ja saiu 1 hoje -> sai 0", ([IG(0), IG(1)], 1, 1), ([], 2)),
    ("LinkedIn nao entra no teto", ([IG(0), LI, IG(1)], 1, 0), (["ig0", "li"], 1)),
    ("controle NEGATIVO: teto 0 = sem teto (comportamento antigo)", ([IG(i) for i in range(3)], 0, 5), (["ig0", "ig1", "ig2"], 0)),
]
for nome, (cands, teto, ja), (ids_esp, adiadas_esp) in casos:
    got, adiadas = publicar.limitar_ao_teto_diario(cands, teto, ja)
    ok = [c["id"] for c in got] == ids_esp and adiadas == adiadas_esp
    print(("OK  " if ok else "FALHA") + " - %s -> %s, adiadas=%d" % (nome, [c["id"] for c in got], adiadas))
    if not ok:
        FALHAS.append(nome)

print("\n== peca `retirado` no estoque (29/12/2026): nao sai, nao toma a vaga do dia e o vigia nao a chama de atrasada ==")
import tempfile  # noqa: E402
import vigia  # noqa: E402

est, raiz = publicar.estoque, publicar.estoque.RAIZ
with tempfile.TemporaryDirectory() as est.RAIZ:
    for pid, st in (("velha", "retirado"), ("nova", "aprovado")):
        est.escrever("marca-x", pid, {"status": st, "canal": "instagram"}, "corpo")
    L = [{"id": p, "peca_id": p, "canal": "instagram", "status": "aprovado", "publicado_em": None, "data_publicacao": ONTEM}
         for p in ("velha", "nova", "sem-arquivo")]
    ids = lambda c: [x["peca_id"] for x in c]  # noqa: E731
    vig = lambda ls: vigia.checar_publicacao("marca-x", ls, HOJE, datetime.datetime(2026, 9, 23, 8), 540, [], None, False)[0]["vencidas"]  # noqa: E731
    for nome, got, esp in [
        ("a retirada sai da rodada; a sem arquivo fica como era", ids(publicar.sem_retiradas("marca-x", L)), ["nova", "sem-arquivo"]),
        ("com teto 1, a vaga e da proxima", ids(publicar.limitar_ao_teto_diario(publicar.sem_retiradas("marca-x", L), 1, 0)[0]), ["nova"]),
        ("CONTROLE NEGATIVO: sem o filtro, a retirada tomaria a vaga", ids(publicar.limitar_ao_teto_diario(L, 1, 0)[0]), ["velha"]),
        ("vigia: so a retirada nao conta como atrasada", vig(L), 2),
        ("vigia: so a retirada em atraso = zero atraso", vig(L[:1]), 0)]:
        print(("OK  " if got == esp else "FALHA") + " - %s -> %s (esperado %s)" % (nome, got, esp))
        if got != esp:
            FALHAS.append(nome)
    # o passo inteiro, com o banco e o Instagram falsos: a ligacao no rodar(), nao so a funcao
    guardados = (publicar.pausado, publicar._ainda_nao_e_a_hora, publicar.garantir_collab_da_semana, publicar.marcas.carregar,
                 publicar.supa.select, publicar._instagram_publicadas_hoje, publicar.publicar_via_instagram)
    saiu = []
    publicar.pausado = lambda: False
    publicar._ainda_nao_e_a_hora = publicar.garantir_collab_da_semana = lambda *a, **k: False
    publicar.marcas.carregar = lambda m: {"publicar": {"instagram": True, "max_por_dia": 1}}
    publicar.supa.select = lambda *a, **k: list(L)
    publicar._instagram_publicadas_hoje = lambda *a: 0
    publicar.publicar_via_instagram = lambda m, r: saiu.append(r["peca_id"]) or "publicado"
    try:
        publicar.rodar("marca-x")
    finally:
        (publicar.pausado, publicar._ainda_nao_e_a_hora, publicar.garantir_collab_da_semana, publicar.marcas.carregar,
         publicar.supa.select, publicar._instagram_publicadas_hoje, publicar.publicar_via_instagram) = guardados
    print(("OK  " if saiu == ["nova"] else "FALHA") + " - rodar(): publica so a proxima -> %s" % saiu)
    if saiu != ["nova"]:
        FALHAS.append("rodar() com retirada")
est.RAIZ = raiz

print("\n===")
if FALHAS:
    print("FALHOU (%d):" % len(FALHAS))
    for f in FALHAS:
        print(" -", f)
    sys.exit(1)
print("TODAS AS PROVAS PASSARAM (2 positivas, 5 negativas + reprodução do cenário real das 12 peças de outubro + 4 de teto diário).")
