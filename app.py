# Importaciones necesarias para la aplicación Flask
from flask import Flask, render_template, request, redirect, url_for, flash, Response, send_from_directory, g
import os
import re
import psycopg2
import psycopg2.extras
from werkzeug.utils import secure_filename
from email.message import EmailMessage
import socket
import requests
import json # Importa el módulo json para cargar las actividades y sectores
import locale # Importa el módulo locale para formato numérico
import uuid # Para generar nombres de archivo únicos en GCS y tokens
from datetime import timedelta, datetime # Necesario para generar URLs firmadas temporales y manejar fechas
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation
from functools import wraps # Necesario para el decorador admin_required
from slugify import slugify # Necesario para generar slugs amigables
from contenido_listados import TEXTOS_PROVINCIA, TEXTOS_SECTOR  # Textos propios de los listados SEO
from contenido_traspasos import GUIA_SEO, GUIA_TITULO, GUIA_TEXTO, TRASPASOS_ACTIVIDAD  # Guía y páginas de traspasos
from contenido_comprar import COMPRAR_SEO, COMPRAR_TITULO, COMPRAR_TEXTO, COMPRAR_FAQ, AC_COMPRAVENTA  # Landing del comprador
import cache_bd  # Caché de las lecturas públicas (Neon se duerme si no se consulta)
import calculadora # Calculadora de valoración por múltiplos (Observatorio AC Partners)

# IMPORTACIONES PARA GOOGLE CLOUD STORAGE
from google.cloud import storage # Importa la librería cliente de GCS

# Inicialización de la aplicación Flask
app = Flask(__name__)
# Configuración de la clave secreta para la seguridad de Flask (sesiones, mensajes flash, etc.)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'default-secret-key')

# URL pública del sitio (para canonical, Open Graph, sitemap y datos estructurados)
SITE_URL = os.environ.get('SITE_URL', 'https://www.pymemarket.es').rstrip('/')
# Microsoft Clarity: identificador del proyecto. Vacío = Clarity desactivado.
CLARITY_ID = os.environ.get('CLARITY_ID', '').strip()

# --- PROCESADOR DE CONTEXTO GLOBAL DE JINJA2 ---
# Esta función inyectará 'current_year' en todas las plantillas automáticamente.
@app.context_processor
def inject_global_variables():
    """Inyecta variables globales como el año actual en todas las plantillas."""
    canonical_url = SITE_URL + request.path
    # Clarity no se carga en el panel de administración
    clarity_id = '' if request.path.startswith('/admin') else CLARITY_ID
    return dict(current_year=datetime.now().year, canonical_url=canonical_url, site_url=SITE_URL,
                clarity_id=clarity_id)

# ---------------------------------------------------------------
# INICIO DE LA SECCIÓN DE CONFIGURACIÓN DE GOOGLE CLOUD STORAGE
# ---------------------------------------------------------------

# Obtener el nombre del bucket de GCS de las variables de entorno de Render.com
CLOUD_STORAGE_BUCKET = os.environ.get('CLOUD_STORAGE_BUCKET')

# Configuración de la imagen por defecto en GCS
# Asume que 'Pymemarket_logo.png' ya está subido a la raíz de tu bucket de GCS
# y que el bucket es público para esta imagen también.
app.config['DEFAULT_IMAGE_GCS_FILENAME'] = 'Pymemarket_logo.png'

# Inicializar el cliente de Cloud Storage
storage_client = None # Inicializar a None por defecto
try:
    if CLOUD_STORAGE_BUCKET and os.environ.get('GCP_SERVICE_ACCOUNT_KEY_JSON'):
        credentials_json = os.environ.get('GCP_SERVICE_ACCOUNT_KEY_JSON')
        try:
            credentials_dict = json.loads(credentials_json)
            storage_client = storage.Client.from_service_account_info(credentials_dict)
        except json.JSONDecodeError as jde:
            print(f"ERROR GCS Init: No se pudo parsear GCP_SERVICE_ACCOUNT_KEY_JSON. Error: {jde}")
            storage_client = None
        except Exception as e:
            print(f"ERROR GCS Init: Error inesperado al inicializar con from_service_account_info: {e}")
            storage_client = None
    elif CLOUD_STORAGE_BUCKET:
        # Si no hay credenciales de cuenta de servicio, intenta inicializar de forma predeterminada
        # (útil en entornos GCS si las credenciales se gestionan de otra forma, como Default Application Credentials)
        storage_client = storage.Client()
    else:
        # Si CLOUD_STORAGE_BUCKET no está definido, las funciones de GCS se omitirán.
        pass

except Exception as e:
    storage_client = None
    print(f"ERROR GCS Init: Error general al inicializar Google Cloud Storage client: {e}")
    print("GCS functions will be skipped.")

# Funciones de utilidad para Google Cloud Storage

def upload_to_gcs(file_stream, filename):
    """
    Sube un archivo a Google Cloud Storage.
    Asume que el bucket ya está configurado para acceso público.
    """
    if not storage_client or not CLOUD_STORAGE_BUCKET:
        print("ADVERTENCIA GCS Upload: Cliente de almacenamiento o nombre de bucket no configurado.")
        return None
    try:
        bucket = storage_client.bucket(CLOUD_STORAGE_BUCKET)
        blob = bucket.blob(filename)
        file_stream.seek(0) # Rebobinar el stream al principio
        blob.upload_from_file(file_stream)
        # No es necesario llamar a blob.make_public() aquí si el bucket ya es público por defecto.
        print(f"INFO GCS Upload: Archivo {filename} subido con éxito a GCS.")
        return filename
    except Exception as e:
        print(f"ERROR GCS Upload: Error al subir {filename} a GCS: {e}")
        return None

def get_public_image_url(filename):
    """
    Genera una URL pública directa para un archivo en GCS.
    Esta función asume que el bucket y el objeto son accesibles públicamente.
    """
    if not CLOUD_STORAGE_BUCKET:
        # Si el bucket no está configurado, intenta devolver una URL estática local como fallback.
        # Esto solo funcionará si tienes el archivo en tu carpeta 'static' local
        # y tu aplicación está sirviendo archivos estáticos.
        print("ADVERTENCIA GCS URL: Nombre de bucket de GCS no configurado. Usando fallback de URL estática local.")
        return url_for('static', filename=app.config['DEFAULT_IMAGE_GCS_FILENAME'])
    try:
        # Construye la URL pública estándar de GCS
        url = f"https://storage.googleapis.com/{CLOUD_STORAGE_BUCKET}/{filename}"
        return url
    except Exception as e:
        print(f"ERROR GCS URL: Error al generar URL pública para {filename}: {e}")
        # Fallback a la URL pública de la imagen por defecto si falla la generación.
        # Asegúrate de que DEFAULT_IMAGE_GCS_FILENAME también sea público en GCS.
        return f"https://storage.googleapis.com/{CLOUD_STORAGE_BUCKET}/{app.config['DEFAULT_IMAGE_GCS_FILENAME']}"


def delete_from_gcs(filename):
    """
    Elimina un archivo de Google Cloud Storage.
    """
    if not storage_client or not CLOUD_STORAGE_BUCKET:
        print("ADVERTENCIA GCS Delete: Cliente de almacenamiento o nombre de bucket no configurado.")
        return
    try:
        bucket = storage_client.bucket(CLOUD_STORAGE_BUCKET)
        blob = bucket.blob(filename)
        if blob.exists():
            blob.delete()
            print(f"INFO GCS Delete: Archivo {filename} eliminado con éxito de GCS.")
        else:
            print(f"INFO GCS Delete: Archivo {filename} no encontrado en GCS. No se necesita eliminar.")
    except Exception as e:
        print(f"ERROR GCS Delete: Error al eliminar {filename} de GCS: {e}")

# -------------------------------------------------------------
# FIN DE LA SECCIÓN DE CONFIGURACIÓN DE GOOGLE CLOUD STORAGE
# -------------------------------------------------------------

# --- INDEXNOW (Bing, Yandex, Seznam, Naver...) ---
# Avisa al instante a los buscadores de las URLs nuevas, cambiadas o borradas.
# ChatGPT busca sobre todo en el índice de Bing, así que acelera que los anuncios
# nuevos aparezcan en sus respuestas. La clave es pública por diseño (se sirve en /<clave>.txt).
import threading
INDEXNOW_KEY = os.environ.get('INDEXNOW_KEY', '675cbe23b6c2433b92901b603066e6e5')
INDEXNOW_ENDPOINT = 'https://api.indexnow.org/indexnow'

def _enviar_indexnow(urls):
    try:
        host = SITE_URL.split('://', 1)[-1].split('/', 1)[0]
        requests.post(INDEXNOW_ENDPOINT, json={
            'host': host,
            'key': INDEXNOW_KEY,
            'keyLocation': f'{SITE_URL}/{INDEXNOW_KEY}.txt',
            'urlList': urls,
        }, timeout=10)
    except Exception as e:
        print(f'IndexNow: no se pudo avisar ({e})')

def avisar_indexnow(*rutas):
    """Envía las rutas (p. ej. '/negocio/12') a IndexNow en segundo plano. Nunca rompe la petición."""
    if not INDEXNOW_KEY or not SITE_URL.startswith('https://www.pymemarket.es'):
        return  # solo desde producción
    urls = [SITE_URL + r for r in dict.fromkeys(rutas) if r]
    if urls:
        threading.Thread(target=_enviar_indexnow, args=(urls,), daemon=True).start()

@app.route(f'/<string:clave>.txt')
def indexnow_key_file(clave):
    if clave != INDEXNOW_KEY:
        return Response('Not found', status=404, mimetype='text/plain')
    return Response(INDEXNOW_KEY, mimetype='text/plain')

@app.route('/robots.txt')
def robots_txt():
    # Asegúrate de que tu robots.txt esté en la carpeta 'static'
    return send_from_directory(app.static_folder, 'robots.txt')

# Configuración de la base de datos PostgreSQL
DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db_connection():
    if not DATABASE_URL:
        # Asegúrate de que este error se propague y sea visible en los logs de Render
        raise ValueError("DATABASE_URL environment variable is not set.")
    try:
        conn = psycopg2.connect(
            DATABASE_URL,
            cursor_factory=psycopg2.extras.DictCursor
        )
        return conn
    except Exception as e:
        print(f"ERROR DB: Error al conectar a la base de datos: {e}")
        raise # Re-lanzar la excepción para que el Flask la maneje


# ---------------------------------------------------------------
# LECTURAS PÚBLICAS CON CACHÉ (anuncios activos, blog, escaparate). Ver cache_bd.py.
# Una sola conexión carga todo lo que muestran las páginas públicas; las páginas se
# sirven desde memoria y la base de datos puede dormirse. Tras cualquier cambio hecho
# desde la web (publicar, editar, panel) la copia se invalida en after_request.
# ---------------------------------------------------------------
# Campos que nunca salen en las páginas públicas: no se guardan en la caché ni en el respaldo
CAMPOS_PRIVADOS_EMPRESA = ('email_contacto', 'telefono', 'token_edicion')
RESPALDO_GCS = 'respaldo-web/datos-publicos.json'


def _cargar_datos_publicos():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM empresas WHERE active = TRUE ORDER BY fecha_publicacion DESC")
            empresas = [{k: v for k, v in fila.items() if k not in CAMPOS_PRIVADOS_EMPRESA} for fila in cur.fetchall()]
            # Anuncios retirados: solo id y provincia, para redirigir su antigua ficha sin consultar la BD
            cur.execute("SELECT id, ubicacion FROM empresas WHERE active = FALSE")
            retiradas = {str(fila['id']): fila['ubicacion'] for fila in cur.fetchall()}
            # Publicados y programados: los programados se filtran por hora en cada petición,
            # así salen a su hora sin tener que volver a consultar la base de datos.
            cur.execute("SELECT * FROM blog_posts WHERE is_published = TRUE ORDER BY COALESCE(publish_at, created_at) DESC")
            blog = [dict(fila) for fila in cur.fetchall()]
            escaparate_id = None
            cur.execute("SELECT to_regclass('ajustes') IS NOT NULL AS existe")
            if cur.fetchone()['existe']:
                cur.execute("SELECT valor FROM ajustes WHERE clave = 'escaparate_id'")
                fila = cur.fetchone()
                escaparate_id = int(fila['valor']) if fila and fila['valor'] else None
        return {'empresas': empresas, 'retiradas': retiradas, 'blog': blog, 'escaparate_id': escaparate_id}
    finally:
        conn.close()


def datos_publicos():
    """Datos públicos desde la caché (si la BD no responde, la última copia buena)."""
    return cache_bd.obtener('publicos', _cargar_datos_publicos)


def empresas_activas():
    """Anuncios activos, del más reciente al más antiguo (copias: se pueden modificar)."""
    return [dict(e) for e in datos_publicos()['empresas']]


def _post_visible(post, ahora=None):
    publish_at = post.get('publish_at')
    if not publish_at:
        return True
    return publish_at <= (ahora or datetime.now(publish_at.tzinfo))


def blog_visibles():
    """Artículos publicados cuya hora de publicación ya ha llegado (equivale a BLOG_VISIBLE_SQL)."""
    return [dict(p) for p in datos_publicos()['blog'] if _post_visible(p)]

# Función de utilidad para enviar correos (CORREGIDA PARA USAR LA API DE MAILGUN)
def send_email(to_email, subject, body, bcc=None, adjuntos=None):
    """
    Envía un correo electrónico utilizando la API de Mailgun.
    Requiere las variables de entorno MAILGUN_API_KEY y MAILGUN_DOMAIN.
    Devuelve True o False. Ver enviar_correo para copia oculta, adjuntos y el identificador del envío.
    """
    return enviar_correo(to_email, subject, body, bcc=bcc, adjuntos=adjuntos)[0]


def enviar_correo(to_email, subject, body, bcc=None, adjuntos=None):
    """Como send_email, pero devuelve (enviado, id_de_mailgun). adjuntos = [(nombre, bytes, tipo_mime)]."""
    # 1. Configuración de Mailgun
    MAILGUN_API_KEY = os.environ.get('MAILGUN_API_KEY')
    MAILGUN_DOMAIN = os.environ.get('MAILGUN_DOMAIN')
    # Usa tu email de remitente autorizado en Mailgun (puedes usar el EMAIL_DESTINO si está autorizado)
    SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'info@pymemarket.es') 
    
    # 2. Validación de credenciales
    if not MAILGUN_API_KEY or not MAILGUN_DOMAIN:
        print("ERROR: La configuración de Mailgun no está completa.")
        return False, None

    # 3. Datos para la solicitud POST
    request_url = f'https://api.eu.mailgun.net/v3/{MAILGUN_DOMAIN}/messages'
    sender = f"Pyme Market <{SENDER_EMAIL}>"
    
    data = {
        "from": sender,
        "to": to_email,
        "subject": subject,
        "html": body 
    }
    if bcc:
        data["bcc"] = bcc
    files = [("attachment", (nombre, contenido, tipo)) for nombre, contenido, tipo in (adjuntos or [])]

    try:
        # 4. Realizar la llamada a la API (utiliza HTTPS, puerto 443, que Render permite)
        response = requests.post(
            request_url,
            auth=("api", MAILGUN_API_KEY),
            data=data,
            files=files or None
        )

        # 5. Comprobar la respuesta (200 OK es éxito)
        if response.status_code == 200:
            print(f"Correo enviado exitosamente a {to_email} vía Mailgun.")
            try:
                id_envio = response.json().get('id')
            except ValueError:
                id_envio = None
            return True, id_envio
        else:
            print(f"Error al enviar correo vía Mailgun. Código: {response.status_code}. Respuesta: {response.text}")
            return False, None

    except requests.exceptions.RequestException as e:
        print(f"ERROR Email: Error de conexión al API de Mailgun: {e}")
        return False, None


# ---------------------------------------------------------------
# SOLICITUDES DE CONTACTO (valoración, contacto, interés en anuncio)
# ---------------------------------------------------------------
from markupsafe import escape
import antispam

def guardar_solicitud(tipo, nombre, email, telefono=None, mensaje=None, empresa_id=None):
    """Guarda la solicitud en la BD para que ningún lead se pierda aunque falle el email."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS solicitudes (
                    id SERIAL PRIMARY KEY,
                    tipo VARCHAR(50) NOT NULL,
                    nombre TEXT,
                    email TEXT,
                    telefono TEXT,
                    mensaje TEXT,
                    empresa_id INTEGER,
                    fecha TIMESTAMP DEFAULT NOW()
                )
            """)
            cur.execute(
                "INSERT INTO solicitudes (tipo, nombre, email, telefono, mensaje, empresa_id) VALUES (%s, %s, %s, %s, %s, %s)",
                (tipo, nombre, email, telefono, mensaje, empresa_id)
            )
        conn.commit()
        return True
    except Exception as e:
        print(f"ERROR Solicitud: no se pudo guardar la solicitud '{tipo}': {e}")
        return False
    finally:
        if conn:
            conn.close()


