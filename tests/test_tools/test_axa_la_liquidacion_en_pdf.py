"""AXA COLPATRIA: la liquidación de reclamación SOAT en PDF (25-11-2026).

Yesid subió `Liquidacion_23191148.pdf` al botón «Objeciones DGH» y no lo tomó:
el bot de AXA sólo leía el Excel de la hoja GLOSA, y la pantalla tomaba todo
PDF que no fuera de MUNDIAL ni de POSITIVA como de EMSSANAR. El PDF trae una
tabla con TODOS los servicios de la cuenta (Cant., Código SOAT, Procedimiento,
Observaciones, Cobrado, Objetado, Liquidado, Aceptado) y, debajo, los totales
y el DETALLE de los materiales de osteosíntesis.

Lo que se prueba, con liquidaciones armadas a propósito (ningún dato del
paciente ni de la factura real):
- que la pantalla reconozca el PDF de AXA, y que siga sin quitarle los suyos a
  MUNDIAL, POSITIVA y EMSSANAR;
- que se lean los renglones por la cuadrícula, con los textos de varias
  líneas, y sólo entren los objetados;
- que el bot se pare si los renglones no suman al peso los totales del PDF;
- que el código de glosa salga del texto de AXA, sin causal de trabajo: lo que
  «hace parte integral de la cirugía mayor» (FA5802), el RX y el TAC no
  pertinentes (CL0801), y las dos que aprobó Yesid el 25-11-2026: la
  interconsulta que derivó en procedimiento (FA0206) y el MVC de la consulta
  (TA0201);
- que un ítem objetado del DETALLE vaya con el código del hospital que trae;
- y el lote de punta a punta, por la pantalla y por la consola.
"""

from __future__ import annotations

import datetime as dt
import io
import sys
import textwrap
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_axa as bot  # noqa: E402

pymupdf = pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

FACTURA = "HUS999901"
CXC = "HUS0000999901"
RECLAMACION = "90000001"

# Las rayas de la cuadrícula, donde las pone AXA (x de cada borde).
_BORDES = (34.7, 65.3, 102.9, 217.0, 390.2, 433.7, 479.8, 530.1, 577.3)
_BORDES_DETALLE = (34.7, 83.9, 129.3, 247.1, 320.7, 367.1, 416.2, 469.7, 520.1, 577.3)
_ENCABEZADO = ("Cant.", "Código", "Procedimiento", "Observaciones", "Cobrado", "Objetado",
               "Liquidado", "Aceptado")  # fmt: skip
_ENCABEZADO_DETALLE = ("Cantidad", "Código", "Descripción", "Observaciones", "Cobrado",
                       "Objetado", "Liquidado", "Aceptado", "Referencia")  # fmt: skip

# Textos armados con las frases de AXA que importan, sin los hallazgos
# clínicos de ningún paciente.
LIGAMENTORRAFIA = (
    "SE OBJETA LIGAMENTORRAFIA HACE PARTE INTEGRAL DE LA CIRUGÍA MAYOR SIN SOPORTES ANEXOS QUE "
    "LO JUSTIFIQUEN SUJETO AUDITORIA MÉDICA."
)
SUTURA = "SE OBJETA CÓD 15211 HACE PARTE INTEGRAL DE PROCEDIMIMIENTO MAYOR FACTURADO."
RX = (
    "SE OBJETAN RX DE COMPARATIVAS YA QUE NO SON PERTINENTES, NO OFRECEN INFORMACIÓN "
    "ADICIONAL A LOS RX CONVENCIONALES CON RESULTADOS."
)
TAC_CRANEO = (
    "SE OBJETA (TAC CRANEO), TODA VEZ QUE SE EVIDENCIA EN EL EXAMEN FISICO QUE NO SE "
    "REQUERIA, SUJETO AUDITORIA MÉDICA."
)
TAC_SENOS = (
    "SE OBJETA TAC DE SENOS PARANASALES 3D, SIN EVIDENCIA RADIOLÓGICA PREVIA QUE JUSTIFIQUE "
    "ESTUDIOS COMPLEMENTARIOS. NO SE CUMPLEN CRITERIOS DE COSTO EFICIENCIA Y RACIONALIDAD."
)
INTERCONSULTA = (
    "NO SE RECONOCE CÓDIGO (39140) TODA VEZ QUE SE TRATÓ DE UNA INTERCONSULTA, QUE DERIVÓ EN "
    "PROCEDIMIENTO SUJETO AUDITORIA MÉDICA."
)


def _plata(v: int) -> str:
    return f"{v:,}".replace(",", ".")


