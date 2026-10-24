"""El PDF del acta grande termina.

23-10-2026. Con la mesa de la hoja de trabajo del 22-10 (11.239 renglones), el
PDF del acta no terminaba ni en 14 minutos y pasaba de 3 GB (revisión del
servidor). Medido con el perfilador: cada vez que la tabla se parte en una
página, reportlab vuelve a calcular las celdas combinadas de todo lo que falta
(`_calcSpanRanges`, `_calcSpanRects`), y la única celda combinada era «TOTAL»
en la última fila. Con mil páginas, mil veces la tabla entera.

Ahora la tabla no tiene celdas combinadas: «TOTAL» se centra sobre sus dos
columnas con una sangría negativa y sin raya en medio, y la fila sigue dentro
de la tabla, así que si cae sola en una página lleva encima los títulos. La
tabla es una LongTable, que deja de medir cuando la hoja se llena, y cada
párrafo recuerda su medida.

Los renglones más altos que media hoja van con el texto arriba. Centrados, al
partirlos entre páginas, salían páginas con solo la fila de títulos.

Con 400 renglones reales de la hoja: de 30 s y 458 páginas a 8,4 s y 260
páginas. Con 1.600: 35,6 s y 1.005 páginas. Comparado contra el PDF anterior:
- con renglones de prueba, el mismo texto, las mismas páginas y la misma imagen
  (a lo más 63 puntos distintos en la página del TOTAL, de los bordes
  suavizados);
- con renglones reales, ninguna palabra perdida.
"""

from __future__ import annotations

import time

from reportlab.platypus import LongTable, SimpleDocTemplate, Table

from app.services.acta_conciliacion_excel import Acta, LineaActa
from app.services.acta_conciliacion_pdf import pdf_acta


def _acta(n: int) -> Acta:
    lineas = [
        LineaActa(
            fila_excel=i + 10,
            item=str(i + 1),
            factura=f"HUS{i // 5:07d}",
            descripcion="GLOSA POR TARIFA DEL SERVICIO PRESTADO SEGUN CONTRATO VIGENTE",
            glosa_inicial=1000.0,
            pendiente=1000.0,
            valor_factura=5000.0,
            tipo_glosa="ADMINISTRATIVA",
            cod_glosa="TA0801",
        )
        for i in range(n)
    ]
    return Acta(nit="900", razon_social="EPS PRUEBA", numero_acta="77", lineas=lineas)


def _historia(monkeypatch, acta: Acta) -> list:
    historia: list = []
    original = SimpleDocTemplate.build

    def build(self, flowables, *a, **k):
        historia.extend(flowables)
        return original(self, flowables, *a, **k)

    monkeypatch.setattr(SimpleDocTemplate, "build", build)
    pdf_acta(acta)
    return historia


def test_la_tabla_de_los_renglones_no_tiene_celdas_combinadas(monkeypatch):
    historia = _historia(monkeypatch, _acta(40))
    renglones = [f for f in historia if isinstance(f, LongTable)]
    assert len(renglones) == 1
    assert renglones[0]._spanCmds == []  # nada que recalcular en cada página
    # encabezado + 40 renglones + TOTAL, todo en la misma tabla
    assert len(renglones[0]._cellvalues) == 42
    # y ninguna tablita aparte con las columnas del acta (la del TOTAL de antes)
    columnas = len(renglones[0]._cellvalues[0])
    assert not any(
        type(f) is Table and len(f._cellvalues) == 1 and len(f._cellvalues[0]) == columnas
        for f in historia
    )


def _paginas(acta: Acta) -> list[str]:
    import pymupdf

    return [pagina.get_text() for pagina in pymupdf.open(stream=pdf_acta(acta), filetype="pdf")]


def test_el_total_que_cae_en_otra_pagina_lleva_los_titulos():
    """Revisión del 23-10: con la fila TOTAL en una tablita aparte, si el
    último renglón llenaba la hoja, TOTAL quedaba solo arriba de la página
    siguiente, sin los títulos. Con estos renglones pasaba con 26 y con 59."""
    for n in (26, 59):
        paginas = _paginas(_acta(n))
        con_total = [p for p in paginas if "TOTAL" in p]
        assert con_total and all("ITEM" in p for p in con_total), n


def test_un_renglon_mas_alto_que_una_hoja_no_deja_paginas_vacias_ni_pierde_texto():
    """Centrados, los renglones más altos que una hoja dejaban páginas con
    solo la fila de títulos al partirlos (12 de 19 con seis descripciones
    reales de la hoja del 22-10)."""
    import re

    palabras = [f"PALABRA{i}" for i in range(3000)]
    acta = _acta(3)
    acta.lineas[1].descripcion = " ".join(palabras)
    paginas = _paginas(acta)
    texto = " ".join(paginas)
    assert all(p in texto for p in palabras)  # ninguna palabra perdida
    vacias = [
        n
        for n, p in enumerate(paginas, 1)
        if not re.search(r"PALABRA\d|HUS\d|TOTAL|Observaciones", p)
    ]
    assert vacias == []


def test_mil_quinientos_renglones_no_tardan_minutos():
    """Antes: 1.000 renglones 4,4 s; 2.000, 11,5 s; 4.000, 35,5 s (crecía más
    que el número de renglones). El tope es holgado a propósito, para que una
    máquina cargada no dé falsas alarmas: solo atrapa que vuelva lo de antes."""
    inicio = time.monotonic()
    pdf = pdf_acta(_acta(1500))
    assert pdf[:4] == b"%PDF"
    assert time.monotonic() - inicio < 60


def test_cada_celda_no_se_vuelve_a_medir(monkeypatch):
    """Con el mismo ancho, un párrafo da la misma medida: no se vuelve a
    partir en líneas. Antes, cada celda se partía unas 13 veces y con las
    descripciones largas de la hoja del 22-10 era lo que más tardaba."""
    from reportlab.platypus import Paragraph

    veces = {"n": 0}
    original = Paragraph.breakLines

    def contar(self, *a, **k):
        veces["n"] += 1
        return original(self, *a, **k)

    monkeypatch.setattr(Paragraph, "breakLines", contar)
    acta = _acta(120)
    pdf_acta(acta)
    celdas = len(acta.lineas) * 21
    assert veces["n"] < 3 * celdas, veces["n"] / celdas
