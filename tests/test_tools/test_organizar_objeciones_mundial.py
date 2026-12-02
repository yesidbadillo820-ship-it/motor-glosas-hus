"""Tests del bot de SEGUROS MUNDIAL (tools/organizar_objeciones_mundial.py).

SEGUROS MUNDIAL es un seguro SOAT y no manda Excel: manda la liquidación de
siniestros en PDF («LIQ-…»), con varias reclamaciones por PDF y TODOS los
renglones de cada cuenta, objetados o no. El lote real del 23-10-2026 trajo 5
facturas y 101 renglones objetados por $19.531.471.

Lo que hay que cuidar:
- que el PDF se lea completo, por las rayas de la tabla (una descripción en
  tres líneas es un solo renglón; un código partido en dos líneas es uno), y
  que si no cuadra al peso con sus totales, no se entregue nada;
- que el código de glosa de la Res. 3047 pase al de la 2284 con la tabla, y
  que una causal nueva no reciba un código inventado;
- que los procedimientos vayan con el SOAT que nombra MUNDIAL (P-80) y las
  partes de una cirugía con el código de la cirugía; que un código propio de
  MUNDIAL para un medicamento no se confunda con un SOAT;
- que los medicamentos e insumos vayan con el código del DGH, por el nombre de
  la observación cuando el código de MUNDIAL es genérico, y que ninguna celda
  de SLNSERPRO quede vacía (DGH-06).

Los PDF de estas pruebas se arman a propósito, con la forma del real y sin
datos de pacientes.
"""

from __future__ import annotations

import datetime as dt
import io
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_mundial as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")
pymupdf = pytest.importorskip("pymupdf")

_FECHA = dt.datetime(2026, 10, 28)
F = "HUS0000554066"
F2 = "HUS0000551657"

# Dónde empieza cada columna en el PDF real (las rayas vienen partidas así).
_BORDES = [30, 64, 212, 237, 297, 357, 417, 566]


def _plata(v: int) -> str:
    return f"{v:,}.00"


def _pagina(doc, reclamo: dict) -> None:
    p = doc.new_page(width=595.5, height=842)
    p.insert_text((200, 40), "LIQUIDACION DE SINIESTROS SOAT", fontsize=9)
    p.insert_text((40, 60), reclamo.get("liq", "LIQ-20261023101088"), fontsize=7)
    p.insert_text(
        (40, 80),
        f"Liquididación de siniestro No. {reclamo.get('siniestro', '14-2026-1')}",
        fontsize=7,
    )
    p.insert_text((40, 95), f"Número de reclamacion: {reclamo['factura']}", fontsize=7)

    def raya(y):
        for x0, x1 in zip(_BORDES, _BORDES[1:]):
            p.draw_rect(pymupdf.Rect(x0, y, x1 + 1, y + 1), color=(0, 0, 0), fill=(0, 0, 0))

    # La ratificación (lote del 19-11-2026) cambia los títulos de la quinta y
    # la sexta columna y los totales de abajo.
    ratificada = reclamo.get("ratificada", False)
    quinta, sexta = (
        ("Objetado Inicial", "Objetado Actual") if ratificada else ("Aprobado", "Objetado")
    )
    y = 120
    raya(y)
    for x, t in zip(
        (32, 113, 215, 244, 306, 367, 464),
        ("Código", "Descripción", "Cant", "Reclamado", quinta, sexta, "Observación"),
    ):
        p.insert_text((x, y + 15), t, fontsize=7)
    y += 25
    raya(y)
    for codigo, desc, cant, recl, apr, obj, obs in reclamo["renglones"]:
        codigos = codigo if isinstance(codigo, list) else [codigo]
        alto = max(len(desc), len(obs), len(codigos)) * 10 + 8
        for i, c in enumerate(codigos):
            p.insert_text((38, y + 12 + i * 10), c, fontsize=7)
        for i, d in enumerate(desc):
            p.insert_text((67, y + 12 + i * 10), d, fontsize=7)
        for i, o in enumerate(obs):
            p.insert_text((420, y + 12 + i * 10), o, fontsize=7)
        p.insert_text((223, y + 12), str(cant), fontsize=7)
        for x, v in ((250, recl), (310, apr), (372, obj)):
            p.insert_text((x, y + 12), _plata(v), fontsize=7)
        y += alto
        raya(y)
    recl = reclamo.get("t_recl", sum(r[3] for r in reclamo["renglones"]))
    apr = sum(r[4] for r in reclamo["renglones"])
    obj = reclamo.get("t_obj", sum(r[5] for r in reclamo["renglones"]))
    p.insert_text((38, y + 12), "Total", fontsize=7)
    for x, v in ((250, recl), (310, apr), (372, obj)):
        p.insert_text((x, y + 12), _plata(v), fontsize=7)
    raya(y + 18)
    p.insert_text((40, y + 40), f"Valor de Reclamación: ${_plata(recl)}", fontsize=7)
    if ratificada:
        p.insert_text((40, y + 50), f"Valor Objetado Anterior: ${_plata(apr)}", fontsize=7)
        p.insert_text((40, y + 60), f"Valor Objetado Actual: ${_plata(obj)}", fontsize=7)
        p.insert_text((40, y + 70), "Valor Pagado Acumulado : $0.00", fontsize=7)
        return
    p.insert_text((40, y + 50), f"Valor objetado: ${_plata(obj)}", fontsize=7)
    p.insert_text((40, y + 60), f"Valor Pagado: ${_plata(apr)}", fontsize=7)


def _pdf(tmp_path: Path, reclamos: list[dict], nombre: str = "LIQ-20261023008200.pdf") -> Path:
    doc = pymupdf.open()
    carta = doc.new_page(width=595.5, height=842)
    carta.insert_text((40, 60), "LIQUIDACION DE SINIESTROS SOAT", fontsize=9)
    carta.insert_text((40, 80), "Nos permitimos informarle que hemos realizado un pago", fontsize=7)
    for r in reclamos:
        _pagina(doc, r)
    ruta = tmp_path / nombre
    doc.save(str(ruta))
    doc.close()
    return ruta


# Un renglón: (código, [descripción], cant, reclamado, aprobado, objetado, [observación])
_FENITOINA = (
    "1551",
    ["FENITOINA SODICA x 100 MG", "(EPAMIN) CAPSULA"],
    3,
    2400,
    0,
    2400,
    [
        "6072 >> Los cargos por medicamentos no son",
        "pertinentes. >> Se objeta medicamento",
        "(**FENITOINA SODICA x 100 MG **), no pertinente.",
    ],
)
_TAC = (
    "21708",
    ["TOMOGRAFIA COMPUTARIZADA", "COLUMNA CERVICAL, DORSAL O", "LUMBAR (HASTA TRES ESPACIOS)"],
    1,
    711500,
    0,
    711500,
    ["6082 >> Los cargos por ayudas diagnosticas", "no son pertinentes. >> Se objeta el TAC."],
)
_CATETER = (
    "00010",
    ["INSUMOS MEDICOS"],
    1,
    5800,
    4412,
    1388,
    ["2063 >> Los cargos por materiales presentan", "diferencias. >> Se objeta MVC", "(**CATETER INTRAVENOSO 18**), se reconoce."],
)  # fmt: skip
_TOBRADEX = ("3207", ["TOBRAMICINA AL 3%"], 1, 18200, 18200, 0, [])


def _dgh(lineas):
    """{factura: [LineaDgh]}; cada línea es (factura, código, desc, cant, valor)."""
    fuera: dict[str, list] = {}
    for factura, codigo, desc, cant, valor in lineas:
        fuera.setdefault(factura, []).append(
            cd.LineaDgh(codigo, desc, "", "", "", "", "", cant, valor)
        )
    for ls in fuera.values():
        peso, indice = cd.pesos_propios(ls), cd.indice_palabras(ls)
        for x in ls:
            x.pesos, x.indice = peso, indice
    return fuera


