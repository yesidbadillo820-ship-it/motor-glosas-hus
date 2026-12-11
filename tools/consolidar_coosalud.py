"""consolidar_coosalud.py — Consolida GLOSAS/DETALLES/FACTURAS de COOSALUD y arma el archivo de OBJECIONES (DGH).

Automatiza los pasos manuales que siguen después de organizar el ZIP con
`organizar_cargue_masivo_coosalud.py` (puntos 2 a 5 de la guía de cartera):

  1. CONSOLIDADO GLOSAS.xlsx
       - Hoja GLOSAS: todas las filas de GLOSAS HUS*.xlsx + columna
         OBSERVACION FINAL = codigo_glosa + " " + justificacion_glosa + "$" + valor_total_glosa
       - Hoja AGRUPADO: una fila por id_detalle con las observaciones combinadas
         (reemplaza el "Agrupar por" + Text.Combine de Power Query).
  2. CONSOLIDADO DETALLE.xlsx
       - Todas las filas de DETALLE HUS*.xlsx + columna OBSERVACION FINAL
         buscada por id_detalle (reemplaza el BUSCARV).
  3. CONSOLIDADO FACTURAS.xlsx
       - Todas las filas de HUS*.xlsx (cabeceras de factura).
  4. SERVICIOS FACTURADOS COOSALUD.xlsx  (solo si se pasa --servicios)
       - La base DGH filtrada: SOLO las facturas trabajadas y SOLO 10 columnas.
       - "Arreglada": en los medicamentos (que vienen con SLNSERPRO_SERVICIO
         vacío) se rellenan SERVICIO/CUPS y descripciones con el código y
         nombre del medicamento, igual que en el proceso manual.
       - Se lee en streaming: la base puede pesar 80MB+ sin agotar la memoria.
  5. OBJECIONES.xlsx  (formato de cargue DGH, igual al archivo de ejemplo)
       - POR LOTE: como el cargue de DGH solo soporta 300 facturas, si la
         carpeta viene en LOTE 01/LOTE 02/... cada lote produce SU PROPIO juego
         de archivos en CONSOLIDADOS\\LOTE XX\\ ("OBJECIONES LOTE 01.xlsx", etc.)
         con el consecutivo arrancando en 1. Sin lotes, sale todo junto como antes.
       - Una fila por servicio glosado (id_detalle con glosas):
         CDCONSEC    consecutivo por factura, como texto (1,1,1... 2,2,2...)
         CDFECDOC    --fecha como fecha Excel (día de la carpeta que se revisa)
         CRNCXC      factura con ceros: HUS0000496207
         CROFECOBJ   --fecha
         CROREFERE / CROOBSERV / CRNCLAOBJ / IDRIPS / CTNCENCOS   vacíos
         CROCLAOBJ   0
         GENUSUARIO4 999 (texto)
         CRNCONOBJ   código completo de la glosa del servicio. Una glosa CL
                     (médica) tiene PRIORIDAD sobre las demás: si el servicio
                     tiene alguna CL, va la CL (la de mayor valor entre las CL);
                     si no hay CL, va la de mayor valor (TA2901, ...)
         SLNSERPRO   codigo_servicio del DETALLE; si se pasa la base DGH y la
                     fila cruza, manda el código DGH (con sufijo H si lo trae).
                     Con la base DGH, nunca va un código que la factura no
                     tenga en DGH (regla 3 de CLAUDE.md):
                     - el servicio que DGH no tiene en la factura se COMPLETA
                       con otro renglón de DGH de esa misma factura (hoja
                       COMPLETADOS del REVISAR, para confirmarlo);
                     - si el renglón que dio el cruce ya no tiene cupo, la
                       glosa entera pasa a otro renglón del MISMO servicio en
                       la factura (mismo CUPS o mismo código con otro sufijo),
                       si le cabe completa (hoja REUBICADOS);
                     - si el valor pasa del servicio o del saldo, se CAPA
                       (hoja VALOR_AJUSTADO).
                     Solo queda FUERA lo que no tiene de dónde salir: la
                     factura que no viene en la base DGH, o sin cupo en ningún
                     renglón (saldo $0, copago, servicio ya cubierto). Eso va
                     en la hoja NO_INCLUIDOS del archivo aparte
                     "REVISAR (no van en el cargue).xlsx", que no se sube.
                     Al final, el OBJECIONES terminado se revisa con
                     verificar_objeciones_dgh.py y el resultado sale en pantalla.
         CROVALOBJ   valor_glosado del servicio (número)
         CRDOBSERV   OBSERVACION FINAL combinada (una línea por glosa)
         CROTIPOBJ   por FACTURA, según el CRNCONOBJ escrito (no las glosas
                     crudas): 0=administrativa (ningún CRNCONOBJ es CL) ·
                     1=médica (todos los CRNCONOBJ son CL) · 2=mixta (unos CL y
                     otros no). TODAS las filas de la factura llevan el mismo tipo.
  6. CONSOLIDADO RESPUESTAS GLOSAS.xlsx  (respuestas predeterminadas del área)
       - Una fila por glosa con: numero_factura2 (HUS0000...), FECHA RADICACION
         (de la cabecera de factura), FECHA GLOSA (la fecha_glosa que trae
         cada glosa del portal; --fecha solo si el archivo no trae esa columna;
         si la celda viene vacía o ilegible, la glosa se contesta de fondo y
         nunca como extemporánea, con EXTEMPORANEA = SIN FECHA), FECHA DE
         VENCIMIENTO (+15 días hábiles), DIA (días hábiles radicación->glosa,
         festivos de Colombia incluidos), EXTEMPORANEA (>20 días hábiles,
         art. 57 Ley 1438/2011), COD RESPUESTA GLOSA / COD (RE9502 extemporánea
         · RE9901 a tiempo) y OBSERVACION RTA GLOSA (texto del área según tipo:
         TARIFAS, AUTORIZACION, FACTURACION, SOPORTES — editables arriba).
       - Hoja FACTURAS con la lista de facturas del lote.

DEFENSAS (validado con revisión adversarial):
  - Valores en formato colombiano ("1.234.567,89", "26,140") se parsean bien.
  - Archivos ~$ de Excel se ignoran; un xlsx corrupto aborta con nombre claro.
  - Si un lote trae los encabezados en otro orden, las filas se reordenan por nombre.
  - id_detalle/códigos tipados como número (123456.0) cruzan igual.
  - Archivos o filas duplicadas (mismo id_glosa / id_detalle) se saltan con aviso
    para no duplicar el valor objetado.
  - xlsx del portal con "dimension" mentirosa se leen completos (reset_dimensions).
  - Facturas que no siguen el patrón HUS se reportan.

USO
---

    REM Después de organizar el ZIP (los consolidados salen en <carpeta>\\CONSOLIDADOS)
    py consolidar_coosalud.py ^
        --carpeta "D:\\USUARIO CARTERA\\Desktop\\CARGUE MASIVO COOSALUD" ^
        --fecha 04/07/2026

    REM Con la base DGH para el punto 4 y el cruce SLNSERPRO del punto 5
    py consolidar_coosalud.py ^
        --carpeta   "D:\\USUARIO CARTERA\\Desktop\\CARGUE MASIVO COOSALUD" ^
        --fecha     04/07/2026 ^
        --servicios "D:\\...\\SERVICIOS FACTURADOS COOSALUD DGH.xlsx"

INSTALACIÓN (una vez):
    py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path
from typing import Iterator

# Lector de pesos compartido por los bots (ver `_dinero.py`): era la cuarta
# copia de la misma regla, y una de las cuatro estaba mal.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_numero as a_numero_compartido  # noqa: E402
from _cruce_dgh import con_codigo_slnserpro  # noqa: E402

try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except ImportError:  # pragma: no cover
    print("Falta openpyxl. Instalar con:  py -m pip install openpyxl")
    sys.exit(1)

logger = logging.getLogger("consolidar_coosalud")

# --- Estructura de la carpeta organizada (ver organizar_cargue_masivo_coosalud) ---
CARPETA_GLOSAS = "GLOSAS"
CARPETA_DETALLES = "DETALLES"
CARPETA_FACTURAS = "FACTURAS"
SALIDA_DEFECTO = "CONSOLIDADOS"

# Columnas mínimas que se esperan en los archivos del portal.
COL_GLOSAS_REQ = [
    "id_detalle",
    "numero_factura",
    "codigo_glosa",
    "justificacion_glosa",
    "valor_total_glosa",
]
COL_DETALLE_REQ = ["id_detalle", "numero_factura", "codigo_servicio", "valor_glosado"]

# Columnas que se conservan de la base DGH, ya "arreglada" (punto 4 de la guía).
COLS_SERVICIOS = [
    "FACTURA",
    "SLNSERPRO_SERVICIO",
    "DESCRIPCION INSTITUCIONAL",
    "SLNSERPRO_CUPS",
    "DESCRIPCION CUPS",
    "CODIGO_MEDICAMENTO",
    "NOMBRE_MEDICAMENTO",
    "CAT_SERVICIOS",
    "Vr_SERVICIO",
    "SALDO_FACT",
]
# Columnas de COLS_SERVICIOS que llevan códigos (se normalizan, ej. 890466.0 -> 890466).
COLS_SERVICIOS_CODIGO = {"SLNSERPRO_SERVICIO", "SLNSERPRO_CUPS", "CODIGO_MEDICAMENTO"}

# Encabezados y formatos de celda del archivo de OBJECIONES (tomados de la
# plantilla DGH real: fechas mm-dd-yy, valores con miles, el resto texto).
COLS_OBJECIONES = [
    ("CDCONSEC", "@"),
    ("CDFECDOC", "mm-dd-yy"),
    ("CRNCXC", "@"),
    ("CROFECOBJ", "mm-dd-yy"),
    ("CROREFERE", "@"),
    ("CROOBSERV", "@"),
    ("CROCLAOBJ", "General"),
    ("CRNCLAOBJ", "@"),
    ("GENUSUARIO4", "@"),
    ("CRNCONOBJ", "@"),
    ("SLNSERPRO", "@"),
    ("IDRIPS", "@"),
    ("CTNCENCOS", "@"),
    ("CROVALOBJ", '_-* #,##0_-;\\-* #,##0_-;_-* "-"_-;_-@_-'),
    ("CRDOBSERV", "@"),
    ("CROTIPOBJ", "0"),
]

RE_NUM_FACTURA = re.compile(r"HUS0*(\d+)", re.IGNORECASE)

# ============================================================================
# CONSOLIDADO DE RESPUESTAS A GLOSAS (respuestas predeterminadas del área)
# ----------------------------------------------------------------------------
# La Ley 1438 de 2011 (art. 57) da a la EPS 20 días HÁBILES desde la
# radicación de la factura para formular la glosa. Si la glosa llegó después,
# es EXTEMPORÁNEA y se responde con RE9502; si llegó a tiempo, se responde con
# RE9901 y el texto predeterminado según el tipo de glosa.
# Estos textos son EDITABLES: cambiarlos aquí cambia el archivo de respuestas.

DIAS_HABILES_EPS = 20  # plazo de la EPS para glosar (art. 57, Ley 1438/2011)
DIAS_HABILES_RESPUESTA = 15  # plazo del prestador para responder la glosa

COD_RTA_EXTEMPORANEA = "RE9502"
DESC_RTA_EXTEMPORANEA = (
    "RE9502 - La glosa no procede por haber sido generada fuera de los términos "
    "establecidos por la Ley configurándose la aceptación tácita de la factura "
    "de venta en salud"
)
COD_RTA_NORMAL = "RE9901"
DESC_RTA_NORMAL = "RE9901 - Respuesta a glosa dentro de los términos establecidos por la Ley"

COD_RTA_TOPES = "RE9602"
DESC_RTA_TOPES = "RE9602 - Respuesta a glosa por topes autorizados"
# Texto del área para la glosa de "FACTURA EXCEDE TOPES AUTORIZADOS". Queda
# guardado pero el bot NO lo pone solo: el área decide en qué lote se usa. Hoy
# todas las glosas de cobertura salen con RE9901 y el texto de COBERTURA.
OBS_TOPES_AUTORIZADOS = (
    "NOS PERMITIMOS INFORMAR QUE NO SE ACEPTA NI TRAMITA MOTIVO DE GLOSA "
    'DENOMINADA "FACTURA EXCEDE TOPES AUTORIZADOS", TODA VEZ QUE LA CAUSAL '
    "INVOCADA POR LA ERP COOSALUD, NO SE ENCUENTRA DESCRITA DENTRO DEL ANEXO 6 "
    "DE LA RESOLUCIÓN 3047 DE 2008, CONSIDERÁNDOSE ASÍ ESTA GLOSA, UNA MANIOBRA "
    "INDEBIDA QUE CONLLEVA A UNA DILACIÓN EN EL PAGO DE LAS FACTURAS RADICADAS A "
    "LA ERP; POR ENCONTRARSE IMPERTINENTE FRENTE A LA TIPOLOGÍA CONTRACTUAL "
    "ACORDADA POR LAS PARTES. ESTA ENTIDAD NO EVIDENCIA NINGUNA CIRCUNSTANCIA EL "
    "QUE DE LUGAR A LA GLOSA. ES DE ANOTAR QUE LAS RESPECTIVAS FACTURAS DE VENTA "
    "FUERON RADICADAS CON LOS SOPORTES QUE RESPALDAN LA PRESTACIÓN DEL SERVICIO"
)

# Texto de la glosa extemporánea (actualizado por el área el 07-09-2026).
# Lleva DOS datos que cambian por factura: los días hábiles que pasaron entre la
# radicación y la glosa, y la fecha de radicación. El bot ya los tiene calculados,
# así que los escribe él — antes iba un texto genérico y al auditor le tocaba
# completarlo a mano factura por factura.
PLANTILLA_OBS_EXTEMPORANEA = (
    "LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER (HUS) INFORMA A LA ENTIDAD "
    "RESPONSABLE DEL PAGO (ERP) QUE NO ACEPTA LA GLOSA PRESENTADA, TODA VEZ QUE "
    "LA OBJECIÓN ES EXTEMPORÁNEA. LA NOTIFICACIÓN SE REALIZÓ FUERA DE LOS "
    "TÉRMINOS PERENTORIOS ESTABLECIDOS POR LA LEY. LO ANTERIOR, DE CONFORMIDAD "
    "CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, EL CUAL ESTIPULA QUE LAS "
    "ENTIDADES PAGADORAS DISPONEN DE VEINTE (20) DÍAS HÁBILES TRAS LA RADICACIÓN "
    "DE LA FACTURA PARA REPORTAR Y COMUNICAR TODAS SUS OBJECIONES; (HAN "
    "TRANSCURRIDO {dias} DÍAS HÁBILES, CONTADOS ENTRE LA RADICACIÓN DE LA FACTURA "
    "({radicacion}) VENCIDO ESTE PLAZO LEGAL, PRECLUYE LA OPORTUNIDAD PARA EL "
    "EFECTO. POR LO TANTO, NO ES PROCEDENTE LA FORMULACIÓN DE NUEVAS OBJECIONES, "
    "SALVO QUE DERIVEN ESTRICTAMENTE DE HECHOS NUEVOS DETECTADOS EN LA RESPUESTA "
    "A UNA GLOSA INICIAL DEBIDAMENTE PRESENTADA EN EL TIEMPO REGLAMENTARIO. NOTA: "
    "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, EN CONCORDANCIA "
    "CON EL DECRETO 441 DE 2022, SI LA ENTIDAD RESPONSABLE DEL PAGO (ERP) NO SE "
    "PRONUNCIA O NO RATIFICA SU OBJECIÓN DENTRO DE LOS DIEZ (10) DÍAS HÁBILES "
    "POSTERIORES A LA RECEPCIÓN DE ESTA RESPUESTA, OPERARÁ DE PLENO DERECHO LA "
    "ACEPTACIÓN TÁCITA Y SE DARÁ POR LEVANTADA LA RESPECTIVA GLOSA, QUEDANDO LA "
    "FACTURA EN FIRME PARA SU PAGO INMEDIATO."
)


def obs_extemporanea(dias: int | None = None, radicacion: object = None) -> str:
    """Texto de extemporaneidad con los días hábiles y la fecha de radicación.

    Sin datos deja los huecos como los escribió el área (`xx` y `XXXX-XX-XX`),
    para que se vea de una que faltó completarlos y nadie los dé por buenos.
    """
    if hasattr(radicacion, "strftime"):
        fecha = radicacion.strftime("%Y-%m-%d")
    else:
        fecha = str(radicacion).strip()[:10] if radicacion else "XXXX-XX-XX"
    return PLANTILLA_OBS_EXTEMPORANEA.format(
        dias=dias if dias is not None else "xx",
        radicacion=fecha or "XXXX-XX-XX",
    )


# Compatibilidad: el texto sin los datos de la factura. Preferir la función.
OBS_EXTEMPORANEA = obs_extemporanea()

OBS_POR_TIPO = {
    "TARIFAS": (
        "E.S.E. HUS NO ACEPTA GLOSA POR TARIFAS, LA LIQUIDACIÓN DE LOS SERVICIOS "
        "SE REALIZO TENIENDO EN CUENTA CONTRATO 68001S00060339-24 Y "
        "68001C00060340-24 LOS CUAL SE ENCUENTRA VIGENTE PARA LA PRESTACIÓN DE "
        "LOS SERVICIOS DE SALUD OBJETO DE COBRO. LOS VALORES FUERON FACTURADOS "
        "BAJO LA MODALIDAD DE MANUAL SOAT LIQUIDADO A SALARIO MÍNIMO LEGAL "
        "VIGENTE (SMLV) MENOS EL 15%  Y/O APLICANDO LA TARIFA INSTITUCIONAL "
        "DEBIDAMENTE ADOPTADA MEDIANTE RESOLUCIÓN INTERNA DE LA E.S.E. HUS. "
        "NOTA: DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, EN "
        "CONCORDANCIA CON EL DECRETO 441 DE 2022, SI LA ENTIDAD RESPONSABLE DEL "
        "PAGO (ERP) NO SE PRONUNCIA O NO RATIFICA SU OBJECIÓN DENTRO DE LOS DIEZ "
        "(10) DÍAS HÁBILES POSTERIORES A LA RECEPCIÓN DE ESTA RESPUESTA, OPERARÁ "
        "DE PLENO DERECHO LA ACEPTACIÓN TÁCITA Y SE DARÁ POR LEVANTADA LA "
        "RESPECTIVA GLOSA, QUEDANDO LA FACTURA EN FIRME PARA SU INMEDIATO PAGO"
    ),
    # Texto dictado por el área el 14-09-2026 para las 281 glosas CO4601 de la
    # HUS545379. Reemplaza al provisional, que argumentaba sobre la Resolución
    # 3047 de 2008 derogada. OJO al leerlo junto al de TARIFAS: aquel dice
    # "SMLV menos el 15%" y este dice "SMLV - 20%". Así los entregó el área y
    # así se transcriben — no se empareja uno con el otro por cuenta propia.
    "COBERTURA": (
        "E.S.E. HUS NO ACEPTA GLOSA POR COBERTURA, TODOS LOS SERVICIOS "
        "ASISTENCIALES PRESENTADOS EN EL COBRO SE FACTURARON EN TOTAL "
        "CONFORMIDAD CON EL OBJETO, ALCANCE Y CONDICIONES DEL CONTRATO N° "
        "68001S00060339-24 Y 68001C00060340-24, PLENAMENTE VIGENTE PARA LA "
        "PRESTACIÓN DEL SERVICIO. ASIMISMO, SE APLICÓ LA LIQUIDACIÓN "
        "CORRESPONDIENTE A LA TARIFA SOAT VIGENTE (SMLV - 20%) Y/O LA TARIFA "
        "INSTITUCIONAL DEBIDAMENTE ADOPTADA MEDIANTE RESOLUCIÓN INTERNA DE LA "
        "E.S.E. HUS. NOTA: DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE "
        "2011, EN CONCORDANCIA CON EL DECRETO 441 DE 2022, SI LA ENTIDAD "
        "RESPONSABLE DEL PAGO (ERP) NO SE PRONUNCIA O NO RATIFICA SU OBJECIÓN "
        "DENTRO DE LOS DIEZ (10) DÍAS HÁBILES POSTERIORES A LA RECEPCIÓN DE "
        "ESTA RESPUESTA, OPERARÁ DE PLENO DERECHO LA ACEPTACIÓN TÁCITA Y SE "
        "DARÁ POR LEVANTADA LA RESPECTIVA GLOSA, QUEDANDO LA FACTURA EN FIRME "
        "PARA SU INMEDIATO PAGO"
    ),
    "AUTORIZACION": (
        # El área lo entregó nombrando a NUEVA EPS (venía de ese flujo). Aquí
        # dice COOSALUD, que es la entidad de este bot: mandarle a COOSALUD una
        # respuesta que nombra a otro pagador es regalarle la glosa.
        "E.S.E. HUS NO ACEPTA GLOSA, SE EVIDENCIA QUE EL SOPORTE DE AUTORIZACIÓN "
        "EMITIDO POR COOSALUD CORRESPONDE A LOS SERVICIOS Y CÓDIGOS FACTURADOS. "
        "ASIMISMO, LA INSTITUCIÓN CUMPLIÓ A CABALIDAD CON EL FLUJO DE "
        "INFORMACIÓN NORMATIVO, REALIZANDO LAS NOTIFICACIONES DE LOS ANEXOS "
        "TÉCNICOS 2 (INFORME DE ATENCIÓN INICIAL DE URGENCIAS) Y 3 (SOLICITUD DE "
        "AUTORIZACIÓN) MEDIANTE LOS ENVÍOS 1, 2, 3 Y 4. DE IGUAL FORMA, SE "
        "TRAMITARON OPORTUNAMENTE LAS PRÓRROGAS Y EL EGRESO DEL USUARIO BAJO LOS "
        "ENVÍOS CORRESPONDIENTES PARA GARANTIZAR EL PRINCIPIO DE ATENCIÓN "
        "INTEGRAL, EN CONCORDANCIA CON EL DECRETO 4747 DE 2007 Y LA RESOLUCIÓN "
        "3047 DE 2008. NOTA: DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE "
        "2011, EN CONCORDANCIA CON EL DECRETO 441 DE 2022, SI LA ENTIDAD "
        "RESPONSABLE DEL PAGO (ERP) NO SE PRONUNCIA O NO RATIFICA SU OBJECIÓN "
        "DENTRO DE LOS DIEZ (10) DÍAS HÁBILES POSTERIORES A LA RECEPCIÓN DE ESTA "
        "RESPUESTA, OPERARÁ DE PLENO DERECHO LA ACEPTACIÓN TÁCITA Y SE DARÁ POR "
        "LEVANTADA LA RESPECTIVA GLOSA, QUEDANDO LA FACTURA EN FIRME PARA SU "
        "INMEDIATO PAGO"
    ),
    "FACTURACION": (
        "E.S.E. HUS NO ACEPTA GLOSA POR FACTURACION, APLICADA A LOS SERVICIOS "
        "MEDICOS PRESTADOS AL PACIENTE DURANTE SU ESTANCIA. TODA LA ATENCION SE "
        "FACTURO EN ESTRICTA CONCORDANCIA CON EL DECRETO 2423 DE 1996 Y LOS "
        "ACUERDOS PACTADOS ENTRE LAS PARTES. ASIMISMO, CADA UNO DE LOS SERVICIOS "
        "COBRADOS SE ENCUENTRA DEBIDAMENTE ORDENADO, SOPORTADO Y JUSTIFICADO EN "
        "LA HISTORIA CLINICA ADJUNTA A LA FACTURA ENVIADA A SU ENTIDAD. NOTA: DE "
        "CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, EN CONCORDANCIA "
        "CON EL DECRETO 441 DE 2022, SI LA ENTIDAD RESPONSABLE DEL PAGO (ERP) NO "
        "SE PRONUNCIA O NO RATIFICA SU OBJECIÓN DENTRO DE LOS DIEZ (10) DÍAS "
        "HÁBILES POSTERIORES A LA RECEPCIÓN DE ESTA RESPUESTA, OPERARÁ DE PLENO "
        "DERECHO LA ACEPTACIÓN TÁCITA Y SE DARÁ POR LEVANTADA LA RESPECTIVA "
        "GLOSA, QUEDANDO LA FACTURA EN FIRME PARA SU INMEDIATO PAGO"
    ),
    "SOPORTES": (
        "ESE HUS NO ACEPTA GLOSA SE ANEXA SOPORTE CORRESPONDIENTE, NOTA: SEGÚN "
        "NORMATIVIDAD VIGENTE DE NO OBTENERSE RATIFICACIÓN DE LA GLOSA EN LOS "
        "TÉRMINOS LEGALES, SE DARÁ POR LEVANTADA LA OBJECIÓN DE ACUERDO ARTÍCULO "
        "57 DE LA LEY 1438 DE 2011"
    ),
}

# Respaldo por si alguna glosa viene sin tipo_glosa: prefijo del código -> tipo.
TIPO_POR_PREFIJO = {
    "TA": "TARIFAS",
    "AU": "AUTORIZACION",
    "FA": "FACTURACION",
    "SO": "SOPORTES",
    "CO": "COBERTURA",
    "CL": "CALIDAD",
    "DE": "DEVOLUCION",
}

COLS_RESPUESTAS_EXTRA = [
    "FECHA RADICACION",
    "FECHA GLOSA",
    "FECHA DE VENCIMIENTO",
    "DEVOLUCIONES",
    "DIA",
    "EXTEMPORANEA",
    "COD RESPUESTA GLOSA",
    "COD",
    "OBSERVACION RTA GLOSA",
]


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(message)s",
        stream=sys.stdout,
    )


# --------------------------------------------------------------------------- utilidades
def norm_texto(s: object) -> str:
    return str(s).strip() if s is not None else ""


def norm_header(s: object) -> str:
    """Normaliza un encabezado para compararlo (mayúsculas, sin espacios dobles)."""
    return re.sub(r"\s+", " ", norm_texto(s)).upper()


def _num_factura(s: object) -> int | None:
    """Extrae el número de la factura: HUS0000512396 / HUS512396 / 512396 -> 512396."""
    txt = norm_texto(s).upper()
    m = RE_NUM_FACTURA.search(txt)
    if m:
        return int(m.group(1))
    if txt.isdigit():
        return int(txt)
    return None


def norm_factura(s: object) -> str:
    """Clave de cruce: HUS0000512396 / HUS512396 / 512396 -> HUS512396."""
    n = _num_factura(s)
    return f"HUS{n}" if n is not None else norm_texto(s).upper()


def factura_dgh(s: object) -> str:
    """Factura en el formato del archivo de objeciones: HUS + 10 dígitos (HUS0000496207)."""
    n = _num_factura(s)
    return f"HUS{n:010d}" if n is not None else norm_texto(s).upper()


def norm_codigo(s: object) -> str:
    """Código/ID para cruce: texto plano en mayúsculas, sin el '.0' que Excel
    agrega cuando la celda viene tipada como número (890466.0 -> 890466)."""
    txt = norm_texto(s).upper()
    if re.fullmatch(r"\d+\.0", txt):
        txt = txt[:-2]
    return txt


def _rareza_codigo(crudo: object) -> str:
    """Lo raro que trae un código de la base DGH, dicho en palabras ('' si nada).

    `norm_texto` le quita los espacios de los bordes, así que el OBJECIONES
    escribe el código limpio. Con un espacio común al final no pasa nada. Con
    el espacio duro (carácter 160) DGH NO reconoce el código limpio: el 09-10-2026
    rechazó el 37915AV de la HUS362378 con «la cuenta por cobrar no tiene
    asociado el servicio» y tumbó el LOTE 01. Por eso `cargar_base_dgh` deja
    esos renglones fuera del cruce (ver `ESPACIO_DURO`).
    """
    if not isinstance(crudo, str):
        return ""
    nombres: list[str] = []
    for c in crudo:
        if c == " ":
            nombre = "espacio"
        elif c == "\xa0":
            nombre = "espacio duro (carácter 160)"
        elif c in "\t\r\n":
            nombre = "tabulador o salto de línea"
        elif ord(c) < 32 or ord(c) > 126:
            nombre = f"carácter raro (número {ord(c)})"
        else:
            continue
        if nombre not in nombres:
            nombres.append(nombre)
    if not nombres:
        return ""
    sitios = []
    if crudo != crudo.lstrip():
        sitios.append("al principio")
    if crudo != crudo.rstrip():
        sitios.append("al final")
    if crudo.strip() != "".join(crudo.split()):
        sitios.append("en medio")
    return f"{repr(crudo)}: {', '.join(nombres)} {' y '.join(sitios)}".strip()


# Lo que DGH contesta cuando el OBJECIONES trae un servicio que la cuenta no
# tiene: «Consecutivo (59), fila (2564), cuenta por cobrar (HUS0000362378),
# servicio (37915AV): la cuenta por cobrar no tiene asociado el servicio.»
RE_NO_ASOCIADO = re.compile(
    r"cuenta por cobrar\s*\(([^)]+)\)\s*,\s*servicio\s*\(([^)]*)\)\s*:\s*"
    r"la cuenta por cobrar no tiene asociado el servicio",
    re.IGNORECASE,
)
# Lo que DGH contesta cuando una factura no deja objetar sus servicios por
# archivo: «Consecutivo (1), fila (2), cuenta por cobrar (HUS0000347999),
# servicio (881302): el servicio existe en la cuenta por cobrar, pero no se
# encontraron servicios seleccionables para la factura.» Les pasó el 22-09 y
# otra vez con las mismas 9 facturas viejas de COOSALUD (ERRORES_3). Ningún
# código lo arregla: esas facturas se digitan a mano en DGH (DGH-14).
# Se busca sobre el texto sin tildes y con los espacios juntados
# (`_texto_mensaje`), y sin pasar a la «cuenta por cobrar (...)» de otro
# mensaje que venga en la misma celda.
RE_NO_SELECCIONABLE = re.compile(
    r"cuenta por cobrar\s*\(([^)]+)\)(?:(?!cuenta por cobrar\s*\().)*?"
    r"no se encontraron servicios seleccionables",
    re.IGNORECASE | re.DOTALL,
)


def _texto_mensaje(celda: str) -> str:
    """El mensaje de DGH sin tildes, sin «_x000d_» y con un solo espacio."""
    txt = celda.replace("_x000d_", " ").replace("_x000D_", " ")
    txt = "".join(c for c in unicodedata.normalize("NFKD", txt) if not unicodedata.combining(c))
    return " ".join(txt.split())


ESPACIO_DURO = "\xa0"
# Por qué un renglón de la base no se usa en el cruce (hoja NO_ACEPTADOS_DGH).
NO_ACEPTADO_RECHAZO = (
    "DGH contestó que la cuenta no tiene ese servicio (archivo de errores del cargue)"
)
NO_ACEPTADO_ESPACIO_DURO = (
    "en la base viene con espacio duro (carácter 160): DGH no lo reconoce escrito "
    "limpio (así cayó el LOTE 01 del 09-10-2026 con el 37915AV)"
)


def leer_rechazados_dgh(
    rutas: list[Path],
    otros: list[str] | None = None,
    a_mano: set[str] | None = None,
) -> set[tuple[str, str]]:
    """(factura, código) que DGH dijo que la cuenta no tiene, leídos de los
    archivos de errores que devuelve el cargue del OBJECIONES.

    Es la respuesta de la propia DGH, así que manda sobre la base: ese código
    no se vuelve a escribir en esa factura. La glosa se completa con otro
    servicio de la misma factura (regla 3) y queda en el REVISAR. Se busca el
    mensaje en cualquier celda de cualquier hoja, venga el archivo en el
    formato que venga. Los demás errores de DGH que traiga el archivo (valor
    mayor al del servicio, factura ya objetada...) se devuelven en `otros`,
    para avisarlos: esos no los arregla esta opción.

    Con `a_mano`, las facturas a las que DGH contestó «no se encontraron
    servicios seleccionables» se agregan ahí y no van a `otros`: esas no se
    vuelven a poner en el archivo, se digitan a mano en DGH (DGH-14).
    """
    hallados: set[tuple[str, str]] = set()
    for ruta in rutas:
        try:
            wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        except Exception as exc:  # .xls, .csv, archivo dañado o abierto
            raise ValueError(
                f"no se pudo leer el archivo de errores de DGH '{Path(ruta).name}': {exc}. "
                "Tiene que ser el Excel (.xlsx) que devuelve DGH al cargar el OBJECIONES."
            ) from exc
        try:
            for ws in wb.worksheets:
                for fila in ws.iter_rows(values_only=True):
                    for celda in fila:
                        if not isinstance(celda, str):
                            continue
                        reconocido = False
                        if a_mano is not None and "seleccionables" in celda.lower():
                            facts = {
                                norm_factura(m.group(1))
                                for m in RE_NO_SELECCIONABLE.finditer(_texto_mensaje(celda))
                            }
                            facts.discard("")
                            if facts:
                                a_mano |= facts
                                reconocido = True
                        if "asociado" not in celda.lower():
                            if (
                                not reconocido
                                and otros is not None
                                and "consecutivo (" in celda.lower()
                            ):
                                otros.append(celda.strip())
                            continue
                        for m in RE_NO_ASOCIADO.finditer(celda):
                            fact = norm_factura(m.group(1))
                            cod = norm_codigo(m.group(2))
                            if fact and cod:
                                hallados.add((fact, cod))
        finally:
            wb.close()
    return hallados


def norm_desc(s: object) -> str:
    """Descripción de servicio para cruce de respaldo: mayúsculas, sin acentos,
    sin espacios/puntuación duplicados (para comparar portal vs DGH)."""
    txt = norm_texto(s)
    txt = "".join(c for c in unicodedata.normalize("NFKD", txt) if not unicodedata.combining(c))
    txt = re.sub(r"[^A-Z0-9]+", " ", txt.upper())
    return txt.strip()


# Los medicamentos/insumos llevan un sufijo de presentación tras el último "-"
# (19993036-01). El portal y DGH usan el mismo código base pero distinto sufijo:
#   portal 19931216-05  ->  DGH 19931216-5   (mismo, con ceros de más)
#   portal 20055559-1   ->  DGH 20055559-14  (misma base, otra presentación)
def _cod_sufijo_norm(cod: str) -> str:
    """Quita los ceros a la izquierda del sufijo: 19993036-01 -> 19993036-1."""
    return re.sub(r"-0*(\d+)$", r"-\1", cod)


def _cod_base(cod: str) -> str:
    """Base del código, sin el sufijo de presentación: 20055559-14 -> 20055559."""
    return re.sub(r"-\d+$", "", cod)


def _cod_sufijo_num(cod: str) -> int:
    """Número del sufijo de presentación (para elegir el más cercano)."""
    m = re.search(r"-(\d+)$", cod)
    return int(m.group(1)) if m else -1


def _cruzar_por_nombre_med(cruces: dict, fact: str, descripcion: object) -> str | None:
    """Cruce por NOMBRE del medicamento cuando es inequívoco dentro de la factura.

    Evita que dos medicamentos distintos que comparten base + cero a la izquierda
    (portal 20048691-1 KETAMINA vs 20048691-01 SALBUTAMOL) se lleven el mismo
    código DGH: DGH tiene cada uno con su propio código (KETAMINA 20048691-1,
    SALBUTAMOL 20083667-1), y el nombre los separa. Solo cruza si UN único código
    DGH de la factura coincide por nombre (prefijo en cualquier dirección).
    """
    port = norm_desc(descripcion)
    if len(port) < 4:  # nombres muy cortos son ambiguos, se dejan al código
        return None
    candidatos = set()
    for nombre, cod in cruces.get("nom_med", {}).get(fact, ()):  # (nombre_dgh, código)
        if nombre == port or nombre.startswith(port + " ") or port.startswith(nombre + " "):
            candidatos.add(cod)
    return next(iter(candidatos)) if len(candidatos) == 1 else None


def cruzar_codigo(
    cruces: dict, fact: str, codigo_portal: object, descripcion: object = ""
) -> str | None:
    """Busca el código DGH del servicio, por factura, en varios niveles:
    1) código propio del servicio en DGH (SLNSERPRO_SERVICIO) idéntico
    2) código idéntico en cualquier columna
    3) nombre de medicamento inequívoco (separa KETAMINA de SALBUTAMOL cuando el
       código base coincide por un cero a la izquierda)
    4) sufijo sin ceros / misma base (presentación distinta): elige el sufijo
       más cercano. El guardián de valor (en generar_objeciones) impide objetar
       más de lo que DGH tiene, así que un cruce de más nunca genera error.
    Devuelve None si ninguno cruza (el respaldo por descripción va aparte).
    """
    cod = norm_codigo(codigo_portal)
    if not cod:
        return None
    r = cruces["srv_exact"].get((fact, cod)) or cruces["exact"].get((fact, cod))
    if r:
        return r
    r = _cruzar_por_nombre_med(cruces, fact, descripcion)
    if r:
        return r
    candidatos = cruces["sufijo"].get((fact, _cod_sufijo_norm(cod)), set())
    candidatos = candidatos | cruces["base"].get((fact, _cod_base(cod)), set())
    if candidatos:
        objetivo = _cod_sufijo_num(cod)
        return min(candidatos, key=lambda c: (abs(_cod_sufijo_num(c) - objetivo), len(c), c))
    return None


# Mínimo de caracteres para fiarse del principio de una descripción. Con menos
# ("SOL", "GEL") el parecido no dice nada. Con 6 alcanza para OXIGENO.
MIN_DESC_PRINCIPIO = 6


def cruzar_por_principio_desc(cruces: dict, fact: str, descripcion: object) -> str | None:
    """Último respaldo: la descripción del portal es el PRINCIPIO de la de DGH.

    COOSALUD glosa "OXIGENO" y DGH lo tiene como "OXIGENO MEDICINAL": el código
    no se parece en nada (1O1044511000101 contra V03AN01) y la descripción no
    es idéntica, así que ningún respaldo anterior lo agarra. DGH rechaza esas
    filas con "la cuenta por cobrar no tiene asociado el servicio" y, como el
    cargue es todo o nada, tumba el archivo entero.

    Solo cruza si dentro de ESA factura hay UN único servicio cuya descripción
    empiece igual. Si hay varios —"OXIGENO" también empieza la de "OXIGENO
    MEDICINAL" pero no la de "CANULA NASAL PARA OXIGENO"— no cruza por aquí:
    se completa con un renglón de la factura y queda en la hoja COMPLETADOS
    del REVISAR para confirmarlo (regla 3), o va a NO_INCLUIDOS si no hay de
    dónde. Mejor eso que darle por seguro a DGH un servicio que no es.
    """
    d = norm_desc(descripcion)
    if len(d) < MIN_DESC_PRINCIPIO:
        return None
    candidatos = {
        cod
        for desc_dgh, cod in cruces.get("desc_lista", {}).get(fact, ())
        if len(desc_dgh) >= MIN_DESC_PRINCIPIO
        and (desc_dgh.startswith(d) or d.startswith(desc_dgh))
    }
    return next(iter(candidatos)) if len(candidatos) == 1 else None


def a_numero(v: object) -> float | None:
    """Valor monetario → número, con el lector único de `tools/_dinero.py`.

    Era la cuarta copia de la misma regla en `tools/` (savia, emssanar, vco y
    esta). Tres estaban bien y la de SAVIA multiplicaba por cien los valores
    con centavos. Ahora todas cuelgan del mismo lector, que a su vez apunta al
    parser del núcleo.

    Se conserva el `None` para "no era un número": el consolidado lo usa para
    dejar la celda en blanco en vez de escribir un cero que no estaba.
    """
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = norm_texto(v)
    if not s or not any(c.isdigit() for c in s):
        return None
    return a_numero_compartido(s)


def fmt_valor(v: object) -> str:
    """Valor para concatenar en OBSERVACION FINAL: entero sin decimales
    (26140) o con hasta 2 decimales (26140.5), nunca notación científica."""
    n = a_numero(v)
    if n is None:
        return norm_texto(v)
    if n == int(n):
        return str(int(n))
    return f"{n:.2f}".rstrip("0").rstrip(".")


def valor_o_numero(v: object) -> object:
    """Para celdas de valores: número real si se puede, si no el texto original."""
    n = a_numero(v)
    if n is None:
        return norm_texto(v)
    return int(n) if n == int(n) else n


def leer_xlsx(path: Path) -> tuple[list[str], list[list]]:
    """Lee la primera hoja: (encabezados, filas). Filas vacías se descartan.

    - reset_dimensions(): algunos xlsx de portales declaran un rango menor al
      real y openpyxl en read_only los leería vacíos/truncados.
    - Un archivo corrupto o bloqueado aborta con el nombre del archivo.
    """
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(
            f"No se pudo leer '{path.name}': {exc}. "
            "¿Archivo corrupto, incompleto o abierto en Excel?"
        ) from exc
    try:
        ws = wb.active
        ws.reset_dimensions()
        it = ws.iter_rows(values_only=True)
        headers = [norm_texto(h) for h in next(it, [])]
        filas = []
        for row in it:
            if row is None or all(c is None or norm_texto(c) == "" for c in row):
                continue
            filas.append(list(row))
        return headers, filas
    finally:
        wb.close()


def buscar_archivos(carpeta: Path, subcarpeta: str, patron: str) -> list[Path]:
    """Busca recursivo (cubre LOTE 01, LOTE 02... o estructura plana).

    Ignora los archivos de bloqueo de Excel (~$...) y ocultos.
    """
    base = carpeta / subcarpeta
    if not base.is_dir():
        return []
    return sorted(
        (p for p in base.rglob(patron) if not p.name.startswith(("~$", "."))),
        key=lambda p: p.name.upper(),
    )


def descubrir_lotes(carpeta: Path) -> dict[str, dict[str, list[Path]]]:
    """Agrupa los archivos por LOTE (la subcarpeta donde viven) en cada categoría.

    DGH solo acepta cargues de máximo 300 facturas, así que cada LOTE produce su
    propio juego de consolidados + OBJECIONES. El organizador deja los lotes
    ALINEADOS: el LOTE 01 de GLOSAS/DETALLES/FACTURAS cubre las mismas facturas.

    Devuelve {lote: {"GLOSAS": [...], "DETALLES": [...], "FACTURAS": [...]}},
    ordenado por nombre de lote. Estructura plana (archivos sueltos, sin
    subcarpetas) -> un único lote "" y la salida queda como siempre.
    """
    lotes: dict[str, dict[str, list[Path]]] = {}
    for cat in (CARPETA_GLOSAS, CARPETA_DETALLES, CARPETA_FACTURAS):
        raiz = carpeta / cat
        for p in buscar_archivos(carpeta, cat, "*.xlsx"):
            lote = "" if p.parent == raiz else p.parent.name
            lotes.setdefault(lote, {}).setdefault(cat, []).append(p)
    return dict(sorted(lotes.items()))


def indice_columnas(headers: list[str], requeridas: list[str], contexto: str) -> dict[str, int]:
    """Mapa nombre_columna -> posición. Falla claro si falta una requerida."""
    mapa = {norm_header(h): i for i, h in enumerate(headers)}
    idx = {}
    for col in requeridas:
        pos = mapa.get(norm_header(col))
        if pos is None:
            raise ValueError(
                f"{contexto}: no se encontró la columna '{col}'. Encabezados: {headers}"
            )
        idx[col] = pos
    return idx


def alinear_filas(
    headers: list[str], filas: list[list], headers_base: list[str], contexto: str
) -> list[list]:
    """Deja las filas en el orden de columnas de headers_base.

    Si los encabezados coinciden solo rellena filas cortas; si vienen en otro
    orden (o con columnas extra/faltantes) las reordena POR NOMBRE y avisa,
    para que el consolidado nunca quede desalineado en silencio.
    """
    norm_b = [norm_header(h) for h in headers_base]
    norm_f = [norm_header(h) for h in headers]
    if norm_f == norm_b:
        n = len(headers_base)
        return [f + [None] * (n - len(f)) if len(f) < n else f for f in filas]

    logger.warning(
        "  %s: encabezados distintos al primer archivo; se reordenan por nombre.", contexto
    )
    extras = [h for h in norm_f if h not in set(norm_b)]
    if extras:
        logger.warning("    columnas extra ignoradas: %s", ", ".join(extras[:6]))
    pos = {h: i for i, h in enumerate(norm_f)}
    return [[f[pos[h]] if h in pos and pos[h] < len(f) else None for h in norm_b] for f in filas]


def escribir_hoja(
    ws, headers: list[str], filas: list[list], formatos: list[str] | None = None
) -> None:
    ws.append(headers)
    for f in filas:
        ws.append(f)
    if formatos:
        for col_i, fmt in enumerate(formatos, start=1):
            if fmt in ("General", None):
                continue
            for row_i in range(2, len(filas) + 2):
                ws.cell(row=row_i, column=col_i).number_format = fmt
    for i, h in enumerate(headers, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(40, len(str(h)) + 4))


# ------------------------------------------------------------- días hábiles CO
def _pascua(anio: int) -> "datetime.date":
    """Domingo de Pascua (algoritmo gregoriano anónimo)."""
    from datetime import date as _date

    a = anio % 19
    b, c = divmod(anio, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 19 * l) // 433
    mes = (h + l - 7 * m + 90) // 25
    dia = (h + l - 7 * m + 33 * mes + 19) % 32
    return _date(anio, mes, dia)


def festivos_colombia(anio: int) -> set:
    """Festivos de Colombia (Ley 51 de 1983 'Emiliani'). Verificado contra los
    consolidados reales del área (mayo 18, junio 8/15/29 y julio 20 de 2026)."""
    from datetime import date as _date
    from datetime import timedelta

    def lunes_siguiente(d):
        return d if d.weekday() == 0 else d + timedelta(days=7 - d.weekday())

    p = _pascua(anio)
    fijos = {
        _date(anio, 1, 1),  # Año Nuevo
        _date(anio, 5, 1),  # Día del Trabajo
        _date(anio, 7, 20),  # Independencia
        _date(anio, 8, 7),  # Boyacá
        _date(anio, 12, 8),  # Inmaculada
        _date(anio, 12, 25),  # Navidad
        p - timedelta(days=3),  # Jueves Santo
        p - timedelta(days=2),  # Viernes Santo
    }
    emiliani = {
        _date(anio, 1, 6),  # Reyes
        _date(anio, 3, 19),  # San José
        _date(anio, 6, 29),  # San Pedro y San Pablo
        _date(anio, 8, 15),  # Asunción
        _date(anio, 10, 12),  # Raza
        _date(anio, 11, 1),  # Todos los Santos
        _date(anio, 11, 11),  # Independencia de Cartagena
        p + timedelta(days=39),  # Ascensión
        p + timedelta(days=60),  # Corpus Christi
        p + timedelta(days=68),  # Sagrado Corazón
    }
    return fijos | {lunes_siguiente(d) for d in emiliani}


def _es_habil(d, festivos: set) -> bool:
    return d.weekday() < 5 and d not in festivos


def dias_habiles_entre(desde, hasta) -> int:
    """Días hábiles en (desde, hasta]: sin contar el día de inicio, contando el
    final. Con este conteo los consolidados reales del área cuadran exacto."""
    from datetime import timedelta

    if desde is None or hasta is None or hasta <= desde:
        return 0
    festivos = set()
    for anio in range(desde.year, hasta.year + 1):
        festivos |= festivos_colombia(anio)
    n, d = 0, desde
    while d < hasta:
        d += timedelta(days=1)
        if _es_habil(d, festivos):
            n += 1
    return n


def sumar_dias_habiles(desde, n: int):
    """Fecha del n-ésimo día hábil después de `desde`."""
    from datetime import timedelta

    festivos = festivos_colombia(desde.year) | festivos_colombia(desde.year + 1)
    d = desde
    while n > 0:
        d += timedelta(days=1)
        if _es_habil(d, festivos):
            n -= 1
    return d


def a_fecha(v):
    """Fecha desde celda Excel: datetime/date, número de serie de Excel, o texto
    que empiece por la fecha (dd/mm/aaaa · aaaa-mm-dd · aaaa/mm/dd, con o sin hora)."""
    from datetime import date as _date
    from datetime import datetime as _dt

    if isinstance(v, _dt):
        return v.date()
    if isinstance(v, _date):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 36526 <= v <= 55153:
        # Número de serie de Excel (días desde el 30-12-1899) entre el 01-01-2000
        # y el 31-12-2050: 46285 = 20-09-2026. Fuera de ahí no es una fecha.
        from datetime import timedelta

        return _date(1899, 12, 30) + timedelta(days=int(v))
    s = norm_texto(v)[:19]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return _dt.strptime(s, fmt).date()
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, abajo se busca la fecha al comienzo del texto
    # La fecha al comienzo del texto, con o sin hora en cualquier forma:
    # "2026-09-20T12:07:14", "2026/09/20", "20/09/2026 12:07 p. m.".
    m = re.match(r"\s*(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", s)
    if m:
        anio, mes, dia = (int(x) for x in m.groups())
    else:
        m = re.match(r"\s*(\d{1,2})[-/](\d{1,2})[-/](\d{4})(?!\d)", s)
        if not m:
            return None
        dia, mes, anio = (int(x) for x in m.groups())
    try:
        return _date(anio, mes, dia)
    except ValueError:
        return None


#: En cuántos renglones se busca el encabezado de la hoja de Cartera.
_FILAS_PARA_ENCABEZADO = 20


def _hdr_plano(valor: object) -> str:
    """'FECHA RADICACION' / 'DIAS \\nRADICACION VS RECEPCION' -> solo letras."""
    return re.sub(r"[^A-Z]", "", str(valor or "").upper())


def filas_de_la_hoja_control(ruta: Path) -> list[tuple[str, object, int | None, object]]:
    """Todos los renglones de la hoja de control de Cartera: (factura_norm, FECHA
    RADICACION, DIAS RADICACION VS RECEPCION, FECHA RECEPCION), en su orden.

    Una factura puede salir más de una vez (otra recepción de la misma factura):
    aquí van todas. `leer_hoja_control` toma la primera; el motor (03-12-2026)
    escoge la que corresponde a las glosas del paquete por su FECHA RECEPCION.
    Los días se toman tal cual los trae la hoja; si no trae esa columna, se
    cuentan hasta su FECHA RECEPCION; sin ninguna de las dos, van vacíos.
    """
    out: list[tuple[str, object, int | None, object]] = []
    try:
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception:
        return out
    try:
        # La hoja INICIAL primero (03-12-2026): el libro que se sube a «Subir
        # Excel» trae también RATIFICADA, DEVOLUCIONES, I, R y D, y la primera
        # que tuviera FACTURA y FECHA RADICACION no tiene por qué ser la buena.
        hojas = sorted(wb.worksheets, key=lambda w: _hdr_plano(w.title) != "INICIAL")
        for ws in hojas:
            filas = ws.iter_rows(values_only=True)
            # El encabezado, en los primeros renglones: el libro real de Cartera
            # trae un título encima del de INICIAL (como lo lee «Importar
            # recepción», `app/services/entrada_unica.py`). Antes solo se miraba
            # el primero y ese libro no se leía.
            i_f = i_r = i_d = i_rec = None
            for _n, hdr in zip(range(_FILAS_PARA_ENCABEZADO), filas):
                hs = [_hdr_plano(c) for c in (hdr or ())]
                i_f = next((i for i, h in enumerate(hs) if h in ("NUMEROFACTURA", "FACTURA")), None)
                i_r = next((i for i, h in enumerate(hs) if h == "FECHARADICACION"), None)
                if i_f is not None and i_r is not None:
                    i_d = next(
                        (i for i, h in enumerate(hs) if h == "DIASRADICACIONVSRECEPCION"), None
                    )
                    i_rec = next((i for i, h in enumerate(hs) if h == "FECHARECEPCION"), None)
                    break
            if i_f is None or i_r is None:
                continue
            for r in filas:
                if not r or i_f >= len(r) or i_r >= len(r):
                    continue
                f = norm_factura(r[i_f])
                rad = a_fecha(r[i_r])
                if not f or rad is None:
                    continue
                recepcion = a_fecha(r[i_rec]) if i_rec is not None and i_rec < len(r) else None
                dias = None
                if i_d is not None and i_d < len(r) and isinstance(r[i_d], (int, float)):
                    dias = int(r[i_d])
                elif recepcion is not None:
                    dias = dias_habiles_entre(rad, recepcion)
                out.append((f, rad, dias, recepcion))
            if out:
                break
    finally:
        wb.close()
    return out


def leer_hoja_control(ruta: Path) -> dict[str, tuple[object, int | None]]:
    """factura_norm -> (FECHA RADICACION, DIAS RADICACION VS RECEPCION) de la hoja
    de control de Cartera (GLOSAS_Y_DEVOLUCIONES_<fecha>.xlsx, hoja INICIAL).

    Es la cuenta del área para la extemporaneidad (CO-04, Yesid, 13-10-2026): la
    radicación del HOSPITAL —no la del portal VCO, que en las facturas viejas o
    devueltas es la del cargue en VCO— contra la fecha en que se RECIBIÓ la
    glosa. Los días se toman tal cual los trae la hoja; si no trae esa columna,
    se cuentan hasta su FECHA RECEPCION. Sin ninguna de las dos, la factura
    queda con su radicación y sin días (se cuenta con la fecha de cada glosa).
    Si la factura sale dos veces, vale el primer renglón.
    """
    out: dict[str, tuple[object, int | None]] = {}
    for f, rad, dias, _recepcion in filas_de_la_hoja_control(ruta):
        out.setdefault(f, (rad, dias))
    return out


def recepciones_de_la_hoja(ruta: Path) -> dict[str, object]:
    """factura_norm -> FECHA RECEPCION de la hoja de Cartera, del primer renglón que la
    trae (el mismo que toma `leer_hoja_control`). Sirve para saber la recepción del
    paquete (P-172)."""
    out: dict[str, object] = {}
    for f, _rad, _dias, recepcion in filas_de_la_hoja_control(ruta):
        if recepcion is not None:
            out.setdefault(f, recepcion)
    return out


def recepcion_del_paquete(recepciones: Iterable[object]) -> date | None:
    """La recepción del paquete: la FECHA RECEPCION que más se repite en la hoja de
    Cartera entre las facturas del paquete (P-172). Si dos empatan, la más nueva.

    Yesid, 09-12-2026 (G-73, P-172): para la factura que no tiene la cuenta de la hoja
    de Cartera, «siempre hasta la recepción del paquete», para los paquetes que
    siguen. El paquete llega junto y Cartera le anota una sola FECHA RECEPCION (el
    09-10 y el 09-11 de 2026): por eso se toma la de las demás facturas del paquete.
    Es una deducción, y el que llama dice de dónde salió la fecha; en el PC se puede
    dar a mano con --recepcion-paquete.
    """
    cuenta = Counter(r.date() if isinstance(r, datetime) else r for r in recepciones if r)
    if not cuenta:
        return None
    return max(cuenta.items(), key=lambda kv: (kv[1], kv[0]))[0]


def lineas_de_la_recepcion_del_paquete(
    res_rta: dict, como_darla: str = "désela con --recepcion-paquete DD/MM/AAAA"
) -> list[str]:
    """Lo que se le dice al auditor de P-172, con la fecha y de dónde salió.

    `como_darla` dice cómo se da la fecha a mano: en el PC, la opción del bot; en el
    motor, la hoja de Cartera que se sube con el paquete."""
    sin_cuenta = res_rta.get("facturas_sin_la_cuenta_de_cartera") or []
    if not sin_cuenta:
        return []
    fecha = res_rta.get("recepcion_paquete")
    hasta = res_rta.get("facturas_hasta_el_paquete") or []
    if fecha is None:
        return [
            f"{len(sin_cuenta)} factura(s) sin la cuenta de la hoja de Cartera se contaron "
            "hasta la fecha de cada glosa: no se supo la recepción del paquete. Desde el "
            f"09-12-2026 (P-172) se cuentan hasta esa recepción: {como_darla}."
        ]
    de_donde = (
        "la que se dio"
        if res_rta.get("recepcion_paquete_dada")
        else "la FECHA RECEPCION que más se repite en la hoja de Cartera para las demás "
        f"facturas del paquete; si no es esa, {como_darla}"
    )
    return [
        f"{len(hasta)} factura(s) sin la cuenta de la hoja de Cartera se contaron hasta la "
        f"recepción del paquete, el {fecha.strftime('%d/%m/%Y')} ({de_donde}) (P-172)."
    ]


def resumen_hoja_control(nombre: str, control: dict[str, tuple[object, int | None]]) -> list[str]:
    """Lo que se le dice al auditor de la hoja de Cartera (CO-04), igual en los
    dos bots. Las facturas sin días ni FECHA RECEPCION van aparte: contarlas en
    «N pasan de 20 días» decía «0» de las 11 del LOTE 03 de COOSALUD, que salían
    RE9502 contadas hasta cada glosa (19-10-2026)."""
    n_sin = sum(1 for _, d in control.values() if d is None)
    n_ext = sum(1 for _, d in control.values() if d is not None and d > DIAS_HABILES_EPS)
    linea = f"Hoja de Cartera {nombre}: {len(control)} facturas"
    if n_sin < len(control):
        de_cuantas = f" de las {len(control) - n_sin} con días" if n_sin else ""
        linea += (
            f"; {n_ext}{de_cuantas} pasan de {DIAS_HABILES_EPS} días hábiles de la radicación "
            "a la recepción (esa cuenta manda en la extemporaneidad)"
        )
    lineas = [linea + "."]
    if n_sin:
        lineas.append(
            f"{n_sin} sin días ni FECHA RECEPCION en esa hoja: se cuenta desde esa radicación "
            "hasta la fecha de cada glosa del portal."
        )
    return lineas


def generar_respuestas_glosas(
    h_glosas: list[str],
    f_glosas: list[list],
    h_fact: list[str],
    f_fact: list[list],
    fecha_masivo,
    control: dict[str, tuple[object, int | None]] | None = None,
    recepciones: dict[str, object] | None = None,
    recepcion_paquete: date | None = None,
) -> tuple[list[str], list[list], dict]:
    """Arma el consolidado de RESPUESTAS a las glosas (respuestas predeterminadas).

    P-172 (Yesid, 09-12-2026, G-73): la factura que no tiene la cuenta de la hoja de
    Cartera (no está en ella, o está sin días ni FECHA RECEPCION, como la de la BD de
    radicación) se cuenta desde su radicación hasta la RECEPCIÓN DEL PAQUETE, no hasta
    la fecha de cada glosa: «siempre hasta la recepción del paquete». Es
    `recepcion_paquete`; sin ella, la que más se repite en `recepciones` (la FECHA
    RECEPCION de la hoja) entre las facturas del paquete. Sin ninguna de las dos se
    cuenta como antes, hasta cada glosa, y el resumen lo dice.

    `control` = `leer_hoja_control(...)`: si la factura está en la hoja de
    Cartera con sus días, MANDA esa cuenta (CO-04, 13-10-2026): su radicación y
    sus días de radicación a recepción, para TODAS sus glosas. Lo de abajo es lo
    que se hace con las facturas que no están en la hoja.

    Por cada glosa: si la EPS la formuló pasados los 20 días hábiles desde la
    radicación de la factura (art. 57, Ley 1438/2011) va con RE9502 y el texto
    de extemporaneidad; si fue a tiempo, va con RE9901 y el texto del área
    según el tipo de glosa (TARIFAS, AUTORIZACION, FACTURACION, SOPORTES).

    Sin la hoja de Cartera, los días se cuentan desde la radicación del portal
    hasta la fecha de la glosa que trae cada renglón (columna fecha_glosa), y
    `fecha_masivo` (el --fecha) solo se usa para la glosa que no trae esa
    fecha. OJO, lección del paquete del 09-10-2026: así salía todo a tiempo,
    porque en las facturas viejas o devueltas la radicación de VCO es la del
    cargue en el portal; con la hoja de Cartera (radicación del hospital a la
    recepción) las 379 facturas pasaban de 20 días y eran RE9502. Por eso la
    hoja manda (`control`).
    """
    mapa_g = {norm_header(h): i for i, h in enumerate(h_glosas)}
    idx_fact_g = mapa_g.get(norm_header("numero_factura"))
    idx_cod = mapa_g.get(norm_header("codigo_glosa"))
    idx_tipo = mapa_g.get(norm_header("tipo_glosa"))
    idx_fecha_g = mapa_g.get(norm_header("fecha_glosa"))
    idx_id_g = mapa_g.get(norm_header("id_glosa"))
    idx_obs_final = mapa_g.get(norm_header("OBSERVACION FINAL"))

    # radicación por factura (viene en la cabecera HUS*.xlsx del portal)
    mapa_f = {norm_header(h): i for i, h in enumerate(h_fact)}
    idx_fact_f = mapa_f.get(norm_header("numero_factura"))
    idx_rad = mapa_f.get(norm_header("fecha_radicacion"))
    radicacion: dict[str, object] = {}
    if idx_fact_f is not None and idx_rad is not None:
        for r in f_fact:
            f = norm_factura(r[idx_fact_f])
            fec = a_fecha(r[idx_rad])
            if fec and f not in radicacion:
                radicacion[f] = fec

    fecha_glosa_masivo = fecha_masivo.date() if hasattr(fecha_masivo, "date") else fecha_masivo
    vencimientos: dict = {}

    # P-172: la recepción del paquete, dada o sacada de la hoja de Cartera.
    recepcion_dada = recepcion_paquete is not None
    if recepcion_paquete is None and recepciones and idx_fact_g is not None:
        del_paquete = {norm_factura(r[idx_fact_g]) for r in f_glosas}
        recepcion_paquete = recepcion_del_paquete(recepciones.get(f) for f in del_paquete)
    if isinstance(recepcion_paquete, datetime):
        recepcion_paquete = recepcion_paquete.date()
    hasta_el_paquete: set[str] = set()
    sin_la_cuenta_de_cartera: set[str] = set()

    def vence(fecha_g):
        if fecha_g not in vencimientos:
            vencimientos[fecha_g] = sumar_dias_habiles(fecha_g, DIAS_HABILES_RESPUESTA)
        return vencimientos[fecha_g]

    # encabezados: los del portal + numero_factura2 tras numero_factura,
    # sin OBSERVACION FINAL (esa es del archivo de OBJECIONES), + las nuevas.
    headers: list[str] = []
    for i, h in enumerate(h_glosas):
        if i == idx_obs_final:
            continue
        headers.append(h)
        if i == idx_fact_g:
            headers.append("numero_factura2")
    headers += COLS_RESPUESTAS_EXTRA

    filas: list[list] = []
    sin_radicacion: set[str] = set()
    filas_sin_rad = 0
    sin_texto: dict[str, int] = {}
    n_ext = 0
    sin_fecha_glosa = 0
    fecha_ilegible: list = []
    pos2 = headers.index("numero_factura2")
    for r in f_glosas:
        fact = r[idx_fact_g] if idx_fact_g is not None else ""
        fkey = norm_factura(fact)
        rad = radicacion.get(fkey)
        ctl = (control or {}).get(fkey)
        if ctl is not None:
            rad = ctl[0]
        fecha_g = a_fecha(r[idx_fecha_g]) if idx_fecha_g is not None else None
        if fecha_g is None and idx_fecha_g is None:
            # El archivo no trae la columna: se cuenta hasta el --fecha y se avisa.
            sin_fecha_glosa += 1
            fecha_g = fecha_glosa_masivo
        vencimiento = vence(fecha_g) if fecha_g is not None else None
        codigo = norm_texto(r[idx_cod]) if idx_cod is not None else ""
        tipo = norm_texto(r[idx_tipo]).upper() if idx_tipo is not None else ""
        if not tipo:
            tipo = TIPO_POR_PREFIJO.get(codigo[:2].upper(), "")

        base = [c for i, c in enumerate(r) if i != idx_obs_final]
        # numero_factura2 en la posición siguiente a numero_factura
        base = base[:pos2] + [factura_dgh(fact)] + base[pos2:]

        if rad is None:
            sin_radicacion.add(fkey)
            filas_sin_rad += 1
            filas.append(base + [None, fecha_g, vencimiento, "NO", None, "", "", "", ""])
            continue
        al_paquete = False
        if ctl is not None and ctl[1] is not None:
            # La cuenta de la hoja de Cartera: radicación del hospital contra la
            # recepción de la glosa, tal cual la trae la hoja.
            dia = ctl[1]
            extemporanea = dia > DIAS_HABILES_EPS
        elif recepcion_paquete is not None:
            # P-172: sin la cuenta de la hoja de Cartera, hasta la recepción del
            # paquete (no hasta la fecha de cada glosa).
            dia = dias_habiles_entre(rad, recepcion_paquete)
            extemporanea = dia > DIAS_HABILES_EPS
            al_paquete = True
            hasta_el_paquete.add(fkey)
        elif fecha_g is None:
            # El portal trae la columna, pero esta celda viene vacía o no se pudo
            # leer. No se supone ninguna fecha: suponer el --fecha puede volver
            # extemporánea (RE9502) una glosa que llegó a tiempo. Sin fecha no se
            # puede afirmar la extemporaneidad, así que se contesta de fondo
            # (RE9901 y el texto de su tipo) y se avisa con la factura y la glosa.
            # Dejarla en blanco no sirve: el bot de VCO ignora la glosa sin
            # respuesta y la factura se perdería de la corrida sin aviso.
            fecha_ilegible.append(
                (fkey, r[idx_id_g] if idx_id_g is not None else None, r[idx_fecha_g])
            )
            dia = None
            extemporanea = False
        else:
            dia = dias_habiles_entre(rad, fecha_g)
            extemporanea = dia > DIAS_HABILES_EPS
        if ctl is None or ctl[1] is None:
            sin_la_cuenta_de_cartera.add(fkey)
        if extemporanea:
            n_ext += 1
            cod, desc = COD_RTA_EXTEMPORANEA, DESC_RTA_EXTEMPORANEA
            obs = obs_extemporanea(dia, rad)
        else:
            cod, desc = COD_RTA_NORMAL, DESC_RTA_NORMAL
            obs = OBS_POR_TIPO.get(tipo, "")
            if not obs:
                # Tipo sin texto del área (hoy solo CALIDAD): la respuesta es
                # de auditoría médica — se deja TODO vacío (código y observación)
                # para que las doctoras diligencien su propia respuesta.
                # COBERTURA ya no cae aquí: tiene su texto y la responde cartera.
                cod, desc = "", ""
                sin_texto[tipo or codigo[:2].upper()] = sin_texto.get(tipo or "?", 0) + 1
        devol = "SI" if codigo[:2].upper() == "DE" or tipo == "DEVOLUCION" else "NO"
        filas.append(
            base
            + [
                rad,
                fecha_g,
                vencimiento,
                devol,
                dia,
                "SI"
                if extemporanea
                else ("NO" if fecha_g is not None or al_paquete else "SIN FECHA"),
                desc,
                cod,
                obs,
            ]
        )

    resumen = {
        "extemporaneas": n_ext,
        "a_tiempo": len(filas) - n_ext - filas_sin_rad,
        "sin_radicacion": sin_radicacion,
        "sin_texto": sin_texto,
        "sin_fecha_glosa": sin_fecha_glosa,
        "fecha_glosa_ilegible": fecha_ilegible,
        # P-172: hasta qué fecha se contaron las facturas sin la cuenta de Cartera.
        "recepcion_paquete": recepcion_paquete,
        "recepcion_paquete_dada": recepcion_dada,
        "facturas_hasta_el_paquete": sorted(hasta_el_paquete),
        "facturas_sin_la_cuenta_de_cartera": sorted(sin_la_cuenta_de_cartera),
    }
    return headers, filas, resumen


# --------------------------------------------------------------------------- pasos
def consolidar_glosas(archivos: list[Path]) -> tuple[list[str], list[list], dict[str, dict]]:
    """Une los GLOSAS *.xlsx, agrega OBSERVACION FINAL y agrupa por id_detalle.

    Deduplica por id_glosa (archivos o filas repetidas se saltan con aviso).

    Devuelve (headers, filas, agrupado) donde agrupado[id_detalle_norm] = {
        'observacion':  texto combinado con saltos de línea,
        'conceptos':    set de prefijos de 2 letras (TA, CL, ...),
        'codigo_mayor': codigo_glosa del servicio; una glosa CL (médica) tiene
                        prioridad; si no hay CL, la de mayor valor,
        'max_valor':    valor de esa glosa,
    }.
    """
    headers_base: list[str] | None = None
    filas: list[list] = []
    agrupado: dict[str, dict] = {}
    vistas: set = set()
    duplicadas = 0

    for arch in archivos:
        headers, rows = leer_xlsx(arch)
        if not rows:
            logger.warning("  (vacío) %s", arch.name)
            continue
        if headers_base is None:
            headers_base = headers
        rows = alinear_filas(headers, rows, headers_base, arch.name)
        idx = indice_columnas(headers_base, COL_GLOSAS_REQ, arch.name)
        mapa_h = {norm_header(h): i for i, h in enumerate(headers_base)}
        idx_id_glosa = mapa_h.get("ID_GLOSA")

        for row in rows:
            # Clave de duplicado: id_glosa si existe; si no, la fila completa.
            if idx_id_glosa is not None and norm_texto(row[idx_id_glosa]):
                clave = norm_codigo(row[idx_id_glosa])
            else:
                clave = tuple(norm_texto(c) for c in row)
            if clave in vistas:
                duplicadas += 1
                continue
            vistas.add(clave)

            codigo = norm_texto(row[idx["codigo_glosa"]])
            justif = norm_texto(row[idx["justificacion_glosa"]])
            valor = row[idx["valor_total_glosa"]]
            obs = f"{codigo} {justif}${fmt_valor(valor)}"
            filas.append(list(row) + [obs])

            id_det = norm_codigo(row[idx["id_detalle"]])
            g = agrupado.setdefault(
                id_det,
                {
                    "observacion": [],
                    "conceptos": set(),
                    "codigo_mayor": "",
                    "max_valor": None,
                    "mayor_es_cl": False,
                },
            )
            g["observacion"].append(obs)
            g["conceptos"].add(codigo[:2].upper())
            v = a_numero(valor)
            es_cl = codigo[:2].upper() == "CL"
            if not g["codigo_mayor"]:
                g["codigo_mayor"] = codigo
                g["max_valor"] = v
                g["mayor_es_cl"] = es_cl
            else:
                # Una glosa CL (médica) manda por encima de cualquier otra, sin
                # importar el valor. Dentro del mismo tipo (CL vs CL, u otra vs
                # otra) gana la de mayor valor; los empates conservan la primera.
                mayor_por_valor = v is not None and (g["max_valor"] is None or v > g["max_valor"])
                if (es_cl and not g["mayor_es_cl"]) or (
                    es_cl == g["mayor_es_cl"] and mayor_por_valor
                ):
                    g["codigo_mayor"] = codigo
                    g["max_valor"] = v
                    g["mayor_es_cl"] = es_cl

    if duplicadas:
        logger.warning("  OJO: %d glosas duplicadas se saltaron (archivos repetidos).", duplicadas)

    for g in agrupado.values():
        g["observacion"] = "\n".join(g["observacion"])

    if headers_base is None:
        raise ValueError("No se encontró ningún archivo GLOSAS con datos.")
    return headers_base + ["OBSERVACION FINAL"], filas, agrupado


def consolidar_detalles(
    archivos: list[Path], agrupado: dict[str, dict]
) -> tuple[list[str], list[list], list[dict]]:
    """Une los DETALLE *.xlsx + OBSERVACION FINAL por id_detalle.

    Deduplica por id_detalle (un servicio repetido duplicaría el valor objetado).
    Devuelve además la lista de servicios glosados (insumo de OBJECIONES).
    """
    headers_base: list[str] | None = None
    filas: list[list] = []
    glosados: list[dict] = []
    vistos: set = set()
    duplicados = 0

    for arch in archivos:
        headers, rows = leer_xlsx(arch)
        if not rows:
            logger.warning("  (vacío) %s", arch.name)
            continue
        if headers_base is None:
            headers_base = headers
        rows = alinear_filas(headers, rows, headers_base, arch.name)
        idx = indice_columnas(headers_base, COL_DETALLE_REQ, arch.name)
        mapa_h = {norm_header(h): i for i, h in enumerate(headers_base)}
        idx_desc = mapa_h.get("DESCRIPCION")
        idx_vt = mapa_h.get(norm_header("valor_total"))
        idx_cm = mapa_h.get(norm_header("valor_cuota_moderadora"))
        idx_vu = mapa_h.get(norm_header("valor_unitario"))

        for row in rows:
            id_det = norm_codigo(row[idx["id_detalle"]])
            if id_det in vistos:
                duplicados += 1
                continue
            vistos.add(id_det)

            g = agrupado.get(id_det)
            obs = g["observacion"] if g else ""
            filas.append(list(row) + [obs])

            if g:
                glosados.append(
                    {
                        "factura": norm_texto(row[idx["numero_factura"]]),
                        "id_detalle": id_det,
                        "codigo_servicio": norm_texto(row[idx["codigo_servicio"]]),
                        "descripcion": norm_texto(row[idx_desc]) if idx_desc is not None else "",
                        "valor_glosado": valor_o_numero(row[idx["valor_glosado"]]),
                        "valor_servicio": row[idx_vt] if idx_vt is not None else None,
                        "copago": row[idx_cm] if idx_cm is not None else None,
                        # Para reconocer el renglón de DGH de una sola unidad
                        # cuando la glosa trae varias (ver _completar_de_la_factura).
                        "valor_unitario": row[idx_vu] if idx_vu is not None else None,
                        "observacion": obs,
                        "conceptos": g["conceptos"],
                        "codigo_mayor": g["codigo_mayor"],
                    }
                )

    if duplicados:
        logger.warning(
            "  OJO: %d líneas de detalle duplicadas se saltaron (archivos repetidos).", duplicados
        )

    if headers_base is None:
        raise ValueError("No se encontró ningún archivo DETALLE con datos.")
    return headers_base + ["OBSERVACION FINAL"], filas, glosados


def consolidar_facturas(archivos: list[Path]) -> tuple[list[str], list[list]]:
    headers_base: list[str] | None = None
    filas: list[list] = []
    vistas: set = set()
    for arch in archivos:
        headers, rows = leer_xlsx(arch)
        if not rows:
            continue
        if headers_base is None:
            headers_base = headers
        rows = alinear_filas(headers, rows, headers_base, arch.name)
        for row in rows:
            clave = tuple(norm_texto(c) for c in row)
            if clave in vistas:
                continue
            vistas.add(clave)
            filas.append(list(row))
    if headers_base is None:
        raise ValueError("No se encontró ningún archivo de FACTURAS con datos.")
    return headers_base, filas


def consolidar_lote(archivos: dict[str, list[Path]]) -> dict:
    """GLOSAS, DETALLES y FACTURAS de un lote, consolidados, con sus avisos.

    Es el paso de `main` que lo usan también el motor (Parte 1 de COOSALUD,
    `app/services/paquete_coosalud.py`, 03-12-2026): una sola forma de leer el
    paquete del portal. Devuelve el diccionario que `main` guarda por lote.
    """
    logger.info("[1/4] Consolidando GLOSAS...")
    h_glosas, f_glosas, agrupado = consolidar_glosas(archivos[CARPETA_GLOSAS])
    logger.info("  %d glosas · %d id_detalle distintos", len(f_glosas), len(agrupado))

    logger.info("[2/4] Consolidando DETALLES (+ OBSERVACION FINAL)...")
    h_det, f_det, glosados = consolidar_detalles(archivos[CARPETA_DETALLES], agrupado)
    logger.info("  %d líneas de detalle · %d servicios glosados", len(f_det), len(glosados))

    logger.info("[3/4] Consolidando FACTURAS...")
    arch_fact = archivos.get(CARPETA_FACTURAS, [])
    h_fact, f_fact = consolidar_facturas(arch_fact) if arch_fact else ([], [])
    logger.info("  %d facturas", len(f_fact))

    # Facturas con COPAGO/cuota moderadora: DGH les descuenta el copago
    # al valor de los servicios, así que la objeción puede salir mayor
    # y el cargue marcaría error de valor. Se avisa desde ya.
    mapa_det = {norm_header(h): i for i, h in enumerate(h_det)}
    idx_cm = mapa_det.get(norm_header("valor_cuota_moderadora"))
    idx_fac_det = mapa_det.get(norm_header("numero_factura"))
    if idx_cm is not None and idx_fac_det is not None:
        copagos: dict[str, float] = {}
        for fila_det in f_det:
            cm = a_numero(fila_det[idx_cm])
            if cm and cm > 0:
                fkey = norm_factura(fila_det[idx_fac_det])
                copagos[fkey] = copagos.get(fkey, 0.0) + cm
        if copagos:
            top = sorted(copagos.items(), key=lambda x: -x[1])
            logger.warning(
                "  OJO: %d factura(s) con COPAGO. Si DGH devuelve errores de "
                "valor en este lote, casi seguro son estas (las de copago "
                "grande suelen tocar A MANO en DGH): %s",
                len(copagos),
                " · ".join(f"{f} (${v:,.0f})" for f, v in top[:5]).replace(",", "."),
            )

    # Glosas cuyo id_detalle no apareció en ningún DETALLE (avisar, no perder).
    ids_detalle = {g["id_detalle"] for g in glosados}
    huerfanas = [k for k in agrupado if k not in ids_detalle]
    if huerfanas:
        logger.warning(
            "OJO: %d id_detalle con glosas NO aparecen en los DETALLE (ej: %s)",
            len(huerfanas),
            ", ".join(huerfanas[:5]),
        )
    return {
        "h_glosas": h_glosas,
        "f_glosas": f_glosas,
        "agrupado": agrupado,
        "h_det": h_det,
        "f_det": f_det,
        "glosados": glosados,
        "h_fact": h_fact,
        "f_fact": f_fact,
    }


def escribir_consolidados(salida_lote: Path, sufijo: str, d: dict) -> None:
    """CONSOLIDADO GLOSAS (con su hoja AGRUPADO), DETALLE y FACTURAS de un lote.

    Los mismos tres archivos de siempre; los escribe `main` y el motor
    (`paquete_coosalud`), para que salgan iguales por los dos caminos."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GLOSAS"
    escribir_hoja(ws, d["h_glosas"], d["f_glosas"])
    ws2 = wb.create_sheet("AGRUPADO")
    escribir_hoja(
        ws2,
        ["id_detalle", "OBSERVACION FINAL"],
        [[k, v["observacion"]] for k, v in d["agrupado"].items()],
    )
    wb.save(salida_lote / f"CONSOLIDADO GLOSAS{sufijo}.xlsx")

    wb = openpyxl.Workbook()
    wb.active.title = "DETALLE"
    escribir_hoja(wb.active, d["h_det"], d["f_det"])
    wb.save(salida_lote / f"CONSOLIDADO DETALLE{sufijo}.xlsx")

    if d["f_fact"]:
        wb = openpyxl.Workbook()
        wb.active.title = "FACTURAS"
        escribir_hoja(wb.active, d["h_fact"], d["f_fact"])
        wb.save(salida_lote / f"CONSOLIDADO FACTURAS{sufijo}.xlsx")


