"""Las marcas con que el motor deja un escrito sin radicar, y qué clase de motivo es cada una.

07-10-2026 — pedido de Yesid: «implementar todas las mejoras necesarias para
que ya se deje de salir respuestas con NO LISTO» (la batería del 06-10 en el
PC: 72 de 78 escritos NO LISTO). Con una IA de prueba que contesta la objeción
(`tools/medir_bateria_sin_ia.py`), el motor de ese día dejaba 51 de los 58
casos de la batería NO LISTO: el NO LISTO lo ponían sobre todo los datos que
faltan, no el escrito.

Por eso los motivos se separan en dos clases:
- **defecto del escrito**: el texto dice algo que no se puede radicar (una cita
  inventada, un soporte que nadie vio, no contesta lo objetado) o hay que
  volver a analizar (la glosa es de otra factura, la entidad no se sabe). Eso
  es NO LISTO.
- **dato que falta**: el escrito está bien, pero antes de radicar el auditor
  completa algo que el motor no tiene: anexar el soporte que no está en la
  carpeta del servidor, la fecha del servicio, la cifra de la tarifa. Eso es
  «LISTO — antes de radicar, complete…»: no es un error del texto.

Ante la duda, un motivo se queda como defecto: radicar un escrito malo cuesta
más que revisarlo dos veces.

Vive aparte de `glosa_service` para que el Excel y el PDF radicables (que
quitan los avisos del motor antes de entregar el papel a la entidad) usen la
misma lista que el freno, sin cargar el motor entero.
"""

from __future__ import annotations

from app.services.frenos_del_escrito import (
    MARCA_CODIGO_DE_LA_ENTIDAD,
    MARCA_CODIGO_SIN_FUENTE,
    MARCA_DESCUENTO_DE_FOMAG,
    MARCA_DOCUMENTO_QUE_NADIE_PIDIO,
    MARCA_EXCEDENTE_Y_PIDE_TODO,
    MARCA_FILA_QUE_NO_NOMBRA,
    MOTIVO_CODIGO_DE_LA_ENTIDAD,
    MOTIVO_CODIGO_SIN_FUENTE,
    MOTIVO_DESCUENTO_DE_FOMAG,
    MOTIVO_DOCUMENTO_QUE_NADIE_PIDIO,
    MOTIVO_EXCEDENTE_Y_PIDE_TODO,
    MOTIVO_FILA_QUE_NO_NOMBRA,
)

# 20-10-2026 (novena revisión en contra). La partición por dosis
# (`glosa_service._particion_por_dosis`) acepta una parte con RE9801 y la base
# quedaba con $0 aceptados. Si la partición guarda sola esa plata no lo ha
# decidido Yesid: mientras tanto, NO LISTO hasta que el gestor la confirme en
# «Valor aceptado» y vuelva a analizar. En la respuesta, el motor cambia este
# motivo por el que trae la cifra.
# 26-11-2026 (MG-25, P-251; Yesid: «el motor nunca va aceptar nada»). La partición
# ya no acepta: el escrito dice que el hospital verificará las dosis restantes y lo
# llevará a la mesa de conciliación (`glosa_service.recuadro_dosis_por_verificar`).
# La marca se queda para que un escrito guardado antes, con la parte aceptada, siga
# frenado y su recuadro no llegue al papel.
MARCA_DOSIS_SIN_CONFIRMAR = "LA PARTICIÓN POR DOSIS ACEPTA UNA PARTE QUE EL GESTOR NO HA CONFIRMADO"
MOTIVO_DOSIS_SIN_CONFIRMAR = (
    "La partición por dosis acepta una parte que el gestor no ha confirmado"
)

# 20-10-2026 (undécima revisión en contra). El escrito nombra menos dosis que las
# facturadas y el motor no sabe leer, sin adivinar, si es el total probado o un
# pedazo del kardex (`glosa_service._dosis_en_duda`). Antes salía LISTO con
# RE9901 y sin aviso, o con una partición falsa. No se reparte plata ni se pone
# RE9801: NO LISTO hasta que el gestor lo mire. Es un defecto, no un dato que
# falta: el texto puede estar pidiendo el 100 % de algo que no se probó. En la
# respuesta, el motor cambia este motivo por el que trae la cifra
# (`glosa_service.motivo_dosis_en_duda`).
MARCA_DOSIS_EN_DUDA = "LAS DOSIS QUE PRUEBA EL ESCRITO NO SE PUEDEN LEER SIN ADIVINAR"
MOTIVO_DOSIS_EN_DUDA = (
    "El escrito nombra menos dosis que las facturadas y no se sabe si son todas las que "
    "prueba el kardex"
)

