"""Qué facturas le tocan a cada gestor en «Radicar respuestas a glosas» (20-11-2026, PN-65).

POR QUÉ EXISTE. Yesid, con capturas de un gestor: al entrar a «Radicar respuestas
a glosas» salían las 1.129 respondidas sin radicar de todo el hospital. Pidió:
«La información que se cargue mediante el Excel de asignaciones debe ser la fuente
de referencia para determinar qué facturas le corresponden a cada gestor» y «La
asignación no debe hacerse simplemente mostrando las facturas de una EPS o
entidad».

LA FUENTE. El Excel de asignaciones es el libro de recepción que sube coordinación
(«Importar recepción»): su columna GESTOR (hoja INICIAL) o RESPONSABLE (hoja
RATIFICADA). Al importarlo, `recepcion_service` guarda el nombre tal cual en
`gestor_nombre` y, si lo reconoce sin dudas, el correo del usuario en
`auditor_email` (`resolver_gestor_a_email`: si dos usuarios se parecen, no asigna a
ninguno y lo reporta). No se inventa ningún campo ni columna.

LA REGLA (estricta: no adivina):
  - la glosa es del gestor si su `auditor_email` es el correo del gestor;
  - o, si la glosa no tiene correo, si su `gestor_nombre` es exactamente el nombre
    del gestor (sin mayúsculas ni espacios de más).
  Nunca por la entidad, ni por parecido de nombre, ni por equipo. Lo que no
  tiene dueño claro no lo ve ningún gestor: lo ve coordinación, que lo asigna.
  El nombre se compara en Python (`nombres_tal_como_estan`), con tildes y eñes:
  el lower() de SQLite no pasa «MARÍA» a «maría».

LA MISMA REGLA, CON EL EQUIPO. Desde PN-70 (Yesid, 20-11-2026, a P-237:
«Estricta, con el equipo»), «Mis glosas», «Mi día» y la Bandeja usan esta regla
con los correos y los nombres de todo el equipo del usuario
(`GlosaRepository._condiciones_de_gestor`, que llama a `condicion_de`).

QUIÉN VE TODO. Coordinación, administración y consulta, como antes (PN-65).
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import and_, false, func, or_, true

from app.models.db import (
    ROL_AUDITOR,
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    ROL_VIEWER,
    GlosaRecord,
)

#: Lo que dice el motor cuando el gestor pide algo de una factura que no es suya.
NO_ES_SUYA = "Esa factura no está asignada a usted: la ve y la trabaja su gestor o coordinación."


def ve_todo(usuario: Any) -> bool:
    """Coordinación, administración y consulta ven todas las facturas."""
    return (getattr(usuario, "rol", "") or "") in (ROL_SUPER_ADMIN, ROL_COORDINADOR, ROL_VIEWER)


def es_gestor(usuario: Any) -> bool:
    return (getattr(usuario, "rol", "") or "") == ROL_AUDITOR


def _correo(usuario: Any) -> str:
    return (getattr(usuario, "email", "") or "").strip().lower()


def _nombre(usuario: Any) -> str:
    return " ".join((getattr(usuario, "nombre", "") or "").split()).lower()


def _normal(texto: Optional[str]) -> str:
    """Sin mayúsculas y con un solo espacio entre palabras, como en `es_suya`."""
    return " ".join((texto or "").split()).lower()


def _sin_correo():
    return func.coalesce(func.trim(GlosaRecord.auditor_email), "") == ""


def nombres_tal_como_estan(db: Any, nombres: Iterable[Optional[str]]) -> list[str]:
    """Los `gestor_nombre` de las glosas sin correo, tal como están guardados, que
    sin mayúsculas y con un solo espacio son alguno de `nombres`.

    El libro de recepción guarda el GESTOR tal cual viene en el Excel: «Ana  Perez»
    (dos espacios) es «Ana Perez». Se compara en Python, como en `es_suya`, y no
    con el lower() de la base: SQLite solo pasa a minúscula las letras sin tilde
    («MARÍA GÓMEZ» → «marÍa gÓmez»), y la regla no reconocía ni el nombre idéntico
    de un gestor con tilde o eñe (comprobado el 20-11-2026, al llevarla a «Las
    mías»). Una consulta: los nombres distintos de las glosas sin correo."""
    buscados = {_normal(n) for n in nombres} - {""}
    if not buscados:
        return []
    filas = (
        db.query(GlosaRecord.gestor_nombre)
        .filter(GlosaRecord.gestor_nombre.isnot(None), _sin_correo())
        .distinct()
    )
    return sorted({n for (n,) in filas if _normal(n) in buscados})


def condicion_de(db: Any, correos: Iterable[Optional[str]], nombres: Iterable[Optional[str]]):
    """La regla como condición de la consulta, para unos correos y unos nombres: el
    correo asignado es uno de esos; o la glosa no tiene correo y su gestor es,
    exacto, uno de esos nombres. Sin correos ni nombres, ninguna glosa."""
    G = GlosaRecord
    condiciones = []
    correos = sorted({(c or "").strip().lower() for c in correos} - {""})
    if correos:
        condiciones.append(func.lower(func.trim(G.auditor_email)).in_(correos))
    tal_cual = nombres_tal_como_estan(db, nombres)
    if tal_cual:
        condiciones.append(and_(_sin_correo(), G.gestor_nombre.in_(tal_cual)))
    return or_(*condiciones) if condiciones else false()


def condicion_del_gestor(usuario: Any, db: Any):
    """La regla como condición de la consulta sobre `GlosaRecord`."""
    if ve_todo(usuario):
        return true()
    if not es_gestor(usuario):
        return false()
    return condicion_de(db, [_correo(usuario)], [_nombre(usuario)])


def filtrar(query, usuario: Any):
    """La consulta (sobre `GlosaRecord`, o unida a ella) con lo que el usuario ve."""
    if ve_todo(usuario):
        return query
    return query.filter(condicion_del_gestor(usuario, query.session))


def es_suya(usuario: Any, glosa: Any) -> bool:
    """La misma regla, para una glosa ya leída."""
    if ve_todo(usuario):
        return True
    if not es_gestor(usuario) or glosa is None:
        return False
    correo_glosa = (getattr(glosa, "auditor_email", "") or "").strip().lower()
    if correo_glosa:
        return correo_glosa == _correo(usuario)
    nombre_glosa = " ".join((getattr(glosa, "gestor_nombre", "") or "").split()).lower()
    return bool(nombre_glosa) and nombre_glosa == _nombre(usuario)


def ids_suyos(db: Any, usuario: Any, glosa_ids: Iterable[int]) -> set[int]:
    """De esas glosas, las que el usuario puede tocar. Una consulta por bloque."""
    ids = sorted({int(i) for i in glosa_ids})
    if ve_todo(usuario):
        return set(ids)
    suyas: set[int] = set()
    de_el = condicion_del_gestor(usuario, db)  # una vez, no por bloque
    for i in range(0, len(ids), 500):
        bloque = ids[i : i + 500]
        q = db.query(GlosaRecord.id).filter(GlosaRecord.id.in_(bloque), de_el)
        suyas |= {r[0] for r in q.all()}
    return suyas


def facturas_suyas(db: Any, usuario: Any, facturas: Iterable[str]) -> tuple[set[str], set[str]]:
    """De esas facturas (como vengan escritas), cuáles tienen al menos una glosa del
    usuario y cuáles no. Se compara la factura completa (HUS0000548170 = HUS548170)."""
    from app.services.envios_factura import factura_canonica

    pedidas = {f: factura_canonica(str(f or "")) for f in facturas if str(f or "").strip()}
    if ve_todo(usuario):
        return set(pedidas), set()
    canonicas = {c for c in pedidas.values() if c}
    # El número sin «HUS» ni ceros: el LIKE trae de más y la comparación de la
    # factura completa (abajo) deja solo las que son.
    numeros = sorted({n for n in (c.lstrip("HUS").lstrip("0") for c in canonicas) if n})
    tiene: set[str] = set()
    de_el = condicion_del_gestor(usuario, db)  # una vez, no por bloque
    for i in range(0, len(numeros), 200):
        bloque = numeros[i : i + 200]
        q = db.query(GlosaRecord.factura).filter(
            or_(*[GlosaRecord.factura.like(f"%{n}%") for n in bloque]), de_el
        )
        for (f,) in q.all():
            c = factura_canonica(str(f or ""))
            if c in canonicas:
                tiene.add(c)
    suyas = {f for f, c in pedidas.items() if c in tiene}
    return suyas, set(pedidas) - suyas


#: Lo que ve el gestor de un trabajo de robot o de un lote que pidió otra persona.
LO_PIDIO_OTRA_PERSONA = (
    "Lo pidió otra persona: el detalle (facturas, avance y errores) lo ven coordinación "
    "y quien lo pidió."
)


def es_de_quien_lo_pidio(usuario: Any, pedido_por: Optional[str]) -> bool:
    """¿Puede el usuario ver el detalle de un trabajo de robot o de un lote?

    Coordinación, administración y consulta, siempre (como antes). El gestor, solo
    lo que pidió él: el registro de un robot nombra las facturas que tocó, y las de
    otro gestor no son suyas (PN-65)."""
    if ve_todo(usuario):
        return True
    correo = _correo(usuario)
    return bool(correo) and (pedido_por or "").strip().lower() == correo


class FacturasAjenas(ValueError):
    """El gestor subió un Excel con facturas que no le asignaron."""

    def __init__(self, ajenas: Iterable[str]):
        self.ajenas = sorted(ajenas)
        muestra = ", ".join(self.ajenas[:15])
        resto = len(self.ajenas) - 15
        if resto > 0:
            muestra += f" y {resto} más"
        super().__init__(
            f"Este Excel trae {len(self.ajenas)} factura(s) que no están asignadas a usted: "
            f"{muestra}. Quítelas del Excel (las sube su gestor o coordinación) o pídale a "
            "coordinación que se las asigne en el libro de recepción. No se subió nada."
        )


# ── La validación del Excel de asignaciones (el libro de recepción) ─────────


def validar_asignaciones(filas: list[dict], indice_usuarios: list[dict]) -> dict:
    """Lo que el libro de recepción dice de las asignaciones, antes o después de
    importarlo. No asigna nada: cuenta y explica.

    `filas`: [{"fila": n, "factura": "...", "gestor": "...", "entidad": "..."}].
    Devuelve los problemas por tipo, cada uno con sus filas, para que coordinación
    los corrija en el Excel y no queden asignaciones silenciosamente equivocadas.
    """
    from app.services.envios_factura import factura_canonica
    from app.services.recepcion_service import resolver_gestor_a_email

    sin_factura: list[int] = []
    sin_gestor: list[dict] = []
    gestor_sin_usuario: dict[str, list[int]] = {}
    gestor_ambiguo: dict[str, list[int]] = {}
    asignadas: dict[str, set[str]] = {}
    filas_por_factura: dict[str, list[int]] = {}
    cache: dict[str, tuple[Optional[str], str]] = {}
    for f in filas:
        n = f.get("fila")
        factura = factura_canonica(str(f.get("factura") or ""))
        if not factura:
            sin_factura.append(n)
            continue
        filas_por_factura.setdefault(factura, []).append(n)
        gestor = " ".join(str(f.get("gestor") or "").split())
        if not gestor or gestor.upper() == "SIN ASIGNAR":
            sin_gestor.append({"fila": n, "factura": factura})
            continue
        clave = gestor.upper()
        if clave not in cache:
            cache[clave] = resolver_gestor_a_email(gestor, indice_usuarios)
        correo, motivo = cache[clave]
        if correo:
            asignadas.setdefault(factura, set()).add(correo)
        elif motivo == "ambiguo":
            gestor_ambiguo.setdefault(gestor, []).append(n)
        else:
            gestor_sin_usuario.setdefault(gestor, []).append(n)
    varios_gestores = {
        factura: {"gestores": sorted(correos), "filas": filas_por_factura[factura]}
        for factura, correos in asignadas.items()
        if len(correos) > 1
    }
    return {
        "filas": len(filas),
        "facturas_asignadas": sum(1 for c in asignadas.values() if len(c) == 1),
        "sin_factura": sin_factura,
        "sin_gestor": sin_gestor,
        "gestor_sin_usuario": gestor_sin_usuario,
        "gestor_ambiguo": gestor_ambiguo,
        "factura_con_varios_gestores": varios_gestores,
        "hay_problemas": bool(
            sin_factura or sin_gestor or gestor_sin_usuario or gestor_ambiguo or varios_gestores
        ),
    }
