# -*- coding: utf-8 -*-
"""Arma en dist-descargas/ los zips de las tres plataformas locales de MEOR Hub
(Recibos de servicios, Viáticos y Power Meor) para subirlos a SharePoint y pegar
cada enlace en descargas.js.

Uso:  py empaquetar_plataformas.py [--sin-compilar]
      --sin-compilar  usa la interfaz ya compilada de Power Meor (no corre npm)

Ningún zip lleva credenciales, configuración, registros ni datos de este equipo:
cada empaquetador incluye solo una lista fija de archivos.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "dist-descargas"
PLATAFORMAS = [
    # nombre, carpeta, empaquetador, zip, clave en descargas.js
    ("Recibos de servicios", "plataforma-recibos", "empaquetar.py", "Recibos Meor.zip", "recibosServicios"),
    ("Viáticos", "plataforma-viaticos", "empaquetar.py", "Viaticos Meor.zip", "viaticos"),
    ("Lecturas de agua", "plataforma-agua", "empaquetar.py", "Lecturas de agua.zip", "agua"),
    ("Power Meor", "plataforma-power-meor", "local/empaquetar.py", "Power Meor.zip", "powerMeor"),
]


def main() -> int:
    sin_compilar = "--sin-compilar" in sys.argv[1:]
    SALIDA.mkdir(exist_ok=True)
    enlaces = dict(re.findall(r'^\s*(\w+):\s*"([^"]*)"', (AQUI / "descargas.js").read_text(encoding="utf-8"), re.M))
    filas = []
    for nombre, carpeta, script, archivo, clave in PLATAFORMAS:
        print(f"\n== {nombre}", flush=True)
        args = [sys.executable, script] + (["--sin-compilar"] if sin_compilar and carpeta == "plataforma-power-meor" else [])
        subprocess.run(args, cwd=AQUI / carpeta, check=True)
        zip_ = AQUI / carpeta / "dist" / archivo
        shutil.copy2(zip_, SALIDA / archivo)
        estado = "enlazado" if enlaces.get(clave) else "FALTA ENLACE"
        filas.append((archivo, zip_.stat().st_size / 1024, clave, estado))
    print(f"\nZips listos en {SALIDA}\n")
    for archivo, kb, clave, estado in filas:
        print(f"  {archivo:<20} {kb:>7,.0f} KB   descargas.js > {clave:<17} {estado}")
    print("\nSúbelos a SharePoint, comparte con «Personas de Operadora Meor» y pega cada enlace"
          " (terminado en &download=1) en descargas.js.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
