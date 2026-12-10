# -*- coding: utf-8 -*-
"""Compila el servidor de Power Meor (API + interfaz) como ejecutable independiente con
PyInstaller, para que la app de escritorio no necesite Python en la PC.

Uso:  py escritorio/compilar_servidor.py [--con-myriad] [--sin-probar] [--reusar-interfaz]

1. Entorno de compilación fuera de OneDrive: %LOCALAPPDATA%\\MeorHub\\PowerMeor\\compilacion
2. Interfaz: compila frontend/dist (local/empaquetar.py), para no empaquetar una interfaz vieja.
3. Datos: brand (sin Myriad Pro: su licencia no permite distribuirla en un instalador
   público; la interfaz ya usa Lato primero), interfaz, migraciones de Alembic.
4. PyInstaller en modo carpeta (arranca rápido; no se desempaqueta en cada apertura).
5. Lo prueba en un puerto aparte y lo deja en la copia de compilación del proyecto Tauri.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
COMPILACION = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "PowerMeor" / "compilacion"
ENTORNO = COMPILACION / "venv-servidor"
PREPARADO = COMPILACION / "servidor-datos"
DESTINO = COMPILACION / "tauri" / "src-tauri" / "servidor"  # el proyecto Tauri se compila fuera de OneDrive
NOMBRE = "powermeor-servidor"
PYINSTALLER = "pyinstaller>=6.10,<7"


def borrar(ruta: Path) -> None:
    def quitar_lectura(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)

    if ruta.is_dir():
        shutil.rmtree(ruta, onexc=quitar_lectura)
    elif ruta.exists():
        ruta.unlink()


def python_entorno() -> Path:
    py = ENTORNO / "Scripts" / "python.exe"
    req = (RAIZ / "local" / "requirements.txt").read_bytes() + PYINSTALLER.encode()
    huella = hashlib.sha256(req).hexdigest()
    marca = ENTORNO / ".huella"
    if not py.exists():
        subprocess.run([sys.executable, "-m", "venv", str(ENTORNO)], check=True)
    if not marca.exists() or marca.read_text() != huella:
        subprocess.run([str(py), "-m", "pip", "install", "--upgrade", "pip"], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-r", str(RAIZ / "local" / "requirements.txt"), PYINSTALLER], check=True)
        marca.write_text(huella)
    return py


def preparar_datos(con_myriad: bool, reusar_interfaz: bool = False) -> None:
    if not (reusar_interfaz and (RAIZ / "frontend" / "dist" / "index.html").is_file()):
        sys.path.insert(0, str(RAIZ / "local"))
        import empaquetar

        empaquetar.compilar_interfaz()
    borrar(PREPARADO)
    PREPARADO.mkdir(parents=True)
    ignorar = shutil.ignore_patterns("__pycache__", *([] if con_myriad else ["MyriadPro*"]))
    shutil.copytree(RAIZ / "brand", PREPARADO / "brand", ignore=ignorar, copy_function=shutil.copyfile)
    shutil.copytree(RAIZ / "frontend" / "dist", PREPARADO / "interfaz", copy_function=shutil.copyfile)
    shutil.copytree(RAIZ / "backend" / "alembic", PREPARADO / "backend" / "alembic",
                    ignore=shutil.ignore_patterns("__pycache__"), copy_function=shutil.copyfile)


def compilar(py: Path) -> Path:
    sep = os.pathsep
    args = [
        str(py), "-m", "PyInstaller", str(RAIZ / "local" / "servidor.py"),
        "--name", NOMBRE, "--onedir", "--noconsole", "--noconfirm", "--clean",
        "--icon", str(RAIZ / "desktop" / "power-meor.ico"),
        "--paths", str(RAIZ / "backend"), "--paths", str(RAIZ / "local"),
        "--collect-submodules", "app", "--collect-submodules", "uvicorn", "--collect-submodules", "alembic",
        "--collect-data", "pptx",
        "--hidden-import", "sqlalchemy.dialects.sqlite", "--hidden-import", "python_multipart",
        "--hidden-import", "respaldo", "--hidden-import", "instalar_fuentes",
        "--exclude-module", "tkinter", "--exclude-module", "pytest", "--exclude-module", "alembic.testing",
        "--add-data", f"{PREPARADO / 'brand'}{sep}brand",
        "--add-data", f"{PREPARADO / 'interfaz'}{sep}interfaz",
        "--add-data", f"{PREPARADO / 'backend' / 'alembic'}{sep}backend/alembic",
        "--distpath", str(COMPILACION / "dist"), "--workpath", str(COMPILACION / "work"), "--specpath", str(COMPILACION),
    ]
    subprocess.run(args, check=True, cwd=COMPILACION)
    return COMPILACION / "dist" / NOMBRE


def probar(carpeta: Path) -> None:
    """Arranca el ejecutable compilado en un puerto aparte y con datos de prueba, y lo cierra."""
    datos = COMPILACION / "prueba-datos"
    borrar(datos)
    puerto = 8799
    proc = subprocess.Popen([str(carpeta / f"{NOMBRE}.exe"), "--escritorio", "--sin-respaldo",
                             "--datos", str(datos), "--puerto", str(puerto)])
    url = f"http://127.0.0.1:{puerto}"
    try:
        for _ in range(120):
            try:
                with urllib.request.urlopen(url + "/api/health", timeout=2) as r:
                    salud = json.load(r)
                break
            except Exception:
                if proc.poll() is not None:
                    error = datos / "ultimo-error.txt"
                    raise SystemExit("El servidor compilado se cerró al arrancar. "
                                     + (error.read_text(encoding="utf-8") if error.exists() else f"Revise {datos / 'plataforma.log'}"))
                time.sleep(0.5)
        else:
            raise SystemExit("El servidor compilado no respondió en 60 s.")
        with urllib.request.urlopen(url + "/", timeout=5) as r:
            if r.status != 200 or b"<html" not in r.read().lower():
                raise SystemExit("El servidor compilado no entregó la interfaz.")
        with urllib.request.urlopen(url + "/api/library/templates", timeout=10) as r:
            plantillas = json.load(r)
        print(f"Prueba: {salud['status']} · versión {salud.get('version')} · {len(plantillas)} plantillas")
        req = urllib.request.Request(url + "/api/local/apagar", data=b"{}", method="POST", headers={"X-Requested-With": "studio"})
        urllib.request.urlopen(req, timeout=5).read()
        proc.wait(timeout=20)
    finally:
        if proc.poll() is None:
            proc.kill()


def compilar_todo(con_myriad: bool = False, probar_antes: bool = True, reusar_interfaz: bool = False) -> Path:
    COMPILACION.mkdir(parents=True, exist_ok=True)
    py = python_entorno()
    preparar_datos(con_myriad, reusar_interfaz)
    carpeta = compilar(py)
    if probar_antes:
        probar(carpeta)
    borrar(DESTINO)
    shutil.copytree(carpeta, DESTINO, copy_function=shutil.copyfile)
    total = sum(f.stat().st_size for f in DESTINO.rglob("*") if f.is_file())
    print(f"Servidor listo en {DESTINO} ({total / 1048576:,.0f} MB, {sum(1 for _ in DESTINO.rglob('*'))} archivos)")
    return DESTINO


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--con-myriad", action="store_true", help="Incluir Myriad Pro (solo para distribución interna)")
    ap.add_argument("--sin-probar", action="store_true")
    ap.add_argument("--reusar-interfaz", action="store_true", help="Usar frontend/dist tal como está")
    a = ap.parse_args()
    compilar_todo(a.con_myriad, not a.sin_probar, a.reusar_interfaz)
    return 0


if __name__ == "__main__":
    sys.exit(main())
