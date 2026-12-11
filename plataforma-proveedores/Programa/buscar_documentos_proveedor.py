# -*- coding: utf-8 -*-
"""
Buscar documentos de proveedor (version Python)
------------------------------------------------
Hace lo mismo que el flujo de Power Automate, pero desde Outlook de escritorio:

1. Le das uno o varios correos de proveedores.
2. Busca en Bandeja de entrada y Elementos enviados (y sus subcarpetas)
   los correos de/para ese proveedor que traen adjuntos.
3. Guarda los adjuntos (todos, o solo PDF/XML segun DESCARGAR_TODO),
   clasificados por proyecto segun palabras clave en el asunto, cuerpo o
   nombre del archivo, en el año y mes en que se ENVIO el correo:

   Prueba_Proveedores/<Proyecto>/<correo proveedor>/<año>/<mes>/archivo.pdf

4. Si un adjunto es ZIP, lo guarda y ademas extrae todo su contenido
   (incluidos ZIP dentro de ZIP) en la misma carpeta.
5. No duplica archivos: si ya existe el mismo archivo, no lo vuelve a guardar.
6. Deja un registro (registro.csv) con todo lo que guardo.

BUSQUEDAS ESPECIALES (busquedas_especiales.txt), por ejemplo EL VALLE - FIDEICOMISO 5481:
   Busca correos de/para ciertas cuentas que mencionen palabras clave (asunto,
   cuerpo, nombre de adjuntos o la conversacion) y guarda sus adjuntos en:

   <CARPETA DE LA BUSQUEDA>/<año>/<01 - ENERO>/archivo.pdf

   con su propio registro.csv dentro de esa carpeta.

Al iniciar, el script pregunta: 1) Proveedores, 2) Busquedas especiales, 3) Ambas.

Requisitos (una sola vez):
    pip install pywin32

Uso:
    python buscar_documentos_proveedor.py
    (te pide los correos; puedes poner varios separados por coma)

    o crea un archivo "proveedores.txt" junto al script con un correo por linea
    y el script los toma de ahi.
"""

import configparser
import shutil
import csv
import hashlib
import json
import os
import re
import sys
import unicodedata
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

try:
    import win32com.client
except ImportError:
    if getattr(sys, "frozen", False) or __name__ != "__main__":
        raise  # la interfaz muestra el error
    print("Falta pywin32. Instalalo con:  pip install pywin32")
    input("Enter para salir...")
    sys.exit(1)


# ======================= CONFIGURACION =======================

# Naves y las palabras clave que las identifican (en minusculas, sin acentos).
# Agrega mas naves o palabras clave (contratos, calles, abreviaturas...).
NAVES = {
    "Huinala": ["huinala"],
    "Independencia": ["independencia"],
}
CARPETA_SIN_NAVE = "Por revisar"

# True = guarda TODOS los adjuntos (PDF, XML, ZIP, Excel, imagenes...).
# False = guarda solo las extensiones de EXTENSIONES.
# (Las imagenes incrustadas en el cuerpo/firma nunca se guardan.)
DESCARGAR_TODO = True

# Extensiones que se guardan cuando DESCARGAR_TODO = False
EXTENSIONES = (".pdf", ".xml", ".zip")

# Descomprimir los ZIP y guardar su contenido en la misma carpeta
DESCOMPRIMIR_ZIP = True
# Profundidad maxima de ZIP dentro de ZIP
MAX_NIVEL_ZIP = 3

# Buzon de Outlook donde buscar. Debe estar agregado en tu Outlook de escritorio
# (como cuenta o como buzon compartido). Pon None para usar el buzon principal.
# La ventana lo elige de la lista de buzones de Outlook y lo guarda en buzon.txt.
BUZON = None

# Que tan atras buscar (dias). None = todo el historial (todos los correos).
DIAS_ATRAS = None

# Solo estos años (ej. [2023, 2024]). None = todos los años.
AÑOS = None

# Buscar tambien en subcarpetas de Bandeja de entrada / Enviados
INCLUIR_SUBCARPETAS = True

# Recorrer TODAS las carpetas del buzon (no solo Bandeja de entrada y Enviados).
# Util si los correos estan en carpetas creadas fuera de la Bandeja de entrada.
BUSCAR_EN_TODO_EL_BUZON = True

# Carpetas que se saltan al recorrer todo el buzon (minusculas, sin acentos)
CARPETAS_EXCLUIDAS = {
    "elementos eliminados", "deleted items", "correo no deseado", "junk email",
    "bandeja de salida", "outbox", "borradores", "drafts",
    "historial de conversaciones", "conversation history",
    "problemas de sincronizacion", "sync issues", "fuentes rss", "rss feeds",
}

# Buscar tambien en la carpeta "Archivo" del buzon y en su "Archivo en linea"
# (ahi suelen quedar los correos de años anteriores).
INCLUIR_ARCHIVO = True

# Carpeta donde se guarda todo. Por defecto: tu OneDrive de Meor.
# Si quieres otra ruta, ponla aqui, por ejemplo:
# CARPETA_DESTINO = r"C:\Users\<usuario>\Desktop\Prueba_Proveedores"
CARPETA_DESTINO = None

# Opciones 4 y 5: True = <carpeta>/Proveedores|Clientes/<Empresa>/...
#                 False = <carpeta>/<Empresa>/... (todo junto, como en "base de datos")
SEPARAR_POR_TIPO = False

# Excel con la base de datos de proveedores (junto al script). Se usa para poner
# la razon social correcta a cada correo (por correo electronico o por RFC de las facturas XML).
BASE_DATOS_EXCEL = "Base_de_datos_proveedores.xlsx"

# ============================================================

OL_INBOX = 6
OL_SENT = 5
OL_MAIL_CLASS = 43
PR_ATTACHMENT_HIDDEN = "http://schemas.microsoft.com/mapi/proptag/0x7FFE000B"
PR_SMTP_ADDRESS = "http://schemas.microsoft.com/mapi/proptag/0x39FE001E"


ERRORES = []


class Cancelado(Exception):
    """Se pidio detener el proceso desde la interfaz."""


CANCELAR = {"activo": False}


def revisar_cancelacion():
    if CANCELAR["activo"]:
        raise Cancelado("Proceso detenido por el usuario")


def carpeta_datos() -> Path:
    """Carpeta donde se guardan los datos (carpetas de empresas, catalogo, Excel).
    Si el programa esta dentro de una subcarpeta 'Programa', los datos van en la
    carpeta de arriba (ej. base de datos/Programa -> base de datos)."""
    programa = junto_al_programa("x").parent
    return programa.parent if programa.name.lower() == "programa" else programa


def ruta_excel() -> Path:
    """Base de datos de Excel: en la carpeta de datos (o junto al programa)."""
    for ruta in (carpeta_datos() / BASE_DATOS_EXCEL, junto_al_programa(BASE_DATOS_EXCEL)):
        if ruta.exists():
            return ruta
    return carpeta_datos() / BASE_DATOS_EXCEL


