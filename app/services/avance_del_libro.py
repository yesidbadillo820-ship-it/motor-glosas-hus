"""Cómo va cada entidad de un libro de «Subir Excel», contado en la base (01-12-2026).

Yesid pegó el 01-12-2026 la propuesta de «subir un Excel organizado por EPS y que el
sistema agrupe, arme el plan de trabajo […] y guarde el registro de qué se envió,
cómo y cuándo». Se le mostró que el motor ya hacía casi todo, y lo que faltaba. Él
contestó: «dale, arranque con la 1 y la 2». La 1 es esta: la tabla «Por entidad»
decía lo que sigue, pero no cómo va.

QUÉ CUENTA. Cada glosa del libro se busca en la base por su factura y su consecutivo
de DGH, la misma llave de «Importar recepción» (`procesos_entrada._trabajadas`). Una
glosa del libro es un renglón de la lista de Cartera; sin lista, cada factura y
consecutivo de los conceptos de DGH. Cada glosa cae en UN grupo de `GRUPOS`, con las
reglas de la Bandeja:
- «Radicadas»: el estado de trabajo RADICADA_EN_EPS, el que dejan «Marcar radicada»,
  el correo, el FTP y los robots (`radicacion_eps.esta_radicada_ante_la_entidad`).
  También las facturas que el robot de su portal envió completas desde «Subir Excel»
  (MUTUAL SER, `envios_factura`, estado ENVIADA): esas no marcan las glosas.
- «Cerradas» y «Respondidas»: lo que «Mi día» da por cerrado (`mi_dia`). Dentro de
  eso, «Respondidas» es el estado de trabajo RESPONDIDA: la marcaron respondida y
  falta radicarla. La RATIFICADA no se cuenta cerrada: «Importar recepción» trae así
  las de la hoja RATIFICADA, con el texto fijo de la ratificada, y todavía falta
  radicar esa respuesta. Es la misma excepción de `bandeja_glosas._YA_DECIDIDAS`.
- «LISTO» y «NO LISTO»: el veredicto guardado, como lo cuentan Inicio y la Bandeja
  (`bandeja_glosas._resumen_sin_cache`).
- «Sin calificar»: sin veredicto y con escrito (el de la glosa, el de sus conceptos o
  una versión guardada, como `bandeja_glosas._escrito_guardado`). El letrero de
  «pendiente de análisis» o «requiere soportes» no cuenta como escrito
  (`bandeja_glosas.escrito_pendiente`).
- «Sin analizar»: sin veredicto y sin escrito. «Sin importar»: no está en la base.

Si una glosa del libro tiene varias en la base, cuenta la más adelantada. Una cerrada
cuenta solo si todas lo están: una copia cerrada no tapa otra que sigue abierta.

SE CUENTA EN EL MOMENTO. Cada vez que se abre el proceso se mira la base, con una
consulta por cada 500 facturas. Lo único guardado es la lista de glosas del libro,
que no cambia. Los procesos de antes del 01-12-2026 no la tenían: se lee una vez del
libro guardado y queda en el proceso.

LO QUE NO HACE. No analiza, no califica, no envía ni marca nada.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterable

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.core.tz import ahora_utc
from app.models.db import (
    ConceptoGlosaRecord,
    DictamenVersionRecord,
    GlosaRecord,
    ProcesoEntradaRecord,
)
from app.services import entrada_unica, envios_factura, procesos_entrada, veredicto_guardado
from app.services.mi_dia import ESTADOS_CERRADOS, WORKFLOW_CERRADOS
from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA

#: De a cuántas facturas se pregunta a la base.
TROZO = 500
#: El estado de trabajo de «Marcar respondida».
_RESPONDIDA = "RESPONDIDA"
#: Las cerradas de «Mi día» sin la RATIFICADA (ver el encabezado).
_YA_DECIDIDAS = frozenset(ESTADOS_CERRADOS) - {"RATIFICADA"}


@dataclass(frozen=True)
class Grupo:
    clave: str
    nombre: str
    explicacion: str


#: En el orden del trabajo: así salen en la pantalla.
GRUPOS: tuple[Grupo, ...] = (
    Grupo(
        "sin_importar",
        "Sin importar",
        "Están en el libro, pero no en el motor: falta «Importar a la bandeja».",
    ),
    Grupo("sin_analizar", "Sin analizar", "Están en el motor, sin escrito."),
    Grupo(
        "sin_calificar",
        "Sin calificar",
        "Tienen escrito, sin LISTO ni NO LISTO. En la Bandeja se califican sin IA.",
    ),
    Grupo("no_listo", "NO LISTO", "El motor dice que el escrito todavía no se puede radicar."),
    Grupo("listo", "LISTO", "El escrito está listo para radicar."),
    Grupo("respondida", "Respondidas", "Las marcaron respondidas y falta radicarlas."),
    Grupo(
        "radicada",
        "Radicadas",
        "Radicadas ante la entidad: con «Marcar radicada», el correo, el FTP o el robot "
        "del portal.",
    ),
    Grupo(
        "cerrada",
        "Cerradas",
        "Aceptadas, levantadas, conciliadas, archivadas o anuladas: no piden más trabajo.",
    ),
)
CLAVES: tuple[str, ...] = tuple(g.clave for g in GRUPOS)

#: Cuál cuenta cuando una glosa del libro tiene varias en la base. Cerrada va de
#: última: una copia cerrada no debe tapar otra que todavía pide trabajo.
_PREFERENCIA = {
    "radicada": 7,
    "respondida": 6,
    "listo": 5,
    "no_listo": 4,
    "sin_calificar": 3,
    "sin_analizar": 2,
    "cerrada": 1,
    "sin_importar": 0,
}


class SinElLibro(LookupError):
    """El proceso no guardó sus glosas y el libro ya no está en el motor."""


def grupo_de(estado: Any, workflow: Any, veredicto: Any, con_escrito: bool) -> str:
    """El grupo de una glosa de la base. Ver el encabezado: son las reglas de la
    Bandeja, en ese orden."""
    est = str(estado or "").strip().upper()
    wf = str(workflow or "").strip().upper()
    if wf == ESTADO_GLOSA_RADICADA:
        return "radicada"
    if est in _YA_DECIDIDAS:
        return "cerrada"
    if wf == _RESPONDIDA:
        return "respondida"
    if wf in WORKFLOW_CERRADOS:
        return "cerrada"
    if veredicto == veredicto_guardado.LISTO:
        return "listo"
    if veredicto == veredicto_guardado.NO_LISTO:
        return "no_listo"
    return "sin_calificar" if con_escrito else "sin_analizar"


def es_escrito(html: Any) -> bool:
    """Un escrito de verdad: con texto, y que no sea el letrero de «pendiente de
    análisis» o «requiere soportes» (`bandeja_glosas.escrito_pendiente`)."""
    from app.services.bandeja_glosas import _texto_plano, escrito_pendiente

    if not veredicto_guardado.tiene_texto(html):
        return False
    return escrito_pendiente(_texto_plano(str(html))) is None


def glosas_del_proceso(db: Session, proceso: ProcesoEntradaRecord) -> dict[str, list[list[Any]]]:
    """Las glosas del libro del proceso, por entidad (`entrada_unica.glosas_del_libro`).
    Si el proceso es de antes y no las guardó, se leen una vez del libro guardado y
    quedan en el proceso. Sin libro guardado: `SinElLibro`."""
    r = procesos_entrada._resultado(proceso)
    guardadas = r.get("glosas_del_libro")
    if isinstance(guardadas, dict):
        return guardadas
    if proceso.estado != procesos_entrada.TERMINADO:
        # El hilo de la revisión escribe el resultado al terminar: escribir aquí antes
        # le borraría lo que va a guardar.
        raise SinElLibro(
            f"El proceso {proceso.codigo} todavía no terminó de revisar el libro. Espere a "
            "que termine."
        )
    ruta = procesos_entrada.ruta_del_libro(proceso)
    if ruta is None:
        raise SinElLibro(
            f"El libro del proceso {proceso.codigo} ya no está guardado en el motor (se "
            f"guardan los últimos {procesos_entrada.MAX_LIBROS_GUARDADOS}). Súbalo otra vez "
            "para ver cómo va cada entidad."
        )
    try:
        glosas = entrada_unica.leer_glosas_del_libro(ruta.read_bytes())
    except Exception as e:  # noqa: BLE001 — se dice con su causa; no se inventa la cuenta
        raise SinElLibro(
            f"El libro guardado del proceso {proceso.codigo} no se pudo leer "
            f"({type(e).__name__}). Súbalo otra vez para ver cómo va cada entidad."
        ) from e
    r["glosas_del_libro"] = glosas
    proceso.resumen_json = json.dumps(r, ensure_ascii=False, default=str)
    db.commit()
    return glosas


def _trozos(cosas: list, n: int = TROZO) -> Iterable[list]:
    for i in range(0, len(cosas), n):
        yield cosas[i : i + n]


def _con_texto(columna):
    """La columna tiene algo escrito (sin contar espacios): para no traer el texto."""
    return func.length(func.trim(func.coalesce(columna, ""))) > 0


def _con_escrito(db: Session, sin_veredicto: dict[int, bool]) -> set[int]:
    """De las glosas sin veredicto, las que tienen escrito: el propio (sin el
    letrero), el de sus conceptos o una versión guardada. `sin_veredicto` dice de
    cada una si su escrito propio tiene algo; solo esas se leen."""
    con: set[int] = set()
    propias = [i for i, tiene in sin_veredicto.items() if tiene]
    for trozo in _trozos(propias):
        for gid, dictamen in db.query(GlosaRecord.id, GlosaRecord.dictamen).filter(
            GlosaRecord.id.in_(trozo)
        ):
            if es_escrito(dictamen):
                con.add(gid)
    faltan = [i for i in sin_veredicto if i not in con]
    for trozo in _trozos(faltan):
        for gid, html in db.query(
            ConceptoGlosaRecord.glosa_id, ConceptoGlosaRecord.dictamen_html
        ).filter(
            ConceptoGlosaRecord.glosa_id.in_(trozo), _con_texto(ConceptoGlosaRecord.dictamen_html)
        ):
            if gid not in con and es_escrito(html):
                con.add(gid)
    faltan = [i for i in faltan if i not in con]
    for trozo in _trozos(faltan):
        for gid, html in db.query(
            DictamenVersionRecord.glosa_id, DictamenVersionRecord.dictamen_html
        ).filter(
            DictamenVersionRecord.glosa_id.in_(trozo),
            _con_texto(DictamenVersionRecord.dictamen_html),
        ):
            if gid not in con and es_escrito(html):
                con.add(gid)
    return con


def _grupos_en_la_base(db: Session, facturas: list[str]) -> dict[tuple[str, str], str]:
    """El grupo de cada (factura, consecutivo) que está en la base: la más
    adelantada si hay varias. Las duplicadas ocultas no cuentan (`DUPLICADA_OCULTA`,
    como en la Bandeja)."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    filas = []
    for trozo in _trozos(facturas):
        filas.extend(
            db.query(
                GlosaRecord.id,
                GlosaRecord.factura,
                GlosaRecord.consecutivo_dgh,
                GlosaRecord.estado,
                GlosaRecord.workflow_state,
                GlosaRecord.veredicto_radicar,
                case((_con_texto(GlosaRecord.dictamen), 1), else_=0),
            )
            .filter(GlosaRecord.factura.in_(trozo), _NO_OCULTA_POR_DUPLICADA)
            .all()
        )
    sin_veredicto = {
        gid: bool(texto)
        for gid, _f, _c, _e, _w, veredicto, texto in filas
        if veredicto not in (veredicto_guardado.LISTO, veredicto_guardado.NO_LISTO)
    }
    con_escrito = _con_escrito(db, sin_veredicto) if sin_veredicto else set()
    grupos: dict[tuple[str, str], str] = {}
    for gid, factura, consecutivo, estado, workflow, veredicto, _texto in filas:
        llave = ((factura or "").strip().upper(), (consecutivo or "").strip())
        grupo = grupo_de(estado, workflow, veredicto, gid in con_escrito)
        if _PREFERENCIA[grupo] > _PREFERENCIA[grupos.get(llave, "sin_importar")]:
            grupos[llave] = grupo
    return grupos


