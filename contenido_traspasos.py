# -*- coding: utf-8 -*-
"""Textos de la guía de traspasos (/traspaso-de-negocios) y de las páginas de
traspasos por actividad (/traspasos/<slug>).

Cada página de actividad agrupa uno o varios valores del campo «sector» de los
anuncios. Las cifras (número de anuncios y precios) las calcula la plantilla.
Para añadir una actividad nueva basta con añadir su entrada aquí; si no tiene
anuncios activos, la página sale con noindex y no entra en el sitemap.
"""

CALC = '/calculadora-valorar-negocio'
PUBLICAR = '/publicar'
GUIA = '/traspaso-de-negocios'
CUANTO_PEDIR = '/blog/cuanto-pedir-por-un-traspaso'
AC_VENTA = 'https://acpartners.es/service/venta-empresas/'
AC_VALORACION = 'https://acpartners.es/service/valoracion-de-empresas/'


def _faq(preguntas):
    html = '<h2 class="h4 mt-4">Preguntas frecuentes</h2>'
    for pregunta, respuesta in preguntas:
        html += f'<h3 class="h6 mt-3 mb-1">{pregunta}</h3><p>{respuesta}</p>'
    return html


def _ac(url, texto):
    return f'<a href="{url}" target="_blank" rel="noopener">{texto}</a>'


# ---------------------------------------------------------------
# GUÍA: /traspaso-de-negocios
# ---------------------------------------------------------------
GUIA_SEO = {
    'title': 'Traspaso de negocios: qué es, cómo hacerlo y traspasos en venta | Pymemarket',
    'description': ('Qué incluye un traspaso de negocio, cómo hacerlo paso a paso, qué revisar del local, el contrato, '
                    'los impuestos y los trabajadores. Y traspasos en venta en toda España.'),
    'h1': 'Traspaso de negocios: guía completa y traspasos en venta',
    'intro': ('Un <strong>traspaso de negocio</strong> es la venta de un negocio que ya funciona, con su local, sus '
              'instalaciones y su clientela, para que otra persona siga con él. Debajo tienes los últimos traspasos '
              'publicados y, a continuación, la guía para hacerlo bien.'),
    'breadcrumb': 'Traspaso de negocios',
}

GUIA_TITULO = 'Guía del traspaso de negocios'

