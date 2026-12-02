"""Tests del bot de AXA COLPATRIA (tools/organizar_objeciones_axa.py).

AXA es un seguro SOAT: cobra por el tarifario SOAT, parte cada cirugía en sus
pedazos (cirujano, anestesiólogo, ayudante, sala, materiales) y no manda el
código de glosa. En el lote real del 19-10-2026 (HUS0000554411) los
medicamentos y los materiales venían en un solo renglón cada uno, con los
ítems en una hoja aparte.

Lo que hay que cuidar:
- que los códigos de glosa sean EXACTAMENTE los que aprobó Yesid el 19-10, y
  que una causal nueva no reciba un código inventado;
- que los procedimientos vayan con el código SOAT que nombra AXA (así los tiene
  la cuenta por cobrar de AXA: el cargue del 19-10 rechazó el código del DGH,
  P-80), y los medicamentos, materiales y OPF con el del DGH, sin adivinar en
  los empates;
- que ningún servicio quede objetado por más de lo que vale en el DGH;
- que los medicamentos y materiales vayan ítem por ítem, como lo dice AXA, y
  que lo que no cabe se diga (NO CUADRA) en vez de inflar otro renglón.
"""

from __future__ import annotations

import datetime as dt
import sys
from collections import defaultdict
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_axa as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_FECHA = dt.datetime(2026, 10, 19)
F = "HUS0000554411"
F2 = "HUS0000554412"

_GLOSA = [
    "No. factura",
    "Valor factura",
    "Código proce. (SOAT)",
    "Descripción (PDF)",
    "Observaciones de AXA (texto literal del PDF)",
    "Cobrado",
    "Liquidado (reconocido AXA)",
    "Tipo de objeción (clasificación de trabajo)",
    "VALOR GLOSA",
]
_DETALLE = [
    "N°",
    "Línea N° en hoja GLOSA",
    "Código proce. (SOAT)",
    "Grupo",
    "Ítem (según texto de AXA)",
    "Qué objeta AXA",
    "Referencia que invoca AXA",
    "Valor reconocido por AXA ($, según texto)",
    "Texto literal del PDF",
    "Nota de transcripción",
    "Respuesta HUS",
    "Sustento / soporte",
]

_CAPSULORRAFIA = (
    "SE GLOSA POR NO PERTINENCIA EL COBRO DE CAPSULORRAFIA, AL ESTAR INCLUIDOS DENTRO DEL "
    "PROCEDIMIENTO QUIRÚRGICO PRINCIPAL REALIZADO."
)
_VASCULAR = (
    "SE OBJETA EL COBRO DE RECONSTRUCCIÓN DE VASO PERIFÉRICO POR INSUFICIENCIA DE SOPORTE. EL "
    "ANGIOTAC APORTADO DOCUMENTA OCLUSIÓN DE LA ARTERIA FEMORAL SUPERFICIAL."
)
_ART_75 = (
    "DE ACUERDO CON EL ARTÍCULO 75 DEL DECRETO 2423/96 QUE REFIERE QUE POSTERIORMENTE A LA "
    "REALIZACIÓN DE LA INTERVENCIÓN, ESTÁN INCLUIDOS EN LAS TARIFAS DE SERVICIOS PROFESIONALES"
)


def _glosa(soat, obs, cobrado, valor, tipo="", desc=None, factura=F, liquidado=None):
    liq = cobrado - valor if liquidado is None else liquidado
    return [factura, 36749788, soat, desc, obs, cobrado, liq, tipo, valor]


def _item(linea, soat, item, que, referencia, reconoce, texto="", nota=None):
    return [None, linea, soat, "", item, que, referencia, reconoce, texto or f"{que} {item}", nota]


def _crear(ruta: Path, filas: list[list], detalle: list[list] | None = None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GLOSA"
    ws.append(_GLOSA)
    for f in filas:
        ws.append(f)
    if detalle is not None:
        wd = wb.create_sheet("DETALLE ITEMS")
        wd.append(_DETALLE)
        for n, d in enumerate(detalle, start=1):
            wd.append([n, *d[1:]])
    wb.save(str(ruta))
    return ruta


def _dgh(lineas):
    """{factura: [LineaDgh]}; cada línea es (factura, código, desc, cant, valor[, cups])."""
    fuera: dict[str, list] = {}
    for factura, codigo, desc, cant, valor, *resto in lineas:
        cups = resto[0] if resto else ""
        fuera.setdefault(factura, []).append(
            cd.LineaDgh(
                codigo=codigo,
                descripcion=desc,
                desc_cups="",
                nombre_med="",
                cups=cups,
                cod_med="",
                centro="",
                cant=cant,
                valor=valor,
            )
        )
    for ls in fuera.values():
        peso = cd.pesos_propios(ls)
        indice = cd.indice_palabras(ls)
        for linea in ls:
            linea.pesos, linea.indice = peso, indice
    return fuera


def _armar(tmp_path, filas, lineas, detalle=None, cuadrar=True, rechazados=None):
    """(filas, trazas, avisos, servicios). `servicios` es el export del DGH más
    los códigos SOAT que nombra AXA, para revisar las reglas sobre el archivo."""
    objeciones = bot.leer_axa(_crear(tmp_path / "GLOSA_AXA.xlsx", filas, detalle))
    trazas: list[dict] = []
    avisos: list[str] = []
    servicios = _dgh(lineas)
    filas_obj = bot.construir_filas(
        objeciones, _FECHA, servicios, trazas, avisos, cuadrar=cuadrar, rechazados=rechazados
    )
    return filas_obj, trazas, avisos, bot.lineas_para_verificar(objeciones, servicios)


def _por_codigo(filas):
    suma: dict[str, int] = defaultdict(int)
    for f in filas:
        suma[f["SLNSERPRO"]] += f["CROVALOBJ"]
    return dict(suma)


# ─── Lectura ─────────────────────────────────────────────────────────────────


class TestLectura:
    def test_lee_el_formato_del_lote_real(self, tmp_path):
        filas = [
            _glosa(
                21722, "EL ESTUDIO DE TAC 3D NO APORTA", 2217000, 2217000, "Pertinencia – TAC 3D"
            )
        ]
        (o,) = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas))
        assert o["cxc"] == F and o["soat"] == "21722" and o["valor"] == 2217000
        assert o["cobrado"] == 2217000 and o["liquidado"] == 0
        assert o["tipo"] == "Pertinencia – TAC 3D" and o["linea"] == 1

    def test_el_total_del_pie_y_la_fila_sin_factura_no_entran_pero_se_anotan(self, tmp_path):
        filas = [
            _glosa(21722, "TAC 3D", 2217000, 2217000, "Pertinencia – TAC 3D"),
            ["TOTAL", None, None, None, None, None, None, None, 2217000],
            [None, None, 21108, None, "RX", 40700, 0, "Pertinencia – RX", 40700],
        ]
        omitidos: list[dict] = []
        objeciones = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas), omitidos=omitidos)
        assert len(objeciones) == 1
        assert {o["motivo"] for o in omitidos} == {cd.OMITIDO_TOTAL, cd.OMITIDO_SIN_FACTURA}

    def test_sin_las_columnas_indispensables_se_para(self, tmp_path):
        wb = openpyxl.Workbook()
        wb.active.append(["FACTURA", "OTRA COSA"])
        wb.active.append([F, 1])
        ruta = tmp_path / "malo.xlsx"
        wb.save(str(ruta))
        with pytest.raises(ValueError, match="soat"):
            bot.leer_axa(ruta)

    def test_toma_la_hoja_glosa_aunque_no_sea_la_activa(self, tmp_path):
        ruta = _crear(tmp_path / "g.xlsx", [_glosa(21722, "TAC", 100, 100, "Pertinencia – TAC")])
        wb = openpyxl.load_workbook(str(ruta))
        wb.create_sheet("OTRA", 0)
        wb.active = 0
        wb.save(str(ruta))
        assert len(bot.leer_axa(ruta)) == 1

    def test_los_items_se_pegan_a_su_renglon_por_la_linea(self, tmp_path):
        filas = [
            _glosa(21722, "TAC", 100, 100, "Pertinencia – TAC"),
            _glosa(77705, "SE OBJETA MVC", 5000, 4000, "MVC / tarifa medicamentos"),
        ]
        detalle = [_item(2, 77705, "METOCLOPRAMIDA", "SE OBJETA MVC", "Termómetro", 1000)]
        o1, o2 = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas, detalle))
        assert o1["items"] == [] and [i["item"] for i in o2["items"]] == ["METOCLOPRAMIDA"]
        assert o2["items"][0]["reconocido"] == 1000 and o2["items"][0]["de"] == "DETALLE"

    def test_una_linea_equivocada_se_pega_por_el_codigo_y_se_avisa(self, tmp_path):
        filas = [
            _glosa(21722, "TAC", 100, 100, "Pertinencia – TAC"),
            _glosa(77705, "SE OBJETA MVC", 5000, 4000, "MVC / tarifa medicamentos"),
        ]
        detalle = [_item(1, 77705, "METOCLOPRAMIDA", "SE OBJETA MVC", "Termómetro", 1000)]
        _, o2 = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas, detalle))
        assert [i["item"] for i in o2["items"]] == ["METOCLOPRAMIDA"]
        assert "línea 1" in o2["items"][0]["aviso_lectura"]

    def test_sin_hoja_de_detalle_los_items_salen_del_texto(self, tmp_path):
        texto = (
            "SE OBJETA MVC EN TRAMADOL 50 MG AMPOLLA SE RECONOCE A PRECIO DE TERMOMETRO MINSALUD $118\n"
            "SE OBJETA MVC EN IOHEXOL 300MG SE RECONOCE A PRECIO DE TERMOMETRO MINSALUD $ 90.000\n"
            "NO ES PERTINENTE PAGO DE PARACETAMOL YA QUE NO SE EVIDENCIA\n"
            "NO SE RECONOCE COBRO ADICIONAL DE BUPIVACAINA INCLUIDA DENTRO DEL PROCEDIMIENTO"
        )
        (o,) = bot.leer_axa(
            _crear(tmp_path / "g.xlsx", [_glosa(77705, texto, 9000, 8000, "MVC medicamentos")])
        )
        assert {i["de"] for i in o["items"]} == {"TEXTO"}
        assert [(i["item"], i["reconocido"]) for i in o["items"]] == [
            ("TRAMADOL 50 MG AMPOLLA", 118),
            ("IOHEXOL 300MG", 90000),
            ("PARACETAMOL", None),
            ("BUPIVACAINA", None),
        ]


# ─── Los códigos de glosa que aprobó Yesid (19-10-2026) ──────────────────────


class TestCodigosAprobados:
    @pytest.mark.parametrize(
        ("tipo", "obs", "codigo"),
        [
            ("Incluido en procedimiento principal (capsulorrafia)", _CAPSULORRAFIA, "FA5802"),
            ("Pertinencia – neurolisis sin soporte en HC", "NO ES PERTINENTE", "CL5801"),
            ("Pertinencia – reconstrucción vascular sin soporte quirúrgico", _VASCULAR, "CL5801"),
            ("Pertinencia – consulta de urgencias (AXA reliquida a 39141)", "", "CL5301"),
            ("Incluido en honorarios (Art. 75 Dec. 2423/96)", _ART_75, "FA0202"),
            ("Pertinencia – TAC 3D sin hallazgos adicionales", "", "CL0801"),
            ("Pertinencia – RX proyecciones adicionales", "", "CL0801"),
            ("Pertinencia – laboratorios de transfusión (Hb 11.1 g/dL)", "", "CL0801"),
            (
                "Sobrecosto mercado – OPF / material de osteosíntesis",
                "SOBRECOSTO MERCADO",
                "TA0601",
            ),
        ],
    )
    def test_cada_causal_con_su_codigo(self, tipo, obs, codigo):
        o = {"tipo": tipo, "observacion": obs, "soat": "39118", "codigo": ""}
        assert bot.codigo_de_glosa(o)[0] == codigo

    def test_angiotac_no_vuelve_imagen_la_reconstruccion_vascular(self):
        """Sin la causal de trabajo, manda lo que AXA dice que objeta, y
        «ANGIOTAC» (o «ANGIO TAC») no es un «TAC»."""
        obs = (
            "NO ES PERTINENTE EL COBRO DE RECONSTRUCCIÓN DE VASO PERIFÉRICO, YA QUE EL "
            "ANGIOTAC APORTADO DOCUMENTA OCLUSIÓN"
        )
        o = {"tipo": "", "observacion": obs, "soat": "39304", "codigo": ""}
        assert bot.codigo_de_glosa(o)[0] == "CL5801"
        o = {"tipo": "Pertinencia – reconstrucción vascular (angio TAC sin lesión)", "observacion": "",
             "soat": "39304", "codigo": ""}  # fmt: skip
        assert bot.codigo_de_glosa(o)[0] == "CL5801"

    def test_la_capsulorrafia_es_incluida_aunque_diga_no_pertinencia(self):
        o = {"tipo": "", "observacion": _CAPSULORRAFIA, "soat": "39118", "codigo": ""}
        assert bot.codigo_de_glosa(o)[0] == "FA5802"

    def test_una_causal_nueva_no_recibe_codigo_inventado(self):
        o = {
            "tipo": "Algo que no se ha visto",
            "observacion": "TEXTO RARO",
            "soat": "1",
            "codigo": "",
        }
        assert bot.codigo_de_glosa(o) == ("", "")

    def test_si_el_archivo_trae_el_codigo_manda_ese(self):
        o = {"tipo": "Pertinencia – TAC 3D", "observacion": "", "soat": "21722", "codigo": "SO0801"}
        assert bot.codigo_de_glosa(o)[0] == "SO0801"

    @pytest.mark.parametrize(
        ("grupo", "que", "referencia", "codigo"),
        [
            ("77705", "SE OBJETA MVC", "Termómetro MinSalud", "TA0701"),
            ("77705", "NO SE RECONOCE MVC", "Precio promedio del mercado", "TA0701"),
            ("77705", "NO ES PERTINENTE PAGO", "Pertinencia – escalonamiento terapéutico", "CL0701"),
            ("77705", "NO SE RECONOCE COBRO ADICIONAL", "Incluida dentro del procedimiento quirúrgico", "FA0705"),
            ("77702", "SE OBJETA EL COBRO", "Pertinencia y soporte clínico-quirúrgico", "CL0601"),
            ("77702", "SE OBJETA MVC", "Termómetro MinSalud", "TA0601"),
            ("77702", "NO ES PERTINENTE EL PAGO", "Art. 49 Decreto 2423 – derechos de sala de cirugía", "FA0502"),
        ],
    )  # fmt: skip
    def test_cada_item_con_su_codigo(self, grupo, que, referencia, codigo):
        item = {"que": que, "referencia": referencia, "texto": ""}
        g = bot.grupo_del_renglon({"soat": grupo})
        assert bot.CODIGO_DEL_ITEM[(g, bot.causa_del_item(item))] == codigo

    def test_crotipobj(self):
        assert bot.crotipobj_factura({"CL5801", "TA0601"}) == 2
        assert bot.crotipobj_factura({"CL5801", "CL0801"}) == 1
        assert bot.crotipobj_factura({"FA5802", "TA0701"}) == 0


