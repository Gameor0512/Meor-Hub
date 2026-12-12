# -*- coding: utf-8 -*-
"""
Lectura del odómetro de un medidor de agua con la API de Claude (opcional).

Solo se usa cuando la persona pulsa «Leer con IA»: la foto se envía a Anthropic y la respuesta es una
sugerencia que la persona compara con la foto antes de guardar. La validación contra el Excel no cambia.

El modelo solo transcribe lo que ve (rodillos negros y primer rodillo rojo); la regla de redondeo
(rodillo rojo en 5 o más suma un m³) se aplica aquí, igual que la indica la plataforma a quien captura.

Credenciales, en este orden: la clave guardada en el Administrador de credenciales de Windows desde
Configuración, o lo que el SDK encuentre por su cuenta (ANTHROPIC_API_KEY o `ant auth login`).
Nunca se escriben en config.json ni en el repositorio.
"""
from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import re
from pathlib import Path

MODELO = "claude-opus-5-5"          # modelo por omisión
ESFUERZO = "medium"
BETA_RESPALDO = "server-side-fallback-2026-07-01"
# Modelos que se pueden elegir. Precio de lista de Anthropic en USD por millón de tokens (consultado el
# 11-dic-2026); el razonamiento se cobra como salida. «respaldo»: si el modelo declina leer una foto, la API
# reintenta con otro modelo (Haiku 5.5 no lo admite).
MODELOS = {
    "claude-opus-5-5": {"nombre": "Claude Opus 5.5", "entrada": 4.00, "salida": 20.00, "respaldo": True,
                        "nota": "Recomendado: el más preciso de uso general."},
    "claude-sonnet-5-5": {"nombre": "Claude Sonnet 5.5", "entrada": 2.00, "salida": 10.00, "respaldo": True,
                          "nota": "La mitad del costo; buena precisión."},
    "claude-haiku-5-5": {"nombre": "Claude Haiku 5.5", "entrada": 0.10, "salida": 0.50, "respaldo": False,
                         "nota": "El más económico; revisa con más cuidado sus lecturas."},
    "claude-fable-5-2": {"nombre": "Claude Fable 5.2", "entrada": 8.00, "salida": 40.00, "respaldo": True,
                         "nota": "El más capaz y el más caro; para fotos difíciles."},
}
PRECIO_MTOK = {"entrada": MODELOS[MODELO]["entrada"], "salida": MODELOS[MODELO]["salida"]}
LADO_MAXIMO = 1568                                  # px: más grande no mejora la lectura y cuesta más
SERVICIO_CLAVE = "MEOR Hub - Lecturas de agua"
USUARIO_CLAVE = "anthropic-api"
USUARIO_ADMIN = "anthropic-admin"     # clave de administrador, opcional: solo para consultar el gasto oficial
DATOS_LOCALES = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "Agua"

