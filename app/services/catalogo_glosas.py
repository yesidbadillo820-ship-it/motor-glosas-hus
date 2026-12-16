"""Catálogo completo del Manual Único de Devoluciones, Glosas y Respuestas
(Anexo Técnico No. 3) — fuente para la IA.

Este archivo contiene TODOS los códigos oficiales con un RESUMEN de su
definición, de modo que la IA no tenga que adivinar qué significa cada código.

OJO (24-09-2026): es un resumen, NO el texto literal del Manual. Se comprobó en
AU0601, AU0602, CL0101 y SO0601 contra el texto que la entidad pega en la glosa.
Por eso no se le da a la IA entre comillas ni se cita como texto de la Res.
2284: cuando se hizo, el escrito del AU0602 (GL-4634) terminó diciendo «EN LOS
TÉRMINOS DE DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS».
"""

from __future__ import annotations

import re
import unicodedata

# ─── QUÉ SOPORTE PIDE CADA CAUSAL ────────────────────────────────────────
# 26-08-2026. Nueve de cada diez dictámenes del lote del 25 afirmaban cosas de
# la historia clínica sin que hubiera un solo soporte adjunto. El motor avisaba,
# pero con un aviso genérico —«no se encontró el expediente»— que no decía qué
# faltaba, y que por tanto era fácil de ignorar.
#
# Este mapa dice, por familia de causal, cuál es el soporte que de verdad
# resuelve esa glosa. Las llaves son los tipos que produce el indexador de
# soportes (los mismos de _MARCO_LEGAL_SOPORTE en glosa_service).
#
# Regla al leerlo: son los soportes que SIRVEN para esa causal, no una lista
# burocrática. Si la glosa dice «la epicrisis no soporta la estancia», sin
# epicrisis no hay respuesta que valga por bien redactada que esté.
SOPORTE_QUE_PIDE_LA_CAUSAL: dict[str, tuple[str, ...]] = {
    # SOPORTES — la glosa ES sobre el documento que falta.
    "SO": ("historia_clinica", "epicrisis"),
    "SO01": ("epicrisis", "hoja_atencion_urgencias"),
    # 28-10-2026 (Yesid: «dale, arregla el 1 y el 2»; GL-6847 a GL-6849). Estas
    # causales nombran su documento en el Manual Único, y caían en la regla de la
    # familia: la SO0801 de una fluoroscopia «exigía la historia clínica y la
    # epicrisis», el recuadro daba por resuelto lo que no lo estaba y a la IA se
    # le mandaba nombrar la HEV y la EPI. Ahora va primero el documento de la
    # causal (los nombres del Anexo Técnico 2 de la Res. 2284/2023) y después la
    # historia, que también lo puede traer. La SO06 (dispositivos médicos en
    # procedimientos) va con la descripción quirúrgica porque en el HUS la hoja
    # de gasto viene dentro del DQX (lote del Dispensario del 26-10): lo propuso
    # Claude.
    "SO06": ("descripcion_quirurgica", "historia_clinica"),
    "SO07": ("hoja_administracion_medicamentos", "historia_clinica"),
    "SO08": ("pdx", "historia_clinica"),
    # 16-12-2026 (HUS0000585496, SANITAS): la SO21 objeta el número de autorización que
    # trae el RIPS (SO2101 a SO2104), no la historia clínica. Con la historia y la epicrisis
    # el motor buscaba el soporte genérico de las SO, y el escrito de tres SO2103 nombró el
    # resultado, la descripción quirúrgica y la hoja de gasto. Se contesta con el RIPS y con
    # la autorización, que en el HUS va en el PDE o en el OPF; el número lo busca
    # `autorizacion_del_rips`. Lo propuso Claude (G-75).
    "SO21": ("rips", "pde", "otros_procedimientos"),
    "SO37": ("otros_procedimientos", "historia_clinica"),
    "SO39": ("comprobante_recibido_cobro",),
    "SO40": ("registro_anestesia", "historia_clinica"),
    "SO41": ("descripcion_quirurgica", "historia_clinica"),
    "SO58": ("descripcion_quirurgica", "historia_clinica"),
    # 13-10-2026 (batería 9c39ebc3): la SO61 es «campo(s) de RIPS con
    # inconsistencias». Caía en la regla de la familia (historia y epicrisis),
    # así que la IA nunca recibía el RIPS aunque estuviera en el servidor, y
    # desde la decisión de Yesid de ese día afirmar lo que dice un RIPS que no
    # se leyó deja el escrito NO LISTO. Se compara contra la atención: el RIPS
    # primero, después la historia.
    "SO61": ("rips", "historia_clinica"),
    # AUTORIZACIÓN — se prueba con la autorización o con la historia que la
    # registra; en urgencias, con la hoja de atención.
    "AU": ("historia_clinica", "hoja_atencion_urgencias"),
    # PERTINENCIA — la decisión clínica vive en la historia.
    "CL": ("historia_clinica", "epicrisis"),
    "PE": ("historia_clinica", "epicrisis"),
    # MEDICAMENTOS E INSUMOS — la hoja de administración es la prueba de que
    # se aplicó.
    "ME": ("hoja_administracion_medicamentos", "historia_clinica"),
    "IN": ("hoja_administracion_medicamentos", "historia_clinica"),
    # FACTURACIÓN Y TARIFA — se prueban con la factura y sus RIPS.
    "FA": ("factura_electronica", "rips"),
    "TA": ("factura_electronica",),
    # DEVOLUCIÓN — la constancia de radicación es lo que discute.
    "DE": ("factura_electronica", "cuv"),
}


# 24-11-2026 (P-250) — EL XML DE LA FACTURA ES LA FACTURA ELECTRÓNICA.
# El XML que valida la DIAN (el AttachedDocument, «xml_cufe»: `ad0900…xml`) es
# la factura electrónica de venta; el PDF es solo su representación gráfica.
# El motor solo contaba el PDF (`FEV_…`), y en cada glosa de tarifa (TA, FA,
# DE) con el XML en el expediente decía «Falta la factura electrónica… ⛔ NO
# RADICAR TODAVÍA». Salió en la HUS0000574344 (PROTEGER). Yesid, ese día: «para
# mañana no quiero trabas ni peros». Lo aplicó Claude (G-56); queda en P-250.
LO_CUMPLE_TAMBIEN: dict[str, tuple[str, ...]] = {"factura_electronica": ("xml_cufe",)}


