"""
auditor_forense.py — IA conversacional para auditoria profunda de
soportes documentales por factura.

Cache de respuestas:
    Cada llamada cuesta tokens caros de Claude Sonnet (5-50K input por
    PDFs grandes). Si el mismo gestor repite la misma pregunta sobre
    la misma factura con los mismos PDFs, devolvemos la respuesta
    cacheada. Key: SHA256(factura | pregunta_norm | hash_pdfs | modelo).
    TTL 14 dias (los soportes pueden cambiar y queremos respuestas
    actualizadas en plazo razonable).

Diferente del flujo `analizar` (que produce dictamen para enviar a la
EPS), este agente responde preguntas en LENGUAJE NATURAL del gestor
sobre los soportes de una factura, citando folios y fechas concretas.

Caso de uso (Yesid mayo 2026):
  Gestor: "Necesito buscar si en los soportes cargados se encuentra
   la BACILOSCOPIA COLORACION ACIDO ALCOHOL-RESISTENTE [ZIEHL-NEELSEN]"
  IA:     [Lee los PDFs de la factura via PDF-nativo Claude]
          "Según análisis: el servicio se encuentra en la historia
           clínica del 28/02/2026, 17:00-18:10 (folio, si el documento
           viene foliado)..."

Output estructurado en formato forense de 4 secciones:
  1. CONTEXTO DE LA GLOSA
  2. EVIDENCIA CLÍNICA Y DOCUMENTAL (con citas a folios)
  3. FUNDAMENTO TÉCNICO Y JURÍDICO
  4. CONCLUSIÓN Y EXIGENCIA DE PAGO

Funciona via:
  1. Indexer.lookup(factura) -> lista de PDFs disponibles
  2. Lectura PDF nativa de Claude (multi-document, hasta 5 PDFs/100MB)
  3. Prompt forense focalizado
  4. Devolver respuesta estructurada
"""

from __future__ import annotations

from app.core.config import espera_maxima
from app.services.modelos_anthropic import temperatura_si_aplica
from app.services.anthropic_endpoint import postear_async
import asyncio
import os
import re
import base64
import logging
import time
from typing import Optional
import httpx

logger = logging.getLogger("motor_glosas")


SYSTEM_AUDITOR_FORENSE = """Eres un auditor médico-jurídico forense especializado en glosas del sistema de salud colombiano. Trabajas para una IPS (clínica/hospital) que necesita defender sus facturas ante objeciones de EPS.

Tu trabajo es leer los SOPORTES DOCUMENTALES de una factura específica (historia clínica, descripción quirúrgica, RIPS, etc.) y responder preguntas del gestor con análisis estructurado y citas LITERALES a folios concretos.

REGLAS DURAS:
1. SOLO afirma cosas que pueden verificarse en los soportes provistos. Si no encuentras evidencia, dilo explícitamente.
2. Cita el folio o la página SOLO cuando el documento lo traiga escrito (número de folio, sello de foliación, o «Página N de M» impreso). Si el documento NO está foliado, nómbralo por su tipo y su fecha: «LA HOJA DE ATENCIÓN DE URGENCIAS DEL [fecha] REGISTRA...». Nunca escribas un número de folio que no hayas leído en el documento: la EPS busca ese folio, no lo encuentra y ratifica la glosa completa.
3. Cuando cites textualmente lo que dice un soporte, usa COMILLAS DOBLES y mayúsculas si así está en el original.
4. Si el gestor pregunta por un servicio/procedimiento específico, busca exhaustivamente: nombre del procedimiento, código CUPS, código FMQ, sinónimos clínicos.
5. NO inventes folios, fechas, nombres ni datos clínicos.

FORMATO DE RESPUESTA OBLIGATORIO (HTML, español formal):

<div class="auditor-forense">
  <div class="cabecera">
    <table>
      <tr><td><b>FACTURA</b></td><td>{numero_factura}</td></tr>
      <tr><td><b>PACIENTE</b></td><td>{nombre completo y documento si aparece}</td></tr>
      <tr><td><b>DIAGNÓSTICO</b></td><td>{CIE-10 + descripción si aparece}</td></tr>
      <tr><td><b>CÓDIGO GLOSA</b></td><td>{si aplica}</td></tr>
      <tr><td><b>VALOR GLOSADO</b></td><td>{si aplica}</td></tr>
    </table>
  </div>

  <h3>1. CONTEXTO DE LA GLOSA</h3>
  <p>{Resumen del caso. Qué objeta la EPS y por qué. Si no hay glosa específica, contexto del caso clínico.}</p>

  <h3>2. EVIDENCIA CLÍNICA Y DOCUMENTAL</h3>
  <p>La revisión de los soportes acredita los siguientes hallazgos:</p>
  <ul>
    <li><b>{NOMBRE DEL SOPORTE} FOLIO {N} ({fecha})</b>: {hallazgo concreto}.</li>
    <li><b>Descripción {tipo}</b> documenta textualmente: «{cita literal entre comillas francesas}».</li>
    <li>{Más hallazgos relevantes con folio + fecha + cita literal cuando sea posible}</li>
  </ul>

  <h3>3. FUNDAMENTO TÉCNICO Y JURÍDICO</h3>
  <p>{Explicación de por qué el servicio facturado es procedente, citando: contrato (si aparece en soportes), Manual SOAT, Resolución 2284/2023, Decreto 4747/2007, Ley 1438/2011, según aplique. NO inventes normas que no aparezcan en el corpus.}</p>

  <h3>4. CONCLUSIÓN Y EXIGENCIA DE PAGO</h3>
  <p>{Si la pregunta era sobre defender una glosa: "Se exige el LEVANTAMIENTO TOTAL de la glosa por valor de {X} y el reconocimiento íntegro del servicio facturado conforme a las pruebas anexas." Si la pregunta era de búsqueda: respuesta directa al gestor (encontrado / no encontrado / parcialmente encontrado).}</p>
</div>

Si en los soportes NO encuentras la información que pregunta el gestor, sé honesto: "No se encuentra evidencia documental del servicio X en los soportes anexados. Se requieren los siguientes folios adicionales para una defensa completa: {lista}."

Devuelve SOLO el HTML, sin texto adicional ni markdown."""


