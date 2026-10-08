"""08-10-2026: las citas inventadas se le devuelven a la IA una vez, con la lista.

La batería de verdad del 08-10 con el D7 (`BATERIA_IA_20261008_d7_b2.xlsx`,
78 escritos, Groq) dejó 42 NO LISTO, y 32 de ellos por un hallazgo GRAVE del
revisor de citas. Casi todos eran textos que la IA puso entre comillas como si
fueran de una norma, y no lo son:

    «EL DERECHO A LA SALUD ES INTEGRAL Y SE GARANTIZA SU ACCESO SIN
     DISCRIMINACIÓN» (N03-2), «LA HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE
     PLENA PRUEBA MÉDICO-LEGAL» (N08-1, N24-1)…

La orden del prompt (D7) no alcanzó: la IA puso menos comillas (100 → 82),
pero siguió inventando. El motor ya tenía un reintento (R-CEREBRO #1) que le
devuelve el escrito a la IA con la lista de defectos graves, pero ese reintento
no miraba la revisión de citas. Decisión de Yesid del 08-10 («Segundo intento
con la lista»): cuando el revisor encuentra algo grave en lo que escribió la
IA, se le pide el escrito una vez más, diciéndole exactamente qué quitar. Si
vuelve a inventar, queda NO LISTO como hoy: el motor no vuelve paráfrasis la
cita falsa (decisión del 07-10).

Los escritos son de la batería: casos inventados, sin pacientes.
"""

from __future__ import annotations

import pytest


def defectos_de_la_revision_de_citas(*a, **k):
    from app.services.validador_dictamen import defectos_de_la_revision_de_citas as f

    return f(*a, **k)


# N03-1 de la batería del D7: salió LISTO, sin citas entre comillas. Se le
# agrega el código de la glosa («LA GLOSA CO0801»), que el reintento de hoy
# también pide: así ningún otro defecto dispara el reintento en estas pruebas.
ESCRITO_LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO INCLUIDOS EN LA "
    "COBERTURA, DADO QUE EL ÍTEM FACTURADO CORRESPONDE AL ECOCARDIOGRAMA TRANSTORÁCICO "
    "CON CUPS 881202, VALOR OBJETADO $ 310.000, EL CUAL ESTÁ INTEGRADO EN EL PLAN DE "
    "BENEFICIOS EN SALUD CON CARGO A LA UPC, EXPRESAMENTE REGULADO POR LA RESOLUCIÓN "
    "2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025) DEL MINISTERIO DE "
    "SALUD Y PROTECCIÓN SOCIAL. SI LA OBJECIÓN DE LA ENTIDAD PAGADORA INVOCA UNA "
    "EXCLUSIÓN ESPECÍFICA, CORRESPONDE AL PAGADOR APORTAR LOS FUNDAMENTOS NORMATIVOS Y "
    "FÁCTICOS QUE SUSTENTEN DICHA EXCLUSIÓN, EN APLICACIÓN DEL PRINCIPIO DE CARGA "
    "DINÁMICA DE LA PRUEBA. LA LEY 1751 DE 2015 GARANTIZA LA INTEGRALIDAD DEL DERECHO "
    "FUNDAMENTAL A LA SALUD Y PROHÍBE FRAGMENTAR LA ATENCIÓN POR RAZONES DE COBERTURA. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
