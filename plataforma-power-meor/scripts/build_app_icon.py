"""Ícono de la app de escritorio «Power Meor».

Concepto: pantalla de presentación con el pin del isotipo MEOR al centro,
sobre navy del Design System. El pin es el PNG oficial, sin recolorear.
En tamaños chicos (≤ 32 px) solo se usa el pin, más grande, para que se lea.

Salidas:
  desktop/power-meor.ico                    (16–256 px, para el acceso directo)
  frontend/public/icons/power-meor-*.png    (192, 512, 180) para la app instalada
  frontend/public/favicon.png               (64 px)
Uso: python scripts/build_app_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
NAVY = (20, 45, 78, 255)        # #142D4E
WHITE = (255, 255, 255, 255)
PIN = Image.open(ROOT / "brand" / "logos" / "isotipo.png").convert("RGBA")
SS = 4  # supermuestreo


def pin(height: int) -> Image.Image:
    w = round(PIN.width * height / PIN.height)
    return PIN.resize((w, height), Image.LANCZOS)


def full(size: int) -> Image.Image:
    """Diseño completo: pantalla + pin + base."""
    S = size * SS
    im = Image.new("RGBA", (S, S), NAVY)
    d = ImageDraw.Draw(im)
    u = S / 1024
    stroke = round(34 * u)
    # Pantalla 16:9
    x0, y0, x1, y1 = 176 * u, 262 * u, 848 * u, 640 * u
    d.rounded_rectangle((x0, y0, x1, y1), radius=round(10 * u), outline=WHITE, width=stroke)
    # Pie de la pantalla
    cx = S / 2
    d.line((cx, y1 + stroke / 2, cx, 770 * u), fill=WHITE, width=stroke)
    d.line((392 * u, 770 * u, 632 * u, 770 * u), fill=WHITE, width=stroke)
    for px in (392 * u, 632 * u, cx):
        d.ellipse((px - stroke / 2, 770 * u - stroke / 2, px + stroke / 2, 770 * u + stroke / 2), fill=WHITE)
    # Pin oficial al centro de la pantalla
    p = pin(round(250 * u))
    im.alpha_composite(p, (round(cx - p.width / 2), round((y0 + y1) / 2 - p.height / 2 + 4 * u)))
    return im.resize((size, size), Image.LANCZOS)


def simple(size: int) -> Image.Image:
    """Tamaños chicos: solo el pin."""
    S = size * SS
    im = Image.new("RGBA", (S, S), NAVY)
    p = pin(round(S * 0.70))
    im.alpha_composite(p, (round((S - p.width) / 2), round((S - p.height) / 2)))
    return im.resize((size, size), Image.LANCZOS)


def icon(size: int) -> Image.Image:
    return simple(size) if size <= 32 else full(size)


def main() -> None:
    desk = ROOT / "desktop"
    pub = ROOT / "frontend" / "public"
    (pub / "icons").mkdir(parents=True, exist_ok=True)
    desk.mkdir(exist_ok=True)

    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = [icon(s) for s in sizes]
    frames[-1].save(desk / "power-meor.ico", format="ICO", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    for s in (180, 192, 512):
        icon(s).save(pub / "icons" / f"power-meor-{s}.png", optimize=True)
    icon(64).save(pub / "favicon.png", optimize=True)
    # Vista previa para revisión
    sheet = Image.new("RGBA", (sum(sizes) + 20 * len(sizes) + 532, 532), (240, 242, 245, 255))
    x = 10
    for f in frames:
        sheet.alpha_composite(f, (x, 266 - f.height // 2))
        x += f.width + 20
    sheet.alpha_composite(icon(512), (x, 10))
    sheet.save(desk / "power-meor-preview.png")
    print("Ícono generado en", desk)


if __name__ == "__main__":
    main()
