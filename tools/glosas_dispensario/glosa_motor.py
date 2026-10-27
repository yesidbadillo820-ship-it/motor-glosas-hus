# glosa_motor.py — FUENTE ÚNICA del clasificador y las plantillas de respuesta
# de glosas del Dispensario Médico Bucaramanga (DSE Ejército) para SIMED.
#
# Estado: versión final endurecida por 4 rondas de verificación adversarial
# (lotes 14-jul y 17-jul de 2026). Las decisiones normativas NO son opcionales:
# - NO citar la Res. 3047/2008 (derogada por la Res. 2284/2023).
# - NO citar el Decreto 780/2016 art. 2.6.1.4.2.4 (es la base del SOAT-UVB del
#   pagador: autogol).
# - NO citar el Decreto 2423/1996 art. 87 para ítems que SÍ tienen tarifa SOAT
#   (su supuesto es "procedimiento no definido y sin tarifa asignada").
# - NO numerar el Anexo Técnico de la Res. 2284/2023 (es el No. 3 según
#   app/services/normativa.py; se cita la resolución sin número de anexo).
# - Nada de "re-liquidación" ni "no procede el rechazo total" (conceden rebaja).
# Documentación completa: docs/ENTREGA_MODULO_GLOSAS_DISPENSARIO_SIMED.md
#
# 26-10-2026 — DS-09, DS-08 y DS-12 de docs/DECISIONES_DEL_AUDITOR.md:
# - El Contrato 440-DIGSA/DMBUG-2025 rigió hasta el 30-07-2026, sin prórroga.
#   Para servicios desde el 31-07-2026 el escrito NO lo menciona: decir que
#   venció es darle el argumento a la entidad, y decir que está vigente es
#   falso. El eje es la contradicción del pagador, que alega que no hay acuerdo
#   y liquida a una tarifa que él mismo escoge. Esas plantillas son las de
#   `arg_sin_contrato()`; las de `arg()` quedan para servicios hasta el
#   30-07-2026 (`redactar(..., con_contrato=True)`). Yesid lo ratificó el
#   26-10-2026 para el lote GLOSAS_Y_DEVOLUCIONES_26_OCTUBRE.
# - Las glosas de TARIFAS (TA) van sin una sola cifra: tampoco el valor
#   objetado en la apertura.
# - Osteosíntesis: la Resolución 100 de 2026 con su Anexo No. 9, no la 194.

import os
import re
import sys

_RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

# El párrafo que fijó el área de Cartera el 17-09-2026 para «IPS sin acuerdo de
# voluntades»: va literal, y vive en un solo lugar (el motor lo usa igual).
from app.services.acuerdo_de_voluntades import TEXTO as TEXTO_AREA_SIN_ACUERDO  # noqa: E402
from app.services.acuerdo_de_voluntades import objeta_falta_de_contrato  # noqa: E402


def norm(s):
    return " ".join(str(s or "").replace("_x000D_", " ").split())


def money(v):
    try:
        return "$" + f"{int(v):,}".replace(",", ".")
    except Exception:
        return "$0"


# Sólo Dispensario / DSE Ejército (las demás entidades se omiten por indicación del auditor)
disp = lambda e: any(k in e.upper() for k in ("DISPENSARIO", "EJERCITO", "MEBUG"))  # noqa: E731

CIERRE_MESA = (
    "De persistir diferencias, la ESE HUS manifiesta su disposición a mesa de conciliación de glosas "
    "(art. 23, Decreto 4747 de 2007; Ley 1438 de 2011, art. 57). Comunicaciones: cartera@hus.gov.co, "
    "glosasydevoluciones@hus.gov.co."
)
CIERRE = (
    "Por lo expuesto, se solicita el levantamiento total de la glosa y el pago íntegro de lo facturado. "
    + CIERRE_MESA
)


