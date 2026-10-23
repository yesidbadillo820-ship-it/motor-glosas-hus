"""Lo demás que trae la hoja de trabajo llega a la mesa, solo para consulta.

23-10-2026. Con la hoja de trabajo del 22-10 Yesid decidió:
- la ratificación (columnas Y, Z, AA, el total de la factura repetido en cada
  renglón) «es solo informacion para tener en cuenta de los gestores» (MC-20);
- las columnas que no tienen casilla en el acta (saldo, fechas, tipo de
  notificación, nota débito…) se muestran en la mesa como «consultas» (MC-21).

Nada de eso entra en una cuenta ni va al acta. Se guarda en el renglón de la
mesa y la pantalla lo recibe compacto: los títulos una vez por mesa y, en cada
renglón, solo sus valores en ese orden.
"""

from __future__ import annotations

from io import BytesIO

import openpyxl

from app.models.db import MesaLineaRecord
from app.services import acta_conciliacion_armar as armador
from tests.test_api.test_mesa_conciliacion import cliente, db  # noqa: F401
from tests.test_services.test_la_hoja_de_trabajo_del_22_10 import TITULOS_22_10, _hoja, _renglon

G, W = 6, 22  # fecha de radicación y respuesta a la glosa inicial
Y, Z, AA = 24, 25, 26  # fecha, valor total y aceptado en ratificación


def _con_ratificacion(renglon: list, valor: int, fecha: str = "2026-03-02") -> list:
    renglon = list(renglon)
    renglon[Y], renglon[Z], renglon[AA] = fecha, valor, 0
    return renglon


HOJA = _hoja(
    _con_ratificacion(_renglon(1, "HUS0000100001", "OBS A", "SERV A", 1000), 64611411),
    _con_ratificacion(_renglon(2, "HUS0000100001", "OBS B", "SERV B", 2000), 64611411),
    _renglon(3, "HUS0000100002", "OBS C", "SERV C", 3000),  # ratificación «#N/A»
)


def _lineas():
    entrada = armador.preparar_un_archivo(HOJA, armador.Encabezado())
    return entrada.resultado.acta.lineas


class TestLoQueVaAConsulta:
    def test_las_columnas_sin_casilla_van_a_consulta(self):
        datos = _lineas()[0].datos_consulta
        assert datos["FECHA DE INGRESO"] == "2026-05-01"  # fecha como AAAA-MM-DD
        assert datos["SALDO (ACTUALIZADO A LA CONCILIACION)"] == 500000  # cifra como cifra
        assert datos["VALOR TOTAL GLOSA RATIFICACION"] == 64611411
        assert datos["CONCEPTO DE NOTA DEBITO TOTALES"] == "ND"

    def test_no_repite_lo_que_el_motor_ya_lee(self):
        datos = _lineas()[0].datos_consulta
        for ya_leida in ("FACTURA", "VALOR FACTURA", "CODIGO DE GLOSA", "SERVICO"):
            assert ya_leida not in datos
        # «OBSERVACION GLOSA INICIAL» va dentro del motivo: no se repite aquí.
        assert not any(t.startswith("OBSERVACION") for t in datos)
        # El consecutivo de la fila no le dice nada al gestor.
        assert "N°" not in datos

    def test_lo_que_se_lee_pero_no_tiene_casilla_tambien_va(self):
        """Revisión del 23-10: «RESPUESTA GLOSA INICIAL» (W) y «FECHA DE
        RADICACION» (G) se leían, no llegaban a la mesa ni al acta, y tampoco
        iban a la consulta: el gestor no veía lo que el hospital respondió."""
        datos = _lineas()[0].datos_consulta
        assert datos["RESPUESTA GLOSA INICIAL"] == "NO SE ACEPTA"
        assert datos["FECHA DE RADICACION"] == "2026-05-01"

    def test_un_error_de_excel_no_va_a_consulta(self):
        datos = _lineas()[2].datos_consulta
        assert "VALOR TOTAL GLOSA RATIFICACION" not in datos  # era «#N/A»
        assert "FECHA RATIFICACION ( LA ULTIMA )" not in datos

    def test_la_consulta_no_entra_en_ninguna_cuenta(self):
        """La ratificación de la hoja es de la FACTURA: si entrara como
        ratificado del renglón, el acta se inflaría cientos de veces."""
        lineas = _lineas()
        assert all(x.ratificado == 0 for x in lineas)
        assert [x.glosa_inicial for x in lineas] == [1000, 2000, 3000]
        entrada = armador.preparar_un_archivo(HOJA, armador.Encabezado())
        assert entrada.resultado.acta.valor_a_conciliar_declarado == 6000


