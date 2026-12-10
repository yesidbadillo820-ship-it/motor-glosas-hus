"""La ficha del Liquidador de tarifas: lo que la pantalla muestra alrededor de la calculadora.

27-10-2026. Yesid mostró la página «Calculadora de tarifas SOAT 2026» de
Arkangel y pidió rehacer la pantalla «Consulta Normativa y Liquidador de
Tarifas» con esa estructura, «con las cifras del motor citadas», solo SOAT y
propias del HUS (sin manuales ISS) y 2025 al lado de 2026, sacado de las
fuentes oficiales. Esta ficha es la única fuente de las cifras de esa pantalla:
el HTML no escribe ninguna a mano.

Reglas que se cumplen aquí:
  - Ninguna cifra se copia de Arkangel. Cada número sale de un catálogo del
    motor, de `app/services/uvb.py` o de una norma citada, y lleva su fuente.
  - Lo que no está verificado se dice «no verificado» (estado «no_verificado»),
    nunca se rellena. Sin la tabla de 2025, la columna 2025 lo dice así; nunca
    se calcula 2025 con la tabla de 2026.
  - Las fuentes se verificaron el 27-10-2026 (ver FUENTES). La fecha es la del
    cotejo, no la del servidor: generar un archivo no es verificarlo.
"""

from __future__ import annotations

import collections
from datetime import date
from decimal import Decimal
from functools import lru_cache

from app.services.formula_tarifa import (
    USA_EL_VALOR_IMPRESO_2025,
    cop,
    cuenta_del_porcentaje,
    liquidacion_impresa_2025,
    liquidacion_soat,
    numero,
)
from app.services.liquidador_cirugias import (
    grupos_quirurgicos,
    liquidar_cirugia,
    liquidar_grupo,
    normalizar_grupo,
)
from app.services.tarifas_oficiales import (
    SOAT_COMPARATIVAS,
    TARIFAS_PROPIAS_HUS,
    circular_soat_del_anio,
    es_atencion_integral,
    meta_soat_2025,
    meta_soat_2026,
    nota_sin_tabla_soat,
    seccion_soat_2026,
    tabla_soat_cargada,
    tarifas_propias_hus_completas,
    tarifas_soat_2025,
    tarifas_soat_2026_completas,
    tarifas_soat_por_anio,
    _meta_propias,
)
from app.services.uvb import (
    FUENTE_UVB_POR_VIGENCIA,
    anio_con_smdlv_propio,
    anio_con_uvb_propia,
    calcular_valor_pesos,
    valor_smdlv_vigente,
    valor_uvb_vigente,
)

# El día en que se cotejaron las fuentes de esta ficha (27-10-2026).
VERIFICADO_EL = "27-10-2026"

# Los años que la pantalla pone lado a lado: el primero es el de siempre.
ANIOS_FICHA: tuple[int, ...] = (2026, 2025)

# La circular de cada año sale de una sola función (`circular_soat_del_anio`).
_CIRCULAR_DEL_ANIO = {a: circular_soat_del_anio(a)["con_fecha"] for a in ANIOS_FICHA}

# 27-10-2026. En 416 códigos de 2025 la Circular 025 imprime un valor que no sale de
# la cuenta con la UVB. Yesid decidió ese día («El que imprime la Circular», registro
# del auditor, P-122): se usa el impreso y la cuenta va al lado. La frase vive en
# `formula_tarifa.USA_EL_VALOR_IMPRESO_2025`.

# Por qué una tarifa propia no lleva el porcentaje del contrato: las resoluciones del
# HUS la fijan en pesos, y el «SOAT ± %» del contrato es sobre la tarifa SOAT.
_FUENTE_PROPIAS_SIN_PORCENTAJE = (
    "Resoluciones 054, 124 y 283 de 2026 del HUS (fijan la tarifa en pesos); el «SOAT ± %» "
    "del contrato es un porcentaje sobre la tarifa SOAT"
)

# ─── UVT de la DIAN y topes del SOAT (Decreto 2644 de 2022) ─────────────────
# Verificados el 27-10-2026 en los normogramas oficiales de la DIAN y de la
# Supersalud. El decreto no fija redondeo para los topes: la centena del
# numeral 87 es para las tarifas del Anexo, así que el valor va con centavos.
UVT_POR_VIGENCIA: dict[int, int] = {2025: 49_799, 2026: 52_374}
FUENTE_UVT: dict[int, str] = {
    2025: "Resolución DIAN 000193 del 4-12-2024, art. 1",
    2026: "Resolución DIAN 000238 del 15-12-2025, art. 1",
}
TOPES_UVT: tuple[tuple[str, str, str], ...] = (
    (
        "Gastos médicos por víctima, a cargo de la aseguradora del SOAT",
        "701.68",
        "Decreto 780 de 2016, art. 2.6.1.4.2.3, num. 1 (texto del Decreto 2644 de 2022, art. 2)",
    ),
    (
        "Gastos médicos a cargo de la aseguradora si el vehículo es de una categoría con "
        "tarifa diferencial (lo que pase de ahí, hasta 701,68 UVT, lo cubre la ADRES)",
        "263.13",
        "Decreto 780 de 2016, art. 2.6.1.4.2.3, num. 1, inciso 2, y num. 3 (texto del "
        "Decreto 2644 de 2022, art. 2)",
    ),
    (
        "Transporte y movilización de la víctima, una sola vez",
        "8.77",
        "Decreto 780 de 2016, art. 2.6.1.4.2.19 (texto del Decreto 2644 de 2022, art. 3)",
    ),
)

# ─── El ejemplo de la página (el mismo que usa Arkangel, verificado aquí) ───
_EJEMPLO = {"codigo": "39145", "rotulo": "Consulta de urgencias", "pagina_2026": 43}
_PCT_EJEMPLO = -5.0  # un porcentaje de ejemplo, no el contrato de nadie

# ─── Tarifas más consultadas ────────────────────────────────────────────────
# La lista la propuso el motor el 27-10-2026 y la puede cambiar el auditor. Las
# cifras salen siempre del catálogo; la página es la de la Circular 047 donde
# se cotejó el renglón. El nivel de las habitaciones (tercer nivel) es el que
# trae la Circular para ese código: que el HUS se facture como tercer nivel no
# se verificó aquí.
FRECUENTES: tuple[tuple[str, str, int], ...] = (
    ("Consultas", "39145", 43),
    ("Consultas", "39141", 43),
    ("Consultas", "39143", 43),
    ("Consultas", "39140", 43),
    ("Consultas", "39139", 43),
    ("Consultas", "39137", 43),
    ("Atención diaria", "39130", 43),
    ("Atención diaria", "39149", 44),
    ("Hospitalización", "38131", 40),
    ("Hospitalización", "38132", 40),
    ("Hospitalización", "38134", 40),
    ("Hospitalización", "38935", 41),
    ("Cuidado crítico", "38525", 41),
    ("Cuidado crítico", "38825", 41),
    ("Cuidado crítico", "38625", 41),
    ("Cuidado crítico", "38635", 41),
    ("Obstetricia", "39220", 44),
    ("Obstetricia", "39116", 42),
    ("Procedimientos menores", "39146", 43),
    ("Procedimientos menores", "39201", 44),
    ("Procedimientos menores", "39202", 44),
    ("Procedimientos menores", "39221", 44),
)

