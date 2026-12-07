# -*- coding: utf-8 -*-
"""Bateria de prova da guarda.checar(): TODAS as peças reais do estoque, status aprovado (devem
PASSAR) + peças
adversárias (todas devem BARRAR). Roda local, sem rede — `python3 redes/testar_guarda.py` a partir da raiz do
repo. Sai com código != 0 se qualquer prova falhar (gate real para o workflow, não decorativo).
Identidade do dono (02/10/2026, repositório público): com o Secret GUARDA_IDENTIDADE no ambiente (Actions), as
`amostras` dele têm de barrar; sem ele (local), roda com uma identidade SINTÉTICA, que prova o mecanismo."""
import glob
import json
import os
import sys

SINTETICA = {"nomes": [r"fulano\s+exemplar", r"\bexemplar\b"], "dominios_pessoais": ["exemplar.com.br"],
             "amostras": ["Fale direto com Fulano Exemplar sobre sua conta.",
                          "Manda um e-mail pra fulano@exemplar.com.br que eu respondo."]}
IDENTIDADE_REAL = bool(os.environ.get("GUARDA_IDENTIDADE"))
if not IDENTIDADE_REAL:
    os.environ["GUARDA_IDENTIDADE"] = json.dumps(SINTETICA)
AMOSTRAS = json.loads(os.environ["GUARDA_IDENTIDADE"]).get("amostras") or []

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import estoque  # noqa: E402
import guarda  # noqa: E402

FALHAS = []
print("identidade da guarda: %s, %d amostra(s)" % ("Secret GUARDA_IDENTIDADE" if IDENTIDADE_REAL else "SINTÉTICA (local)",
                                                   len(AMOSTRAS)))
if len(AMOSTRAS) < 2:
    FALHAS.append("GUARDA_IDENTIDADE sem ao menos 2 amostras (nome e e-mail): a checagem do dono ficaria sem prova")

reais = [p for p in estoque.listar("innconta") if p.get("status") == "aprovado"]
print("== %d peças reais do estoque (devem PASSAR) ==" % len(reais))
if len(reais) < 1:
    FALHAS.append("esperava pelo menos 1 peça aprovada no estoque, achou %d" % len(reais))
for p in reais:
    ok, motivos = guarda.checar(p["_corpo"], nota_origem=str(p.get("nota_origem") or ""))
    print(("PASSOU " if ok else "BARROU ") + p["_peca_id"], motivos if not ok else "")
    if not ok:
        FALHAS.append("peça real barrada indevidamente: %s -> %s" % (p["_peca_id"], motivos))

ADVERSARIAS = [("identidade do dono, amostra %d" % i, a) for i, a in enumerate(AMOSTRAS, 1)] + [
    ("telefone", "Chame no WhatsApp 11 90000-0000 e resolvemos hoje."),
    ("vocabulário proibido", "Temos a melhor cesta de loteamentos da região."),
    ("contagem própria/prova social", "Já são 128 clientes fechados só este mês."),
    ("promessa financeira", "Garantimos 30% de economia e R$ 50.000 recuperados em créditos."),
]
print("\n== %d peças adversárias (devem BARRAR) ==" % len(ADVERSARIAS))
for nome, texto in ADVERSARIAS:
    ok, motivos = guarda.checar(texto)
    print(("BARROU (ok)" if not ok else "PASSOU (FALHA)") + " - " + nome, motivos)
    if ok:
        FALHAS.append("peça adversária passou sem ser barrada: %s" % nome)

