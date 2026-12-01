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
centena; con el −15 % de COOSALUD, 21.900 × 0,85 = 18.615 → $18.600, otra vez a
la centena. Esa regla —centena, porcentaje y otra centena— la decidió Yesid el
05-10 con la base del PC de cartera a la vista: es la única que da exactos sus
valores reales (ver `test_liquidador_cirugias.test_reproduce_el_valor_real_pactado`).

LO QUE ENCONTRÓ LA REVISIÓN ADVERSARIAL (05-10-2026), y está probado abajo:
- el año salía de la primera hospitalización: con urgencias el 30-12-2025 y
  hospitalización el 02-01-2026 aplicaba la tabla 2026 a un servicio de 2025;
- un anexo con el porcentaje en cero (o distinto del de la malla) daba
  «SOAT MÁS 0 %» y el SOAT pleno como pactado;
- a los contratos «SOAT SMLV» (Dispensario, Positiva) les ponía la tabla UVB;
- aceptar cualquiera de los dos contratos de COOSALUD nombraba dos contratos
  en el mismo párrafo: se volvió a un solo contrato;
- la cifra se publicaba antes de revisar el contrato, y el dictamen directo
  la escribía;
- el liquidador y el escrito redondeaban distinto (ya es una sola cuenta), y
  menos de $ 100 no se reclama;
- la recomendación decía «defender íntegramente» lo que la cuenta daba a la
  entidad; la UVB y el porcentaje perdían decimales; el auditor dejaba de ver
  falso el «no hay tarifa pactada»; un código «(honorarios)» pasaba.

Las fechas: el 10-06-2026 solo rige el contrato contributivo de COOSALUD (el
subsidiado venció el 30-04-2026), que es el de la fila.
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
            (21_900, -15.0, 18_600),  # 18.615 → a la centena
            (21_900, -12.5, 19_200),  # 19.162,5 → a la centena
            (14_819_100, -5.0, 14_078_100),  # 14.078.145 → a la centena
            (21_900, 0.0, 21_900),
            (21_900, 10.0, 24_100),  # 24.090 → a la centena
            (1_000_000, -0.05, 999_500),  # el medio sube: 999.500 exacto
        ],
    )
    def test_a_la_centena(self, pleno, factor, esperado):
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
        assert "19290" in razon and "$21.900" in razon and "$18.600" in razon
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
    def test_lo_dice_la_primera_fecha_del_rips(self):
        from app.services.glosa_service import _anio_del_servicio

        anio, origen = _anio_del_servicio(date(2026, 9, 15), date(2026, 6, 10))
        assert anio == 2026 and "RIPS (10-06-2026)" in origen

    def test_la_fecha_del_formulario_no_lo_dice(self):
        from app.services.glosa_service import _anio_del_servicio

        anio, origen = _anio_del_servicio(date(2026, 1, 20), None)
        assert anio is None and "no consta que el servicio sea de 2026" in origen

    def test_una_atencion_que_empezo_en_diciembre_es_de_2025(self):
        from app.services.glosa_service import _anio_del_servicio

        assert _anio_del_servicio(date(2026, 1, 20), date(2025, 12, 30))[0] == 2025

    def test_una_radicacion_de_2025(self):
        from app.services.glosa_service import _anio_del_servicio

        assert _anio_del_servicio(date(2025, 11, 3), None)[0] == 2025

    def test_urgencias_en_diciembre_y_hospitalizacion_en_enero(self):
        """El caso de la revisión: el ingreso a hospitalización dice 2026, la
        atención empezó por urgencias en 2025 y ahí se tomó la creatinina."""
        from app.services.glosa_service import _anio_del_servicio
        from app.services.rips_fechas_atencion import fechas_de_datos

        rips = {
            "numFactura": "HUS1",
            "usuarios": [
                {
                    "tipoDocumentoIdentificacion": "CC",
                    "numDocumentoIdentificacion": "1",
                    "codSexo": "F",
                    "servicios": {
                        "urgencias": [
                            {
                                "fechaInicioAtencion": "2025-12-30 22:00",
                                "fechaEgreso": "2026-01-02 09:00",
                            }
                        ],
                        "hospitalizacion": [
                            {
                                "fechaInicioAtencion": "2026-01-02 09:00",
                                "fechaEgreso": "2026-01-08 10:00",
                            }
                        ],
                        "procedimientos": [
                            {
                                "codProcedimiento": "903895",
                                "fechaInicioAtencion": "2025-12-30 23:00",
                                "vrServicio": 21900,
                            }
                        ],
                    },
                }
            ],
        }
        fechas = fechas_de_datos(rips, "Rips_HUS1.json")
        assert fechas.fecha_ingreso == datetime(2026, 1, 2, 9, 0)
        assert fechas.primera_fecha == datetime(2025, 12, 30, 22, 0)
        assert _anio_del_servicio(date(2026, 2, 10), fechas.primera_fecha)[0] == 2025


