"""Lo que mostró la batería 9c39ebc3 sobre el cobro doble (13-10-2026).

Caso N18 de la batería: la entidad precisa un cobro doble —«SE FACTURAN DOS
CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO PROFESIONAL Y
SOLO HAY UNA NOTA DE EVOLUCION»—, y los tres escritos le pasaron la carga de la
prueba a la EPS en vez de usar la fórmula aprobada el 30-09 («el hospital
verificará el registro y, si se confirma, reconoce ese valor»):

- N18-1: «PERO NO PRESENTÓ NINGÚN SOPORTE QUE DEMUESTRE LA DUPLICIDAD» y «LA
  ENTIDAD DEBE PROPORCIONAR PRUEBAS CONCRETAS DE LA DUPLICIDAD RECLAMADA».
- N18-2: «LA CARGA DE LA PRUEBA DE LA SUPUESTA DUPLICIDAD RECAE EN LA EPS».
- N18-3: «LA SUPUESTA DUPLICIDAD NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS» y
  «SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE PRUEBA DE DUPLICIDAD».

Los tres salieron LISTO: el freno del cobro doble solo veía «sin duplicidad»,
«eventos independientes» y el molde «LA AFIRMACIÓN… NO SE AJUSTA».

Decisión de Yesid del 13-10-2026 (respuesta 1): en un cobro doble que la
entidad precisa, escribir «la EPS no probó la duplicidad» o «la carga de la
prueba recae en la EPS» cuenta como NEGAR el cobro doble sin el registro. Hay
segundo intento y, si la IA insiste, NO LISTO, igual que en la diferencia de
cantidades desde el 09-10.

Además (EF-7, a): la REGLA DE ESTE CASO hablaba del «registro de cada estudio»
en un caso de consultas. Ahora usa el sustantivo del renglón de la glosa, o
«servicio» si no lo sabe.

Las glosas son las de la batería, inventadas, sin pacientes reales. Los
escritos son los de la batería, recortados donde citaban el contrato.
"""

from __future__ import annotations

import asyncio

import pytest

GLOSA_N18 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)

# Los tres escritos de N18 en la batería 9c39ebc3 (la cita del contrato, recortada).
N18_1_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR FAMISANAR "
    "EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA FACTURADO CON CUPS 890302 "
    "Y VALOR OBJETADO DE $ 52.000. LA EPS ALEGÓ FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN "
    "SOLO INFORME DE EVOLUCIÓN, PERO NO PRESENTÓ NINGÚN SOPORTE QUE DEMUESTRE LA DUPLICIDAD "
    "RECLAMADA. DE ACUERDO CON LA LEY 1438/2011 ART. 57 Y LA RESOLUCIÓN 2284/2023, ART. 5, LA "
    "ENTIDAD DEBE PROPORCIONAR PRUEBAS CONCRETAS DE LA DUPLICIDAD RECLAMADA; EN AUSENCIA DE "
    "ELLOS, SE CONFIGURA VICIO DE INMOTIVACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N18_2_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN DE DOS CONSULTAS DE CONTROL "
    "POR ESPECIALISTA EL MISMO DÍA CON EL MISMO PROFESIONAL Y SOLO UNA NOTA DE EVOLUCIÓN, DADO "
    "QUE LA ENTIDAD NO HA PRESENTADO PRUEBA DOCUMENTAL QUE DEMUESTRE LA DUPLICIDAD RECLAMADA, "
    "CADA CONSULTA DEBE CONTAR CON SU RESPECTIVO REGISTRO EN EL RIPS Y EN LA FACTURA "
    "ELECTRÓNICA, Y LA CARGA DE LA PRUEBA DE LA SUPUESTA DUPLICIDAD RECAE EN LA EPS SEGÚN LA "
    "NORMATIVA VIGENTE. EN APLICACIÓN DEL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE REGULA EL "
    "TRÁMITE DE GLOSAS Y LA CARGA PROBATORIA, SE REQUIERE A LA EPS QUE DETALLE EL SOPORTE QUE "
    "SOSTIENE LA DUPLICIDAD RECLAMADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N18_3_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN DE CONSULTAS DE CONTROL POR "
    "ESPECIALISTA, INTERPUESTA POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL "
    "POR ESPECIALISTA FACTURADO CON CUPS 890302, POR UN VALOR OBJETADO DE $ 52.000, DADO QUE LA "
    "SUPUESTA DUPLICIDAD NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS. DE CONFORMIDAD CON EL "
    "ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE REGULA EL TRÁMITE DE GLOSAS Y EL DEBER DE LA EPS DE "
    "FUNDAMENTAR SU OBJECIÓN, SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE PRUEBA DE "
    "DUPLICIDAD. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Con la fórmula: no niega nada. Desde el 26-11-2026 (P-251, MG-25; Yesid: «si quítelo
