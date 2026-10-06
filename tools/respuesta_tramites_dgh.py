"""respuesta_tramites_dgh.py — Llena el archivo de TRÁMITES de DGH con la respuesta dada a cada glosa.

ÚLTIMO PASO del ciclo COOSALUD: después de objetar en DGH y responder las
glosas en el portal de COOSALUD, DGH pide registrar la RESPUESTA del trámite.
Se descarga de DGH el export de seguimiento (hoja CRRPSEGUIMIENTORECEPCIONOBJECIO,
una fila por concepto/servicio objetado) y este bot le agrega las 4 columnas
del cargue, con la MISMA lógica de las respuestas del portal:

    FECHA DE CARGUE     la fecha en que se radica la respuesta (--fecha-cargue)
    CODIGO RESPUESTA    RE9502 si la glosa fue EXTEMPORÁNEA (la EPS la formuló
                        pasados los 20 días hábiles desde la radicación de la
                        factura, art. 57 Ley 1438/2011) · RE9901 si fue a tiempo
    VALOR ACEPTADO      0 (el HUS no acepta la glosa)
    OBSERVACION         texto de extemporaneidad, o el texto del área según el
                        tipo (TARIFAS/AUTORIZACION/FACTURACION/SOPORTES)

REGLA DE FACTURA COMPLETA (definida por el área):
  - Factura EXTEMPORÁNEA (RE9502): TODOS sus ítems — incluidos los CL — llevan
    la misma respuesta de extemporaneidad y la factura va completa al archivo.
  - Factura A TIEMPO (RE9901) con ítems de CALIDAD (CL): esos ítems los responde
    auditoría médica, así que la factura se QUITA COMPLETA del archivo (no solo
    el concepto CL) — se sube después, cuando las doctoras respondan su parte.
    La lista de facturas excluidas queda en un TXT junto al archivo final.
    COBERTURA (CO) NO entra aquí: la responde cartera y ya tiene su texto.

La fecha de radicación de cada factura se lee de las cabeceras del portal
(carpeta FACTURAS del "CARGUE MASIVO COOSALUD"); la fecha de la glosa sale de
la misma fila del export (FechaObjecion). Días hábiles con festivos de Colombia.

USO (sin argumentos pregunta todo; acepta rutas arrastradas):
    py respuesta_tramites_dgh.py
    py respuesta_tramites_dgh.py --plantilla "PARA CARGUE DE TRAMITES COOSALUD.xlsx" ^
        --carpeta "D:\\USUARIO CARTERA\\Desktop\\CARGUE MASIVO COOSALUD" ^
        --fecha-cargue 14/07/2026

    Las fechas de radicacion pueden venir de VARIAS fuentes a la vez (gana la
    primera que traiga cada factura) — util cuando la recepcion de DGH mezcla
    facturas de varios cargues viejos cuyas cabeceras estan repartidas:
        --carpeta se puede repetir (varios "CARGUE MASIVO ...")
        --radicaciones acepta un CONSOLIDADO FACTURAS.xlsx, un CONSOLIDADO
          RESPUESTAS (hoja con FACTURA y FECHA RADICACION), cabeceras sueltas
          o una carpeta con esos xlsx (tambien repetible)

Requiere consolidar_coosalud.py en la misma carpeta (comparten textos y motor
de días hábiles).
"""

from __future__ import annotations

import argparse
import sys
import traceback
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def _salir_con_aviso(mensaje: str) -> None:
    """Muestra el aviso y espera Enter antes de cerrar.

    El .bat de este bot no tiene pausa: sin esto, la ventana se cerraba sola y
    el auditor no alcanzaba a leer qué faltaba.
    """
    print(mensaje)
    try:
        input("\n  Presiona Enter para salir...")
    except EOFError:
        pass
    sys.exit(1)


try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except ImportError:  # pragma: no cover
    _salir_con_aviso("Falta openpyxl. Instalar con:  py -m pip install openpyxl")

