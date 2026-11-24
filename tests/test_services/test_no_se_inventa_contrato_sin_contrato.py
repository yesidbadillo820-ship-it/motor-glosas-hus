"""Con una entidad sin contrato, el escrito no afirma un contrato.

24-11-2026 — UISALUD, factura HUS0000550157. La respuesta a la glosa inicial
(GI-30-5502-2026, trámite DGH 190118) dijo, en una glosa SO4201 de UISALUD, que
la lista de precios «SE ENCUENTRA INTEGRADA EN EL ANEXO TARIFARIO ADJUNTO AL
CONTRATO, HA SIDO VALIDADA POR EL MINISTERIO DE SALUD». Con UISALUD no hay
contrato, y Yesid lo dijo así el 24-11: «con ellos no hay contracto». Ese anexo
no existe. El freno del contrato sin fecha (`afirmaciones_del_contrato`) no lo
veía: no habla de la vigencia ni de la tarifa del contrato, sino de que el
contrato existe y trae su anexo.

Lo que se probó y por qué:

1. El detector (`afirmaciones_de_un_contrato`) marca las tres frases reales de
   esa respuesta, y no marca lo negado, lo condicionado, lo que dice la entidad,
   lo que dice una norma ni lo citado. «UISALUD AFIRMA QUE…» es de la entidad,
   aunque el nombre que llega sea «UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD».
2. Solo aplica cuando el motor no le conoce ningún contrato a la entidad
   (`glosa_service._entidad_sin_contrato`): con un contrato, vencido o vigente,
   nombrar su anexo es correcto.
3. En el motor completo, con la IA simulada: el escrito que afirma el contrato
   pide un segundo intento y, si la IA insiste, queda NO LISTO. Es un defecto del
   texto, no un dato que falta.
"""

from __future__ import annotations

from datetime import date

import pytest

UISALUD = "UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD"
MARCA = "EL ESCRITO AFIRMA UN CONTRATO QUE EL MOTOR NO CONOCE CON ESTA ENTIDAD"
MOTIVO = "Afirma un contrato que el motor no conoce con esta entidad"

# Las tres frases de la respuesta GI-30-5502-2026 (anexo 2 del informe del 24-11).
FRASES_REALES = [
    "LA LISTA DE PRECIOS CORRESPONDIENTE AL PROCEDIMIENTO FACTURADO SE ENCUENTRA INTEGRADA EN "
    "EL ANEXO TARIFARIO ADJUNTO AL CONTRATO, HA SIDO VALIDADA POR EL MINISTERIO DE SALUD, Y LA "
    "TARIFA APLICABLE ES SOAT PLENO SEGÚN EL MANUAL TARIFARIO SOAT 2026.",
    "EN PRIMER LUGAR, EL ANEXO TARIFARIO ADJUNTO AL CONTRATO INSTITUCIONAL CONTIENE LA LISTA DE "
    "PRECIOS VIGENTE Y FUE ENTREGADO EN EL EXPEDIENTE.",
    "LA AFIRMACIÓN NO SE AJUSTA A LA REALIDAD DOCUMENTAL PORQUE (I) LA LISTA DE PRECIOS VIGENTE "
    "SE ENCUENTRA ADJUNTA EN EL ANEXO TARIFARIO DEL CONTRATO.",
]

AFIRMAN_UN_CONTRATO = FRASES_REALES + [
    "EL ANEXO TARIFARIO CONTRACTUAL FIJA EL VALOR DE LA CONSULTA.",
    "EL CONTRATO SUSCRITO CON LA ENTIDAD DEFINE LA TARIFA DEL SERVICIO.",
    # Lo que ya marcaba el freno sin fecha también cuenta: no hay tarifa pactada.
    "EL VALOR FACTURADO CORRESPONDE A LA TARIFA PACTADA ENTRE LAS PARTES.",
    "EL SERVICIO SE FACTURÓ CONFORME A LO PACTADO.",
]

NO_AFIRMAN = [
    # La premisa fija del motor sin contrato (`_premisa_del_contrato`).
    "NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA CONVENIDA DISTINTA.",
    "AL NO EXISTIR UN CONTRATO SUSCRITO ENTRE LAS PARTES, APLICA EL MANUAL TARIFARIO SOAT.",
    "SIN CONTRATO SUSCRITO, LA TARIFA ES LA DEL MANUAL TARIFARIO SOAT.",
    "NO HAY ANEXO TARIFARIO DEL CONTRATO.",
    "NINGÚN ANEXO TARIFARIO DEL CONTRATO SE HA APORTADO.",
    # Lo condicionado.
    "SI EXISTIERA UN CONTRATO SUSCRITO, LA TARIFA SERÍA LA PACTADA.",
    # Lo que dice la entidad, con el nombre corto y con el genérico.
    "UISALUD AFIRMA QUE EL ANEXO TARIFARIO DEL CONTRATO FIJA OTRO VALOR.",
    "UISALUD SOSTIENE QUE LA TARIFA PACTADA ES MENOR.",
    "LA ENTIDAD SEÑALA QUE EL CONTRATO SUSCRITO NO EXISTE.",
    # Lo que dice una norma.
    "EL DECRETO 4747 DE 2007 EXIGE QUE EL CONTRATO SUSCRITO ENTRE LAS PARTES DEFINA LA TARIFA.",
    # Lo citado.
    "LA ENTIDAD ESCRIBIÓ «EL ANEXO TARIFARIO DEL CONTRATO NO APLICA».",
    # El anexo de la Res. 100 de 2026 no es el de un contrato (`maos`).
    "EL ACTO Y SU ANEXO TARIFARIO FUERON COMUNICADOS A SU ENTIDAD POR CORREO ELECTRÓNICO.",
    "LA TARIFA APLICADA ES LA DEL MANUAL TARIFARIO SOAT 2026.",
]


