"""Una entidad sin contrato que reconoce el SOAT en UVB: la cuenta, y el gestor decide.

24-11-2026 — decisión de Yesid, con la conciliación de UISALUD de la factura
HUS0000550157 (con UISALUD no hay contrato). UISALUD glosó con la causal SO4201
y reconoció el SOAT 2026 en UVB: «SE RECONOCEN TARIFAS SOAT EXPRESADAS EN UVB,
CONFORME A LA NORMATIVIDAD VIGENTE (CIRCULAR 047 DE 2025) PARA LOS CASOS EN LOS
QUE NO EXISTE RELACIÓN CONTRACTUAL… VR FACTURADO $114.900 VR A RECONOCER $90.000
VR GLOSA $24.900». El hospital había facturado el SOAT en salarios mínimos,
cerca de 27,6 % por encima, y la respuesta del motor defendió lo facturado como
«SOAT PLENO» de la Circular 047.

La norma, leída en el normograma de la Supersalud: Decreto 887 de 2001, art. 1
(hoy Decreto 780 de 2016, art. 2.5.3.6.1). El SOAT es obligatorio «también en la
atención inicial de urgencias de otra naturaleza, si no hay acuerdo entre las
partes». La Circular 047 de 2025 lo repite y manda liquidar en UVB.

A la pregunta, Yesid escogió «Avisar y que decida el gestor (Recomendado)»: «El
motor deja de defender lo facturado como "SOAT pleno de la Circular 047". El
papel trae un aviso con la norma y la cuenta, y el gestor decide si acepta antes
de radicar.»

26-11-2026 — MG-25, P-251. Yesid: «el motor nunca va aceptar nada a menos que sea
como dije las de pertinencia que esas las contestan las doctoras y avances aceptan».
El aviso ya no pide decidir si se acepta la diferencia: el escrito defiende toda la
glosa, sin el «SOAT pleno» que la cuenta contradice, y el auditor revisa con qué se
sustenta lo facturado antes de radicar.

Aquí está la cuenta y el aviso. `glosa_service` decide cuándo se pone: con la
entidad sin contrato (`_entidad_sin_contrato`) y con la fecha cierta del
servicio (del RIPS, P-45), que es la que dice qué tabla y qué UVB rigen. El
motor no sabe si la atención fue la inicial de urgencias: el aviso lo pregunta.
No reescribe nada del escrito (no es una red).
"""

from __future__ import annotations

import re

from app.utils.parsers_glosa import _pesos

#: El título del aviso: el motor lo busca para saber que hay algo por revisar
#: (`marcas_de_bloqueo`), y el papel que se radica lo quita. Hasta el 26-11-2026
#: decía «DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN UVB» (MG-25, P-251).
MARCA = "REVISE CON QUÉ SE SUSTENTA LO FACTURADO FRENTE AL SOAT EN UVB"
MOTIVO = (
    "Falta revisar con qué se sustenta lo facturado frente al SOAT en UVB (entidad sin contrato)"
)

# La glosa liquida con el SOAT: lo nombra, o nombra la UVB.
_HABLA_DEL_SOAT = re.compile(r"\bSOAT\b|\bUVB\b", re.IGNORECASE)

# Las cifras de cada servicio, como las escribe UISALUD: «VR FACTURADO $114.900
# VR A RECONOCER $90.000 VR GLOSA $24.900». La glosa trae varios servicios
# separados por « / ».
_CIFRA = r"\$?\s*(\d[\d.]*)(?:,\d{1,2})?"
_LAS_CIFRAS = re.compile(
    rf"\bVR\.?\s*FACTURADO\s*{_CIFRA}\s*VR\.?\s*A\s*RECONOCER\s*{_CIFRA}"
    rf"(?:\s*VR\.?\s*GLOSA\s*{_CIFRA})?",
    re.IGNORECASE,
)
_ENTRE_SERVICIOS = re.compile(r"\s/\s")

# El escrito que defiende lo facturado con el SOAT. Con la cuenta a la vista
# (lo facturado pasa el SOAT en UVB), eso es darle la razón a la entidad.
_DEFIENDE_CON_EL_SOAT = re.compile(
    r"\bSOAT\s+PLEN[AO]\b|\bMANUAL\s+TARIFARIO\s+SOAT\b"
    r"|\bCIRCULAR\s+(?:EXTERNA\s+)?(?:N[°ºO.]*\s*)?0?47\b",
    re.IGNORECASE,
)


def _entero(cifra: str | None) -> int | None:
    if not cifra:
        return None
    limpio = cifra.replace(".", "")
    return int(limpio) if limpio.isdigit() else None


def lo_que_dice_la_entidad(texto_glosa: str, cups: str) -> dict | None:
    """{facturado, reconoce, glosa} que la entidad escribe para ese código, o None.

    Se toma el tramo de la glosa que nombra el código. Si ningún tramo lo nombra y
    la glosa trae las cifras de un solo servicio, son esas. Si no, None: no se
    adivina de cuál servicio son.
    """
    texto = re.sub(r"\s+", " ", texto_glosa or "")
    codigo = str(cups or "").strip().upper()
    if not texto or not codigo:
        return None
    del_codigo = re.compile(rf"(?<![A-Z0-9]){re.escape(codigo)}(?![A-Z0-9])", re.IGNORECASE)
    for tramo in _ENTRE_SERVICIOS.split(texto):
        if del_codigo.search(tramo):
            m = _LAS_CIFRAS.search(tramo)
            if m:
                return _cifras(m)
    todas = list(_LAS_CIFRAS.finditer(texto))
    return _cifras(todas[0]) if len(todas) == 1 else None


