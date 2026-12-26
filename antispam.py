"""Filtro antispam de los formularios públicos (contacto, comprador, interés en anuncio, valoración).

Tres barreras que una persona no nota:
  1. Casilla trampa: un campo oculto que solo rellenan los robots.
  2. Tiempo mínimo: una marca de tiempo firmada en el formulario; nadie lo rellena en 3 segundos.
  3. Reglas sacadas de las solicitudes recibidas hasta dic-2026: enlaces en el nombre, dominios de
     correo desechables usados por bots, mensajes de «$50,000,000 al mes» con enlace, el mismo
     mensaje repetido y ráfagas de envíos desde el mismo correo o la misma IP.

evaluar() devuelve un veredicto:
  - 'spam'    -> se descarta sin tocar la base de datos ni enviar correo (al robot se le muestra
                 el mensaje de éxito para que no reintente).
  - 'dudoso'  -> se guarda y se envía como siempre, pero el aviso llega marcado «Posible spam».
  - 'ok'      -> normal.
Solo se bloquea lo evidente: ante la duda, el mensaje llega.
"""
import hashlib
import hmac
import re
import threading
import time
from collections import deque

from markupsafe import Markup, escape

CAMPO_TRAMPA = 'pagina_web'
CAMPO_TIEMPO = 'pm_t'
SEGUNDOS_MINIMOS = 3

# Robots que repiten exactamente el mismo nombre en cada oleada (datos de nov-dic 2026)
NOMBRES_SPAM = {'edwardenemy', 'jamesmug', 'robertsconi', 'davidsaups'}
# Dominios de correo desechables usados solo por bots en las solicitudes recibidas
DOMINIOS_SPAM = {'euploading.com', 'merepost.com'}
# Enlaces que no hacen sospechar (las propias webs)
DOMINIOS_PROPIOS = ('pymemarket.es', 'acpartners.es')

RE_ENLACE = re.compile(r'https?://|www\.|<\s*a\s|\[url', re.I)
RE_URL = re.compile(r'(?:https?://|www\.)([^\s/<>"\')]+)', re.I)
RE_DOLARES = re.compile(r'\$\s?\d|\d\s?\$')
RE_NOMBRE_PEGADO = re.compile(r'^[A-Z][a-z]+[A-Z][a-z]+$')  # «RobertSconi», «DavidSaups»
RE_OFERTA_FRIA = re.compile(
    r'\bSEO\b|backlinks?|google rankings?|\bAlexa\b|\bSiri\b|t\.me/|wa\.me/|telegram'
    r'|apoyo financiero|ayuda financiera|preseleccionad', re.I)

VENTANA_RAFAGA = 120      # segundos
MAX_EN_RAFAGA = 3         # el 4.º envío en 2 minutos desde el mismo correo o IP se descarta
VENTANA_DUPLICADO = 600   # el mismo correo + mensaje en 10 minutos

_lock = threading.Lock()
_envios = {}       # clave (correo o IP) -> deque de instantes
_vistos = {}       # huella de correo+mensaje -> instante


def _clave_firma(secreto):
    return (secreto or 'pymemarket-antispam').encode('utf-8')


def firmar_tiempo(secreto, ahora=None):
    t = str(int(ahora if ahora is not None else time.time()))
    firma = hmac.new(_clave_firma(secreto), t.encode(), hashlib.sha256).hexdigest()[:16]
    return f"{t}.{firma}"


def leer_tiempo(secreto, valor):
    """Devuelve el instante firmado o None si falta o no es válido."""
    try:
        t, firma = (valor or '').split('.', 1)
        esperada = hmac.new(_clave_firma(secreto), t.encode(), hashlib.sha256).hexdigest()[:16]
        if hmac.compare_digest(firma, esperada):
            return int(t)
    except (ValueError, TypeError):
        pass
    return None


