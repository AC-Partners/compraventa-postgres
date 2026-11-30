# -*- coding: utf-8 -*-
"""Textos propios de las páginas de listado por provincia y por sector.

Se muestran debajo de los anuncios en /negocios-en-venta/<provincia> y
/negocios-en-venta/sector/<sector>. Las cifras (número de anuncios y precios)
no se escriben aquí: la plantilla las calcula con los anuncios activos.
Para añadir una provincia o un sector nuevo basta con añadir su slug.
"""

CALC = '/calculadora-valorar-negocio'
PUBLICAR = '/publicar'
AC_VENTA = 'https://acpartners.es/service/venta-empresas/'


def _faq(preguntas):
    html = '<h2 class="h4 mt-4">Preguntas frecuentes</h2>'
    for pregunta, respuesta in preguntas:
        html += f'<h3 class="h6 mt-3 mb-1">{pregunta}</h3><p>{respuesta}</p>'
    return html


TEXTOS_PROVINCIA = {
    'madrid': {
        'titulo': 'Comprar o traspasar un negocio en Madrid',
        'texto': (
            '<p>Madrid es uno de los mercados con más traspasos de España: bares y cafeterías, centros de estética, '
            'peluquerías, escuelas infantiles y comercios de barrio cambian de manos cada semana. Buena parte del valor de '
            'un negocio madrileño está en el local: la calle, el contrato de alquiler que hereda el comprador y la licencia '
            'de actividad pesan tanto como la facturación.</p>'
            '<p>Antes de hacer una oferta, pide las cuentas de los dos últimos años, confirma cuánto queda de contrato y si '
            'el propietario acepta la cesión, y comprueba que la licencia cubre la actividad que quieres hacer. En hostelería, '
            'revisa también la terraza: su autorización es municipal y no siempre se mantiene con el cambio de titular.</p>'
            + _faq([
                ('¿Qué incluye un traspaso en Madrid?',
                 'Normalmente el local con su contrato de alquiler, las instalaciones, el mobiliario y la clientela. '
                 'Las existencias y las deudas se pactan aparte: déjalo por escrito.'),
                ('¿Cómo sé si el precio pedido es razonable?',
                 f'Compara con otros anuncios del mismo sector en esta página y usa nuestra <a href="{CALC}">calculadora para '
                 'valorar un negocio</a>, que da una cifra orientativa a partir de las ventas y el beneficio.'),
                ('Tengo un negocio en Madrid, ¿cómo lo anuncio?',
                 f'<a href="{PUBLICAR}">Publica tu anuncio gratis</a>. Los interesados nos escriben a nosotros y no ven tus datos.'),
            ])
        ),
    },
    'barcelona': {
        'titulo': 'Comprar o traspasar un negocio en Barcelona',
        'texto': (
            '<p>En Barcelona y su área metropolitana se traspasan sobre todo negocios de hostelería, comercio, belleza y '
            'servicios. El turismo sostiene muchos bares, restaurantes y tiendas del centro, mientras que en los barrios y en '
            'municipios como L\'Hospitalet, Badalona o Sabadell el cliente es sobre todo vecino y la facturación es más estable '
            'a lo largo del año.</p>'
            '<p>Si compras, comprueba la licencia de actividad (en Barcelona algunas zonas tienen limitadas las nuevas licencias '
            'de hostelería, por lo que la existente vale mucho), el contrato de alquiler y las cuentas reales. Si el negocio '
            'depende del turismo, pide las ventas mes a mes para ver la temporada baja.</p>'
            + _faq([
                ('¿Por qué algunos traspasos de hostelería son caros en Barcelona?',
                 'Porque en varias zonas no se conceden licencias nuevas, así que un local con licencia en vigor tiene un valor '
                 'añadido que el comprador paga en el traspaso.'),
                ('¿Cuánto debería pedir por mi negocio?',
                 f'Empieza por nuestra <a href="{CALC}">calculadora gratuita</a>: con tus ventas y tu beneficio te da un rango '
                 'orientativo para tu sector.'),
                ('¿Puedo anunciar mi negocio de forma discreta?',
                 f'Sí. <a href="{PUBLICAR}">Al publicar</a> puedes no poner el nombre comercial; los interesados contactan con nosotros.'),
            ])
        ),
    },
    'alicante': {
        'titulo': 'Comprar o traspasar un negocio en Alicante',
        'texto': (
            '<p>La provincia de Alicante combina costa turística (Benidorm, Torrevieja, Dénia, Jávea) con ciudades de interior '
            'muy comerciales como Elche o Alcoy. En la costa abundan los traspasos de bares, restaurantes, alojamientos y tiendas '
            'con mucha clientela extranjera; en el interior, comercios, talleres y negocios de servicios con clientes de todo el año.</p>'
            '<p>En los negocios de temporada, lo importante es saber cuánto se factura en invierno y qué gastos fijos hay todo el año. '
            'Pide las ventas por meses, revisa el contrato del local y pregunta si el personal es fijo discontinuo, porque esos '
            'contratos pasan al comprador.</p>'
            + _faq([
                ('¿Los trabajadores se quedan con el negocio?',
                 'Sí. En un traspaso el comprador se subroga en los contratos de trabajo, con su antigüedad. Pide la lista de '
                 'personal y sus condiciones antes de cerrar el precio.'),
                ('¿Cómo valoro un negocio de temporada?',
                 f'Con el beneficio de un año completo, no de los meses buenos. Nuestra <a href="{CALC}">calculadora</a> te da '
                 'una referencia rápida.'),
                ('¿Cómo vendo mi negocio en Alicante?',
                 f'<a href="{PUBLICAR}">Publica tu anuncio gratis</a> con fotos, facturación y precio; así llegan compradores '
                 'de toda España y del extranjero.'),
            ])
        ),
    },
    'sevilla': {
        'titulo': 'Comprar o traspasar un negocio en Sevilla',
        'texto': (
            '<p>En Sevilla se mueven sobre todo traspasos de bares y restaurantes, comercios, academias, clínicas y centros de '
            'estética. El centro y Triana viven en buena parte del turismo, mientras que Nervión, Los Remedios o el Aljarafe '
            'tienen una clientela de barrio fiel y más previsible.</p>'
            '<p>Antes de comprar, mira las cuentas de al menos dos años, el contrato de alquiler y la licencia. En hostelería, '
            'el verano sevillano baja mucho la actividad en algunas zonas: pide las ventas de julio y agosto para no llevarte '
            'sorpresas.</p>'
            + _faq([
                ('¿Qué documentos pido antes de comprar un negocio?',
                 'Cuentas o declaraciones de los dos últimos años, contrato de alquiler, licencia de actividad, contratos de '
                 'trabajo e inventario de lo que entra en el precio.'),
                ('¿Qué precio pido por mi negocio en Sevilla?',
                 f'Compara con los anuncios de esta página y calcula una cifra orientativa con nuestra '
                 f'<a href="{CALC}">calculadora gratuita</a>.'),
                ('¿Y si prefiero que un profesional lleve la venta?',
                 f'Para operaciones con más estructura, <a href="{AC_VENTA}" target="_blank" rel="noopener">AC Partners</a> '
                 'ofrece intermediación profesional en la venta.'),
            ])
        ),
    },
    'malaga': {
        'titulo': 'Comprar o traspasar un negocio en Málaga',
        'texto': (
            '<p>Málaga y la Costa del Sol (Marbella, Fuengirola, Benalmádena, Estepona, Nerja) tienen uno de los mercados de '
            'traspasos más activos del sur: hostelería, alojamientos, campings, comercios y servicios para residentes '
            'extranjeros. En la capital crecen también los negocios tecnológicos y de servicios profesionales.</p>'
            '<p>Si el negocio vive del turismo, separa la temporada alta del resto del año y pide las ventas por meses. '
            'Comprueba el contrato del local, porque en la costa los alquileres han subido mucho y una renovación puede '
            'cambiar las cuentas del negocio.</p>'
            + _faq([
                ('¿Cuánto queda de contrato de alquiler?',
                 'Es la pregunta clave en la costa. Pide el contrato, mira la fecha de fin y las subidas pactadas, y confirma '
                 'que el propietario acepta el traspaso.'),
                ('¿Cómo calculo el valor de mi negocio?',
                 f'Con nuestra <a href="{CALC}">calculadora gratuita</a>: introduce sector, ventas y beneficio y obtendrás '
                 'un rango orientativo.'),
                ('¿Cómo anuncio mi negocio en la Costa del Sol?',
                 f'<a href="{PUBLICAR}">Publica tu anuncio gratis</a> con fotos, facturación y precio; lo verán compradores de toda España.'),
            ])
        ),
    },
    'valencia': {
        'titulo': 'Comprar o traspasar un negocio en Valencia',
        'texto': (
            '<p>En Valencia ciudad y su área metropolitana se traspasan sobre todo bares, restaurantes, panaderías, comercios, '
            'academias y centros de belleza. Ruzafa, El Carmen o Benimaclet tienen mucha rotación de hostelería, y los barrios '
            'residenciales y los pueblos del área ofrecen negocios con clientela fija.</p>'
            '<p>Antes de cerrar un acuerdo, revisa las cuentas, el contrato del local y la licencia, y pacta por escrito qué '
            'entra en el precio: mobiliario, maquinaria, existencias y la marca. Si el negocio tiene obrador o cocina, '
            'comprueba que cumple la normativa sanitaria vigente.</p>'
            + _faq([
                ('¿Qué entra en el precio de un traspaso?',
                 'Lo que se pacte: normalmente local, instalaciones, mobiliario y clientela. Las existencias suelen valorarse '
                 'aparte el día de la entrega.'),
                ('¿Cómo sé cuánto vale mi negocio?',
                 f'Prueba nuestra <a href="{CALC}">calculadora para valorar tu negocio</a>; es gratuita y tarda un minuto.'),
                ('¿Cuánto cuesta anunciar mi negocio?',
                 f'Nada. <a href="{PUBLICAR}">Publicar tu anuncio</a> en Pymemarket es gratis.'),
            ])
        ),
    },
}