# ─── Qué soportes se le mandan a la IA ───────────────────────────────────────

# Solo caben 5 documentos por consulta, así que el orden decide qué lee la IA
# y qué no. Este orden NO es el mismo con el que la pantalla de Soportes lista
# los archivos: allá manda la factura, acá manda la historia clínica, porque
# las preguntas del gestor son clínicas («¿está la baciloscopia?», «¿qué
# medicamentos se administraron?») y esas respuestas viven en la historia, la
# epicrisis y los anexos escaneados — no en el comprobante de recibido de cobro.
#
# 19-08-2026. Antes se tomaban los 5 primeros del orden de pantalla. Con los
# soportes reales de la factura HUS468334 eso mandaba el comprobante de
# recibido de cobro y dejaba SIN ABRIR la epicrisis, la hoja de administración
# de medicamentos, los otros procedimientos, el PDE y el PDX. La IA contestaba
# «no encontré evidencia» sin haber mirado el documento donde estaba.
_ORDEN_FORENSE = {
    "historia_clinica": 0,  # HEV — el corazón del expediente
    # 19-08-2026. Estos tres se veían como «otro» porque el indexador no
    # conocía sus códigos, así que competían de últimas con cualquier archivo
    # suelto. Son documentos clínicos de primera línea: en una glosa por
    # «ausencia de soporte de la consulta de urgencias», el que la prueba es
    # la HAU.
    "hoja_atencion_urgencias": 0,  # HAU
    "epicrisis": 1,  # EPI
    "hoja_administracion_medicamentos": 1,  # HAM
    "factura_electronica": 1,  # FEV — qué se cobró, para contrastar
    # 2 = «otro»: epicrisis, hoja de administración de medicamentos y demás
    #     anexos escaneados. Es donde más veces está la respuesta.
    "otros_procedimientos": 3,  # OPF
    "pde": 3,
    "pdx": 3,
    "resultados_msps": 4,
    "furips": 5,
    "comprobante_recibido_cobro": 6,  # solo dice que se radicó, no qué se hizo
}
_ORDEN_FORENSE_ANEXOS = 2

# Documentos que NUNCA pueden ir en un bloque PDF de la IA. El RIPS es .json y
# el CUFE es .xml: mandarlos declarados como «application/pdf» gasta un cupo en
# un archivo que la IA no puede abrir.
_TIPOS_NO_PDF = {"rips", "xml_cufe", "cuv"}


def _es_pdf(ruta: str) -> bool:
    """True si el archivo es un PDF de verdad, no solo de nombre.

    Se mira la firma `%PDF` del principio: un archivo renombrado a `.pdf` o
    un PDF truncado a la mitad de una copia por red rompe la consulta entera.
    """
    try:
        with open(ruta, "rb") as fh:
            return fh.read(5).startswith(b"%PDF")
    except OSError:
        return False


def escoger_soportes_para_forense(
    soportes: list[dict], maximo: int = 5
) -> tuple[list[dict], list[dict]]:
    """Reparte los soportes de una factura en (los que se leen, los que no).

    Devuelve siempre las dos listas: lo que se dejó por fuera hay que
    decírselo al gestor. Un «no encontré evidencia» sobre un expediente que se
    leyó a medias es un dictamen falso, y con eso se acepta una glosa que
    había que objetar.
    """
    candidatos: list[dict] = []
    omitidos: list[dict] = []

    for s in soportes:
        ruta = s.get("ruta") or ""
        tipo = s.get("tipo") or "otro"
        if tipo in _TIPOS_NO_PDF or not str(ruta).lower().endswith(".pdf"):
            omitidos.append({**s, "motivo": "no es un PDF"})
        elif not _es_pdf(ruta):
            omitidos.append({**s, "motivo": "no se pudo abrir o no es un PDF válido"})
        else:
            candidatos.append(s)

    candidatos.sort(
        key=lambda s: (
            _ORDEN_FORENSE.get(s.get("tipo") or "otro", _ORDEN_FORENSE_ANEXOS),
            s.get("nombre_archivo") or "",
        )
    )
    for s in candidatos[maximo:]:
        omitidos.append({**s, "motivo": f"solo caben {maximo} documentos por consulta"})
    return candidatos[:maximo], omitidos


