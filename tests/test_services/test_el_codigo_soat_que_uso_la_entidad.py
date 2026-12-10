"""P-60: con qué código SOAT liquidó la entidad (G-73, 09-12-2026).

Yesid: «E: de acuerdo con la propuesta de cada una». Queda: «Que lo diga, también en
el texto fijo. Es un dato que sale de la tabla del motor, no de la IA».

El caso real es N06 de la batería b5dd0fd1 (14-10-2026): FAMISANAR reconoció
$ 279.900 por día de incubadora (CUPS 120B01). Con la tabla SOAT 2026 del motor y el
−5 % del contrato de FAMISANAR, eso es el 38715 (instituciones de primer nivel). El
hospital es de tercer y cuarto nivel: le corresponde el 38735.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import codigo_soat_de_la_entidad as P60


class TestLaCuenta:
    def test_el_caso_real_n06(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 279_900, -5)
        assert c is not None
        assert (c.codigo_entidad, c.codigo_hospital) == ("38715", "38735")
        assert "PRIMER NIVEL" in c.seccion_entidad
        assert "TERCER NIVEL" in c.seccion_hospital
        assert c.valor_entidad == 279_900

    def test_sin_contrato_con_el_soat_pleno(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 294_600)
        assert c is not None and c.codigo_entidad == "38715" and c.porcentaje is None

    def test_el_de_segundo_nivel(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 439_600, -5)
        assert c is not None and c.codigo_entidad == "38725"

    def test_a_la_centena(self):
        # La tarifa va a la centena: $ 99 de más o de menos sigue siendo ese código.
        assert P60.el_codigo_que_uso_la_entidad("120B01", 2026, 279_999, -5) is not None
        assert P60.el_codigo_que_uso_la_entidad("120B01", 2026, 280_100, -5) is None

    @pytest.mark.parametrize(
        "cups,anio,reconocido,porcentaje",
        [
            pytest.param("120B01", 2026, 534_000, -5, id="pago-el-de-tercer-nivel"),
            pytest.param("120B01", 2026, 300_000, -5, id="no-cuadra-con-ninguno"),
            pytest.param("120B01", None, 279_900, -5, id="sin-anio"),
            pytest.param("120B01", 2026, 0, -5, id="sin-lo-reconocido"),
            pytest.param("", 2026, 279_900, -5, id="sin-cups"),
            pytest.param("890302", 2026, 50_000, None, id="cups-sin-niveles"),
        ],
    )
    def test_sin_dudas_o_nada(self, cups, anio, reconocido, porcentaje):
        assert P60.el_codigo_que_uso_la_entidad(cups, anio, reconocido, porcentaje) is None


class TestLaFrase:
    def test_la_frase_sale_de_la_tabla(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 279_900, -5)
        f = P60.frase_para_el_escrito(c)
        assert "CÓDIGO SOAT 38715" in f
        assert "INCUBADORA - INSTITUCIONES DE PRIMER NIVEL" in f
        assert "$ 279.900 POR UNIDAD" in f
        assert "EN 2026, CON EL −5 % DEL CONTRATO" in f
        assert "TERCER Y CUARTO NIVEL DE COMPLEJIDAD" in f
        assert "ES EL 38735 (INCUBADORA - INSTITUCIONES DE TERCER NIVEL)." in f

    def test_sin_contrato_no_habla_del_contrato(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 294_600)
        assert "CONTRATO" not in P60.frase_para_el_escrito(c)

    def test_la_ia_la_recibe_para_copiarla(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 279_900, -5)
        dato = P60.dato_para_la_ia(c)
        assert "TAL CUAL" in dato and P60.frase_para_el_escrito(c) in dato

    def test_el_escrito_lo_dice(self):
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 279_900, -5)
        assert P60.el_escrito_lo_dice(P60.frase_para_el_escrito(c), c)
        assert not P60.el_escrito_lo_dice("LA ENTIDAD LIQUIDÓ CON EL 38715.", c)


class TestParaElAnalisis:
    def test_famisanar_con_el_porcentaje_de_la_malla(self):
        # El contrato S13103104958 de FAMISANAR (malla): SOAT UVB −5 %, desde el 15-04-2026.
        assert P60._porcentaje_del_contrato("FAMISANAR EPS", date(2026, 9, 15)) == -5.0

    def test_lo_reconocido_por_unidad(self):
        info = {"valor_reconocido": 279_900, "reconocido_es_unitario": True, "unidades": 3}
        c = P60.para_el_analisis(info, "120B01", "FAMISANAR EPS", date(2026, 9, 15))
        assert c is not None and c.codigo_entidad == "38715"

    def test_lo_reconocido_en_total_se_divide_por_las_unidades(self):
        info = {"valor_reconocido": 839_700, "reconocido_es_unitario": False, "unidades": 3}
        c = P60.para_el_analisis(info, "120B01", "FAMISANAR EPS", date(2026, 9, 15))
        assert c is not None and c.reconocido_por_unidad == 279_900

    @pytest.mark.parametrize(
        "info,fecha",
        [
            pytest.param(None, date(2026, 9, 15), id="sin-info"),
            pytest.param({"valor_reconocido": 0}, date(2026, 9, 15), id="sin-reconocido"),
            pytest.param({"valor_reconocido": 279_900}, None, id="sin-fecha"),
            pytest.param({"valor_reconocido": 279_900}, "2026-09-15", id="fecha-en-texto"),
        ],
    )
    def test_sin_los_datos_no_dice_nada(self, info, fecha):
        assert P60.para_el_analisis(info, "120B01", "FAMISANAR EPS", fecha) is None


class TestElTextoFijo:
    def test_va_despues_del_tercer_lugar(self):
        from app.services.glosa_service import generar_texto_injustificada

        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 294_600)
        frase = P60.frase_para_el_escrito(c)
        t = generar_texto_injustificada(
            "SANITAS",
            "TA0201",
            "$ 30.000",
            "TA0201 MAYOR VALOR COBRADO",
            fecha_hecho=date(2026, 9, 15),
            codigo_de_la_entidad=frase,
        )
        assert "QUE JUSTIFIQUE LA REDUCCIÓN APLICADA. " + frase in t

    def test_sin_la_frase_queda_como_antes(self):
        from app.services.glosa_service import generar_texto_injustificada

        args = ("SANITAS", "TA0201", "$ 30.000", "TA0201 MAYOR VALOR COBRADO")
        antes = generar_texto_injustificada(*args, fecha_hecho=date(2026, 9, 15))
        ahora = generar_texto_injustificada(
            *args, fecha_hecho=date(2026, 9, 15), codigo_de_la_entidad=""
        )
        assert antes == ahora
        assert "CÓDIGO SOAT" not in antes


# ── De punta a punta: «Analizar» con el texto real de N06 y una IA de mentira ──

from tests.test_api.test_revision_b_plata import (  # noqa: E402,F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

#: El texto real del caso N06 (tools/bateria_ia_casos_2.json), con sus cifras: 3 días
#: a $ 500.000 facturados y $ 279.900 reconocidos.
N06 = (
    "TA5801 - Los cargos por procedimientos quirúrgicos o intervencionistas que vienen "
    "relacionados o justificados en los soportes de cobro presentan diferencias con los valores "
    "pactados o establecidos por la norma - CUPS 120B01 - SALA ESPECIAL (INCUBADORA III NIVEL) - "
    "Valor objetado: $ 660.300 - TA5801 Los cargos por procedimientos quirúrgicos o "
    "intervencionistas que vienen relacionados o justificados en los soportes de cobro presentan "
    "diferencias con los valores pactados o establecidos por la norma SE REALIZA OBJECIÓN POR "
    "MAYOR VALOR COBRADO DE ACUERDO A TARIFA CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO "
    "INTERNACION EN UNIDAD DE CUIDADO BASICO NEONATAL (CUNA O INCUBADORA) CÓDIGO 120B01 SE "
    "RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA DE $ 660300 DE 3 UNIDAD(ES), VALOR UNITARIO "
    "CONTRATADO PARA LA FECHA DE PRESTACIÓN DEL SERVICIO CON EPS FAMISANAR 279,900 EQUIVALENTE A "
    "TARIFA SOAT_UVB-2026 + -5%VALOR UNITARIO FACTURADO POR IPS $ 500,000$660300"
)

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA TA5801 POR CONCEPTO DE TARIFA, POR VALOR OBJETADO DE $ 660.300. "
    "EL DESCUENTO UNILATERAL NO PUEDE SER IMPUESTO EN VÍA DE GLOSA. POR LO EXPUESTO, SE SOLICITA "
    "EL LEVANTAMIENTO DE LA GLOSA TA5801."
)


def _analizar(client, db_session, monkeypatch, argumento, con_rips=True):  # noqa: F811
    import app.services.glosa_service as gs
    from tests.test_services.rips_de_prueba import rips_de

    prompts: list[str] = []

    async def _ia(self, system, user, eps="", codigo="", **kw):
        prompts.append(user)
        return (f"<argumento>{argumento}</argumento>", "prueba/fija")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", _ia)
    # P-45: la fecha cierta del servicio sale del RIPS. Sin ella, P-60 no dice nada.
    _rips = rips_de("2026-09-15") if con_rips else None
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: _rips)
    r = client.post(
        "/analizar",
        data=dict(
            eps="FAMISANAR EPS",
            etapa="RESPUESTA",
            valor_aceptado="0",
            tabla_excel=N06,
            numero_factura="HUS0000549506",
            fecha_radicacion="2026-09-15",
            modo_respuesta="defender",
        ),
    )
    assert r.status_code == 200, r.text[:300]
    return prompts, r.json()


class TestDePuntaAPunta:
    def test_la_ia_recibe_el_dato(self, client, db_session, monkeypatch):  # noqa: F811
        prompts, _ = _analizar(client, db_session, monkeypatch, ARGUMENTO)
        assert prompts, "la IA no se llamó"
        assert "CON QUÉ CÓDIGO SOAT LIQUIDÓ LA ENTIDAD (P-60)" in prompts[0]
        assert "CÓDIGO SOAT 38715" in prompts[0] and "ES EL 38735" in prompts[0]

    def test_si_la_ia_no_lo_copia_sale_el_aviso(self, client, db_session, monkeypatch):  # noqa: F811
        _, cuerpo = _analizar(client, db_session, monkeypatch, ARGUMENTO)
        todo = str(cuerpo)
        assert "no dice con qué código SOAT liquidó la entidad" in todo
        assert "CÓDIGO SOAT 38715" in todo

    def test_si_la_ia_lo_copia_no_hay_aviso(self, client, db_session, monkeypatch):  # noqa: F811
        c = P60.el_codigo_que_uso_la_entidad("120B01", 2026, 279_900, -5)
        argumento = ARGUMENTO.replace(
            "EN VÍA DE GLOSA.", "EN VÍA DE GLOSA. " + P60.frase_para_el_escrito(c)
        )
        _, cuerpo = _analizar(client, db_session, monkeypatch, argumento)
        assert "no dice con qué código SOAT liquidó la entidad" not in str(cuerpo)

    def test_sin_la_fecha_del_rips_no_se_dice(self, client, db_session, monkeypatch):  # noqa: F811
        # La fecha de radicación no es la del servicio (P-45), y con ella el escrito no
        # afirma la tarifa del contrato (MG-12).
        prompts, cuerpo = _analizar(client, db_session, monkeypatch, ARGUMENTO, con_rips=False)
        assert prompts and "(P-60)" not in prompts[0]
        assert "no dice con qué código SOAT liquidó la entidad" not in str(cuerpo)
