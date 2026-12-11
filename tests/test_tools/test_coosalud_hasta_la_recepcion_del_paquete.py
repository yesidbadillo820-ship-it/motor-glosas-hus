"""COOSALUD: la factura sin la cuenta de la hoja de Cartera se cuenta hasta la recepción
del paquete (P-172, 09-12-2026).

LA PREGUNTA (P-172, 19-10-2026). Con las 11 facturas del LOTE 03 que no estaban en la
hoja de Cartera, Claude tomó como recepción la del paquete (09-10-2026) y como radicación
el renglón de la BD. Faltaba que Yesid dijera si es así y si vale para las siguientes. El
09-11 escogió primero «la fecha de cada glosa» y el 11-11 lo cambió: «la cuenta quedó
hasta la recepción del 09-11».

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «E: de acuerdo con la propuesta de cada
una». P-172: «Siempre hasta la recepción del paquete. Para los paquetes siguientes; el
LOTE 03 se deja como salió».

LO QUE HACE. La regla está en un solo sitio, `generar_respuestas_glosas`, la que usan la
planilla de VCO, el MASIVO de DGH y el paquete del motor:
- la factura con la cuenta de la hoja de Cartera (sus días) sigue con esa cuenta (CO-04);
- la que no la tiene (no está en la hoja, o está sin días ni FECHA RECEPCION, como la de
  la BD) se cuenta desde su radicación hasta la recepción del paquete;
- la recepción del paquete se da a mano (`--recepcion-paquete` en el PC) o es la FECHA
  RECEPCION que más se repite en la hoja para las demás facturas del paquete. Lo segundo
  es una deducción, y el aviso lo dice;
- sin ninguna de las dos se cuenta como antes, hasta cada glosa, y el aviso pide la fecha.
"""

from __future__ import annotations

import importlib
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"

H_GLOSAS = [
    "id_glosa",
    "id_cuenta",
    "id_detalle",
    "numero_factura",
    "codigo_glosa",
    "tipo_glosa",
    "valor_total_glosa",
    "fecha_glosa",
    "OBSERVACION FINAL",
]
H_FACT = ["id_cuenta", "numero_radicacion", "fecha_radicacion", "numero_factura"]


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


def _glosa(id_glosa: int, factura: str, fecha_glosa) -> list:
    return [id_glosa, 1, 100 + id_glosa, factura, "TA2901", "TARIFAS", 20300, fecha_glosa, "OBS"]


def _col(h: list[str], fila: list, columna: str):
    return fila[h.index(columna)]


# Dos facturas del mismo paquete, radicadas el 01-10-2026 (jueves). La A está en la hoja
# de Cartera con sus días; la B no. La glosa de la B es del 15-10 (10 días hábiles: a
# tiempo); el paquete se recibió el 09-11 (más de 20: extemporánea).
GLOSAS = [_glosa(1, "HUS0000500001", "2026-10-15"), _glosa(2, "HUS0000500002", "2026-10-15")]
FACTURAS = [
    [1, "RAD-1", "2026-10-01", "HUS0000500001"],
    [2, "RAD-2", "2026-10-01", "HUS0000500002"],
]
# Las llaves van como las normaliza el bot (`norm_factura`): HUS + el número.
CONTROL = {"HUS500001": (date(2026, 10, 1), 12)}
RECEPCION = date(2026, 11, 9)


def _por_factura(coo, **kw) -> tuple[dict, dict]:
    h, filas, res = coo.generar_respuestas_glosas(
        H_GLOSAS, GLOSAS, H_FACT, FACTURAS, datetime(2026, 11, 10), CONTROL, **kw
    )
    return {_col(h, f, "numero_factura"): (h, f) for f in filas}, res


class TestLaRecepcionDelPaquete:
    def test_la_que_mas_se_repite(self, coo):
        r = coo.recepcion_del_paquete(
            [date(2026, 11, 9), date(2026, 11, 9), date(2026, 10, 9), None]
        )
        assert r == date(2026, 11, 9)

    def test_si_empatan_la_mas_nueva(self, coo):
        assert coo.recepcion_del_paquete([date(2026, 10, 9), date(2026, 11, 9)]) == date(
            2026, 11, 9
        )

    def test_sin_ninguna_no_hay(self, coo):
        assert coo.recepcion_del_paquete([None, ""]) is None

    def test_con_hora_cuenta_el_dia(self, coo):
        assert coo.recepcion_del_paquete([datetime(2026, 11, 9, 8, 30)]) == date(2026, 11, 9)


