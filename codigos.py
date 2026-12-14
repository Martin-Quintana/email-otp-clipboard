"""
Códigos de verificación -> portapapeles

Vigila tu bandeja de entrada de Gmail (IMAP) y, cuando llega un correo con un
código de verificación, lo copia al portapapeles y muestra una notificación.
Vive como un icono en la bandeja del sistema.

La contraseña de aplicación se guarda en el Administrador de credenciales de
Windows (cifrada), nunca en un fichero de texto.
"""
import ctypes
import email
import email.utils
import html
import imaplib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from email.policy import default as default_policy
from pathlib import Path

APP = "CodigosVerificacion"
VERSION = "1.3.0"
CONGELADA = getattr(sys, "frozen", False)  # True cuando se ejecuta como .exe
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / APP
CONFIG_FILE = DATA_DIR / "config.json"
LOG_FILE = DATA_DIR / "registro.log"
CUENTAS_2FA_FILE = DATA_DIR / "cuentas2fa.dat"

DEFAULT_CONFIG = {
    "email": "",
    "servidor_imap": "imap.gmail.com",
    "puerto": 993,
    "intervalo_segundos": 5,
    "antiguedad_maxima_minutos": 15,
    "atajo_2fa": "ctrl+alt+c",
}

log = logging.getLogger(APP)


# --------------------------------------------------------------------------
# Configuración
# --------------------------------------------------------------------------
def cargar_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return cfg


def guardar_config(cfg):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------
# Extracción del código
# --------------------------------------------------------------------------
# Un código: "123456", "123 456", "123-456" o alfanumérico en mayúsculas con
# al menos una cifra ("AB12CD").
_CODIGO = r"(\d{3}[ -]\d{3}|\d{4,8}|(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{5,8})"
_CLAVE = (r"(?i:\b(?:c[oó]digo|code|otp|pin|passcode|clave|token|"
          r"contrase[ñn]a temporal|one[- ]time password))")

HAY_CLAVE = re.compile(
    r"(?i)c[oó]digo|code|otp|\bpin\b|passcode|clave|token|verif|one[- ]time|"
    r"un solo uso|2fa|autentic|authentic|inicio de sesi|sign[- ]?in|log[- ]?in|"
    r"seguridad|security")
# "Tu código es: 123456"
PAT_DESPUES = re.compile(_CLAVE + r"[^\d]{0,80}?(?<!\w)" + _CODIGO + r"(?![\w-])")
# "123456 es tu código" / "G-123456 is your Google verification code"
PAT_ANTES = re.compile(r"(?<!\w)" + _CODIGO + r"(?![\w-])\s*[,.:]?\s*"
                       r"(?i:is your|is the|es tu|es su|es el|est votre|ist ihr|é o seu)")
# Una línea que solo contiene el código (típico de correos HTML con el código grande)
PAT_LINEA = re.compile(r"^\s*" + _CODIGO + r"\s*$", re.M)
PAT_NUMERO_SUELTO = re.compile(r"(?<!\w)(\d{4,8})(?!\w)")


def _limpiar(codigo):
    return re.sub(r"[ -]", "", codigo)


def _parece_anio(codigo):
    return len(codigo) == 4 and codigo.isdigit() and 1900 <= int(codigo) <= 2099


def html_a_texto(h):
    h = re.sub(r"(?is)<(style|script|head)\b.*?</\1\s*>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</(?:p|div|tr|td|th|li|h\d|table|center)\s*>", "\n", h)
    h = re.sub(r"<[^>]+>", " ", h)
    return html.unescape(h)


def normalizar(texto):
    texto = re.sub(r"[\u200b\u200c\u200d\u2060\ufeff\u034f\u00ad]", "", texto)
    texto = re.sub(r"[\xa0\u2007\u202f\t ]+", " ", texto)
    texto = re.sub(r"https?://\S+|www\.\S+", " ", texto)
    return texto