# ─── Cada renglón a su servicio ──────────────────────────────────────────────


class TestLosPedazosDeUnaCirugia:
    """P-80. Primer cargue del 19-10-2026: DGH rechazó el 831207A en los tres
    pedazos de la capsulorrafia («la cuenta por cobrar no tiene asociado el
    servicio»): la cuenta de AXA tiene los procedimientos por el SOAT. Segundo
    cargue: aceptó el 14330 y rechazó el 39118 y el 39105, que son honorarios
    por grupo quirúrgico («Grupo 07»): en la cuenta, la cirugía es UN servicio,
    el del código del procedimiento."""

    def test_los_pedazos_van_con_el_codigo_del_procedimiento(self, tmp_path):
        filas = [
            _glosa(39118, _CAPSULORRAFIA, 54100, 54100, "Incluido en procedimiento principal"),
            _glosa(39105, _CAPSULORRAFIA, 121000, 121000, "Incluido en procedimiento principal"),
            _glosa(14330, _CAPSULORRAFIA, 205300, 205300, "Incluido en procedimiento principal"),
        ]
        lineas = [
            (F, "831207A", "CAPSULORRAFIA DE CADERA", 1, 380400, "831207"),
            (F, "042313", "NEUROLISIS DE NERVIO EN ANTEBRAZO", 1, 441700, "042313"),
        ]
        filas_obj, trazas, _, servicios = _armar(tmp_path, filas, lineas)
        # Cada renglón de AXA se conserva, con su valor: sólo cambia el código.
        assert [(f["SLNSERPRO"], f["CROVALOBJ"]) for f in filas_obj] == [
            ("14330", 54100),
            ("14330", 121000),
            ("14330", 205300),
        ]
        assert {t["confianza"] for t in trazas} == {"ALTA"}
        assert all(f["CRNCONOBJ"] == "FA5802" for f in filas_obj)
        assert all("831207A" in t["motivos"] and "P-80" in t["motivos"] for t in trazas)
        # Los dos pedazos que se movieron van a REVISAR, por el tope.
        movidos = [t for t in trazas if "grupo quirúrgico" in t["motivos"]]
        assert len(movidos) == 2 and all("14330" in t["aviso"] for t in movidos)
        # El tope del 14330 es toda la cirugía: lo que AXA cobró por los tres.
        (linea,) = [x for x in servicios[F] if x.codigo == "14330"]
        assert linea.valor == 380400

    def test_las_tarifas_por_grupo_son_las_del_manual(self):
        assert all(bot.es_tarifa_por_grupo(c) for c in
                   ("39118", "39105", "39106", "39119", "39304", "39215", "39124", "39111"))  # fmt: skip
        assert not any(bot.es_tarifa_por_grupo(c) for c in
                       ("14330", "13881", "5160", "21722", "19509", "39140", "39145"))  # fmt: skip

    def test_sin_el_procedimiento_va_con_el_que_da_la_homologacion(self, tmp_path):
        """AXA nombra sólo los honorarios de la reconstrucción vascular: suman
        el 383802A del DGH, que en la homologación oficial es el SOAT 5160."""
        filas = [
            _glosa(39304, _VASCULAR, 717800, 717800, "Pertinencia – reconstrucción vascular"),
            _glosa(39215, _VASCULAR, 1513500, 1513500, "Pertinencia – reconstrucción vascular"),
        ]
        lineas = [
            (F, "383802A", "ANASTOMOSIS ARTERIAL PRIMARIA INFRAPATELAR", 1, 2231300, "383802")
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas)
        assert [f["SLNSERPRO"] for f in filas_obj] == ["5160", "5160"]
        assert {t["confianza"] for t in trazas} == {"MEDIA"}
        assert all("homologación" in t["motivos"] for t in trazas)

    def test_sin_el_procedimiento_ni_la_homologacion_no_se_inventa(self, tmp_path):
        texto = "SE OBJETA EL COBRO POR FALTA DE SOPORTE"
        filas = [
            _glosa(39118, texto, 100, 100, "Pertinencia – cirugía"),
            _glosa(39105, texto, 200, 200, "Pertinencia – cirugía"),
        ]
        lineas = [(F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 42800)]
        filas_obj, trazas, avisos, _ = _armar(tmp_path, filas, lineas)
        assert filas_obj == []
        assert all("no se sabe con qué código" in t["aviso"] for t in trazas)
        assert any("NO CUADRA por $300" in a for a in avisos)

    def test_un_soat_que_dgh_ya_rechazo_no_se_repite(self, tmp_path):
        """Con el archivo de errores, un código SOAT rechazado en esta cuenta va
        con el procedimiento de su cirugía, como una tarifa por grupo."""
        filas = [
            _glosa(39140, _ART_75, 87400, 87400, "Incluido en honorarios (Art. 75)"),
            _glosa(21722, "TAC 3D NO APORTA", 2217000, 2217000, "Pertinencia – TAC 3D"),
        ]
        filas_obj, trazas, _, _ = _armar(
            tmp_path, filas, [(F, "FMQ1", "GASA", 1, 1000)], rechazados={F: {"39140"}}
        )
        assert [f["SLNSERPRO"] for f in filas_obj] == ["21722"]
        (t,) = [t for t in trazas if t["confianza"] == "SIN CRUCE"]
        assert "ya rechazó" in t["aviso"]

    def test_el_soat_no_pasa_lo_que_axa_dice_que_se_cobro(self, tmp_path):
        """Dos renglones con el mismo código SOAT comparten su cupo: lo cobrado
        de los dos. Lo que pasa de ahí no va, y se dice."""
        filas = [
            _glosa(39140, _ART_75, 87400, 87400, "Incluido en honorarios (Art. 75)"),
            _glosa(39140, _ART_75, 87400, 100000, "Incluido en honorarios (Art. 75)", liquidado=0),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, [(F, "FMQ1", "GASA", 1, 1000)])
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 174800
        assert {f["SLNSERPRO"] for f in filas_obj} == {"39140"}
        assert _todo(filas_obj, trazas) == (174800, 12600)

    def test_si_la_suma_es_de_dos_servicios_no_se_agrupa_por_casualidad(self, tmp_path):
        texto = "SE OBJETA EL COBRO POR FALTA DE SOPORTE"
        filas = [
            _glosa(39118, texto, 100, 100, "Pertinencia – cirugía"),
            _glosa(39105, texto, 200, 200, "Pertinencia – cirugía"),
        ]
        lineas = [
            (F, "831207A", "CAPSULORRAFIA DE CADERA", 1, 300),
            (F, "042313", "NEUROLISIS DE NERVIO", 1, 300),
        ]
        _, trazas, _, _ = _armar(tmp_path, filas, lineas)
        assert not any("mismo texto suman" in (t["motivos"] or "") for t in trazas)


class TestLaHomologacionCupsSoat:
    def test_el_soat_de_axa_es_el_cups_del_dgh(self, tmp_path):
        filas = [
            _glosa(
                21722, "EL ESTUDIO DE TAC 3D NO APORTA", 2217000, 2217000, "Pertinencia – TAC 3D"
            )
        ]
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                1,
                1108500,
                "879910",
            ),
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                1,
                1108500,
                "879910",
            ),
            (F, "879301", "TOMOGRAFIA COMPUTADA DE TORAX", 1, 795300, "879301"),
        ]
        (f,), (t,), _, _ = _armar(tmp_path, filas, lineas)
        assert f["SLNSERPRO"] == "21722" and f["CROVALOBJ"] == 2217000
        assert t["confianza"] == "ALTA" and "en el DGH es el 879910" in t["motivos"]

    def test_las_interconsultas_van_en_un_renglon_con_su_soat(self, tmp_path):
        """El 39140 de AXA son dos interconsultas ($174.800) y la factura tiene
        cuatro de $87.400. Con el código del DGH había que escoger dos sin
        saber cuáles; con el SOAT, que es como lo tiene la cuenta, no."""
        filas = [_glosa(39140, _ART_75, 174800, 174800, "Incluido en honorarios (Art. 75)")]
        lineas = [
            (F, "890426", "INTERCONSULTA POR ESPECIALISTA EN ANESTESIOLOGIA", 1, 87400, "890426"),
            (F, "890435", "INTERCONSULTA POR ESPECIALISTA EN CIRUGIA GENERAL", 1, 87400, "890435"),
            (F, "890480", "INTERCONSULTA POR ESPECIALISTA EN ORTOPEDIA", 1, 87400, "890480"),
        ]
        (f,), (t,), _, _ = _armar(tmp_path, filas, lineas)
        assert (f["SLNSERPRO"], f["CROVALOBJ"], f["CRNCONOBJ"]) == ("39140", 174800, "FA0202")
        assert t["confianza"] == "ALTA" and "No se adivina" not in t["aviso"]


# ─── Medicamentos y materiales: ítem por ítem ────────────────────────────────


_MEDICAMENTOS = [
    (F, "19924285-25", "TRAMADOL AMP X 50 MG/1 ML", 2, 1800),
    (F, "20045072-4", "TRAMADOL AMP X 100 MG/2 ML", 3, 2400),
    (F, "29523-3", "SOLUCION SALINA NORMAL BOLSA X 100 ML", 37, 129500),
    (F, "29523-5", "SOLUCION SALINA NORMAL BOLSA X 500 ML", 18, 63000),
    (F, "29523-4", "SOLUCION SALINA NORMAL BOLSA X 250 ML", 1, 4000),
    (F, "20199295-2", "OMEPRAZOL AMP X 40 MG", 8, 43200),
    (F, "41072-10", "OMEPRAZOL CAP X 20 MG", 3, 600),
    (F, "32606-2", "SOLUCION LACTATO DE RINGER BOLSA X 500ML", 14, 58800),
    (F, "19942561-7", "SOLUCION LACTATO DE RINGER  X 1000ML", 1, 7500),
    (
        F,
        "19942878-1",
        "HEPARINA DE BAJO PESO MOLECULAR SODICA FCOX5000 U.I X ML/VIAL 5ML",
        1,
        49600,
    ),
    (F, "19950452-109", "HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA AMP X 40MG/0.4ML", 10, 139780),
    (F, "22501-10", "AGUA ESTERIL BOLSA X 500 ML", 1, 7900),
    (F, "20021507-1", "AGUA OXIGENADA FRASCO X 120ML", 1, 4900),
    (F, "20007276-2", "DIPIRONA SODICA AMP X 2.5 G/5 ML", 4, 6800),
    (F, "19993029-4", "DIPIRONA SODICA AMP X 2.5 G/5 ML", 3, 5100),
    (F, "20208549-1", "PARACETAMOL (ACETAMINOFEN) 1G/100ML SOLUCION PARA INFUSION", 3, 77700),
]


