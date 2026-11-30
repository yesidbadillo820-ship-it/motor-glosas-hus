"""Los días restantes se calculan al leer, no se guardan (V2, Pilar 4, 03-09-2026).

La columna `dias_restantes` se escribía una vez, al analizar, y quedaba
congelada. La corrección por barrido periódico se descartó por orden del
auditor: el tiempo es continuo, no se persiste. Ahora `motor_vencimientos.
evaluar()` calcula el plazo EN CALIENTE por glosa —recepción de la glosa (o,
sin ella, radicación de la factura) contra HOY, días hábiles descontando fines
de semana y festivos colombianos— y la columna guardada queda solo como
respaldo para glosas sin fechas.
"""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.services.vencimiento_dinamico import (
    dias_restantes_de,
    dias_restantes_hoy,
    es_critica,
    umbral_critico,
)


def _feriado_entre_semana_2026() -> date:
    """Un festivo colombiano de 2026 que caiga lunes-viernes, tomado del
    calendario real del sistema (FERIADOS_CO): la prueba no inventa fechas."""
    from app.services.glosa_service import FERIADOS_CO

    for f in FERIADOS_CO:
        d = date.fromisoformat(f)
        if d.year == 2026 and d.weekday() < 5:
            return d
    pytest.skip("FERIADOS_CO no trae festivos 2026 entre semana")


class TestElPlazoEsDeQuinceDias:
    """04-11-2026, PN-24. Yesid, sobre P-95: «15 días para todas, así
    estandarizamos y nos curamos en salud». Antes se contaban 20, los de la
    extemporaneidad de la glosa de la entidad, que es otra cuenta y no cambia."""

    def test_el_plazo_para_contestar_es_de_quince_dias(self):
        from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

        assert DIAS_HABILES_PARA_CONTESTAR == 15

    def test_la_extemporaneidad_de_la_entidad_sigue_en_veinte(self):
        from app.services.glosa_service import DIAS_HABILES_LIMITE_EXTEMPORANEA

        assert DIAS_HABILES_LIMITE_EXTEMPORANEA == 20


class TestElRelojCorreSolo:
    def test_el_mismo_dia_no_consume_plazo(self):
        hoy = date(2026, 9, 3)  # jueves
        assert dias_restantes_hoy(hoy, hoy=hoy) == 15

    def test_cada_dia_habil_consume_uno(self):
        base = date(2026, 9, 1)  # martes
        assert dias_restantes_hoy(base, hoy=date(2026, 9, 2)) == 14
        assert dias_restantes_hoy(base, hoy=date(2026, 9, 4)) == 12

    def test_el_fin_de_semana_no_consume(self):
        base = date(2026, 9, 4)  # viernes
        assert (
            dias_restantes_hoy(base, hoy=date(2026, 9, 5))  # sábado
            == dias_restantes_hoy(base, hoy=date(2026, 9, 6))  # domingo
            == dias_restantes_hoy(base, hoy=base)
        )

    def test_el_festivo_colombiano_no_consume(self):
        festivo = _feriado_entre_semana_2026()
        vispera = festivo - timedelta(days=1)
        # Del día antes del festivo al festivo mismo: cero hábiles consumidos.
        assert dias_restantes_hoy(vispera, hoy=festivo) == dias_restantes_hoy(
            vispera, hoy=vispera
        ), "un festivo de FERIADOS_CO no puede descontar plazo"

    def test_el_dia_quince_es_el_ultimo_y_todavia_no_vence(self):
        """El plazo es de 15 días hábiles (PN-24) y el día 15 todavía se
        contesta a tiempo: «dentro de» el plazo, como cuenta el motor la
        extemporaneidad (`dias > plazo`)."""
        base = date(2026, 9, 1)  # martes; septiembre de 2026 no tiene festivos
        assert dias_restantes_hoy(base, hoy=date(2026, 9, 22)) == 0

    def test_pasado_el_plazo_baja_de_cero(self):
        """04-11-2026, «Vencidas» siempre en 0. El conteo se topaba en 0, y
        Vencimientos solo marca VENCIDA por debajo de 0: lo vencido salía como
        crítico («Vencidas 0», «Críticas 3.903»). Ahora el número dice cuántos
        días hábiles lleva vencida."""
        base = date(2026, 9, 1)
        assert dias_restantes_hoy(base, hoy=date(2026, 9, 23)) == -1
        assert dias_restantes_hoy(base, hoy=date(2026, 9, 25)) == -3
        assert dias_restantes_hoy(date(2026, 1, 5), hoy=date(2026, 6, 1)) < -50

    def test_sin_fecha_no_se_inventa_plazo(self):
        assert dias_restantes_hoy(None) is None

    def test_acepta_datetime_y_date(self):
        hoy = date(2026, 9, 3)
        assert dias_restantes_hoy(datetime(2026, 9, 1, 10, 30), hoy=hoy) == dias_restantes_hoy(
            date(2026, 9, 1), hoy=hoy
        )


