"""El calendario de conciliaciones (29-10-2026).

Yesid, 29-10-2026: «colocar un calendario en conciliaciones pero grande
dinamico donde coloquen los datos de la conciliacion y hasta el link para no
perder nada». Y sobre cómo se arma: «se van armando mes a mes cada vez que sale
una concilicion no es como que se tenga toda la programacion a definida».
Plan: `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, etapa 2.

Aquí vive toda la lógica; la ruta (`app/api/routers/agenda_conciliaciones.py`)
solo recibe, valida y responde:

* **anotar, cambiar, quitar y recuperar** una mesa, con sus datos completos
  (hora, enlace, valor, estado, el acta unida);
* **las notas de cada mes**;
* **leer el cronograma de Excel** (una hoja por mes, un renglón «ENTIDAD - tipo
  - responsable» por mesa debajo de cada día), con la vista previa antes de
  cargar: lo dudoso entra marcado «para revisar» con su motivo (P-148), y
  cargar el mismo Excel dos veces no duplica nada;
* **bajarlo en Excel** con la misma forma (una hoja por mes).

Lo que no se adivina: si una celda no trae el tipo, la mesa queda «sin tipo»;
si la celda del día no trae fecha, se deduce del día de al lado y queda para
revisar; si un renglón no se puede partir, entra entero en la entidad, para
revisar. Nunca se descarta un renglón en silencio.
"""

from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.tz import ahora_utc
from app.models.db import (
    AGENDA_ESTADOS,
    AGENDA_TIPOS,
    MESA_ELIMINADA,
    AgendaConciliacionRecord,
    AgendaNotaMesRecord,
    GlosaRecord,
    MesaConciliacionRecord,
)

#: Cómo se le dice a cada tipo en pantalla y en el Excel.
NOMBRE_TIPO: dict[str, str] = {
    "GLOSAS": "Glosas",
    "SOAT": "SOAT",
    "CARTERA": "Cartera",
    "DEVOLUCIONES": "Devoluciones",
    "COVID": "Covid",
    "CIRCULAR_030": "Circular 030",
    "OTRO": "Otro",
}
NOMBRE_ESTADO: dict[str, str] = {
    "PROGRAMADA": "Programada",
    "REALIZADA": "Realizada",
    "REPROGRAMADA": "Reprogramada",
    "CANCELADA": "Cancelada",
}
MESES = (
    "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
    "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
)  # fmt: skip
DIAS_SEMANA = ("LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES", "SABADO", "DOMINGO")

#: Un cronograma más grande que esto no es un cronograma.
MAX_BYTES_EXCEL = 15 * 1024 * 1024
# La hoja con todos los datos que agrega «Bajar en Excel»; al volver a cargar
# ese Excel no se lee como cronograma.
HOJA_LISTADO = "LISTADO"
#: Cuántas mesas se devuelven en una consulta del calendario (un año entero
#: del cronograma de 2026 son 145).
MAX_MESAS_CONSULTA = 2000

_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_ENLACE = re.compile(r"^https?://[^\s\"'<>]+$", re.I)


class AgendaInvalida(ValueError):
    """Un dato de la mesa que no se puede guardar; el mensaje va al auditor."""


class MesaNoEncontrada(LookupError):
    """La mesa no existe (o se quitó, cuando no se piden las quitadas)."""


# ── Texto ────────────────────────────────────────────────────────────────


def _sin_tildes(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn"
    )


def _normal(s: str) -> str:
    """Mayúsculas, sin tildes y con un solo espacio: para comparar."""
    return re.sub(r"\s+", " ", _sin_tildes(str(s or "")).upper()).strip()


def _limpio(s: Any, largo: int) -> Optional[str]:
    if s is None:
        return None
    t = re.sub(r"\s+", " ", str(s)).strip()
    return t[:largo] if t else None


# ── Tipo de mesa ─────────────────────────────────────────────────────────

_PALABRAS_TIPO: tuple[tuple[str, str], ...] = (
    ("CIRCULAR_030", r"CIRCULAR|\b030\b"),
    ("DEVOLUCIONES", r"DEVOLUC"),
    ("SOAT", r"\bSOAT\b"),
    ("CARTERA", r"CARTERA"),
    ("COVID", r"COVID"),
    ("GLOSAS", r"GLOSA"),
)


def tipos_en(texto: str) -> list[str]:
    """Los tipos que nombra un pedazo de texto («GLOSAS», «glosa y devolución»…)."""
    n = _normal(texto)
    hallados = []
    for tipo, patron in _PALABRAS_TIPO:
        m = re.search(patron, n)
        if m:
            hallados.append((m.start(), tipo))
    # En el orden en que se escribieron: «GLOSAS Y DEVOLUCIONES» es GLOSAS primero.
    return [tipo for _pos, tipo in sorted(hallados)]


# ── Validar y guardar ────────────────────────────────────────────────────


def _validar_fecha(valor: Any, campo: str = "fecha") -> str:
    texto = str(valor or "").strip()[:10]
    if not _FECHA.match(texto):
        raise AgendaInvalida(f"La {campo} tiene que ir como AAAA-MM-DD.")
    try:
        date.fromisoformat(texto)
    except ValueError as exc:
        raise AgendaInvalida(f"La {campo} {texto} no existe en el calendario.") from exc
    return texto


def _validar_hora(valor: Any, campo: str) -> Optional[str]:
    texto = str(valor or "").strip()
    if not texto:
        return None
    if re.match(r"^\d:\d{2}$", texto):
        texto = "0" + texto
    if not _HORA.match(texto):
        raise AgendaInvalida(f"La {campo} tiene que ir como HH:MM (por ejemplo 09:30).")
    return texto


def validar_enlace(valor: Any) -> Optional[str]:
    """El enlace de la reunión: solo http:// o https://, sin espacios.

    Un enlace que empiece con «javascript:» o «data:» correría código en la
    página de quien le dé clic; por eso se rechaza al guardar.
    """
    texto = str(valor or "").strip()
    if not texto:
        return None
    if len(texto) > 1000:
        raise AgendaInvalida("El enlace es demasiado largo (más de 1.000 letras).")
    if not _ENLACE.match(texto):
        raise AgendaInvalida("El enlace de la reunión tiene que empezar con https:// (o http://).")
    return texto


def _validar_valor(valor: Any) -> Optional[float]:
    """Un número tal cual; un texto, con el formato colombiano («$1.500.000,50»)."""
    if valor is None or str(valor).strip() == "":
        return None
    if isinstance(valor, bool):
        raise AgendaInvalida("El valor tiene que ser un número.")
    if isinstance(valor, (int, float)):
        n = float(valor)
    else:
        try:
            n = float(
                str(valor).replace("$", "").replace(" ", "").replace(".", "").replace(",", ".")
            )
        except ValueError as exc:
            raise AgendaInvalida("El valor tiene que ser un número.") from exc
    if n < 0:
        raise AgendaInvalida("El valor no puede ser negativo.")
    return round(n, 2)


