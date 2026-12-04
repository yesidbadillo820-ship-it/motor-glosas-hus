"""Sin la fecha del servicio: el recuadro dice «no determinado» y el escrito no afirma el contrato.

14-10-2026 — decisión de Yesid del 14-10 (batería b5dd0fd1, hallazgos H07 y H17).

La pregunta: «Sin la fecha del servicio, hoy el recuadro del papel puede decir
"contrato con vigencia terminada" y "se liquida a SOAT pleno", y el escrito puede
afirmar la tarifa del contrato. ¿Qué hacemos?»

La respuesta de Yesid, textual: «No determinado, y NO LISTO — El recuadro dice "no
determinado (falta la fecha del servicio)", sin liquidación. Si el escrito afirma la
vigencia o la tarifa del contrato, segundo intento y NO LISTO.»

Lo que se probó y por qué:

1. El recuadro del papel (las casillas Contrato y Tarifa). Sin la fecha del
   servicio y con el contrato de hoy ya terminado (COMPENSAR, NUEVA EPS, el
   Dispensario…), el motor pisaba las casillas con la ficha: «CONTRATO CON VIGENCIA
   TERMINADA: CSS009-2024 (VENCIÓ 2026-04-03)» y «TARIFA NO DETERMINADA — … SE
   LIQUIDA A SOAT PLENO…». Ahora dicen «NO DETERMINADO (FALTA LA FECHA DEL
   SERVICIO)», sin ninguna liquidación. La ficha no cambia: la sigue nombrando el
   aviso del auditor, que no se radica, y qué tarifa rige y la cuenta son los de
   antes (MG-06, P-43).
2. El escrito. N15-2 (COMPENSAR, FA0201, sin fecha) salió LISTO con «EL VALOR
   TARIFADO POR EL CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES». Ahora la frase
   que afirma la vigencia o la tarifa del contrato pide un segundo intento y, si la
   IA insiste, deja el escrito NO LISTO (como el cobro doble, MG-01). No cuentan:
   nombrar el contrato sin afirmar nada («ENTRE LAS PARTES EXISTE EL CONTRATO X»),
   lo negado, lo condicionado, lo que se le atribuye a la entidad, lo citado entre
   comillas y lo genérico («SEGÚN CONTRATO»).
3. La red del contrato vencido (`_no_afirmar_contrato_vencido`) medía contra hoy y
   no recibía la fecha. Ahora la recibe y, sin ella, no reescribe lo que escribió la
   IA: su texto («EL CONTRATO QUE RIGIÓ LA RELACIÓN…») también afirmaba que el
   contrato rigió. El texto fijo sigue como antes (revisión en contra, R2: ver
   `test_sin_fecha_no_se_afirma_el_contrato_revision.py`).
4. La autocrítica no puede meter la afirmación en un escrito que no la traía.

«Sin la fecha del servicio» es lo que el motor ya trataba así (la ficha de
`get_contrato` sin fecha y con el contrato terminado). La fecha de radicación como
fecha del servicio es otra pregunta (P-45) y no se toca.

30-11-2026: el ejemplo pasó de COMPENSAR a SUMIMEDICAL (contrato FPS23-050, terminó el
31-07-2026). La malla del 18-11-2026 prorrogó el CSS009-2024 de COMPENSAR hasta el
03-04-2027, y con él ya no hay contrato terminado que mostrar.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.services.glosa_ia_prompts import NO_AFIRMAR_SIN_FECHA, get_contrato
from tests.test_services.rips_de_prueba import rips_de

# El texto del recuadro, escrito aquí y no importado: así los controles de abajo
# corren también con el código de antes (2f9e0868) y se ve que no cambian.
CONTRATO_SIN_FECHA = "NO DETERMINADO (FALTA LA FECHA DEL SERVICIO)"
TARIFA_SIN_FECHA = "NO DETERMINADA (FALTA LA FECHA DEL SERVICIO)"

MOTIVO = "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio"

# El escrito real de N15-2 (batería b5dd0fd1, vuelta 2), la oración que se marcó.
N15_2 = (
    "LA AFIRMACION DE LA AUDITORIA DE QUE EL SERVICIO DEBERÍA SER RECHAZADO POR SUPUESTO "
    "DE LIMITE MENSUAL NO SE AJUSTA A LA REALIDAD OPERATIVA, YA QUE EL PROCEDIMIENTO DE "
    "CONTROL ES UN SERVICIO ESPECIALIZADO NO SUJETO A CUOTAS MENSUALES, Y LA FACTURACIÓN SE "
    "REALIZÓ CON BASE EN EL CUPS CORRECTO Y EN EL VALOR TARIFADO POR EL CONTRATO QUE RIGIÓ "
    "LA RELACIÓN ENTRE LAS PARTES."
)

AFIRMAN = [
    N15_2,
    "EL SERVICIO SE FACTURÓ CONFORME AL CONTRATO FPS23-050 VIGENTE A LA FECHA DE PRESTACIÓN.",
    "EL CONTRATO 02-01-06-00077-2017 SE ENCUENTRA VIGENTE ENTRE LAS PARTES.",
    "EL CONTRATO 440-DIGSA/DMBUG-2025 PERMANECE VIGENTE HASTA 30 DE JULIO DE 2026.",
    "LA TARIFA PACTADA ES SOAT -15 %, QUE LA ENTIDAD DESCONOCE.",
    "EL VALOR FACTURADO CORRESPONDE AL VALOR PACTADO PARA LA CONSULTA.",
    "LA TARIFA SOAT UVB VIGENTE -15 % ESTABLECIDA EN EL CONTRATO FPS23-050 SE RESPETÓ.",
    "LA ATENCIÓN SE PRESTÓ EN VIGENCIA DEL CONTRATO FPS23-050.",
    "FACTURADO CONFORME A LA TARIFA NO DETERMINADA Y REGIDO POR EL CONTRATO FPS23-050.",
    "RESULTA CUBIERTO SEGÚN EL CONTRATO 068-5-200004-26 VIGENTE EN LA FECHA DE PRESTACIÓN.",
    "EL SERVICIO SE PRESTÓ BAJO EL CONTRATO 02-01-06-00077-2017.",
    "EL SERVICIO FUE PRESTADO CONFORME A LOS TÉRMINOS CONTRACTUALES VIGENTES.",
    "EL CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES ESTABLECE LA TARIFA.",
]

NO_AFIRMAN = [
    # Nombrar el contrato sin afirmar su vigencia ni su tarifa (la premisa sin fecha).
    "ENTRE LAS PARTES EXISTE EL CONTRATO FPS23-050, SUSCRITO CON SUMIMEDICAL.",
    # Lo genérico, sin artículo ni número (N15-2, primera oración).
    "DADO QUE EL SUPUESTO DE LIMITACIÓN MENSUAL NO CORRESPONDE A LA CAUSAL APLICADA, EN EL "
    "PERIODO FACTURADO SEGÚN CONTRATO.",
    # La negación.
    "EL CONTRATO FPS23-050 NO SE ENCUENTRA VIGENTE, POR LO QUE MAL PUEDE LA ENTIDAD "
    "INVOCAR UN TOPE DERIVADO DE ÉL. BASE TARIFARIA APLICABLE: TARIFA NO DETERMINADA.",
    "EN AUSENCIA DE TARIFA PACTADA APLICABLE RIGE EL MANUAL TARIFARIO.",
    "NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA CONVENIDA DISTINTA.",
    "LA ENTIDAD NO HA APORTADO PRUEBA QUE DEMUESTRE LA EXISTENCIA DE UNA TARIFA PACTADA DISTINTA.",
    "SIN LA FECHA DEL SERVICIO NO ES POSIBLE ESTABLECER QUÉ CONTRATO REGÍA LA ATENCIÓN.",
    # El vencimiento no es la vigencia.
    "EL CONTRATO FPS23-050 VENCIÓ EL 31 DE JULIO DE 2026.",
    # Lo condicionado.
    "SI EL SERVICIO SE PRESTÓ EN VIGENCIA DEL CONTRATO FPS23-050, LA TARIFA PACTADA ES SOAT -15 %.",
    # Lo que se le atribuye a la entidad.
    "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL VALOR SUPERA LA TARIFA PACTADA NO SE AJUSTA A LA "
    "REALIDAD.",
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE MAYOR VALOR FRENTE A LA TARIFA "
    "PACTADA, INTERPUESTA POR SUMIMEDICAL.",
    # Lo citado entre comillas.
    "LA ENTIDAD ESCRIBIÓ «EL VALOR FACTURADO SUPERA LA TARIFA PACTADA».",
    # Lo vigente que no es el contrato.
    "LA NORMATIVA VIGENTE Y LA UVB VIGENTE NO PERMITEN ESE DESCUENTO.",
    "EL HOSPITAL ACTUÓ DE BUENA FE CONFORME AL CONTRATO Y EN EL MARCO LEGAL VIGENTE.",
    # Lo que dice la ley de todos los contratos.
    "LAS ENTIDADES DEBEN RESPETAR LAS TARIFAS PACTADAS EN LOS CONTRATOS DE PRESTACIÓN DE "
    "SERVICIOS.",
]


# ═══════════════════════════════════════════════════════════════════════
#  1 · El detector
# ═══════════════════════════════════════════════════════════════════════


class TestElDetector:
    @pytest.mark.parametrize("frase", AFIRMAN)
    def test_marca_lo_que_afirma_la_vigencia_o_la_tarifa(self, frase):
        from app.services.contrato_sin_fecha import afirmaciones_del_contrato

        assert afirmaciones_del_contrato(frase), frase

    @pytest.mark.parametrize("frase", NO_AFIRMAN)
    def test_no_marca_lo_que_no_afirma(self, frase):
        from app.services.contrato_sin_fecha import afirmaciones_del_contrato

        assert afirmaciones_del_contrato(frase) == [], frase

    def test_dice_donde_esta_la_frase(self):
        from app.services.contrato_sin_fecha import afirmaciones_del_contrato

        (frase,) = afirmaciones_del_contrato(N15_2)
        assert "VALOR TARIFADO POR EL CONTRATO QUE RIGIÓ" in frase

    def test_escrito_vacio(self):
        from app.services.contrato_sin_fecha import afirmaciones_del_contrato

        assert afirmaciones_del_contrato("") == []
        assert afirmaciones_del_contrato(None) == []


class TestQueEsSinFecha:
    def test_la_ficha_sin_fecha_de_compensar(self):
        from app.services.contrato_sin_fecha import es_ficha_sin_fecha

        assert es_ficha_sin_fecha(get_contrato("SUMIMEDICAL", None))

    def test_con_la_fecha_no(self):
        """P-45 no se toca: con una fecha en el formulario la ficha es la de ese día."""
        from app.services.contrato_sin_fecha import es_ficha_sin_fecha

        assert not es_ficha_sin_fecha(get_contrato("SUMIMEDICAL", date(2025, 6, 1)))
        assert not es_ficha_sin_fecha(get_contrato("SUMIMEDICAL", date(2026, 9, 15)))

    def test_ni_sin_ficha(self):
        from app.services.contrato_sin_fecha import es_ficha_sin_fecha

        assert not es_ficha_sin_fecha(None)
        assert not es_ficha_sin_fecha({"numero": "FPS23-050"})


def test_el_texto_del_recuadro_es_el_del_motor():
    from app.services import glosa_ia_prompts as gp

    assert gp.CONTRATO_SIN_FECHA == CONTRATO_SIN_FECHA
    assert gp.TARIFA_SIN_FECHA == TARIFA_SIN_FECHA


# ═══════════════════════════════════════════════════════════════════════
#  2 · NO LISTO es un defecto del escrito, no un dato que falta
# ═══════════════════════════════════════════════════════════════════════


def test_la_marca_de_bloqueo_es_un_defecto():
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    assert (
        "EL ESCRITO AFIRMA EL CONTRATO O SU TARIFA SIN LA FECHA DEL SERVICIO",
        MOTIVO,
    ) in MARCAS_DE_BLOQUEO
    assert MOTIVO not in MOTIVOS_QUE_SON_DATOS


# ═══════════════════════════════════════════════════════════════════════
#  3 · La red del contrato vencido recibe la fecha y, sin ella, no reescribe
# ═══════════════════════════════════════════════════════════════════════


class TestLaRedRecibeLaFecha:
    FRASE = "EL VALOR TARIFADO POR EL CONTRATO VIGENTE ENTRE LAS PARTES."

    def test_sin_la_fecha_no_reescribe(self):
        """Antes ponía «…CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES» (N15-2)."""
        from app.services.glosa_service import _no_afirmar_contrato_vencido

        assert get_contrato("SUMIMEDICAL", None).get("_vigencia_vencida")
        assert (
            _no_afirmar_contrato_vencido(self.FRASE, eps="SUMIMEDICAL", fecha_servicio=None)
            == self.FRASE
        )

    def test_con_la_fecha_sigue_como_antes(self):
        """Control: con la fecha la red mide como siempre (contra hoy)."""
        from app.services.glosa_service import _no_afirmar_contrato_vencido

        r = _no_afirmar_contrato_vencido(self.FRASE, eps="SUMIMEDICAL", fecha_servicio="2026-09-15")
        assert "RIGIÓ LA RELACIÓN ENTRE LAS PARTES" in r

    def test_la_llamada_del_motor_le_pasa_la_fecha(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        i = fuente.index("_dict_y = _no_afirmar_contrato_vencido(")
        assert 'fecha_servicio=locals().get("_fecha_servicio")' in fuente[i : i + 300]


# ═══════════════════════════════════════════════════════════════════════
#  4 · La autocrítica no mete la afirmación
# ═══════════════════════════════════════════════════════════════════════


def _descartes(antes, despues, ficha):
    from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

    return _avisos_de_descarte_de_la_reescritura(
        antes,
        despues,
        eps="SUMIMEDICAL",
        texto_glosa="",
        evidencia="",
        user_prompt="",
        valor="",
        cups="",
        ficha_contrato=ficha,
    )


LIMPIO = "ESE HUS NO ACEPTA LA GLOSA. LA ENTIDAD NO PRECISA LA LIQUIDACIÓN."


def test_la_autocritica_que_afirma_el_contrato_no_se_queda():
    avisos = _descartes(LIMPIO, LIMPIO + " " + N15_2, get_contrato("SUMIMEDICAL", None))
    assert any("vigencia o la tarifa del contrato" in a for a in avisos)


def test_la_autocritica_con_fecha_no_se_mide_asi():
    """Control: con la fecha del servicio el contrato que regía se sabe."""
    avisos = _descartes(LIMPIO, LIMPIO + " " + N15_2, get_contrato("SUMIMEDICAL", date(2025, 6, 1)))
    assert not any("vigencia o la tarifa del contrato" in a for a in avisos)


# ═══════════════════════════════════════════════════════════════════════
#  5 · El motor completo, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════

TA_SUMIMEDICAL = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 1.234.500"
)
FA_SUMIMEDICAL = (
    "FA0201 - SE GLOSA CONFORME AL ARTICULO 30 DE LA LEY 1751 DE 2015 QUE LIMITA LAS "
    "CONSULTAS DE CONTROL A UNA POR MES - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA "
    "- Valor objetado: $ 52.000"
)
ESCRITO_LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS, INTERPUESTA POR SUMIMEDICAL, POR "
    "VALOR OBJETADO DE $ 1.234.500, DADO QUE LA ENTIDAD NO PRECISA LA LIQUIDACIÓN CON QUE "
    "CALCULA SU OBJECIÓN NI EL VALOR QUE RECONOCE. DE CONFORMIDAD CON LA RESOLUCIÓN 2284 DE "
    "2023, LAS GLOSAS DEBEN SER PRECISAS. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
ESCRITO_AFIRMA = ESCRITO_LIMPIO.replace(
    "DADO QUE LA ENTIDAD",
    "DADO QUE EL SERVICIO SE FACTURÓ EN EL VALOR TARIFADO POR EL CONTRATO VIGENTE ENTRE LAS "
    "PARTES Y LA ENTIDAD",
)
ESCRITO_NOMBRA = ESCRITO_LIMPIO.replace(
    "DADO QUE LA ENTIDAD",
    "DADO QUE, AUNQUE ENTRE LAS PARTES EXISTE EL CONTRATO FPS23-050, LA ENTIDAD",
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(monkeypatch, glosa, escritos, fecha=None, casillas="", con_rips=True):
    """El motor completo; la IA contesta `escritos` en orden (el último se repite)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    # P-45 (29-10-2026): la fecha del servicio sale del RIPS, no de la radicación.
    # Con `con_rips=False`, la fecha va solo en la radicación.
    _rips = rips_de(fecha) if con_rips else None
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: _rips)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        escrito = escritos[min(len(llamadas), len(escritos)) - 1]
        return (f"<paciente>N/A</paciente>{casillas}<argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="SUMIMEDICAL",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999941",
        fecha_radicacion=fecha,
    )
    # Como en producción: la base trae el contrato de la entidad (`app.main`), y
    # con él la glosa de tarifa va a la IA y no al texto fijo de «sin contrato».
    from app.main import CONTRATOS_DEFAULT

    res = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={"SUMIMEDICAL": CONTRATOS_DEFAULT["SUMIMEDICAL"]}
    )
    return res, llamadas


