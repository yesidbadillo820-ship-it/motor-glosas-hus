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
from dataclasses import replace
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


# 17-11-2026: ninguna regla de la entrada única es hoy de código. La de la ficha
# lo fue hasta que la búsqueda pasó a ir por el NIT; ahora la arregla Cartera en
# la ficha. El buzón sigue teniendo la categoría (la usan otros robots): se
# prueba con una regla armada aquí.
REGLAS_CON_UNA_DE_CODIGO = {
    **REGLAS,
    "REGLA_DE_CODIGO": replace(REGLAS["FICHA_AMBIGUA"], id="REGLA_DE_CODIGO", categoria="CODIGO"),
}


def _registrar(db, hallazgos, corrieron=None, entidades=None, codigo="PRC-1", reglas=REGLAS):
    incs = buzon.agrupar(hallazgos, reglas, BOT)
    r = buzon.registrar(
        db,
        incidencias=incs,
        bot=BOT,
        reglas_que_corrieron=corrieron if corrieron is not None else list(reglas),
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
        db,
        [_h("VENCIDA", "FOMAG"), _h("VALOR_NO_CUADRA", "FOMAG"), _h("REGLA_DE_CODIGO", "X")],
        reglas=REGLAS_CON_UNA_DE_CODIGO,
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
    assert [i["regla"] for i in buzon.listar(db, categoria="CODIGO")] == ["REGLA_DE_CODIGO"]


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


# ── Lo que salió en la prueba en vivo del 10-11-2026 ─────────────────────────


def test_en_revision_deja_quien_y_cuando(db):
    """«En revisión» no lleva nota, y hasta el 10-11-2026 no dejaba rastro."""
    r = _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "EN_REVISION", None, "coord@hus.test")
    db.commit()
    assert s.nota_admin.endswith("coord@hus.test → EN_REVISION")
    assert s.nota_admin.startswith("[")


def test_lo_descartado_que_sigue_saliendo_queda_anotado_en_un_solo_renglon(db):
    """La ventana de «Descartar» promete «si sigue apareciendo, queda anotado».
    Un solo renglón que se pone al día, para no llenar el seguimiento."""
    r = _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "DESCARTADA", "Es normal en esta entidad", "coord@hus.test")
    db.commit()
    _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")], codigo="PRC-2")
    db.refresh(s)
    assert s.nota_admin.split("\n")[-1].endswith(
        "Sigue apareciendo aunque está descartada: 1 vez, la última en el proceso PRC-2."
    )
    _registrar(db, [_h("GLOSA_TOTAL", "FOMAG")], codigo="PRC-3")
    db.refresh(s)
    lineas = s.nota_admin.split("\n")
    assert len(lineas) == 2
    assert "coord@hus.test → DESCARTADA: Es normal en esta entidad" in lineas[0]
    assert lineas[1].endswith(
        "Sigue apareciendo aunque está descartada: 2 veces, la última en el proceso PRC-3."
    )
    assert s.estado == "DESCARTADA"


def test_el_robot_por_factura_tambien_anota_lo_descartado(db):
    def inc():
        return buzon.Incidencia(
            bot="robot-mutual",
            regla="FA1305",
            titulo="Servicio no habilitado",
            tipo="PORTAL",
            categoria="HUMANA",
            gravedad="MEDIA",
            recomendacion="Revisar la habilitación",
            ocurrencias=[
                {
                    "entidad": "MUTUAL SER EPS",
                    "factura": "HUS0000000001",
                    "consecutivo": "",
                    "valor": 0,
                    "detalle": "d",
                    "evidencia": "foto del portal",
                }
            ],
        )

    def correr(donde):
        r = buzon.registrar_por_factura(
            db,
            incidencias=[inc()],
            bot="robot-mutual",
            reglas_por_factura={"HUS0000000001": ["FA1305"]},
            donde=donde,
            usuario_email="robot@hus.test",
        )
        db.commit()
        return r

    s = db.get(SugerenciaRecord, correr("el trabajo #1 del robot")["ids"][0])
    buzon.cambiar_estado(db, s, "DESCARTADA", "Lo decide la entidad", "coord@hus.test")
    db.commit()
    correr("el trabajo #2 del robot")
    db.refresh(s)
    assert s.estado == "DESCARTADA"
    assert s.nota_admin.endswith(
        "Sigue apareciendo aunque está descartada: 1 vez, la última en el trabajo #2 del robot."
    )


def test_el_seguimiento_va_en_hora_de_bogota(db):
    """Las 15:19 UTC son las 10:19 a. m. en Bogotá. La base (SQLite) devuelve la
    hora sin zona: también se toma como UTC."""
    from datetime import datetime, timezone

    assert buzon._fecha(datetime(2026, 11, 10, 15, 19, tzinfo=timezone.utc)) == "10/11/2026 10:19"
    assert buzon._fecha(datetime(2026, 11, 10, 15, 19)) == "10/11/2026 10:19"
    r = _registrar(db, [_h("VALOR_NO_CUADRA", "FOMAG")])
    s = db.get(SugerenciaRecord, r["ids"][0])
    buzon.cambiar_estado(db, s, "RESUELTA", "Cartera corrigió el valor", "coord@hus.test")
    db.commit()
    buzon.registrar(
        db,
        incidencias=buzon.agrupar([_h("VALOR_NO_CUADRA", "FOMAG")], REGLAS, BOT),
        bot=BOT,
        reglas_que_corrieron=list(REGLAS),
        entidades_revisadas=["FOMAG"],
        proceso_id=2,
        proceso_codigo="PRC-2",
        usuario_email="gestor@hus.test",
        ahora=datetime(2026, 11, 10, 15, 19, tzinfo=timezone.utc),
    )
    db.commit()
    assert "[10/11/2026 10:19] Volvió a aparecer en el proceso PRC-2" in s.nota_admin


