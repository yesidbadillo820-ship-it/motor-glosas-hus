"""FAMISANAR por correo: el motor dice cómo se manda, y el paquete lleva el PDF bueno (25-11-2026).

Yesid, 25-11-2026: «famisanar es radicar ya y por correo al dia de hoy la IA que nos tiene
que decir respecto a esto». Lo que se encontró:

1. «Radicar respuestas por entidad» decía «Por correo» y nada más: la ficha de entidades
   no trae las direcciones. Ahora el motor da a quién, el asunto con el GI, el texto y los
   adjuntos (`app/data/correo_de_respuesta_de_glosas.json`, P-160).
2. El paquete de esa pantalla (`/glosas/lote/pdf-zip`) armaba el PDF con el dictamen de
   la glosa del libro. En la HUS0000577566 ese dictamen era el viejo del 17-11, con todos
   los códigos en $ 435.000 y la cláusula SEXTA; las respuestas de los 44 conceptos no
   iban. La Bandeja sí bajaba el de los conceptos (PN-82). Ahora los dos bajan el mismo.
3. El PDF de la factura se llamaba `respuesta-consolidada-HUS….pdf`; FAMISANAR lo
   recibe como `HUS….pdf` (P-160), y así va también en la carpeta del GI (OT-10).

Las facturas y los valores son inventados.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pdfplumber
import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import radicacion_entidades as R
from tests.test_services.test_la_misma_glosa_se_contesta_una_vez import (  # noqa: F401
    FACTURA,
    _analizar,
    _conceptos,
    _escrito,
    db,
    libro,
)

RAIZ = Path(__file__).resolve().parents[2]
ESCRITO_VIEJO = "<p>ESE HUS NO ACEPTA LA GLOSA. ESCRITO VIEJO DE LA GLOSA DEL LIBRO DEL 17-11.</p>"


# ═══════════════════════════════════════════════════════════════════════
#  1 · Cómo se manda el correo
# ═══════════════════════════════════════════════════════════════════════


class TestElCorreoDeRespuesta:
    @pytest.mark.parametrize(
        "nombres,nits",
        [
            (["FAMISANAR EPS"], []),
            (["EPS FAMISANAR S.A.S."], []),
            (["ENTIDAD PROMOTORA DE SALUD"], ["830003564-7"]),
        ],
        ids=["por_el_nombre", "por_el_nombre_largo", "por_el_nit"],
    )
    def test_famisanar_como_lo_mostro_yesid(self, nombres, nits):
        c = R.correo_de_respuesta(nombres, nits)
        assert c is not None
        assert c["para"] == [
            "respuestaglosas@famisanar.com.co",
            "auditoriactasintra@famisanar.com.co",
            "respaldo.glosas@famisanar.com.co",
            "notificacion.glosas@famisanar.com.co",
        ]
        assert c["asunto"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR {gi}"
        assert "a las glosas iniciales de las facturas {facturas} ({gi})" in c["texto"]
        assert "Valor glosado: {glosado}. Valor aceptado: {aceptado}." in c["texto"]
        assert "HUS0000568718.pdf" in c["adjuntos"] and "sin .zip" in c["adjuntos"]

    def test_otra_entidad_no_recibe_el_de_famisanar(self):
        assert R.correo_de_respuesta(["NUEVA EPS"], ["900156264"]) is None

    def test_la_pantalla_lo_recibe_en_la_lista_y_en_el_detalle(self, db):  # noqa: F811
        """El canal es uno solo: lo que dice la lista lo dice el detalle."""
        from app.core.tz import ahora_utc
        from app.models.db import GlosaRecord

        db.add(
            GlosaRecord(
                eps="FAMISANAR EPS",
                tercero_nombre="EPS FAMISANAR S.A.S.",
                tercero_nit="830003564-7",
                factura="HUS0000999966",
                codigo_glosa="TA0201",
                valor_objetado=523009,
                etapa="INICIAL",
                estado="RADICADA",
                workflow_state="RADICADA",
                creado_en=ahora_utc(),
            )
        )
        db.commit()
        coord = UsuarioRecord(
            id=1, email="coord@hus.gov.co", nombre="Coord", rol="COORDINADOR", activo=1
        )
        canal = R.lote(db, coord, "FAMISANAR EPS", "todas")["canal"]
        assert canal["modo"] == "CORREO"
        assert canal["correo_de_respuesta"]["entidad"] == "FAMISANAR"
        assert R.canal_de("NUEVA EPS")["correo_de_respuesta"] is None

    def test_el_dato_no_lleva_claves(self):
        """Solo direcciones públicas, el asunto y el texto: el buzón es el del gestor."""
        datos = json.loads(
            (RAIZ / "app" / "data" / "correo_de_respuesta_de_glosas.json").read_text(
                encoding="utf-8"
            )
        )
        # PN-92 (SANITAS): el nombre del PDF y el Excel que va pegado; tampoco son claves.
        # 30-11-2026 (SALUD MIA): la plataforma donde se contesta cuando el correo es solo
        # para cuando no deja; tampoco es una clave.
        # 09-12-2026 (P-269): el texto en singular, para cuando va una sola factura.
        permitidos = {
            "entidad", "nombres", "nit", "etapa", "desde", "para", "asunto", "texto",
            "adjuntos", "fuente", "nombre_del_pdf", "excel", "solo_si_la_plataforma_no_deja",
            "texto_una_factura",
        }  # fmt: skip
        for e in datos["entidades"]:
            assert set(e) <= permitidos, set(e) - permitidos
        assert datos["_meta"]["fuente"].startswith("docs/DECISIONES_DEL_AUDITOR.md")


# ═══════════════════════════════════════════════════════════════════════
#  2 · El paquete lleva el PDF de la Bandeja
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture
def client(db):  # noqa: F811 — la base de la glosa del libro
    from app.api.deps import get_usuario_actual
    from app.main import app

    yo = UsuarioRecord(
        id=7, email="gestor@prueba.local", nombre="GESTOR", rol="COORDINADOR", activo=1
    )
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: yo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def contestada(db, libro):  # noqa: F811
    """La glosa del libro con el escrito viejo y sus cuatro conceptos contestados."""
    libro.dictamen = ESCRITO_VIEJO
    db.commit()
    for i, c in enumerate(_conceptos(db, libro)):
        _analizar(
            db,
            c,
            _escrito(f"DEL CONCEPTO {i + 1}"),
            texto=f"CO0701 - RENGLON {i + 1}",
            valor=c.valor_objetado,
        )
    db.refresh(libro)
    return libro


def _texto_del_pdf(contenido: bytes) -> str:
    with pdfplumber.open(io.BytesIO(contenido)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


class TestElPaquete:
    def test_la_bandeja_baja_el_de_los_conceptos_con_el_nombre_de_la_factura(
        self, client, contestada
    ):
        r = client.get(f"/glosas/{contestada.id}/dictamen.pdf")
        assert r.status_code == 200, r.text
        assert f'filename="{FACTURA}.pdf"' in r.headers["content-disposition"]
        texto = _texto_del_pdf(r.content)
        assert "DEL CONCEPTO 1" in texto and "ESCRITO VIEJO" not in texto

    def test_el_paquete_lleva_el_mismo_pdf(self, client, contestada):
        """Antes: `respuesta_glosa_<factura>_<id>.pdf`, con el escrito viejo del libro."""
        r = client.get(f"/glosas/lote/pdf-zip?ids={contestada.id}")
        assert r.status_code == 200, r.text
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        assert f"{FACTURA}.pdf" in zf.namelist()
        texto = _texto_del_pdf(zf.read(f"{FACTURA}.pdf"))
        assert "DEL CONCEPTO 1" in texto and "DEL CONCEPTO 4" in texto
        assert "ESCRITO VIEJO" not in texto
        directo = client.get(f"/glosas/{contestada.id}/dictamen.pdf")
        assert _texto_del_pdf(directo.content).count("DEL CONCEPTO") == texto.count("DEL CONCEPTO")


# ═══════════════════════════════════════════════════════════════════════
#  3 · La pantalla
# ═══════════════════════════════════════════════════════════════════════

PANTALLA = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")


def test_la_pantalla_muestra_el_correo_con_los_datos():
    # 26-11-2026 (PN-87): con el GI del día y lo que hace falta para enviarlo y volver a
    # abrir la entidad.
    # 30-11-2026: también la de plataforma que tiene correo para cuando no deja (SALUD MIA).
    assert (
        "(conCorreo(c) ? correoHtml(c.correo_de_respuesta, listas, d.gi_del_dia) : '')" in PANTALLA
    )
    assert "prenderElCorreo(div, c.correo_de_respuesta, listas, cont, ent)" in PANTALLA
    # 26-11-2026: el molde lo comparte con «Marcar radicada» de la Bandeja.
    assert "V2.correoConLosDatos(plantilla, gi, lasFacturas(listas)" in PANTALLA
    base = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
    for pieza in ("{gi}", "{facturas}", "{glosado}", "{aceptado}"):
        assert "split('" + pieza + "')" in base, pieza
    assert "Lo pone usted: el motor no lo inventa." in PANTALLA
