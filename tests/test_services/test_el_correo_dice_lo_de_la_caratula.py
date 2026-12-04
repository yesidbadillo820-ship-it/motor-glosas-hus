"""El correo de la respuesta dice las cifras de la carátula del PDF que lleva (26-11-2026).

La prueba del envío desde el buzón (PN-85) con la HUS0000577566 mostró el riesgo. El correo
tomaba «Valor glosado» y «Valor aceptado» de la ficha de la glosa del libro, y el PDF
pegado los suma concepto por concepto (MG-27). Si un concepto acepta plata, el correo
diría «Valor aceptado: $ 0» y su PDF otra cifra. Ahora las tres partes salen de la misma
cuenta (`respuesta_del_concepto.valores_del_papel`):
- el correo que envía el motor;
- el que muestra la ventana de «Marcar radicada» para copiar;
- la carátula del GI.

La factura y los valores son inventados.
"""

from __future__ import annotations

import email
import email.policy
import io
import re

import pdfplumber
import pytest

from app.models.db import UsuarioRecord
from app.services import carpeta_del_gi as cg
from app.services import envio_de_la_respuesta as er
from app.services import respuesta_del_concepto as rdc
from app.services.bandeja_glosas import ficha
from app.services.pdf_radicable import pdf_radicable
from tests.correo_falso import CLAVE, USUARIO, ServidorDeCorreoFalso
from tests.test_services.test_la_misma_glosa_se_contesta_una_vez import (  # noqa: F401
    _analizar,
    _conceptos,
    _escrito,
    db,
    libro,
)

GI = "GI-33-5799-2026"
YO = UsuarioRecord(id=7, email="gestor@prueba.local", nombre="GESTOR", rol="COORDINADOR", activo=1)


@pytest.fixture
def contestada(db, libro):  # noqa: F811
    """La glosa del libro (4 conceptos, $ 95.000), contestada concepto por concepto, de
    FAMISANAR, y con $ 10.000 aceptados en el primer concepto."""
    for i, c in enumerate(_conceptos(db, libro)):
        _analizar(
            db,
            c,
            _escrito(f"DEL CONCEPTO {i + 1}"),
            texto=f"CO0701 - RENGLON {i + 1}",
            valor=c.valor_objetado,
        )
    libro.eps = "FAMISANAR EPS"
    libro.tercero_nombre = "EPS FAMISANAR S.A.S."
    libro.tercero_nit = "830003564-7"
    libro.valor_aceptado = 0
    primero = rdc.glosa_que_lo_contesta(db, _conceptos(db, libro)[0])
    primero.valor_aceptado = 10000
    db.commit()
    db.refresh(libro)
    return libro


def _texto_pdf(datos: bytes) -> str:
    with pdfplumber.open(io.BytesIO(datos)) as doc:
        return re.sub(r"\s+", " ", "\n".join(p.extract_text() or "" for p in doc.pages))


def test_la_cuenta_es_la_de_los_conceptos(db, contestada):  # noqa: F811
    v = rdc.valores_del_papel(db, contestada)
    assert (v.objetado, v.aceptado, v.sin_responder, v.por_conceptos) == (
        95000.0,
        10000.0,
        0.0,
        True,
    )
    # La ficha de la glosa del libro no lo sabe: por eso el correo no puede salir de ahí.
    assert float(contestada.valor_aceptado or 0) == 0.0


def test_la_caratula_del_pdf_dice_lo_mismo(db, contestada):  # noqa: F811
    texto = _texto_pdf(pdf_radicable(db, contestada)[0])
    assert "Valor aceptado $ 10.000" in texto
    assert "Valor no aceptado $ 85.000" in texto


def test_el_correo_que_envia_el_motor_dice_las_cifras_del_pdf(db, contestada, tmp_path):  # noqa: F811
    with ServidorDeCorreoFalso(tmp_path) as s:
        b = er.Buzon(USUARIO, CLAVE, "real", "127.0.0.1", s.puerto)
        er.enviar_la_respuesta(
            db, contestada, YO, GI, prueba=True, buzon=b, contexto_ssl=s.contexto_ssl()
        )
    m = email.message_from_bytes(s.recibidos[0]["datos"], policy=email.policy.default)
    texto = next(p.get_content() for p in m.walk() if p.get_content_type() == "text/plain")
    assert "Valor glosado: $ 95.000. Valor aceptado: $ 10.000." in texto
    adjunto = next(p.get_payload(decode=True) for p in m.walk() if p.get_filename())
    assert "Valor aceptado $ 10.000" in _texto_pdf(adjunto)


