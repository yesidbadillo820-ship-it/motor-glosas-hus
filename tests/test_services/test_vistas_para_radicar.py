"""La glosa del libro, vista con el escrito de sus conceptos, para muchas glosas a la vez
(04-12-2026).

POR QUÉ. La primera corrida de la Radiografía de cartera en el PC mostró que 2.830 de las
glosas que la mesa mandaba a revisar no tienen código propio, como la glosa del libro, que
tiene su respuesta en sus conceptos (PN-82). El control de calidad ya la lee así, glosa
por glosa
(`respuesta_del_concepto.para_auditar`). La Radiografía lee las 7.700 glosas del motor:
con dos consultas por glosa serían más de 15.000. `vistas_para_radicar` da lo mismo que
`para_auditar`, con dos consultas por tanda.

Lo que se cuida aquí:
- da lo mismo que `para_auditar`, glosa por glosa y en el mismo orden;
- dos consultas por tanda, no dos por glosa;
- funciona mientras se leen las glosas por tandas de la base (`yield_per`), como lo hace
  el robot;
- la glosa del libro sin ningún concepto contestado se queda como está.

Las facturas y los escritos son inventados.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import informe_gestion as ig
from app.services import respuesta_del_concepto as rdc

ESCRITO = (
    "<p>La E.S.E. Hospital Universitario de Santander no acepta la glosa: el servicio se "
    "prestó como lo registra la historia clínica, folio 12.</p>"
)
LETRERO = "<p>Glosa importada desde recepción. Pendiente de análisis.</p>"


@pytest.fixture
def db(tmp_path: Path):
    motor = create_engine(f"sqlite:///{(tmp_path / 'vistas.db').as_posix()}")
    Base.metadata.create_all(motor)
    ses = sessionmaker(bind=motor, autoflush=False)()
    yield ses
    ses.close()
    motor.dispose()


def _glosa(db, factura: str, **campos) -> GlosaRecord:
    datos = dict(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura=factura,
        codigo_glosa="TA0801",
        valor_objetado=100_000.0,
        estado="RESPONDIDA",
        dictamen=ESCRITO,
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def _libro(db, factura: str, codigos: list[str], *, contestados: bool = True) -> GlosaRecord:
    """La glosa del libro, sin código ni escrito propios (con el letrero del importador),
    y un concepto por código, contestado por su copia oculta. Sin contestar, el concepto
    no tiene copia: el escrito de la copia es el que pasa al concepto (PN-82)."""
    libro = _glosa(db, factura, codigo_glosa=None, dictamen=LETRERO, valor_objetado=0.0)
    for i, codigo in enumerate(codigos):
        c = ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=factura,
            codigo_glosa="TA0801",
            valor_objetado=1_000.0 + i,
            dictamen_html=ESCRITO if contestados else None,
        )
        db.add(c)
        db.commit()
        if not contestados:
            continue
        _glosa(
            db,
            factura,
            estado=rdc.OCULTA,
            responde_concepto_id=c.id,
            codigo_respuesta=codigo,
        )
    return libro


def _las_que_cuentan(db, n: int = 500):
    return db.query(GlosaRecord).filter(ig.cuentan()).order_by(GlosaRecord.id).yield_per(n)


def _como_se_ve(g) -> tuple:
    return (g.id, g.dictamen, g.codigo_respuesta)


def test_da_lo_mismo_que_para_auditar_y_en_el_mismo_orden(db):
    _glosa(db, "HUS0000700001", codigo_respuesta="RE9901")
    _libro(db, "HUS0000700002", ["RE9901", "RE9901", "RE9602"])
    _libro(db, "HUS0000700003", ["RE9901", ""])
    _glosa(db, "HUS0000700004", dictamen=LETRERO, estado="RADICADA")

    esperado = [_como_se_ve(rdc.para_auditar(db, g)) for g in _las_que_cuentan(db)]
    obtenido = [_como_se_ve(v) for v in rdc.vistas_para_radicar(db, _las_que_cuentan(db))]

    assert obtenido == esperado
    libro = obtenido[1]
    assert libro[1] == "\n".join([ESCRITO] * 3) and libro[2] == "RE9901"
    # Si un concepto no tiene código, ninguno: el aviso del control de calidad sale.
    assert obtenido[2][2] == ""


def test_dos_consultas_por_tanda_y_no_dos_por_glosa(db):
    for i in range(6):
        _libro(db, f"HUS00007100{i:02d}", ["RE9901", "RE9901"])
    glosas = list(_las_que_cuentan(db))
    consultas: list[str] = []
    motor = db.get_bind()

    def contar(_con, _cur, sentencia, *_a):
        consultas.append(sentencia)

    event.listen(motor, "before_cursor_execute", contar)
    try:
        vistas = list(rdc.vistas_para_radicar(db, glosas, tanda=500))
    finally:
        event.remove(motor, "before_cursor_execute", contar)

    assert len(vistas) == 6
    assert all(isinstance(v, rdc.VistaParaRadicar) for v in vistas)
    assert len(consultas) == 2, consultas


def test_mientras_se_leen_las_glosas_por_tandas(db):
    """El robot lee la base de a 500 (`yield_per`); aquí, de a una, para que las
    consultas de los conceptos caigan en medio de la lectura."""
    for i in range(3):
        _libro(db, f"HUS00007200{i:02d}", ["RE9901"])
        _glosa(db, f"HUS00007300{i:02d}")
    vistas = list(rdc.vistas_para_radicar(db, _las_que_cuentan(db, 1), tanda=1))
    assert [type(v).__name__ for v in vistas] == ["VistaParaRadicar", "GlosaRecord"] * 3


def test_el_libro_sin_conceptos_contestados_se_queda_como_esta(db):
    libro = _libro(db, "HUS0000740000", ["", ""], contestados=False)
    (vista,) = rdc.vistas_para_radicar(db, _las_que_cuentan(db))
    assert vista is libro and vista.dictamen == LETRERO


def test_sin_glosas(db):
    assert list(rdc.vistas_para_radicar(db, [])) == []
