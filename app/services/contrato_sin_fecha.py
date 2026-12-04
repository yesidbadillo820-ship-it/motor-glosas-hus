"""Sin la fecha del servicio, el escrito no afirma la vigencia ni la tarifa del contrato.

14-10-2026 — decisión de Yesid del 14-10 (batería b5dd0fd1, hallazgos H07 y H17).

La pregunta fue: «Sin la fecha del servicio, hoy el recuadro del papel puede decir
"contrato con vigencia terminada" y "se liquida a SOAT pleno", y el escrito puede
afirmar la tarifa del contrato. ¿Qué hacemos?». Yesid respondió: «No determinado,
y NO LISTO — El recuadro dice "no determinado (falta la fecha del servicio)", sin
liquidación. Si el escrito afirma la vigencia o la tarifa del contrato, segundo
intento y NO LISTO.»

Aquí vive la segunda mitad: el detector. No reescribe nada (no es una red): dice
qué frases del escrito afirman que un contrato está vigente, que rige, que rigió o
que cubre la atención, que se facturó conforme a él, o cuál es la tarifa o el
valor del contrato. Con eso `glosa_service.analizar` pide el segundo intento a la
IA y, si insiste, deja el escrito NO LISTO, como con el cobro doble (MG-01).

«Sin la fecha del servicio» es lo que el motor ya trata así: la ficha del contrato
que arma `glosa_ia_prompts.get_contrato` cuando el formulario no trae fecha y el
contrato de hoy ya terminó (`es_ficha_sin_fecha`) y, desde el 28-10-2026, la que
marca `con_la_fecha_que_falta` cuando no hay ninguna fecha del servicio en una
glosa de contrato o de tarifa, aunque el contrato de hoy siga vigente. La fecha
de radicación o de recepción no es la del servicio (P-45, Yesid, 28-10-2026): con
solo esa, la ficha también va marcada.

Sí cuenta, aunque la oración traiga un NO: lo que la negación no toca. «EL VALOR
FACTURADO NO SUPERA LA TARIFA PACTADA DE SOAT -15 %», «LA ENTIDAD NO APLICÓ EL
CONTRATO VIGENTE», «NO SE DISCUTE QUE EL CONTRATO X ESTÁ VIGENTE», «LA ENTIDAD NO
PUEDE DESCONOCER QUE EL CONTRATO X ESTÁ VIGENTE», «SIN EMBARGO EL CONTRATO X SE
ENCUENTRA VIGENTE»: el NO cae sobre otra cosa y el contrato o su tarifa quedan
afirmados (R3 de la revisión en contra del 14-10). También el verbo conjugado:
«EL HOSPITAL FACTURÓ CONFORME AL CONTRATO X», «EL CONTRATO X CUBRE LA ATENCIÓN».

No cuenta, a propósito (lo escribió Claude el 14-10 al aplicar la decisión; R4 de
la revisión en contra):
- nombrar el contrato sin afirmar su vigencia ni su tarifa («ENTRE LAS PARTES
  EXISTE EL CONTRATO X»), ni decir que terminó o venció;
- lo negado, cuando la negación cae sobre el contrato o la tarifa misma («NO SE
  ENCUENTRA VIGENTE», «EN AUSENCIA DE TARIFA PACTADA», «NO EXISTE CONTRATO
  VIGENTE», «SIN TARIFA PACTADA»), y lo que no se puede saber («NO ES POSIBLE
  ESTABLECER…», «QUE ESTÉ VIGENTE»);
- lo condicionado («SI EL SERVICIO SE PRESTÓ EN VIGENCIA DEL CONTRATO…»);
- lo que se le atribuye a la entidad («LA AFIRMACIÓN DE LA AUDITORÍA DE QUE…»,
  «COMPENSAR AFIRMA QUE…», «LA ENTIDAD GLOSA EL SERVICIO POR…», «LA OBJECIÓN SE
  FUNDA EN…», el nombre de la causal después de «POR CONCEPTO DE»), lo que se le
  exige («LA ENTIDAD DEBE PRECISAR…», «CORRESPONDE A LA ENTIDAD DEMOSTRAR…»,
  «QUIEN ALEGA… DEBE PROBARLA») y lo que va entre comillas, que es cita;
- lo que dice una norma o se dice de todos los contratos («LA RESOLUCIÓN 2284 DE
  2023 EXIGE QUE…», «LOS CONTRATOS DEBEN EJECUTARSE…», «LAS GLOSAS DEBEN
  FORMULARSE DURANTE LA VIGENCIA DEL CONTRATO»);
- lo genérico, sin artículo ni número («SEGÚN CONTRATO»).
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# 04-12-2026 (P-309) — LO QUE NO SE AFIRMA, CON LAS MISMAS PALABRAS LAS DOS VECES.
# La medición del 01-12-2026 (239 análisis grabados en el PC) mostró que en 154 de
# los 203 que pidieron un segundo intento el motivo fue este freno: faltaba la fecha
# del servicio y el primer escrito afirmó la vigencia o la tarifa del contrato. El
# primer pedido no se lo decía a la IA cuando el contrato de hoy sigue vigente
# (`con_la_fecha_que_falta`), y las instrucciones fijas le dictan esa frase. Ahora
# el primer pedido (`glosa_ia_prompts.build_user_prompt`) y el segundo intento
# (`glosa_service.analizar`) dicen lo mismo, y lo dicen de aquí.
NO_AFIRMES_EL_CONTRATO = (
    "No digas que un contrato está vigente, que rige o rigió la atención, ni que la cubre "
    "o la ampara, ni cuál es su tarifa o su valor pactado."
)
DEFIENDE_CON_HECHOS_Y_NORMAS = "Defiende la glosa con los hechos y las normas."

# El contrato y sus nombres. «CONTRACTUAL» va aparte (abajo): no es el contrato.
# 11-11-2026 (batería masiva, tanda 3, M224): con el FOMAG lo pactado está en el
# «Acta de Negociación Tarifaria No. 012» (así la nombra la ficha del motor), y «EL
# ACTA DE NEGOCIACIÓN TARIFARIA NO. 012 ESTABLECE UN DESCUENTO DEL 20%» salió LISTO.
_CONTRATO = (
    r"(?:CONTRATOS?|ACUERDOS?\s+DE\s+VOLUNTADES|CONVENIOS?"
    r"|V[ÍI]NCULOS?\s+CONTRACTUAL(?:ES)?|OTROS[ÍI](?:ES)?"
    r"|ACTAS?\s+DE\s+NEGOCIACI[ÓO]N(?:\s+TARIFARIA)?)"
)
# Lo que no puede quedar entre el contrato y lo que se afirma de él: otra cosa que
# puede estar «vigente» (la UVB, la norma, la resolución, el salario mínimo), una
# negación o un vencimiento. Así «EL CONTRATO X Y LA TARIFA SOAT UVB VIGENTE» no
# cuenta: lo vigente es la UVB.
_NO_PUENTE = (
    r"(?:TARIF\w*|UVB|SOAT|NORMA\w*|LEY(?:ES)?|RESOLUCI\w*|DECRETO\w*|MANUAL\w*"
    r"|SALARIO\w*|CIRCULAR\w*|ART[ÍI]CULO\w*|CUPS|PLAN\w*|NO|NI|SIN|YA|VENC\w*"
    r"|TERMIN\w*|EXPIR\w*|FINALIZ\w*|PERO|AUNQUE|SI|MARCO|LEGAL\w*|REGLAMENT\w*|GU[ÍI]AS?"
    r"|LEGISLACI\w*|REGULACI\w*|DISPOSICI\w*|CERTIFICA\w*|REGISTRO\w*"
    r"|Y\s+(?:EN\s+|A\s+|CON\s+|DE\s+)?(?:EL|LA|LOS|LAS|SU|SUS|LO|AL|DEL))"
)
_HUECO = rf"(?:(?!\b{_NO_PUENTE}\b)[^.;:]){{0,70}}?"
# Entre la tarifa y «establecida en el contrato» sí pueden ir la UVB y el SOAT
# («LA TARIFA SOAT UVB VIGENTE -5 % ESTABLECIDA EN EL CONTRATO»).
_HUECO_TARIFA = r"(?:(?!\b(?:NO|NI|SIN|YA)\b)[^.;:]){0,60}?"
_PARTICIPIO = r"(?:PACTAD|CONVENID|CONTRATAD|ACORDAD)[OA]S?"
# «EL CONTRATO», «LOS CONTRATOS», «LO ESTABLECIDO EN EL CONTRATO»: con artículo.
# Sin él («SEGÚN CONTRATO») es genérico y no cuenta.
_ART = (
    r"(?:EL|LOS|LO\s+(?:ESTABLECIDO|PACTADO|PREVISTO|DISPUESTO|CONVENIDO|ACORDADO)"
    r"\s+EN\s+(?:EL|LOS))"
)
# «CONFORME AL CONTRATO», «SEGÚN EL CONTRATO», «DE ACUERDO CON EL CONTRATO», «EN
# VIRTUD DEL CONTRATO»… 14-10-2026 (R3): «CONFORME AL» no entraba (pedía «CONFORME
# A EL»), y «FACTURADO CONFORME AL CONTRATO X» pasaba. «AL EL» es lo que deja la red
# de contratos ajenos («CONFORME AL CONTRATO 440-…» → «CONFORME AL EL CONTRATO…»).
_SEGUN_EL = (
    r"(?:(?:CONFORME|ACORDE|DE\s+ACUERDO|CON\s+SUJECI[ÓO]N|CON\s+ARREGLO|ATENDIENDO)"
    rf"\s+(?:AL(?:\s+EL)?|A\s+{_ART})"
    r"|(?:EN\s+VIRTUD|EN\s+LOS\s+T[ÉE]RMINOS|EN\s+CUMPLIMIENTO|EN\s+EJECUCI[ÓO]N"
    rf"|AL\s+AMPARO)\s+(?:DEL|DE\s+{_ART})"
    r"|(?:POR|EN|BAJO|SEG[ÚU]N|CON\s+BASE\s+EN|DE\s+CONFORMIDAD\s+CON|DE\s+ACUERDO\s+CON"
    rf"|ACORDE\s+CON)\s+{_ART})"
)
# 11-11-2026: «LA TARIFA … CONFORME AL CONTRATO X». Más estrecho que `_SEGUN_EL`:
# sin «POR», «EN» ni «BAJO», que con la tarifa delante dicen otras cosas («LA
# TARIFA QUE LA ENTIDAD BUSCA EN EL CONTRATO»).
_SEGUN_EL_CONTRATO_ESTRECHO = (
    r"(?:CONFORME\s+AL|SEG[ÚU]N\s+EL|DE\s+ACUERDO\s+(?:CON\s+EL|AL)|DE\s+CONFORMIDAD\s+CON\s+EL"
    r"|EN\s+VIRTUD\s+DEL|CON\s+BASE\s+EN\s+EL|ACORDE\s+(?:CON\s+EL|AL))"
)
# Lo que se cobró o se prestó «conforme al contrato», en participio o conjugado
# («FACTURADO», «FACTURÓ», «SE FACTURÓ», «LIQUIDAMOS»…), y lo que el contrato rige,
# ampara o cubre. 14-10-2026 (R3): antes solo el participio.
_VERBO_DE_COBRO = (
    r"(?:(?:FACTUR|LIQUID|COBR|TARIF)(?:[ÓO]|A|AN|ARON|AMOS|AD[OA]S?|ARSE|[ÓO]SE)"
    r"|PREST(?:[ÓO]|ARON|AD[OA]S?)"
    r"|SE\s+RIGE[N]?|SE\s+RIGI[ÓO]|SE\s+RIGIERON|REGID[OA]S?|AMPARAD[OA]S?|CUBIERT[OA]S?)"
)

_AFIRMA = re.compile(
    "|".join(
        (
            # «EL CONTRATO 068-5-200004-26 VIGENTE EN LA FECHA DE PRESTACIÓN»,
            # «EL CONTRATO X SE ENCUENTRA VIGENTE», «…EN EJECUCIÓN».
            rf"\b{_CONTRATO}\b{_HUECO}\b(?:VIGENTES?|EN\s+EJECUCI[ÓO]N)\b",
            # «CONFORME A LOS TÉRMINOS CONTRACTUALES VIGENTES».
            r"\bCONTRACTUAL(?:ES)?\s+VIGENTES?\b",
            # «SE ENCUENTRA VIGENTE EL CONTRATO X».
            rf"\bVIGENTES?\s+(?:EL\s+|LOS\s+|UN\s+)?{_CONTRATO}\b",
            # «EN VIGENCIA DEL CONTRATO X», «DENTRO DE LA VIGENCIA DEL CONTRATO».
            rf"\b(?:EN|DENTRO\s+DE|DURANTE|BAJO)\s+(?:LA\s+)?VIGENCIA\s+DE(?:L|\s+LOS?)\s+"
            rf"{_CONTRATO}\b",
            # «EL CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES» (N15-2), «…QUE RIGE»,
            # «EL CUAL REGULÓ LA RELACIÓN».
            rf"\b{_CONTRATO}\b{_HUECO}\b(?:RIGE|RIGEN|RIGI[ÓO]|RIGIERON|REG[ÍI]AN?"
            r"|REGUL[AÓO]\s+LA\s+RELACI[ÓO]N)\b",
            # 14-10-2026 (R3): «EL CONTRATO X CUBRE LA ATENCIÓN», «EL CONTRATO X LO
            # AMPARA».
            rf"\b{_CONTRATO}\b{_HUECO}\b(?:CUBRE|CUBREN|CUBR[ÍI]A|CUBRI[ÓO]|AMPARA|AMPARAN"
            r"|AMPARABA|AMPAR[ÓO])\b",
            # «REGIDO POR EL CONTRATO X», «CUBIERTO SEGÚN EL CONTRATO X», «FACTURADO
            # CONFORME AL CONTRATO», «EL HOSPITAL FACTURÓ CONFORME AL CONTRATO X»,
            # «SE FACTURÓ DE ACUERDO CON EL CONTRATO X», «SE RIGEN POR EL…».
            rf"\b{_VERBO_DE_COBRO}\s+{_SEGUN_EL}\s+{_CONTRATO}\b",
            # «AL AMPARO DEL CONTRATO», «EN EJECUCIÓN DEL CONTRATO», «BAJO EL CONTRATO».
            rf"\b(?:AL\s+AMPARO|EN\s+EJECUCI[ÓO]N)\s+DE(?:L|\s+LOS)\s+{_CONTRATO}\b",
            rf"\bBAJO\s+(?:EL|LOS)\s+{_CONTRATO}\b",
            # «LA TARIFA PACTADA», «TARIFA SOAT PACTADA», «TARIFA CONTRACTUAL».
            rf"\bTARIFAS?\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){{0,2}}?(?:{_PARTICIPIO}|CONTRACTUAL(?:ES)?)\b",
            # «EL VALOR PACTADO», «EL VALOR TARIFADO POR EL CONTRATO…» (N15-2).
            rf"\bVALOR(?:ES)?\s+{_PARTICIPIO}\b",
            rf"\bVALOR(?:ES)?\s+TARIFAD[OA]S?\s+(?:POR|EN|SEG[ÚU]N)\s+(?:EL\s+|LOS\s+)?"
            rf"{_CONTRATO}\b",
            # «LA TARIFA … ESTABLECIDA EN EL CONTRATO», «…VIGENTE EN EL CONTRATO».
            rf"\b(?:TARIFA|VALOR|PORCENTAJE|DESCUENTO|FACTOR)(?:E?S)?\b{_HUECO_TARIFA}"
            r"\b(?:(?:ESTABLECID|PREVIST|FIJAD|SE[ÑN]ALAD|DEFINID|ESTIPULAD|DETERMINAD"
            rf"|PACTAD|ACORDAD|CONVENID)[OA]S?|VIGENTES?)\s+(?:EN|POR)\s+"
            rf"(?:EL\s+|LOS\s+|SU\s+)?(?:{_CONTRATO}|ANEXO)\b",
            # «LA TARIFA DEL CONTRATO».
            rf"\b(?:TARIFA|VALOR)(?:E?S)?\s+DE(?:L|\s+LOS)\s+{_CONTRATO}\b",
            # «EL CONTRATO X DISPONE QUE LA TARIFA…», «…QUE FIJA LA TARIFA APLICABLE».
            # 13-11-2026 (batería «al límite», séptima corrida, L011): «EL CONTRATO
            # ESTABLECE LA APLICACIÓN DE LA TARIFA INSTITUCIONAL PARA EL CUPS 883210».
            rf"\b{_CONTRATO}\b{_HUECO}\b(?:ESTABLECE|DISPONE|FIJA|PACTA|PREV[ÉE]|ESTIPULA"
            r"|SE[ÑN]ALA|DETERMINA)\s+(?:QUE\s+)?(?:LA\s+APLICACI[ÓO]N\s+DE\s+)?"
            r"(?:LA\s+|LAS\s+)?TARIFA",
            # «CONFORME A LO PACTADO».
            r"\b(?:CONFORME\s+A|DE\s+ACUERDO\s+CON|SEG[ÚU]N|CON\s+BASE\s+EN|ATENDIENDO\s+A)"
            r"\s+LO\s+(?:PACTAD|CONVENID|CONTRATAD|ACORDAD)O\b",
            # 11-11-2026 (batería masiva, tanda 2). Hasta ese día el párrafo de
            # tarifa del motor disparaba este freno en toda glosa de tarifa sin la
            # fecha del servicio (`glosa_service._parrafo_tarifario_determinista`),
            # y tapaba dos formas con que la IA afirma la tarifa del contrato:
            # - M162: «APLICADA LA TARIFA INSTITUCIONAL CONFORME AL CONTRATO X»;
            rf"\bTARIFAS?\b{_HUECO_TARIFA}\b{_SEGUN_EL_CONTRATO_ESTRECHO}\s+{_CONTRATO}\b",
            # - M122: «EL CONTRATO ESTABLECE UN DESCUENTO DE -15 %».
            rf"\b{_CONTRATO}\b{_HUECO}\b(?:ESTABLECE|DISPONE|FIJA|PACTA|PREV[ÉE]|ESTIPULA"
            r"|SE[ÑN]ALA|DETERMINA|CONTEMPLA)\s+(?:QUE\s+)?(?:(?:UN|UNA|EL|LA|LOS)\s+)?"
            r"(?:DESCUENTO|PORCENTAJE)S?\b",
        )
    ),
    re.IGNORECASE,
)

# Dónde termina una oración: el punto (no el de «ART. 871» o «NO. 03»), el punto y
# coma, los dos puntos, el signo de cierre.
_FIN_DE_ORACION = re.compile(r"[.;:!?…](?:\s+(?=[^\d\s])|\s*$)")
# 14-10-2026 (R4): los dos puntos que siguen al código de la causal no cierran la
# oración: «POR CONCEPTO DE APOYO DIAGNÓSTICO: DIFERENCIAS CON VALORES PACTADOS…»
# es el nombre de la causal del catálogo (`catalogo_glosas`), y al partir ahí se
# perdía la excepción de «POR CONCEPTO DE».
_NOMBRE_DE_LA_CAUSAL_ABIERTO = re.compile(r"\bPOR\s+CONCEPTO\s+DE\b[^,.;]*$", re.IGNORECASE)
# Lo que va entre comillas es cita (de la entidad, de una norma), no lo que afirma
# el hospital: se tapa antes de buscar. Las citas inventadas son de otro freno
# (MG-08).
_ENTRE_COMILLAS = re.compile(r"«[^«»]*»|“[^“”]*”|\"[^\"]*\"")
# Lo condicionado no afirma: «SI EL SERVICIO SE PRESTÓ ANTES DEL 03-04-2026, LA
# TARIFA PACTADA ES…». El conector, en cualquier parte de la oración; el verbo en
# condicional («REGIRÍA», «SERÍA»), en la frase misma o justo detrás.
_CONDICIONAL = re.compile(
    r"\b(?:SI(?!\s+BIEN\b)|EN\s+CASO\s+DE|DE\s+HABER\w*|DE\s+ESTAR|DE\s+SER\s+AS[ÍI]"
    r"|SIEMPRE\s+(?:Y\s+CUANDO|QUE)|EN\s+EL\s+EVENTO|DE\s+CONFIRMARSE|DE\s+ACREDITARSE"
    r"|SUPONIENDO|EN\s+LA\s+MEDIDA\s+EN\s+QUE|UNA\s+VEZ\s+SE\s+(?:CONOZCA|ACREDITE"
    r"|ESTABLEZCA|PRECISE|DETERMINE))\b",
    re.IGNORECASE,
)
_VERBO_CONDICIONAL = re.compile(
    r"\b(?:REGIR|SER|ESTAR|APLICAR|CORRESPONDER|HABR|PODR|DEBER|TENDR)[ÍI]AN?\b",
    re.IGNORECASE,
)
# Lo que no se puede saber tampoco se afirma: «SIN LA FECHA NO ES POSIBLE ESTABLECER
# QUE EL CONTRATO…», «NO SE SABE QUÉ CONTRATO…». «NO PUEDE DESCONOCER QUE EL
# CONTRATO ESTÁ VIGENTE» sí afirma: hace falta el verbo de saber.
_INDETERMINADO = re.compile(
    r"\bNO\s+(?:ES\s+POSIBLE|SE\s+PUEDE|PUEDE|ES\s+DABLE|SE\s+HA\s+PODIDO)\s+"
    r"(?:AFIRMAR|ESTABLECER|DETERMINAR|SABER|PRECISAR|CONOCER|ASEGURAR|DEFINIR"
    r"|VERIFICAR|CONFIRMAR|ACREDITAR|SOSTENER)\w*"
    r"|\bNO\s+SE\s+(?:SABE|CONOCE)\b|\bNO\s+CONSTA\b"
    r"|\bSIN\s+(?:LA|CONOCER\s+LA|QUE\s+SE\s+CONOZCA\s+LA)\s+FECHA\b|\bIMPOSIBLE\b"
    r"|\bINDETERMINAD\w*",
    re.IGNORECASE,
)
# El subjuntivo no afirma: «QUE EL CONTRATO ESTÉ VIGENTE», «PRUEBA QUE DEMUESTRE LA
# EXISTENCIA DE UNA TARIFA PACTADA DISTINTA», «UN CONTRATO QUE CONTEMPLE UNA TARIFA
# CONVENIDA DISTINTA» (la premisa del texto fijo sin contrato), «CUANDO LO FACTURADO
# EXCEDA LA TARIFA PACTADA». En la frase misma o justo antes, en el mismo tramo.
_SUBJUNTIVO = re.compile(
    r"\b(?:EST[ÉE]N?|ESTUVIER[AE]N?|ESTUVIESEN?|ENCUENTREN?|RIJAN?|RIGIER[AE]N?"
    r"|RIGIESEN?|HAYAN?|HUBIER[AE]N?|SEAN?|FUER[AE]N?|CONTEMPLEN?|PREVEAN?|ESTABLEZCAN?"
    r"|FIJEN?|DEMUESTREN?|ACREDITEN?|PRUEBEN?|JUSTIFIQUEN?|SUSTENTEN?|RESPALDEN?"
    r"|SOPORTEN?|INDIQUEN?|DETERMINEN?|PERMITAN?|CONSTEN?|EXCEDAN?|SUPEREN?|DIFIERAN?)\b",
    re.IGNORECASE,
)
# La negación dentro de la frase misma («TARIFA NO PACTADA»). «NO DETERMINADA»
# califica la tarifa («FACTURADO CONFORME A LA TARIFA NO DETERMINADA Y REGIDO POR EL
# CONTRATO CSS009-2024», b938:N15-1, sí afirma el contrato).
_NEGACION = re.compile(
    r"\b(?:NO(?!\s+(?:OBSTANTE|ACEPTA\w*|DETERMINAD\w*)\b)|NI|SIN|NUNCA|TAMPOCO|INEXISTENCIA"
    r"|AUSENCIA"
    r"|CAREC\w*|CARENTE|FALTA)\b",
    re.IGNORECASE,
)
# 14-10-2026 (R3 de la revisión en contra). La negación cuenta solo cuando cae
# sobre el contrato o la tarifa misma, justo delante: «SIN TARIFA PACTADA», «EN
# AUSENCIA DE TARIFA PACTADA», «NO EXISTE (UN) CONTRATO VIGENTE», «NO HAY TARIFA
# PACTADA», «NO SE ENCUENTRA VIGENTE EL CONTRATO», «LA ENTIDAD NO HA ACREDITADO LA
# TARIFA PACTADA» (lo que no consta). Antes bastaba cualquier NO, NI, SIN o FALTA a
# 60 caracteres, y pasaban «EL VALOR FACTURADO NO SUPERA LA TARIFA PACTADA», «LA
# ENTIDAD NO APLICÓ EL CONTRATO VIGENTE» y «SIN EMBARGO EL CONTRATO X SE ENCUENTRA
# VIGENTE», que afirman el contrato o su tarifa.
_DETERMINANTE = (
    r"(?:\s+(?:UN|UNA|EL|LA|LOS|LAS|ALG[ÚU]N|ALGUNA|NING[ÚU]N|NINGUNA|DICH[OA]S?|TAL"
    r"|ESE|ESA|ESTE|ESTA|SU|SUS))?"
    r"(?:\s+(?:NUEV[OA]S?|OTR[OA]S?|DISTINT[OA]S?|ESCRIT[OA]S?|FORMAL(?:ES)?|PREVI[OA]S?"
    r"|PREVIAMENTE|EXPRES[OA]S?))?"
)
_NIEGA_LO_QUE_SIGUE = re.compile(
    r"(?:\b(?:SIN|NI|NING[ÚU]N[OA]?|TAMPOCO)"
    r"|\b(?:EN\s+|ANTE\s+LA\s+|POR\s+|DADA\s+LA\s+|LA\s+)?(?:AUSENCIA|INEXISTENCIA|FALTA"
    r"|CARENCIA)\s+DE"
    r"|\bA\s+FALTA\s+DE|\bCAREC\w*\s+DE|\bCARENTE\s+DE|\bDESPROVIST[OA]S?\s+DE"
    r"|\b(?:NO|YA\s+NO|TAMPOCO)\s+(?:SE\s+|LE\s+)?(?:HA[N]?\s+|HAB[ÍI]A[N]?\s+|HUBO\s+)?"
    r"(?:SIDO\s+)?(?:EXIST\w*|HAY|HUBO|HAB[ÍI]A|MEDI(?:A|AN|ABA|[ÓO])|CONST\w*|OBR(?:A|ABA|[ÓO])"
    r"|TIENE[N]?|TEN[ÍI]A[N]?|CUENTA[N]?\s+CON|CONTABA[N]?\s+CON|SUSCRIBI\w*|SUSCRIT[OA]S?"
    r"|PACT\w*|CONVIN\w*|CONVENID[OA]S?|ACORD\w*|CELEBR\w*|ESTIPUL\w*|RIGE[N]?|RIGI[ÓO]"
    r"|REG[ÍI]A[N]?|ES\s+APLICABLE|RESULTA\s+APLICABLE|PROCEDE"
    r"|ENCUENTRA[N]?|ENCONTRABA[N]?|EST[ÁA][N]?|ESTABA[N]?"
    r"|ACREDIT\w*|DEMOSTR\w*|DEMUESTRA[N]?|PROB\w*|PRUEBA[N]?|APORT\w*|ALLEG\w*|SOPORT\w*"
    r"|PRESENT\w*|PRECIS\w*|SE[ÑN]AL\w*|IDENTIFIC\w*|INDIC\w*|ESPECIFIC\w*|DETALL\w*"
    r"|DEFIN\w*|CONOC\w*"
    r")"
    # «NO SE APLICA LA TARIFA PACTADA»; sin el SE («LA ENTIDAD NO APLICA LA TARIFA
    # PACTADA DE SOAT -15 %») la entidad no aplica algo que el escrito da por pactado.
    r"|\bNO\s+(?:SE|LE)\s+APLICA[N]?"
    r")"
    # «NO EXISTE PRUEBA DE LA TARIFA PACTADA».
    r"(?:\s+(?:PRUEBA|EVIDENCIA|SOPORTE|CONSTANCIA|REGISTRO)\s+(?:ALGUN[OA]\s+)?DE)?"
    + _DETERMINANTE
    + r"\s*$"
    # «YA NO SIGUE VIGENTE EL CONTRATO», «NO ES VIGENTE»: el verbo pegado a
    # «VIGENTE», sin artículo de por medio. Con artículo («LA ENTIDAD NO SIGUE LA
    # TARIFA PACTADA») la negación es de otra cosa. «NO SE ENCUENTRA», «NO ESTÁ» van
    # arriba: con artículo dicen que no está («NO ESTÁ LA TARIFA PACTADA»).
    r"|\b(?:NO|YA\s+NO|TAMPOCO)\s+(?:SE\s+)?(?:PERMANEC\w*|SIGUE[N]?|CONTIN[ÚU]A[N]?|ES|ERA"
    r"|RESULTA)\s*$",
    re.IGNORECASE,
)
# La negación en el mismo tramo, en cualquier parte: solo vale para una tarifa o un
# contrato cualquiera, con artículo indefinido y sin cifra ni número (abajo).
_NEGACION_DEL_TRAMO = re.compile(
    r"\b(?:NO(?!\s+(?:OBSTANTE|ACEPTA\w*|DETERMINAD\w*)\b)|NI|NUNCA|TAMPOCO|INEXISTENCIA"
    r"|AUSENCIA|CAREC\w*|CARENTE|FALTA)\b",
    re.IGNORECASE,
)
# 14-10-2026 (calibración con los 548 escritos de las baterías). «UNA TARIFA PACTADA»
# no es la del contrato: es una cualquiera. «NO CORRESPONDE A UNA TARIFA PACTADA
# DISTINTA», «NO PUEDE SER COMPARADA CON UNA TARIFA PACTADA», «LA ENTIDAD NO PUEDE
# EXIGIR LA DEVOLUCIÓN DE UN SERVICIO CUBIERTO POR EL CONTRATO» no afirman la tarifa
# ni la vigencia de este contrato. Con cifra o número sí («UNA TARIFA PACTADA DE
# SOAT -15 %»).
_INDEFINIDO_DELANTE = re.compile(
    r"\b(?:UN|UNA|UNOS|UNAS|ALG[ÚU]N|ALGUNA|CUALQUIER|OTR[OA]S?)\s+(?:[A-ZÁÉÍÓÚÑ]+\s+)?$",
    re.IGNORECASE,
)
_OTRA_DISTINTA_DETRAS = re.compile(
    r"^\s*(?:DISTINT[OA]S?|DIFERENTES?|ALTERNATIV[OA]S?|SUPERIOR(?:ES)?|INFERIOR(?:ES)?)\b",
    re.IGNORECASE,
)
_CON_CIFRA_O_NUMERO = re.compile(
    r"^[^.;:,]{0,30}?(?:\$|\d|SOAT\s*[-−–]|CONTRATO\s+(?:N[°ºO.]*\s*)?[A-Z0-9][A-Z0-9./-]*\d)",
    re.IGNORECASE,
)
# Dónde empieza el tramo: la coma y los conectores que abren una razón nueva.
_INICIO_DE_TRAMO = re.compile(
    r"[,(]|\b(?:DADO\s+QUE|YA\s+QUE|PORQUE|PUESTO\s+QUE|TODA\s+VEZ\s+QUE|POR\s+CUANTO"
    r"|PUES|ADEM[ÁA]S|ASIMISMO)\b",
    re.IGNORECASE,
)
# Quién es la entidad cuando es el sujeto: los nombres genéricos y el nombre de la
# entidad del caso (14-10-2026, R4: «COMPENSAR AFIRMA QUE…»).
_SUJETOS_GENERICOS = (
    r"ENTIDAD(?:\s+RESPONSABLE\s+DEL?\s+PAGO)?",
    r"EPS",
    r"ERP",
    r"AUDITOR[ÍI]A",
    r"PAGADORA",
    r"ASEGURADORA",
    r"ADMINISTRADORA",
    r"GLOSA",
    r"OBJECI[ÓO]N",
)
# Palabras sueltas del nombre de la entidad que no sirven para reconocerla.
_NO_SON_NOMBRE = frozenset(
    {
        "NUEVA",
        "SALUD",
        "CAJA",
        "FONDO",
        "ENTIDAD",
        "SERVICIO",
        "SERVICIOS",
        "EMPRESA",
        "INSTITUTO",
        "ASOCIACION",
        "COOPERATIVA",
        "SECRETARIA",
        "DEPARTAMENTO",
        "MUNICIPIO",
        "ADMINISTRADORA",
        "GOBERNACION",
        "ALCALDIA",
        "MEDICO",
        "MEDICA",
        "NACIONAL",
    }
)
# La última palabra del nombre tampoco sirve si es una de estas: el régimen
# («COOSALUD SUBSIDIADO»), la clase de entidad («COLMENA SEGUROS») o una palabra del
# nombre del propio hospital («… DE SANTANDER»).
_NO_SON_NOMBRE_AL_FINAL = frozenset(
    {
        "SUBSIDIADO",
        "CONTRIBUTIVO",
        "SEGUROS",
        "CENTRAL",
        "DEFINIR",
        "SANTANDER",
        "UNIVERSITARIO",
        "HOSPITAL",
        "FAMILIAR",
        "PREPAGADA",
        "INTEGRAL",
        "ESPECIAL",
        "COLOMBIA",
        "BUCARAMANGA",
    }
)
# Lo que la entidad dice o alega. Solo los verbos de decir y de objetar: lo que la
# entidad HACE («NO RECONOCE LA TARIFA PACTADA DE SOAT -15 %», «NO APLICÓ EL
# CONTRATO VIGENTE») lo describe el hospital y sí afirma (14-10-2026, R3).
_VERBOS_DE_DECIR = (
    r"(?:AFIRMA|ALEGA|SOSTIENE|SE[ÑN]ALA|INDICA|ARGUMENTA|INVOCA|ADUCE|MANIFIESTA|PRETENDE"
    r"|CONSIDERA|PLANTEA|REFIERE|MENCIONA|OBJETA|GLOSA|EXIGE|CITA|ASEGURA|DICE|CUESTIONA"
    r"|ESGRIME|ESTIMA|PROPONE|INTERPRETA|RECLAMA|FUNDA|FUNDAMENTA|BASA|SUSTENTA|APOYA"
    r"|MOTIVA|ATRIBUYE|REPROCHA)\w*"
)
# Donde el escrito vuelve a hablar por el hospital después de contar lo de la
# entidad: «… NO SE AJUSTA A LA REALIDAD PORQUE EL CONTRATO…».
_GIRO = re.compile(
    r"\b(?:NO\s+SE\s+AJUSTA|NO\s+PROCEDE|ES\s+IMPROCEDENTE|RESULTA\s+IMPROCEDENTE"
    r"|CARECE|PORQUE|YA\s+QUE|DADO\s+QUE|PUESTO\s+QUE|TODA\s+VEZ\s+QUE|PUES"
    r"|SIN\s+EMBARGO|NO\s+OBSTANTE|POR\s+CUANTO|DEBIDO\s+A\s+QUE)\b",
    re.IGNORECASE,
)
_POR_CONCEPTO_DE = re.compile(r"\bPOR\s+CONCEPTO\s+DE\b[^,]*$", re.IGNORECASE)
# 01-12-2026 (GL-7552, MUNDIAL SOAT, TA0801). «DIFERENCIAS CON LOS VALORES PACTADOS O
# ESTABLECIDOS POR LA NORMA» es cómo el Manual Único de Glosas define las causales de
# tarifa (`catalogo_glosas`, TA0101 a TA5801): repetir lo que objeta la entidad no es
# afirmar un contrato. El escrito decía «…SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON
# LOS VALORES PACTADOS O ESTABLECIDOS POR LA NORMA, SIN EMBARGO…» y quedó NO LISTO por
# «un contrato que el motor no conoce». Solo esa disyunción, detrás de la palabra:
# «EL VALOR PACTADO EN EL CONTRATO» sigue contando.
_LA_CAUSAL_DE_TARIFA_DETRAS = re.compile(
    r"\s+O\s+(?:L[OA]S?\s+)?ESTABLECID[OA]S?\s+(?:POR|EN)\s+LA\s+NORMA\b", re.IGNORECASE
)
# Lo que dice la ley de todos los contratos no es la tarifa de este: «LAS ENTIDADES
# DEBEN RESPETAR LAS TARIFAS PACTADAS EN LOS CONTRATOS DE PRESTACIÓN DE SERVICIOS».
_LOS_CONTRATOS_EN_GENERAL = re.compile(
    r"^[^.;:]{0,40}?\b(?:EN|DE)\s+LOS\s+(?:CONTRATOS|ACUERDOS|CONVENIOS)\b"
    r"(?!\s+(?:N[°ºO.]*\s*)?[A-Z0-9][A-Z0-9./-]*\d)",
    re.IGNORECASE,
)
# 14-10-2026 (R4). Lo que dice una norma: «LA RESOLUCIÓN 2284 DE 2023 EXIGE QUE LA
# GLOSA POR TARIFA SEÑALE LA TARIFA PACTADA», «EL DECRETO 4747 DE 2007 ORDENA QUE
# LOS CONTRATOS VIGENTES ENTRE LAS PARTES DEFINAN LA TARIFA», «EL ART. 177 DE LA LEY
# 100 OBLIGA A LAS EPS A RECONOCER LOS SERVICIOS PRESTADOS CONFORME A LOS CONTRATOS
# VIGENTES». La norma y su verbo, delante y sin coma hasta la frase: después de una
# coma el escrito puede volver a hablar del caso.
_LO_QUE_DICE_LA_NORMA = re.compile(
    r"\b(?:LEY|DECRETO|RESOLUCI[ÓO]N|ART[ÍI]CULO|ART\.|C[ÓO]DIGO|CIRCULAR|NORMA(?:TIVA"
    r"|TIVIDAD)?|NUMERAL|PAR[ÁA]GRAFO|ESTATUTO|JURISPRUDENCIA|SENTENCIA|CORTE)\b[^.;:]{0,120}?"
    r"\b(?:EXIGEN?|ORDENAN?|DISPONEN?|ESTABLECEN?|SE[ÑN]ALAN?|PREV[ÉE]N?|OBLIGAN?|IMPONEN?"
    r"|REQUIEREN?|PRESCRIBEN?|MANDAN?|DETERMINAN?|CONSAGRAN?|DEFINEN?|REGULAN?|PROH[ÍI]BEN?"
    r"|IMPIDEN?|GARANTIZAN?|PROTEGEN?|REITERAN?|HA\s+SOSTENIDO|HA\s+SE[ÑN]ALADO)\b",
    re.IGNORECASE,
)
# Lo que corta lo de la norma y vuelve al caso: «LA LEY 1438 ESTABLECE LOS TÉRMINOS Y
# EL CONTRATO X SE ENCUENTRA VIGENTE», «…POR LO QUE EL CONTRATO…».
_VUELVE_AL_CASO = re.compile(
    r"[,;]|\bY\s+(?:EL|LA|LOS|LAS|ESTE|ESTA|SU|SUS)\b|\b(?:POR\s+LO\s+(?:QUE|TANTO)|EN\s+(?:ESTE|EL"
    r"\s+PRESENTE|EL)\s+CASO|EN\s+CONSECUENCIA|PORQUE|YA\s+QUE|DADO\s+QUE|PUES|AS[ÍI]\s+LAS\s+COSAS"
    r"|DE\s+MODO\s+QUE|DE\s+MANERA\s+QUE)\b",
    re.IGNORECASE,
)
# 14-10-2026 (R4). Lo que se dice de todas las glosas o de todos los contratos, sin
# número: «LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE Y CONFORME A LO PACTADO»,
# «LAS GLOSAS DEBEN FORMULARSE DURANTE LA VIGENCIA DEL CONTRATO».
_LO_GENERAL = re.compile(
    r"^\W*(?:Y\s+|QUE\s+)?(?:TODAS?\s+|TODOS\s+)?(?:LAS|LOS)\s+(?:GLOSAS|CONTRATOS|ENTIDADES"
    r"|EPS|PRESTADORES|ASEGURADORAS|PAGADORES|OBJECIONES|IPS|ACUERDOS\s+DE\s+VOLUNTADES"
    r"|TARIFAS\s+(?:PACTADAS|CONVENIDAS|CONTRACTUALES))\b[^,;]*?\b(?:DEBE[N]?|DEBER[ÁA]N"
    r"|HAN\s+DE|TIENEN\s+QUE|EST[ÁA]N\s+OBLIGAD[OA]S|SE\s+RIGEN|SON\s+DE\s+OBLIGATORIO"
    r"|OBLIGAN)\b",
    re.IGNORECASE,
)
# Un contrato con número o una tarifa con cifra: ya no es lo general.
_ALGO_CONCRETO = re.compile(
    r"\b(?:CONTRATO|ACTA)S?\s+(?:N[°ºO.]*\s*)?[A-Z0-9][A-Z0-9./-]*\d|\d\s*%|SOAT\s*[-−–]",
    re.IGNORECASE,
)


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def _patron_sin_tildes(palabra: str) -> str:
    tildes = {"A": "[AÁ]", "E": "[EÉ]", "I": "[IÍ]", "O": "[OÓ]", "U": "[UÚÜ]", "N": "[NÑ]"}
    return "".join(tildes.get(c, re.escape(c)) for c in palabra)


@lru_cache(maxsize=64)
def _lo_de_la_entidad(eps: str) -> tuple["re.Pattern[str]", "re.Pattern[str]"]:
    """Los dos moldes de lo que es de la entidad, con su nombre: lo que dice y lo
    que se le exige."""
    nombres = list(_SUJETOS_GENERICOS)
    limpio = re.sub(r"[^A-Z ]", " ", _sin_tildes(eps or "").upper())
    palabras = limpio.split()
    if palabras:
        nombres.append(r"\s+".join(_patron_sin_tildes(p) for p in palabras))
        primera = palabras[0]
        if len(primera) >= 6 and primera not in _NO_SON_NOMBRE:
            nombres.append(_patron_sin_tildes(primera))
        # 24-11-2026 (UISALUD). La entidad llega como «UNIVERSIDAD INDUSTRIAL DE
        # SANTANDER UISALUD» y el escrito la llama «UISALUD»: «UISALUD AFIRMA QUE LA
        # TARIFA PACTADA…» contaba como dicho por el hospital. La última palabra
        # también es nombre, si no es una de las comunes.
        ultima = palabras[-1]
        if (
            len(palabras) > 1
            and len(ultima) >= 6
            and ultima not in _NO_SON_NOMBRE
            and ultima not in _NO_SON_NOMBRE_AL_FINAL
        ):
            nombres.append(_patron_sin_tildes(ultima))
    sujeto = "(?:" + "|".join(nombres) + ")"
    dice = re.compile(
        r"\b(?:(?:AFIRMACI[ÓO]N|ALEGACI[ÓO]N|ARGUMENTO|PRETENSI[ÓO]N|POSICI[ÓO]N|TESIS"
        r"|OBSERVACI[ÓO]N|OBJECI[ÓO]N|MOTIVO)\s+DE\s+LA\s+(?:AUDITOR[ÍI]A|ENTIDAD|EPS"
        r"|PAGADORA|ASEGURADORA)"
        rf"|{sujeto}\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){{0,2}}?{_VERBOS_DE_DECIR}"
        r"|(?:AFIRMACI[ÓO]N|ALEGACI[ÓO]N|PRETENSI[ÓO]N|TESIS)\s+DE\s+QUE"
        # «SEGÚN LA PROPIA GLOSA»: la fórmula que dicta el punto 1 de la EPS
        # cuando su glosa se contradice (MG-13 pieza 3a, 26-10-2026).
        r"|SEG[ÚU]N\s+LA\s+(?:PROPIA\s+|MISMA\s+)?(?:ENTIDAD|EPS|AUDITOR[ÍI]A|GLOSA|PAGADORA)"
        r"|A\s+JUICIO\s+DE\s+LA\s+(?:ENTIDAD|EPS|AUDITOR[ÍI]A))\b",
        re.IGNORECASE,
    )
    # 14-10-2026 (R4). Lo que se le exige a la entidad no afirma la tarifa: «LA
    # ENTIDAD DEBE PRECISAR CUÁL ES LA TARIFA PACTADA QUE ESTIMA VULNERADA»,
    # «CORRESPONDE A LA ENTIDAD DEMOSTRAR LA TARIFA PACTADA QUE INVOCA», «QUIEN
    # ALEGA UNA TARIFA PACTADA DEBE PROBARLA».
    exige = re.compile(
        rf"\b{sujeto}\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){{0,2}}?(?:DEBE|DEBER[ÁA]|DEB[ÍI]A|HA\s+DE"
        r"|TIENE\s+QUE|EST[ÁA]\s+OBLIGADA\s+A)\s+(?:[A-ZÁÉÍÓÚÑ]+\s+)?(?:PRECIS|SE[ÑN]AL"
        r"|IDENTIFIC|INDIC|DEMOSTR|ACREDIT|PROB|SUSTENT|APORT|ESPECIFIC|DETALL|ALLEG|SOPORT"
        r"|JUSTIFIC|EXPLIC|CIT|MENCION|ANEX|ADJUNT)\w*"
        rf"|\b(?:CORRESPONDE|INCUMBE|COMPETE)\s+A\s+LA\s+{sujeto}"
        r"|\bCARGA\s+DE\s+LA\s+PRUEBA"
        r"|\bQUIEN\s+(?:ALEGA|AFIRMA|INVOCA|OBJETA|GLOSA|ADUCE|SOSTIENE|PRETENDE)\w*"
        rf"|\bSE\s+(?:LE\s+)?(?:SOLICITA|REQUIERE|PIDE|INSTA)\s+A\s+LA\s+{sujeto}\s+"
        r"(?:QUE\s+)?(?:PRECIS|SE[ÑN]AL|IDENTIFI|INDIQU|INDICAR|DEMOSTR|DEMUESTR|ACREDIT"
        r"|APORT|ESPECIFI|ALLEG|PROB|PRUEB)\w*",
        re.IGNORECASE,
    )
    return dice, exige


# «… LA TARIFA PACTADA QUE ESTIMA VULNERADA», «… QUE INVOCA LA ENTIDAD»: la frase es
# la de la entidad (14-10-2026, R4).
_LA_DE_LA_ENTIDAD_DETRAS = re.compile(
    r"^\s*(?:QUE|EN\s+QUE|A\s+LA\s+QUE)\s+(?:LA\s+(?:ENTIDAD|EPS|AUDITOR[ÍI]A)\s+)?"
    r"(?:ESTIMA|INVOCA|ALEGA|AFIRMA|CITA|ADUCE|PRETENDE|DICE|SE[ÑN]ALA|MENCIONA|CONSIDERA"
    r"|SUPONE|OPONE|ESGRIME|CREE)\w*\b",
    re.IGNORECASE,
)


# 24-11-2026 (UISALUD, factura HUS0000550157, respuesta GI-30-5502-2026). Con una
# entidad SIN contrato, la IA escribió «LA LISTA DE PRECIOS… SE ENCUENTRA INTEGRADA
# EN EL ANEXO TARIFARIO ADJUNTO AL CONTRATO, HA SIDO VALIDADA POR EL MINISTERIO DE
# SALUD». Ese anexo no existe. `_AFIRMA` no lo veía: no habla de la vigencia ni de
# la tarifa del contrato, sino de que el contrato EXISTE y trae su anexo. Solo se
# busca con la entidad sin contrato (`afirmaciones_de_un_contrato`): con contrato,
# nombrar su anexo es correcto.
_AFIRMA_QUE_HAY_CONTRATO = re.compile(
    "|".join(
        (
            # «EL ANEXO TARIFARIO ADJUNTO AL CONTRATO», «…DEL CONTRATO», «…ANEXO AL
            # CONTRATO», «…INTEGRADO AL CONTRATO», «LOS ANEXOS TARIFARIOS DE LOS
            # CONTRATOS».
            r"\bANEXOS?\s+TARIFARIOS?\s+(?:(?:ADJUNTOS?|ANEXOS?|INTEGRADOS?|INCORPORADOS?)"
            rf"\s+A(?:L|\s+LOS)|DE(?:L|\s+LOS))\s+{_CONTRATO}\b",
            # «EL ANEXO TARIFARIO CONTRACTUAL».
            r"\bANEXOS?\s+TARIFARIOS?\s+CONTRACTUAL(?:ES)?\b",
            # «EL CONTRATO INSTITUCIONAL», «EL CONTRATO SUSCRITO CON LA ENTIDAD».
            rf"\b(?:EL|LOS|DICHO|ESTE|ESE|SU|SUS)\s+{_CONTRATO}\s+(?:INSTITUCIONAL(?:ES)?"
            r"|SUSCRITOS?|FIRMADOS?|CELEBRADOS?)\b",
        )
    ),
    re.IGNORECASE,
)


def es_ficha_sin_contrato(ficha) -> bool:
    """¿La ficha del contrato es la de la entidad SIN contrato?

    Es la que arma `glosa_ia_prompts._contrato_sin_pacto` cuando ni el catálogo, ni
    la tabla de contratos, ni las cláusulas conocen a la entidad. Quien la use mira
    además la malla y el contrato que confirmó coordinación
    (`glosa_service._entidad_sin_contrato`).
    """
    if not isinstance(ficha, dict):
        return False
    numero = str(ficha.get("numero") or "").strip().upper()
    tipo = str(ficha.get("tipo") or "").strip().upper()
    return numero == "SIN CONTRATO PACTADO" or tipo == "SIN RELACIÓN CONTRACTUAL"


def es_ficha_sin_fecha(ficha) -> bool:
    """¿La ficha del contrato es la de «sin la fecha del servicio»?

    Es la que arma `get_contrato` cuando el formulario no trae la fecha y el
    contrato de la entidad ya terminó a la fecha de hoy: no se sabe cuál regía.
    Desde el 28-10-2026, también la que marca `con_la_fecha_que_falta`: sin
    ninguna fecha del servicio, aunque el contrato de hoy siga vigente.
    """
    if not isinstance(ficha, dict):
        return False
    return bool(
        ficha.get("_vigencia_vencida")
        or ficha.get("_tarifa_indeterminada")
        or ficha.get("_sin_fecha_del_servicio")
    )


def con_la_fecha_que_falta(ficha, fecha_servicio, codigo: str = "", texto_glosa: str = ""):
    """La ficha, marcada «sin la fecha del servicio» también con el contrato de hoy vigente.

    28-10-2026 (prueba a mano de Yesid, caso 6, GL-6845, TA0201 de FAMISANAR sin
    fechas). El escrito afirmó «EL VALOR PACTADO EN EL CONTRATO S-13-1-03-1-04958 ES
    $254.500» y salió VALIDADO: este freno solo miraba la ficha del contrato que ya
    terminó a hoy. El de FAMISANAR sigue vigente, pero empezó el 15-04-2026, y sin la
    fecha del servicio no se sabe si cubría la atención ni qué tarifa regía (MG-06:
    la tarifa del contrato no se afirma sin esa fecha; MG-12: «Si el escrito afirma
    la vigencia o la tarifa del contrato, segundo intento y NO LISTO»).

    Se marca solo si no hay fecha del servicio, si la ficha nombra un contrato y si
    la causal es de contrato o de tarifa (`la_causal_toca_el_contrato`, la regla del BLOQUE 1).
    Devuelve una copia: la ficha del catálogo es la misma para todas las glosas. No
    cambia lo que recibe la IA ni el recuadro del papel; con la marca, el segundo
    intento, las redes del contrato y el freno del final tratan el escrito como sin
    fecha. Del recuadro, solo la casilla en la que la IA escribió «sin contrato»:
    dice «NO DETERMINADO (FALTA LA FECHA DEL SERVICIO)» y no la tarifa pactada
    (`glosa_service`, al juntar los arreglos del 28-10-2026).

    La fecha del servicio es solo la del RIPS. P-45, Yesid, 28-10-2026: «¿la fecha
    de radicación vale como fecha del servicio? no». `glosa_service` pasa aquí
    `_fecha_servicio_cierta`, que con solo la radicación o la recepción va en None.
    """
    if not isinstance(ficha, dict) or fecha_servicio is not None or es_ficha_sin_fecha(ficha):
        return ficha
    numero = str(ficha.get("numero") or "").strip().upper()
    if not numero or numero == "SIN CONTRATO PACTADO":
        return ficha
    try:
        from app.services.glosa_ia_prompts import la_causal_toca_el_contrato

        if not la_causal_toca_el_contrato(codigo, texto_glosa):
            return ficha
    except Exception:  # noqa: BLE001 — sin la regla del BLOQUE 1, como antes
        return ficha
    return {**ficha, "_sin_fecha_del_servicio": True}


# 24-11-2026 (batería 2, N05 a N07): «LA ENTIDAD OBJETA: TARIFA CONTRATADA CON EPS
# FAMISANAR…». Partida en los dos puntos, la frase de la entidad quedaba sin su «la
# entidad objeta» y se leía como si la afirmara el hospital. Los dos puntos que
# cierran un verbo de decir no parten la oración: lo que sigue es lo que se dice.
_ANTES_DE_LO_QUE_SE_DICE = re.compile(rf"\b{_VERBOS_DE_DECIR}\s*$", re.IGNORECASE)


def _oraciones(texto: str):
    ini = 0
    for fin in _FIN_DE_ORACION.finditer(texto):
        if fin.group(0).startswith(":") and _NOMBRE_DE_LA_CAUSAL_ABIERTO.search(
            texto[ini : fin.start()]
        ):
            continue
        if fin.group(0).startswith(":") and _ANTES_DE_LO_QUE_SE_DICE.search(
            texto[ini : fin.start()]
        ):
            continue
        yield texto[ini : fin.end()]
        ini = fin.end()
    if ini < len(texto):
        yield texto[ini:]


def _tapar_comillas(texto: str) -> str:
    return _ENTRE_COMILLAS.sub(lambda m: " " * len(m.group(0)), texto)


# 11-11-2026 (batería masiva, tanda 3, M224). «EL CONTRATO NO. 12076-359-2025
# ESTABLECE UN DESCUENTO…» no se veía: ese «NO.» es la abreviatura de «número», y
# el detector lo tomaba por la negación («EL CONTRATO NO ESTÁ VIGENTE»), que no
# deja pasar de ahí. Lo mismo «N.º 0525», por el punto. Así escriben el número las
# fichas del propio motor («CONTRATO No. 12076-359-2025»). Antes de buscar, la
# abreviatura que va pegada a un número queda «Nº», con el mismo largo.
_ABREVIATURA_DE_NUMERO = re.compile(
    r"\bN(?:O|RO|[ÚU]M)\.(?=\s*[º°]?\s*\d)|\bN\.\s?[º°](?=\s*\d)", re.IGNORECASE
)


def _sin_la_abreviatura_de_numero(texto: str) -> str:
    return _ABREVIATURA_DE_NUMERO.sub(lambda m: "Nº".ljust(len(m.group(0))), texto)


def _no_lo_afirma(oracion: str, m: "re.Match[str]", eps: str = "") -> bool:
    antes = oracion[: m.start()]
    if _CONDICIONAL.search(oracion) or _INDETERMINADO.search(antes):
        return True
    if _VERBO_CONDICIONAL.search(oracion[m.start() : m.end() + 40]):
        return True
    if _SUBJUNTIVO.search(m.group(0)) or _NEGACION.search(m.group(0)):
        return True
    # La negación que cae sobre la frase, justo delante (14-10-2026, R3); el
    # subjuntivo, a lo sumo 40 caracteres antes en el mismo tramo.
    if _NIEGA_LO_QUE_SIGUE.search(antes):
        return True
    cortes = [c.end() for c in _INICIO_DE_TRAMO.finditer(antes)]
    tramo = antes[cortes[-1] if cortes else 0 :]
    if _SUBJUNTIVO.search(tramo[-40:]):
        return True
    if _INDEFINIDO_DELANTE.search(antes) and not _CON_CIFRA_O_NUMERO.match(oracion[m.end() :]):
        if _OTRA_DISTINTA_DETRAS.match(oracion[m.end() :]) or _NEGACION_DEL_TRAMO.search(tramo):
            return True
    if _LOS_CONTRATOS_EN_GENERAL.search(oracion[m.start() :]):
        return True
    # «LA TARIFA PACTADA NO ES APLICABLE»: lo que sigue la niega.
    if re.match(r"\W{0,3}(?:NO|NI)\b", oracion[m.end() : m.end() + 6], re.IGNORECASE):
        return True
    if _POR_CONCEPTO_DE.search(antes):
        return True
    if _LA_CAUSAL_DE_TARIFA_DETRAS.match(oracion[m.end() :]):
        return True
    dice, exige = _lo_de_la_entidad(eps)
    atribuciones = list(dice.finditer(antes))
    if atribuciones and not _GIRO.search(antes[atribuciones[-1].end() :]):
        return True
    if exige.search(tramo) or _LA_DE_LA_ENTIDAD_DETRAS.match(oracion[m.end() :]):
        return True
    normas = list(_LO_QUE_DICE_LA_NORMA.finditer(antes))
    if normas and not _VUELVE_AL_CASO.search(antes[normas[-1].end() :]):
        return True
    if not _ALGO_CONCRETO.search(oracion) and _LO_GENERAL.match(tramo + oracion[m.start() :]):
        return True
    return False


def _sin_partir_palabras(oracion: str, ini: int, fin: int) -> tuple[int, int]:
    """El tramo [ini, fin) corrido hasta los espacios: ni una palabra ni una cifra
    quedan partidas, y el signo «$» no se separa de su cifra.

    28-10-2026 (verificación de los arreglos de la prueba a mano, caso 6): el aviso
    cortaba a 40 letras justas y decía «…EL CONTRATO S-13-1-03-1-04958 ES $25…»,
    una cifra que el escrito no tiene ($254.500).
    """
    fin = min(len(oracion), fin)
    while fin < len(oracion) and not oracion[fin].isspace():
        fin += 1
    if oracion[:fin].rstrip().endswith("$"):  # «ES $ 254.500»: la cifra va con su signo
        fin = len(oracion[:fin].rstrip())
        while fin < len(oracion) and oracion[fin].isspace():
            fin += 1
        while fin < len(oracion) and not oracion[fin].isspace():
            fin += 1
    ini = max(0, ini)
    while ini > 0 and not oracion[ini - 1].isspace():
        ini -= 1
    antes = oracion[:ini].rstrip()
    if antes.endswith("$"):
        ini = len(antes) - 1
    return ini, fin


def afirmaciones_del_contrato(texto: str, eps: str = "") -> list[str]:
    """Las frases del escrito que afirman la vigencia o la tarifa del contrato.

    Lista vacía = no afirma nada de eso. `texto` es el escrito en texto plano (la
    argumentación, sin los avisos del motor). `eps` es la entidad del caso: con su
    nombre se reconoce lo que ella dice («COMPENSAR AFIRMA QUE…»). Cada frase va
    con un poco de su contexto, para que el aviso diga dónde está. Solo tiene
    sentido sin la fecha del servicio: con ella, el contrato que regía se sabe y
    nombrarlo es correcto.
    """
    return _frases_que_afirman(texto, eps, (_AFIRMA,))


def afirmaciones_de_un_contrato(texto: str, eps: str = "") -> list[str]:
    """Con la entidad SIN contrato: las frases del escrito que dicen que lo hay.

    24-11-2026 (UISALUD, HUS0000550157). Lo de `afirmaciones_del_contrato` (la
    vigencia, la tarifa, «conforme a lo pactado») y, además, que el contrato existe
    y trae su anexo tarifario (`_AFIRMA_QUE_HAY_CONTRATO`). Con las mismas
    excepciones: lo negado, lo condicionado, lo de la entidad, lo citado y lo que
    dice una norma no cuentan. Es la regla del proyecto de no inventar contratos.
    """
    return _frases_que_afirman(texto, eps, (_AFIRMA, _AFIRMA_QUE_HAY_CONTRATO))


def _frases_que_afirman(texto: str, eps: str, patrones) -> list[str]:
    if not texto:
        return []
    frases: list[str] = []
    for oracion in _oraciones(_sin_la_abreviatura_de_numero(_tapar_comillas(texto))):
        for patron in patrones:
            for m in patron.finditer(oracion):
                if _no_lo_afirma(oracion, m, eps or ""):
                    continue
                ini, fin = _sin_partir_palabras(oracion, max(0, m.start() - 40), m.end() + 40)
                frase = " ".join(oracion[ini:fin].split()).rstrip(",;:")
                frase = ("…" if ini else "") + frase + ("…" if fin < len(oracion) else "")
                if frase not in frases:
                    frases.append(frase)
    return frases
