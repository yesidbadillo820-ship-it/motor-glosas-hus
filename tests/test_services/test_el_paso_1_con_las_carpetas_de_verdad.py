"""Lo que mostró el paso 1 con las carpetas de verdad (17-11-2026).

Yesid abrió «Radicar facturas nuevas» por primera vez con lo real. De 18.291
facturas por radicar, la pantalla marcaba 2 como LISTAS, y ninguna lo estaba:

- la HUS465936 (FOMAG) y la HUS4899382 (Dispensario) llevaban desde febrero y
  marzo en la carpeta de Facturación. Salían «LISTA PARA RADICAR (el DGH no
  trae la fecha de la factura…)»: el motor decía LISTA de una factura de la
  que no sabía si estaba a tiempo. Ahora, sin la fecha, no sale LISTA: dice
  que no se sabe y que hay que confirmarla.
- «12. MALLAS SSS» salía como entidad. Es una carpeta de «Radicacion Digital -
  Carpeta 2», que es de manejo interno. Fuera de las carpetas de mes, una
  carpeta solo cuenta como entidad si también lo es en alguna carpeta de mes
  («Con inconvenientes\\NUEVA EPS» sí; «12. MALLAS SSS» no).

Carpetas inventadas, con la forma de las rutas de sus pantallazos.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.db import Base, RadicacionCuentaRecord
from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf
from tests.test_services.test_informe_radicacion_y import HOY, NOV, _completa, _mini


@pytest.fixture
def db_vacia():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    yield s
    s.close()


FEB = "2. FEBRERO 2026 - SOPORTES RADICACION CARPETA 2"
INTERNA = "Radicacion Digital - Carpeta 2"


def _todas(datos: dict) -> list[dict]:
    return datos["facturas"] + datos["fuera_del_periodo"]


def _una(datos: dict, numero: str) -> dict:
    return next(x for x in _todas(datos) if x["factura"] == numero)


class TestSinLaFechaDeLaFacturaNoSaleLista:
    def _informe(self, tmp_path, db):
        rutas = _completa(f"{FEB}/1. COMPARTIDA/FOMAG/ENV-220001/HUS465936", "465936") + _completa(
            f"{NOV}/1. COMPARTIDA/NUEVA EPS/ENV-240001/HUS910001", "910001"
        )
        db.add(
            RadicacionCuentaRecord(
                factura="HUS0000910001",
                envio="240001",
                valor=100_000.0,
                f_factura=datetime(2026, 10, 30),
                entidad="NUEVA EPS",
            )
        )
        db.commit()
        return _mini(tmp_path, rutas, db, hoy=HOY)

    def test_el_veredicto_dice_que_no_se_sabe_la_fecha(self, tmp_path, db_vacia):
        fila = _una(self._informe(tmp_path, db_vacia), "HUS465936")
        assert fila["estado_radicacion"] == inf.ESTADO_PENDIENTE
        assert fila["dias_desde_factura"] is None
        assert not fila["veredicto"].startswith(inf.LISTA_PARA_RADICAR)
        assert fila["veredicto"].startswith(inf.SIN_FECHA_DE_LA_FACTURA)

    def test_el_paso_1_no_la_cuenta_como_lista(self, tmp_path, db_vacia):
        filas = {f["factura"]: f for f in rf.filas_por_radicar(self._informe(tmp_path, db_vacia))}
        assert filas["HUS465936"]["estado"] == rf.NO_LISTA
        assert any("fecha" in m.lower() for m in filas["HUS465936"]["motivos"])

    def test_la_que_tiene_fecha_y_esta_a_tiempo_sigue_lista(self, tmp_path, db_vacia):
        datos = self._informe(tmp_path, db_vacia)
        assert _una(datos, "HUS910001")["veredicto"] == inf.LISTA_PARA_RADICAR
        filas = {f["factura"]: f for f in rf.filas_por_radicar(datos)}
        assert filas["HUS910001"]["estado"] == rf.LISTA

    def test_la_pantalla_ya_no_la_suma_a_las_listas(self, tmp_path, db_vacia):
        p = inf.para_la_pantalla(self._informe(tmp_path, db_vacia))["pendientes"]
        assert (p["facturas"], p["listas"], p["sin_fecha"]) == (2, 1, 1)

    def test_sin_fecha_y_ademas_incompleta_dice_las_dos_cosas(self):
        v = inf.veredicto_antes_de_radicar(None, "CUV", 2)
        assert v.startswith(inf.SIN_FECHA_DE_LA_FACTURA)
        assert "LE FALTA: CUV" in v and "2 NOMBRE(S)" in v

    def test_el_soporte_medico_sigue_yendo_primero(self):
        v = inf.veredicto_antes_de_radicar(None, "", 0, True)
        assert v.startswith(inf.FALTA_SOPORTE_MEDICO)
        assert inf.SIN_FECHA_DE_LA_FACTURA in v

    def test_con_fecha_no_cambia_nada(self):
        assert inf.veredicto_antes_de_radicar(5, "", 0) == inf.LISTA_PARA_RADICAR
        assert "DE56" in inf.veredicto_antes_de_radicar(40, "", 0)


class TestUnaCarpetaDeManejoInternoNoEsUnaEntidad:
    def _informe(self, tmp_path, db):
        rutas = (
            [f"{INTERNA}/12. MALLAS SSS/HUS142500/HUS142500.pdf"]
            + ["Con inconvenientes/NUEVA EPS/HUS910006/HUS910006.pdf"]
            + _completa(f"{NOV}/NUEVA EPS/KARIN/ENV-240003-OK/HUS910005", "910005")
        )
        return _mini(tmp_path, rutas, db, hoy=HOY)

    def test_la_carpeta_interna_no_sale_como_entidad(self, tmp_path, db_vacia):
        fila = _una(self._informe(tmp_path, db_vacia), "HUS142500")
        assert fila["estado_radicacion"] == inf.ESTADO_FUERA_DE_CARPETAS
        assert fila["entidad_carpeta"] == ""
        assert fila["entidad"] == "(sin entidad)"
        # Dónde está se sigue diciendo: no se pierde la carpeta.
        assert "Radicacion Digital - Carpeta 2" in fila["por_que_estado"]
        assert "12. MALLAS SSS" in fila["carpeta"]

    def test_la_que_tambien_es_entidad_en_un_mes_se_conserva(self, tmp_path, db_vacia):
        fila = _una(self._informe(tmp_path, db_vacia), "HUS910006")
        assert fila["estado_radicacion"] == inf.ESTADO_CON_INCONVENIENTES
        assert fila["entidad"] == "NUEVA EPS"

    def test_en_el_paso_1_tampoco(self, tmp_path, db_vacia):
        filas = {f["factura"]: f for f in rf.filas_por_radicar(self._informe(tmp_path, db_vacia))}
        assert "MALLAS" not in filas["HUS142500"]["entidad"]
        assert filas["HUS910006"]["entidad"] == "NUEVA EPS"