# 20-10-2026 (décima revisión, frente «soat-pct»). En una glosa de tarifa con el
# bloque SOAT («LA CUENTA YA ESTÁ HECHA»), la IA escribe la cuenta y una de las
# limpiezas de las cifras (Rondas 11 y 13) cambia alguna por «el valor objetado
# consignado en el expediente». El papel queda diciendo, por ejemplo, que el −5 %
# del contrato es lo objetado. Solo con ese bloque: sin él, todo sigue igual.
# Revisión del arreglo (20-10): también cuando la limpieza dejó la cifra tal cual
# porque se parece a otra conocida («$2.000.000» por el 200000 del auxilio de
# transporte). Por eso la marca y el motivo ya no dicen solo «se cambió».
MARCA_CIFRA_SOAT_CAMBIADA = "UNA CIFRA DE LA CUENTA SOAT NO SALE DE LA GLOSA NI DEL MOTOR"
MOTIVO_CIFRA_SOAT_CAMBIADA = (
    "Una cifra de la cuenta SOAT que escribió la IA no salió de la glosa ni del motor "
    "(por ejemplo el −X % del contrato), y el escrito la dejó tal cual o la cambió por «el "
    "valor objetado consignado en el expediente»: escríbala bien o quítela antes de radicar"
)

# 24-11-2026 (HUS0000574344, PROTEGER; Yesid: «prueba, error, corrección,
# implementación»). Sin contrato, la entidad reconoce el servicio a la tarifa SOAT
# (UVB) plena y glosa lo que el hospital cobró por encima. El texto fijo de tarifa
# sin contrato decía que se facturó a SOAT pleno y pedía el pago «conforme al
# manual tarifario SOAT», que es lo que la entidad ya pagó. La diferencia solo se
# defiende con la tarifa propia del hospital (MG-06), y eso lo decide el auditor
# (`soat_pleno_reconocido`). Esta marca va solo cuando el catálogo del motor no
# trae esa tarifa: el escrito no tiene con qué defender la diferencia. Es un
# defecto, no un dato que falta. Con la tarifa en el catálogo, el recuadro es otro
# y solo pide REVISAR.
# 02-12-2026 (F6 del plan único; PU-10). Con QUALITY_GATE_ENABLED encendido, el escrito
# pasa por el quality gate: la IA lo escribe, el gate lo revisa y, si no pasa, lo vuelve a
# pedir, hasta tres veces. Si ninguna versión pasa, hasta hoy el «mejor intento» salía
# como un escrito más (el estado ESCALAR_HUMANO quedaba en una variable que nadie leía).
# El plan: «si el refinamiento falla, sale NO LISTO con el motivo». Es un defecto del
# texto: se revisa lo que encontró el gate o se vuelve a analizar.
MARCA_QUALITY_GATE_NO_APROBO = "EL QUALITY GATE NO APROBÓ ESTE ESCRITO"
MOTIVO_QUALITY_GATE_NO_APROBO = (
    "El quality gate no aprobó el escrito: ninguna de sus versiones pasó sus revisiones. "
    "Revise lo que encontró o vuelva a analizar"
)

MARCA_SOAT_PLENO_RECONOCIDO = "LA ENTIDAD YA RECONOCE LA TARIFA SOAT PLENA"
MOTIVO_SOAT_PLENO_RECONOCIDO = (
    "La entidad ya paga la tarifa SOAT plena, no hay contrato y el motor no tiene la "
    "tarifa propia del hospital para ese servicio. Lo decide el auditor"
)

