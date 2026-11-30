"""El escrito que cambió sin el análisis pasa por los frenos (P-256, 26-11-2026).

Yesid, 26-11-2026: «ya vimos que el boton refinar empeora el escrito en vez de
mejorarlo», y sobre las dos propuestas de P-256: «haga las dos». En el TA0201 de la
HUS0000577566 (FAMISANAR), «Refinar» quitó el contrato y la vigencia, agregó que lo
reconocido «no cuenta con fundamento», y el escrito siguió LISTO.

Esta prueba mira la revisión que usan «Refinar» y «Corregir a mano»
(`app/services/escrito_cambiado.py`): qué recuadros quita, cuáles vuelve a poner,
cuáles deja y qué veredicto sale. No llama a la IA.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services import veredicto_guardado as vg
from app.services.escrito_del_dictamen import (
    NOTA_CORREGIDO_A_MANO,
    cambiar_el_escrito,
    cuantos_escritos,
    escrito_del_dictamen,
)
from app.services.frenos_del_escrito import MARCA_CODIGO_SIN_FUENTE, MARCA_FILA_QUE_NO_NOMBRA
from app.utils.html_a_texto import quitar_recuadros_con_marcas

TEXTO_GLOSA = (
    "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000 - SIN AUTORIZACION"
)
LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ CON LA AUTORIZACIÓN "
    "NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
)
ACEPTA = (
    "LA ESE HUS ACEPTA LA GLOSA AU0601 POR EL VALOR DE $ 804.000 PORQUE NO SE ENCONTRÓ "
    "LA AUTORIZACIÓN."
)


def _escrito(texto: str) -> str:
    """El <div> del escrito con el estilo que le pone el motor (`_generar_dictamen_html`)."""
    return (
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{texto}</div>"
    )


def _dictamen(texto: str, *recuadros: str) -> str:
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        + _escrito(texto)
        + "".join(recuadros)
        + "</div>"
    )


def _glosa(**campos) -> SimpleNamespace:
    base = dict(
        texto_glosa_original=TEXTO_GLOSA,
        codigo_glosa="AU0601",
        eps="COOSALUD",
        cups_servicio="890201",
        servicio_descripcion="CONSULTA",
        concepto_glosa="",
        valor_aceptado=0,
        estado="EN_REVISION",
        veredicto_soportes=None,
    )
    base.update(campos)
    return SimpleNamespace(**base)


def _recuadro_que_acepta() -> str:
    m = gs.escrito_que_acepta(ACEPTA)
    assert m is not None
    return gs.recuadro_escrito_que_acepta(m)


def _recuadro(marca: str) -> str:
    return gs._recuadro_del_freno("⛔ " + marca, "Lo puso el análisis.")


class TestLoQueSeVuelveAMirar:
    def test_un_escrito_limpio_queda_listo(self):
        r = ec.revisar(_glosa(), _dictamen(LIMPIO))
        assert not r.bloqueado
        assert r.motivos == []
        assert r.sin_revisar == []

    def test_el_escrito_que_acepta_queda_no_listo(self):
        r = ec.revisar(_glosa(), _dictamen(ACEPTA))
        assert r.bloqueado
        assert gs.TITULO_ESCRITO_QUE_ACEPTA in r.dictamen
        assert any("ACEPTA" in m.upper() for m in r.motivos)

    def test_si_el_auditor_acepto_no_frena_por_mg25(self):
        r = ec.revisar(_glosa(valor_aceptado=804000), _dictamen(ACEPTA))
        assert gs.TITULO_ESCRITO_QUE_ACEPTA not in r.dictamen

    def test_el_recuadro_del_escrito_de_antes_se_quita_si_el_nuevo_lo_arreglo(self):
        antes = _dictamen(ACEPTA, _recuadro_que_acepta())
        nuevo, ok = cambiar_el_escrito(antes, LIMPIO, escapar=True)
        assert ok
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_ESCRITO_QUE_ACEPTA not in r.dictamen
        assert not r.bloqueado

    def test_el_recuadro_vuelve_si_el_escrito_nuevo_sigue_aceptando(self):
        antes = _dictamen(ACEPTA, _recuadro_que_acepta())
        nuevo, _ = cambiar_el_escrito(antes, ACEPTA + " SE REVISÓ OTRA VEZ.", escapar=True)
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert r.dictamen.count(gs.TITULO_ESCRITO_QUE_ACEPTA) == 1
        assert r.bloqueado

    def test_un_codigo_que_no_sale_de_ninguna_parte_frena(self):
        antes = _dictamen(LIMPIO)
        nuevo, _ = cambiar_el_escrito(
            antes, LIMPIO + " EL SERVICIO SE FACTURÓ CON EL CUPS 999888.", escapar=True
        )
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert MARCA_CODIGO_SIN_FUENTE in r.dictamen
        assert r.bloqueado

    def test_el_codigo_de_la_glosa_no_frena(self):
        antes = _dictamen(LIMPIO)
        nuevo, _ = cambiar_el_escrito(
            antes, LIMPIO + " EL SERVICIO ES EL CUPS 890201.", escapar=True
        )
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert MARCA_CODIGO_SIN_FUENTE not in r.dictamen
        assert not r.bloqueado


class TestElCobroDoble:
    AVISO = '<div style="background:#fef3c7">⚠️ COBRO DOBLE SEÑALADO por la entidad.</div>'
    NIEGA = (
        "ESE HUS NO ACEPTA LA GLOSA. NO EXISTE DUPLICIDAD EN LA FACTURACIÓN: CADA SERVICIO "
        "SE COBRÓ UNA SOLA VEZ."
    )

    def test_sin_los_soportes_el_escrito_no_puede_negarlo(self):
        r = ec.revisar(_glosa(), _dictamen(self.NIEGA, self.AVISO))
        assert gs._niega_la_duplicidad(_dictamen(self.NIEGA))
        assert "NIEGA UN COBRO DOBLE SIN PRUEBA" in r.dictamen
        assert r.bloqueado

    def test_con_los_soportes_leidos_no_se_frena_por_eso(self):
        leidos = json.dumps({"pdf_leidos": 2})
        r = ec.revisar(_glosa(veredicto_soportes=leidos), _dictamen(self.NIEGA, self.AVISO))
        assert "NIEGA UN COBRO DOBLE SIN PRUEBA" not in r.dictamen

    def test_sin_el_aviso_del_caso_no_se_mira(self):
        r = ec.revisar(_glosa(), _dictamen(self.NIEGA))
        assert "NIEGA UN COBRO DOBLE SIN PRUEBA" not in r.dictamen


class TestLoQueSalioEnElNavegador:
    """26-11-2026: corrigiendo a mano el escrito de una glosa de tarifa, el recuadro
    del contrato sin fecha seguía ahí con la frase del escrito de antes, y la revisión
    de citas tomaba esa frase citada por el motor como una «cita literal falsa»."""

    PANEL = (
        '<div style="background:#f8fafc">Contrato: NO DETERMINADO (FALTA LA FECHA DEL '
        "SERVICIO)Tarifa aplicada: NO DETERMINADA (FALTA LA FECHA DEL SERVICIO)</div>"
    )
    AFIRMA = (
        "ESE HUS NO ACEPTA LA GLOSA. EL VALOR FACTURADO CORRESPONDE A LA TARIFA PACTADA EN "
        "EL CONTRATO VIGENTE PARA LA FECHA DE LA PRESTACIÓN."
    )
    SIN_AFIRMAR = (
        "ESE HUS NO ACEPTA LA GLOSA. LA ENTIDAD NO SEÑALA CON QUÉ TARIFA CALCULA LA "
        "DIFERENCIA. SE SOLICITA EL LEVANTAMIENTO."
    )

    def _antes(self) -> str:
        recuadro = gs.recuadro_contrato_sin_fecha([self.AFIRMA.split(". ", 1)[1]])
        return _dictamen(self.AFIRMA, self.PANEL, recuadro)

    def test_si_el_gestor_quita_la_frase_el_recuadro_se_va(self):
        antes = self._antes()
        nuevo, _ = cambiar_el_escrito(antes, self.SIN_AFIRMAR, escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_CONTRATO_SIN_FECHA not in r.dictamen
        assert not r.bloqueado, r.motivos

    def test_si_la_sigue_afirmando_el_recuadro_cita_la_frase_nueva(self):
        antes = self._antes()
        otra = (
            "ESE HUS NO ACEPTA LA GLOSA. EL VALOR FACTURADO ES EL PACTADO EN EL CONTRATO VIGENTE."
        )
        nuevo, _ = cambiar_el_escrito(antes, otra, escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert r.dictamen.count(gs.TITULO_CONTRATO_SIN_FECHA) == 1
        assert "ES EL PACTADO EN EL CONTRATO VIGENTE" in r.dictamen
        assert "PARA LA FECHA DE LA PRESTACIÓN" not in r.dictamen.split("NO ACEPTA LA GLOSA.")[-1]
        assert r.bloqueado

    def test_con_solo_el_panel_tambien_se_mira(self):
        """Un texto fijo no lleva el recuadro, pero el panel dice que falta la fecha."""
        antes = _dictamen(self.SIN_AFIRMAR, self.PANEL)
        nuevo, _ = cambiar_el_escrito(antes, self.AFIRMA, escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_CONTRATO_SIN_FECHA in r.dictamen

    def test_con_la_fecha_del_servicio_no_se_mira(self):
        antes = _dictamen(self.SIN_AFIRMAR)
        nuevo, _ = cambiar_el_escrito(antes, self.AFIRMA, escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_CONTRATO_SIN_FECHA not in r.dictamen

    def test_la_frase_citada_por_el_motor_no_es_una_cita_falsa(self):
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), self._antes(), dictamen_anterior="")
        assert not any("GRAVE" in m for m in r.motivos), r.motivos

    TARIFA_SIN_CIFRA = (
        "ESE HUS NO ACEPTA LA GLOSA. EL VALOR FACTURADO SE AJUSTA A LA TARIFA PACTADA."
    )
    TARIFA_CON_CUENTA = (
        "ESE HUS NO ACEPTA LA GLOSA. EL VALOR FACTURADO SE AJUSTA A LA TARIFA: 45,6 UVB X "
        "$ 11.552 = $ 526.771, Y LA ENTIDAD RECONOCIÓ $ 400.000."
    )

    def test_la_tarifa_sin_cifra_se_quita_al_poner_la_cuenta(self):
        antes = _dictamen(self.TARIFA_SIN_CIFRA, gs.recuadro_tarifa_sin_una_cifra())
        nuevo, _ = cambiar_el_escrito(antes, self.TARIFA_CON_CUENTA, escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_TARIFA_SIN_UNA_CIFRA not in r.dictamen
        assert not r.bloqueado, r.motivos

    def test_el_escrito_que_pierde_la_cuenta_queda_no_listo(self):
        antes = _dictamen(self.TARIFA_CON_CUENTA)
        nuevo, _ = cambiar_el_escrito(antes, self.TARIFA_SIN_CIFRA, escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_TARIFA_SIN_UNA_CIFRA in r.dictamen
        assert r.bloqueado

    def test_un_texto_que_nunca_tuvo_cuenta_no_se_frena_por_eso(self):
        """El texto fijo del «match perfecto» trae una sola cifra (lo exceptúa el análisis)."""
        antes = _dictamen(self.TARIFA_SIN_CIFRA)
        nuevo, _ = cambiar_el_escrito(antes, self.TARIFA_SIN_CIFRA + " FIN.", escapar=True)
        r = ec.revisar(_glosa(codigo_glosa="TA0201"), nuevo, dictamen_anterior=antes)
        assert gs.TITULO_TARIFA_SIN_UNA_CIFRA not in r.dictamen


class TestLoQueNoSePuedeVolverAMirar:
    def test_el_recuadro_de_la_fila_del_plan_se_queda_y_lo_dice(self):
        """La fila del plan (P-253) necesita lo que el motor le dio a la IA."""
        antes = _dictamen(LIMPIO, _recuadro(MARCA_FILA_QUE_NO_NOMBRA))
        nuevo, _ = cambiar_el_escrito(antes, LIMPIO + " SE AGREGA UNA FRASE.", escapar=True)
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert MARCA_FILA_QUE_NO_NOMBRA in r.dictamen
        assert r.bloqueado
        assert r.sin_revisar, "la pantalla tiene que decir que eso no se volvió a mirar"
        assert set(r.sin_revisar) <= set(r.motivos)

    def test_el_codigo_sin_fuente_del_escrito_de_antes_se_queda(self):
        """Sin el prompt y los soportes del análisis no se sabe si se arregló."""
        antes = _dictamen(LIMPIO, _recuadro(MARCA_CODIGO_SIN_FUENTE))
        nuevo, _ = cambiar_el_escrito(antes, LIMPIO + " OTRA FRASE.", escapar=True)
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert MARCA_CODIGO_SIN_FUENTE in r.dictamen
        assert r.bloqueado


class TestElVeredicto:
    def test_guardar_pone_la_huella_del_escrito_nuevo(self):
        g = _glosa(dictamen=None)
        r = ec.revisar(g, _dictamen(LIMPIO))
        g.dictamen = r.dictamen
        ec.guardar_el_veredicto(g, r, ec.ORIGEN_A_MANO)
        assert g.veredicto_radicar == vg.LISTO
        assert g.veredicto_huella == vg.huella(r.dictamen)
        assert g.veredicto_origen == "A_MANO"
        assert json.loads(g.veredicto_motivos) == []

    def test_no_listo_guarda_los_motivos(self):
        g = _glosa()
        r = ec.revisar(g, _dictamen(ACEPTA))
        ec.guardar_el_veredicto(g, r, ec.ORIGEN_REFINAR)
        assert g.veredicto_radicar == vg.NO_LISTO
        assert json.loads(g.veredicto_motivos) == r.motivos
        assert g.veredicto_origen == "REFINAR"

    def test_lo_que_dice_trae_todo_lo_de_la_pantalla(self):
        r = ec.revisar(_glosa(), _dictamen(ACEPTA))
        d = ec.lo_que_dice(r)
        assert d["bloqueado_para_radicar"] is True
        assert d["motivos_bloqueo"] == r.motivos
        assert set(d) >= {"faltan_datos", "sin_revisar", "verificacion_citas"}

    def test_sin_revision_de_citas_el_sello_no_puede_decir_validado(self):
        d = ec.lo_que_dice(ec.Revision(dictamen="x", verificacion_citas=None))
        assert d["verificacion_citas"]["verificado"] is False

    def test_si_la_revision_de_citas_revienta_quedan_las_marcas(self, monkeypatch):
        import app.services.citation_verifier as cv

        def _revienta(*a, **k):
            raise RuntimeError("sin corpus")

        monkeypatch.setattr(cv, "verificar_citas", _revienta)
        r = ec.revisar(_glosa(), _dictamen(ACEPTA))
        assert r.bloqueado
        assert r.verificacion_citas is None


class TestLasPiezas:
    def test_quitar_recuadros_quita_solo_el_de_la_marca(self):
        html = _dictamen(LIMPIO, _recuadro_que_acepta(), _recuadro(MARCA_FILA_QUE_NO_NOMBRA))
        sin = quitar_recuadros_con_marcas(html, [gs.TITULO_ESCRITO_QUE_ACEPTA.lower()])
        assert gs.TITULO_ESCRITO_QUE_ACEPTA not in sin
        assert MARCA_FILA_QUE_NO_NOMBRA in sin
        assert LIMPIO in sin

    def test_quitar_recuadros_no_toca_el_escrito_aunque_diga_la_marca(self):
        html = _dictamen("EL ESCRITO ACEPTA, Y DESDE EL MOTOR NO SE ACEPTA NADA: " + LIMPIO)
        assert quitar_recuadros_con_marcas(html, [gs.TITULO_ESCRITO_QUE_ACEPTA]) == html

    def test_ni_el_div_que_cambia_refinar_aunque_no_traiga_pre_wrap(self):
        """La segunda protección: el <div> de `PATRON_DEL_ESCRITO`, con otro estilo."""
        html = (
            '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
            '<div style="font-size:12px;line-height:1.9;text-align:justify;">'
            "EL ESCRITO ACEPTA, Y DESDE EL MOTOR NO SE ACEPTA NADA: " + LIMPIO + "</div></div>"
        )
        assert quitar_recuadros_con_marcas(html, [gs.TITULO_ESCRITO_QUE_ACEPTA]) == html

    def test_el_texto_a_mano_no_se_vuelve_html(self):
        nuevo, ok = cambiar_el_escrito(
            _dictamen(LIMPIO), "<script>alert(1)</script> & <b>NEGRITA</b>\nOTRO RENGLÓN",
            nota=NOTA_CORREGIDO_A_MANO, escapar=True,
        )  # fmt: skip
        assert ok
        assert "<script>" not in nuevo and "<b>NEGRITA</b>" not in nuevo
        assert "&lt;script&gt;" in nuevo and "&amp;" in nuevo
        assert "<br/>OTRO RENGLÓN" in nuevo
        assert escrito_del_dictamen(nuevo).startswith("<script>alert(1)</script> & <b>")

    def test_la_nota_del_texto_fijo_dice_que_se_corrigio_a_mano(self):
        from app.services import nota_del_pie

        html = _dictamen(LIMPIO) + f"<p>{nota_del_pie.SIN_IA}</p>"
        nuevo, _ = cambiar_el_escrito(html, LIMPIO + " FIN.", nota=NOTA_CORREGIDO_A_MANO)
        assert NOTA_CORREGIDO_A_MANO in nuevo
        assert nota_del_pie.SIN_IA not in nuevo

    @pytest.mark.parametrize("n", [1, 2, 3])
    def test_cuantos_escritos(self, n):
        assert cuantos_escritos("".join(_escrito(f"ESCRITO {i}") for i in range(n))) == n

    def test_cuantos_escritos_sin_dictamen(self):
        assert cuantos_escritos(None) == 0


# 30-11-2026 (HUS0000566818, SALUD TOTAL). Tres conceptos SO3601 (53 renglones)
# siguieron NO LISTO después de «Corregir a mano»: el aviso «la IA escribió una
# ubicación que el motor no halló» citaba una frase que el gestor ya había quitado, y
# la pantalla decía «solo se quita volviendo a analizar», que borra lo escrito a mano.
FRASE_UBICACION = (
    "SEGUNDO, LA HISTORIA CLÍNICA Y LA EPICRISIS ESTÁN DISPONIBLES EN LOS ARCHIVOS "
    "HEV_900006037_HUS566818.PDF Y EPI_900006037_HUS566818.PDF."
)
MARCA_CONFIRME = "CONFIRME ESTE DATO ANTES DE RADICAR"


def _aviso_ubicacion(*, en_su_div: bool, sin_buscar: bool = False) -> str:
    from app.services import ubicacion_soportes as U

    aviso = U.aviso_de_ubicaciones([{"frase": FRASE_UBICACION}], sin_buscar=sin_buscar)
    return gs._resaltar_avisos(aviso) if en_su_div else "\n\n" + aviso


class TestElAvisoDeUnaUbicacionQueNoSeHallo:
    @pytest.mark.parametrize("en_su_div", [False, True])
    def test_si_el_gestor_quito_la_frase_el_aviso_sale_y_queda_listo(self, en_su_div):
        antes = _dictamen(LIMPIO + " " + FRASE_UBICACION, _aviso_ubicacion(en_su_div=en_su_div))
        nuevo, ok = cambiar_el_escrito(antes, LIMPIO, escapar=True)
        assert ok
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert MARCA_CONFIRME not in r.dictamen
        assert "aviso-no-radicar" not in r.dictamen
        assert not r.bloqueado
        assert r.sin_revisar == []

    def test_si_la_frase_sigue_el_aviso_vuelve_una_vez_y_frena(self):
        antes = _dictamen(LIMPIO + " " + FRASE_UBICACION, _aviso_ubicacion(en_su_div=True))
        nuevo, _ = cambiar_el_escrito(
            antes, LIMPIO + " " + FRASE_UBICACION + " SE REVISÓ.", escapar=True
        )
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert r.dictamen.count(MARCA_CONFIRME) == 1
        assert "HEV_900006037_HUS566818.PDF" in r.dictamen
        assert r.bloqueado
        assert any("no pudo confirmar" in m for m in r.motivos)
        # Ya se volvió a mirar: la pantalla no dice «solo se quita volviendo a analizar».
        assert r.sin_revisar == []

    def test_el_de_una_glosa_que_no_busca_en_y_vuelve_con_su_texto(self):
        antes = _dictamen(
            LIMPIO + " " + FRASE_UBICACION, _aviso_ubicacion(en_su_div=True, sin_buscar=True)
        )
        nuevo, _ = cambiar_el_escrito(antes, FRASE_UBICACION + " " + LIMPIO, escapar=True)
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert r.dictamen.count(MARCA_CONFIRME) == 1
        assert "el motor no busca en los PDF radicados en Y:" in r.dictamen
        assert r.bloqueado

    def test_los_otros_avisos_de_confirmar_se_quedan(self):
        # El artículo que no existe no se vuelve a mirar aquí: sigue frenando.
        otro = (
            "\n\n⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la entidad cita el ARTÍCULO 99 de "
            "la LEY 1751 DE 2015, que no existe (esa norma termina en el artículo 26), y el "
            "escrito no lo dice."
        )
        antes = _dictamen(LIMPIO + " " + FRASE_UBICACION, _aviso_ubicacion(en_su_div=True), otro)
        nuevo, _ = cambiar_el_escrito(antes, LIMPIO, escapar=True)
        r = ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)
        assert "ARTÍCULO 99" in r.dictamen
        assert "HEV_900006037_HUS566818.PDF" not in r.dictamen
        assert r.bloqueado
        assert r.sin_revisar  # ese sí lo marcó el análisis y aquí no se vuelve a mirar

    def test_sin_aviso_el_dictamen_no_cambia(self):
        from app.services import ubicacion_soportes as U

        html = _dictamen(LIMPIO)
        assert U.quitar_el_aviso_de_ubicaciones(html) == (html, [], False)
