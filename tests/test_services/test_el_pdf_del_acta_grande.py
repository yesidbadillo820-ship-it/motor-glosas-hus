"""El PDF del acta grande termina.

23-10-2026. Con la mesa de la hoja de trabajo del 22-10 (11.239 renglones), el
PDF del acta no terminaba ni en 14 minutos y pasaba de 3 GB (revisión del
servidor). Medido con el perfilador: cada vez que la tabla se parte en una
página, reportlab vuelve a calcular las celdas combinadas de todo lo que falta
(`_calcSpanRanges`, `_calcSpanRects`), y la única celda combinada era «TOTAL»
en la última fila. Con mil páginas, mil veces la tabla entera.

Ahora la tabla de los renglones no tiene celdas combinadas (es una LongTable,
que además deja de medir cuando la hoja se llena) y la fila TOTAL va en su
propia tablita, pegada debajo. Con los 11.239 renglones: 68 s y 673 MB. Se
comparó contra el PDF anterior con 7, 30 y 61 renglones: el mismo texto, las
mismas páginas y la misma imagen, salvo la raya sobre TOTAL, un poco más gruesa.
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


def test_la_tabla_de_los_renglones_no_tiene_celdas_combinadas(monkeypatch):
    historia: list = []
    original = SimpleDocTemplate.build

    def build(self, flowables, *a, **k):
        historia.extend(flowables)
        return original(self, flowables, *a, **k)

    monkeypatch.setattr(SimpleDocTemplate, "build", build)
    pdf_acta(_acta(40))
    renglones = [f for f in historia if isinstance(f, LongTable)]
    assert len(renglones) == 1
    assert renglones[0]._spanCmds == []  # nada que recalcular en cada página
    assert len(renglones[0]._cellvalues) == 41  # encabezado + 40 renglones, sin TOTAL
    i = historia.index(renglones[0])
    total = historia[i + 1]
    assert type(total) is Table and len(total._cellvalues) == 1
    assert total._spanCmds  # «TOTAL» sigue ocupando sus dos columnas


def test_mil_quinientos_renglones_no_tardan_minutos():
    """Antes: 1.000 renglones 4,4 s; 2.000, 11,5 s; 4.000, 35,5 s (crecía más
    que el número de renglones). El tope es holgado a propósito, para que una
    máquina cargada no dé falsas alarmas: solo atrapa que vuelva lo de antes."""
    inicio = time.monotonic()
    pdf = pdf_acta(_acta(1500))
    assert pdf[:4] == b"%PDF"
    assert time.monotonic() - inicio < 60
