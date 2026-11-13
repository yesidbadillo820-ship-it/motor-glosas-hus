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

12-11-2026, más tarde (prueba y error de «Papelera»; Yesid: «dale, arregle
todos y siga con el siguiente botón», PN-35). Lo que se vio y cómo quedó:

- **Restaurar podía dejar dos glosas de la misma factura** si la factura se
  había vuelto a cargar. Ahora el motor mira antes y lo dice (`YaHayOtra`);
  se restaura solo si quien lo pide insiste.
- **Cualquier glosa se borraba sin freno y sin razón.** Ahora hay una sola
  pregunta para todos los sitios (`antes_de_borrar`): dice cuál glosa es y
  avisa si la respuesta ya se radicó, si la entidad ya decidió, si está en
  conciliación o si tiene nota crédito. Y la razón es obligatoria por
  cualquier camino (`motivo_en_limpio`). Es aviso, no bloqueo: si esas glosas
  no se deben dejar borrar lo decide Yesid (P-201).
- **La lista no decía por qué se borró ni dejaba buscar,** y le mandaba a la
  pantalla el nombre del paciente sin que nadie lo mostrara (`listar`).
"""

from __future__ import annotations

import json
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy import Date, DateTime, Table, func, inspect, select
from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.database import Base
from app.models.db import (
    AuditLogRecord,
    ConciliacionRecord,
    GlosaEliminadaRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.repositories.audit_repository import ip_de_quien_pide
from app.services.registro_actividad import cuando_en_bogota

TABLA_DE_GLOSAS = GlosaRecord.__tablename__
DIAS_PARA_RESTAURAR = 30
#: Con qué nombre firma el motor lo que hace solo.
EL_MOTOR = "motor"
ROL_DEL_MOTOR = "SISTEMA"
#: La razón del borrado es obligatoria: con menos letras no dice nada.
LARGO_MINIMO_DEL_MOTIVO = 3
#: Cuántos renglones manda la lista de una vez. Lo demás se encuentra buscando.
TOPE_DE_LA_LISTA = 500
#: Al buscar se leen las copias una por una: hasta estas, las más nuevas.
TOPE_AL_BUSCAR = 5_000

MENSAJE_NO_SE_PUDO_RESTAURAR = (
    "No se pudo restaurar la glosa. Sigue guardada en la papelera: no se perdió. "
    "Avise a quien administra el motor; el motivo quedó en su registro."
)
MENSAJE_NO_SE_BORRO = (
    "No se borró la glosa: no se pudo dejar su copia en la papelera, y sin copia "
    "no se podría restaurar. Avise a quien administra el motor; el motivo quedó en "
    "su registro."
)
MENSAJE_FALTA_EL_MOTIVO = (
    "Escriba por qué se elimina la glosa (al menos 3 letras). La razón queda en la "
    "papelera y en el registro: es lo que después deja saber por qué se borró."
)


class NoSePudo(RuntimeError):
    """Algo de la papelera no se pudo hacer; el mensaje va tal cual a la pantalla."""


class NoEsta(LookupError):
    """Ese renglón de la papelera no existe."""


class FaltaElMotivo(ValueError):
    """Se pidió borrar una glosa sin decir por qué."""


class YaHayOtra(RuntimeError):
    """En la bandeja ya hay una glosa de esa factura, con ese código y de esa
    entidad. El mensaje va tal cual a la pantalla, que pregunta si se sigue."""

    def __init__(self, cuantas: int, mensaje: str) -> None:
        super().__init__(mensaje)
        self.cuantas = cuantas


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


# ─── Antes de borrar: cuál glosa es y qué hay que saber ────────────────────


def motivo_en_limpio(motivo: Optional[str]) -> str:
    """La razón del borrado, sin espacios de sobra. Si no dice nada, no se borra."""
    texto = " ".join(str(motivo or "").split())[:300]
    if len(texto) < LARGO_MINIMO_DEL_MOTIVO:
        raise FaltaElMotivo(MENSAJE_FALTA_EL_MOTIVO)
    return texto


def _pesos(valor: Any) -> str:
    try:
        return "$ " + f"{float(valor or 0):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "$ 0"


def _dia_en_bogota(momento: Optional[datetime]) -> str:
    return a_utc(momento).astimezone(TZ_BOGOTA).strftime("%d/%m/%Y") if momento else ""


#: Los estados que quieren decir que la entidad ya contestó.
_YA_DECIDIDA = ("LEVANTADA", "ACEPTADA", "RATIFICADA")


def avisos_antes_de_borrar(db: Session, glosa: GlosaRecord) -> list[str]:
    """Lo que tiene que saber quien va a borrar esta glosa. Vacío si no hay nada.

    «Ya se radicó» es que la RESPUESTA se radicó ante la entidad, y de eso
    queda constancia en `radicado_en`. El estado «RADICADA» es otra cosa: así
    nace la glosa cuando se recibe (`recepcion_service`), y por él no se avisa.
    """
    avisos: list[str] = []
    if glosa.radicado_en:
        avisos.append(
            f"La respuesta ya se radicó ante la entidad el {_dia_en_bogota(glosa.radicado_en)}."
        )
    decision = str(glosa.decision_eps or "").strip().upper()
    if decision not in _YA_DECIDIDA:
        estado = str(glosa.estado or "").strip().upper()
        decision = estado if estado in _YA_DECIDIDA else ""
    if decision:
        cuando = (
            f", el {_dia_en_bogota(glosa.fecha_decision_eps)}" if glosa.fecha_decision_eps else ""
        )
        avisos.append(f"Ya tiene la decisión de la entidad: {decision.lower()}{cuando}.")
    en_mesa = (
        db.query(func.count(ConciliacionRecord.id))
        .filter(ConciliacionRecord.glosa_id == glosa.id)
        .scalar()
        or 0
    )
    if en_mesa:
        cuantos = "un renglón" if en_mesa == 1 else f"{en_mesa} renglones"
        avisos.append(f"Está en conciliación: tiene {cuantos} en la mesa.")
    nota = str(glosa.numero_nota_credito or "").strip()
    if nota:
        valor = f" por {_pesos(glosa.valor_nota_credito)}" if glosa.valor_nota_credito else ""
        avisos.append(f"Tiene la nota crédito {nota[:60]}{valor}.")
    return avisos


def antes_de_borrar(db: Session, glosa: GlosaRecord) -> dict[str, Any]:
    """La pregunta de «¿eliminar esta glosa?», igual para todas las pantallas:
    cuál es (factura, entidad y valor, no el número interno) y qué avisos tiene."""
    return {
        "glosa_id": glosa.id,
        "factura": glosa.factura or "",
        "entidad": glosa.eps or "",
        "codigo_glosa": glosa.codigo_glosa or "",
        "valor_objetado": float(glosa.valor_objetado or 0),
        "estado": glosa.estado or "",
        "avisos": avisos_antes_de_borrar(db, glosa),
        "dias_para_restaurar": DIAS_PARA_RESTAURAR,
        "largo_minimo_del_motivo": LARGO_MINIMO_DEL_MOTIVO,
    }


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

    partes = [
        f"Factura {str(campo('factura') or 'sin número')[:50]}",
        str(campo("eps") or "sin entidad")[:80],
        f"código {str(campo('codigo_glosa'))[:20]}" if campo("codigo_glosa") else "",
        _pesos(campo("valor_objetado")),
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

    La razón es obligatoria por cualquier camino (`FaltaElMotivo`): es lo
    único que después dice por qué se borró.
    """
    motivo = motivo_en_limpio(motivo)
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