def clasificar(code, obs):
    g = code.upper()
    o = norm(obs).upper()
    # 1. Estancia definida por código (CL0101/FA0101); si el reparo es el CONTEO del
    # día-cama (ingreso/egreso, solo se reconoce un día), va por causación.
    if g in ("CL0101", "FA0101"):
        if (
            "SOLO SE RECONOCE UN DIA" in o
            or "NO ES POSIBLE ACEPTAR COBRO DE ESTANCIA EL DIA" in o
            or ("FECHA DE INGRESO" in o and "FECHA DE EGRESO" in o)
            or ("INGRESA" in o and "MADRUG" in o)
            or "SOLO ES ATENDIDO EL DIA" in o
            or ("ADMISIONA" in o and "NO SE ACEPTA COBRO DE ESTANCIA" in o)
            or ("INGRESA" in o and "EGRESA" in o and "DIA" in o)
        ):
            return "ESTANCIA_CAUSACION"
        return "CALIDAD_ESTANCIA"
    # 2. Materiales/insumos/medicamentos objetados como incluidos en derechos de sala o estancia.
    if (
        "MATERIALES NO FACTURABLES" in o
        or "ELEMENTOS INCLUIDOS" in o
        or "MATERIALES DE SUJEC" in o
        or "HACE PARTE DE LOS DERECHOS DE SALA" in o
        or "HACEPARTE DE LOS DERECHOS DE SALA" in o
        or "PARTE DE LOS DERECHOS DE SALA" in o
        or "HACE PARTE DE LA ESTANCIA" in o
        or "INCLUIDO EN DERECHO DE SALA" in o
        or "INCLUIDO EN DERECHOS DE SALA" in o
        or "INCLUIDO EN D. SALA" in o
        or "INCLUIDO EN D SALA" in o
        or "INCLUIDO EN D.SALA" in o
        or "MATERIAL DE SUTURA Y CURACION" in o
        or "SUTURA Y CURACION PARA SALA" in o
        or ("INCLUIDO EN EL CODIGO" in o and "INSUMO" in o)
    ):
        return "MATERIALES"
    # 3. Estancia por palabras clave (nivel / pertinencia de internación; no MVC).
    if (
        ("ESTANCIA" in o or " UCI " in o or "UNIDAD DE CUIDADO" in o)
        and (
            "NO PERTINENTE" in o
            or "INOPORTUN" in o
            or "SIN CRITERIOS" in o
            or "SE RECONOCE HABITACION" in o
            or "DIAS DE ESTANCIA" in o
            or "DIA DE ESTANCIA" in o
            or "NIVEL" in o
        )
        and "MAYOR VALOR" not in o
        and "MVC" not in o
    ):
        return "CALIDAD_ESTANCIA"
    # 4. Dispositivo médico / material de osteosíntesis con tarifa (código TA0601).
    if g == "TA0601":
        return "TARIFA_DISPOSITIVO"
    # 4-bis (26-10-2026). Liquidación de procedimientos múltiples por la misma vía o
    # el mismo cirujano: «NO PERTINENTE COMO SE FACTURÓ» no es pertinencia clínica.
    if re.search(r"(?:IGUAL|MISMA)\s+V[IÍ]A|(?:IGUAL|MISMO)\s+CIRUJANO", o):
        return "PROC_INDEPENDIENTE"
    # 4-ter (26-10-2026). «No lugar a cobro» por estar incluido en otro servicio: el
    # insumo o medicamento (FA06/FA07) va como material; el servicio, como
    # procedimiento independiente. La remisión del paciente es de la regla 5.
    if (
        re.search(
            r"NO\s+LUGAR\s+A\s+COBRO|SERVICIO\s+TRATANTE|VALOR\s+INTEGRAL|"
            r"INCLUID[OA]S?\s+EN\s+(?:ESTANCIA|LABORATORIO|PRUEBAS)",
            o,
        )
        and "REMITID" not in o
    ):
        return "MATERIALES" if g.startswith(("FA06", "FA07")) else "PROC_INDEPENDIENTE"
    # 5. Pertinencia clínica (remisión con diagnóstico, solicitud de estudios, yeso, no pertinente no-quirúrgico).
    if (
        "REMITIDO A ESTA IPS" in o
        or "OBJETA SOLICITUD DE ESTUDIOS" in o
        or "YESO E INMOVIL" in o
        or "REMITIDA DE PRIMER NIVEL" in o
        or "INGRESA REMITID" in o
        or "PACIENTE REMITID" in o
        or (
            "NO PERTINENTE" in o
            and "PROCEDIMIENTO QUIRURGICO" not in o
            and "ESTANCIA" not in o
            and "INHERENTE" not in o
        )
    ):
        return "PERTINENCIA"
    # 6. Procedimiento inherente / incluido / subsumido / cubierto en honorarios.
    if (
        "INHERENTE" in o
        or "PROCEDIMIENTO INCLUIDO" in o
        or ("INCLUYE" in o and "PROCEDIMIENTO" in o)
        or "INMERSO EN EL PROCEDIMIENTO" in o
        or "CUBIERTO DENTRO" in o
        or "CUBIERTO EN" in o
        or "YA SE ENCUENTRA CUBIERTO" in o
        or "INCLUIDO EN LOS HONORARIOS" in o
        or "INCLUIDA EN LA ESTANCIA" in o
        or "INCLUIDO EN LA ESTANCIA" in o
        or ("NO FACTURABLE" in o and "HONORARIOS" in o)
        or ("PROCEDIMIENTO QUIRURGICO" in o and "NO PERTINENTE" in o)
    ):
        if "AGOTAMIENTO" in o and ("SALDO" in o or "CUPO" in o) and "DIFERENCIA" in o:
            return "TARIFA_SALDO"
        return "PROC_INDEPENDIENTE"
    # 7. Agotamiento de saldo / cupo.
    if "AGOTAMIENTO" in o and ("SALDO" in o or "CUPO" in o):
        return "TARIFA_SALDO"
    # 8. Medicamento / insumo: justificación de uso o cantidad.
    if "MEDICAMENTO" in o and (
        "NO SE JUSTIFICA" in o
        or "CANTIDAD" in o
        or "NO SE EVIDENCIA" in o
        or "SUMONISTRAD" in o
        or "SUMINISTRAD" in o
    ):
        return "INSUMO_MEDICAMENTO"
    # 9. Mala clasificación / re-encuadre de CUPS.
    if (
        "MALA CLASIFICACION" in o
        or "CLASIFICACION DE CUPS" in o
        or "SE AJUSTA A TARIFA CODIGO" in o
        or "SE AJUSTA A CODIGO" in o
        or "RE-ENCUADRE" in o
    ):
        return "MISCODIFICACION"
    # 9-bis. Valor de insumo/medicamento regido por intermediación, precio promedio o termómetro
    # de precios → defensa por tarifa institucional de dispositivos/insumos.
    if "INTERMEDIACION" in o or "TERMOMETRO DE PRECIOS" in o or "PRECIO PROMEDIO" in o:
        return "TARIFA_DISPOSITIVO"
    # 9-ter. Retención condicionada a lista de precios ("hasta tanto adjunten...").
    if "HASTA TANTO ADJUNTEN LISTA DE PRECIOS" in o or "HASTA TANTO ADJUNTEN" in o:
        return "LISTA_PRECIOS"
    # 9-quater. Componente (derechos de sala/honorarios) del 2do procedimiento "no facturable"
    # por liquidación de múltiples → desagregación.
    if "NO FACTURABLE" in o and "LIQUIDACION DE PROCEDIMIENTOS" in o:
        return "PROC_INDEPENDIENTE"
    # 9-quinquies. La descripción quirúrgica corresponde a OTRO procedimiento → discrepancia de codificación.
    if "DESCRIPCION QUIRURGICA CORRESPONDE A" in o:
        return "MISCODIFICACION"
    # 9-sexies. "Lo realizado se homologa a X que también facturan" → desagregación/no duplicidad.
    if "SE HOMOLOGA A" in o and "FACTURANDO" in o:
        return "PROC_INDEPENDIENTE"
    # 9-septies. Cantidad de pruebas según protocolo de banco de sangre → pertinencia clínica.
    if "BANCO DE SANGRE" in o:
        return "PERTINENCIA"
    # 10. Insumo/dispositivo con soporte de factura de compra/venta (pinza, casa ortopédica).
    if (
        "FACTURA DE VENTA" in o
        or "FACTURA DE COMPRA" in o
        or "CASA ORTOP" in o
        or "SIN SOPORTE DE FACTURA" in o
    ):
        return "INSUMO_FACTURA"
    # 11. Lista / listado de precios (salvo que sea un TA con MVC, que es disputa tarifaria).
    if ("LISTA DE PRECIOS" in o or "LISTADO DE PRECIOS" in o) and not (
        g.startswith("TA")
        and ("MAYOR VALOR" in o or "MVC" in o or "DIFERENCIA" in o or "SOAT" in o)
    ):
        return "LISTA_PRECIOS"
    # 11-bis. Diferencias con las CANTIDADES facturadas → acreditar cada unidad prestada.
    if "CANTIDADES FACTURADAS" in o:
        return "SOPORTE"
    # 12. Soporte / resultados que confirmen la prestación.
    if (
        "SIN RESULTADOS" in o
        or "SIN RESULTADO" in o
        or "RESULTADOS QUE CONFIRMEN" in o
        or "SOPORTE PDX" in o
        or "AYUDA DIAGNOSTICA" in o
        or "SOPORTES DE CUENTA" in o
        or "ANEXO TECNICO" in o
        or "ASPECTOS TECNICOS" in o
        or "NO SE EVIDENCIA RESULTADO" in o
        or "NO SOPORTAD" in o
        or "SIN SOPORTE" in o
        or "SIN JUSTIFICACION" in o
        or "NO SE IDENTIFICA SOPORTE" in o
        or "SIN EVIDENCIA DE REPORTE" in o
        or g.startswith("SO")
    ):
        return "SOPORTE"
    # 13. Tarifa / MVC / SOAT / mayor valor / diferencia / aval del valor.
    if (
        "MVC" in o
        or "SOAT" in o
        or "MAYOR VALOR" in o
        or "DIFERENCIA" in o
        or "NO HAY TARIFA PACTADA" in o
        or "NO SE ENCUENTRA TARIFA" in o
        or "TARIFA" in o
        or "AVAL PARA" in o
        or "AVALADA" in o
        or "AVALE EL VALOR" in o
        or "NO AVAL" in o
        or "PRECIO PROMEDIO" in o
        or "TERMOMETRO DE PRECIOS" in o
        or g.startswith("TA")
    ):
        return "TARIFA"
    # 14. Residual por prefijo.
    if g.startswith("AU"):
        return "AUTORIZACION"
    if g == "CL0601":
        return "MATERIALES"
    if g.startswith("CL"):
        return "PERTINENCIA"
    return "FACTURACION"