INSTRUCCIONES = """Eres un lector de medidores de agua. Recibes una foto del medidor de un parque industrial.
Transcribe el odómetro (los rodillos numéricos), sin calcular nada:
- digitos_negros: los dígitos de los rodillos negros o de fondo blanco, de izquierda a derecha, que son los m³ completos. Solo dígitos, sin espacios ni separadores.
- primer_rojo: el dígito del primer rodillo rojo (el que sigue a los negros). Si no hay rodillos rojos, -1.
- Si un rodillo está entre dos números, escribe el menor y marca seguro como false.
- Ignora las agujas, los números impresos de la carátula (número de serie, modelo, Qn, año) y cualquier texto o etiqueta agregada a la foto.
- etiqueta: el texto de la etiqueta o letrero que identifica el medidor, si la foto lo trae (por ejemplo «Nave 1»); vacío si no.
- legible: false si el odómetro no se ve o no se distinguen los dígitos; en ese caso digitos_negros va vacío.
- nota: una frase breve en español solo si hay algo que la persona deba revisar (reflejo, rodillo a medio giro, foto movida); vacío si no."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "legible": {"type": "boolean"},
        "digitos_negros": {"type": "string"},
        "primer_rojo": {"type": "integer"},
        "seguro": {"type": "boolean"},
        "etiqueta": {"type": "string"},
        "nota": {"type": "string"},
    },
    "required": ["legible", "digitos_negros", "primer_rojo", "seguro", "etiqueta", "nota"],
    "additionalProperties": False,
}


class ErrorIA(Exception):
    """Error con un mensaje listo para mostrar a la persona."""


# ---------------------------------------------------------------- credenciales
def _keyring():
    try:
        import keyring
        return keyring
    except Exception:  # noqa: BLE001
        return None


def clave_guardada(usuario: str = USUARIO_CLAVE) -> str:
    kr = _keyring()
    if not kr:
        return ""
    try:
        return kr.get_password(SERVICIO_CLAVE, usuario) or ""
    except Exception:  # noqa: BLE001
        return ""


def guardar_clave(clave: str) -> None:
    clave = (clave or "").strip()
    if not re.fullmatch(r"sk-ant-[A-Za-z0-9_\-]{20,}", clave):
        raise ErrorIA("Eso no parece una clave de la API de Anthropic: empieza con «sk-ant-».")
    cliente = _cliente(clave)
    try:
        cliente.models.retrieve(MODELO)          # comprobación sin costo: no genera tokens
    except Exception as error:  # noqa: BLE001
        raise ErrorIA(_mensaje(error)) from None
    kr = _keyring()
    if not kr:
        raise ErrorIA("No se pudo usar el Administrador de credenciales de Windows en este equipo.")
    kr.set_password(SERVICIO_CLAVE, USUARIO_CLAVE, clave)


def quitar_clave(usuario: str = USUARIO_CLAVE) -> None:
    kr = _keyring()
    if kr and clave_guardada(usuario):
        kr.delete_password(SERVICIO_CLAVE, usuario)


def guardar_clave_admin(clave: str) -> None:
    """Clave de administrador (sk-ant-admin…): solo lee el gasto de la organización. Se comprueba antes de guardar."""
    clave = (clave or "").strip()
    if not re.fullmatch(r"sk-ant-admin[A-Za-z0-9_\-]{20,}", clave):
        raise ErrorIA("La clave de administrador empieza con «sk-ant-admin». Se crea en console.anthropic.com › "
                      "Settings › Admin keys.")
    _costo_oficial(clave, dias=1)
    kr = _keyring()
    if not kr:
        raise ErrorIA("No se pudo usar el Administrador de credenciales de Windows en este equipo.")
    kr.set_password(SERVICIO_CLAVE, USUARIO_ADMIN, clave)


def costo_oficial(dias: int = 30) -> dict:
    """Gasto de la organización según Anthropic (últimos `dias`, máximo 31), por modelo. Requiere la clave de
    administrador. Los datos tardan de 4 a 24 horas en aparecer."""
    clave = clave_guardada(USUARIO_ADMIN)
    if not clave:
        return {"configurada": False}
    return {"configurada": True, **_costo_oficial(clave, dias)}


def _costo_oficial(clave: str, dias: int) -> dict:
    import anthropic
    ahora = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    inicio = ahora - dt.timedelta(days=min(max(dias, 1), 31))
    cliente = anthropic.Anthropic(api_key=clave, timeout=60.0)
    try:
        filas = list(cliente.beta.organization.analytics.cost.list(starting_at=inicio, ending_at=ahora,
                                                                    group_by=["model"], limit=100))
    except Exception as error:  # noqa: BLE001
        if isinstance(error, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
            raise ErrorIA("La clave de administrador no es válida o no tiene permiso para leer el gasto.") from None
        raise ErrorIA(_mensaje(error)) from None
    por_modelo = {}
    for f in filas:
        modelo = getattr(f.group, "model", None) or "otros"
        usd = float(f.cost.amount or 0) / 100        # la API da centavos
        por_modelo[modelo] = por_modelo.get(modelo, 0.0) + usd
    return {"desde": inicio.date().isoformat(), "hasta": ahora.date().isoformat(),
            "total_usd": round(sum(por_modelo.values()), 4),
            "por_modelo": [{"modelo": m, "nombre": MODELOS.get(m, {}).get("nombre", m), "usd": round(v, 4)}
                           for m, v in sorted(por_modelo.items(), key=lambda kv: -kv[1])]}


def modelo_valido(modelo: str | None) -> str:
    return modelo if modelo in MODELOS else MODELO


def estado() -> dict:
    try:
        import anthropic  # noqa: F401
        sdk = True
    except Exception:  # noqa: BLE001
        sdk = False
    if clave_guardada():
        origen = "equipo"
    elif os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        origen = "entorno"
    else:
        origen = ""
    return {"sdk": sdk, "clave": origen, "modelo": MODELO, "activa": sdk and bool(origen),
            "admin": bool(clave_guardada(USUARIO_ADMIN))}


def _cliente(clave: str | None = None):
    import anthropic
    clave = clave or clave_guardada()
    return anthropic.Anthropic(api_key=clave, timeout=120.0) if clave else anthropic.Anthropic(timeout=120.0)


# ---------------------------------------------------------------- imagen
def preparar_imagen(contenido: bytes) -> tuple[str, str]:
    """Endereza la foto (EXIF), la reduce a LADO_MAXIMO y la devuelve en JPEG base64."""
    from PIL import Image, ImageOps
    try:
        img = Image.open(io.BytesIO(contenido))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception:  # noqa: BLE001
        raise ErrorIA("La foto no se pudo abrir; usa JPG o PNG.") from None
    img.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    salida = io.BytesIO()
    img.save(salida, "JPEG", quality=90)
    return "image/jpeg", base64.standard_b64encode(salida.getvalue()).decode("ascii")


# ---------------------------------------------------------------- lectura
def lectura_de(t: dict) -> int | None:
    """Regla de la plataforma: m³ completos de los rodillos negros; rojo en 5 o más suma uno."""
    digitos = re.sub(r"\D", "", t.get("digitos_negros") or "")
    if not t.get("legible") or not digitos:
        return None
    rojo = t.get("primer_rojo", -1)
    return int(digitos) + (1 if isinstance(rojo, int) and 5 <= rojo <= 9 else 0)


def leer(contenido: bytes, clave_medidor: str = "", modelo: str | None = None, proyecto: str = "") -> dict:
    """Lee una foto. Devuelve lectura (int o None), transcripción, si es segura y el costo estimado."""
    modelo = modelo_valido(modelo)
    precio = MODELOS[modelo]
    est = estado()
    if not est["sdk"]:
        raise ErrorIA("Falta instalar la lectura con IA: vuelve a abrir «Instalar requisitos.bat».")
    if not est["clave"]:
        raise ErrorIA("Falta la clave de la API de Claude: agrégala en Configuración.")
    tipo, datos = preparar_imagen(contenido)
    cliente = _cliente()
    try:
        extra = {"betas": [BETA_RESPALDO], "fallbacks": "default"} if precio["respaldo"] else {}
        r = cliente.beta.messages.create(
            model=modelo,
            max_tokens=4000,
            output_config={"effort": ESFUERZO, "format": {"type": "json_schema", "schema": ESQUEMA}},
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": tipo, "data": datos}},
                {"type": "text", "text": INSTRUCCIONES},
            ]}],
            **extra,                              # si el modelo declina, la API reintenta con otro modelo
        )
    except Exception as error:  # noqa: BLE001
        raise ErrorIA(_mensaje(error)) from None
    uso = {"entrada": r.usage.input_tokens, "salida": r.usage.output_tokens}
    precio_real = MODELOS.get(r.model, precio)    # si respondió el modelo de respaldo, se cobra a su precio
    costo = (uso["entrada"] * precio_real["entrada"] + uso["salida"] * precio_real["salida"]) / 1e6
    if r.stop_reason == "refusal":
        _registrar(clave_medidor, None, None, uso, costo, r.model, proyecto)
        raise ErrorIA("La IA no pudo leer esta foto. Captura la lectura a mano.")
    texto = next((b.text for b in r.content if b.type == "text"), "")
    try:
        t = json.loads(texto)
    except ValueError:
        _registrar(clave_medidor, None, None, uso, costo, r.model, proyecto)
        raise ErrorIA("La respuesta de la IA llegó incompleta. Intenta de nuevo o captura a mano.") from None
    lectura = lectura_de(t)
    _registrar(clave_medidor, lectura, t, uso, costo, r.model, proyecto)
    return {"lectura": lectura, "seguro": bool(t.get("seguro")) and lectura is not None,
            "digitos_negros": t.get("digitos_negros", ""), "primer_rojo": t.get("primer_rojo", -1),
            "etiqueta": t.get("etiqueta", ""), "nota": t.get("nota", ""), "modelo": r.model,
            "costo_usd": round(costo, 5)}


def _registrar(clave, lectura, transcripcion, uso, costo, modelo, proyecto="") -> None:
    """Bitácora local de cada lectura con IA (qué se leyó, tokens y costo estimado)."""
    try:
        DATOS_LOCALES.mkdir(parents=True, exist_ok=True)
        linea = {"fecha": dt.datetime.now().isoformat(timespec="seconds"), "usuario": os.environ.get("USERNAME", ""),
                 "proyecto": proyecto, "medidor": clave, "lectura": lectura, "transcripcion": transcripcion, "modelo": modelo,
                 "tokens": uso, "costo_usd": round(costo, 5)}
        with open(DATOS_LOCALES / "bitacora_ia.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(linea, ensure_ascii=False) + "\n")
    except OSError:
        pass


def consumo_local() -> dict:
    """Resumen de bitacora_ia.jsonl: lo que esta plataforma ha leído con IA en este equipo, con costo estimado."""
    filas = []
    try:
        with open(DATOS_LOCALES / "bitacora_ia.jsonl", encoding="utf-8") as f:
            for linea in f:
                try:
                    filas.append(json.loads(linea))
                except ValueError:
                    continue
    except OSError:
        pass
    hoy = dt.date.today()
    mes, anio = hoy.strftime("%Y-%m"), str(hoy.year)

    def suma(sel):
        sel = list(sel)
        return {"lecturas": len(sel), "leidas": sum(1 for x in sel if x.get("lectura") is not None),
                "entrada": sum((x.get("tokens") or {}).get("entrada", 0) for x in sel),
                "salida": sum((x.get("tokens") or {}).get("salida", 0) for x in sel),
                "usd": round(sum(x.get("costo_usd") or 0 for x in sel), 4)}

    meses = {}
    for x in filas:
        meses.setdefault((x.get("fecha") or "")[:7], []).append(x)
    por_modelo = {}
    for x in filas:
        if (x.get("fecha") or "").startswith(anio):
            por_modelo.setdefault(x.get("modelo") or "?", []).append(x)
    por_proyecto = {}
    for x in filas:
        if (x.get("fecha") or "").startswith(anio):
            por_proyecto.setdefault(x.get("proyecto") or "Sin proyecto", []).append(x)
    total_anio = suma(x for x in filas if (x.get("fecha") or "").startswith(anio))
    return {
        "mes": {"periodo": mes, **suma(x for x in filas if (x.get("fecha") or "").startswith(mes))},
        "anio": {"periodo": anio, **total_anio},
        "promedio_por_foto": round(total_anio["usd"] / total_anio["lecturas"], 4) if total_anio["lecturas"] else None,
        "por_mes": [{"periodo": k, **suma(v)} for k, v in sorted(meses.items(), reverse=True)[:12]],
        "por_modelo": [{"modelo": k, "nombre": MODELOS.get(k, {}).get("nombre", k), **suma(v)}
                       for k, v in sorted(por_modelo.items())],
        "por_proyecto": [{"proyecto": k, **suma(v)} for k, v in sorted(por_proyecto.items())],
        "recientes": [{"fecha": x.get("fecha"), "proyecto": x.get("proyecto", ""), "medidor": x.get("medidor"),
                       "lectura": x.get("lectura"), "modelo": MODELOS.get(x.get("modelo"), {}).get("nombre", x.get("modelo")),
                       "usd": x.get("costo_usd")} for x in filas[-15:][::-1]],
    }


def catalogo() -> list[dict]:
    return [{"id": k, **v} for k, v in MODELOS.items()]


def _mensaje(error: Exception) -> str:
    import anthropic
    if isinstance(error, anthropic.AuthenticationError):
        return "La clave de la API no es válida o fue revocada. Revísala en Configuración."
    if isinstance(error, anthropic.PermissionDeniedError):
        return "La clave de la API no tiene permiso para usar este modelo."
    if isinstance(error, anthropic.RateLimitError):
        return "La API está ocupada. Espera un minuto e intenta de nuevo."
    if isinstance(error, anthropic.APIConnectionError):
        return "No hay conexión con la API de Claude. Revisa la conexión a internet."
    if isinstance(error, anthropic.BadRequestError):
        texto = str(getattr(error, "message", error)).lower()
        if "credit" in texto or "billing" in texto or "balance" in texto:
            return "La cuenta de la API no tiene saldo. Agrega crédito en console.anthropic.com."
        return "La API rechazó la solicitud. Intenta de nuevo o captura a mano."
    if isinstance(error, anthropic.APIStatusError):
        return "La API de Claude no respondió bien. Intenta de nuevo en unos minutos."
    return "No se pudo leer con IA. Captura la lectura a mano."
