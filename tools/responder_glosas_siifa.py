#!/usr/bin/env python3
"""responder_glosas_siifa.py — Bot (sin navegador) para cargar en SIIFA las
respuestas de glosas del HUS, leyendo un Excel tipificado igual que el bot de
COOSALUD (tools/responder_glosas_coosalud.py).

SIIFA sí tiene API oficial (a diferencia de COOSALUD/SIMED), así que este
script no abre Playwright: llama directo a
PUT /api/SeguimientoFacturaGlosa/Respuesta (o .../ReiteracionRespuesta para
la subsanación) por cada glosa del Excel. Ver docs/CONTEXTO_SIIFA.md.

EXCEL DE ENTRADA — columnas (acepta con o sin guion bajo, mayus/minus):
    ID_SEGUIMIENTO_FACTURA_GLOSA  → el id que trae tools/siifa_reporte_seguimientos.py
    NUMERO_FACTURA                → solo informativo, para el reporte (opcional)
    CODIGO_RESPUESTA              → código de la Tabla 1.4 Res. 2284/2023 (ej. RESP01)
    OBSERVACION_RESPUESTA         → texto de sustento (opcional pero recomendado)
    FECHA_RESPUESTA                → AAAA-MM-DD (opcional, default: hoy)

PASO A PASO RECOMENDADO:
    1. Correr tools/siifa_reporte_seguimientos.py --sin-respuesta para saber
       qué glosas faltan por responder y conseguir el id_seguimiento_factura_glosa
       de cada una.
    2. Tipificar en ese mismo Excel (o en uno aparte) las columnas
       CODIGO_RESPUESTA y OBSERVACION_RESPUESTA.
    3. Revisar los códigos válidos: --listar-catalogo (no necesita Excel).
    4. PILOTO de 1 sola glosa antes del cargue masivo (regla del repo):
           --solo-id <id>
    5. Cargue completo, con reporte para poder reintentar solo lo que falle:
           --reporte "D:\\...\\reporte_siifa.csv"
    6. Si el cargue se corta, se lanza otra vez EL MISMO comando: el bot guarda
       aparte el reporte que ya había (nunca lo pisa) y sigue donde quedó, sin
       mandar otra vez lo que ya subió. Con otro nombre de reporte, o en una
       subsanación, se le dice qué saltar con --saltar-csv <reporte anterior>.
    7. Si SIIFA rechaza una respuesta porque ese seguimiento ya tiene una, no es
       un error: queda como YA_TENIA_RESPUESTA y no se reintenta. Falta
       comprobar que la que quedó sea la de este archivo, con
       tools/siifa_verificar_cargue.py --solo-ya-tenian (el bot deja escrito el
       comando completo).

CREDENCIALES (variables de entorno, NUNCA en el código):
    setx SIIFA_USER <usuario_sispro>
    setx SIIFA_PASSWORD <password>
    setx SIIFA_AUTH_URL <url del servicio de Auth>   (ver docs/CONTEXTO_SIIFA.md — no confirmada)

USO:
    REM Ver los códigos de respuesta válidos
    py responder_glosas_siifa.py --listar-catalogo

    REM Piloto: 1 sola glosa
    py responder_glosas_siifa.py --excel "D:\\...\\respuestas_siifa.xlsx" ^
        --solo-id 123456 --reporte "D:\\...\\piloto_siifa.csv"

    REM Cargue completo
    py responder_glosas_siifa.py --excel "D:\\...\\respuestas_siifa.xlsx" ^
        --reporte "D:\\...\\reporte_siifa.csv"

    REM Reintento de lo que quedó pendiente
    py responder_glosas_siifa.py --excel "D:\\...\\respuestas_siifa.xlsx" ^
        --saltar-csv "D:\\...\\reporte_siifa.csv" ^
        --reporte "D:\\...\\reporte_siifa_pass2.csv"

    REM Paso de subsanación (glosa reiterada por la EPS, no levantada)
    py responder_glosas_siifa.py --excel "D:\\...\\subsanaciones.xlsx" ^
        --accion reiteracion-respuesta --reporte "D:\\...\\reporte_subsanacion.csv"

INSTALACIÓN (una vez):
    py -m pip install httpx openpyxl
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from siifa_client import (  # noqa: E402
    SiifaApiError,
    SiifaClient,
    buscar_clave,
    fecha_respuesta_iso,
)
import siifa_perfiles as perfiles  # noqa: E402
from siifa_estados import (  # noqa: E402
    YA_TENIA_RESPUESTA,
    cargada,
    dice_que_ya_tenia_respuesta,
    ya_tenia_respuesta,
)

logger = logging.getLogger("responder_glosas_siifa")

# Lo que queda escrito cuando SIIFA rechaza la respuesta porque el seguimiento ya
# tiene una. No es un error por reintentar, y tampoco se sabe si la que quedó es
# la de este archivo: ver siifa_estados.py.
DETALLE_YA_TENIA = (
    "SIIFA rechazó este envío porque el seguimiento ya tiene una respuesta, y no deja "
    "cambiarla. No es un error y no se reintenta. Falta comprobar que la que quedó sea la "
    "de este archivo (siifa_verificar_cargue.py --solo-ya-tenian). Lo que dijo SIIFA: "
)
DETALLE_YA_TENIA_ANTES = (
    "SIIFA ya tenía una respuesta para este seguimiento (se vio en una corrida anterior): "
    "no se manda otra vez. Falta comprobar que sea la de este archivo "
    "(siifa_verificar_cargue.py --solo-ya-tenian)."
)

COLUMNAS_REPORTE = [
    "id_seguimiento_factura_glosa",
    "numero_factura",
    "estado",
    "detalle",
    "fecha_hora",
]
# Sin estas dos no se sabe qué quedó cargado: el archivo no es un reporte del bot.
COLUMNAS_DE_UN_REPORTE = {"id_seguimiento_factura_glosa", "estado"}

COLUMNAS = {
    "id": {"ID_SEGUIMIENTO_FACTURA_GLOSA", "ID SEGUIMIENTO FACTURA GLOSA", "ID_GLOSA", "ID GLOSA"},
    "factura": {"NUMERO_FACTURA", "NUMERO FACTURA"},
    "codigo": {"CODIGO_RESPUESTA", "CODIGO RESPUESTA", "COD_RESPUESTA", "COD RESPUESTA GLOSA"},
    "observacion": {"OBSERVACION_RESPUESTA", "OBSERVACION RESPUESTA", "OBSERVACION RTA GLOSA"},
    "fecha": {"FECHA_RESPUESTA", "FECHA RESPUESTA"},
    "tipo": {"TIPO", "TIPO_SEGUIMIENTO", "TIPO SEGUIMIENTO"},
    "id_devolucion": {
        "ID_SEGUIMIENTO_FACTURA_DEVOLUCION",
        "ID SEGUIMIENTO FACTURA DEVOLUCION",
    },
}


def _norm_header(h: str) -> str:
    s = unicodedata.normalize("NFKD", (h or "").strip().upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def limpiar_observacion(texto) -> str:
    """El texto tal como debe llegar a SIIFA, sin la basura del Excel.

    Excel guarda el salto de línea de Windows como «_x000D_», y openpyxl lo
    entrega así, escrito. En pantalla no se ve, porque Excel lo muestra como
    un salto de línea, pero el bot lo mandaba tal cual: 89 de las 150
    respuestas del HUS sacadas de Dinámica el 28-10 lo traían, y SIIFA no
    deja corregir una respuesta enviada. Es la misma limpieza de
    siifa_redactar_respuestas._limpiar.
    """
    s = re.sub(r"_x000[dD]_", " ", str(texto or "")).replace("\r", " ").replace("\n", " ")
    return " ".join(s.split())


def leer_excel(ruta: Path, hoja: str | None) -> list[dict]:
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise SystemExit("ERROR: falta openpyxl. py -m pip install openpyxl")

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    nombre_hoja = hoja or wb.sheetnames[0]
    if nombre_hoja not in wb.sheetnames:
        objetivo = nombre_hoja.strip().casefold()
        real = next((s for s in wb.sheetnames if s.strip().casefold() == objetivo), None)
        if real is None:
            raise ValueError(f"El Excel no tiene la hoja '{nombre_hoja}'. Hojas: {wb.sheetnames}")
        nombre_hoja = real
    ws = wb[nombre_hoja]
    rows = ws.iter_rows(values_only=True)
    headers = [_norm_header(str(h or "")) for h in next(rows)]

    idx: dict[str, int] = {}
    for clave, opciones in COLUMNAS.items():
        for i, h in enumerate(headers):
            if h in opciones:
                idx[clave] = i
                break
        if clave not in idx and clave in ("id", "codigo"):
            raise ValueError(
                f"Falta la columna '{clave}' (acepto {sorted(opciones)}). Headers: {headers}"
            )

    filas = []
    for r in rows:
        if r is None:
            continue
        id_raw = r[idx["id"]] if idx.get("id") is not None else None
        if id_raw in (None, ""):
            continue
        try:
            id_seguimiento = int(id_raw)
        except (TypeError, ValueError):
            logger.warning(
                "Fila con id_seguimiento_factura_glosa no numérico, se omite: %r", id_raw
            )
            continue
        codigo = str(r[idx["codigo"]] or "").strip() if idx.get("codigo") is not None else ""
        if not codigo:
            logger.warning("Glosa %s sin CODIGO_RESPUESTA, se omite.", id_seguimiento)
            continue
        filas.append(
            {
                "id": id_seguimiento,
                "factura": str(r[idx["factura"]] or "").strip()
                if idx.get("factura") is not None
                else "",
                "codigo": codigo,
                "observacion": limpiar_observacion(r[idx["observacion"]])
                if idx.get("observacion") is not None
                else "",
                "fecha": _fecha_iso(r[idx["fecha"]]) if idx.get("fecha") is not None else None,
                "tipo": str(r[idx["tipo"]] or "").strip().upper()
                if idx.get("tipo") is not None
                else "",
                "id_devolucion": _entero_o_none(r[idx["id_devolucion"]])
                if idx.get("id_devolucion") is not None
                else None,
            }
        )
    return filas


def _entero_o_none(valor) -> int | None:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def _fecha_iso(valor) -> str | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return fecha_respuesta_iso(valor.date())
    texto = str(valor).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return fecha_respuesta_iso(datetime.strptime(texto, fmt).date())
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, abajo se avisa y se usa la fecha de hoy
    logger.warning("Fecha de respuesta '%s' no reconocida, se usa la fecha de hoy.", texto)
    return None


class NoEsReporte(ValueError):
    """El archivo no es un reporte de este bot, o no se deja leer como tal."""


def renglones_del_reporte(ruta: str | Path):
    """Los renglones de un reporte de cargue, uno por uno.

    Si el archivo no es un reporte, lo dice (NoEsReporte) en vez de devolver
    nada. Un reporte abierto y guardado en Excel puede quedar separado por punto
    y coma y en otra codificación: el bot no encontraba la columna «estado», no
    saltaba ninguna respuesta y las mandaba todas otra vez, sin avisar.

    Un archivo de cero bytes tampoco es un reporte: quien llama lo mira antes.
    """
    try:
        with open(ruta, newline="", encoding="utf-8-sig") as f:
            lector = csv.DictReader(f)
            if not COLUMNAS_DE_UN_REPORTE <= set(lector.fieldnames or []):
                raise NoEsReporte(
                    f"{Path(ruta).name} no trae las columnas «estado» e "
                    "«id_seguimiento_factura_glosa», que son las que dicen qué quedó cargado"
                )
            yield from lector
    except (UnicodeDecodeError, csv.Error) as exc:
        raise NoEsReporte(f"{Path(ruta).name} no se deja leer como un reporte ({exc})") from exc


def ids_que_no_se_mandan(renglones, nombre: str) -> tuple[set[int], set[int]]:
    """De un reporte: lo que el bot cargó, y lo que SIIFA ya tenía respondido.

    Ninguna de las dos se manda otra vez. Van aparte porque no son lo mismo: de
    la primera se sabe que la respuesta que está en SIIFA es la de este archivo.
    """
    cargadas: set[int] = set()
    ya_tenian: set[int] = set()
    for fila in renglones:
        if cargada(fila.get("estado")):
            destino = cargadas
        elif ya_tenia_respuesta(fila.get("estado"), fila.get("detalle")):
            destino = ya_tenian
        else:
            continue
        try:
            destino.add(int(fila["id_seguimiento_factura_glosa"]))
        except (KeyError, TypeError, ValueError):
            # Sin el id no se sabe cuál glosa fue: no se puede saltar, y
            # podría mandarse otra vez. Antes no se decía (28-11-2026).
            logger.warning(
                "Un renglón %s de %s no trae un id_seguimiento_factura_glosa"
                " legible (%r): no se sabe cuál glosa es. Revise que no se"
                " responda dos veces.",
                fila.get("estado"),
                nombre,
                fila.get("id_seguimiento_factura_glosa"),
            )
    return cargadas, ya_tenian - cargadas


def leer_previos(rutas_csv: list[str]) -> tuple[set[int], set[int]]:
    """Lo que dicen los reportes de corridas anteriores: lo que el bot cargó, y
    lo que SIIFA ya tenía respondido.

    Si un reporte trae un seguimiento como cargado por el bot y otro como «ya
    tenía respuesta», vale lo primero: se mandó otra vez por error y SIIFA la
    rechazó, pero la respuesta que quedó es la del bot.
    """
    cargadas: set[int] = set()
    ya_tenian: set[int] = set()
    for ruta in rutas_csv:
        if Path(ruta).stat().st_size == 0:
            # El reporte de una corrida que murió antes de anotar nada.
            logger.warning(
                "El reporte %s está vacío: de ahí no hay nada que saltar.", Path(ruta).name
            )
            continue
        suyas, de_siifa = ids_que_no_se_mandan(renglones_del_reporte(ruta), Path(ruta).name)
        cargadas |= suyas
        ya_tenian |= de_siifa
    return cargadas, ya_tenian - cargadas


def ids_ya_procesados(rutas_csv: list[str]) -> set[int]:
    """Lo que los reportes de corridas anteriores dan por cargado por el bot."""
    return leer_previos(rutas_csv)[0]


def _nombre_para_guardar(ruta: Path) -> Path:
    """Dónde guardar el reporte que ya había: su nombre, con «_anterior_» y la
    fecha y la hora en que se escribió por última vez."""
    cuando = datetime.fromtimestamp(ruta.stat().st_mtime).strftime("%Y%m%d_%H%M%S")
    destino = ruta.with_name(f"{ruta.stem}_anterior_{cuando}{ruta.suffix}")
    n = 1
    while destino.exists():  # dos corridas en el mismo segundo
        n += 1
        destino = ruta.with_name(f"{ruta.stem}_anterior_{cuando}_{n}{ruta.suffix}")
    return destino


def _mismo_archivo(una: str | Path, otra: Path) -> bool:
    try:
        return os.path.samefile(una, otra)
    except OSError:
        return False  # una de las dos no existe: no son el mismo archivo


def _es_este_mismo_cargue(renglones: list[dict], ids_de_hoy: list[int]) -> bool:
    """Si el reporte que había es de este mismo cargue, que se cortó.

    El bot anota una fila por cada una del Excel, en su orden. El reporte de una
    corrida cortada trae entonces las primeras filas de este mismo archivo, tal
    cual. Un reporte de otro lote, de otra hoja o de un archivo que se reordenó
    no calza, y con ese no se adivina.

    El último renglón puede venir cortado a media línea: así quedaba el reporte
    cuando la ventana se cerraba y el bot todavía escribía por bloques. Ese
    renglón no se compara, porque su número puede estar incompleto.
    """
    if renglones and any(v is None for v in renglones[-1].values()):
        renglones = renglones[:-1]
    try:
        del_reporte = [int(r["id_seguimiento_factura_glosa"]) for r in renglones]
    except (KeyError, TypeError, ValueError):
        return False  # un renglón sin id legible: no se puede comparar
    n = min(len(del_reporte), len(ids_de_hoy))
    return del_reporte[:n] == ids_de_hoy[:n]


def retomar_reporte(
    ruta: Path, accion: str, ya_pedidos: list[str], ids_de_hoy: list[int]
) -> tuple[set[int], set[int]]:
    """Qué se hace cuando ya hay un archivo con el nombre del reporte.

    NUNCA SE PISA. El bot abría el reporte borrando lo que hubiera. En el
    cargue de 48.766 respuestas de Socorro (18 y 19-08-2026), «una corrida
    interrumpida pisó el reporte del cargue grande y el informe solo veía 1.271
    filas». Ahora el reporte que había se guarda con otro nombre.

    SIGUE DONDE QUEDÓ, pero solo si es seguro. Lo que ese reporte traía cargado
    no se manda otra vez cuando se cumplen las dos cosas:

    - es un cargue de respuestas. Una subsanación responde las mismas glosas
      que ya tienen respuesta: si el reporte de las respuestas se llamaba igual,
      saltarlas dejaría la subsanación sin mandar y anotada como cargada, con
      el plazo de 7 días hábiles corriendo;
    - el reporte es de este mismo cargue: trae las filas de este archivo, en su
      orden.

    Si no, no se adivina: se guarda, se avisa y se dice cómo saltarlas.

    Devuelve lo que esta corrida ya no tiene que mandar: lo que el bot había
    cargado, y lo que SIIFA ya tenía respondido. Si el archivo que hay no es un
    reporte del bot, o no se deja mover, se detiene antes de mandar nada.
    """
    nada: tuple[set[int], set[int]] = (set(), set())
    if not ruta.exists() or ruta.stat().st_size == 0:
        return nada
    try:
        renglones = list(renglones_del_reporte(ruta))
    except NoEsReporte as exc:
        raise SystemExit(
            f"\nYa existe un archivo con el nombre del reporte, y no es un reporte de este bot:\n"
            f"  {ruta}\n  ({exc})\n\n"
            "No se toca ese archivo y no se mandó nada.\n"
            "Escriba en --reporte otro nombre, uno que no exista.\n"
        )
    if not renglones:
        return nada  # solo el encabezado: no hay nada que guardar

    cargadas, ya_tenian = ids_que_no_se_mandan(renglones, ruta.name)
    en_siifa = cargadas | ya_tenian
    de_este_cargue = _es_este_mismo_cargue(renglones, ids_de_hoy)
    ya_venia = any(_mismo_archivo(p, ruta) for p in ya_pedidos)
    guardado = _nombre_para_guardar(ruta)
    try:
        ruta.rename(guardado)
    except OSError as exc:
        raise SystemExit(
            f"\nYa hay un reporte con ese nombre y no se deja guardar aparte:\n"
            f"  {ruta}\n  ({exc})\n\n"
            "Si está abierto en Excel, o lo está escribiendo otra ventana del bot, "
            "ciérrelo y lance otra vez el mismo comando.\nNo se mandó nada.\n"
        )
    aviso = (
        f"Ya había un reporte con ese nombre. No se borra: quedó guardado como «{guardado.name}»."
    )

    if accion == "respuesta" and de_este_cargue:
        if en_siifa:
            logger.warning(
                "%s Es de este mismo cargue: trae %d respuesta(s) que ya están en SIIFA y "
                "no se mandan otra vez. Sigue donde quedó.",
                aviso,
                len(en_siifa),
            )
        else:
            logger.warning("%s No traía ninguna respuesta cargada.", aviso)
        return cargadas, ya_tenian

    # No se salta solo. Solo importa si ese reporte trae cargadas glosas de las
    # que se van a mandar ahora, y si el auditor no lo pidió ya con --saltar-csv.
    repetidas = en_siifa & set(ids_de_hoy)
    if ya_venia or not repetidas:
        logger.warning("%s", aviso)
    elif accion != "respuesta":
        logger.warning(
            "%s OJO: trae %d de las glosas de este archivo, y en la subsanación no se "
            "saltan solas, porque ese reporte puede ser el de las RESPUESTAS de esas "
            "mismas glosas. Si era esta misma subsanación, que se cortó, pare con Ctrl+C "
            'y relance con --saltar-csv "%s".',
            aviso,
            len(repetidas),
            guardado,
        )
    else:
        logger.warning(
            "%s OJO: trae cargadas %d de las respuestas de este archivo, pero no es de "
            "este mismo cargue (no trae las mismas filas en el mismo orden), así que no "
            "se saltan solas. Las que ya estén en SIIFA van a salir con el error «ya "
            "tiene un registro previo», sin daño. Para no mandarlas, pare con Ctrl+C y "
            'relance con --saltar-csv "%s".',
            aviso,
            len(repetidas),
            guardado,
        )
    return nada


# Nombres de grupo que puede estar usando SIIFA. Con «RESPUESTA» a secas el
# catálogo vino vacío el 05-08-2026, y sin la lista de códigos toca adivinar
# cuál corresponde a cada frase del desplegable del portal —que muestra el
# texto pero no el código—. Se prueban todos y se muestra lo que responda.
GRUPOS_CANDIDATOS = [
    # Los nombres los dijo la propia API en sus mensajes de validación:
    # «no pertenece al grupo RESPUESTA» (glosas) y «no pertenece al grupo
    # RESPUESTA_DEV_PTS_PSS» (devoluciones, 05-08-2026).
    "RESPUESTA_DEV_PTS_PSS",
    "RESPUESTA_GLOSA_PTS_PSS",
    "RESPUESTA",
    "RESPUESTA_GLOSA",
    "RESPUESTAGLOSA",
    "RESPUESTA_DEVOLUCION",
    "RESPUESTADEVOLUCION",
    "RESPUESTA_REITERACION",
    "GLOSA",
    "DEVOLUCION",
    "REITERACION",
]


def _codigo_y_descripcion(fila: dict) -> tuple[str, str]:
    """La API no siempre nombra igual las columnas del catálogo."""
    codigo = buscar_clave(
        fila, "idSeguimientoTipoCodigo", "codigo", "id", "IdSeguimientoTipoCodigo", default="?"
    )
    desc = buscar_clave(fila, "descripcion", "Descripcion", "nombre", "detalle", default="")
    return str(codigo), str(desc)


def listar_catalogo(cliente: SiifaClient, grupo: str, guardar: str | None = None) -> None:
    """Muestra los códigos que acepta SIIFA, con su significado.

    Si el grupo que se pide viene vacío, se prueban los demás nombres
    conocidos: lo que importa es salir con la tabla de códigos, porque el
    portal muestra la frase («la devolución ha sido aceptada al 100%») pero
    no el código que hay que mandarle a la API.
    """
    grupos = [grupo] + [g for g in GRUPOS_CANDIDATOS if g != grupo]
    lineas: list[str] = []
    encontrados = 0
    for g in grupos:
        try:
            codigos = cliente.catalogo_tipo_codigo(g)
        except SiifaApiError as exc:
            lineas.append(f"\nGrupo {g}: no responde ({exc})")
            continue
        if not codigos:
            lineas.append(f"\nGrupo {g}: vacío")
            continue
        encontrados += len(codigos)
        lineas.append(f"\nGrupo {g} ({len(codigos)} códigos):")
        for c in codigos:
            cod, desc = _codigo_y_descripcion(c)
            lineas.append(f"  {cod:<12} {desc}")
        if g == grupo:
            break  # el que se pidió sirvió: no hace falta probar los demás

    texto = "\nCatálogo de códigos de SIIFA" + "\n".join(lineas) + "\n"
    print(texto)
    if not encontrados:
        print(
            "SIIFA no devolvió ningún código en ninguno de los grupos conocidos.\n"
            "Para saber qué código corresponde a cada frase del desplegable:\n"
            "  1. responder UNA glosa (o devolución) a mano en el portal,\n"
            "  2. abrir los tres puntos → Ver Histórico,\n"
            "  3. ahí aparece el código que quedó registrado.\n"
        )
    if guardar:
        ruta = Path(guardar)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
        print(f"Guardado en: {ruta}\n")


def procesar(
    cliente: SiifaClient,
    filas: list[dict],
    accion: str,
    ya_ok: set[int],
    reporte_writer,
    ya_tenian: frozenset[int] | set[int] = frozenset(),
) -> tuple[int, int, int]:
    """Manda las respuestas una por una y anota cada resultado en el reporte.

    `ya_ok` es lo que el bot cargó en corridas anteriores, y `ya_tenian`, lo que
    SIIFA ya tenía respondido: ninguna de las dos se manda. Devuelve cuántas
    entraron, cuántas dieron error y cuántas rechazó SIIFA en esta corrida por
    tener ya una respuesta.
    """
    ok = 0
    err = 0
    ya = 0
    for fila in filas:
        id_seg = fila["id"]
        if id_seg in ya_ok:
            reporte_writer.writerow(
                {
                    "id_seguimiento_factura_glosa": id_seg,
                    "numero_factura": fila["factura"],
                    "estado": "YA_OK_PREVIO",
                    "detalle": "ya estaba cargada en una corrida anterior",
                    "fecha_hora": datetime.now().isoformat(timespec="seconds"),
                }
            )
            continue
        if id_seg in ya_tenian:
            reporte_writer.writerow(
                {
                    "id_seguimiento_factura_glosa": id_seg,
                    "numero_factura": fila["factura"],
                    "estado": YA_TENIA_RESPUESTA,
                    "detalle": DETALLE_YA_TENIA_ANTES,
                    "fecha_hora": datetime.now().isoformat(timespec="seconds"),
                }
            )
            continue
        es_devolucion = fila.get("tipo") == "DEVOLUCION"
        # El id de una devolución es EL MISMO id de seguimiento. Se confirmó
        # con el volcado crudo de la API (05-08-2026, factura HUS494196): un
        # seguimiento de tipo DEVOLUCION trae idSeguimientoFactura y nada más
        # —no existe un idSeguimientoFacturaDevolucion aparte—. Lo que cambia
        # entre glosa y devolución no es el id: es la puerta por la que se
        # manda y la lista de códigos contra la que se valida.
        id_a_mandar = fila.get("id_devolucion") or id_seg if es_devolucion else id_seg

        # La subsanación (reiteración) sólo existe hoy para GLOSAS. Una
        # devolución que entre por ahí se iría por la puerta de las glosas y
        # quedaría escrita sobre otro registro de la plataforma —y peor: el
        # reporte diría OK, así que --saltar-csv y la verificación la darían
        # por buena—. Antes que eso, no se manda.
        if es_devolucion and accion != "respuesta":
            reporte_writer.writerow(
                {
                    "id_seguimiento_factura_glosa": id_seg,
                    "numero_factura": fila["factura"],
                    "estado": "ERROR",
                    "detalle": (
                        f"Es una DEVOLUCIÓN y la acción '{accion}' sólo existe para glosas: "
                        "no se manda para no escribir sobre otro registro."
                    ),
                    "fecha_hora": datetime.now().isoformat(timespec="seconds"),
                }
            )
            err += 1
            logger.error(
                "Devolución %s (factura %s): la acción '%s' es sólo de glosas, no se manda.",
                id_a_mandar,
                fila["factura"],
                accion,
            )
            continue

        try:
            if accion != "respuesta":
                cliente.responder_reiteracion_glosa(
                    id_seg, fila["codigo"], fila["observacion"], fila["fecha"]
                )
            elif es_devolucion:
                # Una devolución es otra entidad en SIIFA: otra puerta, otro id
                # y otra lista de códigos de respuesta.
                cliente.responder_devolucion(
                    id_a_mandar, fila["codigo"], fila["observacion"], fila["fecha"]
                )
            else:
                cliente.responder_glosa(id_seg, fila["codigo"], fila["observacion"], fila["fecha"])
            estado, detalle = "OK", ""
            ok += 1
            logger.info(
                "%s %s (factura %s): OK",
                "Devolución" if es_devolucion else "Glosa",
                id_a_mandar,
                fila["factura"],
            )
        except SiifaApiError as exc:
            if dice_que_ya_tenia_respuesta(exc):
                # SIIFA no deja cambiar una respuesta. Reintentar no sirve, así
                # que no es un error; y no es un OK, porque no se sabe si la que
                # quedó es la de este archivo (07-12-2026, ISABU: pasó 4 veces).
                estado, detalle = YA_TENIA_RESPUESTA, f"{DETALLE_YA_TENIA}{exc}"
                ya += 1
                logger.warning(
                    "%s %s (factura %s): SIIFA la rechazó porque YA TIENE RESPUESTA y no "
                    "deja cambiarla. No cuenta como error y no se reintenta.",
                    "Devolución" if es_devolucion else "Glosa",
                    id_a_mandar,
                    fila["factura"],
                )
            else:
                estado, detalle = "ERROR", str(exc)
                err += 1
                logger.error(
                    "%s %s (factura %s): ERROR — %s",
                    "Devolución" if es_devolucion else "Glosa",
                    id_a_mandar,
                    fila["factura"],
                    exc,
                )
        reporte_writer.writerow(
            {
                "id_seguimiento_factura_glosa": id_seg,
                "numero_factura": fila["factura"],
                "estado": estado,
                "detalle": detalle,
                "fecha_hora": datetime.now().isoformat(timespec="seconds"),
            }
        )
    return ok, err, ya


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--excel", help="Excel con las respuestas tipificadas.")
    ap.add_argument("--hoja", help="Nombre de la hoja (default: la primera).")
    ap.add_argument(
        "--accion",
        choices=["respuesta", "reiteracion-respuesta"],
        default="respuesta",
        help="'respuesta' = responder la glosa formulada (default). "
        "'reiteracion-respuesta' = subsanación de una glosa que la EPS reiteró.",
    )
    ap.add_argument(
        "--solo-id",
        type=int,
        help="Piloto: procesa solo esta glosa (id_seguimiento_factura_glosa).",
    )
    ap.add_argument(
        "--piloto", type=int, metavar="N", help="Procesa solo las primeras N filas del Excel."
    )
    ap.add_argument(
        "--reporte",
        help="CSV de salida con el resultado de cada fila. Si ya existe uno con ese "
        "nombre no se borra: se guarda aparte y el cargue sigue donde quedó.",
    )
    ap.add_argument(
        "--saltar-csv",
        action="append",
        default=[],
        help="Reporte de una corrida anterior: lo que ahí quedó cargado no se manda "
        "otra vez. Se puede repetir.",
    )
    ap.add_argument(
        "--listar-catalogo",
        metavar="GRUPO",
        nargs="?",
        const="RESPUESTA",
        help="Solo imprime el catálogo oficial de códigos (default: RESPUESTA) y termina. No necesita --excel.",
    )
    ap.add_argument(
        "--guardar-catalogo",
        help="Archivo de texto donde dejar el catálogo, para poder mandarlo.",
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

    ips = perfiles.buscar(args.ips)
    perfiles.anunciar(ips)
    usuario, password = perfiles.credenciales(ips)

    with SiifaClient() as cliente:
        try:
            cliente.login(usuario, password)
        except SiifaApiError as exc:
            raise SystemExit(f"ERROR de autenticación: {exc}")
        # Antes de escribir NADA: que el token sea de la IPS que se pidió.
        perfiles.verificar_identidad(ips, cliente.nit_entidad())

        if args.listar_catalogo is not None:
            listar_catalogo(cliente, args.listar_catalogo, args.guardar_catalogo)
            return

        if not args.excel:
            raise SystemExit(
                "ERROR: falta --excel (o usar --listar-catalogo para solo consultar códigos)."
            )
        if not args.reporte:
            raise SystemExit("ERROR: falta --reporte (ruta del CSV de salida).")

        filas = leer_excel(Path(args.excel), args.hoja)
        if args.solo_id:
            filas = [f for f in filas if f["id"] == args.solo_id]
        if args.piloto:
            filas = filas[: args.piloto]
        if not filas:
            logger.warning("No hay filas para procesar con esos filtros.")
            return

        try:
            ya_ok, ya_tenian = leer_previos(args.saltar_csv)
        except FileNotFoundError as exc:
            raise SystemExit(
                f"\nNo encuentro el reporte de --saltar-csv:\n  {exc.filename}\n\n"
                "Revise la ruta. No se mandó nada.\n"
            )
        except NoEsReporte as exc:
            raise SystemExit(
                f"\nNo entiendo uno de los reportes de --saltar-csv:\n  {exc}\n\n"
                "Si lo abrió y lo guardó en Excel, quedó en otro formato: use el archivo "
                "original.\nNo se mandó nada.\n"
            )
        ruta_reporte = Path(args.reporte)
        suyas, de_siifa = retomar_reporte(
            ruta_reporte, args.accion, args.saltar_csv, [f["id"] for f in filas]
        )
        ya_ok |= suyas
        # Si algún reporte la trae cargada por el bot, eso es lo que vale.
        ya_tenian = (ya_tenian | de_siifa) - ya_ok
        logger.info(
            "%d fila(s) a procesar (acción: %s, %d ya OK en corridas previas%s).",
            len(filas),
            args.accion,
            len(ya_ok),
            f" y {len(ya_tenian)} que SIIFA ya tenía respondidas" if ya_tenian else "",
        )

        ruta_reporte.parent.mkdir(parents=True, exist_ok=True)
        # buffering=1: cada renglón baja al archivo apenas se escribe. El reporte
        # le dice a la corrida siguiente qué ya está en SIIFA. Antes, los
        # renglones se quedaban en la memoria del programa hasta juntar varios
        # miles de letras: con cerrar la ventana, lo último que había subido no
        # quedaba escrito, y al relanzar se mandaba otra vez. (En un apagón
        # todavía pueden faltar los de los últimos segundos, que Windows no
        # alcanzó a pasar al disco. Esos se mandan otra vez y SIIFA los rechaza
        # con «ya tiene un registro previo», sin daño.)
        with open(ruta_reporte, "w", newline="", encoding="utf-8", buffering=1) as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNAS_REPORTE)
            writer.writeheader()
            ok, err, ya = procesar(cliente, filas, args.accion, ya_ok, writer, ya_tenian)

    logger.info(
        "Terminado: %d OK, %d con error%s. Reporte: %s",
        ok,
        err,
        f", {ya} que SIIFA ya tenía respondidas" if ya else "",
        ruta_reporte,
    )
    if err:
        logger.warning(
            "Hubo errores — revisar el CSV y reintentar con --saltar-csv %s", ruta_reporte
        )
    if ya:
        logger.warning(
            "%d ya tenía(n) respuesta en SIIFA, y SIIFA no deja cambiarla: con esas no hay "
            "nada que reintentar. Lo más común es que la respuesta sí haya entrado: SIIFA se "
            "demoró en confirmar, el bot la mandó de nuevo y ahí SIIFA contestó que ya la "
            "tenía. Para comprobar que la que quedó es la de este archivo (consulta solo las "
            "facturas de esas):\n"
            '    py tools\\siifa_verificar_cargue.py --ips %s --excel "%s"%s --reporte "%s" '
            '--solo-ya-tenian --salida "%s"',
            ya,
            ips.clave,
            args.excel,
            f' --hoja "{args.hoja}"' if args.hoja else "",
            ruta_reporte,
            ruta_reporte.with_name(f"ya_tenian_respuesta_{ruta_reporte.stem}.xlsx"),
        )


if __name__ == "__main__":
    main()
