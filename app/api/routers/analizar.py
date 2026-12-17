"""Endpoint /analizar — entrada principal del motor de glosas (R53 P1).

Extraído de app/main.py (era ~365 LOC). Maneja:
  - Validación de input (GlosaInput)
  - Extracción de PDFs adjuntos (con OCR opcional vía Claude Vision)
  - Pre-lookup de tarifa pactada (TA*) para evitar tokens innecesarios
  - Llamada al GlosaService (IA + few-shots de plantillas Gold)
  - Generación de banner de tarifa + dictamen de aceptación si aplica
  - Persistencia (GlosaRecord) + snapshot de versión inicial
"""

import asyncio
import os
import re
from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.api.deps import get_usuario_actual, get_auditor_o_superior
from app.core.config import get_settings
from app.core.logging_utils import logger, set_request_id
from app.core.rate_limit import limiter
from app.database import get_db
from app.models.db import UsuarioRecord
from app.models.schemas import (
    CopiaAlGrupoIn,
    CopiaAlGrupoOut,
    EscritoParaCopiar,
    EscritoParaCopiarEntrada,
    GlosaGuardadaSinFactura,
    GlosaInput,
    GlosaResult,
)
from app.repositories.contrato_repository import ContratoRepository
from app.repositories.glosa_repository import GlosaRepository
from app.services import tiempos_del_analisis
from app.services.glosa_ia_prompts import get_contrato
from app.services.glosa_service import (
    DictamenSinArgumentoError,
    GlosaSinDatosError,
    GlosaService,
    IANoDisponibleError,
    codigos_de_glosa,
    paciente_a_guardar,
    paciente_de_la_ficha,
    texto_con_error_de_proveedor,
)
from app.services.pdf_service import (
    ETIQUETA_ERROR_OCR,
    UMBRAL_TEXTO_MINIMO,
    ErrorOCR,
    texto_sin_marcas_de_pagina,
)
from app.services.reglas_casos_fno import clasificar_etapa_procesal, limpiar_ruido_glosa
from app.utils.moneda import parse_valor_cop
from app.utils.parsers_glosa import (
    _concepto_glosa,
    _de_referencia,
    _descripcion_servicio,
    _el_contrato_apartado,
    _extraer_cups_servicio,
    _extraer_valores_glosa,
    _generar_banner_tarifa_html,
    cobrado_y_pactado_de_la_glosa,
)
from app.services.tramos import _NO_EXISTE

router = APIRouter(tags=["analizar"])

cfg = get_settings()

MAX_ARCHIVOS = 10  # Límite de soportes PDF por glosa
MAX_BYTES_PDF = 15_000_000  # 15 MB por archivo
# Cuántos soportes auto-detectados del servidor inyectar al prompt.
# Limitamos a 3 PDFs y 5000 chars c/u para no romper memoria de Render Free.
# 28-09-2026: eran 3, en un orden fijo (historia clínica, RIPS, factura) que
# dejaba por fuera la epicrisis. Ahora el orden lo pone la causal (ver
# `escoger_soportes_para_el_dictamen`), y caben 5, como en el auditor forense.
MAX_SOPORTES_AUTO = 5
MAX_CHARS_POR_SOPORTE = 5_000
_EXTENSIONES_DE_TEXTO = (".json", ".xml", ".txt", ".csv")


# ── El número de factura que nadie escribió ──────────────────────────────
# 15-09-2026. El servidor de radicación tiene 822.164 archivos indexados y el
# motor los ignoraba: TODO el circuito de soportes —el inventario verificado,
# los folios del auditor forense, el texto de los PDF— arranca con el número de
# factura, y ese campo vive en un acordeón «Facturación (opcional)» cerrado por
# defecto. El gestor no lo ve, no lo llena, y el dictamen sale afirmando que los
# soportes están sin haber mirado un solo archivo. Los seis dictámenes de las
# tandas 3 y 4 salieron así.
#
# Acá se rescata el número del propio texto de la glosa, y no se adivina: se le
# pregunta al servidor por cada candidato y sólo se acepta si UNO responde con
# archivos. Si responden dos, no se elige ninguno (regla 6 del proyecto).
#
# 20-10-2026 (cuarta revisión en contra, p75) — no cualquier número del texto.
# Contaba cualquier número de 5 a 9 cifras, o cualquier HUS, y el índice
# decidía; pero el índice responde por el número, no por lo que el texto dice
# que es: «CUPS 514201 - COLECISTECTOMIA» caía en la llave de la HUS0000514201,
# y en una FA2702 la entidad nombra la OTRA factura, donde dice que ya se cobró.
# Desde fe241805 esa factura salía en el encabezado del escrito, en la relación
# de soportes y en la fecha del servicio. Ahora cuenta, y en este orden:
#   · la factura de LA FILA, que es segura: con HUS, la regla del aviso de la
#     otra fila (`facturas_de_la_fila`); sin HUS, la primera celda del texto si
#     es solo el número, o el número rotulado con que arranca el texto;
#   · solo si la fila no trae ninguna, un número sin HUS rotulado como factura
#     («FACTURA», «FACT», «FV», «N° FACTURA») en otra parte del texto. Puede ser
#     el que la entidad nombra en la observación: el escrito queda NO LISTO
#     hasta que el auditor lo escriba en el campo (`factura_por_confirmar`).
# Nunca un número que el texto da como CUPS o como un valor en pesos.
_RE_FACTURA_ROTULADA = re.compile(
    r"\b(?:FACTURA|FACT|FV)(?![A-ZÁÉÍÓÚÑ])\.?\s*"
    r"(?:(?:N[°ºO]|NRO|NUM(?:ERO)?)\.?\s*|[#:\-]\s*)*"
    r"(0*\d{5,9})\b",
    re.IGNORECASE,
)
_RE_SOLO_EL_ROTULO = re.compile(r"\s*(?:N[°ºO]\.?\s*(?:DE\s+)?)?", re.IGNORECASE)
_RE_CUPS_ROTULADO = re.compile(r"\bCUPS\b\W{0,3}(\d{4,9})\b", re.IGNORECASE)
_RE_MONTO_EN_PESOS = re.compile(r"\$\s*(\d[\d.,]*)")


def _cifras(numero: str) -> int:
    return int(re.sub(r"\D", "", numero or "") or 0)


def _el_texto_lo_da_por_otra_cosa(texto: str, inicio: int, fin: int) -> bool:
    """¿El número de `texto[inicio:fin]` es, según el texto, un CUPS o plata?

    CUPS: el que va rotulado («CUPS 514201») o el que encuentra en el resto
    del texto el lector de CUPS de la ruta (se le tapa el número que se está
    mirando: si no, lee la factura de la primera celda como CUPS). Plata: una
    de las cifras en pesos que trae el texto.
    """
    valor = _cifras(texto[inicio:fin])
    if any(_cifras(m.group(1)) == valor for m in _RE_CUPS_ROTULADO.finditer(texto)):
        return True
    tapado = texto[:inicio] + " " * (fin - inicio) + texto[fin:]
    cups, _ = _extraer_cups_servicio(tapado, "")
    if cups.isdigit() and int(cups) == valor:
        return True
    montos = {int(v) for v in _extraer_valores_glosa(texto).values() if v}
    montos |= {int(parse_valor_cop(m.group(1))) for m in _RE_MONTO_EN_PESOS.finditer(texto)}
    return valor in montos


def _facturas_candidatas(texto_glosa: str) -> tuple[list[str], bool]:
    """(los números que el texto da como factura, si son los de LA FILA).

    Ver la nota de arriba (p75). Sin repetir: «HUS0000538275» y «538275» son
    la misma factura.
    """
    from app.services.glosa_service import facturas_de_la_fila

    texto = texto_glosa or ""
    de_la_fila = list(facturas_de_la_fila(texto))
    primera = re.match(r"\s*(0*\d{5,9})[ ]*(?:[\t\r\n]|$)", texto)
    if primera and not _el_texto_lo_da_por_otra_cosa(texto, primera.start(1), primera.end(1)):
        de_la_fila.append(primera.group(1))
    rotuladas: list[str] = []
    for m in _RE_FACTURA_ROTULADA.finditer(texto):
        if _el_texto_lo_da_por_otra_cosa(texto, m.start(1), m.end(1)):
            continue
        arranca = bool(_RE_SOLO_EL_ROTULO.fullmatch(texto[: m.start()]))
        (de_la_fila if arranca else rotuladas).append(m.group(1))
    elegidas = de_la_fila or rotuladas
    vistas: dict[int, str] = {}
    for f in elegidas:
        vistas.setdefault(_cifras(f), f)
    return list(vistas.values()), bool(de_la_fila)


def es_la_factura_de_la_fila(texto_glosa: str, factura: str) -> bool:
    """¿`factura` es la que el texto da como la de LA FILA (la forma segura)?"""
    candidatas, de_la_fila = _facturas_candidatas(texto_glosa)
    return de_la_fila and _cifras(factura) in {_cifras(c) for c in candidatas}


def _factura_que_reconoce_el_servidor(texto_glosa: str, req_id: str) -> str:
    """El número de factura escrito en la glosa que el servidor sí tiene.

    Cadena vacía si no hay ninguno, si ninguno tiene archivos o si hay más de
    uno: sin certeza es mejor no mirar nada que mirar el expediente de otro
    paciente. Qué números cuentan: `_facturas_candidatas`.
    """
    if not texto_glosa:
        return ""
    candidatos, _ = _facturas_candidatas(texto_glosa)
    if not candidatos:
        return ""
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        indexador = get_indexer()
    except Exception as e:  # noqa: BLE001 - sin índice no hay nada que rescatar
        logger.warning(f"[{req_id}] Indexador no disponible para rescatar la factura: {e}")
        return ""
    con_archivos: list[str] = []
    for cand in dict.fromkeys(candidatos):
        try:
            if indexador.lookup(cand):
                con_archivos.append(cand)
        except Exception:  # noqa: BLE001  # adorno: un candidato malo no tumba la búsqueda; se sigue con el siguiente
            continue
        if len(con_archivos) > 1:
            break
    if len(con_archivos) != 1:
        if con_archivos:
            logger.info(
                f"[{req_id}] El texto trae {len(con_archivos)} facturas que el "
                "servidor reconoce: no se elige ninguna."
            )
        return ""
    logger.info(
        f"[{req_id}] Factura rescatada del texto de la glosa: {con_archivos[0]} "
        "(el campo venía vacío)."
    )
    return con_archivos[0]


def _factura_del_concepto_del_libro(
    db: Session, concepto_id: Optional[str], texto_glosa: str, req_id: str
) -> str:
    """La factura del concepto de la glosa del libro que contesta este análisis.

    07-12-2026. El concepto es el que escogió el gestor en la lista de conceptos
    (`concepto_id`) o el de la fila del DGH pegada, por el número del concepto de su
    segunda columna, con las reglas de PN-61: un concepto guardado con ese número, de
    una sola factura y con el mismo código de glosa. Si no se puede probar, no hay
    factura (no se adivina).

    La ruta ya usaba ese concepto para guardar el escrito en su glosa del libro
    (PN-82, `_persistir_y_responder`), pero solo al final: el escrito se escribía sin
    la factura, sin sus soportes y sin la fecha del RIPS. El 07-12, en el PC, 35
    análisis (34 de FAMISANAR) llegaron así, y el 01-12 otros 148 del Dispensario
    (`MEDIR_TIEMPOS_DE_ANALIZAR`).
    """
    from app.services import respuesta_del_concepto as _rdc

    # El escogido en la lista. Se nombra aparte: las pruebas del anti-duplicado
    # (`test_el_lote_entrego_17_de_22.py`) buscan en este archivo la primera pregunta por
    # el renglón escogido, y esa tiene que ser la suya.
    escogido = str(concepto_id or "").strip()
    try:
        if escogido:
            concepto = _rdc.concepto_de_la_glosa_del_libro(db, escogido)
        else:
            concepto = _rdc.concepto_que_nombra_el_texto(db, texto_glosa, "")
    except Exception as e:  # noqa: BLE001 — sin el concepto se analiza como siempre
        logger.warning(f"[{req_id}] No se pudo ver el concepto del libro: {e}")
        return ""
    factura = str(getattr(concepto, "factura", "") or "").strip() if concepto else ""
    if not any(c.isdigit() for c in factura):
        return ""
    logger.info(
        f"[{req_id}] Factura del concepto {concepto.id} de la glosa GL-{concepto.glosa_id} "
        f"del libro: {factura} (el campo venía vacío y el texto no la daba)."
    )
    return factura


# Lo que ve el auditor cuando el análisis se cae por dentro. 24-10-2026: decía
# «Error procesando análisis: <el error de Python>», y el auditor no sabía si
# el problema era lo que había escrito. El error de verdad queda en el
# registro del servidor, con su traza (`logger.error(..., exc_info=True)`).
ERROR_INTERNO_DEL_ANALISIS = (
    "El motor tuvo un error interno al analizar esta glosa; no es un problema de lo "
    "que usted escribió. Vuelva a intentar una vez; si se repite, mande al chat un "
    "pantallazo de este aviso."
)

# Cómo se llama cada campo del formulario en la pantalla.
_NOMBRE_DEL_CAMPO = {
    "eps": "EPS / Entidad pagadora",
    "etapa": "Etapa",
    "tabla_excel": "Texto de la glosa",
    "fecha_radicacion": "F. Radicación",
    "fecha_recepcion": "F. Recepción",
    "numero_factura": "N° Factura",
    "numero_radicado": "N° de radicado",
    "valor_aceptado": "Valor aceptado",
    "tono": "Tono",
}


def _mensaje_de_validacion(e: Exception) -> str:
    """El error del formulario en palabras del auditor, para la pantalla.

    30-09-2026, caso 3 de la prueba del auditor (fechas al revés): la pantalla
    mostró «1 validation error for GlosaInput Value error, … input_value={…}
    … https://errors.pydantic.dev/…» — en inglés, con los nombres internos de
    los campos y con parte de lo escrito en el formulario. El detalle técnico
    se queda en el registro del servidor.
    """
    from pydantic import ValidationError

    if not isinstance(e, ValidationError):
        return "No se pudo leer el formulario. Revise los campos y vuelva a analizar."
    partes: list[str] = []
    for err in e.errors():
        if err.get("type") == "value_error":
            # Los que escribimos nosotros (el de las fechas): ya van en español.
            partes.append(re.sub(r"^Value error,\s*", "", str(err.get("msg") or "")).strip())
        else:
            campo = str((err.get("loc") or ("",))[-1])
            partes.append(f"Revise el campo «{_NOMBRE_DEL_CAMPO.get(campo, campo)}».")
    return " ".join(dict.fromkeys(p for p in partes if p)) or (
        "No se pudo leer el formulario. Revise los campos y vuelva a analizar."
    )


def _clave_del_nombre(nombre: str) -> str:
    """El nombre de un archivo, para saber si dos son el mismo (MP-04).

    Sin mayúsculas y sin la extensión .pdf (aunque venga repetida, como la deja
    Windows con las extensiones escondidas). La extensión solo se le quita al
    PDF: el servidor nombra el RIPS y el XML con el número de la factura
    («HUS538275.json»), y un PDF subido con ese mismo número no es el RIPS.

    El « (1)» que el navegador le pone a un archivo con un nombre que ya tenía
    no se quita (segunda revisión en contra de MP-04, 19-10): «soporte.pdf» y
    «soporte (1).pdf» bajados del mismo portal suelen ser dos documentos
    distintos. Contra el servidor, la copia renombrada así se reconoce por su
    texto (`_huella_del_texto`), no por el nombre.
    """
    n = re.sub(r"\s+", " ", str(nombre or "")).strip().lower()
    return re.sub(r"(?:\.pdf)+$", "", n).strip()


def _inventario_de_soportes(
    numero_factura: Optional[str],
    req_id: str,
    adjuntados: tuple[str, ...] | list[str] = (),
    notas: tuple[str, ...] | list[str] = (),
) -> str:
    """La lista EXACTA de soportes del expediente, para el prompt del dictamen.

    19-08-2026, segunda vuelta. La tabla «RELACIÓN DE SOPORTES APORTADOS» ya
    sale del expediente real, pero la ARGUMENTACIÓN —que es el texto que se
    radica— seguía inventando. En la factura HUS468334, respondiendo una glosa
    por «ausencia de soportes de la CONSULTA DE URGENCIAS», la IA escribió:

        «LA FACTURA HUS468334 INCLUYE LA FACTURA ELECTRÓNICA, AUTORIZACIÓN
         PREVIA, EPICRISIS, ..., DESCRIPCIÓN QUIRÚRGICA, RIPS JSON Y CUV»

    Ni la autorización previa ni la descripción quirúrgica están en ese
    expediente — y era una consulta de urgencias, no hubo cirugía. El propio
    dictamen se contradecía: el texto afirmaba documentos que su tabla no
    listaba. Si la EPS lo revisa, la glosa se ratifica.

    El prompt ya prohíbe inventar normas y estimar tarifas, pero no decía nada
    de los soportes. En vez de tocar el prompt global, se le pasa el inventario
    verificado como DATO DEL CASO, que es lo que es.

    Devuelve "" si no hay factura o no hay expediente indexado — y ahí el
    dictamen no puede afirmar nada, que es lo correcto.

    `adjuntados`: los PDF que el gestor subió en esta respuesta. Desde MP-04
    (19-10, «P-75 - se suma») se suman a los del servidor, así que entran a la
    lista: antes decía «ni uno más» y le prohibía a la IA nombrar el documento
    que el gestor acababa de subir (revisión en contra de MP-04). Los que ya
    están en el servidor con el mismo nombre no se repiten. Entre lo subido no
    se junta nada: «soporte.pdf» y «soporte (1).pdf» le llegaron los dos a la
    IA, y se nombran los dos (segunda revisión, 19-10).

    `notas`: lo del servidor que no se pudo leer (`_nota_de_lo_que_no_se_leyo`).
    Va aquí y no al final de lo del servidor, donde el recorte la quitaba
    primero (tercera revisión en contra de MP-04, 19-10, hallazgo 23): el
    inventario no se recorta nunca.
    """
    if not numero_factura:
        return ""
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        soportes = get_indexer().lookup(numero_factura) or []
    except Exception as e:  # noqa: BLE001 - sin índice se sigue, solo sin lista
        logger.warning(f"[{req_id}] No se pudo listar soportes para el prompt: {e}")
        return ""
    if not soportes:
        return ""

    from app.services.glosa_service import GlosaService

    nombres: list[str] = []
    for sop in soportes:
        documento = GlosaService._MARCO_LEGAL_SOPORTE.get(sop.get("tipo") or "", (None,))[0]
        etiqueta = (
            f"{documento} ({sop.get('nombre_archivo')})"
            if documento
            else str(sop.get("nombre_archivo") or "")
        )
        if etiqueta and etiqueta not in nombres:
            nombres.append(etiqueta)

    del_servidor = {_clave_del_nombre(sop.get("nombre_archivo") or "") for sop in soportes}
    de_mas = 0
    for nombre in adjuntados or ():
        clave = _clave_del_nombre(nombre)
        if clave and clave not in del_servidor:
            del_servidor.add(clave)
            nombres.append(f"{nombre} (adjuntado por el gestor en esta respuesta)")
            de_mas += 1

    listado = "\n".join(f"  {i}. {n}" for i, n in enumerate(nombres, 1))
    origen = (
        f"Verificado en el servidor de radicación para la factura {numero_factura}, "
        f"más {'el PDF' if de_mas == 1 else f'los {de_mas} PDF'} que el gestor adjuntó a "
        "esta respuesta. "
        if de_mas
        else f"Verificado en el servidor de radicación para la factura {numero_factura}. "
    )
    return (
        "═══ SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE ═══\n"
        f"{origen}"
        f"Son estos {len(nombres)}, ni uno más:\n"
        f"{listado}\n\n"
        + "".join(f"{nota}\n\n" for nota in notas or ())
        + "REGLA DE ESTE CASO: cuando enumeres los soportes aportados, nombra "
        "ÚNICAMENTE los de esta lista, con estas palabras. NO menciones ningún "
        "otro documento —ni autorización previa, ni descripción quirúrgica, ni "
        "registro anestésico, ni ningún otro— porque NO se aportó. Afirmar que "
        "se remitió un documento que no está es lo que hace que la EPS ratifique "
        "la glosa.\n"
        "═══ FIN DEL INVENTARIO ═══\n"
    )


def _filas_del_mismo_servicio(db, codigo_glosa, etapa, cups):
    """Las filas guardadas con el mismo código de glosa, etapa y CUPS. Sin
    CUPS, solo las que tampoco lo tienen (15-09-2026: no se adivina)."""
    from sqlalchemy import or_ as _or

    from app.models.db import GlosaRecord as _GR

    q = db.query(_GR).filter(_GR.codigo_glosa == codigo_glosa).filter(_GR.etapa == etapa)
    if cups:
        return q.filter(_GR.cups_servicio == cups)
    return q.filter(_or(_GR.cups_servicio.is_(None), _GR.cups_servicio == ""))


def _fila_con_la_misma_factura(q, factura: str):
    """La fila más reciente de `q` con el mismo número de factura, escrito como
    sea: «547913» y «HUS0000547913» son la misma factura."""
    from app.models.db import GlosaRecord as _GR

    numero = _cifras(factura)
    if not numero:
        return None
    for fila in q.filter(_GR.factura.like(f"%{numero}%")).order_by(_GR.creado_en.desc()):
        if _cifras(fila.factura) == numero:
            return fila
    return None


def fila_que_se_puede_reutilizar(
    db, numero_factura, codigo_glosa, etapa, cups, texto="", factura_por_confirmar=""
):
    """La glosa ya guardada que este análisis puede ACTUALIZAR, o None.

    El anti-duplicado existe para un caso concreto: el auditor abre una glosa
    ya respondida y le vuelve a dar Analizar. Entonces se actualiza la fila en
    vez de crear otra.

    15-09-2026 — tenía un hueco que costaba dictámenes. Cuando de un concepto
    no se lograba leer el CUPS, la búsqueda se hacía sólo por factura + código
    de glosa + etapa, y se llevaba por delante la fila de OTRO renglón de la
    misma factura: le borraba al auditor el dictamen ya generado y encima se
    quedaba con el CUPS ajeno. Pasó en la factura HUS0000549506, donde el
    concepto del CUPS 120B01 pisó al del 881202 (los dos son TA5801).

    Sin CUPS no hay forma de probar que sean el mismo servicio, y la regla del
    proyecto es que no se adivina: si la fila guardada sí tiene CUPS, es de
    otro renglón y se deja en paz.

    20-10-2026 (quinta revisión en contra): la factura que el motor saca del
    texto y está por confirmar se guarda SIN factura. Si no hay fila con esa
    factura, se reutiliza la que quedó sin factura con el mismo código, etapa,
    CUPS y el MISMO texto: es la misma glosa. Sin esto, escribir la factura en
    el campo y volver a analizar (lo que pide el aviso) la dejaba dos veces, y
    la plata se contaba doble.

    20-10-2026 (sexta revisión en contra) — la fila sin factura, solo si el
    texto nombra la factura. Se tomaba cualquier fila sin factura del mismo
    texto, y dos glosas distintas con el mismo texto de plantilla («SE GLOSA
    MAYOR VALOR COBRADO…», sin factura, como GL-4961) quedaban en una sola
    fila: la segunda le pisaba a la primera la plata, el estado, el código y
    la factura, y se quedaba con su radicado. Sin una factura no hay con qué
    probar que sean la misma glosa, y no se adivina. Ahora, después de la
    búsqueda por la factura del campo, y siempre con el MISMO texto:
      · primero la fila que YA tiene la factura de este análisis (la del campo
        o la por confirmar, `factura_por_confirmar`), escrita como sea, y la
        conserva. Antes, con la por confirmar solo se miraban las filas sin
        factura: volver a pegar con el campo vacío una glosa guardada con su
        factura dejaba otra fila, y lo glosado salía doble. Con otro texto no:
        la por confirmar puede ser la OTRA factura que nombra la entidad (en
        una FA2702, donde dice que ya se cobró), y no se le pisa la plata;
      · después la fila sin factura, solo si el texto nombra UNA factura con
        la regla de MP-07 (`_facturas_candidatas`; es el mismo texto de la fila
        guardada) y es la de este análisis. Si el texto no nombra ninguna, o
        nombra varias, sale una fila nueva.

    20-10-2026 (segunda vuelta de la sexta revisión) — el análisis sin
    factura. Si el campo va vacío y el servidor no reconoce la factura del
    texto (es de 2025, o el índice no responde), no hay ni la del campo ni la
    por confirmar, y se creaba otra fila sin factura cada vez que el gestor le
    volvía a dar Analizar: lo glosado salía doble. Ahora, en ese caso, cuenta
    como la de este análisis la ÚNICA factura que el texto nombra con la misma
    regla (`_facturas_candidatas`): es el mismo texto de la fila guardada, así
    que la factura coincide. Si el texto no nombra ninguna o nombra varias,
    sigue saliendo una fila nueva. Con la factura en el campo o por confirmar
    se sigue exigiendo que coincida: si no, la fila sin factura puede ser otra
    glosa y no se le pisa la plata (la respuesta la nombra, ver
    `glosa_sin_factura_del_mismo_texto`).
    """
    if not codigo_glosa:
        return None

    from sqlalchemy import or_ as _or

    from app.models.db import GlosaRecord as _GR

    q = _filas_del_mismo_servicio(db, codigo_glosa, etapa, cups)
    if numero_factura:
        fila = q.filter(_GR.factura == numero_factura).order_by(_GR.creado_en.desc()).first()
        if fila is not None:
            return fila
    if not (texto or "").strip():
        return None
    nombradas, _ = _facturas_candidatas(texto)
    la_de_este_analisis = numero_factura or factura_por_confirmar
    if not _cifras(la_de_este_analisis) and len(nombradas) == 1:
        la_de_este_analisis = nombradas[0]
    if not _cifras(la_de_este_analisis):
        return None
    del_mismo_texto = q.filter(_GR.texto_glosa_original == texto)
    fila = _fila_con_la_misma_factura(del_mismo_texto, la_de_este_analisis)
    if fila is not None:
        return fila
    if len(nombradas) != 1 or _cifras(nombradas[0]) != _cifras(la_de_este_analisis):
        return None
    return (
        del_mismo_texto.filter(_or(_GR.factura.is_(None), _GR.factura == ""))
        .order_by(_GR.creado_en.desc())
        .first()
    )


def glosa_sin_factura_del_mismo_texto(db, glosa, etapa, cups):
    """La OTRA glosa guardada sin factura con el mismo código, etapa, CUPS y
    texto que `glosa` (la que se acaba de guardar), o None.

    20-10-2026 (segunda vuelta de la sexta revisión) — en una FA2702 sin HUS,
    la factura por confirmar es la OTRA (donde la entidad dice que ya se
    cobró). El gestor escribe la buena, como pide el aviso, y vuelve a
    analizar: la fila sin factura del primer análisis no se reutiliza, porque
    con el mismo texto dos glosas distintas pueden nombrar la misma otra
    factura, y juntarlas le pisaría la plata a la primera. Lo decide Yesid;
    mientras tanto no se toca lo guardado y la respuesta la nombra, para que
    el gestor vea que, si es la misma glosa, lo glosado sale doble. Vale igual
    para el texto de plantilla que no nombra factura (dos filas, como antes de
    df9bd89b). Es un dato: no cambia ni el escrito ni la plata.
    """
    from sqlalchemy import or_ as _or

    from app.models.db import GlosaRecord as _GR

    texto = getattr(glosa, "texto_glosa_original", None) or ""
    if not getattr(glosa, "codigo_glosa", None) or not texto.strip():
        return None
    otra = (
        _filas_del_mismo_servicio(db, glosa.codigo_glosa, etapa, cups)
        .filter(_GR.texto_glosa_original == texto)
        .filter(_or(_GR.factura.is_(None), _GR.factura == ""))
        .filter(_GR.id != glosa.id)
        .order_by(_GR.creado_en.desc())
        .first()
    )
    if otra is None:
        return None
    return GlosaGuardadaSinFactura(
        id=otra.id,
        estado=otra.estado,
        valor_objetado=float(otra.valor_objetado or 0),
        valor_aceptado=float(otra.valor_aceptado or 0),
        codigo_respuesta=otra.codigo_respuesta or None,
    )


async def _pdfs_del_servidor_para_forense(
    numero_factura: Optional[str],
    req_id: str,
) -> list[tuple[str, bytes]]:
    """Los PDF del expediente de la factura, en crudo, para el auditor forense.

    19-08-2026. Yesid: «que el auditor forense esté anclado en analizar glosa,
    porque es exactamente lo que se le pide que haga».

    El pre-pass forense ya existía, pero solo miraba los PDF que el auditor
    subía a mano. Los soportes que el indexador encuentra en el servidor de
    radicación se leían como TEXTO plano y nunca llegaban al forense — que es
    justo el que sabe citar folios. Con esto, responder una glosa de una
    factura radicada ya no depende de que alguien busque los PDF y los adjunte.

    Devuelve lista vacía —nunca revienta— si no hay factura, no hay índice o
    no hay ningún PDF legible.
    """
    if not numero_factura:
        return []
    try:
        from app.services.auditor_forense import escoger_soportes_para_forense
        from app.services.soportes_autodiscovery_service import get_indexer

        soportes = get_indexer().lookup(numero_factura) or []
    except Exception as e:  # noqa: BLE001 - sin soportes se sigue, solo sin folios
        logger.warning(f"[{req_id}] Indexador soportes no disponible para forense: {e}")
        return []
    if not soportes:
        return []

    elegidos, omitidos = escoger_soportes_para_forense(soportes)
    crudos: list[tuple[str, bytes]] = []
    for sop in elegidos:
        try:
            if os.path.getsize(sop["ruta"]) > MAX_BYTES_PDF:
                continue
            with open(sop["ruta"], "rb") as fh:
                crudos.append((sop.get("nombre_archivo") or "soporte.pdf", fh.read()))
        except OSError as e:
            logger.warning(f"[{req_id}] No se pudo leer {sop.get('ruta')}: {e}")
    if crudos:
        logger.info(
            f"[{req_id}] Forense: {len(crudos)} PDF del servidor "
            f"({len(omitidos)} sin abrir de {len(soportes)} soportes)"
        )
    return crudos


def _huella_del_texto(texto: str) -> str:
    """La huella del texto ENTERO, sin marcas de página, mayúsculas, tildes,
    espacios ni signos: dos copias del mismo PDF dan la misma aunque se llamen
    distinto. Vacía si no hay texto.

    Segunda revisión en contra de MP-04 (19-10): antes eran las primeras 1.500
    letras. La página 1 de una historia de 12, subida sola, daba la misma
    huella que la historia completa del servidor, y la IA se quedaba sin las
    evoluciones. Una copia es el mismo texto de punta a punta.
    """
    import hashlib
    import unicodedata

    limpio = unicodedata.normalize("NFKD", texto_sin_marcas_de_pagina(texto or "")).lower()
    limpio = re.sub(r"[\W_]+", "", limpio)
    return hashlib.sha256(limpio.encode("utf-8")).hexdigest() if limpio else ""


# El OCR de un escaneado del servidor cuando el gestor ya subió algo con texto:
# hasta un minuto por documento. Si se pasa, o si la red se corta, el análisis
# sigue sin ese documento y lo dice; la IA tiene lo subido. Sin nada subido con
# texto rige el cortacircuito del 03-09: la glosa se detiene. (Segunda revisión
# en contra de MP-04, 19-10. El minuto lo propuso Claude: es lo que espera la
# narración en vivo antes de cerrarse sin noticias.)
_ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S = 60.0


def _rotulo_de_la_copia(tipo: str, nombre: str, subido: str) -> str:
    """El rótulo de un soporte del servidor que no se lee porque es lo mismo
    que subió el gestor. Sin texto debajo: el texto ya va arriba, con el rótulo
    del subido. Con él, el motor sabe de qué tipo es lo subido aunque su nombre
    no lo diga («Soportes 538275.pdf» es la historia clínica)."""
    return f"\n\n═══ SOPORTE AUTO ({tipo}): {nombre} ═══ (el mismo texto de «{subido}», que va arriba)\n"


def _nota_de_lo_que_no_se_leyo(nombre: str, motivo: str, con_el_forense: bool = False) -> str:
    """Lo que se le dice a la IA de un escaneado del servidor que no se pudo
    leer. Va en el inventario (`_inventario_de_soportes`), sin rótulo
    «═══ SOPORTE AUTO», que diría que sí lo leyó.

    `con_el_forense`: el auditor forense sí recibió ese PDF y su mapa de
    folios, leído del PDF (no el que arma Groq con el texto), va en el prompt.
    Ahí «no afirmes lo que dice» chocaba con el mapa (tercera revisión en
    contra de MP-04, 19-10, hallazgo 24).
    """
    inicio = (
        f"(Del servidor de radicación no se pudo leer el texto de «{nombre}»: es un "
        f"escaneado y su lectura {motivo}. Está en el expediente; "
    )
    if con_el_forense:
        return inicio + (
            "no tienes su texto, pero el auditor forense sí revisó sus folios: de ese "
            "documento afirma solo lo que diga el mapa de folios.)"
        )
    return inicio + "no afirmes lo que dice.)"


