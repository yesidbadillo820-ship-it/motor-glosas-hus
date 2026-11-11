"""El Tablero de la página de siempre, con la cuenta de Gestión.

11-11-2026, después de la prueba en vivo de «7 · Informes». El Tablero armaba
sus cifras en cinco sitios distintos, y en casi todos estaba mal:

- «Valor recuperado» y «Tasa de éxito» eran lo glosado menos lo aceptado: una
  glosa que llegó ayer y nadie ha contestado contaba como recuperada. Con una
  sola glosa levantada ($ 950 millones) decía $ 2.168 millones y 100 %;
- sumaba las duplicadas ocultas y las anuladas, y «DUPLICADA_OCULTA» salía
  como un estado más en la gráfica;
- las glosas «CL» caían en «OTROS», que por eso era la barra más larga, y la
  misma familia tenía cuatro nombres según el bloque;
- «Pendientes» contaba un solo estado (el primero que encontrara entre
  PENDIENTE y RESPONDIDA);
- el mes era el de la carga al motor y no el de la llegada de la glosa;
- la «analítica predictiva» daba consejos fijos («Priorizar gestor senior»,
  «Mantener flujo actual») sacados de esos mismos números.

Aquí no hay reglas nuevas. Todo sale de `informe_gestion`:

- qué glosas cuentan (`cuentan`: sin duplicadas ocultas ni anuladas);
- de qué período son (`del_periodo`: por la fecha de llegada);
- qué es «recuperado» (lo que la entidad levantó) y qué es «efectividad»
  (recuperado sobre recuperado más aceptado, en pesos; sin nada decidido no
  hay porcentaje);
- qué es «sin contestar» (`esta_sin_contestar`);
- cómo se llama cada familia (`nombre_de_la_familia`, del catálogo de la
  Res. 2284 de 2023) y cada entidad (el nombre con que el motor la muestra).

Lo que decide una persona no lo decide el Tablero: no trae recomendaciones.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db import GlosaRecord
from app.services import bandeja_glosas as bandeja
from app.services import informe_gestion as gestion

#: Cuántas entidades trae la gráfica «Glosas por entidad».
TOPE_ENTIDADES_GRAFICA = 12
#: Cuántos renglones traen las tablas de «Los últimos días».
TOPE_ENTIDADES_TABLA = 10
TOPE_CODIGOS_TABLA = 15
#: Cuántos renglones traen las tablas de «Plata recuperada».
TOPE_ENTIDADES_PLATA = 20
TOPE_CODIGOS_PLATA = 15
MESES_DE_LA_PLATA = 12

_DIAS = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")


class _Entidades:
    """El nombre con que el motor muestra cada entidad, resuelto una vez por
    cada una. La misma entidad escrita de dos maneras queda en un solo renglón."""

    def __init__(self) -> None:
        self._vistos: dict[tuple, str] = {}

    def __call__(self, eps: Any, tercero: Any, codigo: Any) -> str:
        llave = (eps, tercero, codigo)
        if llave not in self._vistos:
            nombre = (bandeja._entidad(gestion._Fila(*llave)) or "").strip()
            self._vistos[llave] = nombre or "Sin entidad"
        return self._vistos[llave]


def _suma(grupos: dict, clave: Any, base: dict, objetado: Any, aceptado: Any, recuperado: Any):
    g = grupos.get(clave)
    if g is None:
        g = grupos[clave] = {
            **base,
            "glosas": 0,
            "objetado": 0.0,
            "aceptado": 0.0,
            "recuperado": 0.0,
        }
    g["glosas"] += 1
    g["objetado"] += float(objetado or 0)
    g["aceptado"] += float(aceptado or 0)
    g["recuperado"] += float(recuperado or 0)
    return g


def _con_efectividad(grupos: list[dict]) -> list[dict]:
    for g in grupos:
        g["efectividad_pct"] = gestion._efectividad(g["recuperado"], g["aceptado"])
    return grupos


def cifras_del_mes(db: Session) -> dict:
    """Las tarjetas de arriba: el mes de todo el hospital, como en Gestión."""
    return gestion.cifras_del_mes_de_todo_el_hospital(db)


def reparto(db: Session) -> dict:
    """Todas las glosas por entidad, por estado y por familia, y cuántas
    faltan por contestar. Tres consultas que suman en la base."""
    entidad_de = _Entidades()

    por_entidad: dict[str, dict] = {}
    for eps, tercero, codigo, n, objetado, aceptado, recuperado in (
        db.query(
            GlosaRecord.eps,
            GlosaRecord.tercero_nombre,
            GlosaRecord.eps_codigo,
            func.count(GlosaRecord.id),
            func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
            func.coalesce(func.sum(GlosaRecord.valor_aceptado), 0),
            func.coalesce(func.sum(GlosaRecord.valor_recuperado), 0),
        )
        .filter(gestion.cuentan())
        .group_by(GlosaRecord.eps, GlosaRecord.tercero_nombre, GlosaRecord.eps_codigo)
    ):
        nombre = entidad_de(eps, tercero, codigo)
        e = por_entidad.setdefault(
            nombre, {"eps": nombre, "count": 0, "obj": 0.0, "acept": 0.0, "rec": 0.0}
        )
        e["count"] += int(n or 0)
        e["obj"] += float(objetado or 0)
        e["acept"] += float(aceptado or 0)
        e["rec"] += float(recuperado or 0)
    entidades = sorted(por_entidad.values(), key=lambda e: (-e["count"], e["eps"]))

    from app.services.mando_ejecutivo import nombre_del_estado

    por_estado: dict[str, dict] = {}
    sin_contestar = {"glosas": 0, "valor": 0.0}
    for estado, flujo, radicada, n, objetado in (
        db.query(
            GlosaRecord.estado,
            GlosaRecord.workflow_state,
            GlosaRecord.radicado_en.isnot(None),
            func.count(GlosaRecord.id),
            func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
        )
        .filter(gestion.cuentan())
        .group_by(
            GlosaRecord.estado, GlosaRecord.workflow_state, GlosaRecord.radicado_en.isnot(None)
        )
    ):
        crudo = (estado or "").strip().upper()
        e = por_estado.setdefault(
            crudo, {"estado": crudo, "nombre": nombre_del_estado(crudo), "count": 0, "obj": 0.0}
        )
        e["count"] += int(n or 0)
        e["obj"] += float(objetado or 0)
        if gestion.esta_sin_contestar(estado, flujo, True if radicada else None):
            sin_contestar["glosas"] += int(n or 0)
            sin_contestar["valor"] += float(objetado or 0)

    por_familia: dict[str, dict] = {}
    for codigo, n, objetado in (
        db.query(
            GlosaRecord.codigo_glosa,
            func.count(GlosaRecord.id),
            func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
        )
        .filter(gestion.cuentan())
        .group_by(GlosaRecord.codigo_glosa)
    ):
        familia = gestion._familia(codigo) or ""
        f = por_familia.setdefault(
            familia,
            {
                "tipo": familia,
                "nombre": gestion.nombre_de_la_familia(familia),
                "count": 0,
                "obj": 0.0,
            },
        )
        f["count"] += int(n or 0)
        f["obj"] += float(objetado or 0)

    return {
        "by_eps": entidades[:TOPE_ENTIDADES_GRAFICA],
        "total_entidades": len(entidades),
        "by_estado": sorted(por_estado.values(), key=lambda e: (-e["count"], e["nombre"])),
        "by_tipo": sorted(por_familia.values(), key=lambda f: (-f["count"], f["nombre"])),
        "sin_contestar": sin_contestar,
    }


def por_mes(db: Session, meses: int = 6) -> list[dict]:
    """Lo glosado, lo recuperado y lo aceptado de cada mes de llegada. Las
    llaves `count` y `objetado` son las que ya usaba la gráfica."""
    return [
        {
            "mes": m["mes"],
            "etiqueta": m["etiqueta"],
            "count": m["glosas"],
            "objetado": m["glosado"],
            "aceptado": m["aceptado"],
            "recuperado": m["recuperado"],
        }
        for m in gestion.por_mes(db, None, meses=meses)
    ]


def ultimos_dias(db: Session, ventana_dias: int = 180) -> dict:
    """Lo que pasó con las glosas que llegaron en los últimos `ventana_dias`:
    por entidad, por código, por familia y por día de la semana.

    Antes se llamaba «analítica predictiva». No predice: cuenta lo que ya
    pasó. Y ya no aconseja."""
    ventana_dias = max(7, min(int(ventana_dias or 180), 730))
    hasta = gestion.mes_de_colombia()[1]
    desde = hasta - timedelta(days=ventana_dias)
    entidad_de = _Entidades()
    total = {"glosas": 0, "objetado": 0.0, "aceptado": 0.0, "recuperado": 0.0}
    entidades: dict[str, dict] = {}
    codigos: dict[str, dict] = {}
    familias: dict[str, dict] = {}
    por_dia = [0] * 7

    for f in (
        db.query(GlosaRecord)
        .filter(gestion.cuentan(), gestion.del_periodo(desde, hasta))
        .with_entities(
            GlosaRecord.eps,
            GlosaRecord.tercero_nombre,
            GlosaRecord.eps_codigo,
            GlosaRecord.codigo_glosa,
            GlosaRecord.valor_objetado,
            GlosaRecord.valor_aceptado,
            GlosaRecord.valor_recuperado,
            GlosaRecord.fecha_recepcion,
            GlosaRecord.creado_en,
        )
        .order_by(None)
    ):
        plata = (f.valor_objetado, f.valor_aceptado, f.valor_recuperado)
        total["glosas"] += 1
        total["objetado"] += float(f.valor_objetado or 0)
        total["aceptado"] += float(f.valor_aceptado or 0)
        total["recuperado"] += float(f.valor_recuperado or 0)
        nombre = entidad_de(f.eps, f.tercero_nombre, f.eps_codigo)
        _suma(entidades, nombre, {"eps": nombre}, *plata)
        codigo = (f.codigo_glosa or "").strip().upper()
        if codigo:
            _suma(codigos, codigo, {"codigo": codigo}, *plata)
        familia = gestion._familia(codigo) or ""
        _suma(
            familias,
            familia,
            {"tipo": familia, "nombre": gestion.nombre_de_la_familia(familia)},
            *plata,
        )
        dia = gestion._dia_de_llegada(f.fecha_recepcion, f.creado_en)
        if dia is not None:
            por_dia[dia.weekday()] += 1

    return {
        "ventana_dias": ventana_dias,
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "totales": {
            **total,
            "efectividad_pct": gestion._efectividad(total["recuperado"], total["aceptado"]),
        },
        "top_eps": _con_efectividad(
            sorted(entidades.values(), key=lambda e: (-e["objetado"], e["eps"]))[
                :TOPE_ENTIDADES_TABLA
            ]
        ),
        "total_entidades": len(entidades),
        "por_codigo": _con_efectividad(
            sorted(codigos.values(), key=lambda c: (-c["glosas"], c["codigo"]))[:TOPE_CODIGOS_TABLA]
        ),
        "total_codigos": len(codigos),
        "por_tipo": _con_efectividad(
            sorted(familias.values(), key=lambda t: (-t["objetado"], t["nombre"]))
        ),
        "por_dia_semana": {"labels": list(_DIAS), "counts": por_dia},
    }


def plata_recuperada(
    db: Session, desde: Optional[date] = None, hasta: Optional[date] = None
) -> dict:
    """«Plata recuperada»: cuánto se glosó, cuánto levantaron las entidades y
    cuánto aceptó el hospital; por entidad, por código y por mes de llegada.
    Sin fechas, de todas las glosas."""
    volteadas = bool(desde and hasta and hasta < desde)
    if volteadas:
        desde, hasta = hasta, desde
    q = db.query(GlosaRecord).filter(gestion.cuentan())
    if desde or hasta:
        q = q.filter(gestion.del_periodo(desde, hasta))
    entidad_de = _Entidades()
    t = {
        "n_glosas": 0,
        "n_levantadas": 0,
        "n_ratificadas": 0,
        "n_sin_contestar": 0,
        "valor_objetado": 0.0,
        "valor_aceptado": 0.0,
        "valor_recuperado": 0.0,
    }
    entidades: dict[str, dict] = {}
    codigos: dict[str, dict] = {}
    meses: dict[tuple, dict] = {}

    for f in q.with_entities(
        GlosaRecord.eps,
        GlosaRecord.tercero_nombre,
        GlosaRecord.eps_codigo,
        GlosaRecord.codigo_glosa,
        GlosaRecord.estado,
        GlosaRecord.workflow_state,
        GlosaRecord.radicado_en,
        GlosaRecord.valor_objetado,
        GlosaRecord.valor_aceptado,
        GlosaRecord.valor_recuperado,
        GlosaRecord.fecha_recepcion,
        GlosaRecord.creado_en,
    ).order_by(None):
        objetado = float(f.valor_objetado or 0)
        aceptado = float(f.valor_aceptado or 0)
        recuperado = float(f.valor_recuperado or 0)
        estado = (f.estado or "").strip().upper()
        levantada = estado == "LEVANTADA"
        t["n_glosas"] += 1
        t["n_levantadas"] += int(levantada)
        t["n_ratificadas"] += int(estado == "RATIFICADA")
        t["n_sin_contestar"] += int(
            gestion.esta_sin_contestar(f.estado, f.workflow_state, f.radicado_en)
        )
        t["valor_objetado"] += objetado
        t["valor_aceptado"] += aceptado
        t["valor_recuperado"] += recuperado

        nombre = entidad_de(f.eps, f.tercero_nombre, f.eps_codigo)
        e = entidades.setdefault(
            nombre,
            {
                "eps": nombre,
                "n_glosas": 0,
                "valor_objetado": 0.0,
                "valor_aceptado": 0.0,
                "valor_recuperado": 0.0,
                "n_levantadas": 0,
            },
        )
        e["n_glosas"] += 1
        e["valor_objetado"] += objetado
        e["valor_aceptado"] += aceptado
        e["valor_recuperado"] += recuperado
        e["n_levantadas"] += int(levantada)

        codigo = (f.codigo_glosa or "").strip().upper() or "Sin código"
        c = codigos.setdefault(
            codigo,
            {"codigo_glosa": codigo, "n_glosas": 0, "valor_objetado": 0.0, "valor_recuperado": 0.0},
        )
        c["n_glosas"] += 1
        c["valor_objetado"] += objetado
        c["valor_recuperado"] += recuperado

        dia = gestion._dia_de_llegada(f.fecha_recepcion, f.creado_en)
        if dia is not None:
            m = meses.setdefault(
                (dia.year, dia.month),
                {
                    "mes": f"{dia.year:04d}-{dia.month:02d}",
                    "etiqueta": f"{gestion._MESES[dia.month - 1]} {dia.year}",
                    "n_glosas": 0,
                    "valor_objetado": 0.0,
                    "valor_recuperado": 0.0,
                },
            )
            m["n_glosas"] += 1
            m["valor_objetado"] += objetado
            m["valor_recuperado"] += recuperado

    t["efectividad_pct"] = gestion._efectividad(t["valor_recuperado"], t["valor_aceptado"])
    return {
        "desde": desde.isoformat() if desde else None,
        "hasta": hasta.isoformat() if hasta else None,
        "fechas_volteadas": volteadas,
        "totales": t,
        "por_eps": sorted(entidades.values(), key=lambda e: (-e["valor_recuperado"], e["eps"]))[
            :TOPE_ENTIDADES_PLATA
        ],
        "total_entidades": len(entidades),
        "por_codigo": sorted(
            codigos.values(), key=lambda c: (-c["valor_recuperado"], c["codigo_glosa"])
        )[:TOPE_CODIGOS_PLATA],
        "total_codigos": len(codigos),
        "por_mes": [meses[k] for k in sorted(meses)][-MESES_DE_LA_PLATA:],
    }