def campos_html(secreto, form=None):
    """Campos ocultos para insertar dentro de cada <form>. Si la página se vuelve a mostrar tras un
    error de validación, conserva la marca de tiempo original para no penalizar a quien corrige rápido."""
    valor = None
    if form is not None and leer_tiempo(secreto, form.get(CAMPO_TIEMPO)) is not None:
        valor = form.get(CAMPO_TIEMPO)
    valor = valor or firmar_tiempo(secreto)
    return Markup(
        '<div aria-hidden="true" style="position:absolute;left:-10000px;top:auto;width:1px;height:1px;overflow:hidden">'
        f'<label>Deja este campo vacío <input type="text" name="{CAMPO_TRAMPA}" value="" tabindex="-1" autocomplete="off"></label>'
        '</div>'
        f'<input type="hidden" name="{CAMPO_TIEMPO}" value="{escape(valor)}">'
    )


def _dominio(email):
    return (email or '').rsplit('@', 1)[-1].strip().lower()


def _enlaces_externos(texto):
    return [d for d in RE_URL.findall(texto or '')
            if not any(d.lower().rstrip('.').endswith(p) for p in DOMINIOS_PROPIOS)]


def _anotar(clave, ahora):
    cola = _envios.setdefault(clave, deque())
    while cola and ahora - cola[0] > VENTANA_RAFAGA:
        cola.popleft()
    cola.append(ahora)
    return len(cola)


def _limpiar(ahora):
    if len(_envios) > 5000:
        for k in [k for k, c in _envios.items() if not c or ahora - c[-1] > VENTANA_RAFAGA]:
            del _envios[k]
    if len(_vistos) > 5000:
        for k in [k for k, t in _vistos.items() if ahora - t > VENTANA_DUPLICADO]:
            del _vistos[k]


def evaluar(secreto, form, nombre, email, mensaje='', ip=None, ahora=None):
    """Devuelve (veredicto, motivos). form es el formulario recibido (para la trampa y el tiempo);
    mensaje es todo el texto libre que escribió la persona."""
    ahora = ahora if ahora is not None else time.time()
    nombre = (nombre or '').strip()
    email = (email or '').strip().lower()
    mensaje = mensaje or ''
    spam, dudas = [], []

    # 1. Casilla trampa
    if (form.get(CAMPO_TRAMPA) or '').strip():
        spam.append('casilla trampa rellena')

    # 2. Tiempo mínimo
    t = leer_tiempo(secreto, form.get(CAMPO_TIEMPO))
    if t is None:
        dudas.append('formulario sin marca de tiempo (página antigua o envío automático)')
    elif ahora - t < SEGUNDOS_MINIMOS:
        spam.append(f'enviado en menos de {SEGUNDOS_MINIMOS} segundos')

    # 3. Reglas de contenido
    if RE_ENLACE.search(nombre):
        spam.append('enlace en el nombre')
    if _dominio(email) in DOMINIOS_SPAM:
        spam.append('correo desechable usado por robots')
    if nombre.lower() in NOMBRES_SPAM:
        spam.append('nombre usado por robots de spam')
    externos = _enlaces_externos(mensaje)
    if externos and RE_DOLARES.search(mensaje):
        spam.append('promesa de dinero en dólares con enlace')
    elif externos:
        dudas.append('el mensaje lleva enlaces a otras webs')
    if RE_NOMBRE_PEGADO.match(nombre):
        dudas.append('nombre con formato típico de robot')
    if RE_OFERTA_FRIA.search(mensaje):
        dudas.append('parece una oferta comercial no solicitada')

    # 4. Repeticiones y ráfagas
    with _lock:
        _limpiar(ahora)
        if email and mensaje.strip():
            huella = hashlib.sha256(f"{email}\n{mensaje.strip()}".encode('utf-8')).hexdigest()
            previo = _vistos.get(huella)
            _vistos[huella] = ahora
            if previo is not None and ahora - previo < VENTANA_DUPLICADO:
                spam.append('mensaje repetido')
        n_email = _anotar('e:' + email, ahora) if email else 0
        n_ip = _anotar('i:' + ip, ahora) if ip else 0
        if max(n_email, n_ip) > MAX_EN_RAFAGA:
            spam.append('demasiados envíos seguidos')

    if spam:
        return 'spam', spam
    if dudas:
        return 'dudoso', dudas
    return 'ok', []


def reiniciar():
    """Vacía la memoria de envíos (para pruebas)."""
    with _lock:
        _envios.clear()
        _vistos.clear()
