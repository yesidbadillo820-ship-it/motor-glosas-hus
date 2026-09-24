"""organizar_objeciones_adres_base.py — Glosas del ADRES ya codificadas →
formato OBJECIONES de DGH (16 columnas).

Hermano de `organizar_objeciones_adres.py`, para la OTRA forma en que llega el
trabajo del ADRES.

    organizar_objeciones_adres.py       ← el Excel «ADRES DANIEL» crudo:
                                          Cod Elemento, CODIGO NUMERICO,
                                          Valor Glosado, VALOR ACEPTADO, y el
                                          auditor clasificando cada renglón.

    organizar_objeciones_adres_base.py  ← la BASE_PARA_GLOSAS_CODIFICADA, que
    (este bot)                            es lo mismo pero YA codificado por el
                                          área: cuatro columnas y el código del
                                          Manual Único puesto.

La BASE trae cuatro columnas:

    FACTURA | CODIGO | VALOR GLOSA | OBSERVACION

y el servicio del que habla la glosa **viene dentro del texto** de la
observación, no en una columna propia:

    4302- La reclamación presenta mayor valor en consulta
    -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
                     ╰──┬──╯ ╰────────┬────────╯
                   código SOAT    descripción

MAPEO (BASE → 16 columnas):

    CRNCXC     ← FACTURA               (HUS405315 → HUS0000405315, 10 dígitos)
    CRNCONOBJ  ← CODIGO                 ya viene limpio del Manual Único
                                        (TA0201, SO6101, CL0801…)
    CROVALOBJ  ← VALOR GLOSA
    CRDOBSERV  ← "<CODIGO> <OBSERVACION>$<valor>"
    SLNSERPRO  ← el código SOAT que la glosa nombra (39145, 21102…)
    CTNCENCOS  ← SIEMPRE vacía (regla fija del área)
    CROTIPOBJ  ← por factura: sólo TA/FA/SO/AU/CO → 0, sólo CL → 1, mezcla → 2
    CDFECDOC / CROFECOBJ ← --fecha (default: hoy)
    CDCONSEC   ← consecutivo por factura
    CROCLAOBJ = 0, GENUSUARIO4 = '999', el resto vacío

**EN `SLNSERPRO` VA EL CÓDIGO SOAT**, el que la glosa nombra: 39145, 21102…
Para las cuentas del ADRES es lo que DGH espera, porque la cuenta por cobrar
tiene los servicios registrados por el tarifario SOAT y no por el CUPS del
hospital. Ponerle el CUPS —890793, 873313— hace que DGH rechace el archivo
entero con «la cuenta por cobrar no tiene asociado el servicio»; así se cayó el
cargue del 02-09-2026, las 41 filas.

El cruce contra el export del DGH se sigue haciendo, pero sólo para **mostrarle
al auditor a qué renglón facturado apunta cada glosa** y para los avisos. No
decide la celda.

USO:
    py organizar_objeciones_adres_base.py \
        --base    "BASE_PARA_GLOSAS_CODIFICADA.xlsx" \
        --dgh     "SERVICIOS_FACTURADOS_DGH.xlsx" \
        --saldos  "SALDOS_ADRES_DGH.xlsx" \
        --salida  "C:\\ADRES\\OBJECIONES"

INSTALACIÓN (una vez):
    py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import itertools
import json
import logging
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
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
    verificar_reglas,
)
from _dinero import a_entero  # noqa: E402

logger = logging.getLogger("objeciones_adres_base")

ENTIDAD = "ADRES"

# ─── El formato de 16 columnas (el mismo de todas las entidades) ─────────────

COLUMNAS: tuple[str, ...] = (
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
CDCONSEC_DEFAULT = 1

AVISO_REPARTIDO = "el bot movió esta glosa a otro renglón de la factura: confirmar"
AVISO_DEL_CRUCE = "el ADRES no le puso código: se tomó el del renglón facturado, confirmar"
MOTIVO_RECLAMACION = (
    "QUITADO del archivo: es la causal de la reclamación entera y repite el total "
    "del FURIPS encima del detalle"
)
MOTIVO_OTRA_CAUSAL = (
    "QUITADO del archivo: la factura cuadra con el ADRES dejando sólo {combo}; "
    "esta causal repite la misma plata"
)
MOTIVO_AJUSTADO = (
    "VALOR AJUSTADO de ${antes:,} a ${despues:,} para cuadrar con lo que reporta el ADRES"
)
AVISO_COMPLETADO = "celda completada por el bot, NO salió del cruce: confirmar el renglón"
AVISO_DE_LA_FACTURA = (
    "celda completada con un renglón de ESA factura (el cruce no la resolvió): confirmar"
)
AVISO_CAMBIADO = (
    "la cuenta por cobrar NO tiene el servicio que nombra la glosa: se cambió por uno "
    "que sí tiene. Confirmar"
)
AVISO_SIN_CUPO = (
    "la objeción no cabía en el servicio que tenía: se movió a otro de la misma "
    "factura con cupo. Confirmar"
)
AVISO_PARTIDO = (
    "la glosa es por más de lo que vale cualquier servicio suelto: se repartió "
    "entre varios de la misma factura. Confirmar"
)
AVISO_SIN_SERVICIO = (
    "la glosa no nombra ningún servicio (es de la reclamación completa): no hay contra qué cruzar"
)

AVISO_LO_DICE_DGH = (
    "DGH rechazó en esta cuenta la traducción del manual: va el código que nombra "
    "la glosa, que DGH sí aceptó. Confirmar"
)

# Lo más que se aparta el valor de un renglón del export del que DGH dice
# tener, para darlo por el mismo servicio redondeado distinto. Los casos
# medidos son de 1 y 2 pesos (cantidad × unitario redondeado a otro lado).
TOLERANCIA_REDONDEO = 100

# ─── Lectura de la BASE ──────────────────────────────────────────────────────

COLUMNAS_BASE: dict[str, set[str]] = {
    "factura": {"FACTURA", "NRO FACTURA", "NRO_FACTURA", "NUMERO FACTURA", "NUMERO_FACTURA"},
    "codigo": {"CODIGO", "CODIGO GLOSA", "CODIGO_GLOSA", "COD GLOSA"},
    "valor": {"VALOR GLOSA", "VALOR_GLOSA", "VALOR GLOSADO", "VALOR"},
    "observacion": {"OBSERVACION", "OBSERVACIONES", "DETALLE", "OBSERVACION GLOSA"},
}
# Índices fijos de respaldo (layout de BASE_PARA_GLOSAS_CODIFICADA.xlsx).
IDX_FALLBACK = {"factura": 0, "codigo": 1, "valor": 2, "observacion": 3}


def _norm_header(h: object) -> str:
    s = unicodedata.normalize("NFKD", str(h or "").strip().upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.replace("_", " ").split())


def resolver_columnas(headers: list[object]) -> dict[str, int]:
    """{clave: índice} por nombre de encabezado; lo que no se reconozca cae al
    índice fijo del layout conocido."""
    normalizados = [_norm_header(h) for h in headers]
    idx: dict[str, int] = {}
    for clave, alias in COLUMNAS_BASE.items():
        for i, h in enumerate(normalizados):
            if h in {_norm_header(a) for a in alias}:
                idx[clave] = i
                break
        else:
            idx[clave] = IDX_FALLBACK[clave]
    return idx


def _celda(fila: tuple, idx: dict[str, int], clave: str) -> object:
    i = idx.get(clave)
    return fila[i] if i is not None and i < len(fila) else None


# El ADRES manda la observación en dos formas, y las dos hay que leerlas.
#
# FORMA A (paquete 31073, septiembre): el servicio va en la mitad y el texto
# cierra con el valor.
#
#   … -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
#      ╰────┬───────╯ ╰─┬─╯ ╰────────┬──────────╯
#          tipo       código      descripción
#
# FORMA B (paquete de septiembre 21): al revés — el nombre primero y el código
# de último, sin el valor al final.
#
#   SE GLOSA--Terapia física, sesión-Procedimientos-29112
#              ╰──────┬──────────╯ ╰────┬───────╯ ╰─┬─╯
#                 descripción          tipo       código
#
# La forma B se ancla en el TIPO, que es un vocabulario cerrado, y no en los
# guiones: los códigos de medicamento traen guión adentro («29523-4») y contarlos
# de atrás para adelante los partiría en dos.
TIPOS_ELEMENTO: tuple[str, ...] = (
    "Procedimientos",
    "Medicamentos",
    "Dispositivos Médicos",
    "Material de Osteosíntesis",
    "Insumo",
    "Insumos",
    "No incluido manual tarifario",
    "Reclamacion",
    "Reclamación",
)

# Forma A. El `.*` del principio es GOLOSO a propósito: manda el ÚLTIMO corte
# posible, que es el del servicio. Sin él, en
# «4308- mayor valor-Procedimientos-21102-…» el primer corte también calza y el
# código sale como «Procedimientos-21102». En el lote del 17-09 no se notó por
# pura casualidad —el texto de la causal era más largo que el tope del grupo
# `tipo`— y en el siguiente habría salido mal.
RE_SERVICIO = re.compile(
    r".*-(?P<tipo>[^-]{3,40})"
    r"-(?P<codigo>[A-Za-z0-9.]{3,30})"
    r"-(?P<desc>[^-].*?)"
    r"\s*\.\s*\.\s*POR\s+VALOR",
    re.IGNORECASE | re.DOTALL,
)

# Forma B, anclada al final del texto y al vocabulario de tipos. El código puede
# venir vacío: los dispositivos médicos, los insumos y el material de
# osteosíntesis no tienen código en el tarifario SOAT, y las causales de la
# reclamación entera («-Reclamacion-») no nombran servicio ninguno.
RE_SERVICIO_FINAL = re.compile(
    r"-(?P<desc>[^-]*)"
    r"-(?P<tipo>" + "|".join(re.escape(t) for t in TIPOS_ELEMENTO) + r")"
    r"-(?P<codigo>[A-Za-z0-9.\-]*)\s*$",
    re.IGNORECASE,
)


def servicio_de_la_observacion(texto: object) -> tuple[str, str]:
    """(código del tarifario, descripción) que la observación dice haber glosado.

    Cadenas vacías cuando la glosa no habla de un servicio (las causales de la
    reclamación completa) o cuando el texto no trae la forma esperada.
    """
    t = str(texto or "")
    m = RE_SERVICIO.search(t) or RE_SERVICIO_FINAL.search(t)
    if not m:
        return "", ""
    return m.group("codigo").strip(), " ".join(m.group("desc").split())


# ─── CROTIPOBJ: se decide por FACTURA, no por renglón ────────────────────────

GRUPOS_MANUAL = ("CL", "SO", "TA", "FA", "CO", "AU")
GRUPO_CLINICO = "CL"


def grupo_de_codigo(codigo: object) -> str:
    """El grupo del Manual Único que lleva el código de la glosa: TA0201 → TA.

    Cadena vacía si el código no tiene la forma de dos letras + dígitos.
    """
    texto = _norm_header(codigo).replace(" ", "")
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


def construir_crdobserv(codigo: str, observacion: str, valor: int) -> str:
    """El texto de la objeción con la forma que usa DGH: «<código> <causal>$<valor>»."""
    partes = [p for p in (codigo.strip(), " ".join(str(observacion or "").split())) if p]
    return " ".join(partes) + f"${valor}"


# ─── Saldos: la objeción no puede pasarse del saldo de la factura ────────────


def leer_saldos(ruta: Path) -> dict[str, int]:
    """{factura: saldo} del Excel de saldos del ADRES (Número Factura | SALDO)."""
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        filas = ws.iter_rows(values_only=True)
        next(filas, None)  # el encabezado
        return {
            factura_larga(str(f[0]).strip()): a_entero(f[1])
            for f in filas
            if f and f[0] not in (None, "")
        }
    finally:
        wb.close()


def avisos_de_saldo(registros: list[dict], saldos: dict[str, int]) -> list[str]:
    """Facturas donde el ADRES objeta MÁS de lo que la factura tiene de saldo.

    **No cambia el archivo**: el archivo lleva el 100% de los renglones, como
    manda la regla del área. Sólo le avisa al auditor para que lo reclame.
    """
    if not saldos:
        return []
    objetado: dict[str, int] = defaultdict(int)
    for r in registros:
        objetado[str(r.get("CRNCXC") or "")] += int(r.get("CROVALOBJ") or 0)
    avisos: list[str] = []
    for factura, suma in sorted(objetado.items()):
        saldo = saldos.get(factura)
        if saldo is not None and suma > saldo:
            avisos.append(
                f"{factura}: el ADRES objeta ${suma:,} y la factura tiene saldo ${saldo:,} "
                f"— ${suma - saldo:,} de más. Revisar si glosaron dos veces el mismo renglón."
            )
    return avisos


def avisos_de_repetido(registros: list[dict]) -> list[str]:
    """Facturas donde MÁS DE UNA objeción terminó sobre el mismo servicio.

    Puede ser legítimo —al mismo renglón le caen una glosa de tarifa y una
    clínica— pero también es la forma en que se ve un cruce que erró: dos
    glosas distintas empujadas al único servicio que el nombre alcanzó a
    tocar. `avisos_de_valor()` sólo lo ve cuando la plata se pasa de lo
    facturado, y las glosas de cien pesos nunca se pasan.

    **No cambia el archivo.** Sólo avisa.
    """
    juntos: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in registros:
        cod = str(r.get("SLNSERPRO") or "").strip()
        if cod:
            juntos[(str(r.get("CRNCXC") or ""), cod)].append(str(r.get("CRNCONOBJ") or ""))
    avisos: list[str] = []
    for (factura, cod), codigos in sorted(juntos.items()):
        if len(codigos) > 1:
            avisos.append(
                f"{factura} · servicio {cod}: {len(codigos)} objeciones sobre el mismo "
                f"renglón ({', '.join(sorted(codigos))}). Verificar que el cruce no haya "
                "empujado dos glosas al mismo servicio."
            )
    return avisos


def completar_codigos_soat(
    registros: list[dict],
    trazas: list[dict],
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> int:
    """Llena las celdas que quedaron sin código SOAT. DGH no las acepta vacías.

    Sólo les falta a las glosas que **no nombran ningún servicio**: las causales
    de la reclamación entera («2103- Existe inconsistencia entre el formulario
    de reclamación y los soportes -Reclamacion--»). Para ésas se usa el código
    SOAT que nombran **las otras glosas de esa misma factura**, y sólo si es uno
    solo: la glosa habla de la reclamación, y la reclamación es por ese
    servicio. Si la factura no tiene otro código, o tiene varios, la celda se
    queda como está y el renglón sale listado para que el auditor lo ponga.

    No inventa nada: el código sale de la propia BASE, de un renglón de la misma
    factura. Cada celda llenada así queda marcada en `REVISAR`.
    """
    por_factura: dict[str, set[str]] = defaultdict(set)
    for r in registros:
        if r["SLNSERPRO"]:
            por_factura[r["CRNCXC"]].add(str(r["SLNSERPRO"]))

    llenadas = 0
    for reg, tz in zip(registros, trazas):
        if reg["SLNSERPRO"]:
            continue
        candidatos = por_factura.get(reg["CRNCXC"], set())
        candidatos -= (veredicto or {}).get(str(reg["CRNCXC"]), {}).get("mal", set())
        if len(candidatos) != 1:
            continue
        codigo = next(iter(candidatos))
        reg["SLNSERPRO"] = codigo
        llenadas += 1
        tz["cod_entidad"] = codigo
        tz["confianza"] = "BAJA"
        tz["motivos"] = "completado: el único código SOAT que nombra esta factura"
        tz["aviso"] = f"{AVISO_COMPLETADO} → {codigo}"
    return llenadas


def leer_homologador_cups_soat(ruta: Path) -> dict[str, str]:
    """{CUPS: código SOAT} del *Homologador Gold Standard CUPS→SOAT 2026*.

    **Es el respaldo del manual, no su reemplazo.** Donde los dos dicen cosas
    distintas manda el `MANUAL_SOAT_UVB` —lo decidió el área el 22-09-2026, y
    los números le dan la razón: de los 124 códigos que DGH rechazó, la
    traducción del manual acierta 30 veces y la del homologador ninguna—. Pero
    el manual tiene huecos, y ahí sí sirve: el `053114` del bloqueo simpático
    no está en el manual y el homologador lo da como `1503`. Sin él, la
    `HUS0000462534` se quedaba sin cupo para $3.488.200.

    La hoja `CUPS` trae la cabecera en la fila 6 y el resto son datos.
    """
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        ws = wb["CUPS"] if "CUPS" in wb.sheetnames else wb.worksheets[0]
        filas = ws.iter_rows(values_only=True)
        cabecera: list[str] = []
        for fila in filas:  # la cabecera no está en la primera fila
            posible = [_norm_header(c) for c in (fila or ())]
            if "CUPS VIGENTE" in posible and "CODIGO SOAT" in posible:
                cabecera = posible
                break
        if not cabecera:
            logger.error("El homologador no trae las columnas CUPS VIGENTE y Código SOAT.")
            raise SystemExit(2)
        i_cups = cabecera.index("CUPS VIGENTE")
        i_soat = cabecera.index("CODIGO SOAT")
        mapa: dict[str, str] = {}
        for f in filas:
            if not f or len(f) <= max(i_cups, i_soat):
                continue
            cups, soat = str(f[i_cups] or "").strip(), str(f[i_soat] or "").strip()
            if cups and soat and soat != ";":
                mapa.setdefault(cups, soat)
        return mapa
    finally:
        wb.close()


def leer_veredicto_dgh(rutas: list[Path]) -> dict[str, dict[str, set[str]]]:
    """Lo que DGH ya dijo, factura por factura, en los archivos de errores.

    **Es la única fuente que de verdad sabe qué tiene cada cuenta por cobrar.**
    El export de servicios facturados NO lo es: el archivo de errores del
    21-09-2026 rechazó 65 códigos que estaban en ese export, uno por uno.

    Cada archivo de errores es el archivo que se subió con una columna más,
    `MensajeValidacion`: vacía si DGH aceptó el renglón, y con el motivo si lo
    rechazó. De ahí salen dos listas por factura — lo que acepta y lo que
    rechaza —, y el veredicto es del **código**, no del renglón: en los 1.607
    renglones de los dos archivos no hay un solo código aceptado en una factura
    y rechazado en otra.
    """
    from openpyxl import load_workbook

    veredicto: dict[str, dict[str, set[str]]] = defaultdict(lambda: {"ok": set(), "mal": set()})
    for ruta in rutas:
        wb = load_workbook(str(ruta), read_only=True, data_only=True)
        try:
            ws = wb.worksheets[0]
            filas = ws.iter_rows(values_only=True)
            cabecera = [_norm_header(c) for c in (next(filas, ()) or ())]
            try:
                i_fac = cabecera.index("CRNCXC")
                i_ser = cabecera.index("SLNSERPRO")
                i_msg = cabecera.index("MENSAJEVALIDACION")
            except ValueError:
                logger.error(
                    "%s no parece un archivo de errores de DGH: le faltan CRNCXC, "
                    "SLNSERPRO o MensajeValidacion. Si es el de la hoja "
                    "VALIDACIONIMPORTACION (los errores al GRABAR), va con "
                    "--errores-al-grabar junto con el archivo que se subió.",
                    ruta.name,
                )
                raise SystemExit(2) from None
            for f in filas:
                if not f or len(f) <= max(i_fac, i_ser, i_msg) or not f[i_fac]:
                    continue
                factura = factura_larga(str(f[i_fac]).strip())
                servicio = str(f[i_ser] or "").strip()
                if not servicio:
                    continue
                donde = "mal" if str(f[i_msg] or "").strip() else "ok"
                veredicto[factura][donde].add(servicio)
        finally:
            wb.close()
    return dict(veredicto)


RE_VALOR_DEL_SERVICIO = re.compile(r"valor del servicio\s*\(\s*([\d.,]+)\s*\)", re.IGNORECASE)


def leer_valores_de_dgh(pares: list[tuple[Path, Path]]) -> dict[str, set[int]]:
    """{factura: lo que DGH dijo que valen sus servicios} en los errores al GRABAR.

    Cuando DGH rechaza al grabar, su hoja `VALIDACIONIMPORTACION` dice
    «El VALOR OBJECION no puede ser mayor al valor del servicio (82.234,00)».
    Ese número es **el valor que el servicio tiene en la cuenta por cobrar**, y
    no siempre es el del export: en la `HUS0000466660` la bomba de infusión
    `FMQ0158` vale $82.236 en el export y $82.234 en DGH. El archivo del
    22-09-2026 la objetó por $82.236 —$2 de más— y DGH dejó la factura entera
    por fuera.

    La hoja no trae la factura, sólo el `Documento` (el `CDCONSEC`); por eso
    cada archivo de errores va con el archivo que se subió, que dice qué
    factura es cada documento. `pares` = [(errores, subido), …].
    """
    from openpyxl import load_workbook

    valores: dict[str, set[int]] = defaultdict(set)
    for errores, subido in pares:
        documentos: dict[str, str] = {}
        wb = load_workbook(str(subido), read_only=True, data_only=True)
        try:
            filas = wb.worksheets[0].iter_rows(values_only=True)
            cabecera = [_norm_header(c) for c in (next(filas, ()) or ())]
            try:
                i_doc = cabecera.index("CDCONSEC")
                i_fac = cabecera.index("CRNCXC")
            except ValueError:
                logger.error(
                    "%s no parece un archivo de OBJECIONES: le falta CDCONSEC o CRNCXC.",
                    subido.name,
                )
                raise SystemExit(2) from None
            for f in filas:
                if f and len(f) > max(i_doc, i_fac) and f[i_doc] is not None and f[i_fac]:
                    documentos[str(f[i_doc]).strip()] = factura_larga(str(f[i_fac]).strip())
        finally:
            wb.close()

        wb = load_workbook(str(errores), read_only=True, data_only=True)
        try:
            filas = wb.worksheets[0].iter_rows(values_only=True)
            cabecera = [_norm_header(c) for c in (next(filas, ()) or ())]
            try:
                i_doc = cabecera.index("DOCUMENTO")
                i_msg = cabecera.index("MENSAJEVALIDACION")
            except ValueError:
                logger.error(
                    "%s no parece un archivo de errores al grabar de DGH: le falta "
                    "Documento o MensajeValidacion.",
                    errores.name,
                )
                raise SystemExit(2) from None
            for f in filas:
                if not f or len(f) <= max(i_doc, i_msg) or f[i_doc] is None:
                    continue
                factura = documentos.get(str(f[i_doc]).strip())
                m = RE_VALOR_DEL_SERVICIO.search(str(f[i_msg] or ""))
                if factura and m:
                    valores[factura].add(a_entero(m.group(1)))  # «82.234,00» → 82234
        finally:
            wb.close()
    return dict(valores)


def ajustar_al_valor_de_dgh(
    servicios_dgh: dict[str, list[LineaDgh]] | None, valores: dict[str, set[int]]
) -> list[str]:
    """Baja al valor de DGH el renglón del export que DGH tiene por menos.

    Por cada valor que DGH dijo (ver `leer_valores_de_dgh`): si un renglón de
    esa factura ya vale eso, el export está bien y no se toca nada. Si no, se
    busca el renglón que vale **un poco más** —hasta `TOLERANCIA_REDONDEO`
    pesos—, que es el mismo servicio redondeado distinto, y se le pone el valor
    de DGH. Si hay dos o más que podrían ser, no se adivina: se avisa y no se
    toca ninguno. Nunca se sube un valor —objetar de menos no lo rechaza DGH—.

    Cambia las líneas en su sitio y devuelve los avisos para el auditor.
    """
    avisos: list[str] = []
    for factura, dichos in sorted(valores.items()):
        lineas = (servicios_dgh or {}).get(factura, [])
        for valor in sorted(dichos):
            if not lineas or any(x.valor == valor for x in lineas):
                continue
            cerca = [x for x in lineas if 0 < x.valor - valor <= TOLERANCIA_REDONDEO]
            if len(cerca) > 1:
                avisos.append(
                    f"{factura}: DGH dice que un servicio vale ${valor:,} y {len(cerca)} "
                    f"renglones del export podrían ser; no se tocó ninguno."
                )
                continue
            if cerca:
                x = cerca[0]
                avisos.append(
                    f"{factura}: {x.codigo} {x.descripcion} vale ${x.valor:,} en el export "
                    f"y ${valor:,} en DGH; se objeta lo de DGH."
                )
                x.valor = valor
    return avisos


def _codigos_de_la_cuenta(
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    manual: dict[str, str] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> dict[str, set[str]]:
    """{factura: los códigos que su cuenta por cobrar SÍ tiene en DGH}.

    Son dos: los del export de esa factura y su traducción al tarifario SOAT.
    El archivo de errores del 18-09-2026 lo dejó medido sobre 927 renglones
    cargados: de los 408 que llevaban un código del export pasaron **los 408**;
    de los 368 que llevaban su traducción del manual pasaron **los 368**; y de
    los 146 que llevaban cualquier otra cosa **no pasó ninguno**, todos con el
    mismo mensaje — «la cuenta por cobrar no tiene asociado el servicio».
    """
    manual = manual or {}
    buenos: dict[str, set[str]] = defaultdict(set)
    for factura, lineas in (servicios_dgh or {}).items():
        for linea in lineas:
            buenos[factura].add(str(linea.codigo))
            if str(linea.codigo) in manual:
                buenos[factura].add(manual[str(linea.codigo)])
    # Donde DGH ya dio su veredicto, manda el veredicto: lo que aceptó es
    # bueno aunque no esté en el export, y lo que rechazó no lo es aunque sí
    # esté. Es el único dato que sabe de verdad qué tiene la cuenta.
    for factura, dicho in (veredicto or {}).items():
        buenos[factura] |= dicho.get("ok", set())
        buenos[factura] -= dicho.get("mal", set())
    return buenos


def _mejor_renglon(
    lineas: list[LineaDgh],
    descripcion: str,
    valor: int,
    usos: dict[tuple[str, str], int],
    factura: str,
    manual: dict[str, str] | None = None,
    prohibidos: set[str] | None = None,
) -> tuple[LineaDgh, str, str]:
    """El renglón de la factura que mejor encaja con lo que dice la glosa.

    Por puntaje: palabras compartidas con el nombre que trae la glosa (2
    puntos) y valor exacto (1 punto). Entre iguales manda el menos cargado
    —dos glosas no se amontonan en un renglón mientras quede otro libre— y
    luego el de más valor. Devuelve el renglón y el porqué, para `REVISAR`.
    """
    manual = manual or {}
    prohibidos = prohibidos or set()
    mias = palabras_desc(norm_desc(descripcion))

    def soat(linea: LineaDgh) -> str:
        """El código que se escribe: el del tarifario, no el del hospital.

        Lo enseñó el archivo de errores del 21-09-2026: el bot venía poniendo
        el código del export tal cual —`221401` la nasosinuscopia, `10A004` la
        internación— y DGH los rechazó todos. El manual los traduce: `221401`
        es `18108`, `10A004` es `38134`.
        """
        return manual.get(str(linea.codigo), str(linea.codigo))

    def puntos(linea: LineaDgh) -> int:
        p = 0
        if mias and (mias & palabras_desc(norm_desc(linea.descripcion))):
            p += 2
        if valor and abs(linea.valor - valor) < 1:
            p += 1
        return p

    # Lo que DGH ya rechazó para esta factura no se vuelve a escribir.
    sirven = [x for x in lineas if soat(x) not in prohibidos] or list(lineas)
    elegido = max(sirven, key=lambda x: (puntos(x), -usos[(factura, soat(x))], x.valor))
    gano = puntos(elegido)
    if gano >= 3:
        motivo = "la glosa lo nombra y el valor del renglón coincide"
    elif gano == 2:
        motivo = "la glosa lo nombra"
    elif gano == 1:
        motivo = "el valor del renglón coincide con la glosa"
    else:
        motivo = "el renglón de más peso de la factura"
    return elegido, motivo, soat(elegido)


def _usos_por_renglon(registros: list[dict]) -> dict[tuple[str, str], int]:
    """Cuántas glosas carga ya cada renglón, para repartirlas y no amontonarlas."""
    usos: dict[tuple[str, str], int] = defaultdict(int)
    for r in registros:
        if r["SLNSERPRO"]:
            usos[(str(r["CRNCXC"]), str(r["SLNSERPRO"]))] += 1
    return usos


def cambiar_los_que_la_cuenta_no_tiene(
    registros: list[dict],
    trazas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    manual: dict[str, str] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> int:
    """Cambia el código que DGH va a rechazar por uno que la cuenta SÍ tiene.

    **La lección del archivo de errores del 18-09-2026.** Hasta ahora se daba
    por hecho que el código SOAT que la glosa nombra siempre servía. No es
    cierto: DGH sólo acepta un servicio que la **cuenta por cobrar de esa
    factura** tenga asociado, y de los 927 renglones de ese cargue rechazó 146
    —todos con código de la glosa que la cuenta no tenía—. Los 88 más repetidos
    son la familia quirúrgica: honorarios de cirujano, de anestesiólogo, de
    ayudantía y derechos de sala. El hospital no los registra como servicio
    aparte en la cuenta del ADRES, así que el 39006 de «Honorarios Cirujano
    Grupo 08» no existe para DGH por más que la glosa lo nombre.

    Lo que sí acepta está medido, sin una sola excepción en contra: un código
    del export del DGH de esa factura (408 de 408) o su traducción del manual
    del SOAT (368 de 368).

    Así que el código que no esté en ninguno de los dos se cambia por el
    renglón de **esa misma factura** que mejor encaja, y queda marcado en
    `REVISAR` con el servicio que la glosa nombraba, para que el auditor vea el
    cambio. La plata no se toca: sigue siendo la misma objeción por el mismo
    valor. Devuelve cuántos cambió.
    """
    if not servicios_dgh:
        return 0
    buenos = _codigos_de_la_cuenta(servicios_dgh, manual, veredicto)
    usos = _usos_por_renglon(registros)

    cambiados = 0
    for reg, tz in zip(registros, trazas):
        cod = str(reg["SLNSERPRO"] or "")
        factura = str(reg["CRNCXC"])
        if not cod or cod in buenos.get(factura, set()):
            continue
        lineas = servicios_dgh.get(factura, [])
        if not lineas:
            continue

        elegido, motivo, codigo = _mejor_renglon(
            lineas,
            tz.get("desc_entidad") or "",
            int(reg["CROVALOBJ"] or 0),
            usos,
            factura,
            manual,
            (veredicto or {}).get(factura, {}).get("mal"),
        )
        usos[(factura, codigo)] += 1
        reg["SLNSERPRO"] = codigo
        cambiados += 1

        tz["cod_dgh"] = elegido.codigo
        tz["servicio_dgh"] = elegido.descripcion
        tz["unitario_dgh"] = elegido.unitario
        tz["centro_costo"] = elegido.centro_costo
        tz["confianza"] = "BAJA"
        tz["motivos"] = f"cambiado: la cuenta no tiene el {cod} · {motivo}"
        tz["aviso"] = (
            f"{AVISO_CAMBIADO} → la glosa decía {cod}, va {codigo} {elegido.descripcion} ({motivo})"
        )
    return cambiados


def completar_de_la_factura(
    registros: list[dict],
    trazas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    manual: dict[str, str] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> int:
    """Último escalón: ninguna celda de servicio puede salir vacía.

    Lo dice la regla 3 del área: DGH rechaza el archivo entero si `SLNSERPRO`
    viene en blanco, así que lo que los escalones anteriores no resolvieron se
    completa con un servicio **de esa misma factura** y queda marcado en
    `REVISAR` para que el auditor lo confirme.

    Aquí llegan dos clases de renglón, los dos de verdad:

    * **La glosa nombra algo que el cruce no ubicó** — el dispositivo que el
      ADRES escribe con el nombre del proveedor («CAUCHO SUCCION 3M X 6.4 MM.
      REF LM-86-300») y el hospital con el suyo («TUBO SILICONADO PARA SUCCION
      SIN CANULA DE YANKAUER»). Ahí manda el valor: si un renglón de la factura
      vale exactamente lo glosado, ése es.
    * **La glosa no nombra nada** — las causales de la reclamación entera
      («formulario incompleto», «inconsistencia entre el formulario y los
      soportes»), que van por el total de la cuenta. Para ésas se toma el
      renglón de más peso de la factura.

    Se elige por puntaje entre los renglones que la factura SÍ tiene: palabras
    compartidas con lo que dice la glosa (2 puntos) y valor exacto (1 punto).
    Entre iguales, primero el menos cargado —dos glosas no se amontonan en un
    renglón mientras quede otro libre— y luego el de más valor. No se inventa
    nada: el código sale del export del DGH de esa factura, traducido al
    tarifario SOAT cuando el manual lo traduce. Devuelve cuántas llenó.
    """
    if not servicios_dgh:
        return 0
    manual = manual or {}
    usos = _usos_por_renglon(registros)

    llenadas = 0
    for reg, tz in zip(registros, trazas):
        if reg["SLNSERPRO"]:
            continue
        factura = str(reg["CRNCXC"])
        lineas = servicios_dgh.get(factura, [])
        if not lineas:
            continue

        elegido, motivo, codigo = _mejor_renglon(
            lineas,
            tz.get("desc_entidad") or "",
            int(reg["CROVALOBJ"] or 0),
            usos,
            factura,
            manual,
            (veredicto or {}).get(factura, {}).get("mal"),
        )
        usos[(factura, codigo)] += 1
        reg["SLNSERPRO"] = codigo
        llenadas += 1

        tz["cod_dgh"] = elegido.codigo
        tz["servicio_dgh"] = elegido.descripcion
        tz["unitario_dgh"] = elegido.unitario
        tz["centro_costo"] = elegido.centro_costo
        tz["confianza"] = "BAJA"
        tz["motivos"] = f"completado: {motivo}"
        tz["aviso"] = f"{AVISO_DE_LA_FACTURA} → {codigo} {elegido.descripcion} ({motivo})".strip()
    return llenadas


def repartir_por_capacidad(
    registros: list[dict],
    trazas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    manual: dict[str, str] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> tuple[list[dict], list[dict], int, int]:
    """Ningún servicio puede cargar más plata de la que vale.

    **La tercera cosa que DGH comprueba**, y la que tumbó el cargue del
    22-09-2026 con 49 mensajes:

        El VALOR OBJECION no puede ser mayor al valor del servicio (72.000,00).
        El TOTAL de conceptos objetados al servicio 35102 es mayor que el
        valor del servicio.

    Son dos reglas: **ningún renglón** puede objetar más de lo que vale su
    servicio, y **la suma de los renglones** que caen sobre el mismo servicio
    tampoco. El export del DGH trae ese valor —`Vr_SERVICIO`— y los importes
    que DGH reclamó coinciden con él uno a uno, así que es el cupo bueno.

    El reparto es por cupo, factura por factura:

    1. **Primero las glosas que nombran su servicio.** Si la glosa dice el
       código y el cupo alcanza, ahí se queda: ésa es la verdad del ADRES y no
       se mueve.
    2. **Después las demás, de mayor a menor**, que son las que el bot había
       colgado de algún renglón. Cada una va al servicio con cupo que mejor
       encaje: primero los que la glosa nombra por su nombre, luego el de más
       cupo libre.
    3. **Lo que no cabe en ningún servicio suelto se reparte entre varios.**
       Sólo les pasa a las causales de la reclamación entera —«formulario
       incompleto», «inconsistencia entre el formulario y los soportes»—, que
       son por el total de la cuenta y no por un servicio: en el lote del
       22-09 fueron 2 de 1.107. El renglón se parte en los que hagan falta,
       **la plata y la causal no cambian** (los pedazos suman exactamente lo
       mismo) y todos quedan marcados en `REVISAR`.

    Devuelve (registros, trazas, cuántas se movieron, cuántas se partieron).
    """
    if not servicios_dgh:
        return registros, trazas, 0, 0
    manual = manual or {}

    # El cupo es por código ya traducido al tarifario: dos renglones del DGH
    # pueden caer en el mismo código SOAT y su cupo se suma.
    cupo: dict[tuple[str, str], int] = defaultdict(int)
    nombre: dict[tuple[str, str], str] = {}
    for factura, lineas in servicios_dgh.items():
        tumbados = (veredicto or {}).get(factura, {}).get("mal", set())
        for linea in lineas:
            codigo = manual.get(str(linea.codigo), str(linea.codigo))
            if codigo in tumbados:
                continue
            cupo[(factura, codigo)] += linea.valor
            if len(linea.descripcion) > len(nombre.get((factura, codigo), "")):
                nombre[(factura, codigo)] = linea.descripcion

    libre = dict(cupo)
    por_factura: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(registros):
        por_factura[str(r["CRNCXC"])].append(i)

    movidas = partidas = 0
    nuevos: list[dict] = []
    nuevas_trazas: list[dict] = []
    for factura, indices in por_factura.items():
        servicios = [c for (f, c) in cupo if f == factura]
        if not servicios:
            for i in indices:
                nuevos.append(registros[i])
                nuevas_trazas.append(trazas[i])
            continue

        # Las que nombran su servicio primero, y entre ellas las más grandes:
        # son las que tienen derecho preferente a su renglón.
        def orden(i: int) -> tuple[int, int]:
            nombra = bool(trazas[i].get("cod_entidad")) and str(registros[i]["SLNSERPRO"]) == str(
                trazas[i].get("cod_entidad")
            )
            return (0 if nombra else 1, -int(registros[i]["CROVALOBJ"] or 0))

        for i in sorted(indices, key=orden):
            reg, tz = registros[i], trazas[i]
            valor = int(reg["CROVALOBJ"] or 0)
            actual = str(reg["SLNSERPRO"] or "")

            if valor <= libre.get((factura, actual), -1):
                libre[(factura, actual)] -= valor
                nuevos.append(reg)
                nuevas_trazas.append(tz)
                continue

            # 2) otro servicio de la misma factura con cupo
            mias = palabras_desc(norm_desc(tz.get("desc_entidad") or ""))
            caben = [c for c in servicios if libre.get((factura, c), 0) >= valor]
            if caben:
                # El que menos cupo le sobre: así los renglones grandes de la
                # factura quedan libres para las glosas grandes y hay que
                # partir muchas menos. (Con «el de más cupo» salían 326
                # partidas; con éste, un puñado.)
                elegido = min(
                    caben,
                    key=lambda c: (
                        not (mias & palabras_desc(norm_desc(nombre.get((factura, c), "")))),
                        libre[(factura, c)],
                    ),
                )
                libre[(factura, elegido)] -= valor
                movidas += 1
                reg["SLNSERPRO"] = elegido
                tz["confianza"] = "BAJA"
                tz["servicio_dgh"] = nombre.get((factura, elegido), "")
                tz["cod_dgh"] = elegido
                tz["motivos"] = f"movida por cupo: {actual} no tenía con qué"
                tz["aviso"] = (
                    f"{AVISO_SIN_CUPO} → estaba en {actual}, va en {elegido} "
                    f"{nombre.get((factura, elegido), '')}"
                )
                nuevos.append(reg)
                nuevas_trazas.append(tz)
                continue

            # 3) no cabe en ninguno: se reparte entre los que tengan cupo
            queda = valor
            pedazos: list[tuple[str, int]] = []
            for c in sorted(servicios, key=lambda c: -libre.get((factura, c), 0)):
                if queda <= 0:
                    break
                hay = libre.get((factura, c), 0)
                if hay <= 0:
                    continue
                toma = min(hay, queda)
                libre[(factura, c)] -= toma
                queda -= toma
                pedazos.append((c, toma))
            if queda > 0 and pedazos:  # no alcanzó: lo que falta va al primero
                pedazos[0] = (pedazos[0][0], pedazos[0][1] + queda)
            if not pedazos:  # nada que hacer: se deja como estaba
                nuevos.append(reg)
                nuevas_trazas.append(tz)
                continue

            partidas += 1
            for n, (c, monto) in enumerate(pedazos, start=1):
                copia = dict(reg)
                copia["SLNSERPRO"] = c
                copia["CROVALOBJ"] = monto
                tzc = dict(tz)
                tzc["valor"] = monto
                tzc["confianza"] = "BAJA"
                tzc["cod_dgh"] = c
                tzc["servicio_dgh"] = nombre.get((factura, c), "")
                tzc["motivos"] = f"repartida por cupo ({n} de {len(pedazos)})"
                tzc["aviso"] = (
                    f"{AVISO_PARTIDO} → pedazo {n} de {len(pedazos)}, "
                    f"${monto:,} en {c} {nombre.get((factura, c), '')}"
                )
                nuevos.append(copia)
                nuevas_trazas.append(tzc)

    return nuevos, nuevas_trazas, movidas, partidas


def valores_que_no_caben_en_el_servicio(
    registros: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    manual: dict[str, str] | None = None,
) -> list[str]:
    """La tercera comprobación de DGH, sobre el archivo TERMINADO.

    Ningún renglón objeta más de lo que vale su servicio, y la suma de los que
    caen sobre el mismo servicio tampoco.
    """
    if not servicios_dgh:
        return []
    manual = manual or {}
    cupo: dict[tuple[str, str], int] = defaultdict(int)
    for factura, lineas in servicios_dgh.items():
        for linea in lineas:
            cupo[(factura, manual.get(str(linea.codigo), str(linea.codigo)))] += linea.valor

    suma: dict[tuple[str, str], int] = defaultdict(int)
    for reg in registros:
        suma[(str(reg["CRNCXC"]), str(reg["SLNSERPRO"] or ""))] += int(reg["CROVALOBJ"] or 0)
    return [
        f"{f}:{c} objeta ${t:,} y el servicio vale ${cupo[(f, c)]:,}"
        for (f, c), t in sorted(suma.items())
        if (f, c) in cupo and t > cupo[(f, c)]
    ]


def codigos_que_la_cuenta_no_tiene(
    registros: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]] | None,
    manual: dict[str, str] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> list[str]:
    """Lo que DGH comprueba: que la cuenta por cobrar tenga ese servicio.

    Es la comprobación que faltaba y que costó 146 renglones el 18-09-2026. Se
    corre sobre el archivo TERMINADO: todo `SLNSERPRO` tiene que estar en el
    export del DGH de su factura o ser su traducción del manual del SOAT.
    """
    if not servicios_dgh:
        return []
    buenos = _codigos_de_la_cuenta(servicios_dgh, manual, veredicto)
    malos: list[str] = []
    for reg in registros:
        cod = str(reg.get("SLNSERPRO") or "")
        factura = str(reg["CRNCXC"])
        if cod and factura in buenos and cod not in buenos[factura]:
            malos.append(f"{factura}:{cod}")
    return malos


def codigos_que_no_nombra_la_glosa(
    registros: list[dict],
    trazas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]] | None = None,
    manual: dict[str, str] | None = None,
) -> list[str]:
    """La comprobación que reemplaza a «el código existe en el export del DGH».

    Para el ADRES la regla de no inventar se lee así: **todo `SLNSERPRO` escrito
    tiene que ser un código SOAT que salga de la propia BASE** — el que nombra
    esa glosa, o el único que nombran las otras glosas de su factura. Se
    comprueba sobre el archivo terminado, igual que las demás.
    """
    por_factura: dict[str, set[str]] = defaultdict(set)
    for reg, tz in zip(registros, trazas):
        if tz.get("cod_entidad"):
            por_factura[reg["CRNCXC"]].add(str(tz["cod_entidad"]))

    # Los códigos que el export del DGH tiene para cada factura también son
    # fuente legítima: son los renglones que esa factura facturó de verdad.
    manual = manual or {}
    del_dgh: dict[str, set[str]] = defaultdict(set)
    for factura, lineas in (servicios_dgh or {}).items():
        for linea in lineas:
            del_dgh[factura].add(linea.codigo)
            if linea.codigo in manual:
                del_dgh[factura].add(manual[linea.codigo])

    malos: list[str] = []
    for reg, tz in zip(registros, trazas):
        cod = str(reg.get("SLNSERPRO") or "")
        if not cod:
            continue
        factura = str(reg["CRNCXC"])
        if cod == str(tz.get("cod_entidad") or ""):
            continue
        if cod in por_factura.get(factura, set()) or cod in del_dgh.get(factura, set()):
            continue
        malos.append(f"{factura}:{cod}")
    return malos


def leer_manual_soat(ruta: Path) -> dict[str, str]:
    """{código del hospital: código SOAT} del MANUAL_SOAT_UVB.

    El manual amarra las dos formas de nombrar el mismo servicio: la columna
    `SERVICIO IPS` es como lo llama el hospital (890793, 931001) y `CODIGO_SOAT`
    es como lo llama el tarifario (39145, 29112). Sirve para traducir lo que el
    cruce encuentra en el export del DGH.
    """
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        filas = ws.iter_rows(values_only=True)
        cabecera = [_norm_header(c) for c in (next(filas, ()) or ())]
        try:
            i_ips = cabecera.index("SERVICIO IPS")
            i_soat = cabecera.index("CODIGO SOAT")
        except ValueError:
            logger.error("El manual no trae las columnas SERVICIO IPS y CODIGO_SOAT.")
            raise SystemExit(2) from None
        mapa: dict[str, str] = {}
        for f in filas:
            if not f or len(f) <= max(i_ips, i_soat):
                continue
            ips, soat = _codigo_de_celda(f[i_ips]), _codigo_de_celda(f[i_soat])
            if ips and soat:
                mapa.setdefault(ips, soat)
                # Excel guardó el código como número y se comió el cero de
                # adelante: el bloqueo simpático `053114` está en el manual
                # como 53114, y el export lo trae con el cero. El CUPS tiene
                # seis cifras, así que se registra también con el cero.
                if isinstance(f[i_ips], (int, float)) and len(ips) < 6:
                    mapa.setdefault(ips.zfill(6), soat)
        return mapa
    finally:
        wb.close()


def _codigo_de_celda(valor: object) -> str:
    """El código como texto, sin el `.0` que deja una celda numérica de Excel."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor if valor is not None else "").strip()