def extraer_codigo(asunto, cuerpo):
    """Devuelve el código encontrado o None."""
    asunto = normalizar(asunto or "")
    cuerpo = normalizar(cuerpo or "")
    if not (HAY_CLAVE.search(asunto) or HAY_CLAVE.search(cuerpo)):
        return None

    for texto in (asunto, cuerpo):
        for patron in (PAT_ANTES, PAT_DESPUES):
            m = patron.search(texto)
            if m:
                return _limpiar(m.group(1))

    if HAY_CLAVE.search(asunto):
        for m in PAT_NUMERO_SUELTO.finditer(asunto):
            if not _parece_anio(m.group(1)):
                return m.group(1)

    for m in PAT_LINEA.finditer(cuerpo):
        codigo = _limpiar(m.group(1))
        if not _parece_anio(codigo):
            return codigo
    return None


def texto_del_mensaje(msg):
    """Devuelve (texto plano, texto sacado del HTML)."""
    plano, desde_html = "", ""
    for tipo in ("plain", "html"):
        try:
            parte = msg.get_body(preferencelist=(tipo,))
            if parte is None:
                continue
            contenido = parte.get_content()
        except Exception:  # charset raro, mensaje mal formado...
            continue
        if tipo == "plain":
            plano = contenido
        else:
            desde_html = html_a_texto(contenido)
    return plano, desde_html


def codigo_de_mensaje(msg):
    asunto = str(msg.get("Subject", ""))
    plano, desde_html = texto_del_mensaje(msg)
    return (extraer_codigo(asunto, plano)
            or extraer_codigo(asunto, desde_html))


# --------------------------------------------------------------------------
# Utilidades de Windows
# --------------------------------------------------------------------------
def copiar_al_portapapeles(texto):
    from ctypes import wintypes

    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]

    datos = ctypes.create_unicode_buffer(texto)
    tam = ctypes.sizeof(datos)
    for _ in range(10):  # otro programa puede tener el portapapeles abierto
        if u32.OpenClipboard(None):
            break
        time.sleep(0.1)
    else:
        raise OSError("No se pudo abrir el portapapeles")
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, tam)  # GMEM_MOVEABLE
        ctypes.memmove(k32.GlobalLock(h), datos, tam)
        k32.GlobalUnlock(h)
        u32.SetClipboardData(13, h)  # CF_UNICODETEXT
    finally:
        u32.CloseClipboard()


def mensaje(texto, titulo="Códigos de verificación"):
    ctypes.windll.user32.MessageBoxW(0, texto, titulo, 0x40)


def comando_propio(*args):
    """Orden para volver a lanzar esta misma app (como .exe o como script)."""
    if CONGELADA:
        return [sys.executable, *args]
    return [sys.executable, os.path.abspath(__file__), *args]


def borrar_datos():
    """Lo usa el desinstalador: borra la contraseña guardada y la carpeta de datos."""
    import shutil

    try:
        import keyring

        email_guardado = json.loads(CONFIG_FILE.read_text(encoding="utf-8")).get("email")
        if email_guardado:
            keyring.delete_password(APP, email_guardado)
    except Exception:
        pass
    logging.shutdown()
    shutil.rmtree(DATA_DIR, ignore_errors=True)


def instancia_unica(esperar):
    """Evita que se abran dos copias. Devuelve el handle del mutex o None."""
    k32 = ctypes.windll.kernel32
    for _ in range(20 if esperar else 1):
        h = k32.CreateMutexW(None, False, "Local\\" + APP)
        if k32.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
            return h
        k32.CloseHandle(h)
        time.sleep(0.5)
    return None


# --------------------------------------------------------------------------
# Credenciales
# --------------------------------------------------------------------------
def probar_login(cfg, usuario, password):
    m = imaplib.IMAP4_SSL(cfg["servidor_imap"], cfg["puerto"], timeout=20)
    try:
        m.login(usuario, password)
    finally:
        try:
            m.logout()
        except Exception:
            pass


