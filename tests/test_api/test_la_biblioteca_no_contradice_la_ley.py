"""La biblioteca de normas no contradice la ley que el motor ya tiene transcrita.

27-10-2026, revisión de «Consulta Normativa». El índice de la pantalla decía:
- «Ley 1438 de 2011 — Art. 56 · Plazo para formular glosas — máximo 30 días
  calendario»;
- «Art. 57 · Carga dinámica de la prueba — plazo respuesta glosa 20 días hábiles».
El corpus verificado del motor (`normativa_completa`, transcrito del PDF oficial)
dice otra cosa: el Art. 56 es «Pagos a los prestadores de servicios de salud» y
el Art. 57 es «Trámite de glosas» —la entidad formula dentro de 20 días hábiles y
el prestador responde dentro de 15—.

11-11-2026 (P-119). La lista aparte se retiró: la biblioteca busca ahora en ese
mismo corpus (`app/services/biblioteca_normas.py`). Ya no hay dos fuentes que
puedan contradecirse; estas pruebas cuidan que siga siendo así.
"""

from __future__ import annotations

from app.api.routers import consulta_normativa as cn
from app.services import biblioteca_normas
from app.services.normativa_completa import _TODAS_LAS_NORMAS


def _articulo(pregunta: str) -> dict:
    return biblioteca_normas.buscar(pregunta)["resultados"][0]


def test_la_lista_sin_verificar_ya_no_existe():
    assert not hasattr(cn, "CATALOGO_NORMAS")
    assert not hasattr(cn, "_buscar_normas")


def test_el_art_57_es_el_tramite_de_glosas():
    oficial = _TODAS_LAS_NORMAS["LEY 1438 DE 2011"]["articulos"]["57"]
    r = _articulo("¿qué dice el Art. 57 de la Ley 1438?")
    assert (r["norma"], r["articulo"]) == ("Ley 1438 de 2011", "57")
    assert r["titulo"] == oficial["titulo"] == "Trámite de glosas"
    assert r["texto"] == oficial["texto"] and r["texto_es_literal"] is True
    assert "veinte (20) días hábiles" in r["texto"] and "quince (15) días hábiles" in r["texto"]
    assert "Carga dinámica" not in r["titulo"]


def test_el_art_56_son_los_pagos():
    oficial = _TODAS_LAS_NORMAS["LEY 1438 DE 2011"]["articulos"]["56"]
    r = _articulo("artículo 56 de la ley 1438 de 2011")
    assert r["articulo"] == "56"
    assert r["titulo"] == oficial["titulo"]
    assert "30 días calendario" not in r["titulo"] + r["texto"]


def test_el_numero_del_articulo_cuenta():
    for pregunta in (
        "¿qué dice el Art. 57 de la Ley 1438?",
        "¿Cuál es el plazo del Art. 57 de la Ley 1438?",
        "ley 1438 de 2011 artículo 57",
    ):
        primero = _articulo(pregunta)
        assert (primero["norma"], primero["articulo"]) == ("Ley 1438 de 2011", "57"), pregunta


def test_la_respuesta_dice_que_son_las_normas_del_motor():
    r = cn.consultar_biblioteca(
        cn.ConsultaNormativaInput(pregunta="glosas plazo"), current_user=None
    )
    assert "las normas que usa el motor" in r["aviso"]
    assert "no está verificada" not in r["aviso"]
    cuenta = biblioteca_normas.resumen()
    assert f"{cuenta['normas']} normas" in r["aviso"]
    vacia = cn.consultar_biblioteca(cn.ConsultaNormativaInput(pregunta=" "), current_user=None)
    assert vacia["resultados"] == [] and vacia["total_encontrados"] == 0