def cumple_el_pedido(tipo: str, pedidos) -> str:
    """El soporte pedido que ese tipo de documento cumple, o "" si no cumple
    ninguno. El XML de la factura cumple «la factura electrónica»."""
    tipo = str(tipo or "").strip().lower()
    if not tipo:
        return ""
    for pedido in pedidos or ():
        if tipo == pedido or tipo in LO_CUMPLE_TAMBIEN.get(pedido, ()):
            return pedido
    return ""


def la_causal_tiene_su_soporte(pedidos, presentes) -> bool:
    """¿Está en el expediente UNO de los soportes que sirven para la causal?
    (Basta uno: la epicrisis y la hoja de urgencias prueban lo mismo según el
    caso.)"""
    return any(cumple_el_pedido(t, pedidos) for t in presentes or ())


def soportes_que_pide(codigo: str) -> tuple[str, ...]:
    """Los soportes que resuelven esa causal. Del más específico al general.

    Busca primero el código de cuatro caracteres (SO0101 → SO01) y luego el
    prefijo de familia (SO). Un código que no esté en el mapa devuelve vacío:
    no se inventa un requisito que la norma no pide.
    """
    c = str(codigo or "").strip().upper()
    if not c:
        return ()
    # 10-09-2026 — si lo que esta causal exige es un documento que el
    # indexador NO sabe reconocer, se devuelve vacío EN VEZ de caer en la
    # regla general de la familia. Caer daba una respuesta cómoda y falsa:
    # SO4201 pide la lista de precios y terminaba pidiendo historia clínica,
    # que sí estaba, y el panel declaraba resuelto lo que no lo estaba.
    if c in SOPORTE_QUE_EL_MOTOR_NO_VE:
        return ()
    for largo in (4, 2):
        pedido = SOPORTE_QUE_PIDE_LA_CAUSAL.get(c[:largo])
        if pedido:
            return pedido
    return ()


# ─── LO QUE LA CAUSAL PIDE Y EL MOTOR NO PUEDE VER ───────────────────────
# 10-09-2026. Caso real: SO4201, «ausencia/inconsistencia de LISTA DE PRECIOS».
# El mapa de arriba no tenía esa causal, así que caía en la regla general de
# la familia SO y le pedía **historia clínica y epicrisis**. Como las dos
# estaban en el expediente, el panel concluía:
#
#     «Está el soporte que la causal exige.»
#
# Y era falso. Lo que el Dispensario pedía, textual y siete veces, era otra
# cosa: «NO SE EVIDENCIA FRA DE COMPRA Y COTIZACIÓN AVALADA POR SANIDAD
# MILITAR». Ni la historia clínica ni la epicrisis prueban eso.
#
# Lo grave no es que faltara el dato: es que el motor daba una tranquilidad
# falsa sobre $55.882.100. Con «no lo sé» el auditor va y lo busca; con «está
# el soporte» radica confiado y la entidad ratifica pidiendo el documento.
#
# El indexador solo reconoce documentos clínicos y de facturación (historia,
# epicrisis, RIPS, CUV, factura…). Una lista de precios, una factura de compra
# o una cotización avalada NO están en su vocabulario, y no se pueden inventar
# como si estuvieran. Este mapa nombra esos documentos para poder DECIRLO.
SOPORTE_QUE_EL_MOTOR_NO_VE: dict[str, tuple[str, ...]] = {
    # Lista de precios: es documento comercial, no clínico.
    "SO4201": (
        "la lista de precios pactada (anexo tarifario del contrato)",
        "la factura de compra del material",
        "la cotización avalada por la entidad",
    ),
    # Recobros: los soportes de recobro viven fuera del expediente clínico.
    "SO4701": ("los soportes del recobro ante ADRES/ARL",),
    # Evidencia del envío del trámite: es una constancia de radicación.
    "SO4801": ("la constancia del envío del trámite",),
}


def soporte_que_el_motor_no_ve(codigo: str) -> tuple[str, ...]:
    """Los documentos que esta causal exige y que el indexador NO sabe buscar.

    Se devuelven en palabras, no como tipos del indexador, justamente porque
    no existen ahí. Sirven para decirle al auditor QUÉ tiene que revisar él
    mismo — que es más útil que un «no encontrado» genérico y mucho más
    honesto que dar por bueno un documento clínico que no prueba nada.
    """
    return SOPORTE_QUE_EL_MOTOR_NO_VE.get(str(codigo or "").strip().upper(), ())