def arg(t):
    if t == "TARIFA":
        return (
            "el valor facturado corresponde a la tarifa institucional propia de la ESE Hospital Universitario de "
            "Santander, adoptada mediante el acto administrativo tarifario institucional vigente a la fecha de cada "
            "prestación (Resoluciones HUS 054 y 124 de 2026, o la resolución que corresponda a dicha fecha), tarifa que el Contrato "
            "Interadministrativo No. 440-DIGSA/DMBUG-2025 reconoce "
            "entre las partes en su Cláusula Segunda; por tanto, el valor facturado ES la tarifa pactada y no un "
            "mayor valor cobrado, quedando sin sustento la afirmación de que 'no se anexa acuerdo de tarifas', pues "
            "dicho acuerdo es el propio contrato y su anexo tarifario. La entidad glosadora —Dirección de Sanidad "
            "del Ejército, Dispensario Médico de Bucaramanga— es parte de ese contrato, de modo que alegar 'IPS "
            "sin contrato' contraría sus propios actos (venire contra factum proprium). La tarifa institucional "
            "pactada prevalece sobre la referencia SOAT UVB que el pagador aplica de manera unilateral y sin "
            "acuerdo que la sustituya. El hospital pone a disposición de la entidad el listado tarifario "
            "institucional que sustenta el cargo, por lo que no procede el descuento de la diferencia glosada."
        )
    if t == "TARIFA_SALDO":
        return (
            "el procedimiento quirúrgico facturado se liquidó a la tarifa institucional propia de la ESE HUS "
            "(Resoluciones HUS 054 y 124 de 2026), reconocida entre las partes por la Cláusula Segunda del "
            "Contrato Interadministrativo No. 440-DIGSA/DMBUG-2025, del cual la entidad glosadora es parte; por "
            "ello, sustituir unilateralmente dicha tarifa por el esquema SOAT contraría sus propios actos y el "
            "acuerdo vigente. El agotamiento de saldo o cupo es un asunto administrativo y presupuestal de la "
            "entidad contratante —a quien corresponde garantizar la disponibilidad presupuestal— que no está "
            "tipificado como causal admisible de glosa en el Manual Único de Glosas (Resolución 2284 de 2023), por "
            "lo que la causal tarifaria invocada está mal aplicada; además, el procedimiento contó con "
            "autorización previa expedida con antelación a su realización, que ampara el servicio bajo la buena fe "
            "contractual (art. 1603 del Código Civil y 871 del Código de Comercio) y la teoría de los actos "
            "propios. Cuando la entidad pretende adicionalmente subsumir el procedimiento en otro acto quirúrgico "
            "como valor único, se precisa que se trata de un procedimiento autónomo, con identificación y "
            "liquidación separada en la estructura de la tarifa institucional. [[PRUEBAS]] En consecuencia, no "
            "procede el descuento y se solicita el reconocimiento "
            "íntegro del valor facturado, con conciliación de la glosa de contenido tarifario conforme al Decreto "
            "4747 de 2007, art. 23."
        )
    if t == "RE_ENCUADRE":
        return (
            "no procede el re-encuadre unilateral del procedimiento facturado a un código distinto. El "
            "procedimiento efectivamente realizado corresponde al código facturado, y la homologación tarifaria "
            "SOAT no autoriza sustituir la identidad del procedimiento practicado ni su grupo. Conforme a la "
            "Cláusula Tercera del Contrato No. 440-DIGSA/DMBUG-2025, las objeciones se tramitan en los términos "
            "del Decreto 4747 de 2007, la Resolución 2284 de 2023 y la Ley 1438 de 2011 (art. 57)."
        )
    if t == "MISCODIFICACION":
        return (
            "el estudio de laboratorio facturado fue realizado por indicación del médico tratante como insumo "
            "indispensable para el diagnóstico y manejo del paciente, en ejercicio de la autonomía profesional "
            "amparada por el Artículo 17 de la Ley Estatutaria 1751 de 2015, y su resultado reposa en la historia "
            "clínica. La glosa se funda exclusivamente en una presunta 'mala clasificación de CUPS', causal que no "
            "está tipificada de forma taxativa en el Manual Único de Glosas (Resolución 2284 de 2023) —el cual ni "
            "siquiera adopta la CUPS—, por lo que la objeción carece de causal válida y es improcedente de origen. "
            "En todo caso, la pertinencia del examen efectivamente practicado prevalece sobre una eventual "
            "discrepancia formal frente al inicialmente autorizado (prevalencia de lo sustancial sobre lo formal), "
            "y el servicio realmente prestado debe reconocerse íntegramente a la tarifa institucional vigente "
            "(Resoluciones HUS 054 y 124 de 2026), sin que el pagador pueda enriquecerse sin causa. Su "
            "realización se acredita con la orden médica y el resultado. [[PRUEBAS]] Por lo anterior, se solicita "
            "el reconocimiento íntegro del cargo."
        )
    if t == "PROC_INDEPENDIENTE":
        return (
            "el procedimiento facturado corresponde a un acto asistencial con CUPS propio y desagregación tarifaria "
            "independiente, no incluido dentro del procedimiento principal en el que la entidad pretende "
            "subsumirlo. Conforme a la estructura tarifaria aplicable, cada línea facturada corresponde a un "
            "componente distinto del acto asistencial con su código y soporte propios, y no constituye duplicidad "
            "ni inclusión: la entidad pagadora no ha aportado prueba documental de una desagregación distinta ni "
            "de que el paquete incluya expresamente el procedimiento objetado, cuya realización efectiva —con "
            "objetivo terapéutico, tiempo, complejidad y recurso propios— consta en la nota operatoria o el registro clínico de la atención. "
            "Su pertinencia y técnica están amparadas por la autonomía profesional del médico tratante (Artículo "
            "17 de la Ley 1751 de 2015), sin que el auditor pueda sustituir retrospectivamente el criterio del "
            "profesional tratante ni encuadrar la objeción fuera de las causales taxativas de la Resolución 2284 de 2023. "
            "Reconocida su autonomía, su valor se liquida a la tarifa institucional propia de la ESE (Resoluciones "
            "HUS 054 y 124 de 2026), cuya estructura liquida estos actos por renglones separados y que fue "
            "reconocida por la Cláusula Segunda del Contrato No. 440-DIGSA/DMBUG-2025 —del cual la entidad "
            "glosadora es parte, por lo que alegar ausencia de contrato o de acuerdo tarifario contraría sus "
            "propios actos—, sin que el agotamiento de saldo, cuando se invoque, constituya fundamento admisible; "
            "se solicita el levantamiento de la glosa "
            "y el pago íntegro de lo facturado (Decreto 4747 de 2007; Ley 1438 de 2011, art. 57)."
        )
    if t == "ESTANCIA_CAUSACION":
        return (
            "el día de estancia objetado se causó efectivamente conforme a la regla de liquidación de estancias "
            "de la tarifa institucional de la ESE HUS: el día-cama se genera con la ocupación efectiva y el "
            "registro de ingreso del paciente al servicio, con los cuidados de enfermería y la disponibilidad "
            "asistencial correspondientes, sin que la norma contractual condicione su cobro a la pernoctación "
            "completa ni al corte de medianoche. La permanencia y la atención efectivamente prestada durante el "
            "día objetado se acreditan con las notas de ingreso y de enfermería. [[PRUEBAS]] Por ello, el cargo "
            "corresponde a un servicio real y liquidado a la tarifa institucional reconocida por el Contrato No. "
            "440-DIGSA/DMBUG-2025 (Resoluciones HUS 054 y 124 de 2026). En consecuencia, no procede el descuento "
            "del día de estancia facturado."
        )
    if t == "CALIDAD_ESTANCIA":
        return (
            "la estancia hospitalaria objetada obedeció a la evolución clínica del paciente y a los criterios "
            "médicos de permanencia y egreso documentados en las notas de evolución diarias de la historia "
            "clínica, en ejercicio de la autonomía profesional del médico tratante amparada por el Artículo 17 de "
            "la Ley Estatutaria 1751 de 2015. El nivel de cuidado se determina por los criterios clínicos "
            "consignados día a día —monitoreo, soporte y vigilancia—, con independencia de la hora del registro "
            "formal de una orden de traslado, sin que una interconsulta puntual borre la indicación del equipo "
            "tratante; el HUS, como institución de alta complejidad habilitada, está autorizado para prestar el "
            "servicio en el nivel facturado. Mientras el paciente permaneció pendiente de manejo quirúrgico no era "
            "egresable con seguridad y requirió manejo intrahospitalario efectivamente prestado; la "
            "programación del acto quirúrgico dentro del intervalo técnicamente indicado no desvirtúa la "
            "necesidad clínica de la permanencia ni la efectiva prestación del servicio de hospitalización, y toda prolongación "
            "derivada de demora en autorización, "
            "traslado o respuesta de la entidad pagadora tampoco es imputable al HUS (art. 1603 del Código Civil; "
            "art. 871 del Código de Comercio). En consecuencia, se solicita el reconocimiento del nivel de "
            "complejidad facturado y del valor objetado de la estancia, servicio real y efectivamente prestado."
        )
    if t == "INSUMO_MEDICAMENTO":
        return (
            "el medio de contraste facturado fue administrado por indicación del médico tratante para la "
            "realización del estudio radiológico contrastado, en ejercicio de la autonomía profesional (Artículo "
            "17 de la Ley 1751 de 2015), y la cantidad utilizada corresponde a la dosificación propia del "
            "procedimiento según el peso y la condición del paciente y la ficha técnica del producto. La cantidad "
            "administrada se ajusta a lo requerido y autorizado para el estudio; una vez emitida la autorización "
            "del apoyo diagnóstico por la entidad pagadora, no procede objetar las unidades efectivamente "
            "empleadas en su ejecución, en aplicación de la teoría de los actos propios. El uso y la cantidad se "
            "justifican con la orden del contraste y el registro de administración. [[PRUEBAS]] Por lo anterior, se "
            "solicita el levantamiento de la glosa y el pago íntegro de lo facturado."
        )
    if t == "INSUMO_FACTURA":
        return (
            "el insumo médico-quirúrgico facturado fue efectivamente utilizado en la atención, según la "
            "descripción quirúrgica y la hoja de gasto, que constituyen el soporte de uso exigido por la "
            "Resolución 2284 de 2023, sin que sea exigible la factura de compra del proveedor para acreditar la "
            "prestación. Su valor se rige por la tarifa institucional propia de la ESE HUS (Resoluciones HUS 054 y "
            "124 de 2026), reconocida por el Contrato No. 440-DIGSA/DMBUG-2025, y no por el costo de adquisición; "
            "la atención contó con la autorización correspondiente conforme al procedimiento contractual, por lo "
            "que no cabe alegar 'sobrecosto', 'sin contrato' ni 'sin autorización'. El dispositivo es de un solo "
            "uso y no fue reprocesado, de modo que las políticas de reúso no le son aplicables. La retención del "
            "30% 'en espera de conciliación' no corresponde a una causal presente y taxativa de glosa (Resolución "
            "2284 de 2023): la conciliación (Decreto 4747 de 2007, art. 23) es una vía posterior que no "
            "autoriza retener el pago, por lo que procede el reconocimiento íntegro del valor facturado."
        )
    if t == "MATERIALES":
        return (
            "el insumo o medicamento facturado fue efectivamente utilizado o administrado en la atención del "
            "paciente y registrado en la hoja de gasto, y su cobro por separado es procedente: no se trata de un "
            "elemento comprendido dentro de los derechos de sala, el ítem de materiales del grupo quirúrgico, los "
            "materiales de sujeción ni la estancia, y la entidad no acredita que figure en un listado de inclusión "
            "que obligue a las partes, correspondiendo a un consumo real, "
            "individualizable e independiente. Además, la tarifa institucional de la ESE HUS (Resoluciones HUS 054 "
            "y 124 de 2026), reconocida por la Cláusula Segunda del Contrato No. 440-DIGSA/DMBUG-2025 del cual la "
            "entidad glosadora es parte, codifica y liquida estos ítems como facturables por separado. El cargo se "
            "justifica con los soportes de consumo (Resolución 2284 de 2023). [[PRUEBAS]]"
        )
    if t == "SOPORTE":
        return (
            "el servicio, insumo o medicamento facturado fue efectivamente prestado, utilizado o administrado por "
            "indicación médica, y se encuentra soportado en la historia clínica remitida o en los sistemas de "
            "información asistencial del HUS, consultables por el equipo auditor, conforme a la integralidad de la "
            "historia clínica exigida por la Resolución 1995 de 1999. La prestación se acredita con su soporte "
            "específico —reporte de resultado con fecha y responsable para los estudios; descripción quirúrgica y "
            "hoja de gasto para los insumos; hoja de administración con hora y responsable para los "
            "medicamentos—, con lo cual queda sin sustento la objeción por ausencia de soporte (Resolución 2284 "
            "de 2023). [[PRUEBAS]] Por tratarse de un servicio realmente prestado y soportado, se solicita el "
            "levantamiento de la glosa y el pago íntegro de lo facturado."
        )
    if t == "LISTA_PRECIOS":
        return (
            "la glosa por falta de lista de precios es improcedente, por cuanto el valor del servicio glosado "
            "corresponde a la tarifa institucional propia de la ESE HUS adoptada por acto administrativo "
            "(Resoluciones HUS 054 y 124 de 2026) y reconocida entre las partes por la Cláusula Segunda del "
            "Contrato No. 440-DIGSA/DMBUG-2025. El tarifario institucional es un documento contractual preexistente "
            "que reposa en poder de ambas partes (Resolución 2284 de 2023). El hospital pone a disposición de la "
            "entidad la fila tarifaria del código glosado y el tarifario institucional aplicable, por lo que, "
            "subsistiendo el servicio efectivamente prestado, no procede la glosa."
        )
    if t == "TARIFA_DISPOSITIVO":
        return (
            "el valor del dispositivo médico o insumo facturado corresponde a la tarifa institucional propia de la "
            "ESE Hospital Universitario de Santander, adoptada por acto administrativo (Resoluciones HUS 054 y 124 "
            "de 2026 y, tratándose de material de osteosíntesis, la Resolución HUS 194 de 2025), reconocida entre "
            "las partes por la Cláusula Segunda del Contrato No. 440-DIGSA/DMBUG-2025 —del cual la entidad "
            "glosadora es parte—. Dicha tarifa prevalece sobre el esquema SOAT, el 'precio promedio del mercado' o "
            "cualquier homologación que el pagador aplique de manera unilateral. El dispositivo o insumo fue efectivamente "
            "utilizado en la atención, según la descripción quirúrgica y la hoja de gasto en los procedimientos "
            "quirúrgicos, o la orden médica y los registros clínicos de administración en los demás servicios, "
            "soportes de uso conformes con la Resolución 2284 de 2023, sin que sea exigible la factura de compra del "
            "proveedor para acreditar la prestación ni para fijar el valor, que se rige por la tarifa institucional "
            "y no por el costo de adquisición. En consecuencia, la diferencia glosada no es un mayor valor cobrado "
            "y no procede su descuento; el hospital pone a disposición de la entidad el tarifario institucional que "
            "sustenta el cargo."
        )
    if t == "PERTINENCIA":
        return (
            "el servicio fue prestado por indicación del profesional tratante y con plena pertinencia clínica, "
            "conforme a la condición del paciente documentada en la historia clínica (indicación, protocolo asistencial o remisión con "
            "diagnóstico que justifica el estudio, procedimiento o medicamento). La pertinencia de las ayudas "
            "diagnósticas y de los procedimientos es un elemento esencial del ejercicio profesional médico, "
            "amparado por la autonomía del Artículo 17 de la Ley Estatutaria 1751 de 2015, sin que el auditor "
            "pueda sustituir el criterio del tratante. La remisión del usuario a esta IPS no excluye la "
            "procedencia ni el pago de los servicios efectivamente realizados y soportados, por lo que la "
            "objeción de pertinencia no está llamada a prosperar frente a los registros clínicos de la atención. "
            "[[PRUEBAS]] Por lo anterior, se solicita el levantamiento de la glosa y el pago íntegro de lo "
            "facturado (Decreto 4747 de 2007)."
        )
    if t == "AUTORIZACION":
        return (
            "la atención facturada corresponde a la autorización expedida por la oficina de referencia y "
            "contrarreferencia del DMBUG, anexa a la cuenta conforme a la Cláusula Tercera del Contrato No. "
            "440-DIGSA/DMBUG-2025. Una eventual inconsistencia administrativa de la autorización no exonera del "
            "pago de los servicios efectivamente prestados y soportados en la historia clínica (Decreto 4747 de "
            "2007, art. 23)."
        )
    return (
        "el servicio fue efectivamente prestado, facturado conforme a la codificación CUPS y liquidado a la tarifa "
        "del Contrato No. 440-DIGSA/DMBUG-2025 vigente entre las partes, sin inconsistencia que amerite la "
        "objeción. El cobro se encuentra soportado en la historia clínica y en los RIPS anexos."
    )


