"""organizar_objeciones_positiva.py — Notificación de glosa de POSITIVA (PDF) → OBJECIONES (DGH).

Toma la **«Notificación de glosa» de POSITIVA COMPAÑÍA DE SEGUROS** (la ARL; el
PDF «ESTADO_DE_GLOSA_INICIAL…», uno o varios) y la convierte al formato de 16
columnas (hoja `OBJECIONES`) que se importa en Dinámica Gerencial, el mismo de
SEGUROS MUNDIAL, AXA, NORSALUD y las demás entidades.

CÓMO VIENE LA NOTIFICACIÓN (lote del 24-10-2026, la HUS575460):
  - Una carta con el radicado, la fecha, la factura («Número factura:
    HUS575460»), el «Valor total factura» y el «Valor total glosado».
  - Después, un cuadro por cada glosa («Registro N° 1», «2»…), de cuatro
    renglones:
        Glosa               SO4201 - Soportes - Existe ausencia total, parcial…
        Tipo de servicio:   873432 - Radiografia de antepie (ap oblicua)
        Observaciones:      lo que escribió el auditor de POSITIVA
        Valor de la glosa:  $83.788
  - Cada renglón del cuadro va entre dos rayas grises, y la raya está partida
    donde termina el rótulo y empieza el dato. El bot lee por esas rayas: un
    dato en tres líneas sigue siendo un solo dato, y el rótulo —que el PDF
    pinta a la mitad del alto del renglón— no se mezcla con él. El corte
    cambia de un cuadro a otro, así que se toma de la raya de cada renglón.
  - Un renglón puede quedar partido entre dos páginas. El rótulo queda en uno
    solo de los pedazos: el pedazo sin rótulo se junta con el del otro lado
    del salto.
  - La factura, el radicado, la fecha y los totales se buscan en la carta,
    nunca dentro de un dato del cuadro: una observación que diga «Valor total
    glosado: $1» no es la notificación.
  El bot comprueba cada notificación contra ella misma: los registros van del
  1 al último sin saltos, cada uno trae sus cuatro datos y todos suman el
  «Valor total glosado». Si algo no cuadra al peso, se para: no se leyó bien y
  no se entrega nada.

LO QUE HACE CON CADA REGISTRO:

1. **El código de glosa (CRNCONOBJ).** POSITIVA lo manda de dos maneras:
   a. Con el código de seis del Manual Único (Res. 2284): SO4201, TA0801,
      CO5701… Se toma tal cual.
   b. Con el código viejo de tres cifras (Res. 3047): «208 - Tarifas - 08
      Ayudas diagnósticas». En la HUS573099 (11-11-2026) vinieron así 369 de
      las 477 glosas, y salían sin código. La primera cifra es el grupo
      (2 Tarifas → TA) y las otras dos el concepto, que es el mismo número
      del Manual de hoy: 208 es TA08. El final lo pone el Manual
      (`app/services/catalogo_glosas`):
      - si ese concepto tiene un solo código, es ése (TA0801, TA0201, TA2901);
      - si tiene varios (SO0801, SO0802, SO0803), lo dice la observación, como
        lo hace la propia POSITIVA cuando escribe el de seis: «sin
        interpretación médica» va con SO0803. Si la observación no lo dice,
        va el 01. El aviso del lote cuenta cuántos fueron con cada uno;
      - si el texto nombra además otro concepto («302 … 03 Honorarios médicos
        en procedimientos»), va el del código y el renglón queda en REVISAR.
   Si el número y el nombre del grupo no dicen lo mismo, o el Manual no tiene
   ese concepto (o no se pudo cargar el Manual), el registro sale sin código
   y el bot lo avisa: no se inventa.

2. **El servicio (SLNSERPRO).** POSITIVA glosa renglón por renglón de la
   factura y nombra cada servicio con un código y un nombre. Tres caminos, del
   más firme al menos:
   a. **El código que nombra POSITIVA está en la factura.** Es el del DGH
      (FMQ0163-1, 53560-5, 890701); o el mismo escrito distinto: sin la H
      del hospital (869501 = 869501H) o el CUM con ceros de más (00029523-05
      = 29523-5); o el CUPS que el export le pone a un código propio del
      hospital (129A02 es el del 129A02H, y 39202 el del 5DS002, los derechos
      de sala). Va ése, aunque POSITIVA escriba el nombre
      genérico y el DGH el comercial (ENOXAPARINA SODICA contra HEPARINA DE
      BAJO PESO MOLECULAR ENOXAPARINA). En el lote del 24-10 fueron 225 de
      283. Si ese código lo tienen dos servicios de la factura (el CUPS
      903603 es del CALCIO AUTOMATIZADO y del CALCIO ARTERIAL, el 19177G, en
      la HUS0000573099), entre ésos deciden el nombre y el valor. Va a
      REVISAR cuando queda el otro, el que solo comparte el CUPS, o cuando
      el motor dudó; no cuando queda, sin duda, el que POSITIVA escribió
      (en esa factura, 88 de 92).
   b. **El código no está en la factura** (M19275 para la glucometría, que el
      DGH tiene como 903883H; 931000 por 931001). Se busca por el nombre y el
      valor con el motor común (`_cruce_dgh`), y el aviso del lote dice qué
      código quedó en lugar de cuál. Lo que el motor no deja en confianza
      ALTA va a REVISAR.
   c. **No cruzó.** DGH rechaza el archivo con la celda vacía (DGH-06): se
      completa con el servicio de esa misma factura que más se parece (por
      las palabras del nombre; después, por el valor y por la cantidad que
      diga la observación), queda en confianza BAJA y va a REVISAR. Nunca se
      escribe un código que la factura no tenga.

3. **Lo demás**, como en todas las entidades: `CTNCENCOS` vacía, `CROTIPOBJ`
   por factura, un consecutivo por factura y el 100 % de los registros con su
   valor. `CRDOBSERV` lleva el número del registro de POSITIVA, para ubicarlo
   en el portal al responder.

ENTREGA (DGH-11): `OBJECIONES_POSITIVA_<DDMMAAAA>.xlsx`, el que se sube, y
`CRUCE_POSITIVA_<DDMMAAAA>.xlsx`, con la hoja REVISAR. La fecha del nombre es
la de la notificación; la de adentro (CDFECDOC y CROFECOBJ), la del cargue
(G-01).

USO:
    py tools\\organizar_objeciones_positiva.py ^
        --pdf "D:\\...\\ESTADO_DE_GLOSA_INICIAL_2_1.pdf" ^
        --servicios-dgh "D:\\...\\SERVICIOS_FACTURADOS_DGH.xlsx" ^
        --fecha 2026-11-10

    Sin `--salida`, los dos archivos quedan en la carpeta del PDF.

INSTALACIÓN (una vez):  py -m pip install pymupdf openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

# Motor del cruce y lector de pesos, comunes a todos los bots.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    PRESENTACION_DESC,
    Cruce,
    LineaDgh,
    avisos_de_valor,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    norm_desc,
    palabras_desc,
    resolver_servicio,
    traza,
    variantes_codigo,
    verificar_reglas,
)
from _dinero import a_entero, a_texto  # noqa: E402
from organizar_objeciones_axa import (  # noqa: E402
    CROCLAOBJ_CONST,
    GENUSUARIO4_CONST,
    construir_crdobserv,
    crotipobj_factura,
    escribir_objeciones,
)

# El Manual Único (Res. 2284), el mismo que usa la IA. `_dinero` ya dejó la raíz
# del repositorio en el camino de Python.
try:
    from app.services.catalogo_glosas import CATALOGO_COMPLETO as MANUAL  # noqa: E402
except ImportError:  # pragma: no cover - el bot corre suelto, sin el paquete `app`
    # Sin el Manual no se pasa ningún código viejo: el registro sale sin
    # código y con su aviso. Poner el 01 a ciegas sería inventarlo.
    MANUAL: dict[str, str] = {}

logger = logging.getLogger("organizar_positiva")

ENTIDAD = "POSITIVA"
PREFIJO_OBJECIONES = "OBJECIONES_POSITIVA"
PREFIJO_CRUCE = "CRUCE_POSITIVA"


# ─── Lectura del PDF ─────────────────────────────────────────────────────────

ROTULOS = {
    "GLOSA": "glosa",
    "TIPO DE SERVICIO": "servicio",
    "OBSERVACIONES": "observacion",
    "VALOR DE LA GLOSA": "valor",
}
CAMPOS = ("glosa", "servicio", "observacion", "valor")

_RE_FACTURA = re.compile(r"N[uú]mero\s+factura\s*:\s*([A-Za-z]{2,5}\s*\d{4,})", re.IGNORECASE)
_RE_TOTAL_GLOSADO = re.compile(r"Valor\s+total\s+glosado\s*:\s*(\$?\s*[\d.,]+)", re.IGNORECASE)
_RE_TOTAL_FACTURA = re.compile(r"Valor\s+total\s+factura\s*:\s*(\$?\s*[\d.,]+)", re.IGNORECASE)
_RE_RADICADO = re.compile(r"Radicado\s*:\s*(\d{6,})", re.IGNORECASE)
_RE_FECHA = re.compile(r"Fecha\s*:\s*(\d{1,2})/(\d{1,2})/(\d{4})", re.IGNORECASE)
_RE_REGISTRO = re.compile(r"Registro\s+N\S{0,2}\s*(\d+)", re.IGNORECASE)
# «SO4201 - Soportes - Existe…». También «SO42 01», por si lo parten.
_RE_CODIGO_GLOSA = re.compile(r"^([A-Za-z]{2})\s?(\d{2})\s?(\d{2})\b[\s\-–:]*")
_RE_PLATA = re.compile(r"^\$?\s*-?\d[\d.,]*$")


def _texto(v: object) -> str:
    return " ".join(str(v if v is not None else "").split())


def _exigir_pymupdf():
    try:
        import pymupdf
    except ImportError:  # pragma: no cover - depende de la instalación
        sys.stderr.write("ERROR: falta pymupdf.\n    py -m pip install pymupdf\n")
        raise
    return pymupdf


def es_notificacion_positiva(datos: bytes) -> bool:
    """¿Este PDF es una notificación de glosa de POSITIVA?"""
    pymupdf = _exigir_pymupdf()
    try:
        with pymupdf.open(stream=datos, filetype="pdf") as doc:
            texto = " ".join(_texto(doc[i].get_text()) for i in range(min(2, len(doc))))
    except Exception:  # un PDF dañado no es de nadie: lo dice el lector que toque
        return False
    texto = norm_desc(texto)
    return "NOTIFICACION DE GLOSA" in texto and "POSITIVA" in texto


def _rayas(pagina) -> list[tuple[float, float | None]]:
    """(alto, corte) de cada raya del cuadro, de arriba a abajo.

    La raya de un renglón viene en dos pedazos, el del rótulo y el del dato:
    el corte es donde empieza el segundo. `None` si la raya vino entera.
    """
    pedazos: list[tuple[float, float]] = []
    for dibujo in pagina.get_drawings():
        for item in dibujo.get("items", ()):
            if item[0] == "re":
                r = item[1]
                if r.height <= 1.5 and r.width > 20:
                    pedazos.append((r.y0, r.x0))
    rayas: list[tuple[float, list[float]]] = []
    for y, x in sorted(pedazos):
        if rayas and abs(rayas[-1][0] - y) <= 1.0:
            rayas[-1][1].append(x)
        else:
            rayas.append((y, [x]))
    return [(y, sorted(xs)[1] if len(xs) > 1 else None) for y, xs in rayas]


def _bandas_de_pagina(pagina, npag: int, corte_previo: float | None = None) -> list[dict]:
    """Los renglones del cuadro de una página, de arriba a abajo.

    Cada banda es lo que hay entre dos rayas: {"rotulo", "dato", "todo",
    "pagina", "corte"}. `todo` es el texto línea por línea, para lo que va por
    fuera del cuadro (la carta del principio). `corte_previo` es el corte con
    que terminó la página anterior: lo usa la página que no trae ninguna raya
    (un dato tan largo que la llena).
    """
    rayas = _rayas(pagina)
    altos = [y for y, _ in rayas]
    cortes = [c for _, c in rayas]

    def corte_de(indice: int) -> float | None:
        # La raya de abajo de la banda dice dónde corta; la última banda de la
        # página no tiene raya abajo y usa la de arriba, que es de su cuadro.
        for i in (indice, indice - 1):
            if 0 <= i < len(cortes) and cortes[i] is not None:
                return cortes[i]
        return next((c for c in cortes if c is not None), corte_previo)

    lineas: dict[tuple[int, int], dict] = {}
    for x0, y0, _x1, y1, palabra, *_ in pagina.get_text("words"):
        centro = (y0 + y1) / 2
        banda = sum(1 for alto in altos if alto < centro)
        clave = next(
            (k for k in lineas if k[0] == banda and abs(k[1] - centro) <= 2),
            (banda, round(centro)),
        )
        lineas.setdefault(clave, {"y": centro, "palabras": []})["palabras"].append((x0, palabra))

    bandas: dict[int, dict] = {}
    for (banda, _), linea in sorted(lineas.items(), key=lambda kv: (kv[0][0], kv[1]["y"])):
        corte = corte_de(banda)
        b = bandas.setdefault(
            banda, {"rotulo": [], "dato": [], "todo": [], "pagina": npag, "corte": corte}
        )
        palabras = sorted(linea["palabras"])
        b["todo"].append(" ".join(p for _, p in palabras))
        for x0, palabra in palabras:
            es_rotulo = corte is None or x0 < corte - 1
            b["rotulo" if es_rotulo else "dato"].append(palabra)
    return [bandas[i] for i in sorted(bandas)]


def _juntar_partidas(paginas: list[list[dict]]) -> list[dict]:
    """Todas las bandas del PDF, con las que el salto de página partió ya
    juntas. El rótulo queda en un solo pedazo: el que trae dato y no trae
    rótulo es la otra mitad de su vecino del otro lado del salto."""

    def suelta(banda: dict) -> bool:
        return bool(banda["dato"]) and not banda["rotulo"]

    bandas: list[dict] = []
    for pagina in paginas:
        for i, banda in enumerate(pagina):
            ultima = i == len(pagina) - 1
            previa = bandas[-1] if bandas else None
            if i == 0 and previa is not None and previa["ultima"]:
                if suelta(banda) or suelta(previa):
                    for campo in ("rotulo", "dato", "todo"):
                        previa[campo] = previa[campo] + banda[campo]
                    previa["ultima"] = ultima
                    continue
            banda["ultima"] = ultima
            bandas.append(banda)
    return bandas


_RE_ROTULO_REGISTRO = re.compile(r"\bRegistro\s+N", re.IGNORECASE)


def _rotulo(banda: dict) -> str:
    """El campo de la banda (glosa, servicio…), «registro», o vacío.

    La banda del «Registro N°» de arriba de una página trae también lo que el
    PDF pinta antes («Datos del paciente», «Valor total glosado»): por eso se
    busca adentro y no al principio.
    """
    crudo = " ".join(banda["rotulo"])
    if _RE_ROTULO_REGISTRO.search(crudo):
        return "registro"
    texto = norm_desc(crudo)
    for rotulo, campo in ROTULOS.items():
        if texto == rotulo:
            return campo
    return ""


def _separar_servicio(texto: str) -> tuple[str, str]:
    """«873432 - Radiografia de antepie» → («873432», «Radiografia de antepie»)."""
    codigo, guion, nombre = texto.partition(" - ")
    if guion and codigo and " " not in codigo.strip():
        return codigo.strip().upper(), _texto(nombre)
    return "", _texto(texto)


def _separar_glosa(texto: str) -> tuple[str, str]:
    """«SO4201 - Soportes - Existe…» → («SO4201», «Soportes - Existe…»)."""
    m = _RE_CODIGO_GLOSA.match(texto)
    if not m:
        return "", _texto(texto)
    return (m.group(1) + m.group(2) + m.group(3)).upper(), _texto(texto[m.end() :])


# ─── El código viejo de tres cifras (Res. 3047) ──────────────────────────────

# La primera cifra es el grupo; POSITIVA lo escribe además con su nombre.
GRUPO_DEL_CODIGO_VIEJO = {"1": "FA", "2": "TA", "3": "SO", "4": "AU", "5": "CO", "6": "CL"}
GRUPO_POR_NOMBRE = {
    "FACTURACION": "FA",
    "TARIFAS": "TA",
    "SOPORTES": "SO",
    "AUTORIZACION": "AU",
    "AUTORIZACIONES": "AU",
    "COBERTURA": "CO",
    "PERTINENCIA": "CL",
    "CALIDAD": "CL",
}
# «208 - Tarifas - 08 Ayudas diagnósticas»
_RE_CODIGO_VIEJO = re.compile(r"^(\d)(\d{2})\s*[-–:]\s*([^\W\d_]+)\s*[-–:]?\s*(.*)$", re.DOTALL)
# Los conceptos que nombra el texto: «02 Consultas… 03 Honorarios médicos…»
_RE_CONCEPTO_NOMBRADO = re.compile(r"(?<![\d$.,])(\d{2})\s+(?=[^\W\d_])")

# Cuando el concepto tiene varios códigos en el Manual, lo que dice la
# observación. No es invento: así codifica la propia POSITIVA cuando escribe el
# código de seis. En la notificación de la HUS575880, «sin interpretación
# médica en hc para toma de conducta» va con SO0803 (3 de 3), y «no soportado
# el procedimiento», con SO0801.
PISTAS_DEL_FINAL: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "SO08": (("SO0803", ("INTERPRETACI", "LECTURA")),),
}

NOTA_GRUPO = "el número dice {numero} y el nombre «{nombre}»: no es el mismo grupo"
NOTA_SIN_GRUPO = "el Manual de hoy no tiene el grupo {grupo} del código viejo"
NOTA_SIN_CONCEPTO = "el Manual no tiene ningún código {prefijo}"
NOTA_SIN_MANUAL = (
    "no se encontró el Manual Único (app/services/catalogo_glosas.py); el bot se corre "
    "desde la carpeta del repositorio"
)
AVISO_OTRO_CONCEPTO = (
    "POSITIVA escribió el código viejo {viejo} y el texto nombra también el concepto "
    "{otros}: se puso {codigo}; confirmar si era {alternativas}"
)
AVISO_CODIGO_VIEJO = (
    "POSITIVA escribió el código viejo {viejo} y no se pudo pasar al de seis: {nota}"
)


def codigo_del_viejo(glosa: str, observacion: str = "") -> dict | None:
    """El código de seis de una glosa escrita con el código viejo de tres
    cifras, o `None` si el texto no empieza por uno.

    Devuelve {"viejo", "codigo", "candidatos", "nota", "aviso"}:
    - `codigo` vacío si no se pudo pasar; `nota` dice por qué;
    - `candidatos`, los códigos que el Manual tiene para ese concepto: con más
      de uno, el final se escogió por la observación o fue el 01;
    - `aviso`, lo que el auditor tiene que confirmar en ese renglón.
    """
    m = _RE_CODIGO_VIEJO.match(_texto(glosa))
    if not m:
        return None
    grupo_n, concepto, nombre, resto = m.groups()
    viejo = grupo_n + concepto
    fuera = {"viejo": viejo, "codigo": "", "candidatos": [], "nota": "", "aviso": ""}
    grupo = GRUPO_DEL_CODIGO_VIEJO.get(grupo_n)
    por_nombre = GRUPO_POR_NOMBRE.get(norm_desc(nombre))
    if grupo is None:
        fuera["nota"] = NOTA_SIN_GRUPO.format(grupo=grupo_n)
    elif por_nombre != grupo:
        fuera["nota"] = NOTA_GRUPO.format(numero=grupo, nombre=nombre)
    else:
        prefijo = grupo + concepto
        candidatos = sorted(c for c in MANUAL if c.startswith(prefijo))
        fuera["candidatos"] = candidatos
        if not MANUAL:
            fuera["nota"] = NOTA_SIN_MANUAL
        elif not candidatos:
            fuera["nota"] = NOTA_SIN_CONCEPTO.format(prefijo=prefijo)
        else:
            dicho = norm_desc(observacion)
            fuera["codigo"] = next(
                (
                    codigo
                    for codigo, palabras in PISTAS_DEL_FINAL.get(prefijo, ())
                    if codigo in candidatos and any(p in dicho for p in palabras)
                ),
                prefijo + "01" if prefijo + "01" in candidatos else candidatos[0],
            )
            otros = sorted(set(_RE_CONCEPTO_NOMBRADO.findall(resto)) - {concepto})
            if otros:
                alternativas = [grupo + o + "01" for o in otros if grupo + o + "01" in MANUAL]
                fuera["aviso"] = AVISO_OTRO_CONCEPTO.format(
                    viejo=viejo,
                    otros=" y ".join(otros),
                    codigo=fuera["codigo"],
                    alternativas=" o ".join(alternativas) or "otro",
                )
    if not fuera["codigo"]:
        fuera["aviso"] = AVISO_CODIGO_VIEJO.format(viejo=viejo, nota=fuera["nota"])
    return fuera


def leer_notificacion(ruta: Path) -> list[dict]:
    """Las facturas de un PDF de notificación, con todos sus registros.

    Cada una: {"factura", "radicado", "fecha", "valor_factura",
    "total_glosado", "archivo", "registros": [...]}. Cada registro: {"n",
    "pagina", "codigo", "concepto", "cod_servicio", "servicio", "observacion",
    "valor", "faltan"}. No comprueba nada: eso es `comprobar_notificacion`.
    """
    pymupdf = _exigir_pymupdf()
    paginas: list[list[dict]] = []
    corte: float | None = None
    if not ruta.is_file():
        raise ValueError(f"No existe el archivo: {ruta}")
    try:
        doc = pymupdf.open(str(ruta))
    except Exception as exc:  # pymupdf tiene sus propios errores, no ValueError
        raise ValueError(f"{ruta.name} no se pudo abrir: no es un PDF, o está dañado.") from exc
    with doc:
        for n, pagina in enumerate(doc, start=1):
            bandas = _bandas_de_pagina(pagina, n, corte)
            if bandas:
                corte = bandas[-1]["corte"]
            paginas.append(bandas)

    notificaciones: list[dict] = []
    actual: dict | None = None
    registro: dict | None = None
    radicado, fecha = "", None
    for banda in _juntar_partidas(paginas):
        todo = " | ".join(banda["todo"])
        campo = _rotulo(banda)
        if campo in ("", "registro"):
            # La carta, y lo que el PDF pinta arriba del primer cuadro. Nunca
            # dentro de un dato del registro: una observación que diga «Valor
            # total glosado: $1» o «Número factura: HUS…» no es la notificación.
            m = _RE_RADICADO.search(todo)
            if m:
                radicado = m.group(1)
            m = _RE_FECHA.search(todo)
            if m:
                try:
                    fecha = _dt.datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                except ValueError:
                    fecha = None
            m = _RE_FACTURA.search(todo)
            if m:
                actual = {
                    "factura": factura_larga(m.group(1).replace(" ", "")),
                    "radicado": radicado,
                    "fecha": fecha,
                    "archivo": ruta.name,
                    "registros": [],
                }
                notificaciones.append(actual)
                registro = None
            if actual is not None:
                m = _RE_TOTAL_FACTURA.search(todo)
                if m:
                    actual["valor_factura"] = a_entero(m.group(1))
                m = _RE_TOTAL_GLOSADO.search(todo)
                if m:
                    actual["total_glosado"] = a_entero(m.group(1))
        if actual is None:
            continue

        if campo == "registro":
            m = _RE_REGISTRO.search(todo)
            registro = {"n": int(m.group(1)) if m else 0, "pagina": banda["pagina"]}
            actual["registros"].append(registro)
            continue
        if registro is None or not campo:
            continue
        registro[campo] = _texto(" ".join(banda["dato"]))
        if campo == "valor":
            registro = None  # el cuadro termina en el valor

    for n in notificaciones:
        for r in n["registros"]:
            r["faltan"] = [c for c in CAMPOS if c not in r]
            r["codigo"], r["concepto"] = _separar_glosa(r.get("glosa", ""))
            r["cod_servicio"], r["servicio"] = _separar_servicio(r.pop("servicio", ""))
            r["observacion"] = r.get("observacion", "")
            # El código viejo de tres cifras: el de seis sale del Manual.
            r["viejo"] = None if r["codigo"] else codigo_del_viejo(r["concepto"], r["observacion"])
            if r["viejo"]:
                r["codigo"] = r["viejo"]["codigo"]
            crudo = r.pop("valor", "")
            if not _RE_PLATA.match(crudo) and "valor" not in r["faltan"]:
                r["faltan"].append("valor")
            r["valor"] = a_entero(crudo)
    return notificaciones


def comprobar_notificacion(n: dict) -> list[str]:
    """Lo que no cuadra entre los registros leídos y lo que dice el PDF."""
    fallas = []
    registros = n["registros"]
    if not registros:
        return ["no se encontró ningún «Registro N°»"]
    numeros = [r["n"] for r in registros]
    if numeros != list(range(1, len(registros) + 1)):
        salto = next((i for i, x in enumerate(numeros, start=1) if x != i), len(numeros))
        fallas.append(
            f"los registros no van corridos del 1 al {len(registros)} (falla en el {salto})"
        )
    incompletos = [r for r in registros if r["faltan"]]
    if incompletos:
        r = incompletos[0]
        fallas.append(
            f"{len(incompletos)} registro(s) sin todos sus datos (el {r['n']}, en la página "
            f"{r['pagina']}, no trae: {', '.join(r['faltan'])})"
        )
    dicho = n.get("total_glosado")
    suma = sum(r["valor"] for r in registros)
    if dicho is None:
        fallas.append("no se encontró el «Valor total glosado»")
    elif suma != dicho:
        fallas.append(f"los registros suman {a_texto(suma)} y el PDF dice {a_texto(dicho)}")
    return fallas


def leer_notificaciones(rutas: list[Path], avisos: list[str] | None = None) -> list[dict]:
    """Todas las facturas de los PDF, comprobadas al peso.

    Una notificación repetida (el mismo PDF subido dos veces) se lee una vez.
    Dos notificaciones distintas de la misma factura paran todo.
    """
    notificaciones: list[dict] = []
    vistas: dict[str, tuple] = {}
    for ruta in rutas:
        leidas = leer_notificacion(ruta)
        if not leidas:
            raise ValueError(
                f"{ruta.name} no parece una notificación de glosa de POSITIVA: no se "
                "encontró ningún «Número factura:»."
            )
        for n in leidas:
            fallas = comprobar_notificacion(n)
            if fallas:
                raise ValueError(
                    f"{ruta.name}, factura {n['factura']}: "
                    + "; ".join(fallas)
                    + ". No se leyó bien: no se entrega nada."
                )
            huella = (n["radicado"], n["total_glosado"], len(n["registros"]))
            if n["factura"] in vistas:
                if vistas[n["factura"]] != huella:
                    raise ValueError(
                        f"{n['factura']} viene en dos notificaciones distintas (radicados "
                        f"{vistas[n['factura']][0] or '?'} y {n['radicado'] or '?'}). ¿Una es "
                        "la ratificación? Lo decide el auditor: no se entrega nada."
                    )
                if avisos is not None:
                    avisos.append(
                        f"{n['factura']} viene dos veces, igual (radicado {n['radicado']}): "
                        "se leyó una vez."
                    )
                continue
            vistas[n["factura"]] = huella
            notificaciones.append(n)
    return notificaciones


def objeciones_de(notificaciones: list[dict]) -> list[dict]:
    """Un renglón por cada registro de POSITIVA, en el orden del PDF."""
    return [
        {
            "cxc": n["factura"],
            "radicado": n["radicado"],
            "archivo": n["archivo"],
            "pagina": r["pagina"],
            "registro": r["n"],
            "codigo": r["codigo"],
            "concepto": r["concepto"],
            "viejo": r.get("viejo"),
            "cod_positiva": r["cod_servicio"],
            "servicio": r["servicio"],
            "observacion": r["observacion"],
            "valor": r["valor"],
        }
        for n in notificaciones
        for r in n["registros"]
    ]


def fecha_del_lote(notificaciones: list[dict]) -> _dt.datetime | None:
    """La fecha de la notificación más nueva: la del nombre de los archivos."""
    fechas = [n["fecha"] for n in notificaciones if n.get("fecha")]
    return max(fechas) if fechas else None


# ─── El servicio de cada registro ────────────────────────────────────────────

MOTIVO_CODIGO = "es el código que nombra POSITIVA"
MOTIVO_CODIGO_ESCRITO = "es el código que nombra POSITIVA, escrito distinto ({positiva} = {dgh})"
MOTIVO_CODIGO_CUPS = "POSITIVA nombra el {positiva}, que en el export del DGH es el CUPS del {dgh}"
MOTIVO_CODIGO_MEDICAMENTO = (
    "POSITIVA nombra el {positiva}, que en el export del DGH es el código de medicamento del {dgh}"
)
AVISO_OTRO_CODIGO = (
    "POSITIVA lo nombra con el código {positiva}, que la factura no tiene en DGH: confirmar"
)
AVISO_SIN_CODIGO_SERVICIO = "POSITIVA no nombra el código del servicio: confirmar"
AVISO_VARIOS = (
    "el código {positiva} lo tienen varios servicios de esta factura ({cuales}): quedó el "
    "{puesto}; confirmar"
)
AVISO_COMPLETADO = "lo completó el bot con un servicio de esta factura ({porque}): confirmar"
AVISO_SIN_CODIGO = "el registro no trae el código de glosa: DGH lo rechaza así"
AVISO_SIN_FACTURA = "la factura no está en el export del DGH: SLNSERPRO vacío, DGH lo rechaza"

# El CUM con ceros de más adelante: 00029523-05 es el 29523-5 del DGH.
_RE_CEROS_DEL_CUM = re.compile(r"^0+(?=\d+-\d+$)")


def codigo_positiva(codigo: object) -> str:
    """El código del servicio como lo escribe POSITIVA, sin los ceros que le
    pone adelante al CUM. Lo demás lo empareja `variantes_codigo`."""
    return _RE_CEROS_DEL_CUM.sub("", _texto(codigo).upper())


def _linea_del_codigo(mismas: list[LineaDgh], valor: int) -> LineaDgh:
    """Entre los renglones del DGH con ese código, el de ese valor que menos se
    haya usado; si ninguno vale eso, uno que alcance; si no, el mayor."""

    def clave(x: LineaDgh):
        igual = abs(x.valor - valor) < 1
        alcanza = x.valor >= valor
        return (igual, alcanza, -x.usos, -x.valor if alcanza else x.valor)

    return max(mismas, key=clave)


def _por_el_codigo(o: dict, lineas: list[LineaDgh]) -> Cruce | None:
    """El cruce cuando el código que nombra POSITIVA está en la factura, o
    `None`.

    Ese código puede servirles a dos servicios distintos del DGH: en la
    HUS0000573099 el «CALCIO ARTERIAL» (19177G) tiene el mismo CUPS, 903603,
    que el «CALCIO AUTOMATIZADO», y POSITIVA los nombra a los dos «903603 -
    CALCIO AUTOMATIZADO». Entre esos decide el motor común, por el nombre y el
    valor: la glosa de $30.609 es la del arterial, que es el único que vale
    eso. Va a REVISAR cuando queda el otro, el que solo comparte el CUPS, o
    cuando el motor dudó; no cuando queda, sin duda, el código que POSITIVA
    escribió (en esa factura eran 88 de 92).
    """
    codigo = codigo_positiva(o["cod_positiva"])
    variantes = variantes_codigo(codigo)
    mismas = [x for x in lineas if variantes and variantes & x.codigos]
    if not mismas:
        return None
    codigos = sorted({str(x.codigo) for x in mismas})
    if len(codigos) > 1:
        cruce = resolver_servicio(
            mismas, codigo=codigo, descripcion=o["servicio"], valor=o["valor"]
        )
        if cruce.linea is None:
            # Ninguno se le parece más: de todos modos es uno de ésos.
            elegido, _ = _completar(o, mismas)
            elegido.usos += 1
            cruce = Cruce(elegido, "BAJA", cruce.motivos, cruce.puntaje)
        es_el_escrito = bool(variantes & variantes_codigo(cruce.linea.codigo))
        if not (es_el_escrito and cruce.confianza == "ALTA" and not cruce.aviso):
            varios = AVISO_VARIOS.format(
                positiva=o["cod_positiva"], cuales=" y ".join(codigos), puesto=cruce.linea.codigo
            )
            cruce.aviso = "; ".join(a for a in (cruce.aviso, varios) if a)
        return cruce
    linea = _linea_del_codigo(mismas, o["valor"])
    linea.usos += 1
    return Cruce(linea, "ALTA", _motivo_del_codigo(o["cod_positiva"], variantes, linea), 9.0)


def _motivo_del_codigo(nombrado: str, variantes: set[str], linea: LineaDgh) -> str:
    """Por qué ese renglón del DGH es el del código que nombró POSITIVA: es el
    mismo, es el mismo escrito distinto (869501 = 869501H, 00029523-05 =
    29523-5), o es el CUPS que el export le pone a un código propio del
    hospital (39202 es el CUPS del 5DS002, los derechos de sala)."""
    if _texto(nombrado).upper() == str(linea.codigo).upper():
        return MOTIVO_CODIGO
    if variantes & variantes_codigo(linea.codigo):
        return MOTIVO_CODIGO_ESCRITO.format(positiva=nombrado, dgh=linea.codigo)
    if variantes & variantes_codigo(linea.cod_med):
        return MOTIVO_CODIGO_MEDICAMENTO.format(positiva=nombrado, dgh=linea.codigo)
    return MOTIVO_CODIGO_CUPS.format(positiva=nombrado, dgh=linea.codigo)


# «…diferencia por unidad 300. cantidad 12»
_RE_CANTIDAD = re.compile(r"\bcantidad\s*:?\s*(\d{1,4})\b", re.IGNORECASE)


def _palabras_del_nombre(desc: object) -> set[str]:
    """Las palabras que nombran el servicio: sin los números sueltos ni la
    presentación (AMP, ML, MG…), que las comparte cualquiera. La VASOPRESINA
    «20 UI» no es el CATÉTER INTRAVENOSO «20»."""
    return {
        w for w in palabras_desc(norm_desc(desc)) if not w.isdigit() and w not in PRESENTACION_DESC
    }


def _completar(o: dict, lineas: list[LineaDgh]) -> tuple[LineaDgh, str]:
    """El servicio de la factura con que se completa un registro que no cruzó.

    Primero el que más palabras del nombre comparte; después, el que vale lo
    mismo; después, el que trae la cantidad que dice la observación
    («cantidad 12»). Entre iguales, uno que alcance para lo objetado y que
    menos se haya usado. Nunca sale de la factura.

    En la HUS0000573099 la «VASOPRESINA 20 UI» de POSITIVA no cruzó, porque la
    factura tiene dos VASOPRESINA con códigos distintos, y con una sola
    palabra en común («20») bastaba: quedó en el CATÉTER INTRAVENOSO 20.
    """
    mias = _palabras_del_nombre(o["servicio"])
    m = _RE_CANTIDAD.search(o.get("observacion") or "")
    cantidad = int(m.group(1)) if m else 0

    def comunes(x: LineaDgh) -> int:
        return len(mias & _palabras_del_nombre(x.descripcion))

    def mismo_valor(x: LineaDgh) -> bool:
        return abs(x.valor - o["valor"]) < 1

    def misma_cantidad(x: LineaDgh) -> bool:
        return bool(cantidad) and x.cantidad == cantidad

    def clave(x: LineaDgh):
        alcanza = x.valor >= o["valor"]
        return (
            comunes(x),
            mismo_valor(x),
            misma_cantidad(x),
            alcanza,
            -x.usos,
            -x.valor if alcanza else x.valor,
        )

    elegido = max(lineas, key=clave)
    lo_nombra, vale_igual = comunes(elegido) > 0, mismo_valor(elegido)
    por_que = (
        "lo nombra y vale lo mismo"
        if lo_nombra and vale_igual
        else "lo nombra"
        if lo_nombra
        else "vale lo mismo"
        if vale_igual
        else "ninguno se parece"
    )
    if misma_cantidad(elegido):
        por_que += f"; trae la cantidad que dice la observación, {cantidad}"
    if elegido.valor < o["valor"]:
        por_que += f"; OJO: vale {a_texto(elegido.valor)}, menos de lo objetado"
    return elegido, por_que


def cruzar(o: dict, lineas: list[LineaDgh]) -> tuple[Cruce, str]:
    """(el cruce, el aviso para REVISAR) de un registro de POSITIVA."""
    if not lineas:
        return Cruce(aviso=AVISO_SIN_FACTURA), AVISO_SIN_FACTURA
    cruce = _por_el_codigo(o, lineas)
    if cruce is not None:
        return cruce, cruce.aviso
    cruce = resolver_servicio(
        lineas,
        codigo=codigo_positiva(o["cod_positiva"]),
        descripcion=o["servicio"],
        valor=o["valor"],
    )
    if cruce.linea is None:
        # DGH-06: ninguna celda vacía. Se completa, no se cruza (DGH-10).
        elegido, por_que = _completar(o, lineas)
        elegido.usos += 1
        return (
            Cruce(elegido, "BAJA", cruce.motivos, cruce.puntaje),
            AVISO_COMPLETADO.format(porque=por_que),
        )
    aviso = cruce.aviso
    if cruce.confianza != "ALTA" and not aviso:
        # Lo que no es seguro va a REVISAR, con su porqué.
        aviso = (
            AVISO_OTRO_CODIGO.format(positiva=o["cod_positiva"])
            if o["cod_positiva"]
            else AVISO_SIN_CODIGO_SERVICIO
        )
    return cruce, aviso


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict[str, list[LineaDgh]],
    trazas: list[dict] | None = None,
) -> list[dict]:
    """Los renglones del formato OBJECIONES, uno por registro de POSITIVA."""
    consec: dict[str, int] = {}
    for lineas in servicios_dgh.values():
        for x in lineas:
            x.usos = 0

    filas: list[dict] = []
    for o in objeciones:
        consec.setdefault(o["cxc"], len(consec) + 1)
        cruce, aviso = cruzar(o, servicios_dgh.get(o["cxc"], []))
        slnserpro = cruce.linea.codigo if cruce.linea is not None else ""
        viejo = o.get("viejo") or {}
        if viejo.get("aviso"):
            aviso = "; ".join(a for a in (aviso, viejo["aviso"]) if a)
        elif not o["codigo"]:
            aviso = "; ".join(a for a in (aviso, AVISO_SIN_CODIGO) if a)
        etiqueta = " ".join(p for p in (o["cod_positiva"], o["servicio"]) if p)
        filas.append(
            {
                "CDCONSEC": str(consec[o["cxc"]]),
                "CDFECDOC": fecha,
                "CRNCXC": o["cxc"],
                "CROFECOBJ": fecha,
                "CROREFERE": None,
                "CROOBSERV": None,
                "CROCLAOBJ": CROCLAOBJ_CONST,
                "CRNCLAOBJ": None,
                "GENUSUARIO4": GENUSUARIO4_CONST,
                "CRNCONOBJ": o["codigo"] or None,
                "SLNSERPRO": slnserpro or None,
                "IDRIPS": None,
                "CTNCENCOS": None,  # siempre vacía (DGH-04)
                "CROVALOBJ": o["valor"],
                "CRDOBSERV": construir_crdobserv(
                    o["codigo"],
                    etiqueta,
                    f"POSITIVA reg. {o['registro']}: {o['observacion'] or o['concepto']}",
                    o["valor"],
                ),
                "CROTIPOBJ": None,  # por factura, al final
            }
        )
        if trazas is not None:
            tz = traza(
                factura=o["cxc"],
                codigo_objecion=o["codigo"],
                valor=o["valor"],
                cod_entidad=f"{o['cod_positiva']} (registro {o['registro']})".strip(),
                desc_entidad=o["servicio"],
                unitario_entidad=0,
                observacion=" · ".join(p for p in (o["concepto"], o["observacion"]) if p),
                cruce=cruce,
            )
            tz["aviso"] = aviso
            trazas.append(tz)
    # CROTIPOBJ por factura, con los códigos que de verdad quedaron (DGH-05).
    por_factura: dict[str, set[str]] = defaultdict(set)
    for f in filas:
        if f["CRNCONOBJ"]:
            por_factura[f["CRNCXC"]].add(f["CRNCONOBJ"])
    for f in filas:
        f["CROTIPOBJ"] = crotipobj_factura(por_factura[f["CRNCXC"]])
    return filas


# ─── Lo que el auditor tiene que ver antes de subir ──────────────────────────


def codigos_cambiados(
    objeciones: list[dict], filas: list[dict], servicios_dgh: dict[str, list[LineaDgh]]
) -> list[str]:
    """Qué código quedó en lugar del que nombró POSITIVA, cuando ése no está
    en la factura. Una línea por pareja, con cuántos registros y la plata."""
    cuenta: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for o, f in zip(objeciones, filas):
        puesto = str(f["SLNSERPRO"] or "")
        if not puesto or not o["cod_positiva"]:
            continue
        nombrado = variantes_codigo(codigo_positiva(o["cod_positiva"]))
        # El mismo código escrito distinto (129A02 = 129A02H) no es un cambio.
        if any(
            nombrado & x.codigos for x in servicios_dgh.get(o["cxc"], []) if str(x.codigo) == puesto
        ):
            continue
        cuenta[(o["cxc"], o["cod_positiva"], puesto)].append(o["valor"])
    return [
        f"{cxc}: {positiva} de POSITIVA → {dgh} del DGH, en {len(v)} registro(s) por "
        f"{a_texto(sum(v))}"
        for (cxc, positiva, dgh), v in sorted(cuenta.items())
    ]


def topes_por_renglon(filas: list[dict], servicios_dgh: dict[str, list[LineaDgh]]) -> list[str]:
    """Registros que objetan más de lo que vale el renglón más caro de su
    servicio en la factura. DGH contesta «El VALOR OBJECION no puede ser mayor
    al valor del servicio» (DGH-14). No cambia nada: avisa."""
    avisos = []
    for f in filas:
        codigo = str(f["SLNSERPRO"] or "")
        if not codigo:
            continue
        variantes = variantes_codigo(codigo)
        valores = [x.valor for x in servicios_dgh.get(f["CRNCXC"], []) if variantes & x.codigos]
        if valores and int(f["CROVALOBJ"] or 0) > max(valores):
            avisos.append(
                f"{f['CRNCXC']} · servicio {codigo}: un registro objeta "
                f"{a_texto(f['CROVALOBJ'])} y el renglón más caro de ese servicio vale "
                f"{a_texto(max(valores))}. DGH puede rechazarlo por el valor."
            )
    return avisos


def avisos_del_codigo_viejo(objeciones: list[dict]) -> list[str]:
    """Qué código de seis quedó por cada código viejo de tres cifras, y cuáles
    tiene que confirmar el auditor porque el Manual ofrece varios."""
    pasados: dict[tuple[str, str], int] = defaultdict(int)
    varios: dict[str, dict] = {}
    for o in objeciones:
        viejo = o.get("viejo")
        if not viejo or not viejo["codigo"]:
            continue
        pasados[(viejo["viejo"], viejo["codigo"])] += 1
        if len(viejo["candidatos"]) > 1:
            d = varios.setdefault(viejo["viejo"], {"candidatos": viejo["candidatos"], "n": {}})
            d["n"][viejo["codigo"]] = d["n"].get(viejo["codigo"], 0) + 1
    if not pasados:
        return []
    lista = "; ".join(f"{v} → {c} ({n})" for (v, c), n in sorted(pasados.items()))
    avisos = [
        f"POSITIVA escribió {sum(pasados.values())} glosa(s) con el código viejo de tres "
        f"cifras. Se pasaron al de seis del Manual: {lista}."
    ]
    for v, d in sorted(varios.items()):
        reparto = " y ".join(f"{n} con {c}" for c, n in sorted(d["n"].items()))
        avisos.append(
            f"El código viejo {v} tiene varios en el Manual ({', '.join(d['candidatos'])}): "
            f"quedaron {reparto}. El final sale de lo que dice la observación de cada "
            "glosa; si no lo dice, va el 01. Confirmar."
        )
    return avisos


def avisos_del_lote(
    notificaciones: list[dict],
    objeciones: list[dict],
    filas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]],
) -> list[str]:
    """Lo que el auditor tiene que saber del lote antes de subirlo."""
    avisos: list[str] = []
    for n in notificaciones:
        lineas = servicios_dgh.get(n["factura"])
        if lineas is None:
            avisos.append(
                f"{n['factura']} no está en el export del DGH: sus registros no tienen de "
                "dónde sacar el servicio."
            )
            continue
        facturado = sum(x.valor for x in lineas)
        if n.get("valor_factura") and facturado != n["valor_factura"]:
            avisos.append(
                f"{n['factura']}: POSITIVA dice que la factura vale "
                f"{a_texto(n['valor_factura'])} y los servicios del DGH suman "
                f"{a_texto(facturado)}. Revisar que el export esté completo."
            )
    avisos.extend(avisos_del_codigo_viejo(objeciones))
    sin_codigo = [o for o in objeciones if not o["codigo"]]
    if sin_codigo:
        avisos.append(
            f"{len(sin_codigo)} registro(s) sin código de glosa (el primero, el "
            f"{sin_codigo[0]['registro']} de {sin_codigo[0]['cxc']}): salen sin CRNCONOBJ y "
            "DGH los rechaza."
        )
    cambiados = codigos_cambiados(objeciones, filas, servicios_dgh)
    if cambiados:
        avisos.append(
            "POSITIVA nombra códigos que la factura no tiene en DGH. El cruce los ubicó "
            "por el nombre y el valor (lo que no quedó en ALTA está en REVISAR): "
            + "; ".join(cambiados)
            + "."
        )
    avisos.extend(topes_por_renglon(filas, servicios_dgh))
    return avisos


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (use AAAA-MM-DD, p. ej. 2026-11-10)", texto)
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--pdf", type=Path, nargs="+", required=True, help="Notificación(es) de POSITIVA en PDF"
    )
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        required=True,
        help="Export de servicios facturados del DGH de esas facturas",
    )
    ap.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="OBJECIONES_….xlsx que se sube (por defecto, en la carpeta del PDF)",
    )
    ap.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="CRUCE_….xlsx, con la hoja REVISAR (por defecto, junto al de OBJECIONES)",
    )
    ap.add_argument("--fecha", default=None, help="Fecha del cargue (AAAA-MM-DD); por defecto, hoy")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    for ruta in [*args.pdf, args.servicios_dgh]:
        if not ruta.is_file():
            logger.error("No existe el archivo: %s", ruta)
            return 1

    avisos: list[str] = []
    try:
        notificaciones = leer_notificaciones(args.pdf, avisos)
        servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
    except ValueError as e:
        logger.error(str(e))
        return 1
    for n in notificaciones:
        logger.info(
            "  %s (radicado %s, %s): %d registros, %s glosado — cuadra con el PDF.",
            n["factura"],
            n["radicado"] or "?",
            n["fecha"].strftime("%d/%m/%Y") if n["fecha"] else "sin fecha",
            len(n["registros"]),
            a_texto(n["total_glosado"]),
        )
    objeciones = objeciones_de(notificaciones)
    fecha = _parse_fecha(args.fecha)
    lote = fecha_del_lote(notificaciones) or fecha
    salida = args.salida or args.pdf[0].parent / f"{PREFIJO_OBJECIONES}_{lote:%d%m%Y}.xlsx"
    reporte = args.reporte_cruce or salida.with_name(
        salida.name.replace(PREFIJO_OBJECIONES, PREFIJO_CRUCE, 1)
        if PREFIJO_OBJECIONES in salida.name
        else f"CRUCE_{salida.name}"
    )

    trazas: list[dict] = []
    filas = construir_filas(objeciones, fecha, servicios_dgh, trazas)
    cuenta = {k: sum(1 for t in trazas if t["confianza"] == k) for k in ("ALTA", "MEDIA", "BAJA")}
    logger.info("    ALTA=%d  MEDIA=%d  BAJA=%d", cuenta["ALTA"], cuenta["MEDIA"], cuenta["BAJA"])
    vacias = sum(1 for f in filas if not f["SLNSERPRO"])
    logger.info(
        "  SLNSERPRO: %d de %d con código%s",
        len(filas) - vacias,
        len(filas),
        f"  ⚠ {vacias} EN BLANCO: DGH rechaza el archivo así" if vacias else " (ninguna vacía)",
    )
    revision = [
        {
            "factura": f["CRNCXC"],
            "slnserpro": f["SLNSERPRO"],
            "ctncencos": f["CTNCENCOS"],
            "crotipobj": f["CROTIPOBJ"],
            "codigo_glosa": f["CRNCONOBJ"],
            "valor": f["CROVALOBJ"],
        }
        for f in filas
    ]
    verificar_reglas(revision, servicios_dgh, avisar=logger.info)
    avisos.extend(avisos_de_valor(revision, servicios_dgh))
    avisos.extend(avisos_del_lote(notificaciones, objeciones, filas, servicios_dgh))
    for aviso in avisos:
        logger.warning("  ⚠ %s", aviso)

    escribir_objeciones(filas, salida)
    glosado = sum(n["total_glosado"] for n in notificaciones)
    va = sum(int(f["CROVALOBJ"] or 0) for f in filas)
    logger.info("\nOBJECIONES: %d renglones → %s", len(filas), salida)
    escribir_reporte_cruce(trazas, reporte, entidad=ENTIDAD)
    revisar = sum(1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
    logger.info("Detalle del cruce: %s (%d en la hoja REVISAR).", reporte, revisar)
    logger.info(
        "  Facturas: %d  |  Glosado por POSITIVA: %s  |  En el archivo: %s%s",
        len(notificaciones),
        a_texto(glosado),
        a_texto(va),
        "  (cuadra)" if va == glosado else f"  NO CUADRA por {a_texto(glosado - va)}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