_CAMPOS = (
    "fecha",
    "hora_inicio",
    "hora_fin",
    "entidad",
    "nit",
    "tipo",
    "responsable",
    "modalidad",
    "enlace",
    "lugar",
    "valor",
    "estado",
    "notas",
    "mesa_id",
)


def _aplicar(db: Session, rec: AgendaConciliacionRecord, datos: dict) -> None:
    """Valida y pone en `rec` los campos que traiga `datos`."""
    if "fecha" in datos:
        rec.fecha = _validar_fecha(datos["fecha"])
    if "hora_inicio" in datos:
        rec.hora_inicio = _validar_hora(datos["hora_inicio"], "hora de inicio")
    if "hora_fin" in datos:
        rec.hora_fin = _validar_hora(datos["hora_fin"], "hora de fin")
    if rec.hora_inicio and rec.hora_fin and rec.hora_fin <= rec.hora_inicio:
        raise AgendaInvalida("La hora de fin tiene que ser después de la hora de inicio.")
    if "entidad" in datos:
        entidad = _limpio(datos["entidad"], 300)
        if not entidad:
            raise AgendaInvalida("Falta la entidad.")
        rec.entidad = entidad.upper()
    if "nit" in datos:
        rec.nit = _limpio(datos["nit"], 30)
    if "tipo" in datos:
        tipo = (
            (str(datos["tipo"] or "").strip().upper() or None)
            if datos["tipo"] is not None
            else None
        )
        if tipo and tipo not in AGENDA_TIPOS:
            raise AgendaInvalida(
                f"El tipo «{tipo}» no es uno de: {', '.join(NOMBRE_TIPO.values())}."
            )
        rec.tipo = tipo
    if "responsable" in datos:
        rec.responsable = _limpio(datos["responsable"], 200)
    if "modalidad" in datos:
        modalidad = (str(datos["modalidad"] or "").strip().upper()) or None
        if modalidad and modalidad not in ("VIRTUAL", "PRESENCIAL"):
            raise AgendaInvalida("La modalidad es VIRTUAL o PRESENCIAL.")
        rec.modalidad = modalidad
    if "enlace" in datos:
        rec.enlace = validar_enlace(datos["enlace"])
    if "lugar" in datos:
        rec.lugar = _limpio(datos["lugar"], 300)
    if "valor" in datos:
        rec.valor = _validar_valor(datos["valor"])
    if "estado" in datos:
        estado = str(datos["estado"] or "").strip().upper() or "PROGRAMADA"
        if estado not in AGENDA_ESTADOS:
            raise AgendaInvalida(
                f"El estado «{estado}» no es uno de: {', '.join(NOMBRE_ESTADO.values())}."
            )
        rec.estado = estado
    if "notas" in datos:
        rec.notas = (str(datos["notas"]).strip() or None) if datos["notas"] is not None else None
    if "mesa_id" in datos:
        mesa_id = datos["mesa_id"]
        if mesa_id in (None, "", 0):
            rec.mesa_id = None
        else:
            try:
                mesa_id = int(mesa_id)
            except (TypeError, ValueError) as exc:
                raise AgendaInvalida("El acta se escoge de la lista.") from exc
            acta = (
                db.query(MesaConciliacionRecord)
                .filter(MesaConciliacionRecord.id == mesa_id)
                .first()
            )
            if acta is None or acta.estado == MESA_ELIMINADA:
                raise AgendaInvalida(
                    "Esa acta no existe o fue eliminada en la pantalla de Conciliación."
                )
            rec.mesa_id = mesa_id


def a_dict(rec: AgendaConciliacionRecord, acta: Optional[MesaConciliacionRecord] = None) -> dict:
    """Lo que ve la pantalla de una mesa."""
    return {
        "id": rec.id,
        "fecha": rec.fecha,
        "hora_inicio": rec.hora_inicio,
        "hora_fin": rec.hora_fin,
        "entidad": rec.entidad,
        "nit": rec.nit,
        "tipo": rec.tipo,
        "tipo_nombre": NOMBRE_TIPO.get(rec.tipo or "", "Sin tipo"),
        "responsable": rec.responsable,
        "modalidad": rec.modalidad,
        "enlace": rec.enlace,
        "lugar": rec.lugar,
        "valor": rec.valor,
        "estado": rec.estado or "PROGRAMADA",
        "estado_nombre": NOMBRE_ESTADO.get(rec.estado or "PROGRAMADA", rec.estado or ""),
        "notas": rec.notas,
        "mesa_id": rec.mesa_id,
        "acta_numero": getattr(acta, "numero_acta", None) if acta else None,
        "acta_estado": getattr(acta, "estado", None) if acta else None,
        "origen": rec.origen or "MANUAL",
        "origen_detalle": rec.origen_detalle,
        "texto_original": rec.texto_original,
        "revisar": bool(rec.revisar),
        "revisar_motivo": rec.revisar_motivo,
        "creado_por": rec.creado_por,
        "creado_en": rec.creado_en.isoformat() if rec.creado_en else None,
        "actualizado_por": rec.actualizado_por,
        "actualizado_en": rec.actualizado_en.isoformat() if rec.actualizado_en else None,
        "quitada": rec.eliminada_en is not None,
        "eliminada_por": rec.eliminada_por,
    }


def _con_actas(db: Session, filas: list[AgendaConciliacionRecord]) -> list[dict]:
    """Los dicts de las mesas, con su acta en UNA consulta (sin N+1)."""
    ids = {f.mesa_id for f in filas if f.mesa_id}
    actas = {}
    if ids:
        actas = {
            a.id: a
            for a in db.query(MesaConciliacionRecord)
            .filter(MesaConciliacionRecord.id.in_(ids))
            .all()
        }
    return [a_dict(f, actas.get(f.mesa_id)) for f in filas]