# ─── CATÁLOGO DE GLOSAS POR FACTURACIÓN (FA) ─────────────────────────────
CODIGOS_FA = {
    "FA": "FACTURACIÓN — Diferencias en cantidad al comparar servicios prestados con facturados; recaudo de copagos no descontados; o errores administrativos en facturación.",
    "FA0101": "Estancia u observación de urgencias: el cargo relacionado/justificado en soportes presenta diferencia con las cantidades facturadas.",
    "FA0102": "Consultas, interconsultas o atenciones domiciliarias facturadas que están INCLUIDAS en la estancia u observación de urgencias de acuerdo con lo pactado.",
    "FA0103": "Estancia u observación de urgencias cobrada que ya está INCLUIDA en una atención agrupada (paquete), de acuerdo con lo pactado.",
    "FA0105": "Servicios o tecnologías facturados que están INCLUIDOS en la estancia u observación de urgencias de acuerdo con lo pactado.",
    "FA0201": "Consulta/interconsulta/atención domiciliaria: el cargo relacionado/justificado en soportes presenta diferencias con las cantidades facturadas.",
    "FA0202": "Consultas o atenciones (visitas) domiciliarias cobradas que se encuentran INCLUIDAS en los honorarios profesionales POST QUIRÚRGICOS. Defensa central: demostrar que el servicio facturado (CUPS específico) NO es visita domiciliaria ni parte del seguimiento del cirujano tratante, sino un servicio intrahospitalario independiente prestado por otra especialidad.",
    "FA0203": "Consultas/atenciones domiciliarias cobradas que ya están INCLUIDAS en una atención agrupada (paquete).",
    "FA0205": "Consultas cobradas que están INCLUIDAS en los honorarios profesionales del procedimiento, de acuerdo con lo pactado.",
    "FA0206": "Interconsulta registrada en la factura que originó la práctica de un procedimiento quirúrgico/intervencionista realizado por el mismo prestador.",
    "FA0301": "Honorarios profesionales en procedimientos quirúrgicos/intervencionistas: el cargo presenta diferencias con las cantidades facturadas.",
    "FA0302": "Honorarios de anestesia: el cargo presenta diferencias con las cantidades facturadas.",
    "FA0303": "Honorarios profesionales cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA0501": "Derechos de sala: el cargo presenta diferencias con las cantidades facturadas.",
    "FA0502": "Tecnologías en salud cobradas que ya están INCLUIDAS en el ítem derechos de sala o materiales quirúrgicos.",
    "FA0503": "Derechos de sala cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA0601": "Dispositivos médicos: el cargo presenta diferencias con las cantidades facturadas.",
    "FA0602": "Dispositivos médicos cobrados que ya están INCLUIDOS en el ítem materiales por grupo quirúrgico.",
    "FA0603": "Dispositivos médicos cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA0701": "Medicamentos o APME: el cargo presenta diferencias con las cantidades facturadas.",
    "FA0702": "Principios activos facturados separadamente cuando fueron dispensados en una presentación combinada.",
    "FA0703": (
        "Medicamentos o APME cobrados que ya están INCLUIDOS en una atención agrupada. "
        "Defensa central: NO es una glosa de forma de la factura — no sirve alegar que la "
        "factura electrónica es válida ante la DIAN. Hay que demostrar UNA de dos cosas "
        "sobre el ítem que la entidad nombra por su código: (a) que el paquete pactado NO "
        "lo incluye, citando el anexo del contrato que lista lo que el paquete cubre; o "
        "(b) que el ítem no es medicamento ni APME —si es un insumo o dispositivo, la "
        "causal aplicable sería otra— y por tanto la causal está mal escogida. Si el "
        "expediente no tiene el anexo del paquete, se pide el soporte antes de responder."
    ),
    "FA0705": "Medicamentos cobrados que ya están INCLUIDOS en el procedimiento quirúrgico.",
    "FA0801": "Apoyo diagnóstico: el cargo presenta diferencias con las cantidades facturadas.",
    "FA0802": "Apoyos diagnósticos facturados separadamente cuando están INCLUIDOS uno en el otro. Defensa central: demostrar que el apoyo diagnóstico (ej. TP, laboratorios, imágenes) es un ESTUDIO INDEPENDIENTE solicitado por criterio médico, NO es un estudio derivado o incluido dentro de otro. Citar Manual Tarifario SOAT (Decreto 2423/1996) como referente.",
    "FA0803": "Apoyos diagnósticos cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA0805": "Apoyos diagnósticos cobrados que ya están INCLUIDOS en el procedimiento quirúrgico o intervencionista.",
    "FA1305": "Factura incluye servicios/tecnologías con cobertura diferente (multiusuario); se glosa lo correspondiente a cobertura distinta.",
    "FA1605": "Factura relaciona una o varias personas que en el momento de la prestación correspondían a otro responsable de pago.",
    "FA1606": (
        "Factura relaciona uno o varios servicios/tecnologías que corresponden a otro "
        "responsable de pago. Defensa central: se responde sobre QUIÉN DEBE PAGAR, no "
        "sobre la forma de la factura — alegar que la factura es válida ante la DIAN deja "
        "la glosa sin contestar. El dato que zanja el asunto es la consulta a la BDUA a la "
        "FECHA DE LA ATENCIÓN, que es donde consta el régimen y la EPS del usuario ese "
        "día. Marco legal: Art. 11 del Decreto 4747 de 2007 — la verificación de derechos "
        "es el procedimiento para identificar a la entidad responsable del pago. Si el "
        "expediente trae el pantallazo de la BDUA, se anexa y se cita su fecha. Si NO lo "
        "trae, NO se afirma el régimen: se pide el soporte, o se le pide a la entidad que "
        "exhiba la consulta BDUA en que funda su afirmación."
    ),
    "FA1905": "Descuentos otorgados que fueron aplicados de manera diferente a lo pactado o no fueron aplicados.",
    "FA2006": "Recaudos efectivos de copagos/cuotas moderadoras no corresponden a lo informado por la entidad responsable de pago.",
    "FA2301": "Otros procedimientos no quirúrgicos: el cargo presenta diferencias con las cantidades facturadas.",
    "FA2302": "Otros procedimientos no quirúrgicos facturados separadamente incluidos en otro.",
    "FA2303": "Otros procedimientos no quirúrgicos cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA2702": "Servicios o tecnologías ya cobrados dentro de la misma u otra factura (doble facturación).",
    "FA2805": "Servicio o tecnología ya pagado por la entidad responsable de pago.",
    "FA3801": "Traslado asistencial: el cargo presenta diferencias con las cantidades facturadas.",
    "FA3803": "Traslado asistencial cobrado que ya está INCLUIDO en una atención agrupada.",
    "FA5103": "Servicio o tecnología incluido en atención agrupada, prestado por otro prestador en caso de urgencias o por proceso de referencia (descuento del paquete).",
    "FA5105": "Servicio o tecnología incluido en atención agrupada que hace parte de RIAS, prestado por otro prestador.",
    "FA5106": "Servicio o tecnología incluido en atención agrupada prestado por otro prestador, con la finalidad de determinar control o complicaciones.",
    "FA5205": "Número de personas incluidas en modalidad de pago prospectiva disminuido por novedades en base de datos.",
    "FA5206": "Persona incluida en modalidad prospectiva fallece, aplica deducción proporcional.",
    "FA5701": "Apoyo terapéutico: el cargo presenta diferencias con las cantidades facturadas.",
    "FA5702": "Apoyos terapéuticos facturados separadamente cuando están incluidos en otro.",
    "FA5703": "Apoyos terapéuticos cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA5801": "Procedimientos quirúrgicos o intervencionistas: el cargo presenta diferencias con las cantidades facturadas.",
    "FA5802": "Procedimientos quirúrgicos/intervencionistas facturados separadamente cuando están incluidos en otro.",
    "FA5803": "Procedimientos quirúrgicos cobrados que ya están INCLUIDOS en una atención agrupada.",
    "FA5901": "Transporte no asistencial ambulatorio: el cargo presenta diferencias con las cantidades facturadas.",
    "FA5903": "Transporte no asistencial ambulatorio cobrado que ya está INCLUIDO en una atención agrupada.",
}