_LINEAS = [
    (F, "20097693-5", "FENITOINA SODICA X 100 MG CAPSULA", 3, 2400),
    (F, "879201", "TOMOGRAFIA COMPUTADA DE COLUMNA SEGMENTOS CERVICAL", 1, 711500),
    (F, "FMQ0112", "CATETER INTRAVENOSO 18", 1, 5800),
    (F, "230345-1", "TOBRAMICINA 3 MG + DEXAMETASONA 1 MG SOL. OFT", 1, 18200),
    (F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION (ESTANDAR)", 1, 42800),
]


def _armar(tmp_path, renglones, lineas=None, factura=F):
    reclamos = bot.leer_liquidaciones([_pdf(tmp_path, [{"factura": factura[:3] + factura[7:],
                                                        "renglones": renglones}])])  # fmt: skip
    objeciones = bot.objeciones_de(reclamos)
    trazas: list[dict] = []
    servicios = _dgh(lineas if lineas is not None else _LINEAS)
    filas = bot.construir_filas(objeciones, _FECHA, servicios, trazas, [])
    return reclamos, objeciones, filas, trazas


# ─── La lectura del PDF ──────────────────────────────────────────────────────


class TestLaLecturaDelPdf:
    def test_lee_cada_renglon_completo_y_cuadra_con_sus_totales(self, tmp_path):
        (r,) = bot.leer_liquidaciones([_pdf(tmp_path, [{"factura": "HUS554066",
                                                        "renglones": [_FENITOINA, _TOBRADEX, _TAC]}])])  # fmt: skip
        assert r["factura"] == F and r["siniestro"] == "14-2026-1"
        assert [x["codigo"] for x in r["renglones"]] == ["1551", "3207", "21708"]
        tac = r["renglones"][2]
        assert tac["descripcion"].startswith("TOMOGRAFIA COMPUTARIZADA COLUMNA")
        assert "(HASTA TRES ESPACIOS)" in tac["descripcion"], "las tres líneas son un renglón"
        assert (tac["reclamado"], tac["aprobado"], tac["objetado"]) == (711500, 0, 711500)
        assert tac["causal"] == "6082"
        assert (r["t_reclamado"], r["t_objetado"]) == (732100, 713900)

    def test_un_codigo_partido_en_dos_lineas_es_uno(self, tmp_path):
        cirugia = (["14165A", "N"], ["REDUCCION ABIERTA FRACTURA"], 1, 411700, 333025, 78675,
                   ["1231 >> Los cargos por procedimientos >>", "Facturan 14165 y soportan 13273."])  # fmt: skip
        (r,) = bot.leer_liquidaciones([_pdf(tmp_path, [{"factura": "HUS552942",
                                                        "renglones": [cirugia]}])])  # fmt: skip
        assert r["renglones"][0]["codigo"] == "14165AN"

    def test_si_no_cuadra_con_sus_totales_no_se_entrega_nada(self, tmp_path):
        ruta = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_FENITOINA], "t_obj": 9999}])
        with pytest.raises(ValueError, match="No se leyó bien"):
            bot.leer_liquidaciones([ruta])

    def test_varias_reclamaciones_en_un_pdf_y_la_repetida_se_lee_una_vez(self, tmp_path):
        ruta = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_FENITOINA]},
                               {"factura": "HUS551657", "siniestro": "14-2026-2", "renglones": [_TAC]}])  # fmt: skip
        otra = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_FENITOINA]}], "OTRA.pdf")
        avisos: list[str] = []
        reclamos = bot.leer_liquidaciones([ruta, otra], avisos)
        assert [r["factura"] for r in reclamos] == [F, F2]
        assert any("dos veces" in a for a in avisos)

    def test_un_pdf_que_no_es_una_liquidacion(self, tmp_path):
        doc = pymupdf.open()
        doc.new_page().insert_text((40, 60), "Objeción a Factura N° HUS0000548556", fontsize=9)
        ruta = tmp_path / "otro.pdf"
        doc.save(str(ruta))
        with pytest.raises(ValueError, match="no parece una liquidación"):
            bot.leer_liquidaciones([ruta])
        assert not bot.es_liquidacion_mundial(ruta.read_bytes())
        assert bot.es_liquidacion_mundial(_pdf(tmp_path, [{"factura": "HUS1234567",
                                                           "renglones": [_TAC]}]).read_bytes())  # fmt: skip
        assert not bot.es_liquidacion_mundial(b"%PDF-1.4 roto")

    def test_las_letras_especiales_del_pdf(self):
        assert bot._limpio("perঞnente diagnósঞco Arঠculo Radiograࣱa") == (
            "pertinente diagnóstico Artículo Radiografía"
        )

    @pytest.mark.parametrize(
        ("texto", "nombre"),
        [
            ("6063 >> x >> Se objeta MVC (**CATETER INTRAVENOSO 18**), se reconoce.", "CATETER INTRAVENOSO 18"),
            ("1115 >> x >> Se objeta (n) (**elementos propios de sala de cirugía**), no.", ""),
            ("6062 >> x >> Se objeta equipo de bomba, no pertinente.", "equipo de bomba"),
            ("1065 >> x >> SE OBJETA MATERIAL DE OSTEOSÍNTESIS, IPS FACTURA SIN", ""),
            ("6072 >> x >> Se objeta medicamento (**52 DEXTROSA AL 5% x 500 ML**), no.", "DEXTROSA AL 5% x 500 ML"),
        ],
    )  # fmt: skip
    def test_el_item_que_nombra_la_observacion(self, texto, nombre):
        assert bot.nombre_del_item({"texto": texto}) == nombre


# ─── El código de glosa ──────────────────────────────────────────────────────


class TestElCodigoDeGlosa:
    def test_la_tabla_sale_del_catalogo_oficial(self):
        """Ningún código inventado: todos están en el Manual Único de la Res. 2284."""
        fuente = (
            Path(__file__).resolve().parents[2] / "app/services/catalogo_glosas.py"
        ).read_text(encoding="utf-8")
        for causal, codigo in bot.CODIGO_DE_CAUSAL.items():
            assert f'    "{codigo}":' in fuente, f"{causal} → {codigo} no está en el catálogo"

    def test_las_que_ya_aprobo_yesid_para_axa_son_las_mismas(self):
        """OT-05: medicamento no pertinente CL0701, MVC TA0701, material MVC
        TA0601, material no pertinente CL0601, Art. 49 FA0502, ayuda
        diagnóstica no pertinente CL0801, incluido en otro FA5802."""
        t = bot.CODIGO_DE_CAUSAL
        assert (t["6072"], t["2072"], t["2063"], t["6062"], t["1115"], t["6082"], t["1272"]) == (
            "CL0701", "TA0701", "TA0601", "CL0601", "FA0502", "CL0801", "FA5802",
        )  # fmt: skip

    def test_una_causal_nueva_no_recibe_un_codigo_inventado(self, tmp_path):
        nueva = ("1551", ["FENITOINA SODICA x 100 MG"], 3, 2400, 0, 2400,
                 ["9999 >> Una causal que no está.", ">> Se objeta."])  # fmt: skip
        _, objeciones, filas, trazas = _armar(tmp_path, [nueva])
        assert filas[0]["CRNCONOBJ"] is None
        assert "9999" in trazas[0]["aviso"]
        avisos = bot.avisos_del_lote(objeciones, [], {})
        assert any("sin código de glosa" in a and "9999" in a for a in avisos)


# ─── El servicio de cada renglón ─────────────────────────────────────────────


class TestElServicio:
    def test_el_procedimiento_va_con_su_soat_y_el_medicamento_con_el_dgh(self, tmp_path):
        _, _, filas, trazas = _armar(tmp_path, [_FENITOINA, _TOBRADEX, _TAC, _CATETER])
        assert [(f["SLNSERPRO"], f["CRNCONOBJ"], f["CROVALOBJ"]) for f in filas] == [
            ("20097693-5", "CL0701", 2400),
            ("21708", "CL0801", 711500),
            ("FMQ0112", "TA0601", 1388),
        ], "lo aprobado sin objetar (TOBRADEX) no va"
        assert "879201" in trazas[1]["servicio_dgh"], "el reporte dice cuál es en el DGH"
        assert all(f["CTNCENCOS"] is None for f in filas)
        assert {f["CROTIPOBJ"] for f in filas} == {2}, "CL y TA en la misma factura: MIXTA"

    def test_las_partes_de_una_cirugia_van_con_la_cirugia(self):
        o = {"codigo_mundial": "14165AN", "descripcion": "REDUCCION ABIERTA FRACTURA"}
        assert bot.codigo_soat(o)[0] == "14165"
        o = {"codigo_mundial": "2230CX", "descripcion": "BLEFARORRAFIA (CX) GRUPO 4"}
        assert bot.codigo_soat(o)[0] == "2230"

    def test_un_codigo_de_medicamento_de_mundial_no_es_un_soat(self):
        for codigo, desc in (("3014", "CLORURO DE SODIO BP 0.9% x 500 ML BOLSA"),
                             ("1551", "FENITOINA SODICA x 100 MG"), ("153", "CEFRADINA 1 GR"),
                             ("00010", "INSUMOS MEDICOS")):  # fmt: skip
            assert bot.codigo_soat({"codigo_mundial": codigo, "descripcion": desc}) == ("", "")

    def test_el_insumo_generico_sin_nombre_va_por_el_valor(self, tmp_path):
        """17-11-2026, Yesid: «tener en cuenta por el valor con el archivo de
        servicios facturados para saber que servicio estan glosando». Si un
        solo insumo de la factura vale lo que MUNDIAL dice que se cobró, con la
        misma cantidad, es ése. Hasta ese día iba a REVISAR aunque el valor lo
        dijera."""
        bomba = ("00010", ["INSUMOS MEDICOS"], 1, 42800, 0, 42800,
                 ["6062 >> Los cargos por materiales >>", "(**elementos propios de sala**)."])  # fmt: skip
        _, _, filas, trazas = _armar(tmp_path, [bomba])
        assert filas[0]["SLNSERPRO"] == "FMQ0158"
        assert trazas[0]["confianza"] == "ALTA" and not trazas[0]["aviso"]
        assert trazas[0]["motivos"] == (
            "MUNDIAL no le pone código al ítem (00010 «INSUMOS MEDICOS»): es el único "
            "medicamento o insumo de la factura que vale $42.800"
        )

    def test_si_la_factura_tiene_un_solo_codigo_de_suministros_es_ese(self, tmp_path):
        """La HUS0000551657 tiene en DGH todos sus medicamentos e insumos como
        «MED MEDICAMENTO ANULAR»."""
        lineas = [(F2, "MED", "MEDICAMENTO ANULAR", 1, 500000),
                  (F2, "10A004", "INTERNACION COMPLEJIDAD ALTA", 1, 376900)]  # fmt: skip
        reclamos, objeciones, filas, trazas = _armar(tmp_path, [_FENITOINA, _CATETER], lineas, F2)
        assert [f["SLNSERPRO"] for f in filas] == ["MED", "MED"]
        assert all("MEDICAMENTO ANULAR" in t["aviso"] for t in trazas)
        avisos = bot.avisos_del_lote(objeciones, reclamos, _dgh(lineas))
        assert any("MED «MEDICAMENTO ANULAR»" in a for a in avisos)

    def test_lo_que_no_cruza_se_completa_y_nunca_queda_vacio(self, tmp_path):
        raro = ("IC9999", ["Elemento que la factura no tiene"], 1, 7777, 0, 7777,
                ["6062 >> Los cargos por materiales >>", "Se objeta elemento raro, no pertinente."])  # fmt: skip
        _, _, filas, trazas = _armar(tmp_path, [raro])
        assert filas[0]["SLNSERPRO"], "DGH-06: nunca vacío"
        assert filas[0]["SLNSERPRO"] in {x[1] for x in _LINEAS}, "y sale de la factura"
        assert trazas[0]["confianza"] == "BAJA" and "lo completó el bot" in trazas[0]["aviso"]

    def test_un_insumo_nunca_cae_en_un_procedimiento(self, tmp_path):
        cateter = ("IC2920", ["Cateter insyte 18,20,22 unidad"], 1, 711500, 0, 711500,
                   ["6062 >> x >>", "Se objeta cateter, no pertinente."])  # fmt: skip
        _, _, filas, _ = _armar(tmp_path, [cateter])
        assert filas[0]["SLNSERPRO"] != "879201", "vale lo mismo que el TAC, pero no es un TAC"


