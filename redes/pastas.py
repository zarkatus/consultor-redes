# -*- coding: utf-8 -*-
"""Leitura ÚNICA das pastas (frentes) de uma marca. 06/12/2026 (CVO: "tudo da InnConta precisa identificar a que pasta
funciona"; COORD: o nome no selo é sempre o OFICIAL, a lista vive num registro único).

Fontes:
  1. o registro oficial declarado em `regras.json` -> `pastas_registro` (URL ou caminho relativo ao kit da marca), LIDO AO
     RODAR (07/12: InnConta = `innconta.com.br/dados/pastas.json`, gerado pelo site). Sem espelho e sem lista no código;
  2. `regras.json` -> `pastas` ({slug: {fotos[], palavras[]}}): só o que o classificador e a arte precisam.

Falha FECHADA: marca que declara registro e não consegue lê-lo fica com zero pastas (a guarda reprova; nada sai com nome
velho). Quem precisa de pasta chama `carregar(regras, marca)`; ninguém lê `regras.pastas` direto."""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

RAIZ = os.path.dirname(os.path.abspath(__file__))
_STOP = {"de", "do", "da", "dos", "das", "e", "em", "para", "por", "com", "ou", "a", "o", "as", "os"}


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).lower()


_CACHE = {}  # origem -> JSON lido (um download por processo; falha não é guardada)


def _regras_do_kit(marca):
    try:
        with open(os.path.join(RAIZ, "kit", marca, "regras.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _ler_registro(origem, marca):
    if origem in _CACHE:
        return _CACHE[origem]
    erro = None
    for tentativa in range(3):
        try:
            if origem.startswith("https://"):
                req = urllib.request.Request(origem, headers={"User-Agent": "consultor-redes"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    d = json.loads(r.read().decode("utf-8"))
            else:
                with open(os.path.join(RAIZ, "kit", marca, origem), encoding="utf-8") as fh:
                    d = json.load(fh)
            if not d.get("pastas"):
                raise ValueError("registro sem pastas")
            _CACHE[origem] = d
            return d
        except (OSError, ValueError, AttributeError) as e:
            erro = e
            if not origem.startswith("https://"):
                break
            time.sleep(2 * tentativa)
    print("registro de pastas ILEGÍVEL (%s): %s" % (origem, erro), file=sys.stderr)
    return {}


def oficiais(marca, idioma=None, regras=None):
    """{slug: nome no idioma} do registro oficial da marca ({} se a marca não declara registro ou ele está ilegível).
    `nome_en`/`nome_es` vazio = nome em português."""
    origem = (regras or {}).get("pastas_registro") or _regras_do_kit(marca).get("pastas_registro")
    if not origem:
        return {}
    campo = "nome_%s" % str(idioma or "pt").lower()[:2]
    out = {}
    for p in _ler_registro(origem, marca).get("pastas") or []:
        nome = str(p.get(campo) or p.get("nome") or "").strip()
        if p.get("slug") and nome:
            out[p["slug"]] = nome
    return out


def _palavras_do_nome(nome):
    n = _sem_acento(nome)
    toks = [t for t in re.findall(r"[a-z0-9+]+", n) if t not in _STOP and len(t) >= 6]
    return [n] + toks


def carregar(regras, marca=None, idioma=None):
    """{slug: {"nome", "fotos", "palavras"}}. Com registro declarado, só entram as pastas dele (slug de regras que não existe
    no registro é ignorado); pasta oficial sem overlay herda palavras do próprio nome em português."""
    marca = marca or (regras or {}).get("marca")
    idioma = idioma or (regras or {}).get("idioma")
    ov = (regras or {}).get("pastas") or {}
    declara = bool((regras or {}).get("pastas_registro") or (marca and _regras_do_kit(marca).get("pastas_registro")))
    if not declara:
        return {k: {"nome": v.get("nome"), "fotos": list(v.get("fotos") or []), "palavras": list(v.get("palavras") or [])}
                for k, v in ov.items() if v.get("nome")}
    pt = oficiais(marca, "pt", regras)
    out = {}
    for slug, nome in oficiais(marca, idioma, regras).items():
        o = ov.get(slug) or {}
        out[slug] = {"nome": nome, "fotos": list(o.get("fotos") or []),
                     "palavras": list(o.get("palavras") or []) or _palavras_do_nome(pt.get(slug) or nome)}
    return out


def nomes_oficiais(regras, marca=None, idioma=None):
    return {v["nome"] for v in carregar(regras, marca, idioma).values()}
