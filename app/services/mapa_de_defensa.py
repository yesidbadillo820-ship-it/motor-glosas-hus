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
conteste los mapas son BORRADOR. Los cambios que proponen los hallazgos van en la P-288.

EL ORDEN. «Empezando por las que más plata mueven» (sección 9 del plan). La plata sale
de la medición del 30-09-2026 (`tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd`, 90 días, CSV
`data\\conteos\\conteo_glosas_20260930_1314.csv` del PC, en `BITACORA.md`): entre las
glosas con código, TA, SO y AU son el 90 % de la plata. Va también el mapa de los
PLAZOS, que es de todas las familias.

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

#: Lo que los hallazgos le piden decidir a Jurídica antes de cambiar el motor (P-288).
#: Mientras no conteste, el motor sigue como está.
PREGUNTAS = [
    "Plazos: ¿el motor debe apoyar la aceptación tácita de la factura en el art. "
    "2.5.3.4.4.3 del Decreto 780 de 2016, y quitar la regla que hoy le prohíbe a la IA "
    "mencionarla (8.undecies)? El texto fijo de la glosa extemporánea ya la afirma, "
    "solo con el art. 57 de la Ley 1438.",
    "Autorizaciones: ¿se cambia el «silencio administrativo positivo» del módulo AU por lo "
    "que dicen la Res. 2335 de 2023 (arts. 8.4, 9.1.3 y 9.2.2: la entidad «no podrá "
    "formular glosa») y el art. 2.5.3.2.7 del Decreto 780 («se entenderá como "
    "autorizado»)?",
    "Tarifas: cuando no hay contrato y la atención no fue de urgencias, de tránsito ni de "
    "un evento catastrófico, ¿qué tarifa defiende el HUS? El art. 2.5.3.6.1 del Decreto "
    "780 solo hace obligatorio el manual SOAT en esos casos.",
    "Tarifas: ¿la Ley 80 de 1993 (art. 27, «en los contratos estatales») le aplica al "
    "contrato del HUS con una EPS, si las ESE contratan por el derecho privado?",
    "Tarifas: ¿cuál es la norma de la UVB de 2026: la Res. 3488 de 2025 de MinHacienda o el "
    "art. 89 de la Ley 2277 de 2022? El motor dice las dos.",
    "Soportes: ¿se quita del módulo SO la orden de citar el art. 177 de la Ley 100 (qué es "
    "una EPS)? ¿Y las plantillas SO-G01, SO-G02 y SO-G04 dejan la Res. 3047 de 2008, "
    "derogada, por la Res. 2284 de 2023?",
]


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
_D780 = "DECRETO 780 DE 2016"
_D2423 = "DECRETO 2423 DE 1996"
_R2284 = "RESOLUCION 2284 DE 2023"
_R1885_24 = "RESOLUCION 1885 DE 2024"
_R2335 = "RESOLUCION 2335 DE 2023"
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