class TestLaMesa:
    def _abrir(self, cliente):  # noqa: F811
        r = cliente.post(
            "/conciliaciones/mesa/abrir",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        )
        assert r.status_code == 201, r.text
        return r.json()

    def test_la_pantalla_la_recibe_compacta(self, cliente):  # noqa: F811
        m = self._abrir(cliente)
        titulos = m["consulta_titulos"]
        assert "VALOR TOTAL GLOSA RATIFICACION" in titulos
        # Cada título una sola vez, en el orden de la hoja.
        assert len(titulos) == len(set(titulos))
        assert titulos.index("FECHA DE INGRESO") < titulos.index("VALOR TOTALES ND")
        primero = m["lineas"][0]["consulta"]
        assert len(primero) == len(titulos)
        assert primero[titulos.index("VALOR TOTAL GLOSA RATIFICACION")] == 64611411
        # El renglón con «#N/A» lleva null en esa posición.
        tercero = m["lineas"][2]["consulta"]
        assert tercero[titulos.index("VALOR TOTAL GLOSA RATIFICACION")] is None

    def test_no_cambia_lo_que_se_reparte(self, cliente):  # noqa: F811
        m = self._abrir(cliente)
        for linea in m["lineas"]:
            assert linea["ratificado"] == 0
            assert linea["acepta_ips"] == 0 and linea["levanta_entidad"] == 0

    def test_completar_trae_la_consulta_sin_contarla_como_cambio(self, cliente, db):  # noqa: F811
        """Una mesa abierta antes del 23-10 no tiene datos de consulta: al
        completarla con la hoja los recibe, pero el parte no cuenta esos
        renglones como «actualizados» (no cambia ninguna cifra)."""
        m = self._abrir(cliente)
        db.query(MesaLineaRecord).filter(MesaLineaRecord.mesa_id == m["id"]).update(
            {"datos_consulta": None}
        )
        db.commit()
        sin = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()
        assert all(linea["consulta"] is None for linea in sin["lineas"])

        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-hoja",
            files={"archivo": ("hoja.xlsx", HOJA)},
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["actualizados"] == 0
        assert d["mesa"]["consulta_titulos"]
        assert all(linea["consulta"] for linea in d["mesa"]["lineas"])

    def _completar(self, cliente, mesa_id: int, hoja: bytes) -> dict:  # noqa: F811
        r = cliente.post(
            f"/conciliaciones/mesa/{mesa_id}/completar-con-hoja",
            files={"archivo": ("hoja.xlsx", hoja)},
        )
        assert r.status_code == 200, r.text
        return r.json()

    @staticmethod
    def _valor(mesa: dict, renglon: int, titulo: str):
        consulta = mesa["lineas"][renglon]["consulta"] or []
        titulos = mesa["consulta_titulos"]
        return consulta[titulos.index(titulo)] if titulo in titulos else None

    def test_completar_no_borra_la_consulta_que_ya_habia(self, cliente):  # noqa: F811
        """Revisión del 23-10: la misma hoja, actualizada, con la ratificación
        del renglón 1 pasada a «#N/A» y sus demás columnas llenas. Antes la
        consulta del renglón se REEMPLAZABA y la ratificación se perdía sin
        aviso. Completar es llenar, nunca borrar."""
        m = self._abrir(cliente)
        assert self._valor(m, 0, "VALOR TOTAL GLOSA RATIFICACION") == 64611411
        actualizada = _hoja(
            _con_ratificacion(_renglon(1, "HUS0000100001", "OBS A", "SERV A", 1000), "#N/A"),
            _con_ratificacion(_renglon(2, "HUS0000100001", "OBS B", "SERV B", 2000), 64611411),
            _renglon(3, "HUS0000100002", "OBS C", "SERV C", 3000),
        )
        d = self._completar(cliente, m["id"], actualizada)
        assert d["actualizados"] == 0
        assert self._valor(d["mesa"], 0, "VALOR TOTAL GLOSA RATIFICACION") == 64611411
        assert self._valor(d["mesa"], 0, "FECHA DE INGRESO") == "2026-05-01"

    def test_completar_con_otra_version_junta_los_datos(self, cliente):  # noqa: F811
        """Otra versión de la hoja, sin la ratificación pero con una columna
        nueva: el renglón queda con las dos cosas, no solo con la nueva."""
        m = self._abrir(cliente)
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["FACTURA", "CODIGO DE GLOSA", "VALOR DE LA GLOSA INICIAL", "OBSERVACIONES"])
        ws.append(["HUS0000100001", "TA0201", 1000, "revisada"])
        buf = BytesIO()
        wb.save(buf)
        d = self._completar(cliente, m["id"], buf.getvalue())
        assert self._valor(d["mesa"], 0, "OBSERVACIONES") == "revisada"
        assert self._valor(d["mesa"], 0, "VALOR TOTAL GLOSA RATIFICACION") == 64611411
        assert self._valor(d["mesa"], 0, "SALDO (ACTUALIZADO A LA CONCILIACION)") == 500000


