"""Radicar facturas, paso 3: Radicar (04-11-2026, RF-10; lo propuso Claude, RF-12).

Yesid, 04-11-2026 (RF-10): «El radicador a mano por ahora, que el motor arme la
lista». El paso 2 deja una carpeta por factura LISTA; aquí el radicador ve,
por entidad:
- por dónde se radica la factura: el bloque «radicación» de la ficha de
  entidades (`radicacion_entidades.canal_de_radicacion`), sin usuario ni clave;
- los paquetes ya armados, con lo que hay que revisar;
- y marca los que ya subió: la fecha, el número de radicado o comprobante del
  portal y una nota.

La marca es la palabra del radicador, no la del hospital: no reemplaza al DGH
ni a la carpeta de la entidad en Y: (RF-07). Por eso una factura marcada sale
«RADICADA SEGÚN EL RADICADOR» hasta que el informe de Y: la vea radicada por
una de sus tres razones (la fecha del DGH, la carpeta de la entidad o el «OK»
del envío); entonces sale «RADICADA Y CONFIRMADA».

Reglas:
- solo se marca una factura con paquete armado de esa entidad;
- la fecha no puede ser de mañana, ni de antes de la factura;
- una factura con marca no se vuelve a marcar: primero se quita la marca;
- quitar no borra: queda quién, cuándo y por qué.

Nada se envía: ni a la entidad ni por correo (RF-10).

17-11-2026: los pilotos (una factura falsa por entidad, `HUS99…`) salen entre
los paquetes armados de su entidad, marcados como `piloto`. Sirven para medir
este paso sin tocar una factura de verdad.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from sqlalchemy.exc import IntegrityError

from app.models.db import RadicacionFacturaMarcaRecord as Marca
from app.services import armar_paquete as ap
from app.services import radicacion_entidades
from app.services import radicar_facturas as rf
from app.services.informe_radicacion_y import clave_factura

logger = logging.getLogger("motor_glosas.radicar_marcas")

POR_RADICAR = "POR RADICAR"
MARCADA = "RADICADA SEGÚN EL RADICADOR"
CONFIRMADA = "RADICADA Y CONFIRMADA"
SOLO_INFORME = "RADICADA SEGÚN EL INFORME"

#: Lo que se marca de una vez.
TOPE_POR_MARCA = 500
#: Las filas que salen en la pantalla.
TOPE_FILAS = 3000
_PRIMERA_FECHA = date(2020, 1, 1)
_ORDEN = {POR_RADICAR: 0, MARCADA: 1, SOLO_INFORME: 2, CONFIRMADA: 3}


class MarcaInvalida(ValueError):
    """Lo que pidió el radicador no se puede marcar (se le dice por qué)."""


def _a_fecha(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def carpeta_de(entidad: str, base: Optional[Path] = None) -> Path:
    """La carpeta de los paquetes de esa entidad (la misma del paso 2)."""
    return (base or ap.carpeta_paquetes()) / ap.sanitizar(entidad)


def paquetes_armados(
    entidad: str, base: Optional[Path] = None, alias: Optional[dict] = None
) -> list[dict]:
    """Los paquetes que el paso 2 dejó armados para esa entidad, uno por factura:
    si una factura se armó dos veces (en dos días), el más nuevo.

    Los lee `armar_paquete.paquetes_armados`: lo anotado de cada paquete, esté en
    `_MOTOR_NO_SUBIR` o, en los armados hasta el 10-11-2026, en el `_ARMADO.json`
    de adentro de la carpeta. `alias`: los nombres viejos de la entidad, para
    encontrar lo que se armó en la carpeta de otro nombre.

    17-11-2026: la factura falsa del piloto de la entidad sale aquí, con
    `piloto`. Se puede marcar, para medir el paso («nos servirá para medir bien
    el flujo», RF-04), pero no se sube a ninguna entidad. La carpeta `PILOTO`
    de antes de ese día se sigue sin leer."""
    return ap.paquetes_armados(entidad, base, alias)


def _en_trozos(xs: list[str], n: int = 500) -> Iterable[list[str]]:
    for i in range(0, len(xs), n):
        yield xs[i : i + n]


def marcas_vivas(db, claves: Iterable[str]) -> dict[str, Marca]:
    """La marca sin quitar de cada factura, por clave. Una consulta por cada
    500 facturas, no una por factura."""
    salida: dict[str, Marca] = {}
    for trozo in _en_trozos(sorted(set(claves))):
        for m in (
            db.query(Marca)
            .filter(Marca.clave.in_(trozo), Marca.quitada_en.is_(None))
            .order_by(Marca.id)
            .all()
        ):
            salida[m.clave] = m
    return salida


def claves_vivas(db) -> set[str]:
    """Las claves de todas las facturas con una marca sin quitar (17-11-2026).

    Para «Radicación y plazos»: con esto dice cuántas de las que el informe
    todavía tiene sin radicar ya las marcó el radicador. Solo trae la clave."""
    return {c for (c,) in db.query(Marca.clave).filter(Marca.quitada_en.is_(None)).distinct() if c}


def en_claro(m: Marca) -> dict:
    """Lo de una marca que se le muestra a quien mira la factura en otra
    pantalla: cuándo, con qué número y quién la marcó."""
    return {
        "fecha_radicacion": m.fecha_radicacion.isoformat() if m.fecha_radicacion else None,
        "radicado": m.radicado or "",
        "marcada_por": m.marcada_por or "",
    }


def trabajo(
    db, contenido: Optional[dict], entidad: str = "", base: Optional[Path] = None
) -> dict[str, dict]:
    """Lo que ya se trabajó de las facturas que el informe tiene por radicar
    (10-11-2026, lo que no cuadra 1): por la clave de la factura, la fecha de su
    paquete armado y su marca de radicada, si las tiene.

    Con esto el paso 1 deja de mostrar como «LISTA» lo que ya se armó o ya se
    marcó, y el paso 2 no lo arma otra vez. De los paquetes solo se miran los
    nombres de las carpetas, y las marcas se traen de a 500: sirve con miles de
    facturas. `entidad` vacía: las de todas las entidades."""
    if not contenido:
        return {}
    alias = contenido.get("alias") or {}
    entidad = rf.nombre_unico(entidad, contenido) if (entidad or "").strip() else ""
    suya = rf._clave(entidad) if entidad else ""
    claves: set[str] = set()
    entidades: dict[str, str] = {}
    for f in contenido.get("filas", []):
        e = str(f.get("entidad") or "")
        if suya and rf._clave(e) != suya:
            continue
        entidades.setdefault(rf._clave(e), e)
        clave = clave_factura(f.get("factura"))
        if clave:
            claves.add(clave)
    salida: dict[str, dict] = {}
    paquetes = ap.Paquetes(base, alias)  # la carpeta de los paquetes se lista una sola vez
    for e in entidades.values():
        for clave, fecha in paquetes.armadas(e).items():
            if clave in claves:
                salida.setdefault(clave, {})["armado"] = fecha
    for clave, m in marcas_vivas(db, claves).items():
        salida.setdefault(clave, {})["marca"] = {
            "fecha": m.fecha_radicacion.isoformat() if m.fecha_radicacion else None,
            "radicado": m.radicado or "",
        }
    return salida


def marcadas(db, contenido: Optional[dict], entidad: str, mes: str) -> set[str]:
    """Las claves de las facturas de esa entidad y ese mes que el radicador ya
    marcó radicadas: el paso 2 no las arma."""
    if not contenido:
        return set()
    suya = rf._clave(rf.nombre_unico(entidad, contenido))
    claves = {
        clave_factura(f.get("factura"))
        for f in contenido.get("filas", [])
        if rf._clave(str(f.get("entidad") or "")) == suya and f.get("mes") == mes
    }
    return set(marcas_vivas(db, (c for c in claves if c)))


def _marca_dict(m: Marca) -> dict:
    return {
        "id": m.id,
        "fecha_radicacion": m.fecha_radicacion.isoformat() if m.fecha_radicacion else None,
        "radicado": m.radicado or "",
        "observacion": m.observacion or "",
        "marcada_por": m.marcada_por or "",
        "marcada_en": m.marcada_en.isoformat(timespec="seconds") if m.marcada_en else None,
    }


def _informe(contenido: Optional[dict], clave: str, por_radicar: set[str]) -> dict:
    """Lo que dice el último informe de Y: de esa factura."""
    if not contenido:
        return {"estado": "SIN INFORME", "por_que": "", "f_radicacion": None}
    radicada = (contenido.get("radicadas") or {}).get(clave)
    if radicada:
        return {
            "estado": "RADICADA",
            "por_que": radicada.get("por_que", ""),
            "f_radicacion": radicada.get("f_radicacion"),
        }
    if clave in por_radicar:
        return {"estado": POR_RADICAR, "por_que": "", "f_radicacion": None}
    return {"estado": "SIN DATO", "por_que": "", "f_radicacion": None}


def vista(
    db,
    entidad: str,
    contenido: Optional[dict] = None,
    base: Optional[Path] = None,
) -> dict:
    """El paso 3 de una entidad: su canal de radicación, sus paquetes armados y
    lo que ya se marcó como radicado. `contenido`: el informe guardado (sin
    darlo, el último; `{}`, ninguno)."""
    if contenido is None:
        contenido = rf.leer()
    alias = (contenido or {}).get("alias") or {}
    entidad = rf.nombre_unico(entidad, contenido)
    carpetas = ap.Paquetes(base, alias)
    paquetes = carpetas.paquetes_armados(entidad)
    lista = carpetas.lista_de(entidad) if paquetes else None
    # Donde están de verdad: la del nombre de hoy o, si solo hay esa, la del viejo.
    suyas = carpetas.carpetas_de(entidad)
    marcas = marcas_vivas(db, (p["clave"] for p in paquetes)) if paquetes else {}
    por_radicar = {clave_factura(f.get("factura")) for f in (contenido or {}).get("filas", [])}
    filas = []
    for p in paquetes:
        m = marcas.get(p["clave"])
        inf = _informe(contenido, p["clave"], por_radicar)
        if inf["estado"] == "RADICADA":
            situacion = CONFIRMADA if m else SOLO_INFORME
        else:
            situacion = MARCADA if m else POR_RADICAR
        filas.append(
            {k: v for k, v in p.items() if k != "clave"}
            | {"situacion": situacion, "marca": _marca_dict(m) if m else None, "informe": inf}
        )
    filas.sort(key=lambda f: (_ORDEN[f["situacion"]], f["factura"]))
    cuenta = {s: sum(1 for f in filas if f["situacion"] == s) for s in _ORDEN}
    sin_marca = [f for f in filas if f["situacion"] == POR_RADICAR]
    return {
        "entidad": entidad,
        "carpeta": (
            str(suyas[0] if suyas else carpeta_de(entidad, base)) if (entidad or "").strip() else ""
        ),
        "canal": radicacion_entidades.canal_de_radicacion(entidad),
        "hay_informe": bool(contenido),
        "informe_generado_en": (contenido or {}).get("generado_en"),
        # Un informe anterior a este paso no guardaba las radicadas: no confirma nada.
        "informe_confirma": bool(contenido and "radicadas" in contenido),
        "informe_dias": rf.dias_del_informe(contenido),
        # La lista para el radicador más nueva de esta entidad (se baja de su carpeta).
        "lista": {"nombre": lista.name, "fecha": lista.parent.name} if lista else None,
        "totales": {
            "paquetes": len(filas),
            # Las facturas falsas de los pilotos (17-11-2026): van contadas en
            # las demás cifras, y la pantalla dice cuántas son.
            "pilotos": sum(1 for f in filas if f.get("piloto")),
            "por_radicar": cuenta[POR_RADICAR],
            "marcadas": cuenta[MARCADA],
            "confirmadas": cuenta[CONFIRMADA],
            "solo_informe": cuenta[SOLO_INFORME],
            "valor_por_radicar": float(sum(f.get("valor") or 0 for f in sin_marca)),
        },
        "filas": filas[:TOPE_FILAS],
        "recortadas": max(0, len(filas) - TOPE_FILAS),
    }


def marcar(
    db,
    entidad: str,
    facturas: list[str],
    fecha_radicacion: date,
    radicado: str = "",
    observacion: str = "",
    quien: str = "",
    hoy: Optional[date] = None,
    base: Optional[Path] = None,
    contenido: Optional[dict] = None,
) -> dict:
    """Marca como radicadas las facturas elegidas. Devuelve cuáles se marcaron,
    cuáles ya tenían marca y cuáles no se pudieron marcar, con el porqué."""
    hoy = hoy or rf.hoy()
    if contenido is None:
        contenido = rf.leer()
    if not (entidad or "").strip():
        raise MarcaInvalida("Escoja la entidad en el paso 1.")
    if not facturas:
        raise MarcaInvalida("Escoja al menos una factura.")
    if len(facturas) > TOPE_POR_MARCA:
        raise MarcaInvalida(f"Se marcan máximo {TOPE_POR_MARCA} facturas de una vez.")
    if fecha_radicacion > hoy:
        raise MarcaInvalida(
            f"La fecha de radicación ({fecha_radicacion:%d/%m/%Y}) es de después de hoy."
        )
    if fecha_radicacion < _PRIMERA_FECHA:
        raise MarcaInvalida(f"La fecha de radicación ({fecha_radicacion:%d/%m/%Y}) no es válida.")
    alias = (contenido or {}).get("alias") or {}
    entidad = rf.nombre_unico(entidad, contenido)
    armados = {p["clave"]: p for p in paquetes_armados(entidad, base, alias)}
    pedidas: dict[str, str] = {}
    rechazadas: list[dict] = []
    for f in facturas:
        clave = clave_factura(f)
        if not clave:
            rechazadas.append({"factura": str(f), "motivo": "no es un número de factura"})
        elif clave not in pedidas:
            pedidas[clave] = str(f).strip()
    vivas = marcas_vivas(db, pedidas)
    marcadas: list[str] = []
    ya_estaban: list[dict] = []
    for clave, pedida in pedidas.items():
        p = armados.get(clave)
        if p is None:
            rechazadas.append(
                {
                    "factura": pedida,
                    "motivo": f"no tiene paquete armado de {entidad}: ármelo en el paso 2",
                }
            )
            continue
        if clave in vivas:
            m = vivas[clave]
            ya_estaban.append(
                {
                    "factura": p["factura"],
                    "motivo": f"ya estaba marcada radicada el {m.fecha_radicacion:%d/%m/%Y}"
                    + (f" por {m.marcada_por}" if m.marcada_por else ""),
                }
            )
            continue
        f_factura = _a_fecha(p.get("f_factura"))
        if f_factura and fecha_radicacion < f_factura:
            rechazadas.append(
                {
                    "factura": p["factura"],
                    "motivo": f"la fecha de radicación es de antes de la factura "
                    f"({f_factura:%d/%m/%Y})",
                }
            )
            continue
        db.add(
            Marca(
                factura=p["factura"],
                clave=clave,
                entidad=entidad.strip()[:300],
                # Donde está de verdad: puede ser la carpeta del nombre viejo de la entidad.
                paquete=f"{p.get('carpeta_entidad') or ap.sanitizar(entidad)}\\{p['paquete']}"[
                    :300
                ],
                fecha_radicacion=fecha_radicacion,
                radicado=(radicado or "").strip()[:120] or None,
                observacion=(observacion or "").strip()[:500] or None,
                marcada_por=(quien or "")[:200] or None,
            )
        )
        marcadas.append(p["factura"])
    if marcadas:
        try:
            db.commit()
        except IntegrityError as e:
            db.rollback()
            raise MarcaInvalida(
                "Alguien más marcó alguna de estas facturas al mismo tiempo: no se marcó "
                "ninguna. Vuelva a cargar el paso 3 y revise."
            ) from e
        logger.info(
            "[RADICAR] %s marcó %d facturas de %s como radicadas el %s",
            quien,
            len(marcadas),
            entidad,
            fecha_radicacion,
        )
    return {"marcadas": marcadas, "ya_estaban": ya_estaban, "rechazadas": rechazadas}


def quitar_marca(db, marca_id: int, quien: str, motivo: str) -> dict:
    """Quita una marca sin borrarla: queda quién, cuándo y por qué."""
    motivo = (motivo or "").strip()
    if len(motivo) < 3:
        raise MarcaInvalida("Escriba por qué se quita la marca.")
    m = db.get(Marca, marca_id)
    if m is None:
        raise LookupError("Esa marca no existe.")
    if m.quitada_en is not None:
        raise MarcaInvalida(
            f"Esa marca ya se quitó el {m.quitada_en:%d/%m/%Y}"
            + (f" ({m.quitada_por})" if m.quitada_por else "")
            + "."
        )
    m.quitada_en = datetime.now()
    m.quitada_por = (quien or "")[:200] or None
    m.motivo_quitada = motivo[:300]
    db.commit()
    logger.info("[RADICAR] %s quitó la marca de %s: %s", quien, m.factura, motivo)
    return {"id": m.id, "factura": m.factura, "quitada": True}
