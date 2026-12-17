"""Few-shot dinámico de dictámenes ganadores (R-cerebro mejora #2).

Inyecta 1-2 ejemplos de dictámenes que YA GANARON (estado = LEVANTADA o
plantilla curada en `plantillas_gold`) para el mismo par (eps,
codigo_glosa). El LLM aprende del estilo y argumentación que funcionó
con esa misma EPS y código.

Estrategia de búsqueda (en orden):
  1. PlantillaGoldRecord activa para (eps, codigo) — curado por equipo
  2. GlosaRecord con estado=LEVANTADA, mismo (eps, codigo), dictamen
     >= 200 chars, ordenado por fecha_decision_eps DESC
  3. Vacío si no hay ninguno

Filosofía:
  • Solo se inyectan si existen — no perturba el caso base sin histórico
  • Truncamos cada ejemplo a 1500 chars para no inflar el prompt
  • Marcamos claramente "EJEMPLO" para que el LLM no copie textual
"""

from __future__ import annotations

import logging
import os
import re
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger(__name__)

# Límite de chars por ejemplo para no inflar el contexto
_MAX_CHARS_EJEMPLO = 1500
# Límite de ejemplos a inyectar
# 14-09-2026 (mesa de pruebas). Eran 2, y con 2 el veredicto del auditor NO
# llegaba nunca a la IA en las cinco familias que tienen banco fijo del HUS
# (TA, SO, CO, FA, CL): el banco tiene prelación absoluta y se quedaba con los
# dos cupos. Medido: con 2 cupos la respuesta era ['BANCO_HUS','BANCO_HUS'];
# con 3 es ['BANCO_HUS','BANCO_HUS','HISTORICO'] y el dictamen que el auditor
# aprobó por fin entra.
#
# Se sube el cupo en vez de reservarle un puesto al histórico a propósito: la
# prelación absoluta del banco es una decisión del 21-may-2026, tomada porque
# las plantillas curadas viejas traían citas inventadas. Esa decisión queda
# intacta —el banco sigue primero y sigue completo—; lo único que cambia es
# que detrás de él cabe un ejemplo más, que es el del caso concreto.
_MAX_EJEMPLOS = 3


def _contiene_contrato_ajeno(argumento: str, eps: str) -> bool:
    """True si el ejemplo cita un contrato cuya EPS dueña NO es `eps`.

    Ronda 2 (12-jun-2026, CONTRATO CRUZADO): los ejemplos del banco HUS
    (eps=GENERICO) y los históricos venían con números de contrato reales de
    OTRAS EPS, y la instrucción "copia el cuerpo VERBATIM" hacía que la IA
    los arrastrara al dictamen (glosa DMBUG citando el S-13-1-03-1-04958 de
    FAMISANAR). Un ejemplo así NO se inyecta: contamina más de lo que aporta.
    """
    try:
        from app.services.glosa_ia_prompts import contratos_ajenos_citados

        return bool(contratos_ajenos_citados(argumento or "", eps))
    except Exception:
        return False


