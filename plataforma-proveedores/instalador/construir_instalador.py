# -*- coding: utf-8 -*-
"""Arma "Instalar Documentos Meor.py" (un solo archivo) desde el repositorio.

Empaqueta Programa/ y las plantillas de config-ejemplo/ (sin datos de proveedores) dentro de
plantilla_instalador.py. Al instalar, la configuracion que ya tenga el empleado se conserva: solo se
copian las plantillas que no existan.

Uso:  python construir_instalador.py            -> dist/Instalar Documentos Meor.py
"""
import base64
import io
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EXCLUIR = {"__pycache__"}


def empaquetar() -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for ruta in sorted((RAIZ / "Programa").rglob("*")):
            if ruta.is_file() and not EXCLUIR & set(ruta.parts) and ruta.suffix != ".txt":
                z.write(ruta, "programa/" + ruta.relative_to(RAIZ / "Programa").as_posix())
        for ruta in sorted((RAIZ / "config-ejemplo").glob("*.txt")):
            z.write(ruta, "config/" + ruta.name)
    return salida.getvalue()


def main():
    plantilla = (RAIZ / "instalador" / "plantilla_instalador.py").read_text(encoding="utf-8")
    datos = base64.b64encode(empaquetar()).decode()
    lineas = "\n".join(datos[i:i + 120] for i in range(0, len(datos), 120))
    cierre = (
        '\n\nif __name__ == "__main__":\n    try:\n        main()\n    except Exception as e:\n'
        '        import traceback\n        log("\\nOcurrio un error: " + str(e))\n'
        '        log(traceback.format_exc())\n        input("\\nPresiona Enter para cerrar...")\n'
    )
    destino = RAIZ / "dist" / "Instalar Documentos Meor.py"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(plantilla.rstrip() + '\n\n\nDATOS = """\n' + lineas + '\n"""' + cierre, encoding="utf-8")
    print(f"Listo: {destino}")


if __name__ == "__main__":
    main()
