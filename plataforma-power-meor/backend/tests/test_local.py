"""Modo local (MEOR Hub, sin Docker): almacenamiento en carpeta y validación de la configuración."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.storage import LocalStore


def test_local_store_guarda_y_lee(tmp_path):
    store = LocalStore(tmp_path / "archivos")
    store.put("assets/ab/abc.png", b"\x89PNG", "image/png")
    assert store.exists("assets/ab/abc.png")
    assert store.get("assets/ab/abc.png") == b"\x89PNG"
    store.put("assets/ab/abc.png", b"nuevo", "image/png")
    assert store.get("assets/ab/abc.png") == b"nuevo"
    assert not list((tmp_path / "archivos" / "assets" / "ab").glob(".tmp-*"))
    assert store.ping()


def test_local_store_falta(tmp_path):
    store = LocalStore(tmp_path)
    assert not store.exists("exports/no.pptx")
    with pytest.raises(KeyError):
        store.get("exports/no.pptx")


@pytest.mark.parametrize("key", ["../fuera.txt", "assets/../../fuera.txt", "C:/Windows/win.ini", "", "/"])
def test_local_store_rechaza_rutas_fuera(tmp_path, key):
    store = LocalStore(tmp_path / "archivos")
    with pytest.raises(ValueError):
        store.put(key, b"x", "text/plain")
    assert not store.exists(key)


def test_auth_local_exige_modo_local(tmp_path):
    with pytest.raises(RuntimeError, match="RUN_MODE=local"):
        Settings(_env_file=None, auth_mode="local").check()
    with pytest.raises(RuntimeError, match="AUTH_MODE=local"):
        Settings(_env_file=None, run_mode="local", auth_mode="dev", data_dir=tmp_path).check()
    with pytest.raises(RuntimeError, match="DATA_DIR"):
        Settings(_env_file=None, run_mode="local", auth_mode="local").check()
    Settings(_env_file=None, run_mode="local", auth_mode="local", data_dir=tmp_path).check()