# 30-09-2026 (aprobado por Yesid, «Plantillas SO sin soportes»). Catorce
# plantillas del banco afirman que un documento del caso está: «LA HISTORIA
# CLÍNICA… FUE EFECTIVAMENTE REMITIDA», «LA FACTURA FUE RADICADA ACOMPAÑADA DE
# LA TOTALIDAD DE LOS SOPORTES», «CONSTA EN EL INFORME ANEXO». Con la factura
# sin ningún soporte a la vista eso es justo lo que prohíbe el aviso de
# expediente vacío (`anexos_soportes.aviso_de_expediente_vacio`, regla 1), y en
# modo plantilla la IA lo copia palabra por palabra. Esta expresión encuentra
# esas catorce del banco y ninguna otra (lo comprueba una prueba), y además la
# SO-G09 («EL HUS APORTÓ LA TOTALIDAD DE LOS SOPORTES») y la SO-G03 («EL HUS
# CUENTA CON LA AUTORIZACIÓN PREVIA»), que afirman lo mismo con otras palabras,
# y desde el 01-10 la SO-G10, que lo insinúa (ver abajo).
_DOC_DEL_CASO = (
    r"(?:HISTORIA|EPICRISIS|EXPEDIENTE|SOPORTES?|FOLIO|NOTAS?|HOJA|DESCRIPCI[ÓO]N|INFORME|"
    r"REGISTRO|ORDEN|RESULTADOS?|RIPS|DOCUMENTOS?)"
)
# Lo mismo, con la palabra entera: «RESPALDADO EN EL ORDENAMIENTO JURÍDICO» no
# habla de una orden médica, ni «…POR EL REGISTRO SANITARIO» de un registro
# clínico, ni «…POR LOS DOCUMENTOS CONTRACTUALES» de un soporte del caso
# (13-10-2026).
# 13-11-2026 (batería «al límite», séptima corrida, L099): también la lectura y la
# interpretación del estudio. «EL PRESTADOR DISPONE DE LA LECTURA DEL ESTUDIO
# FIRMANDA POR EL RADIOLOGO» salió LISTO sin ningún soporte a la vista: el freno
# veía «DISPONE DEL INFORME» y no «DE LA LECTURA», que es lo que pide la causal SO0803.
_DOC_ENTERO_DEL_CASO = (
    r"(?:HISTORIAS?|EPICRISIS|EXPEDIENTES?|FOLIOS?|NOTAS?|HOJAS?|DESCRIPCI[ÓO]N|INFORMES?"
    r"|LECTURAS?|INTERPRETACI[ÓO]N(?:ES)?"
    r"|REGISTROS?(?!\s+SANITARIO)|[ÓO]RDEN(?:ES)?|RESULTADOS?|RIPS"
    r"|(?:SOPORTES?|DOCUMENTOS?)(?!\s+(?:CONTRACTUAL|PRECONTRACTUAL|DEL\s+CONTRATO|NORMATIV"
    r"|LEGAL|JUR[ÍI]DIC|TARIFARI)))\b"
)
_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA = re.compile(
    r"\b(?:REMITID[OA]S?"
    r"|INCORPORAD[OA]S?\s+EN"
    r"|DOCUMENTAD[OA]S?\s+EN"
    r"|REGISTRAD[OA]S?\s+EN"
    r"|CONSTAN?\s+EN\s+EL\s+INFORME"
    r"|RADICAD[OA]\s+ACOMPAÑAD[OA]"
    r"|(?:HISTORIA\s+CL[ÍI]NICA|ARCHIVOS)\s+APORTAD[OA]S?"
    r"|HACE\s+PARTE\s+INTEGRAL\s+DE\s+LA\s+HISTORIA"
    r"|APORT[ÓO]\s+LA\s+TOTALIDAD\s+DE\s+LOS\s+SOPORTES"
    r"|CUENTA\s+CON\s+LA\s+AUTORIZACI[ÓO]N"
    # Las formas que prohíbe el aviso de expediente vacío (revisión del 30-09):
    rf"|CONSTAN?\s+EN\s+(?:EL|LA|LOS|LAS)\s+{_DOC_DEL_CASO}"
    rf"|OBRAN?\s+EN\s+(?:EL|LA|LOS|LAS)\s+{_DOC_DEL_CASO}"
    rf"|REPOSAN?\s+EN\s+(?:EL|LA|LOS|LAS)\s+(?:{_DOC_DEL_CASO}|ARCHIVO)"
    r"|SE\s+(?:ANEXA|ADJUNTA)N?\b"
    # La SO-G10 (01-10-2026, aprobado por Yesid): «EL PRESUNTO SOPORTE FALTANTE
    # PUEDE ENCONTRARSE EN FOLIO DISTINTO… O EN OTRA SECCIÓN DEL EXPEDIENTE».
    # Con el expediente vacío insinúa un documento que nadie ha visto.
    r"|PUEDEN?\s+ENCONTRARSE\s+EN\s+[^.;]{0,40}?\b(?:FOLIOS?|SECCI[ÓO]N|EXPEDIENTE)\b"
    # 09-10-2026 (batería 71cab92a; decisión de Yesid: «NO LISTO»). Catorce
    # escritos afirmaron los soportes con formas que esta lista no veía: «LOS
    # SOPORTES … HAN SIDO INTEGRADOS / ESTÁN INTEGRADOS / SE ENCUENTRAN
    # DISPONIBLES EN EL EXPEDIENTE», «FORMAN PARTE DEL EXPEDIENTE», «EN EL
    # EXPEDIENTE INSTITUCIONAL SE ENCUENTRAN LA EPICRISIS…», «CUENTA CON LOS
    # SOPORTES», «SE ADJUNTARON LOS DOCUMENTOS».
    # 13-10-2026 (batería 9c39ebc3, N23-3 de la anterior): también dentro de otro
    # documento: «LA EPICRISIS SE ENCUENTRA INTEGRADA EN LA HISTORIA CLÍNICA».
    rf"|(?P<integrado>INTEGRAD)[OA]S?\s+(?:EN|AL?)\s+(?:(?:EL|LA|LOS|LAS)\s+)?{_DOC_ENTERO_DEL_CASO}"
    # 13-10-2026 (batería 9c39ebc3, N13-1; antes N13-3): «EL SERVICIO… SE ENCUENTRA
    # RESPALDADO POR LOS DOCUMENTOS REQUERIDOS», «…RESPALDADO POR LA HISTORIA
    # CLÍNICA INSTITUCIONAL». Solo documentos del caso: «RESPALDADAS POR LA
    # NORMATIVA VIGENTE» (N04-2) no habla de un soporte.
    # 13-10-2026 (revisión en contra de la batería 9c39ebc3, R2-05): también
    # «EL VALOR OBJETADO… SE ENCUENTRA FUNDAMENTADO EN LOS SOPORTES LEGÍTIMOS DEL
    # EXPEDIENTE, INCLUYENDO LA HISTORIA CLÍNICA…» (b941 N14-2), que salía LISTO
    # con el expediente vacío. «FUNDAMENTADO EN LA NORMATIVA / EN EL CONTRATO /
    # EN LA TARIFA» no es un documento del caso y no cuenta. Lo que dice la norma
    # o la entidad con estas palabras lo aparta `donde_afirma_soportes` (R2-02).
    r"|(?P<participio>RESPALDAD|SOPORTAD|FUNDAMENTAD)[OA]S?\s+(?:POR|CON|EN)\s+(?:EL|LA|LOS|LAS)\s+"
    rf"{_DOC_ENTERO_DEL_CASO}"
    # 09-10-2026 (batería 1775d4c6): también sin «disponibles»: «LOS SOPORTES
    # REQUERIDOS SE ENCUENTRAN EN EL EXPEDIENTE INSTITUCIONAL» (N08-3) y «…Y SE
    # ENCUENTRA EN EL EXPEDIENTE INSTITUCIONAL» (N24-2) salieron LISTO.
    r"|(?:SE\s+ENCUENTRAN?|EST[ÁA]N?)\s+(?:(?:COMPLETAMENTE|DEBIDAMENTE)\s+)?"
    r"(?:(?:DISPONIBLES|PRESENTES)\s+)?EN\s+EL\s+EXPEDIENTE"
    r"|DISPONIBLES\s+EN\s+EL\s+EXPEDIENTE"
    r"|FORMAN?\s+PARTE\s+DEL\s+EXPEDIENTE"
    r"|EN\s+EL\s+EXPEDIENTE(?:\s+INSTITUCIONAL)?\s+(?:SE\s+ENCUENTRAN?|OBRAN?|REPOSAN?|CONSTAN?)\b"
    # 09-10-2026: con palabras en medio, como el ejemplo SO del banco del prompt:
    # «EN EL EXPEDIENTE ENVIADO Y AVALADO MEDIANTE EL CÓDIGO ÚNICO DE VALIDACIÓN
    # (CUV) SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO». Un «NO» en medio lo
    # vuelve una negación, y no cuenta.
    r"|EN\s+EL\s+EXPEDIENTE\b(?:(?!\b(?:NO|SIN|NI|SI)\b)[^.;]){1,80}?"
    rf"\b(?:SE\s+ENCUENTRAN?|OBRAN?|REPOSAN?|CONSTAN?)\s+(?:LA\s+TOTALIDAD|(?:EL|LA|LOS|LAS)\s+"
    rf"{_DOC_DEL_CASO})"
    r"|(?:COMPENDIO|CONJUNTO|ACERVO)\s+DOCUMENTAL\s+APORTAD[OA]"
    r"|CUENTA\s+CON\s+(?:LOS|LA\s+TOTALIDAD\s+DE\s+LOS)\s+SOPORTES"
    # «…CUENTA CON LA EPICRISIS Y EL CONJUNTO DE DOCUMENTOS REQUERIDOS EN EL
    # EXPEDIENTE» (N24-1, sin segundo intento porque nada la veía).
    # Solo documentos clínicos: «CUENTA CON EL REGISTRO SANITARIO INVIMA» o «CON
    # EL SOPORTE CONTRACTUAL» no hablan de un soporte del caso (revisión del 09-10).
    # 12-11-2026 (batería «al límite», tercera corrida, L087): «EL ESTUDIO CUENTA CON
    # INFORME DE INTERPRETACIÓN FIRMANDO POR EL RADIOLOGO, EL CUAL PUEDE SER
    # ENTREGADO A SOLICITUD» salió LISTO sin ningún soporte a la vista: el artículo
    # era obligatorio. Ahora es opcional, y vale también «UN», «UNA», «SU» y «SUS».
    r"|CUENTA\s+CON\s+(?:(?:EL|LA|LOS|LAS|UN|UNA|SU|SUS)\s+)?(?:HISTORIA\s+CL[ÍI]NICA"
    r"|EPICRISIS|NOTAS?\s+DE"
    r"|HOJA\s+DE|DESCRIPCI[ÓO]N\s+QUIR|INFORME|[ÓO]RDEN(?:ES)?\s+M[ÉE]DICA|RESULTADOS?\s+DE"
    r"|LECTURA|RIPS|DOCUMENTOS?\s+(?:REQUERIDOS|SOPORTE|DEL\s+CASO)"
    # 13-11-2026 (sexta corrida de la batería «al límite»): «…FUE REALIZADO Y CUENTA
    # CON INTERPRETACIÓN FIRMANDA POR EL RADIOLOGO» (L099) y «EL HOSPITAL CUENTA CON
    # LA DOCUMENTACIÓN REQUERIDA QUE AVALA LA PRESTACIÓN» (L086, sección FA). Solo la
    # documentación del caso: «…CON LA DOCUMENTACIÓN CONTRACTUAL» no entra.
    r"|INTERPRETACI[ÓO]N"
    r"|DOCUMENTACI[ÓO]N\s+(?:REQUERIDA|SOPORTE|COMPLETA|NECESARIA|PERTINENTE|EXIGIDA"
    r"|CL[ÍI]NICA)"
    # 13-11-2026 (octava corrida, L087, sección de soportes): «…DADO QUE EL ESTUDIO DE
    # IMAGEN SE REALIZÓ Y SE CUENTA CON LA FIRMA DEL RADIOLOGO, LA QUE PUEDE SER
    # PROVEÍDA A SOLICITUD». La firma es la de la lectura que pide la causal SO0803.
    r"|FIRMA\s+DE(?:L|\s+LA)\s+(?:RADI[ÓO]LOG[OA]|ESPECIALISTA|M[ÉE]DIC[OA]|PROFESIONAL"
    r"|LECTOR|PAT[ÓO]LOG[OA]|BACTERI[ÓO]LOG[OA]))"
    # 28-10-2026 (batería del 28-10, N24-1 y N24-3, calificados no radicables; Yesid:
    # «dale, haz la tanda de la batería»): «EL HOSPITAL DISPONE DEL INFORME» y
    # «DISPONE DE LA DOCUMENTACIÓN REQUERIDA EN SUS SISTEMAS» salían LISTO sin
    # ningún soporte a la vista. «LA NORMA DISPONE QUE…» no lleva «DE» y no cuenta.
    rf"|DISPONE\s+DE(?:L|\s+(?:EL|LA|LOS|LAS))?\s+(?:{_DOC_ENTERO_DEL_CASO}|DOCUMENTACI[ÓO]N)"
    # 12-11-2026 (batería «al límite», las tres corridas: L050, L087 y L089). A la
    # glosa «NO SE ADJUNTA LA LECTURA DEL ESTUDIO FIRMADA POR EL RADIÓLOGO» la IA
    # contesta «…DADO QUE EL ESTUDIO FUE REALIZADO Y LA INTERPRETACIÓN FIRMADA POR EL
    # RADIÓLOGO», sin ningún documento a la vista, y salía LISTO. Ofrecerla («EL
    # HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO FIRMADA…»)
    # sigue siendo la salida aprobada y no entra: no lleva «FUE REALIZADO Y».
    # 13-11-2026 (quinta corrida, L088, sección de soportes): «…DADO QUE EL ESTUDIO
    # DOPPLER FUE REALIZADO Y SU INFORME PERTENECE A LA HISTORIA CLÍNICA». La misma
    # afirmación, con «informe» y con «pertenece a».
    r"|FUE(?:RON)?\s+(?:\w+MENTE\s+)?REALIZAD[OA]S?\s+Y\s+(?:LA|SU|EL)\s+"
    r"(?:INTERPRETACI[ÓO]N|LECTURA|INFORME|REPORTE|RESULTADO)\s+"
    r"(?:(?:FUE\s+)?FIRMAD[OA]|PERTENECE\s+A|(?:HACE|FORMA)\s+PARTE\s+DE"
    r"|(?:REPOSA|OBRA|CONSTA)\s+EN)"
    # 13-11-2026 (cuarta corrida, L089, sección de soportes): «…Y EL HOSPITAL HA
    # PRESENTADO LA DOCUMENTACIÓN REQUERIDA SEGÚN LO ESTABLECIDO EN LA NORMATIVA».
    # Es «SE APORTARON» (abajo) con sujeto: quien lo dice de sí mismo es el hospital.
    # 17-11-2026 (novena corrida, L086, sección de soportes; antes en la primera,
    # L098): «…DADO QUE EL HOSPITAL HA PROPORCIONADO LA LECTURA DEL ESTUDIO FIRMADA
    # POR EL RADIOLOGO SEGÚN LO REQUERIDO». También «proporcionar» y «suministrar»,
    # y la lectura, el informe o cualquier otro documento del caso.
    r"|(?:HOSPITAL|HUS|PRESTADOR|IPS)\s+(?:YA\s+)?(?:HA\s+(?:PRESENTADO|APORTADO|ENTREGADO"
    r"|REMITIDO|ALLEGADO|RADICADO|PROPORCIONADO|SUMINISTRADO)|PRESENT[ÓO]|APORT[ÓO]"
    r"|ENTREG[ÓO]|ALLEG[ÓO]|PROPORCION[ÓO]|SUMINISTR[ÓO])\s+"
    r"(?:(?:LA|LOS|TODA\s+LA|TODOS\s+LOS)\s+(?:DOCUMENTACI[ÓO]N|SOPORTES|DOCUMENTOS)\b"
    rf"|(?:EL|LA|LOS|LAS)\s+{_DOC_ENTERO_DEL_CASO})"
    r"|SE\s+(?:ANEXARON|ADJUNTARON|APORTARON|ALLEGARON)\b"
    # 13-11-2026 (quinta corrida, L089, sección de soportes): «…Y SE ENTREGÓ EL
    # INFORME FIRMANDO POR EL RADIOLOGO», sin ningún soporte a la vista. Solo con
    # un documento del caso detrás: «SE ENTREGÓ EL MEDICAMENTO» no habla de un
    # soporte.
    r"|SE\s+(?:ENTREG[ÓO]|ENTREGARON|REMITI[ÓO]|REMITIERON|APORT[ÓO]|ALLEG[ÓO]|ADJUNT[ÓO]"
    rf"|ANEX[ÓO]|RADIC[ÓO])\s+(?:EL|LA|LOS|LAS)\s+{_DOC_ENTERO_DEL_CASO}"
    # 13-11-2026 (sexta corrida de la batería «al límite»). Cinco formas más de decir,
    # sin ningún soporte a la vista, que el documento está:
    # - «LOS SOPORTES REQUERIDOS DEBEN SER LOS DEFINIDOS POR EL MANUAL ÚNICO, LOS
    #   CUALES HAN SIDO PRESENTADOS EN EL EXPEDIENTE» (L088, sección de soportes);
    r"|(?:HAN?|HAB[ÍI]AN?)\s+SIDO\s+(?:PRESENTAD|APORTAD|ALLEGAD|RADICAD|ENTREGAD|REMITID"
    r"|INCORPORAD|ADJUNTAD|ANEXAD)[OA]S?\s+(?:EN|CON|AL?)\s+(?:EL\s+|LA\s+)?"
    r"(?:EXPEDIENTE|RADICACI[ÓO]N)\b"
    # - «SE REAFIRMA QUE LOS SOPORTES REQUERIDOS HAN SIDO GENERADOS Y PUEDEN SER
    #   ENTREGADOS» (L099). Un «NO» en medio lo vuelve una negación;
    r"|\b(?:SOPORTES?|DOCUMENTOS?|DOCUMENTACI[ÓO]N|REGISTROS?)\s+(?:(?!NO\b)\w+\s+){0,2}?"
    r"(?:HAN?|HAB[ÍI]AN?)\s+SIDO\s+(?:GENERAD|ELABORAD|EXPEDID|EMITID|PRODUCID"
    r"|DILIGENCIAD)[OA]S?\b"
    #   13-11-2026 (octava corrida, L089, sección de soportes): «…DADO QUE EL ESTUDIO
    #   RADIOLÓGICO SE REALIZÓ Y SU INFORME FUE GENERADO CONFORME A LOS REQUISITOS
    #   TÉCNICOS Y SE ENCUENTRA DISPONIBLE». La misma, con «FUE» y con la lectura del
    #   estudio. El informe de la auditoría o de la glosa no es un soporte del caso;
    r"|\b(?:INFORMES?|LECTURAS?|INTERPRETACI[ÓO]N(?:ES)?)\s+"
    r"(?:(?!NO\b|AUDITOR|GLOSA)\w+\s+){0,2}?(?:FUE(?:RON)?|(?:HAN?|HAB[ÍI]AN?)\s+SIDO)\s+"
    r"(?:GENERAD|ELABORAD|EXPEDID|EMITID|PRODUCID|DILIGENCIAD)[OA]S?\b"
    # - «EL ESTUDIO FUE REALIZADO Y FIRMADO POR EL RADIOLOGO RESPONSABLE, Y EL INFORME
    #   DE LECTURA SE ENCUENTRA DISPONIBLE» (L087, sección de soportes): las dos
    #   mitades. Ofrecerlo («EL HOSPITAL PONE A DISPOSICIÓN…») no entra;
    #   17-11-2026 (novena corrida, sección de soportes): «…EL CUAL FUE GENERADO Y
    #   FIRMADO POR EL RADIOLOGO» (L088), con «generado» en lugar de «realizado»; y
    #   «…DEBE CONTAR CON LA FIRMA DEL RADIOLOGO, LA CUAL SE ENCUENTRA DISPONIBLE»
    #   (L087), con la firma;
    r"|FUE(?:RON)?\s+(?:\w+MENTE\s+)?(?:REALIZAD|GENERAD|ELABORAD|EMITID|EXPEDID|PRODUCID)"
    r"[OA]S?\s+Y\s+FIRMAD[OA]S?\s+POR\b"
    r"|\b(?:INFORME|LECTURA|INTERPRETACI[ÓO]N|REPORTE|EPICRISIS|HISTORIA\s+CL[ÍI]NICA"
    r"|SOPORTES?|DOCUMENTOS?|DOCUMENTACI[ÓO]N|FIRMA)\b(?:(?!\b(?:NO|SIN|NI|SI)\b)[^.;]){0,30}?"
    r"\bSE\s+ENCUENTRAN?\s+DISPONIBLES?\b"
    # - «SE REAFIRMA QUE EL HOSPITAL CUMPLIÓ CON LOS REQUISITOS DE DOCUMENTACIÓN» (L002).
    # 13-11-2026 (octava corrida): también «HA CUMPLIDO», y con algo delante: «SE
    # REAFIRMA QUE EL HOSPITAL HA CUMPLIDO CON LA FACTURACIÓN ELECTRÓNICA Y LOS
    # REQUISITOS DE LOS SOPORTES» (L088, sección de cantidades); y con la
    # documentación misma: «DADO QUE EL PRESTADOR HA CUMPLIDO CON LA DOCUMENTACIÓN
    # REQUERIDA» (L099).
    r"|CUMPL(?:I[ÓO]|E|EN|IDO)\s+CON\s+(?:[^.;,]{0,50}?\s+Y\s+)?(?:(?:LOS|TODOS\s+LOS)\s+)?"
    r"REQUISITOS\s+(?:DE\s+(?:LA\s+|LOS\s+)?)?(?:DOCUMENTACI[ÓO]N|SOPORTES?|DOCUMENTALES)\b"
    r"|CUMPL(?:I[ÓO]|E|EN|IDO)\s+CON\s+(?:(?:LA|TODA\s+LA)\s+)?DOCUMENTACI[ÓO]N\s+"
    r"(?:REQUERIDA|EXIGIDA|NECESARIA|COMPLETA|SOPORTE|PERTINENTE)\b"
    # 13-11-2026 (séptima corrida, L086, sección de soportes): «DADO QUE EL HOSPITAL
    # HA CUMPLIDO CON LA OBLIGACIÓN DE PRESENTAR LOS DOCUMENTOS REQUERIDOS».
    r"|CUMPL(?:I[ÓO]|E|EN|IDO)\s+CON\s+(?:LA\s+|EL\s+|SU\s+)?(?:OBLIGACI[ÓO]N|DEBER|CARGA)\s+DE\s+"
    r"(?:PRESENTAR|APORTAR|ALLEGAR|ENTREGAR|RADICAR|REMITIR|ADJUNTAR|ANEXAR)\s+"
    r"(?:LA|LOS|TODA\s+LA|TODOS\s+LOS)\s+(?:DOCUMENTACI[ÓO]N|SOPORTES|DOCUMENTOS)\b)",
    re.IGNORECASE,
)
# Lo que niega o lo que pide la entidad no es afirmarlo: «LOS SOPORTES NO SE
# ENCUENTRAN EN EL EXPEDIENTE», «FALTAN DOCUMENTOS…». Se mira solo dentro de la
# misma frase (09-10-2026).
_RE_NIEGA_EL_DOCUMENTO = re.compile(r"\b(?:NO|SIN|NI|FALTAN?|AUSENCIA)\b", re.IGNORECASE)
# Lo que se pone como condición tampoco: «EL HOSPITAL VERIFICARÁ SI EL REGISTRO
# DEL SERVICIO ESTÁ EN EL EXPEDIENTE», «SI LA EPICRISIS SE ENCUENTRA EN EL
# EXPEDIENTE, LA REMITIRÁ» (revisión del 09-10: es la fórmula aprobada para el
# cobro doble y las cantidades, y el freno la tomaba por afirmación).
_RE_ES_UNA_CONDICION = re.compile(r"\b(?:SI|EN\s+CASO\s+DE\s+QUE)\b", re.IGNORECASE)
# Lo que usa esas palabras sin hablar de un documento del caso: el paciente
# remitido desde otra institución, o algo incorporado en un anexo tarifario,
# una resolución o el contrato.
_RE_NO_ES_UN_DOCUMENTO = re.compile(
    r"^(?:REMITID[OA]S?\s+(?:DESDE|DE|POR|A)\b"
    r"|(?:INCORPORAD|REGISTRAD|DOCUMENTAD)[OA]S?\s+EN\s+(?:EL|LA)\s+"
    # 09-10-2026: «REGISTRADO EN LA FACTURA HUS…» es la factura glosada, no un
    # soporte (N22-1 de la batería 71cab92a).
    r"(?:ANEXO|RESOLUCI|CONTRATO|MANUAL|TARIFARIO|CAT[ÁA]LOGO|FACTURA))",
    re.IGNORECASE,
)
# 13-10-2026 (revisión en contra de la batería 9c39ebc3, R2-02). Con las palabras
# del participio (RESPALDADO, SOPORTADO, FUNDAMENTADO) también se dice lo que exige
# la norma y lo que alega la entidad, y eso no es afirmar que el documento está:
# «TODA ESTANCIA FACTURADA DEBE ESTAR RESPALDADA POR LA EPICRISIS, Y EL HOSPITAL
# OFRECE LA EPICRISIS…» (ofrecer el documento por su nombre es la salida aprobada
# el 30-09), «LA ENTIDAD SOSTIENE QUE LA ESTANCIA, SOPORTADA EN LA EPICRISIS, SOLO
# DURÓ TRES DÍAS», «LA OBJECIÓN DE LA ENTIDAD, SOPORTADA EN LA EPICRISIS, ALEGA…».
# Solo se mira en esa forma: las demás se calibraron con el banco y las baterías
# (30-09 y 09-10) y no se tocan.
# Lo que exige la norma, pegado al participio: «DEBE ESTAR (DEBIDAMENTE) …».
_RE_LO_EXIGE_LA_NORMA = re.compile(
    r"\b(?:DEB(?:E|EN|ER[ÁA]N?|ER[ÍI]AN?)|TIENEN?\s+QUE|HAN?\s+DE)\s+(?:ESTAR|SER)"
    r"(?:\s+\w+MENTE)?(?:\s+\w+\s+[YEO])?\s*$",
    re.IGNORECASE,
)
_QUIEN_OBJETA = r"(?:ENTIDAD|EPS|ERP|AUDITOR[ÍI]A|ASEGURADORA)"
# Lo que dice la entidad: «LA ENTIDAD SOSTIENE QUE…», «SEGÚN LA EPS…», «LA
# AFIRMACIÓN DE LA AUDITORÍA DE QUE…» (el molde del encabezado de Groq).
_RE_LO_DICE_LA_ENTIDAD = re.compile(
    rf"\bSEG[ÚU]N\s+(?:LA\s+|EL\s+)?{_QUIEN_OBJETA}\b"
    rf"|\b{_QUIEN_OBJETA}\b(?:\s+\w+){{0,3}}?\s+(?:SOSTIENE|AFIRMA|ALEGA|SE[ÑN]ALA|ARGUMENTA"
    r"|MANIFIESTA|INDICA|CONSIDERA|ADUCE|PLANTEA|AFIRM[ÓO]|ALEG[ÓO]|SE[ÑN]AL[ÓO]|ARGUMENT[ÓO]"
    r"|MANIFEST[ÓO]|INDIC[ÓO]|ADUJO|PLANTE[ÓO])\b"
    rf"|\b(?:AFIRMACI[ÓO]N|OBJECI[ÓO]N|OBSERVACI[ÓO]N|GLOSA)\s+DE\s+LA\s+{_QUIEN_OBJETA}\s+DE\s+QUE\b",
    re.IGNORECASE,
)
# La objeción misma es lo que va soportado: «LA OBJECIÓN DE LA ENTIDAD, SOPORTADA EN…».
_RE_LA_OBJECION_PEGADA = re.compile(
    rf"\b(?:OBJECI[ÓO]N|GLOSA|OBSERVACI[ÓO]N|AFIRMACI[ÓO]N)(?:\s+DE\s+LA\s+{_QUIEN_OBJETA})?"
    r"\s*,?\s*(?:(?:QUE\s+)?(?:EST[ÁA]|ES|FUE|SE\s+ENCUENTRA)\s+)?$",
    re.IGNORECASE,
)
# Desde aquí vuelve a hablar el hospital: «…, PERO / DADO QUE / YA QUE…», «…NO SE
# AJUSTA…», «EL HOSPITAL…».
# 14-10-2026 (batería b5dd0fd1, SM-10): y «, CUANDO» y «SIENDO QUE»: «LA EPS SEÑALA
# QUE FALTA LA EPICRISIS, CUANDO EL SERVICIO ESTÁ RESPALDADO POR LA HISTORIA
# CLÍNICA» es el hospital afirmando, y salía libre como si lo dijera la entidad.
# Revisión en contra (R-07): «CUANDO» solo después de coma, que es cuando el
# hospital le contesta a la entidad. Sin coma es la condición que pone la
# entidad: «LA EPS ALEGA QUE LA ESTANCIA SOLO SE RECONOCE CUANDO ESTÁ RESPALDADA
# POR LA EPICRISIS» es lo que dice ella, y quedaba NO LISTO.
_RE_VUELVE_EL_HOSPITAL = re.compile(
    r"\b(?:PERO|SIN\s+EMBARGO|NO\s+OBSTANTE|EMPERO|EN\s+CAMBIO|MIENTRAS\s+QUE|DADO\s+QUE"
    r"|PUESTO\s+QUE|YA\s+QUE|PORQUE|TODA\s+VEZ\s+QUE|PUES|NO\s+SE\s+AJUSTA|EL\s+HOSPITAL"
    r"|ESE\s+HUS|EL\s+HUS|SIENDO\s+QUE)\b"
    r"|,\s*CUANDO\b",
    re.IGNORECASE,
)
# 14-10-2026 (revisión en contra de la batería b5dd0fd1, R-03). Lo que dice la
# entidad cuando el escrito repite su objeción con el porqué: «LA AUDITORÍA OBJETA
# DOS DÍAS PORQUE, SEGÚN LA EPICRISIS, EL EGRESO FUE AL TERCER DÍA», «LA EPS GLOSA
# LA ESTANCIA PORQUE…», «LA GLOSA SE FUNDA EN QUE…». Ese «PORQUE» es de la
# entidad, no el hospital que vuelve a hablar (MG-03: lo que repite la glosa no
# cuenta). «QUE» solo pegado al verbo («ALEGA QUE», «SE FUNDA EN QUE»): en «LA EPS
# OBJETA EL SERVICIO QUE ESTÁ RESPALDADO POR…» el que habla es el hospital.
_RE_LA_ENTIDAD_OBJETA_PORQUE = re.compile(
    rf"\b(?:{_QUIEN_OBJETA}|GLOSA|OBJECI[ÓO]N)\b(?:\s+[^\s,;:.]+){{0,3}}?\s+"
    r"(?:OBJETA|OBJET[ÓO]|GLOSA|GLOS[ÓO]|SE\s+FUNDA(?:MENTA)?|SE\s+BASA|SE\s+SUSTENTA"
    r"|ARGUMENTA|ALEGA|ADUCE|DEVUELVE|DESCUENTA|ALEGANDO|ARGUMENTANDO|ADUCIENDO|SOSTENIENDO"
    r"|SE[ÑN]ALANDO|INDICANDO)\b"
    # Entre el verbo y el porqué, lo objetado: palabras sueltas, y la cifra con
    # sus puntos de miles («OBJETA $ 52.000, DADO QUE…»).
    r"(?:\s*,?\s*(?:EN\s+)?QUE\b"
    r"|(?:\s+(?:[^\s,;:.]|\.(?=\d))+){0,6}?\s*,?\s*(?:PORQUE|YA\s+QUE|DADO\s+QUE"
    r"|PUESTO\s+QUE|TODA\s+VEZ\s+QUE)\b)",
    re.IGNORECASE,
)


