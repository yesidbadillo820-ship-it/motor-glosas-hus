"""Servicio de consulta y evaluación de tarifas pactadas.

Cuando una glosa es tipo TARIFAS (TA*) con CUPS identificado, este servicio:
  1. Busca la tarifa pactada en la tabla `tarifas_contratadas`.
  2. Evalúa si la glosa tiene mérito o no (facturado vs. pactado).
  3. Devuelve una recomendación de acción para el auditor.

No depende de IA — es lógica pura basada en el contrato cargado por el
coordinador. La recomendación es un "cheat sheet" para el auditor.

Uso típico desde `glosa_service.analizar()`:
    from app.services.tarifa_lookup_service import evaluar_glosa_tarifa
    info = evaluar_glosa_tarifa(db, eps="FAMISANAR EPS", cups="890202",
                                 valor_facturado=100_000, valor_objetado=16_200)
    if info["encontrada"]:
        # Inyectar al prompt / mostrar banner
        ...
"""

from __future__ import annotations

import logging
import re

from typing import Optional

from sqlalchemy.orm import Session

from app.models.db import TarifaContratadaRecord


def _pesos(valor) -> str:
    """`2072200` → `$2.072.200`. Punto de miles, como se escribe en Colombia.

    21-08-2026. Acá se escribía `f"{_pesos(x)}"`, que produce `$2,072,200` — con
    COMA. En Colombia la coma es el separador decimal: eso se lee como dos con
    setenta y dos milésimas. Yesid lo vio en el panel de tarifa pactada y en la
    línea de «Valor en disputa». Una cifra mal escrita en una respuesta de
    glosa es una discusión que nadie quiere tener con la EPS.
    """
    return "$" + f"{int(round(float(valor or 0))):,}".replace(",", ".")


def _la_tabla_soat(soat_2026: dict | None, factor_pct: float) -> str:
    """La tarifa SOAT 2026 del CUPS, dicha para el auditor, o vacío."""
    if not soat_2026:
        return ""
    from app.services.tarifas_oficiales import pactado_soat

    from app.services.generador.tarifas import _uvb

    pleno = float(soat_2026["valor_pleno"])
    if soat_2026.get("cuenta"):
        # P-121 (09-12-2026): la radiografía comparativa, sumada a su región.
        cual = f"la de la radiografía comparativa: {soat_2026['cuenta']}"
    else:
        cual = (
            f"el código {soat_2026['codigo_soat']}: {_uvb(soat_2026['uvb'])} UVB × $12.110 = "
            f"{_pesos(pleno)}, a la centena"
        )
    return (
        f" La tarifa SOAT 2026 de este CUPS (Circular 047/2025) es {cual}; con el "
        f"{_pct(factor_pct)} pactado, otra vez a la centena, "
        f"{_pesos(pactado_soat(pleno, factor_pct))}. Vale si el servicio es de 2026."
    )


def _pct(factor_pct: float) -> str:
    """−12.5 → «−12,5 %»; −15 → «−15 %»: el porcentaje con sus decimales."""
    from app.services.generador.tarifas import _porcentaje

    signo = "+" if factor_pct > 0 else ("−" if factor_pct < 0 else "")
    return f"{signo}{_porcentaje(abs(factor_pct))} %"


def _eps_matchea(eps_glosa: str, eps_tarifa: str) -> bool:
    """Match permisivo de EPS por tokens significativos.

    El ilike('%X%') falla cuando los nombres no se contienen mutuamente,
    como con "DISPENSARIO MEDICO BUCARAMANGA" (plan EPS oficial) vs
    "DISPENSARIO MEDICO DMBUG" (nombre con que se carga el contrato).
    Este matcher comparte la lógica con app.services.dictamen_stale para
    consistencia.
    """
    if not eps_glosa or not eps_tarifa:
        return False
    try:
        from app.services.dictamen_stale import _matchea_eps
    except Exception:
        return False
    return _matchea_eps(eps_glosa, eps_tarifa)


