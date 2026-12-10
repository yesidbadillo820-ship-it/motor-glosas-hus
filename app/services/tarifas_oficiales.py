"""Catálogo oficial de tarifas ESE HUS (Res. 054/2026 + Res. 124/2026) y
ejemplos representativos del Manual SOAT 2026 (Circular 047/2025 UVB).

Sirve como **base de conocimiento local** para que la IA sepa con certeza
los valores en pesos cuando la EPS objeta una tarifa. Se consulta como
fallback cuando la tarifa_contratada cargada por el coordinador no
contiene el CUPS.

Datos extraídos directamente del texto oficial de la Resolución 124 de
marzo 25 de 2026 de la ESE Hospital Universitario de Santander.

Estructura de los dicts:
    { "codigo_ips": (factor_smdlv, valor_pesos, descripcion, norma) }

Donde:
  - codigo_ips: el código con sufijo H/H1/… que el HUS factura
  - factor_smdlv: FACTOR establecido en la resolución
  - valor_pesos: valor en pesos 2026 ya calculado por el HUS
  - norma: "RES_124_2026" | "RES_054_2026" | "CIRCULAR_047_2025"
"""

from __future__ import annotations

import logging
import gzip
import json
import os
import re


# ─── TARIFAS PROPIAS HUS — Resolución 124 de marzo 25 de 2026 ───────────────
# Datos textuales extraídos directamente del documento oficial.

TARIFAS_PROPIAS_HUS: dict[str, tuple[float, int, str, str]] = {
    # ─── Laboratorio Clínico ────────────────────────────────────────────────
    "908859H2": (
        21.46,
        1_252_500,
        "Identificación simultánea de múltiples patógenos por pruebas moleculares (panel BCID2)",
        "RES_124_2026",
    ),
    "908859H3": (
        21.46,
        1_252_500,
        "Identificación simultánea de múltiples patógenos (panel respiratorio RP 2.1)",
        "RES_124_2026",
    ),
    "908859H4": (
        21.46,
        1_252_500,
        "Identificación simultánea de múltiples patógenos (panel gastrointestinal)",
        "RES_124_2026",
    ),
    "908859H5": (
        22.34,
        1_303_800,
        "Identificación simultánea de múltiples patógenos por pruebas moleculares",
        "RES_124_2026",
    ),
    "903101H": (1.38, 81_000, "Ácidos biliares totales en sangre", "RES_124_2026"),
    "906497H": (10.03, 585_900, "Anticuerpos anti-fosfolipasa A2", "RES_124_2026"),
    "906470H": (8.55, 499_500, "Aquaporina 4 IgG en suero por EIA", "RES_124_2026"),
    "906470H1": (8.82, 514_800, "Aquaporina 4 IgG en LCR", "RES_124_2026"),
    "906470H2": (8.55, 499_500, "Aquaporina 4 IgG en suero por técnica IFI", "RES_124_2026"),
    "908862H": (6.37, 371_800, "Citomegalovirus DNA detector (PCR)", "RES_124_2026"),
    "904720H": (3.54, 207_100, "Elastasa pancreática en materia fecal", "RES_124_2026"),
    "906811H": (
        4.57,
        267_300,
        "Electroforesis de proteínas en LCR (bandas oligoclonales)",
        "RES_124_2026",
    ),
    "902109H": (1.05, 61_300, "Glucosa 6 fosfato deshidrogenasa cuantitativa", "RES_124_2026"),
    "903021H": (0.70, 41_300, "Haptoglobina automatizada", "RES_124_2026"),
    "908872H": (6.69, 390_900, "Herpes simple I y II DNA detector por PCR", "RES_124_2026"),
    "904706H": (1.22, 71_700, "Péptido C en suero", "RES_124_2026"),
    "904706H1": (1.22, 71_700, "Péptido C en orina", "RES_124_2026"),
    "906303H": (2.41, 141_100, "Detección de antígeno LAM (lipoarabinomanano)", "RES_124_2026"),
    "903065H": (4.36, 255_000, "Pro péptido atrial natriurético [Pro-BNP]", "RES_124_2026"),
    "898807H": (
        35.29,
        2_060_000,
        "Estudio anatomopatológico de marcación inmunohistoquímica básica",
        "RES_124_2026",
    ),
    # Hematología
    "898803H": (
        46.55,
        2_717_000,
        "Citometría de flujo en biopsia (leucemias agudas)",
        "RES_124_2026",
    ),
    "898803H1": (
        40.23,
        2_348_000,
        "Citometría de flujo (leucemias linfocíticas agudas)",
        "RES_124_2026",
    ),
    "898803H2": (
        38.91,
        2_271_000,
        "Citometría de flujo (síndrome linfoproliferativo)",
        "RES_124_2026",
    ),
    "898803H3": (
        49.84,
        2_909_000,
        "Citometría de flujo (síndrome mieloproliferativo)",
        "RES_124_2026",
    ),
    "898803H4": (
        26.35,
        1_538_000,
        "Citometría de flujo (discrasias de células plasmáticas)",
        "RES_124_2026",
    ),
    "898803H5": (
        29.04,
        1_695_000,
        "Citometría de flujo (infiltración LCR por células neoplásicas)",
        "RES_124_2026",
    ),
    "898803H6": (
        34.72,
        2_026_700,
        "Citometría de flujo (enfermedad mínima residual)",
        "RES_124_2026",
    ),
    "898803H7": (
        7.77,
        454_000,
        "Citometría de flujo (hemoglobinuria paroxística nocturna)",
        "RES_124_2026",
    ),
    # ─── Consulta externa especializada ─────────────────────────────────────
    "890202H1": (1.86, 109_000, "Consulta primera vez por electrofisiología", "RES_124_2026"),
    "890302H1": (
        1.86,
        109_000,
        "Consulta control y seguimiento por electrofisiología",
        "RES_124_2026",
    ),
    "890253H": (
        4.36,
        254_500,
        "Consulta primera vez por hepatología — cirujano hepatobiliar",
        "RES_124_2026",
    ),
    "890405H": (0.65, 38_000, "Interconsulta por enfermería", "RES_124_2026"),
    "890405H1": (
        0.65,
        38_000,
        "Interconsulta enfermería — clínica de heridas y cuidado de la piel",
        "RES_124_2026",
    ),
    "890405H2": (
        0.65,
        38_000,
        "Interconsulta enfermería — programa terapia de infusión",
        "RES_124_2026",
    ),
    "890405H3": (
        0.65,
        38_000,
        "Interconsulta enfermería — programa recursos energía y terapia de la piel",
        "RES_124_2026",
    ),
    "890402H1": (1.86, 109_000, "Interconsulta hospitalaria por electrofisiología", "RES_124_2026"),
    "890410H": (1.03, 60_500, "Interconsulta por audiología", "RES_124_2026"),
    "890453": (3.38, 197_300, "Consulta por hepatología — cirujano hepatobiliar", "RES_124_2026"),
    # ─── Electrofisiología / Cardiología ────────────────────────────────────
    "954624H": (
        3.94,
        230_000,
        "Potenciales auditivos evocados miogénicos oculares",
        "RES_124_2026",
    ),
    "954625H": (
        3.94,
        230_000,
        "Potenciales auditivos evocados miogénicos cervicales",
        "RES_124_2026",
    ),
    "996101H": (14.32, 836_200, "Cardioversión eléctrica a tórax cerrado electiva", "RES_124_2026"),
    "378501H": (4.11, 240_000, "Revisión (reprogramación) de marcapasos", "RES_124_2026"),
    "378502H": (
        5.14,
        300_000,
        "Revisión (reprogramación) de resincronizador cardíaco",
        "RES_124_2026",
    ),
    "378503H": (
        4.96,
        290_000,
        "Revisión (reprogramación) de cardioversor (desfibrilador)",
        "RES_124_2026",
    ),
    "378504H": (4.96, 290_000, "Revisión cardioversor con resincronizador", "RES_124_2026"),
    "378401H": (
        95.87,
        5_595_794,
        "Inserción [implantación] de resincronizador cardíaco",
        "RES_124_2026",
    ),
    "378607H": (
        68.73,
        4_011_800,
        "Inserción de cardioversor (desfibrilador) vía subcutánea",
        "RES_124_2026",
    ),
    "378301H": (35.56, 2_075_800, "Inserción de marcapasos bicameral", "RES_124_2026"),
    "378201H": (32.55, 1_899_800, "Inserción de marcapasos unicameral", "RES_124_2026"),
    "378102H": (19.82, 1_157_300, "Inserción marcapaso temporal vía percutánea", "RES_124_2026"),
    "372301H": (
        44.56,
        2_601_000,
        "Estudio electrofisiológico + cateterismo derecho e izquierdo",
        "RES_124_2026",
    ),
    "373406H": (
        85.79,
        5_007_300,
        "Ablación de lesión o tejido cardíaco focal percutánea",
        "RES_124_2026",
    ),
    "373409H": (
        85.79,
        5_007_300,
        "Ablación de lesión o tejido cardíaco multifocal percutánea",
        "RES_124_2026",
    ),
    "373412H": (174.84, 10_204_800, "Aislamiento de venas pulmonares (FARAPULSE)", "RES_124_2026"),
    "372802H": (151.76, 8_857_300, "Mapeo electroanatómico tridimensional", "RES_124_2026"),
    "373414H": (184.74, 10_782_300, "Modulación de sustrato arrítmico epicárdica", "RES_124_2026"),
    "373413H": (165.55, 9_662_500, "Modulación de sustrato arrítmico endocárdica", "RES_124_2026"),
    "376401H": (
        28.07,
        1_638_500,
        "Retiro o eliminación de marcapasos/cardiodesfibriladores",
        "RES_124_2026",
    ),
    "895001H": (8.56, 500_000, "Monitoreo electrocardiográfico continuo (Holter)", "RES_124_2026"),
    "378001H": (21.99, 1_283_800, "Inserción [implantación] de monitor de eventos", "RES_124_2026"),
    # ─── Procedimientos guiados por ecografía ───────────────────────────────
    "881411H": (6.42, 375_000, "Ecografía dinámica de piso pélvico", "RES_124_2026"),
    "881412H": (6.42, 375_000, "Ecografía de mapeo pélvico", "RES_124_2026"),
    "881701H": (2.39, 140_000, "Ecografía como guía para procedimientos", "RES_124_2026"),
    "881702H": (
        2.91,
        170_000,
        "Ecografía como guía para procedimientos con marcación",
        "RES_124_2026",
    ),
    "881214H": (
        20.56,
        1_200_000,
        "Ecocardiograma transtorácico con análisis deformidad miocárdica",
        "RES_124_2026",
    ),
    # ─── Cardiología ambulatoria ────────────────────────────────────────────
    "881205AMB": (13.36, 780_000, "Ecocardiograma transesofágico", "RES_124_2026"),
    "881210AMB": (
        20.56,
        1_200_000,
        "Ecocardiograma de stress (esfuerzo o farmacológica)",
        "RES_124_2026",
    ),
    "881202AMB": (9.93, 580_000, "Ecocardiograma transtorácico", "RES_124_2026"),
    "894102AMB": (5.48, 320_000, "Prueba de esfuerzo cardiovascular", "RES_124_2026"),
    "895004AMB": (
        7.71,
        450_000,
        "Monitoreo ambulatorio de presión arterial sistémica (MAPA)",
        "RES_124_2026",
    ),
    "881214AMB": (
        13.36,
        780_000,
        "Ecocardiograma transtorácico con deformidad miocárdica",
        "RES_124_2026",
    ),
    # ─── Gineco-oncológicos ─────────────────────────────────────────────────
    "671201": (11.13, 650_000, "Biopsia en sacabocado de cuello uterino", "RES_124_2026"),
    "671202": (14.56, 850_000, "Biopsia de cuello uterino circunferencial", "RES_124_2026"),
    "673101": (14.56, 850_000, "Escisión de pólipo en cuello uterino [cérvix]", "RES_124_2026"),
    "681105": (12.85, 750_000, "Biopsia de endometrio", "RES_124_2026"),
    "690103": (14.56, 850_000, "Legrado uterino ginecológico", "RES_124_2026"),
    "711110": (14.56, 850_000, "Biopsia de labio mayor vulva", "RES_124_2026"),
    "673102": (
        11.13,
        650_000,
        "Resección de lesión cuello uterino (modificada Res. 124)",
        "RES_124_2026",
    ),
    # ─── Cirugías mayores (ejemplo representativo, Res. 124) ────────────────
    "054204H": (600.19, 35_029_200, "Reconstrucción de plejo braquial", "RES_124_2026"),
    "849501H": (
        216.15,
        12_615_200,
        "Cirugía reconstructiva múltiple en fémur, tibia y peroné",
        "RES_124_2026",
    ),
    "849701H": (
        216.15,
        12_615_200,
        "Cirugía reconstructiva múltiple en húmero, cúbito o radio",
        "RES_124_2026",
    ),
    "841501": (148.13, 8_645_900, "Amputación o desarticulación de pierna", "RES_124_2026"),
    # ─── Modificación Res. 124: Capítulo VI (procedimientos quirúrgicos) ───
    "017202H": (
        216.15,
        12_615_200,
        "Resección tumor supratentorial hemisférico por craneotomía osteoplástica",
        "RES_124_2026",
    ),
    "395080H": (
        86.05,
        5_022_200,
        "Angioplastia o aterectomía de vasos miembros inferiores con balón",
        "RES_124_2026",
    ),
}