class TestLaBaseComprobada:
    def test_2026_vuelve_lo_pactado(self):
        from app.services.glosa_service import _con_la_base_soat

        r = _con_la_base_soat(
            _evaluar(valor_facturado=21_900),
            2026,
            "el RIPS",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_del_servicio=date(2026, 6, 10),
        )
        assert r["valor_pactado_calc"] == 18_600.0
        assert r["base_soat_comprobada"]["pactado"] == 18_600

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

    return _con_la_base_soat(
        _evaluar(**kw),
        2026,
        "la primera fecha de atención del RIPS (10-06-2026)",
        eps="COOSALUD CONTRIBUTIVO",
        fecha_del_servicio=date(2026, 6, 10),
    )


class TestLaCuenta:
    def test_el_parrafo_muestra_cada_paso(self):
        from app.services.generador.tarifas import cuenta_de_tarifa

        cuenta = cuenta_de_tarifa(
            _comprobada(valor_objetado=3_285, valor_reconocido=15_330),
            "TA0201",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 6, 10),
        )
        texto = cuenta.parrafo
        assert f"SE PACTÓ EN EL CONTRATO {CONTRATO}" in texto
        assert "COMO SOAT MENOS 15 %" in texto
        assert "CORRESPONDE AL CÓDIGO SOAT 19290, DE 1,81 UVB" in texto
        assert "AJUSTADO A LA CENTENA MÁS PRÓXIMA" in texto
        assert "$ 21.900" in texto and "$ 18.600" in texto
        assert "TAMBIÉN A LA CENTENA" in texto
        assert "LA ENTIDAD RECONOCIÓ $ 15.330, $ 3.270 POR DEBAJO DE LO PACTADO." in texto

    def test_si_favorece_a_la_entidad_decide_el_auditor(self):
        """Se facturó SOAT pleno ($21.900) y el contrato pacta −15 % ($18.600)."""
        from app.services.generador.tarifas import cuenta_de_tarifa

        cuenta = cuenta_de_tarifa(
            _comprobada(valor_facturado=21_900, valor_objetado=3_285),
            "TA0201",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 6, 10),
        )
        assert cuenta.decide_el_auditor and cuenta.parrafo == ""
        assert "favorece a la entidad" in cuenta.aviso

    def test_sin_la_base_comprobada_no_hay_cuenta(self):
        from app.services.generador.tarifas import cuenta_de_tarifa

        assert (
            cuenta_de_tarifa(
                _evaluar(valor_objetado=3_285, valor_reconocido=15_330),
                "TA0201",
                eps="COOSALUD CONTRIBUTIVO",
                fecha_servicio=date(2026, 6, 10),
            )
            is None
        )

    def test_con_una_fila_de_otro_contrato_no_hay_cifra_ni_cuenta(self):
        """Antes la cifra se publicaba con solo el año, y el dictamen directo la
        escribía aunque la fila no fuera del contrato (revisión)."""
        from app.services.generador.tarifas import cuenta_de_tarifa

        info = _comprobada(
            fila=_fila(contrato_numero="02-01-06-00077-2017"),  # el de NUEVA EPS
            valor_objetado=3_285,
            valor_reconocido=15_330,
        )
        assert info["valor_pactado_calc"] == 0 and "base_soat_comprobada" not in info
        assert "no es del contrato de la malla" in info["base_soat_motivo"]
        assert (
            cuenta_de_tarifa(
                info, "TA0201", eps="COOSALUD CONTRIBUTIVO", fecha_servicio=date(2026, 6, 10)
            )
            is None
        )

    def test_coincide_exactamente_sigue_solo_con_valor_fijo(self):
        from app.services.generador.tarifas import tarifa_pactada_comprobada

        assert not tarifa_pactada_comprobada(
            _comprobada(valor_facturado=18_615),
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 6, 10),
        )