def completar_desde_el_cruce(
    registros: list[dict],
    trazas: list[dict],
    manual: dict[str, str] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> int:
    """Llena con el servicio que el cruce encontró en el DGH de ESA factura.

    Es el segundo escalón: lo usan las glosas que el ADRES manda **sin código**
    —dispositivos médicos, insumos, material de osteosíntesis—, porque el
    tarifario SOAT no los codifica. El nombre sí viene, y con el nombre el cruce
    ubica el renglón facturado: «VENDA DE ALGODON 6 X 5 YARDAS» ↔ `QX0067`.

    Si el manual del SOAT traduce ese código del hospital a uno del tarifario,
    se escribe el del tarifario; si no lo traduce —los dispositivos y los
    medicamentos no están en el manual—, se escribe el del DGH, que es el que
    esa factura tiene. En los dos casos el código sale de la factura, no de la
    cabeza.
    """
    manual = manual or {}
    llenadas = 0
    for reg, tz in zip(registros, trazas):
        if reg["SLNSERPRO"] or not tz.get("cod_dgh"):
            continue
        del_dgh = str(tz["cod_dgh"])
        codigo = manual.get(del_dgh, del_dgh)
        # Lo que DGH ya rechazó para esta factura no se escribe: que lo
        # resuelva el escalón siguiente con otro renglón de la misma factura.
        if codigo in (veredicto or {}).get(str(reg["CRNCXC"]), {}).get("mal", set()):
            continue
        reg["SLNSERPRO"] = codigo
        llenadas += 1
        comose = "traducido con el manual del SOAT" if del_dgh in manual else "el código del DGH"
        tz["motivos"] = f"{tz.get('motivos') or ''} · completado: {comose}".strip(" ·")
        tz["aviso"] = f"{AVISO_DEL_CRUCE} → {codigo} ({comose}, desde {del_dgh})"
    return llenadas


# ─── Cuadre contra el valor glosado que reporta el ADRES ─────────────────────


def leer_valor_glosado(ruta: Path) -> dict[str, int]:
    """{factura: valor glosado} del Excel que dice cuánto debe sumar cada una."""
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        filas = ws.iter_rows(values_only=True)
        next(filas, None)
        return {
            factura_larga(str(f[0]).strip()): a_entero(f[1])
            for f in filas
            if f and f[0] not in (None, "")
        }
    finally:
        wb.close()


def _es_de_la_reclamacion(observacion: str) -> bool:
    """¿La glosa es de la RECLAMACIÓN entera y no de un servicio?

    El ADRES, además de listar los servicios, mete una fila por cada causal de
    reclamación con el valor COMPLETO. Sumarlas todas sería objetar la misma
    plata dos veces.
    """
    return str(observacion or "").rstrip().endswith(("-Reclamacion-", "-Reclamación-"))


def cuadrar_con_el_adres(
    registros: list[dict], trazas: list[dict], glosado: dict[str, int]
) -> tuple[list[dict], list[dict], list[str]]:
    """Deja cada factura sumando EXACTAMENTE lo que el ADRES reporta glosado.

    El detalle del ADRES cuenta la misma plata más de una vez, y cargarlo
    entero sería objetarla dos y tres veces. En el lote del 21-09 el detalle
    sumaba $445 millones contra los $261 que el propio ADRES reporta.

    Se quita lo que sobra, de menos invasivo a más:

    1. **Las causales de la reclamación entera** («-Reclamacion-»), que repiten
       el total del FURIPS encima del detalle.
    2. **Un grupo de causal completo**, cuando lo que queda de la factura suma
       exacto la meta dejando sólo uno o dos códigos de glosa.
    3. **Ajustar el renglón mayor**, como último recurso, cuando ninguna
       combinación da la cifra.

    Todo lo quitado y lo ajustado va a `REVISAR`. Devuelve (registros, trazas,
    avisos de las facturas que no se pudieron cuadrar).
    """
    if not glosado:
        return registros, trazas, []

    por_factura: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(registros):
        por_factura[r["CRNCXC"]].append(i)

    fuera: set[int] = set()
    avisos: list[str] = []
    for factura, indices in por_factura.items():
        meta = glosado.get(factura)
        if meta is None:
            continue
        vivos = list(indices)

        def suma(idx: list[int]) -> int:
            return sum(int(registros[i]["CROVALOBJ"] or 0) for i in idx)

        if suma(vivos) == meta:
            continue

        # 1) las causales de la reclamación entera
        sin_recl = [i for i in vivos if not _es_de_la_reclamacion(trazas[i].get("observacion"))]
        if sin_recl and suma(sin_recl) == meta:
            for i in set(vivos) - set(sin_recl):
                fuera.add(i)
                trazas[i]["aviso"] = MOTIVO_RECLAMACION
            continue

        # 2) el subconjunto de grupos de causal que da la cifra
        hallado = None
        for candidatos in (sin_recl, vivos):
            if not candidatos:
                continue
            grupos: dict[str, int] = defaultdict(int)
            for i in candidatos:
                grupos[str(registros[i]["CRNCONOBJ"] or "")] += int(registros[i]["CROVALOBJ"] or 0)
            for k in range(1, min(4, len(grupos)) + 1):
                for combo in itertools.combinations(sorted(grupos), k):
                    if sum(grupos[c] for c in combo) == meta:
                        hallado = (candidatos, set(combo))
                        break
                if hallado:
                    break
            if hallado:
                break
        if hallado:
            candidatos, combo = hallado
            quedan = [i for i in candidatos if str(registros[i]["CRNCONOBJ"] or "") in combo]
            for i in set(vivos) - set(quedan):
                fuera.add(i)
                trazas[i]["aviso"] = MOTIVO_OTRA_CAUSAL.format(combo="+".join(sorted(combo)))
            continue

        # 3) último recurso. Primero se deja el grupo (o los grupos) que más se
        #    acerca a la cifra SIN quedarse corto, para que lo que haya que
        #    ajustar sea lo mínimo; después se ajusta el renglón mayor.
        vivos = sin_recl or vivos
        for i in set(indices) - set(vivos):
            fuera.add(i)
            trazas[i]["aviso"] = MOTIVO_RECLAMACION
        grupos = defaultdict(int)
        for i in vivos:
            grupos[str(registros[i]["CRNCONOBJ"] or "")] += int(registros[i]["CROVALOBJ"] or 0)
        mejor = None
        for k in range(1, min(4, len(grupos)) + 1):
            for combo in itertools.combinations(sorted(grupos), k):
                total = sum(grupos[c] for c in combo)
                if total >= meta and (mejor is None or total < mejor[0]):
                    mejor = (total, set(combo))
        if mejor is not None and mejor[0] < suma(vivos):
            combo = mejor[1]
            quedan = [i for i in vivos if str(registros[i]["CRNCONOBJ"] or "") in combo]
            for i in set(vivos) - set(quedan):
                fuera.add(i)
                trazas[i]["aviso"] = MOTIVO_OTRA_CAUSAL.format(combo="+".join(sorted(combo)))
            vivos = quedan
        sobra = suma(vivos) - meta
        mayor = max(vivos, key=lambda i: int(registros[i]["CROVALOBJ"] or 0))
        antes = int(registros[mayor]["CROVALOBJ"] or 0)
        if 0 < sobra < antes:
            registros[mayor]["CROVALOBJ"] = antes - sobra
            trazas[mayor]["valor"] = antes - sobra
            trazas[mayor]["aviso"] = MOTIVO_AJUSTADO.format(antes=antes, despues=antes - sobra)
            avisos.append(
                f"{factura}: se ajustó el renglón mayor de ${antes:,} a ${antes - sobra:,} "
                f"para cuadrar con los ${meta:,} que reporta el ADRES."
            )
        else:
            avisos.append(
                f"{factura}: NO se pudo cuadrar — suma ${suma(vivos):,} y el ADRES reporta "
                f"${meta:,}. Hay que mirarla a mano."
            )

    if not fuera:
        _recalcular_crotipobj(registros)
        return registros, trazas, avisos
    quedan_reg = [r for i, r in enumerate(registros) if i not in fuera]
    quedan_tz = [t for i, t in enumerate(trazas) if i not in fuera]
    # Lo quitado no se pierde: va al reporte de cruce, en REVISAR.
    quitados = [trazas[i] for i in sorted(fuera)]
    for t in quitados:
        t["confianza"] = "SIN CRUCE"
    # CROTIPOBJ es de la factura entera: si el cuadre le quitó los renglones
    # clínicos, la factura dejó de ser MIXTA y hay que volver a decidirlo.
    _recalcular_crotipobj(quedan_reg)
    return quedan_reg, quedan_tz + quitados, avisos


def _recalcular_crotipobj(registros: list[dict]) -> None:
    """Vuelve a decidir el tipo de objeción con los renglones que quedaron."""
    codigos: dict[str, set[str]] = defaultdict(set)
    for r in registros:
        codigos[str(r["CRNCXC"])].add(str(r["CRNCONOBJ"] or ""))
    for r in registros:
        r["CROTIPOBJ"] = crotipobj_factura(codigos[str(r["CRNCXC"])])


# ─── Armado de los registros ─────────────────────────────────────────────────


def armar_desde_el_dgh(
    filas: list[tuple],
    idx: dict[str, int],
    fecha: _dt.datetime,
    servicios_dgh: dict[str, list[LineaDgh]],
    manual: dict[str, str] | None = None,
    mapa_codigos: dict[str, str] | None = None,
    consecutivo: int = CDCONSEC_DEFAULT,
    trazas: list[dict] | None = None,
    glosado: dict[str, int] | None = None,
    veredicto: dict[str, dict[str, set[str]]] | None = None,
) -> tuple[list[dict], list[str]]:
    """Arma el archivo **desde los servicios que DGH tiene glosados**, no desde la BASE.

    **El cambio de fondo del 22-09-2026.** Veníamos partiendo de la glosa del
    ADRES y buscándole un servicio donde colgarla. Es al revés: DGH lleva la
    cuenta por cobrar servicio por servicio, y la objeción se le pone a cada
    servicio que él ya tiene glosado, por el valor que ese servicio vale.

    Lo que enseñó la `HUS0000462678`: DGH tiene **88 renglones glosados por
    $16.024.268** —lo que el ADRES reporta, con $97 de diferencia— mientras el
    detalle del ADRES traía **111 glosas por $18.933.217**. No sobra plata:
    sobran causales. El mismo servicio viene glosado por varias —el hemocultivo
    `19514` seis veces en el ADRES y tres en DGH—, y sumarlas es objetar la
    misma plata dos y tres veces.

    Anclando en DGH todo cuadra solo: cada servicio queda con su valor exacto,
    así que ningún renglón se pasa, ninguna suma se pasa, y el código es el que
    la cuenta tiene porque sale de ella.

    A cada renglón del DGH se le busca su glosa en la BASE, en este orden:

    1. **Por código**, comparando contra el del tarifario: el export trae el
       CUPS del hospital (`873122` la radiografía de antebrazo) y el manual lo
       traduce al que DGH muestra (`21101`), que es el que la glosa nombra.
    2. **Por nombre y valor**, para los dispositivos y medicamentos que el
       ADRES manda sin código.
    3. **Sólo por valor**, como último recurso.

    Una glosa se usa una sola vez: si el ADRES glosó tres hemocultivos y DGH
    tiene tres renglones, cada uno se lleva el suyo.

    El renglón del DGH al que **ninguna glosa le corresponde no se objeta** —el
    ADRES no lo glosó—. En el lote del 22-09 se resolvieron 1.221 de los 1.317
    renglones; los 96 restantes son de dos facturas que el ADRES glosó sólo en
    parte (`HUS0000466438` y `HUS0000462372`).

    **El código que se escribe** es la traducción del manual, salvo cuando DGH
    ya dijo que esa cuenta **no la tiene** (`veredicto`) y la glosa nombra otro
    código que DGH sí aceptó —en esa cuenta si lo hay, si no en otra—. Lo
    enseñó el cargue del 24-09-2026: la ecografía `881701` de la
    `HUS0000467077` el manual la traduce a `31122` y DGH lo rechazó; la glosa
    nombra `31108`, que DGH le había aceptado a esa misma cuenta el 21-09. Y
    el catéter yugular `389102` de la `HUS0000462496` y la `HUS0000463165`:
    rechazó el `37504` del manual; la glosa nombra `9185`, que DGH aceptó en la
    `HUS0000468465` para el mismo renglón.

    Sin ese rechazo de DGH la traducción no se toca: en la `HUS0000465872` la
    misma ecografía entró con `31122`.

    Devuelve (registros, avisos).
    """
    manual = manual or {}
    mapa_codigos = mapa_codigos or {}

    # Las glosas de la BASE, agrupadas por factura y sin usar todavía.
    glosas: dict[str, list[dict]] = defaultdict(list)
    for fila in filas:
        factura = str(_celda(fila, idx, "factura") or "").strip()
        codigo_raw = str(_celda(fila, idx, "codigo") or "").strip()
        observacion = str(_celda(fila, idx, "observacion") or "").strip()
        if not factura and not codigo_raw and not observacion:
            continue
        cod_glosa, descripcion = servicio_de_la_observacion(observacion)
        glosas[factura_larga(factura)].append(
            {
                "causal": mapa_codigos.get(codigo_raw.upper(), codigo_raw),
                "cod": cod_glosa,
                "desc": descripcion,
                "valor": a_entero(_celda(fila, idx, "valor")),
                "observacion": observacion,
                "usada": False,
            }
        )

    def _igual(a: str, b: str) -> bool:
        return bool(a) and bool(b) and a.strip().lstrip("0") == b.strip().lstrip("0")

    def _su_glosa(linea: LineaDgh, libres: list[dict]) -> tuple[dict | None, str]:
        soat = manual.get(str(linea.codigo), str(linea.codigo))
        for g in libres:
            if not g["usada"] and _igual(g["cod"], soat):
                return g, "la glosa nombra este servicio"
        palabras = palabras_desc(norm_desc(linea.descripcion))
        mejor, puntos = None, 0
        for g in libres:
            if g["usada"] or not g["desc"]:
                continue
            comunes = len(palabras & palabras_desc(norm_desc(g["desc"])))
            p = comunes * 2 + (3 if g["valor"] == linea.valor else 0)
            if comunes and p > puntos:
                mejor, puntos = g, p
        if mejor is not None:
            return mejor, "la glosa lo nombra por su nombre"
        for g in libres:
            if not g["usada"] and g["valor"] == linea.valor:
                return g, "coincide el valor y nada más"
        return None, ""

    aceptados_en_otra: set[str] = {c for d in (veredicto or {}).values() for c in d.get("ok", ())}

    def _codigo_para(linea: LineaDgh, g: dict, factura: str) -> tuple[str, str]:
        """(código que va en SLNSERPRO, aviso si no es la traducción del manual)."""
        soat = manual.get(str(linea.codigo), str(linea.codigo))
        nombra = str(g["cod"] or "").strip()
        dicho = (veredicto or {}).get(factura, {})
        if not nombra or _igual(nombra, soat) or soat not in dicho.get("mal", set()):
            return soat, ""
        if nombra in dicho.get("mal", set()) or manual.get(nombra, nombra) != nombra:
            return soat, ""
        if nombra not in dicho.get("ok", set()) and nombra not in aceptados_en_otra:
            return soat, ""
        # Si otro renglón de la cuenta se traduce a ese código, el código es
        # de ese renglón y no de este.
        otros = {
            manual.get(str(x.codigo), str(x.codigo))
            for x in servicios_dgh.get(factura, [])
            if x is not linea
        }
        if any(_igual(nombra, o) for o in otros):
            return soat, ""
        return nombra, f"{AVISO_LO_DICE_DGH} → DGH rechazó el {soat} ({linea.codigo})"

    registros: list[dict] = []
    avisos: list[str] = []
    consec: dict[str, int] = {}
    for factura in sorted(servicios_dgh):
        libres = glosas.get(factura, [])
        if not libres:
            continue
        if factura not in consec:
            consec[factura] = consecutivo + len(consec)

        emparejados: list[tuple[LineaDgh, dict, str]] = []
        sueltos: list[LineaDgh] = []
        for linea in servicios_dgh[factura]:
            g, motivo = _su_glosa(linea, libres)
            if g is None:
                sueltos.append(linea)
                continue
            g["usada"] = True
            emparejados.append((linea, g, motivo))

        # Segundo paso: si con lo emparejado no se llega a lo que el ADRES
        # reporta glosado, se siguen objetando servicios del DGH —de mayor a
        # menor— con las glosas que quedaron sin usar. La plata que el ADRES
        # reporta es real: lo que falla es que su detalle no siempre nombra el
        # servicio de forma que se pueda emparejar. En la HUS0000462534 el
        # primer paso sólo resolvía 2 de 6 renglones y faltaban $8 millones.
        meta = (glosado or {}).get(factura)
        if meta:
            suma = sum(x.valor for x, _, _ in emparejados)
            resto = [g for g in libres if not g["usada"]]
            for linea in sorted(sueltos, key=lambda x: -x.valor):
                if suma >= meta or not resto:
                    break
                g = resto.pop(0)
                g["usada"] = True
                suma += linea.valor
                emparejados.append((linea, g, "completado para llegar a lo que reporta el ADRES"))
            sueltos = [x for x in sueltos if all(x is not y for y, _, _ in emparejados)]

        sin_objetar = len(sueltos)
        sin_usar = sum(1 for g in libres if not g["usada"])
        if sin_objetar:
            avisos.append(
                f"{factura}: {sin_objetar} de {len(servicios_dgh[factura])} servicios del DGH "
                f"se quedan sin objetar — el ADRES no los glosó."
            )
        if sin_usar:
            avisos.append(
                f"{factura}: {sin_usar} glosa(s) del ADRES no entraron — son causales repetidas "
                f"sobre un servicio que ya quedó objetado."
            )

        codigos_factura = {str(g["causal"]) for _, g, _ in emparejados}
        tipo = crotipobj_factura(codigos_factura)
        codigos = [_codigo_para(linea, g, factura) for linea, g, _ in emparejados]
        for (linea, _, _), (soat, aviso_codigo) in zip(emparejados, codigos):
            if aviso_codigo:
                # El renglón queda con el código que DGH acepta, para que el
                # cupo y las comprobaciones de más abajo lo cuenten con él.
                linea.codigo = soat
        for (linea, g, motivo), (soat, aviso_codigo) in zip(emparejados, codigos):
            registros.append(
                {
                    "CDCONSEC": str(consec[factura]),
                    "CDFECDOC": fecha,
                    "CRNCXC": factura,
                    "CROFECOBJ": fecha,
                    "CROREFERE": None,
                    "CROOBSERV": None,
                    "CROCLAOBJ": CROCLAOBJ_CONST,
                    "CRNCLAOBJ": None,
                    "GENUSUARIO4": GENUSUARIO4_CONST,
                    "CRNCONOBJ": g["causal"] or None,
                    "SLNSERPRO": soat,
                    "IDRIPS": None,
                    "CTNCENCOS": None,
                    # El valor es el del servicio en DGH, que es el tope que él
                    # acepta. Coincide con el de la glosa salvo redondeos.
                    "CROVALOBJ": linea.valor,
                    "CRDOBSERV": construir_crdobserv(
                        g["causal"], g["observacion"], int(g["valor"] or 0)
                    ),
                    "CROTIPOBJ": tipo,
                }
            )
            if trazas is not None:
                trazas.append(
                    traza(
                        factura=factura,
                        codigo_objecion=g["causal"],
                        valor=linea.valor,
                        cod_entidad=g["cod"],
                        desc_entidad=g["desc"],
                        unitario_entidad=int(g["valor"] or 0),
                        observacion=g["observacion"],
                        cruce=Cruce(
                            linea=linea,
                            confianza="ALTA" if "nombra este" in motivo else "MEDIA",
                            motivos=motivo,
                            aviso="; ".join(
                                a
                                for a in (
                                    ""
                                    if "nombra este" in motivo
                                    else f"{AVISO_DE_LA_FACTURA} → {motivo}",
                                    aviso_codigo,
                                )
                                if a
                            ),
                        ),
                    )
                )
    return registros, avisos


def construir_registros(
    filas: list[tuple],
    idx: dict[str, int],
    fecha: _dt.datetime,
    servicios_dgh: dict[str, list[LineaDgh]] | None = None,
    mapa_codigos: dict[str, str] | None = None,
    consecutivo: int = CDCONSEC_DEFAULT,
    trazas: list[dict] | None = None,
) -> list[dict]:
    """Una fila de OBJECIONES por cada glosa de la BASE. Ninguna se pierde."""
    mapa_codigos = mapa_codigos or {}

    # Primero se lee la factura entera: CROTIPOBJ es de la factura, no del
    # renglón, así que hay que conocer todos sus códigos antes de escribir uno.
    codigos_factura: dict[str, set[str]] = defaultdict(set)
    limpias: list[tuple[str, str, int, str]] = []
    for fila in filas:
        factura = str(_celda(fila, idx, "factura") or "").strip()
        codigo_raw = str(_celda(fila, idx, "codigo") or "").strip()
        observacion = str(_celda(fila, idx, "observacion") or "").strip()
        if not factura and not codigo_raw and not observacion:
            continue
        crncxc = factura_larga(factura)
        codigo = mapa_codigos.get(codigo_raw.upper(), codigo_raw)
        limpias.append((crncxc, codigo, a_entero(_celda(fila, idx, "valor")), observacion))
        codigos_factura[crncxc].add(codigo)

    consec_por_factura: dict[str, int] = {}
    registros: list[dict] = []
    for crncxc, codigo, valor, observacion in limpias:
        if crncxc not in consec_por_factura:
            consec_por_factura[crncxc] = consecutivo + len(consec_por_factura)

        cod_tarifario, descripcion = servicio_de_la_observacion(observacion)

        # El cruce contra el export del DGH ya NO decide la celda: sirve para
        # mostrarle al auditor a qué renglón facturado apunta la glosa, y para
        # los avisos. La celda la llena el código SOAT, más abajo.
        cruce = Cruce()
        if servicios_dgh is None:
            pass
        elif not cod_tarifario and not descripcion:
            # La glosa no nombra servicio: es de la RECLAMACIÓN completa
            # («inconsistencia entre el formulario y los soportes»).
            cruce = Cruce(aviso=AVISO_SIN_SERVICIO)
        else:
            cruce = resolver_servicio(
                servicios_dgh.get(crncxc, []),
                codigo=cod_tarifario,
                descripcion=descripcion,
                valor=valor,
            )

        registros.append(
            {
                "CDCONSEC": str(consec_por_factura[crncxc]),
                "CDFECDOC": fecha,
                "CRNCXC": crncxc,
                "CROFECOBJ": fecha,
                "CROREFERE": None,
                "CROOBSERV": None,
                "CROCLAOBJ": CROCLAOBJ_CONST,
                "CRNCLAOBJ": None,
                "GENUSUARIO4": GENUSUARIO4_CONST,
                "CRNCONOBJ": codigo or None,
                # El código SOAT que la glosa nombra, tal cual. Para las cuentas
                # del ADRES es lo que DGH espera: la cuenta por cobrar tiene los
                # servicios registrados por el tarifario SOAT, no por el CUPS
                # del hospital. Lo confirmó el área el 17-09-2026, con el
                # archivo de errores en la mano.
                "SLNSERPRO": cod_tarifario or None,
                "IDRIPS": None,
                # Regla fija del área: vacía siempre, aunque el cruce sepa el
                # centro de costo. El dato queda en el reporte de cruce.
                "CTNCENCOS": None,
                "CROVALOBJ": valor,
                "CRDOBSERV": construir_crdobserv(codigo, observacion, valor),
                "CROTIPOBJ": crotipobj_factura(codigos_factura[crncxc]),
            }
        )
        if trazas is not None:
            trazas.append(
                traza(
                    factura=crncxc,
                    codigo_objecion=codigo,
                    valor=valor,
                    cod_entidad=cod_tarifario,
                    desc_entidad=descripcion,
                    unitario_entidad=0,
                    observacion=observacion,
                    cruce=cruce,
                )
            )
    return registros


# ─── Escritura ───────────────────────────────────────────────────────────────


def escribir_objeciones(registros: list[dict], salida: Path) -> None:
    """El archivo que se sube: hoja OBJECIONES con las 16 columnas."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "OBJECIONES"

    fill = PatternFill("solid", fgColor="1F4E78")
    font = Font(bold=True, color="FFFFFF")
    for col, nombre in enumerate(COLUMNAS, start=1):
        c = ws.cell(row=1, column=col, value=nombre)
        c.fill = fill
        c.font = font

    for n, reg in enumerate(registros, start=2):
        for col, nombre in enumerate(COLUMNAS, start=1):
            celda = ws.cell(row=n, column=col, value=reg.get(nombre))
            celda.number_format = FORMATOS[nombre]

    ws.freeze_panes = "A2"
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(salida))


def leer_base(ruta: Path, hoja: str = "") -> tuple[list[tuple], dict[str, int]]:
    """(filas de datos, índices de columna) de la hoja de la BASE."""
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        ws = wb[hoja] if hoja else wb.worksheets[0]
        filas = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not filas:
        return [], dict(IDX_FALLBACK)
    idx = resolver_columnas(list(filas[0]))
    return [f for f in filas[1:] if f and any(v not in (None, "") for v in f)], idx


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (use YYYY-MM-DD, p.ej. 2026-09-17)", texto)
        raise SystemExit(2) from None


def _cargar_mapa(ruta: Path | None) -> dict[str, str]:
    if ruta is None:
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        logger.error("No pude leer el mapa de códigos %s: %s", ruta, e)
        raise SystemExit(2) from None
    if not isinstance(datos, dict):
        logger.error('El mapa debe ser un objeto JSON {"TA02": "TA0201", ...}')
        raise SystemExit(2)
    return {str(k).strip().upper(): str(v).strip() for k, v in datos.items()}


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--base",
        type=Path,
        required=True,
        help="BASE_PARA_GLOSAS_CODIFICADA.xlsx (FACTURA, CODIGO, VALOR GLOSA, OBSERVACION).",
    )
    p.add_argument("--hoja", default="", help="Hoja de la BASE (default: la primera).")
    p.add_argument(
        "--dgh", type=Path, help="Export de servicios facturados del DGH (hoja DGDATATABLE)."
    )
    p.add_argument(
        "--saldos", type=Path, help="Excel de saldos del ADRES (Número Factura | SALDO DE FACTURA)."
    )
    p.add_argument(
        "--manual-soat",
        type=Path,
        help="MANUAL_SOAT_UVB.xlsx: traduce el código del hospital al del tarifario SOAT.",
    )
    p.add_argument(
        "--desde-la-base",
        action="store_true",
        help=(
            "Arma el archivo desde la BASE del ADRES, como se hacía antes, en vez de "
            "anclarlo en los servicios que DGH tiene glosados. Sólo para comparar."
        ),
    )
    p.add_argument(
        "--homologador",
        type=Path,
        help=(
            "Homologador Gold Standard CUPS→SOAT 2026. Respaldo del manual: sólo se usa "
            "para los códigos que el manual no trae. Donde los dos hablan, manda el manual."
        ),
    )
    p.add_argument(
        "--errores",
        type=Path,
        nargs="*",
        default=[],
        help=(
            "Archivo(s) de errores que devolvió DGH (el que se subió, con la columna "
            "MensajeValidacion). Es lo único que sabe de verdad qué servicios tiene "
            "cada cuenta por cobrar: lo que aceptó se puede volver a usar y lo que "
            "rechazó no se vuelve a escribir."
        ),
    )
    p.add_argument(
        "--errores-al-grabar",
        type=Path,
        nargs=2,
        action="append",
        default=[],
        metavar=("ERRORES", "SUBIDO"),
        help=(
            "Los errores que DGH devolvió al GRABAR (hoja VALIDACIONIMPORTACION) y el "
            "archivo que se había subido. De ahí sale lo que cada servicio vale de verdad "
            "en DGH, que a veces es unos pesos menos que en el export. Se puede repetir."
        ),
    )
    p.add_argument(
        "--valor-glosado",
        type=Path,
        help="Excel con lo que debe sumar CADA factura. Con esto el archivo se cuadra "
        "contra el ADRES: se quita lo que el detalle repite.",
    )
    p.add_argument("--salida", type=Path, required=True, help="Carpeta destino.")
    p.add_argument("--fecha", default=None, help="Fecha de la objeción (YYYY-MM-DD). Default: hoy.")
    p.add_argument(
        "--consecutivo", type=int, default=CDCONSEC_DEFAULT, help="CDCONSEC de la primera factura."
    )
    p.add_argument(
        "--mapa-codigos", type=Path, help='JSON {"TA02": "TA0201"} para completar códigos cortos.'
    )
    p.add_argument(
        "--dejar-vacias",
        action="store_true",
        help="Entrega el archivo tal como salió del cruce, sin completar las celdas "
        "de servicio que quedaron vacías. DGH las rechaza.",
    )
    p.add_argument("--log", type=Path, help="Guarda además el log en un archivo.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format="%(message)s", handlers=handlers)

    if not args.base.is_file():
        logger.error("No existe la BASE: %s", args.base)
        return 1

    logger.info("Leyendo la BASE de glosas: %s", args.base.name)
    filas, idx = leer_base(args.base, args.hoja)
    if not filas:
        logger.error("No encontré ninguna glosa en %s.", args.base.name)
        return 1

    servicios_dgh: dict[str, list[LineaDgh]] | None = None
    if args.dgh:
        if not args.dgh.is_file():
            logger.error("No existe el export del DGH: %s", args.dgh)
            return 1
        logger.info("Leyendo los servicios del DGH: %s", args.dgh.name)
        servicios_dgh = leer_servicios_dgh(args.dgh, avisar=logger.warning)
        logger.info(
            "  %d facturas · %d servicios",
            len(servicios_dgh),
            sum(len(v) for v in servicios_dgh.values()),
        )
    else:
        logger.warning("Sin --dgh no se puede poner el código de servicio (SLNSERPRO).")

    saldos: dict[str, int] = {}
    if args.saldos:
        if not args.saldos.is_file():
            logger.error("No existe el Excel de saldos: %s", args.saldos)
            return 1
        saldos = leer_saldos(args.saldos)
        logger.info("Saldos leídos: %d factura(s)", len(saldos))

    manual: dict[str, str] = {}
    if args.manual_soat:
        if not args.manual_soat.is_file():
            logger.error("No existe el manual del SOAT: %s", args.manual_soat)
            return 1
        manual = leer_manual_soat(args.manual_soat)
        logger.info("Manual del SOAT: %d códigos del hospital con su código SOAT", len(manual))

    if args.homologador:
        if not args.homologador.is_file():
            logger.error("No existe el homologador: %s", args.homologador)
            return 1
        homologador = leer_homologador_cups_soat(args.homologador)
        # El manual manda: se pone encima del homologador, que sólo tapa huecos.
        antes = len(manual)
        manual = {**homologador, **manual}
        logger.info(
            "Homologador CUPS→SOAT: %d códigos · tapa %d hueco(s) que el manual no tenía",
            len(homologador),
            len(manual) - antes,
        )

    veredicto: dict[str, dict[str, set[str]]] = {}
    if args.errores:
        faltan = [x for x in args.errores if not x.is_file()]
        if faltan:
            logger.error("No existe el archivo de errores: %s", ", ".join(map(str, faltan)))
            return 1
        veredicto = leer_veredicto_dgh(list(args.errores))
        acep = len({c for d in veredicto.values() for c in d["ok"]})
        rech = len({c for d in veredicto.values() for c in d["mal"]})
        logger.info(
            "Veredicto de DGH: %d factura(s) · %d código(s) que aceptó · %d que rechazó",
            len(veredicto),
            acep,
            rech,
        )

    avisos_valor_dgh: list[str] = []
    if args.errores_al_grabar:
        faltan = [x for par in args.errores_al_grabar for x in par if not x.is_file()]
        if faltan:
            logger.error("No existe: %s", ", ".join(map(str, faltan)))
            return 1
        valores_dgh = leer_valores_de_dgh([tuple(par) for par in args.errores_al_grabar])
        avisos_valor_dgh = ajustar_al_valor_de_dgh(servicios_dgh, valores_dgh)
        logger.info(
            "Errores al grabar: %d valor(es) de servicio que DGH dijo · %d renglón(es) "
            "del export ajustado(s) a lo de DGH",
            sum(len(v) for v in valores_dgh.values()),
            sum(1 for a in avisos_valor_dgh if "se objeta lo de DGH" in a),
        )

    glosado: dict[str, int] = {}
    if args.valor_glosado:
        if not args.valor_glosado.is_file():
            logger.error("No existe el Excel de valor glosado: %s", args.valor_glosado)
            return 1
        glosado = leer_valor_glosado(args.valor_glosado)
        logger.info("Valor glosado que reporta el ADRES: %d factura(s)", len(glosado))

    fecha = _parse_fecha(args.fecha)
    trazas: list[dict] = []
    avisos_armado: list[str] = []
    if servicios_dgh and not args.desde_la_base:
        # El camino bueno: se ancla en los servicios que DGH tiene glosados.
        # Ver armar_desde_el_dgh() — es lo que hace que cuadren los SERVICIOS,
        # no sólo la plata.
        registros, avisos_armado = armar_desde_el_dgh(
            filas,
            idx,
            fecha=fecha,
            servicios_dgh=servicios_dgh,
            manual=manual,
            mapa_codigos=_cargar_mapa(args.mapa_codigos),
            consecutivo=args.consecutivo,
            trazas=trazas,
            glosado=glosado,
            veredicto=veredicto,
        )
    else:
        registros = construir_registros(
            filas,
            idx,
            fecha=fecha,
            servicios_dgh=servicios_dgh,
            mapa_codigos=_cargar_mapa(args.mapa_codigos),
            consecutivo=args.consecutivo,
            trazas=trazas,
        )
    if not registros:
        logger.error("No se armó ninguna objeción.")
        return 1

    # DGH no acepta la celda del servicio en blanco, así que por defecto no se
    # entrega ninguna vacía: lo que el cruce no resolvió se completa con un
    # servicio de ESA factura y queda marcado en REVISAR. Con --dejar-vacias se
    # entrega el archivo tal como salió del cruce.
    # Los escalones para que no quede ninguna celda vacía, de más firme a menos:
    #   1. el código SOAT que la propia glosa nombra (ya está puesto);
    #   2. el renglón que el cruce encontró en el DGH de esa factura;
    #   3. el único código SOAT que nombran las otras glosas de la factura;
    #   4. el renglón de esa misma factura que mejor encaja (valor y nombre).
    del_cruce = (
        0 if args.dejar_vacias else completar_desde_el_cruce(registros, trazas, manual, veredicto)
    )
    llenadas = 0 if args.dejar_vacias else completar_codigos_soat(registros, trazas, veredicto)
    llenadas += (
        0
        if args.dejar_vacias
        else completar_de_la_factura(registros, trazas, servicios_dgh, manual, veredicto)
    )
    # Y por último la comprobación que DGH hace de verdad: que la cuenta por
    # cobrar TENGA ese servicio. El código que la glosa nombra no siempre lo
    # está —los honorarios y los derechos de sala nunca lo están— y con él DGH
    # rechaza el renglón. Ver cambiar_los_que_la_cuenta_no_tiene().
    cambiados = (
        0
        if args.dejar_vacias
        else cambiar_los_que_la_cuenta_no_tiene(registros, trazas, servicios_dgh, manual, veredicto)
    )

    registros, trazas, avisos_cuadre = cuadrar_con_el_adres(registros, trazas, glosado)

    # Y la tercera cosa que DGH comprueba: que ningún servicio cargue más plata
    # de la que vale. Va al final, cuando los valores ya son los definitivos.
    registros, trazas, movidas, partidas = (
        (registros, trazas, 0, 0)
        if args.dejar_vacias
        else repartir_por_capacidad(registros, trazas, servicios_dgh, manual, veredicto)
    )

    # Las reglas fijas del área se comprueban sobre el archivo TERMINADO, no de
    # memoria (ver verificar_reglas en tools/_cruce_dgh.py).
    fallas = verificar_reglas(
        [
            {
                "factura": r["CRNCXC"],
                "slnserpro": r["SLNSERPRO"],
                "ctncencos": r["CTNCENCOS"],
                "crotipobj": r["CROTIPOBJ"],
                "codigo_glosa": r["CRNCONOBJ"],
            }
            for r in registros
        ],
        # El contrato de «el código existe en el export del DGH» NO aplica al
        # ADRES: acá la celda lleva el código SOAT, no el CUPS del hospital.
        # Esa parte se comprueba aparte, con codigos_que_no_nombra_la_glosa().
        None,
        avisar=logger.info,
    )
    inventados = codigos_que_no_nombra_la_glosa(registros, trazas, servicios_dgh, manual)
    if inventados:
        fallas.append(
            f"SLNSERPRO: {len(inventados)} código(s) no los nombra la BASE "
            f"({', '.join(inventados[:5])})."
        )
        logger.error("  ✗ REGLA INCUMPLIDA — %s", fallas[-1])
    else:
        logger.info("  ✓ Todos los SLNSERPRO son códigos SOAT que la propia BASE nombra.")

    sin_cupo = valores_que_no_caben_en_el_servicio(registros, servicios_dgh, manual)
    if sin_cupo:
        fallas.append(
            f"CROVALOBJ: {len(sin_cupo)} servicio(s) cargan más plata de la que valen "
            f"({'; '.join(sin_cupo[:3])})."
        )
        logger.error("  ✗ REGLA INCUMPLIDA — %s", fallas[-1])
    elif servicios_dgh:
        logger.info("  ✓ Ningún servicio carga más plata de la que vale.")

    sin_asociar = codigos_que_la_cuenta_no_tiene(registros, servicios_dgh, manual, veredicto)
    if sin_asociar:
        fallas.append(
            f"SLNSERPRO: {len(sin_asociar)} servicio(s) que la cuenta por cobrar NO tiene "
            f"({', '.join(sin_asociar[:5])}). DGH los rechaza uno por uno."
        )
        logger.error("  ✗ REGLA INCUMPLIDA — %s", fallas[-1])
    elif servicios_dgh:
        logger.info("  ✓ Todas las cuentas por cobrar tienen asociado el servicio que se les puso.")

    sufijo = fecha.strftime("%d%m%Y")
    destino = args.salida / f"OBJECIONES_{ENTIDAD}_{sufijo}.xlsx"
    escribir_objeciones(registros, destino)
    reporte = args.salida / f"CRUCE_{ENTIDAD}_{sufijo}.xlsx"
    escribir_reporte_cruce(trazas, reporte, entidad=ENTIDAD)

    for aviso in avisos_valor_dgh:
        logger.warning("   [!] %s", aviso)
    for aviso in avisos_armado[:12]:
        logger.info("   · %s", aviso)
    if len(avisos_armado) > 12:
        logger.info("   · … y %d aviso(s) más del armado, en REVISAR.", len(avisos_armado) - 12)
    for aviso in avisos_cuadre:
        logger.warning("   [!] %s", aviso)
    _resumen(registros, trazas, destino, reporte, llenadas, del_cruce, glosado)
    if movidas or partidas:
        logger.info(
            "\n  %d objeción(es) las movió el bot a otro servicio de la misma factura\n"
            "  porque en el que tenían no cabía la plata, y %d se repartió/repartieron\n"
            "  entre varios servicios por ser mayores que cualquiera suelto.\n"
            "  Están en REVISAR, marcadas. La plata y la causal no cambiaron.",
            movidas,
            partidas,
        )
    if cambiados:
        logger.info(
            "\n  %d código(s) los cambió el bot porque la cuenta por cobrar no tenía\n"
            "  el servicio que nombraba la glosa (honorarios, derechos de sala…).\n"
            "  DGH los habría rechazado uno por uno. Están en REVISAR, marcados.",
            cambiados,
        )

    for aviso in avisos_de_valor(
        [
            {"factura": r["CRNCXC"], "slnserpro": r["SLNSERPRO"], "valor": r["CROVALOBJ"]}
            for r in registros
        ],
        servicios_dgh,
    ):
        logger.warning("   [!] %s", aviso)
    for aviso in avisos_de_saldo(registros, saldos):
        logger.warning("   [!] %s", aviso)

    if any(not r["SLNSERPRO"] for r in registros):
        logger.info(
            "\nHaga el piloto de UNA factura antes del cargue masivo, y complete a mano\n"
            "los SLNSERPRO vacíos con la hoja REVISAR del archivo de cruce."
        )
    else:
        logger.info(
            "\nNinguna celda de servicio quedó vacía. Revise en REVISAR las que el bot\n"
            "completó o repartió, y haga el piloto de UNA factura antes del cargue masivo."
        )
    return 1 if fallas else 0


def _resumen(
    registros: list[dict],
    trazas: list[dict],
    destino: Path,
    reporte: Path,
    llenadas: int = 0,
    del_cruce: int = 0,
    glosado: dict[str, int] | None = None,
) -> None:
    facturas = {r["CRNCXC"] for r in registros}
    total = sum(int(r["CROVALOBJ"] or 0) for r in registros)
    vacios = sum(1 for r in registros if not r["SLNSERPRO"])
    logger.info("\nArchivo que se sube : %s", destino)
    logger.info("Archivo de respaldo : %s", reporte)
    logger.info(
        "\n  %d objeciones · %d facturas · %s glosado",
        len(registros),
        len(facturas),
        f"${total:,.0f}",
    )
    confianzas: dict[str, int] = defaultdict(int)
    for t in trazas:
        confianzas[t["confianza"]] += 1
    logger.info("\n  Cruce del servicio (SLNSERPRO):")
    for nombre in ("ALTA", "MEDIA", "BAJA", "SIN CRUCE"):
        if confianzas.get(nombre):
            logger.info("     %-10s %5d", nombre, confianzas[nombre])
    revisar = sum(
        1 for t in trazas if t["aviso"] or t["confianza"] in ("MEDIA", "BAJA", "SIN CRUCE")
    )
    logger.info("     en la hoja REVISAR: %d renglón(es)", revisar)
    tipos: dict[int, set[str]] = defaultdict(set)
    for r in registros:
        tipos[int(r["CROTIPOBJ"])].add(r["CRNCXC"])
    nombres = {0: "ADMINISTRATIVA", 1: "MEDICA", 2: "MIXTA"}
    logger.info("\n  CROTIPOBJ por factura:")
    for tipo in sorted(tipos):
        logger.info("     %d = %-15s %3d factura(s)", tipo, nombres[tipo], len(tipos[tipo]))
    if glosado:
        objetado: dict[str, int] = defaultdict(int)
        for r in registros:
            objetado[str(r["CRNCXC"])] += int(r["CROVALOBJ"] or 0)
        descuadran = [f for f, v in objetado.items() if f in glosado and v != glosado[f]]
        logger.info("\n  Cuadre contra lo que reporta el ADRES:")
        logger.info("     glosado que reporta el ADRES : $%s", f"{sum(glosado.values()):,.0f}")
        logger.info("     objetado en este archivo     : $%s", f"{sum(objetado.values()):,.0f}")
        logger.info(
            "     facturas que cuadran         : %d de %d",
            len(objetado) - len(descuadran),
            len(objetado),
        )
    if del_cruce:
        logger.info(
            "\n  %d celda(s) las llenó el renglón que el cruce encontró en el DGH de esa\n"
            "  factura (el ADRES no les puso código: dispositivos, insumos, osteosíntesis).",
            del_cruce,
        )
    if llenadas:
        logger.info(
            "\n  %d celda(s) de servicio las completó el bot con un renglón de la misma\n"
            "  factura (el cruce no las resolvió). Están todas en REVISAR, marcadas.",
            llenadas,
        )
    if vacios:
        logger.warning(
            "\n  [!] %d de %d filas salen SIN SLNSERPRO: van completas en el archivo "
            "(regla del área)\n      y listadas en REVISAR para completarlas a mano. "
            "DGH no las acepta vacías.",
            vacios,
            len(registros),
        )


if __name__ == "__main__":
    raise SystemExit(main())
