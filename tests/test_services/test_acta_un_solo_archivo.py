"""El acta de la mesa se arma con UN solo archivo (05-10-2026).

CASO REAL. Yesid iba a conciliar con la EPS S.O.S. y subió su hoja de
trabajo («HOJA_DE_TRABAJO_S.O.S.xlsx»): el motor no la reconoció. Pedía dos
archivos —la lista de facturas y el consolidado de la EPS— y la hoja de
trabajo no es ninguno de los dos: ya trae las facturas Y las glosas juntas,
con sus propios nombres de columna (CODIGO DE GLOSA, CONCEPTO DE GLOSA
INICIAL, VALOR GLOSA INICIAL) y el encabezado en la fila 2. Además, leída
como «lista», devolvía 14.103 «facturas» que eran cualquier número del libro.

Pidió: «que con solo subir un archivo como este me arme el acta… ya sea con
solo facturas o un modelo ya con más cosas rellenadas». Lo que se cuida acá:

  · la hoja de trabajo se lee de la hoja correcta del libro, aunque el libro
    traiga otras hojas con datos de otras entidades;
  · un acta ya empezada se carga con TODO lo que ya trae: no se borra lo
    conciliado ni se cambia lo que el auditor escribió;
  · lo que el auditor escribió de forma explícita (la tipificación) manda
    sobre lo que el motor deduciría;
  · un archivo que no es ninguna de las dos cosas se rechaza diciendo qué
    se esperaba.
"""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from app.services import acta_conciliacion_armar as armador
from app.services.acta_conciliacion_excel import leer_acta

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_modelo.xlsm"

# Los encabezados tal cual vienen en la hoja de trabajo real (con el espacio
# de más en «CODIGO DE GLOSA », que también viene así).
ENCABEZADO_HOJA = [
    "FACTURA",
    "VALOR FACTURA",
    "FECHA INGRESO",
    "FECHA ENGRESO",
    "FECHA FACTURA",
    "FECHA RADICACION FACTURA",
    "ENVIO",
    "FECHA DE OBJECCION",
    "CODIGO DE GLOSA ",
    "TIPIFICACION",
    "CONCEPTO DE GLOSA INICIAL",
    "VALOR GLOSA INICIAL",
    "OBSERVACION",
    "ABOGADO",
]


def _renglon(factura, cod, tipificacion, concepto, valor):
    return [
        factura,
        555100,
        datetime(2025, 8, 16),
        datetime(2025, 8, 16),
        datetime(2026, 5, 21),
        datetime(2026, 6, 5),
        "180270",
        datetime(2026, 6, 26),
        cod,
        tipificacion,
        concepto,
        valor,
        None,
        None,
    ]


def _hoja_de_trabajo(*renglones, otras_hojas: dict | None = None, primera: str = "") -> bytes:
    """Un libro como el de S.O.S.: una fila suelta arriba, el encabezado en la
    fila 2 y, si se pide, otras hojas con datos que NO son de la mesa."""
    wb = openpyxl.Workbook()
    ws = wb.active
    if primera:
        ws.title = primera
        ws.append(["RESUMEN DE LA CARTERA"])
        ws.append(["Total", 123456789])
        ws = wb.create_sheet("BASE TOTAL")
    else:
        ws.title = "BASE TOTAL"
    ws.append([555100, "13 DIAS", None, "SOAT PLENO"])
    ws.append(ENCABEZADO_HOJA)
    for r in renglones:
        ws.append(r)
    for nombre, filas in (otras_hojas or {}).items():
        otra = wb.create_sheet(nombre)
        for f in filas:
            otra.append(f)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


SOS = [
    _renglon("HUS0000515888", "CO0801    ", "COBERTURA", "SERVICIO NO SE ENCUENTRA", 25100),
    _renglon("HUS0000515888", "CO0701    ", "COBERTURA", "SERVICIO NO SE ENCUENTRA", 16800),
    _renglon("HUS0000515888", "CO0601    ", "COBERTURA", "FMQ0113 CATETER", 5800),
]

