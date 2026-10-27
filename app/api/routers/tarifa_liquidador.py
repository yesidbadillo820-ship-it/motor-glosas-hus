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
                           completa (1.507 códigos, UVB $12.110)
  • Cirugías por grupo   — se suman sala + cirujano + ayudantía +
                           anestesiólogo + materiales del grupo quirúrgico
  • Tarifa PACTADA       — lo que el contrato de cada EPS pactó (base de datos)
  • DESCRIPCIONES_CUPS_2025 — fallback informativo (~150 códigos sin
    factor; cuando aparece acá pero no en los anteriores, se devuelve
    como "sin tarifa local — consulte el Manual SOAT 2026 oficial").

Modalidades soportadas:
  • SOAT_PLENO            (UVB × 12.110)
  • SOAT_PCT              (UVB × 12.110 × (1 + pct/100))
  • PROPIA_HUS            (FACTOR × SMDLV)
"""

from __future__ import annotations

import unicodedata
from datetime import date
from typing import Optional


from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual, get_auditor_o_superior
from app.database import get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord
from app.services.cups_soat_service import buscar_cups
from app.services.liquidador_cirugias import liquidar_cirugia
from app.services.homologador_cups import DESCRIPCIONES_CUPS_2025
from app.services.tarifas_oficiales import (
    TARIFAS_PROPIAS_HUS,
    base_soat_2026_de_un_cups,
    descripcion_del_catalogo_propio,
    es_atencion_integral,
    nombre_de_la_resolucion,
    pactado_soat,
    resolucion_del_catalogo_propio,
    tarifas_propias_hus_completas,
    tarifas_soat_2026_completas,
)
from app.services.uvb import (
    anio_con_unidad_propia,
    calcular_soat_con_factor,
    calcular_propia_hus,
    calcular_valor_pesos,
    valor_smdlv_vigente,
    valor_uvb_vigente,
)

router = APIRouter(prefix="/tarifa-liquidador", tags=["Tarifa Liquidador"])


# ─── Helpers ────────────────────────────────────────────────────────────


def _sin_tildes(texto: str) -> str:
    """'Osteosíntesis' → 'OSTEOSINTESIS'.

    El auditor escribe sin tildes. Con las 1.507 descripciones de la Circular
    047/2025 —llenas de tildes— buscar 'osteosintesis' no devolvía nada y el
    liquidador parecía vacío."""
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


def _cop(valor: float) -> str:
    """$99.907,5 — en formato colombiano, con los decimales que tenga."""
    entero = int(valor)
    decimales = f"{abs(valor) - abs(entero):.4f}"[2:].rstrip("0")
    texto = "$" + f"{entero:,}".replace(",", ".")
    return f"{texto},{decimales}" if decimales else texto


def _numero(valor: float) -> str:
    """8.25 → «8,25»."""
    return f"{valor:g}".replace(".", ",")


def _texto_del_porcentaje(pct: float) -> str:
    """−5 → «SOAT −5 %»; 0 → «SOAT pleno»."""
    if not pct:
        return "SOAT pleno"
    signo = "+" if pct > 0 else "\u2212"
    return f"SOAT {signo}{_numero(abs(pct))} %"


def _cuenta_del_porcentaje(valor_pleno: int, pct: float) -> tuple[int, str]:
    """El porcentaje del contrato sobre la tarifa plena, y la cuenta escrita.

    Es la cuenta de `uvb.aplicar_porcentaje` (regla de Yesid del 05-10-2026):
    el porcentaje sobre la tarifa ya a la centena, y otra vez a la centena.
    """
    valor = pactado_soat(valor_pleno, pct)
    exacto = valor_pleno * (100 + pct) / 100
    return valor, (
        f"con {_texto_del_porcentaje(pct)}: {_cop(valor_pleno)} × {_numero(100 + pct)} % = "
        f"{_cop(exacto)} → {_cop(valor)}"
    )


def _liquidar_soat(factor_uvb: float, pct: float, anio: int) -> dict:
    """Aplica fórmula SOAT con porcentaje contractual.

    27-10-2026: la fórmula escribe la cuenta que de verdad se hizo —las dos
    centenas—. La de antes, «UVB × $12.110 × (1 + -5.0/100)», rehecha a mano
    daba $100 de diferencia en 1.475 combinaciones de código y porcentaje.
    """
    valor = calcular_soat_con_factor(factor_uvb, pct, anio)
    uvb = valor_uvb_vigente(anio)
    pleno = calcular_valor_pesos(factor_uvb, anio)
    formula = f"{_numero(factor_uvb)} UVB × {_cop(uvb)} = {_cop(factor_uvb * uvb)} → {_cop(pleno)}"
    if pct:
        formula += "; " + _cuenta_del_porcentaje(pleno, pct)[1]
    return {
        "modalidad": "SOAT_PCT" if pct != 0 else "SOAT_PLENO",
        "factor_uvb": float(factor_uvb),
        "uvb_vigente": uvb,
        "porcentaje_aplicado": float(pct),
        "valor_pesos": valor,
        "formula": formula + " (cada paso a la centena más próxima)",
    }


def _liquidar_propia(
    factor_smdlv: float, anio: int, valor_oficial: int = 0, resolucion: str = ""
) -> dict:
    """Tarifa propia por SMDLV.

    27-10-2026: con el valor oficial de la Resolución, sale ese —el mismo que
    usa el dictamen (`buscar_tarifa_propia_hus`)—. Antes se recalculaba como
    factor × SMDLV aproximado y 76 de las 84 no cuadraban (hasta $6.900).
    """
    if valor_oficial and anio == 2026:
        return {
            "modalidad": "PROPIA_HUS",
            "factor_smdlv": float(factor_smdlv),
            "smdlv_vigente": valor_smdlv_vigente(anio),
            "valor_pesos": int(valor_oficial),
            "formula": (
                f"Valor oficial de la {resolucion or 'resolución de tarifas del HUS'}: "
                f"{_cop(valor_oficial)} ({_numero(factor_smdlv)} SMDLV). Es un valor fijo "
                "en pesos: no se le aplica el porcentaje SOAT del contrato."
            ),
        }
    valor = calcular_propia_hus(factor_smdlv, anio)
    return {
        "modalidad": "PROPIA_HUS",
        "factor_smdlv": float(factor_smdlv),
        "smdlv_vigente": valor_smdlv_vigente(anio),
        "valor_pesos": valor,
        "formula": (
            f"{factor_smdlv} SMDLV × ${valor_smdlv_vigente(anio):,} → "
            f"centena más próxima = ${valor:,}"
        ).replace(",", "."),
    }


def _fecha(valor) -> str:
    return valor.strftime("%d-%m-%Y") if valor else ""


def _vencido(fila: TarifaContratadaRecord) -> bool:
    hasta = fila.vigencia_hasta
    return bool(hasta) and hasta.date() < date.today()


def _tarifa_pactada(fila: TarifaContratadaRecord, anio: int, pct: float) -> dict:
    """Una fila de `tarifas_contratadas` como la ve el auditor.

    27-10-2026. La pactada «SOAT −5 %» (SOAT_PORCENTAJE) guarda $0 en
    `valor_pactado` y salía en $0, resaltada como lo que el hospital tiene derecho
    a cobrar. Se calcula con la tarifa SOAT plena del CUPS y la regla del 05-10;
    si el CUPS no tiene una sola equivalencia SOAT, no se elige una: se dice el
    porcentaje sin cifra. Con el contrato vencido no se llama pactada (MG-06).
    """
    contrato = fila.contrato_numero or "s/n"
    entidad = fila.eps or "la EPS"
    vigencia = ""
    if fila.vigencia_desde or fila.vigencia_hasta:
        vigencia = (
            f" Vigencia: del {_fecha(fila.vigencia_desde) or '—'} "
            f"al {_fecha(fila.vigencia_hasta) or '—'}."
        )
    factor_texto = fila.tipo_tarifa or "pactado"
    if fila.tipo_tarifa == "SOAT_PORCENTAJE":
        pct_contrato = float(fila.factor_ajuste or 0.0)
        factor_texto = _texto_del_porcentaje(pct_contrato)
        base = base_soat_2026_de_un_cups(fila.codigo_cups)
        if base:
            valor, cuenta = _cuenta_del_porcentaje(base["valor_pleno"], pct_contrato)
            detalle = (
                f"Pactado {factor_texto} en el contrato {contrato} con {entidad}. "
                f"Tarifa SOAT plena 2026 del código {base['codigo_soat']}: "
                f"{_cop(base['valor_pleno'])}; {cuenta}."
            )
        else:
            valor = None
            detalle = (
                f"Pactado {factor_texto} en el contrato {contrato} con {entidad}. Este CUPS "
                "no tiene una sola equivalencia SOAT: aplique el porcentaje a la referencia "
                "SOAT que corresponda, en las filas de abajo."
            )
    else:
        valor = int(round(fila.valor_pactado)) if fila.valor_pactado is not None else None
        detalle = (
            f"Valor pactado en el contrato {contrato} con {entidad} "
            f"(modalidad {fila.modalidad or 'no indicada'})."
        )
    if _vencido(fila):
        catalogo = "CONTRATO_VENCIDO"
        formula = (
            f"{detalle} El contrato venció el {_fecha(fila.vigencia_hasta)}: esta cifra no "
            "es lo pactado hoy. Sirve solo para servicios prestados mientras regía."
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
        "uvb_vigente": valor_uvb_vigente(anio),
        "porcentaje_aplicado": pct,
        "formula": formula + vigencia,
    }


# ─── Endpoints ──────────────────────────────────────────────────────────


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

    if mod in ("SOAT", "SOAT_PLENO", "SOAT_PCT", "AMBOS", ""):
        for cod, (factor_uvb, valor_pesos, desc, norma) in tarifas_soat_2026_completas().items():
            if _matchea(q, cod, desc):
                liquidacion = _liquidar_soat(factor_uvb, pct, anio)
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
                        "norma": norma,
                        "catalogo": "SOAT_INTEGRAL" if integral else "SOAT_2026",
                        "atencion_integral": integral,
                        **liquidacion,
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
                        "uvb_vigente": valor_uvb_vigente(anio),
                        "porcentaje_aplicado": 0,
                        "formula": (
                            f"Tarifa institucional propia del HUS ({tipo_p}). Es un valor "
                            "fijo en pesos: no se le aplica el porcentaje SOAT del contrato."
                        ),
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
    if mod in ("SOAT", "SOAT_PLENO", "SOAT_PCT", "AMBOS", ""):
        ya_listados = {m["codigo"] for m in matches}
        catalogo_soat = tarifas_soat_2026_completas()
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
                            "norma": f"Manual SOAT 2026 · grupo quirúrgico {cir['grupo']}",
                            "catalogo": "CIRUGIA_POR_GRUPO",
                            "modalidad": "CIRUGIA_GRUPO",
                            "codigo_cups": hallazgo["cups"],
                            "descripcion_cups": hallazgo["descripcion"],
                            "factor_uvb": cir["total_uvb"],
                            "factor_smdlv": None,
                            "valor_pesos": cir["total_pesos"],
                            "uvb_vigente": cir["uvb_vigente"],
                            "porcentaje_aplicado": pct,
                            "grupo": cir["grupo"],
                            "desglose": cir["lineas"],
                            "componentes_faltantes": cir["componentes_faltantes"],
                            "formula": cir["nota"],
                        }
                    )
                # Una cirugía no lista además su código SOAT crudo.
                continue
            for mapeo in hallazgo["homologaciones"]:
                cod_soat = str(mapeo.get("soat") or "").strip()
                fila = catalogo_soat.get(cod_soat)
                if not fila or cod_soat in ya_listados:
                    continue
                ya_listados.add(cod_soat)
                factor_uvb, _v, desc_soat, norma = fila
                matches.append(
                    {
                        "codigo": cod_soat,
                        "descripcion": desc_soat,
                        "norma": norma,
                        "catalogo": "CUPS_HOMOLOGADO_SOAT",
                        "codigo_cups": hallazgo["cups"],
                        "descripcion_cups": hallazgo["descripcion"],
                        **_liquidar_soat(factor_uvb, pct, anio),
                    }
                )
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

    # ── La tarifa REALMENTE pactada (base de datos) ──────────────────────
    # 18-08-2026. Los catálogos de arriba (SOAT, Propias, homologación) dan lo
    # que el Manual dice que vale un código. Pero lo que el hospital cobra es
    # lo que quedó PACTADO en el contrato, y eso vive en la BD (las 6.655
    # tarifas de FAMISANAR, etc.). El liquidador nunca la miraba. Sin esto, la
    # colecistectomía salía a su valor SOAT por grupo y no a los $6.296.900
    # que de verdad se pactaron por TARIFA PROPIA.
    codigos_para_pactado = {q.strip().upper()}
    for m in matches:
        cc = str(m.get("codigo_cups") or "").strip().upper()
        if cc:
            codigos_para_pactado.add(cc)
    codigos_para_pactado.discard("")

    pactadas: list[dict] = []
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
            tarifa = _tarifa_pactada(fila, anio, pct)
            (vencidas if tarifa["catalogo"] == "CONTRATO_VENCIDO" else pactadas).append(tarifa)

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
    if not matches and not pactadas and not vencidas and q:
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
                        "porcentaje_aplicado": pct,
                        "catalogo": "CUPS_2025_DESCRIPTIVO",
                        "norma": "Catálogo CUPS curado (sin factor tarifario local)",
                        "formula": (
                            "Sin factor en catálogos locales. Consulta el Manual SOAT "
                            "2026 oficial (Circular 047/2025) o el contrato vigente "
                            "para obtener el factor UVB/SMDLV de este código."
                        ),
                    }
                )
        # Limitar fallback a 30 para no saturar
        fallback_cups = fallback_cups[:30]

    todos = pactadas + matches[:limite] + vencidas + fallback_cups
    # Si piden un año del que no se conoce la UVB, se calcula con la del
    # último año conocido. Eso hay que decirlo: una factura de 2024
    # liquidada con la unidad de 2026 da una cifra que no se puede radicar.
    advertencia = None
    if not anio_con_unidad_propia(anio):
        _uvb = f"{valor_uvb_vigente(anio):,}".replace(",", ".")
        _smdlv = f"{valor_smdlv_vigente(anio):,}".replace(",", ".")
        advertencia = (
            f"No se conoce la UVB ni el SMDLV de {anio}: los valores se calcularon "
            f"con ${_uvb} (UVB) y ${_smdlv} (SMDLV), que son los del último año "
            "cargado. Verifique la resolución de ese año antes de usar la cifra."
        )
    return {
        "advertencia": advertencia,
        "query": q,
        "modalidad": mod or "AMBOS",
        "porcentaje_aplicado": pct,
        "anio": anio,
        "uvb_vigente": valor_uvb_vigente(anio),
        "smdlv_vigente": valor_smdlv_vigente(anio),
        "total_resultados": len(matches),
        "total_mostrados": min(len(matches), limite),
        "total_pactadas": len(pactadas),
        "total_contratos_vencidos": len(vencidas),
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


@router.get("/info-unidades")
def info_unidades(
    anio: int = Query(2026, ge=2020, le=2030),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Devuelve la UVB y el SMDLV vigentes + marco normativo."""
    return {
        "anio": anio,
        "uvb": valor_uvb_vigente(anio),
        "smdlv": valor_smdlv_vigente(anio),
        "marco_soat": (
            "Manual Tarifario SOAT — Circular Externa 047 de 2025 MinSalud, "
            "Decreto 780 de 2016 (Anexo Técnico No. 1). "
            f"UVB {anio} = ${valor_uvb_vigente(anio):,}"
        ).replace(",", "."),
        "marco_propias_hus": (
            "Tarifas propias ESE HUS — Resolución 054 de enero 30/2026 "
            "(unificada) y Resolución 124 de marzo 25/2026 (nuevos códigos "
            f"y modificaciones). SMDLV {anio} ≈ ${valor_smdlv_vigente(anio):,}"
        ).replace(",", "."),
        "total_codigos_propios": len(TARIFAS_PROPIAS_HUS),
        "total_codigos_soat": len(tarifas_soat_2026_completas()),
    }