def _lo_dice_la_norma_o_la_entidad(texto: str, inicio: int) -> bool:
    """¿Lo que empieza en `inicio` es lo que exige la norma o lo que dice la
    entidad, y no lo que afirma el hospital? Se mira la misma oración."""
    oracion = re.split(r"[.;:](?=\s)", texto[:inicio])[-1]
    if _RE_LO_EXIGE_LA_NORMA.search(oracion) or _RE_LA_OBJECION_PEGADA.search(oracion):
        return True
    tramo = oracion
    for m in _RE_VUELVE_EL_HOSPITAL.finditer(oracion):
        tramo = oracion[m.end() :]
    if _RE_LO_DICE_LA_ENTIDAD.search(tramo):
        return True
    # La objeción repetida con su porqué (R-03): de la entidad, si después del
    # «PORQUE» no vuelve a hablar el hospital.
    ultima = None
    for ultima in _RE_LA_ENTIDAD_OBJETA_PORQUE.finditer(oracion):
        pass
    return bool(ultima) and not _RE_VUELVE_EL_HOSPITAL.search(oracion[ultima.end() :])


def donde_afirma_soportes(argumento: str | None, desde: int = 0) -> "re.Match[str] | None":
    """Dónde afirma el texto que un documento del caso está, se remitió o consta.

    La primera coincidencia a partir de `desde`, o None. 13-10-2026 (batería
    9c39ebc3, N08-1): el aviso «AFIRMA SIN PROBAR» citaba el comienzo de la
    frase, y lo que afirmaba iba al final; con la posición se cita ese pedazo.
    Lo de delante (la negación, la condición) se mira en el texto entero.
    """
    texto = argumento or ""
    for m in _RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA.finditer(texto, desde):
        if _RE_NO_ES_UN_DOCUMENTO.match(texto[m.start() : m.start() + 60]):
            continue
        delante = texto[max(0, m.start() - 25) : m.start()].rsplit(".", 1)[-1]
        if _RE_NIEGA_EL_DOCUMENTO.search(delante):
            continue
        condicion = re.split(r"[.;:]", texto[max(0, m.start() - 50) : m.start()])[-1]
        if _RE_ES_UNA_CONDICION.search(condicion):
            continue
        # RESPALDADO / SOPORTADO / FUNDAMENTADO dicho de la norma o de la entidad
        # (revisión en contra de la batería 9c39ebc3, 13-10-2026).
        if m.group("participio") and _lo_dice_la_norma_o_la_entidad(texto, m.start()):
            continue
        # 14-10-2026 (batería b5dd0fd1, SM-10): «LOS DOCUMENTOS DEBEN ESTAR
        # INTEGRADOS EN LA HISTORIA CLÍNICA» es lo que exige la norma (MG-03), no
        # el hospital diciendo que están. En esta forma solo se aparta lo que
        # exige la norma: lo que dice la entidad no, porque «INTEGRADO» es la
        # forma con que más afirmaciones reales se han frenado.
        if m.group("integrado") and _RE_LO_EXIGE_LA_NORMA.search(
            re.split(r"[.;:](?=\s)", texto[: m.start()])[-1]
        ):
            continue
        return m
    return None


def afirma_soportes(argumento: str | None) -> bool:
    """¿El texto afirma que un documento del caso está, se remitió o consta?"""
    return donde_afirma_soportes(argumento) is not None


def afirma_lo_que_dice_un_documento(argumento: str | None) -> bool:
    """¿El texto dice qué contiene un documento clínico («LAS NOTAS DE EVOLUCIÓN
    DIARIA DEMUESTRAN…»)? La misma prueba del freno de hechos clínicos sin
    soportes (`glosa_service.donde_afirma_hechos_clinicos`), para apartar los
    ejemplos que la IA imitaría sin tener el documento (14-10-2026, batería
    b5dd0fd1, SM-03)."""
    try:
        from app.services.glosa_service import donde_afirma_hechos_clinicos
    except Exception:  # noqa: BLE001 — sin el motor no se aparta nada
        return False
    return donde_afirma_hechos_clinicos(argumento or "") is not None


# 30-09-2026 (aprobado por Yesid, «Plantilla FA según la objeción»). Las diez
# plantillas FA del banco hablan de la forma de la factura (la FA-G01, «PRESUNTOS
# DEFECTOS FORMALES EN LA FACTURACIÓN… ARTÍCULO 617 DEL ESTATUTO TRIBUTARIO»), la
# radicación, los RIPS, los términos o el debido proceso. Ninguna contesta lo que
# casi siempre objeta una glosa FA según el Manual Único: una diferencia de
# cantidades, un servicio incluido en otro, un cobro doble. En la batería, nueve
# escritos de B11, B14, B18 y B19 salieron con la FA-G01 palabra por palabra
# contestando «SE FACTURAN 10 AMPOLLAS, LA HOJA REGISTRA 6». En esas objeciones
# no se sirve el banco FA: la IA contesta con la estructura del módulo FA.
_RE_OBJETA_CANTIDADES_O_COBRO = re.compile(
    # «CANTIDAD: 1», un campo de la tabla, no es una objeción de cantidades.
    r"\bCANTIDAD(?:ES)?\b(?!\s*:\s*\d)"
    r"|\bSE\s+FACTURA(?:N|RON)?\s+\d+"
    r"|\bMISM[OA]\s+(?:D[IÍ]A|HORA)\b"
    r"|\bDOS\s+VECES\b|\bCOBRO\s+DOBLE\b|\bDOBLE\s+(?:COBRO|FACTURACI)"
    r"|\bDUPLICAD|\bDUPLICIDAD\b|\bYA\s+(?:COBRAD|FACTURAD|PAGAD)"
    r"|\bINCLUID[OA]S?\s+(?:EN|DENTRO\s+DE)\s+(?:EL|LA|LOS|LAS)\s+(?:ESTANCIA|PAQUETE|"
    r"HONORARIOS|VALOR|TARIFA|PROCEDIMIENTO|CONSULTA|SERVICIO|DERECHOS|OBSERVACI)",
    re.IGNORECASE,
)
_RE_OBJETA_LA_FORMA = re.compile(
    r"\bCUFE\b|\bCUV\b|\bDIAN\b|FACTURA\s+ELECTR[ÓO]NICA|REQUISITOS\s+DE\s+LA\s+FACTURA"
    r"|\bRIPS\b|RADICACI[ÓO]N|\bRADICAD[OA]|\bNOTIFICAD[OA]|\bT[ÉE]RMINOS?\b|EXTEMPOR",
    re.IGNORECASE,
)


def objecion_fa_que_no_es_de_forma(codigo: str | None, texto_glosa: str | None) -> bool:
    """¿Es una glosa FA de cantidades, de un servicio incluido en otro o de cobro doble?

    Primero lo que dice la entidad: si habla de cantidades, del mismo día o de
    un cobro doble, es eso aunque nombre el RIPS de paso. Si habla de la forma
    de la factura (CUFE, DIAN, RIPS, radicación), la plantilla sí es la suya.
    Si el texto no dice ninguna de las dos, manda el Manual Único: las
    subcausales FA son, casi todas, «el cargo presenta diferencias con las
    cantidades facturadas» o «INCLUIDAS en…».
    """
    cod = str(codigo or "").strip().upper()
    texto = str(texto_glosa or "")
    # Sin el texto de la glosa no se sabe qué objeta la entidad: como antes.
    if not cod.startswith("FA") or not texto.strip():
        return False
    if _RE_OBJETA_CANTIDADES_O_COBRO.search(texto):
        return True
    if _RE_OBJETA_LA_FORMA.search(texto):
        return False
    try:
        from app.services.catalogo_glosas import obtener_concepto

        concepto = obtener_concepto(cod) or ""
    except Exception:  # noqa: BLE001 — sin catálogo, como antes
        return False
    return bool(
        re.search(
            r"CANTIDADES\s+FACTURADAS|INCLUID|DOBLE\s+FACTURACI|YA\s+(?:COBRAD|FACTURAD|PAGAD)",
            concepto,
            re.IGNORECASE,
        )
    )


