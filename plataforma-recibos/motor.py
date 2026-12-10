# -*- coding: utf-8 -*-
"""
MOTOR de la plataforma Recibos de servicios (MEOR Hub). Es el script meor_recibos v21 con la misma logica de
descarga, nombres y carpetas; la plataforma (app.py) lo llama con ejecutar() y recibe el avance por EMISOR.
Tambien se puede seguir usando desde PowerShell igual que el script (ver Uso).

Meor - Descarga mensual de recibos de servicios y archivo en carpetas sincronizadas de SharePoint.
Requisitos (una sola vez, en PowerShell):
    py -m pip install playwright
    py -m playwright install chromium
    py -m pip install pypdf          # (nuevo v20) para leer los recibos de El Valle y renombrarlos
Uso:
    py meor_recibos.py              # corrida normal (navegador visible, para ver CAPTCHAs/2FA)
    py meor_recibos.py --headless   # sin ventana
    py meor_recibos.py --solo CFE   # un portal: CFE, CESPM, JMAS, SADM, TELMEX
    py meor_recibos.py --solo VALLE # solo un inmueble de CFE: VALLE, HPI, JDDP, SL, MEXICALI, HPA
    py meor_recibos.py --solo VALLE --sin-portal   # solo ordena (copia) lo que ya esta en las carpetas viejas (sin entrar a CFE)
    py meor_recibos.py --solo CFE --base "C:\\...\\01. - Inmuebles"   # raiz alterna (normalmente se detecta sola)
    py meor_recibos.py --solo CFE --diag   # guarda capturas/HTML en diagnostico_CFE para calibrar
Credenciales: archivo credenciales.json junto al script (no lo compartas ni lo subas a SharePoint).

NUEVO v21 - MISMO ARBOL QUE MEXICALI PARA TODOS LOS INMUEBLES:
  <Inmueble>\\<Administración>\\04. - Recuperaciones\\01. - C.F.E\\<anio>\\CFE_AAAA_Mes.pdf / .xml   (LUZ)
  <Inmueble>\\<Administración>\\04. - Recuperaciones\\02. - <organismo>\\<anio>\\AGUA_..._AAAA_Mes.pdf (AGUA)
  Luz y agua NUNCA comparten carpeta. Las carpetas que no existan se crean solas (OneDrive las sube).
  El mes del nombre es el mes en que TERMINA el "PERIODO FACTURADO" (igual que Mexicali).
  * Nuevos en CFE: HPI INDEPENDENCIA (596230901571) y JDDP (151190400652).
  * San Lorenzo: Nave 2 (564140304060, posiblemente dado de baja), Cárcamo (564060301302) y Oficina (564031201404).
    Si un servicio no aparece en la cuenta de CFE se reporta y se sigue con los demas.
  * Agua Apodaca (SADM) -> 04. - Recuperaciones\\02. - SADM; Agua Victoria (JMAS) -> 10. Administración\\04. - Recuperaciones\\02. - JMAS.
  * JMAS: el PDF salia vacio (solo "Dentro try ..."); ahora se imprime con estilo de pantalla y se valida.
  * Flujo nuevo: el arbol nuevo se llena SOLO con lo que se descarga del portal (PDF + XML, desde ene-2024),
    nombrado CFE_AAAA_Mes. Las carpetas viejas (El Valle 3.Luz, HPI 07. CFE, San Lorenzo 3. Luz) no se tocan.

LATIDO. Cada corrida escribe Latido_AAAA-MM-DD.json en '00. Reportes Automatizacion'
(estado: iniciado / ok / con_alertas / error_fatal), aunque el script falle. Si la carpeta de
SharePoint no esta sincronizada, el latido se guarda junto al script y lo avisa.
"""
import json, re, time, shutil, unicodedata, argparse, socket, traceback, threading, datetime as dt
from urllib.parse import urljoin
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

def _detectar_base():
    """Raiz '01. - Inmuebles' sincronizada en este equipo (Gerardo, Ana u otro usuario)."""
    org = Path.home() / "Operadora Meor, S.A de C.V"
    candidatas = [org / "Documentos - 01. - Inmuebles",
                  org / "Documentos - Meor Property Management" / "01. - Inmuebles",
                  Path(r"C:\Users\Ana Lorena Mascarua\Operadora Meor, S.A de C.V\Documentos - Meor Property Management\01. - Inmuebles"),
                  Path(r"C:\Users\Gerardo Gamboa Nuñez\Operadora Meor, S.A de C.V\Documentos - 01. - Inmuebles")]
    for c in candidatas:
        if c.is_dir(): return c
    return candidatas[0]

BASE = _detectar_base()
REPORTES = BASE / "00. Reportes Automatizacion"
MANIFIESTO = REPORTES / "_descargados.json"
HERE = Path(__file__).resolve().parent
VERSION = "v21"
PW = None                 # playwright (para imprimir a PDF en un navegador headless)
CESPM_OFICIAL = True      # por defecto: AVISO OFICIAL (PDF del botón "Descargar Aviso"). --cespm-imprimir lo cambia (no recomendado)
DIAG = False   # --diag: guarda capturas y HTML del portal en la carpeta diagnostico_<PORTAL> junto al script

def fijar_base(ruta):
    """Permite trabajar con otra raiz (p. ej. carpetas del Escritorio) sin tocar el codigo."""
    global BASE, REPORTES, MANIFIESTO
    BASE = Path(ruta); REPORTES = BASE / "00. Reportes Automatizacion"; MANIFIESTO = REPORTES / "_descargados.json"
PERFIL = HERE / "perfil_navegador"
TMP = HERE / "tmp_descargas"
MESES = ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]

# Arbol identico al de Mexicali: <Administración>\04. - Recuperaciones\01. - C.F.E (luz) y 02. - <organismo> (agua).
# Victoria y San Lorenzo usan su propia carpeta "10. Administración"; el resto "04. - Administración".
RUTAS = {
    "mx_cfe":    r"10. - Mexicali - F4038\04. - Administración\04. - Recuperaciones\01. - C.F.E",
    "mx_agua":   r"10. - Mexicali - F4038\04. - Administración\04. - Recuperaciones\02. - CESPM",
    "hnl_cfe":   r"13 - HPApodaca - F851\04. - Administración\03. - CFE",          # ya funcionaba y tiene 2022-2026: se deja
    "hnl_agua":  r"13 - HPApodaca - F851\04. - Administración\04. - Recuperaciones\02. - SADM",
    "hnl_tel":   r"13 - HPApodaca - F851\04. - Administración\04. - Recuperaciones\03. - Telmex",
    "hpi_cfe":   r"15. - HPIndependencia - F851\04. - Administración\04. - Recuperaciones\01. - C.F.E",
    "jddp_cfe":  r"06. - Juan de Dios Peza - GDL2016\04. - Administración\04. - Recuperaciones\01. - C.F.E",
    "valle":     r"18. - El Valle - F5481\04. - Administración\04. - Recuperaciones\01. - C.F.E",
    "victoria":  r"23. - HPVictoria - F4169\10. Administración\04. - Recuperaciones\02. - JMAS",
    "sl":        r"25.- San Lorenzo\10. Administración\04. - Recuperaciones\01. - C.F.E",
}
# (texto del selector en CFE, clave de ruta, nombre del archivo, alias para --solo)
CFE_RPUS = [
    ("scotianbank MX - 016920705166",   "mx_cfe",   "CFE_{y}_{m}",          "MEXICALI"),  # el portal lo escribe "scotianbank"
    ("HPA - 370240103712",              "hnl_cfe",  "CFE_{y}_{m}",          "HPA"),
    ("VALLE TIJUANA - 003260505890",    "valle",    "CFE_{y}_{m}",          "VALLE"),
    ("HPI INDEPENDENCIA - 596230901571","hpi_cfe",  "CFE_{y}_{m}",          "HPI"),
    ("JDDP - 151190400652",             "jddp_cfe", "CFE_{y}_{m}",          "JDDP"),
    ("SL N2 - 564140304060",            "sl",       "CFE_Nave2_{y}_{m}",    "SL"),     # posiblemente dado de baja
    ("SL CARCAMO - 564060301302",       "sl",       "CFE_Carcamo_{y}_{m}",  "SL"),     # solo si esta dado de alta en la cuenta
    ("SL OFICINA - 564031201404",       "sl",       "CFE_Oficina_{y}_{m}",  "SL"),     # solo si esta dado de alta en la cuenta
]
CFE_SERIE_HISTORICO = "AA"   # serie (OCR) usada para meses antiguos en "Otras facturas"; CONFIRMAR con Ana
CFE_NO_TOCAR =["COMAQSA PARQUE - 003210402801","TEVA - 470240401025"]
JMAS_FOLIOS = [("287483","Recibo1"),("286254","Recibo2"),("457079","Recibo3")]
# Carpetas viejas donde se guardaban recibos de CFE a mano: se COPIAN al arbol nuevo (no se mueven ni se borran).
ORDENAR_CFE = [
    ("003260505890", "valle",   "CFE_{y}_{m}",         [r"18. - El Valle - F5481\4. Servicios\3.Luz"]),
    ("596230901571", "hpi_cfe", "CFE_{y}_{m}",         [r"15. - HPIndependencia - F851\04. - Administración\07. CFE"]),
    ("564140304060", "sl",      "CFE_Nave2_{y}_{m}",   [r"25.- San Lorenzo\4. Servicios\3. Luz"]),
    ("564060301302", "sl",      "CFE_Carcamo_{y}_{m}", [r"25.- San Lorenzo\4. Servicios\3. Luz"]),
    ("564031201404", "sl",      "CFE_Oficina_{y}_{m}", [r"25.- San Lorenzo\4. Servicios\3. Luz"]),
]

