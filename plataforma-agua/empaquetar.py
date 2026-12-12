# -*- coding: utf-8 -*-
"""Arma dist/Lecturas de agua.zip para distribuirlo desde MEOR Hub.
Uso:  py empaquetar.py
Nunca incluye la configuración ni los registros de este equipo."""
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["app.py", "excel_agua.py", "etiqueta.py", "lector_ia.py", "plantilla_agua.py", "crear_acceso.py", "requirements.txt",
            "Abrir Lecturas de agua.pyw", "Instalar requisitos.bat", "README.md", "pruebas/prueba_excel_agua.py"]
destino = AQUI / "dist" / "Lecturas de agua.zip"
destino.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for nombre in ARCHIVOS:
        z.write(AQUI / nombre, f"Lecturas de agua/{nombre}")
    for f in sorted((AQUI / "web").iterdir()):
        if f.is_file():
            z.write(f, f"Lecturas de agua/web/{f.name}")
    nombres = z.namelist()
print(f"{destino}  ({destino.stat().st_size / 1024:,.0f} KB, {len(nombres)} archivos)")
for n in nombres:
    print("  ", n)
