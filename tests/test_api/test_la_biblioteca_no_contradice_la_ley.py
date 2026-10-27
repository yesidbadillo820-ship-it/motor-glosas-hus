"""La biblioteca de normas no contradice la ley que el motor ya tiene transcrita.

27-10-2026, revisión de «Consulta Normativa». El índice de la pantalla decía:
- «Ley 1438 de 2011 — Art. 56 · Plazo para formular glosas — máximo 30 días
  calendario»;
- «Art. 57 · Carga dinámica de la prueba — plazo respuesta glosa 20 días hábiles».
El corpus verificado del motor (`normativa_completa`, transcrito del PDF oficial)
dice otra cosa: el Art. 56 es «Pagos a los prestadores de servicios de salud» y
el Art. 57 es «Trámite de glosas» —la entidad formula dentro de 20 días hábiles y
el prestador responde dentro de 15—. El botón de ejemplo «Plazos Art. 57» le
mostraba al auditor los títulos errados.

Y «¿qué dice el Art. 57 de la Ley 1438?», la pregunta del propio ejemplo, perdía
el «57» (por tener dos cifras) y devolvía primero el Art. 105.

La lista sigue sin verificarse norma por norma (lo dice su propio código desde el
26-08); la pantalla ahora lo avisa. Retirarla o no es decisión de Yesid.
"""

from __future__ import annotations

from app.api.routers import consulta_normativa as cn


def _entrada(nombre: str) -> dict:
    return next(n for n in cn.CATALOGO_NORMAS if n["nombre"] == nombre)


def test_el_art_57_es_el_tramite_de_glosas():
    from app.services.normativa_completa import _TODAS_LAS_NORMAS

    oficial = _TODAS_LAS_NORMAS["LEY 1438 DE 2011"]["articulos"]["57"]
    e = _entrada("Ley 1438 de 2011 — Art. 57")
    assert e["titulo"].startswith(oficial["titulo"])
    assert "15 días hábiles" in e["titulo"] and "20 días hábiles" in e["titulo"]
    assert "Carga dinámica" not in e["titulo"]


def test_el_art_56_son_los_pagos():
    from app.services.normativa_completa import _TODAS_LAS_NORMAS

    oficial = _TODAS_LAS_NORMAS["LEY 1438 DE 2011"]["articulos"]["56"]
    e = _entrada("Ley 1438 de 2011 — Art. 56")
    assert e["titulo"].startswith(oficial["titulo"])
    assert "30 días calendario" not in e["titulo"]


def test_el_numero_del_articulo_cuenta():
    for pregunta in (
        "¿qué dice el Art. 57 de la Ley 1438?",
        "¿Cuál es el plazo del Art. 57 de la Ley 1438?",
    ):
        primero = cn._buscar_normas(pregunta)[0]
        assert primero["norma"] == "Ley 1438 de 2011 — Art. 57", (pregunta, primero)


def test_la_respuesta_avisa_que_la_lista_no_esta_verificada():
    from app.api.routers.consulta_normativa import ConsultaNormativaInput

    r = cn.consultar_biblioteca(ConsultaNormativaInput(pregunta="glosas plazo"), current_user=None)
    assert "no está verificada" in r["aviso"]
    vacia = cn.consultar_biblioteca(ConsultaNormativaInput(pregunta=" "), current_user=None)
    assert vacia["resultados"] == []