class TestQueItemEsCadaServicio:
    @pytest.mark.parametrize(
        ("item", "codigos"),
        [
            ("TRAMADOL 50 MG AMPOLLA", {"19924285-25"}),
            ("TRAMADOL CLORHIDRATO 100MG", {"20045072-4"}),
            ("SOLUCION SALINA 0.9 X500 ML", {"29523-5"}),
            ("SOLUCION SALINA 0.9 X100 ML", {"29523-3"}),
            ("OMEPRAZOL X 40MG FCO / AMPOLLACAPSUL", {"20199295-2"}),
            ("OMEPRAZOL 20 MG CAPSUL", {"41072-10"}),
            ("LACTATO RINGER BOLSA X 500ML", {"32606-2"}),
            ("HEPARINA SODICA 5.000 UI/ML SOLUCION INYECTABLE", {"19942878-1"}),
            ("ENOXAPARINA 40 MG/0.4 ML SOLUCION INYECTABLE JERINGA PRELLENADA", {"19950452-109"}),
            ("AGUA ESTERIL 500ML SOLUCION INYECTABLE", {"22501-10"}),
            ("DIPIRONA SODICA 2.5G/5ML AMPOLLA", {"20007276-2", "19993029-4"}),
            ("IOHEXOL 300MG I/M SOLUCION INY", set()),
        ],
    )
    def test_el_nombre_de_axa_encuentra_su_producto(self, item, codigos):
        servicios = bot.servicios_de_la_factura(_dgh(_MEDICAMENTOS)[F])
        suyos, firme, _ = bot.servicios_del_item(item, servicios, bot.GRUPO_MEDICAMENTOS)
        assert {s.codigo for s in suyos} == codigos
        if codigos:
            assert firme

    def test_los_insumos_de_nombre_parecido_no_se_confunden(self):
        lineas = [
            (F, "FMQ0164", "EQUIPO MACROGOTEO VENOCLISIS", 1, 6500),
            (F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION (ESTANDAR) REF 14001", 1, 42800),
            (F, "FMQ0149", "CATETER PARA EMBOLECTOMIA FOGARTY 4.0 FR CORTO", 1, 656800),
            (F, "FMQ0112", "CATETER INTRAVENOSO 18", 1, 5800),
            (F, "FMQ0920-3", "GUANTES ESTERILES N°. 7 LATEX", 13, 65000),
            (F, "FMQ0919-3", "GUANTES ESTERILES N°. 7.5 LATEX", 13, 65000),
        ]
        servicios = bot.servicios_de_la_factura(_dgh(lineas)[F])

        def cuales(nombre):
            return {
                s.codigo for s in bot.servicios_del_item(nombre, servicios, bot.GRUPO_MATERIALES)[0]
            }

        assert cuales("EQUIPO DE VENOCLISIS") == {"FMQ0164"}
        assert cuales("CATETER PARA EMBOLECTOMIA FOGARTY") == {"FMQ0149"}
        assert cuales("GUANTES ESTERILES") == {"FMQ0920-3", "FMQ0919-3"}


class TestItemPorItem:
    def _lote(self, valor_grupo, detalle_items):
        filas = [
            _glosa(77705, "SE OBJETA MVC …", 9_000_000, valor_grupo, "MVC / tarifa medicamentos")
        ]
        return filas, [_item(1, 77705, *d) for d in detalle_items]

    def test_mvc_es_lo_facturado_menos_lo_que_reconoce_axa(self, tmp_path):
        filas, detalle = self._lote(
            1_000_000, [("SOLUCION SALINA 0.9 X100 ML", "SE OBJETA MVC", "Precio de mercado", 1300)]
        )
        filas_obj, _, _, _ = _armar(tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False)
        (f,) = filas_obj
        assert f["SLNSERPRO"] == "29523-3"
        assert f["CROVALOBJ"] == 129500 - 37 * 1300
        assert f["CRNCONOBJ"] == "TA0701"

    def test_lo_no_pertinente_va_por_el_valor_completo(self, tmp_path):
        filas, detalle = self._lote(
            1_000_000, [("PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None)]
        )
        (f,), _, _, _ = _armar(tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False)
        assert f["CROVALOBJ"] == 77700 and f["CRNCONOBJ"] == "CL0701"

    def test_el_mismo_producto_con_dos_codigos_se_reparte_entre_los_dos(self, tmp_path):
        filas, detalle = self._lote(
            1_000_000, [("DIPIRONA SODICA 2.5G/5ML AMPOLLA", "SE OBJETA MVC", "Termómetro", 700)]
        )
        filas_obj, _, _, _ = _armar(tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False)
        assert _por_codigo(filas_obj) == {
            "20007276-2": 6800 - 4 * 700,
            "19993029-4": 5100 - 3 * 700,
        }

    def test_si_axa_reconoce_mas_de_lo_facturado_no_queda_glosa(self, tmp_path):
        filas, detalle = self._lote(
            1_000_000, [("TRAMADOL CLORHIDRATO 100MG", "SE OBJETA MVC", "Termómetro", 1000)]
        )
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False)
        assert filas_obj == []
        assert any("no queda glosa" in t["aviso"] for t in trazas)

    def test_un_item_que_no_esta_en_el_dgh_no_se_inventa(self, tmp_path):
        filas, detalle = self._lote(
            1_000_000, [("IOHEXOL 300MG I/M SOLUCION INY", "SE OBJETA MVC", "Termómetro", 90000)]
        )
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False)
        assert filas_obj == []
        assert any("no está en el DGH" in t["aviso"] for t in trazas)

    def test_lo_que_axa_glosa_de_mas_no_se_carga_y_se_dice(self, tmp_path):
        filas, detalle = self._lote(
            1_000_000, [("PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None)]
        )
        filas_obj, trazas, avisos, _ = _armar(
            tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False
        )
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 77700
        resto = [t for t in trazas if t["confianza"] == "SIN CRUCE" and t["valor"]]
        assert [t["valor"] for t in resto] == [1_000_000 - 77700]
        assert "NO VA EN EL ARCHIVO" in resto[0]["aviso"]
        assert any("NO CUADRA por $922.300" in a for a in avisos)

    def test_si_los_items_dan_mas_que_la_glosa_se_rebaja_sin_perder_un_peso(self, tmp_path):
        filas, detalle = self._lote(
            50_000,
            [
                ("PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None),
                ("HEPARINA SODICA 5.000 UI/ML", "SE OBJETA MVC", "Termómetro", 3538),
            ],
        )
        filas_obj, trazas, avisos, _ = _armar(
            tmp_path, filas, _MEDICAMENTOS, detalle, cuadrar=False
        )
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 50_000
        assert not any(t["confianza"] == "SIN CRUCE" and t["valor"] for t in trazas)
        assert any("cuadra" in a for a in avisos)

    def test_el_art_49_de_materiales(self, tmp_path):
        filas = [
            _glosa(
                77702,
                "NO ES PERTINENTE EL PAGO …",
                9_000_000,
                100_000,
                "Pertinencia y MVC – materiales",
            )
        ]
        detalle = [
            _item(1, 77702, "GUANTES ESTERILES", "NO ES PERTINENTE EL PAGO",
                  "Art. 49 Decreto 2423 – derechos de sala de cirugía", None),
        ]  # fmt: skip
        lineas = [
            (F, "FMQ0920-3", "GUANTES ESTERILES N°. 7 LATEX", 13, 65000),
            (F, "FMQ0919-3", "GUANTES ESTERILES N°. 7.5 LATEX", 13, 65000),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle)
        # Los guantes valen $130.000 y AXA glosó $100.000: se rebaja en proporción.
        assert _por_codigo(filas_obj) == {"FMQ0920-3": 50000, "FMQ0919-3": 50000}
        assert {f["CRNCONOBJ"] for f in filas_obj} == {"FA0502"}
        assert all("rebajado en proporción" in t["aviso"] for t in trazas)


# ─── Las reglas fijas del formato ────────────────────────────────────────────


class TestReglasFijas:
    def _lote(self, tmp_path):
        filas = [
            _glosa(39118, _CAPSULORRAFIA, 54100, 54100, "Incluido en procedimiento principal"),
            _glosa(14330, _CAPSULORRAFIA, 326300, 326300, "Incluido en procedimiento principal"),
            _glosa(21722, "TAC 3D NO APORTA", 2217000, 2217000, "Pertinencia – TAC 3D"),
            _glosa(39140, _ART_75, 174800, 174800, "Incluido en honorarios (Art. 75)", factura=F2),
        ]
        lineas = [
            (F, "831207A", "CAPSULORRAFIA DE CADERA", 1, 380400, "831207"),
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                2,
                2217000,
                "879910",
            ),
            (F2, "890426", "INTERCONSULTA POR ESPECIALISTA EN ANESTESIOLOGIA", 1, 87400, "890426"),
            (F2, "890435", "INTERCONSULTA POR ESPECIALISTA EN CIRUGIA GENERAL", 1, 87400, "890435"),
        ]
        return _armar(tmp_path, filas, lineas)

    def test_las_reglas_del_area(self, tmp_path):
        filas_obj, _, _, servicios = self._lote(tmp_path)
        revision = [
            {
                "factura": f["CRNCXC"],
                "slnserpro": f["SLNSERPRO"],
                "ctncencos": f["CTNCENCOS"],
                "crotipobj": f["CROTIPOBJ"],
                "codigo_glosa": f["CRNCONOBJ"],
                "valor": f["CROVALOBJ"],
            }
            for f in filas_obj
        ]
        assert cd.verificar_reglas(revision, servicios) == []
        assert cd.avisos_de_valor(revision, servicios) == []
        # Sin los códigos SOAT de AXA, la regla vería el SOAT como inventado.
        solo_dgh = {f: [x for x in ls if x.codigo not in {"39118", "14330", "21722", "39140"}]
                    for f, ls in servicios.items()}  # fmt: skip
        assert any("SLNSERPRO" in x for x in cd.verificar_reglas(revision, solo_dgh))
        assert all(f["SLNSERPRO"] for f in filas_obj)
        assert all(f["CTNCENCOS"] == "" for f in filas_obj)

    def test_crotipobj_y_cdconsec_por_factura(self, tmp_path):
        filas_obj, _, _, _ = self._lote(tmp_path)
        por_factura = defaultdict(set)
        for f in filas_obj:
            por_factura[f["CRNCXC"]].add((f["CDCONSEC"], f["CROTIPOBJ"]))
        assert por_factura[F] == {("1", 2)}, "FA5802 con CL0801 es MIXTA"
        assert por_factura[F2] == {("2", 0)}, "sólo FA0202 es ADMINISTRATIVA"

    def test_crdobserv_dice_su_codigo_y_su_valor(self, tmp_path):
        filas_obj, _, _, _ = self._lote(tmp_path)
        for f in filas_obj:
            assert f["CRDOBSERV"].startswith(f"{f['CRNCONOBJ']} ")
            assert f["CRDOBSERV"].endswith(f"${f['CROVALOBJ']}")

    def test_la_fecha_es_la_del_cargue(self, tmp_path):
        filas_obj, _, _, _ = self._lote(tmp_path)
        assert {(f["CDFECDOC"], f["CROFECOBJ"]) for f in filas_obj} == {(_FECHA, _FECHA)}


# ─── Los avisos del lote ─────────────────────────────────────────────────────


class TestAvisosDelLote:
    def test_cuando_todo_cabe_dice_que_cuadra_y_el_porque_de_los_codigos(self, tmp_path):
        filas = [_glosa(21722, "TAC 3D", 2217000, 2217000, "Pertinencia – TAC 3D")]
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                2,
                2217000,
                "879910",
            )
        ]
        _, _, avisos, _ = _armar(tmp_path, filas, lineas)
        assert any(a.endswith("cuadra.") for a in avisos)
        assert any("19-10-2026" in a for a in avisos)
        assert any("código SOAT que nombra AXA" in a and "P-80" in a for a in avisos)

    def test_cobrado_menos_liquidado_que_no_da_la_glosa_se_avisa(self, tmp_path):
        filas = [_glosa(21722, "TAC 3D", 2217000, 2000000, "Pertinencia – TAC 3D", liquidado=0)]
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                2,
                2217000,
                "879910",
            )
        ]
        _, _, avisos, _ = _armar(tmp_path, filas, lineas)
        assert any("no da la glosa" in a for a in avisos)


# ─── El export del DGH con «SERVICIO DGH» en singular ────────────────────────


@pytest.mark.parametrize("encabezado", ["SERVICIO DGH", "SERVICIOS FACTURADOS DGH"])
def test_el_export_con_otro_nombre_de_columna_conserva_el_sufijo(tmp_path, encabezado):
    """El export de AXA del 19-10 trae «SERVICIO DGH»; el de SALUD TOTAL del
    13-10, «SERVICIOS FACTURADOS DGH». Sin el alias, el lector se iba por el
    CUPS y escribía 831207 donde el DGH tiene 831207A: el 13-10 DGH rechazó así
    15 renglones de SALUD TOTAL («la cuenta por cobrar no tiene asociado el
    servicio»)."""
    wb = openpyxl.Workbook()
    wb.active.append(
        [encabezado, "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS", "DESCRIPCION CUPS",
         "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO", "SALDO_FACT"]
    )  # fmt: skip
    wb.active.append(["831207A", "CAPSULORRAFIA DE CADERA", "831207", "", None, F, 1, 380400, 1])
    ruta = tmp_path / "dgh.xlsx"
    wb.save(str(ruta))
    avisos: list[str] = []
    (linea,) = cd.leer_servicios_dgh(ruta, avisar=avisos.append)[F]
    assert linea.codigo == "831207A"
    assert not avisos, "no debe avisar que se usará el CUPS"


# ─── Lo que encontró la revisión en contra (19-10-2026) ──────────────────────
#
# Cuatro revisores corrieron el bot con lotes armados a propósito. El lote real
# salió bien, pero estas fallas habrían aparecido en el próximo lote de AXA.


def _todo(filas_obj, trazas):
    """(lo que va al archivo, lo que no va) en pesos."""
    va = sum(f["CROVALOBJ"] for f in filas_obj)
    no_va = sum(t["valor"] for t in trazas if t["confianza"] == "SIN CRUCE")
    return va, no_va


class TestUnItemQueNoEstaNoCaeEnOtroProducto:
    """Si las cifras de AXA no están en el nombre del DGH, es otro producto; y
    si varios productos distintos empatan, no se adivina."""

    @pytest.mark.parametrize(
        ("item", "grupo", "lineas"),
        [
            ("TRAMADOL 50 MG AMPOLLA", "M", [("T100", "TRAMADOL AMP X 100 MG/2 ML", 3, 2400)]),
            ("SOLUCION SALINA 0.9 X250 ML", "M", [("S100", "SOLUCION SALINA NORMAL BOLSA X 100 ML", 4, 14000),
                                                  ("S500", "SOLUCION SALINA NORMAL BOLSA X 500 ML", 4, 14000)]),
            ("OMEPRAZOL 20 MG CAPSUL", "M", [("O40", "OMEPRAZOL AMP X 40 MG", 3, 16200)]),
            ("LACTATO RINGER BOLSA X 1000ML", "M", [("L500", "SOLUCION LACTATO DE RINGER BOLSA X 500ML", 4, 16800)]),
            ("HEPARINA SODICA 5.000 UI/ML", "M", [("ENX", "HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA AMP X 40MG/0.4ML", 10, 139780)]),
            ("AGUA ESTERIL 500ML", "M", [("AO", "AGUA OXIGENADA FRASCO X 120ML", 2, 9000)]),
            ("CATETER PARA EMBOLECTOMIA FOGARTY", "X", [("C18", "CATETER INTRAVENOSO 18", 2, 11600),
                                                        ("C20", "CATETER INTRAVENOSO 20", 1, 5800)]),
            ("EQUIPO DE VENOCLISIS", "X", [("EXT", "EQUIPO EXTENSION DE ANESTESIA", 1, 8000),
                                           ("BOM", "EQUIPO DE BOMBA DE INFUSION", 3, 128400)]),
            ("AGUJA", "X", [("A18", "AGUJA DESECHABLE NO. 18 X 1 PULGADA", 4, 800),
                            ("STI", "AGUJA STIMUPLEX 22G X80MM CANULA BISEL", 1, 63396)]),
        ],
    )  # fmt: skip
    def test_no_se_carga(self, item, grupo, lineas):
        g = bot.GRUPO_MEDICAMENTOS if grupo == "M" else bot.GRUPO_MATERIALES
        servicios = bot.servicios_de_la_factura(_dgh([(F, *x) for x in lineas])[F])
        suyos, _, _ = bot.servicios_del_item(item, servicios, g)
        assert suyos == []

    def test_el_empate_queda_en_revisar_sin_cargarse(self, tmp_path):
        filas = [_glosa(77702, "…", 9_000_000, 500_000, "Pertinencia y MVC – materiales")]
        detalle = [_item(1, 77702, "CATETER PARA EMBOLECTOMIA FOGARTY", "NO ES PERTINENTE EL PAGO",
                         "Pertinencia", None)]  # fmt: skip
        lineas = [
            (F, "C18", "CATETER INTRAVENOSO 18", 2, 11600),
            (F, "C20", "CATETER INTRAVENOSO 20", 1, 5800),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle, cuadrar=False)
        assert filas_obj == []
        assert any("No se adivina" in t["aviso"] for t in trazas)

    def test_el_que_no_esta_trae_la_pista_de_lo_mas_parecido(self, tmp_path):
        filas = [_glosa(77705, "…", 9_000_000, 500_000, "MVC medicamentos")]
        detalle = [
            _item(1, 77705, "IOHEXOL 300MG I/M SOLUCION INY", "SE OBJETA MVC", "Termómetro", 90000)
        ]
        lineas = [(F, "224249-2", "IOBITRIDOL 300MG/50ML (XENETIX)", 2, 206000)]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle, cuadrar=False)
        assert filas_obj == []
        (t,) = [t for t in trazas if "IOHEXOL" in t["desc_entidad"]]
        assert "no está en el DGH" in t["aviso"] and "224249-2 IOBITRIDOL" in t["aviso"]


