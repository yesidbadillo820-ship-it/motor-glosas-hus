"""Arma el ACTA SINAC a partir de la lista de facturas y el archivo de la EPS.

EL TRABAJO QUE REEMPLAZA. Antes de cada mesa de conciliación, alguien copiaba
a mano —factura por factura, renglón por renglón— los datos del archivo que
manda la EPS al formato del acta. Cien facturas son doscientos y pico de
renglones, y cada uno con nueve datos que trasladar. Es media jornada, y un
número mal copiado se discute en la mesa como si fuera real.

CÓMO FUNCIONA. Entran dos archivos y salen las líneas del acta:

  · **la lista de facturas** — una columna de Excel con las que van a esta
    mesa (`HUS0000542497`, `542497`, `HUS542497`: se reconocen las tres);
  · **el archivo de la EPS** — el consolidado con una fila por glosa.

Se cruzan por número de factura y se arma una línea por glosa.

LO QUE SE DEDUCE Y LO QUE NO. La tipificación sale del código de glosa, que
la determina sin ambigüedad (CL→PERTINENCIA, FA→FACTURACIÓN, SO→SOPORTES,
TA→TARIFAS, CO→COBERTURA, AU→AUTORIZACIÓN). El TIPO también, pero **no para
pertinencia**: facturación, soportes, tarifas, cobertura y autorización son
siempre ADMINISTRATIVA — la misma regla que ya rige el archivo de OBJECIONES
para DGH (CLAUDE.md, regla 2). CO y AU se sumaron el 05-10-2026, por decisión
de Yesid, con la hoja de trabajo de S.O.S.: nueve glosas de cobertura que
antes salían todas marcadas para que las definiera una persona.

Las de PERTINENCIA se reparten entre MIXTA y MÉDICO —46 y 25 en el acta 709
del Dispensario— y **eso no lo decide un código, lo decide un médico
auditor**. Esas líneas salen marcadas para que las reparta una persona, y no
se rellenan con la más común: en una mesa de conciliación, un tipo mal puesto
manda la glosa al abogado equivocado.

LA MEMORIA. Cada reparto que hace un humano queda guardado por factura y
código (`ConciliacionTipificacionRecord`). La próxima vez que esa misma glosa
aparezca —y aparecen, son las mismas cuentas de siempre— el armador ya sabe
qué era. Con el tiempo hasta las de pertinencia se llenan solas.

Se apoya en las estructuras que ya existen en `acta_conciliacion_excel`
(`Acta`, `LineaActa`), así que lo que sale de acá se puede pasar tal cual por
el `revisar()` de ese módulo: el acta no solo llega llena, llega cuadrada.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO
from typing import Any, Optional

from app.services.acta_conciliacion_excel import (
    Acta,
    LineaActa,
    en_mayuscula_para_excel,
    numero_de_acta_limpio,
    sin_retornos_de_excel,
)

# ── El prefijo de las facturas del hospital y su ancho ──────────────────
PREFIJO_HUS = "HUS"
ANCHO_NUMERO = 10

# ── Del código de glosa a la tipificación ───────────────────────────────
# Sale del Manual Único: las dos primeras letras del código son la familia.
# Verificado contra el acta 709 del Dispensario: 71 CL, 50 FA, 52 SO y 84 TA,
# sin una sola excepción.
TIPIFICACION_POR_FAMILIA: dict[str, str] = {
    "CL": "PERTINENCIA",
    "FA": "FACTURACION",
    "SO": "SOPORTES",
    "TA": "TARIFAS",
    "CO": "COBERTURA",
    "AU": "AUTORIZACION",
}

# ── De la tipificación al tipo de glosa ─────────────────────────────────
# Todas son deterministas menos PERTINENCIA, que queda fuera a propósito:
# se reparte entre MIXTA y MÉDICO según el caso clínico, y eso lo decide
# una persona. Ver la cabecera del módulo.
TIPO_POR_TIPIFICACION: dict[str, str] = {
    "FACTURACION": "ADMINISTRATIVA",
    "SOPORTES": "ADMINISTRATIVA",
    "TARIFAS": "ADMINISTRATIVA",
    "COBERTURA": "ADMINISTRATIVA",
    "AUTORIZACION": "ADMINISTRATIVA",
}
TIPIFICACION_QUE_DECIDE_UN_HUMANO = "PERTINENCIA"


def _sin_tildes(texto: Any) -> str:
    s = str(texto or "")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper().strip()


def _solo_digitos(valor: Any) -> str:
    return re.sub(r"\D", "", str(valor or ""))


def clave_factura(valor: Any) -> str:
    """La llave con la que se cruzan los dos archivos.

    Se queda con los dígitos y les quita los ceros de la izquierda, así
    `HUS0000542497`, `542497` y `HUS542497` son la misma factura. Sin esto el
    cruce falla en silencio y el acta sale vacía sin decir por qué.
    """
    return _solo_digitos(valor).lstrip("0")


def factura_larga(valor: Any, prefijo: str = PREFIJO_HUS) -> str:
    """El número como lo quiere el acta: HUS + 10 dígitos con ceros."""
    digitos = _solo_digitos(valor)
    if not digitos:
        return ""
    return f"{prefijo}{digitos.zfill(ANCHO_NUMERO)}"


def cod_glosa_normalizado(valor: Any) -> str:
    """«CL03 01 CALIDAD-HONORARIOS…» → «CL0301». También «so23 01» → «SO2301».

    La EPS escribe el código con un espacio en medio y a veces en minúscula,
    y le pega la descripción. El acta lo quiere pegado y en mayúscula.
    """
    texto = _sin_tildes(valor)
    m = re.match(r"\s*([A-Z]{2})\s*(\d{2})\s*(\d{2})", texto)
    if m:
        return f"{m.group(1)}{m.group(2)}{m.group(3)}"
    m = re.match(r"\s*([A-Z]{2})\s*(\d{3,4})", texto)
    if m:
        return f"{m.group(1)}{m.group(2)}"
    return ""


def codigo_del_manual_anterior(valor: Any) -> str:
    """«208» → «208»: el código de glosa del manual anterior (tres dígitos),
    tal como lo trae la hoja.

    La hoja de NUEVA EPS (13-10-2026) trae así 1.129 de sus 1.299 glosas, las
    de 2022 a 2024 (202, 207, 208, 223, 307, 545…). El motor solo entendía
    los códigos de dos letras y cuatro dígitos: esos renglones quedaban con
    el código en blanco en el acta y en ámbar en la mesa («Falta definir
    1.135 renglones»). No se traduce a un código nuevo: se escribe el que dice
    la hoja.
    """
    if isinstance(valor, bool):
        return ""
    if isinstance(valor, (int, float)) and float(valor).is_integer():
        valor = str(int(valor))
    m = re.fullmatch(r"\s*([1-9]\d{2})(?:\.0+)?\s*", str(valor or ""))
    return m.group(1) if m else ""


def familia_de(cod: str) -> str:
    return (cod or "")[:2].upper()


def tipificacion_escrita(valor: Any) -> str:
    """La tipificación tal como la escribió el auditor, comparable con las del
    acta («Facturación» → FACTURACION). La marca «◄ DEFINIR» no es un valor:
    es justamente la casilla que falta, así que cuenta como vacía."""
    texto = re.sub(r"\s+", " ", _sin_tildes(valor)).strip()
    return "" if "DEFINIR" in texto else texto


# Las formas cortas del tipo que traen las hojas («ADM», «MED»; el acta 868
# dice «ADMINISTRATIVO») son las mismas tres de la mesa. Lo que no esté acá
# se deja como lo escribieron.
_TIPO_CANONICO = {
    "ADM": "ADMINISTRATIVA",
    "ADMINISTRATIVO": "ADMINISTRATIVA",
    "MIX": "MIXTA",
    "MIXTO": "MIXTA",
    "MED": "MEDICO",
    "MEDICA": "MEDICO",
}


def tipo_escrito(valor: Any) -> str:
    """El tipo de glosa tal como lo escribió el auditor. «◄ DEFINIR» no cuenta."""
    texto = re.sub(r"\s+", " ", _sin_tildes(valor)).strip()
    if "DEFINIR" in texto:
        return ""
    return _TIPO_CANONICO.get(texto, texto)


def _motivo_sin_tipo(cod: str, tipificacion: str) -> str:
    """Por qué un renglón se queda sin tipo y quién tiene que decidirlo."""
    if tipificacion == TIPIFICACION_QUE_DECIDE_UN_HUMANO:
        return (
            f"{cod or 'La glosa'} es de PERTINENCIA: falta decir si es MIXTA o MÉDICO "
            "(lo decide el médico auditor)"
        )
    return (
        f"{cod or 'La glosa'} es de {tipificacion}: falta decir el tipo "
        "(ADMINISTRATIVA, MIXTA o MÉDICO)"
    )


# ═══════════════════════════════════════════════════════════════════════
#  Lo que entra
# ═══════════════════════════════════════════════════════════════════════


@dataclass
class Encabezado:
    """Lo que el auditor escribe en la pantalla antes de generar."""

    nit: str = ""
    razon_social: str = ""
    fecha_conciliacion: Optional[date] = None
    numero_acta: str = ""
    periodo: str = ""


@dataclass
class Aviso:
    """Algo que el armador no pudo resolver solo. No es un error: es una
    casilla que tiene que llenar una persona, dicha en voz alta."""

    factura: str
    motivo: str
    fila_excel: int = 0


@dataclass
class Resultado:
    acta: Acta
    avisos: list[Aviso] = field(default_factory=list)
    # Facturas de la lista que el archivo de la EPS no menciona.
    sin_glosas: list[str] = field(default_factory=list)
    # Facturas del archivo de la EPS que no estaban en la lista.
    fuera_de_lista: list[str] = field(default_factory=list)


# ═══════════════════════════════════════════════════════════════════════
#  Leer la lista de facturas
# ═══════════════════════════════════════════════════════════════════════
# Encabezados que se descartan si aparecen en la primera fila. La lista real
# del auditor NO trae encabezado, pero cuesta nada tolerarlo.
_ENCABEZADOS_LISTA = ("FACTURA", "FACTURAS", "NUMERO FACTURA", "NRO FACTURA", "N FACTURA")


def leer_lista_facturas(contenido: bytes) -> list[str]:
    """Las facturas que van a esta mesa. Una columna de Excel.

    Se toman TODAS las columnas con datos, no solo la A: si el auditor pega
    la lista en la B porque en la A tenía otra cosa, igual funciona. Se
    conserva el orden en que vienen, que es el orden con el que el auditor
    va a trabajar en la mesa.

    EXCEPCIÓN: si el libro trae una columna con encabezado FACTURA, se lee
    SOLO esa columna. Caso real (05-10-2026): Yesid subió la hoja de trabajo
    de S.O.S. en la casilla de la lista, y como se leían todas las celdas de
    todas las hojas, salieron 14.103 «facturas» —cada valor, fecha y número
    de envío convertido en una—. Una lista de verdad no trae encabezado, así
    que para ella nada cambia.
    """
    import openpyxl

    wb = openpyxl.load_workbook(BytesIO(contenido), data_only=True, read_only=True)
    try:
        columna = _columna_factura(wb)
        if columna is not None:
            ws, col, fila_encabezado = columna
            celdas = (
                fila[col] if col < len(fila) else None
                for fila in ws.iter_rows(min_row=fila_encabezado + 1, values_only=True)
            )
        else:
            celdas = (
                celda
                for ws in wb.worksheets
                for fila in ws.iter_rows(values_only=True)
                for celda in fila
            )
        vistas: set[str] = set()
        facturas: list[str] = []
        for celda in celdas:
            if celda in (None, ""):
                continue
            if _sin_tildes(celda) in _ENCABEZADOS_LISTA:
                continue
            clave = clave_factura(celda)
            if not clave or clave in vistas:
                continue
            vistas.add(clave)
            facturas.append(clave)
        return facturas
    finally:
        wb.close()


def _columna_factura(wb: Any) -> Optional[tuple[Any, int, int]]:
    """La primera columna con encabezado FACTURA del libro: (hoja, columna
    desde 0, fila del encabezado desde 1). None si ninguna hoja la trae."""
    for ws in wb.worksheets:
        for n, fila in enumerate(
            ws.iter_rows(max_row=_FILAS_PARA_ENCABEZADO, values_only=True), start=1
        ):
            rotulos = [_rotulo(v) for v in fila]
            if any(r in _ENCABEZADOS_LISTA for r in rotulos):
                # Si la fila tiene otras celdas además del encabezado, es una
                # tabla (la hoja de trabajo): se lee solo la columna. Si es una
                # celda suelta, es la lista de siempre con su rótulo encima.
                col = next(i for i, r in enumerate(rotulos) if r in _ENCABEZADOS_LISTA)
                if sum(1 for r in rotulos if r) > 1:
                    return ws, col, n
                return None
    return None


# ═══════════════════════════════════════════════════════════════════════
#  Leer el archivo de la EPS
# ═══════════════════════════════════════════════════════════════════════
# Qué columna es cuál, buscada POR NOMBRE y no por posición: cada EPS manda
# el consolidado con las columnas en otro orden, y basta con que agreguen una
# al principio para que un índice fijo lea todo corrido.
#
# La HOJA DE TRABAJO del auditor (05-10-2026, la de S.O.S.) dice lo mismo con
# otras palabras: «VALOR GLOSA INICIAL» en vez de «VALOR OBJETADO», «CODIGO DE
# GLOSA», «CONCEPTO DE GLOSA INICIAL», y trae su propia TIPIFICACION. Por eso
# cada campo acepta varios nombres. Lo que no está acá —ENVIO, OBSERVACION—
# no viaja al acta: el RADICADO, por decisión de Yesid, se deja vacío para
# llenarlo en la mesa (el ENVIO es del hospital, no de la EPS).
#
# La HOJA DE TRABAJO DEL INGENIERO (06-10-2026, «HOJA_DE_TRABAJO_XXXX_2026»)
# es la que el área le pide al ingeniero para cada mesa. Trae lo que el acta
# 2026 necesita y antes se perdía: el VALOR ACEPTADO EN TRÁMITE INICIAL, el
# ABOGADO ASIGNADO, el TIPO GLOSA ADM-MIX-MED, y la ENTIDAD y el NIT.
_COLUMNAS_EPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("prefijo", ("PREFIJO",)),
    ("factura", ("FACTURA", "NUMERO FACTURA", "NUMERO DE FACTURA", "NRO FACTURA")),
    ("radicado", ("RADICADO",)),
    ("numero_acta", ("NUMERO ACTA RESPUESTA", "NUMERO ACTA")),
    ("fecha_atencion", ("FECHA ATENCION",)),
    ("fecha_factura", ("FECHA FACTURA", "FECHA DE FACTURA")),
    ("fecha_radicacion", ("FECHA RADICACION", "FECHA DE RADICACION")),
    ("valor_factura", ("VALOR FACTURA",)),
    (
        "cod_glosa",
        ("CODIGO CONCEPTO DE GLOSA", "CODIGO GLOSA", "CODIGO DE GLOSA", "COD GLOSA"),
    ),
    (
        "motivo",
        (
            "MOTIVO DE GLOSA",
            "MOTIVO GLOSA",
            # El motivo dice QUÉ se glosó («SE GLOSA 19491 - GLUCOSA…»); el
            # concepto, solo la familia. En el acta 868 va el motivo.
            "MOTIVO GLOSA INICIAL",
            "CONCEPTO DE GLOSA INICIAL",
            "CONCEPTO DE GLOSA",
            "DESCRIPCION GLOSA",
            # La hoja de trabajo de Yesid del 22-10-2026 arma el motivo
            # juntando la observación (R) y el servicio (S). Sin estos dos
            # nombres, los 11.239 renglones del acta salían sin descripción.
            "MOTIVO GLOSA CONCATENADO ( R + S )",
            "OBSERVACION GLOSA INICIAL",
        ),
    ),
    (
        "valor_objetado",
        ("VALOR OBJETADO", "VALOR GLOSA INICIAL", "VALOR DE LA GLOSA INICIAL", "VALOR GLOSA"),
    ),
    ("tipificacion", ("TIPIFICACION",)),
    ("tipo_glosa", ("TIPO GLOSA ADM-MIX-MED", "TIPO DE GLOSA ADM - MIX - MED", "TIPO DE GLOSA")),
    (
        "valor_aceptado_tramite",
        (
            "VALOR ACEPTADO EN TRAMITE INICIAL",
            "VALOR ACEPTADO EN TRAMITE GLOSA INICIAL",
            "VALOR ACEPTADO EN GLOSA INICIAL",
            "VALOR ACEPTADO EN TRAMITE",
            # La hoja de trabajo de NUEVA EPS (13-10-2026) lo titula así. Sin
            # este nombre, la mesa de 1.299 renglones abrió con lo aceptado en
            # cero: 21 renglones y $6.434.158 que el gestor podía volver a
            # aceptar.
            "VALOR ACEPTADO POR IPS EN RTA TRAMITE GLOSA INICIAL",
            "VALOR ACEPTADO POR IPS EN RTA TRAMITE",
        ),
    ),
    # La nota crédito que la factura ya tiene (13-10-2026). En la hoja de
    # NUEVA EPS, 83 de 300 facturas la traen y en 62 viene de un acta de
    # conciliación anterior, no de la glosa inicial: sin esto el gestor no
    # tenía cómo saber que ya se había aceptado algo.
    (
        "nota_credito_previa",
        (
            "CONCEPTO DE NOTA CREDITO",
            "CONCEPTO NOTA CREDITO",
            # Hoja de trabajo del 22-10-2026 (con su «OBSERBACION» tal cual).
            "OBSERVACION DE NOTA CREDITO TOTALES",
            "OBSERBACION DE NOTA CREDITO TOTALES",
        ),
    ),
    (
        "valor_nc_previa",
        # «VALOR TOTALES NC» es la nota de la FACTURA, repetida en cada renglón;
        # la mesa la muestra así («NC de la factura $…»), sin sumarla.
        ("VALOR NC", "VALOR NOTA CREDITO", "VALOR DE LA NOTA CREDITO", "VALOR TOTALES NC"),
    ),
    ("abogado", ("ABOGADO ASIGNADO (ACTUALIZADO)", "ABOGADO ASIGNADO", "ABOGADO")),
    ("entidad", ("ENTIDAD",)),
    ("nit", ("NIT",)),
    # «SERVICO» es como viene en la hoja de trabajo del 22-10-2026.
    ("servicio", ("SERVICIO OBJETADO", "SERVICIO", "SERVICO")),
    (
        "respuesta_ips",
        (
            "RESPUESTA A GLOSA POR IPS EN RTA_GLOSA",
            "RESPUESTA A GLOSA POR IPS",
            "RESPUESTA GLOSA INICIAL",
        ),
    ),
    ("respuesta_auditor", ("RESPUESTA AUDITOR A IPS EN RTA_GLOSA",)),
)

# Un error de Excel («#N/A» de un BUSCARV que no encontró, «#REF!»…) no es un
# dato: se toma como celda vacía. 23-10-2026, hoja de trabajo de Yesid: el
# abogado asignado salía «#N/A» en 1.005 renglones de la mesa, y la nota
# crédito decía «#N/A» en 11.044 (las facturas sin nota).
_ERROR_DE_EXCEL = re.compile(r"^#(?:N/A|REF!|VALUE!|DIV/0!|NAME\?|NULL!|NUM!|SPILL!|CALC!)$")

# Hasta qué fila se busca el encabezado en cada hoja. La hoja de trabajo lo
# trae en la 2 y el consolidado de la EPS suele traer un título encima; diez
# filas se quedaban cortas para un libro con logo y dos líneas de membrete.
_FILAS_PARA_ENCABEZADO = 15


def _rotulo(valor: Any) -> str:
    """El texto de un encabezado, comparable: sin tildes, en mayúscula y con
    los espacios dobles y saltos de línea reducidos a uno («CODIGO DE GLOSA »
    y «VALOR  GLOSA\\nINICIAL» llegan así de los Excel reales)."""
    return re.sub(r"\s+", " ", _sin_tildes(valor)).strip()


def _indice_columnas(fila_encabezado: tuple) -> dict[str, int]:
    """Empareja los encabezados con los campos. Gana el más específico:
    «FACTURA» no debe robarse la columna de «VALOR FACTURA»."""
    encabezados = [(_rotulo(v), i) for i, v in enumerate(fila_encabezado) if v not in (None, "")]
    indice: dict[str, int] = {}
    for campo, etiquetas in _COLUMNAS_EPS:
        for etiqueta in etiquetas:
            exacto = next((i for texto, i in encabezados if texto == etiqueta), None)
            if exacto is not None:
                indice[campo] = exacto
                break
    return indice


def leer_archivo_eps(contenido: bytes) -> tuple[list[dict], dict[str, int]]:
    """Una fila por glosa. Devuelve las filas y qué columna era cuál."""
    filas, indice, _hoja = leer_archivo_eps_con_hoja(contenido)
    return filas, indice


def leer_archivo_eps_con_hoja(contenido: bytes) -> tuple[list[dict], dict[str, int], str]:
    """Como `leer_archivo_eps`, y además dice de qué hoja del libro salió.

    El encabezado se busca en las primeras filas en vez de darlo por hecho en
    la primera: estos consolidados suelen traer un título o un logo encima.

    Se recorren las hojas VISIBLES, en orden, y se usa la primera que tenga
    factura y valor de la glosa con al menos un renglón. Antes solo se miraba
    la primera hoja: la hoja de trabajo de S.O.S. (05-10-2026) trae la base en
    «BASE TOTAL», pero un libro igual al siguiente podría traerla en la
    segunda. Se dice cuál se usó para que el auditor lo pueda comprobar.

    Las hojas OCULTAS no se leen. La plantilla de la hoja del ingeniero
    (06-10-2026) llegó con la hoja visible vacía y, escondidas, GLOSAS,
    TRAMITES y NOTAS con datos reales de Nueva EPS: subirla sin llenar
    habría abierto una mesa con las glosas de otra entidad.
    """
    import openpyxl

    wb = openpyxl.load_workbook(BytesIO(contenido), data_only=True, read_only=True)
    try:
        for ws in wb.worksheets:
            if getattr(ws, "sheet_state", "visible") != "visible":
                continue
            filas, indice = _filas_de_la_hoja(ws)
            if filas:
                return filas, indice, ws.title
    finally:
        wb.close()
    return [], {}, ""


def _filas_de_la_hoja(ws: Any) -> tuple[list[dict], dict[str, int]]:
    """Las glosas de UNA hoja, o nada si la hoja no tiene la forma esperada."""
    indice: dict[str, int] = {}
    inicio = 0
    encabezado: tuple = ()
    for n, fila in enumerate(
        ws.iter_rows(max_row=_FILAS_PARA_ENCABEZADO, values_only=True), start=1
    ):
        candidato = _indice_columnas(fila)
        if "factura" in candidato and "valor_objetado" in candidato:
            indice, inicio, encabezado = candidato, n, fila
            break
    if not indice:
        return [], {}
    de_consulta = _columnas_de_consulta(encabezado)

    salida: list[dict] = []
    for n, fila in enumerate(ws.iter_rows(min_row=inicio + 1, values_only=True), start=inicio + 1):

        def dato(campo: str) -> Any:
            i = indice.get(campo)
            valor = fila[i] if i is not None and i < len(fila) else None
            if isinstance(valor, str) and _ERROR_DE_EXCEL.match(valor.strip()):
                return None
            return sin_retornos_de_excel(valor) if isinstance(valor, str) else valor

        if not dato("factura"):
            continue
        salida.append(
            {
                "fila_excel": n,
                "prefijo": str(dato("prefijo") or PREFIJO_HUS).strip() or PREFIJO_HUS,
                "factura": dato("factura"),
                "radicado": dato("radicado"),
                "numero_acta": dato("numero_acta"),
                "fecha_atencion": dato("fecha_atencion"),
                "fecha_factura": dato("fecha_factura"),
                "fecha_radicacion": dato("fecha_radicacion"),
                "valor_factura": dato("valor_factura"),
                "cod_glosa": dato("cod_glosa"),
                "motivo": dato("motivo"),
                "valor_objetado": dato("valor_objetado"),
                "tipificacion": dato("tipificacion"),
                "servicio": dato("servicio"),
                "respuesta_ips": dato("respuesta_ips"),
                "respuesta_auditor": dato("respuesta_auditor"),
                "tipo_glosa": dato("tipo_glosa"),
                "valor_aceptado_tramite": dato("valor_aceptado_tramite"),
                "nota_credito_previa": dato("nota_credito_previa"),
                "valor_nc_previa": dato("valor_nc_previa"),
                "abogado": dato("abogado"),
                "entidad": dato("entidad"),
                "nit": dato("nit"),
                "consulta": _consulta_del_renglon(fila, de_consulta),
            }
        )
    return salida, indice


# Campos que se leen pero no llegan ni a la mesa ni al acta: sus columnas van a
# la consulta (MC-21). La revisión del 23-10 encontró que «RESPUESTA GLOSA
# INICIAL» y «FECHA DE RADICACION» de la hoja del 22-10 no salían en ninguna
# parte: se leían, no se usaban y tampoco iban a la consulta.
_CAMPOS_QUE_NO_LLEGAN_A_LA_MESA = frozenset(
    {"fecha_radicacion", "respuesta_ips", "respuesta_auditor"}
)
# Los títulos que el motor ya usa (cualquiera de los nombres de cada campo). Una
# columna con uno de estos títulos NO va a la consulta aunque no se haya
# escogido: la «OBSERVACION GLOSA INICIAL» de la hoja del 22-10 ya va dentro del
# motivo.
_TITULOS_QUE_YA_SE_LEEN = frozenset(
    e
    for campo, etiquetas in _COLUMNAS_EPS
    if campo not in _CAMPOS_QUE_NO_LLEGAN_A_LA_MESA
    for e in etiquetas
)
# El consecutivo de la fila («N°», «No.», «#») no le dice nada al gestor.
_TITULOS_SIN_INTERES = frozenset({"", "N", "NO", "NRO", "ITEM"})
# Un texto de consulta se corta aquí: es para mirar, no para guardar documentos.
_LARGO_MAXIMO_CONSULTA = 500


def _columnas_de_consulta(encabezado: tuple) -> list[tuple[int, str]]:
    """Las columnas de la hoja que el motor no usa: (posición, título tal
    cual, sin espacios dobles). Van a la mesa SOLO para consulta.

    Lo pidió Yesid el 23-10-2026 con la hoja de trabajo del 22-10: «que la ia
    reconozca todo lo que ya trae», y para lo que no tiene casilla en el acta,
    «consultas» (MC-21).
    """
    from openpyxl.utils import get_column_letter

    columnas: list[tuple[int, str]] = []
    for i, valor in enumerate(encabezado):
        if valor in (None, ""):
            continue
        rotulo = _rotulo(valor)
        if rotulo in _TITULOS_QUE_YA_SE_LEEN:
            continue
        if re.sub(r"[^A-Z0-9]", "", rotulo) in _TITULOS_SIN_INTERES:
            continue
        titulo = re.sub(r"\s+", " ", str(valor)).strip()
        columnas.append((i, titulo))
    # Dos columnas con el mismo título («FECHA» de la objeción y «FECHA» de la
    # respuesta) se fundirían en una: cada una lleva su letra de columna.
    cuantas = Counter(titulo.upper() for _, titulo in columnas)
    return [
        (
            i,
            f"{titulo} (columna {get_column_letter(i + 1)})"
            if cuantas[titulo.upper()] > 1
            else titulo,
        )
        for i, titulo in columnas
    ]


def _consulta_del_renglon(fila: tuple, columnas: list[tuple[int, str]]) -> dict[str, Any]:
    """{título: valor} de un renglón, con lo vacío y los errores de Excel
    fuera. Fechas como AAAA-MM-DD; cifras como cifras; textos cortados."""
    datos: dict[str, Any] = {}
    for i, titulo in columnas:
        valor = fila[i] if i < len(fila) else None
        if valor is None or isinstance(valor, bool):
            continue
        if isinstance(valor, datetime):
            datos[titulo] = valor.date().isoformat()
        elif isinstance(valor, date):
            datos[titulo] = valor.isoformat()
        elif isinstance(valor, (int, float)):
            datos[titulo] = round(float(valor), 2) if isinstance(valor, float) else valor
        else:
            texto = re.sub(r"\s+", " ", sin_retornos_de_excel(str(valor))).strip()
            if texto and not _ERROR_DE_EXCEL.match(texto):
                # Cortado se nota: con la hoja del 22-10, 5.255 respuestas a la
                # glosa inicial pasan de las 500 letras.
                if len(texto) > _LARGO_MAXIMO_CONSULTA:
                    texto = texto[: _LARGO_MAXIMO_CONSULTA - 1] + "…"
                datos[titulo] = texto
    return datos


# ═══════════════════════════════════════════════════════════════════════
#  Armar
# ═══════════════════════════════════════════════════════════════════════


def _dinero(valor: Any) -> float:
    if valor in (None, ""):
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    limpio = re.sub(r"[^\d,.\-]", "", str(valor))
    if limpio.count(",") and limpio.count("."):
        limpio = limpio.replace(".", "").replace(",", ".")
    elif limpio.count(","):
        limpio = limpio.replace(",", ".")
    try:
        return float(limpio or 0)
    except ValueError:
        return 0.0


def _nota_de_la_hoja(valor: Any) -> str:
    """El texto de la nota crédito que trae la hoja, o nada.

    La hoja de NUEVA EPS escribe «-» o un espacio cuando la factura no tiene
    nota: eso no es una nota. Los «_x000D_» son saltos de línea de Excel que
    llegan escritos como texto.
    """
    texto = re.sub(r"\s+", " ", str(valor or "").replace("_x000D_", " ")).strip()
    return "" if texto in ("", "-", "0", "N/A", "NA") else texto


def _fecha(valor: Any) -> str:
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d")
    if isinstance(valor, date):
        return valor.strftime("%Y-%m-%d")
    return str(valor or "").strip()


def armar(
    facturas: list[str],
    filas_eps: list[dict],
    encabezado: Encabezado,
    memoria: Optional[dict[tuple[str, str], str]] = None,
) -> Resultado:
    """Cruza las dos entradas y devuelve el acta lista para la mesa.

    `memoria` es lo aprendido de mesas anteriores: `(factura, cod) -> TIPO`.
    Es lo que va llenando solas las líneas de pertinencia con el tiempo.
    """
    memoria = memoria or {}
    en_lista = {clave_factura(f) for f in facturas if clave_factura(f)}
    orden = {clave: n for n, clave in enumerate(facturas)}

    lineas: list[LineaActa] = []
    avisos: list[Aviso] = []
    con_glosa: set[str] = set()
    fuera: list[str] = []

    pertinentes = []
    for fila in filas_eps:
        clave = clave_factura(fila["factura"])
        if not clave:
            continue
        if clave not in en_lista:
            if clave not in fuera:
                fuera.append(clave)
            continue
        con_glosa.add(clave)
        pertinentes.append((orden.get(clave, 10**6), fila))

    # El orden del acta es el de la lista del auditor, no el del archivo de
    # la EPS: así puede ir siguiéndola de arriba abajo en la mesa.
    pertinentes.sort(key=lambda p: p[0])

    for item, (_, fila) in enumerate(pertinentes, start=1):
        cod = cod_glosa_normalizado(fila["cod_glosa"]) or codigo_del_manual_anterior(
            fila["cod_glosa"]
        )
        familia = familia_de(cod)
        # Si el archivo ya trae la tipificación escrita (la hoja de trabajo del
        # auditor la trae), se usa esa: un valor que el auditor da de forma
        # explícita no se cambia por uno deducido.
        tipificacion = tipificacion_escrita(fila.get("tipificacion")) or (
            TIPIFICACION_POR_FAMILIA.get(familia, "")
        )
        larga = factura_larga(fila["factura"], str(fila["prefijo"]))

        # Lo que la hoja ya dice (la del ingeniero trae «TIPO GLOSA
        # ADM-MIX-MED») manda sobre lo deducido, como la tipificación.
        tipo = tipo_escrito(fila.get("tipo_glosa")) or TIPO_POR_TIPIFICACION.get(tipificacion, "")
        if not tipo:
            recordado = memoria.get((clave_factura(larga), cod))
            if recordado:
                tipo = recordado

        if not cod:
            avisos.append(
                Aviso(
                    larga,
                    f"No se pudo leer el código de glosa de «{str(fila['cod_glosa'])[:40]}»",
                    fila["fila_excel"],
                )
            )
        elif not tipificacion:
            de_donde = (
                "del manual de glosas anterior"
                if cod.isdigit()
                else f"de una familia que el acta modelo no usa ({familia})"
            )
            avisos.append(
                Aviso(
                    larga,
                    f"El código {cod} es {de_donde}: hay que escribir la tipificación a mano",
                    fila["fila_excel"],
                )
            )
        elif not tipo:
            avisos.append(Aviso(larga, _motivo_sin_tipo(cod, tipificacion), fila["fila_excel"]))

        glosa = _dinero(fila["valor_objetado"])
        en_tramite = min(_dinero(fila.get("valor_aceptado_tramite")), glosa)
        lineas.append(
            LineaActa(
                fila_excel=0,
                item=str(item),
                radicado=str(fila["numero_acta"] or fila["radicado"] or "").strip(),
                factura=larga,
                fecha_factura=_fecha(fila.get("fecha_factura") or fila["fecha_atencion"]),
                tipo_glosa=tipo,
                tipificacion=tipificacion,
                cod_glosa=cod,
                descripcion=str(fila["motivo"] or fila["servicio"] or "").strip(),
                valor_factura=_dinero(fila["valor_factura"]),
                glosa_inicial=glosa,
                # Entra a la mesa lo glosado menos lo que el hospital ya
                # aceptó en el trámite, sin repartir: los valores de aceptar,
                # levantar y ratificar se escriben EN la audiencia.
                pendiente=round(glosa - en_tramite, 2),
                acepta_ips=0.0,
                levanta_entidad=0.0,
                ratificado=0.0,
                texto_conciliacion="",
                valor_aceptado_tramite=en_tramite,
                abogado=str(fila.get("abogado") or "").strip(),
                nota_credito_previa=_nota_de_la_hoja(fila.get("nota_credito_previa")),
                valor_nc_previa=_dinero(fila.get("valor_nc_previa")),
                datos_consulta=dict(fila.get("consulta") or {}),
            )
        )

    sin_glosas = [f for f in facturas if clave_factura(f) not in con_glosa]

    # La entidad y el NIT de la hoja del ingeniero, si el auditor no los
    # escribió en la pantalla: lo que escribe el auditor manda.
    def de_la_hoja(campo: str) -> str:
        return next((str(f[campo]).strip() for _, f in pertinentes if f.get(campo)), "")

    acta = Acta(
        nit=encabezado.nit or _texto_nit(de_la_hoja("nit")),
        razon_social=encabezado.razon_social or de_la_hoja("entidad"),
        periodo=encabezado.periodo,
        cantidad_facturas_declarada=len(con_glosa),
        valor_a_conciliar_declarado=round(sum(x.por_conciliar for x in lineas), 2),
        lineas=lineas,
    )
    return Resultado(acta=acta, avisos=avisos, sin_glosas=sin_glosas, fuera_de_lista=fuera)


def _texto_nit(valor: str) -> str:
    """«800226175.0» (un NIT leído como número) → «800226175»."""
    return valor[:-2] if re.fullmatch(r"\d+\.0", valor) else valor


# ═══════════════════════════════════════════════════════════════════════
#  Un solo archivo: la hoja de trabajo, o un acta ya empezada
# ═══════════════════════════════════════════════════════════════════════
# Pedido de Yesid (05-10-2026): «que con solo subir un archivo como este me
# arme el acta». Antes la mesa exigía DOS archivos —la lista de facturas y el
# consolidado de la EPS—, y la hoja de trabajo del auditor no era ninguno de
# los dos: ya trae las facturas Y las glosas juntas. Ahora un solo archivo
# alcanza, y se entiende en cualquiera de estas dos formas:
#
#   · HOJA DE TRABAJO — una tabla con un renglón por glosa (FACTURA, VALOR
#     GLOSA INICIAL, CODIGO DE GLOSA…). Las facturas de la mesa son las que
#     trae la misma hoja: no hay nada contra qué cruzar.
#   · ACTA YA EMPEZADA — un acta SINAC con su tabla, a medio llenar o llena.
#     Se carga con TODO lo que ya trae (lo aceptado, levantado, ratificado y
#     los textos) y la mesa sigue desde ahí.
FORMA_LISTA_Y_EPS = "LISTA_Y_EPS"
FORMA_HOJA_DE_TRABAJO = "HOJA_DE_TRABAJO"
FORMA_ACTA = "ACTA"


@dataclass
class Entrada:
    """Lo que se armó con el archivo (o los archivos) subidos, y de dónde salió."""

    resultado: Resultado
    encabezado: Encabezado
    facturas: list[str]
    forma: str
    # La hoja del libro de donde salieron los renglones, y las que no se
    # leyeron: se dicen en pantalla para que el auditor pueda comprobarlo.
    hoja: str = ""
    otras_hojas: list[str] = field(default_factory=list)


def _facturas_en_orden(valores: list[Any]) -> list[str]:
    vistas: set[str] = set()
    salida: list[str] = []
    for v in valores:
        clave = clave_factura(v)
        if clave and clave not in vistas:
            vistas.add(clave)
            salida.append(clave)
    return salida


def _nombres_de_hojas(contenido: bytes) -> list[str]:
    """Las hojas VISIBLES del libro. Las ocultas no se leen ni se nombran
    (Yesid, 23-10-2026: «solo las que esta visible»)."""
    import openpyxl

    wb = openpyxl.load_workbook(BytesIO(contenido), read_only=True)
    try:
        return [
            ws.title for ws in wb.worksheets if getattr(ws, "sheet_state", "visible") == "visible"
        ]
    finally:
        wb.close()


def _acta_o_nada(contenido: bytes) -> Optional[Acta]:
    """El archivo leído como acta SINAC, o None si no tiene esa forma.

    Es una prueba de forma: si el libro no trae la tabla del acta, el mismo
    archivo se intenta después como hoja de trabajo, y si tampoco sirve se
    dice con un mensaje claro. Por eso aquí no se deja escapar el error.
    """
    from app.services.acta_conciliacion_excel import leer_acta

    try:
        acta = leer_acta(contenido)
    except Exception:  # noqa: BLE001 - no es un acta; se prueba la otra forma
        return None
    return acta if acta.lineas else None


def _fecha_corta(valor: str) -> str:
    """«2025-09-12 00:00:00» → «2025-09-12». Lo demás queda como venía."""
    texto = (valor or "").strip()
    return texto[:10] if re.match(r"\d{4}-\d{2}-\d{2}", texto) else texto


def desde_acta(
    acta: Acta,
    encabezado: Encabezado,
    memoria: Optional[dict[tuple[str, str], str]] = None,
) -> tuple[Resultado, Encabezado]:
    """Un acta ya empezada, lista para seguirla en la mesa.

    Lo que el auditor ya escribió se respeta tal cual: valores, textos, tipo
    y tipificación. Solo se completa lo que está vacío o marcado «◄ DEFINIR»,
    con las mismas reglas del armador (la tipificación por el código y el
    tipo cuando es determinista). Los datos del encabezado que el auditor
    escribió en la pantalla mandan sobre los del archivo.
    """
    memoria = memoria or {}
    lineas: list[LineaActa] = []
    avisos: list[Aviso] = []
    for n, x in enumerate(acta.lineas, start=1):
        cod = cod_glosa_normalizado(x.cod_glosa) or (x.cod_glosa or "").strip().upper()
        tipificacion = tipificacion_escrita(x.tipificacion) or TIPIFICACION_POR_FAMILIA.get(
            familia_de(cod), ""
        )
        tipo = (
            tipo_escrito(x.tipo_glosa)
            or TIPO_POR_TIPIFICACION.get(tipificacion, "")
            or memoria.get((clave_factura(x.factura), cod), "")
        )
        if not tipo:
            avisos.append(Aviso(x.factura, _motivo_sin_tipo(cod, tipificacion), x.fila_excel))
        # Un renglón sin tocar entra a la mesa sin repartir, aunque la
        # fórmula del modelo 2026 lo muestre ratificado (ver `sin_decidir`).
        ratificado = 0.0 if x.sin_decidir else x.ratificado
        repartido = x.acepta_ips + x.levanta_entidad + ratificado
        lineas.append(
            LineaActa(
                fila_excel=0,
                item=x.item or str(n),
                radicado=x.radicado,
                factura=x.factura,
                fecha_factura=_fecha_corta(x.fecha_factura),
                tipo_glosa=tipo,
                tipificacion=tipificacion,
                cod_glosa=cod,
                descripcion=x.descripcion,
                valor_factura=x.valor_factura,
                glosa_inicial=x.glosa_inicial,
                pendiente=round(max(0.0, x.por_conciliar - repartido), 2),
                acepta_ips=x.acepta_ips,
                levanta_entidad=x.levanta_entidad,
                ratificado=ratificado,
                texto_conciliacion=x.texto_conciliacion,
                observacion_nc=x.observacion_nc,
                abogado=x.abogado,
                valor_aceptado_tramite=x.valor_aceptado_tramite,
                centro_costo=x.centro_costo,
                cuenta_contable=x.cuenta_contable,
                valor_refacturar=x.valor_refacturar,
            )
        )

    completo = Encabezado(
        nit=encabezado.nit or acta.nit,
        razon_social=encabezado.razon_social or acta.razon_social,
        fecha_conciliacion=encabezado.fecha_conciliacion or acta.fecha_conciliacion,
        numero_acta=encabezado.numero_acta or acta.numero_acta,
        periodo=encabezado.periodo or acta.periodo,
    )
    nueva = Acta(
        nit=completo.nit,
        razon_social=completo.razon_social,
        periodo=completo.periodo,
        cantidad_facturas_declarada=len(_facturas_en_orden([x.factura for x in lineas])),
        valor_a_conciliar_declarado=round(sum(x.por_conciliar for x in lineas), 2),
        lineas=lineas,
        firmas=[dict(f) for f in acta.firmas],
    )
    return Resultado(acta=nueva, avisos=avisos), completo


def preparar_un_archivo(
    contenido: bytes,
    encabezado: Encabezado,
    memoria_de: Optional[Any] = None,
) -> Entrada:
    """Arma la mesa con UN solo archivo: un acta ya empezada o la hoja de
    trabajo. `memoria_de(facturas)` devuelve lo aprendido en mesas anteriores.

    Levanta ValueError con un mensaje para el auditor si el archivo no tiene
    ninguna de las dos formas.
    """
    acta = _acta_o_nada(contenido)
    if acta is not None:
        facturas = _facturas_en_orden([x.factura for x in acta.lineas])
        memoria = memoria_de(facturas) if memoria_de else {}
        resultado, completo = desde_acta(acta, encabezado, memoria)
        return Entrada(
            resultado=resultado,
            encabezado=completo,
            facturas=facturas,
            forma=FORMA_ACTA,
            hoja=acta.hoja,
            otras_hojas=[h for h in _nombres_de_hojas(contenido) if h != acta.hoja],
        )

    filas, _indice, hoja = leer_archivo_eps_con_hoja(contenido)
    if not filas:
        raise ValueError(
            "No se reconoció el archivo. Se busca una hoja con las columnas FACTURA y "
            "VALOR GLOSA INICIAL (o VALOR OBJETADO), un renglón por glosa; o un acta "
            "SINAC con su tabla (ITEM, NUMERO FACTURA, VALOR GLOSA INICIAL)."
        )
    facturas = _facturas_en_orden([f["factura"] for f in filas])
    memoria = memoria_de(facturas) if memoria_de else {}
    resultado = armar(facturas, filas, encabezado, memoria=memoria)
    # La entidad y el NIT que trae la hoja del ingeniero llenan lo que el
    # auditor no escribió en la pantalla (ver `armar`).
    completo = Encabezado(
        nit=encabezado.nit or resultado.acta.nit,
        razon_social=encabezado.razon_social or resultado.acta.razon_social,
        fecha_conciliacion=encabezado.fecha_conciliacion,
        numero_acta=encabezado.numero_acta,
        periodo=encabezado.periodo,
    )
    return Entrada(
        resultado=resultado,
        encabezado=completo,
        facturas=facturas,
        forma=FORMA_HOJA_DE_TRABAJO,
        hoja=hoja,
        otras_hojas=[h for h in _nombres_de_hojas(contenido) if h != hoja],
    )


# ═══════════════════════════════════════════════════════════════════════
#  Escribir el acta sobre el modelo
# ═══════════════════════════════════════════════════════════════════════
# Las casillas del encabezado se buscan POR SU ETIQUETA y se escribe en la
# celda de al lado, igual que hace `leer_acta` al leerlas. Si mañana el
# formato mueve una columna, esto sigue funcionando; con coordenadas fijas,
# el acta saldría con el NIT en el lugar de la razón social.
_CASILLAS_ENCABEZADO: tuple[tuple[str, str], ...] = (
    ("NIT", "nit"),
    ("RAZON SOCIAL", "razon_social"),
    ("FECHA CONCILIACION", "fecha_conciliacion"),
    ("NUMERO ACTA", "numero_acta"),
    ("PERIODO", "periodo"),
    ("CANTIDAD FACTURAS", "cantidad_facturas"),
    ("VALOR A CONCILIAR", "valor_a_conciliar"),
)

# El orden de las columnas de la tabla, por su etiqueta en la fila 11.
_COLUMNAS_ACTA: tuple[tuple[str, str], ...] = (
    ("ITEM", "item"),
    ("RADICADO", "radicado"),
    ("NUMERO FACTURA", "factura"),
    ("FECHA FACTURA", "fecha_factura"),
    ("TIPO DE GLOSA", "tipo_glosa"),
    ("TIPIFICACION", "tipificacion"),
    ("COD GLOSA", "cod_glosa"),
    ("DESCRIPCION GLOSA", "descripcion"),
    ("VALOR FACTURA", "valor_factura"),
    ("VALOR GLOSA INICIAL", "glosa_inicial"),
    ("VALOR PENDIENTE", "pendiente"),
    ("VALOR ACEPTA IPS", "acepta_ips"),
    ("VALOR LEVANTA", "levanta_entidad"),
    ("VALOR RATIFICADO", "ratificado"),
    ("DESCRIPCION DE CONCILIACION", "texto_conciliacion"),
    ("OBSERVACION NOTA CREDITO", "observacion_nc"),
    ("ABOGADO", "abogado"),
    ("VALOR ACEPTADO EN", "valor_aceptado_tramite"),
    ("CENTRO DE COSTO", "centro_costo"),
    ("CUENTA CONTABLE", "cuenta_contable"),
    ("VALOR REFACTURAR", "valor_refacturar"),
)

_MARCA_FALTA_HUMANO = "◄ DEFINIR"

# Con cuánto zoom se abre el acta en Excel (ver `escribir_en_modelo`).
ZOOM_DEL_ACTA = 100

# La letra para la que se dibujó el modelo 2026: sus renglones van en 17. Los
# renglones del acta van en 10 (MC-06), y el encabezado y el pie se achican en
# la misma proporción (ver `_encabezado_y_pie_a_escala`).
_LETRA_DEL_MODELO = 17

# Quién firma: la entidad del hospital va encima de las dos primeras firmas,
# como en el acta N° 868 (el técnico de glosas y el auditor médico).
ENTIDAD_HOSPITAL = "SINAC S.C - ESE HOSPITAL UNIVERSITARIO DE SANTANDER"


def _escribir(ws, fila: int, col: int, valor: Any) -> bool:
    """Escribe respetando las celdas combinadas del formato oficial.

    El encabezado del acta modelo tiene casi todas sus casillas combinadas
    —el NIT ocupa tres columnas, la razón social ocho— y openpyxl solo deja
    escribir en la celda de arriba a la izquierda del grupo: en cualquier
    otra levanta «attribute is read-only». Sin esto, generar el acta se cae
    en la primera casilla del encabezado.

    Devuelve False si el sitio ya estaba ocupado, para que quien llama siga
    buscando a la derecha.
    """
    from openpyxl.cell.cell import MergedCell

    celda = ws.cell(fila, col)
    if isinstance(celda, MergedCell):
        for rango in ws.merged_cells.ranges:
            if (rango.min_row <= fila <= rango.max_row) and (rango.min_col <= col <= rango.max_col):
                celda = ws.cell(rango.min_row, rango.min_col)
                break
        else:
            return False
    if celda.value not in (None, ""):
        return False
    celda.value = valor
    return True


def _buscar_etiqueta(ws, etiqueta: str, hasta_fila: int = 12) -> Optional[tuple[int, int]]:
    for fila in range(1, hasta_fila + 1):
        for col in range(1, 70):
            if _sin_tildes(ws.cell(fila, col).value).startswith(etiqueta):
                return fila, col
    return None


def _fila_encabezado_tabla(ws) -> tuple[int, dict[str, int]]:
    """Dónde empieza la tabla y qué columna es cada campo."""
    for fila in range(1, 30):
        etiquetas = {}
        for col in range(1, 70):
            texto = _sin_tildes(ws.cell(fila, col).value)
            if not texto:
                continue
            for prefijo, campo in _COLUMNAS_ACTA:
                if texto.startswith(prefijo) and campo not in etiquetas:
                    etiquetas[campo] = col
        if "factura" in etiquetas and "glosa_inicial" in etiquetas:
            return fila, etiquetas
    return 0, {}


def _fin_de_la_banda_de_datos(ws, fila_encabezado: int) -> int:
    """Hasta qué fila llegan los renglones de datos del modelo.

    El pie del acta (el bloque de observaciones y las firmas) vive en celdas
    COMBINADAS debajo de la tabla. Esa es la señal más confiable de dónde
    termina la banda de datos: la primera combinación que empieza por debajo
    del encabezado marca el arranque del pie.
    """
    inicios = [r.min_row for r in ws.merged_cells.ranges if r.min_row > fila_encabezado + 1]
    return (min(inicios) - 1) if inicios else fila_encabezado + 260


# Las hojas del modelo que no son parte del acta: borradores de quien armó
# el formato. Hoja2 traía 780 fórmulas, 260 de ellas contra un libro de otro
# PC («D:\\USUARIO CARTERA\\Downloads\\Copia de CONCILIACION HUS 26 27 Y
# 28 ENERO.xlsx»): Excel preguntaba por «vínculos» al abrir cada acta. Nada
# del acta las usa (comprobado el 06-10-2026) y el acta modelo de Yesid, la
# de FAMISANAR, no las tiene.
_HOJAS_DE_BORRADOR = ("Hoja1", "Hoja2", "Hoja3")


def _quitar_hojas_de_borrador(wb) -> None:
    for nombre in _HOJAS_DE_BORRADOR:
        if nombre in wb.sheetnames:
            del wb[nombre]
    # El vínculo al libro de afuera solo lo usaba Hoja2.
    wb._external_links = []


def _desplazar_lo_de_abajo(ws, desde: int, delta: int, ultima_previa: int) -> None:
    """Acomoda lo que openpyxl NO mueve al insertar o borrar filas.

    `insert_rows` y `delete_rows` mueven las celdas, pero dejan quietas las
    celdas combinadas, las alturas de las filas, los formatos condicionales
    y el área de impresión. Sin esto, el pie del acta («Esta acta presta
    mérito ejecutivo…», combinado en tres filas) quedaba partido: sus
    celdas subían y su combinación se quedaba abajo. Por eso, hasta el
    06-10-2026, el motor prefería no borrar filas y dejaba los 260 renglones
    del modelo vacíos — los «espacios» que vio Yesid.
    """
    from openpyxl.formatting.formatting import ConditionalFormattingList
    from openpyxl.worksheet.cell_range import CellRange

    # Celdas combinadas: las que estaban del pie hacia abajo bajan o suben.
    for rango in ws.merged_cells.ranges:
        if rango.min_row >= desde:
            rango.shift(row_shift=delta)

    # Alturas: cada fila del pie se lleva la suya.
    altos = {r: ws.row_dimensions[r].height for r in range(desde, ultima_previa + 1)}
    for r in range(min(desde, desde + delta), ultima_previa + max(delta, 0) + 1):
        ws.row_dimensions[r].height = None
    for r, alto in altos.items():
        ws.row_dimensions[r + delta].height = alto
    for r in range(ultima_previa + delta + 1, ultima_previa + 1):
        if r in ws.row_dimensions:
            del ws.row_dimensions[r]

    # Formatos condicionales: los de la tabla se estiran o encogen con ella.
    nueva = ConditionalFormattingList()
    for cf in ws.conditional_formatting:
        rangos = []
        for r in cf.sqref.ranges:
            r = CellRange(r.coord)
            if r.max_row >= 1_000_000:
                pass  # columnas enteras: no dependen de las filas
            elif r.min_row >= desde:
                r.shift(row_shift=delta)
            elif r.max_row >= desde - 1:
                r.expand(down=delta) if delta > 0 else r.shrink(bottom=-delta)
            rangos.append(r.coord)
        for regla in cf.rules:
            nueva.add(" ".join(rangos), regla)
    ws.conditional_formatting = nueva

    # El área de impresión termina donde termina el pie.
    if ws.print_area:
        area = str(ws.print_area).split("!")[-1].replace("$", "")
        rango = CellRange(area)
        if rango.max_row >= desde:
            rango.expand(down=delta) if delta > 0 else rango.shrink(bottom=-delta)
        ws.print_area = rango.coord


def _acomodar_la_tabla(ws, fila_enc: int, fin_banda: int, n_lineas: int) -> int:
    """Deja la tabla del tamaño exacto del acta y devuelve la fila de TOTALES.

    Pedido de Yesid (06-10-2026), con el acta de S.O.S. abierta: «corregir
    todos estos espacios». El modelo trae 260 renglones fijos; un acta de 9
    salía con 251 filas en blanco antes de los totales y la firma. Ahora el
    pie del acta (totales, observaciones, firma) sube hasta el último
    renglón, como en el acta de FAMISANAR que el área toma de modelo. Y si
    la mesa trae MÁS de 260 renglones, se agregan filas con el mismo
    formato: antes, el renglón 261 se escribía encima de los totales.
    """
    from copy import copy

    primera = fila_enc + 1
    pie = fin_banda + 1
    delta = (primera + max(n_lineas, 1)) - pie
    if delta == 0:
        return pie
    ultima_previa = ws.max_row
    if any(
        r.min_row < pie <= r.max_row or (r.min_row > fila_enc and r.max_row < pie)
        for r in ws.merged_cells.ranges
    ):
        raise ValueError("El modelo cambió: hay celdas combinadas dentro de la tabla del acta.")
    alto_renglon = ws.row_dimensions[primera].height
    if delta < 0:
        ws.delete_rows(pie + delta, -delta)
        _desplazar_lo_de_abajo(ws, pie, delta, ultima_previa)
    else:
        ws.insert_rows(pie, delta)
        # Primero se baja el pie (con sus alturas); después los renglones
        # nuevos toman el formato del primero de la tabla.
        _desplazar_lo_de_abajo(ws, pie, delta, ultima_previa)
        # La última columna se calcula UNA vez: `ws.max_column` recorre todas
        # las celdas de la hoja cada vez que se pregunta, y dentro del ciclo
        # se preguntaba por cada renglón nuevo. Con la hoja de trabajo de
        # 11.239 renglones (23-10-2026) eso solo eran casi 5 minutos, y el
        # túnel cortaba con «error 524». Copiar formatos no agrega columnas.
        ultima_col = ws.max_column
        for fila in range(pie, pie + delta):
            ws.row_dimensions[fila].height = alto_renglon
            for col in range(1, ultima_col + 1):
                # Una copia, no el mismo formato: si no, achicar la letra de
                # un texto larguísimo la achicaba en TODA la columna (13-10:
                # 1.248 celdas en Arial 8 en el acta real de NUEVA EPS).
                ws.cell(fila, col)._style = copy(ws.cell(primera, col)._style)
    return pie + delta


def _escribir_totales(ws, fila_enc: int, fila_total: int) -> None:
    """La fila TOTALES con sus sumas, y el encabezado que las muestra.

    En el modelo, la barra azul de totales estaba vacía y las casillas del
    encabezado «VALOR ACEPTA IPS» y «VALOR LEVANTA EPS» no tenían dónde
    poner el número; «VALOR A REFACTURAR» y «VALOR REFACTURAR» apuntaban a
    esa fila vacía. Yesid: «deberían salir la cantidad de los valores».

    Se suman todas las columnas de plata MENOS «VALOR FACTURA»: una factura
    con nueve glosas trae su valor repetido en las nueve, y sumarlo daría
    nueve veces la factura (en S.O.S., $4.995.900 por una de $555.100).
    Van como fórmulas, para que el total siga cuadrando si el auditor
    corrige un renglón en Excel.
    """
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    from openpyxl.worksheet.cell_range import CellRange

    primera, ultima = fila_enc + 1, fila_total - 1
    blanco = Font(bold=True, color="FFFFFFFF")
    sumas: dict[str, str] = {}
    # Solo las columnas del acta que se imprime: a la derecha hay columnas de
    # apoyo (VALOR NC, VALOR ND…) que no van en el acta firmada.
    hasta = ws.max_column
    if ws.print_area:
        hasta = CellRange(str(ws.print_area).split("!")[-1].replace("$", "")).max_col
    for col in range(1, hasta + 1):
        titulo = _sin_tildes(ws.cell(fila_enc, col).value)
        if not titulo.startswith("VALOR") or titulo.startswith("VALOR FACTURA"):
            continue
        letra = get_column_letter(col)
        celda = ws.cell(fila_total, col)
        celda.value = f"=SUM({letra}{primera}:{letra}{ultima})"
        celda.number_format = ws.cell(primera, col).number_format
        celda.font = blanco
        sumas[titulo] = f"{letra}{fila_total}"

    # El rótulo va en la primera celda de la barra azul, si el modelo no
    # trae ya el suyo (el 2026 dice «TOTAL» en la columna del código).
    ya_tiene = any(
        _sin_tildes(ws.cell(fila_total, col).value).startswith("TOTAL")
        for col in range(1, ws.max_column + 1)
    )
    for col in range(1, ws.max_column + 1):
        if ya_tiene:
            break
        celda = ws.cell(fila_total, col)
        if celda.fill and celda.fill.fill_type and celda.value in (None, ""):
            try:
                celda.value = "TOTALES"
                celda.font = blanco
                break
            except AttributeError:  # parte de una celda combinada
                continue  # adorno: parte de una celda combinada: se prueba la columna siguiente

    # El encabezado, por su etiqueta: VALOR ACEPTA IPS → la suma de lo
    # aceptado, y así. «VALOR A REFACTURAR» es lo RATIFICADO, como en el
    # modelo (T9 = P272) y en el acta de FAMISANAR (R7 = N135).
    def total_de(*prefijos: str) -> str:
        for titulo, ref in sumas.items():
            if any(titulo.startswith(p) for p in prefijos):
                return ref
        return ""

    for etiqueta, columna in (
        # Lo que entra a la mesa: la suma del PENDIENTE POR CONCILIAR (M9 =
        # M13 en el modelo 2026). En los modelos que no traen fórmula ahí,
        # la casilla ya viene llena con el valor y no se toca.
        ("VALOR A CONCILIAR", total_de("VALOR PENDIENTE")),
        ("VALOR ACEPTA IPS", total_de("VALOR ACEPTA IPS")),
        ("VALOR LEVANTA EPS", total_de("VALOR LEVANTA")),
        ("VALOR A REFACTURAR", total_de("VALOR RATIFICADO")),
        ("VALOR REFACTURAR", total_de("VALOR REFACTURAR")),
    ):
        sitio = _buscar_etiqueta(ws, etiqueta, hasta_fila=fila_enc - 1)
        if not sitio or not columna:
            continue
        fila, col = sitio
        for salto in range(1, 6):
            celda = ws.cell(fila, col + salto)
            if _sin_tildes(celda.value).startswith("VALOR"):
                break  # llegó a la etiqueta siguiente sin sitio libre
            if isinstance(celda.value, str) and celda.value.startswith("="):
                celda.value = None  # la fórmula vieja apuntaba a la fila vacía
            elif celda.value not in (None, ""):
                break  # la casilla ya tiene su valor escrito
            if _escribir(ws, fila, col + salto, f"={columna}"):
                break


# ─── Que todo el texto se vea ────────────────────────────────────────────
# Pedido de Yesid (06-10-2026): «en el Excel deben salir ajustadas las letras
# para que todo se pueda ver bien». Los renglones del modelo tienen alto
# fijo (21,75 puntos con letra de 17): una descripción de glosa de tres
# líneas se veía cortada, y Excel no agranda solo una fila que ya trae alto.
_ALTO_MAXIMO_EXCEL = 409.0  # puntos: Excel no deja una fila más alta
_LETRA_MINIMA = 8
# Ancho medio de una letra, en «em». La Bookman del modelo es ancha y el
# texto va casi todo en mayúscula: se calcula de más antes que de menos.
_ANCHO_LETRA = 0.70
# La Arial es más angosta: una mayúscula mide en promedio unos 0,67 em, y el
# espacio y la «I» mucho menos. Se deja un poco por encima, por si acaso.
_ANCHO_LETRA_POR_FUENTE = {"ARIAL": 0.66}

# Los renglones del acta van en MAYÚSCULAS y Arial 10 (Yesid, 13-10-2026:
# «todo esto debe salir en mayúsculas y en un formato de Arial y tamaño de
# 10»; escogió «todos los renglones»). El encabezado, los títulos de las
# columnas y las firmas quedan con la letra del modelo.
LETRA_DE_LOS_RENGLONES = "Arial"
TAMANO_DE_LOS_RENGLONES = 10


def _lineas_de_texto(texto: str, letras_por_linea: int) -> int:
    """Cuántas líneas ocupa el texto en la celda, partiendo por palabras
    como lo hace Excel."""
    total = 0
    for parrafo in str(texto).split("\n"):
        lineas, actual = 1, 0
        for palabra in parrafo.split():
            largo = len(palabra)
            if actual and actual + 1 + largo > letras_por_linea:
                lineas, actual = lineas + 1, 0
            if largo > letras_por_linea:  # una palabra más ancha que la celda
                lineas += (largo - 1) // letras_por_linea
                largo = largo % letras_por_linea or letras_por_linea
            actual = largo if not actual else actual + 1 + largo
        total += lineas
    return total


def _letras_por_linea(ancho_columna: float, tamano: float, fuente: str = "") -> int:
    pixeles = ancho_columna * 7 + 5 - 6  # menos el margen interno de la celda
    ancho_letra = _ANCHO_LETRA_POR_FUENTE.get((fuente or "").upper(), _ANCHO_LETRA)
    return max(1, int(pixeles / (tamano * 96 / 72 * ancho_letra)))


def _ajustar_el_texto(ws, filas: range, hasta_col: int) -> None:
    """Cada texto con ajuste de línea, y cada renglón del alto que pide su
    texto más largo. Si ni con la fila más alta que permite Excel cabe, la
    letra de ESA celda baja hasta que quepa (nunca de 8 puntos para abajo)."""
    from copy import copy

    from openpyxl.utils import get_column_letter

    for fila in filas:
        alto = ws.row_dimensions[fila].height or 15.0
        for col in range(1, hasta_col + 1):
            celda = ws.cell(fila, col)
            if not isinstance(celda.value, str) or celda.value.startswith("="):
                continue
            if not celda.alignment.wrap_text:
                alineacion = copy(celda.alignment)
                alineacion.wrap_text = True
                celda.alignment = alineacion
            ancho = ws.column_dimensions[get_column_letter(col)].width or 8.43
            original = tamano = float(celda.font.sz or 11)
            while True:
                lineas = _lineas_de_texto(
                    celda.value, _letras_por_linea(ancho, tamano, celda.font.name)
                )
                # Alto de una línea: 1,25 veces la letra, pero nunca menos de
                # la letra más 3,25 puntos (Excel da 11,25 a una Arial de 8).
                necesita = lineas * max(tamano * 1.25, tamano + 3.25) + 4
                if necesita <= _ALTO_MAXIMO_EXCEL or tamano <= _LETRA_MINIMA:
                    break
                tamano -= 1
            if tamano != original:
                letra = copy(celda.font)
                letra.sz = tamano
                celda.font = letra
            alto = max(alto, min(necesita, _ALTO_MAXIMO_EXCEL))
        ws.row_dimensions[fila].height = alto


def _encabezado_y_pie_a_escala(ws, fila_enc: int, fila_total: int) -> None:
    """El encabezado (hasta los títulos de la tabla) y el pie (debajo de la
    fila TOTAL) a la escala de los renglones.

    Yesid, con el acta 899 de CHICAMOCHA (14-10-2026): «la parte del
    encabezado sale demasiado grande impidiendo que sea legible su lectura».
    El modelo se dibujó para renglones en letra 17: título en 34, rótulos en
    16 y 17, alto de 470 puntos hasta la tabla. Con los renglones en Arial 10
    (MC-06), el encabezado —que queda fijo al bajar— ocupaba casi toda la
    pantalla, y el pie («Esta acta presta mérito…» en 24) se veía enorme.

    Todo se achica en la proporción 10/17: letras (nunca de 10 para abajo),
    altos de fila y los logos, sin deformarlos. La letra y la negrilla de cada
    casilla siguen siendo las del modelo.
    """
    from copy import copy

    from openpyxl.cell.cell import MergedCell
    from openpyxl.drawing.spreadsheet_drawing import OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    from openpyxl.utils import get_column_letter

    escala = TAMANO_DE_LOS_RENGLONES / _LETRA_DEL_MODELO
    filas = list(range(1, fila_enc + 1)) + list(range(fila_total + 1, ws.max_row + 1))

    # Los logos van anclados de celda a celda: si solo se achicaran las
    # filas, quedarían aplastados. Se pasan a un ancla de una celda con su
    # tamaño de hoy, achicado igual en los dos sentidos.
    _EMU_POR_PUNTO, _EMU_POR_PIXEL = 12700, 9525

    def ancho_px(col: int) -> float:
        w = ws.column_dimensions[get_column_letter(col + 1)].width or 8.43
        return w * 7 + 5

    def alto_pt(fila: int) -> float:
        return ws.row_dimensions[fila + 1].height or 15.0

    for imagen in getattr(ws, "_images", []):
        ancla = imagen.anchor
        if not hasattr(ancla, "to") or ancla.to is None:
            continue
        de, a = ancla._from, ancla.to
        ancho = sum(ancho_px(c) for c in range(de.col, a.col)) * _EMU_POR_PIXEL
        ancho += a.colOff - de.colOff
        alto = sum(alto_pt(f) for f in range(de.row, a.row)) * _EMU_POR_PUNTO
        alto += a.rowOff - de.rowOff
        de.rowOff = int(de.rowOff * escala)
        # Las columnas no se achican: el logo se corre la mitad de lo que se
        # achicó, para que siga centrado donde estaba.
        corrido = de.colOff + int(ancho * (1 - escala) / 2)
        while corrido >= ancho_px(de.col) * _EMU_POR_PIXEL:
            corrido -= int(ancho_px(de.col) * _EMU_POR_PIXEL)
            de.col += 1
        de.colOff = corrido
        imagen.anchor = OneCellAnchor(
            _from=de, ext=XDRPositiveSize2D(int(ancho * escala), int(alto * escala))
        )

    ultima_col = ws.max_column  # una vez: preguntarlo recorre toda la hoja
    for fila in filas:
        mayor = 0.0  # la letra más grande con texto en la fila, ya achicada
        for col in range(1, ultima_col + 1):
            celda = ws.cell(fila, col)
            if isinstance(celda, MergedCell) or not celda.font or not celda.font.sz:
                continue
            letra = copy(celda.font)
            letra.sz = max(TAMANO_DE_LOS_RENGLONES, round(float(celda.font.sz) * escala))
            celda.font = letra
            if celda.value not in (None, ""):
                mayor = max(mayor, float(letra.sz))
        alto = ws.row_dimensions[fila].height
        if alto:
            # Nunca más bajo que su letra: la letra no baja de 10, y en el
            # pie del modelo había filas justas para su Bookman 16 (20,25).
            ws.row_dimensions[fila].height = round(max(alto * escala, mayor * 1.35), 2)

    # Los títulos de la tabla: el alto justo para que se lean enteros.
    lineas = 1
    for col in range(1, ws.max_column + 1):
        celda = ws.cell(fila_enc, col)
        if isinstance(celda.value, str) and celda.value.strip():
            ancho = ws.column_dimensions[get_column_letter(col)].width or 8.43
            por_linea = _letras_por_linea(ancho, float(celda.font.sz or 10), celda.font.name)
            lineas = max(lineas, _lineas_de_texto(celda.value, por_linea))
    tamano = TAMANO_DE_LOS_RENGLONES
    ws.row_dimensions[fila_enc].height = lineas * max(tamano * 1.25, tamano + 3.25) + 8


def _letra_de_los_renglones(
    ws, filas: range, desde_col: int, hasta_col: int, alto: Optional[float] = 15.0
) -> None:
    """Arial 10 y MAYÚSCULAS en los renglones de la tabla (ver
    `LETRA_DE_LOS_RENGLONES`). Se conserva lo demás de la letra del modelo
    —negrilla, color— y se arranca cada fila de un alto de letra de 10: el
    del modelo (21,75 puntos) era para su letra de 17. Con `alto=None` la
    fila conserva el alto del modelo (la barra azul de TOTALES)."""
    from copy import copy

    from openpyxl.cell.cell import MergedCell

    # Cada letra nueva se arma UNA vez por letra del modelo y se reusa. Copiar
    # una letra en openpyxl la serializa y la vuelve a armar; hacerlo en cada
    # celda era la mayor parte del tiempo con la hoja de trabajo de 11.239
    # renglones (23-10-2026). El acta sale igual: Excel guarda las letras
    # por su valor, no por cuál objeto se usó.
    hechas: dict[int, Any] = {}
    for fila in filas:
        for col in range(desde_col, hasta_col + 1):
            celda = ws.cell(fila, col)
            if isinstance(celda, MergedCell):
                continue
            clave = celda._style.fontId
            letra = hechas.get(clave)
            if letra is None:
                letra = copy(celda.font)
                letra.name = LETRA_DE_LOS_RENGLONES
                letra.sz = TAMANO_DE_LOS_RENGLONES
                hechas[clave] = letra
            celda.font = letra
            if isinstance(celda.value, str) and not celda.value.startswith("="):
                # Sin el «_x000D_» de Excel: en mayúscula ya no se esconde.
                celda.value = en_mayuscula_para_excel(celda.value)
        if alto is not None:
            ws.row_dimensions[fila].height = alto


def _fecha_de_verdad(valor: Any) -> Any:
    """«2025-02-23» → la fecha, para que Excel la muestre con el formato de
    la columna y se pueda ordenar. Lo que no sea una fecha queda como está."""
    if isinstance(valor, (date, datetime)):
        return valor
    texto = str(valor).strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto[:10], formato)
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; lo que no es fecha queda como está
    return valor


def _celda_de(ws, fila: int, col: int):
    """La celda donde de verdad se escribe: la de arriba a la izquierda si
    (fila, col) es parte de una combinada."""
    for rango in ws.merged_cells.ranges:
        if rango.min_row <= fila <= rango.max_row and rango.min_col <= col <= rango.max_col:
            return ws.cell(rango.min_row, rango.min_col)
    return ws.cell(fila, col)


def _escribir_firmas(ws, fila_total: int, firmas: list[dict], entidad: str) -> None:
    """Las firmas al pie, en las casillas NOMBRE / CARGO / CORREO del modelo.

    Pedido de Yesid (06-10-2026): las firmas se escriben al abrir la mesa y
    salen en el acta. El modelo 2026 trae cuatro: dos arriba (en el acta
    N° 868, el técnico de glosas y el auditor médico, con la entidad del
    hospital encima) y dos abajo, que se usan para la EPS. Si nadie de la
    EPS firma —como en la 868—, el bloque de abajo se deja en blanco y el
    área de impresión termina en las firmas del hospital.

    Sin firmas escritas, el pie se deja como viene en el modelo, para
    llenarlo a mano.
    """
    from openpyxl.worksheet.cell_range import CellRange

    if not any((f or {}).get("nombre") for f in firmas):
        return
    casillas = sorted(
        (c.row, c.column)
        for fila in ws.iter_rows(min_row=fila_total + 1, max_row=ws.max_row)
        for c in fila
        if _sin_tildes(c.value).startswith("NOMBRE")
    )

    def poner(fila: int, col: int, valor: str) -> None:
        from copy import copy

        celda = _celda_de(ws, fila, col)
        if not isinstance(celda.value, str) or not celda.value.strip().endswith(":"):
            celda.value = valor or None
            # La letra del rótulo, sin negrilla: en el modelo la casilla del
            # dato traía Calibri 11 y el nombre salía en otra letra que el
            # cargo y el correo (acta 899 de CHICAMOCHA, 14-10-2026).
            rotulo = ws.cell(fila, col - 1)
            letra = copy(rotulo.font)
            letra.b = False
            celda.font = letra
            # Y a la misma altura que su rótulo (el modelo lo traía abajo).
            alineacion = copy(celda.alignment)
            alineacion.vertical = rotulo.alignment.vertical
            celda.alignment = alineacion

    for n, (fila, col) in enumerate(casillas):
        firma = firmas[n] if n < len(firmas) else {}
        firma = firma or {}
        es_eps = n >= 2
        if not firma.get("nombre") and not es_eps:
            continue
        # La etiqueta de cada dato está en la columna de NOMBRE; el dato, a
        # su derecha. Si la etiqueta no está donde se espera, no se escribe.
        for salto, dato in ((0, "nombre"), (1, "cargo"), (2, "correo")):
            if _sin_tildes(ws.cell(fila + salto, col).value).startswith(dato.upper()):
                poner(fila + salto, col + 1, (firma.get(dato) or "").strip())
        encima = _celda_de(ws, fila - 1, col)
        if not firma.get("nombre"):
            encima.value = None  # bloque de la EPS sin firma
        elif es_eps:
            encima.value = (entidad or "").strip() or None
        else:
            encima.value = ENTIDAD_HOSPITAL

    # Nadie de la EPS firma: el acta impresa termina en las firmas de arriba,
    # y el bloque de abajo queda sin rótulos sueltos.
    eps = [firmas[n] for n in (2, 3) if n < len(firmas)]
    if len(casillas) > 2 and not any((f or {}).get("nombre") for f in eps):
        for fila, col in casillas[2:]:
            for salto in range(3):
                celda = ws.cell(fila + salto, col)
                if _sin_tildes(celda.value).startswith(("NOMBRE", "CARGO", "CORREO")):
                    celda.value = None
        fila_fin = max(f for f, _ in casillas[:2]) + 2
        if ws.print_area:
            rango = CellRange(str(ws.print_area).split("!")[-1].replace("$", ""))
            if rango.max_row > fila_fin:
                rango.shrink(bottom=rango.max_row - fila_fin)
                ws.print_area = rango.coord


def escribir_en_modelo(
    resultado: Resultado,
    modelo: bytes,
    encabezado: Encabezado,
    marcar_pendientes: bool = True,
) -> bytes:
    """Vuelca el acta sobre el formato oficial y devuelve un .xlsx.

    Pedido de Yesid (06-10-2026): «es mejor que salga en formato .xlsx».
    Hasta ese día salía el .xlsm con sus macros, y Excel lo abría
    «[Reparado]» (ACTA_SINAC_6.xlsm): openpyxl no sabe guardar el botón de
    la macro, y el arreglo de septiembre —reponer a mano las partes que se
    llevaba— dejaba piezas sueltas. La macro hacía dos cosas que el motor ya
    hace en la pantalla «Acta de la mesa (Excel)»: revisar que ningún
    renglón acepte más de lo glosado y sacar el PDF para firmar.

    El acta sale del tamaño exacto (ver `_acomodar_la_tabla`) y con la fila
    de TOTALES llena (ver `_escribir_totales`).

    Las casillas que tiene que decidir una persona salen marcadas con
    «◄ DEFINIR» en vez de vacías: una celda en blanco en un acta de cien
    renglones se pasa por alto; un texto raro, no.
    """
    import openpyxl

    wb = openpyxl.load_workbook(BytesIO(modelo))  # sin macros: sale .xlsx
    _quitar_hojas_de_borrador(wb)
    ws = wb["ACTA"] if "ACTA" in wb.sheetnames else wb.worksheets[0]

    acta = resultado.acta
    valores = {
        "nit": encabezado.nit,
        "razon_social": encabezado.razon_social,
        "fecha_conciliacion": encabezado.fecha_conciliacion,
        # Sin el «N°» que se haya escrito delante (el rótulo ya dice NUMERO).
        "numero_acta": numero_de_acta_limpio(encabezado.numero_acta),
        "periodo": encabezado.periodo,
        "cantidad_facturas": acta.cantidad_facturas_declarada,
        "valor_a_conciliar": acta.valor_a_conciliar_declarado,
    }
    for etiqueta, campo in _CASILLAS_ENCABEZADO:
        valor = valores.get(campo)
        if valor in (None, ""):
            continue
        sitio = _buscar_etiqueta(ws, etiqueta)
        if sitio is None:
            continue
        fila, col = sitio
        # A la derecha de la etiqueta, en la primera celda libre: el formato
        # deja una o dos columnas de separación según la casilla.
        for salto in range(1, 6):
            if _escribir(ws, fila, col + salto, valor):
                if campo == "cantidad_facturas":
                    # La casilla del modelo trae formato de plata, y el acta decía «$ 14»
                    # facturas (FAMISANAR, 27-11-2026) o «$ 10» (EMSSANAR, 03-12-2026).
                    _celda_de(ws, fila, col + salto).number_format = "0"
                break

    fila_enc, columnas = _fila_encabezado_tabla(ws)
    if not columnas:
        raise ValueError(
            "El modelo no tiene la tabla del acta (no se encontró la fila con "
            "«NUMERO FACTURA» y «VALOR GLOSA INICIAL»)."
        )
    fila_total = _acomodar_la_tabla(
        ws, fila_enc, _fin_de_la_banda_de_datos(ws, fila_enc), len(acta.lineas)
    )

    from openpyxl.utils import get_column_letter

    faltantes = {a.factura for a in resultado.avisos}
    # El ratificado, como en el modelo 2026: lo que entró a la mesa menos lo
    # que acepta la IPS y lo que levanta la entidad (P = M − N − O). Si el
    # auditor corrige un valor en Excel, el ratificado se corrige solo.
    resta = all(c in columnas for c in ("pendiente", "acepta_ips", "levanta_entidad"))
    for n, linea in enumerate(acta.lineas):
        fila = fila_enc + 1 + n
        for campo, col in columnas.items():
            valor = getattr(linea, campo, "")
            if campo == "pendiente":
                # «VALOR PENDIENTE POR CONCILIAR» es lo que ENTRA a la mesa
                # (glosa − aceptado en trámite), no lo que queda.
                valor = round(linea.por_conciliar, 2)
            if campo == "ratificado" and resta:
                m, a, lv = (
                    get_column_letter(columnas[c])
                    for c in ("pendiente", "acepta_ips", "levanta_entidad")
                )
                valor = f"={m}{fila}-{a}{fila}-{lv}{fila}"
            if campo == "tipo_glosa" and not valor and marcar_pendientes:
                valor = _MARCA_FALTA_HUMANO if linea.factura in faltantes else ""
            if campo == "tipificacion" and not valor and marcar_pendientes:
                valor = _MARCA_FALTA_HUMANO
            if campo == "fecha_factura" and valor:
                valor = _fecha_de_verdad(valor)
            destino = ws.cell(fila, col)
            from openpyxl.cell.cell import MergedCell

            if isinstance(destino, MergedCell):
                for rango in ws.merged_cells.ranges:
                    if (rango.min_row <= fila <= rango.max_row) and (
                        rango.min_col <= col <= rango.max_col
                    ):
                        destino = ws.cell(rango.min_row, rango.min_col)
                        break
                else:
                    continue
            destino.value = valor if valor != "" else None
            if campo == "fecha_factura" and isinstance(destino.value, (date, datetime)):
                # El modelo trae el formato gringo (mm-dd-yy): «05-21-26».
                destino.number_format = "DD/MM/YYYY"

    _letra_de_los_renglones(
        ws, range(fila_enc + 1, fila_total), min(columnas.values()), max(columnas.values())
    )
    _ajustar_el_texto(ws, range(fila_enc + 1, fila_total), max(columnas.values()))
    _escribir_totales(ws, fila_enc, fila_total)
    # La fila de TOTALES también es un renglón de la tabla: misma letra.
    _letra_de_los_renglones(
        ws,
        range(fila_total, fila_total + 1),
        min(columnas.values()),
        max(columnas.values()),
        alto=None,
    )
    _escribir_firmas(ws, fila_total, acta.firmas, encabezado.razon_social or acta.razon_social)
    _encabezado_y_pie_a_escala(ws, fila_enc, fila_total)
    # El modelo viejo traía los paneles inmovilizados en la fila 268: el acta
    # se abría con la tabla escondida arriba y un mar de filas vacías. El
    # 2026 los trae bajo el encabezado de la tabla (A12), que sí sirve en un
    # acta larga. Desde el 06-10-2026 también quedan fijas las columnas hasta
    # la factura: la tabla tiene 21 columnas y, al correrse a la derecha, el
    # auditor perdía de vista de qué factura era cada valor.
    if ws.freeze_panes:
        from openpyxl.utils.cell import coordinate_from_string

        if coordinate_from_string(ws.freeze_panes)[1] > fila_enc + 1:
            ws.freeze_panes = None
        elif "factura" in columnas:
            ws.freeze_panes = ws.cell(fila_enc + 1, columnas["factura"] + 1).coordinate
    ws.sheet_view.topLeftCell = "A1"
    # El modelo se abre al 40 %: Yesid, con el acta 11 (06-10-2026), «siento
    # que todo está muy pequeño, que no se ve nada». Al 75 % la letra de 17
    # del modelo se leía bien; con los renglones en Arial 10 (13-10-2026), al
    # 75 % quedaba en 7,5 puntos, casi lo del 40 % de antes: se abre al 100 %.
    # La impresión no cambia (va ajustada a la hoja) y para firmar está el PDF.
    ws.sheet_view.zoomScale = ZOOM_DEL_ACTA
    ws.sheet_view.zoomScaleNormal = ZOOM_DEL_ACTA
    # Los totales son fórmulas: que Excel las calcule apenas abra el libro.
    wb.calculation.fullCalcOnLoad = True
    from app.services.acta_conciliacion_excel import sin_selecciones_huerfanas

    sin_selecciones_huerfanas(wb)

    salida = BytesIO()
    wb.save(salida)
    wb.close()
    return salida.getvalue()


# ═══════════════════════════════════════════════════════════════════════
#  La memoria: lo que ya se decidió una vez no se vuelve a preguntar
# ═══════════════════════════════════════════════════════════════════════


def memoria_de(db: Any, facturas: list[str]) -> dict[tuple[str, str], str]:
    """Lo aprendido en mesas anteriores para estas facturas.

    Una sola consulta con todas las facturas, no una por factura: un acta de
    cien cuentas con doscientos renglones haría doscientas consultas.
    """
    from app.models.db import ConciliacionTipificacionRecord

    claves = [clave_factura(f) for f in facturas]
    claves = [c for c in claves if c]
    if not claves:
        return {}

    recordado: dict[tuple[str, str], str] = {}
    # Se pregunta de a mil: SQLite no acepta un IN ilimitado.
    for i in range(0, len(claves), 1000):
        filas = (
            db.query(
                ConciliacionTipificacionRecord.factura_clave,
                ConciliacionTipificacionRecord.cod_glosa,
                ConciliacionTipificacionRecord.tipo_glosa,
            )
            .filter(ConciliacionTipificacionRecord.factura_clave.in_(claves[i : i + 1000]))
            .filter(ConciliacionTipificacionRecord.tipo_glosa.isnot(None))
            .all()
        )
        for factura, cod, tipo in filas:
            if tipo:
                recordado[(factura, cod)] = tipo
    return recordado


def aprender(
    db: Any,
    lineas: list[LineaActa],
    numero_acta: str = "",
    usuario: str = "",
) -> dict[str, int]:
    """Guarda lo que una persona decidió, para no volver a preguntárselo.

    Se llama con el acta YA trabajada. Solo se aprende de las líneas que
    traen tipo escrito y que no son la marca de pendiente: si el auditor dejó
    la casilla sin resolver, no hay nada que aprender.
    """
    from app.models.db import ConciliacionTipificacionRecord

    parte = {"nuevas": 0, "actualizadas": 0, "sin_dato": 0}
    for linea in lineas:
        clave = clave_factura(linea.factura)
        cod = (linea.cod_glosa or "").strip().upper()
        tipo = (linea.tipo_glosa or "").strip().upper()
        if not clave or not cod or not tipo or _MARCA_FALTA_HUMANO in tipo:
            parte["sin_dato"] += 1
            continue

        fila = (
            db.query(ConciliacionTipificacionRecord)
            .filter(ConciliacionTipificacionRecord.factura_clave == clave)
            .filter(ConciliacionTipificacionRecord.cod_glosa == cod)
            .first()
        )
        if fila is None:
            db.add(
                ConciliacionTipificacionRecord(
                    factura_clave=clave,
                    cod_glosa=cod,
                    tipificacion=(linea.tipificacion or "").strip().upper() or None,
                    tipo_glosa=tipo,
                    tipo_deducido=TIPO_POR_TIPIFICACION.get(
                        TIPIFICACION_POR_FAMILIA.get(familia_de(cod), ""), ""
                    )
                    or None,
                    definido_por=(usuario or "")[:200] or None,
                    numero_acta=(numero_acta or "")[:60] or None,
                )
            )
            parte["nuevas"] += 1
        elif fila.tipo_glosa != tipo:
            fila.tipo_glosa = tipo
            fila.definido_por = (usuario or "")[:200] or fila.definido_por
            fila.numero_acta = (numero_acta or "")[:60] or fila.numero_acta
            parte["actualizadas"] += 1
    db.commit()
    return parte
