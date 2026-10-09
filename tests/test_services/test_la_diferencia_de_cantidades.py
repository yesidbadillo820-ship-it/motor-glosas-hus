"""Diferencia de cantidades con cifras: lo decide el auditor (09-10-2026).

Batería 71cab92a, N19 (FA0101, NUEVA EPS): «SE FACTURAN 5 DIAS DE INTERNACION Y
LA EPICRISIS REGISTRA EGRESO AL TERCER DIA». La IA recomendó defender el 100 % en
4 de 6 escritos y negó la diferencia sin prueba («LA EPS NO HA SUSTENTADO CON
PRUEBA EL RECLAMO», «LA ENTIDAD DEBE PROBAR LA DISCREPANCIA»).

Decisión de Yesid el 09-10 («REVISAR + NO LISTO»; era la D16 que quedó abierta
el 01-10): la misma regla del cobro doble del 30-09 para las causales de
cantidades. El motor no fija días ni montos: recomienda REVISAR, copia las
cifras de la glosa y dice qué mirar; si el escrito niega la diferencia sin un
registro leído, queda NO LISTO. Lo que escribió el auditor (Valor aceptado)
manda, como en la regla del 06-10.

Las glosas son inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

from app.services.glosa_service import (
    _cobro_doble_concreto,
    _niega_la_diferencia,
    diferencia_de_cantidades,
)

GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes "
    "presenta diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA "
    "EPICRISIS REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 572.000"
)
GLOSA_B19 = (
    "FA0201 - SE FACTURAN 10 AMPOLLAS DE DIPIRONA 1 G, LA HOJA DE ADMINISTRACION DE "
    "MEDICAMENTOS REGISTRA 6 - CUM 19932871-01 - Valor objetado: $ 14.400"
)
GLOSA_COBRO_DOBLE = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - Valor objetado: $ 52.000"
)
NIEGA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE FACTURACIÓN. EL CARGO RELACIONADO EN "
    "LOS SOPORTES NO PRESENTA DIFERENCIA CON LAS CANTIDADES FACTURADAS Y LA EPS NO HA "
    "SUSTENTADO CON PRUEBA EL RECLAMO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
NO_NIEGA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 DE PLANO. EL HOSPITAL VERIFICARÁ LA EPICRISIS Y EL "
    "CENSO DE CAMA; SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR. SE SOLICITA A LA ENTIDAD "
    "PRECISAR EL SOPORTE Y EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)


class TestLasCifrasSalenDeLaGlosa:
    def test_n19(self):
        assert diferencia_de_cantidades(GLOSA_N19, "FA0101") == (
            "SE FACTURAN 5 DIAS DE INTERNACION",
            "LA EPICRISIS REGISTRA EGRESO AL TERCER DIA",
        )

    def test_b19(self):
        assert diferencia_de_cantidades(GLOSA_B19, "FA0201") == (
            "SE FACTURAN 10 AMPOLLAS DE DIPIRONA 1 G",
            "LA HOJA DE ADMINISTRACION DE MEDICAMENTOS REGISTRA 6",
        )

    def test_el_cobro_doble_tiene_su_propio_aviso(self):
        assert _cobro_doble_concreto(GLOSA_COBRO_DOBLE)
        assert diferencia_de_cantidades(GLOSA_COBRO_DOBLE, "FA0201") is None

    def test_solo_en_las_causales_de_cantidades(self):
        assert diferencia_de_cantidades(GLOSA_N19.replace("FA0101", "SO0101"), "SO0101") is None

    def test_sin_la_cifra_de_la_entidad_no_hay_nada_que_copiar(self):
        assert diferencia_de_cantidades("FA0701 - SE FACTURAN 10 AMPOLLAS", "FA0701") is None

    def test_la_diferencia_de_cantidades_sigue_sin_ser_cobro_doble(self):
        """La regla aprobada el 30-09 no cambia."""
        assert not _cobro_doble_concreto(GLOSA_B19)


class TestLaNegacion:
    def test_negar_la_diferencia(self):
        assert _niega_la_diferencia(f"<p>{NIEGA}</p>")
        assert _niega_la_diferencia("<p>LA ENTIDAD DEBE PROBAR LA DISCREPANCIA.</p>")

    def test_ofrecer_verificar_no_es_negar(self):
        assert not _niega_la_diferencia(f"<p>{NO_NIEGA}</p>")


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, glosa: str, escrito: str, valor_aceptado: str = "0"):
    """El motor completo; la IA, falsa (recomienda DEFENDER_TOTAL)."""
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

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}"
            "</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado=valor_aceptado,
        numero_factura="HUS0000999915",
    )
    return asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))


def test_n19_recomienda_revisar_y_copia_las_cifras(monkeypatch):
    r = _motor(monkeypatch, GLOSA_N19, NO_NIEGA)
    assert r.accion_ia == "REVISAR"
    assert "DIFERENCIA DE CANTIDADES SEÑALADA: LO DECIDE EL AUDITOR" in r.dictamen
    assert "SE FACTURAN 5 DIAS DE INTERNACION" in r.dictamen
    assert "LA EPICRISIS REGISTRA EGRESO AL TERCER DIA" in r.dictamen
    assert "Niega la diferencia de cantidades" not in " ".join(r.motivos_bloqueo or [])


def test_si_el_escrito_la_niega_sin_registro_queda_no_listo(monkeypatch):
    r = _motor(monkeypatch, GLOSA_N19, NIEGA)
    assert r.bloqueado_para_radicar
    assert (
        "Niega la diferencia de cantidades que precisa la entidad sin un registro que lo pruebe"
        in (r.motivos_bloqueo or [])
    )


def test_lo_que_escribio_el_auditor_manda(monkeypatch):
    r = _motor(monkeypatch, GLOSA_N19, NO_NIEGA, valor_aceptado="228800")
    assert r.accion_ia != "REVISAR"
    assert "DIFERENCIA DE CANTIDADES SEÑALADA" not in r.dictamen


def test_el_cobro_doble_tampoco_pisa_lo_que_escribio_el_auditor(monkeypatch):
    r = _motor(monkeypatch, GLOSA_COBRO_DOBLE, NO_NIEGA, valor_aceptado="26000")
    assert r.accion_ia != "REVISAR"
