"""Prepara un artículo del blog de Pymemarket para publicarlo con la rutina semanal.

Uso:
  python scripts/nuevo_articulo.py --html articulo.html --titulo "..." --slug ... \
      --keyword "..." --seo-title "..." --meta "..." [--semana N] [--borrador] [--fecha AAAA-MM-DD]

- Programa el artículo para el jueves siguiente a las 9:00, hora de Madrid (o la fecha indicada).
- Genera la imagen destacada en static/blog/SLUG.png y sus versiones WebP (static/blog/SLUG-*.webp).
- Escribe content/blog/AAAA-MM-DD-SLUG.json, que la web importa al desplegarse.
- Imprime las comprobaciones del paso 5 del skill. Sale con error si el slug ya existe.
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'scripts'))
MADRID = ZoneInfo('Europe/Madrid')
EXTERNOS_PERMITIDOS = ('https://www.boe.es/', 'https://www.agenciatributaria.es/', 'https://sede.agenciatributaria.gob.es/',
                       'https://www.ine.es/', 'https://www.enisa.es/', 'https://www.sepe.es/', 'https://www.seg-social.es/',
                       'https://www.aepd.es/', 'https://www.ico.es/', 'https://www.registradores.org/')


def jueves_siguiente(hoy=None):
    hoy = hoy or datetime.now(MADRID).date()
    dias = (3 - hoy.weekday()) % 7 or 7
    return hoy + timedelta(days=dias)


def comprobar(html, keyword, titulo, seo_title, meta):
    texto = re.sub(r'<[^>]+>', ' ', html)
    palabras = len(re.findall(r'\w+', texto))
    kw = len(re.findall(re.escape(keyword.lower()), texto.lower()))
    enlaces = re.findall(r'href="([^"]*)"', html)
    externos = [e for e in enlaces if not e.startswith(('https://www.pymemarket.es', 'https://acpartners.es', '/'))]
    ac = [e for e in enlaces if e.startswith('https://acpartners.es')]
    avisos = []
    if not 1200 <= palabras <= 1700:
        avisos.append(f'Extensión fuera de rango: {palabras} palabras (1.200-1.700).')
    if not 4 <= kw <= 7:
        avisos.append(f'La palabra clave aparece {kw} veces (4-7).')
    if len(titulo) > 60:
        avisos.append(f'Título de {len(titulo)} caracteres (máx. 60).')
    if len(seo_title) > 65:
        avisos.append(f'Título SEO de {len(seo_title)} caracteres (máx. 65).')
    if not 120 <= len(meta) <= 155:
        avisos.append(f'Metadescripción de {len(meta)} caracteres (120-155).')
    if len(externos) > 1:
        avisos.append(f'Hay {len(externos)} enlaces externos (máx. 1): {externos}')
    for e in externos:
        if not e.startswith(EXTERNOS_PERMITIDOS):
            avisos.append(f'Enlace externo no permitido: {e}')
    if len(set(ac)) > 1:
        avisos.append(f'Hay {len(set(ac))} enlaces distintos a AC Partners (máx. 1): {ac}')
    if '{{' in html or 'href=""' in html or '<h1' in html.lower():
        avisos.append('Quedan "{{", enlaces vacíos o un <h1> en el HTML.')
    if re.search(r'\bpeque[ñn]', texto.lower()):
        avisos.append('Aparece "pequeño/a": en Pymemarket no se recalca el tamaño.')
    for t in ('valorar mi empresa', 'tasación de empresas', 'valoración de empresas', 'informe pericial', 'compraventa de empresas'):
        if t in texto.lower():
            avisos.append(f'Aparece "{t}", término de AC Partners: quítalo o déjalo solo como texto del enlace a AC Partners.')
    print(f'Palabras: {palabras} | palabra clave: {kw} | título: {len(titulo)} | título SEO: {len(seo_title)} | meta: {len(meta)}')
    print(f'Enlaces: {len(enlaces)} (externos {len(externos)}, AC Partners {len(ac)})')
    for a in avisos:
        print('AVISO:', a)
    return avisos


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--html', required=True)
    p.add_argument('--titulo', required=True)
    p.add_argument('--slug', required=True)
    p.add_argument('--keyword', required=True)
    p.add_argument('--seo-title', required=True)
    p.add_argument('--meta', required=True)
    p.add_argument('--semana', type=int)
    p.add_argument('--borrador', action='store_true')
    p.add_argument('--fecha', help='Fecha de publicación AAAA-MM-DD (por defecto, el jueves siguiente)')
    p.add_argument('--solo-comprobar', action='store_true')
    a = p.parse_args()

    html = open(a.html, encoding='utf-8').read().strip()
    avisos = comprobar(html, a.keyword, a.titulo, a.seo_title, a.meta)
    if a.solo_comprobar:
        return

    if glob.glob(os.path.join(RAIZ, 'content', 'blog', f'*-{a.slug}.json')):
        sys.exit(f'ERROR: ya existe un artículo con el slug {a.slug} en content/blog/.')
    dia = date.fromisoformat(a.fecha) if a.fecha else jueves_siguiente()
    publish_at = datetime(dia.year, dia.month, dia.day, 9, 0, tzinfo=MADRID)

    from portada_blog import generar
    imagen = generar(a.slug, a.titulo)
    datos = {
        'semana': a.semana,
        'title': a.titulo,
        'slug': a.slug,
        'estado': 'borrador' if a.borrador else 'programado',
        'publish_at': publish_at.isoformat(),
        'seo_title': a.seo_title,
        'seo_description': a.meta,
        'featured_image': os.path.relpath(imagen, RAIZ).replace(os.sep, '/'),
        'author': 'Pyme Market',
        'content': html,
    }
    salida = os.path.join(RAIZ, 'content', 'blog', f'{dia.isoformat()}-{a.slug}.json')
    with open(salida, 'w', encoding='utf-8') as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    print('Creado:', os.path.relpath(salida, RAIZ), '|', os.path.relpath(imagen, RAIZ), '+ versiones WebP')
    print('Archivos para el commit:', os.path.relpath(salida, RAIZ), f'static/blog/{a.slug}.png', f'static/blog/{a.slug}-*.webp')
    print('Estado:', datos['estado'], '| publicación:', publish_at.strftime('%d/%m/%Y %H:%M'), '(hora de Madrid)')
    if avisos:
        print(f'{len(avisos)} aviso(s): corrígelos y vuelve a generar, o deja el artículo en borrador.')


if __name__ == '__main__':
    main()