def escribir_respuestas(ruta: Path, h_rta: list[str], f_rta: list[list]) -> None:
    """El consolidado de RESPUESTAS (hoja BASE, la que lee el robot de VCO, más la
    hoja FACTURAS con el número largo de cada factura, sin repetir).

    Lo usan `main` (uno por lote) y el motor, que escribe la planilla única de
    VCO con todos los lotes juntos (CO-06)."""
    formatos_rta: list[str | None] = [None] * len(h_rta)
    for col_fecha in ("FECHA RADICACION", "FECHA GLOSA", "FECHA DE VENCIMIENTO"):
        formatos_rta[h_rta.index(col_fecha)] = "DD/MM/YYYY"
    wb = openpyxl.Workbook()
    wb.active.title = "BASE"
    escribir_hoja(wb.active, h_rta, f_rta, formatos=formatos_rta)
    pos_f2 = h_rta.index("numero_factura2")
    vistas_f2: list[str] = []
    for fila_rta in f_rta:
        f2 = norm_texto(fila_rta[pos_f2])
        if f2 and f2 not in vistas_f2:
            vistas_f2.append(f2)
    ws_fact2 = wb.create_sheet("FACTURAS")
    escribir_hoja(ws_fact2, ["FACTURAS"], [[f2] for f2 in vistas_f2])
    wb.save(ruta)