def _buscar(db: Session, eps: str, cups: str) -> Optional[TarifaContratadaRecord]:
    """Busca la tarifa activa más reciente para (eps, cups).

    Match en EPS en dos pasadas:
      1. Substring case-insensitive (ilike '%X%') — ruta rápida cuando los
         nombres se contienen mutuamente (ej. "FAMISANAR" ⊂ "FAMISANAR EPS").
      2. Token-based — comparte ≥2 palabras significativas con la EPS de la
         tarifa, o sigla única (DMBUG, FOMAG) que aparezca en el otro
         nombre. Cubre el caso real "DISPENSARIO MEDICO BUCARAMANG" ↔
         "DISPENSARIO MEDICO DMBUG".

    Orden de matching de CUPS (Ronda 45 — Res. 2641/2025):
      1. Match directo por codigo_cups
      2. Match por codigo_ips (código interno del prestador cargado
         desde el Excel del contrato, ej. '39147B-18' del HUS)
      3. Homologación Res. 2641/2025 → rebusca por CUPS oficial
    """
    if not eps or not cups:
        return None
    eps = eps.strip()
    cups = cups.strip()
    if not eps or not cups:
        return None

    def _resolver_por_eps(filas: list[TarifaContratadaRecord]) -> Optional[TarifaContratadaRecord]:
        """De una lista de tarifas (mismo CUPS), elige la que matchea la EPS."""
        for f in filas:
            if _eps_matchea(eps, f.eps or ""):
                return f
        return None

    # 1) Match directo por CUPS oficial — primero ilike (rápido), luego
    # token-based sobre el universo de tarifas con ese CUPS.
    fila = (
        db.query(TarifaContratadaRecord)
        .filter(TarifaContratadaRecord.activa == 1)
        .filter(TarifaContratadaRecord.eps.ilike(f"%{eps}%"))
        .filter(TarifaContratadaRecord.codigo_cups == cups)
        .order_by(TarifaContratadaRecord.creado_en.desc())
        .first()
    )
    if fila:
        return fila
    # Fallback: traer todas las tarifas activas con ese CUPS y filtrar por
    # tokens de EPS en Python (suelen ser 1-5 candidatos máx).
    candidatos = (
        db.query(TarifaContratadaRecord)
        .filter(TarifaContratadaRecord.activa == 1)
        .filter(TarifaContratadaRecord.codigo_cups == cups)
        .order_by(TarifaContratadaRecord.creado_en.desc())
        .limit(20)
        .all()
    )
    fila = _resolver_por_eps(candidatos)
    if fila:
        return fila

    # 1b) El mismo CUPS con o sin el cero de adelante (24-08-2026).
    #
    # Excel guarda los CUPS como número y se come el cero inicial: 010101
    # queda 10101. En el Excel de POSITIVA entraron así 4.742 tarifas, y como
    # esta búsqueda compara texto EXACTO, una glosa que llega con 010101 no
    # encontraba la tarifa guardada como 10101 — el motor decía «sin tarifa
    # pactada» teniéndola. Se reintenta con la otra forma del mismo código;
    # solo dígitos, para no tocar códigos con letra (890283H) ni compuestos.
    variantes = set()
    if cups.isdigit():
        if len(cups) == 5:
            variantes.add(cups.zfill(6))
        if len(cups) == 6 and cups.startswith("0"):
            variantes.add(cups.lstrip("0"))
    for otra in variantes:
        candidatos = (
            db.query(TarifaContratadaRecord)
            .filter(TarifaContratadaRecord.activa == 1)
            .filter(TarifaContratadaRecord.codigo_cups == otra)
            .order_by(TarifaContratadaRecord.creado_en.desc())
            .limit(20)
            .all()
        )
        fila = _resolver_por_eps(candidatos)
        if fila:
            return fila

    # 2) Match por codigo_ips — misma estrategia
    fila = (
        db.query(TarifaContratadaRecord)
        .filter(TarifaContratadaRecord.activa == 1)
        .filter(TarifaContratadaRecord.eps.ilike(f"%{eps}%"))
        .filter(TarifaContratadaRecord.codigo_ips == cups)
        .order_by(TarifaContratadaRecord.creado_en.desc())
        .first()
    )
    if fila:
        return fila
    candidatos = (
        db.query(TarifaContratadaRecord)
        .filter(TarifaContratadaRecord.activa == 1)
        .filter(TarifaContratadaRecord.codigo_ips == cups)
        .order_by(TarifaContratadaRecord.creado_en.desc())
        .limit(20)
        .all()
    )
    fila = _resolver_por_eps(candidatos)
    if fila:
        return fila

    # 3) Homologación Res. 2641/2025 — si el código entrada es viejo, lo
    # traducimos al CUPS oficial y reintentamos.
    try:
        from app.services.homologador_cups import homologar_cups

        homo = homologar_cups(cups, db=db, eps=eps)
        if homo and homo.get("cups_oficial") and homo["cups_oficial"] != cups:
            cups_oficial = homo["cups_oficial"]
            fila = (
                db.query(TarifaContratadaRecord)
                .filter(TarifaContratadaRecord.activa == 1)
                .filter(TarifaContratadaRecord.eps.ilike(f"%{eps}%"))
                .filter(TarifaContratadaRecord.codigo_cups == cups_oficial)
                .order_by(TarifaContratadaRecord.creado_en.desc())
                .first()
            )
            if fila:
                return fila
            candidatos = (
                db.query(TarifaContratadaRecord)
                .filter(TarifaContratadaRecord.activa == 1)
                .filter(TarifaContratadaRecord.codigo_cups == cups_oficial)
                .order_by(TarifaContratadaRecord.creado_en.desc())
                .limit(20)
                .all()
            )
            fila = _resolver_por_eps(candidatos)
            if fila:
                return fila
    except Exception as e:
        # Antes se callaba (28-11-2026): si la homologación de la Res. 2641/2025 fallaba,
        # el motor seguía como si la EPS no tuviera tarifa pactada para ese CUPS.
        logging.getLogger("motor_glosas.tarifa_lookup").warning(
            f"[TARIFA] {eps} / {cups}: no pude buscar la tarifa pactada por el CUPS homologado: {e}"
        )

    return None


def calcular_valor_pactado(tarifa: TarifaContratadaRecord, valor_soat_base: float = 0.0) -> float:
    """Calcula el valor pactado final según el tipo de tarifa.

    - VALOR_FIJO → devuelve `valor_pactado` directo.
    - SOAT_PORCENTAJE → aplica `factor_ajuste` sobre `valor_soat_base`.
      Ej: factor=-5 y soat=100.000 → 100.000 × 0.95 = 95.000.
      Si `valor_soat_base=0`, no podemos calcular y devolvemos 0.
    """
    if not tarifa:
        return 0.0
    if (tarifa.tipo_tarifa or "VALOR_FIJO") == "VALOR_FIJO":
        return float(tarifa.valor_pactado or 0.0)
    factor = float(tarifa.factor_ajuste or 0.0)
    if valor_soat_base <= 0:
        return 0.0
    return round(valor_soat_base * (1 + factor / 100.0), 2)


# Frases en el motivo de la glosa que indican que la EPS está cuestionando
# la EXISTENCIA del contrato (no un cálculo de diferencia). Cuando se
# detectan, NO conviene aceptar parcial aunque haya sobrecargo HUS — la
# defensa correcta es defender íntegro porque el motivo de la EPS es falso,
# y ajustar el sobrecargo internamente con nota crédito.
_FRASES_CUESTIONA_CONTRATO = (
    "NO HAY CONTRATO",
    "NO EXISTE CONTRATO",
    "SIN CONTRATO",
    "AUSENCIA DE CONTRATO",
    "MAYOR VALOR COBRADO",
    "TARIFA NO PACTADA",
    "SIN PACTO",
    "NO SE RECONOCE",
    "NO PROCEDE",
    "FUERA DEL CONTRATO",
    "NO CONTEMPLADO",
    "NO INCLUIDO",
    "EXCEDE EL CONTRATO",
)


def _motivo_cuestiona_contrato(motivo_glosa: str) -> bool:
    """True si el motivo de la EPS niega la existencia/aplicación del contrato.

    En estos casos se defiende íntegro, porque el argumento de la EPS es falso.
    La diferencia con lo pactado la mira el auditor: desde el 26-11-2026 (MG-25)
    el motor ya no propone una nota crédito por ella.
    """
    if not motivo_glosa:
        return False
    import re
    import unicodedata

    nfkd = unicodedata.normalize("NFKD", motivo_glosa)
    sin_dia = "".join(c for c in nfkd if not unicodedata.combining(c))
    txt = re.sub(r"\s+", " ", sin_dia).upper()
    return any(f in txt for f in _FRASES_CUESTIONA_CONTRATO)


# 06-10-2026 (GL-4961 y GL-4962) — LO OBJETADO A VECES ES SOLO LA DIFERENCIA.
# «SE GLOSA MAYOR VALOR COBRADO … SE RECONOCE SOAT UVB … SE AJUSTA LA
# DIFERENCIA»: la entidad pagó una parte y objetó el resto. Ahí lo objetado
# ($175.400) no es el renglón facturado ($254.500), y suponerlos iguales lleva
# a concluir «facturó menos de lo pactado, la glosa es injustificada» sobre un
# número que no es el de la factura. «DIFERENCIAS» en plural no cuenta: es la
# definición de la causal TA0201 («presenta diferencias con los valores
# pactados»). «NO SE RECONOCE» tampoco: ahí se objeta el renglón entero.
_RE_LO_OBJETADO_ES_LA_DIFERENCIA = re.compile(
    r"\bMAYOR VALOR\b|\bDIFERENCIA\b|(?<!\bNO )\bSE RECONOCEN?\b|\bEXCEDENTE\b|\bSOBRECOSTO\b"
)