# ═══════════════════════════════════════════════════════════════════════
#  1 · El detector
# ═══════════════════════════════════════════════════════════════════════


class TestElDetector:
    @pytest.mark.parametrize("frase", AFIRMAN_UN_CONTRATO)
    def test_marca_lo_que_afirma_un_contrato(self, frase):
        from app.services.contrato_sin_fecha import afirmaciones_de_un_contrato

        assert afirmaciones_de_un_contrato(frase, eps=UISALUD), frase

    @pytest.mark.parametrize("frase", NO_AFIRMAN)
    def test_no_marca_lo_que_no_afirma(self, frase):
        from app.services.contrato_sin_fecha import afirmaciones_de_un_contrato

        assert afirmaciones_de_un_contrato(frase, eps=UISALUD) == [], frase

    def test_el_hospital_como_sujeto_si_afirma(self):
        """«SANTANDER» es del nombre del hospital: no se toma por la entidad."""
        from app.services.contrato_sin_fecha import afirmaciones_de_un_contrato

        frase = (
            "LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER AFIRMA QUE EL CONTRATO SUSCRITO "
            "FIJA LA TARIFA."
        )
        assert afirmaciones_de_un_contrato(frase, eps=UISALUD)
        assert afirmaciones_de_un_contrato(frase, eps="DEPARTAMENTO DE SANTANDER")

    def test_el_freno_sin_fecha_no_se_ensancha(self):
        """`afirmaciones_del_contrato` sigue igual: el anexo del contrato no es su
        vigencia ni su tarifa, y con un contrato de verdad nombrarlo es correcto."""
        from app.services.contrato_sin_fecha import afirmaciones_del_contrato

        assert afirmaciones_del_contrato(FRASES_REALES[0], eps=UISALUD) == []
        assert afirmaciones_del_contrato(FRASES_REALES[2], eps=UISALUD) == []


class TestLaFichaSinContrato:
    def test_la_de_uisalud(self):
        from app.services.contrato_sin_fecha import es_ficha_sin_contrato
        from app.services.glosa_ia_prompts import get_contrato

        assert es_ficha_sin_contrato(get_contrato(UISALUD))
        assert es_ficha_sin_contrato(get_contrato("UISALUD", date(2026, 8, 4)))

    def test_ni_sin_ficha_ni_con_contrato(self):
        from app.services.contrato_sin_fecha import es_ficha_sin_contrato
        from app.services.glosa_ia_prompts import get_contrato

        assert not es_ficha_sin_contrato(None)
        assert not es_ficha_sin_contrato({})
        assert not es_ficha_sin_contrato(get_contrato("FAMISANAR", date(2026, 6, 1)))


class TestLaEntidadSinContrato:
    def test_uisalud_no_tiene(self):
        from app.services.glosa_ia_prompts import get_contrato
        from app.services.glosa_service import _entidad_sin_contrato

        assert _entidad_sin_contrato(UISALUD, get_contrato(UISALUD))

    @pytest.mark.parametrize("eps", ["NUEVA EPS", "DISPENSARIO MEDICO", "FAMISANAR", "COOSALUD"])
    def test_con_un_contrato_vencido_o_vigente_no(self, eps):
        """NUEVA EPS y el Dispensario tienen el contrato vencido, y su ficha también
        dice «sin relación contractual»: el contrato existe y la malla lo sabe."""
        from app.services.glosa_ia_prompts import get_contrato
        from app.services.glosa_service import _entidad_sin_contrato

        assert not _entidad_sin_contrato(eps, get_contrato(eps))


def test_la_marca_de_bloqueo_es_un_defecto():
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    assert (MARCA, MOTIVO) in MARCAS_DE_BLOQUEO
    assert MOTIVO not in MOTIVOS_QUE_SON_DATOS
    # El recuadro no lleva «argumentación»: si la llevara, el papel que se radica
    # lo tomaría por el escrito y no lo quitaría.
    assert "ARGUMENTACI" not in MARCA


# ═══════════════════════════════════════════════════════════════════════
#  2 · El motor completo, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════

