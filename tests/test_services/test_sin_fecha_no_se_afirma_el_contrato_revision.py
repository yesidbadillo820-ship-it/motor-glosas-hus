"""Sin la fecha del servicio: lo que encontró la revisión en contra (14-10-2026).

La decisión de Yesid del 14-10 (batería b5dd0fd1, H07 y H17), textual: «No
determinado, y NO LISTO — El recuadro dice "no determinado (falta la fecha del
servicio)", sin liquidación. Si el escrito afirma la vigencia o la tarifa del
contrato, segundo intento y NO LISTO.»

El primer arreglo (4addab13) la aplicó con un detector (`contrato_sin_fecha`) y un
freno al final. La revisión en contra encontró esto, y aquí queda probado:

R1. El motor se frenaba a sí mismo. Tres redes que ya existían
    (`_neutralizar_contratos_inventados`, `_neutralizar_contratos_ajenos`,
    `_neutralizar_clausulas_sin_respaldo`) cambian un contrato inventado, uno de
    otra entidad o una cláusula sin respaldo por «EL CONTRATO VIGENTE ENTRE LAS
    PARTES». Sin la fecha, eso es afirmar la vigencia, y el freno dejaba NO LISTO un
    texto que la IA nunca escribió (sin segundo intento posible). Ahora, sin la
    fecha y en lo que escribió la IA, esas redes ponen «EL CONTRATO SUSCRITO ENTRE
    LAS PARTES». No hay red nueva: cambia el texto de las que ya estaban.
R2. Quitar la red del contrato vencido sin la fecha cambió también el papel del
    TEXTO FIJO (el del Dispensario, N25): pasó a decir «HABIENDO CONTRATO VIGENTE A
    LA FECHA DE LA PRESTACIÓN». El texto fijo no se toca sin la palabra de Yesid
    (regla del 07-10, P-48): para él la red sigue como antes.
R3. El detector dejaba pasar las formas más comunes de afirmar el contrato o su
    tarifa: cualquier NO a 60 caracteres lo callaba («EL VALOR FACTURADO NO SUPERA
    LA TARIFA PACTADA DE SOAT -15 %», «LA ENTIDAD NO APLICÓ EL CONTRATO VIGENTE»,
    «SIN EMBARGO EL CONTRATO X SE ENCUENTRA VIGENTE»), y no veía el verbo conjugado
    («EL HOSPITAL FACTURÓ CONFORME AL CONTRATO X», «EL CONTRATO X CUBRE LA
    ATENCIÓN»). Ahora la negación cuenta solo cuando cae sobre el contrato o la
    tarifa misma.
R4. El detector frenaba de más: lo que se le exige a la entidad, lo que ella dice
    (también con su nombre de sujeto), la causal del catálogo detrás de «:», lo que
    dice una norma y lo que se dice de todos los contratos.
R7. Una prueba vieja (`test_ficha_vencida_manda_sobre_la_ia`) buscaba «TARIFA NO
    DETERMINADA» en el motor y pasaba solo por los comentarios: ahora busca la nota
    nueva (se ajustó allá, con la razón escrita).

Lo que no se decidió aquí (R5: si el escrito puede decir que el contrato «venció» o
«no se encuentra vigente»; que el párrafo de tarifa del motor dice «EL CONTRATO X
NO SE ENCUENTRA VIGENTE» y el recuadro «NO DETERMINADO») queda como pregunta para
Yesid y no se toca.

30-11-2026: el ejemplo pasó de COMPENSAR a SUMIMEDICAL (contrato FPS23-050, SOAT
-15 %, terminó el 31-07-2026). La malla del 18-11-2026 prorrogó el CSS009-2024 de
COMPENSAR hasta el 03-04-2027, y con él ya no hay contrato terminado que mostrar.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.services.contrato_sin_fecha import afirmaciones_del_contrato
from app.services.glosa_ia_prompts import get_contrato
from tests.test_services.rips_de_prueba import rips_de

MOTIVO = "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio"

# R3: afirman el contrato o su tarifa aunque la oración traiga un NO (la negación
# cae sobre otra cosa), o con el verbo conjugado. Son las frases de la revisión.
AFIRMAN = [
    "EL VALOR FACTURADO NO SUPERA LA TARIFA PACTADA DE SOAT -15 %.",
    "EL VALOR FACTURADO NO SUPERA LA TARIFA PACTADA DE SOAT -15 % DEL CONTRATO FPS23-050.",
    "EL VALOR FACTURADO NO EXCEDE EL VALOR PACTADO EN EL CONTRATO FPS23-050.",
    "LA ENTIDAD NO APLICÓ EL CONTRATO VIGENTE FPS23-050.",
    "SIN EMBARGO EL CONTRATO FPS23-050 SE ENCUENTRA VIGENTE.",
    "NO SE DISCUTE QUE EL CONTRATO FPS23-050 ESTÁ VIGENTE.",
    "LA ENTIDAD NO PUEDE DESCONOCER QUE EL CONTRATO FPS23-050 ESTÁ VIGENTE.",
    "LA ENTIDAD NO RECONOCE LA TARIFA PACTADA DE SOAT -15 %.",
    "EL HOSPITAL FACTURÓ CONFORME AL CONTRATO FPS23-050.",
    "SE FACTURÓ DE ACUERDO CON EL CONTRATO FPS23-050.",
    "EL CONTRATO FPS23-050 CUBRE LA ATENCIÓN PRESTADA.",
    "EL CONTRATO FPS23-050 LO AMPARA.",
    # Lo que deja la red de contratos ajenos cuando la IA insiste («CONFORME AL
    # CONTRATO 440-…» → «CONFORME AL EL CONTRATO…»): sigue afirmándolo.
    "EL HOSPITAL FACTURÓ CONFORME AL EL CONTRATO SUSCRITO ENTRE LAS PARTES.",
    # Escritos reales, sin la fecha del servicio (baterías del 30-09 y del 05-10).
    "LA TARIFA APLICABLE SE ENCUADRA EN EL RANGO CONTRACTUAL VIGENTE.",
    "EL PROCEDIMIENTO CORRESPONDE AL PLAN DE SANIDAD MILITAR Y POLICIAL Y ESTÁ INCLUIDO EN LA "
    "TARIFA CONTRACTUAL.",
]

# R4: no afirman la tarifa ni la vigencia del contrato.
NO_AFIRMAN = [
    # Lo que se le exige a la entidad.
    "LA ENTIDAD DEBE PRECISAR CUÁL ES LA TARIFA PACTADA QUE ESTIMA VULNERADA.",
    "CORRESPONDE A LA ENTIDAD DEMOSTRAR LA TARIFA PACTADA QUE INVOCA.",
    "QUIEN ALEGA UNA TARIFA PACTADA DEBE PROBARLA.",
    "LA ENTIDAD NO PRECISA LA TARIFA PACTADA QUE ESTIMA VULNERADA.",
    # Lo que dice o alega la entidad, también con su nombre.
    "LA ENTIDAD GLOSA EL SERVICIO POR SUPERAR LA TARIFA PACTADA.",
    "SUMIMEDICAL AFIRMA QUE EL VALOR FACTURADO SUPERA LA TARIFA PACTADA.",
    "LA OBJECIÓN SE FUNDA EN QUE EL VALOR FACTURADO SUPERA LA TARIFA PACTADA.",
    # La causal del catálogo detrás de «:» (el resumen que recibe la IA).
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE APOYO DIAGNÓSTICO: DIFERENCIAS CON "
    "VALORES PACTADOS O ESTABLECIDOS POR LA NORMA, INTERPUESTA POR SUMIMEDICAL.",
    # Lo que dice una norma, o lo que se dice de todos los contratos.
    "EL ARTÍCULO 1603 DEL CÓDIGO CIVIL DISPONE QUE LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE "
    "Y CONFORME A LO PACTADO.",
    "LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE Y CONFORME A LO PACTADO.",
    "LA RESOLUCIÓN 2284 DE 2023 EXIGE QUE LA GLOSA POR TARIFA SEÑALE LA TARIFA PACTADA.",
    "EL DECRETO 4747 DE 2007 ORDENA QUE LOS CONTRATOS VIGENTES ENTRE LAS PARTES DEFINAN LA TARIFA.",
    "LAS GLOSAS DEBEN FORMULARSE DURANTE LA VIGENCIA DEL CONTRATO.",
    # La negación que sí cae sobre el contrato o la tarifa.
    "NO EXISTE CONTRATO VIGENTE ENTRE LAS PARTES.",
    "EL HOSPITAL NO TIENE CONTRATO VIGENTE CON LA ENTIDAD.",
    "NO SE ENCUENTRA VIGENTE EL CONTRATO FPS23-050.",
    "SIN TARIFA PACTADA RIGE EL MANUAL TARIFARIO.",
    # Lo que ponen las redes sin la fecha (R1).
    "ENTRE LAS PARTES EXISTE EL CONTRATO SUSCRITO ENTRE LAS PARTES.",
    "EL CONTRATO SUSCRITO ENTRE LAS PARTES DISPONE QUE LAS GLOSAS DEBEN SER MOTIVADAS.",
    # Escritos reales (baterías del 09-10 y del 30-09): una tarifa cualquiera, no la
    # del contrato.
    "EL VALOR OBJETADO DE $1.234.500, PRESENTADO POR SUMIMEDICAL, NO CORRESPONDE A UNA TARIFA "
    "PACTADA DISTINTA.",
    "LA ENTIDAD NO HA PRESENTADO PRUEBA DE UNA TARIFA PACTADA DIFERENTE Y, POR TANTO, RECHAZA "
    "EL VALOR OBJETADO.",
    "DE ACUERDO CON LA LEY 1438/2011, ARTÍCULO 56, LA ENTIDAD PAGADORA NO PUEDE EXIGIR LA "
    "DEVOLUCIÓN DE UN SERVICIO CUBIERTO POR EL CONTRATO.",
]


class TestElDetector:
    @pytest.mark.parametrize("frase", AFIRMAN)
    def test_afirman(self, frase):
        assert afirmaciones_del_contrato(frase, eps="SUMIMEDICAL"), frase

    @pytest.mark.parametrize("frase", NO_AFIRMAN)
    def test_no_afirman(self, frase):
        assert afirmaciones_del_contrato(frase, eps="SUMIMEDICAL") == [], frase

    def test_con_el_nombre_de_otra_entidad(self):
        frase = "LA POLICÍA NACIONAL ALEGA QUE EL VALOR SUPERA LA TARIFA PACTADA."
        assert afirmaciones_del_contrato(frase, eps="POLICIA NACIONAL") == []

    def test_el_nombre_es_el_de_la_entidad_del_caso(self):
        """Control: el hospital como sujeto sí afirma («EL HOSPITAL AFIRMA QUE…»)."""
        frase = "EL HOSPITAL AFIRMA QUE EL CONTRATO FPS23-050 SE ENCUENTRA VIGENTE."
        assert afirmaciones_del_contrato(frase, eps="SUMIMEDICAL")

    def test_sin_eps_sigue_funcionando(self):
        assert afirmaciones_del_contrato("EL HOSPITAL FACTURÓ CONFORME AL CONTRATO FPS23-050.")
        assert afirmaciones_del_contrato("LA ENTIDAD AFIRMA QUE SUPERA LA TARIFA PACTADA.") == []


# ═══════════════════════════════════════════════════════════════════════
#  R1 · Las redes que quitan un contrato no ponen «VIGENTE» sin la fecha
# ═══════════════════════════════════════════════════════════════════════


class TestLasRedesSinLaFecha:
    def test_contrato_inventado(self):
        from app.services.glosa_service import _neutralizar_contratos_inventados

        txt = "ENTRE LAS PARTES EXISTE EL CONTRATO 7788-2025."
        r = _neutralizar_contratos_inventados(txt, "SUMIMEDICAL", sin_fecha=True)
        assert "EXISTE EL CONTRATO SUSCRITO ENTRE LAS PARTES" in r
        assert "VIGENTE" not in r
        # Control: con la fecha, como siempre.
        assert "EL CONTRATO VIGENTE ENTRE LAS PARTES" in _neutralizar_contratos_inventados(
            txt, "SUMIMEDICAL"
        )

    def test_contrato_de_otra_entidad(self):
        from app.services.glosa_service import _neutralizar_contratos_ajenos

        txt = "ENTRE LAS PARTES EXISTE EL CONTRATO 440-DIGSA/DMBUG-2025."
        r = _neutralizar_contratos_ajenos(txt, "SUMIMEDICAL", sin_fecha=True)
        assert "EL CONTRATO SUSCRITO ENTRE LAS PARTES" in r
        assert "VIGENTE" not in r and "440-DIGSA" not in r
        assert "EL CONTRATO VIGENTE ENTRE LAS PARTES" in _neutralizar_contratos_ajenos(
            txt, "SUMIMEDICAL"
        )

    def test_clausula_sin_respaldo(self):
        from app.services.glosa_service import _neutralizar_clausulas_sin_respaldo

        txt = "LA CLÁUSULA 9.3 DISPONE QUE LAS GLOSAS DEBEN SER MOTIVADAS."
        r = _neutralizar_clausulas_sin_respaldo(txt, "SUMIMEDICAL", "", sin_fecha=True)
        assert "EL CONTRATO SUSCRITO ENTRE LAS PARTES DISPONE" in r
        assert "VIGENTE" not in r
        assert "EL CONTRATO VIGENTE ENTRE LAS PARTES" in _neutralizar_clausulas_sin_respaldo(
            txt, "SUMIMEDICAL", ""
        )

    @pytest.mark.parametrize("sin_fecha", [False, True])
    def test_lo_que_ponen_las_redes_no_frena(self, sin_fecha):
        """Sin la fecha, el texto de las redes no afirma; con ella no se mide."""
        from app.services.glosa_service import _el_contrato_entre_las_partes

        texto = "ENTRE LAS PARTES EXISTE EL " + _el_contrato_entre_las_partes(sin_fecha) + "."
        assert bool(afirmaciones_del_contrato(texto)) is (not sin_fecha)


# ═══════════════════════════════════════════════════════════════════════
#  R2 · La red del contrato vencido sigue igual para el texto fijo
# ═══════════════════════════════════════════════════════════════════════


class TestLaRedDelVencidoConElTextoFijo:
    FRASE = "HABIENDO CONTRATO VIGENTE A LA FECHA DE LA PRESTACIÓN, NO PROCEDE."

    def test_texto_fijo_sin_fecha_reescribe_como_antes(self):
        from app.services.glosa_service import _no_afirmar_contrato_vencido

        r = _no_afirmar_contrato_vencido(
            self.FRASE, eps="DISPENSARIO MEDICO", fecha_servicio=None, escrito_de_la_ia=False
        )
        assert "HABIENDO CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES A LA FECHA" in r

    def test_lo_de_la_ia_sin_fecha_no_se_reescribe(self):
        """Control: lo de 4addab13 no cambia para lo que escribió la IA."""
        from app.services.glosa_service import _no_afirmar_contrato_vencido

        r = _no_afirmar_contrato_vencido(self.FRASE, eps="DISPENSARIO MEDICO", fecha_servicio=None)
        assert r == self.FRASE

    def test_la_llamada_del_motor_dice_quien_escribio(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        i = fuente.index("_dict_y = _no_afirmar_contrato_vencido(")
        assert "escrito_de_la_ia=_escrito_de_la_ia" in fuente[i : i + 400]


# ═══════════════════════════════════════════════════════════════════════
#  El motor completo, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════

TA_SUMIMEDICAL = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 1.234.500"
)
ESCRITO_LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS, INTERPUESTA POR SUMIMEDICAL, POR "
    "VALOR OBJETADO DE $ 1.234.500, DADO QUE LA ENTIDAD NO PRECISA LA LIQUIDACIÓN CON QUE "
    "CALCULA SU OBJECIÓN NI EL VALOR QUE RECONOCE. DE CONFORMIDAD CON LA RESOLUCIÓN 2284 DE "
    "2023, LAS GLOSAS DEBEN SER PRECISAS. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
N25_GLOSA = (
    "TA0801 - SE LIQUIDA A TARIFA SOAT SMLV SEGUN CONTRATO, SE FACTURA A OTRA TARIFA - CUPS "
    "871121 - RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 7.200"
)


def _con(frase: str) -> str:
    return ESCRITO_LIMPIO.replace("DE CONFORMIDAD CON", frase + " DE CONFORMIDAD CON")


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(monkeypatch, glosa, escritos, eps="SUMIMEDICAL", fecha=None, etapa=None):
    """El motor completo; la IA contesta `escritos` en orden (el último se repite)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.main import CONTRATOS_DEFAULT
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    # P-45 (29-10-2026): la fecha del servicio sale del RIPS, no de la radicación.
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips_de(fecha))
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        escrito = escritos[min(len(llamadas), len(escritos)) - 1]
        return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa=etapa or "RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999941",
        fecha_radicacion=fecha,
    )
    res = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={eps: CONTRATOS_DEFAULT[eps]}
    )
    return res, llamadas