def _lo_objetado_es_la_diferencia(motivo_glosa: str) -> bool:
    """True si la glosa dice que objeta solo la diferencia, no el renglón entero."""
    if not motivo_glosa:
        return False
    import unicodedata

    nfkd = unicodedata.normalize("NFKD", motivo_glosa)
    sin_tildes = "".join(c for c in nfkd if not unicodedata.combining(c))
    return bool(_RE_LO_OBJETADO_ES_LA_DIFERENCIA.search(re.sub(r"\s+", " ", sin_tildes).upper()))


def fila_se_contradice(modalidad: str, tipo: str, factor_pct: float) -> bool:
    """¿La fila del catálogo dice dos cosas que no pueden ser las dos ciertas?

    POR QUÉ (24-08-2026). La auditoría encontró el mismo contrato —el 0525 de
    2017 de POSITIVA— y el mismo CUPS 010101 leídos de dos maneras dentro del
    mismo lote: un expediente dijo «tarifa pactada $915.051, modalidad SOAT» y
    otros dos dijeron «SOAT −15 %». El 85 % de $915.051 es $777.793, así que
    una de las dos lecturas está mal.

    Pasa cuando la MODALIDAD de la fila anuncia un descuento («SOAT -15 %»)
    pero la fila declara el descuento en CERO: ahí no se puede saber si el
    valor guardado ya lo trae aplicado o si hay que aplicárselo.

    La condición mira SOLO adentro de la fila, a propósito. Una regla más
    ancha —por ejemplo, mirar también el factor de la ficha de la EPS— marcaría
    casi toda glosa de tarifa, porque 13 de las 14 fichas tienen factor menor
    que 1. Y un aviso que sale siempre es un aviso que el auditor aprende a
    ignorar.
    """
    anuncia_descuento = re.search(
        r"(SOAT|ISS|UVB|UVR|UVT)\s*[-−–]\s*\d{1,3}\s*%", (modalidad or "").upper()
    )
    return bool(tipo == "VALOR_FIJO" and factor_pct == 0 and anuncia_descuento)