# ─── CATÁLOGO DE GLOSAS POR TARIFAS (TA) ─────────────────────────────────
CODIGOS_TA = {
    "TA": "TARIFAS — Diferencias al comparar valores facturados con los pactados en el contrato o los definidos por la normatividad.",
    "TA0101": "Estancia u observación de urgencias: el cargo presenta diferencia con los valores pactados o establecidos por la norma.",
    "TA0201": "Consulta, interconsulta o atención domiciliaria: el cargo presenta diferencias con los valores pactados o establecidos por la norma.",
    "TA0301": "Honorarios profesionales en procedimientos quirúrgicos/intervencionistas: diferencias con valores pactados.",
    "TA0302": "Honorarios de anestesia: diferencias con valores pactados.",
    "TA0401": "Honorarios de otro talento humano que interviene en la atención: diferencias con valores pactados.",
    "TA0501": "Derechos de sala: diferencias con valores pactados o establecidos por la norma.",
    "TA0601": "Dispositivos médicos: diferencias con valores pactados.",
    "TA0701": "Medicamentos o APME: diferencias con valores pactados.",
    "TA0801": "Apoyo diagnóstico: diferencias con valores pactados o establecidos por la norma.",
    "TA0901": "Atención agrupada: el cargo sobrepasa el valor pactado en modalidades de pago (paquete/capitación/global).",
    "TA2301": "Otros procedimientos no quirúrgicos: diferencias con valores pactados.",
    "TA2901": "Recargos no pactados previamente entre las partes o establecidos por la norma.",
    "TA3801": "Traslado asistencial: diferencias con valores pactados.",
    "TA5701": "Apoyo terapéutico: diferencias con valores pactados.",
    "TA5801": "Procedimientos quirúrgicos o intervencionistas: diferencias con valores pactados.",
    "TA5901": "Transporte no asistencial ambulatorio: diferencias con valores pactados.",
}

# ─── CATÁLOGO DE GLOSAS POR SOPORTES (SO) ────────────────────────────────
CODIGOS_SO = {
    "SO": "SOPORTES — Ausencia total/parcial o inconsistencia en los soportes, o porque no corresponden a la persona atendida.",
    "SO0101": "Ausencia/inconsistencia en la epicrisis que soporta la estancia u observación de urgencias.",
    "SO0102": "Soportes de estancia u observación de urgencias no corresponden a la persona atendida.",
    "SO0201": "Ausencia/inconsistencia en soportes que evidencian la realización de la consulta/interconsulta/atención domiciliaria.",
    "SO0202": "Soportes de consulta/interconsulta/atención domiciliaria no corresponden a la persona atendida.",
    "SO0301": "Ausencia/inconsistencia en soportes que evidencian honorarios profesionales en procedimientos.",
    "SO0302": "Soportes de honorarios profesionales no corresponden a la persona atendida.",
    "SO0303": "Ausencia/inconsistencia en soportes que evidencian honorarios de anestesia.",
    "SO0401": "Ausencia/inconsistencia en soportes de honorarios de otro talento humano.",
    "SO0402": "Soportes de honorarios de otros profesionales asistenciales no corresponden a la persona atendida.",
    "SO0601": "Ausencia/inconsistencia en soportes de dispositivos médicos en procedimientos quirúrgicos/intervencionistas.",
    "SO0602": "Soportes de dispositivos médicos no corresponden a la persona atendida.",
    "SO0603": "Ausencia/inconsistencia en soportes de dispositivos médicos en procedimientos no quirúrgicos.",
    "SO0604": "Ausencia/inconsistencia en soportes de dispositivos médicos entregados como protección específica o tratamiento.",
    "SO0701": "Ausencia/inconsistencia en la hoja de administración de medicamentos.",
    "SO0702": "Soportes de medicamentos suministrados no corresponden a la persona atendida.",
    "SO0703": "Ausencia/inconsistencia en el comprobante de recibido de medicamentos.",
    "SO0801": "Ausencia/inconsistencia en soportes que evidencian la práctica del apoyo diagnóstico.",
    "SO0802": "Soportes del apoyo diagnóstico no corresponden a la persona atendida.",
    "SO0803": "Ausencia en soportes de lectura/interpretación del apoyo diagnóstico.",
    "SO2101": "Número de autorización no está incluido en el RIPS.",
    "SO2102": "Número de autorización en RIPS no corresponde al prestador.",
    "SO2103": "Número de autorización en RIPS no corresponde al servicio o tecnología prestada.",
    "SO2104": "Número de autorización en RIPS no corresponde a la persona atendida.",
    "SO2301": "Ausencia/inconsistencia en soportes de otros procedimientos no quirúrgicos.",
    "SO2302": "Soportes de otros procedimientos no quirúrgicos no corresponden a la persona atendida.",
    "SO3401": "Ausencia/inconsistencia en la epicrisis.",
    "SO3402": "Epicrisis no corresponde a la persona atendida.",
    "SO3403": "Ausencia/inconsistencia en la hoja de atención de urgencias.",
    "SO3404": "Hoja de atención de urgencias no corresponde a la persona atendida.",
    "SO3405": "Ausencia/inconsistencia en el resumen de atención.",
    "SO3406": "Resumen de atención no corresponde a la persona atendida.",
    "SO3407": "Ausencia/inconsistencia en la hoja de atención odontológica.",
    "SO3408": "Hoja de atención odontológica no corresponde a la persona atendida.",
    "SO3601": "Ausencia/inconsistencia en copias de factura enviada a SOAT/ADRES.",
    "SO3602": "Copias de factura enviada a SOAT/ADRES no corresponden a la persona atendida.",
    "SO3701": "Ausencia/inconsistencia en la orden o prescripción facultativa.",
    "SO3702": "Orden o prescripción facultativa no corresponde a la persona atendida.",
    "SO3801": "Ausencia/inconsistencia en la hoja de traslado asistencial.",
    "SO3802": "Hoja de traslado asistencial no corresponde a la persona atendida.",
    "SO3901": "Ausencia/inconsistencia en el comprobante de recibido del usuario.",
    "SO3902": "Comprobante de recibido del usuario no corresponde a la persona atendida.",
    "SO4001": "Ausencia/inconsistencia de copia del registro de anestesia.",
    "SO4002": "Registro de anestesia no corresponde a la persona atendida.",
    "SO4101": "Ausencia/inconsistencia de copia de la descripción quirúrgica.",
    "SO4102": "Descripción quirúrgica no corresponde a la persona atendida.",
    "SO4201": "Ausencia/inconsistencia de lista de precios.",
    "SO4701": "No se incluyen soportes de servicios/tecnologías para recobros ADRES/ARL.",
    "SO4801": "Ausencia/inconsistencia en la evidencia del envío del trámite respectivo.",
    "SO4802": "Informe de atención de urgencias no corresponde a la persona atendida.",
    "SO5701": "Ausencia/inconsistencia en soportes que evidencian apoyo terapéutico.",
    "SO5702": "Soportes de apoyo terapéutico no corresponden a la persona atendida.",
    "SO5801": "Ausencia/inconsistencia en soportes de procedimientos quirúrgicos/intervencionistas.",
    "SO5802": "Soportes de procedimientos quirúrgicos/intervencionistas no corresponden a la persona atendida.",
    "SO5901": "Ausencia/inconsistencia en soporte de transporte no asistencial ambulatorio.",
    "SO5902": "Tiquete de transporte no corresponde a la persona atendida.",
    "SO6101": "Campo(s) de RIPS con inconsistencias respecto a la atención prestada.",
    "SO6102": "Campo(s) de RIPS con inconsistencias respecto al contrato.",
}

