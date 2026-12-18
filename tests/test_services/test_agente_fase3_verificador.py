"""Fase 3 del agente de IA (17-12-2026): el verificador del borrador y el cuestionario de
faltantes.

Criterio de salida del prompt maestro: el verificador bloquea borradores con citas
falsas, contradicciones, valores errados o afirmaciones sin soporte, y el auditor ve una
lista accionable de lo que falta. Y la regla de la casa: el agente nunca deja plata
aceptada (MG-25).
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import AgenteTrabajoRecord, GlosaRecord, UsuarioRecord
from app.services.agente import consulta, faltantes, informe, orquestador, verificador
from app.services.agente.modelos import ConceptoLeido, Falta, FacturaLeida, GlosaLeida
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
COORDINACION = "coordinacion@prueba.local"
OTRA = "otra@prueba.local"
PACIENTE = "JUAN PEREZ GOMEZ"


# ─── El verificador, solo ────────────────────────────────────────────────────────


def _glosa(**kw):
    datos = dict(glosa_id=1, causales=["CL0101"], familia="CL", valor_objetado=120000.0)
    datos.update(kw)
    return GlosaLeida(**datos)


def _factura():
    return FacturaLeida(
        conceptos=[ConceptoLeido(valor_objetado=70000.0), ConceptoLeido(valor_objetado=50000.0)],
        total_objetado_conceptos=120000.0,
    )


def _verificar(dictamen, *, validacion=None, glosa=None, inventadas=None, aceptado=0.0):
    return verificador.verificar(
        borrador={"dictamen": dictamen, "valor_aceptado": aceptado},
        glosa=glosa or _glosa(),
        factura=_factura(),
        validacion=validacion or {"veredicto": "LISTO", "citas": [{"hallado": True}]},
        citas_inventadas=inventadas,
    )


def test_un_borrador_limpio_no_tiene_bloqueos():
    r = _verificar("<p>La glosa por valor de $ 120.000 no procede.</p>")
    assert r == {"bloqueos": [], "advertencias": []}


@pytest.mark.parametrize(
    "kw, palabra",
    [
        ({"validacion": {"veredicto": "NO_LISTO", "motivos": [1], "citas": []}}, "NO LISTO"),
        ({"inventadas": [{"articulo": "450", "norma": "LEY 1438 DE 2011"}]}, "450"),
        ({"aceptado": 50000.0}, "MG-25"),
    ],
)
def test_lo_que_bloquea(kw, palabra):
    r = _verificar("<p>La glosa no procede.</p>", **kw)
    assert any(palabra in b for b in r["bloqueos"]), r


def test_el_valor_objetado_mal_dicho_bloquea():
    r = _verificar("<p>El valor objetado de $ 150.000 no procede.</p>")
    assert r["bloqueos"] and "$ 150.000" in r["bloqueos"][0]
    # El de un concepto sí es un valor de la glosa.
    assert _verificar("<p>Glosado por valor de $ 70.000.</p>")["bloqueos"] == []


@pytest.mark.parametrize("escrito", ["$1.234.567", "$ 1.234.568", "$ 1.234.567,89"])
def test_con_centavos_vale_la_cifra_truncada_o_redondeada(escrito):
    """18-12-2026: una glosa de $ 1.234.567,89. El motor la escribe truncada
    (`dictamen_directo`) o redondeada (`copy_calido`): ninguna de las dos es un valor
    inventado, y no frena ni avisa."""
    glosa = _glosa(valor_objetado=1234567.89)
    r = verificador.verificar(
        borrador={"dictamen": f"<p>El valor objetado de {escrito} no procede.</p>"},
        glosa=glosa,
        factura=FacturaLeida(
            conceptos=[ConceptoLeido(valor_objetado=1234567.89)],
            total_objetado_conceptos=1234567.89,
        ),
        validacion={"veredicto": "LISTO", "citas": [{"hallado": True}]},
    )
    assert r == {"bloqueos": [], "advertencias": []}
    # Lo que no es ni lo uno ni lo otro sigue frenando.
    otra = verificador.verificar(
        borrador={"dictamen": "<p>El valor objetado de $ 1.234.000 no procede.</p>"},
        glosa=glosa,
        factura=None,
        validacion={"veredicto": "LISTO", "citas": [{"hallado": True}]},
    )
    assert otra["bloqueos"] and "$ 1.234.000" in otra["bloqueos"][0]


def test_lo_que_solo_advierte():
    r = _verificar("<p>Se pagó $ 999.999. Paciente con C.C. 1.098.765.432, celular 3001234567.</p>")
    assert r["bloqueos"] == []
    assert any("$ 999.999" in a for a in r["advertencias"])
    assert any("documento o de teléfono" in a for a in r["advertencias"])
    sin_citas = _verificar("<p>La glosa no procede.</p>", validacion={"veredicto": "LISTO"})
    assert any("página" in a for a in sin_citas["advertencias"])
    tarifa = _verificar(
        "<p>La glosa no procede.</p>",
        validacion={"veredicto": "LISTO"},
        glosa=_glosa(causales=["TA0201"], familia="TA"),
    )
    assert tarifa["advertencias"] == []


def test_el_cuestionario_pone_primero_lo_que_bloquea():
    preguntas = informe.cuestionario(
        [
            Falta(tipo="soporte", descripcion="avisa", bloquea=False, donde_conseguirlo="x"),
            Falta(tipo="dato", descripcion="bloquea", bloquea=True, donde_conseguirlo="y"),
        ]
    )
    assert [(p["n"], p["pregunta"], p["bloquea"]) for p in preguntas] == [
        (1, "bloquea", True),
        (2, "avisa", False),
    ]


# ─── El flujo ────────────────────────────────────────────────────────────────────


@pytest.fixture
def Sesion(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'fase3.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    fabrica = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    s = fabrica()
    s.add_all(
        [
            UsuarioRecord(
                email=COORDINACION,
                nombre="Coordinación",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=OTRA, nombre="Otra", rol="AUDITOR", activo=1, must_change_password=0
            ),
        ]
    )
    s.commit()
    s.close()
    yield fabrica
    eng.dispose()


def _usuario(Sesion, email=COORDINACION):
    s = Sesion()
    try:
        u = s.query(UsuarioRecord).filter(UsuarioRecord.email == email).one()
        s.expunge(u)
        return u
    finally:
        s.close()


def _crear_glosa(Sesion, **kw) -> int:
    campos = dict(
        eps="ENTIDAD FICTICIA",
        paciente=PACIENTE,
        factura="HUS000123456",
        codigo_glosa="CL0101",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        texto_glosa_original="CL0101 PERTINENCIA: NO SE JUSTIFICA LA ESTANCIA.",
        auditor_email=COORDINACION,
        fecha_radicacion_factura=datetime(2026, 11, 2, tzinfo=timezone.utc),
        fecha_recepcion=datetime(2026, 11, 10, tzinfo=timezone.utc),
    )
    campos.update(kw)
    s = Sesion()
    try:
        g = GlosaRecord(**campos)
        s.add(g)
        s.commit()
        return g.id
    finally:
        s.close()


def _soportes(monkeypatch, total=2):
    monkeypatch.setattr(
        orquestador,
        "revisar_soportes",
        lambda _db, _g: {
            "estado": "listo",
            "total": total,
            "exigidos": 1,
            "citados": 0,
            "exige": [],
            "tipos": ["historia_clinica"] if total else [],
            "construyendo": False,
            "motivo": None,
            "sin_servidor": None,
        },
    )


def _analisis(monkeypatch, *, no_listo=False, aceptado=0.0):
    llamadas = []

    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        llamadas.append(1)
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = RESPUESTA
        g.modelo_ia = "modelo-de-prueba"
        g.valor_aceptado = aceptado
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            g,
            SimpleNamespace(
                bloqueado_para_radicar=no_listo,
                motivos_bloqueo=["Un freno del motor."] if no_listo else [],
                faltan_datos=[],
                soportes_citados={
                    "citas": [
                        {
                            "documento": "la historia clínica",
                            "archivo": "HC.pdf",
                            "pagina": 2,
                            "hallado": True,
                        }
                    ]
                },
            ),
            RESPUESTA,
        )
        return {"glosa_id": glosa_id, "soportes_leidos": 1}

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
    return llamadas


def _preparar(Sesion, gid):
    s = Sesion()
    try:
        return asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion)))
    finally:
        s.close()


def _leer(Sesion, gid):
    s = Sesion()
    try:
        g = s.get(GlosaRecord, gid)
        s.expunge(g)
        return g
    finally:
        s.close()


def test_un_borrador_no_listo_queda_para_corregir_y_no_para_liberar(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _soportes(monkeypatch)
    _analisis(monkeypatch, no_listo=True)

    res = _preparar(Sesion, gid)

    resultado = res["resultado"]
    assert res["estado"] == "lista_para_revision"
    assert resultado["borrador_listo"] is False
    assert res["riesgo"] == "alto"
    assert "NO SE PUEDE LIBERAR TODAVÍA" in resultado["resumen"]
    assert resultado["cuestionario"][0]["bloquea"] is True
    g = _leer(Sesion, gid)
    assert g.workflow_state == ESTADO_CUARENTENA
    assert g.nota_workflow.startswith("NO LIBERAR TODAVÍA")


def test_el_agente_no_deja_plata_aceptada(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _soportes(monkeypatch)
    _analisis(monkeypatch, aceptado=50000.0)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "lista_para_revision"
    assert float(_leer(Sesion, gid).valor_aceptado or 0) == 0.0
    assert any("MG-25" in f["descripcion"] for f in res["resultado"]["faltantes"])
    assert res["resultado"]["borrador_listo"] is False


# ─── Contestar el cuestionario ───────────────────────────────────────────────────


def test_contestar_lo_que_faltaba_vuelve_a_preparar_la_glosa(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _soportes(monkeypatch, total=0)
    llamadas = _analisis(monkeypatch)

    primero = _preparar(Sesion, gid)
    assert primero["estado"] == "sin_soportes"
    assert primero["resultado"]["cuestionario"]
    trabajo_id = primero["resultado"]["trabajo_id"]
    assert llamadas == []

    _soportes(monkeypatch, total=2)
    s = Sesion()
    try:
        salida = asyncio.run(
            faltantes.responder(
                s,
                _usuario(Sesion),
                trabajo_id,
                [{"n": 1, "conseguido": True, "respuesta": f"Subí la historia de {PACIENTE}"}],
            )
        )
    finally:
        s.close()

    assert salida["estado"] == "contestado"
    assert salida["nuevo"]["estado"] == "lista_para_revision"
    assert len(llamadas) == 1
    s = Sesion()
    try:
        viejo = s.get(AgenteTrabajoRecord, trabajo_id)
        assert viejo.estado == "OMITIDO" and viejo.error_codigo is None
        guardado = json.loads(viejo.resultado_json)["respuestas_del_auditor"]
        assert guardado == [
            {"n": 1, "conseguido": True, "nota": "[la nota nombraba al paciente: no se guardó]"}
        ]
        assert "PEREZ" not in viejo.resultado_json
    finally:
        s.close()


def test_no_se_contesta_lo_que_no_espera_datos_ni_lo_ajeno(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _soportes(monkeypatch)
    _analisis(monkeypatch)
    res = _preparar(Sesion, gid)
    trabajo_id = res["resultado"]["trabajo_id"]
    s = Sesion()
    try:
        with pytest.raises(faltantes.NoEsperaDatos):
            asyncio.run(faltantes.responder(s, _usuario(Sesion), trabajo_id, []))
        with pytest.raises(consulta.SinPermiso):
            asyncio.run(faltantes.responder(s, _usuario(Sesion, OTRA), trabajo_id, []))
        with pytest.raises(consulta.TrabajoNoEncontrado):
            asyncio.run(faltantes.responder(s, _usuario(Sesion), 999999, []))
    finally:
        s.close()


#: Las rutas POST del agente que llaman a la IA. Las de la aprobación y la radicación
#: (Fase 4) no la llaman y contestan enseguida: el token sale en la misma respuesta.
LLAMAN_A_LA_IA = {
    "/agente/bandeja/siguiente",
    "/agente/bandeja/preparar/{glosa_id:int}",
    "/agente/trabajos/{trabajo_id:int}/responder-faltantes",
}


def test_las_rutas_post_que_llaman_a_la_ia_corren_por_detras():
    from app.api.routers.agente_bandeja import router as bandeja
    from app.api.routers.agente_trabajos import router as trabajos
    from app.core.por_detras import RUTAS_SIEMPRE_POR_DETRAS

    rutas = [
        r
        for router in (bandeja, trabajos)
        for r in router.routes
        if "POST" in getattr(r, "methods", set())
    ]
    assert LLAMAN_A_LA_IA <= {r.path for r in rutas}
    for r in rutas:
        ejemplo = r.path.replace("{glosa_id:int}", "12").replace("{trabajo_id:int}", "34")
        por_detras = bool(RUTAS_SIEMPRE_POR_DETRAS["POST"].match(ejemplo))
        assert por_detras == (r.path in LLAMAN_A_LA_IA), r.path
    # Las de solo mirar no corren por detrás.
    assert not RUTAS_SIEMPRE_POR_DETRAS["POST"].match("/agente/trabajos/34")