def cuerpo_email_solicitud(titulo, campos, enlace=None):
    """Construye un email HTML escapando los datos introducidos por el usuario.
    enlace: tupla opcional (url, texto) que se muestra como botón clicable bajo el título."""
    filas = "".join(
        f"<p><strong>{escape(etiqueta)}:</strong><br>{escape(valor or 'No indicado')}</p>".replace("\n", "<br>")
        for etiqueta, valor in campos
    )
    boton = ""
    if enlace:
        url, texto = enlace
        boton = (f'<p><a href="{escape(url)}" style="display:inline-block;padding:10px 18px;background:#198754;'
                 f'color:#ffffff;text-decoration:none;border-radius:6px;font-weight:bold">{escape(texto)}</a></p>'
                 f'<p style="font-size:12px;color:#666">{escape(url)}</p>')
    return f"<h2>{escape(titulo)}</h2>{boton}{filas}"


def filtro_antispam(nombre, email, mensaje=''):
    """Aplica el filtro antispam (antispam.py) al formulario recibido ANTES de tocar la base de datos.
    Devuelve (bloquear, posible_spam): si bloquear es True no se guarda ni se envía nada, para que el
    spam no encienda Neon; posible_spam es la lista de motivos cuando el mensaje es dudoso (llega igual,
    marcado) o None."""
    ip = (request.headers.get('X-Forwarded-For') or request.remote_addr or '').split(',')[0].strip()
    veredicto, motivos = antispam.evaluar(app.secret_key, request.form, nombre, email, mensaje, ip=ip or None)
    if veredicto != 'ok':
        print(f"ANTISPAM {veredicto} en {request.path}: {'; '.join(motivos)}")
    return veredicto == 'spam', (motivos if veredicto == 'dudoso' else None)


app.jinja_env.globals['antispam_campos'] = lambda: antispam.campos_html(
    app.secret_key, request.form if request.method == 'POST' else None)


def procesar_solicitud(tipo, titulo, nombre, email, telefono=None, mensaje=None, empresa_id=None, destinatario=None, campos_extra=None, enlace=None, posible_spam=None):
    """Guarda la solicitud y la envía por email. Devuelve True si al menos una de las dos cosas funcionó."""
    guardada = guardar_solicitud(tipo, nombre, email, telefono, mensaje, empresa_id)
    destinatario = destinatario or os.environ.get('EMAIL_DESTINO')
    campos = list(campos_extra or []) + [("Nombre", nombre), ("Email", email), ("Teléfono", telefono)]
    if posible_spam:
        titulo = f"[Posible spam] {titulo}"
        campos.insert(0, ("Posible spam (revísalo antes de responder)", "; ".join(posible_spam)))
    if mensaje:
        campos.append(("Mensaje", mensaje))
    enviada = False
    if destinatario:
        enviada = send_email(destinatario, f"[Pyme Market] {titulo}", cuerpo_email_solicitud(titulo, campos, enlace))
    else:
        print("ERROR Solicitud: EMAIL_DESTINO no está configurado.")
    return guardada or enviada

# Constantes para la aplicación
PROVINCIAS_ESPANA = [
    "A Coruña", "Álava", "Albacete", "Alicante", "Almería", "Asturias", "Ávila",
    "Badajoz", "Barcelona", "Burgos", "Cáceres", "Cádiz", "Cantabria", "Castellón",
    "Ciudad Real", "Córdoba", "Cuenca", "Girona", "Granada", "Guadalajara",
    "Gipuzkoa", "Huelva", "Huesca", "Illes Balears", "Jaén", "León", "Lleida",
    "Lugo", "Madrid", "Málaga", "Murcia", "Navarra", "Ourense", "Palencia",
    "Las Palmas", "Pontevedra", "La Rioja", "Salamanca", "Santa Cruz de Tenerife",
    "Segovia", "Sevilla", "Soria", "Tarragona", "Teruel", "Toledo", "Valencia",
    "Valladolid", "Bizkaia", "Zamora", "Zaragoza", "Ceuta", "Melilla"
]

ACTIVIDADES_Y_SECTORES = {
    "Tecnología y Software": ["Desarrollo de Software", "Consultoría IT", "E-commerce", "Ciberseguridad", "SaaS"],
    "Servicios Profesionales": ["Asesoría y Consultoría", "Marketing Digital", "Diseño Gráfico", "Recursos Humanos", "Servicios Legales"],
    "Servicios a Empresas": ["Limpieza", "Seguridad y Vigilancia", "Conserjería y Servicios Auxiliares", "Mantenimiento y Multiservicios", "Otros servicios a empresas"],
    "Hostelería y Restauración": ["Restaurantes", "Bares y Cafeterías", "Hoteles y Alojamientos", "Catering"],
    "Comercio al por Menor": ["Tiendas de Ropa", "Supermercados", "Electrónica", "Librerías", "Joyerías"],
    "Salud y Bienestar": ["Clínicas", "Fisioterapia y Masaje", "Gimnasios", "Centros de Estética", "Farmacias y Parafarmacias"],
    "Educación y Formación": ["Academias", "Formación Online", "Guarderías", "Centros de Idiomas"],
    "Industria y Fabricación": ["Metalurgia", "Textil", "Alimentaria", "Maquinaria", "Química"],
    "Construcción e Inmobiliaria": ["Promotoras", "Constructoras", "Agencias Inmobiliarias", "Reformas"],
    "Automoción": ["Talleres Mecánicos", "Concesionarios", "Venta de Recambios", "Autoescuelas"],
    "Transporte y Logística": ["Transporte de Mercancías", "Mensajería", "Logística de Almacenamiento"],
    "Agricultura y Ganadería": ["Explotaciones Agrícolas", "Explotaciones Ganaderas", "Agroindustria"],
    "Energía y Medio Ambiente": ["Energías Renovables", "Gestión de Residuos", "Eficiencia Energética"],
    "Turismo y Ocio": ["Agencias de Viajes", "Parques Temáticos", "Actividades de Aventura", "Ocio Nocturno"],
    "Belleza y Cuidado Personal": ["Peluquerías", "Salones de Belleza", "Barberías", "Spas"],
    "Deportes": ["Tiendas de Deportes", "Clubes Deportivos", "Instalaciones Deportivas"],
    "Alimentación y Bebidas": ["Panaderías y Pastelerías", "Fruterías", "Carnicerías", "Pescaderías", "Bodegas"],
    "Franquicias": ["Cualquier sector operado bajo modelo de franquicia"],
    "Otros": ["Otros sectores no especificados arriba"]
}

# Configuración para subida de imágenes
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB

SCHEMA_NAME_MAX = 150  # Google (fichas de comerciantes) no acepta "name" de más de 150 caracteres


def recortar_texto(texto, limite):
    """Recorta en el último espacio antes del límite, sin dejar puntuación colgando."""
    texto = ' '.join((texto or '').split())
    if len(texto) <= limite:
        return texto
    corte = texto[:limite + 1].rsplit(' ', 1)[0] if ' ' in texto[:limite + 1] else texto[:limite]
    return corte[:limite].rstrip(' ,.;:-–—(/')


def nombre_producto_schema(tipo_negocio, ubicacion):
    """'name' del Product: '<tipo> en venta en <ubicación>', como mucho SCHEMA_NAME_MAX caracteres.
    Si el tipo de negocio es muy largo, se recorta el tipo y se mantiene ' en venta en <ubicación>'.
    Solo afecta a los datos estructurados; el título visible del anuncio no cambia."""
    tipo = ' '.join((tipo_negocio or '').split()) or 'Negocio'
    lugar = ' '.join((ubicacion or '').split()) or 'España'
    sufijo = f" en venta en {lugar}"
    if len(tipo) + len(sufijo) <= SCHEMA_NAME_MAX:
        return tipo + sufijo
    disponible = SCHEMA_NAME_MAX - len(sufijo)
    if disponible >= 30:
        return recortar_texto(tipo, disponible) + sufijo
    return recortar_texto(tipo + sufijo, SCHEMA_NAME_MAX)


TITULO_SEO_MAX = 70  # longitud máxima del <title> de las fichas (Google corta hacia los 60-70)
PALABRAS_COLGANTES = {'y', 'e', 'o', 'u', 'de', 'del', 'en', 'con', 'para', 'por', 'a', 'al', 'el', 'la', 'los', 'las', 'un', 'una', 'que'}


@app.template_filter('lugar')
def nombre_lugar(ubicacion):
    """Ubicación con mayúsculas: respeta la que ya viene bien escrita ("Santa Cruz de Tenerife")
    y solo capitaliza si viene toda en minúsculas ("barcelona" -> "Barcelona")."""
    lugar = ' '.join((ubicacion or '').split())
    if not lugar:
        return 'España'
    return lugar.title() if lugar == lugar.lower() else lugar


def titulo_seo_anuncio(tipo_negocio, ubicacion):
    """<title> de la ficha: '<tipo> en venta en <Ubicación> | Pymemarket', como mucho TITULO_SEO_MAX caracteres.
    Si el tipo de negocio es largo se recorta por palabras (sin dejar 'y', 'de', 'con'... al final).
    El H1 y el texto visible del anuncio no cambian."""
    tipo = ' '.join((tipo_negocio or '').split()) or 'Negocio'
    lugar = nombre_lugar(ubicacion)
    sufijo = f" en venta en {lugar} | Pymemarket"
    if len(tipo) + len(sufijo) <= TITULO_SEO_MAX:
        return tipo + sufijo
    disponible = TITULO_SEO_MAX - len(sufijo)
    if disponible < 20:
        sufijo = " en venta | Pymemarket"
        disponible = TITULO_SEO_MAX - len(sufijo)
    palabras = recortar_texto(tipo, disponible).split()
    while len(palabras) > 1 and palabras[-1].lower().strip(',.;:-–—(/') in PALABRAS_COLGANTES | {''}:
        palabras.pop()
    return ' '.join(palabras).rstrip(' ,.;:-–—(/') + sufijo


app.jinja_env.globals['titulo_seo_anuncio'] = titulo_seo_anuncio


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Filtro personalizado para formato de moneda (euros)

@app.template_filter('euro_format')
def euro_format(value):
    if value is None:
        return "N/A"

    try:
        # Convertir a Decimal si aún no lo es, para manejar flotantes y enteros de forma consistente
        if not isinstance(value, Decimal):
            # Usamos str(value) para la conversión a Decimal para evitar problemas de precisión con floats
            value = Decimal(str(value))

        # Determinar si el número es un entero para formatearlo sin decimales
        is_integer_value = (value == value.to_integral_value())

        # Formatear el número manualmente para asegurar el formato europeo
        # Primero, obtenemos la parte entera y la parte decimal
        if is_integer_value:
            integer_part_str = str(int(value.to_integral_value()))
            decimal_part_str = ""
        else:
            # Redondear a dos decimales de forma explícita para evitar muchos decimales
            value = value.quantize(Decimal('0.01'))
            s = str(value)
            if '.' in s:
                parts = s.split('.')
                integer_part_str = parts[0]
                decimal_part_str = parts[1]
            else: # Debería ser ya Decimal con .00 si no había parte decimal explícita
                integer_part_str = s
                decimal_part_str = "00"

        # Añadir separadores de miles (puntos) a la parte entera
        formatted_integer_part = []
        n_digits = len(integer_part_str)
        for i, digit in enumerate(integer_part_str):
            formatted_integer_part.append(digit)
            # Añadir punto cada 3 dígitos desde la derecha, sin añadirlo al principio
            if (n_digits - (i + 1)) % 3 == 0 and (n_digits - (i + 1)) != 0:
                formatted_integer_part.append('.')
        
        formatted_integer_part_str = "".join(formatted_integer_part)

        # Unir las partes con coma decimal si hay decimales, y añadir el símbolo de euro
        if is_integer_value:
            return f"{formatted_integer_part_str} €"
        else:
            return f"{formatted_integer_part_str},{decimal_part_str} €"

    except (ValueError, TypeError, AttributeError, InvalidOperation) as e:
        # Esto capturará errores de conversión o de operación con Decimal
        print(f"ERROR EuroFormat: Error en euro_format para valor '{value}' (Tipo: {type(value)}): {e}") # Mantener temporalmente para depuración
        return "N/A"
    except Exception as e:
        print(f"ERROR EuroFormat: Error inesperado en euro_format para valor '{value}' (Tipo: {type(value)}): {e}") # Otro tipo de error
        return "N/A"


# TOKEN DE ADMINISTRADOR
ADMIN_TOKEN = os.environ.get('ADMIN_TOKEN')