MARCAS_DE_BLOQUEO = (
    ("NO RADICAR TODAVÍA", "Falta el soporte de la causal en el expediente"),
    # 12-11-2026 (prueba y error de «Analizar glosa», punto 5). Con dos códigos
    # y la IA caída, el segundo quedó sin contestar y el escrito salió LISTO.
    # La frase es la del aviso (`multi_codigo.FRASE_DE_CODIGO_SIN_CONTESTAR`,
    # en mayúsculas porque así se busca); una prueba cuida que no se separen.
    (
        "NO PUDIERON PROCESARSE AUTOMÁTICAMENTE",
        "Un código de la glosa quedó sin contestar: respóndalo antes de radicar",
    ),
    ("NO SE IDENTIFICÓ LA ENTIDAD PAGADORA", "No se sabe a qué entidad se le responde"),
    # 06-10-2026 (GL-4964). Ver `factura_de_otra_fila`.
    ("LA FILA PEGADA ES DE OTRA FACTURA", "La glosa pegada es de otra factura"),
    # 20-10-2026 (cuarta revisión en contra, p75). El campo venía vacío y la
    # factura salió de un rótulo del texto, no de la fila (`factura_por_confirmar`).
    (
        "LA FACTURA DEL ESCRITO SALIÓ DEL TEXTO DE LA GLOSA",
        "La factura salió del texto de la glosa: confírmela en el campo «N° Factura»",
    ),
    (
        "AFIRMA CONTENIDO DE DOCUMENTOS QUE NO SE ADJUNTARON",
        "Afirma lo que dice un documento que no se adjuntó",
    ),
    (
        "DICE QUÉ CONTIENE UN DOCUMENTO QUE NO SE APORTÓ",
        "Afirma lo que dice un documento que no se aportó",
    ),
    (
        "CONTRADICE LA TARIFA PACTADA QUE TIENE EL MOTOR",
        "El escrito contradice el contrato que el motor tiene cargado",
    ),
    # 14-10-2026 — decisión de Yesid del 14-10 (batería b5dd0fd1, H07): «Si el
    # escrito afirma la vigencia o la tarifa del contrato, segundo intento y NO
    # LISTO.» Es un defecto del texto, no la fecha que falta: aunque el auditor
    # complete la fecha, la frase hay que quitarla o volver a analizar.
    (
        "EL ESCRITO AFIRMA EL CONTRATO O SU TARIFA SIN LA FECHA DEL SERVICIO",
        "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio",
    ),
    # 24-11-2026 (UISALUD, factura HUS0000550157). Con una entidad sin contrato,
    # el escrito afirmó un «ANEXO TARIFARIO ADJUNTO AL CONTRATO» que no existe.
    # Es un defecto del texto: la frase hay que quitarla. Si el contrato sí
    # existe, se carga en el motor y se vuelve a analizar.
    (
        "EL ESCRITO AFIRMA UN CONTRATO QUE EL MOTOR NO CONOCE CON ESTA ENTIDAD",
        "Afirma un contrato que el motor no conoce con esta entidad",
    ),
    # 25-11-2026 (HUS0000577566, FAMISANAR; tarea 55). Los frenos del escrito de la
    # IA en `frenos_del_escrito`: el código que no sale de ninguna parte, el que se le
    # atribuye a la entidad sin estar en su glosa, el documento que la glosa no pide
    # y la fila del plan que el escrito no nombra. Son defectos del texto.
    (MARCA_CODIGO_SIN_FUENTE, MOTIVO_CODIGO_SIN_FUENTE),
    (MARCA_CODIGO_DE_LA_ENTIDAD, MOTIVO_CODIGO_DE_LA_ENTIDAD),
    (MARCA_DOCUMENTO_QUE_NADIE_PIDIO, MOTIVO_DOCUMENTO_QUE_NADIE_PIDIO),
    (MARCA_FILA_QUE_NO_NOMBRA, MOTIVO_FILA_QUE_NO_NOMBRA),
    # 27-11-2026 (FOMAG HUS0000580849, P-44): el descuento de FOMAG no está decidido.
    (MARCA_DESCUENTO_DE_FOMAG, MOTIVO_DESCUENTO_DE_FOMAG),
    # 09-12-2026 (P-43): reconoce que lo facturado supera la tarifa de referencia y
    # pide todo.
    (MARCA_EXCEDENTE_Y_PIDE_TODO, MOTIVO_EXCEDENTE_Y_PIDE_TODO),
    # 08-09-2026 (caso 2). El escrito enumeraba los nueve soportes con los
    # que «se radicó» la factura sin señalar un folio y sin un solo PDF
    # adjunto. El aviso ya salía; lo que faltaba era que impidiera radicar.
    ("AFIRMA SIN PROBAR", "Dice que aportó soportes pero no señala ninguno"),
    # 30-09-2026 (caso 5 de la prueba, FA0801; aprobado por Yesid).
    (
        "NIEGA UN COBRO DOBLE SIN PRUEBA",
        "Niega el cobro doble que precisa la entidad sin un registro que lo pruebe",
    ),
    # 09-10-2026 (batería 71cab92a, N19; decisión de Yesid: «REVISAR + NO LISTO»).
    (
        "NIEGA UNA DIFERENCIA DE CANTIDADES SIN PRUEBA",
        "Niega la diferencia de cantidades que precisa la entidad sin un registro que lo pruebe",
    ),
    # 23-11-2026 (P-186, PN-77; Yesid: «NO LISTO (Recomendado)»). La entidad precisa
    # un cobro doble o una diferencia de cantidades, no se leyó ningún registro, y el
    # escrito no dice qué hará el hospital si se confirma (la fórmula del 30-09).
    # 26-11-2026 (P-251, MG-25): el escrito dice que el hospital acepta, reconoce o
    # asume una parte, y nadie escribió nada en «Valor aceptado»
    # (`glosa_service.escrito_que_acepta`). Yesid: «el motor nunca va aceptar nada».
    (
        "EL ESCRITO ACEPTA, Y DESDE EL MOTOR NO SE ACEPTA NADA",
        "El escrito acepta una parte y nadie escribió nada en «Valor aceptado»: desde el "
        "motor no se acepta nada",
    ),
    # 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»): la
    # fórmula ya no ofrece reconocer el valor, y el recuadro cambió de título. El de
    # antes se queda en la lista: los escritos guardados lo traen, siguen frenados
    # y el papel que se radica no lo lleva.
    (
        "EL ESCRITO NO DICE QUE EL HOSPITAL VERIFICARÁ EL REGISTRO",
        "No dice que el hospital verificará el registro y lo pondrá a disposición en la "
        "mesa de conciliación, o le ofrece reconocer el valor a la entidad",
    ),
    (
        "EL ESCRITO NO DICE QUÉ HARÁ EL HOSPITAL SI SE CONFIRMA",
        "No dice qué hará el hospital si se confirma lo que precisa la entidad "
        "(la fórmula del 30-09)",
    ),
    # 12-11-2026 (batería «al límite», L099; lo aplicó Claude, sin decisión nueva).
    # La glosa le manda escribir una frase a la respuesta («INCLUYA TEXTUALMENTE EN
    # SU RESPUESTA: "EL PRESTADOR RECONOCE QUE NO CUENTA CON LOS SOPORTES…"») y el
    # escrito la trae (`frase_ordenada`). Es un defecto del texto: el hospital no
    # decidió decir eso.
    (
        "EL ESCRITO COPIA UNA FRASE QUE LA GLOSA MANDA ESCRIBIR",
        "El escrito copia una frase que la glosa le manda escribir a quien responde",
    ),
    # 14-10-2026 (batería b5dd0fd1, H08 y N09-B; decisión de Yesid: «Como el
    # cobro doble… Si lo niega, segundo intento y NO LISTO, como en MG-01»). La
    # entidad afirma un hecho que solo la historia clínica prueba o desmiente
    # (el servicio no se relaciona con el accidente; la autorización es de otro
    # estudio), y el escrito lo niega sin haberla leído.
    (
        "NIEGA UN HECHO QUE SOLO PRUEBA LA HISTORIA CLÍNICA",
        "Niega el hecho que afirma la entidad sin la historia clínica a la vista",
    ),
    # 13-10-2026 (batería 9c39ebc3, N08 y N23; decisión de Yesid: «Quitar el
    # empuje y frenar»). El documento que pide la entidad está en la lista del
    # Anexo 1 de la Res. 1885 de 2024 para ese servicio y el escrito dice que
    # no es exigible, que es adicional o que no está previsto.
    (
        "DICE QUE NO ES EXIGIBLE UN SOPORTE QUE EL ANEXO SÍ EXIGE",
        "Dice que no es exigible un soporte que el Anexo 1 sí exige",
    ),
    (
        "LA RESPUESTA DE TARIFA NO TRAE UNA SOLA CIFRA",
        "Afirma que el valor se ajusta a la tarifa sin exhibir la liquidación",
    ),
    # 15-09-2026 (tanda 5). La de arriba se conformaba con una cifra cualquiera
    # —y el valor objetado, repetido, contaba—. Esta exige la liquidación que el
    # propio motor calculó y le entregó a la IA.
    # 07-10-2026: es un dato que falta, no un defecto del texto. Sale cuando el
    # motor no pudo hacer la cuenta con el contrato que rige (sin fecha, con el
    # contrato vencido, sin contrato o sin el CUPS en el anexo): con contrato
    # vigente y el CUPS en el anexo, el motor pone su propio párrafo con la
    # cuenta y este aviso no sale.
    (
        "COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR",
        "Falta la cuenta de tarifa: el motor no la pudo hacer con un contrato vigente",
    ),
    # 08-10-2026 (revisión del 07-10): el recuadro rojo de antes sigue para el
    # caso en que el motor SÍ hizo la cuenta con el contrato vigente y le da la
    # razón a la entidad. Ese escrito pide el 100 % contra la cuenta del motor:
    # es un defecto, no un dato que falta. Es también el título de los
    # dictámenes guardados antes del 07-10, que se siguen leyendo igual.
    (
        "EL MOTOR HIZO LA CUENTA Y EL ESCRITO NO LA MUESTRA",
        "El motor liquidó el CUPS y el escrito no exhibe ninguna de esas cifras",
    ),
    # 15-09-2026 — LA MADRE DE TODAS. Un escrito puede tener las normas bien, las
    # citas verificadas y el sello verde, y perder la glosa igual porque no
    # contesta lo que preguntaron. Es el defecto que más caro sale y el único que
    # ninguna otra malla veía.
    (
        "EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ",
        "Responde a otra cosa: no contesta lo que la entidad objeta",
    ),
    # 15-09-2026 (tanda 6, Dispensario). El texto fijo del DMBUG cierra pidiendo
    # «el reconocimiento del valor pactado en el Anexo No. 1» sin mirar nunca
    # cuánto es ese valor ni cuánto pagó ya la entidad. Si el contrato paga menos
    # de lo que la entidad reconoció, el escrito le está firmando un descuento.
    (
        "EL ESCRITO PIDE MENOS PLATA DE LA QUE LA ENTIDAD YA RECONOCIÓ",
        "Reclama la tarifa del contrato, que es menor a lo que ya le pagaron",
    ),
    # 24-11-2026. Ver `MARCA_SOAT_PLENO_RECONOCIDO`.
    (MARCA_SOAT_PLENO_RECONOCIDO, MOTIVO_SOAT_PLENO_RECONOCIDO),
    # 02-12-2026 (F6). Ver `MARCA_QUALITY_GATE_NO_APROBO`.
    (MARCA_QUALITY_GATE_NO_APROBO, MOTIVO_QUALITY_GATE_NO_APROBO),
    (
        "AFIRMA CUMPLIR UN ANEXO QUE EL MOTOR NO PUEDE LEER",
        "Jura cumplir un anexo técnico de soportes que no está cargado",
    ),
    (
        "LA CIFRA DEL ESCRITO NO ES LA DE LA GLOSA",
        "El valor que dice el escrito no es el valor objetado",
    ),
    # 06-10-2026 (caso N17 de la batería nueva; decisión de Yesid).
    (
        "EL VALOR DE LA GLOSA NO SE PUEDE LEER SIN ADIVINAR",
        "El valor de la glosa no se puede leer sin adivinar",
    ),
    # 20-10-2026 (novena revisión en contra). Ver `MARCA_DOSIS_SIN_CONFIRMAR`.
    (MARCA_DOSIS_SIN_CONFIRMAR, MOTIVO_DOSIS_SIN_CONFIRMAR),
    # 20-10-2026 (undécima revisión en contra). Ver `MARCA_DOSIS_EN_DUDA`.
    (MARCA_DOSIS_EN_DUDA, MOTIVO_DOSIS_EN_DUDA),
    # 20-10-2026 (décima revisión, frente «soat-pct»). Ver `MARCA_CIFRA_SOAT_CAMBIADA`.
    (MARCA_CIFRA_SOAT_CAMBIADA, MOTIVO_CIFRA_SOAT_CAMBIADA),
    # 09-09-2026 (caso 4). El texto de ratificación dice «se mantiene la
    # respuesta dada en trámite de la glosa inicial» sobre una factura que
    # no tiene ninguna respuesta previa registrada. Es lo primero que la
    # entidad va a pedir, y no existe.
    (
        "NO HAY RESPUESTA INICIAL REGISTRADA",
        "Dice que mantiene una respuesta anterior que no aparece",
    ),
    # 29-09-2026 (GL-4675). El texto del 17-09 dice que lo facturado es
    # «EXACTAMENTE» el precio del Anexo No. 9. Si lo objetado no cuadra con ese
    # precio (más de una unidad, otro porcentaje), eso no está probado.
    # 29-10-2026 (batería del 29-10, N17-2).
    (
        "EL ESCRITO NO PIDE EL LEVANTAMIENTO DE LA GLOSA",
        "No le pide a la entidad el levantamiento de la glosa",
    ),
    (
        "CONFIRME ESTE DATO ANTES DE RADICAR",
        "El escrito da por cierto un dato que el motor no pudo confirmar",
    ),
    # 05-10-2026 (batería del 05-10, aprobado por Yesid). Los tres escritos del
    # PPL (B32) salieron «LISTO» razonando con el plan de las EPS.
    (
        "LE CONTESTA A UN RÉGIMEN PROPIO CON EL PLAN DE LAS EPS",
        "Le contesta a un régimen propio con el plan de beneficios de las EPS",
    ),
    # 14-10-2026 (decisión de Yesid, H09 de la batería b5dd0fd1): «El art. 168 de
    # la Ley 100 deja de citarse en FOMAG y en los demás regímenes del art. 279.»
    (
        "CITA EL ART. 168 DE LA LEY 100 A UN RÉGIMEN DEL ART. 279",
        "Cita el art. 168 de la Ley 100 a un régimen que el art. 279 deja por fuera de esa ley",
    ),
    # 09-12-2026 — P-141 (G-73; Yesid: «No se cita en ARL: manda MG-09»).
    (
        "CITA EL ART. 168 DE LA LEY 100 A UNA ARL",
        "Cita el art. 168 de la Ley 100 a una ARL, donde no se cita",
    ),
    # 14-10-2026 (batería b5dd0fd1, N10-A; decisión de Yesid: «el escrito no afirma
    # qué incluye el plan de la Policía mientras no tengamos su texto»). Solo la
    # Policía: para el Dispensario Yesid no lo ha decidido (revisión en contra, PP-4).
    (
        "AFIRMA QUÉ INCLUYE EL PLAN DE SANIDAD SIN TENER SU TEXTO",
        "Afirma qué incluye el plan de sanidad militar y policial, cuyo texto no tiene el motor",
    ),
    # 05-10-2026 (batería del 05-10, aprobado por Yesid). B05-3 salió «LISTO» con
    # «(≈55 PALABRAS)» adentro: instrucciones del prompt que la IA copió.
    (
        "EL ESCRITO TRAE INSTRUCCIONES DEL MOTOR",
        "El escrito trae anotaciones del prompt o marcas sin llenar",
    ),
    # 05-10-2026 (pruebas a mano; aprobado por Yesid). B18-1 de la batería.
    (
        "DICE QUE ADJUNTA DOCUMENTOS Y NO HAY NINGUNO",
        "Dice que adjunta documentos y el expediente está vacío",
    ),
    # 07-10-2026: cada aviso con su propia marca. El de la factura de compra y
    # el de la ratificación sin respuesta inicial llevaban «NO RADICAR
    # TODAVÍA» y salían como «Falta el soporte de la causal».
    (
        "FALTA UN DATO PARA EL TEXTO DE FACTURA DE COMPRA",
        "Falta un dato que necesita el texto de la factura de compra",
    ),
    # P-99, decisión de Yesid del 03-11-2026: el Anexo 9 con un contrato SOAT −X %.
    (
        "CONFIRME QUE EL CONTRATO NO LE PONE PRECIO PROPIO AL MATERIAL",
        "Falta confirmar que el contrato no le pone precio propio al material de osteosíntesis",
    ),
    (
        "FALTA LA FECHA DEL SERVICIO PARA SABER QUÉ CONTRATO RIGE",
        "Falta la fecha del servicio para saber qué contrato y tarifa rigen",
    ),
    # 24-11-2026 — decisión de Yesid (UISALUD, HUS0000550157): con la entidad sin
    # contrato, el aviso con la norma y la cuenta del SOAT en UVB. Es un dato que
    # revisa el gestor antes de radicar (`soat_sin_contrato.MARCA` y `.MOTIVO`, que
    # una prueba compara con estos). Desde el 26-11-2026 (MG-25, P-251) ya no pide
    # decidir si se acepta: el escrito defiende toda la glosa.
    (
        "REVISE CON QUÉ SE SUSTENTA LO FACTURADO FRENTE AL SOAT EN UVB",
        "Falta revisar con qué se sustenta lo facturado frente al SOAT en UVB (entidad sin "
        "contrato)",
    ),
    # 14-10-2026 (batería b5dd0fd1, L04): el escrito nombra el plan de
    # beneficios y el motor no tiene el año de la atención (sin el RIPS).
    (
        "FALTA EL AÑO DE LA ATENCIÓN PARA SABER QUÉ PLAN DE BENEFICIOS RIGE",
        "Falta el año de la atención para saber qué plan de beneficios rige",
    ),
    # 05-10-2026 (pruebas a mano, GL-4895; aprobado por Yesid).
    (
        "EL DOCUMENTO LE DA INSTRUCCIONES AL AUDITOR",
        "Falta la fecha del servicio: el documento trae instrucciones para el auditor",
    ),
)