def listar(
    db: Session,
    desde: str,
    hasta: str,
    entidad: Optional[str] = None,
    tipo: Optional[str] = None,
    responsable: Optional[str] = None,
    incluir_quitadas: bool = False,
) -> list[dict]:
    """Las mesas entre dos fechas (las dos incluidas), por fecha y hora."""
    desde = _validar_fecha(desde, "fecha inicial")
    hasta = _validar_fecha(hasta, "fecha final")
    if hasta < desde:
        raise AgendaInvalida("La fecha final es anterior a la inicial.")
    q = db.query(AgendaConciliacionRecord).filter(
        AgendaConciliacionRecord.fecha >= desde, AgendaConciliacionRecord.fecha <= hasta
    )
    if not incluir_quitadas:
        q = q.filter(AgendaConciliacionRecord.eliminada_en.is_(None))
    if entidad and entidad.strip():
        q = q.filter(_de_la_entidad(q, entidad.strip()))
    if tipo and tipo.strip():
        t = tipo.strip().upper()
        if t == "SIN":
            q = q.filter(AgendaConciliacionRecord.tipo.is_(None))
        else:
            q = q.filter(AgendaConciliacionRecord.tipo == t)
    if responsable and responsable.strip():
        q = q.filter(AgendaConciliacionRecord.responsable.ilike(f"%{responsable.strip()}%"))
    filas = (
        q.order_by(
            AgendaConciliacionRecord.fecha,
            AgendaConciliacionRecord.hora_inicio,
            AgendaConciliacionRecord.id,
        )
        .limit(MAX_MESAS_CONSULTA)
        .all()
    )
    return _con_actas(db, filas)


def es_la_entidad_de_la_mesa(de_la_mesa: str, buscada: str) -> bool:
    """¿La mesa es de la entidad que se busca, aunque esté escrita distinto?

    Lo es cuando todas las palabras que distinguen a la entidad de la mesa
    están en la que se busca: la mesa de «MUTUAL SER» es de «MUTUAL SER EPS», y
    la de «COOSALUD», de «C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD». Es
    la misma cuenta de `es_entidad_conocida`, en un solo sentido: de la mesa,
    que se anota con el nombre corto, hacia el nombre largo que traen las
    glosas."""
    propias = _palabras(de_la_mesa)
    return bool(propias) and propias <= _palabras(buscada)


# ── La mesa en pantalla y su mesa agendada (19-11-2026, PN-48) ─────────────
#
# Yesid, al preguntarle por los pasos 10 y 11 del recorrido (P-222), escogió
# «Unirlas solas»: «Al armar la mesa en pantalla, el motor busca la mesa
# agendada de esa entidad y esa fecha y las une sola». Hasta ese día eran dos
# cosas sueltas: el calendario seguía mostrando la mesa sin acta, y había que
# unirlas a mano en su ficha.


def _nit_base(nit: Any) -> str:
    """Los dígitos del NIT sin el de verificación: «900.226.715-3» → «900226715»."""
    return re.sub(r"\D", "", str(nit or "").split("-")[0])


def es_la_mesa_de_esa_entidad(agenda: Any, mesa: Any) -> bool:
    """¿La mesa del calendario es de la misma entidad que la mesa en pantalla?

    Con los dos NIT manda el NIT, sin el dígito de verificación. Si falta uno,
    el nombre, con la cuenta de `es_entidad_conocida`: las palabras que
    distinguen a una están en la otra («COOSALUD» es «COOSALUD EPS S.A.»).
    La razón social y el nombre corto de la mesa cuentan los dos."""
    de_la_agenda_nit, de_la_mesa_nit = _nit_base(agenda.nit), _nit_base(mesa.nit)
    if de_la_agenda_nit and de_la_mesa_nit:
        return de_la_agenda_nit == de_la_mesa_nit or (
            min(len(de_la_agenda_nit), len(de_la_mesa_nit)) >= 9
            and de_la_agenda_nit[:9] == de_la_mesa_nit[:9]
        )
    de_la_agenda = _palabras(agenda.entidad or "")
    if not de_la_agenda:
        return False
    for nombre in (getattr(mesa, "razon_social", None), getattr(mesa, "nombre_corto", None)):
        de_la_mesa = _palabras(nombre or "")
        if de_la_mesa and (de_la_agenda <= de_la_mesa or de_la_mesa <= de_la_agenda):
            return True
    return False


def _fecha_de_la_mesa(mesa: Any) -> Optional[str]:
    """«AAAA-MM-DD», como la muestra la pantalla de la mesa."""
    fecha = getattr(mesa, "fecha_conciliacion", None)
    return fecha.date().isoformat() if fecha else None


def _la_unida(db: Session, mesa: Any) -> Optional[AgendaConciliacionRecord]:
    return (
        db.query(AgendaConciliacionRecord)
        .filter(AgendaConciliacionRecord.mesa_id == mesa.id)
        .filter(AgendaConciliacionRecord.eliminada_en.is_(None))
        .order_by(AgendaConciliacionRecord.id)
        .first()
    )


def agendadas_para_la_mesa(db: Session, mesa: Any) -> list[AgendaConciliacionRecord]:
    """Las mesas del calendario que pueden ser la de esta mesa en pantalla: la
    misma fecha y la misma entidad, sin acta unida, ni quitadas ni canceladas."""
    fecha = _fecha_de_la_mesa(mesa)
    if not fecha:
        return []
    filas = (
        db.query(AgendaConciliacionRecord)
        .filter(AgendaConciliacionRecord.fecha == fecha)
        .filter(AgendaConciliacionRecord.eliminada_en.is_(None))
        .filter(AgendaConciliacionRecord.mesa_id.is_(None))
        .order_by(AgendaConciliacionRecord.id)
        .all()
    )
    return [
        f
        for f in filas
        if (f.estado or "PROGRAMADA") != "CANCELADA" and es_la_mesa_de_esa_entidad(f, mesa)
    ]


def unir_con_su_mesa_agendada(db: Session, mesa: Any, usuario: str = "") -> dict:
    """Une la mesa en pantalla con su mesa del calendario, si hay una sola.

    Devuelve qué pasó: `estado` es «unida», «ya_unida», «varias», «ninguna» o
    «sin_fecha», con `agenda_id` y cuántas `candidatas` había. Con varias del
    mismo día y la misma entidad no se adivina: se unen a mano en el calendario.
    """
    ya = _la_unida(db, mesa)
    if ya is not None:
        return {"estado": "ya_unida", "agenda_id": ya.id, "candidatas": 0}
    if not _fecha_de_la_mesa(mesa):
        return {"estado": "sin_fecha", "agenda_id": None, "candidatas": 0}
    candidatas = agendadas_para_la_mesa(db, mesa)
    if len(candidatas) != 1:
        return {
            "estado": "varias" if candidatas else "ninguna",
            "agenda_id": None,
            "candidatas": len(candidatas),
        }
    agenda = candidatas[0]
    agenda.mesa_id = mesa.id
    agenda.actualizado_por = (usuario or "")[:200] or agenda.actualizado_por
    db.commit()
    return {"estado": "unida", "agenda_id": agenda.id, "candidatas": 1}


