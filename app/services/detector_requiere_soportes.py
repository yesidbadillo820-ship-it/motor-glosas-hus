"""Detector "REQUIERE_SOPORTES" — gating gratis sin tokens.

Antes de gastar tokens del LLM en una glosa, evalúa si la información
disponible (texto + PDFs) es suficiente para un dictamen útil.
Si no lo es, marca la glosa como REQUIERE_SOPORTES y el motor
NO la procesa hasta que el gestor suba los PDFs faltantes.

Filosofía:
  • Determinístico, cero LLM.
  • Conservador: prefiere mandar al gestor a complementar antes que
    generar un dictamen "REVISAR" genérico que no le sirve.
  • Cada caso devuelve (bool, motivo) para que la UI muestre al
    gestor QUÉ falta.

Reglas:
  • Texto demasiado corto (< 50 chars) → REQUIERE_SOPORTES.
  • Texto = "Glosa importada desde recepción..." (placeholder de
    importación masiva sin enriquecer) → REQUIERE_SOPORTES.
  • Código SO* (Soportes) y NO hay PDFs adjuntos → REQUIERE_SOPORTES.
  • Código AU* (Autorización) sin número de autorización ni PDFs →
    REQUIERE_SOPORTES.
  • Valor objetado >= $1M y texto + PDF muy escasos → REQUIERE_SOPORTES.
  • CL/PE (pertinencia clínica) sin contexto clínico → REQUIERE_SOPORTES.
"""

from __future__ import annotations

from typing import Optional


# Marcadores típicos de glosa "vacía" importada masiva.
#
# 17-09-2026 — DEJARON DE SER PRIVADOS. Estas frases no sólo aparecen en el
# TEXTO de una glosa importada: el importador las escribe también en el campo
# `dictamen`, como relleno mientras llega la respuesta de verdad. Quien mire
# ese campo tiene que poder distinguir «esto es un dictamen» de «esto es un
# aviso de que todavía no hay dictamen», y hasta hoy cada módulo lo resolvía
# por su cuenta —o no lo resolvía—. Ver `es_placeholder()`.
FRASES_PLACEHOLDER = (
    "GLOSA IMPORTADA DESDE RECEPCIÓN",
    "GLOSA IMPORTADA DESDE RECEPCION",
    "PENDIENTE DE ANÁLISIS",
    "PENDIENTE DE ANALISIS",
    "PENDIENTE DEL GESTOR",
)

# La misma lista, escrita como la entiende una base de datos.
#
# No se puede filtrar en SQL con las frases de arriba tal cual: ni SQLite ni
# `upper()` saben que «RECEPCIÓN» y «recepción» son la misma palabra, porque
# la Ó no es ASCII. Por eso cada patrón corta antes de la tilde —
# «RECEPCI» cubre «recepción» y «recepcion»— y usa `_`, el comodín de un solo
# carácter de LIKE, donde la tilde va en medio: «AN_LISIS» cubre «análisis» y
# «analisis». Una prueba corre estos patrones contra una base de verdad para
# que ninguna frase se quede sin su patrón.
PATRONES_PLACEHOLDER_SQL = (
    "%GLOSA IMPORTADA DESDE RECEPCI%",
    "%PENDIENTE DE AN_LISIS%",
    "%PENDIENTE DEL GESTOR%",
)

# Se conserva el nombre viejo: lo usaba este mismo módulo.
_FRASES_PLACEHOLDER = FRASES_PLACEHOLDER


def es_placeholder(texto: Optional[str]) -> bool:
    """¿Este texto es un aviso de «todavía no hay nada», no contenido real?

    Sirve para las dos caras del mismo problema: un TEXTO de glosa que llegó
    sin el detalle de la objeción, y un DICTAMEN que es el relleno que escribe
    el importador. En los dos casos la respuesta correcta es «falta trabajo
    acá», no «esto ya está».
    """
    t = (texto or "").strip().upper()
    if not t:
        return False
    return any(f in t for f in FRASES_PLACEHOLDER)


def sin_dictamen_real(dictamen: Optional[str]) -> bool:
    """¿La glosa sigue sin respuesta? Sí, si el dictamen está vacío o es un letrero.

    14-10-2026. Es EL criterio de todo lo que se radica ante la entidad: el
    Excel radicable (de la importación y del historial), el PDF de una glosa,
    el ZIP de PDF, el PDF consolidado de la factura y el bot que radica en los
    portales. Antes cada uno preguntaba solo «¿está vacío?», y el letrero que
    deja el importador —«Glosa importada desde recepción. Pendiente de
    análisis…»— no está vacío: el Excel radicable lo escribía en RESPUESTA ESE
    HUS con la decisión «NO ACEPTA». En las dos importaciones del 14-10 había
    41 + 153 glosas así. Lo mismo el letrero del detector de soportes («GLOSA
    REQUIERE SOPORTES — pendiente de análisis con IA»), que salía como «NO
    ACEPTA (VALIDAR SOPORTE HC…)» sin una sola razón escrita.

    Con el letrero la glosa está tan sin contestar como con el campo vacío, y
    por eso los dos se tratan igual. Un solo lugar para la regla: si mañana
    aparece otro letrero, se agrega su frase a `FRASES_PLACEHOLDER` y todos los
    documentos lo reconocen a la vez.
    """
    return not (dictamen or "").strip() or es_placeholder(dictamen)