#: P-87 (Yesid, 09-12-2026, G-73: «R: de acuerdo con las 54»; lo propuesto: «La
#: lectura de pago del servidor solo en el caso complejo (PN-44); en lo demás, lo
#: subido y la lectura gratuita»). Lo que se le dice a la IA de un escaneado del
#: servidor que no se mandó a leer (`_nota_de_lo_que_no_se_leyo`).
_LECTURA_SOLO_EN_EL_CASO_DIFICIL = "se paga, y este análisis no es un caso difícil"


def _aviso_de_lo_que_no_se_pago(nombres: list[str]) -> str:
    """Para «Revisado»: los escaneados del servidor que no se mandaron a leer
    porque la lectura se paga y el caso no es difícil (P-87)."""
    lista = ", ".join(f"«{n}»" for n in nombres[:5]) + (" y otros" if len(nombres) > 5 else "")
    cuantos = "un escaneado" if len(nombres) == 1 else f"{len(nombres)} escaneados"
    return (
        f"Del servidor de radicación no se leyó el texto de {cuantos} ({lista}): esa "
        "lectura se paga, y la IA de pago es solo para el caso difícil (decisión del "
        "09-12-2026, P-87). Si lo necesita, súbalo usted en «Analizar glosa», o pida a "
        "administración el análisis con «IA de pago». El escrito no afirma lo que dice."
    )


def _aviso_de_lo_que_no_se_leyo(nombre: str, motivo: str, con_el_forense: bool = False) -> str:
    """Lo mismo, para «Revisado» (ver `_nota_de_lo_que_no_se_leyo`)."""
    inicio = (
        f"Del servidor de radicación no se pudo leer «{nombre}»: es un escaneado y su "
        f"lectura (OCR) {motivo}. "
    )
    if con_el_forense:
        return inicio + (
            "El auditor forense sí revisó sus folios: el escrito salió con lo que usted "
            "subió y con el mapa de folios de ese documento. Compruebe en él los folios "
            "que cite antes de radicar."
        )
    return inicio + (
        "El escrito salió con lo que usted subió y sin el texto de ese documento: "
        "compruebe en él lo que cite antes de radicar, o vuelva a analizar cuando la "
        "conexión esté estable."
    )


def _aviso_de_lo_que_no_se_alcanzo(nombres: list[str], motivo: str) -> str:
    """Lo que se le dice al gestor, en «Revisado», cuando el motor no pudo abrir
    soportes de la factura porque no alcanza el servidor de radicación.

    18-11-2026. El PC del motor perdió la entrada al servidor y los análisis
    siguieron saliendo: cada soporte que no abría se anotaba solo en el registro
    del motor, y el escrito salía sin la historia clínica sin que nadie supiera.
    """
    uno = len(nombres) == 1
    que = f"«{nombres[0]}»" if uno else f"{len(nombres)} soportes de la factura"
    return (
        f"El motor no pudo abrir {que} en el servidor de radicación: no lo alcanza en "
        f"este momento. {motivo} El escrito salió sin leer "
        f"{'ese documento' if uno else 'esos documentos'}: adjunte los PDF a mano y vuelva "
        "a analizar, o espere a que el servidor vuelva."
    )


def aviso_de_lo_subido_que_no_se_leyo(nombre: str, motivo: str) -> str:
    """Lo que se le dice al gestor de un archivo que subió y el motor no leyó."""
    return (
        f"No se leyó «{nombre}», que usted subió: {motivo}. El escrito salió sin ese "
        "archivo: súbalo bien y vuelva a analizar si lo necesita."
    )


def _lo_que_vio_el_forense(
    contexto: str,
    avisos: list[str],
    no_leidos: list[tuple[str, str]],
    pdfs_del_forense: list[tuple[str, bytes]],
) -> str:
    """`contexto` con la nota de cada escaneado que no se pudo leer pero que el
    auditor forense sí recibió, dicha como es; y lo mismo en `avisos`.

    Solo se llama cuando el mapa del forense salió de leer los PDF: el que
    arma Groq sale del texto y no leyó los escaneados (hallazgo 24).
    """
    vistos = {_clave_del_nombre(n) for n, _b in pdfs_del_forense or ()}
    for nombre, motivo in no_leidos:
        if _clave_del_nombre(nombre) not in vistos:
            continue
        contexto = contexto.replace(
            _nota_de_lo_que_no_se_leyo(nombre, motivo),
            _nota_de_lo_que_no_se_leyo(nombre, motivo, con_el_forense=True),
            1,
        )
        antes = _aviso_de_lo_que_no_se_leyo(nombre, motivo)
        avisos[:] = [
            _aviso_de_lo_que_no_se_leyo(nombre, motivo, con_el_forense=True) if a == antes else a
            for a in avisos
        ]
    return contexto


# Las clases del lector de folios que el índice llama distinto.
_TIPO_DEL_INDICE_POR_CLASE = {
    "factura": "factura_electronica",
    "comprobante": "comprobante_recibido_cobro",
}


def _tipo_de_lo_subido(nombre: str) -> Optional[str]:
    """El tipo de un PDF subido, con el nombre que le da el índice
    («historia_clinica», «epicrisis»…), o None si su nombre no lo dice.

    Primero por el prefijo del servidor («HEV_…», como lo clasifica el índice)
    y si no, por las palabras del nombre («historia clinica 538275.pdf»,
    «epicrisis…», «HC_…», «DQX_…»), con el mismo clasificador con que la red
    de los documentos no aportados y el freno de lo afirmado leen los rótulos
    (`extractor_folios._clase_del_soporte`). Tercera revisión en contra de
    MP-04 (19-10): solo con el prefijo, una historia subida con su nombre de
    siempre no evitaba pagar el OCR del HEV del servidor.
    """
    from app.services.extractor_folios import _clase_del_soporte
    from app.services.soportes_autodiscovery_service import _clasificar_archivo

    del_indice = _clasificar_archivo(nombre)
    if del_indice:
        return del_indice[1]
    clase = _clase_del_soporte(nombre)
    return _TIPO_DEL_INDICE_POR_CLASE.get(clase, clase) if clase else None


def _documentos_subidos(contexto: str) -> list[tuple[str, str]]:
    """(nombre, texto) de cada PDF que subió el gestor, de las marcas
    «═══ DOCUMENTO: x ═══» que deja `_extraer_pdfs`."""
    marcas = list(re.finditer(r"═══ DOCUMENTO: (.+?) ═══", contexto or ""))
    return [
        (
            m.group(1).strip(),
            contexto[m.end() : (marcas[k + 1].start() if k + 1 < len(marcas) else None)],
        )
        for k, m in enumerate(marcas)
    ]


#: Lo que `_soportes_del_servidor_uno_por_uno` le devuelve a `_extraer_soportes_del_servidor`.
_SALIDAS_DE_SOPORTES_SERVIDOR_1 = (
    "contexto",
    "leidos",
    "motivo",
    "nombre",
)


async def _soportes_del_servidor_uno_por_uno(
    *,
    carpetas_del_servidor,
    con_lectura_de_pago,
    con_texto,
    contexto,
    huellas_de_lo_subido,
    huellas_subidas,
    leidos,
    numero_factura,
    pdf_svc,
    req_id,
    resumen_de_la_factura_xml,
    sin_leer,
    sin_pagar,
    sin_servidor,
    soportes_ordenados,
    tipos_leidos,
    tipos_subidos,
    ya_subidos,
    e=_NO_EXISTE,
) -> dict:
    """Los soportes del servidor, 1 de 1: cada PDF, en su orden, leído, recortado y sumado
    al contexto que recibe la IA.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_extraer_soportes_del_servidor`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `_extraer_soportes_del_servidor` lee después.
    """
    # Lo que no existía en `_extraer_soportes_del_servidor` tampoco existe aquí.
    if e is _NO_EXISTE:
        del e
    for s in soportes_ordenados:
        if leidos >= MAX_SOPORTES_AUTO:
            break
        ruta = s.get("ruta")
        nombre = s.get("nombre_archivo") or "soporte.pdf"
        tipo = s.get("tipo_codigo") or "OTRO"
        tipo_ia = s.get("tipo_para_la_ia") or "otro"
        if not ruta:
            continue
        clave = _clave_del_nombre(nombre)
        if clave in ya_subidos:
            if clave in con_texto:
                tipos_leidos.add(tipo_ia)
                contexto += _rotulo_de_la_copia(tipo, nombre, con_texto[clave])
            logger.info(f"[{req_id}] Soporte auto ya subido por el gestor, no se repite: {nombre}")
            continue
        if tipo_ia == "xml_cufe":
            # El XML es el respaldo de la factura (decisión de Yesid, 28-09):
            # solo si su PDF no se pudo leer, y con sus renglones, no con la
            # firma digital que ocupa los primeros miles de caracteres. Uno
            # solo, y de esta factura: el índice le pega los XML sueltos de su
            # carpeta, que pueden ser de otra (revisión del 28-09).
            if tipos_leidos & {"factura_electronica", "xml_cufe"}:
                continue
            resumen = resumen_de_la_factura_xml(ruta, MAX_CHARS_POR_SOPORTE, factura=numero_factura)
            if resumen:
                contexto += f"\n\n═══ SOPORTE AUTO ({tipo}): {nombre} ═══\n\n" + resumen
                leidos += 1
                tipos_leidos.add(tipo_ia)
                logger.info(f"[{req_id}] Soporte auto (XML de la factura): {nombre}")
            else:
                logger.info(
                    f"[{req_id}] XML sin usar: {nombre} no trae renglones o no es de "
                    f"la factura {numero_factura}"
                )
            continue
        if not nombre.lower().endswith(".pdf"):
            # Para JSON/XML/TXT (RIPS, etc.), inyectamos directo como texto
            # plano. Una imagen u otro binario no es texto: al prompt entraría
            # basura y gastaría un cupo (revisión del 28-09).
            if not nombre.lower().endswith(_EXTENSIONES_DE_TEXTO):
                continue
            try:
                from pathlib import Path as _P

                p = _P(ruta)
                if p.exists() and p.stat().st_size < 500_000:
                    contenido_txt = p.read_text(encoding="utf-8", errors="ignore")[
                        :MAX_CHARS_POR_SOPORTE
                    ]
                    contexto += f"\n\n═══ SOPORTE AUTO ({tipo}): {nombre} ═══\n\n" + contenido_txt
                    leidos += 1
                    tipos_leidos.add(tipo_ia)
                    logger.info(
                        f"[{req_id}] Soporte texto auto: {nombre} ({len(contenido_txt)} chars)"
                    )
            except Exception as e:
                logger.warning(f"[{req_id}] No pude leer soporte {nombre}: {e}")
                if isinstance(e, OSError) and carpetas_del_servidor.motivo(e):
                    sin_servidor.append((nombre, carpetas_del_servidor.motivo(e)))
            continue
        # PDF — extraer texto
        try:
            from pathlib import Path as _P

            p = _P(ruta)
            mirada = carpetas_del_servidor.mirar(ruta)
            if not mirada.existe:
                # «No alcanzo el servidor» no es «el archivo no está»: se dice.
                if mirada.motivo:
                    sin_servidor.append((nombre, mirada.motivo))
                    logger.warning(f"[{req_id}] Soporte auto sin abrir ({mirada.motivo}): {nombre}")
                continue
            tam = p.stat().st_size
            if tam > MAX_BYTES_PDF:
                logger.info(f"[{req_id}] Soporte auto omitido por tamaño: {nombre} ({tam} bytes)")
                continue
            if tam < 100:
                # Archivo vacío o corrupto (los hay con 0 KB)
                continue
            contenido_bytes = p.read_bytes()
            # El mismo archivo que subió el gestor con otro nombre: se compara
            # la huella de los bytes ANTES de leerlo, para no pagar otra vez su
            # OCR (tercera revisión en contra de MP-04, 19-10, hallazgo 22).
            # Solo si lo subido trajo texto; si no, la IA no lo tiene.
            import hashlib

            el_mismo_archivo = (huellas_de_lo_subido or {}).get(
                hashlib.sha256(contenido_bytes).hexdigest(), ""
            )
            if el_mismo_archivo and _clave_del_nombre(el_mismo_archivo) in con_texto:
                tipos_leidos.add(tipo_ia)
                contexto += _rotulo_de_la_copia(
                    tipo, nombre, con_texto[_clave_del_nombre(el_mismo_archivo)]
                )
                logger.info(
                    f"[{req_id}] Soporte auto con los mismos bytes que un PDF subido, "
                    f"no se lee otra vez: {nombre}"
                )
                continue
            # Lo que no trae texto no cuenta como leído: no gasta un cupo y no
            # le cierra el paso al XML de respaldo. Las marcas de página no son
            # texto; un escaneado de 20 páginas pasaba el umbral solo con ellas
            # (revisión del 28-09).
            if s.get("se_le_paga_ocr") and tipo_ia not in tipos_subidos and not con_lectura_de_pago:
                # P-87: en lo corriente, sin la lectura de pago. Lo que ya se leyó
                # de este archivo en otro análisis sí sirve: no se vuelve a pagar.
                texto, metodo = await pdf_svc.extraer_con_ocr(contenido_bytes, con_pago=False)
                if metodo == "vacio":
                    sin_pagar.append(nombre)
                    logger.info(
                        f"[{req_id}] Soporte auto sin leer (escaneado; la lectura se paga "
                        f"y el caso no es difícil, P-87): {nombre}"
                    )
                    continue
            elif s.get("se_le_paga_ocr") and tipo_ia not in tipos_subidos:
                lectura = pdf_svc.extraer_con_ocr(
                    contenido_bytes,
                    anthropic_api_key=cfg.anthropic_api_key,
                    anthropic_model=cfg.anthropic_model,
                )
                if not con_texto:
                    texto, metodo = await lectura
                else:
                    try:
                        texto, metodo = await asyncio.wait_for(
                            lectura, _ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S
                        )
                    except (ErrorOCR, asyncio.TimeoutError) as e:
                        motivo = (
                            f"tardó más de {_ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S:.0f} segundos"
                            if isinstance(e, asyncio.TimeoutError)
                            else "se cortó la red"
                        )
                        logger.warning(
                            f"[{req_id}] Soporte auto sin leer (OCR: {motivo}); se sigue "
                            f"con lo que subió el gestor: {nombre}"
                        )
                        sin_leer.append((nombre, motivo))
                        continue
                if metodo == "vacio":
                    logger.info(
                        f"[{req_id}] Soporte auto sin texto (escaneado y el OCR no "
                        f"respondió): {nombre}"
                    )
                    continue
            else:
                texto, metodo = await pdf_svc.extraer(contenido_bytes), "nativo"
                if len(texto_sin_marcas_de_pagina(texto)) < UMBRAL_TEXTO_MINIMO:
                    motivo = (
                        "el gestor ya subió con texto un documento de ese tipo"
                        if s.get("se_le_paga_ocr")
                        else "la causal no lo exige"
                    )
                    logger.info(f"[{req_id}] Soporte auto sin OCR (escaneado; {motivo}): {nombre}")
                    continue
            subido_igual = huellas_subidas.get(_huella_del_texto(texto))
            if subido_igual:
                # El mismo documento que subió el gestor, con otro nombre.
                tipos_leidos.add(tipo_ia)
                contexto += _rotulo_de_la_copia(tipo, nombre, subido_igual)
                logger.info(
                    f"[{req_id}] Soporte auto con el mismo texto que un PDF subido, "
                    f"no se repite: {nombre}"
                )
                continue
            texto_recortado = (texto or "")[:MAX_CHARS_POR_SOPORTE]
            if not texto_recortado.strip():
                continue
            contexto += f"\n\n═══ SOPORTE AUTO ({tipo}): {nombre} ═══\n\n" + texto_recortado
            leidos += 1
            tipos_leidos.add(tipo_ia)
            logger.info(
                f"[{req_id}] Soporte auto inyectado: {nombre} "
                f"({metodo}, {len(texto_recortado)} chars)"
            )
        except ErrorOCR:
            # Cortacircuito: un corte de red en el OCR detiene la glosa —
            # no se sigue «como si nada» con un soporte a medio leer.
            raise
        except Exception as e:
            logger.warning(f"[{req_id}] Error procesando soporte auto {nombre}: {e}")
            if isinstance(e, OSError) and carpetas_del_servidor.motivo(e):
                sin_servidor.append((nombre, carpetas_del_servidor.motivo(e)))
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_SOPORTES_SERVIDOR_1}


async def _extraer_soportes_del_servidor(
    numero_factura: Optional[str],
    contexto_pdf_existente: str,
    req_id: str,
    codigo_glosa: str = "",
    avisos: Optional[list[str]] = None,
    no_leidos: Optional[list[tuple[str, str]]] = None,
    huellas_de_lo_subido: Optional[dict[str, str]] = None,
    con_lectura_de_pago: bool = False,
) -> str:
    """Lee PDFs del servidor de archivos (soportes auto-detectados) y los
    inyecta al contexto IA.

    `con_lectura_de_pago` (P-87, 09-12-2026): el OCR de los escaneados se paga,
    y solo se manda a leer en el caso difícil (PN-44). En lo demás se lee el
    texto que ya traen, y lo que no se leyó se dice a la IA y en «Revisado». Se SUMAN a lo que subió el gestor: Yesid, 19-10,
    «P-75 - se suma» (MP-04). Antes, con más de 1.000 letras subidas, la IA
    dejaba de leer los del servidor.

    Primero van los que exige la causal de `codigo_glosa` (28-09-2026).

    Lo que ajustaron las dos revisiones en contra de MP-04 (19-10):
    - Lo que pide la causal se lee siempre, con OCR si está escaneado, como
      antes de MP-04. Solo no se paga ese OCR cuando lo subido con texto ya es
      de ese mismo tipo (un «HEV_…» subido, para la historia clínica). Así lo
      subido nunca le quita al servidor lo que ya se leía: con una orden médica
      de una página subida, la historia escaneada que pide la causal llega.
    - Con lo subido con texto, ese OCR tiene un tope
      (`_ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S`). Si se pasa, o si la red se corta,
      se sigue sin ese documento y se dice: en `avisos` (para «Revisado») y en
      el texto que recibe la IA. Sin nada subido con texto, el corte detiene la
      glosa, como siempre (cortacircuito del 03-09).
    - Un archivo que ya vino subido no se lee dos veces: ni con el mismo nombre
      (sin importar mayúsculas ni la extensión del PDF) ni con el mismo texto
      entero y otro nombre (`_huella_del_texto`). Lo que se salta por copia
      deja su rótulo con el tipo («═══ SOPORTE AUTO (HEV): … ═══ (el mismo texto
      de «x.pdf», que va arriba)»): así el motor sabe que la historia clínica
      sí está, aunque se haya subido con otro nombre.
    - Lo subido con texto cuenta como leído: con la factura subida no entra el
      XML de respaldo (decisión de Yesid del 28-09: «solo si su PDF no se pudo
      leer»).

    Lo que ajustó la tercera revisión en contra (19-10):
    - El tipo de lo subido sale también de las palabras de su nombre
      («historia clinica 538275.pdf»), no solo del prefijo del servidor
      (`_tipo_de_lo_subido`).
    - `huellas_de_lo_subido` (huella de los bytes → nombre, de `_extraer_pdfs`):
      el mismo archivo subido con otro nombre no se vuelve a pagar por OCR.
    - Lo que no se pudo leer va en `no_leidos`, para que quien llama ponga la
      nota a la IA en el inventario (`_nota_de_lo_que_no_se_leyo`): al final
      de lo del servidor, el recorte la quitaba primero.

    Idempotente: si no hay factura o el indexador no encuentra nada,
    devuelve string vacío sin tirar error.
    """
    if not numero_factura:
        return ""
    subidos = _documentos_subidos(contexto_pdf_existente)
    subidos_con_texto = [
        n for n, t in subidos if len(texto_sin_marcas_de_pagina(t)) >= UMBRAL_TEXTO_MINIMO
    ]
    ya_subidos = {_clave_del_nombre(n) for n, _t in subidos}
    con_texto = {_clave_del_nombre(n): n for n in subidos_con_texto}
    # La huella de cada uno, con su nombre: el rótulo de la copia lo nombra.
    huellas_subidas = {h: n for n, t in subidos if (h := _huella_del_texto(t))}
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        soportes = get_indexer().lookup(numero_factura) or []
    except Exception as e:
        logger.warning(f"[{req_id}] Indexador soportes no disponible: {e}")
        return ""
    if not soportes:
        return ""

    from app.services.auditor_forense import escoger_soportes_para_el_dictamen
    from app.services.factura_xml import resumen_de_la_factura_xml

    # Cada soporte sale con `tipo_para_la_ia` y `se_le_paga_ocr`. El OCR se
    # cobra: solo se le pasa a lo que pide la causal y, si la causal no pide
    # nada, a la historia clínica, como antes; el resto se lee solo si ya trae
    # texto (revisión del 28-09).
    soportes_ordenados = escoger_soportes_para_el_dictamen(soportes, codigo_glosa)

    contexto = ""
    leidos = 0
    # Los tipos de lo subido con texto (por el nombre: `_tipo_de_lo_subido`).
    # Cuentan como leídos: si el gestor subió la factura («FEV_…pdf»), el XML
    # de respaldo no entra aunque el servidor no tenga su PDF. Y del servidor
    # no se paga OCR de un tipo que el gestor ya subió con texto.
    tipos_subidos = frozenset(t for n in subidos_con_texto if (t := _tipo_de_lo_subido(n)))
    tipos_leidos: set[str] = set(tipos_subidos)
    sin_leer: list[tuple[str, str]] = []
    # Los escaneados que no se mandaron a leer porque se paga (P-87).
    sin_pagar: list[str] = []
    # Lo que no se pudo abrir porque el motor no alcanza el servidor (nombre y
    # lo que contestó Windows). Se le dice al gestor en «Revisado» (18-11-2026).
    sin_servidor: list[tuple[str, str]] = []
    from app.core import carpetas_del_servidor
    from app.services.pdf_service import PdfService

    pdf_svc = PdfService()
    # Fase 2b: movido tal cual a `_soportes_del_servidor_uno_por_uno`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _soportes_servidor_1 = await _soportes_del_servidor_uno_por_uno(
        carpetas_del_servidor=carpetas_del_servidor,
        con_lectura_de_pago=con_lectura_de_pago,
        con_texto=con_texto,
        contexto=contexto,
        huellas_de_lo_subido=huellas_de_lo_subido,
        huellas_subidas=huellas_subidas,
        leidos=leidos,
        numero_factura=numero_factura,
        pdf_svc=pdf_svc,
        req_id=req_id,
        resumen_de_la_factura_xml=resumen_de_la_factura_xml,
        sin_leer=sin_leer,
        sin_pagar=sin_pagar,
        sin_servidor=sin_servidor,
        soportes_ordenados=soportes_ordenados,
        tipos_leidos=tipos_leidos,
        tipos_subidos=tipos_subidos,
        ya_subidos=ya_subidos,
        e=locals().get("e", _NO_EXISTE),
    )
    contexto = _soportes_servidor_1["contexto"]
    leidos = _soportes_servidor_1["leidos"]
    if _soportes_servidor_1["motivo"] is not _NO_EXISTE:
        motivo = _soportes_servidor_1["motivo"]
    if _soportes_servidor_1["nombre"] is not _NO_EXISTE:
        nombre = _soportes_servidor_1["nombre"]

    # Lo que no se abrió porque el motor no alcanza el servidor: un solo aviso
    # para el gestor, con cuántos fueron y lo que contestó Windows.
    if sin_servidor and avisos is not None:
        avisos.append(
            _aviso_de_lo_que_no_se_alcanzo([n for n, _m in sin_servidor], sin_servidor[0][1])
        )

    # Lo que no se pudo leer: al gestor, en `avisos` («Revisado»); a la IA, en
    # el inventario, con la nota que arma quien llama con `no_leidos`
    # (`_nota_de_lo_que_no_se_leyo`). Al final de lo del servidor el recorte
    # la quitaba primero (tercera revisión en contra de MP-04, 19-10).
    for nombre, motivo in sin_leer:
        if avisos is not None:
            avisos.append(_aviso_de_lo_que_no_se_leyo(nombre, motivo))
    if no_leidos is not None:
        no_leidos.extend(sin_leer)
    if sin_pagar:
        if avisos is not None:
            avisos.append(_aviso_de_lo_que_no_se_pago(sin_pagar))
        if no_leidos is not None:
            no_leidos.extend((n, _LECTURA_SOLO_EN_EL_CASO_DIFICIL) for n in sin_pagar)

    if contexto:
        logger.info(
            f"[{req_id}] Soportes auto-detectados inyectados: {leidos}/{len(soportes)} "
            f"| total {len(contexto)} chars"
        )
    return contexto


async def _extraer_pdfs(
    archivos: Optional[list[UploadFile]],
    req_id: str,
    capturar_raw: bool = False,
    huellas: Optional[dict[str, str]] = None,
    no_leidos: Optional[list[tuple[str, str]]] = None,
) -> tuple[str, int, Optional[list[tuple[str, bytes]]]]:
    """Extrae texto de los PDFs adjuntos (con OCR Claude opcional).

    Retorna (texto_concatenado, archivos_procesados, pdfs_raw_o_None).
    Los PDFs se separan con un marker '═══ DOCUMENTO: <filename> ═══'
    para que la IA distinga entre ellos. Errores por archivo se loguean
    pero no abortan el batch.

    Si capturar_raw=True, además del texto extraído devuelve los bytes
    crudos para que el caller los pueda enviar al modo multi-modal.

    `huellas`: si se pasa, se llena con la huella (sha256) de los bytes de cada
    PDF leído y su nombre. Con eso, `_extraer_soportes_del_servidor` no le paga
    otra vez el OCR al mismo archivo del servidor (tercera revisión en contra
    de MP-04, 19-10, hallazgo 22).
    """
    if not archivos:
        return "", 0, None

    from app.services.pdf_service import PdfService

    pdf_svc = PdfService()
    contexto_pdf = ""
    procesados = 0
    raw_acumulado: list[tuple[str, bytes]] = [] if capturar_raw else None

    def _no_se_leyo(nombre: str, motivo: str) -> None:
        if no_leidos is not None:
            no_leidos.append((nombre or "sin nombre", motivo))

    for n_archivo, archivo in enumerate(archivos):
        if procesados >= MAX_ARCHIVOS:
            logger.warning(
                f"[{req_id}] Máximo {MAX_ARCHIVOS} archivos alcanzado, ignorando restantes"
            )
            for sobrante in archivos[n_archivo:]:
                if sobrante.filename:
                    _no_se_leyo(
                        sobrante.filename,
                        f"se leen máximo {MAX_ARCHIVOS} archivos por análisis",
                    )
            break
        if not archivo.filename:
            continue
        try:
            contenido = await archivo.read()
            if contenido[:4] != b"%PDF":
                logger.warning(f"[{req_id}] Archivo ignorado (no es PDF): {archivo.filename}")
                _no_se_leyo(archivo.filename, "está vacío" if not contenido else "no es un PDF")
                continue
            if len(contenido) > MAX_BYTES_PDF:
                logger.warning(f"[{req_id}] PDF muy grande: {archivo.filename}")
                _no_se_leyo(archivo.filename, f"pesa más de {MAX_BYTES_PDF // 1_000_000} MB")
                continue
            if raw_acumulado is not None:
                raw_acumulado.append((archivo.filename, contenido))
            texto, metodo = await pdf_svc.extraer_con_ocr(
                contenido,
                anthropic_api_key=cfg.anthropic_api_key,
                anthropic_model=cfg.anthropic_model,
                gemini_api_key=cfg.gemini_api_key,
                gemini_model=cfg.gemini_model,
            )
            sep = (
                f"\n\n═══ DOCUMENTO: {archivo.filename} ═══\n\n"
                if contexto_pdf
                else f"═══ DOCUMENTO: {archivo.filename} ═══\n\n"
            )
            contexto_pdf += sep + texto
            procesados += 1
            if huellas is not None:
                import hashlib

                huellas.setdefault(hashlib.sha256(contenido).hexdigest(), archivo.filename)
            logger.info(f"[{req_id}] PDF {archivo.filename}: {metodo} ({len(texto)} chars)")
        except ErrorOCR:
            # Cortacircuito: el corte de red del OCR sube hasta _analizar_impl,
            # que detiene la glosa y la deja en manos humanas.
            raise
        except Exception as e:
            logger.warning(f"[{req_id}] Error extrayendo PDF {archivo.filename}: {e}")
            _no_se_leyo(archivo.filename, "no se pudo abrir")

    if procesados:
        logger.info(
            f"[{req_id}] Total PDFs procesados: {procesados}/{MAX_ARCHIVOS} "
            f"| {len(contexto_pdf)} chars | raw_capturado={raw_acumulado is not None}"
        )
    return contexto_pdf, procesados, raw_acumulado


def _obtener_few_shots(
    db: Session,
    eps: str,
    tabla_excel: str,
) -> tuple[list[str], list, str]:
    """Pre-fetch de Plantillas Gold para inyectar como few-shot al LLM.

    Devuelve (lista_argumentos, lista_records, codigo_prefijo). El prefijo
    se usa también para el pre-lookup de tarifa.
    """
    from app.api.routers.plantillas_gold import obtener_few_shot

    codigo_match = re.search(
        r"\b(TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX)\d{2,4}\b",
        tabla_excel.upper(),
    )
    cod_pref = codigo_match.group(0) if codigo_match else ""

    # A una ARL no se le sirven respuestas ganadoras del régimen de salud.
    # 05-08-2026: la glosa de POSITIVA por accidente de trabajo salió
    # argumentada con Ley 1438, Resolución 2284 y «plan de beneficios» —
    # marco del SGSSS— pese a que el motor tiene un bloque ARL correcto.
    # Una de las razones era esta: cuando no hay plantilla de esa
    # aseguradora, el banco cae a las genéricas, y esas están escritas para
    # EPS (PBS, UPC). El modelo copia el ejemplo que tiene delante. Mejor
    # sin ejemplo que con ejemplo del régimen equivocado.
    # 30-09-2026: se decide igual que el bloque de régimen del prompt
    # (`regimen_es_arl`): un Dispensario o el FOMAG con «accidente de trabajo»
    # en el texto siguen con su régimen, y sus ejemplos.
    from app.services.glosa_ia_prompts import regimen_es_arl

    if regimen_es_arl(eps, tabla_excel):
        return [], [], cod_pref

    plantillas_gold = (
        obtener_few_shot(db, eps=eps, codigo_glosa=cod_pref, limite=2, texto_glosa=tabla_excel)
        if cod_pref
        else []
    )
    few_shots = [p.argumento for p in plantillas_gold]
    return few_shots, plantillas_gold, cod_pref


def _pre_lookup_tarifa(
    db: Session,
    cod_pref: str,
    eps: str,
    tabla_excel: str,
    contexto_pdf: str,
    req_id: str,
) -> Optional[dict]:
    """Wrapper local sobre tarifa_lookup_service.pre_lookup_tarifa.
    Mantenido para no romper el call site original (línea 573 de este módulo).
    """
    from app.services.tarifa_lookup_service import pre_lookup_tarifa

    return pre_lookup_tarifa(
        db=db,
        cod_pref=cod_pref,
        eps=eps,
        tabla_excel=tabla_excel,
        contexto_pdf=contexto_pdf,
        req_id=req_id,
    )


def _la_fecha_del_dictamen(resultado, data) -> tuple:
    """(fecha del servicio, si salió del RIPS): la misma con que se armó el dictamen.

    `glosa_service._fecha_del_servicio` pone primero la de ingreso del RIPS (P-45) y, sin
    ella, la del formulario: radicación o, sin ella, recepción. El análisis devuelve la
    del RIPS en `fecha_servicio_rips` cuando la leyó; aquí no se vuelve a leer el share."""
    del_rips = getattr(resultado, "fecha_servicio_rips", None)
    if del_rips:
        return del_rips, True
    del_formulario = getattr(data, "fecha_radicacion", None) or getattr(
        data, "fecha_recepcion", None
    )
    return del_formulario, False


def _la_tarifa_del_dia_del_servicio(
    info_tarifa: Optional[dict], *, eps: str, fecha, cierta: bool, req_id: str
) -> Optional[dict]:
    """La tarifa con las dos reglas que el análisis aplica con la fecha del servicio
    (`glosa_service`, etapa de la entrada):
    - el precio del anexo que regía ese día, si trae uno por año (P-211);
    - la fila del anexo de un contrato que no regía ese día no es «lo pactado»: se
      cambia por la tarifa del catálogo oficial, como referencia (MG-06, DS-09,
      `generador.tarifas.sin_la_fila_de_un_contrato_que_no_regia`).
    Sin fecha, las dos dejan la tarifa como está (P-71).

    17-12-2026 (HUS0000583503). El recuadro «📋 Tarifa pactada encontrada en el
    contrato» y el panel «Lo que usted va a auditar» salen de una segunda consulta
    (`_agregar_banner_tarifa_post`) que no aplicaba ninguna de las dos. En servicios de
    octubre mostraban como «pactado» el contrato 440 del Dispensario, que terminó el
    30-07-2026, aunque el análisis ya lo había apartado."""
    try:
        from app.services.tarifa_lookup_service import la_de_la_fecha_del_servicio

        info_tarifa = la_de_la_fecha_del_servicio(info_tarifa, fecha)
    except Exception as e:  # noqa: BLE001 — sin la regla, la más nueva, como el análisis
        logger.warning(f"[{req_id}] [TARIFA-DE-LA-FECHA] recuadro sin revisar: {e}")
    try:
        from app.services.generador.tarifas import sin_la_fila_de_un_contrato_que_no_regia

        info_tarifa, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            info_tarifa, eps=eps or "", fecha_servicio=fecha, fecha_cierta=cierta
        )
        if aviso:
            logger.info(f"[{req_id}] [TARIFA-DE-CONTRATO-QUE-NO-REGIA] recuadro: {aviso}")
    except Exception as e:  # noqa: BLE001 — sin la regla, como estaba
        logger.warning(f"[{req_id}] [TARIFA-DE-CONTRATO-QUE-NO-REGIA] recuadro sin revisar: {e}")
    return info_tarifa


