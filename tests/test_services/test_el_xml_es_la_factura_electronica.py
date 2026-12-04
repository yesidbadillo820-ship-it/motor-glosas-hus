"""El XML de la factura es la factura electrónica (P-250, 24-11-2026).

El XML que valida la DIAN (el AttachedDocument, «xml_cufe»: `ad0900…xml`) es la
factura electrónica de venta; el PDF es solo su representación gráfica. El motor
solo contaba el PDF (`FEV_…`), y en cada glosa de tarifa (TA, FA, DE) con el XML
en el expediente decía «Falta la factura electrónica… ⛔ NO RADICAR TODAVÍA». Salió
en la HUS0000574344 (PROTEGER). Yesid, ese día: «para mañana no quiero trabas ni
peros».

Y dos daños del motor que salieron el mismo día, con la misma factura:
- la red de los códigos cambiaba un código SOAT por el de la glosa («EL CÓDIGO
  38625 VALE…» → «EL CÓDIGO TA0101 VALE…»);
- el prompt le pedía a la IA «detectar vicios por sí misma», y escribió un «vicio
  de modificación unilateral del contrato» con una entidad sin contrato.
"""

from __future__ import annotations

from app.services.catalogo_glosas import (
    cumple_el_pedido,
    la_causal_tiene_su_soporte,
    soportes_que_pide,
)

XML = {
    "tipo": "xml_cufe",
    "nombre_archivo": "ad09000060370002600603958.xml",
    "ruta": "Y:/x/ad09000060370002600603958.xml",
}
HC = {"tipo": "historia_clinica", "nombre_archivo": "HEV_1.pdf", "ruta": "Y:/x/HEV_1.pdf"}


class _Indice:
    def __init__(self, soportes):
        self.soportes = soportes

    def lookup(self, factura, auto_rebuild=True):  # noqa: ARG002
        return list(self.soportes)

    def stats(self):
        return {}


class TestLaRegla:
    def test_el_xml_cumple_la_factura_electronica(self):
        assert "factura_electronica" in soportes_que_pide("TA0101")
        assert cumple_el_pedido("xml_cufe", soportes_que_pide("TA0101")) == "factura_electronica"
        assert la_causal_tiene_su_soporte(soportes_que_pide("TA0101"), {"xml_cufe"})

    def test_lo_demas_no_cambia(self):
        assert not la_causal_tiene_su_soporte(soportes_que_pide("TA0101"), {"historia_clinica"})
        assert la_causal_tiene_su_soporte(("factura_electronica",), {"factura_electronica"})
        assert cumple_el_pedido("", ("factura_electronica",)) == ""
        # Una causal que no pide la factura no se da por cumplida con el XML.
        assert not la_causal_tiene_su_soporte(("epicrisis",), {"xml_cufe"})


class TestElEscritoYaNoDiceQueFalta:
    def test_con_el_xml_en_el_expediente(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.services.glosa_service import GlosaService

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([XML, HC]))
        assert GlosaService._falta_el_soporte_de_la_causal(None, "HUS0000574344", "TA0101") == []

    def test_sin_el_xml_sigue_faltando(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.services.glosa_service import GlosaService

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([HC]))
        assert GlosaService._falta_el_soporte_de_la_causal(None, "HUS0000574344", "TA0101") == [
            "la factura electrónica"
        ]


class TestLaPantalla:
    def test_el_panel_de_analizar(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.api.routers.analizar import _evidencia_de_los_soportes

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([XML, HC]))
        d = _evidencia_de_los_soportes(None, "HUS0000574344", "TA0101", None)
        assert d["faltan"] == []
        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([HC]))
        d = _evidencia_de_los_soportes(None, "HUS0000574344", "TA0101", None)
        assert d["faltan"] == ["la factura electrónica"]

    def test_la_bandeja_marca_el_xml_como_el_que_pide_la_causal(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.services.bandeja_glosas import soportes_de

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([XML, HC]))
        d = soportes_de("HUS0000574344", "TA0101")
        xml = next(s for s in d["soportes"] if s["tipo"] == "xml_cufe")
        assert xml["exigido"] is True
        assert "TA0101" in (xml.get("por_que") or "")


class TestLosDosDanosDelMotor:
    def test_un_codigo_soat_no_se_cambia_por_el_de_la_glosa(self):
        from app.services.glosa_service import _normalizar_codigo_dictamen

        texto = "EN ESE DECRETO, EL CÓDIGO 38625 VALE 26,64 SALARIOS MÍNIMOS DIARIOS."
        assert _normalizar_codigo_dictamen(texto, "TA0101") == texto
        # El control: un número que no es código de nada sí se corrige.
        assert "TA0101" in _normalizar_codigo_dictamen("LA GLOSA CÓDIGO 9999 NO PROCEDE.", "TA0101")

    def test_la_ia_no_inventa_vicios(self):
        from app.services.glosa_ia_prompts import get_system_prompt

        prompt = get_system_prompt("TA", "PROTEGER EPS S.A.S.")
        assert "intenta detectar vicios por ti mismo" not in prompt
        assert "NO nombres vicios" in prompt


class TestLosNombresDelPanel:
    """24-11-2026, la pantalla de la HUS0000574344: «Hay en el expediente: xml_cufe
    (ad09….xml)», «pde (PDE_….pdf)», «otro (….zip)». El gestor ve nombres, no claves."""

    def test_ningun_tipo_sale_crudo(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.api.routers.analizar import _evidencia_de_los_soportes

        otros = [
            {"tipo": "pde", "nombre_archivo": "PDE_1.pdf", "ruta": "Y:/x/PDE_1.pdf"},
            {"tipo": "otro", "nombre_archivo": "1.zip", "ruta": "Y:/x/1.zip"},
            {"tipo": "raro_nuevo", "nombre_archivo": "R.pdf", "ruta": "Y:/x/R.pdf"},
        ]
        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([XML, HC, *otros]))
        d = _evidencia_de_los_soportes(None, "HUS0000574344", "TA0101", None)
        nombres = {h["tipo"]: h["nombre"] for h in d["hay_en_el_expediente"]}
        assert nombres["xml_cufe"] == "el XML de la factura"
        assert nombres["pde"] == "la evidencia del envío del trámite"
        assert nombres["otro"] == nombres["raro_nuevo"] == "otro documento"
        assert not any("_" in n for n in nombres.values())
