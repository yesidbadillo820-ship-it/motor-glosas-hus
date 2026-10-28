"""Unidades tarifarias 2026 — UVB (SOAT) y FACTOR SMDLV (tarifas propias HUS).

Marco normativo completo:

1) MANUAL SOAT 2026 — expresado en UVB
   - Circular Externa 047 de 2025 del Ministerio de Salud y Protección Social
   - Resolución MinHacienda 3488 del 31-12-2025: UVB 2026 = $12.110 (la cita
     el Ministerio de Salud en su Circular Externa 048 de 2025, pág. 4)
   - Para los servicios de 2025: Circular Externa 025 de 2024 y Resolución
     MinHacienda 3914 del 17-12-2024, UVB 2025 = $11.552 (la cita el Ministerio
     de Salud en «Cuotas moderadoras y copagos 2025», págs. 2 y 3)
   - Decreto 780/2016 (marco general sector salud) — Anexo Técnico No. 1
   - Fórmula: valor_pesos = Tarifa_UVB × $12.110 → centena más próxima
   - Aplica a: accidentes de tránsito (SOAT), desastres, atentados, eventos
     catastróficos, y atención inicial de urgencias sin acuerdo tarifario

2) TARIFAS PROPIAS ESE HUS — expresadas en FACTOR SMDLV
   - Resolución 054 de enero 30 de 2026 (ESE HUS): unifica el listado maestro
     de tarifas propias del hospital. Cada CUPS trae un "FACTOR SMDLV" que,
     multiplicado por el SMDLV vigente, da el valor en pesos.
   - Resolución 124 de marzo 25 de 2026 (ESE HUS): crea nuevos códigos
     institucionales (lab clínico, quirúrgicos, electrofisiología, etc.) y
     modifica algunas tarifas de la Res. 054.
   - SMDLV 2026 ≈ $58.375 (derivado del SMLMV 2026, ajustable por Res. Junta
     Directiva HUS). Ejemplos oficiales de la Res. 124/2026:
       · 3,94 SMDLV = $230.000 (Potenciales evocados miogénicos)
       · 14,32 SMDLV = $836.200 (Cardioversión eléctrica a tórax cerrado)
       · 44,56 SMDLV = $2.601.000 (Estudio electrofisiológico cardíaco)
   - Las tarifas se ajustan anualmente con el incremento del SMLMV
     (Acuerdo Junta Directiva HUS No. 003 de 2018).

Fuera de los casos obligatorios del SOAT, el tarifario SOAT puede usarse
como REFERENTE para otros contratos (ej. FAMISANAR pacta "SOAT -5%"; otros
contratos pactan "TARIFAS PROPIAS" que aluden a la Res. 054/2026 HUS).
"""

from __future__ import annotations


# ─── UVB (Manual SOAT 2026) ─────────────────────────────────────────────────

UVB_2026: int = 12_110
# 27-10-2026. La de 2025 entra porque ya está cargada su tabla (la Circular 025
# de 2024, `app/data/soat_uvb_2025.json.gz`). Solo se pone la UVB de un año
# cuando hay con qué liquidarlo: la de 2024 ($10.951, Res. 3268 de 2023) no se
# pone, porque no se tiene la tabla de ese año y la de 2026 no le sirve.
UVB_2025: int = 11_552
UVB_POR_VIGENCIA: dict[int, int] = {2025: UVB_2025, 2026: UVB_2026}
# De dónde sale cada UVB. MinHacienda no deja bajar sus resoluciones sin un
# captcha; el número, la fecha y el valor se leyeron en documentos oficiales del
# Ministerio de Salud que las citan (verificado el 27-10-2026).
FUENTE_UVB_POR_VIGENCIA: dict[int, str] = {
    2025: (
        "Resolución 3914 del 17-12-2024 del Ministerio de Hacienda, citada por el "
        "Ministerio de Salud en «Cuotas moderadoras y copagos 2025», págs. 2 y 3"
    ),
    2026: (
        "Resolución 3488 del 31-12-2025 del Ministerio de Hacienda, citada por el "
        "Ministerio de Salud en la Circular Externa 048 de 2025, pág. 4"
    ),
}


