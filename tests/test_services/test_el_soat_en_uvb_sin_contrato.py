"""Con la entidad sin contrato, el aviso del SOAT en UVB: la norma, la cuenta, y decide el gestor.

24-11-2026 — decisión de Yesid, con la conciliación de UISALUD (factura
HUS0000550157, con la que no hay contrato). UISALUD reconoció el SOAT 2026 en UVB
y la respuesta del motor defendió lo facturado como «SOAT PLENO» de la Circular
047. A la pregunta escogió «Avisar y que decida el gestor (Recomendado)»: «El
motor deja de defender lo facturado como "SOAT pleno de la Circular 047". El
papel trae un aviso con la norma y la cuenta, y el gestor decide si acepta antes
de radicar.»

Lo que se probó:

1. La cuenta (`soat_sin_contrato.la_cuenta`) con las cifras reales de UISALUD:
   cada servicio de la glosa con su código SOAT, sus UVB y lo que la entidad
   escribe («VR FACTURADO… VR A RECONOCER…»). No sale cuando no se puede hacer
   sin adivinar: un código sin SOAT (la troponina I), sin la fecha, sin las
   cifras de ese servicio, o si lo facturado no pasa el SOAT.
2. El aviso dice la norma (Decreto 887 de 2001, art. 1), la cuenta y lo que se
   decide, y es un dato del gestor, no un defecto del texto.
3. En el motor completo, con la IA simulada: el escrito que defiende lo facturado
   con el SOAT pide un segundo intento, y el aviso sale aunque la IA corrija.
"""

from __future__ import annotations

import re

import pytest

from app.services import soat_sin_contrato as sc
from tests.test_services.test_no_se_inventa_contrato_sin_contrato import (
    ESCRITO_LIMPIO,
    SO_UISALUD,
    _analizar,
)

# La observación de la glosa inicial 191706 de UISALUD (SO4201), tal cual, con
# varios servicios separados por « / ».
VARIOS = (
    "(SO4201) MVC SOAT UVB: 895101 EKG DE RITMO O DE SUPERFICIE SOD CT 1 VR FACTURADO $95.700 "
    "VR A RECONOCER $75.000 VR GLOSA $20.700 / 5DSA01 DERECHOS DE SALA DE OBSERVACIÓN EN "
    "URGENCIAS COMPLEJIDAD ALTA CT 1 VR FACTURADO $210.100 VR A RECONOCER $164.500 VR GLOSA "
    "$45.600 / 903437 TROPONINA I CUANTITATIVA CT 1 VR FACTURADO $149.300 VR A RECONOCER "
    "$117.100 VR GLOSA $32.200 / 903818 COLESTEROL TOTALCT 1 VR FACTURADO $59.500 VR A "
    "RECONOCER $46.500 VR GLOSA $13.000"
)


# ═══════════════════════════════════════════════════════════════════════
#  1 · La cuenta
# ═══════════════════════════════════════════════════════════════════════


class TestLaCuenta:
    def test_la_consulta_de_urgencias(self):
        c = sc.la_cuenta("890701", 2026, SO_UISALUD)
        assert (c["codigo_soat"], c["uvb"], c["valor_pleno"]) == ("39145", 7.44, 90100)
        assert (c["facturado"], c["reconoce"], c["diferencia"]) == (114900, 90000, 24800)

    @pytest.mark.parametrize(
        "cups, soat, pleno, reconoce, diferencia",
        [
            ("895101", "25102", 75000, 75000, 20700),
            ("5DSA01", "38935", 164500, 164500, 45600),
            ("903818", "19242", 46600, 46500, 12900),
        ],
    )
    def test_cada_servicio_con_sus_cifras(self, cups, soat, pleno, reconoce, diferencia):
        c = sc.la_cuenta(cups, 2026, VARIOS)
        assert (c["codigo_soat"], c["valor_pleno"]) == (soat, pleno)
        assert (c["reconoce"], c["diferencia"]) == (reconoce, diferencia)

    def test_la_troponina_i_no_tiene_soat(self):
        """El SOAT solo trae la troponina T: no se adivina (art. 87 del Decreto 2423)."""
        assert sc.la_cuenta("903437", 2026, VARIOS) is None

    def test_sin_la_fecha_del_servicio(self):
        assert sc.la_cuenta("890701", None, SO_UISALUD) is None

    def test_si_la_glosa_no_habla_del_soat(self):
        sin_soat = SO_UISALUD.replace("SOAT EXPRESADAS EN UVB", "INSTITUCIONALES").replace(
            "CIRCULAR 047 DE 2025", "RESOLUCIÓN"
        )
        assert sc.la_cuenta("890701", 2026, sin_soat) is None

    def test_sin_las_cifras_de_ese_servicio(self):
        """Dos servicios con cifras y ninguno es el del renglón: no se adivina."""
        assert sc.la_cuenta("890701", 2026, VARIOS) is None

    def test_si_lo_facturado_no_pasa_el_soat(self):
        igual = SO_UISALUD.replace("VR FACTURADO $114.900", "VR FACTURADO $90.100")
        assert sc.la_cuenta("890701", 2026, igual) is None