class TestElRecuadro:
    def test_con_la_cuenta(self):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat

        aviso = aviso_de_la_cuenta_soat(
            _comprobada(valor_objetado=3_285),
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 6, 10),
        )
        assert "Código SOAT 19290" in aviso
        assert "NO va en el escrito" not in aviso
        assert "1,81 UVB × $ 12.110 = $ 21.900" in aviso
        assert "$ 18.600" in aviso and "RIPS (10-06-2026)" in aviso

    def test_si_la_fila_no_es_del_contrato_que_regia_lo_dice(self):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat

        info = _comprobada(fila=_fila(contrato_numero="02-01-06-00077-2017"), valor_objetado=3_285)
        aviso = aviso_de_la_cuenta_soat(
            info, eps="COOSALUD CONTRIBUTIVO", fecha_servicio=date(2026, 6, 10)
        )
        assert "el motor no hizo la cuenta: la fila del anexo no es del contrato" in aviso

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


class TestLaUreterografia877831:
    """28-10-2026, decisión de Yesid («Quitárselo al 877831 (Recomendado)», registro del
    auditor P-123). El recuadro de un contrato «SOAT −X %» del 877831 decía «el CUPS no
    tiene un solo código SOAT con tarifa directa en la Circular 047. Hágala a mano antes de
    radicar»: no es la razón (sí tiene uno, el 21403, y el auditor lo descartó) y «hágala a
    mano» invita a liquidarlo con ese código. La razón sale del dato
    `EQUIVALENCIAS_SOAT_DESCARTADAS`, no de una red."""

    def _aviso(self, cups: str, anio):
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat
        from app.services.glosa_service import _con_la_base_soat
        from app.services.tarifa_lookup_service import evaluar_glosa_tarifa

        fila = _fila(
            codigo_cups=cups,
            descripcion="URETEROGRAFIA RETROGRADA A TRAVES DE CATETER O URETEROSTOMIA",
        )
        info = evaluar_glosa_tarifa(_db(fila), "COOSALUD", cups, valor_objetado=180_000)
        info = _con_la_base_soat(
            info,
            anio,
            "la primera fecha del RIPS (10-06-2026)",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_del_servicio=date(2026, 6, 10),
        )
        return info, aviso_de_la_cuenta_soat(
            info, eps="COOSALUD CONTRIBUTIVO", fecha_servicio=date(2026, 6, 10)
        )

    @pytest.mark.parametrize("anio", [2026, 2025, None])
    def test_dice_que_el_auditor_descarto_el_21403(self, anio):
        from app.services.tarifas_oficiales import equivalencia_soat_descartada

        info, aviso = self._aviso("877831", anio)
        assert info.get("soat_2026") is None and not info.get("base_soat_comprobada")
        assert info["base_soat_motivo"] == equivalencia_soat_descartada("877831", "21403")
        # −15 %, el de la malla de COOSALUD para ese contrato (si no, no hay cuenta).
        assert aviso.startswith(f"El contrato {CONTRATO} pacta SOAT menos 15 %"), aviso
        assert "no tiene un solo código SOAT" not in aviso, aviso
        assert "Hágala a mano" not in aviso and "a mano" not in aviso, aviso
        assert "21403" in aviso and "28-10-2026" in aviso and "auditor" in aviso, aviso
        assert "no se liquida con el 21403" in aviso, aviso
        assert "hasta que se sepa el código SOAT de este CUPS" in aviso, aviso
        assert "$" not in aviso, aviso

    def test_el_cuadro_de_la_tarifa_tampoco_manda_a_hacerla_a_mano(self):
        """Verificación del cierre, 28-10: en «Analizar», el cuadro de la tarifa (encima del
        dictamen) decía «la cuenta se hace a mano» y «el SOAT base hay que buscarlo a mano»,
        en contra del recuadro de abajo y de la decisión P-123."""
        from app.services.tarifa_lookup_service import evaluar_glosa_tarifa
        from app.utils.parsers_glosa import _generar_banner_tarifa_html

        fila = _fila(codigo_cups="877831", descripcion="URETEROGRAFIA RETROGRADA")
        info = evaluar_glosa_tarifa(_db(fila), "COOSALUD", "877831", valor_objetado=180_000)
        razon = info["recomendacion"]["razon"]
        assert "a mano" not in razon and "21403" in razon and "28-10-2026" in razon, razon
        cuadro = _generar_banner_tarifa_html(info)
        assert "a mano" not in cuadro, cuadro
        assert "descartó la equivalencia" in cuadro, cuadro

    def test_una_fila_sin_cups_tambien_dice_la_razon(self):
        """La fila del anexo sin CUPS se halla por el código interno del hospital: la razón
        sale del CUPS que se consultó, no del de la fila (verificación del cierre, 28-10)."""
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat
        from app.services.glosa_service import _con_la_base_soat
        from app.services.tarifa_lookup_service import evaluar_glosa_tarifa

        fila = _fila(codigo_cups=None, codigo_ips="877831-H", descripcion="URETEROGRAFIA")
        info = evaluar_glosa_tarifa(_db(fila), "COOSALUD", "877831", valor_objetado=180_000)
        info = _con_la_base_soat(
            info,
            2026,
            "la fecha del servicio",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_del_servicio=date(2026, 6, 10),
        )
        aviso = aviso_de_la_cuenta_soat(
            info, eps="COOSALUD CONTRIBUTIVO", fecha_servicio=date(2026, 6, 10)
        )
        assert "a mano" not in aviso and "no se liquida con el 21403" in aviso, aviso

    def test_el_877871_sigue_con_su_cuenta(self):
        """La uretrografía 877871 conserva el 21403: 15,90 × $12.110 = $192.549 →
        $192.500; con −15 %: $192.500 × 85 % = $163.625 → $163.600."""
        info, aviso = self._aviso("877871", 2026)
        assert info["base_soat_comprobada"]["codigo_soat"] == "21403"
        assert info["base_soat_comprobada"]["pactado"] == 163_600
        assert "Código SOAT 21403" in aviso and "$ 163.600" in aviso, aviso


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

    await b._motor(
        monkeypatch, "COOSALUD CONTRIBUTIVO", GLOSA_TA, ESCRITO_TA
    )  # deja puestos los reemplazos
    rips = (
        SimpleNamespace(fecha_ingreso=ingreso_rips, primera_fecha=ingreso_rips)
        if ingreso_rips
        else None
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    data = GlosaInput(
        eps="COOSALUD CONTRIBUTIVO",
        etapa="INICIAL",
        tabla_excel=GLOSA_TA,
        valor_aceptado="0",
        numero_factura="HUS9903101000",
        fecha_radicacion=date(2026, 6, 20),
    )
    info = _evaluar(valor_objetado=3_285, valor_reconocido=15_330)
    r = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, info_tarifa=info)
    return r.dictamen or ""