# Las hojas de otras entidades que traía el libro real (Clínica Chicamocha,
# Nueva EPS): tienen columna FACTURA, pero no son las glosas de esta mesa.
DE_OTRA_ENTIDAD = {
    "GLOSAS": [
        ["ESTADO", "FacturaCartera.Tercero", "NO GLOSA O DEV.", "FACTURA", "Observaciones"],
        ["Glosa_Inicial", "890209698", "175638", "HUS0000461686", "Administrativo"],
        ["Glosa_Inicial", "890209698", "178416", "HUS0000469583", "Administrativo"],
    ],
    "NOTAS": [
        ["FacturaN", "Num_Nota", "Valor_Nota"],
        ["HUS0000227985", "46688", 607400],
    ],
}


# ══════════════════════════════════════════════════════════════════════════
class TestLaHojaDeTrabajo:
    def test_se_reconoce_y_arma_el_acta_con_sus_renglones(self):
        e = armador.preparar_un_archivo(
            _hoja_de_trabajo(*SOS), armador.Encabezado(razon_social="S.O.S.")
        )
        assert e.forma == armador.FORMA_HOJA_DE_TRABAJO
        assert e.hoja == "BASE TOTAL"
        assert e.facturas == ["515888"]
        lineas = e.resultado.acta.lineas
        assert [x.glosa_inicial for x in lineas] == [25100, 16800, 5800]
        assert e.resultado.acta.valor_a_conciliar_declarado == 47700
        assert e.resultado.acta.cantidad_facturas_declarada == 1

    def test_cada_columna_va_a_su_casilla_del_acta(self):
        x = armador.preparar_un_archivo(
            _hoja_de_trabajo(*SOS), armador.Encabezado()
        ).resultado.acta.lineas[0]
        assert x.factura == "HUS0000515888"
        assert x.cod_glosa == "CO0801"  # sin los espacios que traía
        assert x.descripcion == "SERVICIO NO SE ENCUENTRA"
        assert x.valor_factura == 555100
        # La FECHA FACTURA, no la fecha de ingreso del paciente.
        assert x.fecha_factura == "2026-05-21"

    def test_cobertura_queda_administrativa_sin_preguntar(self):
        e = armador.preparar_un_archivo(_hoja_de_trabajo(*SOS), armador.Encabezado())
        assert {(x.tipificacion, x.tipo_glosa) for x in e.resultado.acta.lineas} == {
            ("COBERTURA", "ADMINISTRATIVA")
        }
        assert e.resultado.avisos == []

    def test_el_radicado_queda_vacio(self):
        """Decisión de Yesid (05-10-2026): la hoja de trabajo no trae el
        radicado de la EPS y no se rellena con el número del envío."""
        e = armador.preparar_un_archivo(_hoja_de_trabajo(*SOS), armador.Encabezado())
        assert {x.radicado for x in e.resultado.acta.lineas} == {""}

    def test_las_otras_hojas_del_libro_no_se_meten_al_acta(self):
        e = armador.preparar_un_archivo(
            _hoja_de_trabajo(*SOS, otras_hojas=DE_OTRA_ENTIDAD), armador.Encabezado()
        )
        assert e.facturas == ["515888"]
        assert e.otras_hojas == ["GLOSAS", "NOTAS"]

    def test_la_tabla_se_encuentra_aunque_no_este_en_la_primera_hoja(self):
        e = armador.preparar_un_archivo(
            _hoja_de_trabajo(*SOS, primera="RESUMEN"), armador.Encabezado()
        )
        assert e.hoja == "BASE TOTAL" and len(e.resultado.acta.lineas) == 3
        assert e.otras_hojas == ["RESUMEN"]

    def test_la_tipificacion_escrita_por_el_auditor_manda(self):
        """Regla del repo: un valor explícito del auditor se usa tal cual. Un
        TA es TARIFAS por su familia, pero si la hoja dice FACTURACION, va
        FACTURACION."""
        hoja = _hoja_de_trabajo(_renglon("HUS0000515888", "TA0201", "FACTURACION", "X", 100))
        x = armador.preparar_un_archivo(hoja, armador.Encabezado()).resultado.acta.lineas[0]
        assert (x.tipificacion, x.tipo_glosa) == ("FACTURACION", "ADMINISTRATIVA")

    def test_una_tipificacion_sin_decidir_se_deduce_del_codigo(self):
        hoja = _hoja_de_trabajo(_renglon("HUS0000515888", "TA0201", "◄ DEFINIR", "X", 100))
        x = armador.preparar_un_archivo(hoja, armador.Encabezado()).resultado.acta.lineas[0]
        assert x.tipificacion == "TARIFAS"

    def test_la_pertinencia_sigue_siendo_del_medico(self):
        hoja = _hoja_de_trabajo(_renglon("HUS0000515888", "CL0301", "PERTINENCIA", "X", 100))
        e = armador.preparar_un_archivo(hoja, armador.Encabezado())
        assert e.resultado.acta.lineas[0].tipo_glosa == ""
        assert "MIXTA o MÉDICO" in e.resultado.avisos[0].motivo

    def test_lo_aprendido_en_otra_mesa_llena_la_pertinencia(self):
        hoja = _hoja_de_trabajo(_renglon("HUS0000515888", "CL0301", "PERTINENCIA", "X", 100))
        e = armador.preparar_un_archivo(
            hoja, armador.Encabezado(), memoria_de=lambda fs: {("515888", "CL0301"): "MIXTA"}
        )
        assert e.resultado.acta.lineas[0].tipo_glosa == "MIXTA"
        assert e.resultado.avisos == []