def evaluar(
    *,
    codigo_glosa: Optional[str],
    texto_glosa: Optional[str],
    contexto_pdf: Optional[str] = "",
    valor_objetado: float = 0.0,
    cups: Optional[str] = None,
    numero_autorizacion: Optional[str] = None,
    soportes_servidor_count: int = 0,
    regla_del_caso: bool = False,
    documento_que_precisa: str = "",
) -> dict:
    """Evalúa si la glosa requiere soportes adicionales antes de procesarla.

    Args:
        soportes_servidor_count: cantidad de soportes detectados en el
            servidor de archivos del HUS (vía soportes_autodiscovery).
            Si > 0, las reglas de SO* / AU* se relajan porque ya
            tenemos los archivos disponibles en el expediente físico.
        regla_del_caso, documento_que_precisa: lo que la entidad ya precisó
            (13-10-2026, ver `glosa_ia_prompts._ya_lo_preciso_la_entidad`). El
            motivo de la regla SO le llega a la IA en el aviso de expediente, y no
            puede pedirle que exija precisar lo que la entidad ya precisó.

    Retorna:
      {
        "requiere": bool,
        "motivo": str (descripción legible),
        "soportes_sugeridos": list[str],
        "puede_procesar_ia": bool,
      }
    """
    texto = (texto_glosa or "").strip()
    pdf = (contexto_pdf or "").strip()
    codigo = (codigo_glosa or "").strip().upper()
    pref = codigo[:2] if len(codigo) >= 2 else ""
    # Si hay PDFs en el servidor, simulamos contexto_pdf no vacío
    # para que las reglas SO/AU/CL/PE no marquen REQUIERE_SOPORTES.
    if soportes_servidor_count > 0 and len(pdf) < 500:
        pdf = (
            pdf + f" [SERVIDOR_HUS:{soportes_servidor_count}_PDFS_DISPONIBLES]"
        ) * 5  # padding para que el len > 500

    texto_upper = texto.upper()

    # Regla 1: texto vacío o solo placeholder
    if len(texto) < 50:
        return {
            "requiere": True,
            "motivo": (
                "El texto de la glosa es muy corto para generar un "
                "dictamen útil. Necesitamos el detalle de la objeción "
                "del Excel DGH."
            ),
            "soportes_sugeridos": [
                "Texto detallado de la glosa según el Excel del DGH",
            ],
            "puede_procesar_ia": False,
        }

    if any(p in texto_upper for p in _FRASES_PLACEHOLDER):
        return {
            "requiere": True,
            "motivo": (
                "La glosa fue importada del Excel masivo y aún no tiene "
                "el detalle de la objeción de la EPS. Se requiere el "
                "texto completo del DGH o aporte el archivo Excel del "
                "concepto específico."
            ),
            "soportes_sugeridos": [
                "Texto del concepto en el Excel DGH (campo Observación)",
            ],
            "puede_procesar_ia": False,
        }

    # Regla 2: código SO* (Soportes) sin documentos
    # 13-10-2026 (batería 9c39ebc3, N08): el motivo decía «los soportes que ya
    # están en el expediente», y este texto también le llega a la IA en el aviso
    # de expediente. Sin soportes legibles, lo aprobado el 30-09: se ofrecen y se
    # le exige a la entidad precisar cuál echa de menos.
    # Revisión en contra del 13-10 (R1-05): con la entidad que ya precisó el
    # documento (o el cobro doble de la «REGLA DE ESTE CASO»), el final es el
    # mismo que el resto del prompt (`glosa_ia_prompts.como_ofrecer_el_soporte`).
    # En N08 decía «se le exige precisar cuál echa de menos» y, más abajo, «la
    # entidad ya precisó…: no le exijas precisarlo».
    como_ofrecerlo = "se ofrece a la entidad y se le exige precisar cuál echa de menos"
    if regla_del_caso or documento_que_precisa:
        from app.services.glosa_ia_prompts import como_ofrecer_el_soporte

        como_ofrecerlo = como_ofrecer_el_soporte(
            regla_del_caso, documento_que_precisa, sin_precisar=como_ofrecerlo
        )
    if pref == "SO" and len(pdf) < 500:
        return {
            "requiere": True,
            "motivo": (
                "Código SO (Soportes): la EPS objeta ausencia o "
                "inconsistencia documental y no hay soportes legibles a "
                "la vista. Un documento que no se ve no se da por "
                f"aportado: {como_ofrecerlo}."
            ),
            "soportes_sugeridos": [
                "Historia clínica institucional del paciente",
                "RIPS radicados ante la EPS",
                "Factura electrónica (FEV)",
                "Reporte del procedimiento si aplica (laboratorio, radiología, etc.)",
            ],
            "puede_procesar_ia": False,
        }

    # Regla 3: código AU* (Autorización) sin número ni PDFs
    if pref == "AU" and not numero_autorizacion and len(pdf) < 500:
        return {
            "requiere": True,
            "motivo": (
                "Código AU (Autorización): sin número de autorización "
                "ni PDFs adjuntos no se puede sostener defensa. "
                "Se requiere documentar la cobertura."
            ),
            "soportes_sugeridos": [
                "Número de autorización emitido por la EPS",
                "Solicitud de autorización radicada (con sello/fecha)",
                "Constancia de urgencia si aplica (Art. 168 Ley 100)",
            ],
            "puede_procesar_ia": False,
        }

    # Regla 4: pertinencia clínica (CL/PE) sin contexto clínico
    if pref in ("CL", "PE") and len(pdf) < 800:
        return {
            "requiere": True,
            "motivo": (
                "Código de pertinencia clínica: necesitamos la historia "
                "clínica para sostener el criterio del médico tratante."
            ),
            "soportes_sugeridos": [
                "Historia clínica con diagnóstico CIE-10 y plan de manejo",
                "Epicrisis si hubo hospitalización",
                "Notas médicas de evolución",
            ],
            "puede_procesar_ia": False,
        }

    # Regla 4-bis: facturación (FA*) — directiva mayo 2026: el coordinador
    # marca facturación como concepto que SIEMPRE requiere revisión manual
    # del gestor (CUFE, FEV, contracuentas), aunque haya texto suficiente.
    # La IA puede generar borrador pero NO debe auto-enviarse.
    if pref == "FA" and len(pdf) < 500:
        return {
            "requiere": True,
            "motivo": (
                "Código FA (Facturación): requiere validación manual de "
                "FEV, CUFE, contracuentas o numeración consecutiva. La "
                "IA puede asistir pero el gestor debe verificar el "
                "documento original."
            ),
            "soportes_sugeridos": [
                "Factura electrónica de venta (FEV) en PDF",
                "Constancia DIAN si aplica (Res. 042/2020)",
                "Notas crédito o débito relacionadas si existen",
            ],
            "puede_procesar_ia": False,
        }

    # Regla 5: valor alto INCONDICIONAL — directiva mayo 2026 del
    # coordinador: glosas de valor objetado superior a $2M SIEMPRE pasan
    # a verificación manual del gestor, aunque su concepto sea
    # auto-respondible (TA/CO). La IA puede preparar borrador en otra
    # ruta, pero el detector las marca como REQUIERE_SOPORTES para que el
    # gestor confirme el caso antes de radicar respuesta.
    if valor_objetado >= 2_000_000:
        return {
            "requiere": True,
            "motivo": (
                f"Glosa de alta cuantía (${valor_objetado:,.0f}, >$2M) — "
                "regla del coordinador: requiere verificación manual del "
                "gestor con expediente completo antes de radicar "
                "respuesta a la EPS."
            ),
            "soportes_sugeridos": [
                "Expediente completo del paciente",
                "Factura electrónica de la atención",
                "Soportes específicos según tipo de glosa",
                "Verificación por parte del gestor antes de enviar",
            ],
            "puede_procesar_ia": False,
        }

    # Caso default: información suficiente, puede procesarse con IA
    return {
        "requiere": False,
        "motivo": "Información suficiente para análisis automático",
        "soportes_sugeridos": [],
        "puede_procesar_ia": True,
    }


def mensaje_para_dictamen(evaluacion: dict, codigo_glosa: str = "") -> str:
    """Genera un dictamen-placeholder cuando la glosa requiere soportes.

    Este texto se guarda en el campo `dictamen` para que cuando el
    gestor abra la glosa, vea inmediatamente qué soportes faltan.
    """
    if not evaluacion or not evaluacion.get("requiere"):
        return ""
    motivo = evaluacion.get("motivo", "")
    soportes = evaluacion.get("soportes_sugeridos", [])
    partes = [
        "📄 GLOSA REQUIERE SOPORTES — pendiente de análisis con IA",
        "",
        f"Código: {codigo_glosa or '—'}",
        f"Motivo: {motivo}",
        "",
    ]
    if soportes:
        partes.append("Soportes que el gestor debe aportar:")
        for s in soportes:
            partes.append(f"  • {s}")
        partes.append("")
    partes.append(
        "👉 Acción del gestor: abrí esta glosa, adjuntá los soportes "
        "PDF arriba indicados y volvé a darle 'Re-analizar con IA' "
        "para generar el dictamen completo."
    )
    return "\n".join(partes)
