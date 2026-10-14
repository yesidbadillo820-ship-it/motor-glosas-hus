"""El acta en el modelo 2026, armada con la hoja del ingeniero (06-10-2026).

Pedido de Yesid, con MODELO_ACTA_2026.xlsm, HOJA_DE_TRABAJO_XXXX_2026.xlsx y
el PDF del acta N° 868 (COLMENA ARL): «la pasé el modelo del acta que
necesitamos, pero que no sea en xlsm sino en xlsx… esa hoja de trabajo es la
que nosotros le pedimos al ingeniero… hay datos como las celdas observación
nota crédito, abogado asignado, valor aceptado en trámite glosa inicial,
centro de costo, cuenta contable, valor refacturar que también deben ir
llenos». Y, ya con el acta descargada: «en el Excel deben salir ajustadas las
letras para que todo se pueda ver bien».

Lo que decidió (06-10-2026), y lo que cuidan estas pruebas:

  · lo que entra a la mesa es la glosa MENOS lo aceptado en trámite (el
    «VALOR PENDIENTE POR CONCILIAR» del modelo);
  · el ratificado se calcula solo, como en el modelo: P = M − N − O;
  · las firmas se escriben al abrir la mesa y salen al pie del acta;
  · lo que la hoja del ingeniero no trae sale del motor (centro de costo y
    cuenta) o de la mesa (observación de la nota crédito, valor a
    refacturar).
"""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from app.services import acta_conciliacion_armar as armador
from app.services.acta_conciliacion_excel import Acta, LineaActa, leer_acta, revisar

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_2026.xlsx"

pytestmark = pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")

# Los títulos tal cual vienen en HOJA_DE_TRABAJO_XXXX_2026.xlsx, con sus
# espacios de más y sus saltos de línea.
TITULOS_INGENIERO = [
    "N°",
    "ENTIDAD",
    "NIT",
    "FACTURA",
    "FECHA DE INGRESO",
    "FECHA DE EGRESO",
    "FECHA DE FACTURA",
    "FECHA DE RADICACION",
    "VALOR FACTURA",
    "SALDO (ACTUALIZADO A LA CONCILIACION)",
    "TIPO DE OBJECION\nDEVOLUCION\nGLOSA INICIAL",
    "FECHA DE OBJECCION ",
    "CODIGO DE GLOSA ",
    "TIPO GLOSA \nADM-MIX-MED",
    "TIPIFICACION",
    "CONCEPTO DE GLOSA INICIAL",
    "MOTIVO GLOSA INICIAL  ",
    "VALOR DE LA GLOSA INICIAL ",
    "VALOR ACEPTADO EN TRAMITE INICIAL ",
    "RESPUESTA GLOSA  INICIAL  ",
    "FECHA DE RESPUESTA GLOSA INICILA ENTIDAD",
    "FECHA DE OBJECCION GLOSA RATIFICADA",
    "CODIGO DE GLOSA  RATIFICADA",
    "CONCEPTO DE GLOSA RATIFICADA",
    "MOTIVO GLOSA RATIFICADA",
    "VALOR DE LA GLOSA RATIFICADA",
    "CONCEPTO DE NOTA CREDITO ",
    "NOTA CREDITO NUMERO",
    "VALOR NC",
    "CONCEPTO DE NOTA DEBITO",
    "NOTA CREDITO NOTA DEBITO",
    "VALOR ND",
    "ABOGADO ASIGNADO (ACTUALIZADO)",
]


def _renglon(n, factura, cod, tipo, tipificacion, motivo, glosa, en_tramite, abogado="GROW"):
    fila = {t: None for t in TITULOS_INGENIERO}
    fila.update(
        {
            "N°": n,
            "ENTIDAD": "COLMENA ARL",
            "NIT": 800226175,
            "FACTURA": factura,
            "FECHA DE FACTURA": datetime(2025, 2, 23),
            "FECHA DE RADICACION": datetime(2025, 3, 10),
            "VALOR FACTURA": 8201884,
            "CODIGO DE GLOSA ": cod,
            "TIPO GLOSA \nADM-MIX-MED": tipo,
            "TIPIFICACION": tipificacion,
            "CONCEPTO DE GLOSA INICIAL": "CONCEPTO GENERAL",
            "MOTIVO GLOSA INICIAL  ": motivo,
            "VALOR DE LA GLOSA INICIAL ": glosa,
            "VALOR ACEPTADO EN TRAMITE INICIAL ": en_tramite,
            "RESPUESTA GLOSA  INICIAL  ": "RE9901",
            "ABOGADO ASIGNADO (ACTUALIZADO)": abogado,
        }
    )
    return [fila[t] for t in TITULOS_INGENIERO]


