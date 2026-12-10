"""El CUV y el RIPS de la factura, para GENESIS (P-263, 09-12-2026).

El 25-11-2026 el robot de GENESIS los recibió a mano, con su ruta de Z: el
`ResultadosDoker_HUS574344_….json` (el CUV) y el `Rips_HUS574344.json`. Desde la ventana
de «Marcar radicada» los busca el motor (`app/services/cuv_y_rips.py`). Lo que se cuida:
- qué es cada archivo lo dice su nombre (el índice toma por RIPS cualquier .json sin
  «CUV», también el del validador);
- los dos salen de la MISMA carpeta: el CUV valida ESE RIPS;
- primero el servidor de radicación y, si ahí no están, el de facturación electrónica;
- si hay dos, no se escoge: se dice, y el robot la deja para una persona;
- si los servidores no contestan, se dice, sin colgar al robot.

Con carpetas armadas a propósito; nada de un servidor de verdad ni de pacientes.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from app.services import bandeja_glosas
from app.services import cuv_y_rips as cr

Z = r"Z:\10. OCTUBRE 2026 - SOPORTES RADICACION\PROTEGER\ENV-001"
OTRA = r"Z:\11. NOVIEMBRE 2026 - SOPORTES RADICACION\PROTEGER\ENV-007"


def _indice(monkeypatch, rutas):
    filas = [{"ruta": r, "tipo": "rips", "nombre_archivo": r.split("\\")[-1]} for r in rutas]
    monkeypatch.setattr(bandeja_glosas, "_filas_del_indice", lambda factura: filas)


class TestQueEsCadaArchivo:
    @pytest.mark.parametrize(
        "nombre",
        [
            "ResultadosDoker_HUS574344_20261025.json",
            "ResultadosMSPS_HUS574344.json",
            "HUS468334_CUV.json",
            "resultadosdoker_hus1.JSON",
        ],
    )
    def test_el_del_validador(self, nombre):
        assert cr.es_el_cuv(nombre) and not cr.es_el_rips(nombre)

    @pytest.mark.parametrize(
        "nombre", ["Rips_HUS574344.json", "RIPS HUS574344.json", "HUS574344.json"]
    )
    def test_el_rips(self, nombre):
        assert cr.es_el_rips(nombre) and not cr.es_el_cuv(nombre)

    @pytest.mark.parametrize(
        "nombre", ["EnvioDoker_HUS574344.json", "HUS574344.pdf", "FURIPS_HUS574344.json"]
    )
    def test_ni_uno_ni_otro(self, nombre):
        assert not cr.es_el_rips(nombre) and not cr.es_el_cuv(nombre)


class TestUnaCarpeta:
    def test_el_par(self):
        cuv, rips, problema = cr.par_de_una_carpeta(
            [
                Z + r"\ResultadosDoker_HUS574344_1.json",
                Z + r"\Rips_HUS574344.json",
                Z + r"\HUS574344.pdf",
            ],
            "574344",
        )
        assert cuv.endswith("ResultadosDoker_HUS574344_1.json")
        assert rips.endswith("Rips_HUS574344.json") and problema == ""

    def test_lo_de_otra_factura_no_cuenta(self):
        cuv, rips, _ = cr.par_de_una_carpeta(
            [Z + r"\Rips_HUS574345.json", Z + r"\ResultadosDoker_HUS574344_1.json"], "574344"
        )
        assert cuv and rips == ""

    def test_dos_rips_no_se_escoge(self):
        cuv, rips, problema = cr.par_de_una_carpeta(
            [
                Z + r"\ResultadosDoker_HUS574344_1.json",
                Z + r"\Rips_HUS574344.json",
                Z + r"\HUS574344.json",
            ],
            "574344",
        )
        assert cuv == rips == ""
        assert problema.startswith("hay 2 RIPS") and "HUS574344.json" in problema

    def test_el_mismo_nombre_dos_veces_es_uno(self):
        """En Windows RIPS, Rips y rips son la misma carpeta: el archivo sale repetido."""
        cuv, rips, problema = cr.par_de_una_carpeta(
            [Z + r"\RIPS\HUS574344.json", Z + r"\Rips\HUS574344.json"], "574344"
        )
        assert rips and problema == ""


class TestElServidorDeRadicacion:
    def test_el_par_de_una_carpeta(self, monkeypatch):
        """El índice los trae los dos como «rips»: lo dice el nombre."""
        _indice(
            monkeypatch, [Z + r"\ResultadosDoker_HUS574344_1.json", Z + r"\Rips_HUS574344.json"]
        )
        h = cr.del_servidor_de_radicacion("HUS0000574344")
        assert h["cuv"].endswith("ResultadosDoker_HUS574344_1.json")
        assert h["rips"].endswith("Rips_HUS574344.json")
        assert h["fuente"] == cr.DE_RADICACION

    def test_en_dos_carpetas_no_se_escoge(self, monkeypatch):
        _indice(
            monkeypatch,
            [
                Z + r"\ResultadosDoker_HUS574344_1.json",
                Z + r"\Rips_HUS574344.json",
                OTRA + r"\ResultadosDoker_HUS574344_2.json",
                OTRA + r"\Rips_HUS574344.json",
            ],
        )
        h = cr.del_servidor_de_radicacion("HUS0000574344")
        assert "cuv" not in h and "2 carpetas" in h["problema"] and "no escoge" in h["problema"]

    def test_el_cuv_y_el_rips_en_carpetas_distintas_no_se_juntan(self, monkeypatch):
        _indice(
            monkeypatch, [Z + r"\ResultadosDoker_HUS574344_1.json", OTRA + r"\Rips_HUS574344.json"]
        )
        h = cr.del_servidor_de_radicacion("HUS0000574344")
        assert "cuv" not in h
        assert "el CUV, pero no el RIPS" in h["problema"]
        assert "el RIPS (.json), pero no el CUV" in h["problema"]

    def test_sin_nada(self, monkeypatch):
        _indice(monkeypatch, [Z + r"\HUS574344.pdf"])
        h = cr.del_servidor_de_radicacion("HUS0000574344")
        assert h["problema"] == f"En {cr.DE_RADICACION} no están el CUV ni el RIPS de la factura."


@pytest.fixture
def net22(tmp_path, monkeypatch):
    """La carpeta de la factura en net22, con su subcarpeta RIPS."""
    from app.services import rips_localizador

    carpeta = tmp_path / "202610" / "FACTURAS_SALUD" / "HUS574344"
    (carpeta / "RIPS").mkdir(parents=True)
    vistos = []

    def candidatas(factura, fecha, meses_alrededor=1, raiz=None):
        vistos.append(fecha)
        return [carpeta], [fecha[:7]], ""

    monkeypatch.setattr(rips_localizador, "carpetas_candidatas", candidatas)
    return SimpleNamespace(rips=carpeta / "RIPS", vistos=vistos)


class TestElServidorDeFacturacion:
    def test_el_par_de_la_carpeta_rips(self, net22):
        (net22.rips / "HUS574344.json").write_text("{}", encoding="utf-8")
        (net22.rips / "ResultadosDoker_HUS574344_9.json").write_text("{}", encoding="utf-8")
        (net22.rips / "EnvioDoker_HUS574344_9.json").write_text("{}", encoding="utf-8")
        h = cr.del_servidor_de_facturacion("HUS0000574344", ["202610"])
        assert h["fuente"] == cr.DE_FACTURACION
        assert h["rips"].endswith("HUS574344.json") and h["cuv"].endswith("_9.json")
        assert net22.vistos == ["2026-10-01"]

    def test_sin_los_meses_no_se_busca_a_ciegas(self, net22):
        h = cr.del_servidor_de_facturacion("HUS0000574344", [])
        assert "no se buscó" in h["problema"] and net22.vistos == []

    def test_sin_la_carpeta(self, tmp_path, monkeypatch):
        from app.services import rips_localizador

        monkeypatch.setattr(
            rips_localizador,
            "carpetas_candidatas",
            lambda *a, **k: ([tmp_path / "no-existe"], [], ""),
        )
        h = cr.del_servidor_de_facturacion("HUS0000574344", ["202610", "202609"])
        assert "no está la carpeta" in h["problema"] and "202610, 202609" in h["problema"]


class TestBuscar:
    def test_primero_el_de_radicacion(self, monkeypatch, net22):
        _indice(
            monkeypatch, [Z + r"\ResultadosDoker_HUS574344_1.json", Z + r"\Rips_HUS574344.json"]
        )
        (net22.rips / "HUS574344.json").write_text("{}", encoding="utf-8")
        h = cr.buscar("HUS0000574344", ["202610"])
        assert h["fuente"] == cr.DE_RADICACION and h["problema"] == ""
        assert net22.vistos == []  # no hizo falta ir a net22

    def test_si_no_esta_ahi_net22(self, monkeypatch, net22):
        _indice(monkeypatch, [])
        (net22.rips / "HUS574344.json").write_text("{}", encoding="utf-8")
        (net22.rips / "ResultadosDoker_HUS574344_9.json").write_text("{}", encoding="utf-8")
        h = cr.buscar("HUS0000574344", ["202610"])
        assert h["fuente"] == cr.DE_FACTURACION and h["cuv"] and h["rips"]

    def test_si_en_radicacion_hay_dos_no_va_a_net22(self, monkeypatch, net22):
        """Dos en el de radicación es una duda de verdad: no se tapa con el de net22."""
        _indice(
            monkeypatch,
            [
                Z + r"\ResultadosDoker_HUS574344_1.json",
                Z + r"\ResultadosDoker_HUS574344_2.json",
                Z + r"\Rips_HUS574344.json",
            ],
        )
        (net22.rips / "HUS574344.json").write_text("{}", encoding="utf-8")
        (net22.rips / "ResultadosDoker_HUS574344_9.json").write_text("{}", encoding="utf-8")
        h = cr.buscar("HUS0000574344", ["202610"])
        assert h["cuv"] == "" and "no escoge" in h["problema"] and net22.vistos == []

    def test_sin_ninguno_dice_lo_de_los_dos(self, monkeypatch, net22):
        _indice(monkeypatch, [])
        h = cr.buscar("HUS0000574344", ["202610"])
        assert h["cuv"] == h["rips"] == ""
        assert cr.DE_RADICACION in h["problema"] and cr.DE_FACTURACION in h["problema"]

    def test_sin_factura(self):
        assert cr.buscar("", ["202610"])["problema"] == "La glosa no tiene factura."


class TestSinColgarAlRobot:
    GLOSA = SimpleNamespace(
        factura="HUS0000574344", fecha_radicacion_factura=None, fecha_recepcion=None
    )

    def test_si_los_servidores_no_contestan_lo_dice(self, monkeypatch):
        monkeypatch.setattr(cr, "buscar", lambda f, p: time.sleep(2) or {})
        h = cr.de_la_glosa(self.GLOSA, espera_s=0.05)
        assert h["problema"] == "Los servidores de la factura no respondieron a tiempo."
        assert h["cuv"] == h["rips"] == ""

    def test_si_se_cae_lo_dice(self, monkeypatch):
        def cae(factura, periodos):
            raise OSError("la red no contestó")

        monkeypatch.setattr(cr, "buscar", cae)
        h = cr.de_la_glosa(self.GLOSA)
        assert h["problema"] == "No se pudieron buscar: la red no contestó"

    def test_con_los_meses_de_la_glosa(self, monkeypatch):
        vistos = []
        monkeypatch.setattr(cr, "buscar", lambda f, p: vistos.append((f, p)) or {"cuv": "x"})
        assert cr.de_la_glosa(self.GLOSA) == {"cuv": "x"}
        assert vistos == [("HUS0000574344", [])]
