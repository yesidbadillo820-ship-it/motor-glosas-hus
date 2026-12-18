"""Fase 5 del agente de IA (17-12-2026): la pantalla y las métricas sin datos de pacientes.

Criterio de salida del prompt maestro: el flujo es usable por Cartera sin consola y las
métricas permiten comparar con el proceso manual. Aquí se prueba lo que la pantalla lee
(la lista de trabajos de cada quien, las diferencias entre el borrador del agente y el
escrito de ahora, y las métricas) y que nada de eso trae al paciente.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import (
    AgenteAprobacionRecord,
    AgentePasoRecord,
    AgenteTrabajoRecord,
    AuditLogRecord,
    DictamenVersionRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services.agente import aprobacion, consulta, huella, metricas, orquestador

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
COORDINACION = "coordinacion@prueba.local"
GESTORA = "gestora@prueba.local"
PACIENTE = "JUAN PEREZ GOMEZ"
AHORA = datetime(2026, 12, 17, 20, 0, tzinfo=timezone.utc)
RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def Sesion(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTE_MODO", raising=False)
    eng = create_engine(
        f"sqlite:///{tmp_path / 'fase5.db'}",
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
                email=GESTORA, nombre="Gestora", rol="AUDITOR", activo=1, must_change_password=0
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


def _glosa(s, **kw) -> GlosaRecord:
    campos = dict(
        eps="ENTIDAD FICTICIA",
        paciente=PACIENTE,
        factura="HUS000123456",
        codigo_glosa="CL0101",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        estado="RADICADA",
        workflow_state="PENDIENTE_APROBACION_HUMANA",
        auditor_email=COORDINACION,
        dictamen=RESPUESTA,
        fecha_recepcion=AHORA - timedelta(days=10),
    )
    campos.update(kw)
    g = GlosaRecord(**campos)
    s.add(g)
    s.flush()
    return g


def _trabajo(s, g, estado, *, resultado=None, minutos=3, **kw) -> AgenteTrabajoRecord:
    inicio = AHORA - timedelta(days=1)
    t = AgenteTrabajoRecord(
        glosa_id=g.id,
        modo="asistido",
        estado=estado,
        activo=0,
        iniciado_en=inicio,
        terminado_en=inicio + timedelta(minutes=minutos),
        resultado_json=json.dumps(resultado or {}),
        **kw,
    )
    s.add(t)
    s.flush()
    return t


# ─── Las métricas ────────────────────────────────────────────────────────────────


def _datos_para_metricas(Sesion) -> dict:
    s = Sesion()
    try:
        g1, g2, g3 = _glosa(s), _glosa(s, factura="HUS000999"), _glosa(s, factura="HUS000777")
        h1 = huella.del_contenido(g1)
        t1 = _trabajo(
            s,
            g1,
            "APROBADO_PARA_RADICAR",
            resultado={"borrador_huella": h1, "borrador_listo": True},
        )
        t2 = _trabajo(
            s,
            g2,
            "APROBADO_PARA_RADICAR",
            resultado={"borrador_huella": "x" * 64, "bloqueos": 2},
            minutos=9,
        )
        t3 = _trabajo(s, g3, "ESPERANDO_DATOS", error_codigo="SIN_SOPORTES", minutos=1)
        _trabajo(s, g3, "BLOQUEADO", error_codigo="RECHAZADO_POR_HUMANO", minutos=5)
        for t, ms, estado in ((t1, 120, "ok"), (t1, 900, "ok"), (t2, 300, "error"), (t3, 50, "ok")):
            s.add(
                AgentePasoRecord(
                    trabajo_id=t.id,
                    orden=1,
                    herramienta="leer_glosa" if ms < 200 else "redactar_dictamen",
                    estado=estado,
                    duracion_ms=ms,
                )
            )
        for t, g, igual, carga in ((t1, g1, 0, h1), (t2, g2, 1, huella.del_contenido(g2))):
            s.add(
                AgenteAprobacionRecord(
                    trabajo_id=t.id,
                    glosa_id=g.id,
                    accion="liberar_borrador",
                    estado="usada",
                    aprobado_por=COORDINACION,
                    aprobado_en=t.terminado_en + timedelta(minutes=30),
                    usada_en=AHORA - timedelta(hours=2),
                    payload_hash=carga,
                    igual=igual,
                )
            )
        s.add(
            AgenteAprobacionRecord(
                trabajo_id=t3.id,
                glosa_id=g3.id,
                accion="liberar_borrador",
                estado="rechazada",
                aprobado_por=COORDINACION,
                motivo_rechazo=f"No sirve para {PACIENTE}",
            )
        )
        # Una glosa respondida a mano en el periodo, 4 días después de recibida.
        g4 = _glosa(s, factura="HUS000444", fecha_recepcion=AHORA - timedelta(days=6))
        s.add(
            AuditLogRecord(
                usuario_email=GESTORA,
                accion="WORKFLOW",
                tabla="historial",
                registro_id=g4.id,
                campo="workflow_state",
                valor_nuevo="RESPONDIDA",
                timestamp=AHORA - timedelta(days=2),
            )
        )
        s.commit()
        return {"t1": t1.id, "t2": t2.id}
    finally:
        s.close()


def test_las_metricas_cuentan_sin_datos_de_pacientes(Sesion):
    _datos_para_metricas(Sesion)
    s = Sesion()
    try:
        m = metricas.resumen(s, dias=30, ahora=AHORA)
    finally:
        s.close()
    tr = m["trabajos"]
    assert tr["total"] == 4
    assert tr["por_estado"] == {"APROBADO_PARA_RADICAR": 2, "BLOQUEADO": 1, "ESPERANDO_DATOS": 1}
    assert tr["por_motivo"] == {"SIN_SOPORTES": 1, "RECHAZADO_POR_HUMANO": 1}
    assert tr["esperando_datos"] == 1 and tr["con_borrador_listo"] == 1 and tr["con_bloqueos"] == 1
    assert m["tiempos"]["trabajo_segundos"]["n"] == 4
    assert m["tiempos"]["hasta_aprobar_minutos"]["mediana"] == 30.0
    herramientas = {h["herramienta"]: h for h in m["herramientas"]}
    assert herramientas["leer_glosa"]["veces"] == 2
    assert herramientas["redactar_dictamen"]["errores"] == 1
    ap = m["aprobaciones"]
    assert ap["aprobadas"] == 2 and ap["rechazadas"] == 1 and ap["aprobar_igual"] == 1
    # La segunda se aprobó con un escrito distinto del borrador que dejó el agente.
    assert ap["liberadas_con_huella_del_borrador"] == 2
    assert ap["corregidas_antes_de_aprobar"] == 1
    comp = m["comparacion"]
    assert comp["con_agente"]["glosas"] == 2 and comp["a_mano"]["glosas"] == 1
    assert comp["a_mano"]["mediana"] == 4.0
    texto = json.dumps(m, ensure_ascii=False)
    assert "PEREZ" not in texto and "HUS000" not in texto and "No sirve" not in texto


def test_las_metricas_de_un_periodo_sin_trabajos(Sesion):
    s = Sesion()
    try:
        m = metricas.resumen(s, dias=0, ahora=AHORA)
    finally:
        s.close()
    assert m["periodo"]["dias"] == 1
    assert m["trabajos"]["total"] == 0 and m["herramientas"] == []
    assert m["tiempos"]["trabajo_segundos"] == {"n": 0, "mediana": None, "p90": None}
    assert m["comparacion"]["con_agente"]["glosas"] == 0


# ─── La lista y las diferencias ──────────────────────────────────────────────────


def test_la_lista_trae_lo_de_cada_quien_y_sin_el_paciente(Sesion):
    s = Sesion()
    try:
        mia = _glosa(s, auditor_email=GESTORA)
        otra = _glosa(s, factura="HUS000999")
        _trabajo(s, mia, "ESPERANDO_APROBACION", resultado={"resumen": "Lista.", "bloqueos": 1})
        _trabajo(s, otra, "ESPERANDO_DATOS")
        s.commit()
    finally:
        s.close()

    def _listar(email, **kw):
        s = Sesion()
        try:
            return consulta.listar(s, _usuario(Sesion, email), **kw)
        finally:
            s.close()

    todos = _listar(COORDINACION)
    assert todos["total"] == 2
    gestora = _listar(GESTORA)
    assert [t["factura"] for t in gestora["trabajos"]] == ["HUS000123456"]
    (fila,) = gestora["trabajos"]
    assert fila["bloqueos"] == 1 and fila["resumen"] == "Lista."
    assert _listar(COORDINACION, grupo="esperando_datos")["total"] == 1
    assert "PEREZ" not in json.dumps(todos)
    with pytest.raises(ValueError):
        _listar(COORDINACION, grupo="inventado")


def test_las_diferencias_entre_el_borrador_y_el_escrito_de_ahora(Sesion):
    s = Sesion()
    try:
        g = _glosa(s)
        t = _trabajo(s, g, "APROBADO_PARA_RADICAR")
        s.add(
            DictamenVersionRecord(
                glosa_id=g.id,
                dictamen_html="<p>LA GLOSA NO PROCEDE POR LO QUE DICE LA HISTORIA.</p>",
                accion="AGENTE_BORRADOR",
                autor_email="agente-bandeja",
                creado_en=t.iniciado_en + timedelta(seconds=30),
            )
        )
        g.dictamen = "<p>LA GLOSA NO PROCEDE POR LO QUE DICE LA EPICRISIS FIRMADA.</p>"
        s.add(
            AgenteAprobacionRecord(
                trabajo_id=t.id,
                glosa_id=g.id,
                accion="liberar_borrador",
                estado="usada",
                aprobado_por=COORDINACION,
                payload_hash=huella.del_contenido(g),
            )
        )
        s.commit()
        tid = t.id
    finally:
        s.close()
    s = Sesion()
    try:
        d = consulta.diferencias(s, _usuario(Sesion), tid)
    finally:
        s.close()
    assert d["hay_borrador"] is True and d["igual"] is False
    assert d["quitadas"] == 1 and d["agregadas"] == 2
    assert d["cambios"] == [{"tipo": "cambio", "antes": "HISTORIA.", "ahora": "EPICRISIS FIRMADA."}]
    assert d["es_el_aprobado"] is True


def test_sin_la_version_del_agente_no_hay_con_que_comparar(Sesion):
    s = Sesion()
    try:
        g = _glosa(s)
        tid = _trabajo(s, g, "ESPERANDO_APROBACION").id
        s.commit()
    finally:
        s.close()
    s = Sesion()
    try:
        d = consulta.diferencias(s, _usuario(Sesion), tid)
    finally:
        s.close()
    assert d == {"trabajo_id": tid, "glosa_id": d["glosa_id"], "hay_borrador": False, "cambios": []}


# ─── Lo que guarda el trabajo para las métricas ──────────────────────────────────


def test_el_trabajo_guarda_la_huella_del_borrador_que_dejo(Sesion, monkeypatch):
    s = Sesion()
    try:
        g = _glosa(
            s,
            workflow_state="RADICADA",
            dictamen=None,
            etapa="RESPUESTA A GLOSA",
            texto_glosa_original="CL0101 PERTINENCIA: NO SE JUSTIFICA LA ESTANCIA.",
        )
        g.fecha_radicacion_factura = AHORA - timedelta(days=20)
        s.commit()
        gid = g.id
    finally:
        s.close()
    monkeypatch.setattr(
        orquestador,
        "revisar_soportes",
        lambda _db, _g: {
            "estado": "listo",
            "total": 2,
            "exigidos": 1,
            "citados": 0,
            "exige": [],
            "tipos": ["historia_clinica"],
            "construyendo": False,
            "motivo": None,
            "sin_servidor": None,
        },
    )

    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        glosa = db.get(GlosaRecord, glosa_id)
        glosa.dictamen = RESPUESTA
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            glosa,
            SimpleNamespace(
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
                soportes_citados={"citas": [{"archivo": "HC.pdf", "pagina": 2, "hallado": True}]},
            ),
            RESPUESTA,
        )
        return {"glosa_id": glosa_id, "soportes_leidos": 1}

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
    s = Sesion()
    try:
        res = asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion)))
    finally:
        s.close()
    assert res["estado"] == "lista_para_revision"
    s = Sesion()
    try:
        t = s.get(AgenteTrabajoRecord, res["resultado"]["trabajo_id"])
        guardado = json.loads(t.resultado_json)
        g = s.get(GlosaRecord, gid)
        assert guardado["borrador_huella"] == huella.del_contenido(g)
        assert guardado["borrador_huella"] == aprobacion.huella_del_contenido(g)
        assert guardado["borrador_listo"] is True and isinstance(guardado["bloqueos"], int)
    finally:
        s.close()


# ─── La pantalla ─────────────────────────────────────────────────────────────────


def test_la_pantalla_no_radica_sin_aprobar_y_no_pinta_el_escrito_como_html():
    js = (RAIZ / "static" / "v2" / "v2-agente.js").read_text(encoding="utf-8")
    # Liberar y radicar solo con el token que entrega «aprobar», en el mismo clic.
    cuerpo = js[js.index("function aprobarYUsar(") :]
    cuerpo = cuerpo[: cuerpo.index("\n  }\n")]
    assert "/aprobar'" in cuerpo and "usar(r.token)" in cuerpo
    for ruta in ("/liberar'", "/radicar'"):
        llamada = js.index(ruta)
        assert llamada - js.rfind("aprobarYUsar(id", 0, llamada) < 300, ruta
    # El escrito se lee como texto (textContent), nunca como HTML.
    assert "pre.textContent = textoDelEscrito(a.borrador.dictamen)" in js
    assert "innerHTML = a.borrador" not in js and "+ a.borrador.dictamen" not in js
    # Sin cuadros nativos para pedir datos (la regla de la Papelera).
    assert "prompt(" not in js
    html = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
    assert '<script src="/static/v2/v2-agente.js"></script>' in html


def test_la_pantalla_dice_si_el_escrito_es_el_que_dejo_el_agente():
    """Solo se llama «borrador del agente» lo que tiene la huella que guardó el trabajo: si
    alguien lo cambió después, se dice; si no hay huella, no se afirma quién lo escribió."""
    js = (RAIZ / "static" / "v2" / "v2-agente.js").read_text(encoding="utf-8")
    cuerpo = js[js.index("function tituloDelEscrito(") :]
    cuerpo = cuerpo[: cuerpo.index("\n  }\n")]
    assert "!res.borrador_huella" in cuerpo and "El escrito que la glosa tiene ahora" in cuerpo
    assert "res.borrador_huella !== a.huella" in cuerpo and "cambiado después" in cuerpo
    assert "<h3>El borrador del agente</h3>" in cuerpo
    assert "tituloDelEscrito(res, a)" in js and "<h3>El borrador</h3>" not in js
