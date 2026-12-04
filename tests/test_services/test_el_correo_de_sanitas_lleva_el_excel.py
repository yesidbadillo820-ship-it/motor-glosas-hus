"""El correo de SANITAS, como el del 03-11-2026 (GI-33-5664-2026), con su Excel lleno (PN-92).

Yesid, 30-11-2026, con el pantallazo de ese correo: «asi se envian los correos a sanitas
y sus remitentes». Asunto «SANITAS_NOTIFICACIÓN RESPUESTA A GLOSA INICIAL <GI>», tres
direcciones, su texto, y dos adjuntos: el Excel de SANITAS lleno (900006037.xlsx) y el
PDF con el GI por nombre (GI-33-5664-2026.pdf).

El motor:
  - arma ese correo con la plantilla (`app/data/correo_de_respuesta_de_glosas.json`);
  - vuelve a llenar el Excel con lo de la Bandeja en el momento de enviar y lo pega
    (`envio_de_la_respuesta._el_excel_de_la_entidad`); sin Excel, con otra factura o a
    medias, no sale nada;
  - guarda el Excel en la carpeta del GI y su huella en «Auditoría».

Y, aparte, el freno que mostró la HUS0000570465 ese día: el Excel (y el archivo de Salud
Total) no se llena con un escrito NO LISTO PARA RADICAR.

Se prueba contra el servidor de correo falso de `tests/correo_falso.py`: nada sale del
equipo. Las facturas, el Excel y los escritos son inventados; las direcciones son las del
correo del 03-11.
"""

from __future__ import annotations

import base64
import email
import email.policy
import io
import json

from openpyxl import load_workbook

from app.models.db import AuditLogRecord, GlosaRecord
from app.services import envio_de_la_respuesta as er
from app.services import sanitas_desde_la_bandeja as sn
from app.services import veredicto_guardado as vg
from app.services.radicacion_entidades import correo_de_respuesta
from tests.test_services import test_el_motor_envia_la_respuesta as _envio
from tests.test_services import test_sanitas_desde_la_bandeja as _sanitas
from tests.test_services.test_el_motor_envia_la_respuesta import GI, USUARIO, YO

# Las mismas de las pruebas del envío: la base, el cliente y el servidor de correo falso.
db = _envio.db
client = _envio.client
correo = _envio.correo

PARA_SANITAS = [
    "glosas@colsanitas.com",
    "glosascuentasmedicas@colsanitas.com",
    "recepcionfecm@fe.epssanitas.com",
]
TEXTO = (
    "SEÑORES\nSANITAS EPS\nDe acuerdo al asunto me permito emitir trámites de respuestas a "
    "GLOSA INICIAL, en documentos adjuntos para su respectiva validación y pertinencia.\n"
    f"Consecutivo: {GI}\nSin otro particular.\nCordialmente"
)


def _libro(db, **kw) -> GlosaRecord:
    libro = _sanitas._libro(db, **kw)
    libro.auditor_email = YO.email
    db.commit()
    return libro


def _adjuntos(datos: bytes) -> dict[str, tuple[str, bytes]]:
    m = email.message_from_bytes(datos, policy=email.policy.default)
    return {
        p.get_filename(): (p.get_content_type(), p.get_payload(decode=True))
        for p in m.walk()
        if p.get_filename()
    }


def _texto(datos: bytes) -> str:
    """El texto como lo lee el programa de correo, sin los fines de renglón del correo
    (CRLF) ni el último salto."""
    m = email.message_from_bytes(datos, policy=email.policy.default)
    crudo = next(
        p.get_payload(decode=True).decode("utf-8")
        for p in m.walk()
        if p.get_content_type() == "text/plain"
    )
    return crudo.replace("\r\n", "\n").rstrip("\n")


def _enviar(client, glosa_id, excel: bytes | None = None, **cuerpo):
    datos = {"consecutivo": GI}
    if excel is not None:
        datos["excel_b64"] = base64.b64encode(excel).decode("ascii")
    datos.update(cuerpo)
    return client.post(f"/glosas/{glosa_id}/enviar-correo", json=datos)


# ═══════════════════════════════════════════════════════════════════════
#  1 · La plantilla es la del correo del 03-11
# ═══════════════════════════════════════════════════════════════════════


