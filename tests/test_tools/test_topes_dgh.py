"""Lo que DGH no deja objetar: el copago y el servicio glosado de más
(tools/_topes_dgh.py).

CASO REAL (23-11-2026). Dos lotes de FAMISANAR (11-NOV y 18-NOV) volvieron de
DGH con «El VALOR OBJECION no puede ser mayor al valor del servicio (V)»: las
facturas tenían copago y DGH no deja objetar más de lo que paga la EPS. Se
arreglaron a mano; después Yesid pidió que el botón lo haga solo («dale,
póngaselo al botón de famisanar»). Con los dos lotes reales, el botón da los
mismos totales por servicio y por factura que lo entregado a mano, y el del
18-NOV sale idéntico celda por celda (lo comprobó la sesión, fuera del
repositorio, porque los lotes traen datos de pacientes).

Estas pruebas arman casos a propósito, con los mismos números de esos lotes:
- el redondeo de DGH (2 × $300 al 88,5 % = $532; 3 × $1.700 = $4.515);
- el mensaje que va a la DIPIRONA y no a la DEXTROSA (P-241);
- la línea con solo una parte del copago (HIOSCINA $6.900 → $6.123);
- lo completado en insumos y medicamentos de la factura (OT-11);
- los dobles de la HUS0000577597 (DGH-19).
"""

from __future__ import annotations

import collections

import sys
from decimal import Decimal
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import _topes_dgh as td  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

T885 = Decimal("0.885")
FAC = "HUS0000900001"


def _linea(codigo: str, nombre: str, cant: int, valor: int, med: bool = False) -> cd.LineaDgh:
    return cd.LineaDgh(codigo, nombre, "", "", "", codigo if med else "", "", cant, valor)


def _registro(cdconsec: str, factura: str, glosa: str, servicio: str, valor: int, texto: str = ""):
    return {
        "CDCONSEC": cdconsec,
        "CDFECDOC": None,
        "CRNCXC": factura,
        "CROFECOBJ": None,
        "CROREFERE": None,
        "CROOBSERV": None,
        "CROCLAOBJ": 0,
        "CRNCLAOBJ": None,
        "GENUSUARIO4": "999",
        "CRNCONOBJ": glosa,
        "SLNSERPRO": servicio,
        "IDRIPS": None,
        "CTNCENCOS": None,
        "CROVALOBJ": valor,
        "CRDOBSERV": f"{glosa} {texto or servicio}${valor}",
        "CROTIPOBJ": 0,
    }


def _traza(r: dict) -> dict:
    return {
        "factura": r["CRNCXC"],
        "codigo_objecion": r["CRNCONOBJ"],
        "valor": r["CROVALOBJ"],
        "cod_entidad": r["SLNSERPRO"],
        "desc_entidad": "",
        "unitario_entidad": "",
        "cod_dgh": r["SLNSERPRO"],
        "servicio_dgh": "",
        "unitario_dgh": "",
        "centro_costo": "",
        "confianza": "ALTA",
        "motivos": "código",
        "puntaje": 10,
        "aviso": "",
        "observacion": "",
    }