def _papel(res) -> str:
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", quitar_cuadros_de_trabajo(res.dictamen)))


@pytest.fixture(autouse=True)
def _sumimedical_sin_fecha():
    ficha = get_contrato("SUMIMEDICAL", None)
    assert ficha.get("_vigencia_vencida") and ficha.get("_tarifa_indeterminada"), (
        "SUMIMEDICAL ya no da la ficha sin fecha; estas pruebas necesitan otro pagador"
    )


# R1: lo que la IA escribió no afirma nada; la red lo cambia y el freno no salta.
LO_QUE_LA_RED_CAMBIA = {
    "contrato_inventado": "ENTRE LAS PARTES EXISTE EL CONTRATO 7788-2025.",
    "contrato_ajeno": "ENTRE LAS PARTES EXISTE EL CONTRATO 440-DIGSA/DMBUG-2025.",
    "clausula_sin_respaldo": "LA CLÁUSULA 9.3 DISPONE QUE LAS GLOSAS DEBEN SER MOTIVADAS.",
}


@pytest.mark.asyncio
@pytest.mark.parametrize("caso", list(LO_QUE_LA_RED_CAMBIA))
async def test_r1_la_red_no_deja_no_listo_lo_que_la_ia_no_escribio(monkeypatch, caso):
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [_con(LO_QUE_LA_RED_CAMBIA[caso])])
    assert len(llamadas) == 1
    assert MOTIVO not in (res.motivos_bloqueo or [])
    papel = _papel(res)
    assert "CONTRATO SUSCRITO ENTRE LAS PARTES" in papel
    assert "CONTRATO VIGENTE ENTRE LAS PARTES" not in papel


