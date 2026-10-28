"""Convierte la Circular Externa 025 de 2024 (tarifas SOAT 2025 en UVB) a JSON comprimido.

Genera ``app/data/soat_uvb_2025.json.gz``: la tarifa en UVB de cada código del
Manual Tarifario SOAT para los servicios prestados en 2025, con el valor en
pesos que imprime la propia Circular.

Uso (primero el de 2026, porque este lo usa para comprobar):
    python tools/generar_soat_uvb_2026_json.py "ruta\\Circular_Externa_047_2025.pdf"
    python tools/generar_soat_uvb_2025_json.py "ruta\\Circular_Externa_025_2024.pdf"

Fuente: MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL, Circular Externa 0025 del 31
de diciembre de 2024 — «Tarifas del Manual de Régimen Tarifario SOAT que
regirán durante la vigencia 2025». 38 páginas; la tabla va de la página 3 a la
38. Se bajó el 27-10-2026 de dos direcciones de minsalud.gov.co (las dos copias
dan el mismo texto página por página):
    https://www.minsalud.gov.co/Normatividad_Nuevo/Circular%20Externa%20No.%2025%20de%202024.pdf
    https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/DIJ/circular-externa-0025-de-2024.pdf

Cómo se lee. Igual que la de 2026: por la posición de cada palabra (pdfplumber),
anclado en el código. Con dos diferencias medidas sobre este PDF:
  1. Trae CUATRO columnas: código, descripción, UVB y «VALOR $ 2025».
  2. Cuando la descripción ocupa varias líneas, la UVB y los pesos quedan en la
     ÚLTIMA línea de la casilla, no a la altura del código. Por eso cada par
     (UVB, pesos) se le pega al último código que está por encima de él.

Cómo se comprueba cada código (campo «comprobacion»):
  - «formula»: UVB × $11.552, a la centena más próxima, da exactamente el valor
    que imprime la Circular;
  - «igual_2026»: la UVB es la misma de la Circular 047/2025 y el valor impreso
    queda dentro del redondeo;
  - «a_ojo»: se miró en la imagen del escaneo el 27-10-2026 (los que la capa de
    texto leyó con ruido). Solo vale para las dos copias oficiales de arriba,
    que se reconocen por su huella SHA-256;
  - «sin_comprobar»: nada de lo anterior. Si aparece alguno, el archivo no se
    da por bueno: la pantalla lo dirá «no verificado».

Lo que NO se carga, porque no tiene tarifa:
  - 23106 «Bloqueo de nervios pudendos» (pág. 20): la Circular pone «-».

Lo que se carga de una manera especial (segunda revisión del 27-10-2026):
  - el renglón «Uretrografía retrógrada» (15,90 UVB, $183.700, pág. 17), que la
    Circular imprime con «24,2» en la casilla del código, va como 21403: lo
    decidió Yesid el 27-10-2026 («21403 (Recomendado)»). Lo trae el homologador
    del hospital y el Decreto 2423 de 1996, pág. 96. Solo se carga si el renglón
    leído es el que se espera (página, UVB y pesos);
  - 19646 «Leucocitos, recuento total» (pág. 11) va SIN UVB: la casilla se ve
    «0,72» con un «1» debajo. Va con el valor que imprime la Circular, $8.300,
    que es el que se usa (decisión del auditor del 27-10-2026);
  - 8 descripciones con el texto de esta Circular, vistas en su imagen, porque
    el escaneo de la Circular 047 las leyó mal o las imprime de otra manera
    (`_DESCRIPCIONES_DE_LA_025`). Las demás descripciones las pone el motor desde
    la tabla de 2026.

Ojo con el valor en pesos. En 416 códigos el valor impreso en la Circular
difiere en ±$100 de la fórmula (39145: imprime $85.900 y la fórmula da $85.800).
El archivo guarda la UVB y el valor impreso; la cuenta la hace el motor
(`app/services/uvb.py`). Se usa el valor impreso: lo decidió Yesid el 27-10-2026
(«El que imprime la Circular»), y la cuenta va al lado.
"""

from __future__ import annotations

import collections
import gzip
import hashlib
import json
import os
import re
import sys

_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _AQUI)
sys.path.insert(0, os.path.join(_AQUI, "tools"))