# ─── Las fuentes, con lo que se tomó de cada una ────────────────────────────
FUENTES: tuple[dict, ...] = (
    {
        "nombre": "Circular Externa 047 de 2025, Ministerio de Salud",
        "fecha_norma": "30-12-2025",
        "que_se_toma": "Las tarifas en UVB de 2026 y la regla para pasarlas a pesos (págs. 2 y 3).",
        "enlace": "https://www.minsalud.gov.co/Normatividad_Nuevo/Circular%20Externa%20No.%20047%20de%202025.pdf",
        "verificado_contra": (
            "El PDF de 49 páginas que entregó Yesid el 27-10-2026, que es el mismo archivo "
            "(misma huella SHA-256) que publica minsalud.gov.co. De las UVB, 459 se vieron "
            "en la imagen de su página; las demás coinciden con el homologador del hospital "
            "(un Excel aparte), y de ellas se revisó a ojo una muestra de 28, sin "
            "diferencias. Se corrigieron 2 códigos y 116 descripciones, vistas en la imagen. "
            "El renglón que la Circular imprime con el código «24,2» (Uretrografía "
            "retrógrada) se cargó como 21403, por decisión del auditor del 27-10-2026."
        ),
        "estado": "verificado",
    },
    {
        "nombre": "Circular Externa 025 de 2024, Ministerio de Salud",
        "fecha_norma": "31-12-2024",
        "que_se_toma": (
            "Las tarifas en UVB de 2025 y el valor en pesos que imprime (págs. 3 a 38), que "
            "es el que se usa (decisión del auditor del 27-10-2026)."
        ),
        "enlace": "https://www.minsalud.gov.co/Normatividad_Nuevo/Circular%20Externa%20No.%2025%20de%202024.pdf",
        "verificado_contra": (
            "Las dos copias de minsalud.gov.co. Cada código se comprobó con la fórmula, con la "
            "Circular 047 o en la imagen de la página."
        ),
        "estado": "verificado",
    },
    {
        "nombre": "Circular Externa 048 de 2025, Ministerio de Salud",
        "fecha_norma": "2025",
        "que_se_toma": (
            "El valor de la UVB 2026, $12.110, y el número de la resolución que lo fija "
            "(Res. MinHacienda 3488 del 31-12-2025), pág. 4."
        ),
        "enlace": "https://www.minsalud.gov.co/Normatividad_Nuevo/Circular%20048%20de%202025.pdf",
        "verificado_contra": "El PDF oficial, pág. 4.",
        "estado": "verificado",
    },
    {
        "nombre": "Ministerio de Salud, «Cuotas moderadoras y copagos 2025»",
        "fecha_norma": "2025",
        "que_se_toma": (
            "El valor de la UVB 2025, $11.552, y el número de la resolución que lo fija "
            "(Res. MinHacienda 3914 del 17-12-2024), págs. 2 y 3."
        ),
        "enlace": (
            "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/VP/RBC/"
            "actualizacion-montos-vigencia-2025-cuota-moredarores--copagos-uvb.pdf"
        ),
        "verificado_contra": "El PDF oficial, págs. 2 y 3.",
        "estado": "verificado",
    },
    {
        "nombre": "Resoluciones 3488 de 2025 y 3914 de 2024, Ministerio de Hacienda",
        "fecha_norma": "31-12-2025 y 17-12-2024",
        "que_se_toma": "Fijan la UVB de 2026 y de 2025.",
        "enlace": None,
        "verificado_contra": (
            "No se pudo leer el texto en minhacienda.gov.co: el sitio pide un captcha. El "
            "número, la fecha y el valor se verificaron en los dos documentos del Ministerio "
            "de Salud de arriba, que las citan."
        ),
        "estado": "no_verificado",
    },
    {
        "nombre": "Decreto 780 de 2016 (compilación de la Supersalud)",
        "fecha_norma": "06-05-2016",
        "que_se_toma": (
            "Cuándo es obligatorio el Manual (art. 2.5.3.6.1), los topes y el transporte de "
            "la víctima (arts. 2.6.1.4.2.3 y 2.6.1.4.2.19) y los numerales 84 a 87 del Anexo "
            "Técnico 1 (recargos, incremento regional, procedimientos sin tarifa y centena)."
        ),
        "enlace": "https://normograma.supersalud.gov.co/compilacion/docs/decreto_0780_2016.htm",
        "verificado_contra": "El texto vigente que publica la Supersalud.",
        "estado": "verificado",
    },
    {
        "nombre": "Decreto 2644 de 2022",
        "fecha_norma": "30-12-2022",
        "que_se_toma": "Los topes del SOAT en UVT (701,68, 263,13 y 8,77 UVT).",
        "enlace": "https://normograma.supersalud.gov.co/compilacion/docs/decreto_2644_2022.htm",
        "verificado_contra": "El texto que publica la Supersalud, arts. 2 y 3.",
        "estado": "verificado",
    },
    {
        "nombre": "Ley 2294 de 2023 (Plan Nacional de Desarrollo), art. 313",
        "fecha_norma": "19-05-2023",
        "que_se_toma": "Crea la UVB, cómo se reajusta y desde cuándo rige.",
        "enlace": "https://normograma.supersalud.gov.co/compilacion/docs/ley_2294_2023.htm",
        "verificado_contra": "El texto que publica la Supersalud, arts. 313 y 372.",
        "estado": "verificado",
    },
    {
        "nombre": "Resolución DIAN 000238 de 2025",
        "fecha_norma": "15-12-2025",
        "que_se_toma": "La UVT de 2026: $52.374.",
        "enlace": "https://normograma.dian.gov.co/dian/compilacion/docs/resolucion_dian_0238_2025.htm",
        "verificado_contra": "El normograma de la DIAN, art. 1.",
        "estado": "verificado",
    },
    {
        "nombre": "Resolución DIAN 000193 de 2024",
        "fecha_norma": "04-12-2024",
        "que_se_toma": "La UVT de 2025: $49.799.",
        "enlace": "https://normograma.dian.gov.co/dian/compilacion/docs/resolucion_dian_0193_2024.htm",
        "verificado_contra": "El normograma de la DIAN, art. 1.",
        "estado": "verificado",
    },
    {
        "nombre": "Resoluciones 054, 124 y 283 de 2026 de la ESE HUS (tarifas propias)",
        "fecha_norma": "2026",
        "que_se_toma": "Las tarifas propias del hospital, en pesos.",
        "enlace": None,
        "verificado_contra": ("Cargadas en el motor; no se volvieron a cotejar en esta revisión."),
        "estado": "cargado",
    },
    {
        "nombre": "Tabla de homologación CUPS → SOAT",
        "fecha_norma": "2026",
        "que_se_toma": "El puente entre el CUPS de la factura y el código del Manual.",
        "enlace": None,
        "verificado_contra": (
            "Cargada en el motor. Su UVB no se usa para la plata: difiere de la Circular en "
            "±0,01 en unos 200 códigos."
        ),
        "estado": "cargado",
    },
)


def _n(valor: int) -> str:
    """1508 → «1.508» (los conteos, con punto de miles)."""
    return f"{int(valor):,}".replace(",", ".")


