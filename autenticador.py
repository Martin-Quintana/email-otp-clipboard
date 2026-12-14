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


def limpiar_texto(texto):
    """Algunas webs guardan los espacios como «+» («Epic+Games»). Solo se cambian
    los «+» entre dos letras o números, para no estropear nombres como «Disney+»."""
    return re.sub(r"(?<=\w)\+(?=\w)", " ", (texto or "").strip())


def nueva_cuenta(secreto, emisor="", nombre="", algoritmo="SHA1", digitos=6, periodo=30):
    algoritmo = (algoritmo or "SHA1").upper()
    if algoritmo not in ALGORITMOS:
        raise ValueError(f"Algoritmo no compatible: {algoritmo}")
    if digitos not in (6, 7, 8):
        raise ValueError(f"Número de cifras no compatible: {digitos}")
    return {
        "id": uuid.uuid4().hex,
        "emisor": limpiar_texto(emisor),
        "nombre": (nombre or "").strip(),  # aquí «+» es legítimo (alias como yo+web@gmail.com)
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
            cuentas = json.loads(descifrar(self.ruta.read_bytes()).decode("utf-8"))
            for cuenta in cuentas:  # corrige servicios importados con versiones anteriores
                cuenta["emisor"] = limpiar_texto(cuenta.get("emisor"))
            return cuentas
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
class Interfaz2FA(threading.Thread):
    def __init__(self, almacen, copiar, notificar, al_cambiar, icono=None):
        super().__init__(daemon=True)
        self.almacen = almacen
        self.copiar, self.notificar, self.al_cambiar = copiar, notificar, al_cambiar
        self.icono = icono
        self.cola = queue.Queue()
        self.ventanas = {}
        self.lotes = {}
        self._recargar_gestion = None

    # -- comunicación con otros hilos -------------------------------------
    def pedir(self, accion, *args):
        self.cola.put((accion, args))

    def run(self):
        import tkinter as tk
        from tkinter import ttk

        import estilo

        self.tk, self.ttk, self.es = tk, ttk, estilo
        self.root = tk.Tk()
        self.root.withdraw()
        if self.icono is not None:
            from PIL import ImageTk

            self._foto_icono = ImageTk.PhotoImage(self.icono)
            self.root.iconphoto(True, self._foto_icono)
        self.tema = estilo.Tema(self.root)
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
    def _ventana(self, clave, titulo, ancho, alto):
        """Crea (oculta) o trae al frente una ventana. Devuelve (ventana, es_nueva)."""
        existente = self.ventanas.get(clave)
        if existente is not None and existente.winfo_exists():
            self.es.al_frente(existente)
            return existente, False
        self.tema.actualizar()
        w = self.tk.Toplevel(self.root)
        w.withdraw()
        w.title(titulo)
        w.attributes("-topmost", True)
        self.es.preparar_ventana(w, self.tema)
        self.es.centrar(w, self.es.escalar(w, ancho), self.es.escalar(w, alto))
        w.minsize(self.es.escalar(w, int(ancho * 0.75)), self.es.escalar(w, int(alto * 0.6)))
        self.ventanas[clave] = w
        return w, True

    def _avisar_cambio(self):
        """Tras añadir, renombrar o borrar: refresca el menú y la ventana de gestionar."""
        self.al_cambiar()
        gestion = self.ventanas.get("gestionar")
        if self._recargar_gestion and gestion is not None and gestion.winfo_exists():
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

    def _estado_vacio(self, padre, icono, titulo, texto, boton=None, comando=None):
        t, es, c = self.tema, self.es, self.tema.c
        caja = self.tk.Frame(padre, bg=c["fondo"])
        caja.pack(expand=True, pady=es.escalar(padre, 60))
        self.tk.Label(caja, text=es.ICONO[icono], font=t.icono(34), bg=c["fondo"], fg=c["tenue"]).pack()
        es.etiqueta(caja, t, titulo, 13, semi=True).pack(pady=(14, 4))
        es.etiqueta(caja, t, texto, 10, "tenue", justify="center",
                    wraplength=es.escalar(padre, 320)).pack()
        if boton:
            self.ttk.Button(caja, text=boton, style="Accent.TButton", command=comando).pack(pady=(16, 0))
        return caja

    # -- selector ---------------------------------------------------------
    def selector(self):
        tk, es = self.tk, self.es
        w, nueva = self._ventana("selector", "Códigos 2FA", 480, 600)
        if not nueva:
            return
        t, c = self.tema, self.tema.c

        raiz = tk.Frame(w, bg=c["fondo"])
        raiz.pack(fill="both", expand=True, padx=20, pady=(14, 12))
        cabecera = tk.Frame(raiz, bg=c["fondo"])
        cabecera.pack(fill="x")
        es.titulo(cabecera, t, "Códigos 2FA", 20).pack(side="left")
        es.BotonIcono(cabecera, t, "ajustes", self.gestionar, tooltip="Gestionar cuentas").pack(side="right")
        es.BotonIcono(cabecera, t, "anadir", self.importar, tooltip="Importar cuentas").pack(side="right")

        busqueda = es.CajaBusqueda(raiz, t, "Buscar cuenta")
        busqueda.pack(fill="x", pady=(12, 10))
        es.etiqueta(raiz, t, "↑ ↓ para elegir   ·   Enter para copiar   ·   Esc para cerrar",
                    9, "tenue").pack(side="bottom", pady=(10, 0))
        lista = es.Lista(raiz, t)
        lista.pack(fill="both", expand=True)

        estado = {"filas": [], "sel": 0, "hover": None, "firma": None}

        def pintar(info):
            seleccionada = estado["filas"] and estado["filas"][estado["sel"]] is info
            fondo = c["seleccion"] if seleccionada else c["hover"] if estado["hover"] is info else c["fondo"]
            es.pintar_fondo(info["fila"], fondo, excepto=(info["barra"],))
            info["barra"].configure(bg=c["acento"] if seleccionada else fondo)

        def pintar_todas():
            for info in estado["filas"]:
                pintar(info)

        def al_pasar(info, dentro):
            estado["hover"] = info if dentro else None
            pintar(info)

        def crear_fila(indice, cuenta):
            fila = tk.Frame(lista.interior, bg=c["fondo"], cursor="hand2")
            fila.pack(fill="x", pady=1)
            barra = tk.Frame(fila, width=es.escalar(w, 3), bg=c["fondo"])
            barra.pack(side="left", fill="y", pady=es.escalar(w, 16))
            principal = cuenta["emisor"] or cuenta["nombre"] or "Sin nombre"
            es.Avatar(fila, t, principal, 38).pack(side="left", padx=(10, 12), pady=10)
            textos = tk.Frame(fila, bg=c["fondo"])
            textos.pack(side="left", fill="x", expand=True)
            tk.Label(textos, text=principal, font=t.fuente(11, semi=True), bg=c["fondo"],
                     fg=c["texto"], anchor="w").pack(fill="x")
            if cuenta["emisor"] and cuenta["nombre"]:
                tk.Label(textos, text=cuenta["nombre"], font=t.fuente(9), bg=c["fondo"],
                         fg=c["tenue"], anchor="w").pack(fill="x")
            anillo = es.Anillo(fila, t, 30)
            anillo.pack(side="right", padx=(12, 8))
            codigo = tk.Label(fila, text="", font=(t.f_codigo, 18), bg=c["fondo"], fg=c["texto"])
            codigo.pack(side="right")
            info = {"id": cuenta["id"], "cuenta": cuenta, "fila": fila, "barra": barra,
                    "codigo": codigo, "anillo": anillo, "texto": None}

            def clic(_e):
                estado["sel"] = indice
                copiar_seleccion()

            es.enlazar_todo(fila, "<Enter>", lambda e: al_pasar(info, True))
            es.enlazar_todo(fila, "<Leave>", lambda e: al_pasar(info, False))
            es.enlazar_todo(fila, "<Button-1>", clic)
            return info

        def reconstruir(*_):
            if not w.winfo_exists():
                return
            filtro = busqueda.var.get().strip().lower()
            cuentas = [x for x in self.almacen.ordenadas() if filtro in etiqueta(x).lower()]
            firma = (filtro, tuple((x["id"], etiqueta(x)) for x in cuentas), bool(self.almacen.cuentas))
            if firma == estado["firma"]:
                return
            cambio_filtro = estado["firma"] is None or estado["firma"][0] != filtro
            estado["firma"] = firma
            lista.vaciar()
            estado["hover"] = None
            estado["filas"] = [crear_fila(i, x) for i, x in enumerate(cuentas)]
            if cambio_filtro:
                estado["sel"] = 0
            estado["sel"] = min(estado["sel"], max(0, len(cuentas) - 1))
            if not self.almacen.cuentas:
                self._estado_vacio(lista.interior, "escudo", "Aún no hay cuentas",
                                   "Importa tus cuentas de Google Authenticator para tener sus códigos "
                                   "también en el PC.", "Importar cuentas", self.importar)
            elif not cuentas:
                self._estado_vacio(lista.interior, "buscar", "Sin resultados",
                                   f"No hay ninguna cuenta que contenga «{busqueda.var.get().strip()}».")
            pintar_todas()
            actualizar_codigos()

        def actualizar_codigos():
            for info in estado["filas"]:
                cuenta = info["cuenta"]
                codigo = formatear_codigo(codigo_de(cuenta))
                if codigo != info["texto"]:
                    info["texto"] = codigo
                    info["codigo"].configure(text=codigo)
                resto = segundos_restantes(cuenta["periodo"])
                info["anillo"].actualizar(resto / cuenta["periodo"], math.ceil(resto))

        def tic():
            if w.winfo_exists():
                reconstruir()
                actualizar_codigos()
                w.after(250, tic)

        def mover(delta):
            if estado["filas"]:
                estado["sel"] = max(0, min(len(estado["filas"]) - 1, estado["sel"] + delta))
                pintar_todas()
                lista.ver(estado["filas"][estado["sel"]]["fila"])
            return "break"

        def copiar_seleccion(*_):
            if not estado["filas"]:
                return
            cid = estado["filas"][estado["sel"]]["id"]
            w.destroy()
            self.copiar_cuenta(cid)

        busqueda.var.trace_add("write", reconstruir)
        busqueda.entrada.bind("<Down>", lambda e: mover(1))
        busqueda.entrada.bind("<Up>", lambda e: mover(-1))
        w.bind("<Return>", copiar_seleccion)
        w.bind("<Escape>", lambda e: w.destroy())
        tic()
        self.es.al_frente(w)
        busqueda.entrada.focus_set()

    # -- importar ---------------------------------------------------------
    def importar(self):
        tk, es = self.tk, self.es
        w, nueva = self._ventana("importar", "Importar cuentas 2FA", 540, 690)
        if not nueva:
            return
        t, c = self.tema, self.tema.c
        self.lotes = {}

        raiz = tk.Frame(w, bg=c["fondo"])
        raiz.pack(fill="both", expand=True, padx=24, pady=(16, 18))
        es.titulo(raiz, t, "Importar cuentas", 20).pack(anchor="w")
        es.etiqueta(raiz, t, "En Google Authenticator abre el menú → «Transferir cuentas» → «Exportar "
                    "cuentas», elige las cuentas y lee aquí el QR que aparece.", 10, "secundario",
                    justify="left", wraplength=es.escalar(w, 480)).pack(anchor="w", pady=(6, 8))
        aviso_movil = tk.Frame(raiz, bg=c["fondo"])
        aviso_movil.pack(anchor="w", pady=(0, 14))
        tk.Label(aviso_movil, text=es.ICONO["movil"], font=t.icono(11), bg=c["fondo"],
                 fg=c["exito"]).pack(side="left", padx=(0, 8))
        es.etiqueta(aviso_movil, t, "Tus cuentas seguirán también en el móvil: exportar no las borra.",
                    9, "secundario").pack(side="left")

        pie = tk.Frame(raiz, bg=c["fondo"])
        pie.pack(side="bottom", fill="x", pady=(14, 0))
        self.ttk.Button(pie, text="Cerrar", command=w.destroy).pack(side="right")

        aviso = es.BarraAviso(raiz, t)
        acciones = [
            ("camara", "Escanear con la cámara", "Enseña a la webcam el QR que muestra el móvil",
             lambda: self._camara(w, aviso)),
            ("imagen", "Abrir una captura o foto del QR", "Pásala al PC por cable y bórrala después",
             lambda: self._imagen(w, aviso)),
            ("pantalla", "Leer un QR de la pantalla", "Para un QR que ya se ve en este PC",
             lambda: self._pantalla(w, aviso)),
            ("enlace", "Pegar un enlace", "otpauth:// u otpauth-migration://",
             lambda: self._enlace(w, aviso)),
            ("teclado", "Escribir la clave", "La clave en texto que te da la web",
             lambda: self._manual(w, aviso)),
        ]
        for icono, titulo, descripcion, comando in acciones:
            es.TarjetaAccion(raiz, t, icono, titulo, descripcion, comando).pack(fill="x", pady=3)
        aviso.empaquetar_al_mostrar(fill="x", pady=(14, 0))
        w.bind("<Escape>", lambda e: w.destroy())
        self.es.al_frente(w)

    def _importar_textos(self, textos, aviso):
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
                mensajes.append("Añadidas: " + ", ".join(etiqueta(x) for x in anadidas) + ".")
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
        aviso.mostrar("\n".join(mensajes), "ok" if validos else "error")
        return validos

    def _pantalla(self, w, aviso):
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
                self.es.al_frente(w)
            if not textos:
                aviso.mostrar("No he encontrado ningún QR en la pantalla. Asegúrate de que se ve entero "
                              "y de que no lo tapa ninguna ventana.", "error")
                return
            self._importar_textos(textos, aviso)

        w.after(400, leer)

    def _imagen(self, w, aviso):
        from tkinter import filedialog

        ruta = filedialog.askopenfilename(
            parent=w, title="Elige la imagen con el QR",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            textos = leer_qr(leer_imagen(ruta))
        except ValueError as exc:
            aviso.mostrar(str(exc), "error")
            return
        if not textos:
            aviso.mostrar("No he encontrado ningún QR en esa imagen. Prueba con una captura de pantalla "
                          "o con una foto más cercana y nítida.", "error")
            return
        if self._importar_textos(textos, aviso):
            aviso.mostrar(aviso.texto + "\n\nConsejo: borra la imagen, porque contiene tus claves.", "ok")

    def _enlace(self, w, aviso):
        r = self.es.formulario(w, self.tema, "Pegar enlace", "Pegar un enlace",
                               [("texto", "Enlace otpauth:// u otpauth-migration://", "", False)],
                               boton="Importar",
                               validar=lambda v: None if v["texto"].strip() else "Pega el enlace.")
        if r:
            self._importar_textos([r["texto"]], aviso)

    def _manual(self, w, aviso):
        def crear(v):
            return nueva_cuenta(v["secreto"], v["emisor"], v["nombre"])

        def validar(v):
            try:
                cuenta = crear(v)
            except ValueError as exc:
                return str(exc)
            if not cuenta["emisor"] and not cuenta["nombre"]:
                return "Pon al menos el nombre del servicio."
            return None

        r = self.es.formulario(
            w, self.tema, "Añadir clave", "Añadir una cuenta",
            [("emisor", "Servicio (p. ej. GitHub)", "", False),
             ("nombre", "Cuenta (opcional)", "", False),
             ("secreto", "Clave secreta", "", False)],
            boton="Añadir", validar=validar,
            nota="Es la clave que da la web al elegir «¿No puedes escanear el código?». "
                 "Añádela también en el móvil para tenerla en los dos sitios.")
        if not r:
            return
        cuenta = crear(r)
        anadidas, _ = self.almacen.anadir([cuenta])
        if anadidas:
            aviso.mostrar(f"Añadida: {etiqueta(cuenta)}.", "ok")
            self._avisar_cambio()
        else:
            aviso.mostrar("Esa clave ya estaba en el PC.", "info")

    def _camara(self, w, aviso):
        import cv2
        from PIL import Image, ImageTk

        tk, es, t, c = self.tk, self.es, self.tema, self.tema.c
        aviso.mostrar("Buscando la cámara…", "info")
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
            aviso.mostrar(motivo + "\n\nMientras tanto puedes usar «Abrir una captura o foto del QR».",
                          "error")
            return
        aviso.ocultar()

        v = tk.Toplevel(w)
        v.withdraw()
        v.title("Escanear QR")
        v.attributes("-topmost", True)
        es.preparar_ventana(v, t)
        raiz = tk.Frame(v, bg=c["fondo"])
        raiz.pack(fill="both", expand=True, padx=20, pady=16)
        es.titulo(raiz, t, "Enseña el QR a la cámara", 16).pack(anchor="w", pady=(0, 10))
        imagen = tk.Label(raiz, bg=c["tarjeta"])
        imagen.pack()
        aviso_camara = es.BarraAviso(raiz, t)
        aviso_camara.empaquetar_al_mostrar(fill="x", pady=(10, 0))
        aviso_camara.mostrar("Acerca el móvil con el QR a la cámara…", "info")
        vistos, contador = set(), [0]

        def cerrar():
            camara.release()
            v.destroy()

        pie = tk.Frame(raiz, bg=c["fondo"])
        pie.pack(side="bottom", fill="x", pady=(12, 0))
        self.ttk.Button(pie, text="Cerrar", command=cerrar).pack(side="right")

        def tic():
            if not v.winfo_exists():
                return
            ok, fotograma = camara.read()
            if ok:
                contador[0] += 1
                if contador[0] % 3 == 0:
                    nuevos = [x for x in leer_qr(fotograma, rapido=True) if x not in vistos]
                    if nuevos:
                        vistos.update(nuevos)
                        valido = self._importar_textos(nuevos, aviso)
                        aviso_camara.mostrar(aviso.texto, "ok" if valido else "error")
                rgb = Image.fromarray(cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB))
                rgb.thumbnail((es.escalar(v, 560), es.escalar(v, 420)))
                foto = ImageTk.PhotoImage(rgb)
                imagen.configure(image=foto)
                imagen.image = foto
            v.after(40, tic)

        v.protocol("WM_DELETE_WINDOW", cerrar)
        v.bind("<Escape>", lambda e: cerrar())
        tic()
        es.al_frente(v)

    # -- gestionar --------------------------------------------------------
    def gestionar(self):
        tk, es = self.tk, self.es
        w, nueva = self._ventana("gestionar", "Cuentas 2FA", 520, 600)
        if not nueva:
            return
        t, c = self.tema, self.tema.c

        raiz = tk.Frame(w, bg=c["fondo"])
        raiz.pack(fill="both", expand=True, padx=24, pady=(16, 18))
        es.titulo(raiz, t, "Tus cuentas", 20).pack(anchor="w")
        resumen = es.etiqueta(raiz, t, "", 10, "secundario")
        resumen.pack(anchor="w", pady=(4, 12))
        pie = tk.Frame(raiz, bg=c["fondo"])
        pie.pack(side="bottom", fill="x", pady=(14, 0))
        self.ttk.Button(pie, text="Cerrar", command=w.destroy).pack(side="right")
        self.ttk.Button(pie, text="Importar cuentas", style="Accent.TButton",
                        command=self.importar).pack(side="right", padx=(0, 8))
        lista = es.Lista(raiz, t)
        lista.pack(fill="both", expand=True)

        def fila(cuenta):
            marco = tk.Frame(lista.interior, bg=c["tarjeta"], highlightthickness=1,
                             highlightbackground=c["borde"], highlightcolor=c["borde"])
            marco.pack(fill="x", pady=3)
            principal = cuenta["emisor"] or cuenta["nombre"] or "Sin nombre"
            es.Avatar(marco, t, principal, 32, fondo=c["tarjeta"]).pack(side="left", padx=(14, 12), pady=12)
            textos = tk.Frame(marco, bg=c["tarjeta"])
            textos.pack(side="left", fill="x", expand=True)
            tk.Label(textos, text=principal, font=t.fuente(10, semi=True), bg=c["tarjeta"],
                     fg=c["texto"], anchor="w").pack(fill="x")
            if cuenta["emisor"] and cuenta["nombre"]:
                tk.Label(textos, text=cuenta["nombre"], font=t.fuente(9), bg=c["tarjeta"],
                         fg=c["tenue"], anchor="w").pack(fill="x")
            es.BotonIcono(marco, t, "borrar", lambda: eliminar(cuenta), fondo=c["tarjeta"],
                          tooltip="Quitar del PC").pack(side="right", padx=(0, 10))
            es.BotonIcono(marco, t, "editar", lambda: renombrar(cuenta), fondo=c["tarjeta"],
                          tooltip="Renombrar").pack(side="right")

        def recargar():
            lista.vaciar()
            cuentas = self.almacen.ordenadas()
            n = len(cuentas)
            resumen.configure(text=(f"{n} cuenta{'s' if n != 1 else ''} en este PC · siguen también en tu móvil"
                                    if n else "Aún no hay cuentas en este PC"))
            for cuenta in cuentas:
                fila(cuenta)
            if not cuentas:
                self._estado_vacio(lista.interior, "escudo", "Aún no hay cuentas",
                                   "Pulsa «Importar cuentas» para traerlas de Google Authenticator.")

        def renombrar(cuenta):
            r = es.formulario(w, t, "Renombrar", "Renombrar cuenta",
                              [("emisor", "Servicio", cuenta["emisor"], False),
                               ("nombre", "Cuenta", cuenta["nombre"], False)],
                              validar=lambda v: None if (v["emisor"].strip() or v["nombre"].strip())
                              else "Pon al menos el nombre del servicio.")
            if r:
                self.almacen.renombrar(cuenta["id"], r["emisor"], r["nombre"])
                self._avisar_cambio()

        def eliminar(cuenta):
            if es.confirmar(w, t, "Quitar cuenta", "¿Quitar esta cuenta del PC?",
                            f"«{etiqueta(cuenta)}» dejará de aparecer aquí, pero seguirá en tu móvil.",
                            boton="Quitar"):
                self.almacen.eliminar(cuenta["id"])
                self._avisar_cambio()

        self._recargar_gestion = recargar
        recargar()
        w.bind("<Escape>", lambda e: w.destroy())
        self.es.al_frente(w)