try:
    from consolidar_coosalud import (
        CARPETA_FACTURAS,
        COD_RTA_EXTEMPORANEA,
        COD_RTA_NORMAL,
        DIAS_HABILES_EPS,
        obs_extemporanea,
        OBS_POR_TIPO,
        TIPO_POR_PREFIJO,
        a_fecha,
        buscar_archivos,
        consolidar_facturas,
        dias_habiles_entre,
        norm_factura,
        norm_header,
        norm_texto,
    )
except ImportError:
    _salir_con_aviso("ERROR: falta consolidar_coosalud.py en la misma carpeta que este script.")

# Nombres EXACTOS del archivo de ejemplo del área (incluye espacios finales
# en las dos primeras — así vienen en la plantilla real y así se respetan).
COLS_NUEVAS = ["FECHA DE CARGUE ", "CODIGO RESPUESTA ", "VALOR ACEPTADO", "OBSERVACION"]


def limpiar_ruta(texto: str) -> str:
    return texto.strip().strip('"').strip("'").strip()


def pedir(mensaje: str) -> str:
    try:
        return input(mensaje)
    except EOFError:
        return ""


def cargar_radicaciones(carpeta: Path) -> dict[str, object]:
    """factura_norm -> fecha_radicacion, desde las cabeceras HUS*.xlsx del portal."""
    archivos = buscar_archivos(carpeta, CARPETA_FACTURAS, "*.xlsx")
    if not archivos:
        raise ValueError(
            f"No encontré cabeceras de factura en {carpeta / CARPETA_FACTURAS}. "
            'Debe ser la carpeta "CARGUE MASIVO COOSALUD" del masivo.'
        )
    h_fact, f_fact = consolidar_facturas(archivos)
    mapa = {norm_header(h): i for i, h in enumerate(h_fact)}
    idx_fact = mapa.get(norm_header("numero_factura"))
    idx_rad = mapa.get(norm_header("fecha_radicacion"))
    if idx_fact is None or idx_rad is None:
        raise ValueError("Las cabeceras de factura no traen numero_factura/fecha_radicacion.")
    radicacion: dict[str, object] = {}
    for r in f_fact:
        f = norm_factura(r[idx_fact])
        fec = a_fecha(r[idx_rad])
        if fec and f not in radicacion:
            radicacion[f] = fec
    return radicacion


def _hdr_squash(valor: object) -> str:
    """'fecha_radicacion' / 'FECHA RADICACION ' / 'FechaRadicacion' -> 'FECHARADICACION'."""
    import re as _re

    return _re.sub(r"[^A-Z]", "", str(valor or "").upper())


def leer_radicaciones_archivo(ruta: Path) -> dict[str, object]:
    """factura_norm -> fecha_radicacion desde CUALQUIER xlsx que traiga las dos
    columnas: cabecera del portal (numero_factura/fecha_radicacion), CONSOLIDADO
    FACTURAS.xlsx, o la hoja BASE/FACTURAS de un CONSOLIDADO RESPUESTAS (FACTURA
    + FECHA RADICACION). Las columnas se ubican por el texto del encabezado."""
    out: dict[str, object] = {}
    try:
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception:
        return out
    try:
        for ws in wb.worksheets:
            filas = ws.iter_rows(values_only=True)
            hdr = next(filas, None)
            if not hdr:
                continue
            hs = [_hdr_squash(c) for c in hdr]
            idx_f = next((i for i, h in enumerate(hs) if h in ("NUMEROFACTURA", "FACTURA")), None)
            idx_r = next((i for i, h in enumerate(hs) if "FECHA" in h and "RADICACION" in h), None)
            if idx_f is None or idx_r is None:
                continue
            for r in filas:
                if idx_f >= len(r) or idx_r >= len(r):
                    continue
                f = norm_factura(r[idx_f])
                fec = a_fecha(r[idx_r])
                if f and fec and f not in out:
                    out[f] = fec
            if out:
                break  # con la primera hoja util alcanza
    finally:
        wb.close()
    return out


