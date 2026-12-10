# -*- coding: utf-8 -*-
"""Power Meor en modo local: una sola PC, sin Docker.

Lo abre «Abrir Power Meor.pyw». Usa la misma API y la misma interfaz que la versión
de servidor, con tres cambios: base de datos SQLite, archivos en una carpeta y
exportación en el mismo proceso (PDF con PowerPoint o LibreOffice de la PC).

  Dirección:  http://127.0.0.1:8768  (solo esta PC)
  Datos:      %LOCALAPPDATA%\\MeorHub\\PowerMeor\\datos  (powermeor.db y archivos\\)
  Respaldo:   Documentos\\Power Meor\\Respaldos, una vez al día (local/respaldo.py)

Uso de desarrollo:  python local/servidor.py [--sin-abrir] [--datos CARPETA] [--puerto N]

App de escritorio (Tauri): este mismo archivo, compilado con PyInstaller, corre como
proceso interno de la app con --escritorio --vigilar-pid <pid de la app>. Ver escritorio/.
"""
import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

EMPAQUETADO = getattr(sys, "frozen", False)  # True dentro de la app de escritorio (PyInstaller)
if EMPAQUETADO:
    _PAQUETE = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    BACKEND = _PAQUETE / "backend"
    INTERFAZ = _PAQUETE / "interfaz"
    MARCA = _PAQUETE / "brand"
else:
    RAIZ = Path(__file__).resolve().parents[1]
    BACKEND = RAIZ / "backend"
    INTERFAZ = RAIZ / "frontend" / "dist"
    MARCA = RAIZ / "brand"
PUERTO = 8768
BASE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "PowerMeor"
TITULO = "Power Meor · MEOR Hub"


# --- Avisos y registro -------------------------------------------------------------------

def aviso(texto: str, error: bool = False) -> None:
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, texto, TITULO, 0x10 if error else 0x40)
    except Exception:
        print(texto, flush=True)


