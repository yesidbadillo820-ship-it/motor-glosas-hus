#!/usr/bin/env python3
"""siifa_reporte_seguimientos.py — Informe masivo de todos los seguimientos
(glosas y devoluciones) del HUS registrados en SIIFA.

El portal SIIFA (Seguimiento → Listar seguimientos) pagina de a 25 registros
y no tiene botón de exportar. Este script llama a la API oficial
(GET /api/SeguimientoFactura/List, ver docs/CONTEXTO_SIIFA.md) y trae TODO
paginando solo, sin importar si son 2.579 o 20.000, y arma un Excel con una
fila por seguimiento más una hoja resumen.

SI ALGO FALLA: correr primero con --diagnostico. Revisa, paso a paso, si hay
conexión, si el usuario y la contraseña sirven, y si la consulta responde.

CREDENCIALES (variables de entorno, NUNCA en el código):
    setx SIIFA_USER <usuario_sispro>
    setx SIIFA_PASSWORD <password>

USO:
    REM Revisar que todo esté en orden (no baja nada)
    py siifa_reporte_seguimientos.py --diagnostico

    REM Todo lo que haya (glosas + devoluciones)
    py siifa_reporte_seguimientos.py --salida "D:\\...\\SIIFA\\informe_seguimientos.xlsx"

    REM Solo glosas sin responder (para priorizar el trabajo del día)
    py siifa_reporte_seguimientos.py --tipo GLOSA --sin-respuesta ^
        --salida "D:\\...\\SIIFA\\glosas_pendientes.xlsx"

    REM Solo una factura puntual
    py siifa_reporte_seguimientos.py --factura HUS532426 --salida "D:\\...\\HUS532426.xlsx"

    REM Ver TODO lo que SIIFA manda de una factura, campo por campo (no guarda
    REM nada): sirve para saber si trae algo que el informe todavía no recoge
    py siifa_reporte_seguimientos.py --factura HUS532426 --ver-campos

INSTALACIÓN (una vez):
    py -m pip install httpx openpyxl
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from siifa_client import (  # noqa: E402
    REGISTROS_POR_PAGINA_DEFECTO,
    SiifaApiError,
    SiifaClient,
    buscar_clave,
)
import siifa_perfiles as perfiles  # noqa: E402
from siifa_novedades import valor_total  # noqa: E402

logger = logging.getLogger("siifa_reporte")

COLUMNAS = [
    "id_seguimiento_factura_glosa",
    "id_seguimiento_factura_devolucion",
    "tipo_seguimiento",
    "numero_factura",
    "nit_emisor",
    "razon_social_emisor",
    "nit_eps",
    "razon_social_eps",
    "valor_bruto_factura",
    "valor_glosa",
    "codigo_glosa",
    "descripcion_glosa",
    "observacion_glosa",
    "fecha_formulacion",
    "fecha_reporte",
    "tiene_respuesta",
    "codigo_respuesta",
    "descripcion_respuesta",
    "observacion_respuesta",
    "fecha_respuesta",
    "codigo_reiteracion",
    "descripcion_reiteracion",
    "codigo_reiteracion_respuesta",
    "descripcion_reiteracion_respuesta",
    "anexo",
]


def _fila_reporte(fila: dict) -> dict:
    """Arma la fila del Excel. Usa buscar_clave para que dé igual si la API
    devuelve los campos en camelCase o en PascalCase."""
    factura = buscar_clave(fila, "factura", "Factura", default={}) or {}
    # OJO: el EMISOR de la factura es el HUS (siempre el mismo). La EPS que
    # glosa es el ADQUIRIENTE — es la que sirve para agrupar y priorizar.
    emisor = buscar_clave(factura, "emisor", "Emisor", default={}) or {}
    adquiriente = buscar_clave(factura, "adquiriente", "Adquiriente", default={}) or {}
    tiene_respuesta = bool(buscar_clave(fila, "idSeguimientoTipoCodigoRespuesta"))
    return {
        "id_seguimiento_factura_glosa": buscar_clave(
            fila, "idSeguimientoFactura", "idSeguimientoFacturaGlosa", default=""
        ),
        # Una DEVOLUCIÓN es otra entidad en SIIFA, con su propio id y su
        # propia puerta para responder. Sin este id no se puede contestar una
        # devolución: mandarla con el id de glosa es escribir en otro lado.
        "id_seguimiento_factura_devolucion": buscar_clave(
            fila, "idSeguimientoFacturaDevolucion", default=""
        ),
        "tipo_seguimiento": buscar_clave(fila, "tipoSeguimiento", default=""),
        "numero_factura": buscar_clave(factura, "numeroFactura", default=""),
        "nit_emisor": buscar_clave(emisor, "nitEmisor", default=""),
        "razon_social_emisor": buscar_clave(emisor, "razonSocial", default=""),
        "nit_eps": buscar_clave(adquiriente, "nitAdquiriente", default=""),
        "razon_social_eps": buscar_clave(adquiriente, "razonSocial", default=""),
        "valor_bruto_factura": buscar_clave(factura, "valorBruto"),
        "valor_glosa": buscar_clave(fila, "valor", "valorGlosa"),
        "codigo_glosa": buscar_clave(
            fila, "idSeguimientoTipoCodigo", "idSeguimientoTipoCodigoGlosa", default=""
        ),
        "descripcion_glosa": buscar_clave(
            fila,
            "descripcionSeguimientoTipoCodigo",
            "descripcionSeguimientoTipoCodigoGlosa",
            default="",
        ),
        "observacion_glosa": buscar_clave(fila, "observacion", default=""),
        "fecha_formulacion": buscar_clave(fila, "fechaFormulacion", default=""),
        "fecha_reporte": buscar_clave(fila, "fechaReporte", default=""),
        "tiene_respuesta": "SI" if tiene_respuesta else "NO",
        "codigo_respuesta": buscar_clave(fila, "idSeguimientoTipoCodigoRespuesta", default=""),
        "descripcion_respuesta": buscar_clave(
            fila, "descripcionSeguimientoTipoCodigoRespuesta", default=""
        ),
        "observacion_respuesta": buscar_clave(fila, "observacionRespuesta", default=""),
        "fecha_respuesta": buscar_clave(fila, "fechaRespuesta", default=""),
        "codigo_reiteracion": buscar_clave(
            fila,
            "idSeguimientoTipoCodigoReiteracion",
            "idSeguimientoTipoCodigoGlosaReiteracion",
            default="",
        ),
        "descripcion_reiteracion": buscar_clave(
            fila,
            "descripcionSeguimientoTipoCodigoReiteracion",
            "descripcionSeguimientoTipoCodigoGlosaReiteracion",
            default="",
        ),
        "codigo_reiteracion_respuesta": buscar_clave(
            fila,
            "idSeguimientoTipoCodigoReiteracionRespuesta",
            "idSeguimientoTipoCodigoGlosaReiteracionRespuesta",
            default="",
        ),
        "descripcion_reiteracion_respuesta": buscar_clave(
            fila,
            "descripcionSeguimientoTipoCodigoReiteracionRespuesta",
            "descripcionSeguimientoTipoCodigoGlosaReiteracionRespuesta",
            default="",
        ),
        "anexo": buscar_clave(fila, "anexo", default=""),
    }


def _resumen(filas: list[dict]) -> list[tuple]:
    """Por EPS y tipo: renglones, facturas, sin respuesta y valor.

    El valor se cuenta con valor_total(): una DEVOLUCIÓN vale lo de la
    factura UNA vez, aunque SIIFA la traiga en muchos renglones. Antes se
    sumaba renglón por renglón, y cada renglón de una devolución trae la
    factura entera: en Socorro (13-10-2026) dio $3.489 millones por 236
    facturas devueltas que valen $104 millones —DHMB1105004 venía en 171
    renglones—. El auditor preguntó, con razón, por qué salía tanto.
    """
    grupos: dict[tuple, list[dict]] = defaultdict(list)
    for f in filas:
        # Agrupado por EPS (adquiriente): es lo que el auditor necesita para
        # saber a quién reclamarle y por cuánto.
        clave = (
            f["razon_social_eps"] or f["nit_eps"] or "SIN EPS IDENTIFICADA",
            f["tipo_seguimiento"] or "?",
        )
        grupos[clave].append(f)
    resumen = [
        (
            emisor,
            tipo,
            len(grupo),
            len({f["numero_factura"] for f in grupo}),
            sum(1 for f in grupo if f["tiene_respuesta"] == "NO"),
            valor_total(grupo),
        )
        for (emisor, tipo), grupo in grupos.items()
    ]
    return sorted(resumen, key=lambda r: -r[5])


def alcance(sin_respuesta: bool, desde: str | None, hasta: str | None, factura: str | None) -> str:
    """Lo que de verdad trae el informe, para la nota de la hoja RESUMEN.

    Antes la nota decía siempre «Es TODO lo que SIIFA tiene registrado
    (respondido y sin responder)», también en un informe de solo lo
    pendiente: quien lo leía podía creer que la IPS tenía solo eso en SIIFA.
    """
    if sin_respuesta:
        texto = "Es SOLO lo que SIIFA tiene SIN responder de la IPS"
    else:
        texto = "Es TODO lo que SIIFA tiene registrado de la IPS (respondido y sin responder)"
    if factura:
        texto += f", de la factura {factura}"
    if desde or hasta:
        texto += f", creado en SIIFA entre {desde or 'el comienzo'} y {hasta or 'hoy'}"
    elif not factura:
        texto += ", no solo lo del mes"
    return texto + "."


def escribir_xlsx(filas: list[dict], ruta: Path, nota: str | None = None) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise SystemExit("ERROR: falta openpyxl. py -m pip install openpyxl")

    wb = Workbook()
    ws = wb.active
    ws.title = "SEGUIMIENTOS"
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(bold=True, color="FFFFFF")
    for c, h in enumerate(COLUMNAS, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.fill = header_fill
        cell.font = header_font

    sin_respuesta_fill = PatternFill("solid", fgColor="FFC7CE")
    i_tiene_respuesta = COLUMNAS.index("tiene_respuesta")
    for r, fila in enumerate(filas, start=2):
        for c, h in enumerate(COLUMNAS, 1):
            cell = ws.cell(row=r, column=c, value=fila.get(h))
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=h in ("observacion_glosa", "observacion_respuesta", "descripcion_glosa"),
            )
        if fila["tiene_respuesta"] == "NO":
            ws.cell(row=r, column=i_tiene_respuesta + 1).fill = sin_respuesta_fill

    anchos = {
        "razon_social_emisor": 30,
        "razon_social_eps": 30,
        "descripcion_glosa": 30,
        "observacion_glosa": 45,
        "descripcion_respuesta": 30,
        "observacion_respuesta": 45,
        "numero_factura": 14,
    }
    for c, h in enumerate(COLUMNAS, 1):
        ws.column_dimensions[get_column_letter(c)].width = anchos.get(h, 16)
    ws.freeze_panes = "A2"

    ws2 = wb.create_sheet("RESUMEN")
    encabezado = [
        "EPS (adquiriente)",
        "Tipo",
        "Renglones",
        "Facturas",
        "Sin respuesta",
        "Valor (cada devolución una vez)",
    ]
    ws2.append(encabezado)
    for c in range(1, len(encabezado) + 1):
        ws2.cell(row=1, column=c).fill = header_fill
        ws2.cell(row=1, column=c).font = header_font
    for fila_resumen in _resumen(filas):
        ws2.append(list(fila_resumen))
    ws2.append(
        [
            "TOTAL",
            "",
            len(filas),
            len({f["numero_factura"] for f in filas}),
            sum(1 for f in filas if f["tiene_respuesta"] == "NO"),
            valor_total(filas),
        ]
    )
    for c in range(1, len(encabezado) + 1):
        ws2.cell(row=ws2.max_row, column=c).font = Font(bold=True)
    ws2.append([])
    ws2.append(
        [
            (nota or alcance(False, None, None, None))
            + " Una devolución vale lo de la factura una sola vez, aunque SIIFA la "
            "traiga en muchos renglones."
        ]
    )
    for col, ancho in (("A", 34), ("B", 12), ("C", 11), ("D", 10), ("E", 14), ("F", 30)):
        ws2.column_dimensions[col].width = ancho
    for r in range(2, ws2.max_row + 1):
        ws2.cell(row=r, column=6).number_format = '"$"#,##0'

    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(ruta))
    logger.info("Informe guardado: %s (%d filas)", ruta, len(filas))


def _fecha(texto: str | None) -> date | None:
    if not texto:
        return None
    try:
        return datetime.strptime(texto.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        raise SystemExit(f"Fecha inválida: '{texto}'. Se escribe así: 2026-07-01") from None


def _fin_por_defecto(hoy: date | None = None) -> date:
    """Hasta dónde se baja por meses si no se pide otra cosa: el 31-12 del año.

    Antes era hoy+1, y lo que una EPS registró con fecha futura quedaba por
    fuera sin aviso. Pasó en Socorro: SANITAS invirtió día y mes en 748 glosas
    (09-10 y 09-11-2026). Una inversión así nunca pasa del 12 de diciembre, y
    los meses que vienen vacíos cuestan una consulta cada uno.
    """
    return date((hoy or date.today()).year, 12, 31)


def _faltantes(cliente: SiifaClient, filtros: dict, bajadas: int) -> int | None:
    """Cuántos seguimientos dice SIIFA que hay y no llegaron al informe.

    Al bajar por partes, cada parte puede salir completa y aun así faltar lo
    que no cae en ningún mes. La única forma de saberlo es preguntarle a SIIFA
    el total. None si no se pudo preguntar (el servidor también puede estar
    saturado para esto).
    """
    try:
        total = cliente.contar_seguimientos(**filtros)
    except SiifaApiError as exc:
        logger.warning("No pude pedirle a SIIFA el total para comprobar el informe: %s", exc)
        return None
    if total is None:
        return None
    logger.info("SIIFA dice que hay %d seguimientos; el informe trae %d.", total, bajadas)
    return max(0, total - bajadas)


def _meses(ini: date, fin: date) -> list[tuple[date, date]]:
    """Parte el rango en tramos de un mes calendario."""
    tramos = []
    actual = ini.replace(day=1)
    while actual <= fin:
        if actual.month == 12:
            siguiente = actual.replace(year=actual.year + 1, month=1)
        else:
            siguiente = actual.replace(month=actual.month + 1)
        tramos.append((max(actual, ini), min(siguiente - timedelta(days=1), fin)))
        actual = siguiente
    return tramos


# Consultas seguidas sin respuesta antes de rendirse. Un mes pesado que sí sale
# en pedazos falla a lo sumo 4 veces seguidas (el mes, la mitad, el cuarto, el
# octavo) antes de que un pedazo de dos días traiga algo. Seis seguidas
# —incluidos dos pedazos de dos días— ya no es un período pesado: es SIIFA que
# no está contestando.
SIN_RESPUESTA_SEGUIDAS = 6


class SiifaNoContesta(Exception):
    """SIIFA lleva varias consultas seguidas sin contestar nada.

    Cada consulta que se cae gasta unos 3 minutos (tres intentos de un minuto).
    El 14-10-2026, con Socorro de enero a abril, el bot siguió partiendo y
    reintentando: 53 períodos fallidos, horas de pantalla, y 176 registros.
    Parar y decir desde dónde falta ahorra esas horas.
    """

    def __init__(self, desde: date) -> None:
        super().__init__(desde.isoformat())
        self.desde = desde


class _Racha:
    """Cuenta las consultas que se caen una tras otra, sin ninguna buena en medio."""

    def __init__(self) -> None:
        self.fallas = 0


def _bajar_rango(
    cliente: SiifaClient,
    filtros: dict,
    ini: date,
    fin: date,
    filas: list[dict],
    fallidos: list[str],
    profundidad: int = 0,
    racha: _Racha | None = None,
) -> None:
    """Baja un período. Si el servidor no aguanta, lo parte en dos y reintenta.

    Lo bajado se acumula aparte y sólo se suma al informe si el período salió
    completo: así, al partir y reintentar, ningún registro queda duplicado.
    Si SIIFA deja de contestar del todo, lanza SiifaNoContesta (ver arriba).
    """
    racha = racha or _Racha()
    etiqueta = f"{ini} a {fin}"
    parcial: list[dict] = []
    try:
        for cruda in cliente.listar_seguimientos(
            fecha_creacion_inicio=ini.isoformat(),
            fecha_creacion_final=fin.isoformat(),
            **filtros,
        ):
            parcial.append(_fila_reporte(cruda))
    except SiifaApiError as exc:
        racha.fallas += 1
        if racha.fallas >= SIN_RESPUESTA_SEGUIDAS:
            raise SiifaNoContesta(ini) from exc
        # Igual que arriba: quedarse sin respuesta (status 0) significa lo mismo
        # que un 500 — el tramo pedido es demasiado pesado y hay que partirlo.
        pesado = exc.status_code >= 500 or exc.status_code == 0
        if pesado and profundidad < 4 and (fin - ini).days >= 1:
            medio = ini + (fin - ini) / 2
            logger.warning("El período %s es muy pesado para SIIFA; lo parto en dos.", etiqueta)
            _bajar_rango(cliente, filtros, ini, medio, filas, fallidos, profundidad + 1, racha)
            _bajar_rango(
                cliente,
                filtros,
                medio + timedelta(days=1),
                fin,
                filas,
                fallidos,
                profundidad + 1,
                racha,
            )
            return
        logger.error("No se pudo traer el período %s: %s", etiqueta, exc)
        fallidos.append(etiqueta)
        return

    racha.fallas = 0
    filas.extend(parcial)
    if parcial:
        logger.info(
            "Período %s: %d registros (total acumulado: %d).", etiqueta, len(parcial), len(filas)
        )


def _bajar_por_meses(
    cliente: SiifaClient,
    filtros: dict,
    ini: date,
    fin: date,
    filas: list[dict],
    fallidos: list[str],
) -> None:
    """Recorre el rango mes por mes. Si SIIFA deja de contestar, para y anota
    todo lo que faltó, desde el primer día sin respuesta hasta el final."""
    racha = _Racha()
    try:
        for mes_ini, mes_fin in _meses(ini, fin):
            _bajar_rango(cliente, filtros, mes_ini, mes_fin, filas, fallidos, racha=racha)
    except SiifaNoContesta as corte:
        fallidos.append(f"{corte.desde} a {fin}")
        # Para repetir de una sola vez todo lo que faltó, desde el primer
        # período caído (puede ser anterior al corte) hasta el final.
        primero = min(f[:10] for f in fallidos)
        logger.error(
            "SIIFA no contestó %d consultas seguidas, y cada una espera unos 3 minutos. "
            "Paro aquí para no gastar horas. Vuelva a correrlo más tarde (temprano en "
            "la mañana o en la noche suele contestar), solo lo que faltó: "
            "--por-meses --desde %s --hasta %s",
            SIN_RESPUESTA_SEGUIDAS,
            primero,
            fin,
        )


def _sin_repetidos(filas: list[dict]) -> list[dict]:
    """Quita repetidos por id de seguimiento, por si algún período se solapó."""
    vistos: set = set()
    unicas = []
    for f in filas:
        clave = f.get("id_seguimiento_factura_glosa")
        if clave in (None, ""):
            unicas.append(f)
            continue
        if clave not in vistos:
            vistos.add(clave)
            unicas.append(f)
    quitadas = len(filas) - len(unicas)
    if quitadas:
        logger.info("Se quitaron %d registro(s) repetido(s).", quitadas)
    return unicas


def ruta_para_informe_incompleto(destino: Path) -> Path:
    """Devuelve un nombre alterno, con «_PARCIAL», para un informe a medias.

    Un informe incompleto NUNCA debe pisar al bueno. Si el archivo pedido ya
    existe —por ejemplo, el informe completo de una corrida anterior— se
    perdería sin aviso. Se guarda al lado, con el nombre marcado, y el
    anterior queda intacto.
    """
    alterna = destino.with_name(f"{destino.stem}_PARCIAL{destino.suffix}")
    for n in range(2, 100):
        if not alterna.exists():
            break
        alterna = destino.with_name(f"{destino.stem}_PARCIAL_{n}{destino.suffix}")
    return alterna


def correr_diagnostico(cliente: SiifaClient) -> int:
    print("\nRevisión del sistema SIIFA — paso a paso\n" + "=" * 46)
    pasos = cliente.diagnostico()
    for nombre, ok, detalle in pasos:
        marca = "OK  " if ok else "FALLA"
        print(f"  [{marca}] {nombre}: {detalle}")
    fallo = [p for p in pasos if not p[1]]
    if fallo:
        print("\nHay que resolver lo marcado como FALLA antes de bajar el informe.\n")
        return 1
    print("\nTodo en orden: ya se puede correr el informe.\n")
    return 0


def mostrar_campos_crudos(cliente: SiifaClient, factura: str) -> int:
    """Muestra TAL CUAL lo que SIIFA devuelve de una factura, campo por campo.

    El informe se queda sólo con las columnas que ya conocemos. Si SIIFA trae
    algo más —por ejemplo, la decisión final de la EPS sobre una subsanación,
    que hoy no sale en ninguna columna—, acá se ve con su nombre exacto, y
    recién entonces se puede agregar al informe sin adivinar. No escribe nada,
    ni en SIIFA ni en disco.
    """
    n = 0
    for cruda in cliente.listar_seguimientos(numero_factura=factura):
        n += 1
        print(f"\n--- Seguimiento {n} ---")
        print(json.dumps(cruda, ensure_ascii=False, indent=2, default=str))
    if not n:
        print(f"\nSIIFA no devolvió seguimientos de la factura {factura}.\n")
        return 1
    print(f"\n{n} seguimiento(s) de la factura {factura}.\n")
    return 0


def verificar_se_puede_guardar(ruta: Path) -> None:
    """Comprueba que el informe se va a poder guardar ANTES de bajarlo.

    Bajar los 2.600 seguimientos toma varios minutos. Descubrir al final que
    la carpeta no existe, que la unidad de red no está conectada o que se
    escribió cualquier cosa en vez de una ruta es perder todo ese trabajo
    —pasó el 03-08-2026— y encima con el servidor del Ministerio ya cargado.
    """
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        # El nombre lleva el número del proceso: con cuatro IPS bajando a la
        # vez, un nombre fijo hace que una borre el archivo de prueba de otra
        # y la otra concluya «no puedo guardar acá» cuando sí puede.
        prueba = ruta.parent / f".prueba_escritura_{os.getpid()}.tmp"
        prueba.write_text("ok", encoding="utf-8")
        prueba.unlink()
    except OSError as exc:
        raise SystemExit(
            f"\nERROR: el informe no se va a poder guardar en:\n"
            f"  {ruta}\n"
            f"  ({getattr(exc, 'strerror', None) or exc})\n\n"
            "Revisá que sea la ruta de una CARPETA válida y que la unidad esté\n"
            "conectada. No bajo nada hasta que la ruta sirva.\n"
        )


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--salida", help="Ruta del Excel de salida.")
    ap.add_argument(
        "--diagnostico",
        action="store_true",
        help="Revisa conexión, credenciales y consulta. No baja información.",
    )
    ap.add_argument(
        "--tipo", choices=["GLOSA", "DEVOLUCION"], help="Filtrar por tipo (default: ambos)."
    )
    ap.add_argument(
        "--sin-respuesta", action="store_true", help="Solo lo que todavía no respondió el HUS."
    )
    ap.add_argument("--factura", help="Filtrar por número de factura (ej. HUS532426).")
    ap.add_argument("--desde", help="Fecha de creación desde (AAAA-MM-DD).")
    ap.add_argument("--hasta", help="Fecha de creación hasta (AAAA-MM-DD).")
    ap.add_argument(
        "--pagina-tam",
        type=int,
        default=REGISTROS_POR_PAGINA_DEFECTO,
        help=f"Registros por consulta (default: {REGISTROS_POR_PAGINA_DEFECTO}). "
        "Bajarlo si el servidor va lento.",
    )
    ap.add_argument(
        "--por-meses",
        action="store_true",
        help="Baja mes por mes. Cada consulta es mucho más liviana para el servidor "
        "del Ministerio. Se activa solo si la consulta completa no responde.",
    )
    ap.add_argument(
        "--ver-campos",
        action="store_true",
        help="Con --factura: muestra en pantalla todo lo que SIIFA manda de esa "
        "factura, campo por campo. No guarda nada.",
    )
    ap.add_argument("--verbose", action="store_true")
    perfiles.agregar_argumento(ap)
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )
    if not args.verbose:
        # httpx habla en inglés y con detalle técnico: sólo con --verbose.
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)

    if args.ver_campos and not args.factura:
        # Sin factura serían decenas de miles de registros en pantalla.
        raise SystemExit("ERROR: --ver-campos va con --factura (ej. --factura HUS532426).")
    if not args.diagnostico and not args.ver_campos and not args.salida:
        raise SystemExit("ERROR: falta --salida (o usar --diagnostico para revisar el sistema).")

    if args.salida:
        verificar_se_puede_guardar(Path(args.salida))

    ips = perfiles.buscar(args.ips)
    perfiles.anunciar(ips)
    usuario, password = perfiles.credenciales(ips)
    filas: list[dict] = []
    interrumpido = False
    corte_parcial = False

    with SiifaClient() as cliente:
        if args.diagnostico:
            cliente.guardar_credenciales(usuario, password)
            raise SystemExit(correr_diagnostico(cliente))

        try:
            cliente.login(usuario, password)
        except SiifaApiError as exc:
            raise SystemExit(f"\nNo se pudo entrar a SIIFA: {exc}\n")
        # Que el token sea de la IPS que se pidió. Acá no se escribe nada, pero
        # bajar el informe de otra entidad y guardarlo con el nombre de esta
        # contamina todo lo que venga después: las respuestas se arman a partir
        # de este archivo.
        perfiles.verificar_identidad(ips, cliente.nit_entidad())

        if args.ver_campos:
            raise SystemExit(mostrar_campos_crudos(cliente, args.factura))

        filtros = {
            "tipo_seguimiento": args.tipo,
            "tiene_respuesta": False if args.sin_respuesta else None,
            "numero_factura": args.factura,
            "registros_por_pagina": args.pagina_tam,
        }
        periodos_fallidos: list[str] = []
        por_partes = bool(args.por_meses)

        try:
            if args.por_meses:
                ini = _fecha(args.desde) or date(2025, 1, 1)
                fin = _fecha(args.hasta) or _fin_por_defecto()
                logger.info(
                    "Bajando por meses, de %s a %s (cada mes es una consulta liviana).", ini, fin
                )
                _bajar_por_meses(cliente, filtros, ini, fin, filas, periodos_fallidos)
            else:
                for cruda in cliente.listar_seguimientos(
                    fecha_creacion_inicio=args.desde,
                    fecha_creacion_final=args.hasta,
                    **filtros,
                ):
                    filas.append(_fila_reporte(cruda))
        except KeyboardInterrupt:
            interrumpido = True
            logger.warning("Cancelado por el usuario — guardo lo que alcancé a bajar.")
        except SiifaApiError as exc:
            # El servidor del Ministerio no aguanta la consulta completa.
            # En vez de rendirse, se reintenta mes por mes: cada consulta es
            # mucho más liviana y sí responde.
            # status_code 0 = la consulta se quedó sin respuesta (timeout de
            # lectura). Para el caso que nos ocupa significa lo mismo que un 500:
            # el servidor no puede con la consulta completa. Si sólo se
            # contemplara el 500, una corrida donde los tres intentos se agotan
            # por tiempo terminaría sin informe en vez de pasar a meses.
            if (exc.status_code >= 500 or exc.status_code == 0) and not args.por_meses:
                por_partes = True
                if filas:
                    # Haber alcanzado a bajar un pedazo NO es razón para
                    # rendirse: un informe con un pedazo no le sirve a nadie.
                    # Se sigue mes por mes y al final se quitan los repetidos
                    # por id de seguimiento, así que lo ya bajado no estorba.
                    logger.warning(
                        "La consulta completa se cortó con %d registros bajados. "
                        "Sigo mes por mes para completar el informe...",
                        len(filas),
                    )
                else:
                    logger.warning(
                        "SIIFA no aguanta la consulta completa. Lo intento mes por mes, "
                        "que es mucho más liviano para su servidor..."
                    )
                ini = _fecha(args.desde) or date(2025, 1, 1)
                fin = _fecha(args.hasta) or _fin_por_defecto()
                # Se pasa a meses PORQUE la consulta pesaba demasiado. Seguir
                # pidiéndole tandas del mismo tamaño es repetir el error a
                # pedazos: se achica también la tanda. Visto el 13-08-2026 con
                # Girón y Guane, que pasaron a meses conservando las de 1.000
                # y se atoraron igual.
                tam = filtros.get("registros_por_pagina") or REGISTROS_POR_PAGINA_DEFECTO
                if tam > 200:
                    logger.info("Y bajo la tanda de %d a 200 registros, que es lo liviano.", tam)
                    filtros["registros_por_pagina"] = 200
                try:
                    _bajar_por_meses(cliente, filtros, ini, fin, filas, periodos_fallidos)
                except KeyboardInterrupt:
                    interrumpido = True
                    logger.warning("Cancelado por el usuario — guardo lo bajado.")
            elif filas:
                # Guardar lo bajado igual: mejor un informe parcial que nada.
                # Pero queda marcado como incompleto, para que se guarde con
                # otro nombre y no pise un informe bueno anterior.
                corte_parcial = True
                logger.error(
                    "Se cortó la consulta (%s). Guardo las %d filas bajadas.", exc, len(filas)
                )
            else:
                raise SystemExit(f"\nNo se pudo consultar SIIFA: {exc}\n")

        filas = _sin_repetidos(filas)
        # Bajado por partes, cada mes puede salir completo y aun así faltar lo
        # que no cae en ninguno. Con un rango pedido a mano no se compara: el
        # total de SIIFA es de todo, no de ese rango.
        faltan = None
        if por_partes and not (args.desde or args.hasta) and not interrumpido and filas:
            faltan = _faltantes(cliente, filtros, len(filas))
            if faltan:
                logger.warning(
                    "OJO: faltan %d seguimiento(s) que SIIFA sí tiene y no cayeron en "
                    "ningún mes recorrido. El informe queda INCOMPLETO.",
                    faltan,
                )

    if periodos_fallidos:
        logger.warning(
            "OJO: no se pudo traer %d período(s): %s. "
            "El informe está incompleto en esas fechas; volvé a intentarlo más tarde.",
            len(periodos_fallidos),
            ", ".join(periodos_fallidos),
        )

    if not filas:
        logger.warning(
            "SIIFA no devolvió ningún registro con esos filtros. "
            "Probá sin filtros, o corré con --diagnostico para verificar el acceso."
        )
        return

    pedido = Path(args.salida)
    incompleto = interrumpido or corte_parcial or bool(periodos_fallidos) or bool(faltan)
    destino = ruta_para_informe_incompleto(pedido) if incompleto else pedido
    if incompleto and destino != pedido:
        logger.warning(
            "El informe quedó INCOMPLETO. Lo guardo aparte, como «%s», y NO toco «%s»: "
            "así un informe a medias nunca pisa uno bueno.",
            destino.name,
            pedido.name,
        )

    escribir_xlsx(filas, destino, alcance(args.sin_respuesta, args.desde, args.hasta, args.factura))
    sin_respuesta = sum(1 for f in filas if f["tiene_respuesta"] == "NO")
    logger.info(
        "Listo: %d seguimientos (%d sin respuesta del HUS).%s",
        len(filas),
        sin_respuesta,
        " ATENCIÓN: informe PARCIAL — está incompleto, hay que repetirlo." if incompleto else "",
    )


if __name__ == "__main__":
    main()