# ─── CATÁLOGO DE GLOSAS POR AUTORIZACIÓN (AU) ────────────────────────────
CODIGOS_AU = {
    "AU": "AUTORIZACIÓN — Servicios/tecnologías no autorizados, difieren de la autorización, o documentos/firmas adulteradas. Las urgencias NO requieren autorización previa (Art. 168 Ley 100/1993).",
    "AU0101": "Número de días en habitación difiere de los días autorizados.",
    "AU0102": "Servicio de internación no corresponde al autorizado.",
    "AU0201": "Número de consultas/interconsultas/atenciones domiciliarias difiere de las autorizadas.",
    "AU0202": "Consulta/interconsulta/atención domiciliaria no corresponde a la autorizada.",
    "AU0302": "Honorarios profesionales no corresponden a los autorizados.",
    "AU0303": "EPS emitió autorización directamente al profesional, y la IPS está facturando a su nombre.",
    "AU0601": "Número de dispositivos médicos difiere de lo autorizado, sin justificación.",
    "AU0602": "Dispositivos médicos no corresponden a los autorizados.",
    "AU0701": "Número de unidades de forma farmacéutica difiere de lo autorizado.",
    "AU0702": "Forma farmacéutica difiere de la autorizada.",
    "AU0703": "Principio activo difiere del autorizado.",
    "AU0704": "Concentración difiere de la autorizada.",
    "AU0801": "Número de apoyos diagnósticos difiere de lo autorizado.",
    "AU0802": "Apoyos diagnósticos no corresponden a los autorizados.",
    "AU2103": "Número de autorización en factura o RIPS no corresponde al servicio prestado.",
    "AU2301": "Número de procedimientos no quirúrgicos difiere de lo autorizado.",
    "AU2302": "Procedimiento no quirúrgico no corresponde al autorizado.",
    "AU3803": "Traslado asistencial sin autorización (no aplica en urgencias).",
    "AU4303": "Orden/prescripción o autorización vencida al momento de dispensación.",
    "AU4304": "Orden/prescripción no corresponde a la autorización reemplazada por vencimiento.",
    "AU5701": "Número de apoyos terapéuticos difiere de lo autorizado.",
    "AU5702": "Apoyos terapéuticos no corresponden a los autorizados.",
    "AU5801": "Número de procedimientos quirúrgicos/intervencionistas difiere de lo autorizado.",
    "AU5802": "Procedimientos quirúrgicos/intervencionistas no corresponden a los autorizados.",
    "AU5903": "Transporte no asistencial ambulatorio sin autorización.",
}

# ─── CATÁLOGO DE GLOSAS POR COBERTURA (CO) ───────────────────────────────
CODIGOS_CO = {
    "CO": "COBERTURA — Cobro de servicios/tecnologías no incluidos en el plan de beneficios, o servicios a cargo de otro responsable.",
    "CO0101": "Días en observación/habitación no están incluidos en la cobertura.",
    "CO0201": "Consulta/interconsulta/atención domiciliaria no incluida en la cobertura.",
    "CO0301": "Honorarios profesionales no incluidos en la cobertura.",
    "CO0401": "Honorarios de otros profesionales no incluidos en la cobertura.",
    "CO0601": "Dispositivos médicos no incluidos en la cobertura.",
    "CO0701": "Medicamentos o APME no incluidos en la cobertura.",
    "CO0801": "Apoyos diagnósticos no incluidos en la cobertura.",
    "CO2301": "Procedimientos no quirúrgicos no incluidos en la cobertura.",
    "CO3801": "Traslado asistencial no incluido en la cobertura.",
    "CO4601": "Servicios facturados a EPS sin agotar topes de SOAT/ADRES.",
    "CO5701": "Apoyos terapéuticos no incluidos en cobertura o cobrados adicionalmente cuando hacen parte integral.",
    "CO5801": "Procedimientos quirúrgicos/intervencionistas no incluidos en cobertura.",
    "CO5901": "Transporte no asistencial ambulatorio no incluido en cobertura.",
}

