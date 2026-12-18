"""El verificador del borrador: lo que impide liberarlo y lo que hay que mirar (17-12-2026,
Fase 3 del agente; sección 12 del prompt maestro).

Corre sobre el borrador que dejó el re-análisis en la fila, antes de guardarlo, con lo que
ya dijeron las herramientas (la calificación del motor y las citas) y unas reglas fijas,
sin IA. Separa dos cosas:

- **Bloqueos**: el borrador no se puede liberar como está. Se guarda igual en la bandeja de
  aprobación (la persona lo corrige con «Corregir a mano»), pero el resultado dice
  `borrador_listo = False`, la nota dice «NO LIBERAR TODAVÍA» y cada bloqueo va en lo que
  falta. Son: la calificación NO LISTO del motor, un artículo citado que no existe, el valor
  objetado mal dicho y un borrador que acepta plata (MG-25).
- **Advertencias**: se miran antes de liberar, pero no impiden hacerlo: cifras que no salen
  de la glosa, un número de documento o de teléfono en el escrito, y, en las causales que
  se prueban con la historia, un escrito que no cita ningún soporte con su página.

Lo propuso Claude: no hay reparaciones automáticas (otra llamada a la IA para corregir).
Cuestan plata en cada glosa y ese gasto lo decide Yesid (mandamientos 4 y 9); mientras
tanto, el borrador con bloqueos queda para que la persona lo corrija.
"""

from __future__ import annotations

import math
import re
from typing import Any, Optional

from app.services.agente.modelos import FacturaLeida, GlosaLeida

_CIFRA = re.compile(r"\$\s*(\d{1,3}(?:[.,]\d{3})+|\d+)(?:,\d{1,2})?")
_VALOR_OBJETADO = re.compile(
    r"(?:valor\s+(?:objetado|glosado)|glosa(?:do)?\s+por\s+(?:un\s+)?(?:valor\s+de\s+)?)"
    r"\s*(?:de\s+|es\s+de\s+|:\s*)?\$\s*(\d{1,3}(?:[.,]\d{3})+|\d+)",
    re.IGNORECASE,
)
_DOCUMENTO = re.compile(
    r"\b(?:C\.?\s?C\.?|c[ée]dula(?:\s+de\s+ciudadan[íi]a)?|T\.?\s?I\.?)\s*(?:No\.?|N[°º]\.?)?"
    r"\s*\d[\d.]{6,12}\b",
    re.IGNORECASE,
)
_TELEFONO = re.compile(r"\b3\d{2}[\s-]?\d{3}[\s-]?\d{4}\b")


def _texto(html: Optional[str]) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _pesos(numero: str) -> float:
    return float(re.sub(r"[.,]", "", numero))


def _conocidos(glosa: GlosaLeida, factura: Optional[FacturaLeida], extra: list) -> set[int]:
    """Los pesos enteros que el escrito puede nombrar sin inventar.

    Con centavos valen las dos formas en que el motor escribe la plata: truncada
    («$1.234.567», `dictamen_directo._formato_pesos`) y redondeada («$ 1.234.568»,
    `copy_calido._pesos`). Del escrito solo se lee la parte entera (`_CIFRA`)."""
    valores = [glosa.valor_objetado, glosa.valor_aceptado]
    if factura is not None:
        valores += [c.valor_objetado for c in factura.conceptos]
        valores += [factura.total_objetado_conceptos, factura.valor_factura or 0]
    valores += [v for v in extra if isinstance(v, (int, float))]
    enteros: set[int] = set()
    for v in valores:
        if v:
            enteros.update({math.floor(float(v)), math.ceil(float(v))})
    return enteros