GUIA_TEXTO = (
    '<p>El traspaso es la forma más habitual de comprar o vender un bar, una peluquería, una tienda o un taller en España. '
    'En esta guía verás qué incluye, cómo se hace paso a paso y qué revisar antes de firmar.</p>'
    '<div class="card bg-light border-0 p-3 my-3"><p class="fw-bold mb-2">En resumen</p><ul class="mb-0">'
    '<li>Se traspasa el negocio en marcha: local en alquiler, instalaciones, mobiliario, existencias y clientela.</li>'
    '<li>El contrato del local manda. Si no dice otra cosa, la ley permite ceder el alquiler de un local de negocio sin '
    'permiso del propietario, avisándole en un mes, y este puede subir la renta un 20 %.</li>'
    '<li>El comprador hereda los contratos de los trabajadores y puede responder de deudas fiscales y laborales '
    'anteriores: hay que pedir certificados antes de firmar.</li>'
    '<li>Un traspaso que incluye todo lo necesario para seguir con la actividad no lleva IVA. Si solo se cede el local, '
    'lleva un 21 %.</li></ul></div>'

    '<h3 class="h4 mt-4">¿Qué es un traspaso de negocio?</h3>'
    '<p>En el lenguaje de la calle, traspasar es vender un negocio en funcionamiento a cambio de un precio, llamado también '
    '«traspaso». El comprador no paga solo por las cosas: paga por entrar en un negocio que ya tiene clientes, ventas y '
    'permisos, y ahorrarse empezar de cero.</p>'
    '<p>En la ley, la palabra «traspaso» ya casi no aparece. Lo que hay es una compraventa de negocio y, si el local es de '
    'alquiler, una cesión del contrato de arrendamiento. Por eso conviene separar las dos cosas al negociar.</p>'

    '<h3 class="h4 mt-4">¿Qué incluye un traspaso?</h3>'
    '<p>Cada traspaso es distinto, así que lo que entra en el precio debe quedar por escrito. Lo habitual es:</p><ul>'
    '<li><strong>El local:</strong> el derecho a seguir en él como inquilino. Si el local es propio, se vende o se alquila aparte.</li>'
    '<li><strong>Instalaciones y mobiliario:</strong> cocina, cámaras, sillones, maquinaria, decoración.</li>'
    '<li><strong>Existencias:</strong> la mercancía del almacén, que suele contarse el día de la entrega.</li>'
    '<li><strong>Clientela y nombre comercial:</strong> el fondo de comercio, a menudo la parte más discutida del precio.</li>'
    '<li><strong>Licencia de actividad y contratos:</strong> suministros, proveedores y, si los hay, trabajadores.</li></ul>'
    '<p>Las deudas del vendedor no deberían entrar. Pero, como verás más abajo, algunas pueden pasar al comprador si no se '
    'toman precauciones.</p>'

    '<h3 class="h4 mt-4">Cómo traspasar tu negocio paso a paso</h3><ol>'
    '<li><strong>Reúne los papeles:</strong> cuentas o declaraciones de los dos últimos años, contrato del local, licencia, '
    'inventario y contratos de trabajo.</li>'
    '<li><strong>Lee tu contrato de alquiler:</strong> mira si prohíbe la cesión, si exige permiso del propietario o si fija '
    'otra subida de renta.</li>'
    f'<li><strong>Pon precio:</strong> parte del beneficio real, no de la facturación. Te ayudan nuestra '
    f'<a href="{CALC}">calculadora para valorar tu negocio</a> y la guía <a href="{CUANTO_PEDIR}">cuánto pedir por un traspaso</a>.</li>'
    f'<li><strong>Publica el anuncio:</strong> con fotos, facturación y precio. En Pymemarket <a href="{PUBLICAR}">publicar es '
    'gratis</a> y puedes no poner el nombre del negocio.</li>'
    '<li><strong>Filtra a los interesados:</strong> pide una carta de intenciones antes de enseñar las cuentas completas y '
    'firma un acuerdo de confidencialidad.</li>'
    '<li><strong>Firma un contrato de reserva o arras</strong> cuando haya acuerdo en precio, con fecha límite para el contrato final.</li>'
    '<li><strong>Firma el contrato de traspaso</strong> y notifica la cesión al propietario del local en el plazo de un mes.</li>'
    '<li><strong>Haz los cambios de titularidad:</strong> licencia, suministros, seguros y altas de los trabajadores.</li></ol>'
    '<p>Si tu empresa tiene una estructura mayor (varios centros, equipo directivo, sociedad con inmuebles) y prefieres que un '
    f'profesional lleve la venta, {_ac(AC_VENTA, "AC Partners se encarga de la intermediación en la venta de empresas")}, '
    'con la valoración y la negociación.</p>'

    '<h3 class="h4 mt-4">Cómo comprar un traspaso: qué revisar</h3>'
    '<p>Antes de pagar nada, comprueba:</p><ul>'
    '<li><strong>Las cuentas reales:</strong> declaraciones de IVA y de renta o impuesto de sociedades de dos o tres años. '
    'Las ventas que no se pueden demostrar no deberían pagarse.</li>'
    '<li><strong>El contrato del local:</strong> años que quedan, renta, subidas pactadas y si el propietario puede oponerse a la cesión.</li>'
    '<li><strong>La licencia:</strong> que cubre la actividad que vas a hacer y que el local cumple la normativa actual. '
    'En hostelería, revisa también la terraza.</li>'
    '<li><strong>El estado de las instalaciones:</strong> pide revisiones y facturas de lo importante (cocina, frío, climatización).</li>'
    '<li><strong>Los trabajadores:</strong> lista, antigüedad, salarios y si hay reclamaciones abiertas.</li>'
    '<li><strong>Las deudas:</strong> pide el certificado de Hacienda (lo explicamos abajo) y el de la Seguridad Social.</li></ul>'

    '<h3 class="h4 mt-4">El local: la cesión del contrato de alquiler</h3>'
    '<p>La <a href="https://www.boe.es/eli/es/l/1994/11/24/29/con" target="_blank" rel="noopener">Ley de Arrendamientos Urbanos</a> '
    '(artículo 32) permite al inquilino de un local donde se ejerce una actividad empresarial ceder el contrato sin '
    'consentimiento del propietario. A cambio, el propietario puede subir la renta un 20 %, y la cesión debe notificarse de '
    'forma fehaciente (por burofax, por ejemplo) en el plazo de un mes desde que se acuerde.</p>'
    '<p>Esa es la regla si el contrato no dice otra cosa. En los alquileres de local se puede pactar lo contrario, y muchos '
    'contratos prohíben la cesión o exigen permiso. Por eso lo primero es leer el contrato y, si hace falta, negociar con el '
    'propietario un contrato nuevo para el comprador.</p>'

    '<h3 class="h4 mt-4">Contrato de traspaso de negocio: qué debe recoger</h3>'
    '<p>No hay un modelo oficial, pero un buen contrato de traspaso incluye:</p><ul>'
    '<li>Quién vende y quién compra, y qué negocio se traspasa.</li>'
    '<li>El inventario de todo lo que entra en el precio y su estado.</li>'
    '<li>El precio, cómo se paga y qué parte se retiene hasta la entrega.</li>'
    '<li>La cesión del contrato de alquiler y la fecha de la notificación al propietario.</li>'
    '<li>Qué pasa con los trabajadores.</li>'
    '<li>Que el vendedor responde de las deudas anteriores a la entrega.</li>'
    '<li>Un compromiso de no competencia del vendedor por un tiempo y en una zona.</li>'
    '<li>La fecha de entrega de llaves y el recuento de existencias ese día.</li></ul>'
    '<p>Para un traspaso con trabajadores o un local con contrato complicado, que lo revise un abogado antes de firmar.</p>'

    '<h3 class="h4 mt-4">Impuestos de un traspaso: IVA y ganancia</h3><ul>'
    '<li><strong>IVA:</strong> según la <a href="https://sede.agenciatributaria.gob.es/Sede/empresarios-individuales-profesionales/'
    'impuesto-sobre-valor-anadido/transmision-negocio.html" target="_blank" rel="noopener">Agencia Tributaria</a>, si se '
    'transmite el negocio con los elementos que le permiten funcionar por sí mismo (mobiliario, existencias, clientes, '
    'personal), la operación no lleva IVA. Si solo se cede el local, es un servicio con un IVA del 21 %.</li>'
    '<li><strong>Vendedor:</strong> el beneficio que obtiene tributa en su IRPF o en el Impuesto sobre Sociedades, según '
    'venda como autónomo o como empresa.</li>'
    '<li><strong>Comprador:</strong> si la operación no lleva IVA, su asesor debe confirmar si algún elemento tributa por '
    'otro impuesto, como Transmisiones Patrimoniales.</li></ul>'
    '<p>Cada caso cambia, así que pide a tu asesor que revise la operación antes de firmar.</p>'

    '<h3 class="h4 mt-4">Trabajadores, licencia y deudas</h3><ul>'
    '<li><strong>Trabajadores:</strong> en un traspaso, el comprador se subroga en los contratos, con su antigüedad. El '
    'Estatuto de los Trabajadores hace responder a vendedor y comprador, juntos, de las deudas laborales anteriores durante tres años.</li>'
    '<li><strong>Licencia de actividad:</strong> se pide el cambio de titularidad en el ayuntamiento. Suele bastar una '
    'comunicación, pero si el local no cumple la normativa actual pueden pedir obras.</li>'
    '<li><strong>Deudas con Hacienda:</strong> quien compra una actividad puede responder de las deudas fiscales del anterior '
    'titular. Para evitarlo, el comprador pide a la Agencia Tributaria, con el permiso del vendedor y antes de la compra, un '
    '<a href="https://sede.agenciatributaria.gob.es/Sede/procedimientos/RA17.shtml" target="_blank" rel="noopener">certificado '
    'de deudas</a>. Si sale sin deudas, o Hacienda no lo emite en tres meses, el comprador queda libre de esa responsabilidad.</li></ul>'

    '<h3 class="h4 mt-4">¿Cuánto pedir o pagar por un traspaso?</h3>'
    '<p>El precio parte de lo que el negocio deja cada año a quien lo lleva, más el valor actual de instalaciones y '
    'existencias, ajustado por el contrato del local. Lo explicamos con un ejemplo en '
    f'<a href="{CUANTO_PEDIR}">cuánto pedir por un traspaso</a>. Para una primera cifra, usa la '
    f'<a href="{CALC}">calculadora gratuita de Pymemarket</a>.</p>'
    '<p>Si necesitas una valoración firmada por un experto, por ejemplo para un socio, un banco o un juzgado, '
    f'{_ac(AC_VALORACION, "AC Partners hace valoraciones de empresas")}.</p>'

    + _faq([
        ('¿Hace falta permiso del propietario para traspasar un local?',
         'Por ley, no, si el contrato no dice otra cosa: basta con notificárselo en un mes, y puede subir la renta un 20 %. '
         'Muchos contratos, sin embargo, exigen su permiso.'),
        ('¿El traspaso lleva IVA?',
         'No, si se transmite el negocio completo para seguir funcionando. Si solo se cede el local, sí: un 21 %.'),
        ('¿Qué pasa con los trabajadores en un traspaso?',
         'Pasan al comprador con sus mismas condiciones y antigüedad.'),
        ('¿Cómo evito heredar deudas del negocio?',
         'Pide antes de la compra el certificado de deudas de Hacienda y el de la Seguridad Social, y deja en el contrato '
         'que el vendedor responde de lo anterior.'),
        ('¿Dónde anuncio mi traspaso?',
         f'En Pymemarket <a href="{PUBLICAR}">publicar el anuncio</a> es gratis.'),
    ])
)


