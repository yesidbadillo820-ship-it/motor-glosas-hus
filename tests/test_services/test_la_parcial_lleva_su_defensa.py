"""La aceptación parcial lleva la defensa de lo que no se acepta (06-10-2026).

Decisión de Yesid del 06-10, después de la prueba de la HUS0000538275 (AU0601
de $804.000, Dispensario): aceptó $80.000 y el papel decía que los $724.000
restantes «SE SUSTENTA[N] EN LA ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE
ANEXA», pero esa argumentación no iba. Con el campo «Valor aceptado», la
defensa que redactaba la IA se botaba; con el botón «◐ Aceptar parcial», ni
siquiera se le pedía.

Ahora los dos caminos van por la IA:
- se le dice cuánto se aceptó (un dato, no una red);
- defiende solo la diferencia;
- el párrafo de la aceptación va arriba, en el mismo papel, con RE9801.

En la misma decisión entró el dato del material: un código FMQ es material
quirúrgico, y «19 FR» es un calibre. La IA había escrito «DIECINUEVE
FRANJAS» y presentado el FMQ943 como una mamoplastia.

La IA es de mentiras (como en `test_cada_causal_con_su_valor.py`): contesta
lo que contestaría si obedece. Lo que dice la IA de verdad se comprueba con una
corrida real en el PC.
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.services.glosa_service import (
    aceptacion_parcial_pedida,
    bloque_aceptacion_parcial,
    bloque_dato_del_material,
    parrafo_aceptacion_parcial,
)

GLOSA = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura "
    "de venta en salud presenta diferencia con lo autorizado, sin la debida "
    "justificación - CUPS FMQ943 - DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 "
    "- Valor objetado: $ 804.000 - DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI "
    "RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
# Lo que escribiría la IA si obedece la instrucción de la parcial.
DEFENSA = (
    "ESE HUS NO ACEPTA LA DIFERENCIA DE $724.000 DE LA GLOSA AU0601. EL DRENAJE DE "
    "SILICONA X 19 FR FUE NECESARIO Y LA ENTIDAD NO DEMUESTRA QUE NO SIEMPRE SEA "
    "OBLIGATORIO NI RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA POR $724.000."
)
PARCIAL = {"aceptado": 80000.0, "objetado": 804000.0, "diferencia": 724000.0}


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


# ── 1. Cuándo es parcial ─────────────────────────────────────────────────────


class TestCuandoEsParcial:
    def test_el_campo_valor_aceptado(self):
        assert aceptacion_parcial_pedida("defender", "80000", 0, "$ 804.000") == PARCIAL

    def test_el_campo_con_puntos_de_miles(self):
        assert aceptacion_parcial_pedida("defender", "80.000", 0, "$ 804.000") == PARCIAL

    def test_el_boton(self):
        assert aceptacion_parcial_pedida("aceptar_parcial", "0", 80000.0, "$ 804.000") == PARCIAL

    @pytest.mark.parametrize("aceptado", ["0", "", "804000", "900000"])
    def test_sin_nada_que_repartir_no_es_parcial(self, aceptado):
        assert aceptacion_parcial_pedida("defender", aceptado, 0, "$ 804.000") is None

    def test_la_total_no_es_parcial(self):
        assert aceptacion_parcial_pedida("aceptar_total", "80000", 80000.0, "$ 804.000") is None

    def test_sin_valor_objetado_no_se_reparte(self):
        assert aceptacion_parcial_pedida("defender", "80000", 0, "") is None


# ── 2. Las piezas ────────────────────────────────────────────────────────────


class TestLasPiezas:
    def test_el_parrafo_de_la_aceptacion(self):
        assert parrafo_aceptacion_parcial(
            "AU0601", PARCIAL, "DRENAJE DE SILICONA X 19 FR (CÓDIGO FMQ943)"
        ) == (
            "ESE HUS ACEPTA PARCIALMENTE LA GLOSA AU0601 RESPECTO DEL SERVICIO DRENAJE DE "
            "SILICONA X 19 FR (CÓDIGO FMQ943). DEL VALOR TOTAL OBJETADO ($804.000), SE "
            "RECONOCE COMO PROCEDENTE LA SUMA DE $80.000, SOBRE LA CUAL SE EMITIRÁ LA "
            "CORRESPONDIENTE NOTA CRÉDITO. LA DIFERENCIA DE $724.000 NO ES ACEPTADA, POR "
            "LAS RAZONES QUE SE EXPONEN A CONTINUACIÓN."
        )

    def test_el_parrafo_no_remite_a_una_respuesta_que_no_existe(self):
        parrafo = parrafo_aceptacion_parcial("AU0601", PARCIAL)
        assert "RESPUESTA PRINCIPAL" not in parrafo
        assert "QUE SE ANEXA" not in parrafo

    def test_el_dato_de_la_parcial_para_la_ia(self):
        bloque = bloque_aceptacion_parcial("AU0601", PARCIAL)
        assert "ACEPTAR $80.000 de los $804.000" in bloque
        assert "defiende SOLO la diferencia de $724.000" in bloque
        assert "«ESE HUS NO ACEPTA LA DIFERENCIA DE $724.000 DE LA GLOSA AU0601…»" in bloque
        assert "nunca por $804.000 ni por el valor íntegro" in bloque

    def test_el_dato_del_material(self):
        bloque = bloque_dato_del_material(GLOSA)
        assert (
            "El código FMQ943 es un código institucional del HUS para MATERIAL QUIRÚRGICO" in bloque
        )
        assert "no un procedimiento" in bloque
        assert "«19 FR» es el CALIBRE del dispositivo en escala French (Fr)" in bloque
        assert "ni «franjas»" in bloque

    def test_el_dato_del_material_de_osteosintesis(self):
        glosa = GLOSA.replace("FMQ943", "FMO1234").replace(" X 19 FR", "")
        bloque = bloque_dato_del_material(glosa)
        assert "MATERIAL DE OSTEOSÍNTESIS" in bloque
        assert "CALIBRE" not in bloque

    def test_un_procedimiento_no_lleva_el_dato(self):
        glosa = GLOSA.replace("FMQ943", "890201")
        assert bloque_dato_del_material(glosa) == ""


# ── 3. El motor completo, con la IA de mentiras ──────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, **campos):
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
    prompts: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append(user)
        return f"<paciente>N/A</paciente><argumento>{DEFENSA}</argumento>", "stub"

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        numero_factura="HUS0000999911",
        **campos,
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, prompts, data


CAMINOS = {
    "campo": {"valor_aceptado": "80000"},
    "boton": {
        "valor_aceptado": "0",
        "modo_respuesta": "aceptar_parcial",
        "valor_aceptado_parcial": 80000.0,
    },
}


@pytest.mark.asyncio
@pytest.mark.parametrize("camino", list(CAMINOS))
class TestElMotorArmaLaParcial:
    async def test_la_ia_recibe_cuanto_se_acepto(self, monkeypatch, camino):
        _, prompts, _ = await _motor(monkeypatch, **CAMINOS[camino])
        assert prompts, "no se le pidió la defensa a la IA"
        assert "INSTRUCCIÓN PRIORITARIA — ACEPTACIÓN PARCIAL" in prompts[0]
        assert "defiende SOLO la diferencia de $724.000" in prompts[0]

    async def test_la_ia_recibe_el_dato_del_material(self, monkeypatch, camino):
        _, prompts, _ = await _motor(monkeypatch, **CAMINOS[camino])
        assert "MATERIAL QUIRÚRGICO" in prompts[0]
        assert "«19 FR» es el CALIBRE" in prompts[0]

    async def test_el_papel_trae_la_aceptacion_y_la_defensa(self, monkeypatch, camino):
        r, _, _ = await _motor(monkeypatch, **CAMINOS[camino])
        texto = _texto(r.dictamen)
        i = texto.index("ESE HUS ACEPTA PARCIALMENTE LA GLOSA AU0601 RESPECTO DEL SERVICIO")
        j = texto.index("ESE HUS NO ACEPTA LA DIFERENCIA DE $724.000 DE LA GLOSA AU0601")
        assert i < j, "la defensa va debajo de la aceptación"
        assert "SE RECONOCE COMO PROCEDENTE LA SUMA DE $80.000" in texto
        assert "LA DIFERENCIA DE $724.000 NO ES ACEPTADA" in texto
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA POR $724.000" in texto

    async def test_las_cifras_de_la_aceptacion_no_se_borran(self, monkeypatch, camino):
        """La red de las cifras inventadas las tomaba por alucinación."""
        r, _, _ = await _motor(monkeypatch, **CAMINOS[camino])
        assert "consignado en el expediente" not in _texto(r.dictamen)

    async def test_con_el_codigo_de_la_parcial(self, monkeypatch, camino):
        r, _, _ = await _motor(monkeypatch, **CAMINOS[camino])
        assert r.tipo == "RESPUESTA RE9801"
        assert "RE9801" in _texto(r.dictamen)
        assert r.accion_ia == "ACEPTAR_PARCIAL"
        assert r.valor_aceptar_ia == 80000.0
        assert r.valor_defender_ia == 724000.0


# ── 4. La ruta guarda el papel tal como salió ────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("camino", list(CAMINOS))
async def test_la_ruta_no_reemplaza_la_parcial_y_guarda_lo_aceptado(monkeypatch, camino):
    from app.api.routers import analizar as router
    from app.database import Base
    from app.models.db import GlosaRecord

    r, _, data = await _motor(monkeypatch, **CAMINOS[camino])
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    db = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    usuario = SimpleNamespace(id=1, email="prueba@prueba.local", nombre="PRUEBA", rol="AUDITOR")
    try:
        final = await router._persistir_y_responder(
            db,
            r,
            "DISPENSARIO MEDICO",
            "RESPUESTA A GLOSA",
            CAMINOS[camino]["valor_aceptado"],
            GLOSA,
            "",
            "HUS0000999911",
            None,
            data,
            usuario,
            f"prueba-parcial-{camino}",
        )
        fila = db.query(GlosaRecord).one()
    finally:
        db.close()
    texto = _texto(final.dictamen)
    assert "ESE HUS NO ACEPTA LA DIFERENCIA DE $724.000" in texto, "la ruta botó la defensa"
    assert "QUE SE ANEXA" not in texto
    assert fila.valor_aceptado == 80000.0
