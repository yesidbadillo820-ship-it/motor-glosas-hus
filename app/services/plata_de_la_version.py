"""¿El papel de una versión vieja dice la misma plata que la glosa hoy?

20-10-2026, sexta revisión en contra (hallazgo 4, frente «versiones»). El
botón «📜 Versiones → Restaurar esta versión» copiaba el papel de una versión
vieja sin mirar la plata. Con la AU0601 de $804.000 de la HUS0000538275,
defendida primero y re-analizada después con «Aceptar 100 %», restaurar la
defensa dejaba el papel «RE9901 … LA ESE HUS NO ACEPTA LA GLOSA … SE SOLICITA
EL LEVANTAMIENTO TOTAL» con la base en ACEPTADA, $804.000 y RE9702, y así
salía la fila del Excel del DGH. Al revés, el papel aceptaba $804.000 con la
base en $0 y RE9901.

La versión guarda solo el papel (`DictamenVersionRecord.dictamen_html`): ni el
estado, ni el código, ni lo aceptado de ese momento. Por eso se compara lo que
el papel mismo dice con la plata de hoy:

- el código de respuesta del cuadro del papel («CÓDIGO RESPUESTA») contra el
  código que hoy va al Excel del DGH (`exportar_dgh.codigo_respuesta_efectivo`);
- en una parcial (RE9801), además, la cifra aceptada que el motor escribe con
  sus propias frases contra lo aceptado guardado, y lo objetado del papel
  contra lo objetado guardado;
- en una aceptación total (RE9701, RE9702), además, la cifra aceptada del
  papel contra lo aceptado guardado (séptima revisión en contra, 20-10-2026:
  con el mismo RE9702, un papel que acepta $804.000 se restauraba sobre una
  base de $80.400 aceptados, y el Excel del DGH salía diciendo las dos cosas).
Si el papel no dice la cifra, o dice dos distintas, no se puede comprobar y
no se restaura.

Solo lee y compara: no reescribe ningún texto. La regla la propuso Claude,
bajo MP-08 (con nota crédito o veredicto de la EPS solo cambia el papel: con
la misma plata se restaura igual).
"""

from __future__ import annotations

import re
from html import unescape
from typing import Optional

from app.utils.moneda import parse_valor_cop

_TAG = re.compile(r"<[^>]+>")
# El encabezado del cuadro que arman `GlosaService._generar_dictamen_html` y
# `analizar._construir_dictamen_aceptacion`. El código va en la celda de abajo,
# después del código de la glosa y del valor objetado: se busca en los 300
# caracteres que siguen al encabezado, en el texto sin etiquetas.
_MARCA_DEL_CUADRO = re.compile(r"C[OÓ]DIGO\s+RESPUESTA")
_CODIGO = re.compile(r"\bRE\d{4}\b")
_VENTANA_DEL_CUADRO = 300

