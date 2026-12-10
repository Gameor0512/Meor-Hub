"""Réplica en Python de las fórmulas de la plantilla de viáticos.

La aplicación muestra totales sin abrir Excel, así que estos cálculos deben
coincidir exactamente con las fórmulas de las columnas K-N (por renglón) y del
bloque "DESGLOSE POR TASA" (por viaje).
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

TASAS = ["IVA 16%", "IVA 8%", "IVA 0%", "No deducible"]


def redondear(valor: float) -> float:
    """ROUND(x, 2) de Excel: redondeo comercial (mitad hacia arriba)."""
    return float(Decimal(repr(float(valor))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def num(valor) -> float:
    """Equivalente a N() de Excel: texto o vacío cuentan como 0."""
    if isinstance(valor, bool):
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    return 0.0


def tasa_numerica(tasa: str | None, tasa16: float, tasa8: float) -> float:
    if tasa == "IVA 16%":
        return tasa16
    if tasa == "IVA 8%":
        return tasa8
    return 0.0


def calcular_fila(fila: dict, tasa16: float, tasa8: float) -> dict:
    """Base gravable, IVA, IEPS y total de un renglón (columnas K, L, M, N)."""
    g = num(fila.get("subtotal"))
    h = num(fila.get("iva_factura"))
    i = num(fila.get("ish"))
    j = num(fila.get("tua"))
    tasa = tasa_numerica(fila.get("tasa"), tasa16, tasa8)
    gasolina = fila.get("concepto") == "Gasolina"

    if gasolina and h > 0 and tasa > 0:
        base = redondear(h / tasa)
    else:
        base = g
    if gasolina and h > 0:
        iva = h
    else:
        iva = redondear(g * tasa)
    ieps = g - base if gasolina else 0.0
    total = g + iva + i + j
    return {"base": base, "iva": iva, "ieps": ieps, "total": total}


def desglose_viaje(filas: list[dict], tasa16: float, tasa8: float) -> dict:
    """Bloque "DESGLOSE POR TASA" de un viaje (fórmulas SUMIFS de la plantilla)."""
    d = {k: 0.0 for k in ("base16", "iva16", "base8", "iva8", "tasa0", "no_deducible", "ieps", "ish", "tua")}
    total_filas = 0.0
    for fila in filas:
        c = calcular_fila(fila, tasa16, tasa8)
        tasa = fila.get("tasa")
        total_filas += c["total"]
        if tasa == "IVA 16%":
            d["base16"] += c["base"]
            d["iva16"] += c["iva"]
        elif tasa == "IVA 8%":
            d["base8"] += c["base"]
            d["iva8"] += c["iva"]
        elif tasa == "IVA 0%":
            d["tasa0"] += c["base"]
        if tasa == "No deducible":
            d["no_deducible"] += c["total"]
        else:
            # SUMIFS con criterio "<>No deducible" también incluye renglones sin tasa.
            d["ieps"] += c["ieps"]
            d["ish"] += num(fila.get("ish"))
            d["tua"] += num(fila.get("tua"))
    d["total"] = sum(d.values())
    d["total_filas"] = total_filas
    d["cuadra"] = redondear(d["total"] - total_filas) == 0
    return {k: (redondear(v) if isinstance(v, float) else v) for k, v in d.items()}


def sumar_desgloses(desgloses: list[dict]) -> dict:
    claves = ("base16", "iva16", "base8", "iva8", "tasa0", "no_deducible", "ieps", "ish", "tua", "total")
    return {k: redondear(sum(d[k] for d in desgloses)) for k in claves}
