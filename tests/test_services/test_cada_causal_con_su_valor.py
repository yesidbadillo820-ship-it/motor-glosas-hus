"""Caso 2 de la prueba del auditor (30-09-2026): cada causal con su valor.

FAMISANAR, una glosa con dos causales sobre el mismo ecocardiograma:

    TA0801 … Valor objetado: $ 96.000 … SO0801 … Valor objetado: $ 384.000

El escrito del TA0801 salió discutiendo $384.000: `_extraer_valor` se queda
con el mayor «Valor objetado», que en los sub-conceptos es el total. Con esa
cifra, el cuadro de tarifa concluyó «defender 100 %».

El reparto por código ya existía (`multi_codigo.valores_por_codigo`) y las
secciones de los demás códigos lo usaban; el código principal, no. Ahora el
escrito y el cuadro de tarifa del principal van con su propio valor. El
registro, el estado y la aceptación siguen con el de la glosa, como antes: que
el registro guarde la suma de las causales cambia las cifras del mes, y eso es
otra decisión.

La glosa es inventada para la prueba, sin paciente real.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

GLOSA_CASO2 = (
    "TA0801 - Se glosa el procedimiento por cuanto el valor facturado supera la tarifa pactada "
    "en el contrato - CUPS 881202 - ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 96.000 - "
    "SE RECONOCE TARIFA SOAT MENOS 20% SEGUN CONTRATO, SE FACTURA SOAT PLENO. SO0801 - NO SE "
    "ADJUNTA LECTURA DEL ECOCARDIOGRAMA FIRMADA POR EL ESPECIALISTA - Valor objetado: $ 384.000"
)
# El caso 5: los dos montos iguales. No hay cómo saber cuál es de cuál.
GLOSA_CASO5 = (
    "CO0801 - Servicio no incluido en el plan de beneficios - CUPS 871121 - RADIOGRAFIA DE "
    "TORAX - ACCIDENTE DE TRABAJO - Valor objetado: $ 86.750. FA0801 - SE FACTURAN 2 "
    "RADIOGRAFIAS DE TORAX CUPS 871121 EL MISMO DIA Y A LA MISMA HORA, SOLO HAY UN REPORTE DE "
    "LECTURA - Valor objetado: $ 86.750"
)
# Las mismas dos causales con el SO0801 de principal y el menor valor en él:
# el SO pasa por la IA (el TA08 sin contrato cargado sale con texto fijo).
GLOSA_SO_PRIMERO = (
    "SO0801 - NO SE ADJUNTA LECTURA DEL ECOCARDIOGRAMA FIRMADA POR EL ESPECIALISTA - CUPS "
    "881202 - ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 96.000. TA0801 - Se glosa el "
    "procedimiento por cuanto el valor facturado supera la tarifa pactada en el contrato - "
    "Valor objetado: $ 384.000"
)
GLOSA_UN_CODIGO = (
    "TA0801 - Se glosa el procedimiento por cuanto el valor facturado supera la tarifa pactada "
    "en el contrato - CUPS 881202 - ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 96.000"
)
ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS, VALOR OBJETADO $ 96.000, "
    "RESPECTO DEL ECOCARDIOGRAMA TRANSTORACICO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str):
    """El motor completo; la IA y las secciones adicionales, falsas."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    principal: list[str] = []
    secciones: list[dict] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        principal.append(user)
        return f"<paciente>N/A</paciente><argumento>{ESCRITO}</argumento>", "stub"

    async def fake_qg(**kwargs):
        secciones.append(kwargs)
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999902",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, principal, secciones


# ── 1. El motor ───────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_el_caso_2_lleva_su_propio_valor(monkeypatch):
    resultado, _, _ = await _motor(monkeypatch, GLOSA_CASO2)
    assert resultado.valor_objetado == "$ 96.000"
    # El de la glosa entera, como se guardaba antes.
    assert resultado.valor_objetado_glosa == "$ 384.000"
    # El encabezado del escrito del TA0801.
    import re

    texto = re.sub(r"<[^>]+>", " ", resultado.dictamen or "")
    assert re.search(r"TA0801\s+\$ 96\.000", texto), "el encabezado no lleva el valor del TA0801"