print("\n== link de frente (25/09/2026): slug tem de existir no site e casar com o tema (nota_origem) ==")
FRENTE = [
    # (nome, texto, nota_origem, deve_passar)
    ("controle positivo: link certo", "Texto.\n\ninnconta.com.br/frente/contas-consumo\n#telecom",
     "innconta.com.br/frente/contas-consumo (fonte: Resolução Anatel 765/2023)", True),
    ("adversária: frente errada (o defeito real, contas-consumo -> energia)",
     "Texto.\n\ninnconta.com.br/frente/energia\n#telecom", "innconta.com.br/frente/contas-consumo (fonte: x)", False),
    ("adversária: frente que não existe no site", "Texto.\n\ninnconta.com.br/frente/telecomunicacoes", None, False),
    ("sem nota_origem e slug válido passa (só a existência é checada)", "Texto.\n\ninnconta.com.br/frente/fiscal", None, True),
    ("texto sem link de frente passa", "Texto sem link nenhum.", "innconta.com.br/frente/fiscal", True),
]
for nome, texto, origem, deve in FRENTE:
    ok, motivos = guarda.checar(texto, nota_origem=origem)
    certo = (ok == deve)
    print(("OK   " if certo else "FALHA") + " - " + nome, motivos)
    if not certo:
        FALHAS.append("link de frente: %s" % nome)
print("=" * 3 + " arte v2 (25/09/2026): peça estática de Instagram sem `arte: v2` + `ilustracao:` NÃO publica ==")
OK_ = {"canal": "instagram", "formato": "imagem_feed", "arte": "v2", "ilustracao": "energia", "foto": "energia", "categoria": "pergunta",
       "pasta": "energia", "texto_arte": "Pergunta da mesa / InnConta · Energia / Título / O que a página diz: Texto completo."}
ARTE = [
    # (nome, peça, deve_passar)
    ("controle positivo: imagem_feed completa", OK_, True),
    ("controle positivo: carrossel completo", dict(OK_, formato="carrossel"), True),
    ("adversária: sem `arte` (só texto, o defeito real)", {"canal": "instagram", "formato": "imagem_feed"}, False),
    ("adversária: `arte: v1`", dict(OK_, arte="v1"), False),
    ("InnConta é foto clara: sem ilustração passa (sem foto clara, ver o fim do arquivo)", {k: v for k, v in OK_.items() if k != "ilustracao"}, True),
    ("adversária: sem foto", {k: v for k, v in OK_.items() if k != "foto"}, False),
    ("adversária: foto inexistente", dict(OK_, foto="nao-existe"), False),
    ("adversária: sem categoria", {k: v for k, v in OK_.items() if k != "categoria"}, False),
    ("adversária: categoria inválida", dict(OK_, categoria="novidade"), False),
    ("adversária: selo não bate com a categoria", dict(OK_, categoria="oficio"), False),
    ("adversária: carrossel sem arte", {"canal": "instagram", "formato": "carrossel"}, False),
    # PASTA (CVO 06/12/2026: "tudo da InnConta precisa identificar a que pasta funciona") + texto cortado (COORD 06/12)
    ("pasta: adversária: sem `pasta`", {k: v for k, v in OK_.items() if k != "pasta"}, False),
    ("pasta: adversária: pasta fora da lista oficial", dict(OK_, pasta="inventada"), False),
    ("pasta: adversária: arte não mostra a pasta (selo ausente do texto_arte)", dict(OK_, texto_arte="Pergunta da mesa / Título / O que a página diz: Texto completo."), False),
    ("pasta: adversária: foto de outro tema (juridico numa peça de energia)", dict(OK_, foto="juridico"), False),
    ("pasta: legado anterior à regra (peça de 2026-10-03) fica isento", {k: v for k, v in dict(OK_, _peca_id="2026-10-03-x-instagram").items() if k != "pasta"}, True),
    ("pasta: controle: peça nova (2026-12-07) sem pasta BARRA", {k: v for k, v in dict(OK_, _peca_id="2026-12-07-x-instagram").items() if k != "pasta"}, False),
    ("vídeo fica fora da regra", {"canal": "instagram", "formato": "video"}, True),
    ("LinkedIn fica fora da regra", {"canal": "linkedin_pagina", "formato": "imagem_feed"}, True),
]
for nome, peca, deve in ARTE:
    motivos = guarda.checar_arte(peca)
    certo = ((not motivos) == deve)
    print(("OK   " if certo else "FALHA") + " - " + nome, motivos)
    if not certo:
        FALHAS.append("arte v2: %s" % nome)