# ─── CATÁLOGO DE GLOSAS POR CALIDAD / PERTINENCIA (CL) ───────────────────
CODIGOS_CL = {
    "CL": "CALIDAD / PERTINENCIA — Ausencia de coherencia entre evento/condición de salud y los servicios prestados. Se defiende con autonomía médica (Art. 17 Ley 1751/2015) y criterio del médico tratante.",
    "CL0101": "Estancia (observación urgencias u habitación) no es pertinente.",
    "CL0201": "Consulta/interconsulta/atención domiciliaria no es pertinente.",
    "CL0301": "Honorarios profesionales en procedimientos quirúrgicos/hemodinamia/radiología/otros no son pertinentes.",
    "CL0302": "Honorarios de anestesia no son pertinentes.",
    "CL0601": "Dispositivos médicos no son pertinentes.",
    "CL0701": "Medicamentos o APME no son pertinentes.",
    "CL0703": "Medicamentos/APME corresponden a suministro incompleto según orden médica.",
    "CL0801": "Apoyo diagnóstico no es pertinente.",
    "CL2301": "Otros procedimientos no quirúrgicos/actividades no son pertinentes.",
    "CL3801": "Traslado asistencial no es pertinente.",
    "CL5301": "Servicios prestados no obedecen a atención de urgencia según normativa vigente.",
    "CL5701": "Apoyo terapéutico no es pertinente.",
    "CL5801": "Procedimientos quirúrgicos/intervencionistas no son pertinentes.",
    "CL5901": "Transporte no asistencial ambulatorio no es pertinente.",
}

# ─── CATÁLOGO DE GLOSAS POR SEGUIMIENTO A LOS ACUERDOS (SA) ──────────────
CODIGOS_SA = {
    "SA": "SEGUIMIENTO A LOS ACUERDOS — Glosas por incumplimiento de indicadores pactados en el acuerdo de voluntades (intervenciones obligatorias RIAS, modalidades prospectivas, indicadores de calidad/gestión/resultados).",
    "SA5401": "Incumplimiento de indicadores de intervenciones para promoción y mantenimiento de salud (Res. 3280/2018).",
    "SA5402": "Incumplimiento de indicadores de intervenciones para población materno perinatal.",
    "SA5403": "Incumplimiento de indicadores para atención de condiciones crónicas y de alto costo.",
    "SA5501": "Disminución en número de población inicial en modalidad de pago prospectiva.",
    "SA5502": "Disminución en frecuencia observada de uso de servicios respecto a la nota técnica.",
    "SA5601": "Incumplimiento de indicadores de calidad pactados.",
    "SA5602": "Incumplimiento de indicadores de gestión pactados.",
    "SA5603": "Incumplimiento de indicadores de resultados en salud pactados.",
}

# ─── CÓDIGOS DE RESPUESTA (RE) ───────────────────────────────────────────
CODIGOS_RESPUESTA = {
    "RE9501": "Devolución no procede por haberse generado fuera de los términos (extemporánea).",
    "RE9502": "Glosa no procede por extemporánea — aceptación tácita de la factura (Art. 57 Ley 1438/2011).",
    "RE9601": "Devolución injustificada al 100% (IPS aporta evidencia que lo demuestra).",
    "RE9602": "Glosa injustificada al 100% (IPS aporta evidencia que lo demuestra).",
    "RE9701": "Devolución/glosa aceptada al 100% por la IPS.",
    "RE9801": "Glosa aceptada y subsanada PARCIALMENTE por la IPS.",
    "RE9901": "Glosa no aceptada y subsanada en su totalidad por la IPS (RESPUESTA MÁS COMÚN EN DEFENSAS).",
    "RE2201": "EPS informa que respuesta de devolución IPS fue extemporánea — aceptación tácita de la devolución.",
    "RE2202": "EPS informa que respuesta de glosa IPS fue extemporánea — aceptación tácita de la glosa.",
}

# ─── P-55: el nombre de la causal como lo trae el Manual ──────────────────
# 09-12-2026 (G-73). Yesid: «R: de acuerdo con las 54»; lo propuesto era «Claude lo
# busca en el Anexo 3 publicado y lo deja en el catálogo». Los resúmenes de arriba son
# para la IA y no son el texto del Manual. Estos sí: el Manual Único de Devoluciones,
# Glosas y Respuestas (Anexo Técnico No. 3 de la Res. 2284 de 2023 del Ministerio de
# Salud), tabla de las glosas por autorización, leído del PDF que enlaza el normograma
# de la Supersalud (http://168.61.69.177/documentospdf/PDF/R_MSPS_2284_2023.pdf).
# Sirven para MG-05: lo que la entidad copia del Manual no cuenta como lo que ella
# escribe. Ninguno de los dos nombra la urgencia: si la entidad escribe
# «TRASLADO ASISTENCIAL DE URGENCIA SIN AUTORIZACION», la urgencia es de ella.
NOMBRE_EN_EL_MANUAL: dict[str, str] = {
    "AU0102": (
        "El servicio de internación donde se produjo la estancia no corresponde al autorizado"
    ),
    "AU3803": "El traslado asistencial de pacientes no cuenta con la autorización",
}
# La nota que el Manual pone debajo del nombre de un concepto, en la misma tabla.
NOTA_EN_EL_MANUAL: dict[str, str] = {
    "AU38": ("No aplica en el caso de traslado asistencial de pacientes en condición de urgencias"),
}
_RE_NOMBRA_LA_URGENCIA = re.compile(r"URGENCI|EMERGENCI")


def el_manual_nombra_la_urgencia(codigo: str | None) -> bool | None:
    """¿El nombre oficial de la causal habla de urgencias? None si el catálogo no lo
    tiene (`NOMBRE_EN_EL_MANUAL`)."""
    nombre = NOMBRE_EN_EL_MANUAL.get((codigo or "").strip().upper())
    if nombre is None:
        return None
    t = unicodedata.normalize("NFD", nombre.upper())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return bool(_RE_NOMBRA_LA_URGENCIA.search(t))


def tiene_nota_en_el_manual(codigo: str | None) -> bool:
    """¿El concepto del código (sus cuatro primeros caracteres) trae nota en el Manual?"""
    return (codigo or "").strip().upper()[:4] in NOTA_EN_EL_MANUAL


