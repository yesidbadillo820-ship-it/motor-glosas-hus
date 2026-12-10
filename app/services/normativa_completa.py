"""
normativa_completa.py — Biblioteca comprehensiva de normativa colombiana
=========================================================================
Base de conocimiento para consulta de auditores y motor de respuestas a
glosas. Cada norma tiene: descripción, artículos clave con su texto, y
palabras clave para búsqueda semántica.

Cobertura 2026: cuentas médicas, glosas, FEV/RIPS, tarifas SOAT, régimen
especial (PPL/FOMAG/FF.MM./ARL), historia clínica, autonomía médica.

Uso:
    from app.services.normativa_completa import consultar_normativa
    resp = consultar_normativa("¿cuál es el plazo para que una EPS formule glosa?")
"""

from __future__ import annotations

from datetime import date, datetime
from typing import List
import re
import unicodedata


# ═══════════════════════════════════════════════════════════════════
#  LEYES
# ═══════════════════════════════════════════════════════════════════

LEYES = {
    # ── Cargadas el 25-08-2026 ──────────────────────────────────────────
    # Los prompts del motor ya le ofrecian estas normas a la IA, pero no
    # estaban en el corpus con que se revisan las citas. Resultado: la IA las
    # citaba (porque se lo pedimos) y el revisor las marcaba en rojo como
    # "norma inexistente" sobre un dictamen que podia estar bien. Verificadas
    # una por una contra fuente oficial antes de cargarlas.
    "LEY 1564 DE 2012": {
        "nombre": "Ley 1564 de 2012 (Congreso de la Republica)",
        "titulo": "Codigo General del Proceso",
        "ambito": "Cobro judicial de la cartera y valor probatorio de la factura",
        "vigente": True,
        "notas": (
            "Sirve para sostener que la factura y el acta de conciliacion prestan merito "
            "ejecutivo (Art. 422). Se usa al preparar el cobro, no como argumento de fondo de la "
            "glosa."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["codigo general del proceso", "merito ejecutivo", "factura", "cobro judicial"],
    },
    "LEY 1618 DE 2013": {
        "nombre": "Ley Estatutaria 1618 de 2013 (Congreso de la Republica)",
        "titulo": "Derechos de las personas con discapacidad",
        "ambito": "Atencion integral y sin barreras al paciente con discapacidad",
        "vigente": True,
        "notas": (
            "Respalda la habilitacion y rehabilitacion integral cuando la EPS glosa servicios de "
            "un paciente con discapacidad alegando que no estan cubiertos."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["discapacidad", "atencion integral", "rehabilitacion", "ley estatutaria"],
    },
    "LEY 2277 DE 2022": {
        "nombre": "Ley 2277 de 2022 (Congreso de Colombia)",
        "titulo": "Reforma tributaria para la igualdad y la justicia social",
        "ambito": "Solo para asuntos tributarios de la factura",
        "vigente": True,
        "notas": (
            "El motor la cita por su articulo 89 para la UVB del manual tarifario SOAT. OJO: es "
            "una reforma TRIBUTARIA; en una glosa solo sirve para IVA, retenciones y la unidad de "
            "valor, no como fundamento clinico ni contractual."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["reforma tributaria", "UVB", "unidad de valor basico", "articulo 89"],
    },
    "LEY 776 DE 2002": {
        "nombre": "Ley 776 de 2002 (Congreso de la Republica)",
        "titulo": "Prestaciones del Sistema General de Riesgos Profesionales",
        "ambito": "De quien es la cuenta cuando el evento es de origen laboral",
        "vigente": True,
        "notas": (
            "Sirve cuando la EPS glosa una atencion alegando que el origen es laboral (o al "
            "reves): define las prestaciones que cubre el sistema de riesgos y quien responde por "
            "ellas."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["riesgos laborales", "origen laboral", "ARL", "prestaciones"],
    },
    "LEY 789 DE 2002": {
        "nombre": "Ley 789 de 2002 (Congreso de la Republica)",
        "titulo": "Apoyo al empleo y ampliacion de la proteccion social",
        "ambito": "Acreditacion del pago de aportes al sistema (Art. 50)",
        "vigente": True,
        "notas": (
            "Su articulo 50 exige acreditar el pago de aportes a salud, pensiones, riesgos "
            "laborales y cajas de compensacion. Se invoca cuando la entidad condiciona el pago a "
            "requisitos de aportes."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["aportes al sistema", "articulo 50", "proteccion social"],
    },
    # 25-08-2026: artículos 168, 177 y 178 contrastados contra el texto
    # oficial (normograma SuperSalud). El 177 estaba mal de nombre y de
    # texto; el 178 tenía un resumen donde debía ir la cita.
    "LEY 100 DE 1993": {
        "nombre": "Ley 100 de 1993",
        "titulo": "Por la cual se crea el Sistema de Seguridad Social Integral",
        "ambito": "Sistema General de Seguridad Social en Salud",
        "vigente": True,
        "articulos": {
            "168": {
                "titulo": "Atención inicial de urgencias",
                "texto": "La atención inicial de urgencias debe ser prestada en forma obligatoria por todas las entidades públicas y privadas que presten servicios de salud, a todas las personas, independientemente de la capacidad de pago. Su prestación no requiere contrato ni orden previa. El costo de estos servicios será pagado por el Fondo de Solidaridad y Garantía en los casos previstos en el artículo anterior, o por la Entidad Promotora de Salud al cual esté afiliado, en cualquier otro evento.",
                "aplicacion": "Urgencias obligatorias sin autorización previa",
                "keywords": [
                    "urgencia",
                    "urgencias",
                    "autorización previa",
                    "atención inicial",
                    "obligatoria",
                ],
                # 01-12-2026 (MG-36): el 168 es el único artículo de la Ley 100 que le
                # llega a la IA, y a cualquier familia, siempre que la urgencia venga
                # al caso (eso lo sigue decidiendo `el_art_168_viene_al_caso`). El 177 y
                # el 178 no llevan familia, así que no llegan: el 177 (qué es una EPS)
                # le llegaba a toda glosa AU, a toda devolución y a la SA solo por ser
                # el segundo del catálogo, y el 178 a la AU que no habla de
                # autorización. Siguen en la biblioteca y el revisor los sigue usando.
                "familias": ["FA", "TA", "SO", "AU", "CO", "CL", "SA", "DE", "PE", "IN", "ME"],
            },
            # 25-08-2026 — CORREGIDO. Decía «Obligaciones de las Entidades
            # Promotoras de Salud» y le atribuía un texto sobre «movilizar los
            # recursos para el otorgamiento del POS a través de patrimonios
            # autónomos». Esa frase NO APARECE en la Ley 100: se buscó en el
            # texto completo. El artículo 177 es la DEFINICIÓN de qué es una EPS.
            "177": {
                "titulo": "Definición",
                "texto": (
                    "Las Entidades Promotoras de Salud son las entidades responsables de "
                    "la afiliación, y el registro de los afiliados y del recaudo de sus "
                    "cotizaciones, por delegación del Fondo de Solidaridad y Garantía. Su "
                    "función básica será organizar y garantizar, directa o indirectamente, "
                    "la prestación del Plan de Salud Obligatorio a los afiliados y girar, "
                    "dentro de los términos previstos en la presente Ley, la diferencia "
                    "entre los ingresos por cotizaciones de sus afiliados y el valor de "
                    "las correspondientes Unidades de Pago por Capitación al Fondo de "
                    "Solidaridad y Garantía."
                ),
                "aplicacion": (
                    "Sirve para recordarle a la EPS que garantizar la prestación es su "
                    "función básica, no un favor. NO le atribuya el deber de «movilizar "
                    "recursos al POS»: esa frase no está en la ley. Las funciones "
                    "detalladas están en el artículo 178."
                ),
                "keywords": ["EPS", "definición", "afiliación", "UPC"],
            },
            "178": {
                "titulo": "Funciones de las EPS",
                "texto": (
                    "Las Entidades Promotoras de Salud tendrán las siguientes funciones: "
                    "1. Ser delegatarias del Fondo de Solidaridad y Garantía para la "
                    "captación de los aportes de los afiliados al Sistema General de "
                    "Seguridad Social en Salud. 2. Promover la afiliación de grupos de "
                    "población no cubiertos actualmente por la Seguridad Social. "
                    "3. Organizar la forma y mecanismos a través de los cuales los "
                    "afiliados y sus familias puedan acceder a los servicios de salud en "
                    "todo el territorio nacional. (…) 4. Definir procedimientos para "
                    "garantizar el libre acceso de los afiliados y sus familias, a las "
                    "Instituciones Prestadoras (…)"
                ),
                "aplicacion": "Funciones de las EPS en el sistema",
                "keywords": ["funciones EPS", "POS", "afiliación"],
            },
        },
        "verificada": "25-08-2026 arts. 168, 177 y 178 contra el texto oficial (normograma SuperSalud)",
        "keywords": ["sistema general", "seguridad social", "SGSSS", "salud", "pensiones"],
    },
    "LEY 1122 DE 2007": {
        "nombre": "Ley 1122 de 2007",
        "titulo": "Por la cual se hacen modificaciones al Sistema General de Seguridad Social en Salud",
        "ambito": "Modificaciones al SGSSS",
        "vigente": True,
        "articulos": {
            # 25-08-2026 — CORREGIDO. El texto guardado decía, en plano, que las
            # EPS «girarán como mínimo el 50% de los valores facturados dentro de
            # los cinco días». El literal d) real lo condiciona a la MODALIDAD de
            # pago: 100% mes anticipado si el contrato es por capitación, y el 50%
            # anticipado solo «si fuesen por otra modalidad». Afirmar la regla sin
            # su condición es darle a la entidad la forma de tumbarla en un
            # contrato capitado.
            "13": {
                "titulo": "Flujo y protección de los recursos (literal d)",
                "texto": (
                    "Las Entidades Promotoras de Salud EPS de ambos regímenes, pagarán los "
                    "servicios a los Prestadores de Servicios de salud habilitados, mes anticipado "
                    "en un 100% si los contratos son por capitación. Si fuesen por otra modalidad, "
                    "como pago por evento, global prospectivo o grupo diagnóstico se hará como "
                    "mínimo un pago anticipado del 50% del valor de la factura, dentro de los "
                    "cinco días posteriores a su presentación. En caso de no presentarse objeción "
                    "o glosa alguna, el saldo se pagará dentro de los treinta días (30) siguientes "
                    "a la presentación de la factura, siempre y cuando haya recibido los recursos "
                    "del ente territorial en el caso del régimen subsidiado. De lo contrario, "
                    "pagará dentro de los quince (15) días posteriores a la recepción del pago."
                ),
                "aplicacion": (
                    "Los plazos de pago. OJO CON LA CONDICIÓN: el anticipo del 50% en "
                    "cinco días es para pago por evento, global prospectivo o grupo "
                    "diagnóstico. Si el contrato es por CAPITACIÓN la regla es otra: "
                    "100% mes anticipado. Y los 30 días del saldo corren solo «en caso "
                    "de no presentarse objeción o glosa alguna» — con glosa de por medio "
                    "el que manda es el Art. 57 de la Ley 1438."
                ),
                "keywords": [
                    "flujo de recursos",
                    "plazos de pago",
                    "anticipo 50%",
                    "capitación",
                    "treinta días",
                ],
            },
        },
        "verificada": "25-08-2026 art. 13 literal d) contra el texto oficial — se corrigió: faltaba la condición de modalidad",
        "keywords": ["flujo recursos", "anticipo", "pagos"],
    },
    # 25-08-2026: artículos 56, 105 y 126 verificados y corregidos contra el
    # texto oficial (normograma de la SuperSalud). Los tres tenían mal el
    # epígrafe y dos de ellos, además, texto que no está en la ley.
    "LEY 1438 DE 2011": {
        "nombre": "Ley 1438 de 2011",
        "titulo": "Por medio de la cual se reforma el Sistema General de Seguridad Social en Salud",
        "ambito": "Reforma SGSSS — trámite de glosas y pagos",
        "vigente": True,
        "articulos": {
            # Agregados el 24-08-2026, transcritos del PDF oficial del
            # Ministerio de Salud. Estaban citados en dictámenes reales y una
            # prueba de mayo de 2026 los daba por "citas inventadas": no lo
            # son, existen. El motor los borraba del documento radicado.
            "1": {
                "titulo": "Objeto de la ley",
                "texto": (
                    "Esta ley tiene como objeto el fortalecimiento del Sistema General de "
                    "Seguridad Social en Salud a través de un modelo de prestación del "
                    "servicio público en salud que en el marco de la estrategia Atención "
                    "Primaria en Salud permita la acción coordinada del Estado, las "
                    "instituciones y la sociedad para el mejoramiento de la salud y la "
                    "creación de un ambiente sano y saludable, que brinde servicios de mayor "
                    "calidad, incluyente y equitativo, donde el centro y objetivo de todos "
                    "los esfuerzos sean los residentes en el país."
                ),
                "aplicacion": "Marco general. Por sí solo no sustenta una defensa tarifaria.",
                "keywords": ["objeto", "fortalecimiento", "atención primaria"],
            },
            "2": {
                "titulo": "Orientación del Sistema General de Seguridad Social en Salud",
                "texto": (
                    "El Sistema General de Seguridad Social en Salud estará orientado a "
                    "generar condiciones que protejan la salud de los colombianos, siendo el "
                    "bienestar del usuario el eje central y núcleo articulador de las "
                    "políticas en salud. Para esto concurrirán acciones de salud pública, "
                    "promoción de la salud, prevención de la enfermedad y demás prestaciones "
                    "que, en el marco de una estrategia de Atención Primaria en Salud, sean "
                    "necesarias para promover de manera constante la salud de la población."
                ),
                "aplicacion": "Marco general. Por sí solo no sustenta una defensa tarifaria.",
                "keywords": ["orientación", "bienestar del usuario", "atención primaria"],
            },
            # 25-08-2026 — CORREGIDO. Decía «Trámite de pagos» con un texto que
            # hablaba de pagar «el monto total dentro de los treinta (30) días».
            # El artículo real se llama «Pagos a los prestadores de servicios de
            # salud» y remite los plazos a lo que fije el Gobierno según la Ley
            # 1122. Y trae algo que el motor no estaba usando: la prohibición de
            # exigir auditoría previa para recibir la factura — que el corpus le
            # atribuía, con texto inventado, a un artículo del Decreto 780.
            "56": {
                "titulo": "Pagos a los prestadores de servicios de salud",
                "texto": (
                    "Las Entidades Promotoras de Salud pagarán los servicios a los "
                    "prestadores de servicios de salud dentro de los plazos, condiciones, "
                    "términos y porcentajes que establezca el Gobierno Nacional según el "
                    "mecanismo de pago, de acuerdo con lo establecido en la Ley 1122 de "
                    "2007. El no pago dentro de los plazos causará intereses moratorios a "
                    "la tasa establecida para los impuestos administrados por la Dirección "
                    "de Impuestos y Aduanas Nacionales (DIAN). Se prohíbe el "
                    "establecimiento de la obligatoriedad de procesos de auditoría previa "
                    "a la presentación de las facturas por prestación de servicios o "
                    "cualquier práctica tendiente a impedir la recepción."
                ),
                "aplicacion": (
                    "Dos argumentos fuertes en un solo artículo: (1) el no pago a tiempo "
                    "causa intereses moratorios a la tasa DIAN; (2) está PROHIBIDO exigir "
                    "auditoría previa para recibir la factura, o cualquier práctica que "
                    "impida la recepción. Es de rango de LEY, más fuerte que la "
                    "Resolución 2284. NO afirmar «treinta días»: el artículo remite los "
                    "plazos al Gobierno Nacional y a la Ley 1122 de 2007."
                ),
                "keywords": [
                    "pagos",
                    "intereses moratorios",
                    "auditoría previa",
                    "recepción de facturas",
                    "DIAN",
                ],
            },
            # 25-08-2026 (noche) — CORREGIDO CONTRA DOS FUENTES OFICIALES
            # (normograma de la SuperSalud y Senado de la República).
            #
            # El "texto" guardado era una PARÁFRASIS con dos frases que NO están
            # en el artículo:
            #   · «Si los prestadores no contestan en el plazo señalado, se
            #     entenderá aceptada la glosa» — la consecuencia es real, pero
            #     su fuente es el código RE2202 del Manual Único (Res. 2284 de
            #     2023), no este artículo.
            #   · «podrá optar por la conciliación, el ARBITRAJE o acudir ante
            #     las autoridades judiciales» — el artículo no menciona
            #     arbitraje; manda a la Superintendencia Nacional de Salud.
            #
            # Y le faltaban los números dentro del texto: los plazos estaban
            # solo en la lista de abajo, desconectados de la cita. De ahí salió
            # el dictamen GL-131, que escribió «el artículo 57 fija DIEZ (10)
            # días hábiles para responder» — son QUINCE. Decirle a la entidad
            # que nuestro plazo es más corto de lo que es le regala el
            # argumento de extemporaneidad contra el propio hospital.
            "57": {
                "titulo": "Trámite de glosas",
                "texto": (
                    "Las entidades responsables del pago de servicios de salud dentro de "
                    "los veinte (20) días hábiles siguientes a la presentación de la "
                    "factura con todos sus soportes, formularán y comunicarán a los "
                    "prestadores de servicios de salud las glosas a cada factura, con base "
                    "en la codificación y alcance definidos en la normatividad vigente. "
                    "Una vez formuladas las glosas a una factura no se podrán formular "
                    "nuevas glosas a la misma factura, salvo las que surjan de hechos "
                    "nuevos detectados en la respuesta dada a la glosa inicial. El "
                    "prestador de servicios de salud deberá dar respuesta a las glosas "
                    "presentadas por las entidades responsables del pago de servicios de "
                    "salud, dentro de los quince (15) días hábiles siguientes a su "
                    "recepción, indicando su aceptación o justificando la no aceptación. "
                    "La entidad responsable del pago, dentro de los diez (10) días hábiles "
                    "siguientes a la recepción de la respuesta, decidirá si levanta total "
                    "o parcialmente las glosas o las deja como definitivas. Si cumplidos "
                    "los quince (15) días hábiles, el prestador de servicios de salud "
                    "considera que la glosa es subsanable, tendrá un plazo máximo de siete "
                    "(7) días hábiles para subsanar la causa de las glosas no levantadas "
                    "(…). Una vez vencidos los términos, y en el caso de que persista el "
                    "desacuerdo se acudirá a la Superintendencia Nacional de Salud, bien "
                    "sea en uso de la facultad de conciliación o jurisdiccional a elección "
                    "del prestador."
                ),
                "aplicacion": (
                    "El artículo que más usa el motor. TRES AVISOS al citarlo:\n"
                    "(1) NO le atribuya la carga de la prueba: el artículo no la menciona "
                    "(dictamen GL-127 lo hizo y es refutable de una).\n"
                    "(2) NO le atribuya la aceptación tácita por silencio del prestador: "
                    "esa consecuencia es real pero viene del código RE2202 del Manual "
                    "Único (Res. 2284 de 2023) — cítela por su nombre.\n"
                    "(3) Los plazos, sin cambiarlos: 20 hábiles para que la entidad "
                    "glose · 15 para que el prestador responda · 10 para que la entidad "
                    "decida · 7 de subsanación · 5 para pagar lo levantado.\n"
                    "Lo mejor del artículo para el hospital: prohíbe glosas nuevas sobre "
                    "la misma factura salvo por hechos nuevos, y deja a ELECCIÓN DEL "
                    "PRESTADOR la vía ante la SuperSalud."
                ),
                "keywords": [
                    "trámite de glosas",
                    "20 días",
                    "15 días",
                    "10 días",
                    "hechos nuevos",
                    "extemporánea",
                    "superintendencia",
                ],
            },
            # 25-08-2026: el título decía «Supervisión, inspección y vigilancia».
            # El real es «Función jurisdiccional de la Superintendencia Nacional
            # de Salud», y lo que hace es adicionarle literales al Art. 41 de la
            # Ley 1122 — entre ellos el f), que es justo el de las glosas.
            "126": {
                "titulo": "Función jurisdiccional de la Superintendencia Nacional de Salud",
                "texto": (
                    "Adiciónense los literales e), f) y g), al artículo 41 de la Ley 1122 de 2007, "
                    'así: "e) Sobre las prestaciones excluidas del Plan de Beneficios que no sean '
                    "pertinentes para atender las condiciones particulares del individuo; f) "
                    "Conflictos derivados de las devoluciones o glosas a las facturas entre "
                    "entidades del Sistema General de Seguridad Social en Salud; g) Conocer y "
                    "decidir sobre el reconocimiento y pago de las prestaciones económicas por "
                    'parte de las EPS o del empleador". (…)'
                ),
                "aplicacion": (
                    "El literal f) le da a la Superintendencia Nacional de Salud función "
                    "jurisdiccional sobre los conflictos derivados de las devoluciones o glosas "
                    "entre entidades del sistema. OJO: el artículo 41 de la Ley 1122 de 2007 lo "
                    "modificó después el artículo 6 de la Ley 1949 de 2019, y el literal f) quedó "
                    "con el mismo texto; hoy la cita completa es «artículo 41, literal f), de la "
                    "Ley 1122 de 2007, modificado por el artículo 6 de la Ley 1949 de 2019». El "
                    "texto que tenía el motor aquí no era el de la ley (01-12-2026)."
                ),
                "keywords": [
                    "SuperSalud",
                    "superintendencia",
                    "conflicto",
                    "jurisdiccional",
                    "arbitraje",
                ],
            },
            # 25-08-2026 — CORREGIDO. Decía «Prohibición de intromisión en el
            # acto médico» con un texto que no está en la ley. El artículo real
            # se llama «Autonomía profesional» y DEFINE qué es esa autonomía;
            # sirve igual para la defensa, pero hay que citarlo por lo que dice.
            "105": {
                "titulo": "Autonomía profesional",
                "texto": (
                    "Entiéndase por autonomía de los profesionales de la salud, la "
                    "garantía que el profesional de la salud pueda emitir con toda "
                    "libertad su opinión profesional con respecto a la atención y "
                    "tratamiento de sus pacientes con calidad, aplicando las normas, "
                    "principios y valores que regulan el ejercicio de su profesión."
                ),
                "aplicacion": (
                    "Para las glosas de pertinencia: la ley garantiza que el médico opine "
                    "con libertad sobre la atención de su paciente. Acompaña al Art. 17 de "
                    "la Ley 1751 de 2015 y al Art. 26 de la Ley 1164 de 2007. NO le "
                    "atribuya la frase «las entidades no podrán interferir»: eso no está "
                    "en el artículo."
                ),
                "keywords": ["autonomía profesional", "acto médico", "pertinencia"],
            },
        },
        "verificada": "25-08-2026 arts. 56, 105 y 126 contra el texto oficial (normograma SuperSalud)",
        "keywords": [
            "glosa",
            "plazo",
            "30 días",
            "trámite de glosas",
            "ratificación",
            "intromisión acto médico",
        ],
    },
    # 25-08-2026: artículos 15 y 17 contrastados contra el texto oficial.
    "LEY 1751 DE 2015": {
        "nombre": "Ley 1751 de 2015 (Estatutaria de Salud)",
        "titulo": "Por medio de la cual se regula el derecho fundamental a la salud",
        "ambito": "Derecho fundamental a la salud",
        "vigente": True,
        "articulos": {
            # Agregado el 24-08-2026, transcrito del PDF oficial del Ministerio
            # de Salud. Una prueba de mayo de 2026 lo daba por "cita inventada":
            # no lo es, y el motor lo borraba del documento radicado.
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente ley tiene por objeto garantizar el derecho fundamental a la "
                    "salud, regularlo y establecer sus mecanismos de protección."
                ),
                "aplicacion": "Marco general del derecho fundamental a la salud.",
                "keywords": ["objeto", "derecho fundamental", "mecanismos de protección"],
            },
            "2": {
                "titulo": "Naturaleza y contenido del derecho fundamental a la salud",
                "texto": (
                    "El derecho fundamental a la salud es autónomo e irrenunciable en lo "
                    "individual y en lo colectivo. Comprende el acceso a los servicios de salud de "
                    "manera oportuna, eficaz y con calidad para la preservación, el mejoramiento y "
                    "la promoción de la salud."
                ),
                "aplicacion": "Salud como derecho fundamental",
                "keywords": ["derecho fundamental", "salud", "autonomía"],
            },
            # 29-10-2026 — P-140 (Yesid, 28-10-2026: «si es necesario claro»). Texto
            # oficial de la Secretaría del Senado (ley_1751_2015.html, consultado el
            # 28-10-2026). Sin él, el revisor de citas daba por falsa toda cita
            # literal del art. 8, también la correcta de la plantilla CO-G05.
            "8": {
                "titulo": "La integralidad",
                "texto": (
                    "Los servicios y tecnologías de salud deberán ser suministrados de manera "
                    "completa para prevenir, paliar o curar la enfermedad, con independencia del "
                    "origen de la enfermedad o condición de salud, del sistema de provisión, "
                    "cubrimiento o financiación definido por el legislador. No podrá "
                    "fragmentarse la responsabilidad en la prestación de un servicio de salud "
                    "específico en desmedro de la salud del usuario. En los casos en los que "
                    "exista duda sobre el alcance de un servicio o tecnología de salud cubierto "
                    "por el Estado, se entenderá que este comprende todos los elementos "
                    "esenciales para lograr su objetivo médico respecto de la necesidad "
                    "específica de salud diagnosticada."
                ),
                "aplicacion": "Integralidad: no se fragmenta la responsabilidad de un servicio.",
                "keywords": ["integralidad", "fragmentar", "servicio completo"],
            },
            "15": {
                # 25-08-2026: el epígrafe real es solo «Prestaciones de salud».
                "titulo": "Prestaciones de salud",
                "texto": (
                    "El Sistema garantizará el derecho fundamental a la salud a través de la "
                    "prestación de servicios y tecnologías, estructurados sobre una concepción "
                    "integral de la salud, que incluya su promoción, la prevención, la paliación, "
                    "la atención de la enfermedad y rehabilitación de sus secuelas. En todo caso, "
                    "los recursos públicos asignados a la salud no podrán destinarse a financiar "
                    "servicios y tecnologías en los que se advierta alguno de los siguientes "
                    "criterios: a) Que tengan como finalidad principal un propósito cosmético o "
                    "suntuario no relacionado con la recuperación o mantenimiento de la capacidad "
                    "funcional o vital de las personas; b) Que no exista evidencia científica "
                    "sobre su seguridad y eficacia clínica; c) Que no exista evidencia científica "
                    "sobre su efectividad clínica; d) Que su uso no haya sido autorizado por la "
                    "autoridad competente; e) Que se encuentren en fase de experimentación; f) Que "
                    "tengan que ser prestados en el exterior."
                ),
                "aplicacion": "Exclusiones TAXATIVAS del sistema (6 causales)",
                "keywords": ["exclusiones", "PBS", "UPC", "cobertura"],
            },
            "17": {
                "titulo": "Autonomía profesional",
                "texto": "Se garantiza la autonomía de los profesionales de la salud para adoptar decisiones sobre el diagnóstico y tratamiento de los pacientes que tienen a su cargo. Esta autonomía será ejercida en el marco de esquemas de autorregulación, la ética, la racionalidad y la evidencia científica. Se prohíbe todo constreñimiento, presión o restricción del ejercicio profesional que atente contra la autonomía de los profesionales de la salud.",
                "aplicacion": "Autonomía médica = derecho fundamental",
                "keywords": [
                    "autonomía médica",
                    "médico tratante",
                    "criterio clínico",
                    "diagnóstico",
                ],
            },
        },
        "verificada": "25-08-2026 arts. 15 y 17 contra el texto oficial (normograma SuperSalud)",
        "keywords": ["estatutaria", "derecho fundamental", "autonomía"],
    },
    "LEY 1709 DE 2014": {
        "nombre": "Ley 1709 de 2014",
        "titulo": "Reforma Código Penitenciario y Carcelario — atención en salud a PPL",
        "ambito": "Cobertura salud Población Privada de Libertad",
        "vigente": True,
        "articulos": {
            "65": {
                "titulo": "Modifícase el artículo 104 de la Ley 65 de 1993 — «Artículo 104. Acceso a la salud»",
                "texto": (
                    "Acceso a la salud. Las personas privadas de la libertad tendrán acceso a "
                    "todos los servicios del sistema general de salud de conformidad con lo "
                    "establecido en la ley sin discriminación por su condición jurídica. Se "
                    "garantizarán la prevención, diagnóstico temprano y tratamiento adecuado de "
                    "todas las patologías físicos o mentales. Cualquier tratamiento médico, "
                    "quirúrgico o psiquiátrico que se determine como necesario para el "
                    "cumplimiento de este fin será aplicado sin necesidad de resolución judicial "
                    "que lo ordene. En todo caso el tratamiento médico o la intervención "
                    "quirúrgica deberán realizarse garantizando el respeto a la dignidad humana "
                    "de las personas privadas de la libertad. En todos los centros de reclusión "
                    "se garantizará la existencia de una Unidad de Atención Primaria y de "
                    "Atención Inicial de Urgencias en Salud Penitenciaria y Carcelaria. Se "
                    "garantizará el tratamiento médico a la población en condición de "
                    "discapacidad que observe el derecho a la rehabilitación requerida, "
                    "atendiendo un enfoque diferencial de acuerdo a la necesidad específica.» "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: el otro revisor tiene razón en las "
                    "dos cosas. (a) El artículo 65 SÍ existe. (b) El epígrafe guardado, "
                    "«Atención en salud a PPL», es inventado: el artículo 65 de la Ley 1709 no "
                    "tiene epígrafe propio, es una norma modificatoria que empieza «Modifícase "
                    "el artículo 104 de la Ley 65 de 1993, el cual quedará así:» y el título del "
                    "artículo que introduce es «Acceso a "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["PPL", "penitenciario", "reclusos"],
    },
    "LEY 1562 DE 2012": {
        "nombre": "Ley 1562 de 2012",
        "titulo": "Modifica el Sistema de Riesgos Laborales",
        "ambito": "ARL — Riesgos Laborales",
        "vigente": True,
        "articulos": {
            "1": {
                "titulo": "Definiciones",
                "texto": (
                    "Sistema General de Riesgos Laborales: Es el conjunto de entidades públicas "
                    "y privadas, normas y procedimientos, destinados a prevenir, proteger y "
                    "atender a los trabajadores de los efectos de las enfermedades y los "
                    "accidentes que puedan ocurrirles con ocasión o como consecuencia del "
                    "trabajo que desarrollan. Las disposiciones vigentes de salud ocupacional "
                    "relacionadas con la prevención de los accidentes de trabajo y enfermedades "
                    "laborales y el mejoramiento de las condiciones de trabajo, hacen parte "
                    "integrante del Sistema General de Riesgos Laborales. Salud Ocupacional: Se "
                    "entenderá en adelante como Seguridad y Salud en el Trabajo, definida como "
                    "aquella disciplina que trata de la prevención de las lesiones y "
                    "enfermedades causadas por las condiciones de trabajo, y de la protección y "
                    "promoción de la salud de los trabajadores. Tiene por objeto mejorar las "
                    "condiciones y el medio ambiente de trabajo, así como la salud en el "
                    "trabajo, que conlleva la promoción y el mantenimiento del bienestar físico, "
                    "mental y social de los trabajadores en todas las ocupaciones. Programa de "
                    "Salud Ocupacional: en lo sucesivo se entenderá como el Sistema de Gestión "
                    "de la Seguridad y Salud en el Trabajo SG-SST. Este Sistema consiste en el "
                    "desarrollo de un proceso lógico y por etapas, basado en la mejora continua "
                    "y que incluye la política, la organización, la planificación, la "
                    "aplicación, la evaluación, la auditoría y las acciones de mejora con el "
                    "objetivo de anticipar, reconocer, evaluar y controlar los riesgos que "
                    "puedan afectar la seguridad y salud en el trabajo. PARÁGRAFO. El uso de las "
                    "anteriores definiciones no obsta para que no se mantengan los derechos ya "
                    "existentes con las definiciones anteriores. "
                ),
                "nota_de_verificacion": (
                    "Fui yo mismo a la fuente oficial y no pude refutar el hallazgo: el otro "
                    "revisor tiene razón. En el Normograma de la Supersalud y en la Secretaría "
                    "del Senado el artículo 1 de la Ley 1562 de 2012 aparece rotulado «ARTÍCULO "
                    "1o. Definiciones», de modo que el epígrafe guardado («Definiciones») es "
                    "correcto y no hay invención en el título. El problema está en el texto, por "
                    "dos razones. (1) Está retocado "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["ARL", "riesgos laborales", "Positiva", "Aurora"],
    },
    "LEY 352 DE 1997": {
        "nombre": "Ley 352 de 1997",
        "titulo": "Régimen de Salud de las Fuerzas Militares y Policía Nacional",
        "ambito": "Subsistema de Salud FF.MM. y Policía",
        "vigente": True,
        "articulos": {
            "7": {
                "titulo": "FUNCIONES",
                "texto": (
                    "Son funciones del CSSMP: a) Adoptar las políticas, planes, programas y "
                    "prioridades generales del SSMP; b) Señalar los lineamientos generales de "
                    "organización, orientación y funcionamiento de los subsistemas; c) Aprobar "
                    "el anteproyecto de presupuesto general de los subsistemas de salud de las "
                    "Fuerzas Militares y de la Policía Nacional, presentado por los respectivos "
                    "directores; d) Aprobar el Plan de Servicios de Sanidad Militar y Policial y "
                    "los planes complementarios de salud, con sujeción a los recursos "
                    "disponibles para la prestación del servicio de salud en cada uno de los "
                    "subsistemas; e) Determinar y reglamentar el funcionamiento de los fondos "
                    "cuenta que se crean por la presente Ley; f) Aprobar los parámetros de "
                    "administración, transferencia interna y aplicación de recursos para cada "
                    "uno de los subsistemas con base en los presupuestos disponibles; g) "
                    "<Literal INEXEQUIBLE>; h) Aprobar el monto de los pagos compartidos y "
                    "cuotas moderadoras para cada uno de los subsistemas a fin de racionalizar "
                    "el servicio de salud; i) Autorizar a las entidades y a las unidades que "
                    "conforman el SSMP la prestación de servicios de salud a terceros o a "
                    "entidades promotoras de salud y determinar los parámetros que aseguren la "
                    "atención preferencial de las necesidades de los afiliados y beneficiarios "
                    "del sistema; j) Adoptar los regímenes de referencia y contrarreferencia "
                    "para cada uno de los subsistemas; k) <Literal INEXEQUIBLE>; l) Dictar su "
                    "propio reglamento; m) Expedir los actos administrativos para el "
                    "cumplimiento de sus funciones; n) Las demás que le señale la ley. "
                ),
                "nota_de_verificacion": (
                    "El hallazgo del otro revisor es correcto y no pude refutarlo. (a) El "
                    "artículo 7o. SÍ existe en la Ley 352 de 1997. (b) El epígrafe guardado "
                    "«Subsistema de Salud» es falso: el epígrafe real es «FUNCIONES», y el "
                    "artículo enumera las funciones del Consejo Superior de Salud de las Fuerzas "
                    "Militares y de la Policía Nacional (CSSMP) en literales a) a n). (c) El "
                    "texto guardado no es literal ni siquiera u "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["FF.MM.", "fuerzas militares", "policía", "sanidad"],
    },
    "LEY 91 DE 1989": {
        "nombre": "Ley 91 de 1989",
        "titulo": "Fondo Nacional de Prestaciones Sociales del Magisterio",
        "ambito": "FOMAG — Docentes oficiales",
        "vigente": True,
        "keywords": ["FOMAG", "magisterio", "docentes"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    # ─── R52 B: ampliación catálogo legal ──────────────────────────────────
    # 25-08-2026: el lote de recepcion cito 3 veces la Ley 1164 de 2007 para
    # sostener la autonomia del medico tratante y el revisor la marco como
    # NORMA_INEXISTENTE — no porque no exista, sino porque el corpus no la
    # tenia. La ley es real (Diario Oficial, 3 de octubre de 2007) y su
    # articulo 26 dice justo lo que el dictamen le atribuye.
    "LEY 1164 DE 2007": {
        "nombre": "Ley 1164 de 2007 (Congreso de Colombia, 3 de octubre de 2007)",
        "titulo": "Disposiciones en materia del Talento Humano en Salud",
        "ambito": "Ejercicio profesional, autonomia y etica del personal de salud",
        "vigente": True,
        "articulos": {
            "26": {
                "titulo": "Acto propio de los profesionales de la salud",
                "texto": (
                    "Es el conjunto de acciones orientadas a la atención integral de salud, "
                    "aplicadas por el profesional autorizado legalmente para ejercerlas. El acto "
                    "profesional se caracteriza por la autonomía profesional y la relación entre "
                    "el profesional de la salud y el usuario. Esta relación de asistencia en salud "
                    "genera una obligación de medio, basada en la competencia profesional."
                ),
            },
            "35": {
                "titulo": "De los principios éticos y bioéticos",
                "texto": (
                    "Además de los principios rectores consagrados en la Constitución Política, "
                    "son requisitos de quien ejerce una profesión u ocupación en salud, la "
                    "veracidad, la igualdad, la autonomía, la beneficencia, el mal menor, la no "
                    "maleficencia, la totalidad y la causa de doble efecto: (…) De autonomía: El "
                    "personal de salud debe ejercer su capacidad para deliberar, decidir y actuar."
                ),
            },
        },
        "notas": (
            "Es el respaldo legal de la autonomia del medico tratante frente a una glosa de "
            "pertinencia: el articulo 26 define el acto profesional como caracterizado por la "
            "autonomia. Acompana al articulo 17 de la Ley 1751 de 2015, no lo reemplaza."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": [
            "talento humano en salud",
            "autonomia profesional",
            "acto propio",
            "medico tratante",
            "pertinencia",
            "etica",
        ],
    },
    "LEY 23 DE 1981": {
        "nombre": "Ley 23 de 1981",
        "titulo": "Normas en materia de Ética Médica",
        "ambito": "Ética profesional médica — historia clínica",
        "vigente": True,
        "articulos": {
            "34": {
                "titulo": "Historia clínica",
                "texto": "La historia clínica es el registro obligatorio de las condiciones de salud del paciente. Es un documento privado sometido a reserva que únicamente puede ser conocido por terceros previa autorización del paciente o en los casos previstos por la ley.",
            },
        },
        "verificada": "25-08-2026 art. 34 contra el texto oficial — coincide literalmente",
        "keywords": ["ética médica", "historia clínica", "secreto profesional", "reserva"],
    },
    "LEY 715 DE 2001": {
        "nombre": "Ley 715 de 2001",
        "titulo": "Sistema General de Participaciones — recursos para salud",
        "ambito": "Distribución competencias y recursos del SGP en salud",
        "vigente": True,
        "keywords": ["SGP", "participaciones", "recursos", "competencias territoriales"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "LEY 80 DE 1993": {
        "nombre": "Ley 80 de 1993 (Estatuto General de Contratación)",
        "titulo": "Estatuto General de la Contratación de la Administración Pública",
        "ambito": "Contratos estatales — aplicable a ESE HUS por ser ESE pública",
        "vigente": True,
        "articulos": {
            "23": {
                "titulo": "DE LOS PRINCIPIOS EN LAS ACTUACIONES CONTRACTUALES DE LAS ENTIDADES ESTATALES",
                "texto": (
                    "Las actuaciones de quienes intervengan en la contratación estatal se "
                    "desarrollarán con arreglo a los principios de transparencia, economía y "
                    "responsabilidad y de conformidad con los postulados que rigen la función "
                    "administrativa. Igualmente, se aplicarán en las mismas las normas que "
                    "regulan la conducta de los servidores públicos, las reglas de "
                    "interpretación de la contratación, los principios generales del derecho y "
                    "los particulares del derecho administrativo. "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: el otro revisor tiene razón. (a) El "
                    "artículo 23 SÍ existe en la Ley 80 de 1993 y abre el Capítulo II «DE LOS "
                    "PRINCIPIOS DE LA CONTRATACIÓN ESTATAL». (b) El epígrafe guardado está MAL: "
                    "el real, idéntico en las dos fuentes oficiales consultadas, es «DE LOS "
                    "PRINCIPIOS EN LAS ACTUACIONES CONTRACTUALES DE LAS ENTIDADES ESTATALES», "
                    "mientras el corpus guarda «Princi "
                ),
                "keywords": [],
            },
            "27": {
                "titulo": "DE LA ECUACIÓN CONTRACTUAL",
                "texto": (
                    "En los contratos estatales se mantendrá la igualdad o equivalencia entre "
                    "derechos y obligaciones surgidos al momento de proponer o de contratar, "
                    "según el caso. Si dicha igualdad o equivalencia se rompe por causas no "
                    "imputables a quien resulte afectado, las partes adoptarán en el menor "
                    "tiempo posible las medidas necesarias para su restablecimiento. // Para "
                    "tales efectos, las partes suscribirán los acuerdos y pactos necesarios "
                    "sobre cuantía, condiciones y forma de pago de gastos adicionales, "
                    "reconocimiento de costos financieros e intereses, si a ello hubiere lugar, "
                    "ajustando la cancelación a las disponibilidades de la apropiación de que "
                    "trata el numeral 14 del artículo 25. En todo caso, las entidades deberán "
                    "adoptar las medidas necesarias que aseguren la efectividad de estos pagos y "
                    "reconocimientos al contratista en la misma o en la siguiente vigencia de "
                    "que se trate. "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: el revisor tiene razón en los dos "
                    "puntos. (a) El artículo 27 SÍ existe y está vigente, sin notas de "
                    "derogatoria ni de modificación (solo aparecen anotaciones de "
                    "«Jurisprudencia Vigencia» y «Concordancias»). (b) El EPÍGRAFE guardado está "
                    "mal: en el texto oficial dice exactamente «ARTÍCULO 27. DE LA ECUACIÓN "
                    "CONTRACTUAL.», sin el añadido «y equilibrio económico "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": [
            "contratación estatal",
            "Ley 80",
            "contrato interadministrativo",
            "ESE pública",
        ],
    },
    "LEY 1150 DE 2007": {
        "nombre": "Ley 1150 de 2007",
        "titulo": "Medidas para la eficiencia y transparencia en la Ley 80 de 1993",
        "ambito": "Contratación estatal — modalidades de selección y régimen aplicable",
        "vigente": True,
        "keywords": ["contratación estatal", "selección abreviada", "régimen ESE", "Ley 1150"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "DECRETO 1082 DE 2015": {
        "nombre": "Decreto 1082 de 2015 (DUR Planeación)",
        "titulo": "Decreto Único Reglamentario del sector Administrativo de Planeación Nacional",
        "ambito": "Contratación estatal — reglamentación operativa",
        "vigente": True,
        "articulos": {
            "2.2.1.2.1.4.4": {
                "titulo": "Convenios o contratos interadministrativos",
                "texto": (
                    "La modalidad de selección para la contratación entre Entidades Estatales es "
                    "la contratación directa; y en consecuencia, le es aplicable lo establecido "
                    "en el artículo 2.2.1.2.1.4.1 del presente decreto. Cuando la totalidad del "
                    "presupuesto de una Entidad Estatal hace parte del presupuesto de otra con "
                    "ocasión de un convenio o contrato interadministrativo, el monto del "
                    "presupuesto de la primera deberá deducirse del presupuesto de la segunda "
                    "para determinar la capacidad contractual de las Entidades Estatales. "
                    "(Decreto 1510 de 2013, artículo 76) "
                ),
                "nota_de_verificacion": (
                    "Verifiqué yo mismo el texto oficial del Decreto 1082 de 2015 y el hallazgo "
                    "del otro revisor se confirma en los tres puntos. (a) El artículo "
                    "2.2.1.2.1.4.4 SÍ existe: está en el Libro 2, Parte 2, Título 1, Capítulo 2, "
                    "Sección 1, Subsección 4 «CONTRATACIÓN DIRECTA». (b) El epígrafe guardado "
                    "(«Contratación de prestadores de servicios de salud») es FALSO; el epígrafe "
                    "real es «CONVENIOS O CONTRATOS INTE "
                ),
                "keywords": [],
            },
            "2.2.1.2.1.4.8": {
                "titulo": "Contratación directa cuando no exista pluralidad de oferentes",
                "texto": (
                    "Se considera que no existe pluralidad de oferentes cuando existe solamente "
                    "una persona que puede proveer el bien o el servicio por ser titular de los "
                    "derechos de propiedad industrial o de los derechos de autor, o por ser "
                    "proveedor exclusivo en el territorio nacional. Estas circunstancias deben "
                    "constar en el estudio previo que soporta la contratación. (Decreto 1510 de "
                    "2013, artículo 80)"
                ),
                "aplicacion": (
                    "No hay pluralidad de oferentes cuando una sola persona puede proveer el bien "
                    "o servicio, por ser titular de los derechos o proveedor exclusivo en el país. "
                    "OJO: las ESE contratan por el derecho privado (Ley 100, art. 195, num. 6); si "
                    "este decreto le aplica al HUS lo dice Jurídica (P-285)."
                ),
                "keywords": [
                    "proveedor exclusivo",
                    "pluralidad de oferentes",
                    "contratación directa",
                    "cotizaciones",
                ],
            },
        },
        "verificada": (
            "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se "
            "corrigió · 01-12-2026 (MG-36, el Decreto 780 de la Fase 1): arts. "
            "2.2.1.2.1.4.8, texto literal del normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/decreto_1082_2015.htm)"
        ),
        "keywords": ["contratación estatal", "DUR", "servicios de salud", "Decreto 1082"],
    },
    "LEY 599 DE 2000": {
        "nombre": "Ley 599 de 2000 (Código Penal)",
        "titulo": "Código Penal — delitos contra la fe pública y el patrimonio",
        "ambito": "Falsedad documental, fraude y peculado en glosas",
        "vigente": True,
        "articulos": {
            "286": {
                "titulo": "FALSEDAD IDEOLOGICA EN DOCUMENTO PÚBLICO",
                "texto": (
                    "El servidor público que en ejercicio de sus funciones, al extender "
                    "documento público que pueda servir de prueba, consigne una falsedad o calle "
                    "total o parcialmente la verdad, incurrirá en prisión de sesenta y cuatro "
                    "(64) a ciento cuarenta y cuatro (144) meses e inhabilitación para el "
                    "ejercicio de derechos y funciones públicas de ochenta (80) a ciento ochenta "
                    "(180) meses. (Penas aumentadas por el artículo 14 de la Ley 890 de 2004, a "
                    "partir del 1o. de enero de 2005.) "
                ),
                "nota_de_verificacion": (
                    "Fui a la fuente oficial y el hallazgo del otro revisor queda confirmado. El "
                    "artículo 286 SÍ existe en la Ley 599 de 2000 y el epígrafe guardado es "
                    "correcto en sustancia (la norma lo imprime en mayúsculas y sin tilde: "
                    "«FALSEDAD IDEOLOGICA EN DOCUMENTO PÚBLICO»), así que el título no está "
                    "inventado, solo con otra ortografía. El problema es el TEXTO: el corpus "
                    "guarda la redacción ORIGINAL de 2000, de "
                ),
                "keywords": [],
            },
            "289": {
                "titulo": "Falsedad en documento privado",
                "texto": (
                    "El que falsifique documento privado que pueda servir de prueba, incurrirá, "
                    "si lo usa, en prisión de dieciséis (16) a ciento ocho (108) meses. "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: la fuente oficial le da la razón. "
                    "(a) EXISTENCIA — El artículo 289 SÍ existe en la Ley 599 de 2000 (Código "
                    "Penal), Título IX «De los delitos contra la fe pública», Capítulo III «De "
                    "la falsedad en documentos». (b) EPÍGRAFE — El epígrafe guardado, «Falsedad "
                    "en documento privado», es el REAL. En el texto de la Secretaría del Senado "
                    "aparece como «ARTÍCULO 289. "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["código penal", "falsedad documental", "fraude", "peculado"],
    },
    "LEY 1474 DE 2011": {
        "nombre": "Ley 1474 de 2011 (Estatuto Anticorrupción)",
        "titulo": "Normas para fortalecer mecanismos de prevención de la corrupción",
        "ambito": "Anticorrupción — recobros y facturación pública",
        "vigente": True,
        "keywords": ["anticorrupción", "estatuto", "transparencia", "recobros"],
    },
    "LEY 1581 DE 2012": {
        "nombre": "Ley 1581 de 2012",
        "titulo": "Régimen general de protección de datos personales (Habeas Data)",
        "ambito": "Datos sensibles del paciente — historia clínica digital",
        "vigente": True,
        "keywords": ["habeas data", "datos personales", "datos sensibles", "tratamiento"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "LEY 1755 DE 2015": {
        "nombre": "Ley 1755 de 2015",
        "titulo": "Reglamentación del derecho fundamental de petición",
        "ambito": "Términos para responder peticiones de pacientes y entidades",
        "vigente": True,
        "articulos": {
            "14": {
                "titulo": "Términos para resolver las distintas modalidades de peticiones",
                "texto": (
                    "Artículo 14. Términos para resolver las distintas modalidades de "
                    "peticiones. Salvo norma legal especial y so pena de sanción disciplinaria, "
                    "toda petición deberá resolverse dentro de los quince (15) días siguientes a "
                    "su recepción. Estará sometida a término especial la resolución de las "
                    "siguientes peticiones: 1. Las peticiones de documentos y de información "
                    "deberán resolverse dentro de los diez (10) días siguientes a su recepción. "
                    "Si en ese lapso no se ha dado respuesta al peticionario, se entenderá, para "
                    "todos los efectos legales, que la respectiva solicitud ha sido aceptada y, "
                    "por consiguiente, la administración ya no podrá negar la entrega de dichos "
                    "documentos al peticionario, y como consecuencia las copias se entregarán "
                    "dentro de los tres (3) días siguientes. 2. Las peticiones mediante las "
                    "cuales se eleva una consulta a las autoridades en relación con las materias "
                    "a su cargo deberán resolverse dentro de los treinta (30) días siguientes a "
                    "su recepción. PARÁGRAFO. Cuando excepcionalmente no fuere posible resolver "
                    "la petición en los plazos aquí señalados, la autoridad debe informar esta "
                    "circunstancia al interesado, antes del vencimiento del término señalado en "
                    "la ley expresando los motivos de la demora y señalando a la vez el plazo "
                    "razonable en que se resolverá o dará respuesta, que no podrá exceder del "
                    "doble del inicialmente previsto. "
                ),
                "nota_de_verificacion": (
                    "INTENTÉ REFUTARLO Y NO PUDE: el otro revisor tiene razón en los tres "
                    "puntos. Descargué la norma yo mismo de dos fuentes oficiales y el texto "
                    "coincide palabra por palabra entre ellas. 1) EPÍGRAFE: el guardado dice "
                    "«Términos para resolver». El real, idéntico en Senado y en Normograma "
                    "SuperSalud, es «Términos para resolver las distintas modalidades de "
                    "peticiones». Confirmado: el epígrafe guardado es "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["derecho de petición", "términos", "respuesta", "Ley 1755"],
    },
    "LEY 1437 DE 2011 (CPACA)": {
        "nombre": "Ley 1437 de 2011 (CPACA)",
        "titulo": "Código de Procedimiento Administrativo y de lo Contencioso Administrativo",
        "ambito": "Actuaciones administrativas — procedimiento ante la administración",
        "vigente": True,
        "articulos": {
            "14": {
                "titulo": "Términos para resolver las distintas modalidades de peticiones",
                "texto": (
                    "Salvo norma legal especial y so pena de sanción disciplinaria, toda "
                    "petición deberá resolverse dentro de los quince (15) días siguientes a su "
                    "recepción. Estará sometida a término especial la resolución de las "
                    "siguientes peticiones: 1. Las peticiones de documentos y de información "
                    "deberán resolverse dentro de los diez (10) días siguientes a su recepción. "
                    "Si en ese lapso no se ha dado respuesta al peticionario, se entenderá, para "
                    "todos los efectos legales, que la respectiva solicitud ha sido aceptada y, "
                    "por consiguiente, la administración ya no podrá negar la entrega de dichos "
                    "documentos al peticionario, y como consecuencia las copias se entregarán "
                    "dentro de los tres (3) días siguientes. 2. Las peticiones mediante las "
                    "cuales se eleva una consulta a las autoridades en relación con las materias "
                    "a su cargo deberán resolverse dentro de los treinta (30) días siguientes a "
                    "su recepción. PARÁGRAFO. Cuando excepcionalmente no fuere posible resolver "
                    "la petición en los plazos aquí señalados, la autoridad debe informar esta "
                    "circunstancia al interesado, antes del vencimiento del término señalado en "
                    "la ley expresando los motivos de la demora y señalando a la vez el plazo "
                    "razonable en que se resolverá o dará respuesta, que no podrá exceder del "
                    "doble del inicialmente previsto. [Nota de vigencia obligatoria en la cita: "
                    "artículo modificado por el artículo 1 de la Ley 1755 de 2015.] "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: el otro revisor tiene razón en los "
                    "dos puntos. (a) El artículo 14 SÍ existe. (b) El epígrafe real es «TÉRMINOS "
                    "PARA RESOLVER LAS DISTINTAS MODALIDADES DE PETICIONES»; el corpus lo tenía "
                    "truncado como «Términos para resolver peticiones». (c) El texto guardado NO "
                    "es literal: es un resumen. Le falta el encabezado, que es la regla general "
                    "y va PRIMERO («Salvo nor "
                ),
                "keywords": [],
            },
            "164": {
                "titulo": "OPORTUNIDAD PARA PRESENTAR LA DEMANDA",
                "texto": (
                    "La demanda deberá ser presentada: 1. En cualquier tiempo, cuando: a) Se "
                    "pretenda la nulidad en los términos del artículo 137 de este Código; (…) f) "
                    "En los demás casos expresamente establecidos en la ley. 2. En los "
                    "siguientes términos, so pena de que opere la caducidad: (…) d) Cuando se "
                    "pretenda la nulidad y restablecimiento del derecho, la demanda deberá "
                    "presentarse dentro del término de cuatro (4) meses contados a partir del "
                    "día siguiente al de la comunicación, notificación, ejecución o publicación "
                    "del acto administrativo, según el caso, salvo las excepciones establecidas "
                    "en otras disposiciones legales; (…) i) Cuando se pretenda la reparación "
                    "directa, la demanda deberá presentarse dentro del término de dos (2) años, "
                    "contados a partir del día siguiente al de la ocurrencia de la acción u "
                    "omisión causante del daño, o de cuando el demandante tuvo o debió tener "
                    "conocimiento del mismo si fue en fecha posterior y siempre que pruebe la "
                    "imposibilidad de haberlo conocido en la fecha de su ocurrencia. Sin "
                    "embargo, el término para formular la pretensión de reparación directa "
                    "derivada del delito de desaparición forzada, se contará a partir de la "
                    "fecha en que aparezca la víctima o en su defecto desde la ejecutoria del "
                    "fallo definitivo adoptado en el proceso penal, sin perjuicio de que la "
                    "demanda con tal pretensión pueda intentarse desde el momento en que "
                    "ocurrieron los hechos que dieron lugar a la desaparición; j) En las "
                    "relativas a contratos el término para demandar será de dos (2) años que se "
                    "contarán a partir del día siguiente a la ocurrencia de los motivos de hecho "
                    "o de derecho que les sirvan de fundamento. Cuando se pretenda la nulidad "
                    "absoluta o relativa del contrato, el término para demandar será de dos (2) "
                    "años que se empezarán a contar desde el día siguiente al de su "
                    "perfeccionamiento. En todo caso, podrá demandarse la nulidad absoluta del "
                    "contrato mientras este se encuentre vigente. En los siguientes contratos, "
                    "el término de dos (2) años se contará así: i) En los de ejecución "
                    "instantánea desde el día siguiente a cuando se cumplió o debió cumplirse el "
                    "objeto del contrato; ii) En los que no requieran de liquidación, desde el "
                    "día siguiente al de la terminación del contrato por cualquier causa; iii) "
                    "En los que requieran de liquidación y esta sea efectuada de común acuerdo "
                    "por las partes, desde el día siguiente al de la firma del acta; iv) En los "
                    "que requieran de liquidación y esta sea efectuada unilateralmente por la "
                    "administración, desde el día siguiente al de la ejecutoria del acto "
                    "administrativo que la apruebe; v) En los que requieran de liquidación y "
                    "esta no se logre por mutuo acuerdo o no se practique por la administración "
                    "unilateralmente, una vez cumplido el término de dos (2) meses contados a "
                    "partir del vencimiento del plazo convenido para hacerlo bilateralmente o, "
                    "en su defecto, del término de los cuatro (4) meses siguientes a la "
                    "terminación del contrato o la expedición del acto que lo ordene o del "
                    "acuerdo que la disponga; k) Cuando se pretenda la ejecución con títulos "
                    "derivados del contrato, de decisiones judiciales proferidas por la "
                    "Jurisdicción de lo Contencioso Administrativo en cualquier materia y de "
                    "laudos arbitrales contractuales estatales, el término para solicitar su "
                    "ejecución será de cinco (5) años contados a partir de la exigibilidad de la "
                    "obligación en ellos contenida; l) <Literal modificado por el artículo 43 de "
                    "la Ley 2195 de 2022, corregido por el artículo 1 del Decreto 1463 de 2022. "
                    "El nuevo texto es el siguiente:> Cuando se pretenda repetir para recuperar "
                    "lo pagado como consecuencia de una condena, conciliación u otra forma de "
                    "terminación de un conflicto, el termino será de cinco (5) años, contados a "
                    "partir del día siguiente de la fecha del pago, o, a más tardar desde el "
                    "vencimiento del plazo con que cuenta la administración para el pago de "
                    "condenas de conformidad con lo previsto en este Código. "
                ),
                "nota_de_verificacion": (
                    "NO logré refutar al otro revisor: tiene razón en los dos puntos, y lo "
                    "comprobé yo mismo bajando la Ley 1437 de 2011 del normograma oficial de la "
                    "Superintendencia Nacional de Salud (HTTP 200, 720 KB, descarga propia, no "
                    "reutilicé archivos de otra sesión). (a) EXISTENCIA: el artículo 164 SÍ "
                    "existe en la Ley 1437 de 2011, y está vigente. (b) EPÍGRAFE: el guardado "
                    "(«Caducidad — pretensión por repara "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["CPACA", "procedimiento administrativo", "actuación", "caducidad"],
    },
    "LEY 1798 DE 2016": {
        "nombre": "Ley 1798 de 2016",
        "titulo": "Acceso de personas con discapacidad a servicios de salud — pago oportuno",
        "ambito": "Derechos de las personas con discapacidad en salud",
        "vigente": True,
        "keywords": ["discapacidad", "acceso", "pago oportuno", "barreras"],
    },
    "LEY 2294 DE 2023": {
        "nombre": "Ley 2294 de 2023",
        "titulo": "Plan Nacional de Desarrollo 2022–2026 'Colombia Potencia Mundial de la Vida'",
        "ambito": "PND — política pública de salud y giro directo a IPS",
        "vigente": True,
        "keywords": ["PND", "Plan Nacional de Desarrollo", "giro directo", "salud preventiva"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    # Ronda 15 (25-jun-2026, Bug P v2): leyes reales que el verifier
    # marcaba como inexistentes en producción.
    "LEY 1388 DE 2010": {
        "nombre": "Ley 1388 de 2010 (Cáncer infantil)",
        "titulo": "Derechos del menor con cáncer — acceso pleno a tratamientos oncológicos",
        "ambito": "Pediatría oncológica — protección reforzada del NNA",
        "vigente": True,
        "notas": "Garantiza la cobertura integral del tratamiento oncológico en menores (quimio, radio, cirugía, trasplante, terapias avanzadas) sin barreras administrativas. Reglamentada por Resolución 1383/2013.",
        "keywords": [
            "Ley 1388",
            "cáncer infantil",
            "pediatría oncológica",
            "atención integral menor",
        ],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "LEY 1392 DE 2010": {
        "nombre": "Ley 1392 de 2010 (Enfermedades huérfanas)",
        "titulo": "Reconocimiento, atención e investigación de enfermedades huérfanas",
        "ambito": "Enfermedades huérfanas (raras) — hemofilia, Gaucher, Pompe, etc.",
        "vigente": True,
        "notas": "Reconoce las enfermedades huérfanas como problema de salud pública con tratamiento prioritario. Las barreras administrativas (CTC vencido, MIPRES extemporáneo) NO son oponibles a la continuidad del tratamiento. Reglamentada por Decreto 1954/2012.",
        "keywords": ["Ley 1392", "enfermedades huérfanas", "raras", "hemofilia", "Gaucher"],
    },
    "LEY 1616 DE 2013": {
        "nombre": "Ley 1616 de 2013 (Salud Mental)",
        "titulo": "Ley de Salud Mental — atención integral en salud mental",
        "ambito": "Salud mental — derechos del paciente psiquiátrico",
        "vigente": True,
        "articulos": {
            "art_11": {
                "titulo": "ACCIONES COMPLEMENTARIAS PARA LA ATENCIÓN INTEGRAL",
                "texto": (
                    "TEXTO VIGENTE (modificado por el artículo 12 de la Ley 2460 de 2025): "
                    "«ARTÍCULO 11. ACCIONES COMPLEMENTARIAS PARA LA ATENCIÓN INTEGRAL. <Artículo "
                    "modificado por el artículo 12 de la Ley 2460 de 2025. El nuevo texto es el "
                    "siguiente:> La atención integral en salud mental no se reducirá a un "
                    "tratamiento médico, psicológico o psiquiátrico, y se llevará a cabo con un "
                    "enfoque biopsicosocial y comunitario e incluirá acciones complementarias al "
                    "tratamiento tales como la integración familiar, social, laboral, educativa "
                    "y en actividades culturales, físicas, deportivas y/o recreativas. Para tal "
                    "efecto, el Ministerio de Salud y Protección en coordinación con el "
                    "Ministerio de Educación garantizará la incorporación del enfoque "
                    "promocional de la Calidad de Vida y la acción transectorial e "
                    "intersectorial necesaria como elementos fundamentales en el diseño, "
                    "implementación y evaluación de las acciones complementarias para la "
                    "atención integral en salud mental, y deberá incluir la educación emocional, "
                    "sensibilización y prevención de todo tipo de violencia. Para promover los "
                    "entornos protectores pana [sic] la salud mental, los entes territoriales y "
                    "las autoridades en temas de salud y educación de los niveles nacional, "
                    "departamental, distrital y municipal, armonizarán y articularán sus "
                    "campañas de prevención, sensibilización, orientación y capacitación, y "
                    "convocarán a participar a organizaciones sociales, étnicas y comunitarias, "
                    "a familias, a cuidadores y a otros actores interesados. Estas "
                    "capacitaciones deberán considerar las rutas de atención en salud mental, "
                    "educación emocional, sensibilización y prevención de todo tipo de violencia "
                    "y promover elementos básicos de autocuidado, incluyendo la promoción de "
                    "factores protectores, la atención en situaciones de crisis y los primeros "
                    "auxilios psicológicos, sin perjuicio de los demás ternos [sic] que se "
                    "definan en el marco de su autonomía.» TEXTO ORIGINAL DE LA LEY 1616 DE 2013 "
                    "(aplicable a servicios anteriores a la reforma de 2025): «ARTÍCULO 11. "
                    "ACCIONES COMPLEMENTARIAS PARA LA ATENCIÓN INTEGRAL. La atención integral en "
                    "salud mental incluirá acciones complementarias al tratamiento tales como la "
                    "integración familiar, social, laboral y educativa. Para tal efecto, el "
                    "Ministerio de Salud y Protección Social, garantizará la incorporación del "
                    "enfoque promocional de la Calidad de Vida y la acción transectorial e "
                    "intersectorial necesaria como elementos fundamentales en el diseño, "
                    "implementación y evaluación de las acciones complementarias para la "
                    "atención integral en salud mental.» CITA CORRECTA SI SE NECESITA "
                    "CONSENTIMIENTO INFORMADO EN SALUD MENTAL (artículo 6, Derechos de las "
                    "personas): «13. Derecho a exigir que sea tenido en cuenta el consentimiento "
                    "informado para recibir el tratamiento. 14. Derecho a no ser sometido a "
                    "ensayos clínicos ni tratamientos experimentales sin su consentimiento "
                    "informado.» "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: es correcto en todo. Descargué y "
                    "verifiqué yo mismo DOS fuentes oficiales independientes: 1) Ley 1616 de "
                    "2013 original firmada, publicada por el Ministerio de Salud (PDF de 17 "
                    "páginas, ley-1616-del-21-de-enero-2013.pdf). 2) Compilación vigente de la "
                    "Secretaría del Senado (ley_1616_2013.html, última actualización 15 de "
                    "agosto de 2026), que ya incorpora la Ley "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": [
            "Ley 1616",
            "salud mental",
            "psiquiatría",
            "consentimiento",
            "internación involuntaria",
        ],
    },
    "LEY 2015 DE 2020": {
        "nombre": "Ley 2015 de 2020 (Congreso de la República, 31 de enero)",
        "titulo": (
            "Por medio del cual se crea la Historia Clínica Electrónica interoperable y se "
            "dictan otras disposiciones"
        ),
        "ambito": "Historia clínica electrónica interoperable",
        "vigente": True,
        "notas": (
            "Diario Oficial 51.213 del 31-01-2020. Art. 16: rige desde su promulgación. La "
            "desarrolla el Resumen Digital de Atención (Res. 1888 de 2025, modificada por "
            "la Res. 1799 de 2026). Ficha sin artículos: los que se vayan a citar en un "
            "escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (ley_2015_2020): encabezado, Diario Oficial "
            "y notas de vigencia · 01-12-2026 (Fase 1, MG-36): arts. 1, 2, 16, texto "
            "literal del normograma de la Supersalud (ley_2015_2020.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/ley_2015_2020.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 16. VIGENCIA.»"
        ),
        "ultimo_articulo": 16,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente ley tiene por objeto regular la Interoperabilidad de la Historia "
                    "Clínica Electrónica (IHCE), a través de la cual se intercambiarán los "
                    "elementos de datos clínicos relevantes, así como los documentos y expedientes "
                    "clínicos del curso de vida de cada persona. A través de la Historia Clínica "
                    "Electrónica se facilitará, agilizará y garantizará el acceso y ejercicio de "
                    "los derechos a la salud y a la información de las personas, respetando el "
                    "Hábeas Data y la reserva de la misma. PARÁGRAFO. El Ministerio de Salud y "
                    "Protección Social reglamentará los datos clínicos relevantes."
                ),
                "aplicacion": (
                    "Crea la interoperabilidad de la historia clínica electrónica: el intercambio "
                    "de los datos y documentos clínicos de cada persona."
                ),
                "keywords": ["interoperabilidad", "HCE", "intercambio de datos clínicos"],
            },
            "2": {
                "titulo": "Definiciones",
                "texto": (
                    "Historia Clínica Electrónica: es el registro integral y cronológico de las "
                    "condiciones de salud del paciente, que se encuentra contenido en sistemas de "
                    "información y aplicaciones de software con capacidad de comunicarse, "
                    "intercambiar datos y brindar herramientas para la utilización de la "
                    "información refrendada con firma digital del profesional tratante. Su "
                    "almacenamiento, actualización y uso se efectúa en estrictas condiciones de "
                    "seguridad, integridad, autenticidad, confiabilidad, exactitud, "
                    "inteligibilidad, conservación, disponibilidad y acceso, de conformidad con la "
                    "normatividad vigente. Interoperabilidad: capacidad de varios sistemas o "
                    "componentes para intercambiar información, entender estos datos y "
                    "utilizarlos. De este modo, la información es compartida y está accesible "
                    "desde cualquier punto de la red asistencial en la que se requiera su consulta "
                    "y se garantiza la coherencia y calidad de los datos en todo el sistema, con "
                    "el consiguiente beneficio para la continuidad asistencial y la seguridad del "
                    "paciente."
                ),
                "aplicacion": (
                    "Qué es la historia clínica electrónica (con firma digital del profesional "
                    "tratante) y qué es la interoperabilidad."
                ),
                "keywords": ["definiciones", "HCE", "firma digital", "interoperabilidad"],
            },
            "16": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente ley rige desde su promulgación y deroga las normas que le sean "
                    "contrarias."
                ),
                "aplicacion": "Rige desde su promulgación; es del 31 de enero de 2020.",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["historia clínica electrónica", "interoperabilidad", "IHCE", "Ley 2015"],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  DECRETOS
# ═══════════════════════════════════════════════════════════════════

DECRETOS = {
    # ── Cargadas el 25-08-2026 ──────────────────────────────────────────
    # Los prompts del motor ya le ofrecian estas normas a la IA, pero no
    # estaban en el corpus con que se revisan las citas. Resultado: la IA las
    # citaba (porque se lo pedimos) y el revisor las marcaba en rojo como
    # "norma inexistente" sobre un dictamen que podia estar bien. Verificadas
    # una por una contra fuente oficial antes de cargarlas.
    "DECRETO 1477 DE 2014": {
        "nombre": "Decreto 1477 de 2014 (Ministerio del Trabajo)",
        "titulo": "Tabla de Enfermedades Laborales",
        "ambito": "Discusion de origen: laboral o comun",
        "vigente": True,
        "notas": (
            "Sirve para sustentar de quien es la cuenta cuando la EPS glosa una atencion alegando "
            "origen laboral: la tabla dice que enfermedades se presumen laborales."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["tabla de enfermedades laborales", "origen", "ARL"],
    },
    "DECRETO 1352 DE 2013": {
        "nombre": "Decreto 1352 de 2013 (Ministerio del Trabajo)",
        "titulo": "Juntas de Calificacion de Invalidez",
        "ambito": "Quien decide la controversia de origen",
        "vigente": True,
        "notas": (
            "Sirve en glosas de ARL: si la aseguradora alega que el evento no fue laboral sino "
            "comun, esa discusion la resuelven las Juntas de Calificacion, no la auditoria de "
            "cuentas."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["juntas de calificacion", "origen", "invalidez", "ARL"],
    },
    "DECRETO 1142 DE 2016": {
        "nombre": "Decreto 1142 de 2016 (Presidencia — sector Justicia)",
        "titulo": "Atencion en salud de la poblacion privada de la libertad",
        "ambito": "PPL — servicios a cargo del fondo de atencion en salud",
        "vigente": True,
        "notas": (
            "Sustenta que los servicios de salud de las personas privadas de la libertad se "
            "prestan y se pagan por el esquema especial del INPEC/USPEC, no por el PBS regular."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["PPL", "privados de la libertad", "INPEC", "modelo de atencion"],
    },
    "DECRETO 2462 DE 2013": {
        "nombre": "Decreto 2462 de 2013 (Presidencia — sector Salud)",
        "titulo": "Estructura de la Superintendencia Nacional de Salud",
        "ambito": "Inspeccion y vigilancia sobre EPS e IPS",
        "vigente": False,
        "derogada_por": (
            "figura como no vigente; verificar la norma que reestructuro la Supersalud antes de "
            "citarlo"
        ),
        "notas": (
            "Servia para senalar que dependencia de la Supersalud ejerce la inspeccion y "
            "vigilancia. Revisar la norma que lo reemplazo antes de citarlo."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["Supersalud", "inspeccion y vigilancia", "estructura"],
    },
    # 11-jun-2026: el texto fijo DMBUG cita el art. 71 del Estatuto
    # Orgánico del Presupuesto (defensa "agotamiento presupuestal es
    # responsabilidad del contratante") y el verifier lo marcaba
    # NORMA_INEXISTENTE ALTA por no estar en el corpus — falso positivo
    # que tumbaba la EVIDENCIA del dictamen a C sobre un texto curado.
    "DECRETO 111 DE 1996": {
        "nombre": "Decreto 111 de 1996",
        "titulo": "Estatuto Orgánico del Presupuesto (compila Leyes 38/1989, 179/1994 y 225/1995)",
        "ambito": "Gestión presupuestal de entidades públicas — defensa contra glosas por 'agotamiento presupuestal'",
        "vigente": True,
        "articulos": {
            "71": {
                "titulo": "Certificado de disponibilidad presupuestal",
                "texto": "Todos los actos administrativos que afecten las apropiaciones presupuestales deberán contar con certificados de disponibilidad previos que garanticen la existencia de apropiación suficiente para atender estos gastos.",
                "aplicacion": "La gestión de apropiaciones presupuestales es obligación del contratante público; el agotamiento del valor comprometido no se traslada al prestador ni extingue las tarifas pactadas",
                "keywords": ["presupuesto", "apropiación", "disponibilidad", "agotamiento", "CDP"],
            },
        },
        "verificada": "25-08-2026 art. 71 contra el texto oficial — coincide literalmente",
        "keywords": [
            "estatuto orgánico",
            "presupuesto",
            "apropiaciones",
            "agotamiento presupuestal",
        ],
    },
    # 25-08-2026 — CORREGIDO CONTRA LA FUENTE OFICIAL.
    # La segunda auditoría del lote del día encontró que el motor citaba el
    # «Artículo 20 del Decreto 4747 de 2007» como si regulara el trámite de
    # glosas — en las 28 respuestas de ratificación, el 100 %. Se contrastó
    # con el texto del decreto publicado por MinSalud y los TRES artículos que
    # tenía cargados este corpus estaban mal, con encabezado y texto
    # inventados:
    #
    #   Art. 11 decía «Atención de urgencias»            → es «Verificación de
    #                                                       derechos de los usuarios»
    #   Art. 20 decía «Trámite de glosas — conciliación» → es «RIPS»
    #   Art. 21 decía «Pago durante trámite de glosas»   → es «Soportes de las facturas»
    #
    # El trámite de glosas está en el Art. 23, y el Manual Único en el 22.
    # Como el revisor de citas contrasta contra ESTE corpus, la cita inventada
    # se certificaba sola: el dictamen salía «verificado» con una norma que
    # dice otra cosa. Es la misma lección de la jurisprudencia del 24-08.
    #
    # Los textos de abajo son literales del decreto. No se resumen ni se
    # reescriben: si el hospital los pone entre comillas, la entidad los
    # compara contra el original.
    "DECRETO 4747 DE 2007": {
        "nombre": "Decreto 4747 de 2007 (Ministerio de la Protección Social, 7 de diciembre)",
        "titulo": "Relaciones entre prestadores de servicios de salud y entidades responsables del pago",
        "ambito": "Trámite de glosas, soportes de factura y manual único",
        "vigente": True,
        "estado": "compilada",
        "compilada_en": (
            "el Decreto 780 de 2016 (Libro 2, Parte 5, Título 3), cuyo artículo 4.1.1 "
            "(derogatoria integral) dice: «quedan derogados todos los decretos de "
            "naturaleza reglamentaria relativos al Sector Salud y Protección Social que "
            "versan sobre las mismas materias». Los artículos 13 y 23 no se compilaron. Lo "
            "que quedó en el Capítulo 4 (arts. 2.5.3.4.x) lo sustituyó después el Decreto "
            "441 de 2022"
        ),
        "articulos_compilados": {
            "1": "2.5.3.4.1",
            "2": "2.5.3.4.2",
            "3": "2.5.3.4.3",
            "4": "2.5.3.4.4",
            "5": "2.5.3.4.5",
            "6": "2.5.3.4.6",
            "7": "2.5.3.4.7",
            "8": "2.5.3.4.8",
            "9": "2.5.3.4.9",
            "10": "2.5.3.2.5",
            "11": "2.5.3.1.1",
            "12": "2.5.3.2.6",
            "14": "2.5.3.2.7",
            "15": "2.5.3.1.3",
            "16": "2.5.3.1.4",
            "17": "2.5.3.2.16",
            "18": "2.5.3.2.17",
            "19": "2.5.3.1.5",
            "20": "2.5.3.1.6",
            "21": "2.5.3.4.10",
            "22": "2.5.3.4.12",
            "24": "2.5.3.4.13",
            "25": "2.5.3.4.14",
            "26": "2.5.3.4.15",
            "27": "2.5.3.4.16",
            "28": "2.5.3.4.17",
            "29": "2.5.3.4.18",
        },
        "articulos_no_compilados": ["13", "23"],
        "articulos": {
            "11": {
                "titulo": "Verificación de derechos de los usuarios",
                "texto": (
                    "La verificación de derechos de los usuarios es el procedimiento por medio del "
                    "cual se identifica la entidad responsable del pago de los servicios de salud "
                    "que demanda el usuario y el derecho del mismo a ser cubierto por dicha "
                    "entidad. (…) Parágrafo 1. El procedimiento de verificación de derechos será "
                    "posterior a la selección y clasificación del paciente, «triage» y no podrá "
                    "ser causa bajo ninguna circunstancia para posponer la atención inicial de "
                    "urgencias."
                ),
                "aplicacion": (
                    "Sirve cuando la glosa dice que el usuario no estaba afiliado o que el "
                    "responsable era otro: la verificación no puede negar la urgencia. NO es "
                    "el artículo de «urgencias sin autorización previa» — ese argumento se "
                    "sostiene en el Art. 67 de la Ley 1438 de 2011 y el Art. 168 de la Ley 100."
                ),
                "keywords": ["verificación de derechos", "afiliación", "triage", "urgencias"],
            },
            "20": {
                "titulo": "Registro Individual de Prestaciones de Salud - RIPS",
                "texto": (
                    "El Ministerio de la Protección Social revisará y ajustará el formato, "
                    "codificaciones, procedimientos y malla de validación de obligatoria "
                    "adopción por todas las entidades del Sistema General de Seguridad Social "
                    "en Salud, para el reporte del Registro Individual de Prestaciones de "
                    "Salud - RIPS."
                ),
                "aplicacion": (
                    "RIPS. NO regula el trámite de glosas: para eso es el Art. 23 de este "
                    "mismo decreto."
                ),
                "keywords": ["RIPS", "registro individual", "malla de validación"],
            },
            "21": {
                "titulo": "Soportes de las facturas de prestación de servicios",
                "texto": (
                    "Los prestadores de servicios de salud deberán presentar a las entidades "
                    "responsables de pago, las facturas con los soportes que, de acuerdo con el "
                    "mecanismo de pago, establezca el Ministerio de la Protección Social. La "
                    "entidad responsable del pago no podrá exigir soportes adicionales a los "
                    "definidos para el efecto por el Ministerio de la Protección Social."
                ),
                "aplicacion": (
                    "Es el artículo para las glosas SO: la entidad NO puede exigir un soporte "
                    "que el Ministerio no haya definido."
                ),
                "keywords": ["soportes", "factura", "soportes adicionales", "SO"],
            },
            "22": {
                "titulo": "Manual único de glosas, devoluciones y respuestas",
                "texto": (
                    "El Ministerio de la Protección Social expedirá el Manual Único de Glosas, "
                    "devoluciones y respuestas, en el que se establecerán la denominación, "
                    "codificación de las causas de glosa y de devolución de facturas, el cual "
                    "es de obligatoria adopción por todas las entidades del Sistema General de "
                    "Seguridad Social en Salud."
                ),
                "aplicacion": (
                    "Fundamenta que la entidad debe glosar con los códigos del manual vigente "
                    "(hoy la Resolución 2284 de 2023) y no con causales de su propia cosecha."
                ),
                "keywords": ["manual único de glosas", "codificación", "causales"],
            },
            "23": {
                "titulo": "Trámite de glosas",
                "texto": (
                    "Las entidades responsables del pago de servicios de salud dentro de los "
                    "treinta (30) días hábiles siguientes a la presentación de la factura con "
                    "todos sus soportes, formularán y comunicarán a los prestadores de servicios "
                    "de salud las glosas a cada factura, con base en la codificación y alcance "
                    "definidos en el manual único de glosas, devoluciones y respuestas, definido "
                    "en el presente decreto y a través de su anotación y envío en el registro "
                    "conjunto de trazabilidad de la factura cuando este sea implementado. Una vez "
                    "formuladas las glosas a una factura, no se podrán formular nuevas glosas a la "
                    "misma factura, salvo las que surjan de hechos nuevos detectados en la "
                    "respuesta dada a la glosa inicial. El prestador de servicios de salud deberá "
                    "dar respuesta a las glosas presentadas por las entidades responsables del "
                    "pago de servicios de salud, dentro de los quince (15) días hábiles siguientes "
                    "a su recepción. (…) La entidad responsable del pago, dentro de los diez (10) "
                    "días hábiles siguientes, decidirá si levanta total o parcialmente las glosas "
                    "o las deja como definitivas. Los valores por las glosas levantadas deberán "
                    "ser cancelados dentro de los cinco (5) días hábiles siguientes, informando de "
                    "este hecho al prestador de servicios de salud. (…) Vencidos los términos y en "
                    "el caso de que persista el desacuerdo se acudirá a la Superintendencia "
                    "Nacional de Salud, en los términos establecidos por la ley."
                ),
                "aplicacion": (
                    "ESTE es el artículo del trámite de glosas — el que hay que citar, no el "
                    "20. Dos avisos al usarlo: (1) el plazo de 30 días hábiles para formular "
                    "la glosa lo redujo a VEINTE el Art. 57 de la Ley 1438 de 2011, que es "
                    "posterior y prevalece; los 15 de respuesta y los 10 de decisión coinciden "
                    "en las dos normas. (2) Aquí está la prohibición de glosar dos veces la "
                    "misma factura salvo por hechos nuevos, que es la defensa contra una "
                    "ratificación que estrena causal."
                ),
                "keywords": [
                    "trámite de glosas",
                    "términos",
                    "20 días",
                    "15 días",
                    "10 días",
                    "hechos nuevos",
                    "ratificación",
                    "superintendencia",
                ],
            },
        },
        "articulos_completos": False,
        "verificada": (
            "25-08-2026 contra el texto oficial de MinSalud; el 01-12-2026, letra por "
            "letra contra el normograma Supersalud (decreto_4747_2007) y su compilación en "
            "el Decreto 780 de 2016"
        ),
        "keywords": ["glosa", "trámite de glosas", "soportes", "manual único", "4747"],
    },
    "DECRETO 780 DE 2016": {
        "nombre": "Decreto 780 de 2016 (Decreto Único Reglamentario Sector Salud)",
        "titulo": "Decreto Único Reglamentario del Sector Salud y Protección Social",
        "ambito": "Marco general reglamentario sector salud",
        "vigente": True,
        # 25-08-2026 — CORREGIDO CONTRA LA FUENTE. Este corpus tenía cargado un
        # artículo 2.5.3.4.1.1 titulado «Prohibición de auditoría previa como
        # barrera», con un texto que no existe. Verificado contra el Decreto
        # 441 de 2022 (que es el que agregó este capítulo al Decreto 780):
        # el 2.5.3.4.1.1 es el «Objeto» del capítulo.
        #
        # La prohibición SÍ es real, pero vive en otra parte: en el artículo 5
        # de la Resolución 2284 de 2023, que está más abajo en este archivo con
        # su texto literal. Es la que hay que citar.
        "articulos": {
            "2.1.7.1": {
                "titulo": "Derecho a la libre escogencia de EPS",
                "texto": (
                    "En el Sistema General de Seguridad Social en Salud la elección de EPS se hará "
                    "directamente por el afiliado de manera libre y voluntaria. Se exceptúan de "
                    "esta regla, las circunstancias de afiliación reguladas en los artículos "
                    "2.1.11.1 a 2.1.11.12 del presente decreto y en los casos de afiliación "
                    "previstos en los artículos 2.1.5.1 parágrafo 3, 2.1.5.3, 2.1.6.2 y 2.1.6.4 "
                    "del presente decreto o cuando la realice la Unidad Administrativa Especial de "
                    "Gestión Pensional y Contribuciones Parafiscales de la Protección Social "
                    "(UGPP) de acuerdo con el artículo 2.12.1.6 del Título 1 de la Parte 12 del "
                    "Libro 2 del Decreto 1068 de 2015. (Artículo 49 del Decreto 2353 de 2015)"
                ),
                "aplicacion": (
                    "El afiliado escoge su EPS libremente, salvo las afiliaciones de oficio y las "
                    "demás excepciones que el artículo enumera."
                ),
                "keywords": ["libre escogencia", "EPS", "afiliación"],
            },
            "2.5.3.1.1": {
                "titulo": "Verificación de derechos de los usuarios",
                "texto": (
                    "La verificación de derechos de los usuarios es el procedimiento por medio del "
                    "cual se identifica la entidad responsable del pago de los servicios de salud "
                    "que demanda el usuario y el derecho del mismo a ser cubierto por dicha "
                    "entidad. Para el efecto, el prestador de servicios de salud deberá verificar "
                    "la identificación del usuario en la base de datos provista hasta que el "
                    "Sistema de Afiliación Transaccional inicie su operación. Dicha verificación, "
                    "podrá hacerse a través del documento de identidad o cualquier otro mecanismo "
                    "tecnológico que permita demostrarla. No podrán exigirse al usuario copias, "
                    "fotocopias o autenticaciones de ningún documento. En el caso de afiliados al "
                    "régimen contributivo a los que se les haya realizado el descuento de la "
                    "cotización, y el empleador no haya efectuado el pago a la entidad promotora "
                    "de salud del régimen contributivo, el afiliado acreditará su derecho mediante "
                    "la presentación del comprobante del descuento por parte del empleador, así "
                    "como la fotocopia de ser necesaria. PARÁGRAFO 1o. El procedimiento de "
                    "verificación de derechos será posterior a la selección y clasificación del "
                    'paciente, "triage" y no podrá ser causa bajo ninguna circunstancia para '
                    "posponer la atención inicial de urgencias. PARÁGRAFO 2o. El Ministerio de "
                    "Salud y Protección Social establecerá el procedimiento y formato para que los "
                    "prestadores de servicios de salud informen las posibles inconsistencias que "
                    "detecten en las bases de datos, al momento de verificar los derechos de los "
                    "usuarios que demandan sus servicios, sin que su diligenciamiento y trámite "
                    "afecte la prestación y el pago de los servicios. (Artículo 11 del Decreto "
                    "4747 de 2007)"
                ),
                "aplicacion": (
                    "Cómo se identifica la entidad responsable de pago y el derecho del usuario. "
                    "Es el art. 11 del Decreto 4747 de 2007, compilado (P-285): su parágrafo dice "
                    "que la verificación no puede posponer la atención inicial de urgencias."
                ),
                "keywords": [
                    "verificación de derechos",
                    "base de datos",
                    "urgencias",
                    "Decreto 4747",
                ],
            },
            "2.5.3.1.3": {
                "titulo": "Solicitud de servicios electivos",
                "texto": (
                    "Sin perjuicio del artículo 14 de la Ley 1751 de 2015, si para la realización "
                    "de servicios de carácter electivo, ambulatorios u hospitalarios, las "
                    "entidades responsables del pago de servicios de salud tienen establecido como "
                    "requisito la autorización, esta será diligenciada por el prestador de "
                    "servicios de salud con destino a la entidad responsable del pago, en el "
                    "formato de solicitud y con los mecanismos definidos por el Ministerio de "
                    "Salud y Protección Social. (Artículo 15 del Decreto 4747 de 2007)"
                ),
                "aplicacion": (
                    "Si la entidad exige autorización para lo electivo, la diligencia el prestador "
                    "en el formato del Ministerio, sin perjuicio del art. 14 de la Ley 1751."
                ),
                "keywords": ["autorización", "servicios electivos", "formato"],
            },
            "2.5.3.1.4": {
                "titulo": "Respuesta de autorización de servicios electivos",
                "texto": (
                    "Las entidades responsables del pago de servicios de salud deben dar respuesta "
                    "a los usuarios de las solicitudes de autorización de servicios electivos "
                    "tanto ambulatorios como hospitalarios, dentro de los términos, por las vías y "
                    "en el formato que determine el Ministerio de Salud y Protección Social, sin "
                    "que el trámite de la autorización pueda ser trasladado al usuario o su "
                    "acudiente. Este trámite es de responsabilidad exclusiva de la entidad "
                    "responsable del pago, así como la garantía al usuario de la integralidad de "
                    "la atención, en función del modelo de atención establecido en los acuerdos de "
                    "voluntades suscritos con los prestadores de servicios de salud. El Ministerio "
                    "de Salud y Protección Social determinará los términos y procedimientos de "
                    "seguimiento que permitan garantizar la oportunidad en la asignación de citas "
                    "para la prestación de servicios electivos. (Artículo 16 del Decreto 4747 de "
                    "2007)"
                ),
                "aplicacion": (
                    "La entidad responde la autorización de lo electivo en los términos del "
                    "Ministerio, y el trámite no se le traslada al usuario: es responsabilidad "
                    "exclusiva de la entidad."
                ),
                "keywords": ["autorización", "electivos", "no trasladar al usuario"],
            },
            "2.5.3.1.6": {
                "titulo": "Registro Individual de Prestaciones de Salud (RIPS)",
                "texto": (
                    "El Ministerio de Salud y Protección Social revisará y ajustará el formato, "
                    "codificaciones, procedimientos y malla de validación de obligatoria adopción "
                    "por todas las entidades del Sistema General de Seguridad Social en Salud, "
                    "para el reporte del registro individual de prestaciones de salud (RIPS). "
                    "(Artículo 20 del Decreto 4747 de 2007)"
                ),
                "aplicacion": (
                    "El Ministerio ajusta el formato y la malla de validación del RIPS. Es el art. "
                    "20 del Decreto 4747 de 2007, compilado."
                ),
                "keywords": ["RIPS", "malla de validación", "Decreto 4747"],
            },
            "2.5.3.2.2": {
                "titulo": "De la obligatoriedad de la atención inicial de las urgencias",
                "texto": (
                    "Todas las instituciones que ofrezcan servicios de salud están obligadas a "
                    "prestar atención inicial de urgencia independientemente de la capacidad "
                    "socioeconómica de los solicitantes de este servicio. (Artículo 2o del Decreto "
                    "412 de 1992)"
                ),
                "aplicacion": (
                    "Toda institución que ofrezca servicios de salud debe prestar la atención "
                    "inicial de urgencia, sin importar la capacidad de pago (el art. 168 de la Ley "
                    "100 lo dice con «no requiere contrato ni orden previa»). Es el art. 2 del "
                    "Decreto 412 de 1992, compilado."
                ),
                "keywords": ["urgencias", "atención inicial", "obligatoriedad", "Decreto 412"],
            },
            "2.5.3.2.3": {
                "titulo": "Definiciones",
                "texto": (
                    "Para los efectos del presente Título, adóptanse las siguientes definiciones: "
                    "1. Urgencia. Es la alteración de la integridad física y/o mental de una "
                    "persona, causada por un trauma o por una enfermedad de cualquier etiología "
                    "que genere una demanda de atención médica inmediata y efectiva tendiente a "
                    "disminuir los riesgos de invalidez y muerte. 2. Atención inicial de urgencia. "
                    "Denomínase como tal a todas las acciones realizadas a una persona con "
                    "patología de urgencia y que tiendan a estabilizarla en sus signos vitales, "
                    "realizar un diagnóstico de impresión y definirle el destino inmediato, "
                    "tomando como base el nivel de atención y el grado de complejidad de la "
                    "entidad que realiza la atención inicial de urgencia, al tenor de los "
                    "principios éticos y las normas que determinan las acciones y el "
                    "comportamiento del personal de salud. 3. Atención de urgencias. Es el "
                    "conjunto de acciones realizadas por un equipo de salud debidamente capacitado "
                    "y con los recursos materiales necesarios para satisfacer la demanda de "
                    "atención generada por las urgencias. 4. Servicio de urgencia. Es la unidad "
                    "que en forma independiente o dentro de una entidad que preste servicios de "
                    "salud, cuenta con los recursos adecuados tanto humanos como físicos y de "
                    "dotación que permitan la atención de personas con patología de urgencia, "
                    "acorde con el nivel de atención y grado de complejidad previamente definidos "
                    "por el Ministerio de Salud y Protección Social para esa unidad. 5. Red de "
                    "urgencias. Es un conjunto articulado de unidades prestatarias de atención de "
                    "urgencias, según niveles de atención y grados de complejidad, ubicado cada "
                    "uno en un espacio poblacional concreto, con capacidad de resolución para la "
                    "atención de las personas con patologías de urgencia, apoyado en normas "
                    "operativas, técnicas y administrativas expedidas por el Ministerio de Salud y "
                    "Protección Social. La red actuará coordinadamente bajo una estructura "
                    "conformada por subsistemas de información comunicaciones, transporte, "
                    "insumos, educación, capacitación y de laboratorios. (Artículo 3o del Decreto "
                    "412 de 1992)"
                ),
                "aplicacion": (
                    "Qué es urgencia, atención inicial de urgencia, atención de urgencias, "
                    "servicio de urgencia y red de urgencias. Sirve para mostrar que lo atendido "
                    "era atención inicial de urgencia. Es el art. 3 del Decreto 412 de 1992, "
                    "compilado."
                ),
                "keywords": [
                    "urgencia",
                    "atención inicial de urgencia",
                    "definiciones",
                    "Decreto 412",
                ],
            },
            "2.5.3.2.6": {
                "titulo": "Informe de la atención inicial de urgencias",
                "texto": (
                    "Todo prestador de servicios de salud deberá informar obligatoriamente a la "
                    "entidad responsable del pago, el ingreso de los pacientes al servicio de "
                    "urgencias dentro de las veinticuatro (24) horas siguientes al inicio de la "
                    "atención. El informe de atención inicial de urgencias se realizará mediante "
                    "el diligenciamiento y envío del formato correspondiente, el cual será "
                    "definido por el Ministerio de Salud y Protección Social. (Artículo 12 del "
                    "Decreto 4747 de 2007)"
                ),
                "aplicacion": (
                    "El prestador informa a la entidad el ingreso a urgencias dentro de las 24 "
                    "horas siguientes al inicio de la atención, en el formato del Ministerio."
                ),
                "keywords": ["urgencias", "informe", "24 horas"],
            },
            "2.5.3.2.7": {
                "titulo": (
                    "Respuesta de autorización de servicios posteriores a la atención inicial de "
                    "urgencias"
                ),
                "texto": (
                    "Las entidades responsables del pago de servicios de salud deben dar respuesta "
                    "a las solicitudes de autorización de servicios siguiendo los procedimientos, "
                    "mecanismos y en el formato que determine el Ministerio de Salud y Protección "
                    "Social. Este proceso no podrá ser trasladado al paciente o su acudiente y es "
                    "de responsabilidad exclusiva de la entidad responsable del pago. La respuesta "
                    "a la solicitud de autorización de servicios posteriores a la atención de "
                    "urgencias, deberá darse por parte de la entidad responsable del pago, dentro "
                    "de los siguientes términos: 1. Para atención subsiguiente a la atención de "
                    "urgencias: Dentro de las dos (2) horas siguientes al recibo de la solicitud. "
                    "2. Para atención de servicios adicionales: Dentro de las seis (6) horas "
                    "siguientes al recibo de la solicitud. Atendiendo el procedimiento señalado "
                    "por el Ministerio de Salud y Protección Social, de no obtenerse respuesta por "
                    "parte de la entidad responsable del pago dentro de los términos aquí "
                    "establecidos, se entenderá como autorizado el servicio y no será causal de "
                    "glosa, devolución y/o no pago de la factura. PARÁGRAFO 1o. Cuando las "
                    "entidades responsables del pago de servicios de salud, consideren que no "
                    "procede la autorización de los servicios, insumos y/o medicamentos "
                    "solicitados, deberán diligenciar el Formato de negación de servicios de salud "
                    "y/o medicamentos que establezca la Superintendencia Nacional de Salud. "
                    "PARÁGRAFO 2o. Si el prestador de servicios de salud que brindó la atención "
                    "inicial de urgencias hace parte de la red de prestadores de servicios de "
                    "salud de la entidad responsable del pago, la atención posterior deberá "
                    "continuarse prestando en la institución que realizó la atención inicial de "
                    "urgencias, si el servicio requerido está contratado por la entidad "
                    "responsable del pago, sin que la institución prestadora de servicios de salud "
                    "pueda negarse a prestar el servicio, salvo en los casos en que por "
                    "requerimientos del servicio se justifique que deba prestarse en mejores "
                    "condiciones por parte de otro prestador de servicios de salud, no exista "
                    "disponibilidad para la prestación de servicio, o exista solicitud expresa del "
                    "usuario de escoger otro prestador de la red definida por la entidad "
                    "responsable del pago. (Artículo 14 del Decreto 4747 de 2007)"
                ),
                "aplicacion": (
                    "La entidad responde la autorización de lo posterior a la urgencia por los "
                    "medios del Ministerio, sin trasladarle el trámite al paciente."
                ),
                "keywords": ["autorización", "posterior a urgencias", "no trasladar al usuario"],
            },
            "2.5.3.4.1.1": {
                "titulo": "Objeto",
                "texto": (
                    "El presente capítulo tiene por objeto regular algunos aspectos "
                    "generales de los acuerdos de voluntades entre las entidades "
                    "responsables de pago y los prestadores de servicios de salud o "
                    "proveedores de tecnologías en salud, celebrados entre dos o más "
                    "personas naturales o jurídicas para la prestación o provisión de "
                    "servicios y tecnologías en salud, en sus etapas precontractual, "
                    "contractual y post contractual, y establecer mecanismos de "
                    "protección a los usuarios."
                ),
                "aplicacion": (
                    "Es el artículo de encabezado del capítulo. NO prohíbe la auditoría "
                    "previa: para eso es el artículo 5 de la Resolución 2284 de 2023."
                ),
                "keywords": ["acuerdos de voluntades", "objeto", "capítulo"],
                "familias": ["IN"],
            },
            "2.5.3.4.3.3": {
                "titulo": "Auditoría de cuentas médicas",
                "texto": (
                    "La auditoría de las cuentas médicas se realizará con base en los "
                    "soportes definidos en el artículo 2.5.3.4.4.1 del presente decreto, "
                    "con sujeción a los estándares establecidos en el Manual Único de "
                    "Devoluciones, Glosas y Respuestas expedido por el Ministerio de "
                    "Salud y Protección Social, conforme a los términos señalados en el "
                    "trámite de glosas establecido en el artículo 57 de la Ley 1438 de "
                    "2011, y de acuerdo con la información reportada y validada en el "
                    "Registro Individual de Prestaciones de Salud."
                ),
                "aplicacion": (
                    "Ata la auditoría de la entidad a TRES cosas: los soportes definidos "
                    "por norma, las causales del Manual Único y los plazos del Art. 57. "
                    "Sirve contra la entidad que glosa por fuera del manual, que exige "
                    "un soporte que la norma no pide, o que se pasa del término."
                ),
                "keywords": [
                    "auditoría de cuentas médicas",
                    "soportes",
                    "manual único",
                    "plazos",
                ],
                "familias": ["IN"],
            },
            "2.5.3.4.4.1": {
                "titulo": "Soportes de cobro",
                "texto": (
                    "Los prestadores de servicios de salud y proveedores de tecnologías en salud "
                    "deberán presentar a las entidades responsables de pago las facturas de venta "
                    "con los soportes definidos por el Ministerio de Salud y Protección Social, "
                    "sin que haya lugar a exigir soportes adicionales. El Registro Individual de "
                    "Prestación de Servicios de Salud es soporte obligatorio para la presentación "
                    "y pago de la factura de venta, el cual será validado de conformidad con lo "
                    "establecido por dicho Ministerio."
                ),
                "aplicacion": (
                    "La factura va con los soportes que define el Ministerio, sin que se puedan "
                    "exigir soportes adicionales. El RIPS es soporte obligatorio."
                ),
                "keywords": ["soportes de cobro", "soportes adicionales", "RIPS"],
            },
            "2.5.3.4.4.2": {
                "titulo": "Aceptación de las glosas",
                "texto": (
                    "La aceptación de las glosas por parte del prestador de servicios de salud "
                    "ocurre de forma expresa cuando dicha entidad informa de ello a la entidad "
                    "responsable de pago, o de forma tácita, si transcurridos los plazos previstos "
                    "en el artículo 57 de la Ley 1438 de 2011, el prestador de servicios de salud "
                    "no se pronuncia respecto de las glosas formuladas."
                ),
                "aplicacion": (
                    "El prestador acepta la glosa expresamente, o tácitamente si no se pronuncia "
                    "dentro de los plazos del art. 57 de la Ley 1438."
                ),
                "keywords": ["aceptación de glosas", "aceptación tácita", "Ley 1438"],
            },
            "2.5.3.4.4.3": {
                "titulo": "Aceptación de la factura de venta",
                "texto": (
                    "La aceptación de la factura de venta por parte de la entidad responsable de "
                    "pago es expresa cuando dicha entidad informa de ello al prestador o "
                    "proveedor, o tácita, si vencidos los plazos establecidos en el artículo 57 de "
                    "la Ley 1438 de 2011, la entidad no formula y comunica al prestador o "
                    "proveedor las glosas o no se pronuncia sobre el levantamiento total o parcial "
                    "de estas."
                ),
                "aplicacion": (
                    "La factura queda aceptada tácitamente si la entidad no glosa dentro de los "
                    "plazos del art. 57 de la Ley 1438, o no se pronuncia sobre el levantamiento. "
                    "Sirve contra la glosa extemporánea."
                ),
                "keywords": ["aceptación tácita", "factura", "glosa extemporánea", "Ley 1438"],
            },
            "2.5.3.4.4.4": {
                "titulo": "Factura de venta como título valor",
                "texto": (
                    "A partir del momento en que la factura de venta sea aceptada expresa o "
                    "tácitamente, se genera la obligación de pago contenida en ella y constituirá "
                    "un título valor exigible por los valores aceptados, previo cumplimiento de "
                    "los demás requisitos establecidos en el Código de Comercio, el Estatuto "
                    "Tributario y la demás normativa aplicable."
                ),
                "aplicacion": (
                    "La factura aceptada, expresa o tácitamente, genera la obligación de pago y es "
                    "título valor exigible por lo aceptado."
                ),
                "keywords": ["título valor", "factura aceptada", "obligación de pago"],
            },
            "2.5.3.4.4.5": {
                "titulo": "Acuerdos de voluntades suscritos con proveedores de tecnologías de salud",
                "texto": (
                    "En los acuerdos de voluntades que se suscriban con proveedores de tecnologías "
                    "en salud, en los que se haya pactado el trámite de glosas definido en el "
                    "artículo 57 de la Ley 1438 de 2011, las facturas emitidas se regirán por lo "
                    "establecido en esta Sección. En los demás casos, serán aplicables las normas "
                    "establecidas en el Código de Comercio, el Estatuto Tributario y demás "
                    "normativa aplicable."
                ),
                "aplicacion": (
                    "Con los proveedores de tecnologías, las facturas siguen esta sección solo si "
                    "se pactó el trámite del art. 57 de la Ley 1438; si no, el Código de Comercio."
                ),
                "keywords": ["proveedores", "tecnologías en salud", "Código de Comercio"],
            },
            "2.5.3.4.4.6": {
                "titulo": "Manual Único de Devoluciones, Glosas y Respuestas",
                "texto": (
                    "La denominación y codificación de las causas de devolución y glosa de las "
                    "facturas, se realizará conforme al Manual Único de Devoluciones, Glosas y "
                    "Respuestas expedido por el Ministerio de Salud y Protección Social, el cual "
                    "es de obligatoria adopción en los acuerdos de voluntades sujetos a lo "
                    "establecido en el artículo 51 de la Ley 1438 de 2011, así como en aquellos en "
                    "los que se haya pactado su aplicación."
                ),
                "aplicacion": (
                    "Las causas de devolución y de glosa se nombran y codifican con el Manual "
                    "Único del Ministerio, de adopción obligatoria en los acuerdos del art. 51 de "
                    "la Ley 1438."
                ),
                "keywords": ["manual único", "codificación de glosas", "obligatorio"],
            },
            "2.5.3.4.5.1": {
                "titulo": "Detalle de pagos posteriores a la radicación de las facturas",
                "texto": (
                    "Dentro de los tres (3) días hábiles siguientes a la fecha en que se efectúe "
                    "el giro de los recursos por parte de la entidad responsable de pago o a "
                    "través de la ADRES, la entidad responsable de pago deberá informar al "
                    "prestador de servicios de salud o proveedor de tecnologías en salud el "
                    "detalle de las facturas de venta a las cuales les será aplicado este valor. "
                    "El detalle del pago realizado no puede ser objeto de modificación posterior, "
                    "con excepción de aquellas facturas que cuenten con glosa aceptada expresa o "
                    "tácitamente y sobre las cuales se hubiere realizado un pago previo a la "
                    "aceptación de la glosa. En los casos en que la entidad responsable de pago no "
                    "atienda esta obligación en el término establecido en el inciso anterior, el "
                    "prestador de servicios de salud o proveedor de tecnologías en salud podrá "
                    "aplicar los valores del giro a las facturas aceptadas expresa o tácitamente "
                    "que no se encuentren pagadas por la entidad responsable de pago; la "
                    "información de la aplicación de estos pagos deberá ser suministrada por el "
                    "prestador o proveedor a la entidad responsable de pago dentro de los quince "
                    "(15) días hábiles siguientes al vencimiento del término previsto en el inciso "
                    "anterior, con el fin de que se efectúen los ajustes presupuestales y "
                    "contables correspondientes."
                ),
                "aplicacion": (
                    "Dentro de los 3 días hábiles siguientes al giro, la entidad informa a qué "
                    "facturas aplica el pago, y ese detalle no se puede cambiar después. Es de "
                    "cartera."
                ),
                "keywords": ["detalle de pagos", "tres días hábiles", "giro", "cartera"],
            },
            "2.5.3.4.5.2": {
                "titulo": "Detalle de pagos previos a la radicación de las facturas",
                "texto": (
                    "En los acuerdos de voluntades en los que se pacten pagos anticipados la "
                    "entidad responsable de pago, dentro de los tres (3) días hábiles siguientes a "
                    "la radicación de la factura de venta, deberá informar al prestador de "
                    "servicios de salud o proveedor de tecnologías en salud el detalle del pago "
                    "aplicado sobre esta. Este detalle de pago no puede ser objeto de modificación "
                    "posterior, con excepción de aquellas facturas que cuenten con glosa aceptada "
                    "expresa o tácitamente y sobre las cuales se hubiere aplicado el pago "
                    "anticipado. En los casos que la entidad responsable de pago no atienda esta "
                    "obligación en el término establecido, el prestador de servicios de salud o "
                    "proveedores de tecnologías en salud podrá aplicar los valores girados "
                    "anticipadamente a las facturas aceptadas expresa o tácitamente y no pagadas "
                    "por la entidad responsable de pago; la información de la aplicación de estos "
                    "pagos deberá ser suministrada por el prestador o proveedor a la entidad "
                    "responsable de pago dentro de los quince (15) días hábiles siguientes al "
                    "vencimiento del término previsto en el inciso anterior, con el fin de que se "
                    "efectúen los ajustes presupuestales y contables correspondientes."
                ),
                "aplicacion": (
                    "Con pagos anticipados, la entidad informa el detalle dentro de los 3 días "
                    "hábiles siguientes a la radicación. Es de cartera."
                ),
                "keywords": ["pagos anticipados", "detalle de pagos", "cartera"],
            },
            "2.5.3.4.5.4": {
                "titulo": "Devoluciones y descuentos",
                "texto": (
                    "En los acuerdos de voluntades que incluyan modalidades de pago prospectivas y "
                    "en los casos que se describen a continuación, se deberán realizar "
                    "devoluciones y descuentos de los recursos: 1. Cuando la Administradora de los "
                    "Recursos del Sistema General de Seguridad Social en Salud (ADRES) ordene el "
                    "reintegro de recursos por parte de la entidad promotora de salud o entidad "
                    "adaptada por afiliados fallecidos, el prestador de servicios de salud o "
                    "proveedor de tecnologías en salud deberá devolver proporcionalmente, a la EPS "
                    "o a las entidades adaptadas, los recursos que por cuenta de tales afiliados "
                    "recibió desde su fallecimiento. 2. Cuando los servicios y tecnologías en "
                    "salud que deben ser prestados directamente por el prestador de servicios de "
                    "salud, sean prestados por otro prestador por procesos de referencia de la "
                    "entidad responsable de pago o en casos de urgencias. La entidad responsable "
                    "de pago pagará su importe al prestador que haya prestado el servicio y podrá, "
                    "previa información, descontar el valor de la atención al prestador de "
                    "servicios de salud contratado, conforme al valor establecido en la nota "
                    "técnica. PARÁGRAFO. El cobro de los servicios y tecnologías en salud que "
                    "hayan sido prestados o provistos a la población acorde con la base de datos "
                    "suministrada por la entidad responsable de pago, no podrá ser objeto de "
                    "devolución o glosa, teniendo como fundamento que el usuario al momento de la "
                    "atención no está incluido en la BDUA."
                ),
                "aplicacion": (
                    "En las modalidades prospectivas, cuándo hay devoluciones y descuentos de "
                    "recursos (afiliados fallecidos, entre otros)."
                ),
                "keywords": ["devoluciones", "descuentos", "modalidades prospectivas"],
            },
            "2.5.3.4.5.5": {
                "titulo": "Reintegro de recursos por incumplimiento",
                "texto": (
                    "En los acuerdos de voluntades que incluyan modalidades de pago prospectivas, "
                    "en los que, producto de su seguimiento se determine que el prestador o "
                    "proveedor incumplió de forma injustificada las disposiciones normativas o "
                    "contractuales que se describen a continuación, la entidad responsable de pago "
                    "podrá realizar los descuentos, para garantizar su cumplimiento a través de "
                    "otro prestador o proveedor de su red: 1. Servicios y tecnologías en salud que "
                    "requieren un mínimo de frecuencias o periodicidad per cápita, destinadas a la "
                    "valoración integral, la detección temprana, la protección específica y la "
                    "educación para la salud, como parte de las intervenciones para la población "
                    "general o materno perinatal incluidas en la Ruta Integral de Atención para la "
                    "Promoción y Mantenimiento de la Salud y la Ruta Integral de Atención en Salud "
                    "para la población Materno Perinatal. 2. Servicios y tecnologías en salud que "
                    "requieren un mínimo de frecuencias o periodicidad per cápita, destinados a "
                    "determinar el nivel de control o la aparición de complicaciones de una "
                    "condición en salud ya establecida. La suma que la entidad responsable de pago "
                    "podrá descontar al prestador o proveedor corresponderá al valor establecido "
                    "en la nota técnica para los servicios y tecnologías en salud que fueron "
                    "prestados por otro prestador o proveedor de su red. La entidad responsable de "
                    "pago deberá informar al prestador o proveedor del descuento a realizar. "
                    "Cuando la Superintendencia Nacional de Salud, en ejercicio de sus funciones "
                    "de inspección, vigilancia y control, advierta que la entidad responsable de "
                    "pago realizó descuentos y no garantizó la prestación o provisión de estos "
                    "servicios y tecnologías en salud a través de otro prestador de servicios de "
                    "salud o proveedor de tecnología en salud de su red, deberá informar a la "
                    "ADRES para que esta realice el procedimiento de reintegro de recursos del "
                    "Sistema General de Seguridad Social en Salud, apropiados o reconocidos sin "
                    "justa causa, que ha establecido el Ministerio de Salud y Protección Social."
                ),
                "aplicacion": (
                    "En las modalidades prospectivas, los descuentos que puede hacer la entidad "
                    "cuando el prestador incumple de forma injustificada."
                ),
                "keywords": ["reintegro", "incumplimiento", "modalidades prospectivas"],
            },
            "2.5.3.4.5.6": {
                "titulo": "Aplicación de pagos por glosas aceptadas",
                "texto": (
                    "Cuando la glosa formulada haya sido aceptada y se ha pagado previamente un "
                    "valor por los servicios glosados, dicha suma será descontada de las facturas "
                    "de venta aceptadas que se encuentren pendientes de pago. Dentro de los cinco "
                    "(5) días hábiles siguientes a la aceptación expresa o tácita de la glosa, la "
                    "entidad responsable de pago deberá informar al prestador de servicios de "
                    "salud o proveedor de tecnología en salud las facturas sobre las cuales se "
                    "aplicó el pago; si vencido este término la entidad responsable de pago no lo "
                    "ha informado, el prestador o proveedor dentro de los quince (15) días hábiles "
                    "siguientes, podrá aplicar el pago a las facturas aceptadas tácita o "
                    "expresamente, e informará a la entidad responsable de pago la aplicación de "
                    "los pagos, con el fin de que se efectúen los ajustes presupuestales y "
                    "contables correspondientes. De no presentarse facturas de venta pendientes de "
                    "pago, la entidad responsable de pago tendrá derecho a la devolución del valor "
                    "pagado correspondiente a la glosa aceptada y al reconocimiento de intereses "
                    "moratorias, liquidados de conformidad con lo establecido en el artículo 4o "
                    "del Decreto ley 1281 de 2002, desde la fecha en que se realizó el giro al "
                    "prestador o proveedor."
                ),
                "aplicacion": (
                    "Si se aceptó una glosa ya pagada, se descuenta de facturas aceptadas "
                    "pendientes, y la entidad lo informa dentro de los 5 días hábiles siguientes."
                ),
                "keywords": ["glosa aceptada", "descuento", "cinco días hábiles"],
            },
            "2.5.3.4.5.7": {
                "titulo": "Reconocimiento de intereses moratorios",
                "texto": (
                    "La entidad responsable de pago que no cumpla con los plazos de pago "
                    "establecidos en los artículos 13 de la Ley 1122 de 2007, 56 y 57 de la Ley "
                    "1438 de 2011 y 3o de la Ley 2024 de 2020 o formule glosas infundadas o "
                    "inexistentes, estará obligada a reconocer intereses moratorios al prestador "
                    "de servicios de salud o proveedor de tecnologías en salud desde el "
                    "vencimiento de los plazos, liquidados de conformidad con lo establecido en "
                    "los artículos 4o del Decreto ley 1281 de 2002 y el inciso 2 del artículo 56 "
                    "de la Ley 1438 de 2011. El pago de los intereses de mora no podrá ser "
                    "realizado con cargo a los recursos destinados para la atención en salud, en "
                    "los términos del inciso 2 del artículo 23 de la Ley 1438 de 2011."
                ),
                "aplicacion": (
                    "Intereses moratorios a cargo de la entidad que no paga a tiempo (Ley 1122, "
                    "art. 13; Ley 1438, arts. 56 y 57) o que glosa sin fundamento o por causas "
                    "inexistentes: corren desde que vence el término para pagar."
                ),
                "keywords": ["intereses moratorios", "glosas infundadas", "mora en el pago"],
            },
            "2.5.3.4.5.8": {
                "titulo": (
                    "Reconocimientos económicos ante acciones dilatorias frente al flujo de "
                    "recursos"
                ),
                "texto": (
                    "En los acuerdos de voluntades se podrán incluir cláusulas que permitan "
                    "efectuar reconocimientos económicos ante acciones dilatorias frente al flujo "
                    "de recursos, en los casos que ocurra cualquiera de los eventos enunciados a "
                    "continuación, mediante las cuales la entidad responsable de pago reconozca y "
                    "pague al prestador o proveedor un valor, de conformidad con los siguientes "
                    "criterios: 1. Cuando se evidencien devoluciones o glosas injustificadas o "
                    "inexistentes, formuladas por la entidad responsable de pago en aplicación del "
                    "artículo 57 de la Ley 1438 de 2011, el reconocimiento económico se liquidará "
                    "con base en el valor devuelto o glosado sobre el cual se presentó dicha "
                    "situación, desde el momento en que se comunicó la devolución o glosa hasta el "
                    "día en que se haga efectivo el pago del valor glosado. 2. Cuando la entidad "
                    "responsable de pago modifique la relación de facturas que fueron objeto de "
                    "giro, a la que se refiere el artículo 2.5.3.4.5.1 del presente decreto, el "
                    "reconocimiento económico se liquidará con base en el valor pagado de las "
                    "facturas que presentaron dicha modificación, desde el momento en que se "
                    "efectuó el cambio hasta el día en que se corrija la relación de la factura y "
                    "quede tal y como fue informada inicialmente. Lo anterior no obsta para que, "
                    "en ejercicio de la autonomía de la voluntad, las partes incluyan otros "
                    "eventos que conlleven a reconocimientos económicos o a la constitución de "
                    "cláusulas penales. En todo caso, el pago de este tipo de reconocimientos "
                    "económicos o de las cláusulas penales no podrá ser realizado con cargo a los "
                    "recursos destinados para la atención en salud, en los términos del artículo "
                    "23 de la Ley 1438 de 2011."
                ),
                "aplicacion": (
                    "En el acuerdo se pueden pactar reconocimientos económicos por devoluciones o "
                    "glosas injustificadas o inexistentes, y por cambiar la relación de facturas "
                    "giradas."
                ),
                "keywords": [
                    "reconocimientos económicos",
                    "glosas injustificadas",
                    "acciones dilatorias",
                ],
            },
            "2.5.3.4.7.3": {
                "titulo": "Atención integral",
                "texto": (
                    "La entidad responsable de pago debe garantizar la integralidad y continuidad "
                    "del proceso de atención, estableciendo acciones dirigidas a la promoción de "
                    "la salud, la prevención de la enfermedad, el diagnóstico, el tratamiento, la "
                    "rehabilitación y la paliación, con uno o varios prestadores de servicios de "
                    "salud o proveedores de tecnologías en salud, de acuerdo con los siguientes "
                    "parámetros: 1. En la red integral de prestadores y proveedores debe existir "
                    "complementariedad de servicios y tecnologías en salud ofertados entre estos. "
                    "2. En la atención de las RIAS de obligatorio cumplimiento y aquellas "
                    "priorizadas por las entidades responsables de pago, las consultas, toma de "
                    "muestras y dispensación de medicamentos que hagan parte de la misma fase de "
                    "prestación, deben garantizarse en el mismo lugar de atención o en el lugar de "
                    "residencia del afiliado. Las entidades responsables de pago deberán "
                    "garantizar la prestación continua de todos los servicios y tecnologías en "
                    "salud requeridos para la promoción y el mantenimiento de la salud, la "
                    "atención de condiciones crónicas y de alto costo y la atención de eventos en "
                    "salud, manteniendo su prestación ininterrumpida, aunque existan cambios de "
                    "prestadores de servicios de salud o proveedores de tecnologías en salud."
                ),
                "aplicacion": (
                    "La entidad garantiza la integralidad y la continuidad de la atención, con su "
                    "red de prestadores."
                ),
                "keywords": ["atención integral", "continuidad", "red de prestadores"],
            },
            "2.5.3.4.7.4": {
                "titulo": "Acceso a la atención integral sin mediación de la autorización",
                "texto": (
                    "Para la prestación o provisión de un conjunto de servicios y tecnologías de "
                    "salud relacionados con la atención de un evento, condición en salud o "
                    "conjunto de condiciones en salud no será necesaria la solicitud de "
                    "autorización, para lo cual en el acuerdo de voluntades se deben incluir las "
                    "precisiones técnicas y de pertinencia de cada una de estas, con el fin de "
                    "realizar la atención integral. No habrá lugar a la solicitud de autorización "
                    "para la atención integral del cáncer infantil, en cumplimiento de lo "
                    "dispuesto por el artículo 4o de la Ley 2026 de 2020; del VIH/SIDA de acuerdo "
                    "con el artículo 1o de la Ley 972 de 2005; del cáncer de adultos de "
                    "conformidad con la Ley 1384 de 2010; la prestación o provisión de servicios y "
                    "tecnologías de salud relacionados con la implementación de las RIAS que el "
                    "Ministerio de Salud y Protección Social haya definido como de obligatorio "
                    "cumplimiento; las priorizadas por la entidad responsable de pago de acuerdo "
                    "con la caracterización poblacional o el análisis de la situación en salud que "
                    "esta realice; la gestión de eventos y condiciones en salud priorizados a "
                    "través de la política pública, y todos aquellos que así se haya previsto por "
                    "la normatividad. Cuando se requiera autorización, en los acuerdos de "
                    "voluntades deberá incluirse un mecanismo expedito que facilite su expedición. "
                    "El prestador o el proveedor realizará el trámite ante la entidad responsable "
                    "de pago, quien atenderá la solicitud en los términos que establezca el "
                    "Ministerio de Salud y Protección Social y el artículo 105 del Decreto ley "
                    "2106 de 2019 o la norma que lo modifique o sustituya, sin que el usuario "
                    "intervenga."
                ),
                "aplicacion": (
                    "Para un conjunto de servicios de un evento o condición no se pide "
                    "autorización, si el acuerdo trae las precisiones técnicas. El artículo dice "
                    "además cuándo no hay lugar a pedirla."
                ),
                "keywords": ["sin autorización", "atención integral", "acuerdo de voluntades"],
            },
            "2.5.3.6.1": {
                "titulo": "Campo de aplicación",
                "texto": (
                    "El Anexo Técnico 1 del presente decreto será de obligatorio cumplimiento en "
                    "los casos originados por accidente de tránsito, desastres naturales, "
                    "atentados terroristas y los demás eventos catastróficos definidos por el "
                    "Ministerio de Salud y Protección Social; también en la atención inicial de "
                    "urgencias de otra naturaleza, si no hay acuerdo entre las partes. PARÁGRAFO. "
                    "Los contratos para la prestación de otros servicios de salud, por parte de "
                    "las instituciones prestadoras de servicios de salud, públicas o privadas, se "
                    "pagarán de acuerdo con las tarifas acordadas, para lo cual se tendrán como "
                    "referencia las establecidas en el Anexo Técnico 1 del presente decreto. "
                    "(Artículo 1o del Decreto 2423 de 1996, modificado por el artículo 1o del "
                    "Decreto 887 de 2001)"
                ),
                "aplicacion": (
                    "El Anexo Técnico 1 (las tarifas del Decreto 2423 de 1996) es obligatorio en "
                    "accidentes de tránsito, eventos catastróficos y terroristas, y en la atención "
                    "inicial de urgencias si no hay acuerdo. Es el art. 1 del Decreto 887 de 2001, "
                    "compilado (P-285)."
                ),
                "keywords": ["tarifas", "SOAT", "urgencias", "Decreto 887", "Decreto 2423"],
            },
            "2.5.3.8.4.2.7": {
                "titulo": "Funciones de la junta directiva",
                "texto": (
                    "Sin perjuicio de las funciones asignadas a las Juntas Directivas por ley, "
                    "Decreto, Ordenanza o Acuerdo u otras disposiciones legales, esta tendrá las "
                    "siguientes: 1. Expedir, adicionar y reformar el Estatuto Interno. 2. Discutir "
                    "y aprobar los Planes de Desarrollo de la Empresa Social. 3. Aprobar los "
                    "Planes Operativos Anuales. 4. Analizar y aprobar el proyecto de presupuesto "
                    "anual, de acuerdo con el Plan de Desarrollo y el Plan Operativo para la "
                    "vigencia. 5. Aprobar las modificaciones de tarifas y cuotas de recuperación "
                    "que proponga el Director o Gerente, para ajustarse a las políticas tarifarias "
                    "establecidas por las autoridades competentes en el Sistema General de "
                    "Seguridad Social en Salud, en sus distintos órdenes. 6. Aprobar la planta de "
                    "personal y las modificaciones a la misma, para su posterior adopción por la "
                    "autoridad competente. 7. Aprobar los Manuales de Funciones y Procedimientos, "
                    "para su posterior adopción por la autoridad competente. 8. Establecer y "
                    "modificar el Reglamento Interno de la Empresa Social. 9. Analizar los "
                    "Informes Financieros y los informes de ejecución presupuestal presentados por "
                    "el Gerente y emitir concepto sobre los mismos y sugerencias para mejorar el "
                    "desempeño institucional. 10. Supervisar el cumplimiento de los planes y "
                    "programas definidos para la Empresa Social. 11. Servir de voceros de la "
                    "Empresa Social ante las instancias político-administrativas correspondientes "
                    "y ante los diferentes niveles de Dirección del Sistema de Salud, apoyando la "
                    "labor del Gerente en este sentido. 12. Asesorar al Gerente en los aspectos "
                    "que este considere pertinente o en los asuntos que a juicio de la Junta lo "
                    "ameriten. 13. Diseñar la política, de conformidad con las disposiciones "
                    "legales, para la suscripción de los Contratos de Integración Docente "
                    "Asistencial por el Gerente de la Empresa Social. 14. Elaborar terna para la "
                    "designación del responsable de la Unidad de Control Interno. 15. Fijar "
                    "honorarios para el Revisor Fiscal. 16. Determinar la estructura "
                    "orgánica-funcional de la entidad, y someterla para su aprobación ante la "
                    "autoridad competente. 17. Elaborar terna de candidatos para presentar al Jefe "
                    "de la respectiva Entidad Territorial para la designación del Director o "
                    "Gerente. (Artículo 11 del Decreto 1876 de 1994)"
                ),
                "aplicacion": (
                    "Las funciones de la junta directiva de una ESE. Su numeral 5: aprobar las "
                    "modificaciones de tarifas que proponga el gerente. Lo citan las plantillas de "
                    "tarifa del banco."
                ),
                "keywords": ["junta directiva", "ESE", "tarifas", "numeral 5"],
            },
            "2.6.1.4.2.3": {
                "titulo": "Cobertura",
                "texto": (
                    "Las cuantías correspondientes a los servicios de salud prestados a las "
                    "víctimas de accidente de tránsito, de evento catastrófico de origen natural, "
                    "de evento terrorista o de otro evento aprobado, serán cubiertas por la "
                    "compañía aseguradora del Seguro Obligatorio de Accidentes de Tránsito -SOAT o "
                    "por la Administradora de los recursos del Sistema General de Seguridad Social "
                    "en Salud -ADRES, según corresponda, así: 1. Por la compañía aseguradora, "
                    "cuando tales servicios se presten como consecuencia de un accidente de "
                    "tránsito en el que el vehículo involucrado se encuentre amparado con la "
                    "póliza del Seguro Obligatorio de Accidentes de Tránsito -SOAT, en un valor "
                    "máximo de setecientos uno coma sesenta y ocho (701,68) Unidades de Valor "
                    "Tributario -UVT, al momento de la ocurrencia del accidente de tránsito. "
                    "También estarán a cargo de la compañía aseguradora los servicios que se "
                    "presten como consecuencia de un accidente de tránsito en el que el vehículo "
                    "involucrado se encuentre amparado con la póliza del SOAT, de las categorías "
                    "ciclomotor, motos de menos de 100 cc, motos de 100 cc y hasta 200 cc, "
                    "motocarros tricimotos y cuadriciclos, motocarros 5 Pasajeros, autos de "
                    "negocios, taxis y microbuses urbanos, servicio público urbano, buses y "
                    "busetas y vehículos de servicio público intermunicipal establecidas en el "
                    "Anexo I del Título IV de la Parte 11 de la Circular Externa 029 de 2014 de la "
                    "Superintendencia Financiera de Colombia, en un valor máximo de doscientos "
                    "sesenta y tres coma trece (263,13) Unidades de Valor Tributario -UVT, al "
                    "momento de la ocurrencia del accidente de tránsito. En los casos de "
                    "accidentes de tránsito en que hayan participado dos o más vehículos "
                    "automotores asegurados, cada entidad aseguradora correrá con el importe de "
                    "las indemnizaciones a los ocupantes de aquel que tenga asegurado. En el caso "
                    "de los terceros no ocupantes se podrá formular la reclamación a cualquiera de "
                    "las aseguradoras; aquella a quien se dirija la reclamación estará obligada al "
                    "pago de la totalidad de la indemnización, sin perjuicio del derecho de "
                    "repetición, a prorrata, de las compañías entre sí. Cuando en los accidentes "
                    "de tránsito hayan participado dos o más vehículos automotores y entre ellos "
                    "haya asegurados y no asegurados o no identificados, se procederá según Jo "
                    "previsto en el inciso anterior para el caso de vehículos asegurados, pero el "
                    "reconocimiento y pago de los servicios de salud, indemnizaciones y gastos de "
                    "los ocupantes del vehículo o vehículos no asegurados o no identificados y el "
                    "pago a los terceros, estará a cargo de la Administradora de Recursos del "
                    "Sistema General de Seguridad Social en Salud -ADRES. 2. Por la Administradora "
                    "de Recursos del Sistema General de Seguridad Social en Salud - ADRES, cuando "
                    "los servicios se presten como consecuencia de un accidente de tránsito en el "
                    "que el vehículo involucrado no se encuentre identificado o no esté asegurado "
                    "con la póliza del Seguro Obligatorio de Accidentes de Tránsito -SOAT, en un "
                    "valor máximo de setecientos uno coma sesenta y ocho (701,68) Unidades de "
                    "Valor Tributario -UVT, al momento de la ocurrencia del accidente de tránsito. "
                    "3. Por la Administradora de Recursos del Sistema General de Seguridad Social "
                    "en Salud - ADRES, cuando los servicios que se presten superen las doscientos "
                    "sesenta y tres coma trece (263,13) Unidades de Valor Tributario -UVT y hasta "
                    "setecientos uno coma sesenta y ocho (701,68) Unidades de Valor Tributario "
                    "-UVT, como consecuencia de un accidente de tránsito en el que el vehículo "
                    "involucrado se encuentre amparado con la póliza del Seguro Obligatorio de "
                    "Accidentes de Tránsito -SOAT y haga parte del rango diferencial por riesgo de "
                    "que trata el inciso segundo del numeral primero de este artículo. 4. Por la "
                    "Administradora de Recursos del Sistema General de Seguridad Social en Salud - "
                    "ADRES, cuando tales servicios se presten como consecuencia de un evento "
                    "terrorista, en un valor máximo de setecientos uno coma sesenta y ocho "
                    "(701,68) Unidades de Valor Tributario - UVT, al momento de la ocurrencia del "
                    "evento. El Ministerio de Salud y Protección Social podrá constituir una "
                    "reserva especial para cubrir los servicios de salud de las víctimas que "
                    "requieran asistencia por encima de dicho tope. 5. Por la Administradora de "
                    "Recursos del Sistema General de Seguridad Social en Salud - ADRES, cuando "
                    "tales servicios se presten como consecuencia de un evento catastrófico de "
                    "origen natural o de otros eventos declarados por el Ministerio de Salud y "
                    "Protección Social, en un valor máximo de setecientos uno coma sesenta y ocho "
                    "(701,68) Unidades de Valor Tributario -UVT, al momento de la ocurrencia del "
                    "evento. El Ministerio de Salud y Protección Social podrá constituir una "
                    "reserva especial para cubrir los servicios de salud de las víctimas que "
                    "requieran asistencia por encima de dicho tope. PARÁGRAFO 1o. Los pagos por "
                    "los servicios de salud que excedan los topes de coberturas establecidos en el "
                    "presente artículo serán asumidos por la entidad promotora de salud a la que "
                    "se encuentra afiliada la víctima, por las administradoras de los regímenes "
                    "Especial y de Excepción cuando la víctima pertenezca a estos, o por la "
                    "Administradora de Riesgos Laborales - ARL, a la que se encuentra afiliada, "
                    "cuando se trate de un accidente laboral. PARÁGRAFO 2o. La población no "
                    "afiliada al Sistema General de Seguridad Social en Salud, una vez superados "
                    "los topes, tendrá derecho a la atención en salud en instituciones prestadoras "
                    "de servicios de salud públicas o privadas. En estos casos, el prestador de "
                    "servicios de salud informará de tal situación a la secretaria de salud o la "
                    "entidad que haga sus veces para que adelante los trámites de afiliación en "
                    "los términos del artículo 2.1.5.1.4 del presente decreto. PARÁGRAFO 3o. Si la "
                    "víctima cuenta con uno de los planes voluntarios de salud, podrá elegir ser "
                    "atendido por la red de prestación de esos planes; en este caso, las primeras "
                    "setecientos uno coma sesenta y ocho (701,68) Unidades de Valor Tributario "
                    "-UVT, que se requieran para su atención, serán cubiertos por la compañía de "
                    "seguros autorizada para expedir el Seguro Obligatorio de Accidentes de "
                    "Tránsito -SOA T, o por la Administradora de Recursos del Sistema General de "
                    "Seguridad Social en Salud -ADRES, según quien asuma la cobertura, conforme "
                    "con lo previsto en el presente artículo. Superada dicha cobertura, se asumirá "
                    "la prestación con cargo al plan voluntario de salud. Aquellos servicios que "
                    "se requieran y que no estén amparados o cubiertos por dicho plan serán "
                    "asumidos por el plan de beneficios. En cualquier caso, las empresas que "
                    "ofrecen planes voluntarios de salud no podrán limitar la cobertura a sus "
                    "usuarios respecto de los servicios médicos que estos requieran por el solo "
                    "hecho de tener origen en accidentes de tránsito, eventos terroristas, eventos "
                    "catastróficos de origen natural o los que sean aprobados por el Ministerio de "
                    "Salud y Protección Social. PARÁGRAFO 4o. El Ministerio de Salud y Protección "
                    "Social definirá el procedimiento de cobro y pago de los servicios de salud de "
                    "que trata el numeral 3 de este artículo, a más tardar el 28 de febrero de "
                    "2023, y en ningún caso se entenderá que el presente decreto afecta las "
                    'coberturas, las garantías y el derecho a la salud de los beneficiarios.". '
                    "PARÁGRAFO 5o. El presente decreto no afectará la cobertura ni las garantías "
                    "que en el derecho a la salud tienen los beneficiarios del SOAT y cualquier "
                    "menoscabo a las mismas será cubierto en los términos del artículo 2 del "
                    "decreto 2497 de 2022."
                ),
                "aplicacion": (
                    "Quién cubre los servicios a víctimas de accidente de tránsito y eventos "
                    "catastróficos o terroristas: la aseguradora del SOAT o la ADRES, y hasta qué "
                    "cuantía."
                ),
                "keywords": ["SOAT", "ADRES", "accidente de tránsito", "cobertura"],
            },
            "2.6.1.4.2.19": {
                "titulo": "Tarifa",
                "texto": (
                    "De conformidad con lo establecido en el literal d) del artículo 112 del "
                    "Decreto-ley 019 de 2012, los gastos de transporte y movilización de las "
                    "víctimas a los establecimientos hospitalarios o clínicos y las entidades de "
                    "seguridad y previsión social de los subsectores oficial y privado del sector "
                    "salud, se pagarán por una sola vez en cuantía equivalente a ocho coma setenta "
                    "y siete (8,77) Unidades de Valor Tributario -UVT al momento de la ocurrencia "
                    "del accidente de tránsito, del evento catastrófico de origen natural, del "
                    "evento terrorista o de los que sean aprobados por el Ministerio de Salud y "
                    "Protección Social."
                ),
                "aplicacion": (
                    "El transporte y la movilización de la víctima al hospital se pagan por una "
                    "sola vez: 8,77 UVT."
                ),
                "keywords": ["transporte de víctimas", "UVT", "SOAT"],
            },
        },
        "articulos_completos": False,
        "verificada": (
            "25-08-2026 contra el Decreto 441 de 2022 (norma que lo adicionó) · 01-12-2026 "
            "(MG-36, el Decreto 780 de la Fase 1): arts. 2.1.7.1, 2.5.3.1.1, 2.5.3.1.3, "
            "2.5.3.1.4, 2.5.3.1.6, 2.5.3.2.2, 2.5.3.2.3, 2.5.3.2.6, 2.5.3.2.7, "
            "2.5.3.4.1.1, 2.5.3.4.3.3, 2.5.3.4.4.1, 2.5.3.4.4.2, 2.5.3.4.4.3, 2.5.3.4.4.4, "
            "2.5.3.4.4.5, 2.5.3.4.4.6, 2.5.3.4.5.1, 2.5.3.4.5.2, 2.5.3.4.5.4, 2.5.3.4.5.5, "
            "2.5.3.4.5.6, 2.5.3.4.5.7, 2.5.3.4.5.8, 2.5.3.4.7.3, 2.5.3.4.7.4, 2.5.3.6.1, "
            "2.5.3.8.4.2.7, 2.6.1.4.2.3, 2.6.1.4.2.19, texto literal del normograma de la "
            "Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/decreto_0780_2016.htm)"
        ),
        "keywords": ["decreto único", "reglamentario", "780"],
    },
    "DECRETO 441 DE 2022": {
        "nombre": "Decreto 441 de 2022",
        "titulo": "Actualiza acuerdos de voluntades entre prestadores y pagadores",
        "ambito": "Contratación — auditoría concurrente y administrativa",
        "vigente": True,
        "keywords": ["acuerdos voluntades", "auditoría concurrente", "contratación"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "DECRETO 1795 DE 2000": {
        "nombre": "Decreto 1795 de 2000",
        "titulo": "Sistema de Salud de las Fuerzas Militares y la Policía Nacional",
        "ambito": "Subsistema FF.MM./Policía",
        "vigente": True,
        "articulos": {
            "6": {
                "titulo": "PRINCIPIOS Y CARACTERISTICAS",
                "texto": (
                    "Serán principios orientadores para la prestación del servicio de salud del "
                    "SSMP los siguientes: a) CALIDAD. Los servicios que presta el Sistema se "
                    "fundamentan en valores orientados a satisfacer las necesidades y "
                    "expectativas razonables de los usuarios de tal forma que los servicios se "
                    "presten de manera integral. b) ETICA. Es el conjunto de reglas encaminadas "
                    "a brindar servicios de salud integrales en un marco de respeto por la vida "
                    "y la dignidad humana sin ningún distingo. c) EFICIENCIA. Es la mejor "
                    "utilización social y económica de los recursos administrativos y "
                    "financieros disponibles para que los beneficios a que da derecho el Sistema "
                    "sean prestados en forma adecuada, oportuna y suficiente. d) UNIVERSALIDAD. "
                    "Es la garantía de la protección para todas las personas, sin ninguna "
                    "discriminación, en todas las etapas de la vida. e) SOLIDARIDAD. Es la "
                    "práctica de la mutua ayuda entre los Establecimientos de Sanidad de las "
                    "Fuerzas Militares y Policía Nacional bajo el principio del más fuerte hacia "
                    "el más débil. f) PROTECCION INTEGRAL. El SSMP brindará atención en salud "
                    "integral a sus afiliados y beneficiarios en sus fases de educación, "
                    "información y fomento de la salud, así como en los aspectos de prevención, "
                    "protección, diagnóstico, recuperación, rehabilitación, en los términos y "
                    "condiciones que se establezcan en el plan de Servicios de Sanidad Militar y "
                    "Policial, y atenderá todas las actividades que en materia de salud "
                    "operacional requieran las Fuerzas Militares y la Policía Nacional para el "
                    "cumplimiento de su misión. En el SSMP no existirán restricciones a los "
                    "servicios prestados a los afiliados y beneficiarios por concepto de "
                    "preexistencias. g) <Literal INEXEQUIBLE> h) EQUIDAD. El SSMP garantizará "
                    "servicios de salud de igual calidad a todos sus afiliados y beneficiarios, "
                    "independientemente de su ubicación geográfica, grado o condición de "
                    "uniformado o no uniformado, activo, retirado o pensionado. Serán "
                    "características propias del Sistema: a) AUTONOMIA. <Aparte tachado "
                    "INEXEQUIBLE> El SSMP es autónomo y se regirá de conformidad con lo "
                    "establecido en el presente Decreto. b) DESCENTRALIZACION Y "
                    "DESCONCENTRACION. El SSMP se administrará en forma descentralizada y "
                    "desconcentrada, con el fin de optimizar la utilización de los recursos, "
                    "obtener economías de escala y facilitar el acceso y la oportunidad de los "
                    "servicios de salud en las Fuerzas Militares y en la Policía Nacional. Esto "
                    "con sujeción a las políticas, reglas, directrices y orientaciones trazadas "
                    "por el Consejo Superior de Salud de las Fuerzas Militares y de la Policía "
                    "Nacional. c) INTEGRACION FUNCIONAL. La Dirección General de Sanidad "
                    "Militar, la Dirección de Sanidad de la Policía Nacional, las Direcciones de "
                    "Sanidad de las Fuerzas, los Establecimientos de Sanidad Militar y Policial, "
                    "y el Hospital Militar Central, concurrirán armónicamente a la prestación de "
                    "los servicios de salud, mediante la integración en sus funciones, acciones "
                    "y recursos, de acuerdo con la regulación que para el efecto adopte el "
                    "Consejo Superior de Salud de las Fuerzas Militares y de la Policía "
                    "Nacional. d) INDEPENDENCIA DE LOS RECURSOS. Los recursos que reciban las "
                    "Fuerzas Militares y la Policía Nacional para la salud, deberán manejarse en "
                    "fondos cuenta separados e independientes del resto de su presupuesto y sólo "
                    "podrán destinarse a la ejecución de dichas funciones. e) ATENCION "
                    "EQUITATIVA Y PREFERENCIAL. <Aparte tachado INEXEQUIBLE> En todos los "
                    "niveles del SSMP se deberán atender equitativa y prioritariamente a los "
                    "afiliados y beneficiarios del mismo. Por consiguiente, solamente podrán "
                    "ofrecer servicios a terceros o a entidades promotoras de salud, una vez "
                    "hayan sido satisfechas debidamente las necesidades de tales usuarios. f) "
                    "RACIONALIDAD. El SSMP utilizará los recursos de manera racional a fin de "
                    "que los servicios sean eficaces, eficientes y equitativos. g) UNIDAD. El "
                    "SSMP tendrá unidad de gestión, de tal forma que aunque la prestación de "
                    "servicios se realice en forma desconcentrada o contratada, siempre que "
                    "exista unidad de dirección y políticas así como la debida coordinación "
                    "entre los Subsistemas y entre las entidades y Establecimientos de Sanidad "
                    "de cada uno de ellos. "
                ),
                "nota_de_verificacion": (
                    "Verifiqué yo mismo el Decreto 1795 de 2000 en el normograma de la "
                    "Supersalud (HTTP 200, 148 KB; encabezado «DECRETO 1795 DE 2000 (septiembre "
                    "14) — Diario Oficial 44.161 — MINISTERIO DE DEFENSA NACIONAL») y NO pude "
                    "refutar al otro revisor: tiene razón en todo. (a) El artículo 6 sí existe. "
                    "(b) Su epígrafe real es «PRINCIPIOS Y CARACTERISTICAS»; el título guardado "
                    "«Cobertura» no corresponde — la pala "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["FF.MM.", "policía", "sanidad militar"],
    },
    # 24-11-2026: el escrito de la Unidad de Quemados (HUS0000574344, PROTEGER) cita
    # su art. 1 y el revisor lo marcaba «sin verificar». El texto del art. 1 es el
    # que transcribe el considerando 5 del Acuerdo 03 de 2018 de la Junta Directiva
    # de la ESE HUS (escaneo que subió Yesid ese día). El título oficial del decreto
    # y su último artículo no se cargaron: de eso no se afirma nada.
    "DECRETO 887 DE 2001": {
        "nombre": "Decreto 887 de 2001",
        "titulo": "Cuándo son obligatorias las tarifas del Decreto 2423 de 1996 (art. 1)",
        "ambito": (
            "Las tarifas SOAT son obligatorias en accidentes de tránsito, eventos "
            "catastróficos y la atención inicial de urgencias sin acuerdo; en lo demás son "
            "solo de referencia. Hoy en el Decreto 780 de 2016, art. 2.5.3.6.1."
        ),
        "notas": (
            "El texto de abajo es el del decreto (Diario Oficial 44.425). El considerando "
            "5 del Acuerdo 003 de 2018 de la ESE HUS lo transcribe de otra forma: «Las "
            "tarifas establecidas en el Decreto 2423 de 1996 (…), serán de obligatorio "
            "cumplimiento en los casos originados por accidente de tránsito (…); también "
            "en la atención inicial de urgencias de otra naturaleza si no hay acuerdo "
            "entre las partes; en las demás prestaciones de servicios de salud sólo se "
            "utilizarán como tarifas de referencia». Esa frase final no está en el "
            "decreto: el decreto dice que los demás contratos «se pagarán de acuerdo con "
            "las tarifas acordadas, para lo cual se tendrán como referencia» las del "
            "Decreto 2423 (01-12-2026)."
        ),
        "vigente": True,
        "estado": "compilada",
        "compilada_en": (
            "el artículo 2.5.3.6.1 del Decreto 780 de 2016 (Capítulo 6, Régimen "
            "tarifario), que hoy dice «El Anexo Técnico 1 del presente decreto será de "
            "obligatorio cumplimiento…», con los eventos catastróficos «definidos por el "
            "Ministerio de Salud y Protección Social». Para 2026, la Circular 047 de 2025 "
            "expresa ese manual en UVB"
        ),
        "verificada": (
            "24-11-2026, art. 1 tal como lo transcribe el considerando 5 del Acuerdo 03 de "
            "2018 de la ESE HUS; el 01-12-2026, el texto oficial del decreto, letra por "
            "letra, en el normograma Supersalud (decreto_0887_2001) y en el art. 2.5.3.6.1 "
            "del Decreto 780 de 2016: no es igual a esa transcripción"
        ),
        "keywords": ["887", "SOAT", "tarifas de referencia", "obligatorio cumplimiento"],
        "articulos": {
            "1": {
                "titulo": "Cuándo son obligatorias las tarifas del Decreto 2423 de 1996",
                "texto": (
                    'El artículo 1o. del Decreto 2423 de 1996, quedará así: "Artículo 1o. Campo de '
                    "aplicación. El presente decreto será de obligatorio cumplimiento en los casos "
                    "originados por accidente de tránsito, desastres naturales, atentados "
                    "terroristas y los demás eventos catastróficos definidos por el Consejo "
                    "Nacional de Seguridad Social en Salud; también en la atención inicial de "
                    "urgencias de otra naturaleza, si no hay acuerdo entre las partes. PARÁGRAFO. "
                    "Los contratos para la prestación de otros servicios de salud, por parte de "
                    "las instituciones prestadoras de servicios de salud públicas o privadas, se "
                    "pagarán de acuerdo con las tarifas acordadas, para lo cual se tendrán como "
                    'referencia las establecidas en el Decreto 2423 de 1996".'
                ),
                "aplicacion": (
                    "Sin contrato y fuera de tránsito, catástrofes y atención inicial de "
                    "urgencias, el SOAT no es la tarifa obligatoria"
                ),
                "keywords": ["tarifas de referencia", "atención inicial de urgencias"],
            },
        },
    },
    "DECRETO 2423 DE 1996": {
        "nombre": "Decreto 2423 de 1996",
        "titulo": "Manual de Tarifas SOAT",
        "ambito": "Tarifas SOAT — marco histórico",
        "vigente": True,
        "verificada": "24-08-2026 art. 87 (ver la entrada de ese día)",
        "keywords": ["SOAT", "tarifa", "manual tarifario"],
        # El Art. 87 se agregó el 24-08-2026. El dictamen GL-207 (AURORA) lo
        # citó completo para defender una tarifa propia del hospital, y el
        # sistema no lo tenía: no podía respaldar una cita que resultó ser
        # CORRECTA. Transcrito del PDF oficial del Ministerio de Salud ese
        # mismo día (decreto-2423-de-1996.pdf, 149 páginas, 241 artículos).
        # Es el fundamento de la tarifa institucional cuando el procedimiento
        # no está en el manual: sirve seguido en glosas de mayor valor cobrado.
        "articulos": {
            "87": {
                "titulo": "Procedimiento sin tarifa asignada — tarifa de la institución",
                "texto": (
                    "Por las circunstancias de orden tecnológico, cuando alguna Institución "
                    "Prestadora de Servicios de Salud realice un procedimiento que no se "
                    "encuentre definido y por lo tanto no tenga asignada tarifa, éste se "
                    "reconocerá por la tarifa que tenga definida la Institución, previa la "
                    "comprobación del médico tratante, de que dicho procedimiento no se "
                    "encuentra relacionado en el presente Decreto ni siquiera bajo otra "
                    "denominación."
                ),
                "aplicacion": (
                    "Glosas de mayor valor cobrado sobre procedimientos que el manual SOAT "
                    "no tiene tarifados. OJO: el propio artículo exige la comprobación del "
                    "médico tratante de que el procedimiento no está en el decreto ni bajo "
                    "otro nombre — sin esa comprobación el argumento queda cojo."
                ),
                "keywords": [
                    "tarifa institucional",
                    "procedimiento no definido",
                    "sin tarifa asignada",
                    "mayor valor cobrado",
                ],
            },
        },
    },
    "DECRETO 3752 DE 2003": {
        "nombre": "Decreto 3752 de 2003",
        "titulo": "Plan de Salud del Magisterio",
        "ambito": "FOMAG — Docentes oficiales",
        "vigente": True,
        "keywords": ["FOMAG", "magisterio", "docentes"],
    },
    "DECRETO 1295 DE 1994": {
        "nombre": "Decreto 1295 de 1994",
        "titulo": "Sistema General de Riesgos Profesionales",
        "ambito": "ARL",
        "vigente": True,
        "keywords": ["ARL", "riesgos profesionales"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "DECRETO 1072 DE 2015": {
        "nombre": "Decreto 1072 de 2015",
        "titulo": "Decreto Único Reglamentario del Sector Trabajo",
        "ambito": "ARL — Libro 2 Parte 2 Título 4",
        "vigente": True,
        "keywords": ["ARL", "riesgos laborales", "decreto único trabajo"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    # ─── R52 B: ampliación catálogo ────────────────────────────────────────
    "DECRETO 1011 DE 2006": {
        "nombre": "Decreto 1011 de 2006",
        "titulo": "Sistema Obligatorio de Garantía de Calidad de la Atención de Salud (SOGCS)",
        "ambito": "Habilitación, auditoría y acreditación de servicios",
        "vigente": True,
        "keywords": ["SOGCS", "habilitación", "calidad", "auditoría servicios salud"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "DECRETO 1683 DE 2013": {
        "nombre": "Decreto 1683 de 2013",
        "titulo": "Portabilidad nacional en el SGSSS",
        "ambito": "Garantía de prestación a afiliados fuera de su municipio de afiliación",
        "vigente": True,
        "keywords": ["portabilidad", "afiliación nacional", "atención fuera del domicilio"],
    },
    "DECRETO 2353 DE 2015": {
        "nombre": "Decreto 2353 de 2015",
        "titulo": "Régimen unificado de afiliación al SGSSS",
        "ambito": "Afiliación, traslado, movilidad de regímenes",
        "vigente": True,
        "keywords": [
            "afiliación",
            "traslado",
            "movilidad régimen",
            "régimen contributivo subsidiado",
        ],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "DECRETO 866 DE 2017": {
        "nombre": "Decreto 866 de 2017",
        "titulo": "Pago de servicios y tecnologías no incluidas en el Plan de Beneficios",
        "ambito": "Recobros — flujo de recursos por servicios NO PBS",
        "vigente": True,
        "keywords": ["recobros", "no PBS", "MIPRES", "ADRES"],
    },
    "DECRETO 538 DE 2020": {
        "nombre": "Decreto 538 de 2020",
        "titulo": "Medidas en el sector salud durante la emergencia COVID-19",
        "ambito": "Excepciones a plazos y procedimientos durante pandemia",
        "vigente": True,
        "notas": "Continúa siendo invocado para casos de auditoría retroactiva sobre atenciones COVID 2020-2022.",
        "keywords": ["COVID-19", "pandemia", "emergencia sanitaria", "excepciones"],
    },
    "DECRETO 064 DE 2020": {
        # Corregido el 25-08-2026. El sistema lo daba como "reglamento del
        # aseguramiento — flujo de recursos del SGSSS". La primera mitad es
        # cierta (si es norma de aseguramiento), la segunda no: no trata del
        # flujo de recursos, y citarlo asi ante una EPS es peligroso.
        "nombre": "Decreto 064 del 20 de enero de 2020",
        "titulo": "Afiliacion al regimen subsidiado y afiliacion de oficio",
        "ambito": "Afiliacion — modifica y adiciona articulos del Decreto 780 de 2016",
        "vigente": True,
        "notas": (
            "Modifica los articulos 2.1.3.11, 2.1.3.13, 2.1.5.1, 2.1.7.7, 2.1.7.8 y "
            "2.1.3.17 y adiciona los 2.1.5.4 y 2.1.5.5 del Decreto 780 de 2016, sobre "
            "afiliados al regimen subsidiado y afiliacion de oficio. NO es norma de flujo "
            "de recursos."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["afiliacion de oficio", "regimen subsidiado", "Decreto 780 de 2016"],
    },
    # Ronda 14 (Bug P): normas reales que el verifier marcaba como
    # inexistentes en producción.
    "DECRETO 2493 DE 2004": {
        "nombre": "Decreto 2493 de 2004 (MinProtección Social)",
        "titulo": "Régimen general de obtención, donación, preservación y trasplante de componentes anatómicos",
        "ambito": "Trasplantes — atención del donante y receptor",
        "vigente": True,
        "articulos": {},
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["Decreto 2493", "trasplante", "donante", "componente anatómico", "INS"],
    },
    "DECRETO 600 DE 2017": {
        "nombre": "Decreto 600 de 2017 (Min. Justicia + MinSalud)",
        "titulo": "Atención en salud para Población Privada de la Libertad (PPL)",
        "ambito": "PPL — financiamiento vía Fondo Nacional de Salud PPL administrado por Fiduprevisora",
        "vigente": True,
        "notas": "Establece que las atenciones a PPL se cargan al Fondo Nacional, no a la EPS contributiva del núcleo familiar — salvo urgencia vital ya iniciada.",
        "keywords": ["Decreto 600", "PPL", "INPEC", "Fiduprevisora", "fondo PPL"],
    },
    "DECRETO 4725 DE 2005": {
        "nombre": "Decreto 4725 de 2005 (MinProtección Social)",
        "titulo": "Régimen de registros sanitarios INVIMA para dispositivos médicos",
        "ambito": "Dispositivos médicos — registro, vigilancia, renovación",
        "vigente": True,
        "articulos": {
            "art_35": {
                "titulo": "REQUERIMIENTOS GENERALES PARA LOS EQUIPOS BIOMÉDICOS DE TECNOLOGÍA CONTROLADA",
                "texto": (
                    "Sin perjuicio de lo dispuesto en los artículos precedentes, cuando se trate "
                    "de equipos biomédicos de tecnología controlada, se deberán tener en cuenta "
                    "los siguientes requisitos: a) Las personas naturales o jurídicas que "
                    "adquieran equipos biomédicos deberán contar en todo momento, con los manuales "
                    "de operación, funcionamiento y mantenimiento, los cuales serán provistos en "
                    "forma obligatoria por el distribuidor en el momento de la entrega del equipo; "
                    "b) El titular o importador del equipo biomédico deberá garantizar, la "
                    "capacidad de ofrecer servicio de soporte técnico permanente durante la vida "
                    "útil del mismo, así como los repuestos y herramientas necesarias para el "
                    "mantenimiento y calibración que permita conservar los equipos en los rangos "
                    "de seguridad establecidos inicialmente por el fabricante; c) Las empresas "
                    "productoras de equipos biomédicos, sus representantes en el país y titulares "
                    "de permiso de comercialización, deberán contar con responsables técnicos, con "
                    "título universitario y/o especialización en el área específica para los "
                    "procesos de adquisición, instalación y mantenimiento de este tipo de "
                    "tecnología; d) Los productos deberán diseñarse, fabricarse y acondicionarse "
                    "de forma tal, que sus características y funciones según la utilización "
                    "prevista, no se vean alteradas durante el almacenamiento y transporte, "
                    "teniendo en cuenta las instrucciones y datos facilitados por el fabricante."
                ),
                "nota_de_verificacion": (
                    "Descargué y verifiqué el texto oficial compilado del Decreto 4725 de 2005 "
                    "en el Normograma de la Superintendencia Nacional de Salud (fuente de primer "
                    "orden). El otro revisor tiene razón; no pude refutarlo: (a) EXISTE el "
                    "artículo 35, dentro del CAPÍTULO VII «DISPOSICIONES COMUNES A LOS CAPÍTULOS "
                    "ANTERIORES». (b) El EPÍGRAFE guardado («Vigencia y renovación del registro "
                    "sanitario») es FALSO. El epí "
                ),
                "keywords": [],
            },
            "art_31": {
                "titulo": "VIGENCIA DE LOS REGISTROS SANITARIOS Y PERMISOS DE COMERCIALIZACIÓN",
                "texto": (
                    "Los registros sanitarios y permisos de comercialización, tendrán una vigencia "
                    "de diez (10) años contados a partir de la expedición del acto administrativo "
                    "correspondiente. El titular de dichos registros o permisos podrá solicitar su "
                    "cancelación en cualquier momento."
                ),
                "keywords": ["registro sanitario", "vigencia", "diez años"],
            },
            "art_32": {
                "titulo": (
                    "DE LAS RENOVACIONES DE LOS REGISTROS SANITARIOS Y PERMISOS DE COMERCIALIZACIÓN"
                ),
                "texto": (
                    "Las renovaciones de los registros sanitarios y permisos de comercialización "
                    "se realizarán siguiendo el mismo procedimiento de su expedición en lo que "
                    "hace referencia a las evaluaciones técnica y legal. Para las mismas, se podrá "
                    "realizar análisis de control de calidad y evaluación del proceso de "
                    "elaboración, cuando sea del caso y del cumplimiento de Buenas Prácticas de "
                    "Manufactura para Dispositivos Médicos, BPM, vigentes. Los registros "
                    "sanitarios y permisos de comercialización de que trata el presente decreto se "
                    "renovarán bajo el mismo número que tenía inicialmente pero seguida de la "
                    "letra R, adicionada con el número 1, 2 y así sucesivamente. La solicitud de "
                    "renovación deberá radicarse ante el Instituto Nacional de Vigilancia de "
                    "Medicamentos y Alimentos, Invima, con tres (3) meses de anterioridad al "
                    "vencimiento del respectivo registro sanitario o permiso de comercialización. "
                    "Toda solicitud de renovación de un registro sanitario o permiso de "
                    "comercialización que no sea presentada en el término previsto, se tramitará "
                    "como nueva solicitud. PARÁGRAFO 1o. Si se hubiere vencido el respectivo "
                    "registro sanitario o permiso de comercialización sin que se presente la "
                    "solicitud de renovación, se abandone la solicitud o se desista de ella o no "
                    "se hubiere presentado la solicitud en el término aquí previsto, el "
                    "correspondiente producto no podrá importarse al país, ni fabricarse, según el "
                    "caso. Si hay existencias en el mercado, el Instituto Nacional de Vigilancia "
                    "de Medicamentos y Alimentos, Invima, dará a los interesados un plazo para "
                    "disponer de ellas, el cual no podrá ser superior a seis (6) meses. Si "
                    "transcurrido este plazo, existen productos en el mercado, el Instituto "
                    "Nacional de Vigilancia de Medicamentos y Alimentos, Invima, ordenará su "
                    "decomiso conforme a lo dispuesto en el presente decreto. PARÁGRAFO 2o. Si la "
                    "información científica que reposa en el expediente no ha cambiado y continúa "
                    "vigente en el momento de solicitar la renovación, no se deberá anexar "
                    "nuevamente, y en su lugar, el titular allegará una declaración en tal sentido."
                ),
                "keywords": ["registro sanitario", "renovación", "Invima"],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": [
            "Decreto 4725",
            "dispositivos médicos",
            "INVIMA",
            "registro sanitario",
            "renovación",
        ],
    },
    "DECRETO 228 DE 2025": {
        "nombre": "Decreto 228 de 2025 (MinSalud, 27 de febrero)",
        "titulo": (
            "Por el cual se adiciona la Parte 12 al Libro 2 del Decreto número 780 de "
            "2016, en el sentido de reglamentar el Sistema Integral de Información "
            "Financiera y Asistencial (SIIFA), y se dictan otras disposiciones"
        ),
        "ambito": "SIIFA: arts. 2.12.1.1 a 2.12.1.11 del Decreto 780 de 2016",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.044 del 28-02-2025. Art. 3: rige desde su expedición. Sus "
            "artículos quedaron dentro del Decreto 780 de 2016 (Parte 12 del Libro 2): se "
            "citan por su número 2.12.1.x. Ficha sin artículos: los que se vayan a citar "
            "en un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (decreto_0228_2025): encabezado, Diario "
            "Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): arts. 2, 3, texto "
            "literal del normograma de la Supersalud (decreto_0228_2025.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/decreto_0228_2025.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 3o. VIGENCIA.»"
        ),
        "ultimo_articulo": 3,
        "articulos": {
            "2": {
                "titulo": "Transitoriedad",
                "texto": (
                    "El Ministerio de Salud y Protección Social implementará de manera progresiva "
                    "el Sistema Integral de Información Financiera y Asistencial (Siifa), "
                    "iniciando con el Módulo de Registro de Contratación de Servicios y "
                    "Tecnologías de Salud a más tardar el 1o de julio de 2025, los restantes "
                    "módulos deberán ser implementados a más tardar el 30 de junio de 2026."
                ),
                "aplicacion": (
                    "El SIIFA se implementa por módulos: el de registro de contratación a más "
                    "tardar el 1 de julio de 2025 y los demás a más tardar el 30 de junio de 2026."
                ),
                "keywords": ["SIIFA", "transitoriedad", "módulos"],
            },
            "3": {
                "titulo": "Vigencia",
                "texto": (
                    "El presente decreto rige a partir de la fecha de su expedición y adiciona la "
                    "Parte 12 al Libro 2 del Decreto número 780 de 2016, Único Reglamentario del "
                    "Sector Salud y Protección Social."
                ),
                "aplicacion": (
                    "Rige desde su expedición y adiciona la Parte 12 al Libro 2 del Decreto 780 de "
                    "2016, donde queda el SIIFA."
                ),
                "keywords": ["vigencia", "Decreto 780", "SIIFA"],
            },
        },
        "keywords": ["SIIFA", "información financiera", "Decreto 228", "registro de contratación"],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  RESOLUCIONES
# ═══════════════════════════════════════════════════════════════════

RESOLUCIONES = {
    "RESOLUCION 506 DE 2021": {
        # Cargada el 25-08-2026. El motor la ofrecia en el prompt como
        # "Resolucion 506/2021 DIAN" y no estaba en el corpus, asi que citarla
        # producia una alarma roja de "norma inexistente". Verificada contra
        # fuente oficial: NO es de la DIAN, la expidio el Ministerio de Salud
        # el 19 de abril de 2021, y ya no rige.
        "nombre": "Resolucion 506 de 2021 (MinSalud)",
        "titulo": "Campos de datos adicionales del sector salud en la factura electronica",
        "ambito": "Factura electronica en salud — campos adicionales del sector",
        "vigente": False,
        "derogada_por": (
            "figura como no vigente; para la factura electronica en salud rige hoy la "
            "Res. 948 de 2026"
        ),
        "notas": (
            "Adopto el anexo tecnico de campos de datos adicionales del sector salud en "
            "la factura electronica de venta. Solo aplica a servicios facturados mientras "
            "estuvo vigente."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["factura electronica", "FEV", "campos del sector salud", "MinSalud"],
    },
    # ── Cargadas el 25-08-2026 ──────────────────────────────────────────
    # Los prompts del motor ya le ofrecian estas normas a la IA, pero no
    # estaban en el corpus con que se revisan las citas. Resultado: la IA las
    # citaba (porque se lo pedimos) y el revisor las marcaba en rojo como
    # "norma inexistente" sobre un dictamen que podia estar bien. Verificadas
    # una por una contra fuente oficial antes de cargarlas.
    "RESOLUCION 1403 DE 2007": {
        "nombre": "Resolucion 1403 de 2007 (Ministerio de la Proteccion Social)",
        "titulo": "Modelo de Gestion del Servicio Farmaceutico",
        "ambito": "Glosas de medicamentos y dispositivos medicos",
        "vigente": True,
        "notas": (
            "Fija como debe hacerse la prescripcion, la dispensacion y el registro de "
            "medicamentos. Sirve para defender glosas de medicamentos por supuestos defectos de "
            "formula o de entrega."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["servicio farmaceutico", "medicamentos", "prescripcion", "dispensacion"],
    },
    "RESOLUCION 3539 DE 2019": {
        "nombre": "Resolucion 3539 de 2019 (MinSalud)",
        "titulo": "Reporte de servicios negados por las EPS",
        "ambito": "Solo para el tema de negacion de servicios",
        "vigente": False,
        "derogada_por": (
            "figura como no vigente; verificar la norma que la reemplazo antes de citarla"
        ),
        "notas": (
            "Obliga a la EPS a registrar y reportar al Ministerio los servicios que niega. NO es "
            "una norma de habilitacion, como decia el catalogo del motor."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["servicios negados", "reporte", "EPS"],
    },
    "RESOLUCION 2284 DE 2023": {
        "nombre": "Resolución 2284 de 2023 (MinSalud)",
        "titulo": "Manual Único de Devoluciones, Glosas y Respuestas",
        "ambito": "Norma maestra vigente — CÓDIGOS TAXATIVOS de glosas",
        "vigente": True,
        # 25-08-2026: se carga el artículo 5 con su texto literal. Es el que de
        # verdad prohíbe exigir auditoría previa para radicar — el corpus se lo
        # atribuía al Decreto 780, con un texto inventado.
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto establecer los soportes de cobro y el "
                    "Manual Único de Devoluciones, Glosas y Respuestas, que deberán ser adoptados "
                    "por las entidades responsables de pago, los prestadores de servicios de salud "
                    "y los proveedores de tecnologías en salud, para la auditoría, reconocimiento "
                    "y pago de la prestación de servicios en salud o la provisión de tecnologías "
                    "en salud."
                ),
                "aplicacion": (
                    "Qué regula: los soportes de cobro y el Manual Único de Devoluciones, Glosas y "
                    "Respuestas, de obligatorio uso para pagadores, prestadores y proveedores."
                ),
                "keywords": ["objeto", "soportes de cobro", "manual único"],
            },
            "2": {
                "titulo": "Campo de aplicación",
                "texto": (
                    "La presente resolución aplica a: 2.1. Las entidades responsables de pago, a "
                    "saber: 2.1.1. Las entidades promotoras de salud; 2.1.2. Las entidades "
                    "adaptadas; 2.1.3. Las administradoras de riesgos laborales en su actividad en "
                    "salud 2.1.4. Las entidades territoriales cuando celebren acuerdos de "
                    "voluntades para las intervenciones individuales o colectivas; 2.1.5. Las "
                    "entidades que administran u operan los regímenes Especial y de Excepción, así "
                    "como el Fondo Nacional de Salud de las Personas Privadas de la Libertad, "
                    "cuando celebren acuerdos de. voluntades con los prestadores de servicios de "
                    "salud o con proveedores de tecnologías en salud a quienes les sea aplicable. "
                    "2.2. Los prestadores de servicios de salud 2.2.1. Las instituciones "
                    "prestadoras de servicios de salud; 2.2.2. Los profesionales independientes de "
                    "salud; 2.2.3. El transporte especial de pacientes. 2.3. Proveedores de "
                    "tecnologías en salud 2.3.1. Operadores logísticos de tecnologías en salud "
                    "2.3.2. Gestores farmacéuticos 2.3.3. Organizaciones no gubernamentales, "
                    "universidades, personas jurídicas y personas naturales que realicen la "
                    "disposición, almacenamiento, venta o entrega de tecnologías en salud en el "
                    "marco de lo dispuesto en el Capítulo 4 del Título 3 de la Parte 5 del Libro 2 "
                    "del Decreto número 780 de 2016."
                ),
                "aplicacion": (
                    "A quién obliga: EPS, entidades adaptadas, ARL en salud, entidades "
                    "territoriales, regímenes especiales y de excepción y el fondo de la población "
                    "privada de la libertad cuando contraten, prestadores y proveedores."
                ),
                "keywords": ["campo de aplicación", "ARL", "régimen especial", "PPL"],
            },
            "3": {
                "titulo": "Soportes de cobro de prestación de servicios y tecnologías en salud",
                "texto": (
                    "La factura de venta en salud deberá estar acompañada de los soportes que "
                    "respaldan la prestación de servicios y la provisión de las tecnologías en "
                    "salud, estos que deberán incluir el Registro Individual de Prestación de "
                    "Servicios de Salud (RIPS), que es de carácter obligatorio y como máximo, los "
                    "detallados en el Anexo Técnico número 1 que hace parte integral de la "
                    "presente resolución. Las entidades responsables de pago no podrán exigir "
                    "soportes adicionales para el trámite y pago de- las facturas de venta en "
                    "salud. No obstante, podrán pactar menos soportes de los establecidos en el "
                    "Anexo Técnico número 1 de la presente resolución, a excepción del Registro "
                    "Individual de Prestación de Servicios de Salud (RIPS). Los soportes deberán "
                    "ser enviados de forma digital o electrónica, de acuerdo con lo definido en el "
                    "Anexo Técnico número 2 “Envío y recepción de los soportes de cobro” que hace "
                    "parte integral de la presente resolución, y mediante los canales de "
                    "relacionamiento y mecanismos de entrega y actualización de la información, "
                    "principales y de contingencia, acordados por las partes. PARÁGRAFO. Las "
                    "entidades responsables de pago no podrán exigir el envío de los soportes "
                    "definidos en el Anexo Técnico número 1 de la presente resolución, ni el "
                    "diligenciamiento y presentación del Registro Individual de Prestación de "
                    "Servicios de Salud (RIPS) a los proveedores de tecnologías en salud que no "
                    "realizan la entrega de la tecnología directamente a la persona, para el "
                    "trámite y pago de la factura de venta en salud."
                ),
                "aplicacion": (
                    "La factura va con el RIPS y, como máximo, los soportes del Anexo Técnico 1. "
                    "La entidad no puede exigir soportes adicionales; solo puede pactar menos, "
                    "nunca sin el RIPS."
                ),
                "keywords": [
                    "soportes de cobro",
                    "soportes adicionales",
                    "RIPS",
                    "Anexo Técnico 1",
                ],
                "familias": ["SO"],
                "pedazo_para_la_ia": (
                    "Las entidades responsables de pago no podrán exigir soportes adicionales para "
                    "el trámite y pago de- las facturas de venta en salud. No obstante, podrán "
                    "pactar menos soportes de los establecidos en el Anexo Técnico número 1 de la "
                    "presente resolución, a excepción del Registro Individual de Prestación de "
                    "Servicios de Salud (RIPS)."
                ),
            },
            "4": {
                "titulo": "Manual Único de Devoluciones, Glosas y Respuestas",
                "texto": (
                    "Adóptese el Manual Único de Devoluciones, Glosas y Respuestas contenido en el "
                    "Anexo Técnico número 3 que hace parte integral de la presente resolución, el "
                    "cual es de obligatorio cumplimiento por las partes suscriptoras de los "
                    "acuerdos de voluntades, y para los proveedores de tecnologías en salud cuando "
                    "así se haya pactado, tal como lo prevé el artículo 2.5.3.4.4.5 del Decreto "
                    "número 780 de 2016. Las causas de devoluciones y glosas establecidas en el "
                    "Anexo Técnico número 3 de la presente resolución son taxativas, por lo que no "
                    "se podrán crear, eliminar o modificar las allí dispuestas. De señalarse "
                    "glosas diferentes o infundadas, la entidad responsable de pago estará "
                    "obligada a pagar intereses moratorios al prestador de servicios de salud o "
                    "proveedor de tecnologías en salud, en los términos del artículo 2.5.3.4.5.7 "
                    "del Decreto número 780 de 2016 y, adicionalmente, a los reconocimientos "
                    "económicos que se hubieren pactado en el marco del acuerdo de voluntades, "
                    "conforme con lo señalado en el artículo 2.5.3.4.5.8 del Decreto número 780 de "
                    "2016. PARÁGRAFO. Las entidades responsables de pago, los prestadores de "
                    "servicios de salud y los proveedores de tecnologías en salud deberán "
                    "identificar las causas específicas de glosas conforme con lo establecido en "
                    "el Manual Único adoptado mediante la presente resolución, sin que les sea "
                    "permitido aplicar o aceptar porcentajes globales de glosa."
                ),
                "aplicacion": (
                    "Las causales de devolución y de glosa son taxativas: no se crean ni se "
                    "modifican. La glosa diferente o infundada obliga a la entidad a pagar "
                    "intereses de mora (art. 2.5.3.4.5.7 del Decreto 780). El parágrafo prohíbe "
                    "los porcentajes globales de glosa."
                ),
                "keywords": [
                    "manual único",
                    "taxativas",
                    "glosa infundada",
                    "intereses moratorios",
                    "porcentajes globales",
                ],
                "familias": ["FA", "TA", "SO", "AU", "CO", "CL", "PE", "IN", "ME", "DE"],
                "pedazo_para_la_ia": (
                    "Las causas de devoluciones y glosas establecidas en el Anexo Técnico número 3 "
                    "de la presente resolución son taxativas, por lo que no se podrán crear, "
                    "eliminar o modificar las allí dispuestas. De señalarse glosas diferentes o "
                    "infundadas, la entidad responsable de pago estará obligada a pagar intereses "
                    "moratorios al prestador de servicios de salud o proveedor de tecnologías en "
                    "salud, en los términos del artículo 2.5.3.4.5.7 del Decreto número 780 de 2016"
                ),
            },
            "5": {
                "titulo": "Auditoría de cuentas médicas",
                "texto": (
                    "De conformidad con lo establecido en el artículo 2.5.3.4.3.3 del Decreto "
                    "número 780 de 2016, las entidades responsables de pago no podrán exigir que, "
                    "para radicar las facturas de venta en salud, se haya surtido un proceso de "
                    "auditoría previo o paso por mallas validadoras propias ni el envío previo de "
                    "la factura, actuaciones que se consideran prácticas dilatorias no "
                    "autorizadas. Corresponde a las entidades responsables de pago adelantar la "
                    "auditoría de las cuentas médicas. De contratar dicho proceso con un tercero, "
                    "este deberá sujetarse a lo establecido en la presente resolución, sin que "
                    "haya lugar a exigir condiciones o requisitos adicionales."
                ),
                "aplicacion": (
                    "ESTE es el artículo contra la entidad que condiciona la radicación a pasar "
                    "antes por su malla o su auditoría: la norma llama a eso «práctica dilatoria "
                    "no autorizada». Se cita por su nombre —Art. 5 de la Res. 2284 de 2023—, no "
                    "como artículo del Decreto 780."
                ),
                "keywords": [
                    "auditoría previa",
                    "radicación",
                    "mallas validadoras",
                    "prácticas dilatorias",
                ],
                "familias": ["DE"],
            },
            "6": {
                "titulo": "Procedimiento para devoluciones",
                "texto": (
                    "La entidad responsable de pago deberá determinar la aplicación de alguna de "
                    "las causales establecidas en la tabla de devoluciones del Manual Único de "
                    "Devoluciones, Glosas y Respuestas contenido en el Anexo Técnico 3 de la "
                    "presente resolución y comunicar al prestador o proveedor la devolución de la "
                    "factura, usando la codificación establecida, de conformidad con el siguiente "
                    "procedimiento: 6.1. La entidad responsable de pago, a partir de la radicación "
                    "y dentro de los cinco (5) días hábiles siguientes, podrá formular y "
                    "comunicar, por una única vez a los prestadores de servicios de salud o "
                    "proveedores de tecnologías en salud, la devolución de la factura de venta en "
                    "salud. Una vez vencido dicho término, no será posible aplicar devoluciones a "
                    "esa factura. 6.2. Comunicada la devolución y de considerarse por parte del "
                    "prestador de servicios de salud o proveedor de tecnologías en salud que esta "
                    "es injustificada, deberá dar respuesta dentro de los cinco (5) días hábiles "
                    "siguientes a la recepción de la misma. De guardar silencio dentro de ese "
                    "término, se entenderá que el prestador de servicios de salud o proveedor de "
                    "tecnologías en salud acepta tácitamente el motivo de devolución, debiendo "
                    "expedir la respectiva nota crédito. 6.3. La entidad responsable de pago "
                    "contará con cinco (5) días hábiles siguientes a la recepción de la respuesta "
                    "dada por el prestador o el proveedor, para aceptarla o notificar la "
                    "reiteración de la devolución. de no notificarse se entenderá que la "
                    "devolución era injustificada. PARÁGRAFO. Los términos establecidos en el "
                    "numeral 6.1 del presente artículo inician de forma simultánea al plazo "
                    "establecido en el inciso primero del artículo 57 de la Ley 1438 de 2011 para "
                    "la formulación y trámite de glosas."
                ),
                "aplicacion": (
                    "La devolución se formula una sola vez y dentro de los 5 días hábiles "
                    "siguientes a la radicación; vencido ese término no hay devolución posible. El "
                    "prestador responde en 5 días hábiles y la entidad tiene otros 5 para aceptar "
                    "o reiterar; si calla, la devolución era injustificada."
                ),
                "keywords": ["devoluciones", "cinco días hábiles", "única vez", "reiteración"],
                "familias": ["DE"],
                "pedazo_para_la_ia": (
                    "6.1. La entidad responsable de pago, a partir de la radicación y dentro de "
                    "los cinco (5) días hábiles siguientes, podrá formular y comunicar, por una "
                    "única vez a los prestadores de servicios de salud o proveedores de "
                    "tecnologías en salud, la devolución de la factura de venta en salud. Una vez "
                    "vencido dicho término, no será posible aplicar devoluciones a esa factura."
                ),
            },
            "7": {
                "titulo": "Aplicación del detalle de pagos",
                "texto": (
                    "Cuando el prestador de servicios de salud o proveedor de tecnologías en salud "
                    "no informe la aplicación del detalle de los pagos en los plazos previstos en "
                    "los artículos 2.5.3.4.5.1, 2.5.3.4.5.2 y 2.5.3.4.5.6 del Decreto número 780 "
                    "de 2016, según corresponda, se entenderá que el pago será aplicado a la "
                    "factura de venta en salud más antigua que haya sido aceptada expresa o "
                    "tácitamente, que se encuentre pendiente de pago y sobre la cual no haya "
                    "operado la prescripción."
                ),
                "aplicacion": (
                    "Si el prestador no informa a qué facturas se aplica un pago, se aplica a la "
                    "más antigua aceptada y pendiente de pago, sobre la que no haya operado la "
                    "prescripción. Es de cartera, no de glosas."
                ),
                "keywords": ["aplicación de pagos", "factura más antigua", "cartera"],
            },
            "8": {
                "titulo": "Detalle de pagos objeto de giro directo",
                "texto": (
                    "El detalle de la relación de facturas sobre las cuales la Administradora de "
                    "Recursos del Sistema General de Seguridad Social en Salud (ADRES) realizó el "
                    "giro directo a los prestadores de servicios de salud o proveedores de "
                    "tecnologías en salud, debe corresponder con el detalle que la entidad "
                    "responsable de pago informe a los prestadores de servicios de salud o "
                    "proveedores de tecnologías en salud, en cumplimiento de lo dispuesto en los "
                    "artículos 2.5.3.4.5.1 y 2.5.3.4.5.2 del Decreto número 780 de 2016, sin que "
                    "este pueda ser objeto de modificación posterior, salvo que se trate de "
                    "facturas que cuenten con glosa aceptada expresa o tácitamente y sobre las "
                    "cuales se hubiere realizado un pago previo a la aceptación de la glosa."
                ),
                "aplicacion": (
                    "El detalle de las facturas pagadas por giro directo de la ADRES no se puede "
                    "modificar después, salvo glosa aceptada con pago previo. Es de cartera."
                ),
                "keywords": ["giro directo", "ADRES", "detalle de pagos"],
            },
            "9": {
                "titulo": "Reintegro, devoluciones y descuentos de recursos",
                "texto": (
                    "En el marco del seguimiento a la ejecución del acuerdo de voluntades que "
                    "incluyan modalidades de pago prospectivas, cuando la entidad responsable de "
                    "pago identifique la ocurrencia de alguna de las causales establecidas en los "
                    "artículos 2.5.3.4.5.4 y 2.5.3.4.5.5 del Decreto número 780 de 2016, deberá "
                    "notificar dicha situación al prestador de servicios de salud o proveedor de "
                    "tecnologías en salud, para que este se pronuncie sobre su procedencia. De ser "
                    "procedente el reintegro, devolución o descuento, el prestador o proveedor "
                    "expedirá la respectiva nota crédito que permita a la entidad responsable de "
                    "pago realizar su descuento de las facturas aceptadas pendientes de pago, o de "
                    "no existir estas, el cobro de dichos recursos de forma directa. En todo caso, "
                    "la entidad responsable de pago deberá garantizar que se brinden esos "
                    "servicios o tecnologías en salud a través de otro prestador de servicios de "
                    "salud o proveedor de tecnologías en salud de la red integral e integrada."
                ),
                "aplicacion": (
                    "En los acuerdos con modalidades prospectivas, la entidad notifica la causal "
                    "de reintegro y el prestador se pronuncia antes de la nota crédito."
                ),
                "keywords": ["reintegro", "descuentos", "modalidades prospectivas", "nota crédito"],
            },
            "10": {
                "titulo": "Registro de información transaccional",
                "texto": (
                    "La información transaccional correspondiente al envío y recepción de los "
                    "soportes de cobro, así como la comunicación de devoluciones, glosas y "
                    "respuestas, se debe realizar de forma automatizada, en línea y en el formato "
                    "de datos que permita capturar la información, a través de los canales de "
                    "relacionamiento y mecanismos de entrega y actualización de información "
                    "pactados. Esta información deberá estar registrada conforme con los "
                    "lineamientos adoptados en el numeral 2 del Anexo Técnico número 3 de la "
                    "presente resolución."
                ),
                "aplicacion": (
                    "El envío de soportes, devoluciones, glosas y respuestas se registra en línea, "
                    "de forma automatizada, por los canales pactados."
                ),
                "keywords": ["información transaccional", "en línea", "canales"],
            },
            "11": {
                "titulo": "Inspección, vigilancia y control",
                "texto": (
                    "La Superintendencia Nacional de Salud, las entidades territoriales y las "
                    "demás entidades que en el marco de sus competencias realizan inspección, "
                    "vigilancia y control velarán por el cumplimiento de lo establecido en la "
                    "presente resolución."
                ),
                "aplicacion": (
                    "La Supersalud y las entidades territoriales vigilan el cumplimiento de la "
                    "resolución."
                ),
                "keywords": ["Supersalud", "inspección y vigilancia"],
            },
            "12": {
                "titulo": "Transitoriedad",
                "texto": (
                    "Las entidades responsables de pago, los prestadores de servicios de salud y "
                    "los proveedores de tecnologías en salud, deberán implementar las "
                    "disposiciones establecidas en la presente resolución, de acuerdo con el "
                    "siguiente cronograma y clasificación de las entidades, así: Tipo de entidad "
                    "Fecha de inicio Grupo 1: Prestadores de Servicios de Salud con servicios de "
                    "alta complejidad habilitados y activos en REPS al 2 de septiembre de 2024 "
                    "según el listado dispuesto por el Ministerio en el micrositio de FEV-RIPS en "
                    "el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y las Entidades Responsables de Pago 1o de febrero de 2025 Grupo 2: "
                    "Prestadores de Servicios de Salud con servicios de mediana complejidad "
                    "habilitados y activos en REPS al 2 de septiembre de 2024 según el listado "
                    "dispuesto por el Ministerio en el micrositio de FEV-RIPS en el siguiente "
                    "enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "1o de abril de 2025 Grupo 3: Prestadores de Servicios de Salud con servicios "
                    "de baja complejidad, profesionales independientes no obligados a FEV en salud "
                    "y entidades con objeto social diferente habilitados y activos en REPS al 2 de "
                    "septiembre de 2024 según el listado dispuesto por el Ministerio en el "
                    "micrositio de FEV-RIPS en el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y los Proveedores de Tecnologías en Salud en el marco del Decreto número 441 "
                    "de 2022 incorporado en el Decreto número 780 de 2016 1o de junio de 2025 Los "
                    "servicios y tecnologías en salud, prestados o suministrados antes de la fecha "
                    "de inicio establecida para cada uno de los grupos definidos en el presente "
                    "artículo, dispondrán hasta el 31 de diciembre de 2025 para atender las "
                    "disposiciones contenidas en la Resolución 3047 de 2008 y sus modificatorias, "
                    "la Resolución 416 de 2009 y la Resolución 4331 de 2012, así como la "
                    "Resolución 3253 de 2009, y para los procesos de auditoría deberán aplacarse "
                    "los términos del artículo 57 de la Ley 1438 de 2011."
                ),
                "aplicacion": (
                    "Desde cuándo rige para cada grupo: el 1 de febrero de 2025 para el grupo 1, "
                    "donde están los prestadores de alta complejidad como el HUS, y para las "
                    "entidades responsables de pago. Lo prestado antes tuvo hasta el 31-12-2025 "
                    "para la Res. 3047 de 2008, y su auditoría va por el art. 57 de la Ley 1438. "
                    "Es el texto que dejó la Res. 1885 de 2024."
                ),
                "keywords": [
                    "transitoriedad",
                    "grupo 1",
                    "alta complejidad",
                    "1 de febrero de 2025",
                    "Resolución 3047",
                ],
            },
            "13": {
                "titulo": "Vigencia",
                "texto": "La presente resolución rige a partir de su publicación.",
                "aplicacion": (
                    "Rige desde su publicación; se expidió el 28-12-2023. Desde cuándo se aplica a "
                    "cada prestador lo fija el art. 12."
                ),
                "keywords": ["vigencia"],
            },
        },
        "articulos_completos": True,
        "verificada": (
            "25-08-2026 contra el texto oficial (normograma SuperSalud) · 01-12-2026 (Fase "
            "1, MG-36): arts. 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, texto literal del "
            "normograma de la Supersalud (resolucion_minsaludps_2284_2023.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_2284_2023.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 13. VIGENCIA.»"
        ),
        "ultimo_articulo": 13,
        "anexos": {
            "Anexo Técnico No. 3": "Listado TAXATIVO de códigos de glosa (6 dígitos). La EPS no puede inventar códigos fuera de este catálogo.",
        },
        "reemplaza": "Resolución 3047/2008 Anexo Técnico 5 (que queda como antecedente procedimental)",
        "keywords": ["manual único", "glosas", "códigos taxativos", "2284", "anexo técnico 3"],
    },
    # Ronda 14 (Bug P): la Resolución 1885 de 2018 es la del MIPRES
    # (Mi Prescripción), distinta a la Resolución 1885 de 2024 que el
    # corpus ya tenía (esa es de cronograma del Manual Único). El verifier
    # marcaba la de 2018 como inexistente porque solo tenía la de 2024.
    "RESOLUCION 1885 DE 2018": {
        "nombre": "Resolución 1885 de 2018 (MinSalud)",
        "titulo": "Procedimiento MIPRES — prescripción de servicios y tecnologías no incluidas en PBS",
        "ambito": "Prescripción NoPBS — vigencia de la prescripción y trámite",
        "vigente": True,
        "articulos": {
            "art_14": {
                "titulo": "DE LAS PRESCRIPCIONES EN EL ÁMBITO DE ATENCIÓN HOSPITALARIA",
                "texto": (
                    "Cuando el profesional de la salud se encuentre prescribiendo tecnologías en "
                    "salud no financiadas con recursos de la UPC o servicios complementarios, en "
                    "el ámbito hospitalario de atención, ya sea internación, domiciliario o "
                    "urgencias deberá tener en cuenta lo siguiente: 1. En casos de urgencia "
                    "vital, la prescripción de tecnologías no financiadas con recursos de la UPC "
                    "o servicios complementarios podrá efectuarse en la herramienta tecnológica "
                    "dispuesta por este Ministerio de forma posterior a la prestación de los "
                    "servicios durante las doce (12) horas siguientes a la atención y hasta el "
                    "momento del egreso del paciente. 2. En caso de servicios hospitalarios con "
                    "internación en institución o domiciliaria, la prescripción se podrá "
                    "registrar en la herramienta tecnológica, durante la internación y hasta la "
                    "fecha del egreso. En caso de que se presenten excedentes en cuanto a las "
                    "cantidades prescritas por el profesional de la salud, la evidencia de "
                    "entrega para efectos del recobro/cobro ante la ADRES, se realizará contra "
                    "lo efectivamente suministrado y facturado. 3. Sin perjuicio de lo "
                    "establecido en el numeral anterior del presente artículo, el profesional de "
                    "la salud deberá conforme a la normatividad vigente registrar en la historia "
                    "clínica, el plan de tratamiento de forma habitual, y prescribirá en el "
                    "ordenamiento médico diario el manejo que se requiera realizar. 4. Cuando se "
                    "trate de prescripciones para el egreso hospitalario, se debe tener en "
                    "cuenta lo siguiente: i) si corresponde a prescripciones necesarias para "
                    "garantizar la continuidad del tratamiento posterior al egreso hospitalario, "
                    "el profesional de la salud deberá seleccionar el ámbito ambulatorio "
                    "priorizado en la herramienta tecnológica de que trata la presente "
                    "Resolución, y podrá generar la solicitud hasta por un mes de tratamiento; "
                    "ii) si un usuario requiere continuar tratamiento en hospitalización "
                    "domiciliaria, el profesional de la salud tratante de la IPS que efectúa el "
                    "egreso deberá seleccionar el ámbito de atención hospitalario - domiciliario "
                    "para generar el plan de manejo de las tecnologías no financiadas con "
                    "recursos de la UPC o servicios complementarios, en la herramienta "
                    "tecnológica dispuesta para tal fin; iii) Cuando se requiera ajustar o "
                    "cambiar el plan de manejo en el ámbito de atención domiciliaria, "
                    "corresponderá a los profesionales de la salud de la IPS domiciliaria, la "
                    "prescripción en la herramienta tecnológica. 5. Cuando la IPS no haga parte "
                    "de la red de prestadores de la EPS o EOC y se requiera atención de "
                    "urgencias e incluso posterior a ello, se defina la hospitalización del "
                    "usuario, se podrá utilizar el ámbito de atención de urgencias desde el "
                    "ingreso hasta el egreso hospitalario, siempre y cuando se informe y sea "
                    "autorizado por la EPS o EOC tal condición, en los términos estipulados para "
                    "dicho reporte, so pena de incurrir en omisión a la obligación de reportar "
                    "la información. [NOTA DE VIGENCIA: Resolución derogada por el artículo 53 "
                    "de la Resolución 740 de 2024] "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: el otro revisor tiene razón "
                    "(AMBOS_MAL). Descargué el texto oficial completo de la Resolución 1885 de "
                    "2018 del Normograma de la SuperSalud y lo verifiqué línea por línea. (a) "
                    "EXISTE: el artículo 14 sí existe en la Resolución 1885 de 2018. (b) "
                    "EPÍGRAFE GUARDADO: FALSO. El corpus dice «Vigencia de la prescripción "
                    "MIPRES». El epígrafe real, literal, es «DE LAS "
                ),
                "keywords": [],
            },
            "art_22": {
                "titulo": "RESPONSABILIDAD DE LA IPS",
                "texto": (
                    "<Resolución derogada por el artículo 53 de la Resolución 740 de 2024> Las "
                    "IPS deben conformar la Junta de Profesionales de la Salud de acuerdo con la "
                    "obligatoriedad establecida en la presente Resolución, les corresponderá: 1. "
                    "Disponer de los mecanismos necesarios para garantizar el funcionamiento de "
                    "la Junta de Profesiones de la Salud, de conformidad con los integrantes "
                    "establecidos en la presente Resolución, para dar la respuesta, en cada "
                    "caso, en los tiempos previstos en la garantía del suministro establecida en "
                    "esta resolución. 2. Reportar oportunamente la decisión adoptada por la "
                    "Junta de Profesionales de la Salud en la herramienta tecnológica que el "
                    "Ministerio de Salud y Protección dispone para ello, en los tiempos "
                    "previstos en el presente acto administrativo so pena de las sanciones a que "
                    "haya lugar por no realizarlo. 3. Garantizar que bajo ninguna circunstancia "
                    "el personal administrativo de las Instituciones Prestadoras de Salud (IPS), "
                    "hagan parte de Juntas, así sean profesionales de la salud. 4. Instaurar "
                    "mecanismos para evitar que los miembros de las Juntas de Profesionales de "
                    "la Salud reciban reconocimientos en especie o económicos de compañías "
                    "productoras y distribuidoras de tecnologías en salud. "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y NO pude: la fuente oficial le da la razón al "
                    "otro revisor. Descargué la compilación oficial de la Resolución 1885 de "
                    "2018 MSPS del Normograma de la Superintendencia Nacional de Salud (281 KB "
                    "de HTML, texto completo con notas de vigencia) y busqué el artículo 22. (a) "
                    "El artículo 22 EXISTE. (b) Su epígrafe real es «RESPONSABILIDAD DE LA IPS», "
                    "no «MIPRES en eventos espec "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["Resolución 1885", "MIPRES", "no PBS", "prescripción"],
    },
    "RESOLUCION 1885 DE 2024": {
        "nombre": "Resolución 1885 de 2024 (MinSalud)",
        "titulo": "Cronograma gradual implementación Manual Único",
        "ambito": "Implementación Res. 2284/2023 por complejidad",
        "vigente": True,
        "notas": (
            "Resolución 00001885 del 30-09-2024 (Diario Oficial 52.896 del 01-10-2024): "
            "«Por la cual se modifica la Resolución número 2284 de 2023 y, se dictan otras "
            "disposiciones». Tiene tres artículos: el 1 cambia el art. 12 (transitoriedad) "
            "de la Res. 2284; el 2 sustituye su Anexo Técnico 1 «Soportes de cobro»; el 3 "
            "dice que rige desde su expedición."
        ),
        "articulos": {
            "1": {
                "titulo": "Transitoriedad (modifica el artículo 12 de la Resolución 2284 de 2023)",
                "texto": (
                    "ARTÍCULO 1o. Modifíquese el artículo 12 de la Resolución número 2284 de 2023, "
                    "modificado por el artículo 1o de la Resolución número 627 de 2024, el cual "
                    "quedará así: 'Artículo 12. Transitoriedad. Las entidades responsables de "
                    "pago, los prestadores de servicios de salud y los proveedores de tecnologías "
                    "en salud, deberán implementar las disposiciones establecidas en la presente "
                    "resolución, de acuerdo con el siguiente cronograma y clasificación de las "
                    "entidades, así: Tipo de entidad / Fecha de inicio Grupo 1: Prestadores de "
                    "Servicios de Salud con servicios de alta complejidad habilitados y activos en "
                    "REPS al 2 de septiembre de 2024 según el listado dispuesto por el Ministerio "
                    "en el micrositio de FEV-RIPS en el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y las Entidades Responsables de Pago — 1o de febrero de 2025 Grupo 2: "
                    "Prestadores de Servicios de Salud con servicios de mediana complejidad "
                    "habilitados y activos en REPS al 2 de septiembre de 2024 según el listado "
                    "dispuesto por el Ministerio en el micrositio de FEV-RIPS en el siguiente "
                    "enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "— 1o de abril de 2025 Grupo 3: Prestadores de Servicios de Salud con "
                    "servicios de baja complejidad, profesionales independientes no obligados a "
                    "FEV en salud y entidades con objeto social diferente habilitados y activos en "
                    "REPS al 2 de septiembre de 2024 según el listado dispuesto por el Ministerio "
                    "en el micrositio de FEV-RIPS en el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y los Proveedores de Tecnologías en Salud en el marco del Decreto número 441 "
                    "de 2022 incorporado en el Decreto número 780 de 2016 — 1o de junio de 2025 "
                    "Los servicios y tecnologías en salud, prestados o suministrados antes de la "
                    "fecha de inicio establecida para cada uno de los grupos definidos en el "
                    "presente artículo, dispondrán hasta el 31 de diciembre de 2025 para atender "
                    "las disposiciones contenidas en la Resolución 3047 de 2008 y sus "
                    "modificatorias, la Resolución 416 de 2009 y la Resolución 4331 de 2012, así "
                    "como la Resolución 3253 de 2009, y para los procesos de auditoría deberán "
                    "aplacarse los términos del artículo 57 de la Ley 1438 de 2011.' "
                ),
                "aplicacion": (
                    "Dice desde cuándo rige la Res. 2284 de 2023 para cada grupo de prestadores "
                    "(alta complejidad y entidades responsables de pago, 1-02-2025; mediana, "
                    "1-04-2025; baja y proveedores, 1-06-2025). Lo prestado antes de esa fecha "
                    "tuvo hasta el 31-12-2025 para atenderse con la Res. 3047 de 2008 y demás. "
                    "Sirve para saber qué manual rige una factura vieja. «Aplacarse» está así en "
                    "el texto publicado; se lee «aplicarse»."
                ),
                "nota_de_verificacion": (
                    "Fui yo mismo a la fuente oficial y NO pude refutar el hallazgo: el corpus "
                    "está mal en los tres puntos señalados. (1) «cronograma» no es un artículo. La "
                    "Resolución 00001885 de 2024 (30 de septiembre de 2024, Diario Oficial No. "
                    "52.896 del 1 de octubre de 2024) tiene únicamente tres artículos: 1o, 2o y "
                    "3o. El cronograma está dentro del ARTÍCULO 1o, que sustituye el artículo 12 "
                    "de la Resolución 2284 "
                ),
                "keywords": [],
            },
            "2": {
                "titulo": "Modifica el Anexo Técnico 1 de la Resolución 2284 de 2023",
                "texto": (
                    "Modifíquese el Anexo Técnico número 1 de la Resolución número 2284 de 2023, "
                    "el cual quedará conforme al Anexo Técnico número 1 que hace parte integral de "
                    "la presente resolución."
                ),
                "aplicacion": (
                    "Cambia la lista de soportes de cobro: el anexo vigente es el de esta "
                    "resolución (el motor lo tiene transcrito en anexos_soportes)."
                ),
                "keywords": ["Anexo Técnico 1", "soportes de cobro"],
            },
            "3": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su expedición y modifica "
                    "el artículo 12 y el Anexo Técnico número 1o de la Resolución número 2284 de "
                    "2023."
                ),
                "aplicacion": (
                    "Rige desde su expedición (30-09-2024) y modifica el art. 12 y el Anexo "
                    "Técnico 1 de la Res. 2284 de 2023."
                ),
                "keywords": ["vigencia"],
            },
        },
        "verificada": (
            "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se "
            "corrigió; el 01-12-2026, sus tres artículos en el normograma Supersalud "
            "(resolucion_minsaludps_1885_2024) · 01-12-2026 (Fase 1, MG-36): arts. 2, 3, "
            "texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1885_2024.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1885_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 3o. VIGENCIA.»"
        ),
        "ultimo_articulo": 3,
        "keywords": ["cronograma", "implementación", "2025"],
    },
    "RESOLUCION 2275 DE 2023": {
        "nombre": "Resolución 2275 de 2023 (MinSalud)",
        "titulo": "Factura Electrónica de Venta en Salud (FEV) + RIPS",
        "ambito": "Facturación electrónica — validación previa MinSalud",
        # DEROGADA (verificado el 24-08-2026 en el PDF oficial del Ministerio).
        # El sistema la daba por vigente y la citaba en seis sitios distintos
        # como fundamento de facturación electrónica. La derogó la Resolución
        # 948 del 14 de mayo de 2026, que rige desde su expedición. Un dictamen
        # radicado hoy que se apoye en ella le entrega a la EPS la forma de
        # desmontar el argumento: basta con mostrar la derogatoria.
        #
        # NO se borra del corpus: para servicios prestados antes del 14-05-2026
        # sigue siendo la norma aplicable, y hay que poder citarla bien.
        "vigente": False,
        "derogada_desde": "2026-05-14",
        "derogada_por": (
            "la derogó la Resolución 948 del 14 de mayo de 2026, que rige desde su "
            "expedición (junto con las Resoluciones 558 y 1884 de 2024)"
        ),
        "keywords": ["FEV", "RIPS", "factura electrónica", "validación", "derogada"],
    },
    "RESOLUCION 948 DE 2026": {
        # Agregada el 24-08-2026, transcrita del PDF oficial del Ministerio de
        # Salud (resolucion-0948-de-2026.pdf, 17 páginas). Es la que rige hoy
        # para RIPS y factura electrónica; el sistema no la tenía y seguía
        # citando la derogada.
        "nombre": "Resolución 948 del 14 de mayo de 2026 (MinSalud)",
        "titulo": "RIPS como soporte de la Factura Electrónica de Venta en salud",
        "ambito": "Facturación electrónica y RIPS — norma vigente desde el 14-05-2026",
        "vigente": True,
        "notas": (
            "Artículo 1: reglamenta el Registro Individual de Prestación de Servicios "
            "de Salud (RIPS) como soporte de la Factura Electrónica de Venta (FEV) en "
            "salud y adopta los documentos técnicos. Su artículo de vigencia dice que "
            "rige a partir de su expedición y deroga las Resoluciones 2275 de 2023 y "
            "558 y 1884 de 2024. OJO CON LA FECHA DEL SERVICIO: para lo prestado antes "
            "del 14 de mayo de 2026 la norma aplicable sigue siendo la Res. 2275/2023."
        ),
        "verificada": (
            "24-08-2026 PDF oficial MinSalud · 01-12-2026 (Fase 1, MG-36): arts. 1, 4, 8, "
            "15, 23, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0948_2026.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0948_2026.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 23. VIGENCIA Y DEROGATORIAS.»"
        ),
        "ultimo_articulo": 23,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto reglamentar el Registro Individual de "
                    "Prestación de Servicios de Salud (RIPS) como soporte de la Factura "
                    "Electrónica de Venta (FEV) en salud y adoptar los documentos técnicos que se "
                    "relacionan a continuación, los cuales serán publicados en la página web del "
                    "Ministerio de Salud y Protección Social: 1. Documento técnico 1: "
                    '"ESPECIFICACIONES TÉCNICAS DE LOS CAMPOS DE DATOS Y LAS REGLAS DE VALIDACIÓN '
                    'DEL RIPS COMO SOPORTE DE LA FEV EN SALUD". 2. Documento técnico 2: "CAMPOS DE '
                    'DATOS DEL SECTOR SALUD, ADICIONALES A LA GENERACIÓN DE LA FEV".'
                ),
                "aplicacion": (
                    "Reglamenta el RIPS como soporte de la factura electrónica de venta en salud y "
                    "adopta sus dos documentos técnicos."
                ),
                "keywords": ["RIPS", "factura electrónica", "documentos técnicos"],
            },
            "4": {
                "titulo": "Registro Individual de Prestación de Servicios de Salud (RIPS)",
                "texto": (
                    "El Registro Individual de Prestación de Servicios de Salud (RIPS) es el "
                    "conjunto de datos que contiene la información relacionada con la prestación o "
                    "provisión de servicios y tecnologías de salud al usuario. El Registro "
                    "Individual de Prestación de Servicios de Salud (RIPS) se utilizará para los "
                    "procesos de prestación o provisión de servicios y tecnologías de salud y su "
                    "facturación, así como para los procesos de dirección, regulación y control. "
                    "El Registro Individual de Prestación de Servicios de Salud (RIPS) será "
                    "generado, validado y enviado como soporte de la factura de venta por parte de "
                    "los facturadores electrónicos del sector salud, esto es, prestadores de "
                    "servicios de salud, proveedores de tecnologías en salud y otras entidades que "
                    "en el marco de sus funciones legales deban entregarlos."
                ),
                "aplicacion": (
                    "Qué es el RIPS y quién lo genera, valida y envía como soporte de la factura."
                ),
                "keywords": ["RIPS", "soporte de la factura"],
            },
            "8": {
                "titulo": "Obligatoriedad del reporte",
                "texto": (
                    "Los facturadores electrónicos del sector salud deben reportar el Registro "
                    "Individual de Prestación de Servicios de Salud (RIPS) de todas las atenciones "
                    "de salud realizadas como soporte de la Factura Electrónica de Venta (FEV) en "
                    "salud, con validación previa de la Unidad Administrativa Especial Dirección "
                    "de Impuestos y Aduanas Nacionales (DIAN), en los términos previstos en el "
                    "artículo 12 de la presente resolución. Si se realizan notas crédito, notas "
                    "débito y demás instrumentos electrónicos a la Factura Electrónica de Venta "
                    "(FEV) en salud, así como respuesta a glosas, los Registros Individuales de "
                    "Prestación de Servicios de Salud (RIPS) deberán actualizarse conforme con "
                    "dichos documentos, debiendo enviarse por parte de los obligados a reportar "
                    "los Registros Individuales de Prestación de Servicios de Salud (RIPS) que los "
                    "soportan, los cuales surtirán el proceso de validación única y disposición a "
                    "las Entidades Responsables de Pago (ERP) y demás pagadores. Cuando se "
                    "presenten glosas relacionadas con la calidad de la información consignada en "
                    "los Registros Individuales de Prestación de Servicios de Salud (RIPS), "
                    "conforme con lo definido en el Manual Único de Devoluciones, Glosas y "
                    "Respuestas, que no afecten el valor monetario facturado y, por ende, no "
                    "generan notas crédito o notas débito, el facturador electrónico del sector "
                    "salud debe presentar la respuesta de glosas mediante notas de ajuste "
                    "soportando en los Registros Individuales de Prestación de Servicios de Salud "
                    "(RIPS) el(los) dato(s) que subsana(n) la glosa. La respuesta a glosas y el "
                    "Registro Individual de Prestación de Servicios de Salud (RIPS) soporte de "
                    "esta, serán enviados a la Entidad Responsable de Pago (ERP) o demás pagadores "
                    "y al Ministerio. Las entidades con objeto social diferente y demás entidades "
                    "obligadas a reportar el Registro Individual de Prestación de Servicios de "
                    "Salud (RIPS) sin factura, deberán adelantar la transmisión de información "
                    "ante el mecanismo único de validación de acuerdo con la realización de sus "
                    "actividades, mínimo de manera diaria y máximo de manera mensual, en este "
                    "último caso dentro de los 5 primeros días calendario del mes siguiente al "
                    "objeto de reporte. PARÁGRAFO 1o. Los destinatarios de este acto "
                    "administrativo no podrán modificar, reducir o adicionar los datos, ni la "
                    "estructura y especificaciones técnicas definidas en el Documento Técnico "
                    '"Campos y Reglas de Validación del RIPS como soporte de la FEV en Salud". '
                    "PARÁGRAFO 2o. Las Entidades Responsables de Pago (ERP) y demás pagadores no "
                    "podrán solicitar estadísticas o reportes consolidados que puedan ser "
                    "obtenidos a partir de los datos definidos en esta resolución. PARÁGRAFO 3o. "
                    "Para efectos del reporte del Registro Individual de Prestación de Servicios "
                    "de Salud (RIPS), en los contratos bajo la modalidad de pago por capitación, "
                    "las Facturas Electrónicas de Venta (FEV) en salud deberán cumplir con lo "
                    "dispuesto en el parágrafo 2 del artículo 14 de la presente resolución. "
                    "PARÁGRAFO 4o. Para efectos del reporte de intervenciones colectivas o de "
                    "gestión en salud pública, no será exigible la generación ni el reporte del "
                    "Registro Individual de Prestación de Servicios de Salud (RIPS). En "
                    "consecuencia, los prestadores de servicios de salud deberán continuar con la "
                    "generación de la facturación convencional, con sujeción a los mecanismos de "
                    "validación establecidos por la Unidad Administrativa Especial Dirección de "
                    "Impuestos y Aduanas Nacionales (DIAN). Sin perjuicio de lo anterior, para "
                    "efectos de seguimiento, monitoreo y evaluación de la gestión en salud "
                    "pública, se dará aplicación a lo dispuesto en la Resolución número 1597 de "
                    "2025, en especial lo previsto en su artículo 24, en relación con el "
                    "seguimiento y evaluación de la gestión territorial integral en salud pública "
                    "y del Plan de Intervenciones Colectivas (PIC). En este marco, el Ministerio "
                    "de Salud y Protección Social definirá e implementará los mecanismos para el "
                    "reporte progresivo de la información requerida, conforme a los lineamientos "
                    "que para el efecto se expidan."
                ),
                "aplicacion": (
                    "El RIPS de toda atención va como soporte de la factura, con validación previa "
                    "de la DIAN. La glosa por la calidad de los datos del RIPS que no cambia el "
                    "valor facturado se contesta con nota de ajuste y el RIPS corregido. La "
                    "entidad no puede pedir estadísticas que salgan de esos datos."
                ),
                "keywords": ["RIPS", "nota de ajuste", "respuesta a glosas", "calidad del dato"],
            },
            "15": {
                "titulo": (
                    "Proceso de radicación de la factura electrónica de venta en salud ante la "
                    "entidad responsable de pago o demás pagadores"
                ),
                "texto": (
                    "Los facturadores electrónicos del sector salud disponen de veintidós (22) "
                    "días hábiles, contados a partir de la fecha de expedición de la factura "
                    "electrónica de venta con validación previa de la Unidad Administrativa "
                    "Especial Dirección de Impuestos y Aduanas Nacionales (DIAN), para la "
                    "radicación ante las entidades responsables de pago o demás pagadores, de la "
                    "factura y el Registro Individual de Prestación de Servicios de Salud (RIPS) "
                    "aprobados por el mecanismo único de validación del Ministerio, junto con los "
                    "demás soportes determinados en el acuerdo de voluntades, sin sobrepasar el "
                    "listado máximo definido en la normatividad vigente. Las entidades pagadoras "
                    "deberán generar el número único de radicación el que deberá comunicarse "
                    "inmediatamente al emisor de la factura. El número único de radicación será "
                    "informado al facturador electrónico del sector salud conforme con el "
                    "mecanismo establecido por las partes y al Ministerio de Salud y Protección "
                    "Social a través del módulo FEV-RIPS del Sistema Integral de Información "
                    "Financiera y Asistencial (SIIFA), de conformidad con lo dispuesto en la "
                    "Resolución número 1962 de 2025 expedida por este Ministerio. PARÁGRAFO 1o. El "
                    "facturador electrónico del sector salud anulará la factura cuando no se haya "
                    "realizado la radicación dentro del plazo previsto en este artículo, "
                    "procediendo la expedición de una nueva factura para el cobro de los servicios "
                    "y tecnologías prestados. PARÁGRAFO 2o. En los acuerdos de voluntades en los "
                    "que se haya pactado la modalidad de pago por capitación, la expedición y "
                    "entrega de la primera factura electrónica de venta se hará sin el Registro "
                    "Individual de Prestación de Servicios de Salud (RIPS). Para la expedición y "
                    "entrega desde la segunda y hasta la última factura a las Entidades "
                    "Responsables de Pago (ERP) y demás pagadores será necesario entregar los "
                    "Registros Individuales de Prestación de Servicios de Salud (RIPS) del periodo "
                    "anterior, aprobados por el mecanismo único de validación junto con los demás "
                    "soportes. Para el periodo final deberán validarse los Registros Individuales "
                    "de Prestación de Servicios de Salud (RIPS) de dicho periodo a través del "
                    "mecanismo único de validación, los cuales se entregarán con los demás "
                    "soportes. PARÁGRAFO 3o. Este Ministerio creará un módulo para la recepción en "
                    "el mecanismo único de validación de las facturas generadas por las compras "
                    "masivas realizadas por las Entidades Promotoras de Salud (EPS) a los "
                    "fabricantes, importadores y titulares de registro sanitario de medicamentos, "
                    "dispositivos e insumos. En estos casos, se utilizarán facturas electrónicas "
                    "de venta convencionales con validación previa de la Unidad Administrativa "
                    "Especial Dirección de Impuestos y Aduanas Nacionales (DIAN), las cuales no "
                    "estarán soportadas con un Registro Individual de Prestación de Servicios de "
                    "Salud (RIPS), ni requerirán de los campos adicionales del sector salud. El "
                    "Ministerio de Salud y Protección Social definirá la información a diligenciar "
                    "en estas facturas que será validada en el módulo de recepción para permitir "
                    "su transmisión y generar el respectivo Código único de Validación. También se "
                    "usará este módulo para la recepción de las facturas por actividades de salud "
                    "pública y de intervenciones colectivas. PARÁGRAFO 4o. Las Entidades "
                    "Responsables de Pago (ERP) y los facturadores electrónicos deberán contar con "
                    "procesos automatizados y en línea, que permitan la trazabilidad cronológica "
                    "de la transferencia de información y el acuse de recibido de esta, en los "
                    "términos de la Ley 527 de 1999."
                ),
                "aplicacion": (
                    "El prestador tiene 22 días hábiles desde la expedición de la factura validada "
                    "por la DIAN para radicarla con el RIPS aprobado y los soportes pactados. La "
                    "entidad genera el número único de radicación y lo comunica de inmediato. Sin "
                    "radicación a tiempo, la factura se anula y se expide otra."
                ),
                "keywords": [
                    "radicación",
                    "veintidós días hábiles",
                    "número único de radicación",
                    "anulación",
                ],
            },
            "23": {
                "titulo": "Vigencia y derogatorias",
                "texto": (
                    "El presente acto administrativo rige a partir de la fecha de su expedición y "
                    "deroga las Resoluciones números 2275 de 2023, 558 y 1884 de 2024. PARÁGRAFO "
                    "TRANSITORIO. La aplicación de la presente resolución se realizará de manera "
                    "gradual, de tal forma que, a partir del primero (1) de junio de 2026 entrarán "
                    "en vigor las reglas de validación que se pasan de notificación a rechazo y a "
                    "partir del primero (1) de julio de 2026 serán exigibles los ajustes de "
                    "versión de software de carácter estructural."
                ),
                "aplicacion": (
                    "Rige desde su expedición (14-05-2026) y deroga las Res. 2275 de 2023, 558 y "
                    "1884 de 2024. Las reglas de validación que pasan a rechazo rigen desde el 1 "
                    "de junio de 2026 y los ajustes de software, desde el 1 de julio de 2026."
                ),
                "keywords": ["vigencia", "derogatorias", "Resolución 2275", "1 de junio de 2026"],
            },
        },
        "keywords": [
            "RIPS",
            "FEV",
            "factura electrónica",
            "soporte de cobro",
            "948 de 2026",
        ],
    },
    "RESOLUCION 3047 DE 2008": {
        # DEROGADA — corregido el 27-08-2026 contra el texto oficial.
        #
        # El corpus la daba como «vigente: True» con la nota «sigue vigente
        # como referente histórico y para casos en transición». Eso hacía que
        # el revisor de citas la aprobara, y un dictamen real del 27-08 fundó
        # TODA su defensa de soportes en su Anexo Técnico 5, citándola seis
        # veces. Ese dictamen es tumbable de entrada.
        #
        # La derogatoria es expresa y está fechada. Texto literal del Art. 20
        # de la Resolución 2335 de 2023, tal como quedó tras su modificación:
        #
        #   «ARTÍCULO 20. DEROGATORIAS. <Artículo modificado por el artículo 2
        #    de la Resolución 1886 de 2024. El nuevo texto es el siguiente:>
        #    El presente acto administrativo deroga la Resolución número 3047
        #    de 2008 y sus modificatorias, la Resolución número 416 de 2009 y
        #    la Resolución número 4331 de 2012, así como la Resolución número
        #    3253 de 2009; a partir del 1 de abril de 2026.»
        #
        # Se descargó del normograma de la Superintendencia Nacional de Salud
        # (resolucion_minsaludps_2335_2023.htm) el 27-08-2026.
        #
        # OJO CON LAS FECHAS, que aquí es donde se decide: para un servicio
        # prestado ANTES del 1 de abril de 2026 la 3047 sí era la norma
        # aplicable y citarla es correcto. Para uno posterior, no. Por eso no
        # se borra del corpus: se marca, con la fecha desde la que dejó de
        # regir, y el motor escoge según la fecha de la atención.
        "nombre": "Resolución 3047 de 2008",
        "titulo": "Formatos y procedimientos entre prestadores y pagadores (DEROGADA)",
        "ambito": "Aplicable solo a servicios prestados antes del 1 de abril de 2026",
        "vigente": False,
        "derogada_desde": "2026-04-01",
        "derogada_por": (
            "Resolución 2335 de 2023, artículo 20 (modificado por el artículo 2 de la "
            "Resolución 1886 de 2024), que la deroga expresamente A PARTIR DEL 1 DE "
            "ABRIL DE 2026 junto con la Res. 416 de 2009, la Res. 4331 de 2012 y la "
            "Res. 3253 de 2009. Para los soportes de cobro rige hoy el Anexo Técnico 1 "
            "de la Res. 2284 de 2023, sustituido por el Anexo 1 de la Res. 1885 de 2024; "
            "para las causales de glosa, el Anexo Técnico 3 de la Res. 2284 de 2023"
        ),
        "notas": (
            "Definía los formatos, mecanismos de envío, procedimientos y términos entre "
            "prestadores y entidades responsables de pago. NO citarla para servicios "
            "prestados desde el 1 de abril de 2026: la entidad tumba el escrito sin "
            "discutir el fondo. Su Anexo Técnico 5 (soportes) y su Anexo Técnico 6 "
            "(catálogo de glosas) ya no son la fuente aplicable."
        ),
        "verificada": "27-08-2026 fuente oficial (normograma Supersalud, Res. 2335/2023 art. 20)",
        "keywords": ["3047", "anexo técnico 5", "anexo técnico 6", "glosa", "derogada"],
    },
    # 27-08-2026 — CARGADA PORQUE EL MOTOR LA DABA POR INVENTADA.
    # El dictamen GL-135 la citó y el revisor la marcó NORMA_INEXISTENTE en
    # severidad ALTA. Existe: se descargó del normograma oficial de la
    # Supersalud y es conjunta de MinSalud y MinCultura. Y es pertinente —
    # modifica justamente la Res. 1995 de 1999, que es la que el motor usa
    # para la historia clínica. Los textos de abajo son literales de esa
    # descarga.
    # FUENTE VERIFICADA: normograma.supersalud.gov.co, resolucion_minsaludps_0839_2017
    "RESOLUCION 839 DE 2017": {
        "nombre": "Resolución 839 de 2017 (MinSalud y MinCultura)",
        "titulo": "Manejo, custodia y conservación de la historia clínica",
        "ambito": (
            "Modifica la Resolución 1995 de 1999. Fija cuánto tiempo debe "
            "guardarse la historia clínica y qué pasa con ella si la entidad se "
            "liquida."
        ),
        "vigente": True,
        "verificada": (
            "normograma.supersalud.gov.co — resolucion_minsaludps_0839_2017 "
            "(descargado y transcrito el 27-08-2026)"
        ),
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto establecer el manejo, "
                    "custodia, tiempo de retención, conservación y disposición final "
                    "de los expedientes de las historias clínicas, así como "
                    "reglamentar el procedimiento que deben adelantar las entidades "
                    "del SGSSS, para el manejo de estas en caso de liquidación."
                ),
            },
            "3": {
                "titulo": (
                    "Retención y tiempos de conservación documental del expediente "
                    "de la historia clínica"
                ),
                "texto": (
                    "La historia clínica debe retenerse y conservarse por el "
                    "responsable de su custodia, por un periodo mínimo de quince (15) "
                    "años, contados a partir de la fecha de la última atención. Los "
                    "cinco (5) primeros años dicha retención y conservación se hará en "
                    "el archivo de gestión y los diez (10) años siguientes en el "
                    "archivo central."
                ),
                "aplicacion": (
                    "Sirve para responder a la entidad que pide un soporte de una "
                    "atención antigua: si está dentro de los 15 años, el hospital debe "
                    "tenerlo y puede aportarlo; si la entidad exige uno de antes, esa "
                    "exigencia no tiene respaldo normativo."
                ),
            },
        },
        "keywords": [
            "839",
            "historia clínica",
            "custodia",
            "retención",
            "conservación",
            "liquidación",
            "archivo",
        ],
    },
    # ── LA CADENA DEL PBS: CADA AÑO SALE UNA NUEVA (28-08-2026) ──────────
    #
    # El corpus tenía CUATRO resoluciones del listado de servicios financiados
    # con UPC marcadas como vigentes a la vez. Solo puede regir una: el
    # Ministerio la reexpide cada diciembre para el año siguiente. Con eso, el
    # motor podía decirle al auditor que un servicio está cubierto invocando un
    # listado que dejó de aplicar hace años — y a la entidad le basta mostrar la
    # derogatoria para ratificar la glosa.
    #
    # Cadena completa, bajada del normograma de la Supersalud el 28-08-2026,
    # cada eslabón con la nota de vigencia literal de su propia página:
    #
    #   Res. 5269 de 2017 → derogada por el art. 132 de la Res. 5857 de 2018
    #   Res. 5857 de 2018 → (el corpus ya la tenía como no vigente)
    #   Res. 2481 de 2020 → derogada por el art. 116 de la Res. 2292 de 2021
    #   Res. 2292 de 2021 → derogada por el art. 116 de la Res. 2808 de 2022
    #   Res. 2808 de 2022 → derogada por el art. 114 de la Res. 2366 de 2023
    #   Res. 2366 de 2023 → derogada con la expedición de la Res. 2718 de 2024
    #   Res. 2718 de 2024 → derogada por el art. 113 de la Res. 2765 de 2025,
    #                       desde el 1 de enero de 2026 (el normograma todavía
    #                       no lo anotaba; se leyó en el texto de la 2765 el
    #                       05-10-2026)
    #   Res. 2765 de 2025 → la que rige para los servicios de 2026
    #
    # OJO CON LA FECHA DEL SERVICIO: no se borra ninguna. Para un servicio
    # prestado en 2022 el listado aplicable ES el de la Res. 2808 de 2022, y
    # citar el de 2024 sería el error contrario.
    "RESOLUCION 5269 DE 2017": {
        "nombre": "Resolución 5269 de 2017 (MinSalud)",
        "titulo": "Plan de Beneficios en Salud con cargo a la UPC (DEROGADA)",
        "ambito": "Aplicable solo a servicios prestados mientras rigió (año 2018)",
        "vigente": False,
        "derogada_por": (
            "el artículo 132 de la Resolución 5857 de 2018. El listado se reexpide cada "
            "año: la cadena sigue con la Res. 2481 de 2020, la Res. 2292 de 2021, la "
            "Res. 2808 de 2022, la Res. 2366 de 2023, la Res. 2718 de 2024 (servicios de "
            "2025) y la Res. 2765 de 2025 (servicios desde el 1 de enero de 2026)"
        ),
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, nota de vigencia literal)",
        "keywords": ["PBS", "plan beneficios", "UPC", "cobertura", "derogada"],
    },
    "RESOLUCION 1995 DE 1999": {
        "nombre": "Resolución 1995 de 1999 (MinSalud)",
        "titulo": "Historia Clínica",
        "ambito": "Historia clínica como documento médico-legal",
        "vigente": True,
        "articulos": {
            # Estos dos artículos estaban pegados en uno solo (24-08-2026). El
            # texto del Art. 3 traía al final «la historia clínica es un
            # documento privado, obligatorio y sometido a reserva», que no es
            # del Art. 3 sino del literal a) del Art. 1. Los dictámenes copiaban
            # la frase completa entre comillas y se la atribuían al Art. 3, así
            # que media cita quedaba mal atribuida. Lo detectó la segunda
            # auditoría independiente. Ambos textos se transcribieron del PDF
            # oficial del Ministerio de Salud ese mismo día.
            "1": {
                "titulo": "Definiciones",
                "texto": (
                    "La Historia Clínica es un documento privado, obligatorio y sometido a "
                    "reserva, en el cual se registran cronológicamente las condiciones de "
                    "salud del paciente, los actos médicos y los demás procedimientos "
                    "ejecutados por el equipo de salud que interviene en su atención. Dicho "
                    "documento únicamente puede ser conocido por terceros previa autorización "
                    "del paciente o en los casos previstos por la ley."
                ),
                "aplicacion": "Definición legal de la historia clínica y su reserva",
                "keywords": [
                    "historia clínica",
                    "documento privado",
                    "reserva",
                    "definición",
                ],
            },
            "3": {
                "titulo": "Características de la historia clínica",
                "texto": (
                    "Las características básicas son: Integralidad: la historia clínica de un "
                    "usuario debe reunir la información de los aspectos científicos, técnicos "
                    "y administrativos relativos a la atención en salud. Secuencialidad: los "
                    "registros de la prestación de los servicios en salud deben consignarse en "
                    "la secuencia cronológica en que ocurrió la atención. Racionalidad "
                    "científica: es la aplicación de criterios científicos en el "
                    "diligenciamiento y registro de las acciones en salud brindadas a un "
                    "usuario, de modo que evidencie en forma lógica, clara y completa el "
                    "procedimiento que se realizó. Disponibilidad: es la posibilidad de "
                    "utilizar la historia clínica en el momento en que se necesita, con las "
                    "limitaciones que impone la Ley. Oportunidad: es el diligenciamiento de "
                    "los registros de atención de la historia clínica, simultánea o "
                    "inmediatamente después de que ocurre la prestación del servicio."
                ),
                "aplicacion": "Historia clínica = documento médico-legal de plena prueba",
                "keywords": [
                    "historia clínica",
                    "plena prueba",
                    "reserva",
                    "documento médico-legal",
                ],
            },
        },
        # 25-08-2026: arts. 1 y 3 contrastados contra el PDF oficial de
        # MinSalud. Los dos coinciden literalmente. Esta norma estaba bien.
        "verificada": "25-08-2026 arts. 1 y 3 contra el PDF oficial de MinSalud — sin hallazgos",
        "keywords": ["historia clínica", "1995", "documento médico-legal"],
    },
    "RESOLUCION 866 DE 2021": {
        # Corregida el 25-08-2026. El sistema la daba como "los RIPS" y la
        # ofrecia para refutar glosas de soportes. No es eso: reglamenta los
        # datos clinicos para la INTEROPERABILIDAD DE LA HISTORIA CLINICA
        # (desarrolla la Ley 2015 de 2020). Citarla como norma de RIPS ante una
        # EPS es entregarle el argumento de que el prestador no sabe que cita.
        "nombre": "Resolucion 866 de 2021 (MinSalud)",
        "titulo": "Datos clinicos para la interoperabilidad de la historia clinica",
        "ambito": "Historia clinica electronica interoperable — Ley 2015 de 2020",
        "vigente": True,
        "notas": (
            "Define el conjunto de elementos de datos clinicos relevantes que deben "
            "poder intercambiarse entre prestadores. NO es la norma de RIPS: la de RIPS "
            "como soporte de la factura electronica es hoy la Res. 948 de 2026."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": [
            "interoperabilidad",
            "historia clinica electronica",
            "datos clinicos",
            "Ley 2015 de 2020",
        ],
    },
    "CIRCULAR 047 DE 2025": {
        "nombre": "Circular Externa 047 de 2025 (MinSalud)",
        "titulo": (
            "Indexación de Tarifas del Manual de Régimen Tarifario Expresadas en UVB que "
            "regirán a partir de la vigencia 2026"
        ),
        "ambito": "Tarifas SOAT 2026 expresadas en UVB. UVB 2026 = $12.110. Fórmula: Tarifa_UVB × $12.110 → centena más próxima.",
        "vigente": True,
        "notas": (
            "Circular 000047 del 30-12-2025 del Ministerio de Salud (Ministro encargado). "
            "Obligatoria en accidentes de tránsito, desastres naturales, atentados "
            "terroristas y demás eventos catastróficos, y en la atención inicial de "
            "urgencias si no hay acuerdo entre las partes; para los demás contratos es "
            "referencia (Decreto 780 de 2016, art. 2.5.3.6.1). El valor en pesos es la UVB "
            "del año del servicio por la tarifa en UVB, a la centena más próxima. La UVB "
            "de 2026 ($12.110,00) la fijó la Resolución 3488 de 2025 del Ministerio de "
            "Hacienda (Diario Oficial 53.354 del 31-12-2025)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (circular_minsaludps_0047_2025); la UVB de "
            "2026, en el texto de la Res. 3488 de 2025 de MinHacienda (compilación de "
            "Avance Jurídico)"
        ),
        "keywords": ["SOAT", "tarifa 2026", "UVB", "047", "circular externa", "manual tarifario"],
    },
    # 24-11-2026: el título y los artículos 36 a 41, del escaneo firmado que subió
    # Yesid ese día (CORTO_054_2026.pdf, la hoja 71 del acto). El escrito de la
    # Unidad de Quemados cita el art. 38 y el revisor no tenía ningún artículo.
    "RESOLUCION 054 DE 2026": {
        "nombre": "Resolución 054 de enero 30 de 2026 (ESE HUS)",
        "titulo": (
            "Por Medio de la cual se realiza la unificación de las Resoluciones de tarifas "
            "Institucionales de la Empresa Social del Estado Hospital Universitario de "
            "Santander, y se adopta el Manual de Tarifas Institucionales"
        ),
        "ambito": "Tarifas propias expresadas en FACTOR SMDLV. Aplica cuando el contrato dice 'TIPO TARIFA = PROPIAS'",
        "vigente": True,
        "verificada": "24-11-2026, escaneo del acto firmado (arts. 36 a 41)",
        "ultimo_articulo": 41,
        "ultimo_articulo_fuente": (
            "escaneo del acto firmado, hoja 71: «ARTÍCULO CUARENTA Y UNO: La presente "
            "Resolución quedará en firme…» (cargado el 24-11-2026)"
        ),
        "articulos": {
            "36": {
                "titulo": "Derogatoria integral",
                "texto": (
                    "Esta Resolución regula íntegramente las tarifas institucionales "
                    "contempladas en la misma, por consiguiente, quedan derogados todos los "
                    "actos administrativos con los cuales se crearon códigos y tarifas "
                    "institucionales para la E.S.E. Hospital Universitario de Santander, "
                    "quedando compiladas en la presente Resolución con la cual se unificaron "
                    "las tarifas y se establece el Manual de Tarifas Institucional."
                ),
                "aplicacion": "Las resoluciones de tarifas anteriores (159/2018, 450/2024) no se citan",
                "keywords": ["derogatoria integral", "manual de tarifas institucional"],
            },
            "38": {
                "titulo": "Ajuste tarifario",
                "texto": (
                    "AJUSTE TARIFARIO. Las tarifas institucionales serán ajustadas a partir del "
                    "1° de Enero de cada anualidad de acuerdo con el porcentaje de incremento "
                    "del SMLMV (Salario mínimo legal mensual vigente) de conformidad con el "
                    "Acuerdo de Junta Directiva No. 003 de 2018."
                ),
                "aplicacion": "Ajuste anual con el salario mínimo; el Acuerdo 03 de 2018 sigue vigente",
                "keywords": ["ajuste tarifario", "SMLMV", "Acuerdo 003 de 2018"],
            },
            "41": {
                "titulo": "Firmeza",
                "texto": (
                    "La presente Resolución quedará en firme desde el día siguiente a su "
                    "publicación, comunicación o notificación de acuerdo con lo dispuesto en el "
                    "artículo 87 de la Ley 1437 de 2011."
                ),
                "aplicacion": "Vigencia",
                "keywords": ["firmeza", "vigencia"],
            },
        },
        "keywords": [
            "tarifas propias",
            "HUS",
            "054",
            "propia",
            "manual HUS",
            "SMDLV",
            "institucional",
        ],
    },
    "RESOLUCION 124 DE 2026": {
        "nombre": "Resolución 124 de marzo 25 de 2026 (ESE HUS)",
        "titulo": "Nuevas tarifas institucionales HUS + modificaciones Res. 054",
        "ambito": "Laboratorio clínico, quirúrgicos, electrofisiología, patología, gineco-oncológicos. Cada código trae su valor en pesos: el escrito cita la resolución, sin la multiplicación por el SMDLV (P-104)",
        "vigente": True,
        "keywords": [
            "tarifas propias",
            "HUS",
            "124",
            "institucional",
            "SMDLV",
            "laboratorio",
            "quirurgicos",
        ],
    },
    # 24-11-2026: del escaneo firmado que subió Yesid ese día
    # (RESOLUCION_283_DE_2026_0001.pdf, 25 hojas; la 25 trae los arts. 36 a 40). El
    # escrito de la Unidad de Quemados cita el art. 37 y el revisor no la tenía.
    "RESOLUCION 283 DE 2026": {
        "nombre": "Resolución 283 de agosto 6 de 2026 (ESE HUS)",
        "titulo": (
            "Por medio de la cual se crean códigos y tarifas institucionales en la Empresa "
            "Social del Estado Hospital Universitario de Santander"
        ),
        "ambito": "Códigos y tarifas institucionales nuevos del HUS (FACTOR SMDLV)",
        "vigente": True,
        "verificada": "24-11-2026, escaneo del acto firmado (arts. 36 a 40)",
        "ultimo_articulo": 40,
        "ultimo_articulo_fuente": (
            "escaneo del acto firmado, hoja 25: «ARTÍCULO CUADRAGÉSIMO: La presente "
            "Resolución quedará en firme…» (cargado el 24-11-2026)"
        ),
        "articulos": {
            "37": {
                "titulo": "Ajuste tarifario",
                "texto": (
                    "AJUSTE TARIFARIO. Las tarifas institucionales serán ajustadas a partir del "
                    "1° de Enero de cada anualidad de acuerdo con el porcentaje de incremento "
                    "del SMLMV (Salario mínimo legal mensual vigente), de conformidad con el "
                    "Acuerdo de Junta Directiva No. 003 de 2018."
                ),
                "aplicacion": "Ajuste anual con el salario mínimo; el Acuerdo 03 de 2018 sigue vigente",
                "keywords": ["ajuste tarifario", "SMLMV", "Acuerdo 003 de 2018"],
            },
            "40": {
                "titulo": "Firmeza",
                "texto": (
                    "La presente Resolución quedará en firme desde el día siguiente a su "
                    "publicación, de acuerdo con lo dispuesto en el artículo 87 de la Ley 1437 "
                    "de 2011."
                ),
                "aplicacion": "Vigencia",
                "keywords": ["firmeza", "vigencia"],
            },
        },
        "keywords": ["tarifas propias", "HUS", "283", "institucional", "SMDLV", "ajuste tarifario"],
    },
    # CORREGIDA EL 28-08-2026 CONTRA EL TEXTO OFICIAL — ver el comentario largo
    # en normativa.py. El corpus la daba como «procedimiento de conciliación de
    # glosas médicas» y con eso el acta que firman el HUS y la EPS se suscribía
    # invocándola. Encabezado literal del normograma de la Supersalud:
    #
    #   «RESOLUCIÓN 2175 DE 2015 (junio 18) — Por la cual se establece el anexo
    #    técnico para el reporte de las atenciones en salud a menores de 18
    #    años, gestantes y atenciones de parto y se adopta el mecanismo de
    #    transferencia de los archivos.»
    #
    # Se le cambian también las palabras clave: con «conciliación» y «auditoría
    # médica» el buscador del corpus se la ofrecía a la IA justo para el tema
    # en el que no sirve, que es como llegó al acta.
    "RESOLUCION 2175 DE 2015": {
        "nombre": "Resolución 2175 de 2015 (MinSalud)",
        "titulo": (
            "Anexo técnico para el reporte de atenciones a menores de 18 años, gestantes "
            "y partos (Familias en Acción)"
        ),
        "ambito": "Reporte de atenciones — NO regula glosas ni conciliación",
        "vigente": True,
        "notas": (
            "Para el trámite de glosas y su conciliación rige el Anexo Técnico 3 de la "
            "Res. 2284 de 2023 (Manual Único de Devoluciones, Glosas y Respuestas), junto "
            "con el art. 57 de la Ley 1438 de 2011 y el art. 23 del Decreto 4747 de 2007."
        ),
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
        "keywords": ["2175", "menores de 18 años", "gestantes", "parto", "reporte"],
    },
    "RESOLUCION 5159 DE 2015": {
        # DEROGADA (verificado el 25-08-2026 en el PDF oficial del Ministerio).
        # La derogó el artículo 12 de la Resolución 1099 de 2026: «rige a partir
        # de la fecha de su expedición y deroga las Resoluciones 5159 de 2015 y
        # 3595 de 2016». El motor la tenía como vigente en dos sitios y el
        # prompt ordenaba «citar SIEMPRE Res. 5159/2015» al defender PPL, que es
        # uno de los pagadores reales del hospital.
        #
        # NO se borra: para atenciones prestadas antes de junio de 2026 sigue
        # siendo la norma aplicable, y hay que poder citarla bien.
        "nombre": "Resolución 5159 del 30 de noviembre de 2015 (MinSalud)",
        "titulo": "Modelo de atención en salud para la población privada de la libertad",
        "ambito": "PPL — atenciones prestadas antes de junio de 2026",
        "vigente": False,
        "derogada_por": (
            "la derogó el artículo 12 de la Resolución 1099 de 2026, que rige desde su "
            "expedición (junto con la Resolución 3595 de 2016)"
        ),
        "verificada": "25-08-2026 PDF oficial MinSalud",
        "keywords": ["PPL", "reclusos", "INPEC", "5159"],
    },
    "RESOLUCION 1099 DE 2026": {
        # Cargada el 25-08-2026, transcrita del PDF oficial del Ministerio
        # (9 páginas). Es la que rige hoy para la atención en salud de la
        # población privada de la libertad, y el sistema no la tenía.
        "nombre": "Resolución 1099 de 2026 (MinSalud)",
        "titulo": "Modelo de atención en salud para la población privada de la libertad",
        "ambito": "PPL — norma vigente desde junio de 2026",
        "vigente": True,
        "notas": (
            "Adopta el modelo de atención en salud para la población privada de la "
            "libertad bajo custodia, inspección y vigilancia del INPEC. Su artículo 12 "
            "dice que rige desde su expedición y deroga las Resoluciones 5159 de 2015 y "
            "3595 de 2016. OJO CON LA FECHA DE LA ATENCIÓN: para lo prestado antes de "
            "junio de 2026 la norma aplicable sigue siendo la Res. 5159 de 2015. La "
            "Ley 1709 de 2014 es el respaldo legal de fondo en los dos casos."
        ),
        "verificada": "25-08-2026 PDF oficial MinSalud",
        "keywords": ["PPL", "INPEC", "modelo de atención", "1099 de 2026"],
    },
    # Ronda 48: Resolución 2641 de 2025 — Clasificación CUPS y tabla de
    # homologación oficial entre códigos internos de prestadores y la
    # numeración vigente (CUPS 2025).
    "RESOLUCION 2641 DE 2024": {
        # Corregida el 25-08-2026, DOBLE ERROR. El sistema la guardaba como
        # "Resolucion 2641 de 2025 — CUPS version vigente", y ni el ano ni la
        # vigencia eran ciertos:
        #   · No existe una "Resolucion 2641 de 2025". La real es de 2024,
        #     expedida el 23 de diciembre de 2024 (al sector se le dice "CUPS
        #     2025" porque rigio desde el 1 de enero de 2025).
        #   · Y ya no rige: la derogo la Resolucion 2706 de 2025 desde el
        #     1 de enero de 2026.
        #
        # Peor todavia: el motor tenia un limpiador que BORRABA del dictamen la
        # cita "Resolucion 2641 de 2024" por considerarla inventada, y la
        # cambiaba por la frase vaga "la normativa vigente del Ministerio de
        # Salud". O sea que borraba la cita CORRECTA y dejaba una pseudo-norma.
        # Ese limpiador se retiro en el mismo cambio.
        "nombre": "Resolucion 2641 del 23 de diciembre de 2024 (MinSalud)",
        "titulo": "Clasificacion Unica de Procedimientos en Salud (CUPS) — vigencia 2025",
        "ambito": "CUPS aplicable a servicios prestados durante 2025",
        "vigente": False,
        "derogada_por": (
            "la derogo la Resolucion 2706 de 2025 (23 de diciembre de 2025) a partir del "
            "1 de enero de 2026, junto con las Resoluciones 2689 de 2024 y 756 de 2025"
        ),
        "derogada_desde": "2026-01-01",
        "notas": (
            "Reemplazo a la Resolucion 2336 de 2023. OJO CON LA FECHA DEL SERVICIO: para "
            "lo prestado durante 2025 esta es la CUPS aplicable; para 2026 en adelante, "
            "la Res. 2706 de 2025."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["CUPS", "procedimientos en salud", "2641 de 2024", "vigencia 2025"],
    },
    "RESOLUCION 2706 DE 2025": {
        # Agregada el 25-08-2026, transcrita del PDF oficial del Ministerio
        # (395 paginas, firmada el 23 de diciembre de 2025). Es la CUPS que
        # rige hoy y el sistema no la tenia.
        "nombre": "Resolucion 2706 del 23 de diciembre de 2025 (MinSalud)",
        "titulo": "Clasificacion Unica de Procedimientos en Salud (CUPS) vigente",
        "ambito": "CUPS aplicable a los servicios prestados desde el 1 de enero de 2026",
        "vigente": True,
        "notas": (
            "Su Articulo 5 dice: 'La presente resolucion rige a partir del 1 de enero de "
            "2026 y deroga, a partir de esa fecha, las Resoluciones 2641 de 2024, 2689 de "
            "2024 y 756 de 2025'. Es la norma con que se comprueba la descripcion de un "
            "CUPS facturado en 2026."
        ),
        "verificada": "25-08-2026 PDF oficial MinSalud",
        "keywords": ["CUPS", "procedimientos en salud", "2706 de 2025", "vigente"],
    },
    "RESOLUCION 2341 DE 2024": {
        "nombre": "Resolución 2341 de 2024 (MinSalud)",
        "titulo": "Clasificación Única de Procedimientos en Salud (CUPS) versión 2024 (antecedente)",
        "ambito": (
            "Antecesora de la Res. 2641/2025. Vigente hasta la entrada de "
            "CUPS 2025. Los archivos históricos pueden traer referencia a "
            "'CUPS 2341/24'."
        ),
        "vigente": False,
        "keywords": ["CUPS 2024", "2341", "clasificación única"],
    },
    # ─── R52 B: ampliación catálogo ────────────────────────────────────────
    "RESOLUCION 412 DE 2000": {
        "nombre": "Resolución 412 de 2000 (MinSalud)",
        "titulo": "Guías de Atención Integral y normas técnicas obligatorias",
        "ambito": "Pertinencia clínica — actividades, intervenciones y procedimientos POS",
        "vigente": True,
        "keywords": [
            "guías de atención",
            "PAI",
            "promoción y prevención",
            "actividades de detección",
        ],
    },
    "RESOLUCION 5261 DE 1994": {
        "nombre": "Resolución 5261 de 1994 (MAPIPOS)",
        "titulo": "Manual de Actividades, Procedimientos e Intervenciones del POS",
        "ambito": "Histórica — base de tarifas SOAT y referente histórico",
        "vigente": False,
        "notas": "Si bien fue derogada por Res. 5521/2013 y posteriores, sigue siendo referida como histórica para discusión de tarifas SOAT en glosas extemporáneas.",
        "keywords": ["MAPIPOS", "tarifas históricas", "SOAT histórico"],
    },
    "RESOLUCION 5521 DE 2013": {
        "nombre": "Resolución 5521 de 2013 (MinSalud)",
        "titulo": "Plan Obligatorio de Salud (POS) — actualización",
        "ambito": "Cobertura — incluye/excluye procedimientos del POS",
        "vigente": False,
        "notas": "Reemplazada por Res. 5857/2018 y luego Res. 2481/2020 (PBS).",
        "keywords": ["POS", "plan obligatorio", "cobertura POS", "exclusión POS"],
    },
    "RESOLUCION 5857 DE 2018": {
        "nombre": "Resolución 5857 de 2018 (MinSalud)",
        "titulo": "Plan de Beneficios en Salud con cargo a la UPC (PBS)",
        "ambito": "Cobertura — financiación con UPC",
        "vigente": False,
        "notas": "Reemplazada por Res. 2481/2020.",
        "keywords": ["PBS", "UPC", "plan beneficios", "cobertura UPC"],
    },
    # CARGADA EL 28-08-2026 — ES LA QUE HAY QUE CITAR HOY.
    # De nada sirve marcar como derogadas las cuatro anteriores si el motor no
    # tiene ninguna vigente que ofrecer: se quedaría sin poder decir que un
    # servicio está cubierto. Encabezado literal del normograma:
    #
    #   «RESOLUCIÓN 2718 DE 2024 (diciembre 30) — Diario Oficial No. 53.030 de
    #    14 de febrero de 2025 — <Rige a partir del 1 de enero de 2025> — Por
    #    la cual se actualizan los servicios y tecnologías de salud financiados
    #    con recursos de la Unidad de Pago por Capitación (UPC)»
    #
    # LO QUE AQUI NO SE AFIRMA: que sea la del año 2026. El listado se reexpide
    # cada diciembre y el normograma puede ir atrasado; lo único comprobado es
    # que a esta NO le registra derogatoria al 28-08-2026. Antes de fundar un
    # dictamen en ella conviene mirar si salió una nueva. Sin evidencia no se
    # inventa una resolución que no se ha visto.
    #
    # 05-10-2026 — SÍ SALIÓ UNA NUEVA, Y SE VIO. La prueba real de la factura
    # HUS0000549506 mostró que las plantillas del banco fundaban la cobertura
    # en la Res. 2641 de 2024 (la CUPS de 2025) y llevó a buscar el plan de
    # beneficios de 2026: es la Res. 2765 del 30 de diciembre de 2025. Su
    # artículo 113, leído en el texto de la resolución: «El presente acto
    # administrativo rige a partir del 1 de enero de 2026 y deroga la
    # Resolución 2718 de 2024». La presentación oficial del Ministerio de Salud
    # «servicios y tecnologías financiados con la UPC, vigencia 2026» la nombra
    # igual. El normograma de la Supersalud todavía no lo anotaba.
    "RESOLUCION 2718 DE 2024": {
        "nombre": "Resolución 2718 de 2024 (MinSalud)",
        "titulo": "Servicios y tecnologías de salud financiados con recursos de la UPC",
        "ambito": "PBS — aplicable a los servicios prestados durante 2025",
        "vigente": False,
        "derogada_por": (
            "la derogó el artículo 113 de la Resolución 2765 del 30 de diciembre de 2025, "
            "que rige a partir del 1 de enero de 2026"
        ),
        "derogada_desde": "2026-01-01",
        "notas": (
            "Rigió del 1 de enero al 31 de diciembre de 2025: para un servicio de 2025 es "
            "el listado que se cita. Para 2026, la Res. 2765 de 2025."
        ),
        "verificada": (
            "28-08-2026 normograma Supersalud (encabezado literal); derogatoria leída el "
            "05-10-2026 en el artículo 113 de la Res. 2765 de 2025 · 01-12-2026 (Fase 1, "
            "MG-36): arts. 3, 14, 113, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_2718_2024.htm)"
        ),
        "rige_desde_por": "su art. 113: «rige a partir del 1 de enero de 2025»",
        "rige_desde": "2025-01-01",
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_2718_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 113. VIGENCIA Y DEROGATORIA.»"
        ),
        "ultimo_articulo": 113,
        "articulos": {
            "3": {
                "titulo": "Principios generales (numeral 1: integralidad)",
                "texto": (
                    "Sin perjuicio de los principios contenidos en la Constitución Política, la "
                    "Ley 1751 de 2015 y los del Sistema de Seguridad Social Integral - SSSI, para "
                    "la prestación de los servicios y tecnologías de salud financiados con "
                    "recursos de la UPC, se tendrán en cuenta los siguientes principios "
                    "complementarios: 1. Integralidad. Todos los servicios y tecnologías de salud "
                    "financiados con recursos de la UPC para la promoción de la salud, prevención, "
                    "diagnóstico, tratamiento, rehabilitación y paliación de la enfermedad deben "
                    "incluir lo necesario para su realización, de tal forma que se cumpla con la "
                    "finalidad del servicio, según lo prescrito por el profesional tratante. 2. "
                    "Territorialidad. Todos los servicios y tecnologías de salud financiados con "
                    "recursos de la UPC están cubiertos para ser prescritos, suministrados y "
                    "realizados dentro del territorio nacional. 3. Complementariedad. Las acciones "
                    "en salud a que hace referencia el artículo 2 de este acto administrativo, "
                    "deben financiarse de manera articulada con los recursos de presupuestos "
                    "máximos, los del proceso de verificación y control que adopte la ADRES, o con "
                    "los provenientes de programas del Sistema General de Seguridad Social en "
                    "Salud, correspondientes a otras fuentes, así como con las fuentes de "
                    "financiación de sectores distintos al de la salud, según corresponda. 4. "
                    "Transparencia. Los agentes y actores del Sistema General de Seguridad Social "
                    "en Salud que participen en la aplicación, seguimiento y evaluación de los "
                    "servicios y tecnologías de salud financiados con recursos de la UPC, deben "
                    "actuar de manera íntegra y ética, reportando con calidad y oportunidad la "
                    "información correspondiente, de acuerdo con la normatividad vigente y en "
                    "especial, con lo dispuesto en la Ley 1712 de 2014 sobre transparencia y "
                    "derecho al acceso a la información, dando a conocer a los usuarios los "
                    "contenidos de la mencionada financiación, conforme con lo previsto en el "
                    "presente acto administrativo. 5. Competencia. En la prestación de los "
                    "servicios y tecnologías de salud financiados con recursos de la UPC, el "
                    "profesional de la salud tratante es el competente para determinar lo que "
                    "necesita un afiliado al Sistema General de Seguridad Social en Salud, en las "
                    "fases de promoción de la salud, prevención, diagnóstico, tratamiento, "
                    "rehabilitación y paliación de la enfermedad, sustentado en la autonomía "
                    "profesional con autorregulación y soportado en la evidencia científica. 6. "
                    "Corresponsabilidad. El usuario es responsable de seguir las instrucciones y "
                    "recomendaciones del profesional de la salud tratante y demás miembros del "
                    "equipo de salud. La corresponsabilidad implica el autocuidado del usuario, el "
                    "cuidado de la salud de su familia y de la comunidad, así como propender por "
                    "un ambiente sano, el uso racional y adecuado de los recursos de la UPC que "
                    "financian los servicios y tecnologías de salud, todo ello para coadyuvar en "
                    "la obtención de resultados favorables para el mantenimiento y recuperación de "
                    "su salud. De cualquier manera, la inobservancia de las recomendaciones del "
                    "tratamiento prescrito no será condicionante del acceso posterior a los "
                    "servicios y tecnologías de salud financiados con recursos de la UPC. 7. "
                    "Calidad. La provisión de los servicios y tecnologías de salud financiados con "
                    "recursos de la UPC a los afiliados al Sistema General de Seguridad Social en "
                    "Salud se debe realizar cumpliendo los estándares de calidad, de conformidad "
                    "con la normatividad vigente, relativa al Sistema Obligatorio de Garantía de "
                    "Calidad de la Atención de Salud y demás normas relacionadas. 8. "
                    "Universalidad. Los residentes en el territorio colombiano gozarán "
                    "efectivamente del derecho fundamental a la salud en todas las etapas de la "
                    "vida. 9. Eficiencia. El SGSSS debe procurar por la mejor utilización social y "
                    "económica de los recursos, servicios y tecnologías de salud, disponibles para "
                    "garantizar el derecho a la salud de toda la población."
                ),
                "aplicacion": (
                    "La integralidad del plan de beneficios de 2025: lo financiado con la UPC "
                    "incluye todo lo necesario para cumplir la finalidad del servicio. Para "
                    "servicios de 2026 se cita la Res. 2765 de 2025."
                ),
                "keywords": ["integralidad", "UPC", "2025"],
                "pedazo_para_la_ia": (
                    "1. Integralidad. Todos los servicios y tecnologías de salud financiados con "
                    "recursos de la UPC para la promoción de la salud, prevención, diagnóstico, "
                    "tratamiento, rehabilitación y paliación de la enfermedad deben incluir lo "
                    "necesario para su realización, de tal forma que se cumpla con la finalidad "
                    "del servicio, según lo prescrito por el profesional tratante."
                ),
            },
            "14": {
                "titulo": "Servicios y tecnologías de salud",
                "texto": (
                    "Los servicios y tecnologías de salud financiados con recursos de la UPC, "
                    "contenidos en el presente acto administrativo, deberán ser garantizados por "
                    "las EPS o las entidades que hagan sus veces y las entidades adaptadas, con "
                    "cargo a los recursos que reciben para tal fin, en todas las fases de la "
                    "atención, para todas las enfermedades y condiciones clínicas, sin que "
                    "trámites de carácter administrativo se conviertan en barreras para el acceso "
                    "efectivo al derecho a la salud."
                ),
                "aplicacion": (
                    "La EPS garantiza lo financiado con la UPC en todas las fases de la atención, "
                    "sin que los trámites administrativos sean barreras (plan de 2025)."
                ),
                "keywords": ["EPS", "garantizar", "UPC", "barreras"],
            },
            "113": {
                "titulo": "Vigencia y derogatoria",
                "texto": (
                    "El presente acto administrativo rige a partir del 1 de enero de 2025 y deroga "
                    "la Resolución 2366 de 2023."
                ),
                "aplicacion": (
                    "Rigió desde el 1 de enero de 2025 y derogó la Res. 2366 de 2023. La derogó la "
                    "Res. 2765 de 2025 desde el 1 de enero de 2026."
                ),
                "keywords": ["vigencia", "2025", "Resolución 2366"],
            },
        },
        "keywords": ["PBS", "UPC", "2718", "cobertura", "plan de beneficios"],
    },
    "RESOLUCION 2765 DE 2025": {
        "nombre": "Resolución 2765 del 30 de diciembre de 2025 (MinSalud)",
        "titulo": (
            "Por la cual se actualizan integralmente los servicios y tecnologías de salud "
            "financiados con recursos de la Unidad de Pago por Capitación (UPC)"
        ),
        "ambito": "PBS — rige a partir del 1 de enero de 2026",
        "vigente": True,
        "notas": (
            "Artículo 113: «El presente acto administrativo rige a partir del 1 de enero de "
            "2026 y deroga la Resolución 2718 de 2024». Para un servicio de 2025 se cita la "
            "Res. 2718 de 2024. El listado se reexpide cada diciembre: para servicios de "
            "2027 verifique si salió uno nuevo."
        ),
        "verificada": (
            "05-10-2026 texto de la resolución (copia publicada por ConsultorSalud: título, "
            "fecha y art. 113) y presentación oficial del Ministerio de Salud «vigencia 2026». "
            "24-11-2026: los artículos de abajo, del escaneo firmado con sus cuatro anexos "
            "(normograma.com, R_MSPS_2765_2025.pdf, 151 páginas) cotejado con la transcripción "
            "del normograma de la JEP"
        ),
        "rige_desde_por": "su art. 113: «rige a partir del 1 de enero de 2026»",
        "rige_desde": "2026-01-01",
        # 24-11-2026 (G-60, FAMISANAR CO0701 y CO0601): los artículos que cita el escrito
        # de cobertura del motor (`cobertura_pbs`), copiados del escaneo firmado.
        "ultimo_articulo": 113,
        "ultimo_articulo_fuente": (
            "escaneo firmado, página 33 de 151: «Artículo 113. Vigencia y derogatoria. El "
            "presente acto administrativo rige a partir del 1 de enero de 2026 y deroga la "
            "Resolución 2718 de 2024» (cargado el 24-11-2026)"
        ),
        "articulos": {
            "3": {
                "titulo": "Principios generales (numeral 1: integralidad)",
                "texto": (
                    "1. Integralidad. Todos los servicios y tecnologías de salud financiados con "
                    "recursos de la UPC para la promoción de la salud, prevención, diagnóstico, "
                    "tratamiento, rehabilitación y paliación de la enfermedad deben incluir lo "
                    "necesario para su realización, de tal forma que se cumpla con la finalidad "
                    "del servicio, según lo prescrito por el profesional tratante."
                ),
                "aplicacion": "Lo necesario para el servicio va con él (insumos, dispositivos)",
                "keywords": ["integralidad", "UPC", "lo necesario"],
            },
            # 03-12-2026 (tarea 54): copiado del escaneo firmado, página 4 de 151. Lo usa
            # la cobertura de procedimientos y laboratorio (`cobertura_pbs`, anexos 2 y 3).
            "6": {
                "titulo": "Descripción de procedimientos financiados con recursos de la UPC",
                "texto": (
                    "Los procedimientos incluidos en el presente acto administrativo, de "
                    "conformidad con las normas vigentes, se describen en términos de la "
                    "Clasificación Única de Procedimientos en Salud (CUPS) y se consideran "
                    "financiados con recursos de la UPC los contenidos en los Anexos Nos. 2 y 3 "
                    "del presente acto administrativo. Parágrafo 1. Para el Anexo 2 «LISTADO DE "
                    "PROCEDIMIENTOS EN SALUD FINANCIADOS CON RECURSOS DE LA UPC», se consideran "
                    "incluidas en esta financiación, todas las subcategorías que conforman cada "
                    "una de las categorías contenidas en el mismo, salvo aquellas referidas como "
                    "no financiadas en la nota aclaratoria y las que corresponden a un ámbito "
                    "diferente al de salud. Parágrafo 2. El Anexo 3 «LISTADO DE PROCEDIMIENTOS "
                    "DE LABORATORIO CLÍNICO FINANCIADOS CON RECURSOS DE LA UPC» se describe en "
                    "términos de subcategorías de la Clasificación Única de Procedimientos en "
                    "Salud (CUPS)."
                ),
                "aplicacion": (
                    "Un procedimiento del Anexo 2 (con su categoría) o del Anexo 3 está "
                    "financiado con la UPC, salvo las subcategorías de la nota aclaratoria"
                ),
                "keywords": ["procedimientos", "CUPS", "Anexo 2", "Anexo 3", "UPC"],
            },
            "14": {
                "titulo": "Servicios y tecnologías de salud",
                "texto": (
                    "Los servicios y tecnologías de salud financiados con recursos de la UPC, "
                    "contenidos en el presente acto administrativo, deberán ser garantizados por "
                    "las EPS o las entidades que hagan sus veces y las entidades adaptadas, con "
                    "cargo a los recursos que reciben para tal fin, en todas las fases de la "
                    "atención, para todas las enfermedades y condiciones clínicas, sin que "
                    "trámites de carácter administrativo se conviertan en barreras para el acceso "
                    "efectivo al derecho a la salud."
                ),
                "aplicacion": "La EPS garantiza lo financiado con la UPC",
                "keywords": ["EPS", "garantizar", "UPC", "barreras"],
            },
            "33": {
                "titulo": "Medicamentos",
                "texto": (
                    "Los servicios y tecnologías de salud financiados con recursos de la UPC "
                    "incluyen los medicamentos de acuerdo con las siguientes condiciones: "
                    "principio activo, concentración, forma farmacéutica y uso específico, en "
                    "los casos en que se encuentren descritos en el Anexo 1 «Listado de "
                    "medicamentos financiados con recursos de la Unidad de Pago por "
                    "Capitación», que hace parte integral de este acto administrativo. Para la "
                    "financiación deben coincidir todas estas condiciones, según como se "
                    "encuentren descritas en el listado. Los medicamentos contenidos en el Anexo "
                    "1 «Listado de Medicamentos financiados con recursos de la UPC», al igual "
                    "que otros que también se consideren financiados con dichos recursos de la "
                    "UPC, atendiendo a lo dispuesto en el artículo 109 de la presente "
                    "resolución, deben ser garantizados de manera efectiva y oportuna por las "
                    "EPS o las entidades que hagan sus veces y las entidades adaptadas. […] "
                    "Parágrafo 2. En los casos en que la descripción del medicamento del Anexo 1 "
                    "«Listado de Medicamentos financiados con recursos de la UPC», que hace parte "
                    "integral del presente acto administrativo, contenga una sal o un éster "
                    "determinados, la financiación con recursos de la UPC es específica para "
                    "dicha composición y no para otras sales o ésteres del medicamento que "
                    "existan en el mercado."
                ),
                "aplicacion": "Medicamentos del Anexo 1: la EPS los garantiza; la sal descrita manda",
                "keywords": ["medicamentos", "Anexo 1", "UPC", "sal", "éster"],
            },
            "40": {
                "titulo": "Administración de medicamentos",
                "texto": (
                    "Para el acceso efectivo a los medicamentos financiados con recursos de la "
                    "UPC, está incluida toda forma de administración de los mismos, conforme con "
                    "la prescripción del profesional de la salud tratante. Parágrafo. Los "
                    "servicios y tecnologías de salud financiados con recursos de la UPC "
                    "incluyen todo equipo o dispositivo médico para toda forma de "
                    "administración, como infusión, parenteral o enteral, controlada o regulada, "
                    "entre otras, de medicamentos financiados con recursos de la UPC, tales "
                    "como, las bombas de insulina, jeringas pre llenadas, cartuchos o plumas "
                    "precargadas, de acuerdo con la prescripción médica, ejemplos que no son "
                    "taxativos, sino enunciativos."
                ),
                "aplicacion": "Jeringas, equipos de infusión y demás dispositivos de administración",
                "keywords": ["administración", "infusión", "jeringa", "dispositivo"],
            },
            "50": {
                "titulo": "Subgrupos de referencia",
                "texto": (
                    "Cuando en el articulado o en el listado de medicamentos definidos como "
                    "servicios y tecnologías de salud financiados con recursos de la UPC, se "
                    "define un subgrupo de referencia, se deben considerar financiados con "
                    "recursos de la UPC, todos los medicamentos que contengan los principios "
                    "activos pertenecientes a dicho subgrupo, según la clasificación "
                    "internacional ATC, en las concentraciones, formas farmacéuticas y usos que "
                    "se definen para ellos en el Anexo 1 «Listado de medicamentos financiados "
                    "con recursos de la UPC», del presente acto administrativo."
                ),
                "aplicacion": "Sección A2 del Anexo 1: todo el subgrupo ATC",
                "keywords": ["subgrupo", "ATC", "Anexo 1"],
            },
            "53": {
                "titulo": "Dispositivos médicos",
                "texto": (
                    "En desarrollo del principio de integralidad establecido en el numeral 1 del "
                    "artículo 3 del presente acto administrativo, las EPS y entidades adaptadas "
                    "deben garantizar todos los dispositivos médicos, esto es, insumos, "
                    "suministros y materiales, incluyendo el material de sutura, osteosíntesis y "
                    "de curación, sin excepción, necesarios e insustituibles para la prestación "
                    "de los servicios y tecnologías de salud financiados con recursos de la UPC, "
                    "en el campo de la atención de urgencias, atención ambulatoria o atención "
                    "con internación, salvo que exista excepción expresa para ellas en este acto "
                    "administrativo."
                ),
                "aplicacion": "Insumos y dispositivos: cubiertos sin listado, salvo excepción expresa",
                "keywords": ["dispositivos médicos", "insumos", "osteosíntesis", "integralidad"],
            },
            "113": {
                "titulo": "Vigencia y derogatoria",
                "texto": (
                    "El presente acto administrativo rige a partir del 1 de enero de 2026 y "
                    "deroga la Resolución 2718 de 2024."
                ),
                "aplicacion": "Rige para los servicios desde el 1-1-2026",
                "keywords": ["vigencia", "derogatoria", "2718"],
            },
        },
        "keywords": ["PBS", "UPC", "2765", "cobertura", "plan de beneficios", "2026"],
    },
    "RESOLUCION 2481 DE 2020": {
        "nombre": "Resolución 2481 de 2020 (MinSalud)",
        "titulo": "Servicios y tecnologías financiados con UPC (DEROGADA)",
        "ambito": "Aplicable solo a servicios prestados en 2021, mientras rigió",
        "vigente": False,
        "derogada_por": (
            "el artículo 116 de la Resolución 2292 de 2021, que a su vez fue derogada. "
            "Para servicios prestados durante 2025 rige la Res. 2718 de 2024, y desde el "
            "1 de enero de 2026 la Res. 2765 de 2025"
        ),
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, nota de vigencia literal)",
        "keywords": ["PBS", "UPC", "Res. 2481", "listado financiado", "derogada"],
    },
    "RESOLUCION 4505 DE 2012": {
        "nombre": "Resolución 4505 de 2012 (MinSalud)",
        "titulo": "Reporte de información a Programas de Atención a Eventos de Interés en Salud Pública",
        "ambito": "PAI, gestación, salud bucal, RCV — reportes obligatorios",
        "vigente": True,
        "keywords": ["PVE", "eventos salud pública", "reporte", "gestación", "PAI"],
    },
    "RESOLUCION 256 DE 2016": {
        "nombre": "Resolución 256 de 2016 (MinSalud)",
        "titulo": "Sistema de Información para la Calidad — indicadores",
        "ambito": "SOGCS — reporte obligatorio de indicadores trazadores",
        "vigente": True,
        "keywords": ["calidad", "indicadores trazadores", "SOGCS", "monitoría"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "RESOLUCION 3100 DE 2019": {
        "nombre": "Resolución 3100 de 2019 (MinSalud)",
        "titulo": "Procedimientos y condiciones de inscripción de prestadores y habilitación de servicios",
        "ambito": "Habilitación de servicios — base para auditoría de pertinencia",
        "vigente": True,
        # 25-08-2026: dos dictámenes del lote la citaron como «Resolución 3100
        # de 2020». El número es correcto, el año no. Con el año cambiado la
        # entidad no la encuentra y trata la cita como inventada.
        "notas": (
            "OJO CON EL AÑO: es de 2019 (25 de noviembre), no de 2020. "
            "Sirve para acreditar que el servicio facturado estaba habilitado."
        ),
        "keywords": ["habilitación", "REPS", "registro especial prestadores", "estándares"],
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, encabezado literal)",
    },
    "RESOLUCION 202 DE 2021": {
        "nombre": "Resolución 202 de 2021 (MinSalud)",
        "titulo": "Lineamientos del RIPS (Registro Individual de Prestación de Servicios de Salud)",
        "ambito": "RIPS — estructura obligatoria de archivos planos",
        "vigente": True,
        "keywords": ["RIPS", "Res. 202", "registros prestación servicios", "archivos planos"],
    },
    "RESOLUCION 1441 DE 2013": {
        "nombre": "Resolución 1441 de 2013 (MinSalud)",
        "titulo": "Definición de procedimientos y condiciones para inscripción y habilitación",
        "ambito": "Habilitación — antecesora de Res. 3100/2019",
        "vigente": False,
        "keywords": ["habilitación 2013", "Res. 1441"],
    },
    "RESOLUCION 1604 DE 2013": {
        "nombre": "Resolución 1604 de 2013 (MinSalud)",
        "titulo": "Procedimiento de glosas para servicios de salud",
        "ambito": "Glosas — antecesora del Manual Único 2284/2023",
        "vigente": False,
        "notas": "Reemplazada por Res. 2284/2023. Aún se cita en glosas extemporáneas con eventos pre-julio 2023.",
        "keywords": ["Res. 1604", "glosas históricas", "manual glosas 2013"],
    },
    "RESOLUCION 4331 DE 2012": {
        # DEROGADA — corregido el 28-08-2026, misma causa que la Res. 3047 de
        # 2008: el corpus la daba por vigente, así que el revisor de citas
        # aprobaba un dictamen fundado en una norma que ya no rige.
        #
        # La deroga el mismo artículo 20 de la Resolución 2335 de 2023 (en su
        # texto modificado por el art. 2 de la Res. 1886 de 2024), que se
        # transcribió literal en la ficha de la Res. 3047 de 2008: «...deroga
        # la Resolución número 3047 de 2008 y sus modificatorias, la
        # Resolución número 416 de 2009 y la Resolución número 4331 de 2012,
        # así como la Resolución número 3253 de 2009; a partir del 1 de abril
        # de 2026».
        #
        # OJO CON EL TÍTULO: esta ficha dice «urgencias a no afiliados», pero
        # el grafo normativo del propio motor (normativa_grafo.py) la tiene
        # como modificatoria de la Res. 3047 de 2008. No se toca el título
        # porque no se ha contrastado con el texto oficial — lo único que aquí
        # se afirma es la derogatoria, que sí está verificada.
        "nombre": "Resolución 4331 de 2012 (MinSalud)",
        "titulo": "Pago de servicios prestados por urgencias a no afiliados",
        "ambito": "Aplicable solo a servicios prestados antes del 1 de abril de 2026",
        "vigente": False,
        "derogada_desde": "2026-04-01",
        "derogada_por": (
            "Resolución 2335 de 2023, artículo 20 (modificado por el artículo 2 de la "
            "Resolución 1886 de 2024), que la deroga expresamente A PARTIR DEL 1 DE "
            "ABRIL DE 2026 junto con la Res. 3047 de 2008, la Res. 416 de 2009 y la "
            "Res. 3253 de 2009"
        ),
        "verificada": "27-08-2026 fuente oficial (normograma Supersalud, Res. 2335/2023 art. 20)",
        "keywords": ["urgencias", "no afiliados", "ADRES", "FOSYGA", "derogada"],
    },
    "RESOLUCION 416 DE 2009": {
        # CARGADA EL 28-08-2026 SOLO POR LA DEROGATORIA.
        #
        # El prompt del motor la nombra por su nombre («La Res. 3047/2008 y la
        # 416/2009 quedaron DEROGADAS»), así que la IA puede escribirla. Sin
        # ficha, el revisor la marcaba «NORMA_SIN_VERIFICAR» y la red de la
        # fecha no tenía con qué completarla.
        #
        # De esta resolución NO se ha contrastado el articulado, así que aquí
        # no se afirma qué dice: se registra únicamente lo que sí está
        # verificado contra el texto oficial —que quedó derogada a partir del
        # 1 de abril de 2026 por el art. 20 de la Res. 2335 de 2023, en su
        # texto modificado por el art. 2 de la Res. 1886 de 2024—. Sin
        # evidencia no se inventa contenido.
        "nombre": "Resolución 416 de 2009 (MinSalud)",
        "titulo": "Modifica la Resolución 3047 de 2008 (DEROGADA)",
        "ambito": "Aplicable solo a servicios prestados antes del 1 de abril de 2026",
        "vigente": False,
        "derogada_desde": "2026-04-01",
        "derogada_por": (
            "Resolución 2335 de 2023, artículo 20 (modificado por el artículo 2 de la "
            "Resolución 1886 de 2024), que la deroga expresamente A PARTIR DEL 1 DE "
            "ABRIL DE 2026 junto con la Res. 3047 de 2008, la Res. 4331 de 2012 y la "
            "Res. 3253 de 2009. Para los soportes de cobro rige hoy el Anexo Técnico 1 "
            "de la Res. 2284 de 2023, sustituido por el Anexo 1 de la Res. 1885 de 2024"
        ),
        "notas": (
            "Del contenido de esta resolución no hay transcripción verificada en el "
            "corpus: solo consta la derogatoria. NO citarla para servicios prestados "
            "desde el 1 de abril de 2026."
        ),
        "verificada": "27-08-2026 fuente oficial (normograma Supersalud, Res. 2335/2023 art. 20)",
        "keywords": ["416", "3047", "glosa", "derogada"],
    },
    # 28-08-2026: estaba bien marcada como no vigente, pero SIN el campo que
    # dice quién la derogó. Ese campo no es decorativo: el revisor de citas lo
    # lee para redactar el aviso y para callarse cuando el dictamen ya nombra a
    # la sucesora. Vacío, el aviso salía sin decir por cuál hay que cambiarla,
    # que es justo lo que el gestor necesita saber.
    # 09-12-2026 (P-189, G-73): la cita la plantilla CO-G08 del banco, y el mapa de
    # defensa decía «no está en el catálogo: hay que comprobar si rige». No rige.
    "RESOLUCION 1043 DE 2006": {
        "nombre": "Resolución 1043 de 2006 (Ministerio de la Protección Social)",
        "titulo": (
            "Condiciones que deben cumplir los prestadores de servicios de salud para "
            "habilitar sus servicios e implementar el componente de auditoría para el "
            "mejoramiento de la calidad de la atención"
        ),
        "ambito": "Habilitación de servicios de salud (derogada desde 2013)",
        "vigente": False,
        "derogada_por": (
            "el artículo 19 de la Resolución 1441 de 2013 (Diario Oficial 48.787 del "
            "11-05-2013), que a su vez derogó el artículo 21 de la Resolución 2003 de 2014; "
            "hoy rige la Resolución 3100 de 2019"
        ),
        "derogada_desde": "2013-05-11",
        "verificada": (
            "09-12-2026 fuente oficial (normograma Supersalud, nota de vigencia literal de "
            "las Res. 1043 de 2006 y 1441 de 2013)"
        ),
        "keywords": ["Res. 1043", "habilitación 2006", "derogada"],
    },
    "RESOLUCION 2003 DE 2014": {
        "nombre": "Resolución 2003 de 2014 (MinSalud)",
        "titulo": "Procedimientos y condiciones de inscripción de prestadores y habilitación",
        "ambito": "Aplicable solo a hechos anteriores a la Res. 3100 de 2019",
        "vigente": False,
        "derogada_por": (
            "el artículo 27 de la Resolución 3100 de 2019, que adoptó el Manual de "
            "Inscripción de Prestadores y Habilitación de Servicios de Salud"
        ),
        "notas": "Antecesora de la Res. 3100 de 2019.",
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, nota de vigencia literal)",
        "keywords": ["Res. 2003", "habilitación 2014", "manual inscripción", "derogada"],
    },
    "RESOLUCION 1604 DE 2024": {
        # Corregida el 25-08-2026. El sistema la daba como "modificaciones al
        # RIPS y a la factura electronica". No tiene NADA que ver: es un acto
        # del Ministerio del INTERIOR que le reconoce personeria juridica a una
        # iglesia. Ni siquiera es del sector salud. Se conserva con su
        # contenido real para que, si alguien la cita, el sistema sepa que es.
        #
        # La norma de RIPS que probablemente se queria referenciar es la
        # Resolucion 1884 de 2024 (plazos de RIPS), hoy derogada por la
        # Res. 948 de 2026 junto con la 2275 de 2023 y la 558 de 2024.
        "nombre": "Resolucion 1604 de 2024 (Ministerio del Interior)",
        "titulo": "Personeria juridica especial a una entidad religiosa",
        "ambito": "Asuntos religiosos — ajena por completo a las cuentas medicas",
        "vigente": True,
        "notas": (
            "NO USAR EN NINGUNA RESPUESTA DE GLOSA: no es una norma de salud. Si lo que "
            "se busca es la reglamentacion de RIPS y factura electronica, hoy rige la "
            "Res. 948 de 2026."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["personeria juridica", "entidad religiosa", "Ministerio del Interior"],
    },
    "RESOLUCION 754 DE 2024": {
        "nombre": "Resolución 754 de 2024 (MinSalud)",
        "titulo": "Periodicidad y reportes de PVE",
        "ambito": "Programas de Vigilancia Epidemiológica — periodicidad",
        "vigente": True,
        "keywords": ["PVE", "vigilancia epidemiológica", "periodicidad reporte"],
    },
    "RESOLUCION 042 DE 2020": {
        "nombre": "Resolución 000042 de 2020 (DIAN)",
        "titulo": "Sistema de facturación electrónica de venta",
        "ambito": "Factura Electrónica de Venta (FEV), CUFE, requisitos técnicos DIAN",
        # Verificada el 25-08-2026 contra fuente oficial.
        "vigente": False,
        "derogada_por": (
            "la derogo expresamente la Resolucion DIAN 000165 del 1 de noviembre de 2023, cuyo "
            "articulo 70 dice que rige desde su publicacion y deroga la Res. 000042 de 2020"
        ),
        "keywords": [
            "factura electrónica",
            "FEV",
            "CUFE",
            "facturación electrónica",
            "DIAN",
            "Res. 042/2020",
            "Resolución 042 2020",
        ],
        "texto": (
            "La Resolución 000042 de 2020 expedida por la DIAN establece los "
            "requisitos del sistema de facturación electrónica de venta en Colombia, "
            "incluyendo la generación del CUFE (Código Único de Facturación "
            "Electrónica), los formatos XML, los plazos de transmisión y los "
            "requisitos formales de la Factura Electrónica de Venta (FEV)."
        ),
    },
    # Ronda 15 (Bug P v2): resoluciones reales que aparecieron en producción
    # marcadas como inexistentes.
    "RESOLUCION 1652 DE 2021": {
        "nombre": "Resolución 1652 de 2021 (MinSalud)",
        "titulo": "Programa de Atención Integral en Hemofilia y otras coagulopatías congénitas (PAB)",
        "ambito": "Hemofilia — auto-administración domiciliaria, profilaxis",
        "vigente": True,
        "notas": "Reconoce la auto-administración domiciliaria del Factor VIII/IX/VIIa como modalidad estándar en pacientes con hemofilia severa, evitando el riesgo de hemartrosis por desplazamiento. La EPS NO puede exigir asistencia institucional cada 48h.",
        "keywords": ["Resolución 1652", "hemofilia", "PAB", "Factor VIII", "auto-administración"],
        # 25-08-2026: no se pudo confirmar si sigue vigente (las
        # fuentes oficiales no respondieron). Verificar antes de citarla.
        "vigencia_sin_confirmar": True,
    },
    "RESOLUCION 2292 DE 2021": {
        "nombre": "Resolución 2292 de 2021 (MinSalud)",
        "titulo": "Servicios y tecnologías financiados con UPC (DEROGADA)",
        "ambito": "Aplicable solo a servicios prestados en 2022, mientras rigió",
        "vigente": False,
        "derogada_por": (
            "el artículo 116 de la Resolución 2808 de 2022. Para servicios prestados "
            "durante 2025 rige la Res. 2718 de 2024, y desde el 1 de enero de 2026 la "
            "Res. 2765 de 2025"
        ),
        "verificada": "28-08-2026 fuente oficial (normograma Supersalud, nota de vigencia literal)",
        "notas": "Reemplazó parcialmente la Res. 5267/2017. Incluye tecnologías de alto costo (Factor VIII recombinante, Emicizumab para profilaxis en hemofilia con inhibidores) con financiación UPC.",
        "keywords": ["Resolución 2292", "PBS", "UPC", "hemofilia", "Emicizumab"],
    },
    "RESOLUCION 2335 DE 2023": {
        # Corregida el 25-08-2026. El sistema la daba como "reglamentacion de
        # la atencion integral del cancer infantil (Ley 1388/2010)", y un
        # dictamen la cito ademas "en materia de RIPS": ninguna de las dos.
        # Lo que trata resulto MAS util para cartera de lo que decia el rotulo.
        "nombre": "Resolucion 2335 del 29 de diciembre de 2023 (MinSalud)",
        "titulo": "Ejecucion, seguimiento y ajuste de los acuerdos de voluntades",
        "ambito": "Relacion contractual entre prestadores y entidades responsables de pago",
        "vigente": True,
        "notas": (
            "21 articulos y 2 anexos tecnicos. Fija los procedimientos y aspectos "
            "tecnicos para ejecutar, hacer seguimiento y ajustar los acuerdos de "
            "voluntades entre la IPS y la entidad pagadora. Sirve para discutir la "
            "ejecucion del contrato, no para cancer infantil ni para RIPS."
        ),
        # 27-08-2026: se carga el articulo 20 con su texto literal. Es el que
        # deroga la Resolucion 3047 de 2008, y el corpus no lo tenia — por eso
        # el revisor de citas aprobaba dictamenes fundados en una norma muerta.
        # Descargado del normograma de la Superintendencia Nacional de Salud
        # (resolucion_minsaludps_2335_2023.htm).
        "articulos": {
            "6": {
                "titulo": "Proceso administrativo para las atenciones que no requieren autorización",
                "texto": (
                    "En los casos en los que no se requiera autorización, de conformidad con lo "
                    "dispuesto en el artículo 2.5.3.4.7.4 del Decreto número 780 de 2016, para el "
                    "control administrativo y la gestión de riesgo en salud, se deberá cumplir "
                    "como mínimo, con los siguientes aspectos técnicos: 6.1. Por parte del "
                    "prestador de servicios de salud: 6.1.1. Teniendo en cuenta el diagnóstico, la "
                    "fase de atención o evolución clínica de la persona, se deberá reportar la "
                    "información sobre la presunción o confirmación diagnóstica de la atención en "
                    "salud según aplique, haciendo uso de las fichas de notificación del Sistema "
                    "de Vigilancia en Salud Pública (Sivigila), informe de atención de urgencias, "
                    "o aquellos que las partes hayan pactado cuando se trate de otros eventos, con "
                    "el fin de garantizar la gestión del riesgo en salud, el seguimiento "
                    "administrativo y la representación del afiliado ante el prestador de "
                    "servicios de salud. 6.1.2. Información periódica a la entidad responsable de "
                    "pago respecto del proceso de atención y del resultado de esta, de acuerdo con "
                    "el tipo de diagnóstico, la fase de atención o la evolución clínica de la "
                    "persona. Las partes establecerán los instrumentos, contenidos y periodicidad "
                    "con que debe hacerse. 6.2. Por parte del proveedor de tecnologías en salud: "
                    "Información periódica a la entidad responsable de pago del suministro de la "
                    "tecnología prescrita por el prestador. 6.3. Por parte de la entidad "
                    "responsable de pago: 6.3.1. Articulación y definición del prestador de "
                    "servicios de salud que hace parte de la red integral e integrada de salud y "
                    "del proveedor de tecnologías en salud, para la atención integral de la "
                    "condición de salud de la persona, determinando la continuidad en el prestador "
                    "que está realizando la atención sin autorización o la remisión a otro "
                    "prestador según las condiciones de salud de la persona. 6.3.2. Gestión "
                    "administrativa y evaluación de la calidad de la atención brindada al paciente "
                    "con base en la información recibida por el prestador, señalada en el numeral "
                    "6.1.2 del presente artículo. 6.3.3. Consolidación de la información, que "
                    "permita el monitoreo a las atenciones sin autorización, relacionada con el "
                    "proveedor de tecnologías en salud, prestador de servicios de salud o la red "
                    "integral e integrada de salud a cargo de los servicios y tecnologías en salud "
                    "que la persona demande."
                ),
                "aplicacion": (
                    "Lo que hacen prestador, proveedor y entidad cuando la atención no requiere "
                    "autorización (art. 2.5.3.4.7.4 del Decreto 780): reportes e información "
                    "periódica, no un permiso previo."
                ),
                "keywords": ["sin autorización", "informe", "gestión del riesgo"],
            },
            "7": {
                "titulo": "Gestión del informe de atención de urgencias",
                "texto": (
                    "El envío del informe de atención de urgencias establecido en el artículo "
                    "2.5.3.2.6 del Decreto número 780 de 2016 se efectuará mediante el "
                    "diligenciamiento de los campos de datos definidos en el Anexo Técnico número "
                    "1 que hace parte integral de la presente resolución. Así mismo, el informe de "
                    "atención de urgencias deberá ser enviado a través de los medios de "
                    "transferencia de información y canales de información transaccionales de que "
                    "tratan los artículos 16 y 17 de la presente resolución. Cuando el prestador "
                    "no pueda identificar a la persona que requiere la atención en salud, deberá "
                    "enviar a la Secretaría de Salud departamental, distrital o municipal de su "
                    "jurisdicción, según aplique, o a la entidad que haga sus veces, el informe de "
                    "atención de urgencias en los términos descritos en el inciso anterior, y una "
                    "vez sea identificada la persona y la entidad responsable de pago, el "
                    "prestador de servicios de salud deberá allegar el soporte de envío del "
                    "informe de atención de urgencias. De determinarse que la persona no se "
                    "encuentra afiliada, el prestador de servicios de salud deberá adelantar el "
                    "proceso de afiliación de oficio, de que trata el artículo 2.1.5.1.4 del "
                    "Decreto número 780 de 2016."
                ),
                "aplicacion": (
                    "El informe de atención de urgencias se envía con los campos del Anexo Técnico "
                    "1; si la persona no está identificada, va a la secretaría de salud, y si no "
                    "está afiliada se hace la afiliación de oficio."
                ),
                "keywords": [
                    "informe de atención de urgencias",
                    "Anexo Técnico 1",
                    "afiliación de oficio",
                ],
            },
            "8": {
                "titulo": (
                    "Gestión de la autorización para servicios posteriores a la atención de "
                    "urgencias sin egreso hospitalario"
                ),
                "texto": (
                    "Una vez el profesional tratante determine que ha finalizado la urgencia, si "
                    "se requiere la autorización para servicios posteriores sin el egreso "
                    "hospitalario, el prestador de servicios de salud realizará el siguiente "
                    "procedimiento, sin que pueda trasladarse al paciente o acudiente: 8.1. El "
                    "prestador de servicios de salud realizará la solicitud de la autorización "
                    "mediante el uso de los campos definidos en el Anexo Técnico número 1 de la "
                    "presente resolución, según corresponda, máximo dentro de las cuatro (4) horas "
                    "siguientes a la finalización de la atención de urgencias. 8.2. La entidad "
                    "responsable de pago deberá dar respuesta mediante el uso de los campos "
                    "definidos en el Anexo Técnico número 1 de la presente resolución, dentro de "
                    "las dos (2) horas siguientes al recibo de la solicitud. En caso de que ésta "
                    "considere que el servicio pudiera prestarse por parte de otro prestador, "
                    "realizará las acciones correspondientes al proceso de referencia y "
                    "contrarreferencia, de que tratan los artículos 11 y 12 de la presente "
                    "resolución, de modo que el traslado efectivo se produzca dentro de las doce "
                    "(12) horas posteriores a su solicitud, siempre que no se ponga en riesgo la "
                    "vida e integridad de la persona, según concepto del profesional tratante. "
                    "8.3. Cuando la entidad responsable de pago requiera información clínica "
                    "adicional a la contenida en el Anexo Técnico número 1 de esta resolución, "
                    "para dar respuesta a la solicitud de autorización, deberá solicitarla al "
                    "prestador de servicios de salud dentro de las dos (2) horas siguientes a la "
                    "recepción de la solicitud de autorización, disponiendo de las dos (2) horas "
                    "siguientes para dar respuesta. Recibida la información adicional, la entidad "
                    "responsable de pago deberá dar respuesta dentro de la siguiente hora. El "
                    "silencio por parte del prestador de servicios de salud no exime a la entidad "
                    "responsable de pago de la obligación frente a la gestión en salud de la "
                    "persona, por lo que deberá adelantar la gestión oportuna del proceso de "
                    "referencia de modo que se garantice la calidad y oportunidad en la atención "
                    "de su afiliado. 8.4. Si la entidad responsable de pago no emite respuesta en "
                    "los términos establecidos en el presente artículo, el prestador de servicios "
                    "de salud continuará la atención conforme con lo solicitado y facturará "
                    "anexando la evidencia del envío de la solicitud de la autorización a esa "
                    "entidad, la cual no podrá formular glosa a la factura con el argumento de "
                    "tratarse de un servicio no autorizado o que el prestador de servicios de "
                    "salud no pertenece a su red integral e integrada de salud. PARÁGRAFO. De no "
                    "identificarse a la persona, el prestador de servicios de salud deberá enviar "
                    "a la Secretaría de Salud del orden departamental, distrital o municipal de su "
                    "jurisdicción, según aplique, la solicitud de autorización posterior a la "
                    "atención de urgencias; una vez sea identificada, deberá allegar copia a la "
                    "entidad responsable de pago correspondiente."
                ),
                "aplicacion": (
                    "Terminada la urgencia, el prestador pide la autorización en máximo 4 horas y "
                    "la entidad responde en 2. Si la entidad no responde a tiempo, el prestador "
                    "sigue la atención y factura con la prueba de la solicitud, y la entidad no "
                    "puede glosar por «servicio no autorizado» ni por estar fuera de su red "
                    "(numeral 8.4)."
                ),
                "keywords": [
                    "autorización",
                    "posterior a urgencias",
                    "cuatro horas",
                    "dos horas",
                    "no podrá formular glosa",
                ],
                "familias": ["AU"],
                "pedazo_para_la_ia": (
                    "8.4. Si la entidad responsable de pago no emite respuesta en los términos "
                    "establecidos en el presente artículo, el prestador de servicios de salud "
                    "continuará la atención conforme con lo solicitado y facturará anexando la "
                    "evidencia del envío de la solicitud de la autorización a esa entidad, la cual "
                    "no podrá formular glosa a la factura con el argumento de tratarse de un "
                    "servicio no autorizado o que el prestador de servicios de salud no pertenece "
                    "a su red integral e integrada de salud."
                ),
            },
            "9": {
                "titulo": (
                    "Gestión de la autorización para servicios en atención electiva o programable "
                    "ambulatorio u hospitalario"
                ),
                "texto": (
                    "La solicitud de autorización para los servicios electivos, es decir aquellos "
                    "servicios en salud que se pueden prestar de manera programada, prioritarios o "
                    "no prioritarios, según criterio del profesional tratante, será realizada por "
                    "el prestador de servicios de salud mediante el uso de los campos definidos en "
                    "el Anexo Técnico número 1 de la presente resolución, sin que este trámite "
                    "pueda ser trasladado al paciente o acudiente. De conformidad con el artículo "
                    "2.5.3.4.7.3 del Decreto número 780 de 2016, las entidades responsables de "
                    "pago deberán priorizar la autorización integral para servicios en la atención "
                    "electiva o programable ambulatorio u hospitalario que garanticen la "
                    "integralidad y continuidad del proceso de atención, dependiendo de la "
                    "condición de salud a criterio del profesional tratante, o si se trata de una "
                    "población de especial protección, teniendo en cuenta el siguiente "
                    "procedimiento: 9.1. Procedimiento para la gestión de la autorización de "
                    "servicios y tecnologías en salud electivas en atención prioritaria y en caso "
                    "de poblaciones de especial protección La autorización de los servicios y "
                    "tecnologías en salud que se presten o provean a las poblaciones especiales "
                    "señaladas en el artículo 105 del Decreto Ley 2106 de 2019 y, cuando a juicio "
                    "del profesional tratante, se requiera atención prioritaria según la condición "
                    "de salud que origina la solicitud, en la que si bien no pone en riesgo la "
                    "vida ni las funciones vitales de la persona en el futuro inmediato, si genera "
                    "un incremento potencial en el nivel de compromiso funcional, anatómico o "
                    "riesgo de complicaciones o secuelas si no cuenta con una atención oportuna, "
                    "se sujetará al siguiente procedimiento: 9.1.1. El prestador de servicios de "
                    "salud deberá remitir la solicitud de autorización a la entidad responsable de "
                    "pago, utilizando los campos definidos en el Anexo Técnico número 1 de la "
                    "presente resolución. 9.1.2. Recibida la solicitud de autorización, la entidad "
                    "responsable de pago tendrá un plazo máximo de dos (2) días calendario para "
                    "autorizar los servicios de salud o las tecnologías en salud, garantizando la "
                    "disponibilidad y oportunidad. Dentro del mismo término, la entidad "
                    "responsable de pago deberá comunicarle a la persona la fecha y hora, el "
                    "prestador de servicios de salud o proveedor de tecnologías en salud "
                    "autorizado y al prestador de servicios de salud solicitante, la gestión de la "
                    "autorización. 9.1.3. Si la entidad responsable de pago no responde al "
                    "prestador de servicios de salud en los términos establecidos en el numeral "
                    "9.1.2. del presente artículo y si el prestador cuenta con el servicio "
                    "requerido habilitado, prestará la atención y facturará anexando la evidencia "
                    "del envío de la solicitud a la entidad responsable de pago, sin que esta "
                    "pueda formular glosa a la factura con el argumento de tratarse de un servicio "
                    "no autorizado o que no pertenece a su red integral e integrada de salud. De "
                    "no contar con el servicio requerido habilitado o la capacidad disponible para "
                    "responder a la atención, el prestador realizará las acciones del proceso "
                    "referencia y contrarreferencia, en los términos señalados en los artículos 11 "
                    "y 12 de la presente resolución. 9.2. Procedimiento para la gestión de la "
                    "autorización en los servicios y tecnologías en salud electivas en atención no "
                    "prioritaria: 9.2.1. Prescritos los servicios y tecnologías en salud, el "
                    "prestador de servicios de salud deberá remitir la solicitud de autorización a "
                    "la entidad responsable de pago diligenciando los campos definidos en el Anexo "
                    "Técnico número 1 de la presente resolución. 9.2.2. Recibida la solicitud de "
                    "autorización, la entidad responsable de pago dispondrá de un plazo máximo de "
                    "cinco (5) días calendario para definir el prestador de servicios de salud o "
                    "proveedor de tecnologías en salud, garantizando la disponibilidad y "
                    "oportunidad. Dentro del mismo término, comunicará a la persona el prestador "
                    "de servicios de salud o proveedor de tecnologías en salud autorizado, la "
                    "fecha y hora en que se hará la prestación o provisión del servicio o "
                    "tecnologías en salud, y si la entidad responsable de pago no responde al "
                    "prestador de servicios de salud en los términos establecidos en este numeral "
                    "del presente artículo y el prestador tiene el servicio requerido habilitado, "
                    "prestará la atención y facturará anexando la evidencia del envío de la "
                    "solicitud de la autorización a la entidad responsable de pago sin que esta "
                    "pueda glosar la factura con el argumento de tratarse de un servicio no "
                    "autorizado o que no pertenece a la red integral e integrada de salud de la "
                    "entidad responsable de pago. De no contar el prestador con el servicio "
                    "requerido habilitado o la capacidad disponible para responder a la atención, "
                    "realizará las acciones correspondientes el proceso referencia y "
                    "contrarreferencia, señalados en los artículos 11 y 12 de la presente "
                    "resolución. PARÁGRAFO 1o. La persona que no esté de acuerdo con el prestador "
                    "de servicios de salud o proveedor de tecnologías en salud asignado, en "
                    "ejercicio de su derecho a la libre elección podrá solicitar el cambio dentro "
                    "de las opciones disponibles de la red integral e integrada de salud de la "
                    "entidad responsable de pago, quién deberá dar respuesta en los términos "
                    "establecidos en el presente artículo, sobre la gestión de la autorización "
                    "para servicios en la atención electiva o programable, ambulatorio u "
                    "hospitalario. PARÁGRAFO 2o. Solo podrán anularse autorizaciones de servicios "
                    "y tecnologías en salud que no hayan sido prestados o provistos. En este caso, "
                    "la entidad responsable de pago deberá autorizar de manera inmediata la "
                    "prestación o provisión del servicio o tecnología en otro prestador de "
                    "servicios de salud o proveedor de tecnologías en salud de su red integral e "
                    "integrada. PARÁGRAFO 3o. En ningún caso se podrá trasladar a la persona o a "
                    "su acudiente, ningún trámite, incluido el de cotizaciones de precios de "
                    "servicios o tecnologías en salud o documento que haga sus veces, para obtener "
                    "la autorización de servicios por parte de la entidad responsable de pago."
                ),
                "aplicacion": (
                    "La autorización de lo electivo la pide el prestador, nunca el paciente. La "
                    "entidad tiene 2 días calendario si es prioritario o población especial, y 5 "
                    "si no lo es. Si no responde y el prestador tiene el servicio habilitado, "
                    "presta, factura con la prueba de la solicitud y la entidad no puede glosar "
                    "por «servicio no autorizado» (numerales 9.1.3 y 9.2.2)."
                ),
                "keywords": [
                    "autorización",
                    "electiva",
                    "dos días",
                    "cinco días",
                    "no podrá glosar",
                ],
                "familias": ["AU"],
                "pedazo_para_la_ia": (
                    "9.2.2. Recibida la solicitud de autorización, la entidad responsable de pago "
                    "dispondrá de un plazo máximo de cinco (5) días calendario para definir el "
                    "prestador de servicios de salud o proveedor de tecnologías en salud (…) si la "
                    "entidad responsable de pago no responde al prestador de servicios de salud en "
                    "los términos establecidos en este numeral del presente artículo y el "
                    "prestador tiene el servicio requerido habilitado, prestará la atención y "
                    "facturará anexando la evidencia del envío de la solicitud de la autorización "
                    "a la entidad responsable de pago sin que esta pueda glosar la factura con el "
                    "argumento de tratarse de un servicio no autorizado (…)"
                ),
            },
            "10": {
                "titulo": "Vigencia de las autorizaciones y fórmulas médicas",
                "texto": (
                    "Las autorizaciones y fórmulas médicas, tendrán las siguientes vigencias: "
                    "10.1. Servicios y tecnologías en salud posteriores a la atención de urgencia "
                    "sin egreso hospitalario: 10.1.1. Para las autorizaciones específicas, que "
                    "corresponden a un servicio o tecnología individual, estas tendrán una "
                    "vigencia de cuarenta y ocho (48) horas contadas desde la recepción de la "
                    "autorización por parte del prestador de servicios de salud o del vencimiento "
                    "del término para la respuesta por parte de la entidad responsable de pago "
                    "establecido en el artículo 8 de la presente resolución, tiempo durante el "
                    "cual, el prestador deberá garantizar las atenciones pertinentes, incluso si "
                    "hay lugar al traslado hospitalario. Esta vigencia podrá ser prorrogable por "
                    "un tiempo equivalente ante situaciones operativas que le imposibilitaron al "
                    "prestador de servicios de salud su realización durante la vigencia inicial, "
                    "sin que se constituya en práctica reiterativa injustificada por parte del "
                    "prestador de servicios de salud. 10.1.2. Para las autorizaciones integrales, "
                    "que, corresponden a un conjunto de servicios y tecnologías en salud según la "
                    "condición o condiciones en salud de la persona, la vigencia será aquella que "
                    "determine la entidad responsable de pago al momento de expedirlas. 10.2. "
                    "Servicios y tecnologías en servicios de salud electivos: la vigencia de la "
                    "autorización para servicios y tecnologías en servicios de salud electivos "
                    "será como mínimo de sesenta (60) días calendario contados a partir de la "
                    "fecha de su expedición, salvo para los siguientes casos: 10.2.1. El oxígeno "
                    "domiciliario y los dispositivos relacionados con la atención para personas "
                    "con condiciones crónicas se expedirá por una única vez y mantendrá su "
                    "vigencia hasta tanto el profesional tratante disponga que no se requiere. "
                    "10.2.2. Para personas con condiciones de salud crónicas con manejo "
                    "farmacológico, las entidades responsables de pago garantizarán la continuidad "
                    "en el suministro de los medicamentos, mediante la prescripción por periodos "
                    "no menores a noventa (90) días calendario con entregas no inferiores a un (1) "
                    "mes. La entidad responsable de pago deberá garantizar la gestión de las "
                    "condiciones de salud de su población en estos casos, para lo cual debe "
                    "implementar procesos de seguimiento y monitoreo, con el fin de identificar la "
                    "adherencia y la pertinencia de continuar con el oxígeno domiciliario y "
                    "dispositivos relacionados o la necesidad de valoración médica para el ajuste "
                    "en la prescripción de medicamentos y tecnologías en salud, sin entenderse "
                    "este proceso como una nueva autorización. PARÁGRAFO. En los acuerdos de "
                    "voluntades, las partes podrán establecer vigencias superiores a un mes para "
                    "la entrega de medicamentos en personas con determinadas condiciones de salud "
                    "y dificultades de accesibilidad geográfica, con el fin de optimizar trámites "
                    "administrativos."
                ),
                "aplicacion": (
                    "Cuánto dura una autorización: 48 horas la específica posterior a urgencias "
                    "(prorrogable), y mínimo 60 días calendario la de lo electivo. Sirve contra la "
                    "glosa por «autorización vencida»."
                ),
                "keywords": [
                    "vigencia de la autorización",
                    "48 horas",
                    "60 días",
                    "autorización vencida",
                ],
            },
            "19": {
                "titulo": "Transitoriedad",
                "texto": (
                    "Las entidades responsables de pago, los prestadores de servicios de salud y "
                    "los proveedores de tecnologías en salud, deberán implementar las "
                    "disposiciones establecidas en la presente resolución, de acuerdo con el "
                    "siguiente cronograma y clasificación de las entidades, así: Tipo de entidad "
                    "Fecha de inicio Grupo 1: Prestadores de Servicios de Salud con servicios de "
                    "alta complejidad habilitados y activos en REPS al 2 de septiembre de 2024 "
                    "según el listado dispuesto por el Ministerio en el micrositio de FEV-RIPS en "
                    "el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y las Entidades Responsables de Pago 1o de febrero de 2025 Grupo 2: "
                    "Prestadores de Servicios de Salud con servicios de mediana complejidad "
                    "habilitados y activos en REPS al 2 de septiembre de 2024 según el listado "
                    "dispuesto por el Ministerio en el micrositio de FEV-RIPS en el siguiente "
                    "enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "1° de abril de 2025 Grupo 3: Prestadores de Servicios de Salud con servicios "
                    "de baja complejidad, profesionales independientes no obligados a FEV en salud "
                    "y entidades con objeto social diferente habilitados y activos en REPS al 2 de "
                    "septiembre de 2024 según el listado dispuesto por el Ministerio en el "
                    "micrositio de FEV-RIPS en el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y los Proveedores de Tecnologías en Salud en el marco del Decreto número 441 "
                    "de 2022 incorporado en el Decreto número 780 de 2016 1o de junio de 2025"
                ),
                "aplicacion": (
                    "Texto vigente, el de la Res. 1886 de 2024: la Res. 2335 rige para el grupo 1 "
                    "(alta complejidad, como el HUS) y las entidades responsables de pago desde el "
                    "1 de febrero de 2025."
                ),
                "keywords": ["transitoriedad", "grupo 1", "1 de febrero de 2025"],
            },
            "20": {
                "titulo": "Derogatorias",
                "texto": (
                    "El presente acto administrativo deroga la Resolución número 3047 de 2008 y "
                    "sus modificatorias, la Resolución número 416 de 2009 y la Resolución número "
                    "4331 de 2012, así como la Resolución número 3253 de 2009; a partir del 1 de "
                    "abril de 2026."
                ),
                "aplicacion": (
                    "Texto vigente tras la modificacion del articulo 2 de la Resolucion 1886 de "
                    "2024. Es la prueba de que la Res. 3047 de 2008 ya no rige para servicios "
                    "prestados desde el 1 de abril de 2026. Para los anteriores a esa fecha la "
                    "3047 SI era aplicable."
                ),
                "keywords": ["derogatorias", "Resolución 3047", "1 de abril de 2026"],
            },
            "21": {
                "titulo": "Vigencia",
                "texto": "La presente resolución rige a partir de su expedición.",
                "aplicacion": (
                    "Rige desde su expedición (29-12-2023); desde cuándo se aplica lo dice el art. "
                    "19."
                ),
                "keywords": ["vigencia"],
            },
        },
        "verificada": (
            "25-08-2026 PDF oficial MinSalud (objeto de la resolución) · 27-08-2026 "
            "normograma Supersalud (artículo 20, derogatorias) · 01-12-2026 (Fase 1, "
            "MG-36): arts. 6, 7, 8, 9, 10, 19, 20, 21, texto literal del normograma de la "
            "Supersalud (resolucion_minsaludps_2335_2023.htm)"
        ),
        "rige_desde_por": (
            "su art. 19 (texto de la Res. 1886 de 2024): grupo 1, prestadores de alta "
            "complejidad y entidades responsables de pago, en el que está el HUS"
        ),
        "rige_desde": "2025-02-01",
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_2335_2023.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 21. VIGENCIA.»"
        ),
        "ultimo_articulo": 21,
        "keywords": [
            "acuerdos de voluntades",
            "ejecucion del contrato",
            "seguimiento",
            "prestador y pagador",
        ],
    },
    "RESOLUCION 2358 DE 1998": {
        "nombre": "Resolución 2358 de 1998 (MinSalud)",
        "titulo": "Lineamientos de atención en crisis psiquiátrica e internación involuntaria",
        "ambito": "Salud mental — crisis psiquiátrica, contención mecánica",
        "vigente": True,
        "notas": "Establece protocolo de intervención en crisis psiquiátricas vitales: la contención mecánica intermitente está permitida como ÚLTIMO RECURSO en pacientes con riesgo inminente para sí mismos. Salvar la vida prima sobre la restricción temporal de movilidad.",
        "keywords": [
            "Resolución 2358",
            "crisis psiquiátrica",
            "contención mecánica",
            "salud mental",
        ],
    },
    "RESOLUCION 4886 DE 2018": {
        "nombre": "Resolución 4886 de 2018 (MinSalud)",
        "titulo": "Política Nacional de Salud Mental — internación involuntaria y junta médica",
        "ambito": "Salud mental — internación involuntaria, criterios de prolongación",
        "vigente": True,
        "articulos": {},
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": ["Resolución 4886", "salud mental", "internación involuntaria", "junta médica"],
    },
    # ── Ronda 16 (26-jun-2026 — Bug P v3): normas pre-existentes que la EPS
    #     SURA/NUEVA EPS/COMPENSAR invocaron y que el verifier marcaba como
    #     "NORMA_INEXISTENTE". Las agregamos para que el quality gate las
    #     reconozca como reales y el dictamen pueda usarlas en su defensa.
    "RESOLUCION 13437 DE 1991": {
        "nombre": "Resolución 13437 de 01-11-1991 (MinSalud)",
        "titulo": "Decálogo de Derechos del Paciente — primera carta nacional",
        "ambito": "Derechos del usuario en la atención en salud (preconstitucional, ratificada por Ley Estatutaria 1751/2015)",
        "vigente": True,
        "ratio": "Establece el decálogo de derechos del paciente: trato digno, respeto a creencias, información comprensible, segunda opinión, confidencialidad, autonomía, atención completa, identificación del personal, libre elección, y formulación de quejas. Norma fundacional citada como soporte en glosas que invocan calidad de la atención.",
        "aplica_a": "Glosas que cuestionan calidad o trato — defensa por aplicación del decálogo institucional",
        "keywords": [
            "Resolución 13437/1991",
            "decálogo paciente",
            "derechos del usuario",
            "trato digno",
            "confidencialidad",
        ],
    },
    "RESOLUCION 2338 DE 2013": {
        "nombre": "Resolución 2338 de 11-07-2013 (MinSalud)",
        "titulo": "Lineamientos para la gestión de tecnologías biomédicas e insumos",
        "ambito": "Adquisición, mantenimiento y gestión de equipo biomédico — IPS prestadoras",
        "vigente": True,
        "ratio": "Define los lineamientos para la gestión integral de tecnología biomédica (selección, adquisición, instalación, mantenimiento, baja). Norma técnica de obligatorio cumplimiento para IPS y soporte en glosas de calidad por uso de dispositivos: el HUS acredita procesos institucionales conforme a esta resolución, no admite cuestionamientos al equipo biomédico aprobado por gerencia técnica.",
        "aplica_a": "Glosas que cuestionan dispositivos biomédicos, mantenimiento de equipos o calibración",
        "keywords": [
            "Resolución 2338/2013",
            "tecnología biomédica",
            "gestión de insumos",
            "mantenimiento equipos",
            "calidad",
        ],
    },
    "RESOLUCION 220 DE 2024": {
        "nombre": "Resolución 220 del 15 de febrero de 2024 (MinSalud)",
        "titulo": (
            "Por medio de la cual se establecen los términos y condiciones para el reporte "
            "de información por parte de departamentos y distritos sobre la facturación "
            "que los prestadores de servicios de salud, públicos, privados y mixtos "
            "radican por concepto de la atención de urgencias de la población migrante no "
            "afiliada"
        ),
        "ambito": (
            "Reporte de departamentos y distritos sobre la facturación de urgencias de "
            "migrantes no afiliados"
        ),
        "vigente": True,
        "notas": (
            "Diario Oficial 52.670 del 15-02-2024. Arts. 3, 4 y 5 modificados por la Res. "
            "1058 de 2024. Es una obligación de reporte de las entidades territoriales, no "
            "una regla de pago de la factura. Ficha sin artículos: los que se vayan a "
            "citar en un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0220_2024): "
            "encabezado, Diario Oficial y notas de vigencia"
        ),
        "keywords": ["migrantes", "urgencias", "población migrante no afiliada", "reporte"],
    },
    "RESOLUCION 627 DE 2024": {
        "nombre": "Resolución 627 del 15 de abril de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se modifica la Resolución número 2284 de 2023 respecto de su "
            "transitoriedad"
        ),
        "ambito": (
            "Transitoriedad de la Res. 2284 de 2023 (manual de devoluciones, glosas y respuestas)"
        ),
        "vigente": True,
        "notas": (
            "Diario Oficial 52.730 del 17-04-2024. Su art. 1 cambió el art. 12 de la Res. "
            "2284 de 2023; ese artículo lo volvió a cambiar el art. 1 de la Res. 1885 de "
            "2024, que es el texto que rige. Ficha sin artículos: los que se vayan a citar "
            "en un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0627_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 2, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0627_2024.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0627_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 2o. VIGENCIA.»"
        ),
        "ultimo_articulo": 2,
        "articulos": {
            "1": {
                "titulo": "Modifica el artículo 12 (transitoriedad) de la Resolución 2284 de 2023",
                "texto": (
                    "Modifíquese el artículo 12 de la Resolución número 2284 de 2023, el cual "
                    "quedará así: “Artículo 12. Transitoriedad. Las entidades responsables de "
                    "pago, los prestadores de servicios de salud y los proveedores de tecnologías "
                    "en salud deberán implementar las disposiciones de la presente resolución para "
                    "los servicios y tecnologías en salud prestados y facturados a partir del 1 de "
                    "octubre de 2024. Para los servicios y tecnologías en salud prestados hasta el "
                    "30 de septiembre de 2024, estas entidades dispondrán hasta el 31 de marzo de "
                    "2025 para radicar las cuentas y, hasta el 30 de junio de 2025 para adelantar "
                    "los procesos de auditoría conforme con lo dispuesto en la Resolución número "
                    "3047 de 2008, sus modificatorias y la Resolución número 3253 de 2009”."
                ),
                "aplicacion": (
                    "OJO: es un texto que ya no rige. La Res. 1885 de 2024 volvió a cambiar ese "
                    "art. 12 (por grupos, desde el 1 de febrero de 2025). Sirve solo para saber "
                    "qué decía la norma entre abril y septiembre de 2024."
                ),
                "keywords": ["transitoriedad", "1 de octubre de 2024", "Resolución 3047"],
            },
            "2": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su publicación y modifica "
                    "el artículo 12 de la Resolución número 2284 de 2023."
                ),
                "aplicacion": "Rige desde su publicación y modifica el art. 12 de la Res. 2284 de 2023.",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["transitoriedad", "2284", "manual único", "627"],
    },
    "RESOLUCION 636 DE 2024": {
        "nombre": "Resolución 636 del 15 de abril de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se modifica la Resolución número 2335 de 2023 en cuanto a su "
            "transitoriedad"
        ),
        "ambito": "Transitoriedad de la Res. 2335 de 2023 (acuerdos de voluntades)",
        "vigente": True,
        "notas": (
            "Diario Oficial 52.730 del 17-04-2024. Cambió los arts. 19 (desde el "
            "1-10-2024) y 20 (deroga la Res. 3047 de 2008 y la 3253 de 2009 desde el "
            "1-07-2025) de la Res. 2335 de 2023; esos dos artículos los volvió a cambiar "
            "la Res. 1886 de 2024. Ficha sin artículos: los que se vayan a citar en un "
            "escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0636_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 2, 3, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0636_2024.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0636_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 3o. VIGENCIA.»"
        ),
        "ultimo_articulo": 3,
        "articulos": {
            "1": {
                "titulo": "Modifica el artículo 19 (transitoriedad) de la Resolución 2335 de 2023",
                "texto": (
                    "Modifíquese el artículo 19 de la Resolución número 2335 de 2023, el cual "
                    "quedará así: “Artículo 19. Transitoriedad. A partir del 1 de octubre de 2024, "
                    "las entidades responsables de pago, los prestadores de servicios de salud y "
                    "los proveedores de tecnologías en salud deberán implementar las disposiciones "
                    "establecidas en la presente resolución”."
                ),
                "aplicacion": (
                    "OJO: ya no rige. La Res. 1886 de 2024 volvió a cambiar ese art. 19 (por "
                    "grupos, desde el 1 de febrero de 2025)."
                ),
                "keywords": ["transitoriedad", "acuerdos de voluntades"],
            },
            "2": {
                "titulo": "Modifica el artículo 20 (derogatorias) de la Resolución 2335 de 2023",
                "texto": (
                    "Modifíquese el artículo 20 de la Resolución número 2335 de 2023, el cual "
                    "quedará así: “Artículo 20. Derogatorias. El presente acto administrativo "
                    "deroga la Resolución número 3047 de 2008, sus modificatorias y la Resolución "
                    "número 3253 de 2009, a partir del 1 de julio de 2025”."
                ),
                "aplicacion": (
                    "OJO: ya no rige. La Res. 1886 de 2024 movió la derogatoria de la Res. 3047 de "
                    "2008 al 1 de abril de 2026."
                ),
                "keywords": ["derogatorias", "Resolución 3047"],
            },
            "3": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su publicación y modifica "
                    "los artículos 19 y 20 de la Resolución número 2335 de 2023."
                ),
                "aplicacion": (
                    "Rige desde su publicación y modifica los arts. 19 y 20 de la Res. 2335 de "
                    "2023."
                ),
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["acuerdos de voluntades", "transitoriedad", "2335", "636"],
    },
    "RESOLUCION 1884 DE 2024": {
        "nombre": "Resolución 1884 del 30 de septiembre de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se modifica la Resolución número 2275 de 2023 y se dictan otras "
            "disposiciones"
        ),
        "ambito": "RIPS como soporte de la FEV: transición y Anexo Técnico 2 de la Res. 2275 de 2023",
        "vigente": False,
        "derogada_desde": "2026-05-14",
        "derogada_por": (
            "la derogó el artículo 23 de la Resolución 948 del 14 de mayo de 2026, que "
            "rige desde su expedición"
        ),
        "notas": (
            "Diario Oficial 52.896 del 01-10-2024. Cambió el art. 21 (transición) y el "
            "Anexo Técnico 2 de la Res. 2275 de 2023. Para servicios anteriores al "
            "14-05-2026 puede ser la aplicable. Ficha sin artículos: los que se vayan a "
            "citar en un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1884_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 2, 3, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1884_2024.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1884_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 3o. VIGENCIA.»"
        ),
        "ultimo_articulo": 3,
        "articulos": {
            "2": {
                "titulo": "Modifica el Anexo Técnico 2 de la Resolución 2275 de 2023",
                "texto": (
                    "Modificar el anexo técnico 2 de la Resolución número 2275 de 2023 el cual "
                    "quedará como se anexa en el presente acto administrativo."
                ),
                "aplicacion": (
                    "Cambió los campos adicionales del sector salud en la factura electrónica. La "
                    "derogó la Res. 948 de 2026 desde el 14 de mayo de 2026: sirve para facturas "
                    "de su época."
                ),
                "keywords": ["Anexo Técnico 2", "factura electrónica", "Resolución 2275"],
            },
            "3": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su expedición y modifica "
                    "el artículo 21 y el Anexo Técnico 2 de la Resolución número 2275 de 2023."
                ),
                "aplicacion": (
                    "Rigió desde su expedición y modificó el art. 21 y el Anexo Técnico 2 de la "
                    "Res. 2275 de 2023."
                ),
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["RIPS", "FEV", "2275", "1884", "derogada"],
    },
    "RESOLUCION 1886 DE 2024": {
        "nombre": "Resolución 1886 del 30 de septiembre de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se modifica la Resolución número 2335 de 2023 modificada por la "
            "Resolución número 636 de 2024 y, se dictan otras disposiciones"
        ),
        "ambito": (
            "Acuerdos de voluntades: cronograma por grupos y Anexo Técnico 1 de la Res. "
            "2335 de 2023"
        ),
        "vigente": True,
        "notas": (
            "Diario Oficial 52.896 del 01-10-2024. Cambió los arts. 19 (grupo 1 desde el "
            "1-02-2025, grupo 2 desde el 1-04-2025, grupo 3 desde el 1-06-2025) y 20 "
            "(derogatorias) y el Anexo Técnico 1 de la Res. 2335 de 2023. Rige desde su "
            "expedición. Ficha sin artículos: los que se vayan a citar en un escrito se "
            "cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1886_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 2, 3, 4, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1886_2024.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1886_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 4o. VIGENCIA.»"
        ),
        "ultimo_articulo": 4,
        "articulos": {
            "1": {
                "titulo": "Modifica el artículo 19 (transitoriedad) de la Resolución 2335 de 2023",
                "texto": (
                    "Modifíquese el artículo 19 de la Resolución número 2335 de 2023 modificado "
                    "por el artículo 1o de la Resolución número 636 de 2024, el cual quedará así: "
                    "“Artículo 19. Transitoriedad. Las entidades responsables de pago, los "
                    "prestadores de servicios de salud y los proveedores de tecnologías en salud, "
                    "deberán implementar las disposiciones establecidas en la presente resolución, "
                    "de acuerdo con el siguiente cronograma y clasificación de las entidades, así: "
                    "Tipo de entidad Fecha de inicio Grupo 1: Prestadores de Servicios de Salud "
                    "con servicios de alta complejidad habilitados y activos en REPS al 2 de "
                    "septiembre de 2024 según el listado dispuesto por el Ministerio en el "
                    "micrositio de FEV-RIPS en el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y las Entidades Responsables de Pago 1o de febrero de 2025 Grupo 2: "
                    "Prestadores de Servicios de Salud con servicios de mediana complejidad "
                    "habilitados y activos en REPS al 2 de septiembre de 2024 según el listado "
                    "dispuesto por el Ministerio en el micrositio de FEV-RIPS en el siguiente "
                    "enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "1° de abril de 2025 Grupo 3: Prestadores de Servicios de Salud con servicios "
                    "de baja complejidad, profesionales independientes no obligados a FEV en salud "
                    "y entidades con objeto social diferente habilitados y activos en REPS al 2 de "
                    "septiembre de 2024 según el listado dispuesto por el Ministerio en el "
                    "micrositio de FEV-RIPS en el siguiente enlace "
                    "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/listado-pss-reps-2024.zip "
                    "y los Proveedores de Tecnologías en Salud en el marco del Decreto número 441 "
                    "de 2022 incorporado en el Decreto número 780 de 2016 1o de junio de 2025"
                ),
                "aplicacion": (
                    "Es el texto vigente del art. 19: la Res. 2335 rige por grupos; para el grupo "
                    "1 (alta complejidad, como el HUS) y las entidades responsables de pago, desde "
                    "el 1 de febrero de 2025."
                ),
                "keywords": ["transitoriedad", "grupo 1", "1 de febrero de 2025"],
            },
            "2": {
                "titulo": "Modifica el artículo 20 (derogatorias) de la Resolución 2335 de 2023",
                "texto": (
                    "Modifíquese el artículo 20 de la Resolución número 2335 de 2023 modificado "
                    "por el artículo 2o de la Resolución número 636 de 2024, el cual quedará así: "
                    "“Artículo 20. Derogatorias. El presente acto administrativo deroga la "
                    "Resolución número 3047 de 2008 y sus modificatorias, la Resolución número 416 "
                    "de 2009 y la Resolución número 4331 de 2012, así como la Resolución número "
                    "3253 de 2009; a partir del 1 de abril de 2026”."
                ),
                "aplicacion": (
                    "Es el texto vigente del art. 20: las Res. 3047 de 2008, 416 de 2009, 4331 de "
                    "2012 y 3253 de 2009 quedan derogadas desde el 1 de abril de 2026."
                ),
                "keywords": ["derogatorias", "Resolución 3047", "1 de abril de 2026"],
            },
            "3": {
                "titulo": "Modifica el Anexo Técnico 1 de la Resolución 2335 de 2023",
                "texto": (
                    "Modifíquese el Anexo Técnico número 1o de la Resolución número 2335 de 2023, "
                    "el cual quedará conforme al Anexo Técnico número 1o que hace parte integral "
                    "de la presente resolución."
                ),
                "aplicacion": (
                    "Cambia los campos de datos de contacto, autorizaciones, referencia y "
                    "contrarreferencia."
                ),
                "keywords": ["Anexo Técnico 1", "autorizaciones"],
            },
            "4": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución rige a partir de su expedición y modifica los "
                    "artículos 19 y 20 y el Anexo Técnico número 1 de la Resolución número 2335 de "
                    "2023."
                ),
                "aplicacion": "Rige desde su expedición (30-09-2024).",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["acuerdos de voluntades", "2335", "cronograma", "1886"],
    },
    "RESOLUCION 227 DE 2024": {
        "nombre": "Resolución 227 del 19 de febrero de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se adopta la metodología para definir el presupuesto máximo a "
            "asignar a las Entidades Promotoras de Salud (EPS) de los Regímenes "
            "Contributivo y Subsidiado y demás Entidades Adaptadas para la vigencia 2023"
        ),
        "ambito": "Metodología del presupuesto máximo de la vigencia 2023",
        "vigente": True,
        "notas": (
            "Diario Oficial 52.674 del 19-02-2024. Es la del presupuesto máximo de 2023: "
            "no la de 2025 ni la de 2026 (para esas, la Res. 67 de 2025). Ficha sin "
            "artículos: los que se vayan a citar en un escrito se cargan, literales, en la "
            "Fase 1 del plan de normativa (docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0227_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 2, 3, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0227_2024.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0227_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 3o. VIGENCIA.»"
        ),
        "ultimo_articulo": 3,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto adoptar la metodología para la "
                    "definición del presupuesto máximo a asignar a las Entidades Promotoras de "
                    "Salud (EPS) de los regímenes contributivo y subsidiado y demás Entidades "
                    "Adaptadas para la vigencia 2023, contenida en el anexo técnico que hace parte "
                    "integral de la presente resolución."
                ),
                "aplicacion": (
                    "La metodología del presupuesto máximo de la vigencia 2023 para las EPS y "
                    "entidades adaptadas."
                ),
                "keywords": ["presupuesto máximo", "vigencia 2023", "metodología"],
            },
            "2": {
                "titulo": "Ámbito de aplicación",
                "texto": (
                    "Las disposiciones contenidas en la presente resolución aplican a las "
                    "Entidades Promotoras de Salud (EPS) de los regímenes contributivo y "
                    "subsidiado, las demás Entidades Adaptadas y a la Administradora de los "
                    "Recursos del Sistema General de Seguridad Social en Salud (ADRES)."
                ),
                "aplicacion": (
                    "Aplica a las EPS de ambos regímenes, a las entidades adaptadas y a la ADRES."
                ),
                "keywords": ["ámbito", "ADRES"],
            },
            "3": {
                "titulo": "Vigencia",
                "texto": "La presente resolución rige a partir de su publicación.",
                "aplicacion": "Rige desde su publicación.",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["presupuesto máximo", "2023", "no UPC", "227"],
    },
    "RESOLUCION 740 DE 2024": {
        "nombre": "Resolución 740 del 30 de abril de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se actualiza el procedimiento de acceso, reporte de prescripción, "
            "suministro, verificación, control, pago y análisis de la información de "
            "tecnologías en salud y servicios complementarios no financiadas con recursos "
            "de la UPC y se dictan otras disposiciones"
        ),
        "ambito": "Lo no financiado con UPC (MIPRES): acceso, prescripción, suministro y pago",
        "vigente": False,
        "derogada_desde": "2026-11-06",
        "derogada_por": (
            "la derogó el artículo 60 de la Resolución 1816 de 2026 al terminar su "
            "transición de tres meses; el normograma de la Supersalud anota «derogada a "
            "partir del 6 de noviembre de 2026»"
        ),
        "notas": (
            "Diario Oficial 52.744 del 02-05-2024. La modificó la Res. 2622 de 2024. Para "
            "lo prescrito o suministrado antes del 6-11-2026 puede ser la aplicable; "
            "después, la Res. 1816 de 2026. Ficha sin artículos: los que se vayan a citar "
            "en un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0740_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 53, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0740_2024.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0740_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 53. VIGENCIA Y DEROGATORIA.»"
        ),
        "ultimo_articulo": 53,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto establecer el procedimiento de "
                    "acceso, reporte de prescripción, suministro, verificación, control, pago y "
                    "análisis de la información de tecnologías en salud y servicios "
                    "complementarios no financiados con recursos de la UPC, de algunas tecnologías "
                    "contenidas en el Anexo Técnico denominado “LISTADO DE MEDICAMENTOS EXCLUIDOS "
                    "EXPLÍCITAMENTE, QUE EXCEPCIONALMENTE, PODRÁN SER PRESCRITOS POR EL MÉDICO "
                    "TRATANTE”, que hace parte integral de este acto administrativo, así como de "
                    "algunas tecnologías financiadas con recursos de la UPC, prescritas a través "
                    "de la herramienta tecnológica MIPRES."
                ),
                "aplicacion": (
                    "El procedimiento de lo no financiado con la UPC que rigió hasta el 5 de "
                    "noviembre de 2026. Para lo prestado desde el 6 de noviembre de 2026 se cita "
                    "la Res. 1816 de 2026."
                ),
                "keywords": ["no financiado con UPC", "MIPRES"],
            },
            "53": {
                "titulo": "Vigencia y derogatoria",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su publicación y deroga "
                    "las Resoluciones números 1885 de 2018, 2438 de 2018, 1343 de 2019 y 2966 de "
                    "2019."
                ),
                "aplicacion": (
                    "Rigió desde su publicación y derogó las Res. 1885 y 2438 de 2018, 1343 y 2966 "
                    "de 2019."
                ),
                "keywords": ["vigencia", "derogatoria"],
            },
        },
        "keywords": ["no UPC", "MIPRES", "740", "derogada"],
    },
    "RESOLUCION 641 DE 2024": {
        "nombre": "Resolución 641 del 18 de abril de 2024 (MinSalud)",
        "titulo": (
            "Por la cual se adopta el listado de servicios y tecnologías excluidos de la "
            "financiación con recursos públicos asignados a la salud, resultado del "
            "procedimiento técnico-científico, participativo, de carácter público, "
            "colectivo y transparente de exclusiones"
        ),
        "ambito": "Listado de exclusiones (hasta el 19-04-2026)",
        "vigente": False,
        "derogada_desde": "2026-04-20",
        "derogada_por": (
            "la derogó el artículo 3 de la Resolución 695 del 16 de abril de 2026 (Diario "
            "Oficial 53.466 del 20 de abril de 2026), que rige desde su publicación"
        ),
        "notas": (
            "Diario Oficial 52.731 del 18-04-2024. Fue el listado de exclusiones hasta el "
            "19-04-2026; desde el 20-04-2026 rige la Res. 695 de 2026. Ficha sin "
            "artículos: los que se vayan a citar en un escrito se cargan, literales, en la "
            "Fase 1 del plan de normativa (docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0641_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 2, 3, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0641_2024.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0641_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 3o. VIGENCIA Y DEROGATORIA.»"
        ),
        "ultimo_articulo": 3,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene como objeto adoptar el listado de servicios y "
                    "tecnologías excluidos de la financiación con recursos públicos asignados a la "
                    "salud, contenidos en el anexo técnico: “LISTADO DE SERVICIOS Y TECNOLOGÍAS "
                    "EXCLUIDOS DE LA FINANCIACIÓN CON RECURSOS PÚBLICOS ASIGNADOS A LA SALUD”, que "
                    "hace parte integral del presente acto administrativo."
                ),
                "aplicacion": (
                    "Adoptó el listado de servicios y tecnologías excluidos de la financiación con "
                    "recursos públicos. Rigió hasta el 19 de abril de 2026; desde el 20 la "
                    "reemplaza la Res. 695 de 2026."
                ),
                "keywords": ["exclusiones", "listado", "recursos públicos"],
            },
            "2": {
                "titulo": "Ámbito de aplicación",
                "texto": (
                    "Las disposiciones contenidas en este acto administrativo aplican a todos los "
                    "agentes, usuarios y demás personas naturales y jurídicas que intervienen de "
                    "manera directa o indirecta en la garantía del derecho fundamental a la salud."
                ),
                "aplicacion": "Obliga a todos los que intervienen en la garantía del derecho a la salud.",
                "keywords": ["ámbito"],
            },
            "3": {
                "titulo": "Vigencia y derogatoria",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su publicación y deroga "
                    "la Resolución número 2273 de 2021."
                ),
                "aplicacion": "Rigió desde su publicación y derogó la Res. 2273 de 2021.",
                "keywords": ["vigencia", "Resolución 2273"],
            },
        },
        "keywords": ["exclusiones", "641", "derogada"],
    },
    "RESOLUCION 695 DE 2026": {
        "nombre": "Resolución 695 del 16 de abril de 2026 (MinSalud)",
        "titulo": (
            "Por la cual se actualizan los servicios y tecnologías explícitamente "
            "excluidos de la financiación con recursos públicos asignados a la salud, en "
            "desarrollo del procedimiento técnico-científico y participativo, de carácter "
            "público, colectivo y transparente, previamente adoptado"
        ),
        "ambito": "Listado de exclusiones vigente (desde el 20-04-2026)",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.466 del 20-04-2026. Art. 3: «La presente resolución rige a "
            "partir de la fecha de su publicación y deroga la Resolución número 641 de "
            "2024». Ficha sin artículos: los que se vayan a citar en un escrito se cargan, "
            "literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 texto del Diario Oficial 53.466 (copia de la Rama Judicial, SIDN): "
            "encabezado y art. 3"
        ),
        "keywords": ["exclusiones", "695", "excluidos de la financiación"],
    },
    "RESOLUCION 1442 DE 2024": {
        "nombre": "Resolución 1442 del 14 de agosto de 2024 (MinSalud)",
        "titulo": (
            "Por medio de la cual se adopta la Undécima revisión de la Clasificación "
            "Estadística Internacional de Enfermedades y Problemas de Salud Conexos (CIE "
            "11), para la codificación de morbilidad y mortalidad en Colombia, y se "
            "establece el periodo de transición de CIE 10 a CIE 11"
        ),
        "ambito": "CIE-11 y transición desde la CIE-10",
        "vigente": True,
        "notas": (
            "Diario Oficial 52.848 del 14-08-2024. Su art. 3, modificado por la Res. 1657 "
            "de 2025: hasta 36 meses desde la publicación para implementar la CIE-11, con "
            "codificación dual durante la transición. La Res. 1895 de 2001 se deroga al "
            "terminar la transición. Ficha sin artículos: los que se vayan a citar en un "
            "escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1442_2024): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 3, 4, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1442_2024.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1442_2024.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 4o. VIGENCIA.»"
        ),
        "ultimo_articulo": 4,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "Adoptar la “Undécima revisión de la Clasificación Estadística Internacional "
                    "de Enfermedades y Problemas de Salud Conexos CIE-11, para la codificación de "
                    "morbilidad y mortalidad en Colombia” y establecer el periodo de transición de "
                    "CIE 10 a CIE 11. PARÁGRAFO: El Anexo Técnico 1 hace parte de la presente "
                    "resolución, que tiene como objetivo definir las actividades que deben seguir "
                    "las diferentes actividades, actores y organismos, para adoptar la undécima "
                    "revisión de la Clasificación Internacional de Enfermedades (CIE), teniendo en "
                    "cuenta los lineamientos y herramientas provistos por la Organización Mundial "
                    "de la Salud (OMS)."
                ),
                "aplicacion": (
                    "Adopta la CIE-11 para codificar morbilidad y mortalidad y fija la transición "
                    "desde la CIE-10."
                ),
                "keywords": ["CIE-11", "CIE-10", "codificación"],
            },
            "3": {
                "titulo": "Periodo de transición",
                "texto": (
                    "Las entidades, organizaciones y actores a quienes se refiere la presente "
                    "resolución, tendrán un plazo máximo de hasta treinta y seis (36) meses "
                    "contados desde la publicación, para implementar la CIE11. Durante dicho "
                    "periodo deberán dar cumplimiento a las actividades necesarias para realizar "
                    "la implementación de la CIE 11, previstas en el anexo número 1 de la presente "
                    "resolución y todas las demás disposiciones que este Ministerio emita para la "
                    "adopción y transición de la Clasificación Estadística Internacional de "
                    "Enfermedades y Problemas de Salud Conexos (CIE-11). PARÁGRAFO. Durante el "
                    "periodo de transición todas las entidades, actores y organizaciones que deban "
                    "dar cumplimiento a la presente resolución deberán continuar con la "
                    "codificación establecida en la Resolución número 1895 de 2001 y tomar las "
                    "acciones necesarias e indispensables que conlleven a la adopción de la CIE "
                    "11. Las entidades que inicien y finalicen la transición en el transcurso, "
                    "deberán realizar la codificación dual (doble codificación: CIE 10 y CIE11)”"
                ),
                "aplicacion": (
                    "Hasta 36 meses desde la publicación para implementar la CIE-11. Mientras "
                    "tanto se sigue codificando con la CIE-10 (Res. 1895 de 2001), y quien empiece "
                    "y termine la transición en ese lapso codifica doble. Sirve contra la glosa "
                    "que exige un código CIE-11."
                ),
                "keywords": ["transición", "36 meses", "codificación dual", "CIE-10"],
            },
            "4": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución entrará a regir desde su publicación. La derogatoria "
                    "de la Resolución número 1895 de 2001 ocurrirá una vez finalice el periodo de "
                    "los treinta y seis (36) meses de transición establecidos en el artículo 3o de "
                    "la presente resolución"
                ),
                "aplicacion": (
                    "Rige desde su publicación; la Res. 1895 de 2001 (CIE-10) queda derogada al "
                    "terminar los 36 meses."
                ),
                "keywords": ["vigencia", "Resolución 1895"],
            },
        },
        "keywords": ["CIE-11", "CIE-10", "codificación", "diagnóstico", "1442"],
    },
    "RESOLUCION 067 DE 2025": {
        "nombre": "Resolución 67 del 21 de enero de 2025 (MinSalud)",
        "titulo": (
            "Por la cual se establecen las disposiciones unificadas y el contenido "
            "metodológico marco que rige el presupuesto máximo para la gestión y "
            "financiación de los servicios y tecnologías en salud no financiados con "
            "recursos de la Unidad de Pago por Capitación (UPC) y no excluidos de la "
            "financiación con recursos del Sistema General de Seguridad Social en Salud "
            "(SGSSS)"
        ),
        "ambito": "Presupuestos máximos: disposiciones unificadas y metodología",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.030 del 14-02-2025. Art. 23: el de 2025 se asignó "
            "provisional por seis meses; desde 2026 se calcula con esta metodología. Art. "
            "27: surte efectos desde su publicación. Ficha sin artículos: los que se vayan "
            "a citar en un escrito se cargan, literales, en la Fase 1 del plan de "
            "normativa (docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_0067_2025): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 27, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_0067_2025.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_0067_2025.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 27. VIGENCIA.»"
        ),
        "ultimo_articulo": 27,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto establecer las disposiciones "
                    "unificadas y el contenido metodológico marco que rige el presupuesto máximo "
                    "para la gestión y financiación en los regímenes contributivo y subsidiado de "
                    "los servicios y tecnologías en salud no financiados con recursos de la Unidad "
                    "de Pago por Capitación -UPC- y no excluidos de la financiación con recursos "
                    "públicos asignados a la salud en los componentes de procedimientos de salud, "
                    "medicamentos, alimentos para propósitos médicos especiales - APME- y "
                    "servicios complementarios en los términos previstos en este acto "
                    "administrativo, así como las directrices que deben observarse para la "
                    "asignación y seguimiento de los recursos."
                ),
                "aplicacion": (
                    "Las reglas unificadas del presupuesto máximo: con él se financia lo no "
                    "cubierto por la UPC y no excluido (procedimientos, medicamentos, alimentos "
                    "para propósitos médicos especiales y servicios complementarios)."
                ),
                "keywords": ["presupuesto máximo", "no financiado con UPC"],
            },
            "27": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución surte efectos desde de su publicación y deroga las "
                    "disposiciones que le sean contrarias, con excepción de lo establecido en el "
                    "parágrafo 2 del artículo 23 del presente acto administrativo."
                ),
                "aplicacion": "Surte efectos desde su publicación y deroga lo que le sea contrario.",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["presupuesto máximo", "no UPC", "67", "2025"],
    },
    "RESOLUCION 1888 DE 2025": {
        "nombre": "Resolución 1888 del 15 de septiembre de 2025 (MinSalud)",
        "titulo": (
            "Por medio de la cual se adopta el Resumen Digital de Atención en Salud (RDA) "
            "en el marco de la Interoperabilidad de la Historia Clínica Electrónica "
            "(IHCE), se establece el mecanismo para su implementación a nivel nacional y "
            "se dictan otras disposiciones"
        ),
        "ambito": "Resumen Digital de Atención (RDA) e interoperabilidad de la historia clínica",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.244 del 15-09-2025. Sus arts. 2, 3 y 5 los modificó la Res. "
            "1799 de 2026. Art. 6: seis meses desde el 15-10-2025 para integrarse al "
            "modelo. Ficha sin artículos: los que se vayan a citar en un escrito se "
            "cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1888_2025): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 6, 7, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1888_2025.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1888_2025.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 7o. VIGENCIA.»"
        ),
        "ultimo_articulo": 7,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto adoptar el Resumen Digital de "
                    "Atención en Salud (RDA), en el marco de la Interoperabilidad de la Historia "
                    "Clínica Electrónica (IHCE) y establecer el mecanismo para la implementación a "
                    "nivel nacional, de conformidad con lo establecido en Ley 2015 de 2020 y en la "
                    "Resolución número 866 de 2021."
                ),
                "aplicacion": (
                    "Adopta el Resumen Digital de Atención en Salud (RDA) dentro de la "
                    "interoperabilidad de la historia clínica electrónica."
                ),
                "keywords": ["RDA", "resumen digital de atención", "interoperabilidad"],
            },
            "6": {
                "titulo": "Transitoriedad",
                "texto": (
                    "A partir de la publicación de la presente resolución, los actores definidos "
                    "en el artículo 2 deberán realizar los ajustes necesarios en sus sistemas de "
                    "información para adecuarlos a la estructura, formato y requisitos técnicos "
                    "aquí adoptados. Para tal efecto, contarán con un plazo máximo de seis (6) "
                    "meses, contados a partir del 15 de octubre de 2025, para integrar e "
                    "interoperar sus sistemas con el modelo definido en el marco de la "
                    "Interoperabilidad de la Historia Clínica Electrónica (IHCE)."
                ),
                "aplicacion": (
                    "Seis meses contados desde el 15 de octubre de 2025 para integrar los sistemas "
                    "al modelo del RDA."
                ),
                "keywords": ["transitoriedad", "seis meses", "15 de octubre de 2025"],
            },
            "7": {
                "titulo": "Vigencia",
                "texto": "La presente resolución rige a partir de su publicación.",
                "aplicacion": "Rige desde su publicación.",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["RDA", "resumen digital de atención", "interoperabilidad", "historia clínica"],
    },
    "RESOLUCION 1799 DE 2026": {
        "nombre": "Resolución 1799 del 5 de agosto de 2026 (MinSalud)",
        "titulo": (
            "Por medio de la cual se modifica la Resolución 1888 de 2025 en relación con "
            "la incorporación del Resumen Digital de Atención -RDA- de dispensación de "
            "medicamentos y se dictan otras disposiciones"
        ),
        "ambito": "RDA de dispensación de medicamentos",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.615 del 04-09-2026. Art. 4: seis meses desde el 1-09-2026 "
            "para los gestores farmacéuticos y las IPS con servicio farmacéutico. Ficha "
            "sin artículos: los que se vayan a citar en un escrito se cargan, literales, "
            "en la Fase 1 del plan de normativa (docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1799_2026): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 4, 5, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1799_2026.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1799_2026.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 5o. VIGENCIA.»"
        ),
        "ultimo_articulo": 5,
        "articulos": {
            "1": {
                "titulo": (
                    "Modifica el artículo 2 (ámbito de aplicación) de la Resolución 1888 de 2025"
                ),
                "texto": (
                    "Modificar el artículo 2o. de la Resolución 1888 de 2025, el cual quedará así: "
                    '"Artículo 2o. Ámbito de aplicación. Las disposiciones contenidas en la '
                    "presente resolución serán aplicables a los actores descritos en el articulo "
                    "2o. de la Resolución 866 de 2021, así como a los gestores farmacéuticos y a "
                    "las instituciones prestadoras de servicios de salud habilitadas para el "
                    "setvicio farmacéutico, en el marco de las actividades relacionadas con el "
                    "suministro, gestión y dispensación de medicamentos financiados con recursos "
                    'de la Unidad de Pago por Capitación (UPC)."'
                ),
                "aplicacion": (
                    "Extiende el RDA a los gestores farmacéuticos y a las IPS con servicio "
                    "farmacéutico, en la dispensación de medicamentos financiados con la UPC."
                ),
                "keywords": ["RDA", "gestores farmacéuticos", "servicio farmacéutico"],
            },
            "4": {
                "titulo": "Transitoriedad",
                "texto": (
                    "Los gestores farmacéuticos, así como a las instituciones prestadoras de "
                    "servicios de salud habilitadas para el servicio farmacéutico contarán con un "
                    "plazo de seis (6) meses contados a partir del 1 de septiembre de 2026, para "
                    "realizar los ajustes necesarios en sus sistemas de información a fin de "
                    "adecuarlos a la estructura, formato y requisitos técnicos aquí adoptados, en "
                    "el marco de la Interoperabilidad de la Historia Clínica Electrónica IHCE."
                ),
                "aplicacion": (
                    "Seis meses contados desde el 1 de septiembre de 2026 para que gestores "
                    "farmacéuticos e IPS con servicio farmacéutico ajusten sus sistemas."
                ),
                "keywords": ["transitoriedad", "1 de septiembre de 2026"],
            },
            "5": {
                "titulo": "Vigencia",
                "texto": (
                    "La presente resolución rige a partir de su publicación, modifica los "
                    "artículos 2o., 3o. y 5o. de la Resolución 1888 de 2025 y surte efecto en los "
                    "términos previstos en el artículo anterior."
                ),
                "aplicacion": (
                    "Rige desde su publicación y modifica los arts. 2, 3 y 5 de la Res. 1888 de "
                    "2025."
                ),
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["RDA", "dispensación", "medicamentos", "1799"],
    },
    "RESOLUCION 1816 DE 2026": {
        "nombre": "Resolución 1816 del 6 de agosto de 2026 (MinSalud)",
        "titulo": (
            "Por la cual se actualizan los procedimientos de acceso, prescripción, "
            "suministro, verificación, control, pago y análisis de la información de "
            "tecnologías en salud y servicios complementarios no financiados con recursos "
            "de la Unidad de Pago por Capitación (UPC) y se dictan otras disposiciones"
        ),
        "ambito": (
            "Lo no financiado con UPC: acceso, prescripción, suministro, verificación, "
            "control y pago"
        ),
        "vigente": True,
        "notas": (
            "Diario Oficial 53.618 del 07-09-2026. Art. 59: transición de tres meses. Art. "
            "60: rige desde su expedición y deroga las Res. 740 y 2622 de 2024 al terminar "
            "esa transición (6-11-2026). El normograma escribe «suiministro» en el "
            "epígrafe. Ficha sin artículos: los que se vayan a citar en un escrito se "
            "cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1816_2026): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 14, 46, 60, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_1816_2026.htm)"
        ),
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_1816_2026.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 60. VIGENCIA Y DEROGATORIA.»"
        ),
        "ultimo_articulo": 60,
        "articulos": {
            "1": {
                "titulo": "Objeto",
                "texto": (
                    "La presente resolución tiene por objeto establecer el procedimiento de "
                    "acceso, reporte de prescripción, suministro, verificación, control, pago y "
                    "análisis de la información de tecnologías en salud y servicios "
                    "complementarios no financiados con recursos de la Unidad de Pago por "
                    "Capitación (UPC), de algunas tecnologías en salud excluidas que "
                    "excepcionalmente, podrán ser prescritas por el médico tratante, contenidas en "
                    "los listados en las tablas de referencia definidas en la herramienta "
                    "tecnológica MIPRES, así como de algunas tecnologías financiadas con recursos "
                    "de la Unidad de Pago por Capitación (UPC), prescritas a través de MIPRES."
                ),
                "aplicacion": (
                    "El procedimiento de lo no financiado con la UPC: acceso, prescripción por "
                    "MIPRES, suministro, verificación, control y pago. Reemplazó a la Res. 740 de "
                    "2024."
                ),
                "keywords": ["no financiado con UPC", "MIPRES", "prescripción"],
            },
            "14": {
                "titulo": "Responsabilidad de la prescripción",
                "texto": (
                    "El profesional de la salud que, observando los requisitos y criterios "
                    "establecidos en la presente resolución, realice la prescripción de "
                    "tecnologías en salud o de servicios complementarios no financiados por la UPC "
                    "señalados en el artículo 1o. de la presente resolución, y consecuentemente, "
                    "realice el reporte en la herramienta tecnológica MIPRES, asumirá de forma "
                    "directa la responsabilidad de la prescripción generada. Las instituciones "
                    "prestadoras de servicios de salud serán igualmente responsables, cuando la "
                    "prescripción en la herramienta tecnológica MIPRES se realice por un "
                    "profesional de la salud que presta sus servicios a esa institución prestadora "
                    "de servicios de salud (IPS). PARÁGRAFO 1o. Las entidades promotoras de salud "
                    "(EPS), las entidades adaptadas (EA) y las instituciones prestadoras de "
                    "servicios de salud podrán retroalimentar a los profesionales de la salud "
                    "sobre los procesos de auditoría y los resultados estadísticos de la "
                    "herramienta tecnológica MIPRES, con el objetivo de mejorar la prescripción y "
                    "atención a los pacientes; sin embargo, y como consecuencia de las actividades "
                    "propias de la auditoría, no se podrá ejercer coacción o constreñimiento a los "
                    "profesionales de la salud, retener parcial o totalmente sus honorarios o "
                    "salarios por la aplicación de glosas entre prestadores, entidades promotoras "
                    "de salud (EPS), entidades adaptadas (EA) o la Administradora de los Recursos "
                    "del Sistema General de Seguridad Social en Salud (ADRES), o generar barreras "
                    "de acceso a los usuarios. PARÁGRAFO 2o. Los resultados del estudio pre "
                    "trasplante de órganos que correspondan a. donante no efectivo se prescribirán "
                    "a través de la herramienta tecnológica MIPRES, por tratarse de tecnologías en "
                    "salud no financiadas con recursos de la UPC. Los profesionales de la salud en "
                    "conjunto con la institución prestadora de servicios de salud (IPS) allegarán "
                    "a la entidad promotora de salud (EPS) o entidades adaptadas (EA) la historia "
                    "clínica y los diferentes estudios efectuados, en los cuales se determinó que "
                    "el usuario es un donante no efectivo. La no implantación, descarte, pérdida o "
                    "inutilización de órganos, tejidos o componentes anatómicos ocurrida con "
                    "posterioridad a su obtención no modifica la condición de donante efectivo ni "
                    "da lugar a la clasificación del donante como no efectivo."
                ),
                "aplicacion": (
                    "El profesional que prescribe por MIPRES responde por su prescripción, y la "
                    "IPS también cuando el profesional trabaja para ella. Por la auditoría no se "
                    "puede coaccionar a los profesionales ni retener sus honorarios por glosas "
                    "(parágrafo 1)."
                ),
                "keywords": ["MIPRES", "responsabilidad", "honorarios", "glosas"],
            },
            "46": {
                "titulo": (
                    "Del proceso de verificación, control y pago de las solicitudes de "
                    "recobro/cobro"
                ),
                "texto": (
                    "La Administradora de los Recursos del Sistema General de Seguridad Social en "
                    "Salud (ADRES) adelantará el proceso de verificación, control y pago de las "
                    "solicitudes de recobro/cobro presentadas dentro del término establecido en el "
                    "literal a) del articulo 73 de la Ley 1753 de 2015, modificado por el artículo "
                    "152 de la Ley 2294 de 2023, o la norma que lo modifique o sustituya, "
                    "efectuadas por las entidades recobrantes, por concepto de tecnologías y "
                    "servicios en salud no financiados con cargo a la Unidad de Pago por "
                    "Capitación (UPC) y no cubiertos por presupuestos máximos, así como de las "
                    "tecnologías excluidas explícitamente, que excepcionalmente, podrán ser "
                    "prescritas por el médico tratante contenidas en los listados en las tablas de "
                    "referencia definidas en la herramienta tecnológica MIPRES, prescritas por el "
                    "profesional de la salud u ordenadas en virtud de una providencia judicial. "
                    "Para el efecto, la Administradora de los Recursos del Sistema General de "
                    "Seguridad Social en Salud (ADRES) deberá hacer uso de la información "
                    "reportada en la herramienta tecnológica MIPRES. Este Ministerio garantizará "
                    "que dicha herramienta tecnológica se actualice de forma permanente para "
                    "responder a las necesidades de administración de la información."
                ),
                "aplicacion": (
                    "La ADRES verifica, controla y paga los recobros/cobros de lo no financiado "
                    "con la UPC y no cubierto por presupuestos máximos, con la información de "
                    "MIPRES."
                ),
                "keywords": ["recobro", "ADRES", "MIPRES", "presupuestos máximos"],
            },
            "60": {
                "titulo": "Vigencia y derogatoria",
                "texto": (
                    "La presente resolución rige a partir de la fecha de su expedición y derogará "
                    "las Resoluciones 740 de 2024 y 2622 de 2024 una vez finalice el periodo de "
                    "los (3) meses de la transición establecidos en el artículo 59 de la presente "
                    "resolución."
                ),
                "aplicacion": (
                    "Rige desde su expedición y deroga las Res. 740 y 2622 de 2024 al terminar los "
                    "tres meses de transición del art. 59 (el normograma anota la derogatoria de "
                    "la 740 desde el 6 de noviembre de 2026)."
                ),
                "keywords": ["vigencia", "Resolución 740", "transición"],
            },
        },
        "keywords": ["no UPC", "MIPRES", "1816", "prescripción"],
    },
    "RESOLUCION 1809 DE 2026": {
        "nombre": "Resolución 1809 del 5 de agosto de 2026 (MinSalud)",
        "titulo": (
            "Por la cual se establece el mecanismo de reporte de información para el giro "
            "directo de los recursos de la Unidad de Pago por Capitación y de los "
            "presupuestos máximos, y se derogan las Resoluciones 654 de 2014, 3503 de "
            "2015, 1587 de 2016, 4621 de 2016 y 3110 de 2018"
        ),
        "ambito": "Reporte de información para el giro directo (UPC y presupuestos máximos)",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.618 del 07-09-2026. Su art. 14 lo cambió la Res. 2493 de "
            "2026: surte efectos desde el 3 de mayo de 2027 (antes, el 1-11-2026). Ficha "
            "sin artículos: los que se vayan a citar en un escrito se cargan, literales, "
            "en la Fase 1 del plan de normativa (docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1809_2026): "
            "encabezado, Diario Oficial y notas de vigencia"
        ),
        "keywords": ["giro directo", "ADRES", "presupuestos máximos", "1809"],
    },
    "RESOLUCION 2493 DE 2026": {
        "nombre": "Resolución 2493 del 29 de octubre de 2026 (MinSalud)",
        "titulo": (
            "Por la cual se modifica la Resolución número 1809 de 2026, en relación con el "
            "plazo para la implementación del mecanismo de reporte de información para la "
            "programación y ejecución del giro directo, así como el pago de los servicios "
            "y tecnologías financiados con los recursos de presupuestos máximos no "
            "cubiertos con la UPC"
        ),
        "ambito": "Plazo del reporte para el giro directo: desde el 3 de mayo de 2027",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.674 del 30-10-2026. El nuevo art. 14 de la Res. 1809 de "
            "2026 dice que surte efectos desde el 3 de mayo de 2027. Ficha sin artículos: "
            "los que se vayan a citar en un escrito se cargan, literales, en la Fase 1 del "
            "plan de normativa (docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_2493_2026): "
            "encabezado, Diario Oficial y notas de vigencia · 01-12-2026 (Fase 1, MG-36): "
            "arts. 1, 2, texto literal del normograma de la Supersalud "
            "(resolucion_minsaludps_2493_2026.htm)"
        ),
        "articulos_completos": True,
        "ultimo_articulo_fuente": (
            "normograma de la Supersalud "
            "(https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_2493_2026.htm), "
            "consultado el 01-12-2026: «ARTÍCULO 2o. VIGENCIA.»"
        ),
        "ultimo_articulo": 2,
        "articulos": {
            "1": {
                "titulo": (
                    "Modifica el artículo 14 (vigencia y derogatorias) de la Resolución 1809 de "
                    "2026"
                ),
                "texto": (
                    "Modificación. Modifíquese el artículo 14 de la Resolución número 1809 de "
                    '2026, el cual quedará así: "Artículo 14. Vigencia y derogatorias. La presente '
                    "resolución rige a partir de la fecha de su publicación en el Diario Oficial y "
                    "surtirá efectos a partir del 3 de mayo de 2027, fecha a partir de la cual "
                    "quedan derogadas las Resoluciones números 654 de 2014, 3503 de 2015, 1587 de "
                    "2016, 4621 de 2016 y 3110 de 2018."
                ),
                "aplicacion": (
                    "La Res. 1809 de 2026 surte efectos desde el 3 de mayo de 2027; ese día quedan "
                    "derogadas las Res. 654 de 2014, 3503 de 2015, 1587 y 4621 de 2016 y 3110 de "
                    "2018."
                ),
                "keywords": ["giro directo", "3 de mayo de 2027", "Resolución 1809"],
            },
            "2": {
                "titulo": "Vigencia",
                "texto": "La presente resolución rige a partir de su publicación.",
                "aplicacion": "Rige desde su publicación.",
                "keywords": ["vigencia"],
            },
        },
        "keywords": ["giro directo", "presupuestos máximos", "2493", "plazo"],
    },
    "RESOLUCION 1732 DE 2026": {
        "nombre": "Resolución 1732 del 5 de agosto de 2026 (MinSalud)",
        "titulo": (
            "Por la cual se establece el procedimiento para la inscripción de los "
            "prestadores de servicios de salud y las condiciones para la habilitación de "
            "los servicios de salud y se dictan otras disposiciones"
        ),
        "ambito": "Habilitación (revocada: no se cita)",
        "vigente": False,
        "estado": "revocada",
        "derogada_desde": "2026-09-08",
        "derogada_por": (
            "la revocó en su integridad el artículo 1 de la Resolución 2080 del 8 de "
            "septiembre de 2026 (Diario Oficial 53.619)"
        ),
        "notas": (
            "La revocó entera la Res. 2080 de 2026; según sus considerandos, nunca se "
            "publicó en el Diario Oficial. La habilitación sigue en la Res. 3100 de 2019 y "
            "sus modificatorias. Ficha sin artículos: los que se vayan a citar en un "
            "escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1732_2026): "
            "encabezado, Diario Oficial y notas de vigencia"
        ),
        "keywords": ["habilitación", "1732", "revocada"],
    },
    "RESOLUCION 2080 DE 2026": {
        "nombre": "Resolución 2080 del 8 de septiembre de 2026 (MinSalud)",
        "titulo": "Por la cual se revoca la Resolución número 1732 de 2026",
        "ambito": "Revoca la Res. 1732 de 2026 (habilitación)",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.619 del 08-09-2026. Sus considerandos dicen que siguen "
            "aplicándose, «sin solución de continuidad», la Res. 3100 de 2019, la 77 de "
            "2007 y sus modificatorias. Ficha sin artículos: los que se vayan a citar en "
            "un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_2080_2026): "
            "encabezado, Diario Oficial y notas de vigencia"
        ),
        "keywords": ["habilitación", "revocatoria", "2080", "3100"],
    },
    "RESOLUCION 1563 DE 2026": {
        "nombre": "Resolución 1563 del 28 de julio de 2026 (MinSalud)",
        "titulo": (
            "Por medio de la cual se establece el procedimiento para el reporte de datos e "
            "información relacionada con las enfermedades ruinosas y catastróficas, "
            "denominadas de alto costo, su validación, control de calidad y verificación "
            "de consistencia para el seguimiento oportuno por el Ministerio de Salud y "
            "Protección Social"
        ),
        "ambito": "Reporte de las enfermedades de alto costo (suspendida)",
        "vigente": True,
        "estado": "suspendida",
        "suspendida_desde": "2026-08-14",
        "suspendida_hasta": "2027-02-14",
        "suspendida_por": (
            "la Resolución 1852 del 13 de agosto de 2026 (Diario Oficial 53.590 del 14 de "
            "agosto de 2026), art. 1: «suspender los efectos de la Resolución número 1563 "
            "de 2026, por el término de seis (6) meses»; el normograma anota en cada "
            "artículo que los efectos están suspendidos hasta el 14 de febrero de 2027"
        ),
        "notas": (
            "Diario Oficial 53.568 del 29-07-2026. Ficha sin artículos: los que se vayan a "
            "citar en un escrito se cargan, literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1563_2026): "
            "encabezado, Diario Oficial y notas de vigencia"
        ),
        "keywords": ["alto costo", "cuenta de alto costo", "1563", "suspendida"],
    },
    "RESOLUCION 1852 DE 2026": {
        "nombre": "Resolución 1852 del 13 de agosto de 2026 (MinSalud)",
        "titulo": "Por la cual se suspenden los efectos de la Resolución número 1563 de 2026",
        "ambito": "Suspende por seis meses la Res. 1563 de 2026 (alto costo)",
        "vigente": True,
        "notas": (
            "Diario Oficial 53.590 del 14-08-2026. Art. 4: rige desde su publicación. "
            "Ficha sin artículos: los que se vayan a citar en un escrito se cargan, "
            "literales, en la Fase 1 del plan de normativa "
            "(docs/PLAN_NORMATIVA_DEL_MOTOR.md)."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (resolucion_minsaludps_1852_2026): "
            "encabezado, Diario Oficial y notas de vigencia"
        ),
        "keywords": ["alto costo", "suspensión", "1852", "1563"],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  CIRCULARES
# ═══════════════════════════════════════════════════════════════════

CIRCULARES = {
    # Agregadas el 24-08-2026. Estaban en la pantalla de Consulta Normativa
    # pero NO en el corpus con que se revisan las citas, así que un dictamen
    # que las citara —y hay glosas de medicamentos que obligan a citarlas—
    # salía marcado con «NORMA_INEXISTENTE» en rojo. Son las dos normas con
    # que se responde una glosa de «precio superior al regulado».
    "CIRCULAR 19 DE 2024": {
        # OJO — HAY DOS «CIRCULAR 19 DE 2024» Y NO SON LA MISMA (28-08-2026).
        # Esta es la de la Comisión Nacional de Precios de Medicamentos y
        # Dispositivos Médicos (CNPMDM), del 30 de julio de 2024, sobre precios.
        # En el normograma de la Supersalud, con ese mismo número y año, está la
        # CIRCULAR CONJUNTA EXTERNA 00000019 de 2024 de MinSalud y MinTrabajo, del
        # 28 de noviembre, que es de mpox (viruela símica). Son documentos
        # distintos: la Comisión de Precios numera sus circulares aparte.
        # Se deja escrito porque al revisar el corpus esa coincidencia hizo
        # parecer que esta ficha estaba mal descrita, y no lo está. Por eso esta
        # norma NO se puede contrastar en el normograma de salud: hay que buscarla
        # donde la publica la CNPMDM.
        "nombre": "Circular 19 de 2024 (CNPMDM — MinSalud/MinCIT)",
        "titulo": "Precio máximo de venta de medicamentos en control directo",
        "ambito": "Medicamentos con control directo de precios — por mercado relevante",
        "vigente": True,
        "notas": (
            "Rige desde el 30 de julio de 2024 y deroga la Circular 13 de 2022. "
            "Fija el precio máximo POR MERCADO RELEVANTE (mg/unidad). CLAVE PARA LA "
            "DEFENSA: el Parágrafo 2 del Art. 1 permite a la IPS ADICIONAR al precio "
            "máximo el margen del Art. 11 de la Circular 18 de 2024, así que facturar "
            "por encima del precio máximo NO es por sí solo un sobrecosto."
        ),
        "keywords": [
            "precio máximo de venta",
            "control directo de precios",
            "medicamentos regulados",
            "mercado relevante",
            "CNPMDM",
            "CUM",
        ],
    },
    "CIRCULAR 18 DE 2024": {
        # Corregida el 25-08-2026. Esta entrada se habia agregado ese mismo dia
        # describiendola como "margenes de comercializacion", y al verificarla
        # contra la fuente oficial el enunciado resulto incompleto: su objeto es
        # la METODOLOGIA del regimen de control directo de precios.
        "nombre": "Circular 18 de 2024 (CNPMDM — MinSalud/MinCIT)",
        "titulo": "Metodologia del regimen de control directo de precios de medicamentos",
        "ambito": "Como se fija el precio maximo de un medicamento regulado",
        "vigente": True,
        "notas": (
            "Define la metodologia con que la Comision Nacional de Precios identifica los "
            "medicamentos que entran al control directo y como se les fija el precio. Su "
            "Articulo 11 es el margen al que remite el Paragrafo 2 del Articulo 1 de la "
            "Circular 19 de 2024, y por eso las dos se citan juntas al responder una glosa "
            "por 'precio superior al regulado'."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": [
            "control directo de precios",
            "metodologia",
            "precio maximo",
            "CNPMDM",
            "margen Art. 11",
        ],
    },
    "CIRCULAR 025 DE 2024": {
        "nombre": "Circular 025 de 31-dic-2024 (MinSalud)",
        "titulo": "Manual Tarifario SOAT actualizado — UVB",
        "ambito": "Unidad de Valor Básico (UVB) vigente desde 01/01/2025",
        # Verificada el 25-08-2026 contra fuente oficial.
        "vigente": False,
        "derogada_desde": "2026-01-01",
        "derogada_por": (
            "fijo las tarifas SOLO para la vigencia 2025 (asi lo dice su propio asunto). Para s"
            "ervicios prestados desde el 1 de enero de 2026 rige la Circular Externa 047 del 30"
            " de diciembre de 2025"
        ),
        "notas": "Reemplaza el uso de UVT (2023-2024). Todos los valores tarifarios SOAT se expresan ahora en UVB.",
        "keywords": ["UVB", "unidad valor básico", "025/2024", "SOAT"],
    },
    # 28-10-2026 (prueba a mano de Yesid, caso 1; P-49 y P-123). La ficha decía
    # «Errores formales subsanables en facturación» sin tener el texto, y el
    # motor se lo enseñaba a la IA, que lo escribió en el caso 1. El texto
    # oficial (normograma de la Supersalud) trata de otra cosa y no dice
    # «errores formales» ni «subsanable» en ninguna parte. Su texto completo,
    # sin los anexos, está en app/data/materias_de_las_normas.json.
    "CIRCULAR 030 DE 2013": {
        "nombre": "Circular Conjunta 030 de 2013 (MinSalud y Supersalud)",
        "titulo": (
            "Procedimiento de aclaración de cartera, depuración obligatoria de cuentas, pago "
            "de facturación por prestación de servicios y recobros"
        ),
        "ambito": (
            "Saneamiento de cartera entre pagadores e IPS: reporte por PISIS, cruce de "
            "información y compromisos de pago"
        ),
        "vigente": True,
        "estado": "suspendida",
        "suspendida_desde": "2026-10-22",
        "suspendida_hasta": "2027-02-28",
        "suspendida_por": (
            "la Circular Externa Conjunta 34 del 22 de octubre de 2026 (MinSalud y "
            "Supersalud, Diario Oficial 53.666), instrucción quinta: «se suspende "
            "temporalmente la aplicación de las disposiciones establecidas en la Circular "
            "Conjunta número 030 de 2013», hasta el 28 de febrero de 2027; el seguimiento "
            "de los compromisos de pago ya acordados sigue (parágrafo)"
        ),
        "notas": (
            "Circular Conjunta del 2 de septiembre de 2013 (Diario Oficial 48.918 del 19 de "
            "septiembre de 2013), para EPS, IPS y entidades territoriales. Su numeral 1: «El "
            "objetivo de la presente circular, es establecer un procedimiento de saneamiento y "
            "aclaración de cuentas del sector salud a través del cruce de información…». Las "
            "fechas del numeral 5.2 las modificó la Circular 41 de 2013. Es la de las mesas de "
            "saneamiento de cartera: no sirve para defender una glosa de facturación."
        ),
        "verificada": (
            "28-10-2026 contra el texto oficial (normograma Supersalud, "
            "circular_minsaludps_0030_2013); la suspensión, el 01-12-2026 en la Circular "
            "Externa Conjunta 34 de 2026 (circular_minsaludps_0034_2026)"
        ),
        "keywords": [
            "aclaración de cartera",
            "depuración de cuentas",
            "saneamiento de cartera",
            "compromisos de pago",
            "PISIS",
            "030/2013",
            "circular conjunta",
        ],
    },
    "CIRCULAR 007 DE 2025": {
        # Corregida el 25-08-2026. El sistema la daba como "cronograma de
        # implementacion del Manual Unico de Glosas". No es eso, y lo que si es
        # resulto mucho mas util para defender al hospital.
        "nombre": "Circular Externa Conjunta 007 del 3 de marzo de 2025",
        "titulo": ("Prohibicion de barreras y de exigencias no normadas a los prestadores"),
        "ambito": "Exigencias de la entidad pagadora que no estan en ninguna norma",
        "vigente": True,
        "notas": (
            "Circular CONJUNTA del Ministerio de Salud y la Superintendencia Nacional de "
            "Salud (no solo del Ministerio). Su asunto textual es el cumplimiento de la "
            "normativa legal y la PROHIBICION de medidas no normadas, de imponer barreras "
            "y de hacer solicitudes no permitidas a los prestadores de servicios de salud. "
            "Util cuando la EPS exige un requisito que ninguna norma le impone al hospital."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": [
            "barreras al prestador",
            "exigencias no normadas",
            "SuperSalud",
            "circular conjunta",
        ],
    },
    "CIRCULAR 0000022 DE 2023": {
        "nombre": "Circular 0000022 de 2023 (MinSalud + DIAN)",
        "titulo": "Factura Electrónica de Venta en Salud",
        "ambito": "FEV en salud",
        "vigente": True,
        "keywords": ["FEV", "factura electrónica", "DIAN"],
    },
    "MANUAL SIIFA 2026": {
        "nombre": "Manual SIIFA 2026",
        "titulo": "Sistema Integrado de Información Financiera y Administrativa — Gestión de Cuentas Médicas",
        "ambito": "Manual operativo plazos de cuentas médicas y glosas",
        "vigente": True,
        "notas": "Consolida y operacionaliza los plazos del Art. 57 Ley 1438/2011 y la Res. 2284/2023 (Manual Único). Plazos vigentes: 20 días EPS formular | 15 días IPS responder | 7 días subsanar | 10 días EPS decidir | 5 días pago post-levantamiento.",
        "articulos": {
            "plazos": {
                "titulo": "Manual Funcional de Seguimiento a Facturas – SIIFA, Ministerio de Salud y Protección Social, versión 1.0.0 …",
                "texto": (
                    "6.3 Registro de Glosa — «Se recuerda que en virtud del artículo 57 de la "
                    "Ley 1438 de 2011, todas las glosas deben formularse y comunicarse en un "
                    "mismo momento y sólo es posible formular nuevas glosas que resulten de la "
                    "respuesta inicial dada por el prestador. El sistema registrará "
                    "automáticamente la fecha del registro.» «Tiempos del registro en SIIFA de "
                    "la glosa. Los tiempos para el registro de las glosa y la respuestas en el "
                    "SIIFA, están determinados en la Resolución 1962 de 2025, y debe ser "
                    "preferiblemente por interoperabilidad o a mas tardar durante las siguientes "
                    "48 horas hábiles posteriores a la formulación y comunicación de las "
                    "mismas.» «Tiempos del trámite de la glosa. Los tiempos para la formulación "
                    "y comunicación de las glosas están establecidos en el artículo 57 de la Ley "
                    "1438 de 2011. (…) Una vez registrada la glosa que previamente ha sido "
                    "formulada y comunicada por el pagador; esta queda disponible para que el "
                    "prestador/proveedor consulte y registre la respuesta dentro de los tiempos "
                    "definidos por la normativa vigente.» Tabla «Tiempos para la formulación y "
                    "comunicación de glosa» (Etapa | Responsable | Tiempo máximo | Descripción): "
                    "1) «Formulación y comunicación de todas las glosas asociadas a la factura» "
                    "| ERP | «20 días hábiles desde la radicación» | «La entidad pagadora revisa "
                    "la factura radicada, si encuentra alguna inconformidad que sea causal de "
                    "glosa, debe comunicarla al prestador/proveedor durante los primeros 20 dias "
                    "hábiles posteriores a la radicación de la factura. Preferiblemente por "
                    "interoperabilidad o máximo durante las siguientes 48 horas hábiles, deberá "
                    "registrar dicha información en SIIFA.» 2) «Respuesta a glosa» | "
                    "Prestador/Proveedor | «15 días hábiles después de la formulación y "
                    "comunicación» | «(…) El prestador/proveedor debe corregir las "
                    "inconsistencias señaladas y responder a la ERP, justificando o sustentando "
                    "su respuesta, dentro del plazo estipulado.» 3) «ERP levanta total o, "
                    "parcialmente la glosa o, la reitera» | ERP | «10 días hábiles posteriores a "
                    "la respuesta del PSS o PTS» | «La entidad pagadora analiza la respuesta "
                    "presentada y decide levantar o reiterar total o parcialmente la glosa, con "
                    "el debido argumento que justifique la decisión. Preferiblemente por "
                    "interoperabilidad o máximo durante las siguientes 48 horas hábiles, deberá "
                    "registrar dicha información en SIIFA. Si la glosa es reiterada, y el "
                    "prestador/proveedor considera que es correcta la aplicación deberá realizar "
                    "una nota crédito afectando la factura por el valor de la glosa, y validar "
                    "dicha nota crétido por el mecanismo único de validación de FEV-RIPS.» 4) "
                    "«Subsanación de glosa no levantada» | Prestador/Proveedor | «7 días hábiles "
                    "después de la respuesta inicial de la ERP» | «Sobre las glosas no "
                    "levantadas, si el prestador/provedor considera que es subsanable, debe "
                    "corregir la inconsistencia señalada y responder a la ERP, justificando o "
                    "sustentando su subsanación, dentro del plazo estipulado. Preferiblemente "
                    "por interoperabilidad o máximo durante las siguientes 48 horas hábiles, "
                    "deberá registrar dicha información en SIIFA.» 5) «Respuesta final y Pago de "
                    "valores aceptados» | ERP | «5 días hábiles» | «La entidad responsable de "
                    "pago debe responder durante los 5 dias hábiles posteriores a la subsanación "
                    "recibida del prestador/proveedor, sobre las glosas no levantadas, con el "
                    "debido argumento que justifique la decisión. Preferiblemente por "
                    "interoperabilidad o máximo durante las siguientes 48 horas hábiles, el "
                    "pagador deberá registrar la decisión final en SIIFA. Si la glosa es "
                    "reiterada, y el prestador/proveedor considera que es correcta la aplicación "
                    "deberá realizar una nota crédito parcial afectando la factura por el valor "
                    "de la glosa, y validarla ante la DIAN y por el mecanismo único de "
                    "validación de FEV-RIPS. De modo contrario, si considera que la glosa no "
                    "levantada es injustificada, podrá acudir ante la Superintendencia Nacional "
                    "de Salud, para que en el ejercicio de sus funciones conciliatorias o "
                    "jurisdiccionales resuelva la controversia.» «Normativa: Artículo 57, Ley "
                    "1438 de 2011.» Numeral 6.3.5 «Decisión Final»: «Posterior a la subsananción "
                    "de glosas no levantadas realizada por el prestador/proveedor, la ERP deberá "
                    "revisar y tomar una decisión final, la cual posterior a la comunicación al "
                    "prestador/proveedor deberá ser registrada en el SIIFA dentro de los 48 "
                    "horas hábiles posteriores.» "
                ),
                "nota_de_verificacion": (
                    "Intenté refutar el hallazgo y no pude: los tres defectos son ciertos y se "
                    "comprueban en la fuente oficial. (0) EPÍGRAFE INEXISTENTE: el «Manual SIIFA "
                    "2026» no es una norma con artículos; el documento real es el «Manual "
                    "Funcional de Seguimiento a Facturas – SIIFA» v1.0.0 de febrero de 2026, y "
                    "en sus 61 páginas no existe ningún título «Cronograma completo del trámite "
                    "de glosas». Los plazos están en "
                ),
                "keywords": [],
            },
        },
        "verificada": "26-08-2026 contra fuente oficial (normograma SuperSalud / Senado) — se corrigió",
        "keywords": [
            "SIIFA",
            "manual SIIFA",
            "cuentas médicas",
            "plazos",
            "cronograma glosas",
            "2026",
        ],
    },
    # ─── R52 B: ampliación catálogo ────────────────────────────────────────
    "CIRCULAR 010 DE 2017": {
        "nombre": "Circular 010 de 2017 (Supersalud)",
        "titulo": "Pago oportuno de servicios — flujo de recursos a IPS",
        "ambito": "Vigilancia y control — sanción por mora en pago",
        "vigente": True,
        "keywords": ["Supersalud", "pago oportuno", "flujo recursos", "mora EPS"],
    },
    "CIRCULAR 015 DE 2014": {
        "nombre": "Circular Externa 015 de 2014 (Supersalud)",
        "titulo": "Reportes obligatorios de IPS y EPS al Sistema de Información de la Supersalud",
        "ambito": "Vigilancia — reportes financieros y de calidad",
        "vigente": True,
        "keywords": ["Supersalud", "reportes", "información financiera", "vigilancia"],
    },
    "CIRCULAR 005 DE 2022": {
        "nombre": "Circular Externa 005 de 2022 (Supersalud)",
        "titulo": "Giro directo a IPS y vigilancia del flujo de recursos",
        "ambito": "Giro directo — control de pagos a prestadores",
        "vigente": True,
        "keywords": ["giro directo", "Supersalud", "flujo recursos", "ADRES IPS"],
    },
    "CIRCULAR 011 DE 2021": {
        "nombre": "Circular Externa 011 de 2021 (Supersalud)",
        "titulo": "Reportes de cartera y cuentas por cobrar de IPS",
        "ambito": "Vigilancia — informe trimestral de cartera",
        "vigente": True,
        "keywords": ["cartera IPS", "cuentas por cobrar", "Supersalud", "reporte trimestral"],
    },
    "CIRCULAR 008 DE 2018": {
        "nombre": "Circular Externa 008 de 2018 (Supersalud)",
        "titulo": "Procedimiento para reportar a la SNS conductas que afectan flujo de recursos",
        "ambito": "Anti-evasión y reporte de conductas EPS contrarias al flujo de recursos",
        "vigente": True,
        "keywords": ["denuncia EPS", "Supersalud", "flujo recursos", "conductas indebidas"],
    },
    "CIRCULAR 034 DE 2026": {
        "nombre": "Circular Externa Conjunta 34 de 2026 (MinSalud y Supersalud)",
        "titulo": (
            "Solicitud de Reporte Adicional y Excepcional de Información Financiera con "
            "Corte a 31 de julio de 2026 conforme a la Circular Externa número 047 de "
            "2007, Circular 0000064 de 2004 y Suspensión Temporal de la Circular Conjunta "
            "030 de 2013 y de la Circular Externa 202515100000000 7-5 de 2025"
        ),
        "ambito": (
            "Suspende la Circular Conjunta 030 de 2013 hasta el 28-02-2027 y fija los "
            "reportes y mesas que siguen"
        ),
        "vigente": True,
        "notas": (
            "Circular Externa Conjunta 000034 del 22-10-2026 (Diario Oficial 53.666). "
            "Quinta: hasta el 28-02-2027 se suspende la Circular 030 de 2013; no hay mesas "
            "de saneamiento de jul-sep ni de oct-dic de 2026 y las IPS no reportan los "
            "Anexos 1 y 2 de esos trimestres; el seguimiento de los compromisos de pago ya "
            "acordados sigue. Sexta: los Anexos 1 y 2 de jul-dic 2026 y ene-mar 2027, a "
            "más tardar el 30-04-2027; las mesas, a más tardar el 30-05-2027. Rige desde "
            "su publicación."
        ),
        "verificada": (
            "01-12-2026 normograma Supersalud (circular_minsaludps_0034_2026): encabezado, "
            "Diario Oficial y notas de vigencia"
        ),
        "keywords": ["Circular 030", "suspensión", "saneamiento de cartera", "mesas", "034"],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  CÓDIGOS
# ═══════════════════════════════════════════════════════════════════

CODIGOS = {
    # 09-12-2026 (P-189, G-73). Yesid: «R: de acuerdo con las 54»; lo propuesto era
    # «Claude verifica y carga las normas que hagan falta». De la lista retirada el
    # 11-11, hacían falta las que el motor le pide citar a la IA y la biblioteca no
    # tenía: el art. 29 de la Constitución (debido proceso: SYSTEM_TA, la tarjeta de
    # objeción y el mapa de defensa) y el art. 617 del Estatuto Tributario (requisitos
    # de la factura: SYSTEM_FA y el banco de ejemplos). Texto copiado de la Secretaría
    # del Senado, sin las notas editoriales de la página.
    "CONSTITUCION POLITICA - ARTICULO 29": {
        "nombre": "Constitución Política de Colombia, Art. 29",
        "titulo": "Debido proceso",
        "ambito": "Derecho fundamental al debido proceso en toda actuación judicial y administrativa",
        "vigente": True,
        "texto": (
            "El debido proceso se aplicará a toda clase de actuaciones judiciales y "
            "administrativas. Nadie podrá ser juzgado sino conforme a leyes preexistentes al "
            "acto que se le imputa, ante juez o tribunal competente y con observancia de la "
            "plenitud de las formas propias de cada juicio. En materia penal, la ley permisiva "
            "o favorable, aun cuando sea posterior, se aplicará de preferencia a la restrictiva "
            "o desfavorable. Toda persona se presume inocente mientras no se la haya declarado "
            "judicialmente culpable. Quien sea sindicado tiene derecho a la defensa y a la "
            "asistencia de un abogado escogido por él, o de oficio, durante la investigación y "
            "el juzgamiento; a un debido proceso público sin dilaciones injustificadas; a "
            "presentar pruebas y a controvertir las que se alleguen en su contra; a impugnar la "
            "sentencia condenatoria, y a no ser juzgado dos veces por el mismo hecho. Es nula, "
            "de pleno derecho, la prueba obtenida con violación del debido proceso."
        ),
        "aplicacion": (
            "Debido proceso en la glosa: la entidad debe motivar la objeción y dejar "
            "controvertirla."
        ),
        "verificada": (
            "09-12-2026 contra la Secretaría del Senado "
            "(secretariasenado.gov.co, constitucion_politica_1991)"
        ),
        "keywords": ["debido proceso", "Art. 29", "C.P.", "Constitución", "contradicción"],
    },
    "ESTATUTO TRIBUTARIO - ARTICULO 617": {
        "nombre": "Estatuto Tributario (Decreto 624 de 1989), Art. 617",
        "titulo": "Requisitos de la factura de venta",
        "ambito": "Requisitos tributarios de la factura de venta",
        "vigente": True,
        "texto": (
            "<Artículo modificado por el artículo 40 de la Ley 223 de 1995.> Para efectos "
            "tributarios, la expedición de factura a que se refiere el artículo 615 consiste en "
            "entregar el original de la misma, con el lleno de los siguientes requisitos: "
            "a. Estar denominada expresamente como factura de venta. b. Apellidos y nombre o "
            "razón y NIT del vendedor o de quien presta el servicio. c. <Literal modificado por "
            "el artículo 64 de la Ley 788 de 2002.> Apellidos y nombre o razón social y NIT del "
            "adquirente de los bienes o servicios, junto con la discriminación del IVA pagado. "
            "d. Llevar un número que corresponda a un sistema de numeración consecutiva de "
            "facturas de venta. e. Fecha de su expedición. f. Descripción específica o genérica "
            "de los artículos vendidos o servicios prestados. g. Valor total de la operación. "
            "h. El nombre o razón social y el NIT del impresor de la factura. i. Indicar la "
            "calidad de retenedor del impuesto sobre las ventas. j. <Literal INEXEQUIBLE>"
        ),
        "notas": (
            "Siguen dos incisos sobre la impresión previa y la numeración consecutiva, y dos "
            "parágrafos (tiquetes de transporte; máquinas registradoras, adicionado por el "
            "art. 45 de la Ley 962 de 2005)."
        ),
        "aplicacion": (
            "Requisitos formales de la factura: sirve en las glosas de facturación (FA) que "
            "alegan un defecto de la factura."
        ),
        "verificada": (
            "09-12-2026 contra la Secretaría del Senado "
            "(secretariasenado.gov.co, estatuto_tributario_pr025)"
        ),
        "keywords": ["factura de venta", "Art. 617", "Estatuto Tributario", "requisitos"],
    },
    "CODIGO DE COMERCIO - ARTICULO 871": {
        "nombre": "Código de Comercio Art. 871",
        "titulo": "Principio de buena fe contractual",
        "ambito": "Principio general contractual",
        "vigente": True,
        "texto": (
            "Los contratos deberán celebrarse y ejecutarse de buena fe y, en consecuencia, "
            "obligarán no sólo a lo pactado expresamente en ellos, sino a todo lo que "
            "corresponda a la naturaleza de los mismos, según la ley, la costumbre o la "
            "equidad natural."
        ),
        "aplicacion": "Buena fe contractual — obliga a respetar tarifas pactadas y ejecutar contrato íntegramente",
        "verificada": (
            "01-12-2026 letra por letra contra el normograma de la Cancillería "
            "(codigo_comercio_pr026)"
        ),
        "keywords": ["buena fe", "contrato", "Art. 871", "C.Comercio"],
    },
    "CODIGO CIVIL - ARTICULO 1602": {
        "nombre": "Código Civil Art. 1602",
        "titulo": "Fuerza vinculante del contrato",
        "ambito": "Principio general contractual",
        "vigente": True,
        "texto": "Todo contrato legalmente celebrado es una ley para los contratantes, y no puede ser invalidado sino por su consentimiento mutuo o por causas legales.",
        "aplicacion": "El contrato es ley entre las partes. NO es 1601 — error común.",
        "verificada": (
            "01-12-2026 letra por letra contra el normograma de la Cancillería (codigo_civil_pr049)"
        ),
        "keywords": ["contrato ley", "1602", "C.Civil", "fuerza vinculante"],
    },
    "CODIGO CIVIL - ARTICULO 1603": {
        "nombre": "Código Civil Art. 1603",
        "titulo": "Ejecución de buena fe",
        "ambito": "Principio general contractual",
        "vigente": True,
        "texto": "Los contratos deben ejecutarse de buena fe, y por consiguiente obligan no solo a lo que en ellos se expresa, sino a todas las cosas que emanan precisamente de la naturaleza de la obligación, o que por ley pertenecen a ella.",
        "aplicacion": "Ejecución contractual de buena fe (complemento Art. 1602)",
        "keywords": ["buena fe", "ejecución", "1603", "C.Civil"],
    },
    # ─── R52 B: ampliación ────────────────────────────────────────────────
    "CODIGO CIVIL - ARTICULO 1494": {
        "nombre": "Código Civil — Artículo 1494",
        "titulo": "Fuentes de las obligaciones",
        "texto": "Las obligaciones nacen, ya del concurso real de las voluntades de dos o más personas, como en los contratos o convenciones; ya de un hecho voluntario de la persona que se obliga, como en la aceptación de una herencia o legado y en todos los cuasicontratos; ya a consecuencia de un hecho que ha inferido injuria o daño a otra persona, como en los delitos; ya por disposición de la ley, como entre los padres y los hijos de familia.",
        "aplicacion": "Origen de la obligación de pago contractual EPS-IPS",
        "keywords": ["fuentes obligaciones", "1494", "C.Civil", "contrato"],
    },
    "CODIGO CIVIL - ARTICULO 1626": {
        "nombre": "Código Civil — Artículo 1626",
        "titulo": "Pago efectivo y modos de extinción de obligaciones",
        "texto": "El pago efectivo es la prestación de lo que se debe. Por consiguiente, el deudor de una cosa no puede obligar al acreedor a que reciba otra, aun cuando sea de igual o mayor valor.",
        "aplicacion": "Base del concepto de pago integral por la EPS",
        "keywords": ["pago efectivo", "1626", "modos extinción", "C.Civil"],
    },
    "CODIGO DE COMERCIO - ARTICULO 884": {
        "nombre": "Código de Comercio — Artículo 884",
        "titulo": "Intereses moratorios mercantiles",
        "texto": "Cuando en los negocios mercantiles haya de pagarse réditos de un capital, sin que se especifique por convenio el interés, este será el bancario corriente; si las partes no han estipulado el interés moratorio, será equivalente a una y media veces del bancario corriente.",
        "aplicacion": "Reclamo de intereses moratorios sobre saldos vencidos a favor de la IPS",
        "keywords": ["intereses moratorios", "884", "C.Comercio", "mora EPS"],
    },
    "CODIGO PENAL - ARTICULO 397": {
        "nombre": "Código Penal — Artículo 397 (Peculado)",
        "titulo": "Peculado por apropiación",
        "texto": "El servidor público que se apropie en provecho suyo o de un tercero de bienes del Estado o de empresas o instituciones en que éste tenga parte o de bienes o fondos parafiscales, o de bienes de particulares cuya administración, tenencia o custodia se le haya confiado por razón o con ocasión de sus funciones, incurrirá en prisión.",
        "aplicacion": "Marco penal aplicable a fraude documental en glosas y recobros",
        "keywords": ["peculado", "397", "C.Penal", "servidor público"],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  JURISPRUDENCIA (SENTENCIAS CONSTITUCIONALES)
# ═══════════════════════════════════════════════════════════════════

JURISPRUDENCIA = {
    "SENTENCIA T-760 DE 2008": {
        "nombre": "Sentencia T-760 de 2008",
        "corte": "Corte Constitucional",
        "magistrado_ponente": "Manuel José Cepeda Espinosa",
        "titulo": "Sentencia estructural — protección del derecho a la salud",
        "ratio": "Las EPS no pueden negar servicios cuando hay riesgo vital o documentación clínica que respalda la indicación. Obliga a las EPS a garantizar acceso oportuno.",
        "ratio_literal": "Las EPS no pueden negar la prestación de servicios de salud cuando la condición clínica del paciente los requiera y la historia clínica soporte la indicación médica.",
        "extracto_judicial": (
            "«El acceso efectivo a los servicios de salud es un componente esencial del derecho "
            "fundamental, y su negación injustificada constituye una violación directa de la "
            "dignidad humana y del derecho a la vida en condiciones dignas. Las entidades "
            "promotoras de salud tienen la obligación de garantizar la prestación de los "
            "servicios requeridos por sus afiliados, sin que puedan oponerse obstáculos "
            "administrativos o económicos que impidan el acceso oportuno.»"
        ),
        "aplica_a": "EPS del régimen contributivo/subsidiado (NO aplica a Sanidad Militar, PPL, FOMAG, Policía)",
        "keywords": ["T-760", "derecho salud", "EPS", "negación servicios", "riesgo vital"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-1025 DE 2002": {
        "nombre": "Sentencia T-1025 de 2002",
        "corte": "Corte Constitucional",
        "titulo": "Consentimiento informado en cirugia de asignacion de sexo (menores intersexuales)",
        "ratio": (
            "Consentimiento informado del menor para intervenciones altamente invasivas. La Corte "
            "precisa que estas cirugias NO califican como urgencia. NO trata sobre atencion de "
            "urgencias sin autorizacion previa. "
        ),
        "aplica_a": "No aplicable a glosas de urgencias ni de autorizacion previa",
        "magistrado_ponente": "Rodrigo Escobar Gil",
        "keywords": ["T-1025", "consentimiento informado", "menores intersexuales"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-478 DE 1995": {
        "nombre": "Sentencia T-478 de 1995",
        "corte": "Corte Constitucional",
        "titulo": "Seguridad social y tratamiento asilar de personas con discapacidad psiquica",
        "ratio": (
            "Obligaciones del Estado y de las instituciones de salud frente al acceso a servicios "
            "de personas con enfermedad mental cronica. NO trata sobre autonomia del medico "
            "tratante. "
        ),
        "aplica_a": "No aplicable a glosas de pertinencia ni de autonomia medica",
        "magistrado_ponente": "Alejandro Martinez Caballero",
        "keywords": ["T-478", "discapacidad psiquica", "tratamiento asilar"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-121 DE 2015": {
        "nombre": "Sentencia T-121 de 2015",
        "corte": "Corte Constitucional",
        "titulo": "Autorizacion de procedimientos quirurgicos ordenados al menor (epispadias)",
        "ratio": (
            "La EPS debe autorizar los procedimientos ordenados por el medico tratante cuando el "
            "servicio se requiere con necesidad. NO trata sobre las Guias de Practica Clinica ni "
            "sobre su caracter recomendativo. "
        ),
        "aplica_a": "Autorizacion de servicios ordenados por el tratante",
        "magistrado_ponente": "Luis Guillermo Guerrero Perez",
        "keywords": ["T-121", "autorizacion", "medico tratante", "menor"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-171 DE 2018": {
        "nombre": "Sentencia T-171 de 2018",
        "corte": "Corte Constitucional",
        "ratio_literal": "La auditoría administrativa carece de potestad para negar procedimientos médicamente indicados cuando no aporta contradicción científica con sustento clínico equivalente al del médico tratante.",
        "verificada": "24-08-2026 relatoria Corte Constitucional",
        "titulo": "Atencion integral a adulta mayor tras fractura de cadera",
        "ratio": (
            "La EPS no presto atencion integral a una adulta mayor de 88 anos. La Corte reconoce "
            "la primacia del criterio del medico tratante, pero el eje del fallo es garantizar un "
            "diagnostico efectivo integral, no fijar una regla sobre auditoria de cuentas."
        ),
        "aplica_a": "Atencion integral y valoracion medica",
        "magistrado_ponente": "Cristina Pardo Schlesinger",
        "keywords": ["T-171", "atencion integral", "medico tratante"],
    },
    "SENTENCIA T-134 DE 2022": {
        "nombre": "Sentencia T-134 de 2022",
        "corte": "Corte Constitucional",
        "titulo": "Oportunidad en prestación de servicios de salud",
        "ratio": "Las demoras administrativas en autorizaciones o pagos violan el derecho fundamental a la salud. Las EPS no pueden trasladar su ineficiencia a pacientes o prestadores.",
        "aplica_a": "Glosas administrativas que trasladan cargas indebidas a la IPS",
        "keywords": ["T-134", "oportunidad", "demoras administrativas"],
        "verificada": False,
    },
    "SENTENCIA T-050 DE 2017": {
        "nombre": "Sentencia T-050 de 2017",
        "corte": "Corte Constitucional",
        "titulo": "Atención integral y continuidad del tratamiento",
        "ratio": "Los pacientes tienen derecho a recibir atención continua sin interrupciones por cambios de EPS o trámites administrativos. El prestador que garantizó continuidad debe ser remunerado íntegramente.",
        "aplica_a": "Continuidad de tratamiento, oncología, crónicos",
        "keywords": ["T-050", "continuidad", "atención integral"],
        "verificada": False,
    },
    # ─── Ronda 50 Paso 11: ampliación jurisprudencia ─────────────────────
    "SENTENCIA T-235 DE 1998": {
        "nombre": "Sentencia T-235 de 1998",
        "corte": "Corte Constitucional",
        "titulo": "Participacion politica — exclusion de listas electorales universitarias",
        "ratio": (
            "Derechos de participacion en elecciones internas de una universidad publica. NO trata "
            "de salud, ni de historia clinica, ni de prestacion de servicios. "
        ),
        "aplica_a": "Ninguna glosa de salud — materia ajena",
        "magistrado_ponente": "Fabio Moron Diaz",
        "keywords": ["T-235", "participacion politica"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA SU-480 DE 1997": {
        "nombre": "Sentencia SU-480 de 1997",
        "corte": "Corte Constitucional (Sala Plena)",
        "titulo": "Medicamentos no incluidos en el POS (antirretrovirales, VIH/sida)",
        "ratio": (
            "La EPS debe entregar el medicamento prescrito por el medico tratante aunque no figure "
            "en el listado, cuando esta de por medio la vida del paciente, y puede repetir contra "
            "el Estado. NO trata sobre atencion inicial de urgencias. "
        ),
        "aplica_a": "Cobertura de medicamentos fuera del listado",
        "magistrado_ponente": "Alejandro Martinez Caballero",
        "keywords": ["SU-480", "medicamentos no POS", "antirretrovirales"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-313 DE 2007": {
        "nombre": "Sentencia T-313 de 2007",
        "corte": "Corte Constitucional",
        "titulo": "Autorización tácita por silencio administrativo",
        "ratio": "Si la EPS no responde la solicitud de autorización en el plazo legal, opera el silencio positivo: el servicio queda autorizado y la EPS está obligada al pago íntegro sin glosa por autorización.",
        "aplica_a": "Glosas AU0101, AU0201 cuando hubo solicitud sin respuesta dentro del plazo",
        "keywords": ["T-313", "silencio positivo", "autorización tácita", "plazo respuesta"],
        "verificada": False,
    },
    "SENTENCIA T-642 DE 2008": {
        "nombre": "Sentencia T-642 de 2008",
        "corte": "Corte Constitucional",
        "titulo": "Transporte, alojamiento y manutencion para el tratamiento de un menor",
        "ratio": (
            "La EPS debe sufragar los gastos de desplazamiento y hospedaje del paciente para "
            "acceder al tratamiento. NO trata sobre flujo de recursos ni sobre el pago oportuno de "
            "la EPS a la IPS. "
        ),
        "aplica_a": "Gastos de acceso al tratamiento del paciente",
        "magistrado_ponente": "Nilson Pinilla Pinilla",
        "keywords": ["T-642", "transporte", "alojamiento"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-053 DE 2009": {
        "nombre": "Sentencia T-053 de 2009",
        "corte": "Corte Constitucional",
        "titulo": "Tratamiento integral a persona con paralisis cerebral y epilepsia",
        "ratio": (
            "El tratamiento integral no se agota en el suministro de medicamentos: comprende todos "
            "los servicios e insumos relacionados con la patologia. NO trata sobre glosas de la EPS "
            "a la IPS. "
        ),
        "aplica_a": "Atencion integral al paciente",
        "magistrado_ponente": "Humberto Antonio Sierra Porto",
        "keywords": ["T-053", "tratamiento integral", "paralisis cerebral"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "CONSEJO_ESTADO_2018_00154": {
        "nombre": "Consejo de Estado, Sec. Tercera, Rad. 2018-00154",
        "corte": "Consejo de Estado — Sala Contencioso Administrativa, Sección Tercera",
        "titulo": "Silencio positivo en respuesta a glosa (Art. 57 Ley 1438/2011)",
        "ratio": "Si la EPS no responde la respuesta a glosa del prestador dentro de los 10 días hábiles legales, opera el LEVANTAMIENTO TÁCITO de la objeción. La EPS pierde el derecho a discutir y debe pagar.",
        # 09-12-2026 — P-49 (G-73; Yesid: «R: de acuerdo con las 54»). Quedó: «Quitar la
        # frase literal de las dos hasta tener el texto; se puede seguir nombrando la
        # sentencia sin comillas». Aquí había un `ratio_literal` que nadie verificó (no
        # sale en ninguna búsqueda pública, 01-12-2026): la IA lo recibía entre comillas
        # y el revisor de citas lo daba por bueno. Se quitó, y la entrada queda sin
        # verificar, como la T-313 de 2007.
        "verificada": False,
        "aplica_a": "Defensa cuando la EPS deja vencer el plazo de 10 días tras la respuesta del HUS",
        "keywords": [
            "Consejo de Estado",
            "silencio positivo",
            "Art. 57",
            "levantamiento tácito",
            "Ley 1438",
        ],
    },
    # ─── R52 B: ampliación catálogo de jurisprudencia ──────────────────────
    "SENTENCIA T-024 DE 2009": {
        "nombre": "Sentencia T-024 de 2009",
        "ambito": "Custodia de un menor y restitución por vía de tutela — materia ajena a las glosas",
        "vigente": True,
        "titulo": "Custodia de menor y restitucion por via de tutela",
        "ratio": (
            "Derecho de familia: custodia de una nina e interes superior del menor, en tutela "
            "contra el ICBF. NO trata del pago de servicios de salud ni de obligaciones de las "
            "EPS."
        ),
        "aplica_a": "Ninguna glosa de cuentas medicas — materia ajena",
        "magistrado_ponente": "Rodrigo Escobar Gil",
        "keywords": ["T-024", "custodia", "interes superior del menor"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-744 DE 2009": {
        "nombre": "Sentencia T-744 de 2009",
        "ambito": "Salud de una persona privada de la libertad con enfermedad mental",
        "vigente": True,
        "titulo": "Salud de una persona privada de la libertad con enfermedad mental",
        "ratio": (
            "Acceso a los servicios de salud de un interno con enfermedad mental. Toca el acceso "
            "y la autorizacion, pero NO fija una regla general de autonomia profesional frente a "
            "la auditoria de la EPS: no sirve como fundamento de pertinencia clinica."
        ),
        "aplica_a": "Acceso a servicios de personas privadas de la libertad",
        "magistrado_ponente": "Gabriel Eduardo Mendoza Martelo",
        "keywords": ["T-744", "privados de la libertad", "salud mental"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-940 DE 2009": {
        "nombre": "Sentencia T-940 de 2009",
        "ambito": "Hemodiálisis sin contrato vigente con la IPS — acceso del paciente aunque no haya contrato",
        "vigente": True,
        "titulo": "Hemodialisis sin contrato vigente con la IPS (insuficiencia renal terminal)",
        "ratio": (
            "La EPS-S debe autorizar la hemodialisis en la IPS que la presta aunque no tenga "
            "contrato vigente con ella, y garantizar el tratamiento integral. Es una orden a "
            "favor del PACIENTE. NO trata del pago de facturas a las IPS ni de fragmentacion de "
            "pagos."
        ),
        "aplica_a": "Acceso del paciente a la IPS aunque no haya contrato",
        "magistrado_ponente": "Luis Ernesto Vargas Silva",
        "keywords": ["T-940", "hemodialisis", "sin contrato", "tratamiento integral"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-117 DE 2013": {
        "nombre": "Sentencia T-117 de 2013",
        "ambito": "Tutela contra providencia judicial por defecto fáctico (materia penal) — materia ajena a las glosas",
        "vigente": True,
        "titulo": "Tutela contra providencia judicial por defecto factico (materia penal)",
        "ratio": (
            "Exclusion de una entrevista forense del juicio oral. Es derecho procesal penal y "
            "probatorio. NO trata de continuidad del tratamiento ni de atencion integral en "
            "salud."
        ),
        "aplica_a": "Ninguna glosa de cuentas medicas — materia ajena",
        "magistrado_ponente": "Alexei Julio Estrada",
        "keywords": ["T-117", "defecto factico", "prueba penal"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-307 DE 2017": {
        "nombre": "Sentencia T-307 de 2017",
        "ambito": "Pensión de sobrevivientes de la compañera permanente (Policía Nacional) — materia ajena a las glosas",
        "vigente": True,
        "titulo": "Pension de sobrevivientes de la companera permanente (Policia Nacional)",
        "ratio": (
            "Regimen pensional especial. NO trata de recobros NO PBS ni de flujo de recursos del "
            "sistema de salud."
        ),
        "aplica_a": "Ninguna glosa de cuentas medicas — materia ajena",
        "magistrado_ponente": "Gloria Stella Ortiz Delgado",
        "keywords": ["T-307", "pension de sobrevivientes"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-126 DE 2018": {
        "nombre": "Sentencia T-126 de 2018",
        "ambito": "Tutela contra providencia judicial (violencia sexual en el conflicto armado) — materia ajena a las glosas",
        "vigente": True,
        "titulo": "Tutela contra providencia judicial — violencia sexual en el conflicto armado",
        "ratio": (
            "Acceso a la justicia de una victima de violencia sexual. NO fija ninguna regla sobre "
            "la historia clinica como prueba, ni sobre facturacion o auditoria de cuentas "
            "medicas."
        ),
        "aplica_a": "Ninguna glosa de cuentas medicas — materia ajena",
        "magistrado_ponente": "Cristina Pardo Schlesinger",
        "keywords": ["T-126", "violencia sexual", "acceso a la justicia"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA C-313 DE 2014": {
        "nombre": "Sentencia C-313 de 2014",
        "ambito": "Salud como derecho fundamental autónomo",
        "vigente": True,
        "titulo": "Control previo de constitucionalidad de la Ley Estatutaria de Salud",
        "ratio": (
            "Revision PREVIA y automatica del proyecto que luego fue la Ley 1751 de 2015. El "
            "asunto de fondo si es el derecho fundamental a la salud; el enunciado anterior decia "
            "'Ley Estatutaria 1751 de 2015', que en 2014 aun no existia con ese numero."
        ),
        "aplica_a": "Marco general del derecho fundamental a la salud",
        "magistrado_ponente": "Gabriel Eduardo Mendoza Martelo",
        "keywords": ["C-313", "ley estatutaria", "derecho fundamental a la salud"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    # Ronda 15 (Bug P v2): sentencias específicas que aparecen en producción
    # y el verifier marcaba como inexistentes.
    "SENTENCIA T-705 DE 2017": {
        "nombre": "Sentencia T-705 de 2017",
        "ambito": "Migrantes venezolanos sin afiliación al SGSSS — atención inicial obligatoria",
        "vigente": True,
        "titulo": "Atencion en salud a un menor migrante venezolano",
        "ratio": (
            "Tutela de un menor venezolano contra un instituto departamental de salud. Trata la "
            "atencion del migrante, pero el enunciado anterior la presentaba como regla de "
            "urgencias: revisar el alcance antes de apoyarse en ella."
        ),
        "aplica_a": "Atencion a poblacion migrante",
        "magistrado_ponente": "Jose Fernando Reyes Cuartas",
        "keywords": ["T-705", "migrante", "menor"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-401 DE 1994": {
        "nombre": "Sentencia T-401 de 1994",
        "ambito": "Consentimiento idóneo del paciente frente al cambio de tratamiento",
        "vigente": True,
        "titulo": "Consentimiento idoneo del paciente frente al cambio de tratamiento",
        "ratio": (
            "El medico no puede cambiar unilateralmente el tratamiento sin el consentimiento "
            "idoneo del paciente (caso de dialisis peritoneal). NO trata de contencion mecanica "
            "ni de pacientes psiquiatricos."
        ),
        "aplica_a": "Autonomia del paciente y consentimiento informado",
        "magistrado_ponente": "Eduardo Cifuentes Munoz",
        "keywords": ["T-401", "consentimiento informado", "autonomia del paciente"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-1198 DE 2003": {
        "nombre": "Sentencia T-1198 de 2003",
        "ambito": "Continuidad del servicio de salud e improcedencia de una nueva tutela",
        "vigente": True,
        "titulo": "Continuidad del servicio e improcedencia de una nueva tutela",
        "ratio": (
            "Continuidad en la prestacion del servicio de salud, y por que no procede una segunda "
            "tutela cuando ya hay fallo que ordeno el tratamiento. NO trata del pago a "
            "prestadores ni de solidaridad financiera del sistema."
        ),
        "aplica_a": "Continuidad del tratamiento ya ordenado",
        "magistrado_ponente": "Eduardo Montealegre Lynett",
        "keywords": ["T-1198", "continuidad", "cosa juzgada"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-076 DE 2008": {
        "nombre": "Sentencia T-076 de 2008",
        "ambito": "Derecho al diagnóstico (complicaciones de un procedimiento estético)",
        "vigente": True,
        "titulo": "Derecho al diagnostico (complicaciones de un procedimiento estetico)",
        "ratio": (
            "Derecho a la salud, a la seguridad social y AL DIAGNOSTICO de una afiliada con "
            "complicaciones tras un procedimiento estetico voluntario. NO trata de atencion a "
            "recien nacidos ni de cobertura inmediata del neonato."
        ),
        "aplica_a": "Derecho al diagnostico",
        "magistrado_ponente": "Rodrigo Escobar Gil",
        "keywords": ["T-076", "derecho al diagnostico"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA SU-1023 DE 2001": {
        "nombre": "Sentencia SU-1023 de 2001",
        "ambito": "Mesadas pensionales de una empresa en liquidación obligatoria — materia ajena a las glosas",
        "vigente": True,
        "titulo": "Mesadas pensionales de una empresa en liquidacion obligatoria",
        "ratio": (
            "Cinco tutelas acumuladas de pensionados de una empresa en liquidacion que dejo de "
            "pagar las mesadas. Es materia pensional. NO trata de solidaridad del sistema de "
            "salud ni de financiacion cruzada entre EPS e IPS."
        ),
        "aplica_a": "Ninguna glosa de cuentas medicas — materia ajena",
        "magistrado_ponente": "Jaime Cordoba Trivino",
        "keywords": ["SU-1023", "mesadas pensionales", "liquidacion"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    # ── Ronda 16 (26-jun-2026 — Bug P v3): jurisprudencia que la EPS
    #     SURA/NUEVA EPS/COMPENSAR invocaron y que el verifier marcaba
    #     como inexistente. Las agregamos para que el quality gate las
    #     reconozca y el dictamen pueda responder por nombre.
    "SENTENCIA T-385 DE 2023": {
        "nombre": "Sentencia T-385 de 2023 (Corte Constitucional)",
        "ambito": "Nacionalidad y personalidad jurídica de una niña en riesgo de apatridia — materia ajena a las glosas",
        "vigente": True,
        "titulo": "Nacionalidad y personalidad juridica de una nina en riesgo de apatridia",
        "ratio": (
            "Derechos a la nacionalidad y a la personalidad juridica de una nina nacida en "
            "Venezuela, hija de extranjeros residentes en Colombia. NO trata del derecho a la "
            "salud del paciente complejo ni de la relacion EPS-IPS."
        ),
        "aplica_a": "Ninguna glosa de cuentas medicas — materia ajena",
        "magistrado_ponente": "Jorge Enrique Ibanez Najar",
        "keywords": ["T-385", "nacionalidad", "apatridia"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "SENTENCIA T-970 DE 2014": {
        "nombre": "Sentencia T-970 de 2014 (Corte Constitucional)",
        "ambito": "Cuidados paliativos, sedación terminal y voluntad anticipada",
        "vigente": True,
        "titulo": "Derecho a morir dignamente",
        "ratio": (
            "Derecho fundamental a morir dignamente de una paciente con cancer terminal. "
            "Verificada: el enunciado guardado era correcto."
        ),
        "aplica_a": "Muerte digna y autonomia del paciente terminal",
        "magistrado_ponente": "Luis Ernesto Vargas Silva",
        "keywords": ["T-970", "muerte digna", "paciente terminal"],
        "verificada": "24-08-2026 relatoria Corte Constitucional",
    },
    "AUTO 037 DE 2024": {
        # Corregido el 24-08-2026. El sistema lo describía como «seguimiento a
        # la Sentencia T-553/2024» sobre terapia CAR-T. El Auto existe —se leyó
        # su texto oficial completo— pero no dice una palabra de CAR-T (cero
        # menciones), y la sentencia a la que decía darle seguimiento no
        # existe. Lo que trata de verdad es mucho más útil para cartera.
        "nombre": "Auto 037 de 2024 (Corte Constitucional, Sala Plena)",
        "titulo": (
            "Jurisdicción competente para cobrar ejecutivamente facturas de servicios de salud"
        ),
        "ambito": "Cobro judicial de facturas de la IPS a la entidad pagadora",
        "vigente": True,
        "ratio": (
            "Conflicto de jurisdicciones (expediente CJU-4122): un hospital demandó a "
            "una caja de compensación para que se declarara la deuda por la factura de "
            "una atención inicial de urgencias. La Sala Plena resolvió que es la "
            "jurisdicción ORDINARIA LABORAL la competente para los procesos ejecutivos "
            "en que se pretende el pago de obligaciones derivadas de facturas por "
            "prestación de servicios de salud."
        ),
        "aplica_a": (
            "Cobro judicial de cartera a la entidad pagadora: sirve para saber ante qué "
            "juez se demanda, no como argumento dentro de la respuesta a una glosa."
        ),
        "magistrado_ponente": "Antonio José Lizarazo Ocampo (sustanciador)",
        "verificada": "24-08-2026 relatoria Corte Constitucional",
        "keywords": [
            "Auto 037/2024",
            "conflicto de jurisdicciones",
            "proceso ejecutivo",
            "cobro de facturas",
            "jurisdicción laboral",
        ],
    },
    "AUTO 116 DE 2024": {
        # Corregido el 24-08-2026. El sistema lo describía como un auto de
        # «sostenibilidad fiscal del SGSSS y giros directos de ADRES a IPS
        # públicas», y lo ofrecía como «soporte fuerte» para glosas de EPS
        # intervenidas. Se leyó su texto oficial: CERO menciones de ADRES, cero
        # de giro directo, cero de sostenibilidad. Nada de eso está ahí.
        "nombre": "Auto 116 de 2024 (Corte Constitucional, Sala Plena)",
        "titulo": (
            "Jurisdicción competente cuando se demanda un acto administrativo de "
            "una entidad pública"
        ),
        "ambito": "Conflicto de jurisdicciones — nulidad y restablecimiento del derecho",
        "vigente": True,
        "ratio": (
            "Conflicto de jurisdicciones (expediente CJU-4747) entre un juzgado "
            "administrativo y uno laboral. Una EPS demandó las resoluciones con que "
            "Colpensiones le ordenó reintegrar subsidios de incapacidades posteriores "
            "al día 540. La Sala Plena resolvió que corresponde a la jurisdicción "
            "CONTENCIOSO ADMINISTRATIVA conocer de actos sujetos al derecho "
            "administrativo cuando está involucrada una entidad pública."
        ),
        "aplica_a": (
            "Define ante qué juez se demanda un acto administrativo. No es argumento "
            "para responder una glosa."
        ),
        "magistrado_ponente": "Natalia Ángel Cabo",
        "verificada": "24-08-2026 relatoria Corte Constitucional",
        "keywords": [
            "Auto 116/2024",
            "conflicto de jurisdicciones",
            "nulidad y restablecimiento",
            "incapacidades posteriores al día 540",
        ],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  ACUERDOS ESPECIALES (SANIDAD MILITAR)
# ═══════════════════════════════════════════════════════════════════

ACUERDOS = {
    # ── Cargadas el 25-08-2026 ──────────────────────────────────────────
    # Los prompts del motor ya le ofrecian estas normas a la IA, pero no
    # estaban en el corpus con que se revisan las citas. Resultado: la IA las
    # citaba (porque se lo pedimos) y el revisor las marcaba en rojo como
    # "norma inexistente" sobre un dictamen que podia estar bien. Verificadas
    # una por una contra fuente oficial antes de cargarlas.
    "ACUERDO 080 DE 2022 CSSMP": {
        "nombre": "Acuerdo 080 de 2022 (Consejo Superior de Salud de las FF.MM. y de Policia)",
        "titulo": "Gestion farmaceutica del Subsistema de Salud de las Fuerzas Militares",
        "ambito": "Sanidad Militar y de Policia — medicamentos cubiertos",
        "vigente": True,
        "notas": (
            "Es la lista oficial de medicamentos cubiertos del subsistema (el MUMT) y las reglas "
            "de dispensacion. Se cita en glosas de medicamentos de Dispensario y Sanidad Militar."
        ),
        "verificada": "25-08-2026 fuente oficial",
        "keywords": ["sanidad militar", "MUMT", "gestion farmaceutica", "CSSMP"],
    },
    "ACUERDO 002 DE 2001 CSSFFMM": {
        "nombre": "Acuerdo 002 del 27-04-2001 Consejo Superior de Salud FF.MM.",
        "titulo": "Régimen de atención y remuneración a IPS prestadoras",
        "ambito": "Sanidad Militar — tarifas contractuales",
        "vigente": True,
        "notas": "Establece que la remuneración a las IPS que atienden población FF.MM. se rige íntegramente por las tarifas consignadas en los contratos interadministrativos.",
        "keywords": ["Acuerdo 002", "FF.MM.", "sanidad militar", "tarifas contractuales"],
    },
    # Ronda 14 (25-jun-2026, Bug P): el verifier marcaba como
    # "NORMA_INEXISTENTE" las siguientes normas que SÍ existen en el
    # ordenamiento jurídico colombiano. Las agregamos al corpus para que
    # el quality gate deje de generar falsos positivos en dictámenes
    # legítimos.
    "ACUERDO 256 DE 2001": {
        "nombre": "Acuerdo 256 de 2001 (Consejo Nacional de Seguridad Social en Salud — CNSSS)",
        "titulo": "Mecanismo de actualización de tarifas SOAT (anualidad fiscal)",
        "ambito": "Tarifas SOAT — cambio de manual al inicio de cada vigencia",
        "vigente": True,
        "notas": "Regula el ajuste anual del Manual Tarifario SOAT y la aplicación temporal de los nuevos valores al 1 de enero de cada año.",
        "keywords": ["Acuerdo 256", "SOAT", "anualidad fiscal", "actualización tarifas"],
    },
    "ACUERDO 029 DE 2011": {
        "nombre": "Acuerdo 029 de 2011 (CRES)",
        "titulo": "Plan Obligatorio de Salud — actualización integral",
        "ambito": "Cobertura PBS (derogado parcialmente por Resolución 5267/2017)",
        "vigente": False,
        "reemplazado_por": "Resolución 5267 de 2017 (luego Resolución 2292 de 2021)",
        "notas": "Norma de transición — el contenido fue subrogado pero algunas EPS aún la invocan en glosas. Cuando la EPS la cite, contrarrestar con la norma vigente del PBS.",
        "keywords": ["Acuerdo 029", "POS", "PBS", "CRES", "derogado"],
    },
    # 24-11-2026: del escaneo firmado que subió Yesid ese día
    # (ACUERDO_03_DE_2018_UNIDAD_DE_QUEMADOS.pdf, 5 hojas, los 8 artículos). El
    # escrito de la Unidad de Quemados (HUS0000574344, PROTEGER) lo cita, y el
    # revisor lo marcaba «sin verificar»: la factura salió con 57 % de confianza y
    # el piloto automático pedía intervenir. La clave «003» sirve también para el
    # «Acuerdo 03» (`citation_verifier._buscar_clave_norma`).
    "ACUERDO 003 DE 2018": {
        "nombre": "Acuerdo 03 de febrero 14 de 2018 (Junta Directiva de la ESE HUS)",
        "titulo": "Por el cual se actualizan las tarifas de la ESE Hospital Universitario de Santander",
        "ambito": (
            "Tarifas de la ESE HUS: SOAT vigente o tarifas institucionales; la Unidad de "
            "Quemados a SOAT vigente más el 15 %; SOAT en tránsito, catástrofes y atención "
            "inicial de urgencias; ajuste anual con el SMLMV"
        ),
        "vigente": True,
        "verificada": "24-11-2026, escaneo del acto firmado (los 8 artículos)",
        "ultimo_articulo": 8,
        "ultimo_articulo_fuente": (
            "escaneo del acto firmado: «ARTICULO OCTAVO: El presente Acuerdo entra en "
            "vigencia a partir de su expedición…» (cargado el 24-11-2026)"
        ),
        "articulos_completos": True,
        "articulos": {
            "1": {
                "titulo": "Adopción de las tarifas (con la Unidad de Quemados)",
                "texto": (
                    "Adoptar las tarifas de la Empresa Social del Estado, Hospital "
                    "Universitario de Santander, teniendo en cuenta el Portafolio de servicios, "
                    "de la siguiente manera: ENTIDADES RESPONSABLES DE PAGO: 1. Decreto 2423 de "
                    "1996 - SOAT Vigente (Compilado en el Decreto 780 de 2016 del Ministerio de "
                    "Salud y protección social - Anexo técnico 1), con un máximo descuento del "
                    "15%, de acuerdo a negociación. 2. Tarifas institucionales ESE HUS. "
                    "Parágrafo Primero: Los servicios de la Unidad de Quemados serán facturados "
                    "a la tarifa establecida en el Decreto 2423 de 1996 (SOAT) (Compilado en el "
                    "Decreto 780 de 2016 del Ministerio de Salud y protección social, Título 3, "
                    "Capítulo 6, Anexo técnico 1.) vigente, más el 15%. Parágrafo Segundo: Se "
                    "generará un listado propio de tarifas de medicamentos, dispositivos "
                    "médicos e insumos, garantizando unos márgenes razonables para la ESE HUS, "
                    "que se actualizará cuando se presenten variaciones en los precios de "
                    "compra y/o cambios en la normatividad vigente, mediante Acto "
                    "administrativo suscrito por la Gerencia. Parágrafo Tercero: Las tarifas "
                    "del material de osteosíntesis se definirán de acuerdo al precio de compra "
                    "más un porcentaje de incremento, que garantice márgenes razonables para "
                    "la ESE HUS, y que sean competitivas en el mercado."
                ),
                "aplicacion": (
                    "La Unidad de Quemados, a SOAT vigente más el 15 %; los insumos y la "
                    "osteosíntesis, por acto de la Gerencia o precio de compra"
                ),
                "keywords": ["unidad de quemados", "15%", "parágrafo primero", "insumos"],
            },
            "2": {
                "titulo": "Tarifas institucionales propias",
                "texto": (
                    "Para aquellos procedimientos que no se encuentren en los manuales "
                    "tarifarios, que por motivos de las nuevas tecnologías, los costos sean "
                    "superiores a los valores establecidos en los manuales tarifarios vigentes, "
                    "la ESE HUS establecerá TARIFAS INSTITUCIONALES propias, mediante acto "
                    "administrativo suscrito por la Gerencia, tomando como base los estudios de "
                    "costos unitarios que se adelanten por el área de Costos de la Entidad, y "
                    "el análisis del mercado."
                ),
                "aplicacion": "Tarifas institucionales por acto de la Gerencia",
                "keywords": ["tarifas institucionales", "costos unitarios"],
            },
            "3": {
                "titulo": "SOAT en tránsito, catástrofes y atención inicial de urgencias",
                "texto": (
                    "Las tarifas descritas en el artículo primero del presente acuerdo, no "
                    "serán aplicadas en los casos de atenciones originadas por accidentes de "
                    "tránsito, desastres naturales, atentados terroristas y los demás eventos "
                    "catastróficos, así como también en la atención inicial de urgencias de "
                    "otra naturaleza, las cuales serán facturadas a las tarifas establecidas en "
                    "el Decreto 2423 de 1996 (SOAT) vigente (Compilado en el Decreto 780 de 2016 "
                    "del Ministerio de Salud y protección social, Título 3, Capítulo 6, Anexo "
                    "técnico 1)."
                ),
                "aplicacion": "En tránsito y en la atención inicial de urgencias, el SOAT vigente",
                "keywords": ["atención inicial de urgencias", "accidente de tránsito"],
            },
            "4": {
                "titulo": "Ajuste anual",
                "texto": (
                    "Las Tarifas institucionales serán ajustadas anualmente de acuerdo al "
                    "incremento del SMLMV (Salario mínimo legal mensual vigente), con base en lo "
                    "establecido en el Decreto 2423 de 1996 (Compilado en el Decreto 780 de 2016 "
                    "del Ministerio de Salud y protección social, Título 3, Capítulo 6, Anexo "
                    "técnico 1), a excepción de las tarifas de medicamentos, dispositivos "
                    "médicos e insumos, que se actualizarán de acuerdo a las variaciones en los "
                    "precios de compra."
                ),
                "aplicacion": "Ajuste anual con el salario mínimo; los insumos, por precio de compra",
                "keywords": ["ajuste anual", "SMLMV", "precios de compra"],
            },
            "5": {
                "titulo": "Cuotas de recuperación",
                "texto": (
                    "Cuotas de recuperación. Son los dineros que debe pagar el usuario "
                    "directamente a las instituciones prestadoras de servicios de salud en los "
                    "siguientes casos: (numerales 1 a 5, según el nivel del SISBEN y la "
                    "afiliación)."
                ),
                "aplicacion": "Cuotas de recuperación",
                "keywords": ["cuotas de recuperación"],
            },
            "6": {
                "titulo": "Cumplimiento de la normatividad",
                "texto": (
                    "La ESE HUS dará cumplimiento a lo definido en la normatividad vigente en "
                    "lo relacionado con tarifas y realizará las actualizaciones que se "
                    "requieran de acuerdo a los cambios que se presenten en la misma."
                ),
                "aplicacion": "Actualización por cambios normativos",
                "keywords": ["normatividad vigente"],
            },
            "7": {
                "titulo": "Implementación por la Gerencia",
                "texto": (
                    "La Gerencia de la Empresa Social del Estado, Hospital Universitario de "
                    "Santander, establecerá e implementará los procesos administrativos "
                    "necesarios para la aplicación de las presentes tarifas, así como los "
                    "estudios de mercado que correspondan y que permitan mayor competitividad "
                    "en el mismo."
                ),
                "aplicacion": "Implementación",
                "keywords": ["gerencia"],
            },
            "8": {
                "titulo": "Vigencia",
                "texto": (
                    "El presente Acuerdo entra en vigencia a partir de su expedición, y deroga "
                    "todas las disposiciones que le sean contrarias."
                ),
                "aplicacion": "Vigencia",
                "keywords": ["vigencia"],
            },
        },
        "keywords": [
            "acuerdo 03",
            "acuerdo 003",
            "junta directiva",
            "tarifas institucionales",
            "unidad de quemados",
            "15%",
            "SMLMV",
        ],
    },
}


# ═══════════════════════════════════════════════════════════════════
#  EL ÚLTIMO ARTÍCULO DE CADA NORMA (05-10-2026)
# ═══════════════════════════════════════════════════════════════════
#
# Aprobado por Yesid el 01-10-2026, después de la batería de la IA. En el caso
# B14 la entidad citó «el artículo 450 de la Ley 1438 de 2011», y ninguno de
# los tres escritos dijo que no existe: el motor no lo podía afirmar, porque de
# esa ley solo tiene cargado el texto de 6 artículos. Para saber que un número
# NO existe no hace falta el texto de cada artículo: basta saber cuál es el
# último.
#
# DE DÓNDE SALE CADA NÚMERO. Del texto oficial de la Secretaría del Senado
# (basedoc), consultado el 05-10-2026, recorriendo todas las páginas de cada
# norma y leyendo los encabezados propios de sus artículos —no los números que
# el texto cita de otras normas—. Al lado va el encabezado del último, tal como
# lo trae esa página, para que cualquiera lo compruebe.
#
# FUERA A PROPÓSITO:
# - la Ley 1755 de 2015: tiene dos artículos, pero el 1.º sustituye los
#   artículos 13 a 33 del CPACA, y quien cita «el artículo 14 de la Ley 1755»
#   habla del CPACA;
# - las que esa página no tiene: Ley 91 de 1989, Ley 23 de 1981 y Decretos
#   4747 de 2007, 2423 de 1996 y 3752 de 2003. De esas no se afirma nada.
_SENADO_BASEDOC = "http://www.secretariasenado.gov.co/senado/basedoc/"
ULTIMO_ARTICULO: dict[str, tuple[int, str, str]] = {
    # clave del corpus: (último artículo, su encabezado, página del Senado)
    "LEY 100 DE 1993": (289, "ARTÍCULO 289. VIGENCIA Y DEROGATORIAS.", "ley_0100_1993.html"),
    "LEY 1438 DE 2011": (145, "ARTÍCULO 145. VIGENCIA Y DEROGATORIAS.", "ley_1438_2011.html"),
    "LEY 1122 DE 2007": (46, "ARTÍCULO 46. VIGENCIA Y DEROGATORIAS.", "ley_1122_2007.html"),
    "LEY 1751 DE 2015": (26, "ARTÍCULO 26. VIGENCIA Y DEROGATORIAS.", "ley_1751_2015.html"),
    "LEY 715 DE 2001": (113, "ARTÍCULO 113. VIGENCIA Y DEROGATORIAS.", "ley_0715_2001.html"),
    "LEY 1709 DE 2014": (107, "ARTÍCULO 107. VIGENCIAS Y DEROGATORIAS.", "ley_1709_2014.html"),
    "LEY 1562 DE 2012": (33, "ARTÍCULO 33. VIGENCIA Y DEROGATORIAS.", "ley_1562_2012.html"),
    "LEY 776 DE 2002": (23, "ARTÍCULO 23. VIGENCIA.", "ley_0776_2002.html"),
    "LEY 1164 DE 2007": (39, "ARTÍCULO 39. LA VIGENCIA.", "ley_1164_2007.html"),
    "LEY 1437 DE 2011 (CPACA)": (309, "ARTÍCULO 309. DEROGACIONES.", "ley_1437_2011.html"),
    "LEY 1616 DE 2013": (44, "ARTÍCULO 44. VIGENCIA Y DEROGATORIAS.", "ley_1616_2013.html"),
    "LEY 1618 DE 2013": (32, "ARTÍCULO 32. VIGENCIA.", "ley_1618_2013.html"),
    "LEY 1581 DE 2012": (30, "ARTÍCULO 30. VIGENCIA.", "ley_1581_2012.html"),
    "DECRETO 1795 DE 2000": (59, "ARTICULO 59. VIGENCIA.", "decreto_1795_2000.html"),
    "DECRETO 1295 DE 1994": (98, "ARTICULO 98. DEROGATORIAS.", "decreto_1295_1994.html"),
}
for _clave, (_ultimo, _encabezado, _pagina) in ULTIMO_ARTICULO.items():
    _norma = LEYES.get(_clave) or DECRETOS.get(_clave)
    if _norma is not None:
        _norma["ultimo_articulo"] = _ultimo
        _norma["ultimo_articulo_fuente"] = (
            f"Secretaría del Senado, {_SENADO_BASEDOC}{_pagina}: «{_encabezado}» "
            "(consultada el 05-10-2026)"
        )


# ═══════════════════════════════════════════════════════════════════
#  LOS TÍTULOS DE LOS ARTÍCULOS (14-10-2026)
# ═══════════════════════════════════════════════════════════════════
#
# Batería b5dd0fd1, H04. Dos escritos le atribuyeron al art. 12 de la Ley 1562
# («reafirma el derecho a la atención integral») y al art. 12 de la Ley 100 («el
# reembolso de servicios médicos») lo que no dicen: el primero es el «OBJETO DEL
# FONDO DE RIESGOS LABORALES» y el segundo, los «RÉGIMENES DEL SISTEMA GENERAL
# DE PENSIONES». El revisor solo podía decir «no verificable». Con el título
# oficial le dice al auditor de qué trata el artículo, para que lo compruebe.
#
# Van en un campo APARTE («titulos_articulos»), nunca en «articulos»: un título
# no es el texto del artículo. Puesto allá, el artículo pasaría por «cargado», se
# le daría a la IA como texto literal y el revisor lo usaría para comparar citas.
# Fuente: app/data/titulos_articulos_senado.json (Secretaría del Senado, basedoc,
# consultado el 14-10-2026). El motor no juzga si la paráfrasis «trata de otra
# cosa»: comparar una frase con un título da falsos positivos.
def _cargar_titulos_de_los_articulos() -> None:
    import json
    from pathlib import Path

    ruta = Path(__file__).resolve().parent.parent / "data" / "titulos_articulos_senado.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — sin el archivo, el aviso sale como antes
        return
    for clave, norma_titulos in (datos.get("normas") or {}).items():
        norma = LEYES.get(clave) or DECRETOS.get(clave)
        if norma is None:
            continue
        norma["titulos_articulos"] = dict(norma_titulos.get("titulos") or {})
        # 14-10-2026 (revisión en contra, R-H04-b): la fuente era siempre la
        # primera página de la ley, aunque el título estuviera en otra de las
        # siete de la Ley 100 (el art. 153 está en la _pr003): el número no se
        # podía rastrear hasta su página. Ahora, la página de cada artículo.
        norma["titulos_articulos_pagina"] = dict(norma_titulos.get("pagina_de_cada_articulo") or {})
        norma["titulos_articulos_consultado"] = str(datos.get("consultado", ""))
        norma["titulos_articulos_fuente"] = (
            f"Secretaría del Senado, {(norma_titulos.get('paginas') or [''])[0]}, "
            f"consultada el {datos.get('consultado', '')}"
        )


_cargar_titulos_de_los_articulos()


# ═══════════════════════════════════════════════════════════════════
#  DE QUÉ TRATA LA NORMA ENTERA (28-10-2026)
# ═══════════════════════════════════════════════════════════════════
#
# Prueba a mano de Yesid del 28-10, caso 3. El escrito dijo que la Resolución
# 2284 de 2023 «RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD» y
# el revisor de citas contestó «0 hallazgos»: solo sabía comparar lo que se le
# atribuye a un ARTÍCULO con el texto de ese artículo, y de la 2284 tenía uno.
#
# Ahora tiene, como dato, el texto oficial de la norma entera
# (app/data/materias_de_las_normas.json, del normograma de la Supersalud), en un
# campo aparte —«materias_verificadas»—, nunca en «articulos»: no se le da a la
# IA ni se usa para comparar citas entre comillas. Con él, el revisor mira si lo
# que el escrito le atribuye a la norma entera está en ella
# (`citation_verifier._verificar_materias_de_la_norma`).
def _cargar_materias_de_las_normas() -> None:
    import json
    from pathlib import Path

    ruta = Path(__file__).resolve().parent.parent / "data" / "materias_de_las_normas.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — sin el archivo, el revisor no compara (como antes)
        return
    for clave, materias in (datos.get("normas") or {}).items():
        norma = next(
            (g[clave] for g in (LEYES, DECRETOS, RESOLUCIONES, CIRCULARES, ACUERDOS) if clave in g),
            None,
        )
        if norma is None or not str(materias.get("texto") or "").strip():
            continue
        norma["materias_verificadas"] = {
            "texto": str(materias["texto"]),
            "temas": list(materias.get("temas") or []),
            "alcance": str(materias.get("alcance") or ""),
            "fuente": str(materias.get("fuente") or ""),
            "consultado": str(datos.get("consultado") or ""),
            # Lo que el texto no dice y la IA le atribuye (28-10-2026): grupos de
            # raíces, en minúscula y sin tildes (`citation_verifier`).
            "no_dice": [
                [str(r) for r in grupo]
                for grupo in ((materias.get("lo_que_no_dice") or {}).get("raices") or [])
                if grupo
            ],
        }


_cargar_materias_de_las_normas()


# ═══════════════════════════════════════════════════════════════════
#  ÍNDICE UNIFICADO (para búsquedas)
# ═══════════════════════════════════════════════════════════════════

_TODAS_LAS_NORMAS = {
    **LEYES,
    **DECRETOS,
    **RESOLUCIONES,
    **CIRCULARES,
    **CODIGOS,
    **JURISPRUDENCIA,
    **ACUERDOS,
}


# ── EL ESTADO DE UNA NORMA, COMO DATO (01-12-2026, Fase 0 del plan de normativa) ──
#
# El catálogo solo sabía «vigente sí o no». La Circular 030 de 2013 está suspendida
# hasta el 28-02-2027 (Circular Conjunta 34 de 2026), la Res. 1732 de 2026 la revocó la
# 2080 y el Decreto 4747 de 2007 quedó compilado en el 780: tres cosas distintas que
# antes no tenían dónde anotarse. Se leen de los campos de la ficha, sin reglas de texto
# (MG-36, docs/PLAN_NORMATIVA_DEL_MOTOR.md):
#   - «suspendida»: `estado`, `suspendida_desde`, `suspendida_hasta`, `suspendida_por`.
#     Pasada la fecha vuelve a regir sola: el dato no se queda viejo.
#   - «derogada» o «revocada»: `vigente: False`, `derogada_desde`, `derogada_por`;
#     `estado: "revocada"` cuando la sacó una revocatoria.
#   - «compilada»: `estado`, `compilada_en`. Su `vigente` no cambia: qué se cita en su
#     lugar lo decide Jurídica (P-285).
ESTADOS_DE_NORMA = ("vigente", "derogada", "revocada", "suspendida", "compilada", "sin_dato")


def _fecha_del_catalogo(valor: object) -> date | None:
    """«2027-02-28» → date; cualquier otra cosa → None."""
    try:
        return date.fromisoformat(str(valor or "")[:10])
    except ValueError:
        return None


def estado_de_la_norma(ficha: dict | None, hoy: date | None = None) -> dict:
    """En qué estado está una norma del catálogo, leído de su ficha.

    Devuelve {"estado", "desde", "hasta", "por", "en"}: `estado` es uno de
    ESTADOS_DE_NORMA, las fechas son `date` o None y `por`/`en` dicen quién la
    suspendió, derogó o revocó y dónde quedó compilada.
    """
    from app.core.tz import ahora_bogota

    ficha = ficha or {}
    hoy = hoy or ahora_bogota().date()
    salida = {"estado": "sin_dato", "desde": None, "hasta": None, "por": "", "en": ""}
    marcado = str(ficha.get("estado") or "").strip().lower()
    if ficha.get("vigente") is False:
        salida.update(
            estado="revocada" if marcado == "revocada" else "derogada",
            desde=_fecha_del_catalogo(ficha.get("derogada_desde")),
            por=str(ficha.get("derogada_por") or ""),
        )
        return salida
    if marcado == "suspendida":
        hasta = _fecha_del_catalogo(ficha.get("suspendida_hasta"))
        if hasta is None or hoy <= hasta:
            salida.update(
                estado="suspendida",
                desde=_fecha_del_catalogo(ficha.get("suspendida_desde")),
                hasta=hasta,
                por=str(ficha.get("suspendida_por") or ""),
            )
            return salida
    if marcado == "compilada":
        salida.update(estado="compilada", en=str(ficha.get("compilada_en") or ""))
        return salida
    if ficha.get("vigente") is True:
        salida["estado"] = "vigente"
    return salida


def rige_el_dia(ficha: dict | None, dia: object = None) -> bool:
    """¿La norma regía el día de la atención? (Fase 1 del plan de normativa, MG-36.)

    Sirve para no darle a la IA una norma que ese día no regía: la derogada antes
    (la regla del revisor de citas, decisión de Yesid del 05-10) o la que todavía
    no se aplicaba a lo prestado (`rige_desde`, que solo llevan las fichas cuya
    norma dice desde qué fecha se aplica a la atención, como los planes de
    beneficios). Sin día se mira hoy, como con el contrato (`get_contrato`). Lo
    que la ficha no dice no se adivina: la norma se da por vigente.
    """
    from app.core.tz import ahora_bogota

    ficha = ficha or {}
    if isinstance(dia, datetime):
        dia = dia.date()
    elif not isinstance(dia, date):
        dia = _fecha_del_catalogo(dia)
    dia = dia or ahora_bogota().date()
    desde = _fecha_del_catalogo(ficha.get("rige_desde"))
    if desde is not None and dia < desde:
        return False
    if ficha.get("vigente") is False:
        derogada = _fecha_del_catalogo(ficha.get("derogada_desde"))
        return derogada is not None and dia < derogada
    return True


def articulos_para_la_familia(articulos: list, codigo_glosa: str, primero: object = ()) -> list:
    """Los artículos de una norma que se le dan a la IA en una glosa de esa familia.

    Si la ficha dice para qué familias sirve cada artículo (`familias`), van solo
    los de la familia del código, y primero el propio de la familia que el general
    (el que sirve para menos familias). Si la ficha no lo dice, van todos, en su
    orden: así se comportaba el motor antes de la Fase 1 (MG-36).

    `primero` son los artículos que otra regla ya dice que vienen al caso, como el
    art. 5 de la Res. 2284 cuando la glosa habla de radicación: van adelante.
    """
    pares = list(articulos)
    if not any(isinstance(v, dict) and v.get("familias") for _, v in pares):
        return pares
    familia = (codigo_glosa or "")[:2].upper()
    adelante = {str(a) for a in (primero or ())}
    primeros = [(k, v) for k, v in pares if str(k) in adelante]
    propios = [
        (k, v) for k, v in pares if str(k) not in adelante and familia in (v.get("familias") or ())
    ]
    return primeros + sorted(propios, key=lambda kv: len(kv[1].get("familias") or ()))


def _normalizar(texto: str) -> str:
    """Elimina acentos, pasa a minúsculas para búsqueda."""
    if not texto:
        return ""
    s = unicodedata.normalize("NFD", texto)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.lower().strip()


def consultar_normativa(pregunta: str, limite: int = 5) -> List[dict]:
    """Busca normas que respondan la pregunta del usuario.

    Estrategia:
      1. Detecta si pregunta por norma específica (ej. "Art. 57 Ley 1438") → retorno directo.
      2. Si no, puntúa cada norma por coincidencia de keywords y texto.
      3. Retorna top N normas ordenadas por relevancia.

    Returns: lista de dicts con {norma, articulo, titulo, texto, keywords_match}
    """
    if not pregunta or not pregunta.strip():
        return []

    q = _normalizar(pregunta)

    # 1) Detección de norma específica por número
    # Ej: "ley 1438", "art 57 ley 1438", "resolución 2284", "decreto 4747"
    patrones_directos = [
        (r"(?:art[íi]culo|art\.?)\s*(\d+)\s+(?:de\s+la\s+)?ley\s+(\d+)", "LEY {1} DE {0}", "{0}"),
        (r"ley\s+(\d+)\s*(?:de\s+)?(\d{4})?", "LEY {0} DE {1}", None),
        (r"resoluci[oó]n\s+(\d+)\s*(?:de\s+)?(\d{4})?", "RESOLUCION {0} DE {1}", None),
        (r"decreto\s+(\d+)\s*(?:de\s+)?(\d{4})?", "DECRETO {0} DE {1}", None),
        (r"circular\s+(\d+)\s*(?:de\s+)?(\d{4})?", "CIRCULAR {0} DE {1}", None),
        (r"sentencia\s+t[-\s]?(\d+)\s*(?:de\s+)?(\d{4})?", "SENTENCIA T-{0} DE {1}", None),
    ]

    resultados_directos: List[dict] = []
    for pat, plantilla, articulo_grupo in patrones_directos:
        m = re.search(pat, q)
        if not m:
            continue
        grupos = m.groups()
        try:
            # Intenta match exacto; si falta año, busca por prefijo
            if grupos[-1]:  # hay año
                clave = plantilla.format(*grupos)
                for k in _TODAS_LAS_NORMAS:
                    if _normalizar(k) == _normalizar(clave):
                        norma = _TODAS_LAS_NORMAS[k]
                        resp = {
                            "norma": norma["nombre"],
                            "tipo": norma.get("ambito", ""),
                            "titulo": norma.get("titulo", ""),
                            "texto": norma.get("texto", ""),
                            "match_directo": True,
                        }
                        # Si preguntó por artículo específico
                        if articulo_grupo is not None and "articulos" in norma:
                            art_num = articulo_grupo.format(*grupos)
                            if art_num in norma["articulos"]:
                                art = norma["articulos"][art_num]
                                resp["articulo"] = art_num
                                resp["titulo"] = art["titulo"]
                                resp["texto"] = art["texto"]
                                resp["aplicacion"] = art.get("aplicacion", "")
                        resultados_directos.append(resp)
                        break
            else:  # sin año, match parcial por prefijo
                prefijo = plantilla.split(" ")[0] + " " + grupos[0] + " "
                for k, norma in _TODAS_LAS_NORMAS.items():
                    if _normalizar(k).startswith(_normalizar(prefijo)):
                        resultados_directos.append(
                            {
                                "norma": norma["nombre"],
                                "tipo": norma.get("ambito", ""),
                                "titulo": norma.get("titulo", ""),
                                "texto": norma.get("texto", ""),
                                "match_directo": True,
                            }
                        )
                        break
        except (IndexError, KeyError):
            continue  # adorno: un renglón del catálogo mal armado se salta

    if resultados_directos:
        return resultados_directos[:limite]

    # 2) Búsqueda por keywords (ranking)
    scored: List[tuple] = []
    terminos = [t for t in q.split() if len(t) > 2]

    for clave, norma in _TODAS_LAS_NORMAS.items():
        score = 0
        # keywords de la norma
        keywords_norma = [_normalizar(k) for k in norma.get("keywords", [])]
        for t in terminos:
            for kw in keywords_norma:
                if t in kw or kw in t:
                    score += 3
        # coincidencia en título/texto general
        texto_norma = _normalizar(
            " ".join(
                [
                    norma.get("titulo", ""),
                    norma.get("ambito", ""),
                    norma.get("texto", ""),
                ]
            )
        )
        for t in terminos:
            if t in texto_norma:
                score += 1
        # artículos internos
        for art_num, art in norma.get("articulos", {}).items():
            art_text = _normalizar(
                " ".join(
                    [
                        art.get("titulo", ""),
                        art.get("texto", ""),
                        art.get("aplicacion", ""),
                        " ".join(art.get("keywords", [])),
                    ]
                )
            )
            art_score = 0
            for t in terminos:
                if t in art_text:
                    art_score += 2
            if art_score > 0:
                scored.append(
                    (
                        art_score + score,
                        {
                            "norma": norma["nombre"],
                            "articulo": art_num,
                            "titulo": art["titulo"],
                            "texto": art["texto"],
                            "aplicacion": art.get("aplicacion", ""),
                        },
                    )
                )
        if score > 0:
            scored.append(
                (
                    score,
                    {
                        "norma": norma["nombre"],
                        "tipo": norma.get("ambito", ""),
                        "titulo": norma.get("titulo", ""),
                        "texto": norma.get("texto", ""),
                    },
                )
            )

    scored.sort(key=lambda x: x[0], reverse=True)
    return [r[1] for r in scored[:limite]]


def listar_todas_las_normas() -> List[dict]:
    """Retorna resumen de todas las normas indexadas."""
    return [
        {
            "clave": k,
            "nombre": v["nombre"],
            "tipo": v.get("ambito", ""),
            "titulo": v.get("titulo", ""),
            "vigente": v.get("vigente", True),
            "num_articulos": len(v.get("articulos", {})),
        }
        for k, v in _TODAS_LAS_NORMAS.items()
    ]


def normas_relevantes_para_codigo(codigo_glosa: str) -> List[str]:
    """Para un código de glosa (TA0801, FA0202, etc.), retorna las claves de
    normas más relevantes a citar en el argumento.
    """
    prefijo = (codigo_glosa or "")[:2].upper()
    mapping = {
        # 13-11-2026 (batería «al límite», séptima corrida): sin la Ley 100, como
        # la FA desde el 14-10. Su bloque literal le daba a la glosa de tarifa el
        # art. 177 (la definición de EPS); la IA lo citaba y la red del art. 177
        # (`glosa_service._neutralizar_art_177_relleno`), que en una glosa de
        # tarifa lo quita, lo cambiaba por el régimen tarifario. Los rastros de ese
        # cambio salieron en 6 de los 16 escritos de la corrida, todos en la
        # sección de tarifa. No se le entrega a la IA lo que el motor le va a quitar.
        "TA": [
            "CODIGO CIVIL - ARTICULO 1602",
            "CODIGO DE COMERCIO - ARTICULO 871",
            "CIRCULAR 047 DE 2025",
            "RESOLUCION 054 DE 2026",
            "RESOLUCION 124 DE 2026",
        ],
        # 28-10-2026: sin la Circular 030 de 2013, que es de aclaración de
        # cartera y no de soportes (ver su ficha).
        "SO": [
            "RESOLUCION 1995 DE 1999",
            "RESOLUCION 866 DE 2021",
            "RESOLUCION 2284 DE 2023",
        ],
        # T-1025/2002 se retiro el 24-08-2026: verificada contra la relatoria de la
        # Corte, trata de consentimiento informado en cirugia de asignacion de sexo,
        # no de urgencias. El anclaje correcto de urgencias es el Art. 168 de la
        # Ley 100 («su prestacion no requiere contrato ni orden previa»).
        # 25-08-2026: este comentario decia ademas «y el Art. 20 del Decreto
        # 4747» — el Art. 20 es el del RIPS. Corregido contra la fuente.
        # 01-12-2026 (Fase 1, MG-36): la Res. 2335 de 2023, que es la que hoy fija el
        # trámite de la autorización: sus arts. 8 y 9 dicen que si la entidad no
        # contesta a tiempo no puede glosar por «servicio no autorizado». Llega desde
        # el 01-02-2025 (`rige_desde`, grupo 1); antes regía la Res. 3047 de 2008.
        "AU": ["LEY 100 DE 1993", "DECRETO 4747 DE 2007", "RESOLUCION 2335 DE 2023"],
        # 05-10-2026: el plan de beneficios de 2026 (Res. 2765 de 2025), no el
        # de 2017, derogado desde 2018.
        # 01-12-2026 (Fase 1, MG-36): y el de 2025 (Res. 2718 de 2024). La IA recibe
        # el del año de la atención (`rige_el_dia`), como ya se lo dice el prompt.
        "CO": [
            "LEY 1751 DE 2015",
            "RESOLUCION 2765 DE 2025",
            "RESOLUCION 2718 DE 2024",
            "SENTENCIA T-760 DE 2008",
        ],
        "CL": [
            "LEY 1751 DE 2015",
            # T-478/1995 se retiro el 24-08-2026: verificada, trata de seguridad
            # social de personas con discapacidad psiquica, no de autonomia medica.
            # El anclaje correcto es el Art. 17 de la Ley 1751, que ya estaba aqui.
            "SENTENCIA T-171 DE 2018",
            "RESOLUCION 1995 DE 1999",
        ],
        "PE": ["LEY 1751 DE 2015", "SENTENCIA T-171 DE 2018", "RESOLUCION 1995 DE 1999"],
        # 14-10-2026 (batería b5dd0fd1, H15): sin la Ley 100. El bloque literal le
        # daba a toda glosa FA el art. 177 (la definición de EPS) y, si se quitaba
        # ese, entraba el 178; ninguno viene al caso en una glosa de facturación.
        "FA": [
            "RESOLUCION 1995 DE 1999",
            "RESOLUCION 2284 DE 2023",
            "CODIGO DE COMERCIO - ARTICULO 871",
        ],
        "IN": [
            "DECRETO 780 DE 2016",
            "CODIGO DE COMERCIO - ARTICULO 871",
            "RESOLUCION 2765 DE 2025",
            "RESOLUCION 2718 DE 2024",
        ],
        "ME": ["LEY 1751 DE 2015", "RESOLUCION 2765 DE 2025", "RESOLUCION 2718 DE 2024"],
    }
    return mapping.get(prefijo, ["LEY 100 DE 1993", "RESOLUCION 2284 DE 2023"])