def de_la_mesa(db: Session, mesa: Any) -> dict:
    """Lo que la pantalla de la mesa dice de su mesa agendada: la que quedó
    unida, o el aviso si hay varias y hay que escoger a mano."""
    ya = _la_unida(db, mesa)
    if ya is not None:
        return {"unida": a_dict(ya, mesa), "aviso": ""}
    n = len(agendadas_para_la_mesa(db, mesa))
    if n > 1:
        return {
            "unida": None,
            "aviso": (
                f"Hay {n} mesas agendadas de esta entidad para el {_fecha_de_la_mesa(mesa)}: el "
                "motor no adivina cuál es. Únala a mano desde su ficha en el calendario."
            ),
        }
    return {"unida": None, "aviso": ""}


def _de_la_entidad(q, buscada: str):
    """La condición del filtro por entidad.

    17-11-2026 (recorrido paso a paso, paso 10). Con «MUTUAL SER EPS» escogida
    arriba —el nombre que traen las glosas—, Inicio no encontraba la mesa
    agendada como «MUTUAL SER», que es como la ofrece el catálogo: el filtro
    solo miraba si lo escogido estaba DENTRO del nombre de la mesa. Sigue
    valiendo eso (lo que se escribe en el buscador del calendario), y además
    entran las mesas cuya entidad es la misma escrita más corto.

    Los nombres se miran sobre las mesas de las fechas pedidas, que son pocas:
    una consulta liviana más, solo cuando se filtra por entidad."""
    condicion = AgendaConciliacionRecord.entidad.ilike(f"%{buscada}%")
    nombres = [n for (n,) in q.with_entities(AgendaConciliacionRecord.entidad).distinct().all()]
    mismas = [n for n in nombres if n and es_la_entidad_de_la_mesa(n, buscada)]
    return or_(condicion, AgendaConciliacionRecord.entidad.in_(mismas)) if mismas else condicion


def festivos_entre(desde: str, hasta: str) -> dict[str, str]:
    """Los festivos de Colombia entre dos fechas, para marcarlos en el
    calendario (los mismos con que el motor cuenta los días hábiles)."""
    from app.services.festivos_colombia import festivos_del_anio

    d0, d1 = date.fromisoformat(desde), date.fromisoformat(hasta)
    salida: dict[str, str] = {}
    for anio in range(d0.year, d1.year + 1):
        try:
            for dia, nombre in festivos_del_anio(anio).items():
                if d0 <= dia <= d1:
                    salida[dia.isoformat()] = nombre
        except ValueError:
            continue  # adorno: un año sin calendario de festivos no los marca
    return dict(sorted(salida.items()))


def _buscar(db: Session, agenda_id: int, con_quitadas: bool = False) -> AgendaConciliacionRecord:
    rec = (
        db.query(AgendaConciliacionRecord).filter(AgendaConciliacionRecord.id == agenda_id).first()
    )
    if rec is None or (rec.eliminada_en is not None and not con_quitadas):
        raise MesaNoEncontrada("Esa mesa no está en el calendario.")
    return rec


def obtener(db: Session, agenda_id: int) -> dict:
    rec = _buscar(db, agenda_id, con_quitadas=True)
    return _con_actas(db, [rec])[0]


def crear(db: Session, datos: dict, usuario: str) -> dict:
    """Anota una mesa nueva. La fecha y la entidad son obligatorias."""
    faltan = [c for c in ("fecha", "entidad") if not str(datos.get(c) or "").strip()]
    if faltan:
        raise AgendaInvalida("Falta " + " y ".join("la " + c for c in faltan) + ".")
    rec = AgendaConciliacionRecord(estado="PROGRAMADA", origen="MANUAL", creado_por=usuario)
    _aplicar(db, rec, {k: v for k, v in datos.items() if k in _CAMPOS})
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return obtener(db, rec.id)


def actualizar(db: Session, agenda_id: int, cambios: dict, usuario: str) -> dict:
    """Cambia los datos que vengan. Si la mesa estaba «para revisar» y la
    persona le pone el tipo, ese motivo deja de valer: se quita la marca solo
    cuando la propia persona lo pide (`revisada: true`)."""
    rec = _buscar(db, agenda_id)
    _aplicar(db, rec, {k: v for k, v in cambios.items() if k in _CAMPOS})
    if cambios.get("revisada"):
        rec.revisar = 0
        rec.revisar_motivo = None
    rec.actualizado_por = usuario
    rec.actualizado_en = ahora_utc()
    db.commit()
    return obtener(db, rec.id)


def quitar(db: Session, agenda_id: int, usuario: str) -> dict:
    """Saca la mesa del calendario sin borrarla (se recupera)."""
    rec = _buscar(db, agenda_id)
    rec.eliminada_en = ahora_utc()
    rec.eliminada_por = usuario
    db.commit()
    return obtener(db, rec.id)


def recuperar(db: Session, agenda_id: int, usuario: str) -> dict:
    rec = _buscar(db, agenda_id, con_quitadas=True)
    rec.eliminada_en = None
    rec.eliminada_por = None
    rec.actualizado_por = usuario
    rec.actualizado_en = ahora_utc()
    db.commit()
    return obtener(db, rec.id)


# ── Notas del mes ────────────────────────────────────────────────────────


def _validar_mes(anio: int, mes: int) -> None:
    if not (2000 <= int(anio) <= 2100) or not (1 <= int(mes) <= 12):
        raise AgendaInvalida("El mes no existe.")


def nota_del_mes(db: Session, anio: int, mes: int) -> dict:
    _validar_mes(anio, mes)
    rec = (
        db.query(AgendaNotaMesRecord)
        .filter(AgendaNotaMesRecord.anio == anio, AgendaNotaMesRecord.mes == mes)
        .first()
    )
    return {
        "anio": anio,
        "mes": mes,
        "texto": (rec.texto if rec else "") or "",
        "actualizado_por": rec.actualizado_por if rec else None,
        "actualizado_en": rec.actualizado_en.isoformat() if rec and rec.actualizado_en else None,
    }


def guardar_nota(db: Session, anio: int, mes: int, texto: str, usuario: str) -> dict:
    _validar_mes(anio, mes)
    texto = (texto or "").strip()
    if len(texto) > 20000:
        raise AgendaInvalida("La nota del mes es demasiado larga (más de 20.000 letras).")
    rec = (
        db.query(AgendaNotaMesRecord)
        .filter(AgendaNotaMesRecord.anio == anio, AgendaNotaMesRecord.mes == mes)
        .first()
    )
    if rec is None:
        rec = AgendaNotaMesRecord(anio=anio, mes=mes)
        db.add(rec)
    rec.texto = texto
    rec.actualizado_por = usuario
    rec.actualizado_en = ahora_utc()
    db.commit()
    return nota_del_mes(db, anio, mes)


# ── Entidades conocidas (para sugerir y para marcar lo dudoso) ───────────

