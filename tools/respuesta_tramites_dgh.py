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
                        tipo (TARIFAS/AUTORIZACION/FACTURACION/SOPORTES/COBERTURA)

LA HOJA DE CARTERA MANDA (CO-04, 13-10-2026). Con --glosas-y-devoluciones, la
extemporaneidad es la de esa hoja: la FECHA RADICACION del hospital y los DIAS
RADICACION VS RECEPCION, tal cual. Más de 20: todo RE9502, incluida la calidad.
Así salió el MASIVO del paquete del 09-10: las 379 facturas pasaban de 20 días
(de 25 a 380). Sin la hoja, se avisa y se cuenta con la radicación del portal
VCO contra la fecha de cada glosa, con la MISMA función que arma las respuestas
de VCO (`generar_respuestas_glosas`). Ojo: en las facturas viejas o devueltas,
la radicación de VCO es la del cargue en el portal, y así el 09-10 todo salía a
tiempo cuando no lo era. La FechaObjecion del export no se usa para nada de
esto: es la fecha del cargue de las OBJECIONES en DGH.

Cada concepto del export se amarra a sus glosas por el texto: DGH guarda en
ListadoConceptos.Observaciones las líneas «CÓDIGO justificación$valor» del
CRDOBSERV, que son las de cada glosa del portal. El concepto que no amarra con
ninguna glosa de las fuentes no es de este paquete y no va.

LA CALIDAD VA DENTRO DEL LOTE (CO-29): la factura nunca se saca del archivo.
  - Extemporánea: RE9502, incluidos los conceptos CL.
  - A tiempo, concepto CL: el texto de --texto-calidad (un TXT). Sin él, el
    concepto queda en blanco, se avisa y queda en el REVISAR: decide el auditor
    si va la respuesta de las médicas o una nuestra (P-10).
  - COBERTURA (CO) la responde cartera y tiene su texto.

Lo que no es del paquete (facturas sin glosas o sin radicación en las fuentes,
objeciones anuladas en DGH, facturas de --omitir-facturas) no va en el MASIVO y
queda listado en el REVISAR, con la fecha de su recepción en DGH.

Máximo 400 facturas por archivo (CO-27); una factura nunca se parte.

USO (sin argumentos pregunta todo; acepta rutas arrastradas):
    py respuesta_tramites_dgh.py
    py respuesta_tramites_dgh.py --plantilla "RECEPCIONES_DE_OBJECIONES.xlsx" ^
        --carpeta "D:\\USUARIO CARTERA\\Documents\\COOSALUD 09-10-2026\\COOSALUD 1\\CARGUE MASIVO COOSALUD" ^
        --glosas-y-devoluciones "GLOSAS_Y_DEVOLUCIONES_13_OCTUBRE.xlsx" --fecha-cargue 13/10/2026

    Las fechas pueden venir de VARIAS fuentes a la vez (gana la primera que
    traiga cada factura) — util cuando la recepcion de DGH mezcla facturas de
    varios cargues viejos:
        --carpeta se puede repetir (varios "CARGUE MASIVO ..."): de cada una se
          leen las cabeceras (FACTURAS) y las glosas (GLOSAS)
        --radicaciones acepta un CONSOLIDADO FACTURAS.xlsx, un CONSOLIDADO
          RESPUESTAS o GLOSAS (con las glosas y su fecha), cabeceras sueltas
          o una carpeta con esos xlsx (tambien repetible)