# Una cifra como la escribe el motor: «$80.000», «$ 804.000» o «$40.659,50».
# Nunca un pedazo de cifra: «$ 1.234,567.00» (mezcla las dos formas de
# escribir) o «$796600» no se leen, en vez de leerse como $1.234 o $796.
_CIFRA = r"\$\s?(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?)(?!\d|[.,]\d)"
# «$ 0.00» es la marca con que el motor escribe «no hay valor» en el cuadro
# (`_extraer_valor`); en la glosa informativa (RE9701) es la plata de verdad.
_CERO_DEL_MOTOR = re.compile(r"\$\s?0[.,]00(?!\d)")
# Las frases con que el MOTOR (no la IA) escribe lo aceptado de una parcial:
#   · `glosa_service.parrafo_aceptacion_parcial` y
#     `glosa_service.generar_texto_aceptacion_parcial`;
#   · `analizar._construir_dictamen_aceptacion`;
#   · la partición por dosis de `glosa_service` («… EQUIVALENTES A $X»).
_LO_ACEPTADO_EN_LA_PARCIAL = (
    re.compile(r"RECONOCE COMO PROCEDENTE LA SUMA DE " + _CIFRA),
    re.compile(r"ACEPTA GLOSA PARCIAL POR VALOR DE " + _CIFRA),
    re.compile(
        r"ACEPTA PARCIALMENTE LA GLOSA POR \d+ DOSIS NO SOPORTADAS, EQUIVALENTES A " + _CIFRA
    ),
)
# El mismo párrafo de `parrafo_aceptacion_parcial` dice también el total
# objetado y la diferencia que se defiende («DEL VALOR TOTAL OBJETADO ($804.000)
# … LA DIFERENCIA DE $704.000 NO ES ACEPTADA»). Lo aceptado es la resta. Hace
# falta porque, cuando lo aceptado no está escrito en el texto de la glosa, la
# limpieza de cifras del escrito cambia «LA SUMA DE $100.000» por «LA SUMA DE EL
# VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE» (comprobado el 20-10-2026 con la
# AU0601 de la HUS0000538275). Desde la séptima revisión (20-10) esa limpieza
# ya respeta la cifra que puso el motor, pero las versiones guardadas antes
# siguen sin ella: por ellas se queda la resta.
_TOTAL_OBJETADO_DE_LA_PARCIAL = re.compile(r"DEL VALOR TOTAL OBJETADO \(" + _CIFRA + r"\)")
_DIFERENCIA_NO_ACEPTADA = re.compile(r"LA DIFERENCIA DE " + _CIFRA + r" NO ES ACEPTADA")
# Las frases con que el MOTOR escribe lo aceptado de una aceptación total:
#   · `glosa_service.generar_texto_aceptacion_total` («ESE HUS ACEPTA LA GLOSA
#     AU0601 POR $ 804.000»);
#   · `analizar._construir_dictamen_aceptacion` («ESE HUS ACEPTA GLOSA TOTAL
#     POR VALOR DE $804.000»).
# Si no están (o la limpieza de cifras se llevó la cifra), vale la celda VALOR
# OBJETADO del cuadro: en una aceptación total lo aceptado es lo objetado.
_LO_ACEPTADO_EN_LA_TOTAL = (
    re.compile(r"ESE HUS ACEPTA LA GLOSA (?:INDICADA EN EL EXPEDIENTE|\S+) POR " + _CIFRA),
    re.compile(r"ACEPTA GLOSA TOTAL POR VALOR DE " + _CIFRA),
)

_PARCIAL = "RE9801"
_ACEPTA_TODO = {"RE9701", "RE9702"}
_NO_ACEPTA = {"RE9501", "RE9502", "RE9601", "RE9602", "RE9901"}


def _texto(html: Optional[str]) -> str:
    t = unescape(_TAG.sub(" ", html or ""))
    return re.sub(r"\s+", " ", t).upper()


def _pesos(valor: float) -> str:
    """`804000` → `$804.000`; `40659.5` → `$40.659,50`."""
    centavos = round(float(valor or 0) * 100)
    enteros, resto = divmod(abs(centavos), 100)
    signo = "-" if centavos < 0 else ""
    cifra = f"{enteros:,}".replace(",", ".")
    return f"{signo}${cifra}" + (f",{resto:02d}" if resto else "")


def _cifras(patron: re.Pattern, texto: str) -> set[float]:
    return {round(parse_valor_cop(m.group(1)), 2) for m in patron.finditer(texto)}


def _una_sola(cifras: set[float]) -> Optional[float]:
    """La cifra, si todas son la misma; None si no hay o si se pelean. Las
    frases escriben sin centavos: un peso o menos de diferencia es la misma."""
    if not cifras or max(cifras) - min(cifras) > 1.0:
        return None
    return min(cifras)


def _el_cuadro(texto: str) -> Optional[tuple[int, re.Match]]:
    """Dónde acaba el encabezado del cuadro y el código de la celda «CÓDIGO
    RESPUESTA», o None si no hay cuadro con código."""
    marca = _MARCA_DEL_CUADRO.search(texto)
    if not marca:
        return None
    codigo = _CODIGO.search(texto, marca.end(), marca.end() + _VENTANA_DEL_CUADRO)
    return (marca.end(), codigo) if codigo else None