def pedir_credenciales(cfg):
    """Ventana para introducir el correo y la contraseña de aplicación."""
    import tkinter as tk
    import webbrowser
    from tkinter import ttk

    import estilo as es

    resultado = {}
    root = tk.Tk()
    root.withdraw()
    root.title("Conectar Gmail")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    try:
        from PIL import ImageTk

        foto = ImageTk.PhotoImage(crear_icono())
        root.iconphoto(True, foto)
    except Exception:
        pass
    t = es.Tema(root)
    c = t.c
    es.preparar_ventana(root, t)
    es.centrar(root, es.escalar(root, 440), es.escalar(root, 540))

    marco = tk.Frame(root, bg=c["fondo"])
    marco.pack(fill="both", expand=True, padx=28, pady=(24, 22))

    tam = es.escalar(root, 48)
    insignia = tk.Canvas(marco, width=tam, height=tam, bg=c["fondo"], highlightthickness=0)
    insignia.create_oval(1, 1, tam - 1, tam - 1, fill=c["acento"], outline="")
    insignia.create_text(tam / 2, tam / 2, text=es.ICONO["correo"], font=t.icono(16), fill=c["fondo"])
    insignia.pack(anchor="w")
    es.titulo(marco, t, "Conecta tu Gmail", 20).pack(anchor="w", pady=(14, 2))
    es.etiqueta(marco, t, "Para copiar solos los códigos de verificación que te lleguen por correo.",
                10, "secundario", wraplength=es.escalar(root, 380), justify="left").pack(anchor="w")

    es.etiqueta(marco, t, "Correo", 9, "secundario").pack(anchor="w", pady=(18, 3))
    e_email = ttk.Entry(marco, font=t.fuente(10))
    e_email.insert(0, cfg.get("email", ""))
    e_email.pack(fill="x")
    es.etiqueta(marco, t, "Contraseña de aplicación (16 letras)", 9, "secundario").pack(anchor="w", pady=(12, 3))
    e_pass = ttk.Entry(marco, font=t.fuente(10), show="•")
    e_pass.pack(fill="x")

    enlace = tk.Label(marco, text="Crear una contraseña de aplicación ↗",
                      font=t.fuente(9), bg=c["fondo"], fg=c["acento"], cursor="hand2")
    enlace.pack(anchor="w", pady=(8, 0))
    enlace.bind("<Button-1>", lambda e: webbrowser.open("https://myaccount.google.com/apppasswords"))
    es.etiqueta(marco, t, "Necesitas la verificación en 2 pasos activada. La contraseña se guarda cifrada "
                "en el Administrador de credenciales de Windows.", 9, "tenue",
                wraplength=es.escalar(root, 380), justify="left").pack(anchor="w", pady=(10, 0))

    botones = tk.Frame(marco, bg=c["fondo"])
    botones.pack(side="bottom", fill="x")
    aviso = es.BarraAviso(marco, t)
    aviso.empaquetar_al_mostrar(fill="x", pady=(12, 0))

    def guardar(_evento=None):
        usuario = e_email.get().strip()
        password = re.sub(r"\s", "", e_pass.get())
        if not usuario or not password:
            aviso.mostrar("Rellena los dos campos.", "error")
            return
        aviso.mostrar("Comprobando…", "info")
        root.update()
        try:
            probar_login(cfg, usuario, password)
        except imaplib.IMAP4.error:
            aviso.mostrar("Correo o contraseña de aplicación incorrectos.", "error")
            return
        except Exception as exc:
            aviso.mostrar(f"No se pudo conectar: {exc}", "error")
            return
        resultado.update(email=usuario, password=password)
        root.destroy()

    ttk.Button(botones, text="Cancelar", command=root.destroy).pack(side="right")
    ttk.Button(botones, text="Conectar", style="Accent.TButton", command=guardar).pack(side="right", padx=(0, 8))
    root.bind("<Return>", guardar)
    root.bind("<Escape>", lambda e: root.destroy())
    es.al_frente(root)
    e_pass.focus_set() if cfg.get("email") else e_email.focus_set()
    root.mainloop()
    return resultado or None