def _hoja_del_ingeniero(*renglones, oculta_con_datos: bool = False) -> bytes:
    """Como la plantilla del ingeniero: título en la fila 1, títulos en la 2.
    Con `oculta_con_datos`, una hoja OCULTA con glosas de otra entidad, como
    las que trajo la plantilla (GLOSAS, TRAMITES… con datos de Nueva EPS)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "HOJA DE TRABAJO"
    ws.append(["HOJA DE TRABAJO CONCILIACIONES"])
    ws.append(TITULOS_INGENIERO)
    for r in renglones:
        ws.append(r)
    wb.create_sheet("ABOGADOS").append(["ABOGADO", "GROW"])
    if oculta_con_datos:
        oculta = wb.create_sheet("GLOSAS")
        oculta.sheet_state = "hidden"
        oculta.append(["FACTURA", "VALOR GLOSA INICIAL", "CODIGO DE GLOSA"])
        oculta.append(["HUS0000999999", 777000, "TA0201"])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _la_868() -> bytes:
    return _hoja_del_ingeniero(
        _renglon(
            1,
            "HUS0000353483",
            "CL0801",
            "MIXTA",
            "PERTINENCIA",
            "SE GLOSA 19491 - GLUCOSA",
            819900,
            0,
        ),
        _renglon(
            2,
            "HUS0000353483",
            "AU0101",
            "ADM",
            "AUTORIZACION",
            "SE GLOSA 38131 - HABITACION",
            4384600,
            100000,
        ),
    )


def _entrada(contenido: bytes | None = None, **encabezado):
    return armador.preparar_un_archivo(
        contenido or _la_868(), armador.Encabezado(numero_acta="868", **encabezado)
    )


# ══════════════════════════════════════════════════════════════════════════
class TestLaHojaDelIngeniero:
    def test_se_reconoce_con_sus_propios_titulos(self):
        e = _entrada()
        assert e.forma == armador.FORMA_HOJA_DE_TRABAJO and e.hoja == "HOJA DE TRABAJO"
        assert [x.cod_glosa for x in e.resultado.acta.lineas] == ["CL0801", "AU0101"]
        assert [x.glosa_inicial for x in e.resultado.acta.lineas] == [819900, 4384600]

    def test_trae_lo_aceptado_en_tramite_y_el_abogado(self):
        x = _entrada().resultado.acta.lineas[1]
        assert x.valor_aceptado_tramite == 100000
        assert x.abogado == "GROW"

    def test_a_la_mesa_entra_la_glosa_menos_lo_aceptado_en_tramite(self):
        acta = _entrada().resultado.acta
        assert acta.lineas[1].pendiente == 4284600
        assert acta.lineas[1].por_conciliar == 4284600
        assert acta.valor_a_conciliar_declarado == 819900 + 4284600

    def test_lo_aceptado_en_tramite_nunca_pasa_de_la_glosa(self):
        hoja = _hoja_del_ingeniero(
            _renglon(1, "HUS0000353483", "TA0201", "ADM", "TARIFAS", "X", 1000, 5000)
        )
        x = _entrada(hoja).resultado.acta.lineas[0]
        assert x.valor_aceptado_tramite == 1000 and x.por_conciliar == 0

    def test_el_motivo_manda_sobre_el_concepto(self):
        """El acta 868 lleva el motivo («SE GLOSA 19491 - GLUCOSA…»): el
        concepto solo dice la familia."""
        x = _entrada().resultado.acta.lineas[0]
        assert x.descripcion == "SE GLOSA 19491 - GLUCOSA"

    def test_el_tipo_que_trae_la_hoja_se_usa_tal_cual(self):
        """«MIXTA» en una pertinencia la escribió una persona: no se pregunta
        otra vez. «ADM» es la forma corta de ADMINISTRATIVA."""
        e = _entrada()
        assert [x.tipo_glosa for x in e.resultado.acta.lineas] == ["MIXTA", "ADMINISTRATIVA"]
        assert e.resultado.avisos == []

    def test_la_entidad_y_el_nit_llenan_lo_que_no_se_escribio(self):
        e = _entrada()
        assert e.encabezado.razon_social == "COLMENA ARL"
        assert e.encabezado.nit == "800226175"

    def test_lo_escrito_en_la_pantalla_manda_sobre_la_hoja(self):
        e = _entrada(razon_social="ARL COLMENA S.A.", nit="1")
        assert e.encabezado.razon_social == "ARL COLMENA S.A." and e.encabezado.nit == "1"

    def test_la_plantilla_vacia_no_se_arma_con_las_hojas_ocultas(self):
        """La plantilla que llegó el 06-10 traía la hoja visible vacía y,
        escondidas, glosas reales de Nueva EPS. Subirla sin llenar no puede
        abrir una mesa con las glosas de otra entidad."""
        with pytest.raises(ValueError, match="No se reconoció"):
            _entrada(_hoja_del_ingeniero(oculta_con_datos=True))

    def test_llena_la_hoja_visible_y_lo_oculto_no_se_suma(self):
        e = _entrada(
            _hoja_del_ingeniero(
                _renglon(1, "HUS0000353483", "TA0201", "ADM", "TARIFAS", "X", 1000, 0),
                oculta_con_datos=True,
            )
        )
        assert [x.factura for x in e.resultado.acta.lineas] == ["HUS0000353483"]


@pytest.mark.parametrize(
    "escrito,queda",
    [
        ("ADM", "ADMINISTRATIVA"),
        ("ADMINISTRATIVO", "ADMINISTRATIVA"),
        ("MIX", "MIXTA"),
        ("Médico", "MEDICO"),
        ("MED", "MEDICO"),
        ("◄ DEFINIR", ""),
        ("OTRA COSA", "OTRA COSA"),
    ],
)
def test_las_formas_cortas_del_tipo(escrito, queda):
    assert armador.tipo_escrito(escrito) == queda


# ══════════════════════════════════════════════════════════════════════════
def _acta_de_la_mesa(firmas=None, n: int = 0) -> tuple[bytes, Acta]:
    """Como sale de la mesa: con lo acordado y lo que el motor completa."""
    lineas = [
        LineaActa(
            0,
            item="1",
            factura="HUS0000353483",
            fecha_factura="2025-02-23",
            cod_glosa="CL0801",
            tipificacion="PERTINENCIA",
            tipo_glosa="MIXTA",
            descripcion="SE GLOSA 19491 - GLUCOSA",
            valor_factura=8201884,
            glosa_inicial=819900,
            acepta_ips=635100,
            levanta_entidad=184800,
            # Con su concepto: desde el 13-10-2026 la revisión marca el
            # renglón aceptado cuya frase no dice por qué.
            texto_conciliacion="EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR CONCEPTO DE, MAYOR VALOR",
            observacion_nc="EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR CONCEPTO DE, MAYOR VALOR",
            abogado="GROW",
            centro_costo="N/A",
            cuenta_contable="N/A",
        ),
        LineaActa(
            0,
            item="2",
            factura="HUS0000353483",
            cod_glosa="AU0101",
            glosa_inicial=4384600,
            valor_aceptado_tramite=100000,
            acepta_ips=2413296,
            levanta_entidad=1000000,
            texto_conciliacion="LA EPS RATIFICA LA DIFERENCIA",
            valor_refacturar=5000,
        ),
    ]
    lineas += [
        LineaActa(0, item=str(3 + i), factura="HUS0000401107", cod_glosa="TA2301", glosa_inicial=10)
        for i in range(n)
    ]
    acta = Acta(nit="800226175", razon_social="COLMENA ARL", lineas=lineas, firmas=firmas or [])
    enc = armador.Encabezado(nit="800226175", razon_social="COLMENA ARL", numero_acta="868")
    libro = armador.escribir_en_modelo(
        armador.Resultado(acta=acta), MODELO.read_bytes(), enc, marcar_pendientes=False
    )
    return libro, acta


def _hoja(libro: bytes):
    return openpyxl.load_workbook(BytesIO(libro))["ACTA"]


class TestLasColumnasQueDebenIrLlenas:
    def test_cada_dato_va_a_su_columna_del_modelo(self):
        ws = _hoja(_acta_de_la_mesa()[0])
        assert ws["R12"].value.startswith("EN CONCILIACION ESE HUS ACEPTA")  # obs. nota crédito
        assert ws["S12"].value == "GROW"  # abogado asignado
        assert ws["T13"].value == 100000  # aceptado en glosa inicial
        assert (ws["U12"].value, ws["V12"].value) == ("N/A", "N/A")  # centro y cuenta
        assert ws["W13"].value == 5000  # valor refacturar

    def test_el_pendiente_por_conciliar_es_lo_que_entra_a_la_mesa(self):
        """No lo que queda: con M = lo que queda, el ratificado (M − N − O)
        saldría negativo."""
        ws = _hoja(_acta_de_la_mesa()[0])
        assert ws["M12"].value == 819900
        assert ws["M13"].value == 4284600

    def test_el_ratificado_es_la_formula_del_modelo(self):
        ws = _hoja(_acta_de_la_mesa(n=3)[0])
        for fila in range(12, 17):
            assert ws[f"P{fila}"].value == f"=M{fila}-N{fila}-O{fila}"

    def test_la_fecha_va_como_fecha(self):
        """Y con formato día/mes/año: el modelo trae el gringo (05-21-26)."""
        ws = _hoja(_acta_de_la_mesa()[0])
        assert ws["F12"].value == datetime(2025, 2, 23)
        assert ws["F12"].number_format == "DD/MM/YYYY"

    def test_se_abre_con_letra_que_se_lee(self):
        """Yesid, con el acta 11 (06-10-2026): «siento que todo está muy
        pequeño, que no se ve nada». El modelo se abría al 40 %; con los
        renglones en Arial 10, al 75 % quedaban en 7,5 puntos (14-10-2026)."""
        ws = _hoja(_acta_de_la_mesa()[0])
        assert ws.sheet_view.zoomScale == armador.ZOOM_DEL_ACTA == 100

    def test_la_factura_no_se_pierde_al_correrse_a_la_derecha(self):
        """21 columnas: quedan fijos los títulos y las columnas hasta la
        factura (ITEM, ACTA, NUMERO FACTURA)."""
        ws = _hoja(_acta_de_la_mesa()[0])
        assert ws.freeze_panes == "F12"

    def test_el_total_no_repite_el_rotulo_y_suma_lo_aceptado(self):
        """El modelo trae «TOTAL» en I13 y un 0 escrito a mano en N13 (el
        total de lo que acepta la IPS)."""
        ws = _hoja(_acta_de_la_mesa()[0])
        fila = [ws.cell(14, c).value for c in range(1, 25)]
        assert "TOTALES" not in fila
        assert ws["N14"].value == "=SUM(N12:N13)"
        assert ws["M9"].value == "=M14"  # VALOR A CONCILIAR


class TestLoQueSeLeeDeVuelta:
    def test_el_ratificado_sin_calcular_se_calcula_al_leer(self):
        """openpyxl escribe la fórmula pero no su resultado: hasta que Excel
        guarde el libro, la celda se lee vacía."""
        acta = leer_acta(_acta_de_la_mesa()[0])
        assert acta.lineas[0].ratificado == 0
        assert acta.lineas[1].ratificado == 4284600 - 2413296 - 1000000
        assert acta.lineas[1].valor_aceptado_tramite == 100000
        assert acta.lineas[1].valor_refacturar == 5000
        assert acta.lineas[0].abogado == "GROW"

    def test_y_cuadra(self):
        assert revisar(leer_acta(_acta_de_la_mesa()[0]))["hallazgos"] == []

    def test_un_renglon_sin_tocar_no_cuenta_como_ratificado(self):
        """La fórmula lo muestra ratificado entero; la mesa no dijo nada."""
        acta = leer_acta(_acta_de_la_mesa(n=2)[0])
        nuevo = acta.lineas[2]
        assert nuevo.ratificado == 10 and nuevo.sin_decidir
        assert nuevo.resultado == "PENDIENTE"
        resumen = revisar(acta)
        assert resumen["lineas_pendientes"] == 2 and resumen["hallazgos"] == []
        # En el resumen, lo que la fórmula da por ratificado va como pendiente.
        assert resumen["ratificado_sin_decidir"] == 20
        assert resumen["pendiente_calculado"] == 20
        assert resumen["ratificado"] == 871304

    def test_y_vuelve_a_la_mesa_sin_repartir(self):
        e = armador.preparar_un_archivo(_acta_de_la_mesa(n=1)[0], armador.Encabezado())
        nuevo = e.resultado.acta.lineas[2]
        assert (nuevo.ratificado, nuevo.pendiente) == (0, 10)
        assert e.resultado.acta.lineas[1].ratificado == 871304

    def test_formulas_que_no_son_sumas_ni_restas_no_se_adivinan(self):
        wb = openpyxl.load_workbook(BytesIO(_acta_de_la_mesa()[0]))
        wb["ACTA"]["P12"] = "=MAX(M12,N12)"
        buf = BytesIO()
        wb.save(buf)
        assert leer_acta(buf.getvalue()).lineas[0].ratificado == 0


class TestLaRevisionConLoAceptadoEnTramite:
    def _linea(self, **campos):
        base = {"glosa_inicial": 1000, "valor_aceptado_tramite": 300, "pendiente": 700}
        base.update(campos)
        return LineaActa(0, factura="HUS1", texto_conciliacion="ACUERDO", **base)

    def test_repartir_lo_aceptado_en_tramite_otra_vez_es_hallazgo(self):
        acta = Acta(lineas=[self._linea(levanta_entidad=1000)])
        problemas = [h["problema"] for h in revisar(acta)["hallazgos"]]
        assert "reparte más de lo glosado" in problemas
        assert "300 aceptados en trámite" in revisar(acta)["hallazgos"][0]["detalle"]

    def test_repartir_justo_lo_que_entro_cuadra(self):
        acta = Acta(lineas=[self._linea(acepta_ips=200, levanta_entidad=500)])
        assert revisar(acta)["hallazgos"] == []
        assert acta.lineas[0].resultado == "CONCILIADA"

    def test_lo_aceptado_entero_en_tramite(self):
        acta = Acta(lineas=[self._linea(valor_aceptado_tramite=1000, pendiente=0)])
        assert acta.lineas[0].resultado == "ACEPTADA EN TRÁMITE"

    def test_el_valor_a_conciliar_es_lo_que_entra_a_la_mesa(self):
        acta = Acta(lineas=[self._linea(acepta_ips=700)], valor_a_conciliar_declarado=700)
        assert revisar(acta)["hallazgos"] == []
        assert revisar(acta)["por_conciliar"] == 700


# ══════════════════════════════════════════════════════════════════════════
TECNICO = {
    "nombre": "JOHAN SEBASTIAN ACUÑA RESTREPO",
    "cargo": "TÉCNICO EN GLOSAS Y CONCILIACIONES",
    "correo": "glosas@hus.gov.co",
}
MEDICO = {"nombre": "LEYDI ZULAY GONZALEZ CONTRERAS", "cargo": "AUDITOR MÉDICO", "correo": ""}
EPS = {"nombre": "PERSONA DE LA EPS", "cargo": "AUDITORA", "correo": "a@eps.com"}


class TestLasFirmas:
    def test_las_del_hospital_van_arriba_como_en_la_868(self):
        ws = _hoja(_acta_de_la_mesa([TECNICO, MEDICO, {}, {}])[0])
        pie = 14
        assert ws.cell(pie + 16, 6).value == TECNICO["nombre"]
        assert ws.cell(pie + 17, 6).value == TECNICO["cargo"]
        assert ws.cell(pie + 18, 6).value == TECNICO["correo"]
        assert ws.cell(pie + 16, 16).value == MEDICO["nombre"]
        assert ws.cell(pie + 17, 16).value == MEDICO["cargo"]
        assert ws.cell(pie + 15, 15).value == armador.ENTIDAD_HOSPITAL

    def test_sin_firmas_de_la_eps_el_acta_termina_en_las_del_hospital(self):
        """Como la 868: dos firmas y nada debajo. Tampoco queda suelto el
        «TECNICO DE GLOSAS Y DEVOLUCIONES» que el modelo trae escrito."""
        ws = _hoja(_acta_de_la_mesa([TECNICO, MEDICO])[0])
        assert str(ws.print_area).endswith("$X$32")
        textos = [c.value for fila in ws.iter_rows(min_row=33) for c in fila if c.value]
        assert textos == []

    def test_la_eps_firma_abajo_con_su_nombre_encima(self):
        ws = _hoja(_acta_de_la_mesa([TECNICO, MEDICO, EPS])[0])
        assert ws["E37"].value == "COLMENA ARL"
        assert ws["F38"].value == EPS["nombre"]
        assert ws["F39"].value == EPS["cargo"]  # en vez del «TECNICO DE GLOSAS…»
        assert ws["O37"].value is None  # la segunda casilla de la EPS, sin rótulo
        assert str(ws.print_area).endswith("$X$46")

    def test_sin_ninguna_firma_el_pie_queda_como_el_modelo(self):
        ws = _hoja(_acta_de_la_mesa()[0])
        assert ws["F39"].value == "TECNICO DE GLOSAS Y DEVOLUCIONES"
        assert str(ws.print_area).endswith("$X$46")

    def test_se_leen_de_vuelta_cada_una_con_su_cargo(self):
        """Las firmas van lado a lado: antes el cargo de la izquierda quedaba
        en la firma de la derecha."""
        acta = leer_acta(_acta_de_la_mesa([TECNICO, MEDICO, EPS])[0])
        assert [f["nombre"] for f in acta.firmas] == [
            TECNICO["nombre"],
            MEDICO["nombre"],
            EPS["nombre"],
        ]
        assert acta.firmas[0]["cargo"] == TECNICO["cargo"]
        assert acta.firmas[1]["cargo"] == MEDICO["cargo"]
        assert acta.firmas[1].get("correo", "") == ""

    def test_un_acta_empezada_trae_sus_firmas_a_la_mesa(self):
        e = armador.preparar_un_archivo(
            _acta_de_la_mesa([TECNICO, MEDICO])[0], armador.Encabezado()
        )
        assert [f["nombre"] for f in e.resultado.acta.firmas] == [
            TECNICO["nombre"],
            MEDICO["nombre"],
        ]


# ══════════════════════════════════════════════════════════════════════════
class TestTodoElTextoSeVe:
    """Yesid (06-10-2026): «en el Excel deben salir ajustadas las letras para
    que todo se pueda ver bien». Los renglones del modelo miden 21,75 puntos
    con letra de 17: una descripción de tres líneas se veía cortada."""

    def _con(self, descripcion: str):
        libro, _ = _acta_de_la_mesa()
        wb = openpyxl.load_workbook(BytesIO(libro))
        acta = Acta(
            lineas=[
                LineaActa(
                    0,
                    item="1",
                    factura="HUS0000353483",
                    cod_glosa="CL0801",
                    glosa_inicial=10,
                    descripcion=descripcion,
                )
            ]
        )
        del wb
        return _hoja(
            armador.escribir_en_modelo(
                armador.Resultado(acta=acta), MODELO.read_bytes(), armador.Encabezado()
            )
        )

    def test_un_renglon_corto_no_crece_de_mas(self):
        ws = self._con("CORTA")
        assert ws.row_dimensions[12].height < 50

    def test_el_renglon_crece_con_el_texto(self):
        largo = "SE GLOSA 19491 - GLUCOSA |||| SE GLOSA 19498 - MAGNESIO " * 3
        corto = self._con("CORTA").row_dimensions[12].height
        ws = self._con(largo)
        # Desde el 13-10-2026 los renglones van en Arial 10: el texto ocupa
        # menos que con la Bookman 17 del modelo, pero igual pide varias líneas.
        assert ws.row_dimensions[12].height > 2 * corto
        assert ws["J12"].alignment.wrap_text

    def test_un_texto_que_no_cabe_baja_la_letra_de_esa_celda(self):
        """Excel no deja una fila de más de 409 puntos: en vez de cortar el
        texto, la letra de esa celda baja (hasta 8)."""
        ws = self._con("PALABRA " * 400)
        assert ws.row_dimensions[12].height <= 409
        assert ws["J12"].font.sz < 10
        assert ws["E12"].font.sz == 10  # las demás celdas no se tocan

    @pytest.mark.parametrize(
        "texto,letras,lineas",
        [("", 10, 1), ("UNO DOS", 10, 1), ("UNO DOS TRES", 10, 2), ("A" * 25, 10, 3)],
    )
    def test_cuenta_las_lineas_como_excel(self, texto, letras, lineas):
        assert armador._lineas_de_texto(texto, letras) == lineas

    def test_cada_salto_de_linea_cuenta(self):
        assert armador._lineas_de_texto("A\nB\nC", 50) == 3


def test_la_fecha_que_no_es_fecha_queda_como_estaba():
    assert armador._fecha_de_verdad("SIN FECHA") == "SIN FECHA"
    assert armador._fecha_de_verdad("23/02/2025") == datetime(2025, 2, 23)
    assert armador._fecha_de_verdad(date(2025, 2, 23)) == date(2025, 2, 23)
