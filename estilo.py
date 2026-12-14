"""
Estilo Windows 11 (Fluent) para las ventanas de la app.

- Tema claro u oscuro según Windows (sv-ttk para los controles estándar).
- Barra de título a juego (DWM), tipografía Segoe UI Variable e iconos
  Segoe Fluent Icons.
- Componentes: avatar, anillo de cuenta atrás, filas con hover, tarjetas de
  acción, caja de búsqueda, barra de avisos, lista con scroll y diálogos.
"""
import ctypes
import hashlib
import tkinter as tk
import tkinter.font as tkfont
import winreg
from tkinter import ttk

ICONO = {
    "buscar": "", "camara": "", "pantalla": "", "imagen": "",
    "enlace": "", "teclado": "", "copiar": "", "editar": "",
    "borrar": "", "anadir": "", "ajustes": "", "flecha": "",
    "ok": "", "error": "", "info": "", "escudo": "",
    "correo": "", "llave": "", "movil": "", "abrir": "",
}

PALETAS = {
    "dark": {
        "fondo": "#1c1c1c", "tarjeta": "#2b2b2b", "hover": "#2d2d2d", "seleccion": "#363636",
        "tarjeta_hover": "#323232", "borde": "#383838", "texto": "#ffffff",
        "secundario": "#c8c8c8", "tenue": "#9a9a9a", "acento": "#60cdff",
        "peligro": "#ff99a4", "exito": "#6ccb5f",
        "info_ok": "#393d1b", "info_error": "#442726", "info_info": "#2b2b2b",
    },
    "light": {
        "fondo": "#fafafa", "tarjeta": "#ffffff", "hover": "#f0f0f0", "seleccion": "#e8e8e8",
        "tarjeta_hover": "#f6f6f6", "borde": "#e3e3e3", "texto": "#1a1a1a",
        "secundario": "#5c5c5c", "tenue": "#8a8a8a", "acento": "#005fb8",
        "peligro": "#c42b1c", "exito": "#0f7b0f",
        "info_ok": "#dff6dd", "info_error": "#fde7e9", "info_info": "#f0f0f0",
    },
}

COLORES_AVATAR = ["#e74856", "#ff8c00", "#c29c00", "#10893e", "#00a2ad", "#0078d4",
                  "#8764b8", "#c239b3", "#ca5010", "#498205", "#038387", "#5c2e91"]


def tema_sistema():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
    except OSError:
        return "light"


class Tema:
    """Colores y fuentes del tema actual. Se crea una vez por intérprete de Tk."""

    def __init__(self, root, nombre=None):
        self.root = root
        self.nombre = nombre or tema_sistema()
        self.c = PALETAS[self.nombre]
        familias = set(tkfont.families(root))

        def elegir(*opciones):
            return next((f for f in opciones if f in familias), "Segoe UI")

        self.f_texto = elegir("Segoe UI Variable Text", "Segoe UI")
        self.f_texto_semi = elegir("Segoe UI Variable Text Semibold", "Segoe UI Semibold")
        self.f_titulo = elegir("Segoe UI Variable Display Semib", "Segoe UI Semibold")
        self.f_codigo = elegir("Segoe UI Variable Display Semib", "Segoe UI Semibold")
        self.f_iconos = elegir("Segoe Fluent Icons", "Segoe MDL2 Assets")
        self.aplicar()

    def aplicar(self):
        try:
            import sv_ttk

            sv_ttk.set_theme(self.nombre, self.root)
        except Exception:
            pass
        estilo = ttk.Style(self.root)
        for nombre in ("TFrame", "TLabel"):
            estilo.configure(nombre, background=self.c["fondo"])
        self.root.option_add("*Font", (self.f_texto, 10))

    def actualizar(self):
        """Si Windows ha cambiado entre claro y oscuro, cambia el tema."""
        nuevo = tema_sistema()
        if nuevo != self.nombre:
            self.nombre, self.c = nuevo, PALETAS[nuevo]
            self.aplicar()

    # -- atajos de fuentes --------------------------------------------------
    def fuente(self, tam=10, semi=False):
        return (self.f_texto_semi if semi else self.f_texto, tam)

    def titulo(self, tam=20):
        return (self.f_titulo, tam)

    def icono(self, tam=14):
        return (self.f_iconos, tam)


# --------------------------------------------------------------------------
# Ventanas
# --------------------------------------------------------------------------
def _colorref(hex_color):
    r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
    return r | (g << 8) | (b << 16)