def verificar(
    *,
    borrador: dict[str, Any],
    glosa: GlosaLeida,
    factura: Optional[FacturaLeida],
    validacion: Optional[dict[str, Any]],
    citas_inventadas: Optional[list[dict]] = None,
    valores_conocidos: Optional[list] = None,
) -> dict[str, list[str]]:
    """{"bloqueos": [...], "advertencias": [...]}, en frases para Cartera."""
    from app.services.catalogo_glosas import FAMILIAS_SIN_PRUEBA_CLINICA

    texto = _texto(borrador.get("dictamen"))
    v = validacion or {}
    bloqueos: list[str] = []
    advertencias: list[str] = []

    if v.get("veredicto") == "NO_LISTO":
        textos = [str(t) for t in (v.get("motivos_texto") or []) if t]
        if textos:
            bloqueos.append(
                f"El motor calificó el borrador NO LISTO: {'; '.join(textos)}. Corríjalo en "
                "«Corregir a mano»; si el escrito está bien así, use «Aprobar igual»."
            )
        else:
            bloqueos.append(
                f"El motor calificó el borrador NO LISTO ({v.get('motivos', 0)} motivo(s)): "
                "corrija lo que dice la ficha antes de liberarlo."
            )
    for cita in citas_inventadas or []:
        bloqueos.append(
            f"Cita el artículo {cita.get('articulo')} de {cita.get('norma')}, que no existe."
        )
    aceptado = float(borrador.get("valor_aceptado") or 0)
    if aceptado > float(glosa.valor_aceptado or 0) + 0.5:
        bloqueos.append(
            "El borrador acepta plata; el agente no acepta nada (MG-25): lo aceptado se dejó "
            "como estaba. Si hay que aceptar, lo decide usted."
        )
    for m in _VALOR_OBJETADO.finditer(texto):
        dicho = _pesos(m.group(1))
        validos = _conocidos(glosa, factura, [])
        if validos and round(dicho) not in validos:
            bloqueos.append(
                f"El borrador dice que lo objetado es $ {m.group(1)}, y la glosa dice "
                f"$ {glosa.valor_objetado:,.0f}".replace(",", ".")
                + "."
            )
            break

    conocidos = _conocidos(glosa, factura, list(valores_conocidos or []))
    raras = sorted(
        {m.group(1) for m in _CIFRA.finditer(texto) if round(_pesos(m.group(1))) not in conocidos}
    )
    if conocidos and raras:
        advertencias.append(
            "Cifras que no salen de la glosa ni de sus conceptos: "
            + ", ".join(f"$ {r}" for r in raras[:5])
            + ". Verifíquelas."
        )
    if _DOCUMENTO.search(texto) or _TELEFONO.search(texto):
        advertencias.append(
            "El escrito trae un número de documento o de teléfono: verifique que haga falta."
        )
    citas = [c for c in v.get("citas") or [] if c.get("hallado")]
    if glosa.familia and glosa.familia not in FAMILIAS_SIN_PRUEBA_CLINICA and not citas:
        advertencias.append(
            "El escrito no cita con su página ningún soporte hallado, y esta causal se prueba "
            "con la historia clínica."
        )
    return {"bloqueos": bloqueos, "advertencias": advertencias}


def revisar_ahora(db, glosa, usuario, *, con_motivos: bool = False) -> dict[str, list[str]]:
    """El verificador sobre lo que la glosa tiene guardado ahora (Fase 4).

    Lo corre la aprobación: entre el trabajo y el clic la persona pudo corregir el escrito
    a mano, y se aprueba lo que hay, no lo que había. Usa las mismas lecturas del trabajo
    (la glosa, sus conceptos, la calificación del motor y las citas), sin IA y sin guardar
    nada. Lo aceptado que está guardado no frena: si cambió, lo cambió una persona."""
    from app.services import veredicto_guardado
    from app.services.agente import fuentes, herramientas

    ctx = herramientas.Contexto(db=db, glosa=glosa, usuario=usuario)
    validacion = herramientas.validar_dictamen(ctx)
    if con_motivos and validacion.get("veredicto") == "NO_LISTO":
        # 18-12-2026: la ventana dice cuál es el motivo, no solo cuántos. Solo en lo que
        # se ve y no se guarda (la aprobación); el trabajo guarda la cuenta (A4).
        validacion = {
            **validacion,
            "motivos_texto": herramientas._motivos_en_palabras(
                (veredicto_guardado.leer(glosa) or {}).get("motivos"),
                getattr(glosa, "paciente", None),
            ),
        }
    return verificar(
        borrador={"dictamen": glosa.dictamen, "valor_aceptado": glosa.valor_aceptado},
        glosa=herramientas.leer_glosa(ctx),
        factura=herramientas.leer_factura(ctx),
        validacion=validacion,
        citas_inventadas=fuentes.verificar_citas(ctx).get("no_existen") or [],
    )
