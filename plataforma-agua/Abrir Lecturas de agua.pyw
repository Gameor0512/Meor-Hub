# Abre la plataforma Lecturas de agua sin ventana negra (doble clic).
# Usa el entorno que crea "Instalar requisitos.bat"; si ya está abierta, solo abre la página en el navegador.
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ENTORNO = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "Agua" / "venv" / "Scripts" / "pythonw.exe"

if ENTORNO.is_file() and Path(sys.executable).resolve() != ENTORNO.resolve():
    subprocess.Popen([str(ENTORNO), str(Path(__file__).resolve())], cwd=str(AQUI))
    sys.exit(0)

sys.path.insert(0, str(AQUI))
try:
    from app import main  # noqa: E402
except ImportError:
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, "Faltan los requisitos de Lecturas de agua. Abre «Instalar requisitos.bat» de esta carpeta "
                                           "y vuelve a intentarlo.", "Lecturas de agua · MEOR Hub", 0x30)
    sys.exit(1)
main()
