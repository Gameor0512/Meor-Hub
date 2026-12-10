# -*- coding: utf-8 -*-
"""Cambia la versión de Power Meor en todos los lugares a la vez.

Uso:
  py local/version.py              muestra la versión actual
  py local/version.py 1.1.0        cambia a 1.1.0
  py local/version.py parche|menor|mayor   sube 1.0.0 -> 1.0.1 | 1.1.0 | 2.0.0

Archivos que actualiza (siempre deben coincidir):
  backend/app/version.py                 la muestra la API (/api/health)
  escritorio/src-tauri/tauri.conf.json   la usa el instalador y el actualizador
  escritorio/src-tauri/Cargo.toml (+ Cargo.lock)
  escritorio/package.json

Después: commit, etiqueta power-meor-v<versión> y push de la etiqueta. GitHub Actions
compila el instalador y lo publica; las apps instaladas avisan de la versión nueva.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PY = RAIZ / "backend" / "app" / "version.py"
CONF = RAIZ / "escritorio" / "src-tauri" / "tauri.conf.json"
CARGO = RAIZ / "escritorio" / "src-tauri" / "Cargo.toml"
CANDADO = RAIZ / "escritorio" / "src-tauri" / "Cargo.lock"
PAQUETE = RAIZ / "escritorio" / "package.json"
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def escribir(ruta: Path, texto: str) -> None:
    ruta.write_bytes(texto.encode("utf-8"))  # sin cambiar los finales de línea


def actuales() -> dict[str, str]:
    return {
        "backend/app/version.py": re.search(r'__version__ = "([^"]+)"', leer(PY)).group(1),
        "tauri.conf.json": json.loads(leer(CONF))["version"],
        "Cargo.toml": re.search(r'(?m)^version = "([^"]+)"', leer(CARGO)).group(1),
        "package.json": json.loads(leer(PAQUETE))["version"],
    }


def siguiente(actual: str, paso: str) -> str:
    m = SEMVER.match(actual)
    if not m:
        raise SystemExit(f"La versión actual ({actual}) no tiene el formato X.Y.Z.")
    mayor, menor, parche = map(int, m.groups())
    return {"mayor": f"{mayor + 1}.0.0", "menor": f"{mayor}.{menor + 1}.0", "parche": f"{mayor}.{menor}.{parche + 1}"}[paso]


def reemplazar_una(texto: str, patron: str, nuevo: str, archivo: str) -> str:
    resultado, n = re.subn(patron, nuevo, texto, count=1, flags=re.M)
    if n != 1:
        raise SystemExit(f"No se encontró la versión en {archivo}.")
    return resultado


def cambiar(v: str) -> None:
    escribir(PY, reemplazar_una(leer(PY), r'__version__ = "[^"]+"', f'__version__ = "{v}"', "version.py"))
    escribir(CONF, reemplazar_una(leer(CONF), r'^(  "version": )"[^"]+"', rf'\g<1>"{v}"', "tauri.conf.json"))
    escribir(CARGO, reemplazar_una(leer(CARGO), r'^version = "[^"]+"', f'version = "{v}"', "Cargo.toml"))
    escribir(PAQUETE, reemplazar_una(leer(PAQUETE), r'^(  "version": )"[^"]+"', rf'\g<1>"{v}"', "package.json"))
    if CANDADO.is_file():
        escribir(CANDADO, reemplazar_una(leer(CANDADO), r'(name = "power-meor"\r?\nversion = )"[^"]+"', rf'\g<1>"{v}"', "Cargo.lock"))


def main() -> int:
    vs = actuales()
    actual = vs["tauri.conf.json"]
    if len(sys.argv) < 2:
        for archivo, valor in vs.items():
            print(f"{valor:>10}  {archivo}")
        if len(set(vs.values())) > 1:
            print("Las versiones no coinciden: ejecute py local/version.py <versión> para igualarlas.")
            return 1
        return 0
    pedido = sys.argv[1].strip().lower().removeprefix("v")
    nueva = siguiente(actual, pedido) if pedido in ("mayor", "menor", "parche") else pedido
    if not SEMVER.match(nueva):
        raise SystemExit("Use el formato X.Y.Z (por ejemplo 1.2.0), o parche, menor o mayor.")
    if tuple(map(int, nueva.split("."))) <= tuple(map(int, actual.split("."))):
        raise SystemExit(f"La versión nueva ({nueva}) debe ser mayor que la actual ({actual}); "
                         "las apps instaladas solo se actualizan hacia una versión mayor.")
    cambiar(nueva)
    print(f"Power Meor {actual} -> {nueva}\n")
    print("Siguientes pasos:")
    print(f'  git commit -am "Power Meor {nueva}"')
    print(f'  git tag -a power-meor-v{nueva} -m "Qué cambió en esta versión (lo verán los usuarios al actualizar)"')
    print(f"  git push origin main power-meor-v{nueva}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