def _iterar_base(path: Path) -> Iterator[list]:
    """Itera las filas de la base DGH (xlsx/csv/txt) en streaming, sin
    materializarla: la base real pesa 80MB+ y cargarla entera agota la RAM.
    La primera fila que produce es el encabezado."""
    if path.suffix.lower() in {".csv", ".txt"}:
        import csv as _csv

        with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
            muestra = fh.read(4096)
            fh.seek(0)
            try:
                dialecto = _csv.Sniffer().sniff(muestra, delimiters=";,\t|")
            except _csv.Error:
                dialecto = _csv.excel
            for row in _csv.reader(fh, dialecto):
                yield list(row)
    else:
        try:
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        except Exception as exc:
            raise ValueError(f"No se pudo leer la base DGH '{path.name}': {exc}") from exc
        try:
            ws = wb.active
            ws.reset_dimensions()
            for row in ws.iter_rows(values_only=True):
                yield list(row)
        finally:
            wb.close()


def cargar_base_dgh(
    path: Path,
    facturas_trabajadas: set[str],
    rechazados: set[tuple[str, str]] | None = None,
) -> tuple[list[list], dict[tuple[str, str], str]]:
    """Lee la base DGH en streaming, filtra las facturas trabajadas y la "arregla".

    El arreglo (igual al proceso manual): en las filas de medicamentos, que
    vienen con SLNSERPRO_SERVICIO vacío, se rellenan SERVICIO/CUPS y sus
    descripciones con CODIGO_MEDICAMENTO / NOMBRE_MEDICAMENTO.

    Quedan FUERA del cruce (no se objeta sobre ellos; la glosa se completa con
    otro renglón de la factura, regla 3) y se listan en cruces["no_aceptados"]:
      - los (factura, código) que DGH ya contestó que la cuenta no tiene
        (`rechazados`, leídos con `leer_rechazados_dgh`);
      - los códigos que en la base traen espacio duro (carácter 160).

    Devuelve:
      - filas para SERVICIOS FACTURADOS (solo COLS_SERVICIOS, ya arregladas)
      - cruce[(factura_norm, codigo_norm)] = código DGH del servicio (SLNSERPRO)
    """
    logger.info("Leyendo base DGH: %s (puede tardar si pesa mucho)...", path)

    it = _iterar_base(path)
    # «SERVICIOS DGH» y los demás nombres del código de DGH valen como
    # SLNSERPRO_SERVICIO (09-11-2026).
    headers = con_codigo_slnserpro([norm_texto(h) for h in next(it, [])])
    mapa = {norm_header(h): i for i, h in enumerate(headers)}

    def col(nombre: str) -> int | None:
        return mapa.get(norm_header(nombre))

    idx_fact = col("FACTURA")
    if idx_fact is None:
        raise ValueError(f"Base DGH: no se encontró la columna FACTURA. Encabezados: {headers}")
    idx_srv = col("SLNSERPRO_SERVICIO")
    idx_cups = col("SLNSERPRO_CUPS")
    idx_cod_med = col("CODIGO_MEDICAMENTO")
    idx_cod_med_fact = col("COD_MED_FACTURA")
    idx_nom_med = col("NOMBRE_MEDICAMENTO")
    idx_desc_inst = col("DESCRIPCION INSTITUCIONAL")
    idx_desc_cups = col("DESCRIPCION CUPS")
    idx_vr = col("Vr_SERVICIO")
    idx_saldo = col("SALDO_FACT")

    idx_salida = [col(c) for c in COLS_SERVICIOS]
    faltantes = [c for c, pos in zip(COLS_SERVICIOS, idx_salida) if pos is None]
    if len(faltantes) >= 5:
        # A este archivo le faltan casi todas las columnas: NO es la base DGH.
        raise ValueError(
            f"'{path.name}' NO parece la base DGH de SERVICIOS FACTURADOS "
            f"(le faltan {len(faltantes)} columnas, ej: {', '.join(faltantes[:4])}...). "
            "El archivo correcto se llama 'SERVICIOS FACTURADOS COOSALUD DGH.xlsx' "
            "y trae SLNSERPRO_SERVICIO, SLNSERPRO_CUPS, CODIGO_MEDICAMENTO, etc."
        )
    for c in faltantes:
        logger.warning("Base DGH: falta la columna '%s' (saldrá vacía).", c)

    def celda(row: list, i: int | None) -> str:
        return norm_texto(row[i]) if i is not None and i < len(row) else ""

    filas_filtradas: list[list] = []
    # Índices de cruce (todos por factura):
    #   srv_exact = código == SLNSERPRO_SERVICIO propio (máxima prioridad)
    #   exact     = código idéntico en cualquier columna
    #   sufijo    = código con el sufijo sin ceros (conjunto de códigos DGH)
    #   base      = misma base, presentación distinta (conjunto de códigos DGH)
    #   desc      = por descripción, solo si es inequívoca
    #   valor     = suma de Vr_SERVICIO por código   ·   saldo = SALDO_FACT por factura
    #   renglones = Vr_SERVICIO de CADA renglón del código (DGH suele traer un
    #               medicamento en N renglones, uno por unidad: la glosa de una
    #               unidad nunca es igual a la suma, sí a un renglón)
    #   codigos_fila = todos los códigos de las filas de ese código DGH
    #               (SERVICIO, CUPS, medicamento): sus "hermanos" comparten CUPS
    #   raros     = códigos que en la base traen espacios o caracteres raros
    #               (el OBJECIONES los escribe limpios; se avisan en REVISAR)
    #   meds      = (factura, código DGH) que son medicamento o insumo: solo
    #               entre ellos vale «misma base, otra presentación»
    #   no_aceptados = renglones fuera del cruce, con el porqué
    cruce_srv_exact: dict[tuple[str, str], str] = {}
    cruce_exact: dict[tuple[str, str], str] = {}
    cruce_sufijo: dict[tuple[str, str], set] = {}
    cruce_base: dict[tuple[str, str], set] = {}
    desc_a_cod: dict[tuple[str, str], set] = {}
    nom_med_idx: dict[str, set] = {}  # factura -> {(nombre_medicamento_norm, código DGH)}
    valor: dict[tuple[str, str], float] = {}
    renglones: dict[tuple[str, str], list[float]] = {}
    codigos_fila: dict[tuple[str, str], set[str]] = {}
    raros: dict[tuple[str, str], str] = {}
    meds: set[tuple[str, str]] = set()
    no_aceptados: dict[tuple[str, str], str] = {}
    con_espacio_duro: set[tuple[str, str]] = set()
    rechazados = rechazados or set()
    saldo: dict[str, float] = {}
    lineas: dict[str, dict[str, str]] = {}  # factura -> {código DGH: descripción}
    facturas_en_base: set[str] = set()
    total = 0
    for row in it:
        total += 1
        if row is None or all(c is None or norm_texto(c) == "" for c in row):
            continue
        fact = norm_factura(celda(row, idx_fact))
        if fact not in facturas_trabajadas:
            continue
        facturas_en_base.add(fact)

        servicio = norm_codigo(celda(row, idx_srv))
        cod_med = norm_codigo(celda(row, idx_cod_med))
        nom_med = celda(row, idx_nom_med)

        # --- Arreglo: medicamentos rellenan las columnas de servicio ---
        valores = {}
        for c, i in zip(COLS_SERVICIOS, idx_salida):
            v = celda(row, i)
            valores[c] = norm_codigo(v) if c in COLS_SERVICIOS_CODIGO else v
        if not servicio and cod_med:
            valores["SLNSERPRO_SERVICIO"] = cod_med
            valores["DESCRIPCION INSTITUCIONAL"] = nom_med
            valores["SLNSERPRO_CUPS"] = cod_med
            valores["DESCRIPCION CUPS"] = nom_med
        filas_filtradas.append([valores[c] for c in COLS_SERVICIOS])

        # --- Cruce: cualquier código conocido de la fila -> código DGH efectivo ---
        slnserpro = valores["SLNSERPRO_SERVICIO"]
        if slnserpro:
            # La celda tal como viene (antes de quitarle los espacios): de ahí
            # salió el código que se escribe en el OBJECIONES.
            crudo = row[idx_srv] if servicio and idx_srv is not None else None
            if crudo is None and not servicio and idx_cod_med is not None:
                crudo = row[idx_cod_med] if idx_cod_med < len(row) else None
            rareza = _rareza_codigo(crudo)
            if rareza and (fact, slnserpro) not in raros:
                raros[(fact, slnserpro)] = rareza
            # El renglón queda en la base (SERVICIOS FACTURADOS), pero fuera
            # del cruce. Lo que DGH rechazó sale con todos sus renglones; el
            # espacio duro se decide renglón por renglón (si la factura trae
            # el mismo código también limpio, ese sí se usa).
            if (fact, slnserpro) in rechazados:
                no_aceptados.setdefault((fact, slnserpro), NO_ACEPTADO_RECHAZO)
                slnserpro = ""
            elif isinstance(crudo, str) and ESPACIO_DURO in crudo:
                con_espacio_duro.add((fact, slnserpro))
                slnserpro = ""
        if slnserpro:
            if cod_med and (not servicio or servicio == cod_med):
                meds.add((fact, slnserpro))
            cruce_srv_exact.setdefault((fact, slnserpro), slnserpro)
            codigos_de_esta = codigos_fila.setdefault((fact, slnserpro), set())
            for i in (idx_srv, idx_cups, idx_cod_med, idx_cod_med_fact):
                cod = norm_codigo(celda(row, i))
                if cod:
                    codigos_de_esta.add(cod)
                    cruce_exact.setdefault((fact, cod), slnserpro)
                    cruce_sufijo.setdefault((fact, _cod_sufijo_norm(cod)), set()).add(slnserpro)
                    cruce_base.setdefault((fact, _cod_base(cod)), set()).add(slnserpro)
            # descripción del servicio DGH (respaldo de cruce por descripción)
            for i in (idx_desc_inst, idx_desc_cups):
                desc = norm_desc(celda(row, i))
                if desc:
                    desc_a_cod.setdefault((fact, desc), set()).add(slnserpro)
            desc_linea = norm_texto(valores.get("DESCRIPCION INSTITUCIONAL")) or norm_texto(
                valores.get("DESCRIPCION CUPS")
            )
            lineas_fact = lineas.setdefault(fact, {})
            if slnserpro not in lineas_fact or (desc_linea and not lineas_fact[slnserpro]):
                lineas_fact[slnserpro] = desc_linea
            # nombre del medicamento (para separar meds con base+cero a la
            # izquierda). Se indexa por cod_med, que identifica a un medicamento
            # tanto en la base cruda (SLNSERPRO vacío) como en la ya "arreglada".
            if cod_med:
                nom_med_norm = norm_desc(nom_med)
                if nom_med_norm:
                    nom_med_idx.setdefault(fact, set()).add((nom_med_norm, slnserpro))
            # valor del servicio (para no objetar más de lo que DGH tiene)
            v = a_numero(celda(row, idx_vr))
            if v is not None:
                valor[(fact, slnserpro)] = valor.get((fact, slnserpro), 0.0) + v
                renglones.setdefault((fact, slnserpro), []).append(v)
        s = a_numero(celda(row, idx_saldo))
        if s is not None:
            saldo[fact] = s

    for fact_ed, cod_ed in con_espacio_duro:
        if cod_ed not in lineas.get(fact_ed, {}):
            no_aceptados.setdefault((fact_ed, cod_ed), NO_ACEPTADO_ESPACIO_DURO)

    # La descripción solo sirve de cruce si es inequívoca (un único código DGH).
    cruce_desc = {k: next(iter(v)) for k, v in desc_a_cod.items() if len(v) == 1}
    # Índice por factura para el respaldo por PRINCIPIO de la descripción (ver
    # cruzar_por_principio_desc): solo entran las descripciones inequívocas.
    desc_por_fact: dict[str, list[tuple[str, str]]] = {}
    for (f_desc, d_desc), cods in desc_a_cod.items():
        if len(cods) == 1:
            desc_por_fact.setdefault(f_desc, []).append((d_desc, next(iter(cods))))
    cruces = {
        "srv_exact": cruce_srv_exact,
        "exact": cruce_exact,
        "sufijo": cruce_sufijo,
        "base": cruce_base,
        "desc": cruce_desc,
        "desc_lista": desc_por_fact,
        "nom_med": {f: tuple(s) for f, s in nom_med_idx.items()},
        "valor": valor,
        "renglones": renglones,
        "codigos_fila": codigos_fila,
        "raros": raros,
        "meds": meds,
        "no_aceptados": no_aceptados,
        "saldo": saldo,
        "lineas": lineas,
        "facturas": facturas_en_base,
    }
    if no_aceptados:
        logger.warning(
            "  %d servicio(s) de la base quedan FUERA del cruce porque DGH no los "
            "acepta (hoja NO_ACEPTADOS_DGH del REVISAR): %s%s. Sus glosas se "
            "completan con otro renglón de la misma factura (regla 3).",
            len(no_aceptados),
            " · ".join(f"{f} {c}" for f, c in sorted(no_aceptados)[:6]),
            " …" if len(no_aceptados) > 6 else "",
        )

    logger.info(
        "Base DGH: %d filas leídas · %d renglones de %d de las %d facturas trabajadas.",
        total,
        len(filas_filtradas),
        len(facturas_en_base),
        len(facturas_trabajadas),
    )
    faltan = sorted(facturas_trabajadas - facturas_en_base)
    if faltan:
        logger.warning(
            "  OJO: %d factura(s) del cargue NO están en la base DGH: %s%s. "
            "Sus servicios quedan FUERA del OBJECIONES, en la hoja NO_INCLUIDOS del "
            "REVISAR: sin la base no hay de dónde sacar el código (regla 3). Para "
            "subirlas, baje de DGH la base que las traiga y vuelva a correr.",
            len(faltan),
            " · ".join(faltan[:8]),
            " …" if len(faltan) > 8 else "",
        )
    if not filas_filtradas:
        raise ValueError(
            f"la base '{path.name}' no contiene NINGUNA de las "
            f"{len(facturas_trabajadas)} facturas trabajadas. ¿Es la base "
            "correcta y está actualizada con las fechas de estas facturas?"
        )
    return filas_filtradas, cruces