def preparar_ventana(w, tema):
    """Barra de título oscura/clara del color del fondo (Windows 10/11)."""
    w.configure(bg=tema.c["fondo"])
    try:
        w.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(w.winfo_id())
        dwm = ctypes.windll.dwmapi
        oscuro = ctypes.c_int(1 if tema.nombre == "dark" else 0)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(oscuro), 4)  # modo oscuro
        color = ctypes.c_int(_colorref(tema.c["fondo"]))
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(color), 4)   # color de la barra (Win11)
    except Exception:
        pass


def centrar(w, ancho, alto, padre=None):
    if padre is not None and padre.winfo_viewable():
        x = padre.winfo_rootx() + (padre.winfo_width() - ancho) // 2
        y = padre.winfo_rooty() + (padre.winfo_height() - alto) // 3
    else:
        x = (w.winfo_screenwidth() - ancho) // 2
        y = (w.winfo_screenheight() - alto) // 3
    w.geometry(f"{ancho}x{alto}+{max(0, x)}+{max(0, y)}")


def al_frente(w):
    w.deiconify()
    w.lift()
    w.focus_force()
    try:
        ctypes.windll.user32.SetForegroundWindow(ctypes.windll.user32.GetParent(w.winfo_id()))
    except Exception:
        pass


def escalar(w, pixeles):
    """Píxeles lógicos (a 100 %) → píxeles reales según el escalado de Windows."""
    return int(pixeles * w.winfo_fpixels("1i") / 96)


# --------------------------------------------------------------------------
# Componentes
# --------------------------------------------------------------------------
def color_avatar(texto):
    return COLORES_AVATAR[int(hashlib.md5(texto.lower().encode()).hexdigest(), 16) % len(COLORES_AVATAR)]


class Avatar(tk.Canvas):
    def __init__(self, padre, tema, texto, tam=36, fondo=None):
        px = escalar(padre, tam)
        super().__init__(padre, width=px, height=px, highlightthickness=0,
                         bg=fondo or tema.c["fondo"])
        inicial = next((ch for ch in texto if ch.isalnum()), "?").upper()
        self.create_oval(1, 1, px - 1, px - 1, fill=color_avatar(texto), outline="")
        self.create_text(px / 2, px / 2, text=inicial, fill="white",
                         font=(tema.f_texto_semi, max(8, round(tam * 0.33))))


class Anillo(tk.Canvas):
    """Cuenta atrás circular, como en las apps de autenticación modernas."""

    def __init__(self, padre, tema, tam=30, fondo=None):
        self.tema = tema
        self.tam = escalar(padre, tam)
        super().__init__(padre, width=self.tam, height=self.tam, highlightthickness=0,
                         bg=fondo or tema.c["fondo"])
        g = max(2, escalar(padre, 3))
        m = g / 2 + 1
        caja = (m, m, self.tam - m, self.tam - m)
        self.create_oval(*caja, outline=tema.c["borde"], width=g)
        self.arco = self.create_arc(*caja, start=90, extent=0, style="arc",
                                    outline=tema.c["acento"], width=g)
        self.texto = self.create_text(self.tam / 2, self.tam / 2, text="", fill=tema.c["secundario"],
                                      font=(tema.f_texto, 8))

    def actualizar(self, fraccion, segundos):
        urgente = segundos <= 5
        color = self.tema.c["peligro"] if urgente else self.tema.c["acento"]
        self.itemconfigure(self.arco, extent=-359.9 * max(0.0, min(1.0, fraccion)), outline=color)
        self.itemconfigure(self.texto, text=str(segundos),
                           fill=color if urgente else self.tema.c["secundario"])


def pintar_fondo(widget, color, excepto=()):
    """Cambia el fondo de un widget y de todos sus hijos (para el efecto hover)."""
    if widget in excepto:
        return
    try:
        widget.configure(bg=color)
    except tk.TclError:
        pass
    for hijo in widget.winfo_children():
        pintar_fondo(hijo, color, excepto)


def enlazar_todo(widget, evento, funcion):
    widget.bind(evento, funcion, add="+")
    for hijo in widget.winfo_children():
        enlazar_todo(hijo, evento, funcion)