def _recuadro(dictamen: str) -> tuple[list[str], list[str]]:
    contrato = re.findall(r"<div><b>Contrato:</b>\s*([^<]*)</div>", dictamen or "")
    tarifa = re.findall(r"<div><b>Tarifa [a-z]+:</b>\s*([^<]*)</div>", dictamen or "")
    return contrato, tarifa


@pytest.fixture(autouse=True)
def _compensar_sin_fecha():
    ficha = get_contrato("SUMIMEDICAL", None)
    assert ficha.get("_vigencia_vencida") and ficha.get("_tarifa_indeterminada"), (
        "SUMIMEDICAL ya no da la ficha sin fecha; estas pruebas necesitan otro pagador"
    )


@pytest.mark.asyncio
async def test_el_recuadro_dice_no_determinado_sin_liquidacion(monkeypatch):
    casillas = f"<contrato>{NO_AFIRMAR_SIN_FECHA}</contrato><tarifa>{NO_AFIRMAR_SIN_FECHA}</tarifa>"
    res, llamadas = await _analizar(
        monkeypatch, TA_SUMIMEDICAL, [ESCRITO_LIMPIO], casillas=casillas
    )
    assert _recuadro(res.dictamen) == ([CONTRATO_SIN_FECHA], [TARIFA_SIN_FECHA])
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    papel = quitar_cuadros_de_trabajo(res.dictamen or "").upper()
    for frase in ("VIGENCIA TERMINADA", "SE LIQUIDA A SOAT PLENO", "FACTOR 0.85"):
        assert frase not in papel, frase
    # El aviso del auditor, que no se radica, sigue nombrando el contrato que terminó.
    assert "FPS23-050" in (res.dictamen or "")
    assert len(llamadas) == 1
    assert MOTIVO not in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_aunque_la_ia_escriba_el_contrato_en_la_casilla(monkeypatch):
    casillas = "<contrato>FPS23-050 VIGENTE</contrato><tarifa>SOAT -15 % PACTADA</tarifa>"
    res, _ = await _analizar(monkeypatch, TA_SUMIMEDICAL, [ESCRITO_LIMPIO], casillas=casillas)
    assert _recuadro(res.dictamen) == ([CONTRATO_SIN_FECHA], [TARIFA_SIN_FECHA])