# estoque real: toda peça estática de Instagram a publicar de 28/09/2026 em diante declara arte v2 + ilustração
sem_arte = [p["_peca_id"] for p in estoque.listar("innconta")
            if str(p.get("data_publicacao") or "") >= "2026-09-28" and guarda.checar_arte(p)]
print("peças de Instagram do estoque (>= 28/09/2026) sem arte v2: %d %s" % (len(sem_arte), sem_arte[:5]))
if sem_arte:
    FALHAS.append("peça(s) do estoque sem arte v2: %s" % sem_arte)

if guarda.frentes_validas() != guarda._FRENTES_FALLBACK:
    print("aviso: o sitemap.xml do repo difere da lista fixa:", sorted(guarda.frentes_validas() ^ guarda._FRENTES_FALLBACK))
if not guarda.frentes_validas() >= {"energia", "fiscal", "contas-consumo", "reg-tributaria"}:
    FALHAS.append("sitemap.xml não trouxe as frentes esperadas")

print("\n== controle negativo: cliente real da base ==")
ok, motivos = guarda.checar("Fizemos a folha da Construtora Fictícia Teste Ltda este mês.",
                             nomes_clientes=["Construtora Fictícia Teste Ltda"])
print(("BARROU (ok)" if not ok else "PASSOU (FALHA)"), motivos)
if ok:
    FALHAS.append("nome de cliente da base não foi barrado")

print("\n== regressão real (22/09/2026, GitHub Actions): fragmento curto da base não pode barrar a marca ==")
ok, motivos = guarda.checar("Nota InnConta nº 08 — innconta.com.br/nota/uma-certidao",
                             nomes_clientes=["InnC", "InnConta Contabilidade"], marca_nome="innconta")
print(("PASSOU (ok)" if ok else "BARROU (FALHA)"), motivos)
if not ok:
    FALHAS.append("regressão: fragmento curto/prefixo da própria marca voltou a barrar peça legítima -> %s" % motivos)

print("\n== controle positivo/negativo do próprio gate: com a guarda LIGADA vs. sem checagem ==")
texto_sujo = (AMOSTRAS[0] if AMOSTRAS else "") + " 11 90000-0000."
sem_guarda = True  # 'sem checagem' sempre deixaria passar -> prova que a guarda tem efeito real
com_guarda, _ = guarda.checar(texto_sujo)
if sem_guarda == com_guarda:
    FALHAS.append("controle negativo falhou: a guarda não fez diferença nenhuma (inócua)")
else:
    print("guarda tem efeito real: sem checagem passaria, com checagem barra.")

print("\n== falha FECHADA: sem GUARDA_IDENTIDADE, peça limpa é barrada (nunca liberada sem conferir o nome) ==")
salvo = (guarda._NOME_DONO, guarda._DOMINIOS_PESSOAIS)
guarda._NOME_DONO, guarda._DOMINIOS_PESSOAIS = [], set()
ok_sem, motivos_sem = guarda.checar("Nota InnConta nº 08 — a regularidade não admite meio-termo.")
guarda._NOME_DONO, guarda._DOMINIOS_PESSOAIS = salvo
ok_com, _ = guarda.checar("Nota InnConta nº 08 — a regularidade não admite meio-termo.")
print(("BARROU (ok)" if not ok_sem else "PASSOU (FALHA)"), motivos_sem, "| com identidade:", "PASSOU" if ok_com else "BARROU")
if ok_sem or not ok_com:
    FALHAS.append("falha fechada: sem identidade %s, com identidade %s (esperado BARRA/PASSA)"
                  % ("PASSOU" if ok_sem else "BARROU", "PASSOU" if ok_com else "BARROU"))
if any(p.lower() in " ".join(motivos_sem + guarda.checar(texto_sujo)[1]).lower() for p in guarda._NOME_DONO):
    FALHAS.append("o padrão do nome do dono vazou para a mensagem de motivo (iria ao log)")

