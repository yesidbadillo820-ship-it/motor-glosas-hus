"""Con qué código SOAT liquidó la entidad (P-60, G-73).

09-12-2026. Yesid contestó el informe de decisiones pendientes: «E: de acuerdo con
la propuesta de cada una». P-60 quedó así: «Que lo diga, también en el texto fijo.
Es un dato que sale de la tabla del motor, no de la IA».

Salió de la batería b5dd0fd1 (14-10-2026, N06). FAMISANAR objetó la incubadora
(CUPS 120B01) y reconoció $ 279.900 por unidad. En la equivalencia del motor, ese
CUPS tiene un código SOAT por nivel: el 38715 (instituciones de primer nivel), el
38725 (segundo) y el 38735 (tercero). $ 279.900 es el 38715 con el −5 % del
contrato de FAMISANAR. El hospital es de tercer y cuarto nivel (lo dice el propio
hospital, 29-10-2026): le corresponde el 38735.

Lo que hace este módulo: con la equivalencia CUPS → SOAT, la tabla SOAT del año y
el porcentaje del contrato, busca cuál de esos códigos da exactamente lo que la
entidad reconoció. Solo se dice algo cuando:
- el CUPS tiene códigos SOAT que se distinguen por el nivel de la institución, y
  uno de ellos es el de tercer nivel;
- la entidad reconoció una cifra, y la de UN solo código cuadra con ella (a la
  centena, que es como se redondea la tarifa);
- ese código no es el de tercer nivel.
Si no, no se dice nada: sin la cuenta exacta no se afirma qué código usó.

No reescribe el escrito (no es una red). Da una frase hecha que la IA recibe como
dato y que el texto fijo de tarifa pega tal cual.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: El nivel, como lo imprime la Circular en el título de la tabla
#: («INCUBADORA - INSTITUCIONES DE PRIMER NIVEL»).
_RE_NIVEL = re.compile(r"\b(PRIMER|SEGUNDO|TERCER)\s+NIVEL\b")
#: El del hospital: «LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER ES UNA INSTITUCIÓN
#: DE TERCER Y CUARTO NIVEL DE COMPLEJIDAD» (lo dice el hospital, 29-10-2026). En la
#: Circular el más alto es el tercero.
NIVEL_DEL_HOSPITAL = "TERCER"
#: Lo que se tolera por unidad: la tarifa va a la centena.
_TOLERANCIA_POR_UNIDAD = 100


@dataclass(frozen=True)
class CodigoDeLaEntidad:
    """Lo que el motor halló: el código que cuadra con lo reconocido y el que corresponde."""

    cups: str
    anio: int
    descripcion: str
    codigo_entidad: str
    seccion_entidad: str
    valor_entidad: int  # por unidad, con el porcentaje del contrato si lo hay
    codigo_hospital: str
    seccion_hospital: str
    valor_hospital: int  # por unidad, con el mismo porcentaje
    porcentaje: float | None  # −5.0 con un contrato «SOAT −5 %»; None: SOAT pleno
    reconocido_por_unidad: int


def _nivel(seccion: str) -> str:
    m = _RE_NIVEL.search((seccion or "").upper())
    return m.group(1) if m else ""


def _candidatos(cups: str, anio: int) -> list[dict]:
    """Los códigos SOAT del CUPS con su nivel y su valor del año. Vacío si no aplica."""
    from app.services.cups_soat_service import homologar_cups_a_soat
    from app.services.tarifas_oficiales import (
        equivalencia_soat_descartada,
        es_atencion_integral,
        seccion_soat_2026,
        tarifas_soat_por_anio,
    )

    tabla = tarifas_soat_por_anio(int(anio))
    if not tabla:
        return []
    vistos: dict[str, dict] = {}
    for fila in homologar_cups_a_soat(cups) or []:
        codigo = str(fila.get("soat") or "").strip().upper()
        if not codigo or codigo in vistos:
            continue
        if str(fila.get("clase") or "").strip().upper() != "PUNTOS":
            continue
        if equivalencia_soat_descartada(cups, codigo) or es_atencion_integral(codigo):
            continue
        datos = tabla.get(codigo)
        if not datos:
            continue
        _uvb, pesos, descripcion, _norma = datos
        if not pesos or pesos <= 0:
            continue
        seccion = seccion_soat_2026(codigo)
        nivel = _nivel(seccion)
        if not nivel:
            continue
        vistos[codigo] = {
            "codigo": codigo,
            "pesos": int(pesos),
            "descripcion": str(descripcion or "").strip(),
            "seccion": seccion.strip().upper(),
            "nivel": nivel,
        }
    candidatos = list(vistos.values())
    # Solo si se distinguen por el nivel: dos o más niveles, y uno es el del hospital.
    niveles = {c["nivel"] for c in candidatos}
    if len(niveles) < 2 or NIVEL_DEL_HOSPITAL not in niveles:
        return []
    return candidatos


def el_codigo_que_uso_la_entidad(
    cups: str | None,
    anio: int | None,
    reconocido_por_unidad: float | int | None,
    porcentaje: float | None = None,
) -> CodigoDeLaEntidad | None:
    """El código SOAT con que liquidó la entidad, si la cuenta lo dice sin dudas, o None.

    `reconocido_por_unidad`: lo que la entidad reconoce por una unidad.
    `porcentaje`: el del contrato sobre el SOAT (−5 para «SOAT −5 %»); None, SOAT pleno.
    """
    cups = str(cups or "").strip().upper()
    try:
        reconocido = int(round(float(reconocido_por_unidad or 0)))
    except (TypeError, ValueError):
        return None
    if not cups or not anio or reconocido <= 0:
        return None
    try:
        candidatos = _candidatos(cups, int(anio))
    except Exception:  # noqa: BLE001 — sin la tabla no se afirma nada
        return None
    if not candidatos:
        return None
    from app.services.uvb import aplicar_porcentaje

    def _valor(c: dict) -> int:
        return aplicar_porcentaje(c["pesos"], porcentaje) if porcentaje else c["pesos"]

    cuadran = [c for c in candidatos if abs(_valor(c) - reconocido) <= _TOLERANCIA_POR_UNIDAD]
    if len(cuadran) != 1:
        return None
    entidad = cuadran[0]
    if entidad["nivel"] == NIVEL_DEL_HOSPITAL:
        return None
    del_hospital = [c for c in candidatos if c["nivel"] == NIVEL_DEL_HOSPITAL]
    if len(del_hospital) != 1:
        return None
    hospital = del_hospital[0]
    return CodigoDeLaEntidad(
        cups=cups,
        anio=int(anio),
        descripcion=entidad["descripcion"] or hospital["descripcion"],
        codigo_entidad=entidad["codigo"],
        seccion_entidad=entidad["seccion"],
        valor_entidad=_valor(entidad),
        codigo_hospital=hospital["codigo"],
        seccion_hospital=hospital["seccion"],
        valor_hospital=_valor(hospital),
        porcentaje=porcentaje,
        reconocido_por_unidad=reconocido,
    )


def _porcentaje_del_contrato(eps: str, dia) -> float | None:
    """El porcentaje del contrato que regía ese día sobre el SOAT (−5 para «SOAT −5 %»),
    según la malla. None sin contrato, o si el contrato no es «SOAT ± X %»."""
    from app.services import malla_contractual as malla

    vig = malla.vigente(eps or "", dia)
    if vig is None or not vig.factor or not str(vig.base or "").upper().startswith("SOAT"):
        return None
    return round((float(vig.factor) - 1.0) * 100.0, 2)


def para_el_analisis(
    info_tarifa: dict | None, cups: str | None, eps: str, fecha
) -> CodigoDeLaEntidad | None:
    """Lo que necesita «Analizar»: lo reconocido por unidad (de `info_tarifa`), el
    año de la fecha del servicio y el porcentaje del contrato que regía ese día.

    `info_tarifa` es el del motor (`_con_las_unidades`): `valor_reconocido`,
    `reconocido_es_unitario` y `unidades`. Con varias unidades y lo reconocido en
    total, se divide; sin el número de unidades, se toma como de una.
    """
    if not isinstance(info_tarifa, dict) or not cups or fecha is None:
        return None
    from datetime import date, datetime

    if isinstance(fecha, datetime):
        fecha = fecha.date()
    if not isinstance(fecha, date):
        return None
    try:
        reconocido = float(info_tarifa.get("valor_reconocido") or 0)
        unidades = int(info_tarifa.get("unidades") or 0)
    except (TypeError, ValueError):
        return None
    if reconocido <= 0:
        return None
    if not info_tarifa.get("reconocido_es_unitario") and unidades > 1:
        reconocido = reconocido / unidades
    return el_codigo_que_uso_la_entidad(
        cups, fecha.year, reconocido, _porcentaje_del_contrato(eps, fecha)
    )


def _pesos(valor: int) -> str:
    return "$ " + f"{int(valor):,}".replace(",", ".")


def _con_el_porcentaje(c: CodigoDeLaEntidad) -> str:
    if not c.porcentaje:
        return ""
    signo = "−" if c.porcentaje < 0 else "+"
    cifra = f"{abs(c.porcentaje):g}".replace(".", ",")
    return f", CON EL {signo}{cifra} % DEL CONTRATO"


def frase_para_el_escrito(c: CodigoDeLaEntidad) -> str:
    """La frase que va en el escrito, armada con los datos de la tabla del motor."""
    descripcion = c.descripcion.upper()
    return (
        f"LA ENTIDAD LIQUIDÓ EL SERVICIO CON EL CÓDIGO SOAT {c.codigo_entidad} "
        f"({descripcion}, {c.seccion_entidad}): LOS {_pesos(c.reconocido_por_unidad)} POR "
        f"UNIDAD QUE RECONOCE SON LA TARIFA DE ESE CÓDIGO EN {c.anio}{_con_el_porcentaje(c)}. "
        "LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER ES UNA INSTITUCIÓN DE TERCER Y "
        "CUARTO NIVEL DE COMPLEJIDAD, Y EL CÓDIGO QUE LE CORRESPONDE AL SERVICIO ES EL "
        f"{c.codigo_hospital} ({c.seccion_hospital})."
    )


def dato_para_la_ia(c: CodigoDeLaEntidad) -> str:
    """El bloque del prompt: el dato y la frase que la IA copia tal cual."""
    return (
        "\n[DATO DEL MOTOR — CON QUÉ CÓDIGO SOAT LIQUIDÓ LA ENTIDAD (P-60)]\n"
        "  Sale de la tabla SOAT del motor, no de tu criterio. Copia esta frase TAL CUAL\n"
        "  en el párrafo de la tarifa, sin cambiar códigos ni cifras:\n"
        f"  «{frase_para_el_escrito(c)}»\n"
    )


def el_escrito_lo_dice(escrito: str, c: CodigoDeLaEntidad) -> bool:
    """¿El escrito nombra los dos códigos (el de la entidad y el que corresponde)?"""
    texto = escrito or ""
    return c.codigo_entidad in texto and c.codigo_hospital in texto
