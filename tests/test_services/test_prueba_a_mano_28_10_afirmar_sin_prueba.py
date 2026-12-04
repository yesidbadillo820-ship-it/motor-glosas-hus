"""Lo que mostró la prueba a mano del 28-10-2026: afirmar sin prueba.

Yesid probó la IA del motor (código 294d4772) con seis glosas inventadas,
pegadas en la pantalla real de «Analizar glosa», y copió lo que devolvió. Dos
escritos salieron «VALIDADO POR EL CONTROL DE CALIDAD» sin poderse radicar, y
un cuadro concluyó sobre una cifra que nadie leyó. Las glosas y los escritos de
abajo son los de esa prueba, al pie de la letra; ningún paciente es real.

Caso 3 (GL-6842, FAMISANAR, FA0201). La entidad precisa un cobro doble: «SE
FACTURAN DOS CONSULTAS… EL MISMO DIA… Y SOLO HAY UNA NOTA DE EVOLUCION». El
escrito dijo «LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS… NO SE CORROBORA» y «NO
CONFIGURA DUPLICIDAD NI INCONSISTENCIA», y salió VALIDADO. El freno del cobro
doble (MG-01; decisiones del 30-09, 09-10 y 13-10) veía «NO SE CONFIGURA
DUPLICIDAD» y «LA SUPUESTA DUPLICIDAD NO SE CORROBORA», pero no esas dos formas.

Caso 6 (GL-6845, FAMISANAR, TA0201, sin fechas). El escrito afirmó «EL VALOR
PACTADO EN EL CONTRATO S-13-1-03-1-04958 ES $254.500» sin la fecha del servicio
y salió VALIDADO. El freno de MG-12 solo miraba el caso en que el contrato de hoy
ya terminó; el de FAMISANAR sigue vigente, pero empezó el 15-04-2026 y sin la
fecha no se sabe si cubría la atención (MG-06, MG-12). Y el «0 DÍAS HÁBILES
DENTRO DEL PLAZO» salió del BLOQUE 1, que sin fechas decía «0 días hábiles
(DENTRO DE TÉRMINOS)».

Caso 4 (GL-6843, COOSALUD, ratificación). El cuadro de la tarifa dijo «✅ Defender
100% (facturado < pactado) … La glosa es INJUSTIFICADA» con un facturado que no
se leyó: se supuso igual a lo objetado. En el mismo análisis, el recuadro ámbar
decía que el motor no pudo hacer la cuenta.
"""

from __future__ import annotations

import asyncio
import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from tests.test_services.rips_de_prueba import rips_de

# ── Lo que pegó Yesid y lo que devolvió la IA (casos.md, 28-10-2026) ────────

GLOSA_3 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
ESCRITO_3 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR FAMISANAR "
    "EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA, CUPS 890302, POR VALOR "
    "OBJETADO DE $ 52.000, DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN "
    "SOLO INFORME NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS Y, POR LO TANTO, NO CONFIGURA "
    "DUPLICIDAD NI INCONSISTENCIA. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, "
    "QUE ESTABLECE LOS CRITERIOS DE GLOSA Y RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE "
    "DUPLICIDAD, Y DE ACUERDO CON EL DECRETO 4747/2007, QUE REGLAMENTA EL PROCEDIMIENTO DE "
    "RECLAMACIÓN Y PROHÍBE EXIGIR DOCUMENTOS NO PREVISTOS, SE RECHAZA LA GLOSA PRESENTADA. "
    "ADICIONALMENTE, LA LEY 1438/2011, EN SU ARTÍCULO 57, GARANTIZA EL DERECHO A UNA RESPUESTA "
    "FUNDADA Y OPORTUNA. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
