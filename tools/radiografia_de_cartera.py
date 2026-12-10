"""radiografia_de_cartera.py — La Radiografía de cartera en un Excel (04-12-2026).

Cinco miradas sobre todas las glosas del motor, cada una en su hoja:

  1. La EPS lee primero: los escritos listos que no han salido, con su riesgo.
  2. Plata escondida: extemporáneas aceptadas o sin alegar, plazos vencidos (sin escrito,
     esperando soportes o sin fecha de radicación), dobles glosas, glosas por encima de la
     factura y notas crédito que no cuadran.
  3. Contratos: por entidad, qué dice la malla, qué tiene cargado el motor y qué falta.
  4. La mesa, por entidad: qué defender, qué ya se aceptó, qué decide el médico.
  5. Los tiempos: los plazos del HUS y de la entidad, por entidad y por gestor.

Las reglas son las del motor (`app/services/radiografia_cartera.py`): este programa solo
abre la base, se las aplica a todas las glosas y escribe el Excel.

Solo lee: la base se abre en SOLO LECTURA (la misma de la línea base, `mode=ro`) y no se
escribe nada en ella. Las glosas son las mismas que cuentan en los informes del motor:
sin anuladas ni copias ocultas. El Excel no lleva nombres de pacientes. Sí lleva números
de factura y nombres de gestores: es para el área, no para reenviar.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\RADIOGRAFIA_DE_CARTERA.cmd
        Todas las glosas; el Excel queda en Documentos, con la fecha y la hora.
    .\\tools\\RADIOGRAFIA_DE_CARTERA.cmd --desde 2026-01-01
        Solo las glosas que llegaron desde esa fecha.
    .\\tools\\RADIOGRAFIA_DE_CARTERA.cmd --salida "D:\\USUARIO CARTERA\\Documents\\RADIOGRAFIA"
        En otra carpeta (o con otro nombre, si termina en .xlsx).

También se lanza desde la página: Centro de robots, ficha «Radiografía de cartera».
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

import aging_por_pagador as aging  # noqa: E402 — el nombre de la entidad, como la Bandeja
import linea_base_glosas as lb  # noqa: E402 — la base en solo lectura

NOMBRE = "RADIOGRAFIA_DE_CARTERA"

# ─── De qué entidad es cada glosa, y qué sabe el motor de su contrato ──────


def pagador_de(glosa: Any) -> str:
    """El nombre de la entidad como lo muestra la Bandeja (P-299): el guardado, salvo
    que sea genérico o esté cortado. Dos nombres que solo cambian en guiones, puntos o
    espacios son la misma entidad."""
    nombre = aging.nombre_del_pagador(
        getattr(glosa, "eps", None),
        getattr(glosa, "tercero_nombre", None),
        getattr(glosa, "eps_codigo", None),
    )
    return aging.llave_del_pagador(nombre)


def canonico(nombre: str) -> str:
    """Con qué nombre se busca una entidad en las tablas de contratos del motor: el de la
    malla si la malla la conoce (así «NUEVA EPS S.A.» y «NUEVA EPS» son la misma), y si
    no, el nombre limpio."""
    from app.services.malla_contractual import contratos_de

    limpio = aging.llave_del_pagador((nombre or "").strip().upper())
    contratos = contratos_de(limpio)
    return contratos[0].pagador if contratos else limpio


def lo_que_tiene_el_motor(db) -> dict[str, dict]:
    """Por entidad: el PDF del contrato, sus cláusulas, sus tarifas pactadas y los
    documentos del share que confirmó coordinación. Cuatro consultas para todas."""
    from sqlalchemy import func

    from app.models.db import (
        ClausulaContrato,
        ContratoRecord,
        ContratoShareConfirmadoRecord,
        TarifaContratadaRecord,
    )

    motor: dict[str, dict] = defaultdict(
        lambda: {"pdf": False, "clausulas": 0, "tarifas": 0, "confirmados": 0, "contrato": False}
    )
    for eps, pdf in db.query(ContratoRecord.eps, ContratoRecord.pdf_path).all():
        datos = motor[canonico(eps)]
        datos["contrato"] = True
        datos["pdf"] = datos["pdf"] or bool((pdf or "").strip())
    for eps, n in db.query(ClausulaContrato.eps, func.count()).group_by(ClausulaContrato.eps):
        motor[canonico(eps)]["clausulas"] += int(n or 0)
    tarifas = db.query(TarifaContratadaRecord.eps, func.count()).filter(
        TarifaContratadaRecord.activa == 1
    )
    for eps, n in tarifas.group_by(TarifaContratadaRecord.eps):
        motor[canonico(eps)]["tarifas"] += int(n or 0)
    confirmados = db.query(ContratoShareConfirmadoRecord.pagador, func.count()).filter(
        ContratoShareConfirmadoRecord.activo == 1
    )
    for pagador, n in confirmados.group_by(ContratoShareConfirmadoRecord.pagador):
        datos = motor[canonico(pagador)]
        datos["confirmados"] += int(n or 0)
        datos["contrato"] = True
    return dict(motor)


# ─── La lectura ────────────────────────────────────────────────────────────


def radiografia(db, *, hoy: date, desde: Optional[date] = None, avisar=print):
    """Las cinco miradas sobre las glosas que cuentan (sin anuladas ni copias ocultas)."""
    from app.models.db import GlosaRecord
    from app.services import informe_gestion as ig
    from app.services import radiografia_cartera as rc
    from app.services import respuesta_del_concepto as rdc
    from app.services import sugerencia_mesa as sm

    consulta = db.query(GlosaRecord).filter(ig.cuentan())
    if desde:
        consulta = consulta.filter(ig.del_periodo(desde, None))
    total = consulta.count()
    avisar(f"Glosas que se leen: {total}.")
    motor = lo_que_tiene_el_motor(db)

    def de_la_entidad(pagador: str) -> dict:
        return motor.get(canonico(pagador), {})

    def tiene_contrato(pagador: str) -> bool:
        from app.services.malla_contractual import contratos_de

        return bool(contratos_de(pagador)) or bool(de_la_entidad(pagador).get("contrato"))

    def historial_de(pagador: str, nit: str, codigos: set) -> dict:
        return sm.historial_de_la_entidad(db, nit, pagador, codigos)

    # La glosa del libro, con el escrito de sus conceptos y el código de quien los contesta,
    # como la lee el control de calidad (04-12-2026: en el PC, 2.830 de las glosas que la
    # mesa mandaba a revisar no tenían código propio, como la glosa del libro).
    glosas = rdc.vistas_para_radicar(db, consulta.order_by(GlosaRecord.id).yield_per(500))
    return rc.armar(
        glosas,
        hoy=hoy,
        pagador_de=pagador_de,
        tiene_contrato=tiene_contrato,
        en_el_motor_de=de_la_entidad,
        historial_de=historial_de,
        al_avanzar=lambda n: avisar(f"  … van {n} de {total} glosas"),
    )


# ─── El Excel ──────────────────────────────────────────────────────────────

_FORMATO = {
    "pesos": '"$"#,##0',
    "entero": "#,##0",
    "decimal": "0.0",
    "porcentaje": '0.0" %"',
    "fecha": "DD/MM/YYYY",
}
_RELLENO_TITULO = "1F4E79"
_RELLENO_ENCABEZADO = "DCE6F1"


def _hoja(libro, titulo: str, columnas, filas, *, vacio: str) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    hoja = libro.create_sheet(titulo)
    negrita = Font(bold=True)
    relleno = PatternFill("solid", fgColor=_RELLENO_ENCABEZADO)
    ajuste = Alignment(wrap_text=True, vertical="top")
    for n, col in enumerate(columnas, 1):
        celda = hoja.cell(row=1, column=n, value=col.titulo)
        celda.font, celda.fill, celda.alignment = negrita, relleno, ajuste
        hoja.column_dimensions[get_column_letter(n)].width = col.ancho
    filas = list(filas)
    if not filas:
        hoja.cell(row=2, column=1, value=vacio)
    for r, fila in enumerate(filas, 2):
        for n, col in enumerate(columnas, 1):
            valor = getattr(fila, col.campo)
            celda = hoja.cell(row=r, column=n, value=valor)
            if col.tipo in _FORMATO and valor is not None:
                celda.number_format = _FORMATO[col.tipo]
            if col.ancho >= 30:
                celda.alignment = ajuste
    hoja.freeze_panes = "B2"
    if filas:
        hoja.auto_filter.ref = hoja.dimensions


def _resumen(libro, r, *, base: str, desde: Optional[date]) -> None:
    from openpyxl.styles import Font, PatternFill

    hoja = libro.active
    hoja.title = "Resumen"
    blanco = Font(bold=True, color="FFFFFF", size=13)
    hoja["A1"] = f"Radiografía de cartera — corte del {r.hoy.strftime('%d/%m/%Y')}"
    hoja["A1"].font = blanco
    for col in "ABC":
        hoja[f"{col}1"].fill = PatternFill("solid", fgColor=_RELLENO_TITULO)
    hoja["A2"] = f"Base del motor: {base}"
    hoja["A3"] = (
        f"Glosas leídas: {r.glosas}"
        + (f" (las que llegaron desde el {desde.strftime('%d/%m/%Y')})" if desde else "")
        + ". Sin anuladas ni copias ocultas, como los demás informes del motor."
    )
    hoja["A4"] = "Cada hoja explica de dónde sale cada número. La hoja «Léame» lo dice en detalle."
    hoja["A6"], hoja["B6"], hoja["C6"] = "Mirada", "Qué", "Cuánto"
    for col in "ABC":
        hoja[f"{col}6"].font = Font(bold=True)
    for n, (mirada, que, cuanto) in enumerate(r.resumen(), 7):
        hoja.cell(row=n, column=1, value=mirada)
        hoja.cell(row=n, column=2, value=que)
        celda = hoja.cell(row=n, column=3, value=cuanto)
        if isinstance(cuanto, float):
            celda.number_format = _FORMATO["porcentaje" if "%" in que else "pesos"]
        elif isinstance(cuanto, int):
            celda.number_format = _FORMATO["entero"]
    hoja.column_dimensions["A"].width = 26
    hoja.column_dimensions["B"].width = 62
    hoja.column_dimensions["C"].width = 20


LEAME = (
    "QUÉ ES. La Radiografía de cartera mira todas las glosas del motor a la vez, con las "
    "mismas reglas que el motor usa glosa por glosa. No escribe nada en la base y no decide "
    "nada: lo clínico, lo legal y la plata los decide el auditor.",
    "",
    "1 · LA EPS LEE PRIMERO. Los escritos hechos que todavía no han salido (sin radicar y sin "
    "marcar como contestados), con su estado en el motor y el riesgo de que la entidad "
    "ratifique. El riesgo es el "
    "indicador del motor (0 a 100), calculado con lo que quedó guardado: código, entidad, "
    "contrato, PDF leídos, extemporaneidad, ratificación y el puntaje del análisis. Si el "
    "veredicto guardado es NO LISTO, el riesgo sube a ALTO, como en la pantalla. «Plata en "
    "riesgo» es lo no aceptado por el riesgo: una estimación, no una promesa.",
    "",
    "ESCRITO. Una glosa tiene escrito si su respuesta no está vacía ni es el letrero de "
    "«pendiente de análisis» o «requiere soportes»: la regla del motor para todo lo que se "
    "radica. La glosa del libro se lee con el escrito de sus conceptos y el código de "
    "respuesta de quien los contesta, como la lee el control de calidad.",
    "",
    "2 · PLATA ESCONDIDA. Nueve hallazgos, cada uno con su regla en la columna «De dónde sale»:",
    "  · Extemporánea y aceptada, o extemporánea y el escrito no lo alega: la regla con la que "
    "el motor contesta (más de 20 días hábiles, art. 57 de la Ley 1438 de 2011; no se les "
    "alega a las aseguradoras ni a las ARL). Los días son los guardados de la recepción de "
    "Cartera o, sin ellos, la radicación contra el documento de DGH.",
    "  · Plazo del HUS vencido: el reloj de los plazos del motor (15 días hábiles desde la "
    "recepción). El plazo solo se da por cumplido con la fecha en que la respuesta se radicó "
    "ante la entidad. Por eso van en tres: espera soportes; sin escrito; y el escrito hecho "
    "sin fecha de radicación en el motor. Esta última casi siempre es una "
    "respuesta que salió por fuera del motor: si ya se radicó, se anota con su fecha "
    "(«Marcar radicada» o «Radicar respuestas por entidad») y sale de aquí.",
    "  · Posible doble glosa: misma entidad, factura, código, servicio y valor, en dos "
    "documentos o llegadas distintas. Si a una le falta de dónde vino, no se marca.",
    "  · Glosado por encima de la factura: la suma de lo objetado (sin ratificaciones ni "
    "devoluciones) contra el valor de la factura guardado.",
    "  · Notas crédito: aceptada sin nota en el motor, o con una nota por otro valor.",
    "",
    "3 · CONTRATOS. Por entidad con glosas en disputa: qué dice la malla de contratación (la "
    "que tiene el motor, con su fecha), y qué tiene cargado el motor: el PDF, sus cláusulas, "
    "las tarifas pactadas y los documentos del share confirmados. «Qué falta» dice qué "
    "conseguir. A las aseguradoras y las ARL no se les pide contrato en la malla: el motor "
    "las trata como pagadores sin contrato pactado. La hoja 3b trae los contratos que se "
    "acaban pronto y los que vencieron después de la fecha de la malla.",
    "",
    "4 · LA MESA. Por entidad, la sugerencia de la mesa de conciliación para cada glosa en "
    "disputa, con sus mismas reglas: lo que el HUS ya respondió y, si no hay trámite, el tipo "
    "de glosa. Cada peso objetado va a un solo montón. «Recuperación posible» es lo no "
    "aceptado por la probabilidad de levantarlo según el riesgo del motor: estimada. Aquí no "
    "se busca en el archivo de soportes, como sí lo hace la mesa. La hoja 4b trae glosa por "
    "glosa.",
    "",
    "5 · LOS TIEMPOS. El reloj de los cinco plazos del motor, glosa por glosa: cuánto tardó "
    "el HUS en responder (15 días hábiles), si la entidad glosó después de los 20 días "
    "hábiles y si decidió dentro de los 10. Por entidad (hoja 5) y por gestor (hoja 5b). Sin "
    "la fecha que hace falta, la glosa no se cuenta en ese plazo. «Glosó después de los 20 "
    "días» sale del reloj (fecha de radicación de la factura y de recepción de la glosa); la "
    "columna de al lado dice cuántas de esas son extemporáneas también por la regla con que "
    "el motor contesta (los días de Cartera, nunca a aseguradoras ni ARL).",
    "",
    "LO QUE NO LLEVA. Nombres de pacientes. Sí lleva números de factura y nombres de "
    "gestores: es para el área, no para reenviar.",
)


def escribir_excel(r, ruta: Path, *, base: str, desde: Optional[date] = None) -> Path:
    """El Excel de la Radiografía. Si el archivo está abierto, se guarda con otro nombre."""
    from openpyxl import Workbook

    from app.services import radiografia_cartera as rc

    libro = Workbook()
    _resumen(libro, r, base=base, desde=desde)
    nada = "Sin casos con los datos de hoy."
    _hoja(libro, "1 La EPS lee primero", rc.COLUMNAS_POR_RADICAR, r.por_radicar, vacio=nada)
    _hoja(libro, "2 Plata escondida", rc.COLUMNAS_HALLAZGOS, r.hallazgos, vacio=nada)
    _hoja(libro, "3 Contratos", rc.COLUMNAS_CONTRATOS, r.contratos, vacio=nada)
    _hoja(libro, "3b Contratos por vencer", rc.COLUMNAS_POR_VENCER, r.por_vencer, vacio=nada)
    _hoja(libro, "4 Mesa por entidad", rc.COLUMNAS_MESA, r.mesa, vacio=nada)
    _hoja(libro, "4b Glosas para la mesa", rc.COLUMNAS_GLOSAS_MESA, r.glosas_mesa, vacio=nada)
    _hoja(
        libro, "5 Tiempos por entidad", rc.COLUMNAS_TIEMPOS_PAGADOR, r.tiempos_pagador, vacio=nada
    )
    _hoja(libro, "5b Tiempos por gestor", rc.COLUMNAS_TIEMPOS_GESTOR, r.tiempos_gestor, vacio=nada)
    leame = libro.create_sheet("Léame")
    leame.column_dimensions["A"].width = 120
    from openpyxl.styles import Alignment

    for n, linea in enumerate(LEAME, 1):
        celda = leame.cell(row=n, column=1, value=linea)
        celda.alignment = Alignment(wrap_text=True, vertical="top")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        libro.save(ruta)
    except PermissionError:
        ruta = ruta.with_name(f"{ruta.stem}_{datetime.now():%H%M%S}{ruta.suffix}")
        libro.save(ruta)
    return ruta


def carpeta_documentos() -> Path:
    """Los Documentos de quien lo corre, aunque Windows los tenga en otro disco."""
    if os.name == "nt":
        try:
            import ctypes

            buffer = ctypes.create_unicode_buffer(260)
            # CSIDL_PERSONAL = 5: la carpeta «Documentos», con su redirección.
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0:
                return Path(buffer.value)
        except Exception:  # noqa: BLE001
            pass  # adorno: sin la API de Windows, queda Documentos en la carpeta del usuario
    return Path.home() / "Documents"


def ruta_de_salida(salida: Optional[str], momento: datetime) -> Path:
    """Dónde queda el Excel: lo que se pidió, o Documentos, con la fecha y la hora en el
    nombre para no pisar uno anterior. Siempre fuera del repositorio (el autodespliegue
    lo limpia)."""
    nombre = f"{NOMBRE}_{momento:%d%m%Y_%H%M}.xlsx"
    if not salida:
        return carpeta_documentos() / nombre
    ruta = Path(salida)
    return ruta if ruta.suffix.lower() == ".xlsx" else ruta / nombre


def _fecha(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"«{texto}» no es una fecha AAAA-MM-DD") from exc


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    p = argparse.ArgumentParser(
        description="La Radiografía de cartera: cinco miradas sobre todas las glosas, en un Excel."
    )
    p.add_argument("--salida", help="Carpeta (o archivo .xlsx) donde dejar el Excel.")
    p.add_argument("--hoy", type=_fecha, help="Fecha de corte AAAA-MM-DD (si no, hoy).")
    p.add_argument("--desde", type=_fecha, help="Solo las glosas que llegaron desde AAAA-MM-DD.")
    args = p.parse_args(argv)

    from app.core import tz

    momento = tz.ahora_bogota().replace(tzinfo=None)
    hoy = args.hoy or momento.date()
    try:
        url = url or lb.url_de_la_base()
        base = lb.describir_base(url)
        print(f"Leyendo en solo lectura: {base}…", flush=True)
        motor = lb.abrir_en_lectura(url)
    except lb.SinBase as exc:
        print(f"ERROR: {exc}")
        return 2
    from sqlalchemy.orm import Session

    with Session(motor) as db:
        r = radiografia(db, hoy=hoy, desde=args.desde, avisar=lambda t: print(t, flush=True))
    ruta = escribir_excel(r, ruta_de_salida(args.salida, momento), base=base, desde=args.desde)
    print()
    print(f"Listo. El Excel quedó en: {ruta}")
    for mirada, que, cuanto in r.resumen():
        if isinstance(cuanto, float) and "%" not in que:
            from app.services.formula_tarifa import cop

            cuanto = cop(round(cuanto))
        print(f"  {mirada} · {que}: {cuanto}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
