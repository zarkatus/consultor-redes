# -*- coding: utf-8 -*-
"""Caixa de frase em português (COORD 06/12/2026: título em "Crédito Internacional: O que o Fundo Analisa" é inglês).
`title_case` detecta; `caixa_de_frase` corrige (primeira letra maiúscula; depois de ':' minúscula; siglas, palavras com
dígito e a palavra logo após ':' ou '.' preservadas como o autor escreveu quando já eram siglas; o resto em minúscula)."""
import re

_LIGACOES = {"de", "do", "da", "dos", "das", "e", "em", "na", "no", "nas", "nos", "a", "o", "as", "os", "que", "com", "para",
             "por", "ou", "um", "uma", "ao", "aos", "se", "como", "mas", "pelo", "pela", "sobre", "entre"}


def _tokens(t):
    """[(inicio, fim, palavra)] fora de tags HTML."""
    sem = [(m.start(), m.end()) for m in re.finditer(r"<[^>]+>", t)]
    out = []
    for m in re.finditer(r"[^\W\d_][\w'’-]*", t):
        if any(a <= m.start() < b for a, b in sem):
            continue
        out.append((m.start(), m.end(), m.group()))
    return out


def _conta(w):
    """Palavra de conteúdo candidata a Title Case: >= 3 letras, não é ligação, não é sigla (2+ maiúsculas), sem dígito."""
    return len(w) >= 3 and w.lower() not in _LIGACOES and not re.search(r"\d", w) and not (len(re.findall(r"[A-ZÀ-Ý]", w)) >= 2)


def title_case(t):
    """True se a maioria (>= 60%) das palavras de conteúdo, fora a 1a, começa com maiúscula."""
    toks = _tokens(t)[1:]
    cand = [w for _a, _b, w in toks if _conta(w)]
    if not cand:
        return False
    return sum(1 for w in cand if w[0].isupper()) / len(cand) >= 0.6


def caixa_de_frase(t):
    """Texto em caixa de frase: só a 1a palavra (e a 1a depois de ponto final) mantém a maiúscula; siglas e números intactos."""
    if not title_case(t):
        return t
    out, ultimo = [], 0
    for i, (a, b, w) in enumerate(_tokens(t)):
        out.append(t[ultimo:a])
        ant = t[:a].rstrip()
        inicio = (i == 0) or ant.endswith((".", "?", "!"))  # depois de ":" segue minúscula (português)
        sigla = len(re.findall(r"[A-ZÀ-Ý]", w)) >= 2 or bool(re.search(r"\d", w))
        out.append(w if (sigla or inicio) else w[0].lower() + w[1:])
        ultimo = b
    out.append(t[ultimo:])
    return "".join(out)
