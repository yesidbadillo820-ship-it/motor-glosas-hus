"""Sin la fórmula del 30-09, el escrito queda NO LISTO (P-186, PN-77, 23-11-2026).

Yesid, 23-11-2026, a la pregunta P-186: «NO LISTO (Recomendado)».

En el cobro doble y en la diferencia de cantidades, el escrito debe decir qué hará el
hospital si se confirma lo que precisa la entidad («…EL HOSPITAL VERIFICARÁ EL REGISTRO
… Y, SI SE CONFIRMA…, RECONOCE ESE VALOR»). Si no la trae, el motor se la pide a la IA
una vez. Hasta el 23-11, si seguía sin ella salía LISTO con REVISAR, y en las corridas
de la batería «al límite» los 13 escritos que se quedaron sin la fórmula estaban mal.
Ahora queda NO LISTO, con su recuadro rojo, cuando no se leyó ningún registro. No se
cambia el texto del escrito.

Los escritos son los de la IA de verdad en la batería «al límite»
(`escritos_de_la_bateria_al_limite_4.py`), corridos por el motor con una IA de
mentira que contesta siempre lo mismo (`_motor`, sin gastar nada).
"""

from __future__ import annotations

import pytest

from app.services import glosa_service as gs
from tests.test_services.escritos_de_la_bateria_al_limite_4 import ESCRITOS
from tests.test_services.test_la_cuarta_corrida_de_la_bateria_al_limite import (
    _con_la_oracion,
    _correr,
    _glosa,
)

# 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»). La fórmula ya
# no ofrece reconocer el valor: el hospital verificará el registro y lo pondrá a disposición
# de la entidad en la mesa de conciliación. El escrito que todavía lo ofrece también frena.
_MOTIVO = (
    "No dice que el hospital verificará el registro y lo pondrá a disposición en la mesa de "
    "conciliación, o le ofrece reconocer el valor a la entidad"
)
_TITULO = "EL ESCRITO NO DICE QUE EL HOSPITAL VERIFICARÁ EL REGISTRO"


def test_el_l002_sin_la_formula_queda_no_listo(monkeypatch):
    """«NO SE HA PODIDO CONFIRMAR LA SUPUESTA DUPLICIDAD…»: no niega con una forma que
    el freno conozca y no dice qué hará el hospital. Antes salía LISTO con REVISAR."""
    escrito = ESCRITOS["L002"]
    assert not gs.trae_la_formula_del_auditor(escrito)
    assert gs.donde_niega_la_duplicidad(escrito) is None
    r, recibido = _correr(monkeypatch, "L002", [escrito])
    # El motor se la pidió a la IA, y la IA contestó lo mismo.
    assert len(recibido) >= 2
    assert r.bloqueado_para_radicar
    assert _MOTIVO in (r.motivos_bloqueo or [])
    assert _TITULO in r.dictamen
    # El recuadro trae la oración que falta, para copiarla.
    oracion = gs.oracion_de_la_formula(_glosa("L002"), "FA2702")
    assert oracion.startswith("EL HOSPITAL VERIFICARÁ") and f"«{oracion}»" in r.dictamen
    assert r.accion_ia == "REVISAR"


def test_con_la_formula_no_lo_frena(monkeypatch):
    """El mismo caso con la oración dictada: sale LISTO con REVISAR, como antes."""
    r, _recibido = _correr(monkeypatch, "L002", [_con_la_oracion("L002")])
    assert not r.bloqueado_para_radicar
    assert _TITULO not in r.dictamen
    assert r.accion_ia == "REVISAR"


@pytest.mark.parametrize("caso", ["L004", "L005", "L006", "L007"])
def test_los_que_traen_la_formula_de_antes_ahora_quedan_no_listo(monkeypatch, caso):
    """Ofrecen reconocer el valor (la fórmula del 30-09): desde el 26-11-2026 frenan."""
    r, _recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
    assert gs.ofrece_reconocer_el_valor(ESCRITOS[caso])
    assert r.bloqueado_para_radicar
    assert _MOTIVO in (r.motivos_bloqueo or [])
    assert _TITULO in r.dictamen


def test_la_marca_es_un_defecto_y_no_un_dato_que_falta():
    """Lo completa quien corrige el escrito, no el auditor con un dato."""
    from app.services.marcas_de_bloqueo import separar_datos_y_defectos

    defectos, datos = separar_datos_y_defectos([_MOTIVO])
    assert defectos == [_MOTIVO] and datos == []