def _renglon(cant, codigo, desc, obs, cobrado, objetado, liquidado, aceptado=0):
    """Las celdas de un renglón de la tabla, cada una con sus líneas."""
    return [
        [str(cant)] if cant != "" else [],
        [str(codigo)] if codigo else [],
        textwrap.wrap(desc, 20),
        textwrap.wrap(obs, 32),
        *([_plata(v)] if v is not None else [] for v in (cobrado, objetado, liquidado, aceptado)),
    ]


def _tabla(p, y: float, bordes, encabezado, renglones, abierta: bool = False) -> float:
    """Dibuja la tabla con su cuadrícula; devuelve dónde termina. `abierta`: el
    último renglón sigue en la otra página y no lleva la raya de abajo, como en
    la `Liquidacion_23274873.pdf` (28-11-2026)."""
    for celdas in [[[h] for h in encabezado], *renglones]:
        alto = 6 + 9 * max(1, *(len(c) for c in celdas))
        p.draw_line((bordes[0], y), (bordes[-1], y), width=0.5)
        for x in bordes:
            p.draw_line((x, y), (x, y + alto), width=0.5)
        for k, celda in enumerate(celdas):
            for i, texto in enumerate(celda):
                p.insert_text((bordes[k] + 3, y + 10 + 9 * i), texto, fontsize=7)
        y += alto
    if not abierta:
        p.draw_line((bordes[0], y), (bordes[-1], y), width=0.5)
    return y


def _liquidacion(
    tmp_path: Path,
    paginas: list[list[list]],
    totales: dict[str, int] | None = None,
    detalle: list[list] | None = None,
    nombre: str = "Liquidacion_90000001.pdf",
    reclamacion: str = RECLAMACION,
    factura: str = FACTURA,
    abiertas: tuple[int, ...] = (),
) -> Path:
    """Una liquidación de AXA como la del 25-11-2026, con datos inventados.

    Si no se dan los totales, son la suma de los renglones (lo que trae AXA)."""
    if totales is None:
        totales = {c: 0 for c in ("Cobrado", "Objetado", "Liquidado", "Aceptado")}
        for pagina in paginas:
            for celdas in pagina:
                for campo, celda in zip(totales, celdas[4:]):
                    totales[campo] += int(celda[0].replace(".", "")) if celda else 0
    doc = pymupdf.open()
    for n, renglones in enumerate(paginas, start=1):
        p = doc.new_page(width=612, height=792)
        y = 20.0
        if n == 1:
            p.insert_text((150, 40), "LIQUIDACIÓN DE RECLAMACIÓN SOAT AXA", fontsize=11)
            p.insert_text((200, 55), "COLPATRIA SEGUROS S.A", fontsize=11)
            p.insert_text(
                (40, 90),
                f"No. Reclamación {reclamacion} Siniestro PRUEBA 1 SISE No. Factura {factura}",
                fontsize=7,
            )
            p.insert_text((40, 110), "Amparo Gastos médicos Fecha Siniestro 2026-10-01", fontsize=7)
            p.insert_text((40, 130), "Fecha Liquidación 2026-11-20 Póliza PRUEBA", fontsize=7)
            p.insert_text(
                (40, 150), "ID Accidentado 1 Nombre Accidentado PERSONA DE PRUEBA", fontsize=7
            )
            y = 245.0
        y = _tabla(p, y, _BORDES, _ENCABEZADO, renglones, abierta=n in abiertas)
        if n == len(paginas):
            for i, (campo, valor) in enumerate(totales.items()):
                p.insert_text((392, y + 20 + 19 * i), campo, fontsize=8)
                p.insert_text((480, y + 20 + 19 * i), _plata(valor), fontsize=8)
            y += 110
            if detalle:
                p.insert_text((290, y), "DETALLE", fontsize=8)
                _tabla(p, y + 10, _BORDES_DETALLE, _ENCABEZADO_DETALLE, detalle)
        p.insert_text(
            (40, 780), f"Reclamación: {reclamacion} Página {n} de {len(paginas)}", fontsize=7
        )
    ruta = tmp_path / nombre
    doc.save(str(ruta))
    return ruta


def _detalle(cant, codigo, desc, obs, cobrado, objetado, liquidado, ref="MAOS"):
    return [
        [str(cant)],
        [codigo],
        textwrap.wrap(desc, 20),
        [obs],
        *([_plata(v)] for v in (cobrado, objetado, liquidado, 0)),
        [ref],
    ]