class BotonIcono(tk.Label):
    """Botón pequeño con un icono Fluent (como los de la barra de título de Windows 11)."""

    def __init__(self, padre, tema, icono, comando, fondo=None, tooltip=None, color=None, tam=12):
        self.tema = tema
        self.fondo = fondo or tema.c["fondo"]
        super().__init__(padre, text=ICONO.get(icono, icono), font=tema.icono(tam), cursor="hand2",
                         bg=self.fondo, fg=color or tema.c["secundario"], padx=8, pady=6)
        self.bind("<Enter>", lambda e: self.configure(bg=tema.c["seleccion"]))
        self.bind("<Leave>", lambda e: self.configure(bg=self.fondo))
        self.bind("<Button-1>", lambda e: comando())
        if tooltip:
            Tooltip(self, tema, tooltip)

    def configure(self, cnf=None, **kw):
        if "bg" in kw and kw["bg"] != self.tema.c["seleccion"]:
            self.fondo = kw["bg"]
        return super().configure(cnf, **kw)

    config = configure


class Tooltip:
    def __init__(self, widget, tema, texto):
        self.widget, self.tema, self.texto, self.ventana = widget, tema, texto, None
        widget.bind("<Enter>", self.mostrar, add="+")
        widget.bind("<Leave>", self.ocultar, add="+")

    def mostrar(self, _e=None):
        if self.ventana:
            return
        self.ventana = v = tk.Toplevel(self.widget)
        v.overrideredirect(True)
        v.attributes("-topmost", True)
        tk.Label(v, text=self.texto, bg=self.tema.c["tarjeta"], fg=self.tema.c["texto"],
                 font=self.tema.fuente(9), padx=8, pady=4, highlightthickness=1,
                 highlightbackground=self.tema.c["borde"]).pack()
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        v.geometry(f"+{x}+{y}")

    def ocultar(self, _e=None):
        if self.ventana:
            self.ventana.destroy()
            self.ventana = None


class CajaBusqueda(tk.Frame):
    """Caja de búsqueda al estilo Windows 11: icono, texto de ayuda y línea de acento."""

    def __init__(self, padre, tema, ayuda="Buscar"):
        c = tema.c
        super().__init__(padre, bg=c["tarjeta"], highlightthickness=1, highlightbackground=c["borde"],
                         highlightcolor=c["borde"])
        self.var = tk.StringVar()
        interior = tk.Frame(self, bg=c["tarjeta"])
        interior.pack(fill="x", padx=(12, 8), pady=7)
        self.entrada = tk.Entry(interior, textvariable=self.var, relief="flat", bd=0,
                                bg=c["tarjeta"], fg=c["texto"], insertbackground=c["texto"],
                                font=tema.fuente(11), selectbackground=c["acento"],
                                selectforeground=c["fondo"])
        self.entrada.pack(side="left", fill="x", expand=True)
        tk.Label(interior, text=ICONO["buscar"], font=tema.icono(11), bg=c["tarjeta"],
                 fg=c["tenue"]).pack(side="right")
        self.ayuda = tk.Label(interior, text=ayuda, font=tema.fuente(11), bg=c["tarjeta"],
                              fg=c["tenue"], cursor="xterm")
        self.ayuda.bind("<Button-1>", lambda e: self.entrada.focus_set())
        self.linea = tk.Frame(self, height=2, bg=c["acento"])
        self.linea.pack(fill="x", side="bottom")
        self.var.trace_add("write", self._ayuda)
        self.after_idle(self._ayuda)

    def _ayuda(self, *_):
        if self.var.get():
            self.ayuda.place_forget()
        else:
            self.ayuda.place(in_=self.entrada, x=0, rely=0.5, anchor="w")


