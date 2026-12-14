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

CONTESTAR EN VCO (Parte 2). El piloto y el resto van por la cola de Lotes de siempre
(`mandar_a_vco`); los corre el robot del PC.

LOS OBJECIONES PARA DGH (Parte 3, CO-16 a CO-24). Con la base de DGH de las facturas
del paquete (la busca el robot del PC o se sube), un OBJECIONES por lote de 300 con el
código del consolidado (`consolidar_coosalud.armar_lote`) y el verificador de
`tools/verificar_objeciones_dgh.py`; con ROJO no se descarga. Si DGH devuelve errores,
se sube su Excel y sale el lote COMPLETO otra vez (DGH-01). Ver `armar_objeciones`.

EL MASIVO PARA EL ING. (Parte 4, CO-25 a CO-30). Con el export de SEGUIMIENTO de DGH, el
MASIVO sale con el código del robot de trámites (`respuesta_tramites_dgh.armar_masivo`) y
la misma radicación de Cartera con que salió la planilla de VCO (se guarda al armar el
paquete). Cada archivo terminado se relee y el correo sale con el formato del MASIVO del
Ing. del motor (`masivo_del_ing.correo`). Ver `armar_masivo`.

LO QUE NO HACE. No sube nada a VCO ni a DGH por su cuenta (VCO va por la cola, con su
piloto y la orden del auditor), no escribe en la bandeja (del MASIVO solo cuenta cómo están
esos conceptos allá, P-300) y no llama a la IA.
"""

from __future__ import annotations

import json
import logging
import os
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
from app.services.tramos import _NO_EXISTE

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
    fuentes: Iterable[Fuente],
    ultima_glosa: dict[str, date],
    recepciones: Optional[dict[str, object]] = None,
) -> tuple[dict[str, tuple[object, Optional[int]]], dict[str, str]]:
    """`control` para `generar_respuestas_glosas` y de qué fuente salió cada factura.

    Solo entran las facturas del paquete (`ultima_glosa`). De cada fuente, el renglón
    de la factura con la FECHA RECEPCION más nueva que no sea anterior a su última
    glosa; uno sin FECHA RECEPCION (la hoja de la BD de radicación) también sirve.
    La primera fuente que la trae, manda.

    `recepciones`, si se da, recibe la FECHA RECEPCION del renglón escogido de cada
    factura: de ahí sale la recepción del paquete (P-172)."""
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
        for factura, (rad, dias, rec) in candidatos.items():
            control[factura] = (rad, dias)
            origen[factura] = fuente.etiqueta
            if recepciones is not None and rec is not None:
                recepciones[factura] = rec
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


def _lotes_del_zip(
    coo: Any, org: Any, zip_path: Path, trabajo: Path, avisar: Callable[[str], None]
) -> list[tuple[str, dict[str, Any]]]:
    """Organiza el ZIP del portal en lotes de 300 (CO-01) y consolida cada lote con
    `consolidar_coosalud.consolidar_lote`. Lo usan el paquete y sus OBJECIONES."""
    org.organizar_zip(zip_path, trabajo, NOMBRE_CARGUE, max_por_lote=MAX_POR_LOTE)
    lotes = coo.descubrir_lotes(trabajo / NOMBRE_CARGUE)
    salida: list[tuple[str, dict[str, Any]]] = []
    for i, (nombre, archivos) in enumerate(lotes.items(), start=1):
        avisar(f"Consolidando {nombre or 'el paquete'} ({i} de {len(lotes)})…")
        if not archivos.get(coo.CARPETA_GLOSAS) or not archivos.get(coo.CARPETA_DETALLES):
            raise PaqueteInvalido(
                f"El {nombre or 'paquete'} no trae archivos de GLOSAS o de DETALLE: "
                "el ZIP parece incompleto. Bájelo otra vez del portal."
            )
        try:
            salida.append((nombre, coo.consolidar_lote(archivos)))
        except ValueError as e:
            raise PaqueteInvalido(f"No se pudo leer un archivo del portal: {e}") from e
    return salida


#: Lo que `_armar_el_resumen_y_el_zip` le devuelve a `armar`.
_SALIDAS_DE_ARMAR_COOSALUD_6 = ("resumen",)


def _armar_el_resumen_y_el_zip(
    *,
    archivos,
    avisar,
    avisos_robot,
    calidad,
    codigo,
    con_soporte,
    control,
    coo,
    etiqueta_fecha,
    f_rta,
    facturas,
    fecha_cargue,
    grupos,
    hoy,
    info,
    listas_out,
    origen,
    piloto,
    planilla,
    por_lote,
    por_tipo,
    res_rta,
    salida,
    sin_rad,
    valor_total,
    verificacion,
) -> dict:
    """El paquete de COOSALUD, 6 de 6: el resumen, el LÉAME y el zip de la entrega.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar`, con sus comentarios y en el mismo
    orden: el resumen (lo que guarda la pantalla), la recepción del paquete, las fechas
    ilegibles, el LÉAME al principio de la lista de archivos y el zip.

    Corre dentro del `try` de `armar`, que no tiene `except`: si algo falla, el error sigue su
    camino y el `finally` solo quita los avisos del robot y borra la carpeta de trabajo, que no
    se asignan aquí (lo comprobó la herramienta de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `armar` lee después.
    """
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
                {"etiqueta": e, "facturas": n} for e, n in Counter(origen.values()).most_common()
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
    rec_paquete = res_rta.get("recepcion_paquete")
    resumen["radicacion"]["recepcion_paquete"] = rec_paquete.isoformat() if rec_paquete else None
    resumen["radicacion"]["hasta_el_paquete"] = len(res_rta.get("facturas_hasta_el_paquete") or [])
    for linea in coo.lineas_de_la_recepcion_del_paquete(
        res_rta, "súbala con el ZIP en la hoja de radicación de Cartera de este paquete"
    ):
        resumen["avisos"].insert(0, linea)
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
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_COOSALUD_6}


#: Lo que `_armar_guardar_plazos_y_calidad` le devuelve a `armar`.
_SALIDAS_DE_ARMAR_COOSALUD_5 = ("calidad",)


def _armar_guardar_plazos_y_calidad(
    *,
    anotar,
    coo,
    etiqueta_fecha,
    f_rta,
    facturas,
    grupos,
    h_rta,
    info,
    listas,
    origen,
    planilla,
    pos,
    salida,
    sin_rad,
    sin_rad_set,
    ultima_glosa,
) -> dict:
    """El paquete de COOSALUD, 5 de 6: guardar lo de cada factura, los plazos y la calidad.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar`, con sus comentarios y en el mismo
    orden: lo de cada factura en la base (con eso sale la radicación después), el archivo de los
    plazos, el de la calidad, la planilla y los consolidados en la lista de archivos.

    Corre dentro del `try` de `armar`, que no tiene `except`: si algo falla, el error sigue su
    camino y el `finally` solo quita los avisos del robot y borra la carpeta de trabajo, que no
    se asignan aquí (lo comprobó la herramienta de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `armar` lee después.
    """
    # Lo de cada factura queda guardado: con eso sale el Excel del GI (CO-31), con lo
    # mismo que fue a VCO.
    lista_de = {f: numero for numero, _nombre, facts in listas for f in facts}
    _guardar_facturas(
        salida.parent / ARCHIVO_FACTURAS,
        {
            f: {
                "valor": round(info[f]["valor"], 2),
                "glosas": info[f]["glosas"],
                "ultima_glosa": ultima_glosa[f].isoformat()
                if ultima_glosa.get(f) and ultima_glosa[f] != date.min
                else None,
                "codigo": " Y ".join(
                    c
                    for c, n in (
                        (coo.COD_RTA_EXTEMPORANEA, info[f]["re9502"]),
                        (coo.COD_RTA_NORMAL, info[f]["re9901"]),
                    )
                    if n
                ),
                "lista": lista_de.get(f),
                "sin_radicacion": f in sin_rad_set,
            }
            for f in facturas
        },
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
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_COOSALUD_5}


#: Lo que `_armar_verificar_y_las_listas` le devuelve a `armar`.
_SALIDAS_DE_ARMAR_COOSALUD_4 = (
    "con_soporte",
    "grupos",
    "listas",
    "listas_out",
    "piloto",
    "verificacion",
)


def _armar_verificar_y_las_listas(
    *,
    anotar,
    avisar,
    coo,
    f_rta,
    facturas,
    hoy,
    info,
    planilla,
    pos,
    robot,
    salida,
    sin_rad,
    sin_rad_set,
    trabajo,
) -> dict:
    """El paquete de COOSALUD, 4 de 6: la verificación (CO-06), los plazos, las listas y el piloto.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar`, con sus comentarios y en el mismo
    orden: la planilla verificada glosa por glosa contra los archivos, los grupos de plazo, las
    listas de VCO, la factura piloto, los soportes, las que no tienen radicación y la lista de
    facturas para la base del DGH.

    Corre dentro del `try` de `armar`, que no tiene `except`: si algo falla, el error sigue su
    camino y el `finally` solo quita los avisos del robot y borra la carpeta de trabajo, que no
    se asignan aquí (lo comprobó la herramienta de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `armar` lee después.
    """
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
        "Las facturas del paquete con el número largo: con ellas el robot del PC busca la "
        "base de DGH («Buscar la base en el PC», filtrar_base_dgh.py --buscar).",
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_COOSALUD_4}


#: Lo que `_armar_lo_de_cada_factura` le devuelve a `armar`.
_SALIDAS_DE_ARMAR_COOSALUD_3 = (
    "info",
    "por_tipo",
    "valor_total",
)


def _armar_lo_de_cada_factura(
    *,
    coo,
    f_det,
    f_rta,
    facturas,
    h_det,
    p_fact,
    pos,
    sin_rad_set,
) -> dict:
    """El paquete de COOSALUD, 3 de 6: lo que hay en cada factura.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar`, con sus comentarios y en el mismo
    orden: las glosas, el valor, los tipos, los soportes y el plazo de cada factura, y el valor
    glosado que suma su detalle.

    Corre dentro del `try` de `armar`, que no tiene `except`: si algo falla, el error sigue su
    camino y el `finally` solo quita los avisos del robot y borra la carpeta de trabajo, que no
    se asignan aquí (lo comprobó la herramienta de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `armar` lee después.
    """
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
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_COOSALUD_3}


#: Lo que `_armar_radicacion_y_planilla` le devuelve a `armar`.
_SALIDAS_DE_ARMAR_COOSALUD_2 = (
    "archivos",
    "control",
    "etiqueta_fecha",
    "f_rta",
    "h_rta",
    "origen",
    "p_fact",
    "pos",
    "res_rta",
    "sin_rad",
    "sin_rad_set",
)


def _armar_radicacion_y_planilla(
    *,
    avisar,
    coo,
    f_fac,
    f_glo,
    facturas,
    fecha_cargue,
    fuentes,
    h_fac,
    h_glo,
    salida,
    ultima_glosa,
) -> dict:
    """El paquete de COOSALUD, 2 de 6: la radicación del hospital (CO-04) y la planilla de VCO.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar`, con sus comentarios y en el mismo
    orden: la radicación de cada factura en los libros de Cartera, la planilla de respuestas,
    las que van sin la radicación de Cartera y la lista de archivos del paquete.

    Corre dentro del `try` de `armar`, que no tiene `except`: si algo falla, el error sigue su
    camino y el `finally` solo quita los avisos del robot y borra la carpeta de trabajo, que no
    se asignan aquí (lo comprobó la herramienta de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `armar` lee después.
    """
    # 3. La radicación del hospital (CO-04) y la planilla única (CO-06).
    avisar("Buscando la radicación de cada factura en los libros de Cartera…")
    recepciones: dict[str, object] = {}
    control, origen = radicacion(
        fuentes, {f: (d or date.min) for f, d in ultima_glosa.items()}, recepciones
    )
    _guardar_control(salida.parent / ARCHIVO_RADICACION, control)
    sin_rad = [f for f in facturas if f not in control]
    avisar("Armando la planilla de VCO…")
    # P-172: las que no tienen los días de Cartera (la hoja de la BD) se cuentan hasta
    # la recepción del paquete, la que traen los libros para las demás facturas.
    h_rta, f_rta, res_rta = coo.generar_respuestas_glosas(
        h_glo,
        f_glo,
        h_fac,
        f_fac,
        datetime.combine(fecha_cargue, datetime.min.time()),
        control,
        recepciones=recepciones,
    )
    # Las que no tienen radicación de Cartera van sin respuesta (abajo): no cuentan
    # entre las que se contaron hasta el paquete.
    for clave in ("facturas_hasta_el_paquete", "facturas_sin_la_cuenta_de_cartera"):
        res_rta[clave] = [f for f in res_rta.get(clave) or [] if f in control]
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
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_COOSALUD_2}


#: Lo que `_armar_organizar_y_consolidar` le devuelve a `armar`.
_SALIDAS_DE_ARMAR_COOSALUD_1 = (
    "f_det",
    "f_fac",
    "f_glo",
    "facturas",
    "h_det",
    "h_fac",
    "h_glo",
    "por_lote",
    "ultima_glosa",
)


def _armar_organizar_y_consolidar(
    *,
    avisar,
    contenido,
    coo,
    cuenta,
    org,
    salida,
    trabajo,
) -> dict:
    """El paquete de COOSALUD, 1 de 6: organizar el zip y consolidar por lote (CO-01, pasos 1 y 2).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar`, con sus comentarios y en el mismo
    orden: la carpeta de salida, el zip en la carpeta de trabajo, los consolidados de cada lote,
    unidos, y la última fecha de glosa de cada factura.

    Corre dentro del `try` de `armar`, que no tiene `except`: si algo falla, el error sigue su
    camino y el `finally` solo quita los avisos del robot y borra la carpeta de trabajo, que no
    se asignan aquí (lo comprobó la herramienta de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `armar` lee después.
    """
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

    # 2. Consolidar por lote (los consolidados de siempre) y juntar todo.
    partes_glosas, partes_fact, partes_det = [], [], []
    por_lote: list[dict[str, Any]] = []
    for nombre, d in _lotes_del_zip(coo, org, zip_path, trabajo, avisar):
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
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_COOSALUD_1}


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
        # Fase 2b: movido tal cual a `_armar_organizar_y_consolidar`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _armar_coosalud_1 = _armar_organizar_y_consolidar(
            avisar=avisar,
            contenido=contenido,
            coo=coo,
            cuenta=cuenta,
            org=org,
            salida=salida,
            trabajo=trabajo,
        )
        f_det = _armar_coosalud_1["f_det"]
        f_fac = _armar_coosalud_1["f_fac"]
        f_glo = _armar_coosalud_1["f_glo"]
        facturas = _armar_coosalud_1["facturas"]
        h_det = _armar_coosalud_1["h_det"]
        h_fac = _armar_coosalud_1["h_fac"]
        h_glo = _armar_coosalud_1["h_glo"]
        por_lote = _armar_coosalud_1["por_lote"]
        ultima_glosa = _armar_coosalud_1["ultima_glosa"]

        # Fase 2b: movido tal cual a `_armar_radicacion_y_planilla`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _armar_coosalud_2 = _armar_radicacion_y_planilla(
            avisar=avisar,
            coo=coo,
            f_fac=f_fac,
            f_glo=f_glo,
            facturas=facturas,
            fecha_cargue=fecha_cargue,
            fuentes=fuentes,
            h_fac=h_fac,
            h_glo=h_glo,
            salida=salida,
            ultima_glosa=ultima_glosa,
        )
        archivos = _armar_coosalud_2["archivos"]
        control = _armar_coosalud_2["control"]
        etiqueta_fecha = _armar_coosalud_2["etiqueta_fecha"]
        f_rta = _armar_coosalud_2["f_rta"]
        h_rta = _armar_coosalud_2["h_rta"]
        origen = _armar_coosalud_2["origen"]
        p_fact = _armar_coosalud_2["p_fact"]
        pos = _armar_coosalud_2["pos"]
        res_rta = _armar_coosalud_2["res_rta"]
        sin_rad = _armar_coosalud_2["sin_rad"]
        sin_rad_set = _armar_coosalud_2["sin_rad_set"]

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

        # Fase 2b: movido tal cual a `_armar_lo_de_cada_factura`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _armar_coosalud_3 = _armar_lo_de_cada_factura(
            coo=coo,
            f_det=f_det,
            f_rta=f_rta,
            facturas=facturas,
            h_det=h_det,
            p_fact=p_fact,
            pos=pos,
            sin_rad_set=sin_rad_set,
        )
        info = _armar_coosalud_3["info"]
        por_tipo = _armar_coosalud_3["por_tipo"]
        valor_total = _armar_coosalud_3["valor_total"]

        # Fase 2b: movido tal cual a `_armar_verificar_y_las_listas`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _armar_coosalud_4 = _armar_verificar_y_las_listas(
            anotar=anotar,
            avisar=avisar,
            coo=coo,
            f_rta=f_rta,
            facturas=facturas,
            hoy=hoy,
            info=info,
            planilla=planilla,
            pos=pos,
            robot=robot,
            salida=salida,
            sin_rad=sin_rad,
            sin_rad_set=sin_rad_set,
            trabajo=trabajo,
        )
        con_soporte = _armar_coosalud_4["con_soporte"]
        grupos = _armar_coosalud_4["grupos"]
        listas = _armar_coosalud_4["listas"]
        listas_out = _armar_coosalud_4["listas_out"]
        piloto = _armar_coosalud_4["piloto"]
        verificacion = _armar_coosalud_4["verificacion"]
        # Fase 2b: movido tal cual a `_armar_guardar_plazos_y_calidad`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _armar_coosalud_5 = _armar_guardar_plazos_y_calidad(
            anotar=anotar,
            coo=coo,
            etiqueta_fecha=etiqueta_fecha,
            f_rta=f_rta,
            facturas=facturas,
            grupos=grupos,
            h_rta=h_rta,
            info=info,
            listas=listas,
            origen=origen,
            planilla=planilla,
            pos=pos,
            salida=salida,
            sin_rad=sin_rad,
            sin_rad_set=sin_rad_set,
            ultima_glosa=ultima_glosa,
        )
        calidad = _armar_coosalud_5["calidad"]

        # Fase 2b: movido tal cual a `_armar_el_resumen_y_el_zip`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _armar_coosalud_6 = _armar_el_resumen_y_el_zip(
            archivos=archivos,
            avisar=avisar,
            avisos_robot=avisos_robot,
            calidad=calidad,
            codigo=codigo,
            con_soporte=con_soporte,
            control=control,
            coo=coo,
            etiqueta_fecha=etiqueta_fecha,
            f_rta=f_rta,
            facturas=facturas,
            fecha_cargue=fecha_cargue,
            grupos=grupos,
            hoy=hoy,
            info=info,
            listas_out=listas_out,
            origen=origen,
            piloto=piloto,
            planilla=planilla,
            por_lote=por_lote,
            por_tipo=por_tipo,
            res_rta=res_rta,
            salida=salida,
            sin_rad=sin_rad,
            valor_total=valor_total,
            verificacion=verificacion,
        )
        resumen = _armar_coosalud_6["resumen"]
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
                # Sus glosas no entran a la cuenta del portal: la verificación lo nota (faltan
                # o sobran glosas) y aquí queda por qué.
                logger.warning(
                    "Verificación del paquete: «%s» no trae ID_GLOSA, NUMERO_FACTURA y "
                    "VALOR_TOTAL_GLOSA; no se cuenta como archivo de glosas del portal.",
                    arch.name,
                )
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
            with _cerrojo_resumen:
                db.refresh(proceso)
                proceso.tipo_archivo = TIPO
                antes = resumen_de(proceso)
                # Lo que ya salió a VCO y lo de los OBJECIONES (la base, los errores de DGH,
                # la orden del auditor) no se olvida al volver a armar.
                for clave in CLAVES_QUE_SE_CONSERVAN:
                    if antes.get(clave):
                        resumen[clave] = antes[clave]
                obj = resumen.get("objeciones") or {}
                otra_fecha = obj.get("fecha_cargue") not in (None, resumen["fecha_cargue"])
                if otra_fecha:
                    # G-01: el OBJECIONES lleva la fecha del cargue; con otra, se vuelve a armar.
                    resumen.pop("objeciones", None)
                    shutil.rmtree(carpeta / CARPETA_OBJECIONES, ignore_errors=True)
                # El MASIVO sale con la radicación de Cartera del paquete (CO-25), que
                # puede cambiar al volver a armar: el de antes ya no sirve.
                habia_masivo = bool(antes.get("masivo"))
                shutil.rmtree(carpeta / CARPETA_MASIVO, ignore_errors=True)
                for viejo_zip in carpeta.glob("MASIVO COOSALUD *.zip"):
                    viejo_zip.unlink(missing_ok=True)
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
                if otra_fecha:
                    pe._evento(
                        db,
                        proceso,
                        "PASO",
                        "Cambió la fecha del cargue: los OBJECIONES de antes se borraron. Vuelva a "
                        "armarlos, con la base de DGH que ya está (G-01).",
                    )
                if habia_masivo:
                    pe._evento(
                        db,
                        proceso,
                        "PASO",
                        "El MASIVO de antes se borró: la radicación de Cartera pudo cambiar. Vuelva "
                        "a armarlo con el export de SEGUIMIENTO que ya está (CO-25).",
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
    salio = {
        "id": lote.id,
        "piloto": lote.solo_factura,
        "creado_en": ahora_utc().isoformat(),
        "por": usuario.email,
    }
    # Con el cerrojo y leído otra vez: los OBJECIONES se arman en un hilo y no se pisan.
    _cambiar_resumen(db, proceso, lambda x: x.setdefault("lotes_vco", []).append(salio))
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


# ── Parte 3: OBJECIONES para DGH desde el paquete (CO-16 a CO-24) ──────────
#
# Con la base de DGH de las facturas del paquete (CO-16: sin base no se sube), un
# OBJECIONES por lote de 300 (DGH-02), armado con el código de siempre
# (`consolidar_coosalud.armar_lote`), con los nombres de CO-18 y la fecha del cargue
# (G-01), y revisado por `tools/verificar_objeciones_dgh.py` sobre los archivos ya
# terminados, todos juntos (CO-24): el de un lote en ROJO no se descarga.
#
# La base la busca el robot del PC en la sesión del auditor (Descargas, Escritorio y
# Documentos), con la ficha «coosalud-base-dgh» de Robots (`tools/filtrar_base_dgh.py
# --buscar --proceso N`), y se la sube al motor. También se puede subir desde la
# página.
#
# Si DGH devuelve errores, se sube su Excel y sale otra vez el archivo COMPLETO
# (DGH-01). «La cuenta por cobrar no tiene asociado el servicio» se completa en otro
# renglón de la factura (CO-24). La factura que DGH dice que ya está objetada sale del
# reintento (DGH-01). La «no seleccionable» solo sale con la orden del auditor (DGH-01,
# DGH-14).

BOT_BASE_DGH = "coosalud-base-dgh"
CARPETA_BASE = "BASE DGH"
CARPETA_ERRORES = "ERRORES DGH"
CARPETA_OBJECIONES = "OBJECIONES"
ARCHIVO_YA_OBJETADAS = "FACTURAS YA OBJETADAS.txt"
LEEME_OBJECIONES = "LEEME OBJECIONES.txt"
MAX_BYTES_BASE = 90 * 1024 * 1024
MAX_BYTES_ERRORES = 15 * 1024 * 1024
MAX_ARCHIVOS_ERRORES = 30
ARMANDO, LISTO, FALLO = "ARMANDO", "LISTO", "ERROR"
#: Lo que no se olvida al volver a armar el paquete (`correr`).
CLAVES_QUE_SE_CONSERVAN = (
    "lotes_vco",
    "objeciones",
    "errores_dgh",
    "orden_sacar_no_seleccionables",
    "trabajo_base_dgh",
    "gi",
    "trabajo_gi",
    # La copia en el PC (CO-02) y lo anotado en la bandeja (P-300) ya pasaron: se
    # siguen viendo después de volver a armar.
    "al_pc",
    "trabajo_al_pc",
    "bandeja_vco",
)

_cerrojo_resumen = threading.Lock()


class NoSePuedeObjetar(ValueError):
    """Los OBJECIONES no se pueden armar, o ese archivo no se entrega. El mensaje va a
    la pantalla."""


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _cambiar_resumen(
    db: Any, proceso: Any, cambio: Callable[[dict[str, Any]], None]
) -> dict[str, Any]:
    """Cambia el resumen del proceso leyéndolo otra vez de la base, con el cerrojo: los
    OBJECIONES se arman en un hilo y no pueden pisar, por ejemplo, un lote que salió a
    VCO mientras tanto."""
    with _cerrojo_resumen:
        db.refresh(proceso)
        r = resumen_de(proceso)
        cambio(r)
        proceso.resumen_json = json.dumps(r, ensure_ascii=False, default=str)
        db.commit()
    return r


def _armando(proceso_id: int) -> bool:
    from app.services import procesos_entrada as pe

    with pe._cerrojo:
        return proceso_id in pe._corriendo


def _reservar(proceso_id: int) -> bool:
    """Aparta el proceso para armar sus OBJECIONES, con el cerrojo (dos pedidos a la vez
    no arman dos veces). False si ya hay algo corriendo en él."""
    from app.services import procesos_entrada as pe

    with pe._cerrojo:
        if proceso_id in pe._corriendo:
            return False
        pe._corriendo.add(proceso_id)
        return True


def _soltar(proceso_id: int) -> None:
    from app.services import procesos_entrada as pe

    with pe._cerrojo:
        pe._corriendo.discard(proceso_id)


def facturas_del_paquete(proceso: Any) -> list[str]:
    """Las facturas del paquete con el número largo de DGH, las mismas del
    FACTURAS_n_PARA_BASE_DGH.txt de la entrega. Es la lista que usa el robot del PC."""
    for a in resumen_de(proceso).get("archivos") or []:
        nombre = str(a.get("nombre", ""))
        if nombre.startswith("FACTURAS_") and nombre.endswith("_PARA_BASE_DGH.txt"):
            ruta = archivo_de_la_entrega(proceso.codigo, str(a.get("ruta", "")))
            if ruta is not None:
                texto = ruta.read_text(encoding="utf-8")
                return [x.strip() for x in texto.splitlines() if x.strip()]
    return []


def ruta_de_la_base(codigo: str) -> Optional[Path]:
    carpeta = carpeta_del_proceso(codigo) / CARPETA_BASE
    archivos = sorted(p for p in carpeta.iterdir() if p.is_file()) if carpeta.is_dir() else []
    return archivos[-1] if archivos else None


def _nombre_seguro(nombre: str, defecto: str) -> str:
    limpio = "".join(
        c for c in Path(nombre or "").name if c not in '<>:"/\\|?*' and ord(c) >= 32
    ).strip(" .")
    if not limpio:
        return defecto
    p = Path(limpio)
    return f"{p.stem[:100]}{p.suffix[:10]}"


def guardar_base(db: Any, proceso: Any, *, nombre: str, contenido: bytes, quien: str) -> Path:
    """La base de DGH del paquete. Queda una sola: la nueva reemplaza a la anterior
    (CO-17: cada factura de una sola base)."""
    from app.services import procesos_entrada as pe

    ext = Path(nombre or "").suffix.lower()
    if ext not in (".xlsx", ".csv", ".txt"):
        raise NoSePuedeObjetar(
            "La base de DGH es el Excel (.xlsx) del export de servicios facturados de DGH, o "
            "el que arma el robot del PC (también sirve un .csv)."
        )
    if not contenido:
        raise NoSePuedeObjetar("El archivo de la base llegó vacío.")
    if len(contenido) > MAX_BYTES_BASE:
        raise NoSePuedeObjetar(
            f"La base pesa más de {MAX_BYTES_BASE // (1024 * 1024)} MB. Use «Buscar la base en "
            "el PC»: el robot la recorta a las facturas del paquete."
        )
    if ext == ".xlsx" and not contenido.startswith(b"PK"):
        raise NoSePuedeObjetar("Ese archivo no es un Excel .xlsx: ábralo y guárdelo como .xlsx.")
    carpeta = carpeta_del_proceso(proceso.codigo) / CARPETA_BASE
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / _nombre_seguro(nombre, f"BASE DGH{ext}")
    ruta.write_bytes(contenido)
    pe._evento(
        db,
        proceso,
        "PASO",
        f"Llegó la base de DGH «{ruta.name}» ({_miles(len(contenido))} bytes): {quien}.",
    )
    db.commit()
    return ruta


def _ya_objetadas(codigo: str) -> list[str]:
    ruta = carpeta_del_proceso(codigo) / ARCHIVO_YA_OBJETADAS
    if not ruta.is_file():
        return []
    return [x.strip() for x in ruta.read_text(encoding="utf-8").splitlines() if x.strip()]


def _agregar_ya_objetadas(codigo: str, facturas: Iterable[str]) -> int:
    """Suma facturas a FACTURAS YA OBJETADAS.txt del paquete (CO-22). Devuelve las nuevas."""
    coo = _importar("consolidar_coosalud")
    actuales = _ya_objetadas(codigo)
    vistas = {coo.norm_factura(f) for f in actuales}
    nuevas: list[str] = []
    for f in facturas:
        corta = coo.norm_factura(f)
        if corta and corta not in vistas:
            vistas.add(corta)
            nuevas.append(coo.factura_dgh(corta))
    if nuevas:
        ruta = carpeta_del_proceso(codigo) / ARCHIVO_YA_OBJETADAS
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(_texto_lista(actuales + nuevas), encoding="utf-8")
    return len(nuevas)


def _facturas_del_texto(contenido: bytes) -> list[str]:
    """Las facturas de un TXT (una por renglón, o separadas por comas o espacios)."""
    coo = _importar("consolidar_coosalud")
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = contenido.decode("latin-1")
    salida: list[str] = []
    for pieza in texto.replace(",", " ").replace(";", " ").split():
        corta = coo.norm_factura(pieza)
        if corta and any(ch.isdigit() for ch in corta) and corta not in salida:
            salida.append(corta)
    return salida


def _consecutivos(ruta_obj: Optional[Path]) -> dict[str, str]:
    """CDCONSEC → CRNCXC del OBJECIONES de un lote (el que se subió a DGH)."""
    if ruta_obj is None or not ruta_obj.is_file():
        return {}
    wb = load_workbook(ruta_obj, read_only=True, data_only=True)
    try:
        filas = wb.active.iter_rows(values_only=True)
        enc = [str(c or "").strip().upper() for c in next(filas, ())]
        if "CDCONSEC" not in enc or "CRNCXC" not in enc:
            return {}
        i_c, i_f = enc.index("CDCONSEC"), enc.index("CRNCXC")
        return {
            str(f[i_c]).strip(): str(f[i_f]).strip()
            for f in filas
            if f and len(f) > max(i_c, i_f) and f[i_c] is not None and f[i_f]
        }
    finally:
        wb.close()


def leer_errores_de_dgh(ruta: Path, objeciones_del_lote: Optional[Path] = None) -> dict[str, Any]:
    """Lo que trae un Excel de errores de DGH, leído con los lectores de siempre:
    `consolidar_coosalud.leer_rechazados_dgh` (el servicio que la cuenta no tiene y la
    factura no seleccionable) y `corregir_errores_dgh.leer_errores` (la factura ya
    objetada y los errores de valor, por consecutivo, que se cruza con el OBJECIONES del
    lote para saber de qué factura es cada uno)."""
    coo = _importar("consolidar_coosalud")
    corr = _importar("corregir_errores_dgh")
    otros: list[str] = []
    a_mano: set[str] = set()
    try:
        no_asociados = coo.leer_rechazados_dgh([ruta], otros, a_mano)
    except ValueError as e:
        raise NoSePuedeObjetar(str(e)) from e
    try:
        por_consecutivo = corr.leer_errores(ruta)
    except Exception:  # noqa: BLE001 — otro formato: los mensajes ya se leyeron arriba
        por_consecutivo = {}
    mapa = _consecutivos(objeciones_del_lote)
    ya: set[str] = set()
    ya_sin_factura = 0
    de_valor: list[str] = []
    for consec, e in por_consecutivo.items():
        factura = mapa.get(str(consec).strip())
        if e.get("ya"):
            if factura:
                ya.add(coo.norm_factura(factura))
            else:
                ya_sin_factura += 1
        elif e.get("valores") or e.get("totales"):
            de_valor.append(factura or f"consecutivo {consec}")
    conocidos = (corr.RE_YA, corr.RE_VALOR, corr.RE_TOTAL)
    otros = [m for m in otros if not any(rx.search(m) for rx in conocidos)]
    return {
        "no_asociados": sorted(f"{f} {c}" for f, c in no_asociados),
        "no_seleccionables": sorted(a_mano),
        "ya_objetadas": sorted(ya),
        "ya_sin_factura": ya_sin_factura,
        "de_valor": de_valor[:30],
        "otros": otros[:20],
    }


def _rango(coo: Any, facturas: list[str]) -> tuple[str, str]:
    if not facturas:
        return "", ""
    return coo.factura_dgh(facturas[0]), coo.factura_dgh(facturas[-1])


def _orden_de_factura(coo: Any) -> Callable[[str], tuple[int, str]]:
    return lambda f: (coo._num_factura(f) or 0, f)


def armar_objeciones(
    zip_path: Path,
    *,
    base: Path,
    fecha_cargue: date,
    salida: Path,
    errores: Iterable[Path] = (),
    ya_objetadas: Iterable[str] = (),
    sacar_no_seleccionables: bool = False,
    codigo: str = "",
    avisar: Callable[[str], None] = lambda _t: None,
) -> dict[str, Any]:
    """Arma en `salida` los OBJECIONES del paquete, uno por lote, y devuelve su resumen.

    Lanza `PaqueteInvalido` con un mensaje para la pantalla si la base no sirve."""
    coo = _importar("consolidar_coosalud")
    org = _importar("organizar_cargue_masivo_coosalud")
    ver = _importar("verificar_objeciones_dgh")
    avisos = _Avisos()
    registros = [logging.getLogger(n) for n in ("consolidar_coosalud", "cargue_coosalud")]
    for reg in registros:
        reg.addHandler(avisos)
    errores = list(errores)
    trabajo = Path(tempfile.mkdtemp(prefix="objeciones_coosalud_"))
    try:
        shutil.rmtree(salida, ignore_errors=True)
        salida.mkdir(parents=True, exist_ok=True)
        avisar("Organizando el ZIP del portal…")
        lotes = _lotes_del_zip(coo, org, zip_path, trabajo, avisar)

        # Los errores de DGH de cargues anteriores (CO-24, DGH-01).
        rechazados: set[tuple[str, str]] = set()
        a_mano: set[str] = set()
        for ruta in errores:
            try:
                rechazados |= coo.leer_rechazados_dgh([ruta], [], a_mano)
            except ValueError as e:
                raise PaqueteInvalido(str(e)) from e
        omitidas = {coo.norm_factura(f) for f in ya_objetadas} - {""}
        orden = _orden_de_factura(coo)
        trabajadas = {coo.norm_factura(s["factura"]) for _n, d in lotes for s in d["glosados"]}
        pendientes = trabajadas - omitidas
        if not pendientes:
            raise PaqueteInvalido(
                "Todas las facturas del paquete ya están objetadas en DGH: no hay OBJECIONES "
                "que armar (CO-22)."
            )
        avisar(f"Leyendo la base de DGH ({base.name})…")
        try:
            f_serv, cruces = coo.cargar_base_dgh(base, pendientes, rechazados)
        except ValueError as e:
            desde, hasta = _rango(coo, sorted(pendientes, key=orden))
            raise PaqueteInvalido(
                f"La base de DGH no sirve para este paquete: {e} Las facturas del paquete van "
                f"de la {desde} a la {hasta}."
            ) from e

        fecha = datetime.combine(fecha_cargue, datetime.min.time())
        etiqueta = fecha_cargue.strftime("%d-%m-%Y")
        hechos: list[tuple[str, dict[str, Any]]] = []
        for i, (nombre, d) in enumerate(lotes, start=1):
            lote = nombre or "LOTE 01"
            avisar(f"Armando el OBJECIONES del {lote} ({i} de {len(lotes)})…")
            hechos.append(
                (
                    lote,
                    coo.armar_lote(
                        nombre,
                        d,
                        salida=salida,
                        fecha=fecha,
                        control={},
                        cruces=cruces,
                        base_ok=True,
                        f_serv=f_serv,
                        omitidas=omitidas,
                        a_mano=a_mano,
                        sacar_no_seleccionables=sacar_no_seleccionables,
                        con_consolidados=False,
                        nombres={
                            "objeciones": f"OBJECIONES COOSALUD {etiqueta} {lote}.xlsx",
                            "revisar": f"REVISAR COOSALUD {etiqueta} {lote} (no se sube).xlsx",
                            "servicios": f"SERVICIOS FACTURADOS COOSALUD {lote}.xlsx",
                        },
                        verificar=False,
                    ),
                )
            )

        # CO-24: el verificador sobre los archivos terminados, todos juntos (así revisa
        # también que ninguna factura vaya en dos OBJECIONES).
        avisar("Verificando los OBJECIONES con las reglas de DGH…")
        rutas = [res["ruta_obj"] for _l, res in hechos if res["ruta_obj"]]
        resultados = ver.verificar_varios(
            rutas,
            ver.indice_desde_cruces(cruces),
            a_mano={ver.clave_factura(f) for f in a_mano},
        )
        por_ruta = {str(p): v for p, v in zip(rutas, resultados)}

        def rel(p: Optional[Path]) -> Optional[str]:
            return p.relative_to(salida).as_posix() if p else None

        lotes_out: list[dict[str, Any]] = []
        for lote, res in hechos:
            v = por_ruta.get(str(res["ruta_obj"])) if res["ruta_obj"] else None
            lotes_out.append(
                {
                    "nombre": lote,
                    "objeciones": rel(res["ruta_obj"]),
                    "revisar": rel(res["ruta_rev"]),
                    "servicios": rel(res["ruta_serv"]),
                    "filas": res["filas"],
                    "facturas": res["facturas"],
                    "facturas_lote": res["facturas_lote"],
                    "glosas": res["glosas"],
                    "valor": res["valor_objetado"],
                    "valor_no_incluido": res["valor_no_incluido"],
                    "completados": res["completados"],
                    "reubicados": res["reubicados"],
                    "ajustados": res["ajustados"],
                    "no_incluidos": res["no_esta"] + res["sin_cupo"] + res["solo_no_aceptados"],
                    "no_esta": res["no_esta"],
                    "sin_cupo": res["sin_cupo"],
                    "raros": res["raros"],
                    "no_aceptados": res["no_aceptados"],
                    "a_mano_facturas": res["a_mano_facturas"],
                    "sin_cargue": res["sin_cargue"],
                    "verde": bool(v is not None and v.verde),
                    "veredicto": (
                        v.veredicto()
                        if v is not None
                        else "No hay archivo para subir: todo el lote va a mano en DGH (DGH-14)."
                    ),
                    "lineas": v.lineas()[:40] if v is not None else [],
                }
            )

        # CO-21: las facturas que no están en la base, con cuántas son, cuánto suman y
        # qué rango bajar de DGH. Van en su TXT, fuera del OBJECIONES.
        en_base = set(cruces.get("facturas") or ())
        faltan = sorted(pendientes - en_base, key=orden)
        sin_base = set(faltan)
        valor_faltan = sum(
            coo.a_numero(s.get("valor_glosado")) or 0.0
            for _n, d in lotes
            for s in d["glosados"]
            if coo.norm_factura(s["factura"]) in sin_base
        )
        txt_faltan = None
        if faltan:
            txt_faltan = salida / f"FALTAN EN LA BASE DE DGH ({len(faltan)}).txt"
            txt_faltan.write_text(
                _texto_lista(coo.factura_dgh(f) for f in faltan), encoding="utf-8"
            )
        desde, hasta = _rango(coo, faltan)
        o: dict[str, Any] = {
            "facturas": len(trabajadas),
            "en_base": len(pendientes & en_base),
            "ya_objetadas": len(trabajadas & omitidas),
            "faltan": {
                "facturas": len(faltan),
                "valor": round(valor_faltan, 2),
                "lista": [coo.factura_dgh(f) for f in faltan[:60]],
                "desde": desde,
                "hasta": hasta,
                "txt": rel(txt_faltan),
            },
            "lotes": lotes_out,
            "verde": bool(rutas) and all(x["verde"] for x in lotes_out if x["objeciones"]),
            "no_seleccionables": sorted(coo.factura_dgh(f) for f in a_mano)[:60],
            "sacar_no_seleccionables": sacar_no_seleccionables,
            "con_errores_dgh": len(errores),
            "avisos": avisos.textos[:30],
        }
        o["leeme"] = _escribir_leeme_objeciones(salida, codigo, etiqueta, base.name, o)
        o["zip"] = _empacar_objeciones(salida, codigo, etiqueta, lotes_out)
        return o
    finally:
        for reg in registros:
            reg.removeHandler(avisos)
        shutil.rmtree(trabajo, ignore_errors=True)


def _escribir_leeme_objeciones(
    salida: Path, codigo: str, etiqueta: str, base: str, o: dict[str, Any]
) -> str:
    lineas = [
        f"OBJECIONES PARA DGH — PAQUETE COOSALUD {etiqueta} ({codigo or 'sin código'})",
        "",
        "QUÉ ES. Los archivos de OBJECIONES de recepción para cargar en DGH, uno por lote de",
        "300 facturas (DGH-02), armados por el motor con el mismo código del robot del PC",
        "(consolidar_coosalud.py) y cruzados con la base de DGH de las facturas del paquete",
        f"(«{base}», CO-16). CDFECDOC y CROFECOBJ llevan la fecha del cargue, {etiqueta} (G-01).",
        "Nada de esto se subió a DGH.",
        "",
        "QUÉ SE SUBE A DGH (cada lote por separado, completo):",
    ]
    for lo in o["lotes"]:
        if not lo["objeciones"]:
            lineas.append(f"- {lo['nombre']}: no hay archivo para subir. {lo['veredicto']}")
            continue
        lineas.append(
            f"- {lo['objeciones']}: {_miles(lo['filas'])} renglones, {_miles(lo['facturas'])} "
            f"facturas, {_pesos(lo['valor'])}. "
            + ("VERDE en el verificador." if lo["verde"] else "ROJO en el verificador: NO SE SUBE.")
        )
    confirmar = [
        f"- {lo['nombre']}: {lo['completados']} COMPLETADOS, {lo['reubicados']} REUBICADOS y "
        f"{lo['ajustados']} con VALOR_AJUSTADO."
        for lo in o["lotes"]
        if lo["completados"] or lo["reubicados"] or lo["ajustados"]
    ]
    if confirmar:
        lineas += [
            "",
            "QUÉ CONFIRMAR ANTES DE SUBIR (CO-19), en el REVISAR de cada lote. Esos renglones SÍ",
            "van en el OBJECIONES:",
            *confirmar,
        ]
    fuera = [
        f"- {lo['nombre']}: {lo['no_incluidos']} servicio(s) por {_pesos(lo['valor_no_incluido'])} "
        f"(hoja NO_INCLUIDOS: {lo['no_esta']} no están en DGH, {lo['sin_cupo']} sin cupo)."
        for lo in o["lotes"]
        if lo["no_incluidos"]
    ]
    if fuera:
        lineas += ["", "QUÉ QUEDÓ POR FUERA, con su motivo (CO-20):", *fuera]
    f = o["faltan"]
    if f["facturas"]:
        lineas += [
            "",
            f"FACTURAS QUE NO ESTÁN EN LA BASE DE DGH (CO-21): {f['facturas']}, por "
            f"{_pesos(f['valor'])}. Van en «{f['txt']}». Baje de DGH la base de la {f['desde']}",
            f"a la {f['hasta']}, súbala al paquete y vuelva a armar los OBJECIONES.",
        ]
    if o["ya_objetadas"]:
        lineas += [
            "",
            f"YA OBJETADAS EN DGH: {o['ya_objetadas']} factura(s) quedaron fuera, porque DGH",
            "rechaza el cargue completo si una se repite (CO-22, DGH-01).",
        ]
    if o["no_seleccionables"]:
        lineas += [
            "",
            "«NO SE ENCONTRARON SERVICIOS SELECCIONABLES» (DGH-14): "
            + ", ".join(o["no_seleccionables"][:10])
            + (" …" if len(o["no_seleccionables"]) > 10 else "")
            + ".",
            (
                "Por la orden del auditor salen del OBJECIONES y van en la hoja A_MANO_EN_DGH del "
                "REVISAR, para digitarlas en la pantalla de DGH."
                if o["sacar_no_seleccionables"]
                else "Siguen en el OBJECIONES y el verificador da ROJO: sacarlas lo ordena el "
                "auditor (DGH-01), con la casilla de la página."
            ),
        ]
    lineas += [
        "",
        "CÓMO SE COMPROBÓ. tools/verificar_objeciones_dgh.py revisó cada archivo terminado: las",
        "16 columnas, el CDCONSEC, las reglas 1 a 4, los topes de valor y de saldo contra la",
        "base, y que ninguna factura vaya en dos archivos (CO-24).",
        "",
        "SI DGH DEVUELVE ERRORES: en la página del paquete, «DGH devolvió errores», suba el Excel",
        "que devolvió DGH y escoja el lote. El motor arma otra vez el archivo COMPLETO de ese lote",
        "y se vuelve a subir entero (DGH-01).",
    ]
    if o["avisos"]:
        lineas += ["", "AVISOS DEL ROBOT:", *[f"- {a}" for a in o["avisos"]]]
    (salida / LEEME_OBJECIONES).write_text("\r\n".join(lineas) + "\r\n", encoding="utf-8")
    return LEEME_OBJECIONES


def _empacar_objeciones(
    salida: Path, codigo: str, etiqueta: str, lotes: list[dict[str, Any]]
) -> str:
    """El ZIP de los OBJECIONES: todo menos el OBJECIONES de un lote en ROJO (CO-24)."""
    rojos = {lo["objeciones"] for lo in lotes if lo["objeciones"] and not lo["verde"]}
    for viejo in salida.parent.glob("OBJECIONES COOSALUD *.zip"):
        viejo.unlink(missing_ok=True)
    nombre = f"OBJECIONES COOSALUD {etiqueta} {codigo}".strip() + ".zip"
    with zipfile.ZipFile(salida.parent / nombre, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(salida.rglob("*")):
            rel = p.relative_to(salida).as_posix()
            if p.is_file() and rel not in rojos:
                zf.write(p, rel)
    return nombre


def _objeciones_de(r: dict[str, Any]) -> dict[str, Any]:
    return r.get("objeciones") or {}


def pedir_objeciones(
    db: Any,
    proceso: Any,
    usuario: Any,
    *,
    base: Optional[tuple[str, bytes]] = None,
    errores: Optional[tuple[str, str, bytes]] = None,
    ya_objetadas: Optional[bytes] = None,
    sacar_no_seleccionables: bool = False,
) -> dict[str, Any]:
    """Arma (o vuelve a armar) los OBJECIONES del paquete, por detrás.

    Con `base` (nombre, bytes) guarda la base nueva; con `errores` (lote, nombre, bytes)
    guarda el Excel de errores que devolvió DGH; con `ya_objetadas` (un TXT) suma esas
    facturas a las que no van (CO-22); con `sacar_no_seleccionables` queda la orden del
    auditor (DGH-01). Lanza `NoSePuedeObjetar` con lo que la pantalla debe decir."""
    from app.services import procesos_entrada as pe

    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeObjetar("El paquete todavía no está armado.")
    if not _reservar(proceso.id):
        raise NoSePuedeObjetar(
            "Ya se están armando los OBJECIONES de este paquete: espere a que terminen."
        )
    try:
        return _pedir_objeciones(
            db,
            proceso,
            usuario,
            base=base,
            errores=errores,
            ya_objetadas=ya_objetadas,
            sacar_no_seleccionables=sacar_no_seleccionables,
        )
    except BaseException:
        _soltar(proceso.id)
        raise


def _pedir_objeciones(
    db: Any,
    proceso: Any,
    usuario: Any,
    *,
    base: Optional[tuple[str, bytes]],
    errores: Optional[tuple[str, str, bytes]],
    ya_objetadas: Optional[bytes],
    sacar_no_seleccionables: bool,
) -> dict[str, Any]:
    from app.services import procesos_entrada as pe

    r = resumen_de(proceso)
    quien = pe._quien(usuario)
    rol = getattr(usuario, "rol", "") or ""
    notas: list[str] = []
    if base is not None:
        guardar_base(db, proceso, nombre=base[0], contenido=base[1], quien=f"la subió {quien}")
        notas.append("la base nueva")
    if ruta_de_la_base(proceso.codigo) is None:
        raise NoSePuedeObjetar(
            "Falta la base de DGH de las facturas del paquete: búsquela con el robot del PC o "
            "súbala. Sin base no se arma el OBJECIONES (CO-16)."
        )
    if ya_objetadas is not None:
        facturas = _facturas_del_texto(ya_objetadas)
        if not facturas:
            raise NoSePuedeObjetar("El TXT de facturas ya objetadas no trae ninguna factura.")
        n = _agregar_ya_objetadas(proceso.codigo, facturas)
        notas.append(f"{n} factura(s) más ya objetadas en DGH (CO-22)")
    registro: Optional[dict[str, Any]] = None
    if errores is not None:
        lote, nombre, contenido = errores
        lotes = {x["nombre"]: x for x in _objeciones_de(r).get("lotes") or []}
        if not lotes:
            raise NoSePuedeObjetar(
                "Primero se arman los OBJECIONES: los errores de DGH son de un lote que ya se "
                "cargó."
            )
        if lote not in lotes:
            raise NoSePuedeObjetar("Escoja de qué lote son los errores que devolvió DGH.")
        if not str(nombre).lower().endswith(".xlsx") or not contenido.startswith(b"PK"):
            raise NoSePuedeObjetar(
                "El archivo de errores es el Excel (.xlsx) que devuelve DGH al cargar el "
                "OBJECIONES."
            )
        if len(contenido) > MAX_BYTES_ERRORES:
            raise NoSePuedeObjetar("Ese Excel de errores pesa demasiado para ser el de DGH.")
        carpeta = carpeta_del_proceso(proceso.codigo) / CARPETA_ERRORES
        previos = sorted(carpeta.glob("*.xlsx")) if carpeta.is_dir() else []
        if len(previos) >= MAX_ARCHIVOS_ERRORES:
            raise NoSePuedeObjetar(
                f"Este paquete ya tiene {len(previos)} archivos de errores de DGH. Si siguen "
                "saliendo errores, hay algo que revisar antes de volver a subir."
            )
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta = carpeta / f"{len(previos) + 1:02d} {lote} {_nombre_seguro(nombre, 'ERRORES.xlsx')}"
        ruta.write_bytes(contenido)
        rel_obj = lotes[lote].get("objeciones")
        obj_lote = (
            carpeta_del_proceso(proceso.codigo) / CARPETA_OBJECIONES / rel_obj if rel_obj else None
        )
        try:
            leido = leer_errores_de_dgh(ruta, obj_lote)
        except NoSePuedeObjetar:
            ruta.unlink(missing_ok=True)
            raise
        if not any(leido[k] for k in leido):
            ruta.unlink(missing_ok=True)
            raise NoSePuedeObjetar(
                "Ese Excel no trae errores de DGH: suba el que devolvió DGH al cargar el "
                "OBJECIONES (hoja VALIDACIONIMPORTACION)."
            )
        if leido["ya_objetadas"]:
            _agregar_ya_objetadas(proceso.codigo, leido["ya_objetadas"])
        registro = {
            "archivo": ruta.name,
            "lote": lote,
            "subido_en": ahora_utc().isoformat(),
            "por": usuario.email,
            "no_asociados": len(leido["no_asociados"]),
            "no_seleccionables": len(leido["no_seleccionables"]),
            "ya_objetadas": len(leido["ya_objetadas"]) + leido["ya_sin_factura"],
            "de_valor": len(leido["de_valor"]),
            "otros": len(leido["otros"]),
            "ejemplos": (leido["no_asociados"][:3] + leido["otros"][:3])[:5],
        }
        notas.append(f"los errores de DGH del {lote} («{nombre}»)")
    orden: Optional[dict[str, Any]] = None
    if sacar_no_seleccionables and not r.get("orden_sacar_no_seleccionables"):
        orden = {"por": usuario.email, "en": ahora_utc().isoformat()}
        notas.append(
            "la orden de sacar las facturas que DGH «no deja seleccionar» (DGH-01, DGH-14)"
        )

    def marcar(x: dict[str, Any]) -> None:
        o = dict(_objeciones_de(x))
        o.update(
            {"estado": ARMANDO, "paso": "En cola…", "pedido_por": usuario.email, "error": None}
        )
        x["objeciones"] = o
        if registro:
            x.setdefault("errores_dgh", []).append(registro)
        if orden:
            x["orden_sacar_no_seleccionables"] = orden

    _cambiar_resumen(db, proceso, marcar)
    pe._evento(
        db,
        proceso,
        "PASO",
        f"{quien} pidió armar los OBJECIONES para DGH"
        + (f", con {', '.join(notas)}" if notas else "")
        + ".",
        email=usuario.email,
        rol=rol,
    )
    db.commit()
    lanzar_objeciones(proceso.id)
    return {"estado": ARMANDO, "errores": registro}


@dataclass(frozen=True)
class _Trabajo:
    """Un trabajo largo del paquete que corre por detrás (los OBJECIONES, el MASIVO)."""

    clave: str  # dónde queda en el resumen del proceso
    no_salio: str  # «No salieron los OBJECIONES», para el error
    que: str  # «los OBJECIONES», para el error inesperado
    carpeta: str  # la carpeta del proceso donde deja sus archivos
    prefijo_zip: str  # el de su ZIP, en la carpeta del proceso
    armar: Callable[[Any, Any, dict[str, Any], Callable[[str], None]], dict[str, Any]]
    al_terminar: Callable[[Any, Any, dict[str, Any]], None]


def _por_detras(proceso_id: int, trabajo: _Trabajo) -> None:
    """Corre un trabajo del paquete en el hilo actual, con su propia sesión: mientras
    avanza deja el paso en `resumen[clave]`, y al final su resultado (LISTO) o el error,
    que se dice en la página y en el historial (mandamiento 6)."""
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
        try:
            r = resumen_de(proceso)

            def avisar(texto: str) -> None:
                _cambiar_resumen(
                    db,
                    proceso,
                    lambda x: x.setdefault(trabajo.clave, {}).update(paso=texto[:200]),
                )

            o = trabajo.armar(db, proceso, r, avisar)
            o.update(
                {
                    "estado": LISTO,
                    "paso": None,
                    "error": None,
                    "armado_en": ahora_utc().isoformat(),
                    "segundos": round(time.monotonic() - inicio, 1),
                    "pedido_por": (r.get(trabajo.clave) or {}).get("pedido_por"),
                }
            )
            _cambiar_resumen(db, proceso, lambda x: x.__setitem__(trabajo.clave, o))
            trabajo.al_terminar(db, proceso, o)
            db.commit()
        except PaqueteInvalido as e:
            db.rollback()
            _fallo(db, proceso_id, trabajo, str(e))
        except Exception as e:  # noqa: BLE001 — se dice en el proceso, no se traga
            db.rollback()
            logger.error(
                f"[COOSALUD {trabajo.clave}] proceso {proceso_id} falló: {e}", exc_info=True
            )
            _fallo(
                db,
                proceso_id,
                trabajo,
                f"El motor no pudo terminar {trabajo.que}. El error quedó en el historial del "
                f"proceso ({type(e).__name__}).",
                f"{type(e).__name__}: {str(e)[:300]}",
            )
    finally:
        with pe._cerrojo:
            pe._corriendo.discard(proceso_id)
        db.close()


def _fallo(db: Any, proceso_id: int, trabajo: _Trabajo, mensaje: str, detalle: str = "") -> None:
    """Lo que quedó a medias se borra (no se baja un archivo de un armado que falló) y el
    error queda en el resumen y en el historial."""
    from app.models.db import ProcesoEntradaRecord
    from app.services import procesos_entrada as pe

    proceso = db.get(ProcesoEntradaRecord, proceso_id)
    if proceso is None:
        return
    carpeta = carpeta_del_proceso(proceso.codigo)
    # Un trabajo sin carpeta ni ZIP propios (lo de la bandeja, P-300) no borra nada: con la
    # carpeta vacía se iría la del paquete entero, y con el prefijo vacío todos sus ZIP.
    if trabajo.carpeta:
        shutil.rmtree(carpeta / trabajo.carpeta, ignore_errors=True)
    if trabajo.prefijo_zip:
        for viejo in carpeta.glob(f"{trabajo.prefijo_zip}*.zip"):
            viejo.unlink(missing_ok=True)

    def fallo(x: dict[str, Any]) -> None:
        antes = x.get(trabajo.clave) or {}
        x[trabajo.clave] = {
            "estado": FALLO,
            "paso": None,
            "error": mensaje,
            "pedido_por": antes.get("pedido_por"),
            **{k: antes[k] for k in ("fecha_cargue", "texto_calidad") if k in antes},
        }

    _cambiar_resumen(db, proceso, fallo)
    pe._evento(db, proceso, "ERROR", f"{trabajo.no_salio}: {detalle or mensaje}"[:400])
    db.commit()


def _lanzar(proceso_id: int, trabajo: _Trabajo) -> None:
    from app.services import procesos_entrada as pe

    with pe._cerrojo:
        pe._corriendo.add(proceso_id)
    threading.Thread(
        target=_por_detras,
        args=(proceso_id, trabajo),
        daemon=True,
        name=f"coosalud-{trabajo.clave}-{proceso_id}",
    ).start()


def _armar_objeciones_del_proceso(
    db: Any, proceso: Any, r: dict[str, Any], avisar: Callable[[str], None]
) -> dict[str, Any]:
    entrada = zip_guardado(proceso.codigo)
    base = ruta_de_la_base(proceso.codigo)
    if entrada is None:
        raise PaqueteInvalido("El ZIP de este paquete ya no está guardado: súbalo otra vez.")
    if base is None:
        raise PaqueteInvalido("Falta la base de DGH de las facturas del paquete (CO-16).")
    fecha = date.fromisoformat(str(r.get("fecha_cargue")))
    carpeta = carpeta_del_proceso(proceso.codigo)
    errores = (
        sorted((carpeta / CARPETA_ERRORES).glob("*.xlsx"))
        if (carpeta / CARPETA_ERRORES).is_dir()
        else []
    )
    o = armar_objeciones(
        entrada,
        base=base,
        fecha_cargue=fecha,
        salida=carpeta / CARPETA_OBJECIONES,
        errores=errores,
        ya_objetadas=_ya_objetadas(proceso.codigo),
        sacar_no_seleccionables=bool(r.get("orden_sacar_no_seleccionables")),
        codigo=proceso.codigo,
        avisar=avisar,
    )
    o.update(
        {
            "fecha_cargue": fecha.isoformat(),
            "base": {"nombre": base.name, "bytes": base.stat().st_size},
        }
    )
    return o


def _eventos_de_objeciones(db: Any, proceso: Any, o: dict[str, Any]) -> None:
    from app.services import procesos_entrada as pe

    con_archivo = [lo for lo in o["lotes"] if lo["objeciones"]]
    pe._evento(
        db,
        proceso,
        "PASO",
        f"OBJECIONES para DGH: {len(con_archivo)} archivo(s), "
        f"{_miles(sum(lo['filas'] for lo in con_archivo))} renglones, "
        f"{_miles(sum(lo['facturas'] for lo in con_archivo))} facturas, por "
        f"{_pesos(sum(lo['valor'] for lo in con_archivo))}, con la base «{o['base']['nombre']}». "
        f"No están en la base: {o['faltan']['facturas']} factura(s).",
    )
    pe._evento(
        db,
        proceso,
        "REGLAS",
        "Verificador de OBJECIONES: "
        + "; ".join(f"{lo['nombre']} {'VERDE' if lo['verde'] else 'ROJO'}" for lo in con_archivo)
        + ".",
    )


_OBJECIONES = _Trabajo(
    clave="objeciones",
    no_salio="No salieron los OBJECIONES",
    que="los OBJECIONES",
    carpeta=CARPETA_OBJECIONES,
    prefijo_zip="OBJECIONES COOSALUD ",
    armar=_armar_objeciones_del_proceso,
    al_terminar=_eventos_de_objeciones,
)


def correr_objeciones(proceso_id: int) -> None:
    """Arma los OBJECIONES de un paquete. Corre en un hilo, con su propia sesión."""
    _por_detras(proceso_id, _OBJECIONES)


def lanzar_objeciones(proceso_id: int) -> None:
    """Arma los OBJECIONES en un hilo aparte (la ruta contesta enseguida)."""
    _lanzar(proceso_id, _OBJECIONES)


def vista_de_objeciones(
    db: Any, proceso: Any, r: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """Lo de los OBJECIONES como lo muestra la pantalla: lo que hay, la base, el trabajo
    del robot del PC y los errores de DGH que se han subido. Si dice ARMANDO pero nadie
    lo está armando (el motor se reinició), se dice que se cortó."""
    from app.models.db import TrabajoBotRecord

    r = r if r is not None else resumen_de(proceso)
    o = dict(_objeciones_de(r))
    if o.get("estado") == ARMANDO and not _armando(proceso.id):
        o.update(
            estado=FALLO,
            paso=None,
            error="Se cortó mientras se armaba (el motor se reinició). Vuelva a armarlos.",
        )
    base = ruta_de_la_base(proceso.codigo)
    trabajo = None
    if r.get("trabajo_base_dgh"):
        t = db.get(TrabajoBotRecord, int(r["trabajo_base_dgh"]))
        if t is not None:
            trabajo = {
                "id": t.id,
                "estado": t.estado,
                "progreso": t.progreso,
                "error": t.error,
                "equipo": t.equipo,
            }
    return {
        **o,
        "base_actual": {"nombre": base.name, "bytes": base.stat().st_size} if base else None,
        "trabajo_base": trabajo,
        "errores_dgh": r.get("errores_dgh") or [],
        "orden_sacar_no_seleccionables": r.get("orden_sacar_no_seleccionables"),
        "ya_objetadas_total": len(_ya_objetadas(proceso.codigo)),
    }


def pedir_base_al_pc(db: Any, proceso: Any, usuario: Any) -> Any:
    """Le pide al robot del PC la base de DGH de las facturas del paquete (la cola de
    Robots). El robot la sube al motor y los OBJECIONES se arman solos."""
    from app.models.db import TrabajoBotRecord
    from app.services import bots_hus, cola_bots
    from app.services import procesos_entrada as pe

    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeObjetar("El paquete todavía no está armado.")
    facturas = facturas_del_paquete(proceso)
    if not facturas:
        raise NoSePuedeObjetar(
            "Este paquete no tiene la lista de facturas para buscar la base: vuelva a armarlo."
        )
    r = resumen_de(proceso)
    if r.get("trabajo_base_dgh"):
        t = db.get(TrabajoBotRecord, int(r["trabajo_base_dgh"]))
        if t is not None and t.estado in ("PENDIENTE", "RECLAMADO"):
            raise NoSePuedeObjetar(
                f"El robot del PC ya tiene ese trabajo (#{t.id}): espere a que termine."
            )
    bot = bots_hus.obtener(BOT_BASE_DGH)
    try:
        trabajo = cola_bots.encolar(
            db,
            bot,
            {"proceso": str(proceso.id)},
            usuario,
            progreso=f"En cola (base de DGH del paquete {proceso.codigo})",
        )
    except bots_hus.ParametrosInvalidos as e:
        raise NoSePuedeObjetar(str(e)) from e
    _cambiar_resumen(db, proceso, lambda x: x.__setitem__("trabajo_base_dgh", trabajo.id))
    pe._evento(
        db,
        proceso,
        "PASO",
        f"{pe._quien(usuario)} le pidió al robot del PC la base de DGH de las "
        f"{_miles(len(facturas))} facturas del paquete (trabajo #{trabajo.id}).",
        email=usuario.email,
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()
    return trabajo


def recibir_base_del_robot(db: Any, proceso_id: int, *, nombre: str, contenido: bytes) -> dict:
    """La base que subió el robot del PC. Si el paquete está quieto, se arman los
    OBJECIONES de una vez."""
    from app.models.db import ProcesoEntradaRecord
    from app.services import procesos_entrada as pe

    proceso = db.get(ProcesoEntradaRecord, proceso_id)
    if proceso is None or proceso.tipo_archivo != TIPO:
        raise LookupError("Ese proceso no es un paquete de COOSALUD.")
    guardar_base(db, proceso, nombre=nombre, contenido=contenido, quien="la buscó el robot del PC")
    if proceso.estado != pe.TERMINADO or not _reservar(proceso.id):
        return {"armando": False}

    def marcar(x: dict[str, Any]) -> None:
        o = dict(_objeciones_de(x))
        o.update(
            {"estado": ARMANDO, "paso": "En cola…", "pedido_por": "robot del PC", "error": None}
        )
        x["objeciones"] = o

    try:
        _cambiar_resumen(db, proceso, marcar)
    except BaseException:
        _soltar(proceso.id)
        raise
    lanzar_objeciones(proceso.id)
    return {"armando": True}


def archivo_de_objeciones(proceso: Any, ruta_relativa: str) -> Path:
    """Un archivo de los OBJECIONES, sin salirse de su carpeta. El OBJECIONES de un lote
    en ROJO no se entrega (CO-24). Lanza `LookupError` si no está."""
    o = _objeciones_de(resumen_de(proceso))
    if o.get("estado") != LISTO or _armando(proceso.id):
        raise NoSePuedeObjetar("Los OBJECIONES no están listos todavía.")
    raiz = (carpeta_del_proceso(proceso.codigo) / CARPETA_OBJECIONES).resolve()
    destino = (raiz / ruta_relativa).resolve()
    if raiz not in destino.parents or not destino.is_file():
        raise LookupError(ruta_relativa)
    rel = destino.relative_to(raiz).as_posix()
    for lo in o.get("lotes") or []:
        if lo.get("objeciones") == rel and not lo.get("verde"):
            raise NoSePuedeObjetar(
                f"El OBJECIONES del {lo['nombre']} dio ROJO en el verificador: no se descarga "
                "(CO-24). El detalle está en la página."
            )
    return destino


def zip_de_objeciones(proceso: Any) -> Path:
    o = _objeciones_de(resumen_de(proceso))
    if o.get("estado") != LISTO or _armando(proceso.id):
        raise NoSePuedeObjetar("Los OBJECIONES no están listos todavía.")
    nombre = str(o.get("zip") or "")
    ruta = carpeta_del_proceso(proceso.codigo) / nombre
    if not nombre.endswith(".zip") or "/" in nombre or not ruta.is_file():
        raise LookupError(nombre)
    return ruta


# ── Parte 4: el MASIVO para el Ing. y su correo (CO-25 a CO-30) ────────────
#
# Cuando los OBJECIONES ya entraron a DGH, se baja de DGH el export de SEGUIMIENTO
# (con ListadoConceptos.Oid) y se sube aquí. El motor arma el MASIVO con el código del
# robot de trámites (`respuesta_tramites_dgh.armar_masivo`): la respuesta de cada
# concepto sale de la misma función que armó la planilla de VCO y con la misma
# radicación de Cartera del paquete (CO-04, CO-25); valor aceptado 0 (CO-28); la calidad
# va dentro del lote y, a tiempo, sin respuesta médica (CO-29); de a 400 facturas, sin
# partir ninguna (CO-27). Cada archivo terminado se relee (CO-26) y el correo sale con el
# formato del MASIVO del Ing. del motor (CO-30, `masivo_del_ing.correo`).

CARPETA_SEGUIMIENTO = "SEGUIMIENTO DGH"
CARPETA_MASIVO = "MASIVO"
ARCHIVO_RADICACION = "RADICACION.json"
LEAME_MASIVO = "LEAME MASIVO.txt"
CORREO_MASIVO = "CORREO PARA EL ING.txt"
MAX_BYTES_EXPORT = 40 * 1024 * 1024
MAX_FACTURAS_MASIVO = 400  # CO-27
MAX_LETRAS_CALIDAD = 4000


def _guardar_control(ruta: Path, control: dict[str, tuple[object, Optional[int]]]) -> None:
    """La radicación de Cartera con que salió la planilla de VCO, para que el MASIVO use
    la misma (CO-25)."""
    datos = {
        f: [_a_date(rad).isoformat() if _a_date(rad) else None, dias]
        for f, (rad, dias) in control.items()
    }
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _leer_control(codigo: str) -> Optional[dict[str, tuple[Optional[date], Optional[int]]]]:
    ruta = carpeta_del_proceso(codigo) / ARCHIVO_RADICACION
    if not ruta.is_file():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {f: (date.fromisoformat(rad) if rad else None, dias) for f, (rad, dias) in datos.items()}


def ruta_del_export(codigo: str) -> Optional[Path]:
    carpeta = carpeta_del_proceso(codigo) / CARPETA_SEGUIMIENTO
    archivos = sorted(p for p in carpeta.iterdir() if p.is_file()) if carpeta.is_dir() else []
    return archivos[-1] if archivos else None


def _comprobar_masivo(
    ruta: Path,
    encabezado: list,
    fecha: date,
    esperados: int,
    oids: dict[str, str],
    facturas_en: dict[str, str],
) -> dict[str, Any]:
    """Relee un MASIVO terminado (CO-26 a CO-29): la hoja, las 38 columnas con las cuatro
    del cargue al final, cuántos renglones, el Oid lleno y sin repetir (tampoco entre
    archivos), la fecha del cargue, valor aceptado 0, RE9901 o RE9502 (en blanco solo la
    calidad a tiempo, CO-29), máximo 400 facturas y ninguna en dos archivos."""
    from app.services import masivo_del_ing as mdi

    coo = _importar("consolidar_coosalud")
    wb = load_workbook(ruta, read_only=True, data_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        hoja = ws.title
        filas = [list(f) for f in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    quejas: list[str] = []
    if hoja != mdi.HOJA:
        quejas.append(f"la hoja se llama «{hoja}» y no «{mdi.HOJA}»")
    cabeza = [("" if h is None else h) for h in (filas[0] if filas else [])]
    if cabeza != [("" if h is None else h) for h in encabezado] or cabeza[-4:] != list(
        mdi.COLS_NUEVAS
    ):
        quejas.append("el encabezado no es el del export más las cuatro columnas del cargue")
    if len(cabeza) != mdi.COLUMNAS_DEL_EXPORT + 4:
        quejas.append(f"tiene {len(cabeza)} columnas y el MASIVO lleva 38 (CO-26)")
    datos = filas[1:]
    if len(datos) != esperados:
        quejas.append(f"tiene {len(datos)} renglones y debían ser {esperados}")
    enc = [str(h or "").strip() for h in encabezado]
    i_oid, i_fac = enc.index(mdi.COL_OID), enc.index(mdi.COL_FACTURA)
    i_con = enc.index(mdi.COL_CONCEPTO)
    i_val = enc.index(mdi.COL_VALOR) if mdi.COL_VALOR in enc else None
    base = len(encabezado) - 4
    malos: Counter = Counter()
    facturas: set[str] = set()
    calidad_sin = 0
    valor = 0.0
    nombre = ruta.name
    for f in datos:
        f = (f + [None] * len(encabezado))[: len(encabezado)]
        oid = str(f[i_oid] or "").strip()
        factura = coo.norm_factura(f[i_fac])
        facturas.add(factura)
        if not oid:
            malos["renglones sin ListadoConceptos.Oid"] += 1
        elif oid in oids:
            malos["Oid repetidos"] += 1
        else:
            oids[oid] = nombre
        if facturas_en.setdefault(factura, nombre) != nombre:
            malos["facturas que también van en otro MASIVO"] += 1
        if coo.a_fecha(f[base]) != fecha:
            malos["renglones con otra FECHA DE CARGUE"] += 1
        if coo.a_numero(f[base + 2]) != 0:
            malos["renglones con VALOR ACEPTADO distinto de 0 (CO-28)"] += 1
        codigo = str(f[base + 1] or "").strip().upper()
        observacion = str(f[base + 3] or "").strip()
        if not codigo:
            if str(f[i_con] or "").strip().upper().startswith("CL") and not observacion:
                calidad_sin += 1
            else:
                malos["conceptos sin respuesta que no son de calidad"] += 1
        elif codigo not in mdi.CODIGOS_SIN_ACEPTAR:
            malos[f"renglones con el código {codigo}"] += 1
        elif not observacion:
            malos["renglones con código y sin OBSERVACION"] += 1
        if i_val is not None:
            valor += coo.a_numero(f[i_val]) or 0.0
    if len(facturas) > MAX_FACTURAS_MASIVO:
        quejas.append(f"lleva {len(facturas)} facturas y el tope es {MAX_FACTURAS_MASIVO} (CO-27)")
    quejas += [f"{n} {que}" for que, n in malos.items()]
    return {
        "nombre": nombre,
        "facturas": len(facturas),
        "conceptos": len(datos),
        "valor": round(valor, 2),
        "calidad_sin_respuesta": calidad_sin,
        "verde": not quejas,
        "quejas": quejas[:20],
    }


def armar_masivo(
    zip_path: Path,
    *,
    export: Path,
    control: dict[str, tuple[object, Optional[int]]],
    fecha_cargue: date,
    salida: Path,
    texto_calidad: Optional[str] = None,
    codigo: str = "",
    avisar: Callable[[str], None] = lambda _t: None,
) -> dict[str, Any]:
    """Arma en `salida` el MASIVO del paquete, lo relee y deja el correo. Devuelve el
    resumen. Lanza `PaqueteInvalido` con un mensaje para la pantalla."""
    from app.services import masivo_del_ing as mdi

    coo = _importar("consolidar_coosalud")
    org = _importar("organizar_cargue_masivo_coosalud")
    rtd = _importar("respuesta_tramites_dgh")
    trabajo = Path(tempfile.mkdtemp(prefix="masivo_coosalud_"))
    try:
        shutil.rmtree(salida, ignore_errors=True)
        salida.mkdir(parents=True, exist_ok=True)
        # El export, con el lector del MASIVO del Ing. del motor (CO-26): sin el Oid no sirve.
        try:
            leido = mdi.leer_export(export.read_bytes())
        except mdi.SinElExport as e:
            raise PaqueteInvalido(str(e)) from e
        avisar("Organizando el ZIP del portal…")
        lotes = _lotes_del_zip(coo, org, zip_path, trabajo, avisar)
        filas: list[list] = []
        for _n, d in lotes:
            proyectadas = rtd._proyectar_glosas(d["h_glosas"], d["f_glosas"])
            if proyectadas is None:
                raise PaqueteInvalido(
                    "Los archivos de GLOSAS del portal no traen la factura, el código, la "
                    "justificación y el valor de cada glosa."
                )
            filas += proyectadas
        # CO-04: solo la radicación del hospital; la factura sin ella no va en el MASIVO.
        radicacion_h = {f: rad for f, (rad, _dias) in control.items() if rad is not None}
        if not radicacion_h:
            raise PaqueteInvalido(
                "Sin la radicación de Cartera no sale el MASIVO (CO-04, CO-25): vuelva a armar "
                "el paquete con la hoja GLOSAS_Y_DEVOLUCIONES."
            )
        glosas = rtd.respuestas_por_factura(filas, radicacion_h, control)
        avisar("Armando el MASIVO con la respuesta de cada concepto…")
        etiqueta = fecha_cargue.strftime("%d%m%Y")
        try:
            r = rtd.armar_masivo(
                export,
                radicacion_h,
                fecha_cargue,
                salida / f"MASIVO COOSALUD {etiqueta}.xlsx",
                max_facturas=MAX_FACTURAS_MASIVO,
                glosas=glosas,
                texto_calidad=texto_calidad or None,
            )
        except ValueError as e:
            raise PaqueteInvalido(str(e)) from e
        fuera = Counter(str(x[6]) for x in r["fuera"])
        if not r["archivos"]:
            raise PaqueteInvalido(
                "Ningún concepto del export es de este paquete: "
                + "; ".join(f"{n} {m.lower()}" for m, n in fuera.most_common(4))
                + ". ¿Es el export de SEGUIMIENTO de estas facturas, bajado después del cargue "
                "de los OBJECIONES?"
            )
        avisar("Revisando cada MASIVO terminado…")
        oids: dict[str, str] = {}
        facturas_en: dict[str, str] = {}
        archivos = [
            {
                **_comprobar_masivo(
                    ruta, r["encabezado"], fecha_cargue, n_filas, oids, facturas_en
                ),
                "ruta": ruta.relative_to(salida).as_posix(),
            }
            for ruta, _n_fact, n_filas in r["archivos"]
        ]
        verde = all(a["verde"] for a in archivos)
        correo = mdi.correo(
            "COOSALUD",
            [(a["nombre"], a["facturas"], a["conceptos"], a["valor"]) for a in archivos],
        )
        if verde:
            (salida / CORREO_MASIVO).write_text(correo + "\n", encoding="utf-8")
        o: dict[str, Any] = {
            "archivos": archivos,
            "verde": verde,
            "facturas": sum(a["facturas"] for a in archivos),
            "conceptos": sum(a["conceptos"] for a in archivos),
            "valor": round(sum(a["valor"] for a in archivos), 2),
            "extemporaneas": r["n_ext"],
            "a_tiempo": r["n_ok"],
            "calidad_sin_respuesta": sum(a["calidad_sin_respuesta"] for a in archivos),
            "revisar": dict(Counter(str(x[6]) for x in r["revisar"]).most_common(8)),
            "no_van": dict(fuera.most_common(8)),
            "revisar_archivo": r["rev"].relative_to(salida).as_posix() if r["rev"] else None,
            "correo": correo,
            "avisos_del_export": list(leido.avisos)[:10],
            "oids": sorted(oids),
        }
        o["leame"] = _escribir_leame_masivo(salida, codigo, fecha_cargue, o)
        o["zip"] = _empacar_masivo(salida, codigo, fecha_cargue, archivos)
        return o
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)


def _escribir_leame_masivo(salida: Path, codigo: str, fecha: date, o: dict[str, Any]) -> str:
    lineas = [
        f"MASIVO PARA EL ING. NELSON — PAQUETE COOSALUD ({codigo or 'sin código'})",
        "",
        "QUÉ ES. El cargue masivo del trámite de las objeciones de COOSALUD en DGH: el export de",
        "SEGUIMIENTO tal cual, con las cuatro columnas del cargue (CO-26). La respuesta de cada",
        "concepto sale de la misma regla que armó la planilla de VCO, con la radicación de Cartera",
        "del paquete (CO-04, CO-25). Nada de esto se mandó: el correo va listo para copiar.",
        "",
        f"FECHA DE CARGUE: {fecha:%d/%m/%Y} · VALOR ACEPTADO: 0 en todos los renglones (CO-28).",
        f"Extemporáneas (RE9502): {_miles(o['extemporaneas'])} · A tiempo (RE9901): "
        f"{_miles(o['a_tiempo'])}.",
        "",
        "LOS ARCHIVOS (máximo 400 facturas cada uno, sin partir ninguna, CO-27):",
    ]
    for a in o["archivos"]:
        lineas.append(
            f"- {a['nombre']}: {_miles(a['facturas'])} facturas, {_miles(a['conceptos'])} ítems, "
            f"{_pesos(a['valor'])}. "
            + ("Revisado: VERDE." if a["verde"] else "ROJO: NO SE MANDA. " + "; ".join(a["quejas"]))
        )
    if o["calidad_sin_respuesta"]:
        lineas += [
            "",
            f"CALIDAD A TIEMPO SIN RESPUESTA (CO-29): {_miles(o['calidad_sin_respuesta'])} "
            "concepto(s). Van dentro del lote, sin",
            "respuesta médica; las contestan las médicas (P-10).",
        ]
    if o["no_van"]:
        lineas += ["", "LO QUE NO VA EN EL MASIVO (hoja NO_VAN_EN_EL_MASIVO del REVISAR):"]
        lineas += [f"- {m}: {_miles(n)} concepto(s)" for m, n in o["no_van"].items()]
    lineas += [
        "",
        "CÓMO SE COMPROBÓ. Cada archivo terminado se volvió a leer: la hoja, las 38 columnas, el",
        "Oid lleno y sin repetir (tampoco entre archivos), la fecha del cargue, el valor aceptado",
        "en 0 y RE9901 o RE9502 en cada renglón (en blanco solo la calidad a tiempo).",
    ]
    if o["verde"]:
        lineas += ["", "===== EL CORREO (CO-30) =====", o["correo"]]
    (salida / LEAME_MASIVO).write_text("\r\n".join(lineas) + "\r\n", encoding="utf-8")
    return LEAME_MASIVO


def _empacar_masivo(salida: Path, codigo: str, fecha: date, archivos: list[dict[str, Any]]) -> str:
    """El ZIP del MASIVO: todo menos un archivo en ROJO."""
    rojos = {a["ruta"] for a in archivos if not a["verde"]}
    for viejo in salida.parent.glob("MASIVO COOSALUD *.zip"):
        viejo.unlink(missing_ok=True)
    nombre = f"MASIVO COOSALUD {fecha:%d-%m-%Y} {codigo}".strip() + ".zip"
    with zipfile.ZipFile(salida.parent / nombre, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(salida.rglob("*")):
            rel = p.relative_to(salida).as_posix()
            if p.is_file() and rel not in rojos:
                zf.write(p, rel)
    return nombre


def _en_la_bandeja(db: Any, oids: Iterable[str]) -> dict[str, Any]:
    """Cómo están en la bandeja del motor los conceptos del MASIVO (P-300): solo se
    cuenta, no se cambia nada."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord
    from app.services import avance_del_libro
    from app.services import masivo_del_ing as mdi

    pedidos = sorted({o for o in oids if o})
    forma_de = {f: o for o in pedidos for f in mdi._formas(o)}
    glosa_de: dict[str, int] = {}
    for trozo in mdi._trozos(sorted(forma_de)):
        for c in db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.oid_dgh.in_(trozo)):
            oid = forma_de.get(str(c.oid_dgh or "").strip())
            if oid:
                glosa_de.setdefault(oid, c.glosa_id)
    grupos: Counter = Counter()
    ids = sorted(set(glosa_de.values()))
    estado_de: dict[int, str] = {}
    for trozo in mdi._trozos(ids):
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(trozo)):
            estado_de[g.id] = avance_del_libro.grupo_de(
                g.estado,
                g.workflow_state,
                getattr(g, "veredicto_radicar", None),
                avance_del_libro.es_escrito(g.dictamen),
            )
    for oid, gid in glosa_de.items():
        grupos[estado_de.get(gid, "cerrada")] += 1
    return {"conceptos": len(pedidos), "en_la_bandeja": len(glosa_de), "grupos": dict(grupos)}


def pedir_masivo(
    db: Any,
    proceso: Any,
    usuario: Any,
    *,
    export: Optional[tuple[str, bytes]] = None,
    fecha_cargue: date,
    texto_calidad: Optional[str] = None,
) -> dict[str, Any]:
    """Arma (o vuelve a armar) el MASIVO del paquete por detrás, con el export de
    SEGUIMIENTO que se suba o el que ya está. Lanza `NoSePuedeObjetar` con lo que la
    pantalla debe decir."""
    from app.services import masivo_del_ing as mdi
    from app.services import procesos_entrada as pe

    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeObjetar("El paquete todavía no está armado.")
    if not _reservar(proceso.id):
        raise NoSePuedeObjetar("El motor está trabajando en este paquete: espere a que termine.")
    try:
        texto = " ".join((texto_calidad or "").split())
        if len(texto) > MAX_LETRAS_CALIDAD:
            raise NoSePuedeObjetar(
                f"El texto para la calidad pasa de {_miles(MAX_LETRAS_CALIDAD)} letras."
            )
        if _leer_control(proceso.codigo) is None:
            raise NoSePuedeObjetar(
                "Este paquete se armó antes de que el motor guardara su radicación de Cartera: "
                "oprima «Volver a armar» y después arme el MASIVO."
            )
        quien = pe._quien(usuario)
        if export is not None:
            nombre, contenido = export
            if not str(nombre).lower().endswith(".xlsx") or not contenido.startswith(b"PK"):
                raise NoSePuedeObjetar(
                    "El export de SEGUIMIENTO es el Excel (.xlsx) que se baja de DGH, con "
                    "ListadoConceptos.Oid."
                )
            if len(contenido) > MAX_BYTES_EXPORT:
                raise NoSePuedeObjetar("Ese export pesa demasiado para ser el de un paquete.")
            try:
                mdi.leer_export(contenido)
            except mdi.SinElExport as e:
                raise NoSePuedeObjetar(str(e)) from e
            carpeta = carpeta_del_proceso(proceso.codigo) / CARPETA_SEGUIMIENTO
            shutil.rmtree(carpeta, ignore_errors=True)
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / _nombre_seguro(nombre, "SEGUIMIENTO.xlsx")).write_bytes(contenido)
        if ruta_del_export(proceso.codigo) is None:
            raise NoSePuedeObjetar(
                "Suba el export de SEGUIMIENTO de DGH (con ListadoConceptos.Oid), bajado después "
                "del cargue de los OBJECIONES (CO-26)."
            )

        def marcar(x: dict[str, Any]) -> None:
            x["masivo"] = {
                "estado": ARMANDO,
                "paso": "En cola…",
                "pedido_por": usuario.email,
                "error": None,
                "fecha_cargue": fecha_cargue.isoformat(),
                "texto_calidad": texto or None,
            }

        _cambiar_resumen(db, proceso, marcar)
        pe._evento(
            db,
            proceso,
            "PASO",
            f"{quien} pidió armar el MASIVO para el Ing., con fecha de cargue "
            f"{fecha_cargue:%d/%m/%Y}"
            + (f" y el export «{export[0]}»" if export else "")
            + (" y un texto para la calidad a tiempo (P-10)" if texto else "")
            + ".",
            email=usuario.email,
            rol=getattr(usuario, "rol", "") or "",
        )
        db.commit()
    except BaseException:
        _soltar(proceso.id)
        raise
    lanzar_masivo(proceso.id)
    return {"estado": ARMANDO}