Requiere consolidar_coosalud.py en la misma carpeta (comparten textos y motor
de días hábiles).
"""

from __future__ import annotations

import argparse
import re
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
        pass  # adorno: sin teclado para el Enter, se sale igual: el mensaje ya salió en pantalla
    sys.exit(1)


try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except ImportError:  # pragma: no cover
    _salir_con_aviso("Falta openpyxl. Instalar con:  py -m pip install openpyxl")

try:
    from consolidar_coosalud import (
        CARPETA_FACTURAS,
        CARPETA_GLOSAS,
        COD_RTA_EXTEMPORANEA,
        COD_RTA_NORMAL,
        obs_extemporanea,
        OBS_POR_TIPO,
        TIPO_POR_PREFIJO,
        a_fecha,
        buscar_archivos,
        consolidar_facturas,
        consolidar_glosas,
        fmt_valor,
        generar_respuestas_glosas,
        leer_hoja_control,
        lineas_de_la_recepcion_del_paquete,
        recepciones_de_la_hoja,
        resumen_hoja_control,
        norm_codigo,
        norm_factura,
        norm_header,
        norm_texto,
    )
except ImportError:
    _salir_con_aviso("ERROR: falta consolidar_coosalud.py en la misma carpeta que este script.")

# Nombres EXACTOS del archivo de ejemplo del área (incluye espacios finales
# en las dos primeras — así vienen en la plantilla real y así se respetan).
COLS_NUEVAS = ["FECHA DE CARGUE ", "CODIGO RESPUESTA ", "VALOR ACEPTADO", "OBSERVACION"]

# «LO MAXIMO EN FACTURAS SON 400» (CO-27, 18-09-2026). El cargue de DGH aguanta
# ~500, pero manda lo que dijo el auditor.
MAX_FACTURAS_LOTE = 400

LIMITE_CELDA_EXCEL = 32767

# Las columnas del portal que hacen falta de cada glosa (del GLOSAS HUS*.xlsx, o
# de un CONSOLIDADO GLOSAS / RESPUESTAS, que las traen con el mismo nombre).
COLS_GLOSA = [
    "id_glosa",
    "numero_factura",
    "codigo_glosa",
    "tipo_glosa",
    "justificacion_glosa",
    "valor_total_glosa",
    "fecha_glosa",
]
COLS_GLOSA_REQ = ["numero_factura", "codigo_glosa", "justificacion_glosa", "valor_total_glosa"]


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


def _proyectar_glosas(headers: list, filas: list[list]) -> list[list] | None:
    """Filas de glosas en el orden de COLS_GLOSA, o None si faltan columnas."""
    mapa = {norm_header(h): i for i, h in enumerate(headers or [])}
    if any(norm_header(c) not in mapa for c in COLS_GLOSA_REQ):
        return None
    pos = [mapa.get(norm_header(c)) for c in COLS_GLOSA]
    return [[f[i] if i is not None and i < len(f) else None for i in pos] for f in filas]


def leer_glosas_archivo(ruta: Path) -> list[list]:
    """Glosas (orden COLS_GLOSA) de la primera hoja que las traiga: GLOSAS HUS*.xlsx
    del portal, CONSOLIDADO GLOSAS o la hoja BASE de un CONSOLIDADO RESPUESTAS."""
    try:
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception:
        return []
    try:
        for ws in wb.worksheets:
            filas = ws.iter_rows(values_only=True)
            hdr = next(filas, None)
            if not hdr:
                continue
            resto = [list(r) for r in filas if r and any(c is not None for c in r)]
            proyectadas = _proyectar_glosas(list(hdr), resto)
            if proyectadas is not None:
                return proyectadas
    finally:
        wb.close()
    return []


def cargar_glosas_fuentes(carpetas: list[Path], extras: list[Path]) -> list[list]:
    """Todas las glosas del portal que hay en las fuentes (orden COLS_GLOSA), sin
    repetir: las de la subcarpeta GLOSAS de cada cargue masivo y las de los
    consolidados de --radicaciones. Se reconocen por id_glosa."""
    vistas: set = set()
    out: list[list] = []

    def sumar(filas: list[list]) -> int:
        n = 0
        for f in filas:
            ident = norm_codigo(f[0])
            clave = ident or tuple(norm_texto(c) for c in f)
            if clave in vistas:
                continue
            vistas.add(clave)
            out.append(f)
            n += 1
        return n

    for c in carpetas:
        archivos = buscar_archivos(c, CARPETA_GLOSAS, "*.xlsx")
        if not archivos:
            print(f"  OJO: {c} no trae la carpeta {CARPETA_GLOSAS} con las glosas del portal.")
            continue
        h, filas, _ = consolidar_glosas(archivos)
        print(f"  {c}: {sumar(_proyectar_glosas(h, filas) or [])} glosas")
    for x in extras:
        if x.is_file():
            archivos = [x]
        elif x.is_dir():
            archivos = sorted(p for p in x.rglob("*.xlsx") if not p.name.startswith(("~$", ".")))
        else:
            continue
        n = sum(sumar(leer_glosas_archivo(a)) for a in archivos)
        if n:
            print(f"  {x}: {n} glosas")
    return out


def _linea_glosa(codigo: object, justificacion: object, valor: object) -> str:
    """La línea con que cada glosa queda en la OBSERVACION FINAL del consolidado,
    de ahí en el CRDOBSERV del OBJECIONES y de ahí en ListadoConceptos.Observaciones
    del export de DGH (misma fórmula que `consolidar_glosas`)."""
    return f"{norm_texto(codigo)} {norm_texto(justificacion)}${fmt_valor(valor)}"


def _plano(texto: object) -> str:
    """Texto con los saltos de DGH (_x000d_, \\r, \\n) y espacios hechos un solo
    espacio, con un espacio a cada lado para buscar líneas completas."""
    t = str(texto or "").replace("_x000d_", " ").replace("_x000D_", " ")
    return " " + re.sub(r"\s+", " ", t).strip() + " "


def respuestas_por_factura(
    glosas: list[list],
    radicacion: dict[str, object],
    control: dict[str, tuple[object, int | None]] | None = None,
    recepciones: dict[str, object] | None = None,
    recepcion_paquete=None,
    resumen: dict | None = None,
) -> dict[str, list[dict]]:
    """factura_norm -> la respuesta de cada glosa, calculada con la MISMA función
    que arma las respuestas del portal VCO (`generar_respuestas_glosas`): días
    hábiles entre la radicación y la fecha de ESA glosa, o la cuenta de la hoja
    de Cartera si la factura está en `control` (CO-04, 13-10-2026).

    P-172 (09-12-2026): la que no tiene la cuenta de la hoja se cuenta hasta la
    recepción del paquete (`recepcion_paquete`, o la que más se repite en
    `recepciones`), igual que en la planilla de VCO. `resumen`, si se da, recibe el
    resumen de la cuenta, para decirlo en pantalla."""
    h_fact = ["numero_factura", "fecha_radicacion"]
    f_fact = [[f, r] for f, r in radicacion.items()]
    headers, filas, res = generar_respuestas_glosas(
        COLS_GLOSA,
        glosas,
        h_fact,
        f_fact,
        None,
        control,
        recepciones=recepciones,
        recepcion_paquete=recepcion_paquete,
    )
    if resumen is not None:
        resumen.update(res)
    ix = {h: i for i, h in enumerate(headers)}
    out: dict[str, list[dict]] = {}
    for r in filas:
        fkey = norm_factura(r[ix["numero_factura"]])
        out.setdefault(fkey, []).append(
            {
                "linea": _plano(
                    _linea_glosa(
                        r[ix["codigo_glosa"]],
                        r[ix["justificacion_glosa"]],
                        r[ix["valor_total_glosa"]],
                    )
                ).strip(),
                "rad": r[ix["FECHA RADICACION"]],
                "dia": r[ix["DIA"]],
                "ext": r[ix["EXTEMPORANEA"]],
            }
        )
    return out


SIN_AMARRE = "Sus glosas no están en las fuentes (otra recepción de DGH u otro paquete)"


def respuesta_concepto(
    gl: list[dict], observaciones: object, concepto: str, texto_calidad: str | None
) -> tuple[str, str, str]:
    """(código, observación, motivo para el REVISAR) de un concepto del export.

    `gl` son las glosas de su factura. Las del concepto se buscan SIEMPRE por su
    línea en las Observaciones: un concepto de otra recepción de la misma
    factura no puede llevarse la respuesta del paquete (SIN_AMARRE: no va).
    Si sus glosas mezclan extemporánea con a tiempo, no se adivina: queda en
    blanco para el auditor."""
    plano = _plano(observaciones)
    candidatas = [g for g in gl if f" {g['linea']} " in plano]
    if not candidatas:
        return "", "", SIN_AMARRE
    exts = {g["ext"] for g in candidatas}
    if exts == {"SI"}:
        dia = min(g["dia"] for g in candidatas)
        return COD_RTA_EXTEMPORANEA, obs_extemporanea(dia, candidatas[0]["rad"]), ""
    if "SI" in exts:
        return "", "", "Sus glosas mezclan extemporáneas y a tiempo"
    # Sin fecha en el portal se contesta de fondo, como en VCO (CO-04), y se avisa.
    aviso = (
        "Glosa sin fecha en el portal: va de fondo, sin comprobar si era extemporánea"
        if "SIN FECHA" in exts
        else ""
    )
    tipo = TIPO_POR_PREFIJO.get(concepto[:2].upper(), "")
    if tipo == "CALIDAD":
        if texto_calidad:
            return COD_RTA_NORMAL, texto_calidad, aviso or "CALIDAD con --texto-calidad (P-10)"
        return "", "", "CALIDAD a tiempo sin respuesta: la de las médicas o --texto-calidad (P-10)"
    obs = OBS_POR_TIPO.get(tipo, "")
    if not obs:
        return "", "", f"El concepto {concepto} no tiene texto del área"
    return COD_RTA_NORMAL, obs, aviso


def leer_texto_auditor(ruta: Path) -> str:
    """El TXT que escribe el auditor, guardado como UTF-8 o como ANSI (el Bloc de
    notas de Windows), en una sola línea."""
    crudo = ruta.read_bytes()
    for codificacion in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            texto = crudo.decode(codificacion)
        except UnicodeDecodeError:
            continue  # adorno: se prueba la codificación siguiente; si ninguna sirve, abajo se lee como latin-1
        if codificacion == "utf-16" and not crudo.startswith((b"\xff\xfe", b"\xfe\xff")):
            continue
        return " ".join(texto.split())
    return " ".join(crudo.decode("latin-1").split())


COLS_REVISAR = [
    "FACTURA",
    "FECHA RECEPCION DGH",
    "ListadoConceptos.Oid",
    "CONCEPTO",
    "SERVICIO",
    "VALOR",
    "MOTIVO",
    "CODIGO RESPUESTA",
    "OBSERVACIONES DGH",
]


def armar_masivo(
    plantilla: Path,
    radicacion: dict[str, object],
    fecha_cargue,
    salida: Path | None,
    max_facturas: int = MAX_FACTURAS_LOTE,
    omitir: set[str] | None = None,
    glosas: dict[str, list[dict]] | None = None,
    texto_calidad: str | None = None,
) -> dict:
    """Lee el export, decide la respuesta de cada concepto y escribe los MASIVO (de a
    `max_facturas` facturas, sin partir ninguna) y el REVISAR. No imprime nada: lo usan
    `procesar` (la consola) y el paquete de COOSALUD del motor
    (`app/services/paquete_coosalud.py`, CO-32). Devuelve lo que se hizo.

    `glosas` = `respuestas_por_factura(...)`: la respuesta de cada glosa del
    portal, por factura. Lo que no tenga glosas ahí no es del paquete."""
    omitir = omitir or set()
    glosas = glosas or {}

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
        col_cod = hdr.index("ListadoConceptos.ConceptoObjecion.Codigo")
        col_oid = hdr.index("ListadoConceptos.Oid")
    except ValueError:
        raise ValueError(
            f"'{plantilla.name}' no parece el export de SEGUIMIENTO de DGH "
            "(faltan FacturaCartera.Factura / ListadoConceptos.ConceptoObjecion.Codigo / "
            "ListadoConceptos.Oid). El de RECEPCIÓN (26 columnas) no sirve: no trae el Oid "
            "de cada concepto."
        ) from None
    opc = {h: i for i, h in enumerate(hdr)}

    def col(r: tuple, nombre: str) -> object:
        i = opc.get(nombre)
        return r[i] if i is not None and i < len(r) else None

    # Si la plantilla ya trae las columnas nuevas (re-corrida), no duplicarlas.
    # (los nombres se comparan sin el espacio del final: `hdr` ya viene recortado)
    nuevas = {c.strip().upper() for c in COLS_NUEVAS}
    hdr_base = [h for h in hdr if h.upper() not in nuevas]
    n_base = len(hdr_base)

    fuera: list[list] = []  # no van en el MASIVO
    revisar: list[list] = []  # van, pero alguien tiene que mirarlos
    orden_facturas: list[str] = []
    filas_por_factura: dict[str, list[list]] = {}
    for r in filas[1:]:
        if not r or all(c is None for c in r):
            continue
        base = list(r[:n_base]) + [None] * (n_base - len(r))
        fkey = norm_factura(r[col_fact])
        concepto = norm_texto(r[col_cod])
        renglon_rev = [
            norm_texto(r[col_fact]),
            col(r, "FechaDocumento"),
            r[col_oid],
            concepto,
            norm_texto(col(r, "ListadoConceptos.ServicioProductoFactura.Codigo")),
            col(r, "ListadoConceptos.ValorObjecion"),
        ]
        obs_dgh = col(r, "ListadoConceptos.Observaciones")
        if norm_texto(col(r, "EstadoActual")).upper().startswith("ANULAD"):
            fuera.append(renglon_rev + ["Objeción anulada en DGH", "", obs_dgh])
            continue
        if fkey in omitir:
            # Respuesta de trámite que YA se subió a DGH: repetirla marcaría error.
            fuera.append(renglon_rev + ["Ya subida a DGH (--omitir-facturas)", "", obs_dgh])
            continue
        gl = glosas.get(fkey)
        if not gl:
            fuera.append(renglon_rev + ["No es del paquete: sin glosas del portal", "", obs_dgh])
            continue
        if radicacion.get(fkey) is None or any(g["rad"] is None for g in gl):
            fuera.append(renglon_rev + ["Sin fecha de radicación de la factura", "", obs_dgh])
            continue
        cod, obs, motivo = respuesta_concepto(gl, obs_dgh, concepto, texto_calidad)
        if motivo == SIN_AMARRE:
            fuera.append(renglon_rev + [motivo, "", obs_dgh])
            continue
        if motivo:
            revisar.append(renglon_rev + [motivo, cod, obs_dgh])
        if fkey not in filas_por_factura:
            orden_facturas.append(fkey)
            filas_por_factura[fkey] = []
        filas_por_factura[fkey].append(base + [fecha_cargue, cod, 0, obs])

    # Lotes de máximo `max_facturas` facturas; una factura NUNCA se parte.
    lotes_facturas = [
        orden_facturas[i : i + max_facturas] for i in range(0, len(orden_facturas), max_facturas)
    ]
    base_nombre = salida or plantilla.with_name(
        f"MASIVO COOSALUD {fecha_cargue.strftime('%d%m%Y')}.xlsx"
    )
    # Con --salida en una carpeta que aún no existe se caía al final, sin guardar nada.
    base_nombre.parent.mkdir(parents=True, exist_ok=True)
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

    todas = [f for fk in orden_facturas for f in filas_por_factura[fk]]
    # Excel no guarda más de 32.767 caracteres por celda, y DGH exporta
    # Observaciones más largas cuando junta muchos renglones del mismo servicio
    # (09-10-2026: 1.387 conceptos). Quedan cortadas: la columna es informativa,
    # DGH pega cada respuesta por ListadoConceptos.Oid.
    i_obs = opc.get("ListadoConceptos.Observaciones")
    n_largas = sum(
        1 for f in todas if i_obs is not None and len(str(f[i_obs] or "")) > LIMITE_CELDA_EXCEL
    )
    n_ext = sum(1 for f in todas if f[n_base + 1] == COD_RTA_EXTEMPORANEA)
    n_ok = sum(1 for f in todas if f[n_base + 1] == COD_RTA_NORMAL)
    n_blanco = sum(1 for f in todas if not f[n_base + 1])

    rev = None
    if fuera or revisar:
        rev = base_nombre.with_name(base_nombre.stem + " - REVISAR (no se sube).xlsx")
        wb3 = openpyxl.Workbook()
        wb3.remove(wb3.active)
        for nombre, datos in (("REVISAR", revisar), ("NO_VAN_EN_EL_MASIVO", fuera)):
            if not datos:
                continue
            ws3 = wb3.create_sheet(nombre)
            ws3.append(COLS_REVISAR)
            for d in datos:
                ws3.append(d)
        wb3.save(rev)
    return {
        "nombre_hoja": nombre_hoja,
        "encabezado": hdr_base + COLS_NUEVAS,
        "n_base": n_base,
        "archivos": archivos_salida,
        "lotes_facturas": lotes_facturas,
        "filas_por_factura": filas_por_factura,
        "todas": todas,
        "n_largas": n_largas,
        "n_ext": n_ext,
        "n_ok": n_ok,
        "n_blanco": n_blanco,
        "revisar": revisar,
        "fuera": fuera,
        "rev": rev,
    }


def procesar(
    plantilla: Path,
    radicacion: dict[str, object],
    fecha_cargue,
    salida: Path | None,
    max_facturas: int = MAX_FACTURAS_LOTE,
    omitir: set[str] | None = None,
    glosas: dict[str, list[dict]] | None = None,
    texto_calidad: str | None = None,
) -> int:
    """La consola: arma el MASIVO con `armar_masivo` y dice cómo quedó."""
    print(f"Leyendo el export de trámites: {plantilla.name} ...")
    r = armar_masivo(
        plantilla,
        radicacion,
        fecha_cargue,
        salida,
        max_facturas=max_facturas,
        omitir=omitir,
        glosas=glosas,
        texto_calidad=texto_calidad,
    )
    n_largas, n_blanco = r["n_largas"], r["n_blanco"]
    revisar, fuera = r["revisar"], r["fuera"]
    print("\n===== LISTO =====")
    for ruta, n_fact, n_filas in r["archivos"]:
        print(f"  {ruta.name:46} {n_fact:>4} facturas · {n_filas:>6} conceptos")
    print(
        f"  TOTAL: {len(r['archivos'])} archivo(s) · {len(r['todas'])} conceptos · "
        f"{sum(len(x) for x in r['lotes_facturas'])} facturas · máx {max_facturas} facturas por archivo"
    )
    print(f"  Extemporáneas ({COD_RTA_EXTEMPORANEA}): {r['n_ext']}")
    print(f"  A tiempo ({COD_RTA_NORMAL}): {r['n_ok']}")
    if n_largas:
        print(
            f"  Aviso: {n_largas} conceptos traen Observaciones de más de "
            f"{LIMITE_CELDA_EXCEL:,} caracteres (el tope de una celda de Excel); quedan "
            "cortadas ahí. Es informativa: DGH pega la respuesta por ListadoConceptos.Oid."
        )
    if n_blanco:
        print(
            f"  OJO: {n_blanco} conceptos quedaron SIN RESPUESTA. No se sube así: ver el REVISAR."
        )
    if r["rev"] is not None:
        print(f"  REVISAR: {r['rev'].name}")
        if revisar:
            print(
                f"    {len(revisar)} conceptos para mirar (calidad, o glosas que no se pudieron amarrar)."
            )
    if fuera:
        por_fecha: dict[str, set] = {}
        for d in fuera:
            fec = a_fecha(d[1])
            clave = fec.strftime("%d/%m/%Y") if fec else "sin fecha"
            por_fecha.setdefault(f"{clave} · {d[6]}", set()).add(d[0])
        print(f"  NO VAN en el MASIVO: {len(fuera)} conceptos de otras recepciones o ya resueltos:")
        for k in sorted(por_fecha):
            print(f"    recepción {k}: {len(por_fecha[k])} facturas")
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
        "--recepcion-paquete",
        default=None,
        metavar="DD/MM/AAAA",
        help="Fecha en que se recibió el paquete de glosas: las facturas sin la cuenta de la "
        "hoja de Cartera se cuentan hasta ella, como en la planilla de VCO (P-172). Sin esta "
        "opción, la FECHA RECEPCION que más se repite en la hoja para las del paquete.",
    )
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
        default=MAX_FACTURAS_LOTE,
        help=f"Máximo de facturas por archivo (CO-27). Def: {MAX_FACTURAS_LOTE}. "
        "Si hay más, salen LOTE 01, LOTE 02, ...",
    )
    p.add_argument(
        "--glosas-y-devoluciones",
        default=None,
        metavar="XLSX",
        help="La hoja de control de Cartera (GLOSAS_Y_DEVOLUCIONES_<fecha>.xlsx): su FECHA "
        "RADICACION y sus DIAS RADICACION VS RECEPCION MANDAN para la extemporaneidad "
        "(Yesid, 13-10-2026). Sin ella se cuenta con la radicación del portal VCO.",
    )
    p.add_argument(
        "--texto-calidad",
        default=None,
        metavar="TXT",
        help="TXT con la respuesta para los conceptos de CALIDAD (CL) a tiempo. Sin él "
        "quedan en blanco y en el REVISAR (P-10: la decide el auditor).",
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
        texto_calidad = None
        if args.texto_calidad:
            p_txt = Path(args.texto_calidad)
            if not p_txt.is_file():
                print(f"  ERROR: no existe el archivo de --texto-calidad: {p_txt}")
                return 1
            texto_calidad = leer_texto_auditor(p_txt)
            if not texto_calidad:
                print(f"  ERROR: el archivo de --texto-calidad está vacío: {p_txt}")
                return 1
        print("\nLeyendo fechas de radicación:")
        radicacion = cargar_radicaciones_fuentes(carpetas, extras)
        control: dict[str, tuple[object, int | None]] = {}
        recepciones: dict[str, object] = {}
        recepcion_paquete = None
        if args.recepcion_paquete:
            try:
                recepcion_paquete = datetime.strptime(args.recepcion_paquete, "%d/%m/%Y").date()
            except ValueError:
                print(
                    "  ERROR: --recepcion-paquete debe ser DD/MM/AAAA (ej: 09/11/2026). "
                    f"Recibido: {args.recepcion_paquete}"
                )
                return 1
        if args.glosas_y_devoluciones:
            p_ctl = Path(args.glosas_y_devoluciones)
            if not p_ctl.is_file():
                print(f"  ERROR: no existe el archivo de --glosas-y-devoluciones: {p_ctl}")
                return 1
            control = leer_hoja_control(p_ctl)
            if not control:
                print(f"  ERROR: {p_ctl.name} no trae FACTURA y FECHA RADICACION.")
                return 1
            recepciones = recepciones_de_la_hoja(p_ctl)
            distintas = sorted(
                f for f, (v, _) in control.items() if f in radicacion and radicacion[f] != v
            )
            radicacion.update({f: v for f, (v, _) in control.items()})
            for linea in resumen_hoja_control(p_ctl.name, control):
                print(f"  {linea}")
            if distintas:
                print(
                    f"  OJO: {len(distintas)} facturas tienen en esa hoja otra radicación que "
                    f"en el portal VCO (p. ej. {distintas[0]})."
                )
        else:
            print(
                "  OJO: sin --glosas-y-devoluciones la extemporaneidad se cuenta con la "
                "radicación del portal VCO, que en las facturas viejas o devueltas es la del "
                "cargue en VCO."
            )
        print(f"  TOTAL: {len(radicacion)} facturas con fecha de radicación.")
        if not radicacion:
            print("  Sin radicaciones no se puede calcular la extemporaneidad.")
            return 1
        print("\nLeyendo las glosas del portal (la fecha de cada una):")
        cuenta: dict = {}
        glosas = respuestas_por_factura(
            cargar_glosas_fuentes(carpetas, extras),
            radicacion,
            control,
            recepciones=recepciones,
            recepcion_paquete=recepcion_paquete,
            resumen=cuenta,
        )
        for linea in lineas_de_la_recepcion_del_paquete(cuenta):
            print(f"  {linea}")
        print(f"  TOTAL: {len(glosas)} facturas con sus glosas.")
        if not glosas:
            print(
                "  Sin las glosas del portal no se puede saber si alguna es extemporánea: "
                "la fecha de DGH (FechaObjecion) es la del cargue, no la de la glosa."
            )
            return 1
        return procesar(
            plantilla,
            radicacion,
            fecha_cargue,
            Path(args.salida) if args.salida else None,
            max_facturas=max(1, args.max_facturas_lote),
            omitir=omitir,
            glosas=glosas,
            texto_calidad=texto_calidad,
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