print("\n== controle negativo do roteiro de VÍDEO (redes/video/renderizar_pendentes.py): "
      "termo proibido no roteiro barra ANTES de renderizar, nada é gerado ==")
roteiro_sujo = "Nota InnConta\nTemos a melhor cesta de loteamentos da região.\nFale com a mesa."
ok, motivos = guarda.checar(roteiro_sujo, marca_nome="innconta")
print(("BARROU (ok)" if not ok else "PASSOU (FALHA)"), motivos)
if ok:
    FALHAS.append("roteiro de vídeo com termo proibido não foi barrado pela guarda")

print("\n== controle 'casa' banida (feedback-palavra-casa-banida-usar-innconta, CVO 23/09/2026): "
      "'a casa faz' barra, 'casamento'/'casal' passam ==")
CASA_ADVERSARIAS = [
    ("'a casa faz' deve barrar", "A casa faz sua contabilidade com regularidade.", False),
    ("'da casa' deve barrar", "Fale com o time da casa sobre sua conta.", False),
    ("'casas' plural deve barrar", "Atendemos duas casas de investimento este mês.", False),
    ("'casamento' não deve barrar", "Ajudamos a planejar as finanças antes do casamento.", True),
    ("'casal' não deve barrar", "O casal fechou o plano de regularização hoje.", True),
]
for nome, texto, deve_passar in CASA_ADVERSARIAS:
    ok, motivos = guarda.checar(texto, marca_nome="innconta")
    certo = ok == deve_passar
    print(("OK " if certo else "FALHA ") + nome, "->", ("PASSOU" if ok else "BARROU"), motivos if not ok else "")
    if not certo:
        FALHAS.append("controle 'casa': %s -> esperava %s, obteve %s (%s)" % (
            nome, "PASSOU" if deve_passar else "BARROU", "PASSOU" if ok else "BARROU", motivos))

print("=" * 3 + " texto cortado no meio da frase (COORD 06/12/2026: cartão terminava em '...datas e') ==")
CORTE = [
    ("cartão: frase cortada em ligação ('datas e') BARRA", {"card": {"texto": "A norma fixa a janela de ponta em dias úteis, excluindo feriados nacionais e datas e"}}, False),
    ("cartão: cortado sem pontuação final BARRA", {"card": {"texto": "A norma fixa a janela de ponta em dias úteis, excluindo feriados nacionais"}}, False),
    ("cartão: frase inteira PASSA (controle positivo)", {"card": {"texto": "A norma fixa a janela de ponta em dias úteis."}}, True),
    ("cartão: frase inteira que termina em 'uma.' PASSA (ponto fecha a frase)", {"card": {"texto": "Separe quem usa cada uma."}}, True),
    ("lâmina terminando em 'que' BARRA", {"laminas": [{"texto": "O prazo é o mesmo para todos que"}]}, False),
    ("lâmina inteira PASSA", {"laminas": [{"texto": "O prazo é o mesmo para todos."}]}, True),
    ("título sem pontuação mas completo PASSA", {"titulo": "As três horas que decidem a conta inteira"}, True),
    ("título cortado em 'de' BARRA", {"titulo": "As três horas que decidem a conta de"}, False),
]
for nome, spec, deve in CORTE:
    motivos = guarda._checar_texto_cortado(spec)
    certo = ((not motivos) == deve)
    print(("OK   " if certo else "FALHA") + " - " + nome, motivos)
    if not certo:
        FALHAS.append("texto cortado: %s" % nome)
import gerador  # noqa: E402
_cf = gerador.corta_frase("A REN define o critério técnico. A norma fixa a janela de ponta em dias úteis, excluindo feriados nacionais e datas e outros eventos do calendário.", 90)
certo = (_cf == "A REN define o critério técnico." and not guarda._checar_texto_cortado({"card": {"texto": _cf}}))
print(("OK   " if certo else "FALHA") + " - gerador.corta_frase devolve frases inteiras (e a guarda aceita o resultado): " + repr(_cf))
if not certo:
    FALHAS.append("corta_frase: frases inteiras")