# ─── Servicios desde el 31-07-2026: sin el contrato (DS-09) ────────────────

_INSTITUCIONAL = (
    "el valor facturado corresponde a la tarifa institucional propia de la ESE Hospital Universitario de "
    "Santander, adoptada mediante el acto administrativo tarifario institucional vigente a la fecha de cada "
    "prestación (Resoluciones HUS 054 y 124 de 2026, o la resolución que corresponda a dicha fecha), y no a "
    "un mayor valor cobrado."
)

# La entidad dice que no hay contrato ni acuerdo: se le contesta con el texto
# del área. Además de los patrones del motor, las formas que trae el export
# del Dispensario («POR NO HABER ACUERDO CONTRACTUAL», «NO CUENTA CON
# CONTRATO», «NO CUENTA CON UNA CONTRATACION ACTUAL»). Si la misma observación
# dice que SÍ hay acuerdo o convenio de tarifas, o tarifa pactada, no es este
# caso: el texto del área diría lo que la entidad no dijo.
_SIN_ACUERDO_DISPENSARIO = re.compile(
    r"NO\s+HABER\s+ACUERDO|NO\s+CUENTA\s+CON\s+(?:UNA\s+)?CONTRATACI[OÓ]N|"
    r"NO\s+CUENTA\s+CON\s+CONTRATO|NO\s+SE\s+TIENE\s+CONTRATO|"
    r"NO\s+(?:SE\s+TIENE|EXISTE|HAY)\s+(?:UN\s+)?(?:ACUERDO|CONVENIO)",
    re.I,
)
_DICE_QUE_HAY_ACUERDO = re.compile(
    r"SE\s+TIENE\s+(?:ACUERDO|CONVENIO|TARIFA\s+PACTADA)|(?:ACUERDO|CONVENIO)\s+DE\s+TARIFAS|"
    r"TARIFAS?\s+PACTADAS?\s+A\s+OFERTA",
    re.I,
)
# Lo que la entidad NIEGA no cuenta como lo que afirma: «NO SE TIENE TARIFA
# PACTADA», «NO CUENTA CON UNA CONTRATACION ACTUAL O TARIFA PACTADA», «NO SE
# EVIDENCIA TARIFA PACTADA», «SIN CONTRATO NI ACUERDO DE TARIFAS», «NO EXISTE
# ACUERDO DE TARIFAS», «TARIFA NO INCLUIDA EN CONTRATO NO. 440» (26-10-2026).
# Se quita antes de buscar acuerdos y valores de otro documento. «NO SE TIENE
# CONTRATO SE TIENE ACUERDO…» no se toca: lo que viene después sí lo afirma.
_NEGADO = re.compile(
    r"(?:\bNO\s+(?:SE\s+TIENE|SE\s+EVIDENCIA|HAY|EXISTE|CUENTA\s+CON)|\bSIN|\bNI)\s+"
    r"(?:(?:UNA?|EL|LA|CONTRATACI[OÓ]N|CONTRATO|ACTUAL|O|NI)\s+)*"
    r"(?:TARIFAS?\s+PACTADAS?|(?:ACUERDO|CONVENIO)(?:\s+DE\s+(?:TARIFAS|VOLUNTADES))?)"
    r"|NO\s+INCLUID[AO]S?\s+EN\s+(?:EL\s+)?CONTRATO(?:\s+NO\.?)?\s*440",
    re.I,
)
# La entidad toma el valor de un anexo, una propuesta o un acuerdo de tarifas
# de otra vigencia: el ajuste del año no se le puede negar en forma unilateral.
_VALOR_DE_OTRA_VIGENCIA = re.compile(
    r"ANEXO\s+ECON[OÓ]MICO|PROPUESTA\s+ECON[OÓ]MICA|(?:ACUERDO|CONVENIO)\s+DE\s+TARIFAS|OFERTA\s+INSTITUCIONAL|"
    r"RECONOCIMIENTO\s+DEL\s+GASTO|ACTA\s+DE\s+RECONOCIMI|CONTRATO\s+(?:NO\.?\s*)?440|TARIFA\s+PACTADA|"
    r"TARIFA\s+CONTRACTUAL",
    re.I,
)
_GLOSA_TOTAL = re.compile(r"VALOR\s+TOTAL\s+DE\s+LA\s+FACTURA", re.I)
# Un segundo motivo: «… NO LUGAR A COBRO … ADEMÁS MVC SEGÚN CONTRATO …».
_ADEMAS_MVC = re.compile(r"ADEM[AÁ]S\s+(?:MVC|MAYOR\s+VALOR)", re.I)


