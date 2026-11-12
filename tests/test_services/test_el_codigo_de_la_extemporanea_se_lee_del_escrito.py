"""El código de respuesta de un texto fijo se lee del escrito cuando no está guardado.

12-11-2026 — CASO REAL. La consulta que Yesid corrió en el PC de cartera mostró
1.919 glosas con el escrito «ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA…» y el código
de respuesta vacío (solo 16 tenían RE9502). Son las que contesta la importación
de la recepción: escribe el texto fijo y no guarda el código.

Sin código guardado, el Formato DGH les ponía RE9901 de relleno y el robot de
radicación recibía el código vacío. La decisión de Yesid es RE9502 (CO-04).
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.db import GlosaRecord
from app.services import recepcion_service
from app.services.codigo_de_respuesta import del_texto_fijo, guardado_o_del_texto_fijo
from app.services.exportar_dgh import codigo_respuesta_efectivo, generar_filas_dgh
from app.services.glosa_service import generar_texto_extemporanea_condicional

EXTEMPORANEA_DE_LA_IMPORTACION = recepcion_service._dictamen_extemporanea(
    "ENTIDAD FICTICIA A", "HUS0000990001", 34
)
RATIFICADA_DE_LA_IMPORTACION = recepcion_service._dictamen_ratificada(
    "ENTIDAD FICTICIA A", "HUS0000990002", ""
)
CON_CUADRO_RE9602 = (
    "<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th><th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA0201</td><td>$ 25.000</td><td><b>RE9602</b></td></tr></table>"
    "<div>ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE TARIFAS.</div>"
)


def _glosa(**kw):
    base = dict(codigo_respuesta=None, dictamen="", modelo_ia="importacion_recepcion")
    base.update(kw)
    return SimpleNamespace(**base)


class TestSeLeeDelTextoFijo:
    def test_la_extemporanea_de_la_importacion_es_RE9502(self):
        assert del_texto_fijo(EXTEMPORANEA_DE_LA_IMPORTACION) == "RE9502"

    def test_la_ratificada_de_la_importacion_es_RE9901(self):
        assert del_texto_fijo(RATIFICADA_DE_LA_IMPORTACION) == "RE9901"

    def test_la_variante_condicional_no_es_el_texto_fijo(self):
        """Con fechas leídas del texto y sin confirmar, el motor no afirma la
        extemporaneidad: de ese escrito no se saca código."""
        condicional = generar_texto_extemporanea_condicional(34, "2026-09-01", "2026-10-20")
        assert del_texto_fijo(f"<p>{condicional}</p>") == ""

    def test_de_un_escrito_cualquiera_no_se_saca_codigo(self):
        """Aunque su cuadro diga RE9602: lo que va al DGH sin código guardado
        sigue siendo DGH-18 mientras Yesid decide P-07."""
        assert del_texto_fijo(CON_CUADRO_RE9602) == ""

    @pytest.mark.parametrize("vacio", [None, "", "   "])
    def test_sin_escrito_no_hay_codigo(self, vacio):
        assert del_texto_fijo(vacio) == ""

    def test_el_codigo_guardado_manda(self):
        g = _glosa(codigo_respuesta=" re9702 ", dictamen=EXTEMPORANEA_DE_LA_IMPORTACION)
        assert guardado_o_del_texto_fijo(g) == "RE9702"

    def test_sin_guardado_va_el_del_texto_fijo(self):
        assert (
            guardado_o_del_texto_fijo(_glosa(dictamen=EXTEMPORANEA_DE_LA_IMPORTACION)) == "RE9502"
        )
        assert guardado_o_del_texto_fijo(_glosa(dictamen=CON_CUADRO_RE9602)) == ""


class TestElFormatoDGH:
    def test_la_extemporanea_sin_codigo_guardado_va_con_RE9502(self):
        """El caso del PC: antes salía RE9901."""
        assert (
            codigo_respuesta_efectivo(_glosa(dictamen=EXTEMPORANEA_DE_LA_IMPORTACION)) == "RE9502"
        )

    def test_la_ratificada_sin_codigo_guardado_va_con_RE9901(self):
        assert codigo_respuesta_efectivo(_glosa(dictamen=RATIFICADA_DE_LA_IMPORTACION)) == "RE9901"

    def test_el_texto_fijo_del_lote_sin_codigo_ya_no_es_RE9501(self):
        g = _glosa(dictamen="<p>otro texto</p>", modelo_ia="pre-analisis/texto_fijo/EXTEMPORANEA")
        assert codigo_respuesta_efectivo(g) == "RE9502"

    def test_un_no_se_acepta_sin_codigo_sigue_con_RE9901(self):
        """DGH-18: no cambia."""
        assert (
            codigo_respuesta_efectivo(_glosa(dictamen=CON_CUADRO_RE9602, modelo_ia="x")) == "RE9901"
        )

    def test_el_codigo_guardado_no_se_toca(self):
        g = _glosa(codigo_respuesta="RE9602", dictamen=EXTEMPORANEA_DE_LA_IMPORTACION)
        assert codigo_respuesta_efectivo(g) == "RE9602"

    def test_en_la_fila_del_excel(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        try:
            g = GlosaRecord(
                eps="ENTIDAD FICTICIA A",
                paciente="N/A",
                factura="HUS0000990001",
                codigo_glosa="TA0201",
                valor_objetado=25_000,
                estado="EXTEMPORANEA",
                workflow_state="EXTEMPORANEA",
                dictamen=EXTEMPORANEA_DE_LA_IMPORTACION,
                modelo_ia="importacion_recepcion",
                dias_radicacion_dgh=34,
                creado_en=datetime.now(timezone.utc),
            )
            db.add(g)
            db.commit()
            assert g.codigo_respuesta is None
            fila = generar_filas_dgh(db, [g])[0]
            assert fila["CODIGO RESPUESTA"] == "RE9502"
        finally:
            db.close()