class TestElCupoPrimeroParaLoSeguro:
    def test_un_renglon_dudoso_no_le_quita_el_cupo_a_uno_seguro(self, tmp_path):
        """El renglón dudoso viene primero en el archivo y vale lo mismo que la
        placa, pero el seguro (la placa por su nombre) se queda con ella; el
        dudoso se completa con otra OPF, marcado."""
        filas = [
            _glosa(777100, "SOBRECOSTO MERCADO", 4110700, 1000000, "Sobrecosto mercado – OPF",
                   desc="MATERIAL DE OSTEOSINTESIS"),
            _glosa(777100, "SOBRECOSTO MERCADO", 4110700, 4110700, "Sobrecosto mercado – OPF",
                   desc="PLACA DE RECONSTRUCCION ACETABULAR RECTA BAJO PERFIL"),
        ]  # fmt: skip
        lineas = [
            (F, "FMO00974", "PLACA DE RECONSTRUCCION ACETABULAR RECTA BAJO PERFIL", 1, 4110700),
            (F, "FMO01753", "TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO", 4, 3774400),
            (F, "890701", "CONSULTA DE CONTROL", 1, 9000000, "890701"),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas)
        assert _por_codigo(filas_obj) == {"FMO00974": 4110700, "FMO01753": 1000000}
        assert _todo(filas_obj, trazas) == (5110700, 0)

    def test_lo_que_no_es_seguro_siempre_va_a_revisar(self, tmp_path):
        filas = [
            _glosa(
                99999,
                "NO ES PERTINENTE EL PROCEDIMIENTO",
                50000,
                50000,
                "Pertinencia – procedimiento",
            ),
            _glosa(21722, "TAC 3D NO APORTA", 50000, 50000, "Pertinencia – TAC 3D"),
        ]
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                1,
                50000,
                "879910",
            ),
            (F, "890701", "CONSULTA DE CONTROL", 1, 200000, "890701"),
        ]
        _, trazas, _, _ = _armar(tmp_path, filas, lineas)
        assert all(t["aviso"] for t in trazas if t["confianza"] in ("MEDIA", "BAJA"))


class TestLosPedazosNoLeGananAUnCruceExacto:
    def test_los_laboratorios_van_cada_uno_a_lo_suyo(self, tmp_path):
        """Los dos laboratorios tienen el mismo texto y suman lo que vale la
        transfusión, pero cada uno cruza exacto por sí solo."""
        texto = "NO ES PERTINENTE COBRO DE LABORATORIOS TRANSFUSION SANGUINEA YA QUE HB 11.1"
        filas = [
            _glosa(19509, texto, 48400, 48400, "Pertinencia – laboratorios"),
            _glosa(19261, texto, 34000, 34000, "Pertinencia – laboratorios"),
        ]
        lineas = [
            (F, "911015", "HEMOCLASIFICACION SISTEMA RH [ANTIGENO RH D] POR MICROTECNICA", 1, 48400, "911015"),
            (F, "911003", "ANTICUERPOS IRREGULARES DETECCION (COOMBS INDIRECTO)", 1, 34000, "911003"),
            (F, "912004", "TRANSFUSION DE GLOBULOS ROJOS", 1, 82400, "912004"),
        ]  # fmt: skip
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas)
        assert [f["SLNSERPRO"] for f in filas_obj] == ["19509", "19261"]
        assert "912004" not in " ".join(t["motivos"] for t in trazas)

    def test_los_pedazos_van_detras_de_un_cruce_exacto(self, tmp_path):
        """Revisión del 19-10: dos renglones con el mismo texto suman lo que vale
        la placa y vienen primero en el archivo; el renglón que es la placa
        por su nombre y su valor se queda con ella, no importa el orden."""
        texto = "SOBRECOSTO DE LA PLACA ACETABULAR"
        filas = [
            _glosa(777100, texto, 30000, 30000, "Sobrecosto mercado – OPF"),
            _glosa(777100, texto, 20000, 20000, "Sobrecosto mercado – OPF"),
            _glosa(777100, "SOBRECOSTO MERCADO", 50000, 50000, "Sobrecosto mercado – OPF",
                   desc="PLACA DE RECONSTRUCCION ACETABULAR RECTA BAJO PERFIL"),
        ]  # fmt: skip
        lineas = [
            (F, "FMO00974", "PLACA DE RECONSTRUCCION ACETABULAR RECTA BAJO PERFIL", 1, 50000),
            (F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 200000),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas)
        placa = [f for f in filas_obj if f["SLNSERPRO"] == "FMO00974"]
        assert [f["CROVALOBJ"] for f in placa] == [50000]
        assert placa[0]["CRDOBSERV"].startswith("TA0601 PLACA")
        assert _todo(filas_obj, trazas) == (100000, 0)

    def test_la_placa_y_los_tornillos_no_se_juntan_por_casualidad(self, tmp_path):
        filas = [
            _glosa(777100, "SOBRECOSTO MERCADO", 4110700, 1235700, "Sobrecosto mercado – OPF",
                   desc="PLACA DE RECONSTRUCCION ACETABULAR RECTA BAJO PERFIL"),
            _glosa(777100, "SOBRECOSTO MERCADO", 3774400, 2626400, "Sobrecosto mercado – OPF",
                   desc="TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO"),
        ]  # fmt: skip
        lineas = [
            (F, "FMO00974", "PLACA DE RECONSTRUCCION ACETABULAR RECTA BAJO PERFIL", 1, 4110700),
            (F, "FMO01753", "TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO", 4, 3774400),
            (F, "795301A", "REDUCCION ABIERTA DE FRACTURA DE ACETABULO", 1, 7885100),
        ]
        filas_obj, _, _, _ = _armar(tmp_path, filas, lineas)
        assert [f["SLNSERPRO"] for f in filas_obj] == ["FMO00974", "FMO01753"]


class TestNiUnPesoDeMasNiDeMenos:
    def _lote(self, valor, items):
        filas = [_glosa(77705, "…", 9_000_000, valor, "MVC medicamentos")]
        return filas, [_item(1, 77705, *i) for i in items]

    def test_al_rebajar_ningun_item_pasa_su_propia_glosa(self, tmp_path):
        filas, detalle = self._lote(
            4000,
            [
                ("PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None),
                ("MORFINA 10 MG SOLUCION INYECTABLE", "SE OBJETA MVC", "Termómetro", 750),
            ],
        )
        lineas = [
            (F, "PAR", "PARACETAMOL (ACETAMINOFEN) 1G/100ML", 1, 1000),
            (F, "MOR", "MORFINA CLORHIDRATO AMP X 10 MG/ML", 10, 10000),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle, cuadrar=False)
        por = _por_codigo(filas_obj)
        assert por["PAR"] <= 1000 and por["MOR"] <= 10000 - 750 * 10
        assert sum(por.values()) == 3500, "los ítems dan $3.500: no se rebaja nada"

    def test_la_rebaja_en_proporcion_no_pierde_ni_crea_un_peso(self, tmp_path):
        filas, detalle = self._lote(
            1000,
            [
                ("PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None),
                ("DIPIRONA", "NO ES PERTINENTE PAGO", "Pertinencia", None),
                ("MORFINA", "NO ES PERTINENTE PAGO", "Pertinencia", None),
            ],
        )
        lineas = [
            (F, "PAR", "PARACETAMOL 1G", 1, 1000),
            (F, "DIP", "DIPIRONA SODICA AMP", 1, 1000),
            (F, "MOR", "MORFINA CLORHIDRATO AMP", 1, 1000),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle)
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 1000
        en_el_reporte = sum(t["valor"] for t in trazas if t["confianza"] != "SIN CRUCE")
        assert en_el_reporte == 1000, "el reporte de cruce suma lo mismo que el archivo"

    def test_lo_que_no_cabe_no_se_cuenta_dos_veces(self, tmp_path):
        filas, detalle = self._lote(
            100_000,
            [
                ("MORFINA 10 MG", "SE OBJETA MVC", "Termómetro", 1800),
                ("MORFINA", "NO ES PERTINENTE PAGO", "Pertinencia", None),
            ],
        )
        lineas = [(F, "MOR", "MORFINA CLORHIDRATO AMP X 10 MG/ML", 10, 30000)]
        filas_obj, trazas, avisos, _ = _armar(tmp_path, filas, lineas, detalle)
        va, no_va = _todo(filas_obj, trazas)
        assert va == 30000 and va + no_va == 100_000
        assert any("NO CUADRA por $70.000" in a for a in avisos)


class TestLecturaRobusta:
    def test_el_total_del_pie_con_la_factura_repetida_no_entra(self, tmp_path):
        filas = [
            _glosa(21722, "TAC 3D", 50000, 50000, "Pertinencia – TAC 3D"),
            [F, None, None, "TOTAL", None, 50000, 0, None, 50000],
        ]
        omitidos: list[dict] = []
        objeciones = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas), omitidos=omitidos)
        assert len(objeciones) == 1 and omitidos[0]["motivo"] == cd.OMITIDO_TOTAL

    def test_con_dos_facturas_un_item_con_la_linea_mala_no_se_pega_a_ciegas(self, tmp_path):
        filas = [
            _glosa(77705, "…", 9_000_000, 100_000, "MVC medicamentos"),
            _glosa(77705, "…", 9_000_000, 100_000, "MVC medicamentos", factura=F2),
        ]
        detalle = [_item(9, 77705, "MORFINA 10 MG", "SE OBJETA MVC", "Termómetro", 1800)]
        objeciones = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas, detalle))
        assert all(o["items"] == [] or o["items"][0].get("de") == "TEXTO" for o in objeciones)
        avisos = bot.avisos_del_lote(objeciones, [], [])
        assert any("no se pudieron pegar" in a and "MORFINA" in a for a in avisos)

    def test_un_item_sin_codigo_no_se_pega_a_un_renglon_que_no_es_de_grupo(self, tmp_path):
        filas = [
            _glosa(39118, _CAPSULORRAFIA, 54100, 54100, "Incluido en procedimiento principal"),
            _glosa(77705, "…", 9_000_000, 100_000, "MVC medicamentos"),
        ]
        detalle = [_item(1, None, "MORFINA 10 MG", "SE OBJETA MVC", "Termómetro", 1800)]
        o1, _ = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas, detalle))
        assert o1["items"] == []

    def test_la_hoja_de_items_con_otros_nombres_se_lee(self, tmp_path):
        ruta = _crear(
            tmp_path / "g.xlsx", [_glosa(77705, "…", 9_000_000, 100_000, "MVC medicamentos")]
        )
        wb = openpyxl.load_workbook(str(ruta))
        ws = wb.create_sheet("ITEMS")
        ws.append(["Línea", "Nombre del ítem (según AXA)", "Qué objeta AXA",
                   "Valor reconocido por AXA (tarifa SOAT)"])  # fmt: skip
        ws.append([1, "MORFINA 10 MG", "SE OBJETA MVC", 1800])
        wb.save(str(ruta))
        (o,) = bot.leer_axa(ruta)
        assert [(i["item"], i["reconocido"]) for i in o["items"]] == [("MORFINA 10 MG", 1800)]

    def test_el_codigo_de_glosa_que_trae_el_archivo_va_limpio(self, tmp_path):
        assert bot.codigo_limpio("CL08 01 PERTINENCIA-APOYO DX") == "CL0801"
        assert bot.codigo_limpio("N/A") == ""
        wb = openpyxl.Workbook()
        wb.active.title = "GLOSA"
        wb.active.append([*_GLOSA, "Código glosa"])
        wb.active.append([*_glosa(21722, "TAC", 100, 100, "Pertinencia – TAC"), "N/A"])
        ruta = tmp_path / "g.xlsx"
        wb.save(str(ruta))
        (o,) = bot.leer_axa(ruta)
        assert o["codigo"] == "" and "no es un código" in o["avisos_lectura"][0]

    def test_un_codigo_soat_con_decimal_se_lee_entero(self):
        assert bot._codigo_de_celda(39140.0) == "39140"
        assert bot._codigo_de_celda(777100) == "777100"

    def test_una_causal_que_menciona_insumos_no_vuelve_grupo_al_renglon(self, tmp_path):
        filas = [_glosa(21722, "TAC 3D NO APORTA", 50000, 50000,
                        "Pertinencia – TAC 3D sin hallazgos (incluye medio de contraste e insumos)")]  # fmt: skip
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                1,
                50000,
                "879910",
            )
        ]
        filas_obj, _, _, _ = _armar(tmp_path, filas, lineas)
        assert [(f["SLNSERPRO"], f["CROVALOBJ"]) for f in filas_obj] == [("21722", 50000)]

    def test_un_renglon_con_glosa_en_cero_queda_en_el_reporte(self, tmp_path):
        filas = [_glosa(21722, "TAC 3D", 50000, 0, "Pertinencia – TAC 3D", liquidado=50000)]
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                1,
                50000,
                "879910",
            )
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas)
        assert filas_obj == [] and "$0" in trazas[0]["aviso"]

    def test_el_texto_sin_hoja_detalle_lee_el_nombre_entero(self):
        texto = (
            "NO ES PERTINENTE PAGO DE ACIDO TRANEXAMICO YA QUE NO HAY SANGRADO\n"
            "SE OBJETA EL COBRO DE PROTESIS VASCULAR BIFURCADA POR FALTA DE PERTINENCIA\n"
            "NO ES PERTINENTE EL PAGO, YA QUE SE EVIDENCIA ART 49 DECRETO 2423 … AUNQUE ESTOS NO "
            "SEAN REUTILIZABLES BOLSA RECOLECTORA DE ORINA ADULTO,ELECTRODO ECG ADULTO"
        )
        assert [i["item"] for i in bot.items_del_texto(texto)] == [
            "ACIDO TRANEXAMICO",
            "PROTESIS VASCULAR BIFURCADA",
            "BOLSA RECOLECTORA DE ORINA ADULTO",
            "ELECTRODO ECG ADULTO",
        ]


