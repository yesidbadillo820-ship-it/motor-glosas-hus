"""Detector central de casos con texto fijo (Ronda 21).

Unifica la lógica de clasificación de RATIFICADA y EXTEMPORÁNEA que hoy
vive duplicada en recepcion_service.py (al importar Excel) y en
glosa_service.py (al analizar manualmente).

Este módulo expone UNA función autoritativa:

  clasificar_texto_fijo(glosa) → dict | None

Que implementa la **regla de prioridad dura** pedida por el coordinador:

  1º RATIFICADA gana siempre. Si la glosa cumple los criterios de
     ratificación (estado='RATIFICADA', workflow_state='RATIFICADA',
     la palabra 'RATIFICADA' en radicado_info/referencia/nota_workflow),
     devolvemos el texto de ratificada y NUNCA mencionamos extemporaneidad
     aunque también aplicara.

  2º EXTEMPORÁNEA aplica solo si NO es ratificada y:
     - dias_radicacion_dgh > 20 (días hábiles), O bien
     - el cálculo _dias_habiles(fecha_rad, fecha_dgh) > 20 si el campo
       precalculado no está.
     Respeta el flag 'NO APLICAR EXTEMPORANEIDAD' de observacion_tecnico.

  3º En cualquier otro caso devuelve None → la glosa sigue el flujo IA
     normal.

Uso desde otros módulos:

  from app.services.texto_fijo_detector import clasificar_texto_fijo

  clase = clasificar_texto_fijo(glosa_record)
  if clase:
      glosa_record.dictamen = clase["dictamen_html"]
      glosa_record.modelo_ia = f"pre-analisis/texto_fijo/{clase['tipo']}"
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional


RATIFICADA_KEYWORDS = ("RATIFICADA", "RATIFICADO", "RATIF.")
DIAS_HABILES_LIMITE = 20


def _es_ratificada(glosa) -> bool:
    """True si la glosa está marcada como ratificada por cualquier vía."""
    # Estado / workflow_state explícitos
    est = (getattr(glosa, "estado", "") or "").upper()
    ws = (getattr(glosa, "workflow_state", "") or "").upper()
    if "RATIF" in est or "RATIF" in ws:
        return True
    # MC-24 (18-11-2026): la misma regla de «Re-analizar» (PN-41). La glosa que
    # entró por la hoja de ratificadas, o que la entidad ratificó, sigue siendo
    # una ratificada cuando el gestor la marca respondida. Sin esto, con la
    # fecha de radicación de la factura conservada, aquí se contaban los días
    # hasta la RATIFICACIÓN y salía como extemporánea (RE9502).
    from app.services.glosa_ratificada import es_ratificada

    if es_ratificada(glosa):
        return True
    # Campos de texto que podrían contenerlo
    campos = (
        getattr(glosa, "radicado_info", "") or "",
        getattr(glosa, "referencia", "") or "",
        getattr(glosa, "nota_workflow", "") or "",
        getattr(glosa, "tipo_glosa_excel", "") or "",
    )
    for c in campos:
        txt = str(c).upper()
        for kw in RATIFICADA_KEYWORDS:
            if kw in txt:
                return True
    return False


def _no_aplicar_extemporaneidad(glosa) -> bool:
    """Respeta el flag del técnico si pidió saltar extemporaneidad."""
    obs = (getattr(glosa, "observacion_tecnico", "") or "").upper()
    if not obs:
        return False
    return (
        "NO APLICAR EXTEMPORANEIDAD" in obs
        or "NO APLICA EXTEMPORANEIDAD" in obs
        or "NO APLICAR EXTEMPORANEA" in obs
    )


def _dias_habiles(desde: datetime, hasta: datetime) -> int:
    """Días hábiles entre dos fechas: de lunes a viernes y SIN festivos.

    12-11-2026 (prueba y error de «Analizar glosa»): contaba de lunes a viernes
    y nada más. Una glosa radicada el viernes 09-10-2026 y recibida el lunes
    09-11 tiene 19 días hábiles (el 12-10 y el 02-11 son festivos); aquí daba
    21, y el lote la contestaba como extemporánea. «Analizar» y la recepción
    ya quitaban los festivos: ahora las tres cuentan igual, con el calendario
    calculado (`festivos_colombia`)."""
    if not desde or not hasta:
        return 0
    from app.services.festivos_colombia import dias_habiles_entre

    ini = desde.date() if hasattr(desde, "date") else desde
    fin = hasta.date() if hasattr(hasta, "date") else hasta
    return dias_habiles_entre(ini, fin)


def _dias_extemporaneidad(glosa) -> int:
    """Devuelve los días hábiles transcurridos entre radicación y DGH.

    Prefiere el campo precalculado `dias_radicacion_dgh`. Si no está,
    calcula a partir de fecha_radicacion_factura + fecha_documento_dgh.
    """
    d = getattr(glosa, "dias_radicacion_dgh", None)
    if d is not None and int(d or 0) > 0:
        return int(d)
    fr = getattr(glosa, "fecha_radicacion_factura", None)
    fd = getattr(glosa, "fecha_documento_dgh", None)
    if fr and fd:
        return _dias_habiles(fr, fd)
    return 0


def no_se_le_alega_extemporaneidad(glosa) -> bool:
    """¿Esta glosa se contesta sin extemporaneidad, pasen los días que pasen?

    - El técnico lo pidió en la observación («NO APLICAR EXTEMPORANEIDAD»).
    - El pagador es una aseguradora o una ARL (MG-30). Yesid, 30-11-2026:
      «RECORDAR LA REGLA QUE TENIAMOS QUE PARA ASEGURADORAS NO APLICABA
      EXTEMPORANEADAD DEBEN SALIR COMO TEXTO NORMAL». Se mira la entidad
      guardada y el tercero de la factura: una ARL importada antes del 17-11
      pudo quedar guardada como «SURA EPS».

    La usan el texto fijo, el revisor del dictamen y el aviso de dictamen viejo,
    para que ninguno le pida el texto de extemporánea a una glosa que no lo lleva.
    """
    if _no_aplicar_extemporaneidad(glosa):
        return True
    from app.services.glosa_service import es_aseguradora_o_arl

    return es_aseguradora_o_arl(
        getattr(glosa, "eps", "") or "", getattr(glosa, "tercero_nombre", "") or ""
    )


def la_ratificada_la_contesta_el_motor(glosa) -> bool:
    """¿La ratificada de esta glosa la contesta el motor, y no la plantilla de aquí?

    Sí cuando el pagador es una aseguradora o una ARL (DS-13, 25-08-2026): el motor
    analiza el motivo de la ratificación para refutarlo y, si la ratificación no trae
    motivo, pone él la plantilla (P-254). P-275, Yesid el 09-12-2026 (G-73): la
    importación y «⚡ Preparar el día» la dejan para el motor, como la extemporánea
    desde MG-30. Se mira la entidad guardada y el tercero de la factura, como en
    `no_se_le_alega_extemporaneidad`."""
    from app.services.glosa_service import es_aseguradora_o_arl

    return es_aseguradora_o_arl(
        getattr(glosa, "eps", "") or "", getattr(glosa, "tercero_nombre", "") or ""
    )


def _es_extemporanea(glosa) -> tuple[bool, int]:
    """Regresa (es_extemporanea, dias). No aplica si el técnico pidió salto
    ni a una aseguradora (`no_se_le_alega_extemporaneidad`)."""
    if no_se_le_alega_extemporaneidad(glosa):
        return False, 0
    dias = _dias_extemporaneidad(glosa)
    return dias > DIAS_HABILES_LIMITE, dias


# ─── Formateadores de dictamen ─────────────────────────────────────────────


def _dictamen_html_ratificada(eps: str, factura: str, info: str = "") -> str:
    """HTML envuelto del TEXTO_RATIFICADA de glosa_service (import-local
    para evitar import circular en tiempo de módulo)."""
    from app.services.glosa_service import TEXTO_RATIFICADA

    eps_s = (eps or "—").strip()
    fac_s = (factura or "—").strip()
    info_s = (info or "").strip() or "—"
    return f"""
    <div style="background:#ede9fe;border-left:4px solid #7c3aed;padding:20px;margin:15px 0;border-radius:8px;">
        <h4 style="color:#5b21b6;margin:0 0 10px 0;">RESPUESTA A GLOSA RATIFICADA</h4>
        <p style="font-size:12px;color:#6d28d9;margin:0 0 10px 0;">
            <b>EPS:</b> {eps_s} | <b>Factura:</b> {fac_s} | <b>Observación:</b> {info_s}
        </p>
        <p style="font-size:13px;line-height:1.8;color:#4c1d95;white-space:pre-wrap;">{TEXTO_RATIFICADA}</p>
    </div>
    """.strip()


def _fechas_del_computo(glosa, dias: int) -> tuple[str, str]:
    """Las dos fechas con las que se prueba el plazo, o ("", "") si no se pueden dar.

    Un plazo se prueba con sus dos extremos (26-08-2026, GL-130): la
    radicación de la factura y la fecha en que llegó la glosa. Solo se escriben
    cuando la glosa tiene las dos y la cuenta entre ellas da exactamente los
    días que dice el escrito. Si no cuadran, va el número solo: mejor eso que
    un escrito que se contradice o que le afirma a la entidad una fecha de
    notificación que el motor no tiene."""
    fr = getattr(glosa, "fecha_radicacion_factura", None)
    fg = getattr(glosa, "fecha_recepcion", None)
    if not fr or not fg:
        return "", ""
    try:
        if _dias_habiles(fr, fg) != int(dias):
            return "", ""
        return fr.strftime("%Y-%m-%d"), fg.strftime("%Y-%m-%d")
    except Exception:
        return "", ""


def _dictamen_html_extemporanea(
    eps: str, factura: str, dias: int, fecha_radicacion: str = "", fecha_glosa: str = ""
) -> str:
    """HTML envuelto del generar_texto_extemporanea(dias, fechas)."""
    from app.services.glosa_service import generar_texto_extemporanea

    eps_s = (eps or "—").strip()
    fac_s = (factura or "—").strip()
    texto = generar_texto_extemporanea(dias, fecha_radicacion, fecha_glosa)
    return f"""
    <div style="background:#fef3c7;border-left:4px solid #d97706;padding:20px;margin:15px 0;border-radius:8px;">
        <h4 style="color:#92400e;margin:0 0 10px 0;">GLOSA EXTEMPORÁNEA — {dias} DÍAS HÁBILES</h4>
        <p style="font-size:12px;color:#b45309;margin:0 0 10px 0;">
            <b>EPS:</b> {eps_s} | <b>Factura:</b> {fac_s} | <b>Límite legal:</b> {DIAS_HABILES_LIMITE} días
        </p>
        <p style="font-size:13px;line-height:1.8;color:#78350f;white-space:pre-wrap;">{texto}</p>
    </div>
    """.strip()


def clasificar_texto_fijo(glosa) -> Optional[dict]:
    """Aplica la regla de prioridad y devuelve el dictamen fijo si aplica.

    Regla dura:
      1. RATIFICADA gana siempre — NUNCA mencionamos extemporaneidad.
      2. EXTEMPORÁNEA solo si NO es ratificada.
      3. None si nada aplica (sigue el flujo IA).

    Retorna:
      {
        "tipo": "RATIFICADA" | "EXTEMPORANEA",
        "dictamen_html": str,
        "estado_sugerido": "RATIFICADA" | "EXTEMPORANEA",
        "modelo_ia": "pre-analisis/texto_fijo/RATIFICADA" | ...,
        "razon": str,
        "dias_extemporaneidad": int | None,
      }
    """
    if glosa is None:
        return None

    eps = getattr(glosa, "eps", "") or ""
    factura = getattr(glosa, "factura", "") or ""

    # 1) RATIFICADA — prioridad absoluta
    if _es_ratificada(glosa):
        # P-275: la de una aseguradora o una ARL la contesta el motor. Tampoco se
        # mira la extemporaneidad: a ellas no se les alega (MG-30).
        if la_ratificada_la_contesta_el_motor(glosa):
            return None
        info = (
            getattr(glosa, "radicado_info", "")
            or getattr(glosa, "referencia", "")
            or getattr(glosa, "nota_workflow", "")
            or ""
        )
        return {
            "tipo": "RATIFICADA",
            "dictamen_html": _dictamen_html_ratificada(eps, factura, str(info)),
            "estado_sugerido": "RATIFICADA",
            "modelo_ia": "pre-analisis/texto_fijo/RATIFICADA",
            "razon": "Glosa marcada como RATIFICADA — prioridad sobre extemporaneidad.",
            "dias_extemporaneidad": None,
        }

    # 2) EXTEMPORÁNEA — solo si NO es ratificada
    es_ext, dias = _es_extemporanea(glosa)
    if es_ext:
        return {
            "tipo": "EXTEMPORANEA",
            "dictamen_html": _dictamen_html_extemporanea(
                eps, factura, dias, *_fechas_del_computo(glosa, dias)
            ),
            "estado_sugerido": "EXTEMPORANEA",
            "modelo_ia": "pre-analisis/texto_fijo/EXTEMPORANEA",
            "razon": f"Glosa radicada {dias} días hábiles después de DGH (límite {DIAS_HABILES_LIMITE}).",
            "dias_extemporaneidad": dias,
        }

    return None


#: El código de respuesta de cada texto fijo. La extemporánea de una GLOSA es
#: RE9502 (decisión de Yesid, CO-04: «DEBEN IR TODAS CON LA RESPUESTA RE9502 EL
#: CODIGO DE EXTEMPORANEDAD»). RE9501 es el de la DEVOLUCIÓN extemporánea
#: (`catalogo_glosas`), y es el que este detector ponía hasta el 12-11-2026.
CODIGO_DEL_TEXTO_FIJO = {"RATIFICADA": "RE9901", "EXTEMPORANEA": "RE9502"}

#: Los códigos que pone el propio texto fijo. Si la glosa trae uno de estos y
#: cambia de tipo (era extemporánea y la entidad la ratificó), el código cambia
#: con el texto. Un código distinto lo puso una persona: no se pisa.
_CODIGOS_PROPIOS = frozenset({"RE9501", "RE9502", "RE9901"})

#: Glosas que ya no se contestan: la entidad ya decidió, se anuló o es la copia
#: oculta de otra. El lote les escribía una respuesta de extemporánea y las
#: pasaba a «respondida» (prueba del 11-11-2026 con una levantada, una anulada
#: y una duplicada oculta).
ESTADOS_QUE_NO_SE_CONTESTAN = frozenset(
    {
        "LEVANTADA",
        "ACEPTADA",
        "PARCIALMENTE_ACEPTADA",
        "CONCILIADA",
        "ANULADA",
        "ARCHIVADA",
        "DUPLICADA_OCULTA",
    }
)


def motivo_para_no_tocarla(glosa) -> str:
    """Por qué el texto fijo NO se le pone a esta glosa, o "" si se puede.

    No mira si le corresponde un texto fijo (eso es `clasificar_texto_fijo`):
    mira si la glosa todavía se puede contestar y si lo que tiene escrito se
    puede cambiar."""
    estado = (getattr(glosa, "estado", "") or "").strip().upper()
    if estado in ESTADOS_QUE_NO_SE_CONTESTAN:
        return f"está {estado.replace('_', ' ').lower()}"
    if getattr(glosa, "radicado_en", None) is not None:
        return "la respuesta ya se radicó ante la entidad"
    return ""


def lo_que_haria(glosa) -> Optional[dict]:
    """La clasificación que se le aplicaría HOY a la glosa, o None. No cambia nada.

    Es la misma decisión de `aplicar_texto_fijo_si_corresponde`, para poder
    decir a cuáles se les va a poner el texto antes de ponérselo."""
    clase = clasificar_texto_fijo(glosa)
    if clase is None or motivo_para_no_tocarla(glosa):
        return None
    dictamen_actual = (getattr(glosa, "dictamen", "") or "").strip()
    modelo_actual = (getattr(glosa, "modelo_ia", "") or "").lower()
    # Un escrito que no es texto fijo (lo hizo la IA o una persona) no se pisa.
    if dictamen_actual and "texto_fijo" not in modelo_actual:
        return None
    # El mismo texto fijo ya puesto: no se vuelve a escribir.
    if dictamen_actual and "texto_fijo" in modelo_actual and clase["tipo"].lower() in modelo_actual:
        return None
    return clase


def _aviso(glosa, que: str, error: Exception) -> None:
    """Lo que no se pudo poner del texto fijo se dice (28-11-2026): antes se callaba."""
    from app.core.logging_utils import logger

    logger.warning(f"[TEXTO-FIJO] GL-{getattr(glosa, 'id', '?')}: {que}: {error}")


def aplicar_texto_fijo_si_corresponde(glosa) -> Optional[dict]:
    """Mutador: si la glosa califica, asigna dictamen + modelo_ia + estado y
    retorna la clasificación aplicada. Si no, retorna None sin tocar nada.

    Es idempotente: si ya hay un dictamen no vacío, NO lo sobreescribe (salvo
    que el marcador modelo_ia indique que viene de un texto fijo anterior y
    ahora el caso cambió — p. ej. antes era EXTEMPORANEA y la EPS ratificó,
    ahora debe volverse RATIFICADA).

    12-11-2026: no toca una glosa que ya no se contesta
    (`motivo_para_no_tocarla`), pone RE9502 a la extemporánea, cambia el código
    cuando cambia el tipo y no anota una decisión de la entidad que la entidad
    no tomó.
    """
    clase = lo_que_haria(glosa)
    if clase is None:
        return None

    try:
        from datetime import datetime, timezone as _tz

        glosa.dictamen = clase["dictamen_html"]
        glosa.modelo_ia = clase["modelo_ia"]
        try:
            glosa.dictamen_generado_en = datetime.now(_tz.utc)
        except Exception:
            pass  # adorno: poner la hora en la glosa no falla; si fallara, el texto fijo ya quedó
        try:
            codigo_guardado = (getattr(glosa, "codigo_respuesta", "") or "").strip().upper()
            if not codigo_guardado or codigo_guardado in _CODIGOS_PROPIOS:
                glosa.codigo_respuesta = CODIGO_DEL_TEXTO_FIJO[clase["tipo"]]
        except Exception as e:  # noqa: BLE001
            _aviso(
                glosa, f"no se pudo poner el código de respuesta del texto fijo {clase['tipo']}", e
            )
        estado_actual = (getattr(glosa, "estado", "") or "").upper()
        if not estado_actual or estado_actual in (
            "PENDIENTE",
            "RADICADA",
            "EN_REVISION",
            "BORRADOR",
        ):
            glosa.estado = clase["estado_sugerido"]
        # La decisión de la entidad solo se anota cuando la entidad decidió:
        # ratificar es una decisión suya; glosar fuera de término no. Antes se
        # le ponía a la extemporánea, como «fecha de decisión de la entidad»,
        # la fecha del clic.
        if clase["tipo"] == "RATIFICADA":
            try:
                from app.repositories.glosa_repository import sellar_veredicto_eps

                sellar_veredicto_eps(glosa, "RATIFICADA")
            except Exception as e:  # noqa: BLE001
                _aviso(glosa, "no se pudo anotar que la entidad ratificó", e)
        wf_actual = (getattr(glosa, "workflow_state", "") or "").upper()
        if wf_actual not in ("RESPONDIDA", "CONCILIADA", "LEVANTADA"):
            try:
                glosa.workflow_state = "RESPONDIDA"
            except Exception:
                pass  # adorno: poner el estado en la glosa no falla; si fallara, el texto fijo ya quedó
        try:
            if not (getattr(glosa, "nota_workflow", "") or "").strip():
                glosa.nota_workflow = f"Respondida automáticamente: texto fijo {clase['tipo']}"
        except Exception:
            pass  # adorno: la nota es un extra: el texto fijo ya quedó
    except Exception as e:  # noqa: BLE001
        _aviso(glosa, f"el texto fijo {clase['tipo']} quedó a medias", e)
    return clase