# ─── EJEMPLOS TARIFA SOAT 2026 — Circular 047/2025 (UVB × $12.110) ──────────
# Valores oficiales del texto de la Circular. Se usan como referencia
# cuando la glosa es SOAT y no conocemos el factor_uvb completo del CUPS.

TARIFAS_SOAT_2026: dict[str, tuple[float, int, str, str]] = {
    # (factor_uvb, valor_pesos_2026, descripcion, norma)
    "19001": (5.93, 71_800, "Acetaminofén", "CIRCULAR_047_2025"),
    "19007": (
        63.74,
        # 63,74 UVB × $12.110 = $771.891,40 → centena más próxima = $771.900.
        # Estaba escrito $771.800: se redondeó hacia abajo en vez de a la
        # centena más próxima, como manda el numeral 87 del Anexo técnico 1
        # del Decreto 780/2016. Cien pesos, pero era una cifra que el sistema
        # le entregaba a la IA como «valor oficial».
        771_900,
        "Ácidos grasos de cadena muy larga cuantificación",
        "CIRCULAR_047_2025",
    ),
    "19505": (0.567, 6_900, "Hematocrito", "CIRCULAR_047_2025"),
    # 27-10-2026: la descripción estaba recortada («…estudio completo HLA») y tapaba que
    # la tarifa incluye la prueba cruzada. Es la de la Circular 047, pág. 12.
    "19575": (
        305.70,
        3_702_000,
        "Histocompatibilidad, estudio completo (HLA, A BC DR, etc,) y prueba cruzada",
        "CIRCULAR_047_2025",
    ),
}


def tarifas_propias_hus_completas() -> dict[str, dict]:
    """Catálogo institucional completo del HUS (TARIFAS_HUS.xlsx): ~1.900
    procedimientos, paquetes, exámenes ambulatorios y órtesis con su valor
    propio en pesos 2026, indexados por CUPS.

    Se lee una sola vez. Si el archivo no está, devuelve {} y el sistema sigue
    con las 84 tarifas transcritas a mano — nunca inventa una tarifa.
    """
    global _CACHE_PROPIAS
    if _CACHE_PROPIAS is not None:
        return _CACHE_PROPIAS
    catalogo: dict[str, dict] = {}
    try:
        with gzip.open(_RUTA_PROPIAS, "rt", encoding="utf-8") as f:
            catalogo = json.load(f).get("tarifas", {}) or {}
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        catalogo = {}
    _CACHE_PROPIAS = catalogo
    return catalogo


def _cups_base(codigo: str) -> str:
    """De un código IPS a su CUPS: '512101H' → '512101'. Los alfanuméricos
    (órtesis 'AGMO102T') se dejan igual."""
    k = str(codigo or "").strip().upper()
    if k[:6].isdigit() and len(k) > 6:
        return k[:6]
    return k


def buscar_tarifa_propia_hus(cups_o_codigo_ips: str) -> dict | None:
    """Busca en el catálogo de tarifas propias HUS (Res. 054/2026 + 124/2026).

    Acepta códigos IPS (con sufijo H/H1/…) y CUPS raw. Si el CUPS viene
    sin sufijo pero existe la variante "H" básica, la devuelve.

    09-10-2026 (decisión de Yesid): con un CUPS sin sufijo, el catálogo
    institucional va ANTES que las variantes de subespecialidad (H1, H2…) de la
    tabla escrita a mano. Para el 890202 («consulta de primera vez por otras
    especialidades») el motor entregaba la de electrofisiología, 890202H1,
    $109.000, y el catálogo dice 890202H, $254.500. Pasaba igual en el 890302,
    el 890402 y el 908859. El código exacto («890202H1») se sigue respetando."""
    if not cups_o_codigo_ips:
        return None
    k = cups_o_codigo_ips.strip().upper()

    def _de_la_tabla(codigo: str) -> dict:
        f, v, d, n = TARIFAS_PROPIAS_HUS[codigo]
        return {
            "codigo_ips": codigo,
            "factor_smdlv": f,
            "valor_pesos_2026": v,
            "descripcion": d,
            "norma": n,
        }

    if k in TARIFAS_PROPIAS_HUS:
        return _de_la_tabla(k)
    # La variante "H" básica es la misma fila del catálogo (comprobado el
    # 09-10: los 54 códigos que están en las dos fuentes tienen el mismo valor).
    if k + "H" in TARIFAS_PROPIAS_HUS:
        return _de_la_tabla(k + "H")
    # Catálogo institucional completo (TARIFAS_HUS.xlsx). Se busca por CUPS.
    catalogo = tarifas_propias_hus_completas()
    fila = catalogo.get(k) or catalogo.get(_cups_base(k))
    if fila:
        fila = {**fila, "descripcion": descripcion_del_catalogo_propio(k, fila)}
    if not fila:
        # Sin fila en el catálogo, la variante de subespecialidad escrita a mano.
        for var in (k + "H1", k + "H2", k + "H3"):
            if var in TARIFAS_PROPIAS_HUS:
                return _de_la_tabla(var)
    if fila:
        # 20-08-2026: el catálogo pasó a tener tarifas de varias resoluciones.
        # La ficha dice de cuál sale cada una para que el dictamen cite la que
        # corresponde y no una derogada — la EPS verifica la norma citada.
        return {
            "codigo_ips": fila.get("codigo_ips") or k,
            "factor_smdlv": None,
            "valor_pesos_2026": int(fila["valor"]),
            "descripcion": fila.get("descripcion", ""),
            "norma": f"Tarifa propia HUS 2026 ({fila.get('tipo', 'PROPIA')})",
            "resolucion": resolucion_del_catalogo_propio(fila),
        }
    return None


def descripcion_del_catalogo_propio(cups: str, fila: dict) -> str:
    """La descripción de una fila del catálogo institucional, con la oficial del
    CUPS cuando la fila trae la de otro (`_DESCRIPCION_DE_OTRO_CUPS`)."""
    descripcion = str((fila or {}).get("descripcion") or "")
    if _cups_base(cups) in _DESCRIPCION_DE_OTRO_CUPS:
        try:
            from app.services.cups_soat_service import descripcion_cups

            oficial = descripcion_cups(_cups_base(cups))
        except Exception:  # noqa: BLE001 — sin la tabla, la del catálogo
            oficial = ""
        if oficial:
            return oficial
    return descripcion