def _armar_masivo_del_proceso(
    db: Any, proceso: Any, r: dict[str, Any], avisar: Callable[[str], None]
) -> dict[str, Any]:
    entrada = zip_guardado(proceso.codigo)
    export = ruta_del_export(proceso.codigo)
    control = _leer_control(proceso.codigo)
    if entrada is None:
        raise PaqueteInvalido("El ZIP de este paquete ya no está guardado: súbalo otra vez.")
    if export is None or control is None:
        raise PaqueteInvalido("Falta el export de SEGUIMIENTO o la radicación del paquete.")
    m = r.get("masivo") or {}
    fecha = date.fromisoformat(str(m.get("fecha_cargue")))
    o = armar_masivo(
        entrada,
        export=export,
        control=control,
        fecha_cargue=fecha,
        salida=carpeta_del_proceso(proceso.codigo) / CARPETA_MASIVO,
        texto_calidad=m.get("texto_calidad"),
        codigo=proceso.codigo,
        avisar=avisar,
    )
    avisar("Mirando cómo están esos conceptos en la bandeja…")
    o["bandeja"] = _en_la_bandeja(db, o.pop("oids"))
    o.update(
        {
            "fecha_cargue": fecha.isoformat(),
            "texto_calidad": m.get("texto_calidad"),
            "export": {"nombre": export.name, "bytes": export.stat().st_size},
        }
    )
    return o


