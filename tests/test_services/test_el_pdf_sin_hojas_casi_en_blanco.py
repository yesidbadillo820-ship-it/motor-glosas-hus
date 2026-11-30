"""El PDF radicable no termina en una hoja casi en blanco (28-11-2026).

FAMISANAR subsidiado HUS0000576192, enviada el 27-11-2026: el PDF de 70 hojas tenía
seis casi en blanco, con solo el renglón de los correos («Cualquier información
sobre esta respuesta a los correos institucionales…»). Y la carátula se pasaba a una
segunda hoja con un solo renglón (bitácora del 26-11, 09:02).

Se midió antes de arreglar, con el mismo dictamen y el escrito cada vez más largo
(60 largos distintos):
- con el recuadro de normas al final, 12 terminaban en una hoja sin nada del escrito:
  4 con solo los correos y 8 con la firma y los correos; y en 2, el título
  «FUNDAMENTO NORMATIVO» quedaba solo al pie de la hoja;
- de 225 carátulas (1 a 25 conceptos, 0 a 8 sin responder), 27 terminaban en una hoja
  con solo la nota de los correos o con uno o dos renglones de la tabla.

Estas pruebas repiten esa medición. Las glosas son inventadas, sin pacientes.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

fitz = pytest.importorskip("fitz", reason="hace falta PyMuPDF para leer las hojas del PDF")

from app.services.dictamen_pdf import _portada_del_consolidado, generar_pdf_dictamen  # noqa: E402

FRASE = (
    "EL SERVICIO SE PRESTÓ CON LA AUTORIZACIÓN NÚMERO 123, VIGENTE EL DÍA DE LA ATENCIÓN, "
    "COMO CONSTA EN LOS SOPORTES QUE SE RELACIONAN. "
)
# Lo que no es del escrito: el cierre de la hoja.
DEL_CIERRE = (
    "Firma y sello",
    "Fecha de radicación",
    "Cualquier información",
    "cartera@hus.gov.co",
)
TITULOS = ("FUNDAMENTO NORMATIVO", "RELACIÓN DE SOPORTES APORTADOS", "RESPUESTA DEL HOSPITAL")


def _dictamen(n: int, con_normas: bool) -> str:
    """El escrito de `n` frases, y el recuadro de normas como lo arma el motor."""
    escrito = (
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        "ESE HUS NO ACEPTA LA GLOSA AU0601. " + FRASE * n + "</div>"
    )
    if not con_normas:
        return escrito
    return (
        escrito + '<div style="background:#dbeafe;border:2px solid #3b82f6;border-radius:8px;'
        'padding:12px;margin-top:10px;">'
        '<div style="font-weight:bold;color:#1e40af;margin-bottom:8px;">'
        "FUNDAMENTO NORMATIVO — 2 normas más relevantes para este caso:</div>"
        '<div style="color:#1e3a8a;line-height:1.8;">'
        "LEY 1751 DE 2015, ARTÍCULO 15<br>DECRETO 4747 DE 2007, ARTÍCULO 20</div></div>"
    )


def _hojas(n: int, con_normas: bool) -> list[list[str]]:
    glosa = SimpleNamespace(
        id=1,
        dictamen=_dictamen(n, con_normas),
        eps="COOSALUD",
        factura="HUS0000990256",
        codigo_glosa="AU0601",
        valor_objetado=804000.0,
        valor_aceptado=0.0,
        codigo_respuesta="RE9602",
        estado="RESPONDIDA",
    )
    doc = fitz.open(stream=generar_pdf_dictamen(glosa), filetype="pdf")
    return [[r.strip() for r in p.get_text().splitlines() if r.strip()] for p in doc]


def _sin_nada_del_escrito(hoja: list[str]) -> bool:
    return not [r for r in hoja if not any(c in r for c in DEL_CIERRE)]


@pytest.fixture(scope="module")
def con_normas() -> dict[int, list[list[str]]]:
    return {n: _hojas(n, True) for n in range(1, 61)}


@pytest.fixture(scope="module")
def sin_normas() -> dict[int, list[list[str]]]:
    return {n: _hojas(n, False) for n in range(1, 61)}


def test_la_ultima_hoja_siempre_trae_algo_del_escrito(con_normas):
    malas = [
        n for n, hojas in con_normas.items() if len(hojas) > 1 and _sin_nada_del_escrito(hojas[-1])
    ]
    assert malas == [], f"escritos de {malas} frases terminan en una hoja sin nada del escrito"
    # Y el arreglo no se hizo agregando hojas: cada largo da al menos una con escrito.
    assert all(not _sin_nada_del_escrito(h[-1]) for h in con_normas.values())


def test_ningun_titulo_queda_solo_al_pie_de_una_hoja(con_normas):
    malos = [
        (n, hoja[-1])
        for n, hojas in con_normas.items()
        for hoja in hojas[:-1]
        if hoja and hoja[-1] in TITULOS
    ]
    assert malos == []


def test_el_renglon_de_los_correos_nunca_queda_solo(con_normas, sin_normas):
    """Ni siquiera cuando el escrito largo es lo último (sin fundamento ni soportes):
    ahí la firma y los correos van juntos."""
    for casos in (con_normas, sin_normas):
        solos = [
            n
            for n, hojas in casos.items()
            if len(hojas) > 1
            and _sin_nada_del_escrito(hojas[-1])
            and not any("Firma y sello" in r for r in hojas[-1])
        ]
        assert solos == []


def test_la_firma_y_los_correos_van_siempre_en_la_misma_hoja(con_normas, sin_normas):
    for casos in (con_normas, sin_normas):
        for n, hojas in casos.items():
            con_firma = [i for i, h in enumerate(hojas) if any("Firma y sello" in r for r in h)]
            con_correos = [
                i for i, h in enumerate(hojas) if any("Cualquier información" in r for r in h)
            ]
            assert con_firma == con_correos == [len(hojas) - 1], n


# ── La carátula del consolidado ──────────────────────────────────────────────────


def _concepto(i: int) -> SimpleNamespace:
    return SimpleNamespace(
        id=1000 + i,
        codigo_glosa="TA0201",
        valor_objetado=104300.0 + i,
        valor_aceptado=0.0,
        codigo_respuesta="RE9602",
        responde_concepto_id=None,
        renglones=1,
    )


ENTIDAD = "FAMISANAR EPS SAS EN INTERVENCION BAJO LA MEDIDA DE TOMA DE POSESION"


def _caratula(conceptos: int, sin_responder: int) -> list[str]:
    faltantes = [
        {"codigo_glosa": "SO0101", "descripcion": f"SERVICIO {k}", "valor_objetado": 1000}
        for k in range(sin_responder)
    ]
    pdf = _portada_del_consolidado(
        "HUS0000576192", ENTIDAD, [_concepto(i) for i in range(conceptos)], faltantes, "GESTOR"
    )
    return [p.get_text() for p in fitz.open(stream=pdf, filetype="pdf")]


@pytest.fixture(scope="module")
def caratulas() -> dict[tuple[int, int], list[str]]:
    return {(c, s): _caratula(c, s) for c in range(1, 26) for s in range(0, 9)}


def test_la_caratula_no_termina_en_una_hoja_casi_vacia(caratulas):
    """Ni con solo la nota, ni con el TOTAL suelto: van por lo menos tres renglones de
    la tabla (o la tabla entera, si tiene menos)."""
    malas = []
    for (conceptos, sin_responder), hojas in caratulas.items():
        if len(hojas) > 1:
            en_la_ultima = hojas[-1].count("GL-") + hojas[-1].count("TOTAL")
            if en_la_ultima < min(3, conceptos + 1):
                malas.append((conceptos, sin_responder, en_la_ultima))
    assert malas == []


def test_el_titulo_y_la_nota_de_la_caratula_no_quedan_solos_al_pie(caratulas):
    malas = []
    for clave, hojas in caratulas.items():
        for hoja in hojas[:-1]:
            ultimos = [r.strip() for r in hoja.splitlines() if r.strip()][-3:]
            if any(
                r.startswith(("CONCEPTOS RESPONDIDOS", "Cada concepto va", "Información:"))
                for r in ultimos
            ):
                malas.append((clave, ultimos))
    assert malas == []


def test_la_nota_con_los_correos_va_antes_de_la_tabla():
    texto = "\n".join(_caratula(3, 0))
    assert texto.index("Cada concepto va en su propia página") < texto.index("TOTAL")
    assert "glosasydevoluciones@hus.gov.co" in texto


@pytest.mark.parametrize("conceptos", [26, 300])
def test_la_caratula_grande_sigue_en_una_hoja(conceptos):
    """El resumen por código de glosa (MG-27) no cambió de tamaño."""
    assert len(_caratula(conceptos, 0)) == 1
