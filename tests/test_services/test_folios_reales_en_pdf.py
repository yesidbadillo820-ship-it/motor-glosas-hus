"""El dictamen nombra la PÁGINA REAL donde está el soporte (Pilar 3 y P-117).

03-09-2026 (V2): el escrito podía decir «la epicrisis está adjunta», y para el
auditor de la EPS eso no prueba nada: le toca buscarla. Desde ese día Python
abría el PDF, hallaba el documento que la glosa echa de menos y el dictamen
decía dónde estaba:

    «EL SOPORTE REQUERIDO SE ENCUENTRA ÍNTEGRAMENTE VISIBLE EN EL EXPEDIENTE
     REMITIDO: LA EPICRISIS EN EL FOLIO 3 DEL ARCHIVO ADJUNTO «soportes.pdf»»

27-10-2026 (MP-13): esa frase se cambió por la que escogió Yesid para el bot del
Dispensario (P-117) y que pidió también para la pantalla («sí, también quiero
que la pantalla nombre el archivo y la página»):

    «LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, DE LOS SOPORTES
     RADICADOS CON LA FACTURA.»

Por qué cambió: la de V2 decía «adjunto» sin que nada se adjuntara, solo miraba
los PDF subidos con el «+» (casi nunca llegaban) y su «FOLIO 3» salía como folio
inventado en la revisión de citas. Ahora la página sale de los PDF radicados de
la factura en Y: (el índice de soportes), con la misma búsqueda del bot, un
hallazgo por documento y no uno por archivo.

La regla de siempre no cambió: si el título NO aparece en ninguna página, no se
cita página. Lo que no se halla se ofrece con la frase de MG-02 («EL HOSPITAL
PONE A DISPOSICIÓN DE LA ENTIDAD …»). La página no se inventa.

28-10-2026 (Yesid, «Solo lo seguro»): fuera de su archivo propio de la Res. 2284
(«soportes.pdf» no lo es), el título cuenta solo con el CUPS de la glosa en la
misma página, como en el bot. Por eso las hojas de prueba traen el CUPS 890201.
"""

from __future__ import annotations

import pytest

from app.services import ubicacion_soportes as us
from tests.test_services.test_la_pantalla_nombra_el_soporte_con_su_pagina import (
    _con_indice,
    _glosa,
    _motor,
    _pdf,
)

FACTURA = "HUS0000601111"
SO0101 = "SO0101 | HUS0000601111 | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000."
CUPS = "890201"


@pytest.fixture(autouse=True)
def _sin_cache(monkeypatch):
    us.limpiar_cache()
    monkeypatch.delenv("GLOSA_NOMBRAR_SOPORTES", raising=False)
    yield
    us.limpiar_cache()


@pytest.fixture(scope="module")
def expediente() -> bytes:
    return _pdf(["PORTADA", "ORDEN MEDICA", f"EPICRISIS DEL PACIENTE {CUPS}", "ANEXOS"])


def _radicados(*archivos: tuple[str, bytes]) -> dict:
    leidos = [(n, us.paginas_planas(d)) for n, d in archivos]
    leidos = [(n, p) for n, p in leidos if any(x.strip() for x in p)]
    return {
        "leidos": leidos,
        "en_el_servidor": len(archivos),
        "sin_texto": len(archivos) - len(leidos),
        "sin_leer": 0,
        "motivo": None,
    }


def _citas(texto, *archivos, codigo="SO0101", cups=CUPS):
    u = us.ubicar_para_la_pantalla(texto, codigo, _radicados(*archivos), cups)
    return {c["documento"]: c for c in (u or {}).get("citas", [])}


class TestQueDocumentoPideLaGlosa:
    @pytest.mark.parametrize(
        "texto,esperado",
        [
            ("SO0101 NO SE ADJUNTA LA EPICRISIS", "LA EPICRISIS"),
            ("FA0102 NO SE ADJUNTA FORMATO MIPRES", "EL FORMATO MIPRES"),
            ("NO APORTA LA NOTA OPERATORIA", "LA DESCRIPCIÓN QUIRÚRGICA"),
            ("FALTA EL RECORD DE ANESTESIA", "EL RÉCORD DE ANESTESIA"),
        ],
    )
    def test_reconoce_el_documento_reclamado(self, texto, esperado):
        assert esperado in us.documentos_que_busca_la_pantalla(texto, texto[:6])[0]

    def test_una_glosa_de_tarifa_no_pide_documentos(self):
        assert us.documentos_que_busca_la_pantalla("TA0201 MAYOR VALOR COBRADO", "TA0201") == ()