def alega_ademas_mvc(obs) -> bool:
    """¿La entidad suma un mayor valor cobrado al motivo principal de la glosa?"""
    return bool(_ADEMAS_MVC.search(norm(obs)))


def _sin_lo_negado(o: str) -> str:
    return _NEGADO.sub(" ", o)


def alega_sin_acuerdo(obs) -> bool:
    """¿La entidad objeta diciendo que no hay contrato ni acuerdo de voluntades?"""
    o = norm(obs)
    if _DICE_QUE_HAY_ACUERDO.search(_sin_lo_negado(o)):
        return False
    return objeta_falta_de_contrato(o) or bool(_SIN_ACUERDO_DISPENSARIO.search(o))


def arg_tarifa_sin_contrato(obs) -> tuple[str, bool]:
    """(argumento, ¿trae su propia petición?) de una glosa de TARIFAS sin el contrato.

    Sin una sola cifra (DS-08). Si la entidad alega que no hay acuerdo, va el
    texto del área, literal, que cierra con su propia petición.
    """
    o = norm(obs)
    if alega_sin_acuerdo(o):
        return _INSTITUCIONAL + " " + TEXTO_AREA_SIN_ACUERDO, True
    partes = [
        _INSTITUCIONAL,
        "La entidad pagadora sustituye esa tarifa por un valor que ella misma escoge y lo aplica de manera "
        "unilateral, sin título que la habilite para fijar el valor de las atenciones prestadas ni para "
        "descontar diferencia alguna sobre lo facturado; y corresponde a quien objeta "
        "motivar y soportar el valor que pretende aplicar (Resolución 2284 de 2023), lo que la objeción no "
        "hace.",
    ]
    if _VALOR_DE_OTRA_VIGENCIA.search(_sin_lo_negado(o)):
        partes.append(
            "Que la entidad liquide con un valor tomado de otro documento —un anexo, una propuesta, un "
            "acuerdo de tarifas o un acta propia— no la habilita para desconocer la tarifa institucional "
            "vigente a la fecha de la prestación, que se actualiza por acto administrativo en cada anualidad."
        )
    if _GLOSA_TOTAL.search(o):
        partes.append(
            "Además, la objeción no se limita a una diferencia: descuenta el valor total de lo facturado, con "
            "lo que desconoce íntegramente un servicio efectivamente prestado y soportado."
        )
        partes.append("En consecuencia, no procede el descuento del valor glosado.")
    else:
        partes.append("En consecuencia, no procede el descuento de la diferencia glosada.")
    return " ".join(partes), False


