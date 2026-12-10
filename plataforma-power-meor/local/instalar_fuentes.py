# -*- coding: utf-8 -*-
"""Instala para la persona actual (sin permisos de administrador) las fuentes de marca
de brand/fonts que falten, para que los PPTX y los PDF se vean como en la plataforma.
Lo llama Instalar requisitos.bat. No toca fuentes que ya estén instaladas."""
import ctypes
import os
import shutil
import sys
import winreg
from pathlib import Path

sistema = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
usuario = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts"
CLAVE = r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"


def nombre_registro(f: Path) -> str:
    tipo = "OpenType" if f.suffix.lower() == ".otf" else "TrueType"
    return f"{f.stem.replace('-', ' ')} ({tipo})"


def instalar(origen: Path) -> int:
    """Instala para la persona las fuentes de «origen» que falten. Devuelve cuántas instaló."""
    if not origen.is_dir():
        return 0
    nuevas = 0
    usuario.mkdir(parents=True, exist_ok=True)
    for f in sorted(origen.iterdir()):
        if f.suffix.lower() not in (".ttf", ".otf"):
            continue
        if (sistema / f.name).exists() or (usuario / f.name).exists():
            continue
        destino = usuario / f.name
        try:
            shutil.copy2(f, destino)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE) as k:
                winreg.SetValueEx(k, nombre_registro(f), 0, winreg.REG_SZ, str(destino))
            ctypes.windll.gdi32.AddFontResourceW(str(destino))
            nuevas += 1
        except OSError as exc:
            print(f" No se pudo instalar la fuente {f.name}: {exc}")
    if nuevas:
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)  # WM_FONTCHANGE
    return nuevas


def main() -> int:
    nuevas = instalar(Path(__file__).resolve().parents[1] / "brand" / "fonts")
    print(f" Fuentes de marca instaladas: {nuevas}." if nuevas else " Fuentes de marca: ya estaban instaladas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
