"""Liquidador en línea de tarifas SOAT (UVB) y Propias HUS (SMDLV).

Endpoints públicos (autenticados) para que el gestor consulte por código
CUPS o por descripción, vea el factor (UVB / SMDLV), aplique el
porcentaje contractual (ej. SOAT-5%, SOAT+10%) y obtenga el valor en
pesos calculado a la centena más próxima — equivalente local a sitios
como miscuentasmedicas.com pero usando los catálogos del HUS.

Catálogos consultados:
  • TARIFAS PROPIAS HUS  — catálogo institucional completo del HUS
                           (~1.900 códigos: propias, paquetes, ambulatorio,
                           órtesis) + las 84 con factor SMDLV. Valor FIJO.
  • SOAT 2026            — Circular Externa 047/2025 MinSalud, tabla
                           completa (1.509 códigos, UVB $12.110)
  • SOAT 2025            — Circular Externa 025/2024 MinSalud (1.509
                           códigos, UVB $11.552). Se usa el valor que
                           imprime la Circular y la cuenta va al lado
                           (decisión de Yesid del 27-10-2026, P-122)
  • Cirugías por grupo   — se suman sala + cirujano + ayudantía +
                           anestesiólogo + materiales del grupo quirúrgico
  • Tarifa PACTADA       — lo que el contrato de cada EPS pactó (base de datos)
  • DESCRIPCIONES_CUPS_2025 — fallback informativo (~150 códigos sin
    factor; cuando aparece acá pero no en los anteriores, se devuelve
    como "sin tarifa local — consulte el Manual SOAT del año").

Modalidades soportadas:
  • SOAT_PLENO            (UVB × 12.110)
  • SOAT_PCT              (UVB × 12.110 × (1 + pct/100))
  • PROPIA_HUS            (FACTOR × SMDLV)
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime
from typing import Optional


from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual, get_auditor_o_superior
from app.database import get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord
from app.models.liquidador import FichaLiquidador, LiquidacionGrupo, PorcentajeDelContrato
from app.services.cups_soat_service import buscar_cups
from app.services.ficha_liquidador import (
    ANIOS_FICHA,
    advertencia_del_anio,
    armar_ficha,
    liquidar_grupo_por_anios,
    porcentaje_del_contrato,
    tabla_cargada,
    valor_soat_de_la_comparativa,
    valor_soat_por_anio,
)
from app.services.formula_tarifa import (
    cop as _cop,
    cuenta_del_porcentaje as _cuenta_del_porcentaje,
    liquidacion_impresa_2025,
    liquidacion_soat as _liquidar_soat,
    numero as _numero,
    texto_del_porcentaje as _texto_del_porcentaje,
)
from app.services.liquidador_cirugias import liquidar_cirugia
from app.services.homologador_cups import DESCRIPCIONES_CUPS_2025
from app.services.tarifas_oficiales import (
    SOAT_COMPARATIVAS,
    TARIFAS_PROPIAS_HUS,
    base_soat_de_un_cups,
    circular_soat_del_anio,
    codigo_soat_unico_de_un_cups,
    comparativa_sin_region,
    descripcion_del_catalogo_propio,
    equivalencia_soat_descartada,
    equivalencias_descartadas_de_un_cups,
    es_atencion_integral,
    nombre_de_la_resolucion,
    nota_sin_tabla_soat,
    region_de_la_comparativa,
    resolucion_del_catalogo_propio,
    seccion_soat_2026,
    tarifas_propias_hus_completas,
    tarifas_soat_2026_completas,
    tarifas_soat_por_anio,
)
from app.services.uvb import (
    anio_con_smdlv_propio,
    anio_con_uvb_propia,
    calcular_propia_hus,
    valor_smdlv_vigente,
    valor_uvb_vigente,
)
from app.services.tramos import _NO_EXISTE

router = APIRouter(prefix="/tarifa-liquidador", tags=["Tarifa Liquidador"])


# ─── Helpers ────────────────────────────────────────────────────────────


def _sin_tildes(texto: str) -> str:
    """'Osteosíntesis' → 'OSTEOSINTESIS'.

    El auditor escribe sin tildes. Con las descripciones de la Circular 047 de 2025 y
    la 025 de 2024 (1.509 códigos cada una, llenas de tildes) buscar 'osteosintesis' no
    devolvía nada y el liquidador parecía vacío."""
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).upper()


def _matchea(texto_buscado: str, codigo: str, descripcion: str) -> bool:
    q = _sin_tildes(texto_buscado).strip()
    if not q:
        return True
    # 27-10-2026: el código se busca por el principio. Por subcadena, el SOAT
    # «21102» traía también la iridotomía «121102».
    if _sin_tildes(codigo).startswith(q):
        return True
    desc_up = _sin_tildes(descripcion)
    if q in desc_up:
        return True
    # Match parcial token-a-token (cualquier palabra del query)
    tokens = [t for t in q.split() if len(t) >= 3]
    return all(t in desc_up for t in tokens) if tokens else False


# 27-10-2026: `_cop`, `_numero`, `_texto_del_porcentaje`, `_cuenta_del_porcentaje`
# y `_liquidar_soat` se fueron tal cual a `app/services/formula_tarifa.py`: la
# pantalla nueva los necesita también en el grupo quirúrgico y en la ficha.


def _liquidar_propia(
    factor_smdlv: float, anio: int, valor_oficial: int = 0, resolucion: str = ""
) -> dict:
    """Tarifa propia por SMDLV.

    27-10-2026: con el valor oficial de la Resolución, sale ese —el mismo que
    usa el dictamen (`buscar_tarifa_propia_hus`)—. Antes se recalculaba como
    factor × SMDLV aproximado y 76 de las 84 no cuadraban (hasta $6.900).

    27-10-2026, revisión en contra: con un año sin SMDLV propio (2025) se volvía a
    recalcular con el SMDLV aproximado de 2026, y salía una cifra que no es la de
    ninguna resolución (908859H2: $1.252.700 en vez de $1.252.500). Ahora: con valor
    oficial, el de 2026 rotulado como referencia; sin él, sin cifra. Nunca el SMDLV
    de otro año.
    """
    smdlv_propio = anio_con_smdlv_propio(anio)
    comun = {
        "modalidad": "PROPIA_HUS",
        "factor_smdlv": float(factor_smdlv),
        "smdlv_vigente": valor_smdlv_vigente(anio),
        "smdlv_propio": smdlv_propio,
    }
    if valor_oficial and (anio == 2026 or not smdlv_propio):
        formula = (
            f"Valor oficial de la {resolucion or 'resolución de tarifas del HUS'}: "
            f"{_cop(valor_oficial)} ({_numero(factor_smdlv)} SMDLV). Es un valor fijo "
            "en pesos: no se le aplica el porcentaje SOAT del contrato."
        )
        if anio != 2026:
            formula = (
                f"El motor no tiene la resolución de tarifas propias del HUS ni el SMDLV de "
                f"{anio}: va el valor oficial de 2026, como referencia, sin recalcularlo. "
                + formula
            )
        return {
            **comun,
            "valor_pesos": int(valor_oficial),
            "anio_del_valor": 2026,
            "formula": formula,
        }
    if not smdlv_propio:
        return {
            **comun,
            "valor_pesos": None,
            "anio_del_valor": None,
            "formula": (
                f"El motor no tiene el SMDLV de {anio}: no se calcula una tarifa propia de ese "
                "año con el SMDLV de otro año. Verifique la resolución de tarifas del HUS de "
                f"{anio}."
            ),
        }
    valor = calcular_propia_hus(factor_smdlv, anio)
    return {
        **comun,
        "valor_pesos": valor,
        "anio_del_valor": anio,
        "formula": (
            f"{factor_smdlv} SMDLV × ${valor_smdlv_vigente(anio):,} → "
            f"centena más próxima = ${valor:,}"
        ).replace(",", "."),
    }


def _fecha(valor) -> str:
    return valor.strftime("%d-%m-%Y") if valor else ""


def _dia(valor) -> date | None:
    """La fecha de una vigencia (la base la guarda con hora)."""
    if valor is None:
        return None
    return valor.date() if isinstance(valor, datetime) else valor


def _vigencia_en_el_anio(fila: TarifaContratadaRecord, anio: int) -> tuple[str, str | None]:
    """¿El contrato cubre un servicio prestado en `anio`? Con el año, no con hoy.

    27-10-2026, revisión en contra: se comparaba con la fecha de hoy, y con Año = 2025
    un contrato que rige solo en 2026 salía «PACTADO» y uno que rigió todo 2025 salía
    «CONTRATO VENCIDO». Regla MG-06 de Yesid: sin un contrato que cubra la fecha del
    servicio, nunca se llama pactada. El liquidador solo sabe el año:
      - «todo_el_anio»: la vigencia cubre el año entero;
      - «parte_del_anio»: lo cubre en parte, con el aviso de desde o hasta cuándo;
      - «fuera_del_anio»: no se cruza con ese año;
      - «sin_vigencia»: el contrato no tiene vigencia registrada (como antes);
      - «fechas_al_reves»: «desde» es posterior a «hasta» (28-10-2026, revisión en
        contra): no cubre ningún día, y lo que hay que revisar es el contrato, no la
        fecha del servicio. Sin cifra para ningún año.
    """
    desde, hasta = _dia(fila.vigencia_desde), _dia(fila.vigencia_hasta)
    if desde is None and hasta is None:
        return "sin_vigencia", None
    if desde is not None and hasta is not None and desde > hasta:
        return "fechas_al_reves", "las fechas del contrato están al revés: revise el contrato"
    inicio, fin = date(anio, 1, 1), date(anio, 12, 31)
    if (hasta is not None and hasta < inicio) or (desde is not None and desde > fin):
        return "fuera_del_anio", None
    empieza_tarde = desde is not None and desde > inicio
    acaba_antes = hasta is not None and hasta < fin
    if empieza_tarde and acaba_antes:
        rige = f"del {_fecha(desde)} al {_fecha(hasta)}"
    elif empieza_tarde:
        rige = f"desde el {_fecha(desde)}"
    elif acaba_antes:
        rige = f"hasta el {_fecha(hasta)}"
    else:
        return "todo_el_anio", None
    return "parte_del_anio", f"el contrato rige solo {rige}: revise la fecha del servicio"


def _tarifa_pactada(
    fila: TarifaContratadaRecord, anio: int, pct: float, anios: list[int] | None = None
) -> dict:
    """Una fila de `tarifas_contratadas` como la ve el auditor.

    27-10-2026. La pactada «SOAT −5 %» (SOAT_PORCENTAJE) guarda $0 en
    `valor_pactado` y salía en $0, resaltada como lo que el hospital tiene derecho
    a cobrar. Se calcula con la tarifa SOAT plena del CUPS y la regla del 05-10;
    si el CUPS no tiene una sola equivalencia SOAT, no se elige una: se dice el
    porcentaje sin cifra. Sin un contrato que cubra el año del servicio no se llama
    pactada (MG-06): la vigencia se compara con el año pedido, no con hoy
    (`_vigencia_en_el_anio`). En 2025 la base es el valor que imprime la Circular
    025 de 2024 (decisión de Yesid del 27-10-2026), con la cuenta al lado.

    28-10-2026, revisión en contra: un contrato con las fechas al revés no es pactado
    ni vencido, y va sin cifra en ninguna columna; el de valor fijo trae también
    `por_anio` (la cifra en cada año que cubre); y el aviso de parte del año va solo en
    `aviso_vigencia` (la pantalla lo pone junto a la cifra), no también en la fórmula.
    Segunda revisión: el de fechas al revés tampoco lo repite en la fórmula, y su
    `por_anio` va sin cifras en ningún campo; la pactada sin cifra porque el auditor
    descartó la equivalencia del CUPS (877831, P-123) trae la razón en
    `motivo_sin_cifra` y su fórmula no remite a «los valores SOAT de abajo».
    """
    anios = anios or [anio]
    contrato = fila.contrato_numero or "s/n"
    entidad = fila.eps or "la EPS"
    vigencia = ""
    if fila.vigencia_desde or fila.vigencia_hasta:
        vigencia = (
            f" Vigencia: del {_fecha(fila.vigencia_desde) or '—'} "
            f"al {_fecha(fila.vigencia_hasta) or '—'}."
        )
    cubre, aviso = _vigencia_en_el_anio(fila, anio)
    al_reves = cubre == "fechas_al_reves"
    fuera = cubre == "fuera_del_anio" or al_reves
    factor_texto = fila.tipo_tarifa or "pactado"
    por_anio = None
    valor_formula = None
    anio_del_valor = None
    # 28-10-2026 (segunda revisión en contra): lo que dice la columna del valor cuando la
    # fila no tiene cifra por una razón que no es la vigencia (hoy, la equivalencia SOAT
    # que descartó el auditor). Sin esto, la pantalla decía «sin una sola cifra: ver la
    # fórmula», como si el CUPS tuviera varias equivalencias.
    motivo_sin_cifra = None
    aviso_porcentaje = None
    if fila.tipo_tarifa == "SOAT_PORCENTAJE":
        # 27-10-2026, revisión en contra (alta): la base era siempre la tarifa plena
        # de 2026, y con Año = 2025 salía bajo «Valor 2025» (906223 a −5 %: $156.700
        # en vez de $149.400). La base es la del año de prestación.
        pct_contrato = float(fila.factor_ajuste or 0.0)
        # 09-12-2026 (P-120): manda la malla, como MG-28. Si su contrato de esa entidad
        # en ese año dice otro porcentaje, se usa el de la malla y se avisa.
        de_la_malla = porcentaje_del_contrato(fila.eps or "", anio)
        if de_la_malla.get("pct") is not None and abs(de_la_malla["pct"] - pct_contrato) > 0.001:
            aviso_porcentaje = (
                f"La tabla de tarifas cargada dice {_texto_del_porcentaje(pct_contrato)} y la "
                f"malla, {_texto_del_porcentaje(de_la_malla['pct'])} (contrato "
                f"{de_la_malla['contrato']}): manda la malla."
            )
            pct_contrato = de_la_malla["pct"]
        factor_texto = _texto_del_porcentaje(pct_contrato)
        encabezado = f"Pactado {factor_texto} en el contrato {contrato} con {entidad}."
        if aviso_porcentaje:
            encabezado = f"{encabezado} {aviso_porcentaje}"
        circular = circular_soat_del_anio(anio)
        codigo_soat = codigo_soat_unico_de_un_cups(fila.codigo_cups)
        base = base_soat_de_un_cups(fila.codigo_cups, anio) if codigo_soat and not fuera else None
        # P-121 (09-12-2026): la radiografía comparativa (SOAT 21106) va sumada a su región;
        # si el nombre del CUPS no la dice, no hay cifra y se dice por qué.
        region = (
            region_de_la_comparativa(fila.codigo_cups) if codigo_soat == SOAT_COMPARATIVAS else None
        )
        sin_region = comparativa_sin_region(fila.codigo_cups, anio)
        if fuera:
            valor = None
            detalle = (
                f"{encabezado} El valor de cada año que cubre el contrato va en su columna."
                if codigo_soat and not al_reves and not sin_region
                else encabezado
            )
        elif base and region:
            # La base ya trae la suma (`tarifas_oficiales._base_de_la_comparativa`); en
            # 2025, lo impreso, y la cuenta con la UVB en `valor_formula`.
            valor, cuenta = _cuenta_del_porcentaje(base["valor_pleno"], pct_contrato)
            valor_formula = (
                _cuenta_del_porcentaje(base["valor_formula"], pct_contrato)[0]
                if base.get("valor_formula") is not None
                else valor
            )
            anio_del_valor = base["anio"]
            detalle = (
                f"{encabezado} Tarifa SOAT plena {base['anio']} de la radiografía comparativa "
                f"({circular['corta']}): {base['cuenta']}; {cuenta}."
            )
        elif base and base["anio"] == 2025:
            # 27-10-2026: lo impreso por la Circular 025, con el % del contrato y la
            # cuenta con la UVB al lado (decisión de Yesid).
            liq = liquidacion_impresa_2025(
                base["uvb"], base["valor_pleno"], pct_contrato, base.get("pagina")
            )
            valor, valor_formula = liq["valor_pesos"], liq["valor_formula"]
            anio_del_valor = 2025
            detalle = (
                f"{encabezado} Tarifa SOAT plena 2025 del código {base['codigo_soat']} "
                f"({circular['corta']}): {_cop(base['valor_pleno'])}. {liq['formula']}."
            )
        elif base:
            valor, cuenta = _cuenta_del_porcentaje(base["valor_pleno"], pct_contrato)
            valor_formula, anio_del_valor = valor, base["anio"]
            detalle = (
                f"{encabezado} Tarifa SOAT plena {base['anio']} del código "
                f"{base['codigo_soat']} ({circular['corta']}): {_cop(base['valor_pleno'])}; "
                f"{cuenta}."
            )
        elif codigo_soat and anio in ANIOS_FICHA and not tabla_cargada(anio):
            valor = None
            # 28-10-2026, revisión en contra: se remitía a la columna de 2026 aunque el
            # contrato no cubriera 2026 (y esa columna lo decía).
            cubre_2026 = _vigencia_en_el_anio(fila, 2026)[0] not in (
                "fuera_del_anio",
                "fechas_al_reves",
            )
            detalle = (
                f"{encabezado} {nota_sin_tabla_soat(anio)} No se calcula con la tabla de 2026"
                + (": el valor de 2026 va en su columna." if cubre_2026 else ".")
            )
        elif sin_region:
            valor = None
            detalle = f"{encabezado} {sin_region}"
            motivo_sin_cifra = (
                "Sin cifra: el SOAT 21106 se suma al valor de la región, y el nombre de este "
                "CUPS no dice cuál es."
            )
        elif codigo_soat:
            valor = None
            detalle = (
                f"{encabezado} El código SOAT {codigo_soat} no está en la {circular['corta']}: "
                f"no hay tarifa de {anio} a la que aplicarle el porcentaje."
            )
        elif equivalencias_descartadas_de_un_cups(fila.codigo_cups):
            # 28-10-2026: la equivalencia de este CUPS la descartó el auditor (P-123).
            valor = None
            detalle = f"{encabezado} {equivalencias_descartadas_de_un_cups(fila.codigo_cups)[0]}"
            motivo_sin_cifra = "Sin cifra: el auditor descartó la equivalencia SOAT de este CUPS."
        else:
            valor = None
            detalle = (
                f"{encabezado} Este CUPS no tiene una sola equivalencia SOAT: aplique el "
                "porcentaje a la referencia SOAT que corresponda, en las filas de abajo."
            )
        if codigo_soat and not sin_region:
            por_anio = [
                {
                    **(
                        valor_soat_de_la_comparativa(region, a, pct_contrato)
                        if region
                        else valor_soat_por_anio(codigo_soat, a, pct_contrato)
                    ),
                    # Si el contrato cubre ese año: la pantalla pone cada cifra en su año.
                    "vigencia_del_contrato": _vigencia_en_el_anio(fila, a)[0],
                }
                for a in anios
            ]
    else:
        pactado = int(round(fila.valor_pactado)) if fila.valor_pactado is not None else None
        valor = None if fuera else pactado
        anio_del_valor = anio if valor is not None else None
        detalle = (
            f"Valor pactado en el contrato {contrato} con {entidad} "
            f"(modalidad {fila.modalidad or 'no indicada'})."
        )
        if fuera and not al_reves and pactado is not None:
            detalle += (
                f" El contrato fijó {_cop(pactado)} para los servicios prestados mientras rige."
            )
        if pactado is not None:
            # 28-10-2026, revisión en contra: la cifra de cada año que el contrato cubre,
            # para la columna del otro año (antes no venía y la pantalla ponía «—»).
            por_anio = [_valor_fijo_del_anio(fila, a, pactado) for a in anios]
    if por_anio and al_reves:
        # Con las fechas al revés no se sabe qué año cubre: ninguna columna lleva cifra.
        # 28-10-2026 (segunda revisión en contra): tampoco la fórmula, la nota ni el valor
        # impreso de cada año («… → $149.500», «imprime $157.400»): `por_anio` va sin cifras.
        sin_cifras = (
            "uvb",
            "uvb_texto",
            "valor_pesos",
            "valor_formula",
            "valor_circular",
            "valor_circular_con_porcentaje",
            "formula",
            "nota",
        )
        por_anio = [{**x, **dict.fromkeys(sin_cifras)} for x in por_anio]
    no_aplica = f"no cubre un servicio prestado en {anio}, y no es lo pactado para ese año."
    if al_reves:
        catalogo = "CONTRATO_FECHAS_AL_REVES"
        # 28-10-2026 (segunda revisión en contra): el aviso («las fechas del contrato están
        # al revés: revise el contrato») va una sola vez por fila, en `aviso_vigencia`, y la
        # pantalla lo pone en la columna del año; aquí ya no se repite.
        formula = (
            f"{detalle} Con esas fechas el contrato no cubre ningún día, así que no se toma "
            "como lo pactado para ningún año."
        )
    elif fuera and _dia(fila.vigencia_hasta) and _dia(fila.vigencia_hasta) < date(anio, 1, 1):
        catalogo = "CONTRATO_VENCIDO"
        formula = f"{detalle} El contrato venció el {_fecha(fila.vigencia_hasta)}: {no_aplica}"
    elif fuera:
        catalogo = "CONTRATO_NO_VIGENTE"
        formula = f"{detalle} El contrato rige desde el {_fecha(fila.vigencia_desde)}: {no_aplica}"
    elif motivo_sin_cifra:
        # 28-10-2026 (segunda revisión en contra): sin cifra, la fila no dice «es lo que el
        # hospital tiene derecho a cobrar» ni remite a «los valores SOAT de abajo»: abajo
        # no hay ninguno (la única equivalencia la descartó el auditor).
        catalogo = "PACTADO"
        formula = detalle
    elif aviso:
        # 28-10-2026: el aviso («el contrato rige solo desde …») va en `aviso_vigencia` y
        # la pantalla lo pone junto a la cifra; aquí no se repite.
        catalogo = "PACTADO"
        formula = (
            f"{detalle} Si el servicio se prestó mientras regía el contrato, es lo que el "
            "hospital tiene derecho a cobrar por este código; los valores SOAT de abajo son "
            "la referencia del Manual, no lo pactado."
        )
    else:
        catalogo = "PACTADO"
        formula = (
            f"{detalle} Es lo que el hospital tiene derecho a cobrar por este código; los "
            "valores SOAT de abajo son la referencia del Manual, no lo pactado."
        )
    return {
        "codigo": fila.codigo_cups or fila.codigo_ips or "",
        "descripcion": fila.descripcion or "",
        "norma": f"Contrato {contrato} · {fila.eps or ''}".strip(" ·"),
        "catalogo": catalogo,
        "modalidad": "PACTADO",
        "eps": fila.eps,
        "contrato_numero": fila.contrato_numero,
        "tipo_tarifa": fila.tipo_tarifa,
        "factor_texto": factor_texto,
        "codigo_cups": fila.codigo_cups,
        "factor_uvb": None,
        "factor_smdlv": None,
        "valor_pesos": valor,
        # La cuenta con la UVB (en 2025 se usa lo impreso: decisión del 27-10-2026).
        "valor_formula": valor_formula,
        # De qué año es la cifra: el de la tabla SOAT con que se calculó, o el pedido.
        "anio_del_valor": anio_del_valor,
        "uvb_vigente": valor_uvb_vigente(anio),
        "porcentaje_aplicado": pct,
        "vigencia_desde": _dia(fila.vigencia_desde).isoformat() if fila.vigencia_desde else None,
        "vigencia_hasta": _dia(fila.vigencia_hasta).isoformat() if fila.vigencia_hasta else None,
        "vigencia_del_contrato": cubre,
        "aviso_vigencia": aviso,
        "motivo_sin_cifra": motivo_sin_cifra,
        # P-120: la tabla cargada y la malla no dicen el mismo porcentaje (manda la malla).
        "aviso_porcentaje": aviso_porcentaje,
        "formula": formula + vigencia,
        **({"por_anio": por_anio} if por_anio is not None else {}),
    }


def _valor_fijo_del_anio(fila: TarifaContratadaRecord, anio: int, pactado: int) -> dict:
    """La cifra de una pactada de valor fijo en un año, si el contrato cubre ese año.

    La misma forma de `valor_soat_por_anio`, para que la pantalla la ponga en su columna.
    El estado es «pactado»: la cifra es la del contrato, no la de una circular.
    """
    cubre = _vigencia_en_el_anio(fila, anio)[0]
    sin_cifra = cubre in ("fuera_del_anio", "fechas_al_reves")
    return {
        "anio": anio,
        "uvb": None,
        "uvb_texto": None,
        "valor_pesos": None if sin_cifra else pactado,
        "valor_formula": None,
        "valor_circular": None,
        "valor_circular_con_porcentaje": None,
        "formula": None,
        "pagina": None,
        "estado": "pactado",
        "nota": None,
        "vigencia_del_contrato": cubre,
    }


def _cirugia_por_anio(grupo: str, pct: float, anio: int) -> list[dict]:
    """El total de la cirugía con la tabla de cada año, lado a lado.

    27-10-2026, revisión en contra: sale de `liquidar_grupo_por_anios`, lo mismo que
    el modo «Grupo quirúrgico». Antes repetía el recorrido por años y las dos ya
    decían cosas distintas.
    """
    liq = liquidar_grupo_por_anios(grupo, pct, anio) or {"por_anio": []}
    salida = []
    for a in liq["por_anio"]:
        if a["anio"] not in ANIOS_FICHA:
            continue
        total_uvb = a.get("total_uvb")
        salida.append(
            {
                "anio": a["anio"],
                "uvb": total_uvb,
                "uvb_texto": _numero(total_uvb) if total_uvb else None,
                "valor_pesos": a.get("total_pesos"),
                # La cuenta con la suma de las UVB (en 2025 el total es la suma de lo
                # impreso: decisión del 27-10-2026).
                "valor_formula": a.get("total_con_la_uvb"),
                "formula": a.get("formula_total"),
                "estado": a["estado"],
                "nota": None if a["estado"] == "verificado" else a.get("nota"),
            }
        )
    return salida


# ─── Endpoints ──────────────────────────────────────────────────────────


#: Lo que `_buscar_codigo_lo_pactado_y_el_orden` le devuelve a `buscar_codigo`.
_SALIDAS_DE_BUSCAR_CODIGO_3 = (
    "fallback_cups",
    "pactadas",
    "vencidas",
)


def _buscar_codigo_lo_pactado_y_el_orden(
    *,
    anio,
    anios_comparados,
    circular,
    db,
    eps,
    limite,
    matches,
    pct,
    q,
    sin_base_soat,
    cod=_NO_EXISTE,
    desc=_NO_EXISTE,
    fila=_NO_EXISTE,
    m=_NO_EXISTE,
) -> dict:
    """Buscar un código en el liquidador, 3 de 3: la tarifa pactada de verdad, los contratos
    vencidos, el orden y lo que se ofrece si no hay nada.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `buscar_codigo`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `buscar_codigo` lee después.
    """
    # Lo que no existía en `buscar_codigo` tampoco existe aquí.
    if cod is _NO_EXISTE:
        del cod
    if desc is _NO_EXISTE:
        del desc
    if fila is _NO_EXISTE:
        del fila
    if m is _NO_EXISTE:
        del m
    # ── La tarifa REALMENTE pactada (base de datos) ──────────────────────
    # 18-08-2026. Los catálogos de arriba (SOAT, Propias, homologación) dan lo
    # que el Manual dice que vale un código. Pero lo que el hospital cobra es
    # lo que quedó PACTADO en el contrato, y eso vive en la BD (las 6.655
    # tarifas de FAMISANAR, etc.). El liquidador nunca la miraba. Sin esto, la
    # colecistectomía salía a su valor SOAT por grupo y no a los $6.296.900
    # que de verdad se pactaron por TARIFA PROPIA.
    codigos_para_pactado = {q.strip().upper()}
    for m in matches + sin_base_soat:
        cc = str(m.get("codigo_cups") or "").strip().upper()
        if cc:
            codigos_para_pactado.add(cc)
    codigos_para_pactado.discard("")

    pactadas: list[dict] = []
    # Los contratos que no cubren el año del servicio (vencidos o que aún no regían).
    vencidas: list[dict] = []
    if codigos_para_pactado:
        consulta = db.query(TarifaContratadaRecord).filter(
            TarifaContratadaRecord.activa == 1,
            or_(
                TarifaContratadaRecord.codigo_cups.in_(codigos_para_pactado),
                TarifaContratadaRecord.codigo_ips.in_(codigos_para_pactado),
            ),
        )
        if eps:
            consulta = consulta.filter(TarifaContratadaRecord.eps.ilike(f"%{eps.strip()}%"))
        for fila in consulta.limit(limite).all():
            tarifa = _tarifa_pactada(fila, anio, pct, anios_comparados)
            (pactadas if tarifa["catalogo"] == "PACTADO" else vencidas).append(tarifa)

    # Orden: matches por código exacto primero, luego por descripción
    q_up = q.upper().strip()
    matches.sort(
        key=lambda x: (
            0
            if x["codigo"].upper() == q_up or str(x.get("codigo_cups", "")).upper() == q_up
            else 1
            if q_up in x["codigo"].upper() or q_up in str(x.get("codigo_cups", "")).upper()
            else 2,
            x["descripcion"],
        )
    )

    # Fallback informativo: si no hay tarifa local pero el código existe
    # en el catálogo CUPS curado, devolverlo como "sin tarifa local". El
    # gestor al menos confirma que el código existe y la descripción.
    fallback_cups = []
    if not matches and not pactadas and not vencidas and not sin_base_soat and q:
        for cod, desc in DESCRIPCIONES_CUPS_2025.items():
            if _matchea(q, cod, desc):
                fallback_cups.append(
                    {
                        "codigo": cod,
                        "descripcion": desc,
                        "modalidad": "SIN_TARIFA_LOCAL",
                        "factor_uvb": None,
                        "factor_smdlv": None,
                        "valor_pesos": None,
                        "uvb_vigente": valor_uvb_vigente(anio),
                        "smdlv_vigente": valor_smdlv_vigente(anio),
                        "smdlv_propio": anio_con_smdlv_propio(anio),
                        "porcentaje_aplicado": pct,
                        "catalogo": "CUPS_2025_DESCRIPTIVO",
                        "norma": "Catálogo CUPS curado (sin factor tarifario local)",
                        "formula": (
                            "Sin factor en los catálogos del motor. Consulte el "
                            f"{circular['norma']} o el contrato vigente para obtener el "
                            "factor UVB o SMDLV de este código."
                        ),
                    }
                )
        # Limitar fallback a 30 para no saturar
        fallback_cups = fallback_cups[:30]
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_BUSCAR_CODIGO_3}


#: Lo que `_buscar_codigo_el_puente_cups_soat` le devuelve a `buscar_codigo`.
_SALIDAS_DE_BUSCAR_CODIGO_2 = (
    "fila",
    "m",
)


def _buscar_codigo_el_puente_cups_soat(
    *,
    _liquidacion_del_anio,
    _por_anio,
    anio,
    anio_sin_tabla,
    anios_comparados,
    catalogo_para_buscar,
    circular,
    limite,
    matches,
    mod,
    pct,
    q,
    sin_base_soat,
    factor_uvb=_NO_EXISTE,
    liquidacion=_NO_EXISTE,
    por_anio=_NO_EXISTE,
) -> dict:
    """Buscar un código en el liquidador, 2 de 3: el puente CUPS a SOAT.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `buscar_codigo`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `buscar_codigo` lee después.
    """
    # Lo que no existía en `buscar_codigo` tampoco existe aquí.
    if factor_uvb is _NO_EXISTE:
        del factor_uvb
    if liquidacion is _NO_EXISTE:
        del liquidacion
    if por_anio is _NO_EXISTE:
        del por_anio
    if mod in ("SOAT", "SOAT_PLENO", "SOAT_PCT", "AMBOS", ""):
        ya_listados = {m["codigo"] for m in matches}
        catalogo_soat = catalogo_para_buscar
        for hallazgo in buscar_cups(q, limite=limite):
            # ── Cirugía: no tiene "un" código, tiene un grupo quirúrgico ──
            # Se liquida sumando sala + cirujano + ayudantía + anestesiólogo
            # + materiales. Se muestra con el desglose completo, porque es lo
            # que el auditor le tiene que enseñar a la EPS.
            cir = liquidar_cirugia(hallazgo["cups"], pct, anio)
            if cir is not None:
                clave = f"CIR {hallazgo['cups']}"
                if clave not in ya_listados:
                    ya_listados.add(clave)
                    matches.append(
                        {
                            "codigo": hallazgo["cups"],
                            "descripcion": hallazgo["descripcion"],
                            # 27-10-2026: la circular del año, no «Manual SOAT 2026» fijo.
                            "norma": f"{circular['norma']} · grupo quirúrgico {cir['grupo']}",
                            "catalogo": "CIRUGIA_POR_GRUPO",
                            "modalidad": "CIRUGIA_GRUPO",
                            "codigo_cups": hallazgo["cups"],
                            "descripcion_cups": hallazgo["descripcion"],
                            "factor_uvb": cir["total_uvb"],
                            "factor_smdlv": None,
                            "valor_pesos": cir["total_pesos"],
                            "valor_formula": cir["total_con_la_uvb"],
                            "uvb_vigente": cir["uvb_vigente"],
                            "porcentaje_aplicado": pct,
                            "grupo": cir["grupo"],
                            "desglose": cir["lineas"],
                            "componentes_faltantes": cir["componentes_faltantes"],
                            # 27-10-2026: el del total; en 2025 dice si se usó lo impreso.
                            "estado": cir["estado"] if tabla_cargada(anio) else "no_verificado",
                            "formula": (
                                f"{nota_sin_tabla_soat(anio)} No se liquida {anio} con la "
                                "tabla de 2026: el valor de 2026 va en su columna."
                                if anio_sin_tabla
                                else cir["nota"]
                            ),
                            "por_anio": _cirugia_por_anio(cir["grupo"], pct, anio),
                        }
                    )
                # Una cirugía no lista además su código SOAT crudo.
                continue
            # P-121 (09-12-2026): la radiografía comparativa (su único código SOAT es el
            # 21106, «al valor de la región agregar») va sumada a su región, con la cuenta
            # a la vista. Si el nombre del CUPS no dice la región, no lleva cifra: se dice
            # por qué, como los pares descartados. Antes salía el 21106 suelto ($45.200).
            if codigo_soat_unico_de_un_cups(hallazgo["cups"]) == SOAT_COMPARATIVAS:
                clave = f"CUPS {hallazgo['cups']}"
                if clave in ya_listados:
                    continue
                ya_listados.add(clave)
                region = region_de_la_comparativa(hallazgo["cups"])
                if region is None:
                    sin_base_soat.append(
                        {
                            "codigo": hallazgo["cups"],
                            "descripcion": hallazgo["descripcion"],
                            "norma": "Tabla de equivalencias CUPS → SOAT del hospital",
                            "catalogo": "CUPS_SIN_BASE_SOAT",
                            "modalidad": "SIN_TARIFA_LOCAL",
                            "codigo_cups": hallazgo["cups"],
                            "descripcion_cups": hallazgo["descripcion"],
                            "factor_uvb": None,
                            "factor_smdlv": None,
                            "valor_pesos": None,
                            "uvb_vigente": valor_uvb_vigente(anio),
                            "porcentaje_aplicado": pct,
                            "formula": comparativa_sin_region(hallazgo["cups"], anio),
                        }
                    )
                    continue
                por_anio = [valor_soat_de_la_comparativa(region, a, pct) for a in anios_comparados]
                del_anio = por_anio[0]
                desc_region = (catalogo_soat.get(region) or (0, 0, "", ""))[2]
                desc_comparativa = (catalogo_soat.get(SOAT_COMPARATIVAS) or (0, 0, "", ""))[2]
                if anio_sin_tabla:
                    liquidacion = _liquidacion_del_anio(None, por_anio)
                else:
                    liquidacion = {
                        "modalidad": "SOAT_PCT" if pct != 0 else "SOAT_PLENO",
                        "factor_uvb": del_anio["uvb"],
                        "uvb_vigente": valor_uvb_vigente(anio),
                        "porcentaje_aplicado": float(pct),
                        "valor_pesos": del_anio["valor_pesos"],
                        "valor_formula": del_anio["valor_formula"],
                        "estado": del_anio["estado"],
                        "formula": del_anio["formula"],
                    }
                matches.append(
                    {
                        "codigo": f"{region} + {SOAT_COMPARATIVAS}",
                        "descripcion": f"{desc_region} + {desc_comparativa}",
                        "norma": circular["norma"],
                        "catalogo": "CUPS_HOMOLOGADO_SOAT",
                        "codigo_cups": hallazgo["cups"],
                        "descripcion_cups": hallazgo["descripcion"],
                        "seccion": seccion_soat_2026(region) or None,
                        "por_anio": por_anio,
                        **liquidacion,
                    }
                )
                continue
            descartadas = []
            for mapeo in hallazgo["homologaciones"]:
                cod_soat = str(mapeo.get("soat") or "").strip()
                # 28-10-2026 (P-123): un par CUPS → SOAT que el auditor descartó no se usa.
                motivo = equivalencia_soat_descartada(hallazgo["cups"], cod_soat)
                if motivo:
                    descartadas.append(motivo)
                    continue
                fila = catalogo_soat.get(cod_soat)
                if not fila or cod_soat in ya_listados:
                    continue
                ya_listados.add(cod_soat)
                factor_uvb, _v, desc_soat, norma = fila
                por_anio = _por_anio(cod_soat)
                matches.append(
                    {
                        "codigo": cod_soat,
                        "descripcion": desc_soat,
                        "norma": circular["norma"],
                        "catalogo": "CUPS_HOMOLOGADO_SOAT",
                        "codigo_cups": hallazgo["cups"],
                        "descripcion_cups": hallazgo["descripcion"],
                        "seccion": seccion_soat_2026(cod_soat) or None,
                        "por_anio": por_anio,
                        **_liquidacion_del_anio(factor_uvb, por_anio),
                    }
                )
            # Si todas las equivalencias del CUPS están descartadas, se dice por qué no
            # tiene tarifa SOAT de base. No es una tarifa: no se cuenta como resultado.
            if descartadas and len(descartadas) == len(hallazgo["homologaciones"]):
                clave = f"CUPS {hallazgo['cups']}"
                if clave not in ya_listados:
                    ya_listados.add(clave)
                    sin_base_soat.append(
                        {
                            "codigo": hallazgo["cups"],
                            "descripcion": hallazgo["descripcion"],
                            "norma": "Tabla de equivalencias CUPS → SOAT del hospital",
                            "catalogo": "CUPS_SIN_BASE_SOAT",
                            "modalidad": "SIN_TARIFA_LOCAL",
                            "codigo_cups": hallazgo["cups"],
                            "descripcion_cups": hallazgo["descripcion"],
                            "factor_uvb": None,
                            "factor_smdlv": None,
                            "valor_pesos": None,
                            "uvb_vigente": valor_uvb_vigente(anio),
                            "porcentaje_aplicado": pct,
                            "formula": descartadas[0],
                        }
                    )
                continue
            # Un CUPS que el manual declara SIN homologación no lleva tarifa
            # inventada: se informa el hecho, que además favorece al hospital.
            if hallazgo["sin_homologacion"] and not hallazgo["homologaciones"]:
                clave = f"CUPS {hallazgo['cups']}"
                if clave in ya_listados:
                    continue
                ya_listados.add(clave)
                matches.append(
                    {
                        "codigo": hallazgo["cups"],
                        "descripcion": hallazgo["descripcion"],
                        "norma": "Tabla oficial de homologación CUPS → SOAT",
                        "catalogo": "CUPS_SIN_HOMOLOGACION",
                        "modalidad": "SIN_HOMOLOGACION_SOAT",
                        "codigo_cups": hallazgo["cups"],
                        "descripcion_cups": hallazgo["descripcion"],
                        "factor_uvb": None,
                        "factor_smdlv": None,
                        "valor_pesos": None,
                        "uvb_vigente": valor_uvb_vigente(anio),
                        "porcentaje_aplicado": pct,
                        "formula": (
                            "El Manual Tarifario SOAT NO le asigna código a este CUPS. "
                            "La entidad no puede objetar la tarifa citando un código SOAT "
                            "que para este procedimiento no existe."
                        ),
                    }
                )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_BUSCAR_CODIGO_2}


#: Lo que `_buscar_codigo_soat_y_propia` le devuelve a `buscar_codigo`.
_SALIDAS_DE_BUSCAR_CODIGO_1 = (
    "sin_base_soat",
    "cod",
    "desc",
    "factor_uvb",
    "liquidacion",
    "m",
    "por_anio",
)


def _buscar_codigo_soat_y_propia(
    *,
    _liquidacion_del_anio,
    _por_anio,
    anio,
    catalogo_para_buscar,
    circular,
    etiqueta_soat,
    matches,
    mod,
    q,
) -> dict:
    """Buscar un código en el liquidador, 1 de 3: las tarifas SOAT y las propias del
    hospital.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `buscar_codigo`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `buscar_codigo` lee después.
    """
    if mod in ("SOAT", "SOAT_PLENO", "SOAT_PCT", "AMBOS", ""):
        for cod, (factor_uvb, valor_pesos, desc, norma) in catalogo_para_buscar.items():
            if _matchea(q, cod, desc):
                por_anio = _por_anio(cod)
                # Los códigos de "atención integral" (paquete todo-incluido) se
                # marcan aparte: no son lo mismo que un examen suelto, y para
                # una cirugía compiten con el pago por grupo. Distinguirlos
                # evita que el auditor sume dos veces o elija la modalidad que
                # el contrato no pactó.
                integral = es_atencion_integral(cod)
                matches.append(
                    {
                        "codigo": cod,
                        "descripcion": desc,
                        # 27-10-2026: el nombre de la circular, no «CIRCULAR_025_2024».
                        "norma": circular["norma"],
                        "catalogo": "SOAT_INTEGRAL" if integral else etiqueta_soat,
                        "atencion_integral": integral,
                        "seccion": seccion_soat_2026(cod) or None,
                        "por_anio": por_anio,
                        **_liquidacion_del_anio(factor_uvb, por_anio),
                    }
                )

    if mod in ("PROPIA", "PROPIA_HUS", "AMBOS", ""):
        for cod, (factor_smdlv, valor_pesos, desc, norma) in TARIFAS_PROPIAS_HUS.items():
            if _matchea(q, cod, desc):
                resolucion = nombre_de_la_resolucion(norma)
                liquidacion = _liquidar_propia(factor_smdlv, anio, valor_pesos, resolucion)
                matches.append(
                    {
                        "codigo": cod,
                        "descripcion": desc,
                        "norma": resolucion,
                        "catalogo": "PROPIA_HUS",
                        **liquidacion,
                    }
                )
        # ── Catálogo institucional completo del HUS (TARIFAS_HUS.xlsx) ────────
        # 18-08-2026. Antes solo se conocían 84 tarifas propias. Estas ~1.900
        # NO son de FAMISANAR: son del HUS, y las usan todos los contratos que
        # pactan "tarifas propias/institucionales" (COOSALUD, COMPENSAR, SALUD
        # MÍA, AURORA, PPL, FAMISANAR). Son valor FIJO en pesos: NO se les
        # aplica el porcentaje SOAT del contrato.
        ya_propia = {m["codigo"].upper() for m in matches if m.get("catalogo") == "PROPIA_HUS"}
        agregadas = 0
        for cups_p, fila_p in tarifas_propias_hus_completas().items():
            if agregadas >= 60:
                break
            # La misma fila de la tabla escrita a mano (996101 = 996101H): una vez.
            if (
                cups_p.upper() in ya_propia
                or str(fila_p.get("codigo_ips") or "").upper() in ya_propia
            ):
                continue
            if _matchea(q, cups_p, fila_p.get("descripcion", "")):
                tipo_p = fila_p.get("tipo", "PROPIA")
                formula_p = (
                    f"Tarifa institucional propia del HUS ({tipo_p}). Es un valor "
                    "fijo en pesos: no se le aplica el porcentaje SOAT del contrato."
                )
                if anio != 2026:
                    # 27-10-2026: es la de 2026; el motor no tiene la de otro año.
                    formula_p = (
                        f"Es la tarifa de 2026, como referencia: el motor no tiene la "
                        f"resolución de tarifas del HUS de {anio}. " + formula_p
                    )
                matches.append(
                    {
                        "codigo": cups_p,
                        # El mismo catálogo y los mismos arreglos que el dictamen.
                        "descripcion": descripcion_del_catalogo_propio(cups_p, fila_p),
                        "norma": (
                            f"Tarifa propia HUS 2026 ({tipo_p}) · "
                            f"{resolucion_del_catalogo_propio(fila_p)}"
                        ),
                        "catalogo": "PROPIA_HUS",
                        "modalidad": "PROPIA_HUS_FIJA",
                        "codigo_cups": cups_p,
                        "codigo_ips": fila_p.get("codigo_ips"),
                        "factor_uvb": None,
                        "factor_smdlv": None,
                        "valor_pesos": int(fila_p["valor"]),
                        "anio_del_valor": 2026,
                        "uvb_vigente": valor_uvb_vigente(anio),
                        "porcentaje_aplicado": 0,
                        "formula": formula_p,
                    }
                )
                agregadas += 1

    # ── El puente CUPS → SOAT ───────────────────────────────────────────
    # 18-08-2026. Hasta hoy esta pantalla solo entendía el código SOAT
    # (21102, 19001…). El auditor no tiene ese código: tiene el CUPS que
    # sale en la factura (873420) o el nombre del procedimiento
    # («radiografía de rodilla»). Escribiendo cualquiera de los dos, la
    # pantalla devolvía CERO — y es justo lo que uno escribe cuando la EPS
    # objeta la tarifa. La tabla de homologación (10.024 CUPS) ya estaba
    # cargada; solo faltaba que la búsqueda la usara.
    # Los CUPS sin tarifa SOAT de base por decisión del auditor (no son resultados).
    sin_base_soat: list[dict] = []
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_BUSCAR_CODIGO_1}


@router.get("/buscar")
def buscar_codigo(
    q: str = Query(..., min_length=1, description="Código o descripción"),
    modalidad: str = Query("SOAT", description="SOAT | PROPIA"),
    pct: float = Query(0.0, ge=-100, le=200, description="% contractual"),
    anio: int = Query(2026, ge=2020, le=2030),
    limite: int = Query(20, ge=1, le=100),
    eps: Optional[str] = Query(None, description="Filtrar el pactado por EPS"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Busca códigos en SOAT 2026 + Propias HUS y devuelve el cálculo.

    Ejemplos:
      • /tarifa-liquidador/buscar?q=ecocardiograma&modalidad=PROPIA
      • /tarifa-liquidador/buscar?q=890402&modalidad=SOAT&pct=-5
    """
    mod = (modalidad or "").upper()
    matches = []

    # 27-10-2026: los años que se ponen lado a lado (primero el pedido), y la
    # tabla del año de prestación: 2025 con la Circular 025 de 2024, nunca con
    # la de 2026.
    anios_comparados = [anio] + [a for a in ANIOS_FICHA if a != anio]
    # 27-10-2026, revisión en contra: el mismo control de la ficha
    # (`tabla_cargada`). Sin la tabla del año cargada y comprobada, lo SOAT de ese
    # año no se liquida: se busca el código en la tabla de 2026 solo para decir
    # que existe, y la cifra va vacía, «no verificado». Antes la 39145 salía «Sin
    # resultados» y la cirugía en $0.
    anio_sin_tabla = anio in ANIOS_FICHA and not tabla_cargada(anio)
    catalogo_del_anio = tarifas_soat_por_anio(anio)
    catalogo_para_buscar = tarifas_soat_2026_completas() if anio_sin_tabla else catalogo_del_anio
    circular = circular_soat_del_anio(anio)
    etiqueta_soat = circular["catalogo"]

    def _por_anio(codigo_soat: str) -> list[dict]:
        return [valor_soat_por_anio(codigo_soat, a, pct) for a in anios_comparados]

    def _liquidacion_del_anio(factor_uvb: float | None, por_anio: list[dict]) -> dict:
        if anio_sin_tabla:
            return {
                "modalidad": "SOAT_NO_VERIFICADO",
                "factor_uvb": None,
                "uvb_vigente": valor_uvb_vigente(anio) if anio_con_uvb_propia(anio) else None,
                "porcentaje_aplicado": float(pct),
                "valor_pesos": None,
                "estado": "no_verificado",
                "formula": (
                    f"{nota_sin_tabla_soat(anio)} No se liquida {anio} con la tabla de 2026: "
                    "el valor de 2026 va en su columna."
                ),
            }
        if anio == 2025:
            # 27-10-2026: el valor impreso por la Circular 025 (decisión de Yesid), con
            # la cuenta al lado; lo mismo que la columna de 2025 (`valor_soat_por_anio`).
            v = por_anio[0]
            return {
                "modalidad": "SOAT_PCT" if pct != 0 else "SOAT_PLENO",
                "factor_uvb": v["uvb"],
                "uvb_vigente": valor_uvb_vigente(anio),
                "porcentaje_aplicado": float(pct),
                "valor_pesos": v["valor_pesos"],
                "valor_formula": v["valor_formula"],
                "estado": v["estado"],
                "formula": v["formula"],
            }
        liq = _liquidar_soat(factor_uvb, pct, anio)
        return {**liq, "valor_formula": liq["valor_pesos"], "estado": por_anio[0]["estado"]}

    # Fase 2b: movido tal cual a `_buscar_codigo_soat_y_propia`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _buscar_codigo_1 = _buscar_codigo_soat_y_propia(
        _liquidacion_del_anio=_liquidacion_del_anio,
        _por_anio=_por_anio,
        anio=anio,
        catalogo_para_buscar=catalogo_para_buscar,
        circular=circular,
        etiqueta_soat=etiqueta_soat,
        matches=matches,
        mod=mod,
        q=q,
    )
    sin_base_soat = _buscar_codigo_1["sin_base_soat"]
    if _buscar_codigo_1["cod"] is not _NO_EXISTE:
        cod = _buscar_codigo_1["cod"]
    if _buscar_codigo_1["desc"] is not _NO_EXISTE:
        desc = _buscar_codigo_1["desc"]
    if _buscar_codigo_1["factor_uvb"] is not _NO_EXISTE:
        factor_uvb = _buscar_codigo_1["factor_uvb"]
    if _buscar_codigo_1["liquidacion"] is not _NO_EXISTE:
        liquidacion = _buscar_codigo_1["liquidacion"]
    if _buscar_codigo_1["m"] is not _NO_EXISTE:
        m = _buscar_codigo_1["m"]
    if _buscar_codigo_1["por_anio"] is not _NO_EXISTE:
        por_anio = _buscar_codigo_1["por_anio"]
    # Fase 2b: movido tal cual a `_buscar_codigo_el_puente_cups_soat`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _buscar_codigo_2 = _buscar_codigo_el_puente_cups_soat(
        _liquidacion_del_anio=_liquidacion_del_anio,
        _por_anio=_por_anio,
        anio=anio,
        anio_sin_tabla=anio_sin_tabla,
        anios_comparados=anios_comparados,
        catalogo_para_buscar=catalogo_para_buscar,
        circular=circular,
        limite=limite,
        matches=matches,
        mod=mod,
        pct=pct,
        q=q,
        sin_base_soat=sin_base_soat,
        factor_uvb=locals().get("factor_uvb", _NO_EXISTE),
        liquidacion=locals().get("liquidacion", _NO_EXISTE),
        por_anio=locals().get("por_anio", _NO_EXISTE),
    )
    if _buscar_codigo_2["fila"] is not _NO_EXISTE:
        fila = _buscar_codigo_2["fila"]
    if _buscar_codigo_2["m"] is not _NO_EXISTE:
        m = _buscar_codigo_2["m"]

    # Fase 2b: movido tal cual a `_buscar_codigo_lo_pactado_y_el_orden`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _buscar_codigo_3 = _buscar_codigo_lo_pactado_y_el_orden(
        anio=anio,
        anios_comparados=anios_comparados,
        circular=circular,
        db=db,
        eps=eps,
        limite=limite,
        matches=matches,
        pct=pct,
        q=q,
        sin_base_soat=sin_base_soat,
        cod=locals().get("cod", _NO_EXISTE),
        desc=locals().get("desc", _NO_EXISTE),
        fila=locals().get("fila", _NO_EXISTE),
        m=locals().get("m", _NO_EXISTE),
    )
    fallback_cups = _buscar_codigo_3["fallback_cups"]
    pactadas = _buscar_codigo_3["pactadas"]
    vencidas = _buscar_codigo_3["vencidas"]

    todos = pactadas + matches[:limite] + sin_base_soat + vencidas + fallback_cups
    # Si piden un año del que no se conoce la UVB, se calcula con la del
    # último año conocido. Eso hay que decirlo: una factura de 2024
    # liquidada con la unidad de 2026 da una cifra que no se puede radicar.
    # 27-10-2026: 2025 ya tiene su tabla y su UVB; le falta el SMDLV de las
    # propias, y el aviso lo dice así (`advertencia_del_anio`). Sin la tabla
    # 2025 cargada y comprobada, el aviso dice que ese año va sin cifra.
    advertencia = advertencia_del_anio(anio)
    return {
        "advertencia": advertencia,
        "anios_comparados": [a for a in anios_comparados if a in ANIOS_FICHA],
        "query": q,
        "modalidad": mod or "AMBOS",
        "porcentaje_aplicado": pct,
        "anio": anio,
        "uvb_vigente": valor_uvb_vigente(anio),
        # `smdlv_vigente` se queda por compatibilidad: con un año sin SMDLV propio
        # trae el de 2026. `smdlv_propio` dice si es de verdad el de ese año.
        "smdlv_vigente": valor_smdlv_vigente(anio),
        "smdlv_propio": anio_con_smdlv_propio(anio),
        "total_resultados": len(matches),
        "total_mostrados": min(len(matches), limite),
        "total_pactadas": len(pactadas),
        "total_contratos_vencidos": sum(1 for t in vencidas if t["catalogo"] == "CONTRATO_VENCIDO"),
        # 27-10-2026: contratos que todavía no regían en el año del servicio.
        "total_contratos_no_vigentes": sum(
            1 for t in vencidas if t["catalogo"] == "CONTRATO_NO_VIGENTE"
        ),
        # 28-10-2026: contratos con las fechas al revés (desde posterior a hasta).
        "total_contratos_fechas_al_reves": sum(
            1 for t in vencidas if t["catalogo"] == "CONTRATO_FECHAS_AL_REVES"
        ),
        "total_fallback_cups": len(fallback_cups),
        "resultados": todos,
    }


