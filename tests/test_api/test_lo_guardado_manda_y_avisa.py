"""P-89: si lo objetado guardado y el del texto no coinciden, manda lo guardado y se
avisa (09-12-2026).

La fila guarda $ 40.000 y el texto de la glosa dice $ 804.000. Al re-analizar manda lo
guardado, que es lo que va al Excel del DGH, y el papel se arma con esa cifra; pero
nada se lo decía al gestor. Yesid, G-73: «R: de acuerdo con las 54»; lo que se propuso:
lo guardado, y un aviso cuando el texto diga otra cifra.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.api.routers.analizar import aviso_de_otra_cifra_en_el_texto
from tests.test_api import test_reanalizar_respeta_el_aceptar as _base

# Los fixtures de las pruebas de «Re-analizar» (la glosa de $ 804.000 y el motor falso).
db_session = _base.db_session
glosa = _base.glosa
motor = _base.motor
client = _base.client
_reanalizar = _base._reanalizar

INDEX = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def test_el_aviso_dice_las_dos_cifras_y_cual_manda():
    aviso = aviso_de_otra_cifra_en_el_texto(40_000, 804_000)
    assert aviso.startswith("La glosa tiene guardados $40.000 objetados, y el texto dice $804.000.")
    assert "con lo guardado, que es lo que va al Excel del DGH" in aviso


class TestReanalizar:
    def test_con_otra_cifra_en_el_texto_avisa_y_manda_lo_guardado(self, client, glosa, db_session):
        glosa.valor_objetado = 40_000
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        aviso = r.json()["aviso_objetado"]
        assert "guardados $40.000" in aviso and "dice $804.000" in aviso
        db_session.refresh(glosa)
        assert glosa.valor_objetado == 40_000
        assert glosa.valor_aceptado == 40_000

    def test_con_la_misma_cifra_no_avisa(self, client, glosa):
        r = _reanalizar(client, glosa)
        assert r.status_code == 200, r.text
        assert r.json()["aviso_objetado"] == ""


class TestLaPantalla:
    def test_el_aviso_tiene_su_propia_tarjeta(self):
        i = INDEX.index("function paNotaDeLoObjetado(")
        funcion = INDEX[i : INDEX.index("\n}\n", i)]
        assert "Lo objetado" in funcion and "data-objetado" in funcion
        assert "escHtml(aviso)" in funcion
        assert (
            "paNotaDeSoportes(glosaId, data); if(typeof paNotaDeLoObjetado === 'function') "
            "paNotaDeLoObjetado(glosaId, data);" in INDEX
        )

    def test_la_de_los_soportes_no_se_lleva_la_del_objetado(self):
        i = INDEX.index("function paNotaDeSoportes(")
        funcion = INDEX[i : INDEX.index("\n}\n", i)]
        assert ".res-nota[data-glosa]:not([data-objetado])" in funcion

    def test_al_cambiar_de_glosa_se_quitan_las_dos(self):
        i = INDEX.index("function paOlvidarLaGlosaAnterior(")
        funcion = INDEX[i : INDEX.index("\n}\n", i)]
        assert re.search(r"querySelectorAll\('#result-area \.res-nota\[data-glosa\]'\)", funcion)
