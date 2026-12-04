"""La marca «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)» no llega a lo que se radica.

19-11-2026, lote del Dispensario `RTA_GLOSA_DISPENSARIO.xlsx`, confirmado en el
DGH: nueve respuestas decían «EL CONTRATO Y LA TARIFA SE DECLARAN NO AFIRMAR
(FALTA LA FECHA DEL SERVICIO).» Fallaban dos cosas, y Yesid escogió arreglar las
dos («Los dos (Recomendado)»):

(a) La IA copiaba la marca porque se la daban como dato del caso: los renglones
    Contrato, Vigencia y Tarifa del BLOQUE 1 la traían, y la orden decía «en
    <contrato> y <tarifa> escribe…». También el perfil de estilo de las Fuerzas
    Militares la nombraba. Ahora esos renglones llevan una raya y las casillas
    se piden vacías.
(b) El motor ya dejaba ese escrito NO LISTO («⛔ EL ESCRITO TRAE INSTRUCCIONES
    DEL MOTOR»), pero el Excel para DGH le quitaba el recuadro y lo exportaba
    igual, sin aviso. Ahora esa glosa no va, y la descarga dice cuál.

Las glosas son inventadas, sin pacientes reales. El texto de la respuesta es el
del lote real, recortado: no trae datos del paciente.
"""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from json import loads
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services.exportar_dgh import generar_filas_dgh, instrucciones_del_motor
from app.services.glosa_ia_prompts import (
    NO_AFIRMAR_SIN_FECHA,
    SIN_DATO_SIN_FECHA,
    build_user_prompt,
)
from app.services.glosa_service import anotaciones_del_prompt

# Lo que llegó al DGH el 19-11 (HUS0000566666, TA0201), recortado.
_REAL_19_11 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, INTERPUESTA POR "
    "DISPENSARIO MEDICO BUCARAMANGA, RESPECTO DEL SERVICIO CONSULTA DE CONTROL O DE "
    "SEGUIMIENTO POR ESPECIALISTA EN ENDOCRINOLOGIA PEDIATRICA, POR VALOR OBJETADO DE "
    "$ 16.209. EL PROCEDIMIENTO FACTURADO SE IDENTIFICA CON CUPS 890345H. EL CONTRATO Y "
    "LA TARIFA SE DECLARAN NO AFIRMAR (FALTA LA FECHA DEL SERVICIO). LA AFIRMACION DE LA "
    "AUDITORIA DE QUE EL CARGO PRESENTA DIFERENCIAS CON LOS VALORES PACTADOS NO SE AJUSTA "
    "A LA NORMATIVA VIGENTE."
)
_LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, INTERPUESTA POR "
    "DISPENSARIO MEDICO BUCARAMANGA. EL VALOR FACTURADO CORRESPONDE A LA TARIFA "
    "INSTITUCIONAL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_GLOSA = (
    "TA0201 - CONSULTA DE CONTROL POR ESPECIALISTA EN ENDOCRINOLOGIA PEDIATRICA. EL CARGO "
    "PRESENTA DIFERENCIAS CON LOS VALORES PACTADOS - Valor objetado: $ 16.209"
)


# ── (a) Lo que recibe la IA ────────────────────────────────────────────────


# 30-11-2026: NUEVA EPS pasó a SUMIMEDICAL. La malla del 18-11-2026 prorrogó el
# contrato de NUEVA EPS, y sin la fecha su ficha ya no es la del contrato terminado.
@pytest.mark.parametrize("eps", ["DISPENSARIO MEDICO", "SUMIMEDICAL"])
def test_sin_fecha_la_ia_no_recibe_la_marca(eps):
    prompt = build_user_prompt(_GLOSA, "", "TA0201", eps, valor_objetado="$ 16.209")
    assert "⚠ FALTA LA FECHA DEL SERVICIO" in prompt, "este caso tenía que quedar sin fecha"
    assert NO_AFIRMAR_SIN_FECHA not in prompt
    assert "NO AFIRMAR" not in prompt.upper()
    assert "Deja vacíos <contrato> y <tarifa>" in prompt
    bloque = prompt[prompt.index("BLOQUE 1") :]
    for rotulo in ("• Contrato", "• Vigencia contrato"):
        renglon = bloque[bloque.index(rotulo) : bloque.index("\n", bloque.index(rotulo))]
        assert renglon.endswith(SIN_DATO_SIN_FECHA), renglon