class TestUbicarLaPaginaReal:
    def test_encuentra_la_epicrisis_en_su_pagina(self, expediente):
        c = _citas(SO0101, ("soportes.pdf", expediente))["LA EPICRISIS"]
        assert (c["hallado"], c["archivo"], c["pagina"]) == (True, "soportes.pdf", 3)

    def test_sin_el_cups_en_un_archivo_que_no_es_el_suyo_no_se_ubica(self, expediente):
        """«Solo lo seguro» (28-10): el título solo, fuera del EPI, no basta."""
        c = _citas(SO0101, ("soportes.pdf", expediente), cups="")["LA EPICRISIS"]
        assert c["hallado"] is False

    def test_lo_que_no_esta_no_se_ubica(self, expediente):
        c = _citas("FA0102 NO SE ADJUNTA FORMATO MIPRES", ("soportes.pdf", expediente))
        assert c["EL FORMATO MIPRES"]["hallado"] is False
        assert c["EL FORMATO MIPRES"]["pagina"] is None

    def test_un_pdf_corrupto_no_revienta(self):
        c = _citas(SO0101, ("malo.pdf", b"esto no es un pdf"))
        assert c["LA EPICRISIS"]["hallado"] is False

    def test_sin_pdf_radicados_no_hay_pagina(self):
        c = _citas(SO0101)
        assert c["LA EPICRISIS"]["hallado"] is False

    def test_un_hallazgo_por_documento_el_primero_del_indice(self, expediente):
        # Una hoja titulada MIPRES, con el CUPS de la glosa.
        otro = _pdf([f"EPICRISIS {CUPS}", f"MIPRES {CUPS}"])
        c = _citas(
            "NO SE ADJUNTA LA EPICRISIS NI EL MIPRES",
            ("soportes.pdf", expediente),
            ("mipres.pdf", otro),
        )
        assert (c["LA EPICRISIS"]["archivo"], c["LA EPICRISIS"]["pagina"]) == ("soportes.pdf", 3)
        assert (c["EL FORMATO MIPRES"]["archivo"], c["EL FORMATO MIPRES"]["pagina"]) == (
            "mipres.pdf",
            2,
        )


class TestLaFraseQueSeEscribe:
    def test_nombra_el_archivo_y_la_pagina(self, expediente):
        c = _citas(SO0101, ("soportes.pdf", expediente))["LA EPICRISIS"]
        assert c["oracion"] == (
            "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, DE LOS SOPORTES "
            "RADICADOS CON LA FACTURA."
        )
        assert "ÍNTEGRAMENTE VISIBLE" not in c["oracion"]
        assert "ADJUNTO" not in c["oracion"]

    def test_sin_hallazgo_se_ofrece(self):
        c = _citas(SO0101)["LA EPICRISIS"]
        assert c["oracion"] == "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS."

    def test_con_varios_cada_uno_su_oracion(self, expediente):
        otro = _pdf([f"MIPRES {CUPS}"])  # titulada MIPRES, con el CUPS
        u = us.ubicar_para_la_pantalla(
            "NO SE ADJUNTA LA EPICRISIS NI EL MIPRES",
            "SO0101",
            _radicados(("soportes.pdf", expediente), ("mipres.pdf", otro)),
            CUPS,
        )
        texto, _ = us.con_las_citas("ESE HUS NO ACEPTA LA GLOSA.", u)
        assert "SOPORTES.PDF, PÁGINA 3" in texto and "MIPRES.PDF, PÁGINA 1" in texto


class TestElMotorLoNombra:
    """Integración: el motor nombra la página real, con los PDF del índice de Y:."""

    async def test_el_dictamen_nombra_la_pagina_del_soporte(
        self, monkeypatch, tmp_path, expediente
    ):
        _con_indice(
            monkeypatch,
            tmp_path,
            {FACTURA: [("EPI_900006037_HUS601111.pdf", "EPI", "epicrisis", expediente)]},
        )
        r = await _motor(monkeypatch).analizar(
            _glosa(texto=SO0101, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = " ".join(r.dictamen.upper().split())
        assert "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS601111.PDF, PÁGINA 3" in d
        assert "ÍNTEGRAMENTE VISIBLE" not in d

    async def test_sin_el_documento_no_inventa_pagina(self, monkeypatch, tmp_path):
        vacio = _pdf(["PORTADA", "OTRA COSA"])  # la epicrisis NO está
        _con_indice(
            monkeypatch,
            tmp_path,
            {FACTURA: [("HEV_900006037_HUS601111.pdf", "HEV", "historia_clinica", vacio)]},
        )
        r = await _motor(monkeypatch).analizar(
            _glosa(texto=SO0101, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = " ".join(r.dictamen.upper().split())
        assert "OBRA EN EL ARCHIVO" not in d
        assert "ÍNTEGRAMENTE VISIBLE" not in d
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in d