class TestLaBaseDelCalculo:
    # 20-10-2026 (revisión en contra del arreglo de la fecha de radicación).
    # Antes mandaba la radicación de la factura. Casi ninguna glosa la tenía
    # guardada, así que el tablero contaba desde la recepción; cuando /analizar
    # empezó a guardarla, una glosa recibida hace tres días hábiles salía en
    # ALTA (y una extemporánea, VENCIDA). El plazo que corre es el del hospital
    # para contestar, y ese cuenta desde que recibió la glosa (CO-03: «desde la
    # fecha de cada glosa»). La radicación queda de respaldo.
    def test_manda_la_recepcion_de_la_glosa(self):
        hoy = date(2026, 10, 20)
        g = SimpleNamespace(
            fecha_radicacion_factura=datetime(2026, 9, 25),
            fecha_recepcion=datetime(2026, 10, 15),
        )
        assert dias_restantes_de(g, hoy=hoy) == dias_restantes_hoy(date(2026, 10, 15), hoy=hoy)
        assert dias_restantes_de(g, hoy=hoy) == 12  # 15 días (PN-24) menos 3 hábiles

    def test_sin_radicacion_usa_la_recepcion(self):
        hoy = date(2026, 9, 10)
        g = SimpleNamespace(fecha_radicacion_factura=None, fecha_recepcion=datetime(2026, 9, 1))
        assert dias_restantes_de(g, hoy=hoy) == dias_restantes_hoy(date(2026, 9, 1), hoy=hoy)

    def test_sin_recepcion_usa_la_radicacion(self):
        hoy = date(2026, 9, 10)
        g = SimpleNamespace(fecha_radicacion_factura=datetime(2026, 9, 1), fecha_recepcion=None)
        assert dias_restantes_de(g, hoy=hoy) == dias_restantes_hoy(date(2026, 9, 1), hoy=hoy)

    def test_sin_ninguna_fecha_devuelve_none(self):
        assert dias_restantes_de(SimpleNamespace()) is None


class TestQueVaEnRojo:
    @pytest.mark.parametrize(
        "dias,esperado", [(0, True), (1, True), (3, True), (4, False), (20, False)]
    )
    def test_umbral_de_tres_dias_habiles(self, dias, esperado):
        assert es_critica(dias, 3) is esperado

    def test_sin_dato_no_es_critica(self):
        assert es_critica(None) is False

    def test_el_umbral_es_el_de_la_tabla_del_area(self, monkeypatch):
        """30-10-2026: una sola regla con Vencimientos (Yesid: «deben salir de
        una sola regla»). Antes este módulo tenía el suyo, 3 días. Desde el
        04-11-2026 la tabla del área también es de 3 (PN-24)."""
        monkeypatch.delenv("VENCIMIENTOS_DIAS_CRITICA", raising=False)
        assert umbral_critico() == 3
        monkeypatch.setenv("VENCIMIENTOS_DIAS_CRITICA", "2")
        assert umbral_critico() == 2


