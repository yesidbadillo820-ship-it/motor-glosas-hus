"""El estado de cada factura en el portal y el buzón por factura (06-11-2026, entrega 2).

Yesid, 06-11-2026: «Preparado, En revisión, Pendiente de autorización, En
ejecución, Enviado, Enviado parcialmente, Bloqueado por el portal, Error, Pendiente
de comprobación»; «No declares enviada una factura sin evidencia verificable»; y
«Enviar sin Nota de Ajuste» por factura, con usuario, fecha y hora, sin heredarse.

Los números de factura son los de MUTUAL del 06-11 (HUS0000572027, 572544 y
572525); los resultados del robot se arman a mano con la forma que tiene
`resultado_para_el_motor` (tools/responder_glosas_mutual_ser.py).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    AuditLogRecord,
    EnvioFacturaRecord,
    ProcesoEntradaRecord,
    SugerenciaRecord,
    TrabajoBotRecord,
)
from app.services import buzon, envios_factura

YESID = SimpleNamespace(email="yesid@hus.test", rol="SUPER_ADMIN", nombre="Yesid")
GESTOR = SimpleNamespace(email="gestor@hus.test", rol="AUDITOR", nombre="Gestor")
F1, F2, F3 = "HUS0000572027", "HUS0000572544", "HUS0000572525"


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


def _trabajo(db, parametros, estado="RECLAMADO", pedido_por=GESTOR.email):
    t = TrabajoBotRecord(
        bot_id="mutual-responder",
        parametros=json.dumps(parametros),
        pedido_por=pedido_por,
        estado=estado,
    )
    db.add(t)
    db.commit()
    return t


def _fila(db, factura):
    return db.query(EnvioFacturaRecord).filter_by(factura=factura).one()


def _historia(db, factura):
    fila = _fila(db, factura)
    return [
        e.detalle
        for e in db.query(AuditLogRecord)
        .filter_by(tabla="envios_factura", registro_id=fila.id)
        .order_by(AuditLogRecord.id)
    ]


def _factura(factura, estado, **extra):
    base = {
        "factura": factura,
        "estado": estado,
        "estado_robot": "REVISADA",
        "explicacion": f"explicación de {estado}",
        "detalle": "",
        "glosas": 0,
        "llenadas": 0,
        "bloqueadas": 0,
        "valor": 0,
        "evidencia": [],
        "evidencia_en_el_motor": False,
        "sin_nota_de_ajuste": None,
        "regla": None,
        "reglas": ["FACTURA_NO_ENCONTRADA", "PORTAL_BLOQUEA_AL_ROBOT", "ERROR_DEL_ROBOT"],
    }
    base.update(extra)
    return base


def _incidencia(regla, *facturas, categoria="HUMANA"):
    return {
        "regla": regla,
        "titulo": f"Título de {regla}",
        "tipo": "PORTAL",
        "categoria": categoria,
        "gravedad": "ALTA",
        "recomendacion": "Qué hacer.",
        "ocurrencias": [
            {"entidad": "MUTUAL SER EPS", "factura": f, "detalle": f"caso {f}", "evidencia": "foto"}
            for f in facturas
        ],
    }


def _resultado(facturas, incidencias=(), modo="revisar"):
    return {
        "bot": "mutual-responder",
        "version": 1,
        "entidad": "MUTUAL SER EPS",
        "modo": modo,
        "facturas": list(facturas),
        "incidencias": list(incidencias),
    }


def test_la_factura_se_escribe_de_una_sola_forma():
    assert envios_factura.factura_canonica("HUS572027") == F1
    assert envios_factura.factura_canonica("572027") == F1
    assert envios_factura.factura_canonica(" hus0000572027 ") == F1
    assert envios_factura.facturas_pedidas({"facturas": "HUS572544, 572525,HUS0000572544"}) == [
        F2,
        F3,
    ]
    assert envios_factura.facturas_pedidas({"todas": True}) == []


def test_al_encolar_la_revision_y_el_envio_queda_quien_autorizo(db):
    revision = _trabajo(db, {})
    hechas = envios_factura.al_encolar(
        db, revision, {"revisar": True, "facturas": f"{F1},{F2}"}, GESTOR, proceso_id=7
    )
    db.commit()
    assert hechas == [F1, F2]
    for f in (F1, F2):
        fila = _fila(db, f)
        assert (fila.estado, fila.en_curso, fila.trabajo_id, fila.proceso_id) == (
            "EN_REVISION",
            1,
            revision.id,
            7,
        )
        assert fila.autorizado_por is None, "revisar no es autorizar nada"
    # El envío de UNA factura, con «Enviar sin Nota de Ajuste»: queda quién y cuándo.
    envio = _trabajo(db, {})
    envios_factura.al_encolar(
        db,
        envio,
        {"solo": "HUS572027", "finalizar": True, "sin_nota_de_ajuste": True},
        YESID,
    )
    db.commit()
    f1 = _fila(db, F1)
    assert (f1.estado, f1.autorizado_por, f1.sin_nota_de_ajuste) == ("EN_EJECUCION", YESID.email, 1)
    assert f1.autorizado_en is not None
    assert "solo para esta factura" in _historia(db, F1)[-1]
    # La otra factura no hereda nada (Yesid: «No debe heredarse automáticamente…»).
    f2 = _fila(db, F2)
    assert (f2.estado, f2.autorizado_por, f2.sin_nota_de_ajuste) == ("EN_REVISION", None, 0)


def test_un_bot_sin_estado_por_factura_no_anota_nada(db):
    t = TrabajoBotRecord(
        bot_id="dgh-responder", parametros="{}", pedido_por="x", estado="PENDIENTE"
    )
    db.add(t)
    db.commit()
    assert envios_factura.al_encolar(db, t, {"solo": F1}, GESTOR) == []
    assert db.query(EnvioFacturaRecord).count() == 0


def test_el_resultado_pone_cada_estado_y_deja_los_hallazgos_en_el_buzon(db):
    proceso = ProcesoEntradaRecord(
        codigo="PRC-PRUEBA",
        usuario_email=GESTOR.email,
        archivo_nombre="x.xlsx",
        archivo_sha256="0" * 64,
    )
    db.add(proceso)
    db.commit()
    t = _trabajo(db, {})
    envios_factura.al_encolar(
        db, t, {"revisar": True, "facturas": f"{F1},{F2},{F3}"}, GESTOR, proceso_id=proceso.id
    )
    db.commit()
    hecho = envios_factura.aplicar_resultado(
        db,
        _resultado(
            [
                _factura(
                    F1,
                    "EN_REVISION",
                    glosas=58,
                    llenadas=0,
                    bloqueadas=14,
                    valor=3986934,
                    reglas=["GLOSAS_BLOQUEADAS", "FACTURA_NO_ENCONTRADA", "ERROR_DEL_ROBOT"],
                ),
                _factura(F2, "PENDIENTE_DE_COMPROBACION", regla="FACTURA_NO_ENCONTRADA"),
                _factura(F3, "ERROR", estado_robot="ERROR", regla="ERROR_DEL_ROBOT"),
            ],
            [
                _incidencia("GLOSAS_BLOQUEADAS", F1),
                _incidencia("FACTURA_NO_ENCONTRADA", F2),
                _incidencia("ERROR_DEL_ROBOT", F3, categoria="CODIGO"),
            ],
        ),
        trabajo=t,
    )
    db.commit()
    assert hecho["estados"] == {"EN_REVISION": 1, "PENDIENTE_DE_COMPROBACION": 1, "ERROR": 1}
    f1 = _fila(db, F1)
    assert (f1.estado, f1.en_curso, f1.glosas, f1.bloqueadas, f1.valor) == (
        "EN_REVISION",
        0,
        58,
        14,
        3986934,
    )
    incidencias = {s.regla: s for s in db.query(SugerenciaRecord).filter_by(bot="mutual-responder")}
    assert set(incidencias) == {"GLOSAS_BLOQUEADAS", "FACTURA_NO_ENCONTRADA", "ERROR_DEL_ROBOT"}
    assert incidencias["ERROR_DEL_ROBOT"].categoria == "CODIGO"
    assert incidencias["GLOSAS_BLOQUEADAS"].factura == F1
    # En el historial del proceso queda qué hizo el robot con cada factura.
    del_proceso = (
        db.query(AuditLogRecord).filter_by(tabla="procesos_entrada", registro_id=proceso.id).all()
    )
    assert any(e.accion == "ROBOT" and F2 in e.detalle for e in del_proceso)


def test_enviada_sin_evidencia_no_se_da_por_enviada(db):
    """G-48: «No declares enviada una factura sin evidencia verificable»."""
    envios_factura.aplicar_resultado(
        db, _resultado([_factura(F1, "ENVIADA", estado_robot="OK")], modo="enviar")
    )
    db.commit()
    fila = _fila(db, F1)
    assert fila.estado == "PENDIENTE_DE_COMPROBACION" and fila.enviada_en is None
    assert "foto del aviso" in fila.explicacion


def test_una_revision_que_ya_no_la_encuentra_no_le_quita_el_enviada(db):
    envios_factura.aplicar_resultado(
        db,
        _resultado(
            [
                _factura(
                    F1,
                    "ENVIADA",
                    estado_robot="OK",
                    evidencia=[
                        r"D:\USUARIO CARTERA\Documents\MUTUAL SER 06-11-2026\EVIDENCIA\HUS0000572027_cierre.pdf"
                    ],
                    sin_nota_de_ajuste={"usuario": "CARTERA", "hora": "06/11/2026 15:02:11"},
                )
            ],
            modo="enviar",
        ),
    )
    db.commit()
    fila = _fila(db, F1)
    assert fila.estado == "ENVIADA" and fila.enviada_en is not None
    assert "usuario de Windows CARTERA, 06/11/2026 15:02:11" in _historia(db, F1)[-1]
    assert "HUS0000572027_cierre.pdf" in _historia(db, F1)[-1]
    # Una revisión posterior: el portal ya no la tiene pendiente.
    t = _trabajo(db, {})
    envios_factura.al_encolar(db, t, {"revisar": True, "solo": F1}, GESTOR)
    envios_factura.aplicar_resultado(
        db,
        _resultado(
            [
                _factura(
                    F1,
                    "PENDIENTE_DE_COMPROBACION",
                    estado_robot="ERROR",
                    regla="FACTURA_NO_ENCONTRADA",
                )
            ]
        ),
        trabajo=t,
    )
    db.commit()
    fila = _fila(db, F1)
    assert fila.estado == "ENVIADA" and fila.en_curso == 0
    assert "ya no la tiene pendiente" in _historia(db, F1)[-1]
    # Y lo que dice la pantalla es de la factura enviada, no de la cola.
    assert fila.explicacion.startswith("Enviada con la foto del aviso del portal")


def _buzon(db, regla):
    return (
        db.query(SugerenciaRecord)
        .filter_by(huella=buzon.huella("mutual-responder", regla))
        .one_or_none()
    )


def _casos(fila):
    return sorted(o["factura"] for o in json.loads(fila.detalle_json)["ocurrencias"])


def test_el_buzon_por_factura_suma_quita_verifica_y_reabre(db):
    bloq = ["GLOSAS_BLOQUEADAS", "ERROR_DEL_ROBOT"]
    aplicar = envios_factura.aplicar_resultado
    # 1. La 572027 tiene glosas bloqueadas.
    aplicar(
        db,
        _resultado(
            [_factura(F1, "EN_REVISION", reglas=bloq)], [_incidencia("GLOSAS_BLOQUEADAS", F1)]
        ),
    )
    db.commit()
    assert _casos(_buzon(db, "GLOSAS_BLOQUEADAS")) == [F1]
    # 2. Otra corrida, solo con la 572525: se SUMA (no reemplaza la de la 572027).
    aplicar(
        db,
        _resultado(
            [_factura(F3, "EN_REVISION", reglas=bloq)], [_incidencia("GLOSAS_BLOQUEADAS", F3)]
        ),
    )
    db.commit()
    fila = _buzon(db, "GLOSAS_BLOQUEADAS")
    assert _casos(fila) == [F1, F3] and fila.ocurrencias == 2
    # 3. Una corrida de la 572544, que no tiene nada, no toca los casos de las otras.
    aplicar(db, _resultado([_factura(F2, "PENDIENTE_DE_AUTORIZACION", reglas=bloq)]))
    db.commit()
    assert _casos(_buzon(db, "GLOSAS_BLOQUEADAS")) == [F1, F3]
    # 4. Se marca resuelta y el robot vuelve a mirar las dos: ya no están → VERIFICADA.
    fila.estado = "RESUELTA"
    db.commit()
    aplicar(
        db,
        _resultado(
            [
                _factura(F1, "PENDIENTE_DE_AUTORIZACION", reglas=bloq),
                _factura(F3, "PENDIENTE_DE_AUTORIZACION", reglas=bloq),
            ]
        ),
    )
    db.commit()
    fila = _buzon(db, "GLOSAS_BLOQUEADAS")
    assert fila.estado == "VERIFICADA" and fila.ocurrencias == 0
    assert "volvió a mirar HUS0000572027, HUS0000572525 y ya no la encontró" in fila.nota_admin
    # 5. Vuelve a aparecer en la 572027: se reabre.
    aplicar(
        db,
        _resultado(
            [_factura(F1, "EN_REVISION", reglas=bloq)], [_incidencia("GLOSAS_BLOQUEADAS", F1)]
        ),
    )
    db.commit()
    fila = _buzon(db, "GLOSAS_BLOQUEADAS")
    assert fila.estado == "ABIERTA" and "se reabrió" in fila.nota_admin
    # 6. Una regla que no se miró en esa factura no prueba nada (la revisión no
    #    pulsa ENVIAR, así que no sabe si el portal sigue pidiendo la nota).
    aplicar(
        db,
        _resultado(
            [
                _factura(
                    F2,
                    "PENDIENTE_DE_AUTORIZACION",
                    estado_robot="ERROR",
                    regla="PIDE_NOTA_DE_AJUSTE",
                    reglas=["PIDE_NOTA_DE_AJUSTE"],
                )
            ],
            [_incidencia("PIDE_NOTA_DE_AJUSTE", F2)],
            modo="enviar",
        ),
    )
    aplicar(db, _resultado([_factura(F2, "PENDIENTE_DE_AUTORIZACION", reglas=bloq)]))
    db.commit()
    assert _casos(_buzon(db, "PIDE_NOTA_DE_AJUSTE")) == [F2]
    assert _buzon(db, "PIDE_NOTA_DE_AJUSTE").estado == "ABIERTA"


def test_lo_descartado_se_queda_descartado(db):
    aplicar = envios_factura.aplicar_resultado
    aplicar(
        db,
        _resultado(
            [_factura(F1, "ERROR", regla="ERROR_DEL_ROBOT")],
            [_incidencia("ERROR_DEL_ROBOT", F1, categoria="CODIGO")],
        ),
    )
    db.commit()
    fila = _buzon(db, "ERROR_DEL_ROBOT")
    fila.estado = "DESCARTADA"
    db.commit()
    aplicar(db, _resultado([_factura(F1, "PENDIENTE_DE_AUTORIZACION")]))
    db.commit()
    assert _buzon(db, "ERROR_DEL_ROBOT").estado == "DESCARTADA"


def test_si_el_trabajo_termina_sin_decir_nada(db):
    # La 572027 se estaba ENVIANDO: no se sabe si salió.
    envio = _trabajo(db, {})
    envios_factura.al_encolar(db, envio, {"solo": F1, "finalizar": True}, YESID)
    # La 572544 estaba PENDIENTE_DE_AUTORIZACION y se estaba revisando otra vez.
    envios_factura.aplicar_resultado(db, _resultado([_factura(F2, "PENDIENTE_DE_AUTORIZACION")]))
    revision = _trabajo(db, {})
    envios_factura.al_encolar(db, revision, {"revisar": True, "facturas": f"{F2},{F3}"}, GESTOR)
    db.commit()
    envio.estado = "ERROR"
    envio.error = "El bot terminó con código 1"
    revision.estado = "ERROR"
    revision.error = "El bot terminó con código 1"
    db.commit()
    envios_factura.al_terminar(db, envio, "sin la línea del resultado")
    envios_factura.al_terminar(db, revision, "")
    f1, f2, f3 = _fila(db, F1), _fila(db, F2), _fila(db, F3)
    assert f1.estado == "PENDIENTE_DE_COMPROBACION" and "no se sabe si salió" in f1.explicacion
    assert f2.estado == "PENDIENTE_DE_AUTORIZACION", "vuelve a como estaba"
    assert f3.estado == "ERROR" and "no terminó" in f3.explicacion
    assert all(f.en_curso == 0 for f in (f1, f2, f3))
    # Que el robot se cayó va al buzón como corrección de código.
    assert _casos(_buzon(db, "ERROR_DEL_ROBOT")) == sorted([F1, F2, F3])


def test_si_se_cancela_la_primera_revision_no_queda_rastro_falso(db):
    t = _trabajo(db, {}, estado="PENDIENTE")
    envios_factura.al_encolar(db, t, {"revisar": True, "solo": F1}, GESTOR)
    db.commit()
    t.estado = "CANCELADO"
    db.commit()
    envios_factura.al_cancelar(db, t)
    assert db.query(EnvioFacturaRecord).count() == 0
    assert _buzon(db, "ERROR_DEL_ROBOT") is None, "cancelar no es un error del robot"


def test_un_envio_cancelado_en_la_cola_no_se_toco_y_no_queda_autorizado(db):
    """Si se cancela antes de que el agente lo tome, el robot nunca empezó: decir «no
    se sabe si salió» sería falso."""
    envios_factura.aplicar_resultado(db, _resultado([_factura(F1, "PENDIENTE_DE_AUTORIZACION")]))
    t = _trabajo(db, {}, estado="PENDIENTE")
    envios_factura.al_encolar(
        db, t, {"solo": F1, "finalizar": True, "sin_nota_de_ajuste": True}, YESID
    )
    db.commit()
    assert _fila(db, F1).autorizado_por == YESID.email
    t.estado = "CANCELADO"
    db.commit()
    envios_factura.al_cancelar(db, t)
    fila = _fila(db, F1)
    assert fila.estado == "PENDIENTE_DE_AUTORIZACION" and fila.en_curso == 0
    assert "no se tocó nada en el portal" in fila.explicacion
    assert (fila.autorizado_por, fila.autorizado_en, fila.sin_nota_de_ajuste) == (None, None, 0)
    assert any("autorizó el envío" in h for h in _historia(db, F1)), "la historia lo conserva"
    # Si el agente ya lo había tomado, sí puede haber salido.
    t2 = _trabajo(db, {}, estado="RECLAMADO")
    t2.reclamado_en = t2.creado_en
    envios_factura.al_encolar(db, t2, {"solo": F1, "finalizar": True}, YESID)
    db.commit()
    t2.estado = "CANCELADO"
    db.commit()
    envios_factura.al_cancelar(db, t2)
    assert _fila(db, F1).estado == "PENDIENTE_DE_COMPROBACION"


def test_al_terminar_lee_la_linea_del_registro_si_el_robot_no_aviso_directo(db):
    t = _trabajo(db, {})
    envios_factura.al_encolar(db, t, {"revisar": True, "solo": F1}, GESTOR)
    db.commit()
    linea = "RESULTADO_BOT " + json.dumps(
        _resultado([_factura(F1, "PENDIENTE_DE_AUTORIZACION", glosas=3)]), ensure_ascii=False
    )
    t.estado = "TERMINADO"
    envios_factura.al_terminar(db, t, f"[1/1] HUS0000572027\n{linea}\nERROR: nada\n")
    fila = _fila(db, F1)
    assert (fila.estado, fila.en_curso, fila.glosas) == ("PENDIENTE_DE_AUTORIZACION", 0, 3)


def test_la_linea_del_resultado_se_lee_con_cuidado():
    assert envios_factura.extraer_resultado("") is None
    assert envios_factura.extraer_resultado("RESULTADO_BOT {no es json") is None
    assert envios_factura.extraer_resultado('RESULTADO_BOT {"bot": "x"}') is None
    dos = 'RESULTADO_BOT {"facturas": [1]}\nRESULTADO_BOT {"facturas": [2]}'
    assert envios_factura.extraer_resultado(dos) == {"facturas": [2]}


def test_un_resultado_que_no_sirve_se_rechaza(db):
    with pytest.raises(envios_factura.ResultadoInvalido):
        envios_factura.aplicar_resultado(db, {"bot": "otro-bot", "facturas": []})
    with pytest.raises(envios_factura.ResultadoInvalido):
        envios_factura.aplicar_resultado(
            db, {"bot": "mutual-responder", "facturas": [{"estado": "OK"}]}
        )
    # Un estado que no existe, o «en ejecución» dicho por el robot, es un error.
    envios_factura.aplicar_resultado(db, _resultado([_factura(F1, "INVENTADO")]))
    assert _fila(db, F1).estado == "ERROR"


def test_la_evidencia_se_guarda_en_el_motor(db, tmp_path, monkeypatch):
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path))
    fila = envios_factura.guardar_evidencia(
        db, factura="HUS572027", nombre="HUS0000572027_cierre.pdf", contenido=b"%PDF-1.4 aviso"
    )
    db.commit()
    assert fila.factura == F1
    guardado = fila.evidencia_archivo
    assert guardado.startswith(str(tmp_path)) and guardado.endswith("HUS0000572027_cierre.pdf")
    assert open(guardado, "rb").read() == b"%PDF-1.4 aviso"
    assert envios_factura.como_dict(fila, {})["evidencia_en_el_motor"] is True
    with pytest.raises(envios_factura.ResultadoInvalido, match="PDF"):
        envios_factura.guardar_evidencia(db, factura=F1, nombre="x.png", contenido=b"\x89PNG")
    with pytest.raises(envios_factura.ResultadoInvalido, match="factura"):
        envios_factura.guardar_evidencia(db, factura="../../x", nombre="x.pdf", contenido=b"%PDF-")


# ── P-192: la factura enviada completa deja radicadas sus glosas ─────────────


def _glosa(db, factura, **extra):
    from app.models.db import GlosaRecord

    datos = dict(
        eps="MUTUAL SER EPS",
        paciente="N/A",
        factura=factura,
        valor_objetado=100000,
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
    )
    datos.update(extra)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


class TestEnviadaCompletaDejaRadicadasSusGlosas:
    """P-192 (Yesid, 09-12-2026, G-73): «Sí, cuando quedó enviada completa»."""

    FOTO = ["C:\\\\motor\\\\evidencia\\\\HUS0000572027_aviso.pdf"]

    def test_las_glosas_de_la_factura_quedan_radicadas_con_la_fecha(self, db):
        a, b = _glosa(db, F1), _glosa(db, "HUS572027")  # la misma factura, escrita corta
        otra = _glosa(db, F2)
        hecho = envios_factura.aplicar_resultado(
            db, _resultado([_factura(F1, "ENVIADA", evidencia=self.FOTO)], modo="enviar")
        )
        db.commit()
        assert hecho["glosas_radicadas"] == 2
        for g in (a, b):
            db.refresh(g)
            assert g.workflow_state == "RADICADA_EN_EPS"
            assert g.radicado_en is not None
            assert "enviada completa" in g.nota_workflow
        db.refresh(otra)
        assert otra.workflow_state == "RESPONDIDA" and otra.radicado_en is None
        rastro = db.query(AuditLogRecord).filter_by(accion="MARCAR_RADICADA").all()
        assert {r.registro_id for r in rastro} == {a.id, b.id}
        assert all("HUS0000572027_aviso.pdf" in r.detalle for r in rastro)

    def test_enviada_parcialmente_no_las_toca(self, db):
        g = _glosa(db, F1)
        envios_factura.aplicar_resultado(
            db,
            _resultado([_factura(F1, "ENVIADA_PARCIALMENTE", evidencia=self.FOTO)], modo="enviar"),
        )
        db.commit()
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA" and g.radicado_en is None

    def test_sin_la_foto_no_las_toca(self, db):
        g = _glosa(db, F1)
        envios_factura.aplicar_resultado(db, _resultado([_factura(F1, "ENVIADA")], modo="enviar"))
        db.commit()
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA" and g.radicado_en is None

    def test_la_ya_radicada_conserva_su_fecha_y_la_cerrada_no_se_toca(self, db):
        from datetime import datetime, timezone

        antes = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)
        ya = _glosa(db, F1, workflow_state="RADICADA_EN_EPS", radicado_en=antes)
        anulada = _glosa(db, F1, estado="ANULADA", workflow_state="ANULADA")
        hecho = envios_factura.aplicar_resultado(
            db, _resultado([_factura(F1, "ENVIADA", evidencia=self.FOTO)], modo="enviar")
        )
        db.commit()
        assert hecho["glosas_radicadas"] == 0
        db.refresh(ya)
        db.refresh(anulada)
        assert ya.radicado_en.replace(tzinfo=timezone.utc) == antes
        assert anulada.workflow_state == "ANULADA" and anulada.radicado_en is None

    def test_varias_facturas_se_buscan_de_una_vez(self, db, monkeypatch):
        """Pilar 3: las glosas de todas las facturas enviadas se buscan juntas, no una
        consulta por factura; y «…1572027» termina igual que «572027», pero no es ella."""
        a, b = _glosa(db, F1), _glosa(db, F2)
        vecina = _glosa(db, "HUS1572027")
        consultas = []
        real = envios_factura._dejar_radicadas_sus_glosas

        def contar(*args, **kwargs):
            consultas.append(sorted(args[1]))
            return real(*args, **kwargs)

        monkeypatch.setattr(envios_factura, "_dejar_radicadas_sus_glosas", contar)
        hecho = envios_factura.aplicar_resultado(
            db,
            _resultado(
                [
                    _factura(F1, "ENVIADA", evidencia=self.FOTO),
                    _factura(F2, "ENVIADA", evidencia=["aviso_2.png"]),
                ],
                modo="enviar",
            ),
        )
        db.commit()
        assert consultas == [sorted([F1, F2])]
        assert hecho["glosas_radicadas"] == 2
        for g in (a, b):
            db.refresh(g)
            assert g.workflow_state == "RADICADA_EN_EPS"
        db.refresh(b)
        assert "aviso_2.png" in b.nota_workflow
        db.refresh(vecina)
        assert vecina.workflow_state == "RESPONDIDA" and vecina.radicado_en is None