# 13-10-2026 (batería 9c39ebc3, hallazgo BB-1). El banco TA se servía por familia
# y nada más, y en modo plantilla la IA lo copia palabra por palabra: a una
# radiografía (N22) le llegó la TA-G07, «DIFERENCIA EN VALOR DE PAQUETE
# QUIRÚRGICO»; a una consulta y a una resonancia (N16, N17), la TA-G05,
# «PRETENSIÓN DE APLICAR ESQUEMA SOAT… ALTA COMPLEJIDAD, NEUROCIRUGÍA», cuando la
# entidad ni nombra el SOAT; y a un mayor valor cobrado (N06), la TA-G06,
# «VIGENCIA TARIFARIA… IRRETROACTIVIDAD». Las plantillas de esta tabla contestan
# algo concreto y solo se sirven si la glosa habla de eso: su texto o la
# subcausal del Manual Único (`catalogo_glosas`), y cada expresión de la tupla
# tiene que estar. Cada condición sale de lo que la plantilla misma dice (título,
# texto o notas, citados al lado); una prueba lo comprueba. La TA-G01 y la TA-G02
# no están: sirven para cualquier diferencia de tarifa, y las siguen cuidando los
# frenos del contrato y de la tarifa sin cifras. Va aquí y no en el JSON del banco
# porque la base del PC no tiene esa columna y la siembra solo crea las filas que
# faltan.
_NO_HAY_ACUERDO = (
    r"\bSIN\s+(?:ACUERDO|CONTRATO|PACTO)\b"
    r"|\b(?:AUSENCIA|FALTA|INEXISTENCIA)\s+DE\s+(?:UN\s+)?(?:ACUERDO|CONTRATO|PACTO)\b"
    r"|\bNO\s+(?:HAY|EXISTE|TIENE|CUENTA\s+CON)\s+(?:UN\s+)?(?:ACUERDO|CONTRATO|PACTO)\b"
)
_LA_PLANTILLA_APLICA_SI: dict[str, tuple[str, ...]] = {
    # «…DIFERENCIA EN VALOR DE MATERIAL DE OSTEOSÍNTESIS, ÓRTESIS O PRÓTESIS»; título
    # «…MATERIAL DE OSTEOSÍNTESIS (MAOS)». FMO: los códigos de osteosíntesis del
    # hospital (DS-10 y DS-12 de docs/DECISIONES_DEL_AUDITOR.md).
    "TA-G03": (r"OSTEOS[ÍI]NTESIS|\bMAOS\b|\b[ÓO]RTESIS\b|\bPR[ÓO]TESIS\b|\bFMO",),
    # «…DIFERENCIA EN VALOR DE MEDICAMENTOS, DISPOSITIVOS MÉDICOS O INSUMOS
    # REGULADOS… CNPMD… SISMED». Subcausales TA0601 y TA0701. FMQ: los códigos de
    # insumos del hospital (DS-10).
    "TA-G04": (
        r"MEDICAMENT|DISPOSITIVOS?\s+M[ÉE]DICOS?|\bINSUMOS?\b|\bAPME\b|\bCNPMD\b|\bSISMED\b|\bFMQ",
    ),
    # «…POR CONCEPTO DE PRETENSIÓN DE APLICAR ESQUEMA SOAT A ÍTEM QUE CUENTA CON
    # TARIFA INSTITUCIONAL HUS»: la entidad tiene que estar aplicando el SOAT. Lo
    # del art. 87 en el Dispensario va aparte (`_el_articulo_87_no_va`).
    "TA-G05": (r"\bSOAT",),
    # «…PRESUNTA APLICACIÓN DE TARIFA INDEBIDA O DESACTUALIZADA… CUALQUIER
    # MODIFICACIÓN POSTERIOR DEL TARIFARIO NO PUEDE APLICARSE RETROACTIVAMENTE»;
    # título «VIGENCIA TARIFARIA… PRECEDE AJUSTE». «PARA LA FECHA DE PRESTACIÓN»
    # no cuenta: lo dice todo mayor valor cobrado de FAMISANAR (N05 a N07).
    "TA-G06": (
        r"DESACTUALIZAD|RETROACTIV|\bVIGENCIA\s+(?:TARIFARIA|ANTERIOR|DE\s+LA\s+TARIFA)"
        r"|\bTARIFAS?\s+(?:NO\s+VIGENTES?|VENCIDAS?|ANTERIOR(?:ES)?|DEL\s+A[ÑN]O\s+ANTERIOR)"
        r"|\b(?:AJUSTES?|INCREMENTOS?|REAJUSTES?|ACTUALIZACI[ÓO]N|MODIFICACI[ÓO]N)\s+"
        r"(?:DE\s+(?:LAS?\s+|LOS\s+)?|DEL\s+)?TARIF",
    ),
    # «…DIFERENCIA EN VALOR DE PAQUETE QUIRÚRGICO O DESCONOCIMIENTO DE LA INCLUSIÓN
    # DE CUPS DENTRO DEL PAQUETE». Subcausal TA0901 («…paquete/capitación/global»).
    "TA-G07": (r"\bPAQUETES?\b",),
    # «…PRESUNTA AUSENCIA DE PACTO TARIFARIO ENTRE LAS PARTES».
    "TA-G08": (_NO_HAY_ACUERDO,),
    # «…PRESUNTA DOBLE FACTURACIÓN ENTRE ESTANCIA HOSPITALARIA Y SERVICIOS
    # COMPLEMENTARIOS»: la estancia y el cobro doble o lo incluido, las dos.
    "TA-G09": (
        r"\bESTANCIA|HOSPITALIZACI|INTERNACI",
        r"\bDOBLE\b|DUPLIC|INCLUID|INCLUY|COMPLEMENTARI|\bYA\s+(?:COBRAD|FACTURAD|PAGAD)",
    ),
    # «…PRESUNTO COBRO INDEBIDO DE DERECHOS DE SALA, HONORARIOS MÉDICOS O
    # MATERIALES DE CIRCULANTE QUIRÚRGICO». Subcausales TA03, TA04 y TA05.
    "TA-G10": (r"DERECHOS?\s+DE\s+SALA|HONORARIO|CIRCULANTE",),
    # Notas de la plantilla: «Aplica al patrón "SE RECONOCE SOAT UVB" + "SIN
    # ACUERDO DE VOLUNTADES"». No le sirve a N22: FAMISANAR tiene contrato a
    # SOAT −5 %, que es justo lo que la glosa reconoce.
    "TA-G11": (r"\bSOAT|\bUVB\b", _NO_HAY_ACUERDO),
    # 28-10-2026 (Yesid: «dale, arregla el 1 y el 2»). Las de soportes no tenían
    # condición, y el banco se sirve por usos: a toda SO le llegaba primero la
    # SO-G01 («HISTORIA CLÍNICA INTEGRAL APORTADA»), también a la SO0801 de una
    # fluoroscopia y a la SO5801 de una osteotomía (GL-6847 a GL-6849). Ahora cada
    # una contesta solo la glosa que habla de su documento, por su texto o por el
    # concepto del Manual Único (lo propuso Claude). Sin ninguna, no hay modo
    # plantilla y la IA escribe con las reglas de soportes del prompt.
    "SO-G01": (r"HISTORIA\s+CL[ÍI]NICA",),
    "SO-G02": (
        r"SOPORTES?\s+M[ÍI]NIMOS|TOTALIDAD\s+DE\s+(?:LOS\s+)?SOPORTES|\bSIN\s+SOPORTES"
        r"|NING[ÚU]N\s+SOPORTE",
    ),
    "SO-G03": (r"AUTORIZACI",),
    "SO-G04": (r"QUIR[ÚU]RGIC|OPERATORI|ANESTESI|INTERVENCIONIS",),
    "SO-G05": (r"\b[ÓO]RDEN(?:ES)?\s+M[ÉE]DICA|PRESCRIPCI|F[ÓO]RMULA\s+M[ÉE]DICA",),
    "SO-G06": (r"EPICRISIS",),
    "SO-G07": (r"\bMEDICAMENT",),
    "SO-G08": (r"APOYO\s+DIAGN|AYUDAS?\s+DIAGN|\bRESULTADOS?\b|LABORATORI|IM[ÁA]GENES",),
    # La SO-G09 se funda en la sentencia SC-1990 de 2024 de la Corte Suprema, que
    # el motor no puede comprobar: desde MG-16 (P-138) no se sirve
    # (`FRASES_RETIRADAS_DEL_BANCO`). La condición queda por si se reescribe.
    "SO-G09": (r"CARGA\s+(?:DIN[ÁA]MICA\s+)?DE\s+LA\s+PRUEBA|GEN[ÉE]RIC",),
    "SO-G10": (r"HISTORIA\s+CL[ÍI]NICA",),
}

# DS-11 (docs/DECISIONES_DEL_AUDITOR.md, Dispensario): no se cita «el Decreto 2423
# de 1996, art. 87, para ítems que SÍ tienen tarifa SOAT». La TA-G05 se lo citaba
# a una radiografía con SOAT 21201 (N25); la TA-G01 y la TA-G04 también lo citan.
# Que el ítem tiene tarifa SOAT lo dice la tabla oficial de homologación
# (`cups_soat_service`), con el CUPS que la glosa nombra. Lo del art. 87 en
# osteosíntesis no se toca: está en P-23 y lo decide Yesid. En las demás
# entidades, qué hacer con la TA-G05 también lo decide él (BB-15).
_RE_CITA_EL_ART_87_DEL_2423 = re.compile(
    r"ART[ÍI]CULO\s+87\s+DEL\s+DECRETO\s+2423|ART\.\s*87\s+(?:DEL\s+)?DECRETO\s+2423",
    re.IGNORECASE,
)
_RE_CUPS_DE_LA_GLOSA = re.compile(r"\bCUPS\s*:?\s*(\d[0-9A-Z]{3,7}(?:-\d{1,3})?)\b", re.IGNORECASE)


def _el_articulo_87_no_va(argumento: str, texto_glosa: str, eps: str) -> bool:
    """¿La plantilla cita el art. 87 del Decreto 2423 a un ítem del Dispensario
    que sí tiene tarifa SOAT? Sin CUPS en la glosa, o con uno que la tabla no
    homologa, no se sabe: como antes."""
    if not _RE_CITA_EL_ART_87_DEL_2423.search(argumento or ""):
        return False
    if re.search(r"OSTEOS[ÍI]NTESIS", argumento or "", re.IGNORECASE):
        return False  # P-23
    try:
        from app.services.glosa_service import _es_dispensario_medico

        if not _es_dispensario_medico(eps or ""):
            return False
        from app.services.cups_soat_service import homologar_cups_a_soat

        cups = _RE_CUPS_DE_LA_GLOSA.findall(texto_glosa or "")
        return bool(cups) and all(homologar_cups_a_soat(c) for c in cups)
    except Exception:  # noqa: BLE001 — sin la tabla, como antes
        return False


def _cita_el_168_sin_venir_al_caso(argumento: str, texto_glosa: str, eps: str = "") -> bool:
    """¿La plantilla cita el art. 168 de la Ley 100 y la glosa no es de urgencias?

    13-10-2026 (revisión en contra de la batería 9c39ebc3, R1-08 a). La decisión
    de Yesid del 13-10 es «una sola regla»: el art. 168 se le da a la IA solo si
    viene al caso según lo que escribe la entidad (`el_art_168_viene_al_caso`),
    y la red lo quita con la misma regla. La CO-G02 («…CONFORME AL ARTÍCULO 168
    DE LA LEY 100…») les llegaba en modo plantilla a N01, N02 y N03, que no son
    de urgencias, con la orden de copiar el cuerpo legal palabra por palabra; la
    red quitaba la cita y el escrito de N01 salía LISTO con «CONFORME A LAS
    REGLAS GENERALES DEL SISTEMA…». Es la regla del 30-09: no se sirve la
    plantilla que el propio motor corregiría.

    14-10-2026 (decisión de Yesid, H09): tampoco si el pagador (`eps`) es de un
    régimen del art. 279 de la Ley 100, aunque la glosa sea de una urgencia: ahí
    el art. 168 no se cita y el freno lo dejaría NO LISTO.
    """
    try:
        from app.services.glosa_ia_prompts import (
            _CITA_EL_168,
            el_art_168_viene_al_caso,
            regimen_del_art_279,
        )

        if not _CITA_EL_168.search(argumento or ""):
            return False
        regimen = regimen_del_art_279(eps, texto_glosa) if eps else ""
        return not el_art_168_viene_al_caso(texto_glosa, regimen)
    except Exception:  # noqa: BLE001 — sin la regla, como antes
        return False


#: Los documentos con que la orden médica queda leída (MG-20): su archivo propio
#: de la Res. 2284 (OPF) o la historia clínica, que la trae.
_DONDE_SE_LEE_LA_ORDEN = frozenset({"otros_procedimientos", "historia_clinica"})


