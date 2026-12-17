"""Parsers y helpers de glosas (Ronda 50 Paso 9 — extraído de main.py).

Contiene:
  - _detectar_servicio_desde_texto(): heurística para extraer el nombre
    del servicio clínico del texto de la glosa.
  - _extraer_motivo_glosa(): extrae la razón humana de la objeción.
  - _concepto_glosa(): mapeo código → concepto canónico Res. 2284/2023.
  - _extraer_valores_glosa(): facturado/objetado/reconocido del texto.
  - _generar_banner_tarifa_html(): banner HTML cuando hay tarifa match.
  - _extraer_cups_servicio(): CUPS + descripción desde el texto (acepta
    códigos HUS con sufijos H/H1/-18/-16).
  - _descripcion_servicio(): descripción fallback por prefijo TA/SO/AU.

Estos helpers son usados por app.main y otros módulos (glosa_service,
ia_auditora_proactiva) para no duplicar lógica de parsing.
"""

from __future__ import annotations

import re
from typing import Optional


def _pesos(valor) -> str:
    """`2072200` → `$2.072.200`. Punto de miles, como se escribe en Colombia.

    21-08-2026. Acá se escribía `f"{_pesos(x)}"`, que produce `$2,072,200` — con
    COMA. En Colombia la coma es el separador decimal: eso se lee como dos con
    setenta y dos milésimas. Yesid lo vio en el panel de tarifa pactada y en la
    línea de «Valor en disputa». Una cifra mal escrita en una respuesta de
    glosa es una discusión que nadie quiere tener con la EPS.
    """
    return "$" + f"{int(round(float(valor or 0))):,}".replace(",", ".")


def _detectar_servicio_desde_texto(texto_glosa: str, contexto_pdf: str = "") -> Optional[str]:
    """Intenta extraer el nombre del servicio/procedimiento y el CUPS desde el texto
    de la glosa y/o los soportes adjuntos.

    Retorna una cadena tipo "ESTUDIO DE COLORACIÓN BÁSICA EN BIOPSIA (CUPS 898040)"
    cuando puede identificarlo; None en caso contrario.

    06-10-2026 (HUS0000538275, AU0601 de $804.000, aceptación). El dictamen
    decía «CORRESPONDIENTE AL SERVICIO FACTURADO CONSULTA DE (CUPS FMQ943)» y
    lo glosado era «DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230». La
    descripción salía de los soportes —una «CONSULTA DE CONTROL…» de la
    historia clínica, que nombra muchos servicios—, cortada en «CON» porque el
    corte no miraba la palabra entera. Desde ese día:
      · manda el renglón del concepto, que es lo que la entidad glosó;
      · la descripción se busca solo en el texto de la glosa, nunca en los
        soportes;
      · el corte es por palabra entera;
      · «CUPS» solo si el código está en el catálogo; si no, «CÓDIGO». Es la
        misma regla que ya aplica el escrito de defensa, porque la entidad cruza
        los CUPS contra su sistema.
    """
    if not texto_glosa and not contexto_pdf:
        return None
    renglon = _servicio_del_renglon_del_concepto(texto_glosa)
    if renglon:
        codigo, descripcion = renglon
        return f"{descripcion.upper()} ({_etiqueta_del_codigo(codigo)} {codigo.upper()})"
    fuente = (texto_glosa or "").upper()

    # 1. Buscar CUPS — reusando el extractor endurecido de este mismo módulo.
    #
    # 20-08-2026 (caso real de Yesid, COMPAÑIA MUNDIAL DE SEGUROS). Acá vivía
    # un `re.search(r"\b(\d{5,6})\b", fuente)` a secas: CUALQUIER número de
    # 5-6 dígitos quedaba como CUPS. La glosa decía "SO5801 - ausencia total de
    # soporte de la curacion, VALOR GLOSADO 100000" y el dictamen se radicaba
    # afirmando «SERVICIO FACTURADO CUPS 100000» — cien mil pesos convertidos
    # en un código de procedimiento.
    #
    # Había DOS extractores de CUPS en este archivo: `_extraer_cups_servicio`,
    # endurecido durante meses (descarta códigos de glosa, fechas sueltas,
    # fechas yyyymmdd, números de factura HUS/FE/FAC, colas de contratos como
    # "…-04958" y montos), y este de una línea, sin ningún filtro. El dictamen
    # que se radica ante la EPS usaba el de una línea.
    #
    # No se reescribe nada: se borra el duplicado y se apunta al bueno, así los
    # filtros que ya se ganaron a punta de errores reales valen también acá.
    cups, _desc_ignorada = _extraer_cups_servicio(texto_glosa, contexto_pdf)
    cups = cups or None

    # 2. Buscar una descripción de servicio después de palabras clave comunes
    desc = None
    patrones = [
        # Servicio explícito con etiqueta previa
        r"(?:SERVICIO|PROCEDIMIENTO|DESCRIPCI[ÓO]N\s+DEL\s+SERVICIO|ACTIVIDAD)\s*[:\-]\s*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ0-9 ,\-/]{5,70})",
        # Menciones clínicas típicas (cortadas antes de signos de puntuación o fin de oración)
        r"\b(CONSULTA\s+(?:DE|EN|EXTERNA|CONTROL|URGENCIA|ESPECIALIZADA)[A-ZÁÉÍÓÚÑ ,\-]{0,50})",
        r"\b(CIRUG[ÍI]A\s+(?:DE|POR|LAPAROSC[ÓO]PICA|ABIERTA)[A-ZÁÉÍÓÚÑ ,\-]{0,50})",
        r"\b(ESTUDIO\s+(?:DE|DEL|POR|EN)[A-ZÁÉÍÓÚÑ ,\-]{5,60})",
        r"\b(TOMOGRAF[ÍI]A\s+[A-ZÁÉÍÓÚÑ ,\-]{3,50})",
        r"\b(RESONANCIA\s+[A-ZÁÉÍÓÚÑ ,\-]{3,50})",
        r"\b(ECOGRAF[ÍI]A\s+[A-ZÁÉÍÓÚÑ ,\-]{3,50})",
        r"\b(BIOPSIA\s+[A-ZÁÉÍÓÚÑ ,\-]{0,50})",
        r"\b(RADIOGRAF[ÍI]A\s+[A-ZÁÉÍÓÚÑ ,\-]{3,50})",
        r"\b(HEMOGRAMA[A-ZÁÉÍÓÚÑ ,\-]{0,40})",
        r"\b(HOSPITALIZACI[ÓO]N\s+[A-ZÁÉÍÓÚÑ ,\-]{0,50})",
        r"\b(CRANEOTOM[ÍI]A[A-ZÁÉÍÓÚÑ ,\-]{0,60})",
        r"\b(APENDICECTOM[ÍI]A[A-ZÁÉÍÓÚÑ ,\-]{0,40})",
        r"\b(COLECISTECTOM[ÍI]A[A-ZÁÉÍÓÚÑ ,\-]{0,40})",
    ]
    for pat in patrones:
        m = re.search(pat, fuente)
        if m:
            desc = (m.group(1) if m.groups() else m.group(0)).strip()
            # Cortar en separadores que indican fin natural de la descripción
            desc = re.split(
                r"\s+(?:(?:COBRO|DIFERENCIA|VALOR|SIN|CON|POR\s+VALOR|MOTIVO)\b|OBSERVACI)", desc
            )[0]
            desc = re.sub(r"\s+", " ", desc).strip().rstrip(",-.")
            if 5 <= len(desc) <= 80:
                break
            desc = None

    if desc and cups:
        return f"{desc} ({_etiqueta_del_codigo(cups)} {cups})"
    if desc:
        return desc
    if cups:
        return f"{_etiqueta_del_codigo(cups)} {cups}"
    return None


def _etiqueta_del_codigo(codigo: str) -> str:
    """«CUPS» si el código está en el catálogo del motor; si no, «CÓDIGO».

    Usa la misma consulta que el escrito de defensa (`_cups_esta_en_catalogo`):
    si el catálogo no carga, se queda «CUPS», como antes.
    """
    try:
        from app.services.glosa_service import _cups_esta_en_catalogo

        return "CUPS" if _cups_esta_en_catalogo(codigo) else "CÓDIGO"
    except Exception:  # pragma: no cover - sin el servicio, como antes
        return "CUPS"


# Concepto oficial (Anexo Técnico 6 Res. 3047/2008) por código de glosa.
# Se usa mostrar en la tabla de historial. Si no hay match exacto, se usa el
# concepto por prefijo.
CONCEPTOS_CODIGOS: dict[str, str] = {
    # Tarifa (TA)
    "TA01": "Los cargos por consulta, interconsulta o atención (visita) domiciliaria, presentan diferencias con los valores pactados o establecidos por la norma",
    "TA02": "Los cargos por estancia presentan diferencias con los valores pactados o establecidos por la norma",
    "TA03": "Los cargos por honorarios (médicos o quirúrgicos) presentan diferencias con los valores pactados o establecidos por la norma",
    "TA04": "Los cargos por derechos de sala presentan diferencias con los valores pactados o establecidos por la norma",
    "TA05": "Los cargos por materiales presentan diferencias con los valores pactados o establecidos por la norma",
    "TA06": "Los cargos por medicamentos o APME presentan diferencias con los valores pactados o establecidos por la norma",
    "TA07": "Los cargos por medicamentos o APME que vienen relacionados o justificados en los soportes de cobro, presentan diferencias con los valores pactados o establecidos por la norma",
    "TA08": "Los cargos por procedimientos quirúrgicos o no quirúrgicos presentan diferencias con los valores pactados o establecidos por la norma",
    "TA09": "Los cargos por apoyo diagnóstico terapéutico presentan diferencias con los valores pactados o establecidos por la norma",
    # Soportes (SO)
    "SO01": "Faltan soportes de la atención, historia clínica o documentación exigida",
    "SO02": "Los soportes presentan inconsistencias o están incompletos",
    "SO42": "Lista de precios no aportada o insuficiente",
    # Autorización (AU)
    "AU01": "Servicio prestado sin autorización previa",
    "AU02": "Diferencia con el servicio autorizado",
    # Cobertura (CO)
    "CO01": "Servicio no incluido en el PBS o régimen aplicable",
    "CO02": "Servicio no cubierto por régimen especial",
    "CO03": "Servicio no incluido en el PBS del régimen subsidiado o contributivo",
    # Pertinencia (CL / PE)
    "CL01": "Procedimiento no pertinente según criterio clínico",
    "PE01": "Procedimiento no pertinente según criterio clínico",
    # Facturación (FA)
    "FA01": "Error formal en la facturación (código, fecha, firma)",
    "FA02": "Error en código CUPS o código no corresponde",
    # Insumos (IN)
    "IN01": "Insumos no reconocidos o no pactados",
    "IN02": "Diferencia en valor de insumos",
    # Medicamentos (ME)
    "ME01": "Medicamento no incluido en PBS o fuera de cobertura",
    "ME02": "Medicamento no justificado por fórmula médica",
}


