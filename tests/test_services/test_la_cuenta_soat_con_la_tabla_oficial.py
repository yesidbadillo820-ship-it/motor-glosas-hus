"""La cuenta de los contratos «SOAT menos X %» con la tabla SOAT 2026 (05-10-2026).

Yesid, el 05-10: «la tabla SOAT por código ya se la he enviado mil veces y aún
lo sigue pidiendo». Tenía razón. La Circular 047 (1.507 códigos, UVB 2026 de
$12.110) y la equivalencia CUPS→SOAT (10.024 CUPS) están en el repositorio desde
el 11-09-2026. El defecto era del motor: en los contratos «SOAT menos X %»,
`evaluar_glosa_tarifa` sacaba la base SOAT de lo mismo que se facturó, así que
lo pactado salía igual a lo facturado y todo «cuadraba» en el panel, en el
prompt y en el texto fijo.

Aprobado por Yesid el 05-10 («en el escrito y en el panel»):

- La base sale de la tabla: UVB del código SOAT × $12.110, a la centena, y
  sobre eso el porcentaje del contrato.
- Solo si el CUPS tiene UN código SOAT con tarifa directa en la Circular 047,
  y solo si el servicio es de 2026: la tabla cargada es la de 2026. La fecha
  del formulario es la de radicación o la de recepción, posteriores al
  servicio; el año lo dice la fecha de ingreso del RIPS.
- Si no se cumple, no hay cuenta, y el recuadro dice por qué.
- Si la cuenta favorece a la entidad, REVISAR: decide el auditor.
- «COINCIDE EXACTAMENTE» sigue solo con valor fijo (decisión del 01-10).

Las cifras salen de la tabla, no de la cabeza: CUPS 903895 (creatinina en
suero) → código SOAT 19290, 1,81 UVB → 1,81 × 12.110 = 21.919,1 → $21.900 a la
centena; con el −15 % de COOSALUD, 21.900 × 0,85 = $18.615.
"""

from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

CONTRATO = "68001C00060340-24"  # COOSALUD contributivo: 2024-05-01 → 2027-04-30
SOAT_19290 = {
    "codigo_soat": "19290",
    "descripcion": "Creatinina en suero, orina u otros",
    "uvb": 1.81,
    "valor_pleno": 21900,
    "anio": 2026,
    "fuente": "Circular Externa 047 de 2025 del Ministerio de Salud",
}