# Motivos de la hoja NO_INCLUIDOS del REVISAR. Los que empiezan por
# MOTIVO_NO_ESTA son servicios que DGH no tiene en la factura; los demás sí
# están, pero DGH no deja objetar más (el resumen de pantalla los cuenta aparte).
MOTIVO_NO_ESTA = "no está en DGH"
MOTIVO_NO_ESTA_SIN_CUPO = (
    "no está en DGH, y a la factura no le queda cupo en ningún renglón para completarlo"
)
MOTIVO_COPAGO = (
    "sin cupo: el COPAGO (cuota moderadora) cubre todo el servicio "
    "— esa parte la paga el paciente, no la EPS"
)
MOTIVO_SALDO_CERO = "sin cupo: la factura tiene SALDO $0 en DGH (¿ya pagada u objetada?)"
MOTIVO_SOLO_NO_ACEPTADOS = (
    "sin código que DGH acepte: la factura sí está en la base DGH, pero DGH no acepta "
    "ninguno de sus servicios (hoja NO_ACEPTADOS_DGH)"
)
MOTIVO_SALDO = "sin cupo: el SALDO de la factura en DGH ya quedó cubierto por otras glosas"
MOTIVO_SERVICIO = (
    "sin cupo en DGH: servicio ya cubierto por otras glosas (y ningún otro renglón "
    "del mismo servicio en la factura la recibe completa)"
)


