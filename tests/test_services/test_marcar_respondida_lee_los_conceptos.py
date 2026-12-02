"""«Marcar factura como RESPONDIDA» lee los escritos de los conceptos (02-12-2026).

LO QUE PASÓ. HUS0000577354 (FAMISANAR, 7 conceptos CO0601 y CO0701, vencía ese día por
el libro). «Analizar todos» dejó los 7 escritos con el texto fijo de cobertura, sin IA,
LISTOS y «✓ VALIDADO POR EL CONTROL DE CALIDAD». Al dar «✅ Marcar factura como
RESPONDIDA» salió la ventana «Casi listo — pequeñas mejoras posibles» con el botón
bloqueado:
  - «Falta código de respuesta: No hay RE code asignado», con el RE9901 en cada concepto;
  - «🔒 El piloto automático pide intervenir antes de enviar».

LA CAUSA. El botón le pregunta al piloto (`/autopilot/glosa/{id}`) y al control de
calidad (`/glosas/{id}/auditoria`) por la glosa del libro, y la glosa del libro no tiene
escrito propio: los 7 quedaron en sus conceptos. El piloto leía un escrito vacío
(«dictamen corto o vacío») y decía INTERVENIR; el control de calidad buscaba el código
en la glosa del libro.

AHORA.
  - El piloto dice si el escrito de hoy no depende de su confianza (`listo_sin_la_ia`):
    corregido a mano y LISTO (la regla del 30-11) o el texto fijo del motor, LISTO, que
    el piloto mismo pone como «lista para enviar». En la glosa del libro se mira el de
    cada concepto. Con eso, la confianza no bloquea; los hallazgos graves y la zona roja,
    sí.
  - El control de calidad audita el escrito de los conceptos, juntos, con el código de
    respuesta de quien contesta cada uno (`para_auditar`).

Las facturas y los escritos son inventados.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import respuesta_del_concepto as rdc
from app.services import veredicto_guardado as vg
from tests.test_services import test_el_candado_del_85_con_el_escrito_a_mano as _candado
from tests.test_services import test_sanitas_desde_la_bandeja as _sanitas

# La base, el cliente y la función de la página, de las pruebas del candado del 30-11.
db = _candado.db
client = _candado.client
_bloqueos = _candado._bloqueos
_glosa = _candado._glosa
_a_mano = _candado._a_mano

ESCRITO = _candado.ESCRITO
CALIDAD_100 = _candado.CALIDAD_100
TEXTO_FIJO = "texto_fijo"


def _listo(g: GlosaRecord) -> None:
    """El veredicto que deja el análisis: LISTO, sobre el escrito de hoy."""
    vg.guardar(g, SimpleNamespace(bloqueado_para_radicar=False), g.dictamen)


def _no_listo(g: GlosaRecord) -> None:
    vg.guardar(g, SimpleNamespace(bloqueado_para_radicar=True, motivos=["Cita falsa"]), g.dictamen)


def _libro(db, n: int = 3, *, modelos=None, codigos=None) -> tuple[GlosaRecord, list]:
    """La glosa del libro con n conceptos, cada uno contestado por su copia, LISTA."""
    modelos = modelos or [TEXTO_FIJO] * n
    codigos = codigos or ["RE9901"] * n
    libro = _glosa(db, dictamen=None, valor_objetado=0.0, codigo_glosa=None)
    copias = []
    for i in range(n):
        c = ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=_sanitas.FACTURA,
            codigo_glosa="CO0701",
            valor_objetado=1_000.0 + i,
            observacion_eps=f"CO0701 MEDICAMENTO {i}",
            dictamen_html=ESCRITO,
        )
        db.add(c)
        db.commit()
        copia = _glosa(
            db,
            estado=rdc.OCULTA,
            responde_concepto_id=c.id,
            codigo_glosa="CO0701",
            valor_objetado=c.valor_objetado,
            modelo_ia=modelos[i],
            codigo_respuesta=codigos[i],
        )
        _listo(copia)
        copias.append(copia)
    db.commit()
    rdc.poner_al_dia(db, libro)
    db.commit()
    return libro, copias


# ═══════════════════════════════════════════════════════════════════════
#  1 · Quién no depende de la confianza de la IA
# ═══════════════════════════════════════════════════════════════════════


def test_el_libro_con_texto_fijo_en_todos_sus_conceptos(db):
    """El caso de la HUS0000577354."""
    libro, _ = _libro(db, 7)
    assert rdc.listo_sin_la_ia(db, libro) is True
    # La regla del 30-11 sola no lo cubría: nadie corrigió a mano.
    assert rdc.corregido_a_mano_y_listo(db, libro) is False


def test_texto_fijo_y_corregido_a_mano_juntos(db):
    libro, copias = _libro(db, 3)
    copias[1].modelo_ia = "groq/llama-3.3-70b"
    _a_mano(copias[1])
    db.commit()
    assert rdc.listo_sin_la_ia(db, libro) is True


def test_un_concepto_que_escribio_la_ia_lo_frena(db):
    libro, _ = _libro(db, 3, modelos=[TEXTO_FIJO, TEXTO_FIJO, "groq/llama-3.3-70b"])
    assert rdc.listo_sin_la_ia(db, libro) is False


def test_un_concepto_no_listo_lo_frena(db):
    libro, copias = _libro(db, 3)
    _no_listo(copias[0])
    db.commit()
    assert vg.leer(copias[0])["estado"] == vg.NO_LISTO
    assert rdc.listo_sin_la_ia(db, libro) is False


def test_un_concepto_sin_respuesta_lo_frena(db):
    libro, _ = _libro(db, 2)
    db.add(
        ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=_sanitas.FACTURA,
            codigo_glosa="CO0601",
            valor_objetado=500.0,
            observacion_eps="CO0601 DISPOSITIVO SIN RESPUESTA",
        )
    )
    db.commit()
    assert rdc.listo_sin_la_ia(db, libro) is False


def test_el_escrito_que_cambio_despues_lo_frena(db):
    libro, copias = _libro(db, 2)
    copias[0].dictamen = ESCRITO + "<p>OTRO PÁRRAFO</p>"
    db.commit()
    assert vg.leer(copias[0])["estado"] == vg.ESCRITO_CAMBIO
    assert rdc.listo_sin_la_ia(db, libro) is False


def test_la_glosa_sola_de_texto_fijo(db):
    g = _glosa(db, modelo_ia="pre-analisis/texto_fijo/EXTEMPORANEA")
    _listo(g)
    db.commit()
    assert rdc.listo_sin_la_ia(db, g) is True
    h = _glosa(db, modelo_ia="groq/llama-3.3-70b")
    _listo(h)
    db.commit()
    assert rdc.listo_sin_la_ia(db, h) is False


def test_sin_veredicto_no_cuenta(db):
    g = _glosa(db, modelo_ia=TEXTO_FIJO)
    assert vg.leer(g)["estado"] != vg.LISTO
    assert rdc.listo_sin_la_ia(db, g) is False


# ═══════════════════════════════════════════════════════════════════════
#  2 · El candado de la página
# ═══════════════════════════════════════════════════════════════════════


def _piloto(estado: str, confianza: float, *, sin_la_ia: bool = False) -> dict:
    return {
        "estado_autopilot": estado,
        "confianza": confianza,
        "corregido_a_mano_y_listo": False,
        "listo_sin_la_ia": sin_la_ia,
    }


def test_intervenir_no_bloquea_el_texto_fijo_listo(tmp_path):
    assert _bloqueos(CALIDAD_100, _piloto("INTERVENIR", 0.3, sin_la_ia=True), tmp_path) == []
    assert _bloqueos(CALIDAD_100, _piloto("REVISAR", 0.5, sin_la_ia=True), tmp_path) == []


def test_sin_eso_sigue_bloqueando_como_antes(tmp_path):
    b = _bloqueos(CALIDAD_100, _piloto("INTERVENIR", 0.3), tmp_path)
    assert len(b) == 1 and "intervenir antes de enviar" in b[0]


def test_el_hallazgo_grave_bloquea_igual(tmp_path):
    grave = {
        "ok": False,
        "puntaje": 90,
        "hallazgos": [{"severidad": "alta", "titulo": "Cita falsa"}],
    }
    b = _bloqueos(grave, _piloto("INTERVENIR", 0.3, sin_la_ia=True), tmp_path)
    assert b == ["Hallazgo grave del control de calidad: Cita falsa"]


# ═══════════════════════════════════════════════════════════════════════
#  3 · Lo que contestan el piloto y el control de calidad
# ═══════════════════════════════════════════════════════════════════════


def test_el_piloto_lo_dice_para_la_glosa_del_libro(db, client):
    libro, _ = _libro(db, 7)
    r = client.get(f"/autopilot/glosa/{libro.id}")
    assert r.status_code == 200, r.text
    assert r.json()["listo_sin_la_ia"] is True
    assert r.json()["corregido_a_mano_y_listo"] is False


def test_si_no_se_puede_mirar_el_candado_sigue_cerrado(db, client, monkeypatch):
    libro, _ = _libro(db, 2)

    def _revienta(*_a, **_k):
        raise RuntimeError("la base no contestó")

    monkeypatch.setattr(rdc, "listo_sin_la_ia", _revienta)
    r = client.get(f"/autopilot/glosa/{libro.id}")
    assert r.status_code == 200 and r.json()["listo_sin_la_ia"] is False


def _titulos(r) -> list[str]:
    assert r.status_code == 200, r.text
    return [h["titulo"] for h in r.json()["hallazgos"]]


def test_el_control_de_calidad_lee_el_codigo_de_los_conceptos(db, client):
    libro, _ = _libro(db, 7)
    titulos = _titulos(client.get(f"/glosas/{libro.id}/auditoria"))
    assert "Falta código de respuesta" not in titulos
    # Y audita el escrito de los conceptos, no el vacío de la glosa del libro.
    assert "Dictamen vacío" not in titulos


def test_si_un_concepto_no_tiene_codigo_el_aviso_sale(db, client):
    libro, _ = _libro(db, 3, codigos=["RE9901", "", "RE9901"])
    assert "Falta código de respuesta" in _titulos(client.get(f"/glosas/{libro.id}/auditoria"))


def test_la_glosa_sin_conceptos_se_audita_como_siempre(db, client):
    g = _glosa(db, codigo_respuesta="")
    assert "Falta código de respuesta" in _titulos(client.get(f"/glosas/{g.id}/auditoria"))
    assert rdc.para_auditar(db, g) is g