# también, no se acepta nada») ya no ofrece reconocer el valor.
FORMULA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA "
    "CONSULTA Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN. SE SOLICITA "
    "EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)
# La del 30-09: tampoco negaba, pero ofrecía reconocer el valor.
FORMULA_DE_ANTES = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA "
    "CONSULTA Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR DE $ 52.000; DE LO CONTRARIO, "
    "APORTARÁ EL REGISTRO DE CADA UNA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO "
    "CORRESPONDA."
)

# Cada forma de pasarle la carga a la entidad, sola (N18 de las baterías 9c39ebc3 y 1775d4c6).
FORMAS_DE_NEGAR = [
    # N18-1 (9c39ebc3): pretérito y sin «ENTIDAD» pegado al verbo.
    "LA EPS ALEGÓ FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN SOLO INFORME DE EVOLUCIÓN, "
    "PERO NO PRESENTÓ NINGÚN SOPORTE QUE DEMUESTRE LA DUPLICIDAD RECLAMADA.",
    "LA ENTIDAD DEBE PROPORCIONAR PRUEBAS CONCRETAS DE LA DUPLICIDAD RECLAMADA; EN AUSENCIA DE "
    "ELLOS, SE CONFIGURA VICIO DE INMOTIVACIÓN.",
    # N18-2 (9c39ebc3).
    "LA CARGA DE LA PRUEBA DE LA SUPUESTA DUPLICIDAD RECAE EN LA EPS SEGÚN LA NORMATIVA VIGENTE.",
    "DADO QUE LA ENTIDAD NO HA PRESENTADO PRUEBA DOCUMENTAL QUE DEMUESTRE LA DUPLICIDAD RECLAMADA.",
    # N18-3 (9c39ebc3).
    "DADO QUE LA SUPUESTA DUPLICIDAD NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS.",
    "SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE PRUEBA DE DUPLICIDAD.",
    # N18-1 y N18-2 de la batería anterior (1775d4c6).
    "ADEMÁS, SE RECUERDA QUE LA CARGA DE LA PRUEBA CORRESPONDE A LA ENTIDAD PAGADORA, QUIEN DEBE "
    "SUSTENTAR SU RECLAMO CON DOCUMENTOS FOLIADOS.",
    "DADO QUE LA ENTIDAD NO HA APORTADO PRUEBA DE DUPLICIDAD NI DE FALTA DE NOTA DE EVOLUCIÓN.",
    # Las dos frases de la decisión de Yesid, dichas a secas.
    "LA EPS NO PROBÓ LA DUPLICIDAD.",
    "LA CARGA DE LA PRUEBA RECAE EN LA EPS.",
]

# Lo que no es negar el cobro doble.
NO_ES_NEGAR = [
    # La fórmula y la del 30-09, con sus variantes.
    FORMULA,
    FORMULA_DE_ANTES,
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA ESTUDIO Y, SI SE CONFIRMA EL DOBLE COBRO, "
    "RECONOCE ESE VALOR.",
    "EL HOSPITAL VERIFICARÁ LA NOTA DE EVOLUCIÓN DE CADA CONSULTA Y, EN CASO DE CONFIRMARSE LA "
    "DUPLICIDAD, RECONOCERÁ EL VALOR CORRESPONDIENTE.",
    # La otra mitad de la fórmula, condicionada: no niega nada todavía.
    "SI SE CONFIRMA LA DUPLICIDAD, EL HOSPITAL RECONOCE ESE VALOR; SI NO HAY DUPLICIDAD, ANEXARÁ "
    "EL REGISTRO DE CADA CONSULTA.",
    "SI LA DUPLICIDAD NO SE CORROBORA EN EL REGISTRO, EL HOSPITAL ANEXARÁ LA NOTA DE CADA "
    "CONSULTA.",
    # La salida de la prueba del 30-09 (test_lo_que_aprobo_yesid_el_30_09.NO_NIEGA).
    "SE SOLICITA A LA ENTIDAD PRECISAR EL SOPORTE QUE ECHA DE MENOS Y EL LEVANTAMIENTO DE LA "
    "GLOSA EN LO QUE NO CORRESPONDA.",
    # Lo que solo repite la glosa.
    "LA ENTIDAD SEÑALA QUE SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DÍA Y "
    "SOLO HAY UNA NOTA DE EVOLUCIÓN.",
    "LA EPS ALEGA DUPLICIDAD EN LA FACTURACIÓN DE LA CONSULTA CON CUPS 890302.",
    # Un escrito que acepta la duplicidad.
    "ESE HUS ACEPTA LA GLOSA FA0201: SE CONFIRMA LA DUPLICIDAD, SOLO HAY UNA NOTA DE EVOLUCIÓN, Y "
    "SE RECONOCE EL VALOR DE $ 52.000.",
    # La cita del art. 57, sin decir quién debe probar qué.
    "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 REGULA EL TRÁMITE DE GLOSAS Y LA CARGA PROBATORIA.",
]


