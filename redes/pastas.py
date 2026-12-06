# -*- coding: utf-8 -*-
"""Leitura ÚNICA das pastas (frentes) de uma marca. 06/12/2026 (CVO: "tudo da InnConta precisa identificar a que pasta
funciona"; COORD: o nome no selo é sempre o OFICIAL, a lista vive num registro único).

Fontes, nesta ordem:
  1. `kit/<marca>/pastas-oficiais.json` ({"pastas": {slug: {"nome": ...}}}): o registro oficial (hoje espelho de
     `innconta-site/pastas.html`; a aba "InnConta Pasta" cria `innconta-site/dados/pastas.json`, que o substitui aqui);
  2. `regras.json` -> `pastas` ({slug: {fotos[], palavras[], nome?}}): só o que o classificador e a arte precisam
     (fotos do tema, palavras-chave). Com o registro presente o `nome` vem SEMPRE dele; sem registro, vale o `nome` de regras.

Quem precisa de pasta (gerador, guarda, arte) chama `carregar(regras, marca)`; ninguém lê `regras.pastas` direto."""
import json
import os
import re
import unicodedata

RAIZ = os.path.dirname(os.path.abspath(__file__))
_STOP = {"de", "do", "da", "dos", "das", "e", "em", "para", "por", "com", "ou", "a", "o", "as", "os"}


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).lower()


def oficiais(marca):
    """{slug: nome} do registro oficial da marca ({} se a marca não tem registro)."""
    try:
        with open(os.path.join(RAIZ, "kit", marca, "pastas-oficiais.json"), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return {}
    return {k: str((v or {}).get("nome") or "").strip() for k, v in (d.get("pastas") or {}).items() if (v or {}).get("nome")}


def _palavras_do_nome(nome):
    n = _sem_acento(nome)
    toks = [t for t in re.findall(r"[a-z0-9+]+", n) if t not in _STOP and len(t) >= 6]
    return [n] + toks


def carregar(regras, marca=None):
    """{slug: {"nome", "fotos", "palavras"}}. Com registro oficial, só entram as pastas dele (slug de regras que não existe
    no registro é ignorado: não há como sair com nome fora da lista); pasta oficial sem overlay herda palavras do próprio nome."""
    marca = marca or (regras or {}).get("marca")
    of = oficiais(marca) if marca else {}
    ov = (regras or {}).get("pastas") or {}
    if not of:
        return {k: {"nome": v.get("nome"), "fotos": list(v.get("fotos") or []), "palavras": list(v.get("palavras") or [])}
                for k, v in ov.items() if v.get("nome")}
    out = {}
    for slug, nome in of.items():
        o = ov.get(slug) or {}
        out[slug] = {"nome": nome, "fotos": list(o.get("fotos") or []),
                     "palavras": list(o.get("palavras") or []) or _palavras_do_nome(nome)}
    return out


def nomes_oficiais(regras, marca=None):
    return {v["nome"] for v in carregar(regras, marca).values()}