def por_que_la_plantilla_no_aplica(
    codigo_plantilla: str | None,
    codigo_glosa: str | None,
    texto_glosa: str | None,
    eps: str = "",
    argumento: str = "",
    tipos_del_expediente: "set[str] | None" = None,
) -> str:
    """Por qué esta plantilla del banco no contesta la glosa; vacío si la contesta.

    Las de `_LA_PLANTILLA_APLICA_SI`, solo si la glosa (su texto o la subcausal
    del Manual Único) habla de lo suyo; las demás, siempre. Y en el Dispensario,
    ninguna que le cite el art. 87 del Decreto 2423 a un ítem con tarifa SOAT
    (DS-11). Tampoco la que cita el art. 168 de la Ley 100 si no viene al caso
    (13-10-2026, `_cita_el_168_sin_venir_al_caso`). Sin el texto de la glosa no
    se sabe qué objeta la entidad: como antes, todas.

    `tipos_del_expediente` (04-11-2026, MG-20): los documentos de la factura en
    el servidor (`factura_de_compra.tipos_del_expediente`). La SO-G05 solo va
    con la orden leída; sin el dato («no se sabe»), como antes.
    """
    texto = str(texto_glosa or "")
    if not texto.strip():
        return ""
    condiciones = _LA_PLANTILLA_APLICA_SI.get(str(codigo_plantilla or "").strip().upper())
    if condiciones:
        try:
            from app.services.catalogo_glosas import obtener_concepto

            concepto = obtener_concepto(str(codigo_glosa or "")) or ""
        except Exception:  # noqa: BLE001 — sin catálogo, solo el texto
            concepto = ""
        donde = f"{texto}\n{concepto}"
        if not all(re.search(c, donde, re.IGNORECASE) for c in condiciones):
            return "contesta algo de lo que la glosa no habla"
    # 04-11-2026 (MG-19, glosa #5119). La SO-G05 defiende una orden médica aparte
    # («LA ORDEN MÉDICA SE ENCUENTRA INCORPORADA… FUE SUSCRITA…»), y la IA la copia
    # sin cambiarla. En una consulta de control, para Yesid «basta con el plan de
    # manejo de la consulta anterior»: la plantilla diría lo contrario.
    if str(codigo_plantilla or "").strip().upper() == "SO-G05":
        try:
            from app.services.lo_que_pide_la_entidad import (
                es_la_orden_de_una_consulta_de_control,
            )

            if es_la_orden_de_una_consulta_de_control(texto):
                return (
                    "defiende una orden médica aparte y la glosa es de una consulta de "
                    "control: basta el plan de manejo de la consulta anterior (MG-19)"
                )
        except Exception:  # noqa: BLE001 — sin la regla, como antes
            pass  # adorno: sin la regla, como antes
        # 04-11-2026 (MG-20). La SO-G05 dice qué contiene la orden médica («FUE
        # SUSCRITA POR EL MÉDICO TRATANTE… Y CONTIENE LA IDENTIFICACIÓN DEL
        # PACIENTE…»). Yesid: «Solo con la orden leída», es decir, con su archivo
        # (OPF) o con la historia clínica entre los PDF de la factura.
        if tipos_del_expediente is not None and not (
            set(tipos_del_expediente) & _DONDE_SE_LEE_LA_ORDEN
        ):
            return (
                "dice qué contiene la orden médica y ni la orden (OPF) ni la historia "
                "clínica están entre los PDF de la factura (MG-20)"
            )
    if _el_articulo_87_no_va(argumento, texto, eps):
        return "cita el art. 87 del Decreto 2423 y el CUPS tiene tarifa SOAT (DS-11, Dispensario)"
    if _cita_el_168_sin_venir_al_caso(argumento, texto, eps):
        return (
            "cita el art. 168 de la Ley 100 y la glosa no es de urgencias, o el pagador es de "
            "un régimen del art. 279 (una sola regla)"
        )
    return ""


def la_plantilla_aplica_a_la_glosa(
    codigo_plantilla: str | None,
    codigo_glosa: str | None,
    texto_glosa: str | None,
    eps: str = "",
    argumento: str = "",
) -> bool:
    """¿Esta plantilla del banco contesta lo que objeta la glosa? (ver
    `por_que_la_plantilla_no_aplica`)."""
    return not por_que_la_plantilla_no_aplica(
        codigo_plantilla, codigo_glosa, texto_glosa, eps, argumento
    )


# 05-10-2026 (GL-4917 y GL-4918, factura HUS0000549506; aprobado por Yesid:
# «Sí, según el año del servicio») — EL PLAN DE BENEFICIOS DEL AÑO DEL
# SERVICIO. Tres plantillas del banco (CO-G01, CO-G09 y CL-G05) fundaban la
# cobertura en la Res. 2641 de 2024, que es la CUPS de 2025 —no el plan de
# beneficios— y está derogada desde el 1-1-2026. La IA las copia palabra por
# palabra. El plan de beneficios de 2025 es la Res. 2718 de 2024; el de 2026,
# la Res. 2765 de 2025 (su art. 113 deroga la 2718 desde el 1-1-2026). El banco
# trae ahora las dos y aquí se deja la del año del servicio. Las bases que
# todavía guardan el texto viejo, con la 2641, se corrigen igual.
_PLAN_DE_BENEFICIOS_POR_ANIO = {
    2025: "RESOLUCIÓN 2718 DE 2024",
    2026: "RESOLUCIÓN 2765 DE 2025",
}
PLAN_DE_BENEFICIOS_SIN_FECHA = (
    "RESOLUCIÓN 2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025)"
)
# De un año que el motor no tiene verificado no se escribe un número.
_PLAN_DE_BENEFICIOS_DE_OTRO_ANIO = (
    "RESOLUCIÓN QUE ACTUALIZÓ EL PLAN DE BENEFICIOS VIGENTE EN LA FECHA DEL SERVICIO"
)
_RE_PLAN_DE_BENEFICIOS_DEL_BANCO = re.compile(
    r"RESOLUCI[ÓO]N 2765 DE 2025 \(RESOLUCI[ÓO]N 2718 DE 2024 SI EL SERVICIO ES DE 2025\)"
    r"|RESOLUCI[ÓO]N 2641 DE 2024",
    re.IGNORECASE,
)


# 14-10-2026 (batería b5dd0fd1, L04): el escrito que nombra el plan de beneficios
# de 2025 o de 2026, con las dos normas o con una sola. Lo usa el aviso «antes de
# radicar» cuando el motor no tiene el año de la atención.
_RE_PLAN_DE_BENEFICIOS_NOMBRADO = re.compile(
    r"RESOLUCI[ÓO]N\s+2765\s+DE\s+2025(?:\s*\(RESOLUCI[ÓO]N\s+2718\s+DE\s+2024\s+SI\s+EL\s+"
    r"SERVICIO\s+ES\s+DE\s+2025\))?|RES(?:OLUCI[ÓO]N|\.)?\s*2765\s*/\s*2025"
    r"|RESOLUCI[ÓO]N\s+2718\s+DE\s+2024|RES(?:OLUCI[ÓO]N|\.)?\s*2718\s*/\s*2024",
    re.IGNORECASE,
)


# 14-10-2026 (revisión en contra, R-L04-a): la mención que dice que el plan NO
# aplica («AL QUE NO LE APLICA EL PLAN DE BENEFICIOS DE LAS EPS (RESOLUCIÓN 2765
# DE 2025)», N12 del FOMAG; «LA COBERTURA DE LA ARL NO SE RIGE POR EL PLAN DE
# BENEFICIOS DE LA RESOLUCIÓN 2765 DE 2025», N11) no pide escoger el año: el
# aviso le decía al auditor que dejara la 2765, lo contrario de lo que toca.
# La negación tiene que caer sobre el plan («NO LE APLICA EL PLAN…», «NO SE RIGE
# POR EL PLAN…», «AJENA AL PLAN…»): «LA EXCLUSIÓN NO APLICA, PUES EL SERVICIO
# ESTÁ EN EL PLAN DE BENEFICIOS (RESOLUCIÓN 2765…)» sí nombra el plan.
_NIEGA_QUE_EL_PLAN_APLIQUE = re.compile(
    r"(?:\bNO\s+(?:LE\s+|LES\s+)?(?:APLICAN?|ES\s+APLICABLE|SON\s+APLICABLES|RESULTA\s+APLICABLE"
    r"|SE\s+RIGEN?|RIGEN?|COBIJAN?|GOBIERNAN?|EST[ÁA]N?\s+SUJET[OA]S?)"
    r"|\bAJEN[OA]S?|\bAL\s+MARGEN)"
    r"\s+(?:POR\s+|AL?\s+|DEL?\s+)?(?:EL\s+|LA\s+|LOS\s+|LAS\s+|ESE\s+|ESA\s+|DICHO\s+|DICHA\s+)?"
    r"(?:PLAN|PBS|RESOLUCI[ÓO]N|RES\.)",
    re.IGNORECASE,
)
_FIN_DE_LA_ORACION_DEL_PLAN = re.compile(r"(?<!\bRES)(?<!\bART)\.\s|\n")


def plan_de_beneficios_que_nombra(escrito: str) -> str:
    """La primera mención del plan de beneficios de 2025 o 2026 en el escrito, o "".

    No cuenta la mención que, en su misma oración y antes de ella, dice que el
    plan no aplica (el régimen propio o la ARL que el escrito separa del plan).
    """
    texto = escrito or ""
    for m in _RE_PLAN_DE_BENEFICIOS_NOMBRADO.finditer(texto):
        desde = 0
        for f in _FIN_DE_LA_ORACION_DEL_PLAN.finditer(texto, 0, m.start()):
            desde = f.end()
        if _NIEGA_QUE_EL_PLAN_APLIQUE.search(texto[max(desde, m.start() - 160) : m.start()]):
            continue
        return m.group(0)
    return ""


def con_el_plan_de_beneficios_del_anio(argumento: str, anio: int | None) -> str:
    """La plantilla del banco con la norma del plan de beneficios de ese año.

    `anio` es el del servicio, probado (el de la primera atención del RIPS);
    sin él quedan las dos normas, cada una con su año.
    """
    if not argumento:
        return argumento
    if anio is None:
        norma = PLAN_DE_BENEFICIOS_SIN_FECHA
    else:
        norma = _PLAN_DE_BENEFICIOS_POR_ANIO.get(int(anio), _PLAN_DE_BENEFICIOS_DE_OTRO_ANIO)
    return _RE_PLAN_DE_BENEFICIOS_DEL_BANCO.sub(norma, argumento)


# 28-10-2026 (MG-16: Yesid delegó en Claude las preguntas abiertas del motor; P-138).
# Lo que se retiró del banco de soportes. La SO-G01 decía «EL SOPORTE ESPECÍFICO QUE
# ECHA DE MENOS LA AUDITORÍA… SE ENCUENTRA EFECTIVAMENTE INCORPORADO… EN
# FOLIO/SECCIÓN DISTINTA A LA REVISADA» (afirma que está sin decir dónde, y el motor
# ya lo nombra con su archivo y su página, MP-13) y citaba la sentencia «CSJ —
# SC-1990 DE 2024», que el motor no puede comprobar y en la que se funda la SO-G09.
# Ningún ejemplo que las traiga se sirve, venga de donde venga: la base del PC
# guarda las plantillas viejas y los escritos aprendidos de ellas.
#
# 29-10-2026 — P-140 (Yesid, 28-10-2026: «si es necesario claro»). La CO-G05 citaba
# entre comillas el art. 8 de la Ley 1751 con otras palabras («LOS SERVICIOS DE
# SALUD DEBEN PRESTARSE…»); el texto oficial dice «LOS SERVICIOS Y TECNOLOGÍAS DE
# SALUD DEBERÁN SER SUMINISTRADOS…». El revisor de citas la daba por falsa. Al
# arrancar, la CO-G05 vieja de la base del PC se cambia por la del archivo.
#
# 02-12-2026 (Fase 2 de la normativa, MG-36; sin preguntar, por la regla «No
# inventar» de `CLAUDE.md`). La FA-G05 decía que el art. 57 de la Ley 1438 da «30
# DÍAS HÁBILES PARA FORMULAR LA GLOSA… 30 DÍAS HÁBILES PARA RESOLVER», y la FA-G06 lo
# citaba entre comillas con «TREINTA (30)». El art. 57 dice veinte (20), quince (15)
# y diez (10); el 30 era del art. 23 del Decreto 4747, que no se compiló (P-285). Al
# arrancar, las dos viejas de la base del PC se cambian por las del archivo, y no se
# sirve de ejemplo un escrito que repita el plazo errado.
FRASES_RETIRADAS_DEL_BANCO = (
    "SC-1990",
    "DISTINTA A LA REVISADA",
    "LOS SERVICIOS DE SALUD DEBEN PRESTARSE DE MANERA COMPLETA",
    "30 DÍAS HÁBILES PARA FORMULAR LA GLOSA",
    "TÉRMINO DE LOS 30 DÍAS HÁBILES SIGUIENTES A LA RADICACIÓN",
)


#: Lo que `_ejemplos_gold_lo_levantado_y_lo_parecido` le devuelve a `obtener_ejemplos_gold`.
_SALIDAS_DE_EJEMPLOS_GOLD_2 = ()


