import io
import os
import base64
import asyncio
import hashlib
import threading
from collections import OrderedDict
from typing import Callable, Optional
from app.services.modelos_anthropic import temperatura_si_aplica, texto_de_la_respuesta
from app.services.anthropic_endpoint import postear_async
import logging
import httpx
import pdfplumber
import PyPDF2

logger = logging.getLogger("motor_glosas")

# Umbral por debajo del cual consideramos que el PDF es escaneado (sin
# texto extraíble nativamente) y vale la pena intentar OCR con Claude.
# Elevado de 150 → 300 para evitar gastar tokens de Claude en PDFs con
# un mínimo de texto legible (ej. una sola página con encabezado).
# Si falta detalle se detecta por feedback del auditor, pero la mayoría
# de soportes (historias clínicas, RIPS, facturas) traen >>300 chars.
UMBRAL_TEXTO_MINIMO = 300


def texto_sin_marcas_de_pagina(texto: str) -> str:
    """Lo que de verdad trae el PDF, sin las marcas «--- PÁG n ---» de `extraer`."""
    return "".join(linea for linea in (texto or "").split("\n") if "--- PÁG" not in linea).strip()


# Etiqueta con la que queda marcada una glosa cuyo OCR se cortó a mitad de
# camino (timeout o desconexión). La ve el gestor en la nota del workflow.
ETIQUETA_ERROR_OCR = "ERROR_OCR"


class ErrorOCR(RuntimeError):
    """Cortacircuito del OCR (03-09-2026).

    Se lanza cuando el OCR de Gemini se corta por red (timeout, conexión
    reiniciada, WinError). NO es un error cualquiera: el caller que está
    analizando una glosa debe DETENERLA de inmediato — sin texto de los
    soportes no hay dictamen honesto — y dejarla en manos humanas
    (PENDIENTE_APROBACION_HUMANA) marcada con ETIQUETA_ERROR_OCR.
    """

    etiqueta = ETIQUETA_ERROR_OCR


def _es_corte_de_red(exc: BaseException) -> bool:
    """¿La excepción es un timeout o una desconexión (WinError incluido)?

    Solo estos cortes disparan el cortacircuito. Un error de la API con
    respuesta (cuota, clave mala, PDF rechazado) sigue el camino de siempre:
    se loguea y se continúa con el texto nativo.
    """
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    # En Windows los cortes llegan como OSError "[WinError 10054] ..." o
    # ConnectionResetError; TimeoutError cubre asyncio.timeout.
    if isinstance(exc, (ConnectionError, TimeoutError, OSError)):
        return True
    msg = str(exc).lower()
    return any(
        marca in msg
        for marca in ("winerror", "timed out", "timeout", "connection reset", "disconnect")
    )


# ── Lo que ya se leyó de un archivo no se vuelve a leer (03-12-2026) ────────────
#
# El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la factura de
# POSITIVA (163 análisis) y no alcanzó a terminar antes de las 5. Cada glosa de una
# factura lee los mismos soportes del servidor, hasta cinco, y cada vez se sacaba el
# texto de todas sus hojas para quedarse con unas 7.000 letras. Medido con un PDF armado
# de 300 hojas: 24 segundos por archivo y por glosa.
#
# Los mismos bytes dan el mismo texto: se recuerda por la huella del archivo mientras el
# motor esté prendido. También el OCR que ya respondió, que es una llamada de pago. No
# se recuerda lo que salió vacío ni el OCR que no respondió: se vuelve a intentar.
_LEIDOS_MAX = 256
# Un texto más largo que esto no se guarda: ocuparía la memoria de muchos archivos.
_LEIDO_MAS_LARGO = 400_000
_LEIDOS: "OrderedDict[str, tuple[str, str]]" = OrderedDict()
_LEIDOS_CANDADO = threading.Lock()


def _huella_del_archivo(file_content: bytes) -> str:
    return hashlib.sha256(file_content).hexdigest()