# ─── ¿Ya hay otra glosa de esa factura en la bandeja? ──────────────────────

Llave = tuple[str, str, str]


def _llave_de(factura: Any, codigo: Any, entidad: Any) -> Optional[Llave]:
    """Factura, código y entidad como se comparan. Sin factura no hay con qué."""
    fac = str(factura or "").strip().upper()
    if not fac or fac in ("N/A", "NA", "SIN FACTURA"):
        return None
    return (fac, str(codigo or "").strip().upper(), str(entidad or "").strip().upper())


def _las_que_ya_estan(db: Session, llaves: Iterable[Optional[Llave]]) -> dict[Llave, int]:
    """Cuántas glosas hay hoy en la bandeja con cada factura + código + entidad.

    Va una consulta por cada 400 facturas, no una por renglón, y usa el índice
    de la factura sin espacios y en mayúsculas (`ix_historial_factura_norm`).
    """
    buscadas = {llave for llave in llaves if llave}
    if not buscadas:
        return {}
    factura_norm = func.upper(func.trim(GlosaRecord.factura))
    facturas = sorted({llave[0] for llave in buscadas})
    cuenta: dict[Llave, int] = {}
    for i in range(0, len(facturas), 400):
        filas = db.query(factura_norm, GlosaRecord.codigo_glosa, GlosaRecord.eps).filter(
            factura_norm.in_(facturas[i : i + 400])
        )
        for factura, codigo, entidad in filas:
            llave = _llave_de(factura, codigo, entidad)
            if llave in buscadas:
                cuenta[llave] = cuenta.get(llave, 0) + 1
    return cuenta