class TestLaCuenta:
    def test_sin_la_cuenta_de_cartera_va_hasta_la_recepcion_del_paquete(self, coo):
        por, res = _por_factura(coo, recepcion_paquete=RECEPCION)
        h, b = por["HUS0000500002"]
        assert _col(h, b, "DIA") == coo.dias_habiles_entre(date(2026, 10, 1), RECEPCION)
        assert _col(h, b, "DIA") > coo.DIAS_HABILES_EPS
        assert _col(h, b, "EXTEMPORANEA") == "SI"
        assert _col(h, b, "COD") == coo.COD_RTA_EXTEMPORANEA
        assert res["facturas_hasta_el_paquete"] == ["HUS500002"]
        assert res["recepcion_paquete"] == RECEPCION and res["recepcion_paquete_dada"]

    def test_la_de_la_hoja_de_cartera_sigue_con_sus_dias(self, coo):
        """CO-04: la cuenta de la hoja manda; P-172 no la toca."""
        por, _ = _por_factura(coo, recepcion_paquete=RECEPCION)
        h, a = por["HUS0000500001"]
        assert _col(h, a, "DIA") == 12
        assert _col(h, a, "EXTEMPORANEA") == "NO"

    def test_sin_la_recepcion_cuenta_como_antes_hasta_cada_glosa(self, coo):
        por, res = _por_factura(coo)
        h, b = por["HUS0000500002"]
        assert _col(h, b, "DIA") == coo.dias_habiles_entre(date(2026, 10, 1), date(2026, 10, 15))
        assert _col(h, b, "EXTEMPORANEA") == "NO"
        assert res["recepcion_paquete"] is None and res["facturas_hasta_el_paquete"] == []
        (linea,) = coo.lineas_de_la_recepcion_del_paquete(res)
        assert "no se supo la recepción del paquete" in linea
        assert "--recepcion-paquete DD/MM/AAAA" in linea

    def test_la_recepcion_sale_de_la_hoja_cuando_no_se_da(self, coo):
        """La FECHA RECEPCION que más se repite entre las facturas del paquete; la de una
        factura que no es del paquete no cuenta."""
        recepciones = {
            "HUS500001": date(2026, 11, 9),
            "HUS999999": date(2026, 12, 1),  # de otro paquete
        }
        por, res = _por_factura(coo, recepciones=recepciones)
        h, b = por["HUS0000500002"]
        assert res["recepcion_paquete"] == RECEPCION and not res["recepcion_paquete_dada"]
        assert _col(h, b, "EXTEMPORANEA") == "SI"
        (linea,) = coo.lineas_de_la_recepcion_del_paquete(res)
        assert "hasta la recepción del paquete, el 09/11/2026" in linea
        assert "la FECHA RECEPCION que más se repite en la hoja de Cartera" in linea

    def test_la_dada_manda_sobre_la_de_la_hoja(self, coo):
        por, res = _por_factura(
            coo, recepciones={"HUS500001": date(2026, 10, 9)}, recepcion_paquete=RECEPCION
        )
        assert res["recepcion_paquete"] == RECEPCION
        (linea,) = coo.lineas_de_la_recepcion_del_paquete(res)
        assert "(la que se dio)" in linea

    def test_la_de_la_bd_sin_dias_tambien_va_al_paquete(self, coo):
        """En la hoja, pero sin días ni FECHA RECEPCION (la hoja de la BD de radicación)."""
        control = dict(CONTROL, HUS500002=(date(2026, 10, 1), None))
        h, filas, res = coo.generar_respuestas_glosas(
            H_GLOSAS,
            GLOSAS,
            H_FACT,
            FACTURAS,
            datetime(2026, 11, 10),
            control,
            recepcion_paquete=RECEPCION,
        )
        b = next(f for f in filas if _col(h, f, "numero_factura") == "HUS0000500002")
        assert _col(h, b, "EXTEMPORANEA") == "SI"
        assert res["facturas_hasta_el_paquete"] == ["HUS500002"]

    def test_una_glosa_sin_fecha_se_decide_con_la_del_paquete(self, coo):
        """Antes iba de fondo y «SIN FECHA»; con la recepción del paquete ya hay cuenta."""
        glosas = [_glosa(2, "HUS0000500002", None)]
        h, filas, res = coo.generar_respuestas_glosas(
            H_GLOSAS, glosas, H_FACT, FACTURAS, datetime(2026, 11, 10), CONTROL,
            recepcion_paquete=date(2026, 10, 20),
        )  # fmt: skip
        assert _col(h, filas[0], "EXTEMPORANEA") == "NO"
        assert res["fecha_glosa_ilegible"] == []


def test_los_tres_que_cuentan_usan_la_misma_regla():
    """La planilla del PC, el MASIVO de DGH y el paquete del motor pasan la recepción a
    la misma función: si uno contara distinto, VCO y DGH dirían cosas distintas."""
    raiz = Path(__file__).resolve().parents[2]
    consolidar = (raiz / "tools" / "consolidar_coosalud.py").read_text(encoding="utf-8")
    tramites = (raiz / "tools" / "respuesta_tramites_dgh.py").read_text(encoding="utf-8")
    motor = (raiz / "app" / "services" / "paquete_coosalud.py").read_text(encoding="utf-8")
    assert "recepcion_paquete=recepcion_paquete" in consolidar
    assert '"--recepcion-paquete"' in consolidar and '"--recepcion-paquete"' in tramites
    assert "recepciones=recepciones" in tramites
    assert "recepciones=recepciones" in motor