def resolucion_del_catalogo_propio(fila: dict) -> str:
    """De qué resolución sale una fila del catálogo institucional."""
    return _RESOLUCIONES.get(
        str((fila or {}).get("norma") or ""),
        "Resolución 054 de 2026 + Resolución 124 de 2026 ESE HUS",
    )


def nombre_de_la_resolucion(clave: str) -> str:
    """«RES_124_2026» → «Resolución 124 de 2026 ESE HUS». Lo que no tiene esa
    forma sale igual."""
    m = re.fullmatch(r"RES_(\d+)_(\d{4})", str(clave or "").strip().upper())
    if not m:
        return str(clave or "")
    return f"Resolución {m.group(1)} de {m.group(2)} ESE HUS"


# 09-10-2026: filas del catálogo que traen la descripción de OTRO CUPS. La del
# 890302 (consulta de CONTROL o de seguimiento) es copia de la del 890202
# («CONSULTA DE PRIMERA VEZ POR OTRAS ESPECIALIDADES MEDICAS»), y el texto fijo
# que se radica decía que el hospital tarifa una consulta de control como de
# primera vez. Mientras Cartera la corrige en TARIFAS_HUS.xlsx (ver el modo
# --revisar del generador), el CUPS se nombra con su descripción oficial (la
# tabla CUPS-SOAT del repositorio). El valor no se toca.
_DESCRIPCION_DE_OTRO_CUPS = frozenset({"890302"})


def valores_de_subespecialidad(cups: str) -> list[int]:
    """Los valores de las variantes de subespecialidad (H1, H2…) de la tabla
    escrita a mano para un CUPS. El RIPS trae el CUPS sin sufijo: con estos
    valores la pre-auditoría no bloquea lo que pudo facturarse a una de ellas."""
    base = _cups_base(cups)
    return sorted(
        {
            v
            for codigo, (_f, v, _d, _n) in TARIFAS_PROPIAS_HUS.items()
            if _cups_base(codigo) == base and codigo not in (base, base + "H")
        }
    )


# Cómo se cita cada resolución en el dictamen. La clave es lo que el generador
# graba en el catálogo; sin clave, la cita histórica (054 + 124 de 2026).
_RESOLUCIONES: dict[str, str] = {
    "RES_283_2026": "Resolución 283 de 2026 ESE HUS",
}


def tarifa_por_niveles(cups: str) -> list[int] | None:
    """Los valores de un CUPS que la resolución publica por NIVELES.

    20-08-2026. La Res. 283/2026 trae cuatro códigos repetidos con valores
    distintos —399802 HEMOFILTRACIÓN VENOVENOSA a $5.450.000, $7.260.000 y
    $9.075.000— sin decir cuál aplica a cada caso. Quedaron FUERA del catálogo
    a propósito: elegir uno sería inventarle al dictamen una cifra que puede no
    ser la del paciente.

    Devolverlos acá permite que el motor AVISE («esta tarifa tiene tres
    niveles, verifíquela») en vez de callar o de afirmar la que no es.
    """
    if not cups:
        return None
    meta = _meta_propias()
    niveles = (meta.get("res_283_2026") or {}).get("por_niveles_excluidos") or {}
    k = str(cups).strip().upper()
    return niveles.get(k) or niveles.get(_cups_base(k))


def _meta_propias() -> dict:
    """El bloque `_meta` del catálogo comprimido (leído una sola vez)."""
    global _CACHE_META_PROPIAS
    if _CACHE_META_PROPIAS is not None:
        return _CACHE_META_PROPIAS
    meta: dict = {}
    try:
        with gzip.open(_RUTA_PROPIAS, "rt", encoding="utf-8") as f:
            meta = json.load(f).get("_meta", {}) or {}
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        meta = {}
    _CACHE_META_PROPIAS = meta
    return meta


# ─── Manual SOAT 2026 completo — Circular Externa 047 de 2025 ───────────────
#
# Los cuatro códigos de TARIFAS_SOAT_2026 se transcribieron a mano del PDF
# oficial. La tabla completa —1.507 códigos— se lee del catálogo comprimido
# que genera tools/generar_soat_uvb_2026_json.py leyendo ese mismo PDF. Los
# dos coinciden exactamente en los cuatro: esa es la prueba de que la lectura
# automática del escaneo no inventó cifras.
#
# Sin esta tabla el sistema respondía «sin tarifa local — consulte el Manual
# SOAT 2026 oficial» para 1.503 de los 1.507 códigos, justo cuando la EPS
# objeta la tarifa. Importa especialmente en los contratos pactados contra
# el SOAT (FAMISANAR: «SOAT UVB vigente −5%»; Policía Nacional: «UVB −8%»).

_RUTA_SOAT_2026 = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "data", "soat_uvb_2026.json.gz"
)
_CACHE_SOAT_2026: dict[str, tuple[float, int, str, str]] | None = None
_CACHE_INTEGRALES: set[str] | None = None
_CACHE_SECCIONES_2026: dict[str, str] | None = None
_CACHE_META_SOAT_2026: dict | None = None

# 27-10-2026. La tabla de 2025 (Circular Externa 025 de 2024), para liquidar los
# servicios prestados en 2025 con la tarifa de su año (la Circular 047 manda la
# UVB «del año de prestación del servicio»). La genera
# tools/generar_soat_uvb_2025_json.py; trae la UVB, el valor que imprime la
# Circular y la página. La descripción solo en los 8 renglones que la Circular 047
# trae mal; las demás salen de la tabla de 2026. El valor de 2025 es el impreso
# (decisión de Yesid del 27-10-2026), y el 19646 va sin UVB (ilegible).
_RUTA_SOAT_2025 = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "data", "soat_uvb_2025.json.gz"
)
_CACHE_SOAT_2025: dict[str, dict] | None = None
_CACHE_META_SOAT_2025: dict | None = None
_CACHE_SOAT_2025_TUPLAS: dict[str, tuple[float, int, str, str]] | None = None

_RUTA_PROPIAS = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "data", "tarifas_propias_hus.json.gz"
)
_CACHE_PROPIAS: dict[str, dict] | None = None
_CACHE_META_PROPIAS: dict | None = None


def tarifas_soat_2026_completas() -> dict[str, tuple[float, int, str, str]]:
    """Catálogo completo de la Circular 047/2025, con la misma forma que
    TARIFAS_SOAT_2026: {codigo: (factor_uvb, valor_pesos, descripcion, norma)}.

    Se lee una sola vez y se deja en memoria. Si el archivo no está, devuelve
    los cuatro códigos transcritos a mano y el sistema sigue funcionando.
    """
    global _CACHE_SOAT_2026, _CACHE_INTEGRALES, _CACHE_SECCIONES_2026, _CACHE_META_SOAT_2026
    if _CACHE_SOAT_2026 is not None:
        return _CACHE_SOAT_2026

    from app.services.uvb import calcular_valor_pesos

    catalogo: dict[str, tuple[float, int, str, str]] = {}
    integrales: set[str] = set()
    secciones: dict[str, str] = {}
    meta: dict = {}
    try:
        with gzip.open(_RUTA_SOAT_2026, "rt", encoding="utf-8") as f:
            datos = json.load(f)
        meta = dict(datos.get("_meta") or {})
        for codigo, fila in (datos.get("tarifas") or {}).items():
            cod = str(codigo).strip().upper()
            uvb = float(fila["uvb"])
            catalogo[cod] = (
                uvb,
                calcular_valor_pesos(uvb, 2026),
                str(fila.get("descripcion") or "").strip(),
                "CIRCULAR_047_2025",
            )
            if fila.get("integral"):
                integrales.add(cod)
            if fila.get("seccion"):
                secciones[cod] = str(fila["seccion"]).strip()
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        # Catálogo ausente o dañado: se sigue con lo transcrito a mano. Nunca
        # se inventa una tarifa para rellenar.
        catalogo = {}
        meta = {}

    # Lo transcrito a mano manda sobre lo leído del escaneo en la UVB y en los pesos.
    # 27-10-2026: la descripción, no. El 19575 escrito a mano la recortaba; manda la
    # del catálogo completo, que ya trae las correcciones cotejadas con la imagen.
    for cod, (uvb_mano, pesos_mano, desc_mano, norma_mano) in TARIFAS_SOAT_2026.items():
        leida = catalogo.get(cod, (0, 0, "", ""))[2]
        catalogo[cod] = (uvb_mano, pesos_mano, leida or desc_mano, norma_mano)
    _CACHE_SOAT_2026 = catalogo
    _CACHE_INTEGRALES = integrales
    _CACHE_SECCIONES_2026 = secciones
    _CACHE_META_SOAT_2026 = meta
    return catalogo


def seccion_soat_2026(codigo: str) -> str:
    """El título bajo el que la Circular 047 imprime el código, o «».

    27-10-2026: «Sala especial» es de la UCI (38525) o de la unidad de quemados
    (38635) según el título de la tabla; la descripción sola no lo dice.
    """
    if _CACHE_SECCIONES_2026 is None:
        tarifas_soat_2026_completas()
    return (_CACHE_SECCIONES_2026 or {}).get(str(codigo).strip().upper(), "")


def meta_soat_2026() -> dict:
    """El `_meta` del catálogo 2026 (correcciones, renglones sin cargar…), o {}."""
    if _CACHE_META_SOAT_2026 is None:
        tarifas_soat_2026_completas()
    return dict(_CACHE_META_SOAT_2026 or {})