def _eventos_del_masivo(db: Any, proceso: Any, o: dict[str, Any]) -> None:
    from app.services import procesos_entrada as pe

    pe._evento(
        db,
        proceso,
        "PASO",
        f"MASIVO para el Ing.: {len(o['archivos'])} archivo(s), {_miles(o['facturas'])} facturas, "
        f"{_miles(o['conceptos'])} ítems, por {_pesos(o['valor'])}. RE9502 "
        f"{_miles(o['extemporaneas'])}, RE9901 {_miles(o['a_tiempo'])}, calidad a tiempo sin "
        f"respuesta {_miles(o['calidad_sin_respuesta'])}.",
    )
    pe._evento(
        db,
        proceso,
        "REGLAS",
        "Revisión del MASIVO: "
        + "; ".join(f"{a['nombre']} {'VERDE' if a['verde'] else 'ROJO'}" for a in o["archivos"])
        + ".",
    )


_MASIVO = _Trabajo(
    clave="masivo",
    no_salio="No salió el MASIVO",
    que="el MASIVO",
    carpeta=CARPETA_MASIVO,
    prefijo_zip="MASIVO COOSALUD ",
    armar=_armar_masivo_del_proceso,
    al_terminar=_eventos_del_masivo,
)


def correr_masivo(proceso_id: int) -> None:
    """Arma el MASIVO de un paquete. Corre en un hilo, con su propia sesión."""
    _por_detras(proceso_id, _MASIVO)


