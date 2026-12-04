"""Sin la fecha del servicio, la IA no recibe contrato ni tarifa para afirmar (09-10-2026).

Batería 71cab92a, hallazgo C07. Seis escritos que salieron LISTO afirmaban el
estado del contrato o confesaban una tarifa sin determinar:

    «…VIGENTE EN EL MOMENTO DE LA PRESTACIÓN»
    «…VENCIDO EN EL PERIODO DE ATENCIÓN»
    «CONTRATO CON VIGENCIA TERMINADA 02-01-06-00077-2017»
    «FACTURADO CONFORME A LA TARIFA NO DETERMINADA»

y en los seis el propio motor avisaba «Falta la fecha del servicio para saber
qué contrato y tarifa rigen». Sin fecha nadie sabe si el contrato regía.

La causa: la ficha sin fecha («CONTRATO CON VIGENCIA TERMINADA…», «TARIFA NO
DETERMINADA…») está hecha para el recuadro del papel, pero se le entregaba a la
IA en los renglones Contrato y Tarifa de los datos del caso, y el molde del
párrafo 1 y de la petición le piden llenar la tarifa pactada y el contrato
vigente. La IA llenaba esos huecos con lo que tenía.

Los moldes viven en SYSTEM_BASE, un texto fijo que se arma igual para todas las
glosas (así se aprovecha la memoria del proveedor de IA). No se tocó: la orden
de quitar esos huecos va en los datos del caso, que es lo que cambia de glosa a
glosa. El recuadro del papel sigue saliendo con la ficha.

14-10-2026 — decisión de Yesid del 14-10 (batería b5dd0fd1, H17): «El recuadro
dice "no determinado (falta la fecha del servicio)", sin liquidación.» Desde ese
día el recuadro ya no sale con la ficha: dice «NO DETERMINADO (FALTA LA FECHA DEL
SERVICIO)». La ficha (el contrato que terminó) la sigue nombrando el aviso del
auditor, que no se radica. Ver `test_sin_fecha_no_se_afirma_el_contrato.py`.

30-11-2026: el pagador con el contrato terminado pasó de NUEVA EPS a SUMIMEDICAL
(FPS23-050, terminó el 31-07-2026). La malla del 18-11-2026 prorrogó el de NUEVA EPS
hasta el 31-03-2027. Con la fecha, NUEVA EPS sigue: su contrato rige.

04-12-2026 (P-309) — EL OTRO CASO SIN FECHA: EL CONTRATO DE HOY RIGE, PERO NO HAY
RIPS. La fecha de radicación o de recepción no es la del servicio (P-45), y desde
el 28-10 el escrito que afirma la vigencia o la tarifa del contrato paga un segundo
intento y, si insiste, queda NO LISTO. El primer pedido no lo sabía: le daba a la
IA la ficha completa y el molde que dicta esa frase. La medición del 01-12-2026 (239
análisis grabados en el PC de cartera) lo contó: de 203 análisis con segundo
intento, 154 fueron por eso, y 79 solo por eso. Ahora el primer pedido lo avisa,
con las palabras del segundo intento. Los datos del contrato se quedan.
"""

from __future__ import annotations

import datetime as dt
import re

import pytest

from app.services.glosa_ia_prompts import (
    NO_AFIRMAR_SIN_FECHA,
    SIN_DATO_SIN_FECHA,
    SYSTEM_BASE,
    build_user_prompt,
    get_contrato,
)

GLOSA = "TA0201 - SE GLOSA LA TARIFA DEL SERVICIO - VALOR OBJETADO: $ 100.000"


def _bloque_1(prompt: str) -> str:
    i = prompt.index("BLOQUE 1")
    return prompt[i : prompt.index("REGLA CRÍTICA DE DATOS", i)]


def _renglon(prompt: str, rotulo: str) -> str:
    bloque = _bloque_1(prompt)
    i = bloque.index(rotulo)
    return bloque[i : bloque.index("\n", i)]


@pytest.fixture(params=["SUMIMEDICAL", "DISPENSARIO MEDICO"])
def eps_sin_fecha(request):
    """Pagadores cuyo contrato de la malla ya venció: sin fecha, la ficha no sabe."""
    ficha = get_contrato(request.param, None)
    assert ficha.get("_tarifa_indeterminada") and ficha.get("_vigencia_vencida"), (
        f"{request.param} ya no da la ficha sin fecha; esta prueba necesita otro pagador"
    )
    return request.param, ficha