def _recomendacion(
    valor_facturado: float,
    valor_pactado: float,
    valor_objetado: float,
    *,
    es_soat_pct: bool = False,
    factor_pct: float = 0.0,
    valor_reconocido: float = 0.0,
    motivo_glosa: str = "",
    soat_2026: dict | None = None,
    soat_descartado: str | None = None,
    facturado_asumido: bool = False,
) -> dict:
    """Compara facturado vs pactado y sugiere acción.

    `facturado_asumido` (28-10-2026): el facturado no se leyó, se supuso igual a
    lo objetado. Sobre un supuesto no se concluye: se recomienda como si faltara
    («❔ Falta el valor facturado») y se le pregunta al auditor la cifra.

    Reglas VALOR_FIJO:
      - facturado == pactado (±$1) → glosa INJUSTIFICADA (defender 100%)
      - facturado > pactado, diferencia cabe en objetado → REVISAR: el escrito
        defiende todo y la diferencia la mira el auditor. Si el motivo de la
        glosa cuestiona el CONTRATO (ej. "no hay contrato", "mayor valor
        cobrado"), defender íntegro. Hasta el 26-11-2026 era «aceptar parcial»,
        o «ajuste interno con nota crédito»; desde MG-25 el motor no propone
        ninguno de los dos.
      - facturado < pactado → defender (cobró menos del pactado)
      - diferencia excede objetado → revisar manualmente

    Reglas SOAT_PORCENTAJE:
      - Si no conocemos valor SOAT base, no podemos calcular el pactado
        absoluto; pero si tenemos `valor_facturado` y `valor_reconocido`
        podemos comparar las **interpretaciones** de SOAT base de cada parte
        y recomendar DEFENDER (ambas aplican el mismo factor; la
        discrepancia es sobre la tarifa SOAT oficial del CUPS).
    """
    tolerancia = 1.0
    cuestiona_contrato = _motivo_cuestiona_contrato(motivo_glosa)
    # 28-10-2026 (prueba a mano de Yesid, caso 4, GL-6843, ratificación COOSALUD).
    # El cuadro dijo «✅ Defender 100% (facturado < pactado) … La glosa es
    # INJUSTIFICADA» con un facturado de $9.800 que nadie leyó: se supuso igual a lo
    # objetado. En el mismo análisis el recuadro ámbar decía que el motor no pudo
    # hacer la cuenta. El supuesto se sigue mostrando, marcado, en la fila del
    # facturado; lo que ya no hace es sostener una conclusión.
    supuesto = facturado_asumido and valor_facturado > 0
    if supuesto:
        valor_facturado = 0.0

    # Rama SOAT_PORCENTAJE: siempre inferir SOAT base implícito de HUS y EPS
    # desde los valores facturado/reconocido, y explicar la discrepancia.
    if es_soat_pct:
        multiplicador = 1 + factor_pct / 100.0
        soat_base_hus = (
            (valor_facturado / multiplicador)
            if (valor_facturado > 0 and multiplicador > 0)
            else 0.0
        )
        soat_base_eps = (
            (valor_reconocido / multiplicador)
            if (valor_reconocido > 0 and multiplicador > 0)
            else 0.0
        )
        # 05-10-2026 (revisión de la cuenta SOAT): con la tabla SOAT 2026 del
        # CUPS a la vista, si lo facturado pasa lo pactado no se recomienda
        # «defender íntegramente»: la diferencia favorece a la entidad (si el
        # servicio es de 2026), y eso lo decide el auditor.
        if soat_2026 and valor_facturado > 0:
            from app.services.tarifas_oficiales import pactado_soat

            pactado_2026 = pactado_soat(soat_2026["valor_pleno"], factor_pct)
            if valor_facturado > pactado_2026 + 100:
                return {
                    "accion": "REVISAR",
                    "titulo": "❔ Lo facturado pasa el SOAT 2026 con el descuento pactado",
                    "razon": (
                        f"Contrato pactado: SOAT {_pct(factor_pct)}. Se facturaron "
                        f"{_pesos(valor_facturado)}."
                        + _la_tabla_soat(soat_2026, factor_pct)
                        + f" Si es así, la diferencia, {_pesos(valor_facturado - pactado_2026)}, "
                        "favorece a la entidad. El escrito defiende toda la glosa "
                        "(desde el motor no se acepta nada, MG-25): revise cómo "
                        "sustentar el mayor valor."
                    ),
                    "valor_a_defender": 0.0,
                    "valor_a_aceptar": 0.0,
                    "diferencia": valor_facturado - pactado_2026,
                    "soat_base_hus": soat_base_hus,
                    "soat_base_eps": soat_base_eps,
                }
        if valor_facturado > 0 and valor_reconocido > 0:
            return {
                "accion": "DEFENDER_TOTAL",
                "titulo": "✅ Defender (discrepancia sobre SOAT base, no sobre descuento)",
                "razon": (
                    f"Contrato pactado: SOAT {_pct(factor_pct)}. HUS facturó "
                    f"{_pesos(valor_facturado)}, lo que implica valor SOAT base "
                    f"{_pesos(soat_base_hus)} para el CUPS. La EPS reconoce "
                    f"{_pesos(valor_reconocido)} (implica SOAT base {_pesos(soat_base_eps)}). "
                    "Ambas partes aplican el mismo descuento pactado — el conflicto "
                    "es sobre la tarifa SOAT oficial del CUPS. Verificar Circular "
                    "Externa 047/2025 MinSalud (Manual SOAT 2026 indexado a UVB — "
                    "UVB 2026 = $12.110) y el Decreto 780/2016; si HUS aplicó el "
                    f"SOAT correcto, defender íntegramente los {_pesos(valor_facturado)}."
                    + _la_tabla_soat(soat_2026, factor_pct)
                ),
                "valor_a_defender": valor_objetado,
                "valor_a_aceptar": 0.0,
                "diferencia": valor_objetado,
                "soat_base_hus": soat_base_hus,
                "soat_base_eps": soat_base_eps,
            }
        return {
            "accion": "REVISAR",
            "titulo": "❔ SOAT base no identificado",
            # 05-10-2026: el valor SOAT base SÍ está cargado (Circular 047,
            # desde el 11-09). Lo que puede faltar es que el CUPS tenga un solo
            # código SOAT con tarifa directa.
            "razon": (
                f"Contrato pactado: SOAT {_pct(factor_pct)}. No se extrajo "
                "facturado/reconocido del texto."
                + (
                    _la_tabla_soat(soat_2026, factor_pct)
                    if soat_2026
                    else f" {soat_descartado}"
                    if soat_descartado
                    else " El CUPS no tiene un solo código SOAT con tarifa directa en la "
                    "Circular 047/2025 MinSalud, así que el SOAT base hay que buscarlo a "
                    "mano en el Manual SOAT 2026 (UVB 2026 = $12.110) y calcular tarifa "
                    f"pactada = Tarifa_UVB × $12.110 × {multiplicador:.3f}."
                )
            ),
            "valor_a_defender": valor_objetado,
            "valor_a_aceptar": 0.0,
            "diferencia": 0.0,
            "soat_base_hus": soat_base_hus,
            "soat_base_eps": soat_base_eps,
        }

    # SIN CIFRA FACTURADA NO HAY NADA QUE COMPARAR (24-08-2026).
    #
    # En este motor, "facturado = 0" no quiere decir que el hospital cobrara
    # cero: quiere decir que no se pudo leer la cifra del caso. Pero las reglas
    # de abajo comparan numeros, y 0 < 915.051 es cierto, asi que el sistema
    # concluia "el hospital facturo menos que lo pactado, la glosa es
    # INJUSTIFICADA, defender el 100%". Defender el 100% de nada.
    #
    # Salio impreso asi en el dictamen GL-204 (POSITIVA, CUPS 010101), con la
    # caja verde y todo. Y el auditor NO veia de donde salia: el panel esconde
    # la fila del valor facturado justamente cuando vale 0.
    if valor_facturado <= 0 and valor_pactado > 0:
        return {
            "accion": "REVISAR",
            "titulo": "❔ Falta el valor facturado",
            "razon": (
                f"La tarifa pactada del contrato es {_pesos(valor_pactado)}, pero en "
                + (
                    "este caso el facturado no se leyó de la factura: el motor lo supuso "
                    f"igual a lo objetado ({_pesos(valor_objetado)}), y con una cifra "
                    "supuesta no hay con qué compararla. ¿Cuánto facturó el hospital por "
                    "este servicio? Confírmelo en la factura y vuelva a analizar. "
                    if supuesto
                    else "este caso no quedó registrado cuánto facturó el hospital, así "
                    "que no hay con qué compararla. Capture el valor facturado y vuelva "
                    "a analizar. "
                )
                + "NO se puede afirmar que la glosa sea injustificada sin esa cifra."
            ),
            "valor_a_defender": valor_objetado,
            "valor_a_aceptar": 0.0,
            "diferencia": 0.0,
        }

    diferencia_abs = round(valor_facturado - valor_pactado, 2)

    if abs(diferencia_abs) <= tolerancia and valor_pactado > 0:
        return {
            "accion": "DEFENDER_TOTAL",
            "titulo": "✅ Defender 100%",
            "razon": (
                f"El valor facturado ({_pesos(valor_facturado)}) coincide con la "
                f"tarifa pactada ({_pesos(valor_pactado)}). La glosa es "
                f"INJUSTIFICADA: la EPS no puede glosar lo que ella misma pactó."
            ),
            "valor_a_defender": valor_pactado,
            "valor_a_aceptar": 0.0,
            "diferencia": 0.0,
        }

    if valor_pactado > 0 and valor_facturado < valor_pactado:
        return {
            "accion": "DEFENDER_TOTAL",
            "titulo": "✅ Defender 100% (facturado < pactado)",
            "razon": (
                f"El hospital facturó {_pesos(valor_facturado)}, MENOR al "
                f"pactado ({_pesos(valor_pactado)}). La glosa es INJUSTIFICADA: "
                f"lo cobrado está dentro del contrato."
            ),
            "valor_a_defender": valor_facturado,
            "valor_a_aceptar": 0.0,
            "diferencia": 0.0,
        }

    if valor_pactado > 0 and diferencia_abs > tolerancia:
        cabe_en_objetado = valor_objetado > 0 and diferencia_abs <= valor_objetado + tolerancia
        if cabe_en_objetado:
            # Si el motivo de la EPS cuestiona la EXISTENCIA del contrato
            # (no un cálculo), se defiende íntegro: el catálogo sí tiene la tarifa.
            # Hasta el 26-11-2026 se sugería además una nota crédito interna por la
            # diferencia; desde MG-25 el motor no la propone: la mira el auditor.
            if cuestiona_contrato:
                return {
                    "accion": "DEFENDER_TOTAL",
                    "titulo": "🛡 Defender íntegro (no ceder al argumento de la EPS)",
                    "razon": (
                        f"La EPS objeta {_pesos(valor_objetado)} alegando que NO hay "
                        f"contrato pactado, pero el catálogo SÍ tiene tarifa para "
                        f"este CUPS ({_pesos(valor_pactado)}). Defender íntegros los "
                        f"{_pesos(valor_objetado)}. Lo facturado pasa lo pactado en "
                        f"{_pesos(diferencia_abs)}: revise esa diferencia antes de radicar. "
                        "Desde el motor no se acepta nada (MG-25)."
                    ),
                    "valor_a_defender": valor_objetado,
                    "valor_a_aceptar": 0.0,
                    "diferencia": diferencia_abs,
                }
            # 26-11-2026 (MG-25, P-251; Yesid: «el motor nunca va aceptar nada»). Hasta
            # ese día la recomendación era «Aceptar parcial por la diferencia». Ahora el
            # escrito defiende todo lo objetado y el auditor revisa la diferencia.
            return {
                "accion": "REVISAR",
                "titulo": "⚠ Lo facturado pasa lo pactado: se defiende todo y lo revisa el auditor",
                "razon": (
                    f"El hospital facturó {_pesos(valor_facturado)} y la tarifa pactada es "
                    f"{_pesos(valor_pactado)}: la diferencia, {_pesos(diferencia_abs)}, le da "
                    "la razón a la entidad en esa parte. El escrito defiende toda la glosa, "
                    "sin decir que lo facturado corresponde a lo pactado: desde el motor no "
                    "se acepta nada (MG-25). Revise la diferencia antes de radicar."
                ),
                "valor_a_defender": valor_objetado,
                "valor_a_aceptar": 0.0,
                "diferencia": diferencia_abs,
            }
        else:
            return {
                "accion": "REVISAR",
                "titulo": "❗ Revisar manualmente",
                "razon": (
                    f"La diferencia facturado-pactado ({_pesos(diferencia_abs)}) "
                    f"EXCEDE el valor objetado por la EPS ({_pesos(valor_objetado)}). "
                    f"Revisar si hay más CUPS involucrados o si la tarifa "
                    f"cargada es la correcta."
                ),
                "valor_a_defender": valor_objetado,
                "valor_a_aceptar": 0.0,
                "diferencia": diferencia_abs,
            }

    return {
        "accion": "REVISAR",
        "titulo": "❔ Sin comparación posible",
        "razon": (
            "La tarifa pactada es $0 o no se pudo calcular. "
            "Revisar el contrato o subir un catálogo actualizado."
        ),
        "valor_a_defender": valor_objetado,
        "valor_a_aceptar": 0.0,
        "diferencia": 0.0,
    }