def norm(s): return unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode().lower()

# ---------------------------------------------------------------- PLATAFORMA: avance en vivo y cancelacion
EMISOR = None                      # funcion(dict) que recibe cada evento (la fija app.py)
CANCELAR = threading.Event()       # la plataforma lo activa con el boton "Detener"

class Cancelado(BaseException):
    """Hereda de BaseException para que los 'except Exception' de los portales no la absorban."""

def emitir(tipo, **datos):
    if EMISOR is None: return
    try: EMISOR(dict(tipo=tipo, hora=dt.datetime.now().strftime("%H:%M:%S"), **datos))
    except Exception: pass

def revisar_cancelacion():
    if CANCELAR.is_set(): raise Cancelado()

class _ListaAviso(list):
    """Lista que avisa a la plataforma cada vez que se agrega un elemento (hallazgos, correcciones, alertas)."""
    def __init__(s, tipo): super().__init__(); s.tipo = tipo
    def append(s, x): super().append(x); emitir(s.tipo, texto=str(x))

def log(*a):
    try: print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)
    except Exception: pass
    emitir("log", texto=" ".join(str(x) for x in a).strip())

class Reporte:
    def __init__(s):
        s.nuevos=[]; s.no=[]; s.corr=_ListaAviso("correccion"); s.alertas=_ListaAviso("alerta"); s.hall=_ListaAviso("hallazgo")
        s.t0=time.time(); s.servicios=set()
    def nuevo(s, inm, srv, per, nom, ruta):
        s.nuevos.append((inm,srv,per,nom,str(ruta))); s.servicios.add(srv)
        emitir("nuevo", inmueble=inm, servicio=srv, periodo=per, archivo=nom, ruta=str(ruta))
    def omit(s, inm, srv, razon, det=""):
        t = (inm,srv,razon,det)
        if t not in s.no:                         # sin filas repetidas
            s.no.append(t); emitir("omitido", inmueble=inm, servicio=srv, razon=razon, detalle=det)
        s.servicios.add(srv)
R = Reporte()
MAN = []

# ---------------------------------------------------------------- LATIDO (nuevo)
INICIO = dt.datetime.now()
RAZONES_ALERTA = ("error", "requiere verificación", "error de login", "portal no responde", "ruta no existe", "archivo vacío")

def latido(estado, error_fatal=None, solo=None):
    """Escribe/actualiza Latido_AAAA-MM-DD.json. Nunca debe romper la corrida."""
    try:
        sincronizada = BASE.exists()
        carpeta = REPORTES if sincronizada else HERE
        if sincronizada: carpeta.mkdir(exist_ok=True)
        alertas = [{"inmueble": a, "servicio": b, "razon": c, "detalle": d} for a, b, c, d in R.no if c in RAZONES_ALERTA]
        data = {
            "fecha": INICIO.strftime("%Y-%m-%d"),
            "estado": estado,
            "inicio": INICIO.isoformat(timespec="seconds"),
            "fin": dt.datetime.now().isoformat(timespec="seconds"),
            "equipo": socket.gethostname(),
            "version": VERSION,
            "solo": solo,
            "base_sincronizada": sincronizada,
            "nuevos_total": len(R.nuevos),
            "alertas_total": len(alertas),
            "alertas": alertas,
            "error_fatal": error_fatal,
        }
        (carpeta / f"Latido_{INICIO:%Y-%m-%d}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass

def cargar_manifiesto():
    try: return json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    except Exception: return []

def man_add(clave, ruta):
    if not any(m.get("clave")==clave for m in MAN):
        MAN.append({"clave":clave,"ruta":str(ruta),"fecha":dt.datetime.now().isoformat(timespec="seconds")})

def _clave_nombre(s):
    """Nombre de carpeta reducido a letras y numeros: '3. Luz', '3.Luz' y '3 Luz' cuentan como la misma."""
    return re.sub(r"[^a-z0-9]", "", norm(s))

_RUTAS_RESUELTAS = {}
def resolver_ruta(clave_ruta):
    """Ruta real de RUTAS[clave] dentro de BASE. Usa el nombre exacto si existe; si no, busca la carpeta
    hermana cuyo nombre coincide ignorando espacios, puntos, guiones y acentos. None si no existe."""
    if clave_ruta in _RUTAS_RESUELTAS and _RUTAS_RESUELTAS[clave_ruta].exists():
        return _RUTAS_RESUELTAS[clave_ruta]
    actual = BASE
    for parte in [p for p in re.split(r"[\\/]+", RUTAS[clave_ruta]) if p]:
        cand = actual / parte
        if cand.is_dir():
            actual = cand; continue
        if not actual.is_dir(): return None
        objetivo = _clave_nombre(parte)
        hallada = [d for d in actual.iterdir() if d.is_dir() and _clave_nombre(d.name) == objetivo]
        if len(hallada) != 1: return None
        R.hall.append(f"Ruta '{clave_ruta}': se usó la carpeta '{hallada[0].name}' (en el script dice '{parte}')")
        actual = hallada[0]
    _RUTAS_RESUELTAS[clave_ruta] = actual
    return actual

def destino(clave_ruta, anio):
    carpeta = resolver_ruta(clave_ruta)
    if carpeta is None: return None
    d = carpeta / str(anio)
    d.mkdir(exist_ok=True)
    return d

def ya_existe(d, patron, ext=".pdf"):
    """'ok' si existe con nombre exacto; 'renombrado' si había variante; None si no hay nada."""
    exacto = d / (patron + ext)
    if exacto.exists() and exacto.stat().st_size > 0: return "ok"
    base = norm(patron)
    for f in d.iterdir():
        if f.is_file() and f.suffix.lower()==ext:
            stem = norm(re.sub(r"\s*\(\d+\)$","",f.stem))
            if stem == base and not exacto.exists():
                f.rename(exacto); R.corr.append(f"Renombrado {f.name} -> {exacto.name}"); return "renombrado"
    return None

def contenido_valido(ruta, ext):
    """Evita guardar archivos vacios o paginas de error HTML disfrazadas de PDF/XML."""
    try:
        if ruta.stat().st_size < 200: return False
        cab = ruta.read_bytes()[:400].lstrip()
        if ext == ".pdf":
            cola = ruta.read_bytes()[-2048:]
            return cab.startswith(b"%PDF") and b"%%EOF" in cola      # PDF completo (no truncado)
        if ext == ".xml": return cab.startswith(b"<") and b"<html" not in cab.lower() and b"<!doctype html" not in cab.lower()
        return True
    except Exception:
        return False

def recortar_html_final(ruta):
    """El portal de CFE (ASP.NET) pega el HTML de su pagina DESPUES del %%EOF del PDF (visto en El Valle:
    32 KB de HTML extra). El PDF esta completo; se recorta solo si lo que sigue al ultimo %%EOF es HTML."""
    try:
        b = ruta.read_bytes()
        if not b.lstrip().startswith(b"%PDF"): return
        i = b.rfind(b"%%EOF")
        if i < 0: return
        resto = b[i+5:].lstrip().lower()
        if resto.startswith(b"<!doctype html") or resto.startswith(b"<html"):
            ruta.write_bytes(b[:i+5] + b"\n")
    except Exception:
        pass

def guardar(descarga, d, patron, ext=".pdf"):
    TMP.mkdir(exist_ok=True)
    tmp = TMP / ("dl_" + str(int(time.time()*1000)) + ext)
    descarga.save_as(str(tmp))
    if ext == ".pdf" and tmp.exists(): recortar_html_final(tmp)
    if not tmp.exists() or not contenido_valido(tmp, ext):
        if tmp.exists():
            try:                                           # conserva copia para diagnosticar (no va a SharePoint)
                rej = HERE / "descargas_rechazadas"; rej.mkdir(exist_ok=True)
                shutil.copy(str(tmp), str(rej / (patron + ext)))
                b = tmp.read_bytes()
                R.hall.append(f"Descarga rechazada {patron}{ext}: {len(b)} bytes, inicio={b[:40]!r}, final={b[-20:]!r}. Copia en {rej}")
            except Exception: pass
        tmp.unlink(missing_ok=True); return False
    final = d / (patron + ext)
    if final.exists() and final.stat().st_size == 0: final.unlink()      # reemplaza SOLO archivos de 0 bytes (descargas fallidas previas)
    if final.exists(): tmp.unlink(); return True
    shutil.move(str(tmp), str(final))
    return final.exists() and final.stat().st_size > 0

def procesar(inmueble, servicio, ruta_key, patron_tpl, anio, mes_num, descargar_fn, ext=".pdf"):
    revisar_cancelacion()
    mes = MESES[mes_num-1]
    patron = patron_tpl.format(y=anio, m=mes)
    d = destino(ruta_key, anio)
    if d is None:
        R.omit(inmueble, servicio, "ruta no existe", str(BASE/RUTAS[ruta_key])); return
    clave = f"{ruta_key}|{patron}{ext}"
    est = ya_existe(d, patron, ext)
    if est:
        man_add(clave, d/(patron+ext))
        if est=="ok": R.omit(inmueble, servicio, "ya existía", f"{patron}{ext}")
        return
    try:
        dl = descargar_fn()
    except Exception as e:
        R.omit(inmueble, servicio, "error", f"{patron}: {str(e)[:150]}"); return
    if dl is None:
        if ext == ".xml":
            msg = f"{servicio} {inmueble}: el portal no ofrece XML para algunos periodos (solo se registra una vez)"
            if msg not in R.hall: R.hall.append(msg)
        else:
            R.omit(inmueble, servicio, "aún no disponible", patron)
        return
    if guardar(dl, d, patron, ext):
        man_add(clave, d/(patron+ext)); R.nuevo(inmueble, servicio, f"{mes} {anio}", patron+ext, d/(patron+ext))
    else:
        R.omit(inmueble, servicio, "archivo vacío", patron + ext + " (contenido inválido o vacío; no se guardó)")

def hay_captcha(page):
    """Solo cuenta si hay un CAPTCHA VISIBLE o un texto visible pidiendo código (antes daba falso positivo
    porque buscaba la palabra en todo el HTML, incluso en scripts ocultos)."""
    try:
        if page.locator("iframe[src*='recaptcha']:visible, iframe[src*='hcaptcha']:visible, .g-recaptcha:visible, [id*='captcha' i]:visible").count() > 0:
            return True
        t = norm(page.inner_text("body"))
        return any(k in t for k in ["codigo de verificacion","verificacion en dos pasos","ingrese el codigo"])
    except Exception:
        return False

def esperar_resolucion_manual(page, segundos=180):
    """Navegador visible: te da hasta 3 min para resolver el CAPTCHA/código a mano."""
    log("  >> Verificación detectada: resuélvela en la ventana del navegador (esperando hasta", segundos, "s)")
    emitir("verificacion", activa=True, segundos=segundos, url=page.url[:120])
    t0 = time.time()
    try:
        while time.time() - t0 < segundos:
            revisar_cancelacion()
            page.wait_for_timeout(2000)
            if not hay_captcha(page): return True
        return False
    finally:
        emitir("verificacion", activa=False)

def login_generico(page, url, usuario, password):
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2500)
    u = page.locator("input[type=text]:visible, input[type=email]:visible").first
    p = page.locator("input[type=password]:visible").first
    if p.count() == 0:
        return None                                   # ya hay sesión guardada en el perfil
    u.fill(usuario); p.fill(password)
    if hay_captcha(page) and not esperar_resolucion_manual(page): return "requiere verificación"
    try:
        # tras resolver el CAPTCHA el portal puede avanzar solo: si ya no hay campo de contraseña, no hay que dar Enter
        if page.locator("input[type=password]:visible").count() > 0: p.press("Enter", timeout=8000)
    except PWTimeout:
        pass
    page.wait_for_timeout(4000)
    if hay_captcha(page) and not esperar_resolucion_manual(page): return "requiere verificación"
    if page.locator("input[type=password]:visible").count() > 0: return "error de login"
    return None

