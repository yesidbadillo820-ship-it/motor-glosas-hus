"""La papelera de glosas: lo que se guarda al borrar y lo que vuelve al restaurar.

12-11-2026 (prueba y error de «Auditoría»; Yesid: «dale, arregle todos y siga
con el siguiente botón», PN-34). Lo que se vio:

- **Borrar una glosa no quedaba anotado**, ni una ni varias de un golpe.
- **La papelera guardaba solo la glosa.** La base borra con ella sus renglones
  de conceptos, las versiones del escrito, los comentarios y su conciliación
  con los adjuntos (`ON DELETE CASCADE`), y eso no volvía al restaurar. En el
  PC, 6.133 glosas tienen conceptos (166.467 renglones) y 3.258 tienen
  versiones del escrito: dos de cada tres.
- **Si la copia no se podía guardar, la glosa se borraba de todos modos.**
- **A los 30 días el motor vacía la papelera cada noche sin anotarlo:** de una
  glosa borrada no quedaba ni quién la borró.
- **La purga a mano** anotaba un número interno, sin la factura.

Las tablas que cuelgan de la glosa se leen del modelo (`_bloques_que_cuelgan`),
no de una lista escrita a mano: el 12-11 ya había fallado «Restaurar» por una
lista de fechas que se quedó atrás.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import Date, DateTime, Table, inspect, select
from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.database import Base
from app.models.db import AuditLogRecord, GlosaEliminadaRecord, GlosaRecord, UsuarioRecord
from app.repositories.audit_repository import ip_de_quien_pide

TABLA_DE_GLOSAS = GlosaRecord.__tablename__
DIAS_PARA_RESTAURAR = 30
#: Con qué nombre firma el motor lo que hace solo.
EL_MOTOR = "motor"
ROL_DEL_MOTOR = "SISTEMA"

MENSAJE_NO_SE_PUDO_RESTAURAR = (
    "No se pudo restaurar la glosa. Sigue guardada en la papelera: no se perdió. "
    "Avise a quien administra el motor; el motivo quedó en su registro."
)
MENSAJE_NO_SE_BORRO = (
    "No se borró la glosa: no se pudo dejar su copia en la papelera, y sin copia "
    "no se podría restaurar. Avise a quien administra el motor; el motivo quedó en "
    "su registro."
)


class NoSePudo(RuntimeError):
    """Algo de la papelera no se pudo hacer; el mensaje va tal cual a la pantalla."""


class NoEsta(LookupError):
    """Ese renglón de la papelera no existe."""


# ─── De la base a texto, y de vuelta ───────────────────────────────────────


def _a_texto(valor: Any) -> Any:
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return valor


def _campos_de_fecha(tabla: Table) -> tuple[str, ...]:
    return tuple(c.name for c in tabla.columns if isinstance(c.type, (Date, DateTime)))


def campos_de_fecha_de_la_glosa() -> tuple[str, ...]:
    """Los campos de la glosa que son fecha, leídos del modelo (12-11-2026).

    La lista estaba escrita a mano con siete campos y la glosa ya tenía doce:
    con fecha de escrito, de radicado o de veredicto, «Restaurar» fallaba.
    """
    return tuple(
        atributo.key
        for atributo in inspect(GlosaRecord).column_attrs
        if isinstance(atributo.columns[0].type, (Date, DateTime))
    )


def _fecha_de_vuelta(texto: Any) -> Optional[datetime]:
    if not isinstance(texto, str):
        return texto
    try:
        return a_utc(datetime.fromisoformat(texto))
    except ValueError:
        return None


def glosa_a_dict(g: GlosaRecord) -> dict[str, Any]:
    """Todos los campos de la glosa, listos para guardar como JSON."""
    return {col.key: _a_texto(getattr(g, col.key)) for col in inspect(g).mapper.column_attrs}


# ─── Lo que cuelga de la glosa ─────────────────────────────────────────────


def _hijas_de(madre: str) -> list[tuple[Table, str]]:
    """Las tablas que la base borra junto con un renglón de `madre`."""
    salida = []
    for tabla in Base.metadata.sorted_tables:
        for llave in tabla.foreign_keys:
            if llave.column.table.name == madre and (llave.ondelete or "").upper() == "CASCADE":
                salida.append((tabla, llave.parent.name))
    return salida


def tablas_que_cuelgan() -> list[str]:
    """Los nombres de todo lo que se va con una glosa, hijas y nietas."""
    salida: list[str] = []
    pendientes = [TABLA_DE_GLOSAS]
    while pendientes:
        for tabla, _ in _hijas_de(pendientes.pop(0)):
            if tabla.name not in salida:
                salida.append(tabla.name)
                pendientes.append(tabla.name)
    return salida


def _llave_propia(tabla: Table) -> Optional[str]:
    columnas = list(tabla.primary_key.columns)
    return columnas[0].name if len(columnas) == 1 else None


def _bloques_que_cuelgan(db: Session, glosa_id: int) -> list[dict[str, Any]]:
    """Lo que la base va a borrar con la glosa, madre antes que hija."""
    bloques: list[dict[str, Any]] = []
    pendientes: list[tuple[str, list[Any]]] = [(TABLA_DE_GLOSAS, [glosa_id])]
    vistas: set[str] = set()
    while pendientes:
        madre, ids = pendientes.pop(0)
        for tabla, columna in _hijas_de(madre):
            if tabla.name in vistas or not ids:
                continue
            vistas.add(tabla.name)
            filas = [
                {k: _a_texto(v) for k, v in dict(fila).items()}
                for fila in db.execute(select(tabla).where(tabla.c[columna].in_(ids))).mappings()
            ]
            if not filas:
                continue
            bloques.append(
                {"tabla": tabla.name, "madre": madre, "columna": columna, "filas": filas}
            )
            propia = _llave_propia(tabla)
            if propia:
                pendientes.append((tabla.name, [f[propia] for f in filas]))
    return bloques


def _resumen_de(bloques: list[dict[str, Any]]) -> str:
    """«27 de conceptos_glosa, 2 de dictamen_versiones», para el rastro."""
    partes = [f"{len(b['filas'])} de {b['tabla']}" for b in bloques if b.get("filas")]
    return ", ".join(partes)


# ─── Borrar ────────────────────────────────────────────────────────────────


def guardar_copia(
    db: Session, glosa: GlosaRecord, eliminado_por: str, motivo: str = ""
) -> GlosaEliminadaRecord:
    """Deja en la papelera la glosa y lo que cuelga de ella. No borra nada."""
    bloques = _bloques_que_cuelgan(db, glosa.id)
    reg = GlosaEliminadaRecord(
        glosa_id_original=glosa.id,
        snapshot_json=json.dumps(glosa_a_dict(glosa), ensure_ascii=False, default=str),
        colgaba_json=json.dumps(bloques, ensure_ascii=False, default=str) if bloques else None,
        eliminado_por=eliminado_por,
        motivo=(motivo or "")[:300] or None,
    )
    db.add(reg)
    db.flush()
    return reg


def _detalle_de(glosa_o_copia: Any, extra: str = "") -> str:
    """«Factura HUS… · ENTIDAD · código TA0201 · $ 25.000 · estado RESPONDIDA».

    Lleva la factura escrita: una glosa borrada ya no está en la tabla, y este
    texto es lo que deja encontrarla al buscar por factura en el registro.
    """

    def campo(nombre: str) -> Any:
        if isinstance(glosa_o_copia, dict):
            return glosa_o_copia.get(nombre)
        return getattr(glosa_o_copia, nombre, None)

    try:
        valor = f"{float(campo('valor_objetado') or 0):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        valor = "0"
    partes = [
        f"Factura {str(campo('factura') or 'sin número')[:50]}",
        str(campo("eps") or "sin entidad")[:80],
        f"código {str(campo('codigo_glosa'))[:20]}" if campo("codigo_glosa") else "",
        f"$ {valor}",
        f"estado {str(campo('estado'))[:30]}" if campo("estado") else "",
        extra,
    ]
    return " · ".join(parte for parte in partes if parte)[:1000]


def borrar_glosa(
    db: Session,
    glosa: GlosaRecord,
    quien: UsuarioRecord,
    motivo: str = "",
    *,
    en_lote: bool = False,
) -> int:
    """Borra la glosa dejando su copia completa en la papelera y un renglón en
    el registro, todo junto o nada. Hace `commit`.

    Si la copia no se puede guardar, no borra: antes la glosa se iba de todos
    modos y no había de dónde restaurarla.
    """
    glosa_id = glosa.id
    try:
        reg = guardar_copia(db, glosa, eliminado_por=quien.email, motivo=motivo)
        colgaba = _resumen_de(json.loads(reg.colgaba_json)) if reg.colgaba_json else ""
        extra = [f"papelera #{reg.id}"]
        if motivo:
            extra.append(f"motivo: {motivo[:200]}")
        if colgaba:
            extra.append(f"con ella: {colgaba}")
        if en_lote:
            extra.append("borrada en lote")
        db.add(
            AuditLogRecord(
                usuario_email=quien.email,
                usuario_rol=quien.rol,
                accion="ELIMINAR_GLOSA",
                tabla=TABLA_DE_GLOSAS,
                registro_id=glosa_id,
                detalle=_detalle_de(glosa, " · ".join(extra)),
                ip=ip_de_quien_pide(),
            )
        )
        papelera_id = reg.id
        db.delete(glosa)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(
            f"[PAPELERA] no se borró la glosa {glosa_id}: "
            f"{type(e).__name__}: {str(getattr(e, 'orig', None) or e)[:300]}"
        )
        raise NoSePudo(MENSAJE_NO_SE_BORRO) from e
    return papelera_id


# ─── Restaurar ─────────────────────────────────────────────────────────────


def _devolver_lo_que_colgaba(
    db: Session, bloques: list[dict[str, Any]], id_viejo: int, id_nuevo: int
) -> dict[str, int]:
    """Vuelve a poner lo que la base borró con la glosa. Devuelve cuántos de cada tabla."""
    numeros: dict[str, dict[Any, Any]] = {TABLA_DE_GLOSAS: {id_viejo: id_nuevo}}
    cuenta: dict[str, int] = {}
    for bloque in bloques:
        tabla = Base.metadata.tables.get(str(bloque.get("tabla")))
        madre, columna = bloque.get("madre"), bloque.get("columna")
        if tabla is None or columna not in tabla.c:
            continue  # la tabla ya no existe en el motor: no hay dónde ponerlo
        propia = _llave_propia(tabla)
        fechas = _campos_de_fecha(tabla)
        for fila in bloque.get("filas") or []:
            datos = {k: v for k, v in fila.items() if k in tabla.c}
            for campo in fechas:
                datos[campo] = _fecha_de_vuelta(datos.get(campo))
            madre_nueva = numeros.get(str(madre), {}).get(datos.get(columna))
            if madre_nueva is None:
                continue  # su madre no volvió
            datos[columna] = madre_nueva
            numero = datos.get(propia) if propia else None
            if propia and numero is not None:
                actual = db.execute(
                    select(tabla.c[columna]).where(tabla.c[propia] == numero)
                ).first()
                if actual is not None:
                    if actual[0] in (fila.get(columna), madre_nueva):
                        # La base no lo había borrado: solo se le pone su glosa.
                        db.execute(
                            tabla.update()
                            .where(tabla.c[propia] == numero)
                            .values({columna: madre_nueva})
                        )
                        numeros.setdefault(tabla.name, {})[numero] = numero
                        cuenta[tabla.name] = cuenta.get(tabla.name, 0) + 1
                        continue
                    datos.pop(propia)  # ese número ya es de otro renglón
            resultado = db.execute(tabla.insert().values(**datos))
            if propia:
                nuevo = datos.get(propia) or resultado.inserted_primary_key[0]
                numeros.setdefault(tabla.name, {})[numero] = nuevo
            cuenta[tabla.name] = cuenta.get(tabla.name, 0) + 1
    return cuenta


def restaurar(db: Session, papelera_id: int, quien: UsuarioRecord) -> dict[str, Any]:
    """Devuelve la glosa con lo que colgaba de ella, con su mismo número si
    está libre. Hace `commit`. Si algo falla, la papelera queda como estaba.
    """
    reg = db.get(GlosaEliminadaRecord, papelera_id)
    if reg is None:
        raise NoEsta("Ese renglón ya no está en la papelera.")
    try:
        copia = json.loads(reg.snapshot_json)
        bloques = json.loads(reg.colgaba_json) if reg.colgaba_json else []
    except ValueError as e:
        logger.error(f"[PAPELERA] la copia #{papelera_id} no se puede leer: {e}")
        raise NoSePudo(MENSAJE_NO_SE_PUDO_RESTAURAR) from e

    columnas = {a.key for a in inspect(GlosaRecord).column_attrs}
    campos = {k: v for k, v in copia.items() if k in columnas and k != "id"}
    for campo in campos_de_fecha_de_la_glosa():
        if isinstance(campos.get(campo), str):
            campos[campo] = _fecha_de_vuelta(campos[campo])
    id_viejo = reg.glosa_id_original
    try:
        # Con su mismo número, si nadie lo tomó: así lo que la nombra por él
        # (la mesa de conciliación, el registro, las sugerencias) le sigue
        # sirviendo.
        if id_viejo and db.get(GlosaRecord, id_viejo) is None:
            campos["id"] = id_viejo
        nueva = GlosaRecord(**campos)
        db.add(nueva)
        db.flush()
        volvieron = _devolver_lo_que_colgaba(db, bloques, id_viejo, nueva.id)
        db.add(
            AuditLogRecord(
                usuario_email=quien.email,
                usuario_rol=quien.rol,
                accion="RESTAURAR_GLOSA",
                tabla=TABLA_DE_GLOSAS,
                registro_id=nueva.id,
                ip=ip_de_quien_pide(),
                detalle=_detalle_de(
                    nueva,
                    f"restaurada desde la papelera #{papelera_id}"
                    + (
                        f" · número anterior {id_viejo}"
                        if id_viejo and id_viejo != nueva.id
                        else ""
                    )
                    + (
                        " · volvieron: " + ", ".join(f"{n} de {t}" for t, n in volvieron.items())
                        if volvieron
                        else ""
                    ),
                ),
            )
        )
        db.delete(reg)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(
            f"[PAPELERA] no se pudo restaurar el renglón #{papelera_id}: "
            f"{type(e).__name__}: {str(getattr(e, 'orig', None) or e)[:300]}"
        )
        raise NoSePudo(MENSAJE_NO_SE_PUDO_RESTAURAR) from e
    return {
        "message": "Glosa restaurada",
        "nuevo_id": nueva.id,
        "mismo_numero": bool(id_viejo and nueva.id == id_viejo),
        "volvieron": volvieron,
    }


# ─── Sacar de la papelera para siempre ─────────────────────────────────────


def _copia_de(reg: GlosaEliminadaRecord) -> dict[str, Any]:
    try:
        copia = json.loads(reg.snapshot_json)
        return copia if isinstance(copia, dict) else {}
    except ValueError:
        return {}


def _rastro_de_la_purga(
    reg: GlosaEliminadaRecord, usuario: str, rol: str, como: str
) -> AuditLogRecord:
    """El renglón que queda cuando una glosa sale de la papelera para siempre:
    dice la factura y quién la había borrado, que es lo que ya no va a estar."""
    borrada = (
        a_utc(reg.eliminado_en).astimezone(TZ_BOGOTA).strftime("%d/%m/%Y")
        if reg.eliminado_en
        else "sin fecha"
    )
    return AuditLogRecord(
        usuario_email=usuario,
        usuario_rol=rol,
        accion="PURGAR_PAPELERA",
        tabla="glosas_eliminadas",
        registro_id=reg.id,
        ip=ip_de_quien_pide(),
        detalle=_detalle_de(
            _copia_de(reg),
            f"{como} · la había borrado {reg.eliminado_por or 'alguien sin anotar'} el {borrada}"
            + (f" · motivo: {reg.motivo}" if reg.motivo else "")
            + f" · número de la glosa {reg.glosa_id_original}",
        ),
    )


def purgar(db: Session, papelera_id: int, quien: UsuarioRecord) -> None:
    """Saca un renglón de la papelera para siempre, a mano. Hace `commit`."""
    reg = db.get(GlosaEliminadaRecord, papelera_id)
    if reg is None:
        raise NoEsta("Ese renglón ya no está en la papelera.")
    db.add(_rastro_de_la_purga(reg, quien.email, quien.rol, "purgada a mano"))
    db.delete(reg)
    db.commit()


def purgar_caducadas(db: Session, dias: int = DIAS_PARA_RESTAURAR, dry_run: bool = False) -> dict:
    """Lo que hace el mantenimiento de la noche: saca lo que pasó de 30 días.

    Antes lo borraba sin anotar. Ahora deja un renglón por glosa, a nombre del
    motor: es el único rastro que queda de quién la borró.
    """
    corte = ahora_utc() - timedelta(days=max(1, int(dias)))
    total_antes = db.query(GlosaEliminadaRecord).count()
    caducadas = (
        db.query(GlosaEliminadaRecord).filter(GlosaEliminadaRecord.eliminado_en < corte).all()
    )
    purgadas = 0
    if not dry_run and caducadas:
        for reg in caducadas:
            db.add(
                _rastro_de_la_purga(
                    reg, EL_MOTOR, ROL_DEL_MOTOR, f"pasaron {dias} días en la papelera"
                )
            )
            db.delete(reg)
        db.commit()
        purgadas = len(caducadas)
    estadisticas = {
        "total_antes": total_antes,
        "obsoletas": len(caducadas),
        "purgadas": purgadas,
        "dias_corte": dias,
        "dry_run": bool(dry_run),
    }
    logger.info(
        f"[MANTENIMIENTO] purga papelera: total_antes={total_antes} "
        f"obsoletas={len(caducadas)} purgadas={purgadas} dry_run={dry_run}"
    )
    return estadisticas
