# -*- coding: utf-8 -*-
"""MEOR Hub desde una copia del repositorio: sirve el portal en http://127.0.0.1:8760/
y lo abre en el navegador. Lo abre «Abrir MEOR Hub.bat»; se apaga al cerrar esa ventana.

Se comporta como el sitio en Vercel: aplica los redireccionamientos de vercel.json
(por ejemplo /agua) y no sirve lo que .vercelignore deja fuera del sitio.

Uso:  py hub_local.py [--sin-abrir] [--puerto N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import urllib.request
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

RAIZ = Path(__file__).resolve().parent
PUERTO = 8760
MARCA = "X-Meor-Hub"


def leer_redirecciones() -> list[tuple[re.Pattern[str], str]]:
    """Reglas «redirects» de vercel.json; admite rutas exactas y el comodín (.*)."""
    try:
        datos = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    reglas = []
    for regla in datos.get("redirects", []):
        patron = re.escape(regla["source"]).replace(re.escape("(.*)"), "(.*)")
        reglas.append((re.compile(f"^{patron}$"), regla["destination"]))
    return reglas


def leer_excluidos() -> set[str]:
    """Nombres de primer nivel que .vercelignore deja fuera del sitio."""
    try:
        lineas = (RAIZ / ".vercelignore").read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {l.strip().strip("/").lower() for l in lineas if l.strip() and not l.lstrip().startswith("#")}


class Manejador(SimpleHTTPRequestHandler):
    reglas = leer_redirecciones()
    excluidos = leer_excluidos()
    error_content_type = "text/html;charset=utf-8"
    error_message_format = ('<!doctype html><meta charset="utf-8"><title>MEOR Hub</title>'
                            '<p style="font-family:Lato,Arial,sans-serif;margin:40px">'
                            '%(code)d · Esta página no existe en MEOR Hub. <a href="/">Ir al inicio</a></p>')

    def end_headers(self) -> None:
        self.send_header(MARCA, "1")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _atender_aparte(self) -> bool:
        """Redirige o niega la ruta como lo haría Vercel. Devuelve True si ya respondió."""
        ruta = unquote(urlsplit(self.path).path)
        for patron, destino in self.reglas:
            coincide = patron.match(ruta)
            if coincide:
                if coincide.groups():
                    destino = destino.replace("$1", coincide.group(1))
                self.send_response(307)
                self.send_header("Location", destino)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return True
        primero = ruta.lstrip("/").split("/", 1)[0].lower()
        if primero.startswith((".", "__")) or primero in self.excluidos or primero == "vercel.json":
            self.send_error(404)
            return True
        return False

    def do_GET(self) -> None:
        if not self._atender_aparte():
            super().do_GET()

    def do_HEAD(self) -> None:
        if not self._atender_aparte():
            super().do_HEAD()

    def log_message(self, *args) -> None:  # consola limpia: solo el aviso de inicio
        pass


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False  # en Windows, reusar permitiría abrir dos servidores en el mismo puerto
    daemon_threads = True


def ya_abierto(url: str) -> bool:
    abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with abridor.open(url, timeout=2) as r:
            return r.headers.get(MARCA) == "1"
    except OSError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Abre MEOR Hub desde esta carpeta")
    ap.add_argument("--puerto", type=int, default=PUERTO)
    ap.add_argument("--sin-abrir", action="store_true", help="No abrir el navegador")
    a = ap.parse_args()
    url = f"http://127.0.0.1:{a.puerto}/"
    if ya_abierto(url):
        if not a.sin_abrir:
            webbrowser.open(url)
        print(f" MEOR Hub ya estaba abierto en {url}")
        return 0
    try:
        servidor = Servidor(("127.0.0.1", a.puerto), partial(Manejador, directory=str(RAIZ)))
    except OSError:
        print(f" El puerto {a.puerto} lo está usando otro programa. Ciérralo y vuelve a abrir MEOR Hub.")
        return 1
    print(f"\n MEOR Hub está abierto en {url}\n Para cerrarlo, cierra esta ventana.\n", flush=True)
    if not a.sin_abrir:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