class Lista(tk.Frame):
    """Contenedor con scroll vertical (rueda del ratón incluida)."""

    def __init__(self, padre, tema):
        super().__init__(padre, bg=tema.c["fondo"])
        self.lienzo = tk.Canvas(self, bg=tema.c["fondo"], highlightthickness=0, bd=0)
        self.barra = ttk.Scrollbar(self, orient="vertical", command=self.lienzo.yview)
        self.interior = tk.Frame(self.lienzo, bg=tema.c["fondo"])
        self._id = self.lienzo.create_window((0, 0), window=self.interior, anchor="nw")
        self.lienzo.configure(yscrollcommand=self.barra.set)
        self.lienzo.pack(side="left", fill="both", expand=True)
        self.interior.bind("<Configure>", self._ajustar)
        self.lienzo.bind("<Configure>", lambda e: (self.lienzo.itemconfigure(self._id, width=e.width),
                                                   self._ajustar()))
        self.bind_all_wheel()

    def _ajustar(self, _e=None):
        self.lienzo.configure(scrollregion=self.lienzo.bbox("all"))
        necesita = self.interior.winfo_reqheight() > self.lienzo.winfo_height() > 1
        if necesita and not self.barra.winfo_ismapped():
            self.barra.pack(side="right", fill="y", padx=(6, 0))
        elif not necesita and self.barra.winfo_ismapped():
            self.barra.pack_forget()
            self.lienzo.yview_moveto(0)

    def bind_all_wheel(self):
        def rueda(e):
            if self.barra.winfo_ismapped():
                self.lienzo.yview_scroll(int(-e.delta / 120) * 2, "units")
        self.lienzo.bind("<Enter>", lambda e: self.lienzo.bind_all("<MouseWheel>", rueda))
        self.lienzo.bind("<Leave>", lambda e: self.lienzo.unbind_all("<MouseWheel>"))

    def ver(self, widget):
        """Hace scroll para que el widget quede visible."""
        self.update_idletasks()
        total = max(1, self.interior.winfo_height())
        arriba, abajo = widget.winfo_y(), widget.winfo_y() + widget.winfo_height()
        vista_arriba, vista_abajo = (f * total for f in self.lienzo.yview())
        if arriba < vista_arriba:
            self.lienzo.yview_moveto(arriba / total)
        elif abajo > vista_abajo:
            self.lienzo.yview_moveto((abajo - self.lienzo.winfo_height()) / total)

    def vaciar(self):
        for hijo in self.interior.winfo_children():
            hijo.destroy()


class TarjetaAccion(tk.Frame):
    """Tarjeta clicable con icono, título, descripción y flecha (como en Configuración de Windows 11)."""

    def __init__(self, padre, tema, icono, titulo, descripcion, comando):
        c = tema.c
        super().__init__(padre, bg=c["tarjeta"], highlightthickness=1, highlightbackground=c["borde"],
                         highlightcolor=c["borde"], cursor="hand2")
        tk.Label(self, text=ICONO[icono], font=tema.icono(18), bg=c["tarjeta"], fg=c["acento"],
                 width=2).pack(side="left", padx=(16, 12), pady=14)
        textos = tk.Frame(self, bg=c["tarjeta"])
        textos.pack(side="left", fill="x", expand=True, pady=10)
        tk.Label(textos, text=titulo, font=tema.fuente(10, semi=True), bg=c["tarjeta"],
                 fg=c["texto"], anchor="w").pack(fill="x")
        tk.Label(textos, text=descripcion, font=tema.fuente(9), bg=c["tarjeta"], fg=c["tenue"],
                 anchor="w").pack(fill="x")
        tk.Label(self, text=ICONO["flecha"], font=tema.icono(10), bg=c["tarjeta"],
                 fg=c["tenue"]).pack(side="right", padx=16)
        enlazar_todo(self, "<Enter>", lambda e: pintar_fondo(self, c["tarjeta_hover"]))
        enlazar_todo(self, "<Leave>", lambda e: pintar_fondo(self, c["tarjeta"]))
        enlazar_todo(self, "<Button-1>", lambda e: comando())


class BarraAviso(tk.Frame):
    """Barra de aviso (InfoBar de Windows 11): éxito, error o información."""

    COLORES = {"ok": ("info_ok", "exito", "ok"), "error": ("info_error", "peligro", "error"),
               "info": ("info_info", "acento", "info")}

    def __init__(self, padre, tema):
        super().__init__(padre, bg=tema.c["fondo"])
        self.tema = tema
        self.texto = ""
        self.icono = tk.Label(self, font=tema.icono(12))
        self.icono.pack(side="left", anchor="n", padx=(12, 10), pady=11)
        self.etiqueta = tk.Label(self, font=tema.fuente(10), justify="left", anchor="w")
        self.etiqueta.pack(side="left", fill="x", expand=True, pady=10, padx=(0, 12))
        self.bind("<Configure>", lambda e: self.etiqueta.configure(wraplength=max(100, e.width - 70)))

    def mostrar(self, texto, tipo="info"):
        fondo, color, icono = self.COLORES[tipo]
        c = self.tema.c
        self.texto = texto
        self.configure(bg=c[fondo], highlightthickness=1, highlightbackground=c["borde"])
        self.icono.configure(text=ICONO[icono], bg=c[fondo], fg=c[color])
        self.etiqueta.configure(text=texto, bg=c[fondo], fg=c["texto"])
        if not self.winfo_ismapped() and getattr(self, "_empaquetar", None):
            self._empaquetar()

    def ocultar(self):
        self.texto = ""
        self.pack_forget()

    def empaquetar_al_mostrar(self, **opciones):
        """Guarda cómo empaquetarla; no se ve hasta el primer mostrar()."""
        self._empaquetar = lambda: self.pack(**opciones)


