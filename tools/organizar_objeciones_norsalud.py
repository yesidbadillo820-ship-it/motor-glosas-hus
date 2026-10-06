"""organizar_objeciones_norsalud.py — Objeciones de UT NORSALUD (PPL) → OBJECIONES (DGH).

Toma el Excel de glosas de la **Unión Temporal NORSALUD** —la que atiende la
población privada de la libertad (PPL)— y lo convierte al formato de trabajo de
16 columnas (hoja `OBJECIONES`) que se importa en Dinámica Gerencial, el mismo
de FAMISANAR, SANITAS, MUTUAL, CAPITAL SALUD, CAJACOPI y el Dispensario.

CÓMO VIENE EL ARCHIVO DE UT NORSALUD (hoja «DETALLE_GLOSA», 4 columnas):

    Factura             → HUS0000497402 (ya viene completa, con prefijo)
    Cód. glosa          → TA0201 (ya viene limpio, de seis)
    Valor glosa         → valor objetado
    Motivo de la glosa  → el texto que escribió el auditor de la UT

LO DIFÍCIL DE ESTE FORMATO: **no manda el servicio en ninguna columna**, ni el
código ni el nombre. El servicio va DENTRO del texto del motivo:

    «SE GLOSA MAYOR VALOR COBRADO EN CONSULTA DE PRIMERA VEZ POR ESPECIALISTA
     EN UROLOGÍA. SE RECONOCE A TARIFA SOAT UVB 2026 $79.100 VALOR GLOSA $52.100»
      └────────────────── el servicio ─────────────────┘      └ reconocido ┘  └ glosa ┘

`servicio_del_motivo()` lo saca; `tarifa_reconocida()` saca lo que la UT acepta
pagar. Con eso el renglón se identifica por TRES caminos, de más firme a menos:

1. **La resta cuadra.** La UT glosa la diferencia entre lo facturado y la
   tarifa SOAT que reconoce. Si un solo renglón de la factura cumple
   `valor − reconocido = glosa` al peso, ése es el servicio — no es una
   suposición, es la propia cuenta de la UT. (Se comprobó en el lote del
   01-10-2026: cuadra en 138 de los 139 renglones medibles.)
2. **El nombre del motivo**, por el motor común de puntaje (`_cruce_dgh`).
3. **La factura tiene un solo servicio.** En este lote le pasa a 144 de las
   160 facturas: si el hospital facturó UN servicio y la glosa es de esa
   factura, el servicio es ése. Tampoco se adivina: no hay otro.

REGLAS FIJAS DEL FORMATO (ver CLAUDE.md, valen para todas las entidades):
    CTNCENCOS  → siempre vacía
    CROTIPOBJ  → por factura: 0 = ADMINISTRATIVA, 1 = MEDICA, 2 = MIXTA
    SLNSERPRO  → prohibido inventar, **y ninguna celda vacía** (DGH rechaza el
                 archivo entero si una viene en blanco): lo que los tres
                 caminos no resuelvan se completa con un servicio **de esa
                 misma factura** y queda marcado en `REVISAR`.
    El archivo lleva el 100% de los renglones y **nunca se cambian los valores**:
    las diferencias entre el texto y la columna se avisan, no se corrigen.

USO:
    py tools\\organizar_objeciones_norsalud.py ^
        --entrada       "D:\\...\\GLOSA_UT_NORSALUD_PPL.xlsx" ^
        --servicios-dgh "D:\\...\\SERVICIOS_FACTURADOS_DGH.xlsx" ^
        --salida        "D:\\...\\OBJECIONES_NORSALUD_01102026.xlsx" --consolidado ^
        --reporte-cruce "D:\\...\\CRUCE_NORSALUD_01102026.xlsx" ^
        --fecha 2026-10-01

INSTALACIÓN (una vez):  py -m pip install openpyxl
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
    OMITIDO_SIN_FACTURA,
    OMITIDO_TOTAL,
    anotar_omitido,
    avisos_de_omitidos,
    avisos_de_valor,
    es_renglon_de_total,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    LineaDgh,
    norm_desc,
    norm_header,
    palabras_desc,
    resolver_servicio,
    traza,
    verificar_reglas,
)
from _dinero import a_entero  # noqa: E402

logger = logging.getLogger("organizar_norsalud")


# ─── Formato de salida: layout de 16 columnas (hoja OBJECIONES) ──────────────

COLUMNAS_OBJECIONES: tuple[str, ...] = (
    "CDCONSEC",
    "CDFECDOC",
    "CRNCXC",
    "CROFECOBJ",
    "CROREFERE",
    "CROOBSERV",
    "CROCLAOBJ",
    "CRNCLAOBJ",
    "GENUSUARIO4",
    "CRNCONOBJ",
    "SLNSERPRO",
    "IDRIPS",
    "CTNCENCOS",
    "CROVALOBJ",
    "CRDOBSERV",
    "CROTIPOBJ",
)

FORMATOS: dict[str, str] = {
    "CDCONSEC": "@",
    "CDFECDOC": "mm-dd-yy",
    "CRNCXC": "@",
    "CROFECOBJ": "mm-dd-yy",
    "CROREFERE": "@",
    "CROOBSERV": "@",
    "CROCLAOBJ": "General",
    "CRNCLAOBJ": "@",
    "GENUSUARIO4": "@",
    "CRNCONOBJ": "@",
    "SLNSERPRO": "@",
    "IDRIPS": "@",
    "CTNCENCOS": "@",
    "CROVALOBJ": '_-* #,##0_-;\\-* #,##0_-;_-* "-"_-;_-@_-',
    "CRDOBSERV": "@",
    "CROTIPOBJ": "0",
}

CROCLAOBJ_CONST = 0
GENUSUARIO4_CONST = "999"

ALIAS_COLUMNAS: dict[str, set[str]] = {
    "factura": {"FACTURA", "NUMERO DE FACTURA", "NUMERO FACTURA", "NRO FACTURA"},
    "codigo": {"COD. GLOSA", "COD GLOSA", "CODIGO GLOSA", "CODIGO DE GLOSA", "CODIGO_GLOSA"},
    "valor": {"VALOR GLOSA", "VALOR GLOSADO", "VALOR OBJETADO", "VALOR DE LA GLOSA"},
    "motivo": {
        "MOTIVO DE LA GLOSA (TEXTO UT NORSALUD)",
        "MOTIVO DE LA GLOSA",
        "MOTIVO",
        "OBSERVACION",
        "OBSERVACIONES",
        "DESCRIPCION GLOSA",
    },
}

# Sin estas cuatro el archivo no sirve: se para antes de entregar algo malo.
COLUMNAS_OBLIGATORIAS = ("factura", "codigo", "valor", "motivo")

GRUPO_CLINICO = "CL"
GRUPOS_MANUAL = ("CL", "SO", "TA", "FA", "CO", "AU")


# ─── Leer el servicio y la tarifa dentro del texto del motivo ────────────────

# Lo que abre el motivo y no es el nombre del servicio.
_RE_ABRE = re.compile(
    r"^\s*SE\s+GLOSAN?\s+"
    r"(?:MAYOR\s+VALOR(?:\s+COBRADO)?(?:\s+EN)?\s*)?"
    r":?\s*"
    r"(?:PROCEDIMIENTOS?\s+|INSUMOS?\s+|EL\s+|LA\s+|LOS\s+|LAS\s+)?"
    r"(?:\d+\s+(?:CONSULTAS?\s+DE\s+|UNIDADES?\s+DE\s+)?)?",
    re.I,
)

# Donde termina el nombre del servicio y empieza la explicación de la glosa.
_RE_CORTE = re.compile(
    "|".join(
        (
            r"\.\s*SE\s+RECONOCE",
            r",\s*SE\s+RECONOCE",
            r";\s*SE\s+RECONOCE",
            r"\s+SE\s+RECONOCE",
            r",?\s*NO\s+SE\s+EVIDENCIA",
            r"\.\s*VALOR\s+GLOSA",
            r",\s*VALOR\s+GLOSA",
            r"\s+YA\s+QUE\s+",
            r"\.\s*EN\s+CASO",
            r"\[GQ[:\s]",
            r"\s+POR\s+CUANTO\s+",
        )
    ),
    re.I,
)

_RE_TARIFA = re.compile(r"TARIFA\s+SOAT\s+UVB\s+\d{4}\s*\$\s*([\d][\d.,]*)", re.I)
_RE_VALOR_GLOSA = re.compile(r"VALOR\s+GLOSA\s*\$\s*([\d][\d.,]*)", re.I)


def servicio_del_motivo(texto: object) -> tuple[str, bool]:
    """El servicio que nombra el motivo, y si el motivo nombra VARIOS.

    UT NORSALUD no manda columna de servicio: lo dice dentro del texto. Cadena
    vacía cuando el texto no tiene la forma esperada — nunca se inventa un
    nombre. El segundo valor avisa que el motivo lista más de un servicio
    («AUDIOMETRÍA TONAL $55.200, LOGOAUDIOMETRÍA $55.200, …»): se toma el
    primero y el renglón va a `REVISAR`, porque una sola celda `SLNSERPRO` no
    puede representar tres servicios.
    """
    t = " ".join(str(texto or "").split())
    if not t:
        return "", False
    cuerpo = _RE_ABRE.sub("", t, count=1)
    corte = _RE_CORTE.search(cuerpo)
    if corte:
        cuerpo = cuerpo[: corte.start()]
    varios = "$" in cuerpo
    if varios:
        cuerpo = cuerpo.split("$", 1)[0]
    cuerpo = re.sub(r"[\s,;.:]+$", "", cuerpo)
    return " ".join(cuerpo.split()), varios


def tarifa_reconocida(texto: object) -> int:
    """Lo que la UT dice reconocer: «SE RECONOCE A TARIFA SOAT UVB 2026 $79.100».

    Cero cuando el texto no la nombra.
    """
    m = _RE_TARIFA.search(" ".join(str(texto or "").split()))
    return a_entero(m.group(1)) if m else 0


def valor_del_texto(texto: object) -> int:
    """El «VALOR GLOSA $x» que el propio motivo declara. Cero si no lo trae.

    Sirve para comparar con la columna `Valor glosa` y avisar cuando no
    coinciden; el archivo lleva SIEMPRE el de la columna (regla 5: los valores
    no se cambian).
    """
    m = _RE_VALOR_GLOSA.search(" ".join(str(texto or "").split()))
    return a_entero(m.group(1)) if m else 0


def renglon_por_la_resta(lineas: list[LineaDgh], reconocido: int, glosa: int) -> LineaDgh | None:
    """El renglón donde `facturado − reconocido = glosa`, si hay UNO solo.

    Es el camino más firme con esta entidad: la UT glosa exactamente la
    diferencia entre lo que el hospital facturó y la tarifa SOAT que acepta
    pagar, y lo escribe en el propio motivo. Si dos renglones cumplen la
    resta, no desempata y devuelve `None`: no se adivina (regla 6).
    """
    if not (lineas and reconocido and glosa):
        return None
    cuadran = [x for x in lineas if abs((x.valor - reconocido) - glosa) < 1]
    if len(cuadran) == 1:
        return cuadran[0]
    return None


# ─── CROTIPOBJ: se decide por FACTURA, no por renglón ────────────────────────


def grupo_de_codigo(codigo: object) -> str:
    """El grupo del Manual Único que lleva el código: TA0201 → TA.

    Cadena vacía si no tiene la forma de dos letras + cuatro dígitos. Ojo: la
    UT escribió una vez `S05801` con cero en vez de la O de SOPORTES; eso no
    es un grupo válido y el bot lo avisa en vez de corregirlo por su cuenta.
    """
    texto = norm_header(codigo).replace(" ", "")
    if len(texto) >= 3 and texto[:2] in GRUPOS_MANUAL and texto[2:].isdigit():
        return texto[:2]
    return ""


def crotipobj_factura(codigos: set[str]) -> int:
    """0 = ADMINISTRATIVA (sólo TA/FA/SO/AU/CO…), 1 = MEDICA (sólo CL),
    2 = MIXTA (CL junto con administrativas)."""
    grupos = {g for g in (grupo_de_codigo(c) for c in codigos) if g}
    clinicas = GRUPO_CLINICO in grupos
    administrativas = any(g != GRUPO_CLINICO for g in grupos)
    if clinicas and administrativas:
        return 2
    if clinicas:
        return 1
    return 0


def construir_crdobserv(codigo: str, motivo: str, valor: int) -> str:
    """CRDOBSERV = ``<código> <motivo>$<valor>``, como lo espera DGH."""
    partes = [p for p in (str(codigo).strip(), " ".join(str(motivo or "").split())) if p]
    return " ".join(partes) + f"${valor}"


# ─── Lectura del Excel de UT NORSALUD ────────────────────────────────────────


def _texto(v: object) -> str:
    return " ".join(str(v if v is not None else "").split())


def mapear_columnas(encabezados: tuple) -> dict[str, int]:
    """{campo: posición} a partir de la fila de encabezados.

    Si falta alguna indispensable se detiene diciendo cuál, en vez de entregar
    un archivo silenciosamente incompleto.
    """
    normalizados = [norm_header(h) for h in encabezados]
    indices: dict[str, int] = {}
    for campo, nombres in ALIAS_COLUMNAS.items():
        pos = next((i for i, h in enumerate(normalizados) if h in nombres), None)
        if pos is None:  # «Motivo de la glosa (texto UT NORSALUD)» varía el paréntesis
            pos = next(
                (i for i, h in enumerate(normalizados) if any(h.startswith(n) for n in nombres)),
                None,
            )
        if pos is not None:
            indices[campo] = pos

    faltan = [c for c in COLUMNAS_OBLIGATORIAS if c not in indices]
    if faltan:
        raise ValueError(
            "El archivo de UT NORSALUD no trae las columnas "
            f"{', '.join(faltan)}. Encabezados leídos: {[h for h in normalizados if h]}. "
            "Se esperaba el export de UT NORSALUD (Factura, Cód. glosa, Valor glosa, "
            "Motivo de la glosa)."
        )
    return indices


def leer_norsalud(
    ruta: Path, hoja: str | None = None, omitidos: list[dict] | None = None
) -> list[dict]:
    """Lee el Excel de UT NORSALUD y devuelve una lista de objeciones.

    Lo que no es objeción (el renglón TOTAL del pie, una fila con valor pero
    sin factura) no entra, y se anota en `omitidos` para avisarlo.
    """
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    try:
        if hoja:
            objetivo = _texto(hoja).upper()
            ws = next((x for x in wb.worksheets if _texto(x.title).upper() == objetivo), None)
            if ws is None:
                raise ValueError(f"La hoja '{hoja}' no existe en {ruta.name}.")
        else:
            ws = next((x for x in wb.worksheets if x.max_row and x.max_row > 1), wb.active)
        filas = list(ws.iter_rows(values_only=True))
        if not filas:
            raise ValueError(f"La hoja '{ws.title}' de {ruta.name} está vacía.")
        idx = mapear_columnas(filas[0])

        objeciones: list[dict] = []
        for n, fila in enumerate(filas[1:], start=2):
            if not any(fila):
                continue

            def dato(campo, f=fila):
                pos = idx.get(campo)
                return f[pos] if pos is not None and pos < len(f) else None

            factura = _texto(dato("factura"))
            if es_renglon_de_total(factura):
                anotar_omitido(omitidos, n, OMITIDO_TOTAL, dato("valor"), factura)
                continue
            if not factura:
                if a_entero(dato("valor")) or _texto(dato("codigo")):
                    anotar_omitido(omitidos, n, OMITIDO_SIN_FACTURA, dato("valor"))
                continue
            motivo = _texto(dato("motivo"))
            servicio, varios = servicio_del_motivo(motivo)
            objeciones.append(
                {
                    "fila_excel": n,
                    "cxc": factura_larga(factura),
                    "codigo": norm_header(dato("codigo")).replace(" ", ""),
                    "valor": a_entero(dato("valor")),
                    "motivo": motivo,
                    "servicio": servicio,
                    "varios_servicios": varios,
                    "reconocido": tarifa_reconocida(motivo),
                    "valor_en_texto": valor_del_texto(motivo),
                }
            )
        return objeciones
    finally:
        wb.close()


# ─── Armado de los renglones ─────────────────────────────────────────────────

MOTIVO_RESTA = "la resta de la UT cuadra: facturado − reconocido = glosa"
MOTIVO_UNICO = "es el único servicio que la factura tiene"
AVISO_VARIOS = "el motivo nombra VARIOS servicios: se puso el primero, confirmar el renglón"
AVISO_COMPLETADO = "lo completó el bot con un servicio de esta factura: confirmar antes de subir"
AVISO_CUBRE_VARIOS = (
    "la glosa vale más que este servicio: el motivo cubre más de uno — confirmar el renglón"
)


def _usos(registros: list[dict]) -> dict[tuple[str, str], int]:
    usados: dict[tuple[str, str], int] = defaultdict(int)
    for r in registros:
        if r.get("SLNSERPRO"):
            usados[(str(r["CRNCXC"]), str(r["SLNSERPRO"]))] += 1
    return usados


def _mejor_renglon(
    lineas: list[LineaDgh], descripcion: str, valor: int, usos: dict, factura: str
) -> tuple[LineaDgh, str]:
    """El renglón de ESTA factura que mejor encaja con lo que dice la glosa.

    Por puntaje: palabras compartidas con el nombre del motivo (2 puntos) y
    valor exacto (1 punto). Entre iguales manda el menos cargado —dos glosas no
    se amontonan en un renglón mientras quede otro libre— y luego el de más
    valor. No se inventa nada: el código sale del export del DGH de esa
    factura.
    """
    mias = palabras_desc(norm_desc(descripcion))

    def puntos(linea: LineaDgh) -> int:
        p = 0
        if mias and (mias & palabras_desc(norm_desc(linea.descripcion))):
            p += 2
        if valor and abs(linea.valor - valor) < 1:
            p += 1
        return p

    elegido = max(lineas, key=lambda x: (puntos(x), -usos[(factura, str(x.codigo))], x.valor))
    gano = puntos(elegido)
    if gano >= 3:
        motivo = "la glosa lo nombra y el valor del renglón coincide"
    elif gano == 2:
        motivo = "la glosa lo nombra"
    elif gano == 1:
        motivo = "el valor del renglón coincide con la glosa"
    else:
        motivo = "el renglón de más peso de la factura"
    return elegido, motivo


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict | None = None,
    trazas: list[dict] | None = None,
    completar: bool = True,
) -> list[dict]:
    """Los renglones del formato OBJECIONES, uno por objeción."""
    consec: dict[str, int] = {}
    codigos_factura: dict[str, set[str]] = defaultdict(set)
    for o in objeciones:
        codigos_factura[o["cxc"]].add(o["codigo"])

    filas: list[dict] = []
    propias: list[dict] = []
    for o in objeciones:
        if o["cxc"] not in consec:
            consec[o["cxc"]] = len(consec) + 1

        slnserpro, aviso_extra, motivo_firme = "", "", ""
        cruce = None
        lineas = (servicios_dgh or {}).get(o["cxc"], [])
        if servicios_dgh is not None:
            # 1) La resta de la UT: el camino más firme.
            por_resta = renglon_por_la_resta(lineas, o["reconocido"], o["valor"])
            # 2) El nombre que trae el motivo, por el motor común.
            cruce = resolver_servicio(
                lineas,
                descripcion=o["servicio"],
                valor=o["valor"],
            )
            if por_resta is not None:
                slnserpro = por_resta.codigo
                motivo_firme = MOTIVO_RESTA
            elif cruce.linea is not None:
                slnserpro = cruce.linea.codigo
            elif len({x.codigo for x in lineas}) == 1:
                # 3) La factura tiene un solo servicio: es ése, no hay otro.
                slnserpro = lineas[0].codigo
                motivo_firme = MOTIVO_UNICO
            if o["varios_servicios"]:
                aviso_extra = AVISO_VARIOS
            # Y si no, lo dicen los números: una glosa no puede valer más que
            # el servicio al que se le pone. Cuando pasa, el motivo cubre
            # varios renglones y una sola celda no los representa. Le ocurrió
            # a la UT con «PERFIL BIOFÍSICO Y ECOGRAFÍA DOPPLER» ($446.200 =
            # $191.100 + $255.100), que el texto une con «Y» y no con cifras.
            elif slnserpro:
                escogido = next((x for x in lineas if str(x.codigo) == str(slnserpro)), None)
                if escogido is not None and o["valor"] - escogido.valor > 1:
                    aviso_extra = AVISO_CUBRE_VARIOS

        fila = {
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
            # CTNCENCOS va SIEMPRE vacía (regla del área).
            "CTNCENCOS": None,
            "CROVALOBJ": o["valor"],
            "CRDOBSERV": construir_crdobserv(o["codigo"], o["motivo"], o["valor"]),
            "CROTIPOBJ": crotipobj_factura(codigos_factura[o["cxc"]]),
        }
        filas.append(fila)
        propias.append(
            {"o": o, "cruce": cruce, "aviso_extra": aviso_extra, "motivo_firme": motivo_firme}
        )

    # Regla 3: ninguna celda de SLNSERPRO puede salir vacía. Lo que los tres
    # caminos no resolvieron se completa con un servicio DE ESA MISMA FACTURA y
    # queda marcado en REVISAR para que el auditor lo confirme.
    if servicios_dgh is not None and completar:
        usos = _usos(filas)
        for fila, extra in zip(filas, propias):
            if fila["SLNSERPRO"]:
                continue
            lineas = servicios_dgh.get(str(fila["CRNCXC"]), [])
            if not lineas:
                continue
            elegido, porque = _mejor_renglon(
                lineas,
                extra["o"]["servicio"],
                int(fila["CROVALOBJ"] or 0),
                usos,
                str(fila["CRNCXC"]),
            )
            usos[(str(fila["CRNCXC"]), str(elegido.codigo))] += 1
            fila["SLNSERPRO"] = elegido.codigo
            extra["aviso_extra"] = f"{AVISO_COMPLETADO} ({porque})"
            extra["linea_completada"] = elegido

    if trazas is not None:
        for fila, extra in zip(filas, propias):
            o, cruce = extra["o"], extra["cruce"]
            if cruce is None:
                continue
            tz = traza(
                factura=o["cxc"],
                codigo_objecion=o["codigo"],
                valor=o["valor"],
                cod_entidad="",
                desc_entidad=o["servicio"],
                unitario_entidad=o["reconocido"],
                observacion=o["motivo"],
                cruce=cruce,
            )
            # El reporte muestra el renglón que de verdad quedó en el archivo.
            escogido = extra.get("linea_completada")
            if escogido is None and fila["SLNSERPRO"]:
                escogido = next(
                    (
                        x
                        for x in (servicios_dgh or {}).get(o["cxc"], [])
                        if str(x.codigo) == str(fila["SLNSERPRO"])
                    ),
                    None,
                )
            if escogido is not None:
                tz["cod_dgh"] = escogido.codigo
                tz["servicio_dgh"] = escogido.descripcion
                tz["unitario_dgh"] = escogido.valor
            if extra["motivo_firme"]:
                # Camino determinista: el renglón está identificado, no supuesto.
                tz["motivos"] = (
                    f"{tz['motivos']}, {extra['motivo_firme']}"
                    if tz["motivos"]
                    else extra["motivo_firme"]
                )
                tz["confianza"] = "ALTA"
                tz["aviso"] = ""
            if extra["aviso_extra"]:
                tz["aviso"] = (
                    f"{tz['aviso']} — {extra['aviso_extra']}"
                    if tz["aviso"]
                    else extra["aviso_extra"]
                )
                if tz["confianza"] == "SIN CRUCE" and fila["SLNSERPRO"]:
                    tz["confianza"] = "MEDIA"
            trazas.append(tz)
    return filas


def avisos_del_lote(objeciones: list[dict], avisar=None) -> list[str]:
    """Lo que no cuadra en el archivo de la entidad, para que el auditor lo vea.

    No cambia nada: los valores van tal como los mandó la UT (regla 5). Mira
    tres cosas: el código de glosa con forma inválida, el «VALOR GLOSA $x» del
    texto que no coincide con la columna, y los motivos que nombran varios
    servicios.
    """
    avisos: list[str] = []
    for o in objeciones:
        if not grupo_de_codigo(o["codigo"]):
            avisos.append(
                f"fila {o['fila_excel']} · {o['cxc']}: el código de glosa "
                f"«{o['codigo']}» no tiene forma válida del Manual Único "
                f"(dos letras + cuatro dígitos). DGH puede rechazarlo. "
                f"Valor ${o['valor']:,}"
            )
        if o["valor_en_texto"] and o["valor_en_texto"] != o["valor"]:
            avisos.append(
                f"fila {o['fila_excel']} · {o['cxc']}: la columna dice "
                f"${o['valor']:,} y el texto dice ${o['valor_en_texto']:,} "
                f"(diferencia ${o['valor'] - o['valor_en_texto']:,}). Se dejó el "
                "de la columna; confirmar con la UT."
            )
    if avisar is not None:
        for a in avisos:
            avisar(f"  ⚠ {a}")
    return avisos


# ─── Escritura ───────────────────────────────────────────────────────────────


def escribir_objeciones(filas: list[dict], salida: Path) -> None:
    """Un .xlsx con hoja OBJECIONES y las 16 columnas del formato."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "OBJECIONES"
    fill_hdr = PatternFill("solid", fgColor="1F4E78")
    font_hdr = Font(bold=True, color="FFFFFF")
    for col, nombre in enumerate(COLUMNAS_OBJECIONES, start=1):
        c = ws.cell(row=1, column=col, value=nombre)
        c.fill = fill_hdr
        c.font = font_hdr

    for i, fila in enumerate(filas, start=2):
        for col, nombre in enumerate(COLUMNAS_OBJECIONES, start=1):
            celda = ws.cell(row=i, column=col, value=fila.get(nombre))
            celda.number_format = FORMATOS[nombre]

    ws.freeze_panes = "A2"
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(salida))


