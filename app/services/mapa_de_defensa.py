"""El mapa de defensa por familia de glosa (Fase 2 del plan de normativa, MG-36).

Yesid, 02-12-2026: «dale, arranca la fase 2». El plan
(`docs/PLAN_NORMATIVA_DEL_MOTOR.md`, sección 6) le da a cada familia seis piezas:

1. qué tiene que probar la entidad para que la glosa se sostenga;
2. la defensa jurídica: los artículos que la contradicen, con su texto literal;
3. la defensa administrativa: plazos, radicación, soportes, contrato, RIPS;
4. la defensa clínica, cuando aplica;
5. la respuesta al argumento típico de la entidad y a su ratificación;
6. cuándo conviene aceptar. Aceptar o no lo decide el auditor.

Cada mapa trae además lo que el motor le dice HOY a la IA en esa familia, revisado
contra el texto verificado de la norma (`lo_que_hoy_dice_el_motor`), y los artículos
que harían falta y no están cargados (`normas_por_cargar`).

QUÉ NO HACE TODAVÍA. Ningún mapa le llega a la IA. Primero lo revisa Jurídica en lo
legal y la médica auditora en lo clínico, y se prueba con un caso real (sección 6 del
plan). Quién valida es la P-284 de `docs/DECISIONES_DEL_AUDITOR.md`, y mientras no se
conteste los mapas son BORRADOR. Los cambios que proponen los hallazgos van en la P-288
(TA, SO, AU y los plazos) y en la P-290 (CO, CL y FA).

EL ORDEN. «Empezando por las que más plata mueven» (sección 9 del plan). La plata sale
de la medición del 30-09-2026 (`tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd`, 90 días, CSV
`data\\conteos\\conteo_glosas_20260930_1314.csv` del PC, en `BITACORA.md`): entre las
glosas con código, TA, SO y AU son el 90 % de la plata, y CO, CL y FA el 10 % que
queda. Las seis son toda la plata con código. Va también el mapa de los PLAZOS, que es
de todas las familias. Yesid, el mismo día, después de la primera parte: «dale, sigue
con CO, CL y FA».

ES DATO, NO UNA RED. Nada de esto reescribe un escrito (la regla de las redes de
`CLAUDE.md`). La prueba `tests/test_services/test_el_mapa_de_defensa.py` comprueba que
cada artículo citado esté cargado, rija y diga literalmente lo que el mapa le atribuye,
y que cada hallazgo apunte a un texto que de verdad está en el motor.
"""

from __future__ import annotations

import re
import unicodedata

BORRADOR = "BORRADOR"
VALIDADO = "VALIDADO"

#: Cómo quedó, frente al texto verificado, lo que el motor le dice hoy a la IA.
ESTADOS = {
    "SOSTENIDA": "El texto verificado de la norma lo dice.",
    "A_MEDIAS": "El texto verificado dice algo parecido, pero menos de lo que el motor afirma.",
    "SIN_SUSTENTO": "El texto verificado no lo dice, o dice lo contrario.",
    "SIN_TEXTO": "La norma o el artículo no está cargado: no hay con qué comprobarlo.",
    "DEROGADA": "La norma que se cita ya no rige.",
    "NUMERO_VIEJO": "Lo que dice es cierto, pero se cita por un número que ya no rige (P-285).",
}

#: Lo que los hallazgos le piden decidir a Jurídica antes de cambiar el motor. Mientras
#: no conteste, el motor sigue como está. `mapa` dice de qué mapa sale cada pregunta, y
#: `registro`, en cuál de `docs/DECISIONES_DEL_AUDITOR.md` está, con el mismo orden.
PREGUNTAS: list[dict] = [
    {
        "mapa": "PLAZOS",
        "registro": "P-288",
        "texto": "Plazos: ¿el motor debe apoyar la aceptación tácita de la factura en el art. "
        "2.5.3.4.4.3 del Decreto 780 de 2016, y quitar la regla que hoy le prohíbe a la IA "
        "mencionarla (8.undecies)? El texto fijo de la glosa extemporánea ya la afirma, "
        "solo con el art. 57 de la Ley 1438.",
    },
    {
        "mapa": "AU",
        "registro": "P-288",
        "texto": "Autorizaciones: ¿se cambia el «silencio administrativo positivo» del módulo "
        "AU por lo que dicen la Res. 2335 de 2023 (arts. 8.4, 9.1.3 y 9.2.2: la entidad «no "
        "podrá formular glosa») y el art. 2.5.3.2.7 del Decreto 780 («se entenderá como "
        "autorizado»)?",
    },
    {
        "mapa": "TA",
        "registro": "P-288",
        "texto": "Tarifas: cuando no hay contrato y la atención no fue de urgencias, de "
        "tránsito ni de un evento catastrófico, ¿qué tarifa defiende el HUS? El art. "
        "2.5.3.6.1 del Decreto 780 solo hace obligatorio el manual SOAT en esos casos.",
    },
    {
        "mapa": "TA",
        "registro": "P-288",
        "texto": "Tarifas: ¿la Ley 80 de 1993 (art. 27, «en los contratos estatales») le "
        "aplica al contrato del HUS con una EPS, si las ESE contratan por el derecho privado?",
    },
    {
        "mapa": "TA",
        "registro": "P-288",
        "texto": "Tarifas: ¿cuál es la norma de la UVB de 2026: la Res. 3488 de 2025 de "
        "MinHacienda o el art. 89 de la Ley 2277 de 2022? El motor dice las dos.",
    },
    {
        "mapa": "SO",
        "registro": "P-288",
        "texto": "Soportes: ¿se quita del módulo SO la orden de citar el art. 177 de la Ley 100 "
        "(qué es una EPS)? ¿Y las plantillas SO-G01, SO-G02 y SO-G04 dejan la Res. 3047 de "
        "2008, derogada, por la Res. 2284 de 2023?",
    },
    {
        "mapa": "CO",
        "registro": "P-290",
        "texto": "Cobertura, accidentes de tránsito: ¿se corrige el orden del módulo CO («la "
        "póliza SOAT responde PRIMERO hasta su tope; agotado el tope, el ADRES; y solo "
        "después la EPS»)? Según el art. 2.6.1.4.2.3 del Decreto 780, el ADRES entra después "
        "de la aseguradora solo en las categorías del rango diferencial (motos, taxis, "
        "buses…), y desde el principio si el vehículo no está asegurado o no se identificó. "
        "En lo demás, pasado el tope de la aseguradora paga la EPS.",
    },
    {
        "mapa": "CO",
        "registro": "P-290",
        "texto": "Cobertura: ¿con qué norma se sostiene que las exclusiones son «taxativas»? "
        "El módulo CO lo apoya en el art. 15 de la Ley 1751, y el artículo trae los criterios "
        "para no financiar un servicio con recursos públicos, sin esa palabra.",
    },
    {
        "mapa": "CL",
        "registro": "P-290",
        "texto": "Pertinencia: ¿con qué fuente se sostiene que las guías de práctica clínica "
        "son recomendativas? El módulo CL lo apoya en la Sentencia T-121 de 2015, y la ficha "
        "verificada de esa sentencia dice que no trata de las guías.",
    },
    {
        "mapa": "CL",
        "registro": "P-290",
        "texto": "Pertinencia: el módulo CL cierra pidiendo «conciliación de auditoría médica "
        "conjunta» con el art. 23 del Decreto 4747, que no habla de eso y no se compiló en el "
        "Decreto 780. ¿Pasa al art. 57 de la Ley 1438, que dice que se acude a la "
        "Superintendencia «en uso de la facultad de conciliación o jurisdiccional»?",
    },
    {
        "mapa": "CL",
        "registro": "P-290",
        "texto": "Pertinencia: ¿se sostiene que el acto médico «SOLO PUEDE SER REVISADO Y "
        "CONTRADICHO POR OTRO MÉDICO» (plantilla CL-G10)? Ninguna norma cargada lo dice; el "
        "art. 5 de la Res. 2284 le da la auditoría de cuentas a la entidad, sin decir quién "
        "la hace.",
    },
    {
        "mapa": "FA",
        "registro": "P-290",
        "texto": "Facturación, intereses de mora: ¿con qué tasa se cobran? La plantilla FA-G09 "
        "usa el art. 884 del Código de Comercio (una y media veces el bancario corriente), y "
        "el art. 2.5.3.4.5.7 del Decreto 780 remite al art. 56 de la Ley 1438: la tasa de los "
        "impuestos de la DIAN.",
    },
    {
        "mapa": "FA",
        "registro": "P-290",
        "texto": "Facturación: ¿las plantillas FA-G01, FA-G02 y FA-G03 pasan de la Res. 2275 de "
        "2023, derogada desde el 14-05-2026, a la Res. 948 de 2026? ¿Y se les quita la Res. "
        "2335 de 2023, que citan para el RIPS? Su objeto, cotejado, es la ejecución de los "
        "acuerdos de voluntades.",
    },
]


def preguntas_de(claves: list[str]) -> list[str]:
    """Las preguntas de los mapas que van en el documento, en el orden del registro."""
    return [p["texto"] for p in PREGUNTAS if p["mapa"] in claves]


#: La plata con código de la medición del 30-09-2026: las seis familias de los mapas
#: suman todo (los otros 1.429 conceptos, $6.858.076.047, no traen código). Del total,
#: 4.691 conceptos y $7.679.439.012 (`BITACORA.md`, «La medición de la fase 0: dónde está
#: la plata de las glosas (30-09)»).
PLATA_CON_CODIGO_30_09 = {"conceptos": 3262, "valor": 821362965}


def _cita(norma: str, articulo: str | None, dice: str, sirve_para: str) -> dict:
    """Un artículo del catálogo, con un pedazo literal de su texto y para qué sirve."""
    return {"norma": norma, "articulo": articulo, "dice": dice, "sirve_para": sirve_para}


def _lo_que_dice(
    donde: dict, fragmento: str, estado: str, se_coteja_con: str, que_falta: str
) -> dict:
    """Un hallazgo: dónde está el texto del motor, el pedazo exacto, y cómo quedó.

    `donde` es uno de:
    - {"prompt": "SYSTEM_TA"}: una constante de `glosa_ia_prompts`;
    - {"plantilla": "TA-G05"}: una plantilla de `data/plantillas_hus_base.json`;
    - {"texto_fijo": "generar_texto_extemporanea"}: un texto fijo de `glosa_service`.
    """
    return {
        "donde": donde,
        "fragmento": fragmento,
        "estado": estado,
        "se_coteja_con": se_coteja_con,
        "que_falta": que_falta,
    }


# ── Las normas, con la clave con que están en el catálogo ───────────────────
_LEY_100 = "LEY 100 DE 1993"
_LEY_1438 = "LEY 1438 DE 2011"
_LEY_1122 = "LEY 1122 DE 2007"
_LEY_1751 = "LEY 1751 DE 2015"
_LEY_1164 = "LEY 1164 DE 2007"
_D780 = "DECRETO 780 DE 2016"
_D2423 = "DECRETO 2423 DE 1996"
_R2284 = "RESOLUCION 2284 DE 2023"
_R1885_24 = "RESOLUCION 1885 DE 2024"
_R2335 = "RESOLUCION 2335 DE 2023"
_R2765 = "RESOLUCION 2765 DE 2025"
_R1995 = "RESOLUCION 1995 DE 1999"
_R054 = "RESOLUCION 054 DE 2026"
_CC_1602 = "CODIGO CIVIL - ARTICULO 1602"
_CC_1603 = "CODIGO CIVIL - ARTICULO 1603"
_CCO_871 = "CODIGO DE COMERCIO - ARTICULO 871"