# Decorador para proteger las rutas de administración
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        admin_token = request.args.get('admin_token')
        if admin_token != ADMIN_TOKEN:
            flash('Acceso no autorizado.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Rutas de la aplicación
# ---------------------------------------------------------------
# PÁGINAS DE LISTADO SEO (por provincia y por actividad)
# ---------------------------------------------------------------
def provincia_por_slug(slug):
    for p in PROVINCIAS_ESPANA:
        if slugify(p) == slug:
            return p
    return None


def actividad_por_slug(slug):
    for a in ACTIVIDADES_Y_SECTORES:
        if slugify(a) == slug:
            return a
    return None


def contar_empresas_por(campo):
    """Devuelve [(nombre_canonico, slug, total)] de provincias o actividades con anuncios activos."""
    canonicos = PROVINCIAS_ESPANA if campo == 'ubicacion' else list(ACTIVIDADES_Y_SECTORES.keys())
    por_slug = {slugify(c): c for c in canonicos}
    try:
        totales = {}
        for e in datos_publicos()['empresas']:
            slug = slugify(e.get(campo) or '')
            if slug in por_slug:
                totales[slug] = totales.get(slug, 0) + 1
        return sorted(((por_slug[sl], sl, n) for sl, n in totales.items()), key=lambda x: -x[2])
    except Exception as e:
        print(f"ERROR Listado: no se pudieron contar empresas por {campo}: {e}")
        return []


# Parámetros del buscador de la portada: con ellos la página es un listado filtrado (noindex)
PARAMETROS_FILTRO = ('actividad', 'sector', 'provincia', 'min_facturacion_slider', 'max_facturacion_slider', 'max_precio')
# Sectores cajón de sastre: sin búsqueda propia, no se indexan ni van al sitemap
SECTORES_NOINDEX = {'otros'}


def titulo_provincia(provincia):
    """Incluye «empresas» (búsquedas «venta de empresas <ciudad>» en Search Console) si cabe en 70 caracteres."""
    titulo = f"Traspasos en {provincia}: negocios y empresas en venta | Pymemarket"
    return titulo if len(titulo) <= TITULO_SEO_MAX else f"Traspasos en {provincia}: negocios en venta | Pymemarket"


def titulo_sector(actividad):
    titulo = f"Negocios de {actividad.lower()} en venta y traspaso | Pymemarket"
    return titulo if len(titulo) <= TITULO_SEO_MAX else f"Negocios de {actividad.lower()} en venta | Pymemarket"


@app.route('/negocios-en-venta/<slug>')
def listado_provincia(slug):
    provincia = provincia_por_slug(slug)
    if not provincia:
        return render_template('404.html'), 404
    seo = {
        'title': titulo_provincia(provincia),
        'description': f"Traspasos, negocios y empresas en venta en {provincia}, con el precio y la facturación de cada anuncio para que compares.",
        'h1': f"Traspasos y negocios en venta en {provincia}",
        'intro': f"<strong>Traspasos de negocios en {provincia}</strong> y negocios en venta. ¿Tienes un negocio en {provincia}? Publica tu traspaso gratis o calcula cuánto vale.",
        'breadcrumb': provincia,
        'bloque': TEXTOS_PROVINCIA.get(slug),
        'lugar': f'en {provincia}',
    }
    return index(seo=seo, slug_provincia=slug)


@app.route('/negocios-en-venta/sector/<slug>')
def listado_actividad(slug):
    actividad = actividad_por_slug(slug)
    if not actividad:
        return render_template('404.html'), 404
    seo = {
        'title': titulo_sector(actividad),
        'description': f"Negocios de {actividad.lower()} en venta y traspaso en toda España, con el precio y la facturación de cada anuncio.",
        'h1': f"Negocios de {actividad} en venta",
        'intro': f"Negocios y traspasos del sector <strong>{actividad}</strong> en toda España. ¿Quieres vender un negocio de {actividad.lower()}? Publica tu anuncio gratis o calcula cuánto vale.",
        'breadcrumb': actividad,
        'bloque': TEXTOS_SECTOR.get(slug),
        'lugar': f'de {actividad.lower()}',
    }
    return index(seo=seo, slug_actividad=slug)


def contar_traspasos_por_actividad():
    """Devuelve [(nombre, slug, total)] de las páginas /traspasos/<slug> con anuncios activos."""
    try:
        por_sector = {}
        for e in datos_publicos()['empresas']:
            sl = slugify(e.get('sector') or '')
            por_sector[sl] = por_sector.get(sl, 0) + 1
        resultado = []
        for slug, datos in TRASPASOS_ACTIVIDAD.items():
            total = sum(por_sector.get(slugify(s), 0) for s in datos['sectores'])
            if total:
                resultado.append((datos['nombre'], slug, total))
        return sorted(resultado, key=lambda x: -x[2])
    except Exception as e:
        print(f"ERROR Listado: no se pudieron contar traspasos por actividad: {e}")
        return []


@app.route('/traspaso-de-negocios')
def guia_traspaso():
    """Guía del traspaso con plantilla propia (no repite la portada): la guía va arriba,
    con accesos a los traspasos por actividad y los últimos anuncios al final."""
    empresas, total = [], 0
    try:
        activas = empresas_activas()
        total, empresas = len(activas), activas[:6]
    except Exception as e:
        print(f"ERROR Guía traspaso: no se pudieron leer los anuncios: {e}")
    return render_template('traspaso.html', seo=GUIA_SEO, empresas=empresas, total=total,
                           guia_titulo=GUIA_TITULO, guia_texto=GUIA_TEXTO,
                           enlaces_traspasos=contar_traspasos_por_actividad())


@app.route('/comprar-empresa-o-negocio')
def comprar():
    """Landing del comprador, con plantilla propia (no repite la portada): formulario «qué buscas»
    arriba, últimos anuncios, accesos por provincia y sector, guía de compra y preguntas frecuentes."""
    empresas, total = [], 0
    try:
        activas = empresas_activas()
        total, empresas = len(activas), activas[:6]
    except Exception as e:
        print(f"ERROR Comprar: no se pudieron leer los anuncios: {e}")
    provincias = contar_empresas_por('ubicacion')
    sectores = [x for x in contar_empresas_por('actividad') if x[1] not in SECTORES_NOINDEX]
    return render_template('comprar.html', seo=COMPRAR_SEO, empresas=empresas, total=total,
                           enlaces_provincias=provincias, enlaces_actividades=sectores,
                           guia_titulo=COMPRAR_TITULO, guia_texto=COMPRAR_TEXTO, faq=COMPRAR_FAQ,
                           ac_url=AC_COMPRAVENTA, provincias=PROVINCIAS_ESPANA)


@app.route('/traspasos/<slug>')
def listado_traspaso(slug):
    datos = TRASPASOS_ACTIVIDAD.get(slug)
    if not datos:
        return render_template('404.html'), 404
    seo = {
        'title': datos['title'],
        'description': datos['description'],
        'h1': datos['h1'],
        'intro': datos['intro'],
        'breadcrumb': datos['nombre'],
        'breadcrumb_padre': {'nombre': 'Traspaso de negocios', 'url': url_for('guia_traspaso')},
        'bloque': {'titulo': datos['titulo'], 'texto': datos['texto']},
        'lugar': datos['lugar'],
    }
    return index(seo=seo, sectores_traspaso=datos['sectores'])


def _numero(valor, sin_filtro=None):
    """Convierte un parámetro del buscador en número; None si está vacío, es el valor «sin filtro» o no es válido."""
    if not valor or valor == sin_filtro:
        return None
    try:
        return float(valor)
    except ValueError:
        return None


def filtrar_empresas(empresas, args):
    """Filtros del buscador de la portada, aplicados en memoria (antes eran un WHERE en SQL).
    Como en SQL, un anuncio sin el dato (NULL) no pasa un filtro sobre ese dato."""
    actividad = args.get('actividad')
    sector = args.get('sector')
    provincia = args.get('provincia')
    min_fact = _numero(args.get('min_facturacion_slider'), '0')
    max_fact = _numero(args.get('max_facturacion_slider'), '10000000')
    max_precio = _numero(args.get('max_precio'))

    def pasa(e):
        if actividad and actividad != 'Todas las actividades' and e.get('actividad') != actividad:
            return False
        if sector and sector != 'Todos los sectores' and e.get('sector') != sector:
            return False
        if provincia and provincia != 'Todas' and e.get('ubicacion') != provincia:
            return False
        if min_fact is not None and (e.get('facturacion') is None or e['facturacion'] < min_fact):
            return False
        if max_fact is not None and (e.get('facturacion') is None or e['facturacion'] > max_fact):
            return False
        if max_precio is not None and (e.get('precio_venta') is None or e['precio_venta'] > max_precio):
            return False
        return True

    return [e for e in empresas if pasa(e)]


@app.route('/')
def index(seo=None, slug_provincia=None, slug_actividad=None, sectores_traspaso=None, limite=None):
    empresas = filtrar_empresas(empresas_activas(), request.args)

    # Páginas SEO: filtrar por slug para tolerar mayúsculas/tildes en los datos
    if slug_provincia:
        empresas = [e for e in empresas if slugify(e['ubicacion'] or '') == slug_provincia]
    if slug_actividad:
        empresas = [e for e in empresas if slugify(e['actividad'] or '') == slug_actividad]
    if sectores_traspaso:
        slugs_sector = {slugify(x) for x in sectores_traspaso}
        empresas = [e for e in empresas if slugify(e['sector'] or '') in slugs_sector]
    if seo is not None:
        seo['total'] = len(empresas)
    if limite:
        empresas = empresas[:limite]

    # Las URLs con filtros (?actividad=...) no deben indexarse; las páginas SEO sí, si tienen anuncios.
    # Los parámetros de seguimiento (gclid, utm_*...) no cuentan: el canonical ya apunta a la URL limpia.
    con_filtros = any(request.args.get(k) for k in PARAMETROS_FILTRO)
    noindex = con_filtros or (seo is not None and not empresas) or slug_actividad in SECTORES_NOINDEX

    # Escaparate: el anuncio destacado si está entre los que se listan; si no, el último publicado
    escaparate = None
    if empresas:
        destacado_id = leer_escaparate_id()
        escaparate = next((e for e in empresas if e['id'] == destacado_id), empresas[0])

    actividades_list = list(ACTIVIDADES_Y_SECTORES.keys())
    return render_template('index.html', empresas=empresas, escaparate=escaparate, actividades=actividades_list, sectores=[],
                           actividades_dict=ACTIVIDADES_Y_SECTORES, provincias=PROVINCIAS_ESPANA,
                           seo=seo, noindex=noindex,
                           enlaces_provincias=contar_empresas_por('ubicacion'),
                           enlaces_actividades=contar_empresas_por('actividad'),
                           enlaces_traspasos=contar_traspasos_por_actividad())

# ---------------------------------------------------------------
# ACEPTACIÓN DE LAS CONDICIONES AL PUBLICAR
# Cada anuncio nuevo guarda qué texto de las condiciones aceptó el anunciante, cuándo y desde dónde.
# Es la prueba del contrato (comisión incluida). Los anuncios anteriores no se tocan.
# ---------------------------------------------------------------
import hashlib
from html.parser import HTMLParser

# Texto que se muestra junto a la casilla de /publicar (se guarda tal cual en cada aceptación).
TEXTO_CASILLA_CONDICIONES = ('Acepto las Condiciones de uso y contratación. Publicar es gratis. Solo si vendes a un '
                             'comprador que te presentemos se aplica una comisión del 3 % del precio final de venta, '
                             'con un mínimo de 3.000 € (más IVA).')
# Buzón que recibe en copia oculta cada correo de confirmación (Brian lo archiva con una regla por el asunto).
BUZON_COPIA_ACEPTACIONES = os.environ.get('BUZON_COPIA_ACEPTACIONES', 'info@pymemarket.es')
ASUNTO_CONFIRMACION = 'Tu anuncio en Pymemarket está publicado: {nombre}'


class _CondicionesATexto(HTMLParser):
    """Convierte el HTML de las condiciones en bloques (tipo, texto). Omite el índice (<nav>)."""
    BLOQUES = {'h1', 'h2', 'h3', 'h4', 'h5', 'p', 'li'}

    def __init__(self):
        super().__init__()
        self.bloques, self._actual, self._tipo, self._en_nav = [], [], None, 0

    def _cerrar(self):
        texto = ' '.join(''.join(self._actual).split())
        if texto and self._tipo:
            self.bloques.append((self._tipo, texto))
        self._actual, self._tipo = [], None

    def handle_starttag(self, tag, attrs):
        if tag == 'nav':
            self._en_nav += 1
        elif tag in self.BLOQUES and not self._en_nav:
            self._cerrar()
            self._tipo = tag

    def handle_endtag(self, tag):
        if tag == 'nav':
            self._en_nav = max(0, self._en_nav - 1)
        elif tag in self.BLOQUES and not self._en_nav:
            self._cerrar()

    def handle_data(self, data):
        if not self._en_nav and self._tipo:
            self._actual.append(data)


def condiciones_bloques():
    """Las condiciones vigentes (templates/_condiciones.html) como lista de (tipo, texto)."""
    parser = _CondicionesATexto()
    parser.feed(render_template('_condiciones.html'))
    parser.close()
    return parser.bloques


def condiciones_texto():
    """Texto plano de las condiciones vigentes y su huella SHA-256."""
    lineas = []
    for tipo, texto in condiciones_bloques():
        if tipo.startswith('h'):
            lineas += ['', texto.upper() if tipo in ('h1', 'h2') else texto]
        else:
            lineas.append(('- ' if tipo == 'li' else '') + texto)
    texto = '\n'.join(lineas).strip() + '\n'
    return texto, hashlib.sha256(texto.encode('utf-8')).hexdigest()


def _latin1(texto):
    """Las fuentes estándar del PDF solo cubren latin-1: se sustituyen los pocos signos que faltan."""
    for a, b in (('“', '"'), ('”', '"'), ('‘', "'"), ('’', "'"), ('–', '-'), ('—', '-'), ('…', '...'), ('€', 'EUR')):
        texto = texto.replace(a, b)
    return texto.encode('latin-1', 'replace').decode('latin-1')


def condiciones_pdf_bytes():
    """PDF ligero (solo texto) con las condiciones vigentes."""
    from fpdf import FPDF
    pdf = FPDF(format='A4')
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, margin=18)
    pdf.set_title('Condiciones de uso y contratación de Pymemarket')
    pdf.set_author('AC Partners Corporate, S.L.')
    pdf.add_page()
    tamanos = {'h1': 15, 'h2': 12.5, 'h3': 11, 'h4': 10.5, 'h5': 10}
    for tipo, texto in condiciones_bloques():
        texto = _latin1(texto)
        if tipo in tamanos:
            pdf.ln(3)
            pdf.set_font('Helvetica', 'B', tamanos[tipo])
            pdf.multi_cell(0, 6, texto, new_x='LMARGIN', new_y='NEXT')
            pdf.ln(1)
        else:
            pdf.set_font('Helvetica', '', 9.5)
            pdf.multi_cell(0, 4.8, ('- ' if tipo == 'li' else '') + texto, new_x='LMARGIN', new_y='NEXT')
            pdf.ln(1.2)
    return bytes(pdf.output())


def datos_aceptacion():
    """Datos de la aceptación que se está produciendo en esta petición."""
    texto, huella = condiciones_texto()
    ip = (request.headers.get('X-Forwarded-For') or request.remote_addr or '').split(',')[0].strip()
    return {
        'fecha': datetime.now(ZoneInfo('Europe/Madrid')),
        'ip': ip or None,
        'navegador': (request.headers.get('User-Agent') or '')[:500] or None,
        'texto_casilla': TEXTO_CASILLA_CONDICIONES,
        'condiciones_texto': texto,
        'condiciones_hash': huella,
    }


def asegurar_tablas_aceptaciones(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS condiciones_textos (
            hash TEXT PRIMARY KEY,
            texto TEXT NOT NULL,
            primera_aceptacion TIMESTAMPTZ DEFAULT NOW()
        )""")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS aceptaciones (
            id SERIAL PRIMARY KEY,
            empresa_id INTEGER NOT NULL,
            email TEXT,
            fecha TIMESTAMPTZ NOT NULL,
            ip TEXT,
            navegador TEXT,
            texto_casilla TEXT NOT NULL,
            condiciones_hash TEXT NOT NULL REFERENCES condiciones_textos(hash),
            correo_enviado_en TIMESTAMPTZ,
            correo_id TEXT
        )""")
    cur.execute("CREATE INDEX IF NOT EXISTS aceptaciones_empresa_idx ON aceptaciones (empresa_id)")


