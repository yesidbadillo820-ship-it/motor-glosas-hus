"""La ficha de la Bandeja dice lo que aceptan los conceptos (01-12-2026).

Caso real: HUS0000577180 (SALUD MIA), glosa del libro #9451, contestada por conceptos. La
médica aceptó $ 12.940 en el CL0701 (RE9801); los otros conceptos van en RE9901 con $ 0.
La ficha decía «Aceptado $ 0» y «RE9901 · leído del escrito», con los campos de la glosa
del libro, cuando el PDF y el correo ya decían $ 12.940 aceptados
(`respuesta_del_concepto.valores_del_papel`, 26-11-2026). Ahora la ficha saca las cifras y
los códigos de las mismas hojas del PDF.

En la misma ficha, «Calificado por el motor el 01/12/2026, 01:36 p. m.» a las 8:51 a. m.:
la base del PC devuelve la hora sin su zona, y la pantalla leía la hora UTC como hora de
Colombia.

La factura y los valores de las pruebas son inventados.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services import respuesta_del_concepto as rdc
from app.services import veredicto_guardado as vg
from app.services.bandeja_glosas import codigo_de_los_conceptos, ficha
from app.services.catalogo_glosas import CODIGOS_RESPUESTA
from tests.test_services.test_el_correo_dice_lo_de_la_caratula import (  # noqa: F401
    YO,
    contestada,
)
from tests.test_services.test_la_misma_glosa_se_contesta_una_vez import (  # noqa: F401
    _conceptos,
    db,
    libro,
)


def _primero(db, libro):  # noqa: F811
    return rdc.glosa_que_lo_contesta(db, _conceptos(db, libro)[0])


class TestLosValores:
    def test_lo_aceptado_es_lo_de_los_conceptos(self, db, contestada):  # noqa: F811
        # La glosa del libro sigue en $ 0; el primer concepto acepta $ 10.000.
        assert float(contestada.valor_aceptado or 0) == 0.0
        v = ficha(db, YO, contestada.id)["valores"]
        assert (v["objetado"], v["aceptado"], v["en_disputa"]) == (95000.0, 10000.0, 85000.0)

    def test_dice_lo_mismo_que_el_correo(self, db, contestada):  # noqa: F811
        f = ficha(db, YO, contestada.id)
        assert f["correo_de_respuesta"]["valores"] == {
            "glosado": f["valores"]["objetado"],
            "aceptado": f["valores"]["aceptado"],
        }

    def test_sin_conceptos_contestados_sigue_lo_de_la_glosa(self, db, libro):  # noqa: F811
        libro.valor_aceptado = 2500
        db.commit()
        v = ficha(db, YO, libro.id)["valores"]
        assert (v["objetado"], v["aceptado"]) == (95000.0, 2500.0)


class TestElCodigoDeRespuesta:
    def test_con_un_concepto_que_acepta_dice_los_dos(self, db, contestada):  # noqa: F811
        primero = _primero(db, contestada)
        primero.codigo_respuesta = "RE9801"
        db.commit()
        caso = ficha(db, YO, contestada.id)["caso"]
        assert caso["codigo_respuesta"] == "RE9801 · RE9901"
        assert caso["codigo_respuesta_significado"] == (
            "Uno por concepto: RE9801 en CO0701; RE9901 en CO0701 y CO0601"
        )
        assert caso["codigo_respuesta_fuente"] == "de sus conceptos, como el PDF"

    def test_con_un_solo_codigo_dice_su_significado(self, db, contestada):  # noqa: F811
        caso = ficha(db, YO, contestada.id)["caso"]
        assert caso["codigo_respuesta"] == "RE9901"
        assert caso["codigo_respuesta_significado"] == CODIGOS_RESPUESTA["RE9901"]
        assert caso["codigo_respuesta_fuente"] == "de sus conceptos, como el PDF"

    def test_las_hojas_sin_codigo_no_cuentan(self):
        hojas = [
            SimpleNamespace(codigo_respuesta="RE9901", dictamen="", codigo_glosa="FA0101"),
            SimpleNamespace(codigo_respuesta="", dictamen="", codigo_glosa="SO5801"),
        ]
        assert codigo_de_los_conceptos(hojas)["codigo"] == "RE9901"
        assert codigo_de_los_conceptos(hojas[1:]) is None


class TestLaHoraDeLaCalificacion:
    def test_la_hora_sin_zona_es_utc(self):
        sin_zona = SimpleNamespace(veredicto_en=datetime(2026, 12, 1, 13, 36))
        assert vg.leer(sin_zona)["calificado_en"] == "2026-12-01T13:36:00+00:00"

    def test_la_que_trae_su_zona_no_cambia(self):
        bogota = timezone(timedelta(hours=-5))
        con_zona = SimpleNamespace(veredicto_en=datetime(2026, 12, 1, 8, 36, tzinfo=bogota))
        assert vg.leer(con_zona)["calificado_en"] == "2026-12-01T08:36:00-05:00"