class TestNingunaCausalNuevaRecibeCodigo:
    @pytest.mark.parametrize(
        ("tipo", "obs"),
        [
            ("Pertinencia – estancia en UCI no justificada", ""),
            ("", "NO ES PERTINENTE LA INTERCONSULTA POR PSIQUIATRIA"),
            ("", "NO ES PERTINENTE EL TRASLADO EN AMBULANCIA"),
            ("Sobrecosto – honorarios de anestesiología", ""),
            # La de la consulta («…EL VALOR DE LA CONSULTA») ya tiene código:
            # TA0201, Yesid 25-11-2026 (test_axa_la_liquidacion_en_pdf.py).
            ("", "SE AJUSTA A TARIFA SOAT EL VALOR DEL TRASLADO"),
        ],
    )
    def test_queda_sin_codigo(self, tipo, obs):
        o = {"tipo": tipo, "observacion": obs, "soat": "38110", "codigo": "", "descripcion": ""}
        assert bot.codigo_de_glosa(o) == ("", "")

    def test_la_neurolisis_sin_causal_de_trabajo_sigue_siendo_cirugia(self):
        """El texto de AXA dice «NO SE APORTAN… IMÁGENES DIAGNÓSTICAS»: eso es lo
        que faltó, no lo que se objeta."""
        obs = (
            "NO ES PERTINENTE EL COBRO DE LOS PROCEDIMIENTOS DE NEUROLISIS, YA QUE NO SE EVIDENCIA "
            "EN LA HISTORIA CLÍNICA. NO SE APORTAN AYUDAS DIAGNÓSTICAS IMÁGENES DIAGNÓSTICAS"
        )
        o = {"tipo": "", "observacion": obs, "soat": "39106", "codigo": ""}
        assert bot.codigo_de_glosa(o)[0] == "CL5801"

    def test_la_urgencia_reliquidada_a_otra_tarifa_es_pertinencia(self):
        o = {"tipo": "Pertinencia – consulta de urgencias (reliquida a tarifa 39141)",
             "observacion": "", "soat": "39145", "codigo": ""}  # fmt: skip
        assert bot.codigo_de_glosa(o)[0] == "CL5301"

    def test_un_material_solo_en_su_renglon_va_con_el_codigo_de_su_item(self):
        o = {"tipo": "", "observacion": "NO ES PERTINENTE EL PAGO, ART 49 DECRETO 2423 DERECHOS DE SALA",
             "soat": "77702", "codigo": "", "descripcion": "GUANTES ESTERILES"}  # fmt: skip
        assert bot.codigo_de_glosa(o)[0] == "FA0502"

    @pytest.mark.parametrize(
        ("item", "causa"),
        [
            ({"que": "NO ES PERTINENTE PAGO", "texto": "PARACETAMOL, NO ESTA INCLUIDO EN EL ESCALONAMIENTO"},
             "PERTINENCIA"),
            ({"que": "NO ES PERTINENTE EL PAGO", "referencia": "Artículo 49 Decreto 2423"}, "SALA"),
            ({"que": "SE OBJETA MAYOR VALOR COBRADO", "reconocido": 1920}, "MVC"),
            ({"que": "OTRA COSA"}, ""),
        ],
    )  # fmt: skip
    def test_la_causa_de_cada_item(self, item, causa):
        assert bot.causa_del_item(item) == causa

    def test_un_item_sin_causa_no_se_carga(self):
        s = bot.servicios_de_la_factura(_dgh([(F, "MOR", "MORFINA", 1, 1000)])[F])["MOR"]
        assert bot.glosa_del_item({"que": "OTRA COSA"}, s)[0] == 0


class TestAvisosNuevos:
    def test_el_export_del_dgh_que_no_suma_la_factura_se_avisa(self, tmp_path):
        filas = [_glosa(21722, "TAC 3D", 50000, 50000, "Pertinencia – TAC 3D")]
        lineas = [
            (
                F,
                "879910",
                "TOMOGRAFIA COMPUTADA EN RECONSTRUCCION TRIDIMENSIONAL",
                1,
                50000,
                "879910",
            ),
            (F, "890701", "CONSULTA", 1, 40_000_000, "890701"),
        ]
        _, _, avisos, _ = _armar(tmp_path, filas, lineas)
        assert any("VR ENT" in a and "$36.749.788" in a for a in avisos)

    def test_crdobserv_separa_el_precio_de_axa_del_valor(self):
        texto = "SE OBJETA MVC EN CATETER SE RECONOCE A PRECIO DE TERMOMETRO MINSALUD $ 90.000"
        assert bot.construir_crdobserv("TA0601", "CATETER", texto, 566800).endswith(
            "90.000 $566800"
        )
        assert bot.construir_crdobserv("CL0801", "TAC", "NO APORTA", 100).endswith("NO APORTA$100")


