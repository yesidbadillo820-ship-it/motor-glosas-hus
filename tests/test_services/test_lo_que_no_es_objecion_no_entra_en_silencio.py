"""Lo que no es objeción no entra al archivo para el DGH, y nunca en silencio.

06-10-2026. Los revisores lo habían encontrado con archivos armados a
propósito, y se comprobó en diez bots de Objeciones DGH:

- **El renglón «TOTAL» del pie del Excel de la entidad entraba como una
  objeción más**, con «TOTAL» por factura. El total del archivo salía más del
  doble ($6.500 en vez de $3.000 en la prueba) y el DGH lo habría rechazado
  entero. Ninguna regla lo veía.
- **Una fila con código y valor pero sin número de factura** (por ejemplo, una
  celda combinada con la de arriba) se saltaba sin avisar en CAJACOPI,
  CAPITAL, MUTUAL, NORSALUD, SANITAS y el Dispensario. En FAMISANAR, SAVIA y
  SALUD TOTAL entraba con la factura vacía.

No se ha visto en un lote real: esto prueba la lógica (mandamiento 12).

Lo que queda:
- El TOTAL no entra, y la pantalla dice cuánto trae y si cuadra con la suma de
  las objeciones. Así un renglón perdido se nota.
- La fila sin factura se dice en pantalla, con su fila y su valor.
- Regla 4 de `verificar_reglas`: todo renglón lleva número de factura.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import openpyxl
import pytest

from app.services import objeciones_dgh_service as svc

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import _cruce_dgh as cruce  # noqa: E402

FACTURA = "HUS0000548556"


def _excel(headers: list, filas: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for f in filas:
        ws.append(f)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _dgh() -> bytes:
    return _excel(
        ["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS", "DESCRIPCION CUPS",
         "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO", "SALDO_FACT"],
        [
            ["FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", "", "", FACTURA, 1, 5800, 90000],
            ["903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", "903883", "", "", FACTURA, 1,
             4700, 90000],
        ],
    )  # fmt: skip


def _renglon(headers: list[str], valores: dict[str, object]) -> list[object]:
    return [valores.get(h) for h in headers]


# Cada entidad con su formato real (el de las pruebas de la pantalla): el
# encabezado, un renglón de glosa de verdad, la columna de la factura y la del
# valor. El renglón de verdad vale 5.800.
ENTIDADES: dict[str, dict] = {
    "cajacopi": {
        "headers": ["FACTURA", "CODIGO GLOSA", "CODIGO SERVICIO", "SERVICIO", "CANTIDAD",
                    "VALOR GLOSA"],
        "renglon": [FACTURA, "TA0201", "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800],
        "factura": "FACTURA", "valor": "VALOR GLOSA", "codigo": "CODIGO GLOSA",
    },
    "capital": {
        "headers": ["FACTURA", "servicio", "Cantidad", "DescripcionGlosa", "OBSERVACION",
                    "VALOR GLOSA"],
        "renglon": [FACTURA, "CATETER-INTRAVENOSO-20", 1,
                    "SO4201 - Existe ausencia total, parcial o inconsistencia", "sin factura de compra",
                    5800],
        "factura": "FACTURA", "valor": "VALOR GLOSA", "codigo": "DescripcionGlosa",
    },
    "mutual": {
        "headers": ["Número de factura", "Tecnología", "Valor glosado", "Código de glosa",
                    "Observacion"],
        "renglon": [FACTURA, "FMQ0113", 5800, "TA2901",
                    "La tarifa facturada 5800 no coincide con la tarifa del contrato."],
        "factura": "Número de factura", "valor": "Valor glosado", "codigo": "Código de glosa",
    },
    "norsalud": {
        "headers": ["Factura", "Cód. glosa", "Valor glosa", "Motivo de la glosa"],
        "renglon": [FACTURA, "TA0201", 5800, "CATETER INTRAVENOSO 20 SE RECONOCE TARIFA SOAT"],
        "factura": "Factura", "valor": "Valor glosa", "codigo": "Cód. glosa",
    },
    "sanitas": {
        "headers": ["NUMERO DE FACTURA", "NUMERO DE FACTURA", "VALOR REAL GLOSA",
                    "CODIGO PROCEDIMIENTO", "NOMBRE PROCEDIMIENTO", "CANTIDAD PROCEDIMIENTO",
                    "OBSERVACIONES"],
        "renglon": [FACTURA, "CO2301", 5800, "FMQ0113", "CATETER INTRAVENOSO 20", "1",
                    "Glosa Calculada Afiliado"],
        "factura": 0, "valor": 2, "codigo": 1,
    },
    "dispensario": {
        "headers": ["FACTURA", "VALOR GLOSA INICIAL", "SERVICIO OBJETADO",
                    "CODIGO GLOSA INICIAL", "DESCRIPCION GLOSA INICIAL"],
        "renglon": [FACTURA, 5800, "CATETER INTRAVENOSO 20", "TA08 01 TARIFAS-APOYO", "SE GLOSA"],
        "factura": "FACTURA", "valor": "VALOR GLOSA INICIAL", "codigo": "CODIGO GLOSA INICIAL",
    },
    "famisanar": {
        "headers": ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
        "renglon": [FACTURA, "CO0601", 5800,
                    "SERVICIO SIN COBERTURA FMQ0113 CATETER INTRAVENOSO 20 CÓDIGO VALOR UNITARIO "
                    "FACTURADO POR IPS $ 5,800"],
        "factura": "NRO_FACTURA", "valor": "VALOR DEVOLUCION", "codigo": "CODIGO_DEVOLUCION",
    },
    "savia": {
        "headers": ["Numero_factura", "Cod_Servicio", "Servicio", "Cantidad_Servicio",
                    "Valor_Unitario", "Valor_Glosa", "Motivo_Esp_Glosa_Valor_A",
                    "Observacion_Glosa_A"],
        "renglon": [FACTURA, "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800, 5800, "TA0801",
                    "No pactado"],
        "factura": "Numero_factura", "valor": "Valor_Glosa", "codigo": "Motivo_Esp_Glosa_Valor_A",
    },
    "saludtotal": {
        "headers": ["NumeroFac_", "NombreServicio", "CantidadFac", "ValorGlosaTotalxServ",
                    "Observaciones", "CodMotvGlosaEspc"],
        "renglon": [548556, "CATETER INTRAVENOSO 20", 1, 5800, "sin cobertura", "CO0601"],
        "factura": "NumeroFac_", "valor": "ValorGlosaTotalxServ", "codigo": "CodMotvGlosaEspc",
    },
    "familiar": {
        "headers": ["FACTURA", "NOMBRE", "CANT", "VALOR_GLOSA", "COD_GLOSA", "CONCEPTO"],
        "renglon": [FACTURA, "Materiales e Insumos-CATETER INTRAVENOSO 20", 1, 5800, "SO4701",
                    "En la revisión preliminar de la factura"],
        "factura": "FACTURA", "valor": "VALOR_GLOSA", "codigo": "COD_GLOSA",
    },
    "axa": {
        "headers": ["No. factura", "Valor factura", "Código proce. (SOAT)", "Descripción (PDF)",
                    "Observaciones de AXA (texto literal del PDF)", "Cobrado",
                    "Liquidado (reconocido AXA)", "Tipo de objeción (clasificación de trabajo)",
                    "VALOR GLOSA"],
        "renglon": [FACTURA, 90000, 777100, "CATETER INTRAVENOSO 20", "SOBRECOSTO MERCADO", 5800,
                    0, "Sobrecosto mercado – OPF / material de osteosíntesis", 5800],
        "factura": "No. factura", "valor": "VALOR GLOSA",
        "codigo": "Tipo de objeción (clasificación de trabajo)",
    },
    "vco": {
        "headers": ["CROOBSERV", "NUMERO FACTURA", "VALOR GLOSA", "CODIGO GLOSA ESPECIFICA",
                    "OBSERVACION", "CODIGO SERVICIO", "DESCRIPCION SERVICIO", "CANTIDAD",
                    "VALOR UNITARIO SERVICIO", "VALOR TOTAL SERVICIO"],
        "renglon": ["ACTA-77", FACTURA, 5800, "TA08 01 TARIFAS-MAYOR VALOR COBRADO",
                    "SE OBJETA MAYOR VALOR", "", "CATETER INTRAVENOSO 20", 1, 5800, 5800],
        "factura": "NUMERO FACTURA", "valor": "VALOR GLOSA", "codigo": "CODIGO GLOSA ESPECIFICA",
    },
}  # fmt: skip

# Las que hoy saltan la fila sin factura (las demás la meten con la factura
# vacía, y la regla 4 la frena).
SALTAN_LA_FILA_SIN_FACTURA = {
    "cajacopi", "capital", "mutual", "norsalud", "sanitas", "dispensario", "vco", "familiar",
    "axa",
}  # fmt: skip


def _fila(entidad: str, factura: object, valor: object, codigo: object = None) -> list:
    e = ENTIDADES[entidad]
    fila: list[object] = [None] * len(e["headers"])

    def pos(col):
        return col if isinstance(col, int) else e["headers"].index(col)

    fila[pos(e["factura"])] = factura
    fila[pos(e["valor"])] = valor
    if codigo is not None:
        fila[pos(e["codigo"])] = codigo
    return fila


def _lote(entidad: str, *extra: list) -> bytes:
    e = ENTIDADES[entidad]
    return _excel(e["headers"], [e["renglon"], *extra])


# ─── El motor común ─────────────────────────────────────────────────────────


class TestQueEsUnRenglonDeTotal:
    @pytest.mark.parametrize(
        "texto", ["TOTAL", "Total", "TOTALES", "SUBTOTAL", "Sub Total", "GRAN TOTAL", " total "]
    )
    def test_si(self, texto):
        assert cruce.es_renglon_de_total(texto)

    @pytest.mark.parametrize(
        "texto", [FACTURA, "548556", "HUS 548556", "", None, "TOTALMENTE PAGADA", 548556]
    )
    def test_no(self, texto):
        assert not cruce.es_renglon_de_total(texto)


class TestLosAvisos:
    def test_el_total_cuadra(self):
        omitidos: list[dict] = []
        cruce.anotar_omitido(omitidos, 9, cruce.OMITIDO_TOTAL, 5800, "TOTAL")
        (aviso,) = cruce.avisos_de_omitidos(omitidos, 5800)
        assert "fila 9" in aviso and "$5.800" in aviso and aviso.endswith("cuadra.")

    def test_el_total_no_cuadra_y_dice_por_cuanto(self):
        omitidos: list[dict] = []
        cruce.anotar_omitido(omitidos, 9, cruce.OMITIDO_TOTAL, 6300, "TOTAL")
        (aviso,) = cruce.avisos_de_omitidos(omitidos, 5800)
        assert "NO CUADRA por $500" in aviso and "faltan" in aviso

    def test_los_subtotales_no_se_comparan_con_todo_el_lote(self):
        omitidos: list[dict] = []
        cruce.anotar_omitido(omitidos, 4, cruce.OMITIDO_TOTAL, 100, "SUBTOTAL")
        cruce.anotar_omitido(omitidos, 9, cruce.OMITIDO_TOTAL, 5800, "TOTAL")
        avisos = cruce.avisos_de_omitidos(omitidos, 5800)
        assert avisos[0].endswith("cuadra.")
        assert "fila 4" in avisos[1]

    def test_las_filas_sin_factura_con_su_fila_y_su_valor(self):
        omitidos: list[dict] = []
        cruce.anotar_omitido(omitidos, 4, cruce.OMITIDO_SIN_FACTURA, 500)
        cruce.anotar_omitido(omitidos, 7, cruce.OMITIDO_SIN_FACTURA, "1.200")
        (aviso,) = cruce.avisos_de_omitidos(omitidos, 0)
        assert aviso.startswith("2 renglón(es)")
        assert "filas 4, 7" in aviso and "$1.700" in aviso and "combinada" in aviso

    def test_sin_numero_de_fila_dice_el_renglon_del_acta(self):
        omitidos: list[dict] = []
        cruce.anotar_omitido(omitidos, None, cruce.OMITIDO_SIN_FACTURA, 500, "", renglon=3)
        (aviso,) = cruce.avisos_de_omitidos(omitidos, 0)
        assert "renglón 3 del acta" in aviso

    def test_sin_nada_omitido_no_hay_aviso(self):
        assert cruce.avisos_de_omitidos([], 5800) == []


class TestLaRegla4TodoRenglonConSuFactura:
    def _renglon(self, factura):
        # Con su servicio: la celda vacía es otra regla (DGH-06, desde el 10-11-2026).
        return {"factura": factura, "slnserpro": "890201", "ctncencos": "", "crotipobj": 0,
                "codigo_glosa": "TA0201"}  # fmt: skip

    def test_un_renglon_de_total_incumple(self):
        fallas = cruce.verificar_reglas([self._renglon(FACTURA), self._renglon("TOTAL")], None)
        assert any(f.startswith("CRNCXC") and "«TOTAL»" in f for f in fallas)

    def test_un_renglon_sin_factura_incumple(self):
        fallas = cruce.verificar_reglas([self._renglon("")], None)
        assert any(f.startswith("CRNCXC") and "«vacía»" in f for f in fallas)

    def test_las_facturas_de_verdad_pasan(self):
        assert cruce.verificar_reglas([self._renglon(FACTURA), self._renglon("548556")], None) == []


# ─── Las diez entidades, por la pantalla de Objeciones DGH ──────────────────


class TestElTotalDelPieNoEntraComoObjecion:
    @pytest.mark.parametrize("entidad", sorted(ENTIDADES))
    def test_no_entra_y_se_avisa_que_cuadra(self, entidad):
        lote = _lote(entidad, _fila(entidad, "TOTAL", 5800))
        r = svc.procesar(lote, _dgh(), entidad_id=entidad, fecha="2026-10-06")
        assert r.objeciones == 1, "el TOTAL no es una objeción"
        assert r.valor_total == 5800
        aviso = next(a for a in r.avisos if "renglón de TOTAL" in a)
        assert "$5.800" in aviso and aviso.endswith("cuadra.")
        assert not any(f.startswith("CRNCXC") for f in r.fallas_reglas)

    @pytest.mark.parametrize("entidad", sorted(ENTIDADES))
    def test_si_el_total_no_cuadra_la_pantalla_lo_dice(self, entidad):
        lote = _lote(entidad, _fila(entidad, "TOTAL", 6300))
        r = svc.procesar(lote, _dgh(), entidad_id=entidad, fecha="2026-10-06")
        assert any("NO CUADRA por $500" in a for a in r.avisos)


class TestLaFilaSinFacturaNoSePierdeEnSilencio:
    @pytest.mark.parametrize("entidad", sorted(SALTAN_LA_FILA_SIN_FACTURA))
    def test_se_dice_en_pantalla_con_su_valor(self, entidad):
        # SANITAS revisa por el contenido que la primera columna sea la factura
        # (su archivo trae dos columnas con el mismo título): con un solo
        # renglón de verdad, la fila vacía pesaría la mitad. Se le da un lote
        # de tamaño normal.
        reales = [ENTIDADES[entidad]["renglon"]] * (4 if entidad == "sanitas" else 0)
        lote = _lote(entidad, *reales, _fila(entidad, None, 500, codigo="TA0201"))
        r = svc.procesar(lote, _dgh(), entidad_id=entidad, fecha="2026-10-06")
        assert r.objeciones == 1 + len(reales)
        aviso = next(a for a in r.avisos if "SIN número de factura" in a)
        assert "$500" in aviso

    @pytest.mark.parametrize("entidad", sorted(set(ENTIDADES) - SALTAN_LA_FILA_SIN_FACTURA))
    def test_si_entra_con_la_factura_vacia_la_regla_la_frena(self, entidad):
        lote = _lote(entidad, _fila(entidad, None, 500, codigo="TA0201"))
        r = svc.procesar(lote, _dgh(), entidad_id=entidad, fecha="2026-10-06")
        assert not r.reglas_ok
        assert any(f.startswith("CRNCXC") for f in r.fallas_reglas)

    def test_sanitas_corto_con_su_total_no_se_rechaza(self):
        # La revisión de columnas de SANITAS mira el contenido: el TOTAL del
        # pie pesaba como «no es factura» y podía tumbar un archivo corto.
        lote = _lote("sanitas", _fila("sanitas", "TOTAL", 5800))
        r = svc.procesar(lote, _dgh(), entidad_id="sanitas", fecha="2026-10-06")
        assert r.objeciones == 1