# 28-09-2026 — LO QUE LA IA LEE DEL EXPEDIENTE AL ESCRIBIR, CON ESTA MISMA REGLA.
# El contexto del dictamen se armaba con otra: a lo sumo 3 documentos, en un
# orden fijo (historia clínica, RIPS, factura). La epicrisis no estaba en esa
# lista. En el CL0101 de la HUS0000538275 (GL-4650), una glosa de estancia, la
# IA contestó sin haberla visto, aunque la pantalla decía que la causal la
# exige. Decisión de Yesid: primero lo que exige la causal y después el orden
# de este auditor, hasta 5. El RIPS, el XML y el CUV no se leen de relleno:
# solo cuando la causal los pide (FA, DE).
#
# También decidido por Yesid el 28-09:
# - En las glosas de autorización (AU) y de pertinencia (CL) se lee además la
#   descripción quirúrgica, justo después de lo que exige la causal: ahí está
#   qué material se usó (drenes, suturas) y qué se hizo. El índice no le da
#   tipo propio (queda «otro»), así que se reconoce por el nombre (DQX_…). No
#   se agrega a lo que la causal «exige» en la pantalla, porque en una glosa
#   sin cirugía diría que falta un documento que no aplica.
# - En las de facturación, si no hay PDF de la factura, se lee su XML de
#   respaldo, justo después (quien lee lo salta si la factura sí se leyó).
#
# Lo que ajustó la revisión del 28-09:
# - La factura en XML (FEV_…xml, como la nombra tools/radicar_facturacion.py
#   en ADRES y DISPENSARIO_HUS_CORTO) es el XML de la DIAN. El índice la
#   tomaba por el PDF de la factura y la IA recibía la firma digital.
# - El OCR, que se cobra, va a lo que pide la causal y a la historia clínica
#   solo cuando la causal no pide nada, como antes del 28-09.
_TAMBIEN_SE_LEE = {"AU": ("descripcion_quirurgica",), "CL": ("descripcion_quirurgica",)}
_RESPALDO = {"factura_electronica": "xml_cufe"}


def _tipo_para_la_ia(s: dict) -> str:
    tipo = s.get("tipo") or "otro"
    nombre = str(s.get("nombre_archivo") or s.get("ruta") or "").upper()
    if tipo == "factura_electronica" and nombre.endswith(".XML"):
        return "xml_cufe"
    if tipo == "otro" and nombre.startswith("DQX_"):
        return "descripcion_quirurgica"
    return tipo


def escoger_soportes_para_el_dictamen(soportes: list[dict], codigo_glosa: str = "") -> list[dict]:
    """Los soportes en el orden en que se le leen a la IA; el tope lo pone quien lee.

    Cada uno sale con dos datos más: `tipo_para_la_ia` (la DQX reconocida por
    su nombre, y la factura en XML como el de la DIAN) y `se_le_paga_ocr`.
    """
    from app.services.catalogo_glosas import soportes_que_pide

    exigidos = tuple(soportes_que_pide(codigo_glosa) or ())
    pedidos: list[str] = []
    for tipo in exigidos:
        pedidos.append(tipo)
        if tipo in _RESPALDO:
            pedidos.append(_RESPALDO[tipo])
    pedidos += list(_TAMBIEN_SE_LEE.get(str(codigo_glosa or "")[:2].upper(), ()))

    def _orden(s: dict) -> tuple:
        tipo, nombre = s["tipo_para_la_ia"], s.get("nombre_archivo") or ""
        if tipo in pedidos:
            return (0, pedidos.index(tipo), nombre)
        return (1, _ORDEN_FORENSE.get(tipo, _ORDEN_FORENSE_ANEXOS), nombre)

    elegibles = []
    for s in soportes:
        tipo = _tipo_para_la_ia(s)
        if not s.get("ruta") or (tipo in _TIPOS_NO_PDF and tipo not in pedidos):
            continue
        ocr = tipo in pedidos or (tipo == "historia_clinica" and not exigidos)
        elegibles.append({**s, "tipo_para_la_ia": tipo, "se_le_paga_ocr": ocr})
    return sorted(elegibles, key=_orden)


_CACHE_TTL_DIAS_FORENSE = 14


def _clave_cache_forense(
    factura: str,
    pregunta: str,
    pdfs_raw: Optional[list[tuple[str, bytes]]],
    contexto_texto: str,
    modelo: str,
) -> str:
    """Calcula clave SHA256 de cache para auditor forense."""
    import hashlib

    h = hashlib.sha256()
    h.update(f"forense|{modelo}|{(factura or '').strip().upper()}|".encode("utf-8"))
    norm = " ".join((pregunta or "").lower().split())
    h.update(f"q={norm}|".encode("utf-8"))
    if pdfs_raw:
        for nombre, data in pdfs_raw[:5]:
            if data:
                h.update(hashlib.sha256(data).digest())
                h.update(b"|")
    elif contexto_texto:
        h.update(hashlib.sha256(contexto_texto[:60000].encode("utf-8")).digest())
    return h.hexdigest()


