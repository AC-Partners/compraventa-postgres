"""Genera la imagen destacada (1200x630) de un artículo del blog de Pymemarket.

Uso:  python scripts/portada_blog.py SLUG "Título del artículo" ["Etiqueta"]
Crea static/blog/SLUG.png. Necesita Pillow (pip install pillow).
"""
import os
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AZUL = (0, 86, 179)        # #0056b3
AZUL_CLARO = (0, 123, 255)  # #007bff
VERDE = (40, 167, 69)       # #28a745
BLANCO = (255, 255, 255)
FUENTES = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
    '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
    '/Library/Fonts/Arial Bold.ttf',
    'C:/Windows/Fonts/arialbd.ttf',
]


def fuente(tamano):
    for ruta in FUENTES:
        if os.path.exists(ruta):
            return ImageFont.truetype(ruta, tamano)
    return ImageFont.load_default(size=tamano)


def generar(slug, titulo, etiqueta='Guía para vender, comprar o traspasar un negocio'):
    w, h = 1200, 630
    img = Image.new('RGB', (w, h), AZUL)
    d = ImageDraw.Draw(img)
    # Degradado diagonal suave
    for y in range(h):
        t = y / h
        color = tuple(int(AZUL[i] * (1 - t) + AZUL_CLARO[i] * t * 0.55 + AZUL[i] * t * 0.45) for i in range(3))
        d.line([(0, y), (w, y)], fill=color)
    # Formas decorativas
    d.ellipse([w - 330, -160, w + 170, 340], outline=(120, 175, 245), width=3)
    d.ellipse([w - 250, h - 210, w + 90, h + 130], outline=VERDE, width=10)
    d.rectangle([70, 92, 190, 100], fill=VERDE)
    # Etiqueta
    d.text((70, 122), 'BLOG DE PYME MARKET', font=fuente(26), fill=(210, 228, 255))
    # Título (ajusta el tamaño para que quepa en 4 líneas)
    for tamano in (68, 62, 56, 50, 46):
        f = fuente(tamano)
        ancho = max(10, int(900 / (tamano * 0.56)))
        lineas = textwrap.wrap(titulo, width=ancho)
        if len(lineas) <= 4:
            break
    y = 180
    for linea in lineas[:4]:
        d.text((70, y), linea, font=f, fill=BLANCO)
        y += int(tamano * 1.22)
    # Pie
    d.text((70, h - 92), etiqueta, font=fuente(26), fill=(210, 228, 255))
    d.text((70, h - 56), 'www.pymemarket.es', font=fuente(26), fill=(125, 220, 147))
    logo_ruta = os.path.join(RAIZ, 'static', 'pymemarket_logo_transparent.png')
    if os.path.exists(logo_ruta):
        logo = Image.open(logo_ruta).convert('RGBA')
        logo.thumbnail((210, 110))
        fondo = Image.new('RGBA', (logo.width + 28, logo.height + 20), (255, 255, 255, 255))
        fondo.alpha_composite(logo, (14, 10))
        img.paste(fondo, (w - fondo.width - 60, h - fondo.height - 50), fondo)
    salida = os.path.join(RAIZ, 'static', 'blog', f'{slug}.png')
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    img.save(salida, optimize=True)
    return salida


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    print(generar(*sys.argv[1:4]))
