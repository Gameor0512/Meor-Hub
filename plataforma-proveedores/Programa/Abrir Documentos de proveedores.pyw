# Abre la ventana "Documentos de proveedores" (Meor).
# Archivo .pyw: lo abre Python directamente, sin pantalla negra y sin .bat
# (los .bat los bloquea "Control inteligente de aplicaciones" de Windows).
import os
import runpy
import sys
from pathlib import Path

carpeta = Path(__file__).resolve().parent
os.chdir(carpeta)
sys.path.insert(0, str(carpeta))
try:
    (carpeta / "error_interfaz.txt").unlink()
except Exception:
    pass
runpy.run_path(str(carpeta / "interfaz.py"), run_name="__main__")