# ── 1. El detector: el traslado de la carga de la prueba es negar ──────────


class TestElDetector:
    @pytest.mark.parametrize("escrito", [N18_1_REAL, N18_2_REAL, N18_3_REAL], ids=["1", "2", "3"])
    def test_los_tres_escritos_de_n18_niegan_el_cobro_doble(self, escrito):
        from app.services.glosa_service import _niega_la_duplicidad

        assert _niega_la_duplicidad(f"<p>{escrito}</p>")

    @pytest.mark.parametrize("frase", FORMAS_DE_NEGAR)
    def test_cada_forma_de_pasarle_la_carga(self, frase):
        from app.services.glosa_service import _niega_la_duplicidad

        assert _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    @pytest.mark.parametrize("frase", NO_ES_NEGAR)
    def test_lo_que_no_es_negar(self, frase):
        from app.services.glosa_service import _niega_la_duplicidad

        assert not _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    def test_lo_que_ya_veia_lo_sigue_viendo(self):
        from app.services.glosa_service import _niega_la_duplicidad

        for frase in (
            "LA FACTURACIÓN SE REALIZÓ SIN DUPLICIDAD NI INCONSISTENCIAS.",
            "LOS REGISTROS EVIDENCIAN DOS EVENTOS INDEPENDIENTES.",
            "LA AFIRMACION DE LA AUDITORIA DE QUE EXISTE DUPLICIDAD NO SE AJUSTA A LA REALIDAD.",
        ):
            assert _niega_la_duplicidad(f"<p>{frase}</p>"), frase


# ── 2. La regla del caso nombra lo que se cobró dos veces (EF-7, a) ────────


class TestLaReglaNombraElServicio:
    def test_n18_habla_de_consultas(self):
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        regla = regla_del_caso_que_decide_el_auditor(GLOSA_N18, "FA0201")
        assert "el registro de cada consulta" in regla
        assert "estudio" not in regla
        # La fórmula aprobada y lo que ya traía, igual.
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in regla
        assert "reconoce ese valor" not in regla
        assert "ni que la entidad debe probarla" in regla

    def test_sin_el_renglon_toma_lo_que_dice_la_entidad(self):
        """La glosa de la prueba del 30-09 no trae la descripción en el renglón."""
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        glosa = (
            "FA0801 - SE FACTURAN 2 RADIOGRAFIAS DE TORAX CUPS 871121 EL MISMO DIA Y A LA MISMA "
            "HORA, SOLO HAY UN REPORTE DE LECTURA - Valor objetado: $ 86.750"
        )
        regla = regla_del_caso_que_decide_el_auditor(glosa, "FA0801")
        assert "el registro de cada radiografía" in regla

    def test_si_no_lo_sabe_dice_servicio(self):
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        glosa = "FA0801 - CARGO FACTURADO DOS VECES - Valor objetado: $ 40.000"
        regla = regla_del_caso_que_decide_el_auditor(glosa, "FA0801")
        assert "LA ENTIDAD PRECISA UN COBRO DOBLE" in regla
        assert "el registro de cada servicio" in regla


