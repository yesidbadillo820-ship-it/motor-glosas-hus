"""Tests del motor de cruce contra el DGH (tools/_cruce_dgh.py).

El módulo traduce el servicio que nombra la entidad (FAMISANAR, el Dispensario,
…) al código que Dinámica Gerencial reconoce, buscándolo dentro de los
servicios facturados de esa misma factura. Cubre: normalización de códigos y
nombres, lectura del export del DGH, el puntaje del cruce y sus niveles de
confianza, y el reporte de trabajo del auditor.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Los scripts viven en tools/ (sin __init__.py): los importamos por ruta.
_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")


_HEADERS_DGH = [
    "SERVICIOS DGH",
    "DESCRIPCION INSTITUCIONAL",
    "SLNSERPRO_CUPS",
    "DESCRIPCION CUPS",
    "CODIGO_MEDICAMENTO",
    "NOMBRE_MEDICAMENTO",
    "NOM_CENTRO_COSTO",
    "FACTURA",
    "CAT_SERVICIOS",
    "Vr_SERVICIO",
    "SALDO_FACT",
]


def _crear_dgh(ruta: Path, filas: list[list], headers: list[str] | None = None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DGDATATABLE"
    ws.append(headers or _HEADERS_DGH)
    for f in filas:
        ws.append(f)
    wb.save(str(ruta))
    return ruta


def _linea(codigo, descripcion, cant, valor, centro="URGENCIAS", cups="", cod_med=""):
    return cd.LineaDgh(
        codigo=codigo,
        descripcion=descripcion,
        desc_cups="",
        nombre_med="",
        cups=cups,
        cod_med=cod_med,
        centro=centro,
        cant=cant,
        valor=valor,
    )


# ─── Normalización ───────────────────────────────────────────────────────────


class TestVariantesCodigo:
    def test_letra_que_antepone_la_entidad(self):
        assert cd.variantes_codigo("P32606-02") & cd.variantes_codigo("32606-2")
        assert cd.variantes_codigo("U211363-03") & cd.variantes_codigo("211363-3")

    def test_h_que_agrega_el_dgh_al_cups(self):
        assert cd.variantes_codigo("903437H") & cd.variantes_codigo("903437")

    def test_codigos_distintos_no_se_cruzan(self):
        assert not (cd.variantes_codigo("FMQ0113") & cd.variantes_codigo("FMQ0115"))

    def test_vacio(self):
        assert cd.variantes_codigo("") == set()
        assert cd.variantes_codigo(None) == set()


class TestParecidoDescripcion:
    def test_numero_y_unidad_pegados(self):
        r = cd.parecido_desc(
            cd.norm_desc("LINEA INFUSION E INYECCION - JERINGA 1 ML CON AGUJA 27GA"),
            cd.norm_desc("JERINGA DESECHABLE 1ML"),
        )
        assert r >= 0.55

    def test_sin_palabras_en_comun_no_se_parecen(self):
        r = cd.parecido_desc(
            cd.norm_desc("VITAMINA D3 CAP X 1.000 U.I"), cd.norm_desc("JERINGA 1ML 25G")
        )
        assert r <= 0.30

    def test_formas_alternativas_del_nombre(self):
        formas = cd.formas_descripcion("LINEA CIRUGIA GENERAL - CATETER PREMICATH 28G")
        assert "CATETER PREMICATH 28G" in formas

    def test_factura_corta_a_larga(self):
        assert cd.factura_larga("HUS532670") == "HUS0000532670"
        assert cd.factura_larga("HUS0000532670") == "HUS0000532670"


# ─── Lectura del export del DGH ──────────────────────────────────────────────


class TestLecturaExport:
    def test_lee_las_lineas_por_factura(self, tmp_path):
        ruta = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [
                [
                    "FMQ0113",
                    "CATETER INTRAVENOSO 20",
                    "",
                    "",
                    "",
                    "",
                    "URGENCIAS",
                    "HUS0000000001",
                    2,
                    11600,
                    0,
                ],
                ["FMQ0177", "JERINGA 5ML", "", "", "", "", "SALA", "HUS0000000002", 1, 700, 0],
            ],
        )
        serv = cd.leer_servicios_dgh(ruta)
        assert set(serv) == {"HUS0000000001", "HUS0000000002"}
        linea = serv["HUS0000000001"][0]
        assert linea.codigo == "FMQ0113"
        assert linea.cantidad == 2
        assert linea.valor == 11600
        assert linea.unitario == 5800
        assert linea.centro_costo == "URGENCIAS"

    def test_encabezado_del_codigo_con_error_de_escritura(self, tmp_path):
        """Algunos exports traen "SERVICOS DGH", sin la I."""
        headers = list(_HEADERS_DGH)
        headers[0] = "SERVICOS DGH"
        ruta = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [
                [
                    "FMQ0113",
                    "CATETER INTRAVENOSO 20",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "HUS0000000001",
                    1,
                    5800,
                    0,
                ]
            ],
            headers,
        )
        assert cd.leer_servicios_dgh(ruta)["HUS0000000001"][0].codigo == "FMQ0113"

    def test_sin_columna_de_servicio_usa_el_cups(self, tmp_path):
        headers = [h for h in _HEADERS_DGH if h != "SERVICIOS DGH"]
        ruta = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [["CATETER INTRAVENOSO 20", "903437", "", "", "", "", "HUS0000000001", 1, 5800, 0]],
            headers,
        )
        avisos = []
        assert (
            cd.leer_servicios_dgh(ruta, avisar=avisos.append)["HUS0000000001"][0].codigo == "903437"
        )
        assert avisos and "SERVICIOS DGH" in avisos[0]

    def test_export_que_no_lo_es(self, tmp_path):
        ruta = _crear_dgh(tmp_path / "otro.xlsx", [["x"]], ["CUALQUIER COSA"])
        with pytest.raises(ValueError, match="export de servicios del DGH"):
            cd.leer_servicios_dgh(ruta)

    def test_export_sin_ninguna_columna_de_codigo(self, tmp_path):
        ruta = _crear_dgh(
            tmp_path / "sincod.xlsx",
            [["CATETER", "HUS0000000001", 1, 5800]],
            ["DESCRIPCION INSTITUCIONAL", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO"],
        )
        with pytest.raises(ValueError, match="ninguna columna de código"):
            cd.leer_servicios_dgh(ruta)


# ─── El cruce ────────────────────────────────────────────────────────────────


class TestResolverServicio:
    def test_codigo_y_valor_dan_confianza_alta(self):
        lineas = [_linea("32606-2", "SOLUCION LACTATO DE RINGER BOLSA X 500ML", 3, 12600)]
        cruce = cd.resolver_servicio(
            lineas,
            codigo="P32606-02",
            descripcion="LACTATO DE RINGER (BXT) SOLUCION INYECTABLE BOLSA POR 500ML",
            valor=12600,
            valor_unitario=4200,
        )
        assert cruce.confianza == "ALTA"
        assert cruce.linea.codigo == "32606-2"

    def test_solo_el_nombre_tambien_ubica_el_servicio(self):
        """El Dispensario manda el nombre del servicio, sin código."""
        lineas = [
            _linea("895001", "MONITOREO ELECTROCARDIOGRAFICO CONTINUO (HOLTER)", 1, 740516),
            _linea("FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800),
        ]
        cruce = cd.resolver_servicio(
            lineas, descripcion="MONITOREO ELECTROCARDIOGRAFICO CONTINUO (HOLTER)", valor=16600
        )
        assert cruce.linea.codigo == "895001"
        assert cruce.confianza in ("ALTA", "MEDIA")

    def test_valor_unico_identifica_aunque_el_nombre_sea_otro(self):
        lineas = [
            _linea("FMQ9001", "SET BABYFLOW NEONATAL", 1, 270400, "UCI PEDIATRICA"),
            _linea("FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800),
        ]
        cruce = cd.resolver_servicio(
            lineas,
            codigo="91018078",
            descripcion="LINEA RESPIRATORIA - KIT BABYFLOW MASCARA NASAL",
            valor=270400,
            valor_unitario=270400,
        )
        assert cruce.linea.codigo == "FMQ9001"
        assert cruce.linea.centro_costo == "UCI PEDIATRICA"
        assert "valor único en la factura" in cruce.motivos

    def test_valor_repetido_lo_desempata_el_nombre(self):
        lineas = [
            _linea("VIT-1", "VITAMINA D3 CAP X 1.000 U.I", 1, 1300),
            _linea("FMQ3616-1", "JERINGA 1ML + TAPON PARA DOSIS UNITARIA", 1, 1300),
        ]
        cruce = cd.resolver_servicio(
            lineas,
            codigo="91022534",
            descripcion="LINEA INFUSION E INYECCION - JERINGA 1ML 25G x 16 mm",
            valor=1300,
            valor_unitario=1300,
        )
        assert cruce.linea.codigo == "FMQ3616-1"

    def test_sin_datos_del_servicio_no_se_inventa(self):
        lineas = [_linea("FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800)]
        cruce = cd.resolver_servicio(lineas, valor=4638000)
        assert cruce.linea is None
        assert cruce.confianza == "SIN CRUCE"
        assert "completar a mano" in cruce.aviso

    def test_factura_sin_servicios_en_el_export(self):
        cruce = cd.resolver_servicio([], codigo="FMQ0113", valor=5800)
        assert cruce.linea is None
        assert "no está en el export del DGH" in cruce.aviso

    def test_nombre_en_conflicto_cruza_pero_se_marca(self):
        # La entidad busca el código en el catálogo CUPS y no en el del
        # hospital: 150101 es en el DGH una fórmula enteral, no una biopsia.
        # El valor confirma que es la misma línea.
        lineas = [_linea("150101", "ENSURE CLINICAL BOTELLA X 220 ml", 1, 16200)]
        cruce = cd.resolver_servicio(
            lineas,
            codigo="150101",
            descripcion="BIOPSIA DE MUSCULO O TENDON EXTRAOCULAR",
            valor=16200,
            valor_unitario=16200,
        )
        assert cruce.linea is not None
        assert cruce.confianza != "ALTA"
        assert "no coincide" in cruce.aviso

    def test_codigo_igual_y_valor_distinto_no_es_el_mismo_servicio(self):
        lineas = [_linea("150101", "ENSURE CLINICAL BOTELLA X 220 ml", 1, 16200)]
        cruce = cd.resolver_servicio(
            lineas, codigo="150101", descripcion="BIOPSIA DE MUSCULO O TENDON", valor=99999
        )
        assert cruce.linea is None

    def test_objeciones_repetidas_se_reparten_entre_renglones(self):
        lineas = [
            _linea("FMQ0177", "JERINGA DESECHABLES 5ML", 2, 1400),
            _linea("FMQ0177", "JERINGA DESECHABLES 5ML", 2, 1400),
        ]
        kw = dict(codigo="FMQ0177", descripcion="JERINGA DESECHABLES 5ML", valor=1400)
        primero = cd.resolver_servicio(lineas, **kw)
        segundo = cd.resolver_servicio(lineas, **kw)
        assert primero.linea is not segundo.linea


# ─── Reporte de trabajo ──────────────────────────────────────────────────────


class TestReporteCruce:
    def _trazas(self):
        lineas = [_linea("FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800, "URGENCIAS ADULTOS")]
        cruzada = cd.resolver_servicio(
            lineas, codigo="FMQ0113", descripcion="CATETER INTRAVENOSO 20", valor=5800
        )
        vacia = cd.resolver_servicio(lineas, valor=279900)
        return [
            cd.traza(
                factura="HUS0000549272",
                codigo_objecion="CO0601",
                valor=5800,
                cod_entidad="FMQ0113",
                desc_entidad="CATETER INTRAVENOSO 20",
                unitario_entidad=5800,
                observacion="texto de la entidad",
                cruce=cruzada,
            ),
            cd.traza(
                factura="HUS0000549272",
                codigo_objecion="CL0801",
                valor=279900,
                cod_entidad="",
                desc_entidad="",
                unitario_entidad=0,
                observacion="AUD EXTRA - …",
                cruce=vacia,
            ),
        ]

    def test_escribe_las_tres_hojas(self, tmp_path):
        salida = tmp_path / "CRUCE.xlsx"
        cd.escribir_reporte_cruce(self._trazas(), salida, entidad="FAMISANAR")
        wb = openpyxl.load_workbook(str(salida))
        assert wb.sheetnames == ["CRUCE", "REVISAR", "RESUMEN"]
        assert wb["CRUCE"].max_row == 3
        assert wb["REVISAR"].max_row == 2  # sólo la que hay que revisar
        assert "FAMISANAR" in wb["CRUCE"]["D1"].value
        resumen = list(wb["RESUMEN"].iter_rows(min_row=2, values_only=True))
        assert resumen[0][0] == "HUS0000549272"
        assert resumen[0][1] == 2
        assert resumen[0][2] == 285700
        assert "Revisar" in resumen[0][7]
        assert resumen[-1][0] == "TOTAL"

    def test_lo_que_no_va_en_el_archivo_sale_solo_en_revisar(self, tmp_path):
        """23-11-2026 (DGH-19): el renglón de la entidad que sale del archivo
        (el servicio glosado más veces de las que está facturado) se ve al
        final de REVISAR, y no cuenta en CRUCE ni en RESUMEN."""
        trazas = self._trazas()
        fuera = [dict(trazas[0], aviso="NO VA EN EL OBJECIONES: es otra glosa del mismo servicio")]
        salida = tmp_path / "CRUCE.xlsx"
        cd.escribir_reporte_cruce(trazas, salida, entidad="FAMISANAR", fuera=fuera)
        wb = openpyxl.load_workbook(str(salida))
        assert wb["CRUCE"].max_row == 3
        revisar = list(wb["REVISAR"].iter_rows(min_row=2, values_only=True))
        assert len(revisar) == 2
        assert revisar[-1][13].startswith("NO VA EN EL OBJECIONES")
        resumen = list(wb["RESUMEN"].iter_rows(min_row=2, values_only=True))
        assert resumen[0][1] == 2 and resumen[0][2] == 285700


# ─── Las reglas fijas del archivo de OBJECIONES ──────────────────────────────


class TestVerificarReglas:
    def _servicios(self):
        return {"HUS0000549272": [_linea("FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800)]}

    def _renglon(self, **kw):
        base = {
            "factura": "HUS0000549272",
            "slnserpro": "FMQ0113",
            "ctncencos": None,
            "crotipobj": 0,
            "codigo_glosa": "CO0601",
        }
        base.update(kw)
        return base

    def test_archivo_que_cumple(self):
        avisos: list[str] = []
        fallas = cd.verificar_reglas([self._renglon()], self._servicios(), avisar=avisos.append)
        assert fallas == []
        assert avisos and "Reglas verificadas" in avisos[0]

    def test_ctncencos_con_dato(self):
        fallas = cd.verificar_reglas([self._renglon(ctncencos="URGENCIAS")], self._servicios())
        assert any("CTNCENCOS" in f for f in fallas)

    def test_slnserpro_que_no_existe_en_esa_factura(self):
        fallas = cd.verificar_reglas([self._renglon(slnserpro="FMQ9999")], self._servicios())
        assert any("no existen en el export" in f for f in fallas)

    def test_slnserpro_vacio_es_regla_incumplida_y_el_renglon_se_queda(self):
        """El renglón sin cruce va igual en el archivo (el 100 % de los renglones),
        pero el DGH lo devuelve con la celda vacía: la revisión lo dice, con su
        factura (DGH-06; la pantalla decía «✓ Reglas verificadas», 10-11-2026)."""
        renglones = [self._renglon(slnserpro=None), self._renglon(slnserpro="  ")]
        avisos: list[str] = []
        fallas = cd.verificar_reglas(renglones, self._servicios(), avisar=avisos.append)
        assert len(fallas) == 1, fallas
        assert fallas[0].startswith("SLNSERPRO: 2 renglón(es) sin el código del servicio")
        assert "HUS0000549272" in fallas[0] and "hoja REVISAR" in fallas[0]
        assert avisos == [f"  ✗ REGLA INCUMPLIDA — {fallas[0]}"]
        assert len(renglones) == 2 and renglones[0]["slnserpro"] is None  # no toca nada

    def test_slnserpro_vacio_tambien_sin_export_del_dgh(self):
        """El ADRES revisa sin el export (lleva el código SOAT): la celda vacía
        igual cuenta."""
        fallas = cd.verificar_reglas([self._renglon(slnserpro="")], None)
        assert any("sin el código del servicio" in f for f in fallas)

    def test_las_facturas_del_aviso_de_celda_vacia_tienen_tope(self):
        renglones = [self._renglon(factura=f"HUS00005492{n:02d}", slnserpro=None) for n in range(8)]
        (falla,) = [f for f in cd.verificar_reglas(renglones, None) if f.startswith("SLNSERPRO")]
        assert "8 renglón(es)" in falla and "y 3 más" in falla

    def test_crotipobj_mal_clasificada(self):
        renglones = [
            self._renglon(codigo_glosa="CO0601", crotipobj=0),
            self._renglon(codigo_glosa="CL0701", crotipobj=0),  # debía ser 2 (mixta)
        ]
        fallas = cd.verificar_reglas(renglones, self._servicios())
        assert any("CROTIPOBJ" in f and "debía ser 2" in f for f in fallas)

    def test_crotipobj_medica_cuando_todas_son_clinicas(self):
        renglones = [self._renglon(codigo_glosa="CL0801", crotipobj=1)]
        assert cd.verificar_reglas(renglones, self._servicios()) == []

    def test_crotipobj_distinto_dentro_de_la_misma_factura(self):
        renglones = [
            self._renglon(codigo_glosa="CO0601", crotipobj=0),
            self._renglon(codigo_glosa="TA0801", crotipobj=2),
        ]
        assert any("CROTIPOBJ" in f for f in cd.verificar_reglas(renglones, self._servicios()))

    def test_sin_export_del_dgh_no_revisa_los_codigos(self):
        assert cd.verificar_reglas([self._renglon(slnserpro="LO_QUE_SEA")], None) == []


# ─── Cruce por las palabras propias del servicio ─────────────────────────────
#
# Casos reales del lote de SALUD TOTAL del 9 de septiembre: la entidad manda el
# nombre reglamentario completo y el DGH el nombre corto del hospital, así que
# comparar los dos textos letra a letra no alcanza. Lo que identifica el
# servicio son las palabras que dentro de ESA factura no usa ningún otro.


class TestPalabrasPropias:
    def test_una_palabra_que_usan_todos_los_renglones_pesa_menos(self):
        lineas = [
            _linea("A1", "CLINDAMICINA AMP X 600 MG / 4 ML", 1, 3500),
            _linea("A2", "MIDAZOLAM 5MG/5ML SOLUCION INYECTABLE", 1, 6200),
            _linea("A3", "NOREPINEFRINA SOLUCION INYECTABLE 4 MG", 1, 5100),
        ]
        peso = cd.pesos_propios(lineas)
        # SOLUCION e INYECTABLE son presentación: no dicen qué servicio es.
        assert peso["SOLUCION"] == 0.0
        assert peso["INYECTABLE"] == 0.0
        assert peso["CLINDAMICINA"] > 0.0

    def test_el_principio_activo_manda_sobre_la_presentacion(self):
        # Antes ganaba MIDAZOLAM sólo por compartir «SOLUCION INYECTABLE».
        lineas = [
            _linea("A1", "CLINDAMICINA AMP X 600 MG / 4 ML", 1, 3500),
            _linea("A2", "MIDAZOLAM 5MG/5ML SOLUCION INYECTABLE", 1, 6200),
            _linea("A3", "NOREPINEFRINA SOLUCION INYECTABLE 4 MG", 1, 5100),
        ]
        cruce = cd.resolver_servicio(
            lineas, descripcion="CLINDAMICINA (FOSFATO) 15% 600MG SOLUCION INYECTABLE"
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "A1"

    def test_el_nombre_largo_de_la_entidad_encuentra_el_corto_del_dgh(self):
        lineas = [
            _linea("20104687-2", "CEFTRIAXONA AMP X 1 GR", 1, 2800),
            _linea("19978219-1", "MEROPENEM AMP X 1 GR", 1, 57586),
        ]
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="CEFTRIAXONA (SAL SODICA) POLVO PARA RECONSTITUIR A SOL. INY. 1 G",
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "20104687-2"

    def test_aguanta_que_esté_mal_escrito(self):
        # SONDA FOLLEY (entidad) contra SONDA FOLEY (DGH), y «2 VIAS» / «DOS VIAS».
        lineas = [
            _linea("FMQ0023-2", "SONDA FOLEY DOS VIAS NO. 18 FR", 1, 6200),
            _linea("FMQ0112", "CATETER INTRAVENOSO 18", 1, 5800),
        ]
        cruce = cd.resolver_servicio(lineas, descripcion="SONDA FOLLEY 2 VIAS # 18")
        assert cruce.linea is not None
        assert cruce.linea.codigo == "FMQ0023-2"

    def test_no_confunde_la_jeringa_de_10_con_la_de_20(self):
        lineas = [
            _linea("FMQ0178-5", "JERINGA DESECHABLE 10 ML", 1, 1000),
            _linea("FMQ0179-2", "JERINGA DESECHABLE 20 ML", 1, 1600),
            _linea("FMQ0177-4", "JERINGA DESECHABLES 5ML", 1, 600),
        ]
        for pide, espera in (
            ("JERINGA DESECHABLE 10ML", "FMQ0178-5"),
            ("JERINGA DESECHABLE X 20ML .", "FMQ0179-2"),
            ("JERINGA DESECHABLE 5ML", "FMQ0177-4"),
        ):
            cruce = cd.resolver_servicio(lineas, descripcion=pide)
            assert cruce.linea is not None, pide
            assert cruce.linea.codigo == espera, pide

    def test_si_dos_servicios_empatan_no_se_adivina(self):
        # Regla 6: TORNILLO DE ANCLAJE SUTURETAK no está en la factura y los dos
        # tornillos que hay se le parecen igual → la celda queda vacía.
        lineas = [
            _linea("FMO00223", "TORNILLOS PERCUTANEOS DE DIFERENTES LONGITUDES", 1, 186858),
            _linea("FMO01332", "TORNILLO PERCUTANEO DE OTRAS LONGITUDES", 1, 186858),
        ]
        cruce = cd.resolver_servicio(
            lineas, descripcion="TORNILLO DE ANCLAJE PERCUTANEO SUTURETAK 2.4 MM"
        )
        assert cruce.linea is None
        assert cruce.confianza == "SIN CRUCE"

    def test_cuando_no_alcanza_el_reporte_dice_contra_que_comparar(self):
        lineas = [
            _linea("FMO00223", "TORNILLOS PERCUTANEOS DE DIFERENTES LONGITUDES", 1, 186858),
            _linea("FMO01332", "TORNILLO PERCUTANEO DE OTRAS LONGITUDES", 1, 186858),
        ]
        cruce = cd.resolver_servicio(
            lineas, descripcion="TORNILLO DE ANCLAJE PERCUTANEO SUTURETAK 2.4 MM"
        )
        assert cruce.linea is None
        assert "FMO00223" in cruce.candidato and "FMO01332" in cruce.candidato

    def test_un_servicio_que_no_esta_en_la_factura_no_se_inventa(self):
        lineas = [
            _linea("A1", "OMEPRAZOL CAP X 20 MG", 1, 200),
            _linea("A2", "JERINGA DESECHABLE 10 ML", 1, 1000),
        ]
        cruce = cd.resolver_servicio(lineas, descripcion="TORNILLO DE ANCLAJE PERCUTANEO 2.4 MM")
        assert cruce.linea is None

    def test_el_indice_no_cambia_el_resultado(self):
        # El índice sólo sirve para no puntuar renglones imposibles: con y sin
        # él (listas armadas a mano, como en estas pruebas) da lo mismo.
        lineas = [
            _linea("A1", "CEFTRIAXONA AMP X 1 GR", 1, 2800),
            _linea("A2", "MEROPENEM AMP X 1 GR", 1, 57586),
        ]
        sin_indice = cd.resolver_servicio(lineas, descripcion="CEFTRIAXONA SOL. INY. 1 G")
        peso = cd.pesos_propios(lineas)
        indice = cd.indice_palabras(lineas)
        for ln in lineas:
            ln.pesos, ln.indice, ln.usos = peso, indice, 0
        con_indice = cd.resolver_servicio(lineas, descripcion="CEFTRIAXONA SOL. INY. 1 G")
        assert sin_indice.linea.codigo == con_indice.linea.codigo == "A1"


# ─── Nombre contra valor: cuál manda ─────────────────────────────────────────
#
# Casos reales que salieron mal cuando el cruce por palabras propias podía
# aplastar una coincidencia exacta de valor, y al revés. La regla que los
# separa a todos: un servicio que coincide en plata pero NO comparte ni una
# palabra propia con lo que nombró la entidad es casualidad, no evidencia.


def _factura(lineas):
    """Lista de LineaDgh con los pesos y el índice ya calculados."""
    ls = [_linea(*x) for x in lineas]
    peso = cd.pesos_propios(ls)
    indice = cd.indice_palabras(ls)
    for linea in ls:
        linea.pesos, linea.indice = peso, indice
    return ls


class TestElValorNoLeGanaAUnNombreQueNoTieneNadaQueVer:
    def test_una_jeringa_no_es_un_cateter_porque_valgan_lo_mismo(self):
        lineas = _factura(
            [
                ("FMQ0177-4", "JERINGA DESECHABLES 5ML", 1, 700),
                ("FMQ0112", "CATETER INTRAVENOSO 18", 1, 5800),
            ]
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="JERINGA DESECHABLE 5ML",
            valor=5800,
            valor_unitario=580,
            cantidad=10,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "FMQ0177-4"

    def test_la_proteina_c_no_es_un_coombs_porque_cuesten_igual(self):
        lineas = _factura(
            [
                ("906913", "PROTEINA C REACTIVA ALTA PRECISION AUTOMATIZADO", 2, 197200),
                ("911003", "ANTICUERPOS IRREGULARES DETECCION (COOMBS INDIRECTO)", 1, 21600),
            ]
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="PROTEINA C REACTIVA ALTA PRECISION AUTOMATIZADO",
            valor=21600,
            valor_unitario=21600,
            cantidad=1,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "906913"


class TestElValorSiManda:
    def test_el_portatil_es_el_cargo_de_portatiles_y_no_la_radiografia(self):
        # La entidad llama «RADIOGRAFÍA DE TÓRAX» al cargo de PORTÁTILES; el
        # valor identifica el renglón y el nombre comparte «PORTATIL», así que
        # la coincidencia de plata no es casualidad.
        lineas = _factura(
            [
                ("871121", "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL)", 5, 700000),
                ("ART27P12", "PORTATILES RADIOGRAFIA Y ECOGRAFIA", 2, 205400),
            ]
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="PORTATIL REGION RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL)",
            valor=205400,
            valor_unitario=102700,
            cantidad=2,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "ART27P12"

    def test_la_radiografia_sola_sigue_siendo_la_radiografia(self):
        lineas = _factura(
            [
                ("871121", "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL)", 5, 700000),
                ("ART27P12", "PORTATILES RADIOGRAFIA Y ECOGRAFIA", 2, 205400),
            ]
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL)",
            valor=700000,
            valor_unitario=140000,
            cantidad=5,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "871121"


class TestElTotalFacturadoDesempata:
    def test_dos_servicios_al_mismo_precio_los_separa_cuántos_se_facturaron(self):
        # Dos equipos de bomba de nutrición a $61.200 la unidad: uno de 5
        # renglones y otro de 7. La objeción de $428.400 es 7 × 61.200.
        lineas = _factura(
            [("FMQ2053", "EQUIPO BOMBA NUTRICION ENTERAL TAPA ROSCA AMIKA", 1, 61200)] * 5
            + [("FMQ3598", "EQUIPO BOMBA NUTRICION ENTERAL BOLSA X 1500ML AMIKA", 1, 61200)] * 7
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="EQUIPO BOMBA NUTRICION ENTERAL (9280)",
            valor=428400,
            valor_unitario=61200,
            cantidad=7,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "FMQ3598"

    def test_y_al_otro_le_toca_el_suyo(self):
        lineas = _factura(
            [("FMQ2053", "EQUIPO BOMBA NUTRICION ENTERAL TAPA ROSCA AMIKA", 1, 61200)] * 5
            + [("FMQ3598", "EQUIPO BOMBA NUTRICION ENTERAL BOLSA X 1500ML AMIKA", 1, 61200)] * 7
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="EQUIPO PARA BOMBA DE NUTRICION ENTERAL CON PUNZON",
            valor=306000,
            valor_unitario=61200,
            cantidad=5,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "FMQ2053"


class TestAvisosDeValor:
    def test_avisa_cuando_la_entidad_objeta_mas_de_lo_facturado(self):
        dgh = {"HUS1": _factura([("21604H", "VIA VENOSA CENTRAL BILUMEN", 1, 1235900)])}
        renglones = [
            {"factura": "HUS1", "slnserpro": "21604H", "valor": 1235900},
            {"factura": "HUS1", "slnserpro": "21604H", "valor": 1235900},
        ]
        avisos = cd.avisos_de_valor(renglones, dgh)
        assert len(avisos) == 1 and "de más" in avisos[0]

    def test_no_avisa_cuando_la_suma_cuadra(self):
        dgh = {"HUS1": _factura([("912002", "TRANSFUSION GLOBULOS ROJOS", 1, 156300)] * 2)}
        renglones = [{"factura": "HUS1", "slnserpro": "912002", "valor": 312600}]
        assert cd.avisos_de_valor(renglones, dgh) == []

    def test_sin_export_del_dgh_no_inventa_avisos(self):
        assert cd.avisos_de_valor([{"factura": "HUS1", "slnserpro": "X", "valor": 1}], None) == []

    def test_con_codigos_de_glosa_distintos_dice_que_dgh_los_suma(self):
        """Lote FAMISANAR_19_NOV: el estudio glosado por CL0801 y por SO0801. El
        23-11 el aviso decía que cada glosa cabía sola. DGH devolvió el lote del
        20-NOV con «El TOTAL de conceptos objetados al servicio…»: los suma."""
        dgh = {"HUS1": _factura([("954601H", "EMISIONES OTOACUSTICAS", 1, 131500)])}
        renglones = [
            {"factura": "HUS1", "slnserpro": "954601H", "valor": 131500, "codigo_glosa": c}
            for c in ("CL0801", "SO0801")
        ]
        avisos = cd.avisos_de_valor(renglones, dgh)
        assert len(avisos) == 1
        assert "códigos de glosa distintos (CL0801 y SO0801)" in avisos[0]
        assert "DGH suma los códigos de un servicio" in avisos[0]
        assert "cabe solo" not in avisos[0]

    def test_con_la_misma_glosa_no_dice_que_caben(self):
        dgh = {"HUS1": _factura([("954601H", "EMISIONES OTOACUSTICAS", 1, 131500)])}
        renglones = [
            {"factura": "HUS1", "slnserpro": "954601H", "valor": 131500, "codigo_glosa": "CL0801"}
        ] * 2
        assert "distintos" not in cd.avisos_de_valor(renglones, dgh)[0]


# ─── La regla 6: si empatan y el nombre no desempata, NO se adivina ──────────


class TestElTotalTieneQueSenalarAUnoSolo:
    """15-09-2026. Al juntar la rama de trabajo con producción aparecieron dos
    cambios del cruce, buenos los dos, y uno tenía un efecto de lado.

    La señal «cuadra con el total facturado del servicio» nació de un caso real
    de MUTUAL —dos servicios al mismo valor unitario, uno de 5 unidades y otro
    de 7, y la objeción de $428.400 = 7 × $61.200—. Ahí los totales son
    DISTINTOS y el dato identifica al servicio.

    Pero cuando los totales son IGUALES no identifica a nadie, y le sumaba a los
    dos: empujaba a ambos por encima del mínimo y el cruce terminaba escogiendo
    el primero de la lista. Eso choca de frente con la regla 6 del área —«si
    varios empatan y el nombre no desempata, no se adivina: celda vacía»— y
    escribir un código adivinado es peor que dejar la celda en blanco, porque se
    sube al DGH.
    """

    @staticmethod
    def _linea(cod, desc, valor, cant=1):
        from _cruce_dgh import LineaDgh

        return LineaDgh(
            codigo=cod,
            descripcion=desc,
            desc_cups="",
            nombre_med="",
            cups="",
            cod_med="",
            centro="",
            cant=cant,
            valor=valor,
        )

    def test_dos_totales_iguales_y_sin_nombre_dejan_la_celda_vacia(self):
        from _cruce_dgh import resolver_servicio

        cruce = resolver_servicio(
            [
                self._linea("20099563-3", "ACETAMINOFEN 1000MG/100ML", 51800),
                self._linea("20011111-1", "DIPIRONA 1G/2ML", 51800),
            ],
            valor=51800,
        )
        assert cruce.linea is None, f"se adivinó {cruce.linea.codigo if cruce.linea else ''}"
        assert cruce.confianza == "SIN CRUCE"

    def test_pero_si_la_glosa_nombra_uno_si_se_cruza(self):
        from _cruce_dgh import resolver_servicio

        cruce = resolver_servicio(
            [
                self._linea("20099563-3", "ACETAMINOFEN 1000MG/100ML", 51800),
                self._linea("20011111-1", "DIPIRONA 1G/2ML", 51800),
            ],
            descripcion="ACETAMINOFEN 1000MG/100ML",
            valor=51800,
        )
        assert cruce.linea is not None and cruce.linea.codigo == "20099563-3"
        assert cruce.confianza == "ALTA"

    def test_con_totales_distintos_la_senal_sigue_contando(self):
        """El caso de MUTUAL no se puede perder: ahí el total SÍ identifica."""
        from _cruce_dgh import _puntuar, variantes_codigo

        lineas = [self._linea("FMQ3598", "EQUIPO DE BOMBA B", 61200) for _ in range(7)]
        ctx = {
            "total_por_codigo": {"FMQ2053": 306000.0, "FMQ3598": 428400.0},
            "total_senala_uno": True,
            "hay_nombre": False,
            "codigos_con_ese_valor": 0,
            "codigos_con_ese_nombre": 0,
        }
        _, motivos = _puntuar(lineas[0], variantes_codigo(""), [], 0, 428400, 0, ctx)
        assert "cuadra con el total facturado del servicio" in motivos

    def test_con_totales_iguales_la_senal_no_cuenta(self):
        from _cruce_dgh import _puntuar, variantes_codigo

        linea = self._linea("20099563-3", "ACETAMINOFEN", 51800)
        ctx = {
            "total_por_codigo": {"20099563-3": 51800.0, "20011111-1": 51800.0},
            "total_senala_uno": False,
            "hay_nombre": False,
            "codigos_con_ese_valor": 2,
            "codigos_con_ese_nombre": 0,
        }
        _, motivos = _puntuar(linea, variantes_codigo(""), [], 0, 51800, 0, ctx)
        assert "cuadra con el total facturado del servicio" not in motivos


# ─── El DGH le cambia el nombre a la columna del código ──────────────────────


class TestLaColumnaDelCodigoCambiaDeNombre:
    def test_servicios_facturados_es_la_columna_del_codigo(self, tmp_path):
        # Export del 25-09-2026: la columna se llama «SERVICIOS FACTURADOS» y no
        # «SERVICIOS DGH». Sin el alias, el lector se iba por la del CUPS, que
        # trae el código PELADO, y escribía 903883 donde el DGH tiene 903883H.
        headers = [
            "SERVICIOS FACTURADOS",
            "DESCRIPCION INSTITUCIONAL",
            "SLNSERPRO_CUPS",
            "DESCRIPCION CUPS",
            "CODIGO_MEDICAMENTO",
            "FACTURA",
            "CAT_SERVICIOS",
            "Vr_SERVICIO",
            "SALDO_FACT",
        ]
        ruta = _crear_dgh(
            tmp_path / "dgh.xlsx",
            [
                [
                    "903883H",
                    "GLUCOMETRIA",
                    "903883",
                    "GLUCOMETRIA",
                    "",
                    "HUS0000558142",
                    1,
                    329,
                    329,
                ],
                [
                    "881302AMB",
                    "ECOCARDIOGRAMA",
                    "881302",
                    "ECO",
                    "",
                    "HUS0000558142",
                    1,
                    5000,
                    5000,
                ],
            ],
            headers=headers,
        )
        servicios = cd.leer_servicios_dgh(ruta)
        assert [linea.codigo for linea in servicios["HUS0000558142"]] == ["903883H", "881302AMB"]

    def test_sin_esa_columna_se_cae_al_cups_y_avisa(self, tmp_path):
        headers = [
            "DESCRIPCION INSTITUCIONAL",
            "SLNSERPRO_CUPS",
            "DESCRIPCION CUPS",
            "CODIGO_MEDICAMENTO",
            "FACTURA",
            "CAT_SERVICIOS",
            "Vr_SERVICIO",
            "SALDO_FACT",
        ]
        ruta = _crear_dgh(
            tmp_path / "dgh.xlsx",
            [["GLUCOMETRIA", "903883", "GLUCOMETRIA", "", "HUS0000558142", 1, 329, 329]],
            headers=headers,
        )
        avisos: list[str] = []
        servicios = cd.leer_servicios_dgh(ruta, avisar=avisos.append)
        assert servicios["HUS0000558142"][0].codigo == "903883"
        assert avisos and "SERVICIOS DGH" in avisos[0]


# ─── Cruces que se ganan sólo con la plata ───────────────────────────────────


class TestCruzoPorElValorNoPorElNombre:
    def test_se_marca_para_que_el_auditor_lo_confirme(self):
        # Caso real del Dispensario 25-sep: «TORNILLO DE ANCLAJE CORKSCREW FT 3.5
        # MM DOBLE SUTURA» contra «SUTURAS MENISCALES» por $5.369.500 exactos.
        # Comparten «SUTURA», así que el valor sí identifica — pero el nombre no
        # lo confirma y son $5 millones: tiene que verlo una persona.
        lineas = _factura(
            [
                ("FMO01684", "SUTURAS MENISCALES", 1, 5369500),
                ("FMO01689", "TORNILLOS BIODEGRADABLES PARA LCA", 1, 3097000),
            ]
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="TORNILLO DE ANCLAJE CORKSCREW FT 3.5 MM DOBLE SUTURA - FIBER",
            valor=5369500,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "FMO01684"
        assert cruce.confianza == "MEDIA"  # nunca ALTA: el nombre no respalda
        assert cruce.aviso == cd.AVISO_SOLO_VALOR

    def test_si_el_nombre_tambien_cuadra_no_se_marca(self):
        lineas = _factura(
            [
                ("FMO01689", "TORNILLOS BIODEGRADABLES PARA LCA", 1, 3097000),
                ("FMO01684", "SUTURAS MENISCALES", 1, 5369500),
            ]
        )
        cruce = cd.resolver_servicio(
            lineas,
            descripcion="TORNILLOS BIODEGRADABLES PARA LCA DIFERENTES CALIBRES",
            valor=3097000,
        )
        assert cruce.linea is not None
        assert cruce.linea.codigo == "FMO01689"
        assert cruce.aviso == ""  # nombre y valor de acuerdo: no hay nada que revisar

    def test_sin_nombre_que_comparar_no_se_marca(self):
        # Entidades que no mandan nombre (sólo código y valor): el valor es todo
        # lo que hay, así que marcarlo no aportaría nada.
        lineas = _factura([("FMO01684", "SUTURAS MENISCALES", 1, 5369500)])
        cruce = cd.resolver_servicio(lineas, codigo="FMO01684", valor=5369500)
        assert cruce.linea is not None
        assert cruce.aviso == ""
