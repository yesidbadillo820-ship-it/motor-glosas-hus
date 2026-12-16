"""La prestación «no contratada» que se atendió por urgencias: el escrito lo arma el motor.

POR QUÉ EXISTE (16-12-2026, HUS0000585496, SANITAS).

La factura tenía 22 renglones. «Analizar todos» dejó 21 NO LISTO, y hubo que darle a Yesid
los textos para «Corregir a mano». Yesid, ese mismo día: «imaginemos un escenario donde tenga
que responder 1000 glosas y cada glosa traiga de a 10 items por glosas y que el motor me
ponga a corregir a mano, cuanto tiempo me estaria echando».

En las CO2301, SANITAS no alegó que el servicio estuviera fuera del plan de beneficios. Su
«Validacion» decía «PRESTACION NO SE ENCUENTRA CONTRATADA» o «NO EXISTE CONVENIO PARA EL
PRESTADOR INGRESADO», y la IA defendió el plan de beneficios. Esos mensajes los escribe el
sistema de SANITAS: son fijos, y la respuesta también puede serlo.

QUÉ HACE. Cuando la observación es una «Glosa Calculada» de SANITAS cuya validación dice que
no hay contrato o convenio, y el RIPS de la factura trae una atención de urgencias, arma el
escrito con lo que el mapa de defensa del motor dice para ese caso (`mapa_de_defensa`, TA,
«La IPS no tiene contrato»: «Si no lo había y fue atención inicial de urgencias…»):
- la atención inicial de urgencias es obligatoria, «no requiere contrato ni orden previa»
  y la paga «la Entidad Promotora de Salud al cual esté afiliado» (Ley 100 de 1993, art. 168;
  Decreto 780 de 2016, art. 2.5.3.2.2);
- sin acuerdo entre las partes, el manual SOAT es obligatorio en la atención inicial de
  urgencias (Decreto 780 de 2016, art. 2.5.3.6.1).
Las tres normas están cargadas en la biblioteca del motor, con su texto. Las dos frases entre
comillas son del art. 168, tal cual.

Es el texto que se le dio a Yesid el 16-12 para «Corregir a mano», con los datos de cada
renglón; pasó los frenos del motor. Lo jurídico lo valida él (lo propuso Claude).

LO QUE NO HACE.
- No adivina la urgencia. Sin el RIPS, o con un RIPS sin atención de urgencias, no hay
  escrito: escribe la IA, con la objeción ya bien leída (`lo_que_pide_la_entidad`).
- No decide si fue un accidente de tránsito. El código de la causa de la atención del RIPS no
  se pudo comprobar en una fuente oficial, y la Res. 2275 de 2023 ya la derogó la Res. 948
  de 2026. Queda anotado en «Revise», para que el gestor lo confirme antes de radicar.
- No contesta una parte: si un renglón no se lee entero, o no es de cobertura, no hay escrito.
"""

from __future__ import annotations

import re
from typing import Any

#: El tipo del escrito en `glosa_service` (`_el_escrito_fijo`).
TIPO = "CO_SIN_CONTRATO_URGENCIAS"

# Las validaciones de SANITAS que dicen que no hay contrato ni convenio (HUS0000585496).
_SIN_CONTRATO = re.compile(
    r"\bNO\s+SE\s+ENCUENTRA\s+CONTRATAD[AO]\b"
    r"|\bNO\s+EXISTE\s+CONVENIO\b"
    r"|\bNO\s+EST[AÁ]\s+VIGENTE\s+EN\s+EL\s+MODELO\b",
    re.IGNORECASE,
)
#: El recuadro «FUNDAMENTO NORMATIVO»: lo mismo que cita el escrito.
NORMAS = (
    "Ley 100 de 1993, art. 168 (la atención inicial de urgencias no requiere contrato ni "
    "orden previa)",
    "Decreto 780 de 2016, art. 2.5.3.2.2 (la atención inicial de urgencias es obligatoria)",
    "Decreto 780 de 2016, art. 2.5.3.6.1 (sin acuerdo, el manual SOAT es obligatorio en la "
    "atención inicial de urgencias)",
)