class TestSinFechaLaIANoRecibeQueAfirmar:
    def test_contrato_y_tarifa_llegan_como_no_afirmar(self, eps_sin_fecha):
        eps, _ = eps_sin_fecha
        prompt = build_user_prompt(GLOSA, "", "TA0201", eps, valor_objetado="$ 100.000")
        # 19-11-2026 (decisión de Yesid, «Los dos»): en el lote del Dispensario la
        # IA copió la marca en el escrito («EL CONTRATO Y LA TARIFA SE DECLARAN NO
        # AFIRMAR (FALTA LA FECHA DEL SERVICIO)»). Ya no la recibe: los tres
        # renglones llevan la raya y las casillas se piden vacías.
        assert _renglon(prompt, "• Contrato").endswith(SIN_DATO_SIN_FECHA)
        assert _renglon(prompt, "• Tarifa pactada").endswith(SIN_DATO_SIN_FECHA)
        assert _renglon(prompt, "• Vigencia contrato").endswith(SIN_DATO_SIN_FECHA)
        assert NO_AFIRMAR_SIN_FECHA not in prompt
        assert "Deja vacíos <contrato> y <tarifa>" in prompt

    def test_la_ficha_del_papel_no_entra_al_prompt(self, eps_sin_fecha):
        eps, ficha = eps_sin_fecha
        prompt = build_user_prompt(GLOSA, "", "TA0201", eps, valor_objetado="$ 100.000")
        numero = ficha["numero"].split(":", 1)[1].split("(")[0].strip()
        for texto in ("VIGENCIA TERMINADA", "TARIFA NO DETERMINADA", numero):
            assert texto not in prompt, f"la IA recibe «{texto}» para copiarlo"
        assert "Contrato vigente" not in _bloque_1(prompt)

    def test_el_molde_pierde_los_huecos_del_contrato_y_la_tarifa(self, eps_sin_fecha):
        eps, _ = eps_sin_fecha
        prompt = build_user_prompt(GLOSA, "", "TA0201", eps, valor_objetado="$ 100.000")
        # 13-10-2026 (batería 9c39ebc3, BA-16): sin valor facturado ya no pide
        # «…FACTURADO A [VALOR FACT].» —la IA ponía lo objetado—; termina en lo
        # objetado. Con valor facturado, sigue igual (ver
        # `test_bateria_9c39ebc3_bloque1.py`).
        assert "«…VALOR OBJETADO $ 100.000.»" in prompt
        assert "FACTURADO A [VALOR FACT]" not in prompt
        assert "POR LO EXPUESTO Y CON BASE EN [norma1, norma2 si aplica], SE SOLICITA" in prompt
        # La orden no repite las palabras que no se quieren en el escrito.
        assert "VIGENTE ENTRE" not in prompt
        assert "[TARIFA]" not in prompt

    def test_el_molde_fijo_no_se_toco(self):
        """Se mantiene igual para todas las glosas (con fecha sigue haciendo falta)."""
        assert "EN EL CONTRATO [Nº] VIGENTE\n    ENTRE [FECHA INICIO] Y [FECHA FIN]" in SYSTEM_BASE
        assert "CON BASE EN EL CONTRATO [Nº] VIGENTE" in SYSTEM_BASE