@pytest.mark.asyncio
async def test_si_insiste_queda_no_listo(monkeypatch):
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [ESCRITO_AFIRMA])
    assert len(llamadas) == 2, "no hubo segundo intento"
    assert "VALOR TARIFADO POR EL CONTRATO VIGENTE" in llamadas[1]
    assert res.bloqueado_para_radicar
    assert MOTIVO in (res.motivos_bloqueo or [])
    # La red ya no la reescribe: el auditor ve lo que escribió la IA.
    assert "QUE RIGIÓ LA RELACIÓN" not in (res.dictamen or "")
    # El recuadro rojo es para el auditor: no llega al papel que se radica.
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    assert "AFIRMA EL CONTRATO O SU TARIFA" in (res.dictamen or "")
    assert "AFIRMA EL CONTRATO O SU TARIFA" not in quitar_cuadros_de_trabajo(res.dictamen or "")


@pytest.mark.asyncio
async def test_si_corrige_en_el_segundo_intento_no_se_frena(monkeypatch):
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [ESCRITO_AFIRMA, ESCRITO_LIMPIO])
    assert len(llamadas) == 2
    assert MOTIVO not in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_n15_2_fuera_del_contrato_tambien(monkeypatch):
    """N15-2: una FA0201 (no toca el contrato) sin fecha. El recuadro queda vacío
    (H17 a, ya en 2f9e0868) y la frase del escrito se frena."""
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR "
        "SUMIMEDICAL, POR VALOR OBJETADO DE $ 52.000. " + N15_2 + " SE SOLICITA EL LEVANTAMIENTO "
        "DE LA GLOSA."
    )
    res, llamadas = await _analizar(monkeypatch, FA_SUMIMEDICAL, [escrito])
    assert len(llamadas) >= 2
    assert MOTIVO in (res.motivos_bloqueo or [])
    assert _recuadro(res.dictamen) == ([], [])