# Las que se repiten en varios mapas.
_TAXATIVAS = _cita(
    _R2284,
    "4",
    "Las causas de devoluciones y glosas establecidas en el Anexo Técnico número 3 de la "
    "presente resolución son taxativas",
    "La glosa tiene que nombrar una causal del Manual Único, con su código; no se pueden "
    "crear causales nuevas.",
)
_SIN_PORCENTAJES = _cita(
    _R2284,
    "4",
    "sin que les sea permitido aplicar o aceptar porcentajes globales de glosa",
    "Contra la glosa que aplica un porcentaje sobre el total en vez de señalar la causa de "
    "cada renglón.",
)
_INTERESES_POR_GLOSA_INFUNDADA = _cita(
    _D780,
    "2.5.3.4.5.7",
    "o formule glosas infundadas o inexistentes, estará obligada a reconocer intereses moratorios",
    "La glosa infundada le cuesta intereses de mora a la entidad (lo repite el art. 4 de la "
    "Res. 2284 de 2023).",
)
_NO_HAY_GLOSA_NUEVA = _cita(
    _LEY_1438,
    "57",
    "Una vez formuladas las glosas a una factura no se podrán formular nuevas glosas a la "
    "misma factura, salvo las que surjan de hechos nuevos detectados en la respuesta dada a "
    "la glosa inicial",
    "Si la ratificación trae un motivo que no estaba en la glosa, es una glosa nueva: no se "
    "puede, salvo que salga de un hecho nuevo de la respuesta.",
)