_cf2 = gerador.corta_frase("A norma fixa a janela de ponta em dias úteis excluindo feriados nacionais e datas e outros eventos do calendário anual", 90)
certo = (not guarda._checar_texto_cortado({"card": {"texto": _cf2}}) and not _cf2.rstrip(".").endswith((" e", " de", " que")))
print(("OK   " if certo else "FALHA") + " - gerador.corta_frase: 1a frase longa corta na vírgula e fecha com ponto: " + repr(_cf2))
if not certo:
    FALHAS.append("corta_frase: frase longa")

_R = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit", "innconta", "regras.json"), encoding="utf-8"))
for nome, pg, sc, esperado in [
    ("pasta: tarifa de ponta da ANEEL -> energia", {"titulo": "Armazenamento", "url": "x"}, {"titulo": "As três horas", "texto": "A REN ANEEL define a tarifa do posto tarifário de ponta para a distribuidora."}, "energia"),
    ("pasta: ressarcimento de crédito fiscal -> fiscal", {"titulo": "Ressarcimento", "url": "x"}, {"titulo": "Crédito de imposto", "texto": "O ressarcimento de imposto na Receita Federal."}, "fiscal"),
    ("pasta: MDR do cartão -> recebiveis", {"titulo": "Cartão", "url": "x"}, {"titulo": "A conta do cartão", "texto": "O MDR e a antecipação de recebíveis."}, "recebiveis"),
    ("pasta CONTROLE NEGATIVO: texto sem nenhuma palavra das pastas -> None (a guarda reprova a peça)", {"titulo": "Quem somos", "url": "x"}, {"titulo": "Missão", "texto": "Trabalhamos com seriedade."}, None),
]:
    got = gerador.classificar_pasta(_R, pg, sc)
    certo = (got == esperado)
    print(("OK   " if certo else "FALHA") + " - " + nome + " -> " + repr(got))
    if not certo:
        FALHAS.append(nome)
print("=" * 3 + " pasta oficial, caixa de frase e número colado (COORD 06/12/2026) ==")
import pastas as _pst  # noqa: E402
import caixa as _cx  # noqa: E402
_OF = _pst.oficiais("innconta")
for nome, cond in [
    ("registro publicado lido ao rodar (57 ou mais pastas; contagem exata travaria tudo na pasta nova)", len(_OF) >= 57),
    ("'Crédito e Funding' NÃO é pasta oficial (apelido interno morto)", "Crédito e Funding" not in set(_OF.values())),
    ("'Crédito estruturado' e 'Funding para empresas médias e grandes' são oficiais (repo real)", {"Crédito estruturado", "Funding para empresas médias e grandes"} <= set(_OF.values())),
    ("slug fora do registro não vira pasta (overlay inventado é ignorado)", "inventada" not in _pst.carregar({"marca": "innconta", "pastas": {"inventada": {"nome": "Inventada", "fotos": []}}}, "innconta")),
]:
    print(("OK   " if cond else "FALHA") + " - " + nome)
    if not cond:
        FALHAS.append("pastas: " + nome)
_PECA_OK = dict(OK_, categoria="marco", pasta="credito", foto="recovery",
                texto_arte="Marco / InnConta · Crédito estruturado / Título / O que a página diz: Texto completo.")
for nome, peca, deve in [
    ("pasta oficial 'Crédito estruturado' passa (controle positivo)", _PECA_OK, True),
    ("selo com nome fora da lista oficial ('Crédito e Funding') BARRA", dict(_PECA_OK, texto_arte="Marco / InnConta · Crédito e Funding / Título / O que a página diz: Texto completo."), False),
    ("selo com nome oficial de OUTRA pasta BARRA", dict(_PECA_OK, texto_arte="Marco / InnConta · Energia / Título / O que a página diz: Texto completo."), False),
]:
    motivos = guarda.checar_arte(peca)
    certo = ((not motivos) == deve)
    print(("OK   " if certo else "FALHA") + " - " + nome, motivos)
    if not certo:
        FALHAS.append("pasta oficial: " + nome)
