# -*- coding: utf-8 -*-
"""
Viáticos - plataforma local de MEOR Hub.

Sirve la interfaz en http://127.0.0.1:8767 (solo en este equipo). Tres pasos: datos del viaje, comprobantes
(XML, PDF o fotos, leídos con el mismo motor que "Control de viáticos": CFDI exacto, OCR de Windows y QR del SAT)
y Excel desglosado y explicado. Nada sale del equipo.

Uso:  Abrir Viaticos Meor.pyw        (acceso directo del escritorio)
      python app.py [--sin-abrir]
"""
from __future__ import annotations

from urllib.parse import quote
import argparse
import datetime as dt
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

AQUI = Path(__file__).resolve().parent
WEB = AQUI / "web"
PUERTO = 8767
CONFIG = AQUI / "config.json"                  # carpeta de trabajo, RFC de la empresa y quién elabora; no va al repositorio

if sys.stdout is None or sys.stderr is None:   # con pythonw no hay consola: el registro va a un archivo
    _log = open(AQUI / "plataforma.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
sys.path.insert(0, str(AQUI))

import excel   # noqa: E402
import nucleo  # noqa: E402
import ocr     # noqa: E402

TOKEN = secrets.token_urlsafe(24)               # cambia en cada arranque; lo usa solo la página servida aquí
TIPOS = {".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".webp": "image/webp", ".bmp": "image/bmp", ".tif": "image/tiff", ".tiff": "image/tiff",
         ".pdf": "application/pdf", ".xml": "text/plain; charset=utf-8", ".ico": "image/x-icon",
         ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
LIMITE_SUBIDA = nucleo.fx.TAMANO_MAXIMO + 1024


# ---------------------------------------------------------------- configuración
def config() -> dict:
    c = {"carpeta": "", "rfc_empresa": "OME160504MT5", "usuario": ""}
    c.update(nucleo.leer_json(CONFIG, {}))
    return c


def carpeta_trabajo() -> Path:
    c = config()
    return Path(c["carpeta"]) if c.get("carpeta") else nucleo.carpeta_documentos() / "Viáticos MEOR"


def almacen() -> nucleo.Almacen:
    return nucleo.Almacen(carpeta_trabajo(), config().get("rfc_empresa", ""))


def estado_ocr() -> dict:
    ok, detalle = ocr.ocr_disponible()
    detalle = (detalle.replace("Ejecute diagnostico.bat para ver cómo instalarlo.",
                               "Agrega el idioma Español en Configuración de Windows > Hora e idioma.")
                      .replace("Ejecute instalar_viaticos.bat.", "Ejecuta «Instalar requisitos» de la plataforma.")
                      .replace("Instale el paquete", "Instala el paquete"))
    return {"ok": ok, "detalle": detalle}


# ---------------------------------------------------------------- lectura en segundo plano
class Trabajos:
    """Una lectura a la vez: el OCR de Windows y el disco no ganan nada leyendo en paralelo."""

    def __init__(self):
        self.lock = threading.Lock()
        self.items: dict[str, dict] = {}
        self.ocupado = False

    def iniciar(self, cid: str, archivos: list[str]) -> tuple[str | None, str]:
        with self.lock:
            if self.ocupado:
                return None, "Espera a que termine la lectura en curso."
            self.ocupado = True
            tid = uuid.uuid4().hex[:12]
            self.items[tid] = {"estado": "leyendo", "archivo": "", "hechos": 0, "total": len(archivos), "resultado": None,
                               "error": "", "cid": cid, "inicio": time.time()}

        def progreso(nombre, hechos, total):
            with self.lock:
                self.items[tid].update(archivo=nombre, hechos=hechos, total=total)

        def trabajo():
            try:
                res = almacen().incorporar(cid, archivos, progreso)
                fin = {"estado": "listo", "resultado": res}
            except Exception as e:  # noqa: BLE001
                fin = {"estado": "error", "error": str(e) or type(e).__name__}
            with self.lock:
                self.items[tid].update(fin, fin=time.time())
                self.ocupado = False

        threading.Thread(target=trabajo, name="lectura", daemon=True).start()
        return tid, ""

    def ver(self, tid: str) -> dict | None:
        with self.lock:
            t = self.items.get(tid)
            return dict(t) if t else None


T = Trabajos()


def dentro_de(ruta, raiz) -> bool:
    try:
        Path(ruta).resolve().relative_to(Path(raiz).resolve())
        return True
    except Exception:
        return False


def elegir_carpeta(inicial: str) -> str:
    """Selector de carpetas de Windows en un proceso aparte (tkinter no debe correr en el hilo del servidor)."""
    codigo = ("import tkinter as t,tkinter.filedialog as f,sys;r=t.Tk();r.withdraw();r.attributes('-topmost',1);"
              "print(f.askdirectory(initialdir=sys.argv[1],title='Elige la carpeta donde se guardan las comprobaciones') or '')")
    exe = sys.executable.replace("pythonw.exe", "python.exe")
    try:
        r = subprocess.run([exe, "-c", codigo, inicial], capture_output=True, text=True, timeout=600,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.strip()
    except Exception:
        return ""


def generar_excel(cid: str) -> dict:
    al = almacen()
    with al.candado:
        comp = al.cargar(cid)
        calc = nucleo.calcular(comp, al.rfc_empresa)
        if not calc["comprobantes"]:
            raise ValueError("Agrega al menos un comprobante antes de generar el Excel.")
        al.renombrar_archivos(comp, calc)
        al.guardar(comp)
        comp = al.cargar(cid)
        calc = nucleo.calcular(comp, al.rfc_empresa)
        carpeta = al.carpeta(cid)
        ruta = carpeta / excel.nombre_excel(comp)
        try:
            excel.generar(comp, calc, ruta, config().get("usuario", ""), al.rfc_empresa)
        except PermissionError:
            # El Excel anterior está abierto: se guarda una versión nueva con la hora.
            ruta = carpeta / (ruta.stem + f" ({dt.datetime.now():%H.%M})" + ruta.suffix)
            excel.generar(comp, calc, ruta, config().get("usuario", ""), al.rfc_empresa)
        comp["excel"] = ruta.name
        comp["excel_generado"] = nucleo.ahora()
        al.guardar(comp)
        return {"archivo": ruta.name, "carpeta": str(carpeta)}


# ---------------------------------------------------------------- servidor HTTP
class Manejador(BaseHTTPRequestHandler):
    server_version = "ViaticosMeor"

    def log_message(self, fmt, *args):
        pass

    # --- utilidades
    def _host_valido(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _json(self, datos, codigo=200, cors=False):
        cuerpo = json.dumps(datos, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        if cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _archivo(self, ruta: Path, descarga: bool = False):
        datos = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TIPOS.get(ruta.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        modo = "attachment" if descarga else "inline"
        self.send_header("Content-Disposition", f"{modo}; filename*=UTF-8''{quote(ruta.name)}")
        self.end_headers()
        self.wfile.write(datos)

    def _vista_png(self, ruta: Path, pagina: str):
        """Página del PDF o foto como PNG: se ve igual en cualquier navegador, sin depender de su visor de PDF."""
        import pymupdf
        with pymupdf.open(str(ruta)) as doc:
            n = doc.page_count
            i = min(max(int(pagina) if str(pagina).isdigit() else 0, 0), n - 1)
            pag = doc[i]
            zoom = min(2.0, 1400 / max(pag.rect.width, 1))
            datos = pag.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png")
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Paginas", str(n))
        self.end_headers()
        self.wfile.write(datos)

    def _cuerpo(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 2_000_000:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def _autorizado(self, token: str | None = None) -> bool:
        return self._host_valido() and secrets.compare_digest(token or self.headers.get("X-Token") or "", TOKEN)

    def _partes(self, ruta: str) -> list[str]:
        return [unquote(p) for p in ruta.strip("/").split("/")]

    # --- CORS solo para /api/ping
    def do_OPTIONS(self):
        self.send_response(204)
        if urlparse(self.path).path == "/api/ping":
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        ruta, q = u.path, parse_qs(u.query)
        if ruta == "/api/ping":
            return self._json({"ok": True, "app": "viaticos", "version": nucleo.VERSION}, cors=True)
        if not self._host_valido():
            return self._json({"error": "Host no permitido"}, 403)
        try:
            if ruta in ("/", "/index.html"):
                html = (WEB / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
                cuerpo = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", TIPOS[".html"])
                self.send_header("Content-Length", str(len(cuerpo)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Frame-Options", "DENY")
                self.end_headers()
                self.wfile.write(cuerpo)
                return
            if ruta.startswith(("/archivo/", "/descargar/")):
                # Vistas previas y descargas: el token viaja en la URL porque <iframe> e <img> no mandan encabezados.
                if not self._autorizado((q.get("t") or [""])[0]):
                    return self._json({"error": "No autorizado"}, 401)
                p = self._partes(ruta)
                al = almacen()
                if p[0] == "archivo" and len(p) == 3:
                    ruta_c = al.ruta_archivo(p[1], p[2], (q.get("cual") or [""])[0])
                    if (q.get("vista") or [""])[0] == "png" and ruta_c.suffix.lower() != ".xml":
                        return self._vista_png(ruta_c, (q.get("p") or ["0"])[0])
                    return self._archivo(ruta_c)
                if p[0] == "descargar" and len(p) == 2:
                    comp = al.cargar(p[1])
                    archivo = al.carpeta(p[1]) / (comp.get("excel") or "")
                    if comp.get("excel") and archivo.is_file():
                        return self._archivo(archivo, descarga=True)
                    return self._json({"error": "Todavía no se genera el Excel."}, 404)
                return self._json({"error": "No encontrado"}, 404)
            if ruta.startswith("/api/"):
                if not self._autorizado():
                    return self._json({"error": "No autorizado"}, 401)
                return self._api_get(ruta, q)
            archivo = (WEB / ruta.lstrip("/")).resolve()
            if dentro_de(archivo, WEB) and archivo.is_file():
                return self._archivo(archivo)
            return self._json({"error": "No encontrado"}, 404)
        except KeyError as e:
            return self._json({"error": e.args[0] if e.args else "No encontrado"}, 404)
        except Exception as e:  # noqa: BLE001
            print(f"{dt.datetime.now():%H:%M:%S} GET {ruta}: {e!r}", flush=True)
            return self._json({"error": "Ocurrió un error inesperado. Intenta de nuevo."}, 500)

    def _api_get(self, ruta, q):
        al = almacen()
        if ruta == "/api/estado":
            c = config()
            raiz = carpeta_trabajo()
            return self._json({"version": nucleo.VERSION, "ocr": estado_ocr(), "carpeta": str(raiz),
                               "carpeta_manual": bool(c.get("carpeta")), "rfc_empresa": c.get("rfc_empresa", ""),
                               "usuario": c.get("usuario", ""), "conceptos": nucleo.CONCEPTOS, "tasas": nucleo.TASAS,
                               "descripcion_concepto": nucleo.DESCRIPCION_CONCEPTO, "descripcion_tasa": nucleo.DESCRIPCION_TASA})
        if ruta == "/api/comprobaciones":
            lista = al.listar()
            return self._json({"comprobaciones": lista, "colaboradores": sorted({x["colaborador"] for x in lista if x["colaborador"]}),
                               "destinos": sorted({x["destino"] for x in lista if x["destino"]})})
        if ruta == "/api/trabajo":
            t = T.ver((q.get("id") or [""])[0])
            return self._json(t) if t else self._json({"error": "No encontrado"}, 404)
        p = self._partes(ruta)
        if len(p) == 3 and p[1] == "c":
            return self._json(nucleo.para_cliente(al.cargar(p[2]), al.rfc_empresa))
        return self._json({"error": "No encontrado"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        ruta, q = u.path, parse_qs(u.query)
        if not self._autorizado():
            return self._json({"error": "No autorizado"}, 401)
        try:
            p = self._partes(ruta)
            if len(p) >= 4 and p[:2] == ["api", "c"] and p[3] == "subir":
                return self._subir(p[2], (q.get("nombre") or [""])[0])
            return self._api_post(ruta, p, self._cuerpo())
        except (ValueError, KeyError) as e:
            return self._json({"error": e.args[0] if e.args else "Dato no válido."}, 400)
        except PermissionError:
            return self._json({"error": "Un archivo está abierto en otro programa. Ciérralo e intenta de nuevo."}, 409)
        except Exception as e:  # noqa: BLE001
            print(f"{dt.datetime.now():%H:%M:%S} POST {ruta}: {e!r}", flush=True)
            return self._json({"error": "Ocurrió un error inesperado. Intenta de nuevo."}, 500)

    def _api_post(self, ruta, p, d):
        al = almacen()
        if ruta == "/api/comprobaciones":
            cid = al.crear(d)
            return self._json(nucleo.para_cliente(al.cargar(cid), al.rfc_empresa))
        if ruta == "/api/config":
            return self._guardar_config(d)
        if ruta == "/api/elegir-carpeta":
            return self._json({"ruta": elegir_carpeta(str(carpeta_trabajo()))})
        if ruta == "/api/apagar":
            if T.ocupado:
                return self._json({"error": "Hay una lectura en curso."}, 409)
            self._json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        if len(p) < 4 or p[:2] != ["api", "c"]:
            return self._json({"error": "No encontrado"}, 404)
        cid, accion = p[2], p[3]
        if accion == "datos":
            al.actualizar_viaje(cid, d)
            return self._json(nucleo.para_cliente(al.cargar(cid), al.rfc_empresa))
        if accion == "eliminar":
            al.archivar(cid)
            return self._json({"ok": True})
        if accion == "leer":
            archivos = [str(a) for a in (d.get("archivos") or []) if a]
            if not archivos:
                return self._json({"error": "No hay archivos para leer."}, 400)
            al.carpeta(cid)
            tid, msg = T.iniciar(cid, archivos)
            return self._json({"id": tid}) if tid else self._json({"error": msg}, 409)
        if accion == "comprobante" and len(p) >= 5:
            if len(p) == 6 and p[5] == "eliminar":
                al.eliminar_comprobante(cid, p[4])
            else:
                al.editar_comprobante(cid, p[4], d)
            return self._json(nucleo.para_cliente(al.cargar(cid), al.rfc_empresa))
        if accion == "excel":
            if "usuario" in d:
                self._guardar_config({"usuario": d.get("usuario")}, responder=False)
            info = generar_excel(cid)
            return self._json({**info, "comprobacion": nucleo.para_cliente(al.cargar(cid), al.rfc_empresa)})
        if accion == "abrir":
            return self._abrir(al, cid, d)
        return self._json({"error": "No encontrado"}, 404)

    # --- acciones
    def _subir(self, cid, nombre):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return self._json({"error": f"{nombre}: el archivo está vacío."}, 400)
        if n > LIMITE_SUBIDA:
            return self._json({"error": f"{nombre}: el archivo supera 20 MB."}, 413)
        contenido = self.rfile.read(n)
        guardado = almacen().recibir(cid, nombre, contenido)
        return self._json({"archivo": guardado})

    def _guardar_config(self, d, responder=True):
        c = nucleo.leer_json(CONFIG, {})
        if "carpeta" in d:
            ruta = str(d.get("carpeta") or "").strip()
            if ruta and not Path(ruta).is_absolute():
                raise ValueError("Elige una carpeta completa, por ejemplo C:\\Users\\...\\Documentos\\Viáticos MEOR.")
            c["carpeta"] = ruta
        if "rfc_empresa" in d:
            rfc = "".join(str(d.get("rfc_empresa") or "").split()).upper()
            if rfc and not (12 <= len(rfc) <= 13 and rfc.isalnum()):
                raise ValueError("El RFC de la empresa debe tener 12 caracteres (13 si es persona física).")
            c["rfc_empresa"] = rfc
        if "usuario" in d:
            c["usuario"] = " ".join(str(d.get("usuario") or "").split())[:60]
        nucleo.escribir_json(CONFIG, c)
        if responder:
            return self._api_get("/api/estado", {})
        return None

    def _abrir(self, al, cid, d):
        """Abre en Windows la carpeta del viaje, el Excel o un comprobante; nada fuera de la carpeta del viaje."""
        carpeta = al.carpeta(cid)
        comp = al.cargar(cid)
        que = d.get("que")
        if que == "carpeta":
            destino = carpeta
        elif que == "excel":
            destino = carpeta / (comp.get("excel") or "")
        elif que == "comprobante":
            destino = al.ruta_archivo(cid, str(d.get("comprobante") or ""))
        else:
            destino = carpeta / "?"
        if not destino.exists() or not dentro_de(destino, carpeta):
            return self._json({"error": "No encuentro el archivo. Vuelve a generar el Excel."}, 404)
        if que == "comprobante":
            subprocess.Popen(["explorer", "/select,", str(destino)])
        else:
            os.startfile(str(destino))
        return self._json({"ok": True})


def plataforma_abierta() -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/api/ping", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == "viaticos"
    except Exception:
        return False


def aviso_windows(texto: str) -> None:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, "Viáticos · MEOR Hub", 0x40)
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
    ap = argparse.ArgumentParser(description="Viáticos - plataforma local de MEOR Hub")
    ap.add_argument("--sin-abrir", action="store_true", help="No abrir el navegador al iniciar")
    a, extra = ap.parse_known_args()   # extra: vínculo meor-…:// cuando se abre desde MEOR Hub
    url = f"http://127.0.0.1:{PUERTO}/"
    hub = hub_del_vinculo(extra)
    abrir = url + ("?hub=" + quote(hub, safe="") if hub else "")
    if plataforma_abierta():                      # ya está corriendo: solo abre la página
        if not a.sin_abrir:
            webbrowser.open(abrir)
        return
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    except OSError:
        aviso_windows(f"El puerto {PUERTO} de este equipo lo está usando otro programa, así que Viáticos no pudo abrirse. "
                      "Cierra ese programa o reinicia el equipo e intenta de nuevo.")
        return
    srv.daemon_threads = True
    threading.Thread(target=ocr.ocr_disponible, name="ocr", daemon=True).start()   # prepara el OCR mientras carga la página
    print(f"{dt.datetime.now():%H:%M:%S} Viáticos en {url}", flush=True)
    if not a.sin_abrir:
        threading.Timer(0.6, lambda: webbrowser.open(abrir)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
