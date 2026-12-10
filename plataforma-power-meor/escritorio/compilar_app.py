# -*- coding: utf-8 -*-
"""Compila el instalador de Power Meor para Windows (app de escritorio con Tauri).

Uso:  py escritorio/compilar_app.py [--reusar-servidor] [--sin-firma] [--notas "texto"]

Pasos:
1. Servidor: compila la API y la interfaz con PyInstaller (compilar_servidor.py) y lo prueba.
2. Copia el proyecto Tauri a %LOCALAPPDATA%\\MeorHub\\PowerMeor\\compilacion\\tauri
   (fuera de OneDrive: node_modules y target pesan cientos de MB y no deben sincronizarse).
3. Compila la app y el instalador NSIS (instalación por usuario, sin permisos de administrador).
4. Firma el instalador para el actualizador con la llave privada, que nunca va en el repositorio:
   variable TAURI_SIGNING_PRIVATE_KEY (en GitHub Actions es un secreto) o, en esta PC,
   %USERPROFILE%\\.meor\\power-meor-updater.key y .password.
5. Deja en plataforma-power-meor/dist/escritorio/:
     PowerMeor_<versión>_x64-setup.exe   instalador de esa versión
     PowerMeor_<versión>_x64-setup.exe.sig  firma para el actualizador
     PowerMeor-instalador.exe            misma copia con nombre fijo (enlace de descarga del Hub)
     latest.json                         aviso de versión que leen las apps instaladas

Con --sin-firma se compila sin archivos de actualización (solo para pruebas en esta PC).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
import compilar_servidor as cs  # noqa: E402

PROYECTO = cs.COMPILACION / "tauri"
SALIDA = RAIZ / "dist" / "escritorio"
REPO_VERSIONES = "meor-plataforma/power-meor-releases"
LLAVES = Path.home() / ".meor"
COPIAR = ["package.json", "package-lock.json", "pagina",
          "src-tauri/Cargo.toml", "src-tauri/Cargo.lock", "src-tauri/build.rs", "src-tauri/tauri.conf.json",
          "src-tauri/capabilities", "src-tauri/icons", "src-tauri/src"]


def herramienta(nombre: str) -> str:
    ruta = shutil.which(nombre)
    if not ruta:
        raise SystemExit(f"No se encontró {nombre}. Revise escritorio/README.md (requisitos para compilar).")
    return ruta


def sincronizar() -> None:
    """Copia el proyecto del repositorio a la carpeta de compilación (sin tocar node_modules, target ni servidor)."""
    PROYECTO.mkdir(parents=True, exist_ok=True)
    for rel in COPIAR:
        origen, destino = AQUI / rel, PROYECTO / rel
        if origen.is_dir():
            cs.borrar(destino)
            shutil.copytree(origen, destino, copy_function=shutil.copyfile)
        elif origen.is_file():
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origen, destino)


def devolver_candados() -> None:
    """Los archivos de versiones exactas (lock) se guardan en el repositorio para compilar siempre igual."""
    for rel in ("package-lock.json", "src-tauri/Cargo.lock"):
        if (PROYECTO / rel).is_file():
            shutil.copyfile(PROYECTO / rel, AQUI / rel)


def entorno_firma(sin_firma: bool) -> dict[str, str]:
    env = dict(os.environ)
    cargo = Path.home() / ".cargo" / "bin"
    if cargo.is_dir() and str(cargo).lower() not in env.get("PATH", "").lower():
        env["PATH"] = f"{cargo}{os.pathsep}{env.get('PATH', '')}"
    if sin_firma or env.get("TAURI_SIGNING_PRIVATE_KEY"):
        return env
    llave, clave = LLAVES / "power-meor-updater.key", LLAVES / "power-meor-updater.password"
    if not llave.is_file():
        raise SystemExit(
            f"No está la llave para firmar actualizaciones ({llave}).\n"
            "Use --sin-firma para una compilación de prueba, o defina TAURI_SIGNING_PRIVATE_KEY.")
    env["TAURI_SIGNING_PRIVATE_KEY"] = llave.read_text(encoding="utf-8").strip()
    env["TAURI_SIGNING_PRIVATE_KEY_PASSWORD"] = clave.read_text(encoding="utf-8").strip() if clave.is_file() else ""
    return env


def version() -> str:
    return json.loads((AQUI / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))["version"]


def revisar_destino_actualizador() -> None:
    conf = json.loads((AQUI / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    url = conf["plugins"]["updater"]["endpoints"][0]
    if REPO_VERSIONES not in url:
        raise SystemExit(f"tauri.conf.json busca actualizaciones en {url}, pero este script publica para {REPO_VERSIONES}.")


def compilar_app(sin_firma: bool) -> None:
    npm = herramienta("npm")
    herramienta("node")
    env = entorno_firma(sin_firma)
    if not shutil.which("cargo", path=env["PATH"]):
        raise SystemExit("No se encontró Rust (cargo). Revise escritorio/README.md.")
    instalar = [npm, "ci"] if (PROYECTO / "package-lock.json").is_file() else [npm, "install"]
    subprocess.run(instalar + ["--no-audit", "--no-fund"], check=True, cwd=PROYECTO, env=env)
    cli = PROYECTO / "node_modules" / "@tauri-apps" / "cli" / "tauri.js"
    orden = [herramienta("node"), str(cli), "build", "--bundles", "nsis"]
    if sin_firma:
        orden += ["--config", json.dumps({"bundle": {"createUpdaterArtifacts": False}})]
    subprocess.run(orden, check=True, cwd=PROYECTO, env=env)


def entregar(v: str, sin_firma: bool, notas: str) -> Path:
    nsis = PROYECTO / "src-tauri" / "target" / "release" / "bundle" / "nsis"
    instalador = nsis / f"Power Meor_{v}_x64-setup.exe"
    if not instalador.is_file():
        raise SystemExit(f"No se generó el instalador esperado: {instalador}")
    cs.borrar(SALIDA)
    SALIDA.mkdir(parents=True)
    nombre = f"PowerMeor_{v}_x64-setup.exe"
    shutil.copyfile(instalador, SALIDA / nombre)
    shutil.copyfile(instalador, SALIDA / "PowerMeor-instalador.exe")
    if not sin_firma:
        firma = Path(str(instalador) + ".sig").read_text(encoding="utf-8").strip()
        (SALIDA / f"{nombre}.sig").write_text(firma, encoding="utf-8")
        aviso = {
            "version": v,
            "notes": notas,
            "pub_date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "platforms": {
                "windows-x86_64": {
                    "signature": firma,
                    "url": f"https://github.com/{REPO_VERSIONES}/releases/download/v{v}/{nombre}",
                }
            },
        }
        (SALIDA / "latest.json").write_text(json.dumps(aviso, ensure_ascii=False, indent=2), encoding="utf-8")
    return SALIDA / nombre


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reusar-servidor", action="store_true", help="No recompilar el servidor si ya está compilado")
    ap.add_argument("--sin-firma", action="store_true", help="Compilación de prueba, sin archivos para el actualizador")
    ap.add_argument("--con-myriad", action="store_true", help="Incluir Myriad Pro (solo distribución interna)")
    ap.add_argument("--notas", default=os.environ.get("NOTAS", "").strip() or "Mejoras y correcciones.")
    a = ap.parse_args()

    revisar_destino_actualizador()
    v = version()
    print(f"Power Meor {v}: compilando instalador", flush=True)
    if not (a.reusar_servidor and (cs.DESTINO / f"{cs.NOMBRE}.exe").is_file()):
        cs.compilar_todo(a.con_myriad)
    sincronizar()
    compilar_app(a.sin_firma)
    devolver_candados()
    final = entregar(v, a.sin_firma, a.notas)
    print(f"Instalador listo: {final} ({final.stat().st_size / 1048576:,.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