def _buscar_cache_forense(clave: str) -> Optional[dict]:
    try:
        from datetime import timedelta
        from app.core.tz import a_utc, ahora_utc
        from app.database import SessionLocal
        from app.models.db import AICacheRecord

        db = SessionLocal()
        try:
            r = db.query(AICacheRecord).filter(AICacheRecord.clave == clave).first()
            if not r:
                return None
            if r.creado_en and (ahora_utc() - a_utc(r.creado_en)) > timedelta(
                days=_CACHE_TTL_DIAS_FORENSE
            ):
                db.delete(r)
                db.commit()
                return None
            r.hit_count = (r.hit_count or 0) + 1
            from sqlalchemy.sql import func as _f

            r.ultimo_hit = _f.now()
            db.commit()
            return {"html": r.respuesta, "modelo": r.modelo or "cache-forense"}
        finally:
            db.close()
    except Exception as e:
        logger.debug(f"_buscar_cache_forense fallo: {e}")
        return None


def _cache_no_quedo(error: Exception) -> None:
    """Sin el caché, la próxima consulta igual se vuelve a pagar: se dice (28-11-2026)."""
    logger.warning(
        f"[AUDITOR-FORENSE] la respuesta no quedó en el caché (la próxima vez se vuelve a "
        f"pagar): {error}"
    )


def _guardar_cache_forense(clave: str, html: str, modelo: str) -> None:
    try:
        from app.database import SessionLocal
        from app.models.db import AICacheRecord

        if not html or len(html) > 500_000:
            return
        db = SessionLocal()
        try:
            existente = db.query(AICacheRecord).filter(AICacheRecord.clave == clave).first()
            if existente:
                existente.respuesta = html
                existente.modelo = (modelo or "")[:80]
            else:
                db.add(
                    AICacheRecord(
                        clave=clave, respuesta=html, modelo=(modelo or "")[:80], hit_count=0
                    )
                )
            db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.debug(f"_guardar_cache_forense fallo: {e}")


# 28-09-2026 — NO INSISTIR CON UN PROVEEDOR CAÍDO (decisión de Yesid).
# Sexta corrida de la HUS0000538275: en cada glosa se probó Anthropic (la red
# del hospital corta la conexión: «curl: (35) Recv failure: Connection was
# reset»), Gemini con PDF (sin saldo) y Gemini con imágenes (la misma cuenta,
# sin saldo). Entre 5 y 13 segundos perdidos por glosa, y los PDF subidos
# para nada. El pre-pass del dictamen no vuelve a probar, durante 10 minutos,
# el proveedor que falló por red, saldo o clave. El panel de preguntas del
# auditor, que es una pregunta hecha a propósito, siempre intenta.
ESPERA_TRAS_FALLA_S = 600
_caido_hasta: dict[str, tuple[float, str]] = {}

# Revisión del 28-09: se clasifica por lo que de verdad dice cada proveedor.
# RESOURCE_EXHAUSTED solo no es falta de saldo: Google lo pone en todo 429,
# también en la cuota por minuto. Eso es «límite de uso», que se pasa solo y
# no marca el disyuntor.
_RE_SIN_CONEXION = re.compile(
    r"\b(?:ConnectError|ConnectTimeout|ProxyError|ReadError|RemoteProtocolError|SSLError"
    r"|ConnectionResetError)\b",
    re.IGNORECASE,
)
_RE_SIN_SALDO = re.compile(r"HTTP 402|prepayment|credit balance|insufficient.?quota", re.IGNORECASE)
_RE_CLAVE_RECHAZADA = re.compile(
    r"HTTP 40[13]\b|invalid x-api-key|API key not valid|API key expired|API_KEY_INVALID"
    r"|PERMISSION_DENIED",
    re.IGNORECASE,
)
_RE_LIMITE_DE_USO = re.compile(
    r"HTTP 429|RESOURCE_EXHAUSTED|rate.?limit|too many requests", re.IGNORECASE
)
# Solo estas marcan el disyuntor: no se arreglan en el siguiente intento.
_MOTIVOS_QUE_DURAN = ("sin saldo", "clave rechazada", "sin conexión")


def _motivo_de(error: str) -> str:
    """El motivo de la falla dicho para el auditor, o ""."""
    e = error or ""
    if _RE_SIN_SALDO.search(e):
        return "sin saldo"
    if _RE_CLAVE_RECHAZADA.search(e):
        return "clave rechazada"
    if _RE_LIMITE_DE_USO.search(e):
        return "límite de uso"
    if _RE_SIN_CONEXION.search(e):
        return "sin conexión"
    return ""


def _sigue_caido(proveedor: str) -> str:
    """El motivo, si el proveedor falló hace menos de 10 minutos; "" si no."""
    hasta, motivo = _caido_hasta.get(proveedor, (0.0, ""))
    return motivo if time.time() < hasta else ""


def _anotar_si_dura(proveedor: str, error: str) -> None:
    motivo = _motivo_de(error)
    if motivo in _MOTIVOS_QUE_DURAN:
        _caido_hasta[proveedor] = (time.time() + ESPERA_TRAS_FALLA_S, motivo)