def _cargar_soat_2025() -> None:
    global _CACHE_SOAT_2025, _CACHE_META_SOAT_2025
    try:
        with gzip.open(_RUTA_SOAT_2025, "rt", encoding="utf-8") as f:
            datos = json.load(f)
        # Un código vale si trae su UVB, o si la UVB es ilegible y trae el valor impreso
        # (el 19646, 27-10-2026: el valor que se usa en 2025 es el impreso).
        tabla = {
            str(c).strip().upper(): dict(fila)
            for c, fila in (datos.get("tarifas") or {}).items()
            if isinstance(fila, dict)
            and (
                float(fila.get("uvb") or 0) > 0
                or (fila.get("uvb") is None and int(fila.get("valor_circular") or 0) > 0)
            )
        }
        meta = dict(datos.get("_meta") or {})
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        # Sin el archivo no hay 2025: la pantalla lo dice «no verificado»;
        # nunca se calcula 2025 con la tabla de 2026.
        tabla, meta = {}, {}
    _CACHE_SOAT_2025 = tabla
    _CACHE_META_SOAT_2025 = meta


def tarifas_soat_2025() -> dict[str, dict]:
    """Tabla SOAT 2025 de la Circular 025 de 2024:
    {código: {uvb, valor_circular, pagina, comprobacion}}. {} si no está.

    `uvb` es None en el 19646 (la Circular lo imprime ilegible); `descripcion` solo
    viene en los renglones que la Circular 047 trae mal."""
    if _CACHE_SOAT_2025 is None:
        _cargar_soat_2025()
    return _CACHE_SOAT_2025 or {}


def meta_soat_2025() -> dict:
    """El `_meta` de la tabla 2025 (fuente, página, cotejo), o {}."""
    if _CACHE_META_SOAT_2025 is None:
        _cargar_soat_2025()
    return dict(_CACHE_META_SOAT_2025 or {})


def tabla_soat_2025_verificada() -> bool:
    """True si la tabla 2025 está cargada y cada código quedó comprobado."""
    tabla = tarifas_soat_2025()
    return bool(tabla) and all(f.get("comprobacion") != "sin_comprobar" for f in tabla.values())


def olvidar_catalogos_soat() -> None:
    """Vacía la memoria de las tablas SOAT 2025 y 2026 (para las pruebas)."""
    global _CACHE_SOAT_2026, _CACHE_INTEGRALES, _CACHE_SECCIONES_2026, _CACHE_META_SOAT_2026
    global _CACHE_SOAT_2025, _CACHE_META_SOAT_2025, _CACHE_SOAT_2025_TUPLAS
    _CACHE_SOAT_2026 = _CACHE_INTEGRALES = _CACHE_SECCIONES_2026 = _CACHE_META_SOAT_2026 = None
    _CACHE_SOAT_2025 = _CACHE_META_SOAT_2025 = _CACHE_SOAT_2025_TUPLAS = None


# 27-10-2026. La circular cuya tabla liquida los servicios de cada año. Es la única
# relación «año → circular» del liquidador: la usan la etiqueta y la norma de cada
# fila, la nota de la cirugía, el respaldo sin tarifa local, /info-unidades y la
# ficha. Antes estaba escrita en cinco sitios, y la cirugía de 2025 salía rotulada
# «Manual SOAT 2026» con cifras de la Circular 025. Un año sin tabla propia (2024,
# 2027…) se liquida con la de 2026, y lo dice el aviso del año.
_CIRCULAR_SOAT: dict[int, dict] = {
    2025: {"clave": "CIRCULAR_025_2024", "numero": "025", "de": 2024, "fecha": "31-12-2024"},
    2026: {"clave": "CIRCULAR_047_2025", "numero": "047", "de": 2025, "fecha": "30-12-2025"},
}


def circular_soat_del_anio(anio: int) -> dict:
    """La circular con que se liquida un servicio de ese año, con sus textos.

    {«anio_tabla»: 2025, «clave»: «CIRCULAR_025_2024», «corta»: «Circular 025 de
    2024», «con_fecha»: «Circular Externa 025 del 31-12-2024 (Ministerio de
    Salud)», «manual»: «Manual Tarifario SOAT 2025», «norma»: «Manual Tarifario
    SOAT 2025 (Circular 025 de 2024)», «catalogo»: «SOAT_2025»}.
    """
    tabla = 2025 if anio == 2025 else 2026
    c = _CIRCULAR_SOAT[tabla]
    corta = f"Circular {c['numero']} de {c['de']}"
    return {
        "anio_tabla": tabla,
        "clave": c["clave"],
        "corta": corta,
        "con_fecha": f"Circular Externa {c['numero']} del {c['fecha']} (Ministerio de Salud)",
        "fuente": f"Circular Externa {c['numero']} de {c['de']} del Ministerio de Salud",
        "manual": f"Manual Tarifario SOAT {tabla}",
        "norma": f"Manual Tarifario SOAT {tabla} ({corta})",
        "catalogo": f"SOAT_{tabla}",
    }


def norma_soat_del_anio(anio: int) -> str:
    """La clave de la circular con que se liquida ese año."""
    return circular_soat_del_anio(anio)["clave"]


def tabla_soat_cargada(anio: int) -> bool:
    """¿Hay con qué liquidar ese año de verdad? Su UVB, y su tabla cargada y comprobada.

    27-10-2026. Es el mismo control para la ficha, la búsqueda, el grupo quirúrgico
    y lo pactado: antes la búsqueda solo miraba la UVB, y con la tabla 2025 ausente
    o con códigos sin comprobar no se comportaba como decía la ficha.
    """
    from app.services.uvb import anio_con_uvb_propia

    if not anio_con_uvb_propia(anio):
        return False
    if anio == 2025:
        return tabla_soat_2025_verificada()
    return bool(tarifas_soat_2026_completas())


def nota_sin_tabla_soat(anio: int) -> str:
    """Lo que se dice cuando ese año no tiene su tabla SOAT cargada y comprobada."""
    return (
        f"La tabla SOAT de {anio} no está cargada y verificada en este equipo, o falta su "
        "UVB: ese año va sin cifra."
    )


def tarifas_soat_por_anio(anio: int) -> dict[str, tuple[float | None, int, str, str]]:
    """El catálogo SOAT del año de prestación, con la forma de
    `tarifas_soat_2026_completas`: {código: (uvb, valor_pesos, descripción, norma)}.

    - 2025: la Circular 025 de 2024. `valor_pesos` es el que imprime la Circular:
      lo decidió Yesid el 27-10-2026 («El que imprime la Circular»); la cuenta con
      la UVB 2025 la da `uvb.calcular_valor_pesos`. La UVB es None en el 19646
      (ilegible en la Circular). La descripción es la de la Circular 047, salvo en
      los renglones que la tabla 2025 trae con el texto de la 025. Sin la tabla
      2025 cargada y comprobada (`tabla_soat_cargada`), o sin la UVB 2025,
      devuelve {}: nunca la de 2026.
    - Cualquier otro año: el de 2026, como siempre (y el liquidador avisa cuando
      el año no tiene UVB propia).
    """
    global _CACHE_SOAT_2025_TUPLAS
    if anio != 2025:
        return tarifas_soat_2026_completas()
    from app.services.uvb import calcular_valor_pesos

    if not tabla_soat_cargada(2025):
        return {}
    if _CACHE_SOAT_2025_TUPLAS is None:
        nombres = tarifas_soat_2026_completas()
        clave = norma_soat_del_anio(2025)
        tuplas: dict[str, tuple[float | None, int, str, str]] = {}
        for cod, fila in tarifas_soat_2025().items():
            uvb = float(fila["uvb"]) if fila.get("uvb") is not None else None
            impreso = fila.get("valor_circular")
            pesos = int(impreso) if impreso else calcular_valor_pesos(uvb or 0.0, 2025)
            descripcion = fila.get("descripcion") or (nombres.get(cod) or (0, 0, "", ""))[2]
            tuplas[cod] = (uvb, pesos, descripcion, clave)
        _CACHE_SOAT_2025_TUPLAS = tuplas
    return _CACHE_SOAT_2025_TUPLAS


def es_atencion_integral(codigo: str) -> bool:
    """True si el código SOAT es un PAQUETE quirúrgico todo-incluido (sala,
    honorarios, anestesia, materiales y estancia en un solo valor), bajo el
    título 'Atención integral... de intervenciones quirúrgicas' de la Circular
    047/2025. Es otra modalidad, distinta del pago por grupo quirúrgico."""
    if _CACHE_INTEGRALES is None:
        tarifas_soat_2026_completas()
    return str(codigo).strip().upper() in (_CACHE_INTEGRALES or set())


def buscar_tarifa_soat_2026(cups: str) -> dict | None:
    """Busca en el catálogo de tarifas SOAT 2026 (Circular 047/2025)."""
    if not cups:
        return None
    k = cups.strip().upper()
    fila = tarifas_soat_2026_completas().get(k)
    if fila:
        f, v, d, n = fila
        return {
            "codigo_cups": k,
            "factor_uvb": f,
            "valor_pesos_2026": v,
            "descripcion": d,
            "norma": n,
        }
    return None


# ─── La tarifa SOAT 2026 de un CUPS, solo cuando se puede afirmar ───────────
#
# 05-10-2026, aprobado por Yesid («la tabla SOAT ya se la he enviado mil
# veces»). Esta tabla y la equivalencia CUPS→SOAT están cargadas desde el
# 11-09, pero la cuenta de los contratos «SOAT menos X %» no las usaba: sacaba
# la base de lo mismo que se facturó, y así lo pactado cuadraba siempre.
#
# Solo cuando no hay nada que escoger ni que armar:
#   · el CUPS tiene UN solo código SOAT en la equivalencia (el 890302 tiene
#     cuatro: escoger uno sería adivinar);
#   · ese código se tarifa directo en UVB («PUNTOS»). Una cirugía va «POR
#     GRUPO», con cinco componentes (`liquidador_cirugias`), y no entra;
#   · el código tiene tarifa en la Circular 047 y no es un paquete integral
#     ni un componente de cirugía (honorarios, derechos de sala, materiales).
# Con esas reglas son 1.954 CUPS (medido el 05-10-2026 sobre los 10.024).
_COMPONENTE_DE_CIRUGIA = re.compile(
    r"\bGRUPO\s+\d|\bPROFESIONALES\b|\bHONORARIOS\b|DERECHOS\s+DE\s+SALA|"
    r"\bMATERIAL(?:ES)?\b",
    re.IGNORECASE,
)


