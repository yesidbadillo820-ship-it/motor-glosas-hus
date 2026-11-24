"""El papel que se radica sale limpio, como el trámite de objeción del DGH (24-11-2026).

Yesid, con el PDF de la HUS0000574344 (PROTEGER) en la mano y el trámite de
objeción que saca el DGH (HUS550157) como modelo: «cosas que no pueden salir
porque debe salir un texto limpio tipo como el que saca DGH pero mas optimizado
mejor preparado visualemente».

Al papel llegaban la nota del gestor («Texto fijo del área, sin IA. Verificar
antes de radicar ante la EPS»), el «Marco legal» de cada soporte con sus
condiciones, las etiquetas de la pantalla («PROTEGER EPS S.A.S.», «TA TARIFA»,
«ARGUMENTACIÓN JURÍDICA»), la tabla del código repetida y, en el pie, «Generado
por IA… verificar antes de radicar» y «Glosa interna #… Documento generado el…».
Ninguna frase de estas pruebas es de un paciente.
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.services.dictamen_pdf import (
    _contenido_del_papel,
    _filas_del_detalle,
    generar_pdf_consolidado,
    generar_pdf_dictamen,
)

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0101 APLICADA POR CONCEPTO DE TARIFAS, POR VALOR "
    "OBJETADO DE $ 1.012.500. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _fila_soporte(n: int, que: str, archivo: str, marco: str) -> str:
    return (
        f'<tr><td style="padding:4px 10px;">{n}</td>'
        f'<td style="padding:4px 10px;"><b>{que}</b> {archivo}</td>'
        f'<td style="padding:4px 10px;">{marco}</td></tr>'
    )


# El escrito como lo guarda el motor (`GlosaService._construir_html…`), con lo que
# salía en el papel de la HUS0000574344.
DICTAMEN = (
    '<table border="1" style="width:100%;border-collapse:collapse;font-size:11px;">'
    "<tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th><th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA0101</td><td>$ 1.012.500</td><td><b>RE9602</b><br>"
    "<span>GLOSA INJUSTIFICADA - APORTA EVIDENCIA DE INJUSTIFICACIÓN</span></td></tr>"
    '<tr><td colspan="3">N° Factura: <b>HUS0000574344</b></td></tr></table>'
    '<div style="background:#f8fafc;border-radius:12px;padding:20px;">'
    '<div style="display:flex;gap:10px;margin-bottom:15px;">'
    '<span style="background:#1e40af;color:white;">PROTEGER EPS S.A.S.</span>'
    '<span style="background:#fef3c7;color:#92400e;">TA TARIFA</span></div>'
    '<h4 style="color:#0f172a;">ARGUMENTACIÓN JURÍDICA</h4>'
    f'<div style="white-space:pre-wrap;">{ARGUMENTO}</div></div>'
    '<div style="background:#f0fdf4;border:2px solid #16a34a;">'
    "<div><b>Servicio objetado:</b> 106M02 — CUIDADO INTERMEDIO EN LA UNIDAD DE QUEMADOS</div>"
    "<div><b>Contrato:</b> SIN CONTRATO PACTADO</div>"
    "<div><b>Tarifa aplicada:</b> TARIFA INSTITUCIONAL DE LA UNIDAD DE QUEMADOS</div></div>"
    '<div style="background:#dbeafe;border:2px solid #3b82f6;">'
    "<div>FUNDAMENTO NORMATIVO — 2 normas más relevantes para este caso:</div>"
    "<div>ACUERDO 03 DE 2018<br>RESOLUCIÓN 450 DE 2024</div></div>"
    '<div style="background:#f0fdf4;border:2px solid #16a34a;">'
    "<div>📎 RELACIÓN DE SOPORTES APORTADOS</div>"
    "<table><thead><tr><th>#</th><th>Documento</th><th>Marco legal</th></tr></thead><tbody>"
    + _fila_soporte(1, "Historia clínica", "HEV_900006037_HUS000001.pdf", "Res. 1995/1999")
    + _fila_soporte(2, "900006037_HUS000001.zip", "900006037_HUS000001.zip", "Res. 2284/2023")
    + _fila_soporte(
        3,
        "Soporte de procedimientos",
        "OPF_900006037_HUS000001.pdf",
        "Res. 2284/2023 Anexo 1; Res. 3047/2008 Anexo 5 si el servicio es anterior al "
        "01-04-2026, cuando la derogó la Res. 2335/2023",
    )
    + "</tbody></table></div>"
    '<div style="margin-top:15px;"><b>Nota:</b> Texto fijo del área, sin IA. Verificar '
    "antes de radicar ante la EPS.</div>"
)


def _glosa(**kw):
    base = dict(
        id=9537,
        factura="HUS0000574344",
        eps="PROTEGER EPS S.A.S. SUBSIDIADO",
        tercero_nombre=None,
        eps_codigo=None,
        codigo_glosa="TA0101",
        valor_objetado=1012500.0,
        valor_aceptado=0.0,
        codigo_respuesta="RE9602",
        paciente="",
        numero_radicado=None,
        dictamen=DICTAMEN,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def _texto(pdf: bytes) -> str:
    """El texto del PDF en un solo renglón, celda por celda (pymupdf): pdfplumber
    mezcla las celdas vecinas de un mismo renglón («Valor Valor objetado aceptado»)."""
    import pymupdf

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return re.sub(r"\s+", " ", " ".join(p.get_text() for p in doc))


@pytest.fixture(scope="module")
def papel() -> str:
    return _texto(generar_pdf_dictamen(_glosa()))


class TestLoQueNoSale:
    @pytest.mark.parametrize(
        "que, aguja",
        [
            ("la nota del gestor", "Texto fijo del área"),
            ("el «verificar» del gestor", "Verificar antes de radicar"),
            ("el pie de la IA", "Generado por IA"),
            ("el número interno con la hora", "Glosa interna"),
            ("la hora de generación", "hora Colombia"),
            ("la columna del marco legal", "Marco legal"),
            ("las condiciones que se anota el motor", "si el servicio es anterior"),
            ("la etiqueta del tipo de glosa", "TA TARIFA"),
            ("el título de la pantalla", "ARGUMENTACIÓN JURÍDICA"),
            ("la fila de la factura repetida", "N° Factura:"),
            ("el zip con el nombre repetido", "HUS000001.zip 900006037"),
            ("la etiqueta del servicio", "Servicio objetado:"),
        ],
    )
    def test_no_va_en_el_papel(self, papel, que, aguja):
        assert aguja.lower() not in papel.lower(), f"Salió {que}"


class TestLoQueSiSale:
    @pytest.mark.parametrize(
        "aguja",
        [
            # La ficha.
            "PROTEGER EPS S.A.S. SUBSIDIADO",
            "HUS0000574344",
            "GL-9537",
            # El detalle, como el del DGH.
            "Concepto de la objeción",
            "Concepto de la respuesta",
            "Valor aceptado",
            "TA0101 — Estancia u observación de urgencias",
            "RE9602 — GLOSA INJUSTIFICADA",
            "106M02 — CUIDADO",
            "$ 1.012.500",
            "$ 0",
            # La respuesta, entera.
            "RESPUESTA DEL HOSPITAL",
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            # Los datos del servicio, el fundamento y los soportes.
            "SIN CONTRATO PACTADO",
            "Tarifa aplicada",
            "FUNDAMENTO NORMATIVO",
            "1. ACUERDO 03 DE 2018",
            "2. RESOLUCIÓN 450 DE 2024",
            "RELACIÓN DE SOPORTES APORTADOS",
            "Historia clínica (HEV_900006037_HUS000001.pdf)",
            "Soporte de procedimientos (OPF_900006037_HUS000001.pdf)",
            # La firma y los correos.
            "Firma y sello",
            "glosasydevoluciones@hus.gov.co",
        ],
    )
    def test_va_en_el_papel(self, papel, aguja):
        assert aguja in papel

    def test_el_zip_va_una_sola_vez(self, papel):
        assert papel.count("900006037_HUS000001.zip") == 1


class TestLasPartes:
    def test_nada_del_escrito_se_pierde(self):
        """Un renglón que no es de ninguna parte conocida queda en la respuesta."""
        html = DICTAMEN.replace(
            "<div>ACUERDO 03 DE 2018<br>RESOLUCIÓN 450 DE 2024</div></div>",
            "<div>ACUERDO 03 DE 2018<br>RESOLUCIÓN 450 DE 2024</div></div>"
            "<div>PÁRRAFO QUE EL MOTOR NO CONOCE.</div>",
        )
        _filas, partes = _contenido_del_papel(html)
        assert any("PÁRRAFO QUE EL MOTOR NO CONOCE." in p for p in partes["respuesta"])
        assert partes["normas"] == ["ACUERDO 03 DE 2018", "RESOLUCIÓN 450 DE 2024"]

    def test_un_escrito_viejo_en_texto_sale_con_los_datos_de_la_glosa(self):
        texto = _texto(generar_pdf_dictamen(_glosa(dictamen="Respuesta en texto plano.")))
        assert "Respuesta en texto plano." in texto
        assert "TA0101 — Estancia u observación de urgencias" in texto
        assert "RE9602" in texto

    def test_con_varias_causales_va_el_total(self):
        filas = [
            ["CÓDIGO GLOSA", "VALOR OBJETADO", "CÓDIGO RESPUESTA"],
            ["TA0101", "$ 600.000", "RE9602 GLOSA INJUSTIFICADA"],
            ["SO4201", "$ 412.500", "RE9602 GLOSA INJUSTIFICADA"],
        ]
        detalle, total = _filas_del_detalle(filas, _glosa(), "")
        assert len(detalle) == 2
        assert detalle[1][0].startswith("SO4201 — ")
        assert total == ["TOTAL", "", "", "$ 1.012.500", "$ 0"]


class TestElConsolidado:
    def test_la_portada_tampoco_lleva_los_avisos_del_gestor(self):
        texto = _texto(generar_pdf_consolidado([_glosa()]))
        assert "verificar y firmar antes de radicar" not in texto.lower()
        assert "Generado por IA" not in texto
        assert "glosasydevoluciones@hus.gov.co" in texto
