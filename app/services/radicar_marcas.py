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
"""

from __future__ import annotations

import json
import logging
import re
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
_RE_DIA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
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


def paquetes_armados(entidad: str, base: Optional[Path] = None) -> list[dict]:
    """Los paquetes que el paso 2 dejó armados para esa entidad, uno por factura:
    si una factura se armó dos veces (en dos días), el más nuevo.

    Lee el `_ARMADO.json` de cada carpeta `<ENTIDAD>\\<fecha>\\HUS…`. No lee la
    carpeta PILOTO: la factura falsa nunca se radica (RF-04)."""
    if not (entidad or "").strip() or ap.sanitizar(entidad).upper() == "PILOTO":
        return []
    raiz = carpeta_de(entidad, base)
    try:
        dias = sorted(
            (d for d in raiz.iterdir() if d.is_dir() and _RE_DIA.match(d.name)),
            key=lambda d: d.name,
        )
    except OSError:
        return []
    por_clave: dict[str, dict] = {}
    for dia in dias:
        try:
            carpetas = sorted(c for c in dia.iterdir() if c.is_dir())
        except OSError:
            continue
        for c in carpetas:
            if c.name.endswith(".armando"):
                continue  # quedó a medias: el paso 2 la vuelve a armar
            manifiesto = c / ap.MANIFIESTO
            try:
                m = json.loads(manifiesto.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            clave = clave_factura(m.get("factura") or c.name)
            if not clave:
                continue
            revisar = [str(x) for x in m.get("faltantes") or []] + [
                str(x) for x in m.get("notas") or [] if str(x).startswith(ap.REVISAR)
            ]
            por_clave[clave] = {
                "factura": str(m.get("factura") or c.name),
                "clave": clave,
                "valor": m.get("valor"),
                "f_factura": str(m.get("f_factura") or "")[:10] or None,
                "armado": dia.name,
                "paquete": f"{dia.name}\\{c.name}",
                "estado_paquete": str(m.get("estado") or ap.ARMADA),
                "n_archivos": len(m.get("archivos") or []),
                "revisar": revisar,
            }
    return list(por_clave.values())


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
    paquetes = paquetes_armados(entidad, base)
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
        "carpeta": str(carpeta_de(entidad, base)) if (entidad or "").strip() else "",
        "canal": radicacion_entidades.canal_de_radicacion(entidad),
        "hay_informe": bool(contenido),
        "informe_generado_en": (contenido or {}).get("generado_en"),
        # Un informe anterior a este paso no guardaba las radicadas: no confirma nada.
        "informe_confirma": bool(contenido and "radicadas" in contenido),
        "totales": {
            "paquetes": len(filas),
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
) -> dict:
    """Marca como radicadas las facturas elegidas. Devuelve cuáles se marcaron,
    cuáles ya tenían marca y cuáles no se pudieron marcar, con el porqué."""
    hoy = hoy or date.today()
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
    armados = {p["clave"]: p for p in paquetes_armados(entidad, base)}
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
                paquete=f"{ap.sanitizar(entidad)}\\{p['paquete']}"[:300],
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