def periodo_de_texto(txt):
    for i,m in enumerate(MESES,1):
        mm = re.search(norm(m)+r"\D{0,6}(20\d\d)", txt)
        if mm: return (int(mm.group(1)), i)
    mm = re.search(r"\b(0?[1-9]|1[0-2])[/\-](20\d\d)\b", txt)
    if mm: return (int(mm.group(2)), int(mm.group(1)))
    return None

def mes_anterior():
    a = dt.date.today().replace(day=1) - dt.timedelta(days=1)
    return a.year, a.month

# Cada portal tiene su HTML propio: los bloques "CALIBRAR" usan selectores genericos.
# En la primera corrida (navegador visible) revisa el reporte y ajusta.

class _DescargaSegura:
    """CFE dispara la descarga desde una ventana emergente que se cierra sola; en ese caso save_as()
    falla con 'Target page, context or browser has been closed'. Plan B: bajar download.url con la sesion."""
    def __init__(self, d, ctx): self.d = d; self.ctx = ctx
    def save_as(self, ruta):
        try:
            self.d.save_as(ruta); return
        except Exception as e1:
            try:
                r = self.ctx.request.get(self.d.url, timeout=60000)
                Path(ruta).write_bytes(r.body())
                R.hall.append(f"CFE: save_as falló ({str(e1)[:60]}); se usó descarga directa por URL: {self.d.url[:120]}")
            except Exception as e2:
                raise Exception(f"save_as y descarga por URL fallaron. url={self.d.url[:150]} | {str(e2)[:80]}")

def bajar_enlace(page, ctx, enlace):
    """Click que dispara descarga; si el portal abre el PDF en pestaña/visor en vez de descargar,
    toma la URL del enlace y la baja con la misma sesion."""
    if enlace.count() == 0: return None
    try:
        with page.expect_download(timeout=30000) as di:
            enlace.first.click()
        return _DescargaSegura(di.value, ctx)
    except PWTimeout:
        href = enlace.first.get_attribute("href") or ""
        if not href or href.lower().startswith("javascript"):
            raise Exception("el enlace no inició descarga (postback sin archivo); revisar con --diag")
        r = ctx.request.get(urljoin(page.url, href), timeout=60000)
        return _Archivo(r.body())

