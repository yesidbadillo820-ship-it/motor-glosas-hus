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
   - SMDLV 2026 = $58.364: el SMLMV 2026 ($1.750.905, Decreto 1469 de 2025)
     entre 30, al peso (P-100, 09-12-2026). Ejemplos oficiales de la Res. 124/2026
     (los valores de la resolución están redondeados: el escrito los cita, sin la
     multiplicación, P-104):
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

from datetime import date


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


# ─── Salario mínimo (SMLMV) y SMDLV ─────────────────────────────────────────
# 09-12-2026 — P-100 (G-73; Yesid: «R: de acuerdo con las 54»). Quedó: «Claude coteja el
# SMLV 2026 con el decreto que lo fijó y deja una sola cifra en todo el motor, con su
# fuente; las de $47.450 y $1.423.500 quedan como de 2025».
# Antes el motor tenía dos cifras «2026»: el SMDLV $58.375 de aquí (sacado de los
# ejemplos de la Res. 124/2026 del HUS, que están redondeados) y los $47.450 /
# $1.423.500 de la lista de `glosa_service`, que son de 2025. Cotejado el 09-12-2026 en
# el normograma oficial de la Supersalud:
#   · 2025: $1.423.500, Decreto 1572 de 2024;
#   · 2026: $1.750.905, Decreto 1469 de 2025 (el Consejo de Estado suspendió sus efectos
#     y el Decreto 0159 de 2026 lo fijó transitoriamente en el mismo valor).
# El decreto fija el mensual. El diario es el mensual entre 30: 1.750.905 / 30 =
# 58.363,50, que al peso es $58.364 (en 2025, 1.423.500 / 30 = 47.450 exacto).
SMLMV_POR_VIGENCIA: dict[int, int] = {2025: 1_423_500, 2026: 1_750_905}
FUENTE_SMLMV_POR_VIGENCIA: dict[int, str] = {
    2025: "Decreto 1572 de 2024",
    2026: (
        "Decreto 1469 de 2025 (el Decreto 0159 de 2026 lo fijó transitoriamente en el mismo "
        "valor mientras se decide su demanda)"
    ),
}


def _smdlv_del_mensual(smlmv: int) -> int:
    """El mensual entre 30, al peso, con el medio hacia arriba (58.363,50 → 58.364)."""
    from decimal import ROUND_HALF_UP, Decimal

    return int((Decimal(smlmv) / 30).quantize(Decimal(1), rounding=ROUND_HALF_UP))


SMDLV_2025: int = _smdlv_del_mensual(SMLMV_POR_VIGENCIA[2025])  # 47.450
SMDLV_2026: int = _smdlv_del_mensual(SMLMV_POR_VIGENCIA[2026])  # 58.364
# Las tarifas propias del HUS que tiene el motor son las de 2026 (Res. 054 y 124 de
# 2026): por eso aquí solo va 2026. El de 2025 queda arriba, como dato con su fuente.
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
    "modificaciones). Cada código trae su valor en pesos: el escrito dice que sale de "
    "la resolución, sin escribir la multiplicación del factor por el SMDLV (P-104: los "
    "valores de la resolución están redondeados y la cuenta no da exacta)."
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


def cifras_que_faltan(anio: int) -> list[str]:
    """Lo que el motor no tiene de ese año para liquidar: el salario mínimo y la UVB.

    15-12-2026 (P-326). El SMLMV lo fija un decreto a fin de año y la UVB una
    resolución del Ministerio de Hacienda: ninguno se puede cargar antes de que salga,
    y no se inventa. Mientras falten, lo que el motor liquide de ese año sale con las
    cifras del año anterior o sin cifra, según la pantalla (lo dice cada una:
    `ficha_liquidador.advertencia_del_anio`, `soat_pleno_reconocido.anio_para_la_vista_previa`).
    """
    faltan = []
    if anio not in SMLMV_POR_VIGENCIA:
        faltan.append("el salario mínimo (SMLMV)")
    if anio not in UVB_POR_VIGENCIA:
        faltan.append("la UVB")
    return faltan


def aviso_de_las_cifras_del_anio(hoy: date | None = None) -> str:
    """El aviso para la pantalla cuando al año en curso le faltan sus cifras; si no, vacío.

    Lo muestran la franja de arriba de la página (GET /health, `banner`) e Inicio en la
    página nueva (GET /health/detail, `cifras_del_anio`). Se quita solo el día que las dos
    cifras quedan cargadas, con su fuente, en `SMLMV_POR_VIGENCIA` y `UVB_POR_VIGENCIA`.
    """
    anio = (hoy or date.today()).year
    faltan = cifras_que_faltan(anio)
    if not faltan:
        return ""
    return (
        f"Falta cargar en el motor {' y '.join(faltan)} de {anio}. Mientras tanto, revise a "
        f"mano toda liquidación de servicios de {anio}."
    )


def cifras_del_anio(hoy: date | None = None) -> dict:
    """Si el año en curso tiene su salario mínimo y su UVB, para Inicio (GET /health/detail)."""
    hoy = hoy or date.today()
    return {
        "anio": hoy.year,
        "faltan": cifras_que_faltan(hoy.year),
        "aviso": aviso_de_las_cifras_del_anio(hoy),
    }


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
      3.94 × 58.364 = 229.954 → 230.000
      14.32 × 58.364 = 835.772 → 835.800 (el oficial es $836.200)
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
