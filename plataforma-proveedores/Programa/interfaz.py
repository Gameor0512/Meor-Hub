# -*- coding: utf-8 -*-
"""
Interfaz grafica para buscar_documentos_proveedor.py
Doble clic en BuscarDocumentos.exe (o:  py interfaz.py)
"""

import builtins
import os
import queue
import re
import sys
import threading
import traceback
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter.scrolledtext import ScrolledText
except BaseException:  # sin Tkinter no hay ventana: dejar el error por escrito
    _dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    (_dir / "error_interfaz.txt").write_text("Falta Tkinter:\n" + traceback.format_exc(), encoding="utf-8")
    raise

TITULO = "Buscar documentos de proveedores - Meor"


def _carpeta_exe() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


def error_fatal(texto: str):
    """Si algo falla al abrir, lo guarda en error_interfaz.txt y lo muestra."""
    try:
        (_carpeta_exe() / "error_interfaz.txt").write_text(texto, encoding="utf-8")
    except Exception:
        pass
    try:
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(TITULO, "No se pudo abrir el programa.\n\n" + texto[-1500:] +
                             "\n\n(El detalle quedo en error_interfaz.txt)")
        r.destroy()
    except Exception:
        pass


try:
    import buscar_documentos_proveedor as motor
except BaseException:
    error_fatal("Error al cargar buscar_documentos_proveedor:\n" + traceback.format_exc())
    sys.exit(1)

try:
    import base_datos_excel as bdx
except BaseException:
    error_fatal("Error al cargar base_datos_excel:\n" + traceback.format_exc())
    sys.exit(1)

CARPETA_PROGRAMA = motor.carpeta_datos()  # donde se guardan los datos (base de datos)
RUTA_EXCEL = motor.ruta_excel()


class SalidaEnVentana:
    """Manda todo lo que el script imprime a la ventana."""

    def __init__(self, cola):
        self.cola = cola

    def write(self, texto):
        if texto:
            self.cola.put(texto)

    def flush(self):
        pass


def sin_consola(*_args, **_kwargs):
    # La interfaz pasa todos los datos; si algo pidiera escribir en consola, se responde vacio.
    return ""


# ============================ MARCA MEOR ============================
# Tokens del MEOR Design System (navy dominante, amarillo solo como acento, grises frios)
NAVY_900, NAVY_800, NAVY_700, NAVY_100, NAVY_50 = "#0C1C33", "#142D4E", "#1F3D63", "#DCE3EC", "#EEF2F6"
AMARILLO, AMARILLO_600 = "#FFC400", "#E0AC00"
GRIS_900, GRIS_700, GRIS_600, GRIS_500 = "#1E242C", "#4D5763", "#6B7684", "#8C96A3"
GRIS_400, GRIS_300, GRIS_200, GRIS_100, GRIS_50 = "#AEB7C2", "#C9D0D8", "#E0E1E2", "#EEF0F2", "#F6F7F8"
BLANCO = "#FFFFFF"
FONDO = "#F3F5F7"            # fondo de pagina (las tarjetas van en blanco)
FUENTE = "Segoe UI"          # se cambia a Lato si se pudo cargar
ESCALA = 1.0                 # escala de pantalla de Windows (1.25, 1.5...)
CARPETA_ASSETS = motor.junto_al_programa("assets")


def S(n):
    """Pixeles escalados segun la escala de pantalla, para que todo se vea proporcionado."""
    return int(round(n * ESCALA))