# ─── El archivo y la pantalla ────────────────────────────────────────────────


def _export_dgh(ruta: Path, lineas) -> Path:
    wb = openpyxl.Workbook()
    wb.active.append(["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                      "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "aaa",
                      "CAT_SERVICIOS", "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    for factura, codigo, desc, cant, valor in lineas:
        wb.active.append([codigo, desc, codigo, desc, "", factura, None, cant, valor, 1])
    wb.save(str(ruta))
    return ruta


def test_por_la_linea_de_comandos_cuadra_y_cumple_las_reglas(tmp_path):
    pdf = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_FENITOINA, _TOBRADEX, _TAC]}])
    dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
    salida, cruce = tmp_path / "O.xlsx", tmp_path / "C.xlsx"
    assert bot.main(["--pdf", str(pdf), "--servicios-dgh", str(dgh), "--salida", str(salida),
                     "--reporte-cruce", str(cruce), "--fecha", "2026-10-28"]) == 0  # fmt: skip
    ws = openpyxl.load_workbook(str(salida)).active
    cols = [c.value for c in ws[1]]
    assert len(cols) == 16 and cols[12] == "CTNCENCOS"
    filas = [dict(zip(cols, r, strict=True)) for r in ws.iter_rows(min_row=2, values_only=True)]
    assert sum(f["CROVALOBJ"] for f in filas) == 713900
    assert {f["CDCONSEC"] for f in filas} == {"1"}
    assert all(f["CDFECDOC"].date() == dt.date(2026, 10, 28) for f in filas)
    assert {"CRUCE", "REVISAR", "RESUMEN"} <= set(openpyxl.load_workbook(str(cruce)).sheetnames)


class TestLaPantalla:
    def test_reconoce_la_liquidacion_y_un_pdf_que_no_es_suyo_sigue_siendo_de_emssanar(
        self, tmp_path
    ):
        from app.services import objeciones_dgh_service as svc

        mundial = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_TAC]}]).read_bytes()
        assert svc.detectar_entidad(mundial).id == "mundial"
        assert svc.detectar_entidad(b"%PDF-1.4 cualquier cosa").id == "emssanar"

    def test_de_punta_a_punta(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        uno = _pdf(
            tmp_path, [{"factura": "HUS554066", "renglones": [_FENITOINA, _TAC]}]
        ).read_bytes()
        pdfs = [uno, uno]  # el mismo PDF subido dos veces
        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS).read_bytes()
        r = svc.procesar(pdfs, dgh, fecha="2026-10-28")
        assert r.entidad_id == "mundial" and r.objeciones == 2, "la factura repetida se lee una vez"
        assert r.reglas_ok, r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_SEGUROS MUNDIAL_28102026.xlsx"
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active
        assert [c.value for c in ws["K"]][1:] == ["20097693-5", "21708"]


# ─── Lo que encontró la revisión independiente (28-10-2026) ─────────────────


class TestLoQueEncontroLaRevision:
    def test_el_renglon_partido_entre_dos_paginas_con_el_pedazo_del_codigo(self, tmp_path):
        """El 14165CX de la HUS552942 empieza en la página 4 y sigue en la 5,
        con la «X» del código abajo: se perdía la razón de MUNDIAL."""
        reclamo = {"renglones": [{"codigo": "14165C", "descripcion": "REDUCCION ABIERTA",
                                  "texto": "1231 >> Los cargos por procedimientos", "causal": "1231"}]}  # fmt: skip
        bordes = [30.0, 64.0, 212.0, 237.0, 297.0, 357.0, 417.0]
        palabras = [
            (38, 100, "X"),
            (67, 100, "FRACTURA"),
            (420, 100, "Facturan"),
            (440, 100, "14165"),
        ]
        bot._leer_renglon(palabras, bordes, reclamo, 5)
        (r,) = reclamo["renglones"]
        assert r["codigo"] == "14165CX"
        assert r["texto"].endswith("Facturan 14165") and r["descripcion"].endswith("FRACTURA")

    def test_la_letra_fi_al_final_de_la_linea(self):
        assert bot._ligadura_partida("examenfí sico y lesiones") == "examen físico y lesiones"
        assert bot._ligadura_partida("Radiografía de pie") == "Radiografía de pie"

    @pytest.mark.parametrize(
        ("causal", "descripcion", "detalle", "es_servicio", "codigo"),
        [
            ("1115", "POTASIO", "No se reconocen, incluidos en estancia de uci", True, "FA0105"),
            ("1115", "INSUMOS MEDICOS", "elementos propios de sala, art.49", False, "FA0502"),
            ("2012", "CONSULTA DE URGENCIAS MEDICAS", "Se objeta MVC", True, "TA0201"),
            ("2012", "OBSERVACION", "mayor de 6 horas", True, "TA0101"),
            ("6062", "OTROS CONCEPTOS", "GLUCOMETRIA no pertinente", True, "CL0801"),
            ("6062", "INSUMOS MEDICOS", "equipo de bomba no pertinente", False, "CL0601"),
            ("1231", "REDUCCION ABIERTA", "Facturan 14165 y soportan 13273", True, "FA5801"),
        ],
    )  # fmt: skip
    def test_el_codigo_sigue_al_servicio_cuando_la_causal_habla_de_otro(
        self, causal, descripcion, detalle, es_servicio, codigo
    ):
        o = {"causal": causal, "descripcion": descripcion, "detalle": detalle}
        assert bot.codigo_de_glosa(o, es_servicio) == codigo

    def test_si_ningun_suministro_alcanza_no_se_escoge_el_mas_barato(self):
        lineas = _dgh([(F, "FMQ2048-1", "TAPABOCAS DESECHABLE", 1, 500),
                       (F, "FMO00527", "TORNILLO TIPO HERBERT", 1, 650700)])[F]  # fmt: skip
        o = {"descripcion": "LIGAMENTORRAFIA", "reclamado": 662100, "valor": 662100}
        elegido, por_que = bot._completar(o, "", lineas)
        assert elegido.codigo == "FMO00527" and "menos de lo objetado" in por_que

    def test_un_medicamento_con_codigo_que_no_tiene_forma_de_medicamento(self):
        """MG0038 LIDOCAINA o 150101 ENSURE: los trae el export con código de
        medicamento, aunque su código parezca de un procedimiento."""
        linea = cd.LineaDgh("150101", "ENSURE", "", "", "", "150101", "", 1, 5000)
        assert bot.es_suministro(linea)
        assert not bot.es_suministro(cd.LineaDgh("890602", "CUIDADO", "", "", "", None, "", 1, 1))

    def test_una_cirugia_sin_su_parte_va_con_su_soat_si_la_factura_la_tiene(self):
        lineas = _dgh([(F, "817204", "LIGAMENTORRAFIA O REINSERCION DE LIGAMENTOS VIA ABIERTA",
                        1, 662100)])[F]  # fmt: skip
        o = {"codigo_mundial": "14332", "descripcion": "LIGAMENTORRAFIA O REINSERCION LIGAMENTOS"}
        assert bot.codigo_soat(o, lineas)[0] == "14332"

    def test_una_factura_sin_suministros_igual_no_queda_vacia(self, tmp_path):
        lineas = [(F, "883909", "RESONANCIA MAGNETICA CON ANGIOGRAFIA", 1, 3139400)]
        _, _, filas, trazas = _armar(tmp_path, [_CATETER], lineas)
        assert filas[0]["SLNSERPRO"] == "883909" and trazas[0]["confianza"] == "BAJA"

    def test_dos_liquidaciones_distintas_de_la_misma_factura_paran_todo(self, tmp_path):
        una = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_FENITOINA]}])
        otra = _pdf(tmp_path, [{"factura": "HUS554066", "siniestro": "14-2026-9",
                                "renglones": [_TAC]}], "RELIQ.pdf")  # fmt: skip
        with pytest.raises(ValueError, match="dos liquidaciones distintas"):
            bot.leer_liquidaciones([una, otra])

    def test_el_item_despues_de_elementos_propios_de_sala(self):
        texto = (
            "1115 >> x >> Se objeta (n) (**elementos propios de sala de cirugía BAYONETA**), no."
        )
        assert bot.nombre_del_item({"texto": texto}) == "BAYONETA"
        texto = "6072 >> x >> Se objeta medicamento (**FENITOINA x 100 MG (EPAMIN) **), no."
        assert bot.nombre_del_item({"texto": texto}) == "FENITOINA x 100 MG (EPAMIN)"


