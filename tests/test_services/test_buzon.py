"""El buzón como centro de control (06-11-2026, app/services/buzon.py).

Lo que pidió Yesid y estas pruebas cuidan:
- una causa raíz es UNA incidencia, aunque tenga 50 casos;
- otra corrida con lo mismo actualiza la misma fila, no crea otra;
- lo resuelto que vuelve a salir se reabre; lo resuelto que una corrida
  posterior ya no encuentra, sobre las mismas entidades, queda VERIFICADO;
- una incidencia se vuelve tarea de mejora con su seguimiento.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import SugerenciaRecord
from app.services import buzon
from app.services.entrada_unica import REGLAS

BOT = "entrada-unica"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _h(regla, entidad, factura="HUS0000000001", valor=1000.0):
    return SimpleNamespace(
        regla=regla,
        entidad=entidad,
        factura=factura,
        consecutivo="1",
        valor=valor,
        detalle="d",
        evidencia="hoja I, fila 2",
    )


def _registrar(db, hallazgos, corrieron=None, entidades=None, codigo="PRC-1"):
    incs = buzon.agrupar(hallazgos, REGLAS, BOT)
    r = buzon.registrar(
        db,
        incidencias=incs,
        bot=BOT,
        reglas_que_corrieron=corrieron if corrieron is not None else list(REGLAS),
        entidades_revisadas=entidades
        if entidades is not None
        else sorted({h.entidad for h in hallazgos}),
        proceso_id=1,
        proceso_codigo=codigo,
        usuario_email="gestor@hus.test",
    )
    db.commit()
    return r


def test_una_causa_raiz_es_una_sola_incidencia():
    hallazgos = [
        _h("CAUSAL_NO_CONCUERDA", "MUTUAL SER EPS", f"HUS00000005{n:02d}") for n in range(50)
    ]
    hallazgos += [_h("VENCIDA", "FOMAG"), _h("VENCIDA", "MUTUAL SER EPS")]
    incs = buzon.agrupar(hallazgos, REGLAS, BOT)
    assert [i.regla for i in incs] == [
        "CAUSAL_NO_CONCUERDA",
        "VENCIDA",
    ]  # ALTA, la de más casos primero
    assert len(incs[0].ocurrencias) == 50
    assert incs[1].entidades() == ["FOMAG", "MUTUAL SER EPS"]


def test_queda_en_el_buzon_con_la_estructura_comun(db):
    r = _registrar(
        db,
        [_h("VENCIDA", "FOMAG", valor=1500), _h("VENCIDA", "MUTUAL SER EPS", "HUS0000000002", 500)],
    )
    assert r["nuevas"] == 1 and len(r["ids"]) == 1
    s = db.get(SugerenciaRecord, r["ids"][0])
    assert s.tipo == "INCIDENCIA" and s.origen == "BOT" and s.bot == BOT and s.regla == "VENCIDA"
    assert s.categoria == "HUMANA" and s.gravedad == "ALTA" and s.estado == "ABIERTA"
    assert s.entidad == "Varias (2)" and s.factura is None and s.ocurrencias == 2
    assert s.recomendacion and s.ultima_vez is not None and s.huella == buzon.huella(BOT, "VENCIDA")
    assert "$ 2.000" in s.descripcion
    d = json.loads(s.detalle_json)
    assert {e["entidad"] for e in d["entidades"]} == {"FOMAG", "MUTUAL SER EPS"}
    assert d["ocurrencias"][0]["evidencia"] == "hoja I, fila 2"


def test_otra_corrida_actualiza_la_misma_fila(db):
    _registrar(db, [_h("VENCIDA", "FOMAG")])
    r = _registrar(
        db, [_h("VENCIDA", "FOMAG"), _h("VENCIDA", "FOMAG", "HUS0000000002")], codigo="PRC-2"
    )
    assert r["nuevas"] == 0 and r["actualizadas"] == 1
    filas = db.query(SugerenciaRecord).all()
    assert len(filas) == 1 and filas[0].ocurrencias == 2


def test_lo_resuelto_que_vuelve_a_salir_se_reabre(db):
    r = _registrar(db, [_h("VALOR_NO_CUADRA", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "RESUELTA", "Cartera corrigió el valor", "coord@hus.test")
    db.commit()
    r2 = _registrar(db, [_h("VALOR_NO_CUADRA", "FOMAG")], codigo="PRC-9")
    assert r2["reabiertas"] == 1
    db.refresh(s)
    assert s.estado == "ABIERTA"
    assert "Volvió a aparecer en el proceso PRC-9" in s.nota_admin


def test_lo_resuelto_que_ya_no_aparece_queda_verificado(db):
    r = _registrar(db, [_h("VALOR_NO_CUADRA", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "RESUELTA", "Cartera corrigió el valor", "coord@hus.test")
    db.commit()
    r2 = _registrar(db, [], entidades=["FOMAG", "COOSALUD"], codigo="PRC-3")
    assert r2["verificadas"] == 1
    db.refresh(s)
    assert s.estado == "VERIFICADA" and s.verificado_en is not None
    assert "el proceso PRC-3 ya no la encontró" in s.nota_admin


def test_no_se_verifica_con_una_corrida_que_no_miro_sus_entidades(db):
    r = _registrar(db, [_h("VALOR_NO_CUADRA", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "RESUELTA", "Cartera corrigió el valor", "coord@hus.test")
    db.commit()
    r2 = _registrar(db, [], entidades=["COOSALUD"])
    assert r2["verificadas"] == 0
    db.refresh(s)
    assert s.estado == "RESUELTA"


def test_no_se_verifica_si_la_regla_no_corrio(db):
    r = _registrar(db, [_h("VALOR_NO_CUADRA", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "RESUELTA", "Cartera corrigió el valor", "coord@hus.test")
    db.commit()
    _registrar(db, [], corrieron=["VENCIDA"], entidades=["FOMAG"])
    db.refresh(s)
    assert s.estado == "RESUELTA"


def test_lo_descartado_se_queda_descartado(db):
    r = _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "DESCARTADA", "Es normal en esta entidad", "coord@hus.test")
    db.commit()
    r2 = _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")])
    assert r2["siguen_descartadas"] == 1
    db.refresh(s)
    assert s.estado == "DESCARTADA"


def test_resolver_pide_nota_y_el_estado_debe_existir(db):
    r = _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    with pytest.raises(buzon.CambioInvalido):
        buzon.cambiar_estado(db, s, "RESUELTA", "", "coord@hus.test")
    with pytest.raises(buzon.CambioInvalido):
        buzon.cambiar_estado(db, s, "INVENTADO", "nota", "coord@hus.test")
    buzon.cambiar_estado(db, s, "EN_REVISION", None, "coord@hus.test")
    assert s.estado == "EN_REVISION"


def test_volverla_tarea_de_mejora(db):
    r = _registrar(db, [_h("FICHA_AMBIGUA", "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.convertir_en_tarea(db, s, "Corregir la búsqueda de la ficha", "coord@hus.test")
    db.commit()
    assert s.es_tarea == 1 and s.estado == "EN_REVISION"
    assert "la volvió tarea de mejora: Corregir la búsqueda" in s.nota_admin
    with pytest.raises(buzon.CambioInvalido):
        buzon.convertir_en_tarea(db, s, None, "coord@hus.test")
    assert buzon.resumen(db)["tareas_abiertas"] == 1


def test_los_indicadores_y_la_lista(db):
    _registrar(
        db, [_h("VENCIDA", "FOMAG"), _h("VALOR_NO_CUADRA", "FOMAG"), _h("FICHA_AMBIGUA", "X")]
    )
    db.add(
        SugerenciaRecord(
            autor_email="g@hus.test",
            tipo="BUG",
            titulo="El botón no sirve",
            descripcion="No pasa nada al hacer clic",
            estado="ABIERTA",
        )
    )
    db.commit()
    s = buzon.resumen(db)
    assert s["abiertas"] == 4
    assert s["abiertas_por_categoria"] == {"ARCHIVO": 1, "HUMANA": 1, "CODIGO": 1}
    assert s["abiertas_de_personas"] == 1
    bots = buzon.listar(db, estado="ABIERTOS", origen="BOT")
    assert len(bots) == 3 and bots[0]["gravedad"] == "ALTA"
    personas = buzon.listar(db, origen="HUMANO")
    assert [p["tipo"] for p in personas] == ["BUG"]
    assert [i["regla"] for i in buzon.listar(db, categoria="CODIGO")] == ["FICHA_AMBIGUA"]


def test_el_detalle_guardado_tiene_tope_y_lo_dice(db):
    muchos = [
        _h("VENCIDA", "FOMAG", f"HUS{n:010d}") for n in range(buzon.MAX_OCURRENCIAS_GUARDADAS + 25)
    ]
    r = _registrar(db, muchos)
    s = db.get(SugerenciaRecord, r["ids"][0])
    d = json.loads(s.detalle_json)
    assert len(d["ocurrencias"]) == buzon.MAX_OCURRENCIAS_GUARDADAS
    assert d["no_cabe"] == 25
    assert s.ocurrencias == buzon.MAX_OCURRENCIAS_GUARDADAS + 25
