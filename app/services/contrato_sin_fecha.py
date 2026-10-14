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
que cubre la atención, o cuál es la tarifa o el valor del contrato. Con eso
`glosa_service.analizar` pide el segundo intento a la IA y, si insiste, deja el
escrito NO LISTO, como con el cobro doble (MG-01).

«Sin la fecha del servicio» es lo que el motor ya trata así: la ficha del contrato
que arma `glosa_ia_prompts.get_contrato` cuando el formulario no trae fecha y el
contrato de hoy ya terminó (`es_ficha_sin_fecha`). Lo de la fecha de radicación
como fecha del servicio es otra pregunta (P-45) y aquí no se toca.

No cuenta, a propósito (lo pidió la decisión: no frenar lo que no afirma):
- nombrar el contrato sin afirmar su vigencia ni su tarifa («ENTRE LAS PARTES
  EXISTE EL CONTRATO X»), ni decir que terminó o venció;
- lo negado («NO SE ENCUENTRA VIGENTE», «EN AUSENCIA DE TARIFA PACTADA»,
  «SIN QUE PUEDA AFIRMARSE…») y lo que no se puede saber («NO ES POSIBLE
  ESTABLECER…», «QUE ESTÉ VIGENTE»);
- lo condicionado («SI EL SERVICIO SE PRESTÓ EN VIGENCIA DEL CONTRATO…»);
- lo que se le atribuye a la entidad («LA AFIRMACIÓN DE LA AUDITORÍA DE QUE…»,
  «POR CONCEPTO DE…»), y lo que va entre comillas, que es cita y no afirmación;