def es_motivo_no_esta(motivo: object) -> bool:
    """¿El renglón quedó fuera porque DGH no tiene el servicio (y no por cupo)?"""
    return str(motivo or "").startswith(MOTIVO_NO_ESTA)


def _codigo_dgh(cruces: dict, fkey: str, srv: dict) -> str | None:
    """El renglón de DGH que le corresponde al servicio del portal, o None.

    Los cruces de siempre, en orden: el código (`cruzar_codigo`), la
    descripción exacta (rescata códigos totalmente distintos, p. ej. DERECHOS
    DE SALA PARA CURACIONES) y el PRINCIPIO de la descripción si es inequívoco
    dentro de la factura (OXIGENO -> OXIGENO MEDICINAL).
    """
    desc = srv.get("descripcion", "")
    return (
        cruzar_codigo(cruces, fkey, srv["codigo_servicio"], desc)
        or cruces["desc"].get((fkey, norm_desc(desc)))
        or cruzar_por_principio_desc(cruces, fkey, desc)
    )


def _mismo_valor(cruces: dict, fkey: str, cod: str, valobj: float, vunit: float | None) -> str:
    """¿El valor de la glosa delata el renglón? '' si no; si sí, en palabras.

    DGH trae muchas veces un medicamento en N renglones, uno por unidad (la
    HUS425350 tiene el 141001 NEPRO en 8 renglones de $20.600). La glosa de
    una unidad es igual a UN renglón, nunca a la suma del código: compararla
    contra la suma hacía que el completado no reconociera el NEPRO y repartiera
    las glosas entre estancias, laboratorios y terapias (paquete del 09-10).
    """
    filas = (cruces.get("renglones") or {}).get((fkey, cod), ())
    if any(abs(v - valobj) < 1 for v in filas):
        return "mismo valor que un renglón de DGH"
    if vunit is not None and vunit > 0.5 and any(abs(v - vunit) < 1 for v in filas):
        return "mismo valor unitario que un renglón de DGH"
    vlin = cruces["valor"].get((fkey, cod))
    if vlin is not None and abs(vlin - valobj) < 1:
        return "mismo valor"
    return ""


def _valor_renglon(
    cruces: dict, fkey: str, cod: str, valor_entidad: dict[tuple[str, str], float] | None
) -> float | None:
    """Lo que DGH deja objetar en ese código: el valor de la base, pero nunca
    más de lo que la factura le cobró a la EPS por esos servicios.

    La base de DGH trae el valor UNITARIO (Vr_SERVICIO) y DGH valida la
    objeción contra lo que paga la entidad (VR ENT de la factura). Casi siempre
    son iguales, pero no siempre: en la HUS362378 el 030226B vale $4.613.232 en
    la base y a COOSALUD se le cobraron $1.533.442. El catéter se completó ahí
    creyendo que quedaban $3.079.790 libres, y DGH contestó «El VALOR OBJECION
    no puede ser mayor al valor del servicio (1.533.442,00)» (13-10-2026). Lo
    cobrado sale del valor_total del DETALLE del portal (`valor_entidad`).
    """
    v = cruces["valor"].get((fkey, cod))
    e = (valor_entidad or {}).get((fkey, cod))
    if v is None:
        return e
    return v if e is None else min(v, e)


def valor_cobrado_a_la_eps(cruces: dict, servicios: list[dict]) -> dict[tuple[str, str], float]:
    """(factura, código DGH) -> suma del valor_total que el portal trae para los
    servicios que cruzan con ese código. Si a alguno le falta el valor, ese
    código no se topa (mejor no topar que topar con una suma incompleta)."""
    total: dict[tuple[str, str], float] = {}
    incompletos: set[tuple[str, str]] = set()
    for srv in servicios:
        fkey = norm_factura(srv["factura"])
        cod = _codigo_dgh(cruces, fkey, srv)
        if not cod:
            continue
        v = a_numero(srv.get("valor_servicio"))
        if v is None:
            incompletos.add((fkey, cod))
            continue
        total[(fkey, cod)] = total.get((fkey, cod), 0.0) + v
    for k in incompletos:
        total.pop(k, None)
    return total


def servicios_del_portal(headers: list, filas: list[list]) -> list[dict]:
    """Todos los servicios del DETALLE del portal (glosados o no), con lo que
    se le cobró a la EPS: insumo de `valor_cobrado_a_la_eps`."""
    mapa = {norm_header(h): i for i, h in enumerate(headers or [])}
    i_f = mapa.get(norm_header("numero_factura"))
    i_c = mapa.get(norm_header("codigo_servicio"))
    i_d = mapa.get(norm_header("descripcion"))
    i_v = mapa.get(norm_header("valor_total"))
    if i_f is None or i_c is None:
        return []

    def celda(fila: list, i: int | None) -> object:
        return fila[i] if i is not None and i < len(fila) else None

    return [
        {
            "factura": norm_texto(celda(f, i_f)),
            "codigo_servicio": norm_texto(celda(f, i_c)),
            "descripcion": norm_texto(celda(f, i_d)),
            "valor_servicio": celda(f, i_v),
        }
        for f in filas
    ]


def _completar_de_la_factura(
    cruces: dict,
    fkey: str,
    srv: dict,
    acum_cod: dict[tuple[str, str], float],
    acum_fac: dict[str, float],
    usos: dict[tuple[str, str], int],
    reserva: dict[tuple[str, str], float] | None = None,
    valor_entidad: dict[tuple[str, str], float] | None = None,
) -> tuple[str, str, str] | None:
    """Regla 3 del área (CLAUDE.md): el servicio que DGH no tiene en la factura
    no se deja por fuera ni con un código inventado. Se completa con un
    renglón de DGH **de esa misma factura** y queda en la hoja COMPLETADOS del
    REVISAR, para que el auditor lo confirme.

    Se escoge entre los renglones de la factura que todavía tienen cupo (valor
    del servicio menos lo ya objetado y menos el copago que ya se reservó en
    ese código —`reserva`—, y saldo de la cuenta), en este orden:
    1) que le quepa la glosa completa, 2) más palabras en común con la
    descripción del portal, 3) mismo valor (`_mismo_valor`: la glosa, o su
    valor unitario, es igual a UN renglón de DGH de ese código, o a la suma
    del código), 4) el menos usado para completar, 5) el de más cupo.
    Devuelve (código DGH, descripción DGH, por qué) o None si la factura no
    está en la base o no le queda cupo en ningún renglón.
    """
    lineas = (cruces.get("lineas") or {}).get(fkey) or {}
    if not lineas:
        return None
    reserva = reserva or {}
    valobj = a_numero(srv.get("valor_glosado")) or 0.0
    vunit = a_numero(srv.get("valor_unitario"))
    lim_sal = cruces["saldo"].get(fkey)
    cupo_fac = float("inf") if lim_sal is None else lim_sal - acum_fac.get(fkey, 0.0)
    if cupo_fac <= 0.5:
        return None
    palabras = {w for w in norm_desc(srv.get("descripcion", "")).split() if len(w) >= 4}
    mejor = None
    for cod, desc in lineas.items():
        vlin = _valor_renglon(cruces, fkey, cod, valor_entidad)
        cupo = (
            float("inf")
            if vlin is None
            else vlin - acum_cod.get((fkey, cod), 0.0) - reserva.get((fkey, cod), 0.0)
        )
        cupo = min(cupo, cupo_fac)
        if cupo <= 0.5:
            continue
        comunes = len(palabras & {w for w in norm_desc(desc).split() if len(w) >= 4})
        igual = _mismo_valor(cruces, fkey, cod, valobj, vunit)
        cabe = cupo + 0.5 >= valobj
        clave = (cabe, comunes, bool(igual), -usos.get((fkey, cod), 0), cupo, cod)
        if mejor is None or clave > mejor[0]:
            mejor = (clave, cod, desc, comunes, igual, cabe)
    if mejor is None:
        return None
    _clave, cod, desc, comunes, igual, cabe = mejor
    razones = []
    if comunes:
        razones.append(f"comparte {comunes} palabra(s) con la descripción")
    if igual:
        razones.append(igual)
    if not razones:
        razones.append("renglón de la factura con cupo (la descripción no se parece)")
    if not cabe:
        razones.append("no le cabe la glosa completa: se capa")
    return cod, desc, "; ".join(razones)


def _tiene_renglon_de(cruces: dict, fkey: str, cod: str, valor: float) -> bool:
    """¿El código DGH tiene en esa factura algún renglón que valga eso?"""
    return any(abs(v - valor) < 1 for v in (cruces.get("renglones") or {}).get((fkey, cod), ()))


def _reubicar_en_la_factura(
    cruces: dict,
    fkey: str,
    cod_dgh: str,
    cod_portal: str,
    valobj: float,
    acum_cod: dict[tuple[str, str], float],
    reserva: dict[tuple[str, str], float],
    pendiente: dict[tuple[str, str], float],
    exige_mismo_valor: bool = False,
    propio: float = 0.0,
    valor_entidad: dict[tuple[str, str], float] | None = None,
) -> tuple[str, str] | None:
    """¿Hay otro renglón del MISMO servicio en esa factura que reciba la glosa
    completa? Se pregunta en dos casos:
    - el renglón que dio el cruce ya no tiene cupo para la glosa completa;
    - o el renglón del cruce no tiene ningún renglón de DGH del valor de la
      glosa y otro del mismo servicio sí (`exige_mismo_valor`): la HUS377597
      trae el 903859 (potasio) en un renglón de $47.967 y el 19792G (mismo
      CUPS) en uno de $47.785. La glosa de $47.785 se comía el de $47.967 y la
      de $47.967 quedaba recortada a $182; cada una va a su renglón.

    Caso real del paquete del 09-10: la HUS358506 trae en DGH el 881437 y el
    31126F, los dos con CUPS 881437. El portal glosó dos renglones de 881437;
    el cruce amarraba los dos al renglón 881437, el segundo quedaba «sin
    cupo» por fuera y el 31126F, del mismo valor, quedaba libre. Así quedaron
    31 renglones por fuera y 10 recortados ($3.697.166), contra la regla 5.

    Es el mismo servicio si comparte con el renglón del cruce, o con el código
    del portal, algún código de la fila de DGH (SERVICIO, CUPS o medicamento),
    igual o con el sufijo sin ceros (19932754-03 = 19932754-3); y, si no hay
    de esos, la misma base de medicamento con otra presentación. Esto último
    vale SOLO entre medicamentos: el 39140H-29 (interconsulta de nefrología) y
    el 39140H-12 (de gastroenterología) comparten «base» y no son el mismo
    servicio. Solo sirve
    un renglón al que le quepa la glosa COMPLETA (una glosa nunca se parte en
    dos filas), descontando lo ya objetado, el copago reservado y lo que van a
    pedir los servicios de la factura que todavía faltan por cruzar con ese
    renglón (`pendiente`): el reubicado no le quita el cupo al servicio que
    es de ahí. `propio` es el copago de la misma glosa, que se muda con ella
    y también tiene que caber. Entre varios, el que tenga un renglón del mismo
    valor de la glosa y luego el de más cupo. Devuelve (código DGH, por qué) o
    None.
    """
    portal = norm_codigo(cod_portal)
    claves = set(cruces.get("codigos_fila", {}).get((fkey, cod_dgh), ())) | {cod_dgh}
    if portal:
        claves.add(portal)
    candidatos: dict[str, tuple[int, str]] = {}
    for k in sorted(claves):
        k_norm = _cod_sufijo_norm(k)
        for c in sorted(cruces["sufijo"].get((fkey, k_norm), ())):
            candidatos.setdefault(c, (0, f"mismo código {k_norm}"))
    meds = cruces.get("meds") or set()
    if (fkey, cod_dgh) in meds:
        for k in sorted({portal, cod_dgh} - {""}):
            base = _cod_base(k)
            for c in sorted(cruces["base"].get((fkey, base), ())):
                if (fkey, c) in meds:
                    candidatos.setdefault(c, (1, f"misma base {base}, otra presentación"))
    candidatos.pop(cod_dgh, None)
    mejor = None
    for c, (nivel, porque) in candidatos.items():
        vlin = _valor_renglon(cruces, fkey, c, valor_entidad)
        if vlin is None:
            continue
        cupo = (
            vlin
            - acum_cod.get((fkey, c), 0.0)
            - reserva.get((fkey, c), 0.0)
            - max(pendiente.get((fkey, c), 0.0), 0.0)
        )
        if cupo + 0.5 < valobj + propio:
            continue
        igual = _tiene_renglon_de(cruces, fkey, c, valobj)
        if exige_mismo_valor and not igual:
            continue
        clave = (nivel, not igual, -cupo, c)
        if mejor is None or clave < mejor[0]:
            mejor = (clave, c, porque, igual)
    if mejor is None:
        return None
    _clave, c, porque, igual = mejor
    if igual:
        porque += "; un renglón de DGH tiene el mismo valor de la glosa"
    return c, porque


