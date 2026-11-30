"""El renglón «Servicio objetado» no llama CUPS al código propio del HUS.

27-11-2026, el ensayo de verdad de la HUS0000580849 de FOMAG (corrida #49 del PC). El
escrito que iba a Horus decía:

    Servicio objetado: CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN
    OTORRINOLARINGOLOGIA (CUPS 890282H)

y el párrafo del mismo escrito, bien: «(CUPS 890282; CÓDIGO PROPIO DEL HUS 890282H)».
890282H es el código con que factura el HUS: el CUPS más la letra del hospital. El CUPS
es 890282. El renglón lo arma el motor (`_linea_servicio_determinista`), así que «✍
Corregir a mano» no lo alcanzaba, y aunque se volviera a analizar salía igual.

Lo arregla un dato de la tabla de CUPS (`cups_del_codigo_propio`), no una red más: el
código se escribe partido solo cuando lo que queda sin el sufijo está en la tabla.
"""

from __future__ import annotations

import pytest

from app.services.cups_soat_service import cups_del_codigo_propio
from app.services.glosa_service import _linea_servicio_determinista
from tests.test_services.test_la_tarifa_de_fomag_la_escribe_el_motor import GLOSA_FOMAG, _analizar

RENGLON = "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA"


class TestElCodigoPropio:
    @pytest.mark.parametrize(
        ("codigo", "cups"),
        [
            ("890282H", "890282"),  # la HUS0000580849
            ("890602S1", "890602"),  # la estancia, con su letra y su número
            ("129A02H", "129A02"),  # un CUPS con letra en medio (HUS0000538275)
            ("012403-18", "012403"),  # el sufijo con guion
            ("12403H", "12403"),  # sin el cero de la izquierda: se deja como viene
            ("890282h", "890282"),
        ],
    )
    def test_el_cups_que_hay_detras(self, codigo, cups):
        assert cups_del_codigo_propio(codigo) == cups

    @pytest.mark.parametrize(
        "codigo",
        [
            "890282",  # ya es un CUPS de la tabla
            "129A02",
            "S11101",  # código del HUS que empieza por letra: no es un CUPS con sufijo
            "FMQ0429",
            "999999H",  # sin el sufijo tampoco está en la tabla: no se sabe qué es
            "",
            None,
        ],
    )
    def test_lo_que_no_es_un_codigo_propio_no_se_parte(self, codigo):
        assert cups_del_codigo_propio(codigo) == ""


class TestElRenglonDelServicio:
    def test_la_hus0000580849(self):
        linea = _linea_servicio_determinista("890282H", "", GLOSA_FOMAG.upper(), "TA0201")
        assert linea == f"{RENGLON} (CUPS 890282; CÓDIGO PROPIO DEL HUS 890282H)"

    def test_un_cups_de_la_tabla_sale_como_siempre(self):
        texto = "TA0201 - TARIFA - CUPS 890201 - CONSULTA - VALOR OBJETADO: $ 50.000"
        linea = _linea_servicio_determinista("", "", texto, "TA0201")
        assert linea == "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL (CUPS 890201)"

    def test_un_codigo_que_no_esta_en_la_tabla_sigue_sin_codigo(self):
        """FMQ0429 no está en la tabla: el renglón sigue saliendo sin el código."""
        texto = (
            "AU0602 - DISPOSITIVOS - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA - "
            "VALOR OBJETADO: $ 85.000 - INCLUIDA"
        )
        linea = _linea_servicio_determinista("FMQ0429", "", texto, "AU0602")
        assert "CUPS" not in linea and "CÓDIGO PROPIO" not in linea


class TestElMotorCompleto:
    def test_el_papel_de_la_hus0000580849(self, monkeypatch):
        """Con el motor completo y la IA reemplazada, como en el PC."""
        from app.utils.html_a_texto import escrito_para_la_entidad

        r, _ = _analizar(monkeypatch, GLOSA_FOMAG)
        texto = escrito_para_la_entidad(r.dictamen)
        assert f"{RENGLON} (CUPS 890282; CÓDIGO PROPIO DEL HUS 890282H)" in texto
        assert "(CUPS 890282H)" not in texto

    def test_sigue_listo_para_radicar(self, monkeypatch):
        """El 890282 del renglón sale en la glosa (dentro de 890282H): el freno del código
        sin fuente no lo toma por inventado."""
        import app.services.glosa_service as gs

        from app.services import frenos_del_escrito as F
        from app.services.marcas_de_bloqueo import separar_datos_y_defectos

        r, _ = _analizar(monkeypatch, GLOSA_FOMAG)
        defectos, _datos = separar_datos_y_defectos(gs._bloqueos_para_radicar(r.dictamen, None))
        assert defectos == []
        assert F.codigos_sin_fuente(gs._todo_el_escrito(r.dictamen), GLOSA_FOMAG) == []