- lo genérico, sin artículo ni número («SEGÚN CONTRATO»).
"""

from __future__ import annotations

import re

# El contrato y sus nombres. «CONTRACTUAL» va aparte (abajo): no es el contrato.
_CONTRATO = (
    r"(?:CONTRATOS?|ACUERDOS?\s+DE\s+VOLUNTADES|CONVENIOS?"
    r"|V[ÍI]NCULOS?\s+CONTRACTUAL(?:ES)?|OTROS[ÍI](?:ES)?)"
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
            # «REGIDO POR EL CONTRATO X», «CUBIERTO SEGÚN EL CONTRATO X», «AMPARADO
            # EN EL CONTRATO», «FACTURADO CONFORME AL CONTRATO», «SE RIGEN POR EL…».
            r"\b(?:SE\s+RIGE[N]?|SE\s+RIGI[ÓO]|SE\s+RIGIERON|REGID[OA]S?|AMPARAD[OA]S?"
            r"|CUBIERT[OA]S?|PRESTAD[OA]S?|FACTURAD[OA]S?|LIQUIDAD[OA]S?|COBRAD[OA]S?)"
            r"\s+(?:POR|EN|BAJO|CONFORME\s+AL?|SEG[ÚU]N|DE\s+ACUERDO\s+CON)\s+"
            rf"(?:EL|LOS|LO\s+ESTABLECIDO\s+EN\s+EL)\s+{_CONTRATO}\b",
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
            rf"\b{_CONTRATO}\b{_HUECO}\b(?:ESTABLECE|DISPONE|FIJA|PACTA|PREV[ÉE]|ESTIPULA"
            r"|SE[ÑN]ALA|DETERMINA)\s+(?:QUE\s+)?(?:LA\s+|LAS\s+)?TARIFA",
            # «CONFORME A LO PACTADO».
            r"\b(?:CONFORME\s+A|DE\s+ACUERDO\s+CON|SEG[ÚU]N|CON\s+BASE\s+EN|ATENDIENDO\s+A)"
            r"\s+LO\s+(?:PACTAD|CONVENID|CONTRATAD|ACORDAD)O\b",
        )
    ),
    re.IGNORECASE,
)

# Dónde termina una oración: el punto (no el de «ART. 871» o «NO. 03»), el punto y
# coma, los dos puntos, el signo de cierre.
_FIN_DE_ORACION = re.compile(r"[.;:!?…](?:\s+(?=[^\d\s])|\s*$)")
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
# La negación del mismo tramo. «NO ACEPTA» es la primera frase de todo escrito
# («ESE HUS NO ACEPTA LA GLOSA…»), «NO OBSTANTE» no niega nada y «NO DETERMINADA»
# califica la tarifa («FACTURADO CONFORME A LA TARIFA NO DETERMINADA Y REGIDO POR EL
# CONTRATO CSS009-2024», b938:N15-1, sí afirma el contrato).
_NEGACION = re.compile(
    r"\b(?:NO(?!\s+(?:OBSTANTE|ACEPTA\w*|DETERMINAD\w*)\b)|NI|SIN|NUNCA|TAMPOCO|INEXISTENCIA"
    r"|AUSENCIA"
    r"|CAREC\w*|CARENTE|FALTA)\b",
    re.IGNORECASE,
)
# Dónde empieza el tramo en que se busca la negación: la coma y los conectores que
# abren una razón nueva.
_INICIO_DE_TRAMO = re.compile(
    r"[,(]|\b(?:DADO\s+QUE|YA\s+QUE|PORQUE|PUESTO\s+QUE|TODA\s+VEZ\s+QUE|POR\s+CUANTO"
    r"|PUES|ADEM[ÁA]S|ASIMISMO)\b",
    re.IGNORECASE,
)
# Lo que se le atribuye a la entidad: el molde «LA AFIRMACIÓN DE LA AUDITORÍA DE
# QUE…», «LA ENTIDAD ALEGA QUE…», «POR CONCEPTO DE…» (el nombre de la causal).
_ATRIBUIDO = re.compile(
    r"\b(?:(?:AFIRMACI[ÓO]N|ALEGACI[ÓO]N|ARGUMENTO|PRETENSI[ÓO]N|POSICI[ÓO]N|TESIS"
    r"|OBSERVACI[ÓO]N|OBJECI[ÓO]N|MOTIVO)\s+DE\s+LA\s+(?:AUDITOR[ÍI]A|ENTIDAD|EPS"
    r"|PAGADORA|ASEGURADORA)"
    r"|(?:ENTIDAD|EPS|AUDITOR[ÍI]A|PAGADORA|ASEGURADORA|GLOSA|OBJECI[ÓO]N)\s+"
    r"(?:[A-ZÁÉÍÓÚÑ]+\s+){0,2}?(?:AFIRMA|ALEGA|SOSTIENE|SE[ÑN]ALA|INDICA|ARGUMENTA"
    r"|INVOCA|ADUCE|MANIFIESTA|PRETENDE|CONSIDERA|PLANTEA|REFIERE|MENCIONA|OBJETA"
    r"|EXIGE|CITA|APLICA|RECONOCE|LIQUIDA|ASEGURA|DICE|CUESTIONA|ESGRIME|ESTIMA"
    r"|PROPONE|INTERPRETA)\w*"
    r"|(?:AFIRMACI[ÓO]N|ALEGACI[ÓO]N|PRETENSI[ÓO]N|TESIS)\s+DE\s+QUE"
    r"|SEG[ÚU]N\s+LA\s+(?:ENTIDAD|EPS|AUDITOR[ÍI]A|GLOSA|PAGADORA)"
    r"|A\s+JUICIO\s+DE\s+LA\s+(?:ENTIDAD|EPS|AUDITOR[ÍI]A))\b",
    re.IGNORECASE,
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
# Lo que dice la ley de todos los contratos no es la tarifa de este: «LAS ENTIDADES
# DEBEN RESPETAR LAS TARIFAS PACTADAS EN LOS CONTRATOS DE PRESTACIÓN DE SERVICIOS».
_LOS_CONTRATOS_EN_GENERAL = re.compile(
    r"^[^.;:]{0,40}?\b(?:EN|DE)\s+LOS\s+(?:CONTRATOS|ACUERDOS|CONVENIOS)\b"
    r"(?!\s+(?:N[°ºO.]*\s*)?[A-Z0-9][A-Z0-9./-]*\d)",
    re.IGNORECASE,
)


def es_ficha_sin_fecha(ficha) -> bool:
    """¿La ficha del contrato es la de «sin la fecha del servicio»?

    Es la que arma `get_contrato` cuando el formulario no trae la fecha y el
    contrato de la entidad ya terminó a la fecha de hoy: no se sabe cuál regía.
    """
    if not isinstance(ficha, dict):
        return False
    return bool(ficha.get("_vigencia_vencida") or ficha.get("_tarifa_indeterminada"))


def _oraciones(texto: str):
    ini = 0
    for fin in _FIN_DE_ORACION.finditer(texto):
        yield texto[ini : fin.end()]
        ini = fin.end()
    if ini < len(texto):
        yield texto[ini:]


def _tapar_comillas(texto: str) -> str:
    return _ENTRE_COMILLAS.sub(lambda m: " " * len(m.group(0)), texto)


def _no_lo_afirma(oracion: str, m: "re.Match[str]") -> bool:
    antes = oracion[: m.start()]
    if _CONDICIONAL.search(oracion) or _INDETERMINADO.search(antes):
        return True
    if _VERBO_CONDICIONAL.search(oracion[m.start() : m.end() + 40]):
        return True
    if _SUBJUNTIVO.search(m.group(0)) or _NEGACION.search(m.group(0)):
        return True
    # La negación del mismo tramo, a lo sumo 60 caracteres antes; el subjuntivo, a
    # lo sumo 40.
    cortes = [c.end() for c in _INICIO_DE_TRAMO.finditer(antes)]
    tramo = antes[cortes[-1] if cortes else 0 :]
    if _NEGACION.search(tramo[-60:]) or _SUBJUNTIVO.search(tramo[-40:]):
        return True
    if _LOS_CONTRATOS_EN_GENERAL.search(oracion[m.start() :]):
        return True
    # «LA TARIFA PACTADA NO ES APLICABLE»: lo que sigue la niega.
    if re.match(r"\W{0,3}(?:NO|NI)\b", oracion[m.end() : m.end() + 6], re.IGNORECASE):
        return True
    if _POR_CONCEPTO_DE.search(antes):
        return True
    atribuciones = list(_ATRIBUIDO.finditer(antes))
    if atribuciones and not _GIRO.search(antes[atribuciones[-1].end() :]):
        return True
    return False


def afirmaciones_del_contrato(texto: str) -> list[str]:
    """Las frases del escrito que afirman la vigencia o la tarifa del contrato.

    Lista vacía = no afirma nada de eso. `texto` es el escrito en texto plano (la
    argumentación, sin los avisos del motor). Cada frase va con un poco de su
    contexto, para que el aviso diga dónde está. Solo tiene sentido sin la fecha
    del servicio: con ella, el contrato que regía se sabe y nombrarlo es correcto.
    """
    if not texto:
        return []
    frases: list[str] = []
    for oracion in _oraciones(_tapar_comillas(texto)):
        for m in _AFIRMA.finditer(oracion):
            if _no_lo_afirma(oracion, m):
                continue
            ini = max(0, m.start() - 40)
            fin = min(len(oracion), m.end() + 40)
            frase = " ".join(oracion[ini:fin].split())
            frase = ("…" if ini else "") + frase + ("…" if fin < len(oracion) else "")
            if frase not in frases:
                frases.append(frase)
    return frases
