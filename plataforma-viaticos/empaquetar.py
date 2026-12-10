# -*- coding: utf-8 -*-
"""Arma dist/Viaticos Meor.zip para subirlo a SharePoint y enlazarlo en MEOR Hub (descargas.js > viaticos).
Uso:  py empaquetar.py
Nunca incluye la configuración, los registros ni las comprobaciones de este equipo."""
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["app.py", "nucleo.py", "excel.py", "ocr.py", "facturas.py", "calculo.py", "crear_acceso.py", "revisar_ocr.py",
            "requirements.txt", "Abrir Viaticos Meor.pyw", "Instalar requisitos.bat", "README.md"]
destino = AQUI / "dist" / "Viaticos Meor.zip"
destino.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for nombre in ARCHIVOS:
        z.write(AQUI / nombre, f"Viaticos Meor/{nombre}")
    for f in sorted((AQUI / "web").iterdir()):
        if f.is_file():
            z.write(f, f"Viaticos Meor/web/{f.name}")
    nombres = z.namelist()
print(f"{destino}  ({destino.stat().st_size / 1024:,.0f} KB, {len(nombres)} archivos)")
for n in nombres:
    print("  ", n)