def _ejemplos_gold_lo_levantado_y_lo_parecido(
    *,
    _no_sirve_para_este_caso,
    cod_norm,
    db,
    ejemplos,
    eps_norm,
    max_ejemplos,
    texto_glosa,
    arg=_NO_EXISTE,
    e=_NO_EXISTE,
) -> dict:
    """Los ejemplos ganadores, 2 de 2: las glosas levantadas con un dictamen útil y,
    si faltan, los más parecidos al texto de la glosa.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `obtener_ejemplos_gold`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `obtener_ejemplos_gold` lee después.
    """
    # Lo que no existía en `obtener_ejemplos_gold` tampoco existe aquí.
    if arg is _NO_EXISTE:
        del arg
    if e is _NO_EXISTE:
        del e
    # 2) Fallback: GlosaRecord LEVANTADA con dictamen útil
    try:
        from app.models.db import GlosaRecord

        rows = (
            db.query(GlosaRecord)
            .filter(GlosaRecord.eps.ilike(eps_norm))
            .filter(GlosaRecord.codigo_glosa == cod_norm)
            .filter(GlosaRecord.estado == "LEVANTADA")
            .filter(GlosaRecord.dictamen.isnot(None))
            .order_by(GlosaRecord.fecha_decision_eps.desc())
            .limit(20)
            .all()
        )
        for r in rows:
            arg = (r.dictamen or "").strip()
            if len(arg) < 200 or _no_sirve_para_este_caso(arg):
                continue
            # Evitar duplicados: ya tenemos uno con este texto
            if any(arg[:200] == e["argumento"][:200] for e in ejemplos):
                continue
            # Ronda 2 12-jun-2026: histórico contaminado con contrato ajeno.
            if _contiene_contrato_ajeno(arg, eps_norm):
                logger.warning(
                    f"[FEW-SHOT-GOLD] histórico #{r.id} omitido: "
                    f"cita contrato de otra EPS (glosa de {eps_norm})"
                )
                continue
            ejemplos.append(
                {
                    "argumento": arg[:_MAX_CHARS_EJEMPLO],
                    "fuente": "HISTORICO",
                    "id": r.id,
                }
            )
            if len(ejemplos) >= max_ejemplos:
                break
    except Exception as e:
        logger.debug(f"few_shot_gold: error consultando GlosaRecord: {e}")

    # 4) Fase 3 (jul-2026): completar por SIMILITUD BM25 al TEXTO de la glosa.
    #    El match exacto (eps+código) de los pasos 1-3 tiene recall bajo:
    #    si no hay histórico del par exacto, no hay ejemplo relevante. El
    #    RAGService rankea por BM25 sobre precedentes GANADOS (LEVANTADA) de
    #    CUALQUIER eps/código, con boost por eps/prefijo — trae el ejemplo más
    #    parecido a ESTA glosa, no el más popular por código. Apagable:
    #    GLOSA_FEWSHOT_BM25=0.
    if (
        texto_glosa
        and len(ejemplos) < max_ejemplos
        # No mezclar con las plantillas BANCO_HUS (modo "copiar verbatim"):
        # meter un precedente "para estilo" al lado confunde la instrucción.
        and not any(e.get("fuente") == "BANCO_HUS" for e in ejemplos)
        and os.getenv("GLOSA_FEWSHOT_BM25", "1").strip().lower() not in ("0", "false", "no")
    ):
        try:
            from app.services.rag_service import RAGService

            _ya = {e["argumento"][:200] for e in ejemplos}
            precedentes = RAGService().buscar_casos_similares(
                texto_glosa=texto_glosa,
                eps=eps_norm,
                codigo_glosa=cod_norm,
                db=db,
                top_k=max_ejemplos * 3,
                solo_exitosos=True,
            )
            for p in precedentes:
                arg = (p.get("extracto_dictamen") or "").strip()
                if len(arg) < 200 or arg[:200] in _ya or _no_sirve_para_este_caso(arg):
                    continue
                # Los precedentes BM25 vienen de OTRAS EPS/códigos: si citan un
                # contrato ajeno, la IA lo arrastraría — no inyectar.
                if _contiene_contrato_ajeno(arg, eps_norm):
                    logger.warning(
                        f"[FEW-SHOT-GOLD] precedente BM25 #{p.get('id')} omitido: "
                        f"cita contrato de otra EPS (glosa de {eps_norm})"
                    )
                    continue
                ejemplos.append(
                    {
                        "argumento": arg[:_MAX_CHARS_EJEMPLO],
                        "fuente": "SIMILAR_BM25",
                        "id": p.get("id"),
                    }
                )
                _ya.add(arg[:200])
                if len(ejemplos) >= max_ejemplos:
                    break
        except Exception as e:
            logger.debug(f"few_shot_gold: BM25 similar no disponible: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EJEMPLOS_GOLD_2}


#: Lo que `_ejemplos_gold_los_filtros` le devuelve a `obtener_ejemplos_gold`.
_SALIDAS_DE_EJEMPLOS_GOLD_1 = ("_no_sirve_para_este_caso",)


def _ejemplos_gold_los_filtros(
    *,
    cod_norm,
    con_regimen_propio,
    el_motor_pone_la_cuenta,
    eps_norm,
    ficha_del_contrato,
    habla_del_regimen_de_salud,
    primer_dia_del_servicio,
    sin_soportes,
) -> dict:
    """Los ejemplos ganadores, 1 de 2: los filtros que descartan un ejemplo (contradice el
    contrato, la tarifa bloqueada sin cifras, una norma derogada, no sirve para este caso).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `obtener_ejemplos_gold`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `obtener_ejemplos_gold` lee después.
    """

    def _contradice_el_contrato(arg: str) -> bool:
        if not ficha_del_contrato:
            return False
        try:
            from app.services.glosa_service import (
                _contradice_la_ficha_contractual,
                niega_un_contrato_de_la_malla,
            )

            return bool(_contradice_la_ficha_contractual(arg, ficha_del_contrato)) or (
                niega_un_contrato_de_la_malla(arg, eps_norm)
            )
        except Exception:  # noqa: BLE001 — sin el freno, como antes
            return False

    def _bloqueada_por_la_tarifa_sin_cifras(arg: str) -> bool:
        """09-10-2026 (batería 20261009_b2, decisión de Yesid «No servir esa
        plantilla»). Los 5 NO LISTO de tarifa (N16, N17, N25) copiaban al pie de
        la letra la TA-G02 («EL VALOR LIQUIDADO COINCIDE CON LA TARIFA SOAT
        PLENO»), que no trae una cifra, y el freno la bloqueaba: el segundo
        intento pedía quitar la afirmación y el prompt, copiar la plantilla
        tal cual. Es la regla del 30-09 —no se sirve la plantilla que el
        propio freno bloquearía— con el freno de la tarifa. Solo cuando el
        motor no tiene una cuenta que pegarle al escrito."""
        if not cod_norm.startswith("TA") or el_motor_pone_la_cuenta:
            return False
        try:
            from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

            return bool(_glosa_de_tarifa_sin_una_cifra(arg, cod_norm))
        except Exception:  # noqa: BLE001 — sin el freno, como antes
            return False

    def _cita_una_norma_derogada(arg: str) -> bool:
        """28-10-2026 (Yesid: «dale, arregla el 1 y el 2»; GL-6847 a GL-6849, el
        Dispensario). Los escritos copiaban de la base del PC la SO-G01 y la
        SO-G02 viejas («ANEXO TÉCNICO No. 5 DE LA RESOLUCIÓN 3047 DE 2008»,
        «RES. 4331/2012», «RIPS JSON RES. 2275/2023»), y el revisor de citas
        dejaba el escrito NO LISTO, con razón: la atención era de septiembre de
        2026. La corrección del arranque (`main.py`) solo alcanza las filas con
        el título exacto del banco y sin la norma vigente, y la SO-G01, la SO-G02
        y la SO-G04 del propio repositorio todavía nombran la 3047. Es la regla
        del 30-09: no se sirve el ejemplo que el propio motor frenaría, venga de
        donde venga (banco, Gold aprendida o histórico). Sin la fecha del
        servicio el revisor no la da por grave, y aquí tampoco: como antes."""
        if primer_dia_del_servicio is None:
            return False
        try:
            from app.services.citation_verifier import verificar_citas

            reporte = verificar_citas(
                arg, eps=eps_norm, primer_dia_del_servicio=primer_dia_del_servicio
            )
        except Exception:  # noqa: BLE001 — sin el revisor, como antes
            return False
        return any(
            i.get("tipo") == "NORMA_DEROGADA" and i.get("severidad") == "ALTA"
            for i in reporte.get("issues") or []
        )

    def _no_sirve_para_este_caso(arg: str) -> bool:
        if any(f in (arg or "").upper() for f in FRASES_RETIRADAS_DEL_BANCO):
            logger.info(
                f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ejemplo omitido — trae una frase "
                "retirada del banco (MG-16, P-138)"
            )
            return True
        if _cita_una_norma_derogada(arg):
            logger.info(
                f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ejemplo omitido — cita una norma "
                "que ya estaba derogada el primer día del servicio"
            )
            return True
        if _bloqueada_por_la_tarifa_sin_cifras(arg):
            logger.info(
                f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ejemplo omitido — afirma que el "
                "valor coincide con la tarifa sin una cifra y el motor no tiene la cuenta"
            )
            return True
        if _contradice_el_contrato(arg):
            logger.info(
                f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ejemplo omitido — contradice el "
                "contrato que el motor tiene cargado"
            )
            return True
        if con_regimen_propio and habla_del_regimen_de_salud(arg):
            logger.info(
                f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ejemplo omitido — razona con el "
                "plan de beneficios de las EPS y el pagador tiene régimen propio"
            )
            return True
        # Sin ningún soporte a la vista, tampoco los que afirman soportes (ni,
        # desde el 14-10-2026, los que dicen qué contiene un documento clínico).
        if sin_soportes and (afirma_soportes(arg) or afirma_lo_que_dice_un_documento(arg)):
            logger.info(
                f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ejemplo omitido — afirma soportes "
                "y la factura no tiene ninguno a la vista"
            )
            return True
        return False

    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EJEMPLOS_GOLD_1}


def obtener_ejemplos_gold(
    db,
    eps: str,
    codigo: str,
    max_ejemplos: int = _MAX_EJEMPLOS,
    texto_glosa: str = "",
    fecha_hecho=None,
    sin_soportes: bool = False,
    anio_del_servicio: int | None = None,
    el_motor_pone_la_cuenta: bool = False,
    primer_dia_del_servicio=None,
    tipos_del_expediente: "set[str] | None" = None,
) -> list[dict]:
    """Devuelve hasta N dictámenes ganadores del par (eps, codigo).

    Prioridad (revisión 21 mayo 2026 — Yesid):
      1. **BANCO HUS** (eps=GENERICO, codigo='XX-G*' por familia del CUPS)
         — citas verificadas por el equipo jurídico, prelación absoluta.
      2. PlantillaGoldRecord específica del par (eps, codigo) — battle-tested
         (sólo si usos >= 3 evita inyectar plantillas curadas con citas
         inventadas que la IA todavía no ha refinado).
      3. GlosaRecord LEVANTADA histórica del par.

    Antes el banco HUS era último recurso; cuando había aunque sea UNA
    plantilla curada vieja para la EPS+código, esa ganaba y el banco
    HUS nunca se activaba — por eso los dictámenes seguían con citas
    inventadas como "Art. 10 Ley 1438" o "Art. 2 Ley 1122".

    Cada ejemplo: {"argumento": str, "fuente": "BANCO_HUS"|"GOLD"|"HISTORICO", "id": int}

    `anio_del_servicio` (05-10-2026) es el año de la primera atención del RIPS:
    con él, las plantillas del banco nombran el plan de beneficios de ese año
    (`con_el_plan_de_beneficios_del_anio`). Sin él, nombran los dos.

    `el_motor_pone_la_cuenta` (09-10-2026): si el párrafo de tarifa que el motor
    pega trae su propia cuenta. Sin ella, no se sirve la plantilla TA que el
    freno de la tarifa sin cifras bloquearía.

    `primer_dia_del_servicio` (28-10-2026): el de la primera atención del RIPS,
    el mismo con que el revisor de citas juzga el escrito. Con él no se sirve el
    ejemplo que cita una norma ya derogada ese día (`_cita_una_norma_derogada`).

    `tipos_del_expediente` (04-11-2026, MG-20): los documentos de la factura; ver
    `por_que_la_plantilla_no_aplica`.
    """
    if not db or not eps or not codigo:
        return []
    eps_norm = (eps or "").strip()
    cod_norm = (codigo or "").strip().upper()
    if not eps_norm or not cod_norm:
        return []

    # 30-09-2026 (caso 5 de la prueba del auditor, POSITIVA). A una ARL no se
    # le sirven ejemplos: la misma política del router desde el 05-08
    # (`analizar._obtener_few_shots`), que este camino no tenía. El prompt
    # real del caso llevaba dos plantillas del banco, las dos escritas para el
    # régimen de salud: la CO-G01 («plan de beneficios… con cargo a la UPC…
    # Res. 2641 de 2024») y la CO-G02 (art. 168 de la Ley 100). En modo
    # plantilla se copian palabra por palabra, por encima de la regla ARL del
    # prompt, y el escrito salió con el plan de beneficios. Mejor sin ejemplo
    # que con ejemplo del régimen equivocado. Se decide igual que el bloque de
    # régimen del prompt (`regimen_es_arl`).
    from app.services.glosa_ia_prompts import regimen_es_arl

    if regimen_es_arl(eps_norm, texto_glosa, fecha_hecho=fecha_hecho):
        logger.info(f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: ARL — sin ejemplos (régimen de salud)")
        return []

    # 30-09-2026 (batería de prueba, B07, B08 y B32). El Dispensario, el FOMAG,
    # el PPL y la Policía tienen su propio régimen: la CO-G01 («plan de
    # beneficios… con cargo a la UPC… Res. 2641 de 2024») les llegaba en modo
    # plantilla y los tres escritos salieron con el plan de beneficios. Las
    # plantillas de cobertura del banco están escritas todas para las EPS, así
    # que a un régimen propio no se le sirven; de las demás familias, y de los
    # ejemplos de cualquier fuente, solo las que no razonan con el plan de
    # beneficios, la UPC, la BDUA o el ADRES.
    from app.services.glosa_ia_prompts import habla_del_regimen_de_salud, regimen_propio

    con_regimen_propio = bool(regimen_propio(eps_norm, texto_glosa, fecha_hecho=fecha_hecho))

    # 30-09-2026 (aprobado por Yesid, «Tarifas»; batería B16, B25, B29 y B31).
    # En una glosa de tarifa, con un contrato con descuento cierto y vigente en
    # la malla contractual, no se sirve la plantilla que el propio freno
    # bloquearía por contradecirlo (`glosa_service._contradice_la_ficha_contractual`):
    # la TA-G01 («EN AUSENCIA DE CONTRATO BILATERAL FORMAL… ART. 87 DEL DECRETO
    # 2423») y la TA-G02 («SOAT PLENO… LA ENTIDAD NO HA APORTADO… TARIFA
    # PACTADA»). En modo plantilla la IA las copiaba palabra por palabra, y el
    # escrito salía negando el contrato que el motor tiene cargado: la regla
    # «nunca se niega un contrato que existe» (16-09-2026) no llegaba al banco.
    ficha_del_contrato = None
    if cod_norm.startswith("TA"):
        try:
            from app.services.glosa_ia_prompts import get_contrato

            ficha_del_contrato = get_contrato(eps_norm, fecha_hecho)
        except Exception:  # noqa: BLE001 — sin la malla, como antes
            ficha_del_contrato = None

    # Fase 2b: movido tal cual a `_ejemplos_gold_los_filtros`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _ejemplos_gold_1 = _ejemplos_gold_los_filtros(
        cod_norm=cod_norm,
        con_regimen_propio=con_regimen_propio,
        el_motor_pone_la_cuenta=el_motor_pone_la_cuenta,
        eps_norm=eps_norm,
        ficha_del_contrato=ficha_del_contrato,
        habla_del_regimen_de_salud=habla_del_regimen_de_salud,
        primer_dia_del_servicio=primer_dia_del_servicio,
        sin_soportes=sin_soportes,
    )
    _no_sirve_para_este_caso = _ejemplos_gold_1["_no_sirve_para_este_caso"]

    ejemplos: list[dict] = []

    # 1) BANCO HUS — citas jurídicas verificadas, prelación absoluta
    try:
        from app.models.db import PlantillaGoldRecord

        prefijo = cod_norm[:2]  # "TA" de "TA0201", "SO" de "SO0501", etc.
        hus = (
            []
            if (con_regimen_propio and prefijo == "CO")
            or objecion_fa_que_no_es_de_forma(cod_norm, texto_glosa)
            else db.query(PlantillaGoldRecord)
            .filter(PlantillaGoldRecord.eps == "GENERICO")
            .filter(PlantillaGoldRecord.codigo_glosa.like(f"{prefijo}-G%"))
            .filter(PlantillaGoldRecord.activa == 1)
            .order_by(PlantillaGoldRecord.usos.desc())
            # Sin tope aquí: el ciclo se detiene al completar `max_ejemplos`,
            # y así la que se aparta (contrato ajeno, régimen, soportes) deja
            # su lugar a la siguiente de la familia en vez de un hueco.
            .all()
        )
        for h in hus:
            arg = con_el_plan_de_beneficios_del_anio((h.argumento or "").strip(), anio_del_servicio)
            if len(arg) < 200 or _no_sirve_para_este_caso(arg):
                continue
            # 13-10-2026 (BB-1): la plantilla que contesta otra cosa, fuera. Si
            # no queda ninguna, no hay modo plantilla: lo mismo que cuando los
            # frenos de arriba las apartan todas.
            no_aplica = por_que_la_plantilla_no_aplica(
                h.codigo_glosa, cod_norm, texto_glosa, eps_norm, arg, tipos_del_expediente
            )
            if no_aplica:
                logger.info(
                    f"[FEW-SHOT-GOLD] {eps_norm}/{cod_norm}: plantilla {h.codigo_glosa} "
                    f"omitida — {no_aplica}"
                )
                continue
            # Ronda 2 12-jun-2026: plantilla genérica con contrato de OTRA
            # EPS (la IA lo copia verbatim) — no inyectar.
            if _contiene_contrato_ajeno(arg, eps_norm):
                logger.warning(
                    f"[FEW-SHOT-GOLD] plantilla BANCO_HUS #{h.id} omitida: "
                    f"cita contrato de otra EPS (glosa de {eps_norm})"
                )
                continue
            ejemplos.append(
                {
                    "argumento": arg[:_MAX_CHARS_EJEMPLO],
                    "fuente": "BANCO_HUS",
                    "id": h.id,
                }
            )
            if len(ejemplos) >= max_ejemplos:
                return ejemplos
    except Exception as e:
        logger.debug(f"few_shot_gold: error consultando banco HUS: {e}")

    # 2) PlantillaGoldRecord específica del par — solo battle-tested (usos >= 3)
    # para evitar inyectar plantillas curadas con citas inventadas.
    try:
        from app.models.db import PlantillaGoldRecord

        gold = (
            db.query(PlantillaGoldRecord)
            .filter(PlantillaGoldRecord.eps.ilike(eps_norm))
            .filter(PlantillaGoldRecord.codigo_glosa == cod_norm)
            .filter(PlantillaGoldRecord.activa == 1)
            .filter(PlantillaGoldRecord.usos >= 3)
            .order_by(PlantillaGoldRecord.usos.desc())
            .limit(int(max_ejemplos))
            .all()
        )
        for g in gold:
            arg = (g.argumento or "").strip()
            if len(arg) < 200 or _no_sirve_para_este_caso(arg):
                continue
            # Evitar duplicados con banco HUS
            if any(arg[:200] == e["argumento"][:200] for e in ejemplos):
                continue
            # Ronda 2 12-jun-2026: plantilla curada con contrato ajeno — fuera.
            if _contiene_contrato_ajeno(arg, eps_norm):
                logger.warning(
                    f"[FEW-SHOT-GOLD] plantilla GOLD #{g.id} omitida: "
                    f"cita contrato de otra EPS (glosa de {eps_norm})"
                )
                continue
            ejemplos.append(
                {
                    "argumento": arg[:_MAX_CHARS_EJEMPLO],
                    "fuente": "GOLD",
                    "id": g.id,
                }
            )
            if len(ejemplos) >= max_ejemplos:
                return ejemplos
    except Exception as e:
        logger.debug(f"few_shot_gold: error consultando PlantillaGold: {e}")

    # Fase 2b: movido tal cual a `_ejemplos_gold_lo_levantado_y_lo_parecido`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _ejemplos_gold_2 = _ejemplos_gold_lo_levantado_y_lo_parecido(
        _no_sirve_para_este_caso=_no_sirve_para_este_caso,
        cod_norm=cod_norm,
        db=db,
        ejemplos=ejemplos,
        eps_norm=eps_norm,
        max_ejemplos=max_ejemplos,
        texto_glosa=texto_glosa,
        arg=locals().get("arg", _NO_EXISTE),
        e=locals().get("e", _NO_EXISTE),
    )

    return ejemplos