# --------------------------------------------------------------------------
# Vigilancia del correo
# --------------------------------------------------------------------------
class Vigilante(threading.Thread):
    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.ultimo_uid = None

    def run(self):
        espera = 5
        while not self.app.parar.is_set():
            try:
                self.sesion()
                espera = 5
            except imaplib.IMAP4.error as exc:
                if "AUTHENTICATIONFAILED" in str(exc) or "Invalid credentials" in str(exc):
                    log.error("Credenciales rechazadas: %s", exc)
                    self.app.cambiar_estado("Contraseña rechazada")
                    self.app.notificar("Gmail ha rechazado la contraseña. Usa «Cambiar cuenta…».")
                    self.app.parar.wait(300)
                    continue
                self._fallo(exc, espera)
                espera = min(espera * 2, 300)
            except Exception as exc:
                self._fallo(exc, espera)
                espera = min(espera * 2, 300)

    def _fallo(self, exc, espera):
        log.warning("Conexión perdida (%s). Reintento en %ss", exc, espera)
        self.app.cambiar_estado("Reconectando…")
        self.app.parar.wait(espera)

    def sesion(self):
        cfg = self.app.cfg
        m = imaplib.IMAP4_SSL(cfg["servidor_imap"], cfg["puerto"], timeout=60)
        try:
            m.login(self.app.usuario, self.app.password)
            if self.ultimo_uid is None:
                _, datos = m.status("INBOX", "(UIDNEXT)")
                self.ultimo_uid = int(re.search(rb"UIDNEXT (\d+)", datos[0]).group(1)) - 1
            m.select("INBOX", readonly=True)
            log.info("Conectado como %s", self.app.usuario)
            self.app.cambiar_estado("Vigilando")
            inicio = time.monotonic()
            # Gmail corta las sesiones largas: se renueva cada 20 minutos.
            while not self.app.parar.is_set() and time.monotonic() - inicio < 1200:
                if not self.app.pausado:
                    m.noop()
                    self.revisar(m)
                self.app.parar.wait(max(2, int(cfg["intervalo_segundos"])))
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def revisar(self, m):
        _, datos = m.uid("search", None, f"UID {self.ultimo_uid + 1}:*")
        uids = sorted(int(u) for u in (datos[0] or b"").split() if int(u) > self.ultimo_uid)
        for uid in uids:
            self.ultimo_uid = uid
            _, partes = m.uid("fetch", str(uid), "(BODY.PEEK[])")  # PEEK: no lo marca como leído
            crudo = next((p[1] for p in partes if isinstance(p, tuple)), None)
            if crudo:
                self.procesar(email.message_from_bytes(crudo, policy=default_policy))

    def procesar(self, msg):
        try:
            fecha = email.utils.parsedate_to_datetime(msg["Date"])
            if fecha.tzinfo is None:
                fecha = fecha.replace(tzinfo=timezone.utc)
            limite = timedelta(minutes=self.app.cfg["antiguedad_maxima_minutos"])
            if datetime.now(timezone.utc) - fecha > limite:
                return
        except Exception:
            pass  # sin fecha válida: se procesa igualmente

        codigo = codigo_de_mensaje(msg)
        remitente = email.utils.parseaddr(str(msg.get("From", "")))
        nombre = remitente[0] or remitente[1] or "correo"
        if not codigo:
            return
        copiar_al_portapapeles(codigo)
        self.app.ultimo_codigo = codigo
        self.app.refrescar_menu()
        log.info("Código copiado (de %s)", nombre)
        self.app.notificar(f"{codigo} copiado al portapapeles", f"Código de {nombre}")


# --------------------------------------------------------------------------
# Icono de la bandeja
# --------------------------------------------------------------------------
def crear_icono():
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 12, 62, 52), radius=12, fill=(37, 99, 235))
    for x in (17, 32, 47):
        d.ellipse((x - 6, 26, x + 6, 38), fill="white")
    return img