class TestEvaluarCalculaEnCaliente:
    """`motor_vencimientos.evaluar()` ya no cree en la columna congelada."""

    def _glosa(self, **kw):
        base = dict(
            estado="ABIERTA",
            workflow_state="RADICADA",
            auditor_email="",
            dias_restantes=18,
            fecha_radicacion_factura=None,
            fecha_recepcion=None,
            factura="HUS1",
            eps="NUEVA EPS",
            codigo_glosa="SO0101",
            valor_objetado=100000.0,
        )
        base.update(kw)
        return SimpleNamespace(**base)

    def test_la_columna_congelada_ya_no_engana(self):
        from app.services.motor_vencimientos import Urgencia, evaluar

        # La tabla dice 18 días, pero la factura se radicó hace tres meses.
        vieja = self._glosa(fecha_radicacion_factura=datetime.now() - timedelta(days=90))
        r = evaluar([vieja])
        assert len(r.en_riesgo) == 1
        # 04-11-2026: VENCIDA, y no CRÍTICA con 0 días. Esta prueba fijaba el
        # tope en 0, que es lo que sumaba lo vencido a las críticas.
        assert r.en_riesgo[0].dias_restantes < 0, "el plazo real ya se venció"
        assert r.en_riesgo[0].urgencia is Urgencia.VENCIDA
        assert r.en_riesgo[0].como_dict()["dias_restantes"] < 0

    def test_una_glosa_recien_recibida_no_sale_en_alerta(self):
        """La factura se radicó hace dos meses y la glosa llegó hoy: el hospital
        tiene su plazo entero. Contando desde la radicación salía vencida."""
        from app.services.motor_vencimientos import evaluar

        g = self._glosa(
            fecha_radicacion_factura=datetime.now() - timedelta(days=60),
            fecha_recepcion=datetime.now(),
        )
        assert evaluar([g]).en_riesgo == []

    def test_sin_fechas_manda_el_respaldo_guardado(self):
        from app.services.motor_vencimientos import evaluar

        sin_fechas = self._glosa(dias_restantes=1)
        r = evaluar([sin_fechas])
        assert len(r.en_riesgo) == 1
        assert r.en_riesgo[0].dias_restantes == 1

    def test_una_cerrada_no_compite_contra_el_reloj(self):
        from app.services.motor_vencimientos import evaluar

        cerrada = self._glosa(
            estado="CONCILIADA",
            fecha_radicacion_factura=datetime.now() - timedelta(days=90),
        )
        assert evaluar([cerrada]).en_riesgo == []

    def test_no_escribe_nada_en_la_glosa(self):
        from app.services.motor_vencimientos import evaluar

        g = self._glosa(fecha_radicacion_factura=datetime.now() - timedelta(days=90))
        evaluar([g])
        assert g.dias_restantes == 18, "evaluar es pura: no toca el objeto ni la base"


class TestNoQuedaRastroDelDemonio:
    def test_el_modulo_del_barrido_ya_no_existe(self):
        import importlib.util

        assert importlib.util.find_spec("app.services.demonio_vencimientos") is None

    def test_el_arranque_de_uvicorn_no_lo_menciona(self):
        from tests.codigo_del_arranque import codigo_del_arranque

        src = codigo_del_arranque()
        assert "demonio_vencimientos" not in src
        assert "vencimiento_dinamico" in src  # el comentario que explica el cambio


class TestLaPantallaAvisaEnRojo:
    def _html(self) -> str:
        return io.open("static/index.html", encoding="utf-8").read()

    # 19-10-2026: la tarjeta «Próximas a vencer» de Analizar se cambió por una
    # sola línea que lee /alertas/vencimientos, la misma fuente y los mismos
    # umbrales de la pantalla Vencimientos. La regla sigue: lo crítico va en
    # rojo ANTES de vencerse. La línea se corre de verdad, con node, en
    # tests/test_frontend/test_el_cero_de_vencimientos_no_puede_mentir.py.
    def _linea(self) -> str:
        html = self._html()
        return html.split("function paVencimientosHTML(d){", 1)[1].split("\n}\n", 1)[0]

    def test_cuenta_las_criticas_de_tres_dias(self):
        linea = self._linea()
        assert "criticas = c.CRITICA || 0" in linea
        assert "(u.critica || 2)" in linea, "el umbral es el de la pantalla Vencimientos"

    def test_las_criticas_pintan_en_rojo(self):
        linea = self._linea()
        i = linea.index("if(criticas > 0){")
        assert "pa-vence-rojo" in linea[i : i + 120]

    def test_ya_no_promete_un_demonio(self):
        assert "demonio" not in self._html().lower()