def _vacio() -> dict[str, Any]:
    return {
        "glosas": 0,
        "valor": 0.0,
        "cuentas": {c: 0 for c in CLAVES},
        "valores": {c: 0.0 for c in CLAVES},
    }


def avance(db: Session, proceso: ProcesoEntradaRecord) -> dict[str, Any]:
    """Cuántas glosas de cada entidad del libro hay en cada grupo, y cuánta plata del
    libro, contado ahora. Sin el libro: `disponible` False y el porqué."""
    contado_en = ahora_utc().isoformat()
    grupos_out = [
        {"clave": g.clave, "nombre": g.nombre, "explicacion": g.explicacion} for g in GRUPOS
    ]
    try:
        por_entidad = glosas_del_proceso(db, proceso)
    except SinElLibro as e:
        return {
            "disponible": False,
            "motivo": str(e),
            "contado_en": contado_en,
            "grupos": grupos_out,
            "entidades": [],
            "total": None,
            "en_el_motor": 0,
        }
    facturas = sorted({str(f) for lista in por_entidad.values() for f, _c, _v in lista})
    en_la_base = _grupos_en_la_base(db, facturas)
    enviadas = {
        canonica
        for canonica, fila in envios_factura.por_facturas(db, facturas).items()
        if fila.estado == "ENVIADA"
    }

    orden = [e.get("entidad") for e in procesos_entrada._resultado(proceso).get("entidades") or []]
    nombres = [n for n in orden if n in por_entidad] + sorted(
        n for n in por_entidad if n not in orden
    )
    total = {"entidad": "TOTAL", **_vacio()}
    entidades: list[dict[str, Any]] = []
    en_el_motor = 0
    for nombre in nombres:
        fila = {"entidad": nombre, **_vacio()}
        for factura, consecutivo, valor in por_entidad[nombre]:
            llave = (str(factura).strip().upper(), str(consecutivo or "").strip())
            grupo = en_la_base.get(llave, "sin_importar")
            if grupo != "sin_importar":
                en_el_motor += 1
            if envios_factura.factura_canonica(str(factura)) in enviadas:
                grupo = "radicada"
            valor = float(valor or 0)
            for destino in (fila, total):
                destino["glosas"] += 1
                destino["valor"] += valor
                destino["cuentas"][grupo] += 1
                destino["valores"][grupo] += valor
        entidades.append(fila)
    for destino in (*entidades, total):
        destino["valor"] = round(destino["valor"], 2)
        destino["valores"] = {k: round(v, 2) for k, v in destino["valores"].items()}
    return {
        "disponible": True,
        "motivo": None,
        "contado_en": contado_en,
        "grupos": grupos_out,
        "entidades": entidades,
        "total": total,
        "en_el_motor": en_el_motor,
    }