@pytest.mark.asyncio
async def test_r1_control_con_la_fecha_la_red_pone_vigente(monkeypatch):
    res, _ = await _analizar(
        monkeypatch,
        TA_SUMIMEDICAL,
        [_con(LO_QUE_LA_RED_CAMBIA["contrato_inventado"])],
        fecha=date(2025, 6, 1),
    )
    papel = _papel(res)
    # Como siempre: la red quita el número y pone «VIGENTE» (que la red del contrato
    # vencido, que mide contra hoy, vuelve después «QUE RIGIÓ LA RELACIÓN…»).
    assert "7788-2025" not in papel
    assert "SUSCRITO ENTRE LAS PARTES" not in papel
    assert MOTIVO not in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_r1_si_la_ia_afirma_el_contrato_inventado_si_hay_freno(monkeypatch):
    """Control: si la IA misma afirma («FACTURÓ CONFORME AL CONTRATO 7788-2025»), la
    decisión aplica aunque la red cambie el número."""
    escrito = _con("EL HOSPITAL FACTURÓ CONFORME AL CONTRATO 7788-2025.")
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [escrito])
    assert len(llamadas) == 2
    assert MOTIVO in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_r3_no_supera_la_tarifa_pactada_pide_segundo_intento(monkeypatch):
    escrito = _con(
        "EL VALOR FACTURADO NO SUPERA LA TARIFA PACTADA DE SOAT -15 % DEL CONTRATO FPS23-050."
    )
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [escrito])
    assert len(llamadas) == 2, "no hubo segundo intento"
    assert res.bloqueado_para_radicar
    assert MOTIVO in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_r3_si_corrige_en_el_segundo_intento_queda_listo(monkeypatch):
    escrito = _con("SIN EMBARGO EL CONTRATO FPS23-050 SE ENCUENTRA VIGENTE.")
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [escrito, ESCRITO_LIMPIO])
    assert len(llamadas) == 2
    assert MOTIVO not in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_r4_lo_que_se_le_exige_a_la_entidad_no_frena(monkeypatch):
    escrito = _con("LA ENTIDAD DEBE PRECISAR CUÁL ES LA TARIFA PACTADA QUE ESTIMA VULNERADA.")
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [escrito])
    assert len(llamadas) == 1
    assert MOTIVO not in (res.motivos_bloqueo or [])