def _agregar_banner_tarifa_post(
    db: Session,
    resultado,
    eps: str,
    tabla_excel: str,
    contexto_pdf: str,
    val_obj: float,
    val_ac: float,
    req_id: str,
    *,
    fecha_servicio=None,
    fecha_cierta: bool = False,
) -> None:
    """Si es glosa TA con CUPS extraíble, busca la tarifa y prefija el
    banner HTML al dictamen para que el auditor vea los datos duros.

    `fecha_servicio` es la misma con que se armó el dictamen (la del RIPS o, sin ella,
    la del formulario), y `fecha_cierta` dice si salió del RIPS
    (`_la_fecha_del_dictamen`)."""
    es_ta = (resultado.codigo_glosa or "").upper().startswith("TA")
    if not es_ta:
        return
    cups_ext, _ = _extraer_cups_servicio(
        tabla_excel or "", contexto_pdf, montos_excluir=[val_obj, val_ac]
    )
    if not cups_ext:
        return
    try:
        from app.services.tarifa_lookup_service import evaluar_glosa_tarifa

        # Buscar valores en la glosa Y en el PDF (la factura electrónica
        # HUS trae "VALOR TOTAL ORDEN DE SERVICIO $X" — fuente confiable
        # del facturado real, distinto del valor objetado por la EPS).
        vals_txt = _extraer_valores_glosa(tabla_excel or "", cups=cups_ext)
        val_fact = vals_txt["facturado"]
        val_rec = vals_txt["reconocido"]
        if val_fact <= 0 and contexto_pdf:
            vals_pdf = _extraer_valores_glosa(contexto_pdf, cups=cups_ext)
            if vals_pdf["facturado"] > 0:
                val_fact = vals_pdf["facturado"]
        info_tarifa = evaluar_glosa_tarifa(
            db,
            eps=eps,
            cups=cups_ext,
            valor_facturado=val_fact,
            valor_objetado=val_obj,
            valor_reconocido=val_rec,
            # 06-10-2026 (GL-4961/4962): con el texto, la evaluación sabe si lo
            # objetado es solo la diferencia y no supone que es lo facturado.
            # La búsqueda previa ya se lo pasaba; ésta, que es la que pinta el
            # panel, no.
            motivo_glosa=tabla_excel or "",
        )
        # 17-12-2026 (HUS0000583503, Dispensario): con la fecha del servicio, lo mismo
        # que el análisis (`_la_tarifa_del_dia_del_servicio`). Sin esto, el recuadro y
        # el panel mostraban «pactado» el contrato 440, que terminó el 30-07-2026, en
        # servicios de octubre.
        info_tarifa = _la_tarifa_del_dia_del_servicio(
            info_tarifa, eps=eps, fecha=fecha_servicio, cierta=fecha_cierta, req_id=req_id
        )
        if not info_tarifa.get("encontrada"):
            from app.services.tarifas_oficiales import tarifa_a_banner_dict

            oficial = tarifa_a_banner_dict(cups_ext)
            if oficial:
                info_tarifa = {
                    "encontrada": True,
                    "tarifa": oficial,
                    # El contrato que se apartó por la fecha sigue nombrado (17-12-2026).
                    "fila_apartada": info_tarifa.get("fila_apartada"),
                    "valor_facturado": val_fact,
                    "valor_objetado": val_obj,
                    "valor_reconocido": val_rec,
                    "valor_pactado_calc": oficial["valor_pactado"],
                    "recomendacion": {
                        "accion": "DEFENDER_TOTAL"
                        if val_fact <= oficial["valor_pactado"] + 1
                        else "REVISAR",
                        "titulo": "✅ Valor oficial HUS/SOAT conocido — defender",
                        "razon": (
                            f"El valor oficial publicado para este CUPS es "
                            f"{_pesos_col(oficial['valor_pactado'])} según {oficial['contrato_numero']}. "
                            "Defender este valor citando la norma institucional."
                        ),
                        "valor_a_defender": val_obj,
                        "valor_a_aceptar": 0.0,
                        "diferencia": 0.0,
                    },
                }
        if info_tarifa.get("encontrada"):
            # ── EL PANEL Y EL CUADRO DECÍAN COSAS DISTINTAS (17-09-2026) ──
            #
            # HUS0000548808, concepto 5. El panel «Lo que usted va a auditar»
            # decía «Facturado: no se pudo leer · Objetado: no se pudo leer» y
            # dos renglones más abajo, en el mismo concepto, el cuadro de la
            # tarifa imprimía $5.349.321 en las dos casillas. Un auditor que ve
            # a la misma pantalla afirmar y negar el mismo dato deja de creerle
            # a las dos mitades, y con razón.
            #
            # La causa es que hay dos consultas de tarifa: la PREVIA, que corre
            # antes de la IA y nace ciega a la plata del caso —entra con
            # `valor_objetado=0.0` fijo—, y esta, que ya tiene el objetado del
            # formulario y el facturado leído de la factura. El panel se armaba
            # con la ciega. Acá se rearma con esta, que sabe más: mismo dato en
            # las dos mitades de la pantalla.
            try:
                _ev_post = _evidencia_de_la_tarifa(info_tarifa)
                if _ev_post:
                    resultado.evidencia_tarifa = _ev_post
            except Exception as _e_ev_post:
                logger.debug(f"[{req_id}] evidencia de tarifa no rearmada: {_e_ev_post}")
            banner = _generar_banner_tarifa_html(info_tarifa)
            if banner:
                resultado.dictamen = banner + (resultado.dictamen or "")
                rec = info_tarifa.get("recomendacion") or {}
                logger.info(
                    f"[{req_id}] Tarifa pactada: cups={cups_ext} "
                    f"fact=${val_fact:,.0f} rec=${val_rec:,.0f} "
                    f"obj=${val_obj:,.0f} accion={rec.get('accion')}"
                )
    except Exception as e:
        logger.warning(f"[{req_id}] No se pudo agregar banner de tarifa: {e}")


def _decidir_estado_y_codigo(
    val_obj: float, val_ac: float
) -> tuple[float, str, Optional[str], Optional[str]]:
    """Determina (val_obj_corregido, estado, cod_respuesta, descripcion).

    BUG fix preservado: si val_obj=0 y hay aceptación, val_ac es la base
    del cálculo (caso de aceptación total con cifra ausente del texto).
    """
    if val_obj == 0 and val_ac > 0:
        return val_ac, "ACEPTADA", "RE9702", "GLOSA ACEPTADA AL 100%"
    if val_ac >= val_obj and val_obj > 0:
        return val_obj, "ACEPTADA", "RE9702", "GLOSA ACEPTADA AL 100%"
    if val_ac > 0:
        return val_obj, "PARCIALMENTE_ACEPTADA", "RE9801", "GLOSA ACEPTADA Y SUBSANADA PARCIALMENTE"
    return val_obj, "RADICADA", None, None


# ─── Por qué se acepta una glosa ─────────────────────────────────────────────
#
# 20-08-2026. Yesid respondió una glosa «FA0102 — se glosa insumo no facturable
# dentro de estancias», la aceptó, y el documento que se radica salió diciendo:
#
#   «ESE HUS ACEPTA GLOSA TOTAL POR VALOR DE $10.000 … ESTO CORRESPONDE A UN
#    MAYOR VALOR COBRADO SEGÚN CONTRATO S-13-1-03-1-04958 PACTADO ENTRE LAS
#    PARTES. SE AJUSTAN LOS VALORES DANDO CUMPLIMIENTO A ESTAS TARIFAS.»
#
# «Mayor valor cobrado» es un motivo de TARIFA. La glosa no era de tarifa: era
# de facturación —un insumo que no se cobra aparte porque ya va dentro de la
# estancia—. El texto estaba escrito a mano, igual para TODAS las causales, así
# que en cualquier glosa que no fuera TA el hospital estaba radicando un motivo
# que no corresponde. Y citaba un número de contrato que ahí no venía al caso.
#
# Cada familia dice lo suyo, y ninguna afirma nada que no se pueda sostener.
_MOTIVO_ACEPTACION: dict[str, str] = {
    "TA": (
        "ESTO CORRESPONDE A UN MAYOR VALOR COBRADO FRENTE A LA TARIFA PACTADA "
        "EN EL {contrato}. SE AJUSTAN LOS VALORES DANDO CUMPLIMIENTO A ESAS TARIFAS."
    ),
    "FA": ("SE ACEPTA LA OBSERVACIÓN DE FACTURACIÓN Y SE PROCEDE AL AJUSTE DEL CARGO OBSERVADO."),
    "SO": (
        "SE ACEPTA POR NO APORTARSE EL SOPORTE REQUERIDO DENTRO DEL TÉRMINO, Y "
        "SE PROCEDE AL AJUSTE CORRESPONDIENTE."
    ),
    "AU": (
        "SE ACEPTA POR NO ACREDITARSE LA AUTORIZACIÓN EXIGIDA PARA EL SERVICIO, "
        "Y SE PROCEDE AL AJUSTE CORRESPONDIENTE."
    ),
    "CO": (
        "SE ACEPTA POR CORRESPONDER A UN SERVICIO NO CUBIERTO PARA EL USUARIO, "
        "Y SE PROCEDE AL AJUSTE CORRESPONDIENTE."
    ),
    "CL": ("SE ACEPTA LA OBSERVACIÓN DE PERTINENCIA Y SE PROCEDE AL AJUSTE CORRESPONDIENTE."),
    "PE": ("SE ACEPTA LA OBSERVACIÓN DE PERTINENCIA Y SE PROCEDE AL AJUSTE CORRESPONDIENTE."),
}

# Cuando la causal no se reconoce NO se inventa un motivo: se acepta y ya. Un
# dictamen que no explica de más es mejor que uno que explica mal.
_MOTIVO_ACEPTACION_GENERICO = "SE PROCEDE AL AJUSTE CORRESPONDIENTE."

# 27-10-2026: la TA aceptada sin un contrato que rija. Escribía «…TARIFA PACTADA
# EN SIN CONTRATO PACTADO», «…EN SIN NÚMERO EN LA MALLA — no citar número…» o el
# contrato vencido del Dispensario (DS-09). Sin contrato la tarifa no se llama
# pactada (MG-06). El texto lo propuso Claude.
_MOTIVO_ACEPTACION_TA_SIN_CONTRATO = (
    "ESTO CORRESPONDE A UN MAYOR VALOR COBRADO FRENTE A LA TARIFA APLICABLE AL "
    "SERVICIO. SE AJUSTAN LOS VALORES DANDO CUMPLIMIENTO A ESA TARIFA."
)


def _contrato_que_se_cita(ficha: Optional[dict]) -> str:
    """El contrato que se puede nombrar en el papel, o «» si no rige ninguno.

    Rige con las condiciones del BLOQUE 1 (`el_contrato_rige`); un rótulo de la
    ficha («SIN NÚMERO EN LA MALLA…») no es un número. Si viene solo el número,
    se le antepone CONTRATO, como en el resto del motor.
    """
    from app.services.glosa_ia_prompts import el_contrato_rige

    numero = str((ficha or {}).get("numero") or "").strip()
    if not numero or numero.upper().startswith("SIN ") or not el_contrato_rige(ficha):
        return ""
    return numero if numero.upper().startswith("CONTRATO") else f"CONTRATO {numero}"


def _motivo_de_aceptacion(codigo_glosa: str, num_contrato: str) -> str:
    """El porqué de la aceptación, acorde con la causal de la glosa."""
    from app.services.plan_de_trabajo import familia_de

    familia = familia_de(codigo_glosa)
    if familia == "TA" and not str(num_contrato or "").strip():
        return _MOTIVO_ACEPTACION_TA_SIN_CONTRATO
    plantilla = _MOTIVO_ACEPTACION.get(familia)
    if not plantilla:
        return _MOTIVO_ACEPTACION_GENERICO
    return plantilla.format(contrato=num_contrato)


def _pesos_col(valor: float) -> str:
    """`10000` → `$10.000`. Con punto de miles, como se escribe en Colombia.

    20-08-2026. Salía «$ 10,000» —con coma— en el documento que se radica ante
    la EPS. En Colombia esa coma es el separador decimal: «10,000» se lee como
    diez. Un valor mal escrito en una respuesta de glosa es una discusión que
    nadie quiere tener.
    """
    return "$" + f"{int(round(valor or 0)):,}".replace(",", ".")


def _construir_dictamen_aceptacion(
    eps: str,
    codigo_glosa: str,
    val_obj: float,
    val_ac: float,
    estado: str,
    cod_resp: str,
    desc_resp: str,
    tabla_excel: str,
    contexto_pdf: str,
) -> str:
    """Genera el HTML completo cuando hay aceptación (total/parcial).

    Estructura: tabla códigos + bloque de argumento (verde/ámbar) +
    tabla resumen de valores. Cita el contrato vigente con la EPS.
    """
    val_rechazado = val_obj - val_ac
    contrato_info = get_contrato(eps)
    num_contrato = _contrato_que_se_cita(contrato_info)
    servicio_descr = _descripcion_servicio(
        codigo_glosa,
        texto_glosa=tabla_excel,
        contexto_pdf=contexto_pdf,
    )

    if estado == "ACEPTADA":
        argumento = f"""
        <div style="background:#f0fdf4;border-left:4px solid #16a34a;padding:20px;margin:15px 0;border-radius:8px;">
            <h4 style="color:#15803d;margin:0 0 10px 0;">RESPUESTA A GLOSA</h4>
            <p style="font-size:13px;line-height:1.8;color:#166534;">
                ESE HUS ACEPTA GLOSA TOTAL POR VALOR DE <strong>{_pesos_col(val_ac)}</strong>,
                CORRESPONDIENTE {servicio_descr}. {_motivo_de_aceptacion(codigo_glosa, num_contrato)}
            </p>
        </div>"""
        val_en_disputa = 0.0
    else:
        val_en_disputa = abs(val_rechazado)
        argumento = f"""
        <div style="background:#fef3c7;border-left:4px solid #f59e0b;padding:20px;margin:15px 0;border-radius:8px;">
            <h4 style="color:#92400e;margin:0 0 10px 0;">RESPUESTA A GLOSA</h4>
            <p style="font-size:13px;line-height:1.8;color:#78350f;">
                ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE <strong>{_pesos_col(val_ac)}</strong>,
                CORRESPONDIENTE {servicio_descr}. {_motivo_de_aceptacion(codigo_glosa, num_contrato)}
            </p>
            <p style="font-size:13px;line-height:1.8;color:#78350f;">
                EL VALOR RESTANTE DE <strong>{_pesos_col(val_en_disputa)}</strong> NO SE ACEPTA POR LA
                ESE HUS Y SE SUSTENTA EN LA ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE ANEXA.
            </p>
        </div>"""

    tabla_codigos = f"""
    <table style="width:100%;border-collapse:collapse;font-size:11px;margin-bottom:15px;background:white;border:1px solid #cbd5e1;">
        <thead>
            <tr style="background:#0f172a;color:white;">
                <th style="padding:10px;text-align:center;font-weight:700;letter-spacing:.3px;">CÓDIGO GLOSA</th>
                <th style="padding:10px;text-align:center;font-weight:700;letter-spacing:.3px;">VALOR OBJETADO</th>
                <th style="padding:10px;text-align:center;font-weight:700;letter-spacing:.3px;">CÓDIGO RESPUESTA</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td style="padding:10px;text-align:center;font-weight:700;border-bottom:1px solid #e2e8f0;">{codigo_glosa}</td>
                <td style="padding:10px;text-align:center;font-weight:700;color:#0f172a;border-bottom:1px solid #e2e8f0;">{_pesos_col(val_obj)}</td>
                <td style="padding:10px;text-align:center;border-bottom:1px solid #e2e8f0;">
                    <b>{cod_resp}</b><br>
                    <span style="font-size:10px;color:#64748b;">{desc_resp}</span>
                </td>
            </tr>
        </tbody>
    </table>"""

    tabla_valores = f"""
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;margin-top:15px;">
        <div style="font-weight:700;color:#334155;margin-bottom:10px;font-size:11px;letter-spacing:.4px;text-transform:uppercase;">Resumen de valores</div>
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <tr>
                <td style="padding:6px 8px;color:#475569;">Valor objetado</td>
                <td style="padding:6px 8px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums;">{_pesos_col(val_obj)}</td>
            </tr>
            <tr>
                <td style="padding:6px 8px;color:#047857;">Valor aceptado</td>
                <td style="padding:6px 8px;text-align:right;font-weight:700;color:#047857;font-variant-numeric:tabular-nums;">{_pesos_col(val_ac)}</td>
            </tr>"""
    if estado == "PARCIALMENTE_ACEPTADA":
        tabla_valores += f"""
            <tr>
                <td style="padding:6px 8px;color:#b91c1c;">Valor en disputa</td>
                <td style="padding:6px 8px;text-align:right;font-weight:700;color:#b91c1c;font-variant-numeric:tabular-nums;">{_pesos_col(val_en_disputa)}</td>
            </tr>"""
    tabla_valores += """
        </table>
    </div>"""

    return tabla_codigos + argumento + tabla_valores


def _la_parcial_ya_trae_su_defensa(dictamen: str, val_obj: float, val_ac: float) -> bool:
    """¿El papel ya trae la aceptación parcial arriba y la defensa de la
    diferencia debajo? Lo arma el servicio cuando le llega el valor aceptado
    (decisión de Yesid del 06-10, ver `parrafo_aceptacion_parcial`). En ese
    caso no hay nada que reemplazar: el veredicto ya es el de ese papel.
    """
    from html import unescape

    diferencia = val_obj - val_ac
    if diferencia <= 0:
        return False
    texto = unescape(re.sub(r"<[^>]+>", " ", dictamen or ""))
    texto = re.sub(r"\s+", " ", texto).upper()
    cifra = _pesos_col(diferencia).replace("$", "")
    return bool(
        re.search(
            r"LA DIFERENCIA DE \$\s?" + re.escape(cifra) + r" NO ES ACEPTADA, POR LAS RAZONES",
            texto,
        )
    )


def _veredicto_de_la_aceptacion(
    resultado, estado: str, dictamen: str, eps: str, val_obj: float, val_ac: float
) -> None:
    """El veredicto de una aceptación es el del papel que se entrega.

    06-10-2026 (HUS0000538275, AU0601 de $804.000, prueba de Yesid). Con
    «Valor aceptado» lleno, la IA redacta igual una defensa, los frenos y el
    control de calidad la revisan, y después ese escrito se reemplaza por el
    texto de aceptación del área. El veredicto se quedaba con lo que se había
    medido sobre la defensa, que ya no está en el papel:
      · GL-4960, aceptación total: «NO LISTO PARA RADICAR — Responde a otra
        cosa: no contesta lo que la entidad objeta». Una aceptación no discute
        la objeción; es la decisión del 28-09, que ya regía para los botones
        «Aceptar 100 %» y «Aceptar parcial».
      · GL-4959, aceptación parcial: «VALIDADO», con dos citas por revisar
        (Ley 100 y Res. 2284) que no aparecen en el papel.

    Ahora se revisa el papel que se entrega, con el mismo revisor de citas (no
    llama a la IA). Se quitan los recuadros que hablaban de la defensa: el
    riesgo de ratificación, la confianza, el piloto automático y sus avisos.

    La aceptación parcial normalmente ya no llega aquí: el servicio la arma con
    la defensa de la diferencia (decisión de Yesid del 06-10, ver
    `_la_parcial_ya_trae_su_defensa`). Si llega —un papel que no pasó por la
    IA—, queda NO LISTA: dice que la parte no aceptada «SE SUSTENTA EN LA
    ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE ANEXA», y esa argumentación no va
    en el papel. Radicada así, la entidad ratifica esa parte sin discutirla.
    """
    from app.services.glosa_service import _bloqueos_para_radicar

    revision_fallida = False
    try:
        from app.services.citation_verifier import verificar_citas

        resultado.verificacion_citas = verificar_citas(dictamen, eps=eps or "")
    except Exception as e:  # pragma: no cover - sin revisor no hay sello
        # Antes, `logger.debug` y el escrito podía salir LISTO sin revisar (A3).
        logger.warning(f"[ACEPTACION] el revisor de citas no corrió: {e}")
        resultado.verificacion_citas = None
        revision_fallida = True
    resultado.riesgo_ratificacion = None
    resultado.confianza = None
    resultado.auto_pilot = None
    motivos = _bloqueos_para_radicar(dictamen, resultado.verificacion_citas)
    if revision_fallida:
        from app.services.marcas_de_bloqueo import motivo_revision_fallida

        motivos.append(motivo_revision_fallida(["la revisión de las citas"]))
    resultado.correcciones = []
    if estado == "PARCIALMENTE_ACEPTADA":
        falta = (
            f"Dice que la parte no aceptada ({_pesos_col(val_obj - val_ac)}) se sustenta "
            "en una argumentación que se anexa, y esa argumentación no va en el escrito"
        )
        motivos.append(falta)
        resultado.correcciones = [
            f"OJO: {falta}. Escríbala antes de radicar, o la entidad ratifica esa parte "
            "sin discutirla: el dictamen quedó marcado como NO listo."
        ]
    from app.services.marcas_de_bloqueo import separar_datos_y_defectos

    defectos, datos = separar_datos_y_defectos(motivos)
    resultado.motivos_bloqueo = defectos
    resultado.bloqueado_para_radicar = bool(defectos)
    resultado.faltan_datos = datos or None


def _lo_aceptado_que_se_pide(modo: str, valor_aceptado, parcial) -> float:
    """Lo que el gestor pide aceptar, antes de leer el objetado.

    06-10-2026 — el botón «◐ Aceptar parcial» manda su valor aparte del campo
    «Valor aceptado». Sin esto la base guardaba «aceptado $0» y el estado de
    una defensa, aunque el papel acepte una parte.

    19-10-2026 (revisión en contra) — y el modo MANDA sobre el campo: la
    pastilla dice «Acepta: $X · parcial» y esconde el campo, pero la página lo
    mandaba igual, y ganaba la cifra que no se veía.

    «Aceptar 100 %» acepta el objetado, que se conoce después: aquí vale lo
    del campo y `_plata_del_escrito` lo cambia.
    """
    val_ac = parse_valor_cop(valor_aceptado)
    _parcial = float(parcial or 0)
    if modo == "aceptar_parcial" and (_parcial > 0 or val_ac <= 0):
        return _parcial
    return val_ac


# 12-11-2026 (prueba y error de «Analizar glosa», punto 6). El campo «Valor
# aceptado» se leía con manga ancha: «5mil» quedaba en $ 5, «1e4» en $ 14,
# «-5000» en menos $ 5.000 guardados y «0,5» en 50 centavos, con la glosa
# «parcialmente aceptada». Es plata que el hospital acepta: o es un número
# claro, o se pregunta.
_NADA_ACEPTADO = frozenset({"", "0", "no", "n/a", "na", "nada", "ninguno", "ninguna", "cero"})
_NUMERO_CLARO = re.compile(r"^\$?\s*(?:\d{1,3}(?:[.,\s]\d{3})+|\d+)(?:[.,]\d{1,2})?$")


def valor_aceptado_que_no_se_entiende(valor_aceptado) -> Optional[str]:
    """El porqué, en palabras para el gestor, o None si lo escrito es claro.

    Es claro: vacío, «0», «no» (no se acepta nada) o un número de cero para
    arriba, con o sin puntos de miles («5000», «5.000», «$ 5.000», «5.000,50»).
    """
    crudo = str(valor_aceptado if valor_aceptado is not None else "").strip()
    if crudo.lower() in _NADA_ACEPTADO:
        return None
    if not _NUMERO_CLARO.match(crudo):
        return (
            f"El valor aceptado «{crudo[:40]}» no es un número claro. Escríbalo solo con "
            "números, por ejemplo 5000 o 5.000. Si no se acepta nada, deje 0."
        )
    valor = parse_valor_cop(crudo)
    if 0 < valor < 1:
        return (
            f"El valor aceptado «{crudo[:40]}» es menos de un peso. Escriba el valor "
            "completo, por ejemplo 5000. Si no se acepta nada, deje 0."
        )
    return None


def fecha_que_esta_en_el_futuro(fecha_radicacion, fecha_recepcion, hoy=None) -> Optional[str]:
    """El porqué, o None. 12-11-2026 (punto 7): con el año mal digitado
    (10-01-2027 y 20-03-2027) el motor contestaba una «extemporánea»."""
    if hoy is None:
        from app.core.tz import ahora_bogota

        hoy = ahora_bogota().date()
    for nombre, fecha in (
        ("de radicación de la factura", fecha_radicacion),
        ("de recepción de la glosa", fecha_recepcion),
    ):
        if fecha is not None and fecha > hoy:
            return (
                f"La fecha {nombre} ({fecha.strftime('%d/%m/%Y')}) está en el futuro: hoy es "
                f"{hoy.strftime('%d/%m/%Y')}. Revise el día, el mes y el año."
            )
    return None


# 19-11-2026 (PN-60). La fecha de recepción ya no se pide: cambia PN-51 y PN-55,
# del mismo día. Yesid: «quitar lo de las fechas mejor que no sea obligatorio
# colocarla en su lugar como yo subo el excel ya deberia leer la fecha y
# traerla automaticamente». Si no viene, el motor la busca en el libro de
# recepción que ya se subió, con las reglas de PN-53, ANTES de armar el escrito:
# con ella el escrito también cuenta si la entidad glosó tarde. La que se
# escribe a mano manda.
FACTURA_SIN_CONFIRMAR_PARA_LA_FECHA = (
    "La factura se leyó del texto y no está confirmada: escríbala en «N° Factura» "
    "para que el motor busque la fecha en el libro."
)


def buscar_la_fecha_en_el_libro(db, data, texto: str = ""):
    """(hallazgo, motivo): la fecha del libro para la glosa que llegó sin ella.

    `hallazgo` trae la fecha y la glosa del libro de donde salió, o es None.
    `motivo` dice, en claro, por qué no se encontró. No cambia nada.
    """
    from app.services import fecha_de_recepcion_del_libro as _fechas

    if getattr(data, "fecha_recepcion", None) is not None:
        return None, ""
    # La que el motor leyó de un rótulo del texto y no está confirmada puede ser
    # la OTRA factura (la que la entidad nombra en una FA2702): no se usa.
    if getattr(data, "factura_por_confirmar", False):
        return None, FACTURA_SIN_CONFIRMAR_PARA_LA_FECHA
    causales = causales_del_texto(texto)
    try:
        h = _fechas.fecha_para(
            db,
            factura=getattr(data, "numero_factura", "") or "",
            etapa=getattr(data, "etapa", "") or "",
            codigo_glosa=causales[0] if len(causales) == 1 else "",
            valor_objetado=objetado_del_texto(texto),
        )
    except Exception as e:  # noqa: BLE001 — sin la búsqueda sigue sin fecha, como antes
        logger.warning(f"[FECHA-LIBRO] no se pudo buscar la fecha en el libro: {e}")
        return None, "No se pudo mirar el libro de recepción."
    if not h.fecha:
        return None, h.motivo
    dia = date.fromisoformat(h.fecha)
    radicacion = getattr(data, "fecha_radicacion", None)
    if radicacion and dia < radicacion:
        return None, (
            f"La fecha del libro ({dia:%d/%m/%Y}) es anterior a la radicación de la "
            f"factura ({radicacion:%d/%m/%Y}): no se usó."
        )
    return h, ""


def avisar_de_la_fecha(
    db, resultado, hallazgo, motivo: str, quien: str, puesta: bool = False
) -> None:
    """Después de guardar (PN-60): lo que se le dice al gestor sale de lo que
    pasó al guardar. `puesta` es True solo si el motor le puso a la glosa la
    fecha del libro (una fila que ya tenía la suya no cuenta). Entonces queda
    en «Auditoría» con la glosa de donde salió. Si la glosa quedó sin fecha,
    se dice por qué."""
    from app.models.db import GlosaRecord as _GR
    from app.services import fecha_de_recepcion_del_libro as _fechas

    gid = getattr(resultado, "glosa_id", None)
    if not gid:
        return
    try:
        guardada = db.query(_GR.fecha_recepcion).filter(_GR.id == gid).scalar()
        dia = _fechas._dia_de_calendario(guardada)
        aviso = ""
        if dia is None:
            aviso = _fechas.QUEDA_SIN_FECHA.format(motivo=motivo or _fechas.SIN_LIBRO)
        elif puesta and hallazgo is not None and hallazgo.fecha == dia.isoformat():
            db.add(_fechas.nota_de_la_fecha(gid, hallazgo, quien=quien, regla="PN-60"))
            db.commit()
            aviso = _fechas.TOMADA_DEL_LIBRO.format(
                fecha=f"{dia:%d/%m/%Y}", de_la_glosa=hallazgo.de_la_glosa
            )
        if aviso:
            resultado.correcciones = list(getattr(resultado, "correcciones", None) or []) + [aviso]
    except Exception as e:  # noqa: BLE001 — un aviso no tumba un análisis ya guardado
        logger.warning(f"[FECHA-LIBRO] glosa {gid}: no se pudo avisar de la fecha: {e}")


# Los textos con que se niega la plata que no se adivina (MP-08). Son los
# mismos en /analizar y en «Re-analizar» (`glosas._frenar_plata_del_reanalisis`).
FALTA_CUANTO_SE_ACEPTA = "Para aceptar una parte, escriba cuánto se acepta (más de $0)."
SIN_OBJETADO_LEGIBLE = (
    "No se pudo leer el valor objetado de esta glosa: sin él no se sabe si se "
    "acepta todo o una parte. Escríbalo en el texto (por ejemplo «VALOR "
    "OBJETADO $ 100.000») y vuelva a analizar."
)


def causales_del_texto(texto) -> list[str]:
    """Las causales de la glosa, contadas como las cuenta el motor: el texto en
    mayúsculas y limpio (`limpiar_ruido_glosa` junta «TA 08 01», como lo manda
    COOSALUD). Tercera revisión del 19-10-2026: «Re-analizar» las contaba sobre
    el texto crudo, no veía «TA 08 01» ni las minúsculas y aceptaba en bloque
    una glosa de dos causales que /analizar negaba. Es la que usan /analizar y
    «Re-analizar» para la plata (MP-08).
    """
    return codigos_de_glosa(limpiar_ruido_glosa(str(texto or "").upper()))


def objetado_del_texto(texto) -> float:
    """Lo objetado que el motor lee del texto, sin la IA.

    Es la cifra con que `_plata_del_escrito` decide la plata de un análisis
    nuevo: el motor la pone en `valor_objetado` con su lector
    (`GlosaService._extraer_valor` sobre el texto en mayúsculas y limpio) y,
    si ese no da nada, se mira `_extraer_valores_glosa`, como allá. Tercera
    revisión del 19-10-2026: con ella se niega antes de la IA lo que después
    se iba a negar igual.
    """
    limpio = limpiar_ruido_glosa(str(texto or "").strip().upper())
    objetado = parse_valor_cop(GlosaService._extraer_valor(limpio))
    if objetado <= 0:
        objetado = float(_extraer_valores_glosa(texto or "").get("objetado", 0.0) or 0)
    return objetado


def no_se_acepta_en_bloque(causales: list[str]) -> str:
    return (
        f"Esta glosa trae {len(causales)} causales ({', '.join(causales)}) y cada una "
        "tiene su valor: el papel de aceptación solo nombraría la primera. Acepte "
        "cada causal por separado, pegándola sola en «Analizar glosa»."
    )


def lo_aceptado_pasa_lo_objetado(aceptado: float, objetado: float) -> str:
    return (
        f"Lo aceptado ({_pesos_col(aceptado)}) pasa lo objetado ({_pesos_col(objetado)}). "
        "Revise el valor aceptado."
    )


def _frenar_la_plata_antes_de_la_ia(modo: str, valor_aceptado, parcial, tabla_excel: str) -> None:
    """Lo de la plata que se sabe sin la IA, antes de pagarla (segunda revisión
    del 19-10-2026). Son las mismas reglas de `_plata_del_escrito`, que las
    vuelve a mirar antes de guardar: una aceptación en una glosa de varias
    causales, aceptar sin objetado legible, «Aceptar parcial» sin cifra y lo
    aceptado mayor que lo objetado.

    Tercera revisión del 19-10: el objetado no lo lee la IA, lo lee el motor
    del texto (`objetado_del_texto`), así que lo de las dos últimas también se
    sabe antes. Antes el 422 llegaba después de pagar la IA.
    """
    val_ac = _lo_aceptado_que_se_pide(modo, valor_aceptado, parcial)
    acepta = modo in ("aceptar_total", "aceptar_parcial") or val_ac > 0
    if acepta:
        causales = causales_del_texto(tabla_excel)
        if len(causales) > 1:
            raise HTTPException(422, no_se_acepta_en_bloque(causales))
    objetado = objetado_del_texto(tabla_excel) if acepta else 0.0
    if acepta and objetado <= 0:
        raise HTTPException(422, SIN_OBJETADO_LEGIBLE)
    if modo == "aceptar_parcial" and val_ac <= 0:
        raise HTTPException(422, FALTA_CUANTO_SE_ACEPTA)
    # «Aceptar 100 %» acepta lo objetado: la cifra del campo no cuenta
    # (`_plata_del_escrito` la cambia por el objetado).
    if acepta and modo != "aceptar_total" and val_ac > objetado + 0.5:
        raise HTTPException(422, lo_aceptado_pasa_lo_objetado(val_ac, objetado))