def _cuadra_por_unidades(facturado: float, reconocido: float, objetado: float) -> bool:
    """Lo facturado menos lo reconocido, por un número entero de unidades, da lo objetado.

    Es la prueba de que lo facturado se leyó bien aunque sea muchas veces lo
    objetado: las tres cifras vienen de la misma glosa y cierran a un peso.
    """
    diferencia = facturado - reconocido
    if reconocido <= 0 or diferencia <= 0 or objetado <= 0:
        return False
    unidades = round(objetado / diferencia)
    return unidades >= 1 and abs(unidades * diferencia - objetado) <= 1.0


def evaluar_glosa_tarifa(
    db: Session,
    eps: str,
    cups: str,
    valor_facturado: float = 0.0,
    valor_objetado: float = 0.0,
    valor_soat_base: float = 0.0,
    valor_reconocido: float = 0.0,
    motivo_glosa: str = "",
) -> dict:
    """Evalúa una glosa TA contra la tarifa pactada.

    Cuando el tipo es SOAT_PORCENTAJE y no conocemos el SOAT base, lo pactado
    queda en cero —no se sabe— y la tarifa SOAT 2026 del CUPS viaja como dato
    en `soat_2026`. Ver «LA BASE SOAT YA NO SALE DE LO FACTURADO» abajo.

    09-12-2026 (P-211): si el anexo trae un precio por resolución (cada uno con la
    vigencia de la suya), la evaluación va con la más nueva y en `por_vigencia` van
    todas, evaluadas igual; el análisis escoge la que regía el día del servicio
    (`la_de_la_fecha_del_servicio`).
    """
    tarifa = _buscar(db, eps, cups)
    if tarifa is None:
        return {
            "encontrada": False,
            "tarifa": None,
            "valor_facturado": valor_facturado,
            "valor_objetado": valor_objetado,
            "valor_reconocido": valor_reconocido,
            "valor_pactado_calc": 0.0,
            "recomendacion": None,
        }
    cifras = dict(
        valor_facturado=valor_facturado,
        valor_objetado=valor_objetado,
        valor_soat_base=valor_soat_base,
        valor_reconocido=valor_reconocido,
        motivo_glosa=motivo_glosa,
    )
    filas = las_de_cada_vigencia(db, tarifa)
    if len(filas) == 1:
        return _evaluar_la_fila(db, tarifa, eps, cups, **cifras)
    evaluadas = [_evaluar_la_fila(db, f, eps, cups, **cifras) for f in filas]
    principal = dict(evaluadas[-1])
    principal["por_vigencia"] = [
        {
            "vigencia_desde": f.vigencia_desde.isoformat() if f.vigencia_desde else None,
            "vigencia_hasta": f.vigencia_hasta.isoformat() if f.vigencia_hasta else None,
            "info": info,
        }
        for f, info in zip(filas, evaluadas)
    ]
    return principal


def las_de_cada_vigencia(db: Session, tarifa: TarifaContratadaRecord) -> list:
    """La fila y las de las otras resoluciones del mismo código, de la más vieja a la más
    nueva; solo la fila si no las hay.

    09-12-2026 (P-211). Son las de la misma entidad, el mismo código y el mismo
    contrato, activas, cada una con su vigencia (el lector se la pone por el año de la
    hoja de su resolución). Una fila sin vigencia no es de esas: queda sola, como antes.
    """
    if tarifa.vigencia_desde is None:
        return [tarifa]
    try:
        otras = (
            db.query(TarifaContratadaRecord)
            .filter(TarifaContratadaRecord.activa == 1)
            .filter(TarifaContratadaRecord.eps == tarifa.eps)
            .filter(TarifaContratadaRecord.codigo_cups == tarifa.codigo_cups)
            .filter(TarifaContratadaRecord.contrato_numero == tarifa.contrato_numero)
            .filter(TarifaContratadaRecord.vigencia_desde.isnot(None))
            .order_by(TarifaContratadaRecord.creado_en.desc())
            .limit(30)
            .all()
        )
    except Exception as e:  # noqa: BLE001 — sin las otras, la fila que se encontró
        logging.getLogger("motor_glosas.tarifa_lookup").warning(
            f"[TARIFA] {tarifa.eps} / {tarifa.codigo_cups}: no pude leer las otras "
            f"resoluciones del código: {e}"
        )
        return [tarifa]
    por_inicio: dict = {}
    for f in [tarifa, *otras]:
        por_inicio.setdefault(f.vigencia_desde, f)
    if len(por_inicio) < 2:
        return [tarifa]
    return [por_inicio[k] for k in sorted(por_inicio)]


def _a_dia(valor):
    """Una fecha (date, datetime o texto ISO) como date, o None."""
    from datetime import date, datetime

    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return datetime.fromisoformat(str(valor)[:19]).date() if valor else None
    except ValueError:
        return None


def la_de_la_fecha_del_servicio(info_tarifa: dict | None, fecha_servicio) -> dict | None:
    """La evaluación de la resolución que regía el día del servicio (P-211).

    Si `info_tarifa` no trae `por_vigencia`, no hay fecha o ninguna resolución cubre
    ese día, queda la misma (la más nueva). La escogida conserva `por_vigencia`.
    """
    variantes = (info_tarifa or {}).get("por_vigencia") or []
    dia = _a_dia(fecha_servicio)
    if not variantes or dia is None:
        return info_tarifa
    for v in variantes:
        desde, hasta = _a_dia(v.get("vigencia_desde")), _a_dia(v.get("vigencia_hasta"))
        if (desde is None or desde <= dia) and (hasta is None or dia <= hasta):
            return {**v["info"], "por_vigencia": variantes}
    return info_tarifa