for nome, spec, deve_barrar in [
    ("Title Case no título BARRA", {"titulo": "Crédito Internacional: O que o Fundo Analisa"}, True),
    ("caixa de frase no título PASSA (controle positivo)", {"titulo": "Crédito <em>internacional</em>: o que o fundo analisa"}, False),
    ("rótulo de lâmina em Title Case BARRA", {"laminas": [{"rotulo": "Fase de Teste", "texto": "x."}]}, True),
    ("rótulo de lâmina em caixa de frase PASSA", {"laminas": [{"rotulo": "Fase de teste", "texto": "x."}]}, False),
    ("sigla e nome próprio no meio não contam como Title Case (IBS e CBS: o imposto...)", {"titulo": "IBS e CBS: o imposto sai de dentro do preço"}, False),
]:
    motivos = guarda._checar_caixa_de_frase(spec)
    certo = (bool(motivos) == deve_barrar)
    print(("OK   " if certo else "FALHA") + " - " + nome, motivos)
    if not certo:
        FALHAS.append("caixa de frase: " + nome)
_c = _cx.caixa_de_frase("Crédito Internacional: O que o Fundo Analisa")
certo = (_c == "Crédito internacional: o que o fundo analisa")
print(("OK   " if certo else "FALHA") + " - caixa_de_frase corrige o exemplo da COORD: " + repr(_c))
if not certo:
    FALHAS.append("caixa_de_frase exemplo")
try:
    import arte_v2 as _av
    from playwright.sync_api import sync_playwright
    with sync_playwright() as _pw:
        _b = _pw.chromium.launch()
        for nome, extra, deve_colar in [
            ("número grande + unidade com o CSS do gerador: folga suficiente (controle positivo)", "", False),
            ("número grande encostado na unidade (margin 0) é DETECTADO como colado (controle negativo)", ".big small{margin-left:0!important}", True),
        ]:
            pg = _b.new_page(viewport={"width": 1080, "height": 1350})
            pg.set_content("<style>%s%s</style><div class='p'><div class='big' style='font-size:300px'>1%%<small>alíquota</small></div></div>" % (_av.CSS.replace("GRAO", ""), extra))
            colou = bool(_av.numero_colado(pg))
            pg.close()
            certo = (colou == deve_colar)
            print(("OK   " if certo else "FALHA") + " - " + nome + " (colado=%s)" % colou)
            if not certo:
                FALHAS.append("colado: " + nome)
        _b.close()
except ImportError:
    print("(aviso) playwright indisponível aqui: prova do número colado ficou para o ambiente com navegador")

print("\n===")
# foto clara (07/12/2026): a guarda exigia ilustração que a arte não desenha e barrou as 6 peças aprovadas de 06/12
_FC = {"canal": "instagram", "formato": "feed", "arte": "v2", "foto": "recovery", "categoria": "marco", "pasta": "credito",
       "texto_arte": "Marco / InnConta · Crédito estruturado / Título."}
for nome, peca, quer in (("foto clara sem ilustração passa", _FC, False), ("foto clara SEM FOTO barra", dict(_FC, foto=""), True)):
    got = guarda.checar_arte(peca, "innconta")
    barrou = any(("ilustra" in m) or ("foto" in m) for m in got)
    print(("OK   - " if barrou == quer else "FALHA - ") + nome, got)
    if barrou != quer:
        FALHAS.append(nome)
_fc, guarda._foto_clara = guarda._foto_clara, lambda kit: False
if not any("ilustra" in m for m in guarda.checar_arte(_FC, "innconta")):
    FALHAS.append("marca sem foto clara deixou passar peça sem ilustração")
guarda._foto_clara = _fc

if FALHAS:
    print("FALHOU (%d):" % len(FALHAS))
    for f in FALHAS:
        print(" -", f)
    sys.exit(1)
print("TODAS AS PROVAS PASSARAM (%d reais liberadas, %d adversárias + 1 cliente-real + 1 roteiro de vídeo barrados, "
      "falha fechada provada)." % (len(reais), len(ADVERSARIAS)))