def portal_cfe(ctx, cred, desde=(2024,1), rpus=None):
    rpus = CFE_RPUS if rpus is None else rpus           # --solo VALLE pasa solo el RPU de El Valle
    URL = "https://app.cfe.mx/Aplicaciones/CCFE/MiEspacio/Default.aspx"
    page = ctx.new_page(); err=None
    for _ in range(2):
        err = login_generico(page, URL, cred["usuario"], cred["password"])
        if not err: break
    emitir("acceso", portal="CFE", ok=not err, razon=err)
    if err:
        for r in rpus: R.omit(r[0], "CFE", err, "Login CFE")
        page.close(); return
    MES_ABR = {"ENE":1,"FEB":2,"MAR":3,"ABR":4,"MAY":5,"JUN":6,"JUL":7,"AGO":8,"SEP":9,"OCT":10,"NOV":11,"DIC":12}
    HOME = "https://app.cfe.mx/Aplicaciones/CCFE/MiEspacio/Default.aspx"
    for rpu_txt, ruta_key, tpl, _alias in rpus:
        rpu = rpu_txt.split(" - ")[-1].strip()            # numero de servicio (el selector usa este valor)
        revisar_cancelacion(); log("CFE:", rpu_txt)
        if page.is_closed():                              # CFE cerró la pestaña tras la descarga: abrir otra (la sesión está en el perfil)
            page = ctx.new_page(); R.hall.append("CFE: la pestaña se cerró tras una descarga; se abrió una nueva.")
        try:
            page.goto(HOME, wait_until="domcontentloaded", timeout=60000)
            valores = page.eval_on_selector_all("#ctl00_MainContent_ddlServicios option", "os => os.map(o => o.value + '|' + o.textContent)")
            if not any(v.split("|")[0].strip() == rpu or rpu in v for v in valores):
                R.omit(rpu_txt, "CFE", "no está en la cuenta CFE",
                       f"El servicio {rpu} no aparece en 'Mis servicios' (dado de baja o falta agregarlo a la cuenta)")
                continue
            page.select_option("#ctl00_MainContent_ddlServicios", value=rpu)   # postback automatico
            page.wait_for_load_state("domcontentloaded"); page.wait_for_timeout(2500)
            # --- Calibrado en vivo: historial reciente (≈8 meses). Cada fila: span.AnioMes + PDF + XML ---
            if DIAG and rpu_txt == rpus[0][0]:
                dd = HERE / "diagnostico_CFE"; dd.mkdir(exist_ok=True)
                page.screenshot(path=str(dd/"historial.png"), full_page=True)
                (dd/"historial.html").write_text(page.content(), encoding="utf-8")
                enl = page.locator("a[title^='Descarga']")
                (dd/"enlaces.txt").write_text("\n".join(enl.nth(i).evaluate("e=>e.outerHTML") for i in range(min(enl.count(),12))), encoding="utf-8")
                R.hall.append(f"DIAG CFE: capturas y HTML guardados en {dd}")
            filas = page.locator("tr:has(span.AnioMes)")
            if filas.count() == 0:
                R.hall.append(f"{rpu_txt}: el historial reciente no mostró filas (¿servicio dado de baja?); se intenta 'Otras facturas'")
            for i in range(filas.count()):
                fila = filas.nth(i)
                m = re.search(r"([A-Z]{3})\s+(20\d\d)", fila.locator("span.AnioMes").inner_text().upper())
                if not m or m.group(1) not in MES_ABR: continue
                anio, mes = int(m.group(2)), MES_ABR[m.group(1)]
                if (anio, mes) < desde: continue
                for titulo, ext in (("Descarga Pdf", ".pdf"), ("Descarga Xml Factura", ".xml")):
                    def bajar(fila=fila, titulo=titulo):
                        return bajar_enlace(page, ctx, fila.locator(f"a[title='{titulo}']"))
                    procesar(rpu_txt, "CFE", ruta_key, tpl, anio, mes, bajar, ext=ext)
            # --- Meses anteriores: pagina "Otras facturas" (historial completo desde 2024). ---
            # SUPUESTO A CONFIRMAR: CFE_SERIE_HISTORICO decide cual de las 3 series (AA/A9/AZ) es "el recibo".
            for intento in range(3):   # CFE a veces responde "Por el momento no se encuentra disponible la información"
                page.goto("https://app.cfe.mx/Aplicaciones/CCFE/MiEspacio/OtrasFacturas.aspx", wait_until="domcontentloaded", timeout=60000)
                if page.locator("#ctl00_MainContent_ddlServicios").input_value() != rpu:
                    page.select_option("#ctl00_MainContent_ddlServicios", value=rpu)
                    page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2500)
                if page.locator("tr:has(a[id$='lnkDescargaPDF'])").count() > 0: break
                page.wait_for_timeout(8000)
            else:
                R.hall.append(f"{rpu_txt}: 'Otras facturas' no respondió (CFE: información no disponible); solo se tomó el historial reciente")
            filas = page.locator("tr:has(a[id$='lnkDescargaPDF'])")
            for i in range(filas.count()):
                fila = filas.nth(i); celdas = [c.strip() for c in fila.locator("td").all_inner_texts()]
                if not celdas: continue          # v21: la serie cambia por servicio (AA, CC, LA, NA...); el recibo es la fila con PDF
                m = re.search(r"([A-Z]{3})\s+(20\d\d)", " ".join(celdas).upper())
                if not m or m.group(1) not in MES_ABR: continue
                anio, mes = int(m.group(2)), MES_ABR[m.group(1)]
                if (anio, mes) < desde: continue
                for sufijo, ext in (("lnkDescargaPDF", ".pdf"), ("lnkDescargaXML", ".xml")):
                    def bajar(fila=fila, sufijo=sufijo):
                        return bajar_enlace(page, ctx, fila.locator(f"a[id$='{sufijo}']"))
                    procesar(rpu_txt, "CFE", ruta_key, tpl, anio, mes, bajar, ext=ext)
        except Exception as e:
            R.omit(rpu_txt, "CFE", "error", str(e)[:200])
            if "has been closed" in str(e): break          # ventana cerrada: no insistir con los demas RPU
    if rpus is CFE_RPUS:
        for n in CFE_NO_TOCAR:
            R.omit(n, "CFE", "en hold / sin ruta / no identificado", "No se descarga (sin carpeta definida)")
    try: page.get_by_text("Cerrar sesión", exact=False).first.click(timeout=5000)
    except Exception: pass
    page.close()

import html as _html

def _campos_ocultos(doc):
    """Campos __VIEWSTATE, __EVENTVALIDATION, etc. de un HTML de ASP.NET."""
    campos = {}
    for tag in re.findall(r"<input\b[^>]*>", doc, flags=re.I):
        if not re.search(r"type\s*=\s*[\"']hidden[\"']", tag, flags=re.I): continue
        n = re.search(r"name\s*=\s*[\"']([^\"']+)[\"']", tag, flags=re.I)
        v = re.search(r"value\s*=\s*[\"']([^\"']*)[\"']", tag, flags=re.I)
        if n: campos[n.group(1)] = _html.unescape(v.group(1)) if v else ""
    return campos

def _periodo_aviso(txt):
    MES3 = {"ene":1,"feb":2,"mar":3,"abr":4,"may":5,"jun":6,"jul":7,"ago":8,"sep":9,"oct":10,"nov":11,"dic":12}
    t = norm(txt)
    m = re.search(r"\b([a-z]{3})[a-z]*[/\-\s]+(20\d\d)\b", t)
    if m and m.group(1) in MES3: return (int(m.group(2)), MES3[m.group(1)])
    return periodo_de_texto(t)

def cespm_historial(ctx, page):
    """Historial de avisos: abre 'Historial de Facturas' (postback) y descarga cada aviso listado, sin usar la descarga del navegador."""
    URL = "https://www.ecespm.gob.mx/cespm-servlinea/facturaactual.aspx?aviso=factact"
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    base = {k: v for k, v in page.evaluate("() => Object.fromEntries([...new FormData(document.forms[0])].filter(([k,v]) => typeof v === 'string'))").items()}
    base.update({"__EVENTTARGET": "ctl00$ContentPlaceHolder1$btn_hisfact", "__EVENTARGUMENT": ""})
    r = ctx.request.post(page.url, form=base, headers={"Referer": page.url}, timeout=60000)
    doc = r.text()
    dd = HERE / "diagnostico_CESPM"; dd.mkdir(exist_ok=True)
    (dd / "historial_facturas.html").write_text(doc, encoding="utf-8")
    campos = _campos_ocultos(doc)
    EXCL = ("link_", "salir", "compfisc", "ctl00$ContentPlaceHolder1$btn_hisfact'")
    pendientes = []
    for fila in re.findall(r"<tr\b.*?</tr>", doc, flags=re.I | re.S):
        txt = _html.unescape(re.sub(r"<[^>]+>", " ", fila)); txt = re.sub(r"\s+", " ", txt)
        per = _periodo_aviso(txt)
        for tgt in re.findall(r"__doPostBack\(\s*'([^']+)'", _html.unescape(fila)):
            if any(x in tgt for x in ("link_", "salir", "compfisc")) or tgt.endswith("btn_hisfact"): continue
            if per: pendientes.append((per, tgt))
    if not pendientes:
        R.hall.append(f"CESPM historial: no se reconocieron avisos en 'Historial de Facturas' (HTML guardado en {dd / 'historial_facturas.html'}); enviarlo para ajustar")
        return
    R.hall.append(f"CESPM historial: {len(pendientes)} avisos detectados")
    for (anio, mes), tgt in pendientes:
        def bajar(tgt=tgt):
            datos = dict(campos); datos.update({"__EVENTTARGET": tgt, "__EVENTARGUMENT": ""})
            rr = ctx.request.post(page.url, form=datos, headers={"Referer": page.url}, timeout=60000)
            cuerpo = rr.body()
            pdf = extraer_pdf(cuerpo)
            return _Archivo(pdf) if pdf else None
        procesar("Mexicali", "Agua CESPM (historial)", "mx_agua", "AGUA_{y}_{m}", anio, mes, bajar)