def preparar_registro(datos: Path) -> None:
    """Con pythonw no hay consola: la salida va a datos\\plataforma.log (se rota a los 2 MB)."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    log = datos / "plataforma.log"
    try:
        if log.exists() and log.stat().st_size > 2_000_000:
            os.replace(log, log.with_suffix(".log.1"))
    except OSError:
        pass
    f = open(log, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or f
    sys.stderr = sys.stderr or f


# --- Persona de Windows -------------------------------------------------------------------

def _get_user_name_ex(formato: int) -> str:
    try:
        import ctypes

        n = ctypes.c_ulong(512)
        buf = ctypes.create_unicode_buffer(n.value)
        if ctypes.windll.secur32.GetUserNameExW(formato, buf, ctypes.byref(n)):
            return buf.value.strip()
    except Exception:
        pass
    return ""


def _registro(ruta: str, valor: str) -> str:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ruta) as k:
            return str(winreg.QueryValueEx(k, valor)[0]).strip()
    except Exception:
        return ""


def _correo_office() -> str:
    try:
        import winreg

        base = r"Software\Microsoft\Office\16.0\Common\Identity\Identities"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                correo = _registro(base + "\\" + winreg.EnumKey(k, i), "EmailAddress")
                if "@" in correo:
                    return correo
    except Exception:
        pass
    return ""


def persona_windows() -> tuple[str, str, str]:
    """(cuenta, nombre para mostrar, correo). La cuenta es estable entre aperturas."""
    cuenta = os.environ.get("USERNAME", "").strip() or "usuario"
    nombre = (_registro(r"Software\Microsoft\Office\Common\UserInfo", "UserName")
              or _get_user_name_ex(3) or cuenta)
    correo = _get_user_name_ex(8) or _correo_office()
    return cuenta, nombre, correo if "@" in correo else ""


# --- Instancia y ventana ------------------------------------------------------------------

def instancia_activa(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "api/health", timeout=2) as r:
            return json.load(r).get("runMode") == "local"
    except Exception:
        return False


def reservar_puerto(puerto: int) -> socket.socket:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows: nadie más puede tomar el mismo puerto
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        s.bind(("127.0.0.1", puerto))
    except OSError:
        s.close()
        raise
    return s


def abrir_ventana(url: str) -> None:
    """Abre Power Meor en su propia ventana (modo aplicación de Edge); si no hay Edge, en el navegador."""
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        edge = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if edge.is_file():
            subprocess.Popen([str(edge), f"--app={url}"], close_fds=True)
            return
    webbrowser.open(url)


def _abrir_cuando_responda(url: str) -> None:
    for _ in range(120):
        if instancia_activa(url):
            abrir_ventana(url)
            return
        time.sleep(0.5)


# --- Preparación --------------------------------------------------------------------------

def configurar_entorno(datos: Path, url: str) -> None:
    from sqlalchemy.engine import URL

    cuenta, nombre, correo = persona_windows()
    os.environ.update({
        "RUN_MODE": "local",
        "AUTH_MODE": "local",
        "ENV": "development",
        "DATA_DIR": str(datos),
        "FRONTEND_DIR": str(INTERFAZ),
        "BRAND_DIR": str(MARCA),
        "DATABASE_URL": URL.create("sqlite", database=str(datos / "powermeor.db")).render_as_string(),
        "NOTIFY_CHANNEL": "none",
        "PUBLIC_URL": url.rstrip("/"),
        "SECRET_KEY": secrets.token_hex(32),
        "LOCAL_USER_ID": cuenta,
        "LOCAL_USER_NAME": nombre,
        "LOCAL_USER_EMAIL": correo,
    })


def migrar() -> None:
    """Crea o actualiza la base de datos con las mismas migraciones de Alembic del servidor."""
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(cfg, "head")


def comprobar_requisitos() -> bool:
    try:
        import alembic  # noqa: F401
        import fastapi  # noqa: F401
        import pptx  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError:
        aviso("Faltan los requisitos de Power Meor. Abra «Instalar requisitos.bat» de esta carpeta y vuelva a intentarlo.", error=True)
        return False
    return True


def vigilar_proceso(pid: int, al_terminar) -> None:
    """Llama a al_terminar() cuando el proceso pid (la app de escritorio) deja de existir."""
    def esperar() -> None:
        import ctypes

        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if h:
            k32.WaitForSingleObject(h, 0xFFFFFFFF)
            k32.CloseHandle(h)
        al_terminar()

    threading.Thread(target=esperar, name="vigilar-app", daemon=True).start()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Power Meor en modo local (MEOR Hub)")
    ap.add_argument("--sin-abrir", action="store_true", help="No abrir la ventana al iniciar")
    ap.add_argument("--datos", type=Path, default=BASE / "datos", help="Carpeta de la base de datos y los archivos")
    ap.add_argument("--puerto", type=int, default=PUERTO)
    ap.add_argument("--respaldos", type=Path, default=None, help="Carpeta de respaldos (por omisión Documentos\\Power Meor\\Respaldos)")
    ap.add_argument("--sin-respaldo", action="store_true", help="No hacer respaldos automáticos")
    ap.add_argument("--escritorio", action="store_true", help="Lo abre la app de escritorio: sin ventanas propias")
    ap.add_argument("--vigilar-pid", type=int, default=0, help="Cerrar el servidor cuando termine este proceso")
    a, _vinculo = ap.parse_known_args(argv)  # _vinculo: meor-powermeor:// cuando se abre desde MEOR Hub
    if a.escritorio:
        a.sin_abrir = True

    datos = a.datos.resolve()
    datos.mkdir(parents=True, exist_ok=True)
    preparar_registro(datos)
    url = f"http://127.0.0.1:{a.puerto}/"
    error_arranque = datos / "ultimo-error.txt"
    error_arranque.unlink(missing_ok=True)

    def fallar(texto: str) -> int:
        """En la app de escritorio el error lo muestra la propia app; si no, un aviso de Windows."""
        print(texto, flush=True)
        if a.escritorio:
            error_arranque.write_text(texto, encoding="utf-8")
        else:
            aviso(texto, error=True)
        return 1

    if instancia_activa(url):
        if not a.sin_abrir:
            abrir_ventana(url)
        return 0
    try:
        sock = reservar_puerto(a.puerto)
    except OSError:
        for _ in range(20):  # quizá otra apertura está arrancando en este momento
            time.sleep(0.5)
            if instancia_activa(url):
                if not a.sin_abrir:
                    abrir_ventana(url)
                return 0
        return fallar(f"No se pudo abrir Power Meor: el puerto {a.puerto} lo está usando otro programa. "
                      "Cierre ese programa o reinicie la PC y vuelva a intentarlo.")
    if not (INTERFAZ / "index.html").is_file():
        sock.close()
        return fallar("Falta la interfaz de Power Meor. Descargue de nuevo la plataforma desde MEOR Hub.")
    if not comprobar_requisitos():
        sock.close()
        return 1

    configurar_entorno(datos, url)
    os.chdir(datos)
    sys.path.insert(0, str(BACKEND))
    try:
        migrar()
    except Exception as exc:
        sock.close()
        import traceback

        traceback.print_exc()
        return fallar(f"No fue posible preparar la base de datos de Power Meor.\n\n{exc}\n\nDetalle en {datos / 'plataforma.log'}")

    if not a.sin_respaldo:
        import respaldo

        respaldo.iniciar(datos, (a.respaldos or respaldo.carpeta_respaldos()).resolve())

    import uvicorn
    from fastapi import HTTPException, Request

    from app.main import app

    servidor = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))

    @app.post("/api/local/apagar", include_in_schema=False)
    def apagar(request: Request) -> dict:
        """Cierra la plataforma (lo usa el instalador antes de actualizar)."""
        if request.headers.get("x-requested-with") != "studio":
            raise HTTPException(403, "Petición rechazada (CSRF).")
        servidor.should_exit = True
        return {"ok": True}

    if a.vigilar_pid:
        def cerrar() -> None:
            servidor.should_exit = True

        vigilar_proceso(a.vigilar_pid, cerrar)
    if a.escritorio or EMPAQUETADO:
        def fuentes() -> None:
            try:
                import instalar_fuentes

                instalar_fuentes.instalar(MARCA / "fonts")
            except Exception:
                import traceback

                traceback.print_exc()

        threading.Thread(target=fuentes, name="fuentes", daemon=True).start()

    print(f"Power Meor en {url} · datos en {datos}", flush=True)
    if not a.sin_abrir:
        threading.Thread(target=_abrir_cuando_responda, args=(url,), daemon=True).start()
    servidor.run(sockets=[sock])
    return 0


if __name__ == "__main__":
    sys.exit(main())