GLOSA_4 = (
    "TA0201 - SE RATIFICA LA GLOSA: LA TARIFA APLICADA CORRESPONDE AL CONTRATO VIGENTE Y SE "
    "CITA A CONCILIACION - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: "
    "$ 9.800"
)
GLOSA_6 = (
    "TA0201 - DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A LA "
    "PACTADA EN EL CONTRATO - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA "
    "- Valor objetado: $ 85.000"
)
ESCRITO_6 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE DIFERENCIA EN EL VALOR DE LA CONSULTA, "
    "INTERPUESTA POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE PRIMERA VEZ POR MEDICINA "
    "ESPECIALIZADA, CUPS 890202, POR VALOR OBJETADO DE $85.000. DADO QUE EL VALOR PACTADO EN EL "
    "CONTRATO S-13-1-03-1-04958 ES $254.500, CORRESPONDE A LA TARIFA PROPIA DEL ANEXO TARIFARIO "
    "2026, Y EL TRÁMITE SE REALIZÓ EN 0 DÍAS HÁBILES DENTRO DEL PLAZO, LA RECLAMACIÓN ES "
    "IMPROCEDENTE. EL CÓDIGO DE COMERCIO ART. 871 ESTABLECE QUE LOS CONTRATOS SE EJECUTAN DE "
    "BUENA FE, OBLIGANDO A RESPECTAR LO PACTADO. EL CÓDIGO CIVIL ART. 1602 DISPONE QUE TODO "
    "CONTRATO LEGALMENTE CELEBRADO ES LEY PARA LAS PARTES. ADEMÁS, LA RESOLUCIÓN 2284/2023 DEL "
    "MINISTERIO DE SALUD REGULA EL PROCEDIMIENTO DE GLOSAS Y CONFIRMA LA TIPICIDAD DE LA CAUSAL "
    "TA0201. EN VIRTUD DE LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA INMEDIATA."
)
# La fórmula aprobada el 30-09 para el cobro doble: no niega nada.
FORMULA_3 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA "
    "CONSULTA Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR DE $ 52.000; DE LO CONTRARIO, "
    "APORTARÁ EL REGISTRO DE CADA UNA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO "
    "CORRESPONDA."
)
# El escrito del caso 6 sin las frases del contrato y de los días: lo que pide el
# segundo intento.
ESCRITO_6_SIN_EL_CONTRATO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE DIFERENCIA EN EL VALOR DE LA CONSULTA, "
    "INTERPUESTA POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE PRIMERA VEZ POR MEDICINA "
    "ESPECIALIZADA, CUPS 890202, POR VALOR OBJETADO DE $85.000. LA ENTIDAD DEBE PRECISAR LA "
    "TARIFA QUE ESTIMA APLICABLE Y LA DIFERENCIA QUE OBJETA. EL CÓDIGO CIVIL ART. 1602 DISPONE "
    "QUE TODO CONTRATO LEGALMENTE CELEBRADO ES LEY PARA LAS PARTES. SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)

_MOTIVO_COBRO_DOBLE = "Niega el cobro doble que precisa la entidad sin un registro que lo pruebe"
_PEDIDO_COBRO_DOBLE = "El escrito niega el cobro doble que precisa la entidad"
_MOTIVO_SIN_FECHA = "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio"
_PEDIDO_SIN_FECHA = "Falta la fecha del servicio y sin ella no se sabe qué contrato"
# 04-12-2026 (P-309): el aviso que ahora lleva el PRIMER pedido en ese mismo caso.
_AVISO_EN_EL_PRIMER_PEDIDO = (
    "⚠ FALTA LA FECHA DEL SERVICIO (la de radicación o la de recepción no lo es)"
)


# ── El motor completo, con la IA simulada ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(
    monkeypatch,
    glosa: str,
    respuestas: list[str],
    *,
    eps: str = "FAMISANAR EPS",
    contratos_db: dict | None = None,
    info_tarifa: dict | None = None,
    fecha_radicacion=None,
    fecha_recepcion=None,
):
    """El motor completo; la IA, falsa. Devuelve (resultado, [(system, user)])."""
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
    # P-45 (29-10-2026): la fecha del servicio sale del RIPS, no de la radicación.
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips_de(fecha_radicacion))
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
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999918",
        fecha_radicacion=fecha_radicacion,
        fecha_recepcion=fecha_recepcion,
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(
            data, contratos_db=contratos_db or {}, info_tarifa=info_tarifa
        )
    )
    return r, recibido