def _sin_cargue_txt(n_a_mano: int, n_lote: int) -> str:
    """Por qué un lote se quedó sin OBJECIONES: cuántas van a mano y el resto."""
    if n_lote > n_a_mano:
        return (
            f"de sus {n_lote} facturas, {n_a_mano} van A MANO en DGH y las otras "
            f"{n_lote - n_a_mano} quedaron fuera (hoja NO_INCLUIDOS)"
        )
    return f"sus {n_a_mano} factura(s) van A MANO en DGH"


def apartar_a_mano(filas: list[list], a_mano: set[str]) -> tuple[list[list], list[list]]:
    """Saca del OBJECIONES las facturas que DGH no deja objetar por archivo.

    Son las que el cargue contestó con «no se encontraron servicios
    seleccionables» (leídas con `leer_rechazados_dgh(..., a_mano=...)`). Si
    vuelven en el archivo, DGH las rechaza otra vez igual: se digitan a mano en
    su pantalla (DGH-14). Devuelve (filas_del_cargue, filas_a_mano). Las del
    cargue se vuelven a numerar en el CDCONSEC, en el mismo orden, para que el
    archivo siga corrido 1..N. Las de a mano quedan tal cual: son la guía para
    digitarlas (servicio, código de glosa, valor y observación ya calculados).
    """
    if not a_mano:
        return filas, []
    i_con = COLS_OBJECIONES.index(("CDCONSEC", "@"))
    i_fac = COLS_OBJECIONES.index(("CRNCXC", "@"))
    cargue: list[list] = []
    guia: list[list] = []
    nuevo: dict[object, str] = {}
    for fila in filas:
        if norm_factura(fila[i_fac]) in a_mano:
            guia.append(fila)
            continue
        fila = list(fila)
        fila[i_con] = nuevo.setdefault(fila[i_con], str(len(nuevo) + 1))
        cargue.append(fila)
    return cargue, guia


def codigos_con_caracteres_raros(filas: list[list], cruces: dict | None) -> list[list]:
    """Los SLNSERPRO del OBJECIONES que en la base DGH traen espacios o
    caracteres raros (el '37915AV' + espacio duro del 09-10).

    El OBJECIONES los escribe limpios y no se cambian solos: si DGH tiene el
    código guardado con el espacio, el cargue diría «la cuenta por cobrar no
    tiene asociado el servicio». Es el auditor quien lo mira en DGH y decide.
    Una fila por (factura, código): [factura, SLNSERPRO escrito, cómo viene en
    la base, renglones del OBJECIONES, valor objetado].
    """
    raros = (cruces or {}).get("raros") or {}
    if not raros:
        return []
    vistos: dict[tuple[str, str], list] = {}
    for fila in filas:
        k = (norm_factura(fila[2]), fila[10])
        if k in raros:
            v = vistos.setdefault(k, [fila[2], fila[10], raros[k], 0, 0.0])
            v[3] += 1
            v[4] += a_numero(fila[13]) or 0.0
    return [v for v in vistos.values()]


def generar_objeciones(
    glosados: list[dict],
    fecha: datetime,
    cruces: dict | None,
    excluir_no_cruzados: bool = True,
    completados: list | None = None,
    reubicados: list | None = None,
    portal: list[dict] | None = None,
) -> tuple[list[list], list[list], list[list]]:
    """Arma las filas del archivo de OBJECIONES (una por servicio glosado).

    Con base DGH, ningún renglón lleva un código que la factura no tenga en DGH
    (regla 3 de CLAUDE.md):
    - el servicio que cruza va con el código DGH de su renglón;
    - si ese renglón ya no tiene cupo para la glosa completa, y no es por el
      copago ni por el saldo de la factura, la glosa ENTERA pasa a otro renglón
      del mismo servicio en esa factura, si le cabe (`_reubicar_en_la_factura`),
      y se anota en `reubicados` (hoja REUBICADOS del REVISAR);
    - el servicio que DGH no tiene en la factura se completa con un renglón de
      DGH de esa misma factura (`_completar_de_la_factura`) y se anota en
      `completados` (hoja COMPLETADOS del REVISAR).
    Dentro de cada factura se objetan primero los servicios que cruzan, para
    que el completado no les quite cupo, y cada factura sale en un solo bloque
    (un solo CDCONSEC), con o sin base.

    Lo que aun así no tiene de dónde salir (factura que no está en la base, o
    sin cupo en ningún renglón) va a la lista de no incluidos (hoja
    NO_INCLUIDOS del REVISAR) y, con `excluir_no_cruzados` (por defecto), NO
    entra al OBJECIONES: DGH lo rechazaría. Con `excluir_no_cruzados=False`
    (--incluir-no-cruzados) entra igual, con el código del portal.

    Devuelve (filas_objeciones, filas_no_incluidas, filas_ajustadas_por_valor).
    """
    filas: list[list] = []
    no_cruzados: list[list] = []
    ajustados: list[list] = []
    malformadas: set[str] = set()
    por_respaldo = 0
    capados_copago = 0
    excluidos_no_esta = 0
    excluidos_sin_cupo = 0
    # Guardián de valor: lo ya objetado por (factura, código DGH) y por factura,
    # para no pasarse del valor del servicio ni del saldo de la cuenta.
    acum_cod: dict[tuple[str, str], float] = {}
    acum_fac: dict[str, float] = {}
    # Copago ya reservado por (factura, código DGH). Vr_SERVICIO de DGH es el
    # valor BRUTO (trae el copago adentro) y DGH no deja objetar la parte que
    # paga el paciente. El servicio del portal ya se capa a (valor - copago),
    # pero esa plata quedaba como «cupo» del código y el completado o el
    # reubicado podían llenarla. Ellos ven el cupo con el copago descontado.
    reserva_copago: dict[tuple[str, str], float] = {}
    consecutivo = 0
    factura_actual: str | None = None

    # Topes sacados del PROPIO detalle de COOSALUD (no necesitan la base DGH):
    # por (factura, código de servicio), la suma del valor de todas sus líneas
    # menos la suma de sus copagos. DGH le descuenta el copago al valor del
    # servicio, así que ese es el máximo que acepta objetar. Se usan cuando no
    # hay base DGH, para que el cargue no se caiga por el error de siempre
    # ("El VALOR OBJECION no puede ser mayor al valor del servicio").
    # Si a alguna línea de un código le falta el valor, ese código no se topa
    # (mejor no capar que capar con un tope incompleto).
    topes_portal: dict[tuple[str, str], float] = {}
    _sin_valor: set[tuple[str, str]] = set()
    for _s in glosados:
        _k = (norm_factura(_s["factura"]), norm_codigo(_s["codigo_servicio"]))
        _v = a_numero(_s.get("valor_servicio"))
        if _v is None:
            _sin_valor.add(_k)
            continue
        topes_portal[_k] = topes_portal.get(_k, 0.0) + _v - (a_numero(_s.get("copago")) or 0.0)
    for _k in _sin_valor:
        topes_portal.pop(_k, None)

    # Cada factura en un solo bloque, en el orden en que llegan (así sale con
    # un solo CDCONSEC aunque la entrada la traiga partida). Con base DGH,
    # dentro de cada factura primero los servicios que cruzan con DGH y al
    # final los que hay que completar: así el completado solo usa el cupo que
    # sobra. El cruce se calcula UNA vez por servicio.
    orden_fact: dict[str, int] = {}
    for _s in glosados:
        orden_fact.setdefault(norm_factura(_s["factura"]), len(orden_fact))
    items: list[tuple[dict, str | None]] = [
        (_s, _codigo_dgh(cruces, norm_factura(_s["factura"]), _s) if cruces is not None else None)
        for _s in glosados
    ]
    items.sort(
        key=lambda _it: (
            orden_fact[norm_factura(_it[0]["factura"])],
            cruces is not None and not _it[1],
        )
    )
    # Lo que todavía van a pedir los servicios que cruzan directo con cada
    # renglón DGH: el reubicado no se lo puede quitar.
    pendiente: dict[tuple[str, str], float] = {}
    for _s, _d in items:
        if _d:
            _k = (norm_factura(_s["factura"]), _d)
            pendiente[_k] = pendiente.get(_k, 0.0) + (a_numero(_s["valor_glosado"]) or 0.0)
            # El copago de los servicios que cruzan se reserva DESDE EL
            # PRINCIPIO en su renglón: si se reservaba al llegar a ese
            # servicio, un reubicado o un completado que venía antes en la
            # factura ya se había comido esa plata (revisión del 09-10).
            _c = a_numero(_s.get("copago")) or 0.0
            if _c > 0.5:
                _v = a_numero(_s.get("valor_servicio"))
                reserva_copago[_k] = reserva_copago.get(_k, 0.0) + (
                    min(_c, _v) if _v is not None else _c
                )
    usos_completar: dict[tuple[str, str], int] = {}
    # Lo que la factura le cobró a la EPS por cada código DGH (DETALLE del
    # portal, todos sus servicios): el completado y el reubicado no pueden
    # pasar de eso aunque la base diga un valor mayor (`_valor_renglon`).
    valor_entidad = (
        valor_cobrado_a_la_eps(cruces, portal if portal is not None else glosados)
        if cruces is not None
        else {}
    )

    for srv, del_dgh in items:
        fact = srv["factura"]
        if _num_factura(fact) is None:
            malformadas.add(fact)

        # SLNSERPRO: el codigo_servicio del DETALLE; si hay base DGH y la fila
        # cruza (código exacto, sufijo sin ceros, misma base o descripción),
        # manda el código DGH. Si NO cruza, se completa; si no hay de dónde,
        # va a NO_INCLUIDOS.
        cod_portal = norm_codigo(srv["codigo_servicio"])
        slnserpro = cod_portal or None
        valor_final = srv["valor_glosado"]
        motivo = None
        fkey = norm_factura(fact)
        completado = None
        reubicado = None
        if cruces is not None:
            if del_dgh:
                _k = (fkey, del_dgh)
                pendiente[_k] = pendiente.get(_k, 0.0) - (a_numero(srv["valor_glosado"]) or 0.0)
                if del_dgh != cod_portal:
                    por_respaldo += 1
                slnserpro = del_dgh
            else:
                completado = _completar_de_la_factura(
                    cruces,
                    fkey,
                    srv,
                    acum_cod,
                    acum_fac,
                    usos_completar,
                    reserva_copago,
                    valor_entidad,
                )
                if completado:
                    slnserpro = completado[0]
                elif (cruces.get("lineas") or {}).get(fkey):
                    motivo = MOTIVO_NO_ESTA_SIN_CUPO
                elif fkey in (cruces.get("facturas") or ()):
                    motivo = MOTIVO_SOLO_NO_ACEPTADOS
                else:
                    motivo = MOTIVO_NO_ESTA

        # --- Guardián de valor/saldo ---
        # DGH no acepta objetar más que el valor del servicio ni más que el
        # saldo de la cuenta. Se CAPA la objeción a lo que quede disponible
        # (para no perder la objeción entera) y se reporta el ajuste. Si ya
        # no queda cupo, se manda a NO_INCLUIDOS.
        # CON base DGH el tope es el de DGH; SIN base DGH se usa el del propio
        # detalle de COOSALUD (topes_portal), que ya ataja el error del COPAGO.
        if motivo is None:
            valobj = a_numero(srv["valor_glosado"])
            if valobj is not None:
                # Copago (cuota moderadora): DGH descuenta el copago del
                # valor del servicio, así que el máximo objetable de esta
                # línea es (valor del servicio - copago). La cuota la paga
                # el paciente, no la EPS; si se objeta de más, DGH la rechaza
                # con "El VALOR OBJECION no puede ser mayor al valor del
                # servicio". Se capa la línea a lo que DGH sí acepta.
                vserv = a_numero(srv.get("valor_servicio"))
                copago = a_numero(srv.get("copago")) or 0.0
                tope_copago = vserv - copago if vserv is not None and copago > 0.5 else None

                def _cupos(cod: str | None, ve_reserva: bool) -> tuple[float, float]:
                    """(cupo del código, cupo del saldo de la factura)."""
                    if cruces is not None:
                        # El completado y el reubicado ven además el tope de lo
                        # cobrado a la EPS; lo que cruza directo, como siempre.
                        lim_cod = (
                            _valor_renglon(cruces, fkey, cod, valor_entidad)
                            if ve_reserva
                            else cruces["valor"].get((fkey, cod))
                        )
                        lim_sal = cruces["saldo"].get(fkey)
                    else:
                        lim_cod = topes_portal.get((fkey, cod_portal))
                        lim_sal = None
                    c_cod = (
                        float("inf")
                        if lim_cod is None
                        else lim_cod - acum_cod.get((fkey, cod), 0.0)
                    )
                    if ve_reserva:
                        c_cod -= reserva_copago.get((fkey, cod), 0.0)
                    c_sal = float("inf") if lim_sal is None else lim_sal - acum_fac.get(fkey, 0.0)
                    return c_cod, c_sal

                cupo_cod, cupo_sal = _cupos(slnserpro, bool(completado))
                cupo = min(cupo_cod, cupo_sal)
                cupo_por_copago = False
                if tope_copago is not None and tope_copago < cupo:
                    cupo = tope_copago
                    cupo_por_copago = True
                # La glosa entera puede ir a otro renglón del MISMO servicio en
                # la factura (`_reubicar_en_la_factura`) cuando:
                # 1) el renglón del cruce no tiene cupo para lo que DGH sí
                #    aceptaría de la glosa (`objetable`: ni más que el valor
                #    menos el copago, ni más que el saldo); o
                # 2) el renglón del cruce no tiene ninguno del valor de la glosa
                #    y otro del mismo servicio sí. Si el cruce fue EXACTO (el
                #    código del portal es el SLNSERPRO), manda la regla 6
                #    —«nombre exacto y único manda, aunque el valor difiera»— y
                #    la glosa se queda, salvo que ese renglón no alcance para
                #    todas las glosas que cruzan con él (HUS377597: 903859 de
                #    $47.967 y 19792G de $47.785, dos glosas del 903859).
                objetable = min(
                    valobj, cupo_sal, tope_copago if tope_copago is not None else float("inf")
                )
                copago_propio = (
                    (min(copago, vserv) if vserv is not None else copago) if copago > 0.5 else 0.0
                )
                if cruces is not None and del_dgh and objetable > 0.5:
                    no_cabe = objetable > cupo_cod + 0.5
                    sin_valor = not _tiene_renglon_de(cruces, fkey, slnserpro, valobj)
                    # 20055559-01 y 20055559-1 son el mismo código (sufijo
                    # sin ceros), igual que en el cruce.
                    exacto = _cod_sufijo_norm(del_dgh) == _cod_sufijo_norm(cod_portal)
                    disputado = cupo_cod + 0.5 < objetable + max(
                        pendiente.get((fkey, slnserpro), 0.0), 0.0
                    )
                    otro = None
                    if (
                        sin_valor
                        and not no_cabe
                        and objetable + 0.5 >= valobj
                        and (not exacto or disputado)
                    ):
                        otro = _reubicar_en_la_factura(
                            cruces,
                            fkey,
                            slnserpro,
                            cod_portal,
                            valobj,
                            acum_cod,
                            reserva_copago,
                            pendiente,
                            exige_mismo_valor=True,
                            propio=copago_propio,
                            valor_entidad=valor_entidad,
                        )
                    if not otro and no_cabe:
                        otro = _reubicar_en_la_factura(
                            cruces,
                            fkey,
                            slnserpro,
                            cod_portal,
                            objetable,
                            acum_cod,
                            reserva_copago,
                            pendiente,
                            propio=copago_propio,
                            valor_entidad=valor_entidad,
                        )
                    if otro:
                        if no_cabe and sin_valor:
                            por = (
                                "al renglón del cruce no le cabía completa y no tiene "
                                "ninguno de ese valor"
                            )
                        elif no_cabe:
                            por = "al renglón del cruce no le cabía completa"
                        elif exacto:
                            por = (
                                "el renglón del cruce no alcanza para todas las glosas "
                                "que cruzan con él, y esta tiene el valor de otro"
                            )
                        else:
                            por = "el renglón del cruce no tiene ninguno de ese valor (sí le cabía)"
                        otro = (otro[0], f"{por}; {otro[1]}")
                    if otro:
                        reubicado = (slnserpro, max(cupo_cod, 0.0), otro[0], otro[1])
                        # Su copago (reservado de entrada en el renglón del
                        # cruce) se va con ella al renglón nuevo. Allí ve el
                        # copago reservado de todos, el suyo incluido: lo que se
                        # objete más el copago no puede pasar del valor bruto.
                        if copago_propio > 0.5:
                            _k0, _k1 = (fkey, slnserpro), (fkey, otro[0])
                            reserva_copago[_k0] = max(
                                reserva_copago.get(_k0, 0.0) - copago_propio, 0.0
                            )
                            reserva_copago[_k1] = reserva_copago.get(_k1, 0.0) + copago_propio
                        slnserpro = otro[0]
                        cupo_cod, cupo_sal = _cupos(slnserpro, True)
                        cupo = min(cupo_cod, cupo_sal)
                        if tope_copago is not None and tope_copago < cupo:
                            cupo = tope_copago
                            cupo_por_copago = True
                if cupo <= 0.5:
                    if cupo_por_copago:
                        # El copago se comió el servicio entero: esa plata la
                        # paga el paciente, no la EPS. No hay nada que objetar
                        # ni que cargar a mano — antes decía "ya cubierto por
                        # otras glosas" y mandaba al auditor a buscar glosas
                        # que no existían (caso de los electrodos del 15-09).
                        motivo = MOTIVO_COPAGO
                    elif cupo_sal <= cupo_cod:
                        lim_sal = cruces["saldo"].get(fkey) if cruces is not None else None
                        motivo = (
                            MOTIVO_SALDO_CERO
                            if lim_sal is not None and lim_sal <= 0.5
                            else MOTIVO_SALDO
                        )
                    else:
                        motivo = MOTIVO_SERVICIO
                elif valobj > cupo + 0.5:
                    # Capar al máximo que DGH acepta y registrar el ajuste.
                    capado = int(round(cupo))
                    # Solo cuenta como "capada por copago" si el copago fue el
                    # tope que MANDÓ y además hubo que bajarle el valor: antes se
                    # contaba cada vez que el copago era el menor tope, aunque la
                    # glosa ya viniera por debajo, y el resumen decía "47 de esas
                    # 38", que no se puede.
                    if cupo_por_copago:
                        capados_copago += 1
                    ajustados.append(
                        [
                            factura_dgh(fact),
                            srv["id_detalle"],
                            slnserpro,
                            srv.get("descripcion", ""),
                            srv["valor_glosado"],
                            capado,
                            srv["observacion"][:90],
                        ]
                    )
                    valor_final = capado
                    valobj = float(capado)
                # Solo consume cupo lo que de verdad entra al OBJECIONES: lo
                # que queda por fuera no le puede quitar el saldo de la factura
                # a los servicios que vienen detrás.
                if motivo is None or (not excluir_no_cruzados and not completado):
                    acum_cod[(fkey, slnserpro)] = acum_cod.get((fkey, slnserpro), 0.0) + valobj
                    acum_fac[fkey] = acum_fac.get(fkey, 0.0) + valobj

        if completado:
            if motivo is None:
                # El uso se cuenta solo si el completado SÍ quedó en el archivo.
                usos_completar[(fkey, slnserpro)] = usos_completar.get((fkey, slnserpro), 0) + 1
                if completados is not None:
                    completados.append(
                        [
                            factura_dgh(fact),
                            srv["id_detalle"],
                            srv["codigo_servicio"],
                            srv.get("descripcion", ""),
                            srv["valor_glosado"],
                            valor_final,
                            slnserpro,
                            completado[1],
                            completado[2],
                            srv["observacion"][:90],
                        ]
                    )
            else:
                # No cupo: queda con el código del portal, igual que en
                # NO_INCLUIDOS (con --incluir-no-cruzados entra así, a la vista).
                slnserpro = cod_portal or None

        if reubicado and motivo is None and reubicados is not None:
            reubicados.append(
                [
                    factura_dgh(fact),
                    srv["id_detalle"],
                    srv["codigo_servicio"],
                    srv.get("descripcion", ""),
                    srv["valor_glosado"],
                    valor_final,
                    reubicado[0],
                    int(round(reubicado[1])),
                    slnserpro,
                    ((cruces or {}).get("lineas") or {}).get(fkey, {}).get(slnserpro, ""),
                    reubicado[3],
                    srv["observacion"][:90],
                ]
            )

        if motivo:
            no_cruzados.append(
                [
                    factura_dgh(fact),
                    srv["id_detalle"],
                    srv["codigo_servicio"],
                    srv.get("descripcion", ""),
                    srv["valor_glosado"],
                    motivo,
                    srv["observacion"][:90],
                ]
            )
            if excluir_no_cruzados:
                # No se agrega al OBJECIONES (DGH lo marcaría con error).
                if es_motivo_no_esta(motivo):
                    excluidos_no_esta += 1
                else:
                    excluidos_sin_cupo += 1
                continue

        # El consecutivo solo avanza para las filas que SÍ quedan en el archivo,
        # para no dejar huecos cuando se excluyen los no cruzados. Se compara
        # la factura normalizada (HUS347159 = HUS0000347159): es la misma clave
        # con la que se agruparon arriba.
        if fkey != factura_actual:
            consecutivo += 1
            factura_actual = fkey

        filas.append(
            [
                str(consecutivo),  # CDCONSEC (texto, como en la plantilla)
                fecha,  # CDFECDOC (fecha Excel)
                factura_dgh(fact),  # CRNCXC   (HUS0000496207)
                fecha,  # CROFECOBJ
                None,  # CROREFERE
                None,  # CROOBSERV
                0,  # CROCLAOBJ
                None,  # CRNCLAOBJ
                "999",  # GENUSUARIO4 (texto)
                srv["codigo_mayor"],  # CRNCONOBJ (CL manda; si no, la de mayor valor)
                slnserpro,  # SLNSERPRO
                None,  # IDRIPS
                None,  # CTNCENCOS
                valor_final,  # CROVALOBJ (número; capado al tope DGH si aplicaba)
                srv["observacion"],  # CRDOBSERV
                0,  # CROTIPOBJ (se fija por factura más abajo, según CRNCONOBJ)
            ]
        )

    # --- CROTIPOBJ definitivo: según el CRNCONOBJ realmente escrito ---
    # DGH clasifica cada objeción por su CONCEPTO PRINCIPAL (CRNCONOBJ), no por
    # las glosas que solo quedan en la observación. Como una glosa CL hace que el
    # CRNCONOBJ de ese servicio salga CL, el tipo de la factura sigue esos códigos
    # escritos: si TODOS son CL -> médica (1); si NINGUNO es CL -> administrativa
    # (0); si de verdad hay mezcla de CL y no-CL -> mixta (2).
    # (Antes se miraban las glosas crudas: una factura toda-CL salía mixta por las
    #  TA que solo van en la observación, y una factura cuyas CL no cruzaron a DGH
    #  salía mixta aunque en el archivo solo queden filas administrativas.)
    cl_por_factura: dict[str, set] = {}
    for fila in filas:
        es_cl = str(fila[9] or "").upper()[:2] == "CL"
        cl_por_factura.setdefault(fila[2], set()).add(es_cl)
    tipo_por_factura = {
        f: (1 if flags == {True} else 0 if flags == {False} else 2)
        for f, flags in cl_por_factura.items()
    }
    for fila in filas:
        fila[15] = tipo_por_factura[fila[2]]

    if por_respaldo:
        logger.info(
            "  %d servicios tomaron el código DGH por respaldo (sufijo/base/descripción).",
            por_respaldo,
        )
    if excluidos_no_esta or excluidos_sin_cupo:
        logger.info(
            "  %d servicios quedaron FUERA del OBJECIONES (hoja NO_INCLUIDOS del REVISAR): "
            "%d no están en DGH · %d sin cupo (saldo $0, copago o servicio ya cubierto).",
            excluidos_no_esta + excluidos_sin_cupo,
            excluidos_no_esta,
            excluidos_sin_cupo,
        )
    if not excluir_no_cruzados and no_cruzados:
        logger.warning(
            "  OJO: %d servicios que DGH no acepta van DENTRO del OBJECIONES "
            "(--incluir-no-cruzados): DGH los va a rechazar. Están en la hoja NO_INCLUIDOS.",
            len(no_cruzados),
        )
    if ajustados:
        logger.info(
            "  %d objeciones se CAPARON al valor que DGH acepta (hoja VALOR_AJUSTADO).",
            len(ajustados),
        )
    if capados_copago:
        logger.info(
            "  %d de esas objeciones se caparon por COPAGO (cuota moderadora): "
            "DGH no deja objetar la parte que paga el paciente.",
            capados_copago,
        )
    if malformadas:
        logger.warning(
            "OJO: %d factura(s) no siguen el patrón HUS y salen tal cual en CRNCXC: %s",
            len(malformadas),
            ", ".join(sorted(malformadas)[:5]),
        )
    return filas, no_cruzados, ajustados