def _fila(**kw):
    datos = {
        "id": 7,
        "eps": "COOSALUD",
        "codigo_cups": "903895",
        "codigo_ips": None,
        "descripcion": "CREATININA EN SUERO",
        "contrato_numero": CONTRATO,
        "valor_pactado": 0.0,
        "tipo_tarifa": "SOAT_PORCENTAJE",
        "factor_ajuste": -15.0,
        "modalidad": "SOAT -15%",
        "fuente_archivo": "coosalud_anexo.xlsx",
        "vigencia_desde": datetime(2024, 5, 1),
        "vigencia_hasta": datetime(2027, 4, 30),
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
    db.query.return_value = q
    return db


def _evaluar(**kw):
    from app.services.tarifa_lookup_service import evaluar_glosa_tarifa

    fila = kw.pop("fila", None) or _fila()
    return evaluar_glosa_tarifa(_db(fila), "COOSALUD", "903895", **kw)


# ═══════════════════════════════════════════════════════════════════════
#  1 · La tabla: solo lo que se puede afirmar
# ═══════════════════════════════════════════════════════════════════════


class TestLaCuentaExacta:
    @pytest.mark.parametrize(
        "pleno,factor,esperado",
        [
            (21_900, -15.0, 18_615),
            (21_900, -12.5, 19_163),  # 19.162,5: el medio sube, como en el resto del motor
            (14_819_100, -5.0, 14_078_145),
            (21_900, 0.0, 21_900),
            (21_900, 10.0, 24_090),
        ],
    )
    def test_al_peso(self, pleno, factor, esperado):
        from app.services.tarifas_oficiales import pactado_soat

        assert pactado_soat(pleno, factor) == esperado


class TestLaTabla:
    def test_la_creatinina(self):
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        base = base_soat_2026_de_un_cups("903895")
        assert (base["codigo_soat"], base["uvb"], base["valor_pleno"]) == ("19290", 1.81, 21900)
        assert "047" in base["fuente"]

    @pytest.mark.parametrize(
        "cups",
        [
            "890302",  # cuatro códigos SOAT: escoger uno sería adivinar
            "861801",  # sin código SOAT en la equivalencia
            "048101",  # se paga por grupo quirúrgico, con cinco componentes
            "999999",  # no está en la equivalencia
            "",
        ],
    )
    def test_lo_que_no_se_puede_afirmar(self, cups):
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        assert base_soat_2026_de_un_cups(cups) is None


# ═══════════════════════════════════════════════════════════════════════
#  2 · La base ya no sale de lo facturado
# ═══════════════════════════════════════════════════════════════════════


class TestYaNoSaleDeLoFacturado:
    def test_lo_pactado_queda_sin_dato(self):
        """Antes: facturado $21.900 → «pactado» $21.900, y todo cuadraba."""
        r = _evaluar(valor_facturado=21_900, valor_objetado=3_285)
        assert r["valor_pactado_calc"] == 0
        assert r["soat_2026"]["codigo_soat"] == "19290"

    def test_la_recomendacion_dice_la_tabla_y_su_condicion(self):
        razon = _evaluar(valor_facturado=21_900, valor_objetado=3_285)["recomendacion"]["razon"]
        assert "19290" in razon and "$21.900" in razon and "$18.615" in razon
        assert "si el servicio es de 2026" in razon
        assert "no está cargado" not in razon

    def test_sin_tabla_para_el_cups_lo_dice(self):
        fila = _fila(codigo_cups="890302", descripcion="CONSULTA DE CONTROL")
        r = _evaluar(fila=fila, valor_objetado=3_285)
        assert r["soat_2026"] is None and r["valor_pactado_calc"] == 0
        assert "un solo código SOAT" in r["recomendacion"]["razon"]

    def test_con_la_base_dada_sigue_igual(self):
        r = _evaluar(valor_facturado=95_000, valor_soat_base=100_000)
        assert r["valor_pactado_calc"] == 85_000.0
        assert r["soat_2026"] is None

    def test_el_recuadro_ya_no_dice_que_no_esta_cargado(self):
        from app.utils.parsers_glosa import _generar_banner_tarifa_html

        html = _generar_banner_tarifa_html(_evaluar(valor_facturado=21_900, valor_objetado=3_285))
        assert "no cargado" not in html
        assert "19290" in html and "si el servicio es de 2026" in html


# ═══════════════════════════════════════════════════════════════════════
#  3 · El año del servicio
# ═══════════════════════════════════════════════════════════════════════


class TestElAnioDelServicio:
    def test_lo_dice_el_ingreso_del_rips(self):
        from app.services.glosa_service import _anio_del_servicio

        anio, origen = _anio_del_servicio(date(2026, 9, 15), None, date(2026, 3, 10))
        assert anio == 2026 and "RIPS (10-03-2026)" in origen

    def test_la_fecha_del_formulario_no_lo_dice(self):
        from app.services.glosa_service import _anio_del_servicio

        anio, origen = _anio_del_servicio(date(2026, 1, 20), None, None)
        assert anio is None and "no consta que el servicio sea de 2026" in origen

    def test_un_ingreso_de_diciembre_es_de_2025(self):
        from app.services.glosa_service import _anio_del_servicio

        assert _anio_del_servicio(date(2026, 1, 20), None, date(2025, 12, 28))[0] == 2025

    def test_una_radicacion_de_2025(self):
        from app.services.glosa_service import _anio_del_servicio

        assert _anio_del_servicio(date(2025, 11, 3), None, None)[0] == 2025


class TestLaBaseComprobada:
    def test_2026_vuelve_lo_pactado(self):
        from app.services.glosa_service import _con_la_base_soat

        r = _con_la_base_soat(_evaluar(valor_facturado=21_900), 2026, "el RIPS")
        assert r["valor_pactado_calc"] == 18_615.0
        assert r["base_soat_comprobada"]["pactado"] == 18_615

    def test_2025_no(self):
        from app.services.glosa_service import _con_la_base_soat

        r = _con_la_base_soat(
            _evaluar(valor_facturado=21_900), 2025, "la fecha de ingreso del RIPS (28-12-2025)"
        )
        assert r["valor_pactado_calc"] == 0
        assert r["base_soat_motivo"].startswith("el servicio no es de 2026")
        assert "28-12-2025" in r["base_soat_motivo"]

    def test_la_de_valor_fijo_no_se_toca(self):
        from app.services.glosa_service import _con_la_base_soat

        info = _evaluar(fila=_fila(tipo_tarifa="VALOR_FIJO", valor_pactado=17_000, factor_ajuste=0))
        assert _con_la_base_soat(info, 2026, "x") is info


# ═══════════════════════════════════════════════════════════════════════
#  4 · La cuenta en el escrito y el recuadro del auditor
# ═══════════════════════════════════════════════════════════════════════


def _comprobada(**kw):
    from app.services.glosa_service import _con_la_base_soat

    return _con_la_base_soat(_evaluar(**kw), 2026, "la fecha de ingreso del RIPS (10-03-2026)")


class TestLaCuenta:
    def test_el_parrafo_muestra_cada_paso(self):
        from app.services.generador.tarifas import cuenta_de_tarifa

        cuenta = cuenta_de_tarifa(
            _comprobada(valor_objetado=3_285, valor_reconocido=15_330),
            "TA0201",
            eps="COOSALUD",
            fecha_servicio=date(2026, 3, 10),
        )
        texto = cuenta.parrafo
        assert f"SE PACTÓ EN EL CONTRATO {CONTRATO}" in texto
        assert "COMO SOAT MENOS 15 %" in texto
        assert "CORRESPONDE AL CÓDIGO SOAT 19290, DE 1,81 UVB" in texto
        assert "AJUSTADO A LA CENTENA MÁS PRÓXIMA" in texto
        assert "$ 21.900" in texto and "$ 18.615" in texto
        assert "LA ENTIDAD RECONOCIÓ $ 15.330, $ 3.285 POR DEBAJO DE LO PACTADO." in texto

    def test_si_favorece_a_la_entidad_decide_el_auditor(self):
        """Se facturó SOAT pleno ($21.900) y el contrato pacta −15 % ($18.615)."""
        from app.services.generador.tarifas import cuenta_de_tarifa

        cuenta = cuenta_de_tarifa(
            _comprobada(valor_facturado=21_900, valor_objetado=3_285),
            "TA0201",
            eps="COOSALUD",
            fecha_servicio=date(2026, 3, 10),
        )
        assert cuenta.decide_el_auditor and cuenta.parrafo == ""
        assert "favorece a la entidad" in cuenta.aviso

    def test_sin_la_base_comprobada_no_hay_cuenta(self):
        from app.services.generador.tarifas import cuenta_de_tarifa

        assert (
            cuenta_de_tarifa(
                _evaluar(valor_objetado=3_285, valor_reconocido=15_330),
                "TA0201",
                eps="COOSALUD",
                fecha_servicio=date(2026, 3, 10),
            )
            is None
        )

    def test_con_un_contrato_que_no_regia_no_hay_cuenta(self):
        from app.services.generador.tarifas import cuenta_de_tarifa

        assert (
            cuenta_de_tarifa(
                _comprobada(valor_objetado=3_285, valor_reconocido=15_330),
                "TA0201",
                eps="COOSALUD",
                fecha_servicio=date(2023, 3, 10),
            )
            is None
        )

    def test_coincide_exactamente_sigue_solo_con_valor_fijo(self):
        from app.services.generador.tarifas import tarifa_pactada_comprobada

        assert not tarifa_pactada_comprobada(
            _comprobada(valor_facturado=18_615), eps="COOSALUD", fecha_servicio=date(2026, 3, 10)
        )


class TestElRecuadro:
    def test_con_la_cuenta(self):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat

        aviso = aviso_de_la_cuenta_soat(
            _comprobada(valor_objetado=3_285), eps="COOSALUD", fecha_servicio=date(2026, 3, 10)
        )
        assert "Código SOAT 19290" in aviso
        assert "NO va en el escrito" not in aviso
        assert "1,81 UVB × $ 12.110 = $ 21.900" in aviso
        assert "$ 18.615" in aviso and "RIPS (10-03-2026)" in aviso

    def test_si_la_fila_no_es_del_contrato_que_regia_lo_dice(self):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat

        aviso = aviso_de_la_cuenta_soat(
            _comprobada(valor_objetado=3_285), eps="COOSALUD", fecha_servicio=date(2023, 3, 10)
        )
        assert "Esta cuenta NO va en el escrito" in aviso

    def test_sin_la_cuenta_dice_por_que(self):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat
        from app.services.glosa_service import _con_la_base_soat

        info = _con_la_base_soat(
            _evaluar(valor_objetado=3_285), None, "no consta que el servicio sea de 2026"
        )
        aviso = aviso_de_la_cuenta_soat(info)
        assert "el motor no hizo la cuenta: no consta que el servicio sea de 2026" in aviso

    def test_en_una_de_valor_fijo_no_sale(self):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat

        info = _evaluar(fila=_fila(tipo_tarifa="VALOR_FIJO", valor_pactado=17_000, factor_ajuste=0))
        assert aviso_de_la_cuenta_soat(info) == ""


class TestElContratoSigueVerificado:
    def test_una_fila_soat_es_contrato_aunque_lo_pactado_este_en_cero(self):
        """Las plantillas que niegan el contrato se siguen apartando."""
        from app.services.glosa_service import _hay_contrato_verificado

        assert _hay_contrato_verificado(_evaluar(valor_objetado=3_285))


# ═══════════════════════════════════════════════════════════════════════
#  5 · El motor completo
# ═══════════════════════════════════════════════════════════════════════

GLOSA_TA = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS "
    "903895 - CREATININA EN SUERO - Valor objetado: $ 3.285 - Valor reconocido: $ 15.330"
)
ESCRITO_TA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE TARIFAS, INTERPUESTA POR "
    "COOSALUD, RESPECTO DE LA CREATININA EN SUERO OBJETADA POR $ 3.285. LA TARIFA FACTURADA "
    "CORRESPONDE A LA PACTADA EN EL CONTRATO. EN ESE ORDEN DE IDEAS, SE SOLICITA "
    "RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA TA0201 Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR "
    "FACTURADO."
)