CITA_INVENTADA = "EL DERECHO A LA SALUD ES INTEGRAL Y SE GARANTIZA SU ACCESO SIN DISCRIMINACIÓN"
# El mismo escrito con la cita inventada de N03-2: lo demás está bien, así que
# hoy ningún otro defecto dispara el reintento.
ESCRITO_CON_CITA = ESCRITO_LIMPIO.replace(
    " SE SOLICITA EL LEVANTAMIENTO",
    f' EL ARTÍCULO 6 DE LA LEY 1751 DE 2015 DISPONE: "{CITA_INVENTADA}". SE SOLICITA EL '
    "LEVANTAMIENTO",
)
# N03-2 tal cual salió: tres citas inventadas y una afirmación sin soporte.
ESCRITO_N03_2 = (
    "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO INCLUIDOS "
    "EN LA COBERTURA, INTERPUESTA POR LA ENTIDAD RECLAMANTE, RESPECTO DEL PROCEDIMIENTO "
    "FACTURADO POR EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE, CORRESPONDIENTE A UN "
    "ECOCARDIOGRAMA TRANSTORÁCICO. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO NO "
    "ESTÁ CUBIERTO NO SE AJUSTA A LA REALIDAD CONTRACTUAL NI A LOS CRITERIOS CLÍNICOS. "
    "PRIMERO, EL CUPS ASOCIADO AL PROCEDIMIENTO, TAL COMO CONSTA EN LA FACTURA, ESTÁ "
    "INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD DE LA UPC. SEGUNDO, LA INDICACIÓN CLÍNICA "
    "DEL ECOCARDIOGRAMA TRANSTORÁCICO FUE DOCUMENTADA EN LA HISTORIA CLÍNICA DEL PACIENTE, "
    "CUMPLIENDO CON LOS REQUISITOS DE PERTINENCIA Y NECESIDAD. TERCERO, LA RESOLUCIÓN 2765 "
    "DE 2025 DEL MINISTERIO DE SALUD RECONOCE EXPRESAMENTE LA COBERTURA DE ESTUDIOS DE "
    "DIAGNÓSTICO POR IMAGEN EN PACIENTES CON SOSPECHA DE ENFERMEDAD CARDIOVASCULAR. EL "
    "FUNDAMENTO LEGAL SE BASA EN EL ARTÍCULO 48 DE LA LEY 1751 DE 2015, QUE DISPONE: "
    '"EL DERECHO A LA SALUD ES INTEGRAL Y SE GARANTIZA SU ACCESO SIN DISCRIMINACIÓN"; EN '
    'EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE ESTABLECE: "LAS ENTIDADES DEBEN '
    'RESPONDER EN DIEZ (10) DÍAS HÁBILES A LOS REQUERIMIENTOS DE LOS USUARIOS"; Y EN EL '
    'ARTÍCULO 2 DEL DECRETO 780 DE 2016, QUE INDICA: "LOS PROCEDIMIENTOS DIAGNÓSTICOS DEL '
    'PLAN DE BENEFICIOS SON OBLIGATORIOS PARA LOS ASEGURADORES". EN ESE ORDEN DE IDEAS, '
    "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA CO0801 Y EL RECONOCIMIENTO "
    "INTEGRO."
)
GLOSA = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - SE GLOSA POR SER UN "
    "SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD - CUPS 881202 - "
    "ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 310.000"
)
MARCA_REINTENTO = "TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS"


def _xml(argumento: str) -> str:
    return f"<paciente>N/A</paciente><argumento>{argumento}</argumento>"


