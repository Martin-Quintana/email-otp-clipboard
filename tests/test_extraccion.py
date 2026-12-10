"""Pruebas de la detección de códigos. Ejecutar con:  python tests/test_extraccion.py"""
import sys
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codigos import codigo_de_mensaje, extraer_codigo  # noqa: E402

CASOS = [
    # (asunto, cuerpo, código esperado o None)
    ("G-482913 is your Google verification code", "", "482913"),
    ("Tu código de verificación", "Hola,\n\nTu código es: 731 204\n\nCaduca en 10 minutos.", "731204"),
    ("Código de seguridad de tu cuenta", "Usa el siguiente código de seguridad para la cuenta: 5829", "5829"),
    ("Verify your email", "Your verification code expires in 10 minutes. Code: 120934", "120934"),
    ("Your OTP", "Your One Time Password (OTP) is 845221. Don't share it.", "845221"),
    ("Confirma tu inicio de sesión", "Introduce este código\n\n  093412  \n\nSi no fuiste tú, ignóralo.", "093412"),
    ("Steam Guard", "Your Steam Guard code: F7K2Q", "F7K2Q"),
    ("123456 es tu código de acceso", "", "123456"),
    ("Tu código", "Código: 482-913", "482913"),
    # No deben dar código
    ("Factura de diciembre 2025", "Importe 45,30 EUR. Pedido 12345678.", None),
    ("Newsletter", "Ofertas de 2025 con un 20% de descuento", None),
    ("Tu pedido #554433 ha sido enviado", "Gracias por tu compra", None),
    ("Restablece tu contraseña", "Haz clic: https://x.com/reset?code=998877 para continuar", None),
]


def correo_html():
    m = EmailMessage()
    m["Subject"] = "Your login code"
    m["From"] = "Servicio <no-reply@example.com>"
    m.set_content("Abre este correo en HTML")
    m.add_alternative(
        "<html><head><style>.x{color:#123456}</style></head><body>"
        "<p>Use this code to sign in:</p>"
        "<div style='font-size:32px'><b>&nbsp;628&#8203;491&nbsp;</b></div>"
        "<p>&copy; 2025 Example Inc.</p></body></html>",
        subtype="html",
    )
    return m


def main():
    fallos = 0
    for asunto, cuerpo, esperado in CASOS:
        obtenido = extraer_codigo(asunto, cuerpo)
        ok = obtenido == esperado
        fallos += not ok
        print("OK " if ok else "MAL", f"{asunto!r} -> {obtenido}", "" if ok else f"(esperado {esperado})")

    obtenido = codigo_de_mensaje(correo_html())
    ok = obtenido == "628491"
    fallos += not ok
    print("OK " if ok else "MAL", f"correo HTML -> {obtenido}")

    print(f"\n{len(CASOS) + 1 - fallos}/{len(CASOS) + 1} correctos")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
