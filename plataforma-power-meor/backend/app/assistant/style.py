"""Corrector de estilo MEOR: reglas explícitas del manual de voz y marca.

Cada regla es determinista y explica lo que cambió. No hay modelos de lenguaje:
el asistente nunca agrega información, solo corrige forma.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

UNIT = r"(?:m²|ft²|m2|ft2|kVA|KVA|MXN|USD|MDP|mdp|SF|sf|km|m\b)"


@dataclass
class Change:
    rule: str
    label: str
    before: str
    after: str


@dataclass
class StyleResult:
    text: str
    changes: list[Change] = field(default_factory=list)


def _thousands(m: re.Match) -> str:
    n = m.group(1)
    return f"{int(n):,}"


_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF️]")

# (id, etiqueta, patrón, reemplazo, banderas)
RULES: list[tuple[str, str, str, object, int]] = [
    ("exclamacion", "Sin signos de exclamación (voz institucional)", r"¡", "", 0),
    ("exclamacion", "Sin signos de exclamación (voz institucional)", r"!+", ".", 0),
    ("emoji", "Sin emoji", _EMOJI.pattern, "", 0),
    ("marca-meor", "Nombre exacto: MEOR", r"(?<![@./\w])meor(?!\w|\.\w)", "MEOR", re.I),
    ("marca-hubspark", "Nombre exacto: HubsPark", r"\bhubs\s?park\b", "HubsPark", re.I),
    ("marca-onehub", "Nombre exacto: One Hub Solution", r"\bone\s?hub(?:\s?solutions?)?\b", "One Hub Solution", re.I),
    ("clase-a", "«Clase A» con A mayúscula", r"\bclase\s+a\b", "Clase A", re.I),
    ("clase-a", "«Class A» con A mayúscula", r"\bclass\s+a\b", "Class A", re.I),
    ("unidad-m2", "Unidad m²", r"(?<=\d)\s?(?:mts?2|m2|m\^2|mts?\.?\s?cuadrados|metros\s+cuadrados)\b", " m²", re.I),
    ("unidad-ft2", "Unidad ft²", r"(?<=\d)\s?(?:ft2|ft\^2|pies\s+cuadrados)\b", " ft²", re.I),
    ("unidad-kva", "Unidad kVA", r"(?<=\d)\s?kva\b", " kVA", re.I),
    ("miles", "Separador de miles con coma", rf"(?<![\d.,])(\d{{4,}})(?=\s?{UNIT})", _thousands, 0),
    ("espacios", "Espacios dobles", r"[ \t]{2,}", " ", 0),
    ("espacios", "Sin espacio antes de puntuación", r"\s+([,.;:])", r"\1", 0),
    ("puntos", "Puntos repetidos", r"\.{2}(?!\.)", ".", 0),
]


def fix(text: str) -> StyleResult:
    out = StyleResult(text=text)
    for rule_id, label, pattern, repl, flags in RULES:
        rx = re.compile(pattern, flags)
        new = rx.sub(repl, out.text)  # type: ignore[arg-type]
        if new != out.text:
            for m in rx.finditer(out.text):
                after = rx.sub(repl, m.group(0)) if not callable(repl) else repl(m)  # type: ignore[arg-type]
                out.changes.append(Change(rule_id, label, m.group(0), after))
            out.text = new
    return out


# ---------------------------------------------------------------------------
# Compactar
# ---------------------------------------------------------------------------

FILLERS_ES = [
    "es importante mencionar que", "es importante señalar que", "cabe mencionar que", "cabe señalar que", "cabe destacar que",
    "vale la pena mencionar que", "en este sentido,", "en este sentido", "por otro lado,", "de igual manera,", "asimismo,",
    "sin lugar a dudas,", "sin lugar a dudas", "como se mencionó anteriormente,", "con el objetivo de", "con la finalidad de",
    "en el caso de", "a efecto de", "de manera importante", "realmente", "básicamente", "prácticamente", "muy ",
]
FILLERS_EN = ["it is important to note that", "it is worth mentioning that", "in this regard,", "on the other hand,",
              "basically", "really ", "very ", "in order to"]
REPLACE_ES = {"con el objetivo de": "para", "con la finalidad de": "para", "a efecto de": "para", "en el caso de": "en"}


def compact(text: str, max_words: int | None = None, lang: str = "es") -> StyleResult:
    out = fix(text)
    for f in (FILLERS_ES if lang == "es" else FILLERS_EN):
        rx = re.compile(re.escape(f), re.I)
        if rx.search(out.text):
            repl = REPLACE_ES.get(f, "") if lang == "es" else ("to" if f == "in order to" else "")
            out.text = rx.sub(repl, out.text)
            out.changes.append(Change("relleno", "Frase de relleno eliminada", f.strip(), repl))
    out.text = re.sub(r"[ \t]{2,}", " ", out.text)
    out.text = re.sub(r"(^|[.!?]\s+)([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), out.text.strip())
    if max_words:
        words = out.text.split()
        if len(words) > max_words:
            sentences = re.split(r"(?<=[.;])\s+", out.text)
            kept, count = [], 0
            for s in sentences:
                n = len(s.split())
                if count + n > max_words:
                    break
                kept.append(s)
                count += n
            short = " ".join(kept) if kept else " ".join(words[:max_words]).rstrip(",;:") + "."
            out.changes.append(Change("longitud", f"Recortado a {max_words} palabras o menos", f"{len(words)} palabras", f"{len(short.split())} palabras"))
            out.text = short
    return out


def words(text: str) -> int:
    return len(re.findall(r"\w+", text))