@pytest.mark.asyncio
async def test_con_el_rips_de_2026_la_cuenta_va_en_el_escrito(monkeypatch):
    dictamen = await _motor_soat(monkeypatch, datetime(2026, 6, 10))
    assert "COMO SOAT MENOS 15 %" in dictamen
    assert "$ 18.600" in dictamen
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
    """Los dos de COOSALUD rigen a la vez (desde la malla del 18-11-2026, todo
    2026), y sin el régimen en el nombre la malla escoge el subsidiado. Aceptar
    cualquiera de los dos nombraba dos contratos en el mismo párrafo (revisión):
    sin saber el régimen del paciente no se escoge, y no hay cuenta. Con
    «COOSALUD CONTRIBUTIVO» rige el contributivo, y la cuenta sale."""

    def test_la_malla_escoge_uno(self):
        from app.services.malla_contractual import vigente

        assert vigente("COOSALUD", date(2026, 3, 10)).numero == "68001S00060339-24"

    def test_mientras_rigen_los_dos_no_hay_cuenta(self):
        from app.services.glosa_service import _con_la_base_soat

        info = _con_la_base_soat(
            _evaluar(valor_objetado=3_285),
            2026,
            "el RIPS",
            eps="COOSALUD",
            fecha_del_servicio=date(2026, 3, 10),
        )
        assert info["valor_pactado_calc"] == 0
        assert "no es del contrato de la malla" in info["base_soat_motivo"]

    def test_cuando_rige_uno_solo_si(self):
        assert _comprobada(valor_objetado=3_285)["valor_pactado_calc"] == 18_600.0


# ═══════════════════════════════════════════════════════════════════════
#  7 · Lo demás que encontró la revisión adversarial
# ═══════════════════════════════════════════════════════════════════════


def _revisada(entidad, fecha, **fila):
    from app.services.glosa_service import _con_la_base_soat

    return _con_la_base_soat(
        _evaluar(fila=_fila(**fila), valor_objetado=3_285),
        2026,
        "el RIPS",
        eps=entidad,
        fecha_del_servicio=fecha,
    )


