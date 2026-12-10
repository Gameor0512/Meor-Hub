"""Convierte trazos SVG (los del set de íconos MEOR) en polilíneas.

PowerPoint dibuja los íconos como formas libres nativas: se ven nítidas a
cualquier tamaño y se pueden recolorear en PowerPoint. Soporta los comandos
M L H V C S A Z (absolutos y relativos) y la transformación rotate().
"""

from __future__ import annotations

import math
import re

_TOKEN = re.compile(r"[MmLlHhVvCcSsAaZz]|-?(?:\d+\.?\d*|\.\d+)(?:[eE]-?\d+)?")
Point = tuple[float, float]


def _arc_points(p0: Point, rx: float, ry: float, phi_deg: float, large: int, sweep: int, p1: Point, steps: int) -> list[Point]:
    """Arco elíptico SVG → puntos (parametrización por centro, SVG 1.1 F.6.5)."""
    x1, y1 = p0
    x2, y2 = p1
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [p1]
    phi = math.radians(phi_deg)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p = cp * dx + sp * dy
    y1p = -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = (x1p ** 2) / (rx ** 2) + (y1p ** 2) / (ry ** 2)
    if lam > 1:
        rx *= math.sqrt(lam)
        ry *= math.sqrt(lam)
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    coef = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        coef = -coef
    cxp = coef * rx * y1p / ry
    cyp = -coef * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2

    def ang(ux: float, uy: float, vx: float, vy: float) -> float:
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    n = max(4, int(abs(dt) / (2 * math.pi) * steps * 4))
    pts = []
    for i in range(1, n + 1):
        t = t1 + dt * i / n
        x = cx + rx * math.cos(t) * cp - ry * math.sin(t) * sp
        y = cy + rx * math.cos(t) * sp + ry * math.sin(t) * cp
        pts.append((x, y))
    return pts


def _cubic(p0: Point, c1: Point, c2: Point, p1: Point, steps: int) -> list[Point]:
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        out.append((
            mt ** 3 * p0[0] + 3 * mt ** 2 * t * c1[0] + 3 * mt * t ** 2 * c2[0] + t ** 3 * p1[0],
            mt ** 3 * p0[1] + 3 * mt ** 2 * t * c1[1] + 3 * mt * t ** 2 * c2[1] + t ** 3 * p1[1],
        ))
    return out


def sample(d: str, steps: int = 12) -> list[tuple[list[Point], bool]]:
    """Devuelve subtrazos como (puntos, cerrado)."""
    tokens = _TOKEN.findall(d)
    i = 0
    cmd = ""
    cur: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    last_c2: Point | None = None
    paths: list[tuple[list[Point], bool]] = []
    pts: list[Point] = []

    def num() -> float:
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    def flush(closed: bool) -> None:
        nonlocal pts
        if len(pts) > 1:
            paths.append((pts, closed))
        pts = []

    while i < len(tokens):
        t = tokens[i]
        if re.fullmatch(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                flush(True)
                cur = start
                last_c2 = None
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            x, y = num(), num()
            if rel:
                x, y = cur[0] + x, cur[1] + y
            flush(False)
            cur = start = (x, y)
            pts = [cur]
            cmd = "l" if rel else "L"  # pares siguientes son líneas
            last_c2 = None
        elif c == "L":
            x, y = num(), num()
            cur = (cur[0] + x, cur[1] + y) if rel else (x, y)
            pts.append(cur)
            last_c2 = None
        elif c == "H":
            x = num()
            cur = (cur[0] + x if rel else x, cur[1])
            pts.append(cur)
            last_c2 = None
        elif c == "V":
            y = num()
            cur = (cur[0], cur[1] + y if rel else y)
            pts.append(cur)
            last_c2 = None
        elif c in "CS":
            if c == "C":
                c1 = (num(), num())
                if rel:
                    c1 = (cur[0] + c1[0], cur[1] + c1[1])
            else:
                c1 = (2 * cur[0] - last_c2[0], 2 * cur[1] - last_c2[1]) if last_c2 else cur
            c2 = (num(), num())
            p = (num(), num())
            if rel:
                c2 = (cur[0] + c2[0], cur[1] + c2[1])
                p = (cur[0] + p[0], cur[1] + p[1])
            pts.extend(_cubic(cur, c1, c2, p, steps))
            last_c2 = c2
            cur = p
        elif c == "A":
            rx, ry, phi, large, sweep = num(), num(), num(), int(num()), int(num())
            x, y = num(), num()
            p = (cur[0] + x, cur[1] + y) if rel else (x, y)
            pts.extend(_arc_points(cur, rx, ry, phi, large, sweep, p, steps))
            cur = p
            last_c2 = None
        else:
            raise ValueError(f"Comando SVG no soportado: {cmd}")
    flush(False)
    return paths


def rotate(points: list[Point], deg: float, cx: float, cy: float) -> list[Point]:
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in points]


def apply_transform(points: list[Point], transform: str | None) -> list[Point]:
    if not transform:
        return points
    m = re.fullmatch(r"\s*rotate\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*\)\s*", transform)
    if not m:
        return points
    return rotate(points, float(m.group(1)), float(m.group(2)), float(m.group(3)))
