"""La respuesta que el motor escribe solo llega calificada (17-11-2026).

RECORRIDO PASO A PASO, del paso 4 al 5. Se pasó una factura de prueba por toda
la cadena: se cargó el libro con su glosa, el motor la contestó solo, y en la
bandeja quedó «Sin calificar», con el letrero «Esta glosa se analizó antes de
que el motor guardara su veredicto». Para una glosa cargada ese mismo día, eso
no es cierto.

La causa: el contestado automático tenía el veredicto del análisis en la mano
y no lo guardaba. Por eso desde el 30-10 casi todo salía «sin calificar» y
había que oprimir «Calificar» en la bandeja, y «Radicar respuestas por
entidad» no contaba esas glosas.

Lo que se cuida:
- los tres caminos que escriben una respuesta la dejan calificada: la IA, con
  el veredicto de su análisis; el texto fijo y la glosa gemela, sin IA, como
  el botón «Calificar», y con eso anotado;
- el veredicto es el del escrito guardado: si el escrito cambia, se sabe;
- un letrero («requiere soportes») no es un escrito: no se califica;
- si calificar falla, la respuesta queda igual y la glosa «sin calificar».
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services import veredicto_guardado
from tests.test_services import test_el_contestado_automatico_anota_la_fecha as _base

# Las mismas piezas de la prueba de P-194: la base de la prueba y el contestado
# automático sin índice de soportes ni IA de verdad. Se toman por asignación
# (y no con «import») para que el nombre del parámetro de cada prueba no choque.
Session = _base.Session
motor = _base.motor
RESPUESTA = _base.RESPUESTA
_importada = _base._importada
_leer = _base._leer

BLOQUEADO = (
    "<p>NO SE IDENTIFICÓ LA ENTIDAD PAGADORA. " + "ESE HUS SUSTENTA SU RESPUESTA. " * 8 + "</p>"
)
MOTIVO = "El escrito cita una norma que no está en el corpus"


def _la_ia_contesta(motor, monkeypatch, **veredicto):
    """La IA de la prueba, con el veredicto que trae un análisis de verdad."""
    import app.services.glosa_service as glosa_service

    class _IA:
        def __init__(self, **_k):
            pass

        async def analizar(self, _entrada, contexto_pdf=""):
            return SimpleNamespace(
                dictamen=RESPUESTA,
                modelo_ia="ia-de-prueba",
                score=88,
                codigo_glosa="TA0201",
                **veredicto,
            )

    monkeypatch.setattr(glosa_service, "GlosaService", _IA)


class TestLaQueEscribeLaIA:
    def test_sale_lista_con_el_veredicto_de_su_analisis(self, Session, motor, monkeypatch):
        _la_ia_contesta(
            motor,
            monkeypatch,
            bloqueado_para_radicar=False,
            motivos_bloqueo=[],
            faltan_datos=["Falta el soporte de la causal en el expediente"],
        )
        gid = _importada(Session)
        assert motor.correr(gid)["estado"] == "RESPONDIDA"
        g = _leer(Session, gid)
        assert g.veredicto_radicar == veredicto_guardado.LISTO
        assert g.veredicto_origen is None  # el del análisis, no el del lote sin IA
        assert g.veredicto_huella == veredicto_guardado.huella(g.dictamen)
        v = veredicto_guardado.leer(g)
        assert v["estado"] == veredicto_guardado.LISTO
        assert v["faltan"] == ["Falta el soporte de la causal en el expediente"]
        assert v["calificado_en"]

    def test_sale_no_lista_con_su_motivo(self, Session, motor, monkeypatch):
        _la_ia_contesta(motor, monkeypatch, bloqueado_para_radicar=True, motivos_bloqueo=[MOTIVO])
        gid = _importada(Session)
        motor.correr(gid)
        v = veredicto_guardado.leer(_leer(Session, gid))
        assert (v["estado"], v["motivos"]) == (veredicto_guardado.NO_LISTO, [MOTIVO])

    def test_sin_veredicto_en_el_analisis_queda_sin_calificar(self, Session, motor):
        """El análisis de la prueba vieja no trae veredicto: no se inventa uno."""
        gid = _importada(Session)
        assert motor.correr(gid)["estado"] == "RESPONDIDA"
        g = _leer(Session, gid)
        assert g.veredicto_radicar is None
        assert veredicto_guardado.leer(g)["estado"] == veredicto_guardado.SIN_CALIFICAR

    def test_si_el_escrito_cambia_despues_ya_no_dice_listo(self, Session, motor, monkeypatch):
        _la_ia_contesta(motor, monkeypatch, bloqueado_para_radicar=False)
        gid = _importada(Session)
        motor.correr(gid)
        s = Session()
        from app.models.db import GlosaRecord

        g = s.get(GlosaRecord, gid)
        g.dictamen = "<p>Otro escrito, puesto a mano.</p>"
        s.commit()
        s.close()
        v = veredicto_guardado.leer(_leer(Session, gid))
        assert v["estado"] == veredicto_guardado.ESCRITO_CAMBIO
        assert v["veredicto_anterior"] == veredicto_guardado.LISTO


class TestLaQueSaleSinIA:
    def _texto_fijo(self, motor, monkeypatch, escrito):
        monkeypatch.setattr(
            motor.fijo,
            "aplicar_texto_fijo_si_corresponde",
            lambda _g: {
                "dictamen_html": escrito,
                "modelo_ia": "texto_fijo/EXTEMPORANEA",
                "tipo": "EXTEMPORANEA",
                "estado_sugerido": "RESPONDIDA",
            },
        )

    def test_el_texto_fijo_se_califica_sin_ia_y_queda_anotado(self, Session, motor, monkeypatch):
        self._texto_fijo(motor, monkeypatch, RESPUESTA)
        gid = _importada(Session)
        assert motor.correr(gid)["modelo"] == "texto_fijo/EXTEMPORANEA"
        g = _leer(Session, gid)
        assert g.veredicto_radicar == veredicto_guardado.LISTO
        assert g.veredicto_origen == veredicto_guardado.LOTE_SIN_IA
        assert g.veredicto_huella == veredicto_guardado.huella(RESPUESTA)

    def test_un_texto_fijo_con_un_freno_sale_no_listo(self, Session, motor, monkeypatch):
        self._texto_fijo(motor, monkeypatch, BLOQUEADO)
        gid = _importada(Session)
        motor.correr(gid)
        g = _leer(Session, gid)
        assert g.veredicto_radicar == veredicto_guardado.NO_LISTO
        assert veredicto_guardado.leer(g)["motivos"]

    def test_la_gemela_se_califica_sin_ia(self, Session, motor, monkeypatch):
        monkeypatch.setattr(motor.ar, "_AUTO_RESPONDER_REUSAR_GEMELOS", True)
        monkeypatch.setattr(
            motor.ar,
            "_buscar_dictamen_gemelo",
            lambda *_a, **_k: {"dictamen": RESPUESTA, "codigo_respuesta": "RE9901", "glosa_id": 7},
        )
        gid = _importada(Session)
        assert motor.correr(gid)["estado"] == "REUSO_GEMELO"
        g = _leer(Session, gid)
        assert g.veredicto_radicar == veredicto_guardado.LISTO
        assert g.veredicto_origen == veredicto_guardado.LOTE_SIN_IA

    def test_la_ia_no_se_llama_para_calificar(self, Session, motor, monkeypatch):
        self._texto_fijo(motor, monkeypatch, RESPUESTA)
        antes = motor.ia.veces
        motor.correr(_importada(Session))
        assert motor.ia.veces == antes


class TestLoQueNoSeCalifica:
    def test_un_letrero_no_es_un_escrito(self, Session, motor, monkeypatch):
        monkeypatch.setattr(
            motor.detector, "evaluar", lambda **_k: {"requiere": True, "motivo": "sin historia"}
        )
        monkeypatch.setattr(
            motor.detector,
            "mensaje_para_dictamen",
            lambda *_a, **_k: "<div>REQUIERE SOPORTES</div>",
        )
        gid = _importada(Session)
        assert motor.correr(gid)["estado"] == "REQUIERE_SOPORTES"
        assert _leer(Session, gid).veredicto_radicar is None

    def test_si_calificar_falla_la_respuesta_queda_igual(self, Session, motor, monkeypatch):
        _la_ia_contesta(motor, monkeypatch, bloqueado_para_radicar=False)

        def _se_cae(*_a, **_k):
            raise RuntimeError("la base de normas no abrió")

        monkeypatch.setattr(veredicto_guardado, "guardar", _se_cae)
        gid = _importada(Session)
        assert motor.correr(gid)["estado"] == "RESPONDIDA"
        g = _leer(Session, gid)
        assert g.estado == "RESPONDIDA" and g.dictamen == RESPUESTA
        assert g.veredicto_radicar is None


def test_la_ficha_ya_no_dice_que_se_analizo_antes():
    """El letrero de «Sin calificar» no afirma cuándo se analizó la glosa."""
    from pathlib import Path

    js = (Path(__file__).resolve().parents[2] / "static" / "v2" / "v2-bandeja.js").read_text(
        encoding="utf-8"
    )
    assert "se analizó antes de que el motor guardara su veredicto" not in js
    assert "El escrito de esta glosa no tiene veredicto guardado." in js
