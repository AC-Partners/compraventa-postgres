"""Caché en memoria de las lecturas públicas de la base de datos (anuncios, blog, escaparate).

Por qué existe: Neon apaga la base de datos tras 5 minutos sin consultas y cobra (o agota el
plan gratuito) por cada hora encendida. Si cada visita (incluidos Google, Bing y otros bots)
consulta la base de datos, nunca llega a dormirse. Con esta caché, las páginas públicas se
sirven desde memoria y la base de datos solo se consulta:
  - la primera vez que la necesita cada proceso (al arrancar o tras un despliegue),
  - justo después de cualquier cambio hecho desde la web (publicar, editar, retirar, panel)
    o de las tareas de arranque (importar artículos del blog), porque invalidar() marca la
    copia como caducada en todos los procesos de gunicorn.
Todos los cambios pasan por la web, así que la copia no caduca sola. Si algún día se cambian
datos por fuera (p. ej. en la consola de Neon), se puede fijar CACHE_TTL_SEGUNDOS para que
se refresque cada cierto tiempo.

Si la base de datos no responde, se sirve la última copia buena que haya en memoria y, si el
proceso acaba de arrancar y no tiene ninguna, la última copia guardada como respaldo (por
ejemplo en Google Cloud Storage) mediante las funciones que se registran con
configurar_respaldo(). El respaldo solo debe contener datos que ya son públicos en la web.
"""
import json
import os
import threading
import time
from datetime import date, datetime
from decimal import Decimal

TTL_SEGUNDOS = int(os.environ.get('CACHE_TTL_SEGUNDOS', 0))  # 0 = sin caducidad por tiempo
# Archivo compartido por los procesos de gunicorn de la misma máquina: su fecha de
# modificación es la «versión» de los datos. invalidar() la cambia.
ARCHIVO_VERSION = os.environ.get('CACHE_ARCHIVO_VERSION', '/tmp/pymemarket-cache-version')

_lock = threading.Lock()
_entradas = {}          # clave -> {'valor': ..., 'cargado': timestamp, 'version': int}
_guardar_respaldo = None
_leer_respaldo = None
_respaldo_leido = False


def configurar_respaldo(guardar, leer):
    """guardar(dict) persiste la copia pública; leer() -> dict o None la recupera."""
    global _guardar_respaldo, _leer_respaldo
    _guardar_respaldo, _leer_respaldo = guardar, leer


def _version_actual():
    try:
        return os.stat(ARCHIVO_VERSION).st_mtime_ns
    except OSError:
        return 0


def invalidar():
    """Marca toda la caché como caducada (en este proceso y en los demás de la máquina).
    Las copias se conservan para servirlas si la base de datos no responde."""
    try:
        with open(ARCHIVO_VERSION, 'a'):
            pass
        ahora = time.time()
        os.utime(ARCHIVO_VERSION, (ahora, ahora))
    except OSError as e:
        print(f"AVISO Caché: no se pudo marcar la versión compartida: {e}")
    with _lock:
        for entrada in _entradas.values():
            entrada['cargado'] = 0


def _vigente(entrada, version, ttl):
    if entrada is None or entrada['version'] != version or entrada['cargado'] == 0:
        return False
    return not ttl or time.time() - entrada['cargado'] < ttl


def obtener(clave, cargar, ttl=None):
    """Devuelve la copia en caché de `clave` o la carga con cargar().
    Si cargar() falla, devuelve la última copia conocida (memoria o respaldo); si no hay, relanza."""
    ttl = TTL_SEGUNDOS if ttl is None else ttl
    version = _version_actual()
    with _lock:
        entrada = _entradas.get(clave)
        if _vigente(entrada, version, ttl):
            return entrada['valor']
    try:
        valor = cargar()
    except Exception as e:
        anterior = entrada['valor'] if entrada else _desde_respaldo(clave)
        if anterior is not None:
            print(f"AVISO Caché: la base de datos no responde; se sirve la última copia de '{clave}': {e}")
            return anterior
        raise
    with _lock:
        _entradas[clave] = {'valor': valor, 'cargado': time.time(), 'version': version}
    _persistir()
    return valor


def _desde_respaldo(clave):
    """Al arrancar sin base de datos: carga una vez el respaldo y lo usa como última copia."""
    global _respaldo_leido
    if _leer_respaldo is None:
        return None
    with _lock:
        if not _respaldo_leido:
            _respaldo_leido = True
            try:
                datos = _leer_respaldo() or {}
                for k, v in datos.items():
                    if k not in _entradas:
                        _entradas[k] = {'valor': v, 'cargado': 0, 'version': -1}
                print(f"AVISO Caché: cargado el respaldo con {len(datos)} conjuntos de datos.")
            except Exception as e:
                print(f"ERROR Caché: no se pudo leer el respaldo: {e}")
        entrada = _entradas.get(clave)
        return entrada['valor'] if entrada else None


def _persistir():
    """Guarda en el respaldo las copias actuales (en segundo plano, sin frenar la petición)."""
    if _guardar_respaldo is None:
        return
    with _lock:
        datos = {k: e['valor'] for k, e in _entradas.items() if e['version'] != -1}
    threading.Thread(target=_guardar_seguro, args=(datos,), daemon=True).start()


def _guardar_seguro(datos):
    try:
        _guardar_respaldo(datos)
    except Exception as e:
        print(f"AVISO Caché: no se pudo guardar el respaldo: {e}")


# --- Serialización JSON con fechas y decimales (para el respaldo) ---

def a_json(datos):
    def convertir(o):
        if isinstance(o, datetime):
            return {'__dt__': o.isoformat()}
        if isinstance(o, date):
            return {'__d__': o.isoformat()}
        if isinstance(o, Decimal):
            return {'__dec__': str(o)}
        raise TypeError(f"Tipo no serializable: {type(o)}")
    return json.dumps(datos, default=convertir, ensure_ascii=False)


def desde_json(texto):
    def revivir(d):
        if len(d) == 1:
            if '__dt__' in d:
                return datetime.fromisoformat(d['__dt__'])
            if '__d__' in d:
                return date.fromisoformat(d['__d__'])
            if '__dec__' in d:
                return Decimal(d['__dec__'])
        return d
    return json.loads(texto, object_hook=revivir)