def _lote(tmp_path: Path, **kw) -> Path:
    """El lote de prueba: dos páginas, un renglón que sigue en la segunda, lo
    objetado entre lo pagado y un ítem objetado en el DETALLE."""
    pagina1 = [
        _renglon(1, 14332, "LIGAMENTORRAFIA O REINSERCIÓN LIGAMENTOS (UNA A DOS)", LIGAMENTORRAFIA,
                 358600, 358600, 0),
        _renglon(3, 38134, "HABITACIÓN DE CUATRO Ó MAS CAMAS", "", 1130700, 0, 1130700),
        _renglon(1, 21106, "COMPARATIVAS DE LAS REGIONES ANTERIORES- AL VALOR DE LA REGIÓN AGREGAR:",
                 RX, 45200, 45200, 0),
        _renglon(1, 21701, "CRÁNEO SIMPLE", TAC_CRANEO, 764000, 764000, 0),
    ]  # fmt: skip
    pagina2 = [
        # Lo que sobró del texto del TAC, en la página de abajo.
        _renglon("", "", "", "SEGÚN LA HISTORIA CLÍNICA.", None, None, None, None),
        _renglon(2, 39140, "INTERCONSULTA MÉDICA ESPECIALIZADA", INTERCONSULTA, 174800, 87400,
                 87400),
        _renglon(1, 39145, "CONSULTA DE URGENCIAS", "MVC", 90100, 100, 90000),
        _renglon(3, 777100, "MATERIAL DE OSTEOSINTESIS", "VISUALIZAR DETALLE LIQUIDACION MAOS",
                 1128100, 100000, 1028100),
        _renglon(2, 39108, "SERVICIOS PROFESIONALES DEL ANESTESIÓLOGO GRUPO 10", LIGAMENTORRAFIA,
                 617600, 308800, 308800),
    ]  # fmt: skip
    detalle = [
        _detalle(2, "FMO00515", "TORNILLO BLOQUEO TI 1.5 MM", "MVC", 793200, 100000, 693200),
        _detalle(1, "FMO0516", "TORNILLO BLOQUEO TI 2.3 MM", "NA", 334900, 0, 334900),
    ]
    return _liquidacion(tmp_path, [pagina1, pagina2], detalle=detalle, **kw)


# El DGH de la factura de prueba: (código, descripción, cantidad, valor, CUPS).
_DGH = [
    ("817204", "LIGAMENTORRAFIA O REINSERCION DE LIGAMENTOS VIA ABIERTA", 1, 662100, "817204"),
    ("10A004", "INTERNACION COMPLEJIDAD ALTA CUATRO O MAS CAMAS", 3, 1130700, ""),
    ("873412", "RADIOGRAFIA DE CADERA COMPARATIVA", 1, 45200, "873412"),
    ("879111", "TOMOGRAFIA COMPUTADA DE CRANEO SIMPLE", 1, 764000, "879111"),
    ("890426", "INTERCONSULTA POR ESPECIALISTA EN ANESTESIOLOGIA", 1, 87400, "890426"),
    ("890476", "INTERCONSULTA POR ESPECIALISTA EN OFTALMOLOGIA", 1, 87400, "890476"),
    ("890793", "CONSULTA DE URGENCIAS, POR ESPECIALISTA EN URGENCIAS", 1, 90100, "890793"),
    ("FMO00515", "TORNILLO BLOQUEO TI 1.5 MM DIFERENTES LONGITUDES", 2, 793200, ""),
    ("FMO00516", "TORNILLO BLOQUEO TI 2.3 MM DIFERENTES LONGITUDES", 1, 334900, ""),
]


def _servicios() -> dict[str, list]:
    return {
        CXC: [
            cd.LineaDgh(
                codigo=c,
                descripcion=d,
                desc_cups="",
                nombre_med="",
                cups=cups,
                cod_med="",
                centro="",
                cant=n,
                valor=v,
            )  # fmt: skip
            for c, d, n, v, cups in _DGH
        ]
    }