def _extraer_motivo_glosa(texto: str) -> str:
    """Extrae solo el motivo/observación de la glosa, quitando código, concepto,
    CUPS, servicio y valores numéricos (que ya están en columnas separadas).

    Formato típico del Excel:
      CODIGO - CONCEPTO - CUPS - SERVICIO - VALOR_OBJ - MOTIVO - VALOR_ACEP
    Devuelve el último segmento TEXTUAL que no sea un código ni un valor.
    Si no logra identificarlo, devuelve el texto original.
    """
    if not texto:
        return ""
    t = texto.strip()
    partes = [p.strip() for p in t.split(" - ")]
    if len(partes) <= 2:
        return t

    def _es_descartable(p: str) -> bool:
        if not p:
            return True
        # Valor monetario o numérico puro (solo dígitos, puntos, comas, $, espacios)
        if re.fullmatch(r"[\d\.,\s\$\-]+", p):
            return True
        # Código de glosa: 2 letras mayúsculas + 2-6 dígitos (TA0801, SO0101, etc.)
        if re.fullmatch(r"[A-Z]{2}\d{2,6}", p):
            return True
        return False

    textuales = [p for p in partes if not _es_descartable(p)]
    if not textuales:
        return t
    # El motivo real suele ser el ÚLTIMO segmento textual del listado
    return textuales[-1]


def _concepto_glosa(codigo_glosa: str) -> str:
    """Devuelve la descripción oficial del Manual Único de Glosas (Anexo
    Técnico No. 3) para el código dado. Usa el catálogo completo; si no
    hay match exacto, cae al concepto interno legacy o a fallback."""
    if not codigo_glosa:
        return ""
    # 1) Catálogo oficial completo (nueva fuente de verdad)
    try:
        from app.services.catalogo_glosas import obtener_concepto

        oficial = obtener_concepto(codigo_glosa)
        if oficial:
            return oficial
    except Exception:
        pass  # adorno: sin el catálogo oficial, se usa la lista vieja
    # 2) Legacy CONCEPTOS_CODIGOS (compatibilidad)
    key = codigo_glosa[:4].upper()
    if key in CONCEPTOS_CODIGOS:
        return CONCEPTOS_CODIGOS[key]
    # 3) Fallback por prefijo de 2 letras
    prefijo = codigo_glosa[:2].upper()
    fallbacks = {
        "TA": "Diferencia tarifaria con los valores pactados o establecidos por la norma",
        "SO": "Falta de soportes o documentación requerida",
        "AU": "Ausencia o diferencia de autorización previa",
        "CO": "Servicio no incluido en cobertura",
        "CL": "Procedimiento no pertinente según criterio clínico",
        "PE": "Procedimiento no pertinente según criterio clínico",
        "FA": "Diferencia en cantidades o error administrativo en facturación",
        "SA": "Glosa por incumplimiento de indicadores del acuerdo de voluntades",
        "IN": "Diferencia o no reconocimiento de insumos",
        "ME": "Diferencia o no reconocimiento de medicamentos",
    }
    return fallbacks.get(prefijo, "Glosa sin concepto específico asignado")


# 09-09-2026 — LAS CIFRAS QUE VIENEN CON NOMBRE.
# En una FILA DE FACTURA los montos son columnas mudas
# («1,00  $247.663,00  $0,00  $247.663,00») y el último es el valor de la
# línea. En el TEXTO DE UNA GLOSA, en cambio, la entidad le pone nombre a
# cada cifra: «VALOR FACTURADO $185.000 SUPERIOR AL PACTADO $157.250». Ahí
# el último monto NO es lo facturado — es lo pactado, que es lo contrario.
_ETIQUETAS_DE_CIFRA = re.compile(
    r"\bPACTAD[OA]S?\b|\bCONTRATAD[OA]S?\b|\bRECONOCID[OA]S?\b|"
    r"\bOBJETAD[OA]S?\b|\bGLOSAD[OA]S?\b|\bACEPTA(?:D[OA]S?|MOS|N)?\b|"
    r"\bTARIFA\s+(?:PACTADA|CONTRATADA|VIGENTE)\b|\bDIFERENCIA\b|"
    # 13-10-2026 (batería 9c39ebc3, N16): «SE FACTURAN $ 57.300, SE RECONOCEN
    # $ 45.000» también le pone nombre a cada cifra.
    r"\bFACTURAN\b|\bSE\s+FACTURA\b|\bRECONOCEN?\b",
    re.IGNORECASE,
)


def _las_cifras_vienen_con_nombre(chunk: str) -> bool:
    """¿Este pedazo es prosa de glosa (cifras con nombre) o una fila de factura?

    09-09-2026, caso real de la prueba del auditor. La glosa decía:

        «VALOR FACTURADO $185.000 SUPERIOR AL PACTADO $157.250»

    y el motor leyó **$157.250 como el valor facturado** —el último monto de
    la ventana, que es la regla correcta para una fila de factura y la
    equivocada para una frase—. Con eso recomendó aceptar $105.350 en vez de
    $133.100: una diferencia de $27.750 que el hospital habría regalado, y
    calculada además sobre una cifra leída al revés.

    Cuando las cifras vienen con nombre, mandan los nombres: se devuelve
    `True` para que el que llama use los patrones etiquetados, que sí leen
    «FACTURADO» donde dice FACTURADO.
    """
    return bool(chunk) and bool(_ETIQUETAS_DE_CIFRA.search(chunk))


def _facturado_linea_cups(texto: str, cups: str) -> float:
    """Busca el valor de LÍNEA del CUPS específico en la factura.

    En facturas HUS multi-CUPS el "VALOR TOTAL ORDEN DE SERVICIO" es
    la suma de TODOS los ítems — NO sirve cuando la glosa ataca un
    CUPS puntual. Esta función busca el CUPS y toma el último monto
    monetario en su ventana cercana (que en formato HUS suele ser
    "VR ENT" — el valor entregado de esa fila).

    Retorna 0.0 si no encuentra match razonable.
    """
    if not texto or not cups:
        return 0.0
    cups_norm = re.escape(str(cups).strip().upper())
    if not cups_norm:
        return 0.0
    # Ventana de hasta 300 chars después del CUPS, recortada al primer
    # marcador de cierre de fila o bloque (otro código tipo CUPS al
    # inicio de línea, totalizadores). Sin esto en facturas multi-CUPS
    # terminamos atrapando montos de la siguiente fila o el TOTAL
    # ORDEN DE SERVICIO.
    m = re.search(cups_norm + r"(.{0,300})", texto.upper(), re.DOTALL)
    if not m:
        return 0.0
    chunk = m.group(1)
    cortes = [
        r"VALOR\s+SUBTOTAL",
        r"VALOR\s+TOTAL\s+ORDEN",
        r"VALOR\s+CUOTA",
        r"VALOR\s+ANTICIPO",
        r"NOTAS?\s+FINALES",
        r"\bTOTAL\b\s*:\s*",
        # Inicio de fila siguiente: salto de línea + código (mezcla
        # de mayúsculas, dígitos y guiones) seguido de espacio y un
        # caracter de descripción (letra mayúscula o paréntesis).
        # Captura tanto "FMQ0178-3 TRANSAMINASA" como "39147B-18 CONSULTA"
        # como "902210 HEMOGRAMA".
        r"\n\s*[A-Z0-9][A-Z0-9-]{2,12}\s+[A-ZÁÉÍÓÚÑ(]",
    ]
    for pat in cortes:
        cm = re.search(pat, chunk)
        if cm:
            chunk = chunk[: cm.start()]
    # Heurística anti-falso-positivo: una fila de factura legítima
    # tiene >= 2 valores monetarios (CANT + VR UNIT + VR PAC + VR
    # ENT, mínimo 2 con $). Si solo hay 1, casi seguro es texto de
    # glosa donde la única cifra es el OBJETADO — no el facturado.
    todos_montos = re.findall(r"\$\s*[\d][\d.,]{2,}", chunk)
    if len(todos_montos) < 2:
        return 0.0
    # Capturar todos los $<valor> del fragmento (tolera espacios).
    montos = re.findall(r"\$\s*([\d][\d\.,]{2,})", chunk)
    if not montos:
        return 0.0

    # Filtrar ceros ($0,00) y quedarnos con valores significativos.
    def _tof(s):
        s = re.sub(r"[^\d,\.]", "", s).strip(".,")  # ronda 30: recorta puntuación colgante
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        else:
            mm = re.match(r"^(\d+)[\.,](\d{1,2})$", s)
            if mm:
                s = f"{mm.group(1)}.{mm.group(2)}"
            else:
                s = s.replace(".", "").replace(",", "")
        try:
            return float(s)
        except ValueError:
            return 0.0

    valores = [_tof(x) for x in montos]
    valores = [v for v in valores if v > 0]
    if not valores:
        return 0.0
    # 09-09-2026: si las cifras del fragmento vienen con nombre, esto NO es
    # una fila de factura y la regla del «último monto» miente. Se devuelve 0
    # para que el que llama lea por las etiquetas, que es lo que corresponde.
    if _las_cifras_vienen_con_nombre(chunk):
        return 0.0
    # En facturas HUS la fila típica es "CANT  VR_UNIT  VR_PAC  VR_ENT".
    # El último monto significativo del chunk suele ser VR_ENT (valor
    # final de la línea). Si los dos últimos coinciden (cantidad=1 →
    # vr_unit == vr_ent), ambos son válidos.
    return valores[-1]


# 10-09-2026 — UN CÓDIGO NO ES PLATA.
#
# Caso real de Yesid, factura HUS0000541440. La objeción decía:
#
#     «...presentan diferencias con las cantidades que fueron FACTURADAS
#      224249-2 IOBITRIDOL 300MG/50ML (XENETIX)...»
#
# El patrón que busca «FACTURADAS <número>» se saltó el fin de renglón y
# tomó «224249», que es el CÓDIGO del medicamento, como el valor de la
# factura. El dictamen salió con un recuadro rojo diciéndole al auditor que
# «la entidad objeta $55.985.100 sobre una factura de $224.249» — cuando la
# factura de verdad valía $126.565.918.
#
# Lo peligroso no es el número: es que ese recuadro le dice al auditor que
# tiene ganado el caso sin discutir el fondo. Si lo radica, la entidad abre
# la factura, ve los $126 millones y ya no le cree nada más del escrito.
#
# Un código se reconoce por sus bordes: «224249-2» lleva pegado un guion y
# otro dígito; «FMQ6476» lleva letras delante. La plata no.
_RE_BORDE_DE_CODIGO_ANTES = re.compile(r"[A-Za-z0-9]$")
_RE_BORDE_DE_CODIGO_DESPUES = re.compile(r"^(?:-\d|[A-Za-z])")


