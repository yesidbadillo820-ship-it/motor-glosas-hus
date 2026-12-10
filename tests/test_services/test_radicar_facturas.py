"""Radicar facturas, paso 1: Revisar (04-11-2026, RF-10 y RF-11).

Yesid: «Escoger entidad/mes y ver facturas LISTA o NO LISTA con el porqué».
Se prueba con los mismos datos inventados del informe de Y: (`pendientes` y
`recorrido`), para que las dos cuentas no se puedan separar: lo que el informe
dice pendiente, el paso Revisar lo muestra igual.
"""

from __future__ import annotations

import json
from datetime import date

import pytest

from app.services import radicar_facturas as rf
from tests.test_services.test_informe_radicacion_y import (  # noqa: F401 — fixtures
    db_vacia,
    pendientes,
    recorrido,
)


@pytest.fixture
def datos_pendientes(request):
    """El informe de Y: de `test_informe_radicacion_y.pendientes`."""
    return request.getfixturevalue("pendientes")


@pytest.fixture
def datos_recorrido(request):
    """El informe con net22 de `test_informe_radicacion_y.recorrido`."""
    return request.getfixturevalue("recorrido")


@pytest.fixture(autouse=True)
def el_dia_del_informe(monkeypatch):
    """11-11-2026: el paso 1 cuenta los días hábiles a HOY, no al día del
    informe. Los datos inventados son del 04-11-2026: ese es «hoy» aquí, para
    que la prueba no cambie de resultado con el calendario."""
    monkeypatch.setattr(rf, "hoy", lambda: date(2026, 11, 4))


def _fila(datos, numero):
    return next(f for f in rf.filas_por_radicar(datos) if f["factura"] == numero)


@pytest.fixture
def guardado(datos_pendientes, tmp_path):
    destino = tmp_path / "revisar.json"
    rf.guardar(datos_pendientes, destino)
    return rf.leer(destino)


class TestLasQueFaltanPorRadicar:
    def test_entran_las_que_faltan_y_no_las_radicadas(self, datos_pendientes):
        facturas = {f["factura"] for f in rf.filas_por_radicar(datos_pendientes)}
        # 910004 (envío «OK»), 910005 (carpeta de la entidad) y 910007 (el DGH
        # la tiene radicada) no entran.
        assert facturas == {"HUS910001", "HUS910002", "HUS910003", "HUS910006"}

    def test_la_completa_y_a_tiempo_esta_lista(self, datos_pendientes):
        f = _fila(datos_pendientes, "HUS910001")
        assert (f["estado"], f["motivos"]) == ("LISTA", [])
        assert (f["entidad"], f["mes"]) == ("NUEVA EPS", "2026-11")
        assert f["donde"] == "En Y:, en la carpeta de Facturación de NOVIEMBRE 2026"

    def test_la_que_paso_los_22_dias_no_esta_lista(self, datos_pendientes):
        f = _fila(datos_pendientes, "HUS910002")
        assert f["estado"] == "NO LISTA"
        assert any("DE56" in m for m in f["motivos"])

    def test_la_que_no_tiene_el_xml_dice_que_le_falta(self, datos_pendientes):
        f = _fila(datos_pendientes, "HUS910003")
        assert f["estado"] == "NO LISTA"
        assert any(m.startswith("LE FALTA") and "XML" in m for m in f["motivos"])

    def test_con_inconvenientes_le_falta_un_soporte_medico(self, datos_pendientes):
        """RF-11, Yesid: «"Con inconvenientes" significa que le falta un soporte
        médico, NO cambia el estado a radicada»."""
        f = _fila(datos_pendientes, "HUS910006")
        assert f["estado"] == "NO LISTA"
        assert f["motivos"][0].startswith("LE FALTA UN SOPORTE MÉDICO")
        assert f["donde"] == "En Y:, en «Con inconvenientes»"
        assert f["mes"] == "sin-mes"  # no está en carpeta de mes y el DGH no la tiene

    def test_la_expedida_que_no_ha_llegado_a_y(self, datos_recorrido):
        f = _fila(datos_recorrido, "HUS910009")
        assert (f["estado"], f["situacion"]) == ("NO LISTA", "EXPEDIDA, NO HA LLEGADO A Y:")
        assert any("NO HA DEJADO SUS SOPORTES EN Y:" in m for m in f["motivos"])
        assert f["mes"] == "2026-09"  # el de la factura: no tiene carpeta de mes
        # La que el DGH ya tiene radicada, aunque no tenga carpeta en Y:, no entra.
        assert "HUS910010" not in {x["factura"] for x in rf.filas_por_radicar(datos_recorrido)}