# --------------------------------------------------------------------------- main
def armar_lote(
    nombre: str,
    d: dict,
    *,
    salida: Path,
    fecha: datetime,
    control: dict[str, tuple[object, int | None]],
    cruces: dict | None,
    base_ok: bool,
    f_serv: list[list],
    omitidas: set[str],
    a_mano: set[str],
    sacar_no_seleccionables: bool = False,
    incluir_no_cruzados: bool = False,
    con_consolidados: bool = True,
    nombres: dict[str, str] | None = None,
    verificar: bool = True,
    recepciones: dict[str, object] | None = None,
    recepcion_paquete: date | None = None,
) -> dict:
    """Los archivos de UN lote (punto 5 de `main`): consolidados, respuestas,
    SERVICIOS FACTURADOS, OBJECIONES y REVISAR, y el verificador al final.

    `d` es lo que devuelve `consolidar_lote`. Lo usa también el paquete de COOSALUD
    del motor (`app/services/paquete_coosalud.py`, CO-32), que ya tiene los
    consolidados y la planilla de VCO: lo llama con `con_consolidados=False`, con los
    nombres de CO-18 (`nombres`: "objeciones", "revisar", "servicios") y con
    `verificar=False`, porque verifica todos los lotes juntos al final
    (`verificar_objeciones_dgh.verificar_varios`). Devuelve el resumen del lote.
    """
    nombres = nombres or {}
    salida_lote = salida / nombre if nombre else salida
    salida_lote.mkdir(parents=True, exist_ok=True)
    sufijo = f" {nombre}" if nombre else ""

    logger.info("\n[4/4] %s: generando OBJECIONES...", nombre or "FINAL")
    glosados_lote = d["glosados"]
    if omitidas:
        antes = {norm_factura(s["factura"]) for s in glosados_lote}
        glosados_lote = [s for s in glosados_lote if norm_factura(s["factura"]) not in omitidas]
        quitadas = len(antes & omitidas)
        if quitadas:
            logger.info(
                "  %d facturas omitidas (ya objetadas en DGH, no van al OBJECIONES).",
                quitadas,
            )
    completados: list[list] = []
    reubicados: list[list] = []
    f_obj, no_cruzados, ajustados = generar_objeciones(
        glosados_lote,
        fecha,
        cruces,
        excluir_no_cruzados=not incluir_no_cruzados,
        completados=completados,
        reubicados=reubicados,
        portal=servicios_del_portal(d["h_det"], d["f_det"]),
    )
    # Las facturas que DGH ya contestó «no se encontraron servicios
    # seleccionables» salen del archivo solo si el auditor lo ordena
    # (DGH-01): se digitan a mano (DGH-14).
    f_obj, f_a_mano = apartar_a_mano(f_obj, a_mano if sacar_no_seleccionables else set())
    facts_a_mano = {norm_factura(r_[2]) for r_ in f_a_mano}
    n_fact_a_mano = len(facts_a_mano)
    ojo_a_mano: dict[str, list[str]] = {}
    if f_a_mano:
        logger.warning(
            "  %d renglones de %d factura(s) van A MANO en DGH (no se encontraron "
            "servicios seleccionables): hoja A_MANO_EN_DGH del REVISAR. NO van en el "
            "OBJECIONES.",
            len(f_a_mano),
            n_fact_a_mano,
        )
        # Lo completado, reubicado o ajustado de esas facturas ya no va
        # en el cargue: sale de esas hojas y queda como nota en la guía.
        for lista_, nota_ in (
            (ajustados, lambda e: f"valor ajustado: {e[2]} de {e[4]} a {e[5]}"),
            (completados, lambda e: f"completado: {e[2]} va en {e[6]}"),
            (reubicados, lambda e: f"reubicado: {e[2]} va en {e[8]}"),
        ):
            quedan_ = []
            for e_ in lista_:
                if norm_factura(e_[0]) in facts_a_mano:
                    ojo_a_mano.setdefault(norm_factura(e_[0]), []).append(nota_(e_))
                else:
                    quedan_.append(e_)
            lista_[:] = quedan_
    elif a_mano:
        siguen_ = sorted({norm_factura(r_[2]) for r_ in f_obj} & a_mano)
        if siguen_:
            logger.warning(
                "  OJO: %d factura(s) de este lote ya las rechazó DGH con «no se "
                "encontraron servicios seleccionables» y siguen en el OBJECIONES "
                "(%s): el verificador va a dar ROJO. Sacarlas lo ordena el auditor "
                "(DGH-01); si lo ordena, corra otra vez con --sacar-no-seleccionables.",
                len(siguen_),
                ", ".join(siguen_[:10]) + (" …" if len(siguen_) > 10 else ""),
            )
    if completados:
        logger.warning(
            "  %d servicios que DGH no tiene en su factura se COMPLETARON con otro "
            "renglón de DGH de esa misma factura (regla 3): van en el OBJECIONES y "
            "en la hoja COMPLETADOS del archivo REVISAR, para confirmarlos.",
            len(completados),
        )
    if reubicados:
        logger.warning(
            "  %d glosas pasaron ENTERAS a otro renglón del mismo servicio en su "
            "factura (al renglón del cruce no le cabían, o no tenía ninguno de ese "
            "valor y el otro sí): van en el OBJECIONES y en la hoja REUBICADOS del "
            "archivo REVISAR, para confirmarlas.",
            len(reubicados),
        )
    raros_lote = codigos_con_caracteres_raros(f_obj, cruces)
    facturas_lote = {norm_factura(s_["factura"]) for s_ in glosados_lote}
    no_aceptados_lote = [
        [factura_dgh(f_), c_, porque_]
        for (f_, c_), porque_ in sorted(((cruces or {}).get("no_aceptados") or {}).items())
        if f_ in facturas_lote
    ]
    if raros_lote:
        logger.warning(
            "  OJO: %d código(s) del OBJECIONES vienen en la base DGH con espacios o "
            "caracteres raros (%s). Se escribieron limpios: mírelos en DGH antes de "
            "subir (hoja CODIGO_CON_ESPACIOS del REVISAR).",
            len(raros_lote),
            " · ".join(f"{r[0]} {r[1]}" for r in raros_lote[:5]),
        )
    n_facturas_obj = int(f_obj[-1][0]) if f_obj else 0
    logger.info("  %d filas de objeciones · %d facturas", len(f_obj), n_facturas_obj)
    n_no_esta = sum(1 for r in no_cruzados if es_motivo_no_esta(r[5]))
    n_no_aceptados = sum(1 for r in no_cruzados if r[5] == MOTIVO_SOLO_NO_ACEPTADOS)
    n_sin_cupo = len(no_cruzados) - n_no_esta - n_no_aceptados
    if no_cruzados:
        logger.warning(
            "  %d servicios en la hoja NO_INCLUIDOS del archivo REVISAR: %d no están "
            "en DGH · %d sin cupo (saldo $0, copago o servicio ya cubierto)%s%s",
            len(no_cruzados),
            n_no_esta,
            n_sin_cupo,
            f" · {n_no_aceptados} de facturas cuyos servicios DGH no acepta"
            if n_no_aceptados
            else "",
            "" if incluir_no_cruzados else ". NO van en el OBJECIONES.",
        )

    logger.info("  Escribiendo en %s ...", salida_lote)
    if con_consolidados:
        escribir_consolidados(salida_lote, sufijo, d)

        # CONSOLIDADO RESPUESTAS GLOSAS: las respuestas predeterminadas del
        # área para TODAS las glosas del lote (RE9502 extemporánea / RE9901
        # a tiempo con el texto según tipo de glosa).
        h_rta, f_rta, res_rta = generar_respuestas_glosas(
            d["h_glosas"],
            d["f_glosas"],
            d["h_fact"],
            d["f_fact"],
            fecha,
            control,
            recepciones=recepciones,
            recepcion_paquete=recepcion_paquete,
        )
        for linea in lineas_de_la_recepcion_del_paquete(res_rta):
            logger.info("  %s", linea)
        escribir_respuestas(
            salida_lote / f"CONSOLIDADO RESPUESTAS GLOSAS{sufijo}.xlsx", h_rta, f_rta
        )
        logger.info(
            "  Respuestas a glosas: %d a tiempo (%s) · %d extemporáneas (%s).",
            res_rta["a_tiempo"],
            COD_RTA_NORMAL,
            res_rta["extemporaneas"],
            COD_RTA_EXTEMPORANEA,
        )
        if res_rta["sin_fecha_glosa"]:
            logger.warning(
                "  OJO: los archivos de glosas no traen la columna fecha_glosa: para "
                "%d glosa(s) se contó hasta el --fecha (%s). Revisar que esa sea la "
                "fecha de la glosa.",
                res_rta["sin_fecha_glosa"],
                fecha.strftime("%d/%m/%Y") if hasattr(fecha, "strftime") else fecha,
            )
        if res_rta["fecha_glosa_ilegible"]:
            ilegibles = res_rta["fecha_glosa_ilegible"]
            facts_ileg = list(dict.fromkeys(f for f, _i, _c in ilegibles))
            celdas = list(
                dict.fromkeys(
                    "(vacía)" if not norm_texto(c) else repr(c) for _f, _i, c in ilegibles
                )
            )
            logger.warning(
                "  OJO: %d glosa(s) con la fecha_glosa vacía o que no se pudo leer, en "
                "%d factura(s): %s. Se contestaron de fondo (%s y el texto de su tipo), "
                "NO como extemporáneas: sin fecha no se puede afirmar. En el consolidado "
                "de respuestas van con EXTEMPORANEA = SIN FECHA. Revisar si alguna lo era. "
                "Lo que traía la celda: %s",
                len(ilegibles),
                len(facts_ileg),
                ", ".join(facts_ileg[:10]) + (" …" if len(facts_ileg) > 10 else ""),
                COD_RTA_NORMAL,
                ", ".join(celdas[:5]),
            )
        if res_rta["sin_radicacion"]:
            logger.warning(
                "  OJO: %d factura(s) sin fecha de radicación (la respuesta queda "
                "sin código, revisar): %s",
                len(res_rta["sin_radicacion"]),
                ", ".join(sorted(res_rta["sin_radicacion"])[:5]),
            )
        if res_rta["sin_texto"]:
            # Ojo con quién responde cada una: las doctoras solo contestan
            # CALIDAD (pertinencia). COBERTURA la contesta CARTERA — sale
            # aquí porque todavía no hay texto tipificado, no porque haya
            # que esperar a auditoría médica.
            medicas = {t: n for t, n in res_rta["sin_texto"].items() if t == "CALIDAD"}
            cartera = {t: n for t, n in res_rta["sin_texto"].items() if t != "CALIDAD"}
            if medicas:
                # 09-11-2026: Yesid leyó este aviso como si la calidad quedara
                # fuera del OBJECIONES de recepción. Es solo de la planilla de VCO.
                logger.warning(
                    "  Glosas de CALIDAD A TIEMPO: %s. En la planilla de VCO quedan "
                    "sin código ni observación, porque las diligencian las doctoras. "
                    "En el OBJECIONES de DGH SÍ van, con su concepto CL.",
                    " · ".join(f"{t}: {n}" for t, n in medicas.items()),
                )
            if cartera:
                logger.warning(
                    "  Glosas A TIEMPO que responde CARTERA y quedaron sin texto "
                    "tipificado (hay que definirlo, NO son de las doctoras): %s",
                    " · ".join(f"{t}: {n}" for t, n in cartera.items()),
                )

    ruta_serv = None
    if base_ok:
        # Solo las filas DGH de las facturas de ESTE lote.
        facts_lote = {norm_factura(s["factura"]) for s in d["glosados"]}
        f_serv_lote = [r for r in f_serv if norm_factura(r[0]) in facts_lote]
        wb = openpyxl.Workbook()
        wb.active.title = "SERVICIOS"
        escribir_hoja(wb.active, COLS_SERVICIOS, f_serv_lote)
        ruta_serv = salida_lote / nombres.get(
            "servicios", f"SERVICIOS FACTURADOS COOSALUD{sufijo}.xlsx"
        )
        wb.save(ruta_serv)

    # OBJECIONES: una sola hoja (como la guía, lista para el cargue).
    # Si todo el lote va a mano, no queda archivo para subir: tampoco
    # se deja el de una corrida anterior con el mismo nombre.
    ruta_obj = salida_lote / nombres.get("objeciones", f"OBJECIONES{sufijo}.xlsx")
    sin_cargue = not f_obj and bool(f_a_mano)
    if sin_cargue:
        if ruta_obj.exists():
            ruta_obj.unlink()
        logger.warning(
            "  NO HAY OBJECIONES PARA SUBIR en %s: %s",
            nombre or "este cargue",
            _sin_cargue_txt(n_fact_a_mano, len(facturas_lote)),
        )
    else:
        wb = openpyxl.Workbook()
        wb.active.title = "OBJECIONES"
        escribir_hoja(
            wb.active,
            [c for c, _ in COLS_OBJECIONES],
            f_obj,
            formatos=[f for _, f in COLS_OBJECIONES],
        )
        wb.save(ruta_obj)

    # Lo que quedó fuera / ajustado va a un archivo APARTE (no se sube
    # a DGH), solo para tu control. El OBJECIONES no lo lleva. Si esta
    # corrida no deja nada que revisar, tampoco se queda el REVISAR de
    # una corrida anterior: su hoja A_MANO_EN_DGH mandaría digitar
    # facturas que ahora sí van en el archivo (revisión del 19-10).
    ruta_rev = salida_lote / nombres.get("revisar", f"REVISAR (no van en el cargue){sufijo}.xlsx")
    if (
        no_cruzados
        or ajustados
        or completados
        or reubicados
        or raros_lote
        or no_aceptados_lote
        or f_a_mano
    ):
        wb_rev = openpyxl.Workbook()
        ws_nc = wb_rev.active
        ws_nc.title = "NO_INCLUIDOS"
        if f_a_mano:
            pos_ = {c: i for i, (c, _) in enumerate(COLS_OBJECIONES)}
            ws_am = wb_rev.create_sheet("A_MANO_EN_DGH", 0)
            escribir_hoja(
                ws_am,
                [
                    "factura (CRNCXC)",
                    "servicio (SLNSERPRO)",
                    "código de glosa (CRNCONOBJ)",
                    "valor a objetar (CROVALOBJ)",
                    "tipo de objeción (CROTIPOBJ)",
                    "observación (CRDOBSERV)",
                    "por qué va a mano",
                    "ojo (de esta factura)",
                ],
                [
                    [
                        r_[pos_["CRNCXC"]],
                        r_[pos_["SLNSERPRO"]],
                        r_[pos_["CRNCONOBJ"]],
                        r_[pos_["CROVALOBJ"]],
                        r_[pos_["CROTIPOBJ"]],
                        r_[pos_["CRDOBSERV"]],
                        "DGH contestó «no se encontraron servicios seleccionables» "
                        "al cargarla por archivo: se digita en su pantalla (DGH-14)",
                        " · ".join(ojo_a_mano.get(norm_factura(r_[pos_["CRNCXC"]]), [])),
                    ]
                    for r_ in f_a_mano
                ],
            )
        escribir_hoja(
            ws_nc,
            [
                "factura",
                "id_detalle",
                "codigo_servicio",
                "descripcion",
                "valor_glosado",
                "motivo",
                "observacion (inicio)",
            ],
            no_cruzados,
        )
        if ajustados:
            ws_aj = wb_rev.create_sheet("VALOR_AJUSTADO")
            escribir_hoja(
                ws_aj,
                [
                    "factura",
                    "id_detalle",
                    "SLNSERPRO",
                    "descripcion",
                    "valor_glosado_portal",
                    "valor_objetado_capado",
                    "observacion (inicio)",
                ],
                ajustados,
            )
        if completados:
            ws_co = wb_rev.create_sheet("COMPLETADOS")
            escribir_hoja(
                ws_co,
                [
                    "factura",
                    "id_detalle",
                    "codigo_portal",
                    "descripcion_portal",
                    "valor_glosado_portal",
                    "valor_objetado",
                    "SLNSERPRO (renglón DGH elegido)",
                    "descripcion DGH",
                    "por qué ese renglón",
                    "observacion (inicio)",
                ],
                completados,
            )
        if reubicados:
            ws_re = wb_rev.create_sheet("REUBICADOS")
            escribir_hoja(
                ws_re,
                [
                    "factura",
                    "id_detalle",
                    "codigo_portal",
                    "descripcion_portal",
                    "valor_glosado_portal",
                    "valor_objetado",
                    "SLNSERPRO que dio el cruce",
                    "cupo que le quedaba",
                    "SLNSERPRO (renglón DGH donde va)",
                    "descripcion DGH",
                    "por qué ese renglón",
                    "observacion (inicio)",
                ],
                reubicados,
            )
        if raros_lote:
            ws_ra = wb_rev.create_sheet("CODIGO_CON_ESPACIOS")
            escribir_hoja(
                ws_ra,
                [
                    "factura",
                    "SLNSERPRO escrito (limpio)",
                    "cómo viene en la base DGH",
                    "renglones del OBJECIONES",
                    "valor objetado",
                    "qué hacer",
                ],
                [
                    r
                    + [
                        "Un espacio común al final no molesta a DGH. Si DGH contesta "
                        "que la cuenta no tiene ese servicio, vuelva a correr con "
                        "--rechazados y el archivo de errores."
                    ]
                    for r in raros_lote
                ],
            )
        if no_aceptados_lote:
            ws_na = wb_rev.create_sheet("NO_ACEPTADOS_DGH")
            escribir_hoja(
                ws_na,
                ["factura", "código de la base que NO se usó", "por qué"],
                no_aceptados_lote,
            )
        wb_rev.save(ruta_rev)
    elif ruta_rev.exists():
        ruta_rev.unlink()
        logger.info("  Se borró el REVISAR de una corrida anterior: esta no dejó nada que revisar.")

    # El OBJECIONES TERMINADO se revisa contra las reglas fijas (CLAUDE.md)
    # y la base DGH, leyendo el archivo que quedó en disco.
    verificacion = None
    if verificar and base_ok and not sin_cargue:
        # Import aquí: el verificador toma de este módulo el formato de
        # las 16 columnas (una sola definición). Si no lo copiaron junto
        # al bot, se avisa y se sigue: los archivos ya están escritos.
        try:
            import verificar_objeciones_dgh
        except ImportError:
            verificar_objeciones_dgh = None
            logger.error(
                "  NO SE VERIFICÓ el OBJECIONES: falta verificar_objeciones_dgh.py "
                "en la misma carpeta que este bot. Cópielo y vuelva a correr antes "
                "de subir."
            )
        if verificar_objeciones_dgh is not None:
            indice_ = verificar_objeciones_dgh.indice_desde_cruces(cruces)
            try:
                verificacion = verificar_objeciones_dgh.verificar(
                    ruta_obj,
                    indice_,
                    **(
                        {"a_mano": {verificar_objeciones_dgh.clave_factura(f_) for f_ in a_mano}}
                        if a_mano
                        else {}
                    ),
                )
            except TypeError:
                # Un verificar_objeciones_dgh.py de antes, copiado al
                # lado del bot: revisa todo menos lo «no seleccionable».
                logger.error(
                    "  OJO: el verificar_objeciones_dgh.py que está junto al bot es de "
                    "otra versión y no revisa las facturas «no seleccionables». "
                    "Cópielo de nuevo junto con este bot."
                )
                verificacion = verificar_objeciones_dgh.verificar(ruta_obj, indice_)
            for linea in verificacion.lineas():
                (logger.info if verificacion.verde else logger.error)("  %s", linea)

    pos_val = [c for c, _ in COLS_OBJECIONES].index("CROVALOBJ")
    return {
        "nombre": nombre,
        "filas": len(f_obj),
        "facturas": n_facturas_obj,
        "glosas": len(d["f_glosas"]),
        "no_esta": n_no_esta,
        "sin_cupo": n_sin_cupo,
        "solo_no_aceptados": n_no_aceptados,
        "completados": len(completados),
        "reubicados": len(reubicados),
        "ajustados": len(ajustados),
        "raros": len(raros_lote),
        "no_aceptados": len(no_aceptados_lote),
        "a_mano_filas": len(f_a_mano),
        "a_mano_facturas": n_fact_a_mano,
        "facturas_lote": len(facturas_lote),
        "sin_cargue": sin_cargue,
        "verificacion": verificacion,
        "ruta_obj": None if sin_cargue else ruta_obj,
        "ruta_rev": ruta_rev if ruta_rev.exists() else None,
        "ruta_serv": ruta_serv,
        "facturas_del_lote": sorted(facturas_lote),
        "valor_objetado": round(sum(a_numero(r_[pos_val]) or 0.0 for r_ in f_obj), 2),
        "valor_no_incluido": round(sum(a_numero(r_[4]) or 0.0 for r_ in no_cruzados), 2),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Consolida GLOSAS/DETALLES/FACTURAS de COOSALUD y genera el archivo de OBJECIONES (DGH).",
    )
    p.add_argument(
        "--carpeta",
        required=True,
        help='Carpeta organizada (la "CARGUE MASIVO COOSALUD" que crea el organizador).',
    )
    p.add_argument(
        "--fecha",
        required=True,
        help=(
            "Fecha del día que se revisa, DD/MM/AAAA (ej: 04/07/2026). Va en CDFECDOC y "
            "CROFECOBJ. La extemporaneidad NO se cuenta hasta esta fecha sino hasta la "
            "fecha_glosa de cada glosa del portal."
        ),
    )
    p.add_argument(
        "--recepcion-paquete",
        default=None,
        metavar="DD/MM/AAAA",
        help=(
            "Fecha en que se recibió el paquete de glosas. Las facturas sin la cuenta de la "
            "hoja de Cartera se cuentan hasta ella (P-172, Yesid 09-12-2026). Sin esta opción, "
            "la FECHA RECEPCION que más se repite en la hoja para las facturas del paquete."
        ),
    )
    p.add_argument(
        "--servicios",
        default=None,
        help="Base DGH de servicios facturados (xlsx/csv/txt) para el punto 4 y el cruce SLNSERPRO.",
    )
    p.add_argument(
        "--incluir-no-cruzados",
        action="store_true",
        help="Deja DENTRO del OBJECIONES, con el código del portal, lo que DGH no acepta "
        "(marcará error y rompe la regla 3). Por defecto, con la base DGH, el servicio que "
        "DGH no tiene se COMPLETA con un renglón de su misma factura (hoja COMPLETADOS) y "
        "solo queda FUERA (hoja NO_INCLUIDOS) lo que no tiene de dónde salir: factura que "
        "no viene en la base, o sin cupo en ningún renglón.",
    )
    p.add_argument(
        "--rechazados",
        action="append",
        default=None,
        metavar="ERRORES.xlsx",
        help="Archivo de errores que devolvió DGH al cargar el OBJECIONES (repetible). "
        "Los servicios que DGH contestó «la cuenta por cobrar no tiene asociado el "
        "servicio» no se vuelven a escribir en esa factura: su glosa se completa con otro "
        "renglón de la misma factura (regla 3) y queda en el REVISAR. Las facturas a las "
        "que DGH contestó «no se encontraron servicios seleccionables» se avisan, y el "
        "verificador da ROJO si siguen en el archivo (ver --sacar-no-seleccionables). Se "
        "vuelve a generar el archivo COMPLETO, como pide la regla del área.",
    )
    p.add_argument(
        "--sacar-no-seleccionables",
        action="store_true",
        help="ORDEN DEL AUDITOR (DGH-01): saca del OBJECIONES las facturas que, en el Excel "
        "de errores de --rechazados, DGH contestó «no se encontraron servicios "
        "seleccionables», y las deja en la hoja A_MANO_EN_DGH del REVISAR con lo que se "
        "digita (DGH-14). Sin esta opción siguen en el archivo y el verificador da ROJO.",
    )
    p.add_argument(
        "--glosas-y-devoluciones",
        default=None,
        metavar="XLSX",
        help="La hoja de control de Cartera (GLOSAS_Y_DEVOLUCIONES_<fecha>.xlsx): su FECHA "
        "RADICACION (la del hospital) y sus DIAS RADICACION VS RECEPCION MANDAN para la "
        "extemporaneidad de las respuestas (CO-04, 13-10-2026). Sin ella se cuenta con la "
        "radicación del portal VCO, que en las facturas viejas o devueltas es la del cargue.",
    )
    p.add_argument(
        "--omitir-facturas",
        default=None,
        help="Archivo de texto con facturas que YA están objetadas en DGH (una por "
        "línea, ej. HUS509457). Se dejan fuera del OBJECIONES — si van, DGH "
        "rechaza el cargue COMPLETO. Los consolidados sí las conservan.",
    )
    p.add_argument(
        "--salida",
        default=None,
        help=f"Carpeta de salida. Def: <carpeta>\\{SALIDA_DEFECTO}",
    )
    p.add_argument("-v", "--verbose", action="store_true", help="Log detallado.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)

    try:
        fecha = datetime.strptime(args.fecha, "%d/%m/%Y")
    except ValueError:
        logger.error(
            "ERROR: --fecha debe ser DD/MM/AAAA (ej: 04/07/2026). Recibido: %s", args.fecha
        )
        return 1

    carpeta = Path(args.carpeta)
    if not carpeta.is_dir():
        logger.error("ERROR: no existe la carpeta %s", carpeta)
        return 1
    salida = Path(args.salida) if args.salida else carpeta / SALIDA_DEFECTO
    salida.mkdir(parents=True, exist_ok=True)

    # Facturas que ya están objetadas en DGH: se dejan fuera del OBJECIONES
    # (DGH rechaza el cargue COMPLETO si va una repetida y no guarda nada).
    omitidas: set[str] = set()
    if args.omitir_facturas:
        p_omit = Path(args.omitir_facturas)
        if not p_omit.is_file():
            logger.error("ERROR: no existe el archivo de --omitir-facturas: %s", p_omit)
            return 1
        with p_omit.open(encoding="utf-8", errors="replace") as fh:
            omitidas = {norm_factura(lin) for lin in fh if lin.strip()}
        logger.info(
            "Se omitirán del OBJECIONES %d facturas ya objetadas en DGH (%s).",
            len(omitidas),
            p_omit.name,
        )

    # La hoja de control de Cartera manda en la extemporaneidad (CO-04).
    control: dict[str, tuple[object, int | None]] = {}
    recepciones: dict[str, object] = {}
    recepcion_paquete = None
    if args.recepcion_paquete:
        try:
            recepcion_paquete = datetime.strptime(args.recepcion_paquete, "%d/%m/%Y").date()
        except ValueError:
            logger.error(
                "ERROR: --recepcion-paquete debe ser DD/MM/AAAA (ej: 09/11/2026). Recibido: %s",
                args.recepcion_paquete,
            )
            return 1
    if args.glosas_y_devoluciones:
        p_ctl = Path(args.glosas_y_devoluciones)
        if not p_ctl.is_file():
            logger.error("ERROR: no existe el archivo de --glosas-y-devoluciones: %s", p_ctl)
            return 1
        control = leer_hoja_control(p_ctl)
        if not control:
            logger.error("ERROR: %s no trae FACTURA y FECHA RADICACION.", p_ctl.name)
            return 1
        recepciones = recepciones_de_la_hoja(p_ctl)
        for linea in resumen_hoja_control(p_ctl.name, control):
            logger.info(linea)
    else:
        logger.warning(
            "OJO: sin --glosas-y-devoluciones la extemporaneidad se cuenta con la radicación "
            "del portal VCO, que en las facturas viejas o devueltas es la del cargue en VCO "
            "(el 09-10 eso dejó en RE9901 lo que era RE9502). Pida la hoja de Cartera."
        )

    lotes = descubrir_lotes(carpeta)
    n_glo = sum(len(v.get(CARPETA_GLOSAS, [])) for v in lotes.values())
    n_det = sum(len(v.get(CARPETA_DETALLES, [])) for v in lotes.values())
    n_fac = sum(len(v.get(CARPETA_FACTURAS, [])) for v in lotes.values())
    con_lotes = any(nombre for nombre in lotes)
    logger.info(
        "Archivos: %d GLOSAS · %d DETALLES · %d FACTURAS · %s",
        n_glo,
        n_det,
        n_fac,
        f"{len(lotes)} lote(s): un OBJECIONES por lote" if con_lotes else "sin lotes",
    )
    if not n_glo or not n_det:
        logger.error("ERROR: faltan archivos en GLOSAS o DETALLES dentro de %s", carpeta)
        return 1
    for nombre, archivos in lotes.items():
        if not archivos.get(CARPETA_GLOSAS) or not archivos.get(CARPETA_DETALLES):
            logger.error(
                "ERROR: el lote '%s' no tiene archivos en GLOSAS o DETALLES. "
                "Los lotes deben estar alineados (mismo LOTE en las 3 carpetas).",
                nombre or "(raíz)",
            )
            return 1

    try:
        # --- Puntos 2 y 3: consolidados + observación final, POR LOTE ----------
        # (DGH solo acepta cargues de máx 300 facturas: cada lote sale aparte.)
        datos: dict[str, dict] = {}
        for nombre, archivos in lotes.items():
            logger.info("\n===== %s =====", nombre or "CONSOLIDANDO (sin lotes)")
            datos[nombre] = consolidar_lote(archivos)

        # --- Punto 4: base DGH filtrada y arreglada ----------------------------
        # Si la base falla (ruta mala, archivo abierto/corrupto) NO se aborta:
        # se avisa y se sigue sin cruce (SLNSERPRO sale del codigo del detalle),
        # para no perder los consolidados ni el OBJECIONES por un problema de ruta.
        cruces = None
        f_serv: list[list] = []
        base_ok = False
        # Los archivos de errores de DGH se leen siempre, haya base o no: las
        # facturas «no seleccionables» salen del OBJECIONES en cualquier caso.
        rechazados: set[tuple[str, str]] = set()
        a_mano: set[str] = set()
        for r_err in args.rechazados or []:
            p_err = Path(r_err.strip().strip('"'))
            if not p_err.is_file():
                raise ValueError(f"No existe el archivo de errores de DGH: {p_err}")
            otros_errores: list[str] = []
            a_mano_este: set[str] = set()
            de_este = leer_rechazados_dgh([p_err], otros_errores, a_mano_este)
            logger.info(
                "Errores de DGH (%s): %d servicio(s) que la cuenta no tiene · %d factura(s) "
                "sin servicios seleccionables.",
                p_err.name,
                len(de_este),
                len(a_mano_este),
            )
            if not de_este and not a_mano_este:
                logger.warning(
                    "  OJO: %s no trae ningún «la cuenta por cobrar no tiene asociado el "
                    "servicio». ¿Es el archivo de errores que devolvió DGH?",
                    p_err.name,
                )
            if a_mano_este:
                logger.warning(
                    "  OJO: DGH contestó «no se encontraron servicios seleccionables» en %d "
                    "factura(s): %s. Ese error no se arregla con otro código (DGH-14). %s",
                    len(a_mano_este),
                    ", ".join(sorted(a_mano_este)[:10]) + (" …" if len(a_mano_este) > 10 else ""),
                    "Por la orden --sacar-no-seleccionables, las que vengan en este cargue "
                    "salen del OBJECIONES y van a la hoja A_MANO_EN_DGH del REVISAR."
                    if args.sacar_no_seleccionables
                    else "Siguen en el OBJECIONES: sacarlas del reintento lo ordena el auditor "
                    "(DGH-01). Si lo ordena, corra otra vez con --sacar-no-seleccionables.",
                )
            if otros_errores:
                logger.warning(
                    "  OJO: %s trae además %d error(es) de DGH de otro tipo, que esta "
                    "opción no corrige (valor, factura ya objetada...). Ejemplo: %s",
                    p_err.name,
                    len(otros_errores),
                    otros_errores[0][:200],
                )
            rechazados |= de_este
            a_mano |= a_mano_este
        if rechazados and not args.servicios:
            logger.warning(
                "  OJO: sin --servicios (la base DGH) no se puede cambiar el código de los "
                "%d servicio(s) que DGH dijo que la cuenta no tiene: pásele la base.",
                len(rechazados),
            )
        if args.servicios:
            # La base pesa 80MB+: se lee UNA sola vez con las facturas de TODOS
            # los lotes; luego cada lote usa el cruce y filtra sus propias filas.
            facturas_trabajadas = {
                norm_factura(s["factura"]) for d in datos.values() for s in d["glosados"]
            }
            try:
                f_serv, cruces = cargar_base_dgh(
                    Path(args.servicios), facturas_trabajadas, rechazados
                )
                base_ok = True
            except ValueError as exc:
                logger.warning(
                    "\nAVISO: no se pudo usar la base DGH -> %s\n"
                    "Se genera TODO igual, pero SLNSERPRO saldra del codigo_servicio "
                    "del detalle (sin cruce DGH). Revisa la ruta del archivo.\n",
                    exc,
                )

        # --- Punto 5 + escritura: un juego de archivos POR LOTE -----------------
        # Cada lote queda en CONSOLIDADOS\LOTE XX\ con su propio OBJECIONES
        # (máx 300 facturas, que es lo que soporta el cargue de DGH). El
        # consecutivo CDCONSEC arranca en 1 dentro de cada archivo.
        resumen: list[dict] = []
        for nombre, d in datos.items():
            resumen.append(
                armar_lote(
                    nombre,
                    d,
                    salida=salida,
                    fecha=fecha,
                    control=control,
                    cruces=cruces,
                    base_ok=base_ok,
                    f_serv=f_serv,
                    omitidas=omitidas,
                    a_mano=a_mano,
                    sacar_no_seleccionables=args.sacar_no_seleccionables,
                    incluir_no_cruzados=args.incluir_no_cruzados,
                    recepciones=recepciones,
                    recepcion_paquete=recepcion_paquete,
                )
            )

    except ValueError as exc:
        logger.error("ERROR: %s", exc)
        return 1

    logger.info("\n===== LISTO =====")
    if not base_ok and args.servicios:
        logger.info("  (SIN base DGH: SLNSERPRO salió del codigo_servicio del detalle)")
    for r in resumen:
        nombre = r["nombre"]
        etiqueta = f"{nombre}\\OBJECIONES {nombre}.xlsx" if nombre else "OBJECIONES.xlsx"
        if r.get("sin_cargue"):
            logger.warning(
                "  %-38s NO HAY ARCHIVO PARA SUBIR: %s · %d glosas",
                etiqueta,
                _sin_cargue_txt(r["a_mano_facturas"], r["facturas_lote"]),
                r["glosas"],
            )
        else:
            logger.info(
                "  %-38s %d filas · %d facturas · %d glosas",
                etiqueta,
                r["filas"],
                r["facturas"],
                r["glosas"],
            )
        detalle = []
        if r.get("a_mano_facturas"):
            detalle.append(
                f"{r['a_mano_facturas']} factura(s) A MANO en DGH ({r['a_mano_filas']} renglones, "
                "hoja A_MANO_EN_DGH): DGH no deja seleccionar sus servicios"
            )
        if r["no_esta"]:
            detalle.append(f"{r['no_esta']} fuera porque no están en DGH")
        if r["sin_cupo"]:
            detalle.append(f"{r['sin_cupo']} fuera por falta de cupo")
        if r.get("solo_no_aceptados"):
            detalle.append(
                f"{r['solo_no_aceptados']} fuera porque DGH no acepta ningún servicio de su factura"
            )
        if r["completados"]:
            detalle.append(f"{r['completados']} COMPLETADOS (confirmar)")
        if r["reubicados"]:
            detalle.append(f"{r['reubicados']} REUBICADOS (confirmar)")
        if r["ajustados"]:
            detalle.append(f"{r['ajustados']} con VALOR_AJUSTADO")
        if r["raros"]:
            detalle.append(f"{r['raros']} código(s) con espacios (mirar en DGH)")
        if r.get("no_aceptados"):
            detalle.append(f"{r['no_aceptados']} código(s) que DGH no acepta (NO_ACEPTADOS_DGH)")
        if detalle:
            logger.info("  %-38s %s", "", " · ".join(detalle))
        if r["verificacion"] is not None:
            logger.info("  %-38s %s", "", r["verificacion"].veredicto())
        elif base_ok and not r.get("sin_cargue"):
            logger.error(
                "  %-38s NO SE VERIFICÓ: falta verificar_objeciones_dgh.py junto al bot", ""
            )
    # CO-04 (13-10-2026): sin la hoja de Cartera las respuestas salen con la
    # radicación del portal VCO, y así el paquete del 09-10 se contestó en VCO
    # con RE9901 cuando todo era RE9502. Se repite al final para que no se pase.
    facturas_paquete = {norm_factura(s["factura"]) for d in datos.values() for s in d["glosados"]}
    if not control:
        logger.error(
            "  OJO: RESPUESTAS SIN LA HOJA DE CARTERA (GLOSAS_Y_DEVOLUCIONES). La "
            "extemporaneidad se contó con la radicación del portal VCO. NO entregue la "
            "planilla de VCO así: pida la hoja del día y vuelva a correr con "
            "--glosas-y-devoluciones (CO-04)."
        )
    else:
        faltan = sorted(facturas_paquete - set(control))
        if faltan:
            logger.warning(
                "  OJO: %d factura(s) del paquete no están en la hoja de Cartera y se "
                "contaron con la radicación del portal VCO: %s",
                len(faltan),
                ", ".join(faltan[:10]) + (" …" if len(faltan) > 10 else ""),
            )
    total_obj = sum(r["filas"] for r in resumen)
    total_fact = sum(r["facturas"] for r in resumen)
    if len(resumen) > 1:
        logger.info(
            "  TOTAL: %d lotes · %d filas · %d facturas (cada OBJECIONES se sube por separado)",
            len(resumen),
            total_obj,
            total_fact,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