def es_modo_plantilla(ejemplos: list[dict]) -> bool:
    """¿El prompt le pide a la IA copiar las plantillas palabra por palabra?

    Pasa cuando todos los ejemplos son del banco HUS (decisión de Yesid del
    21-05-2026). En ese modo copiar la plantilla es la instrucción, no un
    defecto: por eso lo consulta también el detector de copia (28-09-2026).
    """
    return bool(ejemplos) and all(e.get("fuente") == "BANCO_HUS" for e in ejemplos)


def _contesta_la_observacion(codigo: str, objecion: dict | None) -> bool:
    """¿Va la regla ⑤ (fuera de CL, con la observación de la entidad)?"""
    return (
        not str(codigo or "").strip().upper().startswith("CL")
        and (objecion or {}).get("origen") == "observacion"
    )


def pide_el_parrafo_frente_a_la_glosa(
    ejemplos: list[dict], codigo: str = "", objecion: dict | None = None
) -> bool:
    """¿El bloque de la plantilla le pide a la IA el párrafo «FRENTE A LA GLOSA…»?

    En CL siempre (regla ④); en las demás, cuando la entidad escribió una
    observación (regla ⑤). Lo consulta el analizador del motivo para no pedir
    un «párrafo 2» que la plantilla no tiene (13-10-2026, batería 9c39ebc3).
    """
    if not es_modo_plantilla(ejemplos):
        return False
    return str(codigo or "").strip().upper().startswith("CL") or _contesta_la_observacion(
        codigo, objecion
    )


# 28-09-2026 (revisión de la sexta corrida): la regla ④ no se comprobaba. Si
# la IA la ignoraba y copiaba la plantilla pura, salía lo mismo que el
# GL-4653, sin aviso. Las 10 plantillas CL del banco nunca juntan un
# documento clínico con una página o una fecha en la misma frase; el párrafo
# de la regla ④ sí. La salida de respaldo de la regla también cuenta.
_DOCUMENTO_CLINICO = re.compile(
    r"historias?\s+cl[íi]nicas?|epicrisis|descripci[óo]n(?:es)?\s+quir[úu]rgicas?"
    r"|hojas?\s+de\s+(?:atenci|administraci)|notas?\s+(?:m[ée]dicas?|de\s+evoluci)"
    r"|registros?\s+de\s+enfermer|r[ée]cord\s+anest",
    re.IGNORECASE,
)
_PAGINA_O_FECHA = re.compile(
    r"\b(?:P[ÁA]G(?:INA)?S?|FOLIOS?|FLS?)\.?\s*\d|\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b"
    r"|\b\d{1,2}\s+DE\s+(?:ENERO|FEBRERO|MARZO|ABRIL|MAYO|JUNIO|JULIO|AGOSTO|SEPTIEMBRE"
    r"|OCTUBRE|NOVIEMBRE|DICIEMBRE)\b",
    re.IGNORECASE,
)
_RESPALDO_REGLA_4 = re.compile(r"soportes\s+cl[íi]nicos\s+que\s+obran\s+en\s+el\s+expediente", re.I)


def tiene_razon_clinica(argumento: str, sin_soportes: bool = False) -> bool:
    """¿El escrito trae el párrafo de la regla ④ (o su salida de respaldo)?

    `sin_soportes` (30-09-2026, GL-4683): la factura no tiene ningún soporte a
    la vista, así que ninguna razón clínica del escrito puede salir de uno.
    Ni la salida de respaldo («se sustenta en los soportes clínicos que obran
    en el expediente») ni una frase con documento y fecha cuentan: son una
    afirmación falsa. El caso real es la GL-4685: «SEGÚN LA NOTA DE
    EVOLUCIÓN… DESDE EL 10/08/2026», que era lo que alegaba la entidad.
    """
    if sin_soportes:
        return False
    texto = re.sub(r"<[^>]+>", " ", argumento or "")
    if _RESPALDO_REGLA_4.search(texto):
        return True
    return any(
        _DOCUMENTO_CLINICO.search(frase) and _PAGINA_O_FECHA.search(frase)
        for frase in re.split(r"(?<=[;])\s+|(?<=[.])\s+(?=[A-ZÁÉÍÓÚÑ(])", texto)
    )


#: Lo que `_few_shot_el_bloque_del_banco_hus` le devuelve a `bloque_few_shot_para_prompt`.
_SALIDAS_DE_FEW_SHOT_1 = (
    "partes",
    "ej",
    "i",
)