class TestLoQueVeLaPantalla:
    def test_guarda_y_vuelve_a_leer(self, datos_pendientes, tmp_path):
        destino = tmp_path / "revisar.json"
        assert rf.guardar(datos_pendientes, destino) == 4
        contenido = rf.leer(destino)
        assert len(contenido["filas"]) == 4 and contenido["generado_en"]

    def test_las_entidades_y_los_meses_para_escoger(self, guardado):
        op = rf.opciones(guardado)
        assert op["hay_informe"] is True
        nueva = next(e for e in op["entidades"] if e["nombre"] == "NUEVA EPS")
        assert (nueva["facturas"], nueva["listas"]) == (4, 1)
        # El mes más nuevo primero; «Sin mes», al final.
        assert [(m["clave"], m["texto"]) for m in op["meses"]] == [
            ("2026-11", "NOVIEMBRE 2026"),
            ("sin-mes", "Sin mes"),
        ]

    def test_por_entidad_y_mes_con_las_listas_primero(self, guardado):
        r = rf.revisar(guardado, "nueva eps", "2026-11")
        assert [f["factura"] for f in r["filas"]] == ["HUS910001", "HUS910002", "HUS910003"]
        assert r["totales"] == {
            "facturas": 3,
            "listas": 1,
            # 11-11-2026: lo que ya tiene paquete o marca se cuenta aparte.
            "armadas": 0,
            "marcadas": 0,
            "no_listas": 2,
            "urgentes": 0,
            # 910003 no está en el DGH: sin valor.
            "valor": 300_000.0,
            "valor_listas": 100_000.0,
        }

    def test_sin_filtro_salen_todas(self, guardado):
        assert rf.revisar(guardado)["totales"]["facturas"] == 4

    def test_la_pantalla_no_recibe_rutas_del_disco(self, guardado):
        r = rf.revisar(guardado)
        for f in r["filas"]:
            assert "carpeta" not in f and "carpeta_net22" not in f
        assert "radicacion_2026" not in json.dumps(r, ensure_ascii=False)

    def test_sin_informe_lo_dice(self, tmp_path):
        assert rf.leer(tmp_path / "no_existe.json") is None
        assert rf.opciones(None)["hay_informe"] is False
        r = rf.revisar(None, "NUEVA EPS", "2026-11")
        assert (r["hay_informe"], r["filas"]) == (False, [])


class TestElMes:
    @pytest.mark.parametrize(
        "texto,fecha,clave",
        [
            ("NOVIEMBRE 2026", None, "2026-11"),
            # «9.SEPTIEMBRE» no dice el año: el de la factura.
            ("SEPTIEMBRE (sin año)", date(2026, 8, 15), "2026-09"),
            ("(fuera de las carpetas de mes: Con inconvenientes)", date(2026, 10, 3), "2026-10"),
            ("", "2026-07-31T00:00:00", "2026-07"),
            ("", None, "sin-mes"),
        ],
    )
    def test_de_la_carpeta_o_de_la_factura(self, texto, fecha, clave):
        assert rf.mes_clave(texto, fecha) == clave

    def test_el_texto_del_mes(self):
        assert rf.mes_texto("2026-03") == "MARZO 2026"
        assert rf.mes_texto("sin-mes") == "Sin mes"