class TestUnArchivoQueNoSirve:
    def test_se_dice_que_se_esperaba(self):
        wb = openpyxl.Workbook()
        wb.active.append(["hola", "mundo"])
        buf = BytesIO()
        wb.save(buf)
        with pytest.raises(ValueError, match="VALOR GLOSA INICIAL"):
            armador.preparar_un_archivo(buf.getvalue(), armador.Encabezado())

    def test_un_libro_con_solo_hojas_de_otra_entidad_tampoco_sirve(self):
        """Tiene FACTURA, pero no el valor glosado: no es la hoja de la mesa."""
        wb = openpyxl.Workbook()
        for f in DE_OTRA_ENTIDAD["GLOSAS"]:
            wb.active.append(f)
        buf = BytesIO()
        wb.save(buf)
        with pytest.raises(ValueError, match="No se reconoció el archivo"):
            armador.preparar_un_archivo(buf.getvalue(), armador.Encabezado())


class TestLaListaDeFacturasConEncabezado:
    def test_solo_se_lee_la_columna_factura(self):
        """Antes se leía TODO número del libro: el valor de la factura
        (555100) salía como si fuera la factura HUS0000555100."""
        assert armador.leer_lista_facturas(_hoja_de_trabajo(*SOS)) == ["515888"]

    def test_la_lista_pelada_de_siempre_sigue_funcionando(self):
        wb = openpyxl.Workbook()
        for f in ("HUS0000542497", "542498", "HUS542499"):
            wb.active.append([f])
        buf = BytesIO()
        wb.save(buf)
        assert armador.leer_lista_facturas(buf.getvalue()) == ["542497", "542498", "542499"]


