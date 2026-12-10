"""La sugerencia de la mesa: ¿aceptar o no aceptar? (06-10-2026)

Pedido de Yesid: «que le sugiera al gestor si debe aceptar o no debe
aceptar, que sea también una ayuda». Lo que se cuida acá:

  · cada regla da la sugerencia que dice el encabezado del módulo, y en
    ese orden (lo que el hospital respondió en el trámite manda);
  · cada razón dice de dónde salió (el código, la glosa GL-…, el conteo);
  · la sugerencia NO decide: no trae ningún valor que se escriba solo.
"""

from __future__ import annotations

import pytest

from app.services import sugerencia_mesa as sm

CON = {
    "estado": "CON_SOPORTES",
    "cuantos": 27,
    "archivos": [{"tipo_codigo": "HEV"}, {"tipo_codigo": "EPI"}],
}
SIN = {"estado": "SIN_SOPORTES", "cuantos": 0}
INDEXANDO = {"estado": "INDEXANDO", "detalle": "el índice se está armando"}


def _glosa(**campos):
    base = {
        "id": 4893,
        "factura": "HUS0000515888",
        "codigo_respuesta": "",
        "estado": "",
        "valor_objetado": 25100,
        "valor_aceptado": 0.0,
        "numero_nota_credito": "",
    }
    base.update(campos)
    return base


class TestLoQueElHospitalYaRespondioEnElTramite:
    def test_no_aceptada_se_sostiene(self):
        s = sm.sugerir("TA0201", 25100, _glosa(codigo_respuesta="RE9901"), CON)
        assert s.accion == sm.NO_ACEPTAR
        assert "RE9901" in s.razones[0] and "GL-4893" in s.razones[0]

    @pytest.mark.parametrize("como", [{"codigo_respuesta": "RE9502"}, {"estado": "EXTEMPORANEA"}])
    def test_extemporanea_no_se_acepta_y_cita_la_ley(self, como):
        s = sm.sugerir("CO0801", 25100, _glosa(**como), CON)
        assert s.accion == sm.NO_ACEPTAR
        assert "EXTEMPORÁNEA" in s.razones[0] and "Ley 1438" in s.razones[0]

    @pytest.mark.parametrize(
        "como",
        [
            {"codigo_respuesta": "RE9702"},
            {"estado": "ACEPTADA"},
            {"numero_nota_credito": "NC-123"},
            {"valor_aceptado": 25100},
        ],
    )
    def test_lo_ya_aceptado_se_revisa(self, como):
        """P-260 (Yesid, 09-12-2026, G-73): decía «Aceptar». Ahora «Revisar», con lo
        que se aceptó en el trámite como dato: la cifra la pone el gestor."""
        s = sm.sugerir("TA0201", 25100, _glosa(**como), CON)
        assert s.accion == sm.REVISAR
        assert s.titulo == sm.TITULO_YA_ACEPTADA
        assert s.valor_aceptado == 0
        assert s.aceptado_en_el_tramite == 25100
        assert "YA ACEPTÓ" in s.razones[0] and "lo escribe usted" in s.razones[0]

    def test_la_nota_credito_se_nombra(self):
        s = sm.sugerir("TA0201", 25100, _glosa(numero_nota_credito="NC-123"), CON)
        assert "NC-123" in s.razones[0]

    def test_lo_aceptado_en_parte_dice_cuanto(self):
        s = sm.sugerir(
            "TA0201", 25100, _glosa(codigo_respuesta="RE9801", valor_aceptado=10000), CON
        )
        # P-260: «Revisar», y lo aceptado en el trámite va en la razón, no en el título.
        assert s.accion == sm.REVISAR
        assert s.titulo == sm.TITULO_ACEPTADA_EN_PARTE
        assert s.valor_aceptado == 0
        assert s.aceptado_en_el_tramite == 10000
        assert "$10.000" in s.razones[0] and "$25.100" in s.razones[0]
        assert "Aceptar" not in s.titulo

    def test_el_tramite_manda_sobre_el_tipo_de_glosa(self):
        """Una pertinencia que el hospital ya aceptó no es «decide el médico»."""
        s = sm.sugerir("CL0301", 25100, _glosa(codigo_respuesta="RE9702"), CON)
        assert s.accion == sm.REVISAR and s.titulo == sm.TITULO_YA_ACEPTADA

    def test_un_tramite_sin_respuesta_cae_a_la_regla_del_tipo(self):
        s = sm.sugerir("CL0301", 25100, _glosa(), CON)
        assert s.accion == sm.DECIDE_EL_MEDICO


