# -*- coding: utf-8 -*-
"""Respaldo automático de Power Meor en modo local.

Una vez al día (al abrir la plataforma y luego cada hora se revisa si ya toca) copia:
  - la base de datos, con la API de respaldo de SQLite (copia consistente aunque esté en uso);
  - las imágenes subidas (archivos/assets), solo las que falten: nunca cambian, se guardan por su huella.

Destino: Documentos\\Power Meor\\Respaldos. Si Documentos está sincronizado con OneDrive,
el respaldo queda también fuera de la PC sin costo. Se conservan los 7 más recientes.
"""
from __future__ import annotations

import ctypes
import datetime as dt
import os
import shutil
import sqlite3
import threading
import time
import traceback
from pathlib import Path

CONSERVAR = 7
CADA_HORAS = 20

LEAME = """Respaldos de Power Meor
=======================

Power Meor guarda aquí, una vez al día, una copia de sus presentaciones (powermeor-FECHA.db)
y de las imágenes que subió (carpeta archivos). Se conservan las 7 copias más recientes.

Para restaurar una copia:
1. Cierre la ventana de Power Meor y espere unos segundos.
2. Abra la carpeta %LOCALAPPDATA%\\MeorHub\\PowerMeor\\datos
3. Borre powermeor.db, powermeor.db-wal y powermeor.db-shm (si existen).
4. Copie ahí el respaldo que quiera recuperar y cámbiele el nombre a powermeor.db
5. Copie la carpeta archivos de aquí dentro de datos (reemplace si se lo pregunta).
6. Abra Power Meor.
"""


def carpeta_documentos() -> Path:
    """Carpeta Documentos real de Windows (respeta la redirección a OneDrive)."""
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        g = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
            ruta = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            return Path(ruta)
    except Exception:
        pass
    return Path.home() / "Documents"


def carpeta_respaldos() -> Path:
    return carpeta_documentos() / "Power Meor" / "Respaldos"


def respaldar(datos: Path, destino: Path, forzar: bool = False) -> Path | None:
    """Hace el respaldo si el último tiene más de CADA_HORAS. Devuelve el archivo creado o None."""
    db = datos / "powermeor.db"
    if not db.is_file():
        return None
    destino.mkdir(parents=True, exist_ok=True)
    copias = sorted(destino.glob("powermeor-*.db"))
    if copias and not forzar and time.time() - copias[-1].stat().st_mtime < CADA_HORAS * 3600:
        return None

    nombre = destino / f"powermeor-{dt.datetime.now():%Y-%m-%d_%H%M}.db"
    tmp = nombre.with_name(nombre.name + ".tmp")
    origen = sqlite3.connect(str(db), timeout=30)
    try:
        copia = sqlite3.connect(str(tmp))
        try:
            origen.backup(copia)
        finally:
            copia.close()
    finally:
        origen.close()
    os.replace(tmp, nombre)

    imagenes = datos / "archivos" / "assets"
    if imagenes.is_dir():
        for f in imagenes.rglob("*"):
            if f.is_file() and not f.name.startswith(".tmp-"):
                d = destino / "archivos" / "assets" / f.relative_to(imagenes)
                if not d.exists() or d.stat().st_size != f.stat().st_size:
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, d)

    for vieja in sorted(destino.glob("powermeor-*.db"))[:-CONSERVAR]:
        vieja.unlink(missing_ok=True)
    leame = destino / "Cómo restaurar.txt"
    if not leame.exists():
        leame.write_text(LEAME, encoding="utf-8")
    return nombre


def iniciar(datos: Path, destino: Path) -> threading.Thread:
    """Revisa al arrancar y luego cada hora, en segundo plano."""
    def ciclo() -> None:
        while True:
            try:
                hecho = respaldar(datos, destino)
                if hecho:
                    print(f"Respaldo listo: {hecho}", flush=True)
            except Exception:
                traceback.print_exc()
            time.sleep(3600)

    t = threading.Thread(target=ciclo, name="respaldo", daemon=True)
    t.start()
    return t