def registrar_aceptacion(cur, empresa_id, email, acept):
    """Guarda la aceptación en la misma transacción que el anuncio. Devuelve el id del registro."""
    asegurar_tablas_aceptaciones(cur)
    cur.execute("INSERT INTO condiciones_textos (hash, texto) VALUES (%s, %s) ON CONFLICT (hash) DO NOTHING",
                (acept['condiciones_hash'], acept['condiciones_texto']))
    cur.execute("""INSERT INTO aceptaciones (empresa_id, email, fecha, ip, navegador, texto_casilla, condiciones_hash)
                   VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (empresa_id, email, acept['fecha'], acept['ip'], acept['navegador'],
                 acept['texto_casilla'], acept['condiciones_hash']))
    return cur.fetchone()[0]


def cuerpo_confirmacion_publicacion(nombre, enlace_anuncio, enlace_edicion, acept):
    """Correo de confirmación al anunciante: anuncio publicado y condiciones aceptadas (art. 28 LSSI)."""
    e = lambda v: escape(str(v))
    fecha = acept['fecha']
    enlace_condiciones = url_for('nota_legal', _external=True)
    return f"""<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#222;max-width:640px">
<p>Hola:</p>
<p>Tu anuncio «{e(nombre)}» ya está publicado en Pymemarket: <a href="{e(enlace_anuncio)}">{e(enlace_anuncio)}</a></p>
<p><strong>Para editarlo o retirarlo</strong> usa este enlace. Guárdalo, porque es la única forma de acceder:<br>
<a href="{e(enlace_edicion)}">{e(enlace_edicion)}</a></p>
<p><strong>Confirmación de tu contratación</strong><br>
El {fecha.strftime('%d/%m/%Y')} a las {fecha.strftime('%H:%M')} aceptaste las Condiciones de uso y contratación de Pymemarket,
que te vinculan con AC Partners Corporate, S.L., titular de la plataforma. Puedes consultarlas aquí:
<a href="{e(enlace_condiciones)}">{e(enlace_condiciones)}</a>. Te adjuntamos también una copia en PDF.</p>
<p>En resumen:</p>
<ul>
<li>Publicar el anuncio es gratis.</li>
<li>Si vendes tu negocio a un comprador que te presentemos, pagarás una comisión del 3 % del precio final de venta,
con un mínimo de 3.000 € (más IVA). Esto vale también si la venta se cierra en los 12 meses siguientes a la presentación,
aunque hayas retirado el anuncio, o si vendes a una persona o empresa vinculada a ese comprador. En esos casos,
avísanos de la firma y del precio en los 5 días siguientes.</li>
<li>Cuando tengamos un comprador interesado, te lo presentaremos por correo electrónico.</li>
<li>Si vendes a alguien que no te hemos presentado, no pagas nada.</li>
</ul>
<p>Si no has publicado tú este anuncio, responde a este correo.</p>
<p>Gracias por confiar en Pymemarket.<br>AC Partners Corporate, S.L., titular de Pymemarket.</p>
</div>"""


def campos_aceptacion(acept):
    """Datos de la aceptación para los correos al administrador."""
    return [("Aceptación de condiciones", acept['fecha'].strftime('%d-%m-%Y %H:%M:%S %Z')),
            ("IP", acept['ip'] or '-'), ("Navegador", acept['navegador'] or '-'),
            ("Texto de la casilla", acept['texto_casilla']),
            ("Huella (SHA-256) de las condiciones aceptadas", acept['condiciones_hash'])]


CAMPOS_ANUNCIO_PENDIENTE = [
    ('nombre', 'Nombre del negocio'), ('email_contacto', 'Email del anunciante'), ('telefono', 'Teléfono del anunciante'),
    ('actividad', 'Actividad'), ('sector', 'Sector'), ('pais', 'País'), ('ubicacion', 'Provincia'),
    ('tipo_negocio', 'Tipo de negocio'), ('descripcion', 'Descripción'), ('facturacion', 'Facturación anual'),
    ('numero_empleados', 'Empleados'), ('local_propiedad', 'Local en propiedad'),
    ('resultado_antes_impuestos', 'Resultado antes de impuestos'), ('deuda', 'Deuda'), ('precio_venta', 'Precio de venta'),
]


def enviar_anuncio_pendiente(form, imagen_url, imagen_filename_gcs, acept=None):
    """Envía al administrador (EMAIL_DESTINO) un anuncio que no se pudo guardar porque la base de
    datos no respondía, con todos sus datos para darlo de alta después. Devuelve True si el email salió."""
    destinatario = os.environ.get('EMAIL_DESTINO')
    if not destinatario:
        print("ERROR Publicar: EMAIL_DESTINO no está configurado; el anuncio pendiente no se puede enviar.")
        return False
    campos = [(etiqueta, form.get(clave)) for clave, etiqueta in CAMPOS_ANUNCIO_PENDIENTE]
    campos += [("Imagen subida", imagen_url or 'Sin imagen'), ("Archivo de la imagen en Cloud Storage", imagen_filename_gcs or '-'),
               ("Recibido", datetime.now().strftime('%d-%m-%Y %H:%M'))]
    if acept:  # al darlo de alta hay que guardar también esta aceptación (texto en condiciones_textos)
        campos += campos_aceptacion(acept)
    titulo = f"Anuncio pendiente de publicar (la base de datos no respondía): {form.get('nombre') or 'sin nombre'}"
    cuerpo = cuerpo_email_solicitud(
        titulo + ". No está publicado ni guardado: hay que darlo de alta cuando la base de datos vuelva a funcionar "
        "y enviar al anunciante su enlace de edición.", campos)
    return send_email(destinatario, f"[Pyme Market] {titulo}", cuerpo)


# Ruta para publicar una nueva empresa
@app.route('/publicar', methods=['GET', 'POST'])
def publicar():
    actividades_list = list(ACTIVIDADES_Y_SECTORES.keys())
    provincias_list = PROVINCIAS_ESPANA
    actividades_dict = ACTIVIDADES_Y_SECTORES

    if request.method == 'POST':
        nombre = request.form.get('nombre')
        email_contacto = request.form.get('email_contacto')
        
        ##### MODIFICACIÓN: Recuperar el campo de teléfono del formulario #####
        telefono = request.form.get('telefono') 
        
        actividad = request.form.get('actividad')
        sector = request.form.get('sector')
        pais = request.form.get('pais')
        ubicacion = request.form.get('ubicacion')
        tipo_negocio = request.form.get('tipo_negocio')
        descripcion = request.form.get('descripcion')
        local_propiedad = request.form.get('local_propiedad')

        try:
            facturacion = float(request.form.get('facturacion')) if request.form.get('facturacion') else None
            numero_empleados = int(request.form.get('numero_empleados')) if request.form.get('numero_empleados') else None
            resultado_antes_impuestos = float(request.form.get('resultado_antes_impuestos')) if request.form.get('resultado_antes_impuestos') else None
            deuda = float(request.form.get('deuda')) if request.form.get('deuda') else 0.0
            precio_venta = float(request.form.get('precio_venta')) if request.form.get('precio_venta') else None
        except ValueError:
            flash('Por favor, introduce valores numéricos válidos para facturación, empleados, resultado, deuda y precio.', 'danger')
            return render_template('vender_empresa.html',
                                   actividades=actividades_list,
                                   provincias=provincias_list,
                                   actividades_dict=actividades_dict,
                                   form_data=request.form)

        acepto_condiciones = 'acepto_condiciones' in request.form
        imagen = request.files.get('imagen') # Usa .get() para que sea None si no se selecciona archivo

        errores = []

        if not nombre: errores.append('El nombre de la empresa es obligatorio.')
        if not email_contacto or "@" not in email_contacto: errores.append('El email de contacto es obligatorio y debe ser válido.')
        
        ##### MODIFICACIÓN: Validación del campo de teléfono #####
        if not telefono or len(telefono) != 9 or not telefono.isdigit(): errores.append('El teléfono de contacto es obligatorio y debe tener 9 dígitos numéricos.')
        
        if not actividad or actividad not in actividades_list: errores.append('Por favor, selecciona una actividad válida.')
        if not sector or (actividad and sector not in (actividades_dict.get(actividad, []))): errores.append('Por favor, selecciona un sector válido para la actividad elegida.')
        if not pais: errores.append('El país es obligatorio.')
        if not ubicacion or ubicacion not in provincias_list: errores.append('Por favor, selecciona una provincia válida.')
        if not tipo_negocio: errores.append('El tipo de negocio es obligatorio.')
        if not descripcion: errores.append('La descripción del negocio es obligatoria.')
        if facturacion is None or facturacion < 0: errores.append('La facturación anual es obligatoria y debe ser un número no negativo.')
        if numero_empleados is None or numero_empleados < 0: errores.append('El número de empleados es obligatorio y debe ser un número no negativo.')
        if resultado_antes_impuestos is None: errores.append('El resultado antes de impuestos es obligatorio.')
        errores.extend(errores_valores_cero(facturacion=facturacion, numero_empleados=numero_empleados,
                                            resultado_antes_impuestos=resultado_antes_impuestos))
        if deuda is None or deuda < 0: errores.append('La deuda actual es obligatoria y debe ser un número no negativo.')
        if precio_venta is None or precio_venta <= 0: errores.append('El precio solicitado es obligatorio y debe ser mayor que 0.')
        if not acepto_condiciones: errores.append('Debes aceptar las condiciones de uso.')

        # **MODIFICADO: La validación de la imagen ahora es opcional**
        if imagen and imagen.filename: # Solo valida si se subió una imagen
            imagen.seek(0, os.SEEK_END)
            file_size = imagen.tell()
            imagen.seek(0)

            if not allowed_file(imagen.filename): errores.append('Tipo de archivo de imagen no permitido. Solo se aceptan JPG, JPEG, PNG, GIF.')
            elif file_size > MAX_IMAGE_SIZE: errores.append(f'La imagen excede el tamaño máximo permitido de {MAX_IMAGE_SIZE / (1024 * 1024):.1f} MB.')
        # REMOVIDO: ya no es obligatorio un error si no hay imagen

        if errores:
            for error in errores:
                flash(error, 'danger')
            return render_template('vender_empresa.html',
                                   actividades=actividades_list,
                                   provincias=provincias_list,
                                   actividades_dict=actividades_dict,
                                   form_data=request.form)

        # Datos de la aceptación de las condiciones (texto exacto, fecha, IP y navegador): son la prueba del contrato.
        acept = datos_aceptacion()

        conn = None # Inicializa conn a None
        try:
            imagen_url = None
            imagen_filename_gcs = None

            # **MODIFICADO: Lógica para la imagen opcional**
            if imagen and imagen.filename and allowed_file(imagen.filename) and imagen.tell() <= MAX_IMAGE_SIZE:
                # Si hay una imagen válida, súbela a GCS
                filename = secure_filename(imagen.filename)
                unique_filename = str(uuid.uuid4()) + os.path.splitext(filename)[1]
                imagen_filename_gcs = upload_to_gcs(imagen, unique_filename)
                if imagen_filename_gcs:
                    # AHORA USA get_public_image_url
                    imagen_url = get_public_image_url(imagen_filename_gcs)
                else:
                    # Si falla la subida a GCS, usar la imagen por defecto
                    imagen_filename_gcs = app.config['DEFAULT_IMAGE_GCS_FILENAME']
                    # AHORA USA get_public_image_url
                    imagen_url = get_public_image_url(app.config['DEFAULT_IMAGE_GCS_FILENAME'])
                    flash('Hubo un problema al subir tu imagen. Se usará una imagen de defecto.', 'warning')
            else:
                # Si no se subió ninguna imagen o no es válida, usar la imagen por defecto
                imagen_filename_gcs = app.config['DEFAULT_IMAGE_GCS_FILENAME']
                # AHORA USA get_public_image_url
                imagen_url = get_public_image_url(app.config['DEFAULT_IMAGE_GCS_FILENAME'])

            token_edicion = str(uuid.uuid4())
            # 🟢 AÑADIDO: Forzar el estado activo al publicar
            active_status = True  

            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO empresas (
                    nombre, email_contacto, telefono, actividad, sector, pais, ubicacion, tipo_negocio,
                    descripcion, facturacion, numero_empleados, local_propiedad,
                    resultado_antes_impuestos, deuda, precio_venta, imagen_filename_gcs, imagen_url,
                    token_edicion, active, fecha_publicacion, fecha_modificacion 
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                RETURNING id;
            """, (
                nombre, email_contacto, telefono, actividad, sector, pais, ubicacion, tipo_negocio,
                descripcion, facturacion, numero_empleados, local_propiedad,
                resultado_antes_impuestos, deuda, precio_venta, imagen_filename_gcs, imagen_url,
                token_edicion, active_status 
            ))
            empresa_id = cur.fetchone()[0]
            # Misma transacción: no puede quedar un anuncio publicado sin su aceptación registrada.
            aceptacion_id = registrar_aceptacion(cur, empresa_id, email_contacto, acept)
            conn.commit()
            avisar_indexnow(f'/negocio/{empresa_id}', '/')
            

            # --- LÓGICA EXISTENTE: ENVIAR EMAIL AL ANUNCIANTE CON EL ENLACE DE EDICIÓN ---
            edit_link = url_for("editar", edit_token=token_edicion, _external=True)
            # Correo de confirmación (art. 28 LSSI): anuncio publicado, condiciones aceptadas y copia en PDF.
            # Va con copia oculta al buzón de Pymemarket, que lo archiva por el comienzo fijo del asunto.
            email_subject_advertiser = ASUNTO_CONFIRMACION.format(nombre=nombre)
            email_body_advertiser = cuerpo_confirmacion_publicacion(
                nombre, url_for('detalle', empresa_id=empresa_id, _external=True), edit_link, acept)
            try:
                adjuntos = [('Condiciones-Pymemarket.pdf', condiciones_pdf_bytes(), 'application/pdf')]
            except Exception as e:  # sin PDF el correo sale igual, con el enlace a las condiciones
                print(f"ERROR Publicar: no se pudo generar el PDF de las condiciones: {e}")
                adjuntos = None
            confirmacion_enviada, id_envio = enviar_correo(email_contacto, email_subject_advertiser, email_body_advertiser,
                                                           bcc=BUZON_COPIA_ACEPTACIONES, adjuntos=adjuntos)
            if confirmacion_enviada:
                try:
                    cur.execute("UPDATE aceptaciones SET correo_enviado_en = NOW(), correo_id = %s WHERE id = %s",
                                (id_envio, aceptacion_id))
                    conn.commit()
                except Exception as e:
                    conn.rollback()
                    print(f"WARNING Publicar: no se pudo anotar el envío de la confirmación (aceptación {aceptacion_id}): {e}")

            if confirmacion_enviada:
                flash('¡Tu negocio ha sido publicado con éxito y te hemos enviado el enlace de edición a tu correo!', 'success')
            else:
                flash('¡Tu negocio ha sido publicado con éxito! Sin embargo, no pudimos enviarte el enlace de edición por correo. Por favor, copia este enlace y guárdalo: ' + edit_link, 'warning')
            # --- FIN DE LA LÓGICA EXISTENTE ---

            # --- NUEVA LÓGICA: ENVIAR EMAIL DE NOTIFICACIÓN AL ADMINISTRADOR (Usando EMAIL_DESTINO) ---
            admin_email_for_notifications = os.environ.get('EMAIL_DESTINO')
            if admin_email_for_notifications:
                admin_subject = f"🔔 Nuevo Anuncio Publicado en Pyme Market: '{nombre}' (ID: {empresa_id})"
                # Formateo manual para precio_venta en el email
                precio_venta_formateado = f"{precio_venta:.2f} €" if precio_venta is not None else "N/A"
                admin_body = (
                    f"Se ha publicado un nuevo anuncio en Pyme Market.\n\n"
                    f"Detalles del Anuncio:\n"
                    f"----------------------------------------------------\n"
                    f"Nombre del Negocio: {nombre}\n"
                    f"Email de Contacto del Anunciante: {email_contacto}\n"
                    f"Teléfono de Contacto del Anunciante: {telefono}\n"
                    f"Actividad: {actividad}\n"
                    f"Sector: {sector}\n"
                    f"Ubicación: {ubicacion}, {pais}\n"
                    f"Precio de Venta: {precio_venta_formateado}\n"
                    f"Link Directo al Anuncio: {url_for('detalle', empresa_id=empresa_id, _external=True)}\n"
                    f"Link de Edición (para el anunciante): {edit_link}\n"
                    f"Correo de confirmación al anunciante: "
                    f"{'enviado' if confirmacion_enviada else 'NO ENVIADO. Reenvíaselo en 24 horas (art. 28 LSSI)'}\n"
                    f"Aceptación de condiciones registrada: n.º {aceptacion_id}, {acept['fecha'].strftime('%d-%m-%Y %H:%M')}, IP {acept['ip'] or '-'}\n"
                    f"----------------------------------------------------\n\n"
                    f"Puedes revisar y gestionar todos los anuncios en el panel de administración:\n"
                    f"{url_for('admin', admin_token=ADMIN_TOKEN, _external=True) if ADMIN_TOKEN else 'Panel de administración'}\n"
                )
                if not send_email(admin_email_for_notifications, admin_subject, admin_body):
                    print(f"WARNING Publicar: No se pudo enviar el correo de notificación al administrador ({admin_email_for_notifications}) para el anuncio '{nombre}'.")
            # --- FIN DE LA NUEVA LÓGICA ---
            
            # CORRECCIÓN DE INDENTACIÓN (Antigua Línea 561)
            return redirect(url_for('publicar'))

        except Exception as e:
            if conn: # Asegúrate de que conn no sea None antes de intentar rollback
                conn.rollback()
            print(f"ERROR Publicar: Error al publicar el negocio: {e}") # Para depuración en los logs
            if conn is None:
                # La base de datos no responde (p. ej. Neon apagado por el límite del plan): el anuncio
                # no se pierde. Se envía completo por email al administrador para darlo de alta después,
                # y solo se confirma al anunciante si ese email ha salido de verdad.
                if enviar_anuncio_pendiente(request.form, imagen_url, imagen_filename_gcs, acept):
                    flash('¡Hemos recibido tu anuncio! Lo revisaremos y lo publicaremos en breve. '
                          'Te enviaremos por correo el enlace para editarlo cuando esté publicado.', 'success')
                    return redirect(url_for('publicar'))
                flash('Ahora mismo no podemos publicar tu anuncio por un problema técnico. Por favor, '
                      'inténtalo de nuevo en unos minutos o escríbenos desde la página de contacto.', 'danger')
            else:
                flash(f'Error al publicar el negocio: {e}', 'danger')
            return render_template('vender_empresa.html', actividades=actividades_list, provincias=provincias_list, actividades_dict=actividades_dict, form_data=request.form)

        finally:
            if conn:
                cur.close()
                conn.close()

    return render_template('vender_empresa.html', actividades=actividades_list, provincias=PROVINCIAS_ESPANA, actividades_dict=ACTIVIDADES_Y_SECTORES)


# Ruta para mostrar los detalles de una empresa Y procesar el formulario de contacto
@app.route('/negocio/<int:empresa_id>', methods=['GET', 'POST'])
def detalle(empresa_id):
    conn = None # Inicializa conn a None
    cur = None # Inicializa cur a None

    try:
        # Lógica para manejar solicitudes POST (Formulario de Contacto)
        if request.method == 'POST':
            # --- Lógica de POST: Contacto ---
            
            nombre_interesado = request.form.get('nombre')
            email_interesado = request.form.get('email')
            telefono_interesado = request.form.get('telefono')
            mensaje_interes = request.form.get('mensaje')

            if not nombre_interesado or not email_interesado or not mensaje_interes:
                flash('Por favor, completa todos los campos obligatorios del formulario de contacto.', 'danger')
                return redirect(url_for('detalle', empresa_id=empresa_id))

            bloquear, posible_spam = filtro_antispam(nombre_interesado, email_interesado, mensaje_interes)
            if bloquear:  # spam evidente: ni base de datos ni correo; al robot se le muestra el éxito
                flash('¡Mensaje enviado! Nuestro equipo revisará tu consulta y se pondrá en contacto contigo.', 'success')
                return redirect(url_for('detalle', empresa_id=empresa_id))

            try:
                conn = get_db_connection()
            except Exception:
                conn = None  # BD sin respuesta: el interés se envía igual por email (sin el correo del anunciante)
            if conn:
                cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
                cur.execute("SELECT email_contacto, nombre FROM empresas WHERE id = %s AND active = TRUE", (empresa_id,))
                empresa_row = cur.fetchone()
                empresa_contacto = dict(empresa_row) if empresa_row else None
            else:
                try:
                    en_cache = next((e for e in empresas_activas() if e['id'] == empresa_id), None)
                    nombre_anuncio = en_cache.get('nombre') if en_cache else None
                except Exception:
                    nombre_anuncio = f'(nombre no disponible)'  # ni BD ni copia: el interés no se pierde
                empresa_contacto = ({'nombre': nombre_anuncio,
                                     'email_contacto': 'no disponible (la base de datos no respondía): búscalo en el panel'}
                                    if nombre_anuncio else None)

            if not empresa_contacto:
                flash('Negocio no encontrado o no activo.', 'danger')
                return redirect(url_for('index'))

            # Pyme Market actúa de intermediario: el interés llega SOLO al administrador
            # (EMAIL_DESTINO), nunca al anunciante. Un único email, con la referencia.
            referencia = f"#{empresa_id}"
            url_anuncio = SITE_URL + url_for('detalle', empresa_id=empresa_id)
            ok_envio = procesar_solicitud(
                'interes_anuncio',
                f"Nuevo interesado en anuncio {referencia} ({empresa_contacto['nombre']})",
                nombre_interesado, email_interesado, telefono_interesado, mensaje_interes,
                empresa_id=empresa_id,
                campos_extra=[
                    ("Anuncio", f"{referencia} {empresa_contacto['nombre']}"),
                    ("Email del anunciante (no se le ha enviado nada)", empresa_contacto['email_contacto']),
                ],
                enlace=(url_anuncio, f"Ver anuncio {referencia}"),
                posible_spam=posible_spam
            )

            if ok_envio:
                flash('¡Mensaje enviado! Nuestro equipo revisará tu consulta y se pondrá en contacto contigo.', 'success')
            else:
                flash('No hemos podido enviar tu mensaje. Por favor, inténtalo de nuevo más tarde.', 'danger')
            return redirect(url_for('detalle', empresa_id=empresa_id))


        # --- Lógica para manejar solicitudes GET (Mostrar detalle del negocio) ---
        datos = datos_publicos()
        activas = [dict(e) for e in datos['empresas']]
        empresa = next((e for e in activas if e['id'] == empresa_id), None)

        if empresa is None:
            # Anuncio vendido o retirado: se redirige al listado de su provincia (o a la portada)
            # para no perder el posicionamiento ni los enlaces que tuviera la ficha.
            if str(empresa_id) in datos['retiradas']:
                slug_prov = slugify(datos['retiradas'][str(empresa_id)] or '')
                if provincia_por_slug(slug_prov):
                    return redirect(url_for('listado_provincia', slug=slug_prov), code=301)
                return redirect(url_for('index'), code=301)
            return render_template('404.html'), 404

        # Anuncios relacionados (misma actividad o provincia) para enlazado interno:
        # primero los de la misma actividad, y dentro de cada grupo los más recientes.
        act, prov = empresa.get('actividad'), empresa.get('ubicacion')
        candidatos = [e for e in activas if e['id'] != empresa_id and
                      ((act is not None and e.get('actividad') == act) or (prov is not None and e.get('ubicacion') == prov))]
        relacionados = sorted(candidatos, key=lambda e: e.get('actividad') != act)[:3]

        slug_provincia = slugify(empresa.get('ubicacion') or '')
        slug_actividad = slugify(empresa.get('actividad') or '')
        provincia_canonica = provincia_por_slug(slug_provincia)
        actividad_canonica = actividad_por_slug(slug_actividad)

        # Determinar la URL de la imagen.
        imagen_url = empresa.get('imagen_url')
        imagen_filename_gcs = empresa.get('imagen_filename_gcs')
        
        if not imagen_url and imagen_filename_gcs:
            # Asumiendo que get_public_image_url está definido
            imagen_url = get_public_image_url(imagen_filename_gcs)
        elif not imagen_url:
            # Fallback a la imagen por defecto si ambos campos están vacíos
            imagen_url = get_public_image_url(app.config['DEFAULT_IMAGE_GCS_FILENAME'])
        
        # Asignación de la URL para usar en la plantilla
        empresa['display_imagen_url'] = imagen_url

        # Generar un título amigable para SEO
        nombre_negocio = empresa.get('nombre', 'Negocio')
        ubicacion_negocio = empresa.get('ubicacion', 'España')
        
        empresa['seo_title'] = f"Venta de {nombre_negocio} - {ubicacion_negocio} | Pymemarket"

        # 🟢 CORRECCIÓN: Usar la plantilla correcta
        # Datos estructurados (schema.org Product + Offer) para resultados enriquecidos
        url_ficha = SITE_URL + url_for('detalle', empresa_id=empresa_id)
        # Google exige offers, review o aggregateRating en un Product: sin precio no se publica el Product
        producto_jsonld = None
        precio = empresa.get('precio_venta')
        if precio is not None and precio > 1:
            producto_jsonld = {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": nombre_producto_schema(empresa.get('tipo_negocio'), empresa.get('ubicacion')),
                "description": (empresa.get('descripcion') or '')[:500],
                "image": imagen_url,
                "category": empresa.get('actividad'),
                "sku": f"PM-{empresa_id}",
                "url": url_ficha,
                "offers": {
                    "@type": "Offer",
                    "price": float(precio),
                    "priceCurrency": "EUR",
                    "availability": "https://schema.org/InStock",
                    "url": url_ficha,
                },
            }

        return render_template('detalle.html', empresa=empresa, relacionados=relacionados, producto_jsonld=producto_jsonld,
                               provincia_canonica=provincia_canonica, slug_provincia=slug_provincia,
                               actividad_canonica=actividad_canonica, slug_actividad=slug_actividad)

    except Exception as e:
        # El bloque except captura el error (p.ej. KeyError) y lo registra antes de redirigir
        flash(f'Ocurrió un error al cargar el negocio: {e}', 'danger')
        print(f"ERROR Detalle: Error al cargar el detalle del negocio {empresa_id}: {e}")
        return redirect(url_for('index'))

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

