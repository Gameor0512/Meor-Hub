# -*- coding: utf-8 -*-
"""
INSTALAR DOCUMENTOS DE PROVEEDORES (MEOR) - un solo archivo.

Doble clic en este archivo (se abre con Python). Si no abre:
clic derecho > Abrir con > Python.

Hace todo:
  1. Revisa Python e instala las librerias (pywin32, openpyxl)
  2. Copia el programa a  <tu carpeta "base de datos">\\Programa
     (no toca tus documentos, tu Excel ni tu configuracion)
  3. Quita el bloqueo de Windows a los archivos
  4. Crea el acceso directo "Documentos de proveedores" en el escritorio
  5. Revisa que todo funcione
Todo queda anotado en  instalacion_log.txt  junto a este archivo.
"""
import base64
import io
import os
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LOG = AQUI / "instalacion_log.txt"


def log(texto=""):
    print(texto)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(texto + "\n")
    except Exception:
        pass


def correr(args, **kw):
    r = subprocess.run(args, capture_output=True, text=True, **kw)
    if r.stdout:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(r.stdout[-4000:] + "\n")
    if r.stderr:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(r.stderr[-4000:] + "\n")
    return r


def escritorio() -> Path:
    r = correr(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"])
    ruta = (r.stdout or "").strip()
    return Path(ruta) if ruta else Path.home() / "Desktop"


def elegir_destino() -> Path:
    candidatos = [escritorio() / "base de datos", Path.home() / "Desktop" / "base de datos",
                  Path.home() / "OneDrive" / "Desktop" / "base de datos", AQUI / "base de datos"]
    if AQUI.name.lower() == "base de datos":
        candidatos.insert(0, AQUI)
    if AQUI.name.lower() == "programa":
        candidatos.insert(0, AQUI.parent)
    for c in candidatos:
        if c.is_dir():
            log(f"   Encontre tu carpeta: {c}")
            return c
    sugerida = escritorio() / "base de datos"
    log(f"   No encontre una carpeta 'base de datos'.")
    r = input(f"   Escribe la ruta donde va (Enter = {sugerida}): ").strip().strip('"')
    destino = Path(r) if r else sugerida
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def main():
    LOG.write_text(f"Instalacion {datetime.now():%Y-%m-%d %H:%M}\n", encoding="utf-8")
    log("=" * 64)
    log("  INSTALAR  -  Documentos de proveedores (Meor)")
    log("=" * 64)
    log(f"Python: {sys.version.split()[0]}  ({sys.executable})")

    # 1) Librerias
    log("\n[1/5] Instalando librerias (pywin32 y openpyxl)...")
    r = correr([sys.executable, "-m", "pip", "install", "--upgrade", "pywin32", "openpyxl"])
    if r.returncode != 0:
        log("   Reintentando solo para este usuario...")
        r = correr([sys.executable, "-m", "pip", "install", "--user", "--upgrade", "pywin32", "openpyxl"])
    if r.returncode != 0:
        r2 = correr([sys.executable, "-m", "ensurepip", "--upgrade"])
        r = correr([sys.executable, "-m", "pip", "install", "--user", "--upgrade", "pywin32", "openpyxl"])
    log("   OK" if r.returncode == 0 else "   ! No se pudieron instalar (revisa internet). Detalle en instalacion_log.txt")

    # 2) Programa
    log("\n[2/5] Copiando el programa...")
    destino = elegir_destino()
    programa = destino / "Programa"
    programa.mkdir(parents=True, exist_ok=True)
    datos = zipfile.ZipFile(io.BytesIO(base64.b64decode(DATOS)))
    nuevos = conservados = 0
    for nombre in datos.namelist():
        if nombre.endswith("/"):
            continue
        if nombre.startswith("programa/"):
            ruta = programa / nombre[len("programa/"):]
        else:  # config: no se reemplaza si ya existe (es tu configuracion)
            ruta = programa / nombre[len("config/"):]
            if ruta.exists():
                conservados += 1
                continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(datos.read(nombre))
        nuevos += 1
    log(f"   {nuevos} archivos copiados en {programa}" +
        (f"  ({conservados} de configuracion se conservaron)" if conservados else ""))

    # 3) Desbloquear
    log("\n[3/5] Quitando el bloqueo de Windows...")
    correr(["powershell", "-NoProfile", "-Command",
            f"Get-ChildItem -LiteralPath '{destino}' -Recurse -File -ErrorAction SilentlyContinue | "
            "Unblock-File -ErrorAction SilentlyContinue"])
    log("   OK")

    # 4) Acceso directo
    log("\n[4/5] Creando acceso directo en el escritorio...")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = Path(sys.executable)
    lanzador = programa / "Abrir Documentos de proveedores.pyw"
    lnk = escritorio() / "Documentos de proveedores.lnk"
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('" + str(lnk) + "');"
          "$s.TargetPath='" + str(pythonw) + "';"
          "$s.Arguments='\"" + str(lanzador) + "\"';"
          "$s.WorkingDirectory='" + str(programa) + "';"
          "$s.IconLocation='" + str(programa / "assets" / "meor.ico") + "';"
          "$s.Description='Documentos de proveedores - Meor';$s.Save()")
    r = correr(["powershell", "-NoProfile", "-Command", ps])
    log(f"   OK: {lnk}" if r.returncode == 0 and lnk.exists() else
        f"   ! No se pudo crear. Abre el programa con doble clic en: {lanzador}")

    # 5) Verificar
    log("\n[5/5] Revisando que todo funcione...")
    prueba = ("import tkinter, openpyxl, win32com.client; "
              "import sys; sys.path.insert(0, r'" + str(programa) + "'); "
              "import buscar_documentos_proveedor, base_datos_excel; print('OK')")
    r = correr([sys.executable, "-c", prueba], cwd=str(programa))
    if "OK" in (r.stdout or ""):
        log("   Todo listo.")
    else:
        log("   ! Algo falta:")
        log("   " + (r.stderr or "").strip().splitlines()[-1] if r.stderr else "   (sin detalle)")
        log("   Manda una foto de esta ventana o el archivo instalacion_log.txt")

    log("\n" + "=" * 64)
    log("  LISTO. Abre 'Documentos de proveedores' desde el escritorio.")
    log("  Necesitas Outlook clasico con el buzon configurado.")
    log("=" * 64)
    if input("\n¿Abrir el programa ahora? (S/n): ").strip().lower() in ("", "s", "si", "sí"):
        subprocess.Popen([str(pythonw), str(lanzador)], cwd=str(programa))