_PALABRAS_QUE_NO_DISTINGUEN = frozenset(
    {
        "LA",
        "EL",
        "LOS",
        "DE",
        "DEL",
        "Y",
        "SA",
        "S.A",
        "S.A.",
        "SAS",
        "S.A.S",
        "S.A.S.",
        "LTDA",
        "EPS",
        "E.P.S",
        "EPS-S",
    }
)


def _palabras(nombre: str) -> set[str]:
    return {
        p
        for p in re.split(r"[\s,.\-/()]+", _normal(nombre))
        if p and len(p) > 1 and p not in _PALABRAS_QUE_NO_DISTINGUEN
    }


def entidades_conocidas(db: Session) -> list[dict]:
    """Las entidades que el motor ya conoce, con su NIT cuando lo sabe:
    las de las glosas (con el NIT de las hojas I/R), las de las actas y el
    catálogo fijo. Una sola consulta por fuente."""
    from app.services.catalogo_eps import EPS_CONOCIDAS

    nits: dict[str, str] = {}
    for eps, nit in (
        db.query(GlosaRecord.eps, GlosaRecord.tercero_nit)
        .filter(GlosaRecord.eps.isnot(None))
        .distinct()
        .limit(5000)
        .all()
    ):
        nombre = (eps or "").strip().upper()
        if nombre and (nit or "").strip():
            nits.setdefault(nombre, nit.strip())
        elif nombre:
            nits.setdefault(nombre, "")
    for razon, nit in (
        db.query(MesaConciliacionRecord.razon_social, MesaConciliacionRecord.nit)
        .filter(MesaConciliacionRecord.razon_social.isnot(None))
        .distinct()
        .all()
    ):
        nombre = (razon or "").strip().upper()
        if nombre:
            if (nit or "").strip() and not nits.get(nombre):
                nits[nombre] = nit.strip()
            nits.setdefault(nombre, "")
    for nombre in EPS_CONOCIDAS:
        nits.setdefault(nombre.upper(), "")
    return [{"nombre": n, "nit": nits[n] or None} for n in sorted(nits)]


def es_entidad_conocida(nombre: str, conocidas: list[dict]) -> bool:
    """¿Esa entidad ya existe en el motor, aunque esté escrita distinto?

    Cuenta como la misma si todas las palabras que distinguen a una están en
    la otra: «PREVISORA» es «LA PREVISORA S.A. COMPAÑIA DE SEGUROS»."""
    propias = _palabras(nombre)
    if not propias:
        return False
    for c in conocidas:
        otras = _palabras(c["nombre"])
        if otras and (propias <= otras or otras <= propias):
            return True
    return False


# ── El cronograma de Excel ───────────────────────────────────────────────


@dataclass
class MesaLeida:
    """Un renglón del cronograma, ya partido."""

    fecha: str
    entidad: str
    tipo: Optional[str]
    responsable: Optional[str]
    hora_inicio: Optional[str]
    texto_original: str
    hoja: str
    celda: str
    motivos: list[str] = field(default_factory=list)
    clave: str = ""

    def como_dict(self) -> dict:
        return {
            "fecha": self.fecha,
            "entidad": self.entidad,
            "tipo": self.tipo,
            "tipo_nombre": NOMBRE_TIPO.get(self.tipo or "", "Sin tipo"),
            "responsable": self.responsable,
            "hora_inicio": self.hora_inicio,
            "texto_original": self.texto_original,
            "origen_detalle": f"{self.hoja}!{self.celda}",
            "revisar": bool(self.motivos),
            "revisar_motivo": "; ".join(self.motivos) or None,
        }


@dataclass
class CronogramaLeido:
    mesas: list[MesaLeida] = field(default_factory=list)
    notas: dict[tuple[int, int], str] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)
    hojas: list[str] = field(default_factory=list)


_HORA_EN_TEXTO = re.compile(
    r"\b([01]?\d|2[0-3])\s*[:.h]\s*([0-5]\d)\s*(a\.?\s*m\.?|p\.?\s*m\.?)?(?![\d])|\b(1[0-2]|0?[1-9])\s*(a\.?\s*m\.?|p\.?\s*m\.?)(?![a-z])",
    re.I,
)


def _hora_de(texto: str) -> tuple[Optional[str], str]:
    """Saca una hora escrita en el renglón («9:30 AM», «14:00», «3 pm»)."""
    m = _HORA_EN_TEXTO.search(texto)
    if not m:
        return None, texto
    if m.group(1) is not None:
        h, mi, sufijo = int(m.group(1)), int(m.group(2)), (m.group(3) or "")
    else:
        h, mi, sufijo = int(m.group(4)), 0, (m.group(5) or "")
    sufijo = sufijo.lower().replace(".", "").replace(" ", "")
    if sufijo == "pm" and h < 12:
        h += 12
    if sufijo == "am" and h == 12:
        h = 0
    if h > 23:
        return None, texto
    resto = texto[: m.start()] + texto[m.end() :]
    # «Bajar en Excel» escribe la hora entre paréntesis («Gestor Uno (09:30)»):
    # sin la hora quedaban «()» en el responsable (prueba del 10-11-2026).
    resto = re.sub(r"\s+", " ", re.sub(r"\(\s*\)", " ", resto)).strip(" -–—,")
    return f"{h:02d}:{mi:02d}", resto


def partir_renglon(
    texto: str,
) -> tuple[str, Optional[str], Optional[str], Optional[str], list[str]]:
    """«ENTIDAD - tipo - responsable» → (entidad, tipo, responsable, hora, motivos).

    El tipo es el pedazo que nombra uno de los tipos del cronograma; lo de
    antes es la entidad y lo de después, el responsable. Sin tipo, el primer
    pedazo es la entidad y el último, el responsable."""
    motivos: list[str] = []
    crudo = re.sub(r"\s+", " ", str(texto or "")).strip()
    hora, sin_hora = _hora_de(crudo)
    partes = [
        p.strip()
        for p in re.split(r"\s+[-–—]\s+|\s*[–—]\s*|(?<=\S)-(?=\s)|(?<=\s)-(?=\S)", sin_hora)
        if p.strip()
    ]
    if len(partes) == 1 and "-" in partes[0]:
        partes = [p.strip() for p in partes[0].split("-") if p.strip()]
    # El tipo es el primer pedazo, después de la entidad, que nombra un tipo
    # («AXA COLPATRIA SOAT - GLOSAS - ANA»: la entidad dice SOAT, el tipo es
    # GLOSAS).
    i_tipo = next((i for i, p in enumerate(partes) if i > 0 and tipos_en(p)), None)
    tipo = None
    if i_tipo is None and len(partes) == 1 and tipos_en(partes[0]):
        # «SOAT SURA», sin guiones: el tipo va pegado a la entidad.
        tipo = tipos_en(partes[0])[0]
        motivos.append("el tipo va pegado a la entidad")
        return partes[0].upper()[:300], tipo, None, hora, motivos + ["sin responsable"]
    if i_tipo is not None:
        encontrados = tipos_en(partes[i_tipo])
        tipo = encontrados[0]
        if len(encontrados) > 1:
            motivos.append(
                "nombra más de un tipo (" + ", ".join(NOMBRE_TIPO[t] for t in encontrados) + ")"
            )
        entidad = " - ".join(partes[:i_tipo])
        responsable = " - ".join(partes[i_tipo + 1 :]) or None
    else:
        entidad = partes[0] if partes else crudo
        responsable = " - ".join(partes[1:]) if len(partes) > 1 else None
        motivos.append("sin tipo escrito")
    if not responsable:
        motivos.append("sin responsable")
    return entidad.upper()[:300], tipo, (responsable or None), hora, motivos