def _mensaje_de_ya_hay(copia: dict[str, Any], cuantas: int) -> str:
    hay = "Ya hay una glosa" if cuantas == 1 else f"Ya hay {cuantas} glosas"
    return (
        f"{hay} de la factura {copia.get('factura')} en la bandeja, con el mismo código "
        f"({copia.get('codigo_glosa') or 'sin código'}) y de la misma entidad. "
        f"Si restaura esta, quedan {cuantas + 1}."
    )


def restaurar(
    db: Session, papelera_id: int, quien: UsuarioRecord, *, aun_asi: bool = False
) -> dict[str, Any]:
    """Devuelve la glosa con lo que colgaba de ella, con su mismo número si
    está libre. Hace `commit`. Si algo falla, la papelera queda como estaba.

    Si la factura se volvió a cargar y ya hay en la bandeja una glosa con el
    mismo código y de la misma entidad, no restaura: avisa (`YaHayOtra`). Con
    `aun_asi` sí restaura, y lo deja anotado.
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

    llave = _llave_de(copia.get("factura"), copia.get("codigo_glosa"), copia.get("eps"))
    ya_habia = _las_que_ya_estan(db, [llave]).get(llave, 0) if llave else 0
    if ya_habia and not aun_asi:
        raise YaHayOtra(ya_habia, _mensaje_de_ya_hay(copia, ya_habia))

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
                    )
                    + (
                        f" · ya había {ya_habia} de esa factura con ese código en la "
                        "bandeja: se restauró de todos modos"
                        if ya_habia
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
        "ya_habia": ya_habia,
    }


# ─── La lista ──────────────────────────────────────────────────────────────


def _para_buscar(texto: Any) -> str:
    """Sin tildes y en minúsculas: «compania» encuentra «COMPAÑÍA»."""
    plano = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in plano if unicodedata.category(c) != "Mn").casefold()


def _nombres_de(db: Session, correos: Iterable[Any]) -> dict[str, str]:
    """El nombre de cada cuenta, en una sola consulta."""
    buscados = {str(c).strip().lower() for c in correos if c}
    if not buscados:
        return {}
    return {
        str(correo).lower(): nombre or ""
        for correo, nombre in db.query(UsuarioRecord.email, UsuarioRecord.nombre).filter(
            func.lower(UsuarioRecord.email).in_(buscados)
        )
    }


def _fila_de(
    reg: GlosaEliminadaRecord, copia: dict[str, Any], nombre: str, ahora: datetime
) -> dict[str, Any]:
    """Un renglón de la papelera, como lo muestra la pantalla. Sin el paciente."""
    eliminado_en = a_utc(reg.eliminado_en)
    quedan = (
        DIAS_PARA_RESTAURAR - (ahora - eliminado_en).days if eliminado_en else DIAS_PARA_RESTAURAR
    )
    return {
        "id": reg.id,
        "glosa_id_original": reg.glosa_id_original,
        "eliminado_por": reg.eliminado_por,
        "eliminado_por_nombre": nombre,
        "eliminado_en": eliminado_en.isoformat() if eliminado_en else None,
        "cuando": cuando_en_bogota(reg.eliminado_en),
        "motivo": reg.motivo,
        "dias_restantes_restaurar": max(0, quedan),
        "eps": copia.get("eps"),
        "factura": copia.get("factura"),
        "codigo_glosa": copia.get("codigo_glosa"),
        "valor_objetado": copia.get("valor_objetado"),
        "estado": copia.get("estado"),
        "ya_hay_otra": 0,
    }


def listar(db: Session, buscar: str = "") -> dict[str, Any]:
    """Lo que hay en la papelera y todavía se puede restaurar, lo más nuevo primero.

    Con `buscar`, solo lo que lo tenga en la factura, la entidad, el código, la
    razón o en quien la borró (sin importar tildes ni mayúsculas). Se busca
    sobre los campos, no sobre toda la copia: si no, «levantada» encontraría
    cualquier glosa cuyo escrito diga esa palabra.

    Devuelve `{"items", "total", "tope"}`. `total` es cuántas hay con ese
    filtro, aunque `items` traiga solo las primeras `tope`.

    No manda el nombre del paciente: la pantalla no lo muestra, y viajaba.
    """
    ahora = ahora_utc()
    corte = ahora - timedelta(days=DIAS_PARA_RESTAURAR)
    q = (
        db.query(GlosaEliminadaRecord)
        .filter(GlosaEliminadaRecord.eliminado_en >= corte)
        .order_by(GlosaEliminadaRecord.eliminado_en.desc(), GlosaEliminadaRecord.id.desc())
    )
    texto = _para_buscar(" ".join(str(buscar or "").split())[:100])
    total = 0 if texto else q.count()
    regs = q.limit(TOPE_AL_BUSCAR if texto else TOPE_DE_LA_LISTA).all()
    nombres = _nombres_de(db, (r.eliminado_por for r in regs))

    filas: list[dict[str, Any]] = []
    llaves: list[Optional[Llave]] = []
    for r in regs:
        copia = _copia_de(r)
        nombre = nombres.get(str(r.eliminado_por or "").strip().lower(), "")
        if texto and texto not in _para_buscar(
            " ".join(
                str(parte or "")
                for parte in (
                    copia.get("factura"),
                    copia.get("eps"),
                    copia.get("codigo_glosa"),
                    r.motivo,
                    r.eliminado_por,
                    nombre,
                )
            )
        ):
            continue
        filas.append(_fila_de(r, copia, nombre, ahora))
        llaves.append(_llave_de(copia.get("factura"), copia.get("codigo_glosa"), copia.get("eps")))
    if texto:
        total = len(filas)
    filas, llaves = filas[:TOPE_DE_LA_LISTA], llaves[:TOPE_DE_LA_LISTA]
    ya_estan = _las_que_ya_estan(db, llaves)
    for fila, llave in zip(filas, llaves):
        fila["ya_hay_otra"] = ya_estan.get(llave, 0) if llave else 0
    return {"items": filas, "total": total, "tope": TOPE_DE_LA_LISTA}


def donde_esta(
    db: Session, *, glosa_id: Optional[int] = None, factura: str = "", exacta: bool = False
) -> list[dict[str, Any]]:
    """Las glosas de la papelera con ese número de glosa o de esa factura.

    12-11-2026 (PN-36): «Expediente» decía «no existe» de una glosa que estaba
    en la papelera. Devuelve los renglones de `listar`, lo más nuevo primero y
    sin repetir. Con `exacta` la factura tiene que ser esa; si no, basta con
    que la contenga. Solo lo que todavía se puede restaurar.
    """
    ahora = ahora_utc()
    corte = ahora - timedelta(days=DIAS_PARA_RESTAURAR)
    vigentes = db.query(GlosaEliminadaRecord).filter(GlosaEliminadaRecord.eliminado_en >= corte)
    encontrados: dict[int, dict[str, Any]] = {}
    buscada = _para_buscar(" ".join(str(factura or "").split()))
    if buscada:
        for fila in listar(db, buscar=buscada)["items"]:
            de_la_fila = _para_buscar(" ".join(str(fila.get("factura") or "").split()))
            if (de_la_fila == buscada) if exacta else (buscada in de_la_fila):
                encontrados[fila["id"]] = fila
    if glosa_id is not None:
        reg = (
            vigentes.filter(GlosaEliminadaRecord.glosa_id_original == glosa_id)
            .order_by(GlosaEliminadaRecord.eliminado_en.desc(), GlosaEliminadaRecord.id.desc())
            .first()
        )
        if reg is not None and reg.id not in encontrados:
            nombre = _nombres_de(db, [reg.eliminado_por]).get(
                str(reg.eliminado_por or "").strip().lower(), ""
            )
            encontrados[reg.id] = _fila_de(reg, _copia_de(reg), nombre, ahora)
    return sorted(
        encontrados.values(),
        key=lambda fila: (fila.get("eliminado_en") or "", fila["id"]),
        reverse=True,
    )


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
