"""Prova: a legenda da InnConta no Instagram nomeia a pasta (26/10/2026). Positivo + controles negativos."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pastas  # noqa: E402
import publicar  # noqa: E402

NL = chr(10) * 2
base = "Gancho." + NL + "Corpo." + NL + "innconta.com.br/frente/contas-consumo"
falhas = []


def prova(nome, ok):
    print(("OK   - " if ok else "FALHA - ") + nome)
    if not ok:
        falhas.append(nome)


ic = lambda t, p=None: publicar._com_pasta(t, p or {}, "innconta")
r = ic(base)
oficial = pastas.oficiais("innconta")
prova("registro lido ao rodar (>= 57 pastas)", len(oficial) >= 57)
prova("pasta entra logo apos o gancho, na linha do site", r.split(NL)[1] == "\U0001F4C2 InnConta · " + oficial["consumo"]
      if "contas-consumo" in oficial else r == base)
base = "Gancho." + NL + "Corpo." + NL + "innconta.com.br/frente/energia"
r = ic(base)
prova("link /frente/<slug> vale", r.split(NL)[1] == "\U0001F4C2 InnConta · " + oficial["energia"])
prova("gancho continua a 1a linha", r.split(NL)[0] == "Gancho.")
prova("idempotente (reconciliacao compara o mesmo texto)", ic(r) == r)
for idioma in ("pt", "en", "es"):
    for slug in ("agro", "privacidade", "reforma"):
        esperado = "\U0001F4C2 InnConta · " + pastas.oficiais("innconta", idioma)[slug]
        prova("%s/%s: %s" % (idioma, slug, esperado), ic("G." + NL + "C.", {"pasta": slug, "idioma": idioma}).split(NL)[1] == esperado)
ja = "G." + NL + "C." + NL + "InnConta · " + oficial["agro"]
prova("legenda do gerador ja nomeia a pasta: nao duplica", ic(ja, {"pasta": "agro"}) == ja)
prova("controle NEGATIVO: outra marca intacta", publicar._com_pasta(base, {}, "fairco") == base)
prova("controle NEGATIVO: sem pasta (feriado) intacto", ic("Feriado." + NL + "Texto") == "Feriado." + NL + "Texto")
prova("controle NEGATIVO: slug fora do registro nao vira pasta", ic("G." + NL + "C.", {"pasta": "inventada"}) == "G." + NL + "C.")
fora = {"marca": "x", "pastas_registro": "nao-existe.json", "pastas": {"agro": {"nome": "Velho"}}}
prova("controle NEGATIVO: registro ilegivel = zero pastas (falha fechada)", pastas.carregar(fora, "x") == {})
print("TODAS AS PROVAS PASSARAM" if not falhas else "FALHARAM: %s" % falhas)
sys.exit(1 if falhas else 0)