def etiqueta(padre, tema, texto, tam=10, color="texto", semi=False, **kw):
    return tk.Label(padre, text=texto, font=tema.fuente(tam, semi), bg=tema.c["fondo"],
                    fg=tema.c[color], **kw)


def titulo(padre, tema, texto, tam=20):
    return tk.Label(padre, text=texto, font=tema.titulo(tam), bg=tema.c["fondo"], fg=tema.c["texto"])


# --------------------------------------------------------------------------
# Diálogos modales
# --------------------------------------------------------------------------
def _dialogo(padre, tema, titulo_ventana, ancho, alto):
    d = tk.Toplevel(padre)
    d.withdraw()
    d.title(titulo_ventana)
    d.resizable(False, False)
    d.attributes("-topmost", True)
    d.transient(padre)
    preparar_ventana(d, tema)
    centrar(d, escalar(d, ancho), escalar(d, alto), padre)
    return d


def formulario(padre, tema, titulo_ventana, encabezado, campos, boton="Guardar", validar=None,
               nota=None, alto=None):
    """campos = [(clave, etiqueta, valor_inicial, oculto)]. Devuelve dict o None."""
    alto = alto or 150 + 66 * len(campos) + (40 if nota else 0)
    d = _dialogo(padre, tema, titulo_ventana, 420, alto)
    marco = tk.Frame(d, bg=tema.c["fondo"])
    marco.pack(fill="both", expand=True, padx=24, pady=20)
    titulo(marco, tema, encabezado, 15).pack(anchor="w", pady=(0, 12))
    entradas = {}
    for clave, texto, inicial, oculto in campos:
        etiqueta(marco, tema, texto, 9, "secundario").pack(anchor="w")
        e = ttk.Entry(marco, show="•" if oculto else "", font=tema.fuente(10))
        e.insert(0, inicial or "")
        e.pack(fill="x", pady=(3, 10))
        entradas[clave] = e
    if nota:
        etiqueta(marco, tema, nota, 9, "tenue", wraplength=escalar(d, 360), justify="left").pack(anchor="w")
    error = etiqueta(marco, tema, "", 9, "peligro", wraplength=escalar(d, 360), justify="left")
    error.pack(anchor="w", pady=(4, 0))
    resultado = {}

    def aceptar(*_):
        valores = {k: e.get() for k, e in entradas.items()}
        problema = validar(valores) if validar else None
        if problema:
            error.configure(text=problema)
            return
        resultado.update(valores)
        d.destroy()

    botones = tk.Frame(marco, bg=tema.c["fondo"])
    botones.pack(side="bottom", fill="x")
    ttk.Button(botones, text="Cancelar", command=d.destroy).pack(side="right")
    ttk.Button(botones, text=boton, style="Accent.TButton", command=aceptar).pack(side="right", padx=(0, 8))
    d.bind("<Return>", aceptar)
    d.bind("<Escape>", lambda e: d.destroy())
    al_frente(d)
    next(iter(entradas.values())).focus_set()
    d.grab_set()
    d.wait_window()
    return resultado or None


def confirmar(padre, tema, titulo_ventana, encabezado, texto, boton="Aceptar"):
    d = _dialogo(padre, tema, titulo_ventana, 400, 200)
    marco = tk.Frame(d, bg=tema.c["fondo"])
    marco.pack(fill="both", expand=True, padx=24, pady=20)
    titulo(marco, tema, encabezado, 15).pack(anchor="w")
    etiqueta(marco, tema, texto, 10, "secundario", wraplength=escalar(d, 350), justify="left").pack(
        anchor="w", pady=(8, 0))
    respuesta = [False]

    def si():
        respuesta[0] = True
        d.destroy()

    botones = tk.Frame(marco, bg=tema.c["fondo"])
    botones.pack(side="bottom", fill="x")
    ttk.Button(botones, text="Cancelar", command=d.destroy).pack(side="right")
    ttk.Button(botones, text=boton, style="Accent.TButton", command=si).pack(side="right", padx=(0, 8))
    d.bind("<Escape>", lambda e: d.destroy())
    al_frente(d)
    d.grab_set()
    d.wait_window()
    return respuesta[0]