def lanzar_masivo(proceso_id: int) -> None:
    """Arma el MASIVO en un hilo aparte (la ruta contesta enseguida)."""
    _lanzar(proceso_id, _MASIVO)


def vista_del_masivo(proceso: Any, r: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """El MASIVO como lo muestra la pantalla. Si dice ARMANDO pero nadie lo está armando
    (el motor se reinició), se dice que se cortó."""
    r = r if r is not None else resumen_de(proceso)
    m = dict(r.get("masivo") or {})
    if m.get("estado") == ARMANDO and not _armando(proceso.id):
        m.update(
            estado=FALLO,
            paso=None,
            error="Se cortó mientras se armaba (el motor se reinició). Vuelva a armarlo.",
        )
    export = ruta_del_export(proceso.codigo)
    m["export_actual"] = {"nombre": export.name, "bytes": export.stat().st_size} if export else None
    m["con_radicacion"] = (carpeta_del_proceso(proceso.codigo) / ARCHIVO_RADICACION).is_file()
    return m


def archivo_del_masivo(proceso: Any, ruta_relativa: str) -> Path:
    """Un archivo del MASIVO, sin salirse de su carpeta. Un MASIVO en ROJO no se entrega.
    Lanza `LookupError` si no está."""
    m = resumen_de(proceso).get("masivo") or {}
    if m.get("estado") != LISTO or _armando(proceso.id):
        raise NoSePuedeObjetar("El MASIVO no está listo todavía.")
    raiz = (carpeta_del_proceso(proceso.codigo) / CARPETA_MASIVO).resolve()
    destino = (raiz / ruta_relativa).resolve()
    if raiz not in destino.parents or not destino.is_file():
        raise LookupError(ruta_relativa)
    rel = destino.relative_to(raiz).as_posix()
    for a in m.get("archivos") or []:
        if a.get("ruta") == rel and not a.get("verde"):
            raise NoSePuedeObjetar(
                f"El {a['nombre']} salió en ROJO en la revisión: no se manda. El detalle está "
                "en la página."
            )
    return destino


def zip_del_masivo(proceso: Any) -> Path:
    m = resumen_de(proceso).get("masivo") or {}
    if m.get("estado") != LISTO or _armando(proceso.id):
        raise NoSePuedeObjetar("El MASIVO no está listo todavía.")
    nombre = str(m.get("zip") or "")
    ruta = carpeta_del_proceso(proceso.codigo) / nombre
    if not nombre.endswith(".zip") or "/" in nombre or not ruta.is_file():
        raise LookupError(nombre)
    return ruta


# ── Parte 5: el GI y su carpeta (CO-31) ────────────────────────────────────
#
# Cuando el robot de VCO terminó, el gestor escribe el GI (G-19: el que él da). El motor
# arma el Excel de entrada del robot del GI con lo del paquete, como el de las 808 del
# 09-11 (hoja INICIAL y hoja LEEME), y le pide al robot del PC
# (`tools/armar_gi_notificacion.py --proceso N --gi-coosalud GI`) que ponga el GI, arme
# `<GI>\SOPORTES\` con los pantallazos de cierre de VCO y el `<GI>.pdf` en Documentos, y le
# devuelva el control: qué facturas quedaron con pantallazo y cuáles sin él. La copia en Z:
# espera la ruta del mes (P-12).

BOT_GI = "coosalud-gi"
CARPETA_GI = "GI"
ARCHIVO_FACTURAS = "FACTURAS.json"
#: El RESPONSABLE de las filas del Excel: el robot trabaja solo las de ese responsable
#: (`armar_gi_notificacion.RESPONSABLE_DEL_MOTOR`).
RESPONSABLE_GI = "PAQUETE COOSALUD"
COLS_GI = [
    "RESPONSABLE",
    "EMPRESA",
    "NUMERO DE FACTURA",
    "FECHA DE RADICACION",
    "FECHA NOTIFICACION OBJECION",
    "CONSECUTIVO DGH",
    "VALOR",
    "CONSECUTIVO GI",
    "FECHA NOTIFICACION ENTIDAD",
    "MEDIO DE NOTIFICACION",
    "CODIGO RESPUESTA",
    "GLOSAS",
    "LISTA VCO",
]


def _guardar_facturas(ruta: Path, datos: dict[str, dict[str, Any]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _leer_facturas(codigo: str) -> Optional[dict[str, dict[str, Any]]]:
    ruta = carpeta_del_proceso(codigo) / ARCHIVO_FACTURAS
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else None


def _consecutivos_dgh(codigo: str) -> dict[str, str]:
    """El consecutivo del trámite de cada factura, del export de SEGUIMIENTO de DGH que se
    subió para el MASIVO (si se subió)."""
    from app.services import masivo_del_ing as mdi

    export = ruta_del_export(codigo)
    if export is None:
        return {}
    coo = _importar("consolidar_coosalud")
    try:
        leido = mdi.leer_export(export.read_bytes())
    except mdi.SinElExport:
        return {}
    salida: dict[str, str] = {}
    for r in leido.renglones:
        if r.consecutivo and not r.anulada:
            salida.setdefault(coo.norm_factura(r.factura), r.consecutivo)
    return salida


def excel_del_gi(proceso: Any) -> tuple[Path, dict[str, int]]:
    """El Excel de entrada del robot del GI (CO-31), con las facturas del paquete que se
    contestaron en VCO. Las que no tienen radicación de Cartera no van: no se contestaron."""
    coo = _importar("consolidar_coosalud")
    facturas = _leer_facturas(proceso.codigo)
    control = _leer_control(proceso.codigo)
    if facturas is None or control is None:
        raise NoSePuedeObjetar(
            "Este paquete se armó antes de que el motor guardara lo de cada factura: oprima "
            "«Volver a armar» y después pida la carpeta del GI."
        )
    r = resumen_de(proceso)
    fecha = date.fromisoformat(str(r.get("fecha_cargue")))
    consecutivos = _consecutivos_dgh(proceso.codigo)
    orden = _orden_de_factura(coo)
    van = sorted((f for f, x in facturas.items() if not x.get("sin_radicacion")), key=orden)
    fuera = sorted((f for f, x in facturas.items() if x.get("sin_radicacion")), key=orden)
    if not van:
        raise NoSePuedeObjetar(
            "Ninguna factura del paquete tiene la radicación de Cartera: no se contestó "
            "ninguna en VCO, y no hay a qué ponerle GI."
        )
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(COLS_GI)
    for f in van:
        x = facturas[f]
        rad = (control.get(f) or (None, None))[0]
        glosa = date.fromisoformat(x["ultima_glosa"]) if x.get("ultima_glosa") else None
        ws.append(
            [
                RESPONSABLE_GI,
                "COOSALUD EPS",
                coo.factura_dgh(f),
                datetime.combine(rad, datetime.min.time()) if rad else None,
                datetime.combine(glosa, datetime.min.time()) if glosa else None,
                consecutivos.get(f),
                x.get("valor"),
                None,
                None,
                None,
                x.get("codigo") or None,
                x.get("glosas"),
                f"LISTA {x['lista']}" if x.get("lista") else None,
            ]
        )
    for fila in ws.iter_rows(min_row=2):
        for i in (3, 4):
            fila[i].number_format = "dd/mm/yyyy"
        fila[6].number_format = "#,##0"
    _ancho(ws, COLS_GI)
    ws.freeze_panes = "A2"
    leeme = wb.create_sheet("LEEME")
    for linea in [
        f"EXCEL DE ENTRADA DEL GI — PAQUETE COOSALUD {fecha:%d-%m-%Y} ({proceso.codigo})",
        "",
        "Lo armó el motor con lo del paquete, para el robot del GI (armar_gi_notificacion.py),",
        "como el de las 808 facturas del 09-11 (CO-31). La hoja INICIAL trae una fila por factura",
        "contestada en VCO; el robot pone el GI, la fecha del pantallazo de cierre y PLATAFORMA.",
        "",
        f"FACTURAS: {_miles(len(van))}. VALOR: el glosado de cada factura, la suma de su DETALLE",
        "de VCO (no glosa por glosa, que cuenta dos veces el servicio con dos glosas).",
        "FECHA DE RADICACION: la del hospital, de la hoja de Cartera con que salió la planilla",
        "(CO-04). FECHA NOTIFICACION OBJECION: la de la última glosa de la factura; el robot",
        "toma el primer pantallazo de cierre desde esa fecha.",
        "CONSECUTIVO DGH: del export de SEGUIMIENTO de DGH, si se subió para el MASIVO"
        + (f" ({_miles(len(consecutivos))} facturas)." if consecutivos else ": no se subió."),
        "CODIGO RESPUESTA y LISTA VCO: lo que fue a VCO y en qué lista del robot iba.",
    ] + (
        [
            "",
            f"NO VAN ({_miles(len(fuera))}): no tienen la radicación de Cartera y no se "
            "contestaron en VCO:",
            ", ".join(coo.factura_dgh(f) for f in fuera[:40]) + (" …" if len(fuera) > 40 else ""),
        ]
        if fuera
        else []
    ):
        leeme.append([linea])
    leeme.column_dimensions["A"].width = 100
    carpeta = carpeta_del_proceso(proceso.codigo) / CARPETA_GI
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{len(van)} FACTURAS COOSALUD {fecha:%d-%m-%Y}.xlsx"
    wb.save(ruta)
    return ruta, {
        "facturas": len(van),
        "sin_radicacion": len(fuera),
        "con_consecutivo": sum(1 for f in van if f in consecutivos),
    }


def pedir_gi(db: Any, proceso: Any, usuario: Any, gi_texto: str) -> Any:
    """Arma el Excel del GI y le pide al robot del PC la carpeta (cola de Robots, ficha
    «coosalud-gi»). Lanza `NoSePuedeObjetar` con lo que la pantalla debe decir."""
    from app.models.db import TrabajoBotRecord
    from app.services import bots_hus, carpeta_del_gi, cola_bots
    from app.services import procesos_entrada as pe

    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeObjetar("El paquete todavía no está armado.")
    try:
        gi = carpeta_del_gi.consecutivo_valido(gi_texto)
    except carpeta_del_gi.DatoMalo as e:
        raise NoSePuedeObjetar(str(e)) from e
    r = resumen_de(proceso)
    if r.get("trabajo_gi"):
        t = db.get(TrabajoBotRecord, int(r["trabajo_gi"]))
        if t is not None and t.estado in ("PENDIENTE", "RECLAMADO"):
            raise NoSePuedeObjetar(
                f"El robot del PC ya tiene la carpeta del GI (trabajo #{t.id}): espere a que "
                "termine."
            )
    ruta, cifras = excel_del_gi(proceso)
    bot = bots_hus.obtener(BOT_GI)
    try:
        trabajo = cola_bots.encolar(
            db,
            bot,
            {"proceso": str(proceso.id), "gi": gi},
            usuario,
            progreso=f"En cola (la carpeta del {gi}, paquete {proceso.codigo})",
        )
    except bots_hus.ParametrosInvalidos as e:
        raise NoSePuedeObjetar(str(e)) from e

    def marcar(x: dict[str, Any]) -> None:
        x["gi"] = {
            "gi": gi,
            "excel": ruta.name,
            **cifras,
            "pedido_por": usuario.email,
            "pedido_en": ahora_utc().isoformat(),
            "resultado": None,
        }
        x["trabajo_gi"] = trabajo.id

    _cambiar_resumen(db, proceso, marcar)
    pe._evento(
        db,
        proceso,
        "PASO",
        f"{pe._quien(usuario)} dio el {gi} para {_miles(cifras['facturas'])} facturas del paquete "
        f"y le pidió al robot del PC su carpeta (trabajo #{trabajo.id}).",
        email=usuario.email,
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()
    return trabajo


def ruta_del_excel_del_gi(proceso: Any) -> Optional[Path]:
    g = resumen_de(proceso).get("gi") or {}
    ruta = carpeta_del_proceso(proceso.codigo) / CARPETA_GI / str(g.get("excel") or "")
    return ruta if g.get("excel") and ruta.is_file() else None


def _leer_control_del_gi(ruta: Path) -> dict[str, Any]:
    """Lo que dice el control del robot del GI: con y sin pantallazo, y qué revisar."""
    wb = load_workbook(ruta, read_only=True, data_only=True)
    con = sin = revisar = 0
    sin_lista: list[str] = []
    try:
        for ws in wb.worksheets:
            filas = ws.iter_rows(values_only=True)
            enc = [str(c or "").strip().upper() for c in next(filas, ())]
            if "ESTADO" not in enc or "FACTURA" not in enc:
                continue
            i_e, i_f = enc.index("ESTADO"), enc.index("FACTURA")
            i_o = enc.index("OBSERVACION") if "OBSERVACION" in enc else None
            for f in filas:
                if not f or len(f) <= max(i_e, i_f):
                    continue
                estado = str(f[i_e] or "").strip().upper()
                if estado == "CON EVIDENCIA":
                    con += 1
                elif estado == "SIN EVIDENCIA":
                    sin += 1
                    sin_lista.append(str(f[i_f] or "").strip())
                if i_o is not None and i_o < len(f) and str(f[i_o] or "").strip():
                    revisar += 1
    finally:
        wb.close()
    return {"con": con, "sin": sin, "sin_lista": sin_lista[:60], "revisar": revisar}


def recibir_gi_del_robot(
    db: Any,
    proceso_id: int,
    *,
    gi: str,
    carpeta_pc: str,
    pdf: str,
    control: Optional[tuple[str, bytes]],
    excel: Optional[tuple[str, bytes]] = None,
) -> dict[str, Any]:
    """Lo que devolvió el robot del GI: el control y el Excel con el GI puesto."""
    from app.models.db import ProcesoEntradaRecord
    from app.services import procesos_entrada as pe

    if control is None:
        raise NoSePuedeObjetar("Falta el control del GI que arma el robot.")
    proceso = db.get(ProcesoEntradaRecord, proceso_id)
    if proceso is None or proceso.tipo_archivo != TIPO:
        raise LookupError("Ese proceso no es un paquete de COOSALUD.")
    g = resumen_de(proceso).get("gi") or {}
    if str(g.get("gi") or "") != gi:
        raise NoSePuedeObjetar(f"El {gi} no es el que se pidió para este paquete.")
    carpeta = carpeta_del_proceso(proceso.codigo) / CARPETA_GI
    carpeta.mkdir(parents=True, exist_ok=True)
    destinos: dict[str, str] = {}
    for clave, archivo in (("control", control), ("excel_gi", excel)):
        if archivo is None:
            continue
        nombre, contenido = archivo
        if not contenido.startswith(b"PK"):
            raise NoSePuedeObjetar(f"«{nombre}» no es un Excel.")
        destino = carpeta / _nombre_seguro(nombre, f"{clave}.xlsx")
        destino.write_bytes(contenido)
        destinos[clave] = destino.name
    leido = _leer_control_del_gi(carpeta / destinos["control"])
    resultado = {
        **leido,
        "carpeta_pc": carpeta_pc[:400],
        "pdf": pdf[:200],
        **destinos,
        "recibido_en": ahora_utc().isoformat(),
    }
    _cambiar_resumen(db, proceso, lambda x: x.setdefault("gi", {}).update(resultado=resultado))
    pe._evento(
        db,
        proceso,
        "PASO",
        f"El robot del PC armó la carpeta del {gi}: {_miles(leido['con'])} factura(s) con "
        f"pantallazo de cierre y {_miles(leido['sin'])} sin él"
        + (f"; {_miles(leido['revisar'])} para revisar" if leido["revisar"] else "")
        + f". Quedó en {carpeta_pc[:200]}.",
    )
    db.commit()
    return resultado


def vista_del_gi(db: Any, proceso: Any, r: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    from app.models.db import TrabajoBotRecord

    r = r if r is not None else resumen_de(proceso)
    g = dict(r.get("gi") or {})
    if r.get("trabajo_gi"):
        t = db.get(TrabajoBotRecord, int(r["trabajo_gi"]))
        if t is not None:
            g["trabajo"] = {
                "id": t.id,
                "estado": t.estado,
                "progreso": t.progreso,
                "error": t.error,
            }
    g["con_facturas"] = (carpeta_del_proceso(proceso.codigo) / ARCHIVO_FACTURAS).is_file()
    return g


def archivo_del_gi(proceso: Any, ruta_relativa: str) -> Path:
    """Un archivo del GI en el motor (el Excel de entrada, el control o el Excel con el
    GI), sin salirse de su carpeta. Lanza `LookupError` si no está."""
    raiz = (carpeta_del_proceso(proceso.codigo) / CARPETA_GI).resolve()
    destino = (raiz / ruta_relativa).resolve()
    if raiz not in destino.parents or not destino.is_file():
        raise LookupError(ruta_relativa)
    return destino


# ── La copia del paquete en el PC (CO-02) ──────────────────────────────────
#
# CO-02: «LA RUTA DONDE QUIERO QUE ME QUEDE TODO ES: D:\USUARIO CARTERA\Documents\COOSALUD
# 22-09-2026\…»: el ZIP, el CARGUE, la base de DGH, los consolidados y lo que se entrega, y
# lo que se entrega en la carpeta del paquete, no en una subcarpeta. El motor no escribe en
# el disco del auditor: «Guardar en el PC» le pide al robot del PC
# (`paquete_coosalud_al_pc.py`) que baje este ZIP y lo deje allá. El motor guarda solo los
# últimos MAX_PAQUETES_GUARDADOS paquetes: la copia del PC es la que queda.

BOT_AL_PC = "coosalud-paquete-al-pc"
#: El primer renglón dice de qué paquete es la carpeta del PC: con él, el robot no mezcla
#: dos paquetes de la misma fecha ni una carpeta armada a mano.
MARCA_AL_PC = "PAQUETE DEL MOTOR.txt"
#: Lo que es del motor y no del auditor.
_SOLO_DEL_MOTOR = {ARCHIVO_RADICACION, ARCHIVO_FACTURAS}


def carpeta_en_el_pc(proceso: Any, r: Optional[dict[str, Any]] = None) -> str:
    """«COOSALUD <DD-MM-AAAA>», con la fecha del cargue (CO-02)."""
    r = r if r is not None else resumen_de(proceso)
    try:
        fecha = date.fromisoformat(str(r.get("fecha_cargue")))
    except ValueError:
        fecha = ahora_bogota().date()
    return f"COOSALUD {fecha:%d-%m-%Y}"


def zip_para_el_pc(proceso: Any) -> Path:
    """Todo lo del paquete, como queda en el PC: un ZIP temporal (quien lo pide lo borra).

    Lo que se entrega va en la raíz de la carpeta; lo demás (la base de DGH, los
    OBJECIONES, el MASIVO, el GI, las hojas de Cartera) en su subcarpeta. No van los ZIP
    que arma el motor para bajar (lo mismo, empacado) ni lo que es solo del motor."""
    carpeta = carpeta_del_proceso(proceso.codigo)
    if not carpeta.is_dir():
        raise LookupError(proceso.codigo)
    r = resumen_de(proceso)
    raiz = carpeta_en_el_pc(proceso, r)
    original = _nombre_seguro(Path(proceso.archivo_nombre or "").name, "PAQUETE VCO.zip")
    if not original.lower().endswith(".zip"):
        original = "PAQUETE VCO.zip"
    fd, nombre = tempfile.mkstemp(prefix="al-pc-", suffix=".zip")
    os.close(fd)
    destino = Path(nombre)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            f"{raiz}/{MARCA_AL_PC}",
            f"PAQUETE {proceso.codigo}\r\n\r\nCarpeta del paquete de COOSALUD {proceso.codigo} "
            f"del motor (proceso {proceso.id}), con la fecha del cargue en el nombre (CO-02).\r\n"
            "La deja el robot «Guardar en el PC»: si se corre otra vez, lo que cambió deja el "
            "archivo de antes con «(anterior …)» en el nombre.\r\n",
        )
        for p in sorted(carpeta.rglob("*")):
            if not p.is_file():
                continue
            partes = p.relative_to(carpeta).parts
            if len(partes) == 1:
                if p.name in _SOLO_DEL_MOTOR:
                    continue
                if p.suffix.lower() == ".zip" and p.name != "PAQUETE VCO.zip":
                    continue
                dentro = original if p.name == "PAQUETE VCO.zip" else p.name
            elif partes[0] == "ENTREGA":
                dentro = "/".join(partes[1:])
            else:
                dentro = "/".join(partes)
            zf.write(p, f"{raiz}/{dentro}")
    return destino


def pedir_copia_al_pc(db: Any, proceso: Any, usuario: Any) -> Any:
    """Le pide al robot del PC que deje el paquete en Documentos (CO-02)."""
    from app.models.db import TrabajoBotRecord
    from app.services import bots_hus, cola_bots
    from app.services import procesos_entrada as pe

    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeObjetar("El paquete todavía no está armado.")
    r = resumen_de(proceso)
    if r.get("trabajo_al_pc"):
        t = db.get(TrabajoBotRecord, int(r["trabajo_al_pc"]))
        if t is not None and t.estado in ("PENDIENTE", "RECLAMADO"):
            raise NoSePuedeObjetar(
                f"El robot del PC ya está guardando el paquete (trabajo #{t.id}): espere a que "
                "termine."
            )
    carpeta = carpeta_en_el_pc(proceso, r)
    try:
        trabajo = cola_bots.encolar(
            db,
            bots_hus.obtener(BOT_AL_PC),
            {"proceso": str(proceso.id)},
            usuario,
            progreso=f"En cola (el paquete {proceso.codigo} a «{carpeta}»)",
        )
    except bots_hus.ParametrosInvalidos as e:
        raise NoSePuedeObjetar(str(e)) from e

    def marcar(x: dict[str, Any]) -> None:
        x["trabajo_al_pc"] = trabajo.id
        x["al_pc"] = {
            "carpeta": carpeta,
            "pedido_por": usuario.email,
            "pedido_en": ahora_utc().isoformat(),
        }

    _cambiar_resumen(db, proceso, marcar)
    pe._evento(
        db,
        proceso,
        "PASO",
        f"{pe._quien(usuario)} le pidió al robot del PC guardar el paquete en Documentos, "
        f"en «{carpeta}» (trabajo #{trabajo.id}).",
        email=usuario.email,
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()
    return trabajo


def vista_al_pc(db: Any, proceso: Any, r: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    from app.models.db import TrabajoBotRecord

    r = r if r is not None else resumen_de(proceso)
    v = dict(r.get("al_pc") or {})
    v.setdefault("carpeta", carpeta_en_el_pc(proceso, r))
    if r.get("trabajo_al_pc"):
        t = db.get(TrabajoBotRecord, int(r["trabajo_al_pc"]))
        if t is not None:
            # Lo último que dijo el robot: dónde quedó y cuántos archivos (sin la ruta
            # completa, PRI-02).
            dijo = next(
                (x.strip() for x in reversed((t.registro or "").splitlines()) if x.strip()), ""
            )
            v["trabajo"] = {
                "id": t.id,
                "estado": t.estado,
                "progreso": t.progreso,
                "error": t.error,
                "dijo": dijo[:400],
            }
    return v


# ── La respuesta del paquete en la bandeja del motor (P-300) ────────────────
#
# P-300, respondida con CO-32 («que todo esto no sea aparte»): las glosas de COOSALUD de
# la bandeja, traídas de DGH, se contestan en VCO con la planilla del paquete. «Anotar en
# la bandeja» le pone a cada concepto del MASIVO que está en la bandeja el mismo código y
# el mismo texto que lleva el MASIVO, que son los de la planilla de VCO (CO-25). Va por el
# camino de siempre de la bandeja: la glosa que contesta el concepto (PN-82,
# `respuesta_del_concepto`), y la glosa del libro queda RESPONDIDA cuando todos sus
# conceptos tienen respuesta. Si además el paquete ya tiene su GI y la factura su
# pantallazo de cierre de VCO (CO-31), la glosa queda radicada ante la entidad con ese GI
# y esa fecha (`radicacion_eps.dejar_radicada`), y sale del reloj de Vencimientos.
#
# Lo que nunca hace:
#   - tocar un concepto que ya tiene escrito: lo escribió alguien;
#   - escribir la calidad a tiempo sin texto: es de las médicas (CO-29, P-10);
#   - tocar una glosa decidida, con nota crédito o ya radicada;
#   - inventar la fecha de radicación: sin pantallazo de cierre no se deja radicada.

#: La marca del escrito que viene del paquete: el piloto y la bandeja lo ven como texto
#: fijo del motor (sin la IA), como la cobertura G-60 (`respuesta_del_concepto.es_texto_fijo`).
MODELO_VCO = "texto_fijo/vco-paquete"
#: Quién calificó ese escrito: salió así a VCO, con la planilla verificada (CO-24).
ORIGEN_VCO = "VCO_PAQUETE"


def _respuestas_del_masivo(proceso: Any) -> dict[str, tuple[str, str]]:
    """Oid de DGH → (código, texto) de cada concepto de los MASIVO en VERDE del paquete."""
    rtd = _importar("respuesta_tramites_dgh")
    from app.services import masivo_del_ing as mdi

    nuevas = [c.strip() for c in rtd.COLS_NUEVAS]
    salida: dict[str, tuple[str, str]] = {}
    # Sin `archivo_del_masivo`: ese se niega mientras el paquete está ocupado, y lo está
    # justo por este trabajo. Solo los VERDE de la lista, y sin salirse de su carpeta.
    raiz = (carpeta_del_proceso(proceso.codigo) / CARPETA_MASIVO).resolve()
    for a in (resumen_de(proceso).get("masivo") or {}).get("archivos") or []:
        if not a.get("verde"):
            continue
        ruta = (raiz / str(a.get("ruta") or "")).resolve()
        if raiz not in ruta.parents or not ruta.is_file():
            raise NoSePuedeObjetar(f"El motor ya no tiene el {a.get('nombre') or 'MASIVO'}.")
        wb = load_workbook(ruta, read_only=True, data_only=True)
        try:
            ws = wb[mdi.HOJA] if mdi.HOJA in wb.sheetnames else wb.active
            filas = ws.iter_rows(values_only=True)
            enc = [str(h or "").strip() for h in next(filas, ())]
            base = len(enc) - len(nuevas)
            if base < 0 or enc[base:] != nuevas or mdi.COL_OID not in enc:
                raise NoSePuedeObjetar(f"«{ruta.name}» no tiene las columnas del MASIVO.")
            i_oid = enc.index(mdi.COL_OID)
            i_cod = base + nuevas.index("CODIGO RESPUESTA")
            i_obs = base + nuevas.index("OBSERVACION")
            for f in filas:
                f = list(f or ()) + [None] * len(enc)
                oid = str(f[i_oid] or "").strip()
                if oid:
                    salida[oid] = (
                        str(f[i_cod] or "").strip().upper(),
                        str(f[i_obs] or "").strip(),
                    )
        finally:
            wb.close()
    return salida


def _fechas_de_cierre(proceso: Any) -> dict[str, date]:
    """La fecha del pantallazo de cierre de VCO de cada factura (CO-31): la que puso el
    robot del GI en FECHA NOTIFICACION ENTIDAD. Sin pantallazo, la factura no está."""
    coo = _importar("consolidar_coosalud")
    g = resumen_de(proceso).get("gi") or {}
    res = g.get("resultado") or {}
    if not res.get("excel_gi"):
        return {}
    ruta = carpeta_del_proceso(proceso.codigo) / CARPETA_GI / str(res["excel_gi"])
    if not ruta.is_file():
        return {}
    salida: dict[str, date] = {}
    wb = load_workbook(ruta, read_only=True, data_only=True)
    try:
        ws = wb["INICIAL"] if "INICIAL" in wb.sheetnames else wb.active
        filas = ws.iter_rows(values_only=True)
        enc = [str(h or "").strip().upper() for h in next(filas, ())]
        if "NUMERO DE FACTURA" not in enc or "FECHA NOTIFICACION ENTIDAD" not in enc:
            return {}
        i_f, i_d = enc.index("NUMERO DE FACTURA"), enc.index("FECHA NOTIFICACION ENTIDAD")
        for f in filas:
            f = list(f or ()) + [None] * len(enc)
            cuando = _a_date(f[i_d])
            if f[i_f] and cuando:
                salida[coo.norm_factura(f[i_f])] = cuando
    finally:
        wb.close()
    return salida


def _a_html(texto: str) -> str:
    import html

    return "".join(f"<p>{html.escape(p.strip())}</p>" for p in texto.splitlines() if p.strip())


def _cerrada(libro: Any) -> bool:
    from app.services.avance_del_libro import _YA_DECIDIDAS
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad
    from app.services.respuesta_del_concepto import OCULTA

    estado = (libro.estado or "").strip().upper()
    return (
        estado in _YA_DECIDIDAS
        or estado == OCULTA
        or bool((libro.decision_eps or "").strip())
        or bool((libro.numero_nota_credito or "").strip())
        or esta_radicada_ante_la_entidad(libro)
    )


def anotar_en_la_bandeja(
    db: Any,
    proceso: Any,
    usuario: Any,
    *,
    aplicar: bool = False,
    avisar: Callable[[str], None] = lambda _t: None,
) -> dict[str, Any]:
    """P-300: cuenta (y con `aplicar`, escribe) en la bandeja la respuesta del paquete,
    concepto por concepto; y deja radicadas, con el GI y la fecha del pantallazo de
    cierre, las glosas que quedan con todos sus conceptos contestados. Lanza
    `NoSePuedeObjetar` con lo que la pantalla debe decir."""
    from types import SimpleNamespace

    from app.models.db import ConceptoGlosaRecord, GlosaRecord
    from app.repositories.glosa_repository import GlosaRepository
    from app.services import masivo_del_ing as mdi
    from app.services import procesos_entrada as pe
    from app.services import respuesta_del_concepto as rdc
    from app.services import vencimiento_dinamico, veredicto_guardado
    from app.services.radicacion_eps import dejar_radicada, esta_radicada_ante_la_entidad

    coo = _importar("consolidar_coosalud")
    if proceso.tipo_archivo != TIPO or proceso.estado != pe.TERMINADO:
        raise NoSePuedeObjetar("El paquete todavía no está armado.")
    r = resumen_de(proceso)
    m = r.get("masivo") or {}
    if m.get("estado") != LISTO or not m.get("verde"):
        raise NoSePuedeObjetar(
            "Primero el MASIVO en VERDE: la respuesta de cada concepto sale de él (CO-25)."
        )
    respuestas = _respuestas_del_masivo(proceso)
    g = r.get("gi") or {}
    gi = str(g.get("gi") or "") if g.get("resultado") else ""
    cierres = _fechas_de_cierre(proceso) if gi else {}

    # Los conceptos de la bandeja, por su Oid de DGH (como el conteo del MASIVO).
    forma_de = {f: o for o in sorted(respuestas) for f in mdi._formas(o)}
    concepto_de: dict[str, Any] = {}
    for trozo in mdi._trozos(sorted(forma_de)):
        for c in db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.oid_dgh.in_(trozo)):
            oid = forma_de.get(str(c.oid_dgh or "").strip())
            if oid:
                concepto_de.setdefault(oid, c)
    libros: dict[int, Any] = {}
    ids = sorted({c.glosa_id for c in concepto_de.values()})
    for trozo in mdi._trozos(ids):
        for libro in db.query(GlosaRecord).filter(GlosaRecord.id.in_(trozo)):
            libros[libro.id] = libro

    cuenta: Counter = Counter(conceptos=len(respuestas), en_la_bandeja=len(concepto_de))
    por_escribir: list[tuple[str, Any, Any]] = []
    for oid in sorted(concepto_de):
        c = concepto_de[oid]
        libro = libros.get(c.glosa_id)
        codigo, texto = respuestas[oid]
        if libro is None or _cerrada(libro):
            cuenta["cerradas"] += 1
        elif rdc._es_escrito(c.dictamen_html):
            cuenta["ya_escritos"] += 1
        elif not codigo or not texto:
            cuenta["para_las_medicas"] += 1
        else:
            por_escribir.append((oid, c, libro))
    cuenta["a_escribir"] = len(por_escribir)

    def _completa(libro: Any) -> bool:
        conceptos = rdc._conceptos_de(db, libro.id)
        return bool(conceptos) and all(rdc._es_escrito(x.dictamen_html) for x in conceptos)

    # Las que quedarían con todos sus conceptos contestados, y cuáles se radican.
    escritos_de = Counter(libro.id for _o, _c, libro in por_escribir)
    tocadas = {libro.id: libro for _o, _c, libro in por_escribir}
    for libro in libros.values():
        if libro.id not in tocadas and not _cerrada(libro) and _completa(libro):
            tocadas[libro.id] = libro  # ya completa de antes: puede faltarle solo el GI
    completas: list[Any] = []
    for libro in tocadas.values():
        conceptos = rdc._conceptos_de(db, libro.id)
        faltan = sum(1 for x in conceptos if not rdc._es_escrito(x.dictamen_html))
        if conceptos and faltan <= escritos_de.get(libro.id, 0):
            completas.append(libro)
    sin_cierre = sorted(
        {
            coo.factura_dgh(coo.norm_factura(libro.factura or ""))
            for libro in completas
            if gi and coo.norm_factura(libro.factura or "") not in cierres
        }
    )
    cuenta["completas"] = len(completas)
    cuenta["a_radicar"] = (
        sum(1 for libro in completas if coo.norm_factura(libro.factura or "") in cierres)
        if gi
        else 0
    )
    plan = {
        **dict(cuenta),
        "gi": gi,
        "sin_cierre": sin_cierre[:60],
        "sin_cierre_total": len(sin_cierre),
    }
    if not aplicar:
        return plan
    quien = usuario.email
    nombre = getattr(usuario, "nombre", "") or ""
    rol = getattr(usuario, "rol", "") or ""
    repo = GlosaRepository(db)
    escritos = 0
    for oid, c, libro in por_escribir:
        if escritos % 25 == 0:
            avisar(
                f"Escribiendo la respuesta de VCO: {_miles(escritos)} de "
                f"{_miles(len(por_escribir))} conceptos…"
            )
        codigo, texto = respuestas[oid]
        copia = repo.crear(
            eps=libro.eps or "COOSALUD EPS",
            paciente=libro.paciente or "",
            codigo_glosa=c.codigo_glosa or libro.codigo_glosa or "",
            valor_objetado=float(c.valor_objetado or 0),
            valor_aceptado=0.0,
            etapa=libro.etapa or "INICIAL",
            estado=rdc.OCULTA,
            dictamen=_a_html(texto),
            dias_restantes=int(vencimiento_dinamico.dias_para_mostrar(libro) or 0),
            modelo_ia=MODELO_VCO,
            factura=libro.factura or c.factura,
            texto_glosa_original=c.observacion_eps,
            codigo_respuesta=codigo,
            cups_servicio=c.cups_codigo,
            servicio_descripcion=c.cups_descripcion,
            concepto_glosa=c.codigo_glosa,
            fecha_recepcion=libro.fecha_recepcion,
            fecha_radicacion_factura=libro.fecha_radicacion_factura,
            prioridad=libro.prioridad or "BAJA",
            responde_concepto_id=c.id,
        )
        # Salió así a VCO con la planilla verificada (CO-24): LISTO, con su huella.
        veredicto_guardado.guardar(
            copia,
            SimpleNamespace(
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
                soportes_citados=None,
                verificacion_citas=None,
            ),
            copia.dictamen,
        )
        copia.veredicto_origen = ORIGEN_VCO
        db.commit()
        rdc.entregar(db, copia, c, quien=quien, rol=rol, nombre=nombre)
        escritos += 1
    radicadas: list[str] = []
    no_radicadas: list[str] = []
    if gi:
        avisar(f"Dejando radicadas con el {gi} las glosas con su pantallazo de cierre…")
        for libro in completas:
            db.refresh(libro)
            fac = coo.norm_factura(libro.factura or "")
            if fac not in cierres or esta_radicada_ante_la_entidad(libro):
                continue
            if not _completa(libro):
                no_radicadas.append(coo.factura_dgh(fac))
                continue
            dejar_radicada(
                db,
                libro,
                usuario,
                gi,
                f"Contestada en VCO con el paquete {proceso.codigo} (CO-32); pantallazo de "
                f"cierre del {cierres[fac]:%d-%m-%Y} (CO-31).",
                fecha=cierres[fac],
            )
            radicadas.append(coo.factura_dgh(fac))
    return {
        **plan,
        "escritos": escritos,
        "radicadas": len(radicadas),
        "no_radicadas": no_radicadas[:60],
        "hecho_por": quien,
        "hecho_en": ahora_utc().isoformat(),
    }


def pedir_anotar_en_la_bandeja(db: Any, proceso: Any, usuario: Any) -> dict[str, Any]:
    """Pide anotar en la bandeja la respuesta del paquete (P-300). Corre por detrás, con su
    avance; si se corta, se vuelve a pedir y lo ya anotado no se repite (mandamiento 6).
    Devuelve lo que se va a hacer. Lanza `NoSePuedeObjetar` con lo que la pantalla debe
    decir."""
    from app.services import procesos_entrada as pe

    plan = anotar_en_la_bandeja(db, proceso, usuario, aplicar=False)
    if not plan.get("a_escribir") and not plan.get("a_radicar"):
        raise NoSePuedeObjetar(
            "No hay nada que anotar: los conceptos del MASIVO ya tienen su respuesta en la "
            "bandeja, o no están en ella."
        )
    if not _reservar(proceso.id):
        raise NoSePuedeObjetar("El motor está trabajando en este paquete: espere a que termine.")
    try:
        rol = getattr(usuario, "rol", "") or ""

        def marcar(x: dict[str, Any]) -> None:
            x["bandeja_vco"] = {
                "estado": ARMANDO,
                "paso": "En cola…",
                "error": None,
                "pedido_por": usuario.email,
                "pedido_rol": rol,
                "pedido_nombre": getattr(usuario, "nombre", "") or "",
            }

        _cambiar_resumen(db, proceso, marcar)
        pe._evento(
            db,
            proceso,
            "PASO",
            f"{pe._quien(usuario)} pidió anotar en la bandeja la respuesta del paquete (P-300): "
            f"{_miles(plan['a_escribir'])} concepto(s)"
            + (
                f" y {_miles(plan['a_radicar'])} glosa(s) para radicar con el {plan['gi']}"
                if plan.get("gi")
                else ""
            )
            + ".",
            email=usuario.email,
            rol=rol,
        )
        db.commit()
    except BaseException:
        _soltar(proceso.id)
        raise
    lanzar_bandeja(proceso.id)
    return plan


def _anotar_del_proceso(
    db: Any, proceso: Any, r: dict[str, Any], avisar: Callable[[str], None]
) -> dict[str, Any]:
    from types import SimpleNamespace

    b = r.get("bandeja_vco") or {}
    usuario = SimpleNamespace(
        email=b.get("pedido_por") or "motor",
        rol=b.get("pedido_rol") or "",
        nombre=b.get("pedido_nombre") or "",
    )
    return anotar_en_la_bandeja(db, proceso, usuario, aplicar=True, avisar=avisar)


def _eventos_de_la_bandeja(db: Any, proceso: Any, o: dict[str, Any]) -> None:
    from app.services import procesos_entrada as pe

    gi = o.get("gi") or ""
    pe._evento(
        db,
        proceso,
        "PASO",
        f"Se anotó en la bandeja la respuesta del paquete (P-300): {_miles(o.get('escritos', 0))} "
        "concepto(s) con el código y el texto de VCO"
        + (f"; {_miles(o.get('radicadas', 0))} glosa(s) radicada(s) con el {gi}" if gi else "")
        + (
            f"; {_miles(o['ya_escritos'])} ya tenían escrito y no se tocaron"
            if o.get("ya_escritos")
            else ""
        )
        + (
            f"; {_miles(o['para_las_medicas'])} de calidad a tiempo quedan para las médicas"
            if o.get("para_las_medicas")
            else ""
        )
        + ".",
        email=o.get("hecho_por") or "",
    )


_BANDEJA = _Trabajo(
    clave="bandeja_vco",
    no_salio="No se anotó la bandeja",
    que="lo de la bandeja",
    carpeta="",  # no deja archivos: si falla, no se borra nada (`_fallo`)
    prefijo_zip="",
    armar=_anotar_del_proceso,
    al_terminar=_eventos_de_la_bandeja,
)


def correr_bandeja(proceso_id: int) -> None:
    """Anota en la bandeja la respuesta del paquete. Corre en un hilo, con su sesión."""
    _por_detras(proceso_id, _BANDEJA)


def lanzar_bandeja(proceso_id: int) -> None:
    """Lo anota en un hilo aparte (la ruta contesta enseguida)."""
    _lanzar(proceso_id, _BANDEJA)


def vista_de_la_bandeja(proceso: Any, r: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    r = r if r is not None else resumen_de(proceso)
    m = r.get("masivo") or {}
    g = r.get("gi") or {}
    hecho = dict(r.get("bandeja_vco") or {}) or None
    if hecho and hecho.get("estado") == ARMANDO and not _armando(proceso.id):
        hecho.update(
            estado=FALLO,
            paso=None,
            error="Se cortó mientras se anotaba (el motor se reinició).",
        )
    return {
        "puede": m.get("estado") == LISTO and bool(m.get("verde")),
        "bandeja": m.get("bandeja") or {},
        "gi": str(g.get("gi") or "") if g.get("resultado") else "",
        # El GI ya está pedido, pero el robot todavía no devolvió la carpeta.
        "gi_pedido": "" if g.get("resultado") else str(g.get("gi") or ""),
        "hecho": hecho,
    }