# ── La fila del catálogo de tarifas, como la tiene el PC de cartera ────────


def _fila(**kw):
    datos = {
        "id": 1,
        "eps": "FAMISANAR",
        "codigo_cups": "890202",
        "codigo_ips": None,
        "descripcion": "CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA",
        "contrato_numero": "S-13-1-03-1-04958",
        "valor_pactado": 254_500.0,
        "tipo_tarifa": "VALOR_FIJO",
        "factor_ajuste": 0.0,
        "modalidad": "TARIFA PROPIA",
        "fuente_archivo": "PROPUESTA_2026_BASE_FINAL_FAMISANAR.xlsx",
        "vigencia_desde": datetime.datetime(2026, 4, 15),
        "vigencia_hasta": datetime.datetime(2027, 4, 15),
        "activa": 1,
    }
    datos.update(kw)
    return SimpleNamespace(**datos)


def _db(fila):
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.first.return_value = fila
    q.all.return_value = [fila]
    db.query.return_value = q
    return db


def _info_tarifa_6():
    """La que arma la búsqueda previa del router: sin el objetado (`pre_lookup_tarifa`)."""
    from app.services.tarifa_lookup_service import evaluar_glosa_tarifa

    return evaluar_glosa_tarifa(
        _db(_fila()),
        eps="FAMISANAR EPS",
        cups="890202",
        valor_facturado=0.0,
        valor_objetado=0.0,
        motivo_glosa=GLOSA_6,
    )


# ═══════════════════════════════════════════════════════════════════════
#  Caso 3 · el cobro doble negado con otras palabras
# ═══════════════════════════════════════════════════════════════════════


class TestCaso3ElFrenoDelCobroDoble:
    def test_el_escrito_de_la_prueba_niega_el_cobro_doble(self):
        from app.services.glosa_service import _niega_la_duplicidad

        assert _niega_la_duplicidad(f"<p>{ESCRITO_3}</p>")

    @pytest.mark.parametrize(
        "frase",
        [
            "Y, POR LO TANTO, NO CONFIGURA DUPLICIDAD NI INCONSISTENCIA.",
            "DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN SOLO INFORME NO "
            "SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS.",
            "LA ALEGADA FACTURACIÓN DE 2 CONSULTAS EL MISMO DÍA NO SE DEMUESTRA.",
        ],
    )
    def test_cada_frase_sola(self, frase):
        from app.services.glosa_service import _niega_la_duplicidad

        assert _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo condicionado no niega (la otra mitad de la fórmula del 30-09).
            "SI LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS NO SE CORROBORA EN EL REGISTRO, EL "
            "HOSPITAL ANEXARÁ LA NOTA DE CADA CONSULTA.",
            "EN CASO DE QUE NO SE CONFIGURE DUPLICIDAD, EL HOSPITAL APORTARÁ EL REGISTRO.",
            # Lo que solo repite la glosa.
            "LA ENTIDAD SEÑALA QUE SE FACTURAN DOS CONSULTAS DE CONTROL EL MISMO DÍA.",
            # Lo que no habla del cobro doble.
            "LA SUPUESTA FALTA DE AUTORIZACIÓN NO SE CORROBORA EN LOS DOCUMENTOS.",
            FORMULA_3,
        ],
    )
    def test_lo_que_no_es_negar(self, frase):
        from app.services.glosa_service import _niega_la_duplicidad

        assert not _niega_la_duplicidad(f"<p>{frase}</p>"), frase

    def test_pide_el_segundo_intento_con_la_formula(self, monkeypatch):
        r, recibido = _motor(monkeypatch, GLOSA_3, [ESCRITO_3, FORMULA_3])
        assert len(recibido) >= 2, "El escrito que niega el cobro doble no pidió segundo intento."
        assert _PEDIDO_COBRO_DOBLE in recibido[1][1]
        assert (
            "y lo pondrá a disposición de la entidad en la mesa de conciliación" in recibido[1][1]
        )
        assert _MOTIVO_COBRO_DOBLE not in (r.motivos_bloqueo or [])

    def test_si_la_ia_insiste_queda_no_listo(self, monkeypatch):
        r, _ = _motor(monkeypatch, GLOSA_3, [ESCRITO_3])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])
        assert "NIEGA UN COBRO DOBLE SIN PRUEBA" in r.dictamen
        # El recuadro de siempre sigue: lo decide el auditor.
        assert "COBRO DOBLE SEÑALADO" in r.dictamen
        assert r.accion_ia == "REVISAR"