def cargar_radicaciones_fuentes(carpetas: list[Path], extras: list[Path]) -> dict[str, object]:
    """Une radicaciones de VARIAS fuentes (gana la primera que traiga la factura):
    - carpetas de cargue masivo (con subcarpeta FACTURAS\\ de cabeceras),
    - archivos o carpetas extra (--radicaciones): consolidados o cabeceras sueltas."""
    radicacion: dict[str, object] = {}
    for c in carpetas:
        try:
            parte = cargar_radicaciones(c)
        except ValueError as exc:
            print(f"  OJO: {exc}")
            continue
        nuevas = sum(1 for k in parte if k not in radicacion)
        for k, v in parte.items():
            radicacion.setdefault(k, v)
        print(f"  {c}: {len(parte)} facturas ({nuevas} nuevas)")
    for x in extras:
        if x.is_file():
            archivos = [x]
        elif x.is_dir():
            archivos = sorted(p for p in x.rglob("*.xlsx") if not p.name.startswith(("~$", ".")))
        else:
            print(f"  OJO: no existe la fuente de radicaciones: {x}")
            continue
        parte = {}
        for a in archivos:
            for k, v in leer_radicaciones_archivo(a).items():
                parte.setdefault(k, v)
        nuevas = sum(1 for k in parte if k not in radicacion)
        for k, v in parte.items():
            radicacion.setdefault(k, v)
        print(f"  {x}: {len(parte)} facturas ({nuevas} nuevas)")
    return radicacion