def _evaluar_la_fila(
    db: Session,
    tarifa: TarifaContratadaRecord,
    eps: str,
    cups: str,
    valor_facturado: float = 0.0,
    valor_objetado: float = 0.0,
    valor_soat_base: float = 0.0,
    valor_reconocido: float = 0.0,
    motivo_glosa: str = "",
) -> dict:
    """La evaluación de `evaluar_glosa_tarifa` con una fila ya escogida."""

    # Sanity check: si el facturado es absurdamente mayor al objetado
    # (>50×), es señal de que el parser leyó mal el PDF (concatenó
    # otros valores, agarró el TOTAL de la factura completa, etc.).
    # Resetear a 0 antes de seguir — preferimos "facturado desconocido"
    # a un valor erróneo que cause ACEPTAR_TOTAL injustificado.
    #
    # 26-11-2026 (TA0801 de la HUS0000577566, FAMISANAR): salvo cuando las tres
    # cifras cuadran entre sí. La glosa decía «VALOR UNITARIO FACTURADO POR IPS
    # $ 204,300», reconocía $ 204.200 y objetaba $ 100: lo facturado era 2.043
    # veces lo objetado y se botaba. El escrito sí lo tenía (la primera consulta
    # no conoce lo objetado), y en la misma pantalla el recuadro decía «Facturado:
    # no se pudo leer» y el panel «NO se puede afirmar que la glosa sea
    # injustificada sin esa cifra».
    if (
        valor_facturado > 0
        and valor_objetado > 0
        and valor_facturado > 50 * valor_objetado
        and not _cuadra_por_unidades(valor_facturado, valor_reconocido, valor_objetado)
    ):
        valor_facturado = 0
    # Ronda 47 fix: si la glosa solo trae valor_objetado (lo que la EPS
    # reconoció de menos) y no el facturado, asumimos facturado = objetado
    # porque lo típico es que la EPS objete el monto completo. Esto corrige
    # el mensaje engañoso "El hospital facturó $0".
    #
    # 17-09-2026 — EL SUPUESTO TIENE QUE VIAJAR CON EL NÚMERO. Ese facturado
    # NO se leyó de la factura: se supuso. Hasta hoy el supuesto se perdía ahí
    # y aguas abajo el número salía en pantalla igual de firme que uno leído,
    # sosteniendo un «facturó menos de lo pactado, la glosa es injustificada»
    # que descansa sobre algo que nadie comprobó (HUS0000548808, concepto 5).
    # No se quita el supuesto —lo típico es que la entidad objete el renglón
    # completo—: se marca, para que la pantalla pueda decirlo.
    #
    # 06-10-2026 — salvo cuando la glosa dice que objeta solo la diferencia
    # (`_lo_objetado_es_la_diferencia`): ahí el supuesto es falso de entrada,
    # y el facturado se queda en «no se pudo leer».
    facturado_asumido = False
    if (
        valor_facturado <= 0
        and valor_objetado > 0
        and not _lo_objetado_es_la_diferencia(motivo_glosa)
    ):
        valor_facturado = valor_objetado
        facturado_asumido = True

    tipo = tarifa.tipo_tarifa or "VALOR_FIJO"
    factor_pct = float(tarifa.factor_ajuste or 0.0)
    es_soat_pct = tipo == "SOAT_PORCENTAJE"

    # LA BASE SOAT YA NO SALE DE LO FACTURADO (05-10-2026, aprobado por Yesid).
    #
    # Antes, sin base, se suponía que el hospital había facturado bien y la
    # base salía de lo facturado: «lo pactado» daba lo mismo que lo facturado
    # por construcción, y el panel, el prompt y el texto fijo decían que todo
    # cuadraba. La base de verdad es la tarifa SOAT 2026 del CUPS (Circular
    # 047, cargada desde el 11-09). Aquí no se sabe el año del servicio, así
    # que esa tabla viaja como dato (`soat_2026`) y lo pactado queda en cero
    # —no se sabe— hasta que el análisis compruebe que el servicio es de 2026
    # (`glosa_service._con_la_base_soat`).
    soat_2026 = None
    if es_soat_pct and valor_soat_base <= 0:
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        soat_2026 = base_soat_2026_de_un_cups((tarifa.codigo_cups or cups or "").strip())

    # 28-10-2026 (P-123, cierre del Liquidador): si el auditor descartó la equivalencia
    # SOAT del CUPS (877831 → 21403), la razón viaja como dato (`soat_descartado`) para
    # el cuadro de la tarifa, la recomendación y el recuadro del dictamen. Se mira el CUPS
    # consultado y el de la fila: una fila sin CUPS se halla por el código interno.
    soat_descartado = None
    if es_soat_pct and valor_soat_base <= 0 and not soat_2026:
        from app.services.tarifas_oficiales import equivalencias_descartadas_de_un_cups

        for _c in (cups, tarifa.codigo_cups):
            _motivos = equivalencias_descartadas_de_un_cups((_c or "").strip())
            if _motivos:
                soat_descartado = _motivos[0]
                break

    valor_pactado_calc = calcular_valor_pactado(tarifa, valor_soat_base=valor_soat_base)

    recomendacion = _recomendacion(
        valor_facturado,
        valor_pactado_calc,
        valor_objetado,
        es_soat_pct=es_soat_pct,
        factor_pct=factor_pct,
        valor_reconocido=valor_reconocido,
        motivo_glosa=motivo_glosa,
        soat_2026=soat_2026,
        soat_descartado=soat_descartado,
        facturado_asumido=facturado_asumido,
    )

    # Ronda 45: detectar si el match fue por homologación (el cups del auditor
    # no coincide con codigo_cups de la tarifa encontrada → sí es homologación).
    homologado = False
    cups_entrada = (cups or "").strip().upper()
    cups_encontrado = (tarifa.codigo_cups or "").upper()
    cod_ips_encontrado = (getattr(tarifa, "codigo_ips", None) or "").upper()
    if cups_entrada and cups_entrada != cups_encontrado:
        homologado = True

    # "Contrato: —" en la caja verde (11-jun-2026): las filas importadas
    # desde Excel de precios no traen contrato_numero. Fallback en cadena:
    # catálogo estático de contratos vigentes (get_contrato) → metadatos
    # del ContratoRecord en BD. Así el gestor ve "440-DIGSA/DMBUG-2025"
    # en vez de un guion.
    contrato_num = tarifa.contrato_numero
    if not contrato_num:
        try:
            from app.services.glosa_ia_prompts import get_contrato

            contrato_num = (get_contrato(tarifa.eps or "") or {}).get("numero") or None
        except Exception:
            contrato_num = None
    if not contrato_num:
        try:
            from app.database import SessionLocal
            from app.models.db import ContratoRecord

            _db = SessionLocal()
            try:
                _c = (
                    _db.query(ContratoRecord)
                    .filter(ContratoRecord.eps == (tarifa.eps or "").upper())
                    .first()
                )
                contrato_num = getattr(_c, "numero_contrato", None) if _c else None
            finally:
                _db.close()
        except Exception:
            contrato_num = None

    # ── LA FILA SE CONTRADICE A SÍ MISMA ──────────────────────────────────
    #
    # POR QUÉ (24-08-2026). La auditoría encontró que el mismo contrato —el
    # 0525 de 2017 de POSITIVA— y el mismo CUPS 010101 se leyeron de dos
    # maneras distintas dentro del mismo lote: un expediente dijo "tarifa
    # pactada $915.051, modalidad SOAT" y otros dos dijeron "SOAT -15 %". El
    # 85 % de $915.051 es $777.793: una de las dos lecturas está mal.
    #
    # La causa es que el número y las palabras salen de columnas distintas del
    # Excel y nadie las cruza. Cuando la MODALIDAD de la propia fila anuncia un
    # descuento ("SOAT -15 %") pero la fila declara el descuento en CERO, no se
    # puede saber si el valor guardado ya lo trae aplicado o no. Ahí no se
    # corrige el número —recalcularlo sería inventar una tarifa— pero tampoco
    # se afirma la modalidad como si constara: se avisa.
    #
    # La condición es estrecha a propósito: solo mira la contradicción DENTRO
    # de la fila. Una regla más ancha (por ejemplo, mirar el factor de la ficha
    # de la EPS) marcaría casi toda glosa de tarifa, y un aviso que sale
    # siempre es un aviso que el auditor aprende a ignorar.
    _mod_txt = (getattr(tarifa, "modalidad", "") or "").upper()
    tarifa_verificada = not fila_se_contradice(_mod_txt, tipo, factor_pct)
    aviso_modalidad = (
        ""
        if tarifa_verificada
        else (
            f"El catálogo trae un valor fijo ({_pesos(valor_pactado_calc)}) pero la "
            f"modalidad dice «{_mod_txt.strip()}». No consta si ese valor ya tiene el "
            "descuento aplicado o si hay que aplicárselo. Verifíquelo contra el anexo "
            "del contrato antes de radicar."
        )
    )

    return {
        "encontrada": True,
        # Si es False, el número y la modalidad de esta fila no concuerdan: se
        # puede usar el número, pero no afirmar la modalidad como si constara.
        "tarifa_verificada": tarifa_verificada,
        "aviso_modalidad": aviso_modalidad,
        "tarifa": {
            "id": tarifa.id,
            "eps": tarifa.eps,
            "codigo_cups": tarifa.codigo_cups,
            "codigo_ips": getattr(tarifa, "codigo_ips", None),
            "descripcion": tarifa.descripcion,
            "contrato_numero": contrato_num,
            "valor_pactado": float(tarifa.valor_pactado or 0.0),
            "tipo_tarifa": tipo,
            "factor_ajuste": factor_pct,
            "modalidad": tarifa.modalidad,
            "fuente_archivo": tarifa.fuente_archivo,
            "vigencia_desde": tarifa.vigencia_desde.isoformat() if tarifa.vigencia_desde else None,
            "vigencia_hasta": tarifa.vigencia_hasta.isoformat() if tarifa.vigencia_hasta else None,
        },
        "valor_facturado": valor_facturado,
        # True cuando el facturado no se leyó: se supuso igual a lo objetado.
        "facturado_asumido": facturado_asumido,
        "valor_objetado": valor_objetado,
        "valor_reconocido": valor_reconocido,
        "valor_pactado_calc": valor_pactado_calc,
        # La tarifa SOAT 2026 del CUPS (Circular 047), o None. Solo en las filas
        # «SOAT ± X %» sin base: el análisis la vuelve lo pactado si comprueba
        # que el servicio es de 2026.
        "soat_2026": soat_2026,
        # La razón, si el auditor descartó la equivalencia SOAT del CUPS (P-123), o None.
        "soat_descartado": soat_descartado,
        "recomendacion": recomendacion,
        "homologacion_2641": {
            "aplicada": homologado,
            "codigo_entrada": cups_entrada,
            "codigo_ips_contrato": cod_ips_encontrado,
            "cups_oficial": cups_encontrado,
            "norma": "Res. 2641/2025 MinSalud — CUPS 2025",
        }
        if homologado
        else None,
    }