# ── 1. La lista que se le devuelve a la IA ───────────────────────────────
class TestLaListaDeLaRevisionDeCitas:
    def test_la_cita_inventada_va_en_la_lista_con_su_texto(self):
        defectos = defectos_de_la_revision_de_citas(
            _xml(ESCRITO_CON_CITA), eps="SANITAS", evidencia="", documentos_recibidos=set()
        )
        assert len(defectos) == 1
        (d,) = defectos
        assert CITA_INVENTADA in d["mensaje"]
        # No se le pide «quitar las comillas»: eso deja lo inventado sin comillas.
        assert "ni entre comillas ni sin ellas" in d["sugerencia"]
        assert "NORMATIVA CON TEXTO LITERAL" in d["sugerencia"]

    def test_el_escrito_real_n03_2_trae_sus_cuatro_hallazgos(self):
        defectos = defectos_de_la_revision_de_citas(
            _xml(ESCRITO_N03_2), eps="SANITAS", evidencia="", documentos_recibidos=set()
        )
        reglas = sorted(d["regla"] for d in defectos)
        assert reglas.count("revision_de_citas_cita_literal_falsa") == 3
        assert reglas.count("revision_de_citas_afirmacion_sin_soporte") == 1
        (sin_soporte,) = [d for d in defectos if d["regla"].endswith("afirmacion_sin_soporte")]
        assert "HISTORIA CLÍNICA" in sin_soporte["mensaje"]
        assert "no recibiste" in sin_soporte["mensaje"]

    def test_sin_citas_no_hay_nada_que_devolver(self):
        assert (
            defectos_de_la_revision_de_citas(
                _xml(ESCRITO_LIMPIO), eps="SANITAS", evidencia="", documentos_recibidos=set()
            )
            == []
        )

    def test_la_misma_cita_dos_veces_va_una_sola_vez(self):
        doble = ESCRITO_CON_CITA.replace(
            " SE SOLICITA EL LEVANTAMIENTO",
            f' REITERA QUE "{CITA_INVENTADA}". SE SOLICITA EL LEVANTAMIENTO',
        )
        defectos = defectos_de_la_revision_de_citas(
            _xml(doble), eps="SANITAS", evidencia="", documentos_recibidos=set()
        )
        assert len(defectos) == 1

    def test_la_clausula_que_si_esta_en_la_base_no_gasta_un_reintento(self, monkeypatch):
        """N11-2 y N12-2 de la batería citan una cláusula del contrato cargado. El
        revisor la busca en la base de la entidad; el reintento, igual."""
        import app.services.citation_verifier as cv

        clausula = (
            "REGULAR LAS RELACIONES ENTRE LAS PARTES PARA LA PRESTACIÓN DE LOS SERVICIOS "
            "DE SALUD A LOS AFILIADOS"
        )
        escrito = ESCRITO_LIMPIO.replace(
            " SE SOLICITA EL LEVANTAMIENTO",
            f' LA CLÁUSULA PRIMERA DEL CONTRATO TIENE POR OBJETO "{clausula}". SE SOLICITA EL '
            "LEVANTAMIENTO",
        )
        sin_base = defectos_de_la_revision_de_citas(
            _xml(escrito), eps="SANITAS", evidencia="", documentos_recibidos=set()
        )
        pedidas: list = []

        def _de_la_base(eps=None):
            pedidas.append(eps)
            return [cv.Clausula("PRIMERA", clausula + ".", "OBJETO")]

        monkeypatch.setattr(cv, "textos_de_las_clausulas", _de_la_base)
        con_base = defectos_de_la_revision_de_citas(
            _xml(escrito), eps="SANITAS", evidencia="", documentos_recibidos=set()
        )
        assert len(sin_base) == 1 and con_base == []
        assert "SANITAS" in pedidas

    def test_si_el_revisor_falla_no_se_inventa_ningun_defecto(self, monkeypatch):
        import app.services.citation_verifier as cv

        def _revienta(*a, **k):
            raise RuntimeError("sin corpus")

        monkeypatch.setattr(cv, "verificar_citas", _revienta)
        assert defectos_de_la_revision_de_citas(_xml(ESCRITO_CON_CITA), eps="SANITAS") == []


# ── 2. El motor completo, con la glosa N03 de la batería ─────────────────
class _Indice:
    """El servidor de soportes, sin nada para esta factura inventada."""

    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


async def _motor(monkeypatch, *, primera: str, segunda: str):
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    llamadas: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        return _xml(segunda if MARCA_REINTENTO in user else primera), "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="SANITAS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura="HUS9950302000",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, llamadas


def _reintentos(llamadas: list[str]) -> list[str]:
    return [u for u in llamadas if MARCA_REINTENTO in u]


@pytest.mark.asyncio
async def test_la_cita_inventada_se_devuelve_y_el_segundo_escrito_queda(monkeypatch):
    resultado, llamadas = await _motor(
        monkeypatch, primera=ESCRITO_CON_CITA, segunda=ESCRITO_LIMPIO
    )
    (reintento,) = _reintentos(llamadas)
    assert CITA_INVENTADA in reintento
    assert "ni entre comillas ni sin ellas" in reintento
    assert "SIN DISCRIMINACIÓN" not in (resultado.dictamen or "")
    assert not any("GRAVE" in m for m in (resultado.motivos_bloqueo or []))


@pytest.mark.asyncio
async def test_sin_citas_inventadas_no_se_gasta_un_reintento(monkeypatch):
    _, llamadas = await _motor(monkeypatch, primera=ESCRITO_LIMPIO, segunda=ESCRITO_CON_CITA)
    assert _reintentos(llamadas) == []