def _mes_de_hoja(titulo: str) -> Optional[int]:
    n = _normal(titulo)
    for i, mes in enumerate(MESES, start=1):
        if mes in n or (mes == "SEPTIEMBRE" and "SETIEMBRE" in n):
            return i
    return None


def _es_relleno(texto: str) -> bool:
    """Lo que no es una mesa: un número de día, el nombre de un día o de un
    mes, un título."""
    n = _normal(texto)
    if not n or re.fullmatch(r"[\d\s/.\-:]+", n):
        return True
    if n in DIAS_SEMANA or n in MESES or n in ("MIERCOLES", "SABADO"):
        return True
    if re.fullmatch(r"(DIA )?FESTIVO|NO HAY( MESAS?)?|SIN MESAS?|[-_.*]+", n):
        return True
    if re.fullmatch(r"(CRONOGRAMA|CALENDARIO)( DE)?( CONCILIACIONES?)?( \d{4})?", n):
        return True
    return any(n == f"{m} {a}" for m in MESES for a in range(2020, 2101))


def leer_cronograma(contenido: bytes) -> CronogramaLeido:
    """Lee el cronograma de Excel: las mesas debajo de cada día y las notas.

    Cómo es el archivo de 2026 (nota de bitácora del 29-10-2026, 10:16): una
    hoja por mes, una fila de fechas por semana (la del lunes sale de una
    fórmula, los demás días suman uno) y, debajo de cada día, un renglón por
    mesa. Se lee con los valores guardados (lo que Excel ya calculó). Hay un
    cuadro «Notas» por mes.
    """
    from openpyxl import load_workbook

    if len(contenido) > MAX_BYTES_EXCEL:
        raise AgendaInvalida("El archivo pasa de 15 MB: no parece el cronograma.")
    try:
        libro = load_workbook(io.BytesIO(contenido), data_only=True, read_only=False)
    except Exception as exc:  # noqa: BLE001 — cualquier archivo que no sea Excel
        raise AgendaInvalida(
            "No se pudo abrir el archivo: tiene que ser el cronograma en Excel (.xlsx)."
        ) from exc

    salida = CronogramaLeido()
    vistas: Counter = Counter()
    for hoja in libro.worksheets:
        # La hoja LISTADO la escribe «Bajar en Excel», con todos los datos: no
        # es una hoja del cronograma, y avisaba en rojo que no tenía fechas.
        if _normal(hoja.title) == HOJA_LISTADO:
            continue
        salida.hojas.append(hoja.title)
        _leer_hoja(hoja, salida, vistas)
    if not salida.mesas and not salida.avisos:
        salida.avisos.append(
            "No se encontró ninguna mesa: revise que sea el cronograma, con las fechas en cada semana."
        )
    return salida


def _a_fecha(valor: Any) -> Optional[date]:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def _leer_hoja(hoja, salida: CronogramaLeido, vistas: Counter) -> None:
    from openpyxl.utils import get_column_letter

    fechas: dict[tuple[int, int], date] = {}
    textos: dict[tuple[int, int], str] = {}
    for fila in hoja.iter_rows():
        for c in fila:
            v = c.value
            if v is None:
                continue
            f = _a_fecha(v)
            if f is not None:
                fechas[(c.row, c.column)] = f
            elif isinstance(v, str) and v.strip():
                textos[(c.row, c.column)] = v
    if not fechas:
        if any(not _es_relleno(t) for t in textos.values()):
            salida.avisos.append(
                f"La hoja «{hoja.title}» no trae fechas que se puedan leer: no se cargó."
            )
        return

    # Las filas de semana: las que tienen 3 o más fechas.
    por_fila = Counter(r for (r, _c) in fechas)
    filas_semana = sorted(r for r, n in por_fila.items() if n >= 3)
    if not filas_semana:
        salida.avisos.append(f"La hoja «{hoja.title}» no tiene semanas con fechas: no se cargó.")
        return
    # Las columnas de los días: las que tienen fecha en las filas de semana.
    por_columna = Counter(c for (r, c) in fechas if r in filas_semana)
    columnas = sorted(c for c, _n in por_columna.most_common(7))

    # El cuadro «Notas»: la celda que dice NOTAS y lo que tiene debajo.
    celdas_notas: set[tuple[int, int]] = set()
    mes_hoja = _mes_de_hoja(hoja.title)
    for (r, c), t in sorted(textos.items()):
        if re.match(r"^\s*NOTAS?\b", _normal(t)):
            celdas_notas.add((r, c))
            resto = re.sub(r"^\s*NOTAS?\s*:?\s*", "", t, flags=re.I).strip()
            partes = [resto] if resto else []
            fila = r + 1
            while (fila, c) in textos and fila < r + 60:
                celdas_notas.add((fila, c))
                partes.append(textos[(fila, c)].strip())
                fila += 1
            texto_nota = "\n".join(p for p in partes if p)
            if texto_nota and mes_hoja:
                anio = Counter(f.year for f in fechas.values()).most_common(1)[0][0]
                previa = salida.notas.get((anio, mes_hoja))
                salida.notas[(anio, mes_hoja)] = (previa + "\n" if previa else "") + texto_nota

    for i, r in enumerate(filas_semana):
        hasta = (
            filas_semana[i + 1]
            if i + 1 < len(filas_semana)
            else max(rr for (rr, _c) in textos) + 1
            if textos
            else r + 1
        )
        for k, c in enumerate(columnas):
            dia = fechas.get((r, c))
            motivo_fecha = None
            if dia is None:
                # La celda del día no trae fecha: se deduce del día de al lado.
                vecino = next(
                    (
                        (fechas[(r, columnas[j])], j - k)
                        for j in range(len(columnas))
                        if (r, columnas[j]) in fechas
                    ),
                    None,
                )
                if vecino is None:
                    continue
                dia = vecino[0] - timedelta(days=vecino[1])
                motivo_fecha = (
                    f"la celda del día ({get_column_letter(c)}{r}) no trae fecha: se dedujo el "
                    f"{dia.strftime('%d/%m/%Y')} por el día de al lado"
                )
            for rr in range(r + 1, hasta):
                t = textos.get((rr, c))
                if t is None or (rr, c) in celdas_notas:
                    continue
                for renglon in str(t).splitlines():
                    if _es_relleno(renglon):
                        continue
                    entidad, tipo, responsable, hora, motivos = partir_renglon(renglon)
                    if motivo_fecha:
                        motivos.insert(0, motivo_fecha)
                    normal = _normal(renglon)
                    vistas[(dia.isoformat(), normal)] += 1
                    clave = hashlib.sha1(
                        f"{dia.isoformat()}|{normal}|{vistas[(dia.isoformat(), normal)]}".encode()
                    ).hexdigest()
                    salida.mesas.append(
                        MesaLeida(
                            fecha=dia.isoformat(),
                            entidad=entidad,
                            tipo=tipo,
                            responsable=responsable,
                            hora_inicio=hora,
                            texto_original=renglon.strip(),
                            hoja=hoja.title,
                            celda=f"{get_column_letter(c)}{rr}",
                            motivos=motivos,
                            clave=clave,
                        )
                    )