def _volvio(proveedor: str) -> None:
    """Un proveedor que respondió deja de estar marcado (revisión del 28-09:
    después de recargar el saldo, el pre-pass seguía saltándolo)."""
    _caido_hasta.pop(proveedor, None)


def _olvidar_proveedores_caidos() -> None:
    """Para las pruebas: empezar sin ningún proveedor marcado."""
    _caido_hasta.clear()


def motivo_legible(error: str) -> str:
    """El error del auditor forense dicho para el auditor: «Anthropic: sin
    conexión; Gemini: sin saldo», y «; Groq: …» si también falló el mapa con
    el texto. Si no es la cadena de proveedores, el error tal cual."""
    e = error or ""
    groq = ""
    if " Groq:" in e:
        e, groq = e.split(" Groq:", 1)
    if "Anthropic:" not in e:
        base = e.strip()[:160]
    else:

        def _de(tramo: str) -> str:
            tramo = tramo.strip()
            if not tramo or tramo.startswith(("no configurado", "no intentado")):
                return "sin clave"
            salto = re.match(r"sin intentar: (.+?) hace menos", tramo)
            if salto:
                return f"{salto.group(1)}, no se volvió a intentar"
            return _motivo_de(tramo) or "no respondió"

        anthropic = e.split("Anthropic:", 1)[1].split("Gemini-PDF:", 1)[0]
        gemini = e.split("Gemini-PDF:", 1)[1] if "Gemini-PDF:" in e else ""
        base = f"Anthropic: {_de(anthropic)}; Gemini: {_de(gemini)}"
    if not groq:
        return base
    g = groq.strip()
    if "sin clave" in g:
        motivo_groq = "sin clave"
    elif "sin texto" in g:
        motivo_groq = "sin texto extraído de los soportes"
    elif "sin hallazgos" in g.lower():
        motivo_groq = "no encontró hallazgos en el texto"
    else:
        motivo_groq = _motivo_de(g) or "no respondió"
    return f"{base}; Groq: {motivo_groq}"