def la_entidad_de_la_glosa(eps: str, texto_glosa: str) -> str:
    """La entidad con la que se busca el contrato: la misma que usará el escrito.

    06-10-2026 (GL-4965). El desplegable decía DISPENSARIO MEDICO y la fila
    pegada era de la ASOCIACION MUTUAL SER. El motor corrige la entidad con la
    del texto (decisión del 30-06: el texto manda y se avisa), pero lo hace
    adentro de `GlosaService.analizar`, y la tarifa ya se había buscado antes,
    con la del desplegable: el escrito decía MUTUAL SER y el cuadro de tarifa,
    el contrato 440-DIGSA del Dispensario, concluyendo «se facturó $18.989 por
    encima de lo pactado» contra el contrato de otra entidad. Es la misma
    corrección (`resolver_eps_efectiva`), hecha antes.
    """
    try:
        from app.services.glosa_ia_prompts import resolver_eps_efectiva

        efectiva, corregida, _ = resolver_eps_efectiva(eps or "", texto_glosa or "")
        return efectiva if (corregida and efectiva) else eps
    except Exception:  # noqa: BLE001 — sin la corrección se sigue como antes
        return eps


def referencia_del_catalogo_oficial(
    cups: str, *, facturado: float = 0.0, reconocido: float = 0.0
) -> Optional[dict]:
    """La `info_tarifa` del catálogo oficial (tarifa propia del HUS o SOAT 2026).

    Es el respaldo cuando el anexo del contrato no sirve para el servicio: no
    tiene el CUPS (`pre_lookup_tarifa`) o es de un contrato que no regía ese
    día (`generador.tarifas.sin_la_fila_de_un_contrato_que_no_regia`). No es un
    valor pactado: el motor lo trata como referencia (MG-06). None si el
    catálogo tampoco tiene el CUPS.
    """
    from app.services.tarifas_oficiales import tarifa_a_banner_dict

    ofic = tarifa_a_banner_dict(cups)
    if not ofic:
        return None
    diff = abs(facturado - ofic["valor_pactado"])
    accion = "DEFENDER_TOTAL" if diff < max(1.0, ofic["valor_pactado"] * 0.005) else "REVISAR"
    return {
        "encontrada": True,
        "tarifa": ofic,
        "valor_facturado": facturado,
        "valor_objetado": 0.0,
        "valor_reconocido": reconocido,
        "valor_pactado_calc": ofic["valor_pactado"],
        "recomendacion": {
            "accion": accion,
            "titulo": "Valor oficial conocido",
            "razon": "",
        },
    }