# Ninguna casilla numérica del anuncio admite 0 salvo la deuda: un 0 no capta el interés
# del comprador ni refleja la realidad del negocio.
CAMPOS_SIN_CERO = {
    'facturacion': 'Facturación anual',
    'numero_empleados': 'Nº empleados',
    'resultado_antes_impuestos': 'Resultado antes de impuestos',
    'precio_venta': 'Precio solicitado',
}


def errores_valores_cero(**valores):
    """Devuelve un mensaje por cada campo que vale exactamente 0."""
    errores = []
    for campo, valor in valores.items():
        try:
            es_cero = valor is not None and str(valor).strip() != '' and float(valor) == 0
        except (TypeError, ValueError):
            es_cero = False
        if es_cero:
            errores.append(f'{CAMPOS_SIN_CERO[campo]}: indica el valor real. Un 0 no capta el interés '
                           'del comprador ni refleja la realidad del negocio.')
    return errores


# Ruta para editar un negocio (Acceso mediante token)
@app.route('/editar/<string:edit_token>', methods=['GET', 'POST'])
def editar(edit_token):
    conn = None
    cur = None
    empresa = None
    
    # Limpieza del token
    edit_token = edit_token.strip()
    
    # Definir las variables de listas de opciones
    try:
        actividades_list = list(ACTIVIDADES_Y_SECTORES.keys())
        provincias_list = PROVINCIAS_ESPANA
        actividades_dict = ACTIVIDADES_Y_SECTORES
    except NameError:
        actividades_list = []
        provincias_list = []
        actividades_dict = {}

    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

        # Obtener la empresa por el token de edición
        cur.execute("SELECT * FROM empresas WHERE token_edicion = %s", (edit_token,))
        empresa_row = cur.fetchone()
        
        empresa = dict(empresa_row) if empresa_row else None

        if empresa is None:
            flash('Token de edición no válido. Acceso no autorizado.', 'danger')
            return redirect(url_for('index'))
            
        empresa_id = empresa['id']

        if request.method == 'POST':
            # Lógica de Eliminación
            if request.form.get('eliminar') == 'true':
                imagen_filename_gcs = empresa.get('imagen_filename_gcs')
                nombre_empresa = empresa['nombre']
                
                if imagen_filename_gcs and imagen_filename_gcs != app.config.get('DEFAULT_IMAGE_GCS_FILENAME'):
                    delete_from_gcs(imagen_filename_gcs)
                    
                cur.execute("DELETE FROM empresas WHERE id = %s", (empresa_id,))
                conn.commit()
                avisar_indexnow(f'/negocio/{empresa_id}', '/')

                flash(f'El anuncio "{nombre_empresa}" ha sido ELIMINADO permanentemente.', 'success')
                return redirect(url_for('index'))

            # Lógica de Actualización
            else:
                nombre = request.form.get('nombre')
                ubicacion = request.form.get('ubicacion')
                precio_venta = request.form.get('precio_venta')
                actividad_db = request.form.get('actividad')
                sector = request.form.get('sector')
                descripcion = request.form.get('descripcion')
                email_contacto = request.form.get('email_contacto')
                telefono = request.form.get('telefono')
                tipo_negocio = request.form.get('tipo_negocio')
                facturacion = request.form.get('facturacion')
                numero_empleados = request.form.get('numero_empleados')
                local_propiedad = request.form.get('local_propiedad')
                resultado_antes_impuestos = request.form.get('resultado_antes_impuestos')
                deuda = request.form.get('deuda')
                
                # Limpieza del precio
                precio_limpio = precio_venta.replace('€', '').replace('.', '').replace(',', '.').strip() if precio_venta else '0'
                
                if not nombre or not ubicacion or not precio_limpio or not sector or not email_contacto:
                    flash('Por favor, completa todos los campos obligatorios para actualizar.', 'danger')
                    return render_template('editar.html', empresa=empresa, actividades=actividades_list, provincias=provincias_list, actividades_dict=actividades_dict)

                try:
                    precio_valido = float(precio_limpio) > 0
                except ValueError:
                    precio_valido = False
                if not precio_valido:
                    flash('El precio solicitado es obligatorio y debe ser mayor que 0.', 'danger')
                    return render_template('editar.html', empresa=empresa, actividades=actividades_list, provincias=provincias_list, actividades_dict=actividades_dict)

                errores_cero = errores_valores_cero(facturacion=facturacion, numero_empleados=numero_empleados,
                                                    resultado_antes_impuestos=resultado_antes_impuestos)
                if errores_cero:
                    for error in errores_cero:
                        flash(error, 'danger')
                    return render_template('editar.html', empresa=empresa, actividades=actividades_list, provincias=provincias_list, actividades_dict=actividades_dict)

                # --- CORRECCIÓN DE IMAGEN ---
                nueva_imagen = request.files.get('imagen')
                imagen_filename_gcs = empresa['imagen_filename_gcs']
                imagen_url = empresa['imagen_url']

                if nueva_imagen and nueva_imagen.filename:
                    # Validar archivo
                    if allowed_file(nueva_imagen.filename):
                        # 1. Borrar la anterior si no es la default
                        if imagen_filename_gcs and imagen_filename_gcs != app.config.get('DEFAULT_IMAGE_GCS_FILENAME'):
                            delete_from_gcs(imagen_filename_gcs)
                        
                        # 2. Subir la nueva con nombre único para evitar caché
                        filename_secure = secure_filename(nueva_imagen.filename)
                        unique_filename = str(uuid.uuid4()) + os.path.splitext(filename_secure)[1]
                        
                        nuevo_filename_gcs = upload_to_gcs(nueva_imagen, unique_filename)
                        if nuevo_filename_gcs:
                            imagen_filename_gcs = nuevo_filename_gcs
                            imagen_url = get_public_image_url(nuevo_filename_gcs)
                    else:
                        flash('Tipo de imagen no permitido.', 'danger')
                # --- FIN CORRECCIÓN ---

                cur.execute("""
                    UPDATE empresas 
                    SET 
                        nombre = %s, ubicacion = %s, precio_venta = %s, 
                        actividad = %s, sector = %s,                                 
                        descripcion = %s, email_contacto = %s, telefono = %s,
                        imagen_filename_gcs = %s, imagen_url = %s,
                        tipo_negocio = %s, facturacion = %s, numero_empleados = %s, 
                        local_propiedad = %s, resultado_antes_impuestos = %s, deuda = %s,
                        fecha_modificacion = NOW()
                    WHERE id = %s
                """, (nombre, ubicacion, precio_limpio, actividad_db, sector, 
                      descripcion, email_contacto, telefono, 
                      imagen_filename_gcs, imagen_url, 
                      tipo_negocio, facturacion, numero_empleados, local_propiedad, resultado_antes_impuestos, deuda,
                      empresa_id))
                conn.commit()
                avisar_indexnow(f'/negocio/{empresa_id}')
                
                flash('¡El anuncio ha sido actualizado con éxito!', 'success')
                return redirect(url_for('editar', edit_token=edit_token))

        # Lógica para GET
        imagen_url_display = empresa.get('imagen_url')
        if not imagen_url_display and empresa.get('imagen_filename_gcs'):
            imagen_url_display = get_public_image_url(empresa['imagen_filename_gcs'])
        elif not imagen_url_display:
            imagen_url_display = get_public_image_url(app.config.get('DEFAULT_IMAGE_GCS_FILENAME'))

        empresa['display_imagen_url'] = imagen_url_display
        
        return render_template('editar.html', empresa=empresa, actividades=actividades_list, provincias=provincias_list, actividades_dict=actividades_dict)

    except Exception as e:
        if conn: conn.rollback()
        flash(f'Error: {e}', 'danger')
        return redirect(url_for('index'))
    finally:
        if cur: cur.close()
        if conn: conn.close()

# GENERACIÓN DE SITEMAP
@app.route('/sitemap.xml', methods=['GET'])
def sitemap():
    """Genera un sitemap XML para la aplicación."""
    
    # 1. URL base para construir URLs absolutas
    HOST_URL = SITE_URL + '/'

    # 2. URLs estáticas (las que no dependen de la BD)
    urls = [
        {'loc': HOST_URL, 'changefreq': 'daily', 'priority': '1.0'},
        {'loc': SITE_URL + url_for('publicar'), 'changefreq': 'weekly', 'priority': '0.8'},
        {'loc': SITE_URL + url_for('valorar_empresa'), 'changefreq': 'monthly', 'priority': '0.8'},
        {'loc': SITE_URL + url_for('blog_list'), 'changefreq': 'weekly', 'priority': '0.6'},
        {'loc': SITE_URL + url_for('contacto'), 'changefreq': 'yearly', 'priority': '0.3'},
        {'loc': SITE_URL + url_for('quienes_somos'), 'changefreq': 'yearly', 'priority': '0.4'},
    ]
    # Páginas de listado por provincia y actividad con anuncios activos
    for _, slug, _ in contar_empresas_por('ubicacion'):
        urls.append({'loc': SITE_URL + url_for('listado_provincia', slug=slug), 'changefreq': 'weekly', 'priority': '0.8'})
    for _, slug, _ in contar_empresas_por('actividad'):
        if slug in SECTORES_NOINDEX:
            continue
        urls.append({'loc': SITE_URL + url_for('listado_actividad', slug=slug), 'changefreq': 'weekly', 'priority': '0.8'})
    urls.append({'loc': SITE_URL + url_for('guia_traspaso'), 'changefreq': 'weekly', 'priority': '0.9'})
    urls.append({'loc': SITE_URL + url_for('comprar'), 'changefreq': 'weekly', 'priority': '0.9'})
    for _, slug, _ in contar_traspasos_por_actividad():
        urls.append({'loc': SITE_URL + url_for('listado_traspaso', slug=slug), 'changefreq': 'weekly', 'priority': '0.8'})

    # 3. URLs dinámicas (las de los negocios)
    try:
        for empresa in sorted(empresas_activas(), key=lambda e: e['id']):
            urls.append({
                'loc': SITE_URL + url_for('detalle', empresa_id=empresa['id']),
                'lastmod': empresa['fecha_modificacion'].strftime('%Y-%m-%d') if empresa.get('fecha_modificacion') else datetime.now().strftime('%Y-%m-%d'),
                'changefreq': 'weekly',
                'priority': '0.9' # Más alta prioridad que el resto de estáticas
            })

        # Artículos del blog publicados
        def fecha_post(p):
            base = p.get('publish_at') or p.get('created_at')
            actualizado = p.get('updated_at') or p.get('created_at')
            fechas = [f for f in (base, actualizado) if f]
            return max(fechas) if fechas else None
        for post in sorted(blog_visibles(), key=lambda p: fecha_post(p).timestamp() if fecha_post(p) else 0, reverse=True):
            if post['slug'] in REDIRECCIONES_BLOG:
                continue
            fecha = fecha_post(post)
            urls.append({
                'loc': SITE_URL + url_for('blog_post', slug=post['slug']),
                'lastmod': fecha.strftime('%Y-%m-%d') if fecha else datetime.now().strftime('%Y-%m-%d'),
                'changefreq': 'monthly',
                'priority': '0.6'
            })

    except Exception as e:
        print(f"ERROR Sitemap: Error al generar URLs dinámicas desde la BD: {e}")
        # En caso de error de BD, el sitemap se genera solo con las URLs estáticas.

    # Construcción del XML del sitemap
    xml_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for url_data in urls:
        xml_content += '    <url>\n'
        xml_content += f'        <loc>{url_data["loc"]}</loc>\n'
        if url_data.get('lastmod'):
            xml_content += f'        <lastmod>{url_data["lastmod"]}</lastmod>\n'
        xml_content += f'        <changefreq>{url_data["changefreq"]}</changefreq>\n'
        xml_content += f'        <priority>{url_data["priority"]}</priority>\n'
        xml_content += '    </url>\n'
    xml_content += '</urlset>'

    return Response(xml_content, mimetype='application/xml')

# ---------------------------------------------------------------
# CONTADOR ANÓNIMO DE USO DE LA CALCULADORA (sin datos personales)
# ---------------------------------------------------------------
USO_TIPOS = ('visita', 'calculo', 'solicitud')
USO_ORIGENES = ('portada_bloque', 'menu', 'portada_final', 'anuncio', 'publicar', 'directo')
TRAMOS_VENTAS = [(100_000, 'Menos de 100.000 €'), (500_000, '100.000 – 500.000 €'),
                 (2_000_000, '500.000 – 2 M€'), (10_000_000, '2 – 10 M€'), (None, 'Más de 10 M€')]


def tramo_ventas(ventas):
    v = calculadora._num(ventas)
    if not v or v <= 0:
        return None
    for limite, etiqueta in TRAMOS_VENTAS:
        if limite is None or v < limite:
            return etiqueta