def _few_shot_el_bloque_del_banco_hus(
    *,
    con_observacion,
    ejemplos,
    es_pertinencia,
    objecion,
    sin_soportes,
) -> dict:
    """El bloque de ejemplos para el pedido, 1 de 1: el que se arma solo con el banco del HUS
    (las citas verificadas, el caso de pertinencia y cada ejemplo con su resultado).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `bloque_few_shot_para_prompt` (dentro de su
    `if solo_hus:`), con sus comentarios y en el mismo orden.

    Devuelve, con los mismos nombres, lo que `bloque_few_shot_para_prompt` lee después.
    """
    partes = [
        "",
        "═══════════════════════════════════════════════════════════════════",
        "★★★ PLANTILLA(S) JURÍDICA(S) BASE — BANCO HUS — MÁXIMA PRIORIDAD ★★★",
        "═══════════════════════════════════════════════════════════════════",
        (
            "ESTAS PLANTILLAS SON LA FUENTE OFICIAL DE LA RESPUESTA. "
            "ANULAN cualquier 'REGLA DURA' del system prompt sobre formato "
            "estándar de P1/P2/P3. El equipo jurídico del HUS aprobó cada "
            "palabra: citas, normas, sentencias, decretos, encabezado y cierre."
        ),
        # 30-09-2026 (GL-4684) — el bloque de complejidad va en el mensaje
        # del caso, no en el system prompt, así que la frase de arriba no lo
        # anulaba: pedía «SOLO 2 PÁRRAFOS» y un P1 «ESE HUS NO ACEPTA LA
        # GLOSA…». Con la plantilla y la observación de la entidad, la IA
        # cumplió todo a la vez: un párrafo propio con su encabezado y la
        # plantilla con el suyo. Dos escritos pegados (GL-4680 y GL-4684).
        (
            "ANULAN TAMBIÉN el bloque «COMPLEJIDAD DETECTADA» de más arriba: "
            "su número de párrafos, su longitud y su P1 «ESE HUS NO ACEPTA LA "
            "GLOSA…» no valen cuando hay plantilla."
        ),
        # 13-10-2026 (revisión en contra de la batería 9c39ebc3, R1-06). El
        # BLOQUE 1 trae, sin contrato que citar, su propio molde: un párrafo
        # de identificación que termina en lo objetado y la petición «POR LO
        # EXPUESTO Y CON BASE EN…». Lo mismo que el de complejidad: si la IA
        # sigue los dos (N01), el escrito sale con dos cierres y el motor
        # corta el párrafo «FRENTE A LA GLOSA…». Solo se anula el molde: los
        # datos del BLOQUE 1 siguen valiendo.
        (
            "ANULAN TAMBIÉN el molde del BLOQUE 1 para el párrafo de identificación "
            "y la petición final («POR LO EXPUESTO Y CON BASE EN…, SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA.»): el encabezado y el cierre son los de la "
            "plantilla. Los datos del BLOQUE 1 siguen valiendo."
        ),
        "",
        "CÓMO USAR LA PLANTILLA (regla EXACTA):",
        (
            "  ① COPIA EL ENCABEZADO VERBATIM. La plantilla empieza con "
            "'ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE [X]...'. NO lo cambies "
            "por el formato 'ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO "
            "DE [Y] SOBRE EL CÓDIGO...' del template estándar."
        ),
        (
            "     El escrito lleva UN SOLO encabezado «ESE HUS NO ACEPTA…»: el de "
            "la plantilla. NO escribas antes de ella un párrafo propio con otro "
            "encabezado. Caso real (GL-4680 y GL-4684): la razón clínica salió "
            "arriba con su propio «ESE HUS NO ACEPTA LA GLOSA CL0801…», seguida "
            "de la plantilla con el suyo, y el escrito se leyó como dos escritos "
            "pegados."
        ),
        (
            "  ② COPIA TODO EL CUERPO LEGAL VERBATIM — las citas a artículos, "
            "decretos y sentencias son JURÍDICAMENTE VERIFICADAS. No las "
            "reformules ni cambies los números."
        ),
        (
            "  ③ COPIA EL CIERRE VERBATIM: termina en 'SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO.' — "
            "NO agregues 'mesa de conciliación', '10 días hábiles', "
            "emails @hus.gov.co ni nada después del cierre."
        ),
    ]
    if es_pertinencia and not sin_soportes:
        partes += [
            (
                "  ④ EN ESTA GLOSA DE PERTINENCIA (CL), ADEMÁS, LA RAZÓN CLÍNICA DEL "
                "CASO (decisión del auditor del HUS, 28-09-2026). La plantilla defiende "
                "la autonomía del médico tratante, pero no contesta por qué hacía falta "
                "ESTE servicio, que es lo que la entidad objeta:"
            ),
            (
                "     • justo ANTES del cierre ('SE SOLICITA EL LEVANTAMIENTO…'), escribe "
                "UN párrafo con lo que dicen los soportes a la vista: el diagnóstico, lo "
                "que se le hizo al paciente y por qué hacía falta el servicio objetado "
                "(por ejemplo, por qué hacía falta la estancia);"
            ),
            (
                "     • empiézalo exactamente así: «FRENTE A LA GLOSA <código de la glosa> "
                "POR <valor objetado>, …», con el código y el valor del BLOQUE 1 (si el "
                "BLOQUE 1 no trae la cifra, sin el valor). La plantilla no los trae y el "
                "motor los exige. No escribas «CÓDIGO» delante del código de la glosa: el "
                "motor lo toma por el código del servicio y lo borra;"
            ),
            (
                "     • nombra el documento, la página y la fecha de donde sale cada "
                "dato, tal como aparecen en los soportes (ejemplo: 'SEGÚN LA EPICRISIS, "
                "PÁG. 1, …');"
            ),
            "     • ese párrafo NO cita normas: las normas son las de la plantilla;",
            (
                "     • si los soportes a la vista no traen esa razón, NO la inventes: "
                "escribe que la pertinencia del servicio se sustenta en los soportes "
                "clínicos que obran en el expediente, nombrando solo los documentos del "
                "bloque «SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE»; si ese bloque no "
                "está, sin nombrar ninguno."
            ),
        ]
    elif es_pertinencia:
        # 30-09-2026 (GL-4683) — sin ningún soporte a la vista no hay razón
        # clínica de dónde sacar, y la salida de respaldo de arriba («se
        # sustenta en los soportes clínicos que obran en el expediente»)
        # sería falsa. El párrafo va igual: lleva el código y el valor, y
        # es donde se contesta la observación de la entidad
        # (`lo_que_pide_la_entidad.instruccion_para_la_ia`).
        from app.services.anexos_soportes import TITULO_SIN_SOPORTES

        partes += [
            (
                "  ④ EN ESTA GLOSA DE PERTINENCIA (CL) HARÍA FALTA LA RAZÓN CLÍNICA DEL "
                "CASO, PERO LA FACTURA NO TIENE NINGÚN SOPORTE A LA VISTA (ver el aviso "
                f"«{TITULO_SIN_SOPORTES}»). Igual va un párrafo propio del caso:"
            ),
            (
                "     • justo ANTES del cierre ('SE SOLICITA EL LEVANTAMIENTO…'), UN "
                "párrafo corto sobre el servicio objetado;"
            ),
            (
                "     • empiézalo exactamente así: «FRENTE A LA GLOSA <código de la glosa> "
                "POR <valor objetado>, …», con el código y el valor del BLOQUE 1 (si el "
                "BLOQUE 1 no trae la cifra, sin el valor). No escribas «CÓDIGO» delante "
                "del código de la glosa: el motor lo toma por el código del servicio y "
                "lo borra;"
            ),
            "     • ese párrafo NO cita normas: las normas son las de la plantilla;",
            (
                "     • en ese párrafo NO inventes la razón clínica, no nombres ningún "
                "documento ni lo que dice, y no escribas que la pertinencia se sustenta "
                "en soportes que obran en el expediente: no hay ninguno a la vista. El "
                "motor le pide al auditor que agregue la razón clínica con la historia "
                "clínica antes de radicar."
            ),
        ]
    elif con_observacion:
        # 13-10-2026 (batería 9c39ebc3, N01-3, N02-2 y N02-3, NO LISTO): la
        # «única excepción» del cierre no decía cómo escribir el párrafo ni
        # qué nombrar, la CO-G01 no tiene hueco para el producto y la IA la
        # copió sin la cánula ni la dextrosa. La misma forma de la regla ④,
        # que además trae el código y el valor que la plantilla nunca trae
        # (BA-21: segundos intentos que no servían).
        _producto = (objecion or {}).get("producto")
        partes += [
            (
                "  ⑤ LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO (el bloque «LO QUE LA "
                "ENTIDAD OBJETA EN ESTE SERVICIO»). La plantilla no trae lo objetado, y el "
                "motor exige que el escrito lo nombre:"
            ),
            (
                "     • justo ANTES del cierre ('SE SOLICITA EL LEVANTAMIENTO…'), escribe "
                "UN párrafo corto que lo contesta;"
            ),
            (
                "     • empiézalo exactamente así: «FRENTE A LA GLOSA <código de la glosa> "
                "POR <valor objetado>, …», con el código y el valor del BLOQUE 1 (si el "
                "BLOQUE 1 no trae la cifra, sin el valor). La plantilla no los trae y el "
                "motor los exige. No escribas «CÓDIGO» delante del código de la glosa: el "
                "motor lo toma por el código del servicio y lo borra;"
            ),
            (
                "     • nombra lo que objeta con las palabras de la entidad"
                + (
                    f": lo que objeta es el producto del renglón, «{_producto}»"
                    if _producto
                    else ""
                )
                + "; y di por qué no procede la glosa, con los hechos del caso;"
            ),
            "     • ese párrafo NO cita normas: las normas son las de la plantilla;",
        ]
        if sin_soportes:
            partes.append(
                "     • no escribas que un documento está, reposa o consta en el expediente: "
                "esta factura no tiene soportes a la vista;"
            )
        partes.append(
            "     • el resto de la plantilla se copia tal cual: lo objetado va en ese "
            "párrafo, no dentro de las frases de la plantilla."
        )
    partes += [
        "",
        "ÚNICA PERSONALIZACIÓN PERMITIDA (los placeholders):",
        "  • Reemplazar 'LA ENTIDAD PAGADORA' o '{PAGADOR}' por el nombre real del pagador (del BLOQUE 1)",
        "  • Inyectar VALORES MONETARIOS del caso (objetado/facturado) si la plantilla deja huecos",
        "  • Inyectar NOMBRE DEL SERVICIO / CUPS del caso si la plantilla deja huecos",
        "  • NOMBRE DEL PACIENTE Y DOCUMENTO: solo si vienen en soportes PDF — si no hay PDF, OMITIR",
        "  • FECHAS DE ATENCIÓN: solo si vienen en soportes PDF — si no hay PDF, OMITIR",
    ]
    if es_pertinencia:
        partes.append(
            "  • Y el párrafo «FRENTE A LA GLOSA…» de la regla ④, sin razón clínica inventada"
            if sin_soportes
            else "  • Y el párrafo de la razón clínica del caso (regla ④)"
        )
    elif con_observacion:
        partes.append(
            "  • Y el párrafo «FRENTE A LA GLOSA…» de la regla ⑤, con lo que objeta la entidad"
        )
    partes.append("")
    for i, ej in enumerate(ejemplos, 1):
        partes.append(f"--- PLANTILLA BASE #{i} (fuente: BANCO_HUS) ---")
        partes.append(ej["argumento"])
        partes.append("--- FIN PLANTILLA ---")
        partes.append("")
    partes.append(
        "⚠ PROHIBIDO ABSOLUTO: inventar nombres de pacientes, números de "
        "documento o fechas que NO estén en los soportes PDF o en el texto "
        "de la glosa. Si el dato no existe, omitir la mención."
    )
    partes.append(
        "⚠ PROHIBIDO ABSOLUTO: re-redactar las citas legales con palabras "
        "propias. La plantilla DICE 'Artículo 87 del Decreto 2423 de 1996' "
        "— NO digas 'Art. 10 Ley 1438 de 2011' ni otras citas inventadas."
    )
    partes.append(
        "⚠ ⚠ ⚠ PROHIBIDO ABSOLUTO (mayo 2026, regla nueva): NO AGREGUES "
        "NORMAS QUE NO ESTÉN LITERALMENTE EN LA PLANTILLA. El validador "
        "del HUS marca como ERROR cualquier 'Art. X Ley Y' que no esté en "
        "el corpus normativo cargado. La plantilla YA tiene las 2-3 normas "
        "verificadas que necesitas — NO agregues 'Art. 10 Ley 1438', "
        "'Art. 15 Ley 1122', 'Art. 2 Ley 1751' ni similares. Si tu instinto "
        "es 'reforzar el argumento con más normas', RESÍSTELO: el equipo "
        "jurídico ya seleccionó las normas óptimas."
    )
    partes.append(
        "⚠ TERMINA EXACTAMENTE DONDE TERMINA LA PLANTILLA. Si la plantilla "
        "termina en 'SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO "
        "ÍNTEGRO DE LO FACTURADO.', tu respuesta termina ahí. NO agregues "
        "párrafos 'DE ACUERDO CON EL ARTÍCULO X DE LA LEY Y' después del "
        "cierre. NO agregues 'EN ESTE SENTIDO, SE DEBE TENER EN CUENTA QUE...' "
        "con citas adicionales. La plantilla está completa por diseño."
        + (
            " En esta glosa CL, lo que agregas va ANTES del cierre: el párrafo "
            + ("«FRENTE A LA GLOSA…»" if sin_soportes else "de la razón clínica")
            + " (regla ④) y, si la glosa trae varias objeciones, lo que "
            "pidan las demás reglas del caso."
            if es_pertinencia
            # 13-10-2026 — con la observación, la regla ⑤ dice cómo.
            else " Lo único que va antes del cierre es el párrafo «FRENTE A LA GLOSA…» "
            "de la regla ⑤."
            if con_observacion
            # 28-09-2026 — la única excepción fuera de CL: si el prompt trae la
            # observación de la entidad, contestarla. Sin esto las dos órdenes
            # se contradecían y la plantilla sola sale bloqueada por no
            # contestar (ver `lo_que_pide_la_entidad`).
            else " Única excepción: si más arriba viene «LO QUE LA ENTIDAD OBJETA EN "
            "ESTE SERVICIO», el párrafo corto que la contesta va justo ANTES del cierre, "
            "sin normas nuevas."
        )
    )
    partes.append("═══════════════════════════════════════════════════════════════════")
    partes.append("")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_FEW_SHOT_1}


def bloque_few_shot_para_prompt(
    ejemplos: list[dict],
    codigo: str = "",
    sin_soportes: bool = False,
    objecion: dict | None = None,
) -> str:
    """Construye el bloque de texto a anexar al user_prompt.

    Si TODOS los ejemplos vienen del banco HUS (fuente=BANCO_HUS), usa
    instrucciones de "PLANTILLA BASE" — el LLM debe usar el texto verbatim
    como esqueleto y SÓLO personalizar: nombre del servicio, valores, nombre
    del paciente, fechas (estos últimos sólo si vienen en los soportes PDF).
    En las glosas de pertinencia (`codigo` CL…) pide además un párrafo con la
    razón clínica sacada de los soportes (decisión de Yesid, 28-09-2026).
    Con `sin_soportes` (la factura no tiene ningún soporte a la vista, ver
    `anexos_soportes.aviso_de_expediente_vacio`) ese párrafo no se pide: no
    hay de dónde sacarlo, y su salida de respaldo afirmaría soportes que no hay.

    `objecion` es el reclamo de `lo_que_pide_la_entidad.lo_que_echa_de_menos`.
    Fuera de CL, si sale de la observación de la entidad, la regla ⑤ pide un
    párrafo corto antes del cierre que la contesta, con la misma forma de la ④
    (13-10-2026, batería 9c39ebc3).

    Si hay ejemplos de GOLD/HISTORICO, usa instrucciones tradicionales de
    "inspírate, no copies".
    """
    if not ejemplos:
        return ""

    solo_hus = es_modo_plantilla(ejemplos)
    # 28-09-2026, sexta corrida de la HUS0000538275. El CL0101 (GL-4653) salió
    # por tercera vez con la plantilla de autonomía médica palabra por palabra,
    # aunque la IA ya recibía la epicrisis: la plantilla no dice por qué hacía
    # falta la estancia, que es lo que la entidad objeta, y la regla de copiar
    # le prohibía decirlo. Decisión de Yesid: el cuerpo legal de la plantilla
    # se queda tal cual y se le agrega la razón clínica del caso.
    es_pertinencia = str(codigo or "").strip().upper().startswith("CL")
    con_observacion = _contesta_la_observacion(codigo, objecion)

    if solo_hus:
        # Fase 2b: movido tal cual a `_few_shot_el_bloque_del_banco_hus`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _few_shot_1 = _few_shot_el_bloque_del_banco_hus(
            con_observacion=con_observacion,
            ejemplos=ejemplos,
            es_pertinencia=es_pertinencia,
            objecion=objecion,
            sin_soportes=sin_soportes,
        )
        partes = _few_shot_1["partes"]
        if _few_shot_1["ej"] is not _NO_EXISTE:
            ej = _few_shot_1["ej"]
        if _few_shot_1["i"] is not _NO_EXISTE:
            i = _few_shot_1["i"]
        return "\n".join(partes)

    # Comportamiento original: ejemplos GOLD o HISTORICO
    partes = [
        "",
        "═══ EJEMPLOS DE DICTÁMENES GANADORES PREVIOS (mismo eps + código) ═══",
        (
            "Estos casos ANTERIORES ganaron la glosa (LEVANTADA). "
            "Úsalos como referencia de ESTILO Y ARGUMENTACIÓN, "
            "adaptándolos al caso ACTUAL con los datos del BLOQUE 1. "
            "NO copies textualmente."
        ),
        "",
    ]
    for i, ej in enumerate(ejemplos, 1):
        fuente = ej.get("fuente", "?")
        partes.append(f"--- EJEMPLO {i} (fuente: {fuente}) ---")
        partes.append(ej["argumento"])
        partes.append("--- FIN EJEMPLO ---")
        partes.append("")
    partes.append(
        "⚠ Los ejemplos son de OTROS expedientes (elegidos por similitud). "
        "Toma SOLO el ESTILO y la ESTRUCTURA jurídica. El dictamen final debe "
        "usar los DATOS DEL BLOQUE 1 del caso actual (CUPS, valor, EPS). "
        "PROHIBIDO copiar del ejemplo: folios, fechas, nombres de paciente, "
        "números de contrato, cláusulas o valores — pertenecen a otro caso y "
        "citarlos aquí sería un error verificable por la EPS."
    )
    partes.append("═══════════════════════════════════════════════════════════════════")
    partes.append("")
    return "\n".join(partes)