def _cifras(m: "re.Match[str]") -> dict | None:
    facturado, reconoce, glosa = (_entero(g) for g in m.groups())
    if not facturado or reconoce is None:
        return None
    return {"facturado": facturado, "reconoce": reconoce, "glosa": glosa}


def la_cuenta(cups: str, anio: int | None, texto_glosa: str) -> dict | None:
    """La cuenta del SOAT de ese código contra lo facturado, o None si no aplica.

    Aplica si la glosa habla del SOAT o de la UVB, el código tiene un solo código
    SOAT con tarifa en la tabla del año (`base_soat_de_un_cups`), la entidad
    escribe lo facturado y lo que reconoce, y lo facturado pasa el SOAT en más de
    $100 (una centena puede ser redondeo).
    """
    if not cups or not anio or not _HABLA_DEL_SOAT.search(texto_glosa or ""):
        return None
    from app.services.tarifas_oficiales import base_soat_de_un_cups
    from app.services.uvb import valor_uvb_vigente

    base = base_soat_de_un_cups(cups, int(anio))
    if not base or not base.get("valor_pleno"):
        return None
    cifras = lo_que_dice_la_entidad(texto_glosa, cups)
    if not cifras:
        return None
    soat = int(base["valor_pleno"])
    if cifras["facturado"] <= soat + 100:
        return None
    return {
        **base,
        **cifras,
        "cups": str(cups).strip().upper(),
        "uvb_valor": valor_uvb_vigente(int(anio)),
        "diferencia": cifras["facturado"] - soat,
    }


def defiende_con_el_soat(argumento: str) -> bool:
    """¿El escrito defiende lo facturado con el SOAT pleno, el manual o la Circular 047?"""
    return bool(_DEFIENDE_CON_EL_SOAT.search(argumento or ""))


def _la_cuenta_en_palabras(c: dict) -> str:
    soat = _pesos(c["valor_pleno"])
    uvb = str(c.get("uvb") or "").replace(".", ",")
    if c.get("anio") == 2026 and c.get("uvb"):
        base = f"{uvb} UVB × {_pesos(c['uvb_valor'])} = {soat}"
    else:
        base = f"{soat}, según la {c.get('fuente') or 'tabla del año'}"
    return (
        f"código {c['cups']}, SOAT {c['codigo_soat']} ({c.get('descripcion') or 'sin nombre'}): "
        f"{base}"
    )


def para_la_ia(c: dict) -> tuple[str, str]:
    """(mensaje, sugerencia) del segundo intento cuando el escrito defiende lo
    facturado con el SOAT y la cuenta dice que lo facturado lo pasa."""
    mensaje = (
        f"El motor no le conoce contrato a esta entidad y ella reconoce el SOAT en UVB. "
        f"La cuenta del {_la_cuenta_en_palabras(c)}. Se facturaron {_pesos(c['facturado'])}: "
        f"la diferencia es {_pesos(c['diferencia'])}. El escrito defiende lo facturado con el "
        "SOAT pleno, el manual tarifario SOAT o la Circular 047, y la cuenta dice lo contrario."
    )
    sugerencia = (
        "No digas que lo facturado corresponde al SOAT pleno, al manual tarifario SOAT ni a "
        "la Circular 047: la cuenta dice lo contrario. Defiende toda la glosa sin esos "
        "argumentos, porque el hospital no acepta nada: señala lo que la cuenta no cubre, si "
        "lo hay (por ejemplo, un error de cuenta de la entidad), y pide la mesa de "
        "conciliación."
    )
    return mensaje, sugerencia


def aviso(c: dict, el_escrito_lo_defiende: bool = False) -> str:
    """El recuadro para el gestor (no se radica): la norma, la cuenta y lo que decide."""
    from html import escape

    reconoce = c["reconoce"]
    soat = int(c["valor_pleno"])
    if reconoce == soat:
        lo_de_la_entidad = f"La entidad reconoce {_pesos(reconoce)}, que es el SOAT."
    else:
        cuanto = _pesos(abs(soat - reconoce))
        lado = "menos" if reconoce < soat else "más"
        lo_de_la_entidad = (
            f"La entidad reconoce {_pesos(reconoce)}: {cuanto} {lado} que el SOAT, y eso no "
            "sale de la norma."
        )
    insiste = (
        " El escrito todavía defiende lo facturado con el SOAT pleno: eso no puede quedar, "
        "porque la cuenta dice lo contrario."
        if el_escrito_lo_defiende
        else ""
    )
    return (
        '<div style="background:#fef3c7;border-left:4px solid #d97706;padding:16px;'
        'margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#92400e;margin:0 0 8px 0;">{MARCA}</h4>'
        '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
        "El motor no le conoce contrato a esta entidad, y ella reconoce el SOAT en UVB. "
        "El SOAT es obligatorio en el accidente de tránsito y en los eventos catastróficos, "
        "«y también en la atención inicial de urgencias de otra naturaleza, si no hay "
        "acuerdo entre las partes» (Decreto 887 de 2001, art. 1, hoy art. 2.5.3.6.1 del "
        "Decreto 780 de 2016). Para 2026 rige la Circular Externa 047 de 2025.<br>"
        f"<b>La cuenta:</b> {escape(_la_cuenta_en_palabras(c))}. Se facturaron "
        f"{_pesos(c['facturado'])}: la diferencia es <b>{_pesos(c['diferencia'])}</b>. "
        f"{escape(lo_de_la_entidad)}<br>"
        "<b>El escrito defiende toda la glosa: desde el motor no se acepta nada (MG-25).</b> "
        "Antes de radicar, revise con qué se sustenta lo facturado; si no hay con qué, el "
        "escrito pide la mesa de conciliación. Si la atención no fue ninguno de esos casos, "
        "el SOAT no es obligatorio: es solo de referencia."
        f"{escape(insiste)}</p></div>"
    )
