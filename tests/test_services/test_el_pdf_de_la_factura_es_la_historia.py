"""El PDF que el servidor nombra solo con el número de la factura es la historia clínica.

Yesid, 03-11-2026, sobre la glosa #5119 (COMPAÑIA MUNDIAL SOAT, factura
HUS0000555686, SO0201): «el pdf trae la historia clínica». Y a la pregunta de
qué traen los PDF que en el servidor de radicación se llaman SOLO con el número
de la factura («HUS555686.pdf», sin HEV_, EPI_ ni FEV_): «Siempre la historia».

El índice de soportes los dejaba como «OTRO», y por eso el escrito salía con
«⛔ NO RADICAR TODAVÍA: para responder una glosa SO0201 hace falta la historia
clínica… y no aparece en el expediente», con la historia adentro.
"""

from __future__ import annotations

import json

import pytest

from app.services.soportes_autodiscovery_service import _clasificar_archivo

# El expediente de la #5119 como lo mostró la pantalla (FURIPS, OTRO, RIPS).
EXPEDIENTE_5119 = [
    "FURIPS.pdf",
    "HUS555686.pdf",
    "HUS555686.json",
    "ResultadosDoker_HUS555686_260826203529956.json",
]


class TestElNombreSoloConLaFactura:
    @pytest.mark.parametrize("nombre", ["HUS555686.pdf", "HUS0000555686.PDF", "hus555686.pdf"])
    def test_es_la_historia_clinica(self, nombre):
        assert _clasificar_archivo(nombre) == ("HEV", "historia_clinica")

    @pytest.mark.parametrize(
        "nombre,tipo",
        [
            ("FEV_900006037_HUS555686.pdf", "factura_electronica"),
            ("EPI_900006037_HUS555686.pdf", "epicrisis"),
            ("HUS555686.json", "rips"),
            ("HUS555686.xml", "xml_cufe"),
            ("HUS555686_CUV.json", "cuv"),
            ("FURIPS.pdf", "furips"),
        ],
    )
    def test_lo_demas_sigue_igual(self, nombre, tipo):
        assert _clasificar_archivo(nombre)[1] == tipo

    @pytest.mark.parametrize(
        "nombre", ["HUS555686_ANEXO.pdf", "HUS555686 (1).pdf", "ACTA_HUS555686.pdf"]
    )
    def test_con_algo_mas_en_el_nombre_no_se_adivina(self, nombre):
        """Solo el número de la factura, como lo dijo Yesid: otro nombre no."""
        assert _clasificar_archivo(nombre) is None


class TestYaNoFaltaLaHistoria:
    def test_la_so0201_de_la_5119_no_sale_con_el_no_radicar(self, monkeypatch):
        from app.services import soportes_autodiscovery_service as svc
        from app.services.glosa_service import GlosaService

        soportes = []
        for nombre in EXPEDIENTE_5119:
            clase = _clasificar_archivo(nombre)
            soportes.append({"nombre_archivo": nombre, "tipo": clase[1] if clase else "otro"})

        class _Idx:
            def lookup(self, factura, auto_rebuild=True):
                return soportes if "555686" in (factura or "") else []

            def stats(self):
                return {}

        monkeypatch.setattr(svc, "get_indexer", lambda: _Idx())
        faltan = GlosaService.__new__(GlosaService)._falta_el_soporte_de_la_causal(
            "HUS0000555686", "SO0201"
        )
        assert faltan == []


class TestElIndiceQueYaEstaGuardado:
    def test_lo_guardado_como_otro_se_clasifica_otra_vez(self, tmp_path, monkeypatch):
        """El índice del PC ya tiene esos PDF como «otro»: al arrancar se
        corrigen por su nombre, sin volver a recorrer el servidor."""
        from app.services import soportes_autodiscovery_service as svc

        raiz = tmp_path / "radicacion"
        raiz.mkdir()
        cache = tmp_path / "indice.json"
        fila = {
            "factura": "HUS555686",
            "factura_norm": "555686",
            "tipo": "otro",
            "tipo_codigo": "OTRO",
            "ruta": str(raiz / "HUS555686.pdf"),
            "nombre_archivo": "HUS555686.pdf",
            "extension": ".pdf",
            "eps": None,
            "env": None,
            "mes": None,
            "anio": None,
            "tamano_kb": 900,
            "fecha_mod": 0.0,
        }
        cache.write_text(
            json.dumps(
                {
                    "raiz": str(raiz),
                    "version_metadatos": svc.VERSION_METADATOS,
                    "construido_en": 1.0,
                    "archivos_indexados": 1,
                    "firmas": {},
                    "indice": {"555686": [fila]},
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(cache))
        idx = svc.SoportesIndexer(raiz=str(raiz))
        entrada = idx._indice["555686"][0]
        assert (entrada.tipo_codigo, entrada.tipo) == ("HEV", "historia_clinica")