def registrar_uso_calculadora(tipo, sector=None, ventas=None, origen=None):
    """Suma un uso de la calculadora. Nunca debe romper la página: si falla, solo lo anota en el log."""
    if tipo not in USO_TIPOS:
        return False
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS calculadora_usos (
                    id SERIAL PRIMARY KEY,
                    fecha TIMESTAMPTZ DEFAULT NOW(),
                    tipo VARCHAR(20) NOT NULL,
                    sector TEXT,
                    tramo_ventas TEXT,
                    origen VARCHAR(30)
                )
            """)
            cur.execute("INSERT INTO calculadora_usos (tipo, sector, tramo_ventas, origen) VALUES (%s, %s, %s, %s)",
                        (tipo, sector, tramo_ventas(ventas), origen if origen in USO_ORIGENES else None))
        conn.commit()
        return True
    except Exception as e:
        print(f"ERROR Contador calculadora: {e}")
        return False
    finally:
        if conn:
            conn.close()


def resumen_uso_calculadora():
    """Cifras para el panel de administración. Devuelve None si aún no hay tabla o falla la consulta."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute("SELECT to_regclass('calculadora_usos') IS NOT NULL AS existe")
            if not cur.fetchone()['existe']:
                return dict(periodos=[], sectores=[], tramos=[], origenes=[], desde=None)
            hoy = "(fecha AT TIME ZONE 'Europe/Madrid')::date = (NOW() AT TIME ZONE 'Europe/Madrid')::date"
            periodos = []
            for nombre, filtro in (('Hoy', hoy), ('Últimos 7 días', "fecha >= NOW() - INTERVAL '7 days'"),
                                   ('Últimos 30 días', "fecha >= NOW() - INTERVAL '30 days'"), ('Total', 'TRUE')):
                cur.execute(f"""SELECT COUNT(*) FILTER (WHERE tipo = 'visita') AS visitas,
                                       COUNT(*) FILTER (WHERE tipo = 'calculo') AS calculos,
                                       COUNT(*) FILTER (WHERE tipo = 'solicitud') AS solicitudes
                                FROM calculadora_usos WHERE {filtro}""")
                f = dict(cur.fetchone())
                f['periodo'] = nombre
                f['pct_calculo'] = round(100 * f['calculos'] / f['visitas']) if f['visitas'] else None
                f['pct_solicitud'] = round(100 * f['solicitudes'] / f['calculos']) if f['calculos'] else None
                periodos.append(f)
            def top(columna, tipo):
                cur.execute(f"""SELECT COALESCE({columna}, 'Sin dato') AS nombre, COUNT(*) AS total FROM calculadora_usos
                                WHERE tipo = %s AND fecha >= NOW() - INTERVAL '30 days'
                                GROUP BY 1 ORDER BY 2 DESC LIMIT 8""", (tipo,))
                return [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT MIN(fecha) AS desde FROM calculadora_usos")
            desde = cur.fetchone()['desde']
            return dict(periodos=periodos, sectores=top('sector', 'calculo'), tramos=top('tramo_ventas', 'calculo'),
                        origenes=top('origen', 'visita'), desde=desde)
    except Exception as e:
        print(f"ERROR Resumen calculadora: {e}")
        return None
    finally:
        if conn:
            conn.close()


@app.route('/calculadora/uso', methods=['POST'])
def calculadora_uso():
    """Recibe del navegador (sendBeacon) las visitas y los cálculos de la calculadora."""
    datos = request.get_json(silent=True, force=True) or {}
    tipo = datos.get('tipo')
    if tipo in ('visita', 'calculo'):
        sector = datos.get('sector') if tipo == 'calculo' else None
        if sector is not None:
            sectores_validos = {s['sector'] for s in calculadora.obtener_datos()[0]['sectores']}
            sector = sector if sector in sectores_validos else None
        if tipo == 'calculo' and sector is None:
            return ('', 204)  # cálculo sin sector válido: no se cuenta
        registrar_uso_calculadora(tipo, sector=sector, ventas=datos.get('ventas') if tipo == 'calculo' else None,
                                  origen=datos.get('origen'))
    return ('', 204)


# --- RUTA DE VALORAR EMPRESA: calculadora por múltiplos + solicitud de valoración profesional ---
@app.route('/valorar-empresa', methods=['GET', 'POST'])
def valorar_empresa_antigua():
    # URL antigua: "valorar empresa" es una búsqueda de AC Partners. 301 para GET y 308 para POST
    # (conserva el envío del formulario si alguien tenía la página antigua abierta).
    return redirect(url_for('valorar_empresa'), code=301 if request.method == 'GET' else 308)


@app.route('/calculadora-valorar-negocio', methods=['GET', 'POST'])
def valorar_empresa():
    datos_obs, _ = calculadora.obtener_datos()
    if request.method == 'POST':
        nombre = (request.form.get('nombre_contacto') or '').strip()
        telefono = (request.form.get('telefono_contacto') or '').strip()
        email = (request.form.get('email_contacto') or '').strip()
        # Si viene de la calculadora, se recalcula en el servidor y se adjunta al aviso
        mensaje = None
        if request.form.get('calc_sector'):
            res = calculadora.valorar(datos_obs, request.form.get('calc_sector'), request.form.get('calc_ventas'),
                                      request.form.get('calc_ebitda'), request.form.get('calc_beneficio'),
                                      request.form.get('calc_deuda'), request.form.get('calc_caja'))
            if res:
                importe = lambda k: calculadora.eur(calculadora._num(request.form.get(k)) or 0)
                beneficio = importe('calc_beneficio') if request.form.get('calc_beneficio') else 'no indicado'
                mensaje = (f"Datos introducidos en la calculadora: sector {res['sector']}; ventas {importe('calc_ventas')}; "
                           f"EBITDA {importe('calc_ebitda')}; beneficio neto {beneficio}; "
                           f"deuda financiera {importe('calc_deuda')}; caja {importe('calc_caja')}.\n"
                           + calculadora.resumen_texto(res))
        bloquear, posible_spam = False, None
        if nombre and telefono and '@' in email:
            bloquear, posible_spam = filtro_antispam(nombre, email)
        if not nombre or not telefono or '@' not in email:
            flash('Por favor, completa nombre, teléfono y un email válido.', 'danger')
        elif bloquear:  # spam evidente: ni base de datos ni correo
            flash('¡Gracias! Hemos recibido tu solicitud de valoración. Te contactaremos en breve.', 'success')
            return redirect(url_for('valorar_empresa'))
        elif procesar_solicitud('valoracion', 'Nueva solicitud de valoración de empresa', nombre, email, telefono, mensaje,
                                posible_spam=posible_spam):
            registrar_uso_calculadora('solicitud', sector=res['sector'] if mensaje else None,
                                      ventas=request.form.get('calc_ventas') if mensaje else None)
            flash('¡Gracias! Hemos recibido tu solicitud de valoración. Te contactaremos en breve.', 'success')
            return redirect(url_for('valorar_empresa'))
        else:
            flash('No hemos podido registrar tu solicitud. Por favor, inténtalo de nuevo más tarde.', 'danger')
    return render_template('valorar_empresa.html', calc=calculadora.parametros(datos_obs))


# --- RUTAS PÚBLICAS DEL BLOG (Bloque para sustituir tus versiones) ---

# --- BLOG: ARTÍCULOS PROGRAMADOS Y SINCRONIZACIÓN DESDE content/blog/ ---
# Los artículos de la rutina semanal se guardan como archivos JSON en content/blog/.
# Al arrancar la aplicación (cada despliegue), los que aún no existen se copian a la BD
# una sola vez. Después manda el panel de administración: la sincronización nunca
# sobrescribe un artículo ni recrea uno que se haya borrado desde el panel.
BLOG_CONTENT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'content', 'blog')
try:
    from zoneinfo import ZoneInfo
    TZ_MADRID = ZoneInfo('Europe/Madrid')
except Exception:
    TZ_MADRID = None

# Un artículo es visible si está marcado como publicado y su fecha de publicación ya ha llegado
BLOG_VISIBLE_SQL = "is_published = TRUE AND (publish_at IS NULL OR publish_at <= NOW())"


def url_imagen_blog(filename):
    """URL pública de la imagen destacada: archivo estático del repo (static/...) o archivo de GCS."""
    if filename and filename.startswith('static/'):
        return SITE_URL + '/' + filename
    if not CLOUD_STORAGE_BUCKET:
        return SITE_URL + '/static/pymemarket_logo_transparent.png'
    return get_public_image_url(filename)


# Versiones WebP de la imagen destacada que genera scripts/portada_blog.py (SLUG-400.webp ... SLUG-2400.webp).
ANCHOS_IMAGEN_BLOG = (400, 800, 1200, 1600, 2400)
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')


@app.template_global()
def srcset_imagen_blog(url):
    """srcset WebP de una imagen destacada guardada en static/blog/, o '' si no tiene versiones WebP."""
    if not url or '/static/blog/' not in url or not url.endswith('.png'):
        return ''
    base = url.split('/static/blog/', 1)[1][:-4]
    partes = []
    for ancho in ANCHOS_IMAGEN_BLOG:
        if os.path.exists(os.path.join(STATIC_DIR, 'blog', f'{base}-{ancho}.webp')):
            partes.append(f"{url_for('static', filename=f'blog/{base}-{ancho}.webp')} {ancho}w")
    return ', '.join(partes)


def hora_madrid(dt):
    """Convierte una fecha con zona horaria a la hora de Madrid (para mostrarla)."""
    if dt is None or TZ_MADRID is None or dt.tzinfo is None:
        return dt
    return dt.astimezone(TZ_MADRID)


# --- Artículos antiguos que repetían títulos de AC Partners (mapa de palabras clave, 28 nov 2026) ---
# Dos se reorientan a "negocio" con título nuevo y enlace al artículo equivalente de AC Partners.
# Los dos técnicos de valoración se redirigen a AC Partners, que es quien trabaja esos términos.
REDIRECCIONES_BLOG = {
    'valorar-empresa-para-su-venta-activos-intangibles': 'https://acpartners.es/valorar-empresa-para-su-venta-activos-intangibles/',
    'valoracion-de-empresas-informe-financiero-ac-partners': 'https://acpartners.es/service/valoracion-de-empresas/',
}
RETITULAR_BLOG = {
    'valorar-mi-negocio-por-donde-empezar-antes-de-venderlo': {
        'title': 'Vender mi negocio: qué preparar antes de ponerlo en venta',
        'seo_title': 'Vender mi negocio: qué preparar antes de venderlo | Pymemarket',
        'seo_description': 'Qué preparar antes de poner tu negocio en venta: números claros, documentos, local, un precio orientativo y un buen anuncio para atraer compradores.',
        'enlace': '<p>Si además quieres conocer cómo se valora un negocio con método antes de venderlo, AC Partners lo explica en <a href="https://acpartners.es/valorar-mi-negocio-por-donde-empezar-antes-de-venderlo/">por dónde empezar a valorar un negocio antes de venderlo</a>.</p>',
    },
    'como-justificar-precio-comprador-valorar-empresa-venta': {
        'title': 'Cómo negociar el precio de tu negocio con un comprador',
        'seo_title': 'Cómo negociar el precio de tu negocio | Pymemarket',
        'seo_description': 'Cómo negociar el precio de tu negocio con un comprador: qué datos enseñar, cómo defender tu cifra, qué concesiones hacer y errores que bajan el precio.',
        'enlace': '<p>Si vendes una empresa con más estructura y necesitas defender el precio con un informe, AC Partners explica <a href="https://acpartners.es/como-justificar-precio-comprador-valorar-empresa-venta/">cómo justificar el precio de una empresa ante un comprador</a>.</p>',
    },
}


# Enlace contextual al Observatorio de AC Partners en artículos de precio que aún no enlazan a AC Partners
# (máximo un enlace a AC Partners por artículo). Se añade una sola vez, con copia previa.
ENLACES_OBSERVATORIO_BLOG = {
    '5-errores-al-valorar-negocio': '<p>Si quieres ver cuánto pagan los inversores en cada sector, AC Partners publica cada trimestre un '
                                    '<a href="https://acpartners.es/multiplos-valoracion-sector/">observatorio de múltiplos de valoración por sector</a> '
                                    'con datos de empresas cotizadas europeas.</p>',
}


def enlazar_observatorio_blog(cur):
    cur.execute("SELECT 1 FROM blog_migraciones WHERE nombre = 'observatorio-2026-11-30'")
    if cur.fetchone():
        return
    cur.execute("CREATE TABLE IF NOT EXISTS blog_posts_copia AS SELECT * FROM blog_posts WHERE FALSE")
    cur.execute("ALTER TABLE blog_posts_copia ADD COLUMN IF NOT EXISTS copiado_en TIMESTAMPTZ DEFAULT NOW()")
    cur.execute("ALTER TABLE blog_posts_copia ADD COLUMN IF NOT EXISTS motivo TEXT")
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'blog_posts' ORDER BY ordinal_position")
    columnas = ', '.join(c[0] for c in cur.fetchall())
    for slug, parrafo in ENLACES_OBSERVATORIO_BLOG.items():
        cur.execute("SELECT id, content FROM blog_posts WHERE slug = %s", (slug,))
        fila = cur.fetchone()
        if not fila or 'acpartners.es' in (fila[1] or ''):
            continue
        cur.execute(f"INSERT INTO blog_posts_copia ({columnas}, motivo) SELECT {columnas}, 'observatorio-2026-11-30' FROM blog_posts WHERE id = %s", (fila[0],))
        cur.execute("UPDATE blog_posts SET content = %s, updated_at = NOW() WHERE id = %s", ((fila[1] or '').rstrip() + '\n' + parrafo, fila[0]))
        print(f"INFO Blog: enlace al Observatorio añadido en {slug}.")
    cur.execute("INSERT INTO blog_migraciones (nombre) VALUES ('observatorio-2026-11-30')")


# Títulos SEO de artículos antiguos (revisión de metatítulos, 20 dic 2026). Solo cambian seo_title y seo_description.
METAS_BLOG = {
    '5-errores-al-valorar-negocio': {
        'seo_title': '5 errores al poner precio a tu negocio (y cómo evitarlos) | Pymemarket',
        'seo_description': 'Los 5 errores más comunes al poner precio a tu negocio y cómo evitarlos para venderlo o traspasarlo a un precio razonable.',
    },
    'venta-empresa-familiar-sevilla-estrategia-pymemarket': {
        'seo_title': 'Vender un negocio familiar en Sevilla: cómo anunciarlo | Pymemarket',
        'seo_description': 'Cómo preparar el anuncio para vender un negocio familiar en Sevilla: qué contar, qué datos dar y cómo atraer compradores serios.',
    },
}


# Revisión semanal de posiciones (29 dic 2026): /blog/traspaso-de-local-comercial estaba en la posición 16,6
# con 171 impresiones y 0 clics (Search Console, 15-28 dic). «traspaso local»: 480 búsquedas/mes (Planificador, 4 dic).
METAS_BLOG_29DIC = {
    'traspaso-de-local-comercial': {
        'seo_title': 'Traspaso de local: qué es, qué se paga y cómo hacerlo | Pymemarket',
        'seo_description': 'Qué es un traspaso de local, cuánto se paga, si necesitas el permiso del propietario y qué revisar en el alquiler. Con un ejemplo de costes.',
    },
}

# Cada tanda de títulos SEO se aplica una sola vez, con su nombre en blog_migraciones.
TANDAS_METAS_BLOG = [('metas-2026-12-20', METAS_BLOG), ('metas-2026-12-29', METAS_BLOG_29DIC)]


def actualizar_metas_blog(cur):
    for nombre, metas in TANDAS_METAS_BLOG:
        _aplicar_metas_blog(cur, nombre, metas)


def _aplicar_metas_blog(cur, nombre, metas):
    """Aplica una tanda de títulos SEO una sola vez, guardando antes una copia completa de cada artículo."""
    cur.execute("CREATE TABLE IF NOT EXISTS blog_migraciones (nombre TEXT PRIMARY KEY, fecha TIMESTAMPTZ DEFAULT NOW())")
    cur.execute("SELECT 1 FROM blog_migraciones WHERE nombre = %s", (nombre,))
    if cur.fetchone():
        return
    cur.execute("CREATE TABLE IF NOT EXISTS blog_posts_copia AS SELECT * FROM blog_posts WHERE FALSE")
    cur.execute("ALTER TABLE blog_posts_copia ADD COLUMN IF NOT EXISTS copiado_en TIMESTAMPTZ DEFAULT NOW()")
    cur.execute("ALTER TABLE blog_posts_copia ADD COLUMN IF NOT EXISTS motivo TEXT")
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'blog_posts' ORDER BY ordinal_position")
    columnas = ', '.join(c[0] for c in cur.fetchall())
    for slug, nuevo in metas.items():
        cur.execute("SELECT id FROM blog_posts WHERE slug = %s", (slug,))
        fila = cur.fetchone()
        if not fila:
            continue
        cur.execute(f"INSERT INTO blog_posts_copia ({columnas}, motivo) SELECT {columnas}, %s FROM blog_posts WHERE id = %s", (nombre, fila[0]))
        cur.execute("UPDATE blog_posts SET seo_title = %s, seo_description = %s, updated_at = NOW() WHERE id = %s",
                    (nuevo['seo_title'], nuevo['seo_description'], fila[0]))
        print(f"INFO Blog: título SEO actualizado en {slug} (copia en blog_posts_copia).")
    cur.execute("INSERT INTO blog_migraciones (nombre) VALUES (%s)", (nombre,))