def procesar(
    plantilla: Path,
    radicacion: dict[str, object],
    fecha_cargue,
    salida: Path | None,
    max_facturas: int = 499,
    omitir: set[str] | None = None,
) -> int:
    omitir = omitir or set()

    print(f"Leyendo el export de trámites: {plantilla.name} ...")
    wb = openpyxl.load_workbook(plantilla, read_only=True, data_only=True)
    nombre_hoja = wb.sheetnames[0]
    ws = wb[nombre_hoja]
    filas = list(ws.iter_rows(values_only=True))
    wb.close()
    if not filas:
        raise ValueError(f"'{plantilla.name}' está vacío.")
    hdr = [norm_texto(c) for c in filas[0]]
    try:
        col_fact = hdr.index("FacturaCartera.Factura")
        col_fobj = hdr.index("FechaObjecion")
        col_cod = hdr.index("ListadoConceptos.ConceptoObjecion.Codigo")
    except ValueError:
        raise ValueError(
            f"'{plantilla.name}' no parece el export de trámites de DGH "
            "(faltan FacturaCartera.Factura / FechaObjecion / "
            "ListadoConceptos.ConceptoObjecion.Codigo)."
        ) from None
    # Si la plantilla ya trae las columnas nuevas (re-corrida), no duplicarlas.
    hdr_base = [h for h in hdr if h.upper() not in {c.upper() for c in COLS_NUEVAS}]
    n_base = len(hdr_base)

    # PASADA 1: calcular la respuesta de cada fila y marcar las facturas
    # INCOMPLETAS (a tiempo con ítems CL/CO de auditoría médica, o sin fecha
    # de radicación). Esas facturas se quitan COMPLETAS del archivo.
    sin_rad: set[str] = set()
    blanco: dict[str, int] = {}
    facturas_incompletas: set[str] = set()
    dia_cache: dict[tuple[str, str], int] = {}
    calculadas: list[tuple[str, list]] = []  # (factura_norm, fila completa)
    ya_subidas = 0
    for r in filas[1:]:
        base = list(r[:n_base]) + [None] * (n_base - len(r))
        fkey = norm_factura(r[col_fact])
        if fkey in omitir:
            # Factura cuya respuesta de trámite YA se subió a DGH en un cargue
            # anterior: no va (repetirla marcaría error).
            ya_subidas += 1
            continue
        rad = radicacion.get(fkey)
        fobj = a_fecha(r[col_fobj])
        codigo = norm_texto(r[col_cod])
        tipo = TIPO_POR_PREFIJO.get(codigo[:2].upper(), "")

        if rad is None or fobj is None:
            sin_rad.add(fkey)
            facturas_incompletas.add(fkey)
            calculadas.append((fkey, base + [fecha_cargue, "", 0, ""]))
            continue
        clave = (fkey, str(fobj))
        if clave not in dia_cache:
            dia_cache[clave] = dias_habiles_entre(rad, fobj)
        if dia_cache[clave] > DIAS_HABILES_EPS:
            # Extemporánea: TODOS los ítems (incluidos CL) van con RE9502.
            calculadas.append(
                (
                    fkey,
                    base
                    + [
                        fecha_cargue,
                        COD_RTA_EXTEMPORANEA,
                        0,
                        obs_extemporanea(dia_cache[clave], rad),
                    ],
                )
            )
        else:
            obs = OBS_POR_TIPO.get(tipo, "")
            if not obs:
                # Tipo a tiempo sin texto del área (hoy solo CALIDAD): lo
                # responde auditoría médica, así que la factura ENTERA se
                # queda por fuera de este cargue.
                blanco[tipo or codigo[:2].upper()] = blanco.get(tipo or "?", 0) + 1
                facturas_incompletas.add(fkey)
                calculadas.append((fkey, base + [fecha_cargue, "", 0, ""]))
            else:
                calculadas.append((fkey, base + [fecha_cargue, COD_RTA_NORMAL, 0, obs]))

    # PASADA 2: solo las facturas COMPLETAS van al archivo.
    salida_filas = [fila for fkey, fila in calculadas if fkey not in facturas_incompletas]
    n_ext = sum(1 for f in salida_filas if f[n_base + 1] == COD_RTA_EXTEMPORANEA)
    n_ok = sum(1 for f in salida_filas if f[n_base + 1] == COD_RTA_NORMAL)

    # El cargue de trámites de DGH acepta máximo ~500 facturas: se parte en
    # LOTES de max_facturas facturas (una factura NUNCA se parte entre lotes).
    orden_facturas: list[str] = []
    filas_por_factura: dict[str, list[list]] = {}
    for fkey, fila in calculadas:
        if fkey in facturas_incompletas:
            continue
        if fkey not in filas_por_factura:
            orden_facturas.append(fkey)
            filas_por_factura[fkey] = []
        filas_por_factura[fkey].append(fila)

    lotes_facturas = [
        orden_facturas[i : i + max_facturas] for i in range(0, len(orden_facturas), max_facturas)
    ]
    base_nombre = salida or plantilla.with_name(
        f"MASIVO COOSALUD {fecha_cargue.strftime('%d%m%Y')}.xlsx"
    )
    archivos_salida: list[tuple[Path, int, int]] = []
    for n_lote, facturas_lote in enumerate(lotes_facturas, 1):
        if len(lotes_facturas) == 1:
            out = base_nombre
        else:
            out = base_nombre.with_name(f"{base_nombre.stem} LOTE {n_lote:02d}.xlsx")
        filas_lote = [fila for fkey in facturas_lote for fila in filas_por_factura[fkey]]
        wb2 = openpyxl.Workbook()
        ws2 = wb2.active
        ws2.title = nombre_hoja
        ws2.append(hdr_base + COLS_NUEVAS)
        for f in filas_lote:
            ws2.append(f)
        col_fc = n_base + 1
        for row_i in range(2, len(filas_lote) + 2):
            ws2.cell(row=row_i, column=col_fc).number_format = "DD/MM/YYYY"
        for i, h in enumerate(hdr_base + COLS_NUEVAS, start=1):
            ws2.column_dimensions[get_column_letter(i)].width = max(12, min(42, len(str(h)) + 4))
        wb2.save(out)
        archivos_salida.append((out, len(facturas_lote), len(filas_lote)))
    out = base_nombre  # para el TXT de pendientes

    total_facturas = len({fkey for fkey, _ in calculadas})
    facturas_salida = total_facturas - len(facturas_incompletas)
    print("\n===== LISTO =====")
    for ruta, n_fact, n_filas in archivos_salida:
        print(f"  {ruta.name:46} {n_fact:>4} facturas · {n_filas:>6} conceptos")
    print(
        f"  TOTAL: {len(archivos_salida)} archivo(s) · {len(salida_filas)} conceptos · "
        f"{facturas_salida} facturas (de {total_facturas}) · máx {max_facturas} facturas por archivo"
    )
    if omitir:
        print(
            f"  OMITIDAS: {len(omitir)} facturas en la lista de ya-subidas a DGH "
            f"({ya_subidas} conceptos saltados)."
        )
    print(f"  Extemporáneas ({COD_RTA_EXTEMPORANEA}): {n_ext}")
    print(f"  A tiempo ({COD_RTA_NORMAL}) con texto del área: {n_ok}")
    if facturas_incompletas:
        pend = out.with_name(out.stem + " - FACTURAS PENDIENTES AUDITORIA MEDICA.txt")
        pend.write_text("\n".join(sorted(facturas_incompletas)) + "\n", encoding="utf-8")
        print(
            f"  QUITADAS del archivo: {len(facturas_incompletas)} facturas COMPLETAS "
            f"(a tiempo con ítems CL/CO de auditoría médica"
            + (f"; {len(sin_rad)} sin radicación" if sin_rad else "")
            + ")."
        )
        print(f"    Lista guardada en: {pend.name}")
        print("    Se suben después, cuando las doctoras respondan su parte.")
        if blanco:
            print(
                "    Ítems que esperan a auditoría médica: "
                + " · ".join(f"{t}: {n}" for t, n in blanco.items())
            )
    print(f"  FECHA DE CARGUE: {fecha_cargue.strftime('%d/%m/%Y')} · VALOR ACEPTADO: 0 en todas")
    return 0


