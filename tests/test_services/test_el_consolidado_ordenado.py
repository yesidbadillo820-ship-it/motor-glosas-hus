"""P-270: el botón «Exportar Excel» saca el consolidado ordenado (09-12-2026).

El 27-11-2026 Yesid pidió el consolidado de ese día «mas entendible y facil de
leer sin quitar numeros o datos importantes», y se le entregó ordenado, armado
fuera del motor (`bitacora/2026-11-27_1236_pre-auditoria-el-consolidado-del-27-11-ordenado-para-leer.md`).
El 09-12 (G-73) confirmó que el motor lo saque así siempre: «B: confirmo todas».

Lo que se prueba aquí:
  · FACTURAS en seis bloques de colores, con la factura, la entidad y el valor
    fijos a la izquierda, y arriba lo que se ve con el filtro puesto;
  · una sola columna de observación, sin perder nada;
  · los plazos con el estado y los días en columnas aparte;
  · el nombre corto de la entidad, sin adivinar, con la razón social al lado;
  · RESUMEN con los plazos, las devueltas al menos una vez y la tasa bien contada;
  · POR GESTOR y POR ENTIDAD con pendientes y total, para que cuadren;
  · DEVUELTAS AL DETALLE con el alto de su texto;
  · CÓMO LEER con los bloques, los colores, los estados y lo que no cuadra.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.services import preauditoria_excel as excel
from app.services.preauditoria_service import ESTADO_EN_PALABRAS
from tests.test_services import test_lo_que_salio_en_la_prueba_de_preauditoria_excel as _base

db_session = _base.db_session
COL = excel.columna


def _libro(db):
    return load_workbook(BytesIO(excel.construir_consolidado_excel(db)))


def _tres(db):
    """Una radicada, una devuelta y una pendiente, en un oficio."""
    _base._consolidado(db, 1)


class TestLosSeisBloques:
    def test_las_columnas_van_en_seis_bloques_en_su_orden(self, db_session):
        _tres(db_session)
        hoja = _libro(db_session)["FACTURAS"]
        nombres = [b[0] for b in excel.BLOQUES_FACTURAS]
        assert nombres == [
            "LA FACTURA",
            "EL RESULTADO",
            "DE DÓNDE VIENE",
            "QUIÉN LA TRABAJÓ",
            "LOS PLAZOS",
            "LO QUE ESCRIBIÓ EL GESTOR",
        ]
        # Fila 3: cada bloque, combinado sobre sus columnas y con su color.
        for b, (nombre, fuerte, claro, _) in enumerate(excel.BLOQUES_FACTURAS):
            suyas = [i for i, (_, _, bb) in enumerate(excel.COLUMNAS_FACTURAS, 1) if bb == b]
            assert hoja.cell(3, suyas[0]).value == nombre
            assert hoja.cell(3, suyas[0]).fill.fgColor.rgb == "00" + fuerte
            # Los títulos de la fila 4 llevan el color claro del bloque.
            for i in suyas:
                assert hoja.cell(4, i).fill.fgColor.rgb == "00" + claro, (nombre, i)
        combinadas = {str(r) for r in hoja.merged_cells.ranges}
        assert "A3:G3" in combinadas  # LA FACTURA, de la A a la G
        # Ningún bloque se cruza con otro: los títulos de cada uno van seguidos.
        bloques = [b for _, _, b in excel.COLUMNAS_FACTURAS]
        assert bloques == sorted(bloques)

    def test_la_factura_la_entidad_y_el_valor_quedan_fijos(self, db_session):
        _tres(db_session)
        hoja = _libro(db_session)["FACTURAS"]
        assert [hoja.cell(4, c).value for c in (1, 2, 3)] == ["Factura", "Entidad", "Valor"]
        assert hoja.freeze_panes == "D5"
        assert hoja.auto_filter.ref == f"A4:AC{hoja.max_row}"

    def test_arriba_dice_cuantas_y_cuanta_plata_se_ven_con_el_filtro(self, db_session):
        _tres(db_session)
        hoja = _libro(db_session)["FACTURAS"]
        fin = hoja.max_row
        assert hoja["A2"].value == "Con el filtro puesto se ven"
        # SUBTOTAL 103 y 109 no cuentan las filas que el filtro esconde.
        assert hoja["B2"].value == f"=SUBTOTAL(103,A5:A{fin})"
        assert hoja["C2"].value == f"=SUBTOTAL(109,C5:C{fin})"
        assert hoja["B2"].number_format == '#,##0" facturas"'
        assert hoja["C2"].number_format == '"$"#,##0'
        assert "D2:AC2" in {str(r) for r in hoja.merged_cells.ranges}

    def test_ninguna_columna_se_perdio(self):
        titulos = [t for t, _, _ in excel.COLUMNAS_FACTURAS]
        assert len(titulos) == len(set(titulos)) == 29
        for de_siempre in (
            "Envío",
            "Oficio",
            "Factura",
            "Recibido",
            "Fecha factura",
            "NIT",
            "Valor",
            "Correo F.E.",
            "Estado",
            "Resultado",
            "Por qué se devolvió (causa)",
            "Ronda",
            "Subsanaciones",
            "Devoluciones",
            "Escribió el envío",
            "Fecha en que se escribió",
            "Auditó",
            "Oficio de devolución",
            "Días hábiles desde la factura",
            "Meses desde el egreso (RIPS)",
            "El envío ya venía en otro oficio",
            "Días hábiles que tardó Facturación en enviarla",
            "Motivos de las devoluciones que tuvo",
            "Concepto (causa) de esas devoluciones",
        ):
            assert de_siempre in titulos, de_siempre

    def test_columna_que_no_existe_lo_dice(self):
        with pytest.raises(KeyError):
            COL("Columna que no existe")


class TestUnaSolaObservacion:
    def test_si_dicen_lo_mismo_queda_una(self):
        assert excel.una_sola_observacion("SOPORTES OK", "Soportes ok") == "SOPORTES OK"

    def test_si_el_gestor_no_escribio_queda_la_observacion(self):
        assert excel.una_sola_observacion("", "SOPORTES OK") == "SOPORTES OK"
        assert excel.una_sola_observacion(None, None) == ""

    def test_si_dicen_cosas_distintas_van_las_dos(self):
        """«Sin quitar números o datos importantes»: no se pierde nada."""
        juntas = excel.una_sola_observacion("FALTA EL FURIPS", "LLAMAR A FACTURACIÓN")
        assert juntas == "FALTA EL FURIPS\n\nObservaciones: LLAMAR A FACTURACIÓN"

    def test_en_la_hoja_sale_la_observacion_cuando_el_gestor_no_escribio(self, db_session):
        o = _base._oficio(db_session)
        f = _base._factura(db_session, 1, o, "RADICAR", "RADICADA", observaciones="SOPORTES OK")
        _base._evento(db_session, f)
        db_session.commit()
        hoja = _libro(db_session)["FACTURAS"]
        assert hoja.cell(5, COL(excel.OBSERVACION)).value == "SOPORTES OK"
        assert "Observaciones" not in [hoja.cell(4, c).value for c in range(1, 30)]


class TestLosPlazos:
    @pytest.mark.parametrize(
        "texto, estado",
        [
            ("VENCIDA", "VENCIDA"),
            ("VIGENTE (quedan 3 háb.)", "VIGENTE"),
            ("ya radicada", "YA RADICADA"),
            ("sin fecha de factura", "SIN FECHA DE FACTURA"),
            ("A TIEMPO (tardó 4 háb.)", "A TIEMPO"),
            ("TARDÍA (tardó 15 háb., 3 de más)", "TARDÍA"),
            ("", ""),
        ],
    )
    def test_el_estado_va_sin_los_dias(self, texto, estado):
        assert excel.estado_del_plazo(texto) == estado

    def test_la_factura_vieja_dice_vencida_y_sus_dias_aparte(self, db_session):
        o = _base._oficio(db_session)
        f = _base._factura(db_session, 1, o, "PENDIENTE", "NUEVA", f_factura=datetime(2026, 1, 15))
        _base._evento(db_session, f)
        db_session.commit()
        hoja = _libro(db_session)["FACTURAS"]
        assert hoja.cell(5, COL(excel.PLAZO_RAD)).value == "VENCIDA"
        assert hoja.cell(5, COL("Días hábiles desde la factura")).value > 22
        # Facturación la mandó el 20-07, seis meses después: tarde, y en rojo.
        celda = hoja.cell(5, COL(excel.PLAZO_FAC))
        assert celda.value == "TARDÍA"
        assert celda.fill.fgColor.rgb == "00" + excel.ROJO and celda.font.b
        assert hoja.cell(5, COL("Días hábiles que tardó Facturación en enviarla")).value > 12


class TestElNombreDeLaEntidad:
    def test_sin_la_forma_legal_y_sin_adivinar(self):
        assert (
            excel.nombre_corto_de_la_entidad("LA PREVISORA S A COMPAÑIA DE SEGUROS")
            == "LA PREVISORA COMPAÑIA DE SEGUROS"
        )
        assert excel.nombre_corto_de_la_entidad("SEGUROS DEL ESTADO S.A.") == "SEGUROS DEL ESTADO"
        assert excel.nombre_corto_de_la_entidad("ADRES") == "ADRES"
        assert excel.nombre_corto_de_la_entidad("") == ""

    def test_la_razon_social_y_el_nit_siguen_al_lado(self, db_session):
        o = _base._oficio(db_session)
        f = _base._factura(db_session, 1, o)
        _base._evento(db_session, f)
        db_session.commit()
        hoja = _libro(db_session)["FACTURAS"]
        assert hoja.cell(5, COL("Entidad")).value == "ENTIDAD FICTICIA P EPS"
        assert hoja.cell(5, COL("Razón social")).value == "ENTIDAD FICTICIA P EPS"
        assert hoja.cell(5, COL("NIT")).value == "900000010"


class TestElResumen:
    def test_la_tasa_cuenta_solo_las_revisadas(self, db_session):
        """El Excel decía «de cada 100 facturas revisadas» y contaba las pendientes."""
        _tres(db_session)
        rs = _libro(db_session)["RESUMEN"]
        assert rs["B9"].value == "Tasa de devolución"
        assert rs["C9"].value == "=IFERROR(C7/(C6+C7),0)"
        assert "Las pendientes no cuentan" in rs["E9"].value

    def test_trae_los_plazos_y_las_devueltas_al_menos_una_vez(self, db_session):
        _tres(db_session)
        rs = _libro(db_session)["RESUMEN"]
        filas = {rs.cell(f, 2).value: f for f in range(5, 30) if rs.cell(f, 2).value}
        plr = excel._letra(excel.PLAZO_RAD)
        plf = excel._letra(excel.PLAZO_FAC)
        dev = excel._letra("Devoluciones")
        rec = excel._letra("Recibido")
        vencidas = filas["Vencidas para radicar (más de 22 días hábiles)"]
        assert rs.cell(vencidas, 3).value == f'=COUNTIF(FACTURAS!${plr}$5:${plr}$7,"VENCIDA")'
        tarde = filas["Llegaron tarde de Facturación (más de 12 días hábiles)"]
        assert rs.cell(tarde, 3).value == f'=COUNTIF(FACTURAS!${plf}$5:${plf}$7,"TARDÍA")'
        desde = filas["Recibidas desde el 23-09-2026"]
        assert rs.cell(desde, 3).value == (
            f'=COUNTIFS(FACTURAS!${rec}$5:${rec}$7,">="&DATE(2026,9,23))'
        )
        alguna = filas["Devueltas al menos una vez"]
        assert rs.cell(alguna, 3).value == f'=COUNTIF(FACTURAS!${dev}$5:${dev}$7,">0")'
        # Los porcentajes apuntan a sus filas.
        assert rs.cell(filas["   % que llegó tarde desde ese día"], 3).value == (
            f"=IFERROR(C{desde + 1}/C{desde},0)"
        )
        assert rs.cell(filas["   % del consolidado"], 3).value == f"=IFERROR(C{alguna}/C5,0)"

    def test_el_grafico_es_de_barras(self, db_session):
        _tres(db_session)
        rs = _libro(db_session)["RESUMEN"]
        assert [type(g).__name__ for g in rs._charts] == ["BarChart"]


class TestPorGestorYPorEntidad:
    def test_traen_pendientes_y_el_total_cuadra(self, db_session):
        _tres(db_session)
        libro = _libro(db_session)
        for hoja, quien in (("POR GESTOR", "Gestor"), ("POR ENTIDAD", "Entidad")):
            ws = libro[hoja]
            assert [ws.cell(4, c).value for c in range(1, 8)] == [
                quien,
                "Facturas auditadas" if quien == "Gestor" else "Facturas",
                "Listas para radicar",
                "Devueltas",
                "Pendientes",
                "% devolución (de las revisadas)",
                "Valor",
            ]
            total = next(f for f in range(5, 20) if ws.cell(f, 1).value == "TOTAL")
            assert ws.cell(total, 2).value == f"=SUM(B5:B{total - 1})"
            assert ws.cell(total, 5).value == f"=SUM(E5:E{total - 1})"
            assert ws.cell(total, 6).value == f"=IFERROR(D{total}/(C{total}+D{total}),0)"

    def test_la_factura_sin_gestor_tiene_su_fila(self, db_session):
        """La pendiente no tiene gestor en «Auditó»: sin su fila, el total no cuadra."""
        _tres(db_session)
        ws = _libro(db_session)["POR GESTOR"]
        nombres = [ws.cell(f, 1).value for f in range(5, 10)]
        assert nombres[:3] == ["CLAUDIA", "(sin gestor en «Auditó»)", "TOTAL"]
        aud = excel._letra("Auditó")
        assert ws.cell(6, 2).value == f'=COUNTIF(FACTURAS!${aud}$5:${aud}$7,"")'

    def test_por_entidad_trae_todas_y_dice_cuantas(self, db_session):
        """Antes decía «las 25 con más facturas» aunque fueran 13."""
        _tres(db_session)
        ws = _libro(db_session)["POR ENTIDAD"]
        assert ws["A2"].value.startswith("Las 1 entidad(es), de la que más facturas tiene")
        assert "25" not in ws["A2"].value
        assert ws.cell(5, 1).value == "ENTIDAD FICTICIA P EPS"


class TestLasDevueltasAlDetalle:
    def test_cada_fila_tiene_el_alto_de_su_texto(self, db_session):
        o = _base._oficio(db_session)
        corta = _base._factura(db_session, 1, o, "DEVUELTA", "DEVUELTA_PEND_SUBSANACION")
        larga = _base._factura(
            db_session,
            2,
            o,
            "DEVUELTA",
            "DEVUELTA_PEND_SUBSANACION",
            motivo_ultima_devolucion="FALTA LA EPICRISIS. " * 40,
        )
        for f in (corta, larga):
            _base._evento(db_session, f)
        db_session.commit()
        dd = _libro(db_session)["DEVUELTAS AL DETALLE"]
        altos = {dd.cell(f, 4).value: dd.row_dimensions[f].height for f in (5, 6)}
        assert altos[corta.factura] == 30
        assert altos[larga.factura] > 100

    def test_el_alto_no_pasa_del_tope_de_excel(self):
        assert excel._alto_para("X" * 100000, 66) == 409
        assert excel._alto_para("", 66) == 30


class TestComoLeer:
    def _textos(self, db) -> str:
        cl = _libro(db)["CÓMO LEER"]
        return "\n".join(str(cl.cell(f, c).value) for f in range(1, cl.max_row + 1) for c in (2, 3))

    def test_explica_los_bloques_los_colores_y_los_estados(self, db_session):
        _tres(db_session)
        texto = self._textos(db_session)
        for parte in (
            "LOS BLOQUES DE LA HOJA FACTURAS",
            "LOS COLORES",
            "LOS ESTADOS DEL SISTEMA",
            "LOS PLAZOS",
            "EL NOMBRE DE LA ENTIDAD",
            "LO QUE NO CUADRA EN LOS DATOS",
            "QUÉ CAMBIÓ EL 09-12-2026",
        ):
            assert parte in texto, parte
        for nombre, _, _, _ in excel.BLOQUES_FACTURAS:
            assert nombre in texto
        for estado, palabras in ESTADO_EN_PALABRAS.items():
            assert estado in texto and f"Quiere decir: {palabras}." in texto

    def test_lo_que_no_cuadra_lo_dice(self, db_session):
        _tres(db_session)
        texto = self._textos(db_session)
        assert "1 factura(s) no tienen gestor en «Auditó»" in texto

    def test_el_nit_con_dos_nombres(self):
        datos = [
            {"audito": "A", "entidad": "ASEGURADORA SOLIDARIA", "nit": "860524654"},
            {"audito": "A", "entidad": "SOLIDARIA DE COLOMBIA", "nit": "860.524.654"},
            {"audito": "A", "entidad": "OTRA", "nit": "800000000"},
        ]
        avisos = excel.lo_que_no_cuadra(datos)
        assert avisos == [
            "El NIT 860524654 aparece con 2 nombres: «ASEGURADORA SOLIDARIA» y "
            "«SOLIDARIA DE COLOMBIA»."
        ]

    def test_sin_nada_raro_lo_dice_tambien(self):
        assert excel.lo_que_no_cuadra([{"audito": "A", "entidad": "X", "nit": "1"}]) == []


class TestSinFacturas:
    def test_el_libro_sale_igual(self, db_session):
        libro = _libro(db_session)
        assert libro["FACTURAS"]["B2"].value == "=SUBTOTAL(103,A5:A5)"
        assert libro["POR ENTIDAD"].cell(5, 1).value == "TOTAL"
        assert libro["POR GESTOR"].cell(5, 1).value == "TOTAL"


class TestAlImprimir:
    def test_las_hojas_cortas_caben_a_lo_ancho(self, db_session):
        """La explicación de CÓMO LEER se iba a otra hoja, lejos de su título."""
        _tres(db_session)
        libro = _libro(db_session)
        for hoja in ("CÓMO LEER", "RESUMEN", "POR GESTOR", "POR ENTIDAD"):
            ws = libro[hoja]
            assert ws.sheet_properties.pageSetUpPr.fitToPage, hoja
            assert (ws.page_setup.fitToWidth, ws.page_setup.fitToHeight) == (1, 0), hoja


class TestLosGraficos:
    def test_el_eje_arranca_en_cero(self, db_session):
        """Si arranca en 9, la barra de 10 parece la mitad de la de 12."""
        _tres(db_session)
        libro = _libro(db_session)
        for hoja in ("RESUMEN", "POR GESTOR", "POR ENTIDAD"):
            (grafico,) = libro[hoja]._charts
            assert grafico.y_axis.scaling.min == 0, hoja