def retitular_blog_antiguo(cur):
    """Cambia una sola vez los títulos de los artículos antiguos, guardando antes una copia completa."""
    import html as _html
    cur.execute("CREATE TABLE IF NOT EXISTS blog_migraciones (nombre TEXT PRIMARY KEY, fecha TIMESTAMPTZ DEFAULT NOW())")
    cur.execute("SELECT 1 FROM blog_migraciones WHERE nombre = 'retitular-2026-11-28'")
    if cur.fetchone():
        return
    cur.execute("CREATE TABLE IF NOT EXISTS blog_posts_copia AS SELECT * FROM blog_posts WHERE FALSE")
    cur.execute("ALTER TABLE blog_posts_copia ADD COLUMN IF NOT EXISTS copiado_en TIMESTAMPTZ DEFAULT NOW()")
    cur.execute("ALTER TABLE blog_posts_copia ADD COLUMN IF NOT EXISTS motivo TEXT")
    for slug, nuevo in RETITULAR_BLOG.items():
        cur.execute("SELECT id, title, content FROM blog_posts WHERE slug = %s", (slug,))
        fila = cur.fetchone()
        if not fila:
            continue
        post_id, titulo_viejo, contenido = fila[0], fila[1] or '', fila[2] or ''
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'blog_posts' ORDER BY ordinal_position")
        columnas = ', '.join(c[0] for c in cur.fetchall())
        cur.execute(f"INSERT INTO blog_posts_copia ({columnas}, motivo) SELECT {columnas}, 'retitular-2026-11-28' FROM blog_posts WHERE id = %s", (post_id,))
        # Quita el primer H2 si solo repetía el título antiguo (ya está el H1)
        m = re.search(r'<h2[^>]*>(.*?)</h2>', contenido, re.S | re.I)
        if m and _html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip().lower() == titulo_viejo.strip().lower():
            contenido = contenido[:m.start()] + contenido[m.end():]
        if nuevo['enlace'] not in contenido:
            contenido = contenido.rstrip() + '\n' + nuevo['enlace']
        cur.execute("UPDATE blog_posts SET title = %s, seo_title = %s, seo_description = %s, content = %s, updated_at = NOW() WHERE id = %s",
                    (nuevo['title'], nuevo['seo_title'], nuevo['seo_description'], contenido, post_id))
        print(f"INFO Blog: retitulado {slug} (copia en blog_posts_copia).")
    cur.execute("INSERT INTO blog_migraciones (nombre) VALUES ('retitular-2026-11-28')")


# Anuncios que estaban en «Otros» y pasan a una actividad propia (23 dic 2026).
# Solo cambian actividad y sector, y solo si el anuncio sigue en «Otros» (si el vendedor ya lo cambió, no se toca).
RECOLOCAR_ANUNCIOS = {
    137: ("Servicios a Empresas", "Conserjería y Servicios Auxiliares"),  # Conserjería (Bizkaia)
    138: ("Servicios a Empresas", "Seguridad y Vigilancia"),              # Vigilancia y seguridad (Bizkaia)
    125: ("Servicios a Empresas", "Mantenimiento y Multiservicios"),      # Multiasistencia (Valencia)
    82:  ("Servicios a Empresas", "Limpieza"),                            # Limpieza de prendas y textiles (Asturias)
    48:  ("Servicios a Empresas", "Mantenimiento y Multiservicios"),      # Montaje y mantenimiento de estructuras metálicas (Alicante)
    83:  ("Servicios a Empresas", "Otros servicios a empresas"),          # Copistería e impresión digital (Barcelona)
    124: ("Servicios Profesionales", "Marketing Digital"),                # Agencia de marketing (Alicante)
}
MIGRACION_RECOLOCAR = 'recolocar-servicios-empresas-2026-12-23'


def preparar_anuncios():
    """Aplica RECOLOCAR_ANUNCIOS una sola vez, guardando antes una copia completa de cada anuncio en empresas_copia."""
    if not DATABASE_URL:
        return
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(724002)")  # evita dos ejecuciones a la vez
            cur.execute("CREATE TABLE IF NOT EXISTS anuncios_migraciones (nombre TEXT PRIMARY KEY, fecha TIMESTAMPTZ DEFAULT NOW())")
            cur.execute("SELECT 1 FROM anuncios_migraciones WHERE nombre = %s", (MIGRACION_RECOLOCAR,))
            if cur.fetchone():
                conn.commit()
                return
            cur.execute("CREATE TABLE IF NOT EXISTS empresas_copia AS SELECT * FROM empresas WHERE FALSE")
            cur.execute("ALTER TABLE empresas_copia ADD COLUMN IF NOT EXISTS copiado_en TIMESTAMPTZ DEFAULT NOW()")
            cur.execute("ALTER TABLE empresas_copia ADD COLUMN IF NOT EXISTS motivo TEXT")
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'empresas' ORDER BY ordinal_position")
            columnas = ', '.join(c[0] for c in cur.fetchall())
            for empresa_id, (actividad, sector) in RECOLOCAR_ANUNCIOS.items():
                cur.execute("SELECT actividad FROM empresas WHERE id = %s", (empresa_id,))
                fila = cur.fetchone()
                if not fila or not (fila[0] or '').strip().lower().startswith('otros'):
                    print(f"INFO Anuncios: #{empresa_id} no está en «Otros», se deja como está.")
                    continue
                cur.execute(f"INSERT INTO empresas_copia ({columnas}, motivo) SELECT {columnas}, %s FROM empresas WHERE id = %s",
                            (MIGRACION_RECOLOCAR, empresa_id))
                cur.execute("UPDATE empresas SET actividad = %s, sector = %s WHERE id = %s", (actividad, sector, empresa_id))
                print(f"INFO Anuncios: #{empresa_id} pasa a {actividad} / {sector} (copia en empresas_copia).")
            cur.execute("INSERT INTO anuncios_migraciones (nombre) VALUES (%s)", (MIGRACION_RECOLOCAR,))
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print(f"ERROR Anuncios: no se pudieron recolocar los anuncios: {e}")
    finally:
        if conn:
            conn.close()


def preparar_blog():
    """Añade la columna publish_at si falta e importa los artículos nuevos de content/blog/."""
    if not DATABASE_URL:
        return
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(724001)")  # evita dos importaciones a la vez
            cur.execute("ALTER TABLE blog_posts ADD COLUMN IF NOT EXISTS publish_at TIMESTAMPTZ")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS blog_sincronizados (
                    slug TEXT PRIMARY KEY,
                    post_id INTEGER,
                    fecha TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute("SAVEPOINT retitular")
            try:
                retitular_blog_antiguo(cur)
                enlazar_observatorio_blog(cur)
                actualizar_metas_blog(cur)
                cur.execute("RELEASE SAVEPOINT retitular")
            except Exception as e:
                cur.execute("ROLLBACK TO SAVEPOINT retitular")
                print(f"ERROR Blog: no se pudieron cambiar los títulos antiguos: {e}")
            archivos = sorted(f for f in os.listdir(BLOG_CONTENT_DIR) if f.endswith('.json')) if os.path.isdir(BLOG_CONTENT_DIR) else []
            for nombre in archivos:
                cur.execute("SAVEPOINT articulo")
                try:
                    with open(os.path.join(BLOG_CONTENT_DIR, nombre), encoding='utf-8') as fh:
                        art = json.load(fh)
                    slug = slugify(art.get('slug') or '')
                    if not slug or not art.get('title') or not art.get('content'):
                        print(f"AVISO Blog: {nombre} no tiene título, slug o contenido. Se ignora.")
                        continue
                    cur.execute("SELECT 1 FROM blog_sincronizados WHERE slug = %s", (slug,))
                    if cur.fetchone():
                        continue  # ya importado antes: manda lo que haya en el panel
                    cur.execute("SELECT id FROM blog_posts WHERE slug = %s", (slug,))
                    existente = cur.fetchone()
                    if existente:
                        cur.execute("INSERT INTO blog_sincronizados (slug, post_id) VALUES (%s, %s)", (slug, existente[0]))
                        print(f"AVISO Blog: ya existía un artículo con el slug {slug}. No se toca.")
                        continue
                    publish_at = datetime.fromisoformat(art['publish_at']) if art.get('publish_at') else None
                    imagen = art.get('featured_image') or app.config['DEFAULT_IMAGE_GCS_FILENAME']
                    cur.execute(
                        """INSERT INTO blog_posts (title, slug, content, author, is_published, seo_title, seo_description,
                               featured_image_filename_gcs, featured_image_url, created_at, publish_at)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s) RETURNING id""",
                        (art['title'], slug, art['content'], art.get('author') or 'Pyme Market',
                         art.get('estado') == 'programado', art.get('seo_title'), art.get('seo_description'),
                         imagen, url_imagen_blog(imagen), publish_at)
                    )
                    nuevo_id = cur.fetchone()[0]
                    cur.execute("INSERT INTO blog_sincronizados (slug, post_id) VALUES (%s, %s)", (slug, nuevo_id))
                    print(f"INFO Blog: importado {slug} (id {nuevo_id}, estado {art.get('estado')}).")
                    cur.execute("RELEASE SAVEPOINT articulo")
                except Exception as e:
                    cur.execute("ROLLBACK TO SAVEPOINT articulo")
                    print(f"ERROR Blog: no se pudo importar {nombre}: {e}")
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print(f"ERROR Blog: no se pudo preparar el blog: {e}")
    finally:
        if conn:
            conn.close()


def es_admin():
    return bool(ADMIN_TOKEN) and request.args.get('admin_token') == ADMIN_TOKEN


# 1. RUTA PÚBLICA PARA LA LISTA DEL BLOG (blog_list.html)
@app.route('/blog')
def blog_list():
    posts = [dict(p, fecha=hora_madrid(p.get('publish_at') or p.get('created_at')))
             for p in blog_visibles() if p['slug'] not in REDIRECCIONES_BLOG]
    return render_template('blog_list.html', posts=posts)


# Hashtags que se añaden al final de la descripción en el feed RSS (solo en el feed:
# no cambian la meta description de la web). LinkedIn usa esa descripción al publicar.
HASHTAGS_FEED_BLOG = "#Traspasos #VenderMiNegocio #CompraventaDeNegocios"


# 1b. FEED RSS DEL BLOG (para publicar automáticamente en LinkedIn)
@app.route('/blog/feed.xml')
def blog_feed():
    from xml.sax.saxutils import escape as xml_escape
    from email.utils import format_datetime
    posts = [dict(p, fecha=p.get('publish_at') or p.get('created_at'))
             for p in blog_visibles()[:20] if p['slug'] not in REDIRECCIONES_BLOG]

    def resumen(p):
        texto = (p['seo_description'] or '').strip()
        if not texto:
            texto = re.sub(r'<[^>]+>', ' ', p['content'] or '')
            texto = re.sub(r'\s+', ' ', texto).strip()
            if len(texto) > 155:
                texto = texto[:155].rsplit(' ', 1)[0] + '…'
        return f"{texto}\n\n{HASHTAGS_FEED_BLOG}"

    items = []
    for p in posts:
        url = f"{SITE_URL}/blog/{p['slug']}"
        fecha = format_datetime(p['fecha']) if p['fecha'] and p['fecha'].tzinfo else ''
        imagen = ''
        items.append(f"""    <item>
      <title>{xml_escape(p['title'] or '')}</title>
      <link>{url}</link>
      <guid isPermaLink="true">{url}</guid>
      <pubDate>{fecha}</pubDate>
      <description>{xml_escape(resumen(p))}</description>{imagen}
    </item>""")

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Blog de Pymemarket</title>
    <link>{SITE_URL}/blog</link>
    <atom:link href="{SITE_URL}/blog/feed.xml" rel="self" type="application/rss+xml"/>
    <description>Guías para vender, comprar o traspasar un negocio en España.</description>
    <language>es-ES</language>
    <lastBuildDate>{format_datetime(posts[0]['fecha']) if posts and posts[0]['fecha'] and posts[0]['fecha'].tzinfo else format_datetime(datetime.now().astimezone())}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""
    return Response(xml, content_type='application/rss+xml; charset=UTF-8')


# 2. RUTA PÚBLICA PARA EL DETALLE DEL POST DEL BLOG (blog_post.html)
# Con ?admin_token=... se puede ver la vista previa de un artículo en borrador o programado.
@app.route('/blog/<slug>')
def blog_post(slug):
    if slug in REDIRECCIONES_BLOG:
        return redirect(REDIRECCIONES_BLOG[slug], code=301)
    vista_previa = es_admin()
    if vista_previa:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cur.execute("SELECT * FROM blog_posts WHERE slug = %s", (slug,))
        post = cur.fetchone()
        cur.close()
        conn.close()
    else:
        post = next((p for p in blog_visibles() if p['slug'] == slug), None)

    if post is None:
        return render_template('404.html'), 404

    post = dict(post)
    post['fecha'] = hora_madrid(post.get('publish_at') or post.get('created_at'))
    ahora = datetime.now(post['publish_at'].tzinfo) if post.get('publish_at') else None
    if not post['is_published']:
        post['estado_previa'] = 'Borrador: no se publicará hasta que marques "Publicar" en el panel.'
    elif post.get('publish_at') and post['publish_at'] > ahora:
        post['estado_previa'] = 'Programado para el ' + post['fecha'].strftime('%d-%m-%Y a las %H:%M') + ' (hora de Madrid).'
    else:
        post['estado_previa'] = None
    return render_template('blog_post.html', post=post, vista_previa=vista_previa)

# -------------------------------------------------------------
# INICIO DE LAS RUTAS DE ADMINISTRACIÓN DEL BLOG
# -------------------------------------------------------------

@app.route('/admin/blog') # Renombrada para mayor coherencia con el resto de tus rutas
@admin_required
def admin_blog_list():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    # CONSULTA FINAL: Usa 'is_published' y 'created_at'
    cur.execute("SELECT id, title, slug, author, is_published, created_at, publish_at FROM blog_posts ORDER BY COALESCE(publish_at, created_at) DESC")
    posts = [dict(p, publish_at=hora_madrid(p['publish_at'])) for p in cur.fetchall()]
    cur.close()
    conn.close()
    # Asegúrate de pasar el token si lo necesitas en el template
    token = request.args.get('admin_token') 
    return render_template('admin_blog_list.html', posts=posts, admin_token=token, now_ts=datetime.now().timestamp())


@app.route('/admin/blog/edit', defaults={'post_id': None}, methods=['GET', 'POST']) # Renombrada
@app.route('/admin/blog/edit/<int:post_id>', methods=['GET', 'POST']) # Renombrada
@admin_required
def admin_blog_edit(post_id=None):
    admin_token = request.args.get('admin_token')
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    post = None
    
    if post_id:
        cur.execute("SELECT * FROM blog_posts WHERE id = %s", (post_id,))
        post = cur.fetchone()
        if post:
            post = dict(post, publish_at=hora_madrid(post.get('publish_at')))
        if not post:
            cur.close()
            conn.close()
            flash('Error: Post de blog no encontrado.', 'danger')
            return redirect(url_for('admin_blog_list', admin_token=admin_token))

    if request.method == 'POST':
        # Los datos del formulario deben coincidir con las rutas del admin original
        title = request.form.get('title')
        slug_input = request.form.get('slug')
        # CORRECCIÓN CRÍTICA: Usa 'content'
        content = request.form.get('content') 
        author = request.form.get('author')
        # Usa 'is_published' en la lógica
        is_published = 'is_published' in request.form 
        seo_title = request.form.get('seo_title')
        seo_description = request.form.get('seo_description')
        # Fecha de publicación (hora de Madrid). Vacía = se publica en cuanto se marque "Publicar".
        publish_at = None
        publish_at_txt = (request.form.get('publish_at') or '').strip()
        if publish_at_txt:
            try:
                publish_at = datetime.strptime(publish_at_txt, '%Y-%m-%dT%H:%M')
                if TZ_MADRID:
                    publish_at = publish_at.replace(tzinfo=TZ_MADRID)
            except ValueError:
                flash('La fecha de publicación no es válida. Se ha dejado vacía.', 'warning')

        # Lógica de slug: usar el input si existe, sino generarlo del título
        slug = slugify(slug_input) if slug_input else slugify(title)
        
        # ... (La lógica de subida y eliminación de imagen debe ir aquí, usando los campos del admin original) ...
        # Copiando la lógica de imagen del admin original para ser consistente
        
        imagen_subida = request.files.get('featured_image')
        remove_image = 'remove_image' in request.form

        # Inicializar imagen_filename_gcs con el valor existente o por defecto
        featured_image_filename_gcs = post['featured_image_filename_gcs'] if post and post['featured_image_filename_gcs'] else app.config.get('DEFAULT_IMAGE_GCS_FILENAME')
        
        if remove_image:
            if featured_image_filename_gcs and featured_image_filename_gcs != app.config.get('DEFAULT_IMAGE_GCS_FILENAME') and not featured_image_filename_gcs.startswith('static/'):
                delete_from_gcs(featured_image_filename_gcs)
            featured_image_filename_gcs = app.config.get('DEFAULT_IMAGE_GCS_FILENAME')
        elif imagen_subida and imagen_subida.filename: # Si se sube una nueva imagen
            if featured_image_filename_gcs and featured_image_filename_gcs != app.config.get('DEFAULT_IMAGE_GCS_FILENAME') and not featured_image_filename_gcs.startswith('static/'):
                delete_from_gcs(featured_image_filename_gcs) # Eliminar la antigua si no es la por defecto

            if allowed_file(imagen_subida.filename):
                filename_secure = secure_filename(imagen_subida.filename)
                unique_filename = str(uuid.uuid4()) + os.path.splitext(filename_secure)[1]
                new_filename_gcs = upload_to_gcs(imagen_subida, unique_filename)
                if new_filename_gcs:
                    featured_image_filename_gcs = new_filename_gcs
                else:
                    flash('No se pudo subir la nueva imagen destacada a Google Cloud Storage. Se mantendrá la imagen anterior o por defecto.', 'warning')
            else:
                flash('Tipo de archivo de imagen no permitido.', 'danger')
        
        featured_image_url = url_imagen_blog(featured_image_filename_gcs)
        # ... (Fin de la lógica de imagen) ...

        errores = []
        if not title or not slug or not content:
            errores.append('Título, slug y contenido son obligatorios.')
        
        if errores:
            for error in errores:
                flash(error, 'danger')
            cur.close()
            conn.close()
            return render_template('admin_blog_edit.html', post=post, admin_token=admin_token, default_image=app.config.get('DEFAULT_IMAGE_GCS_FILENAME'))

        try:
            if post_id:
                # UPDATE FINAL: Usa 'content', 'is_published' y 'updated_at'
                cur.execute(
                    """UPDATE blog_posts SET
                    title = %s, slug = %s, content = %s, author = %s, is_published = %s,
                    seo_title = %s, seo_description = %s,
                    featured_image_filename_gcs = %s, featured_image_url = %s,
                    publish_at = %s, updated_at = NOW()
                    WHERE id = %s
                    """,
                    (title, slug, content, author, is_published, seo_title, seo_description, featured_image_filename_gcs, featured_image_url, publish_at, post_id)
                )
                flash('Post de blog actualizado con éxito.', 'success')
            else:
                # INSERT FINAL: Usa 'content', 'is_published' y 'created_at'
                cur.execute(
                    """INSERT INTO blog_posts (title, slug, content, author, is_published, seo_title, seo_description, featured_image_filename_gcs, featured_image_url, created_at, publish_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s) RETURNING id
                    """,
                    (title, slug, content, author, is_published, seo_title, seo_description, featured_image_filename_gcs, featured_image_url, publish_at)
                )
                new_id = cur.fetchone()[0]
                flash('Nuevo post de blog creado con éxito.', 'success')
                conn.commit()
                if is_published and (not publish_at or publish_at <= datetime.now(publish_at.tzinfo)):
                    avisar_indexnow(f'/blog/{slug}', '/blog')
                cur.close()
                conn.close()
                return redirect(url_for('admin_blog_edit', post_id=new_id, admin_token=admin_token))
                
            conn.commit()
            if is_published and (not publish_at or publish_at <= datetime.now(publish_at.tzinfo)):
                avisar_indexnow(f'/blog/{slug}', '/blog')
            
        except psycopg2.IntegrityError as e:
            conn.rollback()
            flash('Error: El slug ya existe. Por favor, usa uno diferente.', 'danger')
        except Exception as e:
            conn.rollback()
            flash(f'Error al guardar el post: {e}', 'danger')
        finally:
            cur.close()
            conn.close()
            
        return redirect(url_for('admin_blog_list', admin_token=admin_token)) # Redirige después de UPDATE

    # Si es una solicitud GET
    cur.close()
    conn.close()
    return render_template('admin_blog_edit.html', post=post, admin_token=admin_token, default_image=app.config.get('DEFAULT_IMAGE_GCS_FILENAME'))


@app.route('/admin/blog/delete/<int:post_id>', methods=['POST']) # Renombrada
@admin_required
def admin_blog_delete(post_id):
    admin_token = request.form.get('admin_token')
    conn = get_db_connection()
    cur = None
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        # Recuperar el nombre del archivo de imagen antes de eliminar el post
        cur.execute("SELECT title, featured_image_filename_gcs FROM blog_posts WHERE id = %s", (post_id,))
        post_data = cur.fetchone()
        
        if not post_data:
            flash('Error: Post de blog no encontrado.', 'danger')
            return redirect(url_for('admin_blog_list', admin_token=admin_token))

        post_image_filename = post_data['featured_image_filename_gcs']
        titulo_post = post_data['title'] 
        
        cur.execute("DELETE FROM blog_posts WHERE id = %s", (post_id,))
        conn.commit()

        # Si el post tenía una imagen y no era la por defecto, la eliminamos de GCS
        if post_image_filename and post_image_filename != app.config.get('DEFAULT_IMAGE_GCS_FILENAME') and not post_image_filename.startswith('static/'):
            delete_from_gcs(post_image_filename)

        flash(f'El post "{titulo_post}" ha sido ELIMINADO permanentemente.', 'success')

    except Exception as e:
        if conn:
            conn.rollback()
        flash(f'Error al eliminar el post: {e}', 'danger')
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

    return redirect(url_for('admin_blog_list', admin_token=admin_token))

# -------------------------------------------------------------
# FIN DE LAS RUTAS DE ADMINISTRACIÓN DEL BLOG
# -------------------------------------------------------------
    
@app.route('/quienes-somos')
def quienes_somos():
    return render_template('quienes_somos.html')


@app.route('/politica-cookies')
def politica_cookies():
    """Ruta para la Política de Cookies."""
    # Renderizarás una plantilla que tienes que crear
    return render_template('politica_cookies.html')
    
# Estudio de ahorros eliminado: redirección permanente para no perder enlaces ni posicionamiento
@app.route('/estudio-ahorros')
def estudio_ahorros_retirado():
    return redirect(url_for('index'), code=301)

# Ruta para la página de Contacto
@app.route('/contacto', methods=['GET', 'POST'])
def contacto():
    """Ruta para la página de Contacto. Con ?busco=negocio muestra el formulario de comprador
    (qué negocio busca y en qué provincia), al que lleva el botón «Quiero comprar un negocio»."""
    comprador = (request.values.get('busco') == 'negocio')
    if request.method == 'POST':
        nombre = (request.form.get('nombre') or '').strip()
        email = (request.form.get('email') or '').strip()
        mensaje = (request.form.get('mensaje') or '').strip()
        if comprador:
            negocio_buscado = (request.form.get('negocio_buscado') or '').strip()[:200]
            provincia_buscada = (request.form.get('provincia_buscada') or '').strip()
            if provincia_buscada and provincia_buscada not in PROVINCIAS_ESPANA:
                provincia_buscada = ''
            provincia_buscada = provincia_buscada or 'Cualquier provincia'
            presupuesto = (request.form.get('presupuesto') or '').strip()[:100]
            telefono = ''.join(c for c in (request.form.get('telefono') or '') if c.isdigit())
            if telefono.startswith('34') and len(telefono) == 11:
                telefono = telefono[2:]
            if not nombre or '@' not in email or len(telefono) != 9 or not negocio_buscado:
                flash('Por favor, indica tu nombre, un email válido, un teléfono de 9 cifras y qué tipo de negocio buscas.', 'danger')
            elif (filtro := filtro_antispam(nombre, email, f"{negocio_buscado}\n{presupuesto}\n{mensaje}"))[0]:
                flash('¡Gracias! Hemos recibido lo que buscas y te escribiremos con los negocios que encajen.', 'success')
                return redirect(url_for('contacto', busco='negocio'))
            else:
                resumen = f"Busca: {negocio_buscado}\nProvincia: {provincia_buscada}"
                if presupuesto:
                    resumen += f"\nPresupuesto: {presupuesto}"
                if mensaje:
                    resumen += f"\n\n{mensaje}"
                campos = [("Qué negocio busca", negocio_buscado), ("Provincia", provincia_buscada)]
                if presupuesto:
                    campos.append(("Presupuesto", presupuesto))
                if procesar_solicitud('comprador', 'Nuevo comprador: busca un negocio', nombre, email,
                                      telefono=telefono, mensaje=resumen, campos_extra=campos,
                                      posible_spam=filtro[1]):
                    flash('¡Gracias! Hemos recibido lo que buscas y te escribiremos con los negocios que encajen.', 'success')
                    return redirect(url_for('contacto', busco='negocio'))
                flash('No hemos podido enviar tu mensaje. Por favor, inténtalo de nuevo más tarde.', 'danger')
        elif not nombre or not mensaje or '@' not in email:
            flash('Por favor, completa nombre, un email válido y el mensaje.', 'danger')
        elif (filtro := filtro_antispam(nombre, email, mensaje))[0]:
            flash('¡Gracias! Hemos recibido tu mensaje y te responderemos lo antes posible.', 'success')
            return redirect(url_for('contacto'))
        elif procesar_solicitud('contacto', 'Nuevo mensaje desde el formulario de contacto', nombre, email, mensaje=mensaje,
                                posible_spam=filtro[1]):
            flash('¡Gracias! Hemos recibido tu mensaje y te responderemos lo antes posible.', 'success')
            return redirect(url_for('contacto'))
        else:
            flash('No hemos podido enviar tu mensaje. Por favor, inténtalo de nuevo más tarde.', 'danger')
    return render_template('contacto.html', comprador=comprador, provincias=PROVINCIAS_ESPANA)

@app.errorhandler(404)
def pagina_no_encontrada(e):
    return render_template('404.html'), 404

# Ruta para el Aviso Legal
@app.route('/nota-legal/condiciones.pdf')
def condiciones_pdf():
    """Condiciones vigentes en PDF, para guardarlas o imprimirlas antes de contratar (art. 27.4 LSSI)."""
    return Response(condiciones_pdf_bytes(), mimetype='application/pdf',
                    headers={'Content-Disposition': 'attachment; filename="Condiciones-Pymemarket.pdf"'})


@app.route('/nota-legal')
def nota_legal():
    """Ruta para el Aviso Legal y Condiciones de Uso."""
    # Renderizarás una plantilla que tienes que crear
    return render_template('nota_legal.html')

# Ruta para la Política de Privacidad
@app.route('/politica-privacidad')
def politica_privacidad():
    """Ruta para la Política de Privacidad."""
    # Renderizarás una plantilla que tienes que crear
    return render_template('politica_privacidad.html')


# Ruta de administración (necesita un token para ser accesible)
@app.route('/admin')
@admin_required # Protege la ruta con el decorador
def admin():
    token = request.args.get('admin_token') # El token se pasa como argumento, pero Flask lo obtiene del request
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor) # Usar DictCursor
    cur.execute("SELECT * FROM empresas ORDER BY id DESC") # Ordena por ID para ver los más recientes primero
    empresas = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin.html', empresas=empresas, admin_token=token, uso_calc=resumen_uso_calculadora(),
                           escaparate_id=leer_escaparate_id())