def test_la_plantilla_de_sanitas_es_la_del_correo_del_03_11():
    cr = correo_de_respuesta(["ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S"], ["800251440"])
    assert cr["origen"] == "PLANTILLA" and cr["por_confirmar"] is False
    assert cr["para"] == PARA_SANITAS
    assert cr["asunto"] == "SANITAS_NOTIFICACIÓN RESPUESTA A GLOSA INICIAL {gi}"
    assert er.con_los_datos(cr["texto"], GI, "", 0, 0) == TEXTO
    assert (cr["nombre_del_pdf"], cr["excel"]) == ("{gi}.pdf", "900006037.xlsx")
    assert "GI-33-5664-2026" in cr["fuente"]
    # Por el nombre también, y COLSANITAS (medicina prepagada) es otra entidad.
    assert correo_de_respuesta(["EPS SANITAS S.A.S."], [])["entidad"] == "SANITAS"
    otra = correo_de_respuesta(["COLSANITAS MEDICINA PREPAGADA"], [])
    assert otra is None or otra["entidad"] != "SANITAS"


def test_el_correo_lleva_el_pdf_con_el_gi_y_el_excel():
    cr = correo_de_respuesta(["EPS SANITAS S.A.S."], ["800251440"])
    glosa = _envio._glosa_simple(factura=_sanitas.FACTURA)
    excel = b"PK\x03\x04 un excel"
    c = er.armar_el_correo(
        cr,
        glosa,
        GI,
        b"%PDF-1.4 respuesta",
        "glosasydevoluciones@hus.gov.co",
        prueba=False,
        otros=[("900006037.xlsx", excel, er.TIPO_XLSX)],
    )
    m = email.message_from_bytes(c.eml, policy=email.policy.default)
    assert m["Subject"] == f"SANITAS_NOTIFICACIÓN RESPUESTA A GLOSA INICIAL {GI}"
    assert _texto(c.eml) == TEXTO
    adjuntos = _adjuntos(c.eml)
    assert list(adjuntos) == [f"{GI}.pdf", "900006037.xlsx"]
    assert adjuntos[f"{GI}.pdf"][0] == "application/pdf"
    assert adjuntos["900006037.xlsx"] == (er.TIPO_XLSX, excel)
    # FAMISANAR sigue con el número de la factura por nombre (P-160).
    fam = correo_de_respuesta(["FAMISANAR EPS"], ["830003564-7"])
    c2 = er.armar_el_correo(fam, glosa, GI, b"%PDF", "x@hus.gov.co", prueba=False)
    assert list(_adjuntos(c2.eml)) == [f"{_sanitas.FACTURA}.pdf"]


# ═══════════════════════════════════════════════════════════════════════
#  2 · El envío desde «Marcar radicada»
# ═══════════════════════════════════════════════════════════════════════


def test_sin_el_excel_no_sale_nada(client, db, correo):
    libro = _libro(db)
    r = _enviar(client, libro.id, prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "SIN_EXCEL"
    assert "El Excel para SANITAS" in r.json()["detail"]["mensaje"]
    assert correo.recibidos == []


def test_la_prueba_lleva_el_excel_lleno_y_el_pdf_con_el_gi(client, db, correo):
    libro = _libro(db)
    r = _enviar(client, libro.id, _sanitas._excel(), prueba=True)
    assert r.status_code == 200, r.text
    assert [x["para"] for x in correo.recibidos] == [[USUARIO]]
    adjuntos = _adjuntos(correo.recibidos[0]["datos"])
    assert list(adjuntos) == [f"{GI}.pdf", "900006037.xlsx"]
    ws, col = _sanitas._hoja(adjuntos["900006037.xlsx"][1])
    for fila, (_servicio, valor) in zip(ws.iter_rows(min_row=2), _sanitas.RENGLONES):
        assert fila[col["ACEPTA"]].value == 0
        assert fila[col["NO_ACEPTA"]].value == int(valor)
        assert fila[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value == _sanitas.ESCRITO
    db.refresh(libro)
    assert libro.numero_radicado is None  # la prueba no toca la glosa


def test_de_verdad_sale_a_las_tres_y_el_excel_queda_en_la_carpeta(client, db, correo, tmp_path):
    libro = _libro(db)
    r = _enviar(client, libro.id, _sanitas._excel())
    assert r.status_code == 200, r.text
    assert [x["para"] for x in correo.recibidos] == [PARA_SANITAS]
    enviado = correo.recibidos[0]["datos"]
    assert _texto(enviado) == TEXTO
    lleno = _adjuntos(enviado)["900006037.xlsx"][1]
    # La carpeta del GI guarda el mismo Excel que salió.
    soportes = {p.name: p for p in (tmp_path / "carpetas_gi" / GI / "SOPORTES").iterdir()}
    excel = [p for n, p in soportes.items() if n.endswith("900006037.xlsx")]
    assert len(excel) == 1 and excel[0].read_bytes() == lleno
    # Y «Auditoría» dice su huella.
    detalle = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.registro_id == libro.id, AuditLogRecord.accion == er.ACCION_REAL)
        .one()
        .detalle
    )
    assert f"Adjunto: 900006037.xlsx (SHA-256 {er.huella(lleno)})" in detalle
    assert f"Adjunto: {GI}.pdf" in detalle
    db.refresh(libro)
    assert libro.numero_radicado == GI