def preparar_pantalla():
    """Nitidez en Windows: avisar que el programa soporta escala (125 %, 150 %...), para que
    Windows no estire la ventana (eso es lo que la hacia ver borrosa). Y cargar Lato."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    try:
        import ctypes
        for ttf in (CARPETA_ASSETS / "fonts").glob("*.ttf"):
            ctypes.windll.gdi32.AddFontResourceExW(str(ttf), 0x10, 0)  # FR_PRIVATE: solo este programa
    except Exception:
        pass


preparar_pantalla()


def tarjeta(padre, titulo=None, padding=20):
    """Tarjeta blanca con linea fina (estilo MEOR: sin sombras, esquinas rectas)."""
    borde = tk.Frame(padre, bg=GRIS_200)
    interior = tk.Frame(borde, bg=BLANCO)
    interior.pack(fill="both", expand=True, padx=1, pady=1)
    cuerpo = ttk.Frame(interior, padding=S(padding))
    cuerpo.pack(fill="both", expand=True)
    if titulo:
        ttk.Label(cuerpo, text=titulo.upper(), style="Seccion.TLabel").pack(anchor="w", pady=(0, S(12)))
    return borde, cuerpo


class Pestanas(tk.Frame):
    """Pestanas con estilo MEOR: texto, y regla amarilla de 3px bajo la activa."""

    def __init__(self, master, fondo=FONDO):
        super().__init__(master, bg=fondo)
        self.fondo = fondo
        self.barra = tk.Frame(self, bg=fondo)
        self.barra.pack(fill="x")
        tk.Frame(self, bg=GRIS_200, height=1).pack(fill="x")
        self.cuerpo = tk.Frame(self, bg=fondo)
        self.cuerpo.pack(fill="both", expand=True)
        self.items = []

    def add(self, marco, texto):
        caja = tk.Frame(self.barra, bg=self.fondo, cursor="hand2")
        caja.pack(side="left", padx=(0, S(28)))
        etiqueta = tk.Label(caja, text=texto, bg=self.fondo, fg=GRIS_600, font=(FUENTE, 11),
                            pady=S(8), cursor="hand2")
        etiqueta.pack()
        regla = tk.Frame(caja, height=max(2, S(3)), bg=self.fondo)
        regla.pack(fill="x")
        for w in (caja, etiqueta):
            w.bind("<Button-1>", lambda e, m=marco: self.select(m))
        self.items.append((marco, etiqueta, regla))
        if len(self.items) == 1:
            self.select(marco)

    def select(self, marco):
        for m, etiqueta, regla in self.items:
            activo = m is marco
            etiqueta.configure(fg=NAVY_800 if activo else GRIS_600, font=(FUENTE, 11, "bold" if activo else "normal"))
            regla.configure(bg=AMARILLO if activo else self.fondo)
            if activo:
                m.pack(fill="both", expand=True)
            else:
                m.pack_forget()


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        global FUENTE, ESCALA
        try:
            ESCALA = max(1.0, round(self.winfo_fpixels("1i") / 96.0, 2))
        except Exception:
            ESCALA = 1.0
        try:
            from tkinter import font as tkfont
            if "Lato" in tkfont.families(self):
                FUENTE = "Lato"
        except Exception:
            pass
        self.title(TITULO)
        ancho = min(int(self.winfo_screenwidth() * 0.92), S(1320))
        alto = min(int(self.winfo_screenheight() * 0.88), S(860))
        x = max(0, (self.winfo_screenwidth() - ancho) // 2)
        y = max(0, (self.winfo_screenheight() - alto) // 3)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")
        self.minsize(min(ancho, S(1000)), min(alto, S(600)))
        try:
            self.state("zoomed")   # Windows: abrir maximizada para que todo se vea
        except Exception:
            pass
        self.configure(bg=FONDO)
        self._icono()
        self.cola = queue.Queue()
        self.hilo = None
        self._estilos()
        self._construir()
        self._cargar_valores()
        self.after(100, self._leer_cola)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

    def _geo(self, ventana, ancho, alto):
        ventana.geometry(f"{S(ancho)}x{S(alto)}")

    # ------------------------------------------------------------------ UI
    def _icono(self):
        try:
            if sys.platform == "win32" and (CARPETA_ASSETS / "meor.ico").exists():
                self.iconbitmap(default=str(CARPETA_ASSETS / "meor.ico"))
            self._img_icono = tk.PhotoImage(file=str(CARPETA_ASSETS / "icono_256.png"))
            self.iconphoto(True, self._img_icono)
        except Exception:
            pass

    def _indicadores(self, e):
        """Casillas y opciones con imagenes MEOR (azul marino, palomita blanca), nitidas en cualquier escala."""
        tamanos = [16, 20, 24, 28, 32]
        t = min(tamanos, key=lambda x: abs(x - 16 * ESCALA))
        self._imgs = {}
        try:
            for tipo in ("check", "radio"):
                for estado in ("off", "on", "dis", "dis_on"):
                    self._imgs[f"{tipo}_{estado}"] = tk.PhotoImage(
                        file=str(CARPETA_ASSETS / f"{tipo}_{estado}_{t}.png"))
            for tipo, clase in (("check", "Checkbutton"), ("radio", "Radiobutton")):
                nombre = f"Meor.{tipo}"
                e.element_create(nombre, "image", self._imgs[f"{tipo}_off"],
                                 ("disabled", "selected", self._imgs[f"{tipo}_dis_on"]),
                                 ("disabled", self._imgs[f"{tipo}_dis"]),
                                 ("selected", self._imgs[f"{tipo}_on"]), border=0, sticky="")
                e.layout(f"T{clase}", [(f"{clase}.padding", {"sticky": "nswe", "children": [
                    (nombre, {"side": "left", "sticky": ""}),
                    (f"{clase}.focus", {"side": "left", "sticky": "w", "children": [
                        (f"{clase}.label", {"sticky": "nswe"})]})]})])
        except Exception:
            pass  # si algo falla se quedan las casillas normales

    def _estilos(self):
        e = ttk.Style(self)
        try:
            e.theme_use("clam")
        except tk.TclError:
            pass
        f = FUENTE
        self.option_add("*Font", (f, 10))
        self.option_add("*Toplevel.background", BLANCO)
        for clave, valor in (("background", BLANCO), ("foreground", GRIS_900), ("selectBackground", NAVY_100),
                             ("selectForeground", NAVY_800), ("relief", "flat"), ("highlightThickness", 1),
                             ("highlightBackground", GRIS_300), ("highlightColor", AMARILLO)):
            self.option_add(f"*Listbox.{clave}", valor)
        for clave, valor in (("background", BLANCO), ("foreground", GRIS_900), ("activeBackground", NAVY_50),
                             ("activeForeground", NAVY_800), ("relief", "flat"), ("borderWidth", 1)):
            self.option_add(f"*Menu.{clave}", valor)
        self.option_add("*TCombobox*Listbox.font", (f, 10))

        e.configure(".", background=BLANCO, foreground=GRIS_900, font=(f, 10), bordercolor=GRIS_300,
                    lightcolor=BLANCO, darkcolor=BLANCO, troughcolor=GRIS_100, focuscolor=BLANCO,
                    selectbackground=NAVY_100, selectforeground=NAVY_800)
        e.configure("TFrame", background=BLANCO)
        e.configure("Fondo.TFrame", background=FONDO)
        e.configure("TLabel", background=BLANCO, foreground=GRIS_900, font=(f, 10))
        e.configure("Fondo.TLabel", background=FONDO)
        e.configure("Titulo.TLabel", foreground=NAVY_800, font=(f, 16, "bold"))
        e.configure("Sub.TLabel", foreground=GRIS_600, font=(f, 9))
        e.configure("Seccion.TLabel", foreground=NAVY_800, font=(f, 9, "bold"))
        e.configure("Campo.TLabel", foreground=GRIS_700, font=(f, 10, "bold"))
        e.configure("Estado.TLabel", foreground=NAVY_800, font=(f, 10, "bold"))

        # Botones (relief raised = borde visible de 1px; esquinas rectas; MAYUSCULAS)
        pad_sec, pad_pri = (S(14), S(8)), (S(24), S(10))
        e.configure("TButton", background=BLANCO, foreground=NAVY_800, bordercolor=GRIS_300,
                    lightcolor=BLANCO, darkcolor=BLANCO, relief="raised", borderwidth=1,
                    font=(f, 9, "bold"), padding=pad_sec, anchor="center")
        e.map("TButton",
              background=[("disabled", GRIS_50), ("pressed", NAVY_100), ("active", NAVY_50)],
              foreground=[("disabled", GRIS_400)],
              bordercolor=[("disabled", GRIS_200), ("active", NAVY_800)],
              lightcolor=[("disabled", GRIS_50), ("pressed", NAVY_100), ("active", NAVY_50)],
              darkcolor=[("disabled", GRIS_50), ("pressed", NAVY_100), ("active", NAVY_50)],
              relief=[("pressed", "raised")])
        for nombre in ("Primario.TButton", "Grande.TButton"):
            e.configure(nombre, background=NAVY_800, foreground=BLANCO, bordercolor=NAVY_800,
                        lightcolor=NAVY_800, darkcolor=NAVY_800, font=(f, 10, "bold"), padding=pad_pri)
            e.map(nombre,
                  background=[("disabled", GRIS_300), ("pressed", NAVY_900), ("active", NAVY_700)],
                  foreground=[("disabled", BLANCO)],
                  bordercolor=[("disabled", GRIS_300), ("pressed", NAVY_900), ("active", NAVY_700)],
                  lightcolor=[("disabled", GRIS_300), ("pressed", NAVY_900), ("active", NAVY_700)],
                  darkcolor=[("disabled", GRIS_300), ("pressed", NAVY_900), ("active", NAVY_700)])
        e.configure("TMenubutton", background=BLANCO, foreground=NAVY_800, bordercolor=GRIS_300,
                    lightcolor=BLANCO, darkcolor=BLANCO, arrowcolor=NAVY_800, relief="raised",
                    font=(f, 9, "bold"), padding=pad_sec, arrowsize=S(9))
        e.map("TMenubutton", background=[("active", NAVY_50)], bordercolor=[("active", NAVY_800)],
              lightcolor=[("active", NAVY_50)], darkcolor=[("active", NAVY_50)])

        # Botones compactos de herramientas (junto a las pestanas)
        e.configure("Herramienta.TButton", font=(f, 8, "bold"), padding=(S(12), S(6)))
        e.configure("Herramienta.TMenubutton", font=(f, 8, "bold"), padding=(S(12), S(6)), arrowsize=S(7))

        # Campos
        for campo in ("TEntry", "TCombobox"):
            e.configure(campo, fieldbackground=BLANCO, foreground=GRIS_900, bordercolor=GRIS_300,
                        lightcolor=BLANCO, darkcolor=BLANCO, insertcolor=NAVY_800, padding=(S(8), S(6)),
                        arrowcolor=NAVY_800, background=BLANCO, arrowsize=S(12))
            e.map(campo, bordercolor=[("focus", AMARILLO), ("active", GRIS_400)],
                  lightcolor=[("focus", AMARILLO)],
                  fieldbackground=[("readonly", BLANCO), ("disabled", GRIS_100)],
                  background=[("readonly", BLANCO), ("active", BLANCO), ("pressed", NAVY_50)],
                  foreground=[("disabled", GRIS_500)], selectbackground=[("readonly", BLANCO)],
                  selectforeground=[("readonly", GRIS_900)])
        for opcion in ("TRadiobutton", "TCheckbutton"):
            e.configure(opcion, background=BLANCO, foreground=GRIS_900, font=(f, 10), focuscolor=BLANCO,
                        padding=(0, S(5)), indicatorbackground=BLANCO, indicatorforeground=NAVY_800)
            e.map(opcion, background=[("active", BLANCO)], foreground=[("disabled", GRIS_400)])
        self._indicadores(e)

        e.configure("Meor.Horizontal.TProgressbar", troughcolor=GRIS_100, background=AMARILLO,
                    bordercolor=GRIS_100, lightcolor=AMARILLO, darkcolor=AMARILLO, thickness=S(4))
        e.configure("Treeview", background=BLANCO, fieldbackground=BLANCO, foreground=GRIS_900,
                    bordercolor=GRIS_200, rowheight=S(32), font=(f, 10), relief="flat")
        e.map("Treeview", background=[("selected", NAVY_100)], foreground=[("selected", NAVY_800)])
        e.configure("Treeview.Heading", background=NAVY_800, foreground=BLANCO, font=(f, 9, "bold"),
                    relief="flat", bordercolor=NAVY_800, lightcolor=NAVY_800, darkcolor=NAVY_800,
                    padding=(S(10), S(9)))
        e.map("Treeview.Heading", background=[("active", NAVY_700)])
        for barra in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            e.configure(barra, background=GRIS_200, troughcolor=BLANCO, bordercolor=BLANCO,
                        lightcolor=GRIS_200, darkcolor=GRIS_200, arrowcolor=GRIS_600, gripcount=0,
                        arrowsize=S(12))
            e.map(barra, background=[("active", GRIS_300)])
        e.configure("TLabelframe", background=BLANCO, bordercolor=GRIS_200, relief="solid")
        e.configure("TLabelframe.Label", background=BLANCO, foreground=NAVY_800, font=(f, 9, "bold"))

    def _encabezado(self):
        barra = tk.Frame(self, bg=NAVY_800, height=S(64))
        barra.pack(fill="x")
        barra.pack_propagate(False)
        try:
            archivo = "logo_blanco@2x.png" if ESCALA >= 1.5 else "logo_blanco.png"
            self._img_logo = tk.PhotoImage(file=str(CARPETA_ASSETS / archivo))
            if ESCALA >= 1.5 and ESCALA < 2:   # 2x es un poco grande a 150 %: reducir a 3/4
                self._img_logo = self._img_logo.zoom(3).subsample(4)
            tk.Label(barra, image=self._img_logo, bg=NAVY_800).pack(side="left", padx=(S(28), 0))
        except Exception:
            tk.Label(barra, text="meor", bg=NAVY_800, fg=BLANCO, font=(FUENTE, 20, "bold")).pack(
                side="left", padx=(S(28), 0))
        tk.Frame(barra, bg="#2E5079", width=1).pack(side="left", fill="y", padx=S(20), pady=S(16))
        textos = tk.Frame(barra, bg=NAVY_800)
        textos.pack(side="left")
        tk.Label(textos, text="Documentos de proveedores", bg=NAVY_800, fg=BLANCO,
                 font=(FUENTE, 13, "bold")).pack(anchor="w")
        tk.Label(textos, text="Outlook  ·  Base de datos  ·  Expedientes por FISO", bg=NAVY_800, fg=GRIS_400,
                 font=(FUENTE, 9)).pack(anchor="w")
        tk.Frame(self, bg=AMARILLO, height=max(2, S(3))).pack(fill="x")   # regla amarilla de marca

    def _pie(self):
        pie = tk.Frame(self, bg=BLANCO)
        pie.pack(side="bottom", fill="x")
        tk.Frame(pie, bg=GRIS_200, height=1).pack(fill="x")
        tk.Label(pie, text="MEOR  ·  Uso interno", bg=BLANCO, fg=GRIS_500, font=(FUENTE, 8),
                 pady=S(6)).pack(side="left", padx=S(28))
        tk.Label(pie, textvariable=self.estado_bd_pie, bg=BLANCO, fg=GRIS_500, font=(FUENTE, 8),
                 pady=S(6)).pack(side="right", padx=S(28))

    def _construir(self):
        self.estado_bd_pie = tk.StringVar(value=f"Base de datos: {RUTA_EXCEL}")
        self._encabezado()
        self._pie()

        pagina = ttk.Frame(self, padding=(S(28), S(14), S(28), S(16)), style="Fondo.TFrame")
        pagina.pack(fill="both", expand=True)
        self.pestanas = Pestanas(pagina)
        self.pestanas.pack(fill="both", expand=True)
        raiz = ttk.Frame(self.pestanas.cuerpo, padding=(0, S(16), 0, 0), style="Fondo.TFrame")
        self.tab_bd = ttk.Frame(self.pestanas.cuerpo, padding=(0, S(16), 0, 0), style="Fondo.TFrame")
        self.pestanas.add(raiz, "Descargar documentos")
        self.pestanas.add(self.tab_bd, "Base de datos de proveedores")

        # Dos columnas: formulario (izquierda) y actividad (derecha)
        raiz.columnconfigure(0, weight=11, uniform="col")
        raiz.columnconfigure(1, weight=9, uniform="col")
        raiz.rowconfigure(0, weight=1)
        izquierda = ttk.Frame(raiz, style="Fondo.TFrame")
        izquierda.grid(row=0, column=0, sticky="nsew", padx=(0, S(16)))
        derecha = ttk.Frame(raiz, style="Fondo.TFrame")
        derecha.grid(row=0, column=1, sticky="nsew")

        # --- Datos
        caja, self.marco_datos = tarjeta(izquierda, "Qué descargar", padding=18)
        caja.pack(fill="both", expand=True)
        d = self.marco_datos
        ttk.Label(d, text="Acción", style="Campo.TLabel").pack(anchor="w")
        self.modo = tk.StringVar(value="todo")
        self._opciones_modo = {
            "Descargar todo de ciertos correos o proveedores": "todo",
            "Buscar por palabra clave (todo el buzón)": "palabra",
            "Proveedores de proveedores.txt, clasificados por proyecto": "proveedores",
            "Búsquedas especiales (EL VALLE - FIDEICOMISO 5481)": "especiales",
        }
        self.modo_texto = tk.StringVar(value=next(iter(self._opciones_modo)))
        self.cmb_modo = ttk.Combobox(d, textvariable=self.modo_texto, state="readonly",
                                     values=list(self._opciones_modo))
        self.cmb_modo.pack(fill="x", pady=(S(6), S(14)))

        def _cambio_modo(_e=None):
            self.modo.set(self._opciones_modo.get(self.modo_texto.get(), "todo"))
            self.cmb_modo.selection_clear()
            self._actualizar_modo()
        self.cmb_modo.bind("<<ComboboxSelected>>", _cambio_modo)

        cabecera = ttk.Frame(d)
        cabecera.pack(fill="x")
        self.lbl_campo = ttk.Label(cabecera, text="Correos o dominios", style="Campo.TLabel")
        self.lbl_campo.pack(side="left")
        self.btn_elegir_bd = ttk.Button(cabecera, text="ELEGIR DE LA BASE DE DATOS", command=self._elegir_de_bd)
        self.btn_elegir_bd.pack(side="right")
        self.txt_correos = tk.Text(d, height=3, font=(FUENTE, 10), wrap="word",
                                   relief="flat", bd=0, padx=S(10), pady=S(8), fg=GRIS_900, bg=BLANCO,
                                   insertbackground=NAVY_800, highlightthickness=1,
                                   highlightbackground=GRIS_300, highlightcolor=AMARILLO)
        self.txt_correos.pack(fill="x", pady=(S(8), 0))
        self.lbl_ayuda = ttk.Label(d, style="Sub.TLabel",
                                   text="Uno por línea o separados por coma.  @empresa.com = todos los de esa empresa.")
        self.lbl_ayuda.pack(anchor="w", pady=(S(6), S(14)))
        d.bind("<Configure>", lambda e: self.lbl_ayuda.configure(wraplength=max(S(200), e.width - S(8))), add="+")

        fila = ttk.Frame(d)
        fila.pack(fill="x")
        fila.columnconfigure(0, weight=1)
        fila.columnconfigure(1, weight=1)
        col1, col2 = ttk.Frame(fila), ttk.Frame(fila)
        col1.grid(row=0, column=0, sticky="ew", padx=(0, S(12)))
        col2.grid(row=0, column=1, sticky="ew")
        ttk.Label(col1, text="Tipo", style="Campo.TLabel").pack(anchor="w")
        self.tipo = tk.StringVar(value="Proveedores")
        self.cmb_tipo = ttk.Combobox(col1, textvariable=self.tipo, state="readonly",
                                     values=list(motor.TIPOS_REVISION.values()))
        self.cmb_tipo.pack(fill="x", pady=(S(6), 0))
        ttk.Label(col2, text="Desde el año  (vacío = todo)", style="Campo.TLabel").pack(anchor="w")
        self.año = tk.StringVar(value="")
        self.ent_año = ttk.Entry(col2, textvariable=self.año)
        self.ent_año.pack(fill="x", pady=(S(6), 0))

        self.recordar = tk.BooleanVar(value=True)
        self.chk_recordar = ttk.Checkbutton(d, text="Recordar estos correos para la próxima vez",
                                            variable=self.recordar)
        self.chk_recordar.pack(anchor="w", pady=(S(10), S(4)))

        # --- Barra fija abajo: carpeta destino + ejecutar (siempre visible, aunque la pantalla sea chica)
        barra_caja, barra = tarjeta(raiz, None, padding=14)
        barra_caja.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(S(14), 0))
        barra.columnconfigure(3, weight=1)
        ttk.Label(barra, text="BUZÓN", style="Campo.TLabel").grid(row=0, column=0, sticky="w", padx=(0, S(12)))
        self.buzon = tk.StringVar()
        self.cmb_buzon = ttk.Combobox(barra, textvariable=self.buzon, state="readonly", width=30,
                                      postcommand=lambda: self._cargar_buzones(abrir=True))
        self.cmb_buzon.grid(row=0, column=1, sticky="w", padx=(0, S(24)))
        self.cmb_buzon.bind("<<ComboboxSelected>>", lambda e: (self.cmb_buzon.selection_clear(), self._guardar_buzon()))
        ttk.Label(barra, text="GUARDAR EN", style="Campo.TLabel").grid(row=0, column=2, sticky="w", padx=(0, S(12)))
        self.carpeta = tk.StringVar()
        ttk.Entry(barra, textvariable=self.carpeta).grid(row=0, column=3, sticky="ew")
        ttk.Button(barra, text="ELEGIR CARPETA…", command=self._elegir_carpeta).grid(row=0, column=4, padx=(S(8), S(24)))
        self.btn_ejecutar = ttk.Button(barra, text="EJECUTAR", style="Primario.TButton", command=self._ejecutar)
        self.btn_ejecutar.grid(row=0, column=5)
        self.btn_detener = ttk.Button(barra, text="DETENER", command=self._detener, state="disabled")
        self.btn_detener.grid(row=0, column=6, padx=(S(10), 0))

        # --- Actividad (derecha)
        caja, act = tarjeta(derecha, "Actividad", padding=18)
        caja.pack(fill="both", expand=True)
        self.estado = tk.StringVar(value="Listo. Outlook clásico debe estar abierto antes de ejecutar.")
        ttk.Label(act, textvariable=self.estado, style="Estado.TLabel", wraplength=S(420)).pack(anchor="w")
        self.progreso = ttk.Progressbar(act, mode="indeterminate", style="Meor.Horizontal.TProgressbar")
        self.progreso.pack(fill="x", pady=(S(10), S(12)))
        self.log = ScrolledText(act, height=6, font=("Consolas", 9), state="disabled", wrap="word",
                                background=NAVY_900, foreground=GRIS_100, insertbackground=BLANCO,
                                relief="flat", bd=0, padx=S(14), pady=S(12), highlightthickness=0)
        self.log.pack(fill="both", expand=True)
        self.log.tag_config("nuevo", foreground="#9FD88B")
        self.log.tag_config("error", foreground="#F4A39C")
        self.log.tag_config("titulo", foreground=AMARILLO)

        # Herramientas: en la misma linea de las pestanas, a la derecha (siempre visibles)
        her = tk.Frame(self.pestanas.barra, bg=FONDO)
        her.pack(side="right", anchor="center")
        botones = [("ABRIR CARPETA", self._abrir_carpeta),
                   ("ORGANIZAR CARPETA", lambda: self._ejecutar("organizar")),
                   ("PROVEEDORES SIN REGISTRAR", self._sin_registrar)]
        for texto, cmd in botones:
            ttk.Button(her, text=texto, style="Herramienta.TButton", command=cmd).pack(side="left", padx=(S(8), 0))
        menu_archivos = ttk.Menubutton(her, text="CONFIGURACIÓN", style="Herramienta.TMenubutton")
        menu = tk.Menu(menu_archivos, tearoff=False)
        for texto, archivo in [
            ("Nombres de empresas (nombres.txt)", "nombres.txt"),
            ("Base de datos de proveedores (Excel)", motor.BASE_DATOS_EXCEL),
            ("Proveedores (proveedores.txt)", "proveedores.txt"),
            ("Proyectos / naves (proyectos.txt)", "proyectos.txt"),
            ("Búsquedas especiales (busquedas_especiales.txt)", "busquedas_especiales.txt"),
        ]:
            menu.add_command(label=texto, command=lambda a=archivo: self._abrir_archivo(a))
        menu_archivos["menu"] = menu
        menu_archivos.pack(side="left", padx=(S(8), 0))

        self._construir_base_datos(self.tab_bd)

    # ------------------------------------------------------------ valores
    def _cargar_valores(self):
        try:
            ultima = motor.junto_al_programa("ultima_carpeta.txt").read_text(encoding="utf-8").strip()
        except Exception:
            ultima = ""
        # En otra computadora la ruta guardada no existe: usar la carpeta donde esta el programa
        self.carpeta.set(ultima if ultima and Path(ultima).exists() else str(CARPETA_PROGRAMA))
        try:
            buzon = motor.junto_al_programa("buzon.txt").read_text(encoding="utf-8").strip()
        except Exception:
            buzon = ""
        self.buzon.set(buzon or (motor.BUZON or ""))
        motor.BUZON = self.buzon.get().strip() or None
        # Si Outlook ya esta abierto, cargar sus cuentas (sin abrirlo a la fuerza)
        self.after(500, lambda: self._cargar_buzones(abrir=False))
        archivo = motor.junto_al_programa("revisar.txt")
        if archivo.exists():
            correos = []
            for linea in archivo.read_text(encoding="utf-8").splitlines():
                linea = linea.split("#")[0].strip()
                if linea:
                    correos += [c.strip() for c in linea.replace(";", ",").split(",") if c.strip()]
            self.txt_correos.insert("1.0", "\n".join(correos))
        self._actualizar_modo()

    # ------------------------------------------------------------ buzon de Outlook
    def _cargar_buzones(self, abrir=True):
        """Llena la lista con las cuentas del Outlook de escritorio."""
        try:
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except Exception:
                pass
            if abrir:
                self.estado.set("Leyendo las cuentas de Outlook…")
                self.configure(cursor="watch")
                self.update_idletasks()
            nombres = motor.listar_buzones(abrir_outlook=abrir)
        except Exception as e:
            nombres = None
            if abrir:
                self._escribir(f"! No pude leer las cuentas de Outlook: {e}\n")
        finally:
            self.configure(cursor="")
        if not nombres:
            if abrir:
                self.estado.set("No pude leer las cuentas de Outlook. Abre Outlook clásico y vuelve a intentar.")
            return
        if abrir:
            self.estado.set(f"Cuentas de Outlook: {len(nombres)}. Escoge una.")
        self.cmb_buzon.configure(values=nombres)
        actual = self.buzon.get().strip()
        if actual not in nombres:
            parecidos = [n for n in nombres if actual and actual.lower() in n.lower()]
            self.buzon.set(parecidos[0] if parecidos else nombres[0])
            self._guardar_buzon()

    def _guardar_buzon(self):
        nombre = self.buzon.get().strip()
        motor.BUZON = nombre or None
        try:
            motor.junto_al_programa("buzon.txt").write_text(nombre, encoding="utf-8")
        except Exception:
            pass

    AYUDA_CORREOS = "Uno por línea o separados por coma.  @empresa.com = todos los de esa empresa."
    AYUDA_PALABRAS = ("Palabras o frases separadas por coma (ej. el valle, f5481). Baja todos los correos "
                      "que las mencionen. Si agregas un correo, solo busca en los de/para ese correo.")

    def _actualizar_modo(self):
        modo = self.modo.get()
        activo = modo == "todo"
        texto_activo = modo in ("todo", "palabra")
        if modo == "palabra":
            if not getattr(self, "_en_palabra", False):
                self._correos_guardados = self.txt_correos.get("1.0", "end").strip()
                self.txt_correos.configure(state="normal")
                self.txt_correos.delete("1.0", "end")
                self.txt_correos.insert("1.0", getattr(self, "_palabras_guardadas", ""))
                self._en_palabra = True
            self.lbl_campo.configure(text="Palabras clave")
            self.lbl_ayuda.configure(text=self.AYUDA_PALABRAS)
        else:
            if getattr(self, "_en_palabra", False):
                self._palabras_guardadas = self.txt_correos.get("1.0", "end").strip()
                self.txt_correos.configure(state="normal")
                self.txt_correos.delete("1.0", "end")
                self.txt_correos.insert("1.0", getattr(self, "_correos_guardados", ""))
                self._en_palabra = False
            self.lbl_campo.configure(text="Correos o dominios")
            self.lbl_ayuda.configure(text=self.AYUDA_CORREOS)
        estado = "normal" if activo else "disabled"
        self.txt_correos.configure(state="normal" if texto_activo else "disabled",
                                   background=BLANCO if texto_activo else GRIS_100,
                                   fg=GRIS_900 if texto_activo else GRIS_500)
        for w in (self.ent_año, self.chk_recordar, self.btn_elegir_bd):
            w.configure(state=estado)
        self.cmb_tipo.configure(state="readonly" if activo else "disabled")

    def _elegir_de_bd(self):
        """Elegir proveedores de la base de datos: se agregan TODOS sus correos guardados."""
        fichas = {}
        for r in self.registros:
            llave = (r.get("rfc") or "").upper() or bdx.normalizar(r.get("nombre"))
            if not llave:
                continue
            f = fichas.setdefault(llave, {"nombre": r.get("nombre", ""), "fisos": [], "correos": []})
            if r.get("fiso") and r["fiso"] not in f["fisos"]:
                f["fisos"].append(r["fiso"])
            f["correos"] += [c for c in bdx.correos_de(r.get("correo")) if c not in f["correos"]]
        lista = sorted(fichas.values(), key=lambda f: bdx.normalizar(f["nombre"]))
        ventana = tk.Toplevel(self)
        ventana.title("Elegir proveedores")
        self._geo(ventana, 680, 480)
        ventana.transient(self)
        cuerpo = ttk.Frame(ventana, padding=12)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text="Selecciona uno o varios (Ctrl+clic). Se buscarán TODOS sus correos guardados.",
                  style="Sub.TLabel").pack(anchor="w")
        caja = tk.Listbox(cuerpo, selectmode="extended", font=(FUENTE, 10), activestyle="none")
        caja.pack(fill="both", expand=True, pady=8)
        for f in lista:
            fisos = ", ".join(f["fisos"]) or "-"
            n = len(f["correos"])
            caja.insert("end", f"{f['nombre']}   ·   FISO {fisos}   ·   "
                               f"{n} correo{'s' if n != 1 else ''}" if n else
                               f"{f['nombre']}   ·   FISO {fisos}   ·   (sin correos registrados)")
            if not n:
                caja.itemconfig("end", foreground="#999")

        def aceptar():
            elegidos = [lista[i] for i in caja.curselection()]
            correos = [c for f in elegidos for c in f["correos"]]
            sin = [f["nombre"] for f in elegidos if not f["correos"]]
            if correos:
                actuales = self._correos()
                todos = actuales + [c for c in correos if c not in actuales]
                self.txt_correos.delete("1.0", "end")
                self.txt_correos.insert("1.0", "\n".join(todos))
            if sin:
                messagebox.showinfo(TITULO, "Estos proveedores no tienen correos en la base de datos:\n\n"
                                    + "\n".join(sin) + "\n\nAgrégalos en la pestaña Base de datos.", parent=ventana)
            ventana.destroy()

        pie = ttk.Frame(cuerpo)
        pie.pack(fill="x")
        ttk.Button(pie, text="Cancelar", command=ventana.destroy).pack(side="right")
        ttk.Button(pie, text="Agregar sus correos", command=aceptar).pack(side="right", padx=6)
        caja.bind("<Double-1>", lambda e: aceptar())

    def _correos(self):
        """Correos o dominios del cuadro: separados por coma, punto y coma o salto de linea,
        en minusculas, sin espacios y sin repetidos."""
        texto = self.txt_correos.get("1.0", "end").lower()
        vistos = []
        for c in texto.replace(";", ",").replace("\n", ",").replace("\t", ",").split(","):
            c = c.strip().strip("<>")
            if c and c not in vistos:
                vistos.append(c)
        return vistos

    def _guardar_correos(self, correos):
        archivo = motor.junto_al_programa("revisar.txt")
        encabezado = []
        if archivo.exists():
            encabezado = [l for l in archivo.read_text(encoding="utf-8").splitlines() if l.startswith("#")]
        archivo.write_text("\n".join(encabezado + [""] + correos) + "\n", encoding="utf-8")

    # ------------------------------------------------------------ acciones
    def _elegir_carpeta(self):
        inicial = self.carpeta.get() if Path(self.carpeta.get()).exists() else str(CARPETA_PROGRAMA)
        elegida = filedialog.askdirectory(title="¿Dónde guardo los archivos?", initialdir=inicial)
        if elegida:
            self.carpeta.set(str(Path(elegida)))

    def _abrir_carpeta(self):
        carpeta = Path(self.carpeta.get() or CARPETA_PROGRAMA)
        if carpeta.exists():
            os.startfile(str(carpeta))
        else:
            messagebox.showinfo(TITULO, "Esa carpeta todavía no existe.")

    def _abrir_archivo(self, nombre):
        ruta = RUTA_EXCEL if nombre == motor.BASE_DATOS_EXCEL else motor.junto_al_programa(nombre)
        if not ruta.exists():
            if nombre.endswith(".txt"):
                ruta.write_text("", encoding="utf-8")
            else:
                messagebox.showinfo(TITULO, f"No encontré {nombre} en {ruta.parent}")
                return
        os.startfile(str(ruta))

    def _escribir(self, texto):
        self.log.configure(state="normal")
        for linea in texto.splitlines(keepends=True):
            limpia = linea.strip()
            if limpia.startswith("+") or limpia.startswith("└") or "renombrada" in limpia or "Nombre nuevo" in limpia:
                tag = "nuevo"
            elif limpia.startswith("!") or "error" in limpia.lower():
                tag = "error"
            elif limpia.startswith("====") or limpia.startswith("------"):
                tag = "titulo"
            else:
                tag = None
            self.log.insert("end", linea, tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _leer_cola(self):
        try:
            while True:
                item = self.cola.get_nowait()
                if isinstance(item, tuple) and item[0] == "__fin__":
                    self._terminar(item[1])
                else:
                    self._escribir(item)
        except queue.Empty:
            pass
        self.after(100, self._leer_cola)

    def _ejecutar(self, modo_forzado=None):
        if self.hilo and self.hilo.is_alive():
            return
        modo = modo_forzado or self.modo.get()
        if modo == "organizar" and not messagebox.askyesno(
                TITULO, "Se va a ordenar la carpeta de datos:\n\n"
                        "• Copias viejas del programa → Programa\\_versiones_anteriores\n"
                        "• Archivos internos y respaldos → _sistema\n"
                        "• Carpetas de proveedores → 'RAZÓN SOCIAL - FISO N'\n\n"
                        "No se borra ningún documento. ¿Continuar?"):
            return
        carpeta = Path(self.carpeta.get().strip().strip('"') or CARPETA_PROGRAMA)
        correos = self._correos()
        año_txt = self.año.get().strip()
        if modo == "todo" and not correos:
            messagebox.showwarning(TITULO, "Escribe al menos un correo o dominio.")
            return
        self._busqueda_palabra = None
        if modo == "palabra":
            crudo = self.txt_correos.get("1.0", "end")
            partes = [x.strip() for x in re.split(r"[,;\n]+", crudo) if x.strip()]
            correos_p = [x.lower().strip("<>") for x in partes if "@" in x]
            palabras = [x for x in partes if "@" not in x]
            if not palabras:
                messagebox.showwarning(TITULO, "Escribe al menos una palabra clave.")
                return
            nombre = "BÚSQUEDA - " + ", ".join(palabras).upper()
            if len(nombre) > 70:
                nombre = nombre[:70].rstrip(" ,")
            self._busqueda_palabra = {"carpeta": nombre, "correos": correos_p, "palabras": palabras,
                                      "patron": motor.patron_palabras(palabras)}
        if año_txt and not (año_txt.isdigit() and len(año_txt) == 4):
            messagebox.showwarning(TITULO, "El año debe ser de 4 dígitos (ej. 2023) o quedar vacío.")
            return
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            motor.junto_al_programa("ultima_carpeta.txt").write_text(str(carpeta), encoding="utf-8")
        except Exception as e:
            messagebox.showerror(TITULO, f"No se pudo usar la carpeta:\n{e}")
            return
        if modo != "organizar":
            if not self.buzon.get().strip():
                self._cargar_buzones(abrir=True)
            if not self.buzon.get().strip():
                messagebox.showwarning(TITULO, "Escoge el buzón de Outlook donde buscar.")
                return
            self._guardar_buzon()
        if modo == "todo" and self.recordar.get():
            try:
                self._guardar_correos(correos)
            except Exception:
                pass

        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.btn_ejecutar.configure(state="disabled")
        self.btn_detener.configure(state="normal")
        self.progreso.start(12)
        self.estado.set("Trabajando… (no cierres Outlook)")
        motor.CANCELAR["activo"] = False
        motor.ERRORES.clear()
        args = (modo, carpeta, correos, self.tipo.get(), int(año_txt) if año_txt else None)
        self.hilo = threading.Thread(target=self._trabajo, args=args, daemon=True)
        self.hilo.start()

    def _trabajo(self, modo, carpeta, correos, tipo, desde_año):
        salida_original, input_original = sys.stdout, builtins.input
        sys.stdout = sys.stderr = SalidaEnVentana(self.cola)
        builtins.input = sin_consola
        resultado = "ok"
        try:
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except Exception:
                pythoncom = None
            if modo == "organizar":
                motor.organizar_carpeta_datos(carpeta)
            elif modo == "todo":
                motor.descargar_todo_de_correos(base=carpeta, objetivos=correos, tipo=tipo,
                                                desde_año=desde_año)
            elif modo == "proveedores":
                motor.CARPETA_DESTINO = str(carpeta / "Prueba_Proveedores")
                motor.procesar_proveedores()
            elif modo == "especiales":
                motor.CARPETA_DESTINO = str(carpeta / "Prueba_Proveedores")
                motor.procesar_busquedas_especiales()
            elif modo == "palabra":
                print("Conectando con Outlook...")
                outlook = motor.win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
                motor.procesar_busqueda_especial(outlook, self._busqueda_palabra, carpeta)
            if motor.ERRORES:
                print(f"\nAvisos durante la lectura de correos: {len(motor.ERRORES)}. "
                      f"Primero: {motor.ERRORES[0]}")
        except motor.Cancelado:
            print("\n■ Proceso detenido. Lo que ya se descargó se queda guardado.")
            resultado = "cancelado"
        except Exception as e:
            print(f"\n! Ocurrió un error: {e}")
            print(traceback.format_exc())
            resultado = "error"
        finally:
            try:
                if pythoncom:
                    pythoncom.CoUninitialize()
            except Exception:
                pass
            sys.stdout, builtins.input = salida_original, input_original
            sys.stderr = salida_original
            self.cola.put(("__fin__", resultado))

    def _detener(self):
        motor.CANCELAR["activo"] = True
        self.estado.set("Deteniendo… (termina el correo actual)")
        self.btn_detener.configure(state="disabled")

    def _terminar(self, resultado):
        self.progreso.stop()
        self.btn_ejecutar.configure(state="normal")
        self.btn_detener.configure(state="disabled")
        mensajes = {"ok": "✔ Terminado.", "cancelado": "■ Detenido.", "error": "✖ Terminó con error (ver abajo)."}
        self.estado.set(mensajes.get(resultado, "Listo."))

    # ======================================================= BASE DE DATOS
    def _construir_base_datos(self, contenedor):
        self.registros = []
        self.bd_cambios = False
        caja, marco = tarjeta(contenedor, "Proveedores registrados", padding=18)
        caja.pack(fill="both", expand=True)

        arriba = ttk.Frame(marco)
        arriba.pack(fill="x")
        ttk.Label(arriba, text="Buscar", style="Campo.TLabel").pack(side="left")
        self.filtro = tk.StringVar()
        self.filtro.trace_add("write", lambda *_: self._llenar_tabla())
        ttk.Entry(arriba, textvariable=self.filtro, width=44).pack(side="left", padx=(S(10), S(14)))
        self.lbl_bd = ttk.Label(arriba, text="", style="Sub.TLabel")
        self.lbl_bd.pack(side="left")

        tabla_marco = ttk.Frame(marco)
        tabla_marco.pack(fill="both", expand=True, pady=S(12))
        columnas = bdx.CAMPOS
        self.tabla = ttk.Treeview(tabla_marco, columns=columnas, show="headings", selectmode="browse")
        anchos = {c: S(w) for c, w in {"fiso": 70, "nombre": 340, "rfc": 140, "telefono": 130, "correo": 300}.items()}
        for c in columnas:
            self.tabla.heading(c, text=bdx.TITULOS[c], command=lambda c=c: self._ordenar(c))
            self.tabla.column(c, width=anchos[c], anchor="w", stretch=(c in ("nombre", "correo")))
        barra_y = ttk.Scrollbar(tabla_marco, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra_y.set)
        self.tabla.pack(side="left", fill="both", expand=True)
        barra_y.pack(side="right", fill="y")
        self.tabla.bind("<Double-1>", lambda e: self._editar())
        self.tabla.tag_configure("par", background=GRIS_50)

        botones = ttk.Frame(marco)
        botones.pack(fill="x")
        ttk.Button(botones, text="AGREGAR", command=self._agregar).pack(side="left")
        ttk.Button(botones, text="EDITAR", command=self._editar).pack(side="left", padx=S(8))
        ttk.Button(botones, text="ELIMINAR", command=self._eliminar).pack(side="left")
        ttk.Button(botones, text="REGISTRAR PENDIENTES",
                   command=self._sin_registrar).pack(side="left", padx=(S(18), 0))
        self.btn_guardar = ttk.Button(botones, text="GUARDAR CAMBIOS", style="Primario.TButton",
                                      command=self._guardar_bd)
        self.btn_guardar.pack(side="right")
        ttk.Button(botones, text="RECARGAR", command=self._cargar_bd).pack(side="right", padx=S(8))
        ttk.Button(botones, text="ABRIR EN EXCEL", command=lambda: self._abrir_archivo(motor.BASE_DATOS_EXCEL)
                   ).pack(side="right")
        self._cargar_bd()

    def _cargar_bd(self):
        if self.bd_cambios and not messagebox.askyesno(TITULO, "Tienes cambios sin guardar. ¿Descartarlos y recargar?"):
            return
        try:
            self.registros = bdx.leer(RUTA_EXCEL) if RUTA_EXCEL.exists() else []
        except PermissionError:
            messagebox.showwarning(TITULO, "Cierra el Excel de la base de datos y presiona Recargar.")
            return
        except Exception as e:
            messagebox.showerror(TITULO, f"No se pudo leer {RUTA_EXCEL.name}:\n{e}")
            self.registros = []
        self.bd_cambios = False
        self._llenar_tabla()

    def _llenar_tabla(self):
        if not hasattr(self, "tabla"):
            return
        self.tabla.delete(*self.tabla.get_children())
        filtro = bdx.normalizar(self.filtro.get())
        visibles = 0
        for i, r in enumerate(self.registros):
            if filtro and filtro not in bdx.normalizar(" ".join(r.values())):
                continue
            self.tabla.insert("", "end", iid=str(i), values=[r.get(c, "") for c in bdx.CAMPOS],
                              tags=("par",) if visibles % 2 else ())
            visibles += 1
        estado = "  ·  CAMBIOS SIN GUARDAR" if self.bd_cambios else ""
        self.lbl_bd.configure(text=f"{visibles} de {len(self.registros)} registros{estado}")

    def _ordenar(self, campo):
        invertir = getattr(self, "_orden", None) == campo
        self.registros.sort(key=lambda r: bdx.normalizar(r.get(campo)), reverse=invertir)
        self._orden = None if invertir else campo
        self._llenar_tabla()

    def _seleccion(self):
        sel = self.tabla.selection()
        return int(sel[0]) if sel else None

    def _marcar_cambio(self):
        self.bd_cambios = True
        self._llenar_tabla()

    def _formulario(self, titulo, registro, indice=None):
        """Ventana para capturar un proveedor. Devuelve el registro o None."""
        ventana = tk.Toplevel(self)
        ventana.title(titulo)
        ventana.transient(self)
        ventana.grab_set()
        ventana.resizable(False, False)
        cuerpo = ttk.Frame(ventana, padding=14)
        cuerpo.pack(fill="both", expand=True)
        variables = {}
        for fila, campo in enumerate(bdx.CAMPOS):
            ttk.Label(cuerpo, text=bdx.TITULOS[campo] + ":").grid(row=fila, column=0, sticky="nw", pady=4)
            if campo == "correo":
                marco_c = ttk.Frame(cuerpo)
                marco_c.grid(row=fila, column=1, sticky="w", pady=4)
                txt_correos = tk.Text(marco_c, width=48, height=5, font=(FUENTE, 10), wrap="none")
                txt_correos.insert("1.0", "\n".join(bdx.correos_de(registro.get("correo", ""))))
                txt_correos.grid(row=0, column=0, columnspan=2, sticky="w")
                var_uno = tk.StringVar()
                ent_uno = ttk.Entry(marco_c, textvariable=var_uno, width=38)
                ent_uno.grid(row=1, column=0, sticky="w", pady=(4, 0))

                def agregar_correo(_e=None):
                    nuevos = bdx.correos_de(var_uno.get())
                    if not nuevos:
                        return "break"
                    actuales = bdx.correos_de(txt_correos.get("1.0", "end"))
                    todos = actuales + [c for c in nuevos if c not in actuales]
                    txt_correos.delete("1.0", "end")
                    txt_correos.insert("1.0", "\n".join(todos))
                    var_uno.set("")
                    return "break"
                ttk.Button(marco_c, text="+ Agregar correo", command=agregar_correo).grid(
                    row=1, column=1, sticky="w", padx=(6, 0), pady=(4, 0))
                ent_uno.bind("<Return>", agregar_correo)
                continue
            var = tk.StringVar(value=registro.get(campo, ""))
            ancho = 50 if campo == "nombre" else 22
            ttk.Entry(cuerpo, textvariable=var, width=ancho).grid(row=fila, column=1, sticky="w", pady=4)
            variables[campo] = var
        ttk.Label(cuerpo, style="Sub.TLabel",
                  text="Correos: uno por línea, o pega una lista separada por comas. Se ignoran repetidos.\n"
                       "El RFC se guarda en mayúsculas.").grid(row=len(bdx.CAMPOS), column=1, sticky="w")
        resultado = {}

        def aceptar():
            nuevo = {c: variables[c].get().strip() for c in bdx.CAMPOS if c != "correo"}
            nuevo["rfc"] = nuevo["rfc"].upper().replace(" ", "")
            nuevo["correo"] = ", ".join(bdx.correos_de(txt_correos.get("1.0", "end") + " " + var_uno.get()))
            if not nuevo["nombre"]:
                messagebox.showwarning(TITULO, "Escribe el Nombre / Razón social.", parent=ventana)
                return
            if indice is None:   # alta: los repetidos se resuelven al fusionar con la ficha existente
                avisos = [a for a in bdx.validar(nuevo, [], None)]
            else:
                avisos = bdx.validar(nuevo, self.registros, indice)
            if avisos and not messagebox.askyesno(TITULO, "\n\n".join(avisos) + "\n\n¿Guardar de todos modos?",
                                                  parent=ventana):
                return
            resultado.update(nuevo)
            ventana.destroy()

        pie = ttk.Frame(cuerpo)
        pie.grid(row=len(bdx.CAMPOS) + 1, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(pie, text="Cancelar", command=ventana.destroy).pack(side="right")
        ttk.Button(pie, text="Aceptar", command=aceptar).pack(side="right", padx=6)
        ventana.bind("<Escape>", lambda e: ventana.destroy())
        self.wait_window(ventana)
        return resultado or None

    def _revisar_fusion(self, nuevo, plan, parent=None):
        """Muestra que se va a actualizar en la ficha existente y deja elegir, campo por campo,
        si un dato que contradice al existente se reemplaza. Devuelve el set de campos a
        reemplazar, o None si se cancela."""
        ref = plan["referencia"]
        ventana = tk.Toplevel(parent or self)
        ventana.title("Proveedor ya registrado")
        ventana.transient(parent or self)
        ventana.grab_set()
        cuerpo = ttk.Frame(ventana, padding=14)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text=f"{ref.get('nombre')}  (RFC {ref.get('rfc') or '-'})",
                  font=(FUENTE, 11, "bold")).pack(anchor="w")
        if plan["accion"] == "nuevo_fiso":
            ttk.Label(cuerpo, text=f"Ya existe. Se agregará una fila para el FISO {plan['fiso']} "
                                   "con sus mismos datos.").pack(anchor="w", pady=(2, 8))
        else:
            ttk.Label(cuerpo, text="Ya existe. Se actualizará su ficha conservando lo que ya tiene.").pack(
                anchor="w", pady=(2, 8))
        if plan["agregar_correos"]:
            ttk.Label(cuerpo, text="Correos nuevos que se agregan:  " + ", ".join(plan["agregar_correos"])).pack(anchor="w")
        else:
            ttk.Label(cuerpo, text="No hay correos nuevos (los que escribiste ya estaban registrados).",
                      style="Sub.TLabel").pack(anchor="w")
        for campo, valor in plan["completar"].items():
            ttk.Label(cuerpo, text=f"Se completa {bdx.TITULOS[campo]}:  {valor}").pack(anchor="w")
        elecciones = {}
        if plan["conflictos"]:
            marco = ttk.LabelFrame(cuerpo, text=" Datos que no coinciden: revisa antes de reemplazar ", padding=8)
            marco.pack(fill="x", pady=(10, 0))
            for fila, (campo, actual, valor) in enumerate(plan["conflictos"]):
                ttk.Label(marco, text=bdx.TITULOS[campo] + ":", font=(FUENTE, 9, "bold")).grid(
                    row=fila * 2, column=0, sticky="w", pady=(4, 0))
                var = tk.StringVar(value="conservar")
                ttk.Radiobutton(marco, text=f"Conservar:  {actual}", value="conservar", variable=var).grid(
                    row=fila * 2, column=1, sticky="w", pady=(4, 0))
                ttk.Radiobutton(marco, text=f"Reemplazar por:  {valor}", value="reemplazar", variable=var).grid(
                    row=fila * 2 + 1, column=1, sticky="w")
                elecciones[campo] = var
        respuesta = {}

        def aceptar():
            respuesta["reemplazar"] = {c for c, v in elecciones.items() if v.get() == "reemplazar"}
            ventana.destroy()

        pie = ttk.Frame(cuerpo)
        pie.pack(fill="x", pady=(12, 0))
        ttk.Button(pie, text="Cancelar", command=ventana.destroy).pack(side="right")
        ttk.Button(pie, text="Actualizar ficha", command=aceptar).pack(side="right", padx=6)
        self.wait_window(ventana)
        return respuesta.get("reemplazar")

    def _guardar_en_ficha(self, nuevo, parent=None):
        """Agrega o fusiona con la ficha existente (por RFC). Devuelve el indice o None."""
        plan = bdx.planear_fusion(self.registros, nuevo)
        reemplazar = set()
        if plan["accion"] != "nuevo":
            reemplazar = self._revisar_fusion(nuevo, plan, parent)
            if reemplazar is None:
                return None
        indice = bdx.aplicar_fusion(self.registros, nuevo, plan, reemplazar)
        self.filtro.set("")
        self._marcar_cambio()
        self.tabla.see(str(indice))
        self.tabla.selection_set(str(indice))
        return indice

    def _agregar(self, prellenado=None):
        nuevo = self._formulario("Agregar proveedor", prellenado or {})
        if nuevo and self._guardar_en_ficha(nuevo) is not None:
            return nuevo
        return None

    def _editar(self):
        i = self._seleccion()
        if i is None:
            messagebox.showinfo(TITULO, "Selecciona un proveedor de la tabla.")
            return
        cambiado = self._formulario("Editar proveedor", self.registros[i], indice=i)
        if cambiado:
            self.registros[i] = cambiado
            self._marcar_cambio()

    def _eliminar(self):
        i = self._seleccion()
        if i is None:
            messagebox.showinfo(TITULO, "Selecciona un proveedor de la tabla.")
            return
        r = self.registros[i]
        if messagebox.askyesno(TITULO, f"¿Eliminar a {r.get('nombre')} (FISO {r.get('fiso') or '-'})?"):
            del self.registros[i]
            self._marcar_cambio()

    def _guardar_bd(self):
        try:
            respaldo = bdx.guardar(RUTA_EXCEL, self.registros)
        except PermissionError:
            messagebox.showwarning(TITULO, "No se pudo guardar: cierra el Excel de la base de datos e intenta otra vez.")
            return
        except Exception as e:
            messagebox.showerror(TITULO, f"No se pudo guardar:\n{e}")
            return
        motor.recargar_base_datos()
        self.bd_cambios = False
        self._llenar_tabla()
        extra = f"\n\nRespaldo del archivo anterior en:\n{respaldo}" if respaldo else ""
        messagebox.showinfo(TITULO, f"Base de datos guardada ({len(self.registros)} registros).{extra}")

    # ------------------------------------------------ proveedores sin registrar
    def _sin_registrar(self):
        carpeta = Path(self.carpeta.get().strip().strip('"') or CARPETA_PROGRAMA)
        pendientes = bdx.sin_registrar(carpeta, self.registros)
        if not (carpeta / "catalogo.csv").exists():
            messagebox.showinfo(TITULO, f"Todavía no hay descargas en:\n{carpeta}\n\n"
                                        "Primero descarga correos en la pestaña Descargar.")
            return
        if not pendientes:
            messagebox.showinfo(TITULO, "Todos los correos descargados ya están en la base de datos.")
            return
        self.pestanas.select(self.tab_bd)

        ventana = tk.Toplevel(self)
        ventana.title("Proveedores sin registrar")
        self._geo(ventana, 960, 460)
        ventana.transient(self)
        cuerpo = ttk.Frame(ventana, padding=12)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text="Correos de los archivos descargados que no están en tu base de datos. "
                               "Selecciona uno y presiona Registrar.", style="Sub.TLabel").pack(anchor="w")
        cols = ("correo", "nombre", "rfc", "archivos", "nota")
        tabla = ttk.Treeview(cuerpo, columns=cols, show="headings", selectmode="browse")
        for c, t, w in [("correo", "Correo", 230), ("nombre", "Nombre sugerido", 260), ("rfc", "RFC (factura)", 120),
                        ("archivos", "Archivos", 70), ("nota", "Nota", 200)]:
            tabla.heading(c, text=t)
            tabla.column(c, width=w, anchor="w")
        tabla.pack(fill="both", expand=True, pady=8)

        def llenar():
            tabla.delete(*tabla.get_children())
            for i, p in enumerate(pendientes):
                nota = f"RFC ya registrado: {p['registrado_como']}" if p["registrado_como"] else ""
                tabla.insert("", "end", iid=str(i), values=(p["correo"], p["nombre"], p["rfc"], p["archivos"], nota))

        def registrar():
            sel = tabla.selection()
            if not sel:
                messagebox.showinfo(TITULO, "Selecciona un correo.", parent=ventana)
                return
            p = pendientes[int(sel[0])]
            datos = {"nombre": p["nombre"], "rfc": p["rfc"], "correo": p["correo"]}
            if bdx.planear_fusion(self.registros, datos)["accion"] != "nuevo":
                if self._guardar_en_ficha(datos, parent=ventana) is None:
                    return
            elif not self._agregar(datos):
                return
            pendientes.remove(p)
            llenar()
            if not pendientes:
                messagebox.showinfo(TITULO, "Listo, ya no quedan correos sin registrar.\n"
                                            "Recuerda presionar 'Guardar cambios'.", parent=ventana)
                ventana.destroy()

        pie = ttk.Frame(cuerpo)
        pie.pack(fill="x")
        ttk.Button(pie, text="Cerrar", command=ventana.destroy).pack(side="right")
        ttk.Button(pie, text="Registrar seleccionado", command=registrar).pack(side="right", padx=6)
        tabla.bind("<Double-1>", lambda e: registrar())
        llenar()

    def _cerrar(self):
        if getattr(self, "bd_cambios", False):
            r = messagebox.askyesnocancel(TITULO, "La base de datos tiene cambios sin guardar. ¿Guardarlos antes de salir?")
            if r is None:
                return
            if r:
                self._guardar_bd()
                if self.bd_cambios:
                    return
        if self.hilo and self.hilo.is_alive():
            if not messagebox.askyesno(TITULO, "Todavía está trabajando. ¿Detener y cerrar?"):
                return
            motor.CANCELAR["activo"] = True
        self.destroy()


if __name__ == "__main__":
    try:
        Aplicacion().mainloop()
    except BaseException:
        error_fatal("Error en la ventana:\n" + traceback.format_exc())
