"""Pruebas de los códigos 2FA. Ejecutar con:  python tests/test_autenticador.py"""
import base64
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import autenticador as a  # noqa: E402

fallos = 0


def comprobar(descripcion, obtenido, esperado):
    global fallos
    ok = obtenido == esperado
    fallos += not ok
    print("OK " if ok else "MAL", descripcion, "" if ok else f"-> {obtenido!r} (esperado {esperado!r})")


def b32(texto):
    return base64.b32encode(texto.encode()).decode().rstrip("=")


# --- TOTP: vectores oficiales del RFC 6238 ---------------------------------
sha1 = b32("12345678901234567890")
sha256 = b32("12345678901234567890123456789012")
sha512 = b32("1234567890123456789012345678901234567890123456789012345678901234")
for t, e1, e256, e512 in [(59, "94287082", "46119246", "90693936"),
                          (1111111109, "07081804", "68084774", "25091201"),
                          (2000000000, "69279037", "90698825", "38618901")]:
    comprobar(f"RFC 6238 SHA1 t={t}", a.totp(sha1, t, 8, 30, "SHA1"), e1)
    comprobar(f"RFC 6238 SHA256 t={t}", a.totp(sha256, t, 8, 30, "SHA256"), e256)
    comprobar(f"RFC 6238 SHA512 t={t}", a.totp(sha512, t, 8, 30, "SHA512"), e512)
comprobar("6 cifras", a.totp(sha1, 59), "287082")
comprobar("segundos restantes", a.segundos_restantes(30, 59), 1)
comprobar("formato", a.formatear_codigo("287082"), "287 082")
comprobar("clave con espacios y minúsculas", a.normalizar_secreto("jbsw y3dp ehpk 3pxp"), "JBSWY3DPEHPK3PXP")
try:
    a.normalizar_secreto("esto no es base32!")
    comprobar("clave inválida da error", False, True)
except ValueError:
    comprobar("clave inválida da error", True, True)

# --- otpauth:// ------------------------------------------------------------
c = a.parsear_otpauth("otpauth://totp/GitHub:usuario%40ejemplo.com?secret=JBSWY3DPEHPK3PXP&issuer=GitHub")
comprobar("otpauth emisor", c["emisor"], "GitHub")
comprobar("otpauth nombre", c["nombre"], "usuario@ejemplo.com")
comprobar("otpauth etiqueta", a.etiqueta(c), "GitHub (usuario@ejemplo.com)")
comprobar("«+» como espacio", a.limpiar_texto("Epic+Games"), "Epic Games")
comprobar("«+» al final se respeta", a.limpiar_texto("Disney+"), "Disney+")
c = a.nueva_cuenta("JBSWY3DPEHPK3PXP", "Epic+Games", "yo+alias@gmail.com")
comprobar("servicio con «+» corregido", c["emisor"], "Epic Games")
comprobar("alias de Gmail con «+» intacto", c["nombre"], "yo+alias@gmail.com")
c = a.parsear_otpauth("otpauth://totp/Ejemplo?secret=JBSWY3DPEHPK3PXP&digits=8&algorithm=SHA256&period=60")
comprobar("otpauth parámetros", (c["digitos"], c["algoritmo"], c["periodo"]), (8, "SHA256", 60))


# --- otpauth-migration:// (exportación de Google Authenticator) -------------
def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def campo(num, valor):
    if isinstance(valor, int):
        return varint(num << 3) + varint(valor)
    if isinstance(valor, str):
        valor = valor.encode()
    return varint(num << 3 | 2) + varint(len(valor)) + valor


def otp(secreto, nombre, emisor, algoritmo=1, digitos=1, tipo=2):
    return (campo(1, secreto) + campo(2, nombre) + campo(3, emisor)
            + campo(4, algoritmo) + campo(5, digitos) + campo(6, tipo))


payload = (campo(1, otp(b"12345678901234567890", "yo@gmail.com", "Google"))
           + campo(1, otp(b"abcdefghij", "Discord:yo", ""))
           + campo(1, otp(b"0123456789", "contador", "Banco", tipo=1))
           + campo(2, 1) + campo(3, 2) + campo(4, 0) + campo(5, 777))
url = "otpauth-migration://offline?data=" + urllib.parse.quote(base64.b64encode(payload).decode(), safe="")
cuentas, lote, saltadas = a.cuentas_de_texto(url)
comprobar("migración: nº de cuentas", len(cuentas), 2)
comprobar("migración: clave", cuentas[0]["secreto"], sha1)
comprobar("migración: etiqueta Google", a.etiqueta(cuentas[0]), "Google (yo@gmail.com)")
comprobar("migración: emisor sacado del nombre", a.etiqueta(cuentas[1]), "Discord (yo)")
comprobar("migración: HOTP saltadas", saltadas, 1)
comprobar("migración: lote", lote, {"id": 777, "indice": 0, "total": 2})
comprobar("migración: código", a.codigo_de(cuentas[0], 59), "287082")

# --- Almacén cifrado -------------------------------------------------------
with tempfile.TemporaryDirectory() as carpeta:
    ruta = Path(carpeta) / "cuentas.dat"
    almacen = a.Almacen(ruta)
    anadidas, repetidas = almacen.anadir(cuentas)
    comprobar("almacén: añadidas", len(anadidas), 2)
    anadidas, repetidas = almacen.anadir(a.cuentas_de_texto(url)[0])
    comprobar("almacén: no duplica", (len(anadidas), repetidas), (0, 2))
    comprobar("almacén: cifrado (la clave no aparece en el archivo)", sha1.encode() in ruta.read_bytes(), False)
    comprobar("almacén: se vuelve a leer", len(a.Almacen(ruta).cuentas), 2)
    almacen.renombrar(cuentas[1]["id"], "Discord", "principal")
    almacen.eliminar(cuentas[0]["id"])
    releido = a.Almacen(ruta).cuentas
    comprobar("almacén: renombrar y eliminar", [a.etiqueta(c) for c in releido], ["Discord (principal)"])

# --- Lectura de QR ---------------------------------------------------------
try:
    import cv2
    import numpy as np
except ImportError:
    print("(sin OpenCV: se saltan las pruebas de QR)")
else:
    qr = cv2.QRCodeEncoder.create().encode(url)
    qr = cv2.resize(qr, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
    lienzo = np.full((1080, 1920, 3), 255, np.uint8)
    lienzo[200:200 + qr.shape[0], 700:700 + qr.shape[1]] = cv2.cvtColor(qr, cv2.COLOR_GRAY2BGR)
    comprobar("QR leído de una 'captura de pantalla'", a.leer_qr(lienzo), [url])
    comprobar("imagen sin QR", a.leer_qr(np.full((400, 400, 3), 255, np.uint8)), [])

# --- Atajo -----------------------------------------------------------------
comprobar("atajo ctrl+alt+c", a.parsear_atajo("ctrl+alt+c"), (0x4000 | 0x2 | 0x1, ord("C")))
comprobar("atajo win+shift+f9", a.parsear_atajo("Win + Shift + F9"), (0x4000 | 0x8 | 0x4, 0x78))

print("\n" + ("Todo correcto" if not fallos else f"{fallos} fallos"))
sys.exit(1 if fallos else 0)