def _export_dgh() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DGDATATABLE"
    ws.append(["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS", "DESCRIPCION CUPS",
               "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    for c, d, n, v, cups in _DGH:
        ws.append([c, d, cups or c, "", "", CXC, n, v, 4309100])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ─── La pantalla reconoce el PDF de AXA ─────────────────────────────────────


class TestReconoceElPdf:
    def test_la_liquidacion_es_de_axa(self, tmp_path):
        assert bot.es_liquidacion_axa(_lote(tmp_path).read_bytes())

    def test_un_pdf_roto_o_de_otro_no_es_de_axa(self, tmp_path):
        assert not bot.es_liquidacion_axa(b"%PDF-1.4 roto")
        doc = pymupdf.open()
        doc.new_page().insert_text((40, 60), "LIQUIDACION DE SINIESTROS SOAT", fontsize=9)
        ruta = tmp_path / "mundial.pdf"
        doc.save(str(ruta))
        assert not bot.es_liquidacion_axa(ruta.read_bytes())

    def test_la_pantalla_lo_manda_al_bot_de_axa(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        assert svc.detectar_entidad(_lote(tmp_path).read_bytes()).id == "axa"


# ─── La tabla, por su cuadrícula ────────────────────────────────────────────


class TestLeeLaTabla:
    def test_todos_los_renglones_con_sus_textos_de_varias_lineas(self, tmp_path):
        (r,) = bot.leer_liquidacion_axa(_lote(tmp_path))
        assert (r["reclamacion"], r["factura"], r["fecha"]) == (RECLAMACION, CXC, "2026-11-20")
        assert [x["soat"] for x in r["renglones"]] == [
            "14332", "38134", "21106", "21701", "39140", "39145", "777100", "39108",
        ]  # fmt: skip
        primero = r["renglones"][0]
        assert primero["descripcion"] == "LIGAMENTORRAFIA O REINSERCIÓN LIGAMENTOS (UNA A DOS)"
        assert primero["observacion"] == LIGAMENTORRAFIA
        assert (primero["cantidad"], primero["cobrado"], primero["objetado"]) == (1, 358600, 358600)
        assert r["renglones"][1]["observacion"] == ""
        assert r["renglones"][4]["cantidad"] == 2

    def test_el_texto_que_sigue_en_la_otra_pagina_es_del_mismo_renglon(self, tmp_path):
        (r,) = bot.leer_liquidacion_axa(_lote(tmp_path))
        tac = r["renglones"][3]
        assert tac["observacion"] == f"{TAC_CRANEO} SEGÚN LA HISTORIA CLÍNICA."
        assert tac["pagina"] == 1

    def test_los_totales_y_el_detalle(self, tmp_path):
        (r,) = bot.leer_liquidacion_axa(_lote(tmp_path))
        assert r["totales"] == {
            "cobrado": 4309100, "objetado": 1664100, "liquidado": 2645000, "aceptado": 0,
        }  # fmt: skip
        assert bot.comprobar_liquidacion_axa(r) == []
        assert [(x["codigo"], x["objetado"], x["referencia"]) for x in r["detalle"]] == [
            ("FMO00515", 100000, "MAOS"),
            ("FMO0516", 0, "MAOS"),
        ]

    def test_entran_solo_los_objetados_como_los_de_la_hoja_glosa(self, tmp_path):
        objeciones = bot.leer_axa_pdf([_lote(tmp_path)])
        assert [(o["soat"], o["valor"]) for o in objeciones] == [
            ("14332", 358600), ("21106", 45200), ("21701", 764000), ("39140", 87400),
            ("39145", 100), ("777100", 100000), ("39108", 308800),
        ]  # fmt: skip
        o = objeciones[3]
        assert o["cxc"] == CXC
        assert (o["cobrado"], o["liquidado"], o["valor_factura"]) == (174800, 87400, 4309100)
        assert (o["tipo"], o["codigo"]) == ("", "")
        assert o["linea"] == o["fila_excel"] == 5

    def test_no_se_lee_el_nombre_del_accidentado(self, tmp_path):
        assert "PERSONA DE PRUEBA" not in repr(bot.leer_liquidacion_axa(_lote(tmp_path)))


# ─── Si no cuadra, se para ──────────────────────────────────────────────────


class TestSeParaSiNoCuadra:
    def test_los_renglones_no_dan_el_total_del_pdf(self, tmp_path):
        pagina = [_renglon(1, 21106, "COMPARATIVAS", RX, 45200, 45200, 0)]
        ruta = _liquidacion(
            tmp_path, [pagina],
            totales={"Cobrado": 45200, "Objetado": 45300, "Liquidado": 0, "Aceptado": 0},
        )  # fmt: skip
        with pytest.raises(ValueError, match="no cuadra.*objetado"):
            bot.leer_axa_pdf([ruta])

    def test_sin_los_totales_tampoco(self, tmp_path):
        pagina = [_renglon(1, 21106, "COMPARATIVAS", RX, 45200, 45200, 0)]
        ruta = _liquidacion(tmp_path, [pagina], totales={})
        with pytest.raises(ValueError, match="no se encontró el total"):
            bot.leer_axa_pdf([ruta])

    def test_una_cifra_que_no_es_cifra(self, tmp_path):
        pagina = [_renglon(1, 21106, "COMPARATIVAS", RX, 45200, 45200, 0)]
        pagina[0][5] = ["NO"]
        ruta = _liquidacion(
            tmp_path, [pagina],
            totales={"Cobrado": 45200, "Objetado": 0, "Liquidado": 0, "Aceptado": 0},
        )  # fmt: skip
        with pytest.raises(ValueError, match="no es una cifra"):
            bot.leer_axa_pdf([ruta])

    def test_un_pdf_que_no_es_la_liquidacion(self, tmp_path):
        doc = pymupdf.open()
        doc.new_page().insert_text((40, 60), "OTRA COSA", fontsize=9)
        ruta = tmp_path / "otro.pdf"
        doc.save(str(ruta))
        with pytest.raises(ValueError, match="no parece una liquidación"):
            bot.leer_axa_pdf([ruta])

    def test_la_misma_reclamacion_dos_veces_entra_una(self, tmp_path):
        a = _lote(tmp_path)
        b = tmp_path / "copia.pdf"
        b.write_bytes(a.read_bytes())
        avisos: list[str] = []
        assert len(bot.leer_axa_pdf([a, b], avisos)) == 7
        assert avisos == [f"La reclamación {RECLAMACION} de AXA venía dos veces: entró una."]


# ─── El código de glosa sale del texto de AXA ───────────────────────────────


def _o(obs: str, soat: str = "21106", desc: str = "") -> dict:
    return {"tipo": "", "observacion": obs, "soat": soat, "codigo": "", "descripcion": desc}


class TestLosCodigosSalenDelTexto:
    @pytest.mark.parametrize(
        ("soat", "obs", "desc", "codigo"),
        [
            ("14332", LIGAMENTORRAFIA, "LIGAMENTORRAFIA", "FA5802"),
            ("15211", SUTURA, "SUTURA HERIDAS MULTIPLES CARA", "FA5802"),
            ("39108", LIGAMENTORRAFIA, "SERVICIOS PROFESIONALES DEL ANESTESIOLOGO", "FA5802"),
            ("21106", RX, "COMPARATIVAS", "CL0801"),
            ("21701", TAC_CRANEO, "CRANEO SIMPLE", "CL0801"),
            ("21706", TAC_SENOS, "SENOS PARANASALES", "CL0801"),
            ("39140", INTERCONSULTA, "INTERCONSULTA MEDICA ESPECIALIZADA", "FA0206"),
            ("39145", "MVC", "CONSULTA DE URGENCIAS", "TA0201"),
        ],
    )
    def test_los_del_lote_del_25_nov(self, soat, obs, desc, codigo):
        assert bot.codigo_de_glosa(_o(obs, soat, desc))[0] == codigo

    def test_la_tarifa_de_una_consulta_es_ta0201(self):
        """Yesid, 25-11-2026: «TA0201 (Recomendado)», el mismo de MUNDIAL."""
        o = _o("SE AJUSTA A TARIFA SOAT EL VALOR DE LA CONSULTA", "38110")
        assert bot.codigo_de_glosa(o)[0] == "TA0201"

    def test_la_urgencia_que_no_era_urgencia_sigue_siendo_cl5301(self):
        """AXA la reliquida a 39141 porque no era urgencia: es pertinencia
        (OT-05), aunque el texto diga «tarifa»."""
        o = _o("SE RELIQUIDA A TARIFA 39141 YA QUE NO CUMPLE CRITERIOS DE URGENCIA", "39145",
               "CONSULTA DE URGENCIAS")  # fmt: skip
        assert bot.codigo_de_glosa(o)[0] == "CL5301"

    def test_las_interconsultas_del_art_75_siguen_con_fa0202(self):
        obs = (
            "DE ACUERDO CON EL ARTÍCULO 75 DEL DECRETO 2423/96 QUE REFIERE QUE POSTERIORMENTE A "
            "LA REALIZACIÓN DE LA INTERVENCIÓN, ESTÁN INCLUIDOS EN LAS TARIFAS DE SERVICIOS "
            "PROFESIONALES"
        )
        assert bot.codigo_de_glosa(_o(obs, "39140"))[0] == "FA0202"

    @pytest.mark.parametrize(
        "obs",
        [
            # Falta un soporte: es otra causal, no pertinencia.
            "SE OBJETA TAC DE CRANEO, SIN SOPORTE DE LECTURA QUE JUSTIFIQUE EL COBRO",
            "SE OBJETAN RX YA QUE NO SE ANEXAN LOS RESULTADOS QUE JUSTIFIQUEN LA PERTINENCIA",
            # Un porqué clínico de algo que no es un apoyo diagnóstico, ni cirugía.
            "SE OBJETA ESTANCIA, TODA VEZ QUE NO SE CUMPLEN CRITERIOS DE HOSPITALIZACION",
            # Una tarifa de un traslado no tiene código aprobado.
            "SE AJUSTA A TARIFA SOAT EL VALOR DEL TRASLADO",
        ],
    )
    def test_lo_que_no_es_de_la_lista_sigue_sin_codigo(self, obs):
        assert bot.codigo_de_glosa(_o(obs)) == ("", "")

    def test_la_causal_de_trabajo_sigue_mandando_sola(self):
        """En el Excel, con la causal de trabajo, el porqué del texto no entra."""
        o = {"tipo": "Algo que no se ha visto", "observacion": RX, "soat": "21106",
             "codigo": "", "descripcion": ""}  # fmt: skip
        assert bot.codigo_de_glosa(o) == ("", "")


# ─── El lote, de punta a punta ──────────────────────────────────────────────

_ESPERADO = [
    ("FA5802", "14332", 358600),
    ("CL0801", "21106", 45200),
    ("CL0801", "21701", 764000),
    ("FA0206", "39140", 87400),
    ("TA0201", "39145", 100),
    ("TA0601", "FMO00515", 100000),
    ("FA5802", "14332", 308800),
]


class TestDePuntaAPunta:
    def test_el_bot(self, tmp_path):
        """Los procedimientos con su SOAT, el honorario por grupo con el de su
        cirugía (P-80), el tornillo con el código que trae el DETALLE y el MVC
        a lo que AXA reconoce por unidad."""
        objeciones = bot.leer_axa_pdf([_lote(tmp_path)])
        trazas: list[dict] = []
        avisos: list[str] = []
        filas = bot.construir_filas(
            objeciones, dt.datetime(2026, 11, 25), _servicios(), trazas, avisos
        )
        assert [(f["CRNCONOBJ"], f["SLNSERPRO"], f["CROVALOBJ"]) for f in filas] == _ESPERADO
        assert {f["CROTIPOBJ"] for f in filas} == {2}
        assert {f["CTNCENCOS"] for f in filas} == {""}
        assert sum(f["CROVALOBJ"] for f in filas) == 1664100
        assert any(a.endswith("cuadra.") for a in avisos)
        assert not any("sin código de glosa" in a for a in avisos)

    def test_el_nombre_soat_con_dos_puntos_no_queda_doble(self, tmp_path):
        objeciones = bot.leer_axa_pdf([_lote(tmp_path)])
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 11, 25), _servicios(), [], [])
        assert filas[1]["CRDOBSERV"].startswith(
            "CL0801 COMPARATIVAS DE LAS REGIONES ANTERIORES- AL VALOR DE LA REGIÓN AGREGAR: SE "
            "OBJETAN RX"
        )

    def test_un_item_objetado_del_detalle_sin_su_renglon_se_avisa(self, tmp_path):
        pagina = [_renglon(1, 21106, "COMPARATIVAS", RX, 45200, 45200, 0)]
        detalle = [_detalle(2, "FMO00515", "TORNILLO BLOQUEO TI 1.5 MM", "MVC", 793200, 100000,
                            693200, ref="OTRA")]  # fmt: skip
        ruta = _liquidacion(
            tmp_path, [pagina], detalle=detalle,
            totales={"Cobrado": 45200, "Objetado": 45200, "Liquidado": 0, "Aceptado": 0},
        )  # fmt: skip
        objeciones = bot.leer_axa_pdf([ruta])
        avisos: list[str] = []
        bot.construir_filas(objeciones, dt.datetime(2026, 11, 25), _servicios(), [], avisos)
        assert any("«TORNILLO BLOQUEO TI 1.5 MM» (FMO00515)" in a for a in avisos)

    def test_la_pantalla(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        r = svc.procesar([_lote(tmp_path).read_bytes()], _export_dgh(), fecha="2026-11-25")
        assert r.entidad_id == "axa"
        assert (r.objeciones, r.valor_total, r.facturas) == (7, 1664100, 1)
        assert r.reglas_ok, r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_AXA_25112026.xlsx"
        filas = list(openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active.values)
        assert [(f[9], f[10], f[13]) for f in filas[1:]] == _ESPERADO
        assert {f[1] for f in filas[1:]} == {dt.datetime(2026, 11, 25)}

    def test_la_pantalla_no_mezcla_el_pdf_con_el_excel(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        excel = io.BytesIO()
        wb = openpyxl.Workbook()
        wb.active.title = "GLOSA"
        wb.active.append(["No. factura", "Código proce. (SOAT)", "VALOR GLOSA"])
        wb.save(excel)
        with pytest.raises(svc.ErrorObjeciones, match="no los dos"):
            svc.procesar(
                [_lote(tmp_path).read_bytes(), excel.getvalue()],
                _export_dgh(),
                entidad_id="axa",
                fecha="2026-11-25",
            )

    def test_la_consola(self, tmp_path):
        dgh = tmp_path / "dgh.xlsx"
        dgh.write_bytes(_export_dgh())
        salida = tmp_path / "OBJECIONES_AXA_20112026.xlsx"
        codigo = bot.main(
            ["--entrada", str(_lote(tmp_path)), "--servicios-dgh", str(dgh),
             "--salida", str(salida), "--fecha", "2026-11-25"]
        )  # fmt: skip
        assert codigo == 0
        filas = list(openpyxl.load_workbook(salida).active.values)
        assert [(f[9], f[10], f[13]) for f in filas[1:]] == _ESPERADO


# ─── El lote del 28-11-2026 (Liquidacion_23274873.pdf) ──────────────────────
#
# Las frases de AXA que importan, sin los hallazgos clínicos de nadie.

PARTE_INTEGRAL = "NO SE RECONOCE COD 13766, HACE PARTE INTEGRAL DE 13581"
SIN_INDICACION = (
    "NO SE RECONOCE COD 19911, 19332, 19169 SIN INDICACION CLINICA RELACIONADA CON EL AT"
)
EN_SIMULTANEO = "NO SE RECONOCE COD 29113, NO SE RECONOCE EN SIMULTANEO CON TERAPIAS FÍSICAS"
SANGRE = "NO SE RECONOCE COD 30105 NO PERTINENTE, SIN JUSTIFICACION. SE RECONOCE 30104"
EN_LA_SALA = "NO SE RECONOCE COD 31201 HACE PARTE DE DERECHOS DE SALA PARA COLOCACION DE CATETER"
SIN_EL_RAI = "NO SE RECONOCE COD 19261 SIN HALLAZGOS EN RAI QUE SOPORTE SU REALIZACION"


class TestElLoteDel28Nov:
    def test_el_ultimo_renglon_de_la_pagina_sin_raya_de_cierre(self, tmp_path):
        """El último renglón de la página 1 sigue en la 2, y AXA no le pone la
        raya de abajo. Se perdía, los totales no daban, y el pedazo de la página
        2 se le pegaba al renglón de arriba."""
        pagina1 = [
            _renglon(1, 2230, "BLEFARORRAFIA", "", 196800, 0, 196800),
            _renglon(3, 29113, "TERAPIA OCUPACIONAL, SESIÓN", "NO SE RECONOCE COD 29113",
                     105300, 105300, 0),
        ]  # fmt: skip
        pagina2 = [
            _renglon("", "", "", "EN SIMULTANEO CON TERAPIAS FÍSICAS", None, None, None, None),
            _renglon(1, 21106, "COMPARATIVAS", RX, 45200, 45200, 0),
        ]
        (r,) = bot.leer_liquidacion_axa(_liquidacion(tmp_path, [pagina1, pagina2], abiertas=(1,)))
        assert bot.comprobar_liquidacion_axa(r) == []
        assert [x["soat"] for x in r["renglones"]] == ["2230", "29113", "21106"]
        assert r["renglones"][0]["observacion"] == ""
        assert r["renglones"][1]["observacion"] == (
            "NO SE RECONOCE COD 29113 EN SIMULTANEO CON TERAPIAS FÍSICAS"
        )
        assert r["renglones"][1]["pagina"] == 1

    @pytest.mark.parametrize(
        ("soat", "obs", "desc", "codigo"),
        [
            # La cirugía que hace parte de otra que AXA nombra por su código, y
            # sus tarifas por grupo (lo propuso Claude, sobre OT-05).
            ("13766", PARTE_INTEGRAL, "REDUCCIÓN ABIERTA DE LUXACIÓN CUELLO PIE", "FA5802"),
            ("39110", PARTE_INTEGRAL, "SERVICIOS PROFESIONALES DEL ANESTESIÓLOGO GRUPO 12",
             "FA5802"),
            ("39214", PARTE_INTEGRAL, "DERECHOS DE SALA DE CIRUGÍA GRUPO 12", "FA5802"),
            # Los laboratorios «sin indicación clínica» (lo propuso Claude, sobre OT-05).
            ("19169", SIN_INDICACION, "BILIRRUBINA DIRECTA", "CL0801"),
            ("19911", SIN_INDICACION, "TIROIDEA ESTIMULANTE TSH", "CL0801"),
            # Las cinco que escogió Yesid el 28-11-2026.
            ("29113", EN_SIMULTANEO, "TERAPIA OCUPACIONAL, SESIÓN", "CL5701"),
            ("30105", SANGRE, "UNIDAD DE GLÓBULOS ROJOS", "CL5701"),
            ("30202", "MVC", "APLICACIÓN DE GLÓBULOS ROJOS O SANGRE, EN PACIENTE HOSPITALIZADO",
             "TA5701"),
            ("31201", EN_LA_SALA, "IMAGEN Y DOPPLER PULSADO ESPECTRAL (DÚPLEX SCANNING)", "FA0502"),
            ("19261", SIN_EL_RAI, "COOMBS INDIRECTO, PRUEBA CUALITATIVA", "SO0801"),
        ],
    )  # fmt: skip
    def test_los_codigos(self, soat, obs, desc, codigo):
        assert bot.codigo_de_glosa(_o(obs, soat, desc))[0] == codigo

    @pytest.mark.parametrize(
        ("soat", "obs", "desc"),
        [
            # «Hace parte integral» de algo que no es cirugía: no es FA5802.
            ("39145", "NO SE RECONOCE COD 39145, HACE PARTE INTEGRAL DE 13581",
             "CONSULTA DE URGENCIAS"),
            # Un laboratorio que no va con otro sería FA0802, y ése no se ha aprobado.
            ("19169", "NO SE RECONOCE COD 19169 EN SIMULTANEO CON 19170", "BILIRRUBINA DIRECTA"),
            # El MVC de una terapia no es el de la sangre (TA5701 es sólo para ésa).
            ("29112", "MVC", "TERAPIA FÍSICA, SESIÓN"),
            # Si el texto no nombra el renglón, el capítulo del código no cuenta.
            ("19169", "SE OBJETA, SIN INDICACION CLINICA RELACIONADA CON EL AT", "BILIRRUBINA"),
        ],
    )  # fmt: skip
    def test_lo_que_sigue_sin_codigo(self, soat, obs, desc):
        assert bot.codigo_de_glosa(_o(obs, soat, desc)) == ("", "")

    def test_el_codigo_que_se_cobro_cuando_axa_liquida_con_otro(self):
        """«NO SE RECONOCE COD 30105 … SE RECONOCE 30104»: el hospital cobró el
        30105 (el 911107 del DGH, leucorreducidos) y la cuenta tiene ése."""
        assert bot.codigo_cobrado({"soat": "30104", "observacion": SANGRE}) == "30105"
        assert bot.codigo_cobrado({"soat": "30202", "observacion": SANGRE}) == ""
        assert bot.codigo_cobrado({"soat": "19169", "observacion": SIN_INDICACION}) == ""
        assert bot.codigo_cobrado({"soat": "13766", "observacion": PARTE_INTEGRAL}) == ""

    def test_el_lote_de_punta_a_punta(self, tmp_path):
        pagina = [
            _renglon(1, 13766, "REDUCCIÓN ABIERTA DE LUXACIÓN CUELLO PIE", PARTE_INTEGRAL,
                     896300, 896300, 0),
            _renglon(1, 39110, "SERVICIOS PROFESIONALES DEL ANESTESIÓLOGO GRUPO 12",
                     PARTE_INTEGRAL, 522100, 522100, 0),
            _renglon(1, 13581, "OSTEOSÍNTESIS DE LUXO FRACTURA CUELLO PIE", "", 402100, 0,
                     402100),
            _renglon(2, 30104, "UNIDAD DE GLÓBULOS ROJOS", SANGRE, 1183600, 269800, 913800),
            _renglon(1, 30202, "APLICACIÓN DE GLÓBULOS ROJOS O SANGRE", "MVC", 244600, 122300,
                     122300),
            _renglon(1, 31201, "IMAGEN Y DOPPLER PULSADO ESPECTRAL", EN_LA_SALA, 576700, 576700,
                     0),
            _renglon(1, 19169, "BILIRRUBINA DIRECTA", SIN_INDICACION, 16000, 16000, 0),
        ]  # fmt: skip
        objeciones = bot.leer_axa_pdf([_liquidacion(tmp_path, [pagina])])
        sangre = objeciones[2]
        assert (sangre["soat"], sangre["soat_axa"]) == ("30105", "30104")
        assert any("se cobró el 30105" in a for a in sangre["avisos_lectura"])
        avisos: list[str] = []
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 11, 28), _servicios(), [], avisos)
        assert [(f["CRNCONOBJ"], f["SLNSERPRO"], f["CROVALOBJ"]) for f in filas] == [
            ("FA5802", "13766", 896300),
            ("FA5802", "13766", 522100),
            ("CL5701", "30105", 269800),
            ("TA5701", "30202", 122300),
            ("FA0502", "31201", 576700),
            ("CL0801", "19169", 16000),
        ]
        assert {f["CROTIPOBJ"] for f in filas} == {2}
        assert not any("sin código de glosa" in a for a in avisos)
