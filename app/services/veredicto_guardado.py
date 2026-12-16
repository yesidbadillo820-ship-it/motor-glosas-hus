"""El veredicto del motor, guardado con la glosa (29-10-2026).

Plan de la página nueva (`docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`), paso 3.1. La
bandeja muestra en la lista y en la ficha si el escrito está LISTO o NO LISTO
para radicar, y por qué. Hasta hoy ese dato solo existía mientras se analizaba:
la bitácora del 06-10 lo dejó escrito («el motor no guarda si el escrito salió
NO LISTO»), y por eso no se pudo usar en Mis glosas ni en el tablero.

Se guarda en tres momentos, que son los que tienen el veredicto en la mano:
«Analizar» (`analizar._persistir_y_responder`), «Re-analizar» y el lote
(`glosas.py`). Con el veredicto va la HUELLA del escrito calificado: si el
escrito cambia después por cualquier otro camino (editado a mano, una versión
restaurada, el texto fijo, la respuesta automática), la huella deja de
coincidir y `leer` dice «el escrito cambió después de calificarlo». Así nunca
se muestra un LISTO que ya no corresponde al papel, sin tener que tocar cada
camino que escribe.

No se adivina el veredicto de las glosas viejas leyendo solo su texto: esa
lectura (`confianza_dictamen._motivos_de_bloqueo`) no ve los hallazgos de la
revisión de citas, y un LISTO adivinado sería peor que un «sin calificar».

30-10-2026, Yesid, revisando la bandeja: «los contadores Listas/No listas
sirven poco porque casi todo está "sin calificar": agrega una forma de
calificar en lote las que ya tienen escrito, sin llamar a la IA».
`calificar_sin_ia` lo hace con las mismas dos piezas del análisis que no son
IA: las marcas que el motor dejó en el escrito y la revisión de citas contra
el corpus de normas (`citation_verifier.verificar_citas`). Lo que NO puede
mirar sin el análisis: los folios contra los PDF que se leyeron y los
documentos que le llegaron a la IA. Por eso el veredicto queda marcado
(`veredicto_origen = LOTE_SIN_IA`) y la ficha lo dice. Si la revisión de
citas no corre, no se califica: queda «sin calificar».

17-11-2026 (recorrido paso a paso). La respuesta que el motor escribe solo al
importar (`auto_responder_service`) también lo guarda: con `guardar` cuando la
escribió la IA, y con `calificar_sin_ia` cuando salió de un texto fijo o del
escrito de una glosa gemela. Antes toda glosa recién importada llegaba «sin
calificar», y la ficha decía que se había analizado «antes de que el motor
guardara su veredicto».
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Optional

from app.core.logging_utils import logger
from app.core.tz import a_utc, ahora_utc

LISTO = "LISTO"
NO_LISTO = "NO_LISTO"
SIN_CALIFICAR = "SIN_CALIFICAR"
ESCRITO_CAMBIO = "ESCRITO_CAMBIO"
#: Calificado después, sobre el escrito guardado, sin IA (30-10-2026).
LOTE_SIN_IA = "LOTE_SIN_IA"


def huella(dictamen: Optional[str]) -> str:
    """La huella del escrito: igual aunque cambien los espacios."""
    texto = re.sub(r"\s+", " ", dictamen or "").strip()
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _a_json(valor: Any) -> Optional[str]:
    if valor is None:
        return None
    if hasattr(valor, "model_dump"):
        valor = valor.model_dump(mode="json")
    elif isinstance(valor, list):
        valor = [v.model_dump(mode="json") if hasattr(v, "model_dump") else v for v in valor]
    try:
        return json.dumps(valor, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return None


def guardar(glosa, resultado, dictamen: Optional[str]) -> None:
    """Pone en la glosa el veredicto con que salió el análisis.

    Si el análisis no lo trajo (los caminos que no pasan por los frenos), no
    se escribe nada: el veredicto anterior queda con su huella vieja y `leer`
    dirá que el escrito cambió."""
    bloqueado = getattr(resultado, "bloqueado_para_radicar", None)
    if bloqueado is None:
        return
    glosa.veredicto_radicar = NO_LISTO if bloqueado else LISTO
    glosa.veredicto_motivos = _a_json(list(getattr(resultado, "motivos_bloqueo", None) or [])[:30])
    glosa.veredicto_faltan = _a_json(list(getattr(resultado, "faltan_datos", None) or [])[:30])
    glosa.veredicto_soportes = _a_json(getattr(resultado, "soportes_citados", None))
    glosa.veredicto_en = ahora_utc()
    glosa.veredicto_huella = huella(dictamen)
    glosa.veredicto_origen = None  # al analizar, con todo lo que el motor leyó
    # F2 (02-12-2026, PU-32): el sello de la evidencia, con lo mismo que trajo el
    # análisis. Si no se puede armar, la glosa queda sin sello: no se adivina.
    try:
        glosa.veredicto_sello = _a_json(
            sello_de_la_evidencia(
                dictamen,
                [getattr(glosa, "codigo_glosa", None)],
                getattr(resultado, "verificacion_citas", None),
                getattr(resultado, "soportes_citados", None),
            )
        )
    except Exception:
        logger.exception(f"[SELLO] glosa {getattr(glosa, 'id', '?')}: no se pudo armar el sello")
        glosa.veredicto_sello = None


# ─── F2 · El sello de la evidencia de cada ítem (plan único, 02-12-2026) ─────
#
# El plan, F2: «cada concepto del dictamen con su sello: verificado con soporte,
# no verificado o refutado, guardado por ítem». Yesid aprobó las seis propuestas
# el 02-12-2026: «sí a las seis» (registro, PU-32).
#
# El sello sale sin IA, de lo que el análisis ya trae: la revisión de citas hecha
# contra lo que se leyó de los PDF (`verificacion_citas`, con la evidencia) y los
# soportes que pide la glosa, con el archivo y la página donde el motor los halló
# (`soportes_citados`). No toca el escrito y no frena nada: los frenos de
# siempre siguen igual («no se agrega una red nueva sin retirar otra»).
#
#   · REFUTADO: la revisión halló que el escrito cita lo que no está en lo leído:
#     un folio, una frase entre comillas, un artículo o una norma.
#   · VERIFICADO: en las causales que se defienden con la historia clínica, cada
#     soporte que pide la glosa se halló en un PDF radicado, con archivo y página,
#     y el escrito lo cita. En tarifas y cobertura, la prueba es lo que cita: el
#     escrito cita al menos una norma o una cláusula, y la revisión dice que existe.
#   · NO_VERIFICADO: todo lo demás, con el motivo.
#
# Se guarda con la huella del escrito, como el veredicto: si el escrito cambia
# después, el sello dice «el escrito cambió». Los ítems de antes de F2, y los que
# no salieron de un análisis, quedan «sin sello»: sin el análisis no se pueden
# mirar los folios contra los PDF, y un sello adivinado sería peor que ninguno.

VERIFICADO = "VERIFICADO"
NO_VERIFICADO = "NO_VERIFICADO"
REFUTADO = "REFUTADO"
SIN_SELLO = "SIN_SELLO"
SELLOS = (VERIFICADO, NO_VERIFICADO, REFUTADO)

#: Lo que refuta: la revisión de citas halló, con severidad ALTA, que lo citado no
#: está en lo que se leyó (los PDF o el corpus de normas).
HALLAZGOS_QUE_REFUTAN = {
    "FOLIO_INVENTADO": "el folio",
    "CITA_LITERAL_FALSA": "la frase",
    "ATRIBUCION_FALSA": "lo que atribuye a",
    "NORMA_INEXISTENTE": "la norma",
    "ARTICULO_INEXISTENTE_COMO_SUSTENTO": "el artículo",
}
#: Lo que deja sin verificar: el escrito afirma lo que dice un soporte que no se
#: leyó. No refuta, pero tampoco hay con qué comprobarlo.
HALLAZGOS_SIN_LECTURA = frozenset(
    {
        "LISTA_DE_SOPORTES_SIN_RESPALDO",
        "AFIRMACION_SIN_SOPORTE",
        "AFIRMACION_DE_DOCUMENTO_NO_RECIBIDO",
    }
)
_RE_CLAUSULA = re.compile(r"\bCL[ÁA]USULA\b", re.IGNORECASE)


def _como_dict(valor: Any) -> Optional[dict]:
    if valor is None:
        return None
    if hasattr(valor, "model_dump"):
        valor = valor.model_dump(mode="json")
    return valor if isinstance(valor, dict) else None


def _sello(estado: str, motivo: str, soportes: Optional[list] = None) -> dict:
    return {"estado": estado, "motivo": motivo, "soportes": soportes or []}


def _lo_citado(hallazgo: dict) -> str:
    que = HALLAZGOS_QUE_REFUTAN.get(str(hallazgo.get("tipo") or ""), "lo citado")
    cita = re.sub(r"\s+", " ", str(hallazgo.get("cita") or "")).strip()
    return f"{que} «{cita[:80]}{'…' if len(cita) > 80 else ''}»" if cita else que


def _cita_norma_o_clausula(dictamen: Optional[str]) -> bool:
    """¿El escrito cita al menos una norma, una sentencia o una cláusula? Con los
    mismos patrones con que las cuenta la revisión de citas."""
    from app.services import citation_verifier as cv

    texto = re.sub(r"(?s)<[^>]+>", " ", dictamen or "")
    # Los de la revisión, con las enumeraciones en plural (03-12-2026).
    patrones = (
        *(patron for patron, _ in cv._PATRONES_DE_NORMA),
        cv.PAT_SENTENCIA,
        _RE_CLAUSULA,
    )
    return any(p.search(texto) for p in patrones)


def sello_de_la_evidencia(
    dictamen: Optional[str],
    codigos: list,
    verificacion_citas: Any,
    soportes_citados: Any,
) -> dict:
    """El sello de la evidencia de un escrito (F2, PU-32): `estado` (VERIFICADO,
    NO_VERIFICADO o REFUTADO), `motivo` y `soportes` (lo hallado: documento,
    archivo y página). Sin IA: lee la revisión de citas y los soportes citados que
    ya trajo el análisis."""
    from app.services.catalogo_glosas import pide_la_prueba_clinica

    revision = verificacion_citas if isinstance(verificacion_citas, dict) else None
    if not revision or not revision.get("verificado"):
        motivo = str((revision or {}).get("motivo_no_verificado") or "").strip()
        return _sello(NO_VERIFICADO, motivo or "La revisión de citas no corrió sobre este escrito.")
    hallazgos = [h for h in revision.get("issues") or [] if isinstance(h, dict)]
    refutan = [
        h
        for h in hallazgos
        if h.get("tipo") in HALLAZGOS_QUE_REFUTAN
        and str(h.get("severidad") or "").upper() == "ALTA"
    ]
    if refutan:
        return _sello(
            REFUTADO,
            "El escrito cita lo que no está en lo que se leyó: "
            + "; ".join(_lo_citado(h) for h in refutan[:3])
            + ".",
        )
    sin_lectura = [h for h in hallazgos if h.get("tipo") in HALLAZGOS_SIN_LECTURA]
    if sin_lectura:
        detalle = str(sin_lectura[0].get("detalle") or "").strip()
        return _sello(
            NO_VERIFICADO,
            "El escrito afirma lo que dice un soporte que no se leyó"
            + (f": {detalle}" if detalle else "."),
        )
    if not pide_la_prueba_clinica(codigos):
        if not _cita_norma_o_clausula(dictamen):
            return _sello(
                NO_VERIFICADO, "El escrito no cita ninguna norma ni cláusula que se pueda revisar."
            )
        return _sello(
            VERIFICADO,
            "La prueba es lo que cita: las normas y las cláusulas del escrito existen, según la "
            "revisión de citas.",
        )
    soportes = _como_dict(soportes_citados) or {}
    citas = [c for c in soportes.get("citas") or [] if isinstance(c, dict)]
    if not citas:
        motivo = "El escrito no dice en qué documento y en qué página está la prueba."
        if str(soportes.get("motivo") or "").strip():
            motivo += f" Los PDF: {str(soportes['motivo']).strip()}"
        return _sello(NO_VERIFICADO, motivo)

    def _hallado(c: dict) -> bool:
        return bool(c.get("hallado") and c.get("archivo") and c.get("pagina"))

    hallados = [
        {
            "documento": str(c.get("documento") or ""),
            "archivo": str(c.get("archivo") or ""),
            "pagina": c.get("pagina"),
        }
        for c in citas
        if _hallado(c)
    ]
    faltan = [
        str(c.get("documento") or "un soporte que pide la glosa") for c in citas if not _hallado(c)
    ]
    if faltan:
        return _sello(
            NO_VERIFICADO,
            "No se halló en los PDF radicados, con su página: "
            + ", ".join(dict.fromkeys(faltan))
            + ".",
            hallados,
        )
    return _sello(
        VERIFICADO,
        "Cada soporte que pide la glosa se halló en un PDF radicado, con su página, y el escrito "
        "lo cita.",
        hallados,
    )


def sellar_el_concepto(concepto, glosa) -> bool:
    """Pone en el concepto el sello de la glosa que lo contesta, con la huella del
    escrito que se calificó. True si cambió algo. Sin sello en la glosa, no toca el
    del concepto: si el escrito cambió, la huella lo dice al leerlo."""
    sello = _de_json(getattr(glosa, "veredicto_sello", None), None)
    if not isinstance(sello, dict) or sello.get("estado") not in SELLOS:
        return False
    nuevo = (
        sello["estado"],
        str(sello.get("motivo") or "")[:2000] or None,
        _a_json(sello.get("soportes") or None),
        getattr(glosa, "veredicto_huella", None),
    )
    viejo = (
        getattr(concepto, "sello_evidencia", None),
        getattr(concepto, "sello_motivo", None),
        getattr(concepto, "sello_soportes", None),
        getattr(concepto, "sello_huella", None),
    )
    if nuevo == viejo:
        return False
    (
        concepto.sello_evidencia,
        concepto.sello_motivo,
        concepto.sello_soportes,
        concepto.sello_huella,
    ) = nuevo
    concepto.sello_en = getattr(glosa, "veredicto_en", None) or ahora_utc()
    return True


def leer_sello(concepto) -> dict:
    """El sello del concepto para la pantalla: `estado` (VERIFICADO, NO_VERIFICADO,
    REFUTADO, ESCRITO_CAMBIO o SIN_SELLO), `motivo`, `soportes` y `sellado_en`."""
    estado = getattr(concepto, "sello_evidencia", None)
    en = getattr(concepto, "sello_en", None)
    dictamen = getattr(concepto, "dictamen_html", None)
    salida = {
        "estado": SIN_SELLO,
        "motivo": "",
        "soportes": [],
        "sellado_en": a_utc(en).isoformat() if en else None,
        "sello_anterior": None,
    }
    if not tiene_texto(dictamen):
        salida["motivo"] = "Todavía no tiene escrito."
        return salida
    if estado not in SELLOS:
        salida["motivo"] = (
            "Sin sello: el escrito es de antes del 02-12-2026 o no salió de un análisis del motor."
        )
        return salida
    if getattr(concepto, "sello_huella", None) != huella(dictamen):
        salida.update(
            estado=ESCRITO_CAMBIO,
            sello_anterior=estado,
            motivo="El escrito cambió después del sello: no está verificado.",
        )
        return salida
    salida.update(
        estado=estado,
        motivo=str(getattr(concepto, "sello_motivo", None) or ""),
        soportes=_de_json(getattr(concepto, "sello_soportes", None), []) or [],
    )
    return salida


def tiene_texto(dictamen: Optional[str]) -> bool:
    """¿El escrito guardado dice algo? (sin etiquetas ni espacios)."""
    return bool(re.sub(r"(?s)<[^>]+>|&nbsp;|\s+", "", dictamen or ""))


def calificar_sin_ia(glosa) -> Optional[str]:
    """Califica el escrito guardado de una glosa, sin IA (30-10-2026).

    Devuelve LISTO o NO_LISTO, o None si no se pudo calificar (sin escrito, o
    la revisión de citas no corrió). Ver el encabezado: qué mira y qué no."""
    dictamen = getattr(glosa, "dictamen", None) or ""
    if not tiene_texto(dictamen):
        return None
    from app.services.citation_verifier import verificar_citas
    from app.services.glosa_service import _bloqueos_para_radicar
    from app.services.marcas_de_bloqueo import separar_datos_y_defectos

    try:
        revision = verificar_citas(
            dictamen,
            eps=getattr(glosa, "eps", None),
            # P-66 (09-12-2026): lo que copia de la glosa no es cita falsa.
            texto_glosa=getattr(glosa, "texto_glosa_original", None),
        )
    except Exception:  # noqa: BLE001 — sin revisión de citas no se califica
        return None
    if not isinstance(revision, dict) or not revision.get("verificado"):
        return None
    motivos, faltan = separar_datos_y_defectos(_bloqueos_para_radicar(dictamen, revision))
    # 04-12-2026 (P-307): el aviso de los conceptos que no le cupieron al texto de la glosa.
    from app.services.recepcion_service import avisos_del_texto_de_la_glosa

    faltan = [*faltan, *avisos_del_texto_de_la_glosa(getattr(glosa, "texto_glosa_original", None))]
    glosa.veredicto_radicar = NO_LISTO if motivos else LISTO
    glosa.veredicto_motivos = _a_json(list(motivos)[:30])
    glosa.veredicto_faltan = _a_json(list(faltan)[:30])
    glosa.veredicto_soportes = None
    glosa.veredicto_en = ahora_utc()
    glosa.veredicto_huella = huella(dictamen)
    glosa.veredicto_origen = LOTE_SIN_IA
    return glosa.veredicto_radicar


def _de_json(texto: Optional[str], vacio: Any) -> Any:
    if not texto:
        return vacio
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return vacio


def leer(glosa) -> dict:
    """El veredicto para la pantalla.

    `estado`: LISTO, NO_LISTO, SIN_CALIFICAR (nunca se calificó, o se calificó
    antes del 29-10-2026) o ESCRITO_CAMBIO (el escrito de hoy no es el que se
    calificó). En los dos últimos casos los motivos de antes se devuelven
    aparte, como historia, y no como el veredicto de hoy."""
    guardado = getattr(glosa, "veredicto_radicar", None)
    en = getattr(glosa, "veredicto_en", None)
    salida = {
        "estado": SIN_CALIFICAR,
        "motivos": [],
        "faltan": [],
        "soportes_citados": None,
        # 01-12-2026: con su zona. La base del PC la devuelve sin ella, y la pantalla
        # leía la hora UTC como hora de Colombia («01:36 p. m.» a las 8:51 a. m.).
        "calificado_en": a_utc(en).isoformat() if en else None,
        "veredicto_anterior": None,
        "origen": getattr(glosa, "veredicto_origen", None),
    }
    if guardado not in (LISTO, NO_LISTO):
        return salida
    motivos = _de_json(getattr(glosa, "veredicto_motivos", None), [])
    faltan = _de_json(getattr(glosa, "veredicto_faltan", None), [])
    soportes = _de_json(getattr(glosa, "veredicto_soportes", None), None)
    if getattr(glosa, "veredicto_huella", None) != huella(getattr(glosa, "dictamen", None)):
        salida["estado"] = ESCRITO_CAMBIO
        salida["veredicto_anterior"] = guardado
        salida["motivos"] = motivos
        return salida
    salida.update(
        {"estado": guardado, "motivos": motivos, "faltan": faltan, "soportes_citados": soportes}
    )
    return salida