class App:
    def __init__(self, cfg, usuario, password):
        import pystray

        import autenticador

        self.pystray = pystray
        self.cfg = cfg
        self.usuario = usuario
        self.password = password
        self.parar = threading.Event()
        self.pausado = False
        self.ultimo_codigo = None
        self.estado = "Conectando…"
        self.almacen = autenticador.Almacen(CUENTAS_2FA_FILE)
        self.ui = autenticador.Interfaz2FA(self.almacen, copiar_al_portapapeles,
                                           self.notificar, self.refrescar_menu, crear_icono())
        self.atajo = autenticador.AtajoGlobal(
            cfg["atajo_2fa"], lambda: self.ui.pedir("selector"),
            lambda error: self.notificar(f"{error}. Cámbialo en config.json.", "Atajo de 2FA"))
        Item = pystray.MenuItem
        self.icono = pystray.Icon(
            APP, crear_icono(), "Códigos de verificación",
            menu=pystray.Menu(
                Item(lambda _: f"Copiar último código ({self.ultimo_codigo})"
                     if self.ultimo_codigo else "Aún no ha llegado ningún código",
                     self.recopiar, default=True, enabled=lambda _: bool(self.ultimo_codigo)),
                Item(lambda _: f"{self.estado} · {self.usuario}", None, enabled=False),
                pystray.Menu.SEPARATOR,
                Item("Códigos 2FA", pystray.Menu(lambda: tuple(self._menu_2fa()))),
                pystray.Menu.SEPARATOR,
                Item("Pausar", self.alternar_pausa, checked=lambda _: self.pausado),
                Item("Cambiar cuenta…", self.cambiar_cuenta),
                Item("Abrir registro", lambda: os.startfile(LOG_FILE)),
                Item("Salir", self.salir),
            ),
        )

    def iniciar(self):
        def setup(icono):
            icono.visible = True
            self.ui.start()
            self.atajo.start()
            Vigilante(self).start()
        self.icono.run(setup=setup)

    def _menu_2fa(self):
        from autenticador import etiqueta

        Item = self.pystray.MenuItem
        cuentas = self.almacen.ordenadas()
        for cuenta in cuentas[:40]:
            yield Item(etiqueta(cuenta), self._copiar_2fa(cuenta["id"]))
        if cuentas:
            yield self.pystray.Menu.SEPARATOR
        yield Item(f"Buscar y copiar…   ({self.cfg['atajo_2fa'].title()})",
                   lambda: self.ui.pedir("selector"))
        yield Item("Importar desde Google Authenticator…", lambda: self.ui.pedir("importar"))
        yield Item("Gestionar cuentas…", lambda: self.ui.pedir("gestionar"))

    def _copiar_2fa(self, cid):
        return lambda: self.ui.pedir("copiar_cuenta", cid)

    def refrescar_menu(self):
        self.icono.title = f"Códigos de verificación – {self.estado}"
        self.icono.update_menu()

    def cambiar_estado(self, estado):
        self.estado = estado
        self.refrescar_menu()

    def notificar(self, texto, titulo="Códigos de verificación"):
        try:
            self.icono.notify(texto, titulo)
        except Exception as exc:
            log.warning("No se pudo mostrar la notificación: %s", exc)

    def recopiar(self):
        if self.ultimo_codigo:
            copiar_al_portapapeles(self.ultimo_codigo)

    def alternar_pausa(self):
        self.pausado = not self.pausado
        self.cambiar_estado("En pausa" if self.pausado else "Vigilando")

    def cambiar_cuenta(self):
        import keyring
        try:
            keyring.delete_password(APP, self.usuario)
        except Exception:
            pass
        subprocess.Popen(comando_propio("--reiniciar"))
        self.salir()

    def salir(self):
        self.parar.set()
        self.atajo.parar()
        self.ui.pedir("salir")
        self.icono.stop()


# --------------------------------------------------------------------------
def main():
    if "--borrar-datos" in sys.argv:
        borrar_datos()
        return
    if "--version" in sys.argv:
        mensaje(f"Códigos de verificación {VERSION}")
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
        format="%(asctime)s %(levelname)s %(message)s")

    try:  # ventanas nítidas en pantallas con escalado (125 %, 150 %…)
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    if instancia_unica(esperar="--reiniciar" in sys.argv) is None:
        mensaje("Ya está en marcha: búscalo en la bandeja del sistema (junto al reloj).")
        return

    import keyring

    cfg = cargar_config()
    usuario = cfg.get("email", "")
    password = keyring.get_password(APP, usuario) if usuario else None
    if not password:
        datos = pedir_credenciales(cfg)
        if not datos:
            return
        usuario, password = datos["email"], datos["password"]
        keyring.set_password(APP, usuario, password)
        cfg["email"] = usuario
        guardar_config(cfg)

    log.info("Arrancando (versión %s%s)", VERSION, ", .exe" if CONGELADA else "")
    App(cfg, usuario, password).iniciar()
    log.info("Cerrado")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("Error inesperado")
        raise