# ═══════════════════════════════════════════════════════════════════════
#  Caso 6 · el contrato y su tarifa sin la fecha del servicio, y los «0 días»
# ═══════════════════════════════════════════════════════════════════════

_CONTRATOS_DB = {"FAMISANAR EPS": "CONTRATO S-13-1-03-1-04958"}


class TestCaso6SinLaFechaDelServicio:
    def test_si_la_ia_insiste_queda_no_listo(self, monkeypatch):
        r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
        )
        assert len(recibido) >= 2, "Afirmar la tarifa del contrato sin fecha no pidió reintento."
        assert _PEDIDO_SIN_FECHA in recibido[1][1]
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_FECHA in (r.motivos_bloqueo or [])
        assert "EL ESCRITO AFIRMA EL CONTRATO O SU TARIFA SIN LA FECHA DEL SERVICIO" in r.dictamen
        # El recuadro dice qué frase y qué hacer.
        assert "EL VALOR PACTADO EN EL CONTRATO S-13-1-03-1-04958 ES $254.500" in r.dictamen
        # 11-11-2026: el formulario no tiene casilla para la fecha del servicio
        # (sale del RIPS; P-45), así que el recuadro ya no manda a escribirla ahí.
        assert "escriba la fecha del servicio en el formulario" not in r.dictamen
        assert "revise que el RIPS de la factura esté en el expediente" in r.dictamen

    def test_con_el_segundo_intento_limpio_no_queda_no_listo_por_esto(self, monkeypatch):
        r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6, ESCRITO_6_SIN_EL_CONTRATO],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
        )
        assert len(recibido) >= 2
        assert _MOTIVO_SIN_FECHA not in (r.motivos_bloqueo or [])

    def test_sin_fechas_la_ia_no_recibe_cero_dias(self, monkeypatch):
        _r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6_SIN_EL_CONTRATO],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
        )
        user = recibido[0][1]
        assert "0 días hábiles" not in user
        assert "Tiempo transcurrido: Sin datos de fechas" in user

    def test_con_las_fechas_los_dias_si_llegan(self, monkeypatch):
        _r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6_SIN_EL_CONTRATO],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
            fecha_radicacion=datetime.date(2026, 10, 1),
            fecha_recepcion=datetime.date(2026, 10, 15),
        )
        assert "días hábiles (DENTRO DE TÉRMINOS)" in recibido[0][1]

    def test_sin_el_rips_el_primer_pedido_ya_lo_avisa(self, monkeypatch):
        """04-12-2026 (P-309). La medición del 01-12 contó 154 segundos intentos por este
        freno en 239 análisis: el primer pedido no decía nada. Ahora lo dice, con las
        palabras del segundo intento, y el escrito que obedece no paga otra llamada."""
        from app.services.contrato_sin_fecha import NO_AFIRMES_EL_CONTRATO

        r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6_SIN_EL_CONTRATO],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
        )
        primero = recibido[0][1]
        assert _AVISO_EN_EL_PRIMER_PEDIDO in primero
        assert NO_AFIRMES_EL_CONTRATO in primero
        assert "sin la frase de la tarifa ni la del contrato" in primero
        assert not any(_PEDIDO_SIN_FECHA in user for _system, user in recibido)
        assert _MOTIVO_SIN_FECHA not in (r.motivos_bloqueo or [])

    def test_con_solo_la_recepcion_tambien_lo_avisa(self, monkeypatch):
        """P-45: la fecha de recepción no es la del servicio. Es el caso de casi todas las
        glosas que entran por la Bandeja sin el RIPS en el expediente."""
        _r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6_SIN_EL_CONTRATO],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
            fecha_recepcion=datetime.date(2026, 10, 15),
        )
        assert _AVISO_EN_EL_PRIMER_PEDIDO in recibido[0][1]
        assert "S-13-1-03-1-04958" in recibido[0][1], "los datos del contrato se quedan"

    def test_con_la_fecha_del_rips_el_primer_pedido_no_lo_avisa(self, monkeypatch):
        _r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6_SIN_EL_CONTRATO],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
            fecha_radicacion=datetime.date(2026, 10, 1),
            fecha_recepcion=datetime.date(2026, 10, 15),
        )
        assert _AVISO_EN_EL_PRIMER_PEDIDO not in recibido[0][1]
        assert "Contrato vigente" in recibido[0][1]

    def test_si_la_ia_no_obedece_el_aviso_el_freno_sigue_ahi(self, monkeypatch):
        """El aviso no reemplaza al freno: si aun así afirma la tarifa del contrato, hay
        segundo intento y, si insiste, NO LISTO (decisión de Yesid del 14-10)."""
        r, recibido = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
            fecha_recepcion=datetime.date(2026, 10, 15),
        )
        assert _AVISO_EN_EL_PRIMER_PEDIDO in recibido[0][1]
        assert any(_PEDIDO_SIN_FECHA in user for _system, user in recibido[1:])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_FECHA in (r.motivos_bloqueo or [])

    def test_con_la_fecha_el_contrato_que_regia_si_se_nombra(self, monkeypatch):
        """Con la fecha se sabe qué contrato regía: nombrar su tarifa no es este defecto."""
        r, _ = _motor(
            monkeypatch,
            GLOSA_6,
            [ESCRITO_6],
            contratos_db=_CONTRATOS_DB,
            info_tarifa=_info_tarifa_6(),
            fecha_radicacion=datetime.date(2026, 10, 1),
            fecha_recepcion=datetime.date(2026, 10, 15),
        )
        assert _MOTIVO_SIN_FECHA not in (r.motivos_bloqueo or [])


