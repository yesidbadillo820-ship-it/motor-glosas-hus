"""El Excel radicable de un lote grande ya no se pasa de los 100 s del túnel.

14-10-2026 (importación #11 de Yesid, 13 de octubre). El radicable de COOSALUD
trae 37.536 renglones, uno por concepto, y tardaba 92 s en armarse; el túnel
corta la petición hacia los 100 s y la página se cae. Tres cosas se repetían
en cada renglón aunque el resultado fuera el mismo:
  - pasar el MISMO dictamen de HTML a texto;
  - medir en UTF-16 la misma observación larga;
  - armar Font/Alignment/Border nuevos para cada celda.
Ahora el texto se recuerda por dictamen, solo se mide en UTF-16 lo que trae
emojis, y el formato se arma una vez por tipo de celda y se copia. Con la
base del caso real: 19,8 s y el archivo idéntico, celda por celda y con su
formato. Estas pruebas fijan lo que se repetía y que el formato no cambió.
"""

from datetime import datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import excel_radicable as er
from app.services import recepcion_excel_response as rer

_CONCEPTOS = 120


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


def _sembrar(db, decisiones=("RE9901",)):
    """Una glosa de COOSALUD con muchos conceptos que comparten su dictamen."""
    for n, cod_resp in enumerate(decisiones, start=1):
        db.add(
            GlosaRecord(
                id=n,
                eps="COOSALUD EPS-S",
                paciente="N/A",
                factura=f"FAC-TEST-{n:03d}",
                consecutivo_dgh=f"20000{n}",
                codigo_glosa="TA0801",
                valor_objetado=1_000_000.0,
                valor_factura=5_000_000.0,
                fecha_documento_dgh=datetime(2026, 10, 1),
                estado="RESPONDIDA",
                dictamen="<p>" + "Defensa por tarifa pactada. " * 400 + "</p>",
                codigo_respuesta=cod_resp,
                observacion_eps="OBSERVACIÓN LARGA DE LA ENTIDAD " * 700,
            )
        )
        for k in range(_CONCEPTOS):
            db.add(
                ConceptoGlosaRecord(
                    glosa_id=n,
                    factura=f"FAC-TEST-{n:03d}",
                    consecutivo_dgh=f"20000{n}",
                    codigo_glosa="TA0801",
                    cups_codigo=f"{100000 + k}",
                    cups_descripcion="SERVICIO DE PRUEBA",
                    valor_objetado=1000.0 + k,
                )
            )
    db.commit()


def test_el_mismo_dictamen_se_pasa_a_texto_una_sola_vez(db, monkeypatch):
    _sembrar(db)
    er._texto_para_la_entidad.cache_clear()
    llamadas = []
    real = er.dictamen_a_texto_plano

    def _espia(html):
        llamadas.append(len(html))
        return real(html)

    monkeypatch.setattr(er, "dictamen_a_texto_plano", _espia)
    contenido = er.generar_excel_radicable(db, glosa_ids=[1])
    ws = load_workbook(BytesIO(contenido))["RESPUESTA GLOSAS"]
    respuestas = [
        ws.cell(r, 12).value for r in range(4, ws.max_row + 1) if ws.cell(r, 1).value is not None
    ]
    respuestas = [r for r in respuestas if r and "defensa por tarifa" in str(r).lower()]
    assert len(respuestas) == _CONCEPTOS  # un renglón por concepto…
    assert len(llamadas) <= 2  # …y el dictamen se convierte una vez (antes: 120)


def test_la_observacion_larga_no_se_mide_en_utf16_si_no_trae_emojis(monkeypatch):
    texto = "OBSERVACIÓN LARGA DE LA ENTIDAD " * 700  # ~22.000 caracteres, sin emojis
    medidas = []

    class _Texto(str):
        def encode(self, *a, **k):
            medidas.append(1)
            return str.encode(self, *a, **k)

    assert rer._truncar_para_celda(_Texto(texto)) == texto
    assert medidas == []
    largo = "Á" * 40000
    assert rer._truncar_para_celda(largo) == largo[:31940] + (
        "\n\n[... TRUNCADO — VER DICTAMEN COMPLETO EN LA APP]"
    )


def _formato(c):
    def color(x):
        return getattr(x, "rgb", None) if x is not None else None

    return (
        c.font.name,
        c.font.sz,
        bool(c.font.b),
        color(c.font.color),
        c.fill.fill_type,
        tuple(getattr(c.border, lado).style for lado in ("left", "right", "top", "bottom")),
        c.alignment.horizontal,
        c.alignment.vertical,
        c.alignment.wrap_text,
        c.number_format,
    )


def test_cada_renglon_lleva_el_formato_de_siempre(db):
    """El formato copiado es el mismo que se armaba celda por celda, también
    el color de la decisión, que cambia con cada glosa."""
    _sembrar(db, decisiones=("RE9901", "RE9702"))
    contenido = er.generar_excel_radicable(db, glosa_ids=[1, 2])
    ws = load_workbook(BytesIO(contenido))["RESPUESTA GLOSAS"]
    datos = [r for r in range(4, ws.max_row + 1) if isinstance(ws.cell(r, 1).value, int)]
    assert len(datos) == 2 * _CONCEPTOS
    for col in range(1, 13):
        esperado_por_decision = {}
        for r in datos:
            c = ws.cell(r, col)
            clave = ws.cell(r, 11).value if col == 11 else ""
            esperado = esperado_por_decision.setdefault(clave, _formato(c))
            assert _formato(c) == esperado, (r, col)
        primero = ws.cell(datos[0], col)
        assert primero.font.name == "Arial"
        assert primero.border.left.style == "thin"
        if col in (5, 9):
            assert primero.number_format == "#,##0"
            assert primero.alignment.horizontal == "right"
        elif col == 11:
            assert primero.font.b and primero.alignment.horizontal == "center"
        else:
            assert primero.alignment.wrap_text and primero.alignment.vertical == "top"
    # Las dos decisiones con su propio color.
    colores = {ws.cell(r, 11).value: ws.cell(r, 11).font.color.rgb for r in datos}
    assert len(colores) == 2 and len(set(colores.values())) == 2
