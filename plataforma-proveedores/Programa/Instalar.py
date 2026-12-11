# -*- coding: utf-8 -*-
"""
Instalador de "Documentos de proveedores" (Meor) - sin archivos .bat.
Doble clic en este archivo (se abre con Python).
1) Instala las librerias que necesita el programa (pywin32 y openpyxl)
2) Quita el bloqueo de Windows a los archivos copiados de otra computadora
3) Crea en el escritorio el acceso directo "Documentos de proveedores" con el icono de Meor
"""
import subprocess
import sys
from pathlib import Path

CARPETA = Path(__file__).resolve().parent


def paso(texto):
    print("\n" + texto)


def main():
    print("=" * 62)
    print("  Instalando Documentos de proveedores (Meor)")
    print("=" * 62)

    paso("[1/3] Instalando librerias (pywin32 y openpyxl)...")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "pywin32", "openpyxl"])
    if r.returncode != 0:
        print("\nERROR al instalar las librerias. Revisa la conexion a internet y vuelve a intentar.")
        return

    paso("[2/3] Quitando el bloqueo de Windows a los archivos copiados...")
    raiz = CARPETA.parent if CARPETA.name.lower() == "programa" else CARPETA
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Get-ChildItem -LiteralPath '{raiz}' -Recurse -File | Unblock-File"],
                   capture_output=True)
    print("   Listo.")

    paso("[3/3] Creando acceso directo en el escritorio...")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = Path(sys.executable)
    lanzador = CARPETA / "Abrir Documentos de proveedores.pyw"
    icono = CARPETA / "assets" / "meor.ico"
    ps = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
        "[Environment]::GetFolderPath('Desktop')+'\\Documentos de proveedores.lnk');"
        f"$s.TargetPath='{pythonw}';"
        f"$s.Arguments='\"{lanzador}\"';"
        f"$s.WorkingDirectory='{CARPETA}';"
        f"$s.IconLocation='{icono}';"
        "$s.Description='Documentos de proveedores - Meor';"
        "$s.Save()"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    if r.returncode == 0:
        print("   Acceso directo creado: 'Documentos de proveedores' en el escritorio.")
    else:
        print("   No se pudo crear el acceso directo. Puedes abrir el programa con doble clic en:")
        print(f"   {lanzador}")

    print("\n" + "=" * 62)
    print("  LISTO. Abre 'Documentos de proveedores' desde el escritorio.")
    print("  Recuerda: Outlook clasico con el buzon configurado.")
    print("=" * 62)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nOcurrio un error: {e}")
    input("\nPresiona Enter para cerrar...")