def _quitar_repetidas_entre_hojas(leido: CronogramaLeido) -> None:
    """Los días de otro mes que una hoja muestra al comienzo o al final de
    sus semanas: si la misma mesa está en las dos hojas, cuenta una vez."""
    vistas: set[tuple[str, str]] = set()
    unicas = []
    for m in leido.mesas:
        llave = (m.fecha, m.clave)
        if llave in vistas:
            continue
        vistas.add(llave)
        unicas.append(m)
    leido.mesas = unicas


def _marcar_entidades(leido: CronogramaLeido, conocidas: list[dict]) -> None:
    for m in leido.mesas:
        if not es_entidad_conocida(m.entidad, conocidas):
            m.motivos.append("la entidad no está en el catálogo del motor")


def _ya_en_calendario(db: Session, mesas: list[MesaLeida]) -> list[bool]:
    """Qué renglones del Excel ya están en el calendario, uno por renglón.

    Está si viene de un cargue anterior (la misma clave: el mismo archivo,
    otra vez) o si el calendario ya tiene una mesa ese día, con esa entidad
    y ese tipo: anotada a mano, o la que el propio calendario escribió en
    «Bajar en Excel». Antes solo se miraba la clave, y volver a cargar el
    Excel que bajó el calendario repetía las mesas anotadas a mano (prueba
    del 10-11-2026). Un renglón sin tipo, o una mesa sin tipo, se toma por la
    misma mesa. Cada mesa del calendario cuenta una sola vez: dos renglones
    iguales el mismo día, con una sola mesa anotada, dejan uno nuevo. Las
    mesas quitadas también cuentan, como siempre contaron por la clave: el
    Excel no las devuelve al calendario.
    """
    if not mesas:
        return []
    fechas = sorted({m.fecha for m in mesas})
    existentes = (
        db.query(AgendaConciliacionRecord)
        .filter(AgendaConciliacionRecord.fecha.in_(fechas))
        .order_by(AgendaConciliacionRecord.id)
        .all()
    )
    # Las vivas primero: si hay una viva y una quitada, el renglón es la viva.
    existentes.sort(key=lambda r: (r.eliminada_en is not None, r.id))
    por_clave = {r.clave_importacion: r for r in existentes if r.clave_importacion}
    por_dia: dict[tuple[str, str], list[AgendaConciliacionRecord]] = {}
    for r in existentes:
        por_dia.setdefault((r.fecha, _normal(r.entidad)), []).append(r)
    usadas: set[int] = set()
    ya = [False] * len(mesas)
    for i, m in enumerate(mesas):  # primero la clave: es la prueba más fuerte
        r = por_clave.get(m.clave)
        if r is not None and r.id not in usadas:
            ya[i] = True
            usadas.add(r.id)
    for i, m in enumerate(mesas):
        if ya[i]:
            continue
        for r in por_dia.get((m.fecha, _normal(m.entidad)), []):
            if r.id in usadas or (m.tipo and r.tipo and m.tipo != r.tipo):
                continue
            ya[i] = True
            usadas.add(r.id)
            break
    return ya


def vista_previa(db: Session, contenido: bytes) -> dict:
    """Lo que se cargaría, sin cargar nada: las cuentas por tipo, lo que ya
    está en el calendario y lo dudoso, renglón por renglón."""
    leido = leer_cronograma(contenido)
    _quitar_repetidas_entre_hojas(leido)
    _marcar_entidades(leido, entidades_conocidas(db))
    ya = _ya_en_calendario(db, leido.mesas)
    por_tipo = Counter(m.tipo or "SIN" for m in leido.mesas)
    por_mes = Counter(m.fecha[:7] for m in leido.mesas)
    nuevas = [m for m, esta in zip(leido.mesas, ya) if not esta]
    return {
        "total": len(leido.mesas),
        "nuevas": len(nuevas),
        "ya_en_calendario": len(leido.mesas) - len(nuevas),
        # Lo que entraría marcado: lo que ya está no se vuelve a cargar.
        "para_revisar": sum(1 for m in nuevas if m.motivos),
        "por_tipo": {NOMBRE_TIPO.get(t, "Sin tipo"): n for t, n in por_tipo.most_common()},
        "por_mes": dict(sorted(por_mes.items())),
        "hojas": leido.hojas,
        "notas": [{"anio": a, "mes": m, "texto": t} for (a, m), t in sorted(leido.notas.items())],
        "avisos": leido.avisos,
        "mesas": [dict(m.como_dict(), ya_en_calendario=esta) for m, esta in zip(leido.mesas, ya)],
    }


