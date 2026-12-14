"""
Códigos 2FA por tiempo (TOTP), como Google Authenticator, dentro de la app.

- Importa cuentas desde la exportación de Google Authenticator
  (otpauth-migration://), desde QR otpauth:// normales o escribiendo la clave.
  Exportar desde Google Authenticator NO borra las cuentas del móvil.
- Guarda las claves cifradas con DPAPI de Windows: solo tu usuario de Windows
  puede descifrarlas.
- Ventana para elegir cuenta y copiar el código (con atajo de teclado global).
"""
import base64
import ctypes
import hashlib
import hmac
import json
import logging
import math
import os
import queue
import re
import struct
import threading
import time
import urllib.parse
import uuid
from ctypes import wintypes
from pathlib import Path

log = logging.getLogger("CodigosVerificacion")

ALGORITMOS = ("SHA1", "SHA256", "SHA512", "MD5")


# --------------------------------------------------------------------------
# TOTP
# --------------------------------------------------------------------------
def normalizar_secreto(secreto):
    """Limpia una clave base32 y comprueba que es válida."""
    s = re.sub(r"[\s-]", "", secreto or "").upper().rstrip("=")
    if not s:
        raise ValueError("La clave está vacía")
    try:
        base64.b32decode(s + "=" * (-len(s) % 8))
    except Exception:
        raise ValueError("La clave no es válida (debe tener solo letras A-Z y números 2-7)")
    return s