# ═══════════════════════════════════════════════════════════════════════
#  2 · El aviso
# ═══════════════════════════════════════════════════════════════════════


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


class TestElAviso:
    def test_trae_la_norma_la_cuenta_y_lo_que_se_decide(self):
        t = _texto(sc.aviso(sc.la_cuenta("890701", 2026, SO_UISALUD)))
        assert sc.MARCA in t
        assert "atención inicial de urgencias de otra naturaleza, si no hay acuerdo" in t
        assert "Decreto 887 de 2001, art. 1" in t
        assert "7,44 UVB × $12.110 = $90.100" in t
        assert "Se facturaron $114.900: la diferencia es $24.800" in t
        assert "$100 menos que el SOAT" in t
        # 26-11-2026 (MG-25, P-251): ya no pide decidir si se acepta.
        assert "El escrito defiende toda la glosa: desde el motor no se acepta nada" in t
        assert "Valor aceptado" not in t and "Decida si acepta" not in t
        assert "ARGUMENTACI" not in t.upper()

    def test_si_el_escrito_todavia_lo_defiende_lo_dice(self):
        c = sc.la_cuenta("890701", 2026, SO_UISALUD)
        assert "todavía defiende" in sc.aviso(c, True)
        assert "todavía defiende" not in sc.aviso(c, False)

    def test_es_un_dato_del_gestor_no_un_defecto(self):
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

        assert (sc.MARCA, sc.MOTIVO) in MARCAS_DE_BLOQUEO
        assert sc.MOTIVO in MOTIVOS_QUE_SON_DATOS


@pytest.mark.parametrize(
    "frase, defiende",
    [
        ("LA TARIFA APLICABLE ES SOAT PLENO SEGÚN EL MANUAL TARIFARIO SOAT 2026.", True),
        ("DE ACUERDO CON LA TARIFA SOAT PLENO VIGENTE Y SIN CONTRATO PACTADO.", True),
        ("SE FACTURÓ CONFORME A LA CIRCULAR EXTERNA 047 DE 2025.", True),
        ("LA ENTIDAD NO PRECISA QUÉ DOCUMENTO DE LA LISTA DE PRECIOS FALTA.", False),
        ("LA CIRCULAR 0470 NO EXISTE.", False),
    ],
)
def test_lo_que_es_defender_con_el_soat(frase, defiende):
    assert sc.defiende_con_el_soat(frase) is defiende


# ═══════════════════════════════════════════════════════════════════════
#  3 · El motor completo, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════

ESCRITO_SOAT_PLENO = ESCRITO_LIMPIO.replace(
    "DADO QUE LA CONSULTA",
    "DADO QUE LA TARIFA APLICABLE ES SOAT PLENO SEGÚN EL MANUAL TARIFARIO SOAT 2026, Y LA CONSULTA",
)


@pytest.mark.asyncio
async def test_el_aviso_sale_y_no_se_radica(monkeypatch):
    res, _ = await _analizar(monkeypatch, SO_UISALUD, [ESCRITO_LIMPIO])
    assert sc.MARCA in (res.dictamen or "")
    # Un dato que completa el gestor: «LISTO — antes de radicar…», no NO LISTO.
    assert sc.MOTIVO in (res.faltan_datos or [])
    assert sc.MOTIVO not in (res.motivos_bloqueo or [])
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    assert sc.MARCA not in quitar_cuadros_de_trabajo(res.dictamen or "")


@pytest.mark.asyncio
async def test_el_escrito_que_defiende_con_el_soat_pide_otro_intento(monkeypatch):
    res, llamadas = await _analizar(monkeypatch, SO_UISALUD, [ESCRITO_SOAT_PLENO])
    assert len(llamadas) == 2
    assert "7,44 UVB × $12.110 = $90.100" in llamadas[1]
    assert "No digas que lo facturado corresponde al SOAT pleno" in llamadas[1]
    # Si la IA insiste, el aviso lo dice; lo decide el gestor.
    assert "todavía defiende" in (res.dictamen or "")


@pytest.mark.asyncio
async def test_control_sin_la_fecha_del_servicio_no_sale(monkeypatch):
    res, _ = await _analizar(monkeypatch, SO_UISALUD, [ESCRITO_LIMPIO], fecha=None)
    assert sc.MARCA not in (res.dictamen or "")


@pytest.mark.asyncio
async def test_control_con_contrato_no_sale(monkeypatch):
    from app.main import CONTRATOS_DEFAULT

    res, _ = await _analizar(
        monkeypatch,
        SO_UISALUD.replace("UISALUD", "FAMISANAR"),
        [ESCRITO_LIMPIO.replace("UISALUD", "FAMISANAR")],
        eps="FAMISANAR EPS",
        contratos={"FAMISANAR EPS": CONTRATOS_DEFAULT["FAMISANAR EPS"]},
    )
    assert sc.MARCA not in (res.dictamen or "")