def _es_pedazo_de_un_codigo(texto: str, ini: int, fin: int) -> bool:
    """¿El número que capturé es en realidad parte de un código?

    Mira lo que tiene pegado a los lados. Si antes hay una letra o un dígito
    («FMQ6476», «HUS541440») o después viene «-<dígito>» o una letra
    («224249-2», «20013906-1»), no es un monto: es un código de
    medicamento, de material o de factura.
    """
    antes = texto[max(0, ini - 1) : ini]
    despues = texto[fin : fin + 2]
    if antes and _RE_BORDE_DE_CODIGO_ANTES.search(antes):
        return True
    return bool(despues and _RE_BORDE_DE_CODIGO_DESPUES.search(despues))


# Las unidades que nombra la glosa («3 UNIDADES», «CANTIDAD: 2», «5 DÍAS»).
_RE_CANTIDAD_DE_UNIDADES = re.compile(
    r"\b(\d{1,3})\s*(?:UNIDAD(?:ES|\(ES\))?|D[ÍI]AS?|SESIONES?)\b"
    r"|\bCANTIDAD(?:ES)?\s*:?\s*(\d{1,3})\b",
    re.IGNORECASE,
)

# ─── Lo cobrado y lo pactado que escribe la propia entidad (MG-13, 26-10-2026) ──
# GL-6763: «se cobra $50.000 y esta pactado en $80.000». Las dos cifras se leen
# por su etiqueta; el hueco entre la etiqueta y la cifra no puede cruzar la
# etiqueta de la otra clase (en «VALOR COBRADO, ESTÁ PACTADO EN $80.000» esa
# cifra es lo pactado, no lo cobrado).
_CIFRA = r"\$?\s*(\d[\d.,]*\d(?:\s*MIL\b)?|\d+\s*MIL\b)"
# El exceso glosado («MAYOR VALOR COBRADO POR $15.000», «UN MAYOR VALOR DE…»,
# «EN EXCESO», «DIFERENCIA DE») no es lo cobrado (revisión en contra, 26-10).
_SIN_PACTO = r"(?:(?!PACTAD|CONTRATAD|CONVENID|TARIFA|MAYOR|EXCESO|DIFERENCIA)[^\d$.;]){0,40}?"
_SIN_COBRO = r"(?:(?!COBR|FACTUR)[^\d$.;]){0,40}?"
_LO_COBRADO = [
    re.compile(rf"\bSE\s+(?:COBR|FACTUR)(?:A|AN|Ó|O|ARON)\b{_SIN_PACTO}{_CIFRA}"),
    re.compile(
        rf"(?<!MAYOR )\bVALOR\s+(?:UNITARIO\s+)?(?:COBRAD|FACTURAD)[OA]S?\b"
        rf"(?:\s+POR\s+(?:\w+\s+){{0,3}})?{_SIN_PACTO}{_CIFRA}"
    ),
    re.compile(
        rf"(?<!MAYOR VALOR )\b(?:COBRAD|FACTURAD)[OA]S?\s+(?:POR\s+(?:\w+\s+){{0,3}})?"
        rf"(?:EN\s+|DE\s+)?{_CIFRA}"
    ),
]
_LO_PACTADO = [
    re.compile(
        rf"\b(?:EST[AÁ]N?|FUE|QUED[ÓO]|SE\s+ENCUENTRA)\s+(?:PACTAD|CONTRATAD|CONVENID)[OA]S?"
        rf"\s+(?:EN|A|POR)\s+{_CIFRA}"
    ),
    re.compile(rf"\bLO\s+(?:PACTAD|CONTRATAD|CONVENID)O\s+(?:ES|SON|ERA|ASCIENDE\s+A)\s+{_CIFRA}"),
    re.compile(rf"\bTARIFA\s+(?:PACTADA|CONTRATADA|CONVENIDA)\b{_SIN_COBRO}{_CIFRA}"),
    re.compile(
        rf"\bVALOR\s+(?:UNITARIO\s+)?(?:PACTAD|CONTRATAD|CONVENID)[OA]\b"
        rf"(?:(?!COBR|FACTUR)[^\d$.;]){{0,140}}?{_CIFRA}"
    ),
    re.compile(
        rf"\b(?:SUPERIOR|INFERIOR|MAYOR|MENOR)\s+(?:A\s+LA\s+TARIFA\s+PACTADA|AL?\s+(?:LO\s+)?"
        rf"(?:PACTAD|CONTRATAD)O)\s+{_CIFRA}"
    ),
]
_ALEGA_MAYOR_VALOR = re.compile(
    r"MAYOR\s+VALOR|MAYOR\s+COBRO|SUPERIOR|EXCEDE|POR\s+ENCIMA|SOBRECOSTO|SOBREFACTUR"
)


# «SE COBRA $50.000 Y $60.000»: la cifra que sigue en la lista también es de
# esa clase, y con dos ya no se afirma nada.
_SIGUE_EN_LA_LISTA = re.compile(r"\s*(?:,|Y\b|E\b)\s*\$?\s*(\d[\d.,]*\d)")


def _tiene_forma_de_plata(t: str, ini: int, fin: int) -> bool:
    """¿El número es plata? Con «$» delante, separador de miles o «MIL», y sin
    «%» detrás. Un CUPS, un código SOAT, un año, un porcentaje o el número de
    una resolución no lo son (revisión en contra del 26-10: «SOAT -10%» salía
    como $10 cobrados y «CUPS 890302» como $890.302 pactados)."""
    crudo = t[ini:fin]
    if re.match(r"\s*%", t[fin:]):
        return False
    if "MIL" in crudo or re.search(r"\d[.,]\d{3}", crudo):
        return True
    return "$" in t[max(0, ini - 3) : ini]


def _tramos_por_etiqueta(patrones: list, t: str) -> dict:
    """{inicio: (fin, valor)} de cada cifra rotulada con una de esas etiquetas."""
    from app.utils.moneda import parse_valor_cop

    vistas: dict = {}
    for p in patrones:
        for m in p.finditer(t):
            if _es_pedazo_de_un_codigo(t, m.start(1), m.end(1)):
                continue
            if not _tiene_forma_de_plata(t, m.start(1), m.end(1)):
                continue
            v = float(parse_valor_cop(m.group(1)) or 0)
            if v > 0:
                vistas.setdefault(m.start(1), (m.end(1), v))
                otra = _SIGUE_EN_LA_LISTA.match(t, m.end(1))
                if otra:
                    vistas.setdefault(
                        otra.start(1), (otra.end(1), float(parse_valor_cop(otra.group(1)) or 0))
                    )
    return vistas


def _cifras_por_etiqueta(patrones: list, t: str) -> dict:
    return {ini: v for ini, (_fin, v) in _tramos_por_etiqueta(patrones, t).items()}


def cobrado_y_pactado_de_la_glosa(texto: Optional[str]) -> Optional[dict]:
    """Lo cobrado y lo pactado que escribe la propia entidad en la glosa.

    Devuelve algo solo si hay UNA cifra distinta de cada clase:
    {cobrado, pactado, relacion: MENOR|IGUAL|MAYOR (±$1), diferencia,
    alega_mayor_valor, hay_unidades, se_contradice}. `se_contradice` es la
    glosa de «mayor valor» cuyas propias cifras dicen que lo cobrado no supera
    lo pactado; con unidades no se afirma (se compara una sola unidad, regla de
    Yesid del 05-10, GL-4919). Son cifras de la entidad, no del contrato: lo
    pactado de verdad lo dice el tarifario (pieza 3b).
    """
    t = re.sub(r"\s+", " ", (texto or "").upper())
    if not t.strip():
        return None
    cobrado = _cifras_por_etiqueta(_LO_COBRADO, t)
    pactado = _cifras_por_etiqueta(_LO_PACTADO, t)
    for pos in set(cobrado) & set(pactado):  # la misma cifra no puede ser las dos
        cobrado.pop(pos)
        pactado.pop(pos)
    vc, vp = set(cobrado.values()), set(pactado.values())
    if len(vc) != 1 or len(vp) != 1:
        return None
    c, p = vc.pop(), vp.pop()
    relacion = "IGUAL" if abs(c - p) <= 1 else ("MENOR" if c < p else "MAYOR")
    alega = bool(_ALEGA_MAYOR_VALOR.search(t))
    unidades = bool(_RE_CANTIDAD_DE_UNIDADES.search(t))
    return {
        "cobrado": c,
        "pactado": p,
        "relacion": relacion,
        "diferencia": abs(c - p),
        "alega_mayor_valor": alega,
        "hay_unidades": unidades,
        "se_contradice": alega and relacion in ("MENOR", "IGUAL") and not unidades,
    }


def sin_lo_cobrado_ni_lo_pactado(texto: Optional[str]) -> str:
    """El texto con la cifra de lo cobrado y la de lo pactado borradas.

    27-10-2026, GL-6763: «se cobra $50.000 y esta pactado en $80.000», sin
    ninguna cifra rotulada como objetada, salía con «Valor objetado: $ 50.000»
    porque el lector tomaba el primer «$». Lo facturado nunca es lo objetado
    (31-08), y lo pactado tampoco. Se borran con espacios, en su sitio y sin
    cambiar el largo, solo cuando hay UNA cifra de cada clase (la misma
    condición de `cobrado_y_pactado_de_la_glosa`); lo demás queda igual.
    """
    if not texto:
        return texto or ""
    par = cobrado_y_pactado_de_la_glosa(texto)
    t = texto.upper()
    if not par or len(t) != len(texto):
        return texto
    letras = list(texto)
    for patrones, valor in ((_LO_COBRADO, par["cobrado"]), (_LO_PACTADO, par["pactado"])):
        for ini, (fin, v) in _tramos_por_etiqueta(patrones, t).items():
            if abs(v - valor) <= 0.5:
                letras[ini:fin] = " " * (fin - ini)
    return "".join(letras)