def test_hoy_con_hora_cuenta_igual_que_hoy_sin_hora():
    """10-11-2026: la recepción pasa `datetime.now()` como «hoy». Comparar fecha
    con fecha y hora tumbaba la fila al importar."""
    base = date(2026, 10, 14)
    assert dias_restantes_hoy(base, datetime(2026, 11, 6, 15, 30)) == dias_restantes_hoy(
        base, date(2026, 11, 6)
    )
    assert dias_restantes_hoy(datetime(2026, 11, 6, 8, 0), datetime(2026, 11, 6, 17, 0)) == 15


class TestLaFechaDelPlazo:
    """10-11-2026, prueba en vivo de «Radicación y plazos». La columna «Vence»
    mostraba el VENCE guardado de Cartera: vacío en 5.868 de 6.070 glosas, y
    donde lo había podía contradecir a «Días» («Vence 02/11/2026» junto a
    «Vencida hace 3»). `fecha_limite` es la fecha de la misma cuenta de los
    días: el último día hábil del plazo."""

    def test_es_el_dia_en_que_quedan_cero(self):
        from app.services.vencimiento_dinamico import fecha_limite

        base = date(2026, 9, 1)  # martes; septiembre de 2026 no tiene festivos
        assert fecha_limite(base) == date(2026, 9, 22)
        assert dias_restantes_hoy(base, hoy=fecha_limite(base)) == 0

    def test_salta_el_festivo_como_la_cuenta_de_los_dias(self):
        """El caso de la prueba: recibida el 14-10-2026, con el festivo del 2
        de noviembre en medio. El plazo va hasta el 5 de noviembre, y el 10 de
        noviembre lleva 3 días hábiles vencida."""
        from app.services.glosa_service import FERIADOS_CO
        from app.services.vencimiento_dinamico import fecha_limite

        if "2026-11-02" not in FERIADOS_CO:
            pytest.skip("FERIADOS_CO no trae el 2 de noviembre de 2026")
        base = date(2026, 10, 14)
        assert fecha_limite(base) == date(2026, 11, 5)
        assert dias_restantes_hoy(base, hoy=date(2026, 11, 10)) == -3

    def test_cuadra_con_los_dias_para_cualquier_fecha(self):
        """La propiedad que no puede fallar: en la fecha del plazo quedan 0
        días; el día hábil anterior, 1; el día siguiente, menos de 0 o el fin
        de semana (que no consume)."""
        from app.services.vencimiento_dinamico import fecha_limite

        base = date(2026, 1, 1)
        for k in range(0, 365, 3):
            b = base + timedelta(days=k)
            limite = fecha_limite(b)
            assert limite > b
            assert limite.weekday() < 5, "el plazo termina en un día hábil"
            assert dias_restantes_hoy(b, hoy=limite) == 0, b
            assert dias_restantes_hoy(b, hoy=limite - timedelta(days=1)) >= 1, b
            # Pasado el plazo, a lo sumo 4 días después (puente con festivo), ya está vencida.
            assert dias_restantes_hoy(b, hoy=limite + timedelta(days=4)) < 0, b

    def test_acepta_fecha_con_hora_y_sin_fecha_no_inventa(self):
        from app.services.vencimiento_dinamico import fecha_limite

        assert fecha_limite(datetime(2026, 9, 1, 15, 30)) == date(2026, 9, 22)
        assert fecha_limite(None) is None
        assert fecha_limite("2026-09-01") is None, "un texto no es una fecha: no se adivina"

    def test_de_la_glosa_manda_la_recepcion_y_sin_ella_la_radicacion(self):
        from app.services.vencimiento_dinamico import fecha_limite_de

        con_las_dos = SimpleNamespace(
            fecha_recepcion=datetime(2026, 9, 1), fecha_radicacion_factura=datetime(2026, 8, 3)
        )
        solo_radicacion = SimpleNamespace(
            fecha_recepcion=None, fecha_radicacion_factura=datetime(2026, 9, 1)
        )
        sin_fechas = SimpleNamespace(fecha_recepcion=None, fecha_radicacion_factura=None)
        assert fecha_limite_de(con_las_dos) == date(2026, 9, 22)
        assert fecha_limite_de(solo_radicacion) == date(2026, 9, 22)
        assert fecha_limite_de(sin_fechas) is None