def pactado_soat(valor_pleno, factor_pct) -> int:
    """La tarifa SOAT plena con el porcentaje del contrato, a la centena.

    21.900 con −15 % → 18.600. La misma cuenta del liquidador
    (`uvb.aplicar_porcentaje`, regla de Yesid del 05-10-2026).
    """
    from app.services.uvb import aplicar_porcentaje

    return aplicar_porcentaje(valor_pleno, factor_pct)


# 28-10-2026, decisión de Yesid (registro del auditor, P-123: «Quitárselo al 877831
# (Recomendado)»). La equivalencia CUPS → SOAT del hospital empareja con el SOAT 21403
# («Uretrografía retrógrada», el renglón «24,2» de la Circular 047) dos CUPS: el 877871
# (uretrografía, de la uretra) y el 877831 («Ureterografía retrógrada a través de
# catéter o ureterostomía», del uréter), que es otro examen. Solo el 877871 queda con
# base 21403; el 877831 va sin tarifa SOAT de base hasta que se sepa su código.
# La equivalencia no se toca (la usan otras pantallas): aquí se descarta ese par, para
# el liquidador y para la base del dictamen (`codigo_soat_unico_de_un_cups`). Cada par
# lleva el texto que ve Cartera: en el liquidador y, desde el 28-10-2026 (segunda
# revisión en contra), también en el recuadro del dictamen, en vez de «el CUPS no tiene
# un solo código SOAT… Hágala a mano», que invitaba a liquidarlo con el código descartado.
EQUIVALENCIAS_SOAT_DESCARTADAS: dict[tuple[str, str], str] = {
    ("877831", "21403"): (
        "Sin tarifa SOAT de base. La tabla de equivalencias del hospital empareja este CUPS "
        "(ureterografía, del uréter) con el SOAT 21403, que es la uretrografía retrógrada "
        "(de la uretra): otro examen. Por decisión del auditor del 28-10-2026 se descartó esa "
        "equivalencia: no se liquida con el 21403 hasta que se sepa el código SOAT de este CUPS."
    ),
}


def equivalencia_soat_descartada(cups: str | None, codigo_soat: str | None) -> str | None:
    """El motivo si el par CUPS → SOAT está descartado por decisión del auditor, o None."""
    clave = (str(cups or "").strip().upper(), str(codigo_soat or "").strip().upper())
    return EQUIVALENCIAS_SOAT_DESCARTADAS.get(clave)


def equivalencias_descartadas_de_un_cups(cups: str | None) -> list[str]:
    """Los motivos de los pares de este CUPS que descartó el auditor (vacío si ninguno)."""
    cups = str(cups or "").strip().upper()
    return [m for (c, _soat), m in EQUIVALENCIAS_SOAT_DESCARTADAS.items() if c == cups]


# ─── P-121: la radiografía comparativa va sumada a su región ────────────────
# 09-12-2026 (G-73). Yesid: «R: de acuerdo con las 54»; lo propuesto era «Sumado al de
# la región, con la cuenta a la vista: es lo que dice el texto del manual». El SOAT 21106
# de la Circular dice «Comparativas de las regiones anteriores; al valor de la región
# agregar»: la radiografía comparativa de cadera vale lo de la cadera (21105) más el
# 21106. La tabla de equivalencias del hospital empareja seis CUPS de radiografías
# comparativas solo con el 21106, y el motor tomaba sus $45.200 como la tarifa plena del
# examen: el liquidador los mostraba sueltos, y el aviso del SOAT sin contrato
# (`soat_sin_contrato`) habría dicho que una comparativa de cadera facturada en $130.100
# pasaba el SOAT en $84.900.
# La región sale del nombre del CUPS, y solo cuando lo dice sin duda:
SOAT_COMPARATIVAS = "21106"
REGION_DE_LA_COMPARATIVA: dict[str, str] = {
    # RADIOGRAFÍA DE CADERA COMPARATIVA → «Pelvis, cadera, articulaciones sacro ilíacas…»
    "873412": "21105",
    # RADIOGRAFÍA DE RODILLAS COMPARATIVAS → «Brazo, pierna, rodilla, fémur, hombro…»
    "873422": "21102",
    # RADIOGRAFÍA COMPARATIVA DE PIES CON APOYO → «… estudio de pie plano (pies con apoyo)»
    "873303": "21103",
}
# Los otros tres («extremidades superiores», «extremidades inferiores» y «articulaciones
# acromioclaviculares») caben en la 21101 (mano, codo, antebrazo, pie, tobillo,
# clavícula…) o en la 21102 (brazo, pierna, rodilla, fémur, hombro). El nombre no dice
# cuál, y el motor no la escoge: queda sin base y lo dice.
REGIONES_POSIBLES_DE_LA_COMPARATIVA = ("21101", "21102")


def region_de_la_comparativa(cups: str | None) -> str | None:
    """El código SOAT de la región de una radiografía comparativa, o None (P-121)."""
    return REGION_DE_LA_COMPARATIVA.get(str(cups or "").strip().upper())


def comparativa_sin_region(cups: str | None, anio: int = 2026) -> str | None:
    """El texto para Cartera cuando el CUPS es una radiografía comparativa (su único
    código SOAT es el 21106) y su nombre no dice la región; None si no es el caso."""
    cups = str(cups or "").strip().upper()
    if (
        not cups
        or region_de_la_comparativa(cups)
        or codigo_soat_unico_de_un_cups(cups) != SOAT_COMPARATIVAS
    ):
        return None
    tabla = tarifas_soat_por_anio(anio)

    def _con_valor(codigo: str) -> str:
        fila = tabla.get(codigo)
        return f"{codigo} ({_pesos(fila[1])} en {anio})" if fila else codigo

    posibles = " o la ".join(_con_valor(c) for c in REGIONES_POSIBLES_DE_LA_COMPARATIVA)
    return (
        "Sin tarifa SOAT de base. La tabla de equivalencias del hospital empareja este CUPS "
        f"con el SOAT {SOAT_COMPARATIVAS} («Comparativas de las regiones anteriores; al "
        "valor de la región agregar»), que se suma al valor de la región radiografiada, y "
        f"el nombre del CUPS no dice cuál es: puede ser la {posibles}. Sume a mano la región "
        f"y el {_con_valor(SOAT_COMPARATIVAS)}."
    )


def codigo_soat_unico_de_un_cups(cups: str | None) -> str | None:
    """El único código SOAT de un CUPS que se tarifa directo en UVB, o None.

    Las reglas de arriba: un solo código en la equivalencia, de clase «PUNTOS»,
    con tarifa en la Circular 047, que no sea un paquete integral ni un componente
    de cirugía. No depende del año: la tarifa de ese código la da la tabla del año.
    Un par descartado por el auditor (`EQUIVALENCIAS_SOAT_DESCARTADAS`) no cuenta.
    """
    if not cups:
        return None
    try:
        from app.services.cups_soat_service import homologar_cups_a_soat

        filas = homologar_cups_a_soat(cups)
    except Exception:  # noqa: BLE001 — sin la equivalencia no se afirma nada
        return None
    reales = [
        f
        for f in filas
        if str(f.get("soat") or "").strip()
        and not equivalencia_soat_descartada(cups, f.get("soat"))
    ]
    codigos = {str(f["soat"]).strip().upper() for f in reales}
    clases = {str(f.get("clase") or "").strip().upper() for f in reales}
    if len(codigos) != 1 or clases != {"PUNTOS"}:
        return None
    codigo = codigos.pop()
    fila = tarifas_soat_2026_completas().get(codigo)
    if not fila or es_atencion_integral(codigo):
        return None
    uvb, pesos, descripcion, _norma = fila
    if not uvb or uvb <= 0 or not pesos or pesos <= 0:
        return None
    if _COMPONENTE_DE_CIRUGIA.search(descripcion or ""):
        return None
    return codigo


def base_soat_de_un_cups(cups: str | None, anio: int = 2026) -> dict | None:
    """La tarifa SOAT plena de un CUPS con la tabla y la UVB del año de prestación.

    27-10-2026, revisión en contra: la pactada «SOAT −5 %» de un servicio de 2025
    se calculaba con la tabla y la UVB de 2026. Con 2025 la base es la de la
    Circular 025 de 2024: el valor que imprime la Circular (decisión de Yesid del
    27-10-2026), con la cuenta con la UVB en `valor_formula`; sin esa tabla cargada
    y comprobada, None: nunca la de 2026.
    """
    codigo = codigo_soat_unico_de_un_cups(cups)
    if codigo is None:
        return None
    if codigo == SOAT_COMPARATIVAS:
        # P-121: la comparativa va sumada a su región, o sin base si no se sabe cuál.
        return _base_de_la_comparativa(cups, anio)
    return _base_de_un_codigo(codigo, anio)