async def _motor_soat(monkeypatch, ingreso_rips):
    import app.services.glosa_service as gs
    from app.models.schemas import GlosaInput
    from tests.test_services import test_lo_que_mostro_la_bateria_del_05_10 as b

    await b._motor(monkeypatch, "COOSALUD", GLOSA_TA, ESCRITO_TA)  # deja puestos los reemplazos
    rips = SimpleNamespace(fecha_ingreso=ingreso_rips) if ingreso_rips else None
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    data = GlosaInput(
        eps="COOSALUD",
        etapa="INICIAL",
        tabla_excel=GLOSA_TA,
        valor_aceptado="0",
        numero_factura="HUS9903101000",
        fecha_radicacion=date(2026, 3, 20),
    )
    info = _evaluar(valor_objetado=3_285, valor_reconocido=15_330)
    r = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, info_tarifa=info)
    return r.dictamen or ""


@pytest.mark.asyncio
async def test_con_el_rips_de_2026_la_cuenta_va_en_el_escrito(monkeypatch):
    dictamen = await _motor_soat(monkeypatch, datetime(2026, 3, 10))
    assert "COMO SOAT MENOS 15 %" in dictamen
    assert "$ 18.615" in dictamen
    assert "ⓘ LA CUENTA SOAT DEL MOTOR" in dictamen