def _fecha(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def _cop_decimal(valor: Decimal) -> str:
    """$36.749.788,32 — los topes llevan centavos (el decreto no los redondea)."""
    entero, _, dec = f"{valor:.2f}".partition(".")
    texto = "$" + f"{int(entero):,}".replace(",", ".")
    return f"{texto},{dec}" if dec != "00" else texto


def tabla_cargada(anio: int) -> bool:
    """¿Hay con qué liquidar ese año? (su tabla y su UVB, de verdad).

    Es `tarifas_oficiales.tabla_soat_cargada`, el mismo control de la búsqueda,
    el grupo quirúrgico y lo pactado.
    """
    return tabla_soat_cargada(anio)


def valor_soat_por_anio(codigo: str, anio: int, pct: float = 0.0) -> dict:
    """La tarifa de un código SOAT en un año, con su fuente y su estado.

    - «verificado»: la UVB es la de la circular de ese año y el valor sale de la
      cuenta (en 2025, la cifra con el % y la cuenta con el % coinciden);
    - «difiere_de_la_circular» (solo 2025): la cifra que se cobra (lo impreso por la
      Circular 025, con el %) no es la de la cuenta con la UVB ($100 de diferencia).
      Se usa el impreso (decisión de Yesid del 27-10-2026) y la cuenta va en
      `valor_formula`. 28-10-2026: se mide con la cifra que se muestra, no con el
      valor pleno (19039 a −5 %: $56.100 las dos, sin sello);
    - «sin_codigo»: el código no está en la tabla de ese año;
    - «no_verificado»: la tabla o la UVB de ese año no están cargadas.

    En 2025, `valor_pesos` es lo impreso con el porcentaje (regla del 05-10), igual a
    `valor_circular_con_porcentaje`; el 19646 trae `uvb` vacía (ilegible en la
    Circular) y su valor impreso.
    """
    codigo = str(codigo or "").strip().upper()
    base = {
        "anio": anio,
        "uvb": None,
        "uvb_texto": None,
        "valor_pesos": None,
        "valor_formula": None,
        "valor_circular": None,
        "valor_circular_con_porcentaje": None,
        "formula": None,
        "pagina": None,
        "estado": "no_verificado",
        "nota": None,
    }
    if not tabla_cargada(anio):
        base["nota"] = nota_sin_tabla_soat(anio)
        return base
    fila = tarifas_soat_por_anio(anio).get(codigo)
    if fila is None:
        base["estado"] = "sin_codigo"
        base["nota"] = f"Este código no está en la {circular_soat_del_anio(anio)['corta']}."
        return base
    uvb = float(fila[0]) if fila[0] is not None else None
    if anio != 2025:
        liq = liquidacion_soat(uvb, pct, anio)
        base.update(
            uvb=uvb,
            uvb_texto=numero(uvb),
            valor_pesos=liq["valor_pesos"],
            valor_formula=liq["valor_pesos"],
            formula=liq["formula"],
            estado="verificado",
        )
        return base
    # 2025: el valor que imprime la Circular 025 (en la tupla), con la cuenta al lado.
    pagina = (tarifas_soat_2025().get(codigo) or {}).get("pagina")
    impreso = int(fila[1])
    liq = liquidacion_impresa_2025(uvb, impreso, pct, pagina)
    base.update(
        uvb=uvb,
        uvb_texto=numero(uvb) if uvb is not None else None,
        valor_pesos=liq["valor_pesos"],
        valor_formula=liq["valor_formula"],
        valor_circular=impreso,
        valor_circular_con_porcentaje=liq["valor_pesos"],
        formula=liq["formula"],
        pagina=pagina,
        estado="difiere_de_la_circular" if liq["difiere"] else "verificado",
        nota=liq["nota"],
    )
    return base


def valor_soat_de_la_comparativa(region: str, anio: int, pct: float = 0.0) -> dict:
    """P-121 (G-73, 09-12-2026): la radiografía comparativa de un año, sumada a su región.

    El SOAT 21106 dice «Comparativas de las regiones anteriores; al valor de la región
    agregar». Se suma el valor de la región y el del 21106, cada uno como lo da la tabla
    del año (en 2025, lo que imprime la Circular 025), y al total se le aplica el
    porcentaje del contrato, a la centena (regla del 05-10). La cuenta va en `formula`,
    y las UVB de los dos en `uvb_texto`. Tiene la forma de `valor_soat_por_anio`.
    Si alguno de los dos no tiene cifra ese año, va sin cifra, con la razón de ese.
    """
    r = valor_soat_por_anio(region, anio)
    c = valor_soat_por_anio(SOAT_COMPARATIVAS, anio)
    base = {**c, "codigo": f"{region} + {SOAT_COMPARATIVAS}"}
    for falta in (r, c):
        if falta["valor_pesos"] is None:
            sin_cifra = dict.fromkeys(
                (
                    "uvb",
                    "uvb_texto",
                    "valor_pesos",
                    "valor_formula",
                    "valor_circular",
                    "valor_circular_con_porcentaje",
                    "formula",
                    "pagina",
                )
            )
            return {**base, **sin_cifra, "estado": falta["estado"], "nota": falta["nota"]}
    pleno = r["valor_pesos"] + c["valor_pesos"]
    impreso = " impreso" if anio == 2025 else ""
    cuenta = (
        f"SOAT {region} ({r['uvb_texto'] or '—'} UVB){impreso}: {cop(r['valor_pesos'])} + "
        f"SOAT {SOAT_COMPARATIVAS} ({c['uvb_texto'] or '—'} UVB){impreso}: "
        f"{cop(c['valor_pesos'])} = {cop(pleno)}. El {SOAT_COMPARATIVAS} dice «al valor de la "
        "región agregar»"
    )
    if pct:
        valor, con_pct = cuenta_del_porcentaje(pleno, pct)
        cuenta = f"{cuenta}; {con_pct}"
    else:
        valor = pleno
    if None in (r["valor_formula"], c["valor_formula"]):
        con_la_uvb = None
    elif pct:
        con_la_uvb = cuenta_del_porcentaje(r["valor_formula"] + c["valor_formula"], pct)[0]
    else:
        con_la_uvb = r["valor_formula"] + c["valor_formula"]
    uvb = round(r["uvb"] + c["uvb"], 3) if None not in (r["uvb"], c["uvb"]) else None
    difiere = anio == 2025 and con_la_uvb is not None and con_la_uvb != valor
    notas = [
        f"SOAT {cod}: {n}" for cod, n in ((region, r["nota"]), (SOAT_COMPARATIVAS, c["nota"])) if n
    ]
    base.update(
        uvb=uvb,
        uvb_texto=f"{r['uvb_texto'] or '—'} + {c['uvb_texto'] or '—'}",
        valor_pesos=valor,
        valor_formula=con_la_uvb,
        valor_circular=pleno if anio == 2025 else None,
        valor_circular_con_porcentaje=valor if anio == 2025 else None,
        formula=cuenta + ".",
        pagina=None,
        estado="difiere_de_la_circular" if difiere else "verificado",
        nota=" ".join(notas) if (difiere and notas) else None,
    )
    return base


# ─── P-120: el porcentaje del contrato lo da la malla ──────────────────────
# 09-12-2026 (G-73). Yesid: «R: de acuerdo con las 54»; lo propuesto era «Manda la
# malla (como MG-28), y la casilla «Entidad» llena sola el porcentaje del contrato
# vigente; si la tabla dice otra cosa, se avisa». Lo pactado «SOAT ± %» salía solo de
# la tabla de tarifas que se carga por Excel, sin mirar la malla.
#
# El liquidador pide el año del servicio, no el día: en el año en curso se mira el
# contrato vigente hoy; en uno pasado, el del 31 de diciembre. Si ese día no regía
# ninguno y en el año rigió uno solo, es ese. Si rigieron varios, no se escoge.
_BASES_CON_PORCENTAJE = ("SOAT", "SOAT_UVB", "MIXTA")


def _dia(d: date | None) -> str:
    return d.strftime("%d-%m-%Y") if d else "sin fecha final"


def porcentaje_del_contrato(entidad: str, anio: int, hoy: date | None = None) -> dict:
    """El porcentaje SOAT del contrato que la malla da por vigente para la entidad en el
    año del servicio, con su porqué. `pct` es None cuando no hay un porcentaje que usar
    (sin contrato, tarifas propias o pactadas, o el SOAT en salarios mínimos)."""
    from app.services.malla_contractual import contratos_de, vigente

    hoy = hoy or date.today()
    dia = hoy if anio == hoy.year else date(anio, 12, 31)
    salida: dict = {"entidad": entidad, "anio": anio, "dia": dia.isoformat(), "pct": None}
    contrato = vigente(entidad, dia) if entidad else None
    if contrato is None and entidad:
        inicio, fin = date(anio, 1, 1), date(anio, 12, 31)
        del_anio = [
            c
            for c in contratos_de(entidad)
            if c.desde <= fin and (c.hasta is None or c.hasta >= inicio)
        ]
        if len(del_anio) == 1:
            contrato = del_anio[0]
        elif del_anio:
            salida["nota"] = (
                f"En {anio} rigieron {len(del_anio)} contratos de esa entidad, con porcentajes "
                "que pueden ser distintos: escriba el del contrato del día del servicio."
            )
            return salida
    if contrato is None:
        salida["nota"] = f"La malla no tiene un contrato de esa entidad que rija en {anio}."
        return salida
    numero = contrato.numero or "sin número en la malla"
    salida.update(
        contrato=numero,
        pagador=contrato.pagador,
        desde=contrato.desde.isoformat(),
        hasta=contrato.hasta.isoformat() if contrato.hasta else None,
        tarifa_texto=contrato.tarifa_texto,
    )
    vigencia = f"vigente del {_dia(contrato.desde)} al {_dia(contrato.hasta)}"
    if contrato.base == "SOAT_SMLV":
        salida["nota"] = (
            f"El contrato {numero} ({vigencia}) pacta el SOAT en salarios mínimos (SMLV): "
            f"«{contrato.tarifa_texto}». El liquidador liquida con la UVB, así que no se llena "
            "el porcentaje: esa cuenta no sería la del contrato."
        )
        return salida
    if contrato.factor is None or contrato.base not in _BASES_CON_PORCENTAJE:
        salida["nota"] = (
            f"El contrato {numero} ({vigencia}) pacta «{contrato.tarifa_texto}»: no es un "
            "porcentaje sobre el SOAT. El valor está en el anexo del contrato."
        )
        return salida
    salida["pct"] = round((contrato.factor - 1) * 100, 2)
    salida["nota"] = (
        f"Contrato {numero} de {contrato.pagador}, {vigencia}: «{contrato.tarifa_texto}»."
        + (
            " Lo que no es SOAT va con las tarifas institucionales o propias del contrato."
            if contrato.base == "MIXTA"
            else ""
        )
    )
    return salida


def advertencia_del_anio(anio: int, *, busqueda: bool = True) -> str | None:
    """El aviso cuando el año pedido no tiene con qué liquidarse de verdad.

    Dice exactamente lo que se hizo (27-10-2026, revisión en contra: decía «se
    liquidaron con su propia tabla» aunque la tabla no estuviera, y «los valores se
    calcularon con $12.110» en el grupo quirúrgico, donde no se calculó nada):
      - un año con su tabla y su SMDLV (2026): sin aviso;
      - 2025 con su tabla: lo SOAT, con su tabla y su UVB; las propias, con el valor
        oficial de 2026 como referencia, sin recalcularlas;
      - 2025 sin su tabla cargada y comprobada: lo SOAT de 2025 va sin cifra;
      - un año sin UVB ni tabla (2024): en la búsqueda (`busqueda`), lo SOAT con la
        tabla y la UVB de 2026, como siempre; en el grupo quirúrgico, sin cifra.
    """
    tabla = tabla_cargada(anio)
    smdlv = anio_con_smdlv_propio(anio)
    if tabla and smdlv:
        return None
    propias = ""
    if busqueda and not smdlv:
        con_smdlv = max(a for a in ANIOS_FICHA if anio_con_smdlv_propio(a))
        propias = (
            f" El motor no tiene las tarifas propias del HUS ni el SMDLV de {anio}: las "
            f"propias salen con su valor oficial de {con_smdlv}, como referencia, y no se "
            "recalculan."
        )
    if tabla:
        return (
            f"Las tarifas SOAT de {anio} se liquidaron con su propia tabla "
            f"({circular_soat_del_anio(anio)['corta']}) y la UVB de {anio} "
            f"({cop(valor_uvb_vigente(anio))})." + propias
        )
    if anio in ANIOS_FICHA:
        return (
            f"{nota_sin_tabla_soat(anio)} Las tarifas SOAT de {anio} salen «no verificado»; "
            "nunca se liquidan con la tabla de 2026." + propias
        )
    if not busqueda:
        return f"No se conoce la UVB de {anio} ni su tabla SOAT: ese año va sin cifra."
    return (
        f"No se conoce la UVB de {anio} ni su tabla SOAT: las tarifas SOAT se liquidaron con "
        f"la tabla de {circular_soat_del_anio(anio)['anio_tabla']} y su UVB "
        f"({cop(valor_uvb_vigente(anio))}), las del último año cargado. Verifique la "
        "resolución de ese año antes de usar la cifra." + propias
    )


def liquidar_grupo_por_anios(grupo, pct: float = 0.0, anio: int = 2026) -> dict | None:
    """Un grupo quirúrgico con la tabla de cada año, lado a lado (primero `anio`).

    Un año sin su tabla o sin su UVB sale «no_verificado», sin cifras: nunca se
    liquida 2025 con la tabla de 2026. La búsqueda (`/buscar`) toma de aquí el
    total de cada año de una cirugía, para que las dos digan lo mismo.
    """
    grupo = normalizar_grupo(grupo)
    if grupo is None:
        return None
    por_anio = []
    nota = ""
    for a in [anio] + [x for x in ANIOS_FICHA if x != anio]:
        if not tabla_cargada(a):
            por_anio.append({"anio": a, "estado": "no_verificado", "nota": nota_sin_tabla_soat(a)})
            continue
        liq = liquidar_grupo(grupo, pct, a)
        nota = nota or liq["nota"]
        # 27-10-2026: el estado del total lo da `liquidar_grupo`. En 2025 dice
        # «difiere_de_la_circular», no «verificado», si el total (la suma de lo impreso)
        # no es el de la cuenta con la UVB y algún componente difiere de la suya
        # (28-10-2026, segunda revisión en contra).
        por_anio.append({**liq, "anio": a})
    especial = grupo in ("20", "21", "22", "23")
    return {
        "grupo": grupo,
        "etiqueta": next(g["etiqueta"] for g in grupos_quirurgicos() if g["grupo"] == grupo),
        "grupo_especial": especial,
        "porcentaje_aplicado": pct,
        "anio": anio,
        "nota": nota,
        "advertencia": None if tabla_cargada(anio) else advertencia_del_anio(anio, busqueda=False),
        "por_anio": por_anio,
    }


def _anios() -> list[dict]:
    salida = []
    for anio in ANIOS_FICHA:
        cargada = tabla_cargada(anio)
        uvb = valor_uvb_vigente(anio) if anio_con_uvb_propia(anio) else None
        smdlv = valor_smdlv_vigente(anio) if anio_con_smdlv_propio(anio) else None
        uvt = UVT_POR_VIGENCIA.get(anio)
        salida.append(
            {
                "anio": anio,
                "uvb": uvb,
                "uvb_texto": cop(uvb) if uvb else None,
                "uvb_estado": "verificado" if uvb else "no_verificado",
                "uvb_fuente": FUENTE_UVB_POR_VIGENCIA.get(anio),
                "circular": _CIRCULAR_DEL_ANIO.get(anio),
                "tabla_cargada": cargada,
                "codigos": len(tarifas_soat_por_anio(anio)) if cargada else 0,
                "uvt": uvt,
                "uvt_texto": cop(uvt) if uvt else None,
                "uvt_fuente": FUENTE_UVT.get(anio),
                "smdlv": smdlv,
                "smdlv_texto": cop(smdlv) if smdlv else None,
                "smdlv_estado": "aproximado" if smdlv else "sin_dato",
            }
        )
    return salida


def _celda(anio: int, texto: str | None, estado: str, nota: str | None = None) -> dict:
    """Una celda de «Datos clave». Sin texto, nunca sale como «verificado»."""
    if not texto and estado not in ("sin_dato", "sin_codigo"):
        estado = "no_verificado"
    return {"anio": anio, "texto": texto, "estado": estado, "nota": nota}


def _ejemplo() -> dict:
    valores = [valor_soat_por_anio(_EJEMPLO["codigo"], anio) for anio in ANIOS_FICHA]
    return {**_EJEMPLO, "valores": valores}


def _datos_clave(anios: list[dict], ejemplo: dict, topes: dict) -> list[dict]:
    por_anio = {a["anio"]: a for a in anios}
    filas = []

    filas.append(
        {
            "dato": "Valor de la UVB",
            "valores": [
                _celda(a, por_anio[a]["uvb_texto"], por_anio[a]["uvb_estado"]) for a in ANIOS_FICHA
            ],
            "fuente": "; ".join(
                f"{a}: {FUENTE_UVB_POR_VIGENCIA[a]}"
                for a in ANIOS_FICHA
                if a in FUENTE_UVB_POR_VIGENCIA
            ),
        }
    )
    filas.append(
        {
            "dato": "Circular que fija las tarifas en UVB",
            "valores": [
                _celda(
                    a,
                    _CIRCULAR_DEL_ANIO.get(a),
                    "verificado" if por_anio[a]["tabla_cargada"] else "no_verificado",
                    None
                    if por_anio[a]["tabla_cargada"]
                    else "La tabla de ese año no está cargada.",
                )
                for a in ANIOS_FICHA
            ],
            "fuente": "Ministerio de Salud (enlaces en «Fuentes oficiales»)",
        }
    )
    celdas = []
    for v in ejemplo["valores"]:
        if v["estado"] == "difiere_de_la_circular" or (
            v["estado"] == "verificado" and not v["uvb_texto"]
        ):
            # 27-10-2026: en 2025 se usa lo impreso; la cuenta con la UVB va en la nota.
            uvb = f"{v['uvb_texto']} UVB; " if v["uvb_texto"] else ""
            texto = f"{uvb}valor impreso: {cop(v['valor_pesos'])}"
            celdas.append(_celda(v["anio"], texto, v["estado"], v["nota"]))
        elif v["estado"] == "verificado":
            texto = f"{v['uvb_texto']} UVB = {cop(v['valor_pesos'])}"
            celdas.append(_celda(v["anio"], texto, v["estado"], v["nota"]))
        else:
            celdas.append(_celda(v["anio"], None, v["estado"], v["nota"]))
    pagina_2025 = next((v["pagina"] for v in ejemplo["valores"] if v["anio"] == 2025), None)
    filas.append(
        {
            "dato": f"Ejemplo: {ejemplo['rotulo'].lower()}, código {ejemplo['codigo']}",
            "valores": celdas,
            "fuente": (
                f"Circular 047, pág. {ejemplo['pagina_2026']}"
                + (f"; Circular 025, pág. {pagina_2025}" if pagina_2025 else "")
                + "; la cuenta, con la UVB de cada año"
            ),
        }
    )
    tope = topes["filas"][0]
    filas.append(
        {
            "dato": "Tope de gastos médicos por víctima (accidente de tránsito)",
            "valores": [
                _celda(
                    v["anio"],
                    f"{tope['uvt_texto']} UVT = {v['pesos_texto']}" if v["pesos_texto"] else None,
                    "verificado",
                )
                for v in tope["valores"]
            ],
            "fuente": tope["fuente"] + "; la UVT del año del accidente (DIAN)",
        }
    )
    filas.append(
        {
            "dato": "Valor de la UVT (para los topes)",
            "valores": [_celda(a, por_anio[a]["uvt_texto"], "verificado") for a in ANIOS_FICHA],
            "fuente": "; ".join(f"{a}: {FUENTE_UVT[a]}" for a in ANIOS_FICHA if a in FUENTE_UVT),
        }
    )
    # 27-10-2026, revisión en contra: la celda de 2025 decía «verificado» a secas, y en
    # 416 de los 1.508 códigos con UVB el valor que imprime la Circular 025 no sale de
    # esta fórmula. Yesid decidió ese día que se usa el impreso. 28-10-2026, revisión en
    # contra: con el estado «difiere_de_la_circular», la pantalla ponía el sello
    # «Impreso distinto de la cuenta» junto a «A la centena más próxima», que no es una
    # cifra. La regla es la de la norma; la excepción, con sus conteos, va en la nota.
    dif = _diferencias_2025()
    if not por_anio[2025]["tabla_cargada"]:
        redondeo_2025 = _celda(
            2025,
            "A la centena más próxima (el medio sube)",
            "no_verificado",
            "La tabla de ese año no está cargada.",
        )
    elif dif["difieren"]:
        redondeo_2025 = _celda(
            2025,
            "A la centena más próxima (el medio sube)",
            "verificado",
            (
                f"Es la regla de la norma, pero en {_n(dif['difieren'])} de los "
                f"{_n(dif['codigos'])} códigos con UVB legible la Circular 025 imprime un "
                f"valor que no sale de esta fórmula: {_n(dif['menos'])} con $100 menos y "
                f"{_n(dif['mas'])} con $100 más. {USA_EL_VALOR_IMPRESO_2025}, y la cuenta con "
                "la UVB va al lado."
            ),
        )
    else:
        redondeo_2025 = _celda(2025, "A la centena más próxima (el medio sube)", "verificado")
    filas.append(
        {
            "dato": "Redondeo",
            "valores": [
                _celda(2026, "A la centena más próxima (el medio sube)", "verificado"),
                redondeo_2025,
            ],
            "fuente": (
                "Anexo Técnico 1 del Decreto 780 de 2016, numeral 87; Circular 047, pág. 3; "
                "Circular 025 de 2024"
            ),
        }
    )
    filas.append(
        {
            "dato": "SMDLV de las tarifas propias del HUS",
            "valores": [
                _celda(
                    a,
                    f"{por_anio[a]['smdlv_texto']} (aproximado)"
                    if por_anio[a]["smdlv_texto"]
                    else None,
                    por_anio[a]["smdlv_estado"],
                    None
                    if por_anio[a]["smdlv_texto"]
                    else "El motor no tiene el SMDLV de ese año.",
                )
                for a in ANIOS_FICHA
            ],
            "fuente": (
                "Sacado de los ejemplos de la Res. 124 de 2026 del HUS; falta que el auditor "
                "confirme cuál salario mínimo usa el hospital. Las propias se muestran con su "
                "valor oficial en pesos."
            ),
        }
    )
    return filas


def _diferencias_2025() -> dict:
    """Cuántos códigos de 2025 traen impreso un valor que no sale de la fórmula.

    Sale de la tabla 2025 (UVB × $11.552 a la centena contra el valor impreso), no de
    un resumen: 416 de 1.508 el 27-10-2026 (233 con $100 menos y 183 con $100 más).
    Se cuentan los códigos con UVB: el 19646 no la tiene (ilegible en la Circular).
    """
    tabla = tarifas_soat_2025() if tabla_cargada(2025) else {}
    con_uvb = [f for f in tabla.values() if f.get("uvb") is not None]
    menos = mas = 0
    for fila in con_uvb:
        impreso = fila.get("valor_circular")
        if impreso is None:
            continue
        formula = calcular_valor_pesos(float(fila["uvb"]), 2025)
        if impreso < formula:
            menos += 1
        elif impreso > formula:
            mas += 1
    return {"codigos": len(con_uvb), "difieren": menos + mas, "menos": menos, "mas": mas}


def _topes() -> dict:
    filas = []
    for concepto, uvt, fuente in TOPES_UVT:
        valores = []
        for anio in ANIOS_FICHA:
            valor_uvt = UVT_POR_VIGENCIA.get(anio)
            pesos = Decimal(uvt) * valor_uvt if valor_uvt else None
            valores.append(
                {
                    "anio": anio,
                    "uvt_valor": valor_uvt,
                    "pesos": float(pesos) if pesos is not None else None,
                    "pesos_texto": _cop_decimal(pesos) if pesos is not None else None,
                }
            )
        filas.append(
            {
                "concepto": concepto,
                "uvt": float(uvt),
                "uvt_texto": numero(float(uvt)),
                "valores": valores,
                "fuente": fuente,
            }
        )
    return {
        "estado": "verificado",
        "filas": filas,
        "notas": [
            {
                "texto": (
                    "Se toma la UVT del año en que ocurrió el accidente, no la del año en que "
                    "se presta o se factura el servicio."
                ),
                "fuente": "Decreto 780 de 2016, arts. 2.6.1.4.2.3 y 2.6.1.4.2.19",
                "estado": "verificado",
            },
            {
                "texto": (
                    "El decreto no fija un redondeo para los topes: el valor va con sus "
                    "centavos. La centena del numeral 87 es para las tarifas del Anexo."
                ),
                "fuente": "Decreto 2644 de 2022, arts. 2 y 3; Anexo Técnico 1, numeral 87",
                "estado": "verificado",
            },
            {
                "texto": (
                    "Lo que pase del tope lo paga la EPS de la víctima, su régimen especial o "
                    "de excepción, o la ARL si fue un accidente laboral. Si la víctima no está "
                    "afiliada, igual se le atiende y el hospital avisa a la secretaría de salud."
                ),
                "fuente": "Decreto 780 de 2016, art. 2.6.1.4.2.3, parágrafos 1 y 2",
                "estado": "verificado",
            },
            {
                "texto": (
                    "Hay un proyecto de decreto de 2026 sobre este mismo artículo. Según su "
                    "memoria justificativa (16-06-2026) no cambia los topes, pero no se "
                    "encontró expedido. Si se expide, estos topes hay que volverlos a revisar."
                ),
                "fuente": "Ministerio de Salud, memoria justificativa del 16-06-2026",
                "estado": "no_verificado",
            },
            {
                "texto": (
                    "Esa misma memoria dice que la Ley 2294 de 2023 «dispuso la expresión en "
                    "UVBs». No se encontró una norma que pase los topes a UVB: aquí van en UVT, "
                    "como dice el decreto. Si hay duda, decide el auditor."
                ),
                "fuente": "Ministerio de Salud, memoria justificativa del 16-06-2026, pág. 1",
                "estado": "no_verificado",
            },
        ],
    }


def _frecuentes() -> list[dict]:
    catalogo = tarifas_soat_2026_completas()
    salida = []
    for categoria, codigo, pagina in FRECUENTES:
        fila = catalogo.get(codigo)
        salida.append(
            {
                "categoria": categoria,
                "codigo": codigo,
                "descripcion": fila[2] if fila else None,
                "seccion": seccion_soat_2026(codigo) or None,
                "pagina_2026": pagina,
                "valores": [valor_soat_por_anio(codigo, anio) for anio in ANIOS_FICHA],
            }
        )
    return salida


def _pasos(ejemplo: dict, topes: dict) -> list[dict]:
    v26 = next(v for v in ejemplo["valores"] if v["anio"] == 2026)
    v25 = next(v for v in ejemplo["valores"] if v["anio"] == 2025)
    uvb_por_anio = [f"{a['anio']}: {a['uvb_texto']}" for a in _anios() if a["uvb_texto"]]
    ejemplo_uvb = None
    if v26["uvb_texto"]:
        ejemplo_uvb = f"La {ejemplo['rotulo'].lower()}, código {ejemplo['codigo']}, vale {v26['uvb_texto']} UVB en 2026"
        ejemplo_uvb += f" y {v25['uvb_texto']} UVB en 2025." if v25["uvb_texto"] else "."
    ejemplo_cuenta = None
    if v26["valor_pesos"]:
        pleno = v26["valor_pesos"]
        _v, cuenta = cuenta_del_porcentaje(pleno, _PCT_EJEMPLO)
        ejemplo_cuenta = (
            f"{v26['formula'].replace(' (cada paso a la centena más próxima)', '')}. "
            f"Si el contrato pacta, por ejemplo, SOAT −5 %: {cuenta.split(': ', 1)[1]}."
        )
    tope = topes["filas"][0]
    diferencial = topes["filas"][1]

    def _en_pesos(fila: dict) -> str:
        return " y ".join(
            f"{v['pesos_texto']} en {v['anio']}" for v in fila["valores"] if v["pesos_texto"]
        )

    tope_texto = _en_pesos(tope)
    diferencial_texto = _en_pesos(diferencial)
    return [
        {
            "n": 1,
            "titulo": "Ubique el código del Manual",
            "texto": (
                "Busque el código SOAT del servicio. Si tiene el CUPS de la factura, el "
                "liquidador lo convierte con la tabla de homologación CUPS → SOAT. Una cirugía "
                "no tiene un solo código: se liquida por su grupo quirúrgico, sumando cirujano, "
                "anestesiólogo, ayudantía, derechos de sala y materiales."
            ),
            "ejemplo": None,
            "fuente": "Anexo Técnico 1 del Decreto 780 de 2016, numerales 47, 48 y 54",
        },
        {
            "n": 2,
            "titulo": "Tome la tarifa en UVB",
            "texto": "La trae la circular del año en que se prestó el servicio, código por código.",
            "ejemplo": ejemplo_uvb,
            "fuente": f"Circular 047, pág. {ejemplo['pagina_2026']}; Circular 025, pág. {v25['pagina'] or '—'}",
        },
        {
            "n": 3,
            "titulo": "Use la UVB del año en que se prestó el servicio",
            "texto": "No la del año en que se factura ni la del año en que se glosa.",
            "ejemplo": "UVB " + "; ".join(uvb_por_anio) + "." if uvb_por_anio else None,
            "fuente": "Circular 047, pág. 3; " + "; ".join(FUENTE_UVB_POR_VIGENCIA.values()),
        },
        {
            "n": 4,
            "titulo": "Multiplique y ajuste a la centena más próxima",
            "texto": (
                "Si el contrato pacta un porcentaje sobre el SOAT, se aplica sobre la cifra ya "
                "ajustada a la centena, y el resultado vuelve a la centena. En 2025, si la "
                "Circular 025 imprime otro valor en pesos, se usa el impreso, y el porcentaje "
                "se le aplica a ese valor (decisión del auditor del 27-10-2026)."
            ),
            "ejemplo": ejemplo_cuenta,
            "fuente": (
                "Anexo Técnico 1, numeral 87; Circular 047, pág. 3; el porcentaje, regla de "
                "Yesid del 05-10-2026; el valor de 2025, decisión de Yesid del 27-10-2026"
            ),
        },
        {
            "n": 5,
            "titulo": "En un accidente de tránsito, revise el tope de la víctima",
            # 27-10-2026, revisión en contra: faltaba la excepción de las categorías con
            # tarifa diferencial, y llevaba a cobrarle a la aseguradora lo de la ADRES.
            "texto": (
                f"La aseguradora del SOAT cubre los gastos médicos hasta {tope['uvt_texto']} UVT "
                "por víctima, con la UVT del año del accidente. Si el vehículo es de una "
                "categoría con tarifa diferencial (ciclomotores, motos de hasta 200 cc, "
                "motocarros, tricimotos y cuadriciclos, autos de negocios, taxis y microbuses "
                "urbanos, buses y busetas, y vehículos de servicio público urbano o "
                f"intermunicipal), la aseguradora cubre hasta {diferencial['uvt_texto']} UVT, y "
                f"de ahí hasta {tope['uvt_texto']} UVT se le cobra a la ADRES. Si el vehículo "
                f"no está asegurado o no se identificó, se le cobra a la ADRES, hasta "
                f"{tope['uvt_texto']} UVT. Lo que pase del tope lo paga la EPS de la víctima "
                "(o la ARL si fue un accidente laboral)."
            ),
            "ejemplo": (
                f"{tope['uvt_texto']} UVT son {tope_texto}; {diferencial['uvt_texto']} UVT son "
                f"{diferencial_texto}."
                if tope_texto and diferencial_texto
                else None
            ),
            "fuente": (
                "Decreto 780 de 2016, art. 2.6.1.4.2.3 (texto del Decreto 2644 de 2022, art. 2): "
                "num. 1, inciso 1; num. 1, inciso 2; nums. 2 y 3; parágrafo 1"
            ),
        },
    ]


# La historia de la UVB antes de los años que liquida el motor. 2023 la fija la
# ley; 2024 la cita el Ministerio de Salud. No se usan para liquidar: el motor no
# tiene la tabla de esos años.
HISTORIA_UVB: tuple[tuple[int, int, str], ...] = (
    (2023, 10_000, "Ley 2294 de 2023, art. 313"),
    (
        2024,
        10_951,
        "Res. MinHacienda 3268 del 18-12-2023, citada por el Ministerio de Salud "
        "(«Cuotas moderadoras y copagos 2025», pág. 3)",
    ),
)


def _uvb_uvt() -> list[dict]:
    uvt = " y ".join(
        f"{cop(UVT_POR_VIGENCIA[a])} en {a}" for a in ANIOS_FICHA if a in UVT_POR_VIGENCIA
    )
    historia = [(a, v) for a, v, _f in HISTORIA_UVB] + [
        (a, valor_uvb_vigente(a)) for a in sorted(ANIOS_FICHA) if anio_con_uvb_propia(a)
    ]
    valores = ", ".join(f"{cop(v)} en {a}" for a, v in historia)
    return [
        {
            "texto": f"La UVT es de la DIAN: sirve para los impuestos y se reajusta cada año. Vale {uvt}.",
            "fuente": "; ".join(FUENTE_UVT[a] for a in ANIOS_FICHA if a in FUENTE_UVT),
            "estado": "verificado",
        },
        {
            "texto": (
                "La UVB la creó el Plan Nacional de Desarrollo para dejar de calcular tarifas, "
                "multas y cobros del Estado en salarios mínimos o en UVT. Se reajusta con el IPC "
                "sin alimentos ni regulados, el Ministerio de Hacienda publica su valor antes del "
                f"1 de enero, y rige desde el 1 de enero de 2024. Valió {valores}."
            ),
            "fuente": "Ley 2294 de 2023, arts. 313 y 372; "
            + "; ".join(
                [f for _a, _v, f in HISTORIA_UVB[1:]] + list(FUENTE_UVB_POR_VIGENCIA.values())
            ),
            "estado": "verificado",
        },
        {
            "texto": (
                "Las tarifas del Manual estaban en salarios mínimos; el Decreto 2644 de 2022 las "
                "pasó a UVT desde 2023; la Circular 025 de 2024 las expresó en UVB para 2025 y "
                "la Circular 047 de 2025 las indexó en UVB a partir de 2026. Con qué acto se "
                "liquidó 2024 no se verificó."
            ),
            "fuente": "Decreto 2644 de 2022; Circular 025, pág. 3; Circular 047, pág. 2",
            "estado": "verificado",
        },
        {
            "texto": (
                "Por eso hay dos cuentas distintas: la tarifa se calcula con la UVB del año en "
                "que se prestó el servicio, y el tope de la víctima se mide con la UVT del año "
                "del accidente, porque el decreto de los topes está escrito en UVT."
            ),
            "fuente": "Circular 047, pág. 3; Decreto 780 de 2016, art. 2.6.1.4.2.3",
            "estado": "verificado",
        },
    ]


def _errores(ejemplo: dict) -> list[dict]:
    v26 = next(v for v in ejemplo["valores"] if v["anio"] == 2026)
    v25 = next(v for v in ejemplo["valores"] if v["anio"] == 2025)
    cambio = None
    if v26["uvb_texto"] and v25["uvb_texto"]:
        cambio = (
            f"La {ejemplo['rotulo'].lower()} {ejemplo['codigo']} pasó de {v25['uvb_texto']} UVB "
            f"en 2025 a {v26['uvb_texto']} UVB en 2026."
        )
    cambian = meta_soat_2025().get("cambian_de_uvb_frente_a_2026")
    errores = [
        {
            "titulo": "Usar la UVB del año en que se factura o se glosa",
            "texto": "Va la UVB del año en que se prestó el servicio.",
            "fuente": "Circular 047, pág. 3",
        },
        {
            "titulo": "Liquidar un servicio de 2025 con la tabla de 2026, o al revés",
            "texto": (
                (
                    f"{_n(cambian)} códigos cambiaron de UVB de una circular a otra (casi todos en 0,01). "
                    if cambian
                    else ""
                )
                + (cambio or "")
            ).strip()
            or "Algunos códigos cambiaron de UVB de una circular a otra.",
            "fuente": "Circular 025 de 2024 y Circular 047 de 2025",
        },
        {
            "titulo": "Aplicar el porcentaje del contrato sobre el producto sin ajustar",
            "texto": (
                "Primero la tarifa a la centena, después el porcentaje, y otra vez a la "
                "centena." + _ejemplo_porcentaje()
            ),
            "fuente": "Regla de Yesid del 05-10-2026",
        },
        {
            "titulo": "En 2026, sumar las líneas de la cirugía en vez de sumar sus UVB",
            "texto": "En 2026 el total sale de la suma de las UVB del grupo, a la centena."
            + _ejemplo_lineas()
            + " En 2025 es al revés: el total es la suma de lo que imprime la Circular 025 "
            "para cada componente, con el porcentaje del contrato aplicado a cada línea, y "
            "cuadra peso a peso con las líneas (decisión del auditor del 27-10-2026)."
            + _ejemplo_lineas_2025(),
            "fuente": (
                "Anexo Técnico 1, numeral 87; regla de Yesid del 05-10-2026; para 2025, "
                "decisión de Yesid del 27-10-2026"
            ),
        },
        {
            "titulo": "Cobrar recargo nocturno, dominical o festivo",
            "texto": "El Manual no reconoce valores adicionales por la hora ni por el día.",
            "fuente": "Anexo Técnico 1, numeral 84",
        },
        {
            "titulo": "Aplicar el incremento regional del 25 % o del 15 %",
            "texto": (
                "Solo vale en los departamentos que nombra el numeral 85 (Amazonas, Arauca, "
                "Casanare, Caquetá, Chocó, Guajira, Guainía, Guaviare, Meta, Putumayo, San "
                "Andrés y Providencia, Sucre, Vaupés, Vichada y la región de Urabá). Santander "
                "no está en la lista."
            ),
            "fuente": "Anexo Técnico 1, numeral 85",
        },
        {
            "titulo": "Cobrar ayudantía quirúrgica en los grupos 02 a 05",
            "texto": (
                "La tabla de ayudantía empieza en el grupo 06 (códigos 39117 a 39128), y solo "
                "se paga cuando la cirugía requiere ese recurso."
            ),
            "fuente": "Anexo Técnico 1, tabla 47.1.4; Circular 047, pág. 43",
        },
        {
            "titulo": "Liquidar una cirugía bilateral o varias en el mismo acto como si fuera una",
            "texto": (
                "El Manual reconoce porcentajes adicionales distintos para cada componente "
                "(honorarios 75 % en las bilaterales; derechos de sala 50 %; materiales 75 %). "
                "Este liquidador no hace esas cuentas."
            ),
            "fuente": "Anexo Técnico 1, numerales 48.2, 54.5 y 69 a 72",
        },
        {
            "titulo": "Medir el tope de la víctima en UVB",
            "texto": (
                "El texto vigente del decreto pone el tope en UVT, con la UVT del año del "
                "accidente (ver «Topes de cobertura»)."
            ),
            "fuente": "Decreto 780 de 2016, art. 2.6.1.4.2.3",
        },
        {
            "titulo": "Llamar «pactada» la tarifa del hospital cuando ningún contrato cubre el servicio",
            "texto": "En ese caso es la tarifa institucional del HUS, como referencia.",
            "fuente": "Decisión MG-06 de Yesid",
        },
        {
            "titulo": "Aplicarle el porcentaje SOAT del contrato a una tarifa propia del HUS",
            "texto": "Las tarifas propias son un valor fijo en pesos.",
            "fuente": _FUENTE_PROPIAS_SIN_PORCENTAJE,
        },
    ]
    return errores


def _ejemplo_porcentaje() -> str:
    """471102 con −5 %: la cuenta de la regla y la del producto sin ajustar."""
    liq = liquidar_cirugia("471102", pct=_PCT_EJEMPLO)
    if not liq or not liq.get("total_pesos"):
        return ""
    suma = sum(ln["uvb"] for ln in liq["lineas"] if ln["disponible"])
    mal = calcular_valor_pesos(suma * (100 + _PCT_EJEMPLO) / 100, 2026)
    if mal == liq["total_pesos"]:
        return ""
    return (
        f" Con la apendicectomía 471102 a −5 % da {cop(liq['total_pesos'])}; con el "
        f"porcentaje sobre el producto sin ajustar saldría {cop(mal)}."
    )


def _ejemplo_lineas() -> str:
    liq = liquidar_cirugia("471102", pct=_PCT_EJEMPLO)
    if not liq or not liq.get("total_pesos"):
        return ""
    lineas = sum(ln["valor_pesos"] for ln in liq["lineas"] if ln["disponible"])
    if lineas == liq["total_pesos"]:
        return ""
    return (
        f" Con la apendicectomía 471102 a −5 %, las líneas suman {cop(lineas)} y el total "
        f"es {cop(liq['total_pesos'])}."
    )


def _ejemplo_lineas_2025() -> str:
    """471102 (grupo 07) en 2025, al 0 %: las líneas impresas y su suma."""
    if not tabla_cargada(2025):
        return ""
    liq = liquidar_cirugia("471102", pct=0, anio=2025)
    if not liq or not liq.get("total_pesos"):
        return ""
    lineas = [ln["valor_pesos"] for ln in liq["lineas"] if ln["disponible"]]
    return (
        f" Con la apendicectomía 471102 de 2025 al 0 %: {' + '.join(cop(v) for v in lineas)}"
        f" = {cop(liq['total_pesos'])}."
    )


@lru_cache(maxsize=1)
def _conteo_homologacion() -> tuple[int, int]:
    from app.services.cups_soat_service import _cargar, sin_homologacion_directa

    cups = list((_cargar().get("cups_a_soat") or {}).keys())
    return len(cups), sum(1 for c in cups if sin_homologacion_directa(c))


def _conteos() -> dict:
    soat_2026 = tarifas_soat_2026_completas()
    propias = tarifas_propias_hus_completas()
    homologados, sin_homol = _conteo_homologacion()
    niveles = (_meta_propias().get("res_283_2026") or {}).get("por_niveles_excluidos") or {}
    # 27-10-2026, revisión en contra: «2.594 más 84» contaba dos veces 63 tarifas. De
    # las 84 con factor SMDLV, 63 ya están en el catálogo completo (por su código o por
    # su código IPS: el mismo duplicado que la búsqueda quita, «996101 = 996101H»).
    claves = {c.upper() for c in propias} | {
        str(f.get("codigo_ips") or "").upper() for f in propias.values()
    }
    claves.discard("")
    en_el_catalogo = sum(1 for c in TARIFAS_PROPIAS_HUS if c.upper() in claves)
    return {
        "soat_2026": len(soat_2026),
        "soat_2026_integrales": sum(1 for c in soat_2026 if es_atencion_integral(c)),
        "soat_2025": len(tarifas_soat_2025()),
        "cups_homologados": homologados,
        "cups_sin_homologacion": sin_homol,
        "propias_hus": len(propias),
        "propias_por_tipo": dict(
            collections.Counter(str(f.get("tipo") or "PROPIA") for f in propias.values())
        ),
        "propias_factor_smdlv": len(TARIFAS_PROPIAS_HUS),
        "propias_factor_smdlv_en_el_catalogo": en_el_catalogo,
        "propias_distintas": len(propias) + len(TARIFAS_PROPIAS_HUS) - en_el_catalogo,
        "propias_por_niveles_excluidas": len(niveles),
    }


def _incluye(conteos: dict) -> tuple[list[dict], list[dict]]:
    meta26 = meta_soat_2026().get("correcciones") or {}
    meta25 = meta_soat_2025()
    incluye = [
        {
            "texto": (
                f"Las tarifas SOAT 2026 en UVB de la Circular 047 de 2025: {_n(conteos['soat_2026'])} "
                f"códigos cargados, de ellos {_n(conteos['soat_2026_integrales'])} paquetes de "
                "atención integral (otra modalidad, distinta del pago por grupo)."
            ),
            "fuente": "Circular 047 de 2025, cotejada el 27-10-2026",
            "estado": "verificado",
        },
        {
            "texto": (
                f"Las tarifas SOAT 2025 en UVB de la Circular 025 de 2024: {_n(conteos['soat_2025'])} "
                "códigos, con el valor en pesos que imprime la Circular, que es el que se usa "
                "(decisión del auditor del 27-10-2026); la cuenta con la UVB va al lado. Entre "
                "ellos, el renglón que la Circular imprime con el código «24,2» (Uretrografía "
                "retrógrada), cargado como 21403 por decisión del auditor del 27-10-2026. La "
                "descripción que se muestra es la de la Circular 047, salvo en "
                f"{_n(meta25.get('descripciones_de_la_circular_025') or 0)} códigos en que la "
                "047 la trae mal y se usa la de la Circular 025."
                if conteos["soat_2025"]
                else "Las tarifas SOAT 2025: no están cargadas en este equipo."
            ),
            "fuente": "Circular 025 de 2024, cotejada el 27-10-2026",
            "estado": "verificado"
            if conteos["soat_2025"] and tabla_cargada(2025)
            else "no_verificado",
        },
        {
            "texto": (
                "Las cirugías por grupo quirúrgico (02 a 13 y especiales 20 a 23): cirujano, "
                "anestesiólogo, ayudantía (desde el grupo 06), derechos de sala y materiales "
                "(sin código en los grupos 20 a 23)."
            ),
            "fuente": "Anexo Técnico 1, numerales 47, 48 y 54; Circular 047, págs. 41 a 44",
            "estado": "verificado",
        },
        {
            "texto": (
                f"El puente CUPS → SOAT: {_n(conteos['cups_homologados'])} CUPS, de ellos "
                f"{_n(conteos['cups_sin_homologacion'])} sin homologación directa en el Manual."
            ),
            "fuente": "Tabla de homologación CUPS → SOAT cargada en el motor",
            "estado": "cargado",
        },
        {
            "texto": (
                f"Las tarifas propias del HUS: {_n(conteos['propias_distintas'])} distintas. Son "
                f"{_n(conteos['propias_hus'])} códigos de las Resoluciones 054, 124 y 283 de "
                f"2026 y otros {_n(conteos['propias_factor_smdlv'] - conteos['propias_factor_smdlv_en_el_catalogo'])} "
                f"de la lista de {_n(conteos['propias_factor_smdlv'])} con factor SMDLV (las otras "
                f"{_n(conteos['propias_factor_smdlv_en_el_catalogo'])} de esa lista ya están entre "
                "las primeras). Son un valor fijo en pesos y no llevan el porcentaje SOAT."
            ),
            "fuente": "Resoluciones 054, 124 y 283 de 2026 del HUS",
            "estado": "cargado",
        },
        {
            "texto": "La tarifa pactada de cada contrato cargado en el motor (tabla de tarifas contratadas).",
            "fuente": (
                "La tabla de tarifas contratadas que se carga por Excel. Falta que el auditor "
                "decida cuál manda si la malla o el contrato confirmado dicen otra cosa."
            ),
            "estado": "cargado",
        },
    ]
    no_incluye = [
        {
            "texto": "Los manuales ISS.",
            "fuente": "Decisión de Yesid del 27-10-2026: «No, solo SOAT y propias»",
            "estado": "verificado",
        },
        {
            "texto": "Las cuentas de las cirugías bilaterales o múltiples.",
            "fuente": "Anexo Técnico 1, numerales 48.2, 54.5 y 69 a 72",
            "estado": "verificado",
        },
    ]
    for num in meta26.get("numerales_sin_codigo") or []:
        no_incluye.append(
            {
                "texto": (
                    f"El numeral {num['numeral']} del Anexo, que la Circular 047 indexa sin código "
                    f"({numero(num['uvb'])} UVB"
                    + (f", o {num['porcentaje']} % adicional" if num.get("porcentaje") else "")
                    + "): el liquidador no lo suma solo."
                ),
                "fuente": f"Circular 047, pág. {num['pagina']}",
                "estado": "verificado",
            }
        )
    for nota in meta26.get("notas_de_la_tabla") or []:
        no_incluye.append(
            {
                "texto": f"La nota de la tabla después del {nota['despues_de']}: «{nota['texto']}»",
                "fuente": f"Circular 047, pág. {nota['pagina']}",
                "estado": "verificado",
            }
        )
    for fila in meta26.get("no_se_cargan") or []:
        no_incluye.append(
            {
                "texto": f"El renglón «{fila['descripcion']}» ({fila['codigo_en_pdf']}): {fila['motivo']}",
                "fuente": f"Circular 047, pág. {fila['pagina']}",
                "estado": "verificado",
            }
        )
    for fila in meta25.get("no_legibles") or []:
        no_incluye.append(
            {
                "texto": f"En 2025, el renglón «{fila['descripcion']}» ({fila['codigo_en_pdf']}): {fila['motivo']}",
                "fuente": f"Circular 025, pág. {fila['pagina']}",
                "estado": "verificado",
            }
        )
    for fila in meta25.get("uvb_ilegibles") or []:
        no_incluye.append(
            {
                "texto": (
                    f"En 2025, la UVB del {fila['codigo']} «{fila['descripcion']}»: "
                    f"{fila['motivo'][:1].lower()}{fila['motivo'][1:]} Va con el valor que "
                    f"imprime la Circular, {cop(fila['valor_circular'])}, que es el que se usa."
                ),
                "fuente": f"Circular 025, pág. {fila['pagina']}; decisión del auditor del 27-10-2026",
                "estado": "verificado",
            }
        )
    if conteos["propias_por_niveles_excluidas"]:
        no_incluye.append(
            {
                "texto": (
                    f"{conteos['propias_por_niveles_excluidas']} tarifas propias que la Res. 283 "
                    "de 2026 publica por niveles sin decir cuál aplica."
                ),
                "fuente": "Resolución 283 de 2026 del HUS",
                "estado": "verificado",
            }
        )
    no_incluye.append(
        {
            "texto": "Las tarifas propias del HUS de 2025: no está cargada la resolución de ese año.",
            "fuente": "El motor no tiene la resolución de tarifas del HUS ni el SMDLV de 2025",
            "estado": "verificado",
        }
    )
    return incluye, no_incluye


def _preguntas(conteos: dict) -> list[dict]:
    difiere = meta_soat_2025().get("valor_impreso_distinto_de_la_formula")
    preguntas = [
        {
            "pregunta": "¿Qué UVB uso si el servicio fue en diciembre de 2025 y la factura salió en enero de 2026?",
            "respuesta": (
                "La del año en que se prestó el servicio: la de 2025, con la tabla de la "
                "Circular 025 de 2024. Escoja 2025 en «Año en que se prestó el servicio»."
            ),
            "fuente": "Circular 047, pág. 3; Circular 025, pág. 1",
        },
        {
            "pregunta": "Si tengo contrato con la EPS, ¿aplico igual el SOAT?",
            "respuesta": (
                "No. Manda la tarifa acordada en el contrato, y el Manual sirve de referencia. "
                "El Manual solo es obligatorio en los accidentes de tránsito, los desastres "
                "naturales, los atentados terroristas y demás eventos catastróficos, y en la "
                "atención inicial de urgencias cuando no hay acuerdo entre las partes."
            ),
            "fuente": "Decreto 780 de 2016, art. 2.5.3.6.1 y su parágrafo; Circular 047, pág. 3",
        },
        {
            "pregunta": "¿Y si ningún contrato cubre el servicio?",
            "respuesta": (
                "Se usa la tarifa institucional del HUS como referencia, nunca como «pactada», "
                "y el Manual SOAT rige supletoriamente."
            ),
            "fuente": "Decisión MG-06 de Yesid",
        },
        {
            "pregunta": "¿Las tarifas propias del HUS llevan el porcentaje del contrato?",
            "respuesta": "No. Son un valor fijo en pesos.",
            "fuente": _FUENTE_PROPIAS_SIN_PORCENTAJE,
        },
        {
            "pregunta": "¿Por qué la suma de las líneas de la cirugía no da el total?",
            "respuesta": (
                "En 2026, porque cada línea va a la centena por separado y el total sale de la "
                "suma de las UVB, a la centena: pueden diferir en algunos cientos de pesos. El "
                "total es el que va. En 2025 sí da: el total es la suma de lo que imprime la "
                "Circular 025 para cada componente, con el porcentaje del contrato en cada "
                "línea (decisión del auditor del 27-10-2026)."
            ),
            "fuente": (
                "Anexo Técnico 1, numeral 87; regla de Yesid del 05-10-2026; para 2025, "
                "decisión de Yesid del 27-10-2026"
            ),
        },
        {
            "pregunta": "¿Qué pasa si el procedimiento no aparece en el Manual?",
            "respuesta": (
                "Se reconoce por la tarifa que tenga definida la institución, previa "
                "comprobación del médico tratante de que no está en el Anexo ni siquiera con "
                "otro nombre. Si tiene el factor del documento, use la liquidación manual."
            ),
            "fuente": "Anexo Técnico 1, numeral 86",
        },
        {
            "pregunta": "¿Se cobra más de noche, en domingo o en festivo?",
            "respuesta": "No. El Manual no reconoce valores adicionales por eso.",
            "fuente": "Anexo Técnico 1, numeral 84",
        },
        {
            "pregunta": "¿Por qué el SMDLV dice «aproximado»?",
            "respuesta": (
                "Porque el motor lo sacó de los ejemplos de la Res. 124 de 2026 del HUS y no de "
                "una resolución que lo fije. Las tarifas propias se muestran con su valor "
                "oficial en pesos."
            ),
            "fuente": (
                "Ejemplos de la Res. 124 de 2026 del HUS; falta que el auditor confirme cuál "
                "salario mínimo usa el hospital"
            ),
        },
    ]
    if difiere:
        preguntas.append(
            {
                "pregunta": "¿Por qué el valor de 2025 no siempre da la UVB por $11.552?",
                "respuesta": (
                    f"Porque la Circular 025 imprime el valor en pesos ya calculado, y en {_n(difiere)} "
                    f"códigos difiere $100 de la cuenta. {USA_EL_VALOR_IMPRESO_2025}, y la cuenta "
                    "con la UVB va al lado. Si el contrato pacta un porcentaje, se le aplica al "
                    "valor impreso."
                ),
                "fuente": (
                    "Circular 025 de 2024, cotejada el 27-10-2026; decisión de Yesid del 27-10-2026"
                ),
            }
        )
    return preguntas


def _pendientes() -> list[dict]:
    # 27-10-2026: el valor de 2025 y el renglón «24,2» ya los decidió Yesid: no son
    # pendientes.
    return [
        {
            "texto": (
                "La lista de «Tarifas más consultadas» la propuso el motor, sin decisión del "
                "auditor, y se puede cambiar. Las habitaciones son las de tercer nivel de la "
                "Circular; el nivel con que se factura el HUS no se verificó aquí."
            ),
            "fuente": "Propuesta del 27-10-2026, sin decisión del auditor",
            "estado": "no_verificado",
        },
    ]


def armar_ficha(hoy: date | None = None) -> dict:
    """Todo lo que la pantalla del liquidador muestra, con su fuente y su estado."""
    hoy = hoy or date.today()
    anios = _anios()
    ejemplo = _ejemplo()
    topes = _topes()
    conteos = _conteos()
    incluye, no_incluye = _incluye(conteos)
    fuentes = [dict(f, verificado_el=VERIFICADO_EL) for f in FUENTES]
    verificadas = [f["nombre"] for f in fuentes if f["estado"] == "verificado"]
    return {
        "generado_el": _fecha(hoy),
        "verificado_el": VERIFICADO_EL,
        "anio_por_defecto": ANIOS_FICHA[0],
        "anios": anios,
        "entrada": {
            "parrafos": [
                {
                    "texto": (
                        "Las tarifas SOAT salen del Manual Tarifario, que es el Anexo Técnico 1 "
                        "del Decreto 780 de 2016. Para los servicios prestados en 2026 están en "
                        "UVB por la Circular Externa 047 de 2025 del Ministerio de Salud, y para "
                        "los de 2025, por la Circular Externa 025 de 2024."
                    ),
                    "fuente": "Circular 047, págs. 2 y 3; Circular 025, pág. 1",
                    "estado": "verificado",
                },
                {
                    "texto": (
                        "Para pasarlas a pesos se multiplica la tarifa en UVB por la UVB del año "
                        "en que se prestó el servicio, y el resultado se ajusta a la centena más "
                        "próxima."
                    ),
                    "fuente": "Circular 047, pág. 3; Anexo Técnico 1, numeral 87",
                    "estado": "verificado",
                },
                {
                    "texto": (
                        "La Circular 025 imprime además el valor en pesos de cada código de "
                        "2025, y en algunos difiere $100 de esa cuenta. "
                        f"{USA_EL_VALOR_IMPRESO_2025}, y la cuenta con la UVB va al lado."
                    ),
                    "fuente": "Circular 025 de 2024; decisión de Yesid del 27-10-2026",
                    "estado": "verificado",
                },
            ],
            "aviso_contrato": {
                "texto": (
                    "Si su contrato fija otra tarifa, prima lo pactado, salvo donde el Manual es "
                    "obligatorio: accidentes de tránsito, desastres naturales, atentados "
                    "terroristas y demás eventos catastróficos, y la atención inicial de "
                    "urgencias cuando no hay acuerdo entre las partes. Si ningún contrato cubre "
                    "el servicio, la tarifa propia del HUS va como referencia, nunca como "
                    "«pactada»."
                ),
                "fuente": "Decreto 780 de 2016, art. 2.5.3.6.1 y su parágrafo; decisión MG-06",
                "estado": "verificado",
            },
            "verificacion": (
                f"Valores verificados el {VERIFICADO_EL} contra: " + "; ".join(verificadas) + "."
            ),
        },
        "datos_clave": _datos_clave(anios, ejemplo, topes),
        "ejemplo": ejemplo,
        "pasos": _pasos(ejemplo, topes),
        "frecuentes": _frecuentes(),
        "grupos_quirurgicos": grupos_quirurgicos(),
        "topes": topes,
        "uvb_uvt": _uvb_uvt(),
        "errores_frecuentes": _errores(ejemplo),
        "conteos": conteos,
        "incluye": incluye,
        "no_incluye": no_incluye,
        "preguntas": _preguntas(conteos),
        "fuentes": fuentes,
        "pendientes": _pendientes(),
    }