def _extraer_valores_glosa(texto: str, cups: Optional[str] = None) -> dict:
    """Extrae valores de COP mencionados en el texto libre de la glosa.

    La EPS suele escribir "facturada por $114.900 y reconocida solo por
    $90.000, objetándose $24.900". Esta función intenta identificar esos
    tres valores con regex tolerante (acepta $, pesos, puntos, comas).

    Si se pasa `cups`, primero intenta extraer el valor de LÍNEA del
    CUPS en la factura — más preciso que el total cuando la factura
    tiene múltiples ítems. Solo cae al patrón TOTAL/SUBTOTAL si la
    búsqueda CUPS-específica falla.

    Devuelve: {facturado, reconocido, objetado}. Si no se encuentra un
    valor, queda 0.0. Siempre devuelve las tres claves.
    """
    if not texto:
        return {"facturado": 0.0, "reconocido": 0.0, "objetado": 0.0}
    t = texto.upper()

    def _val(raw: str) -> float:
        if not raw:
            return 0.0
        s = re.sub(r"[^\d,\.]", "", raw)
        # Ronda 30: puntuación pegada al monto ("$114.900,00,") dejaba una
        # coma/punto colgando que rompía el parseo → 0. Se recorta.
        s = s.strip(".,")
        if not s:
            return 0.0
        # Normalizar formato COP: si hay ambos . y , tratar como miles/decimal
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        else:
            m = re.match(r"^(\d+)[\.,](\d{1,2})$", s)
            if m:
                s = f"{m.group(1)}.{m.group(2)}"
            else:
                s = s.replace(".", "").replace(",", "")
        try:
            return float(s)
        except ValueError:
            return 0.0

    patrones_fact = [
        # Factura electrónica HUS — totalizadores al pie de la FEV.
        # "VALOR TOTAL ORDEN DE SERVICIO   $ 247.663,00"
        # "VALOR SUBTOTAL DE SERVICIOS PRESTADOS  $247.663"
        r"VALOR\s+TOTAL\s+ORDEN\s+DE\s+SERVICIO[:\s]*\$?\s*([\d][\d\.,]{3,})",
        r"VALOR\s+SUBTOTAL\s+DE\s+SERVICIOS\s+PRESTADOS[:\s]*\$?\s*([\d][\d\.,]{3,})",
        # Columna "VR ENT" (valor entregado al cliente) de la fila
        # de concepto en la factura HUS.
        r"VR\s+ENT[:\s]*\$?\s*([\d][\d\.,]{3,})",
        # Forma explícita de HUS: "VALOR UNITARIO FACTURADO POR IPS $ 206,400"
        # o "FACTURADO POR IPS $XXX" (tolera hasta 3 palabras entre POR y el valor)
        r"FACTURAD[OA]S?\s+(?:POR\s+(?:\w+\s+){0,3})?\$?\s*([\d][\d\.,]{3,})",
        # 09-09-2026: la entidad también lo escribe en pasado — «SE FACTURÓ
        # $90.000». Sin esto, la lectura por etiquetas no encontraba nada y
        # el valor facturado quedaba en cero.
        r"\bFACTUR(?:Ó|O)\b[^\d$]{0,20}\$?\s*([\d][\d\.,]{3,})",
        r"VALOR\s+(?:UNITARIO\s+)?FACTURADO[:\s]+(?:POR\s+(?:\w+\s+){0,3})?\$?\s*([\d][\d\.,]{3,})",
        r"COBRAD[OA]\s+(?:POR\s+(?:\w+\s+){0,3})?\$?\s*([\d][\d\.,]{3,})",
        # Ronda 30: '$' OBLIGATORIO — sin él "FACTURA 90228637" capturaba el
        # NÚMERO de factura como valor facturado ($90.228.637).
        r"FACTURA[:\s]+\$\s*([\d][\d\.,]{3,})",
        # 13-10-2026 (batería 9c39ebc3, N16): en presente, «SE FACTURAN
        # $ 57.300». Sin esto el prompt decía «Valor facturado: —» y la IA
        # escribió que lo facturado era la tarifa institucional de $254.500.
        # El «$» es obligatorio: «SE FACTURAN DOS CONSULTAS» (N18) no es plata.
        r"\bSE\s+FACTURA(?:N)?\s+\$\s*([\d][\d\.,]{3,})",
    ]
    patrones_rec = [
        # Patrón Famisanar/similar: "VALOR UNITARIO CONTRATADO PARA LA FECHA
        # DE PRESTACIÓN DEL SERVICIO CON EPS FAMISANAR 168,000"
        # La palabra "VALOR" o "UNITARIO" antes de CONTRATADO evita falsos
        # positivos con "TARIFA CONTRATADA CON EPS" (mención general).
        r"(?:VALOR|UNITARIO)\s+(?:UNITARIO\s+)?CONTRATAD[OA][^\d$]{0,140}\$?\s*([\d][\d\.,]{3,})",
        r"RECONOCID[OA]S?[:\s]+(?:SOLO\s+)?(?:POR\s+|EN\s+)?\$?\s*([\d][\d\.,]{3,})",
        # 15-09-2026, Dispensario, factura HUS0000545118. La entidad escribe
        # «RECONOCIDA A TARIFAS SOAT UVB COD 39140 POR VALOR DE 87.400 PESOS»:
        # entre RECONOCIDA y la cifra van la tarifa y el código, así que el
        # patrón de arriba —que exige la cifra pegada— devolvía cero. El motor
        # se quedaba sin saber cuánto había pagado la entidad, que es el dato
        # del que cuelga toda la comparación de tarifas. Se ancla a RECONOCID*
        # y se corta en el punto para no saltar a la cifra de otra oración.
        r"RECONOCID[OA]S?\b[^.;]{0,90}?POR\s+VALOR\s+DE\s+\$?\s*([\d][\d\.,]{3,})",
        r"ACEPTAD[OA]S?\s+(?:POR\s+|EN\s+)?\$?\s*([\d][\d\.,]{3,})",
        r"VALOR\s+ACEPTADO[:\s]+\$?\s*([\d][\d\.,]{3,})",
        # "PAGA $X", "CUBRE $X"
        r"PAGAD[OA]S?\s+(?:POR\s+)?\$?\s*([\d][\d\.,]{3,})",
        # 10-09-2026 — la entidad también lo escribe en pasado: «SE
        # RECONOCIÓ SOLO $90.000». El patrón de arriba busca RECONOCIDO,
        # así que esa frase daba cero. El «$» es obligatorio a propósito.
        r"RECONOCI(?:Ó|O)\s+(?:SOLO\s+)?(?:POR\s+|EN\s+)?\$\s*([\d][\d\.,]{3,})",
        r"ACEPT(?:Ó|O)\s+(?:SOLO\s+)?(?:POR\s+|EN\s+)?\$\s*([\d][\d\.,]{3,})",
        # 13-10-2026 (N16): en presente, «SE RECONOCEN $ 45.000». Con «$».
        r"\bSE\s+RECONOCE(?:N)?\s+(?:SOLO\s+)?\$\s*([\d][\d\.,]{3,})",
    ]
    patrones_obj = [
        r"OBJET[ÁA]NDOSE\s+(?:UNA\s+DIFERENCIA\s+DE\s+)?\$?\s*([\d][\d\.,]{3,})",
        r"OBJETAD[OA]S?[:\s]+(?:POR\s+)?\$?\s*([\d][\d\.,]{3,})",
        r"DIFERENCIA\s+(?:DE\s+)?\$?\s*([\d][\d\.,]{3,})",
        r"GLOSAD[OA]S?[:\s]+(?:POR\s+)?\$?\s*([\d][\d\.,]{3,})",
        # Idem, en pasado. «OBJETO» sin tilde es también un sustantivo
        # («el objeto del contrato»), por eso el «$» no es opcional.
        r"OBJET(?:Ó|O)\s+(?:POR\s+|EN\s+)?\$\s*([\d][\d\.,]{3,})",
        r"GLOS(?:Ó|O)\s+(?:POR\s+|EN\s+)?\$\s*([\d][\d\.,]{3,})",
    ]

    def _primer_match(patrones: list) -> float:
        for pat in patrones:
            for m in re.finditer(pat, t):
                if _es_pedazo_de_un_codigo(t, m.start(1), m.end(1)):
                    continue
                v = _val(m.group(1))
                if v > 0:
                    return v
        return 0.0

    # Si tenemos el CUPS conocido, JAMÁS caemos al TOTAL — caso real
    # 27-abr-2026: factura multi-CUPS HUS0000492150, parser tomaba
    # el VALOR TOTAL ORDEN DE SERVICIO de la factura completa para
    # cada uno de los 9 conceptos individuales. Eso causaba que la
    # IA aceptara montos que no debía.
    # Regla: si conozco el CUPS, busco SU línea o devuelvo 0. Nunca
    # un valor inferido que sea contaminación de otra fila.
    val_fact = 0.0
    if cups:
        val_fact = _facturado_linea_cups(t, cups)
        # 09-09-2026 — LA EXCEPCIÓN, Y ES ESTRECHA A PROPÓSITO. La regla de
        # arriba («con CUPS conocido, su línea o cero») nació de un incidente
        # real: en una factura de 9 conceptos el motor le pasaba a la IA el
        # TOTAL de la factura como valor de cada línea. Esa regla se queda.
        #
        # Pero no aplica cuando el texto no es una factura sino la frase de la
        # glosa, donde cada cifra viene con su nombre («VALOR FACTURADO
        # $185.000 SUPERIOR AL PACTADO $157.250»). Ahí no hay filas que
        # contaminar: hay etiquetas, y leerlas es más seguro que contar
        # posiciones. Sin esto el motor tomaba el pactado como facturado y
        # recomendaba aceptar una cifra calculada al revés.
        if not val_fact and _las_cifras_vienen_con_nombre(t):
            val_fact = _primer_match(patrones_fact)
    else:
        val_fact = _primer_match(patrones_fact)

    return {
        "facturado": val_fact,
        "reconocido": _primer_match(patrones_rec),
        "objetado": _primer_match(patrones_obj),
    }


def extraer_aceptacion_ips(texto: str, valor_objetado: float = 0.0) -> float:
    """Lo que el propio hospital declara ACEPTAR dentro del texto de la glosa.

    Prueba real del 05-08-2026. El texto decía: «SE OBJETA LA TOTALIDAD DE
    $2.100.000 POR FALTA DE AUTORIZACIÓN. LA IPS ACEPTA $340.000
    CORRESPONDIENTES A DOS INSUMOS NO SOPORTADOS Y CONTROVIERTE EL RESTO».
    El motor recomendó DEFENDER EL 100%: nadie leía esa frase. La aceptación
    parcial existía en el sistema, pero solo se activaba si el auditor
    escribía el monto en el formulario.

    Devuelve 0.0 cuando no hay señal, y también cuando el monto declarado
    iguala o supera lo objetado —eso ya no es parcial, es aceptación total,
    y esa decisión no se infiere de un texto—.

    OJO: esto es una SEÑAL, no una decisión. Quien mueve la plata es el
    auditor con el campo «Valor aceptado»; el sistema solo avisa. Mismo
    criterio que la extemporaneidad inferida del texto.
    """
    if not texto:
        return 0.0
    t = texto.upper()
    patrones = (
        r"(?:LA\s+)?(?:IPS|E\.?S\.?E\.?|HUS|INSTITUCION|INSTITUCIÓN|PRESTADOR)\s+"
        r"ACEPTA(?:MOS)?\b[^$\d]{0,60}\$?\s*([\d][\d\.,]{3,})",
        r"SE\s+ACEPTA(?:N)?\s+PARCIALMENTE\b[^$\d]{0,60}\$?\s*([\d][\d\.,]{3,})",
        r"ACEPTA(?:MOS)?\s+(?:EL\s+VALOR\s+DE|LA\s+SUMA\s+DE|PARCIALMENTE)\s*"
        r"\$?\s*([\d][\d\.,]{3,})",
    )
    from app.utils.moneda import parse_valor_cop

    for pat in patrones:
        m = re.search(pat, t)
        if not m:
            continue
        try:
            valor = parse_valor_cop(m.group(1))
        except (
            Exception
        ):  # adorno: un valor que no se deja leer se salta; se prueba el patrón siguiente
            continue
        if valor > 0 and (valor_objetado <= 0 or valor < valor_objetado):
            return valor
    return 0.0