# ---------------------------------------------------------------
# PÁGINAS DE TRASPASOS POR ACTIVIDAD: /traspasos/<slug>
# ---------------------------------------------------------------
TRASPASOS_ACTIVIDAD = {
    'bar-cafeteria': {
        'nombre': 'Bares y cafeterías',
        'sectores': ['Bares y Cafeterías'],
        'title': 'Traspaso de bares y cafeterías en venta | Pymemarket',
        'description': ('Traspasos de bares y cafeterías en toda España: precio, facturación y contacto directo con el '
                        'vendedor. Qué revisar antes de comprar un bar en traspaso.'),
        'h1': 'Traspaso de bares y cafeterías',
        'intro': ('Bares y cafeterías en <strong>traspaso</strong> y en venta en toda España. Compara precio y facturación '
                  'y contacta con el vendedor. ¿Tienes un bar? Publica tu traspaso gratis.'),
        'lugar': 'de bares y cafeterías',
        'titulo': 'Qué mirar antes de coger un bar en traspaso',
        'texto': (
            '<p>El bar es el traspaso más buscado de España, sobre todo en Barcelona, Zaragoza, Valencia, Madrid y Sevilla. '
            'Muchos compradores prefieren un bar funcionando porque ya tiene licencia, salida de humos, cocina y clientes de '
            'barrio, que son lo más caro y lento de conseguir desde cero.</p>'
            '<p>Antes de hacer una oferta, pide las ventas de al menos dos años y, si es posible, mes a mes: un bar de '
            'oficinas cae en agosto y uno de playa en invierno. Comprueba que la licencia cubre lo que quieres hacer (no es lo '
            'mismo una cafetería que un bar con música o con cocina), que la terraza tiene autorización municipal y cuántos '
            'años quedan de contrato del local. Revisa también la cafetera, las cámaras y la campana: son las averías más caras.</p>'
            f'<p>Si vendes, lee nuestra <a href="{GUIA}">guía del traspaso de negocios</a> y calcula una cifra de partida con la '
            f'<a href="{CALC}">calculadora para valorar tu negocio</a>.</p>'
            + _faq([
                ('¿Qué licencia necesita un bar para traspasarse?',
                 'La licencia de actividad del local, que se cambia de titular en el ayuntamiento. Comprueba que su tipo '
                 '(cafetería, bar, bar con cocina, con música) coincide con lo que vas a hacer.'),
                ('¿Cuánto se paga por el traspaso de un bar?',
                 f'Depende sobre todo del beneficio real y del contrato del local. Lo explicamos con un ejemplo en '
                 f'<a href="{CUANTO_PEDIR}">cuánto pedir por un traspaso</a>.'),
                ('¿Puedo anunciar mi bar sin que lo sepan los clientes?',
                 f'Sí. <a href="{PUBLICAR}">Al publicar</a> puedes no poner el nombre; los interesados nos escriben a nosotros.'),
            ])
        ),
    },
    'restaurante': {
        'nombre': 'Restaurantes',
        'sectores': ['Restaurantes'],
        'title': 'Traspaso de restaurantes en venta | Pymemarket',
        'description': ('Restaurantes en traspaso y en venta en toda España: precio, facturación y contacto con el vendedor. '
                        'Qué revisar de la cocina, la licencia y el local.'),
        'h1': 'Traspaso de restaurantes',
        'intro': ('Restaurantes en <strong>traspaso</strong> y en venta en toda España. Compara precio y facturación y '
                  'contacta con el vendedor. ¿Tienes un restaurante? Publica tu traspaso gratis.'),
        'lugar': 'de restaurantes',
        'titulo': 'Qué mirar antes de coger un restaurante en traspaso',
        'texto': (
            '<p>Un restaurante en traspaso ahorra lo más difícil de montar: la cocina con su salida de humos, la licencia y un '
            'equipo que ya sabe trabajar junto. Por eso el valor del traspaso suele estar tanto en el local y sus instalaciones '
            'como en la clientela.</p>'
            '<p>Pide las ventas de dos años y el coste de personal y de materia prima, que son los dos gastos que deciden si un '
            'restaurante gana dinero. Revisa la cocina con un técnico, comprueba que la licencia permite cocinar y el aforo que '
            'necesitas, y pregunta por la plantilla: en un traspaso los trabajadores pasan al comprador con su antigüedad.</p>'
            f'<p>Más detalles sobre contrato, impuestos y deudas en la <a href="{GUIA}">guía del traspaso de negocios</a>.</p>'
            + _faq([
                ('¿Los cocineros y camareros se quedan con el restaurante?',
                 'Sí. El comprador se subroga en los contratos de trabajo. Pide la lista de personal y sus condiciones antes de cerrar el precio.'),
                ('¿Qué pasa si la cocina no cumple la normativa actual?',
                 'El ayuntamiento puede pedir obras al cambiar la licencia de titular. Pregunta antes y descuenta su coste del precio.'),
                ('¿Cómo pongo precio a mi restaurante?',
                 f'Empieza por nuestra <a href="{CALC}">calculadora gratuita</a>, que da un rango con los múltiplos de mercado.'),
            ])
        ),
    },
    'peluqueria-estetica': {
        'nombre': 'Peluquerías y centros de estética',
        'sectores': ['Peluquerías', 'Salones de Belleza', 'Barberías', 'Centros de Estética', 'Spas'],
        'title': 'Traspaso de peluquerías y centros de estética | Pymemarket',
        'description': ('Peluquerías, barberías y centros de estética en traspaso y en venta en toda España. Compara precio '
                        'y facturación y contacta con el vendedor.'),
        'h1': 'Traspaso de peluquerías y centros de estética',
        'intro': ('Peluquerías, barberías, salones de belleza y centros de estética en <strong>traspaso</strong> y en venta. '
                  'Compara precio y facturación y contacta con el vendedor. ¿Tienes un salón? Publica tu traspaso gratis.'),
        'lugar': 'de peluquería y estética',
        'titulo': 'Qué mirar antes de coger una peluquería o un centro de estética',
        'texto': (
            '<p>En peluquería y estética el cliente suele ir por la persona que le atiende. Por eso lo primero es saber si la '
            'clientela se queda cuando cambia el dueño: pregunta si el vendedor trabaja en el salón, cuántos profesionales hay '
            'y si alguno piensa irse.</p>'
            '<p>Pide la facturación por servicios y por venta de producto, la agenda de clientes habituales y el estado de los '
            'equipos (sillones, lavacabezas, aparatología). Los centros de estética con aparatos de láser o de medicina estética '
            'pueden necesitar autorización sanitaria: comprueba que está a nombre del negocio y que se puede transmitir.</p>'
            f'<p>Más detalles sobre contrato, impuestos y trabajadores en la <a href="{GUIA}">guía del traspaso de negocios</a>.</p>'
            + _faq([
                ('¿Se pierden los clientes al traspasar una peluquería?',
                 'Algunos sí. Un periodo de transición en el que el vendedor presenta al nuevo dueño ayuda a retenerlos; pactadlo por escrito.'),
                ('¿Un centro de estética necesita autorización sanitaria?',
                 'Depende de los tratamientos y de la comunidad autónoma. Si hay aparatos de uso médico, sí suele hacer falta.'),
                ('¿Cuánto vale mi salón?',
                 f'Calcula una referencia con nuestra <a href="{CALC}">calculadora gratuita</a> y compárala con los anuncios de esta página.'),
            ])
        ),
    },
    'clinica': {
        'nombre': 'Clínicas',
        'sectores': ['Clínicas', 'Fisioterapia y Masaje'],
        'title': 'Traspaso de clínicas dentales, de fisioterapia y veterinarias | Pymemarket',
        'description': ('Clínicas en traspaso y en venta: dentales, de fisioterapia, veterinarias y más. Precio, facturación '
                        'y contacto directo con el vendedor.'),
        'h1': 'Traspaso de clínicas',
        'intro': ('Clínicas dentales, de fisioterapia, veterinarias y otros centros sanitarios en <strong>traspaso</strong> '
                  'y en venta. Compara precio y facturación y contacta con el vendedor.'),
        'lugar': 'de clínicas',
        'titulo': 'Qué mirar antes de coger una clínica en traspaso',
        'texto': (
            '<p>Una clínica en traspaso trae pacientes, equipo y, sobre todo, la autorización sanitaria del centro, que puede '
            'tardar meses en conseguirse desde cero. El comprador debe tener la titulación que exige la actividad o contar con '
            'profesionales que la tengan.</p>'
            '<p>Pide la facturación por tipo de tratamiento, el número de pacientes activos y cuánto depende del profesional que '
            'se va. Comprueba la autorización sanitaria y el cambio de titularidad que exige tu comunidad autónoma, el estado y '
            'la revisión de los equipos (rayos X, sillones, aparatos de fisioterapia) y los contratos con mutuas o aseguradoras.</p>'
            f'<p>Para clínicas con varios centros o sociedades más grandes, {_ac(AC_VENTA, "AC Partners ofrece intermediación profesional")}. '
            f'Para el resto, la <a href="{GUIA}">guía del traspaso de negocios</a> resume los pasos.</p>'
            + _faq([
                ('¿Hay que pedir de nuevo la autorización sanitaria?',
                 'Normalmente se tramita un cambio de titularidad ante la consejería de sanidad. Pregunta el plazo antes de fijar la fecha de entrega.'),
                ('¿Los pacientes se quedan con la clínica?',
                 'Depende de cuánto vengan por el profesional que se va. Un periodo de transición pactado ayuda a retenerlos.'),
                ('¿Cómo pongo precio a mi clínica?',
                 f'Calcula una referencia con nuestra <a href="{CALC}">calculadora gratuita</a> por múltiplos de mercado.'),
            ])
        ),
    },
}