@pytest.mark.asyncio
async def test_si_vuelve_a_inventar_queda_no_listo_y_la_cita_no_se_toca(monkeypatch):
    """Decisión del 07-10: la cita falsa no se vuelve paráfrasis."""
    resultado, llamadas = await _motor(
        monkeypatch, primera=ESCRITO_CON_CITA, segunda=ESCRITO_CON_CITA
    )
    # Un solo segundo intento: el tercero sería el mismo pedido, y con la
    # temperatura baja la IA contesta lo mismo (revisión del 08-10).
    assert len(_reintentos(llamadas)) == 1
    assert resultado.bloqueado_para_radicar
    assert any("GRAVE" in m for m in (resultado.motivos_bloqueo or []))
    assert CITA_INVENTADA in (resultado.dictamen or "")


# ── 3. La batería anota lo que pasó con el segundo intento ───────────────
# 08-10-2026, tarde: la batería de verdad con este cambio (código 272c2759)
# no bajó las citas, y los análisis con cita no tardaron más. Nada decía si el
# segundo intento se pidió, si contestó, si falló o si el motor lo descartó.
# `tools/probar_ia.py` anota ahora cada llamada y los avisos del motor.
def _pia():
    import sys
    from pathlib import Path

    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    import probar_ia

    return probar_ia


async def _motor_con_registro(monkeypatch, *, primera: str, segunda: str, falla_el_reintento=False):
    import logging

    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    pia = _pia()
    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    registro = logging.getLogger("motor_glosas")
    monkeypatch.setattr(registro, "handlers", list(registro.handlers))

    async def fake(self, system, user, eps="", codigo="", **k):
        if MARCA_REINTENTO in user:
            if falla_el_reintento:
                raise RuntimeError("Error code: 429 - rate_limit_exceeded")
            return _xml(segunda), "groq/openai/gpt-oss-120b"
        return _xml(primera), "groq/openai/gpt-oss-120b"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    llamadas = pia.anotar_llamadas(gs.GlosaService)
    avisos = pia.anotar_avisos()
    data = GlosaInput(
        eps="SANITAS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura="HUS9950302000",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, pia.segundo_intento(llamadas, avisos), llamadas


@pytest.mark.asyncio
async def test_la_bateria_dice_que_el_motor_se_quedo_con_la_segunda(monkeypatch):
    _, dice, llamadas = await _motor_con_registro(
        monkeypatch, primera=ESCRITO_CON_CITA, segunda=ESCRITO_LIMPIO
    )
    assert [ll["reintento"] for ll in llamadas].count(True) == 1
    assert "se pidió y contestó groq/openai/gpt-oss-120b" in dice
    assert dice.endswith("el motor se quedó con la segunda")


@pytest.mark.asyncio
async def test_la_bateria_dice_por_que_se_quedo_con_la_primera(monkeypatch):
    _, dice, _ = await _motor_con_registro(
        monkeypatch, primera=ESCRITO_CON_CITA, segunda=ESCRITO_CON_CITA
    )
    # Un reintento, descartado; el tercero sería el mismo pedido y no se paga.
    assert "el motor se quedó con la primera" in dice
    assert "revision_de_citas_cita_literal_falsa" in dice  # con qué venía cada una


@pytest.mark.asyncio
async def test_la_bateria_dice_que_el_segundo_intento_fallo(monkeypatch):
    """Un 429 de Groq: la llamada falla rápido y queda la primera respuesta."""
    resultado, dice, llamadas = await _motor_con_registro(
        monkeypatch, primera=ESCRITO_CON_CITA, segunda=ESCRITO_LIMPIO, falla_el_reintento=True
    )
    (reintento,) = [ll for ll in llamadas if ll["reintento"]]
    assert "429" in reintento["error"]
    assert "se pidió y falló" in dice and "el reintento falló" in dice
    assert CITA_INVENTADA in (resultado.dictamen or "")


def test_la_marca_del_reintento_es_la_del_motor():
    """La batería reconoce el segundo intento por esta frase del motor."""
    from app.services.validador_dictamen import construir_instruccion_retry

    instruccion = construir_instruccion_retry([{"regla": "x", "mensaje": "y"}])
    assert _pia().MARCA_DEL_REINTENTO in instruccion