MAPAS: dict[str, dict] = {
    # ══════════════════════════════════════════════════════════════════════════
    "TA": {
        "nombre": "Tarifas",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": {"conceptos": 2078, "valor": 314467912},
        "que_prueba_la_entidad": [
            "Cuál es la tarifa de ese servicio: la pactada en el acuerdo de voluntades que "
            "regía el día de la atención (cláusula y anexo), o la que fija la norma en los "
            "casos en que la norma la impone.",
            "Que el valor facturado se aparta de esa tarifa, con su cálculo: la tarifa, las "
            "unidades y el valor que según ella corresponde.",
            "Que usa la causal TA que corresponde del Manual Único, renglón por renglón y sin "
            "porcentajes globales.",
            "Si alega que no hay contrato, que de verdad no lo había para ese servicio el día "
            "de la atención.",
        ],
        "defensa_juridica": [
            _cita(
                _CC_1602,
                None,
                "Todo contrato legalmente celebrado es una ley para los contratantes",
                "La tarifa pactada obliga a las dos partes: la entidad no la cambia por vía "
                "de glosa.",
            ),
            _cita(
                _CCO_871,
                None,
                "obligarán no sólo a lo pactado expresamente en ellos, sino a todo lo que "
                "corresponda a la naturaleza de los mismos",
                "Buena fe contractual: el contrato se ejecuta como se pactó y según su "
                "naturaleza (el art. 1603 del Código Civil dice lo mismo).",
            ),
            _cita(
                _D780,
                "2.5.3.6.1",
                "también en la atención inicial de urgencias de otra naturaleza, si no hay "
                "acuerdo entre las partes",
                "Sin acuerdo, el manual SOAT es obligatorio en la atención inicial de "
                "urgencias (y en tránsito y eventos catastróficos): la tarifa SOAT plena del "
                "año, no un valor menor.",
            ),
            _cita(
                _D780,
                "2.5.3.6.1",
                "se pagarán de acuerdo con las tarifas acordadas, para lo cual se tendrán "
                "como referencia las establecidas en el Anexo Técnico 1",
                "Para los demás servicios manda la tarifa acordada; el manual SOAT es solo "
                "referencia.",
            ),
            _cita(
                _D2423,
                "87",
                "éste se reconocerá por la tarifa que tenga definida la Institución, previa "
                "la comprobación del médico tratante",
                "El procedimiento que el manual SOAT no trae se paga a la tarifa de la "
                "institución, con la comprobación del médico tratante.",
            ),
            _cita(
                _R054,
                "38",
                "Las tarifas institucionales serán ajustadas a partir del 1° de Enero de cada "
                "anualidad",
                "Cuando el contrato remite a las tarifas propias del HUS, rige la del año de "
                "la atención, ajustada cada 1 de enero.",
            ),
            _TAXATIVAS,
            _SIN_PORCENTAJES,
            _INTERESES_POR_GLOSA_INFUNDADA,
        ],
        "defensa_administrativa": [
            "El contrato que regía el día de la atención: número, vigencia, anexo tarifario "
            "y la cláusula que fija la tarifa de ese servicio (el bloque de contexto "
            "contractual del motor).",
            "La tarifa del año de la atención, no la del año de la radicación: SOAT en UVB "
            "del año del servicio (Circular 047 de 2025 para 2026; la UVB de 2026 está en la "
            "Res. 3488 de 2025 de MinHacienda), o la tarifa institucional vigente (Res. 054 "
            "de 2026).",
            "El cálculo, renglón por renglón: tarifa por unidades, el valor facturado, la "
            "diferencia que alega la entidad y de dónde sale.",
        ],
        "defensa_clinica": [
            "En general no aplica: la glosa de tarifa discute el precio, no la pertinencia.",
            "Si la entidad reliquida por unidades (días de estancia, sesiones, dispositivos), "
            "el número lo prueba la historia clínica, con su folio.",
        ],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "La IPS no tiene contrato o acuerdo de voluntades: se "
                "reliquida a SOAT/UVB.",
                "se_responde": "Si había contrato el día de la atención, se prueba con sus "
                "datos. Si no lo había y fue atención inicial de urgencias, el manual SOAT "
                "es obligatorio: la tarifa plena del año. Fuera de urgencias, de tránsito y "
                "de los eventos catastróficos, el decreto no fija una tarifa para cuando no "
                "hay pacto: la discusión es de buena fe contractual. Lo que se diga ahí lo "
                "valida Jurídica.",
                "con": [("DECRETO 780 DE 2016", "2.5.3.6.1"), (_CCO_871, None)],
            },
            {
                "la_entidad_dice": "Se agotó el valor del contrato.",
                "se_responde": "Que se agote el valor no cambia la tarifa pactada, y si la "
                "entidad siguió autorizando, reconoció que el vínculo seguía. Es argumento de "
                "buena fe contractual: ninguna norma de salud lo dice con esas palabras.",
                "con": [(_CC_1602, None), (_CC_1603, None), (_CCO_871, None)],
            },
            {
                "la_entidad_dice": "La tarifa cobrada es mayor que la pactada.",
                "se_responde": "Se muestra el cálculo con la tarifa del contrato o de la "
                "Res. 054 del año de la atención. Si el cálculo de la entidad es el correcto, "
                "se acepta.",
                "con": [(_R054, "38")],
            },
            {
                "la_entidad_dice": "Ese procedimiento no tiene tarifa en el manual.",
                "se_responde": "Se paga a la tarifa de la institución, con la comprobación "
                "del médico tratante de que el manual no lo trae ni con otro nombre.",
                "con": [(_D2423, "87")],
            },
            {
                "la_entidad_dice": "Se glosa un porcentaje del valor.",
                "se_responde": "Sin porcentajes globales: la entidad tiene que señalar la "
                "causal de cada renglón.",
                "con": [(_R2284, "4")],
            },
        ],
        "ratificacion": [
            "Si ratifica sin rebatir el cálculo ni la cláusula: se pide la conciliación y se "
            "recuerda que la glosa infundada causa intereses de mora.",
            "Si ratifica con un motivo nuevo (otra cláusula, otro anexo), es una glosa "
            "nueva: no se puede, salvo que salga de un hecho nuevo de la respuesta.",
        ],
        "cuando_conviene_aceptar": [
            "Cuando el cálculo de la entidad es el correcto: el valor facturado pasa la "
            "tarifa que regía el día de la atención (tarifa de otro año, unidades de más, "
            "error de liquidación).",
            "Cuando se cobró un recargo que el contrato no pacta y la norma no establece (TA2901).",
            "Cuando el contrato fija un paquete y se cobró aparte lo que el paquete incluye "
            "(TA0901).",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"prompt": "SYSTEM_TA"},
                "A TARIFA SOAT PLENA VIGENTE (DECRETO 2423 DE 1996 — MANUAL TARIFARIO SOAT, QUE OPERA EN "
                "AUSENCIA DE PACTO)",
                "A_MEDIAS",
                "Decreto 780 de 2016, art. 2.5.3.6.1",
                "El decreto hace obligatorio el manual SOAT solo en tránsito, eventos "
                "catastróficos y la atención inicial de urgencias sin acuerdo; para los demás "
                "contratos es referencia. Decir que «opera en ausencia de pacto» para todo "
                "servicio va más allá del texto.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_TA"},
                "Art. 89 Ley 2277/2022 (UVB 2026 = $12.110)",
                "SIN_TEXTO",
                "Circular 047 de 2025 (ficha del catálogo)",
                "La UVB de 2026 que verificó la Fase 0 sale de la Res. 3488 de 2025 de "
                "MinHacienda, y el prompt general (SYSTEM_BASE) dice «Res. MinHacienda "
                "31/12/2025». La Ley 2277 no tiene artículos cargados: el art. 89 no se pudo "
                "comprobar.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_TA"},
                "ARTS. 1602 Y 1603 C.C., ART. 871 C.CO.",
                "SOSTENIDA",
                "Código Civil arts. 1602 y 1603; Código de Comercio art. 871",
                "Los tres están cargados y dicen eso. El art. 83 de la Constitución, que va al "
                "lado, no está cargado.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                "EQUILIBRIO ECONÓMICO DEL CONTRATO (Ley 80/1993 Art. 27)",
                "A_MEDIAS",
                "Ley 80 de 1993, art. 27",
                "El artículo empieza «En los contratos estatales». Las ESE contratan por el "
                "derecho privado (Ley 100, art. 195, num. 6, que no está cargado): si la Ley "
                "80 le aplica al contrato del HUS con una EPS lo dice Jurídica.",
            ),
            _lo_que_dice(
                {"plantilla": "TA-G05"},
                "ARTÍCULO 87 DEL DECRETO 2423 DE 1996 ESTABLECE LA PRELACIÓN DE LA TARIFA "
                "INSTITUCIONAL CUANDO ESTA EXISTE",
                "A_MEDIAS",
                "Decreto 2423 de 1996, art. 87",
                "El artículo da la tarifa de la institución solo al procedimiento que el "
                "manual no trae, con la comprobación del médico tratante. No establece una "
                "prelación general de la tarifa institucional sobre el SOAT.",
            ),
            _lo_que_dice(
                {"plantilla": "TA-G05"},
                "ARTÍCULO 1622 DEL CÓDIGO CIVIL",
                "SIN_TEXTO",
                "—",
                "Los arts. 1620 y 1622 del Código Civil no están cargados.",
            ),
            _lo_que_dice(
                {"plantilla": "TA-G06"},
                "DEL ARTÍCULO 17 DEL CÓDIGO CIVIL",
                "SIN_TEXTO",
                "—",
                "Se cita para la irretroactividad de las normas, y el art. 17 del Código "
                "Civil no está cargado: hay que comprobar que diga eso.",
            ),
            _lo_que_dice(
                {"plantilla": "TA-G08"},
                "ARTÍCULOS 824 Y 871 DEL CÓDIGO DE COMERCIO",
                "SIN_TEXTO",
                "Código de Comercio art. 871",
                "El 871 está cargado y dice lo de la buena fe. El 824 no está cargado.",
            ),
        ],
        "normas_por_cargar": [
            "Constitución Política, art. 83 (buena fe)",
            "Ley 100 de 1993, art. 195, num. 6 (las ESE contratan por el derecho privado)",
            "Código Civil, arts. 17, 1620 y 1622; Código de Comercio, art. 824",
            "La norma de la UVB: confirmar si es la Res. 3488 de 2025 o el art. 89 de la "
            "Ley 2277 de 2022",
        ],
    },
    # ══════════════════════════════════════════════════════════════════════════
    "SO": {
        "nombre": "Soportes",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": {"conceptos": 121, "valor": 250865304},
        "que_prueba_la_entidad": [
            "Cuál soporte echa de menos o es inconsistente, y que ese soporte está, para ese "
            "servicio, en el Anexo Técnico 1 de la Res. 2284 de 2023 (el de la Res. 1885 de "
            "2024) o en lo que se pactó.",
            "Que el soporte no se envió, o que no corresponde a la persona atendida, en las "
            "causales «no corresponde».",
            "Que glosó dentro de los 20 días hábiles siguientes a la presentación de la "
            "factura con todos sus soportes.",
        ],
        "defensa_juridica": [
            _cita(
                _R2284,
                "3",
                "Las entidades responsables de pago no podrán exigir soportes adicionales "
                "para el trámite y pago de- las facturas de venta en salud",
                "Los soportes son como máximo los del Anexo Técnico 1: lo que pida de más la "
                "entidad no es causal de glosa.",
            ),
            _cita(
                _R2284,
                "3",
                "como máximo, los detallados en el Anexo Técnico número 1",
                "El anexo fija el techo de soportes por servicio; las partes pueden pactar "
                "menos, nunca menos que el RIPS.",
            ),
            _cita(
                _R1885_24,
                "2",
                "Modifíquese el Anexo Técnico número 1 de la Resolución número 2284 de 2023",
                "El anexo de soportes vigente es el de la Res. 1885 de 2024.",
            ),
            _cita(
                _D780,
                "2.5.3.4.4.1",
                "sin que haya lugar a exigir soportes adicionales",
                "El decreto dice lo mismo, con rango de decreto.",
            ),
            _cita(
                _LEY_1438,
                "57",
                "dentro de los veinte (20) días hábiles siguientes a la presentación de la "
                "factura con todos sus soportes",
                "El plazo para glosar corre desde que la factura se presentó con sus soportes.",
            ),
            _cita(
                _R1995,
                "1",
                "La Historia Clínica es un documento privado, obligatorio y sometido a reserva",
                "Qué es la historia clínica. Que sea la prueba de la atención lo sostiene el "
                "hospital: la resolución no lo dice.",
            ),
            _cita(
                _R1995,
                "3",
                "la historia clínica de un usuario debe reunir la información de los aspectos "
                "científicos, técnicos y administrativos relativos a la atención en salud",
                "Integralidad: lo que la entidad busca suele estar en otra parte de la misma "
                "historia.",
            ),
            _TAXATIVAS,
            _NO_HAY_GLOSA_NUEVA,
        ],
        "defensa_administrativa": [
            "La constancia de radicación con la lista de soportes enviados, por el canal "
            "pactado (Res. 2284, art. 3, y su Anexo Técnico 2).",
            "El soporte que la entidad echa de menos, con su archivo y su página. Si no está y "
            "se puede conseguir, la Ley 1438 da 7 días hábiles para subsanar.",
            "El RIPS validado, con su CUV.",
            "En las causales «no corresponde a la persona», el documento con el nombre y la "
            "identificación del paciente.",
        ],
        "defensa_clinica": [
            "La historia clínica prueba la atención: cada afirmación clínica con su folio "
            "(epicrisis, descripción quirúrgica, registro de anestesia, hoja de "
            "medicamentos, órdenes).",
            "No se afirma que un soporte obra en el expediente si no se tiene a la vista: se "
            "ofrece, y se pide a la entidad que diga cuál echa de menos.",
        ],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "Falta tal soporte.",
                "se_responde": "Si está en el anexo y se envió, se dice dónde (archivo y "
                "página). Si no está en el anexo ni se pactó, es un soporte adicional y no se "
                "puede exigir.",
                "con": [(_R2284, "3"), (_D780, "2.5.3.4.4.1")],
            },
            {
                "la_entidad_dice": "El soporte no corresponde a la persona atendida.",
                "se_responde": "Se muestra la identificación del paciente en el soporte. Si de "
                "verdad es de otra persona, se busca el correcto para subsanar.",
                "con": [],
            },
            {
                "la_entidad_dice": "El RIPS tiene campos inconsistentes (SO6101, SO6102).",
                "se_responde": "Se revisa el RIPS validado y su CUV. Si el error no cambia el "
                "valor, la Res. 948 de 2026 (art. 8) da la nota de ajuste; desde qué fecha se "
                "usa está en la P-285.",
                "con": [],
            },
        ],
        "ratificacion": [
            "Si ratifica por un soporte distinto del que pidió en la glosa, es una glosa "
            "nueva: no se puede, salvo que salga de un hecho nuevo de la respuesta.",
            "Si ratifica sin decir qué le falta al soporte enviado, se le pide que lo precise "
            "y se va a conciliación.",
        ],
        "cuando_conviene_aceptar": [
            "Cuando el soporte está en el anexo (o se pactó), no se envió y no se puede "
            "conseguir para subsanar.",
            "Cuando el soporte enviado es de otra persona y no hay el correcto.",
            "Cuando el RIPS tiene un error que cambia el valor y no se puede corregir.",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"prompt": "SYSTEM_SO"},
                "P3 cita Resolución 1995/1999 (art. 1: define la historia clínica) + Art. 177 Ley "
                "100/1993.",
                "SIN_SUSTENTO",
                "Ley 100 de 1993, art. 177",
                "El art. 177 dice qué es una EPS; no trata de soportes. Desde el 01-12-2026 la "
                "IA ya no recibe su texto, y el módulo SO le sigue pidiendo citarlo en el "
                "párrafo 3.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_SO"},
                "Cita Res. 2284/2023 (Manual Único, causales taxativas)",
                "SOSTENIDA",
                "Res. 2284 de 2023, art. 4",
                "El art. 4 dice que las causales son taxativas.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                "sustituido por el Anexo 1 de la Res. 1885/2024",
                "SOSTENIDA",
                "Res. 1885 de 2024, art. 2",
                "La Res. 1885 de 2024 modificó el Anexo Técnico 1 de la 2284.",
            ),
            _lo_que_dice(
                {"plantilla": "SO-G01"},
                "RESOLUCIÓN 3047 DE 2008",
                "DEROGADA",
                "Res. 2335 de 2023, art. 20",
                "La Res. 3047 de 2008 quedó derogada desde el 01-04-2026. El anexo de soportes "
                "vigente es el de la Res. 2284 (modificado por la 1885 de 2024). Lo mismo en "
                "SO-G02 y SO-G04; el revisor ya las marca como norma derogada.",
            ),
            _lo_que_dice(
                {"plantilla": "SO-G02"},
                "Y POR EL DECRETO 4747 DE 2007",
                "NUMERO_VIEJO",
                "Decreto 780 de 2016, arts. 2.5.3.4.4.1 y 2.5.3.4.4.6",
                "El Decreto 4747 está compilado en el 780 (P-285). Lo mismo en SO-G04.",
            ),
            _lo_que_dice(
                {"plantilla": "SO-G06"},
                "ARTÍCULO 17 DE LA RESOLUCIÓN 1995 DE 1999",
                "SIN_TEXTO",
                "—",
                "De la Res. 1995 solo están cargados los arts. 1 y 3.",
            ),
            _lo_que_dice(
                {"plantilla": "SO-G07"},
                "ARTÍCULO 11 DE LA RESOLUCIÓN 1995 DE 1999",
                "SIN_TEXTO",
                "—",
                "De la Res. 1995 solo están cargados los arts. 1 y 3.",
            ),
            _lo_que_dice(
                {"plantilla": "SO-G09"},
                "SENTENCIA SC-1990 DE 2024",
                "SIN_TEXTO",
                "—",
                "La sentencia de la Corte Suprema no está verificada en el catálogo.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                "Cita Art. 167 CGP (carga dinámica, Ley 1564/2012) + Art. 29 C.P. + CPACA Art. 42.",
                "SIN_TEXTO",
                "—",
                "Ninguno de los tres artículos está cargado. Si el CPACA le aplica a una EPS lo "
                "dice Jurídica.",
            ),
        ],
        "normas_por_cargar": [
            "Res. 1995 de 1999, arts. 11 y 17",
            "Código General del Proceso, art. 167; Constitución, art. 29; CPACA, art. 42",
            "El Anexo Técnico 1 de la Res. 1885 de 2024: qué soporte va con cada servicio",
        ],
    },
    # ══════════════════════════════════════════════════════════════════════════
    "AU": {
        "nombre": "Autorizaciones",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": {"conceptos": 428, "valor": 173253459},
        "que_prueba_la_entidad": [
            "Que el servicio necesitaba autorización: que no fue atención inicial de "
            "urgencias, ni un caso en que la norma la quita (cáncer infantil, VIH, cáncer de "
            "adultos, rutas obligatorias…), ni algo que el contrato dejó sin ella.",
            "Si dice que lo prestado difiere de lo autorizado (días, cantidades, principio "
            "activo…): la autorización y la diferencia, renglón por renglón.",
            "Que contestó la solicitud de autorización dentro de su término. Si no contestó, "
            "no puede glosar por «servicio no autorizado».",
        ],
        "defensa_juridica": [
            _cita(
                _LEY_100,
                "168",
                "Su prestación no requiere contrato ni orden previa",
                "La atención inicial de urgencias no necesita autorización. No va en los "
                "regímenes del art. 279 de la Ley 100 (FF.MM., Policía, FOMAG…): ahí va el art. "
                "14 de la Ley 1751, que no está cargado.",
            ),
            _cita(
                _D780,
                "2.5.3.2.2",
                "están obligadas a prestar atención inicial de urgencia independientemente de "
                "la capacidad socioeconómica",
                "La atención inicial de urgencias es obligatoria.",
            ),
            _cita(
                _D780,
                "2.5.3.2.3",
                "Denomínase como tal a todas las acciones realizadas a una persona con "
                "patología de urgencia y que tiendan a estabilizarla en sus signos vitales",
                "Qué es atención inicial de urgencia: sirve para mostrar que lo atendido lo fue.",
            ),
            _cita(
                _D780,
                "2.5.3.1.1",
                "no podrá ser causa bajo ninguna circunstancia para posponer la atención "
                "inicial de urgencias",
                "La verificación de derechos va después del triage y no detiene la urgencia "
                "(antes, art. 11 del Decreto 4747).",
            ),
            _cita(
                _D780,
                "2.5.3.2.7",
                "se entenderá como autorizado el servicio y no será causal de glosa, "
                "devolución y/o no pago de la factura",
                "Servicios posteriores a la urgencia: si la entidad no contesta en 2 horas (o "
                "6, para servicios adicionales), el servicio se entiende autorizado.",
            ),
            _cita(
                _R2335,
                "8",
                "la cual no podrá formular glosa a la factura con el argumento de tratarse de "
                "un servicio no autorizado",
                "Desde el 01-02-2025 (grupo 1): pasada la urgencia y sin egreso, si la entidad "
                "no contesta en 2 horas, el HUS sigue la atención y la entidad no puede glosar "
                "por falta de autorización.",
            ),
            _cita(
                _R2335,
                "9",
                "sin que esta pueda formular glosa a la factura con el argumento de tratarse "
                "de un servicio no autorizado",
                "Electivo prioritario: si la entidad no contesta en 2 días calendario y el "
                "HUS tiene el servicio habilitado, presta y factura con la evidencia de la "
                "solicitud (numeral 9.1.3).",
            ),
            _cita(
                _R2335,
                "9",
                "sin que esta pueda glosar la factura con el argumento de tratarse de un "
                "servicio no autorizado",
                "Electivo no prioritario: lo mismo con 5 días calendario (numeral 9.2.2).",
            ),
            _cita(
                _D780,
                "2.5.3.1.4",
                "Este trámite es de responsabilidad exclusiva de la entidad responsable del pago",
                "La autorización la tramita la entidad; no se le puede trasladar al paciente.",
            ),
            _cita(
                _D780,
                "2.5.3.4.7.4",
                "No habrá lugar a la solicitud de autorización para la atención integral del "
                "cáncer infantil",
                "Los casos en que la norma quita la autorización: cáncer infantil, VIH, cáncer "
                "de adultos, rutas obligatorias y lo que priorice la entidad.",
            ),
            _cita(
                _R2335,
                "10",
                "será como mínimo de sesenta (60) días calendario contados a partir de la "
                "fecha de su expedición",
                "La autorización de un electivo dura por lo menos 60 días: contra la glosa de "
                "autorización vencida (AU4303).",
            ),
            _cita(
                _LEY_1751,
                "8",
                "No podrá fragmentarse la responsabilidad en la prestación de un servicio de "
                "salud específico en desmedro de la salud del usuario",
                "Integralidad: cuando lo prestado pasa de lo autorizado por la evolución del "
                "paciente, con la justificación clínica en la historia.",
            ),
            _TAXATIVAS,
        ],
        "defensa_administrativa": [
            "La solicitud de autorización: fecha, hora, canal y la constancia de envío, que "
            "es la evidencia que piden los arts. 8.4 y 9 de la Res. 2335.",
            "La respuesta de la entidad, o su falta, y la hora: el término que tenía era de 2 "
            "horas después de la urgencia, 2 días calendario si era prioritario o 5 si no lo "
            "era.",
            "El informe de atención de urgencias, dentro de las 24 horas (Decreto 780, art. "
            "2.5.3.2.6).",
            "El número de autorización en la factura y en el RIPS, y la autorización frente a "
            "lo prestado, renglón por renglón (días, unidades).",
            "Para lo prestado antes del 01-02-2025 no rige la Res. 2335 para el HUS: se mira "
            "el art. 2.5.3.2.7 del Decreto 780.",
        ],
        "defensa_clinica": [
            "Si fue urgencia, el triage, la nota de ingreso y los signos que la muestran, con "
            "su folio. No se afirma urgencia si la historia no la muestra.",
            "Si se prestó más de lo autorizado (días, unidades), la justificación clínica del "
            "cambio en la historia.",
            "La decisión clínica es de la médica auditora.",
        ],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "El servicio no estaba autorizado.",
                "se_responde": "Si fue urgencia, no requería autorización. Si se pidió y la "
                "entidad no contestó a tiempo, no puede glosar por eso. Si era un caso en que "
                "la norma quita la autorización, no la requería.",
                "con": [
                    (_LEY_100, "168"),
                    (_R2335, "8"),
                    (_R2335, "9"),
                    (_D780, "2.5.3.2.7"),
                    (_D780, "2.5.3.4.7.4"),
                ],
            },
            {
                "la_entidad_dice": "Lo prestado difiere de lo autorizado.",
                "se_responde": "Con la justificación clínica del cambio en la historia, y la "
                "integralidad. Si difiere sin justificación, se acepta.",
                "con": [(_LEY_1751, "8")],
            },
            {
                "la_entidad_dice": "La autorización estaba vencida.",
                "se_responde": "La de un electivo dura por lo menos 60 días calendario desde "
                "que se expidió; la posterior a una urgencia, 48 horas.",
                "con": [(_R2335, "10")],
            },
            {
                "la_entidad_dice": "El trámite le correspondía al paciente, o el HUS no es de "
                "su red.",
                "se_responde": "El trámite es de la entidad y no se traslada al paciente. Y si "
                "no contestó a tiempo, tampoco puede glosar porque el prestador no es de su "
                "red.",
                "con": [(_D780, "2.5.3.1.4"), (_R2335, "8"), (_R2335, "9")],
            },
        ],
        "ratificacion": [
            "Si ratifica sin decir cuándo contestó la solicitud, se le pide que muestre su "
            "respuesta y la hora.",
            "Si ratifica con otro motivo, es una glosa nueva: no se puede, salvo que salga de "
            "un hecho nuevo de la respuesta.",
        ],
        "cuando_conviene_aceptar": [
            "Un servicio electivo, sin urgencia, que se prestó sin pedir autorización y que no "
            "está en un caso en que la norma la quita.",
            "Lo prestado excede lo autorizado y la historia no justifica el cambio.",
            "La autorización estaba vencida y no hubo prórroga ni justificación.",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"prompt": "SYSTEM_AU"},
                "la entidad no respondió en los plazos de la Res. 2284/2023 → opera la autorización "
                "por SILENCIO ADMINISTRATIVO POSITIVO",
                "SIN_SUSTENTO",
                "Res. 2335 de 2023, arts. 8 y 9; Decreto 780, art. 2.5.3.2.7",
                "La Res. 2284 no fija plazos de autorización: están en la Res. 2335. Y la "
                "consecuencia no es un «silencio administrativo positivo»: es que la entidad "
                "«no podrá formular glosa» por servicio no autorizado. El revisor de citas "
                "marca en ALTA el «silencio administrativo» atribuido a un artículo que no lo "
                "dice. Además, la regla 8.undecies del prompt general prohíbe hablar de "
                "«silencio positivo»: los dos se contradicen.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_AU"},
                "La falta de autorización NO exime del pago de servicios efectivamente prestados con "
                "pertinencia médica",
                "A_MEDIAS",
                "Decreto 780, arts. 2.5.3.1.4 y 2.5.3.4.7.4; Res. 2335, arts. 8 y 9",
                "Ninguna norma cargada dice, en general, que la falta de autorización no exime "
                "del pago. Lo que sí dicen: el trámite es de la entidad; si no contesta a "
                "tiempo, no puede glosar; y hay casos sin autorización.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_AU"},
                "El Art. 11 del Decreto 4747/2007 agrega que la verificación de derechos es POSTERIOR "
                "al triage",
                "NUMERO_VIEJO",
                "Decreto 780, art. 2.5.3.1.1",
                "Lo que dice es cierto: es el parágrafo 1 del art. 2.5.3.1.1 del 780, que antes "
                "era el art. 11 del Decreto 4747 (P-285).",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_AU"},
                "Art. 14 de la Ley Estatutaria 1751 de 2015",
                "SIN_TEXTO",
                "—",
                "El propio prompt dice que no tiene su texto. Es la defensa de la urgencia en "
                "los regímenes del art. 279: conviene cargarlo.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                "Ley 715/2001 Art. 67 (urgencias y continuidad)",
                "SIN_TEXTO",
                "—",
                "La Ley 715 no tiene artículos cargados.",
            ),
            _lo_que_dice(
                {"plantilla": "SO-G03"},
                "ARTÍCULO 2.5.3.2.6 DEL DECRETO 780 DE 2016",
                "SIN_SUSTENTO",
                "Decreto 780, arts. 2.5.3.2.2 y 2.5.3.2.6",
                "Se cita para decir que la urgencia no requiere autorización, y el 2.5.3.2.6 "
                "obliga a informar el ingreso en 24 horas. La obligatoriedad está en el "
                "2.5.3.2.2. Lo mismo en la plantilla CO-G02 (P-285).",
            ),
        ],
        "normas_por_cargar": [
            "Ley 1751 de 2015, art. 14 (urgencias sin autorización, para todos los regímenes)",
            "Ley 715 de 2001, art. 67",
            "No hay plantillas AU en el banco: las de autorización están en SO (SO-G03) y CO "
            "(CO-G02)",
        ],
    },
    # ══════════════════════════════════════════════════════════════════════════
    "CO": {
        "nombre": "Cobertura",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": {"conceptos": 520, "valor": 40903920},
        "que_prueba_la_entidad": [
            "Que el servicio no está financiado con la UPC en la resolución del plan de "
            "beneficios del año de la atención, o que cae en una exclusión: con la norma y el "
            "renglón.",
            "Si dice que el servicio le corresponde a otro responsable (aseguradora del SOAT, "
            "ADRES, ARL, régimen especial o de excepción), cuál es y por qué.",
            "Que usa la causal CO del Manual Único que corresponde, renglón por renglón.",
        ],
        "defensa_juridica": [
            _cita(
                _R2765,
                "14",
                "deberán ser garantizados por las EPS o las entidades que hagan sus veces y las "
                "entidades adaptadas, con cargo a los recursos que reciben para tal fin, en "
                "todas las fases de la atención, para todas las enfermedades y condiciones "
                "clínicas",
                "Lo que está en la resolución del plan de beneficios lo garantiza la entidad con "
                "la UPC, en todas las fases de la atención y para todas las enfermedades.",
            ),
            _cita(
                _R2765,
                "14",
                "sin que trámites de carácter administrativo se conviertan en barreras para el "
                "acceso efectivo al derecho a la salud",
                "Contra la glosa que niega por un trámite administrativo la cobertura de un "
                "servicio incluido.",
            ),
            _cita(
                _R2765,
                "3",
                "deben incluir lo necesario para su realización, de tal forma que se cumpla con "
                "la finalidad del servicio, según lo prescrito por el profesional tratante",
                "Integralidad del plan: lo necesario para realizar un servicio incluido va con "
                "él, según lo que prescribió el tratante.",
            ),
            _cita(
                _R2765,
                "53",
                "deben garantizar todos los dispositivos médicos, esto es, insumos, suministros "
                "y materiales, incluyendo el material de sutura, osteosíntesis y de curación, "
                "sin excepción, necesarios e insustituibles",
                "Contra la glosa de dispositivos (CO0601): los necesarios e insustituibles para "
                "un servicio financiado con la UPC están incluidos, salvo excepción expresa de "
                "la resolución.",
            ),
            _cita(
                _R2765,
                "40",
                "está incluida toda forma de administración de los mismos, conforme con la "
                "prescripción del profesional de la salud tratante",
                "Si el medicamento está financiado con la UPC, también su forma de "
                "administración y el dispositivo para administrarlo (parágrafo).",
            ),
            _cita(
                _R2765,
                "50",
                "se deben considerar financiados con recursos de la UPC, todos los medicamentos "
                "que contengan los principios activos pertenecientes a dicho subgrupo",
                "Si el listado define un subgrupo de referencia, entran todos los principios "
                "activos del subgrupo (clasificación ATC).",
            ),
            _cita(
                _LEY_1751,
                "8",
                "se entenderá que este comprende todos los elementos esenciales para lograr su "
                "objetivo médico respecto de la necesidad específica de salud diagnosticada",
                "Si hay duda sobre el alcance de un servicio cubierto, comprende todos sus "
                "elementos esenciales.",
            ),
            _cita(
                _LEY_1751,
                "15",
                "los recursos públicos asignados a la salud no podrán destinarse a financiar "
                "servicios y tecnologías en los que se advierta alguno de los siguientes criterios",
                "Lo que no se financia con recursos públicos es lo que cumple uno de los "
                "criterios del artículo (cosmético, sin evidencia, no autorizado, experimental, "
                "en el exterior). Si la entidad alega una exclusión, que diga cuál.",
            ),
            _cita(
                _LEY_100,
                "168",
                "o por la Entidad Promotora de Salud al cual esté afiliado, en cualquier otro "
                "evento",
                "La atención inicial de urgencias la paga la EPS de afiliación, salvo los casos "
                "que el artículo le deja al Fondo de Solidaridad y Garantía.",
            ),
            _cita(
                _D780,
                "2.6.1.4.2.3",
                "en un valor máximo de setecientos uno coma sesenta y ocho (701,68) Unidades de "
                "Valor Tributario -UVT, al momento de la ocurrencia del accidente de tránsito",
                "El tope de la aseguradora con vehículo asegurado. En las categorías del rango "
                "diferencial (motos, taxis, buses…) la aseguradora cubre 263,13 UVT y el ADRES de "
                "ahí hasta 701,68 (numeral 3).",
            ),
            _cita(
                _D780,
                "2.6.1.4.2.3",
                "Los pagos por los servicios de salud que excedan los topes de coberturas "
                "establecidos en el presente artículo serán asumidos por la entidad promotora de "
                "salud a la que se encuentra afiliada la víctima",
                "Accidente de tránsito (CO4601): lo que pasa los topes lo paga la EPS de "
                "afiliación (parágrafo 1).",
            ),
            _TAXATIVAS,
            _NO_HAY_GLOSA_NUEVA,
        ],
        "defensa_administrativa": [
            "La resolución del plan de beneficios del año de la atención: la Res. 2765 de 2025 "
            "para lo prestado desde el 01-01-2026 (su art. 113 derogó la Res. 2718 de 2024, que "
            "rigió en 2025). El motor ya escoge la del año del servicio.",
            "El renglón que lo incluye: el CUPS en el listado de procedimientos, o el "
            "medicamento en el Anexo 1 con su principio activo, concentración, forma "
            "farmacéutica y uso (Res. 2765, art. 33).",
            "Si la entidad es de un régimen especial o de excepción (FF.MM., Policía, FOMAG, "
            "PPL) o una ARL, su norma y su plan, no la resolución del plan de beneficios.",
            "En accidente de tránsito (CO4601): la póliza, la categoría del vehículo, lo "
            "facturado a la aseguradora o al ADRES, y el certificado de agotamiento de la "
            "cobertura. El certificado lo consigue el HUS: sin él, no se afirma que el tope se "
            "agotó.",
            "Si la entidad dice que el servicio era de otro responsable, la afiliación del día "
            "de la atención.",
        ],
        "defensa_clinica": [
            "Si la entidad alega una exclusión por falta de evidencia o por fin cosmético, la "
            "indicación clínica en la historia, con su folio.",
            "Si lo glosado era necesario para realizar un servicio incluido (un insumo de la "
            "cirugía, el dispositivo para administrar un medicamento), la historia lo muestra.",
            "La decisión clínica es de la médica auditora.",
        ],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "El servicio no está incluido en el plan de beneficios.",
                "se_responde": "Se muestra el renglón de la resolución del año de la atención. "
                "Si el servicio no figura por sí solo pero es necesario para realizar uno "
                "incluido (insumo, dispositivo, forma de administración), va con ese servicio. "
                "Si de verdad no está financiado con la UPC, el auditor decide por qué vía se "
                "cobra.",
                "con": [(_R2765, "14"), (_R2765, "3"), (_R2765, "53"), (_LEY_1751, "8")],
            },
            {
                "la_entidad_dice": "Es una exclusión.",
                "se_responde": "Que la entidad diga qué criterio del art. 15 de la Ley 1751 "
                "cumple el servicio y en qué norma está la exclusión. Si hay duda sobre el "
                "alcance del servicio, comprende todos sus elementos esenciales.",
                "con": [(_LEY_1751, "15"), (_LEY_1751, "8")],
            },
            {
                "la_entidad_dice": "El medicamento no está en el listado financiado con la UPC.",
                "se_responde": "Se compara el principio activo, la concentración, la forma "
                "farmacéutica y el uso con el Anexo 1; si está en un subgrupo de referencia, "
                "entran todos los del subgrupo. Si no coincide, no está financiado por ese "
                "listado, y lo que sigue lo decide el auditor.",
                "con": [(_R2765, "33"), (_R2765, "50"), (_R2765, "40")],
            },
            {
                "la_entidad_dice": "Accidente de tránsito: no se agotó el tope del SOAT o del "
                "ADRES (CO4601).",
                "se_responde": "Con el certificado de agotamiento, lo que pasa los topes es de "
                "la EPS de afiliación. Sin el certificado, se expone el orden de cobertura del "
                "decreto y se deja constancia de que se aportará, o se le pide a la entidad que "
                "precise qué tope considera no agotado.",
                "con": [(_D780, "2.6.1.4.2.3")],
            },
            {
                "la_entidad_dice": "La urgencia no estaba cubierta.",
                "se_responde": "La atención inicial de urgencias es obligatoria y la paga la EPS "
                "de afiliación.",
                "con": [(_LEY_100, "168"), (_D780, "2.5.3.2.2")],
            },
        ],
        "ratificacion": [
            "Si ratifica sin decir en qué norma está la exclusión o qué le falta al renglón "
            "del plan, se le pide que lo precise y se va a la conciliación.",
            "Si ratifica con otro motivo, es una glosa nueva: no se puede, salvo que salga de "
            "un hecho nuevo de la respuesta.",
        ],
        "cuando_conviene_aceptar": [
            "Cuando el servicio de verdad no está en la resolución del plan de beneficios del "
            "año, no es parte de un servicio incluido y no hay otra norma ni pacto que lo cubra.",
            "Cuando el servicio le correspondía a otro responsable el día de la atención (otra "
            "EPS, una ARL, un régimen especial): se acepta ante esta y se le cobra al que "
            "corresponde.",
            "En accidente de tránsito, cuando el tope de la aseguradora o del ADRES no estaba "
            "agotado: se le cobra primero a quien corresponde.",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"prompt": "SYSTEM_CO"},
                "Las exclusiones son taxativas (Art. 15 Ley 1751/2015).",
                "A_MEDIAS",
                "Ley 1751 de 2015, art. 15",
                "El artículo cargado trae los criterios por los que un servicio no se financia "
                "con recursos públicos (cosmético, sin evidencia, no autorizado, experimental, "
                "en el exterior). No dice que las exclusiones sean «taxativas»; cómo se excluye "
                "un servicio está en sus parágrafos, que no están cargados.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_CO"},
                "la póliza SOAT responde PRIMERO hasta su tope; agotado el tope, el ADRES; y solo "
                "después la EPS",
                "A_MEDIAS",
                "Decreto 780 de 2016, art. 2.6.1.4.2.3",
                "Con vehículo asegurado, la aseguradora cubre hasta 701,68 UVT y lo que pasa el "
                "tope es de la EPS (parágrafo 1). El ADRES entra después de la aseguradora solo "
                "en las categorías del rango diferencial (motos, taxis, buses…: la aseguradora "
                "hasta 263,13 UVT y el ADRES hasta 701,68), y desde el principio si el vehículo "
                "no está asegurado o no se identificó. «Agotado el tope, el ADRES» para todo "
                "accidente va más allá del texto.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_CO"},
                "Res. 2765/2025 para servicios de 2026; Res. 2718/2024 para los de 2025",
                "SOSTENIDA",
                "Res. 2765 de 2025, art. 113",
                "La Res. 2765 rige desde el 01-01-2026 y derogó la 2718 de 2024, que rigió en "
                "2025.",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G01"},
                "EN APLICACIÓN DEL PRINCIPIO DE CARGA DINÁMICA DE LA PRUEBA",
                "SIN_TEXTO",
                "—",
                "La carga dinámica es del art. 167 del Código General del Proceso, que no tiene "
                "artículos cargados; si le aplica a la glosa lo dice Jurídica. Para los topes "
                "del SOAT, el módulo CO prohíbe trasladarle esa carga a la entidad.",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G05"},
                "LOS SERVICIOS Y TECNOLOGÍAS DE SALUD DEBERÁN SER SUMINISTRADOS DE MANERA "
                "COMPLETA PARA PREVENIR, PALIAR O CURAR LA ENFERMEDAD",
                "SOSTENIDA",
                "Ley 1751 de 2015, art. 8",
                "La cita es literal (se corrigió el 29-10-2026, P-140).",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G05"},
                "LA CORTE CONSTITUCIONAL EN T-760/2008 Y C-313/2014 PROHÍBE FRAGMENTAR LA "
                "ATENCIÓN POR RAZONES DE COBERTURA",
                "SIN_TEXTO",
                "—",
                "Las dos sentencias están en el catálogo con un resumen, no con su texto: no se "
                "puede comprobar que lo digan. La CO-G02 también las cita.",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G02"},
                "AL ARTÍCULO 10 DE LA LEY ESTATUTARIA 1751 DE 2015",
                "SIN_TEXTO",
                "—",
                "De la Ley 1751 están cargados los arts. 1, 2, 8, 15 y 17; el 10 no.",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G07"},
                "CONFORME AL ARTÍCULO 164 DE LA LEY 100 DE 1993 (MODIFICADO POR LA LEY 1438 DE "
                "2011)",
                "SIN_TEXTO",
                "—",
                "El art. 164 de la Ley 100 no está cargado, ni el art. 6 de la Ley 1751 que se "
                "cita al lado: hay que comprobar que su literal d) sea el de la no "
                "discriminación.",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G08"},
                "Y A LA RESOLUCIÓN 1043 DE 2006",
                "DEROGADA",
                "Res. 1441 de 2013, art. 19",
                # 09-12-2026 (P-189): comprobado en el normograma de la Supersalud.
                "La Res. 1043 de 2006 quedó derogada el 11-05-2013 (art. 19 de la Res. 1441 "
                "de 2013, derogada a su vez por la 2003 de 2014; hoy rige la 3100 de 2019). "
                "Qué citar en su lugar lo decide el auditor. De la Ley 1562 de 2012 (riesgos "
                "laborales), que se cita para el traslado, solo está cargado el art. 1.",
            ),
            _lo_que_dice(
                {"plantilla": "CO-G06"},
                "CONFORME A LA LEY 1392 DE 2010 (ENFERMEDADES HUÉRFANAS)",
                "SIN_TEXTO",
                "—",
                "La Ley 1392 está en el catálogo sin artículos.",
            ),
        ],
        "normas_por_cargar": [
            "Ley 1751 de 2015, arts. 6, 10 y 14, y los parágrafos del art. 15 (cómo se excluye "
            "un servicio)",
            "Ley 100 de 1993, art. 164",
            "Res. 2765 de 2025: el listado de procedimientos y el art. 109, que nombra su art. 33",
            "Ley 1392 de 2010; Ley 1562 de 2012, art. 11; la norma vigente del traslado "
            "asistencial (la Res. 1043 de 2006 que cita la plantilla está derogada desde 2013)",
            "Sentencias T-760 de 2008 y C-313 de 2014: el pasaje que se cita, con su texto",
        ],
    },
    # ══════════════════════════════════════════════════════════════════════════
    "CL": {
        "nombre": "Pertinencia clínica",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": {"conceptos": 31, "valor": 22264675},
        "que_prueba_la_entidad": [
            "Por qué el servicio no era pertinente para ese paciente: el diagnóstico y la "
            "condición clínica que no lo justificaban, con el registro de la historia que lo "
            "muestra.",
            "Con qué criterio técnico-científico lo dice (guía, evidencia), frente a la "
            "indicación que dejó el médico tratante en la historia.",
            "Que usa la causal CL del Manual Único, renglón por renglón. En la CL5301, que lo "
            "atendido no fue urgencia según la norma.",
        ],
        "defensa_juridica": [
            _cita(
                _LEY_1751,
                "17",
                "Se garantiza la autonomía de los profesionales de la salud para adoptar "
                "decisiones sobre el diagnóstico y tratamiento de los pacientes que tienen a su "
                "cargo",
                "La decisión de diagnóstico y tratamiento es del médico tratante.",
            ),
            _cita(
                _LEY_1751,
                "17",
                "Esta autonomía será ejercida en el marco de esquemas de autorregulación, la "
                "ética, la racionalidad y la evidencia científica",
                "La autonomía se sostiene con la evidencia y la racionalidad que muestra la "
                "historia: por eso la defensa empieza por el hecho clínico, no por la ley.",
            ),
            _cita(
                _LEY_1751,
                "17",
                "Se prohíbe todo constreñimiento, presión o restricción del ejercicio "
                "profesional que atente contra la autonomía de los profesionales de la salud",
                "Contra la glosa que, sin un criterio clínico que se le oponga, pretende cambiar "
                "la conducta del tratante.",
            ),
            _cita(
                _LEY_1438,
                "105",
                "la garantía que el profesional de la salud pueda emitir con toda libertad su "
                "opinión profesional con respecto a la atención y tratamiento de sus pacientes "
                "con calidad",
                "La misma autonomía, en la Ley 1438.",
            ),
            _cita(
                _LEY_1164,
                "26",
                "El acto profesional se caracteriza por la autonomía profesional y la relación "
                "entre el profesional de la salud y el usuario",
                "El acto del tratante nace de su relación con el paciente, que la revisión de "
                "la cuenta no tiene.",
            ),
            _cita(
                _LEY_1164,
                "26",
                "Esta relación de asistencia en salud genera una obligación de medio, basada en "
                "la competencia profesional",
                "La obligación del médico es de medio: una complicación o un reingreso no "
                "prueban por sí solos que la atención no fuera pertinente.",
            ),
            _cita(
                _R1995,
                "1",
                "en el cual se registran cronológicamente las condiciones de salud del paciente, "
                "los actos médicos y los demás procedimientos ejecutados por el equipo de salud",
                "La historia clínica es donde está el acto médico: ahí se busca la indicación "
                "de lo glosado.",
            ),
            _cita(
                _R1995,
                "3",
                "Racionalidad científica: es la aplicación de criterios científicos en el "
                "diligenciamiento y registro de las acciones en salud brindadas a un usuario, de "
                "modo que evidencie en forma lógica, clara y completa el procedimiento que se "
                "realizó",
                "La historia tiene que mostrar el porqué de forma lógica, clara y completa. Si "
                "lo muestra, es la prueba; si no, la glosa tiene base.",
            ),
            _cita(
                _D780,
                "2.5.3.2.3",
                "Denomínase como tal a todas las acciones realizadas a una persona con patología "
                "de urgencia y que tiendan a estabilizarla en sus signos vitales",
                "Contra la CL5301 (lo atendido no fue urgencia): qué es atención inicial de "
                "urgencia.",
            ),
            _cita(
                _LEY_1438,
                "57",
                "se acudirá a la Superintendencia Nacional de Salud, bien sea en uso de la "
                "facultad de conciliación o jurisdiccional a elección del prestador",
                "Si persiste el desacuerdo sobre la pertinencia, la conciliación ante la "
                "Superintendencia: es lo que dice la norma (el módulo CL cita el art. 23 del "
                "Decreto 4747, P-290).",
            ),
            _TAXATIVAS,
            _NO_HAY_GLOSA_NUEVA,
        ],
        "defensa_administrativa": [
            "La causal: CL discute la pertinencia. Si la glosa discute el precio o la cantidad, "
            "es TA o FA, y se responde con esos mapas.",
            "La historia del episodio con los folios de lo glosado: la orden médica, las "
            "evoluciones, la nota operatoria o la descripción quirúrgica, y los resultados que "
            "motivaron la conducta.",
            "Si la estancia se alargó por un trámite de la entidad (autorización, remisión), la "
            "fecha de la solicitud y la de su respuesta.",
        ],
        "defensa_clinica": [
            "Si hay nota operatoria, descripción quirúrgica o protocolo, la defensa empieza por "
            "ahí: los hallazgos transcritos del documento, el folio y la fecha, y por qué ese "
            "hallazgo exigía ese material o esa conducta en este paciente. La ley va al cierre "
            "(regla 0 del módulo CL).",
            "La indicación concreta del paciente que justificó la conducta, con los datos de la "
            "historia, no una defensa general.",
            "Si la entidad invoca una guía de práctica clínica, se confronta con el caso: por "
            "qué la conducta fue procedente en este paciente.",
            "Si la historia no permite sostener la pertinencia, se dice. Inventar una "
            "justificación clínica compromete la historia como documento médico-legal.",
            "La decisión clínica es de la médica auditora.",
        ],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "El servicio no es pertinente para el diagnóstico.",
                "se_responde": "Con el hecho clínico de la historia (folio y fecha) y, al cierre, "
                "la autonomía del tratante ejercida con evidencia. Si la historia no lo sostiene, "
                "se acepta.",
                "con": [(_LEY_1751, "17"), (_LEY_1438, "105"), (_R1995, "3")],
            },
            {
                "la_entidad_dice": "La conducta no sigue la guía de práctica clínica.",
                "se_responde": "Se confronta la guía con el caso: qué tenía el paciente que hizo "
                "procedente esa conducta. La autonomía se ejerce con la evidencia científica, y "
                "la respuesta también. Que las guías sean solo recomendativas no está en una "
                "norma cargada (P-290).",
                "con": [(_LEY_1751, "17")],
            },
            {
                "la_entidad_dice": "La estancia se prolongó sin justificación.",
                "se_responde": "Con las evoluciones de cada día y los criterios de egreso. Si la "
                "demora fue por un trámite de la entidad, se muestra con sus fechas: ese trámite "
                "es de la entidad.",
                "con": [(_R1995, "3"), (_D780, "2.5.3.1.4")],
            },
            {
                "la_entidad_dice": "No fue urgencia (CL5301).",
                "se_responde": "Con el triage, la nota de ingreso y los signos que la muestran, "
                "frente a lo que el decreto llama atención inicial de urgencia.",
                "con": [(_D780, "2.5.3.2.3")],
            },
            {
                "la_entidad_dice": "Hubo una complicación, o un reingreso por la misma causa.",
                "se_responde": "La obligación del médico es de medio: se muestra que la atención "
                "siguió la indicación y, si el reingreso fue un evento nuevo, su propia "
                "indicación.",
                "con": [(_LEY_1164, "26")],
            },
        ],
        "ratificacion": [
            "Si ratifica sin rebatir el hecho clínico ni el folio, se pide la conciliación y, si "
            "persiste el desacuerdo, se acude a la Superintendencia.",
            "Si ratifica con otro motivo, es una glosa nueva: no se puede, salvo que salga de "
            "un hecho nuevo de la respuesta.",
        ],
        "cuando_conviene_aceptar": [
            "Cuando la historia no muestra la indicación de lo glosado y no hay cómo conseguirla.",
            "Cuando la médica auditora concluye que la conducta no era pertinente para ese "
            "paciente.",
            "Cuando lo glosado no se hizo o no es lo que muestra la historia (eso suele ser FA).",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"prompt": "SYSTEM_CL"},
                "Cita siempre Art. 17 Ley 1751/2015 + Res. 1995/1999 (historia clínica).",
                "SOSTENIDA",
                "Ley 1751 de 2015, art. 17; Res. 1995 de 1999, arts. 1 y 3",
                "Los dos están cargados y dicen eso: la autonomía para decidir el diagnóstico y "
                "el tratamiento, y qué es la historia clínica.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_CL"},
                "P4. RECIÉN AQUÍ la Ley 1751/2015 Art. 17 y la Ley 1438/2011 Art. 105, COMO "
                "CIERRE.",
                "SOSTENIDA",
                "Ley 1751, art. 17; Ley 1438, art. 105",
                "Los dos garantizan la autonomía, y el art. 17 dice que se ejerce con «la "
                "evidencia científica»: el orden del módulo (primero el hecho clínico, la ley al "
                "cierre) va con eso.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_CL"},
                "Cierra solicitando conciliación de auditoría médica conjunta (Art. 23 Dec. "
                "4747/2007).",
                "SIN_SUSTENTO",
                "Decreto 4747 de 2007, art. 23; Ley 1438 de 2011, art. 57",
                "El art. 23 del Decreto 4747 es el viejo trámite de glosas: no habla de una "
                "auditoría médica conjunta ni de conciliación, y dice que si persiste el "
                "desacuerdo se acude a la Superintendencia. Además, no se compiló en el 780 "
                "(P-285). La conciliación está en el art. 57 de la Ley 1438: «en uso de la "
                "facultad de conciliación o jurisdiccional».",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_CL"},
                "admiten excepción ante la condición concreta del paciente (Sentencia "
                "T-121/2015; Art. 17 Ley 1751/2015)",
                "SIN_SUSTENTO",
                "Sentencia T-121 de 2015 (ficha del catálogo); Ley 1751, art. 17",
                "La ficha verificada de la T-121 de 2015 dice que trata de la autorización de "
                "los procedimientos que ordena el tratante, y que «NO trata sobre las Guias de "
                "Practica Clinica ni sobre su caracter recomendativo». El art. 17 dice que la "
                "autonomía se ejerce con «la evidencia científica»; no dice que las guías sean "
                "recomendativas.",
            ),
            _lo_que_dice(
                {"plantilla": "CL-G01"},
                "ARTÍCULO 17 DE LA LEY 23 DE 1981 (CÓDIGO DE ÉTICA MÉDICA)",
                "SIN_TEXTO",
                "—",
                "De la Ley 23 de 1981 solo está cargado el art. 34 (la historia clínica). Hay "
                "que comprobar que el art. 17 trate de la autonomía.",
            ),
            _lo_que_dice(
                {"plantilla": "CL-G01"},
                "RATIFICADA POR LA CORTE CONSTITUCIONAL EN SENTENCIA C-313 DE 2014",
                "SIN_TEXTO",
                "—",
                "La C-313 de 2014 fue la revisión previa del proyecto de la Ley 1751. El "
                "catálogo la tiene con un resumen, no con su texto.",
            ),
            _lo_que_dice(
                {"plantilla": "CL-G10"},
                "EL ACTO MÉDICO SOLO PUEDE SER REVISADO Y CONTRADICHO POR OTRO MÉDICO CON "
                "FUNDAMENTACIÓN CIENTÍFICA EXPLÍCITA",
                "A_MEDIAS",
                "Ley 1164 de 2007, art. 26; Res. 2284 de 2023, art. 5",
                "Ninguna norma cargada lo dice así. El art. 26 de la Ley 1164 dice que el acto "
                "profesional se caracteriza por la autonomía; el art. 5 de la Res. 2284 dice que "
                "la auditoría de las cuentas le corresponde a la entidad, sin decir quién la "
                "hace.",
            ),
            _lo_que_dice(
                {"plantilla": "CL-G03"},
                "POR LA RESOLUCIÓN 1552 DE 2013 Y POR EL ARTÍCULO 23 DE LA LEY 1122 DE 2007",
                "SIN_TEXTO",
                "—",
                "La Res. 1552 de 2013 no está en el catálogo, y de la Ley 1122 solo está cargado "
                "el art. 13.",
            ),
            _lo_que_dice(
                {"plantilla": "CL-G05"},
                "CONFORME A LA RESOLUCIÓN 2438 DE 2018",
                "SIN_TEXTO",
                "—",
                "No está en el catálogo (MIPRES): hay que comprobar si rige.",
            ),
            _lo_que_dice(
                {"plantilla": "CL-G02"},
                "CUMPLE CON LOS ESTÁNDARES DE LA RESOLUCIÓN 3100 DE 2019, EL DECRETO 1011 DE 2006",
                "SIN_TEXTO",
                "—",
                "Están en el catálogo sin artículos. La frase de la acreditación del HUS («ÚNICO "
                "HOSPITAL DEL NORORIENTE COLOMBIANO…») es un dato del hospital: que el área la "
                "confirme.",
            ),
        ],
        "normas_por_cargar": [
            "Ley 23 de 1981 (Código de Ética Médica), art. 17",
            "Si se quiere sostener que las guías de práctica clínica son recomendativas, la "
            "norma o la sentencia que lo diga, con su texto: la ficha de la T-121 de 2015 dice "
            "que no trata de eso",
            "Ley 1122 de 2007, art. 23, y Res. 1552 de 2013",
            "Res. 3100 de 2019 y Decreto 1011 de 2006, con sus artículos",
            "Res. 2438 de 2018 (MIPRES), o la que rija hoy",
        ],
    },
    # ══════════════════════════════════════════════════════════════════════════
    # En las glosas FA de cantidades, de un servicio incluido en otro o de cobro doble,
    # el banco FA no se sirve como ejemplo (`few_shot_gold.objecion_fa_que_no_es_de_forma`,
    # 30-09-2026, aprobado por Yesid): sus plantillas son de la forma de la factura, la
    # radicación, los RIPS y los términos.
    "FA": {
        "nombre": "Facturación",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": {"conceptos": 84, "valor": 19607695},
        "que_prueba_la_entidad": [
            "Cuál es la diferencia entre lo facturado y lo que muestran los soportes "
            "(cantidades, días, unidades), renglón por renglón.",
            "Si dice que el servicio está incluido en otro (paquete, derechos de sala, atención "
            "agrupada): en qué cláusula, anexo o norma está incluido.",
            "Si dice que se cobró dos veces (FA2702) o que ya lo pagó (FA2805): la otra factura "
            "o el pago, con su número y su fecha.",
            "Si dice que no se descontaron copagos o cuotas moderadoras (FA2006): lo que de "
            "verdad se recaudó.",
            "Que glosó dentro de los 20 días hábiles, con la causa específica del Manual Único "
            "y sin porcentajes globales.",
        ],
        "defensa_juridica": [
            _cita(
                _R2284,
                "4",
                "deberán identificar las causas específicas de glosas conforme con lo "
                "establecido en el Manual Único",
                "Contra la glosa genérica: la entidad tiene que decir la causa específica (qué "
                "renglón, qué cantidad, qué paquete).",
            ),
            _TAXATIVAS,
            _SIN_PORCENTAJES,
            _cita(
                _R1995,
                "1",
                "en el cual se registran cronológicamente las condiciones de salud del paciente, "
                "los actos médicos y los demás procedimientos ejecutados por el equipo de salud",
                "Lo facturado se prueba con la historia: cada acto y cada procedimiento queda "
                "registrado.",
            ),
            _cita(
                _R1995,
                "3",
                "los registros de la prestación de los servicios en salud deben consignarse en "
                "la secuencia cronológica en que ocurrió la atención",
                "Contra la duplicidad aparente: la historia muestra cada evento con su fecha y "
                "su hora.",
            ),
            _cita(
                _CC_1602,
                None,
                "Todo contrato legalmente celebrado es una ley para los contratantes",
                "Lo que el contrato pacta aparte, o dentro de un paquete, es lo que se cobra.",
            ),
            _cita(
                _LEY_1438,
                "57",
                "dentro de los veinte (20) días hábiles siguientes a la presentación de la "
                "factura con todos sus soportes",
                "El plazo de la entidad para glosar (plantilla FA-G06).",
            ),
            _NO_HAY_GLOSA_NUEVA,
            _INTERESES_POR_GLOSA_INFUNDADA,
            _cita(
                _LEY_1438,
                "56",
                "El no pago dentro de los plazos causará intereses moratorios a la tasa "
                "establecida para los impuestos administrados por la Dirección de Impuestos y "
                "Aduanas Nacionales (DIAN)",
                "La tasa de los intereses de mora en salud es la de los impuestos de la DIAN. El "
                "art. 2.5.3.4.5.7 del Decreto 780 remite a este inciso.",
            ),
            _cita(
                _D780,
                "2.5.3.4.5.8",
                "En los acuerdos de voluntades se podrán incluir cláusulas que permitan efectuar "
                "reconocimientos económicos ante acciones dilatorias frente al flujo de recursos",
                "Los reconocimientos económicos por glosa injustificada proceden si el contrato "
                "los pactó.",
            ),
        ],
        "defensa_administrativa": [
            "El contrato y su anexo: si el servicio está pactado aparte o dentro de un paquete "
            "(el bloque contractual del motor).",
            "Lo que prueba cada cantidad: la hoja de gastos, el registro de administración de "
            "medicamentos, el sticker del implante, los informes de cada procedimiento, las "
            "evoluciones.",
            "En el cobro doble (FA2702) o lo ya pagado (FA2805): la otra factura, la nota "
            "crédito o el pago. Si de verdad se cobró dos veces, se acepta.",
            "En los copagos y las cuotas moderadoras (FA2006): lo recaudado, usuario por usuario.",
            "El RIPS validado, con su CUV, que tiene que cuadrar con la factura (Res. 948 de "
            "2026; antes, la Res. 2275 de 2023).",
        ],
        "defensa_clinica": [
            "Si la entidad dice que dos cobros son el mismo acto, los registros de cada uno con "
            "su fecha u hora y su indicación (informes de procedimiento, lecturas, "
            "evoluciones).",
            "Sin esos registros a la vista, no se niega la duplicidad: el hospital verifica el "
            "registro de cada uno y lo pone a disposición de la entidad en la mesa de "
            "conciliación (módulo FA, caso real del 30-09-2026).",
            "Si la glosa discute el criterio clínico de un examen o de un comanejo, eso es "
            "pertinencia: va por el mapa CL y lo valida la médica auditora.",
        ],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "La cantidad facturada no corresponde a la que muestran los "
                "soportes.",
                "se_responde": "Se muestra el registro de cada unidad. Si la diferencia es real, "
                "se acepta la diferencia.",
                "con": [(_R1995, "1"), (_R2284, "4")],
            },
            {
                "la_entidad_dice": "El servicio está incluido en otro (paquete, derechos de sala).",
                "se_responde": "Se muestra la cláusula o el anexo que lo pacta aparte. Si el "
                "contrato lo incluye en el paquete, se acepta.",
                "con": [(_CC_1602, None)],
            },
            {
                "la_entidad_dice": "Se cobró dos veces (doble facturación).",
                "se_responde": "Con la otra factura y los registros de cada evento: si son dos "
                "actos distintos, cada uno con su fecha y su indicación. Si es el mismo, se "
                "acepta.",
                "con": [(_R1995, "3")],
            },
            {
                "la_entidad_dice": "Glosa sin precisar el renglón ni la cantidad.",
                "se_responde": "Se le pide la causa específica del Manual Único: sin ella, la "
                "glosa no se sostiene.",
                "con": [(_R2284, "4")],
            },
            {
                "la_entidad_dice": "Glosa de nuevo la misma factura, con otro motivo.",
                "se_responde": "No se puede, salvo que el motivo salga de un hecho nuevo de la "
                "respuesta del HUS.",
                "con": [(_LEY_1438, "57")],
            },
        ],
        "ratificacion": [
            "Si ratifica sin rebatir los registros (cantidades, fechas), se pide la "
            "conciliación: el hospital pone los registros a disposición de la entidad en la "
            "mesa.",
            "Si ratifica con otro motivo, es una glosa nueva: no se puede, salvo que salga de "
            "un hecho nuevo de la respuesta.",
        ],
        "cuando_conviene_aceptar": [
            "Cuando la cantidad facturada pasa la que muestran los registros.",
            "Cuando el contrato incluye el servicio en el paquete o en los derechos de sala y "
            "se cobró aparte.",
            "Cuando de verdad se cobró dos veces, o la entidad ya lo había pagado.",
            "Cuando no se descontó un copago o una cuota moderadora que sí se recaudó.",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"plantilla": "FA-G05"},
                "20 DÍAS HÁBILES PARA FORMULAR LA GLOSA, 15 DÍAS HÁBILES PARA RESPONDER, 10 DÍAS "
                "HÁBILES PARA RESOLVER",
                "SOSTENIDA",
                "Ley 1438 de 2011, art. 57",
                "Corregido el 02-12-2026, sin preguntar, por la regla «No inventar»: decía 30, "
                "15 y 30 días. El art. 57 dice veinte (20), quince (15) y diez (10).",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G06"},
                "DENTRO DE LOS VEINTE (20) DÍAS HÁBILES SIGUIENTES A LA PRESENTACIÓN DE LA "
                "FACTURA CON TODOS SUS SOPORTES",
                "SOSTENIDA",
                "Ley 1438 de 2011, art. 57",
                "Corregido el 02-12-2026: la cita entre comillas decía «TREINTA (30)», el número "
                "del art. 23 del Decreto 4747. Con «VEINTE (20)» es el texto literal del art. 57.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G06"},
                "SE ENTIENDE COMO ACEPTACIÓN TÁCITA DE LA FACTURA POR EL PAGADOR",
                "A_MEDIAS",
                "Ley 1438, art. 57; Decreto 780, art. 2.5.3.4.4.3",
                "Lo mismo que el texto fijo RE9502 (P-288, pregunta 1): la aceptación tácita "
                "está en el art. 2.5.3.4.4.3 del Decreto 780, que la plantilla no cita; el art. "
                "57 no la menciona.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G05"},
                "LA GLOSA NO IDENTIFICA CON PRECISIÓN LA CAUSAL Y SUBCAUSAL ESPECÍFICA",
                "SOSTENIDA",
                "Res. 2284 de 2023, art. 4",
                "El parágrafo del art. 4 obliga a identificar las causas específicas de glosa.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G07"},
                "UNA VEZ FORMULADAS LAS GLOSAS A UNA FACTURA NO SE PODRÁN FORMULAR NUEVAS GLOSAS "
                "A LA MISMA FACTURA",
                "SOSTENIDA",
                "Ley 1438 de 2011, art. 57",
                "La cita es literal: es la frase del art. 57 que prohíbe glosar dos veces la "
                "misma factura.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G09"},
                "ARTÍCULO 884 DEL CÓDIGO DE COMERCIO (INTERÉS BANCARIO CORRIENTE INCREMENTADO EN "
                "UNA MITAD)",
                "SIN_SUSTENTO",
                "Decreto 780, art. 2.5.3.4.5.7; Ley 1438, art. 56",
                "El art. 884 dice eso, pero es la regla general de los negocios mercantiles. "
                "Para la mora en el pago de servicios de salud, el 2.5.3.4.5.7 del Decreto 780 "
                "manda liquidar con el art. 4 del Decreto-ley 1281 de 2002 y el inciso 2 del "
                "art. 56 de la Ley 1438: la tasa de los impuestos de la DIAN.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G09"},
                "HABRÁ LUGAR A RECONOCIMIENTOS ECONÓMICOS ANTE ACCIONES DILATORIAS DEL FLUJO DE "
                "RECURSOS",
                "A_MEDIAS",
                "Decreto 780, art. 2.5.3.4.5.8",
                "El artículo dice que en los acuerdos de voluntades «se podrán incluir "
                "cláusulas»: hay reconocimiento si el contrato lo pactó. Además, la plantilla lo "
                "cita como «del Decreto 441 de 2022» (P-285).",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G01"},
                "(III) RESOLUCIÓN 2275 DE 2023 (FEV EN EL SECTOR SALUD)",
                "DEROGADA",
                "Res. 948 de 2026, art. 23",
                "La Res. 948 de 2026 derogó la 2275 de 2023 desde el 14-05-2026. Lo mismo en "
                "FA-G02 y FA-G03; desde qué fecha se usa la 948 está en la P-285.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G03"},
                "LA RESOLUCIÓN 2275 DEL 28 DE DICIEMBRE DE 2023 Y LA RESOLUCIÓN 2335 DE 2023",
                "SIN_SUSTENTO",
                "Res. 2335 de 2023 (ficha del catálogo); Res. 948 de 2026, art. 1",
                "La ficha de la Res. 2335, con su objeto cotejado en el PDF de MinSalud, dice que "
                "trata de la ejecución, el seguimiento y el ajuste de los acuerdos de voluntades, "
                "«no para RIPS». El RIPS lo reglamenta hoy la Res. 948 de 2026 (art. 1). La FA-G01 "
                "también la cita para el RIPS.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G08"},
                "(Y EL ACUERDO 260 DE 2004 DEL CNSSS PARA AFILIADOS DEL CONTRIBUTIVO) ESTABLECE "
                "QUE LOS PAGOS COMPARTIDOS SE CONSIDERAN PARTE DEL PAGO AL PRESTADOR ÚNICAMENTE "
                "CUANDO EXISTE RECAUDO EFECTIVO",
                "SIN_TEXTO",
                "—",
                "El Decreto 441 de 2022 está en el catálogo sin artículos, y el Acuerdo 260 de "
                "2004 no está: no se pudo comprobar.",
            ),
            _lo_que_dice(
                {"plantilla": "FA-G10"},
                "LA GLOSA GENÉRICA O CARENTE DE FUNDAMENTACIÓN ES NULA",
                "A_MEDIAS",
                "Res. 2284 de 2023, art. 4",
                "Ninguna norma cargada dice que la glosa genérica sea «nula». El art. 4 dice que "
                "se deben identificar las causas específicas y que la glosa infundada causa "
                "intereses de mora. El art. 29 de la Constitución, que se cita al lado, no está "
                "cargado.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_FA"},
                "rige libre valoración Art. 176 CGP",
                "SIN_TEXTO",
                "—",
                "El Código General del Proceso no tiene artículos cargados.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_FA"},
                "material de osteosíntesis de los derechos de sala (Decreto 2423 de 1996 art. 91)",
                "SIN_TEXTO",
                "—",
                "Del Decreto 2423 solo está cargado el art. 87: hay que comprobar que el art. 91 "
                "diga eso.",
            ),
        ],
        "normas_por_cargar": [
            "Código General del Proceso, art. 176; Constitución Política, art. 29",
            "Decreto 2423 de 1996, art. 91",
            "La norma de los copagos y las cuotas moderadoras (el Acuerdo 260 de 2004, o la "
            "que lo reemplace)",
            "Decreto-ley 1281 de 2002, art. 4 (los intereses de mora a los que remite el "
            "2.5.3.4.5.7)",
            "Res. 2335 de 2023, art. 1 (su objeto), para saber si trata del RIPS",
        ],
    },
    # ══════════════════════════════════════════════════════════════════════════
    "PLAZOS": {
        "nombre": "Plazos (de todas las familias)",
        "estado": BORRADOR,
        "validado_por": None,
        "plata_30_09": None,
        "que_prueba_la_entidad": [
            "Que formuló y comunicó la glosa dentro de los 20 días hábiles siguientes a la "
            "presentación de la factura con todos sus soportes.",
            "Que decidió sobre la respuesta del HUS dentro de los 10 días hábiles siguientes "
            "a recibirla.",
        ],
        "defensa_juridica": [
            _cita(
                _LEY_1438,
                "57",
                "dentro de los veinte (20) días hábiles siguientes a la presentación de la "
                "factura con todos sus soportes",
                "El plazo de la entidad para glosar.",
            ),
            _cita(
                _LEY_1438,
                "57",
                "dentro de los quince (15) días hábiles siguientes a su recepción",
                "El plazo del HUS para responder.",
            ),
            _cita(
                _LEY_1438,
                "57",
                "dentro de los diez (10) días hábiles siguientes a la recepción de la "
                "respuesta, decidirá si levanta total o parcialmente las glosas o las deja "
                "como definitivas",
                "El plazo de la entidad para levantar o ratificar.",
            ),
            _cita(
                _D780,
                "2.5.3.4.4.3",
                "o tácita, si vencidos los plazos establecidos en el artículo 57 de la Ley "
                "1438 de 2011, la entidad no formula y comunica al prestador o proveedor las "
                "glosas o no se pronuncia sobre el levantamiento total o parcial de estas",
                "Si la entidad glosa fuera de plazo, o no se pronuncia a tiempo sobre la "
                "respuesta, la factura queda aceptada tácitamente.",
            ),
            _cita(
                _D780,
                "2.5.3.4.4.4",
                "constituirá un título valor exigible por los valores aceptados",
                "La factura aceptada, expresa o tácitamente, es título valor.",
            ),
            _cita(
                _D780,
                "2.5.3.4.4.2",
                "si transcurridos los plazos previstos en el artículo 57 de la Ley 1438 de "
                "2011, el prestador de servicios de salud no se pronuncia respecto de las "
                "glosas formuladas",
                "El otro lado: si el HUS no responde dentro de los 15 días hábiles, la glosa "
                "queda aceptada.",
            ),
            _NO_HAY_GLOSA_NUEVA,
            _INTERESES_POR_GLOSA_INFUNDADA,
        ],
        "defensa_administrativa": [
            "Las fechas, con su fuente: la radicación de la factura con todos sus soportes, "
            "la notificación de la glosa, la respuesta del HUS y la decisión de la entidad.",
            "Los días hábiles se cuentan con los festivos; el motor muestra el cómputo con "
            "sus dos extremos.",
            "En las facturas viejas, la norma de su época (la transitoriedad de la Res. 2284 "
            "de 2023, que cambió la Res. 1885 de 2024: el grupo 1 desde el 01-02-2025).",
        ],
        "defensa_clinica": ["No aplica."],
        "argumentos_de_la_entidad": [
            {
                "la_entidad_dice": "La glosa está en término.",
                "se_responde": "Se muestran las dos fechas y el cómputo en días hábiles.",
                "con": [(_LEY_1438, "57")],
            },
            {
                "la_entidad_dice": "La glosa queda ratificada (definitiva).",
                "se_responde": "Si la decisión llegó después de los 10 días hábiles, la "
                "factura quedó aceptada tácitamente. Si llegó a tiempo, se pide la "
                "conciliación y se va a la Superintendencia si persiste el desacuerdo.",
                "con": [(_LEY_1438, "57"), (_D780, "2.5.3.4.4.3")],
            },
        ],
        "ratificacion": [
            "La ratificación es la decisión de dejar la glosa como definitiva, y tiene su "
            "plazo de 10 días hábiles.",
        ],
        "cuando_conviene_aceptar": [
            "Si el HUS no respondió dentro de los 15 días hábiles, la norma da la glosa por "
            "aceptada: ahí no hay defensa de plazo para el hospital, y el auditor debe "
            "saberlo antes de responder.",
        ],
        "lo_que_hoy_dice_el_motor": [
            _lo_que_dice(
                {"texto_fijo": "generar_texto_extemporanea"},
                "HA OPERADO DE PLENO DERECHO EL FENÓMENO JURÍDICO DE LA ACEPTACIÓN TÁCITA DE LA FACTURA",
                "A_MEDIAS",
                "Ley 1438, art. 57; Decreto 780, art. 2.5.3.4.4.3",
                "El texto fijo de la glosa extemporánea (RE9502) apoya la aceptación tácita "
                "solo en el art. 57 de la Ley 1438, que fija los 20 días. La aceptación tácita "
                "está en el art. 2.5.3.4.4.3 del Decreto 780 (Decreto 441 de 2022), que el "
                "texto no cita.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                'NUNCA afirmar que "el silencio de la EPS se entiende como aceptación tácita"',
                "SIN_SUSTENTO",
                "Decreto 780, art. 2.5.3.4.4.3",
                "La regla 8.undecies prohíbe decir lo que el decreto sí dice de la factura: si "
                "la entidad glosa fuera de plazo o no se pronuncia a tiempo sobre el "
                "levantamiento, la factura queda aceptada tácitamente. Choca, además, con el "
                "texto fijo RE9502 del motor.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                "los plazos del TRÁMITE de glosas (20 días formulación, 15 respuesta IPS, 10 "
                "decisión) son del Art. 57 de la Ley 1438/2011",
                "SOSTENIDA",
                "Ley 1438 de 2011, art. 57",
                "Son los plazos del art. 57.",
            ),
            _lo_que_dice(
                {"prompt": "SYSTEM_BASE"},
                "Art. 23 (trámite de glosas: términos, prohibición de glosar dos veces",
                "NUMERO_VIEJO",
                "Ley 1438 de 2011, art. 57",
                "El art. 23 del Decreto 4747 no se compiló en el 780; el trámite está en el "
                "art. 57 de la Ley 1438 (P-285).",
            ),
        ],
        "normas_por_cargar": [],
    },
}