class TestSinTramiteSegunElTipoDeGlosa:
    def test_pertinencia_la_decide_el_medico(self):
        assert sm.sugerir("CL0301", 1000, None, CON).accion == sm.DECIDE_EL_MEDICO

    def test_cobertura_no_se_acepta_salvo_exclusion(self):
        """El caso de S.O.S.: «servicio no se encuentra en el acuerdo de
        voluntades». Es lo que el motor responde por defecto."""
        s = sm.sugerir("CO0801", 25100, None, CON)
        assert s.accion == sm.NO_ACEPTAR
        assert "Plan de Beneficios" in s.razones[0] and "exclusiones" in s.razones[0]

    def test_topes_soat_piden_el_certificado(self):
        s = sm.sugerir("CO4601", 25100, None, CON)
        assert s.accion == sm.REVISAR and "certificado de agotamiento" in s.razones[0]

    def test_soportes_con_soportes_en_el_archivo_no_se_acepta(self):
        assert sm.sugerir("SO3601", 1000, None, CON).accion == sm.NO_ACEPTAR

    @pytest.mark.parametrize("soportes", [SIN, INDEXANDO, {}])
    def test_soportes_sin_saber_si_los_hay_se_revisa(self, soportes):
        assert sm.sugerir("SO3601", 1000, None, soportes).accion == sm.REVISAR

    @pytest.mark.parametrize("cod", ["TA0201", "FA0101", "AU0201", "XX9999", ""])
    def test_lo_demas_se_revisa(self, cod):
        assert sm.sugerir(cod, 1000, None, CON).accion == sm.REVISAR


class TestLasRazonesDicenDeDondeSalen:
    def test_siempre_dice_los_soportes_con_sus_tipos(self):
        s = sm.sugerir("CO0801", 1, None, CON)
        assert any("27 soporte(s)" in r and "EPI" in r and "HEV" in r for r in s.razones)

    def test_indexando_nunca_dice_que_no_hay(self):
        """Decir «no tiene» mientras el índice se arma manda a aceptar una
        glosa que sí estaba soportada."""
        s = sm.sugerir("CO0801", 1, None, INDEXANDO)
        assert any("Todavía no se puede saber" in r for r in s.razones)
        assert not any("No se encontraron" in r for r in s.razones)

    def test_el_historial_de_mesas_anteriores_se_cuenta(self):
        s = sm.sugerir("CO0801", 1, None, CON, {"LEVANTADA": 4, "RATIFICADA": 1})
        assert any("En 5 mesa(s) anterior(es)" in r and "levantada 4" in r for r in s.razones)

    def test_sin_historial_no_se_inventa_una_razon(self):
        s = sm.sugerir("CO0801", 1, None, CON, {})
        assert not any("mesa(s) anterior" in r for r in s.razones)


def test_la_sugerencia_no_trae_valores_para_escribir_solos():
    """Mandamiento 9: sugiere, no decide. Desde P-260 ninguna sugerencia trae una
    cifra para aceptar; lo aceptado en el trámite es un dato aparte."""
    s = sm.sugerir("CO0801", 25100, None, CON).a_dict()
    assert set(s) == {"accion", "titulo", "razones", "valor_aceptado", "aceptado_en_el_tramite"}
    assert s["valor_aceptado"] == 0 and s["aceptado_en_el_tramite"] == 0


@pytest.mark.parametrize(
    "glosa",
    [
        {"codigo_respuesta": "RE9702"},
        {"estado": "ACEPTADA"},
        {"numero_nota_credito": "NC-9"},
        {"valor_aceptado": 25100},
        {"codigo_respuesta": "RE9801", "valor_aceptado": 10000},
        {"estado": "PARCIALMENTE_ACEPTADA", "valor_aceptado": 5000},
    ],
)
def test_la_mesa_ya_no_sugiere_aceptar(glosa):
    """P-260: «la sugerencia dice REVISAR en vez de aceptar. Para que el motor diga lo
    mismo en todas partes; la cifra la pone el gestor» (como MG-25)."""
    s = sm.sugerir("TA0201", 25100, _glosa(**glosa), CON)
    assert s.accion not in (sm.ACEPTAR, sm.ACEPTAR_PARCIAL)
    assert not s.titulo.upper().startswith("ACEPTAR")
    assert s.valor_aceptado == 0


def test_la_insignia_de_la_mesa_no_pone_cifra():
    """P-260: la insignia corta de la mesa dice «Revisar (ya se aceptó)» sin cifra."""
    from pathlib import Path

    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    assert (
        "if(s.accion === 'REVISAR' && s.aceptado_en_el_tramite) corto = 'Revisar (ya se aceptó)';"
        in html
    )
