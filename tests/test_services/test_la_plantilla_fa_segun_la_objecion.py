"""La plantilla FA según lo que objeta la entidad (aprobado el 30-09-2026).

La batería de prueba de la IA encontró nueve escritos que contestaban una glosa
FA con la plantilla FA-G01 del banco, palabra por palabra:

    «ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTOS DEFECTOS FORMALES EN LA
     FACTURACIÓN, DADO QUE LA FACTURA ELECTRÓNICA DE VENTA FUE EXPEDIDA EN
     ESTRICTO CUMPLIMIENTO: (I) ARTÍCULO 617 DEL ESTATUTO TRIBUTARIO…»

cuando la entidad objetaba otra cosa: diez ampollas facturadas y seis
administradas (B19), curaciones de más (B11), consulta y procedimiento el mismo
día (B14), dos ecografías con un solo informe (B18). Las diez plantillas FA del
banco hablan de la forma de la factura, la radicación, los RIPS, los términos o
el debido proceso; ninguna de cantidades ni de cobro doble. En esas objeciones
ya no se sirven, y la IA contesta con la estructura del módulo FA. En una
objeción de forma (el CUFE, la DIAN, los RIPS) todo sigue igual.

Las glosas son las de la batería, inventadas y sin pacientes.
"""

from __future__ import annotations

import pytest

from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

B11 = (
    "FA0101 - DIFERENCIA EN CANTIDADES FACTURADAS DE CURACIONES - CUPS 869500 - CURACION DE "
    "HERIDA - Valor objetado: $ 52.000"
)
B14 = (
    "FA0801 - SE GLOSA POR FACTURAR CONSULTA Y PROCEDIMIENTO EL MISMO DIA - CUPS 890201 - "
    "CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA - Valor objetado: $ 68.300"
)
B18 = (
    "FA0801 - SE FACTURAN 2 ECOGRAFIAS ABDOMINALES TOTALES CUPS 881302 EL MISMO DIA Y A LA "
    "MISMA HORA, SOLO HAY UN INFORME DE LECTURA - Valor objetado: $ 92.400"
)
B19 = (
    "FA0201 - SE FACTURAN 10 AMPOLLAS DE DIPIRONA 1 G, LA HOJA DE ADMINISTRACION DE "
    "MEDICAMENTOS REGISTRA 6 - CUM 19932871-01 - Valor objetado: $ 14.400"
)
DE_FORMA = (
    "FA0401 - LA FACTURA ELECTRONICA NO TIENE EL CUFE VALIDADO POR LA DIAN - Valor objetado: "
    "$ 420.000"
)
FORMAL = "PRESUNTOS DEFECTOS FORMALES"


@pytest.mark.parametrize(
    "codigo, texto, no_es_de_forma",
    [
        ("FA0101", B11, True),
        ("FA0801", B14, True),
        ("FA0801", B18, True),
        ("FA0201", B19, True),
        # La cantidad manda aunque nombre el RIPS de paso.
        ("FA0701", "FA0701 - LA CANTIDAD FACTURADA NO COINCIDE CON EL RIPS", True),
        ("FA0401", DE_FORMA, False),
        ("FA2701", "FA2701 - RIPS CON ERRORES DE ESTRUCTURA", False),
        # Sin descripción, manda el Manual Único: FA0801 es «diferencias con las
        # cantidades facturadas».
        ("FA0801", "FA0801 - Valor objetado: $ 10.000", True),
        # Solo la familia FA.
        ("TA0801", "TA0801 - CANTIDAD DE SESIONES", False),
        # Sin el texto de la glosa no se sabe qué objeta: como antes.
        ("FA0801", "", False),
    ],
)
def test_que_objeta_la_entidad(codigo, texto, no_es_de_forma):
    from app.services.few_shot_gold import objecion_fa_que_no_es_de_forma

    assert objecion_fa_que_no_es_de_forma(codigo, texto) is no_es_de_forma


def _banco(Sesion, codigo: str, texto: str) -> list[str]:
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        ejemplos = obtener_ejemplos_gold(db, "NUEVA EPS", codigo, texto_glosa=texto)
    finally:
        db.close()
    return [e["argumento"] for e in ejemplos if e["fuente"] == "BANCO_HUS"]


@pytest.mark.parametrize("codigo, texto", [("FA0101", B11), ("FA0801", B18), ("FA0201", B19)])
def test_a_cantidades_y_cobro_doble_no_se_les_sirve_el_banco_fa(banco_hus, codigo, texto):
    assert _banco(banco_hus, codigo, texto) == []


def test_a_una_objecion_de_forma_si(banco_hus):
    ejemplos = _banco(banco_hus, "FA0401", DE_FORMA)
    assert any(FORMAL in e for e in ejemplos)


def test_la_pantalla_y_el_lote_tampoco(banco_hus):
    """`obtener_few_shot` es la que usan la pantalla de análisis y el lote."""
    from app.api.routers.plantillas_gold import obtener_few_shot

    db = banco_hus()
    try:
        con_texto = obtener_few_shot(db, eps="NUEVA EPS", codigo_glosa="FA0201", texto_glosa=B19)
        de_forma = obtener_few_shot(
            db, eps="NUEVA EPS", codigo_glosa="FA0401", texto_glosa=DE_FORMA
        )
        # `/sugerencias` (la lista para el gestor) no manda texto: sigue igual.
        sin_texto = obtener_few_shot(db, eps="NUEVA EPS", codigo_glosa="FA0201")
    finally:
        db.close()
    assert con_texto == []
    assert de_forma and all(p.codigo_glosa.startswith("FA-G") for p in de_forma)
    assert sin_texto and all(p.codigo_glosa.startswith("FA-G") for p in sin_texto)


@pytest.mark.asyncio
async def test_el_prompt_del_caso_b19(monkeypatch, banco_hus):
    system, user = await _prompts_del_motor(monkeypatch, banco_hus, "NUEVA EPS", B19)
    assert FORMAL not in user and FORMAL not in system
    assert "PLANTILLA BASE" not in user
    # La de forma, sin soportes, ni llega a la IA: el motor se abstiene (no hay
    # factura ni RIPS a la vista). Su control va arriba, con el banco directo.
