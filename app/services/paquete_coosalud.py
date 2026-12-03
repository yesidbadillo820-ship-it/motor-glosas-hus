"""El paquete de COOSALUD, armado por el motor (CO-32, Parte 1, 03-12-2026).

Yesid, 03-12-2026: «quiero que todo eso que hacemos por fuera el motor lo haga
directamente», y al aprobar las seis partes: «que todo esto no sea aparte que se
integre bien con lo que ya tenemos hoy en el motor» (CO-32).

QUÉ HACE. Recibe el ZIP que se baja del portal VCO (con sus zips adentro) y hace lo
que hasta hoy se hacía en el chat con los robots del PC (CO-01, pasos 1 a 3):
- lo organiza en lotes de 300 y lo consolida: GLOSAS, DETALLE y FACTURAS por lote;
- arma la planilla única de VCO, `RESPUESTAS GLOSAS COOSALUD <DD-MM-AAAA>.xlsx`
  (CO-06), con RE9502 o RE9901 y los textos fijos del área (CO-07);
- la verifica glosa por glosa contra los archivos del portal y la lee con el
  mismo lector del robot de VCO;
- saca los plazos (CO-03), las listas por plazo, el piloto y la lista de SOPORTES
  (CO-10, CO-11), el Excel de CALIDAD para las médicas (CO-09), la lista de
  facturas para buscar la base de DGH y el LEEME.

CON QUÉ CÓDIGO. El de los robots del PC (`tools/organizar_cargue_masivo_coosalud.py`,
`tools/consolidar_coosalud.py` y el lector de `tools/responder_glosas_coosalud.py`),
llamado desde aquí y no copiado: si la página leyera distinto que el robot, las
cifras no cuadrarían (la misma regla de `lotes_service.parsear_excel`).

LA RADICACIÓN (CO-04). La extemporaneidad se cuenta con la radicación del hospital y
los días de la hoja de Cartera, nunca con la radicación de VCO. Sale, en este orden:
1. de la hoja que se suba junto con el ZIP (la que da el auditor manda, G-19);
2. de los libros de Cartera que ya se subieron a «Subir Excel» (el más nuevo
   primero). De cada libro se toma el renglón de la factura cuya FECHA RECEPCION
   no es anterior a la última glosa del paquete: un renglón con una recepción
   anterior es de otra glosa de la misma factura, y sus días no sirven.
La factura que no sale en ninguno va sin respuesta en la planilla y en la lista de
«falta la radicación»: el robot de VCO la salta y la pantalla la nombra.

LO QUE NO HACE. No sube nada a VCO ni a DGH, no toca la bandeja, no llama a la IA y
no arma el OBJECIONES de recepción (eso es la Parte 3, con la base de DGH).
"""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
import threading
import time
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from app.core.logging_utils import logger
from app.core.tz import ahora_bogota, ahora_utc
from app.services import envios_factura
from app.services.perfiles_lote import _importar

#: Lo que dice `ProcesoEntradaRecord.tipo_archivo` de un paquete.
TIPO = "PAQUETE_COOSALUD"
#: La carpeta que deja el organizador (la de siempre en el PC).
NOMBRE_CARGUE = "CARGUE MASIVO COOSALUD"
#: Facturas por lote de DGH (CO-18).
MAX_POR_LOTE = 300
#: Una lista de VCO más grande que esto se parte en A, B…
MAX_FACTURAS_LISTA = 300
#: Hasta cuántos paquetes se guardan en el motor (los más nuevos).
MAX_PAQUETES_GUARDADOS = 30
#: Las columnas de la planilla que agrega el consolidado (CO-06).
COL_COD = "COD"
COL_COD_DESC = "COD RESPUESTA GLOSA"
COL_OBS = "OBSERVACION RTA GLOSA"
COL_EXT = "EXTEMPORANEA"
COL_DIA = "DIA"
COL_RAD = "FECHA RADICACION"
COL_FECHA_GLOSA = "FECHA GLOSA"
COL_VENCE = "FECHA DE VENCIMIENTO"
#: Lo que se escribe en la columna EXTEMPORANEA de la factura sin radicación.
FALTA_RADICACION = "FALTA LA RADICACION DE CARTERA"
#: Las columnas que se rellenan a mano en el Excel de las médicas (CO-09).
COLS_MEDICAS = ["RESPUESTA DE AUDITORIA MEDICA", "PROFESIONAL(MEDICO)"]
_AMARILLO = PatternFill("solid", start_color="FFF2CC", end_color="FFF2CC")


class PaqueteInvalido(ValueError):
    """El archivo no es un paquete de VCO, o le falta algo para armarlo. El mensaje
    va tal cual a la pantalla."""


@dataclass(frozen=True)
class Fuente:
    """De dónde sale la radicación del hospital (CO-04)."""

    etiqueta: str
    ruta: Path


# ── Lo que trae el ZIP ─────────────────────────────────────────────────────


def contar_archivos(contenido: bytes) -> Counter:
    """Cuántos archivos de cada clase trae el ZIP, entrando en los zips de adentro
    (con el mismo clasificador del organizador)."""
    org = _importar("organizar_cargue_masivo_coosalud")
    cuenta: Counter = Counter()
    try:
        with zipfile.ZipFile(BytesIO(contenido)) as zf:
            for nombre, _datos, _fecha in org._iter_archivos_zip(zf):
                cuenta[org.clasificar(nombre)] += 1
    except zipfile.BadZipFile as e:
        raise PaqueteInvalido(
            "El archivo no abre como ZIP. Bájelo otra vez del portal VCO y súbalo sin abrirlo."
        ) from e
    return cuenta


def revisar_zip(contenido: bytes) -> Counter:
    """Que el ZIP sea un paquete de VCO: trae archivos GLOSAS y DETALLE."""
    cuenta = contar_archivos(contenido)
    if not cuenta.get("GLOSAS") or not cuenta.get("DETALLES"):
        raise PaqueteInvalido(
            "El ZIP no trae los archivos de VCO: le faltan los «GLOSAS HUS…» o los "
            "«DETALLE HUS…». Súbalo como lo baja del portal (con sus zips adentro)."
        )
    return cuenta


# ── La radicación del hospital (CO-04) ─────────────────────────────────────


def radicacion(
    fuentes: Iterable[Fuente], ultima_glosa: dict[str, date]
) -> tuple[dict[str, tuple[object, Optional[int]]], dict[str, str]]:
    """`control` para `generar_respuestas_glosas` y de qué fuente salió cada factura.

    Solo entran las facturas del paquete (`ultima_glosa`). De cada fuente, el renglón
    de la factura con la FECHA RECEPCION más nueva que no sea anterior a su última
    glosa; uno sin FECHA RECEPCION (la hoja de la BD de radicación) también sirve.
    La primera fuente que la trae, manda."""
    coo = _importar("consolidar_coosalud")
    control: dict[str, tuple[object, Optional[int]]] = {}
    origen: dict[str, str] = {}
    for fuente in fuentes:
        candidatos: dict[str, tuple[object, Optional[int], Optional[date]]] = {}
        for factura, rad, dias, recepcion in coo.filas_de_la_hoja_control(fuente.ruta):
            if factura in control or factura not in ultima_glosa:
                continue
            tope = ultima_glosa.get(factura)
            if recepcion is not None and tope is not None and recepcion < tope:
                continue  # otra recepción, anterior a estas glosas
            antes = candidatos.get(factura)
            if antes is None or (
                recepcion is not None and (antes[2] is None or recepcion > antes[2])
            ):
                candidatos[factura] = (rad, dias, recepcion)
        for factura, (rad, dias, _rec) in candidatos.items():
            control[factura] = (rad, dias)
            origen[factura] = fuente.etiqueta
    return control, origen


