"""Genera la imagen destacada de un artículo del blog de Pymemarket.

Uso:  python scripts/portada_blog.py SLUG "Título del artículo" ["Etiqueta"]
Necesita Pillow con soporte WebP (pip install pillow).

Dibuja la imagen a 2400x1260 (doble resolución) y crea:
- static/blog/SLUG.png: 1200x630, para redes sociales (og:image) y navegadores antiguos.
- static/blog/SLUG-400.webp ... SLUG-2400.webp: versiones WebP que la web sirve con srcset,
  para que el listado y la cabecera del artículo se vean nítidos (también en pantallas retina).
"""
import os
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

ESCALA = 2  # se dibuja al doble y se reduce: texto y logo más nítidos
ANCHOS_WEBP = (400, 800, 1200, 1600, 2400)  # deben coincidir con ANCHOS_IMAGEN_BLOG de app.py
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
    e = ESCALA
    w, h = 1200 * e, 630 * e
    img = Image.new('RGB', (w, h), AZUL)
    d = ImageDraw.Draw(img)
    # Degradado diagonal suave
    for y in range(h):
        t = y / h
        color = tuple(int(AZUL[i] * (1 - t) + AZUL_CLARO[i] * t * 0.55 + AZUL[i] * t * 0.45) for i in range(3))
        d.line([(0, y), (w, y)], fill=color)
    # Formas decorativas
    d.ellipse([w - 330 * e, -160 * e, w + 170 * e, 340 * e], outline=(120, 175, 245), width=3 * e)
    d.ellipse([w - 250 * e, h - 210 * e, w + 90 * e, h + 130 * e], outline=VERDE, width=10 * e)
    d.rectangle([70 * e, 92 * e, 190 * e, 100 * e], fill=VERDE)
    # Etiqueta
    d.text((70 * e, 122 * e), 'BLOG DE PYME MARKET', font=fuente(26 * e), fill=(210, 228, 255))
    # Título (ajusta el tamaño para que quepa en 4 líneas)
    for tamano in (68, 62, 56, 50, 46):
        f = fuente(tamano * e)
        ancho = max(10, int(900 / (tamano * 0.56)))
        lineas = textwrap.wrap(titulo, width=ancho)
        if len(lineas) <= 4:
            break
    y = 180 * e
    for linea in lineas[:4]:
        d.text((70 * e, y), linea, font=f, fill=BLANCO)
        y += int(tamano * 1.22 * e)
    # Pie
    d.text((70 * e, h - 92 * e), etiqueta, font=fuente(26 * e), fill=(210, 228, 255))
    d.text((70 * e, h - 56 * e), 'www.pymemarket.es', font=fuente(26 * e), fill=(125, 220, 147))
    logo_ruta = os.path.join(RAIZ, 'static', 'pymemarket_logo_transparent.png')
    if os.path.exists(logo_ruta):
        logo = Image.open(logo_ruta).convert('RGBA')
        logo.thumbnail((210 * e, 110 * e), Image.LANCZOS)
        fondo = Image.new('RGBA', (logo.width + 28 * e, logo.height + 20 * e), (255, 255, 255, 255))
        fondo.alpha_composite(logo, (14 * e, 10 * e))
        img.paste(fondo, (w - fondo.width - 60 * e, h - fondo.height - 50 * e), fondo)
    carpeta = os.path.join(RAIZ, 'static', 'blog')
    os.makedirs(carpeta, exist_ok=True)
    for ancho in ANCHOS_WEBP:
        alto = round(ancho * 630 / 1200)
        version = img if ancho == w else img.resize((ancho, alto), Image.LANCZOS)
        version.save(os.path.join(carpeta, f'{slug}-{ancho}.webp'), 'WEBP', quality=88, method=6)
    salida = os.path.join(carpeta, f'{slug}.png')
    img.resize((1200, 630), Image.LANCZOS).save(salida, optimize=True)
    return salida


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    print(generar(*sys.argv[1:4]))
