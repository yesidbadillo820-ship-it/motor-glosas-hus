"""Sin contrato, la entidad ya paga el SOAT pleno: lo decide el auditor (24-11-2026).

HUS0000574344 (PROTEGER, TA0101), la primera de las 15 facturas del 17-11. La
glosa dice que el hospital no es de la red de la entidad y que «EL VALOR SE
RECONOCERA DE ACUERDO AL MANUAL TARIFARIO UVB PLENO POR VALOR DE $ 1.216.300». Es
el código SOAT 38625 (100,44 UVB × $ 12.110). El hospital cobró $ 1.553.800 el día.

El texto fijo de tarifa sin contrato decía «LA FACTURACIÓN SE REALIZÓ BAJO TARIFA
SOAT PLENA», «LA GLOSA CARECE DE EVIDENCIA DE UNA TARIFA DISTINTA» y pedía el pago
«CONFORME AL MANUAL TARIFARIO SOAT», que es lo que la entidad ya pagó.

Yesid: «prueba, error, corrección, implementación». Ahora el texto fijo no se usa,
el motor recomienda REVISAR y el escrito queda NO LISTO con el aviso. Ninguna frase
de estas pruebas es de un paciente.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services.glosa_service import _bloqueos_para_radicar, generar_texto_injustificada
from app.services.marcas_de_bloqueo import (
    MARCA_SOAT_PLENO_RECONOCIDO,
    MOTIVO_SOAT_PLENO_RECONOCIDO,
    MOTIVOS_QUE_SON_DATOS,
)
from app.services.soat_pleno_reconocido import la_entidad_reconoce_el_soat_pleno, recuadro

# La observación del DGH tal como viene en el libro del 17-11, con sus saltos.
OBS_PROTEGER = (
    "TA0101= SE OBJTETA MAYOR VALOR_x000D_\nCOBRADO ESTANCIA INTERNACION EN_x000D_\n"
    "UNIDAD DE CUIDADO INTERMEDIO_x000D_\nPEDIATRICO ; IPS FACTURA 3 DIAS $_x000D_\n"
    "4.661.400 , ( IPS NO RED SIN_x000D_\nLEGALIZACION DE SERVICIOS_x000D_\n"
    "CONTRADOS) EL VALOR SE_x000D_\nRECONOCERA DE ACUERDO AL MANUAL_x000D_\n"
    "TARIFARIO UVB PLENO POR VALOR DE $_x000D_\n1.216.300 SE GLOSA LA DIFERENCIA $_x000D_\n"
    "1.012.500"
)
# Lo que arma la caja de conceptos con un renglón del DGH (cargarConceptoDeFactura).
GLOSA_PROTEGER = " - ".join(
    [
        "TA0101",
        "El cargo por estancias u observación de urgencias, que viene relacionado o "
        "justificado en los soportes de cobro, presenta diferencia con los valores pactados "
        "o establecidos por la norma",
        "CUPS 106M02",
        "INTERNACIÓN EN UNIDAD DE CUIDADO INTERMEDIO PEDIÁTRICO",
        "Valor objetado: $ 337.500",
        OBS_PROTEGER,
    ]
)
SIN_CONTRATO = "PROTEGER EPS S.A.S."


class TestLoQueDiceLaGlosa:
    def test_la_de_proteger(self):
        assert la_entidad_reconoce_el_soat_pleno(OBS_PROTEGER)
        assert la_entidad_reconoce_el_soat_pleno(GLOSA_PROTEGER)

    @pytest.mark.parametrize(
        "glosa",
        [
            "SE LIQUIDA A TARIFA SOAT PLENA Y SE GLOSA LA DIFERENCIA",
            "SE PAGA A SOAT UVB PLENO",
            "RECONOCEMOS EL SERVICIO A TARIFA PLENA DEL MANUAL SOAT",
            "EL VALOR SE RECONOCERÁ POR VALOR DE $ 1.216.300 SEGÚN UVB PLENO",
        ],
    )
    def test_otras_formas_de_decirlo(self, glosa):
        assert la_entidad_reconoce_el_soat_pleno(glosa), glosa

    @pytest.mark.parametrize(
        "glosa",
        [
            # Lo que cobró el hospital, no lo que paga la entidad.
            "IPS FACTURA A SOAT PLENO",
            # La entidad aplica un descuento: ahí el texto fijo dice lo cierto.
            "IPS FACTURA A SOAT PLENO; SE RECONOCE SOAT -20% SEGÚN ACUERDO",
            "SE RECONOCE SOAT UVB PLENO MENOS 5 %",
            "TA0801 — TARIFA SUPERIOR A LA PACTADA. SOAT UVB -5%.",
            "NO SE RECONOCE TARIFA SOAT PLENA",
            "LA ENTIDAD PAGADORA OBJETA EL COBRO A SOAT PLENO",
            "TA2901 MAYOR VALOR COBRADO EN SERVICIO (890701-CONSULTA DE URGENCIAS)$97671",
            "",
            None,
        ],
    )
    def test_lo_que_no_cuenta(self, glosa):
        assert not la_entidad_reconoce_el_soat_pleno(glosa), glosa


class TestElTextoFijoNoSirveAhi:
    def test_el_texto_fijo_se_contradice_con_la_glosa(self):
        """El defecto, tal como estaba: por eso no se usa en este caso."""
        t = generar_texto_injustificada(
            SIN_CONTRATO, "TA0101", "$ 337.500", texto_contextual=GLOSA_PROTEGER
        )
        assert "LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA" in t
        assert "CONFORME AL MANUAL TARIFARIO SOAT" in t

    def test_la_condicion_del_texto_fijo_lleva_la_guarda(self):
        import inspect

        from app.services.glosa_service import GlosaService

        src = inspect.getsource(GlosaService.analizar)
        i = src.index('tipo_glosa = "TA_TARIFA"')
        bloque = src[max(0, i - 1500) : i]
        assert "not la_entidad_reconoce_el_soat_pleno(texto_base)" in bloque
        assert "not _glosa_es_de_pertinencia(texto_base)" in bloque


class TestElAviso:
    def test_sin_la_tarifa_propia_deja_el_escrito_no_listo(self):
        assert MOTIVO_SOAT_PLENO_RECONOCIDO in _bloqueos_para_radicar("ESCRITO." + recuadro())

    def test_con_la_tarifa_propia_solo_pide_revisar(self):
        """Así no se tranca al que decide defenderla y corrige con «Refinar»: el
        veredicto guardado relee el escrito con todo y avisos."""
        r = recuadro(con_tarifa_propia=True)
        assert MOTIVO_SOAT_PLENO_RECONOCIDO not in _bloqueos_para_radicar("ESCRITO." + r)
        assert MARCA_SOAT_PLENO_RECONOCIDO not in r
        assert "LO DECIDE EL AUDITOR" in r

    def test_es_un_defecto_y_no_un_dato_que_falta(self):
        assert MOTIVO_SOAT_PLENO_RECONOCIDO not in MOTIVOS_QUE_SON_DATOS

    @pytest.mark.parametrize("con_tarifa_propia", [False, True])
    def test_dice_que_hacer(self, con_tarifa_propia):
        r = recuadro(con_tarifa_propia=con_tarifa_propia)
        assert "LO DECIDE EL AUDITOR" in r
        assert "tarifa propia del hospital" in r
        assert "Aceptar 100%" in r

    @pytest.mark.parametrize("con_tarifa_propia", [False, True])
    def test_no_viaja_en_el_papel_que_se_radica(self, con_tarifa_propia):
        from app.utils.html_a_texto import quitar_cuadros_de_trabajo

        papel = quitar_cuadros_de_trabajo(
            "<p>ESE HUS NO ACEPTA LA GLOSA.</p>" + recuadro(con_tarifa_propia=con_tarifa_propia)
        )
        assert "LO DECIDE EL AUDITOR" not in papel
        assert "ESE HUS NO ACEPTA LA GLOSA." in papel


# ── El motor completo, con la IA de mentira ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0101. LA ENTIDAD NO PRECISA EL DESGLOSE DEL VALOR QUE "
    "RECONOCE, Y EL HOSPITAL OFRECE LA LIQUIDACIÓN DEL SERVICIO PARA SU VERIFICACIÓN "
    "CONJUNTA EN LA MESA DE CONCILIACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _analizar(monkeypatch, glosa: str, *, modo: str | None = None):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{ESCRITO_DE_LA_IA}</argumento>", "stub")

    async def fake_qg(**kwargs):
        llamadas.append(kwargs.get("user_prompt", ""))
        return QualityGateResult(estado="APROBADO", dictamen_final=ESCRITO_DE_LA_IA, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    extra = {"modo_respuesta": modo} if modo else {}
    data = GlosaInput(
        eps=SIN_CONTRATO,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999944",
        fecha_radicacion="2026-10-17",
        **extra,
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, llamadas


class TestElMotorCompleto:
    def test_proteger_ya_no_sale_con_el_texto_fijo(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, GLOSA_PROTEGER)
        assert "LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA" not in r.dictamen
        assert "CONFORME AL MANUAL TARIFARIO SOAT" not in r.dictamen
        assert llamadas, "la glosa tenía que pasar por la IA, que lee el motivo"

    def test_proteger_recomienda_revisar_y_queda_no_listo(self, monkeypatch):
        r, _ = _analizar(monkeypatch, GLOSA_PROTEGER)
        assert MARCA_SOAT_PLENO_RECONOCIDO in r.dictamen
        assert r.accion_ia == "REVISAR"
        assert MOTIVO_SOAT_PLENO_RECONOCIDO in _bloqueos_para_radicar(r.dictamen)

    def test_con_aceptar_100_no_sale_el_aviso(self, monkeypatch):
        r, _ = _analizar(monkeypatch, GLOSA_PROTEGER, modo="aceptar_total")
        assert MARCA_SOAT_PLENO_RECONOCIDO not in r.dictamen
        # La plantilla RE9702 («ESE HUS ACEPTA LA GLOSA…»), no un «NO ACEPTA».
        assert "ESE HUS ACEPTA LA GLOSA" in r.dictamen.upper()
        assert "NO ACEPTA" not in r.dictamen.upper()
        assert r.accion_ia != "REVISAR"

    def test_con_la_tarifa_propia_en_el_catalogo_solo_revisar(self, monkeypatch):
        """876802H, mamografía bilateral: $ 119.500 en el catálogo del HUS. El
        escrito la puede citar; si se defiende o se acepta lo decide el auditor."""
        from app.services.soat_pleno_reconocido import TITULO_CON_TARIFA_PROPIA

        glosa = (
            "TA2901 MAYOR VALOR COBRADO EN SERVICIO (876802H-MAMOGRAFIA BILATERAL)$20300 - "
            "IPS SIN CONTRATO, SE RECONOCE A TARIFA SOAT PLENA Y SE GLOSA LA DIFERENCIA"
        )
        r, _ = _analizar(monkeypatch, glosa)
        assert TITULO_CON_TARIFA_PROPIA in r.dictamen
        assert r.accion_ia == "REVISAR"
        assert MOTIVO_SOAT_PLENO_RECONOCIDO not in _bloqueos_para_radicar(r.dictamen)

    def test_con_un_descuento_sobre_el_soat_sigue_el_texto_fijo(self, monkeypatch):
        """El control: sin contrato, un SOAT −20 % es un descuento sin soporte, y
        ahí el texto fijo dice lo cierto."""
        glosa = (
            "TA0101 - MAYOR VALOR COBRADO EN ESTANCIA - Valor objetado: $ 337.500 - "
            "IPS FACTURA A SOAT PLENO; SE RECONOCE SOAT -20% Y SE GLOSA LA DIFERENCIA"
        )
        r, _ = _analizar(monkeypatch, glosa)
        assert MARCA_SOAT_PLENO_RECONOCIDO not in r.dictamen
        assert "LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA" in r.dictamen