from app.services.uvb import UVB_POR_VIGENCIA  # noqa: E402
from generar_soat_uvb_2026_json import _a_float  # noqa: E402

_OUT = os.path.join(_AQUI, "app", "data", "soat_uvb_2025.json.gz")
_JSON_2026 = os.path.join(_AQUI, "app", "data", "soat_uvb_2026.json.gz")

UVB_2025 = UVB_POR_VIGENCIA[2025]

# Las dos copias oficiales que se cotejaron a ojo el 27-10-2026.
_SHA256_OFICIALES = {
    "cc0317d8e8f9336b9a5ba3130debc61ee8e4396b0e369382eb4da440791c42b6": (
        "https://www.minsalud.gov.co/Normatividad_Nuevo/Circular%20Externa%20No.%2025%20de%202024.pdf"
    ),
    "d63fe2fc4779e1f87a8850cff9d6a5634eb88e06ad05c3d8ab45cd03308dc4a1": (
        "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/DIJ/"
        "circular-externa-0025-de-2024.pdf"
    ),
}

_RX_CODIGO = re.compile(r"^\d{5,6}$")
_RX_UVB = re.compile(r"^\d{1,3}(?:\.\d{3})*[,.;]\d{1,3}$")
_RX_UVB_LIMPIA = re.compile(r"^\d{1,3}(?:\.\d{3})*[,.;]\d{2,3}$")
_BASURA = " \t'\"`´■|_;:—-"
_TOL_LINEA = 4.0
_TOL_PAR_SOBRE_CODIGO = 4.0  # el par puede quedar hasta 4 pt por encima del código

# ── Lo que se miró en la imagen del escaneo el 27-10-2026 ──────────────────
# Códigos que la capa de texto leyó mal: código correcto → (lo que dice la capa
# de texto, UVB vista, pesos vistos, página).
_CODIGO_A_OJO = {
    "19595": ("49595", 6.57, 76_000, 10),  # «19595 Inhibidor de C 1 esterasa»
    "19551": ("9551", 13.62, 157_400, 10),  # «19551 Hepatitis B, antígeno de superficie»
    "20104": ("11", 37.30, 430_900, 14),  # «20104 Estudio con tinciones especiales…»
    "32116": ("3211.6", 10.57, 122_200, 26),  # «32116 Test de cromatina»
}
# UVB que la capa de texto leyó con ruido: código → (lo que dice, UVB vista).
_UVB_A_OJO = {
    "19441": ("2,87.", 2.87),
    "19630": ("1711,51", 11.51),
    "21327": ("19, 60", 19.60),
    "21510": ("38 21", 38.21),
    "22404": ("36 66", 36.66),
    "27113": (".3,17", 3.17),
    "39120": (".13,15", 13.15),
}
# Pesos impresos que la capa de texto leyó con ruido (vistos en la imagen).
_PESOS_A_OJO = {
    "19488": 441_400,
    "19600": 73_500,
    "19991": 92_300,
    "21703": 916_000,
    "27117": 163_300,
    "36702": 247_800,
}
# Renglones que no se cargan (ver el docstring).
_NO_LEGIBLES = [
    {
        "codigo_en_pdf": "23106",
        "descripcion": "Bloqueo de nervios pudendos",
        "uvb_en_pdf": None,
        "valor_pesos_circular": None,
        "pagina": 20,
        "motivo": "La Circular pone «-» en la UVB y en el valor: no fija tarifa para 2025.",
    },
]
# El renglón con un código que no es código, cargado con el que decidió el auditor.
# Se carga solo si lo leído es lo esperado: página, UVB y pesos.
_CODIGOS_POR_DECISION = [
    {
        "codigo_en_pdf": "24,2",
        "codigo": "21403",
        "descripcion": "Uretrografía retrógrada",
        "uvb": 15.90,
        "valor_circular": 183_700,
        "pagina": 17,
        "decision": (
            "Yesid, 27-10-2026: «21403 (Recomendado)». La Circular imprime «24,2» en la "
            "casilla del código, entre el 21401 y el 21404. Es el código que trae el "
            "homologador CUPS-SOAT del hospital (CUPS 877871), y el Decreto 2423 de 1996 "
            "(pág. 96) trae «21403 Uretrografía retrógrada» entre el 21401 y el 21404, sin "
            "un 21402. El PDF de la Circular no lo prueba: es decisión del auditor."
        ),
    },
]
# Códigos con la UVB ilegible: van con el valor impreso, que es el que se usa
# (decisión del auditor del 27-10-2026), y sin UVB. Solo si lo leído es lo esperado.
_UVB_ILEGIBLE = {
    "19646": {
        "descripcion": "Leucocitos, recuento total",
        "valor_circular": 8_300,
        "pagina": 11,
        "motivo": (
            "La casilla de la UVB se ve «0,72» con un «1» debajo: no se sabe si es 0,72, "
            "0,721 u otra cifra. Los $8.300 solo dicen que está entre 0,715 y 0,722."
        ),
    },
}
# Descripciones con el texto de esta Circular, vistas en su imagen el 27-10-2026: el
# escaneo de la Circular 047 las leyó mal o las imprime de otra manera (19145: la 047
# imprime «neutrafización»). Código → (descripción, página).
_DESCRIPCIONES_DE_LA_025 = {
    "19103": ("Anticuerpos anti-PM1", 4),
    "19145": ("Arbovirus (FA, EEV, Dengue) prueba confirmatoria (neutralización)", 5),
    "19405": ("Factor VII", 8),
    "19575": ("Histocompatibilidad, estudio completo (HLA, A BC DR, etc,) y prueba cruzada", 10),
    "19806": ("Proteína C reactiva PCR, prueba cuantitativa de alta precisión", 12),
    "19809": ("Proteína C reactiva PCR, prueba semicuantitativa", 12),
    "23102": ("Estudio completo de impotencia (incluye: falo dinamia y estudio vascular)", 20),
    "38114": ("Habitación de cuatro ó más camas", 31),
}


