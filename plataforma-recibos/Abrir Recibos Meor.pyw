# Abre la plataforma Recibos de servicios sin ventana negra (doble clic).
# Si ya esta abierta, solo abre la pagina en el navegador.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import main  # noqa: E402
main()
