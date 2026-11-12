"""«Copiar texto» y las descargas en texto llevan solo el escrito (12-11-2026).

Prueba y error de «Analizar glosa», punto 2
(`bitacora/2026-11-11_1734_prueba-y-error-de-analizar-glosa-a-fondo.md`).
Se copió el resultado y se leyó el portapapeles: detrás del escrito iban
«⛔ NO RADICAR TODAVÍA… este documento argumenta, pero no prueba»,
«⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD», con los flancos
por los que la entidad lo tumbaría, y la nota «Verificar antes de radicar
ante la EPS». Con ese botón el gestor pega la respuesta en el portal.

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import nota_del_pie
from app.utils.html_a_texto import escrito_para_la_entidad

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE TARIFAS.\n\n"
    "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)

# El dictamen como lo deja el motor: la tabla, el escrito, un recuadro para el
# auditor, la nota del pie y, detrás, los avisos sueltos.
DICTAMEN = f"""<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th><th>CÓDIGO RESPUESTA</th></tr>
<tr><td>TA0201</td><td>$ 25.000</td><td>RE9602</td></tr></table>
<div style="background:#f8fafc;">
  <h4>ARGUMENTACIÓN JURÍDICA</h4>
  <div style="font-size:12px;white-space:pre-wrap;">{ARGUMENTO}</div>
</div>
<div style="border:1px solid #f59e0b;"><b>⚠ RELACIÓN DE SOPORTES — POR VERIFICAR</b>
No se encontró el expediente. Antes de radicarlo, anexe la relación real de lo aportado.</div>
<div style="margin-top:15px;padding:12px;background:#fef2f2;">
    <b>Nota:</b> {nota_del_pie.SIN_IA}
</div>

⛔ NO RADICAR TODAVÍA: para responder una glosa TA0201 hace falta la factura electrónica. Este documento argumenta, pero no prueba.

⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD. Estos son los flancos por los que la entidad lo tumbaría:
   · una norma citada para algo que no dice: abro el artículo."""

LO_QUE_NO_SALE = (
    "NO RADICAR TODAVÍA",
    "argumenta, pero no prueba",
    "LÉALO COMO EL AUDITOR",
    "lo tumbaría",
    "POR VERIFICAR",
    "anexe la relación real",
    "Verificar antes de radicar",
    "Nota:",
)


def _solo_el_escrito(texto: str) -> None:
    assert "ESE HUS NO ACEPTA LA GLOSA TA0201" in texto
    assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in texto
    for aviso in LO_QUE_NO_SALE:
        assert aviso not in texto, f"se coló «{aviso}»"


class TestElLimpiador:
    def test_el_dictamen_de_la_prueba_trae_los_avisos(self):
        """Sin esto, las demás no probarían nada."""
        for aviso in LO_QUE_NO_SALE:
            assert aviso in DICTAMEN

    def test_deja_el_escrito_y_quita_lo_que_es_para_el_gestor(self):
        texto = escrito_para_la_entidad(DICTAMEN)
        _solo_el_escrito(texto)
        assert "CÓDIGO GLOSA: TA0201" in texto

    def test_conserva_los_renglones_del_escrito(self):
        texto = escrito_para_la_entidad(DICTAMEN)
        assert "DE TARIFAS.\n\nEN ESE ORDEN DE IDEAS" in texto

    def test_la_nota_con_ia_y_la_vieja_tambien_se_quitan(self):
        for nota in (nota_del_pie.CON_IA, "Generado con IA. Verificar antes de radicar."):
            html = f"<p>EL ESCRITO.</p><div><b>Nota:</b> {nota}</div>"
            assert escrito_para_la_entidad(html) == "EL ESCRITO."

    def test_la_nota_de_cada_causal(self):
        """Una glosa de dos códigos trae dos notas: se quitan las dos y no el texto."""
        html = (
            f"<div>PRIMERA CAUSAL.</div><div><b>Nota:</b> {nota_del_pie.CON_IA}</div>"
            f"<div>SEGUNDA CAUSAL.</div><div><b>Nota:</b> {nota_del_pie.SIN_IA}</div>"
        )
        texto = escrito_para_la_entidad(html)
        assert "PRIMERA CAUSAL." in texto and "SEGUNDA CAUSAL." in texto
        assert "Nota" not in texto

    def test_un_escrito_que_habla_de_una_nota_no_se_recorta(self):
        html = "<p>SE ANEXA LA NOTA: CRÉDITO 123. Nota: la entidad no la descontó.</p>"
        assert "la entidad no la descontó" in escrito_para_la_entidad(html)

    def test_vacio_y_texto_que_ya_es_plano(self):
        assert escrito_para_la_entidad("") == ""
        assert escrito_para_la_entidad(None) == ""
        assert escrito_para_la_entidad("ya es texto") == "ya es texto"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="consulta@ejemplo.test", rol="VIEWER", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _glosa(db) -> GlosaRecord:
    g = GlosaRecord(
        eps="ENTIDAD FICTICIA A",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=25_000,
        etapa="RESPUESTA",
        estado="RESPONDIDA",
        factura="HUS0000996003",
        dictamen=DICTAMEN,
        creado_en=ahora_utc(),
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


class TestLaRutaDelBoton:
    def test_devuelve_solo_el_escrito_y_dice_que_quito_avisos(self, client):
        r = client.post("/analizar/escrito-para-copiar", json={"dictamen_html": DICTAMEN})
        assert r.status_code == 200, r.text
        d = r.json()
        _solo_el_escrito(d["texto"])
        assert d["se_quitaron_avisos"] is True

    def test_un_escrito_sin_avisos_pasa_igual(self, client):
        r = client.post(
            "/analizar/escrito-para-copiar", json={"dictamen_html": "<p>EL ESCRITO.</p>"}
        )
        assert r.json() == {"texto": "EL ESCRITO.", "se_quitaron_avisos": False}

    def test_sin_dictamen_devuelve_vacio(self, client):
        r = client.post("/analizar/escrito-para-copiar", json={})
        assert r.status_code == 200 and r.json()["texto"] == ""

    def test_pide_sesion(self, db_session):
        from app.main import app

        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        try:
            with TestClient(app) as c:
                r = c.post("/analizar/escrito-para-copiar", json={"dictamen_html": "<p>x</p>"})
            assert r.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestLasDescargasEnTexto:
    def test_el_txt(self, client, db_session):
        g = _glosa(db_session)
        r = client.get(f"/glosas/{g.id}/dictamen.txt")
        assert r.status_code == 200
        _solo_el_escrito(r.text)

    def test_el_md_que_el_centro_documental_ofrece_para_pegar_en_portales(self, client, db_session):
        g = _glosa(db_session)
        r = client.get(f"/glosas/{g.id}/dictamen.md")
        assert r.status_code == 200
        _solo_el_escrito(r.text)