def test_la_ventana_recibe_las_cifras_del_pdf(db, contestada):  # noqa: F811
    cr = ficha(db, YO, contestada.id)["correo_de_respuesta"]
    assert cr["entidad"] == "FAMISANAR"
    assert cr["valores"] == {"glosado": 95000.0, "aceptado": 10000.0}


def test_la_caratula_del_gi_usa_la_misma_cuenta(db, contestada):  # noqa: F811
    filas = cg.filas_del_gi(db, GI, contestada)
    assert [(f.objetado, f.aceptado, f.sin_responder) for f in filas] == [(95000.0, 10000.0, 0.0)]


def test_una_glosa_sin_conceptos_sigue_con_lo_de_la_ficha(db, libro):  # noqa: F811
    """Sin conceptos contestados, la cuenta es la de la glosa, como antes."""
    libro.valor_aceptado = 2500
    db.commit()
    v = rdc.valores_del_papel(db, libro)
    assert (v.objetado, v.aceptado, v.por_conceptos) == (95000.0, 2500.0, False)


# ─── «Radicar respuestas por entidad» (Yesid, 26-11-2026: «arregle lo de radicar
#     respuestas por entidad») ───────────────────────────────────────────────


def _lote_de_famisanar(db, glosa):  # noqa: F811
    from app.services.bandeja_glosas import _entidad
    from app.services.radicacion_entidades import lote

    return lote(db, YO, _entidad(glosa), "todas")


def test_el_paquete_trae_las_cifras_de_la_caratula_de_cada_pdf(db, contestada):  # noqa: F811
    contestada.veredicto_radicar = "LISTO"
    db.commit()
    listas = _lote_de_famisanar(db, contestada)["listas"]
    fila = next(f for f in listas if f["id"] == contestada.id)
    assert fila["papel"] == {"glosado": 95000.0, "aceptado": 10000.0}
    # Lo de la ficha sigue igual en su sitio: la tabla no cambia.
    assert (fila["valor"], fila["aceptado"]) == (95000.0, 0.0)


def test_una_glosa_sin_conceptos_lleva_lo_de_su_ficha_sin_consultar_mas(db):  # noqa: F811
    from sqlalchemy import event

    from app.models.db import GlosaRecord
    from app.services.radicacion_entidades import _papeles

    glosas = []
    for i in range(20):
        g = GlosaRecord(
            eps="FAMISANAR EPS", tercero_nit="830003564-7", factura=f"HUS00009988{i:02d}",
            codigo_glosa="TA0201", valor_objetado=1000 * (i + 1), valor_aceptado=100,
            etapa="INICIAL", estado="RADICADA", workflow_state="RADICADA", veredicto_radicar="LISTO",
            dictamen="<p>ESE HUS NO ACEPTA LA GLOSA.</p>",
        )  # fmt: skip
        db.add(g)
        glosas.append(g)
    db.commit()
    # Como las trae `lote`: recién leídas de la base (no vencidas por el commit).
    glosas = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.factura.like("HUS00009988%"))
        .order_by(GlosaRecord.factura)
        .all()
    )
    consultas = []
    motor = db.get_bind()

    def contar(*_a, **_k):
        consultas.append(1)

    event.listen(motor, "before_cursor_execute", contar)
    try:
        papeles = _papeles(db, glosas)
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert len(consultas) == 1, "una sola consulta para saber cuáles tienen conceptos"
    assert papeles[4] == {"glosado": 5000.0, "aceptado": 100.0}


def test_la_pantalla_suma_las_cifras_de_la_caratula():
    from pathlib import Path

    pantalla = (
        Path(__file__).resolve().parents[2] / "static" / "v2" / "v2-radicacion.js"
    ).read_text(encoding="utf-8")
    i = pantalla.index("function conLosDatos(")
    f = pantalla[i : pantalla.index("\n  }\n", i)]
    assert "var p = g.papel || { glosado: g.valor, aceptado: g.aceptado };" in f
    assert "glosado += Number(p.glosado) || 0;" in f and "aceptado += Number(p.aceptado) || 0;" in f