# ─── SMDLV (tarifas propias HUS) ────────────────────────────────────────────
# Valor aproximado derivado de los ejemplos oficiales de la Res. 124/2026:
#  3.94 × X = 230.000 → X ≈ 58.376; 14.32 × X = 836.200 → X ≈ 58.394;
#  44.56 × X = 2.601.000 → X ≈ 58.371. Promedio ≈ 58.380.
SMDLV_2026: int = 58_375
SMDLV_POR_VIGENCIA: dict[int, int] = {2026: SMDLV_2026}


# ─── Referencias textuales normativas ───────────────────────────────────────

MARCO_SOAT_2026 = (
    "Manual Tarifario SOAT 2026 — Circular Externa 047 de 2025 del "
    "Ministerio de Salud y Protección Social, en concordancia con el "
    "Decreto 780 de 2016 (Anexo Técnico No. 1) y la Resolución del "
    "Ministerio de Hacienda que fija la UVB 2026 en $12.110. Fórmula: "
    "valor_pesos = Tarifa_UVB × $12.110, ajustado a la centena más próxima."
)

MARCO_TARIFAS_PROPIAS_HUS = (
    "Tarifas propias de la ESE Hospital Universitario de Santander — "
    "Resolución 054 de enero 30 de 2026 (listado unificado) y Resolución "
    "124 de marzo 25 de 2026 (nuevos códigos institucionales y "
    f"modificaciones). Expresadas en FACTOR SMDLV (SMDLV 2026 ≈ ${SMDLV_2026:,}); "
    "valor_pesos = FACTOR × SMDLV vigente."
)


def valor_uvb_vigente(anio: int = 2026) -> int:
    """Devuelve el valor de la UVB vigente para el año solicitado.
    Si no hay dato, cae al último conocido."""
    if anio in UVB_POR_VIGENCIA:
        return UVB_POR_VIGENCIA[anio]
    # Fallback al mayor año conocido
    return UVB_POR_VIGENCIA[max(UVB_POR_VIGENCIA.keys())]


def valor_smdlv_vigente(anio: int = 2026) -> int:
    """SMDLV vigente para el año dado; fallback al último conocido."""
    if anio in SMDLV_POR_VIGENCIA:
        return SMDLV_POR_VIGENCIA[anio]
    return SMDLV_POR_VIGENCIA[max(SMDLV_POR_VIGENCIA.keys())]


def anio_con_uvb_propia(anio: int) -> bool:
    """True si para ese año se conoce la UVB de verdad (y su tabla está cargada)."""
    return anio in UVB_POR_VIGENCIA


def anio_con_smdlv_propio(anio: int) -> bool:
    """True si para ese año se conoce el SMDLV de las tarifas propias del HUS."""
    return anio in SMDLV_POR_VIGENCIA


def anio_con_unidad_propia(anio: int) -> bool:
    """True si para ese año se conoce la UVB y el SMDLV de verdad.

    27-10-2026: con la UVB de 2025 cargada y sin el SMDLV de 2025, 2025 da
    False aquí. Quien necesite saber solo una de las dos usa
    `anio_con_uvb_propia` o `anio_con_smdlv_propio`.

    18-08-2026. `valor_uvb_vigente` y `valor_smdlv_vigente` caen al último
    año conocido cuando les piden otro, y lo hacen en silencio: pedir 2024
    devolvía la UVB de 2026 sin decir nada. Liquidar una factura vieja con
    la unidad de este año da una cifra equivocada presentada como oficial.
    Quien consulte por un año sin dato tiene que enterarse.
    """
    return anio_con_uvb_propia(anio) and anio_con_smdlv_propio(anio)