# ─── Lo que pidió Yesid el 17-11-2026 (LIQ-20261111012689) ───────────────────
#
# «algunos servicios no tienen código de servicio entonces tener en cuenta por
# el valor con el archivo de servicios facturados para saber que servicio estan
# glosando». En la HUS568369 MUNDIAL objeta los insumos de la tomografía como
# «00010 INSUMOS MEDICOS» y «00000 MEDICAMENTO», con la observación de la
# tomografía: el ítem sólo lo dice el valor.

_TAC_ABDOMEN = ["6082 >> Los cargos por ayudas", "diagnosticas >> Se objeta tomografia",
                "de abdomen no pertinente, ni justificado."]  # fmt: skip
_LINEAS_TAC = [
    (F, "FMQ0535", "EQUIPO DE ADMINISTRACION VOLUMETRICA DE SOLUCIONES BURETROL", 1, 6900),
    (F, "224249-2", "IOBITRIDOL 300MG/50ML (XENETIX)", 2, 206000),
    (F, "FMQ1352", "SISTEMA PARA ADMINISTRACION DE MEDIOS DE CONTRASTE CT 9000", 2, 291600),
    (F, "FMQ0178-1", "JERINGA DESECHABLE 10 ML", 2, 2000),
    (F, "FMQ0112", "CATETER INTRAVENOSO 18", 1, 5800),
    (F, "879420", "TOMOGRAFIA COMPUTADA DE ABDOMEN Y PELVIS (ABDOMEN TOTAL)", 1, 1046700),
]


class TestPorElValor:
    def test_los_insumos_de_la_tomografia_van_por_el_valor(self, tmp_path):
        renglones = [
            ("00010", ["INSUMOS MEDICOS"], 1, 6900, 0, 6900, _TAC_ABDOMEN),
            ("00000", ["MEDICAMENTO"], 2, 206000, 0, 206000, _TAC_ABDOMEN),
            ("00010", ["INSUMOS MEDICOS"], 2, 291600, 0, 291600, _TAC_ABDOMEN),
        ]
        reclamos = bot.leer_liquidaciones([_pdf(tmp_path, [{"factura": "HUS554066",
                                                            "renglones": renglones}])])  # fmt: skip
        objeciones = bot.objeciones_de(reclamos)
        assert [o["nombre"] for o in objeciones] == ["", "", ""], "la tomografía no es el ítem"
        trazas: list[dict] = []
        avisos: list[str] = []
        filas = bot.construir_filas(objeciones, _FECHA, _dgh(_LINEAS_TAC), trazas, avisos)
        assert [f["SLNSERPRO"] for f in filas] == ["FMQ0535", "224249-2", "FMQ1352"]
        assert all(t["confianza"] == "ALTA" and not t["aviso"] for t in trazas)
        assert [f["CRDOBSERV"].split(":")[0] for f in filas] == [
            "CL0801 INSUMOS MEDICOS", "CL0801 MEDICAMENTO", "CL0801 INSUMOS MEDICOS",
        ], "la etiqueta es lo que escribe MUNDIAL, no la tomografía"  # fmt: skip
        assert any("3 renglón(es) se ubicaron por el valor" in a for a in avisos)

    def test_el_medicamento_que_nombra_despues_de_la_palabra_medicamento(self, tmp_path):
        """HUS570805: «Se objeta medicamento Iobitridol 300mg/50 ml ( 2 )». El
        ítem se perdía porque empezaba por «medicamento»."""
        iobitridol = ("00000", ["MEDICAMENTO"], 2, 206000, 0, 206000,
                      ["6072 >> Los cargos por medicamentos >>", "Se objeta medicamento Iobitridol",
                       "300mg/50 ml ( 2 ) , no pertinente."])  # fmt: skip
        _, objeciones, filas, trazas = _armar(tmp_path, [iobitridol], _LINEAS_TAC)
        assert objeciones[0]["nombre"] == "Iobitridol 300mg/50 ml ( 2 )"
        assert filas[0]["SLNSERPRO"] == "224249-2" and trazas[0]["confianza"] == "ALTA"
        assert filas[0]["CRDOBSERV"].startswith("CL0701 Iobitridol 300mg/50 ml ( 2 ):")

    def test_la_bureta_no_cae_en_la_jeringa_por_el_ml(self, tmp_path):
        """HUS570805: «IC2510 Bureta 150ml» no cruzó por el nombre (el DGH la
        llama BURETROL) y el bot la completó con la JERINGA DESECHABLE 10 ML,
        porque las dos dicen «ML». Lo dice el valor: $6.900, el BURETROL. Va a
        REVISAR, porque MUNDIAL sí le puso código y el nombre no cruzó."""
        bureta = ("IC2510", ["Bureta 150ml"], 1, 6900, 5074, 1826,
                  ["2063 >> Los cargos por materiales >>", "Se objeta MVC Buretrol ( 1) ,",
                   "se reconoce."])  # fmt: skip
        _, _, filas, trazas = _armar(tmp_path, [bureta], _LINEAS_TAC)
        assert filas[0]["SLNSERPRO"] == "FMQ0535"
        assert trazas[0]["confianza"] == "MEDIA"
        assert trazas[0]["aviso"].startswith("cruzó por el valor: MUNDIAL lo llama «Bureta 150ml»")

    def test_al_completar_el_ml_no_es_el_nombre(self):
        lineas = _dgh([(F, "FMQ0178-1", "JERINGA DESECHABLE 10 ML", 2, 9000),
                       (F, "FMQ1496", "GASA ESTERIL", 1, 6000)])[F]  # fmt: skip
        o = {"descripcion": "Bureta 150ml", "reclamado": 5000, "valor": 5000}
        elegido, por_que = bot._completar(o, "", lineas)
        assert elegido.codigo == "FMQ1496" and por_que == "ninguno se parece"

    def test_si_dos_insumos_valen_lo_mismo_decide_la_cantidad_y_va_a_revisar(self):
        lineas = _dgh([(F, "FMQ0001", "GASA ESTERIL", 1, 6000),
                       (F, "FMQ0002", "APOSITO TRANSPARENTE", 2, 6000)])[F]  # fmt: skip
        o = {"codigo_mundial": "00010", "descripcion": "INSUMOS MEDICOS", "nombre": "",
             "reclamado": 6000, "cantidad": 2}  # fmt: skip
        cruce, aviso = bot._por_el_valor(o, lineas)
        assert cruce.linea.codigo == "FMQ0002" and cruce.confianza == "MEDIA"
        assert "es el único con la cantidad 2" in cruce.motivos and aviso

    def test_si_nada_los_desempata_no_se_adivina(self, tmp_path):
        lineas = [(F, "FMQ0001", "GASA ESTERIL", 1, 6000),
                  (F, "FMQ0002", "APOSITO TRANSPARENTE", 1, 6000)]  # fmt: skip
        o = {"codigo_mundial": "00010", "descripcion": "INSUMOS MEDICOS", "nombre": "",
             "reclamado": 6000, "cantidad": 1}  # fmt: skip
        assert bot._por_el_valor(o, _dgh(lineas)[F]) is None
        insumo = ("00010", ["INSUMOS MEDICOS"], 1, 6000, 0, 6000, _TAC_ABDOMEN)
        _, _, filas, trazas = _armar(tmp_path, [insumo], lineas)
        assert filas[0]["SLNSERPRO"] in {"FMQ0001", "FMQ0002"}, "DGH-06: igual no queda vacío"
        assert trazas[0]["confianza"] != "ALTA" and trazas[0]["aviso"]

    def test_con_otra_cantidad_va_a_revisar(self):
        lineas = _dgh([(F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 42800)])[F]
        o = {"codigo_mundial": "00010", "descripcion": "INSUMOS MEDICOS", "nombre": "",
             "reclamado": 42800, "cantidad": 3}  # fmt: skip
        cruce, aviso = bot._por_el_valor(o, lineas)
        assert cruce.linea.codigo == "FMQ0158" and cruce.confianza == "MEDIA"
        assert (
            aviso
            == "cruzó por el valor, pero MUNDIAL dice 3 y el renglón del DGH trae 1; confirmar"
        )

    def test_si_el_nombre_contradice_el_valor_va_a_revisar(self):
        lineas = _dgh([(F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 42800)])[F]
        o = {"codigo_mundial": "00010", "descripcion": "INSUMOS MEDICOS",
             "nombre": "JERINGA 10 ML", "reclamado": 42800, "cantidad": 1}  # fmt: skip
        cruce, aviso = bot._por_el_valor(o, lineas)
        assert cruce.linea.codigo == "FMQ0158" and cruce.confianza == "MEDIA"
        assert aviso.startswith("cruzó por el valor: MUNDIAL lo llama «JERINGA 10 ML»")

    def test_lo_que_se_ubico_por_el_valor_cuenta_como_usado(self, tmp_path):
        """Al completar se prefiere el renglón menos usado: el que ya tomó un
        genérico por el valor cuenta."""
        lineas = [(F, "FMQ0001", "GASA ESTERIL", 1, 6000),
                  (F, "FMQ0002", "APOSITO TRANSPARENTE", 1, 7000)]  # fmt: skip
        gasa = ("00010", ["INSUMOS MEDICOS"], 1, 6000, 0, 6000, _TAC_ABDOMEN)
        raro = ("IC9999", ["Elemento raro"], 1, 5000, 0, 5000,
                ["6062 >> Los cargos por materiales >>", "Se objeta elemento raro."])  # fmt: skip
        _, _, filas, _ = _armar(tmp_path, [gasa, raro], lineas)
        assert [f["SLNSERPRO"] for f in filas] == ["FMQ0001", "FMQ0002"]

    def test_ningun_insumo_vale_eso_y_sigue_el_camino_de_siempre(self):
        lineas = _dgh(_LINEAS_TAC)[F]
        o = {"codigo_mundial": "00010", "descripcion": "INSUMOS MEDICOS", "nombre": "",
             "reclamado": 1234, "cantidad": 1}  # fmt: skip
        assert bot._por_el_valor(o, lineas) is None

    @pytest.mark.parametrize(
        ("texto", "codigo", "nombre"),
        [
            ("6082 >> x >> Se objeta tomografia de abdomen no pertinente, ni.", "00010", ""),
            ("6082 >> x >> Se objeta tomografia y cobros asociados no pertinente", "00000", ""),
            ("6082 >> x >> Se objeta tomografia de abdomen no pertinente, ni.", "21715", "tomografia de abdomen"),
            ("6062 >> x >> Se objeta sistema para administracion de medios ( 1 ) no pertinente", "00010",
             "sistema para administracion de medios ( 1 )"),
            ("1065 >> x >> SE OBJETA MATERIAL DE OSTEOSÍNTESIS, IPS FACTURA SIN", "00010", ""),
        ],
    )  # fmt: skip
    def test_el_item_de_un_codigo_generico(self, texto, codigo, nombre):
        assert bot.nombre_del_item({"texto": texto, "codigo": codigo}) == nombre