def _plano(texto: str) -> str:
    """Minúsculas, sin tildes y sin signos: para comparar el pedazo con el artículo."""
    s = unicodedata.normalize("NFD", str(texto or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s)).strip()


def texto_de_la_cita(norma: str, articulo: str | None) -> str:
    """El texto del artículo en el catálogo (o el de la norma, si no tiene artículos)."""
    from app.services.normativa_completa import _TODAS_LAS_NORMAS

    ficha = _TODAS_LAS_NORMAS.get(norma) or {}
    if articulo is None:
        return str(ficha.get("texto") or "")
    art = (ficha.get("articulos") or {}).get(str(articulo)) or {}
    return str(art.get("texto") or "") if isinstance(art, dict) else ""


def esta_en(fragmento: str, fuente: str) -> bool:
    """¿El pedazo está en el texto del motor? Sin mirar los saltos de renglón ni los
    espacios de más: en el código, una frase del prompt puede ir partida en renglones."""
    return " ".join(fragmento.split()) in " ".join(str(fuente or "").split())


def la_cita_es_literal(cita: dict) -> bool:
    """¿El pedazo que el mapa le atribuye al artículo está, letra por letra, en su texto?"""
    texto = texto_de_la_cita(cita["norma"], cita.get("articulo"))
    return bool(texto) and _plano(cita["dice"]) in _plano(texto)