TEXTOS_SECTOR = {
    'hosteleria-y-restauracion': {
        'titulo': 'Traspasos de bares, restaurantes y alojamientos',
        'texto': (
            '<p>La hostelería es el sector con más traspasos: bares, cafeterías, restaurantes, hoteles, hostales y campings. '
            'Muchos compradores buscan un negocio funcionando para no empezar de cero con obras, licencias y clientela.</p>'
            '<p>Lo que más pesa en el precio es el beneficio real, el contrato del local y la licencia (con o sin cocina, con o '
            'sin terraza, horario y aforo). Pide las ventas por meses, comprueba la salida de humos y el estado de la maquinaria, '
            'y pregunta qué personal pasa contigo.</p>'
            + _faq([
                ('¿Qué licencia necesita un bar o restaurante?',
                 'Depende del municipio, pero debe cubrir la actividad concreta (bar sin cocina, restaurante, música). '
                 'Pide la licencia y confirma con el ayuntamiento que se puede cambiar de titular.'),
                ('¿Cuánto pedir por el traspaso de un bar?',
                 f'Depende sobre todo del beneficio y del local. Calcula una referencia con nuestra <a href="{CALC}">calculadora</a> '
                 'y compárala con los anuncios de esta página.'),
            ])
        ),
    },
    'salud-y-bienestar': {
        'titulo': 'Clínicas y centros de salud en venta',
        'texto': (
            '<p>En este sector se venden clínicas dentales, de fisioterapia, podología, psicología, ópticas, parafarmacias y '
            'centros de bienestar. Son negocios con clientes recurrentes y suelen tener una facturación estable, por eso '
            'atraen tanto a profesionales que quieren establecerse como a inversores.</p>'
            '<p>Al comprar, revisa la autorización sanitaria (va ligada al local y a la actividad y hay que actualizarla con el '
            'nuevo titular), el equipamiento y su mantenimiento, y si los pacientes dependen de un profesional concreto que se '
            'va con la venta.</p>'
            + _faq([
                ('¿La autorización sanitaria se transmite con la clínica?',
                 'Hay que comunicar el cambio de titular a la consejería de sanidad de tu comunidad, y a veces solicitar una '
                 'nueva. Confírmalo antes de firmar.'),
                ('¿Cómo se valora una clínica?',
                 f'Sobre todo por su beneficio y la fidelidad de los pacientes. Nuestra <a href="{CALC}">calculadora</a> da '
                 'una primera cifra orientativa.'),
            ])
        ),
    },
    'belleza-y-cuidado-personal': {
        'titulo': 'Peluquerías y centros de estética en venta',
        'texto': (
            '<p>Peluquerías, barberías, centros de estética, uñas y depilación son negocios muy buscados: se ponen en marcha '
            'rápido y tienen clientela fija. Casi siempre se traspasan con el local, el mobiliario, los equipos y la cartera '
            'de clientes.</p>'
            '<p>El punto delicado es la clientela: si va ligada a la persona que vende o a una empleada que se marcha, parte de '
            'ella puede irse. Pide el número de clientes activos, la agenda de los últimos meses y el estado de los equipos de '
            'aparatología, que son caros de reponer.</p>'
            + _faq([
                ('¿Qué pasa con las clientas si cambia el dueño?',
                 'Ayuda mucho pactar un periodo de transición en el que la persona que vende presenta al nuevo titular. '
                 'Déjalo por escrito en el contrato.'),
                ('¿Cuánto vale mi peluquería o centro de estética?',
                 f'Haz una primera estimación con nuestra <a href="{CALC}">calculadora gratuita</a> y '
                 f'<a href="{PUBLICAR}">publica tu anuncio</a> cuando tengas el precio claro.'),
            ])
        ),
    },
    'comercio-al-por-menor': {
        'titulo': 'Tiendas y comercios en venta',
        'texto': (
            '<p>Tiendas de moda, papelerías, ferreterías, estancos, tiendas de alimentación, floristerías y comercios '
            'especializados. Un comercio en funcionamiento ahorra al comprador la obra, la licencia y el tiempo hasta tener '
            'clientes.</p>'
            '<p>En el precio cuentan el beneficio, la ubicación y el contrato del local. Las existencias se suelen valorar aparte, '
            'a precio de coste y descontando lo que no tiene salida. Comprueba también los contratos con proveedores y si hay '
            'alguna exclusiva o concesión (por ejemplo, en estancos y administraciones) que necesite autorización.</p>'
            + _faq([
                ('¿Las existencias entran en el precio?',
                 'Normalmente no: se cuentan el día de la entrega y se pagan aparte a precio de coste. Pactadlo por escrito.'),
                ('¿Cómo pongo precio a mi tienda?',
                 f'Usa nuestra <a href="{CALC}">calculadora para valorar tu negocio</a> y compara con los comercios en venta de esta página.'),
            ])
        ),
    },
    'educacion-y-formacion': {
        'titulo': 'Academias y escuelas infantiles en venta',
        'texto': (
            '<p>Academias de idiomas y de refuerzo, autoescuelas, escuelas infantiles, centros de formación y de ocio educativo. '
            'Tienen ingresos recurrentes por cuotas y un calendario muy marcado: las matrículas se concentran en septiembre.</p>'
            '<p>Antes de comprar, pide el número de alumnos por curso de los últimos años, comprueba las autorizaciones (las '
            'escuelas infantiles y algunos centros necesitan autorización de la comunidad autónoma) y revisa qué profesores se '
            'quedan. El mejor momento para el traspaso suele ser antes del verano, para llegar con todo listo a las matrículas.</p>'
            + _faq([
                ('¿Una escuela infantil necesita autorización para cambiar de dueño?',
                 'Sí, en la mayoría de comunidades hay que comunicar o solicitar el cambio de titularidad a educación. '
                 'Pregunta los plazos antes de cerrar la fecha.'),
                ('¿Cómo se valora una academia?',
                 f'Por su beneficio y su número de alumnos fieles. Calcula una referencia con nuestra <a href="{CALC}">calculadora gratuita</a>.'),
            ])
        ),
    },
}
