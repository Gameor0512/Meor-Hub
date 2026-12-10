# -*- coding: utf-8 -*-
"""Arma dist/Recibos Meor.zip para subirlo a SharePoint y enlazarlo en MEOR Hub (descargas.js > recibosServicios).
Uso:  py empaquetar.py
Nunca incluye credenciales, configuracion, perfiles de navegador ni registros de este equipo."""
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["app.py", "motor.py", "crear_acceso.py", "Abrir Recibos Meor.pyw", "Instalar requisitos.bat", "README.md"]
destino = AQUI / "dist" / "Recibos Meor.zip"
destino.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for nombre in ARCHIVOS:
        z.write(AQUI / nombre, f"Recibos Meor/{nombre}")
    for f in sorted((AQUI / "web").iterdir()):
        if f.is_file(): z.write(f, f"Recibos Meor/web/{f.name}")
    nombres = z.namelist()
print(f"{destino}  ({destino.stat().st_size / 1024:,.0f} KB, {len(nombres)} archivos)")
for n in nombres: print("  ", n)
