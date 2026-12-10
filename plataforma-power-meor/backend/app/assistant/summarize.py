"""Resumen extractivo con TextRank (algoritmo de grafos, sin modelos).

Divide el texto en oraciones, mide cuánto vocabulario comparten y elige las
más centrales. Solo devuelve oraciones del texto original: no inventa nada.
"""

from __future__ import annotations

import math
import re

STOP_ES = set("""a al algo algunas algunos ante antes como con contra cual cuales cuando de del desde donde dos e el ella ellas ellos en entre era
es esa esas ese eso esos esta estas este esto estos fue fueron ha han hasta hay la las le les lo los mas más me mi mis muy ni no nos o otra otras
otro otros para pero por que qué se sea ser si sin sobre son su sus también tan te tiene tienen todo todos tu un una unas uno unos y ya""".split())
STOP_EN = set("""a an and are as at be been but by for from has have in is it its of on or that the their this to was were which will with""".split())


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip(" •-–\t") for p in parts if len(p.strip().split()) >= 4]


def _tokens(s: str, stop: set[str]) -> set[str]:
    return {w for w in re.findall(r"[a-záéíóúñü0-9]+", s.lower()) if w not in stop and len(w) > 2}


def textrank(text: str, k: int = 3, lang: str = "es") -> list[str]:
    sents = sentences(text)
    if len(sents) <= k:
        return sents
    stop = STOP_ES if lang == "es" else STOP_EN
    toks = [_tokens(s, stop) for s in sents]
    n = len(sents)
    w = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j and toks[i] and toks[j]:
                common = len(toks[i] & toks[j])
                if common:
                    w[i][j] = common / (math.log(len(toks[i]) + 1) + math.log(len(toks[j]) + 1))
    score = [1.0] * n
    for _ in range(30):
        new = []
        for i in range(n):
            s = 0.0
            for j in range(n):
                if w[j][i]:
                    s += w[j][i] / (sum(w[j]) or 1) * score[j]
            new.append(0.15 + 0.85 * s)
        score = new
    # Ligera preferencia por oraciones con cifras: el tono MEOR guía con números.
    score = [sc * (1.15 if re.search(r"\d", sents[i]) else 1) for i, sc in enumerate(score)]
    top = sorted(range(n), key=lambda i: -score[i])[:k]
    return [sents[i] for i in sorted(top)]