# Lo que cambia frente a `arg()` en cada plantilla: la cita del contrato sale,
# y el resto del argumento queda igual, palabra por palabra.
_SIN_CONTRATO = {
    "TARIFA_SALDO": (
        "(Resoluciones HUS 054 y 124 de 2026), reconocida entre las partes por la Cláusula Segunda del "
        "Contrato Interadministrativo No. 440-DIGSA/DMBUG-2025, del cual la entidad glosadora es parte; por "
        "ello, sustituir unilateralmente dicha tarifa por el esquema SOAT contraría sus propios actos y el "
        "acuerdo vigente.",
        "(Resoluciones HUS 054 y 124 de 2026), y sustituirla unilateralmente por el esquema SOAT carece de "
        "título.",
    ),
    "RE_ENCUADRE": (
        "Conforme a la Cláusula Tercera del Contrato No. 440-DIGSA/DMBUG-2025, las objeciones se tramitan en los "
        "términos",
        "Las objeciones se tramitan en los términos",
    ),
    "PROC_INDEPENDIENTE": (
        "cuya estructura liquida estos actos por renglones separados y que fue reconocida por la Cláusula "
        "Segunda del Contrato No. 440-DIGSA/DMBUG-2025 —del cual la entidad glosadora es parte, por lo que "
        "alegar ausencia de contrato o de acuerdo tarifario contraría sus propios actos—, sin que",
        "cuya estructura liquida estos actos por renglones separados, sin que",
    ),
    "ESTANCIA_CAUSACION": (
        "liquidado a la tarifa institucional reconocida por el Contrato No. 440-DIGSA/DMBUG-2025 (Resoluciones "
        "HUS 054 y 124 de 2026)",
        "liquidado a la tarifa institucional de la ESE (Resoluciones HUS 054 y 124 de 2026)",
    ),
    "INSUMO_FACTURA": (
        "(Resoluciones HUS 054 y 124 de 2026), reconocida por el Contrato No. 440-DIGSA/DMBUG-2025, y no por el "
        "costo de adquisición; la atención contó con la autorización correspondiente conforme al procedimiento "
        "contractual, por lo que no cabe alegar 'sobrecosto', 'sin contrato' ni 'sin autorización'.",
        "(Resoluciones HUS 054 y 124 de 2026), y no por el costo de adquisición; la atención contó con la "
        "autorización correspondiente, por lo que no cabe alegar 'sobrecosto' ni 'sin autorización'.",
    ),
    "MATERIALES": (
        "(Resoluciones HUS 054 y 124 de 2026), reconocida por la Cláusula Segunda del Contrato No. "
        "440-DIGSA/DMBUG-2025 del cual la entidad glosadora es parte, codifica",
        "(Resoluciones HUS 054 y 124 de 2026) codifica",
    ),
    "LISTA_PRECIOS": (
        "(Resoluciones HUS 054 y 124 de 2026) y reconocida entre las partes por la Cláusula Segunda del "
        "Contrato No. 440-DIGSA/DMBUG-2025. El tarifario institucional es un documento contractual "
        "preexistente que reposa en poder de ambas partes",
        "(Resoluciones HUS 054 y 124 de 2026). El tarifario institucional es un acto administrativo "
        "preexistente",
    ),
    "TARIFA_DISPOSITIVO": (
        "la Resolución HUS 194 de 2025), reconocida entre las partes por la Cláusula Segunda del Contrato No. "
        "440-DIGSA/DMBUG-2025 —del cual la entidad glosadora es parte—.",
        "la Resolución 100 de 2026 con su Anexo No. 9).",
    ),
    "AUTORIZACION": (
        "anexa a la cuenta conforme a la Cláusula Tercera del Contrato No. 440-DIGSA/DMBUG-2025.",
        "anexa a la cuenta.",
    ),
    "FACTURACION": (
        "liquidado a la tarifa del Contrato No. 440-DIGSA/DMBUG-2025 vigente entre las partes",
        "liquidado a la tarifa institucional de la ESE (Resoluciones HUS 054 y 124 de 2026)",
    ),
}