def test_la_pantalla_recibe_la_hora_con_su_zona(db):
    """Sin zona, el navegador del PC tomaba la hora UTC por la de Bogotá y el
    buzón decía 03:19 p. m. para lo de las 10:19 a. m. (el arreglo del 24-10-2026
    en la línea de tiempo)."""
    from datetime import datetime, timezone

    buzon.registrar(
        db,
        incidencias=buzon.agrupar([_h("VALOR_NO_CUADRA", "FOMAG")], REGLAS, BOT),
        bot=BOT,
        reglas_que_corrieron=list(REGLAS),
        entidades_revisadas=["FOMAG"],
        proceso_id=1,
        proceso_codigo="PRC-1",
        usuario_email="gestor@hus.test",
        ahora=datetime(2026, 11, 10, 15, 19, tzinfo=timezone.utc),
    )
    db.commit()
    db.expire_all()  # que la lea otra vez de la base, sin zona
    s = db.query(SugerenciaRecord).one()
    assert s.ultima_vez.tzinfo is None
    d = buzon.como_dict(s)
    assert d["ultima_vez"] == "2026-11-10T15:19:00+00:00"
    assert d["creado_en"] is None or d["creado_en"].endswith("+00:00")


# ── P-177, 10-11-2026: los avisos de plazo salen del buzón ───────────────────
# Yesid: «dale, saque los avisos de plazo del Buzón». Vencidas, vencen hoy y
# críticas cambian cada día, no tienen una causa que arreglar y ya están en
# Inicio y en Vencimientos.


def test_retirar_reglas_cierra_lo_abierto_con_su_nota_y_no_toca_lo_demas(db):
    _registrar(
        db,
        [
            _h("VENCIDA", "FOMAG"),
            _h("VENCE_HOY", "FOMAG"),
            _h("POR_VENCER", "FOMAG"),
            _h("GLOSA_TOTAL", "FOMAG"),
        ],
    )
    filas = {f.regla: f for f in db.query(SugerenciaRecord)}
    buzon.cambiar_estado(db, filas["VENCE_HOY"], "EN_REVISION", None, "coord@hus.test")
    buzon.cambiar_estado(db, filas["POR_VENCER"], "RESUELTA", "Se contestaron", "coord@hus.test")
    db.commit()
    n = buzon.retirar_reglas(
        db,
        bot=BOT,
        reglas=["VENCIDA", "VENCE_HOY", "POR_VENCER"],
        motivo="los avisos de plazo ya no van al buzón.",
    )
    db.commit()
    assert n == 2
    assert filas["VENCIDA"].estado == "DESCARTADA" and filas["VENCE_HOY"].estado == "DESCARTADA"
    assert filas["VENCIDA"].nota_admin.endswith(
        "Sale del buzón: los avisos de plazo ya no van al buzón."
    )
    assert filas["POR_VENCER"].estado == "RESUELTA"  # lo resuelto se queda como está
    assert filas["GLOSA_TOTAL"].estado == "ABIERTA"  # otra regla: no se toca
    assert db.query(SugerenciaRecord).count() == 4  # no se borra nada
    assert buzon.retirar_reglas(db, bot=BOT, reglas=["VENCIDA"], motivo="x") == 0  # una sola vez


def test_el_arranque_cierra_los_avisos_de_plazo_que_ya_estaban(db):
    """Lo que dejaron en el PC los libros subidos antes del 10-11 se cierra al
    arrancar el motor, sin esperar a que se suba otro libro."""
    from pathlib import Path

    from app.services import procesos_entrada

    _registrar(db, [_h("VENCIDA", "FOMAG"), _h("VALOR_NO_CUADRA", "FOMAG")])
    assert procesos_entrada.retirar_del_buzon_lo_que_no_va(db) == 1
    vencida = db.query(SugerenciaRecord).filter_by(regla="VENCIDA").one()
    assert vencida.estado == "DESCARTADA" and "P-177" in vencida.nota_admin
    assert db.query(SugerenciaRecord).filter_by(regla="VALOR_NO_CUADRA").one().estado == "ABIERTA"
    assert procesos_entrada.retirar_del_buzon_lo_que_no_va(db) == 0
    main = (Path(__file__).resolve().parents[2] / "app" / "main.py").read_text(encoding="utf-8")
    assert "retirar_del_buzon_lo_que_no_va(db)" in main


def test_solo_los_avisos_de_plazo_dejan_de_ir_al_buzon():
    from app.services.entrada_unica import REGLAS as TODAS

    fuera = sorted(r.id for r in TODAS.values() if not r.al_buzon)
    assert fuera == ["POR_VENCER", "VENCE_HOY", "VENCIDA"]