class TestLaCalculadoraDeTarifasTampocoAfirma:
    """La calculadora del prompt de sistema (glosas TA) sale del factor de la
    ficha, y la ficha sin fecha trae factor 1.00 —se liquida a SOAT pleno
    mientras no se sepa la fecha—. Leía eso como «sin contrato pactado» y le
    decía a la IA que el descuento de la EPS no tenía soporte contractual."""

    def test_sin_fecha_no_dice_que_no_hay_contrato(self, eps_sin_fecha):
        from app.services.glosa_ia_prompts import get_system_prompt

        eps, _ = eps_sin_fecha
        sistema = get_system_prompt("TA", eps, None)
        assert "Sin contrato pactado" not in sistema
        assert "carece de soporte contractual" not in sistema
        assert "Falta la fecha del servicio" in sistema
        assert "SOAT PLENO" in sistema  # la liquidación no cambia

    def test_con_contrato_pactado_sigue_el_factor(self):
        from app.services.glosa_ia_prompts import get_system_prompt

        sistema = get_system_prompt("TA", "NUEVA EPS", dt.date(2026, 3, 15))
        # 14-10-2026 (batería b5dd0fd1, R-07): antes se fijaba «SOAT_pleno ×
        # factor_contractual». Con un pacto vigente esa palabra deja NO LISTO el
        # escrito (freno de la ficha), y la calculadora ya no la dice; lo que esta
        # prueba cuida —que con contrato siga la cuenta con el factor— no cambia.
        assert "valor SOAT del servicio × factor_contractual" in sistema
        assert "SOAT pleno" not in sistema and "SOAT_pleno" not in sistema

    def test_sin_contrato_de_verdad_sigue_igual(self):
        from app.services.glosa_ia_prompts import get_system_prompt

        assert "Sin contrato pactado: aplica SOAT PLENO" in get_system_prompt("TA", "SANITAS")


class TestConFechaNadaCambia:
    def test_con_la_fecha_dentro_del_contrato_sigue_el_contrato(self):
        fecha = dt.date(2026, 3, 15)
        ficha = get_contrato("NUEVA EPS", fecha)
        assert not ficha.get("_tarifa_indeterminada")
        prompt = build_user_prompt(
            GLOSA,
            "",
            "TA0201",
            "NUEVA EPS",
            valor_objetado="$ 100.000",
            fecha_hecho=fecha,
        )
        assert ficha["numero"] in _renglon(prompt, "• Contrato vigente")
        assert ficha["tarifa"] in _renglon(prompt, "• Tarifa pactada")
        assert NO_AFIRMAR_SIN_FECHA not in prompt
        assert "«…FACTURADO A [VALOR FACT].»" not in prompt

    def test_un_contrato_al_dia_sin_fecha_sigue_igual(self):
        """FAMISANAR tiene contrato vigente hoy: su ficha no depende de la fecha."""
        assert not get_contrato("FAMISANAR EPS", None).get("_tarifa_indeterminada")
        prompt = build_user_prompt(GLOSA, "", "TA0201", "FAMISANAR EPS", valor_objetado="$ 1")
        assert "S-13-1-03-1-04958" in _renglon(prompt, "• Contrato vigente")
        assert NO_AFIRMAR_SIN_FECHA not in prompt

    def test_sin_contrato_pactado_sigue_igual(self):
        prompt = build_user_prompt(GLOSA, "", "TA0201", "SANITAS", valor_objetado="$ 1")
        assert "SIN CONTRATO PACTADO" in _renglon(prompt, "• Contrato vigente")
        assert NO_AFIRMAR_SIN_FECHA not in prompt


# ── Sin la fecha del RIPS, el primer pedido ya lo avisa (04-12-2026, P-309) ──

AVISO_SIN_RIPS = "⚠ FALTA LA FECHA DEL SERVICIO (la de radicación o la de recepción no lo es)"
EN_EL_CONTRATO = dt.date(2026, 11, 20)  # dentro del contrato de FAMISANAR (15-04-2026 →)


def _pedido(eps="FAMISANAR EPS", glosa=GLOSA, codigo="TA0201", fecha=EN_EL_CONTRATO, **kw):
    return build_user_prompt(
        glosa, "", codigo, eps, valor_objetado="$ 100.000", fecha_hecho=fecha, **kw
    )


