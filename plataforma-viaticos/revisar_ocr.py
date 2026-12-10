# -*- coding: utf-8 -*-
"""Revisa que el OCR de Windows esté disponible (lo llama Instalar requisitos.bat; también se puede abrir solo)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ocr  # noqa: E402

ok, detalle = ocr.ocr_disponible()
if ok:
    print(f" OCR listo: {detalle}")
else:
    print(f" OCR no disponible: {detalle}")
    print(" Los XML y los PDF con texto se leen igual. Para leer fotos, agrega el idioma Español en")
    print(" Configuración de Windows > Hora e idioma > Idioma y región, y vuelve a abrir la plataforma.")