class TestLasCausalesDelLoteDel11_11:
    def test_las_tres_causales_nuevas(self):
        """2022, 2062 y 6232 no estaban en la tabla: esos renglones salían sin
        código de glosa y DGH rechazaba el archivo."""
        t = bot.CODIGO_DE_CAUSAL
        assert (t["2022"], t["2062"], t["6232"]) == ("TA0201", "TA0601", "CL2301")
        # Yesid, 17-11-2026: «dale con las tres como las propusiste».
        assert {"2022", "2062", "6232"} <= bot.CAUSALES_CONFIRMADAS
        assert not bot.CAUSALES_CONFIRMADAS & bot.CAUSALES_DUDOSAS

    @pytest.mark.parametrize(
        ("causal", "descripcion", "codigo"),
        [
            ("6232", "TOMOGRAFIA COMPUTARIZADA COLUMNA CERVICAL, DORSAL O LUMBAR", "CL0801"),
            ("6232", "CURACION DE HERIDA MAYOR", "CL2301"),
            ("2022", "CONSULTA DE URGENCIAS MEDICAS", "TA0201"),
        ],
    )
    def test_la_6232_en_una_tomografia_es_la_del_apoyo_diagnostico(
        self, causal, descripcion, codigo
    ):
        o = {"causal": causal, "descripcion": descripcion, "detalle": "no pertinente"}
        assert bot.codigo_de_glosa(o, True) == codigo

    def test_las_confirmadas_ya_no_van_a_revisar(self, tmp_path):
        """La 2062 era dudosa y la 6232 en el TAC pedía confirmar el CL0801:
        Yesid las confirmó el 17-11-2026."""
        jeringa = ("IC7300", ["Jeringa 5 ml ag.21 x 1.1 /2"], 3, 2100, 993, 1107,
                   ["2062 >> Los cargos por materiales estan", "incluidos en las estancia. >> Se objeta",
                    "MVC IC7300 Jeringa 5 ml, se reconoce."])  # fmt: skip
        tac = ("21708", _TAC[1], 1, 711500, 0, 711500,
               ["6232 >> Los cargos por procedimientos", "no son pertinentes. >> Se objeta",
                "Tomografia de columna."])  # fmt: skip
        lineas = [(F, "FMQ0177", "JERINGA DESECHABLES 5ML", 3, 2100), *_LINEAS]
        reclamos, objeciones, filas, trazas = _armar(tmp_path, [jeringa, tac], lineas)
        assert [(f["CRNCONOBJ"], f["SLNSERPRO"]) for f in filas] == [
            ("TA0601", "FMQ0177"), ("CL0801", "21708"),
        ]  # fmt: skip
        assert [t["aviso"] for t in trazas] == ["", ""]
        avisos = bot.avisos_del_lote(objeciones, reclamos, _dgh(lineas))
        assert not any("falta que Yesid la confirme" in a for a in avisos)

    def test_la_que_no_confirmo_sigue_yendo_a_revisar(self, tmp_path):
        """La 6062 sobre un laboratorio va con CL0801, pero eso no lo ha
        confirmado: sigue en REVISAR, y el lote lo dice."""
        gluco = ("00014", ["OTROS CONCEPTOS"], 1, 711500, 0, 711500,
                 ["6062 >> Los cargos por materiales", "no son pertinentes. >> Se objeta",
                  "TAC de columna no pertinente."])  # fmt: skip
        reclamos, objeciones, filas, trazas = _armar(tmp_path, [gluco])
        assert filas[0]["CRNCONOBJ"] == "CL0801" and filas[0]["SLNSERPRO"] == "879201"
        assert "MUNDIAL usa la causal 6062 en otro servicio" in trazas[0]["aviso"]
        avisos = bot.avisos_del_lote(objeciones, reclamos, _dgh(_LINEAS))
        assert any("causales 6062 salen de la tabla" in a for a in avisos)


# ─── El lote del 19-11-2026 (LIQ-20261119014286, revisado el 25-11) ─────────
#
# Trajo 4 reclamaciones. Dos son glosas nuevas (HUS575593 y HUS569913). Las
# otras dos (HUS556325 y HUS555686, $79.100 cada una, la consulta de
# cardiología) son RATIFICACIONES: «9991 >> El prestador … informa que la
# objeción o devolución no ha sido aceptada. >> SE RATIFICA OBJECION…». No
# traen «Valor objetado» sino «Valor Objetado Anterior» y «Actual», y el lector
# paraba todo. Yesid, 25-11-2026: las ratificadas «No, aparte»; las causales
# 3022 y 3033, «SO0201 y SO0301».

# En dos líneas, como en el PDF real: en una sola se monta sobre la cantidad.
_CONSULTA = ["CONSULTA AMBULATORIA DE", "MEDICINA ESPECIALIZADA"]
_RATIFICA = [
    "9991 >> El prestador de servicios de salud",
    "informa a la entidad que la objeción o",
    "devolución no ha sido aceptada. >> SE",
    "RATIFICA OBJECION CONSULTA SIN ORDEN.",
]


def _ratificada(factura="HUS556325", inicial=79100, actual=79100):
    return {
        "factura": factura,
        "siniestro": "14-2025-9",
        "ratificada": True,
        "renglones": [("39143", _CONSULTA, 1, 79100, inicial, actual, _RATIFICA)],
    }


def _sangre(causal, codigo, nombre, valor):
    return (codigo, [nombre], 1, valor, 0, valor,
            [f"{causal} >> Los cargos por honorarios no", f"tienen soporte. >> Se objeta {codigo}",
             "sin soporte."])  # fmt: skip


