"""Exportador formato DGH (Ronda 35) — estructura EXACTA para cargar al sistema.

El Excel que descarga el coordinador y sube al DGH debe tener exactamente
las 26 columnas en este orden:

  EstadoCxCObjecion
  TipoObjecionTramite
  FacturaCartera.Factura
  FechaDocumento
  Consecutivo
  Observaciones
  EstadoActual
  FacturaCartera.Valor
  FacturaCartera.Fecha
  FacturaCartera.Tercero.Documento
  FacturaCartera.Tercero.NombreCompletoAN
  FechaObjecion
  FacturaCartera.Tercero.NombreCompletoNA
  ListadoConceptos.ConceptoObjecion.Codigo
  ListadoConceptos.Oid
  ListadoConceptos.ConceptoObjecion.Nombre
  ListadoConceptos.ServicioProductoFactura.Codigo
  ListadoConceptos.ServicioProductoFactura.Descripcion
  ListadoConceptos.ValorObjecion
  ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro
  ListadoConceptos.Observaciones
  FECHA DE CARGUE           ← agregadas por HUS
  CODIGO RESPUESTA          ← agregadas por HUS
  VALOR ACEPTADO            ← agregadas por HUS
  OBSERVACION               ← agregadas por HUS

Regla clave: **una fila por CONCEPTO**, no por glosa. Si una glosa
tiene 3 conceptos, son 3 filas en el Excel. Si no hay conceptos
registrados (glosa legacy sin detalle por concepto), emite 1 fila
usando los datos de la glosa principal.

Adicional, la columna OBSERVACION debe contener el DICTAMEN LIMPIO:
sin emojis, sin headers tipo "📋 Tarifa pactada encontrada" ni
"RATIFICADA EPS: U240061 - ... | Observación recepción: ...", solo el
argumento jurídico final.
"""

from __future__ import annotations

import html as _html
import logging
import re
from datetime import date, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.services import nota_del_pie
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.utils.excel_seguro import sanear_celda_excel
from app.utils.html_a_texto import quitar_cuadros_de_trabajo

logger = logging.getLogger(__name__)

# 19-11-2026 — decisión de Yesid del 19-11 («Los dos (Recomendado)»). Un escrito
# que trae instrucciones del motor no va en el Excel para DGH. En el lote del
# Dispensario del 19-11, nueve respuestas llegaron al DGH con «EL CONTRATO Y LA
# TARIFA SE DECLARAN NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)». El motor las
# dejaba NO LISTO con el recuadro «⛔ EL ESCRITO TRAE INSTRUCCIONES DEL MOTOR»,
# pero este Excel les quitaba el recuadro (`quitar_cuadros_de_trabajo`) y las
# exportaba igual, sin ningún aviso. Ahora esa glosa queda por fuera, con todos
# sus renglones, y la descarga dice cuántas y de qué facturas. El criterio es el
# mismo del recuadro: `glosa_service.anotaciones_del_prompt`.
ENCABEZADO_CON_INSTRUCCIONES = "X-Glosas-Con-Instrucciones"
ENCABEZADO_FACTURAS_CON_INSTRUCCIONES = "X-Facturas-Con-Instrucciones"

# 09-12-2026 — P-50 (G-73; Yesid: «E: de acuerdo con la propuesta de cada una»).
# Queda: «Cada concepto con su propio aceptado. Es lo que pide el DGH por renglón».
# Cuando los conceptos de una glosa no tienen respuesta propia, cada renglón repetía
# lo aceptado de TODA la glosa, y el DGH lo sumaba tantas veces como renglones.
# Ahora: si no se aceptó nada, cada renglón va en $ 0; si se aceptó todo, cada uno
# con su valor objetado. Si se aceptó una parte de la glosa entera, no hay de dónde
# saber cuánto le toca a cada concepto, y repartirlo sería inventar (y es plata):
# esa glosa no va en el archivo, y la descarga dice de qué facturas son, para
# contestar cada concepto con su aceptado en «Analizar» (PN-82). Van en `fuera`
# con este motivo, para que no se cuenten como «instrucciones del motor».
MOTIVO_ACEPTADO_SIN_REPARTIR = "aceptado_sin_repartir"
ENCABEZADO_ACEPTADO_SIN_REPARTIR = "X-Glosas-Aceptado-Sin-Repartir"
ENCABEZADO_FACTURAS_ACEPTADO_SIN_REPARTIR = "X-Facturas-Aceptado-Sin-Repartir"


def instrucciones_del_motor(observacion: str, textos_del_caso: str = "") -> list[str]:
    """Las instrucciones del motor que quedaron en el texto que va al DGH.

    Las mismas que dejan el escrito NO LISTO en el motor
    (`glosa_service.anotaciones_del_prompt`). `textos_del_caso` son la glosa de
    la entidad y sus conceptos: un corchete que viene de ahí no cuenta.
    """
    from app.services.glosa_service import anotaciones_del_prompt

    return anotaciones_del_prompt(observacion or "", textos_del_caso or "")


try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    EXCEL_OK = True
except Exception:
    EXCEL_OK = False


COLUMNAS_DGH = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "FacturaCartera.Factura",
    "FechaDocumento",
    "Consecutivo",
    "Observaciones",
    "EstadoActual",
    "FacturaCartera.Valor",
    "FacturaCartera.Fecha",
    "FacturaCartera.Tercero.Documento",
    "FacturaCartera.Tercero.NombreCompletoAN",
    "FechaObjecion",
    "FacturaCartera.Tercero.NombreCompletoNA",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
    "FECHA DE CARGUE",
    "CODIGO RESPUESTA",
    "VALOR ACEPTADO",
    "OBSERVACION",
]