class TestSinLaFechaDelRipsElPrimerPedidoYaAvisa:
    def test_avisa_con_las_palabras_del_segundo_intento(self):
        from app.services.contrato_sin_fecha import (
            DEFIENDE_CON_HECHOS_Y_NORMAS,
            NO_AFIRMES_EL_CONTRATO,
        )

        bloque = _bloque_1(_pedido(fecha_cierta=False))
        assert AVISO_SIN_RIPS in bloque
        assert NO_AFIRMES_EL_CONTRATO in bloque
        assert DEFIENDE_CON_HECHOS_Y_NORMAS in bloque
        assert "Deja vacíos <contrato> y <tarifa>" in bloque
        assert "no uses la cláusula anti-ratificación de las glosas TA" in bloque

    def test_el_molde_va_sin_la_frase_de_la_tarifa_ni_la_del_contrato(self):
        """El de las instrucciones fijas dicta «…CONFORME A LA TARIFA PACTADA DE [TARIFA]
        EN EL CONTRATO [Nº] VIGENTE ENTRE…», y esa es la frase que el freno castiga."""
        bloque = _bloque_1(_pedido(fecha_cierta=False))
        assert "sin la frase de la tarifa ni la del contrato" in bloque
        assert "POR LO EXPUESTO Y CON BASE EN [norma1, norma2 si aplica], SE SOLICITA" in bloque
        assert "sin nombrar contrato" in bloque
        # La orden no repite, en mayúsculas, las palabras que no se quieren en el escrito.
        assert "VIGENTE ENTRE" not in bloque and "TARIFA PACTADA" not in bloque

    def test_los_renglones_no_se_llaman_vigente_ni_pactada(self):
        """No se le da a la IA un rótulo que dice lo que no puede afirmar (25-08-2026)."""
        pedido = _pedido(fecha_cierta=False)
        bloque = _bloque_1(pedido)
        assert "Contrato vigente" not in bloque and "Tarifa pactada" not in bloque
        assert "S-13-1-03-1-04958" in _renglon(pedido, "• Contrato  ")
        tarifa = get_contrato("FAMISANAR EPS", EN_EL_CONTRATO)["tarifa"]
        assert tarifa in _renglon(pedido, "• Tarifa  ")

    def test_los_datos_del_contrato_se_quedan(self):
        """Lo demás del pedido es lo mismo que recibía el segundo intento: el contrato,
        su vigencia y su tarifa. Solo cambian tres renglones del BLOQUE 1."""
        con_fecha, sin_fecha = _pedido().splitlines(), _pedido(fecha_cierta=False).splitlines()
        distintos = [a for a in con_fecha if a not in sin_fecha]
        assert len(distintos) == 2, distintos
        assert distintos[0].startswith("• Contrato vigente")
        assert distintos[1].startswith("• Tarifa pactada")
        nuevos = [a for a in sin_fecha if a not in con_fecha]
        assert len(nuevos) == 4, nuevos

    def test_con_la_fecha_del_rips_el_pedido_es_el_de_siempre(self):
        assert _pedido(fecha_cierta=True) == _pedido()
        assert AVISO_SIN_RIPS not in _pedido()
        assert "S-13-1-03-1-04958" in _renglon(_pedido(), "• Contrato vigente")

    def test_sin_ninguna_fecha_tambien_avisa(self):
        """El caso 6 de la prueba a mano del 28-10-2026: ni radicación ni recepción."""
        assert AVISO_SIN_RIPS in _bloque_1(_pedido(fecha=None, fecha_cierta=False))

    @pytest.mark.parametrize(
        "eps, glosa, codigo",
        [
            # La causal no toca el contrato ni la tarifa: «NO APLICA A ESTA CAUSAL».
            ("FAMISANAR EPS", "SO0101 - NO SE ADJUNTA LA EPICRISIS", "SO0101"),
            # Sin contrato pactado: no hay contrato que afirmar.
            ("SANITAS", GLOSA, "TA0201"),
        ],
    )
    def test_donde_el_freno_no_mira_el_pedido_no_cambia(self, eps, glosa, codigo):
        con = _pedido(eps, glosa, codigo)
        assert _pedido(eps, glosa, codigo, fecha_cierta=False) == con
        assert AVISO_SIN_RIPS not in con

    def test_con_el_contrato_terminado_sigue_el_aviso_de_antes(self, eps_sin_fecha):
        eps, _ = eps_sin_fecha
        antes = build_user_prompt(GLOSA, "", "TA0201", eps, valor_objetado="$ 100.000")
        ahora = build_user_prompt(
            GLOSA, "", "TA0201", eps, valor_objetado="$ 100.000", fecha_cierta=False
        )
        assert ahora == antes
        assert "⚠ FALTA LA FECHA DEL SERVICIO: sin ella" in ahora and AVISO_SIN_RIPS not in ahora

    @pytest.mark.parametrize(
        "eps, glosa, codigo, fecha",
        [
            ("FAMISANAR EPS", GLOSA, "TA0201", EN_EL_CONTRATO),
            ("FAMISANAR EPS", GLOSA, "TA0201", None),
            ("FAMISANAR EPS", "FA0201 - SE FACTURAN DOS CONSULTAS EL MISMO DIA", "FA0201", None),
            ("FAMISANAR EPS", "SO0101 - NO SE ADJUNTA LA EPICRISIS", "SO0101", EN_EL_CONTRATO),
            ("FAMISANAR EPS", "SO0101 - SIN SOPORTE DE LA TARIFA PACTADA", "SO0101", None),
            ("NUEVA EPS", GLOSA, "TA0201", dt.date(2026, 3, 15)),
            ("SANITAS", GLOSA, "TA0201", EN_EL_CONTRATO),
            ("SUMIMEDICAL", GLOSA, "TA0201", None),
            ("DISPENSARIO MEDICO", GLOSA, "TA0201", dt.date(2026, 3, 15)),
            ("DISPENSARIO MEDICO", GLOSA, "TA0201", dt.date(2026, 9, 15)),
        ],
    )
    def test_avisa_justo_donde_el_freno_va_a_mirar(self, eps, glosa, codigo, fecha):
        """El primer pedido y el segundo intento deciden con la misma función
        (`con_la_fecha_que_falta`): ni se avisa de más, ni queda un caso sin avisar."""
        from app.services.contrato_sin_fecha import con_la_fecha_que_falta, es_ficha_sin_fecha

        ficha = get_contrato(eps, fecha)
        la_marca_el_freno = not es_ficha_sin_fecha(ficha) and es_ficha_sin_fecha(
            con_la_fecha_que_falta(ficha, None, codigo, glosa)
        )
        avisa = AVISO_SIN_RIPS in _pedido(eps, glosa, codigo, fecha, fecha_cierta=False)
        assert avisa == la_marca_el_freno

    def test_lo_que_dicta_el_molde_fijo_es_lo_que_el_freno_castiga(self):
        """La causa, en una prueba: las tres frases que las instrucciones fijas le
        piden a la IA cuentan como afirmar el contrato. Sin el aviso no hay primer
        escrito que pase."""
        from app.services.contrato_sin_fecha import afirmaciones_del_contrato

        assert "CONFORME A LA TARIFA PACTADA DE [TARIFA] EN EL CONTRATO [Nº] VIGENTE" in (
            " ".join(SYSTEM_BASE.split())
        )
        for frase in (
            "EL SERVICIO PRESTADO ES CONSULTA, CUPS 890202, FACTURADO A $ 100.000 CONFORME A "
            "LA TARIFA PACTADA DE SOAT -5 % EN EL CONTRATO S-13-1-03-1-04958 VIGENTE ENTRE "
            "15/04/2026 Y 15/04/2027.",
            "POR LO EXPUESTO Y CON BASE EN EL CONTRATO S-13-1-03-1-04958 VIGENTE, SE SOLICITA "
            "EL LEVANTAMIENTO DE LA GLOSA.",
            "SIN QUE SEA ADMISIBLE MODIFICAR UNILATERALMENTE LA TARIFA PACTADA EN VÍA DE GLOSA.",
        ):
            assert afirmaciones_del_contrato(frase, eps="FAMISANAR EPS"), frase
        # Y lo que pide el molde nuevo, no.
        assert not afirmaciones_del_contrato(
            "ESE HUS NO ACEPTA LA GLOSA TA0201, POR VALOR OBJETADO DE $ 100.000. POR LO EXPUESTO "
            "Y CON BASE EN LA RESOLUCIÓN 2284 DE 2023, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            eps="FAMISANAR EPS",
        )