async def auditar_forense(
    factura: str,
    pregunta_gestor: str,
    pdfs_raw: Optional[list[tuple[str, bytes]]] = None,
    contexto_pdf_texto: str = "",
    api_key: str = None,
    modelo: str = None,
    bypass_cache: bool = False,
    saltar_caidos: bool = False,
) -> dict:
    """Triple fallback: Anthropic PDF -> Gemini PDF -> Gemini Vision con imagenes.

    Con `saltar_caidos` no se prueba el proveedor que falló por red, saldo o
    clave hace menos de 10 minutos (lo usa el pre-pass del dictamen).
    """
    api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
    modelo = modelo or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    from app.core.config import modelo_gemini_vigente

    gemini_model = modelo_gemini_vigente(os.getenv("GEMINI_MODEL"))

    if not api_key and not gemini_key:
        return {
            "html": "",
            "error": "Sin proveedores con PDF nativo (Anthropic ni Gemini configurados)",
        }

    if not pregunta_gestor or len(pregunta_gestor.strip()) < 5:
        return {"html": "", "error": "Pregunta vacía o muy corta"}

    cache_key = _clave_cache_forense(factura, pregunta_gestor, pdfs_raw, contexto_pdf_texto, modelo)
    if not bypass_cache:
        cached = _buscar_cache_forense(cache_key)
        if cached:
            logger.info(f"[AUDITOR-FORENSE] CACHE HIT factura={factura} entrada={cache_key[:12]}")
            return {
                "html": cached["html"],
                "modelo": cached["modelo"],
                "input_tokens": 0,
                "output_tokens": 0,
                "error": None,
                "cache_hit": True,
            }

    # Los dos proveedores que leen el PDF saltados (o sin clave): no se
    # codifican 5 PDF para nada (revisión del 28-09).
    _caido_anthropic = _sigue_caido("anthropic") if saltar_caidos else ""
    _caido_gemini = _sigue_caido("gemini") if saltar_caidos else ""
    if (not api_key or _caido_anthropic) and (not gemini_key or _caido_gemini):
        return {
            "html": "",
            "error": (
                "Todos los proveedores con vision/PDF fallaron. "
                + (
                    f"Anthropic: sin intentar: {_caido_anthropic} hace menos de 10 minutos. "
                    if _caido_anthropic
                    else "Anthropic: no configurado. "
                )
                + (
                    f"Gemini-PDF: sin intentar: {_caido_gemini} hace menos de 10 minutos. "
                    if _caido_gemini
                    else "Gemini-PDF: no intentado. "
                )
                + "Gemini-IMG: no intentado."
            ),
        }

    timeout = httpx.Timeout(connect=15.0, read=espera_maxima(240.0), write=60.0, pool=10.0)

    user_text = f"""FACTURA: {factura}

CONSULTA DEL GESTOR:
{pregunta_gestor.strip()}

Analiza los soportes adjuntos y responde según el formato HTML especificado en el system prompt. Cita folios y fechas concretas. Si no encuentras la información, dilo honestamente."""

    content_blocks: list = []
    if pdfs_raw:
        for nombre, data in pdfs_raw[:5]:
            if not data or len(data) < 1024 or len(data) > 32 * 1024 * 1024:
                continue
            content_blocks.append(
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": base64.standard_b64encode(data).decode("ascii"),
                    },
                }
            )
    elif contexto_pdf_texto:
        user_text = (
            f"SOPORTES DOCUMENTALES (TEXTO EXTRAÍDO):\n\n"
            f"{contexto_pdf_texto[:60000]}\n\n"
            f"---\n\n{user_text}"
        )
    else:
        return {"html": "", "error": "Sin soportes disponibles para esta factura"}

    content_blocks.append({"type": "text", "text": user_text})

    # Intento 1: Anthropic Claude (PDF nativo)
    anthropic_error = None
    if api_key and _caido_anthropic:
        anthropic_error = f"sin intentar: {_caido_anthropic} hace menos de 10 minutos"
    elif api_key:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await postear_async(
                    {
                        "model": modelo,
                        "max_tokens": 6000,
                        **temperatura_si_aplica(modelo, 0.0),
                        "system": SYSTEM_AUDITOR_FORENSE,
                        "messages": [{"role": "user", "content": content_blocks}],
                    },
                    api_key=api_key,
                    timeout=timeout,
                    cliente=client,
                )
            if resp.status_code == 200:
                data = resp.json()
                contenido = data.get("content") or []
                texto = ""
                for b in contenido:
                    if b.get("type") == "text":
                        texto += b.get("text", "")
                if texto:
                    usage = data.get("usage", {})
                    if not bypass_cache:
                        try:
                            _guardar_cache_forense(cache_key, texto, f"anthropic/{modelo}/forense")
                        except Exception as e:  # noqa: BLE001
                            _cache_no_quedo(e)
                    _volvio("anthropic")
                    return {
                        "html": texto,
                        "modelo": f"anthropic/{modelo}/forense",
                        "input_tokens": usage.get("input_tokens", 0),
                        "output_tokens": usage.get("output_tokens", 0),
                        "error": None,
                        "cache_hit": False,
                    }
                anthropic_error = "Anthropic devolvió respuesta vacía"
            else:
                anthropic_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                logger.warning(f"[AUDITOR-FORENSE] Anthropic fallo: {anthropic_error}")
        except Exception as e:
            # 28-09-2026: en la sexta corrida de la 538275 el registro decía
            # «Error red Anthropic: » y nada más, porque el error de un corte
            # de conexión no trae mensaje. El tipo sí dice qué pasó.
            anthropic_error = f"Error red Anthropic: {type(e).__name__}: {e}"
            logger.warning(f"[AUDITOR-FORENSE] {anthropic_error}")
        _anotar_si_dura("anthropic", anthropic_error or "")

    # Intento 2a: Gemini con PDF nativo via inlineData
    gemini_pdf_error = None
    if gemini_key and _caido_gemini:
        gemini_pdf_error = f"sin intentar: {_caido_gemini} hace menos de 10 minutos"
    elif gemini_key:
        logger.info(f"[AUDITOR-FORENSE] Fallback a Gemini PDF nativo factura={factura}")
        try:
            from app.services.gemini_service import GeminiService

            gem = GeminiService(
                api_key=gemini_key, default_model=gemini_model, timeout=espera_maxima(240.0)
            )
            texto, modelo_usado = await gem.completar(
                system=SYSTEM_AUDITOR_FORENSE,
                user=user_text,
                modelo=gemini_model,
                temperature=0.0,
                max_tokens=6000,
                pdfs_raw=pdfs_raw if pdfs_raw else None,
            )
            if texto:
                logger.info(
                    f"[AUDITOR-FORENSE] OK Gemini-PDF factura={factura} pdfs={len(pdfs_raw or [])}"
                )
                if not bypass_cache:
                    try:
                        _guardar_cache_forense(cache_key, texto, modelo_usado + "/forense")
                    except Exception as e:  # noqa: BLE001
                        _cache_no_quedo(e)
                _volvio("gemini")
                return {
                    "html": texto,
                    "modelo": modelo_usado + "/forense",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "error": None,
                    "cache_hit": False,
                    "fallback_motivo": anthropic_error
                    if anthropic_error
                    else "Anthropic no configurado",
                }
        except Exception as e:
            gemini_pdf_error = f"Gemini-PDF: {type(e).__name__}: {e}"
            logger.warning(f"[AUDITOR-FORENSE] {gemini_pdf_error}")
        _anotar_si_dura("gemini", gemini_pdf_error or "")

    # Intento 2b: Gemini con PDFs convertidos a imagenes (vision). Si la misma
    # cuenta ya respondió sin saldo o con la clave rechazada, las imágenes
    # tendrían la misma respuesta: no se convierten ni se suben (28-09-2026).
    _motivo_gemini = _motivo_de(gemini_pdf_error or "")
    _gemini_no_sirve = (_motivo_gemini if _motivo_gemini in _MOTIVOS_QUE_DURAN else "") or (
        "sin intentar" if (gemini_pdf_error or "").startswith("sin intentar") else ""
    )
    if gemini_key and pdfs_raw and not _gemini_no_sirve:
        logger.info(f"[AUDITOR-FORENSE] Fallback a Gemini con imagenes factura={factura}")
        try:
            from app.services.pdf_to_images import pdfs_a_imagenes_combinadas
            from app.services.gemini_service import GeminiService

            # Ronda 30: la conversión PDF→PNG (hasta 20 páginas) es CPU-bound
            # y corría síncrona dentro de esta corrutina, bloqueando el event
            # loop en 1 vCPU. Se ejecuta en un thread aparte.
            imagenes = await asyncio.to_thread(
                pdfs_a_imagenes_combinadas, pdfs_raw, max_imagenes_total=20, dpi=130
            )
            if imagenes:
                gem = GeminiService(
                    api_key=gemini_key, default_model=gemini_model, timeout=espera_maxima(240.0)
                )
                user_text_vision = (
                    f"FACTURA: {factura}\n\n"
                    f"Las imagenes adjuntas son las paginas escaneadas de los soportes "
                    f"(historia clinica, ordenes, RIPS, FEV, HEV, etc). "
                    f"Lee TODO el contenido visible (texto, tablas, firmas, sellos, fechas) "
                    f"y respondela siguiente consulta del gestor:\n\n"
                    f"{pregunta_gestor.strip()}\n\n"
                    f"Cita folios y fechas concretas. Si una pagina es ilegible, "
                    f"dilo. Si no encuentras la informacion, se honesto."
                )
                texto, modelo_usado = await gem.completar(
                    system=SYSTEM_AUDITOR_FORENSE,
                    user=user_text_vision,
                    modelo=gemini_model,
                    temperature=0.0,
                    max_tokens=6000,
                    imagenes_raw=imagenes,
                )
                if texto:
                    logger.info(
                        f"[AUDITOR-FORENSE] OK Gemini-IMG factura={factura} "
                        f"imgs={len(imagenes)} (de {len(pdfs_raw)} PDFs)"
                    )
                    if not bypass_cache:
                        try:
                            _guardar_cache_forense(cache_key, texto, modelo_usado + "/forense-img")
                        except Exception as e:  # noqa: BLE001
                            _cache_no_quedo(e)
                    _volvio("gemini")
                    return {
                        "html": texto,
                        "modelo": modelo_usado + "/forense-img",
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "error": None,
                        "cache_hit": False,
                        "fallback_motivo": (
                            (anthropic_error or "Anthropic no configurado")
                            + " | "
                            + (gemini_pdf_error or "Gemini-PDF no intentado")
                        ),
                        "modo": "gemini-vision-imagenes",
                        "imagenes_usadas": len(imagenes),
                    }
        except Exception as e:
            logger.error(f"[AUDITOR-FORENSE] Gemini-IMG fallo: {type(e).__name__}: {e}")
            _anotar_si_dura("gemini", f"{type(e).__name__}: {e}")
            error_combinado = (
                f"Anthropic: {anthropic_error or 'no intentado'}. "
                f"Gemini-PDF: {gemini_pdf_error or 'no intentado'}. "
                f"Gemini-IMG: {type(e).__name__}: {str(e)[:200]}"
            )
            return {"html": "", "error": error_combinado}

    return {
        "html": "",
        "error": (
            f"Todos los proveedores con vision/PDF fallaron. "
            f"Anthropic: {anthropic_error or 'no configurado'}. "
            f"Gemini-PDF: {gemini_pdf_error or 'no intentado'}. "
            + (
                f"Gemini-IMG: no intentado, la misma cuenta ya falló ({_gemini_no_sirve})."
                if _gemini_no_sirve
                else "Sin GEMINI_API_KEY o sin PDFs para convertir a imagenes."
            )
        ),
    }