def preguntar_archivo(titulo: str, patron: str) -> Path | None:
    lugares = [
        AQUI,
        AQUI.parent,
        Path.home() / "Downloads",
        Path.home() / "Desktop",
        Path(r"D:\USUARIO CARTERA\Desktop"),
        Path(r"D:\USUARIO CARTERA\Downloads"),
    ]
    cands: dict[Path, float] = {}
    for lugar in lugares:
        if lugar.is_dir():
            for f in lugar.glob(patron):
                if not f.name.startswith("~$"):
                    cands[f] = f.stat().st_mtime
    lista = sorted(cands, key=cands.get, reverse=True)[:5]
    print(f"\n--- {titulo} ---")
    if lista:
        for i, c in enumerate(lista, 1):
            print(f"    {i}) {c}")
        r = limpiar_ruta(pedir("  Escribe el numero, o arrastra aqui el archivo y Enter: "))
    else:
        r = limpiar_ruta(pedir("  Arrastra aqui el archivo y presiona Enter: "))
    if r.isdigit() and lista and 1 <= int(r) <= len(lista):
        return lista[int(r) - 1]
    if r:
        p = Path(r)
        if p.exists():
            return p
        print(f"  ERROR: no existe: {p}")
        return None
    return lista[0] if lista else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Llena el export de trámites de DGH con la respuesta de cada glosa."
    )
    p.add_argument("--plantilla", default=None, help="Export de DGH (PARA CARGUE DE TRAMITES...).")
    p.add_argument(
        "--carpeta",
        action="append",
        default=None,
        help='Carpeta "CARGUE MASIVO COOSALUD" con cabeceras (repetible: varios cargues).',
    )
    p.add_argument(
        "--radicaciones",
        action="append",
        default=None,
        metavar="XLSX_O_CARPETA",
        help="Fuente EXTRA de fechas de radicación (repetible): CONSOLIDADO "
        "FACTURAS.xlsx, un CONSOLIDADO RESPUESTAS (hoja con FACTURA y FECHA "
        "RADICACION), cabeceras sueltas, o una carpeta con esos xlsx.",
    )
    p.add_argument("--fecha-cargue", default=None, help="Fecha del cargue DD/MM/AAAA (def: hoy).")
    p.add_argument(
        "--salida", default=None, help="Ruta del archivo final (def: MASIVO COOSALUD <fecha>.xlsx)."
    )
    p.add_argument(
        "--omitir-facturas",
        default=None,
        help="TXT con facturas (una por línea) cuya respuesta de trámite YA se "
        "subió a DGH: se dejan fuera para no repetirlas.",
    )
    p.add_argument(
        "--max-facturas-lote",
        type=int,
        default=499,
        help="Máximo de facturas por archivo (el cargue de trámites de DGH "
        "acepta hasta ~500). Def: 499. Si hay más, salen LOTE 01, LOTE 02, ...",
    )
    args = p.parse_args(argv)

    print("=" * 72)
    print("   RESPUESTA DE TRAMITES DGH - agrega las 4 columnas de respuesta")
    print("=" * 72)

    plantilla = (
        Path(args.plantilla)
        if args.plantilla
        else preguntar_archivo("PASO A: el export de tramites de DGH", "*TRAMITES*.xlsx")
    )
    if not plantilla or not plantilla.is_file():
        print("  Sin el export de DGH no puedo continuar.")
        return 1
    if args.carpeta:
        carpetas = [Path(c) for c in args.carpeta]
    elif args.radicaciones:
        carpetas = []  # con fuentes extra alcanza; la carpeta del masivo es opcional
    else:
        c = preguntar_archivo(
            'PASO B: la carpeta "CARGUE MASIVO COOSALUD" del masivo', "CARGUE MASIVO*"
        )
        carpetas = [c] if c else []
    for c in carpetas:
        if not c.is_dir():
            print(f"  ERROR: no es una carpeta: {c}")
            return 1
    if not carpetas and not args.radicaciones:
        print("  Sin la carpeta del masivo (o --radicaciones) no puedo continuar.")
        return 1
    extras = [Path(x) for x in (args.radicaciones or [])]
    if args.fecha_cargue:
        try:
            fecha_cargue = datetime.strptime(args.fecha_cargue, "%d/%m/%Y").date()
        except ValueError:
            print(f"  ERROR: --fecha-cargue debe ser DD/MM/AAAA. Recibido: {args.fecha_cargue}")
            return 1
    else:
        hoy = datetime.now().strftime("%d/%m/%Y")
        r = limpiar_ruta(pedir(f"\n  Fecha del cargue DD/MM/AAAA (Enter = {hoy}): "))
        try:
            fecha_cargue = datetime.strptime(r or hoy, "%d/%m/%Y").date()
        except ValueError:
            print("  Fecha invalida.")
            return 1

    try:
        omitir: set[str] = set()
        if args.omitir_facturas:
            p_omit = Path(args.omitir_facturas)
            if not p_omit.is_file():
                print(f"  ERROR: no existe el archivo de --omitir-facturas: {p_omit}")
                return 1
            with p_omit.open(encoding="utf-8", errors="replace") as fh:
                omitir = {norm_factura(lin) for lin in fh if lin.strip()}
            print(f"  Se omitirán {len(omitir)} facturas ya subidas a DGH ({p_omit.name}).")
        print("\nLeyendo fechas de radicación:")
        radicacion = cargar_radicaciones_fuentes(carpetas, extras)
        print(f"  TOTAL: {len(radicacion)} facturas con fecha de radicación.")
        if not radicacion:
            print("  Sin radicaciones no se puede calcular la extemporaneidad.")
            return 1
        return procesar(
            plantilla,
            radicacion,
            fecha_cargue,
            Path(args.salida) if args.salida else None,
            max_facturas=max(1, args.max_facturas_lote),
            omitir=omitir,
        )
    except ValueError as exc:
        print(f"\n  ERROR: {exc}")
        return 1


if __name__ == "__main__":
    codigo = 1
    try:
        codigo = main()
    except KeyboardInterrupt:
        print("\n  Cancelado por el usuario.")
    except Exception:
        # Un error inesperado se muestra entero y la ventana espera: antes se
        # cerraba sola y el auditor no alcanzaba a ver qué pasó.
        print("\n  ERROR INESPERADO (copie todo esto y péguelo en el chat):\n")
        traceback.print_exc()
    pedir("\n  Presiona Enter para salir...")
    raise SystemExit(codigo)