def test_el_segundo_intento_dice_lo_mismo_que_decia():
    """Las palabras pasaron a `contrato_sin_fecha` para que el primer pedido las use.
    El pedido del segundo intento no cambió ni una letra."""
    from pathlib import Path

    from app.services.contrato_sin_fecha import (
        DEFIENDE_CON_HECHOS_Y_NORMAS,
        NO_AFIRMES_EL_CONTRATO,
    )

    assert f"Quita esas frases. {NO_AFIRMES_EL_CONTRATO} {DEFIENDE_CON_HECHOS_Y_NORMAS}" == (
        "Quita esas frases. No digas que un contrato está vigente, que rige o rigió la "
        "atención, ni que la cubre o la ampara, ni cuál es su tarifa o su valor pactado. "
        "Defiende la glosa con los hechos y las normas."
    )
    motor = Path(__file__).resolve().parents[2] / "app" / "services" / "glosa_service.py"
    assert 'f"Quita esas frases. {_no_afirmes_sf} "' in motor.read_text(encoding="utf-8")


# ── El papel sigue saliendo con la ficha ─────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


@pytest.mark.asyncio
async def test_el_recuadro_del_papel_sigue_con_la_ficha(monkeypatch):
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
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    prompts: list[str] = []

    # 14-10-2026 (batería b5dd0fd1, H17 a): esta prueba usaba una CL0101 que no
    # nombra el contrato ni la tarifa, y fijaba que su recuadro salía con la ficha
    # del contrato vencido. Eso es justo lo que se corrigió: con fecha esa causal
    # sale con las casillas vacías, y ahora sin fecha también (MG-06; ver
    # test_lo_que_mostro_la_bateria_b5dd_contrato.py). Lo que esta prueba cuida
    # —que el recuadro siga con la ficha— vale cuando la glosa sí toca el contrato,
    # y así se prueba ahora: la misma CL0101, que invoca «lo pactado en el contrato».
    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append(user)
        # La IA obedece: en las casillas escribe lo que recibió.
        return (
            f"<paciente>N/A</paciente><contrato>{NO_AFIRMAR_SIN_FECHA}</contrato>"
            f"<tarifa>{NO_AFIRMAR_SIN_FECHA}</tarifa><argumento>ESE HUS NO ACEPTA LA "
            "GLOSA CL0101 POR CONCEPTO DE PERTINENCIA, APLICADA POR SUMIMEDICAL A LA FACTURA "
            "HUS0000999925, POR VALOR OBJETADO DE $ 300.000. LA ATENCIÓN SE PRESTÓ POR "
            "CRITERIO MÉDICO DOCUMENTADO, CONFORME AL ARTÍCULO 17 DE LA LEY 1751 DE 2015. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="SUMIMEDICAL",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=(
            "CL0101 - NO SE JUSTIFICA LA ESTANCIA ADICIONAL SEGUN LO PACTADO EN EL CONTRATO "
            "- VALOR OBJETADO: $ 300.000"
        ),
        valor_aceptado="0",
        numero_factura="HUS0000999925",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    # 19-11-2026: la IA ya no recibe la marca, sino el aviso de la fecha. La IA de
    # mentiras de arriba la devuelve igual en las casillas, como una IA vieja: el
    # papel no la lleva (abajo).
    assert prompts and "⚠ FALTA LA FECHA DEL SERVICIO" in prompts[0]
    assert NO_AFIRMAR_SIN_FECHA not in prompts[0]
    papel = resultado.dictamen or ""
    # 14-10-2026 (decisión de Yesid del 14-10, H17): esta prueba fijaba que el
    # recuadro salía con la ficha («CONTRATO CON VIGENCIA TERMINADA…», «…SE LIQUIDA A
    # SOAT PLENO…»), y pasaba también porque el aviso del auditor nombra el
    # contrato. Eso es justo lo que la decisión cambió: el recuadro dice «NO
    # DETERMINADO (FALTA LA FECHA DEL SERVICIO)», sin liquidación. El contrato que
    # terminó lo sigue nombrando el aviso del auditor («FALTA LA FECHA DEL
    # SERVICIO…»), que no se radica.
    from app.services.glosa_ia_prompts import CONTRATO_SIN_FECHA, TARIFA_SIN_FECHA

    contrato = re.findall(r"<div><b>Contrato:</b>\s*([^<]*)</div>", papel)
    tarifa = re.findall(r"<div><b>Tarifa [a-z]+:</b>\s*([^<]*)</div>", papel)
    assert contrato == [CONTRATO_SIN_FECHA] and tarifa == [TARIFA_SIN_FECHA]
    assert "VIGENCIA TERMINADA" in papel and "FPS23-050" in papel  # el aviso
    assert NO_AFIRMAR_SIN_FECHA not in papel, "la marca para la IA llegó al papel"