class TestHastaElTotalDeAXA:
    """19-10-2026, Yesid: «la glosa está por $23.595.888 y el archivo que usted
    me entregó da menos». Lo que AXA glosa de más se completa con servicios de
    la misma factura que tengan cupo, sin pasar el cupo de ninguno, en BAJA y
    en REVISAR."""

    def _lote(self, tmp_path, cuadrar=True):
        filas = [_glosa(77705, "…", 9_000_000, 100_000, "MVC medicamentos")]
        detalle = [_item(1, 77705, "PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None)]
        lineas = [
            (F, "20208549-1", "PARACETAMOL (ACETAMINOFEN) 1G/100ML", 1, 30000),
            (F, "19993923-15", "METOCLOPRAMIDA AMP X 10MG/2ML", 10, 20000),
            (F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 40000),
            (F, "FMQ0164", "EQUIPO MACROGOTEO VENOCLISIS", 1, 30000),
            (F, "890701", "CONSULTA DE URGENCIAS", 1, 90000),
        ]
        return _armar(tmp_path, filas, lineas, detalle, cuadrar=cuadrar)

    def test_el_archivo_cuadra_con_lo_que_glosa_axa(self, tmp_path):
        filas_obj, trazas, avisos, servicios = self._lote(tmp_path)
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 100_000
        assert any(a.endswith("cuadra.") for a in avisos)
        assert any("se completaron en servicios de la factura" in a for a in avisos)

    def test_primero_su_clase_y_nunca_pasa_el_cupo(self, tmp_path):
        filas_obj, _, _, _ = self._lote(tmp_path)
        por = _por_codigo(filas_obj)
        # 30.000 del ítem, 20.000 del otro medicamento, y lo demás en los
        # materiales, sin pasar lo que vale cada uno. La consulta no: en la
        # cuenta de AXA va por el SOAT (P-80) y no hay código aprobado para
        # completar ahí lo de los medicamentos.
        assert por["20208549-1"] == 30000 and por["19993923-15"] == 20000
        assert por["FMQ0158"] == 40000 and por["FMQ0164"] == 10000
        assert "890701" not in por and sum(por.values()) == 100_000

    def test_cada_clase_lleva_el_codigo_aprobado_de_su_clase(self, tmp_path):
        """Revisión del 19-10: el resto de los medicamentos que cayó en
        materiales llevaba el código de los medicamentos."""
        filas_obj, _, _, _ = self._lote(tmp_path)
        codigos = {f["SLNSERPRO"]: f["CRNCONOBJ"] for f in filas_obj}
        assert codigos == {"20208549-1": "CL0701", "19993923-15": "CL0701",
                           "FMQ0158": "CL0601", "FMQ0164": "CL0601"}  # fmt: skip

    def test_lo_completado_va_en_baja_y_a_revisar(self, tmp_path):
        _, trazas, _, _ = self._lote(tmp_path)
        completados = [t for t in trazas if t["aviso"].startswith("completado para que")]
        assert completados and all(t["confianza"] == "BAJA" for t in completados)
        assert sum(t["valor"] for t in completados) == 70_000

    def test_sin_cuadrar_queda_como_no_cuadra(self, tmp_path):
        filas_obj, trazas, avisos, _ = self._lote(tmp_path, cuadrar=False)
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 30000
        assert any("NO CUADRA por $70.000" in a for a in avisos)

    def test_si_la_factura_no_tiene_cupo_lo_que_falta_se_dice(self, tmp_path):
        filas = [_glosa(77705, "…", 9_000_000, 100_000, "MVC medicamentos")]
        detalle = [_item(1, 77705, "PARACETAMOL", "NO ES PERTINENTE PAGO", "Pertinencia", None)]
        lineas = [(F, "20208549-1", "PARACETAMOL (ACETAMINOFEN) 1G/100ML", 1, 30000)]
        filas_obj, trazas, avisos, _ = _armar(tmp_path, filas, lineas, detalle)
        va, no_va = _todo(filas_obj, trazas)
        assert va == 30000 and va + no_va == 100_000
        assert any("NO CUADRA por $70.000" in a for a in avisos)


# ─── Lo que contestó DGH al primer cargue (19-10-2026) ──────────────────────
#
# 54 de 172 renglones con error, ninguno de valor:
# - los 19 de procedimientos: «la cuenta por cobrar no tiene asociado el
#   servicio» con el código del DGH (831207A, 042313, 879910…). La cuenta de
#   AXA los tiene por el SOAT (P-80).
# - 35 de medicamentos y materiales: el código está en el export, pero DGH dice
#   que no está en la cuenta o que no se puede escoger. Esos no se vuelven a usar.


def _errores(tmp_path, renglones):
    """El OBJECIONES que se subió, con la columna MensajeValidacion de DGH."""
    wb = openpyxl.Workbook()
    wb.active.append([*bot.COLUMNAS_OBJECIONES, "MensajeValidacion"])
    for cxc, codigo, mensaje in renglones:
        fila = dict.fromkeys(bot.COLUMNAS_OBJECIONES, None)
        fila.update(CRNCXC=cxc, SLNSERPRO=codigo)
        wb.active.append([*fila.values(), mensaje])
    ruta = tmp_path / "errores.xlsx"
    wb.save(str(ruta))
    return ruta


_NO_ASOCIADO = (
    "Consecutivo (1), fila (20), cuenta por cobrar (HUS0000554411), servicio (20200408-1): la "
    "cuenta por cobrar no tiene asociado el servicio."
)
_NO_SELECCIONABLE = (
    "Consecutivo (1), fila (18), cuenta por cobrar (HUS0000554411), servicio (20197845-3): el "
    "servicio existe en la cuenta por cobrar, pero no se encontraron servicios seleccionables "
    "para la factura."
)


class TestLosErroresDelCargue:
    def test_lee_los_codigos_que_dgh_no_deja_usar(self, tmp_path):
        ruta = _errores(
            tmp_path,
            [
                (F, "20200408-1", _NO_ASOCIADO),
                (F, "20197845-3", _NO_SELECCIONABLE),
                (F, "20199295-2", None),
                (F, "FMQ0158", "El VALOR OBJECION no puede ser mayor al valor del servicio"),
            ],
        )
        assert bot.leer_rechazados([ruta]) == {F: {"20200408-1", "20197845-3"}}

    def test_un_archivo_que_no_es_de_errores_se_dice(self, tmp_path):
        wb = openpyxl.Workbook()
        wb.active.append(["FACTURA", "OTRA"])
        ruta = tmp_path / "x.xlsx"
        wb.save(str(ruta))
        with pytest.raises(ValueError, match="MensajeValidacion"):
            bot.leer_rechazados([ruta])

    def test_lo_rechazado_no_se_vuelve_a_usar_y_la_plata_se_completa(self, tmp_path):
        """El OMEPRAZOL viene con dos códigos y DGH no deja usar uno: el ítem
        va al otro, y lo que llevaba el rechazado se completa en otro
        medicamento con cupo, para que siga cuadrando."""
        filas = [_glosa(77705, "…", 9_000_000, 30000, "MVC medicamentos")]
        detalle = [_item(1, 77705, "OMEPRAZOL X 40MG", "SE OBJETA MVC", "Termómetro", 1000)]
        lineas = [
            (F, "20199295-2", "OMEPRAZOL AMP X 40 MG", 2, 10800),
            (F, "20200408-1", "OMEPRAZOL AMP X 40 MG", 2, 10800),
            (F, "20179476-1", "PROPOFOL AMP X 200MG/ 20ML", 1, 28300),
        ]
        filas_obj, trazas, _, _ = _armar(
            tmp_path, filas, lineas, detalle, rechazados={F: {"20200408-1"}}
        )
        por = _por_codigo(filas_obj)
        assert "20200408-1" not in por
        # El MVC del ítem (8.800) y, para cuadrar, primero lo que le queda a su
        # propio servicio (2.000) y después otro medicamento.
        assert por["20199295-2"] == 10800
        assert por["20179476-1"] == 30000 - 10800
        assert {f["CRNCONOBJ"] for f in filas_obj} == {"TA0701"}
        assert _todo(filas_obj, trazas) == (30000, 0)

    def test_el_mvc_que_cae_en_un_material_lleva_el_codigo_de_materiales(self, tmp_path):
        """El caso del lote real: el resto de un MVC de medicamentos que se
        completa en un material va con TA0601, no con TA0701."""
        filas = [_glosa(77705, "…", 9_000_000, 50000, "MVC medicamentos")]
        detalle = [_item(1, 77705, "MORFINA 10 MG", "SE OBJETA MVC", "Termómetro", 1000)]
        lineas = [
            (F, "20013906-1", "MORFINA CLORHIDRATO AMP X 10 MG/ML", 4, 12000),
            (F, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 42800),
            (F, "FMO00974", "PLACA DE RECONSTRUCCION ACETABULAR", 1, 100000),
        ]
        filas_obj, _, _, _ = _armar(tmp_path, filas, lineas, detalle)
        codigos = {(f["SLNSERPRO"], f["CRNCONOBJ"]) for f in filas_obj}
        assert ("20013906-1", "TA0701") in codigos and ("FMQ0158", "TA0601") in codigos
        assert not any(c == "TA0701" and s.startswith(("FMQ", "FMO")) for s, c in codigos)
        assert sum(f["CROVALOBJ"] for f in filas_obj) == 50000

    def test_sin_causa_conocida_no_se_completa_con_un_codigo_supuesto(self, tmp_path):
        """Revisión del 19-10: un grupo sin ítems y con una causal que no es de
        la lista se completaba con TA0701. Ahora no se completa: NO VA."""
        filas = [_glosa(77705, "SE OBJETA EL COBRO", 9_000_000, 50000, "Duplicidad terapéutica")]
        lineas = [(F, "20208549-1", "PARACETAMOL 1G/100ML", 1, 77700)]
        filas_obj, trazas, avisos, _ = _armar(tmp_path, filas, lineas)
        assert filas_obj == []
        assert _todo(filas_obj, trazas) == (0, 50000)
        assert any("NO CUADRA por $50.000" in a for a in avisos)

    def test_un_grupo_sin_items_con_causal_de_pertinencia_va_con_cl0701(self, tmp_path):
        filas = [_glosa(77705, "NO ES PERTINENTE", 9_000_000, 50000, "Pertinencia – medicamentos")]
        lineas = [(F, "20208549-1", "PARACETAMOL 1G/100ML", 1, 77700)]
        (f,), _, _, _ = _armar(tmp_path, filas, lineas)
        assert (f["SLNSERPRO"], f["CRNCONOBJ"], f["CROTIPOBJ"]) == ("20208549-1", "CL0701", 1)

    def test_donde_axa_reconoce_mas_de_lo_facturado_no_se_completa(self, tmp_path):
        """AXA dice que el TRAMADOL 100 lo reconoce a un precio mayor que el
        facturado: completar ahí sería contradecirla."""
        filas = [_glosa(77705, "…", 9_000_000, 20000, "MVC medicamentos")]
        detalle = [
            _item(1, 77705, "TRAMADOL CLORHIDRATO 100MG", "SE OBJETA MVC", "Termómetro", 5000),
            _item(1, 77705, "MORFINA 10 MG", "SE OBJETA MVC", "Termómetro", 1000),
        ]
        lineas = [
            (F, "20045072-4", "TRAMADOL AMP X 100 MG/2 ML", 3, 2400),
            (F, "20013906-1", "MORFINA CLORHIDRATO AMP X 10 MG/ML", 4, 12000),
            (F, "20179476-1", "PROPOFOL AMP X 200MG/ 20ML", 1, 28300),
        ]
        filas_obj, _, _, _ = _armar(tmp_path, filas, lineas, detalle)
        por = _por_codigo(filas_obj)
        assert "20045072-4" not in por
        assert por == {"20013906-1": 12000, "20179476-1": 8000}

    def test_una_glosa_negativa_no_desaparece(self, tmp_path):
        """Revisión del 19-10: la glosa negativa no quedaba en ninguna parte."""
        filas = [
            _glosa(21722, "TAC 3D", 50000, 50000, "Pertinencia – TAC 3D"),
            _glosa(21106, "RX", 10000, -5000, "Pertinencia – RX", liquidado=15000),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, [(F, "FMQ1", "GASA", 1, 1000)])
        assert [f["CROVALOBJ"] for f in filas_obj] == [50000]
        (t,) = [t for t in trazas if t["confianza"] == "SIN CRUCE"]
        assert t["valor"] == -5000 and "negativa" in t["aviso"]

    def test_por_la_linea_de_comandos(self, tmp_path):
        glosa = _crear(
            tmp_path / "GLOSA_AXA.xlsx",
            [_glosa(77705, "…", 9_000_000, 8800, "MVC medicamentos")],
            [_item(1, 77705, "OMEPRAZOL X 40MG", "SE OBJETA MVC", "Termómetro", 1000)],
        )
        wb = openpyxl.Workbook()
        wb.active.append(["SERVICIO DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                          "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                          "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
        for cod in ("20199295-2", "20200408-1"):
            wb.active.append([cod, "OMEPRAZOL AMP X 40 MG", cod, "", cod, F, 2, 10800, 1])
        dgh = tmp_path / "dgh.xlsx"
        wb.save(str(dgh))
        errores = _errores(tmp_path, [(F, "20200408-1", _NO_ASOCIADO)])
        salida = tmp_path / "OBJECIONES_AXA.xlsx"
        codigo = bot.main(["--entrada", str(glosa), "--servicios-dgh", str(dgh), "--salida",
                           str(salida), "--errores", str(errores), "--fecha", "2026-10-08"])  # fmt: skip
        assert codigo == 0
        filas = list(openpyxl.load_workbook(str(salida)).active.values)[1:]
        assert [(f[10], f[13]) for f in filas] == [("20199295-2", 8800)]
        assert filas[0][1] == dt.datetime(2026, 10, 8)


# ─── Lo que encontró la segunda revisión en contra (19-10-2026) ─────────────
#
# Dos revisores más, con lotes armados a propósito y 7.100 lotes al azar. El
# dinero y los cupos aguantaron; estas fallas, no.


def _cuales(nombre, lineas, grupo="M"):
    g = bot.GRUPO_MEDICAMENTOS if grupo == "M" else bot.GRUPO_MATERIALES
    servicios = bot.servicios_de_la_factura(_dgh([(F, *x) for x in lineas])[F])
    return {s.codigo for s in bot.servicios_del_item(nombre, servicios, g)[0]}


class TestOtroProductoNoEsElItem:
    @pytest.mark.parametrize(
        ("item", "grupo", "linea"),
        [
            ("ACIDO TRANEXAMICO", "M", ("ASA", "ACIDO ACETILSALICILICO TAB X 100 MG", 30, 60000)),
            ("SULFATO DE MAGNESIO", "M", ("SF", "SULFATO FERROSO TAB X 300 MG", 10, 3000)),
            ("CLORURO DE POTASIO", "M", ("CS", "CLORURO DE SODIO 0.9% BOLSA X 500 ML", 2, 7000)),
            ("GLUCONATO DE CALCIO", "M", ("GC", "GLUCONATO DE CLORHEXIDINA AL 4%", 1, 9500)),
            ("INSULINA GLARGINA", "M", ("IC", "INSULINA CRISTALINA 100 UI/ML", 1, 30000)),
            ("HEPARINA SODICA", "M", ("ENX", "HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA", 1, 13978)),
            ("ELECTRODO PARA ELECTROBISTURI", "X", ("ECG", "ELECTRODO ECG ADULTO REF 302A", 5, 2000)),
            ("EQUIPO DE VENOCLISIS", "X", ("BOM", "EQUIPO DE BOMBA DE INFUSION", 1, 42800)),
            ("AGUJA ESPINAL 25G", "X", ("HIP", "AGUJA HIPODERMICA 25G X 5/8", 1, 200)),
            ("GUANTES DE MANEJO", "X", ("GE", "GUANTES ESTERILES N°. 7 LATEX", 1, 5000)),
            ("SONDA FOLEY 16", "X", ("SNG", "SONDA NASOGASTRICA 16", 1, 12000)),
        ],
    )  # fmt: skip
    def test_compartir_la_primera_palabra_no_basta(self, item, grupo, linea):
        assert _cuales(item, [linea], grupo) == set()

    @pytest.mark.parametrize(
        ("item", "lineas", "esperado"),
        [
            ("LIDOCAINA 2% CON EPINEFRINA",
             [("LSE", "LIDOCAINA AL 2% SIN EPINEFRINA AMP X 10ML", 1, 10000)], set()),
            ("LIDOCAINA 2% SIN EPINEFRINA X 10 ML",
             [("LSE", "LIDOCAINA 2% SIN EPINEFRINA", 1, 10000),
              ("LCE", "LIDOCAINA 2% CON EPINEFRINA", 1, 12000)], {"LSE"}),
            ("SOLUCION SALINA 0.9% X 250 ML",
             [("S100", "SOLUCION SALINA NORMAL 0.9% BOLSA X 100 ML", 4, 12000),
              ("S500", "SOLUCION SALINA NORMAL 0.9% BOLSA X 500 ML", 4, 14000)], set()),
            ("DEXTROSA 5% EN AGUA X 500 ML", [("D10", "DEXTROSA 10% EN AGUA X 500 ML", 1, 5000)], set()),
            ("BUPIVACAINA 0.5% X 10 ML", [("B75", "BUPIVACAINA 0.75% PESADA X 10 ML", 1, 5000)], set()),
            ("DEXAMETASONA 8 MG/2 ML", [("DX4", "DEXAMETASONA AMP X 4 MG/2 ML", 1, 1500)], set()),
            ("SOLUCION SALINA 0.9 X500 ML",
             [("S500", "SOLUCION SALINA NORMAL BOLSA X 500 ML", 4, 14000)], {"S500"}),
        ],
    )  # fmt: skip
    def test_otra_medida_u_otra_marca_es_otro_producto(self, item, lineas, esperado):
        assert _cuales(item, lineas) == esperado

    def test_los_guantes_siete_y_medio_no_son_los_de_siete(self):
        lineas = [
            ("FMQ0920-3", "GUANTES ESTERILES N°. 7 LATEX", 13, 65000),
            ("FMQ0919-3", "GUANTES ESTERILES N°. 7.5 LATEX", 13, 65000),
        ]
        assert _cuales("GUANTES ESTERILES N 7 1/2", lineas, "X") == {"FMQ0919-3"}

    def test_lo_que_no_se_confirma_por_el_nombre_no_se_carga_y_se_dice(self, tmp_path):
        filas = [_glosa(77702, "…", 9_000_000, 500_000, "Pertinencia y MVC – materiales")]
        detalle = [_item(1, 77702, "CATETER PARA EMBOLECTOMIA FOGARTY", "NO ES PERTINENTE EL PAGO",
                         "Pertinencia", None)]  # fmt: skip
        lineas = [(F, "FOL", "CATETER URINARIO FOLEY 2 VIAS 16 FR", 1, 9000)]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle, cuadrar=False)
        assert filas_obj == []
        assert any("se parece a FOL" in t["aviso"] for t in trazas)

    def test_sin_presentacion_se_carga_en_todas_y_va_a_revisar(self, tmp_path):
        """El caso del lote real: «BUPIVACAINA», sin más, y la factura tiene la
        de 10 ML y la pesada de 4 ML."""
        filas = [_glosa(77705, "…", 9_000_000, 66900, "Incluido en el procedimiento")]
        detalle = [_item(1, 77705, "BUPIVACAINA", "NO SE RECONOCE COBRO ADICIONAL",
                         "Incluida dentro del procedimiento quirúrgico", None)]  # fmt: skip
        lineas = [
            (F, "2B10250610001100", "BUPIVACAINA C/ E AMP X AL 0.5% /10 ML", 1, 61200),
            (F, "38995-9", "BUPIVACAINA PESADA AMP X AL 0.5%/4 ML", 1, 5700),
        ]
        filas_obj, trazas, _, _ = _armar(tmp_path, filas, lineas, detalle)
        assert _por_codigo(filas_obj) == {"2B10250610001100": 61200, "38995-9": 5700}
        assert {f["CRNCONOBJ"] for f in filas_obj} == {"FA0705"}
        assert all("no dice la presentación" in t["aviso"] for t in trazas)


class TestElTextoDeAXASinHojaDetalle:
    def test_la_cifra_con_punto_o_coma_no_corta_el_nombre(self):
        texto = (
            "NO ES PERTINENTE EL PAGO DE DIPIRONA 2.5 G YA QUE NO HAY REGISTRO DE DOLOR\n"
            "NO ES PERTINENTE EL PAGO DE CLORURO DE SODIO 0,9% X 500 ML YA QUE NO"
        )
        assert [i["item"] for i in bot.items_del_texto(texto)] == [
            "DIPIRONA 2.5 G",
            "CLORURO DE SODIO 0,9% X 500 ML",
        ]

    def test_la_lista_del_art_49_no_se_parte_dentro_de_una_cifra(self):
        texto = (
            "NO ES PERTINENTE EL PAGO, YA QUE SE EVIDENCIA ART 49 DECRETO 2423 AUNQUE NO SEAN "
            "REUTILIZABLES: GUANTES ESTERILES, SOLUCION SALINA 0,9% X 500 ML, ELECTRODO ECG ADULTO."
        )
        assert [i["item"] for i in bot.items_del_texto(texto)] == [
            "GUANTES ESTERILES",
            "SOLUCION SALINA 0,9% X 500 ML",
            "ELECTRODO ECG ADULTO",
        ]

    def test_incluido_lleva_lo_que_escribio_axa(self):
        (i,) = bot.items_del_texto(
            "NO SE RECONOCE COBRO ADICIONAL DE OMEPRAZOL 40 MG INCLUIDO EN LA ESTANCIA HOSPITALARIA"
        )
        assert i["referencia"] == "INCLUIDO EN LA ESTANCIA HOSPITALARIA"
        assert bot.causa_del_item(i) == "", "la estancia no es una causal aprobada"


class TestLaCausalDeTrabajoMandaYNoSeEstira:
    @pytest.mark.parametrize(
        ("tipo", "obs", "desc", "codigo"),
        [
            ("Pertinencia – TAC 3D sin hallazgos adicionales",
             "NO ES PERTINENTE LA RECONSTRUCCION 3D, YA QUE ESTA INCLUIDA EN EL PROCEDIMIENTO PRINCIPAL",
             "", "CL0801"),
            ("Tarifa – honorarios de ayudantía", "SE LIQUIDA SEGUN ARTICULO 75 DEL DECRETO 2423", "", ""),
            ("Pertinencia – estancia", "SE OBJETA ESTANCIA. ART 75 DEC 2423", "", ""),
            ("Tarifa – honorarios de osteosíntesis de fémur", "", "OSTEOSINTESIS DE FEMUR", ""),
            ("", "SE AJUSTA TARIFA DE DERECHOS DE SALA PARA OSTEOSINTESIS DE RADIO", "", ""),
            ("", "MAYOR VALOR COBRADO EN HONORARIOS, SEGUN SOAT", "OSTEOSINTESIS DE CLAVICULA", ""),
            ("Tarifa – derechos de sala de cirugía", "", "SALA DE CIRUGIA OSTEOSINTESIS", ""),
            ("Pertinencia – procedimiento de terapia respiratoria", "", "", ""),
            ("Pertinencia – procedimientos de enfermería (curaciones)", "", "", ""),
            ("Pertinencia – sala de procedimientos", "", "", ""),
            ("Pertinencia – derechos de sala de cirugía", "", "", ""),
            ("Pertinencia – honorarios del ayudante quirúrgico", "", "", ""),
            ("Sobrecosto mercado – OPF / material de osteosíntesis", "SOBRECOSTO MERCADO",
             "PLACA DE RECONSTRUCCION", "TA0601"),
        ],
    )  # fmt: skip
    def test_cada_caso(self, tipo, obs, desc, codigo):
        o = {"tipo": tipo, "observacion": obs, "soat": "39118", "codigo": "", "descripcion": desc}
        assert bot.codigo_de_glosa(o)[0] == codigo

    @pytest.mark.parametrize(
        "item",
        [
            {"que": "NO ES PERTINENTE EL PAGO", "referencia": "MEDICAMENTO NO PBS SIN MIPRES"},
            {"que": "NO ES PERTINENTE EL PAGO", "texto": "MEDICAMENTO INCLUIDO EN LA ESTANCIA HOSPITALARIA"},
            {"que": "NO SE RECONOCE COBRO ADICIONAL", "referencia": "INCLUIDO EN LA ESTANCIA"},
            {"que": "NO ES PERTINENTE EL PAGO", "texto": "DUPLICIDAD TERAPEUTICA"},
        ],
    )  # fmt: skip
    def test_una_causal_de_otra_lista_no_es_pertinencia_ni_incluido(self, item):
        assert bot.causa_del_item(item) == ""

    def test_un_grupo_solo_en_su_renglon_incluido_en_la_estancia_queda_sin_codigo(self):
        o = {"tipo": "Incluido en estancia", "observacion": "COBRO ADICIONAL, INCLUIDO EN LA ESTANCIA",
             "soat": "77705", "codigo": ""}  # fmt: skip
        assert bot.codigo_de_glosa(o) == ("", "")


class TestLecturaYAvisosDeLaSegundaRevision:
    def test_un_renglon_con_su_soat_que_empieza_por_total_es_una_glosa(self, tmp_path):
        filas = [
            _glosa(21722, "TOTAL DEL ESTUDIO TAC 3D NO APORTA HALLAZGOS", 50000, 50000,
                   "Pertinencia – TAC 3D"),
            _glosa(19509, "NO ES PERTINENTE COBRO DE LABORATORIOS", 48400, 48400,
                   "Pertinencia – laboratorios"),
        ]  # fmt: skip
        omitidos: list[dict] = []
        objeciones = bot.leer_axa(_crear(tmp_path / "g.xlsx", filas), omitidos=omitidos)
        assert [o["soat"] for o in objeciones] == ["21722", "19509"] and omitidos == []

    def test_el_aviso_no_dice_que_no_hay_cupo_si_lo_hay(self, tmp_path):
        """Con --no-cuadrar, un renglón que se completa no cabe entero en un
        solo servicio: eso dice, no que la factura «ya no tiene con qué»."""
        filas = [_glosa(777100, "SOBRECOSTO MERCADO", 50000, 50000, "Sobrecosto mercado – OPF",
                        desc="ARTROSCOPIA DE RODILLA")]  # fmt: skip
        lineas = [
            (F, "FMQ1", "EQUIPO DE BOMBA DE INFUSION", 1, 45000),
            (F, "FMQ2", "EQUIPO MACROGOTEO", 1, 30000),
        ]
        _, trazas, _, _ = _armar(tmp_path, filas, lineas, cuadrar=False)
        (t,) = [t for t in trazas if t["confianza"] == "SIN CRUCE"]
        assert "no cupo entero en un solo servicio" in t["aviso"]
        assert "ya no tiene" not in t["aviso"]

    def test_el_recompletado_no_dice_que_el_otro_era_seguro(self):
        assert "otro cruce" in bot.AVISO_RECOMPLETADO and "seguro" not in bot.AVISO_RECOMPLETADO


# ─── Lo que AXA paga por cada servicio (tercer cargue, 19-10-2026) ──────────
#
# DGH devolvió al grabar 54 «El VALOR OBJECION no puede ser mayor al valor del
# servicio (X)». 24 eran códigos que no están en la factura de AXA (tope 0) y
# 30 pasaban lo que AXA paga por su servicio: DGH junta los renglones del mismo
# servicio con el mismo código de glosa y reparte la suma entre todas sus líneas
# de la cuenta. El valor del mensaje es sólo la última línea.


def _factura_dgh(tmp_path, renglones, total=None, numero="HUS554411"):
    """La factura de la entidad en DGH exportada a Excel, con su forma real:
    el ítem, el código y el nombre, y al final CANT, VR UNIT, VR PAC y VR ENT;
    las partes de una cirugía sin número de ítem; y los datos del paciente."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([None] * 5 + ["FACTURA ELECTRONICA DE VENTA"] + [None] * 20 + [numero])
    ws.append([None] * 5 + ["Paciente", None, None, "123", None, "NOMBRE DE PRUEBA"])
    ws.append([None, None, "CÓDIGO"] + [None] * 10 + ["NOMBRE"] + [None] * 15 + ["CANT"])
    n = 0
    for codigo, nombre, cant, unit, ent, *partes in renglones:
        n += 1
        ws.append([None] * 4 + [n, None, None, codigo] + [None] * 5 + [nombre]
                  + [None] * 15 + [cant, None, None, unit] + [None] * 8 + [0] + [None] * 8 + [ent])  # fmt: skip
        for p_cod, p_nom, p_val in partes[0] if partes else []:
            ws.append([None] * 7 + [p_cod] + [None] * 5 + [p_nom] + [None] * 16 + [1, None, None, p_val]
                      + [None] * 10 + [0] + [None] * 12 + [p_val])  # fmt: skip
    suma = sum(r[4] for r in renglones)
    ws.append([None] * 5 + ["VALOR TOTAL ORDEN DE SERVICIO"] + [None] * 46 + [total or suma])
    ruta = tmp_path / "HUS0000554411.xlsx"
    wb.save(str(ruta))
    return ruta


def _al_grabar(tmp_path, topes, documento="1"):
    wb = openpyxl.Workbook()
    wb.active.append(["Documento", "Validacion", "MensajeValidacion", "FilaValidacion"])
    for x in topes:
        wb.active.append([documento, "Detalle Objeción 1",
                          "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle)  _x000d_\n"
                          f"El VALOR OBJECION no puede ser mayor al valor del servicio ({x:,}.00)"
                          .replace(",", "X").replace(".", ",").replace("X", "."), None])  # fmt: skip
    ruta = tmp_path / "errores_al_grabar.xlsx"
    wb.save(str(ruta))
    return ruta


def _subido(tmp_path, renglones):
    """El OBJECIONES que se subió: (SLNSERPRO, CRNCONOBJ, CROVALOBJ) por renglón."""
    wb = openpyxl.Workbook()
    wb.active.append(list(bot.COLUMNAS_OBJECIONES))
    for cod, concepto, valor in renglones:
        fila = dict.fromkeys(bot.COLUMNAS_OBJECIONES, None)
        fila.update(CDCONSEC="1", CRNCXC=F, SLNSERPRO=cod, CRNCONOBJ=concepto, CROVALOBJ=valor)
        wb.active.append(list(fila.values()))
    ruta = tmp_path / "subido.xlsx"
    wb.save(str(ruta))
    return ruta


class TestLaFacturaDeAXAenDGH:
    def test_lee_lo_que_axa_paga_por_cada_servicio(self, tmp_path):
        ruta = _factura_dgh(tmp_path, [
            ("19969105-7", "PIPERACILINA TAZOBACTAM", 15, 15400, 231000),
            ("14330", "CAPSULORRAFIA", 1, 380400, 380400,
             [("39005", "CIRUJANO GRUPO 07", 205300), ("39118", "AYUDANTIA GRUPO 07", 54100)]),
        ])  # fmt: skip
        factura, items = bot.leer_factura_dgh(ruta)
        assert factura == F
        assert items["19969105-7"] == {"cant": 15, "unitario": 15400, "ent": 231000,
                                       "nombre": "PIPERACILINA TAZOBACTAM"}  # fmt: skip
        assert set(items) == {"19969105-7", "14330"}, "las partes de la cirugía no son servicios"

    def test_si_los_renglones_no_dan_el_total_se_para(self, tmp_path):
        ruta = _factura_dgh(tmp_path, [("FMQ0158", "BOMBA", 4, 42800, 171200)], total=999)
        with pytest.raises(ValueError, match="leyó bien"):
            bot.leer_factura_dgh(ruta)

    @pytest.mark.parametrize(
        ("info", "tope_dgh", "tope"),
        [
            ({"cant": 1, "unitario": 4110700, "ent": 4110700}, None, 4110700),
            ({"cant": 4, "unitario": 943600, "ent": 3774400}, None, 3774400),
            ({"cant": 15, "unitario": 15400, "ent": 231000}, None, 231000),
            ({"cant": 15, "unitario": 15400, "ent": 231000}, 77000, 77000),
            ({"cant": 5, "unitario": 13978, "ent": 65584}, None, 65584),
        ],
    )  # fmt: skip
    def test_el_tope_de_cada_servicio(self, info, tope_dgh, tope):
        """Todo lo que AXA paga por el código (DGH lo reparte entre sus
        líneas), salvo que DGH haya rechazado algo que cabía."""
        assert bot.tope_en_la_cuenta("X", info, tope_dgh) == tope

    def test_la_ultima_linea_cortada_es_un_tope_posible(self):
        """La ENOXAPARINA: AXA paga $65.584 = 4 × $13.978 + $9.672."""
        assert 9672 in bot._lineas_posibles({"cant": 5, "unitario": 13978, "ent": 65584})


class TestLoQueDGHDijoAlGrabar:
    _FACTURA = [
        ("19924285-25", "TRAMADOL 50", 1, 900, 900),
        ("20007276-2", "DIPIRONA", 3, 1700, 5100),
        ("19993029-4", "DIPIRONA", 3, 1700, 5100),
        ("20013906-1", "MORFINA", 1, 4388, 4388),
    ]

    def test_lo_que_pasaba_el_vr_ent_no_deja_tope(self, tmp_path):
        """Como el tercer cargue: el TRAMADOL ($1.800 contra $900) y la DIPIRONA
        ($6.800 contra $5.100) pasaban lo que AXA paga por el código. El valor
        del mensaje es la última línea, no un tope: queda el VR ENT."""
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        subido = _subido(tmp_path, [
            ("19924285-25", "TA0701", 1564),
            ("19993029-4", "TA0701", 3000),
            ("20007276-2", "TA0701", 4000),
            ("FMQ0016-1", "TA0601", 128800),
            ("20013906-1", "TA0701", 2588),
            ("19993029-4", "TA0701", 2100),
            ("20007276-2", "TA0701", 2800),
        ])  # fmt: skip
        topes, avisos = bot.topes_al_grabar(
            _al_grabar(tmp_path, [900, 1700, 0]), subido, {F: items}
        )
        assert topes == {} and avisos == []

    def test_lo_que_cabia_y_dgh_rechazo_queda_topado_y_se_avisa(self, tmp_path):
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        subido = _subido(tmp_path, [("19993029-4", "TA0701", 3000), ("20013906-1", "TA0701", 2588)])
        topes, avisos = bot.topes_al_grabar(_al_grabar(tmp_path, [1700]), subido, {F: items})
        assert topes == {F: {"19993029-4": 1700}}
        assert len(avisos) == 1 and "cabía" in avisos[0]

    def test_si_no_se_puede_saber_con_certeza_no_se_usa(self, tmp_path):
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        subido = _subido(tmp_path, [("19993029-4", "TA0701", 3000), ("20007276-2", "TA0701", 3000)])
        topes, avisos = bot.topes_al_grabar(_al_grabar(tmp_path, [1700]), subido, {F: items})
        assert topes == {} and "con certeza" in avisos[0]


class TestElArchivoConLaCuentaDeAXA:
    def test_lo_que_no_es_de_axa_no_se_usa_y_nada_pasa_su_tope(self, tmp_path):
        filas = [_glosa(77705, "…", 9_000_000, 300000, "MVC medicamentos")]
        detalle = [
            _item(1, 77705, "PIPERACILINA/TAZOBACTAM 4.5 G", "SE OBJETA MVC", "Termómetro", 5000)
        ]
        lineas = [
            (F, "19969105-7", "PIPERACILINA TAZOBACTAM AMP X 4.5 GR", 37, 569800),
            (F, "32662-4", "OTRO MEDICAMENTO", 2, 45600),
            (F, "20013906-1", "MORFINA CLORHIDRATO AMP X 10 MG/ML", 1, 4388),
            (F, "FMO00974", "PLACA DE RECONSTRUCCION", 1, 4110700),
        ]
        cuentas = {F: {"items": {
            "19969105-7": {"cant": 15, "unitario": 15400, "ent": 231000, "nombre": "PIPE"},
            "20013906-1": {"cant": 1, "unitario": 4388, "ent": 4388, "nombre": "MORFINA"},
            "FMO00974": {"cant": 1, "unitario": 4110700, "ent": 4110700, "nombre": "PLACA"},
        }, "topes": {"19969105-7": 77000}}}  # fmt: skip
        objeciones = bot.leer_axa(_crear(tmp_path / "GLOSA_AXA.xlsx", filas, detalle))
        trazas: list[dict] = []
        filas_obj = bot.construir_filas(
            objeciones, _FECHA, _dgh(lineas), trazas, [], cuentas=cuentas
        )
        por = _por_codigo(filas_obj)
        assert "32662-4" not in por, "no está en la factura de AXA"
        assert por["19969105-7"] == 77000, "el tope que dijo DGH"
        assert por["20013906-1"] <= 4388
        assert sum(por.values()) == 300000
        # El MVC se mide con lo que se le cobró a AXA: 15 unidades, no 37.
        (t,) = [t for t in trazas if t["cod_dgh"] == "19969105-7" and "MVC" in t["motivos"]]
        assert "$231.000 (15 und)" in t["motivos"]

    def test_lo_que_axa_reconoce_completo_no_recibe_el_resto_de_otro_grupo(self, tmp_path):
        """El resto de los materiales caía en el TRAMADOL 100, que AXA dijo que
        reconoce a un precio mayor que el facturado."""
        filas = [
            _glosa(77705, "…", 9_000_000, 900, "MVC medicamentos"),
            _glosa(77702, "…", 9_000_000, 50000, "MVC materiales"),
        ]
        detalle = [
            _item(1, 77705, "TRAMADOL CLORHIDRATO 100MG", "SE OBJETA MVC", "Termómetro", 5000),
            _item(1, 77705, "MORFINA 10 MG", "SE OBJETA MVC", "Termómetro", 1000),
            _item(2, 77702, "EQUIPO DE VENOCLISIS", "SE OBJETA MVC", "Termómetro", 1000),
        ]
        lineas = [
            (F, "20045072-4", "TRAMADOL AMP X 100 MG/2 ML", 3, 2400),
            (F, "20013906-1", "MORFINA CLORHIDRATO AMP X 10 MG/ML", 1, 4388),
            (F, "FMQ0164", "EQUIPO MACROGOTEO VENOCLISIS", 1, 6500),
        ]
        filas_obj, _, _, _ = _armar(tmp_path, filas, lineas, detalle)
        assert "20045072-4" not in _por_codigo(filas_obj)


def test_por_la_linea_de_comandos_con_la_factura_y_los_errores_al_grabar(tmp_path):
    glosa = _crear(
        tmp_path / "GLOSA_AXA.xlsx",
        [_glosa(77705, "…", 9_000_000, 2000, "MVC medicamentos")],
        [_item(1, 77705, "TRAMADOL 50 MG AMPOLLA", "SE OBJETA MVC", "Termómetro", 100)],
    )
    wb = openpyxl.Workbook()
    wb.active.append(["SERVICIO DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                      "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                      "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    wb.active.append(["19924285-25", "TRAMADOL AMP X 50 MG/1 ML", "19924285-25", "", "19924285-25",
                      F, 2, 1800, 1])  # fmt: skip
    wb.active.append(["FMQ0016-1", "SET DE SUCCION", "FMQ0016-1", "", "FMQ0016-1", F, 2, 128800, 1])
    dgh = tmp_path / "dgh.xlsx"
    wb.save(str(dgh))
    factura = _factura_dgh(tmp_path, [("19924285-25", "TRAMADOL 50", 1, 900, 900)])
    subido = _subido(tmp_path, [("19924285-25", "TA0701", 1600), ("FMQ0016-1", "TA0701", 400)])
    errores = _al_grabar(tmp_path, [900, 0])
    salida = tmp_path / "OBJECIONES_AXA.xlsx"
    codigo = bot.main(["--entrada", str(glosa), "--servicios-dgh", str(dgh), "--salida", str(salida),
                       "--factura-dgh", str(factura), "--errores-al-grabar", str(errores), str(subido),
                       "--fecha", "2026-10-08"])  # fmt: skip
    assert codigo == 0
    filas = list(openpyxl.load_workbook(str(salida)).active.values)[1:]
    # El MVC sobre la unidad que se le cobró a AXA ($800), y para cuadrar sólo
    # hasta el tope que dijo DGH ($900); el SET no es de AXA y no se usa.
    assert [(f[10], f[13]) for f in filas] == [("19924285-25", 800), ("19924285-25", 100)]


# ─── Lo que encontró la revisión del código nuevo (19-10-2026) ──────────────


def _factura_cruda(tmp_path, renglones, total="auto"):
    """Factura de DGH con los renglones tal cual (lista de celdas desde el ítem)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([None] * 5 + ["FACTURA ELECTRONICA DE VENTA", "HUS554411"])
    for celdas in renglones:
        ws.append([None] * 4 + list(celdas))
    if total is not None:
        ws.append([None] * 5 + ["VALOR TOTAL ORDEN DE SERVICIO", total])
    ruta = tmp_path / "factura_cruda.xlsx"
    wb.save(str(ruta))
    return ruta


class TestLaFacturaSeLeeBienONoSeLee:
    def test_el_codigo_como_numero_y_las_cifras_como_texto(self, tmp_path):
        ruta = _factura_cruda(
            tmp_path, [[1, 39140, "INTERCONSULTA", "2", "87.400", "0", "174.800"]], "174.800"
        )
        _, items = bot.leer_factura_dgh(ruta)
        assert items == {"39140": {"cant": 2, "unitario": 87400, "ent": 174800,
                                   "nombre": "INTERCONSULTA"}}  # fmt: skip

    def test_una_columna_de_mas_no_se_lee_a_ciegas(self, tmp_path):
        ruta = _factura_cruda(
            tmp_path, [[1, "19969105-7", "PIPERACILINA", 15, 15400, 0, 0, 231000]], 231000
        )
        with pytest.raises(ValueError, match="no trae justo"):
            bot.leer_factura_dgh(ruta)

    def test_un_renglon_que_no_cuadra_consigo_mismo_para(self, tmp_path):
        ruta = _factura_cruda(tmp_path, [[1, "FMQ0158", "BOMBA", 4, 42800, 0, -42800]], -42800)
        with pytest.raises(ValueError, match="no cuadra"):
            bot.leer_factura_dgh(ruta)

    def test_sin_el_total_no_se_puede_comprobar(self, tmp_path):
        ruta = _factura_cruda(tmp_path, [[1, "FMQ0158", "BOMBA", 4, 42800, 0, 171200]], None)
        with pytest.raises(ValueError, match="VALOR TOTAL"):
            bot.leer_factura_dgh(ruta)

    def test_el_mismo_codigo_en_dos_renglones_se_suma(self, tmp_path):
        ruta = _factura_cruda(tmp_path, [
            [1, "19969105-7", "PIPERACILINA", 10, 15400, 0, 154000],
            [2, "19969105-7", "PIPERACILINA", 5, 15400, 0, 77000],
        ], 231000)  # fmt: skip
        _, items = bot.leer_factura_dgh(ruta)
        assert (items["19969105-7"]["cant"], items["19969105-7"]["ent"]) == (15, 231000)


class TestLaEvidenciaDeDGHSeJuntaBien:
    _FACTURA = [("XA1", "DIPIRONA", 3, 1700, 5100), ("XA2", "MORFINA", 1, 4388, 4388)]

    def test_dos_grupos_que_cabian_y_fallaron_dejan_el_tope_menor(self, tmp_path):
        factura = _factura_dgh(tmp_path, [("XB1", "SUERO", 10, 1000, 10000)])
        _, items = bot.leer_factura_dgh(factura)
        subido = _subido(tmp_path, [("XB1", "TA0701", 4000), ("XB1", "CL0701", 5000)])
        topes, avisos = bot.topes_al_grabar(_al_grabar(tmp_path, [3000, 2000]), subido, {F: items})
        assert topes[F] == {"XB1": 2000}
        assert len(avisos) == 2 and all("cabía" in a for a in avisos)

    def test_dos_grupos_que_entre_los_dos_pasan_el_vr_ent_no_dejan_tope(self, tmp_path):
        """$4.000 y $4.500 caben cada uno en los $5.100, pero juntos no: el
        segundo pudo caer en lo que sobró del primero. Eso no es un tope."""
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        subido = _subido(tmp_path, [("XA1", "TA0701", 4000), ("XA1", "CL0701", 4500)])
        topes, avisos = bot.topes_al_grabar(_al_grabar(tmp_path, [1700, 1700]), subido, {F: items})
        assert topes == {} and avisos == []

    def test_errores_de_un_documento_que_no_esta_en_el_archivo_se_dicen(self, tmp_path):
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        subido = _subido(tmp_path, [("XA1", "TA0701", 4000)])
        topes, avisos = bot.topes_al_grabar(
            _al_grabar(tmp_path, [1700], documento="2"), subido, {F: items}
        )
        assert topes == {} and any("no está en" in a for a in avisos)

    def test_los_errores_que_no_son_de_valor_se_dicen(self, tmp_path):
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        subido = _subido(tmp_path, [("XA1", "TA0701", 4000), ("XA2", "TA0701", 1000)])
        errores = _al_grabar(tmp_path, [1700])
        wb = openpyxl.load_workbook(str(errores))
        wb.active.append(["1", "Detalle", "No se encontraron servicios seleccionables", None])
        wb.save(str(errores))
        topes, avisos = bot.topes_al_grabar(errores, subido, {F: items})
        assert topes[F] == {"XA1": 1700}
        assert any("no son de valor" in a for a in avisos)

    def test_un_servicio_en_cero_en_la_cuenta_no_tumba_lo_demas(self, tmp_path):
        _, items = bot.leer_factura_dgh(_factura_dgh(tmp_path, self._FACTURA))
        items["XA3"] = {"cant": 1, "unitario": 0, "ent": 0, "nombre": "EN CERO"}
        subido = _subido(tmp_path, [("XA3", "TA0701", 500), ("XA1", "TA0701", 4000)])
        topes, avisos = bot.topes_al_grabar(_al_grabar(tmp_path, [0, 1700]), subido, {F: items})
        assert topes[F] == {"XA1": 1700} and len(avisos) == 1
        assert bot.tope_en_la_cuenta("XA3", items["XA3"]) == 0

    def test_un_documento_muy_grande_no_se_cae(self):
        items = {
            f"C{i}": {"cant": 2, "unitario": 1000, "ent": 2000, "nombre": ""} for i in range(1500)
        }
        detalles = [(f"C{i}", 3000 if i % 7 == 0 else 1000) for i in range(1500)]
        topes = [1000] * sum(1 for i in range(1500) if i % 7 == 0)
        puestos = bot._alinear(detalles, topes, items)
        assert puestos == [i for i in range(1500) if i % 7 == 0]

    def test_ajustar_a_la_cuenta_conserva_los_codigos_del_export(self):
        (s,) = bot.servicios_de_la_factura(
            _dgh([(F, "XA1", "DIPIRONA", 3, 6800, "861301")])[F]
        ).values()
        bot.ajustar_a_la_cuenta(s, {"cant": 3, "unitario": 1700, "ent": 5100, "nombre": ""}, None)
        assert "861301" in s.cups() and (s.valor, s.facturado) == (5100, 5100)


def test_el_valor_del_mensaje_no_es_el_tope_del_servicio(tmp_path):
    """La PIPERACILINA del tercer cargue (19-10-2026): AXA paga $231.000 por
    15 unidades, el archivo llevaba $384.800 y DGH dijo $77.000, que es su
    última línea. El cuarto archivo la topó en $77.000 y no cuadró. DGH reparte
    lo objetado entre todas las líneas (así partió la tomografía de $2.217.000
    en dos de $1.108.500): el MVC va completo, $231.000 − 15 × $5.000."""
    filas = [_glosa(77705, "…", 9_000_000, 156000, "MVC medicamentos")]
    detalle = [
        _item(1, 77705, "PIPERACILINA/TAZOBACTAM 4.5 G", "SE OBJETA MVC", "Termómetro", 5000)
    ]
    lineas = [(F, "19969105-7", "PIPERACILINA TAZOBACTAM AMP X 4.5 GR", 37, 569800)]
    _, items = bot.leer_factura_dgh(
        _factura_dgh(tmp_path, [("19969105-7", "PIPERACILINA TAZOBACTAM", 15, 15400, 231000)])
    )
    subido = _subido(tmp_path, [("19969105-7", "TA0701", 384800)])
    topes, avisos = bot.topes_al_grabar(_al_grabar(tmp_path, [77000]), subido, {F: items})
    assert topes == {} and avisos == []
    objeciones = bot.leer_axa(_crear(tmp_path / "GLOSA_AXA.xlsx", filas, detalle))
    cuentas = {F: {"items": items, "topes": {}}}
    filas_obj = bot.construir_filas(objeciones, _FECHA, _dgh(lineas), [], [], cuentas=cuentas)
    assert _por_codigo(filas_obj) == {"19969105-7": 156000}


def test_con_dos_cargues_vale_el_tope_menor(tmp_path):
    """Dos cargues en los que DGH rechazó algo que cabía en lo que AXA paga por
    el TORNILLO: vale lo menor que dijo, no el último que se leyó."""
    glosa = _crear(tmp_path / "GLOSA_AXA.xlsx",
                   [_glosa(777100, "SOBRECOSTO", 3774400, 2700000, "Sobrecosto mercado – OPF",
                           desc="TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO")])  # fmt: skip
    wb = openpyxl.Workbook()
    wb.active.append(["SERVICIO DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                      "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                      "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    wb.active.append(["FMO01753", "TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO", "FMO01753", "",
                      "FMO01753", F, 4, 3774400, 1])  # fmt: skip
    dgh = tmp_path / "dgh.xlsx"
    wb.save(str(dgh))
    factura = _factura_dgh(tmp_path, [("FMO01753", "TORNILLO", 4, 943600, 3774400)])
    pares = []
    for n, (valor, dicho) in enumerate([(1000000, 943600), (2000000, 1887200)]):
        carpeta = tmp_path / f"c{n}"
        carpeta.mkdir()
        pares += ["--errores-al-grabar", str(_al_grabar(carpeta, [dicho])),
                  str(_subido(carpeta, [("FMO01753", "TA0601", valor)]))]  # fmt: skip
    salida = tmp_path / "O.xlsx"
    assert bot.main(["--entrada", str(glosa), "--servicios-dgh", str(dgh), "--salida", str(salida),
                     "--factura-dgh", str(factura), *pares]) == 0  # fmt: skip
    filas = list(openpyxl.load_workbook(str(salida)).active.values)[1:]
    assert sum(f[13] for f in filas) == 943600


def test_sin_rechazos_el_tornillo_va_hasta_lo_que_axa_paga(tmp_path):
    """Sin nada rechazado, el tope es todo el VR ENT: la glosa de $2.700.000
    cabe en los $3.774.400 que AXA paga por el TORNILLO."""
    filas = [_glosa(777100, "SOBRECOSTO", 3774400, 2700000, "Sobrecosto mercado – OPF",
                    desc="TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO")]  # fmt: skip
    objeciones = bot.leer_axa(_crear(tmp_path / "GLOSA_AXA.xlsx", filas))
    lineas = [(F, "FMO01753", "TORNILLO DE 3,5 PARA PELVIS EXTRA LARGO", 4, 3774400)]
    cuentas = {F: {"items": {"FMO01753": {"cant": 4, "unitario": 943600, "ent": 3774400,
                                          "nombre": "TORNILLO"}}, "topes": {}}}  # fmt: skip
    filas_obj = bot.construir_filas(objeciones, _FECHA, _dgh(lineas), [], [], cuentas=cuentas)
    assert _por_codigo(filas_obj) == {"FMO01753": 2700000}


def test_avisa_cuando_la_factura_no_es_la_de_axa(tmp_path):
    filas = [_glosa(77705, "…", 9_000_000, 10000, "MVC medicamentos")]
    detalle = [_item(1, 77705, "DIPIRONA SODICA 2.5G/5ML", "SE OBJETA MVC", "Termómetro", 500)]
    objeciones = bot.leer_axa(_crear(tmp_path / "GLOSA_AXA.xlsx", filas, detalle))
    lineas = [(F, "X1", "DIPIRONA SODICA AMP X 2.5 G/5 ML", 3, 5100)]
    cuentas = {F: {"items": {"X1": {"cant": 3, "unitario": 1700, "ent": 5100, "nombre": ""}},
                   "topes": {}}}  # fmt: skip
    avisos: list[str] = []
    bot.construir_filas(objeciones, _FECHA, _dgh(lineas), [], avisos, cuentas=cuentas)
    assert any("¿es la factura correcta?" in a for a in avisos)
