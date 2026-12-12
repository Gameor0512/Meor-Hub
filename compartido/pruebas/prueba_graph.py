# -*- coding: utf-8 -*-
"""Pruebas de graph_meor con Microsoft Graph simulado: sin red, sin credenciales y sin datos reales.

Uso:  python compartido/pruebas/prueba_graph.py
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from graph_meor import avisos, correo  # noqa: E402
from graph_meor.cliente import ClienteGraph, ErrorGraph  # noqa: E402
from graph_meor.config import ConfigGraph, ErrorConfiguracion  # noqa: E402
from graph_meor.sharepoint import SharePoint  # noqa: E402
from graph_meor.simulador import (GraphSimulado, HOST, RUTA_SITIO, pdf_minimo, png_firma,  # noqa: E402
                                  xml_minimo)
from graph_meor.tokens import TokenFijo  # noqa: E402

fallas = 0
esperas: list[float] = []


def ok(cond, texto):
    global fallas
    print(f"  {'OK  ' if cond else 'FALLA'} {texto}")
    if not cond:
        fallas += 1


def error_de(fn, *args, **kw) -> ErrorGraph | None:
    try:
        fn(*args, **kw)
    except ErrorGraph as e:
        return e
    return None


def nuevo(token="token-simulado"):
    g = GraphSimulado()
    return g, ClienteGraph(TokenFijo(token), transporte=g, dormir=esperas.append)


print("Configuración")
try:
    ConfigGraph.desde_entorno({})
    ok(False, "sin variables marca error")
except ErrorConfiguracion as e:
    ok("MEOR_TENANT_ID" in str(e) and "MEOR_CLIENT_SECRET" in str(e), f"sin variables marca error ({e})")
c = ConfigGraph.desde_entorno({"MEOR_GRAPH_SIMULADO": "1"})
ok(c.simulado, "modo simulado sin credenciales")
c = ConfigGraph.desde_entorno({"MEOR_TENANT_ID": "t", "MEOR_CLIENT_ID": "abc", "MEOR_CLIENT_SECRET": "s"})
ok(c.audiencia_api == "api://abc" and c.autoridad.endswith("/t"), "audiencia y autoridad del tenant")

print("Correo de Outlook (permiso delegado)")
g, cli = nuevo()
g.agregar_correo("me", "Factura diciembre", "facturacion@proveedor-uno.com", "2026-12-05T15:00:00Z",
                 [("FAC-100.pdf", "application/pdf", pdf_minimo("100")), ("FAC-100.xml", "text/xml", xml_minimo("PUN010101AA1", "1160.00")),
                  ("firma.png", "image/png", png_firma(), True)])
g.agregar_correo("me", "Reenvío factura", "compras@meor.com.mx", "2026-12-06T10:00:00Z",
                 [("FAC-100 copia.pdf", "application/pdf", pdf_minimo("100"))])
g.agregar_correo("me", "Recibo", "pagos@proveedor-dos.mx", "2026-12-08T09:00:00Z",
                 [("REC-7.pdf", "application/pdf", pdf_minimo("7")),
                  ("correo.msg", "message/rfc822", b"x", False, "#microsoft.graph.itemAttachment")])
g.agregar_correo("me", "Antiguo", "facturacion@proveedor-uno.com", "2026-10-01T09:00:00Z",
                 [("FAC-90.pdf", "application/pdf", pdf_minimo("90"))])
g.agregar_correo("me", "Sin adjuntos", "facturacion@proveedor-uno.com", "2026-12-07T09:00:00Z", [])
lista = list(correo.correos_con_adjuntos(cli, dt.date(2026, 12, 1), dt.date(2026, 12, 31)))
ok([m["subject"] for m in lista] == ["Recibo", "Reenvío factura", "Factura diciembre"],
   "filtra periodo y adjuntos, del más reciente al más antiguo, recorriendo páginas")
ok(any("$skip=2" in u for _, u in g.solicitudes), "siguió @odata.nextLink a la segunda página")
lista = list(correo.correos_con_adjuntos(cli, dt.date(2026, 12, 1), remitentes=["@proveedor-uno.com", "pagos@proveedor-dos.mx"]))
ok({m["subject"] for m in lista} == {"Factura diciembre", "Recibo"}, "filtra por dominio y por dirección")
descargados = correo.descargar(cli, dt.date(2026, 12, 1), dt.date(2026, 12, 31))
nombres = sorted(a.nombre for c_ in descargados for a in c_.adjuntos)
ok(len(nombres) == 3 and "FAC-100.xml" in nombres and "REC-7.pdf" in nombres
   and sum(n.startswith("FAC-100") and n.endswith(".pdf") for n in nombres) == 1,
   f"omite firma, correo adjunto y el PDF repetido (conserva el más reciente): {nombres}")
xml = next(a for c_ in descargados for a in c_.adjuntos if a.nombre.endswith(".xml"))
ok(b"PUN010101AA1" in xml.contenido and len(xml.huella) == 64, "descarga el contenido exacto con su huella")
g.agregar_correo("compras@meor.com.mx", "Factura buzón compartido", "facturacion@proveedor-uno.com",
                 "2026-12-09T09:00:00Z", [("FAC-200.pdf", "application/pdf", pdf_minimo("200"))])
ok(len(correo.descargar(cli, dt.date(2026, 12, 1), buzon="compras@meor.com.mx")) == 1, "lee un buzón compartido asignado")
e = error_de(lambda: list(correo.correos_con_adjuntos(cli, dt.date(2026, 12, 1), buzon="direccion@meor.com.mx")))
ok(e is not None and e.estado == 403 and "Sistemas" in str(e), "un buzón no asignado responde 403 con mensaje claro")

print("Límites y sesión")
g, cli = nuevo()
g.agregar_correo("me", "Uno", "a@b.com", "2026-12-05T15:00:00Z", [("a.pdf", "application/pdf", pdf_minimo("a"))])
ruta = cli.base + "/me/messages?$select=id"
g.limitar_una_vez.add("/me/messages?$select=id")
esperas.clear()
ok(cli.obtener("/me/messages?$select=id")["value"][0]["subject"] == "Uno" and esperas == [1.0],
   "429: espera lo que indica Retry-After y reintenta")
g, cli = nuevo("token-vencido")
e = error_de(cli.obtener, "/me/messages")
ok(e is not None and e.estado == 401 and "iniciar sesión" in str(e) and "token" not in str(e).lower(),
   "token vencido: pide iniciar sesión sin mostrar el token")

print("SharePoint (Sites.Selected)")
g, cli = nuevo()
g.agregar_archivo("Agua/Control Agua San Lorenzo 2026.xlsx", b"version-1")
g.agregar_archivo("Agua/Fotos/leeme.txt", b"x")
sp = SharePoint(cli, f"{HOST}:{RUTA_SITIO}")
ok(sp.sitio_id.startswith(HOST + ","), "resuelve el sitio autorizado")
ok({x["nombre"] for x in sp.listar("Agua")} == {"Control Agua San Lorenzo 2026.xlsx", "Fotos"}, "lista la carpeta")
a = sp.abrir("Agua/Control Agua San Lorenzo 2026.xlsx")
ok(a.contenido == b"version-1" and a.etag, "abre el Excel con su versión (eTag)")
ok(not any("descarga.simulada" in u and "Authorization" in u for _, u in g.solicitudes),
   "la descarga no envía el token a la URL temporal")
a2 = sp.guardar(a, b"version-2")
ok(g.archivos["Agua/Control Agua San Lorenzo 2026.xlsx"]["contenido"] == b"version-2" and a2.etag != a.etag,
   "guarda solo si nadie lo cambió y devuelve la versión nueva")
e = error_de(sp.guardar, a, b"version-vieja")
ok(e is not None and e.estado == 412 and g.archivos["Agua/Control Agua San Lorenzo 2026.xlsx"]["contenido"] == b"version-2",
   "412: no pisa el cambio de otra persona")
g.bloqueados.add("Agua/Control Agua San Lorenzo 2026.xlsx")
e = error_de(sp.guardar, a2, b"version-3")
ok(e is not None and e.estado == 423 and "bloqueado" in str(e), "423: archivo bloqueado, no modifica nada")
g.bloqueados.clear()
e = error_de(sp.crear, "Agua/Control Agua San Lorenzo 2026.xlsx", b"nuevo")
ok(e is not None and e.estado == 409, "crear nunca sobrescribe un archivo existente")
ok(sp.crear("Agua/Control Agua Parque Norte 2027.xlsx", b"nuevo").etag, "crea un archivo nuevo")
e = error_de(lambda: SharePoint(cli, f"{HOST}:/sites/Finanzas").sitio_id)
ok(e is not None and e.estado == 403, "un sitio no autorizado responde 403")

print("Avisos de Power Meor (Mail.Send limitado a un buzón)")
g, cli = nuevo()
avisos.enviar(cli, "powermeor@meor.com.mx", ["ana@meor.com.mx"], "Presentación lista", "<p>Ya puedes revisarla.</p>")
ok(len(g.enviados) == 1 and g.enviados[0]["message"]["toRecipients"][0]["emailAddress"]["address"] == "ana@meor.com.mx",
   "envía desde el buzón autorizado")
e = error_de(avisos.enviar, cli, "direccion@meor.com.mx", ["ana@meor.com.mx"], "x", "y")
ok(e is not None and e.estado == 403, "otro remitente responde 403 (RBAC de Exchange)")
e = error_de(avisos.enviar, cli, "powermeor@meor.com.mx", ["no-es-correo"], "x", "y")
ok(e is not None and e.estado == 400 and len(g.enviados) == 1, "valida destinatarios antes de llamar a Graph")

print("Flujo completo: Excel de agua en SharePoint editado con la plataforma")
try:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plataforma-agua"))
    import tempfile

    import excel_agua
    import plantilla_agua

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        origen = plantilla_agua.crear(tmp / "Control Agua Parque Norte 2027.xlsx", "Parque Norte", 2027,
                                      plantilla_agua.validar("Parque Norte", 2027, [{"clave": "A1", "cierre": 1000},
                                                                                    {"clave": "B2", "cierre": 500}]))
        g, cli = nuevo()
        g.agregar_archivo("Agua/Control Agua Parque Norte 2027.xlsx", origen.read_bytes())
        sp = SharePoint(cli, f"{HOST}:{RUTA_SITIO}")
        arch = sp.abrir("Agua/Control Agua Parque Norte 2027.xlsx")
        copia = tmp / "copia.xlsx"
        copia.write_bytes(arch.contenido)
        datos = excel_agua.leer(copia)
        rev = excel_agua.revisar(datos, "Ene-Feb", {"A1": 1080, "B2": 540})
        excel_agua.escribir(copia, "Ene-Feb", {"A1": 1080, "B2": 540}, tmp / "respaldos")
        sp.guardar(arch, copia.read_bytes())
        final = tmp / "final.xlsx"
        final.write_bytes(g.archivos["Agua/Control Agua Parque Norte 2027.xlsx"]["contenido"])
        ok(not rev["errores"] and excel_agua.leer(final)["bimestres"]["Ene-Feb"]["lecturas"] == {"A1": 1080, "B2": 540},
           "descarga, valida, escribe y sube el Excel; las lecturas quedan en SharePoint")
except ImportError as error:
    print(f"  (se omite: {error})")

print()
print("Resultado: todo bien" if not fallas else f"Resultado: {fallas} falla(s)")
sys.exit(1 if fallas else 0)
