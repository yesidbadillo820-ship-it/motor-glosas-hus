"""El MASIVO para el Ing. Nelson, desde «Subir Excel» (01-12-2026).

Yesid, 01-12-2026: «RECUERDA LO QUE HEMOS ECHO CUANDO TENEMOS QUE ENVIAR EL MASIVO A EL
ING DE TRAMITE CON LA RESPUESTA AL DIA DE HOY», y después: «SI SE PODRIA COLOCAR ESE
EXPORT CON LOS OID EN EL MOTOR». Se le propuso un botón en cada libro de «Subir Excel» y
contestó «dale, hágalo primero y después la 3».

QUÉ SALE. Un ZIP con lo que hasta hoy se armaba en el chat con `tools/masivo_tramites_dgh.py`
(el del Dispensario del 23-11; CO-26 a CO-30 y DS-22):
- `MASIVO <ENTIDAD> <ddmmaaaa>.xlsx`, o `… LOTE NN.xlsx`, por entidad: la hoja
  CRRPSEGUIMIENTORECEPCIONOBJECIO con los renglones del export de SEGUIMIENTO tal cual (las
  34 columnas, con ListadoConceptos.Oid), más las cuatro del cargue: FECHA DE CARGUE,
  CODIGO RESPUESTA, VALOR ACEPTADO (0) y OBSERVACION. Máximo 400 facturas por archivo, sin
  partir ninguna (CO-27);
- el correo para el Ing. Nelson de cada entidad (CO-30);
- `REVISAR (no se sube)`: lo que no va, renglón por renglón, con su motivo;
- un LEAME que dice qué es cada cosa, de dónde salió y cómo se comprobó.

DE DÓNDE SALE.
- Los renglones: las hojas de conceptos (I y R) del libro que el motor guardó al subirlo
  (`procesos_entrada.ruta_del_libro`). Para las glosas que no entraron por «Subir Excel»,
  un export de SEGUIMIENTO que se sube aparte. La hoja D (devoluciones) no va: tiene su
  propio trámite (DS-22).
- La respuesta: la del motor para el Oid de cada renglón (`ConceptoGlosaRecord.oid_dgh`).
  Es la misma del PDF radicable y del robot de los portales
  (`respuesta_del_concepto.escritos_de_los_renglones`), limpia como en el Formato DGH
  (`exportar_dgh.limpiar_dictamen_para_dgh`).

QUÉ VA. Una factura va solo si todos sus renglones están listos: una factura no se parte
(CO-27), y la que va a medias se termina a mano (DS-28). Un renglón está listo cuando:
- su glosa está radicada o respondida, su escrito está LISTO, o es el texto fijo de la
  ratificada o de la extemporánea;
- su código es RE9901 o RE9502 y no acepta plata (CO-28). Sin código guardado, va el del
  escrito; si el escrito no dice ninguno, RE9901 (DGH-18), como en el Formato DGH;
- no es de calidad (CL) a tiempo. Esa la contestan las médicas (MG-26, P-10), y la factura
  que ya trabajaron en DGH no va en el masivo (DS-28). Decide el auditor;
- su texto no trae instrucciones del motor (19-11-2026) y cabe en una celda de Excel.

LO QUE NO VA queda en el REVISAR. Las objeciones anuladas en DGH y las facturas que ya
salieron en un MASIVO anterior del mismo libro van en otra hoja (NO_VAN_EN_EL_MASIVO).
Las que ya salieron se vuelven a incluir si se pide, por ejemplo cuando el cargue falló y
hay que mandarlo otra vez.

LO QUE NO HACE. No envía nada, no marca ninguna glosa y no cambia ninguna respuesta. Lo
único que guarda es qué facturas salieron y cuándo: en el proceso (`masivos_del_ing`) y en
su historial.

El formato es de Yesid (CO-26 a CO-30, DS-22, DS-28, MG-26 y DGH-18). Qué va y qué no lo
propuso Claude el 01-12-2026 (`bitacora/2026-12-01_…masivo-para-el-ing…`), y está en el
registro de decisiones como pendiente de que él lo confirme.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any, Iterable, Optional

from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.models.db import ConceptoGlosaRecord, GlosaRecord, ProcesoEntradaRecord
from app.services import avance_del_libro, entrada_unica, procesos_entrada, veredicto_guardado
from app.services.recepcion_service import CONCEPTO_COLS, _a_float, _normalizar_eps_canonica

#: La hoja del export de SEGUIMIENTO de DGH, y la del MASIVO (CO-26).
HOJA = "CRRPSEGUIMIENTORECEPCIONOBJECIO"
#: Las cuatro columnas del cargue, con los nombres del modelo: las dos primeras llevan un
#: espacio al final (CO-26). Son las de `tools/respuesta_tramites_dgh.COLS_NUEVAS`.
COLS_NUEVAS = ["FECHA DE CARGUE ", "CODIGO RESPUESTA ", "VALOR ACEPTADO", "OBSERVACION"]
#: «LO MAXIMO EN FACTURAS SON 400» (CO-27).
MAX_FACTURAS_LOTE = 400
#: Con estos dos códigos el hospital no acepta nada: el valor aceptado es 0 (CO-28).
CODIGOS_SIN_ACEPTAR = ("RE9901", "RE9502")
EXTEMPORANEA = "RE9502"
#: Sin código guardado ni en el escrito, «no se acepta» va con RE9901 en DGH (DGH-18).
CODIGO_POR_DEFECTO = "RE9901"
#: Sin estas columnas el export no sirve para el masivo (las de `masivo_tramites_dgh`).
REQUERIDAS = (
    "FacturaCartera.Factura",
    "EstadoActual",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ValorObjecion",
)
COL_FACTURA = "FacturaCartera.Factura"
COL_ESTADO = "EstadoActual"
COL_OID = "ListadoConceptos.Oid"
COL_CONCEPTO = "ListadoConceptos.ConceptoObjecion.Codigo"
COL_VALOR = "ListadoConceptos.ValorObjecion"
COL_CONSECUTIVO = "Consecutivo"
COL_ENTIDAD = "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad"
#: Las columnas del export de SEGUIMIENTO en los masivos que ya se mandaron (CO-26).
COLUMNAS_DEL_EXPORT = 34
#: El tope de una celda de Excel.
LIMITE_CELDA_EXCEL = 32_767
#: De a cuántos se pregunta a la base.
TROZO = 500
#: Donde queda, en el proceso, qué facturas salieron y cuándo.
LLAVE_EN_EL_PROCESO = "masivos_del_ing"
#: Lo que ve el historial del proceso.
ACCION = "MASIVO_ING"

COLS_REVISAR = [
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO",
    "ListadoConceptos.Oid",
    "CONCEPTO",
    "VALOR OBJETADO",
    "MOTIVO",
    "CODIGO RESPUESTA DEL MOTOR",
    "RESPUESTA DEL MOTOR",
    "HOJA Y FILA",
]

# Los caracteres que openpyxl no deja escribir (los mismos de `utils.excel_seguro`).
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
# Lo que Windows no deja en el nombre de un archivo.
_NO_VA_EN_UN_NOMBRE = re.compile(r'[\\/:*?"<>|]+')


class SinElExport(ValueError):
    """El libro (o el archivo que se subió) no trae el export de SEGUIMIENTO con el Oid."""


# ── Los motivos ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Motivo:
    clave: str
    texto: str
    #: True: es de NO_VAN_EN_EL_MASIVO (no pide nada); False: del REVISAR.
    no_va: bool = False


ANULADA = Motivo("ANULADA", "Objeción anulada en DGH", no_va=True)
SIN_OID = Motivo(
    "SIN_OID", "El renglón no trae ListadoConceptos.Oid: sin él DGH no sabe a qué concepto va"
)
OID_REPETIDO = Motivo("OID_REPETIDO", "El Oid sale más de una vez en el export: revise el libro")
NO_ESTA = Motivo("NO_ESTA", "No está en el motor: falta «Importar a la bandeja»")
SIN_RESPUESTA = Motivo("SIN_RESPUESTA", "Sin respuesta en el motor: analícela en la Bandeja")
SIN_CALIFICAR = Motivo(
    "SIN_CALIFICAR", "Sin calificar: califíquela en la Bandeja (LISTO o NO LISTO)"
)
ESCRITO_CAMBIO = Motivo(
    "ESCRITO_CAMBIO",
    "El escrito cambió después de calificarlo: vuelva a calificarlo en la Bandeja",
)
CODIGO_OTRO = Motivo(
    "CODIGO", "El MASIVO solo lleva RE9901 o RE9502 (CO-28): este renglón va a mano en DGH"
)
ACEPTA = Motivo("ACEPTA", "Acepta plata: va a mano en DGH (el MASIVO va con 0, CO-28)")
CALIDAD = Motivo(
    "CALIDAD",
    "Calidad (CL): la contestan las médicas (MG-26, P-10). Si ya la contestaron en DGH, la "
    "factura no va en el masivo (DS-28); si no, decida usted",
)
VACIA = Motivo("VACIA", "La respuesta quedó vacía al limpiarla para DGH: revise el escrito")
INSTRUCCIONES = Motivo(
    "INSTRUCCIONES", "El escrito trae instrucciones del motor: corríjalo antes de mandarlo"
)
LARGA = Motivo("LARGA", "La respuesta pasa de 32.767 letras, el tope de una celda de Excel")
FACTURA_A_MEDIAS = Motivo(
    "FACTURA_A_MEDIAS",
    "Su respuesta está lista, pero la factura tiene renglones pendientes: una factura no se "
    "parte (CO-27)",
)


# ── El export ────────────────────────────────────────────────────────────────


@dataclass
class Renglon:
    """Un renglón del export de SEGUIMIENTO, tal cual, con lo que hace falta para cruzarlo."""

    hoja: str
    fila: int  # la del Excel (base 1)
    valores: list  # del ancho del encabezado
    factura: str
    consecutivo: str
    oid: str
    concepto: str
    valor: float
    anulada: bool
    entidad_del_export: str


@dataclass
class Export:
    encabezado: list
    renglones: list[Renglon]
    hojas: list[str]
    avisos: list[str] = field(default_factory=list)


def _sin_vacias_al_final(fila: Iterable) -> list:
    cabeza = list(fila)
    while cabeza and (cabeza[-1] is None or str(cabeza[-1]).strip() == ""):
        cabeza.pop()
    return cabeza


def _codigo(texto: Any) -> str:
    """«TA0801», sin espacios ni lo que venga detrás («TA08 01 TARIFAS…» → TA0801)."""
    from app.services.respuesta_del_concepto import _codigo_de_glosa

    return _codigo_de_glosa(texto)


def _oid(v: Any) -> str:
    return entrada_unica._texto(v).strip()


def _renglon(hoja: str, fila: int, valores: list, i_base: dict[str, int]) -> Renglon:
    def dato(col: str) -> Any:
        j = i_base.get(col)
        return valores[j] if j is not None else None

    return Renglon(
        hoja=hoja,
        fila=fila,
        valores=valores,
        factura=entrada_unica._factura(dato(COL_FACTURA)),
        consecutivo=entrada_unica._texto(dato(COL_CONSECUTIVO)),
        oid=_oid(dato(COL_OID)),
        concepto=_codigo(dato(COL_CONCEPTO)),
        valor=_a_float(dato(COL_VALOR)),
        anulada=entrada_unica._texto(dato(COL_ESTADO)).upper().startswith("ANULAD"),
        entidad_del_export=entrada_unica._texto(dato(COL_ENTIDAD)),
    )


def leer_export(contenido: bytes) -> Export:
    """El encabezado y los renglones del export de SEGUIMIENTO: las hojas de conceptos del
    libro de Cartera (I y R), reconocidas por su encabezado como en `entrada_unica`, o la
    hoja del export suelto. Sin el Oid: `SinElExport`."""
    try:
        wb = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001 — se dice qué pasó, con su causa
        raise SinElExport(
            f"No se pudo abrir el archivo como Excel ({type(e).__name__}). Suba el .xlsx."
        ) from e
    encabezado: Optional[list] = None
    base: list[str] = []
    renglones: list[Renglon] = []
    hojas: list[str] = []
    avisos: list[str] = []
    sin_oid: list[str] = []
    try:
        for ws in wb.worksheets:
            filas = list(ws.iter_rows(values_only=True))
            n, idx = entrada_unica._encabezado(filas, CONCEPTO_COLS, 4)
            if n < 0 or "factura" not in idx or "concepto_codigo" not in idx:
                continue
            cabeza = _sin_vacias_al_final(filas[n])
            nombres = [str(h or "").strip() for h in cabeza]
            faltan = [c for c in REQUERIDAS if c not in nombres]
            if faltan:
                sin_oid.append(f"a la hoja «{ws.title}» le faltan {', '.join(faltan)}")
                continue
            ix = {}
            for j, nombre in enumerate(nombres):
                ix.setdefault(nombre, j)
            datos = [
                (num, f)
                for num, f in enumerate(filas[n + 1 :], start=n + 2)
                if f
                and entrada_unica._factura(f[ix[COL_FACTURA]] if ix[COL_FACTURA] < len(f) else None)
            ]
            codigos = [
                _codigo(f[ix[COL_CONCEPTO]] if ix[COL_CONCEPTO] < len(f) else None)
                for _, f in datos
            ]
            if datos and sum(1 for c in codigos if c.startswith("DE")) > len(datos) / 2:
                avisos.append(
                    f"La hoja «{ws.title}» trae devoluciones (conceptos DE): no van en el masivo, "
                    "tienen su propio trámite (DS-22)."
                )
                continue
            if encabezado is None:
                encabezado, base = cabeza, nombres
            elif nombres != base:
                otras = [c for c in nombres if c and c not in base]
                avisos.append(
                    f"La hoja «{ws.title}» trae las columnas distintas a las de «{hojas[0]}»: se "
                    "acomodaron por su nombre"
                    + (f", y estas no van: {', '.join(otras)}" if otras else "")
                    + "."
                )
            hojas.append(ws.title)
            i_base = {nombre: j for j, nombre in reversed(list(enumerate(base)))}
            for num, f in datos:
                if nombres == base:
                    valores = list(f[: len(base)]) + [None] * (len(base) - len(f))
                else:
                    valores = [
                        f[ix[nombre]] if nombre in ix and ix[nombre] < len(f) else None
                        for nombre in base
                    ]
                renglones.append(_renglon(ws.title, num, valores, i_base))
    finally:
        wb.close()
    if encabezado is None:
        if sin_oid:
            raise SinElExport(
                "No trae el export de SEGUIMIENTO de DGH con el Oid de cada concepto: "
                + "; ".join(sin_oid)
                + ". El de RECEPCIÓN no sirve, porque no trae el Oid (CO-26)."
            )
        raise SinElExport(
            "No trae las hojas de conceptos de DGH (I y R, el export de SEGUIMIENTO). El "
            "masivo sale de esas hojas."
        )
    if sin_oid:
        avisos.append("No van, porque no son el export de SEGUIMIENTO: " + "; ".join(sin_oid) + ".")
    if len(encabezado) != COLUMNAS_DEL_EXPORT:
        avisos.append(
            f"El export trae {len(encabezado)} columnas; los masivos que ya se mandaron llevaban "
            f"{COLUMNAS_DEL_EXPORT} (CO-26). Revíselo antes de mandarlo."
        )
    return Export(encabezado=encabezado, renglones=renglones, hojas=hojas, avisos=avisos)


# ── La respuesta del motor para cada Oid ─────────────────────────────────────


def _trozos(cosas: list, n: int = TROZO) -> Iterable[list]:
    for i in range(0, len(cosas), n):
        yield cosas[i : i + n]


def _formas(oid: str) -> set[str]:
    """Como puede estar guardado el Oid: «637422» o «637422.0» si la importación lo leyó
    como número con decimales."""
    formas = {oid}
    if oid.isdigit():
        formas |= {str(int(oid)), f"{int(oid)}.0"}
    return formas


def _forma_canonica(guardado: Any) -> str:
    t = str(guardado or "").strip()
    if t.endswith(".0") and t[:-2].isdigit():
        t = t[:-2]
    return str(int(t)) if t.isdigit() else t


@dataclass
class _DelMotor:
    """Lo que el motor tiene de un Oid: su concepto, la glosa del libro y la respuesta."""

    concepto: Any
    libro: Any
    escrito: Any  # respuesta_del_concepto.EscritoDelRenglon
    textos_del_caso: str


def respuestas_por_oid(db: Session, oids: Iterable[str]) -> dict[str, _DelMotor]:
    """El concepto del motor de cada Oid y su respuesta. Si el Oid está en varias glosas
    del libro, cuenta la más adelantada, como en «Cómo va cada entidad»
    (`avance_del_libro._PREFERENCIA`). Las glosas ocultas no cuentan. Unas pocas consultas
    por cada 500 Oid."""
    from app.services.respuesta_del_concepto import OCULTA, escritos_de_los_renglones

    pedidos = sorted({o for o in oids if o})
    forma_de: dict[str, str] = {}
    for o in pedidos:
        for f in _formas(o):
            forma_de[f] = o
    candidatos: dict[str, list[ConceptoGlosaRecord]] = {}
    for trozo in _trozos(sorted(forma_de)):
        for c in db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.oid_dgh.in_(trozo)):
            oid = forma_de.get(str(c.oid_dgh or "").strip()) or _forma_canonica(c.oid_dgh)
            candidatos.setdefault(oid, []).append(c)
    ids_libros = sorted({c.glosa_id for lista in candidatos.values() for c in lista})
    libros: dict[int, GlosaRecord] = {}
    for trozo in _trozos(ids_libros):
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(trozo)):
            if (g.estado or "").strip().upper() != OCULTA:
                libros[g.id] = g

    def preferencia(c: ConceptoGlosaRecord) -> tuple:
        g = libros[c.glosa_id]
        grupo = avance_del_libro.grupo_de(g.estado, g.workflow_state, g.veredicto_radicar, True)
        return (-avance_del_libro._PREFERENCIA[grupo], g.id, c.id)

    elegido: dict[str, ConceptoGlosaRecord] = {}
    for oid, lista in candidatos.items():
        vivos = [c for c in lista if c.glosa_id in libros]
        if vivos:
            elegido[oid] = min(vivos, key=preferencia)

    usados = sorted({c.glosa_id for c in elegido.values()})
    conceptos_de: dict[int, list[ConceptoGlosaRecord]] = {}
    for trozo in _trozos(usados):
        for c in (
            db.query(ConceptoGlosaRecord)
            .filter(ConceptoGlosaRecord.glosa_id.in_(trozo))
            .order_by(ConceptoGlosaRecord.id)
        ):
            conceptos_de.setdefault(c.glosa_id, []).append(c)
    ids_conceptos = sorted({c.id for lista in conceptos_de.values() for c in lista})
    copias: dict[int, GlosaRecord] = {}
    for trozo in _trozos(ids_conceptos):
        for g in (
            db.query(GlosaRecord)
            .filter(GlosaRecord.responde_concepto_id.in_(trozo))
            .order_by(GlosaRecord.id.asc())
        ):
            copias[g.responde_concepto_id] = g  # la más nueva, como `copias_de`

    escrito_de: dict[int, Any] = {}
    textos_de: dict[int, str] = {}
    for gid in usados:
        libro = libros[gid]
        conceptos = conceptos_de.get(gid, [])
        for e in escritos_de_los_renglones(libro, conceptos, copias):
            escrito_de[e.concepto.id] = e
        textos_de[gid] = "\n".join(
            [libro.texto_glosa_original or "", libro.observacion_eps or ""]
            + [c.observacion_eps or "" for c in conceptos]
        )
    return {
        oid: _DelMotor(
            concepto=c,
            libro=libros[c.glosa_id],
            escrito=escrito_de[c.id],
            textos_del_caso=textos_de[c.glosa_id],
        )
        for oid, c in elegido.items()
        if c.id in escrito_de
    }


def _glosa_para_limpiar(escrito: Any, libro: Any) -> Any:
    """La glosa con que se limpia el texto (`limpiar_dictamen_para_dgh`). El texto fijo de
    la extemporánea se vuelve a escribir con los días de la glosa: si la que lo contesta no
    los tiene, van los del libro; y si tampoco, se limpia el escrito tal cual, para no poner
    unos días de relleno."""
    g = escrito.glosa
    modelo = str(getattr(g, "modelo_ia", "") or "")
    dias = int(
        getattr(g, "dias_radicacion_dgh", 0) or getattr(libro, "dias_radicacion_dgh", 0) or 0
    )
    if "texto_fijo/extemporanea" in modelo.lower() and dias <= 0:
        modelo = ""
    return SimpleNamespace(id=getattr(g, "id", None), modelo_ia=modelo, dias_radicacion_dgh=dias)


def _por_que_no_esta_lista(libro: Any, escrito: Any) -> Optional[Motivo]:
    """None si la respuesta ya se puede subir; si no, el motivo. Con las reglas de la
    Bandeja (`avance_del_libro.grupo_de`) y el veredicto guardado
    (`veredicto_guardado.leer`)."""
    from app.services.codigo_de_respuesta import del_texto_fijo

    grupo = avance_del_libro.grupo_de(libro.estado, libro.workflow_state, None, True)
    if grupo in ("radicada", "respondida"):
        return None
    if grupo == "cerrada":
        cual = (libro.estado or libro.workflow_state or "").strip().upper()
        return Motivo("CERRADA", f"Está cerrada en el motor ({cual}): no lleva respuesta")
    if del_texto_fijo(escrito.html):
        return None
    if not escrito.de_la_factura and escrito.glosa is libro:
        # La respuesta del concepto está, pero no la glosa que lo contestó, que es la que
        # guarda su calificación (lo que dejó la herramienta de PN-62).
        return SIN_CALIFICAR
    v = veredicto_guardado.leer(escrito.glosa)
    if v["estado"] == veredicto_guardado.LISTO:
        return None
    if v["estado"] == veredicto_guardado.NO_LISTO:
        primero = next((str(m) for m in v.get("motivos") or [] if str(m).strip()), "")
        return Motivo(
            "NO_LISTO",
            "NO LISTO en el motor"
            + (f": {primero[:300]}" if primero else "")
            + ". Corríjala en la Bandeja",
        )
    if v["estado"] == veredicto_guardado.ESCRITO_CAMBIO:
        return ESCRITO_CAMBIO
    return SIN_CALIFICAR


# ── Qué va y qué no ──────────────────────────────────────────────────────────


@dataclass
class Resultado:
    """Lo que pasó con un renglón del export."""

    renglon: Renglon
    entidad: str
    motivo: Optional[Motivo] = None
    codigo: str = ""
    texto: str = ""


def _pesos(valor: float) -> str:
    """Como `masivo_tramites_dgh.pesos`: «$1.234.567» y los centavos si los hay."""
    entero = f"{int(valor):,}".replace(",", ".")
    centavos = round(abs(valor) * 100) % 100
    return f"${entero},{centavos:02d}" if centavos else f"${entero}"


def calificar(
    renglones: list[Renglon],
    del_motor: dict[str, _DelMotor],
    entidad_de: Any,
    ya_salieron: Optional[dict[str, str]] = None,
) -> list[Resultado]:
    """El resultado de cada renglón, en el orden del export. `entidad_de(renglon)` dice su
    entidad; `ya_salieron`, las facturas de un MASIVO anterior y cuándo salieron."""
    from app.services.codigo_de_respuesta import del_texto_fijo
    from app.services.exportar_dgh import instrucciones_del_motor, limpiar_dictamen_para_dgh

    ya_salieron = ya_salieron or {}
    veces = Counter(r.oid for r in renglones if r.oid and not r.anulada)
    limpios: dict[tuple, str] = {}
    marcas_de: dict[tuple, list[str]] = {}
    salida: list[Resultado] = []
    for r in renglones:
        res = Resultado(renglon=r, entidad=entidad_de(r))
        salida.append(res)
        if r.anulada:
            res.motivo = ANULADA
            continue
        if r.factura in ya_salieron:
            res.motivo = Motivo("YA_SALIO", f"Ya salió en {ya_salieron[r.factura]}", no_va=True)
            continue
        if not r.oid:
            res.motivo = SIN_OID
            continue
        if veces[r.oid] > 1:
            res.motivo = OID_REPETIDO
            continue
        m = del_motor.get(r.oid)
        if m is None:
            res.motivo = NO_ESTA
            continue
        e = m.escrito
        if not e.html:
            res.motivo = SIN_RESPUESTA
            continue
        no_lista = _por_que_no_esta_lista(m.libro, e)
        if no_lista is not None:
            res.motivo = no_lista
            continue
        codigo = (e.codigo or "").strip().upper()
        if not codigo and float(e.aceptado or 0) <= 0:
            codigo = CODIGO_POR_DEFECTO
        res.codigo = codigo
        if codigo not in CODIGOS_SIN_ACEPTAR:
            res.motivo = Motivo(
                CODIGO_OTRO.clave, f"Código {codigo or 'sin definir'}: {CODIGO_OTRO.texto}"
            )
            continue
        if float(e.aceptado or 0) > 0:
            res.motivo = Motivo(
                ACEPTA.clave,
                ("El escrito de la factura acepta " if e.de_la_factura else "Acepta ")
                + f"{_pesos(float(e.aceptado))}"
                + (" y no se sabe de qué renglón" if e.de_la_factura else "")
                + ": va a mano en DGH (el MASIVO va con 0, CO-28)",
            )
            continue
        para_limpiar = _glosa_para_limpiar(e, m.libro)
        llave = (para_limpiar.id, para_limpiar.modelo_ia, para_limpiar.dias_radicacion_dgh, e.html)
        if llave not in limpios:
            limpios[llave] = limpiar_dictamen_para_dgh(e.html, para_limpiar)
        texto = _CONTROL.sub("", limpios[llave] or "").strip()
        res.texto = texto
        # La calidad a tiempo va al REVISAR con el texto que tenga el motor (el de la
        # médica, si se trajo de DGH): así se decide con él a la vista.
        if r.concepto.startswith("CL") and codigo != EXTEMPORANEA:
            res.motivo = CALIDAD
            continue
        if not texto:
            res.motivo = VACIA
            continue
        if not del_texto_fijo(e.html):
            llave_marcas = (m.libro.id, texto)
            if llave_marcas not in marcas_de:
                marcas_de[llave_marcas] = instrucciones_del_motor(texto, m.textos_del_caso)
            marcas = marcas_de[llave_marcas]
            if marcas:
                res.motivo = Motivo(
                    INSTRUCCIONES.clave,
                    f"{INSTRUCCIONES.texto} ({'; '.join(str(x) for x in marcas[:3])})",
                )
                continue
        if len(texto) > LIMITE_CELDA_EXCEL:
            res.motivo = LARGA
            continue

    # Una factura no se parte: si un renglón suyo no va, ninguno va.
    a_medias = {
        res.renglon.factura for res in salida if res.motivo is not None and not res.motivo.no_va
    }
    for res in salida:
        if res.motivo is None and res.renglon.factura in a_medias:
            res.motivo = FACTURA_A_MEDIAS
    return salida


# ── Los archivos ─────────────────────────────────────────────────────────────


def _poner(ws: Any, fila: int, columna: int, valor: Any) -> None:
    """Escribe la celda tal cual. Un texto va como texto aunque empiece con «=»: así
    openpyxl no lo vuelve fórmula y DGH recibe lo que dice el export."""
    celda = ws.cell(row=fila, column=columna)
    if isinstance(valor, str):
        celda.value = _CONTROL.sub("", valor)
        celda.data_type = "s"
    else:
        celda.value = valor


def escribir_masivo(encabezado: list, filas: list[list]) -> bytes:
    """El MASIVO: la hoja del export con su encabezado y las cuatro del cargue, como
    `masivo_tramites_dgh.escribir`."""
    wb = Workbook()
    ws = wb.active
    ws.title = HOJA
    cabeza = list(encabezado) + COLS_NUEVAS
    for j, h in enumerate(cabeza, start=1):
        _poner(ws, 1, j, h)
    for i, f in enumerate(filas, start=2):
        for j, v in enumerate(f, start=1):
            _poner(ws, i, j, v)
    columna_fecha = len(encabezado) + 1
    for i in range(2, len(filas) + 2):
        ws.cell(row=i, column=columna_fecha).number_format = "DD/MM/YYYY"
    for j, h in enumerate(cabeza, start=1):
        ws.column_dimensions[get_column_letter(j)].width = max(12, min(42, len(str(h)) + 4))
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _igual(a: Any, b: Any) -> bool:
    if isinstance(a, datetime) and isinstance(b, datetime):
        return abs((a - b).total_seconds()) < 0.001
    if isinstance(a, datetime) and isinstance(b, date):
        return a.date() == b and a.time() == datetime.min.time()
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-6
    return (a if a is not None else "") == (b if b is not None else "")


def comprobar(contenido: bytes, encabezado: list, esperadas: list[list]) -> list[str]:
    """Relee el MASIVO escrito: el encabezado, cuántos renglones, que las columnas del
    export no cambiaron, que las cuatro del cargue están llenas y que no se repite ningún
    Oid. Lista vacía: todo bien (como `masivo_tramites_dgh.comprobar`)."""
    wb = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        hoja = ws.title
        filas = [list(f) for f in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    quejas = []
    if hoja != HOJA:
        quejas.append(f"la hoja se llama «{hoja}» y no «{HOJA}»")
    cabeza = [(h if h is not None else "") for h in (filas[0] if filas else [])]
    if cabeza != [*(h if h is not None else "" for h in encabezado), *COLS_NUEVAS]:
        quejas.append("el encabezado no es el del export más las cuatro columnas del cargue")
    datos = filas[1:]
    if len(datos) != len(esperadas):
        quejas.append(f"tiene {len(datos)} renglones y debían ser {len(esperadas)}")
    ancho = len(encabezado)
    distintas = sum(
        1
        for leida, esperada in zip(datos, esperadas)
        for a, b in zip(leida[:ancho], esperada[:ancho])
        if not _igual(a, b)
    )
    if distintas:
        quejas.append(f"{distintas} celdas de las columnas del export cambiaron")
    vacias = sum(
        1 for f in datos for c in (f[ancho : ancho + 4] + [None] * 4)[:4] if c in (None, "")
    )
    if vacias:
        quejas.append(f"{vacias} celdas vacías en las cuatro columnas del cargue")
    try:
        j_oid = [str(h or "").strip() for h in encabezado].index(COL_OID)
    except ValueError:
        j_oid = None
    if j_oid is not None:
        repetidos = [o for o, n in Counter(str(f[j_oid]) for f in datos).items() if n > 1]
        if repetidos:
            quejas.append(f"{len(repetidos)} Oid salen más de una vez")
    return quejas


def correo(entidad: str, archivos: list[tuple[str, int, int, float]]) -> str:
    """El correo para el Ing. Nelson (CO-30), igual al de `masivo_tramites_dgh.correo`."""
    lineas = [
        f"Asunto: Cargue masivo trámite de objeciones - {entidad}",
        "",
        "Buen día Ing. Nelson",
        "",
        f"Adjunto el archivo para el cargue masivo del trámite de objeciones de {entidad}:",
        "",
    ]
    for nombre, facturas, items, valor in archivos:
        lineas.append(f"- {nombre}: {facturas} facturas, {items} ítems, valor {_pesos(valor)}")
    lineas += [
        "",
        "Todas las glosas van con valor aceptado en 0.",
        "",
        "Quedo atento, gracias",
        "",
        "(Recuerde adjuntar el archivo antes de enviar.)",
    ]
    return "\n".join(lineas)


def _nombre_de(entidad: str) -> str:
    limpio = _NO_VA_EN_UN_NOMBRE.sub("-", entidad.strip().upper())
    return re.sub(r"\s+", " ", limpio).strip(" .-")[:80] or "SIN ENTIDAD"


@dataclass
class Archivo:
    nombre: str
    entidad: str
    facturas: list[str]
    renglones: int
    valor: float
    contenido: bytes


@dataclass
class Masivo:
    """Lo que sale: los archivos, lo que quedó por fuera, los correos y la comprobación."""

    fecha_cargue: date
    archivos: list[Archivo]
    resultados: list[Resultado]
    correos: dict[str, str]
    quejas: list[str]
    avisos: list[str]
    ya_salieron: int
    zip: bytes = b""

    @property
    def facturas(self) -> list[str]:
        return [f for a in self.archivos for f in a.facturas]

    @property
    def renglones(self) -> int:
        return sum(a.renglones for a in self.archivos)

    @property
    def revisar(self) -> list[Resultado]:
        return [r for r in self.resultados if r.motivo is not None and not r.motivo.no_va]

    @property
    def no_van(self) -> list[Resultado]:
        return [r for r in self.resultados if r.motivo is not None and r.motivo.no_va]

    @property
    def entidades(self) -> list[str]:
        return list(dict.fromkeys(a.entidad for a in self.archivos))


def armar(
    export: Export,
    resultados: list[Resultado],
    fecha_cargue: date,
    maximo: int = MAX_FACTURAS_LOTE,
) -> Masivo:
    """Los MASIVO de cada entidad (máximo `maximo` facturas por archivo, sin partir
    ninguna), su correo y la comprobación de cada archivo."""
    por_entidad: dict[str, dict[str, list[list]]] = {}
    valor_de: dict[str, float] = {}
    for res in resultados:
        if res.motivo is not None:
            continue
        r = res.renglon
        facturas = por_entidad.setdefault(res.entidad, {})
        facturas.setdefault(r.factura, []).append(
            list(r.valores) + [fecha_cargue, res.codigo, 0, res.texto]
        )
        valor_de[r.factura] = valor_de.get(r.factura, 0.0) + float(r.valor or 0)
    archivos: list[Archivo] = []
    correos: dict[str, str] = {}
    quejas: list[str] = []
    for entidad, facturas in por_entidad.items():
        orden = list(facturas)
        grupos = [orden[i : i + maximo] for i in range(0, len(orden), maximo)]
        base = f"MASIVO {_nombre_de(entidad)} {fecha_cargue:%d%m%Y}"
        de_la_entidad = []
        for n, lote in enumerate(grupos, 1):
            nombre = f"{base}.xlsx" if len(grupos) == 1 else f"{base} LOTE {n:02d}.xlsx"
            filas = [f for fac in lote for f in facturas[fac]]
            contenido = escribir_masivo(export.encabezado, filas)
            quejas += [f"{nombre}: {q}" for q in comprobar(contenido, export.encabezado, filas)]
            archivo = Archivo(
                nombre=nombre,
                entidad=entidad,
                facturas=lote,
                renglones=len(filas),
                valor=round(sum(valor_de[f] for f in lote), 2),
                contenido=contenido,
            )
            archivos.append(archivo)
            de_la_entidad.append((nombre, len(lote), len(filas), archivo.valor))
        correos[entidad] = correo(_nombre_de(entidad), de_la_entidad)
    return Masivo(
        fecha_cargue=fecha_cargue,
        archivos=archivos,
        resultados=resultados,
        correos=correos,
        quejas=quejas,
        avisos=list(export.avisos),
        ya_salieron=len(
            {r.renglon.factura for r in resultados if r.motivo and r.motivo.clave == "YA_SALIO"}
        ),
    )


def revisar_xlsx(masivo: Masivo) -> bytes:
    """«REVISAR (no se sube)»: lo que necesita algo, y en otra hoja lo que no va."""
    wb = Workbook()
    wb.remove(wb.active)
    for nombre, lista in (("REVISAR", masivo.revisar), ("NO_VAN_EN_EL_MASIVO", masivo.no_van)):
        ws = wb.create_sheet(nombre)
        for j, h in enumerate(COLS_REVISAR, start=1):
            _poner(ws, 1, j, h)
        for i, res in enumerate(lista, start=2):
            r = res.renglon
            for j, v in enumerate(
                [
                    res.entidad,
                    r.factura,
                    r.consecutivo,
                    r.oid,
                    r.concepto,
                    r.valor,
                    res.motivo.texto if res.motivo else "",
                    res.codigo,
                    res.texto[:LIMITE_CELDA_EXCEL],
                    f"{r.hoja}, fila {r.fila}",
                ],
                start=1,
            ):
                _poner(ws, i, j, v)
        for j, ancho in enumerate((28, 16, 12, 14, 10, 14, 70, 14, 70, 14), start=1):
            ws.column_dimensions[get_column_letter(j)].width = ancho
        ws.freeze_panes = "A2"
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def leame(masivo: Masivo, origen: str, generado_por: str, generado_en: datetime) -> str:
    """El LEAME del ZIP: qué es cada archivo, de dónde salió y cómo se comprobó."""
    lineas = [
        "MASIVO PARA EL ING. NELSON (trámite de objeciones en DGH)",
        f"Lo armó el Motor de Glosas el {generado_en:%d/%m/%Y a las %H:%M}, para {generado_por}.",
        f"De dónde salió: {origen}.",
        "",
        f"FECHA DE CARGUE {masivo.fecha_cargue:%d/%m/%Y} · CODIGO RESPUESTA RE9901 o RE9502 · "
        "VALOR ACEPTADO 0 en todos los renglones.",
        "",
        "LO QUE SE MANDA (un correo por entidad, con sus archivos):",
    ]
    if not masivo.archivos:
        lineas.append("- Nada: ninguna factura tiene listos todos sus renglones. Mire el REVISAR.")
    for entidad in masivo.entidades:
        de_ella = [a for a in masivo.archivos if a.entidad == entidad]
        lineas.append(
            f"- {entidad}: {sum(len(a.facturas) for a in de_ella)} facturas, "
            f"{sum(a.renglones for a in de_ella)} ítems, "
            f"{_pesos(sum(a.valor for a in de_ella))}, en "
            + ", ".join(a.nombre for a in de_ella)
            + f". Correo: «{_nombre_correo(entidad, masivo.fecha_cargue)}»."
        )
    lineas += ["", "LO QUE NO VA (está en «" + _nombre_revisar(masivo.fecha_cargue) + "»):"]
    if not masivo.revisar and not masivo.no_van:
        lineas.append("- Nada: todos los renglones van.")
    if masivo.revisar:
        facturas = len({r.renglon.factura for r in masivo.revisar})
        lineas.append(
            f"- Hoja REVISAR: {_cuantos(len(masivo.revisar), 'renglón', 'renglones')} de "
            f"{_cuantos(facturas, 'factura', 'facturas')}. Cada uno dice por qué y trae la "
            "respuesta del motor cuando la hay:"
        )
        for texto, n in Counter(_motivo_corto(r.motivo) for r in masivo.revisar).most_common():
            lineas.append(f"    {n} · {texto}")
    if masivo.no_van:
        lineas.append(
            f"- Hoja NO_VAN_EN_EL_MASIVO: {_cuantos(len(masivo.no_van), 'renglón', 'renglones')}:"
        )
        for texto, n in Counter(_motivo_corto(r.motivo) for r in masivo.no_van).most_common():
            lineas.append(f"    {n} · {texto}")
    if masivo.avisos:
        lineas += ["", "AVISOS:"] + [f"- {a}" for a in masivo.avisos]
    lineas += [
        "",
        "CÓMO SE ARMÓ",
        "- Los renglones son los del export de SEGUIMIENTO de DGH, tal cual, con sus columnas y "
        "su Oid (CO-26). La hoja de devoluciones no va (DS-22).",
        "- La respuesta de cada renglón es la que tiene el motor para su ListadoConceptos.Oid, "
        "la misma del PDF radicable, limpia como en el Formato DGH.",
        "- Una factura va solo si todos sus renglones están listos (LISTO, respondida, radicada "
        "o el texto fijo de la ratificada o la extemporánea), con RE9901 o RE9502 y sin aceptar "
        "plata. Máximo 400 facturas por archivo, sin partir ninguna (CO-27).",
        "- La calidad (CL) a tiempo queda en el REVISAR: la contestan las médicas (MG-26, "
        "P-10). Las facturas que las médicas ya trabajaron en DGH no van en el masivo "
        "(DS-28). El motor no ve DGH: revise esas facturas antes de mandarlo.",
        "",
        "COMPROBACIÓN (se volvió a leer cada archivo escrito):",
    ]
    if masivo.quejas:
        lineas += ["- OJO, NO LO MANDE ASÍ. Encontró:"] + [f"    {q}" for q in masivo.quejas]
    elif masivo.archivos:
        lineas.append(
            "- Bien: las columnas del export no cambiaron, las cuatro del cargue están llenas, "
            "ningún Oid se repite y cada archivo tiene los renglones que debía."
        )
    else:
        lineas.append("- No hay archivos que comprobar.")
    for entidad in masivo.entidades:
        lineas += ["", f"===== CORREO · {entidad} =====", masivo.correos.get(entidad, "")]
    return "\n".join(lineas) + "\n"


def _cuantos(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _motivo_corto(m: Optional[Motivo]) -> str:
    if m is None:
        return ""
    if m.clave in ("NO_LISTO", "INSTRUCCIONES", "CODIGO", "ACEPTA", "YA_SALIO", "CERRADA"):
        return {
            "NO_LISTO": "NO LISTO en el motor",
            "INSTRUCCIONES": INSTRUCCIONES.texto,
            "CODIGO": CODIGO_OTRO.texto,
            "ACEPTA": ACEPTA.texto,
            "YA_SALIO": "Ya salió en un MASIVO anterior de este libro",
            "CERRADA": "Cerrada en el motor",
        }[m.clave]
    return m.texto


def _nombre_correo(entidad: str, fecha: date) -> str:
    return f"MASIVO {_nombre_de(entidad)} {fecha:%d%m%Y} - CORREO ING NELSON.txt"


def _nombre_revisar(fecha: date) -> str:
    return f"MASIVO {fecha:%d%m%Y} - REVISAR (no se sube).xlsx"


def empacar(masivo: Masivo, origen: str, generado_por: str) -> bytes:
    """El ZIP: los MASIVO, un correo por entidad, el REVISAR y el LEAME."""
    generado_en = ahora_utc().astimezone(TZ_BOGOTA)
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            f"LEAME - MASIVO {masivo.fecha_cargue:%d%m%Y}.txt",
            leame(masivo, origen, generado_por, generado_en),
        )
        for a in masivo.archivos:
            z.writestr(a.nombre, a.contenido)
        for entidad, texto in masivo.correos.items():
            z.writestr(_nombre_correo(entidad, masivo.fecha_cargue), texto + "\n")
        if masivo.revisar or masivo.no_van:
            z.writestr(_nombre_revisar(masivo.fecha_cargue), revisar_xlsx(masivo))
    masivo.zip = salida.getvalue()
    return masivo.zip


# ── Desde un proceso de «Subir Excel», o desde un export suelto ──────────────


def ya_salieron_del_proceso(proceso: ProcesoEntradaRecord) -> dict[str, str]:
    """Las facturas que ya salieron en un MASIVO de este libro: factura → «el MASIVO del
    dd/mm/aaaa hh:mm (quién)»."""
    salida: dict[str, str] = {}
    for m in procesos_entrada._resultado(proceso).get(LLAVE_EN_EL_PROCESO) or []:
        try:
            cuando = datetime.fromisoformat(str(m.get("en"))).astimezone(TZ_BOGOTA)
            etiqueta = f"el MASIVO del {cuando:%d/%m/%Y %H:%M}"
        except (TypeError, ValueError):
            etiqueta = "un MASIVO anterior"
        if m.get("por"):
            etiqueta += f" ({m['por']})"
        for f in m.get("facturas") or []:
            salida.setdefault(str(f), etiqueta)
    return salida


def _entidades_del_libro(db: Session, proceso: ProcesoEntradaRecord) -> dict[tuple[str, str], str]:
    """(factura, consecutivo) → la entidad del libro, como en «Cómo va cada entidad»; y
    (factura, "") para las que no traen consecutivo."""
    mapa: dict[tuple[str, str], str] = {}
    try:
        por_entidad = avance_del_libro.glosas_del_proceso(db, proceso)
    except avance_del_libro.SinElLibro:
        return mapa
    for entidad, lista in por_entidad.items():
        for factura, consecutivo, _valor in lista:
            f = entrada_unica._factura(factura)
            mapa.setdefault((f, entrada_unica._texto(consecutivo)), entidad)
            mapa.setdefault((f, ""), entidad)
    return mapa


def _entidad_del_export(r: Renglon) -> str:
    return _normalizar_eps_canonica(r.entidad_del_export) if r.entidad_del_export else ""


def del_proceso(
    db: Session,
    proceso: ProcesoEntradaRecord,
    *,
    fecha_cargue: date,
    incluir_ya_salieron: bool = False,
    usuario: Any = None,
    maximo: int = MAX_FACTURAS_LOTE,
) -> Masivo:
    """El MASIVO del libro de un proceso de «Subir Excel». Queda anotado en el proceso qué
    facturas salieron, para no repetirlas en el siguiente (salvo `incluir_ya_salieron`)."""
    ruta = procesos_entrada.ruta_del_libro(proceso)
    if ruta is None:
        raise avance_del_libro.SinElLibro(
            f"El libro del proceso {proceso.codigo} ya no está guardado en el motor (se guardan "
            f"los últimos {procesos_entrada.MAX_LIBROS_GUARDADOS}). Súbalo otra vez, o suba el "
            "export de SEGUIMIENTO de DGH."
        )
    export = leer_export(ruta.read_bytes())
    mapa = _entidades_del_libro(db, proceso)

    def entidad_de(r: Renglon) -> str:
        return (
            mapa.get((r.factura, r.consecutivo))
            or mapa.get((r.factura, ""))
            or _entidad_del_export(r)
            or "SIN ENTIDAD"
        )

    anteriores = {} if incluir_ya_salieron else ya_salieron_del_proceso(proceso)
    del_motor = respuestas_por_oid(db, [r.oid for r in export.renglones])
    resultados = calificar(export.renglones, del_motor, entidad_de, anteriores)
    masivo = armar(export, resultados, fecha_cargue, maximo)
    quien = _quien(usuario)
    empacar(
        masivo,
        f"el libro «{proceso.archivo_nombre}» del proceso {proceso.codigo} (hojas "
        + ", ".join(export.hojas)
        + ")",
        quien,
    )
    _anotar(db, proceso, masivo, usuario, incluir_ya_salieron)
    return masivo


def de_un_export(
    db: Session,
    contenido: bytes,
    *,
    nombre: str,
    fecha_cargue: date,
    usuario: Any = None,
    maximo: int = MAX_FACTURAS_LOTE,
) -> Masivo:
    """El MASIVO de un export de SEGUIMIENTO que se subió aparte, para las glosas que no
    entraron por «Subir Excel». La entidad es la del export. No se anota en ningún proceso."""
    export = leer_export(contenido)
    del_motor = respuestas_por_oid(db, [r.oid for r in export.renglones])
    resultados = calificar(
        export.renglones, del_motor, lambda r: _entidad_del_export(r) or "SIN ENTIDAD"
    )
    masivo = armar(export, resultados, fecha_cargue, maximo)
    empacar(masivo, f"el export «{nombre}», subido aparte", _quien(usuario))
    return masivo


def _quien(usuario: Any) -> str:
    if usuario is None:
        return "el motor"
    nombre = getattr(usuario, "nombre", None) or ""
    email = getattr(usuario, "email", None) or ""
    return f"{nombre} <{email}>" if nombre and email else (nombre or email or "el motor")


def resumen(masivo: Masivo) -> str:
    """Una línea para el historial del proceso y la auditoría."""
    texto = (
        f"MASIVO para el Ing.: {len(masivo.facturas)} facturas, {masivo.renglones} ítems, en "
        f"{len(masivo.archivos)} archivo(s) de {len(masivo.entidades)} entidad(es); FECHA DE "
        f"CARGUE {masivo.fecha_cargue:%d/%m/%Y}"
    )
    if masivo.revisar:
        texto += f"; {len(masivo.revisar)} renglones al REVISAR"
    if masivo.ya_salieron:
        texto += f"; {masivo.ya_salieron} facturas ya habían salido"
    if masivo.quejas:
        texto += f"; la comprobación encontró {len(masivo.quejas)} cosa(s)"
    return texto


def _anotar(
    db: Session,
    proceso: ProcesoEntradaRecord,
    masivo: Masivo,
    usuario: Any,
    incluir_ya_salieron: bool,
) -> None:
    r = procesos_entrada._resultado(proceso)
    if masivo.facturas:
        r.setdefault(LLAVE_EN_EL_PROCESO, []).append(
            {
                "en": ahora_utc().isoformat(),
                "por": getattr(usuario, "nombre", None) or getattr(usuario, "email", None) or "",
                "fecha_cargue": masivo.fecha_cargue.isoformat(),
                "facturas": masivo.facturas,
                "archivos": [a.nombre for a in masivo.archivos],
                "con_las_que_ya_salieron": bool(incluir_ya_salieron),
            }
        )
        proceso.resumen_json = json.dumps(r, ensure_ascii=False, default=str)
    procesos_entrada._evento(
        db,
        proceso,
        ACCION,
        resumen(masivo),
        email=getattr(usuario, "email", "") or "",
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()


def masivos_anteriores(proceso: ProcesoEntradaRecord) -> list[dict[str, Any]]:
    """Los MASIVO que ya salieron de este libro, sin la lista de facturas: para la pantalla."""
    salida = []
    for m in procesos_entrada._resultado(proceso).get(LLAVE_EN_EL_PROCESO) or []:
        try:
            en = a_utc(datetime.fromisoformat(str(m.get("en")))).isoformat()
        except (TypeError, ValueError):
            en = None
        salida.append(
            {
                "en": en,
                "por": m.get("por") or "",
                "fecha_cargue": m.get("fecha_cargue"),
                "facturas": len(m.get("facturas") or []),
                "archivos": list(m.get("archivos") or []),
            }
        )
    return salida