def test_el_excel_de_otra_factura_no_sale(client, db, correo):
    libro = _libro(db)
    r = _enviar(client, libro.id, _sanitas._excel(factura="HUS777777"), prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_DE_OTRA_FACTURA"
    assert correo.recibidos == []


def test_un_excel_con_facturas_de_mas_no_sale(client, db, correo):
    """El motor envía una factura por correo: un Excel con otra más no se manda a medias."""
    libro = _libro(db)
    wb = load_workbook(io.BytesIO(_sanitas._excel()))
    ws = wb.worksheets[0]
    col = {c.value: c.column for c in ws[1]}
    fila = [c.value for c in ws[2]]
    fila[col["NUMERO DE FACTURA"] - 1] = "HUS777777"
    ws.append(fila)
    salida = io.BytesIO()
    wb.save(salida)
    r = _enviar(client, libro.id, salida.getvalue(), prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_CON_OTRAS"
    assert "HUS777777" in r.json()["detail"]["mensaje"]


def test_a_medias_no_sale(client, db, correo):
    """En la prueba, el escrito NO LISTO no frena (como en el resto del envío), pero el
    Excel con un renglón sin respuesta no se llena, y el correo no sale."""
    libro = _libro(db, sin_respuesta=("HEMOGRAMA",))
    r = _enviar(client, libro.id, _sanitas._excel(), prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_A_MEDIAS"
    assert "no tiene respuesta" in r.json()["detail"]["mensaje"]
    assert correo.recibidos == []


def test_lo_que_no_es_un_excel_no_sale(client, db, correo):
    libro = _libro(db)
    r = _enviar(client, libro.id, b"esto no es un Excel", prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "EXCEL_MALO"
    r = client.post(
        f"/glosas/{libro.id}/enviar-correo",
        json={"consecutivo": GI, "prueba": True, "excel_b64": "no-es-base64!"},
    )
    assert r.status_code == 400


def test_el_paquete_de_sanitas_no_sale_sin_el_excel(client, db, correo):
    """«Radicar respuestas por entidad» no tiene dónde subir el Excel: lo dice."""
    libro = _libro(db)
    r = client.post(
        "/radicacion/entidades/enviar-correo",
        json={"glosa_ids": [libro.id], "consecutivo": GI, "prueba": True},
    )
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "SIN_EXCEL"
    assert correo.recibidos == []


# ═══════════════════════════════════════════════════════════════════════
#  3 · El escrito NO LISTO no va en el Excel (HUS0000570465, 30-11)
# ═══════════════════════════════════════════════════════════════════════


def _no_listo(db, libro, motivo="Afirma lo que dice un documento que no se aportó"):
    """Como la HUS0000570465: el escrito de los conceptos quedó NO LISTO."""
    for copia in db.query(GlosaRecord).filter(GlosaRecord.responde_concepto_id.isnot(None)):
        copia.veredicto_radicar = vg.NO_LISTO
        copia.veredicto_motivos = json.dumps([motivo], ensure_ascii=False)
        copia.veredicto_huella = vg.huella(copia.dictamen)
    db.commit()
    from app.services import respuesta_del_concepto as rdc

    rdc.poner_al_dia(db, libro)
    db.commit()
    db.refresh(libro)
    assert vg.leer(libro)["estado"] == vg.NO_LISTO


def test_el_excel_no_se_llena_con_un_escrito_no_listo(db):
    libro = _libro(db)
    _no_listo(db, libro)
    salida = sn.armar(db, _sanitas._excel())
    assert salida["excel"] is None and salida["llenados"] == 0
    motivo = salida["facturas"][0]["problemas"][0]["motivo"]
    assert motivo.startswith("el escrito está NO LISTO PARA RADICAR")
    assert "corríjalo en la Bandeja" in motivo
    # Solo la prueba del correo al buzón lo deja pasar, como el resto del envío.
    assert sn.armar(db, _sanitas._excel(), frenar=False)["excel"] is not None


def test_y_de_verdad_tampoco_sale_el_correo(client, db, correo):
    libro = _libro(db)
    _no_listo(db, libro)
    r = _enviar(client, libro.id, _sanitas._excel())
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "NO_LISTO"
    assert correo.recibidos == []


def test_revisar_no_guarda_nada(db):
    """«Revisar qué va» solo lee: el freno no deja un veredicto nuevo en la base."""
    libro = _libro(db)
    antes = (libro.veredicto_radicar, libro.veredicto_en)
    sn.armar(db, _sanitas._excel())
    db.refresh(libro)
    assert (libro.veredicto_radicar, libro.veredicto_en) == antes
