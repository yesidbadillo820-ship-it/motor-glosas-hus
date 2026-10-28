"""Liquidador de cirugías por grupo quirúrgico — Manual SOAT 2026.

18-08-2026. El liquidador de tarifas daba el valor de un examen o una
consulta, pero no el de una cirugía. Y una cirugía no tiene "un" valor: el
Manual Tarifario la cobra por **grupo quirúrgico** (02 al 13, y especiales
20 al 23), sumando cinco cosas distintas, cada una con su propio código y su
propia tarifa:

    derechos de sala + honorarios del cirujano + ayudantía quirúrgica
    + servicios del anestesiólogo + materiales, medicamentos y gases

Eso es lo que hace la página "liquidación de cirugías SOAT" de
miscuentasmedicas. La diferencia es que aquí sale del catálogo oficial ya
cargado (Circular Externa 047 de 2025), y el grupo de cada CUPS lo sabe la
tabla de homologación — no hay que buscarlo a mano.

Se comprobó contra los valores REALES pactados con FAMISANAR (base del PC de
cartera): con la regla de Yesid del 05-10-2026 (el porcentaje sobre la tarifa
ya a la centena) la cesárea (grupo 08) da $2.072.200 y la apendicectomía (grupo
07) $1.885.300, exactos. El "UVB POR GRUPOS" del contrato ES este paquete con
el −5% aplicado. Las líneas del desglose van cada una a la centena, así que su
suma puede diferir del total en algunos cientos de pesos (el grupo 12 a −16 %
llega a $300): el total es el del contrato.

27-10-2026, 2025 (decisiones de Yesid, registro del auditor, P-122): cada línea es
el valor que imprime la Circular 025 de 2024 para ese componente, con el % del
contrato aplicado a esa línea y a la centena, como un código suelto; el total es la
suma de las líneas y cuadra peso a peso. La cuenta con la suma de las UVB va al lado
(`total_con_la_uvb`). 2026 sigue con la suma de las UVB (Circular 047).
28-10-2026: el total lleva el estado «difiere_de_la_circular» (el sello) solo si su
cifra no es la de su cuenta y algún componente difiere de la suya; si ninguno difiere,
la nota dice las dos cifras y que la diferencia sale de redondear cada línea.

Lo que este liquidador NO inventa:
  • Grupos especiales 20 al 23: la Circular no publica un código de
    materiales para ellos. Esa línea sale marcada "no tarifado en la
    Circular", nunca con un valor supuesto.
  • Grupos 02 al 05: el Manual no reconoce ayudantía quirúrgica (empieza en
    el grupo 06). Esa línea no aparece.
  • Los procedimientos con TARIFA PROPIA del HUS (p. ej. la colecistectomía)
    no se liquidan por grupo: el contrato manda pagarlos a la tarifa
    institucional, que es otra cosa y vive en las tarifas contratadas.
"""

from __future__ import annotations

from app.services.cups_soat_service import _crudos, descripcion_cups
from app.services.formula_tarifa import (
    cop,
    liquidacion_impresa_2025,
    liquidacion_soat,
    numero,
    texto_del_porcentaje,
)
from app.services.tarifas_oficiales import (
    circular_soat_del_anio,
    nota_sin_tabla_soat,
    tarifas_soat_2025,
    tarifas_soat_por_anio,
)
from app.services.uvb import calcular_soat_con_factor, valor_uvb_vigente

# Grupos quirúrgicos tal como los guarda la tabla de homologación: 2 al 13 y
# los especiales 20 al 23 (sin ceros a la izquierda, sin la "e").
_GRUPOS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "20", "21", "22", "23"]

# Las cinco series de la Circular 047/2025, verificadas código por código
# contra el texto oficial. Cada serie va en orden de grupo.
_CIRUJANO = {g: str(39000 + i) for i, g in enumerate(_GRUPOS)}  # 39000–39015
_ANESTESIOLOGO = {g: str(39100 + i) for i, g in enumerate(_GRUPOS)}  # 39100–39115
_SALA = {g: str(39204 + i) for i, g in enumerate(_GRUPOS)}  # 39204–39219
# La ayudantía quirúrgica solo existe desde el grupo 06 (39117).
_AYUDANTIA = {g: str(39117 + j) for j, g in enumerate(_GRUPOS[4:])}  # 39117–39128
# Materiales, medicamentos, oxígeno y gases: la Circular los agrupa por rangos
# y NO publica código para los grupos especiales 20 al 23.
_MATERIALES = {
    "2": "39301",
    "3": "39301",  # grupos 02-03
    "4": "39302",
    "5": "39302",
    "6": "39302",  # grupos 04-05-06
    "7": "39303",
    "8": "39303",
    "9": "39303",  # grupos 07-08-09
    "10": "39304",
    "11": "39304",
    "12": "39304",
    "13": "39304",  # grupos 10-11-12-13
}