def arg_sin_contrato(t, obs="") -> tuple[str, bool]:
    """(argumento, ¿trae su propia petición?) para servicios desde el 31-07-2026."""
    if t == "TARIFA":
        return arg_tarifa_sin_contrato(obs)
    texto = arg(t)
    if t in _SIN_CONTRATO:
        viejo, nuevo = _SIN_CONTRATO[t]
        viejo, nuevo = " ".join(viejo.split()), " ".join(nuevo.split())
        plano = " ".join(texto.split())
        if viejo not in plano:
            raise ValueError(
                f"La plantilla {t} cambió y ya no trae la cita del contrato que se quita."
            )
        texto = plano.replace(viejo, nuevo)
    if "440" in texto:
        raise ValueError(f"La plantilla {t} todavía nombra el contrato 440.")
    if t != "TARIFA_DISPOSITIVO" and alega_ademas_mvc(obs):
        # El segundo motivo también se contesta, sin cifras (DS-08).
        texto += " En cuanto al mayor valor que la objeción alega además, " + _INSTITUCIONAL
    if t != "TARIFA_DISPOSITIVO" and alega_sin_acuerdo(obs):
        # La entidad alega además que no hay acuerdo (HUS0000566795 #2, 26-10-2026):
        # va también el texto del área, que cierra con su propia petición. El
        # material de osteosíntesis no: se defiende por precio (Resolución 100).
        return texto + " " + TEXTO_AREA_SIN_ACUERDO, True
    return texto, False


# ─── El soporte que invoca la respuesta (P-117, 27-10-2026) ────────────────
# El robot del SIMED no sube archivos (`--sin-soportes`, DS-16), así que el
# texto no dice «se anexa» ni «se aporta». Yesid, 27-10-2026: el soporte se
# NOMBRA, con el archivo y la página del PDF donde está («… OBRA EN EL ARCHIVO
# <archivo>, PÁGINA <n>, DE LOS SOPORTES RADICADOS CON LA FACTURA»); si el
# indexador no lo encuentra, va la frase de MG-02 («EL HOSPITAL PONE A
# DISPOSICIÓN DE LA ENTIDAD …») y la glosa queda marcada para revisar.
#
# Qué documentos invoca cada plantilla: (documentos, ¿son alternativos?). Los del
# SOPORTE genérico son alternativos —el resultado para un estudio, la
# descripción quirúrgica y la hoja de gasto para un insumo, la hoja de
# administración para un medicamento—: se nombra el que se halle, y si no se
# halla ninguno se ofrece el soporte específico.
MARCA_PRUEBAS = "[[PRUEBAS]]"
DOCUMENTOS_QUE_INVOCA: dict[str, tuple[tuple[str, ...], bool]] = {
    "TARIFA_SALDO": (("LA DESCRIPCIÓN QUIRÚRGICA",), False),
    "MISCODIFICACION": (("LA ORDEN MÉDICA", "EL REPORTE DE RESULTADO"), False),
    "ESTANCIA_CAUSACION": (("LA NOTA DE INGRESO", "LAS NOTAS DE ENFERMERÍA"), False),
    "INSUMO_MEDICAMENTO": (("LA ORDEN MÉDICA", "EL REGISTRO DE ADMINISTRACIÓN"), False),
    "MATERIALES": (("LA HOJA DE GASTO",), False),
    "SOPORTE": (
        (
            "EL REPORTE DE RESULTADO",
            "LA DESCRIPCIÓN QUIRÚRGICA",
            "LA HOJA DE GASTO",
            "EL REGISTRO DE ADMINISTRACIÓN",
        ),
        True,
    ),
    "PERTINENCIA": (("LA HISTORIA CLÍNICA",), False),
}
# Cómo se titula cada documento dentro de un expediente del HUS (sin tildes).
TERMINOS_DE_LOS_DOCUMENTOS: dict[str, tuple[str, ...]] = {
    "LA DESCRIPCIÓN QUIRÚRGICA": (
        "DESCRIPCION QUIRURGICA",
        "NOTA OPERATORIA",
        "PROTOCOLO QUIRURGICO",
    ),
    "LA ORDEN MÉDICA": ("ORDEN MEDICA", "FORMULA MEDICA", "PRESCRIPCION"),
    "EL REPORTE DE RESULTADO": (
        "REPORTE DE RESULTADO",
        "INFORME DE RESULTADO",
        "RESULTADO DE LABORATORIO",
        "RESULTADOS DE LABORATORIO",
    ),
    "LA NOTA DE INGRESO": ("NOTA DE INGRESO",),
    "LAS NOTAS DE ENFERMERÍA": ("NOTAS DE ENFERMERIA", "NOTA DE ENFERMERIA"),
    "EL REGISTRO DE ADMINISTRACIÓN": (
        "HOJA DE ADMINISTRACION DE MEDICAMENTOS",
        "REGISTRO DE ADMINISTRACION",
        "KARDEX",
    ),
    "LA HOJA DE GASTO": ("HOJA DE GASTO", "HOJA DE GASTOS"),
    "LA HISTORIA CLÍNICA": ("HISTORIA CLINICA",),
}
# El tipo de archivo de la Res. 2284/2023 (el prefijo del nombre: DQX_…, PDX_…)
# también dice qué documento es. Se usa solo con una página que nombra el CUPS y
# no trae el título de otro documento (lo propuso Claude, 27-10-2026: en el lote
# del 26-10 la descripción quirúrgica titulaba la página 1 y nombraba el CUPS en
# la 3, y el resultado del PDX no decía «REPORTE DE RESULTADO»). El HEV y el PDE
# no van: traen de todo.
PREFIJOS_DE_LOS_DOCUMENTOS: dict[str, tuple[str, ...]] = {
    "LA DESCRIPCIÓN QUIRÚRGICA": ("DQX",),
    "EL REPORTE DE RESULTADO": ("PDX",),
    "EL REGISTRO DE ADMINISTRACIÓN": ("HAM",),
    "LA ORDEN MÉDICA": ("OPF",),
}
# En el SOPORTE genérico la página tiene que nombrar el servicio glosado: la
# descripción quirúrgica de OTRO procedimiento no prueba el que se glosó.
EXIGE_EL_SERVICIO = frozenset({"SOPORTE"})
_SOPORTE_ESPECIFICO = "EL SOPORTE ESPECÍFICO DE LA PRESTACIÓN"


