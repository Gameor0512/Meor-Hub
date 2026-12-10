"""Capa de IA intercambiable.

El proveedor se elige con AI_PROVIDER. Hoy solo existe el simulado, porque aún
no hay proveedor autorizado. Para conectar uno real (API externa autorizada u
Ollama/vLLM local) se implementa `AIProvider` y se registra en `get_provider`.

Reglas que toda implementación respeta (sección 6.2 del documento de alcance):
  - No inventa cifras, fuentes ni hechos: si el texto de entrada no trae un dato,
    el resultado no lo agrega.
  - Devuelve propuestas; el usuario decide si las aplica.
  - Cada llamada se registra en la bitácora (quién, qué operación, tamaño), sin
    guardar el contenido enviado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Protocol

Tone = Literal["ejecutivo", "comercial", "tecnico"]


@dataclass
class Suggestion:
    text: str
    provider: str
    simulated: bool
    notes: list[str]


class AIProvider(Protocol):
    name: str

    def rewrite(self, text: str, tone: Tone, language: str, max_words: int | None) -> Suggestion: ...


class MockProvider:
    """Proveedor simulado y determinista: no envía nada fuera de la plataforma."""

    name = "simulado"

    def rewrite(self, text: str, tone: Tone, language: str, max_words: int | None) -> Suggestion:
        clean = re.sub(r"\s+", " ", text).strip()
        clean = clean.replace("!", ".").replace("¡", "")
        words = clean.split(" ")
        notes = ["Respuesta simulada: aún no hay proveedor de IA autorizado."]
        if max_words and len(words) > max_words:
            clean = " ".join(words[:max_words]).rstrip(",;:") + "."
            notes.append(f"Recortado a {max_words} palabras.")
        if clean and not clean[0].isupper():
            clean = clean[0].upper() + clean[1:]
        return Suggestion(text=clean, provider=self.name, simulated=True, notes=notes)


class DisabledProvider:
    name = "deshabilitado"

    def rewrite(self, *args, **kwargs) -> Suggestion:  # noqa: ARG002
        raise RuntimeError("La IA está deshabilitada en esta instalación.")


def get_provider(kind: str) -> AIProvider:
    if kind == "mock":
        return MockProvider()
    return DisabledProvider()