#: El título del recuadro. El PDF radicable (`html_a_texto._CUADROS_DE_TRABAJO`), el
#: Formato DGH (`exportar_dgh._HEADERS_BASURA`) y la pantalla lo reconocen por este
#: comienzo para dejarlo fuera del papel: no se cambia.
TITULO_DEL_RECUADRO = "Tarifa pactada encontrada en el contrato"


def _de_referencia(tarifa: dict) -> bool:
    """¿La tarifa es la del catálogo oficial (HUS o SOAT) y no la de un contrato?"""
    from app.services.generador.tarifas import _es_del_catalogo_oficial

    return _es_del_catalogo_oficial(tarifa or {})


def _el_contrato_apartado(info_tarifa: dict) -> str:
    """La frase del contrato cuya tarifa no rigió el día del servicio, o vacío
    (`generador.tarifas.sin_la_fila_de_un_contrato_que_no_regia`)."""
    apartada = info_tarifa.get("fila_apartada")
    if not isinstance(apartada, dict) or not apartada.get("motivo"):
        return ""
    contrato = str(apartada.get("contrato_numero") or "").strip()
    try:
        valor = float(apartada.get("valor_pactado") or 0)
    except (TypeError, ValueError):
        valor = 0.0
    cual = f"del contrato {contrato}" if contrato else "del anexo cargado"
    cifra = f" ({_pesos(valor)})" if valor > 0 else ""
    return f"La tarifa {cual}{cifra} no se usó como pactada: {apartada['motivo']}."


def _generar_banner_tarifa_html(info_tarifa: dict) -> str:
    """Construye un banner HTML con los datos de la tarifa pactada y
    la recomendación de acción para el auditor. Se prepend al dictamen.

    Estilo: caja destacada verde/amarillo/rojo según la recomendación.

    17-12-2026 (HUS0000583503, Dispensario). Si la tarifa sale del catálogo oficial
    (el anexo no tiene el CUPS, o el contrato no regía el día del servicio), no es una
    tarifa pactada (MG-06): el recuadro lo dice en el título y en la tabla, y nombra el
    contrato que se apartó. Antes decía «Tarifa pactada encontrada en el contrato» y
    «Tarifa pactada en contrato» también para la de referencia.
    """
    if not info_tarifa or not info_tarifa.get("encontrada"):
        return ""
    t = info_tarifa.get("tarifa") or {}
    de_referencia = _de_referencia(t)
    rec = info_tarifa.get("recomendacion") or {}
    val_fact = info_tarifa.get("valor_facturado") or 0.0
    val_obj = info_tarifa.get("valor_objetado") or 0.0
    val_pact = info_tarifa.get("valor_pactado_calc") or 0.0

    accion = (rec.get("accion") or "REVISAR").upper()
    color_bg = {
        "DEFENDER_TOTAL": "#ecfdf5",
        "ACEPTAR_PARCIAL": "#fef3c7",
        "REVISAR": "#fee2e2",
    }.get(accion, "#f1f5f9")
    color_border = {
        "DEFENDER_TOTAL": "#10b981",
        "ACEPTAR_PARCIAL": "#d97706",
        "REVISAR": "#dc2626",
    }.get(accion, "#64748b")

    val_rec = info_tarifa.get("valor_reconocido") or 0.0
    tipo = t.get("tipo_tarifa", "VALOR_FIJO")
    factor = float(t.get("factor_ajuste") or 0.0)
    if tipo == "SOAT_PORCENTAJE":
        signo = "+" if factor > 0 else ""
        if val_pact > 0:
            pact_txt = f"SOAT {signo}{factor:.0f}% (pactado {_pesos(val_pact)})"
        elif info_tarifa.get("soat_2026"):
            # 05-10-2026: la tabla SOAT 2026 está cargada desde el 11-09. Lo
            # que no se sabe aquí es si el servicio es de 2026.
            from app.services.tarifas_oficiales import pactado_soat

            _s = info_tarifa["soat_2026"]
            _con = pactado_soat(_s["valor_pleno"], factor)
            from app.services.tarifa_lookup_service import _pct

            pact_txt = (
                f"SOAT {_pct(factor)} (SOAT 2026 del código {_s['codigo_soat']}: "
                f"{_pesos(_s['valor_pleno'])}; con el porcentaje del contrato, {_pesos(_con)}, "
                "si el servicio es de 2026)"
            )
        elif info_tarifa.get("soat_descartado"):
            # 28-10-2026 (P-123): no «a mano», que invita a usar el código descartado.
            pact_txt = (
                f"SOAT {signo}{factor:.0f}% (sin tarifa SOAT de base: el auditor descartó "
                "la equivalencia de este CUPS)"
            )
        else:
            pact_txt = (
                f"SOAT {signo}{factor:.0f}% (el CUPS no tiene un solo código SOAT con "
                "tarifa 2026: la cuenta se hace a mano)"
            )
    else:
        pact_txt = f"{_pesos(val_pact)}"

    import html as _html

    esc = _html.escape

    # Filas dinámicas de la tabla
    filas_tabla = [
        (
            "Tarifa de referencia (catálogo oficial, no pactada)"
            if de_referencia
            else "Tarifa pactada en contrato",
            f'<b style="color:#059669;">{pact_txt}</b>',
        ),
    ]
    # LO QUE FALTA TAMBIEN SE MUESTRA (24-08-2026). Antes, cuando un valor
    # llegaba en cero, la fila simplemente no se pintaba. Y en este motor el
    # cero no significa "cero pesos": significa "no se pudo leer la cifra".
    # Asi que el auditor veia la caja verde con "Tarifa pactada $915.051" y
    # "Defender 100%" sin ver de donde salia esa conclusion — porque el dato
    # que la origino era justamente el que estaba escondido. Paso en el
    # dictamen GL-204. Ahora la fila se pinta igual y dice que falta.
    _FALTA = '<span style="color:#b45309;">no registrado en el caso</span>'
    # 17-09-2026 — EL SUPUESTO, DICHO EN LA MISMA FILA. Cuando la glosa no trae
    # el facturado, el motor lo supone igual a lo objetado. Es un supuesto
    # razonable y hasta hoy salía escrito con la misma firmeza que un dato
    # leído, sosteniendo la recomendación de abajo. Ahora se ve cuál de los dos
    # es (HUS0000548808, concepto 5).
    _ASUMIDO = (
        ' <span style="color:#b45309;font-weight:600;font-size:.8em">'
        "(no se leyó de la factura: se supuso igual a lo objetado)</span>"
    )
    if val_fact > 0:
        _fact_txt = _pesos(val_fact) + (_ASUMIDO if info_tarifa.get("facturado_asumido") else "")
    else:
        _fact_txt = _FALTA
    filas_tabla.append(("Valor facturado HUS", _fact_txt))
    if val_rec > 0:
        filas_tabla.append(("Valor reconocido EPS", f"{_pesos(val_rec)}"))
    filas_tabla.append(
        (
            "Valor objetado EPS",
            f'<b style="color:#b91c1c;">{_pesos(val_obj)}</b>' if val_obj > 0 else _FALTA,
        )
    )

    tabla_html = (
        '<table style="width:100%;border-collapse:collapse;font-size:.85rem;'
        'background:white;border-radius:6px;overflow:hidden;margin-bottom:.6rem;">'
        '<tr style="background:#f8fafc;">'
        '<th style="padding:6px 10px;text-align:left;border-bottom:1px solid #e2e8f0;">Concepto</th>'
        '<th style="padding:6px 10px;text-align:right;border-bottom:1px solid #e2e8f0;">Valor</th>'
        "</tr>"
    )
    for i, (k, v) in enumerate(filas_tabla):
        bg = "#fafafa" if i % 2 else "white"
        tabla_html += (
            f'<tr style="background:{bg};">'
            f'<td style="padding:6px 10px;">{esc(k)}</td>'
            f'<td style="padding:6px 10px;text-align:right;">{v}</td>'
            "</tr>"
        )
    tabla_html += "</table>"

    # EL AVISO DE MODALIDAD, DONDE EL GESTOR LO VEA (24-08-2026). Cuando la
    # fila del catálogo se contradice a sí misma —la modalidad anuncia un
    # descuento y la fila lo declara en cero— no se puede saber si el valor
    # guardado ya lo trae aplicado. Es lo que produjo la contradicción entre
    # expedientes que encontró la auditoría: el mismo contrato y el mismo CUPS
    # leídos como «SOAT pleno» en uno y «SOAT −15 %» en otros dos. El dictamen
    # ya deja de afirmar la modalidad; acá se le dice al gestor por qué.
    aviso_html = ""
    _aviso = (info_tarifa.get("aviso_modalidad") or "").strip()
    if _aviso:
        aviso_html = (
            '<div style="background:#fffbeb;border:1px solid #fde68a;border-radius:6px;'
            'padding:.55rem .7rem;margin-bottom:.6rem;font-size:.8rem;color:#92400e;">'
            "⚠️ <b>Revise la modalidad antes de radicar.</b> " + esc(_aviso) + "</div>"
        )
    tabla_html += aviso_html

    # Interpretación SOAT base (si aplica)
    interp_html = ""
    if tipo == "SOAT_PORCENTAJE":
        soat_hus = rec.get("soat_base_hus") or 0.0
        soat_eps = rec.get("soat_base_eps") or 0.0
        if soat_hus > 0 or soat_eps > 0:
            interp_html = (
                '<div style="padding:10px 12px;background:#eff6ff;border-radius:6px;'
                "font-size:.82rem;color:#1e3a8a;margin-bottom:.5rem;"
                'border-left:3px solid #3b82f6;">'
                "<b>🔍 Interpretación SOAT base del CUPS (calculada):</b><br>"
                f"• <b>HUS</b>: asumiendo {_pesos(val_fact)} × {1 + factor / 100:.3f} "
                f"→ SOAT base = <b>{_pesos(soat_hus)}</b><br>"
                f"• <b>EPS</b>: asumiendo {_pesos(val_rec)} × {1 + factor / 100:.3f} "
                f"→ SOAT base = <b>{_pesos(soat_eps)}</b><br>"
                "→ Verificar el valor SOAT oficial del CUPS en el <i>Manual "
                "Tarifario SOAT 2026 — Circular Externa 047 de 2025 MinSalud "
                "(UVB 2026 = $12.110)</i>. Fórmula: valor_pesos = Tarifa_UVB × "
                "$12.110, ajustado a centena más próxima."
                "</div>"
            )

    # 17-12-2026: el título empieza siempre igual (`TITULO_DEL_RECUADRO`), para que el
    # papel lo siga quitando; con la tarifa de referencia dice que pactada no hay.
    titulo = (
        f"{TITULO_DEL_RECUADRO}: ninguna. Se muestra la de referencia del catálogo oficial"
        if de_referencia
        else TITULO_DEL_RECUADRO
    )
    apartado = _el_contrato_apartado(info_tarifa)
    apartado_html = (
        '<div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:6px;'
        'padding:.55rem .7rem;margin-bottom:.6rem;font-size:.8rem;color:#1e3a8a;">'
        "ℹ️ " + esc(apartado) + "</div>"
        if apartado
        else ""
    )

    return f"""
<div style="margin:0 0 1rem 0;padding:14px 18px;background:{color_bg};
            border-left:5px solid {color_border};border-radius:8px;
            font-family:system-ui,sans-serif;line-height:1.5;">
  <div style="font-size:1rem;font-weight:700;margin-bottom:.5rem;color:#1e293b;">
    📋 {esc(titulo)} · {esc(rec.get("titulo", ""))}
  </div>
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));
              gap:.4rem .9rem;font-size:.85rem;margin-bottom:.5rem;">
    <div><b>CUPS:</b> {esc(str(t.get("codigo_cups") or "—"))}</div>
    <div><b>EPS:</b> {esc(str(t.get("eps") or "—"))}</div>
    <div><b>Contrato:</b> {esc(str(t.get("contrato_numero") or "—"))}</div>
    <div><b>Modalidad:</b> {esc(str(t.get("modalidad") or "—"))}</div>
  </div>
  <div style="font-size:.82rem;color:#334155;margin-bottom:.6rem;">
    <b>Descripción contrato:</b> {esc(str(t.get("descripcion") or "—"))}
  </div>
  {tabla_html}
  {apartado_html}
  {interp_html}
  <div style="padding:10px 12px;background:white;border-radius:6px;
              font-size:.85rem;color:#0f172a;">
    <b>💡 Recomendación:</b> {esc(rec.get("razon", ""))}
  </div>
  <div style="font-size:.72rem;color:#64748b;margin-top:.5rem;">
    Fuente: {esc(str(t.get("fuente_archivo") or "contrato"))}
    {("· Vigencia hasta: " + esc(t["vigencia_hasta"][:10])) if t.get("vigencia_hasta") else ""}
  </div>
</div>
"""


