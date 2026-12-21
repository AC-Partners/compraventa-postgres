# -*- coding: utf-8 -*-
"""Textos de la landing del comprador: /comprar-empresa-o-negocio.

Público: quien busca «comprar empresa», «comprar un negocio» o «empresas en venta»
y quiere ver anuncios. Quien busca un asesor o intermediario para comprar va a
AC Partners (enlace al final del texto). Las cifras (número de anuncios) las
calcula la plantilla.
"""

CALC = '/calculadora-valorar-negocio'
GUIA_TRASPASO = '/traspaso-de-negocios'
AC_COMPRAVENTA = 'https://acpartners.es/service/venta-empresas/'

COMPRAR_SEO = {
    'title': 'Comprar empresa o negocio: empresas en venta en España | Pymemarket',
    'description': ('Empresas y negocios en venta y en traspaso en toda España, con facturación y precio en cada '
                    'anuncio. Filtra por provincia y sector o cuéntanos qué buscas.'),
    'h1': 'Comprar una empresa o un negocio en España',
    'intro': ('Empresas y negocios en venta en toda España, con la <strong>facturación</strong> y el '
              '<strong>precio</strong> de cada anuncio para que compares antes de contactar. Debajo tienes los últimos '
              'publicados y, si no encuentras lo que buscas, cuéntanoslo y te avisamos.'),
    'breadcrumb': 'Comprar una empresa o negocio',
}

COMPRAR_TITULO = 'Cómo comprar una empresa o un negocio'

COMPRAR_FAQ = [
    ('¿Cuánto cuesta comprar una empresa o un negocio?',
     'Depende sobre todo de lo que gana el negocio, no de lo que factura. En los anuncios de Pymemarket verás el precio '
     f'que pide cada vendedor. Para saber si un precio es razonable, prueba la <a href="{CALC}">calculadora gratuita</a>.'),
    ('¿Qué documentación debo pedir al vendedor?',
     'Las cuentas de los dos últimos años, los impuestos presentados, el contrato de alquiler del local, las licencias '
     'y la lista de trabajadores con sus contratos.'),
    ('¿Qué diferencia hay entre comprar y traspasar un negocio?',
     'En el traspaso te quedas con el negocio y su actividad, y el contrato de alquiler del local pasa a tu nombre. '
     'Al comprar la sociedad te quedas con la empresa entera, con su historial, sus contratos y sus deudas.'),
    ('¿Puedo pedir financiación para comprar un negocio?',
     'Sí. Los bancos financian la compra de negocios en marcha y existen líneas públicas para emprendedores. Te pedirán '
     'las cuentas del negocio y un plan de lo que vas a hacer con él.'),
    ('¿Pymemarket cobra al comprador?',
     'No por buscar: ver anuncios, contactar con los vendedores y pedirnos que busquemos por ti es gratis. Solo se cobra '
     'si la compra se cierra.'),
]


def _faq(preguntas):
    html = '<h2 class="h4 mt-4">Preguntas frecuentes</h2>'
    for pregunta, respuesta in preguntas:
        html += f'<h3 class="h6 mt-3 mb-1">{pregunta}</h3><p>{respuesta}</p>'
    return html


COMPRAR_TEXTO = (
    '<ol>'
    '<li><strong>Define qué buscas.</strong> Actividad, zona, presupuesto y si vas a trabajar en el negocio o solo a '
    'invertir en él.</li>'
    '<li><strong>Compara anuncios.</strong> Fíjate en la facturación, el beneficio y lo que incluye el precio: local, '
    'maquinaria, clientela, marca o trabajadores.</li>'
    '<li><strong>Pide la información.</strong> Cuentas de los dos últimos años, contrato de alquiler, licencias y '
    'contratos con clientes y proveedores.</li>'
    f'<li><strong>Comprueba el precio.</strong> La <a href="{CALC}">calculadora gratuita</a> te da una referencia rápida '
    'del valor.</li>'
    '<li><strong>Negocia y firma.</strong> Precio, forma de pago, periodo de transición con el dueño actual y qué pasa '
    'con los trabajadores.</li>'
    '</ol>'

    '<h3 class="h4 mt-4">¿Compras la sociedad o solo el negocio?</h3>'
    '<p>Puedes comprar las participaciones de la sociedad, y entonces te quedas con la empresa entera, incluidas sus '
    'deudas y contratos. O puedes comprar solo el negocio: el local, los equipos y la clientela, que es lo que suele '
    f'hacerse en un <a href="{GUIA_TRASPASO}">traspaso</a>. Lo primero es más habitual en empresas con estructura; lo '
    'segundo, en comercios y hostelería. Si dudas, consulta con tu asesor antes de firmar.</p>'

    '<h3 class="h4 mt-4">¿Prefieres que un profesional busque y negocie por ti?</h3>'
    '<p>Si quieres que alguien busque empresas que encajen con tus criterios, revise las cuentas y lleve la negociación, '
    'los economistas de AC Partners se encargan de la operación de principio a fin: '
    f'<a href="{AC_COMPRAVENTA}" target="_blank" rel="noopener">comprar una empresa con asesoramiento profesional</a>.</p>'

    + _faq(COMPRAR_FAQ)
)
