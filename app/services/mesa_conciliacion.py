"""La mesa de conciliación: el acta vive en el motor mientras se trabaja.

EL CAMBIO. Antes el acta se armaba, se bajaba en Excel y se llenaba por
fuera. Una audiencia con la EPS dura horas: si se cerraba el archivo sin
guardar, o dos personas lo abrían a la vez, el trabajo se perdía o se
pisaba. Ahora el acta se arma y **se queda acá**: se trabaja en pantalla,
cada cambio queda escrito, y el Excel se genera al final con lo conciliado.

EL CICLO COMPLETO:

    abrir()      la lista de facturas + el archivo de la EPS -> una mesa
    guardar()    cada renglón que toca el auditor, mientras negocia
    cerrar()     la mesa se congela y se aprende lo que decidió una persona
    a_excel()    el acta del formato oficial, ya conciliada

TRES DUEÑOS EN CADA RENGLÓN, y conviene no confundirlos:

  · lo que trajo **la EPS** —factura, código, valor objetado— no se toca;
  · lo que decide **la mesa** —cuánto se acepta, cuánto se levanta, cuánto
    se ratifica y con qué texto— se escribe durante la audiencia;
  · lo **contable** —centro de costo, cuenta y concepto de la nota— sale
    del DGH y del catálogo, y se llena solo cuando se puede.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.core.logging_utils import logger
from app.core.tz import a_utc
from app.models.db import (
    MESA_ABIERTA,
    MESA_CERRADA,
    MESA_ELIMINADA,
    MesaConciliacionRecord,
    MesaLineaRecord,
)
from app.services import acta_conciliacion_armar as armador
from app.services import conceptos_nota_hus as conceptos
from app.services.acta_conciliacion_excel import (
    Acta,
    LineaActa,
    numero_de_acta_limpio,
    sin_retornos_de_excel,
)
from app.utils.moneda import parse_valor_cop


# Pesos escritos como en Colombia, y nada más: «25.100», «$ 25.100,50»,
# «25100». El lector general de pesos perdona mucho («1O0.000» → 10.000,
# «1e9» → 19); aquí un error de tecleo movería plata al «aceptado».
_PESOS_ESCRITOS = re.compile(r"-?\$?\s*(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?")


def _leer_por_conciliar(valor: Any, glosa: float) -> tuple[Optional[float], str]:
    """«Por conciliar» escrito en la mesa: `(valor, problema)`. Va de $0 a lo
    glosado. Lo que no se lea limpio NO es cero: leído como $0, toda la glosa
    pasaría a «aceptado en la glosa inicial» por un error de digitación."""
    no_se_lee = "Escriba el valor que entra a la mesa en pesos, como 25.100 o 25.100,50."
    if isinstance(valor, str):
        if not _PESOS_ESCRITOS.fullmatch(valor.strip()):
            return None, no_se_lee
        numero = parse_valor_cop(valor.strip())
    elif isinstance(valor, (int, float)) and not isinstance(valor, bool):
        numero = float(valor)
        if numero != numero or numero in (float("inf"), float("-inf")):
            return None, no_se_lee
    else:
        return None, no_se_lee
    if numero < 0:
        return None, "«Por conciliar» no puede ser negativo."
    if numero > glosa + _TOL:
        return None, (
            f"«Por conciliar» no puede pasar de lo glosado en este renglón "
            f"({pesos_del_texto(glosa)})."
        )
    return round(min(numero, glosa), 2), ""


def _mesa_viva(db: Any, mesa_id: int) -> Optional[MesaConciliacionRecord]:
    """La mesa, si existe y no se eliminó. Una mesa eliminada no se trabaja:
    primero se recupera (`restaurar`)."""
    mesa = db.query(MesaConciliacionRecord).filter(MesaConciliacionRecord.id == mesa_id).first()
    if mesa is None or mesa.estado == MESA_ELIMINADA:
        return None
    return mesa


# Las columnas que el auditor puede tocar en la pantalla. Todo lo demás
# viene del archivo de la EPS o del catálogo y no se edita a mano: si el
# valor objetado se pudiera cambiar, el acta dejaría de cuadrar con lo que
# la EPS mandó y la mesa se discutiría sobre cifras distintas.
CAMPOS_EDITABLES = (
    "tipo_glosa",
    "acepta_ips",
    "levanta_entidad",
    "ratificado",
    "texto_conciliacion",
    "centro_costo",
    "cuenta_contable",
    "concepto_nota",
    "valor_refacturar",
)
_CAMPOS_DINERO = ("acepta_ips", "levanta_entidad", "ratificado", "valor_refacturar")

# Las cuatro firmas del modelo 2026, en el orden de sus casillas: arriba las
# del hospital (como en el acta N° 868), abajo las de la entidad.
CASILLAS_DE_FIRMA = (
    "Técnico de glosas",
    "Auditor médico",
    "Por la entidad",
    "Por la entidad",
)
_DATOS_DE_FIRMA = ("nombre", "cargo", "correo")


def _dinero(valor: Any) -> float:
    """Un valor en pesos, escrito como se escribe en Colombia.

    «25.100» es veinticinco mil cien, no veinticinco con diez. Caso real
    (05-10-2026, mesa con S.O.S.): `float("25.100")` daba 25,1, y los nueve
    renglones del acta quedaron levantando $551 en vez de $551.000. El texto
    se lee con el mismo lector de pesos del resto del motor.
    """
    try:
        numero = parse_valor_cop(valor) if isinstance(valor, str) else float(valor or 0.0)
        return round(max(0.0, numero), 2)
    except (TypeError, ValueError):
        return 0.0


# ═══════════════════════════════════════════════════════════════════════
#  El texto de la conciliación se arma solo (13-10-2026)
# ═══════════════════════════════════════════════════════════════════════
#
# Pedido de Yesid, con la mesa de NUEVA EPS: «en esa celda yo solo
# colocaría el concepto del porqué acepté y ella me debería traer…
# EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR
# CONCEPTO DE, MAYOR MVC SEGUN CONTRACTO XXXX.» — «porque hay veces que
# aceptan y colocan valores sueltos o que no son, y la idea es que todo salga
# limpio». Lo que decidió él mismo ese día:
#   · TOTAL cuando se acepta todo lo que está por conciliar en la mesa
#     (aunque en la glosa inicial ya se hubiera aceptado una parte);
#     PARCIAL cuando se acepta menos;
#   · si el hospital no acepta nada y la EPS levanta, «no se deja colocar
#     observación y sale una frase automática que diga, EN CONCILIACION EPS
#     LEVANTA GLOSA»;
#   · si acepta una parte y la EPS levanta el resto, van las dos frases;
#   · todo en mayúsculas.
#   · si queda todo ratificado (ni acepta ni levanta), también una frase
#     fija (Yesid, 13-10-2026: «cuando se le dé ratificado salga una
#     respuesta fija, que diga se ratifica y una frase corta que veas
#     pertinente»). La frase la propuso Claude, en la forma de la de «EPS
#     LEVANTA»: ratificar es que no hubo acuerdo y la glosa sigue en disputa.
# El valor de la frase sale de la casilla «Acepta IPS»: si esa casilla
# cambia, la frase se vuelve a armar con el mismo concepto.
#
# 19-10-2026, con la mesa del acta 897 de POSITIVA. Yesid: «al momento de
# que le de refacturar, tambien hay de desprecesiar cuando son aseguradoras
# y eps para tener esas dos respuestas una, EN CONCILIACION EPS ACEPTA GLOSA
# O LEVANTA GLOSA Y LA OTRA QUE DIGA EN CONCILIACION ASEGURADORA ACPETA O
# LEVANTA GLOSA». Lo que escogió ese día (MC-13 a MC-15):
#   · lo de levantar nombra a la entidad: «EN CONCILIACION EPS LEVANTA
#     GLOSA» o «EN CONCILIACION ASEGURADORA LEVANTA GLOSA», y en la frase
#     mixta «… ASEGURADORA LEVANTA LA DIFERENCIA…». Lo de aceptar también la
#     nombró ese día, pero Yesid lo corrigió el mismo 19-10: «me había
#     equivocado y es EN CONCILIACION ESE HUS ACEPTA GLOSA…», «DEBE SER
#     FIJO». Quien acepta es el hospital: siempre «ESE HUS ACEPTA» (MC-01);
#   · la entidad que no es ni EPS ni aseguradora (ADRES, Dispensario,
#     Policía, FOMAG…) sigue con «EPS», como antes;
#   · «Refacturar» se agrega a la frase: «… SE REFACTURA POR EL VALOR DE
#     $X.»; si solo hay refacturar, «EN CONCILIACION SE REFACTURA POR EL
#     VALOR DE $X»;
#   · si es EPS o aseguradora lo dice una casilla de «Datos del acta», que
#     el motor llena según la razón social y el gestor puede cambiar.
# Las frases que salieron entre el 19-10 y la corrección («EPS ACEPTA»,
# «ASEGURADORA ACEPTA»), y las de actas subidas en Excel, se siguen
# reconociendo: de ellas se saca el concepto y la frase sale como hoy.

_TOL = 0.009
ENTIDAD_EPS = "EPS"
ENTIDAD_ASEGURADORA = "ASEGURADORA"
TIPOS_DE_ENTIDAD = (ENTIDAD_EPS, ENTIDAD_ASEGURADORA)
FRASE_EPS_LEVANTA = "EN CONCILIACION EPS LEVANTA GLOSA"
FRASE_ASEGURADORA_LEVANTA = "EN CONCILIACION ASEGURADORA LEVANTA GLOSA"
FRASE_RATIFICA = "EN CONCILIACION SE RATIFICA GLOSA, SIN ACUERDO ENTRE LAS PARTES"
_FRASES_FIJAS = (FRASE_EPS_LEVANTA, FRASE_ASEGURADORA_LEVANTA, FRASE_RATIFICA)


def frase_levanta(quien: str = ENTIDAD_EPS) -> str:
    """«EN CONCILIACION EPS LEVANTA GLOSA» o «… ASEGURADORA LEVANTA GLOSA»."""
    return f"EN CONCILIACION {_palabra(quien)} LEVANTA GLOSA"


def _palabra(quien: Optional[str]) -> str:
    q = (quien or "").strip().upper()
    return q if q in TIPOS_DE_ENTIDAD else ENTIDAD_EPS


# Las pistas de una aseguradora en la razón social: POSITIVA COMPAÑÍA DE
# SEGUROS, LA PREVISORA S.A. COMPAÑÍA DE SEGUROS, SEGUROS DEL ESTADO,
# ASEGURADORA SOLIDARIA… La EPS de SURA («EPS SURAMERICANA») no las tiene;
# sus seguros («SEGUROS GENERALES SURAMERICANA») sí.
def sugerencia_del_tipo_de_entidad(razon_social: str, nit: str = "") -> dict:
    """ASEGURADORA o EPS para la frase del acta (MC-15), y de dónde salió.

    09-12-2026 (P-73, G-73). Yesid: «R: de acuerdo con las 54»; lo propuesto:
    «Que la sugerencia salga del NIT de la ficha de entidades (como OT-13), con las
    ARL y las aseguradoras; el gestor la sigue pudiendo cambiar». Antes solo se
    miraba SEGUROS o ASEGURADORA en la razón social: las ARL escritas sin esa
    palabra (ARL SURA, ARL COLMENA, POSITIVA) y los nombres cortos (LA PREVISORA
    S.A., MAPFRE, MUNDIAL, BOLÍVAR, LA EQUIDAD) quedaban como EPS, y el INSTITUTO DE
    SEGUROS SOCIALES salía ASEGURADORA. Ahora manda el nombre que la ficha de
    entidades tiene para ese NIT; si la ficha no lo tiene, la razón social. Las
    dos con la regla única del motor para aseguradoras y ARL
    (`glosa_service.es_aseguradora_o_arl`, MG-30).

    Devuelve {"tipo", "por": "ficha" | "razon_social", "nombre_en_la_ficha"}.
    """
    from app.services.glosa_service import es_aseguradora_o_arl
    from app.services.radicacion_entidades import entidad_por_nit

    de_la_ficha = entidad_por_nit(nit) if (nit or "").strip() else None
    nombre = de_la_ficha or razon_social or ""
    plano = armador._sin_tildes(re.sub(r"\s+", " ", str(nombre)).strip())
    return {
        "tipo": ENTIDAD_ASEGURADORA if es_aseguradora_o_arl(plano) else ENTIDAD_EPS,
        "por": "ficha" if de_la_ficha else "razon_social",
        "nombre_en_la_ficha": de_la_ficha or "",
    }


def tipo_de_entidad_sugerido(razon_social: str, nit: str = "") -> str:
    """ASEGURADORA o EPS (MC-15): por el NIT en la ficha de entidades y, si no
    está, por la razón social (P-73, `sugerencia_del_tipo_de_entidad`)."""
    return sugerencia_del_tipo_de_entidad(razon_social, nit)["tipo"]


def tipo_de_entidad(mesa: Any) -> str:
    """El que escogió el gestor en «Datos del acta»; si no escogió, el que
    sugiere el motor (por el NIT en la ficha de entidades o la razón social)."""
    escogido = (getattr(mesa, "tipo_entidad", None) or "").strip().upper()
    if escogido in TIPOS_DE_ENTIDAD:
        return escogido
    return tipo_de_entidad_sugerido(
        getattr(mesa, "razon_social", "") or "", getattr(mesa, "nit", "") or ""
    )


def _sin_puntuacion(texto: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[.,;:]", " ", texto)).strip()


# Las frases fijas se reconocen aunque les falte la coma o les sobre el punto.
_FIJAS_SIN_PUNTUACION = {_sin_puntuacion(f) for f in _FRASES_FIJAS}
# «SE REFACTURA POR EL VALOR DE $X» al final de cualquier frase (MC-13), y
# la frase de solo refacturar.
_COLA_REFACTURA = re.compile(r"\.?\s*SE REFACTURA POR (?:EL )?VALOR DE \$ ?[\d.,]+\.?$")
_SOLO_REFACTURA = re.compile(r"^EN CONCILIACION SE REFACTURA POR (?:EL )?VALOR DE \$ ?[\d.,]+\.?$")
# La frase armada, leída sin tildes. Admite lo que se le escapa a quien la
# copia o la retoca a mano (el punto final, la coma, «ACEPTA LA GLOSA»):
# si no la reconociera, la frase quedaría congelada con un valor viejo.
# Quien acepta puede ser «ESE HUS» (las frases de antes del 19-10-2026),
# «EPS» o «ASEGURADORA».
_PATRON_ACEPTA = re.compile(
    r"^EN CONCILIACION (?:ESE HUS|EPS|ASEGURADORA) ACEPTA (?:LA )?GLOSA (?:TOTAL|PARCIAL) "
    r"POR (?:EL )?VALOR DE "
    r"\$ ?[\d.,]+(?:,? POR CONCEPTO DE ?[,:]? ?(?P<concepto>.*?))?\.?"
    r"(?: (?:EPS|ASEGURADORA) LEVANTA (?:LA DIFERENCIA|GLOSA) POR (?:EL )?VALOR DE "
    r"\$ ?[\d.,]+\.?)?"
    r"(?: SE REFACTURA POR (?:EL )?VALOR DE \$ ?[\d.,]+\.?)?$"
)


def _es_frase_fija(plano: str) -> bool:
    """Una frase fija (levanta, ratifica o solo refacturar), con o sin la
    cola de refacturar. `plano`: en mayúsculas y sin tildes."""
    if _SOLO_REFACTURA.match(plano):
        return True
    return _sin_puntuacion(_COLA_REFACTURA.sub("", plano)) in _FIJAS_SIN_PUNTUACION


def pesos_del_texto(valor: float) -> str:
    """«$2.000», como lo escribe el área en el texto del acta."""
    redondo = round(valor or 0.0)
    if abs((valor or 0.0) - redondo) < 0.005:
        return "$" + f"{redondo:,}".replace(",", ".")
    con_centavos = f"{valor:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    return "$" + con_centavos


def _en_mayuscula(texto: Any) -> str:
    return re.sub(r"\s+", " ", str(texto or "")).strip().upper()


def _sin_tildes(texto: str) -> str:
    return armador._sin_tildes(texto)


def _concepto_limpio(texto: str) -> str:
    """El concepto, sin lo que la frase ya pone: «por concepto de» al
    comienzo y el punto final."""
    # «POR CONCEPTO DEL MAYOR VALOR» → «MAYOR VALOR» (antes salía «L MAYOR
    # VALOR»: se comía la letra), y «POR CONCEPTO DEPORTIVO» no se toca.
    concepto = re.sub(r"^POR CONCEPTO DEL?\b\s*[,:]?\s*", "", _en_mayuscula(texto))
    return concepto.rstrip(" .").strip()


def leer_lo_escrito(texto: Any) -> tuple[Optional[str], Optional[str]]:
    """Lo que el gestor escribió en la casilla: `(concepto, texto_libre)`.

    · nada, o la frase de «EPS LEVANTA» → no hay concepto;
    · una frase que armó el motor → su concepto (así, si cambia el valor,
      la frase se rehace con el mismo concepto);
    · un texto que ya empieza por «EN CONCILIACION» → se respeta tal cual
      (un acta de antes o un caso que el gestor quiso redactar entero);
    · cualquier otra cosa es el concepto.
    """
    escrito = _en_mayuscula(texto)
    if not escrito:
        return None, None
    plano = _sin_tildes(escrito)
    if _es_frase_fija(plano):
        return None, None
    hallado = _PATRON_ACEPTA.match(plano)
    if hallado:
        return (_concepto_limpio(hallado.group("concepto") or "") or None), None
    if plano.startswith("EN CONCILIACION"):
        return None, escrito
    return (_concepto_limpio(escrito) or None), None


def es_frase_armada(texto: Any) -> bool:
    """El texto es una frase que arma el motor (con o sin concepto)."""
    plano = _sin_tildes(_en_mayuscula(texto))
    return bool(_PATRON_ACEPTA.match(plano)) or _es_frase_fija(plano)


def _lo_guardado(linea: Any) -> tuple[Optional[str], Optional[str]]:
    """`(concepto, texto_libre)` de lo que el renglón ya tiene guardado.

    Un texto que NO armó el motor —escrito en una mesa abierta antes del
    13-10-2026, o traído de un acta empezada— se respeta tal cual y no se
    vuelve el concepto de una frase nueva: si decía «SE ACEPTA $2.000 POR
    MAYOR VALOR», la frase saldría con dos valores. La pantalla lo marca
    («texto escrito a mano») para que el gestor escriba el concepto.
    """
    if linea.concepto_conciliacion:
        return linea.concepto_conciliacion, None
    if es_frase_armada(linea.texto_conciliacion):
        return leer_lo_escrito(linea.texto_conciliacion)
    return None, (_en_mayuscula(linea.texto_conciliacion) or None)


def texto_de_la_conciliacion(
    concepto: Optional[str],
    acepta: float,
    levanta: float,
    ratificado: float,
    por_conciliar: float,
    libre: Optional[str] = None,
    refacturar: float = 0.0,
    quien: str = ENTIDAD_EPS,
) -> str:
    """La frase del acta para un renglón, con las reglas de arriba.

    `quien`: «EPS» o «ASEGURADORA» (`tipo_de_entidad` de la mesa).
    `refacturar`: lo que se vuelve a facturar; se dice al final (MC-13).
    """
    concepto = _concepto_limpio(concepto or "")
    acepta, levanta, ratificado = acepta or 0.0, levanta or 0.0, ratificado or 0.0
    refacturar = refacturar or 0.0
    quien = _palabra(quien)
    if acepta > _TOL:
        if libre and not concepto:
            # Un texto escrito a mano se respeta tal cual, sin agregarle nada.
            return libre
        alcance = "TOTAL" if acepta >= (por_conciliar or 0.0) - _TOL else "PARCIAL"
        frase = (
            # Siempre el hospital: «DEBE SER FIJO» (Yesid, 19-10-2026).
            f"EN CONCILIACION ESE HUS ACEPTA GLOSA {alcance} POR EL VALOR DE "
            + pesos_del_texto(acepta)
        )
        if concepto:
            frase += f" POR CONCEPTO DE, {concepto}"
        frase += "."
        if levanta > _TOL:
            # «La diferencia» es lo que queda después de lo aceptado. Si
            # además queda algo ratificado, ya no es toda la diferencia.
            lo_que_levanta = "GLOSA" if ratificado > _TOL else "LA DIFERENCIA"
            frase += (
                f" {quien} LEVANTA {lo_que_levanta} POR EL VALOR DE {pesos_del_texto(levanta)}."
            )
        return frase + _cola_refactura(refacturar)
    if levanta > _TOL:
        return _con_cola(frase_levanta(quien), refacturar)
    if _todo_ratificado(acepta, levanta, ratificado, por_conciliar):
        return _con_cola(FRASE_RATIFICA, refacturar)
    if _solo_refacturar(acepta, levanta, ratificado, refacturar):
        return frase_solo_refacturar(refacturar)
    return concepto or (libre or "")


def frase_solo_refacturar(refacturar: float) -> str:
    return f"EN CONCILIACION SE REFACTURA POR EL VALOR DE {pesos_del_texto(refacturar)}"


def _solo_refacturar(acepta: float, levanta: float, ratificado: float, refacturar: float) -> bool:
    """Solo hay refacturar: nada aceptado, levantado ni ratificado. Con un
    ratificado parcial (un acta empezada) la casilla sigue como antes."""
    return (
        (acepta or 0.0) <= _TOL
        and (levanta or 0.0) <= _TOL
        and (ratificado or 0.0) <= _TOL
        and (refacturar or 0.0) > _TOL
    )


def _cola_refactura(refacturar: float) -> str:
    if (refacturar or 0.0) <= _TOL:
        return ""
    return f" SE REFACTURA POR EL VALOR DE {pesos_del_texto(refacturar)}."


def _con_cola(frase_fija: str, refacturar: float) -> str:
    """Una frase fija (sin punto final) con «SE REFACTURA…» detrás."""
    cola = _cola_refactura(refacturar)
    return f"{frase_fija}.{cola}" if cola else frase_fija


def _todo_ratificado(
    acepta: float, levanta: float, ratificado: float, por_conciliar: float
) -> bool:
    """Ni acepta ni levanta, y lo ratificado cubre todo lo por conciliar. Un
    ratificado parcial (de un acta empezada) deja plata por decidir: ahí no
    va la frase fija de «sin acuerdo»."""
    return (
        (acepta or 0.0) <= _TOL
        and (levanta or 0.0) <= _TOL
        and (ratificado or 0.0) > _TOL
        and (ratificado or 0.0) >= (por_conciliar or 0.0) - _TOL
    )


def estado_del_texto(linea: Any) -> dict:
    """Lo que la pantalla necesita saber de la casilla del texto."""
    acepta = linea.acepta_ips or 0.0
    levanta = linea.levanta_entidad or 0.0
    ratificado = linea.ratificado or 0.0
    refacturar = getattr(linea, "valor_refacturar", 0.0) or 0.0
    concepto, libre = _lo_guardado(linea)
    return {
        # Si el hospital no acepta nada y la EPS levanta, o queda todo
        # ratificado, o solo hay refacturar (19-10-2026), la frase es fija.
        "texto_bloqueado": acepta <= _TOL
        and (
            levanta > _TOL
            or _todo_ratificado(acepta, levanta, ratificado, linea.por_conciliar)
            or _solo_refacturar(acepta, levanta, ratificado, refacturar)
        ),
        "falta_concepto": acepta > _TOL and not concepto and not libre,
        # Un texto que no armó el motor: no lleva solo el valor aceptado.
        "texto_a_mano": acepta > _TOL and bool(libre) and not concepto,
    }


def _rehacer_texto(linea: Any, quien: str = ENTIDAD_EPS) -> None:
    """Vuelve a armar la frase con lo que tiene ahora el renglón."""
    concepto, libre = _lo_guardado(linea)
    linea.concepto_conciliacion = (concepto or "")[:1000] or None
    texto = texto_de_la_conciliacion(
        concepto,
        linea.acepta_ips,
        linea.levanta_entidad,
        linea.ratificado,
        linea.por_conciliar,
        libre=libre,
        refacturar=getattr(linea, "valor_refacturar", 0.0) or 0.0,
        quien=quien,
    )
    if libre and not concepto and _es_frase_fija(_sin_tildes(texto)):
        # La frase fija tapa lo escrito a mano, pero no lo borra: si el
        # renglón deja de estar levantado o ratificado, lo escrito vuelve.
        # Lo que se ve y lo que sale en el acta lo da `texto_del_acta`.
        return
    if _SOLO_REFACTURA.match(_sin_tildes(texto)):
        # Solo refacturar no es decidir el renglón (19-10-2026): si se
        # guardara como texto, el renglón contaría como decidido y quedaría
        # RATIFICADO entero al cambiar «Por conciliar» o al completar con la
        # hoja. La frase la arma `texto_del_acta` cada vez.
        linea.texto_conciliacion = None
        return
    linea.texto_conciliacion = texto[:2000] or None


def texto_del_acta(linea: Any, quien: str = ENTIDAD_EPS, cerrada: bool = False) -> str:
    """Lo que sale en el acta como texto de la conciliación: SIEMPRE la frase
    que toca a los valores de hoy, con el concepto guardado.

    Lo guardado es solo de dónde sale el concepto. Así una frase del motor
    nunca contradice las cifras: un renglón decidido antes de que la frase
    se armara sola (vacío, o con el concepto suelto), o un acta que se
    cambió en Excel y se volvió a subir («SE RATIFICA…» con $1.000
    aceptados), sale con la frase de sus valores. Un texto escrito a mano se
    respeta cuando el hospital acepta algo (ver `_lo_guardado`). Un renglón
    sin decidir sigue en blanco (P-57).
    """
    refacturar = getattr(linea, "valor_refacturar", 0.0) or 0.0
    # Una mesa cerrada es un acta que ya se firmó: sale con la frase guardada
    # al cerrarla, no con la regla de hoy. Yesid, 19-10-2026, de las cerradas
    # con «ASEGURADORA ACEPTA»: «dejarlas asi ya las proximas que salgan
    # bien» (MC-17). Al cerrar, `cerrar` guarda la frase que se veía.
    if cerrada and (linea.texto_conciliacion or "").strip():
        return linea.texto_conciliacion[:2000]
    # Solo «Refacturar» también lleva frase (MC-13), sin ser una decisión.
    if not _decidido(linea) and refacturar <= _TOL:
        return ""
    concepto, libre = _lo_guardado(linea)
    return texto_de_la_conciliacion(
        concepto,
        linea.acepta_ips,
        linea.levanta_entidad,
        linea.ratificado,
        linea.por_conciliar,
        libre=libre,
        refacturar=refacturar,
        quien=quien,
    )[:2000]


# ═══════════════════════════════════════════════════════════════════════
#  Abrir la mesa
# ═══════════════════════════════════════════════════════════════════════


def glosa_del_motor(db: Any, factura_clave: str, cod_glosa: str) -> Optional[int]:
    """El id de la glosa del motor que corresponde a este renglón, si la hay.

    Los renglones de la mesa vienen del archivo de la EPS, no del historial:
    hay facturas que la EPS glosa y que el motor nunca recibió. Cuando el
    enlace existe, el auditor puede abrir en la audiencia el dictamen que ya
    se escribió, los comentarios del equipo y los soportes cargados — que es
    justo lo que hace falta para refutar en la mesa.

    Se busca por factura Y código: una factura tiene varias glosas y traerse
    la primera sería mostrar el historial de otra.

    Y la factura tiene que ser LA MISMA, no una que la contenga: el `LIKE`
    solo con `%51588%` también trae la HUS0000515888. Desde el 06-10-2026,
    con la sugerencia de la mesa leyendo lo que respondió el hospital en ese
    trámite, un enlace a la factura vecina sugeriría con la glosa de otro.

    17-11-2026 (recorrido paso a paso, del paso 5 al 11). El código puede
    estar en la glosa o en sus CONCEPTOS. La glosa que llega por el libro de
    Cartera guarda sus códigos en los conceptos, y solo el contestado
    automático le copia uno a la glosa: la que el gestor contestó con la flecha
    de «Analizar» se quedaba sin código propio, y la mesa decía «esta glosa no
    está en el historial del motor» de una glosa que sí estaba, con su
    dictamen. Si hay una glosa que lleva el código en ella misma, sigue
    mandando esa, como siempre. Es una sola consulta por renglón, como antes.
    """
    from sqlalchemy import exists, or_

    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    if not factura_clave or not cod_glosa:
        return None
    en_sus_conceptos = exists().where(
        ConceptoGlosaRecord.glosa_id == GlosaRecord.id,
        ConceptoGlosaRecord.codigo_glosa == cod_glosa,
    )
    try:
        filas = (
            db.query(GlosaRecord.id, GlosaRecord.factura, GlosaRecord.codigo_glosa)
            .filter(GlosaRecord.factura.like(f"%{factura_clave}%"))
            .filter(or_(GlosaRecord.codigo_glosa == cod_glosa, en_sus_conceptos))
            .order_by(GlosaRecord.id.desc())
            .limit(50)
            .all()
        )
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[MESA] no se pudo enlazar la glosa del motor: {e}")
        return None
    de_la_factura = [
        (glosa_id, codigo)
        for glosa_id, factura, codigo in filas
        if armador.clave_factura(factura) == factura_clave
    ]
    for glosa_id, codigo in de_la_factura:
        if (codigo or "") == cod_glosa:
            return int(glosa_id)
    return int(de_la_factura[0][0]) if de_la_factura else None


def _contables_de(db: Any, factura_clave: str, cod_glosa: str) -> tuple[str, str, str]:
    """Centro de costo, cuenta y concepto de nota de una glosa.

    El centro de costo sale del DGH, que el motor ya guarda al recibir las
    glosas (`conceptos_glosa.centro_costo`): no hay que pedírselo a nadie.
    De ahí el catálogo de contabilidad da la cuenta y el concepto.

    Una conciliación es SIEMPRE por acta, así que se pide la vía ACTAS. No
    es el mismo concepto que el de glosa inicial —UCI adultos es 004 por
    inicial y 020 por acta— y ponerle el número equivocado a una nota
    crédito es un asiento mal hecho.

    Devuelve vacíos cuando no se puede saber. Ese vacío es una respuesta.
    """
    from app.models.db import ConceptoGlosaRecord

    if not factura_clave or not cod_glosa:
        return "", "", ""
    try:
        fila = (
            db.query(ConceptoGlosaRecord.centro_costo)
            .filter(ConceptoGlosaRecord.factura.like(f"%{factura_clave}%"))
            .filter(ConceptoGlosaRecord.codigo_glosa == cod_glosa)
            .filter(ConceptoGlosaRecord.centro_costo.isnot(None))
            .first()
        )
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[MESA] no se pudo leer el centro de costo del DGH: {e}")
        return "", "", ""
    if fila is None or not fila[0]:
        return "", "", ""

    centro = str(fila[0])
    hallado = conceptos.buscar(centro, tipo=conceptos.TIPO_GLOSA, via=conceptos.VIA_ACTAS)
    if hallado is None:
        # El centro existe en el DGH pero no en el catálogo de contabilidad.
        # Se muestra el centro igual: es el dato que necesita quien arme la
        # nota para resolverlo o para pedir que lo agreguen al catálogo.
        return centro, "", ""
    return centro, hallado.cuenta, hallado.concepto


def abrir(
    db: Any,
    facturas: list[str],
    filas_eps: list[dict],
    encabezado: armador.Encabezado,
    usuario: str = "",
) -> MesaConciliacionRecord:
    """Arma el acta y la deja guardada, lista para trabajar en pantalla."""
    resultado = armador.armar(
        facturas, filas_eps, encabezado, memoria=armador.memoria_de(db, facturas)
    )
    return abrir_con(db, resultado, encabezado, usuario=usuario, facturas_en_lista=len(facturas))


def _aviso_del_renglon(linea: Any, avisos: dict[str, list[str]]) -> Optional[str]:
    """El aviso de la factura, solo en el renglón al que de verdad le falta algo.

    Los avisos llegan por factura. Antes se le pegaban a TODOS sus renglones:
    en el acta real NUEVA_1 (05-10-2026) había 3 casillas por decidir y la
    mesa pintaba 5 renglones en ámbar, dos de ellos ya con su tipo escrito.
    El criterio es el mismo con que `guardar_linea` quita el aviso: un
    renglón con tipo y con código ya no tiene nada que decidir.
    """
    if linea.tipo_glosa and linea.cod_glosa and armador._MARCA_FALTA_HUMANO not in linea.tipo_glosa:
        return None
    return " · ".join(avisos.get(linea.factura, []))[:1000] or None


def _sabido(valor: str) -> str:
    """«N/A» es lo que el acta escribe cuando NO se sabe: no es un dato."""
    texto = (valor or "").strip()
    return "" if texto.upper() in ("N/A", "NA", "-") else texto


def abrir_con(
    db: Any,
    resultado: armador.Resultado,
    encabezado: armador.Encabezado,
    usuario: str = "",
    facturas_en_lista: int = 0,
) -> MesaConciliacionRecord:
    """Guarda como mesa un acta ya armada, venga de donde venga: de la lista
    con el archivo de la EPS, de la hoja de trabajo o de un acta empezada.

    Lo que el acta ya trae conciliado —aceptado, levantado, ratificado y el
    texto— entra a la mesa tal cual: un acta empezada se sigue, no se borra.
    """
    avisos = {}
    for aviso in resultado.avisos:
        avisos.setdefault(aviso.factura, []).append(aviso.motivo)

    mesa = MesaConciliacionRecord(
        nit=encabezado.nit[:30],
        razon_social=encabezado.razon_social[:300],
        # «N° 899» → «899»: el «Nº» lo pone el acta (gestión documental SINAC).
        numero_acta=numero_de_acta_limpio(encabezado.numero_acta)[:60],
        periodo=encabezado.periodo[:60],
        fecha_conciliacion=(
            datetime.combine(encabezado.fecha_conciliacion, datetime.min.time())
            if encabezado.fecha_conciliacion
            else None
        ),
        estado=MESA_ABIERTA,
        creado_por=(usuario or "")[:200],
        facturas_en_lista=facturas_en_lista,
        # Un acta ya empezada trae sus firmas: se siguen usando.
        firmas=_firmas_a_texto(resultado.acta.firmas) if resultado.acta.firmas else None,
    )
    db.add(mesa)
    db.flush()

    # 24-10-2026: cada renglón preguntaba a la base dos veces (la contabilidad
    # y la glosa del motor), con una búsqueda «factura LIKE '%…%'» que no
    # puede usar índice y recorre todo el historial. Con la hoja del 22-10
    # eran 22.367 consultas: 20,7 s con un historial de 30.000 glosas, y en el
    # PC, con el historial de verdad, más (por eso pasaba de los 100 s). La
    # misma pareja factura-código da la misma respuesta, así que se pregunta
    # una vez por pareja.
    ya_preguntado: dict[tuple[str, str], tuple] = {}
    for orden, linea in enumerate(resultado.acta.lineas):
        clave = armador.clave_factura(linea.factura)
        pareja = (clave, linea.cod_glosa)
        if pareja not in ya_preguntado:
            ya_preguntado[pareja] = (
                _contables_de(db, clave, linea.cod_glosa),
                glosa_del_motor(db, clave, linea.cod_glosa),
            )
        (centro, cuenta, concepto), glosa_id = ya_preguntado[pareja]
        db.add(
            MesaLineaRecord(
                mesa_id=mesa.id,
                orden=orden,
                glosa_id=glosa_id,
                item=linea.item,
                radicado=linea.radicado[:60],
                factura=linea.factura[:50],
                factura_clave=clave[:30],
                fecha_factura=linea.fecha_factura[:20],
                cod_glosa=linea.cod_glosa[:12],
                descripcion=linea.descripcion,
                valor_factura=linea.valor_factura,
                glosa_inicial=linea.glosa_inicial,
                tipificacion=linea.tipificacion[:30],
                tipo_glosa=linea.tipo_glosa[:30],
                valor_aceptado_tramite=_dinero(linea.valor_aceptado_tramite),
                abogado=(linea.abogado or "")[:200] or None,
                acepta_ips=_dinero(linea.acepta_ips),
                levanta_entidad=_dinero(linea.levanta_entidad),
                ratificado=_dinero(linea.ratificado),
                texto_conciliacion=(linea.texto_conciliacion or "")[:2000] or None,
                # Si el texto lo armó el motor, se le saca el concepto: así,
                # si después cambia el valor, la frase se rehace con él. Un
                # texto escrito a mano se deja como está (ver `_lo_guardado`).
                concepto_conciliacion=(
                    (leer_lo_escrito(linea.texto_conciliacion)[0] or "")[:1000]
                    if es_frase_armada(linea.texto_conciliacion)
                    else ""
                )
                or None,
                valor_refacturar=_dinero(linea.valor_refacturar),
                nota_credito_previa=(linea.nota_credito_previa or "")[:4000] or None,
                valor_nc_previa=_dinero(linea.valor_nc_previa),
                datos_consulta=consulta_a_texto(getattr(linea, "datos_consulta", None)),
                aviso=_aviso_del_renglon(linea, avisos),
                # Lo que traiga el acta empezada manda; si no, lo del DGH.
                centro_costo=((_sabido(linea.centro_costo) or centro)[:200]) or None,
                cuenta_contable=((_sabido(linea.cuenta_contable) or cuenta)[:30]) or None,
                concepto_nota=concepto[:10] or None,
            )
        )
    db.commit()
    db.refresh(mesa)
    logger.info(
        f"[MESA] abierta id={mesa.id} acta={mesa.numero_acta} "
        f"lineas={len(resultado.acta.lineas)} por={usuario}"
    )
    _unir_con_la_agenda(db, mesa, usuario)
    return mesa


def _unir_con_la_agenda(db: Any, mesa: MesaConciliacionRecord, usuario: str = "") -> dict:
    """PN-48 (Yesid, 19-11-2026, sobre P-222): «Al armar la mesa en pantalla, el
    motor busca la mesa agendada de esa entidad y esa fecha y las une sola».

    Unirla es un extra: si falla, la mesa queda abierta igual y se anota."""
    from app.services.agenda_conciliaciones import unir_con_su_mesa_agendada

    try:
        hecho = unir_con_su_mesa_agendada(db, mesa, usuario)
    except Exception as e:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass  # adorno: deshacer lo que ya falló; el error se dice abajo
        logger.warning(f"[MESA] no se pudo unir la mesa {mesa.id} con la agenda: {e}")
        return {"estado": "error", "agenda_id": None, "candidatas": 0}
    if hecho.get("estado") == "unida":
        logger.info(f"[MESA] mesa {mesa.id} unida con la agenda {hecho['agenda_id']} por={usuario}")
    return hecho


def _decidido(linea: Any) -> bool:
    """El renglón ya tiene algo decidido en la mesa."""
    return bool(
        (linea.acepta_ips or 0) > _TOL
        or (linea.levanta_entidad or 0) > _TOL
        or (linea.ratificado or 0) > _TOL
        or (linea.texto_conciliacion or "").strip()
    )


def sin_decidir(linea: Any) -> bool:
    """El renglón está «sin decidir», con la misma regla que la pantalla de
    la mesa (`mesaSinDecidir` en static/index.html): nada aceptado, nada
    levantado, nada ratificado ni escrito, y algo que conciliar.

    24-10-2026, revisión en contra: el expediente y la carpeta mostraban ese
    renglón como «ratificado $0» al cerrar la mesa, aunque la mesa lo pinta
    «sin decidir». La frase de solo refacturar no cuenta como decisión,
    igual que en la pantalla (19-10-2026).
    """
    texto = (linea.texto_conciliacion or "").strip()
    if texto and _SOLO_REFACTURA.match(_sin_tildes(texto)):
        texto = ""
    decidido = (
        (linea.acepta_ips or 0) > _TOL
        or (linea.levanta_entidad or 0) > _TOL
        or (linea.ratificado or 0) > _TOL
        or bool(texto)
    )
    return not decidido and (linea.por_conciliar or 0) > _TOL


def consulta_a_texto(datos: Optional[dict]) -> Optional[str]:
    """Los datos de consulta de un renglón, para guardarlos (JSON)."""
    return json.dumps(datos, ensure_ascii=False) if datos else None


def consulta_de(linea: Any) -> dict:
    """Los datos de consulta guardados en un renglón de la mesa, o {}.

    Lo demás que trae la hoja de trabajo (ratificación, saldo, fechas…):
    solo para que el gestor lo mire. No entra en ninguna cuenta (MC-20/21).
    """
    texto = getattr(linea, "datos_consulta", None)
    if not texto:
        return {}
    try:
        datos = json.loads(texto)
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def consulta_para_la_pantalla(lineas: list[Any]) -> tuple[list[str], dict[int, list]]:
    """Los datos de consulta de la mesa, compactos para la pantalla.

    Los títulos van UNA vez (en el orden en que aparecen en la hoja) y cada
    renglón lleva solo sus valores en ese orden. Repetir los títulos en cada
    renglón sumaba unos 7 MB a una mesa de 11.239 renglones (23-10-2026).
    """
    titulos: list[str] = []
    posicion: dict[str, int] = {}
    por_linea: dict[int, dict] = {}
    for linea in lineas:
        datos = consulta_de(linea)
        if not datos:
            continue
        por_linea[linea.id] = datos
        for titulo in datos:
            if titulo not in posicion:
                posicion[titulo] = len(titulos)
                titulos.append(titulo)
    valores = {lid: [datos.get(t) for t in titulos] for lid, datos in por_linea.items()}
    return titulos, valores


def completar_con_hoja(db: Any, mesa_id: int, lineas_hoja: list[LineaActa]) -> dict:
    """Completa una mesa YA abierta con lo que la hoja de trabajo trae y la
    mesa no tenía: lo aceptado en la glosa inicial y la nota crédito que la
    factura ya tiene. Lo decidido en la mesa no se borra.

    Caso real (13-10-2026): la mesa de NUEVA EPS, de 1.299 renglones, se
    abrió antes de que el motor reconociera la columna «VALOR ACEPTADO POR
    IPS EN RTA TRAMITE GLOSA INICIAL», y quedó con lo aceptado en cero. Volver
    a abrirla habría obligado a repetir lo que ya se había trabajado.

    Cada renglón de la hoja se empareja con el de la mesa por factura, código
    y valor glosado (y en orden, si hay dos iguales). Solo se llena: un valor
    que la hoja trae en cero o en blanco no borra lo que la mesa ya tenía. Si
    cambia lo aceptado en la glosa inicial de un renglón que ya se decidió,
    el ratificado se vuelve a calcular como siempre (lo por conciliar menos
    lo aceptado y lo levantado) y la frase se rehace. Lo
    aceptado y lo levantado NO se tocan: si ahora suman más de lo que queda
    por conciliar, el renglón se devuelve en `revisar` para que una persona
    decida, porque puede ser una glosa que se iba a aceptar dos veces.
    """
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    if mesa.estado == MESA_CERRADA:
        return {"estado": "cerrada", "detalle": "Esta mesa ya se cerró: no admite cambios."}

    def clave(factura: str, glosa: float) -> tuple:
        return (armador.clave_factura(factura), round(glosa or 0.0))

    de_la_hoja: dict[tuple, list[LineaActa]] = {}
    for x in lineas_hoja:
        de_la_hoja.setdefault(clave(x.factura, x.glosa_inicial), []).append(x)

    actualizados = 0
    codigos = 0
    sin_pareja: list[dict] = []
    revisar: list[dict] = []
    a_mano: list[dict] = []
    for linea in lineas_de(db, mesa_id):
        candidatos = de_la_hoja.get(clave(linea.factura, linea.glosa_inicial)) or []
        cod = (linea.cod_glosa or "").upper()
        hoja = next((x for x in candidatos if (x.cod_glosa or "").upper() == cod), None)
        if hoja is None and not cod:
            # La mesa se abrió sin el código (los del manual anterior, «208»,
            # no se leían): se empareja por factura y valor, en orden.
            hoja = next(iter(candidatos), None)
        if hoja is None:
            sin_pareja.append(
                {"item": linea.item, "factura": linea.factura, "cod_glosa": linea.cod_glosa}
            )
            continue
        candidatos.remove(hoja)
        antes = (
            round(linea.valor_aceptado_tramite or 0.0, 2),
            linea.nota_credito_previa or "",
            round(linea.valor_nc_previa or 0.0, 2),
            linea.abogado or "",
            linea.cod_glosa or "",
        )
        if not cod and hoja.cod_glosa:
            linea.cod_glosa = hoja.cod_glosa[:12]
            if not linea.tipificacion and hoja.tipificacion:
                linea.tipificacion = hoja.tipificacion[:30]
            if not linea.tipo_glosa and hoja.tipo_glosa:
                linea.tipo_glosa = hoja.tipo_glosa[:30]
            if linea.tipo_glosa and armador._MARCA_FALTA_HUMANO not in linea.tipo_glosa:
                linea.aviso = None
            codigos += 1
        # Completar es llenar, nunca borrar: una hoja que no trae la columna
        # (otra versión, otro formato) no pone en cero lo que ya se sabía.
        aceptado = _dinero(min(hoja.valor_aceptado_tramite, hoja.glosa_inicial))
        # Lo que una persona escribió en «Por conciliar» manda sobre la hoja;
        # si la hoja dice otra cosa, se avisa (no se descarta en silencio).
        if aceptado > _TOL and not linea.por_conciliar_a_mano:
            linea.valor_aceptado_tramite = aceptado
        elif (
            linea.por_conciliar_a_mano
            # Una hoja sin la columna (aceptado en cero) no dice nada.
            and aceptado > _TOL
            and abs(aceptado - (linea.valor_aceptado_tramite or 0.0)) > _TOL
        ):
            a_mano.append(
                {
                    "item": linea.item,
                    "factura": linea.factura,
                    "cod_glosa": linea.cod_glosa,
                    "aceptado_en_la_hoja": aceptado,
                    "por_conciliar_en_la_mesa": linea.por_conciliar,
                }
            )
        if hoja.nota_credito_previa:
            linea.nota_credito_previa = hoja.nota_credito_previa[:4000]
        if (hoja.valor_nc_previa or 0) > _TOL:
            linea.valor_nc_previa = _dinero(hoja.valor_nc_previa)
        if not linea.abogado and hoja.abogado:
            linea.abogado = hoja.abogado[:200]
        # Los datos de consulta se juntan título por título: lo que trae la
        # hoja de ahora manda, y lo que no trae (otra versión de la hoja, un
        # «#N/A») se queda como estaba. Completar es llenar, nunca borrar.
        # No cuentan como «actualizado»: el parte habla de lo que cambia
        # cifras o decisiones, y esto no cambia ninguna.
        nuevos = getattr(hoja, "datos_consulta", None)
        if nuevos:
            linea.datos_consulta = consulta_a_texto({**consulta_de(linea), **nuevos})
        despues = (
            round(linea.valor_aceptado_tramite or 0.0, 2),
            linea.nota_credito_previa or "",
            round(linea.valor_nc_previa or 0.0, 2),
            linea.abogado or "",
            linea.cod_glosa or "",
        )
        if despues == antes:
            continue
        actualizados += 1
        # Solo lo aceptado en la glosa inicial cambia lo que entra a la mesa:
        # la nota crédito, el abogado o el código no tocan lo decidido.
        if despues[0] != antes[0] and _decidido(linea):
            linea.ratificado = round(
                max(
                    0.0,
                    linea.por_conciliar
                    - (linea.acepta_ips or 0.0)
                    - (linea.levanta_entidad or 0.0),
                ),
                2,
            )
            _rehacer_texto(linea, tipo_de_entidad(mesa))
            if linea.pendiente < -_TOL:
                revisar.append(
                    {
                        "item": linea.item,
                        "factura": linea.factura,
                        "cod_glosa": linea.cod_glosa,
                        "aceptado_en_glosa_inicial": linea.valor_aceptado_tramite,
                        "acepta_ips": linea.acepta_ips or 0.0,
                        "levanta_entidad": linea.levanta_entidad or 0.0,
                        "de_mas": round(-linea.pendiente, 2),
                    }
                )
    db.commit()
    lineas = lineas_de(db, mesa_id)
    logger.info(
        f"[MESA] completada con la hoja id={mesa_id} actualizados={actualizados} "
        f"sin_pareja={len(sin_pareja)} revisar={len(revisar)}"
    )
    return {
        "estado": "completada",
        "renglones": len(lineas),
        "actualizados": actualizados,
        "con_aceptado_en_glosa_inicial": sum(
            1 for x in lineas if (x.valor_aceptado_tramite or 0) > _TOL
        ),
        "aceptado_en_glosa_inicial": round(sum(x.valor_aceptado_tramite or 0.0 for x in lineas), 2),
        "facturas_con_nota_credito": len(
            {x.factura_clave for x in lineas if x.nota_credito_previa}
        ),
        "codigos_completados": codigos,
        "sin_pareja": sin_pareja[:200],
        "total_sin_pareja": len(sin_pareja),
        "revisar": revisar[:200],
        "total_revisar": len(revisar),
        # «Por conciliar» escrito en la mesa que no se cambió, aunque la
        # hoja diga otro aceptado (13-10-2026).
        "a_mano": a_mano[:200],
        "total_a_mano": len(a_mano),
    }


# ═══════════════════════════════════════════════════════════════════════
#  Trabajar la mesa
# ═══════════════════════════════════════════════════════════════════════


def lineas_de(db: Any, mesa_id: int) -> list[MesaLineaRecord]:
    return (
        db.query(MesaLineaRecord)
        .filter(MesaLineaRecord.mesa_id == mesa_id)
        .order_by(MesaLineaRecord.orden.asc())
        .all()
    )


def guardar_linea(db: Any, mesa_id: int, linea_id: int, cambios: dict, usuario: str = "") -> dict:
    """Guarda lo que el auditor escribió en un renglón, mientras negocia.

    Solo se tocan los campos editables: el valor objetado y el código de
    glosa vienen del archivo de la EPS y cambiarlos haría que el acta deje
    de cuadrar con lo que la EPS mandó.

    NO se impide repartir de más. En una mesa se tantea, se corrige y se
    vuelve atrás; bloquear el renglón a mitad de una negociación estorba.
    Lo que sí se devuelve es el pendiente al instante, para que el descuadre
    se vea mientras pasa — y el `revisar()` del acta lo atrapa al cerrar.
    """
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    if mesa.estado == MESA_CERRADA:
        return {"estado": "cerrada", "detalle": "Esta mesa ya se cerró: no admite cambios."}

    linea = (
        db.query(MesaLineaRecord)
        .filter(MesaLineaRecord.id == linea_id)
        .filter(MesaLineaRecord.mesa_id == mesa_id)
        .first()
    )
    if linea is None:
        return {"estado": "no_existe_linea"}

    # «Por conciliar» escrito a mano (Yesid, 13-10-2026: «que se deje
    # modificar el valor sin exceder el valor del ítem glosado»). Se valida
    # antes de tocar nada: un error no deja el renglón a medio guardar.
    por_conciliar_nuevo: Optional[float] = None
    if "por_conciliar" in cambios:
        por_conciliar_nuevo, problema = _leer_por_conciliar(
            cambios["por_conciliar"], linea.glosa_inicial or 0.0
        )
        if problema:
            return {"estado": "invalido", "detalle": problema}

    for campo in CAMPOS_EDITABLES:
        if campo not in cambios:
            continue
        valor = cambios[campo]
        if campo in _CAMPOS_DINERO:
            setattr(linea, campo, _dinero(valor))
        elif campo == "texto_conciliacion":
            # Lo escrito es el concepto (o un texto entero que ya empieza por
            # «EN CONCILIACION»): la frase del acta se arma abajo.
            concepto, libre = leer_lo_escrito(valor)
            linea.concepto_conciliacion = (concepto or "")[:1000] or None
            linea.texto_conciliacion = (libre or "")[:2000] or None
        else:
            texto = str(valor or "").strip()
            setattr(linea, campo, texto[:200] or None)

    # Lo glosado no cambia: lo que no entra a la mesa queda como aceptado en
    # la glosa inicial, y el acta sigue cuadrando (glosa = aceptado + por
    # conciliar). La marca evita que «Completar con la hoja» lo vuelva atrás.
    cambia_lo_que_entra = False
    if por_conciliar_nuevo is not None:
        aceptado = round((linea.glosa_inicial or 0.0) - por_conciliar_nuevo, 2)
        cambia_lo_que_entra = abs(aceptado - (linea.valor_aceptado_tramite or 0.0)) > _TOL
        # Escribir el mismo valor no lo vuelve «a mano»: la hoja sigue mandando.
        if cambia_lo_que_entra:
            linea.valor_aceptado_tramite = aceptado
            linea.por_conciliar_a_mano = 1

    # El ratificado se calcula solo, como en el modelo 2026 (decisión de
    # Yesid, 06-10-2026): lo que entró a la mesa menos lo que acepta la IPS y
    # lo que levanta la EPS. Se calcula apenas se escribe algo en el renglón
    # —un valor o el texto de lo acordado—, y solo si no lo mandaron escrito
    # («Ratifica todo» sí lo manda). Un renglón sin tocar sigue sin decidir;
    # si ya estaba decidido y cambia lo que entra a la mesa, se recalcula.
    decide = ("acepta_ips", "levanta_entidad", "texto_conciliacion")
    recalcula = any(c in cambios for c in decide) or (cambia_lo_que_entra and _decidido(linea))
    if recalcula and "ratificado" not in cambios:
        linea.ratificado = round(
            max(
                0.0,
                linea.por_conciliar - (linea.acepta_ips or 0.0) - (linea.levanta_entidad or 0.0),
            ),
            2,
        )

    # La frase del acta se vuelve a armar cada vez que cambia lo decidido
    # o lo escrito (13-10-2026): el valor de la frase es el de «Acepta IPS».
    # «Refacturar» también va en la frase desde el 19-10-2026 (MC-13).
    quien = tipo_de_entidad(mesa)
    if recalcula or "ratificado" in cambios or "valor_refacturar" in cambios:
        _rehacer_texto(linea, quien)

    # Si el auditor resolvió lo que faltaba, el aviso ya no aplica.
    if linea.tipo_glosa and armador._MARCA_FALTA_HUMANO not in (linea.tipo_glosa or ""):
        linea.aviso = None
    linea.actualizado_por = (usuario or "")[:200]
    db.commit()
    return {
        "estado": "guardada",
        "linea_id": linea.id,
        # Lo que quedó guardado, ya leído en pesos: la pantalla lo muestra
        # así para que el auditor vea al instante cómo se entendió lo escrito.
        "valores": {c: getattr(linea, c) or 0.0 for c in _CAMPOS_DINERO},
        "por_conciliar": linea.por_conciliar,
        "valor_aceptado_tramite": linea.valor_aceptado_tramite or 0.0,
        "por_conciliar_a_mano": bool(linea.por_conciliar_a_mano),
        "pendiente": linea.pendiente,
        "repartido": round(
            (linea.acepta_ips or 0) + (linea.levanta_entidad or 0) + (linea.ratificado or 0), 2
        ),
        # La frase como sale en el acta, igual que en el JSON de la mesa.
        "texto_conciliacion": texto_del_acta(linea, quien),
        "frase_armada": es_frase_armada(texto_del_acta(linea, quien)),
        "concepto_conciliacion": linea.concepto_conciliacion or "",
        **estado_del_texto(linea),
    }


def resumen(db: Any, mesa_id: int) -> dict:
    """Las cifras de la mesa, para el encabezado de la pantalla."""
    return _cifras_de(lineas_de(db, mesa_id))


def resumenes(db: Any, mesa_ids: list[int]) -> dict[int, dict]:
    """Las cifras de varias mesas, con una sola consulta (la lista de mesas).

    08-12-2026 (Fase 4.3 de la auditoría, `docs/AUDITORIA_DEL_MOTOR_07122026.md`): la
    lista de mesas pedía los renglones de cada mesa por aparte, una consulta más por mesa
    (12 con 10 mesas, 42 con 40). Aquí van todos de una vez, cada mesa con sus renglones
    en el mismo orden que `lineas_de`, y cada una sale con las mismas cifras que
    `resumen`. Una mesa sin renglones sale en cero, como en `resumen`.

    Solo se traen las columnas que usan las cifras (`_COLUMNAS_DE_LAS_CIFRAS`). Los textos
    largos de cada renglón (la descripción, los datos de la consulta, el texto de la
    conciliación) no hacen falta, y con 50 o 200 mesas juntas pesarían en memoria.
    """
    from sqlalchemy.orm import load_only

    por_mesa: dict[int, list[MesaLineaRecord]] = {m: [] for m in mesa_ids}
    if por_mesa:
        filas = (
            db.query(MesaLineaRecord)
            .options(load_only(*_COLUMNAS_DE_LAS_CIFRAS))
            .filter(MesaLineaRecord.mesa_id.in_(list(por_mesa)))
            .order_by(MesaLineaRecord.mesa_id.asc(), MesaLineaRecord.orden.asc())
            .all()
        )
        for x in filas:
            por_mesa[x.mesa_id].append(x)
    return {m: _cifras_de(lineas) for m, lineas in por_mesa.items()}


_COLUMNAS_DE_LAS_CIFRAS = (
    MesaLineaRecord.mesa_id,
    MesaLineaRecord.orden,
    MesaLineaRecord.factura_clave,
    MesaLineaRecord.glosa_inicial,
    MesaLineaRecord.valor_aceptado_tramite,
    MesaLineaRecord.valor_refacturar,
    MesaLineaRecord.acepta_ips,
    MesaLineaRecord.levanta_entidad,
    MesaLineaRecord.ratificado,
    MesaLineaRecord.aviso,
    MesaLineaRecord.cuenta_contable,
    MesaLineaRecord.nota_credito_previa,
)


def _cifras_de(lineas: list[MesaLineaRecord]) -> dict:
    """Las cifras de los renglones de una mesa (las usan `resumen` y `resumenes`).

    Si se agrega una cifra que lea otra columna del renglón, esa columna va también en
    `_COLUMNAS_DE_LAS_CIFRAS`: si no, la lista de mesas la pediría a la base renglón por
    renglón, y la prueba de los listados lo nota.
    """
    suma = lambda campo: round(sum(getattr(x, campo) or 0.0 for x in lineas), 2)  # noqa: E731
    return {
        "lineas": len(lineas),
        "facturas": len({x.factura_clave for x in lineas}),
        "glosado": suma("glosa_inicial"),
        "aceptado_en_tramite": suma("valor_aceptado_tramite"),
        "por_conciliar": round(sum(x.por_conciliar for x in lineas), 2),
        "valor_refacturar": suma("valor_refacturar"),
        "acepta_ips": suma("acepta_ips"),
        "levanta_entidad": suma("levanta_entidad"),
        "ratificado": suma("ratificado"),
        "pendiente": round(sum(x.pendiente for x in lineas), 2),
        "sin_repartir": sum(1 for x in lineas if x.pendiente > 0.009),
        # Los que reparten más de lo que entró a la mesa: con uno así el acta
        # no cuadra, y al cerrar se avisa (17-11-2026, recorrido, paso 11).
        "de_mas": sum(1 for x in lineas if x.pendiente < -0.009),
        "con_aviso": sum(1 for x in lineas if x.aviso),
        "sin_contables": sum(1 for x in lineas if not x.cuenta_contable),
        "facturas_con_nota_credito": len(
            {x.factura_clave for x in lineas if x.nota_credito_previa}
        ),
    }


# ═══════════════════════════════════════════════════════════════════════
#  Cerrar y generar
# ═══════════════════════════════════════════════════════════════════════


def a_acta(db: Any, mesa: MesaConciliacionRecord) -> Acta:
    """La mesa, en las estructuras que ya entiende el resto del módulo."""
    quien = tipo_de_entidad(mesa)
    cerrada = mesa.estado == MESA_CERRADA
    lineas = [
        LineaActa(
            fila_excel=0,
            item=x.item or str(n + 1),
            radicado=x.radicado or "",
            factura=x.factura or "",
            fecha_factura=x.fecha_factura or "",
            tipo_glosa=x.tipo_glosa or "",
            tipificacion=x.tipificacion or "",
            cod_glosa=x.cod_glosa or "",
            descripcion=x.descripcion or "",
            valor_factura=x.valor_factura or 0.0,
            glosa_inicial=x.glosa_inicial or 0.0,
            pendiente=x.pendiente,
            acepta_ips=x.acepta_ips or 0.0,
            levanta_entidad=x.levanta_entidad or 0.0,
            ratificado=x.ratificado or 0.0,
            texto_conciliacion=texto_del_acta(x, quien, cerrada),
            # Las columnas del modelo 2026 que deben ir llenas (Yesid,
            # 06-10-2026). La observación de la nota crédito es el texto de
            # la conciliación cuando el hospital acepta algo, como en el
            # acta N° 868; el centro de costo y la cuenta salen del DGH, y
            # si no se saben se escribe N/A, como en esa misma acta.
            observacion_nc=texto_del_acta(x, quien, cerrada) if (x.acepta_ips or 0) > 0 else "",
            abogado=x.abogado or "",
            valor_aceptado_tramite=x.valor_aceptado_tramite or 0.0,
            centro_costo=x.centro_costo or "N/A",
            cuenta_contable=x.cuenta_contable or "N/A",
            valor_refacturar=x.valor_refacturar or 0.0,
        )
        for n, x in enumerate(lineas_de(db, mesa.id))
    ]
    return Acta(
        nit=mesa.nit or "",
        razon_social=mesa.razon_social or "",
        periodo=mesa.periodo or "",
        cantidad_facturas_declarada=len({x.factura for x in lineas}),
        valor_a_conciliar_declarado=round(sum(x.por_conciliar for x in lineas), 2),
        lineas=lineas,
        firmas=firmas_de(mesa),
    )


# ═══════════════════════════════════════════════════════════════════════
#  Las firmas del acta
# ═══════════════════════════════════════════════════════════════════════


def _firmas_a_texto(firmas: list[dict]) -> str:
    limpias = []
    for n in range(len(CASILLAS_DE_FIRMA)):
        firma = firmas[n] if n < len(firmas) and isinstance(firmas[n], dict) else {}
        limpias.append({d: str(firma.get(d) or "").strip()[:200] for d in _DATOS_DE_FIRMA})
    return json.dumps(limpias, ensure_ascii=False)


def firmas_de(mesa: MesaConciliacionRecord) -> list[dict]:
    """Las cuatro firmas de la mesa, siempre cuatro (vacías si no hay)."""
    try:
        guardadas = json.loads(mesa.firmas or "[]")
    except (TypeError, ValueError):
        guardadas = []
    return json.loads(_firmas_a_texto(guardadas if isinstance(guardadas, list) else []))


def guardar_firmas(db: Any, mesa_id: int, firmas: list[dict], usuario: str = "") -> dict:
    """Quién firma el acta. Se puede escribir también con la mesa cerrada:
    las firmas no cambian ninguna cifra, y a veces se saben al final."""
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    mesa.firmas = _firmas_a_texto(firmas)
    db.commit()
    logger.info(f"[MESA] firmas de la mesa {mesa_id} por={usuario}")
    return {"estado": "guardadas", "firmas": firmas_de(mesa)}


# ═══════════════════════════════════════════════════════════════════════
#  Los datos del acta (el encabezado)
# ═══════════════════════════════════════════════════════════════════════
# CASO REAL (06-10-2026, acta 14): la mesa se abrió con la hoja de S.O.S.,
# que no trae NIT ni entidad, y sin escribirlos en la pantalla. No había
# dónde ponerlos después: el Excel y el PDF salían con el NIT, la razón
# social, el número de acta, la fecha y el periodo en blanco.
_DATOS_DEL_ACTA: tuple[tuple[str, str, int], ...] = (
    ("nit", "NIT", 30),
    ("razon_social", "razón social", 300),
    ("numero_acta", "número de acta", 60),
    ("fecha_conciliacion", "fecha de la conciliación", 0),
    ("periodo", "periodo", 60),
)


# ── El nombre del archivo del acta (14-10-2026) ──
# La gestión documental de SINAC fija cómo se nombran las actas: «ACTA Nº 859
# ESE HUS - PREVISORA.pdf», con el símbolo «Nº» y ningún otro («Queda
# prohibido el uso de variantes como Nª, N, NUMERO, #, N.»). Yesid lo pidió
# para lo que se descarga de la mesa, «tanto el PDF como el Excel».
_FORMAS_LEGALES = re.compile(r"(?<![\w.])(S\.?\s?A\.?\s?S\.?|S\.?\s?A\.?|LTDA\.?)(?![\w.])", re.I)
_PROHIBIDO_EN_ARCHIVOS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def nombre_corto_sugerido(razon_social: str) -> str:
    """La razón social sin la forma legal: «CLINICA CHICAMOCHA S.A.» →
    «CLINICA CHICAMOCHA». Lo demás no se adivina: el nombre corto que usa el
    área («CHICAMOCHA», «PREVISORA») se escribe en «Datos del acta»."""
    limpio = _FORMAS_LEGALES.sub(" ", _en_mayuscula(razon_social))
    return re.sub(r"\s+", " ", limpio).strip(" .,-")


def nombre_de_archivo_del_acta(
    numero_acta: str, razon_social: str, nombre_corto: str = "", sufijo: str = ""
) -> str:
    """«ACTA Nº 899 ESE HUS - CHICAMOCHA», sin la extensión. Lo usan la mesa
    y «Armar y descargar acta»."""
    from app.services.acta_conciliacion_excel import numero_de_acta_limpio

    def limpio(texto: str) -> str:
        return re.sub(r"\s+", " ", _PROHIBIDO_EN_ARCHIVOS.sub(" ", texto)).strip(" .-")

    numero = limpio(numero_de_acta_limpio(numero_acta)) or "SIN NUMERO"
    entidad = (nombre_corto or "").strip() or nombre_corto_sugerido(razon_social)
    cola = f" - {limpio(sufijo)}" if sufijo else ""
    inicio = f"ACTA Nº {numero} ESE HUS - "
    # Se recorta la entidad, no el final: «- OPTIMIZADA» no se pierde.
    entidad = limpio(limpio(entidad.upper())[: max(10, 150 - len(inicio) - len(cola))])
    return inicio + (entidad or "ENTIDAD") + cola


def nombre_del_archivo(mesa: MesaConciliacionRecord, sufijo: str = "") -> str:
    """El nombre de los archivos del acta de esta mesa (sin la extensión)."""
    return nombre_de_archivo_del_acta(
        mesa.numero_acta or "", mesa.razon_social or "", mesa.nombre_corto or "", sufijo
    )


def faltan_en_el_acta(mesa: MesaConciliacionRecord) -> list[str]:
    """Los datos del encabezado que siguen en blanco, dichos en palabras."""
    return [rotulo for campo, rotulo, _ in _DATOS_DEL_ACTA if not getattr(mesa, campo)]


def guardar_encabezado(db: Any, mesa_id: int, datos: dict, usuario: str = "") -> dict:
    """Escribe los datos del acta. Solo cambia los que llegan; un texto vacío
    deja la casilla en blanco. Se puede también con la mesa cerrada: no
    cambian ninguna cifra, y el acta se firma después de cerrar."""
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    tipo_antes = tipo_de_entidad(mesa)
    for campo, _rotulo, largo in _DATOS_DEL_ACTA:
        if campo not in datos:
            continue
        valor = datos[campo]
        if campo == "fecha_conciliacion":
            mesa.fecha_conciliacion = (
                datetime.combine(valor, datetime.min.time()) if valor else None
            )
        elif campo == "numero_acta":
            # «N° 899» → «899»: el «Nº» lo pone el acta (gestión documental SINAC).
            mesa.numero_acta = numero_de_acta_limpio(valor)[:largo] or None
        else:
            setattr(mesa, campo, str(valor or "").strip()[:largo] or None)
    if "nombre_corto" in datos:
        mesa.nombre_corto = _en_mayuscula(datos["nombre_corto"])[:80] or None
    if "tipo_entidad" in datos and mesa.estado != MESA_CERRADA:
        # EPS o ASEGURADORA (MC-15). Vacío: el que diga la razón social.
        # Con la mesa cerrada no cambia: sus frases ya se firmaron.
        escogido = _en_mayuscula(datos["tipo_entidad"])
        mesa.tipo_entidad = escogido if escogido in TIPOS_DE_ENTIDAD else None
    tipo_ahora = tipo_de_entidad(mesa)
    frases_cambian = tipo_ahora != tipo_antes and mesa.estado != MESA_CERRADA
    if frases_cambian:
        # Lo guardado queda con la palabra de hoy (lo que se ve y el acta la
        # toman de `texto_del_acta`, que ya la usa).
        for linea in lineas_de(db, mesa_id):
            if _decidido(linea) or (linea.valor_refacturar or 0.0) > _TOL:
                _rehacer_texto(linea, tipo_ahora)
    db.commit()
    logger.info(f"[MESA] datos del acta de la mesa {mesa_id} por={usuario}")
    # PN-48: con la fecha o la entidad recién escritas, se busca su mesa agendada.
    if any(k in datos for k in ("fecha_conciliacion", "nit", "razon_social", "nombre_corto")):
        _unir_con_la_agenda(db, mesa, usuario)
    from app.services.agenda_conciliaciones import de_la_mesa

    return {
        "estado": "guardado",
        "agenda": de_la_mesa(db, mesa),
        "faltan": faltan_en_el_acta(mesa),
        "nombre_del_archivo": nombre_del_archivo(mesa),
        "nombre_corto": mesa.nombre_corto or "",
        "nombre_corto_sugerido": nombre_corto_sugerido(mesa.razon_social or ""),
        **datos_del_tipo_de_entidad(mesa),
        # La pantalla vuelve a pedir la mesa para mostrar las frases nuevas.
        "frases_cambian": frases_cambian,
    }


def datos_del_tipo_de_entidad(mesa: Any) -> dict:
    """Lo que la pantalla muestra en la casilla EPS / ASEGURADORA, y de dónde salió
    la sugerencia (P-73)."""
    sugerencia = sugerencia_del_tipo_de_entidad(
        mesa.razon_social or "", getattr(mesa, "nit", "") or ""
    )
    return {
        "tipo_entidad": (mesa.tipo_entidad or "") if mesa.tipo_entidad in TIPOS_DE_ENTIDAD else "",
        "tipo_entidad_efectivo": tipo_de_entidad(mesa),
        "tipo_entidad_sugerido": sugerencia["tipo"],
        "tipo_entidad_sugerido_por": sugerencia["por"],
    }


def firmantes_usados(db: Any, nit: str = "", limite: int = 200) -> dict:
    """Quién ha firmado antes, para escogerlo en vez de escribirlo otra vez.

    Las del hospital, de todas las mesas; las de la entidad, solo de las
    mesas con esa misma entidad (por NIT): el auditor de una EPS no firma
    por otra.
    """
    mesas = (
        db.query(MesaConciliacionRecord.nit, MesaConciliacionRecord.firmas)
        .filter(MesaConciliacionRecord.firmas.isnot(None))
        # Una mesa eliminada (de prueba, repetida) no propone firmantes.
        .filter(MesaConciliacionRecord.estado != MESA_ELIMINADA)
        .order_by(MesaConciliacionRecord.id.desc())
        .limit(limite)
        .all()
    )
    hospital: dict[str, dict] = {}
    entidad: dict[str, dict] = {}
    nit = (nit or "").strip()
    for nit_mesa, texto in mesas:
        firmas = firmas_de(MesaConciliacionRecord(firmas=texto))
        for n, firma in enumerate(firmas):
            clave = firma["nombre"].upper()
            if not clave:
                continue
            if n < 2:
                hospital.setdefault(clave, firma)
            elif nit and (nit_mesa or "").strip() == nit:
                entidad.setdefault(clave, firma)
    return {"hospital": list(hospital.values()), "entidad": list(entidad.values())}


def cerrar(db: Any, mesa_id: int, usuario: str = "") -> dict:
    """Congela la mesa y aprende lo que decidió una persona.

    Cerrar no exige que todo esté repartido: hay actas que quedan con
    renglones pendientes a propósito, para una segunda sesión. Lo que sí se
    hace es decir cuántos quedaron, para que nadie cierre sin enterarse.
    """
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    if mesa.estado == MESA_CERRADA:
        return {"estado": "ya_cerrada"}

    cifras = resumen(db, mesa_id)

    # Aprender es un extra; cerrar es lo que el auditor vino a hacer. Si la
    # memoria falla —una tabla que no está, un choque de llave— la mesa se
    # cierra igual y se dice qué pasó. Al revés, el auditor termina la
    # audiencia y no puede cerrar el acta por un accesorio.
    aprendido: dict = {"nuevas": 0, "actualizadas": 0, "sin_dato": 0}
    error_memoria = ""
    try:
        aprendido = armador.aprender(
            db, a_acta(db, mesa).lineas, numero_acta=mesa.numero_acta or "", usuario=usuario
        )
    except Exception as e:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:
            pass  # adorno: deshacer lo que ya falló; el error se dice abajo
        error_memoria = f"{type(e).__name__}: {e}"
        logger.error(f"[MESA] no se pudo aprender al cerrar {mesa_id}: {error_memoria}")
        mesa = _mesa_viva(db, mesa_id)
        if mesa is None:
            return {"estado": "no_existe"}

    # Lo guardado queda igual a lo que se veía al cerrar: la mesa cerrada sale
    # con esa frase aunque la regla cambie después (19-10-2026).
    quien = tipo_de_entidad(mesa)
    for linea in lineas_de(db, mesa_id):
        if _decidido(linea):
            _rehacer_texto(linea, quien)
    mesa.estado = MESA_CERRADA
    mesa.cerrado_en = datetime.now(timezone.utc)
    mesa.cerrado_por = (usuario or "")[:200]
    db.commit()
    logger.info(f"[MESA] cerrada id={mesa_id} por={usuario} aprendido={aprendido}")
    salida = {"estado": MESA_CERRADA, "resumen": cifras, "aprendido": aprendido}
    if error_memoria:
        salida["aviso_memoria"] = (
            "La mesa quedó cerrada, pero no se pudo guardar la tipificación para "
            f"la próxima vez ({error_memoria})."
        )
    # PN-49: las glosas del motor que entraron a la mesa quedan CONCILIADAS con
    # lo que aceptó el hospital en el acta. Como lo aprendido: si falla, la mesa
    # queda cerrada igual y se dice.
    try:
        salida["glosas"] = conciliar_las_glosas(db, mesa, usuario)
    except Exception as e:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass  # adorno: deshacer lo que ya falló; el error se dice abajo
        logger.error(f"[MESA] no se pudieron conciliar las glosas de la mesa {mesa_id}: {e}")
        salida["aviso_glosas"] = (
            "La mesa quedó cerrada, pero las glosas del motor no quedaron conciliadas "
            f"({type(e).__name__}: {e}). Vuelva a abrir la mesa y ciérrela otra vez."
        )
    return salida


#: Lo que queda en el registro cuando la mesa cerrada concilia la glosa (PN-49).
ACCION_CONCILIADA_EN_MESA = "CONCILIADA_EN_MESA"


def conciliar_las_glosas(db: Any, mesa: MesaConciliacionRecord, usuario: str = "") -> dict:
    """Al cerrar la mesa, cada glosa del motor que entró a ella queda conciliada.

    19-11-2026 (PN-49). Yesid, al preguntarle qué debe pasar con la glosa al
    cerrar la mesa (P-113), escogió «CONCILIADA + valor del acta»: «La glosa
    pasa a CONCILIADA y su valor aceptado queda el que aceptó el hospital en el
    acta. Queda anotado en el historial». Hasta ese día la glosa seguía
    RATIFICADA con el valor de antes, e Inicio decía que esperaba la mesa.

    Por cada glosa con renglones en la mesa (`linea.glosa_id`):
    - lo aceptado es lo que aceptó el hospital en el acta, sumado en todos sus
      renglones: lo que aceptó al responder (`valor_aceptado_tramite`) más lo
      que aceptó en la mesa (`acepta_ips`). Lo levantado y lo ratificado no lo
      aceptó el hospital;
    - el estado pasa a CONCILIADA;
    - en el registro queda lo de antes y lo de ahora, con el acta.

    No se toca la glosa que tiene un renglón sin decidir: el acta puede quedar
    con pendientes a propósito, para otra sesión (`cerrar` no exige que todo
    esté repartido). Una glosa con nota crédito se concilia igual, porque el
    acta es lo que se firmó; pero si su valor cambió, se dice para que se
    revise la nota. Volver a cerrar la misma mesa no repite el registro si
    nada cambió.
    """
    from app.models.db import AuditLogRecord, GlosaRecord

    por_glosa: dict[int, list] = {}
    renglones_sin_glosa = 0
    for linea in lineas_de(db, mesa.id):
        if linea.glosa_id:
            por_glosa.setdefault(int(linea.glosa_id), []).append(linea)
        else:
            renglones_sin_glosa += 1
    glosas = {}
    if por_glosa:
        glosas = {
            g.id: g for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(list(por_glosa))).all()
        }
    acta = mesa.numero_acta or f"de la mesa {mesa.id}"
    conciliadas: list[int] = []
    con_pendientes: list[int] = []
    revisar_la_nota: list[dict] = []
    total = 0.0
    for glosa_id, renglones in sorted(por_glosa.items()):
        glosa = glosas.get(glosa_id)
        if glosa is None:  # la glosa ya no está (se borró): no hay qué cambiar
            continue
        if any(sin_decidir(x) for x in renglones):
            con_pendientes.append(glosa_id)
            continue
        en_el_tramite = round(sum((x.valor_aceptado_tramite or 0.0) for x in renglones), 2)
        en_la_mesa = round(sum((x.acepta_ips or 0.0) for x in renglones), 2)
        nuevo = round(en_el_tramite + en_la_mesa, 2)
        antes_estado = (glosa.estado or "").upper()
        antes_valor = round(float(glosa.valor_aceptado or 0.0), 2)
        conciliadas.append(glosa_id)
        total += nuevo
        if antes_estado == "CONCILIADA" and abs(antes_valor - nuevo) < 0.005:
            continue
        glosa.estado = "CONCILIADA"
        glosa.workflow_state = "CONCILIADA"
        glosa.valor_aceptado = nuevo
        nota = (getattr(glosa, "numero_nota_credito", None) or "").strip()
        if nota and abs(antes_valor - nuevo) >= 0.005:
            revisar_la_nota.append({"glosa_id": glosa_id, "nota": nota})
        detalle = (
            f"Se cerró la mesa de conciliación (acta {acta}). El hospital aceptó "
            f"{pesos_del_texto(en_el_tramite)} al responder y "
            f"{pesos_del_texto(en_la_mesa)} en la mesa (PN-49)."
        )
        # Dos renglones, como los demás cambios de la glosa: el del estado sale
        # también en el historial de estados (`/glosas/{id}/historial-workflow`).
        cambios = []
        if antes_estado != "CONCILIADA":
            cambios.append(("estado", antes_estado or "—", "CONCILIADA"))
        if abs(antes_valor - nuevo) >= 0.005:
            cambios.append(("valor_aceptado", pesos_del_texto(antes_valor), pesos_del_texto(nuevo)))
        for campo, antes, ahora in cambios:
            db.add(
                AuditLogRecord(
                    usuario_email=(usuario or "")[:200] or None,
                    accion=ACCION_CONCILIADA_EN_MESA,
                    tabla="glosas",
                    registro_id=glosa_id,
                    campo=campo,
                    valor_anterior=antes,
                    valor_nuevo=ahora,
                    detalle=detalle,
                )
            )
    db.commit()
    if conciliadas:
        logger.info(
            f"[MESA] mesa {mesa.id}: {len(conciliadas)} glosa(s) CONCILIADA(s), "
            f"{len(con_pendientes)} con renglones sin decidir, por={usuario}"
        )
    return {
        "conciliadas": len(conciliadas),
        "valor_aceptado": round(total, 2),
        "con_pendientes": len(con_pendientes),
        "renglones_sin_glosa": renglones_sin_glosa,
        "revisar_la_nota": revisar_la_nota,
    }


def reabrir(db: Any, mesa_id: int, usuario: str = "") -> dict:
    """Vuelve a abrir una mesa cerrada.

    Existe porque una audiencia se puede reanudar, o porque alguien cerró
    antes de tiempo. No borra lo aprendido: lo que ya se sabe, se sabe.
    """
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    mesa.estado = MESA_ABIERTA
    mesa.cerrado_en = None
    mesa.cerrado_por = None
    db.commit()
    logger.info(f"[MESA] reabierta id={mesa_id} por={usuario}")
    return {"estado": MESA_ABIERTA}


def eliminar(db: Any, mesa_id: int, usuario: str = "") -> dict:
    """Quita la mesa de la lista (Yesid, 13-10-2026: «quiero tener la opción
    para eliminar actas que ya he subido»: la lista tenía la misma mesa
    abierta dos veces y las de prueba).

    No se borra nada: renglones, soportes y comentarios quedan guardados, con
    quién la eliminó y cuándo, y `restaurar` la devuelve como estaba. Una
    mesa con trabajo de una audiencia no se pierde por un clic.
    """
    mesa = _mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    mesa.estado = MESA_ELIMINADA
    mesa.eliminada_en = datetime.now(timezone.utc)
    mesa.eliminada_por = (usuario or "")[:200]
    db.commit()
    logger.info(f"[MESA] eliminada id={mesa_id} acta={mesa.numero_acta} por={usuario}")
    return {"estado": MESA_ELIMINADA}


def restaurar(db: Any, mesa_id: int, usuario: str = "") -> dict:
    """Devuelve una mesa eliminada a la lista, como estaba: cerrada si se
    había cerrado, abierta si no."""
    mesa = db.query(MesaConciliacionRecord).filter(MesaConciliacionRecord.id == mesa_id).first()
    if mesa is None:
        return {"estado": "no_existe"}
    if mesa.estado != MESA_ELIMINADA:
        return {"estado": mesa.estado, "restaurada": False}
    mesa.estado = MESA_CERRADA if mesa.cerrado_en else MESA_ABIERTA
    mesa.eliminada_en = None
    mesa.eliminada_por = None
    db.commit()
    logger.info(f"[MESA] restaurada id={mesa_id} por={usuario}")
    return {"estado": mesa.estado, "restaurada": True}


def a_excel(db: Any, mesa: MesaConciliacionRecord, modelo: bytes) -> bytes:
    """El acta del formato oficial, con lo que se concilió en la mesa."""
    encabezado = armador.Encabezado(
        nit=mesa.nit or "",
        razon_social=mesa.razon_social or "",
        numero_acta=mesa.numero_acta or "",
        periodo=mesa.periodo or "",
        fecha_conciliacion=mesa.fecha_conciliacion.date() if mesa.fecha_conciliacion else None,
    )
    resultado = armador.Resultado(acta=a_acta(db, mesa))
    return armador.escribir_en_modelo(resultado, modelo, encabezado, marcar_pendientes=False)


def a_pdf(db: Any, mesa: MesaConciliacionRecord, modelo: bytes) -> bytes:
    """El acta en PDF, con la cara del acta N° 868.

    Se arma leyendo el mismo Excel que se descarga de la mesa: así el PDF y
    el Excel traen siempre las mismas cifras, el mismo ratificado y las
    mismas firmas, sin dos cálculos que puedan separarse.
    """
    from app.services.acta_conciliacion_excel import leer_acta
    from app.services.acta_conciliacion_pdf import pdf_acta

    return pdf_acta(leer_acta(a_excel(db, mesa, modelo)), modelo)


# ═══════════════════════════════════════════════════════════════════════
#  El detalle de un renglón: lo que hace falta para refutar en la mesa
# ═══════════════════════════════════════════════════════════════════════


def _soportes_de(factura: str) -> dict:
    """Qué soportes tiene esa factura, con su estado explícito.

    La lectura y la validación viven en `soportes_contrato`: ahí los datos
    del indexador pasan por Pydantic una sola vez, en vez de que cada
    pantalla los interprete a su manera. Eso ya costó un error real —el
    cajón mostraba «3 soportes» con tres renglones en blanco— y por eso
    ninguna pantalla vuelve a leer al indexador directo.

    CINCO estados, no dos. «Tiene», «no tiene», «todavía no sé», «no pude
    mirar» y «me contestaron basura» son cinco cosas distintas, y en una
    mesa confundirlas manda a aceptar una glosa que sí estaba soportada.
    """
    from app.services.soportes_contrato import leer_soportes

    return leer_soportes(factura).model_dump(mode="json")


def _respuesta_enviada(factura: str, con_archivos: bool = True) -> dict:
    """Los soportes de la respuesta de glosa que ya se envió (MC-16). Nunca
    lanza: si algo falla, se dice que no se pudo mirar."""
    from app.services import respuestas_glosa_enviadas as enviadas

    try:
        return enviadas.de_la_factura(factura, con_archivos=con_archivos)
    except Exception as e:  # noqa: BLE001 — una ayuda, nunca un bloqueo de la mesa
        logger.warning(f"[MESA] respuestas enviadas de {factura}: {type(e).__name__}: {e}")
        return {
            "estado": enviadas.SIN_CARPETA,
            "cuantos": 0,
            "archivos": [],
            "consecutivos": [],
            "indice_de": None,
            "detalle": "No se pudo consultar la carpeta de las respuestas enviadas.",
        }


def _respuesta_inicial(db: Any, glosa: Any) -> Optional[dict]:
    """El escrito de la primera respuesta de una glosa que después se ratificó.

    17-11-2026 (recorrido paso a paso, paso 11). Al llegar la ratificación, el
    escrito de la glosa pasa a ser el texto fijo de ratificada («se mantiene la
    respuesta dada…»), y en la mesa lo que hace falta son los argumentos de
    esa respuesta. La importación la guarda en el historial de versiones
    (`recepcion_service.ACCION_ANTES_DE_RATIFICAR`). Sin esa versión —las
    ratificadas de antes del 17-11— no hay nada que mostrar: no se inventa.
    Tampoco se repite si es el mismo escrito que la glosa tiene hoy."""
    from app.models.db import DictamenVersionRecord
    from app.services import veredicto_guardado
    from app.services.recepcion_service import ACCION_ANTES_DE_RATIFICAR

    version = (
        db.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == glosa.id)
        .filter(DictamenVersionRecord.accion == ACCION_ANTES_DE_RATIFICAR)
        .order_by(DictamenVersionRecord.id.desc())
        .first()
    )
    if version is None or not veredicto_guardado.tiene_texto(version.dictamen_html):
        return None
    if veredicto_guardado.huella(version.dictamen_html) == veredicto_guardado.huella(
        glosa.dictamen
    ):
        return None
    return {
        "dictamen": version.dictamen_html,
        "nota": version.mensaje_refinar or "",
        "guardada_en": a_utc(version.creado_en).isoformat() if version.creado_en else None,
    }


def detalle_linea(db: Any, mesa_id: int, linea_id: int) -> dict:
    """Todo lo que el auditor necesita ver de un renglón sin salir de la mesa.

    En una audiencia, cuando la EPS sostiene una glosa, la pregunta es
    siempre la misma: **¿qué tenemos para refutar esto?** La respuesta está
    repartida en el motor —el dictamen que ya se escribió, los soportes que
    hay en el archivo, lo que anotó un compañero— y hasta ahora había que ir
    a buscarla a otra pantalla, con la EPS esperando.
    """
    from app.models.db import ComentarioGlosaRecord, GlosaRecord

    linea = (
        db.query(MesaLineaRecord)
        .filter(MesaLineaRecord.id == linea_id)
        .filter(MesaLineaRecord.mesa_id == mesa_id)
        .first()
    )
    if linea is None:
        return {"estado": "no_existe"}

    salida: dict = {
        "estado": "ok",
        "linea_id": linea.id,
        "factura": linea.factura or "",
        "cod_glosa": linea.cod_glosa or "",
        "descripcion": sin_retornos_de_excel(linea.descripcion or ""),
        "glosa_id": linea.glosa_id,
        "soportes": _soportes_de(linea.factura or ""),
        # Lo que ya se le envió a la entidad en la respuesta de glosa
        # (19-10-2026, MC-16): RESPUESTA GLOSAS (GI-GR-DEV).
        "respuesta_glosa": _respuesta_enviada(linea.factura or ""),
        "glosa": None,
        "comentarios": [],
    }
    # Lo primero que el auditor ve en el panel: qué sugiere el motor y por qué.
    from app.services import sugerencia_mesa

    mesa = _mesa_viva(db, mesa_id)
    salida["sugerencia"] = sugerencia_mesa.sugerencia_de_la_linea(
        db, mesa, linea, salida["soportes"]
    )

    if not linea.glosa_id:
        salida["nota"] = (
            "Esta glosa no está en el historial del motor: vino en el archivo de "
            "la EPS y no se recibió por el flujo normal. No hay dictamen ni "
            "comentarios que mostrar."
        )
        return salida

    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == linea.glosa_id).first()
    if glosa is not None:
        salida["glosa"] = {
            "id": glosa.id,
            "eps": glosa.eps or "",
            "factura": glosa.factura or "",
            "codigo_glosa": glosa.codigo_glosa or "",
            "codigo_respuesta": getattr(glosa, "codigo_respuesta", "") or "",
            "etapa": glosa.etapa or "",
            "estado": glosa.estado or "",
            "workflow_state": getattr(glosa, "workflow_state", "") or "",
            "valor_objetado": glosa.valor_objetado or 0.0,
            "valor_aceptado": glosa.valor_aceptado or 0.0,
            # El dictamen es HTML que ya escribió el motor: es LO que se lee
            # en la mesa para sostener la posición del hospital.
            "dictamen": glosa.dictamen or "",
            "dictamen_generado_en": (
                a_utc(glosa.dictamen_generado_en).isoformat()
                if glosa.dictamen_generado_en
                else None
            ),
            "observacion_eps": getattr(glosa, "observacion_eps", "") or "",
            # La respuesta que se dio a la glosa inicial, si después llegó
            # ratificada: es la que trae los argumentos (17-11-2026).
            "respuesta_inicial": _respuesta_inicial(db, glosa),
        }

    comentarios = (
        db.query(ComentarioGlosaRecord)
        .filter(ComentarioGlosaRecord.glosa_id == linea.glosa_id)
        .order_by(ComentarioGlosaRecord.id.desc())
        .limit(50)
        .all()
    )
    salida["comentarios"] = [
        {
            "id": c.id,
            "autor": c.autor_nombre or c.autor_email or "",
            "texto": c.texto or "",
            "resuelto": bool(c.resuelto),
            "creado_en": a_utc(c.creado_en).isoformat() if c.creado_en else None,
        }
        for c in comentarios
    ]
    return salida


def soportes_de_la_mesa(db: Any, mesa_id: int, con_enviadas: bool = True) -> dict:
    """Cuántos soportes tiene cada factura de la mesa, de una sola pasada.

    Se consulta POR FACTURA y no por renglón: una factura con doce glosas
    comparte sus soportes, y preguntarlo doce veces sería recorrer el índice
    doce veces para la misma respuesta.
    """
    facturas = {x.factura for x in lineas_de(db, mesa_id) if x.factura}
    salida = {}
    for f in sorted(facturas):
        salida[f] = _soportes_de(f)
        if not con_enviadas:
            continue  # la sugerencia no las usa
        # Solo la cuenta: la lista va en el detalle del renglón (MC-16).
        enviada = _respuesta_enviada(f, con_archivos=False)
        salida[f]["respuesta_glosa"] = {
            "estado": enviada["estado"],
            "cuantos": enviada["cuantos"],
            "consecutivos": enviada["consecutivos"],
            "detalle": enviada["detalle"],
        }
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  Soportes que se suben EN la mesa
# ═══════════════════════════════════════════════════════════════════════
#
# El indexador del hospital solo LEE lo que ya estaba archivado, y reconstruye
# su índice cada tantas horas. Lo que aparece en plena audiencia —el correo
# que manda el médico, la autorización que la EPS pide en el momento— no está
# ahí y no puede esperar a la próxima pasada del indexador.
#
# EL ARCHIVO VA A DISCO Y SE ESCRIBE POR PEDAZOS. Los escaneos de cartera
# pesan entre 25 y 40 MB. La primera versión los leía enteros a memoria y los
# guardaba como base64 en la base: eso los inflaba un 33% y obligaba a
# cargarlos completos para cualquier cosa, hasta para listarlos. El
# contenedor del hospital corre con 640 MB de tope —y su propio
# docker-compose documenta que el OOM killer ya mató procesos antes—, así
# que listar diez soportes lo habría tumbado en plena audiencia.
#
# Ahora se escribe en pedazos de 1 MB y la memoria que se usa no depende del
# tamaño del archivo.

# Un soporte de mesa es un PDF o una foto de un documento. Nada más: aceptar
# ejecutables o comprimidos por este camino sería abrirle la puerta a que
# entre cualquier cosa a la carpeta del motor.
TIPOS_DE_SOPORTE_OK = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/tiff": ".tif",
}

# 50 MB. El tope lo dictaron los archivos de verdad: los escaneos de cartera
# pesan entre 25 y 40 MB, así que 15 MB —el número con el que nació esto— los
# dejaba a todos afuera. Se deja margen para el escaneo grande sin abrir la
# puerta a que alguien suba un video por equivocación.
MAX_BYTES_SOPORTE = 50 * 1024 * 1024

# De a un mega. Es lo que se sostiene en memoria de cada archivo, pese al
# tamaño que tenga.
_PEDAZO = 1024 * 1024

# Las primeras firmas de cada formato. El `content-type` lo manda el
# navegador y se puede poner a mano: un .exe renombrado a .pdf llega
# diciendo «application/pdf». Se comprueba lo que el archivo ES.
_FIRMAS = {
    "application/pdf": (b"%PDF-",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/jpg": (b"\xff\xd8\xff",),
    "image/webp": (b"RIFF",),
    "image/tiff": (b"II*\x00", b"MM\x00*"),
}


class SoporteRechazado(ValueError):
    """El archivo no se puede guardar, con el motivo en español."""


def carpeta_de_soportes() -> Path:
    """Dónde viven los archivos subidos en las mesas.

    Va bajo el mismo volumen persistente que la base (`/data` en el
    hospital). Si fuera una ruta del contenedor a secas, los soportes se
    perderían en la próxima actualización —y el motor se actualiza solo cada
    cinco minutos—, o sea que la evidencia de una audiencia duraría minutos.
    """
    raiz = os.environ.get("SOPORTES_MESA_ROOT", "").strip()
    if not raiz:
        soportes = os.environ.get("SOPORTES_ROOT", "").strip()
        raiz = (
            os.path.join(os.path.dirname(soportes), "soportes_mesa")
            if soportes
            else "data/soportes_mesa"
        )
    ruta = Path(raiz)
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def _validar_tipo(nombre: str, mime: str) -> str:
    """El tipo declarado. Levanta `SoporteRechazado` si no se acepta."""
    mime = (mime or "").split(";")[0].strip().lower()
    if mime not in TIPOS_DE_SOPORTE_OK:
        raise SoporteRechazado(
            f"«{nombre}» es de tipo «{mime or 'desconocido'}». Acá solo entran "
            "PDF e imágenes (PNG, JPG, WEBP, TIFF). Un Excel o un Word se pasa "
            "primero a PDF."
        )
    return mime


def _validar_firma(nombre: str, mime: str, comienzo: bytes) -> None:
    """Que el archivo SEA lo que dice ser, mirando sus primeros bytes."""
    firmas = _FIRMAS.get(mime, ())
    if firmas and not any(comienzo.startswith(f) for f in firmas):
        raise SoporteRechazado(
            f"«{nombre}» dice ser {mime} pero su contenido no lo es. Puede que le "
            "hayan cambiado la extensión a mano, o que se haya dañado al copiarlo. "
            "No se guarda: un soporte que no abre no sirve de evidencia."
        )


def _mensaje_muy_pesado(nombre: str, bytes_leidos: int) -> str:
    return (
        f"«{nombre}» pasa de {MAX_BYTES_SOPORTE // (1024 * 1024)} MB, que es el "
        f"tope (llevaba {bytes_leidos / (1024 * 1024):.1f} MB). Si es un PDF "
        "escaneado, bájele el peso con la caja de Herramientas PDF antes de "
        "subirlo."
    )


def validar_soporte(nombre: str, mime: str, contenido: bytes) -> str:
    """Comprueba peso, tipo y contenido real de un archivo ya en memoria.

    Se conserva para quien tenga los bytes a mano (una prueba, un bot). El
    camino de la pantalla NO pasa por acá: usa `guardar_soporte_en_disco`,
    que no carga el archivo entero.
    """
    if not contenido:
        raise SoporteRechazado(
            f"«{nombre}» llegó vacío (0 bytes). Vuelva a seleccionarlo; puede que "
            "el archivo esté abierto en otro programa."
        )
    if len(contenido) > MAX_BYTES_SOPORTE:
        raise SoporteRechazado(_mensaje_muy_pesado(nombre, len(contenido)))
    mime_ok = _validar_tipo(nombre, mime)
    _validar_firma(nombre, mime_ok, contenido[:16])
    return mime_ok


async def guardar_soporte_en_disco(
    archivo: Any, nombre: str, mime: str
) -> tuple[str, str, int, str]:
    """Escribe el archivo por pedazos. Devuelve (mime, ruta relativa, bytes, sha256).

    El tope se comprueba MIENTRAS se escribe, no al final: si alguien manda
    500 MB, se corta a los 50 y se borra lo escrito, en vez de sostenerlos en
    memoria para después decir que no. Con 640 MB de contenedor, esa
    diferencia es que el motor siga vivo o no.
    """
    mime_ok = _validar_tipo(nombre, mime)
    carpeta = carpeta_de_soportes()
    # Nombre en disco propio: el que puso el usuario puede traer barras,
    # tildes o `..` y terminar escribiendo fuera de la carpeta.
    relativa = f"{datetime.now(timezone.utc):%Y%m}/{uuid.uuid4().hex}{TIPOS_DE_SOPORTE_OK[mime_ok]}"
    destino = carpeta / relativa
    destino.parent.mkdir(parents=True, exist_ok=True)

    resumen = hashlib.sha256()
    total = 0
    primeros = b""
    try:
        with open(destino, "wb") as f:
            while True:
                pedazo = await archivo.read(_PEDAZO)
                if not pedazo:
                    break
                if not primeros:
                    primeros = pedazo[:16]
                    _validar_firma(nombre, mime_ok, primeros)
                total += len(pedazo)
                if total > MAX_BYTES_SOPORTE:
                    raise SoporteRechazado(_mensaje_muy_pesado(nombre, total))
                resumen.update(pedazo)
                f.write(pedazo)
        if total == 0:
            raise SoporteRechazado(
                f"«{nombre}» llegó vacío (0 bytes). Vuelva a seleccionarlo; puede "
                "que el archivo esté abierto en otro programa."
            )
    except Exception:
        # Un archivo a medio escribir no es evidencia de nada y ocupa disco.
        destino.unlink(missing_ok=True)
        raise
    return mime_ok, relativa, total, resumen.hexdigest()


def registrar_soporte(
    db: Any,
    mesa_id: int,
    factura: str,
    nombre: str,
    mime: str,
    ruta_relativa: str,
    tamano: int,
    sha256: str,
    autor: str,
    nota: str = "",
) -> dict:
    """Anota en la base un soporte que ya quedó escrito en disco."""
    from app.models.db import SoporteMesaRecord

    reg = SoporteMesaRecord(
        mesa_id=mesa_id,
        factura=(factura or "").strip()[:50],
        nombre=(nombre or "archivo")[:300],
        mime_type=mime,
        tamano_bytes=tamano,
        ruta_relativa=ruta_relativa,
        sha256=sha256,
        # La columna nació NOT NULL y SQLite no sabe quitarlo con un ALTER.
        # Los soportes nuevos no la usan: va vacía a propósito.
        contenido_b64="",
        nota=(nota or "")[:500],
        subido_por=(autor or "")[:200],
    )
    db.add(reg)
    db.commit()
    db.refresh(reg)
    logger.info(
        f"[MESA] soporte en la mesa {mesa_id} / factura {factura}: "
        f"{reg.nombre} ({tamano / 1048576:.1f} MB)"
    )
    return _soporte_a_dict(reg)


def subir_soporte(
    db: Any,
    mesa_id: int,
    factura: str,
    nombre: str,
    mime: str,
    contenido: bytes,
    autor: str,
    nota: str = "",
) -> dict:
    """Guarda un soporte que ya está en memoria (pruebas, bots).

    La pantalla no usa este camino —usa el que escribe por pedazos—, pero
    tener los bytes a mano es cómodo para probar.
    """
    factura = (factura or "").strip()
    if not factura:
        raise SoporteRechazado("No se indicó a qué factura pertenece el soporte.")
    mime_ok = validar_soporte(nombre or "archivo", mime, contenido)

    carpeta = carpeta_de_soportes()
    relativa = f"{datetime.now(timezone.utc):%Y%m}/{uuid.uuid4().hex}{TIPOS_DE_SOPORTE_OK[mime_ok]}"
    destino = carpeta / relativa
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(contenido)

    return registrar_soporte(
        db,
        mesa_id=mesa_id,
        factura=factura,
        nombre=nombre,
        mime=mime_ok,
        ruta_relativa=relativa,
        tamano=len(contenido),
        sha256=hashlib.sha256(contenido).hexdigest(),
        autor=autor,
        nota=nota,
    )


def _soporte_a_dict(reg: Any) -> dict:
    return {
        "id": reg.id,
        "factura": reg.factura or "",
        "nombre": reg.nombre or "",
        "mime_type": reg.mime_type or "",
        "tamano_bytes": reg.tamano_bytes or 0,
        "nota": reg.nota or "",
        "subido_por": reg.subido_por or "",
        "subido_en": reg.subido_en.isoformat() if reg.subido_en else None,
    }


def soportes_subidos(db: Any, mesa_id: int, factura: str = "") -> list[dict]:
    """Los soportes subidos en esta mesa (opcionalmente, de una factura).

    Se piden SOLO las columnas que se muestran. Traer la fila entera
    arrastraría `contenido_b64` de los soportes viejos —hasta 53 MB de texto
    cada uno— y listar diez tumbaría el contenedor.
    """
    from app.models.db import SoporteMesaRecord

    columnas = (
        SoporteMesaRecord.id,
        SoporteMesaRecord.factura,
        SoporteMesaRecord.nombre,
        SoporteMesaRecord.mime_type,
        SoporteMesaRecord.tamano_bytes,
        SoporteMesaRecord.nota,
        SoporteMesaRecord.subido_por,
        SoporteMesaRecord.subido_en,
    )
    q = db.query(*columnas).filter(SoporteMesaRecord.mesa_id == mesa_id)
    if factura:
        q = q.filter(SoporteMesaRecord.factura == factura.strip()[:50])
    return [_soporte_a_dict(fila) for fila in q.order_by(SoporteMesaRecord.id.desc()).all()]


def ruta_del_soporte(
    db: Any, mesa_id: int, soporte_id: int
) -> Optional[tuple[Any, Optional[Path]]]:
    """El registro y la ruta en disco de un soporte, para bajarlo.

    Se filtra por mesa además de por id: sin eso, cambiar el número en la
    dirección dejaría bajar los soportes de la mesa de otra EPS.

    La ruta viene `None` en los soportes viejos, que están en la base. Para
    esos hay `contenido_del_soporte`.
    """
    from app.models.db import SoporteMesaRecord

    reg = (
        db.query(SoporteMesaRecord)
        .filter(SoporteMesaRecord.id == soporte_id)
        .filter(SoporteMesaRecord.mesa_id == mesa_id)
        .first()
    )
    if reg is None:
        return None
    if not reg.ruta_relativa:
        return reg, None
    ruta = carpeta_de_soportes() / reg.ruta_relativa
    if not ruta.is_file():
        logger.warning(f"[MESA] el soporte {soporte_id} no está en disco: {ruta}")
        return reg, None
    return reg, ruta


def contenido_del_soporte(reg: Any) -> Optional[bytes]:
    """Los bytes de un soporte guardado en la base (los de antes del 08-09)."""
    if not reg.contenido_b64:
        return None
    try:
        return base64.b64decode(reg.contenido_b64)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[MESA] soporte {reg.id} ilegible: {e}")
        return None


def borrar_soporte_subido(db: Any, mesa_id: int, soporte_id: int) -> bool:
    from app.models.db import SoporteMesaRecord

    reg = (
        db.query(SoporteMesaRecord)
        .filter(SoporteMesaRecord.id == soporte_id)
        .filter(SoporteMesaRecord.mesa_id == mesa_id)
        .first()
    )
    if reg is None:
        return False
    relativa = reg.ruta_relativa
    db.delete(reg)
    db.commit()
    # El archivo se borra DESPUÉS de que la base confirmó. Al revés, si la
    # base fallara quedaría un renglón apuntando a un archivo que ya no está.
    if relativa:
        (carpeta_de_soportes() / relativa).unlink(missing_ok=True)
    return True