def _freno_de_la_fila_antes_de_la_ia(
    db,
    *,
    numero_factura: Optional[str],
    etapa: str,
    tabla_excel: str,
    modo: str,
    valor_aceptado,
    parcial,
    concepto_id: Optional[str],
) -> None:
    """La nota crédito o el veredicto de la EPS de la fila que se va a
    reutilizar, antes de pagar la IA (segunda revisión del 19-10-2026).

    Es el mismo `freno_de_lo_ya_cerrado` de `_persistir_y_responder`, que sigue
    allá como la comprobación definitiva. Aquí se adelanta solo cuando no hay
    que adivinar la fila: un solo código en el texto, UNA sola glosa guardada
    con esa factura, ese código y esa etapa, y del mismo CUPS que se lee del
    texto (`fila_que_se_puede_reutilizar` exige el CUPS). Con «Aceptar 100 %»
    no se adelanta: lo aceptado es el objetado, y lo frena la comprobación
    definitiva.

    Tercera revisión del 19-10: corre apenas se sabe la factura, antes del OCR
    de los soportes del servidor y del auditor forense, y por eso el CUPS sale
    solo del texto de la glosa (los PDF solo descartan candidatos; la
    comprobación definitiva los mira).
    """
    if str(concepto_id or "").strip() or not str(numero_factura or "").strip():
        return
    if modo == "aceptar_total":
        return
    codigos = causales_del_texto(tabla_excel)
    if len(codigos) != 1:
        return
    from app.models.db import GlosaRecord as _GR

    filas = (
        db.query(_GR)
        .filter(_GR.factura == numero_factura)
        .filter(_GR.codigo_glosa == codigos[0])
        .filter(_GR.etapa == etapa)
        .limit(2)
        .all()
    )
    if len(filas) != 1:
        return
    val_ac = _lo_aceptado_que_se_pide(modo, valor_aceptado, parcial)
    objetado = objetado_del_texto(tabla_excel)
    cups, _ = _extraer_cups_servicio(tabla_excel or "", "", montos_excluir=[objetado, val_ac])
    if (filas[0].cups_servicio or "") != (cups or ""):
        return
    from app.api.routers.glosas import freno_de_lo_ya_cerrado

    freno_de_lo_ya_cerrado(filas[0], val_ac)


def _plata_del_escrito(
    resultado,
    data,
    *,
    eps: str,
    valor_aceptado,
    tabla_excel: str,
    contexto_pdf: str,
    req_id: str,
    db=None,
    con_banner_tarifa: bool = True,
    objetado_guardado: float = 0.0,
    frenar_lo_pedido: bool = True,
) -> dict:
    """Lo que se acepta, el estado, el código y el papel final de una respuesta.

    Es el tramo de `_persistir_y_responder` que decide la plata, sacado aparte
    el 19-10-2026 para que «Re-analizar» use la MISMA regla (Yesid: «P-79 -
    debe respectar», MP-08). Antes re-analizar se lo saltaba: siempre
    defendía y nunca tocaba el valor aceptado ni el código guardados.

    ``frenar_lo_pedido``: niega con 422, antes de guardar, la plata que no se
    adivina (varias causales, sin objetado, la parcial sin cifra, lo aceptado
    de más). «Re-analizar» lo pasa en False porque ya lo frenó antes de llamar
    a la IA, y solo frena lo que el gestor pide en ese momento
    (`glosas._frenar_plata_del_reanalisis`).
    """
    val_obj = parse_valor_cop(getattr(resultado, "valor_objetado", "") or "")
    _modo = str(getattr(data, "modo_respuesta", "") or "").lower()
    val_ac = _lo_aceptado_que_se_pide(
        _modo, valor_aceptado, getattr(data, "valor_aceptado_parcial", 0)
    )

    # 20-08-2026 (caso real de Yesid, COMPAÑIA MUNDIAL DE SEGUROS). La glosa
    # decía "SO5801 - ausencia total de soporte de la curacion, VALOR GLOSADO
    # 100000" y el gestor aceptó $40.000 en el formulario. El dictamen salió:
    #
    #     GLOSA ACEPTADA AL 100%  ·  RE9702  ·  Valor objetado $40.000
    #
    # Era una aceptación PARCIAL: se objetaron cien mil y se aceptaron
    # cuarenta. Al no traer la IA el valor objetado, quedaba en cero, y el
    # respaldo de abajo lo daba por aceptación total igualando objetado a
    # aceptado. Radicado así, el hospital renuncia a los $60.000 que sí estaba
    # defendiendo, y encima lo certifica con un RE9702 «aceptada al 100%».
    #
    # El dato estaba escrito en la propia glosa. `_extraer_valores_glosa` ya
    # sabía leerlo —"valor glosado 100000" → objetado 100000—; nadie le
    # preguntaba. Solo se consulta cuando la IA no trajo el valor, así que
    # cuando sí lo trae manda la IA y esto no cambia nada.
    if val_obj <= 0:
        objetado_en_texto = _extraer_valores_glosa(tabla_excel or "").get("objetado", 0.0)
        if objetado_en_texto > 0:
            val_obj = objetado_en_texto
            logger.info(
                f"[{req_id}] valor objetado tomado del texto de la glosa: "
                f"{_pesos_col(objetado_en_texto)} (la IA no lo extrajo)"
            )

    # 30-09-2026 (caso 2 de la prueba) — en una glosa de varios códigos, el
    # escrito y el cuadro de tarifa van con el valor del código principal; el
    # estado, la aceptación y el registro siguen con el de la glosa entera,
    # como antes (`GlosaResult.valor_objetado_glosa`).
    val_obj_codigo = val_obj
    _val_glosa = parse_valor_cop(getattr(resultado, "valor_objetado_glosa", None) or "")
    if _val_glosa > 0:
        val_obj = _val_glosa

    # Re-analizar: lo objetado guardado en la fila manda, con él se frenó lo
    # pedido (`glosas._objetado_de_la_glosa`). Cuarta revisión del 19-10: solo
    # mandaba si el motor no leía nada, y con 40.659 guardados y «157.659,00» en
    # el texto, «Aceptar 100 %» guardaba 157.659 aceptados de 40.659 objetados.
    # En $0 (el clon de una glosa) vale lo que lee el motor, como en /analizar.
    # Si el motor leyó otra cifra, su plantilla de «Aceptar 100 %» la nombra, y
    # ese papel no se queda (abajo).
    _el_motor_leyo_otra = False
    aviso_objetado = ""
    if objetado_guardado and float(objetado_guardado) > 0:
        _el_motor_leyo_otra = val_obj > 0 and abs(val_obj - float(objetado_guardado)) > 0.5
        # P-89 (Yesid, 09-12-2026, G-73): manda lo guardado, y se avisa cuando el
        # texto dice otra cifra. Lo guardado es lo que va al Excel del DGH.
        if _el_motor_leyo_otra:
            aviso_objetado = aviso_de_otra_cifra_en_el_texto(float(objetado_guardado), val_obj)
        val_obj = float(objetado_guardado)
        val_obj_codigo = val_obj_codigo if val_obj_codigo > 0 else val_obj
    # Lo que no se adivina (MP-08), con la misma regla de re-analizar: acepta
    # quien marca «Aceptar» o escribe un valor aceptado. Segunda revisión del
    # 19-10: antes solo frenaba con los botones, y con el campo «Valor
    # aceptado» lleno se colaban el caso del 20-08 (sin objetado) y la
    # aceptación de una glosa de varias causales.
    _acepta = _modo in ("aceptar_total", "aceptar_parcial") or (frenar_lo_pedido and val_ac > 0)
    if frenar_lo_pedido and _acepta:
        _causales = causales_del_texto(tabla_excel)
        if len(_causales) > 1:
            raise HTTPException(422, no_se_acepta_en_bloque(_causales))
    # Aceptar sin saber cuánto se objetó es adivinar si es total o parcial (el
    # caso del 20-08): «Aceptar 100 %» quedaba con $0 y RE9702, y «Aceptar
    # parcial» se volvía una aceptación TOTAL por lo aceptado. No se guarda nada.
    if _acepta and val_obj <= 0:
        raise HTTPException(422, SIN_OBJETADO_LEGIBLE)
    # «Aceptar parcial» sin cifra salía «SE RECONOCE COMO PROCEDENTE LA SUMA DE
    # $0», RESPONDIDA y RE9801, y entraba al Excel de DGH.
    if frenar_lo_pedido and _modo == "aceptar_parcial" and val_ac <= 0:
        raise HTTPException(422, FALTA_CUANTO_SE_ACEPTA)
    # «Aceptar 100 %» (19-10-2026, MP-08): el escrito acepta todo el objetado
    # y la base guardaba «aceptado $0» con RE9702 (el valor solo se ponía
    # para la parcial). Ahora la base dice lo mismo que el papel, aunque el
    # campo «Valor aceptado» traiga otra cifra.
    _total_por_el_modo = False
    if _modo == "aceptar_total":
        val_ac = val_obj
        _total_por_el_modo = True
    # Un cero de más ($8.040.000 de $804.000): antes quedaba NO LISTO solo en la
    # respuesta y la base guardaba la plata, que las sumas sí cuentan.
    if frenar_lo_pedido and val_obj > 0 and val_ac > val_obj + 0.5:
        raise HTTPException(422, lo_aceptado_pasa_lo_objetado(val_ac, val_obj))

    if con_banner_tarifa:
        _fecha_srv, _fecha_cierta = _la_fecha_del_dictamen(resultado, data)
        _agregar_banner_tarifa_post(
            db,
            resultado,
            eps,
            tabla_excel,
            contexto_pdf,
            val_obj_codigo,
            val_ac,
            req_id,
            fecha_servicio=_fecha_srv,
            fecha_cierta=_fecha_cierta,
        )

    # Lo objetado que se leyó (del motor, del texto o de la fila), antes de que
    # `_decidir_estado_y_codigo` lo iguale a lo aceptado cuando no hay cifra:
    # ese es para el estado, no es una lectura, y no se guarda como objetado.
    val_obj_leido = val_obj
    val_obj, estado, cod_resp_acept, desc_resp_acept = _decidir_estado_y_codigo(
        val_obj,
        val_ac,
    )

    dictamen_final = resultado.dictamen
    _parcial_defendida = estado == "PARCIALMENTE_ACEPTADA" and _la_parcial_ya_trae_su_defensa(
        resultado.dictamen, val_obj, val_ac
    )
    # Con «Aceptar 100 %» el motor ya redactó la aceptación con su plantilla
    # (la del 28-09): se queda ese papel; solo cambian el valor y el código.
    # Menos cuando nombra una cifra que no es la objetada guardada (re-analizar):
    # el papel diría «$ 175.400» y la base y el DGH, $40.000.
    if (
        estado in ("ACEPTADA", "PARCIALMENTE_ACEPTADA")
        and not _parcial_defendida
        and (not _total_por_el_modo or _el_motor_leyo_otra)
    ):
        dictamen_final = _construir_dictamen_aceptacion(
            eps=eps,
            codigo_glosa=getattr(resultado, "codigo_glosa", "") or "",
            val_obj=val_obj,
            val_ac=val_ac,
            estado=estado,
            cod_resp=cod_resp_acept,
            desc_resp=desc_resp_acept,
            tabla_excel=tabla_excel,
            contexto_pdf=contexto_pdf,
        )
        _veredicto_de_la_aceptacion(resultado, estado, dictamen_final, eps, val_obj, val_ac)

    tipo_final = f"RESPUESTA {cod_resp_acept}" if cod_resp_acept else getattr(resultado, "tipo", "")

    return {
        "val_obj": val_obj,
        "val_obj_leido": val_obj_leido,
        "val_obj_codigo": val_obj_codigo,
        "val_ac": val_ac,
        "estado": estado,
        "cod_resp_acept": cod_resp_acept,
        "desc_resp_acept": desc_resp_acept,
        "dictamen_final": dictamen_final,
        "tipo_final": tipo_final,
        "aviso_objetado": aviso_objetado,
    }


def aviso_de_otra_cifra_en_el_texto(guardado: float, del_texto: float) -> str:
    """P-89: el aviso cuando lo objetado guardado y el del texto de la glosa no son
    la misma cifra. Manda lo guardado; el gestor decide si lo corrige."""
    return (
        f"La glosa tiene guardados {_pesos_col(guardado)} objetados, y el texto dice "
        f"{_pesos_col(del_texto)}. El escrito y la plata se hicieron con lo guardado, que "
        "es lo que va al Excel del DGH: si la cifra guardada está mal, corríjala en la "
        "ficha de la glosa y vuelva a analizar."
    )


def aviso_de_choque_de_radicacion(guardada, del_formulario) -> str:
    """El aviso para el gestor cuando la «F. Radicación» del formulario no es la
    que la glosa ya tenía guardada (20-10-2026, revisión en contra del arreglo
    de la fecha de radicación).

    La base conserva la guardada (no se pisa la que trajo la importación) y el
    escrito sale con la del formulario; «Re-analizar» y el lote usan la
    guardada (DS-15), así que pueden decir otra cosa. Antes eso solo quedaba en
    el registro del servidor. Lleva «antes de radicar» para que la pantalla lo
    ponga en la caja «Revise» (`pintarCorrecciones`). Cuál de las dos fechas
    manda lo decide Yesid.
    """

    def _dia(valor) -> str:
        try:
            a_fecha = getattr(valor, "date", None)
            return (a_fecha() if callable(a_fecha) else valor).strftime("%d-%m-%Y")
        except Exception:  # un aviso jamás tumba el análisis
            return str(valor)

    return (
        f"La glosa ya tenía guardada la fecha de radicación de la factura "
        f"{_dia(guardada)} y el formulario dice {_dia(del_formulario)}. Este escrito "
        f"se armó con la del formulario, pero la base conserva la guardada: "
        f"«Re-analizar» y «Generar respuestas en lote» usarán la guardada y pueden "
        f"salir distintos. Confirme cuál es la correcta antes de radicar."
    )


#: Lo que `_persistir_el_veredicto_y_el_expediente` le devuelve a `_persistir_y_responder`.
_SALIDAS_DE_PERSISTIR_3 = ("_glosa_del_libro",)


def _persistir_el_veredicto_y_el_expediente(
    *,
    _estado_previo,
    _nota_credito_de,
    _rdc,
    _veredicto_de_la_eps,
    concepto_del_libro,
    current_user,
    data,
    db,
    dictamen_final,
    eps,
    estado,
    glosa_repo,
    req_id,
    resultado,
    ya_lo_contestaban,
    glosa=_NO_EXISTE,
) -> dict:
    """Guardar y responder, 3 de 3: el LISTO / NO LISTO con la huella del escrito, lo que quedó a
    medias, el concepto del libro y la verificación contractual en el expediente.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_persistir_y_responder`, con sus comentarios
    y en el mismo orden.

    Devuelve, con los mismos nombres, lo que `_persistir_y_responder` lee después.
    """
    # Lo que no existía en `_persistir_y_responder` tampoco existe aquí.
    if glosa is _NO_EXISTE:
        del glosa
    # El LISTO / NO LISTO queda guardado con la huella del escrito (29-10-2026,
    # paso 3.1 del plan de la página nueva): la bandeja lo muestra sin
    # volver a analizar. Si falla, el análisis sigue: es un dato de pantalla.
    try:
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(glosa, resultado, dictamen_final)
        db.commit()
    except Exception as _e_ver:
        db.rollback()
        logger.warning(f"[{req_id}] [VEREDICTO] no se guardó: {_e_ver}")

    # 12-11-2026 (prueba y error de «Analizar glosa», punto 3). Lo que un gestor
    # analizaba a mano quedaba guardado sin gestor: no le salía en «Mis glosas»,
    # no le contaba en Gestión y el Mando la mostraba «sin gestor». Si la glosa
    # no tiene gestor y quien la analiza es un gestor, queda a su nombre. La de
    # coordinación o administración sigue sin gestor, para repartirla (las
    # glosas van en gestores: P-193).
    if (
        (getattr(current_user, "rol", "") or "").strip().upper() == "AUDITOR"
        and not (glosa.auditor_email or "").strip()
        and not (glosa.gestor_nombre or "").strip()
    ):
        glosa.auditor_email = current_user.email
        glosa.gestor_nombre = (getattr(current_user, "nombre", "") or "").strip() or (
            current_user.email
        )
        try:
            db.commit()
        except Exception as _e_ges:
            db.rollback()
            logger.warning(f"[{req_id}] [GESTOR] no se anotó quién la analizó: {_e_ges}")

    # 12-11-2026 (punto 5). Con dos códigos y la IA caída, el segundo quedó sin
    # contestar y la glosa salió RESPONDIDA. El escrito ya lo avisa
    # (`multi_codigo.construir_nota_fallidos_html`): con ese aviso la glosa queda
    # en revisión, que es sin contestar, hasta que alguien responda lo que falta.
    from app.services.multi_codigo import quedo_un_codigo_sin_contestar

    _a_medias = quedo_un_codigo_sin_contestar(dictamen_final)
    if estado == "RADICADA" and not _veredicto_de_la_eps(glosa) and not _nota_credito_de(glosa):
        glosa_repo.actualizar_estado(
            glosa.id,
            "EN_REVISION" if _a_medias else "RESPONDIDA",
            responsable=current_user.email,
        )

    logger.info(f"[{req_id}] Glosa guardada ID={glosa.id} | estado={estado}")

    # PN-82: el escrito queda en su concepto, esta fila se oculta (y las que lo
    # contestaban aparte), y la glosa del libro queda al día. Si falla, el
    # análisis ya está guardado: la pantalla no dice dónde quedó, y ya.
    _glosa_del_libro = None
    if concepto_del_libro is not None:
        try:
            _glosa_del_libro = _rdc.entregar(
                db,
                glosa,
                concepto_del_libro,
                quien=current_user.email,
                rol=getattr(current_user, "rol", "") or "",
                nombre=getattr(current_user, "nombre", "") or "",
                otras=ya_lo_contestaban,
                antes=_estado_previo,
            )
        except Exception as _e_ent:
            db.rollback()
            logger.warning(f"[{req_id}] [PN-82] no quedó en su concepto: {_e_ent}")

    # ── Expediente: la verificación contractual queda REGISTRADA ─────────
    # Regla del Contrato de Construcción: nada está terminado si no queda en
    # el expediente. El dictamen ya se arma con el contrato del día del hecho;
    # acá queda la constancia consultable —qué contrato se usó, si estaba
    # vigente ese día y con qué factor— en la línea de tiempo de la glosa.
    # Un fallo aquí no puede tumbar un análisis ya hecho.
    try:
        import json as _json

        from app.repositories.audit_repository import AuditRepository
        from app.services import malla_contractual as _mc

        _del_formulario = getattr(data, "fecha_radicacion", None) or getattr(
            data, "fecha_recepcion", None
        )
        # La misma fecha con que se armó el dictamen: la del formulario o, sin
        # ella, la de ingreso del RIPS que el motor leyó y devolvió en el
        # resultado (25-09-2026). Aquí no se vuelve al share de soportes.
        _del_rips = None if _del_formulario else getattr(resultado, "fecha_servicio_rips", None)
        _fecha_hecho = _del_formulario or _del_rips
        _dia = _fecha_hecho or date.today()
        _vig = _mc.vigente(eps, _dia)
        _conocidos = _mc.contratos_de(eps)
        if _vig is not None:
            _veredicto = "VIGENTE"
            _resumen_v = (
                f"Contrato {_vig.numero or 'sin número'} vigente el {_dia.isoformat()} "
                f"(factor {_vig.factor if _vig.factor is not None else 1.0})"
            )
        elif _conocidos:
            _veredicto = "SIN_CONTRATO_VIGENTE"
            _resumen_v = (
                f"Ningún contrato de {eps} regía el {_dia.isoformat()}: se defendió a SOAT pleno"
            )
        else:
            _veredicto = "PAGADOR_FUERA_DE_MALLA"
            _resumen_v = f"{eps} no está en la malla contractual"
        _constancia = {
            "veredicto": _veredicto,
            "resumen": _resumen_v,
            "fecha_hecho": _dia.isoformat(),
            "fecha_es_del_formulario": _del_formulario is not None,
            "fecha_es_del_rips": _del_rips is not None,
            "contrato": _vig.como_dict() if _vig else None,
            "malla_al": _mc.FECHA_MALLA.isoformat(),
        }
        _detalle = _json.dumps(_constancia, ensure_ascii=False)
        if len(_detalle) > 1900:
            # Cortar a ciegas dejaría un JSON ilegible: mejor sin la ficha
            # completa del contrato (el número ya va en valor_nuevo).
            _constancia["contrato"] = None
            _detalle = _json.dumps(_constancia, ensure_ascii=False)[:1900]
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=current_user.rol,
            accion="VERIFICACION_CONTRACTUAL",
            tabla="historial",
            registro_id=glosa.id,
            campo=_veredicto,
            valor_nuevo=(_vig.numero if _vig else "")[:200] or _veredicto,
            detalle=_detalle,
        )
        db.commit()
    except Exception:
        logger.warning(f"[{req_id}] verificación contractual no registrada", exc_info=True)
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PERSISTIR_3}


#: Lo que `_persistir_la_fila_de_la_glosa` le devuelve a `_persistir_y_responder`.
_SALIDAS_DE_PERSISTIR_2 = (
    "_aviso_de_fechas",
    "_estado_previo",
    "_nota_credito_de",
    "_rdc",
    "_veredicto_de_la_eps",
    "concepto_del_libro",
    "ya_lo_contestaban",
    "glosa",
)


def _persistir_la_fila_de_la_glosa(
    *,
    cod_resp,
    concepto_id,
    cup_ext,
    current_user,
    data,
    db,
    dictamen_final,
    eps,
    estado,
    etapa,
    fecha_del_libro,
    glosa_repo,
    numero_factura,
    numero_radicado,
    req_id,
    resultado,
    servicio_ext,
    tabla_excel,
    val_ac,
    val_obj,
) -> dict:
    """Guardar y responder, 2 de 3: la fila de la glosa, la que se reutiliza (sin duplicar) o
    una nueva, con el concepto del libro y la confianza.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_persistir_y_responder`, con sus comentarios
    y en el mismo orden.

    Devuelve, con los mismos nombres, lo que `_persistir_y_responder` lee después.
    """
    # R-backend 27-abr-2026: anti-duplicación.
    # Si ya existe una glosa para el par (factura, codigo_glosa, cups,
    # etapa) hacemos UPDATE en vez de INSERT. Esto evita los duplicados
    # que ocurrían cuando el frontend llamaba /analizar dos veces para
    # la misma glosa (ej. el gestor abre una respondida y vuelve a
    # darle Analizar). El frontend ya redirige a /reanalizar cuando
    # sabe el ID, pero esto es la doble salvaguarda en el server.
    existente = None
    try:
        # 17-09-2026 — EL ANTI-DUPLICADO SE COMÍA RENGLONES BUENOS.
        #
        # Factura HUS0000549506: el lote de 22 conceptos entregó 17. Los cinco
        # que faltaron —el 3, y el 12 al 15— no fallaron: son renglones que
        # comparten factura, código de glosa y CUPS con uno anterior. La
        # HUS0000549506 trae CUATRO bolsas de dextrosa 1982214-2 de $5.100, en
        # servicios distintos, y el anti-duplicado las juntó en una sola fila.
        # Comprobado corriendo la búsqueda contra una base en memoria: el
        # concepto 12 reutiliza la fila del concepto 11 y le pisa el dictamen.
        #
        # El anti-duplicado existe para otra cosa: que el auditor abra una
        # glosa ya respondida y le dé Analizar otra vez. En ese flujo la
        # pantalla no manda concepto_id —redirige a /reanalizar—, así que
        # nombrar un renglón y reabrir una glosa no se confunden.
        if str(concepto_id or "").strip():
            logger.info(
                f"[{req_id}] [ANTI-DUP] renglón {concepto_id} de la factura "
                f"{numero_factura}: fila propia, la que contesta ese concepto (PN-82)"
            )
        else:
            # La factura que el motor sacó del texto y está por confirmar no
            # llega en `numero_factura` (no se guarda), pero sirve para hallar
            # la fila que ya la tiene (sexta revisión en contra, 20-10).
            _por_confirmar = (
                str(getattr(data, "numero_factura", "") or "").strip()
                if getattr(data, "factura_por_confirmar", False)
                else ""
            )
            existente = fila_que_se_puede_reutilizar(
                db,
                numero_factura,
                resultado.codigo_glosa,
                etapa,
                cup_ext,
                texto=tabla_excel,
                factura_por_confirmar=_por_confirmar,
            )
    except Exception as _e_dup:
        logger.debug(f"[ANTI-DUP] Lookup falló: {_e_dup}")

    # 23-11-2026 (PN-82) — UNA FACTURA, UNA GLOSA. Yesid, con la HUS0000574652
    # tres veces en la bandeja: «el motor debe reconocer la factura no duplicarla
    # y siempre dejar el concepto mas reciente». Si este análisis contesta un
    # concepto de la glosa del libro (el que escogió en la caja de conceptos, o
    # el renglón del DGH pegado que nombra su número), la fila es la que ya
    # contesta ESE concepto, o la más nueva de las que lo contestaban aparte con
    # este mismo texto. Solo si no hay ninguna, sale una nueva. Al final,
    # `respuesta_del_concepto.entregar` deja el escrito en el concepto y oculta
    # esta fila: la que sale en la bandeja es la del libro.
    from app.services import respuesta_del_concepto as _rdc

    concepto_del_libro = None
    ya_lo_contestaban: list = []
    _estado_previo: dict = {}
    try:
        concepto_del_libro = (
            _rdc.concepto_de_la_glosa_del_libro(db, concepto_id)
            if str(concepto_id or "").strip()
            else _rdc.concepto_que_nombra_el_texto(db, tabla_excel, numero_factura)
        )
        if concepto_del_libro is not None:
            ya_lo_contestaban = _rdc.las_que_ya_lo_contestaban(
                db, concepto_del_libro, tabla_excel, etapa
            )
            existente = _rdc.glosa_que_lo_contesta(db, concepto_del_libro) or (
                ya_lo_contestaban[0] if ya_lo_contestaban else None
            )
            if existente is not None:
                _estado_previo = {existente.id: existente.estado or ""}
            logger.info(
                f"[{req_id}] [PN-82] concepto {concepto_del_libro.id} de la glosa "
                f"GL-{concepto_del_libro.glosa_id} del libro: "
                f"{'reescribe GL-' + str(existente.id) if existente else 'glosa nueva'}"
                f"{', y ' + str(len(ya_lo_contestaban)) + ' que salían aparte' if ya_lo_contestaban else ''}"
            )
    except Exception as _e_con:  # sin el concepto se guarda como siempre
        logger.warning(f"[{req_id}] [PN-82] no se pudo ver el concepto: {_e_con}")
        concepto_del_libro, ya_lo_contestaban, _estado_previo = None, [], {}

    _conf_score, _conf_nivel = _confianza_para_guardar(resultado)

    # 19-10-2026 (revisión en contra): la fila que se reutiliza puede tener nota
    # crédito o veredicto de la EPS. «⚡ Analizar todos» sobre una ACEPTADA con
    # la nota NC-77 la dejaba RESPONDIDA, con $0 y RE9901; una LEVANTADA
    # quedaba RESPONDIDA. Mismo freno que re-analizar (MP-08).
    from app.api.routers.glosas import (
        _nota_credito_de,  # noqa: F401 (sale del tramo por _SALIDAS_DE_PERSISTIR_2)
        _solo_la_fecha,
        _veredicto_de_la_eps,
        cambiar_lo_que_no_es_el_papel,
        freno_de_lo_ya_cerrado,
    )

    # 20-10-2026 (séptima revisión en contra): la fecha de radicación de la
    # factura que el gestor escribió en «F. Radicación» también se guarda. Solo
    # se guardaba la de recepción, y «Re-analizar» y el lote, que trabajan con
    # las fechas guardadas (DS-15), ya no veían la extemporaneidad: la glosa
    # pasaba de RE9502 a RE9901 en la base, en el papel y en el Excel del DGH.
    # Sin fecha en el formulario no se guarda nada (no se inventa).
    _radicacion_del_formulario = getattr(data, "fecha_radicacion", None) if data else None
    _aviso_de_fechas = None

    if existente:
        freno_de_lo_ya_cerrado(existente, val_ac)

    if existente:
        # UPDATE de la fila existente — sobreescribe dictamen y campos.
        from datetime import datetime, timezone as _tz

        # La fila que quedó sin factura (por confirmar) recibe la del campo. Con
        # el campo vacío, la que ya tenía su factura la conserva.
        if numero_factura and not (existente.factura or "").strip():
            existente.factura = numero_factura
        # PN-82: desde ya dice qué concepto contesta (así no vuelve a la vista).
        if concepto_del_libro is not None:
            existente.responde_concepto_id = concepto_del_libro.id
        existente.valor_objetado = val_obj
        existente.valor_aceptado = val_ac
        # El estado, el código y el sello, con la misma regla de re-analizar
        # (segunda revisión del 19-10): con nota crédito solo cambia el papel.
        cambiar_lo_que_no_es_el_papel(
            existente,
            estado=existente.estado if _veredicto_de_la_eps(existente) else estado,
            codigo=cod_resp,
        )
        existente.dictamen = dictamen_final
        existente.dictamen_generado_en = datetime.now(_tz.utc)
        existente.dias_restantes = resultado.dias_restantes
        existente.modelo_ia = (resultado.modelo_ia or "")[:100]
        existente.score = resultado.score
        # Solo se pisa si este análisis SÍ trajo Confianza: si no la trajo, se
        # conserva la del análisis anterior en vez de borrarla.
        if _conf_score is not None:
            existente.confianza_score = _conf_score
            existente.confianza_nivel = _conf_nivel
        existente.numero_radicado = numero_radicado or existente.numero_radicado
        existente.texto_glosa_original = tabla_excel or existente.texto_glosa_original
        existente.cups_servicio = cup_ext or existente.cups_servicio
        existente.servicio_descripcion = servicio_ext or existente.servicio_descripcion
        # 10-11-2026: un relleno («N/A», «PACIENTE NO IDENTIFICADO…») no pisa el
        # nombre que traía la glosa (glosa_service.paciente_a_guardar).
        existente.paciente = paciente_a_guardar(resultado.paciente, existente.paciente)
        # 02-12-2026: la cabecera dice el paciente de la ficha cuando los soportes no
        # lo nombran (antes decía «no identificado» con el nombre en la ficha).
        resultado.paciente_de_la_ficha = paciente_de_la_ficha(
            resultado.paciente, existente, current_user
        )
        # La escrita a mano se pone como siempre. La del libro (PN-60) solo si la
        # fila no tenía ninguna: no pisa la suya.
        if data and getattr(data, "fecha_recepcion", None):
            if fecha_del_libro is None:
                existente.fecha_recepcion = data.fecha_recepcion
            elif existente.fecha_recepcion is None:
                existente.fecha_recepcion = data.fecha_recepcion
                fecha_del_libro["puesta"] = True
        # La de radicación, solo si la fila no la tiene: la que trajo la
        # importación de recepción no se pisa. Si la del formulario es otra,
        # queda la guardada, se deja constancia en el registro del servidor y
        # la respuesta se lo dice al gestor (en `correcciones`, caja «Revise»).
        if _radicacion_del_formulario:
            if not existente.fecha_radicacion_factura:
                existente.fecha_radicacion_factura = _radicacion_del_formulario
            elif _solo_la_fecha(existente.fecha_radicacion_factura) != _solo_la_fecha(
                _radicacion_del_formulario
            ):
                logger.warning(
                    f"[{req_id}] [FECHA-RADICACION] glosa {existente.id}: el formulario "
                    f"dice {_solo_la_fecha(_radicacion_del_formulario)} y la guardada es "
                    f"{_solo_la_fecha(existente.fecha_radicacion_factura)}; se conserva "
                    f"la guardada"
                )
                _aviso_de_fechas = aviso_de_choque_de_radicacion(
                    existente.fecha_radicacion_factura, _radicacion_del_formulario
                )
        db.commit()
        db.refresh(existente)
        glosa = existente
        logger.info(
            f"[{req_id}] [ANTI-DUP] Glosa existente actualizada "
            f"ID={glosa.id} factura={numero_factura} "
            f"codigo={resultado.codigo_glosa} cups={cup_ext} (no se duplicó)"
        )
    else:
        glosa = glosa_repo.crear(
            eps=eps,
            paciente=resultado.paciente,
            codigo_glosa=resultado.codigo_glosa,
            valor_objetado=val_obj,
            valor_aceptado=val_ac,
            etapa=etapa,
            estado=estado,
            dictamen=dictamen_final,
            dias_restantes=resultado.dias_restantes,
            modelo_ia=(resultado.modelo_ia or "")[:100],
            score=resultado.score,
            confianza_score=_conf_score,
            confianza_nivel=_conf_nivel,
            numero_radicado=numero_radicado,
            factura=numero_factura,
            texto_glosa_original=tabla_excel,
            codigo_respuesta=cod_resp,
            cups_servicio=cup_ext or None,
            servicio_descripcion=servicio_ext or None,
            concepto_glosa=_concepto_glosa(resultado.codigo_glosa),
            fecha_recepcion=data.fecha_recepcion,
            fecha_radicacion_factura=_radicacion_del_formulario,
            # PN-82: nace diciendo qué concepto contesta, y oculta.
            responde_concepto_id=concepto_del_libro.id if concepto_del_libro is not None else None,
        )
        if fecha_del_libro is not None:
            fecha_del_libro["puesta"] = True
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PERSISTIR_2}


