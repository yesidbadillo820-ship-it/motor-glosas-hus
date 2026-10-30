"""Cuenta qué tiene el motor de las glosas ratificadas, para aprender de ellas.

29-10-2026, P-154 de `docs/DECISIONES_DEL_AUDITOR.md`. Yesid pidió: «yo subo el
excel de lo que llega de glosa, devoluciones y ratificadas y asi el motor lleva
un control exacto y sabe con precision que contestar para bajar el indice de
ratificacion». Para que el motor aprenda de una ratificada hacen falta dos
cosas, y esto cuenta cuántas ratificadas las tienen:

  · el MOTIVO de la entidad al ratificar: el texto de los conceptos de la hoja
    R (`texto_glosa_original` con la marca «[CONCEPTOS GLOSADOS», o la
    observación de la entidad en los conceptos);
  · el ESCRITO que el hospital había mandado y que la entidad no aceptó: una
    versión anterior del escrito de esa glosa (`dictamen_versiones`) que no
    sea el texto fijo de la ratificada, o la glosa inicial de la misma factura
    y la misma causal con su escrito.

Solo cuenta: no muestra ni guarda nombres de pacientes, números de factura ni
textos. Lee la base y no escribe nada en ella.

Uso, en el PC del motor y con la sesión normal:

    doble clic en tools\\DIAGNOSTICO_RATIFICADAS.cmd

Deja un CSV con las mismas cifras en `data\\conteos\\`.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from tools.contar_glosas_por_familia import _que_base, familia  # noqa: E402

MARCA_RATIFICADA = "RESPUESTA A GLOSA RATIFICADA"
MARCA_CONCEPTOS = "[CONCEPTOS GLOSADOS"
# Un escrito de verdad tiene más que el texto fijo de la ratificada o el
# letrero «Pendiente de análisis».
MIN_LETRAS_ESCRITO = 400


def es_escrito_de_verdad(html: str | None) -> bool:
    texto = str(html or "")
    if MARCA_RATIFICADA in texto.upper() or "PENDIENTE DE ANÁLISIS" in texto.upper():
        return False
    return len(texto) >= MIN_LETRAS_ESCRITO


def es_ratificada(
    estado: str | None, radicado: str | None, referencia: str | None, dictamen: str | None
) -> bool:
    if str(estado or "").upper() == "RATIFICADA":
        return True
    for valor in (radicado, referencia):
        if "RATIFICADA" in str(valor or "").upper():
            return True
    return MARCA_RATIFICADA in str(dictamen or "").upper()


@dataclass
class Ratificada:
    entidad: str
    familia: str
    tiene_motivo: bool
    tiene_escrito: bool


def resumir(ratificadas: list[Ratificada]) -> dict[str, dict[str, list[int]]]:
    """{"entidad"|"familia": {clave: [ratificadas, con motivo, con escrito, con las dos]}}"""
    salida: dict[str, dict[str, list[int]]] = {
        "entidad": defaultdict(lambda: [0, 0, 0, 0]),
        "familia": defaultdict(lambda: [0, 0, 0, 0]),
    }
    for r in ratificadas:
        for grupo, clave in (("entidad", r.entidad), ("familia", r.familia)):
            c = salida[grupo][clave]
            c[0] += 1
            c[1] += int(r.tiene_motivo)
            c[2] += int(r.tiene_escrito)
            c[3] += int(r.tiene_motivo and r.tiene_escrito)
    return {g: dict(v) for g, v in salida.items()}


def leer(db) -> list[Ratificada]:
    from sqlalchemy import or_

    from app.models.db import ConceptoGlosaRecord, DictamenVersionRecord, GlosaRecord as G

    candidatas = (
        db.query(
            G.id,
            G.eps,
            G.codigo_glosa,
            G.factura,
            G.estado,
            G.numero_radicado,
            G.referencia,
            G.dictamen,
            G.texto_glosa_original,
        )
        .filter(
            or_(
                G.estado.ilike("RATIFICADA"),
                G.numero_radicado.ilike("%RATIFICADA%"),
                G.referencia.ilike("%RATIFICADA%"),
                G.dictamen.ilike(f"%{MARCA_RATIFICADA}%"),
            )
        )
        .all()
    )
    ids = [
        c.id
        for c in candidatas
        if es_ratificada(c.estado, c.numero_radicado, c.referencia, c.dictamen)
    ]
    if not ids:
        return []
    con_version = defaultdict(bool)
    for gid, html in db.query(
        DictamenVersionRecord.glosa_id, DictamenVersionRecord.dictamen_html
    ).filter(DictamenVersionRecord.glosa_id.in_(ids)):
        if es_escrito_de_verdad(html):
            con_version[gid] = True
    con_observacion = {
        gid
        for (gid,) in db.query(ConceptoGlosaRecord.glosa_id)
        .filter(ConceptoGlosaRecord.glosa_id.in_(ids))
        .filter(ConceptoGlosaRecord.observacion_eps.isnot(None))
        .filter(ConceptoGlosaRecord.observacion_eps != "")
    }
    # La glosa inicial de la misma factura y la misma causal, con su escrito.
    facturas = {c.factura for c in candidatas if c.factura}
    iniciales = defaultdict(bool)
    if facturas:
        for factura, codigo, estado, radicado, referencia, dictamen in db.query(
            G.factura, G.codigo_glosa, G.estado, G.numero_radicado, G.referencia, G.dictamen
        ).filter(G.factura.in_(facturas)):
            if not es_ratificada(estado, radicado, referencia, dictamen) and es_escrito_de_verdad(
                dictamen
            ):
                iniciales[(factura, str(codigo or "").upper())] = True
    salida = []
    for c in candidatas:
        if c.id not in ids:
            continue
        motivo = MARCA_CONCEPTOS in str(c.texto_glosa_original or "") or c.id in con_observacion
        escrito = con_version[c.id] or iniciales[(c.factura, str(c.codigo_glosa or "").upper())]
        salida.append(
            Ratificada(
                entidad=str(c.eps or "SIN ENTIDAD").strip().upper() or "SIN ENTIDAD",
                familia=familia(c.codigo_glosa),
                tiene_motivo=motivo,
                tiene_escrito=escrito,
            )
        )
    return salida


def _tabla(titulo: str, datos: dict[str, list[int]], tope: int | None = None) -> list[str]:
    filas = sorted(datos.items(), key=lambda kv: -kv[1][0])
    lineas = [
        "",
        titulo,
        "-" * len(titulo),
        f"  {'':<40} {'ratific.':>9} {'motivo':>8} {'escrito':>8} {'las dos':>8}",
    ]
    for clave, (n, m, e, d) in filas[:tope] if tope else filas:
        lineas.append(f"  {clave[:40]:<40} {n:>9} {m:>8} {e:>8} {d:>8}")
    if tope and len(filas) > tope:
        lineas.append(f"  (y {len(filas) - tope} más, en el CSV)")
    return lineas


def main(argv: list[str] | None = None) -> int:
    base, existe = _que_base()
    print(f"Base que se lee: {base}")
    if not existe:
        print("\nEn esta carpeta no está la base del motor. Córralo desde C:\\motor-glosas\\repo.")
        return 2
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        ratificadas = leer(db)
    finally:
        db.close()
    if not ratificadas:
        print("El motor no tiene glosas ratificadas.")
        return 1
    r = resumir(ratificadas)
    n = len(ratificadas)
    dos = sum(1 for x in ratificadas if x.tiene_motivo and x.tiene_escrito)
    lineas = [
        f"GLOSAS RATIFICADAS EN EL MOTOR: {n}",
        "(solo cuentas: ningún paciente, factura ni texto)",
        f"  con el motivo de la entidad al ratificar: {sum(x.tiene_motivo for x in ratificadas)}",
        f"  con el escrito que la entidad no aceptó:  {sum(x.tiene_escrito for x in ratificadas)}",
        f"  con las dos cosas (de las que se aprende): {dos}",
    ]
    lineas += _tabla("POR ENTIDAD (las 15 con más ratificadas)", r["entidad"], tope=15)
    lineas += _tabla("POR FAMILIA DE GLOSA", r["familia"])
    print("\n".join(lineas))

    carpeta = RAIZ / "data" / "conteos"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"ratificadas_{datetime.now():%Y%m%d_%H%M}.csv"
    with archivo.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["grupo", "clave", "ratificadas", "con_motivo", "con_escrito", "con_las_dos"])
        for grupo, datos in r.items():
            for clave, fila in sorted(datos.items(), key=lambda kv: -kv[1][0]):
                w.writerow([grupo, clave, *fila])
    print(f"\nCSV: {archivo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