AJUSTA_SIN_CIFRA = _con("EL VALOR FACTURADO SE AJUSTA A LA TARIFA APLICABLE.")


@pytest.mark.asyncio
async def test_el_segundo_intento_no_pide_el_contrato_sin_la_fecha(monkeypatch):
    """El segundo intento de «la tarifa que se ajusta sin una cifra» le pedía a la IA
    «Di qué contrato o tarifa rige». Sin la fecha eso es justo lo que la decisión
    frena: ahora le dice que no lo diga."""
    res, llamadas = await _analizar(monkeypatch, TA_SUMIMEDICAL, [AJUSTA_SIN_CIFRA])
    assert len(llamadas) == 2
    assert "Di qué contrato o tarifa rige" not in llamadas[1]
    assert "Falta la fecha del servicio: no digas qué contrato ni qué tarifa rige" in llamadas[1]


@pytest.mark.asyncio
async def test_el_segundo_intento_con_la_fecha_sigue_igual(monkeypatch):
    """Control: con la fecha del servicio el segundo intento dice lo de siempre."""
    _, llamadas = await _analizar(
        monkeypatch, TA_SUMIMEDICAL, [AJUSTA_SIN_CIFRA], fecha=date(2025, 6, 1)
    )
    assert len(llamadas) == 2
    assert "Di qué contrato o tarifa rige, sin cifras" in llamadas[1]