def test_la_raya_no_es_una_frase():
    assert SIN_DATO_SIN_FECHA.strip() == "—"


# ── El freno del motor sigue reconociendo la marca ────────────────────────


def test_el_texto_real_del_19_11_sigue_dejando_el_escrito_no_listo():
    assert NO_AFIRMAR_SIN_FECHA in anotaciones_del_prompt(_REAL_19_11)
    assert instrucciones_del_motor(_REAL_19_11) == [NO_AFIRMAR_SIN_FECHA]
    assert instrucciones_del_motor(_LIMPIO) == []


# ── (b) El Excel para DGH ───────────────────────────────────────────────────


@pytest.fixture
def db():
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


def _glosa(factura: str, dictamen: str) -> GlosaRecord:
    return GlosaRecord(
        eps="DISPENSARIO MEDICO BUCARAMANGA",
        paciente="N/A",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=16_209,
        estado="RESPONDIDA",
        texto_glosa_original=_GLOSA,
        dictamen=f"<argumento>{dictamen}</argumento>",
        creado_en=datetime.now(timezone.utc),
    )


def test_la_glosa_con_la_marca_no_va_y_queda_anotada(db):
    mala, buena = _glosa("HUS0000566666", _REAL_19_11), _glosa("HUS0000990002", _LIMPIO)
    db.add_all([mala, buena])
    db.commit()
    fuera: list[dict] = []
    filas = generar_filas_dgh(db, [mala, buena], fuera=fuera)
    assert [f["FacturaCartera.Factura"] for f in filas] == ["HUS0000990002"]
    assert fuera == [
        {"factura": "HUS0000566666", "glosa_id": mala.id, "marcas": [NO_AFIRMAR_SIN_FECHA]}
    ]


def test_con_conceptos_no_va_ninguno_de_sus_renglones(db):
    g = _glosa("HUS0000566674", _LIMPIO)
    # Los conceptos contestados en «Analizar» (PN-82) guardan la hora de su respuesta,
    # después del escrito de la glosa: entonces manda lo de cada concepto, como en el
    # PDF radicable (01-12-2026, `escritos_de_los_renglones`).
    g.dictamen_generado_en = datetime(2026, 11, 19, 12, tzinfo=timezone.utc)
    db.add(g)
    db.commit()
    hora = datetime(2026, 11, 19, 15, tzinfo=timezone.utc)
    db.add_all(
        [
            ConceptoGlosaRecord(
                glosa_id=g.id, codigo_glosa="TA0201", dictamen_html=_LIMPIO, respondido_en=hora
            ),
            ConceptoGlosaRecord(
                glosa_id=g.id, codigo_glosa="TA0801", dictamen_html=_REAL_19_11, respondido_en=hora
            ),
        ]
    )
    db.commit()
    fuera: list[dict] = []
    assert generar_filas_dgh(db, [g], fuera=fuera) == []
    assert [f["factura"] for f in fuera] == ["HUS0000566674"]


def test_sin_la_marca_nada_cambia(db):
    g = _glosa("HUS0000990003", _LIMPIO)
    db.add(g)
    db.commit()
    fuera: list[dict] = []
    filas = generar_filas_dgh(db, [g], fuera=fuera)
    assert len(filas) == 1 and fuera == []
    assert filas[0]["OBSERVACION"].startswith("ESE HUS NO ACEPTA LA GLOSA TA0201")


def test_la_descarga_dice_cuantas_y_cuales(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    db.add_all([_glosa("HUS0000566666", _REAL_19_11), _glosa("HUS0000990002", _LIMPIO)])
    db.commit()
    usuario = UsuarioRecord(id=1, email="auditor@hus.com", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        with TestClient(app) as c:
            r = c.get("/exportar/dgh?solo_respondidas=true")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.headers["X-Glosas-Con-Instrucciones"] == "1"
    assert loads(unquote(r.headers["X-Facturas-Con-Instrucciones"])) == ["HUS0000566666"]
    ws = load_workbook(BytesIO(r.content)).active
    assert ws.max_row == 2  # encabezado + la limpia


def test_la_pantalla_avisa_lo_que_quedo_por_fuera():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    i = html.index("async function exportarFormatoDGH")
    funcion = html[i : html.index("\n}\n", i)]
    assert "X-Glosas-Con-Instrucciones" in funcion
    assert "X-Facturas-Con-Instrucciones" in funcion
    assert "instrucciones del motor" in funcion