def test_los_titulos_de_la_hoja_real_que_van_a_consulta():
    """Con los 32 títulos reales del 22-10, van a consulta exactamente los que
    no tienen casilla en el acta."""
    columnas = [t for _, t in armador._columnas_de_consulta(tuple(TITULOS_22_10))]
    assert columnas == [
        "FECHA DE INGRESO",
        "FECHA DE EGRESO",
        "FECHA DE RADICACION",
        "SALDO (ACTUALIZADO A LA CONCILIACION)",
        "TIPO NOTIFICACION ( DEVOLUCION SIN GLOSA O SIN DEV NI GLOSA )",
        "GLOSA TOTAL SI / NO",
        "FECHA DE OBJECCION GLOSA TOTAL ( ULTIMA GLOSA)",
        "FECHA DE RESPUESTA GLOSA TOTAL ( ULTIMA RESPUESTA )",
        "FECHA DE OBJECCION GLOSA INICIAL ( LA ULTIMA REGISTRADA EN DGH",
        "RESPUESTA GLOSA INICIAL",
        "FECHA DE RESPUESTA GLOSA INICILA ENTIDAD",
        "FECHA RATIFICACION ( LA ULTIMA )",
        "VALOR TOTAL GLOSA RATIFICACION",
        "VALOR TOTAL ACEPTADA EN RATIFICACION",
        "CONCEPTO DE NOTA DEBITO TOTALES",
        "VALOR TOTALES ND",
    ]


def test_dos_columnas_con_el_mismo_titulo_no_se_funden():
    """Revisión del 23-10: con dos columnas «FECHA», la segunda pisaba a la
    primera y bajo el mismo título salían unas veces la una y otras la otra.
    Cada una lleva ahora su letra de columna."""
    encabezado = ("FACTURA", "CODIGO GLOSA", "VALOR GLOSA INICIAL", "FECHA", "Fecha", "SALDO")
    columnas = armador._columnas_de_consulta(encabezado)
    assert columnas == [(3, "FECHA (columna D)"), (4, "Fecha (columna E)"), (5, "SALDO")]
    fila = ("HUS0000100001", "TA0201", 1000, "2026-01-10", "2026-02-20", 7)
    assert armador._consulta_del_renglon(fila, columnas) == {
        "FECHA (columna D)": "2026-01-10",
        "Fecha (columna E)": "2026-02-20",
        "SALDO": 7,
    }


def test_un_texto_largo_se_corta_y_se_nota():
    """La consulta es para mirar: un texto de más de 500 letras se corta, con
    «…» al final para que el gestor sepa que sigue en la hoja."""
    columnas = [(0, "RESPUESTA GLOSA INICIAL")]
    datos = armador._consulta_del_renglon(("NO SE ACEPTA " * 60,), columnas)
    texto = datos["RESPUESTA GLOSA INICIAL"]
    assert len(texto) == 500 and texto.endswith("…")
    corto = armador._consulta_del_renglon(("NO SE ACEPTA",), columnas)
    assert corto == {"RESPUESTA GLOSA INICIAL": "NO SE ACEPTA"}