# La glosa SO4201 de UISALUD a la consulta de urgencias (glosa inicial 191706).
SO_UISALUD = (
    "SO4201 - EXISTE AUSENCIA TOTAL, PARCIAL O INCONSISTENCIA DE LA LISTA DE PRECIOS - CUPS "
    "890701 - CONSULTA DE URGENCIAS POR MEDICINA GENERAL - Valor objetado: $ 24.900 - SE "
    "RECONOCEN TARIFAS SOAT EXPRESADAS EN UVB, CONFORME A LA NORMATIVIDAD VIGENTE (CIRCULAR 047 "
    "DE 2025) PARA LOS CASOS EN LOS QUE NO EXISTE RELACIÓN CONTRACTUAL ENTRE EL PRESTADOR Y EL "
    "PAGADOR. VR FACTURADO $114.900 VR A RECONOCER $90.000 VR GLOSA $24.900"
)
ESCRITO_LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA SO4201 POR CONCEPTO DE AUSENCIA DE LA LISTA DE PRECIOS, "
    "INTERPUESTA POR UISALUD, POR VALOR OBJETADO DE $ 24.900, DADO QUE LA CONSULTA SE PRESTÓ EN "
    "LA ATENCIÓN INICIAL DE URGENCIAS Y LA ENTIDAD NO PRECISA QUÉ DOCUMENTO DE LA LISTA DE "
    "PRECIOS FALTA. DE CONFORMIDAD CON LA RESOLUCIÓN 2284 DE 2023, LAS GLOSAS DEBEN SER "
    "PRECISAS. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
ESCRITO_INVENTA = ESCRITO_LIMPIO.replace(
    "DADO QUE LA CONSULTA",
    "DADO QUE LA LISTA DE PRECIOS CORRESPONDIENTE AL PROCEDIMIENTO FACTURADO SE ENCUENTRA "
    "INTEGRADA EN EL ANEXO TARIFARIO ADJUNTO AL CONTRATO, HA SIDO VALIDADA POR EL MINISTERIO DE "
    "SALUD, Y LA CONSULTA",
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(
    monkeypatch, glosa, escritos, eps=UISALUD, contratos=None, fecha=date(2026, 8, 4)
):
    """El motor completo; la IA contesta `escritos` en orden (el último se repite)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from tests.test_services.rips_de_prueba import rips_de

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    # La fecha del servicio de la factura (04-08-2026), del RIPS (P-45).
    _rips = rips_de(fecha)
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: _rips)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        escrito = escritos[min(len(llamadas), len(escritos)) - 1]
        return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999950",
        fecha_radicacion=date(2026, 8, 14),
    )
    res = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db=contratos or {})
    return res, llamadas


@pytest.mark.asyncio
async def test_si_insiste_queda_no_listo(monkeypatch):
    res, llamadas = await _analizar(monkeypatch, SO_UISALUD, [ESCRITO_INVENTA])
    assert len(llamadas) == 2, "no hubo segundo intento"
    # El segundo intento le dice a la IA qué frase quitar y por qué.
    assert "El motor no conoce ningún contrato con esta entidad" in llamadas[1]
    assert "ANEXO TARIFARIO ADJUNTO AL CONTRATO" in llamadas[1]
    assert res.bloqueado_para_radicar
    assert MOTIVO in (res.motivos_bloqueo or [])
    # El recuadro rojo es para el auditor: no llega al papel que se radica.
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    assert MARCA in (res.dictamen or "")
    assert MARCA not in quitar_cuadros_de_trabajo(res.dictamen or "")


@pytest.mark.asyncio
async def test_si_corrige_en_el_segundo_intento_no_se_frena(monkeypatch):
    res, llamadas = await _analizar(monkeypatch, SO_UISALUD, [ESCRITO_INVENTA, ESCRITO_LIMPIO])
    assert len(llamadas) == 2
    assert MOTIVO not in (res.motivos_bloqueo or [])
    assert "ANEXO TARIFARIO ADJUNTO" not in (res.dictamen or "")


@pytest.mark.asyncio
async def test_control_el_escrito_limpio_no_se_frena(monkeypatch):
    """Lo que el motor le pega al escrito de una entidad sin contrato tampoco lo frena."""
    res, llamadas = await _analizar(monkeypatch, SO_UISALUD, [ESCRITO_LIMPIO])
    assert MOTIVO not in (res.motivos_bloqueo or [])
    assert MARCA not in (res.dictamen or "")


@pytest.mark.asyncio
async def test_control_con_contrato_nombrar_su_anexo_no_frena(monkeypatch):
    """FAMISANAR tiene contrato: nombrar su anexo tarifario es correcto."""
    from app.main import CONTRATOS_DEFAULT

    escrito = ESCRITO_LIMPIO.replace("UISALUD", "FAMISANAR").replace(
        "DADO QUE LA CONSULTA",
        "DADO QUE EL CÓDIGO APARECE EXPRESAMENTE EN EL ANEXO TARIFARIO DEL CONTRATO "
        "S-13-1-03-1-04958, Y LA CONSULTA",
    )
    glosa = SO_UISALUD.split(" - SE RECONOCEN")[0]
    res, _ = await _analizar(
        monkeypatch,
        glosa,
        [escrito],
        eps="FAMISANAR EPS",
        contratos={"FAMISANAR EPS": CONTRATOS_DEFAULT["FAMISANAR EPS"]},
    )
    assert MOTIVO not in (res.motivos_bloqueo or [])
