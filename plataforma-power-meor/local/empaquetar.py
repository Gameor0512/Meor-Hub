# -*- coding: utf-8 -*-
"""Arma dist/Power Meor.zip (modo local, sin Docker) para subirlo a SharePoint y
enlazarlo en MEOR Hub (descargas.js > powerMeor).

Uso:  py local/empaquetar.py [--sin-compilar | --solo-interfaz | --verificar-interfaz]

1. Compila la interfaz (npm ci + npm run build) en una carpeta fuera de OneDrive
   (%LOCALAPPDATA%\\MeorHub\\PowerMeor\\compilacion) para no sincronizar node_modules,
   y copia el resultado a frontend/dist con la huella de las fuentes que la produjeron.
2. Empaqueta solo lo necesario para correr: nunca .env, datos, registros ni pruebas.

frontend/dist se sube al repositorio para que una copia clonada funcione sin Node.js.
Si cambias frontend/, compila con --solo-interfaz y sube frontend/dist en el mismo commit;
--verificar-interfaz (lo corre GitHub Actions) avisa si quedó vieja.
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
HUELLA = "huella-fuentes.txt"  # en frontend/dist: de qué fuentes salió esa compilación


def archivos_fuente() -> list[Path]:
    """Archivos de FUENTES_WEB. En una copia del repositorio, los que Git sube (los ya
    agregados y los nuevos no ignorados), para que la huella sea la misma aquí que en GitHub Actions."""
    try:
        r = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                            "--", *FUENTES_WEB], cwd=FRONTEND,
                           capture_output=True, check=True)
        rutas = [FRONTEND / p for p in r.stdout.decode("utf-8").split("\0") if p]
        if rutas:
            return sorted(p for p in rutas if p.is_file())
    except (OSError, subprocess.CalledProcessError):
        pass
    rutas = []
    for nombre in FUENTES_WEB:
        origen = FRONTEND / nombre
        rutas += [p for p in origen.rglob("*") if p.is_file()] if origen.is_dir() else [origen]
    return sorted(rutas)


def huella_fuentes() -> str:
    """SHA-256 de las fuentes de la interfaz. Ignora el fin de línea (CRLF o LF) y ordena las rutas
    como texto, distinguiendo mayúsculas: Windows ordena sin distinguirlas y Linux (GitHub Actions) sí."""
    h = hashlib.sha256()
    for f in sorted(archivos_fuente(), key=lambda p: p.relative_to(FRONTEND).as_posix()):
        h.update(f.relative_to(FRONTEND).as_posix().encode("utf-8") + b"\0")
        h.update(f.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def verificar_interfaz() -> int:
    dist = FRONTEND / "dist"
    marca = dist / HUELLA
    if not (dist / "index.html").is_file():
        print("Falta frontend/dist: compílala con  py plataforma-power-meor/local/empaquetar.py --solo-interfaz")
        return 1
    if not marca.is_file() or marca.read_text(encoding="utf-8").strip() != huella_fuentes():
        print("frontend/dist no corresponde al código de frontend/. Compílala con\n"
              "  py plataforma-power-meor/local/empaquetar.py --solo-interfaz\n"
              "y sube frontend/dist en el mismo commit.")
        return 1
    print("frontend/dist está al día con el código de frontend/.")
    return 0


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
    huella = huella_fuentes()
    COMPILACION.mkdir(parents=True, exist_ok=True)
    for nombre in FUENTES_WEB:
        destino = COMPILACION / nombre
        borrar(destino)
        origen = FRONTEND / nombre
        if origen.is_dir():
            shutil.copytree(origen, destino, copy_function=shutil.copyfile)
        else:
            shutil.copyfile(origen, destino)
    huella_lock = hashlib.sha256((FRONTEND / "package-lock.json").read_bytes()).hexdigest()
    marca = COMPILACION / "node_modules" / ".huella-lock"
    if not marca.exists() or marca.read_text() != huella_lock:
        npm("ci", "--no-audit", "--no-fund", cwd=COMPILACION)
        marca.write_text(huella_lock)
    npm("run", "build", cwd=COMPILACION)
    destino = FRONTEND / "dist"
    borrar(destino)
    shutil.copytree(COMPILACION / "dist", destino, copy_function=shutil.copyfile)
    (destino / HUELLA).write_text(huella + "\n", encoding="utf-8")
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
    ap.add_argument("--solo-interfaz", action="store_true", help="Compilar frontend/dist sin armar el zip")
    ap.add_argument("--verificar-interfaz", action="store_true",
                    help="Solo revisar que frontend/dist corresponda al código de frontend/")
    a = ap.parse_args()
    if a.verificar_interfaz:
        return verificar_interfaz()
    if not a.sin_compilar:
        compilar_interfaz()
    if a.solo_interfaz:
        return 0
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