class TestLaFichaSinFecha:
    """Cuándo cuenta como «sin la fecha del servicio» (`contrato_sin_fecha`)."""

    def _ficha(self):
        from app.services.glosa_ia_prompts import get_contrato

        return get_contrato("FAMISANAR EPS", None)

    def test_sin_fecha_en_una_glosa_de_tarifa_cuenta(self):
        from app.services.contrato_sin_fecha import con_la_fecha_que_falta, es_ficha_sin_fecha

        ficha = self._ficha()
        assert not es_ficha_sin_fecha(ficha), "El contrato de FAMISANAR sigue vigente hoy."
        assert es_ficha_sin_fecha(con_la_fecha_que_falta(ficha, None, "TA0201", GLOSA_6))

    def test_la_ficha_del_catalogo_no_se_toca(self):
        from app.services.contrato_sin_fecha import con_la_fecha_que_falta

        ficha = self._ficha()
        antes = dict(ficha)
        con_la_fecha_que_falta(ficha, None, "TA0201", GLOSA_6)
        assert ficha == antes

    def test_con_la_fecha_no_cuenta(self):
        from app.services.contrato_sin_fecha import con_la_fecha_que_falta, es_ficha_sin_fecha

        ficha = self._ficha()
        assert not es_ficha_sin_fecha(
            con_la_fecha_que_falta(ficha, datetime.date(2026, 10, 1), "TA0201", GLOSA_6)
        )

    def test_en_una_causal_que_no_toca_el_contrato_no_cuenta(self):
        from app.services.contrato_sin_fecha import con_la_fecha_que_falta, es_ficha_sin_fecha

        glosa = (
            "SO0801 - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
            "HEMOGRAMA IV - Valor objetado: $ 23.800"
        )
        assert not es_ficha_sin_fecha(con_la_fecha_que_falta(self._ficha(), None, "SO0801", glosa))

    def test_sin_contrato_no_cuenta(self):
        from app.services.contrato_sin_fecha import con_la_fecha_que_falta, es_ficha_sin_fecha

        ficha = {"numero": "SIN CONTRATO PACTADO", "tarifa": "SOAT PLENO"}
        assert not es_ficha_sin_fecha(con_la_fecha_que_falta(ficha, None, "TA0201", GLOSA_6))


