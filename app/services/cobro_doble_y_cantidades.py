"""El escrito del cobro doble y de la diferencia de cantidades, armado por el motor.

MG-21 (decisión de Yesid del 17-11-2026, en el cuadro de preguntas del chat): «Sí,
que lo arme el motor» y «Sí, una fija» (la oración de normas). Era P-212.

Por qué. Cuando la entidad precisa un cobro doble o una diferencia de cantidades
con sus cifras, el hospital no tiene con qué negarlo sin el registro del servicio
(MG-01, 30-09 y 09-10-2026): el escrito dice que lo va a verificar y lo pondrá a
disposición de la entidad en la mesa de conciliación (hasta el 26-11-2026 decía «y,
si se confirma, reconoce ese valor»: P-251, MG-25), y la recomendación es REVISAR. La IA lo redactaba con
la oración dictada, pero en nueve corridas de la batería «al límite» siguió
escribiendo al lado, cada vez con otras palabras, que la entidad no probó, que la
glosa no tiene fundamento o que el soporte está. Los frenos la mandaban a corregir
y la corrección traía otra frase (novena corrida: otra versión en 11 de 16 casos, y
aun así 9 de 15 escritos mal). Aquí la IA no escribe esa causal: el motor la arma
con lo que ya sabe y nada más.

El escrito, en este orden:
1. el encabezado: código, «DOBLE FACTURACIÓN» o «DIFERENCIA EN CANTIDADES», la
   entidad, el servicio con su CUPS, el valor objetado y la factura;
2. lo que precisa la entidad, copiado de la glosa tal cual, detrás de «LA ENTIDAD
   SEÑALA:» (sin lo que ella alega de la ley, como «SEGÚN EL ARTÍCULO 57…
   CORRESPONDE A LA IPS…»). Va sin comillas: entre comillas, la revisión de citas lo
   toma por la cita de una norma, no lo halla y deja el escrito NO LISTO;
3. la fórmula del 30-09 (`glosa_service.oracion_de_la_formula`);
4. la oración fija de normas (`ORACION_DE_NORMAS`);
5. la petición.

Cuándo (lo aplicó Claude, dentro de lo que decidió Yesid):
- el cobro doble, en una causal de facturación (FA); la diferencia de cantidades, en
  una causal que el Manual Único define como de cantidades (FA0801, FA2301,
  FA5701…). En una glosa de tarifa con la diferencia adentro (L009 a L011 de la
  batería) el escrito tiene que contestar también la tarifa, y lo sigue escribiendo
  la IA, con la oración dictada y los frenos;
- en una defensa, sin «Valor aceptado» y sin texto fijo del auditor (extemporánea,
  ratificada);
- sin soportes leídos. Con el registro a la vista, la IA puede nombrarlo con su
  folio (punto 2 de la regla del caso de MG-01), y escribe ella;
- con el interruptor `COBRO_DOBLE_Y_CANTIDADES_SIN_IA` encendido (lo está si no se
  le pone nada; «0» lo apaga y la IA vuelve a escribir, con sus frenos).
"""

from __future__ import annotations

import os
import re

#: El tipo de texto fijo, para `analizar` (`tipo_glosa`) y el mapa de la acción.
TIPO_DE_TEXTO = "COBRO_DOBLE_O_CANTIDADES"
#: La oración de normas que aprobó Yesid el 17-11-2026 («Sí, una fija»).
ORACION_DE_NORMAS = "LO ANTERIOR, CONFORME AL TRÁMITE DE GLOSAS DE LA RESOLUCIÓN 2284 DE 2023."
PETICION = "POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."

COBRO_DOBLE = "cobro_doble"
CANTIDADES = "cantidades"

# Lo que la entidad alega de la ley no es lo que precisa: «SEGÚN EL ARTÍCULO 57 DE LA
# LEY 1438 DE 2011 CORRESPONDE A LA IPS DEMOSTRAR QUE SON DOS ATENCIONES DISTINTAS».
_RE_LO_QUE_ALEGA_DE_LA_LEY = re.compile(
    r"\b(?:SEG[UÚ]N|CONFORME\s+(?:A|AL|CON)|DE\s+ACUERDO\s+CON|EN\s+VIRTUD\s+DE)\b"
    r"[^.]{0,80}?\b(?:ART[IÍ]CULO|ART\.|LEY|RESOLUCI[OÓ]N|DECRETO|CIRCULAR|NORMA)\b"
    r"|\bCORRESPONDE\s+A\s+LA\s+(?:IPS|INSTITUCI[OÓ]N|PRESTADOR)\b"
    r"|\b(?:LA\s+IPS|EL\s+PRESTADOR)\s+DEBE\s+(?:DEMOSTRAR|PROBAR|ACREDITAR)\b",
    re.IGNORECASE,
)
# Los campos de la glosa van separados por « - »; las oraciones, por el punto que no
# es de una cifra («$ 236.400», «11:10») ni de una sigla.
_RE_CAMPO = re.compile(r"\s+-\s+")
_RE_FIN_DE_ORACION = re.compile(r"(?<=[.;])\s+(?=[^\d\s])")
# Más que esto no es «lo que precisa»: es la glosa entera.
_LARGO_MAXIMO = 600