class LiquidarManualInput(BaseModel):
    factor: float = Field(..., gt=0, description="Factor UVB o SMDLV")
    modalidad: str = Field("SOAT", description="SOAT | PROPIA")
    pct: float = Field(0.0, ge=-100, le=200)
    anio: int = Field(2026, ge=2020, le=2030)


@router.post("/liquidar-manual")
def liquidar_manual(
    data: LiquidarManualInput,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Calcula directamente sin código — el usuario digita el factor.

    Útil cuando el código NO está en el catálogo local pero tenés el
    factor del documento físico.
    """
    if data.modalidad.upper().startswith("PROPIA"):
        return _liquidar_propia(data.factor, data.anio)
    return _liquidar_soat(data.factor, data.pct, data.anio)


@router.get("/entidades")
def entidades_de_la_malla(current_user: UsuarioRecord = Depends(get_usuario_actual)):
    """Las entidades de la malla contractual, para la casilla «Entidad» (P-120)."""
    from app.services.malla_contractual import pagadores

    return {"entidades": pagadores()}


@router.get("/porcentaje-del-contrato", response_model=PorcentajeDelContrato)
def porcentaje_del_contrato_de(
    eps: str = Query(..., min_length=2, description="Entidad, como en la malla"),
    anio: int = Query(2026, ge=2020, le=2030),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El porcentaje SOAT del contrato que la malla da por vigente para la entidad en el
    año del servicio (P-120: la casilla «Entidad» lo llena sola)."""
    return porcentaje_del_contrato(eps.strip(), anio)


@router.get("/info-unidades")
def info_unidades(
    anio: int = Query(2026, ge=2020, le=2030),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Devuelve la UVB y el SMDLV vigentes + marco normativo.

    27-10-2026: la circular sale de `circular_soat_del_anio` (con 2025 decía la 047
    con la UVB de 2025), y un año sin UVB o sin SMDLV propio lo dice, en vez de
    escribir «UVB 2024 = $12.110».
    """
    circular = circular_soat_del_anio(anio)
    uvb_propia = anio_con_uvb_propia(anio)
    smdlv_propio = anio_con_smdlv_propio(anio)
    cargada = tabla_cargada(anio)
    uvb_texto = (
        f"UVB {anio} = {_cop(valor_uvb_vigente(anio))}"
        if uvb_propia
        else (
            f"El motor no tiene la UVB de {anio}: se usa la de {circular['anio_tabla']} "
            f"({_cop(valor_uvb_vigente(anio))})"
        )
    )
    # 27-10-2026, revisión en contra: sin la tabla 2025 decía la circular y la UVB, con
    # 0 códigos, y no decía que faltaba la tabla.
    if anio in ANIOS_FICHA and not cargada:
        uvb_texto += f". {nota_sin_tabla_soat(anio)}"
    smdlv_texto = (
        f"SMDLV {anio} ≈ {_cop(valor_smdlv_vigente(anio))}"
        if smdlv_propio
        else (
            f"El motor no tiene el SMDLV de {anio} ni su resolución de tarifas: las propias "
            "son las de 2026"
        )
    )
    return {
        "anio": anio,
        "uvb": valor_uvb_vigente(anio),
        "uvb_propia": uvb_propia,
        "tabla_cargada": cargada,
        "smdlv": valor_smdlv_vigente(anio),
        "smdlv_propio": smdlv_propio,
        "marco_soat": (
            f"{circular['manual']} — {circular['con_fecha']}, Decreto 780 de 2016 "
            f"(Anexo Técnico No. 1). {uvb_texto}"
        ),
        "marco_propias_hus": (
            "Tarifas propias ESE HUS — Resolución 054 de enero 30/2026 "
            "(unificada) y Resolución 124 de marzo 25/2026 (nuevos códigos "
            f"y modificaciones). {smdlv_texto}"
        ),
        "total_codigos_propios": len(TARIFAS_PROPIAS_HUS),
        "total_codigos_soat": len(tarifas_soat_por_anio(anio)),
    }


@router.get("/ficha", response_model=FichaLiquidador)
def ficha_del_liquidador(current_user: UsuarioRecord = Depends(get_usuario_actual)):
    """Todo lo que la pantalla del liquidador muestra alrededor de la calculadora.

    Datos clave 2026 y 2025, los pasos, las tarifas más consultadas, los topes,
    los conteos y las fuentes, cada cifra con su fuente y su estado. Lo arma
    `app/services/ficha_liquidador.py`; no toca la base de datos ni la IA.
    """
    return armar_ficha()


@router.get("/grupo", response_model=LiquidacionGrupo)
def liquidar_un_grupo(
    grupo: str = Query(..., description="Grupo quirúrgico: 02 a 13, o especial 20 a 23"),
    pct: float = Query(0.0, ge=-100, le=200, description="% contractual"),
    anio: int = Query(2026, ge=2020, le=2030),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Liquida un grupo quirúrgico por sus cinco componentes, 2026 y 2025 lado a lado."""
    liq = liquidar_grupo_por_anios(grupo, pct, anio)
    if liq is None:
        raise HTTPException(
            status_code=422,
            detail="El grupo quirúrgico va de 02 a 13, o especial de 20 a 23.",
        )
    return liq