# ─── Limpieza del dictamen para la columna OBSERVACION ────────────────────

# Removemos emojis (rango BMP común + suplementario para pictogramas)
_EMOJI_RE = re.compile(
    "["
    "\U0001f300-\U0001f6ff"  # pictogramas, transporte, símbolos
    "\U0001f900-\U0001f9ff"  # símbolos y pictogramas suplementarios
    "\U0001fa00-\U0001faff"
    "☀-➿"  # símbolos varios
    "✀-➿"  # dingbats
    "\U0001f000-\U0001f2ff"
    "←-⇿"  # flechas
    "⬀-⯿"  # flechas suplementarias
    "]+",
    flags=re.UNICODE,
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")

# Marcadores donde empieza el ARGUMENTO jurídico real (ignorar todo lo anterior)
_INICIO_ARGUMENTO = re.compile(r"ARGUMENTACI[ÓO]N\s+JUR[ÍI]DICA\s*", re.IGNORECASE)

# Marcadores donde termina el argumento (lo siguiente es decoración/footer)...
_FIN_ARGUMENTO = re.compile(
    r"(RELACI[ÓO]N\s+DE\s+SOPORTES\s+APORTADOS|"
    r"#\s*Documento\s+Marco\s+legal|" + nota_del_pie.PATRON_INICIO + r")",
    # La nota del pie, con IA o sin ella (10-11-2026, app/services/nota_del_pie.py).
    re.IGNORECASE,
)
# ...hasta donde empieza la sección de otro código (13-10-2026, batería
# 9c39ebc3, N24). En un dictamen de varios códigos, `analizar` pega las
# secciones de las demás causales DESPUÉS de la tabla de soportes y de la nota
# del pie del principal (`multi_codigo._wrap_seccion_html`: «═══ RESPUESTA AL
# CÓDIGO …» y «ARGUMENTACIÓN JURÍDICA — CÓDIGO …»). Cortar todo lo que seguía
# dejaba esas causales sin respuesta en DGH. Es el mismo límite de la tabla que
# usa el revisor de citas (`citation_verifier._FIN_DE_LA_TABLA_DE_SOPORTES`).
_INICIO_DE_OTRA_SECCION = re.compile(r"═══|ARGUMENTACI[ÓO]N\s+JUR[ÍI]DICA", re.IGNORECASE)


# El rótulo de la sección de otro código («═══ RESPUESTA AL CÓDIGO SO0801 —
# SOPORTES ═══ ARGUMENTACIÓN JURÍDICA — CÓDIGO SO0801») es para la pantalla: a
# DGH llegaba tal cual, con los «═», desde que esas secciones dejaron de
# perderse (revisión en contra del 13-10, R4-06). Queda «CÓDIGO SO0801:», para
# que se sepa a qué causal contesta lo que sigue.
_ROTULO_DE_OTRA_SECCION = re.compile(
    r"═+\s*RESPUESTA\s+AL\s+C[ÓO]DIGO\s+(?P<codigo>[A-Z]{2}\d{2,4})[^═]*═+\s*"
    r"(?:ARGUMENTACI[ÓO]N\s+JUR[ÍI]DICA\s*(?:[—–-]\s*C[ÓO]DIGO\s+[A-Z]{2}\d{2,4})?\s*)?",
    re.IGNORECASE,
)


def _sin_la_tabla_ni_el_pie(txt: str) -> str:
    """Quita la relación de soportes y la nota del pie, sin las secciones de otro código."""
    partes: list[str] = []
    i = 0
    while True:
        m = _FIN_ARGUMENTO.search(txt, i)
        if not m:
            partes.append(txt[i:])
            break
        partes.append(txt[i : m.start()])
        siguiente = _INICIO_DE_OTRA_SECCION.search(txt, m.end())
        if not siguiente:
            break
        i = siguiente.start()
    return " ".join(partes)


# Headers que debemos ELIMINAR del inicio del dictamen (no son argumento)
_HEADERS_BASURA = (
    re.compile(
        r"^\s*RATIFICADA\s+EPS:.*?Observaci[óo]n\s+recepci[óo]n:\s*", re.IGNORECASE | re.DOTALL
    ),
    re.compile(
        r"^\s*GLOSA\s+EXTEMPOR[AÁ]NEA\s*[—-]\s*\d+\s+D[IÍ]AS\s+H[AÁ]BILES\s*", re.IGNORECASE
    ),
    re.compile(r"^\s*RESPUESTA\s+A\s+GLOSA\s+RATIFICADA\s*", re.IGNORECASE),
    # Banner "Tarifa pactada encontrada..." completo
    re.compile(
        r"Tarifa\s+pactada\s+encontrada\s+en\s+el\s+contrato.*?(?=ESE\s+HUS|DE\s+CONFORMIDAD|$)",
        re.IGNORECASE | re.DOTALL,
    ),
    # "EPS: ... | Factura: ... | Observación recepción: ..." (sin prefijo RATIFICADA)
    re.compile(
        r"^\s*EPS:\s*.*?\|\s*Factura:\s*.*?\|\s*Observaci[óo]n\s+recepci[óo]n:\s*",
        re.IGNORECASE | re.DOTALL,
    ),
    # Línea tipo "CUPS: 890750 EPS: ... Contrato: ..."
    re.compile(
        r"CUPS:\s*\S+\s+EPS:\s*[^|]*?\s+Contrato:\s*\S+.*?(?=ESE\s+HUS|DE\s+CONFORMIDAD|$)",
        re.IGNORECASE | re.DOTALL,
    ),
    # Tabla encabezado "CÓDIGO GLOSA VALOR OBJETADO CÓDIGO RESPUESTA TA0201 $ N RE9901"
    re.compile(
        r"C[ÓO]DIGO\s+GLOSA\s+VALOR\s+OBJETADO\s+C[ÓO]DIGO\s+RESPUESTA\s+\S+\s+\$\s*[\d\.,]+\s+RE\d+",
        re.IGNORECASE,
    ),
    # Banner "GLOSA RATIFICADA - SE MANTIENE RESPUESTA INICIAL, SE SOLICITA CONCILIACIÓN"
    re.compile(
        r"GLOSA\s+RATIFICADA\s*[-–]\s*SE\s+MANTIENE\s+RESPUESTA\s+INICIAL.*?CONCILIACI[ÓO]N",
        re.IGNORECASE,
    ),
    # Meta "N° Factura: HUS000... [EPS] RATIFICADA"
    # (La nota del pie y la relación de soportes se quitaban aquí con un «.*»
    # hasta el final del texto, que se llevaba las secciones de las demás
    # causales; ahora las quita `_sin_la_tabla_ni_el_pie`. 13-10-2026.)
    re.compile(r"N[°º]\s*Factura:\s*\S+\s+.*?\s+RATIFICADA", re.IGNORECASE),
    # Título "ARGUMENTACIÓN JURÍDICA" suelto
    re.compile(r"ARGUMENTACI[ÓO]N\s+JUR[ÍI]DICA\s*(?=[A-Z])", re.IGNORECASE),
)


# Para extraer descripción de servicio desde observacion_eps
# Patrón típico: "CUPS 881434H - PERFIL BIOFISICO - Valor objetado"
_DESCRIPCION_SERVICIO_RE = re.compile(
    r"CUPS\s+[\w\-]+\s*-\s*(.+?)\s*-\s*Valor\s+objetado",
    re.IGNORECASE | re.DOTALL,
)


def extraer_descripcion_servicio(obs: str) -> str:
    """Ronda 39 fix: si el ConceptoGlosaRecord no tiene `cups_descripcion`
    pero la observación sí contiene 'CUPS NNN - NOMBRE SERVICIO - Valor objetado',
    extraer el nombre del servicio."""
    if not obs:
        return ""
    m = _DESCRIPCION_SERVICIO_RE.search(str(obs))
    if not m:
        return ""
    desc = m.group(1).strip()
    # Sacar saltos de línea internos
    desc = re.sub(r"\s+", " ", desc)
    # Limit razonable
    return desc[:300]


def _strip_html(s: str) -> str:
    if not s:
        return ""
    txt = _HTML_TAG_RE.sub(" ", str(s))
    txt = _html.unescape(txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def limpiar_dictamen_para_dgh(dictamen_html: str, glosa: GlosaRecord) -> str:
    """Devuelve el texto del dictamen sin emojis ni headers de debug,
    listo para la columna OBSERVACION del Excel DGH."""
    if not dictamen_html:
        return ""

    modelo = (getattr(glosa, "modelo_ia", "") or "").lower()

    # Atajo: si es texto fijo, devolver el canónico sin adornos
    if "texto_fijo/ratificada" in modelo:
        try:
            from app.services.glosa_service import TEXTO_RATIFICADA

            return TEXTO_RATIFICADA
        except Exception as e_fijo:
            # Antes se callaba (28-11-2026): a DGH iba el escrito convertido, sin decirlo.
            logger.warning(
                f"[DGH] Glosa {getattr(glosa, 'id', '?')}: no pude usar el texto fijo de "
                f"ratificada ({e_fijo}); va el escrito convertido."
            )
    if "texto_fijo/extemporanea" in modelo:
        try:
            from app.services.glosa_service import generar_texto_extemporanea

            dias = int(getattr(glosa, "dias_radicacion_dgh", 0) or 0)
            if dias <= 0:
                dias = 21
            return generar_texto_extemporanea(dias)
        except Exception as e_fijo:
            # Antes se callaba (28-11-2026).
            logger.warning(
                f"[DGH] Glosa {getattr(glosa, 'id', '?')}: no pude usar el texto fijo de "
                f"extemporánea ({e_fijo}); va el escrito convertido."
            )

    # Caso general: HTML → texto + quitar emojis + quitar headers de debug.
    # 13-10-2026: primero se quitan los recuadros que son para el auditor, como
    # en el PDF y el Excel radicables. Sin expediente llegaba a DGH «RELACIÓN
    # DE SOPORTES — POR VERIFICAR… Antes de radicarlo, anexe la relación real
    # de lo aportado», y con las secciones de otro código ya no cortadas,
    # también llegarían «REVISAR ESTE BLOQUE — escalado por Quality Gate» y
    # «Los códigos … no pudieron procesarse automáticamente».
    txt = _strip_html(quitar_cuadros_de_trabajo(dictamen_html))
    txt = _EMOJI_RE.sub("", txt)

    # Estrategia 1: si existe marcador 'ARGUMENTACIÓN JURÍDICA', cortar desde ahí
    m_inicio = _INICIO_ARGUMENTO.search(txt)
    if m_inicio:
        txt = txt[m_inicio.end() :]
    # Estrategia 2: quitar 'RELACIÓN DE SOPORTES APORTADOS' y 'Nota: Generado...',
    # cada una hasta la sección del código siguiente (si hay).
    txt = _sin_la_tabla_ni_el_pie(txt)
    txt = _ROTULO_DE_OTRA_SECCION.sub(lambda m: f" CÓDIGO {m.group('codigo').upper()}: ", txt)

    # Remover headers sueltos residuales
    for rx in _HEADERS_BASURA:
        txt = rx.sub("", txt)
    txt = re.sub(r"\s{2,}", " ", txt).strip()
    # Algunas respuestas tienen un pipe delimiter · residual
    txt = re.sub(r"^\s*[·\|]\s*", "", txt).strip()
    return txt


def glosa_para_limpiar(escrito: Any, libro: Any) -> Any:
    """La glosa con que se limpia el escrito de un renglón (`limpiar_dictamen_para_dgh`).

    01-12-2026. El escrito de un concepto contestado en «Analizar» (PN-82) se limpia con la
    glosa que lo contestó, no con la del libro: si la del libro entró como ratificada, su
    texto fijo tapaba la respuesta del concepto. `escrito` es un
    `respuesta_del_concepto.EscritoDelRenglon`.

    El texto fijo de la extemporánea se vuelve a escribir con los días de la glosa: si la
    que contesta no los tiene, van los del libro; si tampoco, se limpia el escrito tal
    cual, para no poner unos días de relleno."""
    g = getattr(escrito, "glosa", None) or libro
    modelo = str(getattr(g, "modelo_ia", "") or "")
    dias = int(
        getattr(g, "dias_radicacion_dgh", 0) or getattr(libro, "dias_radicacion_dgh", 0) or 0
    )
    if "texto_fijo/extemporanea" in modelo.lower() and dias <= 0:
        modelo = ""
    return SimpleNamespace(id=getattr(g, "id", None), modelo_ia=modelo, dias_radicacion_dgh=dias)


# ─── Resolución del tercero (EPS) ─────────────────────────────────────────


def resolver_tercero(glosa: GlosaRecord) -> tuple[str, str, str]:
    """Retorna (NombreCompletoAN, NombreCompletoNA, Documento).

    Prioridad para NombreCompletoAN (con prefijo de código interno):
      1. eps_codigo + ' - ' + tercero_nombre (si ambos existen)
      2. eps (nombre institucional)
      3. tercero_nombre solo
      4. 'SIN DEFINIR' como último recurso

    Prioridad para NombreCompletoNA (corto sin prefijo):
      1. tercero_nombre (ya limpio)
      2. eps sin el prefijo de código si lo tiene
      3. 'SIN DEFINIR'
    """
    eps = (getattr(glosa, "eps", "") or "").strip()
    eps_codigo = (getattr(glosa, "eps_codigo", "") or "").strip()
    tercero_nombre = (getattr(glosa, "tercero_nombre", "") or "").strip()
    tercero_nit = (getattr(glosa, "tercero_nit", "") or "").strip()

    # Quitar prefijo tipo "U220181 - " de eps si lo trae
    eps_sin_prefijo = eps
    m = re.match(r"^\s*([A-Z]\d{6,})\s*[-–]\s*(.+)$", eps)
    if m:
        eps_sin_prefijo = m.group(2).strip()
        if not eps_codigo:
            eps_codigo = m.group(1).strip()

    # NombreCompletoAN
    if eps_codigo and tercero_nombre:
        nombre_an = f"{eps_codigo} - {tercero_nombre}"
    elif eps_codigo and eps_sin_prefijo:
        nombre_an = f"{eps_codigo} - {eps_sin_prefijo}"
    elif eps and eps.upper() not in ("OTRA / SIN DEFINIR", "OTRA", "SIN DEFINIR", ""):
        nombre_an = eps
    elif tercero_nombre:
        nombre_an = tercero_nombre
    else:
        nombre_an = "SIN DEFINIR"

    # NombreCompletoNA
    if tercero_nombre:
        nombre_na = tercero_nombre
    elif eps_sin_prefijo and eps_sin_prefijo.upper() not in ("OTRA / SIN DEFINIR", "SIN DEFINIR"):
        nombre_na = eps_sin_prefijo
    else:
        nombre_na = "SIN DEFINIR"

    return nombre_an, nombre_na, tercero_nit


# ─── Clasificadores derivados ─────────────────────────────────────────────


def estado_cxc_objecion(glosa: GlosaRecord) -> str:
    """Glosa_Inicial / Glosa_Ratificada / Glosa_Total (usado por DGH)."""
    est = (getattr(glosa, "estado", "") or "").upper()
    wf = (getattr(glosa, "workflow_state", "") or "").upper()
    etapa = (getattr(glosa, "etapa", "") or "").upper()
    tipo_exc = (getattr(glosa, "tipo_glosa_excel", "") or "").upper()

    if "RATIF" in est or "RATIF" in wf or "RATIF" in etapa or tipo_exc == "R":
        return "Glosa_Ratificada"
    if tipo_exc == "I" or "INICIAL" in etapa:
        return "Glosa_Inicial"
    if "TOTAL" in tipo_exc or "DEVOL" in tipo_exc:
        return "Glosa_Total"
    # Default conservador: Inicial
    return "Glosa_Inicial"


def tipo_objecion_tramite(codigo_glosa: str) -> str:
    """Administrativo / Clínico según el prefijo del código DGH."""
    if not codigo_glosa:
        return "Administrativo"
    pref = codigo_glosa[:2].upper()
    # Prefijos clínicos (manual único de glosas 2284/2023)
    if pref in ("CL", "PE"):  # CL = Calidad clínica, PE = Pertinencia
        return "Clínico"
    return "Administrativo"


def codigo_respuesta_efectivo(
    glosa: GlosaRecord, concepto: Optional[ConceptoGlosaRecord] = None
) -> str:
    """Código RE9XXX de la respuesta. Si no lo tenemos, inferimos del flujo.

    Para RATIFICADAS el código canónico es RE9901 (no acepta ratificación).
    Para iniciales con dictamen de defensa, RE9901.
    Para aceptación total → RE9702. Para parcial → RE9801. Para devolución
    justificada → RE9502. Para glosa injustificada → RE9602.
    """
    c = (getattr(glosa, "codigo_respuesta", "") or "").strip().upper()
    if c:
        return c
    # 12-11-2026: la importación de la recepción escribe el texto fijo de la
    # extemporánea y no guarda el código. En el PC había 1.919 así, y este
    # Excel les ponía RE9901. La extemporánea va con RE9502 (CO-04), y eso se
    # lee del propio escrito. De cualquier otro escrito no se saca código: lo
    # que va aquí sin código guardado sigue siendo RE9901 (DGH-18, P-07).
    from app.services.codigo_de_respuesta import del_texto_fijo

    del_escrito = del_texto_fijo(getattr(glosa, "dictamen", None))
    if del_escrito:
        return del_escrito
    modelo = (getattr(glosa, "modelo_ia", "") or "").lower()
    if "texto_fijo/ratificada" in modelo:
        return "RE9901"
    if "texto_fijo/extemporanea" in modelo:
        return "RE9502"  # glosa extemporánea → RE9502 (CO-04); RE9501 es de devolución
    # Default defensa
    return "RE9901"


# ─── Formateadores ────────────────────────────────────────────────────────


def _fmt_fecha(dt) -> str:
    """Devuelve DD/MM/AAAA en formato español."""
    if not dt:
        return ""
    if isinstance(dt, str):
        # Intentar parsear ISO
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except Exception:
            return dt
    try:
        return dt.strftime("%d/%m/%Y")
    except Exception:
        return str(dt)


def _fmt_fecha_hora(dt) -> str:
    if not dt:
        return ""
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except Exception:
            return dt
    try:
        return dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(dt)


# ─── Generación del Excel ─────────────────────────────────────────────────


def respondidas_entre(desde: date, hasta: date):
    """Condición de la consulta: la glosa se respondió entre esos días de Bogotá, los
    dos incluidos. Cuenta que su escrito se haya guardado ese día
    (`dictamen_generado_en`) o que uno de sus conceptos haya recibido su respuesta
    ese día (`ConceptoGlosaRecord.respondido_en`, PN-82).

    01-12-2026: el «Formato DGH» sin fechas bajaba todo lo respondido desde siempre,
    y Yesid lo necesitaba «con la respuesta al día de hoy» para el masivo del Ing.
    Las fechas de «Historial» son las del día en que la glosa entró al motor; esta es
    la del día en que se respondió."""
    from sqlalchemy import and_, or_, select

    from app.repositories.glosa_repository import _inicio_del_dia_en_utc

    if desde > hasta:
        desde, hasta = hasta, desde
    a = _inicio_del_dia_en_utc(desde)
    b = _inicio_del_dia_en_utc(hasta + timedelta(days=1))
    return or_(
        and_(GlosaRecord.dictamen_generado_en >= a, GlosaRecord.dictamen_generado_en < b),
        GlosaRecord.id.in_(
            select(ConceptoGlosaRecord.glosa_id).where(
                ConceptoGlosaRecord.respondido_en >= a, ConceptoGlosaRecord.respondido_en < b
            )
        ),
    )


def motivos_de_no_listo(glosa) -> list[str]:
    """Por qué el motor dejó NO LISTO el escrito de hoy de la glosa, o [] si no lo
    está (P-98). Va en `fuera`, como las instrucciones del motor."""
    from app.services import veredicto_guardado

    leido = veredicto_guardado.leer(glosa)
    if leido.get("estado") != veredicto_guardado.NO_LISTO:
        return []
    motivos = [str(m).strip() for m in (leido.get("motivos") or []) if str(m).strip()]
    return [f"El motor la dejó NO LISTO: {m}" for m in motivos] or ["El motor la dejó NO LISTO."]


def generar_filas_dgh(
    db: Session,
    glosas: list[GlosaRecord],
    fecha_cargue: Optional[datetime] = None,
    fuera: Optional[list[dict]] = None,
    sin_oid: Optional[list[dict]] = None,
) -> list[dict]:
    """Arma las filas (una por concepto) listas para escribir al Excel.

    Una glosa cuyo texto trae instrucciones del motor no va (19-11-2026): si se
    pasa `fuera`, ahí se anota `{"factura", "glosa_id", "marcas"}` de cada una.

    01-12-2026 (el Excel del 01-12, HUS0000577180): cada concepto contestado en
    «Analizar» (PN-82) lleva su escrito, su código y lo aceptado, como el PDF radicable
    y el robot de los portales (`respuesta_del_concepto.escritos_de_los_renglones`).
    Antes llevaba el código y lo aceptado de la glosa entera: el CL0701 decía «ESE HUS
    ACEPTA GLOSA $ 12.940» con RE9901 y $ 0. Si se pasa `sin_oid`, ahí se anota
    `{"factura", "glosa_id"}` de cada glosa que va con un renglón sin el Oid de DGH, que
    DGH no puede cargar (CO-26). Ese renglón sigue en el archivo.
    """
    from app.services.respuesta_del_concepto import escritos_de_los_renglones

    if fecha_cargue is None:
        fecha_cargue = datetime.now()
    fcargue = _fmt_fecha(fecha_cargue)

    # Precargar todos los conceptos de estas glosas en una query
    ids = [g.id for g in glosas if g.id]
    conceptos_por_glosa: dict[int, list[ConceptoGlosaRecord]] = {}
    if ids:
        todos = (
            db.query(ConceptoGlosaRecord)
            .filter(ConceptoGlosaRecord.glosa_id.in_(ids))
            .order_by(ConceptoGlosaRecord.id)
            .all()
        )
        for c in todos:
            conceptos_por_glosa.setdefault(c.glosa_id, []).append(c)
    # La glosa que contestó cada concepto en «Analizar» (PN-82), la más nueva, como
    # `respuesta_del_concepto.copias_de`: de a 500, en pocas consultas.
    ids_conceptos = [c.id for lista in conceptos_por_glosa.values() for c in lista]
    copias: dict[int, GlosaRecord] = {}
    for i in range(0, len(ids_conceptos), 500):
        for copia in (
            db.query(GlosaRecord)
            .filter(GlosaRecord.responde_concepto_id.in_(ids_conceptos[i : i + 500]))
            .order_by(GlosaRecord.id.asc())
        ):
            copias[copia.responde_concepto_id] = copia

    filas = []
    for g in glosas:
        nombre_an, nombre_na, nit = resolver_tercero(g)
        estado_cxc = estado_cxc_objecion(g)
        # 01-12-2026: el «Formato DGH» se quedaba pensando y no sacaba nada. Cada
        # concepto sin escrito propio usa el de la glosa, y se limpiaba una vez por
        # concepto: en una factura de 1.328 conceptos (la HUS0000566818), el mismo
        # texto 1.328 veces. Ahora cada texto se limpia una vez por glosa. La
        # limpieza solo depende del texto y de la glosa con que se limpia.
        limpios: dict[tuple, str] = {}

        def _limpio(html: str, con: Any = None) -> str:
            glosa_de = con if con is not None else g
            llave = (
                getattr(glosa_de, "id", None),
                getattr(glosa_de, "modelo_ia", None),
                getattr(glosa_de, "dias_radicacion_dgh", None),
                html,
            )
            if llave not in limpios:
                limpios[llave] = limpiar_dictamen_para_dgh(html, glosa_de)
            return limpios[llave]

        observacion_limpia = _limpio(g.dictamen or "")
        codigo_resp = codigo_respuesta_efectivo(g)
        valor_aceptado = float(g.valor_aceptado or 0.0)
        fecha_doc = _fmt_fecha(g.fecha_documento_dgh or g.creado_en)
        fecha_fact = _fmt_fecha_hora(g.fecha_radicacion_factura or g.creado_en)
        fecha_obj = _fmt_fecha(g.fecha_objecion_eps or g.fecha_recepcion or g.creado_en)
        factura = (g.factura or "").strip()
        consec = (g.consecutivo_dgh or "").strip()
        valor_factura = float(g.valor_factura or 0.0)

        conceptos = conceptos_por_glosa.get(g.id, [])
        escrito_de = (
            {e.concepto.id: e for e in escritos_de_los_renglones(g, conceptos, copias)}
            if conceptos
            else {}
        )

        def _del_concepto(c: ConceptoGlosaRecord) -> tuple[str, str, float]:
            """(OBSERVACION, CODIGO RESPUESTA, VALOR ACEPTADO) del renglón del concepto."""
            e = escrito_de.get(c.id)
            if e is not None and not e.de_la_factura:
                if e.html:
                    obs = _limpio(e.html, glosa_para_limpiar(e, g))
                else:  # sin respuesta propia: como antes, el escrito de la glosa
                    obs = _limpio(c.dictamen_html or g.dictamen or "")
                return obs, (e.codigo or codigo_resp), float(e.aceptado or 0.0)
            html = (e.html if e is not None else "") or c.dictamen_html or g.dictamen or ""
            return _limpio(html), codigo_resp, valor_aceptado

        renglones = [_del_concepto(c) for c in conceptos]
        # Lo que irá en OBSERVACION, renglón por renglón, y si trae instrucciones.
        obs_conceptos = [obs for obs, _, _ in renglones]
        textos_del_caso = "\n".join(
            [g.texto_glosa_original or "", g.observacion_eps or ""]
            + [c.observacion_eps or "" for c in conceptos]
        )
        marcas: list[str] = []
        # Cada texto distinto se revisa una vez: el mismo texto da las mismas marcas.
        for obs in dict.fromkeys(obs_conceptos or [observacion_limpia]):
            for m in instrucciones_del_motor(obs, textos_del_caso):
                if m not in marcas:
                    marcas.append(m)
        # P-98 (Yesid, 09-12-2026, G-73: «R: de acuerdo con las 54»): la glosa que el
        # motor dejó NO LISTO tampoco va, con el motivo que sea, como en el radicable
        # (PN-74). Antes salía con su código y su plata tal como estaba, por ejemplo
        # una partición por dosis sin confirmar. El veredicto de un escrito que cambió
        # después de calificarlo no cuenta: ese ya no es el escrito de hoy.
        if not marcas:
            marcas = motivos_de_no_listo(g)
        if marcas:
            logger.warning(
                f"[DGH] {factura or g.id}: el escrito trae instrucciones del motor "
                f"{marcas[:3]}; no va en el Excel para DGH."
            )
            if fuera is not None:
                fuera.append({"factura": factura, "glosa_id": g.id, "marcas": marcas})
            continue

        # P-50 (09-12-2026): lo aceptado de la glosa entera, en los renglones que no
        # tienen respuesta propia, va repartido solo cuando no hay nada que adivinar.
        if len(conceptos) > 1 and valor_aceptado > 0:

            def _usa_lo_de_la_glosa(c: ConceptoGlosaRecord) -> bool:
                e = escrito_de.get(c.id)
                return not (e is not None and not e.de_la_factura)

            de_la_glosa = [i for i, c in enumerate(conceptos) if _usa_lo_de_la_glosa(c)]
            objetado_de_esos = sum(float(conceptos[i].valor_objetado or 0.0) for i in de_la_glosa)
            if de_la_glosa and abs(valor_aceptado - objetado_de_esos) <= 1.0:
                # Se aceptó todo lo de esos conceptos: cada uno con su objetado.
                for i in de_la_glosa:
                    obs_i, codigo_i, _ = renglones[i]
                    renglones[i] = (obs_i, codigo_i, float(conceptos[i].valor_objetado or 0.0))
            elif de_la_glosa:
                logger.warning(
                    f"[DGH] {factura or g.id}: aceptó $ {valor_aceptado:,.0f} de la glosa "
                    f"entera en {len(de_la_glosa)} conceptos sin respuesta propia; no va "
                    "(P-50: no hay de dónde repartirlo)."
                )
                if fuera is not None:
                    fuera.append(
                        {
                            "factura": factura,
                            "glosa_id": g.id,
                            "marcas": [],
                            "motivo": MOTIVO_ACEPTADO_SIN_REPARTIR,
                        }
                    )
                continue

        if sin_oid is not None and (
            not conceptos or any(not str(c.oid_dgh or "").strip() for c in conceptos)
        ):
            sin_oid.append({"factura": factura, "glosa_id": g.id})

        if not conceptos:
            # Fallback: 1 fila con los datos de la glosa misma
            # Ronda 42: también aplicar extracción de descripción de servicio
            desc_fallback = (g.servicio_descripcion or "").strip()
            if not desc_fallback:
                desc_fallback = extraer_descripcion_servicio(
                    g.texto_glosa_original or g.observacion_eps or ""
                )
            fila = {
                "EstadoCxCObjecion": estado_cxc,
                "TipoObjecionTramite": tipo_objecion_tramite(g.codigo_glosa or ""),
                "FacturaCartera.Factura": factura,
                "FechaDocumento": fecha_doc,
                "Consecutivo": consec,
                "Observaciones": "",
                "EstadoActual": "Confirmado",
                "FacturaCartera.Valor": valor_factura,
                "FacturaCartera.Fecha": fecha_fact,
                "FacturaCartera.Tercero.Documento": nit,
                "FacturaCartera.Tercero.NombreCompletoAN": nombre_an,
                "FechaObjecion": fecha_obj,
                "FacturaCartera.Tercero.NombreCompletoNA": nombre_na,
                "ListadoConceptos.ConceptoObjecion.Codigo": g.codigo_glosa or "",
                "ListadoConceptos.Oid": "",
                "ListadoConceptos.ConceptoObjecion.Nombre": g.concepto_glosa or "",
                "ListadoConceptos.ServicioProductoFactura.Codigo": g.cups_servicio or "",
                "ListadoConceptos.ServicioProductoFactura.Descripcion": desc_fallback,
                "ListadoConceptos.ValorObjecion": float(g.valor_objetado or 0.0),
                "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro": "",
                "ListadoConceptos.Observaciones": g.texto_glosa_original or g.observacion_eps or "",
                "FECHA DE CARGUE": fcargue,
                "CODIGO RESPUESTA": codigo_resp,
                "VALOR ACEPTADO": valor_aceptado,
                "OBSERVACION": observacion_limpia,
            }
            filas.append(fila)
            continue

        # Una fila por concepto (formato canónico DGH)
        for c, (obs_c, codigo_c, aceptado_c) in zip(conceptos, renglones):
            # Ronda 39: fallback para descripción del servicio
            desc_servicio = (c.cups_descripcion or "").strip()
            if not desc_servicio:
                desc_servicio = extraer_descripcion_servicio(c.observacion_eps or "")
            if not desc_servicio:
                # Último fallback: intentar desde el nombre_glosa del concepto
                desc_servicio = extraer_descripcion_servicio(g.texto_glosa_original or "")

            fila = {
                "EstadoCxCObjecion": estado_cxc,
                "TipoObjecionTramite": tipo_objecion_tramite(
                    c.codigo_glosa or g.codigo_glosa or ""
                ),
                "FacturaCartera.Factura": factura,
                "FechaDocumento": fecha_doc,
                "Consecutivo": consec,
                "Observaciones": "",
                "EstadoActual": "Confirmado",
                "FacturaCartera.Valor": valor_factura,
                "FacturaCartera.Fecha": fecha_fact,
                "FacturaCartera.Tercero.Documento": nit,
                "FacturaCartera.Tercero.NombreCompletoAN": nombre_an,
                "FechaObjecion": fecha_obj,
                "FacturaCartera.Tercero.NombreCompletoNA": nombre_na,
                "ListadoConceptos.ConceptoObjecion.Codigo": (
                    getattr(c, "codigo_syscafe", None) or c.codigo_glosa or ""
                ),
                "ListadoConceptos.Oid": c.oid_dgh or "",
                "ListadoConceptos.ConceptoObjecion.Nombre": c.nombre_glosa or "",
                "ListadoConceptos.ServicioProductoFactura.Codigo": c.cups_codigo or "",
                "ListadoConceptos.ServicioProductoFactura.Descripcion": desc_servicio,
                "ListadoConceptos.ValorObjecion": float(c.valor_objetado or 0.0),
                "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro": c.centro_costo
                or "",
                "ListadoConceptos.Observaciones": c.observacion_eps or "",
                "FECHA DE CARGUE": fcargue,
                "CODIGO RESPUESTA": codigo_c,
                "VALOR ACEPTADO": aceptado_c,
                "OBSERVACION": obs_c,
            }
            filas.append(fila)

    return filas


def generar_excel_dgh(
    db: Session,
    glosas: list[GlosaRecord],
    fecha_cargue: Optional[datetime] = None,
    fuera: Optional[list[dict]] = None,
    sin_oid: Optional[list[dict]] = None,
    aceptadas: Optional[list[GlosaRecord]] = None,
) -> BytesIO:
    """Construye el Excel con exactamente las 26 columnas DGH.

    `fuera` recibe las glosas que no van porque su texto trae instrucciones del
    motor, y `sin_oid` las que van con un renglón sin el Oid de DGH (ver
    `generar_filas_dgh`).

    `aceptadas` (P-83, 09-12-2026): las ACEPTADAS y PARCIALMENTE_ACEPTADAS van en
    la hoja «ACEPTADAS», con las mismas columnas, su código y su valor aceptado,
    para que no se pierdan y no se mezclen con lo defendido.
    """
    if not EXCEL_OK:
        raise ImportError("openpyxl no instalado")

    wb = Workbook()
    ws = wb.active
    ws.title = "Glosas_DGH"
    _llenar_hoja_dgh(
        ws, generar_filas_dgh(db, glosas, fecha_cargue=fecha_cargue, fuera=fuera, sin_oid=sin_oid)
    )
    if aceptadas:
        # Lo que se queda por fuera de esta hoja también se avisa, marcado con su
        # hoja: la cuenta de las glosas de la hoja principal no lo incluye.
        fuera_ac: list[dict] = []
        sin_oid_ac: list[dict] = []
        _llenar_hoja_dgh(
            wb.create_sheet("ACEPTADAS"),
            generar_filas_dgh(
                db, aceptadas, fecha_cargue=fecha_cargue, fuera=fuera_ac, sin_oid=sin_oid_ac
            ),
        )
        if fuera is not None:
            fuera.extend({**f, "hoja": "ACEPTADAS"} for f in fuera_ac)
        if sin_oid is not None:
            sin_oid.extend({**f, "hoja": "ACEPTADAS"} for f in sin_oid_ac)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def _llenar_hoja_dgh(ws, filas: list[dict]) -> None:
    """Encabezado, renglones y anchos de una hoja con las 26 columnas DGH."""
    # Encabezado
    header_fill = PatternFill("solid", fgColor="1e40af")
    header_font = Font(size=10, bold=True, color="FFFFFF")
    for col_idx, col in enumerate(COLUMNAS_DGH, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for i, fila in enumerate(filas, start=2):
        for col_idx, col in enumerate(COLUMNAS_DGH, start=1):
            # Ronda 30: sanear — un carácter de control en cualquier
            # observación tumbaba todo el export (IllegalCharacterError) y el
            # texto de la EPS/dictamen podía inyectar fórmulas.
            v = sanear_celda_excel(fila.get(col, ""))
            ws.cell(row=i, column=col_idx, value=v)

    # Ancho básico por columna
    ANCHOS = {
        "EstadoCxCObjecion": 16,
        "TipoObjecionTramite": 18,
        "FacturaCartera.Factura": 18,
        "FechaDocumento": 12,
        "Consecutivo": 12,
        "EstadoActual": 12,
        "FacturaCartera.Valor": 14,
        "FacturaCartera.Fecha": 18,
        "FacturaCartera.Tercero.Documento": 15,
        "FacturaCartera.Tercero.NombreCompletoAN": 50,
        "FechaObjecion": 12,
        "FacturaCartera.Tercero.NombreCompletoNA": 50,
        "ListadoConceptos.ConceptoObjecion.Codigo": 10,
        "ListadoConceptos.Oid": 10,
        "ListadoConceptos.ConceptoObjecion.Nombre": 40,
        "ListadoConceptos.ServicioProductoFactura.Codigo": 14,
        "ListadoConceptos.ServicioProductoFactura.Descripcion": 40,
        "ListadoConceptos.ValorObjecion": 14,
        "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro": 30,
        "ListadoConceptos.Observaciones": 60,
        "FECHA DE CARGUE": 14,
        "CODIGO RESPUESTA": 14,
        "VALOR ACEPTADO": 14,
        "OBSERVACION": 80,
    }
    for col_idx, col in enumerate(COLUMNAS_DGH, start=1):
        letra = ws.cell(row=1, column=col_idx).column_letter
        ws.column_dimensions[letra].width = ANCHOS.get(col, 20)

    ws.freeze_panes = "A2"