def pre_lookup_tarifa(
    db: Session,
    cod_pref: str,
    eps: str,
    tabla_excel: str = "",
    contexto_pdf: str = "",
    req_id: str = "",
) -> Optional[dict]:
    """Pre-lookup compartido por los flujos de análisis (analizar / reanalizar
    / generar-lote). Devuelve `info_tarifa` listo para pasar a
    `GlosaService.analizar(info_tarifa=...)`.

    Si la glosa NO es TA*, no aplica → devuelve None.
    Si no se identifica el CUPS, devuelve None.
    Si no se encuentra tarifa pactada, intenta el catálogo oficial HUS/SOAT.
    Si tampoco hay catálogo oficial, devuelve None.

    Importante: sin este pre-lookup el motor genera el dictamen con argumento
    genérico SOAT pleno aunque haya contrato pactado en BD — por eso es
    crítico llamarlo desde TODOS los puntos donde se invoca service.analizar.
    """
    if not (cod_pref or "").upper().startswith("TA"):
        return None
    eps = la_entidad_de_la_glosa(eps, tabla_excel)
    try:
        from app.utils.parsers_glosa import _extraer_cups_servicio, _extraer_valores_glosa

        cups_pre, _ = _extraer_cups_servicio(tabla_excel or "", contexto_pdf)
        if not cups_pre:
            return None
        vals_pre = _extraer_valores_glosa(tabla_excel or "", cups=cups_pre)
        # Si la glosa no trae el facturado, intentar extraerlo del PDF
        # priorizando el valor de línea (no el total de la factura).
        _vp_fact = vals_pre.get("facturado", 0.0)
        if _vp_fact <= 0 and contexto_pdf:
            _vp_pdf = _extraer_valores_glosa(contexto_pdf, cups=cups_pre)
            if _vp_pdf.get("facturado", 0.0) > 0:
                _vp_fact = _vp_pdf["facturado"]
        info = evaluar_glosa_tarifa(
            db,
            eps=eps,
            cups=cups_pre,
            valor_facturado=_vp_fact,
            valor_objetado=0.0,
            valor_reconocido=vals_pre.get("reconocido", 0.0),
            motivo_glosa=tabla_excel or "",
        )
        if info.get("encontrada"):
            return info
        # Fallback al catálogo oficial HUS/SOAT
        return referencia_del_catalogo_oficial(
            cups_pre,
            facturado=vals_pre.get("facturado", 0.0),
            reconocido=vals_pre.get("reconocido", 0.0),
        )
    except Exception as e:
        import logging

        logging.getLogger(__name__).warning(f"[{req_id}] pre_lookup_tarifa falló: {e}")
        return None


def formato_texto_banner(info: dict) -> str:
    """Construye un texto plano resumen para inyectar al prompt de la IA.

    Devuelve "" si no hay tarifa encontrada. Se usa como contexto extra
    en el prompt del LLM para que genere un dictamen con datos duros.
    """
    if not info or not info.get("encontrada"):
        return ""
    t = info["tarifa"]
    r = info.get("recomendacion") or {}
    tipo = t.get("tipo_tarifa", "VALOR_FIJO")
    if tipo == "SOAT_PORCENTAJE":
        factor = t.get("factor_ajuste", 0.0)
        signo = "+" if factor > 0 else ""
        pactada_txt = f"SOAT {signo}{factor:.0f}% (factor pactado)"
    else:
        pactada_txt = f"{_pesos(t.get('valor_pactado', 0))} (valor fijo)"
    return (
        "\n[TARIFA PACTADA ENCONTRADA EN EL CONTRATO]\n"
        f"CUPS: {t.get('codigo_cups')}\n"
        f"Descripción: {t.get('descripcion') or '—'}\n"
        f"EPS: {t.get('eps')}\n"
        f"Contrato: {t.get('contrato_numero') or '—'}\n"
        f"Modalidad: {t.get('modalidad') or '—'}\n"
        f"Tarifa pactada: {pactada_txt}\n"
        f"Valor facturado por HUS: {_pesos(info['valor_facturado'])}\n"
        f"Valor objetado por EPS: {_pesos(info['valor_objetado'])}\n"
        f"Recomendación: {r.get('titulo', '—')} — {r.get('razon', '')}\n"
        "USA ESTOS DATOS EN TU DICTAMEN. Cita el número de contrato y "
        "el valor pactado exacto. Argumenta que la EPS no puede desconocer "
        "lo que ella misma pactó (Art. 1602 C.Civil; Art. 871 C.Comercio).\n"
    )


def tarifa_pactada_de(
    db: Session,
    eps: str,
    cups: str,
    valor_soat_base: float = 0.0,
) -> Optional[dict]:
    """El valor pactado de un CUPS para una EPS, sin nada de la glosa.

    Nace con la Pre-Auditoría Concurrente (V3, Pilar 2): allí no hay glosa
    todavía —se está mirando una factura ANTES de timbrarla—, así que las
    heurísticas de `evaluar_glosa_tarifa` (deducir el facturado del objetado,
    leer el motivo de la EPS) no aplican y confundirían.

    Cadena: tarifa contratada de la EPS → catálogo oficial HUS/SOAT.
    Devuelve None cuando NO hay con qué comparar. Ese None es una respuesta:
    significa «no opino», y quien llama debe callar en vez de estimar.
    """
    tarifa = _buscar(db, eps, cups)
    if tarifa is not None:
        # P-211: sin glosa no hay fecha del servicio: la resolución más nueva.
        tarifa = las_de_cada_vigencia(db, tarifa)[-1]
        pactado = calcular_valor_pactado(tarifa, valor_soat_base=valor_soat_base)
        if pactado > 0:
            return {
                "valor_pactado": float(pactado),
                "fuente": "TARIFA_CONTRATADA",
                "descripcion": tarifa.descripcion or "",
                "contrato_numero": tarifa.contrato_numero or "",
                "codigo_cups": tarifa.codigo_cups or cups,
                "tipo_tarifa": tarifa.tipo_tarifa or "VALOR_FIJO",
            }
        # SOAT_PORCENTAJE sin base SOAT: hay tarifa pero no se puede calcular.
        return None

    from app.services.tarifas_oficiales import tarifa_a_banner_dict

    oficial = tarifa_a_banner_dict(cups)
    if not oficial or float(oficial.get("valor_pactado") or 0.0) <= 0:
        return None
    return {
        "valor_pactado": float(oficial["valor_pactado"]),
        "fuente": "CATALOGO_OFICIAL",
        "descripcion": oficial.get("descripcion") or "",
        "contrato_numero": oficial.get("contrato_numero") or "",
        "codigo_cups": oficial.get("codigo_cups") or cups,
        "tipo_tarifa": oficial.get("tipo_tarifa") or "VALOR_FIJO",
    }