def habilitado() -> bool:
    """True salvo que `COBRO_DOBLE_Y_CANTIDADES_SIN_IA` esté en «0» (o «no», «off»).
    El interruptor existe por si hay que volver, sin desplegar, a que la IA escriba
    esa causal con sus frenos."""
    flag = os.environ.get("COBRO_DOBLE_Y_CANTIDADES_SIN_IA", "1").lower().strip()
    return flag not in ("0", "false", "no", "off")


def que_le_toca(
    texto_glosa: str, codigo: str, *, la_glosa_entera_de_varias_causales: bool = False
) -> str:
    """«cobro_doble», «cantidades» o «» (la IA escribe la causal, como siempre)."""
    from app.services.glosa_service import (
        _cobro_doble_concreto,
        diferencia_de_cantidades,
        es_causal_de_cantidades,
    )

    texto_glosa = texto_glosa or ""
    codigo = (codigo or "").strip().upper()
    if codigo.startswith("FA") and _cobro_doble_concreto(texto_glosa):
        return COBRO_DOBLE
    if es_causal_de_cantidades(codigo) and diferencia_de_cantidades(
        texto_glosa,
        codigo,
        la_glosa_entera_de_varias_causales=la_glosa_entera_de_varias_causales,
    ):
        return CANTIDADES
    return ""


def _donde_lo_precisa(
    texto_glosa: str, codigo: str, tipo: str, la_glosa_entera_de_varias_causales: bool
) -> tuple[int, str]:
    """(posición, lo que se halló) de lo que precisa la entidad, o (-1, "")."""
    from app.services import glosa_service as gs

    if tipo == COBRO_DOBLE:
        m = gs._RE_COBRO_DOBLE_CONCRETO.search(
            texto_glosa
        ) or gs._RE_COBRO_DOBLE_DE_OTRA_FORMA.search(texto_glosa)
        return (m.start(), m.group(0)) if m else (-1, "")
    dif = gs.diferencia_de_cantidades(
        texto_glosa,
        codigo,
        la_glosa_entera_de_varias_causales=la_glosa_entera_de_varias_causales,
    )
    if not dif:
        return -1, ""
    posiciones = [p for p in (texto_glosa.find(dif[0]), texto_glosa.find(dif[1])) if p >= 0]
    return (min(posiciones) if posiciones else -1), f"{dif[0]}, FRENTE A {dif[1]}"


def lo_que_precisa_la_entidad(
    texto_glosa: str,
    codigo: str,
    tipo: str = "",
    *,
    la_glosa_entera_de_varias_causales: bool = False,
) -> str:
    """El campo de la glosa donde la entidad precisa el cobro doble o la diferencia,
    tal cual, sin lo que ella alega de la ley; o "".

    Es el campo (entre « - ») que contiene lo que el motor reconoció como el cobro
    doble o como las dos cantidades. Si ese campo es muy largo, solo su oración.
    """
    texto_glosa = re.sub(r"\s+", " ", texto_glosa or "").strip()
    tipo = tipo or que_le_toca(
        texto_glosa, codigo, la_glosa_entera_de_varias_causales=la_glosa_entera_de_varias_causales
    )
    if not tipo:
        return ""
    pos, hallado = _donde_lo_precisa(texto_glosa, codigo, tipo, la_glosa_entera_de_varias_causales)
    if pos < 0:
        return ""
    desde = 0
    for corte in _RE_CAMPO.finditer(texto_glosa):
        if corte.end() <= pos:
            desde = corte.end()
    hasta_m = _RE_CAMPO.search(texto_glosa, pos)
    hasta = hasta_m.start() if hasta_m else len(texto_glosa)
    # Las oraciones del campo, con dónde empieza cada una en la glosa.
    oraciones: list[tuple[int, str]] = []
    inicio = desde
    for corte in [*_RE_FIN_DE_ORACION.finditer(texto_glosa, desde, hasta), None]:
        fin = corte.start() if corte else hasta
        if texto_glosa[inicio:fin].strip():
            oraciones.append((inicio, texto_glosa[inicio:fin].strip()))
        if corte:
            inicio = corte.end()
    propias = [(i, o) for i, o in oraciones if not _RE_LO_QUE_ALEGA_DE_LA_LEY.search(o)]
    texto = " ".join(o for _, o in propias)
    if len(texto) > _LARGO_MAXIMO:
        # Solo la oración donde está lo que se halló.
        texto = next(
            (o for i, o in reversed(propias) if i <= pos), propias[0][1] if propias else ""
        )
    texto = texto.strip().rstrip(" .;,:")
    # Sin comillas: entre «» la revisión de citas lo toma por la cita de una norma, no
    # lo halla en ninguna y deja el escrito NO LISTO (CITA_LITERAL_FALSA).
    if texto and len(texto) <= _LARGO_MAXIMO:
        return f"LA ENTIDAD SEÑALA: {texto}."
    # Sin un campo que copiar, lo que el motor reconoció, que también es de la glosa.
    return f"LA ENTIDAD SEÑALA: {hallado}."