class TestElLoteDel19_11:
    def test_la_ratificacion_se_lee_con_su_objetado_actual(self, tmp_path):
        """Lo que sigue objetado es el «Actual», aunque MUNDIAL ya haya
        levantado una parte del «Inicial»."""
        pdf = _pdf(tmp_path, [_ratificada(inicial=79100, actual=50000)])
        (r,) = bot.leer_liquidacion(pdf)
        assert r["ratificada"] is True
        assert (r["t_objetado_anterior"], r["t_objetado_actual"]) == (79100, 50000)
        assert r["t_objetado"] == 50000 and bot.comprobar_reclamo(r) == []
        assert r["renglones"][0]["causal"] == "9991"

    def test_la_liquidacion_de_siempre_no_es_ratificada(self, tmp_path):
        (r,) = bot.leer_liquidacion(_pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_TAC]}]))
        assert "ratificada" not in r

    def test_la_ratificada_no_va_en_el_objeciones_y_el_lote_lo_dice(self, tmp_path):
        pdf = _pdf(
            tmp_path,
            [
                {"factura": "HUS554066", "renglones": [_TAC]},
                _ratificada("HUS556325"),
                _ratificada("HUS555686", actual=50000),
                _ratificada("HUS556325"),  # el mismo PDF subido dos veces
            ],
        )
        avisos: list[str] = []
        ratificadas: list[dict] = []
        reclamos = bot.leer_liquidaciones([pdf], avisos, ratificadas)
        assert [r["factura"] for r in reclamos] == ["HUS0000554066"]
        assert [r["factura"] for r in ratificadas] == ["HUS0000556325", "HUS0000555686"]
        (aviso,) = avisos
        assert "2 reclamación(es) del PDF son RATIFICACIONES" in aviso
        assert "HUS0000555686 ($50.000)" in aviso and "$129.100 en total" in aviso
        assert "No van en el OBJECIONES (Yesid, 25-11-2026)" in aviso

    def test_dos_ratificaciones_distintas_de_la_misma_factura_salen_las_dos(self, tmp_path):
        otra = {**_ratificada(actual=50000), "siniestro": "14-2025-8"}
        ratificadas: list[dict] = []
        bot.leer_liquidaciones([_pdf(tmp_path, [_ratificada(), otra])], [], ratificadas)
        assert [r["t_objetado"] for r in ratificadas] == [79100, 50000]

    def test_la_ratificada_queda_en_revisar_con_lo_que_sigue_objetado(self, tmp_path):
        ratificadas: list[dict] = []
        bot.leer_liquidaciones([_pdf(tmp_path, [_ratificada(actual=50000)])], [], ratificadas)
        (t,) = bot.trazas_de_ratificadas(ratificadas)
        assert (t["factura"], t["valor"], t["cod_entidad"]) == ("HUS0000556325", 50000, "39143")
        assert t["codigo_objecion"] == "" and t["cod_dgh"] == ""
        assert t["aviso"].startswith("RATIFICADA:")
        assert "objetado inicial $79.100, actual $50.000" in t["motivos"]
        assert "SE RATIFICA OBJECION" in t["observacion"]
        # Tiene todo lo que pide la hoja REVISAR.
        assert set(t) >= {
            "factura", "codigo_objecion", "valor", "cod_entidad", "desc_entidad",
            "unitario_entidad", "cod_dgh", "servicio_dgh", "unitario_dgh", "centro_costo",
            "confianza", "motivos", "puntaje", "aviso", "observacion",
        }  # fmt: skip

    def test_las_causales_3022_y_3033_van_con_la_cuenta_de_siempre(self, tmp_path):
        """Sin mirar el servicio: MUNDIAL las puso sobre la sangre."""
        t = bot.CODIGO_DE_CAUSAL
        assert (t["3022"], t["3033"]) == ("SO0201", "SO0301")
        assert {"3022", "3033"} <= bot.CAUSALES_CONFIRMADAS
        unidad = _sangre("3022", "30105", "UNIDAD DE SANGRE POBRE EN LEUCOCITOS", 591800)
        aplicacion = _sangre("3033", "30202", "APLICACION DE GLOBULOS ROJOS", 122300)
        lineas = [(F, "30105", "UNIDAD DE SANGRE POBRE EN LEUCOCITOS", 1, 591800),
                  (F, "30202", "APLICACION DE GLOBULOS ROJOS", 1, 122300), *_LINEAS]  # fmt: skip
        reclamos, objeciones, filas, trazas = _armar(tmp_path, [unidad, aplicacion], lineas)
        assert [(f["CRNCONOBJ"], f["SLNSERPRO"]) for f in filas] == [
            ("SO0201", "30105"), ("SO0301", "30202"),
        ]  # fmt: skip
        avisos = bot.avisos_del_lote(objeciones, reclamos, _dgh(lineas))
        assert not any("falta que Yesid la confirme" in a for a in avisos)

    def test_por_la_linea_de_comandos_la_ratificada_va_al_cruce(self, tmp_path):
        pdf = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_TAC]}, _ratificada()])
        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
        salida, cruce = tmp_path / "O.xlsx", tmp_path / "C.xlsx"
        assert bot.main(["--pdf", str(pdf), "--servicios-dgh", str(dgh), "--salida", str(salida),
                         "--reporte-cruce", str(cruce), "--fecha", "2026-11-25"]) == 0  # fmt: skip
        ws = openpyxl.load_workbook(str(salida)).active
        assert [r[2] for r in ws.iter_rows(min_row=2, values_only=True)] == ["HUS0000554066"]
        revisar = openpyxl.load_workbook(str(cruce))["REVISAR"]
        textos = [" ".join(str(c) for c in r if c) for r in revisar.iter_rows(values_only=True)]
        (fila,) = [x for x in textos if "HUS0000556325" in x]
        assert "RATIFICADA:" in fila

    def test_si_solo_trae_ratificadas_no_se_entrega_nada(self, tmp_path):
        pdf = _pdf(tmp_path, [_ratificada()])
        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
        salida = tmp_path / "O.xlsx"
        assert bot.main(["--pdf", str(pdf), "--servicios-dgh", str(dgh),
                         "--salida", str(salida)]) == 1  # fmt: skip
        assert not salida.exists()

    def test_en_la_pantalla(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        pdf = _pdf(tmp_path, [{"factura": "HUS554066", "renglones": [_TAC]}, _ratificada()])
        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS).read_bytes()
        r = svc.procesar([pdf.read_bytes()], dgh, fecha="2026-11-25")
        assert r.entidad_id == "mundial" and r.objeciones == 1 and r.valor_total == 711500
        assert r.reglas_ok, r.fallas_reglas
        (fila,) = [x for x in r.revisar if x["factura"] == "HUS0000556325"]
        assert fila["aviso"].startswith("RATIFICADA:") and fila["valor"] == 79100
        assert any("RATIFICACIONES" in a for a in r.avisos)

    def test_en_la_pantalla_si_solo_trae_ratificadas(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        pdf = _pdf(tmp_path, [_ratificada()]).read_bytes()
        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS).read_bytes()
        with pytest.raises(svc.ErrorObjeciones, match="solo trae ratificaciones"):
            svc.procesar([pdf], dgh, fecha="2026-11-25")


# ─── El lote del 26-11 (LIQ-20261126015969): ocho causales nuevas ───────────
#
# Yesid, 01-12-2026, con preguntas con opciones: la 3012 «SO0101 en todos», la
# 9421 «CL0801», la 1121 «CO0601» y las cinco de la cuenta de siempre «Sí, así».
# Los textos son los de la causal de MUNDIAL, sin datos de ningún paciente.

_TEXTO_3012 = (
    "Revisada la documentación aportada, se evidencia inconsistencia y/o insuficiencia en la "
    "descripción de los hechos que dieron origen al evento de tránsito."
)
_TEXTO_9421 = (
    "No se reconoce servicio LABORATORIO CLINICO AMBITO HOSPITALARIO no habilitado por la "
    "institución, según consulta en el registro especial de prestadores"
)
_TEXTO_1121 = "El valor de la factura excede tope de gastos médicos de la póliza"