#: Lo que `_persistir_la_entidad_el_estado_y_la_plata` le devuelve a `_persistir_y_responder`.
_SALIDAS_DE_PERSISTIR_1 = (
    "cod_resp",
    "cup_ext",
    "dictamen_final",
    "eps",
    "estado",
    "glosa_repo",
    "servicio_ext",
    "tipo_final",
    "val_ac",
    "val_obj",
)


def _persistir_la_entidad_el_estado_y_la_plata(
    *,
    contexto_pdf,
    data,
    db,
    eps,
    numero_factura,
    req_id,
    resultado,
    tabla_excel,
    valor_aceptado,
) -> dict:
    """Guardar y responder, 1 de 3: la entidad del papel, el cinturón del texto con error, el
    estado y la plata del escrito.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_persistir_y_responder`, con sus comentarios
    y en el mismo orden.

    Devuelve, con los mismos nombres, lo que `_persistir_y_responder` lee después.
    """
    # 06-10-2026 (GL-4965) — LA ENTIDAD DEL PAPEL. Cuando el texto de la glosa
    # nombra otra entidad que la del desplegable, el motor la corrige en
    # `data.eps` y el escrito sale a nombre de esa. La tarifa de aquí abajo, la
    # aceptación y el registro de la base usaban la del desplegable: el papel
    # decía MUTUAL SER y la base guardaba DISPENSARIO MEDICO.
    eps = str(getattr(data, "eps", "") or eps)
    # Cinturón (incidente 04-08-2026): un texto con firma de error del
    # proveedor de IA jamás se persiste como dictamen, venga de donde venga
    # (caché envenenado, camino viejo, lo que sea).
    # ── ÚLTIMA MILLA: la causal de la glosa no sale como código del servicio ──
    # 01-09-2026, pedido del auditor tras cinco corridas: «el LLM es terco con
    # el código; bórralo a la fuerza por backend».
    #
    # Ya hay dos redes que lo hacen dentro del motor —una sobre el campo
    # <servicio> del modelo y otra sobre el cuerpo del dictamen— y ambas
    # funcionan. Esta es la tercera y va acá a propósito: en el ÚLTIMO punto
    # por el que pasa el texto antes de persistirse y de viajar al navegador.
    # Así deja de depender de en qué orden corran las redes de adentro, de si
    # mañana se agrega un camino nuevo, o de si el dictamen llega armado desde
    # otra parte. Es idempotente: si las redes de adentro ya limpiaron, no
    # encuentra nada que hacer.
    try:
        from app.services.glosa_service import _quitar_causal_propia_del_cuerpo

        _cod_glosa = str(getattr(resultado, "codigo_glosa", "") or "")
        _limpio = _quitar_causal_propia_del_cuerpo(
            getattr(resultado, "dictamen", "") or "", _cod_glosa
        )
        if _limpio != (getattr(resultado, "dictamen", "") or ""):
            resultado.dictamen = _limpio
            logger.info(
                f"[{req_id}] [ULTIMA-MILLA] se retiró la causal {_cod_glosa} "
                "del dictamen: es el código de la objeción, no el del servicio"
            )
    except Exception as _e_um:  # una limpieza cosmética jamás tumba un dictamen
        logger.debug(f"[ULTIMA-MILLA] no aplicada: {_e_um}")

    _dictamen_txt = getattr(resultado, "dictamen", "") or ""
    if "ARGUMENTACIÓN JURÍDICA" in _dictamen_txt:
        _cuerpo = _dictamen_txt.split("ARGUMENTACIÓN JURÍDICA", 1)[1]
        import re as _re

        _visible = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", _cuerpo)).strip()
        if len(_visible) < 60:
            raise HTTPException(
                503,
                "El dictamen salió sin argumentación jurídica; NO se guardó. "
                "Vuelva a intentar el análisis y, si persiste, avise a administración.",
            )

    if texto_con_error_de_proveedor(getattr(resultado, "dictamen", "") or "") or (
        texto_con_error_de_proveedor(getattr(resultado, "resumen", "") or "")
    ):
        raise HTTPException(
            503,
            "El resultado traía un error del proveedor de IA en el cuerpo; NO se "
            "guardó. Vuelva a intentar el análisis y, si persiste, avise a administración.",
        )

    glosa_repo = GlosaRepository(db)
    # parse_valor_cop entiende formato colombiano ("7.700,00" → 7700.0).
    # El patrón anterior float(re.sub(r"[^\d]","",x)) inflaba 100× los
    # valores con decimales (auditoría jun-2026, P0 #1).
    # La factura que digitó el auditor viaja de vuelta con el dictamen.
    #
    # 19-08-2026. El esquema traía `factura: Optional[str] = "N/A"` y NADIE lo
    # llenaba nunca. En pantalla, el recuadro del Auditor Forense salía como
    # «Auditor Forense IA · N/A» y su botón quedaba inservible: preguntaba por
    # una factura llamada «N/A». El dato estaba ahí desde el principio — el
    # auditor lo había escrito en el formulario.
    if numero_factura and (not resultado.factura or resultado.factura == "N/A"):
        resultado.factura = numero_factura

    _plata = _plata_del_escrito(
        resultado,
        data,
        eps=eps,
        valor_aceptado=valor_aceptado,
        tabla_excel=tabla_excel,
        contexto_pdf=contexto_pdf,
        req_id=req_id,
        db=db,
    )
    val_obj = _plata["val_obj"]
    val_obj_codigo = _plata["val_obj_codigo"]
    val_ac = _plata["val_ac"]
    estado = _plata["estado"]
    cod_resp_acept = _plata["cod_resp_acept"]
    dictamen_final = _plata["dictamen_final"]
    tipo_final = _plata["tipo_final"]
    cup_ext, servicio_ext = _extraer_cups_servicio(
        tabla_excel or "", contexto_pdf, montos_excluir=[val_obj, val_obj_codigo, val_ac]
    )
    cod_resp_m = re.search(r"\bRE\d{4}\b", tipo_final or "")
    cod_resp = cod_resp_m.group(0) if cod_resp_m else (cod_resp_acept or "")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PERSISTIR_1}


async def _persistir_y_responder(
    db: Session,
    resultado,
    eps: str,
    etapa: str,
    valor_aceptado: str,
    tabla_excel: str,
    contexto_pdf: str,
    numero_factura: Optional[str],
    numero_radicado: Optional[str],
    data,
    current_user,
    req_id: str,
    concepto_id: Optional[str] = None,
    fecha_del_libro: Optional[dict] = None,
):
    """Cierra el flujo: aplica banner de tarifa, decide estado, construye
    dictamen final, persiste GlosaRecord, guarda snapshot de versión.

    ``concepto_id`` nombra el renglón concreto de la factura que se está
    respondiendo. Cuando viene, el anti-duplicado NO se aplica: quien nombra
    un renglón está pidiendo la respuesta de ESE renglón, no reabriendo una
    glosa ya contestada.
    """
    # Fase 2b: movido tal cual a `_persistir_la_entidad_el_estado_y_la_plata`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _persistir_1 = _persistir_la_entidad_el_estado_y_la_plata(
        contexto_pdf=contexto_pdf,
        data=data,
        db=db,
        eps=eps,
        numero_factura=numero_factura,
        req_id=req_id,
        resultado=resultado,
        tabla_excel=tabla_excel,
        valor_aceptado=valor_aceptado,
    )
    cod_resp = _persistir_1["cod_resp"]
    cup_ext = _persistir_1["cup_ext"]
    dictamen_final = _persistir_1["dictamen_final"]
    eps = _persistir_1["eps"]
    estado = _persistir_1["estado"]
    glosa_repo = _persistir_1["glosa_repo"]
    servicio_ext = _persistir_1["servicio_ext"]
    tipo_final = _persistir_1["tipo_final"]
    val_ac = _persistir_1["val_ac"]
    val_obj = _persistir_1["val_obj"]

    # Fase 2b: movido tal cual a `_persistir_la_fila_de_la_glosa`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _persistir_2 = _persistir_la_fila_de_la_glosa(
        cod_resp=cod_resp,
        concepto_id=concepto_id,
        cup_ext=cup_ext,
        current_user=current_user,
        data=data,
        db=db,
        dictamen_final=dictamen_final,
        eps=eps,
        estado=estado,
        etapa=etapa,
        fecha_del_libro=fecha_del_libro,
        glosa_repo=glosa_repo,
        numero_factura=numero_factura,
        numero_radicado=numero_radicado,
        req_id=req_id,
        resultado=resultado,
        servicio_ext=servicio_ext,
        tabla_excel=tabla_excel,
        val_ac=val_ac,
        val_obj=val_obj,
    )
    _aviso_de_fechas = _persistir_2["_aviso_de_fechas"]
    _estado_previo = _persistir_2["_estado_previo"]
    _nota_credito_de = _persistir_2["_nota_credito_de"]
    _rdc = _persistir_2["_rdc"]
    _veredicto_de_la_eps = _persistir_2["_veredicto_de_la_eps"]
    concepto_del_libro = _persistir_2["concepto_del_libro"]
    ya_lo_contestaban = _persistir_2["ya_lo_contestaban"]
    if _persistir_2["glosa"] is not _NO_EXISTE:
        glosa = _persistir_2["glosa"]

    # Fase 2b: movido tal cual a `_persistir_el_veredicto_y_el_expediente`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _persistir_3 = _persistir_el_veredicto_y_el_expediente(
        _estado_previo=_estado_previo,
        _nota_credito_de=_nota_credito_de,
        _rdc=_rdc,
        _veredicto_de_la_eps=_veredicto_de_la_eps,
        concepto_del_libro=concepto_del_libro,
        current_user=current_user,
        data=data,
        db=db,
        dictamen_final=dictamen_final,
        eps=eps,
        estado=estado,
        glosa_repo=glosa_repo,
        req_id=req_id,
        resultado=resultado,
        ya_lo_contestaban=ya_lo_contestaban,
        glosa=locals().get("glosa", _NO_EXISTE),
    )
    _glosa_del_libro = _persistir_3["_glosa_del_libro"]
    # R56 P1: ahora que la glosa existe en BD, los siguientes calls IA
    # de este request quedan trazados a su id (caso de glosas que disparen
    # un análisis adicional, ej. evaluación de riesgo).
    from app.core.logging_utils import glosa_id_var

    glosa_id_var.set(glosa.id)

    resultado.tipo = tipo_final
    resultado.dictamen = dictamen_final
    resultado.glosa_id = glosa.id
    if _glosa_del_libro:
        from app.models.schemas import GlosaDelLibro

        resultado.glosa_del_libro = GlosaDelLibro(**_glosa_del_libro)
    if _aviso_de_fechas:
        resultado.correcciones = list(resultado.correcciones or []) + [_aviso_de_fechas]
    # La otra fila sin factura del mismo texto, si quedó aparte (segunda vuelta
    # de la sexta revisión, 20-10): la pantalla la nombra. No toca nada.
    try:
        resultado.glosa_sin_factura_del_mismo_texto = glosa_sin_factura_del_mismo_texto(
            db, glosa, etapa, cup_ext
        )
    except Exception as _e_gemela:
        logger.debug(f"[{req_id}] [ANTI-DUP] fila sin factura del mismo texto: {_e_gemela}")
    try:
        from app.api.routers.versiones import guardar_version

        guardar_version(
            db=db,
            glosa_id=glosa.id,
            dictamen_html=dictamen_final,
            accion="CREAR",
            autor_email=current_user.email,
        )
    except Exception as e:
        logger.warning(f"No se pudo guardar version: {e}")
    return resultado


def get_glosa_service() -> GlosaService:
    """Factory del GlosaService (inyectado vía Depends en el endpoint)."""
    return GlosaService(
        groq_api_key=cfg.groq_api_key,
        anthropic_api_key=cfg.anthropic_api_key,
        primary_ai=cfg.primary_ai,
        anthropic_model=cfg.anthropic_model,
        groq_model=cfg.groq_model,
        groq_model_fallback_1=cfg.groq_model_fallback_1,
        groq_model_fallback_2=cfg.groq_model_fallback_2,
        groq_model_fallback_3=getattr(cfg, "groq_model_fallback_3", ""),
        gemini_api_key=cfg.gemini_api_key,
        gemini_model=cfg.gemini_model,
    )


def _por_que_no_alcanza_los_soportes() -> Optional[str]:
    """None si el motor alcanza la carpeta de soportes. Si no, lo que contestó
    el sistema, en una frase («» si sencillamente no la encuentra). Es un solo
    viaje al servidor."""
    from app.core import carpetas_del_servidor
    from app.services.soportes_autodiscovery_service import get_indexer

    try:
        raiz = get_indexer().raiz
    except Exception:  # noqa: BLE001 — sin índice no se frena por lo que no se pudo preguntar
        return None
    mirada = carpetas_del_servidor.mirar(raiz)
    return None if mirada.existe else mirada.motivo


def _la_factura_no_tiene_soportes(factura: Optional[str]) -> bool:
    """True solo si el archivo de soportes dice que esa factura NO tiene ninguno.

    «Todavía se está armando el índice», «no se pudo mirar» o «contestó algo
    raro» no son «no tiene»: con esos no se frena (`soportes_contrato`). Sin el
    número de la factura tampoco: el motor puede sacarlo del texto de la glosa.
    """
    from app.services.soportes_contrato import EstadoSoportes, leer_soportes

    if not str(factura or "").strip():
        return False
    try:
        return leer_soportes(str(factura)).estado == EstadoSoportes.SIN_SOPORTES
    except Exception:  # noqa: BLE001 — sin poder mirar no se frena
        return False


def _fijar_preferencia_ia(
    modo_ia: Optional[str],
    modelo_groq: Optional[str],
    current_user,
    req_id: str,
    con_adjuntos: bool = False,
    factura: Optional[str] = None,
) -> None:
    """MP-06 (19-10-2026, «P-77 - si»): lo escogido para este análisis.

    El modelo solo lo escoge el administrador (regla del 06-10) y solo si está
    en la cadena vigente; si no, se ignora y queda anotado. «IA de pago»
    (17-11-2026) también es solo del administrador, y sin la clave no se lanza.

    `con_adjuntos`: el gestor adjuntó a mano los PDF del caso. Sin ellos, y sin
    alcanzar el servidor de soportes, la IA de pago tampoco se lanza (PN-44).
    Tampoco si el servidor contesta pero la factura no tiene ningún soporte en
    él (PN-57): no hay soporte que leer.
    """
    from app.services import modelos_groq, preferencia_ia
    from app.services.estado_ia_modelos import es_admin

    cadena = modelos_groq.resolver(
        (
            getattr(cfg, "groq_model", ""),
            getattr(cfg, "groq_model_fallback_1", ""),
            getattr(cfg, "groq_model_fallback_2", ""),
            getattr(cfg, "groq_model_fallback_3", ""),
        )
    ).cadena
    admin = es_admin(getattr(current_user, "rol", ""))
    pidio_pago = (modo_ia or "").strip().lower() == preferencia_ia.PAGO
    # 17-11-2026: «IA de pago» sin la clave no se lanza callada con la IA de
    # siempre. Quien la pidió sabría que pagó por algo que no recibió.
    if pidio_pago and admin and not getattr(cfg, "anthropic_api_key", ""):
        raise HTTPException(
            409,
            "El motor no tiene configurada la IA de pago (falta la clave de Anthropic). "
            "El análisis no se lanzó: escoja «Automático» o configure la clave.",
        )
    # 09-12-2026 (P-295, G-73): «tope de gasto de Anthropic en US$ 50 al mes». Con el tope
    # alcanzado, Claude no contesta, y la IA de pago no se lanza callada con la gratis.
    if pidio_pago and admin:
        from app.services import gasto_de_claude

        tope = gasto_de_claude.tope_alcanzado()
        if tope:
            raise HTTPException(
                409,
                f"{gasto_de_claude.mensaje_del_tope(tope)} El análisis con la IA de pago no se "
                "lanzó y no se gastó nada. Con «Automático» sale como siempre, con la IA gratis.",
            )
    # 18-11-2026 (PN-44, respuesta de Yesid a P-225): «solo se debe aplicar el
    # concepto de pago cuando sea un caso super complicado o dicifil de analizar
    # y se necesita que vea el soporte y saque un buen concepto». Si el motor no
    # alcanza el servidor de soportes y nadie adjuntó los PDF, la IA de pago no
    # tiene soporte que ver: no se lanza y no se gasta. Ese día el servidor no
    # contestaba y los análisis seguían saliendo sin leerlos.
    if pidio_pago and admin and not con_adjuntos:
        dicho = _por_que_no_alcanza_los_soportes()
        if dicho is not None:
            from app.core.errores_para_el_auditor import CODIGO_SIN_SERVIDOR

            raise HTTPException(
                CODIGO_SIN_SERVIDOR,
                "El análisis con la IA de pago no se lanzó y no se gastó nada. El motor no "
                "alcanza el servidor de soportes en este momento, y la IA de pago es para que "
                f"lea los soportes del caso.{' ' + dicho if dicho else ''} Adjunte los PDF del "
                "caso o espere a que el servidor conteste. Con «Automático» el análisis sale "
                "como siempre.",
            )
        # 19-11-2026 (PN-57, respuesta de Yesid a P-226): «Mismo aviso que cuando
        # el servidor no contesta: sin soportes que leer no se gasta la IA cara».
        if _la_factura_no_tiene_soportes(factura):
            from app.core.errores_para_el_auditor import CODIGO_SIN_SERVIDOR

            raise HTTPException(
                CODIGO_SIN_SERVIDOR,
                "El análisis con la IA de pago no se lanzó y no se gastó nada. El servidor de "
                f"soportes contesta, pero la factura {factura} no tiene ningún soporte guardado "
                "en él, y no se adjuntó ningún PDF: la IA de pago es para que lea los soportes "
                "del caso, y no tendría ninguno que leer. Adjunte los PDF del caso. Con "
                "«Automático» el análisis sale como siempre.",
            )
    modo, modelo = preferencia_ia.fijar(modo_ia, modelo_groq, es_admin=admin, cadena=cadena)
    if pidio_pago and not admin:
        logger.info(
            f"[{req_id}] [IA-ESCOGIDA] «IA de pago» pedida sin ser administrador: sin efecto"
        )
    if (modelo_groq or "").strip() and not modelo:
        logger.info(
            f"[{req_id}] [IA-ESCOGIDA] modelo pedido sin efecto ({'admin' if admin else 'sin permiso'}"
            f"; fuera de la cadena o sin rol): {(modelo_groq or '')[:60]}"
        )
    if modo != preferencia_ia.AUTOMATICO or modelo:
        logger.info(f"[{req_id}] [IA-ESCOGIDA] modo={modo} modelo={modelo or 'cadena'}")