def _centro(w: dict) -> float:
    return (w["top"] + w["bottom"]) / 2.0


def _limpio(t: str) -> str:
    return (t or "").replace("(cid:9)", "").strip().strip(_BASURA)


def _a_la_centena(v: float) -> int:
    """Centena más próxima, el medio sube (como `uvb._redondear_a_centena`)."""
    return int((v + 50) // 100 * 100)


def _uvb(t: str) -> tuple[float | None, bool]:
    """La UVB de la casilla y si se leyó limpia. «8;72» (punto y coma por coma) vale."""
    t = _limpio(t)
    if not _RX_UVB.match(t):
        return None, False
    return _a_float(t.replace(";", ",")), bool(_RX_UVB_LIMPIA.match(t))


def _pesos_impresos(t: str) -> tuple[float | None, bool]:
    """El valor en pesos que imprime la Circular («85.900,00»), y si se leyó limpio.

    No es un lector de pesos de un pagador: lee la casilla escaneada de esta
    Circular, donde la capa de texto deja «1,621.000,00» o «10.545,200,00», que
    `_dinero.a_numero` lee como 0. Su resultado no se usa solo: se compara con
    la fórmula y, si no cuadra, se miró en la imagen.
    """
    t = _limpio(t)
    if not t or not re.match(r"^[\d.,]+$", t):
        return None, False
    limpio_exacto = bool(re.match(r"^\d{1,3}(?:\.\d{3})*,00$", t))
    m = re.match(r"^(.*)[.,](\d{2})$", t)
    if m and len(re.sub(r"\D", "", t)) >= 4:
        entero = re.sub(r"\D", "", m.group(1))
        try:
            return int(entero) + int(m.group(2)) / 100.0, limpio_exacto
        except ValueError:
            return None, False
    try:
        return float(re.sub(r"\D", "", t)), False
    except ValueError:
        return None, False


def _leer_pagina(n: int, pagina, anomalias: list) -> list[dict]:
    palabras = pagina.extract_words()
    cab = [w for w in palabras if _limpio(w["text"]).upper() in ("CÓDIGO", "CODIGO")]
    if not cab:
        return []
    y_ini = max(_centro(w) for w in cab) + 3
    pie = [w for w in palabras if w["text"] == "Ministerio" and w["top"] > 600]
    y_fin = min((w["top"] for w in pie), default=pagina.height) - 2
    zona = [w for w in palabras if y_ini <= _centro(w) <= y_fin]

    # Columna del código: la x más repetida de los códigos limpios de la página.
    xs = [round(w["x0"]) for w in zona if _RX_CODIGO.match(_limpio(w["text"])) and w["x0"] < 200]
    if not xs:
        return []
    x_mod = collections.Counter(xs).most_common(1)[0][0]
    codigos = []
    for w in (w for w in zona if x_mod - 10 <= w["x0"] <= x_mod + 12):
        t = _limpio(w["text"])
        t2 = re.sub(r"^[^\d]+|[^\d]+$", "", t)
        if _RX_CODIGO.match(t):
            limpio = t == w["text"].replace("(cid:9)", "").strip()
            codigos.append({"codigo": t, "y": _centro(w), "limpio": limpio, "texto": w["text"]})
        elif _RX_CODIGO.match(t2):
            # Código con ruido pegado (".19752"): se recupera, sin darlo por limpio.
            anomalias.append({"pagina": n, "tipo": "codigo_con_ruido", "texto_pdf": w["text"]})
            codigos.append({"codigo": t2, "y": _centro(w), "limpio": False, "texto": w["text"]})
        elif re.search(r"\d", t):
            anomalias.append({"pagina": n, "tipo": "codigo_ilegible", "texto_pdf": w["text"]})
            codigos.append({"codigo": None, "y": _centro(w), "limpio": False, "texto": w["text"]})
    codigos.sort(key=lambda c: c["y"])

    # Cifras de la derecha, por línea. La columna del «$» separa la UVB (a su
    # izquierda) del valor en pesos (a su derecha).
    signos = sorted(w["x0"] for w in zona if w["text"].startswith("$") and w["x0"] > 380)
    if not signos:
        return []
    x_signo = signos[len(signos) // 2]
    der = sorted((w for w in zona if w["x0"] > 340 and not w["text"].startswith("$")), key=_centro)
    lineas: list[list[dict]] = []
    for w in der:
        if lineas and abs(_centro(w) - _centro(lineas[-1][-1])) <= _TOL_LINEA:
            lineas[-1].append(w)
        else:
            lineas.append([w])
    pares = []
    for ln in lineas:
        ln.sort(key=lambda w: w["x0"])
        toks = [w for w in ln if re.search(r"\d", _limpio(w["text"]))]
        if not toks:
            continue
        izq = [w for w in toks if w["x0"] < x_signo - 2]
        dch = [w for w in toks if w["x0"] > x_signo + 3]
        y = sum(_centro(w) for w in toks) / len(toks)
        if not izq or not dch:
            anomalias.append({"pagina": n, "tipo": "linea_de_cifras_incompleta"})
            continue
        partido = len(izq) > 1 or len(dch) > 1
        u_txt = "".join(_limpio(w["text"]) for w in izq)
        p_txt = "".join(_limpio(w["text"]) for w in dch)
        if len(dch) > 1 and _limpio(dch[-1]["text"]) == "00":
            p_txt = "".join(_limpio(w["text"]) for w in dch[:-1]) + ",00"
        u, u_ok = _uvb(u_txt)
        p, p_ok = _pesos_impresos(p_txt)
        pares.append(
            {
                "y": y,
                "uvb_txt": " ".join(w["text"] for w in izq),
                "uvb": u,
                "pesos": p,
                "uvb_limpio": u_ok and len(izq) == 1,
                "pesos_limpio": p_ok and not partido,
            }
        )

    # Cada par al último código que está por encima (o a su altura).
    for c in codigos:
        c["pares"] = []
    for par in pares:
        cand = [c for c in codigos if c["y"] <= par["y"] + _TOL_PAR_SOBRE_CODIGO]
        if cand:
            cand[-1]["pares"].append(par)
        else:
            anomalias.append({"pagina": n, "tipo": "par_sin_codigo"})

    salida = []
    for c in codigos:
        if len(c["pares"]) != 1:
            anomalias.append({"pagina": n, "tipo": f"codigo_con_{len(c['pares'])}_pares"})
        for par in c["pares"][:1]:
            salida.append({**c, **par, "pagina": n})
    return salida


def _cargar_por_decision(tarifas: dict, fila: dict, decidido: dict) -> None:
    """El renglón «24,2» como 21403, si lo leído es lo esperado. Si no, se detiene."""
    if (
        fila["pagina"] != decidido["pagina"]
        or fila["uvb"] is None
        or abs(fila["uvb"] - decidido["uvb"]) >= 0.0005
        or fila["pesos"] is None
        or round(fila["pesos"]) != decidido["valor_circular"]
    ):
        raise ValueError(
            f"El renglón «{decidido['codigo_en_pdf']}» ya no es el que se decidió cargar "
            f"como {decidido['codigo']}"
        )
    if decidido["codigo"] in tarifas:
        raise ValueError(f"El {decidido['codigo']} ya se lee del PDF: revise la decisión")
    uvb = decidido["uvb"]
    tarifas[decidido["codigo"]] = {
        "uvb": uvb,
        "valor_circular": decidido["valor_circular"],
        "pagina": decidido["pagina"],
        "comprobacion": (
            "formula" if _a_la_centena(uvb * UVB_2025) == decidido["valor_circular"] else "a_ojo"
        ),
        "codigo_en_pdf": decidido["codigo_en_pdf"],
    }


def _cargar_uvb_ilegible(tarifas: dict, codigo: str, fila: dict) -> None:
    """Un código con la UVB ilegible: el valor impreso, sin UVB, si es el esperado."""
    esperado = _UVB_ILEGIBLE[codigo]
    if (
        fila["pagina"] != esperado["pagina"]
        or fila["pesos"] is None
        or round(fila["pesos"]) != esperado["valor_circular"]
    ):
        raise ValueError(f"El valor impreso del {codigo} ya no es el que se vio en la imagen")
    tarifas[codigo] = {
        "uvb": None,
        "valor_circular": esperado["valor_circular"],
        "pagina": esperado["pagina"],
        "comprobacion": "a_ojo",
        "uvb_ilegible": esperado["motivo"],
    }


def _en_banda_de_redondeo(uvb: float, pesos: float, uvb_txt: str) -> bool:
    """¿El valor impreso cabe en la UVB, con su redondeo a la centena y a los decimales?"""
    dec = len(uvb_txt.split(",")[-1].split(".")[-1].strip()) if uvb_txt else 2
    dec = dec if dec in (2, 3) else 2
    return abs(pesos - uvb * UVB_2025) <= 50 + 0.5 * 10 ** (-dec) * UVB_2025 + 1e-6


def generar(src_pdf: str, out_path: str = _OUT, json_2026: str = _JSON_2026) -> dict:
    import pdfplumber  # dependencia ya declarada en requirements.txt

    with open(src_pdf, "rb") as fh:
        huella = hashlib.sha256(fh.read()).hexdigest()
    copia_oficial = huella in _SHA256_OFICIALES

    anomalias: list[dict] = []
    filas: list[dict] = []
    with pdfplumber.open(src_pdf) as pdf:
        paginas = len(pdf.pages)
        for n, pagina in enumerate(pdf.pages, 1):
            filas.extend(_leer_pagina(n, pagina, anomalias))

    with gzip.open(json_2026, "rt", encoding="utf-8") as fh:
        tabla_2026 = json.load(fh)["tarifas"]

    tarifas: dict[str, dict] = {}
    por_decision = {d["codigo_en_pdf"]: d for d in _CODIGOS_POR_DECISION}
    for f in filas:
        codigo = f["codigo"]
        decidido = por_decision.get(_limpio(f.get("texto") or "")) if codigo is None else None
        if decidido is not None:
            _cargar_por_decision(tarifas, f, decidido)
            continue
        if codigo in _UVB_ILEGIBLE and codigo not in tarifas:
            _cargar_uvb_ilegible(tarifas, codigo, f)
            continue
        if codigo is None or codigo in tarifas:
            continue
        uvb, pesos = f["uvb"], f["pesos"]
        leido = f["pesos"]  # lo que dice la capa de texto, para comprobar
        comprobacion = "sin_comprobar"
        if copia_oficial and codigo == "49595":
            codigo, uvb = "19595", _CODIGO_A_OJO["19595"][1]
            comprobacion = "a_ojo"
        if copia_oficial and codigo in _UVB_A_OJO:
            uvb = _UVB_A_OJO[codigo][1]
            comprobacion = "a_ojo"
        if copia_oficial and codigo in _PESOS_A_OJO:
            pesos = _PESOS_A_OJO[codigo]
        if comprobacion == "sin_comprobar" and uvb is not None:
            limpio = bool(f["limpio"] and f["uvb_limpio"] and leido is not None)
            uvb_2026 = (tabla_2026.get(codigo) or {}).get("uvb")
            igual_2026 = uvb_2026 is not None and abs(uvb_2026 - uvb) < 0.0005
            if limpio and _a_la_centena(uvb * UVB_2025) == round(leido):
                comprobacion = "formula"
            elif limpio and igual_2026 and _en_banda_de_redondeo(uvb, leido, f["uvb_txt"]):
                comprobacion = "igual_2026"
            elif copia_oficial:
                # Los 124 renglones con lectura dudosa se miraron uno por uno en
                # la imagen de la página el 27-10-2026 y coinciden con lo leído.
                comprobacion = "a_ojo"
        if uvb is None:
            continue
        tarifas[codigo] = {
            "uvb": uvb,
            "valor_circular": round(pesos) if pesos is not None else None,
            "pagina": f["pagina"],
            "comprobacion": comprobacion,
        }

    if copia_oficial:
        for codigo, (_capa, uvb, pesos, pagina) in _CODIGO_A_OJO.items():
            tarifas.setdefault(
                codigo,
                {"uvb": uvb, "valor_circular": pesos, "pagina": pagina, "comprobacion": "a_ojo"},
            )

    faltan = [d["codigo"] for d in _CODIGOS_POR_DECISION if d["codigo"] not in tarifas]
    faltan += [c for c in _UVB_ILEGIBLE if c not in tarifas]
    if faltan:
        raise ValueError(f"No se encontró en el PDF el renglón de: {', '.join(faltan)}")
    for codigo, (texto, pagina) in _DESCRIPCIONES_DE_LA_025.items():
        if codigo not in tarifas or tarifas[codigo]["pagina"] != pagina:
            raise ValueError(f"La descripción del {codigo} ya no es de la pág. {pagina}")
        tarifas[codigo]["descripcion"] = texto

    sin_comprobar = sorted(c for c, t in tarifas.items() if t["comprobacion"] == "sin_comprobar")
    difiere = sum(
        1
        for t in tarifas.values()
        if t["valor_circular"] is not None
        and t["uvb"] is not None
        and t["valor_circular"] != _a_la_centena(t["uvb"] * UVB_2025)
    )
    cambian = sum(
        1
        for c, t in tarifas.items()
        if c in tabla_2026
        and t["uvb"] is not None
        and abs(float(tabla_2026[c]["uvb"]) - t["uvb"]) >= 0.0005
    )
    data = {
        "_meta": {
            "fuente": (
                "MinSalud — Circular Externa 0025 del 31 de diciembre de 2024. Tarifas del "
                "Manual de Régimen Tarifario SOAT que regirán durante la vigencia 2025."
            ),
            "norma": "CIRCULAR_025_2024",
            "enlace": _SHA256_OFICIALES.get(huella),
            "pdf_sha256": huella,
            "copia_oficial_cotejada": copia_oficial,
            "paginas_leidas": paginas,
            "codigos": len(tarifas),
            "codigos_sin_comprobar": sin_comprobar,
            "comprobacion": dict(collections.Counter(t["comprobacion"] for t in tarifas.values())),
            "valor_impreso_distinto_de_la_formula": difiere,
            "cambian_de_uvb_frente_a_2026": cambian,
            "no_legibles": _NO_LEGIBLES,
            "codigos_por_decision": [
                {k: v for k, v in d.items() if k != "descripcion"} for d in _CODIGOS_POR_DECISION
            ],
            "uvb_ilegibles": [{"codigo": c, **v} for c, v in _UVB_ILEGIBLE.items()],
            "descripciones_de_la_circular_025": len(_DESCRIPCIONES_DE_LA_025),
            "uvb_2025": UVB_2025,
            "cotejado_el": "27-10-2026",
            "version": "2025-CIRCULAR-025-2024",
        },
        "tarifas": dict(sorted(tarifas.items())),
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with gzip.open(out_path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return data["_meta"]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python tools/generar_soat_uvb_2025_json.py /ruta/Circular_Externa_025_2024.pdf")
        sys.exit(1)
    meta = generar(sys.argv[1])
    print(f"JSON.gz generado en {_OUT}")
    resumen = {k: v for k, v in meta.items() if k != "no_legibles"}
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    if not meta["copia_oficial_cotejada"]:
        print(
            "OJO: este PDF no es ninguna de las dos copias oficiales que se cotejaron a ojo. "
            "Los renglones dudosos quedan «sin_comprobar»."
        )