@pytest.mark.asyncio
async def test_r2_el_texto_fijo_del_dispensario_sin_fecha_no_cambia(monkeypatch):
    """N25 (Dispensario, TA0801, sin la fecha del servicio) va por el texto fijo: la
    IA no se llama, y el papel dice lo mismo que en 2f9e0868."""
    ficha = get_contrato("DISPENSARIO MEDICO", None)
    if not ficha.get("_vigencia_vencida"):
        pytest.skip("el Dispensario ya no da la ficha sin fecha")
    res, llamadas = await _analizar(
        monkeypatch, N25_GLOSA, [ESCRITO_LIMPIO], eps="DISPENSARIO MEDICO", etapa="INICIAL"
    )
    assert len(llamadas) == 0, "N25 ya no va por el texto fijo"
    papel = _papel(res)
    assert "HABIENDO CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES A LA FECHA" in papel
    assert "HABIENDO CONTRATO VIGENTE A LA FECHA" not in papel
    assert MOTIVO not in (res.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_el_parrafo_del_motor_sin_fecha_no_frena(monkeypatch):
    """Control (R5 queda como pregunta): el párrafo de tarifa que pega el motor sin la
    fecha («EL CONTRATO FPS23-050 NO SE ENCUENTRA VIGENTE…») no es un escrito de la
    IA que afirme el contrato, y no deja NO LISTO."""
    glosa = TA_SUMIMEDICAL.replace(
        "EL VALOR FACTURADO SUPERA LA TARIFA PACTADA",
        "EL VALOR FACTURADO SUPERA EL TOPE PACTADO EN EL CONTRATO",
    )
    res, _ = await _analizar(monkeypatch, glosa, [ESCRITO_LIMPIO])
    assert MOTIVO not in (res.motivos_bloqueo or [])