@pytest.mark.asyncio
async def test_la_ia_discute_el_valor_de_su_codigo(monkeypatch):
    resultado, principal, _ = await _motor(monkeypatch, GLOSA_SO_PRIMERO)
    assert principal, "no se llamó a la IA para el código principal"
    # Lo que la IA recibe como el valor que tiene que discutir.
    assert "Valor objetado    : $ 96.000" in principal[0]
    assert "Valor objetado    : $ 384.000" not in principal[0]
    assert resultado.valor_objetado == "$ 96.000"
    assert resultado.valor_objetado_glosa == "$ 384.000"


@pytest.mark.asyncio
async def test_la_seccion_del_otro_codigo_sigue_con_el_suyo(monkeypatch):
    _, _, secciones = await _motor(monkeypatch, GLOSA_CASO2)
    (so,) = [s for s in secciones if s["codigo_glosa"] == "SO0801"]
    assert so["valor_objetado"] == "$ 384.000"


@pytest.mark.asyncio
async def test_con_montos_repetidos_no_se_adivina(monkeypatch):
    """Caso 5: dos $86.750; el reparto no puede atribuirlos con certeza."""
    resultado, _, _ = await _motor(monkeypatch, GLOSA_CASO5)
    assert resultado.valor_objetado == "$ 86.750"
    assert resultado.valor_objetado_glosa is None


@pytest.mark.asyncio
async def test_con_un_solo_codigo_nada_cambia(monkeypatch):
    resultado, _, _ = await _motor(monkeypatch, GLOSA_UN_CODIGO)
    assert resultado.valor_objetado == "$ 96.000"
    assert resultado.valor_objetado_glosa is None


# ── 2. El router: el cuadro de tarifa y el registro ──────────────────────
def _resultado(valor, valor_glosa=None):
    from app.models.schemas import GlosaResult

    return GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="Defensa técnica",
        dictamen="<div>ESE HUS NO ACEPTA LA GLOSA TA0801.</div>",
        codigo_glosa="TA0801",
        valor_objetado=valor,
        valor_objetado_glosa=valor_glosa,
        paciente="N/A",
        mensaje_tiempo="EN TÉRMINOS",
        color_tiempo="green",
        score=80.0,
        dias_restantes=10,
        modelo_ia="stub",
    )


@pytest.fixture
def cliente(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    import app.api.routers.analizar as an
    from app.api.deps import get_usuario_actual
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import UsuarioRecord

    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    usuario = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    servicio = MagicMock()
    banner: list[float] = []

    # 17-12-2026: el recuadro recibe también la fecha del servicio (con nombre).
    def _banner(db, resultado, eps, tabla, contexto, val_obj, val_ac, req_id, **_fecha):
        banner.append(val_obj)

    monkeypatch.setattr(an, "_agregar_banner_tarifa_post", _banner)
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[an.get_glosa_service] = lambda: servicio
    try:
        with TestClient(app) as c:
            yield c, servicio, banner, sesion
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        eng.dispose()


def _post(c, glosa=GLOSA_CASO2):
    return c.post(
        "/analizar",
        data={
            "eps": "FAMISANAR EPS",
            "etapa": "RESPUESTA",
            "valor_aceptado": "0",
            "numero_factura": "HUS0000999902",
            "tabla_excel": glosa,
        },
    )


def test_el_cuadro_de_tarifa_va_con_el_valor_del_codigo(cliente):
    from app.models.db import GlosaRecord

    c, servicio, banner, sesion = cliente
    servicio.analizar = AsyncMock(return_value=_resultado("$ 96.000", "$ 384.000"))
    r = _post(c)
    assert r.status_code == 200, r.text
    assert banner == [96000.0]
    # El registro sigue con el de la glosa, como antes del arreglo.
    (g,) = sesion.query(GlosaRecord).all()
    assert g.valor_objetado == 384000.0


def test_con_un_solo_valor_el_router_hace_lo_de_siempre(cliente):
    from app.models.db import GlosaRecord

    c, servicio, banner, sesion = cliente
    servicio.analizar = AsyncMock(return_value=_resultado("$ 96.000"))
    r = _post(c, GLOSA_UN_CODIGO)
    assert r.status_code == 200, r.text
    assert banner == [96000.0]
    (g,) = sesion.query(GlosaRecord).all()
    assert g.valor_objetado == 96000.0
