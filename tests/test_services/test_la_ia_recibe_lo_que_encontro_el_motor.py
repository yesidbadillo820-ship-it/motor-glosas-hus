"""P-253: cuando el motor no puede afirmar la cobertura, la IA recibe lo que encontró (25-11-2026).

Yesid: «confirmo la G-60 y dale con la P-253». El motor escribe solo el escrito de
cobertura cuando cada medicamento está en una fila sin condiciones del Anexo 1 de la
Res. 2765 de 2025 (G-60). En lo demás escribe la IA, y su módulo de cobertura le
ordenaba «El servicio está incluido en el Plan de Beneficios…» sin que nadie lo hubiera
mirado. Ahora recibe, de cada servicio objetado, lo que el motor encontró:
- la fila y su condición;
- o que con ese nombre no está;
- o, si es un insumo, el art. 53.

El argumento central que mandaba afirmar la inclusión se cambia por el que manda
leer ese dato.

Los productos son los del libro del 17-11 y la batería del 14-10 (sin datos de pacientes).
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.services import cobertura_pbs as C
from app.services.glosa_ia_prompts import (
    _CO_ARGUMENTO_CENTRAL_CON_EL_DATO,
    _CO_ARGUMENTO_CENTRAL_DEL_PLAN,
    con_lo_que_encontro_el_motor,
)
from tests.test_services.test_la_cobertura_del_plan_de_beneficios import glosa_disp, glosa_med

BICARBONATO = glosa_med(
    "20004032-4",
    "BICARBONATO DE SODIO AMP X 10 MEQ/10 ML",
    "BICARBONATO DE SODIO (PRC) SOLUCION INYECTABLE AMPOLLA POR 10 MEQ/10ML",
)
BICARBONATO_TABLETA = glosa_med(
    "20004032-4",
    "BICARBONATO DE SODIO TAB X 500 MG",
    "BICARBONATO DE SODIO (PRC) TABLETA POR 500MG",
)
DEXTROSA = glosa_med(
    "1982214-2",
    "DEXTROSA A.D. AL 10% BOLSA X 500ML",
    "DEXTROSA AL 10% (BXT) SOLUCION INYECTABLE BOLSA POR 500ML",
)
OMEPRAZOL = glosa_med("41072-10", "OMEPRAZOL CAP X 20 MG", "OMEPRAZOL (FC) CAPSULA 20 MG")
RARO = glosa_med("99999-1", "PRODUCTO RARO TAB", "PRODUCTO RARO (XX) TABLETA")


def _linea(texto: str) -> str:
    dato = C.dato_para_la_ia(texto)
    assert dato.startswith(C.TITULO_DEL_DATO), dato
    assert dato.endswith(C.REGLA_DEL_DATO)
    return dato.split("\n")[1]


class TestLoQueRecibeLaIA:
    def test_una_fila_con_condicion(self):
        linea = _linea(BICARBONATO)
        assert "n.° 974 (SODIO BICARBONATO)" in linea
        assert "NO EFERVESCENTES" in linea
        assert "SE PUEDE AFIRMAR SOLO CON ESA CONDICIÓN" in linea

    def test_la_dextrosa_a_d_es_la_fila_347_y_su_aclaracion_solo_suma(self):
        """«A.D.» es «en agua destilada». La aclaración de la 347 remite al art. 49
        para más financiación (vista en la página 46): no la limita."""
        assert "DEXTROSA EN AGUA DESTILADA" in C.nombres_del_producto(
            "DEXTROSA A.D. AL 10% BOLSA X 500ML"
        )
        linea = _linea(DEXTROSA)
        assert "n.° 347 (DEXTROSA EN AGUA DESTILADA)" in linea
        assert "solo suma financiación (remite al artículo 49" in linea
        assert linea.endswith("SE PUEDE AFIRMAR que está financiado con la UPC.")

    def test_una_fila_sin_condiciones(self):
        linea = _linea(OMEPRAZOL)
        assert "sección A2, n.° 1134 (subgrupo ATC A02BC" in linea
        assert "código ATC A02BC01" in linea
        assert linea.endswith("SE PUEDE AFIRMAR que está financiado con la UPC.")

    def test_lo_que_no_encontro(self):
        linea = _linea(RARO)
        assert "NO SE PUEDE AFIRMAR que esté en el Anexo 1" in linea

    def test_el_insumo_con_el_53_y_el_40(self):
        linea = _linea(glosa_disp("FMQ0177-1", "JERINGA DESECHABLES 5ML"))
        assert "artículo 53" in linea and "parágrafo del artículo 40" in linea
        assert linea.endswith("SE PUEDE AFIRMAR que está cubierto.")

    def test_la_excepcion_expresa(self):
        linea = _linea(glosa_disp("FMQ9999", "SILLA DE RUEDAS ESTANDAR"))
        assert "exceptúa expresamente" in linea and "NO SE PUEDE AFIRMAR" in linea

    def test_un_procedimiento_bajo_co0601_no_es_insumo(self):
        linea = _linea(glosa_disp("5DS004S1", "DERECHOS DE SALA DE YESOS"))
        assert "no tiene código de insumo del hospital" in linea

    def test_si_la_entidad_objeta_otra_cosa_no_hay_dato(self):
        """«Incluidos en la tarifa integral de la estancia» (SALUD TOTAL) no es la
        cobertura del plan: el dato no le sirve a la IA."""
        texto = (
            "CO0601 - Dispositivos médicos no incluidos en la cobertura. - CUPS FMQ0001 - "
            "GASA - Valor objetado: $ 7.000 - CO0601 SE OBJETAN INSUMOS INCLUIDOS DENTRO DE "
            "LA TARIFA INTEGRAL DE LA ESTANCIA$7000"
        )
        assert C.dato_para_la_ia(texto) == ""

    def test_la_regla_no_deja_citar_el_anexo_entre_comillas_ni_la_pagina(self):
        """El control de citas no conoce el Anexo (cita literal falsa) y lee «página
        70» como un folio inventado (G-60, la prueba del 24-11)."""
        assert "No pongas el texto del Anexo entre comillas ni escribas la página" in (
            C.REGLA_DEL_DATO
        )
        for texto in (BICARBONATO, DEXTROSA, OMEPRAZOL):
            assert "PÁGINA" not in C.dato_para_la_ia(texto).upper().replace("LA PÁGINA", "")


class TestElArgumentoCentral:
    def test_con_el_dato_se_cambia_y_el_dato_va_al_final(self):
        system = f"MÓDULO CO\n{_CO_ARGUMENTO_CENTRAL_DEL_PLAN}\nREGLAS"
        nuevo = con_lo_que_encontro_el_motor(system, "DATO")
        assert _CO_ARGUMENTO_CENTRAL_DEL_PLAN not in nuevo
        assert _CO_ARGUMENTO_CENTRAL_CON_EL_DATO in nuevo
        assert nuevo.endswith("\n\nDATO")

    def test_sin_dato_no_cambia_nada(self):
        system = f"MÓDULO CO\n{_CO_ARGUMENTO_CENTRAL_DEL_PLAN}"
        assert con_lo_que_encontro_el_motor(system, "") == system


class TestLasAclaracionesLeidasPorCelda:
    """La aclaración se lee por celda entera (`tools/pbs/leer_anexo1.py`). Antes, una
    celda alta soltaba renglones a la fila vecina. Las de abajo se cotejaron con la
    imagen de su página el 25-11-2026."""

    @pytest.fixture(scope="class")
    def a1(self):
        return {f["n"]: f for f in C.anexo()["a1"]}

    @pytest.mark.parametrize("n", [22, 25, 122, 183, 348, 583, 803, 934, 1067, 1098])
    def test_las_que_no_tienen_aclaracion(self, a1, n):
        assert a1[n]["aclaracion"] == ""

    @pytest.mark.parametrize(
        "n, empieza",
        [
            (23, "EXCLUIDO DE LA FINANCIACIÓN CON RECURSOS PÚBLICOS DE SALUD EN DOLOR"),
            (24, "EXCLUIDO DE LA FINANCIACIÓN CON RECURSOS PÚBLICOS DE SALUD EN DOLOR"),
            (347, "ADICIONALMENTE A ESTA FINANCIACIÓN VER ARTÍCULO 49"),
            (349, "EXCLUIDO DE LA FINANCIACIÓN CON RECURSOS PÚBLICOS DE SALUD PARA USO EN"),
            (804, "FINANCIADO CON RECURSOS DE LA UPC PARA USO EN CONTROL DE LA HEMORRAGIA"),
            (1068, "FINANCIADO CON RECURSOS DE LA UPC ÚNICAMENTE EN AQUELLAS INDICACIONES"),
        ],
    )
    def test_las_que_si(self, a1, n, empieza):
        assert a1[n]["aclaracion"].startswith(empieza)


# ── El motor completo, con la IA de mentira ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, glosa: str, *, eps: str = "FAMISANAR EPS", anio: int | None = 2026):
    """(resultado, [(system, user)]) del motor con la IA de mentira."""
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
    momento = datetime(anio, 10, 2, 8, 0) if anio else None
    rips = (
        SimpleNamespace(primera_fecha=momento, fecha_ingreso=momento, tipo_atencion="AMBULATORIO")
        if momento
        else None
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(gs, "_primera_fecha_del_rips", lambda data: momento)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    llamadas: list[tuple[str, str]] = []
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA. EL HOSPITAL VERIFICARÁ LA CONDICIÓN CON LA ENTIDAD EN "
        "LA MESA DE CONCILIACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>", "stub")

    async def fake_qg(**kwargs):
        llamadas.append((kwargs.get("system_prompt", ""), kwargs.get("user_prompt", "")))
        return QualityGateResult(estado="APROBADO", dictamen_final=escrito, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999946",
        fecha_radicacion="2026-11-10",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, llamadas


class TestElMotorCompleto:
    def test_la_fila_con_condicion_va_a_la_ia_con_el_dato(self, monkeypatch):
        """Una tableta: nada en la factura prueba que no sea efervescente."""
        _r, llamadas = _motor(monkeypatch, BICARBONATO_TABLETA)
        assert llamadas, "sin prueba de la condición, lo escribe la IA"
        system = llamadas[0][0]
        assert C.TITULO_DEL_DATO in system
        assert "n.° 974 (SODIO BICARBONATO)" in system
        assert _CO_ARGUMENTO_CENTRAL_CON_EL_DATO in system
        assert _CO_ARGUMENTO_CENTRAL_DEL_PLAN not in system

    def test_la_ampolla_la_escribe_el_motor(self, monkeypatch):
        """HUS0000577566 (FAMISANAR, 25-11-2026, tarea 53): la ampolla cumple la fila
        «no efervescentes» y el motor escribe el escrito con la fila 974, sin la IA."""
        r, llamadas = _motor(monkeypatch, BICARBONATO)
        assert not llamadas
        assert "N.° 974: SODIO BICARBONATO" in (r.dictamen or "")
        assert "NO ES UNA FORMA FARMACÉUTICA EFERVESCENTE" in (r.dictamen or "")

    def test_la_dextrosa_de_nueva_eps(self, monkeypatch):
        """La N02 de la batería del 14-10 (NUEVA EPS): antes la IA no sabía de la 347."""
        _r, llamadas = _motor(monkeypatch, DEXTROSA, eps="NUEVA EPS")
        assert llamadas
        assert "n.° 347 (DEXTROSA EN AGUA DESTILADA)" in llamadas[0][0]

    def test_con_el_servicio_de_2025_no_hay_dato(self, monkeypatch):
        """Para 2025 rige la Res. 2718 de 2024, que el motor no tiene."""
        _r, llamadas = _motor(monkeypatch, BICARBONATO, anio=2025)
        assert llamadas
        assert C.TITULO_DEL_DATO not in llamadas[0][0]
        assert _CO_ARGUMENTO_CENTRAL_DEL_PLAN in llamadas[0][0]

    def test_sin_saber_el_anio_no_hay_dato(self, monkeypatch):
        _r, llamadas = _motor(monkeypatch, BICARBONATO, anio=None)
        assert llamadas
        assert C.TITULO_DEL_DATO not in llamadas[0][0]

    def test_con_la_policia_no_hay_dato(self, monkeypatch):
        """La Policía tiene su plan (MG-11): no se le habla del Anexo 1."""
        _r, llamadas = _motor(monkeypatch, BICARBONATO, eps="POLICIA NACIONAL")
        assert llamadas
        assert C.TITULO_DEL_DATO not in llamadas[0][0]

    def test_lo_que_el_motor_escribe_solo_no_llama_a_la_ia(self, monkeypatch):
        """G-60 sigue igual: el omeprazol lo escribe el motor."""
        r, llamadas = _motor(monkeypatch, OMEPRAZOL)
        assert not llamadas
        assert "ANEXO 1, SECCIÓN A2, N.° 1134" in r.dictamen


def test_los_datos_del_anexo_siguen_completos():
    with open(C._DATOS / C.ARCHIVO_DEL_ANEXO, encoding="utf-8") as fh:
        datos = json.load(fh)
    assert [f["n"] for f in datos["a1"]] == list(range(1, 1133))
