"""La glosa de tarifa de FOMAG que no dice qué valor reconoce: el escrito lo arma el motor.

POR QUÉ (27-11-2026, FOMAG HUS0000580849). FOMAG glosó con TA0201 la consulta 890282H
($ 117.300): «El valor del servicio radicado 890282 con un valor de 117300 no
corresponde con el acuerdo de voluntades 79206». No dijo qué valor reconoce ni con qué
cuenta. La IA escribió entonces que lo facturado «corresponde exactamente» al Acta 012
con un descuento del 15 %, y en el mismo escrito citó el −20 % del Acta. También habló
de un documento que nadie pidió. Pero los $ 117.300 son la tarifa propia del HUS, y si
FOMAG paga el −15 % o el −20 % sigue sin decidirse (P-44). Ninguna de esas cuentas se
puede afirmar. Yesid, ese día: «la idea es que todos estos arreglos por entidad queden
grabados en un buen pr donde se corrija todo».

QUÉ ESCRIBE. El texto que pasó los frenos de «Corregir a mano» el 27-11. Defiende todo
lo objetado (MG-25) sin afirmar ninguna tarifa:
- la causal es por diferencia con el valor pactado, y la entidad objeta sin decir qué
  valor reconoce, con qué tarifa o cláusula, ni con qué cuenta;
- si objeta el 100 %, una glosa por diferencia de tarifa recae sobre la diferencia, no
  sobre el valor total de un servicio que se prestó;
- pide el desglose, el levantamiento y, en su defecto, la mesa de conciliación (G-56:
  si no aparece el dato que defiende, el escrito pide la mesa).

CUÁNDO. Lo decide `glosa_service`: FOMAG, una sola causal TA, en modo defender, ni
ratificada ni extemporánea. Aquí, además, la glosa tiene que traer su servicio (CUPS)
y la frase de FOMAG «no corresponde con el acuerdo de voluntades», y no puede decir
qué valor reconoce. Si falta algo, devuelve None y escribe la IA, con el freno del
−X % (P-44, `frenos_del_escrito.descuento_de_fomag_que_afirma`).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

#: La frase con que FOMAG glosa la tarifa sin decir el valor (Horus, 27-11-2026).
_NO_CORRESPONDE = re.compile(
    r"NO\s+CORRESPONDE\s+(?:CON|AL?)\s+(?:EL\s+)?ACUERDO\s+DE\s+VOLUNTADES"
)
_ACUERDO = re.compile(r"ACUERDO\s+DE\s+VOLUNTADES\s*(?:N[O°º]?\.?\s*)?(\d{3,})")
_CUPS = re.compile(r"\bCUPS\s+([0-9]{6})([A-Z]{0,2})\b")
_CON_UN_VALOR = re.compile(r"CON\s+UN\s+VALOR\s+DE\s+\$?\s*([0-9][0-9.,]*)")
#: Si la glosa dice qué valor reconoce, paga o pactó, no es este caso: escribe la IA.
_DICE_LO_QUE_RECONOCE = re.compile(
    r"RECONOC|VALOR\s+(?:A\s+)?PAGAR|SE\s+PAGA|VALOR\s+(?:UNITARIO\s+)?CONTRATAD|"
    r"VALOR\s+PACTAD|TARIFA\s+(?:CONTRATADA|PACTADA)|EQUIVALENTE\s+A|SOAT\s*[-−–]|"
    r"DIFERENCIA\s+DE\s+\$"
)


def _mayusculas(texto: Optional[str]) -> str:
    s = unicodedata.normalize("NFKD", str(texto or "").upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def _pesos(texto: str) -> Optional[int]:
    """La plata con el lector del motor (`app.utils.moneda`). None si no hay cifra."""
    from app.utils.moneda import parse_valor_cop

    valor = parse_valor_cop(texto)
    return int(round(valor)) if valor else None


def _plata(valor: int) -> str:
    """«$ 117.300», como el papel (`dictamen_pdf.formatear_cop`)."""
    from app.services.dictamen_pdf import formatear_cop

    return formatear_cop(valor)


def _descripcion(texto_glosa: str, cups: str) -> str:
    """La descripción que la pantalla pone después de «CUPS <código> - »."""
    m = re.search(rf"CUPS\s+{re.escape(cups)}\s*-\s*([^-]{{6,160}}?)\s*-\s", texto_glosa, re.I)
    return " ".join(m.group(1).split()).upper() if m else ""


def escrito(
    texto_glosa: Optional[str],
    *,
    codigo: str,
    entidad: str,
    valor_objetado: str,
    factura: str = "",
) -> Optional[dict[str, str]]:
    """El argumento y los renglones del papel (servicio, normas), o None si no es el caso."""
    original = str(texto_glosa or "")
    t = _mayusculas(original)
    cod = re.sub(r"[^A-Z0-9]", "", (codigo or "").upper())
    if not t or not cod.startswith("TA") or "LA MISMA GLOSA EN" in t:
        return None
    if not _NO_CORRESPONDE.search(t):
        return None
    # La observación de la entidad: después de «Valor objetado: …». Ahí no puede decir
    # qué reconoce; el nombre oficial de la causal sí puede decir «valores pactados».
    observacion = t.split("VALOR OBJETADO:", 1)[-1]
    if _DICE_LO_QUE_RECONOCE.search(observacion):
        return None
    m_cups = _CUPS.search(t)
    objetado = _pesos(str(valor_objetado or ""))
    if not m_cups or not objetado:
        return None
    cups, sufijo = m_cups.group(1), m_cups.group(2)
    servicio = _descripcion(original, cups + sufijo)
    if not servicio:
        return None
    m_valor = _CON_UN_VALOR.search(observacion)
    facturado = _pesos(m_valor.group(1)) if m_valor else None
    m_acuerdo = _ACUERDO.search(t)
    acuerdo = (
        f"EL ACUERDO DE VOLUNTADES {m_acuerdo.group(1)}"
        if m_acuerdo
        else "EL ACUERDO DE VOLUNTADES"
    )

    valor = _plata(objetado)
    quien = (entidad or "LA ENTIDAD").strip().upper()
    de_la_factura = f" A LA FACTURA {factura.strip().upper()}" if (factura or "").strip() else ""
    codigos = f"CUPS {cups}" + (f"; CÓDIGO PROPIO DEL HUS {cups}{sufijo}" if sufijo else "")
    por_cuanto = f", POR {_plata(facturado)}," if facturado else ""
    if facturado and facturado == objetado:
        objeta = "LA ENTIDAD OBJETA EL 100 % DEL SERVICIO"
        total = (
            " EL SERVICIO SE PRESTÓ Y LA ENTIDAD NO LO CUESTIONA: UNA GLOSA POR DIFERENCIA DE "
            "TARIFA RECAE SOBRE LA DIFERENCIA, NO SOBRE EL VALOR TOTAL DEL SERVICIO PRESTADO."
        )
    else:
        objeta = f"LA ENTIDAD OBJETA {valor}"
        total = ""
    argumento = (
        f"ESE HUS NO ACEPTA LA GLOSA {cod} INTERPUESTA POR {quien}{de_la_factura}, POR VALOR "
        f"OBJETADO DE {valor}, RESPECTO DEL SERVICIO {servicio} ({codigos}).\n\n"
        f"LA ENTIDAD OBSERVA QUE EL VALOR DEL SERVICIO {cups}{por_cuanto} NO CORRESPONDE CON "
        f"{acuerdo}. LA CAUSAL {cod} ES POR DIFERENCIA ENTRE EL VALOR COBRADO Y EL PACTADO; "
        f"SIN EMBARGO, {objeta} SIN INDICAR EL VALOR QUE RECONOCE, NI LA TARIFA O LA "
        "CLÁUSULA DEL ACUERDO QUE APLICA, NI LA CUENTA CON QUE LO OBTIENE."
        f"{total}\n\n"
        "EL ACUERDO DE VOLUNTADES OBLIGA A LAS DOS PARTES (CÓDIGO CIVIL, ARTÍCULO 1602) Y SE "
        "EJECUTA DE BUENA FE (CÓDIGO DE COMERCIO, ARTÍCULO 871). POR ESO SE SOLICITA A LA "
        f"ENTIDAD EL DESGLOSE DE LOS {valor} OBJETADOS: EL VALOR QUE RECONOCE, LA TARIFA Y LA "
        "CLÁUSULA DEL ACUERDO EN QUE SE APOYA, Y LA DIFERENCIA QUE OBJETA.\n\n"
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y, EN SU DEFECTO, LA MESA DE CONCILIACIÓN "
        "ENTRE LAS PARTES PARA REVISAR EL VALOR DEL SERVICIO."
    )
    return {
        "argumento": argumento,
        "servicio": f"{servicio} ({codigos})",
        # Separadas con «|», como las de Quemados y la cobertura: el papel las cuenta.
        "normas": "CÓDIGO CIVIL ART. 1602|CÓDIGO DE COMERCIO ART. 871",
    }