# Orden en que se muestran las líneas del paquete.
_COMPONENTES = (
    ("Derechos de sala de cirugía", _SALA),
    ("Honorarios del cirujano/ginecoobstetra", _CIRUJANO),
    ("Ayudantía quirúrgica", _AYUDANTIA),
    ("Servicios del anestesiólogo", _ANESTESIOLOGO),
    ("Materiales, medicamentos, oxígeno y gases", _MATERIALES),
)


def _grupo_de_cirugia(cups: str | None) -> str | None:
    """Devuelve el grupo quirúrgico ('2'..'13','20'..'23') de un CUPS, o None
    si ese CUPS no es una cirugía tarifada por grupo."""
    for m in _crudos(cups):
        if str(m.get("clase") or "").strip().upper() == "GRUPO":
            grupo = str(m.get("uvb") or "").strip()
            if grupo in _CIRUJANO:
                return grupo
    return None


def es_cirugia_por_grupo(cups: str | None) -> bool:
    """True si el CUPS se liquida por grupo quirúrgico (tiene desglose)."""
    return _grupo_de_cirugia(cups) is not None


# Por qué una línea sale sin cifra (27-10-2026, verificado en la Circular 047 de
# 2025, págs. 43 y 44). Es el hecho de la Circular; si el Manual reconoce o no
# esos componentes por otra vía no se afirma aquí.
_MOTIVO_SIN_CODIGO = {
    "Ayudantía quirúrgica": (
        "La Circular no publica código de ayudantía para los grupos 02 a 05: la serie "
        "empieza en el Grupo 06 (código 39117)."
    ),
    "Materiales, medicamentos, oxígeno y gases": (
        "La Circular no publica código de materiales para los grupos especiales 20 a 23: "
        "los códigos 39301 a 39304 llegan hasta el Grupo 13."
    ),
}


def normalizar_grupo(grupo: str | int | None) -> str | None:
    """'02' → '2', 8 → '8', ' 08 ' → '8', '20' → '20'. Lo que no es un grupo → None."""
    texto = str(grupo if grupo is not None else "").strip()
    if not texto.isdigit():
        return None
    texto = str(int(texto))
    return texto if texto in _CIRUJANO else None


def _etiqueta(grupo: str) -> str:
    especial = grupo in ("20", "21", "22", "23")
    return f"Grupo {'especial ' if especial else ''}{int(grupo):02d}"


def grupos_quirurgicos() -> list[dict]:
    """Los 16 grupos, en orden, para el selector de la pantalla (sale de _GRUPOS)."""
    return [
        {"grupo": g, "etiqueta": _etiqueta(g), "especial": g in ("20", "21", "22", "23")}
        for g in _GRUPOS
    ]