def _base_de_un_codigo(codigo: str, anio: int) -> dict | None:
    """La tarifa SOAT plena de un código, con la tabla y la UVB del año."""
    fila = tarifas_soat_por_anio(anio).get(codigo)
    if not fila:
        return None
    uvb, pesos, descripcion, _norma = fila
    if not pesos or pesos <= 0 or (uvb is not None and uvb <= 0):
        return None
    if uvb is None and anio != 2025:
        return None
    from app.services.uvb import calcular_valor_pesos

    circular = circular_soat_del_anio(anio)
    base = {
        "codigo_soat": codigo,
        "descripcion": str(descripcion or "").strip(),
        "uvb": float(uvb) if uvb is not None else None,
        # 2025: el valor que imprime la Circular 025 (decisión de Yesid del 27-10-2026).
        "valor_pleno": int(pesos),
        "anio": circular["anio_tabla"],
        "fuente": circular["fuente"],
    }
    if anio == 2025:
        # Lo de 2025 va aparte: el dictamen (2026) recibe el mismo diccionario de antes.
        impreso = tarifas_soat_2025().get(codigo) or {}
        base["valor_circular"] = impreso.get("valor_circular")
        base["pagina"] = impreso.get("pagina")
        # La cuenta con la UVB 2025, a la centena; None si la UVB es ilegible (19646).
        base["valor_formula"] = calcular_valor_pesos(float(uvb), 2025) if uvb is not None else None
    return base


def _base_de_la_comparativa(cups: str | None, anio: int) -> dict | None:
    """P-121: la base de una radiografía comparativa es la de su región más la del 21106,
    cada una como la da la tabla del año (en 2025, lo que imprime la Circular), con la
    cuenta en `cuenta`. None si el nombre del CUPS no dice la región."""
    region = region_de_la_comparativa(cups)
    if region is None:
        return None
    r = _base_de_un_codigo(region, anio)
    c = _base_de_un_codigo(SOAT_COMPARATIVAS, anio)
    if not r or not c:
        return None
    pleno = int(r["valor_pleno"]) + int(c["valor_pleno"])
    uvb = round(r["uvb"] + c["uvb"], 3) if r["uvb"] is not None and c["uvb"] is not None else None
    base = {
        "codigo_soat": f"{region} + {SOAT_COMPARATIVAS}",
        "descripcion": f"{r['descripcion']}, más «{c['descripcion']}»",
        "uvb": uvb,
        "valor_pleno": pleno,
        "anio": r["anio"],
        "fuente": r["fuente"],
        "codigo_region": region,
        "uvb_region": r["uvb"],
        "valor_region": int(r["valor_pleno"]),
        "uvb_comparativa": c["uvb"],
        "valor_comparativa": int(c["valor_pleno"]),
        "cuenta": (
            f"SOAT {region}: {_pesos(r['valor_pleno'])} + SOAT {SOAT_COMPARATIVAS}: "
            f"{_pesos(c['valor_pleno'])} = {_pesos(pleno)} (el {SOAT_COMPARATIVAS} dice «al "
            "valor de la región agregar»)"
        ),
    }
    if anio == 2025:
        impresos = (r.get("valor_circular"), c.get("valor_circular"))
        base["valor_circular"] = sum(impresos) if None not in impresos else None
        cuentas = (r.get("valor_formula"), c.get("valor_formula"))
        base["valor_formula"] = sum(cuentas) if None not in cuentas else None
        base["pagina"] = None
    return base


def base_soat_2026_de_un_cups(cups: str | None) -> dict | None:
    """La tarifa SOAT plena 2026 de un CUPS, o None si no se puede afirmar.

    La usa el dictamen (`tarifa_lookup_service`). Desde el 27-10-2026 los CUPS
    906223 (SOAT 19547, $164.900) y 962301 (SOAT 37104, $80.200) ya tienen base:
    el 19547 estaba guardado como 119547 y el 37104 faltaba. Con el 21403 cargado, el
    877871 también ($192.500); el 877831 no (decisión de Yesid del 28-10-2026, P-123).
    """
    return base_soat_de_un_cups(cups, 2026)


def _pesos(valor: float) -> str:
    """$14.819.100 — punto de miles, como se escribe en Colombia.

    El bloque de abajo va al prompt de la IA: si le llega '$14,819,100'
    la IA lo copia así al dictamen y el auditor recibe una cifra escrita
    a la gringa en un documento que va radicado a la EPS."""
    return "$" + f"{int(round(valor)):,}".replace(",", ".")


def contexto_tarifa_oficial(cups: str, para_el_auditor: bool = False) -> str:
    """Construye un bloque de texto para inyectar al prompt IA con los
    valores oficiales conocidos del CUPS. Devuelve cadena vacía si no hay match.

    28-10-2026 (prueba a mano de Yesid, caso 4) — `para_el_auditor`. El recuadro
    ámbar «COMPLETE LA CUENTA DE TARIFA» copiaba este mismo bloque, escrito para
    la IA y de tú («úsalo como referencia»), y lo cortaba a los 400 caracteres:
    terminaba en «…ESE HUS,». Con `para_el_auditor=True` salen las mismas cifras,
    en el mismo formato, pero lo que se le pide a quien lo lee va de usted, para
    Cartera, y sin comillas. Lo que recibe la IA no cambia: el motor lee de ahí
    sus totales (`totales_soat_del_bloque`) y se aprovecha la memoria del
    proveedor.
    """
    bloques: list[str] = []

    hus = buscar_tarifa_propia_hus(cups)
    if hus:
        _res = hus.get("resolucion") or "Res. 054/2026 + Res. 124/2026 ESE HUS"
        # 08-10-2026 (batería 55f35501, N17 y N25): las tarifas del catálogo
        # completo no traen factor y la IA leía «Factor: None SMDLV»; y el valor
        # iba como «$662,400», que la IA copia así al escrito (ver `_pesos`).
        _factor = hus.get("factor_smdlv")
        _valor = _pesos(hus["valor_pesos_2026"])
        bloques.append(
            f"[TARIFA PROPIA HUS - {_res} · código IPS {hus['codigo_ips']}]\n"
            f"Descripción: {hus['descripcion']}\n"
            + (
                f"Factor: {_factor} SMDLV → Valor oficial 2026: {_valor}\n"
                if _factor is not None
                else f"Valor oficial 2026: {_valor}\n"
            )
            # 09-10-2026 (batería 71cab92a; decisión de Yesid: «Institucional, como
            # referencia»): es la tarifa del HUS, no la pactada con la entidad.
            + (
                "Es el valor publicado en la resolución institucional del HUS. No está "
                f"pactado con la entidad: úselo como referencia, citando la {_res}, y no "
                "lo llame tarifa pactada."
                if para_el_auditor
                else "Este es el valor publicado en la resolución institucional del HUS. "
                "No está pactado con la entidad: úsalo como referencia citando la "
                f"{_res}, sin llamarlo «tarifa pactada»."
            )
        )

    # Tarifa publicada por niveles: se avisa, no se elige.
    niveles = tarifa_por_niveles(cups)
    if niveles:
        _lista = ", ".join(_pesos(v) for v in niveles)
        bloques.append(
            f"[TARIFA PROPIA HUS POR NIVELES - CUPS {cups}]\n"
            f"La Resolución 283 de 2026 publica este código con {len(niveles)} "
            f"valores distintos: {_lista}.\n"
            + (
                "La resolución no dice cuál aplica: no escriba ninguno como la tarifa "
                "del caso sin verificar el nivel efectivamente prestado."
                if para_el_auditor
                else "NO afirmes ninguno de esos valores como la tarifa del caso: la "
                "resolución no dice cuál aplica. Indica que la tarifa institucional "
                "de este procedimiento está publicada por niveles y debe verificarse "
                "contra el nivel efectivamente prestado."
            )
        )

    soat = buscar_tarifa_soat_2026(cups)
    if soat:
        bloques.append(
            f"[TARIFA SOAT 2026 - Circular 047/2025 · CUPS {soat['codigo_cups']}]\n"
            f"Descripción: {soat['descripcion']}\n"
            f"Factor: {soat['factor_uvb']} UVB × $12.110 = {_pesos(soat['valor_pesos_2026'])}\n"
            + (
                "Es el valor SOAT pleno vigente 2026. Si el contrato pactó SOAT menos "
                f"un porcentaje, aplíquelo sobre {_pesos(soat['valor_pesos_2026'])} y "
                "lleve el resultado a la centena más próxima."
                if para_el_auditor
                else "Este es el valor SOAT pleno vigente 2026. Si el contrato pactó "
                f"'SOAT -X%', aplicar: {_pesos(soat['valor_pesos_2026'])} × (1 - X/100), "
                # 20-10-2026 (frente «soat-pct»): la regla de Yesid del 05-10
                # (`uvb.aplicar_porcentaje`), la misma con que el motor revisa la cifra.
                "y llevar el resultado a la centena más próxima."
            )
        )

    # ── Cirugías: el SOAT no las tarifa por CUPS, sino por GRUPO ────────
    #
    # 15-09-2026 (mesa de pruebas, tanda 2). Los cinco dictámenes de tarifa se
    # ratificaron y el defecto era el mismo en los cinco: ni una sola cuenta.
    # Se midió por qué: para un CUPS quirúrgico este contexto salía VACÍO —cero
    # caracteres— porque el tarifario SOAT está indexado por código SOAT y una
    # cirugía no tiene uno solo, tiene CINCO componentes de su grupo. La IA se
    # sentaba a escribir sin un número y escribía «corresponde exactamente».
    #
    # El hospital ya tenía la calculadora: `liquidador_cirugias`. Su único
    # usuario en todo el programa era la pantalla manual de liquidación. Acá se
    # enchufa al análisis, que es donde hace falta.
    #
    # Se liquida a SOAT PLENO a propósito: es lo que rige sin acuerdo de
    # voluntades, y el ajuste contractual —si lo hay— se aplica sobre esta base,
    # que es lo que dice el propio bloque.
    if not soat:
        try:
            from app.services.liquidador_cirugias import es_cirugia_por_grupo, liquidar_cirugia

            if es_cirugia_por_grupo(cups):
                liq = liquidar_cirugia(cups) or {}
                if liq.get("total_pesos"):
                    renglones = "\n".join(
                        f"  · {ln['concepto']} (cód. SOAT {ln['codigo_soat']}): "
                        f"{ln['uvb']} UVB = {_pesos(ln['valor_pesos'])}"
                        for ln in liq.get("lineas") or []
                        if ln.get("disponible")
                    )
                    faltan = liq.get("componentes_faltantes") or []
                    aviso_faltan = (
                        f"\nOJO: no se pudo liquidar {len(faltan)} componente(s) "
                        f"({', '.join(map(str, faltan))}): el total de abajo es PARCIAL "
                        "y no puede presentarse como la liquidación completa."
                        if faltan
                        else ""
                    )
                    bloques.append(
                        f"[LIQUIDACIÓN SOAT DE LA CIRUGÍA - CUPS {cups} · grupo quirúrgico "
                        f"{liq.get('grupo')}]\n"
                        f"Descripción: {liq.get('descripcion_cups')}\n"
                        f"{renglones}\n"
                        f"  TOTAL: {liq.get('total_uvb')} UVB × "
                        f"{_pesos(liq.get('uvb_vigente'))} = "
                        f"{_pesos(liq.get('total_pesos'))} a SOAT PLENO."
                        f"{aviso_faltan}\n"
                        + (
                            "En una glosa de tarifa gana quien hace la cuenta: escriba el "
                            "grupo quirúrgico, las UVB y el total, y compárelos con lo "
                            "facturado. Si lo facturado es igual o menor que este total, "
                            "dígalo con las dos cifras: no hay mayor valor que glosar. Si el "
                            "contrato pactó SOAT menos un porcentaje, aplíquelo sobre este "
                            "total, lleve el resultado a la centena más próxima y muestre "
                            "la operación."
                            if para_el_auditor
                            else "USA ESTAS CIFRAS. En una glosa de tarifa gana quien hace la "
                            "cuenta: escribe el grupo quirúrgico, las UVB y el total, y "
                            "compáralos con el valor facturado. Si lo facturado es IGUAL o "
                            "MENOR que este total, dilo con las dos cifras — no hay mayor "
                            "valor que glosar. Si el contrato pactó 'SOAT -X%', aplica el "
                            # 20-10-2026 (frente «soat-pct»): a la centena, la regla de
                            # Yesid del 05-10 (`uvb.aplicar_porcentaje`).
                            "descuento sobre este total y lleva el resultado a la centena "
                            "más próxima; muestra la operación. NUNCA "
                            "escribas que el valor 'corresponde exactamente' sin exhibir "
                            "la liquidación."
                        )
                    )
        except Exception as e:  # noqa: BLE001 — sin liquidación el bloque no va
            # Antes se callaba (28-11-2026): la IA no recibía la liquidación y nadie lo sabía.
            logging.getLogger("motor_glosas.tarifas_oficiales").warning(
                f"[TARIFA-OFICIAL] {cups}: no pude armar la liquidación de la cirugía: {e}"
            )

    return "\n\n".join(bloques)