# ── Armar el paquete ───────────────────────────────────────────────────────


class _Avisos(logging.Handler):
    """Los avisos que dan los robots mientras trabajan, solo los de este hilo."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.hilo = threading.get_ident()
        self.textos: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:  # noqa: D401
        if record.thread == self.hilo:
            try:
                texto = " ".join(record.getMessage().split())
            except Exception:  # noqa: BLE001 — un aviso mal formado no tumba el paquete
                return
            if texto and texto not in self.textos:
                self.textos.append(texto)


def _a_date(v: object) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def _numero(v: object) -> float:
    coo = _importar("consolidar_coosalud")
    n = coo.a_numero(v)
    return float(n) if n is not None else 0.0


def _unir(partes: list[tuple[list[str], list[list]]]) -> tuple[list[str], list[list]]:
    """Las filas de varios lotes con el encabezado del primero (`alinear_filas`)."""
    coo = _importar("consolidar_coosalud")
    base: Optional[list[str]] = None
    filas: list[list] = []
    for headers, rows in partes:
        if not headers:
            continue
        if base is None:
            base = list(headers)
            filas.extend(rows)
        else:
            filas.extend(coo.alinear_filas(headers, rows, base, "lote"))
    return base or [], filas


def _texto_lista(facturas: Iterable[str]) -> str:
    return "".join(f"{f}\r\n" for f in facturas)


def _ancho(ws, headers: list[str]) -> None:
    for i, h in enumerate(headers, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(45, len(str(h)) + 4))


def _hoja(ws, headers: list[str], filas: list[list], formatos: Optional[dict[str, str]] = None):
    ws.append(headers)
    for f in filas:
        ws.append(f)
    for nombre, fmt in (formatos or {}).items():
        if nombre in headers:
            col = headers.index(nombre) + 1
            for r in range(2, len(filas) + 2):
                ws.cell(row=r, column=col).number_format = fmt
    for c in ws[1]:
        c.font = Font(bold=True)
    _ancho(ws, headers)


def _fecha_txt(d: Optional[date]) -> str:
    return d.strftime("%d-%m-%Y") if d else ""


def _grupos_de_plazo(vence: dict[str, Optional[date]], hoy: date) -> list[tuple[str, list[str]]]:
    """Las facturas por su glosa que vence primero (CO-03): vencidas, las que vencen
    hoy, las de las dos fechas siguientes y las de después."""
    vencidas, de_hoy, despues = [], [], []
    por_fecha: dict[date, list[str]] = defaultdict(list)
    sin_fecha: list[str] = []
    for f, d in sorted(vence.items(), key=lambda x: (x[1] or date.max, x[0])):
        if d is None:
            sin_fecha.append(f)
        elif d < hoy:
            vencidas.append(f)
        elif d == hoy:
            de_hoy.append(f)
        else:
            por_fecha[d].append(f)
    grupos: list[tuple[str, list[str]]] = []
    if vencidas:
        grupos.append(("VENCIDAS", vencidas))
    if de_hoy:
        grupos.append((f"VENCEN HOY {_fecha_txt(hoy)}", de_hoy))
    fechas = sorted(por_fecha)
    for d in fechas[:2]:
        grupos.append((f"VENCEN EL {_fecha_txt(d)}", por_fecha[d]))
    for d in fechas[2:]:
        despues.extend(por_fecha[d])
    if despues:
        grupos.append((f"VENCEN DEL {_fecha_txt(fechas[2])} EN ADELANTE", despues))
    if sin_fecha:
        grupos.append(("SIN FECHA DE GLOSA", sin_fecha))
    return grupos


def _listas(grupos: list[tuple[str, list[str]]]) -> list[tuple[str, str, list[str]]]:
    """(número, nombre, facturas) de cada lista de VCO, en orden de urgencia. Un
    grupo de más de 300 facturas se parte en partes iguales: 2A, 2B…"""
    listas = []
    for i, (nombre, facturas) in enumerate(grupos, start=1):
        if len(facturas) <= MAX_FACTURAS_LISTA:
            listas.append((str(i), nombre, facturas))
            continue
        partes = -(-len(facturas) // MAX_FACTURAS_LISTA)
        tam = -(-len(facturas) // partes)
        for j in range(partes):
            trozo = facturas[j * tam : (j + 1) * tam]
            if trozo:
                listas.append((f"{i}{chr(ord('A') + j)}", nombre, trozo))
    return listas


def armar(
    contenido: bytes,
    *,
    fecha_cargue: date,
    fuentes: list[Fuente],
    salida: Path,
    hoy: Optional[date] = None,
    codigo: str = "",
    avisar: Callable[[str], None] = lambda _t: None,
) -> dict[str, Any]:
    """Arma el paquete en `salida` y devuelve su resumen (lo que guarda el proceso).

    Lanza `PaqueteInvalido` con un mensaje para la pantalla si el ZIP no sirve."""
    hoy = hoy or ahora_bogota().date()
    coo = _importar("consolidar_coosalud")
    org = _importar("organizar_cargue_masivo_coosalud")
    robot = _importar("responder_glosas_coosalud")
    cuenta = revisar_zip(contenido)

    avisos_robot = _Avisos()
    registros = [logging.getLogger(n) for n in ("consolidar_coosalud", "cargue_coosalud")]
    for r in registros:
        r.addHandler(avisos_robot)
    trabajo = Path(tempfile.mkdtemp(prefix="paquete_coosalud_"))
    try:
        if salida.exists():
            shutil.rmtree(salida)
        salida.mkdir(parents=True)

        # 1. Organizar (CO-01 paso 1), con el organizador de siempre.
        avisar(
            f"Organizando el ZIP: {cuenta.get('FACTURAS', 0)} cabeceras, "
            f"{cuenta.get('GLOSAS', 0)} archivos de glosas…"
        )
        zip_path = trabajo / "paquete.zip"
        zip_path.write_bytes(contenido)
        org.organizar_zip(zip_path, trabajo, NOMBRE_CARGUE, max_por_lote=MAX_POR_LOTE)
        lotes = coo.descubrir_lotes(trabajo / NOMBRE_CARGUE)

        # 2. Consolidar por lote (los consolidados de siempre) y juntar todo.
        partes_glosas, partes_fact, partes_det = [], [], []
        por_lote: list[dict[str, Any]] = []
        for i, (nombre, archivos) in enumerate(lotes.items(), start=1):
            avisar(f"Consolidando {nombre or 'el paquete'} ({i} de {len(lotes)})…")
            if not archivos.get(coo.CARPETA_GLOSAS) or not archivos.get(coo.CARPETA_DETALLES):
                raise PaqueteInvalido(
                    f"El {nombre or 'paquete'} no trae archivos de GLOSAS o de DETALLE: "
                    "el ZIP parece incompleto. Bájelo otra vez del portal."
                )
            try:
                d = coo.consolidar_lote(archivos)
            except ValueError as e:
                raise PaqueteInvalido(f"No se pudo leer un archivo del portal: {e}") from e
            destino = salida / "CONSOLIDADOS" / nombre if nombre else salida / "CONSOLIDADOS"
            destino.mkdir(parents=True, exist_ok=True)
            coo.escribir_consolidados(destino, f" {nombre}" if nombre else "", d)
            partes_glosas.append((d["h_glosas"], d["f_glosas"]))
            partes_fact.append((d["h_fact"], d["f_fact"]))
            partes_det.append((d["h_det"], d["f_det"]))
            por_lote.append(
                {
                    "nombre": nombre or "UNICO",
                    "facturas": len({coo.norm_factura(s["factura"]) for s in d["glosados"]}),
                    "glosas": len(d["f_glosas"]),
                }
            )
        h_glo, f_glo = _unir(partes_glosas)
        h_fac, f_fac = _unir(partes_fact)
        h_det, f_det = _unir(partes_det)
        mapa = {coo.norm_header(h): i for i, h in enumerate(h_glo)}
        i_fact = mapa[coo.norm_header("numero_factura")]
        i_fecha = mapa.get(coo.norm_header("fecha_glosa"))

        ultima_glosa: dict[str, date] = {}
        for fila in f_glo:
            f = coo.norm_factura(fila[i_fact])
            fg = coo.a_fecha(fila[i_fecha]) if i_fecha is not None else None
            ultima_glosa.setdefault(f, fg or date.min)
            if fg and fg > ultima_glosa[f]:
                ultima_glosa[f] = fg
        facturas = sorted(ultima_glosa, key=lambda x: (coo._num_factura(x) or 0, x))

        # 3. La radicación del hospital (CO-04) y la planilla única (CO-06).
        avisar("Buscando la radicación de cada factura en los libros de Cartera…")
        control, origen = radicacion(fuentes, {f: (d or date.min) for f, d in ultima_glosa.items()})
        sin_rad = [f for f in facturas if f not in control]
        avisar("Armando la planilla de VCO…")
        h_rta, f_rta, res_rta = coo.generar_respuestas_glosas(
            h_glo, f_glo, h_fac, f_fac, datetime.combine(fecha_cargue, datetime.min.time()), control
        )
        pos = {h: i for i, h in enumerate(h_rta)}
        p_fact = pos["numero_factura"]
        sin_rad_set = set(sin_rad)
        for fila in f_rta:
            # CO-04: nunca con la radicación de VCO. Va sin respuesta y se nombra.
            if coo.norm_factura(fila[p_fact]) in sin_rad_set:
                fila[pos[COL_RAD]] = None
                fila[pos[COL_DIA]] = None
                fila[pos[COL_EXT]] = FALTA_RADICACION
                fila[pos[COL_COD_DESC]] = ""
                fila[pos[COL_COD]] = ""
                fila[pos[COL_OBS]] = ""
        etiqueta_fecha = fecha_cargue.strftime("%d-%m-%Y")
        archivos: list[dict[str, Any]] = []

        def anotar(ruta: Path, que_es: str) -> None:
            archivos.append(
                {
                    "nombre": ruta.name,
                    "ruta": ruta.relative_to(salida).as_posix(),
                    "bytes": ruta.stat().st_size,
                    "que_es": que_es,
                }
            )

        planilla: Optional[Path] = None
        if control:
            planilla = salida / f"RESPUESTAS GLOSAS COOSALUD {etiqueta_fecha}.xlsx"
            coo.escribir_respuestas(planilla, h_rta, f_rta)

        # 4. Lo que hay en cada factura.
        tipo_de = pos.get("tipo_glosa")
        info: dict[str, dict[str, Any]] = {
            f: {
                "glosas": 0,
                "valor": 0.0,
                "vence": None,
                "calidad": 0,
                "calidad_medicas": 0,
                "soportes": 0,
                "re9502": 0,
                "re9901": 0,
                "sin_respuesta": 0,
            }
            for f in facturas
        }
        por_tipo: dict[str, dict[str, float]] = defaultdict(lambda: {"glosas": 0, "valor": 0.0})
        for fila in f_rta:
            f = coo.norm_factura(fila[p_fact])
            x = info[f]
            x["glosas"] += 1
            valor = _numero(fila[pos["valor_total_glosa"]]) if "valor_total_glosa" in pos else 0.0
            tipo = str(fila[tipo_de] or "").strip().upper() if tipo_de is not None else ""
            por_tipo[tipo or "SIN TIPO"]["glosas"] += 1
            por_tipo[tipo or "SIN TIPO"]["valor"] += valor
            vence = _a_date(fila[pos[COL_VENCE]])
            if vence and (x["vence"] is None or vence < x["vence"]):
                x["vence"] = vence
            cod = str(fila[pos[COL_COD]] or "").strip()
            if tipo == "CALIDAD":
                x["calidad"] += 1
                if not cod and f not in sin_rad_set:
                    x["calidad_medicas"] += 1
            if cod == coo.COD_RTA_EXTEMPORANEA:
                x["re9502"] += 1
            elif cod == coo.COD_RTA_NORMAL:
                x["re9901"] += 1
                if tipo == "SOPORTES":
                    x["soportes"] += 1
            elif f not in sin_rad_set and tipo != "CALIDAD":
                x["sin_respuesta"] += 1
        # El valor glosado de cada factura: el que suma su DETALLE de VCO, servicio
        # por servicio. Sumar glosa por glosa cuenta dos veces el servicio que
        # tiene dos glosas (09-11-2026: $3.035 millones en vez de $2.839).
        mapa_det = {coo.norm_header(h): i for i, h in enumerate(h_det)}
        i_det_f = mapa_det.get(coo.norm_header("numero_factura"))
        i_det_v = mapa_det.get(coo.norm_header("valor_glosado"))
        if i_det_f is not None and i_det_v is not None:
            for fila in f_det:
                f = coo.norm_factura(fila[i_det_f])
                if f in info:
                    info[f]["valor"] += _numero(fila[i_det_v])
        valor_total = round(sum(x["valor"] for x in info.values()), 2)

        # 5. La verificación (CO-06): glosa por glosa contra el portal, y con el
        # lector del robot de VCO.
        avisar("Verificando la planilla glosa por glosa contra los archivos del portal…")
        verificacion = _verificar(
            trabajo / NOMBRE_CARGUE, f_rta, pos, planilla, robot, coo, sin_rad_set
        )

        # 6. Plazos, listas, piloto, soportes y calidad.
        con_rad = [f for f in facturas if f not in sin_rad_set]
        grupos = _grupos_de_plazo({f: info[f]["vence"] for f in con_rad}, hoy)
        listas = _listas(grupos)
        carpeta_listas = salida / "LISTAS VCO"
        carpeta_listas.mkdir()
        listas_out = []
        for numero, nombre, facts in listas:
            ruta = carpeta_listas / f"LISTA {numero} - {nombre} ({len(facts)}).txt"
            # Las listas van con el número corto (CO-10): el robot de VCO lo pide así.
            ruta.write_text(_texto_lista(facts), encoding="utf-8")
            anotar(ruta, f"Facturas para la ventana {numero} del robot de VCO: {nombre}.")
            listas_out.append(
                {"numero": numero, "nombre": nombre, "facturas": len(facts), "archivo": ruta.name}
            )
        candidatas = [
            f
            for f in con_rad
            if info[f]["calidad"] == 0
            and info[f]["soportes"] == 0
            and info[f]["sin_respuesta"] == 0
            and info[f]["glosas"] > 0
        ]
        piloto = min(candidatas, key=lambda f: (info[f]["glosas"], f)) if candidatas else None
        if piloto:
            ruta = carpeta_listas / "PILOTO.txt"
            ruta.write_text(_texto_lista([piloto]), encoding="utf-8")
            anotar(ruta, "La factura del piloto (CO-10): pequeña, sin calidad ni soportes.")
        con_soporte = [f for f in con_rad if info[f]["soportes"]]
        if con_soporte:
            ruta = carpeta_listas / f"SOPORTES ({len(con_soporte)}).txt"
            ruta.write_text(_texto_lista(con_soporte), encoding="utf-8")
            anotar(
                ruta,
                "Las facturas con glosas de SOPORTES a tiempo: el robot adjunta su PDF (CO-11).",
            )
        if sin_rad:
            ruta = salida / f"FALTA LA RADICACION ({len(sin_rad)}).txt"
            ruta.write_text(_texto_lista(sin_rad), encoding="utf-8")
            anotar(
                ruta,
                "Facturas que no están en ningún libro de Cartera del motor: van sin "
                "respuesta en la planilla hasta tener su radicación (CO-04).",
            )
        ruta = salida / f"FACTURAS_{len(facturas)}_PARA_BASE_DGH.txt"
        ruta.write_text(_texto_lista(coo.factura_dgh(f) for f in facturas), encoding="utf-8")
        anotar(
            ruta,
            "Las facturas del paquete con el número largo, para buscar la base de DGH "
            "(filtrar_base_dgh.py --buscar) mientras llega la Parte 3.",
        )
        plazos = _escribir_plazos(salida, etiqueta_fecha, facturas, info, grupos, sin_rad, origen)
        anotar(plazos, "Los plazos de cada factura (CO-03) y de dónde salió su radicación.")
        calidad = _escribir_calidad(salida, etiqueta_fecha, h_rta, f_rta, pos, sin_rad_set, coo)
        if calidad:
            anotar(
                calidad["ruta"],
                "Las glosas de CALIDAD a tiempo, para las médicas (CO-09). El médico lo "
                "asigna el área.",
            )
        if planilla:
            anotar(
                planilla,
                "La planilla de VCO (hoja BASE), con todos los lotes juntos (CO-06). La que "
                "lee el robot de VCO.",
            )
        for consolidado in sorted((salida / "CONSOLIDADOS").rglob("*.xlsx")):
            anotar(consolidado, "Consolidado del portal VCO, por lote de 300 (CO-01).")

        # 7. El resumen.
        n_glosas = len(f_rta)
        resumen = {
            "tipo": TIPO,
            "fecha_cargue": fecha_cargue.isoformat(),
            "hoy": hoy.isoformat(),
            "facturas": len(facturas),
            "glosas": n_glosas,
            "valor_glosado": valor_total,
            "lotes": por_lote,
            "por_tipo": [
                {"tipo": t, "glosas": int(v["glosas"]), "valor": round(v["valor"], 2)}
                for t, v in sorted(por_tipo.items(), key=lambda kv: -kv[1]["glosas"])
            ],
            "respuestas": {
                "RE9502": sum(x["re9502"] for x in info.values()),
                "RE9901": sum(x["re9901"] for x in info.values()),
                "calidad_medicas": sum(x["calidad_medicas"] for x in info.values()),
                "sin_radicacion_glosas": sum(info[f]["glosas"] for f in sin_rad),
                "sin_texto": sum(x["sin_respuesta"] for x in info.values()),
                "facturas_extemporaneas": sum(
                    1 for x in info.values() if x["re9502"] and not x["re9901"]
                ),
            },
            "radicacion": {
                "fuentes": [
                    {"etiqueta": e, "facturas": n}
                    for e, n in Counter(origen.values()).most_common()
                ],
                "con": len(control),
                "sin": len(sin_rad),
                "sin_lista": sin_rad[:60],
                "planilla": planilla is not None,
            },
            "verificacion": verificacion,
            "plazos": [
                {
                    "grupo": nombre,
                    "facturas": len(facts),
                    "valor": round(sum(info[f]["valor"] for f in facts), 2),
                    "glosas": sum(info[f]["glosas"] for f in facts),
                }
                for nombre, facts in grupos
            ],
            "listas": listas_out,
            "piloto": {"factura": piloto, "glosas": info[piloto]["glosas"]} if piloto else None,
            "soportes": len(con_soporte),
            "calidad": (
                {k: v for k, v in calidad.items() if k != "ruta"}
                if calidad
                else {"glosas": 0, "facturas": 0}
            ),
            "avisos": avisos_robot.textos[:30],
            "resumen": {
                "facturas": len(facturas),
                "glosas_en_la_lista": n_glosas,
                "valor_en_la_lista": valor_total,
                "entidades": 1,
                "hallazgos": len(sin_rad),
            },
        }
        if res_rta.get("fecha_glosa_ilegible"):
            resumen["avisos"].insert(
                0,
                f"{len(res_rta['fecha_glosa_ilegible'])} glosa(s) con la fecha_glosa vacía o "
                "ilegible: se contestaron de fondo (RE9901), sin afirmar extemporaneidad.",
            )
        leeme = _escribir_leeme(salida, codigo, etiqueta_fecha, resumen, archivos)
        archivos.insert(
            0,
            {
                "nombre": leeme.name,
                "ruta": leeme.name,
                "bytes": leeme.stat().st_size,
                "que_es": "Qué es cada archivo, las cifras y cómo se comprobó.",
            },
        )
        resumen["archivos"] = archivos
        avisar("Empacando la entrega…")
        resumen["zip"] = _empacar(salida, codigo, etiqueta_fecha)
        return resumen
    finally:
        for r in registros:
            r.removeHandler(avisos_robot)
        shutil.rmtree(trabajo, ignore_errors=True)


def _verificar(
    carpeta: Path,
    f_rta: list[list],
    pos: dict[str, int],
    planilla: Optional[Path],
    robot: Any,
    coo: Any,
    sin_rad: set[str],
) -> dict[str, Any]:
    """La planilla contra los archivos GLOSAS del portal, leídos aquí por su cuenta
    (sin el consolidado), y con el lector del robot de VCO."""
    portal: dict[str, tuple[str, float]] = {}
    repetidas = 0
    for arch in sorted((carpeta / coo.CARPETA_GLOSAS).rglob("*.xlsx")):
        if arch.name.startswith("~$"):
            continue
        wb = load_workbook(arch, read_only=True, data_only=True)
        try:
            ws = wb.active
            ws.reset_dimensions()
            filas = ws.iter_rows(values_only=True)
            hdr = [coo.norm_header(h) for h in next(filas, ()) or ()]
            try:
                i_id = hdr.index("ID_GLOSA")
                i_f = hdr.index("NUMERO_FACTURA")
                i_v = hdr.index("VALOR_TOTAL_GLOSA")
            except ValueError:
                continue
            for r in filas:
                if not r or i_id >= len(r) or r[i_id] in (None, ""):
                    continue
                clave = coo.norm_codigo(r[i_id])
                if clave in portal:
                    repetidas += 1
                    continue
                portal[clave] = (coo.norm_factura(r[i_f]), _numero(r[i_v]))
        finally:
            wb.close()
    en_planilla: dict[str, tuple[str, float]] = {}
    for fila in f_rta:
        en_planilla[coo.norm_codigo(fila[pos["id_glosa"]])] = (
            coo.norm_factura(fila[pos["numero_factura"]]),
            _numero(fila[pos["valor_total_glosa"]]) if "valor_total_glosa" in pos else 0.0,
        )
    faltan = sorted(set(portal) - set(en_planilla))
    sobran = sorted(set(en_planilla) - set(portal))
    distintas = sorted(
        k
        for k in set(portal) & set(en_planilla)
        if portal[k][0] != en_planilla[k][0] or abs(portal[k][1] - en_planilla[k][1]) > 0.5
    )
    esperadas = sum(
        1
        for fila in f_rta
        if str(fila[pos[COL_COD_DESC]] or "").strip() and str(fila[pos[COL_OBS]] or "").strip()
    )
    bot_glosas = bot_facturas = None
    bot_error = None
    if planilla is not None:
        try:
            leido = robot.leer_excel(planilla, "BASE", incluir_calidad=True)
            bot_glosas = sum(len(g["ids"]) for x in leido.values() for g in x["grupos"])
            bot_facturas = sum(1 for x in leido.values() if x["grupos"])
        except Exception as e:  # noqa: BLE001 — se dice en la verificación
            bot_error = f"{type(e).__name__}: {e}"
    verde = (
        not faltan
        and not sobran
        and not distintas
        and planilla is not None
        and bot_error is None
        and bot_glosas == esperadas
    )
    return {
        "verde": verde,
        "glosas_portal": len(portal),
        "glosas_planilla": len(en_planilla),
        "repetidas_en_el_portal": repetidas,
        "faltan": len(faltan),
        "sobran": len(sobran),
        "distintas": len(distintas),
        "ejemplos": (faltan[:3] + sobran[:3] + distintas[:3]),
        "contestadas": esperadas,
        "lector_del_robot_glosas": bot_glosas,
        "lector_del_robot_facturas": bot_facturas,
        "lector_del_robot_error": bot_error,
        "sin_radicacion": len(sin_rad),
    }


def _escribir_plazos(
    salida: Path,
    etiqueta: str,
    facturas: list[str],
    info: dict[str, dict[str, Any]],
    grupos: list[tuple[str, list[str]]],
    sin_rad: list[str],
    origen: dict[str, str],
) -> Path:
    grupo_de = {f: nombre for nombre, facts in grupos for f in facts}
    wb = Workbook()
    ws = wb.active
    ws.title = "RESUMEN"
    _hoja(
        ws,
        ["GRUPO", "FACTURAS", "GLOSAS", "VALOR GLOSADO"],
        [
            [
                nombre,
                len(facts),
                sum(info[f]["glosas"] for f in facts),
                round(sum(info[f]["valor"] for f in facts), 2),
            ]
            for nombre, facts in grupos
        ]
        + (
            [
                [
                    FALTA_RADICACION,
                    len(sin_rad),
                    sum(info[f]["glosas"] for f in sin_rad),
                    round(sum(info[f]["valor"] for f in sin_rad), 2),
                ]
            ]
            if sin_rad
            else []
        ),
        {"VALOR GLOSADO": "#,##0"},
    )
    ws2 = wb.create_sheet("FACTURAS")
    coo = _importar("consolidar_coosalud")
    _hoja(
        ws2,
        [
            "FACTURA",
            "FACTURA DGH",
            "VENCE PRIMERO",
            "GRUPO",
            "GLOSAS",
            "VALOR GLOSADO",
            "RE9502",
            "RE9901",
            "CALIDAD PARA LAS MEDICAS",
            "SOPORTES",
            "RADICACION TOMADA DE",
        ],
        [
            [
                f,
                coo.factura_dgh(f),
                info[f]["vence"],
                grupo_de.get(f, FALTA_RADICACION if f in sin_rad else ""),
                info[f]["glosas"],
                round(info[f]["valor"], 2),
                info[f]["re9502"],
                info[f]["re9901"],
                info[f]["calidad_medicas"],
                info[f]["soportes"],
                origen.get(f, "NINGUN LIBRO DE CARTERA"),
            ]
            for f in sorted(facturas, key=lambda f: (info[f]["vence"] or date.max, f))
        ],
        {"VENCE PRIMERO": "DD/MM/YYYY", "VALOR GLOSADO": "#,##0"},
    )
    ruta = salida / f"PLAZOS COOSALUD {etiqueta}.xlsx"
    wb.save(ruta)
    return ruta


def _escribir_calidad(
    salida: Path,
    etiqueta: str,
    h_rta: list[str],
    f_rta: list[list],
    pos: dict[str, int],
    sin_rad: set[str],
    coo: Any,
) -> Optional[dict[str, Any]]:
    """El Excel de CALIDAD para auditoría médica (CO-09): las glosas CL a tiempo, que
    van en blanco en la planilla de VCO. El médico no se pone: lo asigna el área."""
    tipo = pos.get("tipo_glosa")
    if tipo is None:
        return None
    filas = [
        fila
        for fila in f_rta
        if str(fila[tipo] or "").strip().upper() == "CALIDAD"
        and not str(fila[pos[COL_COD]] or "").strip()
        and coo.norm_factura(fila[pos["numero_factura"]]) not in sin_rad
    ]
    if not filas:
        return None
    columnas = [
        c
        for c in (
            "numero_factura",
            "numero_factura2",
            "id_glosa",
            "id_detalle",
            "codigo_glosa",
            "tipo_glosa",
            "justificacion_glosa",
            "valor_total_glosa",
            COL_FECHA_GLOSA,
            COL_VENCE,
        )
        if c in pos
    ]
    wb = Workbook()
    ws = wb.active
    ws.title = "LEEME"
    for texto in (
        "CALIDAD PARA AUDITORIA MEDICA COOSALUD " + etiqueta,
        "Las glosas de CALIDAD que llegaron a tiempo. En la planilla de VCO van sin código "
        "ni observación: las contesta auditoría médica (CO-09).",
        "Escriba la respuesta en las columnas amarillas de la hoja ITEMS. La columna "
        "PROFESIONAL(MEDICO) va en blanco: al médico lo asigna el área.",
        "La hoja POR FACTURA sirve para repartir el trabajo. La calidad extemporánea no "
        "está aquí: va con RE9502 en la planilla.",
    ):
        ws.append([texto])
    ws.column_dimensions["A"].width = 110
    ws2 = wb.create_sheet("ITEMS")
    _hoja(
        ws2,
        columnas + COLS_MEDICAS,
        [[fila[pos[c]] for c in columnas] + ["", ""] for fila in filas],
        {COL_FECHA_GLOSA: "DD/MM/YYYY", COL_VENCE: "DD/MM/YYYY", "valor_total_glosa": "#,##0"},
    )
    for col in range(len(columnas) + 1, len(columnas) + len(COLS_MEDICAS) + 1):
        for r in range(1, len(filas) + 2):
            ws2.cell(row=r, column=col).fill = _AMARILLO
    por_factura: dict[str, dict[str, Any]] = {}
    for fila in filas:
        f = coo.norm_factura(fila[pos["numero_factura"]])
        x = por_factura.setdefault(f, {"items": 0, "valor": 0.0, "vence": None})
        x["items"] += 1
        x["valor"] += _numero(fila[pos["valor_total_glosa"]]) if "valor_total_glosa" in pos else 0.0
        v = _a_date(fila[pos[COL_VENCE]])
        if v and (x["vence"] is None or v < x["vence"]):
            x["vence"] = v
    ws3 = wb.create_sheet("POR FACTURA")
    _hoja(
        ws3,
        ["FACTURA", "ITEMS", "VALOR", "VENCE PRIMERO", "PROFESIONAL(MEDICO)"],
        [
            [f, x["items"], round(x["valor"], 2), x["vence"], ""]
            for f, x in sorted(
                por_factura.items(), key=lambda kv: (kv[1]["vence"] or date.max, kv[0])
            )
        ],
        {"VALOR": "#,##0", "VENCE PRIMERO": "DD/MM/YYYY"},
    )
    ruta = salida / f"CALIDAD PARA AUDITORIA MEDICA COOSALUD {etiqueta}.xlsx"
    wb.save(ruta)
    vences = [x["vence"] for x in por_factura.values() if x["vence"]]
    return {
        "ruta": ruta,
        "glosas": len(filas),
        "facturas": len(por_factura),
        "valor": round(sum(x["valor"] for x in por_factura.values()), 2),
        "primera_vence": min(vences).isoformat() if vences else None,
    }


def _pesos(v: float) -> str:
    return "$ " + f"{round(v):,}".replace(",", ".")


def _escribir_leeme(
    salida: Path, codigo: str, etiqueta: str, r: dict[str, Any], archivos: list[dict[str, Any]]
) -> Path:
    rta = r["respuestas"]
    rad = r["radicacion"]
    ver = r["verificacion"]
    lineas = [
        f"PAQUETE COOSALUD {etiqueta} — ARMADO POR EL MOTOR ({codigo or 'sin código'})",
        "",
        "QUÉ ES. El ZIP del portal VCO de COOSALUD, organizado y consolidado por el motor con",
        "el mismo código de los robots del PC (consolidar_coosalud.py), y lo que sale de él:",
        "la planilla de VCO, los plazos, las listas, el piloto, la lista de SOPORTES y el",
        "Excel de CALIDAD para las médicas. Nada de esto se subió a VCO ni a DGH.",
        "",
        "CIFRAS",
        f"- Facturas: {r['facturas']:,}".replace(",", "."),
        f"- Glosas: {r['glosas']:,}".replace(",", "."),
        f"- Valor glosado (suma del DETALLE de VCO): {_pesos(r['valor_glosado'])}",
        f"- Con RE9502 (extemporáneas): {rta['RE9502']:,} glosas".replace(",", "."),
        f"- Con RE9901 (a tiempo, con el texto de su tipo): {rta['RE9901']:,} glosas".replace(
            ",", "."
        ),
        f"- De CALIDAD a tiempo, para las médicas: {rta['calidad_medicas']:,} glosas".replace(
            ",", "."
        ),
    ]
    if rad["sin"]:
        lineas.append(
            f"- SIN RESPUESTA, porque falta su radicación de Cartera: {rad['sin']} factura(s), "
            f"{rta['sin_radicacion_glosas']} glosa(s). Ver «FALTA LA RADICACION»."
        )
    lineas += ["", "DE DÓNDE SALIÓ LA RADICACIÓN (CO-04: nunca la de VCO)"]
    for fuente in rad["fuentes"] or [{"etiqueta": "Ningún libro de Cartera", "facturas": 0}]:
        lineas.append(f"- {fuente['etiqueta']}: {fuente['facturas']} factura(s)")
    if not rad["planilla"]:
        lineas += [
            "",
            "OJO: NO SALIÓ LA PLANILLA DE VCO. Ninguna factura del paquete está en un libro",
            "de Cartera del motor. Suba el libro GLOSAS_Y_DEVOLUCIONES del día (o la hoja de",
            "radicación) y vuelva a armar el paquete (CO-04, CO-06).",
        ]
    lineas += [
        "",
        "VERIFICACIÓN DE LA PLANILLA: " + ("VERDE" if ver["verde"] else "ROJO"),
        f"- Glosas en los archivos del portal: {ver['glosas_portal']}; en la planilla: {ver['glosas_planilla']}.",
        f"- Faltan {ver['faltan']}, sobran {ver['sobran']}, distintas {ver['distintas']}.",
        f"- Con respuesta: {ver['contestadas']}; las que lee el robot de VCO: {ver['lector_del_robot_glosas']}.",
        "",
        "PLAZOS (15 días hábiles desde cada glosa, CO-03; la factura va por la que vence primero)",
    ]
    for p in r["plazos"]:
        lineas.append(f"- {p['grupo']}: {p['facturas']} facturas, {_pesos(p['valor'])}")
    lineas += ["", "LISTAS PARA LAS VENTANAS DEL ROBOT DE VCO (número corto, CO-10)"]
    for li in r["listas"]:
        lineas.append(f"- LISTA {li['numero']}: {li['nombre']} — {li['facturas']} facturas")
    if r["piloto"]:
        lineas.append(
            f"- PILOTO: {r['piloto']['factura']} ({r['piloto']['glosas']} glosas). También va"
            " en su lista: si ya quedó cerrado, el robot lo encuentra fuera de la bolsa y sigue."
        )
    lineas += [
        "",
        "ARCHIVOS",
    ]
    for a in archivos:
        lineas.append(f"- {a['ruta']}: {a['que_es']}")
    lineas += [
        "",
        "LO QUE SIGUE (CO-32): contestar en VCO desde el motor (Parte 2), los OBJECIONES",
        "para DGH con la base (Parte 3), el MASIVO y el correo del Ing. (Parte 4) y el GI",
        "(Parte 5). Mientras tanto, la planilla y las listas sirven con el robot de siempre.",
    ]
    if r["avisos"]:
        lineas += ["", "AVISOS DE LOS ROBOTS"] + [f"- {a}" for a in r["avisos"]]
    ruta = salida / "LEEME.txt"
    ruta.write_text("\r\n".join(lineas) + "\r\n", encoding="utf-8")
    return ruta


def nombre_del_zip(codigo: str, etiqueta: str) -> str:
    # Sin paréntesis: al bajarlo del navegador se pierden (09-11-2026).
    return f"COOSALUD {etiqueta} {codigo}".strip() + ".zip"


def _empacar(salida: Path, codigo: str, etiqueta: str) -> str:
    nombre = nombre_del_zip(codigo, etiqueta)
    destino = salida.parent / nombre
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(salida.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(salida).as_posix())
    return nombre


# ── Dónde vive cada paquete en el motor ────────────────────────────────────


def carpeta_paquetes() -> Path:
    return envios_factura.carpeta() / "paquetes"


def carpeta_del_proceso(codigo: str) -> Path:
    return carpeta_paquetes() / codigo


def guardar_zip(codigo: str, contenido: bytes) -> Path:
    """El ZIP del portal queda guardado: con él se vuelve a armar el paquete cuando
    llega la hoja de Cartera, sin subirlo otra vez."""
    carpeta = carpeta_del_proceso(codigo)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "PAQUETE VCO.zip"
    ruta.write_bytes(contenido)
    _podar()
    return ruta


def zip_guardado(codigo: str) -> Optional[Path]:
    ruta = carpeta_del_proceso(codigo) / "PAQUETE VCO.zip"
    return ruta if ruta.is_file() else None


def _podar() -> None:
    try:
        carpetas = sorted(
            (p for p in carpeta_paquetes().iterdir() if p.is_dir()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return
    for vieja in carpetas[MAX_PAQUETES_GUARDADOS:]:
        shutil.rmtree(vieja, ignore_errors=True)


def archivo_de_la_entrega(codigo: str, ruta_relativa: str) -> Optional[Path]:
    """Un archivo de la entrega, sin salirse de la carpeta del paquete."""
    base = (carpeta_del_proceso(codigo) / "ENTREGA").resolve()
    destino = (base / ruta_relativa).resolve()
    if base not in destino.parents or not destino.is_file():
        return None
    return destino


def zip_de_la_entrega(codigo: str, nombre: str) -> Optional[Path]:
    ruta = carpeta_del_proceso(codigo) / nombre
    return ruta if nombre.endswith(".zip") and ruta.is_file() and "/" not in nombre else None


# ── El proceso de «Subir Excel» ────────────────────────────────────────────


def fuentes_de_los_libros(db: Any, limite: int = 20) -> list[Fuente]:
    """Los libros de Cartera que ya se subieron a «Subir Excel», el más nuevo
    primero (los que siguen en la lista y terminaron bien)."""
    from app.models.db import ProcesoEntradaRecord
    from app.services import procesos_entrada
    from app.services.entrada_unica import TIPO_LIBRO_CARTERA

    fuentes = []
    for p in (
        db.query(ProcesoEntradaRecord)
        .filter(
            ProcesoEntradaRecord.tipo_archivo == TIPO_LIBRO_CARTERA,
            ProcesoEntradaRecord.quitado_en.is_(None),
            ProcesoEntradaRecord.estado == procesos_entrada.TERMINADO,
        )
        .order_by(ProcesoEntradaRecord.id.desc())
        .limit(limite)
        .all()
    ):
        ruta = procesos_entrada.ruta_del_libro(p)
        if ruta is not None:
            cuando = p.creado_en.strftime("%d-%m-%Y") if p.creado_en else ""
            fuentes.append(
                Fuente(f"Libro de Cartera {p.codigo} ({p.archivo_nombre}, {cuando})", ruta)
            )
    return fuentes


def correr(
    proceso_id: int,
    *,
    fecha_cargue: date,
    hojas: list[tuple[str, bytes]],
    hoy: Optional[date] = None,
) -> None:
    """Arma el paquete de un proceso. Corre en un hilo, con su propia sesión.

    `hojas`: las hojas de radicación que se subieron con el ZIP (nombre, bytes); van
    antes que los libros del motor."""
    from app.database import SessionLocal
    from app.models.db import ProcesoEntradaRecord
    from app.services import procesos_entrada as pe

    fabrica = pe.fabrica_sesion or SessionLocal
    db = fabrica()
    inicio = time.monotonic()
    with pe._cerrojo:
        pe._corriendo.add(proceso_id)
    try:
        proceso = db.get(ProcesoEntradaRecord, proceso_id)
        if proceso is None:
            return
        carpeta = carpeta_del_proceso(proceso.codigo)
        try:
            entrada = zip_guardado(proceso.codigo)
            if entrada is None:
                raise PaqueteInvalido(
                    "El ZIP de este paquete ya no está guardado: súbalo otra vez."
                )
            subidas = []
            for i, (nombre, contenido) in enumerate(hojas, start=1):
                destino = carpeta / "HOJAS" / f"{i:02d} {Path(nombre).name}"
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(contenido)
                subidas.append(Fuente(f"Hoja subida con el paquete: {Path(nombre).name}", destino))
            # Las hojas que se subieron antes con este mismo paquete también cuentan.
            previas = sorted((carpeta / "HOJAS").glob("*")) if (carpeta / "HOJAS").is_dir() else []
            ya = {f.ruta for f in subidas}
            subidas += [
                Fuente(f"Hoja subida con el paquete: {p.name[3:]}", p)
                for p in previas
                if p not in ya
            ]
            fuentes = subidas + fuentes_de_los_libros(db)

            def avisar(texto: str) -> None:
                proceso.paso_actual = texto[:200]
                db.commit()

            resumen = armar(
                entrada.read_bytes(),
                fecha_cargue=fecha_cargue,
                fuentes=fuentes,
                salida=carpeta / "ENTREGA",
                hoy=hoy,
                codigo=proceso.codigo,
                avisar=avisar,
            )
            proceso.tipo_archivo = TIPO
            antes = resumen_de(proceso)
            if antes.get("lotes_vco"):
                # Lo que ya salió a VCO no se olvida al volver a armar.
                resumen["lotes_vco"] = antes["lotes_vco"]
            proceso.resumen_json = json.dumps(resumen, ensure_ascii=False, default=str)
            proceso.estado = pe.TERMINADO
            proceso.paso_actual = None
            proceso.error = None
            proceso.terminado_en = ahora_utc()
            proceso.duracion_s = round(time.monotonic() - inicio, 2)
            rta = resumen["respuestas"]
            pe._evento(
                db,
                proceso,
                "PASO",
                f"Paquete COOSALUD: {resumen['facturas']} facturas, {resumen['glosas']} glosas. "
                f"RE9502 {rta['RE9502']}, RE9901 {rta['RE9901']}, calidad para las médicas "
                f"{rta['calidad_medicas']}. Radicación de Cartera: {resumen['radicacion']['con']} "
                f"facturas; sin ella, {resumen['radicacion']['sin']}.",
            )
            ver = resumen["verificacion"]
            pe._evento(
                db,
                proceso,
                "REGLAS",
                "Planilla de VCO "
                + ("VERDE" if ver["verde"] else "ROJO")
                + f": portal {ver['glosas_portal']} glosas, planilla {ver['glosas_planilla']}, "
                f"faltan {ver['faltan']}, sobran {ver['sobran']}, distintas {ver['distintas']}; "
                f"el lector del robot lee {ver['lector_del_robot_glosas']} de {ver['contestadas']} "
                "con respuesta.",
            )
            pe._evento(db, proceso, "TERMINADO", f"Terminado en {proceso.duracion_s} s.")
            db.commit()
        except PaqueteInvalido as e:
            db.rollback()
            proceso = db.get(ProcesoEntradaRecord, proceso_id)
            proceso.estado = pe.ERROR
            proceso.paso_actual = None
            proceso.error = str(e)
            proceso.terminado_en = ahora_utc()
            proceso.duracion_s = round(time.monotonic() - inicio, 2)
            pe._evento(db, proceso, "ERROR", str(e)[:400])
            db.commit()
        except Exception as e:  # noqa: BLE001 — se dice en el proceso, no se traga
            db.rollback()
            logger.error(f"[paquete COOSALUD] proceso {proceso_id} falló: {e}", exc_info=True)
            proceso = db.get(ProcesoEntradaRecord, proceso_id)
            proceso.estado = pe.ERROR
            proceso.paso_actual = None
            proceso.error = (
                "El motor no pudo terminar el paquete. El error quedó en el historial del "
                f"proceso ({type(e).__name__})."
            )
            proceso.terminado_en = ahora_utc()
            proceso.duracion_s = round(time.monotonic() - inicio, 2)
            pe._evento(db, proceso, "ERROR", f"{type(e).__name__}: {str(e)[:400]}")
            db.commit()
    finally:
        with pe._cerrojo:
            pe._corriendo.discard(proceso_id)
        db.close()


def lanzar(proceso_id: int, *, fecha_cargue: date, hojas: list[tuple[str, bytes]]) -> None:
    """Arma el paquete en un hilo aparte (la ruta contesta enseguida)."""
    threading.Thread(
        target=correr,
        args=(proceso_id,),
        kwargs={"fecha_cargue": fecha_cargue, "hojas": hojas},
        daemon=True,
        name=f"paquete-coosalud-{proceso_id}",
    ).start()


# ── Parte 2: contestar en VCO desde el paquete (CO-32) ─────────────────────
#
# Con la cola de Lotes que ya existe (`lotes_service`): el piloto sale de la
# planilla guardada del paquete, con la factura piloto que escogió el paquete
# (pequeña, sin calidad ni soportes, CO-10); el resto se manda con «Subir el
# resto» de siempre, después de mirar el piloto en el portal. El robot del PC
# (`responder_glosas_coosalud.py`) lo corre con `--incluir-calidad`, para que la
# calidad extemporánea salga con RE9502 y la de a tiempo quede para las médicas.


class NoSePuedeMandar(ValueError):
    """El paquete no está para mandarse a VCO. El mensaje va a la pantalla."""


def resumen_de(proceso: Any) -> dict[str, Any]:
    try:
        return json.loads(proceso.resumen_json or "{}")
    except ValueError:
        return {}


def ruta_de_la_planilla(proceso: Any, r: Optional[dict[str, Any]] = None) -> Optional[Path]:
    r = r if r is not None else resumen_de(proceso)
    for a in r.get("archivos") or []:
        if str(a.get("nombre", "")).startswith("RESPUESTAS GLOSAS COOSALUD ") and "/" not in a.get(
            "ruta", ""
        ):
            return archivo_de_la_entrega(proceso.codigo, a["ruta"])
    return None


def _ids_de_los_lotes(r: dict[str, Any]) -> list[int]:
    return [int(x["id"]) for x in r.get("lotes_vco") or [] if str(x.get("id", "")).isdigit()]


def lotes_vivos(db: Any, proceso: Any, r: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
    """Cómo va cada lote de VCO que salió de este paquete, contado ahora: los que se
    mandaron desde el paquete y el resto que se haya mandado desde la cola de Lotes
    con la misma planilla."""
    from sqlalchemy import func
    from sqlalchemy.orm import defer

    from app.models.db import (
        FACTURA_LOTE_ESTADO_PENDIENTE,
        FACTURA_LOTE_ESTADOS_EXITO,
        FacturaLoteRecord,
        LoteRecord,
    )

    r = r if r is not None else resumen_de(proceso)
    ids = _ids_de_los_lotes(r)
    if not ids:
        return []
    lotes = {
        lo.id: lo
        for lo in db.query(LoteRecord)
        .options(defer(LoteRecord.excel_archivo))
        .filter(LoteRecord.id.in_(ids))
        .all()
    }
    nombres = {lo.nombre_archivo for lo in lotes.values() if lo.nombre_archivo}
    if nombres:
        for lo in (
            db.query(LoteRecord)
            .options(defer(LoteRecord.excel_archivo))
            .filter(
                LoteRecord.pagador == "COOSALUD",
                LoteRecord.nombre_archivo.in_(nombres),
                LoteRecord.id > min(ids),
                LoteRecord.solo_factura.is_(None),
            )
            .all()
        ):
            lotes.setdefault(lo.id, lo)
    conteo: dict[int, Counter] = defaultdict(Counter)
    for lote_id, estado, n in (
        db.query(FacturaLoteRecord.lote_id, FacturaLoteRecord.estado, func.count())
        .filter(FacturaLoteRecord.lote_id.in_(list(lotes)))
        .group_by(FacturaLoteRecord.lote_id, FacturaLoteRecord.estado)
        .all()
    ):
        conteo[lote_id][estado or ""] += n
    salida = []
    for lote_id in sorted(lotes):
        lo = lotes[lote_id]
        c = conteo[lote_id]
        listas = sum(n for e, n in c.items() if e in FACTURA_LOTE_ESTADOS_EXITO)
        pendientes = c.get(FACTURA_LOTE_ESTADO_PENDIENTE, 0)
        salida.append(
            {
                "id": lo.id,
                "piloto": lo.solo_factura,
                "estado": lo.estado,
                "facturas": lo.total_facturas,
                "glosas": lo.total_glosas,
                "listas": listas,
                "pendientes": pendientes,
                "con_novedad": max(0, (lo.total_facturas or 0) - listas - pendientes),
            }
        )
    return salida


def mandar_a_vco(db: Any, proceso: Any, usuario: Any, *, resto: bool = False) -> Any:
    """El piloto (o, ya revisado el piloto en el portal, el resto) a la cola de VCO.

    Lanza `NoSePuedeMandar` con lo que la pantalla debe decir."""
    from app.models.db import LOTE_ESTADO_EN_COLA, LOTE_ESTADO_EN_PROCESO, LoteRecord
    from app.services import lotes_service
    from app.services import procesos_entrada as pe

    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeMandar("El paquete todavía no está armado.")
    r = resumen_de(proceso)
    if not (r.get("radicacion") or {}).get("planilla"):
        raise NoSePuedeMandar(
            "No salió la planilla de VCO: falta la radicación de Cartera (CO-04). Suba la hoja "
            "con «Volver a armar»."
        )
    if not (r.get("verificacion") or {}).get("verde"):
        raise NoSePuedeMandar(
            "La planilla de VCO dio ROJO en la verificación: no se manda al portal así (CO-06)."
        )
    planilla = ruta_de_la_planilla(proceso, r)
    if planilla is None:
        raise NoSePuedeMandar(
            "La planilla ya no está guardada en el motor: vuelva a armar el paquete."
        )
    vivos = lotes_vivos(db, proceso, r)
    activo = next(
        (x for x in vivos if x["estado"] in (LOTE_ESTADO_EN_COLA, LOTE_ESTADO_EN_PROCESO)), None
    )
    if activo:
        raise NoSePuedeMandar(
            f"El lote #{activo['id']} de este paquete todavía está en la cola: espere a que termine."
        )
    try:
        if resto:
            pilotos = [x for x in vivos if x["piloto"]]
            if not pilotos:
                raise NoSePuedeMandar("Primero va el piloto de una factura (CO-10).")
            piloto = db.get(LoteRecord, pilotos[-1]["id"])
            lote = lotes_service.crear_resto(db, piloto, usuario.email)
        else:
            lote = lotes_service.crear_lote(
                db,
                contenido=planilla.read_bytes(),
                nombre_archivo=planilla.name,
                pagador="COOSALUD",
                hoja="BASE",
                incluir_calidad=True,
                creado_por=usuario.email,
                piloto=True,
                usuario=usuario,
                factura_piloto=(r.get("piloto") or {}).get("factura"),
            )
    except NoSePuedeMandar:
        raise
    except ValueError as e:
        raise NoSePuedeMandar(str(e)) from e
    r.setdefault("lotes_vco", []).append(
        {
            "id": lote.id,
            "piloto": lote.solo_factura,
            "creado_en": ahora_utc().isoformat(),
            "por": usuario.email,
        }
    )
    proceso.resumen_json = json.dumps(r, ensure_ascii=False, default=str)
    pe._evento(
        db,
        proceso,
        "PASO",
        (
            f"Mandó a VCO el piloto {lote.solo_factura}"
            if lote.solo_factura
            else "Mandó a VCO el resto"
        )
        + f" (lote #{lote.id}: {lote.total_facturas} facturas, {lote.total_glosas} glosas).",
        email=usuario.email,
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()
    return lote