def codigo_de_respuesta_del_papel(html: Optional[str]) -> Optional[str]:
    """El código RE de la celda «CÓDIGO RESPUESTA» del cuadro, o None.

    Se lee el del cuadro y no el primero que aparezca: el argumento puede
    nombrar otro código. Sin cuadro no hay código que leer.
    """
    cuadro = _el_cuadro(_texto(html))
    return cuadro[1].group(0) if cuadro else None


def _la_celda_valor_objetado(texto: str) -> Optional[float]:
    """La celda VALOR OBJETADO del cuadro (entre el encabezado y el código de
    respuesta), o None si no hay una sola cifra que se pueda leer."""
    cuadro = _el_cuadro(texto)
    if not cuadro:
        return None
    celdas = texto[cuadro[0] : cuadro[1].start()]
    cifras = [round(parse_valor_cop(c), 2) for c in re.findall(_CIFRA, celdas)]
    if not cifras and _CERO_DEL_MOTOR.search(celdas):
        cifras = [0.0]
    return cifras[0] if len(cifras) == 1 else None


def lo_aceptado_de_la_total(html: Optional[str]) -> Optional[float]:
    """Lo aceptado de una aceptación total, como lo dice el papel, o None.

    Primero las frases del motor; si no traen cifra, la celda VALOR OBJETADO
    del cuadro. None si las frases dicen cifras distintas o si no hay cifra que
    se pueda leer: entonces no se adivina.
    """
    texto = _texto(html)
    escritas: set[float] = set()
    for patron in _LO_ACEPTADO_EN_LA_TOTAL:
        escritas |= _cifras(patron, texto)
    if escritas:
        return _una_sola(escritas)
    return _la_celda_valor_objetado(texto)


def lo_objetado_de_la_version(html: Optional[str]) -> Optional[float]:
    """Lo objetado que dice el papel de una parcial, o None.

    Primero «DEL VALOR TOTAL OBJETADO ($X)» (el párrafo de la parcial); si no
    está, la celda VALOR OBJETADO del cuadro (el papel de
    `analizar._construir_dictamen_aceptacion` no trae esa frase).
    """
    texto = _texto(html)
    totales = _cifras(_TOTAL_OBJETADO_DE_LA_PARCIAL, texto)
    if totales:
        return _una_sola(totales)
    return _la_celda_valor_objetado(texto)


def lo_aceptado_de_la_parcial(html: Optional[str]) -> Optional[float]:
    """Lo aceptado que el motor escribió en una parcial, o None si no se sabe.

    None cuando ninguna frase del motor lo dice, o cuando dicen cifras
    distintas: entonces no se adivina cuál vale. Las cifras van sin centavos,
    así que dos que difieren en un peso o menos son la misma.
    """
    texto = _texto(html)
    escritas: set[float] = set()
    for patron in _LO_ACEPTADO_EN_LA_PARCIAL:
        escritas |= _cifras(patron, texto)
    totales = _cifras(_TOTAL_OBJETADO_DE_LA_PARCIAL, texto)
    diferencias = _cifras(_DIFERENCIA_NO_ACEPTADA, texto)
    if len(totales) > 1 or len(diferencias) > 1:
        return None
    todas = set(escritas)
    if totales and diferencias:
        resta = round(next(iter(totales)) - next(iter(diferencias)), 2)
        if resta > 0:
            todas.add(resta)
    if not todas or max(todas) - min(todas) > 1.0:
        return None
    return min(escritas) if escritas else todas.pop()


_SIN_CIFRA = "pero el escrito no trae la cifra aceptada en una forma que se pueda leer"