def tarifa_a_banner_dict(cups: str) -> dict | None:
    """Devuelve un dict compatible con el banner de tarifa pactada cuando
    el lookup de tarifas_contratadas (EPS + CUPS) NO encuentra nada pero
    sí hay info oficial del CUPS. Útil para fallback."""
    hus = buscar_tarifa_propia_hus(cups)
    if hus:
        return {
            "codigo_cups": hus["codigo_ips"],
            "descripcion": hus["descripcion"],
            "valor_pactado": float(hus["valor_pesos_2026"]),
            "tipo_tarifa": "VALOR_FIJO",
            "factor_ajuste": 0.0,
            "modalidad": f"TARIFA PROPIA HUS ({hus.get('resolucion') or 'Res. 124/2026'})",
            "contrato_numero": (
                hus.get("resolucion") or "Resolución 054 de 2026 + Resolución 124 de 2026 ESE HUS"
            ),
            "fuente_archivo": "Catálogo oficial HUS",
            "eps": None,
            "vigencia_desde": None,
            "vigencia_hasta": None,
        }
    soat = buscar_tarifa_soat_2026(cups)
    if soat:
        return {
            "codigo_cups": soat["codigo_cups"],
            "descripcion": soat["descripcion"],
            "valor_pactado": float(soat["valor_pesos_2026"]),
            "tipo_tarifa": "VALOR_FIJO",
            "factor_ajuste": 0.0,
            "modalidad": "SOAT PLENO 2026",
            "contrato_numero": "Circular Externa 047 de 2025 MinSalud",
            "fuente_archivo": "Catálogo oficial SOAT 2026",
            "eps": None,
            "vigencia_desde": None,
            "vigencia_hasta": None,
        }
    return None


# ── Cuál de los números del texto es el CUPS ─────────────────────────────
# 15-09-2026 (mesa de pruebas, tanda 4). La cesárea #3049 volvió a salir sin
# una sola cifra aunque el liquidador de cirugías ya estaba montado y funciona.
# El motivo no era el liquidador: era a QUÉ número se lo preguntaba.
#
# El texto de FAMISANAR viene así:
#   «TA5801 1440278 Los cargos por procedimientos ... 740001 CESAREA
#    SEGMENTARIA TRANSPERITONEAL $ 1.980.300 733101 - SALA DE PARTOS»
#
# El motor tomaba el PRIMER número que se pareciera a un código —1440278, que
# es el radicado de la entidad— y le preguntaba al tarifario por él. No existe,
# así que la respuesta era vacía y la IA se quedaba sin números, justo en una
# glosa de tarifa, que es donde gana quien hace la cuenta.
#
# Acá no se adivina cuál es el CUPS: se le pregunta al catálogo por TODOS los
# candidatos y se queda el que existe. Si existe más de uno —el CUPS del
# procedimiento y el de un servicio institucional, por ejemplo— van los dos con
# su nombre, y que la IA use el del servicio objetado: dos datos verificados no
# son una adivinanza, y elegir por nosotros sí lo sería (regla 6 del proyecto).
_RE_CANDIDATOS_A_CUPS = re.compile(r"\b(?=[0-9A-Z]*[0-9])[0-9]{2,7}[A-Z]?[0-9]{0,3}[A-Z]?\b")
_MAX_CUPS_EN_EL_PROMPT = 3


def contexto_de_los_cups_del_texto(texto: str, para_el_auditor: bool = False) -> str:
    """La liquidación oficial de los códigos del texto que el catálogo reconoce.

    Cadena vacía si ninguno existe — que es lo honesto: sin código en el
    catálogo no hay cifra que exhibir, y escribir una sería inventarla.

    Con `para_el_auditor=True`, escrita para Cartera y de usted: es la que lleva
    el recuadro ámbar «COMPLETE LA CUENTA DE TARIFA» (`contexto_tarifa_oficial`).
    """
    if not texto:
        return ""
    vistos: list[str] = []
    for cand in _RE_CANDIDATOS_A_CUPS.findall(str(texto).upper()):
        if cand not in vistos:
            vistos.append(cand)
    contextos: list[str] = []
    reconocidos: list[str] = []
    for cand in vistos:
        ctx = contexto_tarifa_oficial(cand, para_el_auditor=para_el_auditor)
        if ctx:
            contextos.append(ctx.strip())
            reconocidos.append(cand)
        if len(contextos) >= _MAX_CUPS_EN_EL_PROMPT:
            break
    if not contextos:
        return ""
    if len(contextos) == 1:
        return contextos[0]
    encabezado = (
        f"El texto trae {len(contextos)} códigos que el catálogo reconoce "
        f"({', '.join(reconocidos)}). Use el del servicio que la entidad objetó y "
        "no mezcle las liquidaciones.\n\n"
        if para_el_auditor
        else f"EL TEXTO TRAE {len(contextos)} CÓDIGOS QUE EL CATÁLOGO RECONOCE "
        f"({', '.join(reconocidos)}). Usa el del servicio que la entidad objetó "
        "y no mezcles las liquidaciones.\n\n"
    )
    return encabezado + "\n\n".join(contextos)


# ── Los totales SOAT pleno que el bloque le dio a la IA ──────────────────
# 20-10-2026 (décima revisión, frente «soat-pct»). Los dos bloques SOAT de
# `contexto_tarifa_oficial` (la liquidación de la cirugía y la tarifa SOAT 2026
# directa) le piden a la IA aplicar el «SOAT −X %» del contrato sobre su total.
# El motor necesita ese mismo total para saber qué cifra sale de esa cuenta
# (`glosa_service`, las limpiezas de las Rondas 11 y 13). Se lee del mismo
# texto que recibió la IA, con el formato que escriben las dos f-strings de
# arriba: si cambia una, cambia esto (lo prueba test_revision_j_soat_pct.py).
# La tarifa propia del HUS no cuenta: no es SOAT y no lleva el −X %. Un total
# PARCIAL (faltó liquidar un componente) tampoco: no es la liquidación completa.
_RE_TOTAL_SOAT_DEL_BLOQUE = re.compile(
    r"^\s*TOTAL: [\d.]+ UVB × \$[\d.]+ = \$([\d.]+) a SOAT PLENO\.$"
    r"|^Factor: [\d.]+ UVB × \$12\.110 = \$([\d.]+)$",
    re.MULTILINE,
)


def trae_cuenta_soat(contexto: str) -> bool:
    """¿El bloque trae una cuenta SOAT (la de la cirugía o la tarifa SOAT 2026)?

    Aunque el total sea parcial: también ahí se le pidió a la IA escribir la cuenta.
    """
    texto = str(contexto or "")
    return "[LIQUIDACIÓN SOAT DE LA CIRUGÍA" in texto or "[TARIFA SOAT 2026" in texto