class TestLasCausalesDelLoteDel26_11:
    def test_la_tabla(self):
        t = bot.CODIGO_DE_CAUSAL
        assert {c: t[c] for c in ("1026", "1051", "2033", "2064", "3412", "3012", "9421", "1121")} == {
            "1026": "FA0206", "1051": "FA0501", "2033": "TA0301", "2064": "TA0601",
            "3412": "SO4101", "3012": "SO0101", "9421": "CL0801", "1121": "CO0601",
        }  # fmt: skip
        assert {"1026", "1051", "2033", "2064", "3412", "3012", "9421", "1121"} <= (
            bot.CAUSALES_CONFIRMADAS
        )
        assert not bot.CAUSALES_CONFIRMADAS & bot.CAUSALES_DUDOSAS

    @pytest.mark.parametrize(
        ("causal", "descripcion", "detalle", "es_servicio", "codigo"),
        [
            # 3012: en todos, sin mirar el servicio.
            ("3012", "SUTURA DE FASCIA Y/O MUSCULO (CX) GRUPO 5", _TEXTO_3012, True, "SO0101"),
            ("3012", "MEDICAMENTO", _TEXTO_3012, False, "SO0101"),
            ("3012", "SALA ESPECIAL UCINTERMEDIO", _TEXTO_3012, True, "SO0101"),
            # 9421: el laboratorio clínico no habilitado.
            ("9421", "CALCIO COLORIMETRICO", _TEXTO_9421, True, "CL0801"),
            ("9421", "POTASIO", _TEXTO_9421.lower(), True, "CL0801"),
            # 1121: la osteosíntesis que pasa del tope de la póliza.
            ("1121", "MATERIALES DE OSTEOSINTESIS", _TEXTO_1121, False, "CO0601"),
            ("2064", "MATERIALES DE OSTEOSINTESIS", "mayor valor cobrado", False, "TA0601"),
            ("3412", "MATERIALES DE OSTEOSINTESIS", "no soportado en la descripción quirúrgica",
             False, "SO4101"),
            ("1026", "INTERCONSULTA MEDICA ESPECIALIZADA", "derivó en procedimiento", True,
             "FA0206"),
            ("1051", "DERECHOS DE SALA PARA SUTURAS", "ya reconocida", True, "FA0501"),
            ("2033", "SUTURA HERIDAS MULTIPLES CARA (CX) GRUPO 8", "MVC en honorarios", True,
             "TA0301"),
        ],
    )  # fmt: skip
    def test_cada_una_con_su_codigo(self, causal, descripcion, detalle, es_servicio, codigo):
        o = {"causal": causal, "descripcion": descripcion, "detalle": detalle}
        assert bot.codigo_de_glosa(o, es_servicio) == codigo

    @pytest.mark.parametrize(
        ("causal", "descripcion", "detalle", "es_servicio"),
        [
            # Se decidieron sobre un servicio: en otro, no se adivina.
            ("9421", "CONSULTA DE URGENCIAS", "No se reconoce servicio de URGENCIAS no habilitado",
             True),
            ("1121", "OSTEOSINTESIS DE ACETABULO (CX) GRUPO 12", _TEXTO_1121, True),
        ],
    )  # fmt: skip
    def test_en_otro_servicio_no_se_adivina(self, causal, descripcion, detalle, es_servicio):
        o = {"causal": causal, "descripcion": descripcion, "detalle": detalle}
        assert bot.codigo_de_glosa(o, es_servicio) == ""

    def test_de_punta_a_punta_ya_no_va_a_revisar_por_el_codigo(self, tmp_path):
        renglon = ("19177", ["CALCIO COLORIMETRICO"], 1, 32500, 0, 32500,
                   ["9421 >> Servicio no habilitado para la prestación en la institución",
                    ">> " + _TEXTO_9421])  # fmt: skip
        _, objeciones, filas, trazas = _armar(tmp_path, [renglon])
        assert filas[0]["CRNCONOBJ"] == "CL0801"
        assert "9421" not in (trazas[0]["aviso"] or "")
        avisos = bot.avisos_del_lote(objeciones, [], {})
        assert not any("sin código de glosa" in a for a in avisos)

    def test_en_otro_servicio_lo_dicen_el_renglon_y_el_lote(self, tmp_path):
        """La 9421 está en la tabla: el aviso no puede decir que no está."""
        consulta = ("39145", ["CONSULTA DE URGENCIAS"], 1, 90100, 0, 90100,
                    ["9421 >> Servicio no habilitado para la prestación en la institución",
                     ">> No se reconoce servicio de URGENCIAS no habilitado"])  # fmt: skip
        reclamos = bot.leer_liquidaciones(
            [_pdf(tmp_path, [{"factura": F[:3] + F[7:], "renglones": [consulta]}])]
        )
        objeciones = bot.objeciones_de(reclamos)
        trazas: list[dict] = []
        avisos: list[str] = []
        filas = bot.construir_filas(objeciones, _FECHA, _dgh(_LINEAS), trazas, avisos)
        assert not filas[0]["CRNCONOBJ"]
        assert "no está en la tabla" not in trazas[0]["aviso"]
        assert "decidió la causal 9421 para el laboratorio clínico" in trazas[0]["aviso"]
        assert any("1 renglón(es) de la causal 9421 salen sin código" in a for a in avisos)


# ─── Lo que DGH rechazó en el lote del 26-11 (ERRORES_1.xlsx, 02-12-2026) ───
#
# «la cuenta por cobrar no tiene asociado el servicio» en 4 renglones que había
# completado el bot. Yesid, 02-12-2026: «dale, arregla los 4 defectos del bot».
# Las líneas son las del export de esas facturas, sin datos de ningún paciente.

_SOPORTES = ["3012 >> Los cargos reclamados presentan ausencia total o parcial >>",
             "Revisada la documentación aportada, se evidencia inconsistencia."]  # fmt: skip
_GLUCOMETRIA = (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 5800)


class TestLoQueRechazoDgh02_12:
    def test_el_oxigeno_es_un_medicamento(self, tmp_path):
        """HUS0000554611: el OXIGENO de $28.800 se completó con una placa
        bipolar, porque el V03AN01 no trae código de medicamento en el export y
        el bot lo tomaba por un procedimiento."""
        oxigeno = ("00032", ["OXIGENO"], 1, 28800, 0, 28800,
                   ["6072 >> Los cargos por medicamentos >>", "Se objeta oxigeno no pertinente."])  # fmt: skip
        lineas = [
            (F, "FMQ0924", "PLACA BIPOLARES ADULTO CON CABLE REF E7507- 9165", 1, 34600),
            (F, "V03AN01", "OXIGENO MEDICINAL", 1440, 28800),
            (F, "20097693-5", "FENITOINA SODICA X 100 MG CAPSULA", 3, 2400),
        ]
        assert bot.es_suministro(
            cd.LineaDgh("V03AN01", "OXIGENO MEDICINAL", "", "", "", "", "", 1, 1)
        )
        _, _, filas, trazas = _armar(tmp_path, [oxigeno], lineas)
        assert filas[0]["SLNSERPRO"] == "V03AN01"
        assert "completó" not in (trazas[0]["aviso"] or "")

    def test_la_sigla_con_puntos_no_se_parte_en_letras(self, tmp_path):
        """HUS0000554611: «Electrodos p/e.c.g» se partía en P, E, C, G, y la «E»
        señalaba la BUPIVACAINA «C/ E» como la única con esas palabras. Es el
        ELECTRODO ECG: 5 unidades, $4.000."""
        electrodos = ("IC5122", ["Electrodos p/e.c.g unidad"], 5, 4000, 0, 4000,
                      ["1115 >> Los cargos por insumos incluidos en derechos de sala >>",
                       "Se objetan insumos utilizados en cirugía."])  # fmt: skip
        # Como en la factura real, varias líneas valen $4.000: el valor solo no
        # decide, y mandaban las «palabras propias».
        lineas = [
            (F, "2B10250610001100", "BUPIVACAINA C/ E AMP X AL 0.5% /10 ML", 2, 61200),
            (F, "29523-4", "SOLUCION SALINA NORMAL BOLSA X 250 ML", 1, 4000),
            (F, "FMQ0952", "ELECTRODO ECG ADULTO REF 302A", 5, 4000),
            (F, "FMQ0178-5", "JERINGA DESECHABLE 10 ML", 4, 4000),
            (F, "29523-4", "SOLUCION SALINA NORMAL BOLSA X 250 ML", 1, 4000),
            (F, "FMQ0178-2", "JERINGA DESECHABLE 10 ML", 4, 4000),
            (F, "FMQ0924", "PLACA BIPOLARES ADULTO CON CABLE REF E7507- 9165", 1, 34600),
        ]
        _, _, filas, trazas = _armar(tmp_path, [electrodos], lineas)
        assert filas[0]["SLNSERPRO"] == "FMQ0952"
        assert trazas[0]["confianza"] in ("ALTA", "MEDIA")
        assert filas[0]["CRDOBSERV"].split(":")[0].endswith("Electrodos p/e.c.g unidad")

    def test_otros_conceptos_no_cruza_por_la_palabra_otros(self, tmp_path):
        """HUS0000584292: «00014 OTROS CONCEPTOS» de $5.800 se completó con la
        CREATININA «… U OTROS FLUIDOS» por la palabra «OTROS». Es una
        glucometría de $5.800, aunque un «MED» valga lo mismo: MUNDIAL tiene
        otros genéricos para los medicamentos y los insumos."""
        otros = ("00014", ["OTROS CONCEPTOS"], 1, 5800, 0, 5800, _SOPORTES)
        lineas = [
            (F, "903895", "CREATININA EN SUERO U OTROS FLUIDOS", 1, 21900),
            (F, "MED", "MEDICAMENTO ANULAR", 1, 5800),
            _GLUCOMETRIA,
            _GLUCOMETRIA,
        ]
        _, _, filas, trazas = _armar(tmp_path, [otros], lineas)
        assert filas[0]["SLNSERPRO"] == "903883", "la glucometría va con su CUPS"
        assert trazas[0]["confianza"] == "ALTA"

    def test_la_glucosa_de_glucometro_va_con_el_cups(self, tmp_path):
        """HUS0000576100: MUNDIAL llama «19490 GLUCOSA» a 3 glucometrías de
        $4.700. DGH rechazó el SOAT 19490 y aceptó el 903883 en otra factura del
        mismo lote: la glucometría no tiene SOAT (se cobra por el Art. 87)."""
        glucosa = ("19490", ["GLUCOSA (EN SUERO, LCR, OTROS FLUIDOS)"], 3, 14100, 0, 14100,
                   _SOPORTES)  # fmt: skip
        lineas = [
            (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700),
            (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700),
            (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700),
            (F, "902210", "HEMOGRAMA IV (HEMOGLOBINA HEMATOCRITO RECUENTO)", 1, 37900),
        ]
        reclamos, objeciones, filas, trazas = _armar(tmp_path, [glucosa], lineas)
        assert filas[0]["SLNSERPRO"] == "903883"
        assert "glucometría" in trazas[0]["motivos"]
        servicios = _dgh(lineas)
        revision = [{"factura": f["CRNCXC"], "slnserpro": f["SLNSERPRO"], "ctncencos": None,
                     "crotipobj": f["CROTIPOBJ"], "codigo_glosa": f["CRNCONOBJ"],
                     "valor": f["CROVALOBJ"]} for f in filas]  # fmt: skip
        assert cd.verificar_reglas(revision, bot.lineas_para_verificar(reclamos, servicios)) == []

    def test_la_glucosa_de_laboratorio_sigue_con_el_soat(self, tmp_path):
        """Si la factura tiene la glucosa de laboratorio (903841), la 19490 es
        ésa: sigue con el SOAT, como los otros 96 que DGH aceptó."""
        glucosa = ("19490", ["GLUCOSA (EN SUERO, LCR, OTROS FLUIDOS)"], 1, 9000, 0, 9000,
                   _SOPORTES)  # fmt: skip
        lineas = [
            (F, "903841", "GLUCOSA EN SUERO U OTRO FLUIDO DIFERENTE A ORINA", 1, 9000),
            (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700),
        ]
        _, _, filas, _ = _armar(tmp_path, [glucosa], lineas)
        assert filas[0]["SLNSERPRO"] == "19490"

    def test_la_glucometria_no_se_mide_como_un_soat(self, tmp_path):
        """Una «19490 GLUCOSA» y un «OTROS CONCEPTOS» en la misma factura caen
        los dos en la glucometría: el tope es el del export ($23.200), no lo que
        MUNDIAL dice que se cobró por la 19490 ($14.100)."""
        renglones = [
            ("19490", ["GLUCOSA (EN SUERO, LCR, OTROS FLUIDOS)"], 3, 14100, 0, 14100, _SOPORTES),
            ("00014", ["OTROS CONCEPTOS"], 1, 4700, 0, 4700, _SOPORTES),
        ]  # fmt: skip
        lineas = [(F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700)] * 4 + [
            (F, "903895", "CREATININA EN SUERO U OTROS FLUIDOS", 1, 21900)
        ]
        reclamos, _, filas, _ = _armar(tmp_path, renglones, lineas)
        assert [f["SLNSERPRO"] for f in filas] == ["903883", "903883"]
        servicios = _dgh(lineas)
        assert bot.topes_del_lote(filas, reclamos, servicios) == []
        revision = [{"factura": f["CRNCXC"], "slnserpro": f["SLNSERPRO"], "ctncencos": None,
                     "crotipobj": f["CROTIPOBJ"], "codigo_glosa": f["CRNCONOBJ"],
                     "valor": f["CROVALOBJ"]} for f in filas]  # fmt: skip
        para_verificar = bot.lineas_para_verificar(reclamos, servicios)
        assert cd.verificar_reglas(revision, para_verificar) == []
        assert cd.avisos_de_valor(revision, para_verificar) == []