def _redondear_a_centena(v: float) -> int:
    """Redondea a la centena más próxima (reglas Anexo Técnico 1, Dec. 780/2016).

    Ejemplos:
      71_812.3 → 71_800
      71_850.0 → 71_900 (punto medio sube — redondeo aritmético half-up)
      6_866.37 → 6_900
    """
    # Ronda 30: half-up real (v >= 0 garantizado por los callers). round()
    # de Python usa redondeo bancario: 71_850 bajaba a 71_800 la mitad de
    # las veces, contradiciendo la regla documentada.
    return int((v + 50) // 100 * 100)


def calcular_valor_pesos(tarifa_uvb: float, anio: int = 2026) -> int:
    """SOAT: UVB × valor UVB vigente → centena más próxima.
    Ejemplos: 5.93 UVB × 12.110 = 71.812,3 → 71.800;
              0.567 UVB × 12.110 = 6.866,37 → 6.900."""
    if tarifa_uvb is None or tarifa_uvb <= 0:
        return 0
    return _redondear_a_centena(float(tarifa_uvb) * valor_uvb_vigente(anio))


def aplicar_porcentaje(valor_pesos, factor_pct) -> int:
    """El porcentaje del contrato sobre la tarifa SOAT en pesos, a la centena.

    21.900 con −15 % = 18.615 → 18.600. Aritmética exacta y el medio hacia
    arriba, como `_redondear_a_centena` (con float y `round()` los medios
    bajaban). Es la regla que decidió Yesid el 05-10-2026 con la base del PC
    de cartera a la vista: es la única que da exactos sus valores reales
    (FAMISANAR −5 %: cesárea 740001 $2.072.200, apendicectomía 471102
    $1.885.300).
    """
    from decimal import ROUND_HALF_UP, Decimal

    valor = Decimal(str(valor_pesos)) * (Decimal(100) + Decimal(str(factor_pct))) / Decimal(100)
    return int((valor / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 100)


def calcular_soat_con_factor(tarifa_uvb: float, factor_pct: float = 0.0, anio: int = 2026) -> int:
    """Contrato 'SOAT ± X%': la tarifa SOAT a la centena, el porcentaje, y a la centena.

    05-10-2026, decisión de Yesid con la base del PC de cartera a la vista:
    primero la tarifa SOAT en pesos —UVB × valor de la UVB, ajustado a la
    centena más próxima (numeral 87 del Anexo técnico 1 del Decreto
    780/2016)—; después el porcentaje del contrato, y otra vez a la centena.
    Antes se aplicaba el porcentaje sobre el producto exacto: la apendicectomía
    471102 con −5 % daba $1.885.200 y la base del PC dice $1.885.300. Ahora el
    liquidador y la cuenta SOAT del escrito son la misma cuenta.
    """
    if tarifa_uvb is None or tarifa_uvb <= 0:
        return 0
    return aplicar_porcentaje(calcular_valor_pesos(tarifa_uvb, anio), factor_pct)


def calcular_propia_hus(factor_smdlv: float, anio: int = 2026) -> int:
    """Tarifa propia HUS: FACTOR × SMDLV vigente → centena.
    Ejemplos (Res. 124/2026):
      3.94 × 58.375 = 229.997 → 230.000
      14.32 × 58.375 = 835.930 → 835.900 (cercano al $836.200 oficial)
    Nota: el SMDLV que usa HUS puede variar levemente por redondeos internos;
    la fórmula oficial está en la Res. 124/2026 y el Acuerdo Junta No. 003/2018."""
    if factor_smdlv is None or factor_smdlv <= 0:
        return 0
    return _redondear_a_centena(float(factor_smdlv) * valor_smdlv_vigente(anio))


def inferir_uvb_desde_pesos(valor_pesos: float, anio: int = 2026) -> float:
    """Inverso: valor en pesos → UVB implícita (para explicar discrepancias)."""
    if valor_pesos <= 0:
        return 0.0
    return round(valor_pesos / valor_uvb_vigente(anio), 3)


def marco_normativo_segun_modalidad(modalidad: str) -> str:
    """Devuelve la cita normativa correcta según la modalidad tarifaria.

    - 'SOAT UVB VIGENTE', 'SOAT -5%', 'SOAT' → Circular 047/2025 + UVB 2026
    - 'PROPIAS', 'TARIFA PROPIA', 'MANUAL HUS' → Res. 054/2026 + 124/2026 HUS (SMDLV)
    - Otros (MEDICAMENTOS, SUMINISTROS…) → valor fijo pactado en contrato
    """
    if not modalidad:
        return MARCO_SOAT_2026
    m = modalidad.upper()
    if "PROPIA" in m or "MANUAL HUS" in m or "INSTITUCIONAL" in m:
        return MARCO_TARIFAS_PROPIAS_HUS
    if "SOAT" in m or "UVB" in m:
        return MARCO_SOAT_2026
    return "Valor pactado en el contrato vigente entre las partes."
