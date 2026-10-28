"""La cuenta escrita de una tarifa SOAT: lo que el auditor le enseña a la EPS.

27-10-2026. Estas funciones vivían dentro del router del liquidador
(`app/api/routers/tarifa_liquidador.py`). La pantalla nueva necesita la misma
fórmula en cada línea de una cirugía por grupo y en los ejemplos de la ficha:
para no escribirla dos veces (pilar 2), se trajeron aquí tal cual. El router
las sigue llamando con sus nombres de siempre.

La cuenta es la de `app/services/uvb.py`: tarifa en UVB × UVB del año, a la
centena más próxima (numeral 87 del Anexo técnico 1 del Decreto 780 de 2016);
el porcentaje del contrato sobre esa cifra ya a la centena, y otra vez a la
centena (regla de Yesid del 05-10-2026).

27-10-2026, decisiones de Yesid (registro del auditor, P-122): en 2025 se usa el
valor que imprime la Circular 025 de 2024 y la cuenta con la UVB va al lado; con un
porcentaje del contrato, el % se aplica al valor impreso con la misma regla del
05-10 (`liquidacion_impresa_2025`).
"""

from __future__ import annotations

from app.services.tarifas_oficiales import pactado_soat
from app.services.uvb import calcular_soat_con_factor, calcular_valor_pesos, valor_uvb_vigente


def cop(valor: float) -> str:
    """$99.907,5 — en formato colombiano, con los decimales que tenga."""
    entero = int(valor)
    decimales = f"{abs(valor) - abs(entero):.4f}"[2:].rstrip("0")
    texto = "$" + f"{entero:,}".replace(",", ".")
    return f"{texto},{decimales}" if decimales else texto


def numero(valor: float) -> str:
    """8.25 → «8,25»."""
    return f"{valor:g}".replace(".", ",")


def texto_del_porcentaje(pct: float) -> str:
    """−5 → «SOAT −5 %»; 0 → «SOAT pleno»."""
    if not pct:
        return "SOAT pleno"
    signo = "+" if pct > 0 else "−"
    return f"SOAT {signo}{numero(abs(pct))} %"


def cuenta_del_porcentaje(valor_pleno: int, pct: float) -> tuple[int, str]:
    """El porcentaje del contrato sobre la tarifa plena, y la cuenta escrita.

    Es la cuenta de `uvb.aplicar_porcentaje` (regla de Yesid del 05-10-2026):
    el porcentaje sobre la tarifa ya a la centena, y otra vez a la centena.
    """
    valor = pactado_soat(valor_pleno, pct)
    exacto = valor_pleno * (100 + pct) / 100
    return valor, (
        f"con {texto_del_porcentaje(pct)}: {cop(valor_pleno)} × {numero(100 + pct)} % = "
        f"{cop(exacto)} → {cop(valor)}"
    )


# La frase de la decisión, en un solo sitio (la usan la ficha, el grupo y lo pactado).
USA_EL_VALOR_IMPRESO_2025 = (
    "Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del 27-10-2026)"
)
_A_LA_CENTENA = " (cada paso a la centena más próxima)"


def liquidacion_impresa_2025(
    uvb: float | None, impreso: int, pct: float = 0.0, pagina: int | None = None
) -> dict:
    """Un código de 2025 con el valor que imprime la Circular 025, y la cuenta al lado.

    - `valor_pesos`: lo impreso, y con el porcentaje del contrato (regla del 05-10).
    - `valor_formula`: la cuenta con la UVB 2025 (UVB × $11.552 a la centena, y el %
      igual); None si la UVB es ilegible (19646).
    - `difiere`: la cifra que se cobra (`valor_pesos`) no es la de la cuenta
      (`valor_formula`). 28-10-2026, revisión en contra: se medía con el valor pleno
      (416 códigos, ±$100), y con el % del contrato, a la centena, la diferencia a veces
      se va (19039 a −5 %: $56.100 las dos); el sello «Impreso distinto de la cuenta»
      salía junto a una cuenta que da lo mismo.
    - `formula`: la cuenta escrita; su última flecha da `valor_pesos`.
    - `nota`: la frase para el auditor, o None si lo impreso y la cuenta coinciden.
    """
    pag = f" (pág. {pagina})" if pagina else ""
    if pct:
        valor, cuenta_impreso = cuenta_del_porcentaje(impreso, pct)
        texto_impreso = f"Valor impreso{pag} → {cop(impreso)}; {cuenta_impreso}"
    else:
        valor = int(impreso)
        texto_impreso = f"Valor impreso{pag} → {cop(impreso)}"
    if uvb is None:
        ilegible = f"La UVB de este código no se puede leer en la Circular 025 de 2024{pag}"
        return {
            "valor_pesos": valor,
            "valor_formula": None,
            "difiere": False,
            "formula": f"{ilegible}. {USA_EL_VALOR_IMPRESO_2025}. {texto_impreso}",
            "nota": (
                f"{ilegible}. {USA_EL_VALOR_IMPRESO_2025}: {cop(impreso)}; no hay cuenta con "
                "la UVB."
            ),
        }
    cuenta = liquidacion_soat(uvb, pct, 2025)
    if int(impreso) == calcular_valor_pesos(uvb, 2025):
        return {
            "valor_pesos": valor,
            "valor_formula": cuenta["valor_pesos"],
            "difiere": False,
            "formula": cuenta["formula"],
            "nota": None,
        }
    sin_sufijo = cuenta["formula"].replace(_A_LA_CENTENA, "")
    return {
        "valor_pesos": valor,
        "valor_formula": cuenta["valor_pesos"],
        # La cifra que se muestra contra la de la cuenta, ya con el % (no el valor pleno).
        "difiere": valor != cuenta["valor_pesos"],
        "formula": (
            f"{USA_EL_VALOR_IMPRESO_2025}; la cuenta con la UVB da {cop(cuenta['valor_pesos'])} "
            f"({sin_sufijo}). {texto_impreso}"
        ),
        "nota": (
            f"La Circular 025 de 2024 imprime {cop(impreso)} para este código{pag}. "
            f"{USA_EL_VALOR_IMPRESO_2025}; la cuenta con la UVB da "
            f"{cop(cuenta['valor_pesos'])}."
        ),
    }


def liquidacion_soat(factor_uvb: float, pct: float, anio: int) -> dict:
    """Aplica fórmula SOAT con porcentaje contractual.

    27-10-2026: la fórmula escribe la cuenta que de verdad se hizo —las dos
    centenas—. La de antes, «UVB × $12.110 × (1 + -5.0/100)», rehecha a mano
    daba $100 de diferencia en 1.475 combinaciones de código y porcentaje.
    """
    valor = calcular_soat_con_factor(factor_uvb, pct, anio)
    uvb = valor_uvb_vigente(anio)
    pleno = calcular_valor_pesos(factor_uvb, anio)
    formula = f"{numero(factor_uvb)} UVB × {cop(uvb)} = {cop(factor_uvb * uvb)} → {cop(pleno)}"
    if pct:
        formula += "; " + cuenta_del_porcentaje(pleno, pct)[1]
    return {
        "modalidad": "SOAT_PCT" if pct != 0 else "SOAT_PLENO",
        "factor_uvb": float(factor_uvb),
        "uvb_vigente": uvb,
        "porcentaje_aplicado": float(pct),
        "valor_pesos": valor,
        "formula": formula + _A_LA_CENTENA,
    }