def junto_al_programa(nombre: str) -> Path:
    """Archivo junto al script (.py) o junto al .exe si se convirtio con PyInstaller."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).with_name(nombre)
    return Path(__file__).with_name(nombre)


def carpeta_destino() -> Path:
    """Carpeta de la opcion 1. Por defecto: 'Prueba_Proveedores' junto al programa,
    asi todo queda en la misma carpeta que el script."""
    if CARPETA_DESTINO:
        return Path(CARPETA_DESTINO)
    return carpeta_datos() / "Prueba_Proveedores"


def normalizar(texto: str) -> str:
    """Minusculas y sin acentos, para comparar palabras clave."""
    texto = (texto or "").lower()
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def cargar_proyectos() -> dict:
    """Lee proyectos.txt (junto al script). Formato por linea:
    Nombre del proyecto: palabra clave 1, palabra clave 2
    Si no existe o esta vacio, usa NAVES de la configuracion."""
    archivo = junto_al_programa("proyectos.txt")
    if not archivo.exists():
        return NAVES
    proyectos = {}
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or ":" not in linea:
            continue
        nombre, claves = linea.split(":", 1)
        claves = [c.strip() for c in claves.split(",") if c.strip()]
        if nombre.strip() and claves:
            proyectos[nombre.strip()] = claves
    return proyectos or NAVES


def detectar_nave(*textos: str) -> str:
    contenido = normalizar(" ".join(t or "" for t in textos))
    for nave, claves in NAVES.items():
        if any(normalizar(c) in contenido for c in claves):
            return nave
    return CARPETA_SIN_NAVE


def limpiar_nombre(nombre: str) -> str:
    """Quita caracteres que Windows no permite en nombres de archivo/carpeta."""
    for c in '<>:"/\\|?*':
        nombre = nombre.replace(c, "_")
    return nombre.strip().rstrip(".") or "sin_nombre"


def smtp_de_address_entry(entry) -> str:
    """Devuelve el correo SMTP real (resuelve direcciones internas de Exchange)."""
    if entry is None:
        return ""
    try:
        if entry.Type == "EX":
            usuario = entry.GetExchangeUser()
            if usuario is not None:
                return (usuario.PrimarySmtpAddress or "").lower()
            return (entry.PropertyAccessor.GetProperty(PR_SMTP_ADDRESS) or "").lower()
        return (entry.Address or "").lower()
    except Exception:
        return ""


def remitente(mail) -> str:
    try:
        if mail.SenderEmailType == "EX":
            return smtp_de_address_entry(mail.Sender)
        return (mail.SenderEmailAddress or "").lower()
    except Exception:
        return ""


def destinatarios(mail) -> set:
    correos = set()
    try:
        for r in mail.Recipients:
            correo = smtp_de_address_entry(r.AddressEntry) or (r.Address or "").lower()
            if correo:
                correos.add(correo)
    except Exception:
        pass
    return correos


def es_incrustado(adjunto) -> bool:
    try:
        return bool(adjunto.PropertyAccessor.GetProperty(PR_ATTACHMENT_HIDDEN))
    except Exception:
        return False


def recorrer_carpetas(carpeta):
    yield carpeta
    if INCLUIR_SUBCARPETAS:
        for sub in carpeta.Folders:
            yield from recorrer_carpetas(sub)


def recorrer_buzon(carpeta):
    """Todas las carpetas de correo bajo 'carpeta', saltando eliminados, no deseado, etc."""
    try:
        if normalizar(carpeta.Name) in CARPETAS_EXCLUIDAS:
            return
    except Exception:
        pass
    try:
        es_correo = carpeta.DefaultItemType == 0  # 0 = carpeta de correo
    except Exception:
        es_correo = True
    if es_correo:
        yield carpeta
    try:
        subcarpetas = list(carpeta.Folders)
    except Exception:
        subcarpetas = []
    for sub in subcarpetas:
        yield from recorrer_buzon(sub)


def correos_con_adjuntos(carpeta, campo_fecha: str, desde):
    """Correos con adjuntos de la carpeta, del mas nuevo al mas viejo."""
    items = carpeta.Items.Restrict('@SQL="urn:schemas:httpmail:hasattachment" = 1')
    items.Sort(f"[{campo_fecha}]", True)
    item = items.GetFirst()
    while item is not None:
        revisar_cancelacion()
        try:
            if item.Class == OL_MAIL_CLASS:
                fecha = getattr(item, campo_fecha)
                fecha_simple = datetime(fecha.year, fecha.month, fecha.day)
                if AÑOS and fecha.year not in AÑOS:
                    pass
                elif not desde or fecha_simple >= desde:
                    yield item, fecha
        except Exception as e:
            ERRORES.append(str(e))
        item = items.GetNext()


def ruta_libre(ruta: Path, tamano: int):
    """Si ya existe el mismo archivo (mismo tamaño) devuelve None para no duplicar.
    Si existe uno distinto con el mismo nombre, agrega (1), (2)..."""
    nueva, _ = ruta_o_existente(ruta, tamano)
    return nueva


def ruta_o_existente(ruta: Path, tamano: int):
    """Devuelve (ruta_nueva, None) si hay que guardar, o (None, ruta_existente)
    si el mismo archivo (mismo nombre base y tamaño) ya esta guardado."""
    if not ruta.exists():
        return ruta, None
    if ruta.stat().st_size == tamano:
        return None, ruta
    n = 1
    while True:
        candidata = ruta.with_name(f"{ruta.stem} ({n}){ruta.suffix}")
        if not candidata.exists():
            return candidata, None
        if candidata.stat().st_size == tamano:
            return None, candidata
        n += 1


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def guardar_adjunto_sin_duplicar(adjunto, ruta: Path):
    """Guarda el adjunto en un temporal y lo compara (tamaño + contenido) con los
    archivos del mismo nombre ya guardados: 'archivo.pdf', 'archivo (1).pdf'...
    Devuelve (ruta_final, es_nuevo)."""
    temporal = ruta.with_name(f".tmp_{os.getpid()}_{ruta.name}")
    adjunto.SaveAsFile(str(temporal))
    tamano = temporal.stat().st_size
    huella_tmp = None
    candidata, n = ruta, 0
    while candidata.exists():
        if candidata.stat().st_size == tamano:
            huella_tmp = huella_tmp or huella(temporal)
            if huella(candidata) == huella_tmp:
                temporal.unlink()
                return candidata, False
        n += 1
        candidata = ruta.with_name(f"{ruta.stem} ({n}){ruta.suffix}")
    temporal.replace(candidata)
    return candidata, True


def debe_guardarse(nombre: str) -> bool:
    return DESCARGAR_TODO or nombre.lower().endswith(EXTENSIONES)


def nombre_en_zip(info: zipfile.ZipInfo) -> str:
    """Nombre del archivo dentro del ZIP, corrigiendo acentos mal codificados."""
    nombre = info.filename
    if not info.flag_bits & 0x800:  # el ZIP no marco el nombre como UTF-8
        try:
            crudo = nombre.encode("cp437")
            try:
                nombre = crudo.decode("utf-8")
            except UnicodeDecodeError:
                nombre = crudo.decode("cp850")
        except UnicodeEncodeError:
            pass
    return nombre.replace("\\", "/").split("/")[-1]  # solo el nombre, sin subcarpetas


def extraer_zip(ruta_zip: Path, carpeta: Path, nivel: int = 1):
    """Extrae todo el contenido del ZIP en 'carpeta' (sin duplicar).
    Devuelve (lista de (nombre, ruta) guardados, repetidos, errores)."""
    guardados, repetidos, errores = [], 0, []
    try:
        with zipfile.ZipFile(ruta_zip) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                nombre = nombre_en_zip(info)
                if (not nombre or nombre.startswith("._") or "__MACOSX" in info.filename
                        or nombre.lower() in ("thumbs.db", ".ds_store")):
                    continue
                destino, existente = ruta_o_existente(carpeta / limpiar_nombre(nombre), info.file_size)
                if destino is None:
                    repetidos += 1
                    final = existente
                else:
                    try:
                        with zf.open(info) as origen, open(destino, "wb") as salida:
                            while True:
                                bloque = origen.read(1024 * 1024)
                                if not bloque:
                                    break
                                salida.write(bloque)
                    except RuntimeError as e:  # ZIP con contraseña
                        errores.append(f"{ruta_zip.name} > {nombre}: protegido con contraseña ({e})")
                        if destino.exists():
                            destino.unlink()
                        continue
                    guardados.append((nombre, destino))
                    final = destino
                # ZIP dentro de ZIP
                if final.suffix.lower() == ".zip" and nivel < MAX_NIVEL_ZIP:
                    g, r, e = extraer_zip(final, carpeta, nivel + 1)
                    guardados += g
                    repetidos += r
                    errores += e
    except zipfile.BadZipFile:
        errores.append(f"{ruta_zip.name}: el ZIP esta dañado o no es un ZIP valido")
    except Exception as e:
        errores.append(f"{ruta_zip.name}: {e}")
    return guardados, repetidos, errores


def listar_buzones(abrir_outlook: bool = True):
    """Nombres de los buzones (cuentas) que tiene el Outlook de escritorio.
    Sin archivos en linea ni carpetas publicas. None si Outlook no esta abierto
    y abrir_outlook es False."""
    try:
        app = win32com.client.GetActiveObject("Outlook.Application")
    except Exception:
        if not abrir_outlook:
            return None
        app = win32com.client.Dispatch("Outlook.Application")   # si falla, el error llega a la ventana
    nombres = []
    for store in app.GetNamespace("MAPI").Stores:
        try:
            nombre = store.DisplayName
            n = normalizar(nombre)
            if "archiv" in n or "public" in n:
                continue
            store.GetDefaultFolder(OL_INBOX)   # solo buzones con Bandeja de entrada
        except Exception:
            continue
        if nombre and nombre not in nombres:
            nombres.append(nombre)
    return nombres


def carpetas_del_buzon(outlook):
    """Devuelve (Bandeja de entrada, Elementos enviados) del buzon configurado."""
    if not BUZON:
        return outlook.GetDefaultFolder(OL_INBOX), outlook.GetDefaultFolder(OL_SENT)

    buscado = BUZON.lower().strip()
    # 1) Buzon agregado como cuenta o buzon adicional en Outlook
    #    (primero el nombre exacto, luego uno que lo contenga; nunca el archivo en linea)
    tiendas = []
    for store in outlook.Stores:
        try:
            tiendas.append((store, (store.DisplayName or "").lower().strip()))
        except Exception:
            continue
    candidatos = [st for st, n in tiendas if n == buscado] + \
                 [st for st, n in tiendas if n != buscado and buscado in n and "archiv" not in normalizar(n)]
    for store in candidatos:
        try:
            entrada, enviados = store.GetDefaultFolder(OL_INBOX), store.GetDefaultFolder(OL_SENT)
        except Exception:
            continue
        print(f"Usando el buzon: {store.DisplayName}")
        return entrada, enviados

    # 2) Buzon compartido al que tienes permisos
    try:
        destinatario = outlook.CreateRecipient(BUZON)
        destinatario.Resolve()
        if destinatario.Resolved:
            print(f"Usando el buzon compartido: {BUZON}")
            return (outlook.GetSharedDefaultFolder(destinatario, OL_INBOX),
                    outlook.GetSharedDefaultFolder(destinatario, OL_SENT))
    except Exception:
        pass

    disponibles = []
    for store in outlook.Stores:
        try:
            disponibles.append(store.DisplayName)
        except Exception:
            pass
    raise RuntimeError(
        f"No encontre el buzon {BUZON} en tu Outlook.\n"
        f"Buzones disponibles: {', '.join(disponibles)}\n"
        "Agregalo en Outlook (Archivo > Agregar cuenta) o cambia BUZON en la configuracion.")


# Nombre de carpeta para cada proveedor (correo -> nombre). Se llena desde
# proveedores.txt con lineas tipo:  correo@dominio.com = Nombre de la carpeta
ALIAS = {}


def carpeta_proveedor(correo: str) -> str:
    return limpiar_nombre(ALIAS.get(correo, correo))


def carpetas_de_archivo(outlook, inbox, solo_en_linea: bool = False) -> list:
    """Carpeta 'Archivo'/'Archive' del buzon y el 'Archivo en linea' (Online Archive)."""
    encontradas = []
    # 1) Carpeta Archivo dentro del mismo buzon
    if not solo_en_linea:
        try:
            raiz = inbox.Parent
            for carpeta in raiz.Folders:
                if normalizar(carpeta.Name) in ("archivo", "archive", "archivar"):
                    encontradas.append(carpeta)
        except Exception:
            pass
    # 2) Archivo en linea del buzon (aparece como otro buzon en Outlook)
    buscado = (BUZON or "").lower()
    for store in outlook.Stores:
        try:
            nombre = normalizar(store.DisplayName)
            if "archiv" in nombre and (not buscado or buscado in nombre):
                encontradas.append(store.GetRootFolder())
        except Exception:
            pass
    return encontradas


ENCABEZADO_NOMBRES = """# NOMBRES DE PROVEEDORES / CLIENTES
# Nombre de la carpeta para cada correo o dominio:
#   correo@dominio.com = Nombre       -> para esa persona
#   @dominio.com       = Nombre       -> para todos los de esa empresa
# Si un correo no tiene nombre, el script usa el nombre con el que aparece en
# Outlook y lo agrega aqui abajo. Corrige los que quieras: la proxima vez que
# corras el script, las carpetas se renombran solas.
"""


def clave_nombre(clave: str) -> str:
    clave = clave.lower().strip()
    return clave if "@" in clave else "@" + clave


def cargar_nombres():
    """Carga los nombres de proveedores.txt (correo = Nombre) y de nombres.txt,
    y la base de datos de Excel."""
    cargar_base_datos()
    for archivo in (junto_al_programa("proveedores.txt"), junto_al_programa("nombres.txt")):
        if not archivo.exists():
            continue
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea.startswith("#") or "=" not in linea:
                continue
            clave, _, nombre = linea.partition("=")
            if "@" in clave and nombre.strip():
                ALIAS[clave.strip().lower()] = nombre.strip()


def registrar_nombre(clave: str, nombre: str):
    """Guarda/actualiza 'clave = nombre' en nombres.txt."""
    clave = clave_nombre(clave)
    ALIAS[clave] = nombre
    archivo = junto_al_programa("nombres.txt")
    lineas = archivo.read_text(encoding="utf-8").splitlines() if archivo.exists() else \
        ENCABEZADO_NOMBRES.strip().splitlines() + [""]
    for i, linea in enumerate(lineas):
        if not linea.strip().startswith("#") and linea.partition("=")[0].strip().lower() == clave:
            lineas[i] = f"{clave} = {nombre}"
            break
    else:
        lineas.append(f"{clave} = {nombre}")
    try:
        archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    except Exception as e:
        print(f"   ! No se pudo actualizar nombres.txt: {e}")


def nombre_visible(mail, correo: str) -> str:
    """Nombre con el que aparece 'correo' en el correo (De/Para), sin el correo."""
    nombre = ""
    try:
        if remitente(mail) == correo:
            nombre = mail.SenderName or ""
        else:
            for r in mail.Recipients:
                if (r.Address or "").lower() == correo:
                    nombre = r.Name or ""
                    break
    except Exception:
        pass
    nombre = nombre.strip().strip("'\"").strip()
    if not nombre or "@" in nombre:
        return ""
    return nombre.title() if nombre.islower() else nombre


BD_CORREOS, BD_DOMINIOS, BD_RFC = {}, {}, {}


BD_FILAS = []   # filas del Excel: {"fiso","nombre","rfc","telefono","correo","correos":[...]}


def normalizar_correo(correo: str) -> str:
    return (correo or "").strip().strip("<>;,").lower()


def correos_en_texto(texto) -> list:
    """Todos los correos de un texto (separados por coma, punto y coma, espacio o salto de linea),
    en minusculas, sin espacios y sin repetidos."""
    vistos = []
    for c in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", str(texto or "").lower()):
        c = normalizar_correo(c)
        if c not in vistos:
            vistos.append(c)
    return vistos


def cargar_base_datos():
    """Lee el Excel de la base de datos (una fila por proveedor y FISO)."""
    archivo = ruta_excel()
    if not archivo.exists() or BD_FILAS:
        return
    try:
        import base_datos_excel as bdx
        filas = bdx.leer(archivo)
    except ImportError as e:
        print(f"Aviso: para leer {BASE_DATOS_EXCEL} instala openpyxl:  py -m pip install openpyxl  ({e})")
        return
    except Exception as e:
        print(f"Aviso: no se pudo leer {BASE_DATOS_EXCEL}: {e}")
        return
    for f in filas:
        if not f.get("nombre"):
            continue
        f["rfc"] = (f.get("rfc") or "").strip().upper()
        f["fiso"] = (f.get("fiso") or "").strip()
        f["correos"] = correos_en_texto(f.get("correo"))
        BD_FILAS.append(f)
        if f["rfc"]:
            BD_RFC.setdefault(f["rfc"], f["nombre"])
        for correo in f["correos"]:
            BD_CORREOS.setdefault(correo, f["nombre"])
            if dominio_de(correo) not in DOMINIOS_PUBLICOS:
                BD_DOMINIOS.setdefault(dominio_de(correo), f["nombre"])
    print(f"Base de datos: {len(BD_FILAS)} registros, {len(BD_RFC)} RFC y {len(BD_CORREOS)} correos "
          f"de {BASE_DATOS_EXCEL}")


def recargar_base_datos():
    """Olvida la base de datos cargada para que se vuelva a leer el Excel (tras editarlo)."""
    BD_CORREOS.clear()
    BD_DOMINIOS.clear()
    BD_RFC.clear()
    BD_FILAS.clear()
    _CACHE_FACTURAS.clear()


_CACHE_FACTURAS = {}


def rfc_de_facturas(mail) -> list:
    """(rfc_emisor, nombre_emisor, rfc_receptor, nombre_receptor) de las facturas XML del correo."""
    try:
        llave = mail.EntryID
    except Exception:
        llave = None
    if llave and llave in _CACHE_FACTURAS:
        return _CACHE_FACTURAS[llave]
    resultados = _leer_facturas(mail)
    if llave:
        _CACHE_FACTURAS[llave] = resultados
    return resultados


def _leer_facturas(mail) -> list:
    import tempfile
    resultados = []
    try:
        adjuntos = [a for a in mail.Attachments if (a.FileName or "").lower().endswith(".xml")]
    except Exception:
        return resultados
    for a in adjuntos[:3]:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                ruta = Path(tmp) / "factura.xml"
                a.SaveAsFile(str(ruta))
                texto = ruta.read_bytes()[:200000].decode("utf-8", errors="ignore")
            emisor = re.search(r"<(?:\w+:)?Emisor\b[^>]*>", texto)
            receptor = re.search(r"<(?:\w+:)?Receptor\b[^>]*>", texto)
            def dato(nodo, campo):
                m = re.search(campo + r'="([^"]*)"', nodo.group(0)) if nodo else None
                return m.group(1).strip() if m else ""
            if emisor:
                resultados.append((dato(emisor, "Rfc").upper(), dato(emisor, "Nombre"),
                                   dato(receptor, "Rfc").upper(), dato(receptor, "Nombre")))
        except Exception:
            pass
    return resultados


def nombre_de(contraparte: str, mail, clave: str, aprender: bool = True) -> str:
    """Nombre para la carpeta: el de nombres.txt/proveedores.txt; si no hay,
    el nombre con el que aparece en Outlook (y lo anota en nombres.txt)."""
    contraparte = contraparte.lower()
    dominio = dominio_de(contraparte)
    for k in (contraparte, clave_nombre(clave), "@" + dominio):
        if k in ALIAS and (k == contraparte or dominio not in DOMINIOS_PUBLICOS):
            return ALIAS[k]
    # 1) Base de datos (Excel): por correo o por dominio
    nombre = BD_CORREOS.get(contraparte) or (BD_DOMINIOS.get(dominio) if dominio not in DOMINIOS_PUBLICOS else "")
    # 2) RFC de las facturas XML del correo
    if not nombre and mail is not None:
        for rfc_e, nom_e, rfc_r, nom_r in rfc_de_facturas(mail):
            if rfc_e in BD_RFC:
                nombre = BD_RFC[rfc_e]
            elif rfc_r in BD_RFC:
                nombre = BD_RFC[rfc_r]
            elif nom_e and remitente(mail) == contraparte:
                nombre = nom_e  # razon social oficial de quien factura
            if nombre:
                break
    # 3) Nombre con el que aparece en Outlook
    if not nombre and mail is not None:
        nombre = nombre_visible(mail, contraparte)
    if not nombre:
        return clave
    if aprender:
        registrar_nombre(clave, nombre)
        print(f"   Nombre nuevo: {clave_nombre(clave)} = {nombre}  (anotado en nombres.txt)")
    return nombre


# ==================== ORDEN DE LA CARPETA DE DATOS ====================

CARPETA_SISTEMA = "_sistema"
ARCHIVOS_DEL_PROGRAMA = ["buscar_documentos_proveedor.py", "interfaz.py", "base_datos_excel.py",
                         "nombres.txt", "proveedores.txt", "proyectos.txt", "revisar.txt",
                         "busquedas_especiales.txt", "ultima_carpeta.txt", "buzon.txt", "crear_exe.bat",
                         "Abrir Buscar Documentos.bat", "Organizar carpeta.bat", "error_interfaz.txt"]


def ruta_sistema(base: Path, nombre: str) -> Path:
    """Archivos internos (estado, indices) van en <base>/_sistema/. Si estaban sueltos
    en la carpeta de datos (version anterior), se mueven ahi."""
    carpeta = Path(base) / CARPETA_SISTEMA
    carpeta.mkdir(parents=True, exist_ok=True)
    nuevo, viejo = carpeta / nombre, Path(base) / nombre
    if viejo.exists() and not nuevo.exists():
        try:
            viejo.replace(nuevo)
        except Exception:
            return viejo
    return nuevo


def organizar_carpeta_datos(base=None):
    """Deja la carpeta de datos ordenada:
    - copias viejas del programa -> Programa/_versiones_anteriores
    - archivos internos y respaldos del Excel -> _sistema
    - carpetas de proveedores -> 'RAZON SOCIAL - FISO N' (sin dividir documentos)"""
    base = Path(base) if base else carpeta_datos()
    programa = junto_al_programa("x").parent
    print(f"Organizando: {base}\n")

    # 1) Copias viejas del programa sueltas en la carpeta de datos
    if programa != base:
        anteriores = programa / "_versiones_anteriores"
        movidos = 0
        for nombre in ARCHIVOS_DEL_PROGRAMA:
            viejo = base / nombre
            if viejo.is_file():
                anteriores.mkdir(exist_ok=True)
                destino = anteriores / nombre
                n = 1
                while destino.exists():
                    destino = anteriores / f"{Path(nombre).stem} ({n}){Path(nombre).suffix}"
                    n += 1
                viejo.replace(destino)
                movidos += 1
        if movidos:
            print(f"   Copias viejas del programa movidas a Programa\\_versiones_anteriores: {movidos}")
        cache = base / "__pycache__"
        if cache.is_dir():
            shutil.rmtree(cache, ignore_errors=True)

    # 2) Archivos internos y respaldos del Excel -> _sistema
    for nombre in ("_revisados.json", "_clasificacion.json", "_carpetas.json", "_huellas.json"):
        if (base / nombre).exists():
            ruta_sistema(base, nombre)
            print(f"   {nombre} -> {CARPETA_SISTEMA}")
    viejos_resp = base / "_respaldos"
    if viejos_resp.is_dir():
        destino = base / CARPETA_SISTEMA / "respaldos_excel"
        destino.mkdir(parents=True, exist_ok=True)
        for archivo in viejos_resp.iterdir():
            if archivo.is_file() and not (destino / archivo.name).exists():
                archivo.replace(destino / archivo.name)
        try:
            viejos_resp.rmdir()
            print(f"   _respaldos -> {CARPETA_SISTEMA}\\respaldos_excel")
        except OSError:
            pass

    # 3) Carpetas de proveedores con el formato 'RAZON SOCIAL - FISO N'
    recargar_base_datos()
    cargar_nombres()
    ruta_clasif = ruta_sistema(base, "_clasificacion.json")
    clasificacion = leer_json(ruta_clasif, {})
    indice = IndiceDocumentos(base)
    reorganizar_carpetas(base, clasificacion, indice)
    indice.guardar()
    escribir_json(ruta_clasif, clasificacion)

    print("\nCarpeta ordenada:")
    for elemento in sorted(base.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if elemento.name == CARPETA_SISTEMA:
            print(f"   [carpeta] {elemento.name}   (archivos internos, no tocar)")
        elif elemento.is_dir():
            print(f"   [carpeta] {elemento.name}")
        else:
            print(f"   {elemento.name}")


# ==================== IDENTIDAD DEL PROVEEDOR Y CARPETAS ====================

def _orden_fiso(f):
    return (0, int(f)) if str(f).isdigit() else (1, str(f))


def ficha_proveedor(rfc: str = "", correo: str = ""):
    """Ficha del proveedor en la base de datos. Se busca en este orden:
    1) RFC  2) correo exacto  3) dominio de la empresa (no gmail/hotmail...).
    Devuelve {"rfc","nombre","fisos","correos"} o None."""
    rfc = (rfc or "").strip().upper()
    filas = [f for f in BD_FILAS if rfc and f["rfc"] == rfc]
    if not filas and correo:
        correo = normalizar_correo(correo)
        filas = [f for f in BD_FILAS if correo in f["correos"]]
        dom = dominio_de(correo)
        if not filas and dom and dom not in DOMINIOS_PUBLICOS and dom != DOMINIO_INTERNO:
            filas = [f for f in BD_FILAS if any(dominio_de(c) == dom for c in f["correos"])]
        if filas and filas[0]["rfc"]:  # todas las filas (FISO) de ese RFC
            filas = [f for f in BD_FILAS if f["rfc"] == filas[0]["rfc"]]
    if not filas:
        return None
    correos = []
    for f in filas:
        correos += [c for c in f["correos"] if c not in correos]
    return {"rfc": filas[0]["rfc"], "nombre": filas[0]["nombre"],
            "fisos": sorted({f["fiso"] for f in filas if f["fiso"]}, key=_orden_fiso),
            "correos": correos}


def identificar_proveedor(mail, contraparte: str):
    """(ficha o None, facturas). Primero por el RFC de las facturas XML del correo,
    despues por el correo/dominio de la contraparte."""
    facturas = rfc_de_facturas(mail) if mail is not None else []
    nos_lo_enviaron = mail is not None and remitente(mail) == normalizar_correo(contraparte)
    for rfc_e, _ne, rfc_r, _nr in facturas:
        for rfc in ((rfc_e, rfc_r) if nos_lo_enviaron else (rfc_r, rfc_e)):
            ficha = ficha_proveedor(rfc=rfc)
            if ficha:
                return ficha, facturas
    return ficha_proveedor(correo=contraparte), facturas


def fiso_del_correo(ficha, facturas, *textos) -> str:
    """FISO del documento: si el proveedor tiene un solo FISO, ese. Si tiene varios,
    el que aparezca en la factura (a quien se factura, ej. 'CIB/4169'), el asunto o el
    nombre del archivo. Si no se puede saber, ''."""
    if not ficha or not ficha["fisos"]:
        return ""
    if len(ficha["fisos"]) == 1:
        return ficha["fisos"][0]
    texto = " ".join(list(textos) + [f"{nr} {rr}" for _re, _ne, rr, nr in facturas])
    numeros = set(re.findall(r"(?<!\d)(\d{3,5})(?!\d)", texto))
    encontrados = [f for f in ficha["fisos"] if f in numeros]
    return encontrados[0] if len(encontrados) == 1 else ""


def nombre_carpeta_proveedor(ficha, fiso: str) -> str:
    """'RAZON SOCIAL - FISO 4169', o solo 'RAZON SOCIAL' si no hay FISO."""
    nombre = ficha["nombre"].strip()
    return f"{nombre} - FISO {fiso}" if fiso else nombre


def familia_de(ficha, facturas, contraparte: str, mail=None) -> str:
    """Identificador estable del proveedor (para no duplicar documentos entre sus carpetas)."""
    if ficha:
        return "RFC:" + ficha["rfc"] if ficha["rfc"] else "NOMBRE:" + normalizar(ficha["nombre"])
    if mail is not None and remitente(mail) == normalizar_correo(contraparte):
        for rfc_e, _ne, _rr, _nr in facturas:
            if rfc_e:
                return "RFC:" + rfc_e
    dom = dominio_de(contraparte)
    return "CLAVE:" + (normalizar_correo(contraparte) if dom in DOMINIOS_PUBLICOS else dom)


def id_mensaje(mail) -> str:
    """Identificador de internet del correo: el mismo aunque este copiado en varias carpetas."""
    try:
        valor = mail.PropertyAccessor.GetProperty("http://schemas.microsoft.com/mapi/proptag/0x1035001F")
        return (valor or "").strip()
    except Exception:
        return ""


CARPETAS_DE_SISTEMA = {"programa", "prueba_proveedores", "_respaldos", "_sistema", "__pycache__"}


def _es_carpeta_de_datos(carpeta: Path) -> bool:
    n = carpeta.name.lower()
    return carpeta.is_dir() and not n.startswith((".", "_")) and n not in CARPETAS_DE_SISTEMA \
        and n not in {b["carpeta"].lower() for b in cargar_busquedas_especiales()}


class IndiceDocumentos:
    """Huella (contenido) de cada documento por proveedor, para guardar una sola copia
    aunque llegue en otro correo o desde otra direccion del mismo proveedor."""

    def __init__(self, base: Path):
        self.base = base
        self.ruta_carpetas = ruta_sistema(base, "_carpetas.json")
        self.ruta_cache = ruta_sistema(base, "_huellas.json")
        self.carpetas = leer_json(self.ruta_carpetas, {})   # carpeta -> familia
        self.cache = leer_json(self.ruta_cache, {})         # ruta relativa -> [tamano, mtime, huella]
        self.por_familia = {}                               # familia -> {huella: Path}

    def guardar(self):
        escribir_json(self.ruta_carpetas, self.carpetas)
        vivos = {k: v for k, v in self.cache.items() if (self.base / k).exists()}
        escribir_json(self.ruta_cache, vivos)

    def registrar_carpeta(self, nombre: str, familia: str):
        nombre = limpiar_nombre(nombre)
        if self.carpetas.get(nombre) != familia:
            self.carpetas[nombre] = familia
            self.por_familia.pop(familia, None)

    def _huella(self, archivo: Path) -> str:
        rel = str(archivo.relative_to(self.base))
        st = archivo.stat()
        guardada = self.cache.get(rel)
        if guardada and guardada[0] == st.st_size and guardada[1] == int(st.st_mtime):
            return guardada[2]
        h = huella(archivo)
        self.cache[rel] = [st.st_size, int(st.st_mtime), h]
        return h

    def de_familia(self, familia: str) -> dict:
        if familia not in self.por_familia:
            indice = {}
            for carpeta, fam in self.carpetas.items():
                if fam != familia or not (self.base / carpeta).is_dir():
                    continue
                for archivo in sorted((self.base / carpeta).rglob("*")):
                    if archivo.is_file() and not archivo.name.startswith((".tmp_", "_")):
                        try:
                            indice.setdefault(self._huella(archivo), archivo)
                        except Exception:
                            pass
            self.por_familia[familia] = indice
        return self.por_familia[familia]

    def agregar(self, familia: str, archivo: Path):
        self.de_familia(familia)[self._huella(archivo)] = archivo

    def mover(self, familia: str, h: str, nuevo: Path):
        self.de_familia(familia)[h] = nuevo


def _carpeta_superior(base: Path, ruta: Path) -> str:
    try:
        return ruta.relative_to(base).parts[0]
    except Exception:
        return ""


def guardar_documento(indice: IndiceDocumentos, familia: str, adjunto, carpeta_final: Path,
                      nombre_archivo: str):
    """Guarda el adjunto una sola vez por proveedor. Devuelve (ruta, estado):
    'nuevo', 'duplicado' (ya existia) o 'movido' (estaba en la carpeta sin FISO y se paso
    a la carpeta de su FISO)."""
    carpeta_final.mkdir(parents=True, exist_ok=True)
    temporal = carpeta_final / f".tmp_{os.getpid()}_{nombre_archivo}"
    adjunto.SaveAsFile(str(temporal))
    h = huella(temporal)
    existente = indice.de_familia(familia).get(h)
    if existente is not None and existente.exists():
        temporal.unlink()
        sup_actual = _carpeta_superior(indice.base, existente)
        sup_nueva = _carpeta_superior(indice.base, carpeta_final)
        if sup_actual != sup_nueva and " - FISO " in sup_nueva and " - FISO " not in sup_actual:
            destino = _ruta_libre_por_contenido(carpeta_final / existente.name, h)
            if destino is None:
                existente.unlink()
                return carpeta_final / existente.name, "duplicado"
            carpeta_vieja = existente.parent
            existente.replace(destino)
            indice.mover(familia, h, destino)
            _borrar_carpetas_vacias(carpeta_vieja, indice.base)
            return destino, "movido"
        return existente, "duplicado"
    destino = _ruta_libre_por_contenido(carpeta_final / nombre_archivo, h)
    if destino is None:  # mismo contenido ya en esa carpeta (no indexado aun)
        temporal.unlink()
        return carpeta_final / nombre_archivo, "duplicado"
    temporal.replace(destino)
    indice.agregar(familia, destino)
    return destino, "nuevo"


def _borrar_carpetas_vacias(carpeta: Path, base: Path):
    """Borra carpetas que quedaron vacias (mes, año, proveedor) sin salir de 'base'."""
    try:
        while carpeta != base and base in carpeta.parents and not any(carpeta.iterdir()):
            carpeta.rmdir()
            carpeta = carpeta.parent
    except Exception:
        pass


def _ruta_libre_por_contenido(ruta: Path, h: str):
    """Nombre libre: 'factura.pdf', 'factura (1).pdf'... None si ya hay uno identico."""
    candidata, n = ruta, 0
    while candidata.exists():
        try:
            if huella(candidata) == h:
                return None
        except Exception:
            pass
        n += 1
        candidata = ruta.with_name(f"{ruta.stem} ({n}){ruta.suffix}")
    return candidata


def _rfc_en_carpeta(carpeta: Path) -> str:
    """RFC de quien factura, segun las facturas XML de la carpeta (el mas comun)."""
    conteo = {}
    for xml in list(carpeta.rglob("*.xml"))[:40]:
        try:
            texto = xml.read_bytes()[:200000].decode("utf-8", errors="ignore")
            m = re.search(r"<(?:\w+:)?Emisor\b[^>]*\bRfc=\"([^\"]+)\"", texto)
            if m:
                conteo[m.group(1).upper()] = conteo.get(m.group(1).upper(), 0) + 1
        except Exception:
            pass
    return max(conteo, key=conteo.get) if conteo else ""


def reorganizar_carpetas(base: Path, clasificacion: dict, indice: IndiceDocumentos):
    """Reconoce las carpetas que ya existen de cada proveedor (aunque tengan un nombre
    anterior) y las renombra al formato 'RAZON SOCIAL - FISO N' para no dividir sus documentos."""
    # 1) A que proveedor pertenece cada carpeta
    por_nombre = {limpiar_nombre(info.get("empresa", "")): clave for clave, info in clasificacion.items()}
    for carpeta in [c for c in base.iterdir() if _es_carpeta_de_datos(c)]:
        if carpeta.name in indice.carpetas:
            continue
        familia = ""
        rfc = _rfc_en_carpeta(carpeta)
        ficha = ficha_proveedor(rfc=rfc) if rfc else None          # 1) RFC de sus facturas
        clave = por_nombre.get(carpeta.name, "")
        correo_clave = (clave if "@" in clave else "x@" + clave) if clave else ""
        if not ficha and clave:                                     # 2) correo/dominio que la creo
            ficha = ficha_proveedor(correo=correo_clave)
        if not ficha:                                               # 3) razon social igual al Excel
            nombre = normalizar(re.sub(r" - FISO .*$", "", carpeta.name)).rstrip(".")
            fila = next((f for f in BD_FILAS if normalizar(f["nombre"]).rstrip(".") == nombre), None)
            if fila:
                ficha = ficha_proveedor(rfc=fila["rfc"]) if fila["rfc"] else \
                    {"rfc": "", "nombre": fila["nombre"], "fisos": [fila["fiso"]] if fila["fiso"] else []}
        if ficha:
            familia = familia_de(ficha, [], "")
        elif rfc:
            familia = "RFC:" + rfc
        elif clave:
            familia = familia_de(None, [], correo_clave)
        if familia:
            indice.carpetas[carpeta.name] = familia

    # Recordar el RFC de cada direccion cuya carpeta ya se sabe de que proveedor es
    for clave, info in clasificacion.items():
        fam = indice.carpetas.get(limpiar_nombre(info.get("empresa", "")), "")
        if fam.startswith("RFC:") and not info.get("rfc"):
            info["rfc"] = fam[4:]

    # 2) Renombrar al formato nuevo
    for nombre, familia in list(indice.carpetas.items()):
        if not familia.startswith("RFC:") or not (base / nombre).is_dir():
            continue
        ficha = ficha_proveedor(rfc=familia[4:])
        if not ficha:
            continue
        if len(ficha["fisos"]) == 1:      # un solo FISO: siempre 'RAZON - FISO N'
            validos = {limpiar_nombre(nombre_carpeta_proveedor(ficha, ficha["fisos"][0]))}
        else:                             # varios FISO (o ninguno): tambien vale solo la razon social
            validos = {limpiar_nombre(nombre_carpeta_proveedor(ficha, f)) for f in ficha["fisos"] + [""]}
        if nombre in validos:
            continue
        nuevo = limpiar_nombre(nombre_carpeta_proveedor(ficha, ficha["fisos"][0] if len(ficha["fisos"]) == 1 else ""))
        fusionar_carpetas(base / nombre, base / nuevo)
        print(f"   Carpeta renombrada: {nombre} -> {nuevo}")
        del indice.carpetas[nombre]
        indice.carpetas[nuevo] = familia
        for info in clasificacion.values():
            if limpiar_nombre(info.get("empresa", "")) == nombre:
                info["empresa"] = nuevo
        indice.cache = {k: v for k, v in indice.cache.items() if not k.startswith(nombre + os.sep)}
    indice.por_familia.clear()


def fusionar_carpetas(vieja: Path, nueva: Path):
    """Pasa todo de 'vieja' a 'nueva' sin duplicar y borra 'vieja' si queda vacia."""
    if not vieja.is_dir() or vieja == nueva:
        return
    if not nueva.exists():
        vieja.rename(nueva)
        return
    for archivo in sorted([a for a in vieja.rglob("*") if a.is_file()]):
        destino = nueva / archivo.relative_to(vieja)
        destino.parent.mkdir(parents=True, exist_ok=True)
        mover_sin_duplicar(archivo, destino.parent)
    for carpeta in sorted([c for c in vieja.rglob("*") if c.is_dir()], reverse=True):
        try:
            carpeta.rmdir()
        except OSError:
            pass
    try:
        vieja.rmdir()
    except OSError:
        pass


def carpeta_empresa(base: Path, tipo: str, empresa: str) -> Path:
    return (base / tipo if SEPARAR_POR_TIPO else base) / limpiar_nombre(empresa)


def renombrar_carpeta_empresa(base: Path, viejo: str, nuevo: str):
    """<base>/<viejo> -> <nuevo>  (y tambien <base>/<Tipo>/<viejo> si existe)."""
    viejo_l, nuevo_l = limpiar_nombre(viejo), limpiar_nombre(nuevo)
    if viejo_l == nuevo_l:
        return
    if (base / viejo_l).is_dir() and viejo_l not in TIPOS_REVISION.values():
        fusionar_carpetas(base / viejo_l, base / nuevo_l)
        print(f"   Carpeta renombrada: {viejo_l} -> {nuevo_l}")
    for tipo in TIPOS_REVISION.values():
        if (base / tipo / viejo_l).is_dir():
            fusionar_carpetas(base / tipo / viejo_l, base / tipo / nuevo_l)
            print(f"   Carpeta renombrada: {tipo}/{viejo_l} -> {nuevo_l}")


def sincronizar_empresas(base: Path, clasificacion: dict, ruta_clasif: Path):
    """Si cambiaste un nombre en nombres.txt, renombra su carpeta al iniciar."""
    cambios = False
    for clave, info in clasificacion.items():
        contraparte = clave if "@" in clave else "x@" + clave
        nuevo = nombre_de(contraparte, None, clave, aprender=False)
        if nuevo and nuevo != clave and nuevo != info.get("empresa"):
            renombrar_carpeta_empresa(base, info.get("empresa") or clave, nuevo)
            info["empresa"] = nuevo
            cambios = True
    if cambios:
        escribir_json(ruta_clasif, clasificacion)


def sincronizar_nombres(destino: Path, proveedores: list):
    """Si cambiaste el nombre de un proveedor en nombres.txt / proveedores.txt,
    renombra sus carpetas en Prueba_Proveedores/<Proyecto>/<nombre anterior>."""
    ruta = destino / "_nombres_usados.json"
    usados = leer_json(ruta, {})
    for correo in proveedores:
        nuevo, viejo = carpeta_proveedor(correo), usados.get(correo)
        if viejo and viejo != nuevo:
            for proyecto in [p for p in destino.iterdir() if p.is_dir()]:
                if (proyecto / viejo).is_dir():
                    fusionar_carpetas(proyecto / viejo, proyecto / nuevo)
                    print(f"Carpeta renombrada: {proyecto.name}/{viejo} -> {nuevo}")
        usados[correo] = nuevo
    escribir_json(ruta, usados)


def renombrar_carpetas_anteriores(destino: Path, proveedores: list):
    """Si ya existian carpetas con el correo y ahora el proveedor tiene alias,
    las renombra (o mueve su contenido) para no descargar todo otra vez."""
    for correo in proveedores:
        if correo not in ALIAS:
            continue
        viejo_nombre, nuevo_nombre = limpiar_nombre(correo), carpeta_proveedor(correo)
        if viejo_nombre == nuevo_nombre:
            continue
        for proyecto in [p for p in destino.iterdir() if p.is_dir()]:
            vieja = proyecto / viejo_nombre
            if not vieja.is_dir():
                continue
            nueva = proyecto / nuevo_nombre
            if not nueva.exists():
                vieja.rename(nueva)
            else:  # ya existen las dos: mover archivos que falten
                for archivo in [a for a in vieja.rglob("*") if a.is_file()]:
                    destino_archivo = nueva / archivo.relative_to(vieja)
                    destino_archivo.parent.mkdir(parents=True, exist_ok=True)
                    if not destino_archivo.exists():
                        archivo.replace(destino_archivo)
            print(f"Carpeta renombrada: {proyecto.name}/{viejo_nombre} -> {nuevo_nombre}")


def pedir_proveedores() -> list:
    archivo = junto_al_programa("proveedores.txt")
    if archivo.exists():
        correos = []
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            correo, _, alias = linea.partition("=")
            correo = correo.strip().lower()
            if "@" not in correo:
                continue
            correos.append(correo)
            if alias.strip():
                ALIAS[correo] = alias.strip()
        if correos:
            print(f"Usando {len(correos)} correo(s) de proveedores.txt")
            for c in correos:
                if c in ALIAS:
                    print(f"   {c}  ->  carpeta '{ALIAS[c]}'")
            return correos
    texto = input("Correo(s) del proveedor (separa varios con coma): ")
    return [c.strip().lower() for c in texto.replace(";", ",").split(",") if "@" in c]


MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO",
         "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]


def carpeta_mes(fecha) -> str:
    """Nombre de la carpeta del mes: '01 - ENERO', '02 - FEBRERO'..."""
    return f"{fecha.month:02d} - {MESES[fecha.month - 1]}"


def mover_sin_duplicar(archivo: Path, carpeta_nueva: Path):
    """Mueve 'archivo' a 'carpeta_nueva'. Si ya hay uno identico, borra el viejo;
    si hay uno distinto con el mismo nombre, conserva ambos ('nombre (1).ext')."""
    destino = carpeta_nueva / archivo.name
    n = 0
    while destino.exists():
        if destino.stat().st_size == archivo.stat().st_size and huella(destino) == huella(archivo):
            archivo.unlink()
            return
        n += 1
        destino = carpeta_nueva / f"{archivo.stem} ({n}){archivo.suffix}"
    archivo.replace(destino)


def migrar_carpetas_mes(raiz: Path):
    """Renombra las carpetas de mes del formato anterior ('01') al nuevo ('01 - ENERO')
    para no volver a descargar lo que ya estaba guardado."""
    renombradas = 0
    for vieja in sorted(raiz.rglob("*")):
        if not (vieja.is_dir() and len(vieja.name) == 2 and vieja.name.isdigit()
                and 1 <= int(vieja.name) <= 12 and len(vieja.parent.name) == 4
                and vieja.parent.name.isdigit()):
            continue
        nueva = vieja.with_name(f"{vieja.name} - {MESES[int(vieja.name) - 1]}")
        try:
            if not nueva.exists():
                vieja.rename(nueva)
            else:
                for archivo in [a for a in vieja.iterdir() if a.is_file()]:
                    mover_sin_duplicar(archivo, nueva)
                if not any(vieja.iterdir()):
                    vieja.rmdir()
            renombradas += 1
        except Exception as e:
            print(f"  ! No se pudo renombrar {vieja}: {e}")
    if renombradas:
        print(f"Carpetas de mes actualizadas al formato '01 - ENERO': {renombradas}")


# ==================== BUSQUEDAS ESPECIALES (EL VALLE, etc.) ====================

def cargar_busquedas_especiales() -> list:
    """Lee busquedas_especiales.txt. Cada busqueda es una seccion:
        [NOMBRE DE LA CARPETA]
        correos = correo1, correo2
        palabras = palabra 1, palabra 2
    """
    archivo = junto_al_programa("busquedas_especiales.txt")
    if not archivo.exists():
        return []
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(archivo, encoding="utf-8")
    busquedas = []
    for seccion in cfg.sections():
        correos = [c.strip().lower() for c in cfg[seccion].get("correos", "").split(",") if "@" in c]
        palabras = [p.strip() for p in cfg[seccion].get("palabras", "").split(",") if p.strip()]
        if palabras:
            busquedas.append({"carpeta": seccion.strip(), "correos": correos,
                              "palabras": palabras, "patron": patron_palabras(palabras)})
    return busquedas


def patron_palabras(palabras: list):
    """Expresion que reconoce las palabras clave con variantes:
    mayusculas/acentos, separadores ('F-5481', 'F 5481', 'Fideicomiso No. 5481')."""
    separador = r"(?:[\W_]|\bno\b|\bnum\b|\bnumero\b)*"
    partes = []
    for palabra in palabras:
        trozos = re.findall(r"[a-z]+|\d+", normalizar(palabra))
        if trozos:
            partes.append(r"(?<![a-z0-9])" + separador.join(map(re.escape, trozos)) + r"(?![a-z0-9])")
    return re.compile("|".join(partes)) if partes else None


def coincidencias(patron, *textos) -> list:
    if patron is None:
        return []
    texto = normalizar(" ".join(t or "" for t in textos))
    return sorted({m.group(0).strip() for m in patron.finditer(texto)})


def direcciones_rapidas(mail) -> set:
    """Remitente y destinatarios (sin resolver usuarios internos de Exchange,
    porque las cuentas buscadas son externas)."""
    correos = set()
    de = remitente(mail)
    if de:
        correos.add(de)
    try:
        for r in mail.Recipients:
            direccion = (r.Address or "").lower()
            if "@" in direccion:
                correos.add(direccion)
    except Exception:
        pass
    return correos


def procesar_busqueda_especial(outlook, busqueda: dict, base: Path):
    nombre = busqueda["carpeta"]
    carpeta_raiz = base / limpiar_nombre(nombre)
    carpeta_raiz.mkdir(parents=True, exist_ok=True)
    print(f"\n================ {nombre} ================")
    print(f"Correos: {', '.join(busqueda['correos']) or '(cualquiera)'}")
    print(f"Palabras clave: {', '.join(busqueda['palabras'])}")
    print(f"Guardando en: {carpeta_raiz}\n")

    inbox, _ = carpetas_del_buzon(outlook)
    raices = []
    try:
        raiz = inbox.Parent
        raiz.Folders
        raices.append(raiz)
    except Exception:
        raices.append(inbox)
        print("No se pudo leer el buzon completo; se buscara solo en la Bandeja de entrada.")
    if INCLUIR_ARCHIVO:
        raices += carpetas_de_archivo(outlook, inbox, solo_en_linea=True)
    buzon = getattr(inbox, "FolderPath", "").strip("\\").split("\\")[0]

    # Paso 1: correos con adjuntos de/para las cuentas, y si mencionan las palabras
    candidatos = []           # (mail, fecha, cuenta, carpeta, motivo)
    conversaciones = set()    # conversaciones donde algun correo menciona las palabras
    revisados = 0
    for raiz in raices:
        for carpeta in recorrer_buzon(raiz):
            for mail, fecha in correos_con_adjuntos(carpeta, "SentOn", None):
                revisados += 1
                try:
                    direcciones = direcciones_rapidas(mail)
                    cuentas = [c for c in busqueda["correos"] if c in direcciones] \
                        if busqueda["correos"] else ["(cualquiera)"]
                    if not cuentas:
                        continue
                    try:
                        cuerpo = mail.Body or ""
                    except Exception:
                        cuerpo = ""
                    nombres = " ".join(a.FileName or "" for a in mail.Attachments)
                    encontradas = coincidencias(busqueda["patron"], mail.Subject, cuerpo, nombres)
                    try:
                        conversacion = mail.ConversationID or ""
                    except Exception:
                        conversacion = ""
                    if encontradas and conversacion:
                        conversaciones.add(conversacion)
                    candidatos.append((mail, fecha, ", ".join(cuentas), carpeta.FolderPath,
                                       "menciona: " + ", ".join(encontradas) if encontradas else "",
                                       conversacion))
                except Exception as e:
                    ERRORES.append(f"{carpeta.FolderPath}: {e}")

    # Paso 2: descargar los que mencionan las palabras o son de una conversacion que las menciona
    registro = carpeta_raiz / "registro.csv"
    nuevo = not registro.exists()
    nuevos = duplicados = errores = extraidos = 0
    correos_ok = 0
    por_año = {}
    with open(registro, "a", newline="", encoding="utf-8-sig") as f:
        log = csv.writer(f)
        if nuevo:
            log.writerow(["fecha_ejecucion", "buzon", "carpeta_outlook", "cuenta", "remitente",
                          "fecha_correo", "asunto", "archivo", "año", "mes", "ruta",
                          "estado", "origen", "motivo"])
        for mail, fecha, cuentas, carpeta_ol, motivo, conversacion in candidatos:
            if not motivo:
                if conversacion and conversacion in conversaciones:
                    motivo = "conversacion relacionada"
                else:
                    continue
            correos_ok += 1
            por_año[fecha.year] = por_año.get(fecha.year, 0) + 1
            asunto = mail.Subject or ""
            de = remitente(mail)
            carpeta_final = carpeta_raiz / f"{fecha.year:04d}" / carpeta_mes(fecha)
            carpeta_final.mkdir(parents=True, exist_ok=True)
            base_fila = [buzon, carpeta_ol, cuentas, de, fecha.strftime("%Y-%m-%d"), asunto]
            for adjunto in mail.Attachments:
                archivo = adjunto.FileName or ""
                if not archivo or es_incrustado(adjunto):
                    continue
                ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
                try:
                    ruta, es_nuevo = guardar_adjunto_sin_duplicar(
                        adjunto, carpeta_final / limpiar_nombre(archivo))
                except Exception as e:
                    errores += 1
                    log.writerow([ahora] + base_fila + [archivo, fecha.year, carpeta_mes(fecha), "",
                                                        f"error: {e}", "adjunto", motivo])
                    print(f"    ! No se pudo guardar {archivo}: {e}")
                    continue
                if es_nuevo:
                    nuevos += 1
                    estado = "descargado"
                    print(f"    + [{fecha.year}/{carpeta_mes(fecha)}] {archivo}")
                else:
                    duplicados += 1
                    estado = "duplicado (ya existia)"
                log.writerow([ahora] + base_fila + [archivo, fecha.year, carpeta_mes(fecha), str(ruta),
                                                    estado, "adjunto", motivo])
                if DESCOMPRIMIR_ZIP and ruta.suffix.lower() == ".zip":
                    extraidos_zip, rep, errs = extraer_zip(ruta, carpeta_final)
                    duplicados += rep
                    errores += len(errs)
                    for e in errs:
                        print(f"    ! {e}")
                        log.writerow([ahora] + base_fila + [ruta.name, fecha.year, carpeta_mes(fecha),
                                                            str(ruta), f"error: {e}", "zip", motivo])
                    for nombre_ext, ruta_ext in extraidos_zip:
                        extraidos += 1
                        log.writerow([ahora] + base_fila + [nombre_ext, fecha.year, carpeta_mes(fecha),
                                                            str(ruta_ext), "descargado",
                                                            f"extraido de {ruta.name}", motivo])
                        print(f"      └ extraido: {nombre_ext}")

    print(f"\n------ Resumen {nombre} ------")
    print(f"Correos con adjuntos revisados: {revisados}")
    print(f"Correos de/para las cuentas: {len(candidatos)}")
    print(f"Correos relacionados con {nombre}: {correos_ok}")
    for año in sorted(por_año):
        print(f"   {año}: {por_año[año]}")
    print(f"Archivos nuevos descargados: {nuevos}")
    if DESCOMPRIMIR_ZIP:
        print(f"Archivos extraidos de ZIP: {extraidos}")
    print(f"Duplicados detectados (no se volvieron a guardar): {duplicados}")
    if errores:
        print(f"Errores: {errores} (ver registro)")
    print(f"Registro: {registro}")


def procesar_busquedas_especiales():
    busquedas = cargar_busquedas_especiales()
    if not busquedas:
        print("No hay busquedas en busquedas_especiales.txt")
        return
    base = carpeta_destino().parent
    print("Conectando con Outlook...")
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    for busqueda in busquedas:
        try:
            procesar_busqueda_especial(outlook, busqueda, base)
        except Cancelado:
            raise
        except Exception as e:
            print(f"\nOcurrio un error en '{busqueda['carpeta']}': {e}")


# ==================== REVISION UNO POR UNO ====================

DOMINIO_INTERNO = "meor.com.mx"
# Dominios de correo personal: ahi se clasifica por correo completo, no por dominio
DOMINIOS_PUBLICOS = {"gmail.com", "yahoo.com", "yahoo.com.mx", "hotmail.com", "hotmail.es",
                     "outlook.com", "outlook.es", "live.com", "live.com.mx", "icloud.com",
                     "prodigy.net.mx", "msn.com", "aol.com"}
TIPOS_REVISION = {"1": "Proveedores", "2": "Clientes", "3": "Otros"}


def dominio_de(correo: str) -> str:
    return correo.split("@")[-1].lower().strip() if "@" in correo else ""


def leer_json(ruta: Path, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return defecto


def escribir_json(ruta: Path, datos):
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ruta)


def fecha_simple(fecha):
    return datetime(fecha.year, fecha.month, fecha.day, fecha.hour, fecha.minute, fecha.second)


def coincide_objetivo(direccion: str, objetivos: list) -> bool:
    """objetivos: correos completos ('a@b.com') o dominios ('@b.com' / 'b.com')."""
    direccion = (direccion or "").lower().strip()
    if "@" not in direccion:
        return False
    dominio = dominio_de(direccion)
    for o in objetivos:
        if "@" in o and not o.startswith("@"):
            if direccion == o:
                return True
        elif dominio == o.lstrip("@") or dominio.endswith("." + o.lstrip("@")):
            return True
    return False


def pedir_correos_a_revisar() -> list:
    """Correos o dominios a revisar: se escriben al iniciar, o se leen de revisar.txt."""
    archivo = junto_al_programa("revisar.txt")
    guardados = []
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            linea = linea.split("#")[0].strip().lower()
            if linea:
                guardados += [x.strip() for x in linea.replace(";", ",").split(",") if x.strip()]
    print("¿Que correos reviso? Escribe correos o dominios separados por coma.")
    print("   Ej: contabilidad@proveedor.com.mx, @empresa.com.mx")
    if guardados:
        print(f"   Enter = usar los de revisar.txt: {', '.join(guardados)}")
    texto = input("Correos: ").strip().lower()
    if not texto:
        return guardados
    return [x.strip() for x in texto.replace(";", ",").split(",") if x.strip()]


def listar_correos(raices, desde_año, outlook=None, objetivos=None) -> list:
    """Correos con adjuntos del buzon, del mas antiguo al mas nuevo (solo su
    identificador y fecha, para abrirlos uno por uno despues).
    Si hay 'objetivos', solo los correos de/para esas direcciones o dominios."""
    lista = []
    abiertos = 0
    for raiz in raices:
        for carpeta in recorrer_buzon(raiz):
            try:
                store_id = carpeta.StoreID
            except Exception:
                store_id = None
            filas = None
            try:  # forma rapida: tabla de Outlook
                tabla = carpeta.GetTable('@SQL="urn:schemas:httpmail:hasattachment" = 1')
                tabla.Columns.RemoveAll()
                for columna in ("EntryID", "SentOn", "SenderEmailAddress"):
                    tabla.Columns.Add(columna)
                filas = []
                while not tabla.EndOfTable:
                    valores = tabla.GetNextRow().GetValues()
                    filas.append((valores[0], valores[1], valores[2], None))
            except Exception:
                filas = None
            if filas is None:  # forma lenta, correo por correo
                filas = []
                for mail, fecha in correos_con_adjuntos(carpeta, "SentOn", None):
                    try:
                        filas.append((mail.EntryID, fecha, remitente(mail), mail))
                    except Exception:
                        pass
            for entry_id, fecha, de, mail in filas:
                revisar_cancelacion()
                if not entry_id or fecha is None:
                    continue
                if desde_año and fecha.year < desde_año:
                    continue
                if AÑOS and fecha.year not in AÑOS:
                    continue
                contraparte = ""
                if objetivos:
                    de = (de or "").lower()
                    if coincide_objetivo(de, objetivos):
                        contraparte = de
                    elif "@" in de and dominio_de(de) != DOMINIO_INTERNO:
                        continue  # lo mando alguien externo que no esta en la lista
                    else:
                        # lo mandamos nosotros: revisar a quien se le envio
                        try:
                            if mail is None:
                                mail = (outlook.GetItemFromID(entry_id, store_id) if store_id
                                        else outlook.GetItemFromID(entry_id))
                                abiertos += 1
                                if abiertos % 200 == 0:
                                    print(f"   ...revisando correos enviados ({abiertos})")
                            for r in mail.Recipients:
                                direccion = (r.Address or "").lower()
                                if coincide_objetivo(direccion, objetivos):
                                    contraparte = direccion
                                    break
                        except Exception:
                            pass
                        if not contraparte:
                            continue
                lista.append({"id": entry_id, "store": store_id, "fecha": fecha_simple(fecha),
                              "carpeta": carpeta.FolderPath, "contraparte": contraparte})
    lista.sort(key=lambda c: c["fecha"])
    return lista


def contraparte_externa(mail) -> str:
    """Correo externo del correo: el remitente si es externo, o el primer
    destinatario externo si lo enviamos nosotros. '' si es solo interno."""
    de = remitente(mail)
    if de and dominio_de(de) != DOMINIO_INTERNO:
        return de
    try:
        for r in mail.Recipients:
            direccion = (r.Address or "").lower()
            if "@" in direccion and dominio_de(direccion) != DOMINIO_INTERNO:
                return direccion
    except Exception:
        pass
    return ""


def preguntar(texto: str, validas=None, defecto: str = "") -> str:
    while True:
        respuesta = input(texto).strip().lower() or defecto
        if validas is None or respuesta in validas:
            return respuesta
        print(f"   Opcion no valida. Escribe: {', '.join(v or 'Enter' for v in validas)}")


def elegir_carpeta(predeterminada: Path) -> Path:
    """Pregunta en que carpeta guardar. Se puede pegar una ruta, elegirla en una
    ventana de Windows, o dar Enter para usar la ultima usada (o la predeterminada)."""
    memoria = junto_al_programa("ultima_carpeta.txt")
    try:
        ultima = memoria.read_text(encoding="utf-8").strip()
    except Exception:
        ultima = ""
    # Si la ultima carpeta no existe (por ejemplo, en otra computadora), usar la predeterminada
    sugerida = Path(ultima) if ultima and Path(ultima).exists() else predeterminada
    print("\n¿En que carpeta guardo los archivos?")
    print(f"   [Enter] = {sugerida}")
    print("   v       = elegir la carpeta en una ventana")
    print("   o pega la ruta de la carpeta")
    while True:
        r = input("Carpeta: ").strip().strip('"').strip("'")
        if not r:
            carpeta = sugerida
        elif r.lower() == "v":
            try:
                import tkinter
                from tkinter import filedialog
                ventana = tkinter.Tk()
                ventana.withdraw()
                ventana.attributes("-topmost", True)
                elegida = filedialog.askdirectory(title="Elige la carpeta donde guardar los archivos",
                                                  initialdir=str(sugerida if sugerida.exists() else Path.home()))
                ventana.destroy()
            except Exception as e:
                print(f"   No se pudo abrir la ventana ({e}). Pega la ruta.")
                continue
            if not elegida:
                print("   No elegiste carpeta. Intenta de nuevo.")
                continue
            carpeta = Path(elegida)
        else:
            carpeta = Path(os.path.expandvars(os.path.expanduser(r)))
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            print(f"   No se pudo usar esa carpeta ({e}). Intenta con otra.")
            continue
        try:
            memoria.write_text(str(carpeta), encoding="utf-8")
        except Exception:
            pass
        print(f"   Guardando en: {carpeta}")
        return carpeta


def revisar_uno_por_uno():
    base = elegir_carpeta(carpeta_datos())
    ruta_estado = ruta_sistema(base, "_revisados.json")
    ruta_clasif = ruta_sistema(base, "_clasificacion.json")
    ruta_catalogo = base / "catalogo.csv"
    revisados = leer_json(ruta_estado, {})
    clasificacion = leer_json(ruta_clasif, {})
    global NAVES
    NAVES = cargar_proyectos()
    cargar_nombres()
    indice = IndiceDocumentos(base)
    reorganizar_carpetas(base, clasificacion, indice)
    indice.guardar()
    escribir_json(ruta_clasif, clasificacion)

    print(f"\n================ REVISION UNO POR UNO ================")
    print(f"Se guarda en: {base}")
    objetivos = pedir_correos_a_revisar()
    if not objetivos:
        print("No escribiste ningun correo. Escribe al menos uno (o llena revisar.txt).")
        return
    print(f"Voy a revisar los correos de/para: {', '.join(objetivos)}")
    año_txt = input("¿Desde que año empiezo? (ej. 2023; Enter = desde el mas antiguo): ").strip()
    desde_año = int(año_txt) if año_txt.isdigit() else None

    print("Conectando con Outlook y buscando correos con adjuntos (puede tardar)...")
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    inbox, _ = carpetas_del_buzon(outlook)
    raices = []
    try:
        raiz = inbox.Parent
        raiz.Folders
        raices.append(raiz)
    except Exception:
        raices.append(inbox)
    if INCLUIR_ARCHIVO:
        raices += carpetas_de_archivo(outlook, inbox, solo_en_linea=True)
    lista = listar_correos(raices, desde_año, outlook, objetivos)
    pendientes = [c for c in lista if c["id"] not in revisados]
    print(f"Correos con adjuntos: {len(lista)} | ya revisados: {len(lista) - len(pendientes)} "
          f"| pendientes: {len(pendientes)}")
    if pendientes:
        print(f"Empiezo en: {pendientes[0]['fecha'].strftime('%Y-%m-%d')}")

    nuevo_catalogo = not ruta_catalogo.exists()
    procesados = saltados = conservados = eliminados = 0
    with open(ruta_catalogo, "a", newline="", encoding="utf-8-sig") as f:
        catalogo = csv.writer(f)
        if nuevo_catalogo:
            catalogo.writerow(["fecha_revision", "fecha_correo", "carpeta_outlook", "remitente",
                               "contraparte", "tipo", "empresa", "proyecto_sugerido", "asunto",
                               "archivo", "estado", "ruta"])
        mostrados = 0
        for info in pendientes:
            try:
                if info["store"]:
                    mail = outlook.GetItemFromID(info["id"], info["store"])
                else:
                    mail = outlook.GetItemFromID(info["id"])
                adjuntos = [a for a in mail.Attachments if (a.FileName or "") and not es_incrustado(a)]
            except Exception as e:
                ERRORES.append(f"No se pudo abrir un correo: {e}")
                continue
            if not adjuntos:  # solo traia imagenes de firma
                revisados[info["id"]] = "sin adjuntos reales"
                continue
            contraparte = info.get("contraparte") or contraparte_externa(mail)
            if not contraparte:  # correo solo entre gente de Meor
                continue

            mostrados += 1
            asunto = mail.Subject or ""
            de = remitente(mail)
            try:
                cuerpo = mail.Body or ""
            except Exception:
                cuerpo = ""
            fecha = info["fecha"]
            ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
            print("\n" + "=" * 70)
            print(f"[{mostrados}/{len(pendientes)}] {fecha.strftime('%Y-%m-%d %H:%M')}   "
                  f"({info['carpeta'].split(chr(92))[-1]})")
            print(f"De:      {de}")
            if contraparte != de:
                print(f"Para:    {contraparte}")
            print(f"Asunto:  {asunto}")
            vista = " ".join(cuerpo.split())[:300]
            if vista:
                print(f"Mensaje: {vista}{'...' if len(cuerpo) > 300 else ''}")
            print("Adjuntos:")
            for a in adjuntos:
                try:
                    tam = f"{a.Size / 1024:,.0f} KB"
                except Exception:
                    tam = ""
                print(f"   - {a.FileName}  {tam}")

            r = preguntar("¿Proceso este correo?  [Enter]=si   n=saltar   q=salir: ", ("", "s", "n", "q"))
            if r == "q":
                break
            if r == "n":
                revisados[info["id"]] = "saltado"
                saltados += 1
                for a in adjuntos:
                    catalogo.writerow([ahora, fecha.strftime("%Y-%m-%d"), info["carpeta"], de, contraparte,
                                       "", "", "", asunto, a.FileName, "saltado", ""])
                escribir_json(ruta_estado, revisados)
                continue

            # Clasificacion (se recuerda por dominio, o por correo si es gmail/hotmail...)
            dominio = dominio_de(contraparte)
            clave = contraparte if dominio in DOMINIOS_PUBLICOS else dominio
            guardada = clasificacion.get(clave)
            usar_guardada = False
            if guardada:
                print(f"Clasificacion guardada para {clave}: {guardada['tipo']} / {guardada['empresa']}")
                usar_guardada = preguntar("   [Enter]=usar esta   c=cambiar: ", ("", "c")) == ""
            if usar_guardada:
                tipo = guardada["tipo"]
                empresa = ALIAS.get(clave_nombre(clave), guardada["empresa"])
                if empresa != guardada["empresa"]:
                    renombrar_carpeta_empresa(base, guardada["empresa"], empresa)
                    clasificacion[clave] = {"tipo": tipo, "empresa": empresa}
                    escribir_json(ruta_clasif, clasificacion)
            else:
                op = preguntar("Tipo:  1=Proveedor  2=Cliente  3=Otro  4=No guardar nada: ",
                               ("1", "2", "3", "4"))
                if op == "4":
                    revisados[info["id"]] = "no guardado"
                    saltados += 1
                    for a in adjuntos:
                        catalogo.writerow([ahora, fecha.strftime("%Y-%m-%d"), info["carpeta"], de,
                                           contraparte, "", "", "", asunto, a.FileName, "no guardado", ""])
                    escribir_json(ruta_estado, revisados)
                    continue
                tipo = TIPOS_REVISION[op]
                sugerido = guardada["empresa"] if guardada else nombre_de(contraparte, mail, clave, aprender=False)
                empresa = input(f"Nombre de la empresa/persona (Enter = {sugerido}): ").strip() or sugerido
                if empresa != clave:
                    registrar_nombre(clave, empresa)
                if guardada and guardada["empresa"] != empresa:
                    renombrar_carpeta_empresa(base, guardada["empresa"], empresa)
                clasificacion[clave] = {"tipo": tipo, "empresa": empresa}
                escribir_json(ruta_clasif, clasificacion)

            proyecto = detectar_nave(asunto, cuerpo, " ".join(a.FileName for a in adjuntos))
            proyecto = "" if proyecto == CARPETA_SIN_NAVE else proyecto
            # Si el proveedor esta en la base de datos: carpeta 'RAZON SOCIAL - FISO N'
            ficha, facturas = identificar_proveedor(mail, contraparte)
            if not ficha and clasificacion.get(clave, {}).get("rfc"):
                ficha = ficha_proveedor(rfc=clasificacion[clave]["rfc"])
            if ficha:
                empresa = nombre_carpeta_proveedor(
                    ficha, fiso_del_correo(ficha, facturas, asunto, " ".join(a.FileName for a in adjuntos)))
            familia = familia_de(ficha, facturas, contraparte, mail)
            ya_mapeada = indice.carpetas.get(limpiar_nombre(empresa), "")
            if familia.startswith("CLAVE:") and ya_mapeada.startswith("RFC:"):
                familia = ya_mapeada
            indice.registrar_carpeta(empresa, familia)
            if familia.startswith("RFC:"):
                clasificacion.setdefault(clave, {"tipo": tipo, "empresa": empresa})["rfc"] = familia[4:]
            carpeta_final = (carpeta_empresa(base, tipo, empresa) / f"{fecha.year:04d}"
                             / carpeta_mes(fecha))
            carpeta_final.mkdir(parents=True, exist_ok=True)

            # Descargar
            bajados = []  # (nombre, ruta, es_nuevo)
            for a in adjuntos:
                try:
                    ruta, estado_doc = guardar_documento(indice, familia, a, carpeta_final,
                                                         limpiar_nombre(a.FileName))
                    es_nuevo = estado_doc == "nuevo"
                    bajados.append((a.FileName, ruta, es_nuevo))
                    if DESCOMPRIMIR_ZIP and ruta.suffix.lower() == ".zip" and ruta.exists():
                        extraidos, _, errs = extraer_zip(ruta, ruta.parent)
                        for e in errs:
                            print(f"   ! {e}")
                        bajados += [(f"{n} (de {ruta.name})", p, True) for n, p in extraidos]
                except Exception as e:
                    print(f"   ! No se pudo guardar {a.FileName}: {e}")
                    catalogo.writerow([ahora, fecha.strftime("%Y-%m-%d"), info["carpeta"], de, contraparte,
                                       tipo, empresa, proyecto, asunto, a.FileName, f"error: {e}", ""])

            print(f"Guardado en: {carpeta_final}")
            for n, (nombre, ruta, es_nuevo) in enumerate(bajados, 1):
                print(f"   {n}) {nombre}{'' if es_nuevo else '   (ya existia)'}")
            quitar = set()
            if bajados:
                txt = input("¿Cuales NO sirven? Numeros separados por coma (Enter = conservar todos): ")
                quitar = {int(x) for x in re.findall(r"\d+", txt) if 1 <= int(x) <= len(bajados)}

            for n, (nombre, ruta, es_nuevo) in enumerate(bajados, 1):
                if n in quitar:
                    estado = "eliminado (no sirve)"
                    if es_nuevo and ruta.exists():  # solo se borra lo que se acaba de bajar
                        ruta.unlink()
                    eliminados += 1
                else:
                    estado = "conservado" if es_nuevo else "conservado (ya existia)"
                    conservados += 1
                catalogo.writerow([ahora, fecha.strftime("%Y-%m-%d"), info["carpeta"], de, contraparte,
                                   tipo, empresa, proyecto, asunto, nombre, estado,
                                   "" if n in quitar else str(ruta)])
            f.flush()
            try:  # quitar carpeta del mes si quedo vacia
                if not any(carpeta_final.iterdir()):
                    carpeta_final.rmdir()
            except Exception:
                pass
            revisados[info["id"]] = "procesado"
            procesados += 1
            escribir_json(ruta_estado, revisados)
            escribir_json(ruta_clasif, clasificacion)
            indice.guardar()

    escribir_json(ruta_estado, revisados)
    print("\n================ FIN DE LA REVISION ================")
    print(f"Correos procesados: {procesados} | saltados: {saltados}")
    print(f"Archivos conservados: {conservados} | eliminados por no servir: {eliminados}")
    restantes = len([c for c in lista if c["id"] not in revisados])
    print(f"Pendientes por revisar: {restantes}  (la proxima vez continua donde te quedaste)")
    print(f"Catalogo: {ruta_catalogo}")


FIRMA_IMAGEN = re.compile(r"^(image|imagen|outlook-)\w{0,12}\.(png|jpe?g|gif|bmp)$", re.I)


def es_imagen_de_firma(adjunto) -> bool:
    """image001.png, Outlook-abc.png, etc. pequeñas: logos de firmas que Outlook no marca."""
    try:
        return bool(FIRMA_IMAGEN.match(adjunto.FileName or "")) and adjunto.Size < 150 * 1024
    except Exception:
        return False


_PREGUNTAR = object()


def descargar_todo_de_correos(base=None, objetivos=None, tipo=None, desde_año=_PREGUNTAR):
    """Baja TODOS los adjuntos de los correos de/para las direcciones indicadas,
    de un jalon, sin preguntar correo por correo.
    Desde la interfaz se pasan base/objetivos/tipo/desde_año y no se pregunta nada."""
    base = Path(base) if base else elegir_carpeta(carpeta_datos())
    base.mkdir(parents=True, exist_ok=True)
    ruta_estado = ruta_sistema(base, "_revisados.json")
    ruta_clasif = ruta_sistema(base, "_clasificacion.json")
    ruta_catalogo = base / "catalogo.csv"
    revisados = leer_json(ruta_estado, {})
    clasificacion = leer_json(ruta_clasif, {})
    global NAVES
    NAVES = cargar_proyectos()

    cargar_nombres()  # nombres de proveedores.txt y nombres.txt
    indice = IndiceDocumentos(base)
    reorganizar_carpetas(base, clasificacion, indice)
    indice.guardar()
    escribir_json(ruta_clasif, clasificacion)

    print("\n================ DESCARGAR TODO DE UN PROVEEDOR ================")
    if objetivos is None:
        objetivos = pedir_correos_a_revisar()
    if not objetivos:
        print("No escribiste ningun correo. Escribe al menos uno (o llena revisar.txt).")
        return
    if tipo is None:
        op = input("Tipo:  [Enter]=Proveedor  2=Cliente  3=Otro: ").strip()
        tipo = TIPOS_REVISION.get(op, "Proveedores")
    if desde_año is _PREGUNTAR:
        año_txt = input("¿Desde que año? (Enter = todo el historial): ").strip()
        desde_año = int(año_txt) if año_txt.isdigit() else None

    print(f"\nCorreos de/para: {', '.join(objetivos)}  ->  {tipo}")
    print("Conectando con Outlook y buscando correos (puede tardar)...")
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    inbox, _ = carpetas_del_buzon(outlook)
    raices = []
    try:
        raiz = inbox.Parent
        raiz.Folders
        raices.append(raiz)
    except Exception:
        raices.append(inbox)
    if INCLUIR_ARCHIVO:
        raices += carpetas_de_archivo(outlook, inbox, solo_en_linea=True)
    lista = listar_correos(raices, desde_año, outlook, objetivos)
    print(f"Correos con adjuntos encontrados: {len(lista)}\n")

    nuevos = duplicados = extraidos = errores = movidos = 0
    por_año, por_empresa = {}, {}
    mensajes_vistos = set()
    nuevo_catalogo = not ruta_catalogo.exists()
    with open(ruta_catalogo, "a", newline="", encoding="utf-8-sig") as f:
        catalogo = csv.writer(f)
        if nuevo_catalogo:
            catalogo.writerow(["fecha_revision", "fecha_correo", "carpeta_outlook", "remitente",
                               "contraparte", "tipo", "empresa", "proyecto_sugerido", "asunto",
                               "archivo", "estado", "ruta"])
        for info in lista:
            revisar_cancelacion()
            try:
                mail = (outlook.GetItemFromID(info["id"], info["store"]) if info["store"]
                        else outlook.GetItemFromID(info["id"]))
                adjuntos = [a for a in mail.Attachments
                            if (a.FileName or "") and not es_incrustado(a) and not es_imagen_de_firma(a)]
            except Exception as e:
                errores += 1
                ERRORES.append(f"No se pudo abrir un correo: {e}")
                continue
            if not adjuntos:
                continue
            msg_id = id_mensaje(mail)
            if msg_id and msg_id in mensajes_vistos:  # el mismo correo copiado en otra carpeta
                continue
            if msg_id:
                mensajes_vistos.add(msg_id)
            contraparte = info["contraparte"]
            dominio = dominio_de(contraparte)
            clave = contraparte if dominio in DOMINIOS_PUBLICOS else dominio
            asunto = mail.Subject or ""
            ficha, facturas = identificar_proveedor(mail, contraparte)
            rfc_aprendido = clasificacion.get(clave, {}).get("rfc", "")
            if not ficha and rfc_aprendido:  # esta direccion ya se identifico antes por su RFC
                ficha = ficha_proveedor(rfc=rfc_aprendido)
            if ficha:
                fiso = fiso_del_correo(ficha, facturas, asunto, " ".join(a.FileName for a in adjuntos))
                empresa = nombre_carpeta_proveedor(ficha, fiso)
            else:
                anterior = clasificacion.get(clave, {}).get("empresa") or clave
                empresa = nombre_de(contraparte, mail, clave)
                if anterior != empresa and anterior not in indice.carpetas:
                    renombrar_carpeta_empresa(base, anterior, empresa)
            familia = familia_de(ficha, facturas, contraparte, mail)
            ya_mapeada = indice.carpetas.get(limpiar_nombre(empresa), "")
            if familia.startswith("CLAVE:") and ya_mapeada.startswith("RFC:"):
                familia = ya_mapeada  # misma carpeta = mismo proveedor ya identificado por RFC
            indice.registrar_carpeta(empresa, familia)
            datos_clave = {"tipo": clasificacion.get(clave, {}).get("tipo", tipo),
                           "empresa": limpiar_nombre(empresa)}
            if familia.startswith("RFC:"):
                datos_clave["rfc"] = familia[4:]
            clasificacion[clave] = datos_clave
            fecha = info["fecha"]
            de = remitente(mail)
            try:
                cuerpo = mail.Body or ""
            except Exception:
                cuerpo = ""
            proyecto = detectar_nave(asunto, cuerpo, " ".join(a.FileName for a in adjuntos))
            proyecto = "" if proyecto == CARPETA_SIN_NAVE else proyecto
            carpeta_final = carpeta_empresa(base, tipo, empresa) / f"{fecha.year:04d}" / carpeta_mes(fecha)
            carpeta_final.mkdir(parents=True, exist_ok=True)
            ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
            fila = [ahora, fecha.strftime("%Y-%m-%d"), info["carpeta"], de, contraparte,
                    tipo, empresa, proyecto, asunto]
            for a in adjuntos:
                try:
                    ruta, estado = guardar_documento(indice, familia, a, carpeta_final, limpiar_nombre(a.FileName))
                except Exception as e:
                    errores += 1
                    catalogo.writerow(fila + [a.FileName, f"error: {e}", ""])
                    print(f"    ! No se pudo guardar {a.FileName}: {e}")
                    continue
                if estado == "nuevo":
                    nuevos += 1
                    por_año[fecha.year] = por_año.get(fecha.year, 0) + 1
                    por_empresa[empresa] = por_empresa.get(empresa, 0) + 1
                    catalogo.writerow(fila + [a.FileName, "descargado", str(ruta)])
                    print(f"    + [{empresa}  {fecha.year}/{carpeta_mes(fecha)}] {a.FileName}")
                elif estado == "movido":
                    movidos += 1
                    catalogo.writerow(fila + [a.FileName, "movido a su FISO", str(ruta)])
                    print(f"    > [{empresa}] {a.FileName}  (pasado a la carpeta de su FISO)")
                else:
                    duplicados += 1
                if DESCOMPRIMIR_ZIP and ruta.suffix.lower() == ".zip" and ruta.exists():
                    ext, rep, errs = extraer_zip(ruta, ruta.parent)
                    duplicados += rep
                    for e in errs:
                        errores += 1
                        print(f"    ! {e}")
                        catalogo.writerow(fila + [ruta.name, f"error: {e}", str(ruta)])
                    for nombre_ext, ruta_ext in ext:
                        h = huella(ruta_ext)
                        previo = indice.de_familia(familia).get(h)
                        if previo is not None and previo != ruta_ext and previo.exists():
                            ruta_ext.unlink()  # ya lo teniamos (de otro correo u otra direccion)
                            duplicados += 1
                            continue
                        indice.agregar(familia, ruta_ext)
                        extraidos += 1
                        catalogo.writerow(fila + [nombre_ext, f"extraido de {ruta.name}", str(ruta_ext)])
                        print(f"      └ extraido: {nombre_ext}")
            _borrar_carpetas_vacias(carpeta_final, base)  # si solo traia duplicados
            revisados[info["id"]] = "descargado (todo de jalon)"
            if msg_id:
                revisados["msg:" + msg_id] = "descargado"
            f.flush()
    escribir_json(ruta_estado, revisados)
    escribir_json(ruta_clasif, clasificacion)
    indice.guardar()

    print("\n================ LISTO ================")
    print(f"Correos con adjuntos: {len(lista)}")
    if por_año:
        print("Archivos nuevos por año:")
        for año in sorted(por_año):
            print(f"   {año}: {por_año[año]}")
        print("Archivos nuevos por empresa:")
        for emp, n in sorted(por_empresa.items()):
            print(f"   {emp}: {n}")
    print(f"Archivos nuevos: {nuevos} | extraidos de ZIP: {extraidos} | ya existian (no se duplicaron): {duplicados}")
    if movidos:
        print(f"Pasados a la carpeta de su FISO: {movidos}")
    if errores:
        print(f"Errores: {errores} (ver catalogo)")
    print(f"Carpeta: {base / tipo if SEPARAR_POR_TIPO else base}")
    print(f"Catalogo: {ruta_catalogo}")


def main():
    especiales = [b["carpeta"] for b in cargar_busquedas_especiales()]
    print("¿Que quieres hacer?")
    print("   1) Proveedores (proveedores.txt)")
    if especiales:
        print(f"   2) Busquedas especiales: {', '.join(especiales)}")
        print("   3) Proveedores + busquedas especiales")
    print("   4) Revisar correos uno por uno (clasificar y catalogar)")
    print("   5) Descargar TODO de un proveedor de jalon (sin preguntar uno por uno)")
    opcion = input("Escribe el numero: ").strip()
    if opcion == "4":
        revisar_uno_por_uno()
        return
    if opcion == "5":
        descargar_todo_de_correos()
        return
    if opcion not in ("1", "2", "3"):
        opcion = "3" if especiales else "1"
    if opcion in ("1", "3"):
        try:
            procesar_proveedores()
        except Exception as e:
            print(f"\nOcurrio un error en proveedores: {e}")
    if opcion in ("2", "3"):
        procesar_busquedas_especiales()
    if ERRORES:
        print(f"\nAvisos durante la lectura de correos: {len(ERRORES)}. Primero: {ERRORES[0]}")


def procesar_proveedores():
    global NAVES
    NAVES = cargar_proyectos()
    print(f"Proyectos: {', '.join(NAVES)}")
    proveedores = pedir_proveedores()
    cargar_nombres()
    if not proveedores:
        print("No escribiste ningun correo valido.")
        return

    destino = carpeta_destino()
    destino.mkdir(parents=True, exist_ok=True)
    renombrar_carpetas_anteriores(destino, proveedores)
    sincronizar_nombres(destino, proveedores)
    migrar_carpetas_mes(destino)
    desde = datetime.now() - timedelta(days=DIAS_ATRAS) if DIAS_ATRAS else None

    print(f"\nGuardando en: {destino}")
    print("Conectando con Outlook...")
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")

    inbox, enviados = carpetas_del_buzon(outlook)
    # En ambas carpetas se usa la fecha de ENVIO del correo
    raiz = None
    if BUSCAR_EN_TODO_EL_BUZON:
        try:
            raiz = inbox.Parent
            raiz.Folders  # comprobar que se puede leer
        except Exception:
            raiz = None
            print("No se pudo leer el buzon completo; se buscara en Bandeja de entrada y Enviados.")

    if raiz is not None:
        print(f"Buscando en TODO el buzon: {raiz.FolderPath}")
        busquedas = [(raiz, "SentOn", "buzon")]
    else:
        busquedas = [
            (inbox, "SentOn", "recibido"),
            (enviados, "SentOn", "enviado"),
        ]
    if INCLUIR_ARCHIVO:
        # Si se recorre todo el buzon, su carpeta Archivo ya va incluida:
        # solo se agrega aparte el "Archivo en linea".
        for carpeta in carpetas_de_archivo(outlook, inbox, solo_en_linea=raiz is not None):
            print(f"Tambien se buscara en: {carpeta.FolderPath}")
            busquedas.append((carpeta, "SentOn", "archivo"))
    por_año = {}
    mas_antiguo_global = None

    registro = destino / "registro.csv"
    encabezado = ["fecha_ejecucion", "proveedor", "nave", "tipo", "fecha_correo",
                  "asunto", "archivo", "ruta", "origen"]
    if registro.exists():
        with open(registro, encoding="utf-8-sig") as r:
            primera = r.readline()
        if "origen" not in primera:  # registro de la version anterior
            anterior = registro.with_name("registro_anterior.csv")
            if anterior.exists():
                anterior.unlink()
            registro.rename(anterior)
    nuevo_registro = not registro.exists()
    guardados = repetidos = extraidos = 0
    errores_zip = []
    por_nave = {}
    parecidos = {}
    print(f"Proveedores: {', '.join(proveedores)}")
    print(f"Buscando desde: {desde.strftime('%Y-%m-%d') if desde else 'todo el historial'}\n")

    with open(registro, "a", newline="", encoding="utf-8-sig") as f:
        log = csv.writer(f)
        if nuevo_registro:
            log.writerow(encabezado)

        for carpeta_raiz, campo_fecha, tipo_busqueda in busquedas:
            recorrido = (recorrer_buzon(carpeta_raiz) if tipo_busqueda in ("buzon", "archivo")
                         else recorrer_carpetas(carpeta_raiz))
            for carpeta in recorrido:
                revisados = coinciden = 0
                mas_antiguo = None
                for mail, fecha in correos_con_adjuntos(carpeta, campo_fecha, desde):
                    revisados += 1
                    if mas_antiguo is None or fecha < mas_antiguo:
                        mas_antiguo = fecha
                    tipo = tipo_busqueda
                    if tipo in ("buzon", "archivo"):  # recibidos y enviados mezclados
                        de = remitente(mail)
                        tipo = "recibido" if any(de == p for p in proveedores) else "enviado"
                    if tipo == "recibido":
                        de = remitente(mail)
                        coincide = [p for p in proveedores if de == p]
                        # Diagnostico: remitentes del mismo dominio que el proveedor
                        if not coincide:
                            for p in proveedores:
                                if "@" in de and de.split("@")[-1] == p.split("@")[-1]:
                                    parecidos[de] = parecidos.get(de, 0) + 1
                    else:
                        para = destinatarios(mail)
                        coincide = [p for p in proveedores if p in para]
                    if not coincide:
                        continue
                    coinciden += 1
                    por_año[fecha.year] = por_año.get(fecha.year, 0) + 1

                    asunto = mail.Subject or ""
                    try:
                        cuerpo = mail.Body or ""
                    except Exception:
                        cuerpo = ""

                    for adjunto in mail.Attachments:
                        nombre = adjunto.FileName or ""
                        if not nombre or not debe_guardarse(nombre) or es_incrustado(adjunto):
                            continue
                        nave = detectar_nave(asunto, cuerpo, nombre)
                        for proveedor in coincide:
                            if proveedor not in ALIAS:
                                nombre_de(proveedor, mail, proveedor)
                                if proveedor in ALIAS:  # se aprendio: renombrar carpetas con el correo
                                    renombrar_carpetas_anteriores(destino, [proveedor])
                            carpeta_final = (destino / limpiar_nombre(nave) / carpeta_proveedor(proveedor)
                                             / f"{fecha.year:04d}" / carpeta_mes(fecha))
                            carpeta_final.mkdir(parents=True, exist_ok=True)
                            ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
                            try:
                                ruta_guardada, es_nuevo = guardar_adjunto_sin_duplicar(
                                    adjunto, carpeta_final / limpiar_nombre(nombre))
                            except Exception as e:
                                ERRORES.append(f"{nombre}: {e}")
                                print(f"    ! No se pudo guardar {nombre}: {e}")
                                continue
                            ruta = ruta_guardada
                            if not es_nuevo:
                                repetidos += 1
                            else:
                                guardados += 1
                                por_nave[nave] = por_nave.get(nave, 0) + 1
                                log.writerow([ahora, proveedor, nave, tipo, fecha.strftime("%Y-%m-%d"),
                                              asunto, nombre, str(ruta), "adjunto"])
                                print(f"    + [{nave}] {nombre}")

                            # Descomprimir ZIP (tambien si ya estaba guardado, por si falto algo)
                            if DESCOMPRIMIR_ZIP and ruta_guardada.suffix.lower() == ".zip":
                                nuevos, rep, errs = extraer_zip(ruta_guardada, carpeta_final)
                                repetidos += rep
                                errores_zip += errs
                                for e in errs:
                                    print(f"    ! {e}")
                                for nombre_ext, ruta_ext in nuevos:
                                    extraidos += 1
                                    por_nave[nave] = por_nave.get(nave, 0) + 1
                                    log.writerow([ahora, proveedor, nave, tipo, fecha.strftime("%Y-%m-%d"),
                                                  asunto, nombre_ext, str(ruta_ext),
                                                  f"extraido de {ruta_guardada.name}"])
                                    print(f"      └ extraido: {nombre_ext}")
                if revisados:
                    print(f"  {carpeta.FolderPath}: {revisados} correos con adjuntos "
                          f"(el mas antiguo: {mas_antiguo.strftime('%Y-%m-%d')}), "
                          f"{coinciden} del proveedor")
                    if mas_antiguo_global is None or mas_antiguo < mas_antiguo_global:
                        mas_antiguo_global = mas_antiguo

    sincronizar_nombres(destino, proveedores)  # recordar los nombres usados en esta corrida
    print("\n================ LISTO ================")
    if por_año:
        print("Correos del proveedor con adjuntos, por año:")
        for año in sorted(por_año):
            print(f"   {año}: {por_año[año]}")
    else:
        print("No se encontraron correos de los proveedores con adjuntos.")
    if mas_antiguo_global is not None:
        print(f"Correo con adjuntos mas antiguo que Outlook tiene disponible: "
              f"{mas_antiguo_global.strftime('%Y-%m-%d')}")
        if (datetime.now() - datetime(mas_antiguo_global.year, mas_antiguo_global.month,
                                      mas_antiguo_global.day)).days < 400:
            print("  OJO: Outlook solo tiene correos recientes descargados. Los años anteriores")
            print("  estan en el servidor pero no en tu computadora: hay que cambiar en Outlook")
            print("  'Correo electronico sin conexion' a 'Todo' (ver instrucciones).")
    if not guardados and parecidos:
        print("No hubo coincidencias exactas, pero encontre estos remitentes del mismo dominio:")
        for correo, n in sorted(parecidos.items(), key=lambda x: -x[1]):
            print(f"   {correo}  ({n} correos)")
        print("Si alguno es tu proveedor, usa ese correo.")
    if ERRORES:
        print(f"Errores al leer {len(ERRORES)} correo(s). Primero: {ERRORES[0]}")
    print(f"Adjuntos nuevos guardados: {guardados}")
    if DESCOMPRIMIR_ZIP:
        print(f"Archivos extraidos de ZIP: {extraidos}")
    if errores_zip:
        print(f"ZIP con problemas: {len(errores_zip)} (ver arriba los mensajes con '!')")
    for nave, n in sorted(por_nave.items()):
        print(f"   {nave}: {n}")
    if repetidos:
        print(f"Ya existian (no se duplicaron): {repetidos}")
    print(f"Carpeta: {destino}")
    print(f"Registro: {registro}")


if __name__ == "__main__" and "--organizar" in sys.argv:
    try:
        organizar_carpeta_datos()
    except Exception as e:
        print(f"\nOcurrio un error: {e}")
    input("\nEnter para salir...")
    sys.exit(0)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nOcurrio un error: {e}")
    input("\nEnter para salir...")
