"""Fase 2 del agente de IA (17-12-2026): la procedencia de la glosa y los argumentos.

Criterio de salida del prompt maestro: el resultado trae un veredicto de procedencia con
su porqué, argumentos ordenados por fuerza y faltantes claros; y pasan las pruebas de
norma derogada, contrato ajeno y cita inventada. Y la regla de la casa: el agente nunca
acepta ni propone aceptar (MG-25), y a una aseguradora no se le alega extemporaneidad
(MG-30).
"""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import AgenteTrabajoRecord, GlosaRecord, UsuarioRecord
from app.services import malla_contractual, normativa_completa
from app.services.agente import argumentos, fuentes, herramientas, orquestador, procedencia
from app.services.agente.modelos import GlosaLeida, Plan

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
COORDINACION = "coordinacion@prueba.local"


@pytest.fixture
def Sesion(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'fase2.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    fabrica = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    s = fabrica()
    s.add(
        UsuarioRecord(
            email=COORDINACION,
            nombre="Coordinación de prueba",
            rol="COORDINADOR",
            activo=1,
            must_change_password=0,
        )
    )
    s.commit()
    s.close()
    yield fabrica
    eng.dispose()


def _usuario(Sesion):
    s = Sesion()
    try:
        u = s.query(UsuarioRecord).filter(UsuarioRecord.email == COORDINACION).one()
        s.expunge(u)
        return u
    finally:
        s.close()


def _crear_glosa(Sesion, **kw) -> int:
    campos = dict(
        eps="ENTIDAD FICTICIA",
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


def _ctx(Sesion, gid):
    s = Sesion()
    return s, herramientas.Contexto(db=s, glosa=s.get(GlosaRecord, gid), usuario=None)


def _con(Sesion, gid, funcion, **kw):
    s, ctx = _ctx(Sesion, gid)
    try:
        return funcion(ctx, **kw)
    finally:
        s.close()


# ─── El plazo (Ley 1438 de 2011, art. 57; MG-30; MC-24) ─────────────────────────


def test_la_glosa_en_terminos_y_la_extemporanea(Sesion):
    en_terminos = _crear_glosa(Sesion)
    tarde = _crear_glosa(Sesion, fecha_radicacion_factura=datetime(2026, 9, 1, tzinfo=timezone.utc))
    r1 = _con(Sesion, en_terminos, fuentes.revisar_oportunidad)
    r2 = _con(Sesion, tarde, fuentes.revisar_oportunidad)
    assert r1["estado"] == "en_terminos" and r1["dias_habiles"] <= r1["limite"]
    assert r2["estado"] == "extemporanea" and r2["dias_habiles"] > r2["limite"]


def test_a_una_aseguradora_no_se_le_alega_extemporaneidad(Sesion):
    from app.services.glosa_service import es_aseguradora_o_arl

    nombre = "SEGUROS COMERCIALES BOLIVAR S.A."
    assert es_aseguradora_o_arl(nombre)
    gid = _crear_glosa(
        Sesion, eps=nombre, fecha_radicacion_factura=datetime(2026, 1, 2, tzinfo=timezone.utc)
    )
    assert _con(Sesion, gid, fuentes.revisar_oportunidad)["estado"] == "no_aplica"


def test_sin_fechas_o_con_fechas_al_reves_no_se_mide(Sesion):
    sin = _crear_glosa(Sesion, fecha_radicacion_factura=None)
    reves = _crear_glosa(
        Sesion, fecha_radicacion_factura=datetime(2026, 12, 1, tzinfo=timezone.utc)
    )
    r = _con(Sesion, sin, fuentes.revisar_oportunidad)
    assert r["estado"] == "sin_dato" and r["faltan"] == ["la radicación de la factura"]
    assert _con(Sesion, reves, fuentes.revisar_oportunidad)["estado"] == "fechas_al_reves"


# ─── El contrato: nunca el de otra entidad ni uno que no regía ───────────────────


def test_contrato_ajeno_o_sin_contrato(Sesion):
    ficticia = _crear_glosa(Sesion)
    assert _con(Sesion, ficticia, fuentes.buscar_contrato)["estado"] == "sin_contrato"

    pagador = malla_contractual.pagadores()[0]
    contrato = malla_contractual.contratos_de(pagador)[0]
    dia = datetime.combine(contrato.desde, datetime.min.time()).replace(tzinfo=timezone.utc)
    propia = _crear_glosa(Sesion, eps=pagador, fecha_radicacion_factura=dia)
    r = _con(Sesion, propia, fuentes.buscar_contrato)
    assert r["estado"] == "vigente"
    assert r["numero"] in {c.numero for c in malla_contractual.contratos_de(pagador)}
    # Antes de que existiera cualquier contrato con ese pagador: no regía ninguno.
    viejo = _crear_glosa(
        Sesion, eps=pagador, fecha_radicacion_factura=datetime(1990, 1, 2, tzinfo=timezone.utc)
    )
    assert _con(Sesion, viejo, fuentes.buscar_contrato)["estado"] == "sin_contrato"


# ─── Las normas: la derogada no sirve ────────────────────────────────────────────


def test_una_norma_derogada_no_sirve_de_argumento(Sesion, monkeypatch):
    monkeypatch.setitem(
        normativa_completa._TODAS_LAS_NORMAS,
        "NORMA DE PRUEBA DEROGADA",
        {"nombre": "Norma de prueba", "vigente": False, "derogada_desde": "2020-01-01"},
    )
    monkeypatch.setattr(
        normativa_completa,
        "normas_relevantes_para_codigo",
        lambda _c: ["NORMA DE PRUEBA DEROGADA", "LEY 1438 DE 2011", "NO EXISTE EN EL CATALOGO"],
    )
    gid = _crear_glosa(Sesion)
    r = _con(Sesion, gid, fuentes.buscar_normativa, causales=["CL0101"])
    por_clave = {n["clave"]: n for n in r["normas"]}
    assert por_clave["NORMA DE PRUEBA DEROGADA"]["sirve"] is False
    assert por_clave["NORMA DE PRUEBA DEROGADA"]["estado"] == "derogada"
    assert por_clave["NO EXISTE EN EL CATALOGO"]["sirve"] is False
    assert por_clave["LEY 1438 DE 2011"]["sirve"] is True

    lista = argumentos.armar(None, normativa=r, familia="CL")
    assert [a.tesis for a in lista if "Norma de prueba" in a.tesis] == []
    assert any("Ley 1438 de 2011" in a.tesis for a in lista)


# ─── La tarifa, los precedentes y las citas ──────────────────────────────────────


def test_la_tarifa_solo_en_glosas_de_tarifa(Sesion, monkeypatch):
    import app.services.tarifa_lookup_service as tls

    monkeypatch.setattr(
        tls,
        "pre_lookup_tarifa",
        lambda *a, **k: {
            "recomendacion": {"accion": "DEFENDER_TOTAL", "titulo": "Tarifa pactada"},
            "valor_facturado": 100000.0,
            "valor_pactado_calc": 100000.0,
        },
    )
    cl = _crear_glosa(Sesion)
    ta = _crear_glosa(Sesion, codigo_glosa="TA0201")
    assert _con(Sesion, cl, fuentes.buscar_tarifa)["estado"] == "no_aplica"
    r = _con(Sesion, ta, fuentes.buscar_tarifa)
    assert r["estado"] == "encontrada" and r["accion"] == "DEFENDER_TOTAL"
    monkeypatch.setattr(tls, "pre_lookup_tarifa", lambda *a, **k: None)
    assert _con(Sesion, ta, fuentes.buscar_tarifa)["estado"] == "sin_tarifa"


def test_los_precedentes_son_cuentas_de_la_misma_entidad_y_familia(Sesion):
    gid = _crear_glosa(Sesion)
    for decision in ("LEVANTADA", "LEVANTADA", "RATIFICADA"):
        _crear_glosa(Sesion, codigo_glosa="CL0201", decision_eps=decision)
    _crear_glosa(Sesion, eps="OTRA ENTIDAD", codigo_glosa="CL0101", decision_eps="LEVANTADA")
    _crear_glosa(Sesion, codigo_glosa="TA0201", decision_eps="LEVANTADA")
    r = _con(Sesion, gid, fuentes.buscar_precedente)
    assert r["familia"] == "CL"
    assert r["decisiones"] == {"LEVANTADA": 2, "RATIFICADA": 1} and r["total"] == 3


def test_una_cita_inventada_se_detecta(Sesion):
    gid = _crear_glosa(
        Sesion,
        dictamen="<p>Conforme al artículo 450 de la Ley 1438 de 2011, la glosa no procede.</p>",
    )
    r = _con(Sesion, gid, fuentes.verificar_citas)
    assert [c["articulo"] for c in r["no_existen"]] == ["450"]


# ─── La procedencia: nunca decide aceptar (MG-25) ───────────────────────────────


def _leida(**kw):
    datos = dict(glosa_id=1, causales=["CL0101"], familia="CL", valor_objetado=100.0)
    datos.update(kw)
    return GlosaLeida(**datos)


def _plan(pide=("historia_clinica",), presentes=("historia_clinica",)):
    return Plan(
        familia="CL",
        causales=["CL0101"],
        soportes_que_pide=list(pide),
        soportes_presentes=list(presentes),
    )


EXTEMPORANEA = {
    "estado": "extemporanea",
    "dias_habiles": 30,
    "limite": 20,
    "radicacion": "2026-09-01",
    "recepcion": "2026-11-10",
}


@pytest.mark.parametrize(
    "kw, esperado",
    [
        ({"oportunidad": EXTEMPORANEA}, "GLOSA_IMPROCEDENTE"),
        ({"tarifa": {"estado": "encontrada", "accion": "DEFENDER_TOTAL"}}, "GLOSA_IMPROCEDENTE"),
        ({"tarifa": {"estado": "encontrada", "accion": "REVISAR"}}, "GLOSA_PROCEDENTE_PARCIAL"),
        ({}, "REQUIERE_REVISION_HUMANA"),
    ],
)
def test_los_desenlaces_de_la_procedencia(kw, esperado):
    p = procedencia.evaluar(_leida(), _plan(), **kw)
    assert p.estado == esperado
    assert p.estado != "GLOSA_PROCEDENTE_TOTAL"


def test_sin_el_soporte_de_la_causal_faltan_soportes_pero_no_en_tarifa():
    sin = _plan(presentes=("rips",))
    assert procedencia.evaluar(_leida(), sin).estado == "FALTAN_SOPORTES"
    tarifa = _leida(causales=["TA0201"], familia="TA")
    assert procedencia.evaluar(tarifa, sin).estado == "REQUIERE_REVISION_HUMANA"


def test_la_procedencia_parcial_no_propone_aceptar():
    p = procedencia.evaluar(
        _leida(),
        _plan(),
        tarifa={
            "estado": "encontrada",
            "accion": "REVISAR",
            "valor_facturado": 120000,
            "valor_pactado": 100000,
        },
    )
    texto = (p.motivo + " ".join(c.detalle for c in p.criterios)).lower()
    assert "mg-25" in texto and "no acepta nada" in texto
    for prohibido in ("acepte", "aceptar", "se acepta", "aceptación recomendada"):
        assert prohibido not in texto


def test_la_aseguradora_tarde_no_es_improcedente_por_el_plazo():
    p = procedencia.evaluar(_leida(), _plan(), oportunidad={"estado": "no_aplica"})
    assert p.estado == "REQUIERE_REVISION_HUMANA"
    (plazo,) = [c for c in p.criterios if c.criterio == "oportunidad"]
    assert plazo.resultado == "no_aplica" and "MG-30" in plazo.detalle


def test_los_argumentos_van_por_fuerza_y_el_precedente_al_final():
    p = procedencia.evaluar(
        _leida(),
        _plan(),
        oportunidad=EXTEMPORANEA,
        contrato={"estado": "vigente", "numero": "C-1", "pagador": "X", "fecha": "2026-09-01"},
        precedente={"familia": "CL", "decisiones": {"LEVANTADA": 2}, "total": 2},
    )
    lista = argumentos.armar(p, ids={"oportunidad": [3]}, familia="CL")
    fuerzas = [a.fuerza for a in lista]
    assert fuerzas == sorted(fuerzas, key=["alta", "media", "baja"].index)
    assert lista[0].eje == "juridico" and lista[0].evidencia_ids == [3]
    assert lista[-1].eje == "administrativo" and lista[-1].fuerza == "baja"
    assert all(a.contraargumento_eps and a.respuesta_al_contraargumento for a in lista)


# ─── El flujo completo ───────────────────────────────────────────────────────────


def _soportes(monkeypatch, estado="listo"):
    monkeypatch.setattr(
        orquestador,
        "revisar_soportes",
        lambda _db, _g: {
            "estado": estado,
            "total": 2,
            "exigidos": 1,
            "citados": 0,
            "exige": [],
            "tipos": ["historia_clinica", "epicrisis"],
            "construyendo": False,
            "motivo": None,
            "sin_servidor": None,
        },
    )


def _analisis(monkeypatch, dictamen=RESPUESTA):
    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = dictamen
        g.modelo_ia = "modelo-de-prueba"
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            g,
            SimpleNamespace(
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
                soportes_citados={"citas": []},
            ),
            dictamen,
        )
        return {"glosa_id": glosa_id, "soportes_leidos": 2}

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)