class TestElContratoAntesDeLaCifra:
    def test_el_porcentaje_en_cero(self):
        """«–5 %» con guion largo se lee como 0: salía «SOAT MÁS 0 %»."""
        info = _revisada(
            "FAMISANAR",
            date(2026, 5, 10),
            eps="FAMISANAR",
            contrato_numero="S-13-1-03-1-04958",
            factor_ajuste=0.0,
            modalidad="SOAT UVB VIGENTE",
            vigencia_desde=datetime(2026, 4, 15),
            vigencia_hasta=datetime(2027, 4, 14),
        )
        assert info["valor_pactado_calc"] == 0
        assert "porcentaje del contrato en cero" in info["base_soat_motivo"]
        from app.services.generador.tarifas import aviso_de_la_cuenta_soat
        from app.services.glosa_service import _hay_contrato_verificado

        assert "SOAT más 0" not in aviso_de_la_cuenta_soat(info)
        assert _hay_contrato_verificado(info), "el contrato existe aunque el % se haya leído mal"

    def test_un_porcentaje_distinto_del_de_la_malla(self):
        info = _revisada(
            "COOSALUD CONTRIBUTIVO", date(2026, 6, 10), factor_ajuste=-10.0, modalidad="SOAT -10%"
        )
        assert info["valor_pactado_calc"] == 0
        assert "el anexo dice SOAT −10 % y la malla dice SOAT −15 %" in info["base_soat_motivo"]

    def test_un_soat_smlv_no_es_la_tabla_uvb(self):
        info = _revisada(
            "DISPENSARIO MEDICO",
            date(2026, 3, 10),
            eps="DISPENSARIO MEDICO",
            contrato_numero="440-DIGSA/DMBUG-2025",
            factor_ajuste=-20.0,
            modalidad="SOAT SMLV -20%",
            vigencia_desde=datetime(2025, 12, 30),
            vigencia_hasta=datetime(2026, 7, 30),
        )
        assert info["valor_pactado_calc"] == 0
        assert "salarios mínimos" in info["base_soat_motivo"]


class TestLoDemas:
    def test_una_diferencia_de_redondeo_no_se_reclama(self):
        """La entidad redondea de otra manera ($18.550) y lo pactado es $18.600:
        no se reclaman $50."""
        from app.services.generador.tarifas import cuenta_de_tarifa

        cuenta = cuenta_de_tarifa(
            _comprobada(valor_objetado=3_350, valor_reconocido=18_550),
            "TA0201",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 6, 10),
        )
        assert "POR DEBAJO DE LO PACTADO" not in cuenta.parrafo
        assert cuenta.decide_el_auditor

    def test_la_recomendacion_no_defiende_lo_que_la_cuenta_da_a_la_entidad(self):
        rec = _evaluar(valor_facturado=21_900, valor_objetado=3_285, valor_reconocido=18_615)[
            "recomendacion"
        ]
        assert rec["accion"] == "REVISAR"
        assert "$3.300" in rec["razon"] and "favorece a la entidad" in rec["razon"]

    def test_el_porcentaje_con_sus_decimales(self):
        razon = _evaluar(
            fila=_fila(factor_ajuste=-12.5, modalidad="SOAT -12,5%"), valor_objetado=3_285
        )["recomendacion"]["razon"]
        assert "−12,5 %" in razon and "$19.200" in razon

    @pytest.mark.parametrize(
        "uvb,texto",
        [(1.81, "1,81"), (0.791, "0,791"), (0.567, "0,567"), (13.6, "13,60"), (13.0, "13")],
    )
    def test_la_uvb_como_la_dice_la_circular(self, uvb, texto):
        from app.services.generador.tarifas import _uvb

        assert _uvb(uvb) == texto

    def test_el_auditor_ve_falso_el_no_hay_tarifa_pactada(self):
        from app.services.auditor_glosa import auditar

        r = auditar(
            "TA0201 - NO HAY TARIFA PACTADA PARA EL SERVICIO - CUPS 903895 - Valor objetado: $ 3.285",
            tiene_contrato=True,
            valor_pactado=0.0,
            pacto_sin_cifra="SOAT menos 15 %",
            cups="903895",
        )
        [hallazgo] = [h for h in r["hallazgos"] if h["id"] == "afirmacion_sin_tarifa_falsa"]
        assert "SOAT menos 15 %" in hallazgo["realidad_sistema"]

    def test_un_codigo_que_es_solo_honorarios_no_es_la_tarifa(self):
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        assert base_soat_2026_de_un_cups("912010") is None