@router.post(
    "/analizar/async",
    status_code=202,
    summary="Analizar Glosa (sin bloquear)",
    description=(
        "Arranca el análisis y responde de inmediato con el trace_id. El dictamen "
        "se recoge con GET /analizar/resultado/{trace_id} y el progreso se sigue "
        "por /eventos/analizar/{trace_id}. Ninguna petición dura más que el túnel."
    ),
)
@limiter.limit("60/minute")
async def analizar_async(
    request: Request,
    eps: str = Form(...),
    etapa: str = Form(...),
    fecha_radicacion: Optional[str] = Form(None),
    fecha_recepcion: Optional[str] = Form(None),
    valor_aceptado: str = Form("0"),
    tabla_excel: str = Form(...),
    numero_factura: Optional[str] = Form(None),
    numero_radicado: Optional[str] = Form(None),
    tono: Optional[str] = Form("conciliador"),
    modo_respuesta: Optional[str] = Form("defender"),
    valor_aceptado_parcial: Optional[float] = Form(0.0),
    usar_pdf_nativo_soportes: Optional[bool] = Form(False),
    trace_id: Optional[str] = Form(None),
    # MP-06 (19-10-2026): «Automático» o «Pensar a fondo»; el modelo, solo
    # del administrador.
    modo_ia: Optional[str] = Form(None),
    modelo_groq: Optional[str] = Form(None),
    # 17-09-2026 — cuál renglón de la factura es este. Sin el dato, el
    # anti-duplicado junta en una sola fila los renglones que comparten
    # factura, código de glosa y CUPS, y en una factura eso pasa de verdad.
    concepto_id: Optional[str] = Form(None),
    archivos: Optional[list[UploadFile]] = File(None),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """02-09-2026 — PRUEBA 2 (CL4506): el túnel corta a los 100 s y una glosa
    pesada tarda más. El motor terminaba y guardaba, pero la respuesta nunca
    llegaba: «Error de conexión». Para el auditor eso es una caída.

    Acá el POST devuelve el trace_id enseguida y el análisis corre aparte, con
    su propia sesión de base de datos —la de la petición se cierra al
    responder—. Los PDF se leen AHORA, porque UploadFile también se cierra al
    responder. La pantalla recoge el resultado con peticiones cortas.
    """
    import uuid

    from app.services import resultados_analisis as _res

    _tid = (trace_id or "").strip() or uuid.uuid4().hex
    # 05-10-2026 (factura HUS0000549506) — EL MISMO ANÁLISIS NO CORRE DOS
    # VECES. Cuando el servidor no contesta (caído o reiniciándose), la
    # pantalla reintenta el envío con el mismo número de análisis. Si el
    # primero sí llegó, se responde con el que ya está, sin arrancar otro.
    # Se registra ANTES de leer los archivos, de una vez y bajo candado: la
    # lectura de un PDF grande cede el turno, y en ese rato un segundo envío
    # con el mismo número pasaba la consulta y arrancaba otro análisis
    # (revisión del 05-10, reproducido con un PDF de 3 MB).
    if not _res.abrir_si_no_existe(_tid):
        _ya = _res.consultar(_tid) or {}
        return {"trace_id": _tid, "estado": _ya.get("estado") or "en_curso"}
    _archivos: list[tuple[str, bytes, str]] = []
    try:
        for a in archivos or []:
            if a is None or not a.filename:
                continue
            _archivos.append((a.filename, await a.read(), a.content_type or "application/pdf"))
    except Exception as e:  # noqa: BLE001 — sin los archivos no hay análisis
        _res.cerrar_error(_tid, f"No se pudieron leer los soportes adjuntos: {str(e)[:150]}", 400)
        raise
    _overrides = dict(getattr(request.app, "dependency_overrides", {}) or {})
    # Se fija ANTES de crear la tarea: `create_task` copia el contexto.
    try:
        _fijar_preferencia_ia(
            modo_ia, modelo_groq, current_user, _tid, bool(_archivos), numero_factura
        )
    except HTTPException as e:
        # El análisis no arrancó: su número no queda «en curso» media hora.
        _res.cerrar_error(_tid, str(e.detail), e.status_code)
        raise
    lanzar_en_fondo(
        _correr_analisis_en_fondo(
            trace_id=_tid,
            overrides=_overrides,
            eps=eps,
            etapa=etapa,
            fecha_radicacion=fecha_radicacion,
            fecha_recepcion=fecha_recepcion,
            valor_aceptado=valor_aceptado,
            tabla_excel=tabla_excel,
            numero_factura=numero_factura,
            numero_radicado=numero_radicado,
            tono=tono,
            modo_respuesta=modo_respuesta,
            valor_aceptado_parcial=valor_aceptado_parcial,
            usar_pdf_nativo_soportes=usar_pdf_nativo_soportes,
            archivos=_archivos,
            current_user=current_user,
            concepto_id=concepto_id,
        )
    )
    return {"trace_id": _tid, "estado": "en_curso"}


async def _correr_analisis_en_fondo(
    *,
    trace_id: str,
    eps: str,
    etapa: str,
    fecha_radicacion: Optional[str],
    fecha_recepcion: Optional[str],
    valor_aceptado: str,
    tabla_excel: str,
    numero_factura: Optional[str],
    numero_radicado: Optional[str],
    tono: Optional[str],
    modo_respuesta: Optional[str],
    valor_aceptado_parcial: Optional[float],
    usar_pdf_nativo_soportes: Optional[bool],
    archivos: list[tuple[str, bytes, str]],
    current_user: UsuarioRecord,
    overrides: Optional[dict] = None,
    concepto_id: Optional[str] = None,
) -> None:
    """Corre la MISMA lógica del camino bloqueante y deja el resultado en
    `resultados_analisis`. Nada de aquí puede escapar como excepción: un
    análisis caído se registra como error con su causa, y ya.

    La sesión de base de datos y el servicio se resuelven como lo haría
    FastAPI —respetando `dependency_overrides`—: en producción son las
    fábricas reales; en pruebas, las sustituidas por el test."""
    from io import BytesIO

    from fastapi.encoders import jsonable_encoder
    from starlette.datastructures import Headers

    from app.services import resultados_analisis as _res

    _ov = overrides or {}
    _fab_db = _ov.get(get_db, get_db)
    _fab_svc = _ov.get(get_glosa_service, get_glosa_service)

    _gen_db = _fab_db()
    if hasattr(_gen_db, "__next__"):
        db = next(_gen_db)
        _cerrar_db = lambda: next(_gen_db, None)  # noqa: E731 — agota el generador (cierra)
    else:
        db = _gen_db
        _cerrar_db = getattr(db, "close", lambda: None)
    service = _fab_svc()

    ups: list[UploadFile] = [
        UploadFile(
            file=BytesIO(data),
            filename=nombre,
            headers=Headers({"content-type": ct}),
        )
        for nombre, data, ct in archivos
    ]
    try:
        respuesta = await _analizar_impl(
            eps=eps,
            etapa=etapa,
            fecha_radicacion=fecha_radicacion,
            fecha_recepcion=fecha_recepcion,
            valor_aceptado=valor_aceptado,
            tabla_excel=tabla_excel,
            numero_factura=numero_factura,
            numero_radicado=numero_radicado,
            tono=tono,
            modo_respuesta=modo_respuesta,
            valor_aceptado_parcial=valor_aceptado_parcial,
            usar_pdf_nativo_soportes=usar_pdf_nativo_soportes,
            trace_id=trace_id,
            archivos=ups or None,
            db=db,
            service=service,
            current_user=current_user,
            concepto_id=concepto_id,
        )
        _res.cerrar_ok(trace_id, jsonable_encoder(respuesta), getattr(respuesta, "id", None))
    except HTTPException as e:
        _res.cerrar_error(trace_id, str(e.detail), e.status_code)
    except Exception as e:  # noqa: BLE001 — se registra, nunca se pierde en silencio
        logger.error(f"[{trace_id}] análisis en fondo cayó: {e}", exc_info=True)
        _res.cerrar_error(trace_id, ERROR_INTERNO_DEL_ANALISIS, 500)
    finally:
        try:
            _cerrar_db()
        except Exception:  # noqa: BLE001
            pass  # adorno: cerrar la sesión de la base al final; el resultado ya se guardó o ya se dijo el error


@router.get(
    "/analizar/resultado/{trace_id}",
    summary="Resultado de un análisis lanzado con /analizar/async",
)
async def resultado_analisis(
    trace_id: str,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Petición corta, a prueba de túnel. Estados: en_curso · listo · error."""
    import asyncio

    from app.services import resultados_analisis as _res

    # Ceder el turno al bucle: si el análisis acaba de terminar, que alcance
    # a registrarse antes de responder «en curso».
    await asyncio.sleep(0)
    e = _res.consultar(trace_id)
    if e is None:
        raise HTTPException(status_code=404, detail="No hay un análisis con ese identificador.")
    if e["estado"] == "listo":
        return {"estado": "listo", "glosa_id": e.get("glosa_id"), "resultado": e.get("resultado")}
    if e["estado"] == "error":
        return {"estado": "error", "status": e.get("status") or 500, "detail": e.get("detail")}
    # La nota: lo que el motor está haciendo en este momento, si lo anotó
    # (18-11-2026: «Re-analizar» dice que está esperando la lista de soportes).
    return {"estado": "en_curso", "nota": e.get("nota") or ""}


# ══════════════════════════════════════════════════════════════════════════
#  PROCESAMIENTO MASIVO (V2, Pilar 1) — CSV con muchas glosas + ZIP de PDFs
#  ---------------------------------------------------------------------------
#  El auditor sube un CSV (hasta 500 glosas) y un ZIP con sus soportes. Cada
#  glosa se procesa por EXACTAMENTE la misma lógica del análisis single
#  (`_analizar_impl`) —así no hay retroceso en lo estabilizado—, unas cuantas
#  a la vez con `concurrent.futures`, en el fondo, sin bloquear el servidor.
#  Al terminar queda un Excel consolidado con todos los dictámenes.
# ══════════════════════════════════════════════════════════════════════════
_MASIVO_MAX_FILAS = 500
_MASIVO_MAX_CONCURRENCIA = 8


def _norm_cabecera(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


# Sinónimos aceptados por columna del CSV (encabezado tolerante a tildes/espacios).
_MASIVO_COLS = {
    "eps": ["eps", "entidad", "pagador"],
    "etapa": ["etapa"],
    "numero_factura": ["numero factura", "numero_factura", "factura", "no factura", "nro factura"],
    "valor_aceptado": ["valor aceptado", "valor_aceptado"],
    "tabla_excel": ["texto", "tabla excel", "tabla_excel", "glosa", "observacion", "detalle"],
    "pdfs": ["pdfs", "pdf", "soportes", "archivos", "anexos"],
    "modo_respuesta": ["modo", "modo respuesta", "modo_respuesta"],
    "fecha_radicacion": ["fecha radicacion", "fecha_radicacion"],
    "fecha_recepcion": ["fecha recepcion", "fecha_recepcion"],
}


def _parsear_csv_glosas(csv_bytes: bytes) -> list[dict]:
    """CSV → lista de dicts normalizados. Detecta el separador (coma o punto y
    coma) y mapea los encabezados con tolerancia a tildes/mayúsculas."""
    import csv as _csv
    import io as _io

    texto = csv_bytes.decode("utf-8-sig", errors="replace")
    muestra = texto[:4096]
    try:
        dialecto = _csv.Sniffer().sniff(muestra, delimiters=",;\t")
    except Exception:
        dialecto = _csv.excel
        dialecto.delimiter = ";" if muestra.count(";") > muestra.count(",") else ","
    lector = _csv.DictReader(_io.StringIO(texto), dialect=dialecto)
    # Mapa: encabezado real → campo canónico.
    canon: dict[str, str] = {}
    for real in lector.fieldnames or []:
        n = _norm_cabecera(real)
        for campo, sinonimos in _MASIVO_COLS.items():
            if n in sinonimos:
                canon[real] = campo
                break
    filas = []
    for cruda in lector:
        fila: dict[str, str] = {}
        for real, val in cruda.items():
            campo = canon.get(real)
            if campo:
                fila[campo] = (val or "").strip()
        if any(fila.values()):
            filas.append(fila)
    return filas


def _extraer_zip(zip_bytes: Optional[bytes]) -> dict[str, bytes]:
    """ZIP → {nombre_de_archivo_en_minúsculas: bytes}. Nombre por su basename."""
    import io as _io
    import zipfile as _zip

    mapa: dict[str, bytes] = {}
    if not zip_bytes:
        return mapa
    try:
        with _zip.ZipFile(_io.BytesIO(zip_bytes)) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                base = os.path.basename(info.filename)
                if base:
                    mapa[base.lower()] = z.read(info)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[MASIVO] ZIP ilegible: {e}")
    return mapa


def _pdfs_de_fila(fila: dict, zip_map: dict[str, bytes]) -> list[tuple[str, bytes, str]]:
    """Los PDF de una glosa: los que nombra su columna `pdfs` (separados por ;
    o ,), o —si no la trae— los del ZIP cuyo nombre contiene la factura."""
    archivos: list[tuple[str, bytes, str]] = []
    nombres = [n.strip() for n in re.split(r"[;,]", fila.get("pdfs", "") or "") if n.strip()]
    if nombres:
        for n in nombres:
            data = zip_map.get(os.path.basename(n).lower())
            if data:
                archivos.append((os.path.basename(n), data, "application/pdf"))
    elif fila.get("numero_factura"):
        fac = fila["numero_factura"].strip().lower()
        for nombre, data in zip_map.items():
            if fac and fac in nombre:
                archivos.append((nombre, data, "application/pdf"))
    return archivos


def _texto_plano(html: str) -> str:
    s = re.sub(r"<br\s*/?>", "\n", html or "", flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"[ \t]{2,}", " ", s).strip()[:32000]  # tope de celda de Excel


def _construir_xlsx_masivo(filas: list[dict]) -> bytes:
    import io as _io

    from openpyxl import Workbook

    cols = [
        "NUMERO FACTURA",
        "CODIGO GLOSA",
        "VALOR OBJETADO",
        "TIPO RESPUESTA",
        "ETAPA PROCESAL",
        "ACCION IA",
        "ESTADO",
        "DICTAMEN",
        "ERROR",
    ]
    wb = Workbook()
    ws = wb.active
    ws.title = "DICTAMENES"
    ws.append(cols)
    for f in filas:
        ws.append(
            [
                f.get("numero_factura", ""),
                f.get("codigo_glosa", ""),
                f.get("valor_objetado", ""),
                f.get("tipo", ""),
                f.get("etapa_procesal", ""),
                f.get("accion_ia", ""),
                f.get("estado", ""),
                f.get("dictamen", ""),
                f.get("error", ""),
            ]
        )
    buf = _io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _procesar_una_masiva(
    *,
    job_id: str,
    indice: int,
    fila: dict,
    zip_map: dict[str, bytes],
    defaults: dict,
    overrides: dict,
    current_user: UsuarioRecord,
) -> None:
    """Procesa UNA glosa del lote en su propio hilo, con su propia sesión de
    base de datos y su propio servicio, corriendo la misma `_analizar_impl` del
    camino single. Nunca lanza: un fallo se registra como fila con error."""
    import asyncio
    from io import BytesIO

    from starlette.datastructures import Headers

    from app.services import resultados_masivo as _rm

    factura = fila.get("numero_factura", "") or ""
    base = {"numero_factura": factura}
    texto = fila.get("tabla_excel", "") or ""
    if not texto:
        _rm.registrar_fila(
            job_id, {**base, "estado": "error", "error": "fila sin texto de glosa"}, es_error=True
        )
        return
    _fab_db = overrides.get(get_db, get_db)
    _fab_svc = overrides.get(get_glosa_service, get_glosa_service)
    _gen_db = _fab_db()
    if hasattr(_gen_db, "__next__"):
        db = next(_gen_db)
        _cerrar_db = lambda: next(_gen_db, None)  # noqa: E731
    else:
        db = _gen_db
        _cerrar_db = getattr(db, "close", lambda: None)
    service = _fab_svc()

    pdfs = _pdfs_de_fila(fila, zip_map)
    ups = [
        UploadFile(file=BytesIO(d), filename=n, headers=Headers({"content-type": ct}))
        for n, d, ct in pdfs
    ]
    try:
        res = asyncio.run(
            _analizar_impl(
                eps=fila.get("eps") or defaults.get("eps") or "",
                etapa=fila.get("etapa") or defaults.get("etapa") or "RESPUESTA A GLOSA",
                fecha_radicacion=fila.get("fecha_radicacion") or None,
                fecha_recepcion=fila.get("fecha_recepcion") or None,
                valor_aceptado=fila.get("valor_aceptado") or "0",
                tabla_excel=texto,
                numero_factura=factura or None,
                numero_radicado=None,
                tono=defaults.get("tono") or "conciliador",
                modo_respuesta=fila.get("modo_respuesta")
                or defaults.get("modo_respuesta")
                or "defender",
                valor_aceptado_parcial=0.0,
                usar_pdf_nativo_soportes=False,
                trace_id=f"{job_id}:{indice}",
                archivos=ups or None,
                db=db,
                service=service,
                current_user=current_user,
            )
        )
        _rm.registrar_fila(
            job_id,
            {
                "numero_factura": factura or getattr(res, "factura", "") or "",
                "codigo_glosa": getattr(res, "codigo_glosa", "") or "",
                "valor_objetado": getattr(res, "valor_objetado", "") or "",
                "tipo": getattr(res, "tipo", "") or "",
                "etapa_procesal": getattr(res, "etapa_procesal", "") or "",
                "accion_ia": getattr(res, "accion_ia", "") or "",
                "dictamen": _texto_plano(getattr(res, "dictamen", "") or ""),
                "estado": "ok",
                "error": "",
            },
        )
    except Exception as e:  # noqa: BLE001 — se registra, el lote sigue
        logger.error(f"[MASIVO {job_id}] glosa {indice} ({factura}) cayó: {e}", exc_info=True)
        _rm.registrar_fila(
            job_id, {**base, "estado": "error", "error": str(e)[:300]}, es_error=True
        )
    finally:
        try:
            _cerrar_db()
        except Exception:  # noqa: BLE001
            pass  # adorno: cerrar la sesión de la base al final; la fila ya quedó anotada


def _orquestar_masivo(
    *,
    job_id: str,
    filas: list[dict],
    zip_map: dict[str, bytes],
    defaults: dict,
    overrides: dict,
    current_user: UsuarioRecord,
    concurrencia: int,
) -> None:
    """Reparte el lote entre varios hilos (concurrent.futures) y, al terminar,
    arma el Excel consolidado. Corre en un hilo aparte para no bloquear."""
    import concurrent.futures as _cf

    from app.services import resultados_masivo as _rm

    try:
        with _cf.ThreadPoolExecutor(max_workers=concurrencia) as ex:
            futuros = [
                ex.submit(
                    _procesar_una_masiva,
                    job_id=job_id,
                    indice=i,
                    fila=fila,
                    zip_map=zip_map,
                    defaults=defaults,
                    overrides=overrides,
                    current_user=current_user,
                )
                for i, fila in enumerate(filas)
            ]
            for _ in _cf.as_completed(futuros):
                pass
        _rm.cerrar_ok(job_id, _construir_xlsx_masivo(_rm.filas(job_id)))
        logger.info(f"[MASIVO {job_id}] lote terminado: {len(filas)} glosas")
    except Exception as e:  # noqa: BLE001
        logger.error(f"[MASIVO {job_id}] orquestación cayó: {e}", exc_info=True)
        _rm.cerrar_error(job_id, str(e))


@router.post(
    "/analizar/masivo",
    status_code=202,
    summary="Analizar un LOTE de glosas (CSV + ZIP de PDFs)",
    description=(
        "Recibe un CSV con hasta 500 glosas y un ZIP con sus PDF. Encola el "
        "lote, lo procesa en el fondo (varias a la vez) con la misma lógica del "
        "análisis single, y deja un Excel consolidado. Devuelve el job_id; el "
        "avance se sigue con GET /analizar/masivo/{job_id} y el archivo con "
        "GET /analizar/masivo/{job_id}/resultado."
    ),
)
@limiter.limit("6/minute")
async def analizar_masivo(
    request: Request,
    csv: UploadFile = File(..., description="CSV con las glosas (hasta 500 filas)"),
    zip: Optional[UploadFile] = File(None, description="ZIP con los PDF de soporte"),
    eps: Optional[str] = Form(None, description="EPS por defecto si el CSV no la trae"),
    etapa: Optional[str] = Form("RESPUESTA A GLOSA"),
    tono: Optional[str] = Form("conciliador"),
    modo_respuesta: Optional[str] = Form("defender"),
    concurrencia: int = Form(4, description="Glosas en paralelo (1-8)"),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    import threading
    import uuid

    from app.services import resultados_masivo as _rm

    csv_bytes = await csv.read()
    zip_bytes = await zip.read() if zip is not None else None

    filas = _parsear_csv_glosas(csv_bytes)
    if not filas:
        raise HTTPException(status_code=400, detail="El CSV no trae glosas legibles.")
    if len(filas) > _MASIVO_MAX_FILAS:
        raise HTTPException(
            status_code=400,
            detail=f"El lote trae {len(filas)} glosas; el máximo es {_MASIVO_MAX_FILAS}.",
        )
    zip_map = _extraer_zip(zip_bytes)
    conc = max(1, min(_MASIVO_MAX_CONCURRENCIA, int(concurrencia or 4)))

    job_id = uuid.uuid4().hex
    _rm.abrir(job_id, len(filas))
    defaults = {
        "eps": eps,
        "etapa": etapa,
        "tono": tono,
        "modo_respuesta": modo_respuesta,
    }
    overrides = dict(getattr(request.app, "dependency_overrides", {}) or {})
    threading.Thread(
        target=_orquestar_masivo,
        kwargs=dict(
            job_id=job_id,
            filas=filas,
            zip_map=zip_map,
            defaults=defaults,
            overrides=overrides,
            current_user=current_user,
            concurrencia=conc,
        ),
        daemon=True,
    ).start()
    return {"job_id": job_id, "estado": "en_curso", "total": len(filas), "concurrencia": conc}


@router.get(
    "/analizar/masivo/{job_id}",
    summary="Avance de un lote de análisis masivo",
)
async def masivo_estado(
    job_id: str,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    from app.services import resultados_masivo as _rm

    e = _rm.consultar(job_id)
    if e is None:
        raise HTTPException(status_code=404, detail="No hay un lote con ese identificador.")
    return e


@router.get(
    "/analizar/masivo/{job_id}/resultado",
    summary="Descargar el Excel consolidado de un lote",
)
async def masivo_resultado(
    job_id: str,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    from app.services import resultados_masivo as _rm

    e = _rm.consultar(job_id)
    if e is None:
        raise HTTPException(status_code=404, detail="No hay un lote con ese identificador.")
    archivo = _rm.obtener_archivo(job_id)
    if archivo is None:
        raise HTTPException(
            status_code=409,
            detail=f"El lote todavía no termina ({e['hechas']}/{e['total']}).",
        )
    return Response(
        content=archivo,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="dictamenes_lote_{job_id}.xlsx"'},
    )


@router.post(
    "/analizar",
    response_model=GlosaResult,
    summary="Analizar Glosa",
    description="Analiza una glosa y genera respuesta técnico-jurídica automática.",
)
@limiter.limit("60/minute")
async def analizar(
    request: Request,
    eps: str = Form(...),
    etapa: str = Form(...),
    fecha_radicacion: Optional[str] = Form(None),
    fecha_recepcion: Optional[str] = Form(None),
    valor_aceptado: str = Form("0"),
    tabla_excel: str = Form(...),
    numero_factura: Optional[str] = Form(None),
    numero_radicado: Optional[str] = Form(None),
    tono: Optional[str] = Form("conciliador"),
    modo_respuesta: Optional[str] = Form("defender"),
    valor_aceptado_parcial: Optional[float] = Form(0.0),
    usar_pdf_nativo_soportes: Optional[bool] = Form(False),
    trace_id: Optional[str] = Form(None),
    modo_ia: Optional[str] = Form(None),
    modelo_groq: Optional[str] = Form(None),
    archivos: Optional[list[UploadFile]] = File(None),
    db: Session = Depends(get_db),
    service: GlosaService = Depends(get_glosa_service),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Camino de siempre: responde cuando el dictamen está listo.

    02-09-2026 — el cuerpo vive en `_analizar_impl` para que el camino
    asíncrono (`/analizar/async`) corra EXACTAMENTE la misma lógica sin
    duplicarla. Esta ruta se conserva intacta para los clientes que la usan
    (el agente de lotes, las pruebas, las herramientas).
    """
    _fijar_preferencia_ia(
        modo_ia,
        modelo_groq,
        current_user,
        trace_id or "",
        any(a is not None and a.filename for a in archivos or []),
        numero_factura,
    )
    return await _analizar_impl(
        eps=eps,
        etapa=etapa,
        fecha_radicacion=fecha_radicacion,
        fecha_recepcion=fecha_recepcion,
        valor_aceptado=valor_aceptado,
        tabla_excel=tabla_excel,
        numero_factura=numero_factura,
        numero_radicado=numero_radicado,
        tono=tono,
        modo_respuesta=modo_respuesta,
        valor_aceptado_parcial=valor_aceptado_parcial,
        usar_pdf_nativo_soportes=usar_pdf_nativo_soportes,
        trace_id=trace_id,
        archivos=archivos,
        db=db,
        service=service,
        current_user=current_user,
    )


def _marcar_glosa_error_ocr(
    db: Session,
    *,
    numero_factura: Optional[str],
    etapa: str,
    eps: str,
    tabla_excel: str,
    detalle: str,
    req_id: str,
) -> Optional[int]:
    """Deja la glosa DETENIDA en manos humanas tras un corte del OCR.

    Cortacircuito OCR (03-09-2026): si ya existe la fila (re-análisis), se
    muta; si no, se crea una fila mínima SIN dictamen — nada de dictámenes a
    ciegas sobre soportes a medio leer. En ambos casos la glosa queda en
    PENDIENTE_APROBACION_HUMANA con la etiqueta ERROR_OCR en la nota.
    """
    from app.models.db import GlosaRecord
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    nota = f"{ETIQUETA_ERROR_OCR}: {detalle}"[:500]
    try:
        glosa = None
        if numero_factura:
            glosa = (
                db.query(GlosaRecord)
                .filter(GlosaRecord.factura == numero_factura)
                .filter(GlosaRecord.etapa == etapa)
                .order_by(GlosaRecord.creado_en.desc())
                .first()
            )
        if glosa is None:
            codigo_m = re.search(
                r"\b(?:TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX)\d{2,4}\b", (tabla_excel or "").upper()
            )
            glosa = GlosaRecord(
                eps=eps,
                factura=numero_factura or "N/A",
                etapa=etapa,
                estado="PENDIENTE",
                codigo_glosa=codigo_m.group(0) if codigo_m else None,
                texto_glosa_original=tabla_excel or None,
            )
            db.add(glosa)
        glosa.workflow_state = ESTADO_CUARENTENA
        glosa.nota_workflow = nota
        db.commit()
        db.refresh(glosa)
        logger.warning(
            f"[{req_id}] [{ETIQUETA_ERROR_OCR}] Glosa ID={glosa.id} detenida y en "
            f"cuarentena humana: {detalle[:160]}"
        )
        return glosa.id
    except Exception as e:
        try:
            db.rollback()
        except (
            Exception
        ):  # adorno: deshacer en el camino del error; el error de fondo se registra abajo
            pass
        logger.error(f"[{req_id}] [{ETIQUETA_ERROR_OCR}] No pude marcar la glosa: {e}")
        return None


def _confianza_para_guardar(resultado) -> tuple:
    """La Confianza del dictamen, lista para la base: `(0-100, nivel)`.

    09-09-2026. `calcular_confianza` la devuelve de 0.0 a 1.0 dentro de un
    diccionario; en pantalla se ve como porcentaje. Se guarda igual que se ve
    —de 0 a 100— para que nadie tenga que acordarse de multiplicar al leer la
    tabla.

    Devuelve `(None, None)` cuando el análisis no la trajo: los caminos de
    salida temprana no pasan por el cálculo, y un 0 ahí sería mentira —
    «no se calculó» no es «confianza cero», y con un 0 el promedio por modelo
    saldría hundido sin que nada lo explique.
    """
    conf = getattr(resultado, "confianza", None)
    if not isinstance(conf, dict):
        return None, None
    bruto = conf.get("score")
    if bruto is None:
        return None, None
    try:
        valor = round(float(bruto) * 100, 1)
    except (TypeError, ValueError):
        return None, None
    nivel = str(conf.get("nivel") or "")[:10] or None
    return valor, nivel


# Nombres en cristiano de cada tipo de soporte. Los mismos que ya usa el
# aviso de «falta el soporte de la causal», para que el auditor no lea dos
# vocabularios distintos para la misma cosa.
_NOMBRE_DEL_SOPORTE = {
    "historia_clinica": "la historia clínica",
    "epicrisis": "la epicrisis",
    "hoja_atencion_urgencias": "la hoja de atención de urgencias",
    "hoja_administracion_medicamentos": "la hoja de administración de medicamentos",
    "descripcion_quirurgica": "la descripción quirúrgica",
    "registro_anestesia": "el registro de anestesia",
    "factura_electronica": "la factura electrónica",
    "rips": "los RIPS",
    "cuv": "el CUV",
    "autorizacion": "la autorización",
    # 28-10-2026: los de las causales de soportes que nombran su documento
    # (`catalogo_glosas.SOPORTE_QUE_PIDE_LA_CAUSAL`), con el nombre del Anexo
    # Técnico 2 de la Res. 2284/2023. Antes salían «pdx» y «otros_procedimientos».
    "pdx": "el resultado de los procedimientos de apoyo diagnóstico",
    "otros_procedimientos": "la orden o prescripción facultativa",
    "comprobante_recibido_cobro": "el comprobante de recibido del usuario",
    # 16-12-2026: la SO21 la pide (la autorización va ahí); el nombre de la Bandeja.
    "pde": "la evidencia del envío del trámite",
}


# 24-11-2026 (revisión del código, regla RUF006): el análisis en segundo plano se
# lanzaba con `asyncio.create_task` sin guardar la tarea. El bucle de asyncio solo
# guarda referencias débiles: una tarea sin referencia puede desaparecer a mitad de
# camino y el análisis queda «en curso» sin terminar. La documentación de Python
# pide guardarla; sale del conjunto sola al terminar.
_TAREAS_EN_FONDO: set["asyncio.Task[Any]"] = set()


def lanzar_en_fondo(corrutina: Any) -> "asyncio.Task[Any]":
    """`asyncio.create_task`, con la tarea guardada hasta que termine."""
    tarea = asyncio.create_task(corrutina)
    _TAREAS_EN_FONDO.add(tarea)
    tarea.add_done_callback(_TAREAS_EN_FONDO.discard)
    return tarea


def _nombre_del_soporte(tipo: Optional[str]) -> str:
    """El nombre de un tipo de soporte para el gestor: el de esta tabla o el de la
    bandeja (`bandeja_glosas.nombre_del_tipo`). Nunca la clave cruda (24-11-2026)."""
    from app.services.bandeja_glosas import nombre_del_tipo

    return _NOMBRE_DEL_SOPORTE.get(tipo or "") or nombre_del_tipo(tipo)


def _evidencia_de_los_soportes(
    servicio,
    numero_factura: Optional[str],
    codigo_glosa: str,
    contexto_pdf: Optional[str],
    no_exigibles: Optional[list[str]] = None,
) -> Optional[dict]:
    """Qué soportes pide esta causal, cuáles hay y cuáles faltan.

    09-09-2026, la otra mitad del pedido de Yesid: «que cuando analicen una
    glosa vean qué van a auditar». Para una glosa de TARIFAS eso es el renglón
    del contrato; para una de SOPORTES —que es donde más plata se pierde— es
    esta lista.

    Las tres columnas salen de sitios distintos y ninguna se inventa:

      · **pide la causal** — `catalogo_glosas.soportes_que_pide`, o sea lo que
        la Resolución 2284 exige para responder ESE código.
      · **hay en el expediente** — el índice del servidor de radicación.
      · **se adjuntó ahora** — los PDF que el gestor subió en este análisis.

    Y de ahí sale lo único que el auditor necesita decidir: **qué falta**.

    Devuelve `None` sin número de factura. Y cuando el índice se está
    reconstruyendo devuelve la lista de lo que se pide con
    `no_se_pudo_consultar=True` en vez de una lista vacía: «todavía no sé» no
    es «no hay», y con las dos cosas iguales un dictamen sacado en mitad de una
    reindexación acusaba de faltar soportes que sí estaban.
    """
    if not numero_factura or not str(numero_factura).strip():
        return None

    pide: list[str] = []
    # 10-09-2026 — lo que la causal exige y el motor NO puede buscar.
    # SO4201 pide la lista de precios; el indexador solo conoce documentos
    # clínicos y de facturación. Antes caía en la regla general de la familia
    # SO, encontraba la historia clínica y declaraba «está el soporte que la
    # causal exige» sobre $55.882.100 que en realidad no estaban probados.
    # Decir «esto no lo puedo ver» manda al auditor a buscarlo; decir «está»
    # lo manda a radicar confiado.
    no_lo_veo: list[str] = []
    try:
        from app.services.catalogo_glosas import (
            soporte_que_el_motor_no_ve,
            soportes_que_pide,
        )

        pide = list(soportes_que_pide(codigo_glosa) or ())
        no_lo_veo = list(soporte_que_el_motor_no_ve(codigo_glosa) or ())
    except Exception as e:  # noqa: BLE001 — sin catálogo no se exige nada
        logger.debug(f"[EVIDENCIA-SOPORTES] catálogo no disponible: {e}")
    # 29-09-2026 (GL-4675) — lo que el escrito contesta que NO es exigible (la
    # factura de compra, la cotización) deja de pedirse aquí. El panel decía
    # «búsquelos y anéxelos, ningún argumento jurídico los reemplaza» justo de
    # lo que el texto del 17-09 contesta con el art. 21 del Decreto 4747.
    no_exigibles = [x for x in (no_exigibles or []) if x]
    no_lo_veo = [x for x in no_lo_veo if x not in no_exigibles]

    hay: list[dict] = []
    construyendo = False
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        _idx = get_indexer()
        encontrados = _idx.lookup(str(numero_factura).strip()) or []
        if not encontrados:
            try:
                construyendo = bool(_idx.stats().get("construyendo"))
            except Exception:  # noqa: BLE001 — sin estado se trata como «no hay»
                construyendo = False
        # 29-09-2026 (GL-4677) — el índice devolvió cada archivo de la
        # HUS0000542954 dos veces, y el panel los listó dos veces. El mismo
        # archivo se muestra una vez; dos archivos distintos del mismo tipo, sí
        # los dos.
        _ya_listados: set[tuple[str, str]] = set()
        for s in encontrados:
            if not isinstance(s, dict):
                continue
            _clave = (
                str(s.get("tipo") or "otro"),
                str(s.get("nombre_archivo") or "").strip().upper(),
            )
            if _clave[1] and _clave in _ya_listados:
                continue
            _ya_listados.add(_clave)
            # 24-11-2026: los tipos que esta tabla no tiene salían con la clave
            # cruda («xml_cufe», «pde»): `_nombre_del_soporte`.
            hay.append(
                {
                    "tipo": s.get("tipo") or "otro",
                    "nombre": _nombre_del_soporte(s.get("tipo")),
                    "archivo": s.get("nombre_archivo") or "",
                }
            )
    except Exception as e:  # noqa: BLE001 — sin índice se avisa, no se inventa
        logger.debug(f"[EVIDENCIA-SOPORTES] índice no consultable: {e}")
        construyendo = True

    adjuntos: list[str] = []
    try:
        from app.services.glosa_service import GlosaService

        adjuntos = GlosaService._documentos_adjuntos(contexto_pdf) or []
    except Exception as e:  # noqa: BLE001
        logger.debug(f"[EVIDENCIA-SOPORTES] adjuntos no leídos: {e}")

    # Lo que falta solo se puede afirmar si el índice contestó. Basta UNO de
    # los soportes que sirven para la causal: la epicrisis y la hoja de
    # urgencias prueban lo mismo según el caso.
    tipos_presentes = {s["tipo"] for s in hay}
    from app.services.catalogo_glosas import la_causal_tiene_su_soporte

    if construyendo or not pide:
        faltan: list[str] = []
    # 24-11-2026 (P-250): el XML de la factura cumple «la factura electrónica».
    elif la_causal_tiene_su_soporte(pide, tipos_presentes):
        faltan = []
    else:
        faltan = [_NOMBRE_DEL_SOPORTE.get(x, x) for x in pide]

    return {
        "factura": str(numero_factura).strip(),
        "codigo_glosa": codigo_glosa or "",
        "pide_la_causal": [{"tipo": x, "nombre": _nombre_del_soporte(x)} for x in pide],
        "hay_en_el_expediente": hay,
        "se_adjunto_en_este_analisis": adjuntos,
        "faltan": faltan,
        # Lo que la causal exige y el motor no sabe buscar. Va aparte de
        # `faltan` a propósito: «no lo puedo ver» no es «no está».
        "pide_y_no_lo_veo": no_lo_veo,
        # Lo que la entidad pidió y el escrito contesta que no es exigible:
        # si lo tiene, se anexa; si no, el escrito ya lo contesta.
        "no_exigibles_contestados": no_exigibles,
        # El «no se sabe», dicho con todas las letras.
        "no_se_pudo_consultar": bool(construyendo),
    }


def _evidencia_de_la_tarifa(info_tarifa: Optional[dict]) -> Optional[dict]:
    """La fila del catálogo de tarifas pactadas, lista para pintar en pantalla.

    09-09-2026, pedido de Yesid: que al analizar una glosa de TARIFAS el
    auditor vea **el renglón del Excel pactado** —el que él mismo cargó— junto
    a lo facturado y lo objetado, para poder revisarlo con sus propios ojos en
    vez de creerle al dictamen.

    Todo esto ya se calculaba para armar el prompt; lo único que faltaba era
    entregarlo como dato en vez de como HTML pegado dentro del escrito.

    Devuelve `None` cuando no hay nada que probar: la glosa no es de tarifas,
    o el CUPS no está en el catálogo. Eso NO se disfraza — que el motor no
    tenga con qué comparar es justamente lo que el auditor necesita saber
    antes de radicar.
    """
    if not info_tarifa or not info_tarifa.get("encontrada"):
        return None
    t = info_tarifa.get("tarifa") or {}
    pactado = float(info_tarifa.get("valor_pactado_calc") or 0.0)
    facturado = float(info_tarifa.get("valor_facturado") or 0.0)
    objetado = float(info_tarifa.get("valor_objetado") or 0.0)
    reconocido = float(info_tarifa.get("valor_reconocido") or 0.0)

    # La diferencia solo se calcula con las DOS cifras presentes. En este
    # motor el 0 no es «cero pesos», es «no se pudo leer»: restar contra un
    # cero daría una diferencia inventada del tamaño de la factura.
    diferencia = round(facturado - pactado, 2) if (facturado > 0 and pactado > 0) else None

    homolog = info_tarifa.get("homologacion_2641") or {}
    return {
        # La fila tal como está en el catálogo que cargó el hospital.
        "fila_del_catalogo": {
            "codigo_cups": t.get("codigo_cups"),
            "codigo_ips": t.get("codigo_ips"),
            "descripcion": t.get("descripcion"),
            "valor_pactado": pactado,
            "tipo_tarifa": t.get("tipo_tarifa"),
            "factor_ajuste": t.get("factor_ajuste"),
            "modalidad": t.get("modalidad"),
            "contrato_numero": t.get("contrato_numero"),
            "vigencia_desde": t.get("vigencia_desde"),
            "vigencia_hasta": t.get("vigencia_hasta"),
            # De qué archivo salió: es lo que le permite al auditor ir a
            # buscarlo y comprobarlo por su cuenta.
            "fuente_archivo": t.get("fuente_archivo"),
        },
        "las_cifras_del_caso": {
            "facturado": facturado or None,
            # El facturado no siempre se lee: cuando la glosa no lo trae, el
            # motor lo supone igual a lo objetado. La pantalla tiene que poder
            # distinguir un dato leído de uno supuesto —sobre todo porque de
            # él cuelga el «facturó menos de lo pactado» (17-09-2026).
            "facturado_asumido": bool(info_tarifa.get("facturado_asumido")),
            "pactado": pactado or None,
            "objetado": objetado or None,
            "reconocido": reconocido or None,
            "diferencia": diferencia,
            # Qué falta, dicho con todas las letras. Un valor en cero es un
            # dato que no se pudo leer, y el auditor tiene que saberlo antes
            # de darle la razón al cálculo.
            "no_se_pudo_leer": [
                nombre
                for nombre, valor in (
                    ("el valor facturado", facturado),
                    ("el valor objetado", objetado),
                    (
                        "la tarifa de referencia" if _de_referencia(t) else "la tarifa pactada",
                        pactado,
                    ),
                )
                if not valor
            ],
        },
        "recomendacion": info_tarifa.get("recomendacion") or None,
        # Si el código del contrato no es el mismo que el facturado, se dice:
        # el auditor tiene que saber que el cruce pasó por una homologación.
        "homologacion": homolog if homolog.get("aplicada") else None,
        # 17-12-2026 (HUS0000583503): la del catálogo oficial es de referencia, no
        # pactada (MG-06), y el contrato que no regía el día del servicio se nombra.
        "es_referencia": _de_referencia(t),
        "contrato_apartado": _el_contrato_apartado(info_tarifa) or None,
    }


def _se_ve_dificil(tabla_excel: str, *, num_pdfs: int = 0, num_codigos: int = 0) -> bool:
    """¿Es de los casos difíciles que van a Claude? Con el mismo detector del
    reparto de modelos (`routing_complejidad.detectar_complejidad_critica`) y lo
    que se sabe antes de leer los soportes: el valor y el texto de la glosa, sus
    códigos y cuántos PDF subió el gestor.

    Lo usan la captura de los PDF subidos para leerlos nativos (jul-2026; con
    `num_codigos=0`, como siempre) y la lectura de pago de los escaneados del
    servidor (P-87, 09-12-2026). Si no se puede evaluar, no es difícil: no se paga.
    """
    try:
        from app.services.auto_pilot_decision import _parse_valor
        from app.services.routing_complejidad import detectar_complejidad_critica

        txt = tabla_excel or ""
        crudos = re.findall(
            r"\btotal\s+objetado[:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            txt,
            flags=re.IGNORECASE,
        ) + re.findall(
            r"\bvalor\s+objetado[:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            txt,
            flags=re.IGNORECASE,
        )
        if not crudos:
            crudos = re.findall(r"\$\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)", txt)
        valores = [_parse_valor(m) for m in crudos]
        return bool(
            detectar_complejidad_critica(
                valor=int(max(valores)) if valores else 0,
                num_pdfs=num_pdfs,
                num_codigos=num_codigos,
                texto_glosa=txt,
                contexto_pdf="",
            ).es_complejo
        )
    except Exception as e:  # noqa: BLE001 — si no se puede evaluar, no se paga
        logger.warning(f"[COMPLEJIDAD] no se pudo evaluar si el caso es difícil: {e}")
        return False


async def _sumar_los_soportes_del_servidor(
    *,
    numero_factura: Optional[str],
    tabla_excel: str,
    contexto_pdf: str,
    archivos_procesados: int,
    pdfs_raw: Optional[list],
    huellas_de_lo_subido: Optional[dict[str, str]],
    req_id: str,
    trace_id: str = "",
) -> tuple[str, int, list[str]]:
    """Lo que el motor le suma al caso de los soportes del servidor de radicación,
    antes de llamar a la IA: el texto de los documentos, el inventario y el mapa
    de folios del auditor forense.

    Devuelve `(contexto_pdf, archivos_procesados, avisos)`. Los avisos son lo
    que no se pudo leer y lo que pasó con el forense: van a «Revisado».

    18-11-2026 (glosa #9444). Este tramo vivía dentro de `_analizar_impl` y solo
    lo recorría «Analizar». «Re-analizar» llamaba a la IA con los soportes
    vacíos: sabía cómo se llamaban los archivos, y no lo que decían. Con la
    «IA de pago» eso era pagar por un concepto que no vio el soporte, lo
    contrario de lo que pidió Yesid (PN-44: «se necesita que vea el soporte y
    saque un buen concepto»). Se sacó a esta función, sin cambiarle nada, para
    que las dos rutas lean lo mismo y con las mismas reglas.
    """
    from app.services.progreso_analisis import publicar as _publicar_progreso

    _tid = (trace_id or "").strip()
    _huellas_de_lo_subido = huellas_de_lo_subido
    # Lo que no se pudo leer del servidor se dice en «Revisado», con los
    # avisos del auditor forense (segunda revisión en contra de MP-04).
    _avisos_de_los_soportes: list[str] = []
    _no_leidos_del_servidor: list[tuple[str, str]] = []
    # P-87 (Yesid, 09-12-2026, G-73): la lectura de pago del servidor solo en el
    # caso difícil (PN-44): lo que pide el administrador con «IA de pago», lo que
    # sube con «Lectura PDF avanzada» (o el caso difícil con PDF subidos: los dos
    # dejan `pdfs_raw`) y lo que el detector marca difícil (P-295). En lo demás,
    # lo subido y la lectura que no se paga.
    from app.services import preferencia_ia as _pref

    _con_lectura_de_pago = (
        _pref.ia_de_pago()
        or bool(pdfs_raw)
        or _se_ve_dificil(
            tabla_excel,
            num_pdfs=archivos_procesados,
            num_codigos=len(causales_del_texto(tabla_excel)),
        )
    )
    contexto_soportes_auto = await _extraer_soportes_del_servidor(
        numero_factura=numero_factura,
        contexto_pdf_existente=contexto_pdf,
        req_id=req_id,
        # Con la misma limpieza que el servicio: «CL0101_» o «&&&FA0301»
        # también dan su código (revisión del 28-09).
        codigo_glosa=(causales_del_texto(tabla_excel) or [""])[0],
        avisos=_avisos_de_los_soportes,
        no_leidos=_no_leidos_del_servidor,
        huellas_de_lo_subido=_huellas_de_lo_subido,
        con_lectura_de_pago=_con_lectura_de_pago,
    )
    if contexto_soportes_auto:
        contexto_pdf = (
            (contexto_pdf + "\n\n" + contexto_soportes_auto)
            if contexto_pdf
            else contexto_soportes_auto
        )
        # Contar como "archivos procesados" para que el motor IA detecte
        # que hay soportes disponibles y referencie en el dictamen.
        archivos_procesados += contexto_soportes_auto.count("═══ SOPORTE AUTO")

    # El inventario verificado de soportes, para que la argumentación no
    # nombre documentos que no están (ver `_inventario_de_soportes`). Lleva
    # también los PDF que subió el gestor: se suman (MP-04). Y la nota de
    # lo que no se pudo leer del servidor, que ahí el recorte no la quita
    # (tercera revisión en contra de MP-04, 19-10).
    _notas_de_lo_no_leido = [_nota_de_lo_que_no_se_leyo(n, m) for n, m in _no_leidos_del_servidor]
    _inventario = _inventario_de_soportes(
        numero_factura,
        req_id,
        adjuntados=GlosaService._documentos_adjuntos(contexto_pdf),
        notas=_notas_de_lo_no_leido,
    )
    if _inventario:
        contexto_pdf = _inventario + "\n" + (contexto_pdf or "")
    elif _notas_de_lo_no_leido:
        contexto_pdf = "\n".join(_notas_de_lo_no_leido) + "\n\n" + (contexto_pdf or "")
    tiempos_del_analisis.tramo("soportes")

    # PRE-PASS del Auditor Forense. Lee los PDF del expediente y antepone
    # al contexto un MAPA DE FOLIOS (folios + fechas + hallazgos) para que
    # el dictamen cite folios REALES en vez de argumentar a ciegas.
    #
    # 19-08-2026. Antes venía APAGADO y, aun prendido, solo miraba los PDF
    # que el auditor subía a mano: los soportes que el indexador ya tiene
    # del servidor de radicación nunca llegaban al forense. Yesid pidió que
    # esto sea parte de responder la glosa, no un botón aparte —«es
    # exactamente lo que se le pide que haga»—, así que ahora:
    #   · viene PRENDIDO (se puede apagar con GLOSA_AUDITOR_FORENSE_PREPASS=0);
    #   · si el auditor no adjuntó PDF, los saca del servidor de radicación.
    # Es una llamada extra a la IA, cacheada 14 días: la misma factura con
    # la misma glosa no se vuelve a cobrar.
    _forense_on = os.getenv("GLOSA_AUDITOR_FORENSE_PREPASS", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )
    _pdfs_forense = pdfs_raw or []
    # 28-09-2026 — decisión de Yesid: lo que pasó con el auditor forense
    # se dice en «Revisado». En la sexta corrida de la 538275 falló en las
    # tres glosas (Anthropic sin conexión, Gemini sin saldo) y el escrito
    # salió sin el mapa de folios sin que la pantalla lo dijera.
    _avisos_forense: list[str] = _avisos_de_los_soportes
    # 29-10-2026 — Yesid: «en casos de tarifas (TA) pienso que no es
    # necesario que me nombre pacientes ni nada […] en cobertura (CO) es
    # mas de lo mismo». Esas glosas se defienden con el contrato, la tarifa
    # y el plan: no se gasta la llamada que lee los folios. Si el gestor
    # subió PDF a mano, sí se leen: los subió para eso.
    from app.services.catalogo_glosas import pide_la_prueba_clinica

    if _forense_on and not pdfs_raw and not pide_la_prueba_clinica(causales_del_texto(tabla_excel)):
        _forense_on = False
        logger.info(f"[{req_id}] Tarifa o cobertura: sin el mapa de folios del forense")
        _avisos_forense.append(
            "Glosa de tarifas o de cobertura: no se leyeron los folios de los soportes, "
            "porque se defiende con el contrato, la tarifa y el plan."
        )
    if _forense_on and not _pdfs_forense and _con_lectura_de_pago:
        _pdfs_forense = await _pdfs_del_servidor_para_forense(numero_factura, req_id)
    # P-87: sin la lectura de pago, los PDF del servidor no se mandan a leer. El
    # mapa de folios lo arma Groq con el texto que ya se leyó, que no se paga, y
    # solo si del servidor se leyó algo: sin soportes no hay folios que mapear.
    _forense_gratis = (
        _forense_on
        and not _pdfs_forense
        and not _con_lectura_de_pago
        and "═══ SOPORTE AUTO" in (contexto_soportes_auto or "")
    )
    if _forense_on and (_pdfs_forense or _forense_gratis):
        try:
            from app.services.auditor_forense import (
                ENCABEZADO_MAPA_CON_TEXTO,
                evidencia_para_dictamen,
                motivo_legible,
            )

            # Leer los folios tarda 1-2 minutos. Sin avisar ANTES, el
            # auditor se queda mirando una pantalla quieta y cree que se
            # colgó. El aviso de «listo» va después, con el resultado.
            _publicar_progreso(_tid, "auditor_forense_inicio", {"pdfs": len(_pdfs_forense)})
            _ev = await evidencia_para_dictamen(
                factura=numero_factura or "s/n",
                texto_glosa=tabla_excel or "",
                pdfs_raw=_pdfs_forense,
                contexto_pdf_texto=contexto_pdf or "",
                solo_gratis=_forense_gratis,
            )
            if _ev.get("evidencia"):
                # El mapa de Groq sale del mismo texto de los soportes: su
                # encabezado lo dice, y el verificador de folios no lo
                # cuenta como leído (revisión del 28-09).
                _titulo_af = (
                    ENCABEZADO_MAPA_CON_TEXTO
                    if _ev.get("respaldo_texto")
                    else "═══ EVIDENCIA FORENSE (folios auditados de los soportes) ═══"
                )
                contexto_pdf = (
                    f"{_titulo_af}\n"
                    f"{_ev['evidencia']}\n"
                    "═══ FIN EVIDENCIA FORENSE ═══\n\n" + (contexto_pdf or "")
                )
                if not _ev.get("respaldo_texto"):
                    # Lo que el OCR no leyó pero el forense sí recibió y
                    # mapeó: la nota y el aviso lo dicen (tercera revisión).
                    contexto_pdf = _lo_que_vio_el_forense(
                        contexto_pdf,
                        _avisos_de_los_soportes,
                        _no_leidos_del_servidor,
                        _pdfs_forense,
                    )
                _publicar_progreso(
                    _tid, "auditor_forense", {"cache_hit": _ev.get("cache_hit", False)}
                )
                logger.info(
                    f"[{req_id}] Auditor forense pre-pass OK "
                    f"(cache_hit={_ev.get('cache_hit')}, {len(_ev['evidencia'])} chars, "
                    f"{_ev.get('modelo')})"
                )
                if _ev.get("respaldo_texto") and _forense_gratis:
                    _avisos_forense.append(
                        "El mapa de folios lo armó Groq con el texto de los PDF: leer los "
                        "PDF con la IA de pago es solo para el caso difícil (P-87). No "
                        "incluye los documentos escaneados, y sus páginas son las del PDF, "
                        "no folios: compruebe en los soportes las que cite antes de radicar."
                    )
                elif _ev.get("respaldo_texto"):
                    _avisos_forense.append(
                        "El mapa de folios lo armó Groq con el texto de los PDF, porque "
                        f"no respondieron los que leen el PDF ({motivo_legible(_ev.get('error') or '')}). "
                        "No incluye los documentos escaneados, y sus páginas son las del PDF, "
                        "no folios: compruebe en los soportes las que cite antes de radicar."
                    )
            elif _ev.get("error"):
                _motivo_af = motivo_legible(_ev["error"])
                logger.warning(
                    f"[{req_id}] Auditor forense pre-pass sin mapa: {_motivo_af} "
                    f"| {str(_ev['error'])[:400]}"
                )
                _avisos_forense.append(
                    f"El auditor forense no pudo leer los folios de los soportes ({_motivo_af}). "
                    "Este escrito salió sin el mapa de folios: compruebe en los soportes los "
                    "folios y las fechas que cite antes de radicar."
                )
        except Exception as _e_af:
            logger.warning(f"[{req_id}] Auditor forense pre-pass falló: {_e_af}")
    tiempos_del_analisis.tramo("folios")
    return contexto_pdf, archivos_procesados, _avisos_forense


#: Lo que `_analizar_impl_la_ia_y_guardar` le devuelve a `_analizar_impl`.
_SALIDAS_DE_ANALIZAR_IMPL_5 = ("respuesta",)


async def _analizar_impl_la_ia_y_guardar(
    *,
    _avisos_forense,
    _cronometro,
    _fecha_del_libro,
    _publicar_progreso,
    _puesta,
    _sin_fecha_porque,
    _subidos_que_no_se_leyeron,
    _tid,
    concepto_id,
    contexto_pdf,
    contratos,
    current_user,
    db,
    eps,
    etapa,
    few_shots,
    info_tarifa_pre,
    numero_factura,
    numero_radicado,
    pdfs_raw,
    plantillas_gold,
    req_id,
    service,
    tabla_excel,
    valor_aceptado,
    data=_NO_EXISTE,
) -> dict:
    """«Analizar glosa», 5 de 5: la IA, los avisos, la evidencia de la tarifa y guardar.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_analizar_impl`, con sus comentarios y en
    el mismo orden: el análisis, los avisos de lo forense y de lo subido que no se leyó, la
    evidencia de la tarifa para la pantalla, la factura que se guarda, guardar y responder, el
    aviso de la fecha y el renglón de los tiempos.

    Corre dentro del `try` de `_analizar_impl`, como el tramo 3, con la misma comprobación.

    Devuelve, con los mismos nombres, lo que `_analizar_impl` lee después.
    """
    # Lo que no existía en `_analizar_impl` tampoco existe aquí.
    if data is _NO_EXISTE:
        del data
    resultado = await service.analizar(
        data,
        contexto_pdf,
        contratos,
        few_shots=few_shots,
        info_tarifa=info_tarifa_pre,
        pdfs_raw_para_multimodal=pdfs_raw,
    )
    tiempos_del_analisis.tramo("ia")
    if _avisos_forense:
        resultado.correcciones = _avisos_forense + list(resultado.correcciones or [])
    if _subidos_que_no_se_leyeron:
        resultado.correcciones = [
            aviso_de_lo_subido_que_no_se_leyo(n, m) for n, m in _subidos_que_no_se_leyeron
        ] + list(resultado.correcciones or [])
    # La evidencia de la tarifa, como dato para la pantalla. Va aquí y no
    # dentro del dictamen: el escrito que se radica no lleva cuadros de
    # trabajo interno, y la pantalla necesita el dato para pintar la tabla.
    try:
        resultado.evidencia_tarifa = _evidencia_de_la_tarifa(info_tarifa_pre)
    except Exception as _e_ev:
        logger.debug(f"[{req_id}] evidencia de tarifa no armada: {_e_ev}")
    try:
        resultado.evidencia_soportes = _evidencia_de_los_soportes(
            service,
            numero_factura,
            resultado.codigo_glosa or "",
            contexto_pdf,
            no_exigibles=resultado.no_exigibles_contestados,
        )
    except Exception as _e_es:
        logger.debug(f"[{req_id}] evidencia de soportes no armada: {_e_es}")
    _publicar_progreso(
        _tid,
        "ia_completada",
        {
            "modelo": resultado.modelo_ia,
            "score": resultado.score,
            "dictamen_chars": len(resultado.dictamen or ""),
        },
    )
    if plantillas_gold:
        from app.api.routers.plantillas_gold import marcar_usos

        marcar_usos(db, [p.id for p in plantillas_gold])
    logger.info(
        f"[{req_id}] Análisis completado | modelo={resultado.modelo_ia} "
        f"| few_shots={len(few_shots)} | tarifa_match={bool(info_tarifa_pre and info_tarifa_pre.get('encontrada'))}"
    )

    # La factura rotulada que se sacó del texto deja el escrito NO LISTO
    # hasta que el auditor la escriba en el campo: no se guarda en la fila.
    # Guardada, re-analizar y reabrir la glosa la tomaban como confirmada
    # y el aviso se perdía (cuarta revisión en contra, 20-10).
    _factura_que_se_guarda = "" if getattr(data, "factura_por_confirmar", False) else numero_factura
    respuesta = await _persistir_y_responder(
        db,
        resultado,
        eps,
        etapa,
        valor_aceptado,
        tabla_excel,
        contexto_pdf,
        _factura_que_se_guarda,
        numero_radicado,
        data,
        current_user,
        req_id,
        concepto_id=concepto_id,
        fecha_del_libro=_puesta,
    )
    avisar_de_la_fecha(
        db,
        respuesta,
        _fecha_del_libro,
        _sin_fecha_porque,
        current_user.email or "",
        puesta=bool(_puesta and _puesta.get("puesta")),
    )
    _publicar_progreso(
        _tid,
        "finalizado",
        {"ok": True, "glosa_id": getattr(respuesta, "id", None)},
    )
    tiempos_del_analisis.tramo("guardar")
    logger.info(f"[{req_id}] {_cronometro.renglon()}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ANALIZAR_IMPL_5}


#: Lo que `_analizar_impl_la_fecha_y_la_tarifa` le devuelve a `_analizar_impl`.
_SALIDAS_DE_ANALIZAR_IMPL_4 = (
    "_avisos_forense",
    "_fecha_del_libro",
    "_puesta",
    "_sin_fecha_porque",
    "contexto_pdf",
    "contratos",
    "few_shots",
    "info_tarifa_pre",
    "plantillas_gold",
)


async def _analizar_impl_la_fecha_y_la_tarifa(
    *,
    _huellas_de_lo_subido,
    _modo_pedido,
    _publicar_progreso,
    _tid,
    archivos_procesados,
    concepto_id,
    contexto_pdf,
    db,
    eps,
    etapa,
    numero_factura,
    pdfs_raw,
    req_id,
    tabla_excel,
    valor_aceptado,
    data=_NO_EXISTE,
) -> dict:
    """«Analizar glosa», 4 de 5: la fecha del libro, los soportes del servidor y la tarifa.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_analizar_impl`, con sus comentarios y en
    el mismo orden: la fecha de recepción del libro, la nota crédito o el veredicto de la fila
    que se reutiliza, los soportes del servidor, los contratos, la entidad de la glosa, los
    ejemplos y la tarifa antes de la IA.

    Corre dentro del `try` de `_analizar_impl`, como el tramo 3, con la misma comprobación.

    Devuelve, con los mismos nombres, lo que `_analizar_impl` lee después.
    """
    # Lo que no existía en `_analizar_impl` tampoco existe aquí.
    if data is _NO_EXISTE:
        del data
    # PN-60: sin fecha de recepción, la del libro, antes de armar el escrito.
    # Aquí, y no antes: la factura ya es la del campo o la que se rescató de
    # la fila (campo vacío y campo lleno tienen que dar lo mismo).
    _fecha_del_libro, _sin_fecha_porque = buscar_la_fecha_en_el_libro(db, data, tabla_excel)
    # El guardado dice si de verdad la puso (una fila que ya tenía la suya no).
    _puesta = {"puesta": False} if _fecha_del_libro is not None else None
    if _fecha_del_libro is not None:
        data.fecha_recepcion = date.fromisoformat(_fecha_del_libro.fecha)
        logger.info(
            f"[{req_id}] [FECHA-LIBRO] fecha de recepción {_fecha_del_libro.fecha} "
            f"tomada del libro (GL-{_fecha_del_libro.de_la_glosa})"
        )

    # La nota crédito o el veredicto de la fila que se va a reutilizar,
    # apenas se sabe la factura: antes del OCR de los soportes, del auditor
    # forense y de la IA (tercera revisión del 19-10). Solo si la fila no
    # se adivina; la comprobación definitiva sigue en `_persistir_y_responder`.
    try:
        _freno_de_la_fila_antes_de_la_ia(
            db,
            numero_factura=numero_factura,
            etapa=etapa,
            tabla_excel=tabla_excel,
            modo=_modo_pedido,
            valor_aceptado=valor_aceptado,
            parcial=data.valor_aceptado_parcial,
            concepto_id=concepto_id,
        )
    except HTTPException as e:
        logger.warning(
            f"[{req_id}] [ANTI-DUP] {e.detail} — no se leen soportes ni se llama a la IA"
        )
        _publicar_progreso(_tid, "error", {"mensaje": str(e.detail)[:200]})
        raise

    # Los soportes del servidor: el texto, el inventario y el mapa de folios
    # (`_sumar_los_soportes_del_servidor`; también lo usa «Re-analizar»).
    tiempos_del_analisis.tramo("indice")
    contexto_pdf, archivos_procesados, _avisos_forense = await _sumar_los_soportes_del_servidor(
        numero_factura=numero_factura,
        tabla_excel=tabla_excel,
        contexto_pdf=contexto_pdf,
        archivos_procesados=archivos_procesados,
        pdfs_raw=pdfs_raw,
        huellas_de_lo_subido=_huellas_de_lo_subido,
        req_id=req_id,
        trace_id=_tid,
    )

    contrato_repo = ContratoRepository(db)
    contratos = contrato_repo.como_dict()

    # 06-10-2026 (GL-4965) — los ejemplos y la tarifa se buscan con la
    # entidad que va a usar el escrito, no con la del desplegable.
    from app.services.tarifa_lookup_service import la_entidad_de_la_glosa

    eps_del_caso = la_entidad_de_la_glosa(eps, tabla_excel)
    few_shots, plantillas_gold, cod_pref = _obtener_few_shots(db, eps_del_caso, tabla_excel)

    info_tarifa_pre = _pre_lookup_tarifa(
        db, cod_pref, eps_del_caso, tabla_excel, contexto_pdf, req_id
    )
    _publicar_progreso(
        _tid,
        "tarifa_lookup",
        {
            "encontrada": bool(info_tarifa_pre and info_tarifa_pre.get("encontrada")),
            "few_shots": len(few_shots),
        },
    )

    _publicar_progreso(_tid, "ia_iniciada", {"proveedor": cfg.primary_ai})
    tiempos_del_analisis.tramo("tarifa")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ANALIZAR_IMPL_4}


#: Lo que `_analizar_impl_los_soportes_subidos` le devuelve a `_analizar_impl`.
_SALIDAS_DE_ANALIZAR_IMPL_3 = (
    "_factura_del_concepto",
    "_huellas_de_lo_subido",
    "_subidos_que_no_se_leyeron",
    "archivos_procesados",
    "contexto_pdf",
    "pdfs_raw",
)


async def _analizar_impl_los_soportes_subidos(
    *,
    _publicar_progreso,
    _tid,
    archivos,
    concepto_id,
    db,
    numero_factura,
    req_id,
    tabla_excel,
    usar_pdf_nativo_soportes,
) -> dict:
    """«Analizar glosa», 3 de 5: los PDF que subió el gestor y el índice de soportes.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_analizar_impl`, con sus comentarios y en
    el mismo orden: si se guardan los bytes de los PDF, la huella de cada uno, lo subido que no
    se pudo leer, la lectura de lo subido y el índice de soportes caliente antes de buscar.

    Corre dentro del `try` de `_analizar_impl`: si algo falla, el `except` avisa y relanza el
    error. Ninguno de esos `except` lee lo que este tramo asigna (lo comprobó la herramienta de
    la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `_analizar_impl` lee después.
    """
    # Fase 2 Soportes (jul-2026): capturar los bytes raw cuando el
    # checkbox está ON o cuando el AUTO-multimodal probablemente dispare
    # (caso que ya escala a Claude por complejidad). Se predice con el
    # mismo detector determinista del router de modelo — así el capture
    # se alinea con el uso y NO se retienen hasta 150MB por request (10
    # PDFs × 15MB) en la VM de 1GB para casos simples que jamás usarán
    # multimodal (fix del review adversarial, jul-2026).
    _mm_auto_env = os.getenv("GLOSA_MULTIMODAL_AUTO", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )
    _capturar_raw = bool(usar_pdf_nativo_soportes)
    if not _capturar_raw and _mm_auto_env and archivos:
        _capturar_raw = _se_ve_dificil(tabla_excel or "", num_pdfs=len(archivos))
    # La huella de los bytes de cada PDF subido: el mismo archivo en el
    # servidor no se vuelve a pagar por OCR (tercera revisión, MP-04).
    _huellas_de_lo_subido: dict[str, str] = {}
    # 12-11-2026 (prueba y error de «Analizar glosa», punto 8): un Word con
    # nombre de PDF, un PDF vacío, el que pasa de 15 MB y el número 11 se
    # ignoraban sin decir nada. Ahora salen en «Revisado», con el motivo.
    _subidos_que_no_se_leyeron: list[tuple[str, str]] = []
    tiempos_del_analisis.tramo("revisar")
    contexto_pdf, archivos_procesados, pdfs_raw = await _extraer_pdfs(
        archivos,
        req_id,
        capturar_raw=_capturar_raw,
        huellas=_huellas_de_lo_subido,
        no_leidos=_subidos_que_no_se_leyeron,
    )
    tiempos_del_analisis.tramo("subidos")
    _publicar_progreso(
        _tid,
        "pdfs_extraidos",
        {"n_archivos": archivos_procesados, "n_caracteres": len(contexto_pdf or "")},
    )

    # 14-10-2026 — el índice de soportes, caliente ANTES de preguntarle: si
    # estaba frío, la primera pregunta de abajo lo reconstruía en el único
    # hilo del motor y la página se caía (ver
    # `soportes_autodiscovery_service.indice_caliente_sin_congelar`). Solo
    # si de verdad se le va a preguntar: hay factura, o un número que el
    # rescate de abajo va a buscar.
    # Revisión del 14-10: esa espera puede durar minutos y la pantalla se
    # quedaba en «Leí N soporte(s)…» sin decir nada más (y el canal de pasos
    # en vivo se cierra solo tras 60 s mudo). Ahora se narra mientras dura.
    # Con la misma regla del rescate (p75, 20-10): un CUPS o una cifra del
    # texto ya no hacen esperar el índice.
    # 07-12-2026: la factura del concepto del libro (la fila del DGH pegada o el
    # concepto escogido en la lista) se averigua aquí, para que el índice también
    # esté caliente cuando sea ella la que se va a buscar. Se usa más abajo, solo
    # si el texto de la glosa no da otra.
    _factura_del_concepto = (
        ""
        if (numero_factura or "").strip()
        else _factura_del_concepto_del_libro(db, concepto_id, str(tabla_excel or ""), req_id)
    )
    if (
        (numero_factura or "").strip()
        or _facturas_candidatas(str(tabla_excel or ""))[0]
        or _factura_del_concepto
    ):
        from app.services.soportes_autodiscovery_service import indice_caliente_sin_congelar

        def _narrar_la_espera_del_indice(segundos: int) -> None:
            _publicar_progreso(_tid, "indice_soportes", {"segundos": segundos})

        await indice_caliente_sin_congelar(al_esperar=_narrar_la_espera_del_indice)
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ANALIZAR_IMPL_3}


#: Lo que `_analizar_impl_el_texto_y_la_plata` le devuelve a `_analizar_impl`.
_SALIDAS_DE_ANALIZAR_IMPL_2 = (
    "_modo_pedido",
    "data",
)


def _analizar_impl_el_texto_y_la_plata(
    *,
    _publicar_progreso,
    _tid,
    eps,
    etapa,
    fecha_radicacion,
    fecha_recepcion,
    modo_respuesta,
    numero_factura,
    numero_radicado,
    req_id,
    tabla_excel,
    tono,
    usar_pdf_nativo_soportes,
    valor_aceptado,
    valor_aceptado_parcial,
) -> dict:
    """«Analizar glosa», 2 de 5: el valor aceptado, el texto de la glosa y la plata sin la IA.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_analizar_impl`, con sus comentarios y en
    el mismo orden: el valor aceptado que se entiende (y lo que no se entiende, que no se
    adivina), la revisión del texto de la glosa antes de pagar una llamada y la plata que se
    sabe sin la IA.

    Devuelve, con los mismos nombres, lo que `_analizar_impl` lee después.
    """
    try:
        data = GlosaInput(
            eps=eps,
            etapa=etapa,
            fecha_radicacion=fecha_radicacion,
            fecha_recepcion=fecha_recepcion,
            valor_aceptado=valor_aceptado,
            tabla_excel=tabla_excel,
            numero_factura=numero_factura,
            numero_radicado=numero_radicado,
            tono=tono,
            modo_respuesta=modo_respuesta or "defender",
            valor_aceptado_parcial=valor_aceptado_parcial or 0.0,
            usar_pdf_nativo_soportes=bool(usar_pdf_nativo_soportes),
        )
    except Exception as e:
        logger.error(f"[{req_id}] Validación fallida: {e}")
        raise HTTPException(status_code=422, detail=_mensaje_de_validacion(e))

    # Lo que escribió el gestor y no se entiende no se adivina: se le dice.
    _no_se_entiende = valor_aceptado_que_no_se_entiende(
        valor_aceptado
    ) or fecha_que_esta_en_el_futuro(data.fecha_radicacion, data.fecha_recepcion)
    if _no_se_entiende:
        _publicar_progreso(_tid, "error", {"detalle": _no_se_entiende})
        raise HTTPException(status_code=422, detail=_no_se_entiende)

    # Pre-validación INCONDICIONAL del texto de glosa (corre aunque
    # QUALITY_GATE_ENABLED esté OFF). Bloquea entradas basura tipo "Se glosa
    # por falta de cobertura" antes de gastar un call de IA y antes de
    # generar dictamen sobre nada. Esto es el "guardarrail mínimo" — el
    # Quality Gate completo (post-validador, regeneración, etc.) sigue
    # gateado por el feature flag, pero esta verificación de input no.
    from app.services.quality_gate.pre_validator import check_texto_glosa

    _chk_texto = check_texto_glosa(tabla_excel)
    if not _chk_texto.ok:
        logger.warning(
            f"[{req_id}] Pre-validación bloqueada: {_chk_texto.razon}. No se gasta call de IA."
        )
        _msg = _chk_texto.razon or "Texto de glosa insuficiente"
        if _chk_texto.sugerencia:
            _msg = f"{_msg}.\n\nSugerencia: {_chk_texto.sugerencia}"
        raise HTTPException(status_code=400, detail=_msg)

    # La plata que se sabe sin la IA (MP-08): se niega antes de leer soportes y
    # de pagar una sola llamada.
    _modo_pedido = str(data.modo_respuesta or "").lower()
    try:
        _frenar_la_plata_antes_de_la_ia(
            _modo_pedido, valor_aceptado, data.valor_aceptado_parcial, tabla_excel
        )
    except HTTPException as e:
        logger.warning(f"[{req_id}] [PLATA] {e.detail} — no se llama a la IA")
        _publicar_progreso(_tid, "error", {"mensaje": str(e.detail)[:200]})
        raise
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ANALIZAR_IMPL_2}