# El renglón de un concepto, como lo arma la pantalla del lote
# (`cargarConceptoDeFactura`: «CÓDIGO - nombre - CUPS x - servicio - Valor
# objetado: $ … - observación», unido con « - ») y el reanálisis del servidor
# (lo mismo, unido con « — »). Lo que va entre el código y «Valor objetado» es
# la descripción del servicio que la entidad glosó.
# Segunda revisión (24-09): el código tiene que llevar algún número («CUPS
# REPORTADO - …» no es un código), y la descripción es UN solo tramo: en los
# conceptos vinculados del reanálisis la observación de la EPS va antes del
# «Valor objetado», y sin ese límite salía escrita como nombre del servicio.
_RENGLON_DEL_CONCEPTO = re.compile(
    r"\bCUPS\s*:?\s*(?P<codigo>(?=[A-Z0-9.\-]*\d)[A-Z0-9][A-Z0-9.\-]{1,24})\s+[-–—]\s+"
    # 11-11-2026 (batería masiva): también «… - Valor facturado: $ X - Valor
    # objetado: $ Y», que es como lo escribe quien pega los dos valores (450 de los
    # 500 casos de la batería 4, B17 de la 1). Sin leerlo, el motor no sabía cuál
    # era el servicio del renglón y tomaba su CUPS por «el alternativo que propone
    # la EPS» (`analizador_motivo_eps`).
    r"(?P<descripcion>(?:(?!\s[-–—]\s)[^\n]){3,200}?)\s+[-–—]\s+VALOR\s+(?:OBJETADO|FACTURADO)\b",
    re.IGNORECASE,
)