def _errores(ruta: Path, filas: list[tuple]) -> Path:
    """La hoja VALIDACIONIMPORTACION que devuelve DGH al grabar."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "VALIDACIONIMPORTACION"
    ws.append(["Documento", "Validacion", "MensajeValidacion", "FilaValidacion"])
    for f in filas:
        ws.append(list(f))
    wb.save(str(ruta))
    return ruta


def _mensaje(v: str) -> str:
    return (
        "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle)  _x000d_\n"
        f"El VALOR OBJECION no puede ser mayor al valor del servicio ({v})."
    )


# ─── Lo que paga la EPS con copago ──────────────────────────────────────────


class TestLoQuePagaLaEps:
    def test_dgh_redondea_por_unidad_al_peso_mas_cercano(self):
        # ATORVASTATINA 2 × $300: 2 × 265,5 → 2 × 266.
        assert td.como_dgh(2, 600, T885) == 532
        # DIPIRONA 3 × $1.700: 3 × 1.504,5 → 3 × 1.505.
        assert td.como_dgh(3, 5100, T885) == 4515

    def test_lo_minimo_va_hacia_abajo(self):
        assert td.lo_minimo(2, 600, T885) == 530
        assert td.lo_minimo(3, 5100, T885) == 4512
        assert td.lo_minimo(1, 1200, T885) == 1062

    def test_la_cantidad_en_cero_cuenta_como_una_unidad(self):
        assert td.lo_minimo(0, 1200, T885) == td.lo_minimo(1, 1200, T885)

    def test_el_porcentaje_sale_de_los_mensajes(self):
        lineas = [(1, 1200), (1, 3000), (2, 600)]
        assert td.tasa_del_copago([1062, 2655, 532], lineas) == T885

    def test_una_linea_pagada_completa_no_dice_el_porcentaje(self):
        assert td.tasa_del_copago([3000], [(1, 3000)]) is None

    def test_sin_mensajes_que_cuadren_no_se_sabe(self):
        assert td.tasa_del_copago([999], [(1, 1200)]) is None

    def test_otro_porcentaje_tambien_se_reconoce(self):
        # 17,3 % de copago: la EPS paga el 82,7 % de $10.000 = $8.270.
        assert td.tasa_del_copago([8270], [(1, 10000)]) == Decimal("0.827")


# ─── El saldo y el aviso del copago ─────────────────────────────────────────


def _export(ruta: Path, filas: list[list], con_saldo: bool = True) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(
        ["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO"]
        + (["SALDO_FACT"] if con_saldo else [])
    )
    for f in filas:
        ws.append(f if con_saldo else f[:5])
    wb.save(str(ruta))
    return ruta


class TestElCopagoSeAvisa:
    def test_el_saldo_menor_que_lo_facturado_es_copago(self, tmp_path):
        ruta = _export(
            tmp_path / "dgh.xlsx",
            [
                ["FMQ0113", "CATETER", "HUS900001", 1, 5800, 7441],
                ["903883H", "GLUCOSA", "HUS900001", 1, 4700, 7441],
                ["903883H", "GLUCOSA", "HUS900002", 1, 4700, 4700],
                ["903883H", "GLUCOSA", "HUS900003", 1, 4700, 0],
            ],
        )
        saldos = td.leer_saldos(ruta)
        assert saldos == {"HUS0000900001": 7441, "HUS0000900002": 4700, "HUS0000900003": 0}
        servicios = cd.leer_servicios_dgh(ruta)
        con_copago = td.facturas_con_copago(
            ["HUS0000900001", "HUS0000900002", "HUS0000900003"], servicios, saldos
        )
        # La de saldo $0 no admite objeción (DGH-12): no es copago.
        assert con_copago == {"HUS0000900001": (10500, 7441)}

    def test_sin_la_columna_del_saldo_no_se_sabe_y_no_se_avisa(self, tmp_path):
        ruta = _export(
            tmp_path / "dgh.xlsx", [["FMQ0113", "CATETER", "HUS900001", 1, 5800, 1]], False
        )
        assert td.leer_saldos(ruta) == {}

    def test_sin_el_archivo_de_errores_dice_que_hacer(self):
        avisos = td.avisos_del_copago(
            {FAC: (7815600, 7441900)}, [], set(), {}, {}, "FAMISANAR", hubo_errores=False
        )
        assert len(avisos) == 1
        assert "$373.700" in avisos[0]
        assert "vuelva a armarlo con los mismos dos archivos y el de errores de DGH" in avisos[0]

    def test_con_errores_que_no_traen_esa_factura_lo_dice(self):
        avisos = td.avisos_del_copago(
            {FAC: (7815600, 7441900)}, [], set(), {}, {}, "FAMISANAR", hubo_errores=True
        )
        assert "no trae mensajes de valor de esta factura" in avisos[0]


# ─── El archivo de errores de DGH ───────────────────────────────────────────


class TestElArchivoDeErrores:
    def test_lee_el_valor_de_cada_mensaje_en_orden(self, tmp_path):
        ruta = _errores(
            tmp_path / "ERRORES.xlsx",
            [
                ("15", "Detalle Objeción 15", _mensaje("1.062,00"), None),
                (15, "Detalle Objeción 15", _mensaje("144.432,00"), None),
                ("16", "Encabezado", "La FACTURA se encuentra (Objetada) y por lo tanto…", None),
            ],
        )
        topes, otros = td.leer_errores_al_grabar([ruta])
        assert topes == {"15": [1062, 144432]}
        assert otros == {"16": ["La FACTURA se encuentra (Objetada) y por lo tanto…"]}

    def test_el_documento_numerico_de_excel_no_queda_con_punto_cero(self, tmp_path):
        ruta = _errores(tmp_path / "E.xlsx", [(15.0, "x", _mensaje("1.062,00"), None)])
        assert td.leer_errores_al_grabar([ruta])[0] == {"15": [1062]}

    def test_un_archivo_que_no_es_el_de_errores(self, tmp_path):
        ruta = _export(tmp_path / "dgh.xlsx", [["FMQ0113", "CATETER", "HUS900001", 1, 5800, 1]])
        with pytest.raises(ValueError, match="VALIDACIONIMPORTACION"):
            td.leer_errores_al_grabar([ruta])

    def test_varios_archivos_se_juntan(self, tmp_path):
        a = _errores(tmp_path / "a.xlsx", [("1", "x", _mensaje("1.062,00"), None)])
        b = _errores(tmp_path / "b.xlsx", [("1", "x", _mensaje("2.655,00"), None)])
        assert td.leer_errores_al_grabar([a, b])[0] == {"1": [1062, 2655]}


# ─── 1. Los dobles (DGH-19) ─────────────────────────────────────────────────


class TestLosDobles:
    def _interconsultas(self):
        """La HUS0000577597 del 11-NOV: cuatro glosas de $159.900 y dos líneas."""
        servicios = {
            FAC: [
                _linea("890451H", "INTERCONSULTA HEMATOLOGIA", 1, 159900),
                _linea("890474H", "INTERCONSULTA NEUROLOGIA", 1, 159900),
            ]
        }
        registros = [
            _registro("1", FAC, "FA0201", "890451H", 159900),
            _registro("1", FAC, "FA0201", "890474H", 159900),
            _registro("1", FAC, "FA0201", "890451H", 159900),
            _registro("1", FAC, "FA0201", "890474H", 159900),
        ]
        return registros, [_traza(r) for r in registros], servicios

    def test_queda_uno_por_linea_y_el_que_sobra_sale(self):
        registros, trazas, servicios = self._interconsultas()
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert [r["SLNSERPRO"] for r in registros] == ["890451H", "890474H"]
        assert len(trazas) == len(registros) == 2
        assert len(salidas) == 2
        assert all(t["aviso"].startswith(td.AVISO_NO_VA) for t in salidas)
        assert sum(r["CROVALOBJ"] for r in registros) == 319800

    def test_el_que_queda_lleva_la_nota_antes_del_valor(self):
        registros, trazas, servicios = self._interconsultas()
        td.aplicar_dobles(registros, trazas, servicios)
        obs = registros[0]["CRDOBSERV"]
        assert obs.endswith(
            "NOTA: también está glosado por otro código (FA0201 $159.900), pero no se "
            "encuentra facturada la cantidad necesaria.$159900"
        )
        assert trazas[0]["aviso"].startswith(td.AVISO_DOS_VECES)

    def test_dos_codigos_de_glosa_que_pasan_lo_facturado_queda_uno_con_la_nota(self):
        """Lote FAMISANAR_19_NOV: el mismo estudio glosado por CL0801 y por
        SO0801, por el valor completo cada uno. El 23-11 se dijo que DGH medía
        cada glosa por separado («Dejar las dos glosas»), y no es así: DGH suma
        los códigos de un servicio (lote del 20-NOV, la rizotomía). Yesid,
        25-11-2026: «Una, con la nota»."""
        servicios = {FAC: [_linea("954601H", "EMISIONES OTOACUSTICAS", 1, 131500)]}
        registros = [
            _registro("1", FAC, "CL0801", "954601H", 131500),
            _registro("1", FAC, "SO0801", "954601H", 131500),
        ]
        trazas = [_traza(r) for r in registros]
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert [r["CRNCONOBJ"] for r in registros] == ["CL0801"]
        assert [t["codigo_objecion"] for t in salidas] == ["SO0801"]
        assert registros[0]["CRDOBSERV"].endswith(
            "NOTA: también está glosado por otro código (SO0801 $131.500), pero no se "
            "encuentra facturada la cantidad necesaria.$131500"
        )
        assert salidas[0]["aviso"].startswith(td.AVISO_NO_VA)
        assert "DGH suma los códigos" in salidas[0]["aviso"]

    def test_con_la_misma_glosa_repetida_y_otra_distinta_queda_una(self):
        servicios = {FAC: [_linea("954601H", "EMISIONES OTOACUSTICAS", 1, 131500)]}
        registros = [
            _registro("1", FAC, "CL0801", "954601H", 131500),
            _registro("1", FAC, "SO0801", "954601H", 131500),
            _registro("1", FAC, "CL0801", "954601H", 131500),
        ]
        trazas = [_traza(r) for r in registros]
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert [r["CRNCONOBJ"] for r in registros] == ["CL0801"]
        assert [t["codigo_objecion"] for t in salidas] == ["CL0801", "SO0801"]
        assert "(CL0801 $131.500)" in registros[0]["CRDOBSERV"]
        assert "(SO0801 $131.500)" in registros[0]["CRDOBSERV"]

    def test_la_rizotomia_del_20_nov(self):
        """La glosa no es del valor completo de la línea: $4.744.340 de
        $5.364.200, con CL2301 y con SO2301. DGH: «El TOTAL de conceptos
        objetados al servicio 031102H (9.488.680,00) es mayor que el valor del
        servicio (5.364.200,00)»."""
        servicios = {FAC: [_linea("031102H", "RIZOTOMIA", 1, 5364200)]}
        registros = [
            _registro("1", FAC, "CL2301", "031102H", 4744340),
            _registro("1", FAC, "SO2301", "031102H", 4744340),
        ]
        trazas = [_traza(r) for r in registros]
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert [(r["CRNCONOBJ"], r["CROVALOBJ"]) for r in registros] == [("CL2301", 4744340)]
        assert [t["codigo_objecion"] for t in salidas] == ["SO2301"]
        assert "(SO2301 $4.744.340)" in registros[0]["CRDOBSERV"]
        assert trazas[0]["aviso"].startswith(td.AVISO_DOS_VECES)

    def test_dos_codigos_que_caben_entre_los_dos_quedan(self):
        """La PCR del 20-NOV: CL0801 y CO0801 por $73.200, y la factura tiene
        dos PCR de $73.200."""
        servicios = {FAC: [_linea("906913S1", "PROTEINA C REACTIVA", 1, 73200)] * 2}
        registros = [
            _registro("1", FAC, "CL0801", "906913S1", 73200),
            _registro("1", FAC, "CO0801", "906913S1", 73200),
        ]
        trazas = [_traza(r) for r in registros]
        assert td.aplicar_dobles(registros, trazas, servicios) == []
        assert len(registros) == 2 and all("NOTA:" not in r["CRDOBSERV"] for r in registros)

    def test_con_valores_distintos_no_se_adivina_cual_bajar(self):
        servicios = {FAC: [_linea("031102H", "RIZOTOMIA", 1, 5364200)]}
        registros = [
            _registro("1", FAC, "CL2301", "031102H", 4744340),
            _registro("1", FAC, "SO2301", "031102H", 1000000),
        ]
        trazas = [_traza(r) for r in registros]
        assert td.aplicar_dobles(registros, trazas, servicios) == []
        assert len(registros) == 2

    def test_dos_lineas_facturadas_no_es_doble(self):
        servicios = {
            FAC: [_linea("890451H", "INTERCONSULTA", 1, 159900)] * 2,
        }
        registros = [_registro("1", FAC, "FA0201", "890451H", 159900) for _ in range(2)]
        trazas = [_traza(r) for r in registros]
        assert td.aplicar_dobles(registros, trazas, servicios) == []
        assert len(registros) == 2

    def test_dos_glosas_parciales_no_son_un_doble(self):
        """Dos glosas de $50.000 sobre una línea de $159.900 no son el valor
        completo de la línea: esa no es la regla (lo vería DGH-09)."""
        servicios = {FAC: [_linea("890451H", "INTERCONSULTA", 1, 159900)]}
        registros = [_registro("1", FAC, "TA0201", "890451H", 50000) for _ in range(2)]
        trazas = [_traza(r) for r in registros]
        assert td.aplicar_dobles(registros, trazas, servicios) == []
        assert len(registros) == 2

    def test_el_aviso_del_lote_dice_cuanto_queda_por_debajo(self):
        registros, trazas, servicios = self._interconsultas()
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        aviso = td.aviso_de_los_dobles(salidas, "FAMISANAR")[0]
        assert "2 renglón(es) salen del archivo" in aviso
        assert "$319.800 por debajo de lo que glosó FAMISANAR" in aviso
        assert td.aviso_de_los_dobles([], "FAMISANAR") == []


# ─── 2. El tope por el copago ───────────────────────────────────────────────


def _lineas_de(lineas: dict[str, list[tuple[int, int]]]):
    return lambda codigo: lineas.get(codigo, [])


class TestElTope:
    def test_una_sola_linea_queda_en_lo_que_dice_dgh(self):
        registros = [_registro("1", FAC, "CO0601", "FMQ0215-2", 1200)]
        hecho = td.topes_del_documento(
            [0], registros, _lineas_de({"FMQ0215-2": [(1, 1200)]}), [1062], T885
        )
        ajustes, sin_cambio = hecho
        assert [(a.antes, a.despues) for a in ajustes] == [(1200, 1062)]
        assert sin_cambio == 0

    def test_dos_lineas_una_completa_y_la_otra_con_copago(self):
        """El CATÉTER de la HUS0000580335: el mensaje dice $5.800 (la última
        línea, que se paga completa) y la otra va a lo mínimo."""
        registros = [_registro("1", FAC, "CO0601", "FMQ0114", 5800) for _ in range(2)]
        ajustes, _ = td.topes_del_documento(
            [0, 1], registros, _lineas_de({"FMQ0114": [(1, 5800), (1, 5800)]}), [5800], T885
        )
        nuevos = {a.posicion: a.despues for a in ajustes}
        assert nuevos == {0: 5133}  # el último renglón queda con los $5.800 del mensaje

    def test_el_mensaje_va_donde_cuadra_exacto(self):
        """4.515 es la DIPIRONA (3 × 1.700 al 88,5 %), no la DEXTROSA de $5.100,
        aunque la DEXTROSA venga antes en el archivo."""
        registros = [
            _registro("1", FAC, "CO0701", "DEXTROSA", 5100),
            _registro("1", FAC, "CO0701", "DIPIRONA", 5100),
        ]
        lineas = {"DEXTROSA": [(1, 5100)], "DIPIRONA": [(3, 5100)]}
        ajustes, _ = td.topes_del_documento([0, 1], registros, _lineas_de(lineas), [4515], T885)
        assert [(a.posicion, a.despues) for a in ajustes] == [(1, 4515)]

    def test_la_linea_con_solo_una_parte_del_copago(self):
        """HIOSCINA $6.900 → $6.123: entre el 88,5 % ($6.106) y el 100 %."""
        registros = [_registro("1", FAC, "CO0701", "19997616-5", 6900)]
        ajustes, _ = td.topes_del_documento(
            [0], registros, _lineas_de({"19997616-5": [(1, 6900)]}), [6123], T885
        )
        assert ajustes[0].despues == 6123

    def test_un_mensaje_que_no_tiene_a_donde_ir(self):
        registros = [_registro("1", FAC, "CO0601", "FMQ0215-2", 1200)]
        assert (
            td.topes_del_documento(
                [0], registros, _lineas_de({"FMQ0215-2": [(1, 1200)]}), [999999], T885
            )
            is None
        )

    def test_si_con_lo_minimo_cabe_no_se_toca_y_se_cuenta(self):
        registros = [_registro("1", FAC, "CO0601", "FMQ0178-2", 3000)]
        ajustes, sin_cambio = td.topes_del_documento(
            [0], registros, _lineas_de({"FMQ0178-2": [(1, 3000), (1, 3000)]}), [2655], T885
        )
        assert ajustes == [] and sin_cambio == 1

    def test_cada_renglon_con_su_linea(self):
        """Las seis DIPIRONAS de $5.100 del 18-NOV: cada una queda en $4.515, y
        no una sola en $1.590."""
        registros = [_registro("1", FAC, "CO0701", "19993029-4", 5100) for _ in range(6)]
        lineas = {"19993029-4": [(3, 5100)] * 6}
        ajustes, _ = td.topes_del_documento(
            list(range(6)), registros, _lineas_de(lineas), [4515], T885
        )
        assert sorted(a.despues for a in ajustes) == [4515] * 6


# ─── 3. Completar lo que el tope bajó ───────────────────────────────────────


class TestLoQueNoCabeSeCompleta:
    def test_la_glosa_de_la_otra_clase(self):
        assert td.codigo_para("CO0601", "medicamento") == "CO0701"
        assert td.codigo_para("CO0701", "insumo") == "CO0601"
        assert td.codigo_para("TA0701", "insumo") == "TA0601"
        assert td.codigo_para("RARO", "insumo") == "RARO"
        assert td.codigo_para("CO0601", None) == "CO0601"

    def test_la_clase_de_cada_servicio(self):
        assert td.clase_del_servicio(_linea("FMQ0977", "HUMIFICADOR", 1, 1)) == "insumo"
        assert td.clase_del_servicio(_linea("20084687-22", "HEPARINA", 1, 1, med=True)) == (
            "medicamento"
        )
        # Un procedimiento no es de las dos clases: recibe lo completado solo si
        # los insumos y medicamentos no alcanzan (Yesid, 27-11-2026).
        assert td.clase_del_servicio(_linea("890201", "CONSULTA", 1, 1)) is None
        assert td.clase_del_servicio(_linea("AG001", "OTRO", 1, 1, med=True)) is None

    def _factura(self):
        lineas = [
            _linea("FMQ0215-2", "SONDA", 1, 1200),
            _linea("20036512-2", "SULBACTAM", 8, 163200, med=True),
            _linea("FMQ0977", "HUMIFICADOR", 1, 13200),
            _linea("20084687-22", "HEPARINA", 2, 58222, med=True),
            _linea("890201", "CONSULTA", 1, 900000),
        ]
        registros = [
            _registro("1", FAC, "CO0601", "FMQ0215-2", 1200),
            _registro("1", FAC, "CO0701", "20036512-2", 163200),
        ]
        return lineas, registros

    def test_primero_la_misma_clase_y_el_procedimiento_solo_si_no_alcanza(self):
        lineas, registros = self._factura()
        ajustes = [
            td.Ajuste(0, 1200, 1062, 1062, [1200], 1062, ""),
            td.Ajuste(1, 163200, 144432, 144432, [163200], 144432, ""),
        ]
        nuevos, falta, destino = td.completar(FAC, ajustes, registros, lineas, T885)
        por_codigo = {c.codigo: c.valor for c in nuevos}
        assert por_codigo == {"20084687-22": 18768, "FMQ0977": 138}
        assert destino == {0: [("FMQ0977", 138)], 1: [("20084687-22", 18768)]}
        assert falta == 0
        assert "890201" not in por_codigo

    def test_el_cupo_es_lo_minimo_que_paga_la_eps(self):
        lineas, registros = self._factura()
        ajustes = [td.Ajuste(1, 163200, 100000, 100000, [163200], 100000, "")]
        nuevos, falta, _ = td.completar(FAC, ajustes, registros, lineas, T885)
        cupos = {c.codigo: c.cupo for c in nuevos}
        # 2 × 25.763 (29.111 al 88,5 % es 25.763,2) y 13.200 al 88,5 %.
        assert cupos["20084687-22"] == td.lo_minimo(2, 58222, T885) == 51526
        assert cupos["FMQ0977"] == td.lo_minimo(1, 13200, T885) == 11682
        # 63.200 bajados: 51.526 en la HEPARINA y 11.674 en el HUMIFICADOR.
        assert sum(c.valor for c in nuevos) == 63200 and falta == 0

    def test_lo_que_no_cabe_en_los_insumos_va_a_otro_servicio(self):
        """Yesid, 27-11-2026, con la HUS0000587914: «acomodar todo para que
        cuadre con los servicios». Primero los insumos y medicamentos, y lo que
        no cabe, al servicio que la entidad no glosó (la CONSULTA)."""
        lineas, registros = self._factura()
        ajustes = [td.Ajuste(1, 163200, 50000, 50000, [163200], 50000, "")]
        nuevos, falta, destino = td.completar(FAC, ajustes, registros, lineas, T885)
        por_codigo = {c.codigo: c.valor for c in nuevos}
        assert por_codigo == {"20084687-22": 51526, "FMQ0977": 11682, "890201": 49992}
        assert falta == 0
        assert [k for k, _ in destino[1]] == ["20084687-22", "FMQ0977", "890201"]
        consulta = next(c for c in nuevos if c.codigo == "890201")
        registro, _ = td._renglon_completado(consulta, registros[1], "FAMISANAR")
        assert registro["CRNCONOBJ"] == "CO0701", "lleva la glosa del renglón topado"

    def test_lo_que_no_cabe_en_ningun_servicio_se_dice(self):
        lineas, registros = self._factura()
        lineas = [x for x in lineas if x.codigo != "890201"]
        ajustes = [td.Ajuste(1, 163200, 50000, 50000, [163200], 50000, "")]
        nuevos, falta, _ = td.completar(FAC, ajustes, registros, lineas, T885)
        assert sum(c.valor for c in nuevos) == 51526 + 11682
        assert falta == 113200 - 51526 - 11682


# ─── Todo junto ─────────────────────────────────────────────────────────────


class TestToparYCompletar:
    def _lote(self):
        servicios = {
            FAC: [
                _linea("FMQ0215-2", "SONDA NELATON", 1, 1200),
                _linea("FMQ0178-2", "JERINGA 10 ML", 1, 3000),
                _linea("20036512-2", "SULBACTAM", 8, 163200, med=True),
                _linea("FMQ0977", "HUMIFICADOR", 1, 13200),
                _linea("20084687-22", "HEPARINA", 2, 58222, med=True),
            ],
            "HUS0000900002": [_linea("903883H", "GLUCOSA", 1, 4700)],
        }
        registros = [
            _registro("1", FAC, "CO0601", "FMQ0215-2", 1200),
            _registro("1", FAC, "CO0601", "FMQ0178-2", 3000),
            _registro("1", FAC, "CO0701", "20036512-2", 163200),
            _registro("2", "HUS0000900002", "TA0801", "903883H", 4700),
        ]
        return registros, [_traza(r) for r in registros], servicios

    def test_el_total_no_cambia_y_lo_nuevo_va_con_su_factura(self):
        registros, trazas, servicios = self._lote()
        antes = sum(r["CROVALOBJ"] for r in registros)
        resultados = td.topar_y_completar(
            registros, trazas, servicios, {"1": [1062, 2655, 144432]}, "FAMISANAR"
        )
        assert sum(r["CROVALOBJ"] for r in registros) == antes
        assert len(trazas) == len(registros)
        assert [r["CRNCXC"] for r in registros] == [FAC] * 5 + ["HUS0000900002"]
        nuevos = [r for r in registros if td.MARCA_COMPLETADO in r["CRDOBSERV"]]
        assert {(r["SLNSERPRO"], r["CRNCONOBJ"]) for r in nuevos} == {
            ("20084687-22", "CO0701"),
            ("FMQ0977", "CO0601"),
        }
        assert all(r["CDCONSEC"] == "1" for r in nuevos)
        assert all(r["CRDOBSERV"].endswith(f"${r['CROVALOBJ']}") for r in registros)
        r = resultados[0]
        assert (r.ajustados, r.bajado, r.completados, r.falta) == (3, 138 + 345 + 18768, 2, 0)
        assert r.tasa == T885

    def test_los_avisos_de_cada_renglon(self):
        registros, trazas, servicios = self._lote()
        td.topar_y_completar(registros, trazas, servicios, {"1": [1062]}, "FAMISANAR")
        assert trazas[0]["aviso"].startswith(td.AVISO_AJUSTADO)
        assert "Queda en $1.062, y los $138 se completan en FMQ0977 ($138)" in trazas[0]["aviso"]
        nueva = next(t for t in trazas if t["aviso"].startswith(td.AVISO_COMPLETADO))
        assert nueva["confianza"] == "BAJA" and nueva["valor"] == 138

    def test_si_los_mensajes_no_cuadran_no_se_toca_nada(self):
        registros, trazas, servicios = self._lote()
        copia = [dict(r) for r in registros]
        resultados = td.topar_y_completar(registros, trazas, servicios, {"1": [7]}, "FAMISANAR")
        assert registros == copia
        assert resultados[0].sin_usar
        aviso = td.avisos_del_copago({}, resultados, {"1", "2"}, {"1": [7]}, {}, "FAMISANAR", True)
        assert "no se pudieron ubicar con certeza" in aviso[0]

    def test_un_documento_que_no_es_del_lote_se_avisa(self):
        registros, trazas, servicios = self._lote()
        mensajes = {"9": [1062]}
        resultados = td.topar_y_completar(registros, trazas, servicios, mensajes, "FAMISANAR")
        assert resultados == []
        aviso = td.avisos_del_copago({}, [], {"1", "2"}, mensajes, {}, "FAMISANAR", True)
        assert "trae el documento 9, que no está en este lote" in aviso[0]

    def test_el_aviso_del_lote_dice_lo_que_paso(self):
        registros, trazas, servicios = self._lote()
        resultados = td.topar_y_completar(
            registros, trazas, servicios, {"1": [1062, 2655, 144432]}, "FAMISANAR"
        )
        aviso = td.avisos_del_copago(
            {FAC: (239422, 200000)},
            resultados,
            {"1", "2"},
            {"1": [1062, 2655, 144432]},
            {"2": ["otro error"]},
            "FAMISANAR",
            True,
        )
        assert aviso[0].startswith(f"{FAC} (documento 1): DGH devolvió 3")
        assert "el paciente pagó el 11,5 %" in aviso[0]
        assert "La factura sigue dando lo que glosó FAMISANAR" in aviso[0]
        assert "1 mensaje(s) que no son de valor" in aviso[1]


class TestSinCopagoNoSeCompleta:
    """Lo completado se decidió para el copago (OT-11, 23-11-2026). Si DGH
    rechaza una factura que no muestra copago (el saldo es lo facturado y los
    mensajes valen la línea completa), el tope se pone y lo que baja no se
    completa en otros servicios: queda como NO CUADRA, con su aviso."""

    def _lote(self):
        servicios = {
            FAC: [
                _linea("FMQ0113", "CATETER", 1, 5800),
                _linea("FMQ0977", "HUMIFICADOR", 1, 13200),
            ]
        }
        # La entidad objetó el catéter dos veces, con dos glosas distintas.
        registros = [
            _registro("1", FAC, "CO0601", "FMQ0113", 5800),
            _registro("1", FAC, "CO0601", "FMQ0113", 3000),
        ]
        return registros, [_traza(r) for r in registros], servicios

    def test_se_pone_el_tope_y_no_se_completa(self):
        registros, trazas, servicios = self._lote()
        resultados = td.topar_y_completar(registros, trazas, servicios, {"1": [5800]}, "FAMISANAR")
        assert sum(r["CROVALOBJ"] for r in registros) == 5800
        assert not any(td.MARCA_COMPLETADO in r["CRDOBSERV"] for r in registros)
        r = resultados[0]
        assert r.sin_copago and r.falta == 3000 and r.completados == 0
        # Lo que no casa uno a uno con una línea se baja del renglón más grande.
        assert [r["CROVALOBJ"] for r in registros] == [2800, 3000]
        assert "no se completan: la factura no muestra copago" in trazas[0]["aviso"]
        aviso = td.avisos_del_copago({}, resultados, {"1"}, {"1": [5800]}, {}, "FAMISANAR", True)
        assert "la factura no muestra copago" in aviso[0] and "NO CUADRA por $3.000" in aviso[0]

    def test_con_el_saldo_menor_si_se_completa(self):
        registros, trazas, servicios = self._lote()
        resultados = td.topar_y_completar(
            registros, trazas, servicios, {"1": [5800]}, "FAMISANAR", con_copago={FAC}
        )
        assert sum(r["CROVALOBJ"] for r in registros) == 8800
        assert resultados[0].completados == 1 and not resultados[0].sin_copago


class TestElTotalDeLosCodigos:
    """El mensaje «El TOTAL de conceptos objetados al servicio X (T) es mayor que
    el valor del servicio (V)» del archivo de errores (lote del 20-NOV)."""

    _MENSAJE = (
        "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle) El TOTAL de conceptos "
        "objetados al servicio 031102H (9.488.680,00) es mayor que el valor del "
        "servicio(5.364.200,00)."
    )

    def test_si_ya_cabe_lo_dice(self):
        registros = [_registro("10", FAC, "CL2301", "031102H", 4744340)]
        otros = {"10": [self._MENSAJE, self._MENSAJE, "Otro mensaje"]}
        avisos, resto = td.avisos_del_total(registros, otros, "FAMISANAR")
        (aviso,) = avisos
        assert aviso.startswith(f"{FAC} (documento 10)")
        assert "($9.488.680 de $5.364.200)" in aviso and "Ahora va por $4.744.340" in aviso
        assert resto == {"10": ["Otro mensaje"]}

    def test_si_sigue_pasando_lo_dice(self):
        registros = [
            _registro("10", FAC, "CL2301", "031102H", 4744340),
            _registro("10", FAC, "SO2301", "031102H", 1000000),
        ]
        avisos, resto = td.avisos_del_total(registros, {"10": [self._MENSAJE]}, "FAMISANAR")
        assert "Sigue en $5.744.340" in avisos[0] and resto == {}

    def test_si_el_documento_no_es_del_lote_no_se_usa(self):
        registros = [_registro("10", FAC, "CL2301", "031102H", 4744340)]
        avisos, _ = td.avisos_del_total(registros, {"99": [self._MENSAJE]}, "FAMISANAR")
        assert "documento 99" in avisos[0] and "No se usó" in avisos[0]


class TestLoDeLaGlosaRepetidaSeCompleta:
    """Lote FAMISANAR del 20-NOV. La SO2301 de la RIZOTOMIA salió por la regla
    de los dobles y el archivo quedó $4.744.340 por debajo. Yesid: «la glosa es
    por 19 y me da un archivo por 15» (25-11-2026). Lo suyo se completa en la
    misma factura, como el copago."""

    _SERVICIOS = {
        FAC: [
            _linea("031102H", "RIZOTOMIA", 1, 5364200),
            *[_linea("879201", "TOMOGRAFIA DE COLUMNA", 1, 675900)] * 5,
            *[_linea("879205", "TOMOGRAFIA COMPLEMENTO A MIELOGRAFIA", 1, 397500)] * 2,
            _linea("890793", "CONSULTA DE URGENCIAS", 1, 85500),
        ]
    }

    def _armar(self):
        registros = [
            _registro("10", FAC, "CL2301", "031102H", 4744340),
            _registro("10", FAC, "SO2301", "031102H", 4744340),
        ]
        trazas = [_traza(r) for r in registros]
        repetidos: list = []
        salidas = td.aplicar_dobles(registros, trazas, self._SERVICIOS, repetidos)
        return registros, trazas, salidas, repetidos

    def test_primero_el_mismo_servicio_y_despues_el_de_mas_cupo(self):
        registros, trazas, salidas, repetidos = self._armar()
        assert [r["CRNCONOBJ"] for r, _ in repetidos] == ["SO2301"]
        completado, falta = td.completar_los_dobles(
            registros, trazas, self._SERVICIOS, repetidos, "FAMISANAR"
        )
        assert (completado, falta) == (4744340, 0)
        assert [(r["CRNCONOBJ"], r["SLNSERPRO"], r["CROVALOBJ"]) for r in registros] == [
            ("CL2301", "031102H", 4744340),
            ("SO2301", "031102H", 619860),
            ("SO2301", "879201", 3379500),
            ("SO2301", "879205", 744980),
        ]
        assert sum(r["CROVALOBJ"] for r in registros) == 9488680
        assert all(r["CDCONSEC"] == "10" for r in registros)
        assert trazas[1]["aviso"].startswith(td.AVISO_COMPLETADO_DOBLE)
        assert trazas[1]["confianza"] == "BAJA"
        assert (
            "se completa en este servicio para cuadrar con la glosa$619860"
            in (registros[1]["CRDOBSERV"])
        )
        assert "Lo suyo se completa en 031102H ($619.860), 879201" in salidas[0]["aviso"]

    def test_con_copago_el_cupo_es_lo_minimo_que_paga_la_eps(self):
        registros, trazas, _, repetidos = self._armar()
        td.completar_los_dobles(
            registros, trazas, self._SERVICIOS, repetidos, "FAMISANAR",
            tasas={FAC: Decimal("0.885")},
        )  # fmt: skip
        por_servicio = {r["SLNSERPRO"]: r["CROVALOBJ"] for r in registros[1:]}
        # La rizotomía, hasta su valor completo (DGH mide así el total de los
        # códigos); las tomografías, al 88,5 %.
        assert por_servicio["031102H"] == 619860
        assert por_servicio["879201"] == 5 * td.lo_minimo(1, 675900, Decimal("0.885"))

    def test_lo_que_no_cabe_queda_dicho(self):
        servicios = {FAC: [_linea("031102H", "RIZOTOMIA", 1, 5364200)]}
        registros = [
            _registro("10", FAC, "CL2301", "031102H", 4744340),
            _registro("10", FAC, "SO2301", "031102H", 4744340),
        ]
        trazas = [_traza(r) for r in registros]
        repetidos: list = []
        salidas = td.aplicar_dobles(registros, trazas, servicios, repetidos)
        completado, falta = td.completar_los_dobles(
            registros, trazas, servicios, repetidos, "FAMISANAR"
        )
        assert (completado, falta) == (619860, 4124480)
        assert (
            "$4.124.480 no caben en ningún servicio de la factura: NO CUADRA"
            in (salidas[0]["aviso"])
        )
        aviso = td.aviso_de_los_dobles(salidas, "FAMISANAR", completado)[0]
        assert "El archivo queda $4.124.480 por debajo de lo que glosó FAMISANAR" in aviso

    def test_el_aviso_del_lote_dice_que_da_el_total(self):
        registros, trazas, salidas, repetidos = self._armar()
        completado, _ = td.completar_los_dobles(
            registros, trazas, self._SERVICIOS, repetidos, "FAMISANAR"
        )
        aviso = td.aviso_de_los_dobles(salidas, "FAMISANAR", completado)[0]
        assert "($4.744.340) se completó en otros servicios de la misma factura" in aviso
        assert "El archivo da lo que glosó FAMISANAR" in aviso

    def test_sin_saber_el_copago_el_mismo_servicio_va_por_su_valor(self):
        """El primer cargue: la factura tiene copago, pero no hay mensajes de
        DGH. La rizotomía igual recibe hasta su valor completo."""
        registros, trazas, _, repetidos = self._armar()
        td.completar_los_dobles(
            registros, trazas, self._SERVICIOS, repetidos, "FAMISANAR", con_copago=[FAC]
        )
        assert (registros[1]["SLNSERPRO"], registros[1]["CROVALOBJ"]) == ("031102H", 619860)
        assert registros[2]["CROVALOBJ"] == 5 * td.lo_minimo(1, 675900, td.TASA_SIN_SABER)

    def test_el_servicio_de_otra_repetida_no_recibe_mas_de_lo_que_paga_la_eps(self):
        """Dos glosas repetidas en una factura con copago: la segunda
        rizotomía recibe lo de la primera solo hasta lo que paga la EPS."""
        servicios = {
            FAC: [
                _linea("031102H", "RIZOTOMIA", 1, 1000000),
                _linea("031103H", "OTRA RIZOTOMIA", 1, 2000000),
            ]
        }
        registros = [
            _registro("10", FAC, "CL2301", "031102H", 800000),
            _registro("10", FAC, "SO2301", "031102H", 800000),
            _registro("10", FAC, "CL2301", "031103H", 1100000),
            _registro("10", FAC, "SO2301", "031103H", 1100000),
        ]
        trazas = [_traza(r) for r in registros]
        repetidos: list = []
        td.aplicar_dobles(registros, trazas, servicios, repetidos)
        tasa = Decimal("0.885")
        td.completar_los_dobles(
            registros, trazas, servicios, repetidos, "FAMISANAR", tasas={FAC: tasa}
        )
        en = collections.Counter()
        for r in registros:
            en[r["SLNSERPRO"]] += r["CROVALOBJ"]
        # Ninguno pasa lo que vale, y el que recibe de otro no pasa lo que paga
        # la EPS.
        assert en["031102H"] <= 1000000 and en["031103H"] <= 2000000
        recibido = sum(
            r["CROVALOBJ"]
            for r in registros
            if r["SLNSERPRO"] == "031103H" and "031102H también" in r["CRDOBSERV"]
        )
        assert recibido + 1100000 <= td.lo_minimo(1, 2000000, tasa)
