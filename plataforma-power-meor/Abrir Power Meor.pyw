# Abre Power Meor en modo local (sin Docker) en su propia ventana, sin consola negra.
# Usa el entorno que crea "Instalar requisitos.bat"; si ya está abierta, solo trae la ventana.
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ENTORNO = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "PowerMeor" / "venv" / "Scripts" / "pythonw.exe"

if ENTORNO.is_file() and Path(sys.executable).resolve() != ENTORNO.resolve():
    subprocess.Popen([str(ENTORNO), str(Path(__file__).resolve())], cwd=str(AQUI))
    sys.exit(0)

sys.path.insert(0, str(AQUI / "local"))
from servidor import main  # noqa: E402

sys.exit(main())