def _lo_que_dice_la_version(
    codigo: Optional[str], aceptado: Optional[float], objetado: Optional[float]
) -> str:
    if not codigo:
        return "no trae en el cuadro un código de respuesta que se pueda leer"
    if codigo in _ACEPTA_TODO:
        if aceptado is None:
            return f"dice {codigo}: acepta toda la glosa, {_SIN_CIFRA}"
        return f"dice {codigo}: acepta toda la glosa, {_pesos(aceptado)}"
    if codigo == _PARCIAL:
        if aceptado is None:
            return f"dice {codigo}: acepta una parte, {_SIN_CIFRA}"
        if objetado is None:
            return (
                f"dice {codigo}: acepta una parte, {_pesos(aceptado)}, pero el escrito "
                "no trae lo objetado en una forma que se pueda leer"
            )
        return (
            f"dice {codigo}: acepta una parte, {_pesos(aceptado)} de {_pesos(objetado)} objetados"
        )
    if codigo in _NO_ACEPTA:
        return f"dice {codigo}: no acepta la glosa ($0 aceptados)"
    return f"dice {codigo}"


def _la_plata_de_hoy(glosa, codigo_hoy: str) -> str:
    plata = f"{codigo_hoy}, con {_pesos(float(glosa.valor_aceptado or 0))} aceptados"
    objetado = float(getattr(glosa, "valor_objetado", None) or 0)
    if objetado > 0:
        plata += f" de {_pesos(objetado)} objetados"
    plata += f" (estado {glosa.estado or 'sin estado'}"
    nota = (getattr(glosa, "numero_nota_credito", None) or "").strip()
    if nota:
        plata += f", nota crédito {nota}"
    return plata + ")"


def por_que_no_se_restaura(glosa, papel_de_la_version: Optional[str]) -> Optional[str]:
    """None si el papel de la versión dice la misma plata que la glosa hoy.

    Si no la dice, o no se puede comprobar, devuelve el porqué en palabras
    para el gestor: la plata de la versión, la de hoy y qué hacer.
    """
    from app.services.exportar_dgh import codigo_respuesta_efectivo

    codigo_hoy = codigo_respuesta_efectivo(glosa)
    aceptado_hoy = float(glosa.valor_aceptado or 0)
    objetado_hoy = float(getattr(glosa, "valor_objetado", None) or 0)
    codigo_version = codigo_de_respuesta_del_papel(papel_de_la_version)
    aceptado_version: Optional[float] = None
    objetado_version: Optional[float] = None
    if codigo_version == _PARCIAL:
        aceptado_version = lo_aceptado_de_la_parcial(papel_de_la_version)
        objetado_version = lo_objetado_de_la_version(papel_de_la_version)
    elif codigo_version in _ACEPTA_TODO:
        aceptado_version = lo_aceptado_de_la_total(papel_de_la_version)

    def _igual(del_papel: Optional[float], de_hoy: float) -> bool:
        # Hasta un peso de diferencia: el papel escribe las cifras sin centavos, y
        # la resta del total y la diferencia puede sumar los dos redondeos.
        return del_papel is not None and abs(del_papel - de_hoy) <= 1.0

    if codigo_version and codigo_version == codigo_hoy:
        if codigo_version == _PARCIAL:
            if _igual(aceptado_version, aceptado_hoy) and _igual(objetado_version, objetado_hoy):
                return None
        elif codigo_version in _ACEPTA_TODO:
            if _igual(aceptado_version, aceptado_hoy):
                return None
        else:
            return None

    # Con otro código se sabe que es otra plata; con el mismo, solo si se leyó
    # la cifra que no cuadró.
    if not codigo_version:
        se_sabe = False
    elif codigo_version != codigo_hoy:
        se_sabe = True
    elif codigo_version == _PARCIAL:
        se_sabe = aceptado_version is not None and objetado_version is not None
    else:
        se_sabe = aceptado_version is not None
    por_que = (
        "Restaurarla dejaría un escrito que dice otra plata que la base y el Excel del DGH."
        if se_sabe
        else "Así no se puede comprobar que diga la misma plata que la base y el Excel del DGH."
    )
    return (
        f"No se restauró: esa versión del escrito "
        f"{_lo_que_dice_la_version(codigo_version, aceptado_version, objetado_version)}, "
        "y la glosa hoy "
        f"está en {_la_plata_de_hoy(glosa, codigo_hoy)}. {por_que} Restaurar solo "
        "cambia el texto, no la plata: para cambiar la plata use «Re-analizar» con "
        "el modo que corresponda. No se cambió nada."
    )
