# -*- coding: utf-8 -*-
"""
Recibos de servicios - plataforma local de MEOR Hub.

Sirve la interfaz en http://127.0.0.1:8766 (solo en este equipo) y ejecuta el motor (motor.py, logica del
script meor_recibos v21): al iniciar sesion con las credenciales de los portales se descargan los recibos mas
recientes y se guardan en la carpeta "01. - Inmuebles" sincronizada con OneDrive, con el mismo nombre y orden.

Uso:  py app.py            (abre el navegador)
      py app.py --sin-abrir
Solo usa la biblioteca estandar de Python mas Playwright y pypdf (los mismos requisitos del script).
"""
from urllib.parse import quote
import json, os, sys, secrets, threading, subprocess, webbrowser, argparse, time, datetime as dt
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

AQUI = Path(__file__).resolve().parent
WEB = AQUI / "web"
PUERTO = 8766                                   # 8765 lo usa Control de viáticos; 8767, Viáticos de MEOR Hub
CREDENCIALES = AQUI / "credenciales.json"      # mismo formato que el script; nunca se sube al repositorio
CONFIG = AQUI / "config.json"

if sys.stdout is None or sys.stderr is None:   # con pythonw no hay consola: el registro va a un archivo
    _log = open(AQUI / "plataforma.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log; sys.stderr = sys.stderr or _log

import motor  # noqa: E402  (despues de preparar stdout)

TOKEN = secrets.token_urlsafe(24)               # cambia en cada arranque; lo usa solo la pagina servida aqui
TIPOS = {".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".png": "image/png", ".ico": "image/x-icon"}


# ---------------------------------------------------------------- configuracion y credenciales
def leer_json(ruta, defecto):
    try: return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception: return defecto

def escribir_json(ruta, datos):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")

def config():
    c = {"base": "", "navegador": "msedge", "headless": False, "crear_rutas": True,
         "ordenar_viejos": False, "diag": False}
    c.update(leer_json(CONFIG, {}))
    return c

def base_actual():
    c = config()
    return Path(c["base"]) if c.get("base") else motor._detectar_base()


# ---------------------------------------------------------------- estado de la corrida
class Estado:
    def __init__(s):
        s.lock = threading.Lock()
        s.corriendo = False
        s.eventos = []
        s.resumen = None
        s.inicio = None
        s.sesion = None          # credenciales en memoria mientras la plataforma esta abierta
        s.solo = None

    def emitir(s, ev):
        with s.lock:
            ev["n"] = len(s.eventos)
            s.eventos.append(ev)

E = Estado()
motor.EMISOR = E.emitir


def iniciar_corrida(cred, solo):
    with E.lock:
        if E.corriendo: return False, "Ya hay una descarga en curso."
        E.corriendo = True; E.eventos = []; E.resumen = None; E.inicio = time.time(); E.solo = solo
    c = config()

    def trabajo():
        try:
            res = motor.ejecutar(cred, solo=solo, headless=bool(c.get("headless")), base=str(base_actual()),
                                 navegador=c.get("navegador") or "msedge", no_crear=not c.get("crear_rutas", True),
                                 diag=bool(c.get("diag")), ordenar_viejos=bool(c.get("ordenar_viejos")))
        except Exception as e:
            res = {"estado": "error_fatal", "error": str(e), "nuevos": [], "no": [], "correcciones": [],
                   "alertas": [], "hallazgos": [], "reporte": None, "base": str(base_actual()), "duracion_s": 0}
        with E.lock:
            E.resumen = res; E.corriendo = False

    threading.Thread(target=trabajo, name="corrida", daemon=True).start()
    return True, ""


def dentro_de(ruta, raiz):
    try:
        Path(ruta).resolve().relative_to(Path(raiz).resolve()); return True
    except Exception:
        return False


def elegir_carpeta(inicial):
    """Abre el selector de carpetas de Windows en un proceso aparte (tkinter no debe correr en el hilo del servidor)."""
    codigo = ("import tkinter as t,tkinter.filedialog as f,sys;r=t.Tk();r.withdraw();r.attributes('-topmost',1);"
              "print(f.askdirectory(initialdir=sys.argv[1],title='Elige la carpeta 01. - Inmuebles') or '')")
    exe = sys.executable.replace("pythonw.exe", "python.exe")
    try:
        r = subprocess.run([exe, "-c", codigo, inicial], capture_output=True, text=True, timeout=600,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.strip()
    except Exception:
        return ""


# ---------------------------------------------------------------- servidor HTTP
class Manejador(BaseHTTPRequestHandler):
    server_version = "RecibosMeor"

    def log_message(self, fmt, *args):            # sin ruido en consola
        pass

    # --- utilidades
    def _host_valido(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _json(self, datos, codigo=200, cors=False):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        if cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _cuerpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0: return {}
        try: return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception: return {}

    def _autorizado(self):
        return self._host_valido() and secrets.compare_digest(self.headers.get("X-Token") or "", TOKEN)

    # --- CORS solo para /api/ping (la guia de MEOR Hub revisa si la plataforma esta abierta)
    def do_OPTIONS(self):
        self.send_response(204)
        if urlparse(self.path).path == "/api/ping":
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path); ruta = u.path
        if ruta == "/api/ping":
            return self._json({"ok": True, "app": "recibos", "version": motor.VERSION}, cors=True)
        if not self._host_valido():
            return self._json({"error": "Host no permitido"}, 403)
        if ruta in ("/", "/index.html"):
            html = (WEB / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
            cuerpo = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[".html"]); self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store"); self.send_header("X-Frame-Options", "DENY")
            self.end_headers(); self.wfile.write(cuerpo); return
        if ruta.startswith("/api/"):
            if not self._autorizado(): return self._json({"error": "No autorizado"}, 401)
            if ruta == "/api/config": return self._json(self._datos_config())
            if ruta == "/api/estado":
                desde = int((parse_qs(u.query).get("desde") or ["0"])[0] or 0)
                with E.lock:
                    return self._json({"corriendo": E.corriendo, "eventos": E.eventos[desde:], "total": len(E.eventos),
                                       "resumen": E.resumen, "inicio": E.inicio, "solo": E.solo,
                                       "sesion": E.sesion is not None})
            return self._json({"error": "No encontrado"}, 404)
        archivo = (WEB / ruta.lstrip("/")).resolve()
        if dentro_de(archivo, WEB) and archivo.is_file():
            datos = archivo.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TIPOS.get(archivo.suffix.lower(), "application/octet-stream"))
            self.send_header("Content-Length", str(len(datos))); self.end_headers(); self.wfile.write(datos); return
        self._json({"error": "No encontrado"}, 404)

    def do_POST(self):
        ruta = urlparse(self.path).path
        if not self._autorizado(): return self._json({"error": "No autorizado"}, 401)
        d = self._cuerpo()
        if ruta == "/api/acceso": return self._acceso(d)
        if ruta == "/api/ejecutar":
            if E.sesion is None: return self._json({"error": "Inicia sesión primero."}, 400)
            ok, msg = iniciar_corrida(E.sesion, d.get("solo") or None)
            return self._json({"ok": ok, "error": msg}, 200 if ok else 409)
        if ruta == "/api/cancelar":
            if E.corriendo: motor.CANCELAR.set()
            return self._json({"ok": True})
        if ruta == "/api/salir":
            if E.corriendo: return self._json({"error": "Espera a que termine o detén la descarga."}, 409)
            E.sesion = None; return self._json({"ok": True})
        if ruta == "/api/config": return self._guardar_config(d)
        if ruta == "/api/olvidar":
            try: CREDENCIALES.unlink()
            except FileNotFoundError: pass
            return self._json({"ok": True})
        if ruta == "/api/elegir-carpeta":
            r = elegir_carpeta(str(base_actual()))
            return self._json({"ruta": r})
        if ruta == "/api/abrir": return self._abrir(d)
        if ruta == "/api/apagar":
            if E.corriendo: return self._json({"error": "Hay una descarga en curso."}, 409)
            self._json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start(); return
        self._json({"error": "No encontrado"}, 404)

    # --- acciones
    def _datos_config(self):
        c = config(); b = base_actual(); guardadas = leer_json(CREDENCIALES, {})
        return {
            "version": motor.VERSION, "base": str(b), "base_existe": b.is_dir(), "base_manual": bool(c.get("base")),
            "navegador": c["navegador"], "headless": c["headless"], "crear_rutas": c["crear_rutas"],
            "ordenar_viejos": c["ordenar_viejos"], "diag": c["diag"],
            "portales": motor.PORTALES, "con_credenciales": motor.CON_CREDENCIALES,
            "inmuebles_cfe": motor.INMUEBLES_CFE,
            "credenciales": {p: {"usuario": (guardadas.get(p) or {}).get("usuario", ""),
                                 "guardada": bool((guardadas.get(p) or {}).get("password"))}
                             for p in motor.CON_CREDENCIALES},
            "sesion": E.sesion is not None, "corriendo": E.corriendo,
            "ultimo_reporte": self._ultimo_reporte(b),
        }

    @staticmethod
    def _ultimo_reporte(b):
        try:
            rep = sorted((b / "00. Reportes Automatizacion").glob("Reporte_*.md"), key=lambda f: f.stat().st_mtime)
            return str(rep[-1]) if rep else None
        except Exception:
            return None

    def _acceso(self, d):
        if E.corriendo: return self._json({"error": "Ya hay una descarga en curso."}, 409)
        if not base_actual().is_dir():
            return self._json({"error": "No encuentro la carpeta 01. - Inmuebles en este equipo. Sincronízala con OneDrive o elígela en Configuración."}, 400)
        guardadas = leer_json(CREDENCIALES, {})
        cred = {}
        for p in motor.CON_CREDENCIALES:
            x = (d.get("cred") or {}).get(p) or {}
            usuario = (x.get("usuario") or "").strip(); password = x.get("password") or ""
            g = guardadas.get(p) or {}
            if usuario and not password and g.get("usuario") == usuario: password = g.get("password", "")
            if usuario and password: cred[p] = {"usuario": usuario, "password": password}
        solo = (d.get("solo") or "").upper() or None
        necesita_cfe = solo in (None, "CFE") or solo in motor.ALIAS_CFE
        if necesita_cfe and "CFE" not in cred:
            return self._json({"error": "Escribe el usuario y la contraseña de CFE."}, 400)
        if solo in motor.CON_CREDENCIALES and solo not in cred:
            return self._json({"error": f"Escribe el usuario y la contraseña de {solo}."}, 400)
        if d.get("recordar"):
            guardadas.update(cred); escribir_json(CREDENCIALES, guardadas)
        E.sesion = cred
        ok, msg = iniciar_corrida(cred, solo)
        return self._json({"ok": ok, "error": msg}, 200 if ok else 409)

    def _guardar_config(self, d):
        c = leer_json(CONFIG, {})
        for k in ("base", "navegador", "headless", "crear_rutas", "ordenar_viejos", "diag"):
            if k in d: c[k] = d[k]
        if c.get("navegador") not in ("msedge", "chrome", "chromium"): c["navegador"] = "msedge"
        escribir_json(CONFIG, c)
        return self._json(self._datos_config())

    def _abrir(self, d):
        """Abre en el Explorador una carpeta o archivo, solo dentro de 01. - Inmuebles."""
        b = base_actual(); que = d.get("que")
        if que == "base": destino = b
        elif que == "reportes": destino = b / "00. Reportes Automatizacion"
        else: destino = Path(d.get("ruta") or "")
        if not destino.exists() or not dentro_de(destino, b):
            return self._json({"error": "La ruta no existe o está fuera de 01. - Inmuebles."}, 400)
        try:
            if destino.is_file() and d.get("seleccionar"):
                subprocess.Popen(["explorer", "/select,", str(destino)])
            else:
                os.startfile(str(destino))
            return self._json({"ok": True})
        except Exception as e:
            return self._json({"error": str(e)}, 500)


def plataforma_abierta():
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/api/ping", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == "recibos"
    except Exception:
        return False


def aviso_windows(texto):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, "Recibos de servicios · MEOR Hub", 0x40)
    except Exception:
        print(texto, flush=True)



def hub_del_vinculo(args):
    """De «meor-…://abrir?hub=https://…» (botón Abrir de MEOR Hub) toma solo el origen de MEOR Hub,
    para el enlace «Volver a MEOR Hub». Cualquier otra cosa se ignora."""
    import re
    from urllib.parse import parse_qs, urlsplit
    for arg in args:
        if arg.lower().startswith("meor-"):
            hub = parse_qs(urlsplit(arg).query).get("hub", [""])[0]
            if re.fullmatch(r"https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?/?", hub):
                return hub
    return ""


def main():
    ap = argparse.ArgumentParser(description="Recibos de servicios - plataforma local de MEOR Hub")
    ap.add_argument("--sin-abrir", action="store_true", help="No abrir el navegador al iniciar")
    a, extra = ap.parse_known_args()   # extra: vínculo meor-…:// cuando se abre desde MEOR Hub
    url = f"http://127.0.0.1:{PUERTO}/"
    hub = hub_del_vinculo(extra)
    abrir = url + ("?hub=" + quote(hub, safe="") if hub else "")
    if plataforma_abierta():                      # ya esta corriendo: solo abre la pagina
        if not a.sin_abrir: webbrowser.open(abrir)
        return
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    except OSError:
        aviso_windows(f"El puerto {PUERTO} de este equipo lo está usando otro programa, así que Recibos de servicios "
                      "no pudo abrirse. Cierra ese programa o reinicia el equipo e intenta de nuevo.")
        return
    srv.daemon_threads = True
    print(f"{dt.datetime.now():%H:%M:%S} Recibos de servicios en {url}", flush=True)
    if not a.sin_abrir: threading.Timer(0.6, lambda: webbrowser.open(abrir)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close()


if __name__ == "__main__":
    main()
