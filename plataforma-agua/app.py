# -*- coding: utf-8 -*-
"""
Lecturas de agua - plataforma local de MEOR Hub, para cualquier proyecto (San Lorenzo y los que se agreguen).

Sirve la interfaz en http://127.0.0.1:8769 (solo en este equipo). Cada proyecto tiene su Excel de control (el de
San Lorenzo o uno nuevo generado con plantilla_agua.py). La persona sube las fotos del cierre del bimestre, escribe
la lectura de cada medidor viéndola, la plataforma la valida con las mismas reglas del Excel y la escribe en su
hoja Captura, con respaldo. Las fotos quedan como evidencia.
Sin IA, nada sale del equipo. Opcional: «Leer con IA» envía las fotos a la API de Claude y propone cada lectura
(lector_ia.py); la persona la compara con la foto y la validación contra el Excel es la misma.

Uso:  Abrir Lecturas de agua.pyw        (acceso directo del escritorio)
      python app.py [--sin-abrir]
"""
from __future__ import annotations

import argparse
import base64
import binascii
import datetime as dt
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

AQUI = Path(__file__).resolve().parent
WEB = AQUI / "web"
PUERTO = 8769
VERSION = "1.0.0"
CONFIG = AQUI / "config.json"   # proyectos de este equipo (Excel y carpeta de fotos) y modelo de IA; no va al repositorio
DATOS_LOCALES = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MeorHub" / "Agua"
RESPALDOS = DATOS_LOCALES / "respaldos"
LIMITE_CUERPO = 120 * 1024 * 1024      # 8 fotos de teléfono en base64
LIMITE_FOTO = 25 * 1024 * 1024