# ══════════════════════════════════════════════════════════════════════════
def _acta_empezada(encabezado: armador.Encabezado | None = None) -> bytes:
    """Un acta SINAC del formato oficial, trabajada a medias: el primer
    renglón ya conciliado, el segundo sin repartir y el tercero (CL) con el
    tipo por decidir."""
    hoja = _hoja_de_trabajo(
        _renglon("HUS0000515888", "TA0201", "TARIFAS", "MAYOR VALOR", 1000),
        _renglon("HUS0000515888", "CO0801", "COBERTURA", "NO CONTRATADO", 400),
        _renglon("HUS0000515999", "CL0301", "PERTINENCIA", "NO PERTINENTE", 250),
    )
    enc = encabezado or armador.Encabezado(
        nit="900000001",  # de prueba
        razon_social="SERVICIO OCCIDENTAL DE SALUD S.O.S.",
        numero_acta="SOS-01",
        periodo="OCT 2026",
        fecha_conciliacion=date(2026, 10, 5),
    )
    e = armador.preparar_un_archivo(hoja, enc)
    libro = armador.escribir_en_modelo(e.resultado, MODELO.read_bytes(), enc)

    wb = openpyxl.load_workbook(BytesIO(libro), keep_vba=True)
    ws = wb["ACTA"]
    fila_enc, col = armador._fila_encabezado_tabla(ws)
    primera = fila_enc + 1
    ws.cell(primera, col["acepta_ips"], 300)
    ws.cell(primera, col["levanta_entidad"], 700)
    ws.cell(primera, col["texto_conciliacion"], "SE ACEPTA EL MAYOR VALOR DE LA CONSULTA")
    buf = BytesIO()
    wb.save(buf)
    return armador._reponer_lo_que_openpyxl_se_lleva(buf.getvalue(), libro)


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestUnActaYaEmpezada:
    def test_se_reconoce_como_acta(self):
        e = armador.preparar_un_archivo(_acta_empezada(), armador.Encabezado())
        assert e.forma == armador.FORMA_ACTA and e.hoja == "ACTA"
        assert e.facturas == ["515888", "515999"]
        assert len(e.resultado.acta.lineas) == 3

    def test_lo_ya_conciliado_no_se_borra(self):
        x = armador.preparar_un_archivo(
            _acta_empezada(), armador.Encabezado()
        ).resultado.acta.lineas[0]
        assert (x.acepta_ips, x.levanta_entidad, x.ratificado) == (300, 700, 0)
        assert x.texto_conciliacion == "SE ACEPTA EL MAYOR VALOR DE LA CONSULTA"
        assert x.pendiente == 0

    def test_lo_que_falta_queda_pendiente_por_su_valor(self):
        lineas = armador.preparar_un_archivo(
            _acta_empezada(), armador.Encabezado()
        ).resultado.acta.lineas
        assert lineas[1].pendiente == 400 and lineas[1].glosa_inicial == 400

    def test_la_casilla_del_medico_sigue_avisada(self):
        e = armador.preparar_un_archivo(_acta_empezada(), armador.Encabezado())
        assert e.resultado.acta.lineas[2].tipo_glosa == ""
        assert [a.factura for a in e.resultado.avisos] == ["HUS0000515999"]

    def test_el_encabezado_se_toma_del_acta(self):
        e = armador.preparar_un_archivo(_acta_empezada(), armador.Encabezado())
        assert e.encabezado.numero_acta == "SOS-01"
        assert e.encabezado.razon_social == "SERVICIO OCCIDENTAL DE SALUD S.O.S."
        assert e.encabezado.fecha_conciliacion == date(2026, 10, 5)

    def test_lo_que_el_auditor_escribe_en_la_pantalla_manda(self):
        e = armador.preparar_un_archivo(_acta_empezada(), armador.Encabezado(numero_acta="SOS-02"))
        assert e.encabezado.numero_acta == "SOS-02"
        assert e.encabezado.razon_social == "SERVICIO OCCIDENTAL DE SALUD S.O.S."

    def test_un_acta_vieja_con_cobertura_sin_decidir_se_completa(self):
        """El caso de ACTA_SINAC_NUEVA (1).xlsx: cuatro renglones CO4601 que
        el armador de antes dejaba en «◄ DEFINIR» porque no conocía la
        familia CO. Hoy son COBERTURA / ADMINISTRATIVA."""
        acta = leer_acta(_acta_empezada())
        acta.lineas[1].tipificacion = "◄ DEFINIR"
        acta.lineas[1].tipo_glosa = "◄ DEFINIR"
        resultado, _ = armador.desde_acta(acta, armador.Encabezado())
        x = resultado.acta.lineas[1]
        assert (x.tipificacion, x.tipo_glosa) == ("COBERTURA", "ADMINISTRATIVA")

    def test_el_tipo_que_escribio_el_auditor_no_se_cambia(self):
        acta = leer_acta(_acta_empezada())
        acta.lineas[0].tipo_glosa = "MIXTA"
        resultado, _ = armador.desde_acta(acta, armador.Encabezado())
        assert resultado.acta.lineas[0].tipo_glosa == "MIXTA"

    def test_un_encabezado_sin_nit_no_se_lee_como_la_etiqueta_vecina(self):
        """Antes, con el NIT vacío, el motor leía como NIT el texto
        «Razon Social :» de la casilla de al lado."""
        acta = leer_acta(_acta_empezada(armador.Encabezado(numero_acta="1")))
        assert acta.nit == "" and acta.razon_social == ""
