"""Fase 4 del plan del 03-11-2026: las resoluciones del hospital en la ficha.

Yesid, 03-11-2026: «en la parte donde dice soporte que necesita la glosa se
deberian colocar esos soportes que te digo que estan en la ruta y hablan de que
no es necesario enviar la hoja de compra de estos materiales y en su defecto
colocar tambien el pdf con los valores de estos materiales de osteosintesis».

La carpeta es la de su listado (RESOLUCIONES_HUS_LISTADO.csv, 515 archivos):
`\\\\Prime\\servidor_cartera_glosas\\…\\2. NORMATIVIDAD\\RESOLUCIONES HOSPITAL
UNIVERSITARIO DE SANTANDER`. Por ahora van las dos de osteosíntesis, cuyas
fechas ya tiene el motor (`maos`). La Res. 288 de 2025 (insumos) entra cuando
se lea: sin leerla no se sabe desde cuándo rige.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import maos
from app.services import resoluciones_hus as rh


def test_las_fechas_salen_del_mismo_lugar_que_los_precios():
    por_numero = {r["numero"]: r for r in maos.RESOLUCIONES}
    for norma in rh.CATALOGO:
        res = por_numero[norma["numero"]]
        assert (norma["desde"], norma["hasta"]) == (res["desde"], res["hasta"])


def test_las_rutas_son_de_la_carpeta_y_no_se_salen():
    for norma in rh.CATALOGO:
        for _, relativa in norma["archivos"]:
            assert not relativa.startswith(("\\", "/")) and ".." not in relativa


class TestCualesVanConLaGlosa:
    def test_con_material_de_osteosintesis_van_las_dos_la_vigente_primero(self):
        normas = rh.normas_para(["FMO00487", "FMO01702"], [], date(2026, 9, 30))
        assert [n["clave"] for n in normas] == ["res100-2026", "res194-2025"]

    def test_una_factura_radicada_antes_del_7_de_marzo_solo_la_194(self):
        normas = rh.normas_para(["FMO00487"], [], date(2026, 2, 20))
        assert [n["clave"] for n in normas] == ["res194-2025"]

    def test_sin_fecha_van_las_dos(self):
        assert len(rh.normas_para(["FMO00487"], [], None)) == 2

    def test_la_observacion_de_factura_de_compra_con_material(self):
        obs = ["SE OBJETA INSUMOS DE MOT SIN SOPORTE DE FACTURA DE COMPRA"]
        assert rh.normas_para(["FMO01645"], obs, None)

    def test_sin_material_de_osteosintesis_ninguna(self):
        assert rh.normas_para(["FMQ1535", "129A02H"], ["NO SE RECONOCE ESTANCIA"], None) == []


class TestElArchivo:
    @pytest.fixture
    def raiz(self, tmp_path, monkeypatch):
        monkeypatch.setenv("RESOLUCIONES_HUS_RAIZ", str(tmp_path))
        return tmp_path

    def _crear(self, raiz, clave, cual):
        norma = next(n for n in rh.CATALOGO if n["clave"] == clave)
        relativa = dict(norma["archivos"])[cual]
        ruta = raiz.joinpath(*relativa.split("\\"))
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(b"%PDF-1.4 prueba")
        return ruta

    def test_se_encuentra_en_la_carpeta(self, raiz):
        ruta = self._crear(raiz, "res100-2026", "anexo")
        assert rh.ruta_del_archivo("res100-2026", "anexo") == ruta

    def test_lo_que_no_esta_en_el_catalogo_no_se_abre(self, raiz):
        self._crear(raiz, "res100-2026", "anexo")
        assert rh.ruta_del_archivo("res999-2026", "anexo") is None
        assert rh.ruta_del_archivo("res100-2026", "..\\..\\clave.txt") is None

    def test_si_no_esta_en_la_carpeta_lo_dice(self, raiz):
        assert rh.ruta_del_archivo("res100-2026", "anexo") is None
        estado = rh.para_la_ficha(["FMO00487"], [], None)
        assert all(not a["esta"] for n in estado for a in n["archivos"])