# Ruta para CAMBIAR EL ESTADO (Activar/Desactivar) de un anuncio desde el panel de administración
@app.route('/admin/toggle_active/<int:empresa_id>', methods=['POST'])
@admin_required
def admin_toggle_active(empresa_id):
    conn = None
    cur = None
    admin_token = request.args.get('admin_token') # Necesario para redireccionar

    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

        # 1. Obtener el estado actual
        cur.execute("SELECT active, nombre FROM empresas WHERE id = %s", (empresa_id,))
        empresa = cur.fetchone()

        if not empresa:
            flash('Error: Anuncio no encontrado.', 'danger')
            return redirect(url_for('admin', admin_token=admin_token))

        new_status = not empresa['active'] # Cambiar el estado
        
        # 2. Actualizar el estado en la base de datos
        cur.execute("UPDATE empresas SET active = %s WHERE id = %s", (new_status, empresa_id))
        conn.commit()
        avisar_indexnow(f'/negocio/{empresa_id}', '/')

        status_text = "activado" if new_status else "desactivado"
        flash(f'El anuncio "{empresa["nombre"]}" ha sido {status_text} con éxito.', 'success')

    except Exception as e:
        if conn:
            conn.rollback()
        flash(f'Error al cambiar el estado: {e}', 'danger')
        print(f"ERROR Admin Toggle: Error al cambiar estado del negocio {empresa_id}: {e}")
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

    return redirect(url_for('admin', admin_token=admin_token))


# Ruta para ELIMINAR un anuncio desde el panel de administración
@app.route('/admin/delete_ad/<int:empresa_id>', methods=['POST'])
@admin_required
def admin_delete_ad(empresa_id):
    conn = None
    cur = None
    admin_token = request.args.get('admin_token')

    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

        # 1. Obtener el nombre de la imagen para eliminarla
        cur.execute("SELECT nombre, imagen_filename_gcs FROM empresas WHERE id = %s", (empresa_id,))
        empresa = cur.fetchone()

        if not empresa:
            flash('Error: Anuncio no encontrado.', 'danger')
            return redirect(url_for('admin', admin_token=admin_token))
        
        imagen_filename_gcs = empresa['imagen_filename_gcs']
        nombre_empresa = empresa['nombre']

        # 2. Eliminar la imagen de GCS (si no es la por defecto)
        if imagen_filename_gcs and imagen_filename_gcs != app.config['DEFAULT_IMAGE_GCS_FILENAME']:
            delete_from_gcs(imagen_filename_gcs)
            
        # 3. Eliminar la entrada de la base de datos
        cur.execute("DELETE FROM empresas WHERE id = %s", (empresa_id,))
        conn.commit()
        avisar_indexnow(f'/negocio/{empresa_id}', '/')

        flash(f'El anuncio "{nombre_empresa}" ha sido ELIMINADO permanentemente.', 'success')

    except Exception as e:
        if conn:
            conn.rollback()
        flash(f'Error al eliminar el anuncio: {e}', 'danger')
        print(f"ERROR Admin Delete: Error al eliminar el negocio {empresa_id}: {e}")
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

    return redirect(url_for('admin', admin_token=admin_token))


# ---------------------------------------------------------------
# ESCAPARATE DE LA PORTADA: anuncio destacado elegido desde el panel
# ---------------------------------------------------------------
# Se guarda en la tabla ajustes (clave 'escaparate_id'). Sin anuncio elegido, o si el
# elegido está desactivado o se ha borrado, el escaparate muestra el último publicado.
def leer_escaparate_id():
    if not DATABASE_URL:
        return None
    try:
        return datos_publicos()['escaparate_id']
    except Exception as e:
        print(f"ERROR Escaparate: no se pudo leer el anuncio destacado: {e}")
        return None


@app.route('/admin/escaparate', methods=['POST'])
@admin_required
def admin_escaparate():
    admin_token = request.args.get('admin_token')
    empresa_id = request.form.get('empresa_id', type=int)
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT)")
            if empresa_id:
                cur.execute("INSERT INTO ajustes (clave, valor) VALUES ('escaparate_id', %s) "
                            "ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor", (str(empresa_id),))
                mensaje = f'El anuncio #{empresa_id} ocupa ahora el escaparate de la portada.'
            else:
                cur.execute("DELETE FROM ajustes WHERE clave = 'escaparate_id'")
                mensaje = 'Escaparate sin anuncio elegido: vuelve a mostrar el último publicado.'
        conn.commit()
        flash(mensaje, 'success')
    except Exception as e:
        if conn:
            conn.rollback()
        flash(f'Error al cambiar el escaparate: {e}', 'danger')
        print(f"ERROR Escaparate: {e}")
    finally:
        if conn:
            conn.close()
    return redirect(url_for('admin', admin_token=admin_token))



# --- Caché: invalidar tras cualquier cambio hecho desde la web ---
# Cualquier POST que acabe bien (publicar, editar, retirar, panel de administración, blog...)
# marca la caché como caducada, así el cambio se ve en la siguiente visita. Se excluyen los
# formularios que no cambian lo que muestran las páginas públicas.
ENDPOINTS_SIN_INVALIDAR = {'calculadora_uso', 'detalle', 'contacto', 'static'}


@app.after_request
def invalidar_cache_tras_cambios(response):
    if (request.method not in ('GET', 'HEAD', 'OPTIONS') and response.status_code < 400
            and request.endpoint not in ENDPOINTS_SIN_INVALIDAR):
        cache_bd.invalidar()
    return response


# --- Respaldo de los datos públicos en Google Cloud Storage ---
# Si la web arranca cuando la base de datos no responde, muestra la última copia guardada.
# Solo contiene lo que ya se ve en la web (sin correos, teléfonos ni tokens de edición).
def _guardar_respaldo_gcs(datos):
    if not storage_client or not CLOUD_STORAGE_BUCKET:
        return
    publicos = dict(datos.get('publicos') or {})
    if not publicos:
        return
    publicos['blog'] = [p for p in publicos.get('blog', []) if _post_visible(p)]  # nada programado antes de hora
    blob = storage_client.bucket(CLOUD_STORAGE_BUCKET).blob(RESPALDO_GCS)
    blob.cache_control = 'no-store'
    blob.upload_from_string(cache_bd.a_json({'publicos': publicos}), content_type='application/json')


def _leer_respaldo_gcs():
    if not storage_client or not CLOUD_STORAGE_BUCKET:
        return None
    blob = storage_client.bucket(CLOUD_STORAGE_BUCKET).blob(RESPALDO_GCS)
    return cache_bd.desde_json(blob.download_as_text())


cache_bd.configurar_respaldo(_guardar_respaldo_gcs, _leer_respaldo_gcs)

# Prepara el blog al arrancar (columna de programación e importación de content/blog/)
preparar_blog()
preparar_anuncios()
cache_bd.invalidar()  # lo importado o cambiado al arrancar se ve ya en todos los procesos

if __name__ == '__main__':
    # Usar el puerto proporcionado por Render o el 5000 por defecto
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