def liquidar_grupo(grupo: str | int | None, pct: float = 0.0, anio: int = 2026) -> dict | None:
    """Desglosa un grupo quirúrgico por sus cinco componentes SOAT.

    27-10-2026: es el cuerpo de `liquidar_cirugia`, sin el CUPS, para que la
    pantalla liquide un grupo escogido de la lista. Usa la tabla del año de
    prestación (2025: Circular 025 de 2024; 2026: Circular 047 de 2025).
    Devuelve None si el grupo no existe. Sin la tabla del año, ningún componente
    tiene cifra y el total es None, nunca $0.
    """
    grupo = normalizar_grupo(grupo)
    if grupo is None:
        return None

    catalogo = tarifas_soat_por_anio(anio)
    sin_tabla = not catalogo
    # 2025: lo impreso por la Circular 025 manda en cada línea y en el total.
    con_lo_impreso = anio == 2025
    impresos = tarifas_soat_2025() if con_lo_impreso else {}
    lineas: list[dict] = []
    total_uvb = 0.0
    faltan: list[str] = []

    for nombre, tabla in _COMPONENTES:
        codigo = tabla.get(grupo)
        fila = catalogo.get(codigo) if codigo else None
        if fila is None:
            motivo = _MOTIVO_SIN_CODIGO.get(nombre) if codigo is None else None
            if motivo is None and sin_tabla:
                motivo = nota_sin_tabla_soat(anio)
            lineas.append(
                {
                    "concepto": nombre,
                    "codigo_soat": codigo,
                    "uvb": None,
                    "valor_pesos": None,
                    "disponible": False,
                    "motivo_no_disponible": motivo
                    or f"El código {codigo} no está en la tabla SOAT {anio} cargada.",
                    "formula": None,
                }
            )
            faltan.append(nombre)
            continue
        uvb = float(fila[0])
        total_uvb += uvb
        valor = calcular_soat_con_factor(uvb, pct, anio)
        linea = {
            "concepto": nombre,
            "codigo_soat": codigo,
            "uvb": uvb,
            "valor_pesos": valor,
            "valor_formula": valor,
            "disponible": True,
            "motivo_no_disponible": None,
            "formula": liquidacion_soat(uvb, pct, anio)["formula"],
        }
        if con_lo_impreso:
            # 27-10-2026: la línea es lo que imprime la Circular 025 para ese código,
            # con el % del contrato a la centena; la cuenta con la UVB va al lado.
            impreso = int(fila[1])
            pagina = (impresos.get(codigo) or {}).get("pagina")
            liq = liquidacion_impresa_2025(uvb, impreso, pct, pagina)
            linea.update(
                valor_pesos=liq["valor_pesos"],
                valor_formula=liq["valor_formula"],
                valor_circular=impreso,
                valor_circular_con_porcentaje=liq["valor_pesos"],
                difiere_de_la_circular=liq["difiere"],
                pagina=pagina,
                formula=liq["formula"],
            )
        lineas.append(linea)

    suma_uvb = total_uvb
    es_especial = grupo in ("20", "21", "22", "23")
    disponibles = [ln for ln in lineas if ln["disponible"]]
    hay_componentes = bool(disponibles)
    circular = circular_soat_del_anio(anio)
    # 27-10-2026, revisión en contra: sin ningún componente el total salía en $0
    # (la suma de nada) y la pantalla lo pintaba «$0». Sin cifra, es None.
    total_con_la_uvb = calcular_soat_con_factor(suma_uvb, pct, anio) if hay_componentes else None
    if con_lo_impreso and hay_componentes:
        # 27-10-2026: el total de 2025 es la suma de las líneas impresas (con su %).
        total_pesos = sum(ln["valor_pesos"] for ln in disponibles)
    else:
        total_pesos = total_con_la_uvb
    total_uvb = round(total_uvb, 2) if hay_componentes else None
    # 28-10-2026, revisión en contra: el total llevaba el sello «Impreso distinto de la
    # cuenta» si cualquier componente difería, aunque el total y su cuenta dieran lo
    # mismo (grupo 03 de 2025 al 0 %: $625.000 las dos). Y la segunda revisión: con solo
    # mirar el total, salía en grupos en que ningún componente difiere de su cuenta (grupo
    # 04 al 0 %: $840.000 y la cuenta $840.100, por redondear cada línea a la centena).
    # El sello es del impreso de la Circular: el total lo lleva solo si su cifra no es la
    # de su cuenta Y algún componente difiere de la suya. Si no, la nota da las dos cifras.
    alguna_linea_difiere = any(ln.get("difiere_de_la_circular") for ln in disponibles)
    total_distinto = hay_componentes and total_pesos != total_con_la_uvb
    difiere = total_distinto and alguna_linea_difiere
    uvb_anio = valor_uvb_vigente(anio)
    if sin_tabla:
        estado = "no_verificado"
    elif not hay_componentes:
        estado = "sin_codigo"
    elif difiere:
        estado = "difiere_de_la_circular"
    else:
        estado = "verificado"

    if con_lo_impreso:
        nota = (
            "El valor total es la suma de lo que imprime la Circular 025 de 2024 para cada "
            f"componente del grupo quirúrgico {grupo} del {circular['manual']} (decisión del "
            "auditor del 27-10-2026): cuadra peso a peso con las líneas. "
        )
        if alguna_linea_difiere:
            nota += (
                "Algún componente trae impreso un valor distinto de la cuenta con la UVB: se "
                "usó el valor impreso, y la cuenta con la suma de las UVB va al lado. "
            )
        elif total_distinto:
            # Ningún componente difiere: la diferencia sale de redondear cada línea.
            con_pct = f", con {texto_del_porcentaje(pct)}," if pct else ""
            nota += (
                "La suma de las líneas, cada una redondeada a la centena, da "
                f"{cop(total_pesos)}; las UVB sumadas por {cop(uvb_anio)}{con_pct} dan "
                f"{cop(total_con_la_uvb)}. "
            )
    else:
        # 27-10-2026: decía «es la suma de los cinco componentes», y las líneas (cada
        # una a la centena) no suman el total: 471102 con −5 % da $1.885.500 en las
        # líneas y $1.885.300 de total, que es el del contrato. La diferencia no tiene
        # una cota fija: el grupo 12 con −16 % llega a $300 (revisión del 27-10-2026).
        nota = (
            "El valor total sale de la suma de las UVB de los componentes del grupo "
            f"quirúrgico {grupo} del {circular['norma']}. "
            "Cada línea del desglose va a la centena por separado, por eso la suma de "
            "las líneas puede diferir del total en algunos cientos de pesos. "
        )
    if not hay_componentes:
        nota = nota_sin_tabla_soat(anio) + " " if sin_tabla else ""
        nota += "Ningún componente del grupo tiene tarifa: no hay total. "
    if es_especial:
        nota += (
            "Para los grupos especiales (20 al 23) el Manual no publica código "
            "de materiales: esa línea queda por fuera y debe soportarse aparte. "
        )
    if pct and hay_componentes:
        signo = "más" if pct > 0 else "menos"
        if con_lo_impreso:
            nota += (
                f"A cada línea se le aplicó el ajuste contractual de {signo} {abs(pct):g} % "
                "sobre el valor impreso, a la centena, como a un código suelto."
            )
        else:
            nota += (
                f"Se aplicó el ajuste contractual de {signo} {abs(pct):g} % sobre la tarifa "
                "en pesos, y otra vez a la centena."
            )

    formula_total = None
    if hay_componentes:
        cuenta_uvb = (
            " + ".join(numero(ln["uvb"]) for ln in disponibles)
            + f" = {numero(total_uvb)} UVB; "
            + liquidacion_soat(suma_uvb, pct, anio)["formula"]
        )
        if con_lo_impreso:
            con_pct = f", cada línea con {texto_del_porcentaje(pct)}" if pct else ""
            formula_total = (
                " + ".join(cop(ln["valor_pesos"]) for ln in disponibles)
                + f" = {cop(total_pesos)}: la suma de lo impreso en la Circular 025 de 2024"
                f"{con_pct}. La cuenta con las UVB: {cuenta_uvb}"
            )
        else:
            formula_total = cuenta_uvb
    rotulo = "suma de lo impreso para cada componente" if con_lo_impreso else "suma de las UVB"
    return {
        "grupo": grupo,
        "etiqueta": _etiqueta(grupo),
        "grupo_especial": es_especial,
        "porcentaje_aplicado": pct,
        "anio": anio,
        # 27-10-2026: el nombre de la circular, no la clave interna «CIRCULAR_025_2024».
        "norma": circular["norma"],
        "uvb_vigente": uvb_anio,
        "lineas": lineas,
        "total_uvb": total_uvb,
        "total_pesos": total_pesos,
        "total_con_la_uvb": total_con_la_uvb,
        "estado": estado,
        "total_rotulo": (
            f"Total sin materiales ({rotulo} del grupo)"
            if es_especial
            else f"Total ({rotulo} del grupo)"
        ),
        "formula_total": formula_total,
        "componentes_faltantes": faltan,
        "nota": nota,
        "uvb_vigente_texto": cop(uvb_anio),
    }


def liquidar_cirugia(cups: str | None, pct: float = 0.0, anio: int = 2026) -> dict | None:
    """Desglosa el valor de una cirugía por sus cinco componentes SOAT.

    `pct` es el ajuste contractual sobre la UVB (FAMISANAR −5%, Policía −8%…).
    Devuelve None si el CUPS no es una cirugía por grupo.

    Cada componente trae su código SOAT, su tarifa en UVB y su valor en pesos
    ya con el ajuste. Los componentes que el Manual no reconoce para ese grupo
    salen con `disponible=False` y valor None — nunca con una cifra supuesta.
    27-10-2026: el desglose lo hace `liquidar_grupo`; aquí solo se le pone el CUPS.
    """
    grupo = _grupo_de_cirugia(cups)
    if grupo is None:
        return None
    base = liquidar_grupo(grupo, pct, anio)
    return {"cups": str(cups).strip(), "descripcion_cups": descripcion_cups(cups), **base}