def _pesos(valor: str) -> str:
    """«$ 216.800», con el punto de miles. «» si no se puede leer una cifra."""
    try:
        from app.services.auto_pilot_decision import _parse_valor

        numero = float(_parse_valor(valor or "") or 0.0)
    except Exception:  # noqa: BLE001 — sin el lector de plata, sin cifra
        numero = 0.0
    if numero <= 0:
        return ""
    return "$ " + f"{int(round(numero)):,}".replace(",", ".")


def _la_entidad(eps: str, texto_contextual: str = "") -> str:
    """El nombre de la entidad para «INTERPUESTA POR…»; «LA ENTIDAD PAGADORA» si el
    formulario no lo trae y la glosa tampoco."""
    from app.services.glosa_service import _nombre_entidad_para_texto

    nombre = _nombre_entidad_para_texto(eps, texto_contextual=texto_contextual)
    if nombre.startswith("LA ENTIDAD ") and nombre != "LA ENTIDAD PAGADORA":
        return nombre[len("LA ENTIDAD ") :]
    return nombre


def _el_servicio(texto_glosa: str, cups: str = "", servicio: str = "") -> str:
    """«RESPECTO DEL SERVICIO <descripción>, CUPS <código>», o «» si no se sabe."""
    from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto, tiene_forma_de_cups

    renglon = _servicio_del_renglon_del_concepto(texto_glosa or "", cups or "")
    codigo, descripcion = renglon if renglon else ((cups or "").strip(), (servicio or "").strip())
    codigo = codigo.strip().upper()
    descripcion = descripcion.strip().upper()
    if not codigo and not descripcion:
        return ""
    etiqueta = "CUPS" if tiene_forma_de_cups(codigo) else "CÓDIGO"
    partes = [f"RESPECTO DEL SERVICIO {descripcion}" if descripcion else "RESPECTO DEL SERVICIO"]
    if codigo:
        partes.append(f"{etiqueta} {codigo}")
    return ", ".join(partes)


def escrito(
    texto_glosa: str,
    codigo: str,
    *,
    eps: str = "",
    valor_objetado: str = "",
    numero_factura: str = "",
    cups: str = "",
    servicio: str = "",
    texto_contextual: str = "",
    la_glosa_entera_de_varias_causales: bool = False,
) -> str:
    """El escrito de la causal, armado por el motor; o «» si no le toca (la escribe
    la IA). `texto_glosa` es el pedazo de la glosa de ESA causal."""
    from app.services.glosa_service import oracion_de_la_formula

    codigo = (codigo or "").strip().upper()
    tipo = que_le_toca(
        texto_glosa, codigo, la_glosa_entera_de_varias_causales=la_glosa_entera_de_varias_causales
    )
    if not tipo:
        return ""
    formula = oracion_de_la_formula(
        texto_glosa, codigo, la_glosa_entera_de_varias_causales=la_glosa_entera_de_varias_causales
    )
    precisa = lo_que_precisa_la_entidad(
        texto_glosa,
        codigo,
        tipo,
        la_glosa_entera_de_varias_causales=la_glosa_entera_de_varias_causales,
    )
    if not formula or not precisa:
        return ""
    concepto = "DOBLE FACTURACIÓN" if tipo == COBRO_DOBLE else "DIFERENCIA EN CANTIDADES"
    encabezado = [f"ESE HUS NO ACEPTA LA GLOSA {codigo} POR CONCEPTO DE {concepto}"]
    encabezado.append(f"INTERPUESTA POR {_la_entidad(eps, texto_contextual or texto_glosa)}")
    el_servicio = _el_servicio(texto_glosa, cups, servicio)
    if el_servicio:
        encabezado.append(el_servicio)
    valor = _pesos(valor_objetado)
    if valor:
        encabezado.append(f"POR VALOR OBJETADO DE {valor}")
    factura = (numero_factura or "").strip().upper()
    if factura:
        encabezado.append(f"EN LA FACTURA {factura}")
    return " ".join([", ".join(encabezado) + ".", precisa, formula, ORACION_DE_NORMAS, PETICION])