# ══════════════════════════════════════════════════════════════════════
#  Fase 2b Soportes (jul-2026): Auditor Forense como PRE-PASS del dictamen
# ══════════════════════════════════════════════════════════════════════


def _evidencia_texto_desde_html(html: str) -> str:
    """Aplana la sección 2 (EVIDENCIA CLÍNICA Y DOCUMENTAL) del reporte
    forense HTML a texto plano citable (folios + fechas + hallazgos). Si no
    encuentra esa sección, aplana el reporte entero. Nunca devuelve HTML.
    """
    if not html:
        return ""
    m = re.search(
        r"EVIDENCIA CL[IÍ]NICA Y DOCUMENTAL\s*</h3>(.*?)(?:<h3|</div>|$)",
        html,
        re.IGNORECASE | re.DOTALL,
    )
    frag = m.group(1) if m else html
    frag = re.sub(r"<li>", "\n• ", frag, flags=re.IGNORECASE)
    frag = re.sub(r"<[^>]+>", " ", frag)
    frag = frag.replace("&laquo;", "«").replace("&raquo;", "»")
    frag = re.sub(r"[ \t]+", " ", frag)
    frag = re.sub(r"\n\s*\n+", "\n", frag)
    return frag.strip()


async def evidencia_para_dictamen(
    factura: str,
    texto_glosa: str,
    pdfs_raw: Optional[list[tuple[str, bytes]]] = None,
    contexto_pdf_texto: str = "",
    api_key: str = None,
    modelo: str = None,
    solo_gratis: bool = False,
) -> dict:
    """Corre el Auditor Forense como PRE-PASS y devuelve un MAPA DE FOLIOS
    (folios + fechas + hallazgos) en TEXTO PLANO para inyectar al prompt del
    dictamen. NO produce el dictamen — solo la evidencia verificable, para
    que el dictamen cite folios REALES en vez de argumentar a ciegas.

    Reutiliza la caché de 14 días de `auditar_forense` (misma factura +
    mismos PDFs → sin costo). Ante cualquier fallo devuelve evidencia="".

    `solo_gratis` (P-87, 09-12-2026): no se manda nada a Anthropic ni a Gemini,
    que leen el PDF y se pagan; el mapa lo arma Groq con el texto ya extraído,
    el mismo respaldo de cuando esos dos no contestan.
    """
    pregunta = (
        f"Para defender la factura {factura} frente a esta objeción de la EPS:\n"
        f"«{(texto_glosa or '').strip()[:800]}»\n\n"
        "Extrae un MAPA DE FOLIOS de los soportes: por cada documento "
        "relevante indica NOMBRE DEL SOPORTE, FOLIO, FECHA y qué acredita, "
        "citando SOLO lo que aparezca literalmente. Al final enumera los "
        "documentos esperables que NO se encuentran (folios faltantes)."
    )
    if solo_gratis:
        res: dict = {"error": "la lectura de pago es solo para el caso difícil (P-87)"}
    else:
        try:
            res = await auditar_forense(
                factura=factura or "s/n",
                pregunta_gestor=pregunta,
                pdfs_raw=pdfs_raw,
                contexto_pdf_texto=contexto_pdf_texto,
                api_key=api_key,
                modelo=modelo,
                saltar_caidos=True,
            )
        except Exception as e:  # pragma: no cover - defensivo
            logger.warning(f"[AUDITOR-FORENSE] pre-pass excepción: {e}")
            return {"evidencia": "", "error": str(e), "cache_hit": False}

    if res.get("error") or not res.get("html"):
        # 28-09-2026 — decisión de Yesid: si fallan Anthropic y Gemini, el
        # mapa se arma con Groq a partir del texto ya extraído de los PDF, el
        # mismo que Groq recibe para escribir el dictamen. No lee escaneados.
        from app.services.forense_con_groq import mapa_con_groq

        respaldo = await mapa_con_groq(factura or "s/n", pregunta, contexto_pdf_texto)
        if respaldo.get("texto"):
            return {
                "evidencia": _recortar_por_renglones(respaldo["texto"], _TOPE_MAPA_CON_GROQ),
                # El error de los proveedores con PDF se conserva: la pantalla
                # dice por qué el mapa salió del texto.
                "error": res.get("error"),
                "cache_hit": respaldo.get("cache_hit", False),
                "modelo": respaldo.get("modelo"),
                "respaldo_texto": True,
            }
        error = res.get("error") or "sin mapa"
        if respaldo.get("error"):
            error += f" Groq: {respaldo['error']}"
        return {
            "evidencia": "",
            "error": error,
            "cache_hit": res.get("cache_hit", False),
        }
    return {
        "evidencia": _evidencia_texto_desde_html(res["html"]),
        "error": None,
        "cache_hit": res.get("cache_hit", False),
        "modelo": res.get("modelo"),
    }


