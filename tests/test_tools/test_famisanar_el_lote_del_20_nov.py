"""FAMISANAR: el código IUM es de medicamento, y un cruce débil no le gana a la
clase de la glosa.

CASO REAL (lote FAMISANAR_20_NOV, revisado el 25-11-2026). Yesid: «famisanar
me sigue saliendo mal ayudame con esta». FAMISANAR glosó 299 renglones por
$19.943.568. El botón entregó 298 por $19.939.768, y `verificar_objeciones_dgh`
lo daba ROJO por dos servicios glosados por más de lo facturado:

1. **HUS0000583234, el POTASIO CLORURO.** El DGH lo tiene con dos códigos:
   - el CUM 211363-3, 4 ampollas por $15.200;
   - el IUM 1P1061681002100, 3 ampollas por $11.400 (un renglón de 1 y otro
     de 2).

   FAMISANAR glosó 4 ampollas del RPT (U211363-03) y 2 renglones del de
   SICMAFARMA (VND-000494, $3.800 y $7.600). El código IUM no contaba como
   medicamento, así que los del SICMAFARMA se completaron en el CUM, que ya
   estaba glosado entero. Después la regla de los dobles sacó uno, y faltaron
   $3.800.
2. **HUS0000581682, la estancia.** «SE OBJETA ESTANCIA DEL 22 OCT POR
   INOPORTUNIDAD EN REALIZACION DE RMN», CL0101 por $438.400, cruzó débil con
   el CATETER INTRAVENOSO 22, de $5.800, por el «22» de la fecha. Era un día
   de la INTERNACION ($438.400 por día).

QUÉ CUIDA ESTA PRUEBA:
- el código IUM (una cifra, una letra y 13 o 14 cifras) es de medicamento;
- un cruce BAJA cuyo renglón no es de la clase del código de glosa no vale,
  si la factura tiene renglones de esa clase: la objeción se completa con uno
  de su clase, y la traza dice qué cruce se descartó;
- un cruce ALTA no se toca (en el lote del 11-NOV, FAMISANAR glosó con TA0201
  la SALA DE OBSERVACION, y así es);
- la FA0105 («incluido en la estancia») no se toma como glosa de la estancia:
  en el lote del 11-NOV era la GLUCOMETRIA de la HUS0000579049.

Las facturas y los renglones del DGH tienen la forma de los reales. No hay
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
import organizar_objeciones_famisanar as org  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

FAC_POTASIO = "HUS0000900021"
FAC_ESTANCIA = "HUS0000900022"
FAC_GLUCOMETRIA = "HUS0000900023"

_SIN_COBERTURA_MED = (
    "Los medicamentos o APME relacionados en los soportes de cobro no están incluidos en la "
    "respectiva cobertura  SERVICIO SIN COBERTURA    "
)
_RPT = (
    _SIN_COBERTURA_MED + "CLORURO DE POTASIO (RPT) SOLUCION INYECTABLE AMPOLLA POR 1,4 G/10ML   "
    "CÓDIGO   U211363-03 VALOR UNITARIO FACTURADO POR IPS     $      3,800"
)
_SICMAFARMA = (
    _SIN_COBERTURA_MED + "CLORURO DE POTASIO (SICMAFARMA) SOLUCION INYECTABLE AL 149 MG AMPOLLA "
    "POR 10 ML   CÓDIGO   VND-000494 VALOR UNITARIO FACTURADO POR IPS     $      3,800"
)
_ESTANCIA = "AUD EXTRA - SE OBJETA ESTANCIA DEL 22 OCT POR INOPORTUNIDAD EN REALIZACION DE RMN"
_GLUCOMETRIA = (
    "AUD EXTRA - SE RECONOCE GLUCOMETRIA, COMO UNA ACTIVIDAD INCLUIDA EN CONTROL DE CONSTANTES "
    "VITALES REALIZADA POR ENFERMERÍA. POR TANTO, SE RECONOCE INSUMO, LANCETA-TIRA DE "
    "GLUCOMETRÍA SEGÚN VALOR PROMEDIO DE MERCADO SUGERIDO DE $ 3.900, SE GLOSA LA DIFERENCIA. "
    "F1 G1"
)

# Lo que glosó FAMISANAR: (factura, código de glosa, valor, observación).
_GLOSAS = [
    *[(FAC_POTASIO, "CO0701", 3800, _RPT)] * 4,
    (FAC_POTASIO, "CO0701", 3800, _SICMAFARMA),
    (FAC_POTASIO, "CO0701", 7600, _SICMAFARMA),
    (FAC_ESTANCIA, "CL0101", 438400, _ESTANCIA),
    (FAC_GLUCOMETRIA, "FA0105", 800, _GLUCOMETRIA),
]

# El export del DGH: (factura, código, descripción, código de medicamento,
# cantidad, valor). Los medicamentos y los insumos traen el código de
# medicamento; los procedimientos, no.
_POTASIO = "POTASIO CLORURO AMP X 2 MEQ/ML X 10 ML"
_DGH = [
    *[(FAC_POTASIO, "211363-3", _POTASIO, "211363-3", 1, 3800)] * 4,
    (FAC_POTASIO, "1P1061681002100", _POTASIO, "1P1061681002100", 2, 7600),
    (FAC_POTASIO, "1P1061681002100", _POTASIO, "1P1061681002100", 1, 3800),
    (FAC_POTASIO, "19993036-8", "DIPIRONA SODICA 1G/2ML SOL INY", "19993036-8", 3, 1800),
    (FAC_POTASIO, "20200408-1", "OMEPRAZOL AMP X 40 MG", "20200408-1", 1, 5400),
    (FAC_POTASIO, "FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", 1, 5800),
    (FAC_POTASIO, "903859S1", "POTASIO", None, 1, 51400),
    (FAC_POTASIO, "903605", "IONOGRAMA [CLORO SODIO POTASIO Y BICARBONATO O CALCIO]", None, 1, 51300),
    (FAC_POTASIO, "129A02H", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE", None, 6, 2630400),
    (FAC_ESTANCIA, "224249-2", "IOBITRIDOL 300MG/50ML (XENETIX)", "224249-2", 2, 206000),
    (FAC_ESTANCIA, "FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", 1, 5800),
    (FAC_ESTANCIA, "FMQ0114", "CATETER INTRAVENOSO 22", "FMQ0114", 1, 5800),
    (FAC_ESTANCIA, "FMQ0114", "CATETER INTRAVENOSO 22", "FMQ0114", 1, 5800),
    (FAC_ESTANCIA, "FMQ0178-2", "JERINGA DESECHABLE 10 ML", "FMQ0178-2", 3, 3000),
    (FAC_ESTANCIA, "19993029-4", "DIPIRONA SODICA AMP X 2.5 G/5 ML", "19993029-4", 3, 5100),
    (FAC_ESTANCIA, "879112S1", "CRANEO CON CONTRASTE", None, 1, 796600),
    (FAC_ESTANCIA, "129A02H", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE", None, 3, 1315200),
    (FAC_ESTANCIA, "890474H", "INTERCONSULTA POR ESPECIALISTA EN NEUROLOGIA", None, 1, 159900),
    (FAC_ESTANCIA, "890701S1", "CONSULTA DE URGENCIAS", None, 1, 85500),
    (FAC_GLUCOMETRIA, "FMQ0178-2", "JERINGA DESECHABLE 10 ML", "FMQ0178-2", 4, 4000),
    (FAC_GLUCOMETRIA, "20083667-1", "SALBUTAMOL AEROSOL 100 MCG/ DOSIS INHALADOR FCO X 10ML", "20083667-1", 1, 8100),
    (FAC_GLUCOMETRIA, "130A01S1", "HABITACION UNIPERSONAL", None, 4, 2237200),
    (FAC_GLUCOMETRIA, "890783S1", "CONSULTA DE URGENCIAS", None, 1, 85500),
    (FAC_GLUCOMETRIA, "902210S1", "CUADRO HEMATICO O HEMOGRAMA HEMATOCRITO Y LEUCOGRAMA", None, 1, 36000),
    (FAC_GLUCOMETRIA, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", None, 1, 4700),
]  # fmt: skip


def _linea(codigo, nombre="X", cant=1, valor=1000, cod_med=None):
    return cd.LineaDgh(codigo, nombre, "", "", "", cod_med, "", cant, valor)


def _famisanar(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    wb.active.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
    for fila in _GLOSAS:
        wb.active.append(list(fila))
    wb.save(str(ruta))
    return ruta


def _export(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    wb.active.append(["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                      "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                      "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    saldo = {}
    for factura, *_, valor in _DGH:
        saldo[factura] = saldo.get(factura, 0) + valor
    for factura, codigo, nombre, cod_med, cant, valor in _DGH:
        wb.active.append([codigo, nombre, codigo, nombre, cod_med, factura, cant, valor,
                          saldo[factura]])  # fmt: skip
    wb.save(str(ruta))
    return ruta


class TestElIumEsMedicamento:
    @pytest.mark.parametrize(
        ("codigo", "es"),
        [
            ("1P1061681002100", True),  # IUM de 15: el POTASIO CLORURO del 20-NOV
            ("2B10250610001100", True),  # IUM de 16: la BUPIVACAINA del export del 18-NOV
            ("211363-3", True),  # CUM
            ("FMQ0114", False),  # dispositivo, aunque traiga código de medicamento
            ("QX0065", False),  # la VENDA DE ALGODON
        ],
    )
    def test_la_forma_del_codigo(self, codigo, es):
        assert org.es_de_la_clase(_linea(codigo, cod_med=codigo), "medicamento") is es

    def test_sin_codigo_de_medicamento_no_cuenta(self):
        """Un procedimiento nunca trae código de medicamento en el export."""
        assert not org.es_de_la_clase(_linea("1P1061681002100"), "medicamento")


class TestLaClaseDeLaFacturacion:
    @pytest.mark.parametrize(
        ("codigo", "clase"),
        [
            ("FA0101", "estancia"),  # diferencia en las cantidades de la estancia
            ("FA0102", "consulta"),  # consultas incluidas en la estancia
            ("FA0105", None),  # cualquier servicio incluido en la estancia
            ("FA0603", "dispositivo"),
            ("CL0101", "estancia"),
        ],
    )
    def test_incluido_en_la_estancia_no_es_la_estancia(self, codigo, clase):
        assert org.clase_de_la_glosa(codigo) == clase


class TestElCruceDebilContraLaClase:
    _LINEAS = [
        _linea("FMQ0114", "CATETER INTRAVENOSO 22", 1, 5800, "FMQ0114"),
        _linea("129A02H", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE", 3, 1315200),
    ]

    def test_el_cruce_bajo_de_otra_clase_no_vale(self):
        cruce = cd.Cruce(linea=self._LINEAS[0], confianza="BAJA")
        assert org.cruce_contra_la_clase(cruce, "CL0101", self._LINEAS) == "estancia"

    @pytest.mark.parametrize("confianza", ["ALTA", "MEDIA"])
    def test_el_cruce_alto_o_medio_no_se_toca(self, confianza):
        cruce = cd.Cruce(linea=self._LINEAS[0], confianza=confianza)
        assert org.cruce_contra_la_clase(cruce, "CL0101", self._LINEAS) is None

    def test_si_la_factura_no_tiene_de_esa_clase_queda(self):
        cruce = cd.Cruce(linea=self._LINEAS[0], confianza="BAJA")
        assert org.cruce_contra_la_clase(cruce, "CL0101", self._LINEAS[:1]) is None

    def test_si_el_codigo_no_dice_la_clase_queda(self):
        cruce = cd.Cruce(linea=self._LINEAS[0], confianza="BAJA")
        assert org.cruce_contra_la_clase(cruce, "FA0105", self._LINEAS) is None


def test_por_la_pantalla_el_archivo_da_lo_que_glosó_famisanar(tmp_path):
    from app.services import objeciones_dgh_service as svc

    r = svc.procesar(
        [_famisanar(tmp_path / "fam.xlsx").read_bytes()],
        _export(tmp_path / "dgh.xlsx").read_bytes(),
        entidad_id="famisanar",
        fecha="2026-11-25",
    )
    assert r.reglas_ok, r.fallas_reglas
    assert r.objeciones == len(_GLOSAS), "no sale ningún renglón"
    assert r.valor_total == sum(v for _, _, v, _ in _GLOSAS)
    ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active
    cols = [c.value for c in ws[1]]
    filas = [dict(zip(cols, f, strict=True)) for f in ws.iter_rows(min_row=2, values_only=True)]
    por_factura = {}
    for f in filas:
        por_factura.setdefault(f["CRNCXC"], []).append((f["SLNSERPRO"], f["CROVALOBJ"]))
    # El potasio: 4 del RPT en el CUM, los dos del SICMAFARMA en el IUM.
    assert sorted(por_factura[FAC_POTASIO]) == sorted(
        [("211363-3", 3800)] * 4 + [("1P1061681002100", 3800), ("1P1061681002100", 7600)]
    )
    # La estancia, en la INTERNACION; la glucometría de la FA0105, donde estaba.
    assert por_factura[FAC_ESTANCIA] == [("129A02H", 438400)]
    assert por_factura[FAC_GLUCOMETRIA] == [("903883H", 800)]
    # Nada quedó fuera por la regla de los dobles.
    assert not any("NO VA EN EL OBJECIONES" in x["aviso"] for x in r.revisar)
    (estancia,) = [x for x in r.revisar if x["factura"] == FAC_ESTANCIA]
    assert "el cruce débil daba «CATETER INTRAVENOSO 22» (FMQ0114)" in estancia["aviso"]
    assert "que no es de estancia como dice la glosa CL0101" in estancia["aviso"]


def test_por_la_consola_la_traza_dice_que_cruce_se_descartó(tmp_path):
    servicios = cd.leer_servicios_dgh(_export(tmp_path / "dgh.xlsx"))
    trazas: list[dict] = []
    registros = org.construir_registros(
        _famisanar(tmp_path / "fam.xlsx"),
        dt.datetime(2026, 11, 25),
        1,
        "01",
        None,
        servicios_dgh=servicios,
        trazas=trazas,
    )
    (i,) = [n for n, r in enumerate(registros) if r["CRNCXC"] == FAC_ESTANCIA]
    assert registros[i]["SLNSERPRO"] == "129A02H"
    assert trazas[i]["confianza"] == "BAJA"
    assert "la glosa CL0101 es de estancia" in trazas[i]["motivos"]
    assert "el cruce débil daba «CATETER INTRAVENOSO 22»" in trazas[i]["motivos"]


def _armado(ruta: Path, slnserpro: str) -> Path:
    """El OBJECIONES de 16 columnas con la estancia como la dejó el botón."""
    registro = {
        "CDCONSEC": "1",
        "CDFECDOC": dt.datetime(2026, 11, 20),
        "CRNCXC": FAC_ESTANCIA,
        "CROFECOBJ": dt.datetime(2026, 11, 20),
        "CROCLAOBJ": 0,
        "GENUSUARIO4": "999",
        "CRNCONOBJ": "CL0101",
        "SLNSERPRO": slnserpro,
        "CROVALOBJ": 438400,
        "CRDOBSERV": org.construir_crdobserv("CL0101", _ESTANCIA, 438400),
        "CROTIPOBJ": 1,
    }
    org._escribir_hoja([registro], ruta)
    return ruta


class TestAlVolverACruzarElArchivoDelBoton:
    """`--completar --recruzar` sobre el OBJECIONES que dio el botón."""

    def test_la_estancia_sale_del_cateter(self, tmp_path):
        servicios = cd.leer_servicios_dgh(_export(tmp_path / "dgh.xlsx"))
        trazas: list[dict] = []
        regs = org.completar_objeciones_armadas(
            _armado(tmp_path / "O.xlsx", "FMQ0114"), servicios, trazas=trazas, recruzar=True
        )
        assert regs[0]["SLNSERPRO"] == "129A02H"
        assert "CAMBIÓ: el archivo traía FMQ0114 y ahora va 129A02H" in trazas[0]["aviso"]
        assert "el cruce débil daba «CATETER INTRAVENOSO 22»" in trazas[0]["aviso"]

    def test_si_lo_que_traia_es_de_la_clase_se_queda(self, tmp_path):
        servicios = cd.leer_servicios_dgh(_export(tmp_path / "dgh.xlsx"))
        trazas: list[dict] = []
        regs = org.completar_objeciones_armadas(
            _armado(tmp_path / "O.xlsx", "129A02H"), servicios, trazas=trazas, recruzar=True
        )
        assert regs[0]["SLNSERPRO"] == "129A02H"
        assert trazas[0]["confianza"] == "YA VENÍA"


# ─── Los errores de DGH del 20-NOV: la rizotomía con dos códigos ─────────────
#
# Yesid subió el OBJECIONES del 20-NOV y DGH lo devolvió (`errores_3.xlsx`):
# «El TOTAL de conceptos objetados al servicio 031102H (9.488.680,00) es mayor
# que el valor del servicio(5.364.200,00)». FAMISANAR glosó la RIZOTOMIA dos
# veces por $4.744.340, con CL2301 y con SO2301. Yesid, 25-11-2026: «Una, con la
# nota». Y al ver el archivo: «la glosa es por 19 y me da un archivo por 15»:
# lo de la SO2301 se completa en la misma factura, como el copago.

FAC_RIZOTOMIA = "HUS0000900024"
_RIZOTOMIA = (
    "AUD EXTRA - STOP  F. 1G. 1 CL2301/FA2301 /SO2301  RIZOTOMIA LUMBAR NO  PERTINENTE NO "
    "FACTURABLE. SE RELIQUIDA ASI: TOTAL FACTURADO $ 5364200 - $619860A RECONOCER =$ 4744340 "
    "MAYOR VALOR FACTURADO, SE EVIDENCIA SOBREFACTURACION DE SERVICIO."
)


def _lote_rizotomia(tmp_path: Path) -> tuple[bytes, bytes, bytes]:
    fam = openpyxl.Workbook()
    fam.active.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
    for codigo in ("CL2301", "SO2301"):
        fam.active.append([FAC_RIZOTOMIA, codigo, 4744340, _RIZOTOMIA])
    fam.save(str(tmp_path / "fam.xlsx"))
    dgh = openpyxl.Workbook()
    dgh.active.append(["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                       "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                       "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    lineas = [
        ("031102H", "RIZOTOMIA DE RAIZ NERVIO ESPINAL VIA PERCUTANEA", 1, 5364200),
        ("873501", "FLUOROSCOPIA COMO GUÍA PARA PROCEDIMIENTOS", 1, 330300),
        *[("879201", "TOMOGRAFIA COMPUTADA DE COLUMNA", 1, 675900)] * 5,
        *[("879205", "TOMOGRAFIA COMPUTADA DE COLUMNA, COMPLEMENTO A MIELOGRAFIA", 1, 397500)] * 2,
    ]
    saldo = sum(v for *_, v in lineas)  # sin copago
    for codigo, nombre, cant, valor in lineas:
        dgh.active.append([codigo, nombre, codigo, nombre, None, FAC_RIZOTOMIA, cant, valor,
                           saldo])  # fmt: skip
    dgh.save(str(tmp_path / "dgh.xlsx"))
    errores = openpyxl.Workbook()
    errores.active.title = "VALIDACIONIMPORTACION"
    errores.active.append(["Documento", "Validacion", "MensajeValidacion", "FilaValidacion"])
    mensaje = (
        "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle)  _x000d_\nEl TOTAL de "
        "conceptos objetados al servicio 031102H (9.488.680,00) es mayor que el valor del "
        "servicio(5.364.200,00)."
    )
    for _ in range(2):
        errores.active.append(["1", "Detalle Objeción 1", mensaje, None])
    errores.save(str(tmp_path / "errores.xlsx"))
    return tuple((tmp_path / n).read_bytes() for n in ("fam.xlsx", "dgh.xlsx", "errores.xlsx"))


def test_la_rizotomia_va_una_vez_con_la_nota_y_el_archivo_da_el_total(tmp_path):
    from app.services import objeciones_dgh_service as svc

    fam, dgh, errores = _lote_rizotomia(tmp_path)
    r = svc.procesar([fam], dgh, entidad_id="famisanar", fecha="2026-11-25", errores=[errores])
    assert r.reglas_ok, r.fallas_reglas
    assert r.valor_total == 2 * 4744340, "el archivo da lo que glosó FAMISANAR"
    ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active
    filas = list(ws.iter_rows(min_row=2, values_only=True))
    assert [(f[9], f[10], f[13]) for f in filas] == [
        ("CL2301", "031102H", 4744340),
        # La SO2301: lo que le queda a la rizotomía, y lo demás en la factura.
        ("SO2301", "031102H", 619860),
        ("SO2301", "879201", 3379500),
        ("SO2301", "879205", 744980),
    ]
    assert filas[0][14].endswith(
        "NOTA: también está glosado por otro código (SO2301 $4.744.340), pero no se "
        "encuentra facturada la cantidad necesaria.$4744340"
    )
    completados = [x for x in r.revisar if x["aviso"].startswith("COMPLETADO POR LA GLOSA")]
    assert len(completados) == 3
    (sale,) = [x for x in r.revisar if x["aviso"].startswith("NO VA EN EL OBJECIONES")]
    assert sale["codigo_glosa"] == "SO2301"
    assert any("El archivo da lo que glosó FAMISANAR" in a for a in r.avisos)
    assert any("Ahora va por $5.364.200, dentro de lo que vale" in a for a in r.avisos)
    # El mensaje de DGH ya está resuelto: no se repite como «no lo corrige».
    assert not any("que no son de valor" in a for a in r.avisos)