def _ya_leido(clave: str) -> Optional[tuple[str, str]]:
    with _LEIDOS_CANDADO:
        leido = _LEIDOS.get(clave)
        if leido is not None:
            _LEIDOS.move_to_end(clave)
        return leido


def _recordar(clave: str, texto: str, metodo: str) -> None:
    if not (texto or "").strip() or len(texto) > _LEIDO_MAS_LARGO:
        return
    with _LEIDOS_CANDADO:
        _LEIDOS[clave] = (texto, metodo)
        _LEIDOS.move_to_end(clave)
        while len(_LEIDOS) > _LEIDOS_MAX:
            _LEIDOS.popitem(last=False)


def olvidar_lo_leido() -> None:
    """Borra lo recordado (las pruebas, y quien cambie la forma de leer)."""
    with _LEIDOS_CANDADO:
        _LEIDOS.clear()


# Lo que entra en el texto de un PDF de más de cuatro hojas: las dos primeras hojas
# (hasta 3.000 letras), el comienzo de las del medio (2.000) y las dos últimas (2.000).
_LETRAS_DEL_INICIO = 3000
_LETRAS_DEL_MEDIO = 2000
_LETRAS_DEL_FIN = 2000


def _armar_el_texto(total: int, leer_hoja: Callable[[int], str]) -> str:
    """El texto del PDF, pidiendo SOLO las hojas que entran en él.

    03-12-2026: antes se sacaba el texto de todas las hojas y después se recortaba. El
    resultado es el mismo, letra por letra
    (`tests/test_services/test_los_soportes_se_leen_una_sola_vez.py`)."""

    def hoja(i: int) -> str:
        return f"\n--- PÁG {i + 1} ---\n{leer_hoja(i)}"

    if total <= 0:
        return ""
    if total <= 4:
        return "".join(hoja(i) for i in range(total))

    inicio = hoja(0) + hoja(1)
    # Del medio solo cuentan las primeras 2.000 letras: se lee hasta llenarlas.
    medio = ""
    for i in range(2, total - 2):
        if len(medio) >= _LETRAS_DEL_MEDIO:
            break
        medio += hoja(i)
    fin = hoja(total - 2) + hoja(total - 1)

    # Presupuesto: 3000 caracteres al inicio + 2000 del medio + 2000 al final
    return (
        inicio[:_LETRAS_DEL_INICIO]
        + "\n...[PÁGINAS INTERMEDIAS OMITIDAS PARA AHORRAR MEMORIA DE IA]...\n"
        + medio[:_LETRAS_DEL_MEDIO]
        + "\n...\n"
        + fin[:_LETRAS_DEL_FIN]
    )