# ── Controles: lo que no debe cambiar ──────────────────────────────────


@pytest.mark.asyncio
async def test_control_nombrar_el_contrato_no_frena(monkeypatch):
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [ESCRITO_NOMBRA])
    assert MOTIVO not in (res.motivos_bloqueo or [])
    assert "ENTRE LAS PARTES EXISTE EL CONTRATO FPS23-050" in (res.dictamen or "")


@pytest.mark.asyncio
async def test_control_con_la_fecha_no_se_frena(monkeypatch):
    """Con la fecha del servicio (SUMIMEDICAL, contrato vigente ese día) nada de esto aplica."""
    res, _ = await _analizar(monkeypatch, TA_SUMIMEDICAL, [ESCRITO_AFIRMA], fecha=date(2025, 6, 1))
    assert MOTIVO not in (res.motivos_bloqueo or [])
    contrato, _ = _recuadro(res.dictamen)
    assert CONTRATO_SIN_FECHA not in contrato


@pytest.mark.asyncio
async def test_p45_con_solo_la_radicacion_se_frena(monkeypatch):
    """29-10-2026 — P-45. Yesid, 28-10-2026: «¿la fecha de radicación vale como fecha
    del servicio? no». La misma fecha del control de arriba, pero solo en la
    radicación y sin RIPS: el escrito que afirma el contrato queda NO LISTO."""
    res, _ = await _analizar(
        monkeypatch, TA_SUMIMEDICAL, [ESCRITO_AFIRMA], fecha=date(2025, 6, 1), con_rips=False
    )
    assert MOTIVO in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_control_fuera_del_contrato_y_sin_fecha_el_recuadro_sigue_vacio(monkeypatch):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, POR VALOR OBJETADO DE "
        "$ 52.000. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    res, _ = await _analizar(monkeypatch, FA_SUMIMEDICAL, [escrito])
    assert _recuadro(res.dictamen) == ([], [])
    assert MOTIVO not in (res.motivos_bloqueo or [])