def _preparar(Sesion, gid):
    s = Sesion()
    try:
        return asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion)))
    finally:
        s.close()


def test_el_flujo_trae_la_procedencia_y_los_argumentos(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, fecha_radicacion_factura=datetime(2026, 9, 1, tzinfo=timezone.utc))
    _soportes(monkeypatch)
    _analisis(monkeypatch)

    res = _preparar(Sesion, gid)

    resultado = res["resultado"]
    assert res["estado"] == "lista_para_revision"
    assert resultado["procedencia"] == "GLOSA_IMPROCEDENTE"
    assert "improcedente" in resultado["resumen"]
    assert resultado["argumentos"][0]["eje"] == "juridico"
    assert resultado["argumentos"][0]["fuerza"] == "alta"
    plazo = [c for c in resultado["criterios"] if c["criterio"] == "oportunidad"][0]
    assert plazo["evidencia_ids"], "el criterio apunta a su prueba"
    evid = resultado["evidencia"][plazo["evidencia_ids"][0] - 1]
    assert evid["tipo"] == "calculo" and "días hábiles" in evid["afirmacion_que_sustenta"]
    (t,) = [
        x for x in Sesion().query(AgenteTrabajoRecord).filter(AgenteTrabajoRecord.glosa_id == gid)
    ]
    assert json.loads(t.resultado_json)["procedencia"] == "GLOSA_IMPROCEDENTE"


