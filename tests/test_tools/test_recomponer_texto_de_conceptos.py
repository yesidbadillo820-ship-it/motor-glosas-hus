"""El comando que rehace el texto de las glosas importadas con los conceptos juntos.

01-12-2026 (Yesid: «HAZ LO DE JUNTAR LOS CONCEPTOS REPETIDOS»). La importación junta
desde ese día los renglones con la misma glosa, pero el texto de las glosas que ya estaban
en la base se armó antes, y el de las grandes quedó cortado. Lo que se prueba:

- sin opciones solo lee y no cambia nada; muestra las cortadas y cómo quedarían;
- --aplicar guarda el texto nuevo, entero, en las cortadas;
- el texto escrito a mano no se toca nunca, ni pedido con --glosa;
- --glosa toma esa glosa aunque no esté cortada, y --todas las toma todas.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS
from tools import recomponer_texto_de_conceptos as comando

OBS = "CO0701 MEDICAMENTO: MUNDIAL 7031 SE OBJETA MEDICAMENTO NO CUBIERTO POR LA POLIZA SOAT"
CORTADO = f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura X — 3 concepto(s)…\n[... truncado]"
ENTERO_VIEJO = f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura X — 3 concepto(s)… (viejo)"
A_MANO = "CO0701 - SE OBJETA EL MEDICAMENTO - texto pegado por el gestor"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    for gid, texto in ((1, CORTADO), (2, A_MANO), (3, ENTERO_VIEJO)):
        s.add(
            GlosaRecord(
                id=gid, eps="MUNDIAL", factura=f"HUS000000000{gid}", texto_glosa_original=texto
            )
        )
        for i in range(3):
            s.add(
                ConceptoGlosaRecord(
                    glosa_id=gid,
                    codigo_glosa="CO0701",
                    cups_codigo=f"A{i}",
                    cups_descripcion=f"MEDICAMENTO {i}",
                    valor_objetado=1_000 * (i + 1),
                    observacion_eps=OBS,
                )
            )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def con_la_base(db, monkeypatch):
    import app.database

    monkeypatch.setattr(app.database, "SessionLocal", lambda: db)
    return db


def _texto(db, gid):
    db.expire_all()
    return db.get(GlosaRecord, gid).texto_glosa_original


def test_sin_opciones_solo_lee(con_la_base, capsys):
    assert comando.main([]) == 0
    salida = capsys.readouterr().out
    assert "GL-1" in salida and "cortado → entero" in salida and "SE REHACE" in salida
    assert "GL-3" not in salida  # no está cortada
    assert _texto(con_la_base, 1) == CORTADO


def test_aplicar_rehace_las_cortadas(con_la_base):
    assert comando.main(["--aplicar"]) == 0
    nuevo = _texto(con_la_base, 1)
    assert nuevo.startswith(MARCA_TEXTO_CONCEPTOS) and "[... truncado]" not in nuevo
    assert "Renglones con esta misma glosa: 3" in nuevo
    assert _texto(con_la_base, 3) == ENTERO_VIEJO


def test_el_texto_a_mano_no_se_toca(con_la_base, capsys):
    assert comando.main(["--glosa", "2", "--aplicar"]) == 0
    assert "TEXTO A MANO: NO SE TOCA" in capsys.readouterr().out
    assert _texto(con_la_base, 2) == A_MANO


def test_glosa_y_todas_toman_tambien_las_enteras(con_la_base):
    assert comando.main(["--glosa", "3", "--aplicar"]) == 0
    assert "Renglones con esta misma glosa: 3" in _texto(con_la_base, 3)
    assert _texto(con_la_base, 1) == CORTADO  # no se pidió
    assert comando.main(["--todas", "--aplicar"]) == 0
    assert "Renglones con esta misma glosa: 3" in _texto(con_la_base, 1)
    assert _texto(con_la_base, 2) == A_MANO


def test_si_ya_esta_igual_no_cambia(con_la_base, capsys):
    assert comando.main(["--glosa", "1", "--aplicar"]) == 0
    capsys.readouterr()
    assert comando.main(["--glosa", "1"]) == 0
    assert "YA ESTÁ IGUAL" in capsys.readouterr().out


def test_las_que_siguen_cortadas_se_cuentan_aunque_ya_esten_iguales(
    con_la_base, capsys, monkeypatch
):
    """03-12-2026 (P-307). Después del --aplicar en el PC, la lectura decía «Siguen
    cortadas después: 0» con cientos todavía cortadas: solo contaba las que se rehacían."""
    import app.services.recepcion_service as recepcion

    monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 300)  # ni rehecha cabe
    assert comando.main(["--aplicar"]) == 0
    assert "[... truncado]" in _texto(con_la_base, 1)
    capsys.readouterr()
    assert comando.main([]) == 0
    salida = capsys.readouterr().out
    assert "YA ESTÁ IGUAL" in salida
    assert "Se rehacen 0 de 1. Siguen cortadas después: 1." in salida
    assert "Las que siguen cortadas, por entidad: MUNDIAL 1." in salida


def test_cuantas_de_cada_entidad():
    filas = [{"eps": "COOSALUD"}] * 3 + [{"eps": "FAMISANAR EPS"}] * 2 + [{"eps": None}]
    assert comando.por_entidad(filas) == "COOSALUD 3 · FAMISANAR EPS 2 · SIN ENTIDAD 1"
    assert comando.por_entidad(filas, cuantas=1) == "COOSALUD 3 · otras 3"


# ─── 04-12-2026 (P-307): lo que falta, el tope de prueba y la lista para el robot ───


def test_dice_cuantos_conceptos_le_faltan_a_cada_una(con_la_base, capsys, monkeypatch):
    import app.services.recepcion_service as recepcion

    monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 300)  # ni rehecha cabe
    assert comando.main([]) == 0
    salida = capsys.readouterr().out
    faltan = recepcion.conceptos_que_no_caben(
        recepcion.componer_texto_desde_conceptos(con_la_base, con_la_base.get(GlosaRecord, 1))
    )
    assert faltan > 0
    assert f"SIGUE CORTADO (faltan {faltan})" in salida
    assert f"Conceptos que la IA no lee en ellas: {faltan}." in salida


def test_con_otro_tope_solo_lee(con_la_base, capsys, monkeypatch):
    import app.services.recepcion_service as recepcion

    monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 300)
    assert comando.main(["--tope", "45000"]) == 0
    salida = capsys.readouterr().out
    assert "Con un tope de 45.000 letras; el motor usa 300. Solo se lee." in salida
    assert "cortado → entero" in salida and "Siguen cortadas después: 0." in salida
    assert _texto(con_la_base, 1) == CORTADO  # no se guardó nada
    assert recepcion._MAX_TEXTO_CONCEPTOS == 300  # el tope del motor no cambió


def test_con_otro_tope_no_se_guarda(con_la_base, capsys):
    assert comando.main(["--tope", "45000", "--aplicar"]) == 2
    assert "--tope solo lee" in capsys.readouterr().out
    assert _texto(con_la_base, 1) == CORTADO
    assert comando.main(["--tope", "500"]) == 2


def test_mas_de_50000_avisa_el_limite_del_campo(con_la_base, capsys):
    assert comando.main(["--tope", "60000"]) == 0
    assert "admite hasta 50.000 letras" in capsys.readouterr().out


def test_aplicar_deja_la_lista_para_el_robot_sin_coosalud(
    con_la_base, capsys, monkeypatch, tmp_path
):
    db = con_la_base
    db.add(GlosaRecord(id=4, eps="COOSALUD EPS S.A.", factura="HUS0000000004",
                       texto_glosa_original=CORTADO))  # fmt: skip
    for i in range(3):
        db.add(
            ConceptoGlosaRecord(
                glosa_id=4,
                codigo_glosa="CO0701",
                cups_codigo=f"A{i}",
                cups_descripcion=f"MEDICAMENTO {i}",
                valor_objetado=1_000 * (i + 1),
                observacion_eps=OBS,
            )
        )
    db.commit()
    lista = tmp_path / "RECOMPONER_TEXTO.txt"
    monkeypatch.setattr(comando, "ruta_de_la_lista", lambda momento: lista)
    assert comando.main(["--aplicar"]) == 0
    salida = capsys.readouterr().out
    assert lista.read_text(encoding="utf-8").split() == ["GL-1"]  # sin la de COOSALUD
    assert "(1, sin las 1 de COOSALUD, que se contestan en VCO)" in salida
    assert f'reanalizar_glosas.py --archivo "{lista}" --desde "' in salida


def test_la_hora_desde_es_el_minuto_siguiente():
    from datetime import datetime

    assert comando.hora_desde(datetime(2026, 12, 4, 9, 5, 30)) == "04-12-2026 09:06"
    assert comando.hora_desde(datetime(2026, 12, 4, 9, 5)) == "04-12-2026 09:05"


def test_la_lista_la_lee_el_robot(tmp_path):
    """La lista sale en el formato que lee `reanalizar_glosas.py`."""
    from tools.reanalizar_glosas import leer_glosas

    ids, raros = leer_glosas("GL-1\nGL-25\n")
    assert ids == [1, 25] and not raros