# 03-11-2026 (glosa #5119, COMPAÑIA MUNDIAL SOAT, SO0201). El mismo renglón como
# lo guarda la importación del Excel de recepción
# (`recepcion_service.componer_texto_desde_conceptos`), en su propia línea:
# «Servicio/CUPS: 39143 — CONSULTA DE CONTROL…». Sin leerlo, el extractor se
# quedó con el primer número de seis cifras del texto, el 731101 de la línea
# «Centro de costo:», y el escrito salió «Servicio objetado: CONSULTA EXTERNA
# ESPECIALIZADA CÓDIGO 731101».
_RENGLON_DEL_LOTE = re.compile(
    r"^[ \t]*SERVICIO/CUPS[ \t]*:[ \t]*"
    r"(?P<codigo>(?=[A-Z0-9.\-]*\d)[A-Z0-9][A-Z0-9.\-]{1,24})[ \t]+[-–—][ \t]+"
    # El «($ 79.100)» del final es el valor del renglón en un bloque que junta
    # varios (abajo), no parte del nombre del servicio.
    r"(?P<descripcion>[^\n]{3,200}?)(?:[ \t]+\(\$[ \t]*\d[\d.,]*\))?[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)

# 01-12-2026 (Yesid: «HAZ LO DE JUNTAR LOS CONCEPTOS REPETIDOS»). La importación junta
# en un solo bloque los renglones de la factura con la misma glosa, con la regla de
# «⚡ Analizar todos» (MG-24, `respuesta_del_concepto.llave_del_grupo`): la GL-7063 de
# MUNDIAL traía 129 conceptos y su texto se cortaba en 30.000 letras. El bloque dice
# cuántos renglones junta, y cada servicio va en su línea con su propio valor:
#     CONCEPTO 3: CO0701 — <causal>
#     Renglones con esta misma glosa: 2
#     Servicio/CUPS: 39143 — CONSULTA DE CONTROL… ($79.100)
#     Servicio/CUPS: 39145 — CONSULTA DE CONTROL… ($60.000)
#     Valor objetado: $139.100
#     Observación EPS: <la observación, una sola vez>
# Lo escribe `recepcion_service.componer_texto_desde_conceptos`; estas dos funciones lo
# leen para quien necesita cada renglón con su valor.
RENGLONES_CON_LA_MISMA_GLOSA = "Renglones con esta misma glosa"
_RENGLONES_DEL_BLOQUE = re.compile(
    rf"^[ \t]*{RENGLONES_CON_LA_MISMA_GLOSA}[ \t]*:[ \t]*(?P<n>\d+)[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_SERVICIO_CON_SU_VALOR = re.compile(
    r"^[ \t]*SERVICIO/CUPS[ \t]*:[ \t]*"
    r"(?P<codigo>(?=[A-Z0-9.\-]*\d)[A-Z0-9][A-Z0-9.\-]{1,24})"
    r"(?:[ \t]+[-–—][ \t]+(?P<descripcion>[^\n]*?))?"
    r"[ \t]+\(\$[ \t]*(?P<valor>\d[\d.,]*)\)[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_VALOR_DEL_SERVICIO = re.compile(
    r"^([ \t]*SERVICIO/CUPS[ \t]*:[^\n]*?)[ \t]+\(\$[ \t]*\d[\d.,]*\)[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)


def renglones_del_bloque(bloque: str) -> list[dict[str, str]] | None:
    """Los renglones de un bloque que junta varios con la misma glosa: código,
    descripción y valor (como texto) de cada servicio. None si el bloque no es de
    esos. [] si dice N renglones y no se leen los N: no se adivina cuáles faltan."""
    m = _RENGLONES_DEL_BLOQUE.search(bloque or "")
    if not m:
        return None
    renglones = [
        {
            "codigo": s.group("codigo").strip(),
            "descripcion": (s.group("descripcion") or "").strip(),
            "valor": s.group("valor"),
        }
        for s in _SERVICIO_CON_SU_VALOR.finditer(bloque)
    ]
    return renglones if len(renglones) == int(m.group("n")) else []


def sin_los_valores_de_los_renglones(texto: str) -> str:
    """El texto sin el «($ N)» de cada servicio de un bloque agrupado. Para leer las
    cifras del bloque (lo facturado que dice la observación, el total objetado) sin
    confundirlas con las de cada renglón."""
    return _VALOR_DEL_SERVICIO.sub(r"\1", texto or "")


# La línea del centro de costo de ese mismo texto («Centro de costo: 731101 -
# CONSULTA EXTERNA ESPECIALIZADA»): su número nunca es el del servicio.
_CENTRO_DE_COSTO_DEL_LOTE = re.compile(
    r"^[ \t]*CENTRO[ \t]+DE[ \t]+COSTO[ \t]*:[ \t]*(?P<codigo>[A-Z0-9]+)",
    re.IGNORECASE | re.MULTILINE,
)

# Fila pegada de Excel (columnas por tabulador). El CUPS va en la columna que
# tiene forma de CUPS y está en la secuencia «código → nombre del servicio (en
# mayúsculas) → valor». Así se distingue el CUPS real del consecutivo/factura
# de la segunda columna. Caso real de Yesid (FA5802 de FAMISANAR, 20-10-2026):
# la fila traía «FA5802 ⇥ 1512177 ⇥ concepto ⇥ 039101H ⇥ INYECCIÓN… ⇥ $…», y el
# motor tomaba 1512177 (la 2.ª columna) en vez de 039101H.
_FORMA_DE_CUPS_EN_COLUMNA = re.compile(r"^[A-Z]{0,3}\d{4,8}[A-Z]?\d{0,2}(?:-\d{1,3})?$")


def _columna_parece_nombre_de_servicio(campo: str) -> bool:
    """¿La columna es el NOMBRE del servicio (en mayúsculas), no el concepto?"""
    letras = [c for c in (campo or "") if c.isalpha()]
    if len(letras) < 6:
        return False
    return sum(1 for c in letras if c.isupper()) / len(letras) >= 0.7


def _columna_parece_plata(campo: str) -> bool:
    """¿La columna es un valor en pesos ($ 1.738.100 / 1.738.100)?"""
    c = (campo or "").strip()
    if "$" in c:
        return True
    return bool(re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?", c))


def _servicio_del_renglon_del_concepto(texto_glosa: str, cups: str = "") -> tuple[str, str] | None:
    """(código, descripción) del servicio según el renglón del concepto, o None.

    Si la glosa trae varios renglones, solo sirve el del código que ya se
    conoce; sin ese dato no se adivina cuál es.
    """
    renglones = [
        (m.group("codigo").strip(), m.group("descripcion").strip(" .,;:–—-"))
        for patron in (_RENGLON_DEL_CONCEPTO, _RENGLON_DEL_LOTE)
        for m in patron.finditer(texto_glosa or "")
    ]
    # Varios renglones del mismo servicio (un bloque que junta los días de una misma
    # estancia, 01-12-2026) son ese servicio: no hay nada que adivinar.
    if len(renglones) == 1 or (renglones and len(set(renglones)) == 1):
        return renglones[0]
    conocido = (cups or "").strip().upper()
    for codigo, descripcion in renglones:
        if conocido and codigo.upper() == conocido:
            return codigo, descripcion
    return None


# Un CUPS tiene seis caracteres: seis dígitos (895100) o tres dígitos, una
# letra y dos dígitos (129A02, las estancias). Los códigos de material y de
# medicamento del renglón (FMQ0899-1, 1982214-2) no tienen esa forma: esos se
# siguen escribiendo como «código», no como CUPS (GL-4681, GL-4917).
_FORMA_DE_CUPS_DEL_RENGLON = re.compile(r"\d{6}|\d{3}[A-Z]\d{2}")


def tiene_forma_de_cups(codigo: str) -> bool:
    """¿El código tiene la forma de un CUPS (895100, 129A02)?"""
    return bool(_FORMA_DE_CUPS_DEL_RENGLON.fullmatch((codigo or "").strip().upper()))


def cups_que_escribio_la_entidad(texto_glosa: str) -> str:
    """El CUPS que la entidad puso en el renglón de su glosa, o «».

    13-10-2026 (batería 9c39ebc3, N12-2). El «catálogo CUPS» con que el motor
    verifica es la tabla de homologación CUPS-SOAT, y no trae el 895100
    (electrocardiograma), que la FOMAG glosó con ese código. El revisor de
    citas lo daba por inexistente y gastaba un segundo intento de la IA; la
    red de los CUPS le quitaba el rótulo con un aviso falso, y la del código
    de la glosa lo borraba si la IA escribía «CÓDIGO 895100».

    Es el código del renglón del concepto («CUPS X - servicio - Valor
    objetado…») y solo ese, no cualquier número del texto; y solo si tiene la
    forma de un CUPS. Si la glosa trae varios renglones no se adivina cuál.
    """
    renglon = _servicio_del_renglon_del_concepto(texto_glosa or "")
    codigo = (renglon[0] if renglon else "").strip().upper()
    return codigo if tiene_forma_de_cups(codigo) else ""


def _extraer_cups_servicio(
    texto_glosa: str, contexto_pdf: str = "", montos_excluir=None
) -> tuple[str, str]:
    """Extrae tupla (CUPS, descripción_servicio) desde el texto de la glosa/PDF.

    PRIORIDAD para el CUPS:
      0. El código del renglón del concepto («CUPS X - servicio - Valor
         objetado…»), si el texto trae uno solo.
      1. En el TEXTO DE LA GLOSA, buscar un número de 4-8 dígitos delimitado
         por guiones/espacios después del código del tipo (FA0202 - ... - 890602 - ...).
      2. Si no, cualquier número 5-6 dígitos EN EL TEXTO DE LA GLOSA.
      3. Nunca como último recurso mirar el PDF (allí hay números de ingreso,
         HC, folio que no son CUPS).

    Retorna ("", "") si no logra identificarlos.
    """
    if not texto_glosa and not contexto_pdf:
        return "", ""

    cups = ""
    # Códigos de glosa (NO son CUPS) — TA0801, SO0101, FA0202, CO0301, etc.
    # Si el regex captura uno de estos, lo descartamos y seguimos buscando.
    #
    # 05-08-2026: la tabla estaba incompleta y por ahí entraba el defecto.
    # Faltaban DE (devoluciones), RE (códigos de respuesta) y SA (acuerdos),
    # así que "DE1601 FACTURA DEVUELTA…" dejaba "DE1601" en la ranura del
    # CUPS ANTES de que la IA escribiera una palabra: después el dictamen
    # hablaba del «servicio facturado con CUPS DE1601». También entraba la
    # variante mutilada de una sola letra —"O0201" es "SO0201" al que se le
    # perdió la S al copiar y pegar—.
    #
    # Efecto en cadena, que vale la mitad del arreglo: al quedar el CUPS
    # vacío, el servicio pasa a «NO IDENTIFICADO» y el prompt vuelve a
    # encender solo el aviso que ya existía para ese caso.
    GLOSA_CODES = re.compile(
        r"^(?:TA|SO|FA|CO|CL|PE|AU|IN|ME|SE|EX|DE|RE|SA)\d{2,4}$"
        r"|^[A-Z]\d{4}$"
    )

    # Ronda 2 (12-jun-2026): fechas y facturas se colaban como CUPS.
    # Evidencia real: "CUPS 2026-04" (el regex del paso 1 capturaba "2026"
    # + sufijo "-04" de la fecha 2026-04-15) y "CUPS HUS0000522871" (número
    # de FACTURA). Exclusiones espejo de
    # contexto_contractual_enriquecido.es_cups_descartable — duplicadas
    # adrede: app/utils es capa hoja y no importa app/services.
    FECHA_COMO_CUPS = re.compile(r"^\d{4}-\d{1,2}(?:-\d{1,2})?$")
    ANIO_COMO_CUPS = re.compile(r"^(?:19|20)\d{2}$")
    # Ronda 3 (16-jun-2026): "20260511" (yyyymmdd) entraba como CUPS válido.
    FECHA_YYYYMMDD_COMO_CUPS = re.compile(
        r"^(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])$"
    )
    fechas_en_texto = re.findall(
        r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b", texto_glosa or ""
    )

    # 05-08-2026 (OT-006): la glosa de AURORA no traía ningún CUPS y el
    # dictamen salió con "CUPS 04958" — la cola del contrato que citaba la
    # propia EPS, "S-13-1-03-1-04958". Un número que vive DENTRO de un código
    # compuesto por guiones o barras (contratos, actas, radicados) es un
    # pedazo de ese código, no un procedimiento.
    CODIGOS_COMPUESTOS = re.compile(r"\b[A-Z0-9]+(?:[-/][A-Z0-9]+){2,}\b", re.IGNORECASE)
    compuestos_en_texto = [
        c.upper() for c in CODIGOS_COMPUESTOS.findall(f"{texto_glosa or ''} {contexto_pdf or ''}")
    ]
    # 03-11-2026 (glosa #5119): el centro de costo del lote no es un servicio.
    centros_de_costo = {
        m.group("codigo").upper() for m in _CENTRO_DE_COSTO_DEL_LOTE.finditer(texto_glosa or "")
    }

    # Ronda 30: montos del formulario (valor objetado/aceptado) que NUNCA
    # deben confundirse con un CUPS. En glosas sin CUPS explícito, un valor
    # suelto entre guiones ("... - 149000 - ...") entraba como CUPS "149000".
    _montos_norm = set()
    for _m in montos_excluir or ():
        try:
            _mi = int(round(float(_m)))
            if _mi > 0:
                _montos_norm.add(str(_mi))
        except (TypeError, ValueError):
            pass  # adorno: un monto que no es número no se excluye

    # 20-08-2026 (caso real de Yesid, COMPAÑIA MUNDIAL DE SEGUROS): la glosa
    # decía "SO5801 - existe ausencia total de soporte de la curacion, VALOR
    # GLOSADO 100000" y el dictamen salió afirmando «SERVICIO FACTURADO CUPS
    # 100000». Cien mil pesos convertidos en un código de procedimiento.
    #
    # El filtro de arriba (montos_excluir) solo cubre las cifras que el gestor
    # escribió en el formulario. Esta cifra venía DENTRO del texto de la glosa,
    # y el formulario traía otra distinta ($40.000 aceptados), así que no
    # coincidía con nada y pasaba derecho.
    #
    # Si la propia glosa dice que ese número es plata, es plata. No hay que
    # adivinarlo: lo dice el renglón.
    _PALABRA_DE_PLATA = re.compile(
        r"(?:valor(?:es)?|monto|cuant[íi]a|suma|importe|total|glosad[oa]|"
        r"objetad[oa]|aceptad[oa]|facturad[oa]|pagad[oa]|descontad[oa]|"
        r"pesos|cop|\$)\s*(?:de\s+|por\s+|en\s+)?[:\s]*$",
        re.IGNORECASE,
    )

    def _lo_llaman_plata(token: str) -> bool:
        """¿El texto presenta ese número como un valor en pesos?"""
        for cuerpo in (texto_glosa or "", contexto_pdf or ""):
            for m in re.finditer(re.escape(token), cuerpo):
                antes = cuerpo[max(0, m.start() - 40) : m.start()]
                if _PALABRA_DE_PLATA.search(antes):
                    return True
        return False

    # 12-11-2026 (prueba y error de «Analizar», punto 15): «Factura 991012»
    # salía como «CUPS 991012». Un número de factura sin el prefijo HUS pasaba
    # todos los filtros. Si el propio texto dice que ese número es la factura
    # o el radicado, no es un procedimiento.
    _PALABRA_DE_FACTURA = re.compile(
        r"(?:factura|fact\.?|fv|radicado|radicaci[oó]n)"
        r"(?:\s+(?:de\s+venta|electr[oó]nica))?"
        r"\s*(?:n[uú]mero|nro\.?|no\.?|n[°º])?\s*[:#\-]?\s*$",
        re.IGNORECASE,
    )

    def _lo_llaman_factura(token: str) -> bool:
        """¿El texto presenta ese número como una factura o un radicado?"""
        cuerpo = texto_glosa or ""
        for m in re.finditer(re.escape(token), cuerpo):
            if _PALABRA_DE_FACTURA.search(cuerpo[max(0, m.start() - 40) : m.start()]):
                return True
        return False

    def _es_cups_valido(token: str, minimo_de_digitos: int = 4) -> bool:
        if not token or GLOSA_CODES.match(token):
            return False
        tu = token.upper()
        # (0) coincide EXACTO con un valor monetario del caso → es plata, no CUPS
        if tu in _montos_norm:
            return False
        # (0') el propio texto lo presenta como plata ("valor glosado 100000")
        if _lo_llaman_plata(token):
            return False
        # (0'') o como la factura o el radicado («Factura 991012»)
        if _lo_llaman_factura(token):
            return False
        # (a) fecha "2026-04" / "2026-04-15" y (c) año suelto 19xx/20xx
        if FECHA_COMO_CUPS.match(tu) or ANIO_COMO_CUPS.match(tu):
            return False
        # (a') fecha "20260511" yyyymmdd pegada (ronda 3, 16-jun-2026).
        if FECHA_YYYYMMDD_COMO_CUPS.match(tu):
            return False
        # (b) prefijo de factura HUS/FE/FAC + dígitos ("HUS0000522871").
        # FMQ/FMO siguen siendo códigos institucionales válidos del HUS.
        for pref in ("HUS", "FE", "FAC"):
            if tu.startswith(pref) and len(tu) > len(pref) and tu[len(pref)].isdigit():
                return False
        # (d) fragmento de una fecha del texto ("2026-04" ⊂ "2026-04-15")
        if any(tu in f for f in fechas_en_texto):
            return False
        # (e) pedazo de un código compuesto: contrato, acta o radicado
        # ("04958" ⊂ "S-13-1-03-1-04958"). El token completo sí puede serlo
        # —hay CUPS con sufijo del HUS—, lo que se descarta es el fragmento.
        if any(tu != c and tu in c for c in compuestos_en_texto):
            return False
        # (f) el centro de costo de la línea «Centro de costo:» del lote
        if tu in centros_de_costo:
            return False
        # Debe tener al menos 4 dígitos (CUPS reales son 4-8 dígitos)
        digitos = sum(1 for c in token if c.isdigit())
        return digitos >= minimo_de_digitos

    # 0) El código del RENGLÓN DEL CONCEPTO. 24-09-2026, factura HUS0000538275
    # del Dispensario (GL-4639 y GL-4641). La pantalla del lote arma cada
    # concepto como «CÓDIGO - causal - CUPS x - servicio - Valor objetado: $ …
    # - observación». Los pasos de abajo exigen cuatro cifras seguidas y no
    # leían «CUPS FMQ943» ni «CUPS 129A02H»: del AU0601 se quedaron con 2230, la
    # REFERENCIA del drenaje («SIN CONECTOR-REF: 2230»), y del CL0101 con nada.
    # La IA recibió «CUPS: 2230» y «el procedimiento facturado», y defendió lo
    # que le dijeron.
    #
    # Solo manda en ESA posición —rotulado, seguido del servicio y del «Valor
    # objetado»—, y solo si el texto trae un único renglón así. Un «CUPS X»
    # suelto en cualquier otra parte no: la revisión corta encontró que en la
    # observación de la entidad («SE RECONOCE COMO CONSULTA DE CONTROL CUPS
    # 890301», «DEBE FACTURARSE CON CUPS 890302») o en «RESOLUCIÓN CUPS 2641»
    # le ganaba al código facturado. Pasa por los mismos filtros de siempre;
    # solo se aceptan tres cifras en vez de cuatro, porque el renglón ya dice
    # qué es.
    if texto_glosa:
        _renglon = _servicio_del_renglon_del_concepto(texto_glosa)
        if _renglon and _es_cups_valido(_renglon[0].upper(), minimo_de_digitos=3):
            cups = _renglon[0].upper()

    # 0b) FILA PEGADA DE EXCEL (columnas por tabulador). El CUPS es la columna
    # con forma de CUPS que va en la secuencia «código → nombre del servicio
    # (en mayúsculas) → valor en pesos». Sin esto, el paso 1 agarraba el PRIMER
    # número de la fila —la 2.ª columna, que es el consecutivo/factura— y se
    # saltaba el CUPS real. Caso real de Yesid (FA5802 de FAMISANAR, 20-10-2026):
    # «FA5802 ⇥ 1512177 ⇥ concepto ⇥ 039101H ⇥ INYECCIÓN… ⇥ $ 1.738.100» salía
    # con CUPS 1512177. La secuencia código→servicio→valor es específica: no
    # confunde el consecutivo (su columna siguiente es el concepto, en
    # minúsculas) ni el grupo del final (no va seguido de servicio y valor).
    if texto_glosa and not cups and "\t" in texto_glosa:
        campos = [c.strip() for c in texto_glosa.split("\t")]
        for i in range(len(campos) - 2):
            tok = campos[i].upper()
            if (
                _FORMA_DE_CUPS_EN_COLUMNA.match(tok)
                and _es_cups_valido(tok)
                and _columna_parece_nombre_de_servicio(campos[i + 1])
                and _columna_parece_plata(campos[i + 2])
            ):
                cups = tok
                break

    # 1) Patrón específico del formato de glosa: "- 890602 -" o "- 890602 ESTUDIO…"
    # Acepta también sufijos alfanuméricos del HUS: "372301H", "039001H1",
    # "39147B-18", "FMQ6296", "19914262-04" (medicamentos CUM), etc.
    if texto_glosa and not cups:
        # Itera todos los matches; toma el primero que NO sea código de glosa
        for m in re.finditer(
            r"(?:^|\s|[-·,])\s*([A-Z]{0,3}\d{4,8}[A-Z]?\d{0,2}(?:-\d{1,3})?)\s*(?:[-·,]|\s+[A-ZÁÉÍÓÚÑ])",
            texto_glosa,
        ):
            cand = m.group(1)
            if _es_cups_valido(cand):
                cups = cand
                break

    # 2) Si no, cualquier número de 5-6 dígitos (con sufijo opcional) en el
    # texto de la glosa. Acepta "890202", "372301H", "39147B-18".
    if not cups and texto_glosa:
        for m in re.finditer(r"\b(\d{5,6}[A-Z]?\d{0,2}(?:-\d{1,3})?)\b", texto_glosa):
            cand = m.group(1)
            if _es_cups_valido(cand):
                cups = cand
                break
        if not cups:
            # Medicamentos tipo "19914262-04" o "FMQ6296"
            for m in re.finditer(r"\b([A-Z]{3}\d{4,8}|\d{7,10}-\d{1,3})\b", texto_glosa):
                cand = m.group(1)
                if _es_cups_valido(cand):
                    cups = cand
                    break

    # Nota: NO usamos el PDF para extraer CUPS porque contiene otros números
    # (ingreso, historia clínica, folio) que no son CUPS. Si el texto de la
    # glosa no lo tiene, mejor devolver vacío.

    fuente = f"{texto_glosa}\n{contexto_pdf}"
    servicio = ""
    # 13-11-2026 (prueba de «Analizar» con los escritos reales de la batería «al
    # límite»). Con el CUPS ya leído, la descripción sale del MISMO renglón
    # («CUPS 868703 - GLUTEOPLASTIA DE AUMENTO CON DISPOSITIVO - Valor objetado:
    # $ …»). Antes se buscaba solo por palabras sueltas en todo el texto, y gana
    # la primera que aparece, sea de la causal que sea: en las glosas de varias
    # causales (L086 a L089) quedaba guardado «ESTUDIO FIRMADA POR EL
    # RADIOLOGO - CUPS», un pedazo de la causal SO0803, y el Excel radicable lo
    # ponía en la columna del servicio. En 93 de los 100 casos de la batería 5
    # lo guardado no era el servicio del renglón (casi siempre quedaba vacío).
    # Sin renglón para ese CUPS, se busca como antes.
    if cups and texto_glosa:
        _renglon_del_cups = _servicio_del_renglon_del_concepto(texto_glosa, cups)
        if _renglon_del_cups and _renglon_del_cups[0].upper() == cups.upper():
            servicio = re.sub(r"\s+", " ", _renglon_del_cups[1]).strip().rstrip(",-.")[:200]
    # Buscar descripción del servicio con patrones comunes
    for pat in [
        r"(?:SERVICIO|PROCEDIMIENTO|DESCRIPCI[ÓO]N)\s*[:\-]\s*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ0-9 ,\-/]{5,120})",
        r"\b(CONSULTA\s+[A-ZÁÉÍÓÚÑ ,\-]{3,100})",
        r"\b(CIRUG[ÍI]A\s+[A-ZÁÉÍÓÚÑ ,\-]{3,100})",
        r"\b(ESTUDIO\s+[A-ZÁÉÍÓÚÑ ,\-]{3,100})",
        r"\b(TOMOGRAF[ÍI]A\s+[A-ZÁÉÍÓÚÑ ,\-]{3,80})",
        r"\b(RESONANCIA\s+[A-ZÁÉÍÓÚÑ ,\-]{3,80})",
        r"\b(ECOGRAF[ÍI]A\s+[A-ZÁÉÍÓÚÑ ,\-]{3,80})",
        r"\b(BIOPSIA[A-ZÁÉÍÓÚÑ ,\-]{0,80})",
        r"\b(ACETAMINOFEN[A-ZÁÉÍÓÚÑ0-9 ,\-/]{0,80})",
    ]:
        if servicio:  # ya salió del renglón de su CUPS
            break
        m = re.search(pat, fuente, re.IGNORECASE)
        if m:
            servicio = (m.group(1) if m.groups() else m.group(0)).strip()
            servicio = re.split(r"\s+(?:COBRO|DIFERENCIA|MAYOR|VALOR|MOTIVO)", servicio)[0]
            servicio = re.sub(r"\s+", " ", servicio).strip().rstrip(",-.")[:200]
            break

    return cups, servicio


def _descripcion_servicio(codigo_glosa: str, texto_glosa: str = "", contexto_pdf: str = "") -> str:
    """Devuelve una descripción del servicio detectado en la glosa/soportes.
    Si no logra detectar un servicio específico, devuelve una frase neutra según el
    prefijo del código (TA, SO, AU...)."""
    detectado = _detectar_servicio_desde_texto(texto_glosa, contexto_pdf)
    if detectado:
        return f"AL SERVICIO FACTURADO {detectado}"

    # Fallback neutro según el tipo de glosa (sin ejemplos entre paréntesis)
    if not codigo_glosa:
        return "AL SERVICIO FACTURADO"

    # 20-08-2026 (caso real de Yesid, COOSALUD). Esta frase entra SIEMPRE en un
    # dictamen de ACEPTACIÓN —es el único que llama a esta función—, justo
    # antes del motivo por el que se acepta. Y el motivo dice lo contrario:
    #
    #   «ACEPTA GLOSA TOTAL POR VALOR DE $200, CORRESPONDIENTE AL SERVICIO
    #    CUBIERTO. SE ACEPTA POR CORRESPONDER A UN SERVICIO NO CUBIERTO…»
    #
    # Cubierto y no cubierto en el mismo renglón. Lo mismo pasaba en AU
    # («AL PROCEDIMIENTO AUTORIZADO … SE ACEPTA POR NO ACREDITARSE LA
    # AUTORIZACIÓN») y en SO («… Y SUS SOPORTES DOCUMENTALES … SE ACEPTA POR
    # NO APORTARSE EL SOPORTE»).
    #
    # El complemento solo tiene que decir a QUÉ se le acepta la glosa. Cuando
    # el hospital está concediendo que algo falta, no puede afirmar en la misma
    # frase que ese algo está. Se dejan las descripciones que son un hecho
    # —el cargo se facturó, el procedimiento se prestó, el medicamento se
    # dispensó— y se quitan las que califican justo lo que está en discusión.
    prefijo = codigo_glosa[:2].upper()
    return {
        "TA": "AL SERVICIO FACTURADO",
        "SO": "AL SERVICIO FACTURADO",
        "AU": "AL PROCEDIMIENTO FACTURADO",
        "CO": "AL SERVICIO FACTURADO",
        "CL": "AL PROCEDIMIENTO MÉDICO PRESTADO",
        "PE": "AL PROCEDIMIENTO MÉDICO PRESTADO",
        "FA": "AL CARGO FACTURADO",
        "IN": "AL INSUMO O DISPOSITIVO MÉDICO UTILIZADO",
        "ME": "AL MEDICAMENTO DISPENSADO",
    }.get(prefijo, "AL SERVICIO FACTURADO")