# ── 3. El motor completo, con la IA falsa ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(
    monkeypatch,
    glosa: str,
    respuestas: list[str],
    valor_aceptado: str = "0",
    eps: str = "NUEVA EPS",
    info_tarifa=None,
    fecha_del_rips=None,
    secciones: dict[str, list[str]] | None = None,
    **campos,
):
    """El motor completo; la IA, falsa. Devuelve (resultado, [(system, user)]).

    `secciones` (12-11-2026, segunda corrida de la batería «al límite»): lo que
    contesta la IA en la sección de cada causal adicional, por código y en orden;
    la última se repite. Sin él, las secciones no se escriben, como siempre. Lo
    que se le pidió a cada sección queda en `secciones["_pedidos"]`.

    `eps` y `campos` (los demás datos del formulario, como `fecha_radicacion`) son
    del 10-11-2026, para las pruebas de punta a punta de la batería masiva.
    `info_tarifa` (la fila de tarifa que arma el router) y `fecha_del_rips` (la
    fecha del servicio, que sale del RIPS: P-45) son del 11-11-2026, tanda 3.
    """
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
    from tests.test_services.rips_de_prueba import rips_de

    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips_de(fecha_del_rips))
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    recibido: list[tuple[str, str]] = []
    pendientes = list(respuestas)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append((system, user))
        escrito = pendientes.pop(0) if len(pendientes) > 1 else pendientes[0]
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}"
            "</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        if secciones is None:
            return None
        from app.services.quality_gate.orchestrator import QualityGateResult

        codigo = str(kwargs.get("codigo_glosa") or "")
        secciones.setdefault("_pedidos", []).append((codigo, kwargs["user_prompt"]))
        de_la_seccion = secciones[codigo]
        texto = de_la_seccion.pop(0) if len(de_la_seccion) > 1 else de_la_seccion[0]
        return QualityGateResult(estado="APROBADO", dictamen_final=texto, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    if secciones is not None:
        monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado=valor_aceptado,
        numero_factura="HUS0000999918",
        **campos,
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, info_tarifa=info_tarifa)
    )
    return r, recibido


_MOTIVO = "Niega el cobro doble que precisa la entidad sin un registro que lo pruebe"
_PEDIDO = "El escrito niega el cobro doble que precisa la entidad"
_N18 = [N18_1_REAL, N18_2_REAL, N18_3_REAL]


@pytest.mark.parametrize("escrito", _N18, ids=["N18-1", "N18-2", "N18-3"])
def test_n18_pide_el_segundo_intento(monkeypatch, escrito):
    """El escrito real ya no pasa: se le pide a la IA la fórmula del 30-09."""
    r, recibido = _motor(monkeypatch, GLOSA_N18, [escrito, FORMULA])
    assert len(recibido) >= 2
    _system, user_retry = recibido[1]
    assert _PEDIDO in user_retry
    assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in user_retry
    # La segunda respuesta trae la fórmula: el cobro doble ya no deja NO LISTO.
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert r.accion_ia == "REVISAR"


@pytest.mark.parametrize("escrito", _N18, ids=["N18-1", "N18-2", "N18-3"])
def test_n18_si_insiste_queda_no_listo(monkeypatch, escrito):
    r, _ = _motor(monkeypatch, GLOSA_N18, [escrito])
    assert r.bloqueado_para_radicar
    assert _MOTIVO in (r.motivos_bloqueo or [])
    assert "NIEGA UN COBRO DOBLE SIN PRUEBA" in r.dictamen
    # El recuadro dice lo que de verdad hizo el escrito y con el sustantivo del renglón.
    assert "le pide a la entidad que la pruebe" in r.dictamen
    assert "anexe el registro de cada consulta" in r.dictamen


def test_con_la_formula_queda_listo(monkeypatch):
    r, recibido = _motor(monkeypatch, GLOSA_N18, [FORMULA])
    assert not r.bloqueado_para_radicar, r.motivos_bloqueo
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert "NIEGA UN COBRO DOBLE SIN PRUEBA" not in r.dictamen
    # Si hubo segundo intento, no fue por el cobro doble.
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert r.accion_ia == "REVISAR"
    assert "COBRO DOBLE SEÑALADO" in r.dictamen


@pytest.mark.parametrize("escrito", _N18, ids=["N18-1", "N18-2", "N18-3"])
def test_con_valor_aceptado_nada_cambia(monkeypatch, escrito):
    """Lo que escribió el auditor manda (regla del 06-10): ni pedido ni NO LISTO."""
    r, recibido = _motor(monkeypatch, GLOSA_N18, [escrito], valor_aceptado="26000")
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert "COBRO DOBLE SEÑALADO" not in r.dictamen
    assert r.accion_ia != "REVISAR"


def test_en_otra_causal_la_carga_no_cuenta_como_cobro_doble(monkeypatch):
    """El freno solo se aplica cuando la entidad precisa un cobro doble."""
    glosa = (
        "FA0801 - DUPLICIDAD EN LA FACTURACION - CUPS 871121 - RADIOGRAFIA DE TORAX - Valor "
        "objetado: $ 86.750"
    )
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN. LA EPS NO PROBÓ LA "
        "DUPLICIDAD QUE ALEGA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r, recibido = _motor(monkeypatch, glosa, [escrito])
    assert all(_PEDIDO not in user for _s, user in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])