class PdfService:
    """
    Servicio dedicado exclusivamente a la extracción y procesamiento
    de texto desde archivos PDF.
    """

    async def extraer(self, file_content: bytes) -> str:
        """
        Ejecuta la extracción de forma asíncrona.
        Al usar run_in_executor evitamos bloquear el event loop de FastAPI
        mientras el servidor lee PDFs pesados (evita que el servidor se "congele" para otros usuarios).

        El mismo archivo (los mismos bytes) no se lee dos veces mientras el motor esté
        prendido (03-12-2026).
        """
        clave = "texto:" + _huella_del_archivo(file_content)
        leido = _ya_leido(clave)
        if leido is not None:
            return leido[0]
        loop = asyncio.get_running_loop()
        texto = await loop.run_in_executor(None, self._procesar_pdf_sync, file_content)
        _recordar(clave, texto, "nativo")
        return texto

    def _procesar_pdf_sync(self, file_content: bytes) -> str:
        """
        Lógica síncrona real de extracción usando pdfplumber y PyPDF2 como respaldo.

        Estrategia para no saturar el prompt de la IA: de un PDF de más de cuatro hojas
        se priorizan las primeras 2 (encabezados/paciente) y las últimas 2
        (firmas/totales), con el comienzo de las del medio (`_armar_el_texto`).
        """
        try:
            # Intento primario con pdfplumber (excelente para extraer tablas de facturas)
            return self._con_pdfplumber(file_content)
        except Exception as e:
            logger.warning(f"Fallo pdfplumber, usando PyPDF2 como respaldo: {e}")
            # Fallback con PyPDF2 (más rápido, útil si el PDF está corrupto para pdfplumber)
            try:
                return self._con_pypdf2(file_content)
            except Exception as e2:
                # Si ambos fallan (archivo corrupto o no-PDF) devolvemos texto
                # vacío en vez de propagar. El caller decide si pedir OCR.
                logger.error(f"Fallo también PyPDF2: {e2}. Retornando vacío.")
                return ""

    @staticmethod
    def _con_pdfplumber(file_content: bytes) -> str:
        with pdfplumber.open(io.BytesIO(file_content)) as pdf:
            hojas = pdf.pages

            def leer_hoja(i: int) -> str:
                page = hojas[i]
                txt = page.extract_text() or ""
                # Extraer tablas si las hay
                for table in page.extract_tables() or []:
                    for row in table:
                        txt += (
                            " | ".join([str(c).replace("\n", " ") if c else "" for c in row]) + "\n"
                        )
                return txt

            return _armar_el_texto(len(hojas), leer_hoja)

    @staticmethod
    def _con_pypdf2(file_content: bytes) -> str:
        reader = PyPDF2.PdfReader(io.BytesIO(file_content))
        return _armar_el_texto(len(reader.pages), lambda i: reader.pages[i].extract_text() or "")

    async def extraer_con_ocr(
        self,
        file_content: bytes,
        anthropic_api_key: str = "",
        anthropic_model: str = "claude-sonnet-5",
        gemini_api_key: str = "",
        gemini_model: str = None,
        con_pago: bool = True,
    ) -> tuple[str, str]:
        """Intenta extracción nativa; si el texto es pobre intenta OCR via
        Anthropic, y si Anthropic falla (sin créditos, 401, etc.) hace
        fallback a Gemini PDF nativo (gratis).

        Retorna (texto, metodo) donde metodo ∈
        {"nativo", "anthropic-vision", "gemini-pdf", "vacio"}.

        `con_pago=False` (P-87, 09-12-2026): no se manda a leer a Anthropic ni a
        Gemini, que se pagan cuando hay clave. Queda el texto nativo, o lo que ya
        se leyó antes de este mismo archivo, que no se vuelve a pagar.
        """
        texto = await self.extraer(file_content)
        texto_real = texto_sin_marcas_de_pagina(texto)

        if len(texto_real) >= UMBRAL_TEXTO_MINIMO:
            return texto, "nativo"

        # El OCR que ya respondió para este archivo no se vuelve a pagar (03-12-2026).
        clave_ocr = "ocr:" + _huella_del_archivo(file_content)
        leido = _ya_leido(clave_ocr)
        if leido is not None:
            return leido

        if not con_pago:
            logger.info(
                f"PDF escaneado ({len(texto_real)} letras con texto): su lectura se paga y "
                "este análisis no es un caso difícil (P-87); no se manda a leer."
            )
            return texto, "vacio"

        gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "")

        if anthropic_api_key:
            logger.info(
                f"PDF parece escaneado ({len(texto_real)} chars nativos). "
                f"Probando Anthropic vision…"
            )
            try:
                texto_ocr = await self._ocr_anthropic(
                    file_content, anthropic_api_key, anthropic_model
                )
                if texto_ocr and len(texto_ocr.strip()) > len(texto_real):
                    _recordar(clave_ocr, texto_ocr, "anthropic-vision")
                    return texto_ocr, "anthropic-vision"
            except Exception as e:
                logger.warning(f"OCR anthropic falló: {e}. Probando Gemini PDF nativo.")

        if gemini_api_key:
            try:
                from app.core.config import modelo_gemini_vigente

                texto_ocr = await self._ocr_gemini(
                    file_content, gemini_api_key, modelo_gemini_vigente(gemini_model)
                )
                if texto_ocr and len(texto_ocr.strip()) > len(texto_real):
                    _recordar(clave_ocr, texto_ocr, "gemini-pdf")
                    return texto_ocr, "gemini-pdf"
            except Exception as e:
                # Cortacircuito (03-09-2026): un corte de red NO se traga.
                # Antes esto seguía de largo y el dictamen salía argumentado
                # sobre soportes que nadie leyó. Ahora la glosa se detiene.
                if _es_corte_de_red(e):
                    raise ErrorOCR(
                        f"OCR de Gemini cortado por red ({type(e).__name__}: {str(e)[:200]})"
                    ) from e
                logger.error(f"OCR gemini falló: {e}")

        if not anthropic_api_key and not gemini_api_key:
            logger.warning(
                f"PDF con texto pobre ({len(texto_real)} chars) y sin ANTHROPIC_API_KEY ni GEMINI_API_KEY; "
                "devolviendo lo extraído nativamente."
            )
        return texto, "vacio"

    async def _ocr_gemini(self, pdf_bytes: bytes, api_key: str, model: str) -> str:
        """OCR vía Gemini PDF nativo (gratis en tier free)."""
        from app.services.gemini_service import GeminiService

        prompt = (
            "Transcribe fielmente todo el contenido textual de este documento PDF. "
            "Mantén la estructura (tablas, encabezados, filas). No resumas. No interpretes. "
            "Entrega solo el texto transcrito, sin preámbulos."
        )
        gem = GeminiService(api_key=api_key, default_model=model, timeout=180.0)
        texto, _modelo = await gem.completar(
            system="Eres un OCR fiel. Transcribe sin interpretar.",
            user=prompt,
            max_tokens=8000,
            temperature=0.0,
            pdfs_raw=[("documento.pdf", pdf_bytes)],
        )
        return texto or ""

    async def _ocr_anthropic(self, pdf_bytes: bytes, api_key: str, model: str) -> str:
        """Envía el PDF a Claude como document base64 y pide la transcripción."""
        if len(pdf_bytes) > 32 * 1024 * 1024:  # 32 MB limit Anthropic PDFs
            raise RuntimeError("PDF excede 32 MB, no se puede enviar a Anthropic")

        pdf_b64 = base64.b64encode(pdf_bytes).decode("ascii")
        prompt = (
            "Transcribe fielmente todo el contenido textual de este documento PDF. "
            "Mantén la estructura (tablas, encabezados, filas). No resumas. No interpretes. "
            "Si hay tablas con columnas: FACTURA, CÓDIGO GLOSA, VALOR OBJETADO, OBSERVACIÓN, "
            "preserva el orden de las columnas separando con ' | '. "
            "Entrega solo el texto transcrito, sin preámbulos ni comentarios adicionales."
        )

        _timeout = httpx.Timeout(connect=15.0, read=180.0, write=60.0, pool=10.0)
        async with httpx.AsyncClient(timeout=_timeout) as client:
            resp = await postear_async(
                {
                    "model": model,
                    "max_tokens": 8000,
                    **temperatura_si_aplica(model, 0.0),
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "document",
                                    "source": {
                                        "type": "base64",
                                        "media_type": "application/pdf",
                                        "data": pdf_b64,
                                    },
                                },
                                {"type": "text", "text": prompt},
                            ],
                        }
                    ],
                },
                api_key=api_key,
                timeout=_timeout,
                cliente=client,
            )
            data = resp.json()
            if "content" in data and data["content"]:
                # 10-11-2026: todos los bloques de texto, no solo el primero
                # (`texto_de_la_respuesta`).
                return texto_de_la_respuesta(data)
            err = data.get("error", {}).get("message", str(data)[:400])
            raise RuntimeError(f"Anthropic OCR error: {err}")