def totales_soat_del_bloque(contexto: str) -> list[int]:
    """Los totales SOAT pleno, en pesos, del bloque «LA CUENTA YA ESTÁ HECHA».

    Lista vacía si el bloque no trae una cuenta SOAT completa.
    """
    totales: list[int] = []
    for bloque in str(contexto or "").split("\n\n"):
        if "es PARCIAL" in bloque:
            continue
        for m in _RE_TOTAL_SOAT_DEL_BLOQUE.finditer(bloque):
            cifra = (m.group(1) or m.group(2) or "").replace(".", "")
            if cifra.isdigit() and int(cifra) > 0 and int(cifra) not in totales:
                totales.append(int(cifra))
    return totales


# ── La tarifa institucional del HUS, escrita para la EPS ──────────────────
#
# 16-09-2026. Del acta de conciliación del 2 y 3 de septiembre que entregó el
# auditor: 146 renglones, $211.374.401 objetados, CERO levantados. El auditor de
# la EPS escribió su motivo 146 veces, y el más repetido no pide una norma:
#
#     «SE MANTIENE GLOSA NO SE ANEXA TARIFA INSTITUCIONAL PARA MEDICAMENTO
#      E INSUMOS»                                            (42 veces)
#     «SE RATITIFA GLOSA POR MAYOR VALOR FACTURADO PARA LA FECHA DE LA
#      ATENCION»                                             (40 veces)
#     «SE RATIFICA GLOSA NO SE ANEXA SOPORTE DE PATOLOGIA… ANEXAN OTROS
#      DOCUMENTOS QUE NO SE ESTAN SOLICITANDO EN LA GLOSA INICIAL» (31 veces)
#
# Pide el DOCUMENTO de la tarifa, no el fundamento jurídico de la tarifa. El
# motor tiene 2.594 códigos tarifados del HUS con su número de resolución, y no
# los estaba nombrando en ningún escrito. De los 4.305 renglones de tarifa del
# cargue del 16-09, 1.991 ($103.096.186) tienen su código en ese catálogo.


def frase_de_la_tarifa_institucional(texto: str) -> str:
    """La tarifa propia del HUS del código que aparezca en el texto.

    Cadena vacía si ningún código del texto está en el catálogo. Se nombra el
    código, la descripción, el valor y la resolución que lo fija — que es lo que
    la entidad pide cuando dice «no se anexa tarifa institucional».

    No se afirma que ese valor sea el facturado: el catálogo no sabe qué se
    facturó, y afirmarlo sería inventar. Se aporta la tarifa; la comparación la
    hace quien tiene la factura.
    """
    if not texto:
        return ""
    for cand in _RE_CANDIDATOS_A_CUPS.findall(str(texto).upper()):
        fila = buscar_tarifa_propia_hus(cand)
        if not fila:
            continue
        valor = fila.get("valor_pesos_2026")
        if not valor:
            continue
        desc = str(fila.get("descripcion") or "").strip()
        desc = f" ({desc})" if desc else ""
        return (
            f"EN CUANTO A LA TARIFA INSTITUCIONAL REQUERIDA: EL CÓDIGO "
            f"{fila.get('codigo_ips') or cand}{desc} SE ENCUENTRA TARIFADO EN "
            f"{_pesos(float(valor))} EN EL MANUAL DE TARIFAS PROPIAS DE LA ESE "
            f"HOSPITAL UNIVERSITARIO DE SANTANDER, ADOPTADO MEDIANTE LAS "
            f"RESOLUCIONES 054, 124 Y 283 DE 2026, VIGENTES PARA LA FECHA DE "
            f"PRESTACIÓN DEL SERVICIO Y AJUSTADAS CONFORME AL DECRETO 2423 DE "
            f"1996, QUE SE APORTA COMO SOPORTE DE LA TARIFA APLICADA. "
        )
    return ""


# ── El valor objetado que parece bajo para el servicio ───────────────────
#
# 28-10-2026 (prueba a mano de Yesid, caso 2). Escribió «$ 640.00» para una
# resonancia magnética de cerebro (CUPS 883101) y el motor leyó $ 640: un punto
# con dos cifras detrás se lee como centavos, y es una lectura defendible. Pero
# esa resonancia vale $ 662.400 en la tarifa propia del HUS y $ 3.924.200 a SOAT
# pleno, y el escrito salió diciendo «VALOR OBJETADO DE $ 640».
#
# El motor no cambia la cifra solo (la escribió el auditor, G-19): la compara
# con lo que sabe del servicio y, si parece que faltan los miles, lo dice en la
# pantalla. Es un dato, no una red: no toca el escrito ni sale en el papel.
#
# Cuándo avisa (lo propuso Claude el 28-10, sin decisión de Yesid):
#   · lo objetado es menos del 1 % de la tarifa más baja que el motor conoce del
#     CUPS (la SOAT plena 2026 y la propia del HUS), y
#   · con tres ceros más, la cifra cae entre la mitad de esa tarifa y el doble de
#     la más alta: es decir, parece el valor del servicio sin los miles.
# Con lo facturado en la glosa se compara con eso: menos del 1 %, y con tres
# ceros más no pasa lo facturado ni queda por debajo de su mitad. Un ajuste de
# unos pocos pesos (un redondeo) no avisa: con los miles tampoco sería el valor
# del servicio. Sin CUPS conocido ni facturado no hay con qué comparar.
_FRACCION_QUE_PARECE_BAJA = 0.01


def _pesos_con_espacio(valor: float) -> str:
    """$ 640.000 — como lo escribe la pantalla de «Analizar glosa»."""
    return "$ " + f"{int(round(valor)):,}".replace(",", ".")


def aviso_valor_objetado_bajo(
    valor_objetado: float, cups: str | None, valor_facturado: float = 0
) -> str:
    """El aviso de la pantalla cuando lo objetado parece bajo para el servicio.

    Cadena vacía si no hay motivo o no hay con qué comparar. No cambia la cifra.
    """
    try:
        objetado = float(valor_objetado or 0)
        facturado = float(valor_facturado or 0)
    except (TypeError, ValueError):
        return ""
    if objetado <= 0:
        return ""
    con_los_miles = objetado * 1000
    cierre = (
        f"¿Quiso decir {_pesos_con_espacio(con_los_miles)}? El motor no lo cambió: si es "
        "así, corríjalo en la glosa antes de analizar."
    )

    if facturado > 0:
        if objetado < facturado * _FRACCION_QUE_PARECE_BAJA and (
            facturado / 2 <= con_los_miles <= facturado
        ):
            return (
                f"Revise el valor objetado: {_pesos_con_espacio(objetado)} parece bajo "
                f"frente a lo facturado ({_pesos_con_espacio(facturado)}). {cierre}"
            )
        return ""

    cups = str(cups or "").strip()
    if not cups:
        return ""
    referencias: list[tuple[float, str]] = []
    try:
        soat = base_soat_2026_de_un_cups(cups)
    except Exception:  # noqa: BLE001 — sin la tabla SOAT, con lo demás
        soat = None
    if soat and soat.get("valor_pleno"):
        referencias.append((float(soat["valor_pleno"]), "tarifa SOAT plena 2026"))
    try:
        propia = buscar_tarifa_propia_hus(cups)
    except Exception:  # noqa: BLE001 — sin el catálogo del HUS, con lo demás
        propia = None
    if propia and propia.get("valor_pesos_2026"):
        referencias.append((float(propia["valor_pesos_2026"]), "tarifa propia del HUS 2026"))
    if not referencias:
        return ""
    mas_baja = min(valor for valor, _ in referencias)
    mas_alta = max(valor for valor, _ in referencias)
    if not (
        objetado < mas_baja * _FRACCION_QUE_PARECE_BAJA
        and mas_baja / 2 <= con_los_miles <= mas_alta * 2
    ):
        return ""
    try:
        from app.services.cups_soat_service import descripcion_cups

        nombre = (descripcion_cups(cups) or "").strip()
    except Exception:  # noqa: BLE001 — sin el catálogo CUPS, con el del HUS
        nombre = ""
    if not nombre and propia:
        nombre = str(propia.get("descripcion") or "").strip()
    valor_ref, de_donde = referencias[0]
    return (
        f"Revise el valor objetado: {_pesos_con_espacio(objetado)} parece bajo para "
        f"{nombre or 'este servicio'} (CUPS {cups}), cuya {de_donde} es "
        f"{_pesos_con_espacio(valor_ref)}. {cierre}"
    )


# P-143 (Yesid, 09-12-2026, G-73: «R: de acuerdo con las 54»; avisar, como la
# importación, PN-59). «Valor objetado: -$ 45.000» se analizaba como $ 45.000 y
# nada lo decía. El rótulo de lo objetado y, pegado a la cifra, el signo menos. El
# paréntesis no cuenta: en un texto libre, «valor objetado ($ 45.000)» casi siempre es
# solo un paréntesis. El motor no cambia la cifra: el valor es de la entidad.
_RE_OBJETADO_NEGATIVO = re.compile(
    r"\bVALOR\s+(?:OBJETADO|GLOSADO|GLOSA|DE\s+LA\s+GLOSA)\s*[:=]?\s*(?:COP\s*)?"
    r"(?:\$\s*)?(?:-|\u2212)\s*(?:\$\s*)?(\d[\d.,']*)"
)


def aviso_valor_objetado_negativo(texto: str) -> str:
    """El aviso de la pantalla cuando la glosa trae lo objetado en negativo.

    Cadena vacía si no. Como en la importación de la recepción (PN-59), solo se
    avisa: el motor analiza la cifra sin el signo y no la cambia."""
    from app.utils.moneda import parse_valor_cop

    m = _RE_OBJETADO_NEGATIVO.search(str(texto or "").upper())
    if not m:
        return ""
    valor = abs(parse_valor_cop(m.group(1)) or 0)
    if valor <= 0:
        return ""
    return (
        f"Revise el valor objetado: la glosa lo trae negativo (-{_pesos_con_espacio(valor)}). "
        f"El motor lo analiza como {_pesos_con_espacio(valor)} y no cambia la cifra: si es un "
        "error de la entidad, corríjalo en la glosa antes de analizar."
    )