def escribir_por_factura(filas: list[dict], carpeta: Path, prefijo: str) -> list[Path]:
    """Un archivo por factura; cada uno reinicia su CDCONSEC en 1."""
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for fila in filas:
        por_factura[fila["CRNCXC"]].append(fila)
    generados = []
    for cxc, grupo in sorted(por_factura.items()):
        destino = carpeta / f"{prefijo}_{cxc}.xlsx"
        escribir_objeciones([{**f, "CDCONSEC": "1"} for f in grupo], destino)
        generados.append(destino)
    logger.info("  %d archivo(s) por factura.", len(generados))
    return generados


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (usá YYYY-MM-DD, p. ej. 2026-10-01)", texto)
        sys.exit(2)


PREFIJO_DEFAULT = "OBJECIONES_NORSALUD"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--entrada", type=Path, required=True, help="Excel de glosas de UT NORSALUD")
    ap.add_argument("--hoja", default=None, help="Hoja del archivo (por defecto DETALLE_GLOSA)")
    ap.add_argument(
        "--salida",
        type=Path,
        required=True,
        help="Carpeta destino, o archivo .xlsx si se usa --consolidado",
    )
    ap.add_argument("--consolidado", action="store_true", help="Un solo Excel con todo")
    ap.add_argument(
        "--prefijo", default=PREFIJO_DEFAULT, help="Prefijo de los archivos por factura"
    )
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        default=None,
        help="Export de servicios facturados del DGH: UT NORSALUD no manda el servicio "
        "en ninguna columna, así que sin esto SLNSERPRO sale vacío en todo el archivo",
    )
    ap.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="Excel de trabajo con el detalle del cruce (hojas CRUCE, REVISAR y RESUMEN). "
        "Requiere --servicios-dgh",
    )
    ap.add_argument(
        "--dejar-vacias",
        action="store_true",
        help="Entrega el archivo tal como salió del cruce, sin completar las celdas que "
        "no resolvió. DGH rechaza el archivo así: es sólo para revisar el cruce",
    )
    ap.add_argument("--fecha", default=None, help="Fecha de la objeción (YYYY-MM-DD)")
    ap.add_argument("--log", type=Path, default=None, help="Guarda un log adicional a archivo")
    args = ap.parse_args(argv)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", handlers=handlers
    )

    if not args.entrada.is_file():
        logger.error("No existe el archivo de entrada: %s", args.entrada)
        return 1
    if args.reporte_cruce is not None and args.servicios_dgh is None:
        logger.error("--reporte-cruce necesita --servicios-dgh (es el detalle de ese cruce).")
        return 1

    servicios_dgh = None
    if args.servicios_dgh is not None:
        if not args.servicios_dgh.is_file():
            logger.error("No existe el export del DGH: %s", args.servicios_dgh)
            return 1
        logger.info("Leyendo servicios facturados del DGH: %s", args.servicios_dgh.name)
        try:
            servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
        except ValueError as e:
            logger.error(str(e))
            return 1
        logger.info(
            "  %d renglones de servicio en %d factura(s).",
            sum(len(v) for v in servicios_dgh.values()),
            len(servicios_dgh),
        )
    else:
        logger.warning(
            "Sin --servicios-dgh no hay de dónde sacar el servicio: UT NORSALUD no lo "
            "manda en ninguna columna. El archivo saldrá con SLNSERPRO vacío y DGH lo "
            "rechaza."
        )

    logger.info("Leyendo glosas de UT NORSALUD: %s", args.entrada.name)
    omitidos: list[dict] = []
    try:
        objeciones = leer_norsalud(args.entrada, args.hoja, omitidos)
    except ValueError as e:
        logger.error(str(e))
        return 1
    if not objeciones:
        logger.error("No se encontró ninguna objeción en %s", args.entrada.name)
        return 1
    for aviso in avisos_de_omitidos(omitidos, sum(o["valor"] for o in objeciones)):
        logger.warning("  ⚠ %s", aviso)

    faltan_factura = [o for o in objeciones if o["cxc"] not in (servicios_dgh or {})]
    if servicios_dgh is not None and faltan_factura:
        logger.warning(
            "  ⚠ %d objeción(es) de facturas que NO están en el export del DGH: su "
            "SLNSERPRO no se puede llenar (facturas %s).",
            len(faltan_factura),
            ", ".join(sorted({o["cxc"] for o in faltan_factura})[:8]),
        )

    trazas: list[dict] = []
    filas = construir_filas(
        objeciones, _parse_fecha(args.fecha), servicios_dgh, trazas, completar=not args.dejar_vacias
    )

    if servicios_dgh is not None:
        cuenta = {
            k: sum(1 for t in trazas if t["confianza"] == k)
            for k in ("ALTA", "MEDIA", "BAJA", "SIN CRUCE")
        }
        logger.info(
            "    ALTA=%d  MEDIA=%d  BAJA=%d  SIN CRUCE=%d",
            cuenta["ALTA"],
            cuenta["MEDIA"],
            cuenta["BAJA"],
            cuenta["SIN CRUCE"],
        )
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
    for aviso in avisos_de_valor(revision, servicios_dgh):
        logger.warning("  ⚠ %s", aviso)
    avisos_del_lote(objeciones, avisar=logger.warning)

    facturas = sorted({o["cxc"] for o in objeciones})
    if args.consolidado:
        escribir_objeciones(filas, args.salida)
        logger.info(
            "\nConsolidado: %d objeciones de %d factura(s) → %s",
            len(filas),
            len(facturas),
            args.salida,
        )
    else:
        escribir_por_factura(filas, args.salida, args.prefijo)
        logger.info("\nArchivos de UT NORSALUD en: %s", args.salida)

    if args.reporte_cruce is not None:
        escribir_reporte_cruce(trazas, args.reporte_cruce, entidad="UT NORSALUD")
        pendientes = sum(1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
        logger.info(
            "Detalle del cruce: %s (%d renglón(es) en la hoja REVISAR).",
            args.reporte_cruce,
            pendientes,
        )

    logger.info(
        "  Facturas: %d  |  Objeciones: %d  |  Valor glosado total: $%s",
        len(facturas),
        len(filas),
        f"{sum(o['valor'] or 0 for o in objeciones):,}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