# ─── El tope de cada variante (Yesid, 02-12-2026: «arregla lo del catéter
# FMQ0112 en el bot») ───────────────────────────────────────────────────────

_CATETERES = [
    (F, "FMQ0112", "CATETER INTRAVENOSO 18", 2, 11600),
    (F, "FMQ0114", "CATETER INTRAVENOSO 22", 1, 5800),
    (F, "FMQ0114", "CATETER INTRAVENOSO 22", 2, 11600),
    (F, "FMQ0113", "CATETER INTRAVENOSO 20", 2, 11600),
    (F, "FMQ0114", "CATETER INTRAVENOSO 22", 1, 5800),
    (F, "FMQ0114", "CATETER INTRAVENOSO 22", 2, 11600),
    (F, "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800),
    (F, "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800),
    (F, "FMQ0114", "CATETER INTRAVENOSO 22", 2, 11600),
]
_NO_PERTINENTE = ["6062 >> Los cargos por materiales >>", "Se objeta insumo no pertinente."]


def _cateter(cantidad: int, valor: int):
    return ("IC2920", ["Cateter insyte 18,20,22 unidad"], cantidad, valor, 0, valor, _NO_PERTINENTE)


class TestElTopeDeCadaVariante:
    def test_el_segundo_cateter_no_pasa_lo_cobrado_del_fmq0112(self, tmp_path):
        """HUS0000554611 (lote del 26-11): los dos catéteres de $11.600 iban al
        FMQ0112, que se cobró una sola vez ($11.600). DGH lo rechaza por tope.
        El segundo va a otro calibre del mismo precio que tenga cupo, y entre
        ésos, al que ya usan los demás catéteres del lote."""
        renglones = [_cateter(1, 5800)] * 5 + [_cateter(2, 11600), _cateter(1, 4361),
                                               _cateter(2, 11600)]  # fmt: skip
        reclamos, _, filas, trazas = _armar(tmp_path, renglones, _CATETERES)
        codigos = [f["SLNSERPRO"] for f in filas]
        assert codigos[5] == "FMQ0112"
        assert codigos[7] == "FMQ0114", "el FMQ0112 ya no tiene cupo"
        assert "no tenía cupo" in trazas[7]["motivos"]
        servicios = _dgh(_CATETERES)
        revision = [{"factura": f["CRNCXC"], "slnserpro": f["SLNSERPRO"], "ctncencos": None,
                     "crotipobj": f["CROTIPOBJ"], "codigo_glosa": f["CRNCONOBJ"],
                     "valor": f["CROVALOBJ"]} for f in filas]  # fmt: skip
        assert cd.avisos_de_valor(revision, bot.lineas_para_verificar(reclamos, servicios)) == []

    def test_sin_otra_variante_con_cupo_se_queda_y_lo_avisa_el_lote(self, tmp_path):
        """Si ningún otro calibre del mismo precio tiene cupo, no se inventa:
        se queda el que cruzó, y el aviso del lote dice que pasa el tope."""
        lineas = [(F, "FMQ0112", "CATETER INTRAVENOSO 18", 2, 11600)]
        renglones = [_cateter(2, 11600), _cateter(2, 11600)]
        reclamos, _, filas, _ = _armar(tmp_path, renglones, lineas)
        assert [f["SLNSERPRO"] for f in filas] == ["FMQ0112", "FMQ0112"]
        revision = [{"factura": f["CRNCXC"], "slnserpro": f["SLNSERPRO"], "ctncencos": None,
                     "crotipobj": f["CROTIPOBJ"], "codigo_glosa": f["CRNCONOBJ"],
                     "valor": f["CROVALOBJ"]} for f in filas]  # fmt: skip
        servicios = _dgh(lineas)
        assert cd.avisos_de_valor(revision, bot.lineas_para_verificar(reclamos, servicios))

    def test_otro_producto_del_mismo_precio_no_es_variante(self, tmp_path):
        """La JERINGA vale lo mismo por unidad que el catéter ($5.800), pero no
        comparte el nombre: no es otro calibre. Solo cuenta la variante que
        comparte el nombre y vale lo mismo por unidad."""
        lineas = [
            (F, "FMQ0112", "CATETER INTRAVENOSO 18", 2, 11600),
            (F, "FMQ0177", "JERINGA DESECHABLES 5ML", 2, 11600),
        ]
        renglones = [_cateter(2, 11600), _cateter(2, 11600)]
        _, _, filas, _ = _armar(tmp_path, renglones, lineas)
        assert filas[1]["SLNSERPRO"] != "FMQ0177"


class TestElAvisoDelSoat:
    def test_ya_no_dice_que_es_el_primer_cargue(self, tmp_path):
        """Yesid, 02-12-2026: «arregla el aviso de primer cargue de MUNDIAL».
        DGH aceptó el SOAT en 96 renglones del cargue del 26-11 (ERRORES_1.xlsx):
        el aviso lo dice, y dice que el verificador los marca en ROJO."""
        reclamos, objeciones, _, _ = _armar(tmp_path, [_TAC])
        avisos = bot.avisos_del_lote(objeciones, reclamos, _dgh(_LINEAS))
        soat = [a for a in avisos if "código SOAT que nombra MUNDIAL" in a]
        assert len(soat) == 1
        assert "primer cargue de MUNDIAL: si DGH" not in soat[0]
        assert "DGH lo aceptó así" in soat[0]
        assert "ROJO" in soat[0]