#: Lo que `_analizar_impl_la_entrada` le devuelve a `_analizar_impl`.
_SALIDAS_DE_ANALIZAR_IMPL_1 = (
    "_cronometro",
    "_tid",
    "numero_factura",
    "req_id",
)


def _analizar_impl_la_entrada(
    *,
    _publicar_progreso,
    current_user,
    eps,
    etapa,
    modo_respuesta,
    numero_factura,
    tabla_excel,
    tono,
    trace_id,
) -> dict:
    """«Analizar glosa», 1 de 5: lo que se revisa al entrar, antes de leer nada.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_analizar_impl`, con sus comentarios y en
    el mismo orden: el aviso de progreso, el cronómetro, la factura sin un solo número, el
    número de la petición, el usuario para el registro y que el selector y el texto hablen de la
    misma EPS.

    Devuelve, con los mismos nombres, lo que `_analizar_impl` lee después.
    """
    _tid = (trace_id or "").strip()
    _publicar_progreso(_tid, "inicio", {"eps": eps, "etapa": etapa, "tono": tono})
    # 03-12-2026: cuánto tarda cada parte, en un renglón del registro al terminar
    # (`tiempos_del_analisis`). Antes nadie podía decir en qué se iba el tiempo.
    _cronometro = tiempos_del_analisis.empezar()
    # 07-12-2026: una factura sin un solo número no es factura, y va como el campo
    # vacío («»), para que la rescate el texto de la glosa, más abajo. El 01-12 un
    # análisis llegó con «HUS» en el campo y el motor buscó el RIPS de la factura
    # «HUS». La regla gemela está en `GlosaInput.factura_sin_numero_es_vacia`.
    if (numero_factura or "").strip() and not any(c.isdigit() for c in numero_factura):
        numero_factura = ""

    req_id = set_request_id()
    # R56 P1: trazar el call IA al usuario via ContextVar.
    # glosa_id se setea más tarde, en _persistir_y_responder cuando ya
    # existe la fila en BD.
    from app.core.logging_utils import user_email_var

    user_email_var.set(current_user.email or "")
    logger.info(
        f"[{req_id}] Análisis solicitado por: {current_user.email} | "
        f"eps={eps} | tono={tono} | modo={modo_respuesta}"
    )

    # ── POR QUÉ AQUÍ YA NO HAY UN CANDADO (04-09-2026) ───────────────────
    #
    # Del 03 al 04 de septiembre este punto devolvía HTTP 423 cuando el
    # indexador de soportes estaba reconstruyéndose. La intención era buena
    # —evitar dictámenes «a ciegas» como el del caso TA0301— pero la medida
    # fue desproporcionada y paralizó la operación: el escaneo del servidor de
    # radicación dura HORAS (473.581 archivos), y hasta que terminara no se
    # podía analizar ni una sola glosa.
    #
    # La protección de verdad nunca estuvo aquí: vive en glosa_service, POR
    # FACTURA, y es la correcta —«todavía no sé» no es «no está»—: mientras el
    # índice se arma, el dictamen no acusa la falta de un soporte que quizá sí
    # exista. Eso basta, y no detiene a nadie.
    #
    # Regla que queda: el análisis usa los PDFs que HAYA —los ya indexados de
    # esa factura, o los que el auditor suba a mano— y si no hay ninguno,
    # argumenta con el texto de la glosa, los CUPS y la base normativa. Sin
    # PDFs no se bloquea: se defiende con lo que hay.

    # ── El selector y el texto tienen que hablar de la misma EPS ──────────
    #
    # 24-08-2026. Una auditoría independiente encontró el defecto más caro de
    # nueve dictámenes: el selector había quedado en POSITIVA de un caso
    # anterior, el texto pegado decía «EPS: PPL», y el motor defendió a PPL
    # CITANDO EL CONTRATO DE POSITIVA. Pasó dos veces en el mismo lote.
    #
    # Se corta antes de gastar un solo token: un dictamen con el contrato de
    # otra entidad no es un dictamen flojo, es uno falso, y se radica ante la
    # EPS como un error del hospital.
    from app.services.eps_del_texto import choque_de_eps, mensaje_de_choque

    _eps_texto = choque_de_eps(eps, tabla_excel)
    if _eps_texto:
        logger.warning(
            f"[{req_id}] [EPS-CRUZADA] selector={eps!r} vs texto={_eps_texto!r} — "
            f"análisis detenido antes de generar el dictamen"
        )
        _publicar_progreso(_tid, "error", {"detalle": "EPS del selector no coincide"})
        raise HTTPException(status_code=400, detail=mensaje_de_choque(eps, _eps_texto))
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ANALIZAR_IMPL_1}


