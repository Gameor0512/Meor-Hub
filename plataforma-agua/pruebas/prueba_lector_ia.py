# -*- coding: utf-8 -*-
"""Pruebas de lector_ia.py sin llamar a la API (no generan costo): respuestas simuladas del modelo.

Uso:  python pruebas/prueba_lector_ia.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

import anthropic  # noqa: E402
import httpx2  # noqa: E402
from PIL import Image  # noqa: E402

import lector_ia  # noqa: E402

fallas = 0


def ok(cond, texto):
    global fallas
    print(("  OK   " if cond else "  FALLA ") + texto)
    if not cond:
        fallas += 1


def foto(ancho=4000, alto=3000) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (ancho, alto), (200, 200, 200)).save(b, "JPEG")
    return b.getvalue()


class Falso:
    """Cliente simulado: guarda la última solicitud y devuelve la respuesta indicada."""

    def __init__(self, respuesta=None, error=None):
        self.respuesta, self.error, self.ultima = respuesta, error, None
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.ultima = kw
        if self.error:
            raise self.error
        return self.respuesta


def respuesta(datos: dict | None, stop="end_turn"):
    contenido = [SimpleNamespace(type="thinking", thinking="")]
    if datos is not None:
        contenido.append(SimpleNamespace(type="text", text=json.dumps(datos)))
    return SimpleNamespace(content=contenido, stop_reason=stop, model=lector_ia.MODELO,
                           usage=SimpleNamespace(input_tokens=1200, output_tokens=300))


def transcripcion(**kw):
    t = {"legible": True, "digitos_negros": "04860", "primer_rojo": 7, "seguro": True, "etiqueta": "Nave 1", "nota": ""}
    t.update(kw)
    return t


def error_api(clase, codigo, mensaje="x"):
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx2.Response(codigo, request=req, json={"error": {"message": mensaje}})
    return clase(mensaje, response=resp, body=None)


tmp = Path(tempfile.mkdtemp())
lector_ia.DATOS_LOCALES = tmp
lector_ia.estado = lambda: {"sdk": True, "clave": "equipo", "modelo": lector_ia.MODELO, "activa": True}

print("== Regla de redondeo (la aplica el código, no el modelo)")
ok(lector_ia.lectura_de(transcripcion(primer_rojo=7)) == 4861, "negros 04860, rojo 7 -> 4861")
ok(lector_ia.lectura_de(transcripcion(primer_rojo=4)) == 4860, "rojo 4 -> 4860")
ok(lector_ia.lectura_de(transcripcion(primer_rojo=5)) == 4861, "rojo 5 -> 4861")
ok(lector_ia.lectura_de(transcripcion(primer_rojo=-1)) == 4860, "sin rodillo rojo -> 4860")
ok(lector_ia.lectura_de(transcripcion(digitos_negros="0 4 8 6 0", primer_rojo=2)) == 4860, "ignora espacios")
ok(lector_ia.lectura_de(transcripcion(legible=False)) is None, "ilegible -> sin lectura")
ok(lector_ia.lectura_de(transcripcion(digitos_negros="")) is None, "sin dígitos -> sin lectura")

print("== Imagen")
tipo, datos = lector_ia.preparar_imagen(foto())
img = Image.open(io.BytesIO(__import__("base64").b64decode(datos)))
ok(tipo == "image/jpeg" and max(img.size) == lector_ia.LADO_MAXIMO, f"foto 4000x3000 reducida a {img.size}")
try:
    lector_ia.preparar_imagen(b"no es imagen")
    ok(False, "archivo no imagen debe fallar")
except lector_ia.ErrorIA as e:
    ok("no se pudo abrir" in str(e), f"archivo no imagen: {e}")

print("== Solicitud y respuesta")
f = Falso(respuesta(transcripcion()))
lector_ia._cliente = lambda clave=None: f
r = lector_ia.leer(foto(), "N1")
k = f.ultima
ok(r["lectura"] == 4861 and r["seguro"], f"lectura {r['lectura']}, segura")
ok(k["model"] == "claude-opus-5-5", "modelo claude-opus-5-5")
ok(k["fallbacks"] == "default" and k["betas"] == ["server-side-fallback-2026-07-01"], "respaldo ante rechazo activado")
ok(k["output_config"]["effort"] == "medium" and k["output_config"]["format"]["type"] == "json_schema", "esfuerzo y formato JSON")
ok("thinking" not in k and "temperature" not in k, "sin parámetros que Opus 5.5 rechaza")
ok(k["messages"][0]["content"][0]["type"] == "image", "la foto va antes de las instrucciones")
ok(abs(r["costo_usd"] - (1200 * 4 + 300 * 20) / 1e6) < 1e-9, f"costo estimado {r['costo_usd']} USD")
linea = json.loads((tmp / "bitacora_ia.jsonl").read_text(encoding="utf-8").splitlines()[-1])
ok(linea["medidor"] == "N1" and linea["lectura"] == 4861 and linea["tokens"]["entrada"] == 1200, "bitácora de IA registrada")
ok("sk-ant" not in (tmp / "bitacora_ia.jsonl").read_text(encoding="utf-8"), "la bitácora no contiene la clave")

f.respuesta = respuesta(transcripcion(seguro=False, nota="Rodillo a medio giro"))
r = lector_ia.leer(foto(), "N2")
ok(r["lectura"] == 4861 and not r["seguro"] and r["nota"], "no segura: se propone pero se marca")

f.respuesta = respuesta(transcripcion(legible=False, digitos_negros=""))
r = lector_ia.leer(foto(), "N3A")
ok(r["lectura"] is None, "foto ilegible: sin propuesta")

print("== Rechazos y errores")
f.respuesta = respuesta(None, stop="refusal")
try:
    lector_ia.leer(foto(), "N4")
    ok(False, "rechazo debe avisar")
except lector_ia.ErrorIA as e:
    ok("a mano" in str(e), f"rechazo: {e}")
for clase, codigo, mensaje, espera in [
    (anthropic.AuthenticationError, 401, "invalid x-api-key", "no es válida"),
    (anthropic.PermissionDeniedError, 403, "forbidden", "permiso"),
    (anthropic.RateLimitError, 429, "rate", "ocupada"),
    (anthropic.BadRequestError, 400, "Your credit balance is too low", "saldo"),
    (anthropic.InternalServerError, 500, "boom", "no respondió"),
]:
    f.error = error_api(clase, codigo, mensaje)
    try:
        lector_ia.leer(foto(), "MACRO")
        ok(False, f"{clase.__name__} debe avisar")
    except lector_ia.ErrorIA as e:
        ok(espera in str(e), f"{clase.__name__}: {e}")
f.error = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
try:
    lector_ia.leer(foto(), "MACRO")
except lector_ia.ErrorIA as e:
    ok("conexión" in str(e), f"sin internet: {e}")

print("== Clave")
try:
    lector_ia.guardar_clave("hola")
    ok(False, "clave con formato inválido debe rechazarse")
except lector_ia.ErrorIA as e:
    ok("sk-ant-" in str(e), f"formato inválido: {e}")
ok(not any("sk-ant" in p.read_text(encoding="utf-8", errors="ignore") for p in AQUI.rglob("*.py") if p.name != "prueba_lector_ia.py"
           and p.name != "lector_ia.py"), "ningún archivo de código contiene una clave")
ok(not (AQUI / "config.json").exists() or "sk-ant" not in (AQUI / "config.json").read_text(encoding="utf-8"), "config.json no guarda la clave")

print("\nResultado:", "todo bien" if not fallas else f"{fallas} fallas")
sys.exit(1 if fallas else 0)