# ─── CATÁLOGO MAESTRO ─────────────────────────────────────────────────────
CATALOGO_COMPLETO: dict[str, str] = {}
CATALOGO_COMPLETO.update(CODIGOS_FA)
CATALOGO_COMPLETO.update(CODIGOS_TA)
CATALOGO_COMPLETO.update(CODIGOS_SO)
CATALOGO_COMPLETO.update(CODIGOS_AU)
CATALOGO_COMPLETO.update(CODIGOS_CO)
CATALOGO_COMPLETO.update(CODIGOS_CL)
CATALOGO_COMPLETO.update(CODIGOS_SA)
CATALOGO_COMPLETO.update(CODIGOS_RESPUESTA)


def obtener_concepto(codigo: str) -> str:
    """Devuelve el resumen de la definición del Manual Único para un código dado
    (no el texto literal: ver el encabezado de este archivo).
    Si no se encuentra exacto, busca el grupo (ej. FA02 para FA0202)."""
    if not codigo:
        return ""
    codigo = codigo.upper().strip()
    if codigo in CATALOGO_COMPLETO:
        return CATALOGO_COMPLETO[codigo]
    # Fallback: buscar por grupo (prefijo 4 chars)
    if len(codigo) >= 4:
        grupo = codigo[:4]
        if grupo in CATALOGO_COMPLETO:
            return CATALOGO_COMPLETO[grupo]
    # Fallback: tipo general (primeras 2 letras)
    if len(codigo) >= 2:
        tipo = codigo[:2]
        if tipo in CATALOGO_COMPLETO:
            return CATALOGO_COMPLETO[tipo]
    return ""


# ─── EL TRAMO DE LA GLOSA QUE SOLO REPITE LA DEFINICIÓN DEL CÓDIGO ──────
# 13-10-2026 (batería 9c39ebc3, N01, N02, N23). La entidad pega después del
# código la definición del Manual: «CO0601 - Los dispositivos médicos que vienen
# relacionados o justificados en los soportes de cobro no están incluidos en la
# respectiva cobertura - CUPS …». Ese tramo no es una objeción más: es el
# nombre de la causal. El aviso de glosa multi-concepto leía ahí DISPOSITIVOS y
# SOPORTES como dos objeciones distintas, y el detector de sub-conceptos lo
# contaba como un concepto aparte que la IA tenía que refutar.
#
# Este catálogo es un RESUMEN, no el texto literal (ver el encabezado), así que
# no se busca la frase exacta: el tramo que va entre el código y el siguiente
# « - » se toma por la definición cuando trae la mayoría de las palabras del
# resumen de ESE código. Si además encadena otra objeción («Y ADEMÁS…»), no es
# solo la definición y se deja como está.
#
# 13-10-2026 (revisión R4, R4-05). La entidad no siempre pone « - » después del
# código: con un tabulador (la fila pegada del Excel), un salto de renglón o un
# espacio («SO0101 Ausencia… de urgencias. NO SE EVIDENCIA…»), el nombre de la
# causal no se reconocía, y su «URGENCIAS» contaba como si lo hubiera escrito
# la entidad: el art. 168 se dejaba entero en una glosa de cantidades. Ahora
# vale cualquiera de los tres. Una celda del Excel termina en el tabulador, y
# después de un espacio solo el nombre llega hasta el primer punto: lo que
# sigue lo escribió la entidad.
_RE_CODIGO_Y_SU_TRAMO = re.compile(
    r"\b([A-Z]{2}\d{4})(?:"
    r"(?:\s*[-–—:]\s*|[ \t]*[\t\n]\s*)((?:(?!\s[-–—]\s)[^\n\t])+)"
    r"|[ ]+((?:(?!\s[-–—]\s)(?![.;]\s)[^\n\t])+))",
    re.IGNORECASE,
)
_RE_ENCADENA_OTRA_OBJECION = re.compile(
    r"\b(?:ADEM[ÁA]S|ADICIONALMENTE|ASIMISMO|AS[ÍI]\s+MISMO|TAMBI[ÉE]N|IGUALMENTE|"
    r"POR\s+OTRA\s+PARTE)\b",
    re.IGNORECASE,
)
_PARTE_DEL_RESUMEN_QUE_BASTA = 0.6


def _palabras_que_cuentan(texto: str) -> set[str]:
    """Las palabras de cinco letras o más, sin tildes y sin la terminación de
    género y número («PACTADOS» y «PACTADA» quedan en «PACTAD»)."""
    t = unicodedata.normalize("NFD", (texto or "").upper())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {re.sub(r"[AEO]?S?$", "", p) for p in re.findall(r"[A-Z]{5,}", t)}


def nombre_del_concepto(codigo: str) -> str:
    """El nombre corto con que empieza el resumen del código, si lo tiene.

    13-10-2026 (R4-05). Varios resúmenes empiezan con el nombre del concepto y
    dos puntos: «Estancia u observación de urgencias: el cargo relacionado…»
    (FA0101, TA0101), «Dispositivos médicos: el cargo…» (FA0601). La entidad a
    veces pega solo ese nombre: «FA0101 - ESTANCIA U OBSERVACION DE URGENCIAS -
    SE FACTURAN 5 DIAS Y SON 4». Sale de este mismo catálogo; si el resumen no
    empieza así, no hay nombre corto (no se inventa uno).
    """
    resumen = CATALOGO_COMPLETO.get((codigo or "").strip().upper(), "")
    primera = re.split(r"(?<=\.)\s", resumen, maxsplit=1)[0]
    return primera.split(":", 1)[0] if ":" in primera else ""


def _raiz(palabra: str) -> str:
    """La palabra como la cuenta `_palabras_que_cuentan`, o "" si no cuenta."""
    p = unicodedata.normalize("NFD", palabra.upper())
    p = "".join(c for c in p if unicodedata.category(c) != "Mn")
    return re.sub(r"[AEO]?S?$", "", p) if re.fullmatch(r"[A-Z]{5,}", p) else ""


# 13-10-2026 (revisión R3, R3-02). Medir cuánto del resumen trae el tramo no
# dice dónde termina la definición: «FA0101 - Estancia u observación de
# urgencias: el cargo… facturadas, PACIENTE INGRESA POR URGENCIAS EN TRIAGE II»
# se restaba entero, con la urgencia que escribió la entidad, y el art. 168 se
# quitaba de una glosa de urgencias. Con «CO0601 - …respectiva cobertura, Y EL
# VALOR UNITARIO SUPERA LA TARIFA PACTADA» se perdía la objeción de tarifa del
# aviso multi-concepto. Ahora la definición llega hasta la última palabra del
# resumen que aporta algo nuevo; si después vienen más de dos palabras ajenas
# seguidas (una del resumen que ya salió, como la «URGENCIAS» de la entidad,
# cuenta como ajena), lo que sigue lo escribió la entidad y se queda. Se
# aceptan dos porque el texto del Manual trae palabras que el resumen no tiene:
# «…INCLUIDOS EN LA RESPECTIVA COBERTURA».
_AJENAS_SEGUIDAS_QUE_CABEN = 2