def test_una_cita_inventada_en_el_borrador_sube_el_riesgo_y_lo_dice(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    _soportes(monkeypatch)
    _analisis(
        monkeypatch,
        dictamen="<p>"
        + "ESE HUS NO ACEPTA LA GLOSA. " * 6
        + "Según el artículo 450 de la Ley 1438 de 2011.</p>",
    )

    res = _preparar(Sesion, gid)

    assert res["estado"] == "lista_para_revision"
    assert res["riesgo"] == "alto"
    faltas = [f for f in res["resultado"]["faltantes"] if f["tipo"] == "norma"]
    assert faltas and "450" in faltas[0]["descripcion"]
    s = Sesion()
    try:
        assert "no existen" in s.get(GlosaRecord, gid).nota_workflow
    finally:
        s.close()


def test_con_el_indice_caido_igual_dice_la_procedencia(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, fecha_radicacion_factura=datetime(2026, 9, 1, tzinfo=timezone.utc))
    _soportes(monkeypatch, estado="sin_servidor")

    async def _no(*_a, **_k):  # pragma: no cover — no debe llegar
        raise AssertionError("no debe llamar a la IA")

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _no)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "soportes_no_disponibles"
    assert res["resultado"]["procedencia"] == "GLOSA_IMPROCEDENTE"


def test_la_fecha_de_referencia_dice_de_donde_salio():
    g = SimpleNamespace(fecha_radicacion_factura=None, fecha_recepcion=date(2026, 11, 10))
    assert fuentes.fecha_de_referencia(g) == (date(2026, 11, 10), "la recepción de la glosa")
    assert fuentes.fecha_de_referencia(SimpleNamespace()) == (None, "")