def _y(nombres: list[str]) -> str:
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " Y " + nombres[-1]


def oracion_de_las_pruebas(tipo: str, hallazgos: dict | None = None) -> str:
    """La oración que nombra los soportes de la plantilla, armada con el dato.

    `hallazgos` = {documento: {"archivo", "pagina"}} del indexador. Lo hallado
    se nombra con su archivo y su página; lo que no, se ofrece (MG-02).
    """
    if tipo not in DOCUMENTOS_QUE_INVOCA:
        return ""
    documentos, alternativos = DOCUMENTOS_QUE_INVOCA[tipo]
    hallazgos = hallazgos or {}
    partes = []
    for d in documentos:
        h = hallazgos.get(d)
        if h:
            verbo = "OBRAN" if d.startswith(("LAS ", "LOS ")) else "OBRA"
            partes.append(
                f"{d} {verbo} EN EL ARCHIVO {str(h['archivo']).upper()}, PÁGINA {int(h['pagina'])}, "
                "DE LOS SOPORTES RADICADOS CON LA FACTURA."
            )
    if alternativos:
        if not partes:
            partes.append(f"EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD {_SOPORTE_ESPECIFICO}.")
    else:
        faltan = [d for d in documentos if not hallazgos.get(d)]
        if faltan:
            partes.append(f"EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD {_y(faltan)}.")
    return " ".join(partes)


def no_hallados(tipo: str, hallazgos: dict | None = None) -> list[str]:
    """Los documentos que la plantilla invoca y el indexador no encontró."""
    if tipo not in DOCUMENTOS_QUE_INVOCA:
        return []
    documentos, alternativos = DOCUMENTOS_QUE_INVOCA[tipo]
    hallazgos = hallazgos or {}
    if alternativos:
        return [] if any(hallazgos.get(d) for d in documentos) else [_SOPORTE_ESPECIFICO]
    return [d for d in documentos if not hallazgos.get(d)]


def con_las_pruebas(texto: str, tipo: str, hallazgos: dict | None) -> str:
    """El escrito ya redactado, con la oración de las pruebas armada con lo hallado.

    Cambia solo la oración que puso `redactar` (la de MG-02), que es del motor
    y se sabe cuál es; el resto del texto queda igual.
    """
    antes = oracion_de_las_pruebas(tipo)
    if not antes or not hallazgos:
        return texto
    return texto.replace(antes, oracion_de_las_pruebas(tipo, hallazgos), 1)


def _poner_pruebas(texto: str, tipo: str) -> str:
    return " ".join(texto.replace(MARCA_PRUEBAS, oracion_de_las_pruebas(tipo)).split())


def argumento(t, obs="", con_contrato=False) -> str:
    """El argumento de la plantilla tal como va en el escrito (sin la apertura)."""
    return _argumento(t, obs, con_contrato)[0]


def _argumento(t, obs, con_contrato) -> tuple[str, bool]:
    texto, con_peticion = (arg(t), False) if con_contrato else arg_sin_contrato(t, obs)
    return _poner_pruebas(texto, t), con_peticion


def es_de_tarifas(code) -> bool:
    return str(code or "").strip().upper().startswith("TA")


def redactar(factura, code, cups, serv, valor, obs, con_contrato=False):
    """El escrito de una objeción y su tipo.

    `con_contrato=True` solo para servicios prestados hasta el 30-07-2026
    (DS-09): cita el Contrato 440-DIGSA/DMBUG-2025. Por defecto, sin él.
    """
    t = clasificar(code, obs)
    argumento_, con_peticion = _argumento(t, obs, con_contrato)
    # DS-08: en las glosas de tarifas, ni siquiera el valor objetado; tampoco
    # cuando el escrito contesta además un mayor valor cobrado o la falta de acuerdo.
    sin_cifra = es_de_tarifas(code) or (
        not con_contrato and (alega_ademas_mvc(obs) or alega_sin_acuerdo(obs))
    )
    valor_txt = "" if sin_cifra else f" ({money(valor)})"
    cierre = CIERRE_MESA if con_peticion else CIERRE
    txt = (
        f"ESE HUS no acepta la glosa aplicada a la factura {factura} por la Dirección de Sanidad del Ejército – "
        f"Dispensario Médico de Bucaramanga. Frente al cargo por código {cups} {serv}{valor_txt}, objetado "
        f"bajo el concepto {code}: {argumento_} {cierre}"
    )
    return " ".join(txt.split()).upper(), t
