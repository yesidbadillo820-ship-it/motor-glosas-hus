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
AVISO_COMPLETADO = "celda completada por el bot, NO salió del cruce: confirmar el renglón"
AVISO_SIN_SERVICIO = (
    "la glosa no nombra ningún servicio (es de la reclamación completa): no hay contra qué cruzar"
)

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


def completar_codigos_soat(registros: list[dict], trazas: list[dict]) -> int:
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


def codigos_que_no_nombra_la_glosa(registros: list[dict], trazas: list[dict]) -> list[str]:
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

    malos: list[str] = []
    for reg, tz in zip(registros, trazas):
        cod = str(reg.get("SLNSERPRO") or "")
        if not cod:
            continue
        propio = str(tz.get("cod_entidad") or "")
        if cod != propio and cod not in por_factura.get(reg["CRNCXC"], set()):
            malos.append(f"{reg['CRNCXC']}:{cod}")
    return malos


# ─── Armado de los registros ─────────────────────────────────────────────────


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

    fecha = _parse_fecha(args.fecha)
    trazas: list[dict] = []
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
    llenadas = 0 if args.dejar_vacias else completar_codigos_soat(registros, trazas)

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
    inventados = codigos_que_no_nombra_la_glosa(registros, trazas)
    if inventados:
        fallas.append(
            f"SLNSERPRO: {len(inventados)} código(s) no los nombra la BASE "
            f"({', '.join(inventados[:5])})."
        )
        logger.error("  ✗ REGLA INCUMPLIDA — %s", fallas[-1])
    else:
        logger.info("  ✓ Todos los SLNSERPRO son códigos SOAT que la propia BASE nombra.")

    sufijo = fecha.strftime("%d%m%Y")
    destino = args.salida / f"OBJECIONES_{ENTIDAD}_{sufijo}.xlsx"
    escribir_objeciones(registros, destino)
    reporte = args.salida / f"CRUCE_{ENTIDAD}_{sufijo}.xlsx"
    escribir_reporte_cruce(trazas, reporte, entidad=ENTIDAD)

    _resumen(registros, trazas, destino, reporte, llenadas)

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