def portal_cespm(ctx, cred):
    URL = "https://www.ecespm.gob.mx/cespm-servlinea/pagosenlineacespm.aspx"
    page = ctx.new_page(); err=None
    for _ in range(2):
        err = login_generico(page, URL, cred["usuario"], cred["password"])
        if not err: break
    emitir("acceso", portal="CESPM", ok=not err, razon=err)
    if err: R.omit("Mexicali","Agua CESPM", err, URL); page.close(); return
    # Calibrado en vivo (oct-2026): menu Consultas > "Aviso" (actual) y "Aviso Anterior".
    # Cuenta 01-082-1228-01. El periodo es "Mes de Aviso" (ej. Sep/2026). Boton: "Descargar Aviso".
    MES3 = {"ene":1,"feb":2,"mar":3,"abr":4,"may":5,"jun":6,"jul":7,"ago":8,"sep":9,"oct":10,"nov":11,"dic":12}
    if DIAG:
        # Mapa del portal para localizar el HISTORIAL de avisos: capturas, HTML y TODOS los enlaces/botones de cada pantalla
        dd = HERE / "diagnostico_CESPM"; dd.mkdir(exist_ok=True)
        for nombre_p, url_p in (("actual", "https://www.ecespm.gob.mx/cespm-servlinea/facturaactual.aspx?aviso=factact"),
                                ("anterior", "https://www.ecespm.gob.mx/cespm-servlinea/facturaactual.aspx?aviso=factant"),
                                ("inicio", URL)):
            try:
                page.goto(url_p, wait_until="domcontentloaded", timeout=60000); page.wait_for_timeout(2000)
                page.screenshot(path=str(dd/f"{nombre_p}.png"), full_page=True)
                (dd/f"{nombre_p}.html").write_text(page.content(), encoding="utf-8")
                elems = page.locator("a, input[type=submit], input[type=button], button")
                filas = []
                for i in range(min(elems.count(), 150)):
                    try: filas.append(elems.nth(i).evaluate("e=>(e.innerText||e.value||'').trim().slice(0,60)+' | id='+e.id+' | href='+(e.getAttribute('href')||'')"))
                    except Exception: pass
                (dd/f"{nombre_p}_enlaces.txt").write_text("\n".join(filas), encoding="utf-8")
            except Exception as e:
                R.hall.append(f"DIAG CESPM ({nombre_p}): {str(e)[:120]}")
        R.hall.append(f"DIAG CESPM: capturas, HTML y enlaces guardados en {dd}")
    for clave in ("factact", "factant"):
        try:
            page.goto(f"https://www.ecespm.gob.mx/cespm-servlinea/facturaactual.aspx?aviso={clave}", wait_until="domcontentloaded", timeout=60000)
            txt = page.inner_text("body")
            mm = re.search(r"Mes de Aviso\s*([A-Za-z]{3})/(20\d\d)", txt)
            if not mm or mm.group(1).lower() not in MES3:
                R.omit("Mexicali","Agua CESPM","aún no disponible",f"aviso={clave}: sin 'Mes de Aviso'"); continue
            anio, mes = int(mm.group(2)), MES3[mm.group(1).lower()]
            def bajar(clave=clave):
                if not CESPM_OFICIAL and PW is not None:
                    # Imprime la pantalla del aviso a PDF (el PDF del botón no se abre en el equipo de Ana).
                    try:
                        nav = PW.chromium.launch(headless=True)
                        c2 = nav.new_context(); c2.add_cookies(ctx.cookies())
                        p2 = c2.new_page()
                        p2.goto(f"https://www.ecespm.gob.mx/cespm-servlinea/facturaactual.aspx?aviso={clave}", wait_until="networkidle", timeout=60000)
                        if "mes de aviso" in norm(p2.inner_text("body")):
                            datos = p2.pdf(format="Letter", print_background=True); nav.close()
                            return _Archivo(datos)
                        nav.close()
                    except Exception as e:
                        R.hall.append(f"CESPM: no se pudo imprimir el aviso ({str(e)[:100]}); se usa el PDF oficial del portal")
                # Método principal: replicar el envío del botón "Descargar Aviso" con la sesión (sin pasar por la
                # descarga del navegador, que en este portal cierra la ventana y tumba la corrida).
                try:
                    btn = page.locator("#ctl00_ContentPlaceHolder1_btn_hisfact0")
                    nombre = btn.get_attribute("name"); tipo = (btn.get_attribute("type") or "").lower()
                    datos = page.evaluate("() => Object.fromEntries([...new FormData(document.forms[0])].filter(([k,v]) => typeof v === 'string'))")
                    if nombre:                                   # boton real (input/button)
                        if tipo == "image": datos[nombre + ".x"] = "5"; datos[nombre + ".y"] = "5"
                        else: datos[nombre] = btn.get_attribute("value") or ""
                    else:                                        # enlace ASP.NET: javascript:__doPostBack('destino','arg')
                        codigo = (btn.get_attribute("href") or "") + " " + (btn.get_attribute("onclick") or "")
                        mp = re.search(r"__doPostBack\(\s*'([^']*)'\s*,\s*'([^']*)'", codigo)
                        if mp: datos["__EVENTTARGET"], datos["__EVENTARGUMENT"] = mp.group(1), mp.group(2)
                        else: datos["__EVENTTARGET"] = (btn.get_attribute("id") or "").replace("ctl00_ContentPlaceHolder1_", "ctl00$ContentPlaceHolder1$"); datos["__EVENTARGUMENT"] = ""
                    datos = {str(k): str(v) for k, v in datos.items() if k is not None}
                    r = ctx.request.post(page.url, form=datos, headers={"Referer": page.url}, timeout=60000)
                    cuerpo = r.body()
                    pdf = extraer_pdf(cuerpo)
                    if pdf: return _Archivo(pdf)
                    if "pdf" in r.headers.get("content-type", "").lower() and len(cuerpo) > 1000:
                        R.hall.append(f"CESPM: el portal devolvió application/pdf ({len(cuerpo)} bytes) pero sin cabecera %PDF; inicio={cuerpo[:40]!r}")
                        return _Archivo(cuerpo)          # se guarda tal cual y la validación decide (deja copia en descargas_rechazadas)
                    R.hall.append(f"CESPM: el envío directo no devolvió un PDF (tipo={r.headers.get('content-type','?')}, {len(cuerpo)} bytes, inicio={cuerpo[:40]!r}); se intenta la descarga del navegador")
                except Exception as e:
                    R.hall.append(f"CESPM: envío directo falló ({str(e)[:100]}); se intenta la descarga del navegador")
                with page.expect_download(timeout=45000) as di:
                    btn_dl = page.locator("#ctl00_ContentPlaceHolder1_btn_hisfact0"); btn_dl.click()
                return _DescargaSegura(di.value, ctx)
            procesar("Mexicali","Agua CESPM","mx_agua","AGUA_{y}_{m}", anio, mes, bajar)
            # Captura complementaria de importes/adeudo (NO sustituye al aviso oficial): AGUA_AAAA_Mes_Saldo.png
            def captura(clave=clave):
                page.goto(f"https://www.ecespm.gob.mx/cespm-servlinea/facturaactual.aspx?aviso={clave}", wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(1500)
                # La pagina recorta su contenido al alto de la ventana: se agranda la ventana al alto real antes de capturar
                try: page.add_style_tag(content="html,body{height:auto !important;overflow:visible !important}")
                except Exception: pass
                alto = page.evaluate("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)")
                page.set_viewport_size({"width": 1400, "height": int(min(max(alto + 200, 1600), 6000))})
                page.wait_for_timeout(1200)
                png = page.screenshot(full_page=True)
                page.set_viewport_size({"width": 1400, "height": 900})
                return _Archivo(png_a_pdf(png))
            procesar("Mexicali","Agua CESPM (captura de saldo)","mx_agua","AGUA_{y}_{m}_Saldo", anio, mes, captura, ext=".pdf")
        except Exception as e:
            R.omit("Mexicali","Agua CESPM","error",f"aviso={clave}: {str(e)[:150]}")
    try: cespm_historial(ctx, page)
    except Exception as e: R.hall.append(f"CESPM historial: error ({str(e)[:150]})")
    page.close()

def extraer_pdf(cuerpo, content_type=""):
    """Devuelve los bytes del PDF (recortando basura previa a '%PDF-'), o None si no es PDF."""
    i = cuerpo[:4096].find(b"%PDF-")
    if i >= 0: return cuerpo[i:]
    return None

def png_a_pdf(png):
    """Convierte la captura (PNG) en un PDF de una pagina, usando un Chromium headless (el mismo que usa JMAS)."""
    import base64
    nav = PW.chromium.launch(headless=True)
    try:
        pg = nav.new_page()
        b64 = base64.b64encode(png).decode()
        pg.set_content(f'<html><body style="margin:0"><img src="data:image/png;base64,{b64}" style="display:block;max-width:100%;max-height:262mm;margin:0 auto"></body></html>')
        pg.wait_for_timeout(500)
        return pg.pdf(format="Letter", print_background=True, margin={"top":"8mm","bottom":"8mm","left":"8mm","right":"8mm"})
    finally:
        nav.close()

class _Archivo:
    """Imita un Download de Playwright para contenido ya generado (p. ej. page.pdf())."""
    def __init__(self, datos): self.datos = datos
    def save_as(self, ruta): Path(ruta).write_bytes(self.datos)

def portal_jmas(pw):
    # Calibrado en vivo (oct-2026): el portal ya no es /vMain/. Consulta SIN login:
    #   https://www.jmasjuarez.gob.mx/v026/pago.php?cuenta={folio}
    # No existe boton de "descargar recibo"; la pagina es el resumen de cuenta (saldo, periodo, vencimiento).
    # Se archiva como PDF de esa pagina. NO se genera la "referencia de pago" (eso inicia un pago).
    # v21: el PDF salia con 8 KB y solo el texto "Dentro try <folio>": la hoja de impresion del portal oculta el
    # contenido. Ahora se imprime con estilo de PANTALLA, el periodo se lee de la pagina y se valida el tamaño.
    navegador = pw.chromium.launch(headless=True)       # page.pdf() solo funciona en headless
    page = navegador.new_page(viewport={"width": 1280, "height": 1600})
    page.emulate_media(media="screen")
    for folio, etiqueta in JMAS_FOLIOS:
        try:
            page.goto(f"https://www.jmasjuarez.gob.mx/v026/pago.php?cuenta={folio}", wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(1500)
            txt = norm(page.inner_text("body"))
        except Exception as e:
            R.omit(f"Victoria folio {folio}", "Agua JMAS", "portal no responde", str(e)[:150]); continue
        if "cuenta" not in txt:
            R.omit(f"Victoria folio {folio}", "Agua JMAS", "aún no disponible", "la consulta no devolvió datos de la cuenta"); continue
        per = None
        mm = re.search(r"periodo\D{0,25}?(20\d\d)\D{1,12}?(1[0-2]|0?[1-9])\b", txt)
        if mm: per = (int(mm.group(1)), int(mm.group(2)))
        else:
            mm = re.search(r"periodo\D{0,25}?\b(1[0-2]|0?[1-9])\D{1,5}(20\d\d)", txt)
            if mm: per = (int(mm.group(2)), int(mm.group(1)))
        if per is None:
            per = mes_anterior(); R.hall.append(f"JMAS folio {folio}: no se leyó el periodo en la página; se usó el mes anterior")
        def bajar():
            datos = page.pdf(format="Letter", print_background=True, margin={"top":"8mm","bottom":"8mm","left":"8mm","right":"8mm"})
            if len(datos) < 15000:                               # 8 KB = pagina en blanco ("Dentro try ...")
                R.hall.append(f"JMAS folio {folio}: el PDF salió casi vacío ({len(datos)} bytes); se guarda captura de pantalla")
                datos = png_a_pdf(page.screenshot(full_page=True))
            return _Archivo(datos)
        procesar(f"Victoria folio {folio}","Agua JMAS","victoria", "AGUA_"+etiqueta+"_{y}_{m}", per[0], per[1], bajar)
    navegador.close()

def portal_sadm(ctx, cred, desde=(2025,10)):
    URL = "https://ayd.sadm.gob.mx/eAyd/Login.jsp"
    page = ctx.new_page(); err=None
    page.goto(URL, wait_until="domcontentloaded", timeout=60000); page.wait_for_timeout(2000)
    if "mejorando" in norm(page.inner_text("body")) or page.locator("input[type=password]").count() == 0:
        # Calibrado en vivo (oct-2026): el portal web esta en mantenimiento; solo funciona la APP AYD.
        R.omit("HNL","Agua Edificio","portal no responde","Portal AyDM en mantenimiento; solo APP AYD");
        R.omit("HNL","Agua Hidrantes","portal no responde","Portal AyDM en mantenimiento; solo APP AYD")
        R.hall.append("AyDM/SADM: el portal web muestra 'Estamos mejorando para ti' (mantenimiento); solo disponible la APP AYD.")
        emitir("acceso", portal="SADM", ok=False, razon="portal no responde")
        page.close(); return
    for _ in range(2):
        err = login_generico(page, URL, cred["usuario"], cred["password"])
        if not err: break
    emitir("acceso", portal="SADM", ok=not err, razon=err)
    if err:
        R.omit("HNL","Agua Edificio",err,URL); R.omit("HNL","Agua Hidrantes",err,URL); page.close(); return
    try:
        filas = page.locator("tr:has(a), tr:has(button)").filter(has_text=re.compile(r"20\d\d"))   # CALIBRAR
        for i in range(filas.count()):
            fila = filas.nth(i); txt = norm(fila.inner_text()); per = periodo_de_texto(txt)
            if not per or per < desde: continue
            tipo = "Edificio" if "edificio" in txt else ("Hidrantes" if "hidrante" in txt else None)
            if tipo is None:
                tipo = "A" if i % 2 == 0 else "B"
                R.hall.append(f"SADM: no se distinguio Edificio/Hidrantes (fila {i}); guardado como AGUA_{tipo}. Corregir a mano.")
            def bajar(fila=fila):
                with page.expect_download(timeout=45000) as di:
                    fila.locator("a, button").first.click()
                return di.value
            procesar("HNL", f"Agua {tipo}", "hnl_agua", "AGUA_"+tipo+"_{y}_{m}", per[0], per[1], bajar)
    except Exception as e:
        R.omit("HNL","Agua SADM","error",str(e)[:200])
    page.close()

def portal_telmex(ctx, cred):
    URL = "https://siana.telmex.com/siana/accesoTlmx.view"
    page = ctx.new_page(); err=None
    for _ in range(2):
        err = login_generico(page, URL, cred["usuario"], cred["password"])
        if not err: break
    emitir("acceso", portal="TELMEX", ok=not err, razon=err)
    if err: R.omit("HNL","Internet Telmex",err,URL); page.close(); return
    R.hall.append("TELMEX (calibracion parcial en vivo): cuenta maestra 0F63864, SIN 2FA; historial de 12 meses (oct 26 a nov 25) "
                  "en el selector 'Comparativo'; menu Facturacion > Factura / Factura Electronica / Buzon XML dentro de frames "
                  "(fContenido). La descarga PDF/XML dentro de los frames aun requiere confirmar el boton exacto.")
    # Calibrado en vivo: tras login, analizarCuenta.view?cta=0F63864 muestra la factura del mes de facturacion
    # vigente; la factura en PDF se sirve en /siana/despliegaFacturaPDF.view (dentro de la sesion).
    try:
        page.goto("https://siana.telmex.com/siana/analizarCuenta.view?cta=0F63864", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)
        fc = next((f for f in page.frames if f.name == "fContenido"), None)
        txt = norm(fc.inner_text("body")) if fc else ""
        mm = re.search(r"(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s+(20\d\d)", txt)
        if not mm:
            R.omit("HNL","Internet Telmex","aún no disponible","No se leyó el mes de facturación"); page.close(); return
        mes = [norm(x) for x in MESES].index(mm.group(1)) + 1; anio = int(mm.group(2))
        def bajar():
            r = ctx.request.get("https://siana.telmex.com/siana/despliegaFacturaPDF.view", timeout=60000)
            cuerpo = r.body()
            if not cuerpo.startswith(b"%PDF"): return None
            return _Archivo(cuerpo)
        procesar("HNL","Internet Telmex","hnl_tel","INTERNET_{y}_{m}", anio, mes, bajar)
        R.hall.append("TELMEX: se descarga la factura del mes de facturación vigente. Los 11 meses anteriores (selector 'Comparativo') no se recorren aún.")
    except Exception as e:
        R.omit("HNL","Internet Telmex","error",str(e)[:200])
    page.close()

# ---------------------------------------------------------------- ORDENAR recibos CFE viejos (v21: todos los inmuebles)
_PATRON_CFE = re.compile(r"^CFE_(?:[A-Za-z0-9]+_)?(20\d\d)_(" + "|".join(MESES) + r")$")
_MES_ABR = {"ENE":1,"FEB":2,"MAR":3,"ABR":4,"MAY":5,"JUN":6,"JUL":7,"AGO":8,"SEP":9,"OCT":10,"NOV":11,"DIC":12}
_RE_UUID = re.compile(r"[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}")

def _texto_pdf(ruta):
    from pypdf import PdfReader
    try: return "".join((p.extract_text() or "") for p in PdfReader(str(ruta)).pages)
    except Exception: return ""

def _uuid_pdf(texto):
    m = _RE_UUID.search(re.sub(r"\s", "", texto).upper())      # el Folio Fiscal viene partido en dos renglones
    return m.group(0) if m else None

def _uuid_xml(ruta):
    try: m = re.search(r'UUID\s*=\s*"([0-9A-Fa-f-]{36})"', ruta.read_text(encoding="utf-8", errors="ignore"))
    except Exception: return None
    return m.group(1).upper() if m else None

def _periodo_cfe(texto):
    """'PERIODO FACTURADO:15 MAY 26-31 MAY 26' -> (2026, 5): mes y anio de FIN del periodo (igual que Mexicali)."""
    m = re.search(r"PERIODO\s*FACTURADO:?\s*\d{1,2}\s*[A-Z]{3}\s*\d{2}\s*-\s*\d{1,2}\s*([A-Z]{3})\s*(\d{2})", texto.upper())
    if not m or m.group(1) not in _MES_ABR: return None
    return (2000 + int(m.group(2)), _MES_ABR[m.group(1)])

def _rpu_pdf(texto):
    m = re.search(r"NO\.?\s*DE\s*SERVICIO:?\s*(\d{12})", texto.upper())
    return m.group(1) if m else None

def _archivos(carpeta):
    """Archivos de la carpeta y sus subcarpetas (sin entrar a _duplicados_revisar)."""
    for f in carpeta.rglob("*"):
        if f.is_file() and "_duplicados_revisar" not in f.parts: yield f

def ordenar_cfe(solo_alias=None):
    """Copia al arbol nuevo (…\\04. - Recuperaciones\\01. - C.F.E\\<anio>\\CFE_AAAA_Mes) los recibos de CFE que estaban
    guardados a mano en carpetas viejas. Lee cada PDF (No. de servicio, PERIODO FACTURADO, Folio Fiscal) y su XML por UUID.
    Nunca mueve, borra ni sobrescribe: lo dudoso se reporta. Lo que ya existe (mismo UUID o mismo nombre) se omite."""
    srv = "CFE (ordenar existentes)"
    try:
        import pypdf  # noqa: F401
    except ImportError:
        R.alertas.append("Falta la librería pypdf para ordenar recibos existentes. En PowerShell: py -m pip install pypdf"); return
    alias_de = {r[0].split(" - ")[-1]: r[3] for r in CFE_RPUS}
    nombres = {r[0].split(" - ")[-1]: r[0] for r in CFE_RPUS}
    cache = {}
    for rpu, ruta_key, tpl, origenes in ORDENAR_CFE:
        if solo_alias and alias_de.get(rpu) != solo_alias: continue
        inm = nombres.get(rpu, rpu)
        destino_base = resolver_ruta(ruta_key)
        if destino_base is None:
            R.omit(inm, srv, "ruta no existe", str(BASE / RUTAS[ruta_key])); continue
        # UUID de lo que ya esta en el arbol nuevo
        ya = {}
        for f in _archivos(destino_base):
            if f.suffix.lower() == ".pdf" and _PATRON_CFE.match(f.stem):
                u = cache.get(f) or _uuid_pdf(_texto_pdf(f)); cache[f] = u
                if u: ya[u] = f
        copiados = 0
        for rel in origenes:
            origen = BASE / rel
            if not origen.is_dir(): continue
            xmls = {}
            for x in _archivos(origen):
                if x.suffix.lower() == ".xml":
                    u = _uuid_xml(x)
                    if u: xmls[u] = x
            for f in _archivos(origen):
                if f.suffix.lower() != ".pdf": continue
                txt = cache.get(("t", f))
                if txt is None: txt = _texto_pdf(f); cache[("t", f)] = txt
                if _rpu_pdf(txt) != rpu: continue                    # otro servicio u otro documento
                u = _uuid_pdf(txt); per = _periodo_cfe(txt)
                if u and u in ya: continue                            # ya esta en el arbol nuevo
                if not per:
                    R.omit(inm, srv, "requiere verificación", f"{f.name}: no se encontró 'PERIODO FACTURADO'; no se copió"); continue
                anio, mes = per
                nombre = tpl.format(y=anio, m=MESES[mes-1])
                d = destino_base / str(anio); d.mkdir(parents=True, exist_ok=True)
                nuevo = d / (nombre + ".pdf")
                if nuevo.exists() and nuevo.stat().st_size > 0:
                    if u and ya.get(u) != nuevo:
                        R.hall.append(f"{inm}: {f.name} y {anio}\\{nuevo.name} son del mismo periodo pero distinto Folio Fiscal (¿complementario?); no se sobrescribió")
                    continue
                shutil.copy2(str(f), str(nuevo)); copiados += 1
                if u: ya[u] = nuevo
                man_add(f"{ruta_key}|{nuevo.name}", nuevo)
                R.corr.append(f"{inm}: copiado {f.name} -> {anio}\\{nuevo.name}")
                x = xmls.get(u) if u else None
                if x is not None:
                    nx = nuevo.with_suffix(".xml")
                    if not nx.exists():
                        shutil.copy2(str(x), str(nx)); man_add(f"{ruta_key}|{nx.name}", nx)
                        R.corr.append(f"{inm}: copiado {x.name} -> {anio}\\{nx.name}")
        if copiados == 0:
            R.hall.append(f"{inm}: no había recibos viejos pendientes de copiar al árbol nuevo")

def preparar(crear=True):
    """v21: por defecto crea las carpetas de RUTAS que falten (solo si existe la carpeta del inmueble)."""
    global MAN
    REPORTES.mkdir(exist_ok=True)
    if crear and BASE.exists():
        for k,r in RUTAS.items():
            if resolver_ruta(k) is None:
                inmueble = BASE / re.split(r"[\\/]+", r)[0]
                if not inmueble.is_dir():
                    R.alertas.append(f"No existe la carpeta del inmueble {inmueble.name}; no se creó nada para '{k}'"); continue
                (BASE/r).mkdir(parents=True, exist_ok=True); R.corr.append(f"Carpeta creada: {BASE/r}")
    for k,r in RUTAS.items():
        if resolver_ruta(k) is None:
            R.omit(k, "(carpeta)", "ruta no existe", str(BASE/r)); R.hall.append(f"Ruta inexistente: {BASE/r}")
    MAN = cargar_manifiesto(); antes = len(MAN)
    MAN = [m for m in MAN if Path(m["ruta"]).exists()]
    if len(MAN) != antes: R.corr.append(f"Manifiesto: {antes-len(MAN)} entradas eliminadas (archivo ya no existe)")

def escribir_reporte():
    ahora = dt.datetime.now(); dur = int(time.time()-R.t0)
    L = [f"# Reporte de recibos - {ahora:%Y-%m-%d %H:%M} (script {VERSION})", "",
         f"Duración: {dur//60} min {dur%60} s. Servicios procesados: {len(R.servicios)}.", f"Raíz: {BASE}", "",
         "## 1. Recibos nuevos descargados"]
    if R.nuevos:
        L += ["| inmueble | servicio | periodo | archivo | ruta |","|---|---|---|---|---|"]
        L += [f"| {a} | {b} | {c} | {d} | {e} |" for a,b,c,d,e in R.nuevos]
        L += ["", f"Total de archivos nuevos: {len(R.nuevos)}"]
    else: L += ["No hubo recibos nuevos en esta corrida."]
    L += ["", "## 2. No descargados", "| inmueble | servicio | razón | detalle |", "|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {d} |" for a,b,c,d in R.no]
    L += ["", "## 3. Correcciones"] + ([f"- {x}" for x in R.corr] or ["- Ninguna"])
    L += ["", "## 4. Alertas"] + ([f"- {x}" for x in R.alertas] or ["- Ninguna"])
    L += ["", "## 5. Hallazgos"] + ([f"- {x}" for x in R.hall] or ["- Ninguno"])
    txt = "\n".join(L)
    f = REPORTES / f"Reporte_{ahora:%Y-%m-%d}.md"
    if f.exists(): f = REPORTES / f"Reporte_{ahora:%Y-%m-%d}_{ahora:%H%M}.md"
    f.write_text(txt, encoding="utf-8")
    MANIFIESTO.write_text(json.dumps(MAN, ensure_ascii=False, indent=1), encoding="utf-8")
    try: print("\n"+txt)
    except Exception: pass
    return f

# ---------------------------------------------------------------- PLATAFORMA: una corrida completa
PORTALES = ["CFE", "CESPM", "JMAS", "SADM", "TELMEX"]
CON_CREDENCIALES = ["CFE", "CESPM", "SADM", "TELMEX"]          # JMAS se consulta sin usuario
ALIAS_CFE = sorted({r[3] for r in CFE_RPUS})                   # MEXICALI, HPA, VALLE, HPI, JDDP, SL
INMUEBLES_CFE = {"MEXICALI": "Mexicali", "HPA": "HP Apodaca", "VALLE": "El Valle", "HPI": "HP Independencia",
                 "JDDP": "Juan de Dios Peza", "SL": "San Lorenzo"}

def reiniciar():
    """Deja el estado en blanco antes de cada corrida (la plataforma corre varias veces sin reiniciarse)."""
    global R, MAN, INICIO
    R = Reporte(); MAN = []; INICIO = dt.datetime.now(); _RUTAS_RESUELTAS.clear(); CANCELAR.clear()

def _resumen(estado, reporte=None, error=None, solo=None):
    dur = int(time.time() - R.t0)
    return {
        "estado": estado, "solo": solo, "base": str(BASE), "reporte": str(reporte) if reporte else None,
        "duracion_s": dur, "error": error, "version": VERSION,
        "nuevos": [dict(zip(("inmueble","servicio","periodo","archivo","ruta"), n)) for n in R.nuevos],
        "no": [dict(zip(("inmueble","servicio","razon","detalle"), n)) for n in R.no],
        "correcciones": list(R.corr), "alertas": list(R.alertas), "hallazgos": list(R.hall),
    }

def ejecutar(cred, solo=None, headless=False, base=None, navegador="msedge", no_crear=False,
             cespm_imprimir=False, diag=False, sin_portal=False, ordenar_viejos=False):
    """Una corrida completa, con la misma logica que main() del script v21.
    cred: {"CFE": {"usuario":..,"password":..}, "CESPM": {...}, ...}; los portales sin credenciales se omiten."""
    global DIAG, CESPM_OFICIAL, PW
    if base: fijar_base(base)
    reiniciar()
    DIAG = diag; CESPM_OFICIAL = not cespm_imprimir
    solo = solo.upper() if solo else None
    if solo and solo not in PORTALES + ALIAS_CFE:
        raise ValueError(f"Opción no válida: {solo}. Usa {', '.join(PORTALES + ALIAS_CFE)}.")
    cred = cred or {}
    emitir("corrida", estado="iniciada", solo=solo, base=str(BASE))
    latido("iniciado", solo=solo)                      # marca de vida desde el segundo 0
    reporte = None
    try:
        usar_portal = not sin_portal
        preparar(not no_crear)
        if usar_portal:
            with sync_playwright() as pw:
                PW = pw
                kw = dict(headless=headless, accept_downloads=True, viewport={"width":1400,"height":900})
                if navegador != "chromium": kw["channel"] = navegador      # navegador real: el Chromium de Playwright se cierra al descargar de CFE
                ctx = pw.chromium.launch_persistent_context(str(PERFIL) + "_" + navegador, **kw)
                R.hall.append(f"Navegador usado: {navegador} (perfil: perfil_navegador_{navegador})")
                guardia = ctx.new_page()          # pestaña ancla: si CFE cierra su ventana de descarga, el navegador NO se cierra
                if solo in ALIAS_CFE:             # un solo inmueble de CFE (recibo actual + historicos)
                    rpus_solo = [r for r in CFE_RPUS if r[3] == solo]
                    portales = [("CFE", lambda: portal_cfe(ctx, cred["CFE"], rpus=rpus_solo))]
                else:
                    portales = [("CFE", lambda: portal_cfe(ctx, cred["CFE"])),
                                ("CESPM", lambda: portal_cespm(ctx, cred["CESPM"])),
                                ("JMAS", lambda: portal_jmas(pw)),
                                ("SADM", lambda: portal_sadm(ctx, cred["SADM"])),
                                ("TELMEX", lambda: portal_telmex(ctx, cred["TELMEX"]))]
                for nombre, fn in portales:
                    if solo and solo != nombre and solo not in ALIAS_CFE: continue
                    revisar_cancelacion()
                    c = cred.get(nombre) or {}
                    if nombre in CON_CREDENCIALES and not (c.get("usuario") and c.get("password")):
                        R.omit(nombre, "(portal)", "sin credenciales", "No se capturaron usuario y contraseña en el acceso")
                        emitir("portal", nombre=nombre, estado="omitido"); continue
                    emitir("portal", nombre=nombre, estado="inicio")
                    try: log("Portal", nombre); fn()
                    except PWTimeout as e: R.omit(nombre,"(portal)","portal no responde",str(e)[:150])
                    except Exception as e: R.omit(nombre,"(portal)","error",str(e)[:200])
                    emitir("portal", nombre=nombre, estado="fin")
                    if len(ctx.pages) == 0 and nombre != "JMAS":
                        try: ctx.new_page().close()
                        except Exception:
                            R.alertas.append("El navegador se cerró durante la corrida (no cierres la ventana del navegador). Se abortaron los portales restantes.")
                            break
                try: ctx.close()
                except Exception: pass
        # v21: el arbol nuevo se llena SOLO con descargas del portal (no se copian recibos viejos).
        if ordenar_viejos:
            try: log("Copiando recibos CFE viejos al árbol nuevo (ordenar recibos viejos)"); ordenar_cfe(solo if solo in ALIAS_CFE else None)
            except Exception as e: R.omit("CFE", "CFE (ordenar existentes)", "error", str(e)[:200])
        shutil.rmtree(TMP, ignore_errors=True)
        reporte = escribir_reporte()
        hay_alertas = any(c in RAZONES_ALERTA for _, _, c, _ in R.no) or bool(R.alertas)
        estado = "con_alertas" if hay_alertas else "ok"
        latido(estado, solo=solo)
        res = _resumen(estado, reporte, solo=solo)
    except Cancelado:
        R.alertas.append("Corrida detenida por el usuario desde la plataforma.")
        shutil.rmtree(TMP, ignore_errors=True)
        try: reporte = escribir_reporte()
        except Exception: pass
        latido("cancelado", solo=solo)
        res = _resumen("cancelado", reporte, solo=solo)
    except BaseException:
        err = traceback.format_exc()[-2000:]
        latido("error_fatal", error_fatal=err, solo=solo)
        res = _resumen("error_fatal", reporte, error=err, solo=solo)
    finally:
        PW = None
    emitir("corrida", estado=res["estado"])
    return res

def main():
    """Uso por linea de comandos, igual que el script v21 (credenciales en credenciales.json junto a este archivo)."""
    ap = argparse.ArgumentParser(); ap.add_argument("--headless", action="store_true"); ap.add_argument("--solo")
    ap.add_argument("--base", help="Raiz alterna (p. ej. carpeta del Escritorio con la misma estructura de 01. - Inmuebles)")
    ap.add_argument("--navegador", choices=["msedge","chrome","chromium"], default="msedge", help="msedge (default, ya viene en Windows), chrome o chromium de Playwright")
    ap.add_argument("--crear-rutas", action="store_true", help="(ya es el comportamiento normal en v21; se conserva por compatibilidad)")
    ap.add_argument("--no-crear", action="store_true", help="No crear carpetas faltantes (solo reportarlas)")
    ap.add_argument("--cespm-imprimir", action="store_true", help="CESPM: imprimir la pantalla a PDF en lugar del aviso oficial (no recomendado)")
    ap.add_argument("--diag", action="store_true", help="Guarda capturas/HTML del portal para calibrar selectores")
    ap.add_argument("--sin-portal", action="store_true", help="No entra a ningun portal (solo prepara carpetas / --ordenar-viejos)")
    ap.add_argument("--ordenar-viejos", action="store_true", help="(opcional, apagado) copia recibos viejos al arbol nuevo; por defecto NO se hace")
    a = ap.parse_args()
    solo = a.solo.upper() if a.solo else None
    if solo and solo not in PORTALES + ALIAS_CFE:
        ap.error(f"--solo {a.solo}: opción no válida. Usa {', '.join(PORTALES + ALIAS_CFE)}.")
    cred = json.loads((HERE/"credenciales.json").read_text(encoding="utf-8")) if not a.sin_portal else {}
    res = ejecutar(cred, solo=solo, headless=a.headless, base=a.base, navegador=a.navegador, no_crear=a.no_crear,
                   cespm_imprimir=a.cespm_imprimir, diag=a.diag, sin_portal=a.sin_portal, ordenar_viejos=a.ordenar_viejos)
    if res["estado"] == "error_fatal":
        print(res["error"]); raise SystemExit(1)

if __name__ == "__main__":
    main()
