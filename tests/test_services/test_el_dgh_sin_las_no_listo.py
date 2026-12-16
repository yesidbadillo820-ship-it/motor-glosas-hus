"""P-98: el Excel del DGH deja por fuera las glosas que el motor dejó NO LISTO, y avisa
(09-12-2026).

`/exportar/dgh` no las filtraba con ningún motivo: una glosa frenada, por ejemplo una
partición por dosis sin confirmar, salía con su código y su plata tal como estaban.
Yesid, G-73: «R: de acuerdo con las 54»; lo que se propuso: dejarlas por fuera y avisar,
como ya decidió para el Excel radicable (PN-74). Las glosas son inventadas.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.services import veredicto_guardado
from app.services.exportar_dgh import generar_filas_dgh, motivos_de_no_listo
from tests.test_services import test_la_marca_sin_fecha_no_llega_al_dgh as _base

db = _base.db
LIMPIO = _base._LIMPIO
INDEX = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _calificada(factura: str, estado: str, motivos: list[str], escrito_cambio: bool = False):
    g = _base._glosa(factura, LIMPIO)
    g.veredicto_radicar = estado
    g.veredicto_motivos = json.dumps(motivos, ensure_ascii=False)
    g.veredicto_huella = veredicto_guardado.huella(g.dictamen + (" otro" if escrito_cambio else ""))
    return g


def test_la_no_listo_no_va_y_queda_anotada_con_su_motivo(db):
    mala = _calificada("HUS0000990101", "NO_LISTO", ["La partición por dosis no está confirmada."])
    buena = _calificada("HUS0000990102", "LISTO", [])
    db.add_all([mala, buena])
    db.commit()
    fuera: list[dict] = []
    filas = generar_filas_dgh(db, [mala, buena], fuera=fuera)
    assert [f["FacturaCartera.Factura"] for f in filas] == ["HUS0000990102"]
    assert fuera == [
        {
            "factura": "HUS0000990101",
            "glosa_id": mala.id,
            "marcas": ["El motor la dejó NO LISTO: La partición por dosis no está confirmada."],
        }
    ]


def test_sin_calificar_o_con_el_escrito_cambiado_va_como_antes(db):
    """La vieja que nunca se calificó, y la que cambió de escrito después de que la
    calificaron: ese veredicto ya no es del escrito de hoy."""
    vieja = _base._glosa("HUS0000990103", LIMPIO)
    cambiada = _calificada("HUS0000990104", "NO_LISTO", ["algo"], escrito_cambio=True)
    db.add_all([vieja, cambiada])
    db.commit()
    fuera: list[dict] = []
    filas = generar_filas_dgh(db, [vieja, cambiada], fuera=fuera)
    assert {f["FacturaCartera.Factura"] for f in filas} == {"HUS0000990103", "HUS0000990104"}
    assert fuera == []


def test_sin_motivos_escritos_lo_dice_igual():
    g = _calificada("HUS0000990105", "NO_LISTO", [])
    assert motivos_de_no_listo(g) == ["El motor la dejó NO LISTO."]


def test_la_pantalla_dice_por_que():
    i = INDEX.index("toast('Formato DGH listo, pero incompleto',")
    aviso = INDEX[i : i + 400]
    assert "el motor las dejó NO LISTO" in aviso
