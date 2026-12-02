"""Cuántas copias viejas de la caja de conceptos siguen aparte, solo leyendo (28-11-2026).

POR QUÉ EXISTE. Pendiente de la bitácora del 23-11 (16:30), PN-82: «Contar, solo
leyendo, cuántas glosas creadas desde la caja de conceptos siguen aparte (sin el número
del concepto en el texto)». La herramienta de PN-62 no las ve, porque no traen ese
número.

Aquí, con una factura inventada parecida a la HUS0000574652 de SURA ARL (ninguna cifra,
nombre ni texto es de un paciente): su glosa del libro con tres conceptos (un CL0101 y
dos CL0801 gemelos) y las copias que dejaba «Analizar» antes del 23-11. Se comprueba:
  - cada copia sale con lo que le pasaría con las reglas de hoy
    (`respuesta_del_concepto.las_que_ya_lo_contestaban`), y las cuentas cuadran;
  - lo que no es una copia no se cuenta: la oculta, la enlazada, la del libro, la de
    otra factura sin libro y la que trae el número del concepto (de PN-62);
  - no cambia nada en la base;
  - el comando deja la lista en Excel y dice que solo leyó.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import copias_de_la_caja_de_conceptos as copias
from app.services import respuesta_del_concepto

RAIZ = Path(__file__).resolve().parents[2]
FACTURA = "HUS0000990101"
ENTIDAD = "SEGUROS DE VIDA DE PRUEBA S.A. ARL"


@pytest.fixture()
def fabrica():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    return sessionmaker(bind=motor, autoflush=False, autocommit=False)


@pytest.fixture()
def db(fabrica):
    ses = fabrica()
    yield ses
    ses.close()


def _glosa(db, **campos) -> GlosaRecord:
    base = dict(
        eps=ENTIDAD,
        factura=FACTURA,
        codigo_glosa="CL0101",
        valor_objetado=210100.0,
        etapa="INICIAL",
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        texto_glosa_original="CL0101 - Estancia - Valor objetado: $ 210.100 - NO JUSTIFICA",
        creado_en=datetime(2026, 11, 20, 9, 0),
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


@pytest.fixture()
def caso(db):
    """La glosa del libro con sus tres conceptos, y las copias de antes del 23-11."""
    libro = _glosa(
        db,
        codigo_glosa="CL0101",
        valor_objetado=263500.0,
        estado="RADICADA",
        workflow_state="RADICADA",
        texto_glosa_original="",
    )
    conceptos = []
    for cod, valor, oid in (("CL0101", 210100.0, "70101"), ("CL0801", 26700.0, "70102"),
                            ("CL0801", 26700.0, "70103")):  # fmt: skip
        c = ConceptoGlosaRecord(
            glosa_id=libro.id, oid_dgh=oid, factura=FACTURA, codigo_glosa=cod, valor_objetado=valor
        )
        db.add(c)
        conceptos.append(c)
    db.commit()
    g = {
        "se_oculta": _glosa(db),
        "gemela_1": _glosa(db, codigo_glosa="CL0801", valor_objetado=26700.0),
        "gemela_2": _glosa(db, codigo_glosa="CL0801", valor_objetado=26700.0),
        "otro_valor": _glosa(db, valor_objetado=999.0),
        "otra_vuelta": _glosa(db, etapa="RATIFICACION"),
        "otro_codigo": _glosa(db, codigo_glosa="SO0101"),
        # Lo que no es una copia:
        "oculta": _glosa(db, estado=respuesta_del_concepto.OCULTA),
        "enlazada": _glosa(db, responde_concepto_id=conceptos[0].id, estado="BORRADOR"),
        "con_numero": _glosa(db, texto_glosa_original="CL0101\t70101\tEstancia\t210100"),
        "sin_libro": _glosa(db, factura="HUS0000990999"),
    }
    return libro, conceptos, g


def _por_glosa(diag: dict) -> dict[int, dict]:
    return {c["glosa_id"]: c for c in diag["lista"]}


def test_cada_copia_dice_que_le_pasaria(db, caso):
    libro, conceptos, g = caso
    d = copias.diagnostico(db)
    por = _por_glosa(d)
    assert por[g["se_oculta"].id]["clase"] == copias.SE_OCULTA
    assert por[g["se_oculta"].id]["conceptos"] == [conceptos[0].id]
    assert por[g["se_oculta"].id]["libros"] == [libro.id]
    # Las dos VDRL: no se sabe de cuál era cada una. Ninguna tiene respuesta todavía
    # (el CL0101 sí, por la enlazada), así que faltan las dos.
    for k in ("gemela_1", "gemela_2"):
        assert por[g[k].id]["clase"] == copias.GEMELA
        assert por[g[k].id]["faltan"] == 2
    assert por[g["otro_valor"].id]["clase"] == copias.SOLO_CON_EL_MISMO_TEXTO
    assert por[g["otra_vuelta"].id]["clase"] == copias.OTRA_VUELTA
    assert por[g["otro_codigo"].id]["clase"] == copias.SIN_CONCEPTO_DE_SU_CODIGO


def test_lo_que_no_es_una_copia_no_se_cuenta(db, caso):
    libro, _, g = caso
    d = copias.diagnostico(db)
    por = _por_glosa(d)
    for k in ("oculta", "enlazada", "con_numero", "sin_libro"):
        assert g[k].id not in por, k
    assert libro.id not in por, "la glosa del libro no es una copia"
    assert d["con_numero_de_pn62"] == 1


def test_las_cuentas_cuadran(db, caso):
    d = copias.diagnostico(db)
    assert d["copias"] == 6 and d["facturas"] == 1
    assert d["valor"] == pytest.approx(210100 * 3 + 26700 * 2 + 999)
    assert sum(v["copias"] for v in d["por_clase"].values()) == d["copias"]
    assert d["por_clase"][copias.GEMELA] == {"copias": 2, "valor": 53400.0}
    assert d["por_clase"][copias.LIBRO_CERRADO]["copias"] == 0


def test_la_gemela_dice_cuantos_conceptos_faltan(db, caso):
    """Cuando uno de los dos CL0801 ya tiene su respuesta, falta uno."""
    _, conceptos, g = caso
    _glosa(db, codigo_glosa="CL0801", valor_objetado=26700.0, responde_concepto_id=conceptos[1].id,
           estado=respuesta_del_concepto.OCULTA)  # fmt: skip
    por = _por_glosa(copias.diagnostico(db))
    assert por[g["gemela_1"].id]["faltan"] == 1


def test_con_la_glosa_del_libro_cerrada_nadie_la_va_a_volver_a_analizar(db, caso):
    libro, _, g = caso
    libro.estado = libro.workflow_state = "RADICADA_EN_EPS"
    db.commit()
    assert _por_glosa(copias.diagnostico(db))[g["se_oculta"].id]["clase"] == copias.LIBRO_CERRADO


def test_cuenta_lo_mismo_que_oculta_el_motor(db, caso):
    """La que cuenta como SE_OCULTA es la que el motor oculta al analizar su concepto
    (sin el texto del análisis nuevo: solo por el valor). La que trae el número del
    concepto también la ocultaría, pero esa es de PN-62 y aquí no se cuenta."""
    _, conceptos, g = caso
    de_hoy = respuesta_del_concepto.las_que_ya_lo_contestaban(db, conceptos[0], None, "INICIAL")
    clase = _por_glosa(copias.diagnostico(db))
    assert {x.id for x in de_hoy} - {g["con_numero"].id} == {
        i for i, c in clase.items() if c["clase"] == copias.SE_OCULTA
    }


def test_no_cambia_nada_en_la_base(db, caso):
    def foto():
        return sorted(
            (x.id, x.estado, x.responde_concepto_id, x.workflow_state)
            for x in db.query(GlosaRecord).all()
        )

    antes = foto()
    copias.diagnostico(db)
    assert not db.new and not db.dirty and not db.deleted
    db.rollback()
    assert foto() == antes


def test_el_comando_deja_la_lista_y_dice_que_solo_leyo(
    db, caso, fabrica, tmp_path, monkeypatch, capsys
):
    import app.database
    from openpyxl import load_workbook

    sys.path.insert(0, str(RAIZ / "tools"))
    import copias_de_la_caja_de_conceptos as herramienta

    monkeypatch.setattr(app.database, "SessionLocal", lambda: fabrica())
    lista = tmp_path / "lista.xlsx"
    assert herramienta.main(["--lista", str(lista)]) == 0
    salida = capsys.readouterr().out
    assert "Copias a la vista" in salida and "6" in salida
    assert "Solo se leyó" in salida and "P-267" in salida
    hoja = load_workbook(lista).active
    filas = list(hoja.iter_rows(values_only=True))
    assert filas[0][0] == "GLOSA" and len(filas) == 7
    assert {f[10] for f in filas[1:]} >= {copias.QUE_PASA[copias.SE_OCULTA]}


def test_la_lista_va_a_documentos_con_la_hora():
    sys.path.insert(0, str(RAIZ / "tools"))
    import copias_de_la_caja_de_conceptos as herramienta

    ruta = herramienta.ruta_de_la_lista(datetime(2026, 11, 28, 17, 40))
    assert ruta.parent.name == "Documents"
    assert ruta.name == "COPIAS_DE_LA_CAJA_DE_CONCEPTOS_28112026_1740.xlsx"


def test_el_servicio_no_escribe():
    """Solo lee: el archivo no tiene ni un commit, ni un add, ni un delete."""
    fuente = (RAIZ / "app" / "services" / "copias_de_la_caja_de_conceptos.py").read_text(
        encoding="utf-8"
    )
    codigo = "\n".join(r for r in fuente.splitlines() if not r.lstrip().startswith(("#", '"')))
    for prohibido in (".commit(", ".add(", ".delete(", ".flush(", ".merge("):
        assert prohibido not in codigo, prohibido