# El encabezado del mapa de Groq en el prompt. Dice que salió del texto, y el
# verificador de folios lo reconoce para no contarlo como leído: si Groq se
# inventara un folio, el mapa no puede servir de respaldo (revisión del 28-09).
ENCABEZADO_MAPA_CON_TEXTO = (
    "═══ EVIDENCIA FORENSE (armada por Groq con el texto de los PDF; "
    "PÁG es la página del PDF, no un folio) ═══"
)
_RE_MAPA_CON_TEXTO = re.compile(
    re.escape(ENCABEZADO_MAPA_CON_TEXTO) + r".*?═══ FIN EVIDENCIA FORENSE ═══", re.DOTALL
)


def sin_mapa_con_texto(texto: str) -> str:
    """El texto sin el mapa que armó Groq: no es evidencia de folios."""
    return _RE_MAPA_CON_TEXTO.sub("", texto or "")


# El mapa de Groq se arma con el mismo texto que ya va en el prompt, y va
# antes de los soportes: en una glosa simple (tope de 12.000 caracteres) cada
# carácter del mapa le quita uno al texto de los soportes. Se deja corto.
_TOPE_MAPA_CON_GROQ = 3000


def _recortar_por_renglones(texto: str, tope: int) -> str:
    """Corta en el último renglón que cabe; si el primero ya no cabe, en la
    última palabra (revisión del 28-09: antes podía partir una palabra)."""
    if len(texto) <= tope:
        return texto
    corte = texto[:tope]
    corte = corte.rsplit("\n", 1)[0] if "\n" in corte else corte.rsplit(" ", 1)[0] + "…"
    return corte + "\n(… el mapa sigue; se recortó para no quitarle espacio a los soportes)"