def confirmar_importacion(db: Session, contenido: bytes, usuario: str) -> dict:
    """Carga las mesas nuevas del cronograma (las que ya están no se repiten)
    y las notas de los meses que no tengan nota."""
    leido = leer_cronograma(contenido)
    _quitar_repetidas_entre_hojas(leido)
    _marcar_entidades(leido, entidades_conocidas(db))
    ya = _ya_en_calendario(db, leido.mesas)
    cargadas = 0
    for m, esta in zip(leido.mesas, ya):
        if esta:
            continue
        db.add(
            AgendaConciliacionRecord(
                fecha=m.fecha,
                hora_inicio=m.hora_inicio,
                entidad=m.entidad or "SIN ENTIDAD",
                tipo=m.tipo,
                responsable=(m.responsable or None) and m.responsable[:200],
                # El Excel no dice si la mesa se hizo: entra «Programada», y la
                # pantalla pide confirmar las que ya pasaron. No se inventa.
                estado="PROGRAMADA",
                origen="EXCEL",
                origen_detalle=f"{m.hoja}!{m.celda}"[:300],
                texto_original=m.texto_original,
                clave_importacion=m.clave,
                revisar=1 if m.motivos else 0,
                revisar_motivo="; ".join(m.motivos) or None,
                creado_por=usuario,
            )
        )
        cargadas += 1
    notas_nuevas = 0
    for (anio, mes), texto in leido.notas.items():
        rec = (
            db.query(AgendaNotaMesRecord)
            .filter(AgendaNotaMesRecord.anio == anio, AgendaNotaMesRecord.mes == mes)
            .first()
        )
        if rec is None or not (rec.texto or "").strip():
            if rec is None:
                rec = AgendaNotaMesRecord(anio=anio, mes=mes)
                db.add(rec)
            rec.texto = texto
            rec.actualizado_por = usuario
            notas_nuevas += 1
    db.commit()
    return {
        "cargadas": cargadas,
        "ya_estaban": len(leido.mesas) - cargadas,
        "para_revisar": sum(1 for m, esta in zip(leido.mesas, ya) if m.motivos and not esta),
        "notas_cargadas": notas_nuevas,
        "avisos": leido.avisos,
    }


# ── Bajarlo en Excel ─────────────────────────────────────────────────────


def exportar_excel(db: Session, anio: int) -> bytes:
    """El calendario de un año en Excel: una hoja por mes, con la forma del
    cronograma (las semanas de lunes a domingo y, en cada día, un renglón por
    mesa «ENTIDAD - tipo - responsable (hora)»), y una hoja LISTADO con todos
    los datos.

    El enlace de la reunión no sale en el Excel: puede traer la clave de la
    sala, y el Excel se reenvía (lo propuso Claude, plan sección 7)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    if not (2000 <= int(anio) <= 2100):
        raise AgendaInvalida("El año no es válido.")
    mesas = listar(db, f"{anio}-01-01", f"{anio}-12-31")
    notas = {
        n.mes: n.texto
        for n in db.query(AgendaNotaMesRecord).filter(AgendaNotaMesRecord.anio == anio).all()
        if (n.texto or "").strip()
    }
    por_dia: dict[str, list[dict]] = {}
    for m in mesas:
        por_dia.setdefault(m["fecha"], []).append(m)

    libro = Workbook()
    libro.remove(libro.active)
    fino = Side(style="thin", color="B0BEC5")
    borde = Border(left=fino, right=fino, top=fino, bottom=fino)
    azul = PatternFill("solid", fgColor="0B3D91")
    gris = PatternFill("solid", fgColor="ECEFF1")
    for mes in range(1, 13):
        hoja = libro.create_sheet(MESES[mes - 1])
        hoja["A1"] = f"CRONOGRAMA DE CONCILIACIONES — {MESES[mes - 1]} {anio}"
        hoja["A1"].font = Font(bold=True, size=13)
        for i, dia in enumerate(DIAS_SEMANA):
            celda = hoja.cell(
                row=3,
                column=i + 1,
                value=dia.replace("MIERCOLES", "MIÉRCOLES").replace("SABADO", "SÁBADO"),
            )
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = azul
            celda.alignment = Alignment(horizontal="center")
            hoja.column_dimensions[chr(65 + i)].width = 34
        primero = date(anio, mes, 1)
        lunes = primero - timedelta(days=primero.weekday())
        fila = 4
        while lunes.month == mes or lunes < primero:
            for i in range(7):
                d = lunes + timedelta(days=i)
                c = hoja.cell(row=fila, column=i + 1, value=d)
                c.number_format = "DD/MM/YYYY"
                c.font = Font(bold=True, color="0B3D91" if d.month == mes else "90A4AE")
                c.fill = gris
                c.border = borde
                renglones = [
                    " - ".join(
                        x
                        for x in (
                            m["entidad"],
                            NOMBRE_TIPO.get(m["tipo"] or "", ""),
                            m["responsable"] or "",
                        )
                        if x
                    )
                    + (f" ({m['hora_inicio']})" if m["hora_inicio"] else "")
                    + (" [CANCELADA]" if m["estado"] == "CANCELADA" else "")
                    for m in por_dia.get(d.isoformat(), [])
                ]
                cuerpo = hoja.cell(row=fila + 1, column=i + 1, value="\n".join(renglones) or None)
                cuerpo.alignment = Alignment(wrap_text=True, vertical="top")
                cuerpo.border = borde
            hoja.row_dimensions[fila + 1].height = max(
                45,
                15
                * max(
                    1,
                    max(
                        len(por_dia.get((lunes + timedelta(days=i)).isoformat(), []))
                        for i in range(7)
                    ),
                ),
            )
            fila += 2
            lunes += timedelta(days=7)
        hoja.cell(row=fila + 1, column=1, value="NOTAS").font = Font(bold=True)
        if notas.get(mes):
            nota = hoja.cell(row=fila + 2, column=1, value=notas[mes])
            nota.alignment = Alignment(wrap_text=True, vertical="top")
            hoja.merge_cells(start_row=fila + 2, start_column=1, end_row=fila + 2, end_column=7)
            hoja.row_dimensions[fila + 2].height = 60

    lista = libro.create_sheet(HOJA_LISTADO)
    titulos = ["FECHA", "HORA INICIO", "HORA FIN", "ENTIDAD", "NIT", "TIPO", "RESPONSABLE", "MODALIDAD",
               "LUGAR", "VALOR", "ESTADO", "ACTA", "NOTAS", "PARA REVISAR", "ORIGEN"]  # fmt: skip
    lista.append(titulos)
    for c in lista[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = azul
    for m in mesas:
        lista.append(
            [
                date.fromisoformat(m["fecha"]),
                m["hora_inicio"],
                m["hora_fin"],
                m["entidad"],
                m["nit"],
                m["tipo_nombre"],
                m["responsable"],
                m["modalidad"],
                m["lugar"],
                m["valor"],
                m["estado_nombre"],
                m["acta_numero"],
                m["notas"],
                m["revisar_motivo"] if m["revisar"] else None,
                m["origen_detalle"] or m["origen"],
            ]
        )
    for fila in lista.iter_rows(min_row=2, max_col=1):
        fila[0].number_format = "DD/MM/YYYY"
    for i, ancho in enumerate(
        (12, 10, 10, 40, 14, 14, 26, 12, 24, 16, 14, 10, 40, 40, 18), start=1
    ):
        lista.column_dimensions[chr(64 + i)].width = ancho
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