def totp(secreto, t=None, digitos=6, periodo=30, algoritmo="SHA1"):
    clave = base64.b32decode(secreto + "=" * (-len(secreto) % 8))
    contador = int((time.time() if t is None else t) // periodo)
    mac = hmac.new(clave, struct.pack(">Q", contador), algoritmo.lower()).digest()
    desplazamiento = mac[-1] & 0x0F
    numero = struct.unpack(">I", mac[desplazamiento:desplazamiento + 4])[0] & 0x7FFFFFFF
    return str(numero % 10 ** digitos).zfill(digitos)


def segundos_restantes(periodo=30, t=None):
    return periodo - (time.time() if t is None else t) % periodo


def codigo_de(cuenta, t=None):
    return totp(cuenta["secreto"], t, cuenta["digitos"], cuenta["periodo"], cuenta["algoritmo"])


def formatear_codigo(codigo):
    mitad = len(codigo) // 2
    return f"{codigo[:mitad]} {codigo[mitad:]}"


def nueva_cuenta(secreto, emisor="", nombre="", algoritmo="SHA1", digitos=6, periodo=30):
    algoritmo = (algoritmo or "SHA1").upper()
    if algoritmo not in ALGORITMOS:
        raise ValueError(f"Algoritmo no compatible: {algoritmo}")
    if digitos not in (6, 7, 8):
        raise ValueError(f"Número de cifras no compatible: {digitos}")
    return {
        "id": uuid.uuid4().hex,
        "emisor": (emisor or "").strip(),
        "nombre": (nombre or "").strip(),
        "secreto": normalizar_secreto(secreto),
        "algoritmo": algoritmo,
        "digitos": int(digitos),
        "periodo": int(periodo) or 30,
    }


def etiqueta(cuenta):
    emisor, nombre = cuenta.get("emisor", ""), cuenta.get("nombre", "")
    if emisor and nombre and nombre.lower() != emisor.lower():
        return f"{emisor} ({nombre})"
    return emisor or nombre or "Sin nombre"


# --------------------------------------------------------------------------
# Importación: otpauth:// y otpauth-migration:// (Google Authenticator)
# --------------------------------------------------------------------------
def parsear_otpauth(uri):
    u = urllib.parse.urlparse(uri.strip())
    if u.scheme.lower() != "otpauth":
        raise ValueError("No es un enlace otpauth://")
    if u.netloc.lower() != "totp":
        raise ValueError("Solo se admiten códigos por tiempo (TOTP), no por contador (HOTP)")
    etiqueta_uri = urllib.parse.unquote(u.path.lstrip("/"))
    emisor, _, nombre = etiqueta_uri.rpartition(":")
    q = {k.lower(): v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    if "secret" not in q:
        raise ValueError("El enlace no contiene la clave (secret)")
    return nueva_cuenta(
        q["secret"],
        emisor=q.get("issuer", emisor),
        nombre=nombre,
        algoritmo=q.get("algorithm", "SHA1"),
        digitos=int(q.get("digits", 6)),
        periodo=int(q.get("period", 30)),
    )


def _leer_varint(datos, i):
    resultado = desplazamiento = 0
    while True:
        byte = datos[i]
        i += 1
        resultado |= (byte & 0x7F) << desplazamiento
        if not byte & 0x80:
            return resultado, i
        desplazamiento += 7


def _campos_protobuf(datos):
    i = 0
    while i < len(datos):
        clave, i = _leer_varint(datos, i)
        numero, tipo = clave >> 3, clave & 7
        if tipo == 0:
            valor, i = _leer_varint(datos, i)
        elif tipo == 2:
            largo, i = _leer_varint(datos, i)
            valor, i = datos[i:i + largo], i + largo
        elif tipo == 1:
            valor, i = datos[i:i + 8], i + 8
        elif tipo == 5:
            valor, i = datos[i:i + 4], i + 4
        else:
            raise ValueError("Formato de exportación no reconocido")
        yield numero, valor


_ALGORITMO_MIGRACION = {0: "SHA1", 1: "SHA1", 2: "SHA256", 3: "SHA512", 4: "MD5"}
_DIGITOS_MIGRACION = {0: 6, 1: 6, 2: 8}


def parsear_migracion(uri):
    """Decodifica un QR de 'Exportar cuentas' de Google Authenticator.

    Devuelve (cuentas, lote, saltadas): lote = {"id", "indice", "total"} cuando
    la exportación ocupa varios QR; saltadas = cuentas HOTP que no se importan.
    """
    try:
        crudo = uri.split("data=", 1)[1].split("&", 1)[0]
        b64 = urllib.parse.unquote(crudo).replace(" ", "+")
        datos = base64.b64decode(b64 + "=" * (-len(b64) % 4))
    except Exception:
        raise ValueError("El QR de exportación está incompleto o dañado")

    cuentas, saltadas = [], 0
    lote = {"id": None, "indice": 0, "total": 1}
    for numero, valor in _campos_protobuf(datos):
        if numero == 1:
            p = {"secreto": b"", "nombre": "", "emisor": "", "algoritmo": 0, "digitos": 0, "tipo": 2}
            for n, v in _campos_protobuf(valor):
                if n == 1:
                    p["secreto"] = v
                elif n == 2:
                    p["nombre"] = v.decode("utf-8", "replace")
                elif n == 3:
                    p["emisor"] = v.decode("utf-8", "replace")
                elif n == 4:
                    p["algoritmo"] = v
                elif n == 5:
                    p["digitos"] = v
                elif n == 6:
                    p["tipo"] = v
            if p["tipo"] == 1:  # HOTP
                saltadas += 1
                continue
            nombre, emisor = p["nombre"], p["emisor"]
            if ":" in nombre:
                antes, _, despues = nombre.partition(":")
                emisor = emisor or antes
                nombre = despues
            cuentas.append(nueva_cuenta(
                base64.b32encode(p["secreto"]).decode().rstrip("="),
                emisor=emisor, nombre=nombre,
                algoritmo=_ALGORITMO_MIGRACION.get(p["algoritmo"], "SHA1"),
                digitos=_DIGITOS_MIGRACION.get(p["digitos"], 6),
            ))
        elif numero == 3:
            lote["total"] = valor or 1
        elif numero == 4:
            lote["indice"] = valor
        elif numero == 5:
            lote["id"] = valor
    return cuentas, (lote if lote["total"] > 1 else None), saltadas


def cuentas_de_texto(texto):
    """Acepta otpauth-migration:// u otpauth://. Devuelve (cuentas, lote, saltadas)."""
    texto = (texto or "").strip()
    if texto.lower().startswith("otpauth-migration://"):
        return parsear_migracion(texto)
    if texto.lower().startswith("otpauth://"):
        return [parsear_otpauth(texto)], None, 0
    raise ValueError("No es un código de Google Authenticator ni un enlace otpauth://")


# --------------------------------------------------------------------------
# Lectura de QR (OpenCV)
# --------------------------------------------------------------------------
def leer_qr(imagen, rapido=False):
    """Devuelve los textos de todos los QR encontrados en una imagen BGR."""
    import cv2

    detectores = []
    if hasattr(cv2, "QRCodeDetectorAruco"):
        detectores.append(cv2.QRCodeDetectorAruco())
    if not rapido or not detectores:
        detectores.append(cv2.QRCodeDetector())

    variantes = [imagen]
    if not rapido:
        gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY) if imagen.ndim == 3 else imagen
        variantes.append(gris)
        alto, ancho = gris.shape[:2]
        if max(alto, ancho) > 1800:
            variantes.append(cv2.resize(gris, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
        if max(alto, ancho) < 900:
            variantes.append(cv2.resize(gris, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))

    textos = []
    for variante in variantes:
        for detector in detectores:
            try:
                ok, datos, _, _ = detector.detectAndDecodeMulti(variante)
            except cv2.error:
                continue
            if ok:
                textos.extend(t for t in datos if t)
        if textos:
            break
    return list(dict.fromkeys(textos))


def capturar_pantalla():
    import numpy as np
    from PIL import ImageGrab

    captura = ImageGrab.grab(all_screens=True).convert("RGB")
    return np.array(captura)[:, :, ::-1].copy()  # RGB -> BGR


def leer_imagen(ruta):
    import cv2
    import numpy as np

    datos = np.fromfile(ruta, dtype=np.uint8)  # imread no admite rutas con tildes
    imagen = cv2.imdecode(datos, cv2.IMREAD_COLOR)
    if imagen is None:
        raise ValueError("No se puede abrir la imagen (usa PNG o JPG; las fotos HEIC del iPhone no valen)")
    return imagen


def abrir_camara(max_indices=4):
    """Abre la primera cámara que dé imagen, probando varios métodos de Windows
    (Media Foundation y DirectShow) y varios números de cámara. Devuelve el
    VideoCapture abierto o None."""
    import cv2

    for backend in (cv2.CAP_MSMF, cv2.CAP_DSHOW, cv2.CAP_ANY):
        for indice in range(max_indices):
            try:
                camara = cv2.VideoCapture(indice, backend)
            except cv2.error:
                continue
            if camara.isOpened():
                for _ in range(15):  # algunas cámaras tardan en dar el primer fotograma
                    ok, _fotograma = camara.read()
                    if ok:
                        log.info("Cámara abierta (método %s, número %d)", camara.getBackendName(), indice)
                        return camara
                    time.sleep(0.1)
            camara.release()
    return None


def hay_camara_en_windows():
    """¿Ve Windows alguna cámara conectada? (para dar un mensaje de error útil)"""
    import subprocess

    try:
        salida = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-PnpDevice -Class Camera,Image -PresentOnly -ErrorAction SilentlyContinue | "
             "Measure-Object).Count"],
            capture_output=True, text=True, timeout=15, creationflags=0x08000000).stdout.strip()
        return int(salida or 0) > 0
    except Exception:
        return None


# --------------------------------------------------------------------------
# Almacén cifrado con DPAPI
# --------------------------------------------------------------------------
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_ENTROPIA = b"CodigosVerificacion-2FA"


def _blob(datos):
    buf = ctypes.create_string_buffer(datos, len(datos))
    return _BLOB(len(datos), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _dpapi(funcion, datos):
    entrada, _buf1 = _blob(datos)
    entropia, _buf2 = _blob(_ENTROPIA)
    salida = _BLOB()
    if not funcion(ctypes.byref(entrada), None, ctypes.byref(entropia), None, None,
                   0x1, ctypes.byref(salida)):  # CRYPTPROTECT_UI_FORBIDDEN
        raise ctypes.WinError()
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(salida.pbData)


def cifrar(datos):
    return _dpapi(ctypes.windll.crypt32.CryptProtectData, datos)


def descifrar(datos):
    return _dpapi(ctypes.windll.crypt32.CryptUnprotectData, datos)


class Almacen:
    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.cuentas = self._cargar()

    def _cargar(self):
        if not self.ruta.exists():
            return []
        try:
            return json.loads(descifrar(self.ruta.read_bytes()).decode("utf-8"))
        except Exception as exc:
            copia = self.ruta.with_suffix(f".ilegible-{int(time.time())}")
            log.error("No se pudo descifrar %s (%s). Se aparta como %s", self.ruta, exc, copia.name)
            self.ruta.replace(copia)
            return []

    def guardar(self):
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_bytes(cifrar(json.dumps(self.cuentas, ensure_ascii=False).encode("utf-8")))
        os.replace(temporal, self.ruta)

    def ordenadas(self):
        return sorted(self.cuentas, key=lambda c: etiqueta(c).lower())

    def buscar(self, cid):
        return next((c for c in self.cuentas if c["id"] == cid), None)

    def anadir(self, nuevas):
        """Añade las cuentas que no estén ya (misma clave). Devuelve (añadidas, repetidas)."""
        existentes = {c["secreto"] for c in self.cuentas}
        anadidas = [c for c in nuevas if c["secreto"] not in existentes]
        self.cuentas.extend(anadidas)
        if anadidas:
            self.guardar()
        return anadidas, len(nuevas) - len(anadidas)

    def eliminar(self, cid):
        self.cuentas = [c for c in self.cuentas if c["id"] != cid]
        self.guardar()

    def renombrar(self, cid, emisor, nombre):
        cuenta = self.buscar(cid)
        if cuenta:
            cuenta["emisor"], cuenta["nombre"] = emisor.strip(), nombre.strip()
            self.guardar()


# --------------------------------------------------------------------------
# Atajo de teclado global (RegisterHotKey: no es un "keylogger" ni un hook)
# --------------------------------------------------------------------------
_MODIFICADORES = {"ctrl": 0x2, "control": 0x2, "alt": 0x1, "shift": 0x4, "mayus": 0x4, "win": 0x8}


def parsear_atajo(texto):
    mods, vk = 0x4000, None  # MOD_NOREPEAT
    for parte in texto.lower().replace(" ", "").split("+"):
        if parte in _MODIFICADORES:
            mods |= _MODIFICADORES[parte]
        elif len(parte) == 1 and parte.isalnum():
            vk = ord(parte.upper())
        elif re.fullmatch(r"f([1-9]|1[0-2])", parte):
            vk = 0x70 + int(parte[1:]) - 1
        else:
            raise ValueError(f"Tecla no reconocida en el atajo: {parte}")
    if vk is None:
        raise ValueError("Al atajo le falta una tecla")
    return mods, vk


class AtajoGlobal(threading.Thread):
    def __init__(self, texto, al_pulsar, al_fallar):
        super().__init__(daemon=True)
        self.texto, self.al_pulsar, self.al_fallar = texto, al_pulsar, al_fallar
        self.hilo_id = None

    def run(self):
        u32 = ctypes.windll.user32
        self.hilo_id = ctypes.windll.kernel32.GetCurrentThreadId()
        try:
            mods, vk = parsear_atajo(self.texto)
        except ValueError as exc:
            self.al_fallar(str(exc))
            return
        if not u32.RegisterHotKey(None, 1, mods, vk):
            self.al_fallar(f"El atajo {self.texto} ya lo usa otro programa")
            return
        msg = wintypes.MSG()
        try:
            while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:  # WM_HOTKEY
                    u32.AllowSetForegroundWindow(-1)
                    self.al_pulsar()
        finally:
            u32.UnregisterHotKey(None, 1)

    def parar(self):
        if self.hilo_id:
            ctypes.windll.user32.PostThreadMessageW(self.hilo_id, 0x0012, 0, 0)  # WM_QUIT


# --------------------------------------------------------------------------
# Ventanas (todas en un único hilo de Tk)
# --------------------------------------------------------------------------
INSTRUCCIONES = (
    "1. En el móvil, abre Google Authenticator → menú → «Transferir cuentas» → "
    "«Exportar cuentas» y elige las cuentas.\n"
    "2. Lee aquí el QR que aparece con uno de estos métodos.\n\n"
    "Las cuentas se quedan también en el móvil: exportar no las borra "
    "(si te pregunta si quieres eliminarlas, di que no)."
)


class Interfaz2FA(threading.Thread):
    def __init__(self, almacen, copiar, notificar, al_cambiar, icono=None):
        super().__init__(daemon=True)
        self.almacen = almacen
        self.copiar, self.notificar, self.al_cambiar = copiar, notificar, al_cambiar
        self.icono = icono
        self.cola = queue.Queue()
        self.ventanas = {}
        self.lotes = {}

    # -- comunicación con otros hilos -------------------------------------
    def pedir(self, accion, *args):
        self.cola.put((accion, args))

    def run(self):
        import tkinter as tk
        from tkinter import ttk

        self.tk, self.ttk = tk, ttk
        self.root = tk.Tk()
        self.root.withdraw()
        if self.icono is not None:
            from PIL import ImageTk

            self._foto_icono = ImageTk.PhotoImage(self.icono)
            self.root.iconphoto(True, self._foto_icono)
        estilo = ttk.Style(self.root)
        estilo.configure("Codigos.Treeview", font=("Segoe UI", 12), rowheight=38)
        estilo.configure("Grande.TButton", padding=(10, 8))
        self.root.after(100, self._procesar_cola)
        self.root.mainloop()

    def _procesar_cola(self):
        try:
            while True:
                accion, args = self.cola.get_nowait()
                if accion == "salir":
                    self.root.quit()
                    return
                try:
                    getattr(self, accion)(*args)
                except Exception:
                    log.exception("Error en la ventana de 2FA (%s)", accion)
        except queue.Empty:
            pass
        self.root.after(100, self._procesar_cola)

    # -- utilidades -------------------------------------------------------
    def _ventana(self, clave, titulo, ancho, alto, padre=None):
        """Crea (o trae al frente) una ventana. Devuelve (ventana, es_nueva)."""
        existente = self.ventanas.get(clave)
        if existente is not None and existente.winfo_exists():
            self._al_frente(existente)
            return existente, False
        w = self.tk.Toplevel(padre or self.root)
        w.title(titulo)
        w.attributes("-topmost", True)
        x = (w.winfo_screenwidth() - ancho) // 2
        y = (w.winfo_screenheight() - alto) // 3
        w.geometry(f"{ancho}x{alto}+{x}+{y}")
        w.minsize(ancho // 2, alto // 2)
        self.ventanas[clave] = w
        return w, True

    def _al_frente(self, w):
        w.deiconify()
        w.lift()
        w.focus_force()
        try:
            ctypes.windll.user32.SetForegroundWindow(ctypes.windll.user32.GetParent(w.winfo_id()))
        except Exception:
            pass

    def _avisar_cambio(self):
        """Tras añadir, renombrar o borrar: refresca el menú y la ventana de gestionar."""
        self.al_cambiar()
        gestion = self.ventanas.get("gestionar")
        if gestion is not None and gestion.winfo_exists():
            self._recargar_gestion()

    def copiar_cuenta(self, cid):
        cuenta = self.almacen.buscar(cid)
        if not cuenta:
            return
        resto = segundos_restantes(cuenta["periodo"])
        if resto < 4:  # está a punto de caducar: se espera al siguiente
            self.root.after(int(resto * 1000) + 300, lambda: self.copiar_cuenta(cid))
            return
        codigo = codigo_de(cuenta)
        self.copiar(codigo)
        log.info("Código 2FA copiado (%s)", etiqueta(cuenta))
        self.notificar(f"{codigo} copiado · válido {math.ceil(resto)} s", f"Código 2FA de {etiqueta(cuenta)}")

    # -- selector ---------------------------------------------------------
    def selector(self):
        tk, ttk = self.tk, self.ttk
        w, nueva = self._ventana("selector", "Códigos 2FA", 540, 520)
        if not nueva:
            return

        marco = ttk.Frame(w, padding=12)
        marco.pack(fill="both", expand=True)
        busqueda = tk.StringVar()
        entrada = ttk.Entry(marco, textvariable=busqueda, font=("Segoe UI", 12))
        entrada.pack(fill="x")
        ttk.Label(marco, text="Escribe para buscar · ↑↓ para elegir · Enter copia · Esc cierra",
                  foreground="#666").pack(anchor="w", pady=(4, 8))

        lista = ttk.Treeview(marco, columns=("codigo", "seg"), show="tree",
                             selectmode="browse", style="Codigos.Treeview")
        lista.column("#0", width=180, minwidth=120, stretch=True)
        lista.column("codigo", width=130, anchor="center", stretch=False)
        lista.column("seg", width=70, anchor="center", stretch=False)
        lista.tag_configure("urgente", foreground="#c62828")
        lista.pack(fill="both", expand=True)

        vacio = tk.Label(lista, foreground="#666", background="white", justify="center",
                         font=("Segoe UI", 10),
                         text="Aún no hay cuentas.\nPulsa «Importar…» para traerlas de Google Authenticator.")

        abajo = ttk.Frame(marco)
        abajo.pack(fill="x", pady=(10, 0))
        ttk.Button(abajo, text="Importar…", command=self.importar).pack(side="left")
        ttk.Button(abajo, text="Gestionar…", command=self.gestionar).pack(side="left", padx=6)
        ttk.Button(abajo, text="Copiar", command=lambda: copiar_seleccion()).pack(side="right")

        def pintar(*_):
            if not w.winfo_exists():
                return
            filtro = busqueda.get().strip().lower()
            cuentas = [c for c in self.almacen.ordenadas() if filtro in etiqueta(c).lower()]
            ids = [c["id"] for c in cuentas]
            if list(lista.get_children()) != ids:
                lista.delete(*lista.get_children())
                for c in cuentas:
                    lista.insert("", "end", iid=c["id"], text="  " + etiqueta(c))
                if ids:
                    lista.selection_set(ids[0])
                    lista.focus(ids[0])
            for c in cuentas:
                resto = math.ceil(segundos_restantes(c["periodo"]))
                lista.item(c["id"], values=(formatear_codigo(codigo_de(c)), f"{resto} s"),
                           tags=("urgente",) if resto <= 5 else ())
            if self.almacen.cuentas:
                vacio.place_forget()
            else:
                vacio.place(relx=0.5, rely=0.45, anchor="center")

        def tic():
            if w.winfo_exists():
                pintar()
                w.after(500, tic)

        def mover(delta):
            hijos = lista.get_children()
            if not hijos:
                return "break"
            actual = lista.selection()
            i = hijos.index(actual[0]) if actual else -1
            i = max(0, min(len(hijos) - 1, i + delta))
            lista.selection_set(hijos[i])
            lista.focus(hijos[i])
            lista.see(hijos[i])
            return "break"

        def copiar_seleccion(*_):
            seleccion = lista.selection() or lista.get_children()
            if not seleccion:
                return
            cerrar()
            self.copiar_cuenta(seleccion[0])

        def cerrar(*_):
            w.destroy()

        busqueda.trace_add("write", pintar)
        entrada.bind("<Down>", lambda e: mover(1))
        entrada.bind("<Up>", lambda e: mover(-1))
        lista.bind("<Double-1>", copiar_seleccion)
        w.bind("<Return>", copiar_seleccion)
        w.bind("<Escape>", cerrar)
        tic()
        self._al_frente(w)
        entrada.focus_set()

    # -- importar ---------------------------------------------------------
    def importar(self):
        tk, ttk = self.tk, self.ttk
        w, nueva = self._ventana("importar", "Importar cuentas 2FA", 520, 520)
        if not nueva:
            return
        self.lotes = {}
        marco = ttk.Frame(w, padding=16)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Importar desde Google Authenticator",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(marco, text=INSTRUCCIONES, wraplength=480, justify="left").pack(anchor="w", pady=(6, 12))

        estado = ttk.Label(marco, wraplength=480, justify="left", foreground="#1b5e20")
        botones = [
            ("Escanear con la cámara del PC", lambda: self._camara(w, estado)),
            ("Leer un QR que se ve en la pantalla", lambda: self._pantalla(w, estado)),
            ("Abrir una imagen o captura del QR…", lambda: self._imagen(w, estado)),
            ("Pegar un enlace otpauth://…", lambda: self._enlace(w, estado)),
            ("Escribir la clave a mano…", lambda: self._manual(w, estado)),
        ]
        for texto, accion in botones:
            ttk.Button(marco, text=texto, style="Grande.TButton", command=accion).pack(fill="x", pady=3)
        estado.pack(anchor="w", pady=(12, 0))
        ttk.Button(marco, text="Cerrar", command=w.destroy).pack(side="bottom", anchor="e")

    def _importar_textos(self, textos, estado):
        """Importa los textos leídos de QR. Devuelve True si alguno era válido."""
        mensajes, validos = [], False
        for texto in textos:
            try:
                cuentas, lote, saltadas = cuentas_de_texto(texto)
            except ValueError as exc:
                mensajes.append(str(exc))
                continue
            validos = True
            anadidas, repetidas = self.almacen.anadir(cuentas)
            if anadidas:
                mensajes.append("Añadidas: " + ", ".join(etiqueta(c) for c in anadidas) + ".")
            if repetidas:
                mensajes.append(f"{repetidas} ya estaban en el PC.")
            if saltadas:
                mensajes.append(f"{saltadas} por contador (HOTP) no se pueden importar.")
            if lote:
                leidos = self.lotes.setdefault(lote["id"], set())
                leidos.add(lote["indice"])
                faltan = lote["total"] - len(leidos)
                mensajes.append(f"QR {len(leidos)} de {lote['total']} leído."
                                + (f" Pasa al siguiente QR en el móvil (faltan {faltan})." if faltan
                                   else " ¡Ya están todos!"))
            if anadidas:
                log.info("Importadas %d cuentas 2FA", len(anadidas))
                self._avisar_cambio()
        estado.configure(text="\n".join(mensajes), foreground="#1b5e20" if validos else "#c62828")
        return validos

    def _pantalla(self, w, estado):
        w.withdraw()
        selector = self.ventanas.get("selector")
        if selector is not None and selector.winfo_exists():
            selector.withdraw()

        def leer():
            try:
                textos = leer_qr(capturar_pantalla())
            finally:
                if selector is not None and selector.winfo_exists():
                    selector.deiconify()
                w.deiconify()
                self._al_frente(w)
            if not textos:
                estado.configure(foreground="#c62828", text=(
                    "No he encontrado ningún QR en la pantalla. Asegúrate de que se ve entero "
                    "y no lo tapa ninguna ventana."))
                return
            self._importar_textos(textos, estado)

        w.after(400, leer)

    def _imagen(self, w, estado):
        from tkinter import filedialog

        ruta = filedialog.askopenfilename(
            parent=w, title="Elige la imagen con el QR",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            textos = leer_qr(leer_imagen(ruta))
        except ValueError as exc:
            estado.configure(text=str(exc), foreground="#c62828")
            return
        if not textos:
            estado.configure(foreground="#c62828", text=(
                "No he encontrado ningún QR en esa imagen. Prueba con una captura de pantalla "
                "o una foto más cercana y nítida."))
            return
        if self._importar_textos(textos, estado):
            estado.configure(text=estado.cget("text") + "\n\nConsejo: borra la imagen, porque contiene tus claves.")

    def _enlace(self, w, estado):
        from tkinter import simpledialog

        texto = simpledialog.askstring("Pegar enlace", "Pega el enlace otpauth:// u otpauth-migration://",
                                       parent=w)
        if texto:
            self._importar_textos([texto], estado)

    def _manual(self, w, estado):
        tk, ttk = self.tk, self.ttk
        d = tk.Toplevel(w)
        d.title("Añadir clave a mano")
        d.attributes("-topmost", True)
        d.resizable(False, False)
        marco = ttk.Frame(d, padding=16)
        marco.pack()
        campos = {}
        for fila, (clave, texto) in enumerate([("emisor", "Servicio (p. ej. GitHub):"),
                                               ("nombre", "Cuenta (opcional):"),
                                               ("secreto", "Clave secreta:")]):
            ttk.Label(marco, text=texto).grid(row=fila * 2, column=0, sticky="w")
            campos[clave] = ttk.Entry(marco, width=42)
            campos[clave].grid(row=fila * 2 + 1, column=0, pady=(0, 8))
        ttk.Label(marco, foreground="#666", wraplength=300, justify="left",
                  text="Es la clave que da la web cuando eliges «¿No puedes escanear el código?». "
                       "Añádela también en el móvil para tenerla en los dos sitios.").grid(row=6, column=0, sticky="w")
        error = ttk.Label(marco, foreground="#c62828", wraplength=300)
        error.grid(row=7, column=0, sticky="w", pady=(6, 0))

        def guardar(*_):
            try:
                cuenta = nueva_cuenta(campos["secreto"].get(), campos["emisor"].get(), campos["nombre"].get())
            except ValueError as exc:
                error.configure(text=str(exc))
                return
            if not cuenta["emisor"] and not cuenta["nombre"]:
                error.configure(text="Pon al menos el nombre del servicio.")
                return
            anadidas, _ = self.almacen.anadir([cuenta])
            estado.configure(foreground="#1b5e20",
                             text=f"Añadida: {etiqueta(cuenta)}." if anadidas else "Esa clave ya estaba en el PC.")
            if anadidas:
                self._avisar_cambio()
            d.destroy()

        ttk.Button(marco, text="Añadir", command=guardar).grid(row=8, column=0, sticky="e", pady=(8, 0))
        d.bind("<Return>", guardar)
        d.bind("<Escape>", lambda e: d.destroy())
        campos["emisor"].focus_set()

    def _camara(self, w, estado):
        import cv2
        from PIL import Image, ImageTk

        estado.configure(foreground="#555", text="Buscando la cámara…")
        w.update()
        camara = abrir_camara()
        if camara is None:
            if hay_camara_en_windows() is False:
                motivo = ("Windows no detecta ninguna cámara conectada. Comprueba que está enchufada "
                          "y prueba con otro puerto USB (mejor uno de la parte de atrás del PC).")
            else:
                motivo = ("Windows tiene una cámara, pero no se ha podido abrir. Cierra las apps que "
                          "puedan estar usándola (Discord, Teams, Zoom, OBS, la app Cámara…) y revisa "
                          "Configuración → Privacidad y seguridad → Cámara → «Permitir que las "
                          "aplicaciones de escritorio accedan a la cámara».")
            log.warning("No se pudo abrir ninguna cámara")
            estado.configure(foreground="#c62828", text=(
                motivo + "\n\nMientras tanto puedes usar «Abrir una imagen o captura del QR»."))
            return
        estado.configure(text="")
        v = self.tk.Toplevel(w)
        v.title("Enseña el QR a la cámara")
        v.attributes("-topmost", True)
        imagen = self.ttk.Label(v)
        imagen.pack()
        aviso = self.ttk.Label(v, text="Acerca el móvil con el QR a la cámara…", padding=8)
        aviso.pack()
        vistos, contador = set(), [0]

        def cerrar():
            camara.release()
            v.destroy()

        def tic():
            if not v.winfo_exists():
                return
            ok, fotograma = camara.read()
            if ok:
                contador[0] += 1
                if contador[0] % 3 == 0:
                    nuevos = [t for t in leer_qr(fotograma, rapido=True) if t not in vistos]
                    if nuevos:
                        vistos.update(nuevos)
                        if self._importar_textos(nuevos, estado):
                            aviso.configure(text=estado.cget("text"))
                rgb = Image.fromarray(cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB))
                rgb.thumbnail((640, 480))
                foto = ImageTk.PhotoImage(rgb)
                imagen.configure(image=foto)
                imagen.image = foto
            v.after(40, tic)

        v.protocol("WM_DELETE_WINDOW", cerrar)
        tic()

    # -- gestionar --------------------------------------------------------
    def gestionar(self):
        tk, ttk = self.tk, self.ttk
        from tkinter import messagebox, simpledialog

        w, nueva = self._ventana("gestionar", "Cuentas 2FA", 520, 440)
        if not nueva:
            return
        marco = ttk.Frame(w, padding=12)
        marco.pack(fill="both", expand=True)
        lista = ttk.Treeview(marco, columns=("emisor", "nombre"), show="headings", selectmode="browse")
        lista.heading("emisor", text="Servicio")
        lista.heading("nombre", text="Cuenta")
        lista.column("emisor", width=180)
        lista.column("nombre", width=280)
        lista.pack(fill="both", expand=True)

        def recargar():
            lista.delete(*lista.get_children())
            for c in self.almacen.ordenadas():
                lista.insert("", "end", iid=c["id"], values=(c["emisor"], c["nombre"]))

        self._recargar_gestion = recargar

        def seleccionada():
            sel = lista.selection()
            return self.almacen.buscar(sel[0]) if sel else None

        def renombrar():
            c = seleccionada()
            if not c:
                return
            emisor = simpledialog.askstring("Renombrar", "Servicio:", initialvalue=c["emisor"], parent=w)
            if emisor is None:
                return
            nombre = simpledialog.askstring("Renombrar", "Cuenta:", initialvalue=c["nombre"], parent=w)
            if nombre is None:
                return
            self.almacen.renombrar(c["id"], emisor, nombre)
            recargar()
            self._avisar_cambio()

        def eliminar():
            c = seleccionada()
            if not c:
                return
            if messagebox.askyesno("Eliminar", f"¿Quitar «{etiqueta(c)}» de este PC?\n\n"
                                   "Seguirá en tu móvil.", parent=w):
                self.almacen.eliminar(c["id"])
                recargar()
                self._avisar_cambio()

        abajo = ttk.Frame(marco)
        abajo.pack(fill="x", pady=(10, 0))
        ttk.Button(abajo, text="Renombrar…", command=renombrar).pack(side="left")
        ttk.Button(abajo, text="Eliminar", command=eliminar).pack(side="left", padx=6)
        ttk.Button(abajo, text="Importar…", command=self.importar).pack(side="left")
        ttk.Button(abajo, text="Cerrar", command=w.destroy).pack(side="right")
        lista.bind("<Double-1>", lambda e: renombrar())
        recargar()
        self._al_frente(w)