@pytest.mark.asyncio
async def test_sin_el_rips_no_hay_cuenta_y_lo_dice(monkeypatch):
    dictamen = await _motor_soat(monkeypatch, None)
    assert "COMO SOAT MENOS 15 %" not in dictamen
    assert "el motor no hizo la cuenta" in dictamen
    assert "no consta que el servicio sea de 2026" in dictamen


# ═══════════════════════════════════════════════════════════════════════
#  6 · Dos contratos del mismo pagador a la vez (lo destapó esta prueba)
# ═══════════════════════════════════════════════════════════════════════


class TestDosContratosALaVez:
    """El 10-03-2026 regían los dos de COOSALUD, y la malla escoge el
    subsidiado: una fila del contributivo nunca tenía cuenta, ni la de valor
    fijo del #850."""

    def test_la_malla_escoge_uno(self):
        from app.services.malla_contractual import vigente

        assert vigente("COOSALUD", date(2026, 3, 10)).numero == "68001S00060339-24"

    def test_una_fila_del_contributivo_vale(self):
        from app.services.generador.tarifas import tarifa_pactada_comprobada

        info = _evaluar(
            fila=_fila(
                tipo_tarifa="VALOR_FIJO",
                valor_pactado=17_000,
                factor_ajuste=0,
                modalidad="VALOR FIJO",
            )
        )
        assert tarifa_pactada_comprobada(info, eps="COOSALUD", fecha_servicio=date(2026, 3, 10))

    def test_un_contrato_que_no_es_del_pagador_no(self):
        from app.services.generador.tarifas import tarifa_pactada_comprobada

        info = _evaluar(
            fila=_fila(
                tipo_tarifa="VALOR_FIJO",
                valor_pactado=17_000,
                factor_ajuste=0,
                contrato_numero="02-01-06-00077-2017",  # el de NUEVA EPS
                modalidad="VALOR FIJO",
            )
        )
        assert not tarifa_pactada_comprobada(info, eps="COOSALUD", fecha_servicio=date(2026, 3, 10))
