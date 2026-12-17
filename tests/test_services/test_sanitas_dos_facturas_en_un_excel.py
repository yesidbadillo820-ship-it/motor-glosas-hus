"""SANITAS: las facturas del mismo Excel salen en un solo correo (17-12-2026, HUS0000585496).

El 900006037.xlsx que mandó SANITAS ese día trae 56 renglones de dos facturas: 39 de la
HUS585496 y 17 de la HUS581265. El motor no lo enviaba: «Ese Excel trae también la
HUS581265… Bájelo lleno y envíe el correo usted». Yesid no acepta el camino a mano.

Se prueba que:
1. desde la ventana de una, las dos facturas del Excel salen en UN correo, con el GI, un
   PDF por factura y el Excel lleno de las dos, y las dos quedan radicadas;
2. si la otra factura no está en la Bandeja, o le falta respuesta, no sale nada y se dice
   cuál;
3. «Enviar igual» (G-79) también vale para el Excel: con el escrito NO LISTO y la
   decisión del gestor, el Excel se llena y sale;
4. el motor lee del Excel qué facturas trae;
5. la ventana avisa que las facturas del mismo Excel salen juntas, y ofrece «enviar
   igual» cuando el freno es un NO LISTO.

Contra el servidor de correo falso: nada sale del equipo. Todo es inventado.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.models.db import AuditLogRecord, GlosaRecord
from app.services import envio_de_la_respuesta as er
from app.services import sanitas_desde_la_bandeja as sn
from tests.test_services import test_el_correo_de_sanitas_lleva_el_excel as _c
from tests.test_services import test_sanitas_desde_la_bandeja as _sanitas
from tests.test_services.test_el_motor_envia_la_respuesta import GI

# La base, el cliente y el servidor de correo falso de las pruebas del correo de SANITAS.
db = _c.db
client = _c.client
correo = _c.correo

OTRA = "HUS0000990302"
RAIZ = Path(__file__).resolve().parents[2]


def _libro_de(db, factura: str, **kw) -> GlosaRecord:
    """La glosa del libro de otra factura de SANITAS, con los mismos renglones. Solo se
    cambia el número de la factura del ayudante, y se devuelve enseguida: el resto de lo
    que preparan los fixtures (el buzón falso) queda como estaba."""
    antes = _sanitas.FACTURA
    _sanitas.FACTURA = factura
    try:
        return _c._libro(db, **kw)
    finally:
        _sanitas.FACTURA = antes


def _excel_de_las_dos() -> bytes:
    """Como el 900006037.xlsx del 17-12: los renglones de las dos facturas, juntos."""
    wb = load_workbook(io.BytesIO(_sanitas._excel(factura="HUS990301")))
    ws = wb.worksheets[0]
    otra = load_workbook(io.BytesIO(_sanitas._excel(factura="HUS990302"))).worksheets[0]
    for fila in otra.iter_rows(min_row=2, values_only=True):
        ws.append(list(fila))
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


# ═══════════════════════════════════════════════════════════════════════
#  1 · Las dos facturas del Excel, en un solo correo
# ═══════════════════════════════════════════════════════════════════════


def test_las_dos_salen_en_un_correo_con_el_excel_lleno_de_las_dos(client, db, correo):
    una = _c._libro(db)
    otra = _libro_de(db, OTRA)
    r = _c._enviar(client, una.id, _excel_de_las_dos())
    assert r.status_code == 200, r.text
    assert len(correo.recibidos) == 1, "Un solo correo."
    assert [x["para"] for x in correo.recibidos] == [_c.PARA_SANITAS]
    adjuntos = _c._adjuntos(correo.recibidos[0]["datos"])
    # Con dos facturas, cada PDF lleva el número de su factura: no pueden llamarse igual.
    assert sorted(adjuntos) == sorted([f"{_sanitas.FACTURA}.pdf", f"{OTRA}.pdf", "900006037.xlsx"])
    ws, col = _sanitas._hoja(adjuntos["900006037.xlsx"][1])
    filas = list(ws.iter_rows(min_row=2))
    assert len(filas) == 6
    for fila in filas:
        assert fila[col["ACEPTA"]].value == 0
        assert fila[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value == _sanitas.ESCRITO
    for g in (una, otra):
        db.refresh(g)
        assert g.numero_radicado == GI, g.factura


def test_la_prueba_al_buzon_tambien_lleva_las_dos(client, db, correo):
    una = _c._libro(db)
    otra = _libro_de(db, OTRA)
    r = _c._enviar(client, una.id, _excel_de_las_dos(), prueba=True)
    assert r.status_code == 200, r.text
    adjuntos = _c._adjuntos(correo.recibidos[0]["datos"])
    assert f"{OTRA}.pdf" in adjuntos and "900006037.xlsx" in adjuntos
    for g in (una, otra):
        db.refresh(g)
        assert g.numero_radicado is None, "La prueba no toca las glosas."


# ═══════════════════════════════════════════════════════════════════════
#  2 · La otra factura tiene que estar en la Bandeja y contestada
# ═══════════════════════════════════════════════════════════════════════


def test_si_la_otra_no_esta_en_la_bandeja_no_sale_nada(client, db, correo):
    una = _c._libro(db)
    r = _c._enviar(client, una.id, _excel_de_las_dos(), prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_CON_OTRAS"
    mensaje = r.json()["detail"]["mensaje"]
    assert "HUS990302" in mensaje and "importe y conteste" in mensaje
    assert "envíe el correo usted" not in mensaje, "El motor no manda a hacerlo a mano."
    assert correo.recibidos == []


def test_si_a_la_otra_le_falta_respuesta_se_dice_cual(client, db, correo):
    una = _c._libro(db)
    _libro_de(db, OTRA, sin_respuesta=("HEMOGRAMA",))
    r = _c._enviar(client, una.id, _excel_de_las_dos(), prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_A_MEDIAS"
    assert OTRA in r.json()["detail"]["mensaje"]
    assert correo.recibidos == []


# ═══════════════════════════════════════════════════════════════════════
#  3 · «Enviar igual» también llena el Excel (G-79)
# ═══════════════════════════════════════════════════════════════════════


def test_enviar_igual_llena_el_excel_aunque_el_escrito_este_no_listo(client, db, correo):
    libro = _c._libro(db)
    _c._no_listo(db, libro)
    r = _c._enviar(client, libro.id, _sanitas._excel(), aunque_no_listo=True)
    assert r.status_code == 200, r.text
    adjuntos = _c._adjuntos(correo.recibidos[0]["datos"])
    ws, col = _sanitas._hoja(adjuntos["900006037.xlsx"][1])
    assert all(
        fila[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value == _sanitas.ESCRITO
        for fila in ws.iter_rows(min_row=2)
    )
    db.refresh(libro)
    assert libro.numero_radicado == GI
    assert "por decisión de" in (libro.radicado_observacion or "")
    acciones = [
        a.accion for a in db.query(AuditLogRecord).filter(AuditLogRecord.registro_id == libro.id)
    ]
    assert "ENVIADA_NO_LISTA_POR_DECISION_DEL_GESTOR" in acciones


def test_sin_la_decision_el_no_listo_sigue_frenando(client, db, correo):
    libro = _c._libro(db)
    _c._no_listo(db, libro)
    r = _c._enviar(client, libro.id, _sanitas._excel())
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "NO_LISTO"
    assert correo.recibidos == []


# ═══════════════════════════════════════════════════════════════════════
#  4 · Qué facturas trae el Excel
# ═══════════════════════════════════════════════════════════════════════


def test_las_facturas_del_excel_en_su_orden_y_sin_repetir():
    assert sn.facturas_del_excel(_excel_de_las_dos()) == ["990301", "990302"]
    assert sn.facturas_del_excel(_sanitas._excel()) == ["990301"]


def test_lo_que_no_es_el_excel_de_sanitas():
    with pytest.raises(sn.ExcelMalo):
        sn.facturas_del_excel(b"esto no es un Excel")


def test_la_que_no_es_de_sanitas_va_sola(db):
    """Solo SANITAS manda su Excel: con otra entidad no se agrega nada."""
    una = _c._libro(db)
    una.eps = "FAMISANAR EPS"
    db.commit()
    assert er._con_las_otras_del_excel(db, una, _excel_de_las_dos(), None) == [una]


# ═══════════════════════════════════════════════════════════════════════
#  5 · La ventana
# ═══════════════════════════════════════════════════════════════════════


def test_la_ventana_avisa_que_salen_juntas_y_ofrece_enviar_igual():
    js = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
    assert "trae otras facturas de " in js
    assert "quedan radicadas con el mismo GI" in js
    assert "motivo === 'NO_LISTO'" in js and "¿Enviarlo igual?" in js


# ═══════════════════════════════════════════════════════════════════════
#  6 · La factura contestada en DGH va en el Excel como vino (HUS581265)
# ═══════════════════════════════════════════════════════════════════════

TEXTO_DGH = "ESE HUS NO ACEPTA GLOSA: RESPUESTA DADA EN DGH EL 04-12-2026."


def _con_la_otra_respondida(*, menos: int = 0) -> bytes:
    """El Excel de las dos, con los renglones de la HUS990302 ya respondidos (como los
    deja `sanitas_con_la_respuesta_de_dgh`). `menos`: cuántos quedan sin responder."""
    wb = load_workbook(io.BytesIO(_excel_de_las_dos()))
    ws = wb.worksheets[0]
    col = {c.value: c.column - 1 for c in ws[1]}
    de_la_otra = [
        f for f in ws.iter_rows(min_row=2) if "990302" in str(f[col["NUMERO DE FACTURA"]].value)
    ]
    for fila in de_la_otra[menos:]:
        fila[col["ACEPTA"]].value = 0
        fila[col["NO_ACEPTA"]].value = int(fila[col["VALOR GLOSADO GLOSA"]].value)
        fila[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value = TEXTO_DGH
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def test_la_contestada_en_dgh_sale_en_el_excel_sin_estar_en_la_bandeja(client, db, correo):
    una = _c._libro(db)
    r = _c._enviar(client, una.id, _con_la_otra_respondida())
    assert r.status_code == 200, r.text
    assert len(correo.recibidos) == 1
    adjuntos = _c._adjuntos(correo.recibidos[0]["datos"])
    # Su PDF no va (no se contestó en el motor); su respuesta va en el Excel.
    assert f"{OTRA}.pdf" not in adjuntos and "900006037.xlsx" in adjuntos
    ws, col = _sanitas._hoja(adjuntos["900006037.xlsx"][1])
    respuesta = {
        str(f[col["NUMERO DE FACTURA"]].value): f[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value
        for f in ws.iter_rows(min_row=2)
    }
    assert respuesta == {"HUS990301": _sanitas.ESCRITO, "HUS990302": TEXTO_DGH}
    db.refresh(una)
    assert una.numero_radicado == GI


def test_la_que_esta_en_la_bandeja_sale_con_su_pdf_aunque_el_excel_la_traiga_contestada(
    client, db, correo
):
    """Así salieron el 17-12-2026 la HUS0000581265 y la HUS0000585496 (GI-33-5785-2026):
    las dos en la Bandeja, con todos sus renglones ya contestados en el Excel. Van las dos en
    el correo, con su PDF, quedan radicadas con el mismo GI, y sus renglones van como
    vinieron: el motor no los pisa."""
    una = _c._libro(db)
    otra = _libro_de(db, OTRA)
    r = _c._enviar(client, una.id, _con_la_otra_respondida())
    assert r.status_code == 200, r.text
    adjuntos = _c._adjuntos(correo.recibidos[0]["datos"])
    assert f"{OTRA}.pdf" in adjuntos
    ws, col = _sanitas._hoja(adjuntos["900006037.xlsx"][1])
    respuesta = {
        str(f[col["NUMERO DE FACTURA"]].value): f[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value
        for f in ws.iter_rows(min_row=2)
    }
    assert respuesta == {"HUS990301": _sanitas.ESCRITO, "HUS990302": TEXTO_DGH}
    for g in (una, otra):
        db.refresh(g)
        assert g.numero_radicado == GI, g.factura
    assert er._con_las_otras_del_excel(db, una, _con_la_otra_respondida(), None) == [una, otra]


def test_con_un_renglon_por_responder_la_otra_sigue_necesitando_la_bandeja(client, db, correo):
    una = _c._libro(db)
    r = _c._enviar(client, una.id, _con_la_otra_respondida(menos=1), prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_CON_OTRAS"
    assert correo.recibidos == []


def test_armar_da_por_completa_la_que_ya_trae_sus_respuestas(db):
    _c._libro(db)
    salida = sn.armar(db, _con_la_otra_respondida())
    assert salida["excel"] is not None
    otra = next(f for f in salida["facturas"] if f["numero"] == "990302")
    assert otra["glosa_id"] is None and otra["completa"] and otra["incluida"]
    assert otra["ya_traian_respuesta"] == otra["registros"] == 3


def test_revisar_que_va_dice_que_la_de_dgh_va_como_vino():
    """«🔎 Revisar qué va» no dice «0 con la respuesta de la Bandeja» de la que no tiene
    nada de la Bandeja: dice que va como vino."""
    js = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
    assert "x.ya_traian_respuesta >= x.registros" in js
    assert "va en el archivo como vino" in js
