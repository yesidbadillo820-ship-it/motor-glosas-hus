"""Con qué etapa se rehace una glosa guardada (P-221, 17-11-2026).

Yesid, 17-11-2026: «dale, arregle lo de P-221». La regla está en un solo sitio
(`app/services/glosa_ratificada.py`) y la usan «Re-analizar», el lote y lo que
la pantalla muestra antes de oprimir la flecha. Aquí se prueba sola; por la
ruta de verdad, en `tests/test_api/test_revision_f_reimportar_recepcion.py`.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services import glosa_ratificada as gr


def _glosa(**campos):
    base = dict(estado="RADICADA", decision_eps=None, etapa_recepcion="INICIAL", etapa=None)
    return SimpleNamespace(**(base | campos))


class TestEsRatificada:
    @pytest.mark.parametrize(
        "campos",
        [
            dict(estado="RATIFICADA"),
            dict(decision_eps="RATIFICADA"),
            dict(etapa_recepcion="RATIFICADA"),
            dict(estado=" ratificada "),
        ],
    )
    def test_basta_uno_de_los_tres_datos(self, campos):
        assert gr.es_ratificada(_glosa(**campos))

    def test_marcada_respondida_sigue_siendo_una_ratificacion(self):
        """El estado pasa a RESPONDIDA; por dónde entró no cambia."""
        g = _glosa(estado="RESPONDIDA", etapa_recepcion="RATIFICADA")
        assert gr.es_ratificada(g)

    @pytest.mark.parametrize(
        "campos",
        [
            dict(),
            dict(estado="RESPONDIDA"),
            dict(estado="LEVANTADA", decision_eps="LEVANTADA"),
            dict(estado=None, decision_eps=None, etapa_recepcion=None),
            dict(estado="NO RATIFICADA"),
        ],
    )
    def test_sin_esos_datos_no_lo_es(self, campos):
        assert not gr.es_ratificada(_glosa(**campos))

    def test_una_glosa_sin_esos_campos_no_revienta(self):
        assert not gr.es_ratificada(SimpleNamespace())


class TestEtapaParaRehacer:
    def test_la_ratificada_se_rehace_como_ratificacion(self):
        g = _glosa(estado="RATIFICADA", etapa="RESPUESTA A GLOSA")
        assert gr.etapa_para_rehacer(g) == "RATIFICACION"

    def test_es_el_valor_del_boton_de_analizar(self):
        """El mismo que manda el botón «Ratificación» de la pantalla."""
        from pathlib import Path

        html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        assert f'data-v="{gr.RATIFICACION}"' in html
        assert "RATIF" in gr.RATIFICACION

    def test_la_que_no_esta_ratificada_va_con_su_etapa_guardada(self):
        assert gr.etapa_para_rehacer(_glosa(etapa="RESPUESTA A GLOSA")) == "RESPUESTA A GLOSA"
        assert gr.etapa_para_rehacer(_glosa(etapa="INICIAL")) == "INICIAL"

    def test_sin_etapa_guardada_va_la_de_siempre(self):
        assert gr.etapa_para_rehacer(_glosa()) == "RESPUESTA"
        assert gr.etapa_para_rehacer(_glosa(etapa="  ")) == "RESPUESTA"
        # El lote tenía otra etapa por defecto: la conserva.
        assert gr.etapa_para_rehacer(_glosa(), "RESPUESTA A GLOSA") == "RESPUESTA A GLOSA"

    def test_si_la_guardada_ya_dice_ratificacion_se_deja_como_esta(self):
        assert gr.etapa_para_rehacer(_glosa(etapa="RATIFICACION")) == "RATIFICACION"
        assert gr.etapa_para_rehacer(_glosa(etapa="Ratificada")) == "Ratificada"

    def test_el_diagnostico_va_con_la_etapa_guardada(self):
        """«Auditoría previa» no es una respuesta: sigue como antes de P-221."""
        g = _glosa(estado="RATIFICADA", etapa_recepcion="RATIFICADA", etapa="RESPUESTA A GLOSA")
        assert gr.etapa_para_rehacer(g, solo_diagnostico=True) == "RESPUESTA A GLOSA"
        sin_etapa = _glosa(estado="RATIFICADA")
        assert gr.etapa_para_rehacer(sin_etapa, solo_diagnostico=True) == "RESPUESTA"
        # La que ya tenía guardada la ratificación tampoco cambia.
        a_mano = _glosa(etapa="RATIFICACION")
        assert gr.etapa_para_rehacer(a_mano, solo_diagnostico=True) == "RATIFICACION"

    def test_el_motor_entiende_esa_etapa_como_ratificacion(self):
        """La misma cuenta que hace el motor para irse por la vía de ratificada."""
        from app.models.schemas import GlosaInput

        g = _glosa(estado="RESPONDIDA", etapa_recepcion="RATIFICADA", etapa="RESPUESTA A GLOSA")
        entrada = GlosaInput(
            eps="ENTIDAD FICTICIA",
            etapa=gr.etapa_para_rehacer(g),
            valor_aceptado="0",
            tabla_excel="TA0201 TARIFAS: SE OBJETA EL MAYOR VALOR COBRADO EN LA CONSULTA 890201.",
        )
        assert "RATIF" in str(entrada.etapa).upper()


def test_las_rutas_usan_la_regla_y_no_la_etapa_guardada():
    """«Re-analizar» y el lote no vuelven a leer `glosa.etapa` por su cuenta."""
    from pathlib import Path

    rutas = (
        Path(__file__).resolve().parents[2] / "app" / "api" / "routers" / "glosas.py"
    ).read_text(encoding="utf-8")
    assert 'etapa=glosa.etapa or "RESPUESTA"' not in rutas
    assert 'etapa=g.etapa or "RESPUESTA A GLOSA"' not in rutas
    assert rutas.count("etapa=etapa_del_reanalisis,") == 2
    # «Auditoría previa» es la única que sigue con la etapa guardada.
    assert "etapa_para_rehacer(glosa, solo_diagnostico=solo_diagnostico)" in rutas
    assert 'etapa=etapa_para_rehacer(g, "RESPUESTA A GLOSA"),' in rutas
    assert '"etapa_al_reanalizar": etapa_para_rehacer(glosa),' in rutas