if sys.stdout is None or sys.stderr is None:   # con pythonw no hay consola: el registro va a un archivo
    _log = open(AQUI / "plataforma.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
sys.path.insert(0, str(AQUI))

import etiqueta     # noqa: E402
import excel_agua   # noqa: E402
import lector_ia    # noqa: E402
import plantilla_agua  # noqa: E402

TOKEN = secrets.token_urlsafe(24)
TIPOS = {".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".png": "image/png", ".ico": "image/x-icon"}
_candado_excel = threading.Lock()


# ---------------------------------------------------------------- configuración y proyectos
def config() -> dict:
    """{"proyectos": [{id, nombre, excel, fotos}], "activo": id, "modelo_ia": id}. Convierte el formato anterior
    (un solo Excel) en un proyecto."""
    c = {}
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if "proyectos" not in c:
        proyectos = []
        if c.get("excel"):
            nombre = excel_agua._proyecto([], Path(c["excel"]))
            proyectos.append({"id": _id_de(nombre, []), "nombre": nombre, "excel": c["excel"], "fotos": c.get("fotos", "")})
        c = {"proyectos": proyectos, "activo": proyectos[0]["id"] if proyectos else "", "modelo_ia": c.get("modelo_ia", "")}
    c.setdefault("modelo_ia", "")
    if c["proyectos"] and not any(p["id"] == c.get("activo") for p in c["proyectos"]):
        c["activo"] = c["proyectos"][0]["id"]
    return c


def guardar_config(c: dict) -> None:
    CONFIG.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")


def _id_de(nombre: str, proyectos: list) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", excel_agua._norm(nombre)).strip("-") or "proyecto"
    ident, n = base, 2
    while any(p["id"] == ident for p in proyectos):
        ident, n = f"{base}-{n}", n + 1
    return ident


def activo(c: dict) -> dict | None:
    return next((p for p in c["proyectos"] if p["id"] == c.get("activo")), None)


def carpeta_fotos(p: dict | None) -> Path | None:
    if not p:
        return None
    if p.get("fotos"):
        return Path(p["fotos"])
    if p.get("excel"):
        return Path(p["excel"]).parent / "Fotos de lecturas"
    return None


_cache_datos: dict = {}


def datos_de(p: dict) -> dict:
    """excel_agua.leer con caché por fecha de modificación (las fotos se identifican una por una)."""
    ruta = Path(p["excel"])
    try:
        marca = ruta.stat().st_mtime_ns
    except OSError:
        marca = None
    clave = (str(ruta), marca)
    if clave not in _cache_datos:
        _cache_datos.clear()
        _cache_datos[clave] = excel_agua.leer(ruta)
    return _cache_datos[clave]


def estado() -> dict:
    c = config()
    p = activo(c)
    salida = {"version": VERSION, "ocr_etiquetas": etiqueta.disponible(), "bimestres": excel_agua.BIMESTRES,
              "ia": {**lector_ia.estado(), "modelo": lector_ia.modelo_valido(c.get("modelo_ia"))},
              "modelos": lector_ia.catalogo(),
              "proyectos": [{"id": x["id"], "nombre": x["nombre"], "excel": x["excel"]} for x in c["proyectos"]],
              "activo": c.get("activo", ""), "excel": p["excel"] if p else "", "fotos": str(carpeta_fotos(p) or ""),
              "proyecto": p["nombre"] if p else ""}
    if not p:
        salida["aviso"] = "Agrega un proyecto: elige su Excel de control de agua o crea uno nuevo."
        return salida
    try:
        datos = datos_de(p)
    except excel_agua.ErrorExcel as error:
        salida["error"] = str(error)
        return salida
    salida.update(anio=datos["anio"], umbral=datos["umbral"], minimo_m3=datos["minimo_m3"],
                  medidores=datos["medidores"], resumen=excel_agua.resumen_bimestres(datos),
                  lecturas={b: datos["bimestres"][b]["lecturas"] for b in excel_agua.BIMESTRES})
    return salida


def lecturas_de(d: dict, claves: list[str]) -> dict:
    """Lecturas enviadas por la página: número entero de m³ o vacío."""
    salida = {}
    for clave in claves:
        v = (d.get("lecturas") or {}).get(clave)
        if v in (None, ""):
            salida[clave] = None
            continue
        try:
            n = float(str(v).replace(",", "").strip())
        except ValueError:
            raise excel_agua.ErrorExcel(f"La lectura de {clave} no es un número.") from None
        if not n.is_integer():
            raise excel_agua.ErrorExcel(f"La lectura de {clave} debe ser en m³ completos, sin decimales.")
        salida[clave] = int(n)
    return salida


def accion_proyecto(d: dict) -> dict:
    """Activar, agregar (Excel existente), crear (Excel nuevo), renombrar o quitar de la lista (nunca borra archivos)."""
    c = config()
    accion = d.get("accion")
    if accion == "activar":
        if not any(p["id"] == d.get("id") for p in c["proyectos"]):
            raise excel_agua.ErrorExcel("Ese proyecto ya no está en la lista.")
        c["activo"] = d["id"]
    elif accion == "agregar":
        elegido = elegir("excel", str(Path.home()))
        if not elegido:
            return estado()
        if any(Path(p["excel"]) == Path(elegido) for p in c["proyectos"]):
            c["activo"] = next(p["id"] for p in c["proyectos"] if Path(p["excel"]) == Path(elegido))
        else:
            datos = excel_agua.leer(Path(elegido))       # valida antes de agregar
            ident = _id_de(datos["proyecto"], c["proyectos"])
            c["proyectos"].append({"id": ident, "nombre": datos["proyecto"], "excel": elegido, "fotos": ""})
            c["activo"] = ident
    elif accion == "crear":
        nombre = str(d.get("nombre") or "").strip()
        medidores = plantilla_agua.validar(nombre, d.get("anio"), d.get("medidores") or [])
        anio = int(str(d.get("anio")).strip())
        carpeta = elegir("carpeta", str(Path.home() / "Documents"))
        if not carpeta:
            return {**estado(), "cancelado": True}
        limpio = re.sub(r'[<>:"/\\|?*]+', " ", nombre).strip()
        ruta = plantilla_agua.crear(Path(carpeta) / f"Control Agua {limpio} {anio}.xlsx", nombre, anio, medidores,
                                    float(d.get("umbral") or 0.3), float(d.get("minimo") or 15))
        ident = _id_de(nombre, c["proyectos"])
        c["proyectos"].append({"id": ident, "nombre": nombre, "excel": str(ruta), "fotos": ""})
        c["activo"] = ident
    elif accion == "renombrar":
        p = next((p for p in c["proyectos"] if p["id"] == d.get("id")), None)
        nombre = str(d.get("nombre") or "").strip()
        if not p or not nombre:
            raise excel_agua.ErrorExcel("Escribe el nuevo nombre del proyecto.")
        p["nombre"] = nombre[:80]
    elif accion == "quitar":
        c["proyectos"] = [p for p in c["proyectos"] if p["id"] != d.get("id")]
        if c.get("activo") == d.get("id"):
            c["activo"] = c["proyectos"][0]["id"] if c["proyectos"] else ""
    else:
        raise excel_agua.ErrorExcel("Acción no válida.")
    guardar_config(c)
    return estado()


def elegir(tipo: str, inicial: str) -> str:
    """Diálogo de Windows en un proceso aparte (tkinter no debe correr en el hilo del servidor)."""
    if tipo == "excel":
        codigo = ("import tkinter as t,tkinter.filedialog as f,sys;r=t.Tk();r.withdraw();r.attributes('-topmost',1);"
                  "print(f.askopenfilename(initialdir=sys.argv[1],title='Elige el Excel de control de agua del proyecto',"
                  "filetypes=[('Excel','*.xlsx')]) or '')")
    else:
        titulo = ("Elige la carpeta donde se guardará el Excel del proyecto" if tipo == "carpeta"
                  else "Elige la carpeta donde se guardan las fotos")
        codigo = ("import tkinter as t,tkinter.filedialog as f,sys;r=t.Tk();r.withdraw();r.attributes('-topmost',1);"
                  f"print(f.askdirectory(initialdir=sys.argv[1],title='{titulo}') or '')")
    exe = sys.executable.replace("pythonw.exe", "python.exe")
    try:
        r = subprocess.run([exe, "-c", codigo, inicial or str(Path.home())], capture_output=True, text=True,
                           timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def guardar(d: dict) -> tuple[dict, int]:
    c = config()
    p = activo(c)
    if not p:
        return {"error": "Primero agrega un proyecto."}, 400
    if d.get("proyecto") and d["proyecto"] != p["id"]:
        return {"error": "Cambió el proyecto activo en otra ventana. Recarga la página."}, 409
    bimestre = d.get("bimestre")
    fotos = d.get("fotos") or []
    with _candado_excel:
        datos = excel_agua.leer(Path(p["excel"]))
        lecturas = lecturas_de(d, datos["claves"])
        for f in fotos:
            if f.get("clave") not in datos["claves"]:
                return {"error": "Hay una foto sin medidor asignado."}, 400
        rev = excel_agua.revisar(datos, bimestre, lecturas)
        if rev["errores"]:
            return {"error": "Corrige antes de guardar.", "revision": rev}, 400
        if rev["avisos"] and not d.get("confirmar"):
            return {"confirmar": True, "revision": rev}, 409
        resultado = excel_agua.escribir(Path(p["excel"]), bimestre, lecturas, RESPALDOS)
    guardadas = []
    destino = carpeta_fotos(p)
    nombres = {m["clave"]: m["nombre"] for m in datos["medidores"]}
    for f in fotos:
        try:
            contenido = base64.b64decode(f.get("datos") or "", validate=True)
        except (binascii.Error, ValueError):
            continue
        if not contenido or len(contenido) > LIMITE_FOTO:
            continue
        ruta = excel_agua.guardar_foto(destino, datos["anio"], bimestre, f["clave"], nombres[f["clave"]],
                                       contenido, Path(f.get("nombre") or "foto.jpg").suffix)
        guardadas.append(str(ruta))
    de_ia = sorted(k for k in (d.get("origen_ia") or {}) if k in datos["claves"])
    registrar(p["nombre"], bimestre, lecturas, resultado, guardadas, de_ia)
    return {"ok": True, "respaldo": resultado["respaldo"], "celdas": resultado["celdas"], "fotos": guardadas,
            "carpeta_fotos": str(destino)}, 200


def registrar(proyecto, bimestre, lecturas, resultado, fotos, de_ia=()) -> None:
    """Bitácora local de cada guardado (quién, cuándo, qué celdas), para auditoría."""
    DATOS_LOCALES.mkdir(parents=True, exist_ok=True)
    linea = {"fecha": dt.datetime.now().isoformat(timespec="seconds"), "usuario": os.environ.get("USERNAME", ""),
             "proyecto": proyecto, "bimestre": bimestre, "lecturas": lecturas, "celdas": resultado["celdas"],
             "respaldo": resultado["respaldo"], "fotos": fotos, "propuestas_por_ia": list(de_ia)}
    with open(DATOS_LOCALES / "bitacora.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(linea, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- servidor
class Manejador(BaseHTTPRequestHandler):
    server_version = "LecturasAguaMeor"

    def log_message(self, fmt, *args):
        pass

    def _host_valido(self) -> bool:
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def _autorizado(self) -> bool:
        return self._host_valido() and secrets.compare_digest(self.headers.get("X-Token") or "", TOKEN)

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

    def _bytes(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > LIMITE_CUERPO:
            return b""
        return self.rfile.read(n)

    def do_OPTIONS(self):
        self.send_response(204)
        if urlparse(self.path).path == "/api/ping":
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def do_GET(self):
        ruta = urlparse(self.path).path
        if ruta == "/api/ping":
            return self._json({"ok": True, "app": "agua", "version": VERSION}, cors=True)
        if not self._host_valido():
            return self._json({"error": "Host no permitido"}, 403)
        if ruta in ("/", "/index.html"):
            cuerpo = (WEB / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[".html"])
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return self.wfile.write(cuerpo)
        archivo = (WEB / ruta.lstrip("/")).resolve()
        if archivo.parent == WEB.resolve() and archivo.is_file() and archivo.suffix in TIPOS:
            datos = archivo.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[archivo.suffix])
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            return self.wfile.write(datos)
        if ruta in ("/api/estado", "/api/consumo-ia", "/api/costo-oficial"):
            if not self._autorizado():
                return self._json({"error": "No autorizado"}, 401)
            if ruta == "/api/estado":
                return self._json(estado())
            if ruta == "/api/consumo-ia":
                return self._json({"local": lector_ia.consumo_local(), "modelos": lector_ia.catalogo(),
                                   "modelo": lector_ia.modelo_valido(config().get("modelo_ia")), "ia": lector_ia.estado()})
            try:
                return self._json(lector_ia.costo_oficial(30))
            except lector_ia.ErrorIA as error:
                return self._json({"configurada": True, "error": str(error)})
        self._json({"error": "No encontrado"}, 404)

    def do_POST(self):
        ruta = urlparse(self.path).path
        if not self._autorizado():
            return self._json({"error": "No autorizado"}, 401)
        crudo = self._bytes()
        try:
            if ruta == "/api/etiqueta":
                if not crudo or len(crudo) > LIMITE_FOTO:
                    return self._json({"clave": None, "ocr": etiqueta.disponible()})
                p = activo(config())
                medidores = datos_de(p)["medidores"] if p else None
                return self._json(etiqueta.identificar(crudo, medidores))
            if ruta == "/api/leer-ia":
                clave = (parse_qs(urlparse(self.path).query).get("clave") or [""])[0]
                if not crudo or len(crudo) > LIMITE_FOTO:
                    return self._json({"error": "La foto está vacía o pesa más de 25 MB."}, 400)
                c = config()
                p = activo(c)
                claves = datos_de(p)["claves"] if p else []
                return self._json(lector_ia.leer(crudo, clave if clave in claves else "", c.get("modelo_ia"),
                                                 p["nombre"] if p else ""))
            d = json.loads(crudo.decode("utf-8")) if crudo else {}
            if ruta == "/api/revisar":
                p = activo(config())
                if not p:
                    return self._json({"error": "Primero agrega un proyecto."}, 400)
                datos = datos_de(p)
                return self._json(excel_agua.revisar(datos, d.get("bimestre"), lecturas_de(d, datos["claves"])))
            if ruta == "/api/proyecto":
                return self._json(accion_proyecto(d))
            if ruta == "/api/modelo-ia":
                c = config()
                if d.get("modelo") not in lector_ia.MODELOS:
                    return self._json({"error": "Modelo no disponible."}, 400)
                c["modelo_ia"] = d["modelo"]
                guardar_config(c)
                return self._json({"modelo": c["modelo_ia"]})
            if ruta == "/api/clave-admin":
                if d.get("quitar"):
                    lector_ia.quitar_clave(lector_ia.USUARIO_ADMIN)
                else:
                    lector_ia.guardar_clave_admin(str(d.get("clave") or ""))
                return self._json(lector_ia.estado())
            if ruta == "/api/guardar":
                respuesta, codigo = guardar(d)
                return self._json(respuesta, codigo)
            if ruta == "/api/elegir":
                c = config()
                p = activo(c)
                if not p:
                    return self._json(accion_proyecto({"accion": "agregar"}))
                tipo = "excel" if d.get("tipo") == "excel" else "fotos"
                actual = p.get("excel") if tipo == "excel" else str(carpeta_fotos(p) or "")
                elegido = elegir(tipo, str(Path(actual).parent if actual and tipo == "excel" else actual))
                if elegido:
                    if tipo == "excel":
                        excel_agua.leer(Path(elegido))   # valida que sea el libro correcto antes de guardarlo
                    p[tipo] = elegido
                    guardar_config(c)
                return self._json(estado())
            if ruta == "/api/clave-ia":
                if d.get("quitar"):
                    lector_ia.quitar_clave()
                else:
                    lector_ia.guardar_clave(str(d.get("clave") or ""))
                return self._json(lector_ia.estado())
            if ruta == "/api/abrir":
                p = activo(config())
                objetivo = (p or {}).get("excel") if d.get("que") == "excel" else str(carpeta_fotos(p) or "")
                if objetivo and Path(objetivo).exists():
                    os.startfile(objetivo)  # noqa: S606 - abre el Excel o la carpeta en este equipo
                    return self._json({"ok": True})
                return self._json({"error": "Todavía no existe."}, 404)
        except (excel_agua.ErrorExcel, lector_ia.ErrorIA, plantilla_agua.ErrorPlantilla) as error:
            return self._json({"error": str(error)}, 400)
        except (ValueError, KeyError) as error:
            return self._json({"error": f"Solicitud no válida ({type(error).__name__})."}, 400)
        except Exception as error:  # noqa: BLE001
            print(f"{dt.datetime.now():%H:%M:%S} Error en {ruta}: {error!r}", flush=True)
            return self._json({"error": "Ocurrió un error inesperado. Revisa plataforma.log."}, 500)
        self._json({"error": "No encontrado"}, 404)


def plataforma_abierta() -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/api/ping", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == "agua"
    except Exception:  # noqa: BLE001
        return False


def aviso_windows(texto: str) -> None:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, "Lecturas de agua · MEOR Hub", 0x40)
    except Exception:  # noqa: BLE001
        print(texto, flush=True)


def hub_del_vinculo(args) -> str:
    """De «meor-agua://abrir?hub=https://…» toma solo el origen de MEOR Hub, para el enlace de regreso."""
    import re
    from urllib.parse import parse_qs, urlsplit
    for arg in args:
        if arg.lower().startswith("meor-"):
            hub = parse_qs(urlsplit(arg).query).get("hub", [""])[0]
            if re.fullmatch(r"https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?/?", hub):
                return hub
    return ""


def main():
    ap = argparse.ArgumentParser(description="Lecturas de agua - plataforma local de MEOR Hub")
    ap.add_argument("--sin-abrir", action="store_true", help="No abrir el navegador al iniciar")
    a, extra = ap.parse_known_args()
    url = f"http://127.0.0.1:{PUERTO}/"
    hub = hub_del_vinculo(extra)
    abrir = url + ("?hub=" + quote(hub, safe="") if hub else "")
    if plataforma_abierta():
        if not a.sin_abrir:
            webbrowser.open(abrir)
        return
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    except OSError:
        aviso_windows(f"El puerto {PUERTO} de este equipo lo está usando otro programa, así que Lecturas de agua "
                      "no pudo abrirse. Cierra ese programa o reinicia el equipo e intenta de nuevo.")
        return
    srv.daemon_threads = True
    threading.Thread(target=etiqueta.disponible, name="ocr", daemon=True).start()
    print(f"{dt.datetime.now():%H:%M:%S} Lecturas de agua en {url}", flush=True)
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