async def _analizar_impl(
    *,
    eps: str,
    etapa: str,
    fecha_radicacion: Optional[str],
    fecha_recepcion: Optional[str],
    valor_aceptado: str,
    tabla_excel: str,
    numero_factura: Optional[str],
    numero_radicado: Optional[str],
    tono: Optional[str],
    modo_respuesta: Optional[str],
    valor_aceptado_parcial: Optional[float],
    usar_pdf_nativo_soportes: Optional[bool],
    trace_id: Optional[str],
    archivos: Optional[list[UploadFile]],
    db: Session,
    service: GlosaService,
    current_user: UsuarioRecord,
    concepto_id: Optional[str] = None,
):
    from app.services.progreso_analisis import publicar as _publicar_progreso

    # Fase 2b: movido tal cual a `_analizar_impl_la_entrada`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _analizar_impl_1 = _analizar_impl_la_entrada(
        _publicar_progreso=_publicar_progreso,
        current_user=current_user,
        eps=eps,
        etapa=etapa,
        modo_respuesta=modo_respuesta,
        numero_factura=numero_factura,
        tabla_excel=tabla_excel,
        tono=tono,
        trace_id=trace_id,
    )
    _cronometro = _analizar_impl_1["_cronometro"]
    _tid = _analizar_impl_1["_tid"]
    numero_factura = _analizar_impl_1["numero_factura"]
    req_id = _analizar_impl_1["req_id"]

    # Fase 2b: movido tal cual a `_analizar_impl_el_texto_y_la_plata`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _analizar_impl_2 = _analizar_impl_el_texto_y_la_plata(
        _publicar_progreso=_publicar_progreso,
        _tid=_tid,
        eps=eps,
        etapa=etapa,
        fecha_radicacion=fecha_radicacion,
        fecha_recepcion=fecha_recepcion,
        modo_respuesta=modo_respuesta,
        numero_factura=numero_factura,
        numero_radicado=numero_radicado,
        req_id=req_id,
        tabla_excel=tabla_excel,
        tono=tono,
        usar_pdf_nativo_soportes=usar_pdf_nativo_soportes,
        valor_aceptado=valor_aceptado,
        valor_aceptado_parcial=valor_aceptado_parcial,
    )
    _modo_pedido = _analizar_impl_2["_modo_pedido"]
    if _analizar_impl_2["data"] is not _NO_EXISTE:
        data = _analizar_impl_2["data"]

    try:
        # Fase 2b: movido tal cual a `_analizar_impl_los_soportes_subidos`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _analizar_impl_3 = await _analizar_impl_los_soportes_subidos(
            _publicar_progreso=_publicar_progreso,
            _tid=_tid,
            archivos=archivos,
            concepto_id=concepto_id,
            db=db,
            numero_factura=numero_factura,
            req_id=req_id,
            tabla_excel=tabla_excel,
            usar_pdf_nativo_soportes=usar_pdf_nativo_soportes,
        )
        _factura_del_concepto = _analizar_impl_3["_factura_del_concepto"]
        _huellas_de_lo_subido = _analizar_impl_3["_huellas_de_lo_subido"]
        _subidos_que_no_se_leyeron = _analizar_impl_3["_subidos_que_no_se_leyeron"]
        archivos_procesados = _analizar_impl_3["archivos_procesados"]
        contexto_pdf = _analizar_impl_3["contexto_pdf"]
        pdfs_raw = _analizar_impl_3["pdfs_raw"]

        # Soportes auto-detectados del servidor (\\Prime\radicacion_2026):
        # se suman a lo que subió el gestor (MP-04, 19-10); leemos del indexador
        # los soportes asociados a esta factura (HEV, RIPS, FEV, etc.) y los
        # inyectamos como contexto IA. Esto permite que el dictamen mencione
        # paciente, servicios y fechas reales sin que el gestor tenga que
        # buscar y subir cada PDF a mano.
        # Si el gestor no escribió la factura, se rescata del texto de la glosa:
        # sin ella, nada de lo que sigue mira el servidor de radicación.
        if not (numero_factura or "").strip():
            _factura_del_texto = _factura_que_reconoce_el_servidor(tabla_excel, req_id)
            if _factura_del_texto:
                numero_factura = _factura_del_texto
                # Y al servicio también (tercera revisión en contra de MP-04,
                # 19-10): sin ella, la red de los documentos no aportados, el
                # aviso FALTA-SOPORTE y la relación de soportes no veían el
                # índice, y «Revisado» decía a la vez que el HEV está y que no.
                # Si no salió de la fila sino de un rótulo del texto, el escrito
                # queda NO LISTO hasta que el auditor la confirme (p75, 20-10).
                data = data.model_copy(
                    update={
                        "numero_factura": numero_factura,
                        "factura_por_confirmar": not es_la_factura_de_la_fila(
                            tabla_excel, numero_factura
                        ),
                    }
                )
        # 07-12-2026: si el texto no da la factura, la del concepto del libro que este
        # análisis contesta (`_factura_del_concepto_del_libro`). Es la misma glosa donde
        # se guarda el escrito (PN-82), y con ella el motor lee sus soportes y la fecha
        # del RIPS. No queda por confirmar: sale del concepto guardado, no del texto.
        if not (numero_factura or "").strip() and _factura_del_concepto:
            numero_factura = _factura_del_concepto
            data = data.model_copy(
                update={"numero_factura": numero_factura, "factura_por_confirmar": False}
            )

        # Fase 2b: movido tal cual a `_analizar_impl_la_fecha_y_la_tarifa`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _analizar_impl_4 = await _analizar_impl_la_fecha_y_la_tarifa(
            _huellas_de_lo_subido=_huellas_de_lo_subido,
            _modo_pedido=_modo_pedido,
            _publicar_progreso=_publicar_progreso,
            _tid=_tid,
            archivos_procesados=archivos_procesados,
            concepto_id=concepto_id,
            contexto_pdf=contexto_pdf,
            db=db,
            eps=eps,
            etapa=etapa,
            numero_factura=numero_factura,
            pdfs_raw=pdfs_raw,
            req_id=req_id,
            tabla_excel=tabla_excel,
            valor_aceptado=valor_aceptado,
            data=locals().get("data", _NO_EXISTE),
        )
        _avisos_forense = _analizar_impl_4["_avisos_forense"]
        _fecha_del_libro = _analizar_impl_4["_fecha_del_libro"]
        _puesta = _analizar_impl_4["_puesta"]
        _sin_fecha_porque = _analizar_impl_4["_sin_fecha_porque"]
        contexto_pdf = _analizar_impl_4["contexto_pdf"]
        contratos = _analizar_impl_4["contratos"]
        few_shots = _analizar_impl_4["few_shots"]
        info_tarifa_pre = _analizar_impl_4["info_tarifa_pre"]
        plantillas_gold = _analizar_impl_4["plantillas_gold"]
        # Fase 2b: movido tal cual a `_analizar_impl_la_ia_y_guardar`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _analizar_impl_5 = await _analizar_impl_la_ia_y_guardar(
            _avisos_forense=_avisos_forense,
            _cronometro=_cronometro,
            _fecha_del_libro=_fecha_del_libro,
            _publicar_progreso=_publicar_progreso,
            _puesta=_puesta,
            _sin_fecha_porque=_sin_fecha_porque,
            _subidos_que_no_se_leyeron=_subidos_que_no_se_leyeron,
            _tid=_tid,
            concepto_id=concepto_id,
            contexto_pdf=contexto_pdf,
            contratos=contratos,
            current_user=current_user,
            db=db,
            eps=eps,
            etapa=etapa,
            few_shots=few_shots,
            info_tarifa_pre=info_tarifa_pre,
            numero_factura=numero_factura,
            numero_radicado=numero_radicado,
            pdfs_raw=pdfs_raw,
            plantillas_gold=plantillas_gold,
            req_id=req_id,
            service=service,
            tabla_excel=tabla_excel,
            valor_aceptado=valor_aceptado,
            data=locals().get("data", _NO_EXISTE),
        )
        respuesta = _analizar_impl_5["respuesta"]
        return respuesta
    except HTTPException:
        raise
    except GlosaSinDatosError as e:
        # 06-10-2026 (HUS0000468334): el concepto no trae la glosa. No es un
        # fallo del sistema sino un dato que falta: 422 con lo que hay que hacer.
        logger.warning(f"[{req_id}] concepto sin glosa: no se generó dictamen")
        _publicar_progreso(_tid, "error", {"mensaje": e.mensaje[:200]})
        raise HTTPException(status_code=422, detail=e.mensaje)
    except DictamenSinArgumentoError as e:
        # Carátula sin argumentación = no hay dictamen. 503 y nada guardado.
        logger.error(f"[{req_id}] dictamen sin argumento: {e.mensaje}")
        _publicar_progreso(_tid, "error", {"mensaje": e.mensaje[:200]})
        raise HTTPException(status_code=503, detail=e.mensaje)
    except IANoDisponibleError as e:
        # Incidente 04-08-2026: la IA caída NO es un dictamen — es un 503
        # con causa legible, y no queda nada guardado.
        logger.error(f"[{req_id}] IA no disponible: {e.mensaje}")
        _publicar_progreso(_tid, "error", {"mensaje": e.mensaje[:200]})
        raise HTTPException(status_code=503, detail=e.mensaje)
    except ErrorOCR as e:
        # Cortacircuito OCR (03-09-2026): el OCR de Gemini se cortó por red
        # (timeout o desconexión). Sin leer los soportes no hay dictamen
        # honesto: la glosa se detiene AQUÍ y queda en manos humanas.
        _gid = _marcar_glosa_error_ocr(
            db,
            numero_factura=numero_factura,
            etapa=etapa,
            eps=eps,
            tabla_excel=tabla_excel,
            detalle=str(e),
            req_id=req_id,
        )
        _publicar_progreso(_tid, "error", {"mensaje": f"{ETIQUETA_ERROR_OCR}: {str(e)[:180]}"})
        _donde = f" (ID {_gid})" if _gid else ""
        raise HTTPException(
            status_code=503,
            detail=(
                f"{ETIQUETA_ERROR_OCR}: la lectura OCR de los soportes se cortó por red. "
                f"La glosa quedó detenida en la bandeja de aprobación humana{_donde}, "
                f"sin dictamen. Reintente el análisis cuando la conexión esté estable. "
                f"Detalle: {str(e)[:200]}"
            ),
        )
    except Exception as e:
        # El error tal cual va al registro, con su traza; la pantalla (y la
        # barra de progreso) solo muestran qué hacer (24-10-2026).
        logger.error(f"[{req_id}] Error en análisis: {e}", exc_info=True)
        _publicar_progreso(_tid, "error", {"mensaje": ERROR_INTERNO_DEL_ANALISIS})
        raise HTTPException(status_code=500, detail=ERROR_INTERNO_DEL_ANALISIS)


# ════════════════════════════════════════════════════════════════════
# Endpoints de soporte para el rediseno del panel "Analizar glosa"
# ════════════════════════════════════════════════════════════════════


@router.post("/analizar/copiar-al-grupo", response_model=CopiaAlGrupoOut)
async def copiar_respuesta_al_grupo(
    payload: CopiaAlGrupoIn,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    db: Session = Depends(get_db),
):
    """«Analizar todos» una vez por glosa igual (MG-24, 24-11-2026): la respuesta
    del primer renglón del grupo pasa a los demás renglones con la misma glosa, sin
    otra llamada a la IA. La regla de quién es del grupo la pone el servicio
    (`respuesta_del_concepto.llave_del_grupo`), no la pantalla."""
    from app.models.db import GlosaRecord
    from app.services import respuesta_del_concepto as _rdc

    origen = db.get(GlosaRecord, payload.glosa_id)
    if origen is None:
        raise HTTPException(404, f"No existe la glosa GL-{payload.glosa_id}.")
    try:
        return _rdc.copiar_al_grupo(db, origen, payload.conceptos, quien=current_user.email)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/analizar/preview")
async def preview_glosa(
    request: Request,
    payload: dict,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
    db: Session = Depends(get_db),
):
    """Detecta automaticamente desde el texto crudo de la glosa:
      - codigo (TA0201, FA0101, etc)
      - valor objetado / facturado / reconocido
      - EPS si aparece mencionada
      - CUPS y descripcion del servicio
      - tipo de glosa (TA, FA, SO, etc)
      - probable patron determinista (RATIFICADA, EXTEMPORANEA, etc)

    Sirve para alimentar el panel preview EN VIVO del frontend mientras
    el usuario escribe. NO invoca IA — solo regex y heuristicas.
    """
    texto = (payload or {}).get("texto", "")
    eps_form = (payload or {}).get("eps", "")
    if not texto or len(texto) < 5:
        return {"detectado": False}

    texto_upper = texto.upper()

    codigo_match = re.search(
        r"\b(TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX)\s*\d{2,4}\b",
        texto_upper,
    )
    codigo = re.sub(r"\s+", "", codigo_match.group(0)) if codigo_match else ""

    prefijo = codigo[:2] if len(codigo) >= 2 else ""
    concepto = _concepto_glosa(codigo) if codigo else ""

    valores = _extraer_valores_glosa(texto)

    if (valores.get("objetado", 0) or 0) <= 0:
        # 27-10-2026 (GL-6763): el recuadro lee lo objetado con el mismo lector
        # que el motor usa para guardarlo. Su copia propia tomaba el primer «$»:
        # mostraba los $50.000 cobrados como objetados.
        v = objetado_del_texto(texto)
        if 0 < v < 1_000_000_000:
            valores["objetado"] = v

    eps_detectada = ""
    if not eps_form or eps_form.upper() in ("OTRA / SIN DEFINIR", "OTRA/SIN DEFINIR", ""):
        eps_lista = [
            "NUEVA EPS",
            "COMPENSAR",
            "COOSALUD",
            "POSITIVA",
            "FOMAG",
            "POLICIA NACIONAL",
            "AURORA",
            "SUMIMEDICAL",
            "SALUD MIA",
            "SANITAS",
            "SURA",
            "MEDIMAS",
            "FAMISANAR",
            "MUTUAL SER",
            "EPS SURA",
            "SAVIA SALUD",
        ]
        for eps_nombre in eps_lista:
            if eps_nombre in texto_upper:
                eps_detectada = eps_nombre
                break

    cups, descripcion = _extraer_cups_servicio(texto, "")

    # 28-10-2026 (prueba a mano de Yesid, caso 2): «$ 640.00» para una resonancia
    # se lee $ 640. La cifra no se cambia; si parece que le faltan los miles para
    # ese CUPS (o frente a lo facturado), la pantalla lo avisa. No va al papel.
    from app.services.tarifas_oficiales import (
        aviso_valor_objetado_bajo,
        aviso_valor_objetado_negativo,
    )

    # P-133 (MG-16: Yesid delegó en Claude las preguntas abiertas del motor, 28-10-2026): en una glosa de tarifa (TA) lo objetado suele ser la
    # diferencia, y un valor bajo no es señal de que falten los miles: ahí no avisa.
    try:
        _es_de_tarifa = bool(re.search(r"\bTA\d{2}", str(texto or "").upper()))
        aviso_valor = (
            ""
            if _es_de_tarifa
            else aviso_valor_objetado_bajo(
                valores.get("objetado", 0) or 0, cups, valores.get("facturado", 0) or 0
            )
        )
    except Exception:  # noqa: BLE001 — un aviso nunca tumba la vista previa
        aviso_valor = ""
    # P-143 (G-73): lo objetado en negativo se avisa primero, como en la importación.
    try:
        aviso_valor = aviso_valor_objetado_negativo(texto) or aviso_valor
    except Exception as _e_neg:  # noqa: BLE001 — un aviso nunca tumba la vista previa
        logger.warning(f"[PREVIEW] no se pudo mirar si lo objetado es negativo: {_e_neg}")

    contrato_info = None
    eps_para_contrato = eps_form or eps_detectada
    if eps_para_contrato:
        try:
            contrato = get_contrato(eps_para_contrato)
            contrato_info = {
                "numero": contrato.get("numero", ""),
                "tarifa": contrato.get("tarifa", ""),
                "tipo": contrato.get("tipo", ""),
                # 01-12-2026: para que la pantalla no diga «Contrato vigente» de uno
                # que ya terminó (`paEtiquetasDelContrato`).
                "vigencia_terminada": bool(contrato.get("_vigencia_vencida")),
                # MG-13 pieza 3a (decisión de Yesid del 26-10): el archivo, el año y
                # quién lo confirmó se ven aquí, en la pantalla del auditor; el
                # papel solo dice «EL CONTRATO SUSCRITO ENTRE LA ESE HUS Y <EPS>».
                "confirmado_por_coordinacion": [
                    {
                        k: d.get(k)
                        for k in ("rol", "nombre", "anio", "confirmado_por", "confirmado_en")
                    }
                    for d in contrato.get("_documentos_confirmados") or []
                ],
            }
        except Exception as e:  # noqa: BLE001
            # Antes se callaba (28-11-2026): la vista previa salía sin contrato, como si
            # la entidad no tuviera.
            logger.warning(f"[PREVIEW] no se pudo leer el contrato de {eps_para_contrato}: {e}")

    # 24-11-2026 (HUS0000574344, PROTEGER): sin contrato, el recuadro decía «Tarifa
    # aplicada: SOAT PLENO» y el escrito, la tarifa institucional de la Unidad de
    # Quemados (Acuerdo 03 de 2018). Si el escrito de quemados se arma con este texto,
    # el recuadro dice lo mismo, sin cifras: aquí todavía no se sabe el año del servicio.
    # El año con que se mira lo da `anio_para_la_vista_previa` (14-12-2026): con el de
    # hoy, en enero, antes de cargar el salario mínimo del año nuevo, el recuadro volvía
    # a decir «SOAT PLENO».
    if contrato_info and "SIN CONTRATO" in str(contrato_info.get("numero") or "").upper():
        try:
            from app.services.soat_pleno_reconocido import (
                TARIFA_DE_QUEMADOS_EN_LA_PANTALLA,
                anio_para_la_vista_previa,
                escrito_de_quemados,
            )

            if escrito_de_quemados(
                texto,
                codigo=str(codigo or ""),
                entidad=str(eps_detectada or eps_form or "LA ENTIDAD"),
                valor_objetado=str(valores.get("objetado") or ""),
                anio=anio_para_la_vista_previa(),
            ):
                contrato_info["tarifa"] = TARIFA_DE_QUEMADOS_EN_LA_PANTALLA
        except Exception as e:  # noqa: BLE001 — el recuadro queda como estaba
            logger.debug(f"[PREVIEW] quemados no evaluado: {e}")

    patron_auto = None
    if "RATIFICA" in texto_upper or "INSISTE" in texto_upper:
        patron_auto = "RATIFICACION"
    elif "EXTEMPORANE" in texto_upper or "FUERA DE TERMINO" in texto_upper:
        patron_auto = "EXTEMPORANEA"
    elif "ACEPTADA" in texto_upper or "CONCILIADA" in texto_upper:
        patron_auto = "ACEPTADA"

    return {
        "detectado": True,
        "codigo": codigo,
        # 12-11-2026: todos los códigos del texto, en orden. Con dos causales el
        # recuadro mostraba solo la primera mientras se escribía.
        "codigos": codigos_de_glosa(texto_upper) or ([codigo] if codigo else []),
        "prefijo": prefijo,
        "concepto": concepto,
        "valor_objetado": valores.get("objetado", 0) or 0,
        # Lo objetado con el MISMO lector del freno de /analizar
        # (`objetado_del_texto`): es el tope de la guía. El recuadro sigue con
        # `valor_objetado`. Con tres renglones de $4.500 y «TOTAL OBJETADO:
        # $ 13.500», `valor_objetado` es 4.500 y el freno lee 13.500: la guía
        # negaba lo que el análisis guarda (revisión d del 19-10).
        "objetado_del_freno": objetado_del_texto(texto),
        "valor_facturado": valores.get("facturado", 0) or 0,
        "valor_reconocido": valores.get("reconocido", 0) or 0,
        # «Revise el valor objetado: $ 640 parece bajo para…» o "" (28-10-2026).
        "aviso_valor_objetado": aviso_valor,
        "eps_detectada": eps_detectada,
        "cups": cups,
        "descripcion_servicio": descripcion,
        "contrato": contrato_info,
        # Lo cobrado y lo pactado que escribe la propia entidad (MG-13 pieza 3a).
        "cifras_de_la_entidad": cobrado_y_pactado_de_la_glosa(texto),
        "patron_auto": patron_auto,
        # La etapa que dice el texto, con la MISMA regla que usa el motor al
        # analizar: la guía la trae marcada al preguntarla (MP-03, 19-10).
        "etapa_sugerida": clasificar_etapa_procesal(texto),
        "longitud_texto": len(texto),
    }


@router.post("/analizar/escrito-para-copiar", response_model=EscritoParaCopiar)
def escrito_para_copiar(
    datos: EscritoParaCopiarEntrada,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El escrito que está en pantalla, en texto y sin los avisos internos.

    12-11-2026 (prueba y error de «Analizar», punto 2). «Copiar texto» copiaba
    todo lo que muestra el dictamen: detrás del escrito iban «NO RADICAR
    TODAVÍA», «LÉALO COMO EL AUDITOR DE LA ENTIDAD» y la nota del pie. Es el
    botón con que el gestor pega la respuesta en el portal de la entidad.

    Recibe el dictamen que la página tiene pintado (no lo busca en la base,
    para copiar lo que la persona está leyendo) y lo limpia con el mismo
    limpiador del PDF y del Excel radicables. No guarda nada.
    """
    from app.utils.html_a_texto import dictamen_a_texto_plano, escrito_para_la_entidad

    html = datos.dictamen_html or ""
    texto = escrito_para_la_entidad(html)
    return EscritoParaCopiar(
        texto=texto,
        se_quitaron_avisos=len(texto) < len(dictamen_a_texto_plano(html)),
    )


# 12-11-2026 (prueba y error de «Analizar», punto 9). El número de la factura y
# el del radicado tienen que traer al menos una cifra: con «el área de
# facturación» la factura salía «CION», y con «radicado ante la entidad», nada.
# Al radicado «GLS-2026-00123» se le quitaba el «GLS-».
_NUMERO_DEL_CORREO = r"((?=[A-Z0-9\-]*\d)[A-Z0-9][A-Z0-9\-]{3,24})"
_ANTES_DEL_NUMERO = r"\.?\s*(?:(?:N[UÚ]MERO|NRO|NO|N[°º])\.?\s*)?[:#\-]?\s*"
_FACTURA_DEL_CORREO = re.compile(
    r"\b(?:FACTURA|FACT|FV)\b(?:\s+(?:DE\s+VENTA|ELECTR[OÓ]NICA))?"
    + _ANTES_DEL_NUMERO
    + _NUMERO_DEL_CORREO
)
_RADICADO_GLS = re.compile(r"\b(GLS-[A-Z0-9\-]{4,24})")
_RADICADO_DEL_CORREO = re.compile(
    r"\bRADIC(?:AD[OA]|ACI[OÓ]N)?\b" + _ANTES_DEL_NUMERO + _NUMERO_DEL_CORREO
)


@router.post("/analizar/extraer-correo")
async def extraer_de_correo(
    request: Request,
    payload: dict,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Recibe el texto crudo de un correo de EPS y extrae los campos
    estructurados (EPS, codigo, valor, factura, radicado, motivo).

    Usa solo regex y heuristica. Si el correo es muy desestructurado y
    no detecta lo basico, devuelve {"detectado": false}.
    """
    raw = (payload or {}).get("texto_correo", "")
    if not raw or len(raw) < 20:
        return {"detectado": False, "razon": "texto vacio o muy corto"}

    texto_upper = raw.upper()

    factura_match = _FACTURA_DEL_CORREO.search(texto_upper)
    radicado_match = _RADICADO_GLS.search(texto_upper) or _RADICADO_DEL_CORREO.search(texto_upper)
    fecha_match = re.search(r"\b(\d{1,2}[\-/]\d{1,2}[\-/]\d{2,4})\b", raw)

    eps_detectada = ""
    eps_lista = [
        "NUEVA EPS",
        "COMPENSAR",
        "COOSALUD",
        "POSITIVA",
        "FOMAG",
        "POLICIA NACIONAL",
        "AURORA",
        "SUMIMEDICAL",
        "SALUD MIA",
        "SANITAS",
        "SURA",
        "MEDIMAS",
        "FAMISANAR",
    ]
    for eps_nombre in eps_lista:
        if eps_nombre in texto_upper:
            eps_detectada = eps_nombre
            break

    codigo_match = re.search(
        r"\b(TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX)\s*\d{2,4}\b",
        texto_upper,
    )
    codigo = re.sub(r"\s+", "", codigo_match.group(0)) if codigo_match else ""

    valores = _extraer_valores_glosa(raw)

    motivo = ""
    lineas = [l.strip() for l in raw.split("\n") if l.strip()]
    palabras_clave = ["motivo", "razon", "concepto", "observacion", "se glosa", "se objeta"]
    for l in lineas:
        if any(k in l.lower() for k in palabras_clave):
            motivo = l[:300]
            break
    if not motivo and lineas:
        motivo = max(lineas, key=len)[:300]

    return {
        "detectado": bool(eps_detectada or codigo or factura_match),
        "eps": eps_detectada,
        "codigo": codigo,
        "numero_factura": factura_match.group(1) if factura_match else "",
        "numero_radicado": radicado_match.group(1) if radicado_match else "",
        "fecha_detectada": fecha_match.group(1) if fecha_match else "",
        "valor_objetado": valores.get("objetado", 0) or 0,
        "valor_facturado": valores.get("facturado", 0) or 0,
        "motivo": motivo,
        "texto_glosa_sugerido": _construir_texto_glosa(codigo, valores, motivo),
    }


def _construir_texto_glosa(codigo: str, valores: dict, motivo: str) -> str:
    """Construye un texto-glosa estandar a partir de los campos detectados."""
    partes = []
    if codigo:
        partes.append(codigo)
    obj = valores.get("objetado", 0)
    if obj:
        partes.append(f"- se glosa valor de ${int(obj):,}".replace(",", "."))
    if motivo:
        partes.append(f"por {motivo.lower().lstrip('por ').strip()}")
    return " ".join(partes) if partes else ""


@router.get("/analizar/score-breakdown/{glosa_id}")
async def score_breakdown(
    glosa_id: int,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    """Devuelve el desglose explicable del score de una glosa ya analizada.

    Factores que componen el score:
      - datos_completos:      todos los campos del caso estan llenos
      - normativa_relevante:  se encontraron articulos/sentencias
      - tarifa_pactada:       el contrato pactado tiene la tarifa
      - precedente_interno:   existe glosa similar ya ganada
      - soportes_adjuntos:    se subieron PDFs / OCR
      - auditor_ok:           el agente auditor no encontro discrepancias
    """
    from app.models.db import GlosaRecord

    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="glosa no encontrada")

    factores = []

    datos_completos = bool(g.eps and g.codigo_glosa and (g.valor_objetado or 0) > 0)
    factores.append(
        {
            "id": "datos_completos",
            "etiqueta": "Datos del caso completos",
            "peso": 15,
            "score": 100 if datos_completos else 40,
            "ok": datos_completos,
            "sugerencia": "" if datos_completos else "Faltan datos basicos (EPS, codigo o valor)",
        }
    )

    tarifa_ok = bool(
        getattr(g, "tarifa_pactada", None)
        or getattr(g, "tarifa_match", None)
        or (g.dictamen and "tarifa" in (g.dictamen or "").lower())
    )
    factores.append(
        {
            "id": "tarifa_pactada",
            "etiqueta": "Tarifa pactada conocida",
            "peso": 20,
            "score": 100 if tarifa_ok else 30,
            "ok": tarifa_ok,
            "sugerencia": "" if tarifa_ok else "Subir el contrato firmado al modulo de Contratos",
        }
    )

    soportes_ok = bool(
        getattr(g, "tiene_soportes", False)
        or (g.dictamen and "soporte" in (g.dictamen or "").lower())
    )
    factores.append(
        {
            "id": "soportes_adjuntos",
            "etiqueta": "Soportes documentales",
            "peso": 25,
            "score": 100 if soportes_ok else 0,
            "ok": soportes_ok,
            "sugerencia": "" if soportes_ok else "Adjuntar historia clinica, RIPS o evolutivas",
        }
    )

    precedente_ok = False
    try:
        from sqlalchemy import and_

        prev = (
            db.query(GlosaRecord)
            .filter(
                and_(
                    GlosaRecord.codigo_glosa == g.codigo_glosa,
                    GlosaRecord.eps == g.eps,
                    GlosaRecord.estado == "GANADA",
                    GlosaRecord.id != glosa_id,
                )
            )
            .limit(1)
            .first()
        )
        precedente_ok = prev is not None
    except Exception as e:  # noqa: BLE001
        # Antes se callaba (28-11-2026) y el factor decía «sin precedente interno».
        logger.warning(f"[SCORE] GL-{glosa_id}: no se pudo buscar el precedente interno: {e}")
    factores.append(
        {
            "id": "precedente_interno",
            "etiqueta": "Precedente interno (glosa ganada similar)",
            "peso": 15,
            "score": 100 if precedente_ok else 0,
            "ok": precedente_ok,
            "sugerencia": ""
            if precedente_ok
            else "Sin precedente interno; el dictamen igual procede via normativa",
        }
    )

    normativa_ok = bool(
        g.dictamen
        and any(
            k in (g.dictamen or "").upper()
            for k in ["ART.", "ARTICULO", "RES.", "LEY", "DECRETO", "SENT."]
        )
    )
    factores.append(
        {
            "id": "normativa_relevante",
            "etiqueta": "Normativa citada en el dictamen",
            "peso": 15,
            "score": 100 if normativa_ok else 50,
            "ok": normativa_ok,
            "sugerencia": "" if normativa_ok else "El dictamen no cita normativa explicita",
        }
    )

    auditor_ok = bool(getattr(g, "auditor_ok", True))
    factores.append(
        {
            "id": "auditor_ok",
            "etiqueta": "Auditor forense sin discrepancias",
            "peso": 10,
            "score": 100 if auditor_ok else 40,
            "ok": auditor_ok,
            "sugerencia": ""
            if auditor_ok
            else "El agente auditor detecto inconsistencias en el caso",
        }
    )

    total_peso = sum(f["peso"] for f in factores)
    total_score = sum(f["score"] * f["peso"] for f in factores) / total_peso

    return {
        "glosa_id": glosa_id,
        "score_total": round(total_score, 1),
        "factores": factores,
        "sugerencias_priorizadas": [
            f["sugerencia"] for f in sorted(factores, key=lambda x: -x["peso"]) if f["sugerencia"]
        ][:3],
    }


# ────────────────────────────────────────────────────────────────────────────
# Auto-extracción de metadata desde PDFs de soporte (factura, CUPS, paciente,
# valores, EPS) — corre ANTES de "Analizar con IA" para que el gestor confirme
# los campos sin tener que tipear nada del PDF a mano.
#
# Mecanismo:
#   1. Recibe los UploadFile PDF que el usuario adjuntó.
#   2. Extrae el texto plano con PdfService.extraer() (sin OCR — barato y
#      rápido; el OCR queda para el flujo principal /analizar si hace falta).
#   3. Pasa cada texto por extractor_factura.extraer_de_texto() que ya tiene
#      regex pulida para facturas colombianas.
#   4. Combina los resultados de los varios PDFs en un solo "prefill":
#      - factura/radicado/eps/paciente/cups: primero no-vacío
#      - valor_objetado/facturado/reconocido: max (suele venir del PDF de glosa)
#      - codigos_glosa: unión deduplicada
#      - confianza_global: promedio ponderado por presencia de campos
#   5. Devuelve { paciente, factura, radicado, eps, fecha_radicacion,
#                 fecha_recepcion, cups, valor_objetado, valor_facturado,
#                 codigos_glosa, confianza_global, archivos_procesados,
#                 detalle_por_archivo: [...] }
#
# La UI muestra chips "auto-extraído del PDF — clic para confirmar" que
# rellenan los inputs respectivos. Si el campo extraído contradice lo que
# el gestor ya escribió, se marca el chip como sugerencia (no sobrescribe).
# ────────────────────────────────────────────────────────────────────────────


def _fundir_extracciones(extraidos: list[dict]) -> dict:
    """Combina varios resultados de extractor_factura en un solo prefill.

    Regla por campo:
      · strings (factura/radicado/eps/paciente/...): primer no-vacío,
        priorizando los que vienen de la extracción con mayor confianza.
      · valores monetarios: máximo (la factura suele ser el PDF con el
        valor real, los demás pueden traer ceros).
      · codigos_glosa: unión deduplicada preservando orden.
      · confianza_global: promedio simple de las confianzas individuales.
    """
    if not extraidos:
        return {
            "paciente": "",
            "factura": "",
            "radicado": "",
            "eps": "",
            "fecha_radicacion": "",
            "fecha_recepcion": "",
            "cups": "",
            "valor_objetado": 0.0,
            "valor_facturado": 0.0,
            "codigos_glosa": [],
            "confianza_global": 0.0,
        }
    # Ordenar por confianza desc para que el primer no-vacío gane
    ordenados = sorted(extraidos, key=lambda r: -float(r.get("confianza") or 0))

    def _primer_no_vacio(campo: str) -> str:
        for r in ordenados:
            v = (r.get(campo) or "").strip()
            if v:
                return v
        return ""

    def _max_float(campo: str) -> float:
        valores = [float(r.get(campo) or 0) for r in extraidos]
        return max(valores) if valores else 0.0

    codigos: list[str] = []
    for r in ordenados:
        for c in r.get("codigos_glosa") or []:
            c_norm = (c or "").strip().upper()
            if c_norm and c_norm not in codigos:
                codigos.append(c_norm)

    confianzas = [float(r.get("confianza") or 0) for r in extraidos]
    return {
        "paciente": _primer_no_vacio("paciente"),
        "factura": _primer_no_vacio("numero_factura"),
        "radicado": _primer_no_vacio("numero_radicado"),
        "eps": _primer_no_vacio("eps"),
        "fecha_radicacion": _primer_no_vacio("fecha_radicacion"),
        "fecha_recepcion": _primer_no_vacio("fecha_recepcion"),
        "cups": _primer_no_vacio("cups"),
        "valor_objetado": _max_float("valor_objetado"),
        "valor_facturado": _max_float("valor_facturado"),
        "codigos_glosa": codigos,
        "confianza_global": round(sum(confianzas) / len(confianzas), 2) if confianzas else 0.0,
    }


@router.post("/analizar/extraer-soportes")
@limiter.limit("60/minute")
async def extraer_soportes(
    request: Request,
    archivos: list[UploadFile] = File(default=[]),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Auto-extrae metadata de los PDFs ANTES de "Analizar con IA".

    Quita el copy-paste manual de paciente/factura/CUPS/valor (causa frecuente
    de ratificación administrativa por "datos incongruentes"). El gestor sube
    el PDF y la UI le ofrece chips para confirmar los campos detectados.

    Usa PdfService.extraer() (SIN OCR) — barato y rápido. El OCR solo se
    dispara después en /analizar cuando el dictamen real lo necesita.
    """
    req_id = set_request_id()
    if not archivos:
        return _fundir_extracciones([])

    from app.services.extractor_factura import extraer_de_texto
    from app.services.pdf_service import PdfService

    pdf_svc = PdfService()
    extraidos: list[dict] = []
    detalle: list[dict] = []
    procesados = 0

    for archivo in archivos:
        if procesados >= MAX_ARCHIVOS:
            logger.warning(f"[{req_id}] extraer-soportes: máx {MAX_ARCHIVOS} archivos")
            break
        if not archivo.filename:
            continue
        try:
            contenido = await archivo.read()
            if contenido[:4] != b"%PDF":
                detalle.append({"archivo": archivo.filename, "ok": False, "error": "no es PDF"})
                continue
            if len(contenido) > MAX_BYTES_PDF:
                detalle.append(
                    {"archivo": archivo.filename, "ok": False, "error": "PDF muy grande"}
                )
                continue
            texto = await pdf_svc.extraer(contenido)
            if not texto or len(texto) < 30:
                detalle.append(
                    {
                        "archivo": archivo.filename,
                        "ok": False,
                        "error": "PDF sin texto plano (puede requerir OCR — corre /analizar)",
                    }
                )
                continue
            extracto = extraer_de_texto(texto)
            extraidos.append(extracto)
            detalle.append(
                {
                    "archivo": archivo.filename,
                    "ok": True,
                    "confianza": extracto.get("confianza", 0.0),
                    "campos_faltantes": extracto.get("campos_faltantes", []),
                }
            )
            procesados += 1
        except Exception as e:
            logger.warning(f"[{req_id}] extraer-soportes error en {archivo.filename}: {e}")
            detalle.append({"archivo": archivo.filename, "ok": False, "error": str(e)})

    resultado = _fundir_extracciones(extraidos)
    resultado["archivos_procesados"] = procesados
    resultado["detalle_por_archivo"] = detalle
    logger.info(
        f"[{req_id}] extraer-soportes: {procesados} PDFs procesados, "
        f"confianza_global={resultado['confianza_global']}"
    )
    return resultado