# ═══════════════════════════════════════════════════════════════════════
#  Caso 4 · el cuadro de la tarifa no concluye sobre un facturado supuesto
# ═══════════════════════════════════════════════════════════════════════


def _info_caso_4(valor_facturado: float = 0.0):
    """La búsqueda que pinta el cuadro (`_agregar_banner_tarifa_post`): con el objetado."""
    from app.services.tarifa_lookup_service import evaluar_glosa_tarifa

    fila = _fila(
        eps="COOSALUD",
        codigo_cups="890302",
        descripcion="CONSULTA DE CONTROL POR ESPECIALISTA",
        contrato_numero="68001C00060340-24",
        valor_pactado=69_731.0,
        modalidad="TARIFA PACTADA",
        fuente_archivo="TARIFAS ESE HUS 2025- COOSALUD.xlsx",
        vigencia_desde=None,
        vigencia_hasta=None,
    )
    return evaluar_glosa_tarifa(
        _db(fila),
        eps="COOSALUD",
        cups="890302",
        valor_facturado=valor_facturado,
        valor_objetado=9_800.0,
        motivo_glosa=GLOSA_4,
    )


class TestCaso4ElCuadroNoConcluyeSobreUnSupuesto:
    def test_el_facturado_se_supuso(self):
        info = _info_caso_4()
        assert info["facturado_asumido"] is True
        assert info["valor_facturado"] == 9_800.0, "El supuesto se sigue mostrando, marcado."

    def test_la_recomendacion_no_concluye(self):
        rec = _info_caso_4()["recomendacion"]
        assert rec["accion"] == "REVISAR"
        assert "Defender" not in rec["titulo"]
        assert "INJUSTIFICADA" not in rec["razon"]

    def test_el_cuadro_lo_pregunta_y_no_lo_afirma(self):
        from app.utils.parsers_glosa import _generar_banner_tarifa_html

        html = _generar_banner_tarifa_html(_info_caso_4())
        assert "Defender 100%" not in html
        assert "La glosa es INJUSTIFICADA" not in html
        assert "se supuso igual a lo objetado" in html
        assert "¿Cuánto facturó el hospital" in html
        # Con lo que dice el recuadro ámbar: la cuenta no está hecha.
        assert "no hay con qué compararla" in html

    def test_con_el_facturado_leido_el_cuadro_concluye_como_siempre(self):
        rec = _info_caso_4(valor_facturado=9_800.0)["recomendacion"]
        assert rec["titulo"] == "✅ Defender 100% (facturado < pactado)"

    def test_el_cuadro_no_llega_al_papel_que_se_radica(self):
        from app.utils.html_a_texto import quitar_cuadros_de_trabajo
        from app.utils.parsers_glosa import _generar_banner_tarifa_html

        html = _generar_banner_tarifa_html(_info_caso_4()) + "<p>ESE HUS SE RATIFICA.</p>"
        assert "Tarifa pactada encontrada" not in quitar_cuadros_de_trabajo(html)
