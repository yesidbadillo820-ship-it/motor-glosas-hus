"""09-10-2026 (batería 71cab92a, N01 y N02): la plantilla de cobertura sin el producto.

La CO-G01 del banco dice «EL ÍTEM FACTURADO CORRESPONDE A UN SERVICIO INCLUIDO EN
EL PLAN DE BENEFICIOS…» y no tiene hueco para el producto. Copiada al pie de la
letra (lo que pide el modo plantilla), el escrito no nombra la cánula ni la
dextrosa que la entidad objeta. El freno «no contesta la objeción» lo dejaba
pasar: lo único que exigía era COBERTURA, palabra que la propia plantilla trae
(«…POR RAZONES DE COBERTURA»).

Ahora, cuando la observación de la entidad no dice nada más que el producto del
renglón (y su presentación), lo que se exige es ese producto: con que el
escrito lo nombre por una de sus palabras basta.

Los textos de glosa son los de la batería (casos inventados, sin pacientes). El
caso real es la c05 de la HUS0000549506 (juego dorado), el mismo renglón
FMQ0899-1 que la batería copió en N01.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.lo_que_pide_la_entidad import (
    el_escrito_contesta,
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
)

RAIZ = Path(__file__).resolve().parents[2]
CASOS: dict[str, dict] = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}
# N01-2 de la batería 71cab92a: la CO-G01 copiada, más el código de la glosa.
PLANTILLA_COPIADA = (
    "ESE HUS NO ACEPTA GLOSA {cod} POR CONCEPTO DE SERVICIO PRESUNTAMENTE NO COBIJADO POR EL "
    "PLAN DE BENEFICIOS, DADO QUE EL ÍTEM FACTURADO CORRESPONDE A UN SERVICIO INCLUIDO EN EL "
    "PLAN DE BENEFICIOS EN SALUD CON CARGO A LA UPC, EXPRESAMENTE REGULADO POR LA RESOLUCIÓN "
    "2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025) DEL MINISTERIO DE SALUD Y "
    "PROTECCIÓN SOCIAL. SI LA OBJECIÓN DE LA ENTIDAD PAGADORA INVOCA UNA EXCLUSIÓN ESPECÍFICA, "
    "CORRESPONDE AL PAGADOR APORTAR LOS FUNDAMENTOS NORMATIVOS Y FÁCTICOS QUE SUSTENTEN DICHA "
    "EXCLUSIÓN, EN APLICACIÓN DEL PRINCIPIO DE CARGA DINÁMICA DE LA PRUEBA. LA LEY 1751 DE 2015 "
    "GARANTIZA LA INTEGRALIDAD DEL DERECHO FUNDAMENTAL A LA SALUD Y PROHÍBE FRAGMENTAR LA "
    "ATENCIÓN POR RAZONES DE COBERTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO "
    "ÍNTEGRO DE LO FACTURADO."
)
PRODUCTO = {"N01": "LA CÁNULA NASAL PARA OXÍGENO NEONATAL", "N02": "LA DEXTROSA AL 10%"}


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_la_plantilla_copiada_sin_el_producto_no_contesta(caso: str) -> None:
    glosa = CASOS[caso]["glosa"]
    escrito = PLANTILLA_COPIADA.format(cod=CASOS[caso]["codigos"][0])
    assert not el_escrito_contesta(escrito, lo_que_echa_de_menos(glosa))


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_la_misma_plantilla_con_el_producto_contesta(caso: str) -> None:
    glosa = CASOS[caso]["glosa"]
    escrito = PLANTILLA_COPIADA.format(cod=CASOS[caso]["codigos"][0]).replace(
        "CORRESPONDE A UN SERVICIO", f"CORRESPONDE A {PRODUCTO[caso]}, SERVICIO"
    )
    assert el_escrito_contesta(escrito, lo_que_echa_de_menos(glosa))


@pytest.mark.parametrize("caso, palabra", [("N01", "CANULA"), ("N02", "DEXTROSA")])
def test_la_ia_recibe_el_producto_como_lo_objetado(caso: str, palabra: str) -> None:
    reclamo = lo_que_echa_de_menos(CASOS[caso]["glosa"])
    assert palabra in reclamo.get("claves", [])
    # El encabezado de la observación es el que abre la «única excepción» del
    # modo plantilla (few_shot_gold): el párrafo corto antes del cierre.
    assert "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in instruccion_para_la_ia(reclamo)


def test_el_papel_real_c05_sin_la_canula_no_contesta() -> None:
    """Caso real (mandamiento 12): c05 de la HUS0000549506, CO0601 FMQ0899-1.

    El papel que salió del motor copia la CO-G01 y nunca dice «cánula»."""
    dorado = json.loads(
        (RAIZ / "tests" / "golden" / "casos_glosas.json").read_text(encoding="utf-8")
    )
    papel = next(
        p for p in dorado["papeles_reales"] if p["id"] == "real_549506_c05_CO0601_FMQ08991"
    )
    texto = papel["texto"]
    escrito = texto[texto.index("ESE HUS NO ACEPTA") : texto.index("ÁREA DE CARTERA")]
    assert not el_escrito_contesta(escrito, lo_que_echa_de_menos(CASOS["N01"]["glosa"]))


@pytest.mark.parametrize(
    "observacion",
    [
        # Nombra el producto y discute la presentación.
        "SE FACTURA DEXTROSA EN BOLSA Y SE ADMINISTRO DEXTROSA EN AMPOLLA",
        # Discute la presentación sin nombrar el producto.
        "SE FACTURA BOLSA Y SE ADMINISTRO AMPOLLA",
    ],
)
def test_si_la_objecion_es_la_presentacion_se_sigue_exigiendo_la_presentacion(
    observacion: str,
) -> None:
    """Revisión del 08-10, sobre el renglón de N02: cuando lo que la entidad
    discute es la presentación, el producto no la reemplaza. Un escrito que
    solo dice «DEXTROSA» no contesta que se administró en ampolla."""
    renglon = CASOS["N02"]["glosa"].split(" - CO0701 SERVICIO SIN COBERTURA")[0]
    reclamo = lo_que_echa_de_menos(f"{renglon} - {observacion}")
    assert "AMPOLLA" in (reclamo.get("claves") or [])
    assert not el_escrito_contesta(
        "ESE HUS NO ACEPTA LA GLOSA CO0701: LA DEXTROSA AL 10% ESTÁ EN EL PLAN DE BENEFICIOS.",
        reclamo,
    )


def test_en_otra_causal_manda_su_formula_como_antes() -> None:
    """Revisión del 09-10: el producto solo se exige en la causal de cobertura.
    En una de autorización con la misma observación, la presentación no es lo
    objetado (N02, 08-10) y manda la fórmula de la causal."""
    glosa = (
        "AU0101 - Falta la autorizacion previa del servicio - CUPS 1982214-2 - DEXTROSA A.D. AL "
        "10% BOLSA X 500ML - Valor objetado: $ 5.100 - AU0101 DEXTROSA AL 10% SOLUCION "
        "INYECTABLE BOLSA POR 500ML"
    )
    reclamo = lo_que_echa_de_menos(glosa)
    assert reclamo.get("origen") != "observacion"
    assert "SOLUCION" not in reclamo.get("claves", [])
    assert "DEXTROSA" not in reclamo.get("claves", [])
