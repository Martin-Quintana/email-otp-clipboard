"""Genera empaquetado/icono.ico (el mismo dibujo que el icono de la bandeja, en varios tamaños)."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 1024  # se dibuja grande y se reduce para que los bordes queden suaves
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((32, 192, 992, 832), radius=192, fill=(37, 99, 235))
for x in (272, 512, 752):
    d.ellipse((x - 96, 416, x + 96, 608), fill="white")
salida = Path(__file__).with_name("icono.ico")
img.save(salida, sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
img.resize((256, 256), Image.LANCZOS).save(Path(__file__).with_name("icono.png"))
print("ok", salida)