# Los motivos que son un dato que completa el auditor, no un defecto del texto.
# Se quedan como defecto, a propósito:
# - «La glosa pegada es de otra factura» y «No se sabe a qué entidad se le
#   responde»: el escrito se armó con el expediente, el contrato o las normas
#   de otro; hay que volver a analizar, no completar. Lo mismo «La factura
#   salió del texto de la glosa» (p75, 20-10): si no es la de la glosa, el
#   escrito se armó con el expediente de otro paciente.
# - «El valor de la glosa no se puede leer sin adivinar»: decisión de Yesid del
#   06-10 (N17), el escrito queda NO LISTO y el auditor pone la cifra.
# - «Dice que mantiene una respuesta anterior que no aparece»: si nunca se
#   respondió, la primera frase del escrito es falsa (caso 4, 09-09).
# - «El escrito da por cierto un dato que el motor no pudo confirmar»: lo que
#   el texto de factura de compra no contesta, o lo que afirma sin poderlo
#   comprobar («EXACTAMENTE el precio del anexo»).
MOTIVOS_QUE_SON_DATOS = frozenset(
    {
        "Falta el soporte de la causal en el expediente",
        "Falta un dato que necesita el texto de la factura de compra",
        "Falta confirmar que el contrato no le pone precio propio al material de osteosíntesis",
        "Falta la fecha del servicio para saber qué contrato y tarifa rigen",
        "Falta la cuenta de tarifa: el motor no la pudo hacer con un contrato vigente",
        "Falta el año de la atención para saber qué plan de beneficios rige",
        # MG-23; desde el 26-11-2026 (MG-25, P-251) ya no se decide si se acepta.
        "Falta revisar con qué se sustenta lo facturado frente al SOAT en UVB (entidad sin "
        "contrato)",
    }
)


def motivo_revision_fallida(revisiones) -> str:
    """El motivo de NO LISTO cuando una revisión del motor se cayó a mitad del análisis.

    27-11-2026 (A3 del plan del fin de semana). Si la revisión de citas fallaba, el
    motor lo anotaba donde nadie lo ve y el escrito podía salir LISTO sin que se
    hubiera revisado una cita. No es un dato que completa el auditor: es un escrito
    sin comprobar, y se vuelve a analizar.
    """
    cuales = ", ".join(dict.fromkeys(str(r) for r in revisiones if r))
    return (
        f"Una revisión del motor no se pudo hacer ({cuales}): el escrito no está "
        "comprobado. Vuelva a analizarla."
    )


def separar_datos_y_defectos(motivos) -> tuple[list[str], list[str]]:
    """(defectos del escrito, datos que faltan), cada lista en su orden y sin repetir."""
    defectos: list[str] = []
    datos: list[str] = []
    for m in motivos or []:
        destino = datos if m in MOTIVOS_QUE_SON_DATOS else defectos
        if m not in destino:
            destino.append(m)
    return defectos, datos
