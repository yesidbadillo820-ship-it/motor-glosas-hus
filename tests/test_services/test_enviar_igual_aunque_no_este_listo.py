"""G-79: el motor envía la respuesta aunque el escrito esté NO LISTO, si el gestor lo decide.

17-12-2026, HUS0000578311 de FAMISANAR ($ 47.875.403, vence ese día): los 129 conceptos
(882 renglones) tenían respuesta, con $ 0 aceptado, pero algunos escritos quedaron NO LISTO y
el botón «Enviar a FAMISANAR» estaba apagado. Yesid: «SI ESTAN MAL QUE ESTE MAL ESA MERDA
ASI LAS VOY A ENVIAR», y cuando se le dijo que la mandara él mismo con copiar y pegar: «QUE
HP LE DIJE DE LOS PUTOS CAMINOS FACILES». El que envía es el motor.

- Con `aunque_no_listo` el motor envía, la deja radicada con el GI y anota en la
  radicación y en la auditoría que salió NO LISTO por decisión del gestor.
- Sin ella, el NO LISTO sigue frenando, como antes.
- La decisión no salta lo demás: el borrador del piloto sin liberar y lo ya radicado.
"""

from __future__ import annotations

from pathlib import Path

from tests.test_services.test_el_motor_envia_la_respuesta import (  # noqa: F401
    ESCRITO,
    GI,
    PARA_FAMISANAR,
    _acciones,
    _enviar,
    _nueva_glosa,
    client,
    correo,
    db,
)

RAIZ = Path(__file__).resolve().parents[2]


def _no_lista(db):  # noqa: F811
    from app.services.veredicto_guardado import huella

    return _nueva_glosa(db, veredicto_radicar="NO_LISTO", veredicto_huella=huella(ESCRITO))


def test_sale_si_el_gestor_lo_decide_y_queda_anotado(client, db, correo):  # noqa: F811
    g = _no_lista(db)
    r = _enviar(client, g.id, aunque_no_listo=True)
    assert r.status_code == 200, r.text
    assert [x["para"] for x in correo.recibidos] == [PARA_FAMISANAR]
    db.refresh(g)
    assert g.numero_radicado == GI
    assert "Se envió con el escrito NO LISTO PARA RADICAR por decisión de" in (
        g.radicado_observacion or ""
    )
    assert "ENVIADA_NO_LISTA_POR_DECISION_DEL_GESTOR" in _acciones(db, g.id)


def test_sin_la_decision_el_no_listo_sigue_frenando(client, db, correo):  # noqa: F811
    g = _no_lista(db)
    r = _enviar(client, g.id)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "NO_LISTO"
    assert "envíelo igual si usted así lo decide" in r.json()["detail"]["mensaje"]
    assert correo.recibidos == []


def test_la_decision_no_salta_el_borrador_del_piloto(client, db, correo):  # noqa: F811
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    g = _nueva_glosa(db, workflow_state=ESTADO_CUARENTENA)
    r = _enviar(client, g.id, aunque_no_listo=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "BORRADOR"
    assert correo.recibidos == []


def test_la_decision_no_salta_lo_ya_radicado(client, db, correo):  # noqa: F811
    g = _no_lista(db)
    assert _enviar(client, g.id, aunque_no_listo=True).status_code == 200
    otra = _enviar(client, g.id, aunque_no_listo=True)
    assert otra.status_code == 409 and otra.json()["detail"]["motivo"] == "YA_RADICADA"
    assert len(correo.recibidos) == 1


def test_un_escrito_listo_no_dice_que_salio_no_listo(client, db, correo):  # noqa: F811
    g = _nueva_glosa(db)
    assert _enviar(client, g.id, aunque_no_listo=True).status_code == 200
    db.refresh(g)
    assert "NO LISTO" not in (g.radicado_observacion or "")
    assert "ENVIADA_NO_LISTA_POR_DECISION_DEL_GESTOR" not in _acciones(db, g.id)


def test_la_ventana_trae_enviar_igual_y_lo_pide_al_servidor():
    """La ventana de «Marcar radicada»: con el escrito NO LISTO, el botón «Enviar igual a
    la entidad», que pregunta antes y manda `aunque_no_listo` al servidor."""
    js = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
    assert 'data-aunque-no-listo="1">Enviar igual a ' in js
    assert "real && noListo && !borrador && !sinRevisar" in js
    assert "if (aunqueNoListo) cuerpo.aunque_no_listo = true;" in js
    assert "Usted decide enviarlo así: queda anotado que fue decisión suya." in js
