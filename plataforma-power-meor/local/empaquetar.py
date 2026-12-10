# -*- coding: utf-8 -*-
"""Arma dist/Power Meor.zip (modo local, sin Docker) para subirlo a SharePoint y
enlazarlo en MEOR Hub (descargas.js > powerMeor).

Uso:  py local/empaquetar.py [--sin-compilar]

1. Compila la interfaz (npm ci + npm run build) en una carpeta fuera de OneDrive
   (%LOCALAPPDATA%\\MeorHub\\PowerMeor\\compilacion) para no sincronizar node_modules,
   y copia el resultado a frontend/dist.
2. Empaqueta solo lo necesario para correr: nunca .env, datos, registros ni pruebas.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FRONTEND = RAIZ / "frontend"
COMPILACION = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "PowerMeor" / "compilacion"
FUENTES_WEB = ["package.json", "package-lock.json", "index.html", "tsconfig.json", "vite.config.ts", "public", "src"]
NUNCA = {"__pycache__", ".pytest_cache", ".venv", "node_modules", ".env"}


def borrar(ruta: Path) -> None:
    """rmtree que también borra archivos y carpetas de solo lectura (atributos copiados de OneDrive)."""
    def quitar_lectura(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)

    if ruta.is_dir():
        shutil.rmtree(ruta, onexc=quitar_lectura)
    elif ruta.exists():
        os.chmod(ruta, stat.S_IWRITE)
        ruta.unlink()


def npm(*args: str, cwd: Path) -> None:
    exe = shutil.which("npm.cmd") or shutil.which("npm")
    if not exe:
        sys.exit("No encontré npm. Instale Node.js 20 o superior para compilar la interfaz.")
    subprocess.run([exe, *args], cwd=cwd, check=True)


def compilar_interfaz() -> None:
    COMPILACION.mkdir(parents=True, exist_ok=True)
    for nombre in FUENTES_WEB:
        destino = COMPILACION / nombre
        borrar(destino)
        origen = FRONTEND / nombre
        if origen.is_dir():
            shutil.copytree(origen, destino, copy_function=shutil.copyfile)
        else:
            shutil.copyfile(origen, destino)
    huella = hashlib.sha256((FRONTEND / "package-lock.json").read_bytes()).hexdigest()
    marca = COMPILACION / "node_modules" / ".huella-lock"
    if not marca.exists() or marca.read_text() != huella:
        npm("ci", "--no-audit", "--no-fund", cwd=COMPILACION)
        marca.write_text(huella)
    npm("run", "build", cwd=COMPILACION)
    destino = FRONTEND / "dist"
    borrar(destino)
    shutil.copytree(COMPILACION / "dist", destino, copy_function=shutil.copyfile)
    print(f"Interfaz compilada en {destino}")


def agregar(z: zipfile.ZipFile, ruta: Path, raiz_zip: str) -> None:
    if ruta.is_dir():
        for f in sorted(ruta.rglob("*")):
            if f.is_file() and not (NUNCA & set(f.relative_to(RAIZ).parts)) and f.suffix != ".pyc":
                z.write(f, f"{raiz_zip}/{f.relative_to(RAIZ).as_posix()}")
    else:
        z.write(ruta, f"{raiz_zip}/{ruta.relative_to(RAIZ).as_posix()}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-compilar", action="store_true", help="Usar frontend/dist tal como está")
    a = ap.parse_args()
    if not a.sin_compilar:
        compilar_interfaz()
    if not (FRONTEND / "dist" / "index.html").is_file():
        sys.exit("Falta frontend/dist. Ejecute sin --sin-compilar.")

    destino = RAIZ / "dist" / "Power Meor.zip"
    destino.parent.mkdir(exist_ok=True)
    incluir = [
        RAIZ / "Abrir Power Meor.pyw",
        RAIZ / "Instalar requisitos.bat",
        RAIZ / "local" / "servidor.py",
        RAIZ / "local" / "respaldo.py",
        RAIZ / "local" / "crear_acceso.py",
        RAIZ / "local" / "instalar_fuentes.py",
        RAIZ / "local" / "requirements.txt",
        RAIZ / "desktop" / "power-meor.ico",
        RAIZ / "backend" / "alembic.ini",
        RAIZ / "backend" / "alembic",
        RAIZ / "backend" / "app",
        RAIZ / "brand",
        FRONTEND / "dist",
    ]
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for ruta in incluir:
            agregar(z, ruta, "Power Meor")
        z.write(RAIZ / "local" / "README.md", "Power Meor/LEAME.md")
        nombres = z.namelist()
    prohibidos = [n for n in nombres if Path(n).name in (".env", "plataforma.log", "powermeor.db")]
    if prohibidos:
        destino.unlink()
        sys.exit(f"Se detuvo el empaquetado: incluía {prohibidos}")
    print(f"{destino}  ({destino.stat().st_size / 1024:,.0f} KB, {len(nombres)} archivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