def _donde_termina_la_definicion(claves: set[str], tramo: str) -> int:
    """Hasta qué letra del tramo llega la definición; 0 si no trae la mayoría del resumen."""
    vistas: set[str] = set()
    fin = ajenas = 0
    for m in re.finditer(r"[^\W\d_]+", tramo):
        raiz = _raiz(m.group())
        if not raiz:
            continue
        if raiz in claves and raiz not in vistas:
            vistas.add(raiz)
            fin, ajenas = m.end(), 0
            if vistas == claves:
                break
        elif len(vistas) / len(claves) >= _PARTE_DEL_RESUMEN_QUE_BASTA:
            ajenas += 1
            if ajenas > _AJENAS_SEGUIDAS_QUE_CABEN:
                break
    return fin if len(vistas) / len(claves) >= _PARTE_DEL_RESUMEN_QUE_BASTA else 0


def la_definicion_al_comienzo(codigo: str, tramo: str) -> str:
    """El comienzo del tramo que repite la definición del código; "" si no la repite.

    Lo que la entidad escribe después, en el mismo tramo, no hace parte de lo
    que se devuelve (R3-02).
    """
    resumen = CATALOGO_COMPLETO.get((codigo or "").strip().upper(), "")
    claves = _palabras_que_cuentan(resumen)
    if len(claves) < 2 or not tramo or _RE_ENCADENA_OTRA_OBJECION.search(tramo):
        return ""
    fin = _donde_termina_la_definicion(claves, tramo)
    if fin:
        return tramo[:fin]
    # O el nombre corto del concepto, solo, en la primera frase del tramo:
    # todas sus palabras son del nombre (R4-05).
    nombre = _palabras_que_cuentan(nombre_del_concepto(codigo))
    primera = re.split(r"[,;.]", tramo, maxsplit=1)[0].strip()
    palabras = _palabras_que_cuentan(primera)
    if (
        len(nombre) >= 2
        and palabras
        and palabras <= nombre
        and len(palabras) / len(nombre) >= _PARTE_DEL_RESUMEN_QUE_BASTA
    ):
        return primera
    return ""


def repite_la_definicion(codigo: str, tramo: str) -> bool:
    """¿Ese tramo empieza con la definición del Manual para ese código?"""
    return bool(la_definicion_al_comienzo(codigo, tramo))


def tramos_que_repiten_la_definicion(texto_glosa: str) -> list[str]:
    """Los tramos del texto que solo repiten la definición de su código.

    Tal como están escritos en el texto, para restarlos antes de buscar
    objeciones en él, y sin lo que la entidad escribe después de la
    definición. Lista vacía si no hay ninguno.
    """
    tramos: list[str] = []
    for m in _RE_CODIGO_Y_SU_TRAMO.finditer(texto_glosa or ""):
        tramo = (m.group(2) or m.group(3) or "").strip(" .,;:-–—")
        definicion = la_definicion_al_comienzo(m.group(1), tramo).strip(" .,;:-–—")
        if definicion:
            tramos.append(definicion)
    return list(dict.fromkeys(tramos))


def pertenece_a_tipo(codigo: str) -> str:
    """Devuelve el tipo general del código (FA, TA, SO, AU, CO, CL, SA, RE)."""
    if not codigo:
        return ""
    c = codigo.upper().strip()
    for prefijo in ("FA", "TA", "SO", "AU", "CO", "CL", "PE", "SA", "RE", "IN", "ME", "EX"):
        if c.startswith(prefijo):
            return prefijo
    return ""


#: Yesid, 29-10-2026, al ver un escrito que no nombraba ni paciente ni
#: servicio ni folio: «en casos de tarifas (TA) pienso que no es necesario que
#: me nombre pacientes ni nada puesto que aca es meramete cosas contractuales
#: [...] en cobertura (CO) es mas de lo mismo». Esas dos familias se defienden
#: con el contrato, la tarifa y el plan; las demás (pertinencia, soportes,
#: autorización, facturación…), con la prueba de la historia clínica: el folio
#: o la página, el servicio y quién lo hizo.
FAMILIAS_SIN_PRUEBA_CLINICA = frozenset({"TA", "CO"})


def pide_la_prueba_clinica(codigos) -> bool:
    """¿La glosa se defiende con la historia clínica (folio, servicio, médico)?

    No, si todas sus causales son de tarifas o de cobertura. Sin ningún código
    reconocible, sí: se queda como estaba."""
    familias = {pertenece_a_tipo(str(c or "")) for c in codigos or ()}
    familias.discard("")
    return not familias or not familias <= FAMILIAS_SIN_PRUEBA_CLINICA


def sugerir_codigo_respuesta(
    tipo_glosa: str,
    es_extemporanea: bool = False,
    aceptada_parcial: bool = False,
    aceptada_total: bool = False,
    ratificada: bool = False,
    sin_contrato: bool = False,
) -> str:
    """Sugiere el código de respuesta correcto según la situación.

    Default: RE9901 (defensa estándar — IPS subsana aportando referencia
    contractual). Es el código más común cuando hay contrato pactado.
    RE9602 ("glosa injustificada con evidencia") solo aplica cuando el
    tipo de glosa es TARIFAS y NO hay contrato pactado en el catálogo,
    porque entonces la defensa se apoya en SOAT pleno + ausencia de pacto.
    """
    if ratificada:
        return "RE9901"
    if aceptada_total:
        return "RE9701"
    if aceptada_parcial:
        return "RE9801"
    if es_extemporanea:
        return "RE9502"
    if (tipo_glosa or "").upper().startswith("TA") and sin_contrato:
        return "RE9602"
    # Default: defensa estándar (subsanada con soportes / referencia contractual)
    return "RE9901"