# Sin «COMO CONSTA EN EL RIPS…» ni la fecha de la ficha: el freno de soportes pide el folio
# de lo que el escrito dice que consta, y la red clínica toma la fecha por un dato de la
# historia clínica sin respaldo (prueba del motor completo, 16-12). De dónde salió la
# urgencia lo dice la nota de «Revise» (`correccion`).
_ARGUMENTO = (
    "QUE NO HAYA CONTRATO O CONVENIO PARA ESA PRESTACIÓN NO ES CAUSA PARA NO PAGARLA: EL "
    "AFILIADO INGRESÓ POR URGENCIAS. LA "
    "ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS "
    "INSTITUCIONES QUE PRESTEN SERVICIOS DE SALUD, Y «SU PRESTACIÓN NO REQUIERE CONTRATO NI "
    "ORDEN PREVIA»; SU COSTO LO PAGA «LA ENTIDAD PROMOTORA DE SALUD AL CUAL ESTÉ AFILIADO» "
    "(LEY 100 DE 1993, ARTÍCULO 168; DECRETO 780 DE 2016, ARTÍCULO 2.5.3.2.2). Y SIN ACUERDO "
    "ENTRE LAS PARTES LA NORMA FIJA CÓMO SE PAGA: EN LA ATENCIÓN INICIAL DE URGENCIAS EL "
    "MANUAL TARIFARIO SOAT ES DE OBLIGATORIO CUMPLIMIENTO (DECRETO 780 DE 2016, ARTÍCULO "
    "2.5.3.6.1). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


def validacion_sin_contrato(texto_glosa: str) -> str:
    """La «Validacion» de SANITAS que dice que no hay contrato ni convenio, o ""."""
    from app.services.lo_que_pide_la_entidad import (
        observacion_de_la_entidad,
        validacion_de_la_glosa_calculada,
    )

    observacion, _ = observacion_de_la_entidad(texto_glosa or "")
    validacion = validacion_de_la_glosa_calculada(observacion) if observacion else None
    return validacion if validacion and _SIN_CONTRATO.search(validacion) else ""


def le_toca(texto_glosa: str) -> bool:
    """¿La glosa es de las que contesta este escrito, si el RIPS trae la urgencia?"""
    return bool(validacion_sin_contrato(texto_glosa))


def _valor(valor_objetado: Any, renglones: list[dict[str, Any]]) -> str:
    from app.services.dictamen_pdf import formatear_cop
    from app.utils.moneda import parse_valor_cop

    try:
        valor = float(parse_valor_cop(valor_objetado) or 0)
    except Exception:  # noqa: BLE001 — un valor ilegible no se inventa: se suma
        valor = 0.0
    if valor <= 0:
        valor = float(sum(int(r.get("objetado") or 0) for r in renglones))
    return formatear_cop(valor) if valor > 0 else ""


def _lo_objetado(renglones: list[dict[str, Any]]) -> str:
    """El servicio de cada renglón con su código, como lo trae la glosa; los iguales juntos."""
    vistos: dict[tuple[str, str], int] = {}
    for r in renglones:
        clave = (
            str(r.get("descripcion") or "").strip().upper(),
            str(r.get("codigo") or "").strip(),
        )
        vistos[clave] = vistos.get(clave, 0) + 1
    partes = []
    for (descripcion, codigo), veces in vistos.items():
        parte = f"{descripcion} (CÓDIGO {codigo})" if codigo else descripcion
        partes.append(parte + (f", EN {veces} RENGLONES" if veces > 1 else ""))
    return "; ".join(partes)


def _fecha(dato: Any) -> str:
    return dato.strftime("%d-%m-%Y") if hasattr(dato, "strftime") else ""


# «ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S» → «SANITAS». Con los puntos de «S.A.S», la red
# que junta las oraciones partidas tomó «.S ANOTA…» por una oración mutilada y la borró
# (prueba del motor completo, 16-12).
_PREFIJO_DE_EPS = re.compile(r"^\s*(?:LA\s+)?ENTIDAD\s+PROMOTORA\s+DE\s+SALUD\s+", re.IGNORECASE)
_SUFIJO_DE_SOCIEDAD = re.compile(
    r"[\s,]+(?:S\.?\s*A\.?\s*S\.?|S\.?\s*A\.?|E\.?\s*P\.?\s*S\.?|LTDA\.?)\s*$", re.IGNORECASE
)


def nombre_corto(entidad: str) -> str:
    """El nombre de la entidad sin «ENTIDAD PROMOTORA DE SALUD», sin la sociedad y sin
    puntos; «LA ENTIDAD» si no queda nada."""
    nombre = _PREFIJO_DE_EPS.sub("", str(entidad or "").strip().upper())
    anterior = None
    while anterior != nombre:
        anterior, nombre = nombre, _SUFIJO_DE_SOCIEDAD.sub("", nombre).strip()
    nombre = re.sub(r"\s+", " ", nombre.replace(".", " ")).strip()
    return nombre or "LA ENTIDAD"


def escrito(texto_glosa: str, *, entidad: str, valor_objetado: Any, rips: Any) -> dict | None:
    """El escrito de la prestación «no contratada» atendida por urgencias, o None.

    `rips` es lo que el análisis leyó del RIPS de la factura (`FechasAtencion`), o None.
    Devuelve las llaves que `glosa_service` lee de un escrito fijo de cobertura
    (`argumento`, `servicio`, `normas`), con su `tipo` y la nota para «Revise».
    """
    validacion = validacion_sin_contrato(texto_glosa)
    if not validacion or rips is None or not getattr(rips, "urgencias", False):
        return None
    from app.services.factura_de_compra import renglones_de_la_glosa

    renglones = renglones_de_la_glosa(texto_glosa)
    if not renglones or len(renglones) > 40:
        return None
    causales = {str(r.get("causal") or "").upper() for r in renglones}
    if len(causales) != 1 or not next(iter(causales)).startswith("CO"):
        return None
    causal = next(iter(causales))
    valor = _valor(valor_objetado, renglones)
    quien = nombre_corto(entidad)
    lo_objetado = _lo_objetado(renglones)
    argumento = (
        f"ESE HUS NO ACEPTA LA GLOSA {causal}{' POR ' + valor if valor else ''}. EN LA "
        f"VALIDACIÓN DE LA GLOSA CALCULADA SOBRE EL AFILIADO, {quien} ANOTA "
        f"«{validacion.upper()}» PARA {lo_objetado}. {_ARGUMENTO}"
    )
    cuando = _fecha(getattr(rips, "inicio_urgencias", None))
    archivo = str(getattr(rips, "archivo", "") or "el RIPS de la factura")
    return {
        "tipo": TIPO,
        "argumento": argumento,
        "servicio": "; ".join(
            f"{r.get('codigo')} {r.get('descripcion')}".strip() for r in renglones
        ),
        "normas": "|".join(NORMAS),
        "correccion": (
            "El escrito lo armó el motor, sin la IA: "
            f"{quien} anota «{validacion.upper()}», y el RIPS de la factura ({archivo}) trae "
            f"una atención de urgencias{' del ' + cuando if cuando else ''}. Si la atención fue "
            "por un accidente de tránsito, la cuenta va primero al SOAT: confírmelo en la "
            "epicrisis antes de radicar."
        ),
    }
