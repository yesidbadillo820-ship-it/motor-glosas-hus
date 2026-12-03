"""Armar el ACTA SINAC desde la lista de facturas y el archivo de la EPS.

EL TRABAJO QUE REEMPLAZA. Antes de cada mesa alguien copiaba a mano, renglón
por renglón, los datos del consolidado de la EPS al formato del acta. Cien
facturas son más de doscientos renglones con nueve datos cada uno: media
jornada, y un número mal copiado se discute en la mesa como si fuera cierto.

LO QUE ESTAS PRUEBAS CUIDAN:

  · Que el cruce por número de factura funcione **en los tres formatos** en
    que aparece (`HUS0000542497`, `542497`, `HUS542497`). Si la llave falla,
    el acta sale vacía y no se sabe por qué.
  · Que la tipificación deducida sea la del Manual Único, verificada contra
    el acta 709 del Dispensario: CL→PERTINENCIA, FA→FACTURACIÓN,
    SO→SOPORTES, TA→TARIFAS.
  · Que **las de pertinencia NO se rellenen solas**. Se reparten entre MIXTA
    y MÉDICO según el caso clínico; en una mesa, un tipo mal puesto manda la
    glosa al abogado equivocado.
  · Que el acta generada la pueda leer y cuadrar el módulo que ya existía.
"""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base

# El armador importa este modelo perezosamente (dentro de las funciones), así
# que sin traerlo acá `create_all` no crea su tabla y la prueba de la memoria
# falla con «no such table».
from app.models.db import ConciliacionTipificacionRecord  # noqa: F401
from app.services import acta_conciliacion_armar as armador
from app.services.acta_conciliacion_armar import (
    Encabezado,
    armar,
    clave_factura,
    cod_glosa_normalizado,
    factura_larga,
    leer_archivo_eps,
    leer_lista_facturas,
)
from app.services.acta_conciliacion_excel import leer_acta, revisar

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_2026.xlsx"

# Los encabezados tal como los manda la EPS del Dispensario.
CABECERA_EPS = [
    "ESM REGIONALIZADORA",
    "UNIDAD SATELITE",
    "NIT IPS",
    "NOMBRE IPS",
    "MODALIDAD",
    "NUMERO CONTRATO",
    "LOTE",
    "RADICADO",
    "PREFIJO",
    "FACTURA",
    "FECHA ATENCION",
    "FECHA RADICACION",
    "MES RADICACION",
    "TIPO IDENTIFICACION",
    "IDENTIFICACION",
    "NOMBRES Y APELLIDOS",
    "VALOR FACTURA",
    "# GLOSA",
    "CODIGO CONCEPTO DE GLOSA",
    "MOTIVO DE GLOSA",
    "VALOR OBJETADO",
    "SERVICIO OBJETADO",
    "CODIGO RESPUESTA",
    "VALOR ACEPTADO RESPUESTA IPS",
    "VALOR LEVANTADADO RESPUESTA IPS",
    "VALOR RATIFICADO RESPUESTA IPS",
    "FECHA ACTA RESPUESTA",
    "NUMERO ACTA RESPUESTA",
]


def _excel(filas: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    for fila in filas:
        ws.append(fila)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _glosa_eps(factura, cod, valor, motivo="MOTIVO", valor_factura=1_000_000, acta="AR002328"):
    fila = [""] * len(CABECERA_EPS)
    fila[7] = "560611"  # RADICADO
    fila[8] = "HUS"  # PREFIJO
    fila[9] = factura  # FACTURA
    fila[10] = date(2025, 9, 1)  # FECHA ATENCION
    fila[11] = date(2025, 10, 7)  # FECHA RADICACION
    fila[16] = valor_factura  # VALOR FACTURA
    fila[18] = cod  # CODIGO CONCEPTO DE GLOSA
    fila[19] = motivo  # MOTIVO DE GLOSA
    fila[20] = valor  # VALOR OBJETADO
    fila[27] = acta  # NUMERO ACTA RESPUESTA
    return fila


def _archivo_eps(glosas: list[list]) -> bytes:
    return _excel([CABECERA_EPS] + glosas)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


# ══════════════════════════════════════════════════════════════════════════
class TestLaLlaveDelCruce:
    """Si la llave falla, el acta sale vacía y en silencio."""

    @pytest.mark.parametrize(
        "escrito", ["HUS0000542497", "542497", "HUS542497", "hus0000542497", 542497]
    )
    def test_la_misma_factura_escrita_de_cinco_formas(self, escrito):
        assert clave_factura(escrito) == "542497"

    def test_el_acta_la_quiere_con_ceros_y_prefijo(self):
        assert factura_larga("542497") == "HUS0000542497"
        assert factura_larga("HUS542497") == "HUS0000542497"

    def test_lo_que_no_es_una_factura_no_inventa_una(self):
        assert clave_factura("") == "" and clave_factura(None) == ""
        assert factura_larga("SIN NUMERO") == ""


class TestElCodigoDeGlosa:
    @pytest.mark.parametrize(
        "crudo,esperado",
        [
            ("CL03 01 CALIDAD-HONORARIOS PROFESIONALES", "CL0301"),
            ("so23 01 SOPORTES-OTROS PROCEDIMIENTOS", "SO2301"),
            ("TA02 01", "TA0201"),
            ("CO46 01 COBERTURA-COBERTURA SIN AGOTAR", "CO4601"),
        ],
    )
    def test_se_lee_como_lo_escribe_la_eps(self, crudo, esperado):
        assert cod_glosa_normalizado(crudo) == esperado

    def test_lo_ilegible_devuelve_vacio_no_un_invento(self):
        assert cod_glosa_normalizado("GLOSA TOTAL") == ""
        assert cod_glosa_normalizado(None) == ""


# ══════════════════════════════════════════════════════════════════════════
class TestLeerLosDosArchivos:
    def test_la_lista_es_una_columna_sin_encabezado(self):
        crudo = _excel([["HUS0000542497"], ["HUS0000542501"], ["HUS0000542627"]])
        assert leer_lista_facturas(crudo) == ["542497", "542501", "542627"]

    def test_si_trae_encabezado_no_se_cuela_como_factura(self):
        crudo = _excel([["FACTURA"], ["HUS0000542497"]])
        assert leer_lista_facturas(crudo) == ["542497"]

    def test_una_factura_repetida_se_cuenta_una_vez(self):
        crudo = _excel([["542497"], ["HUS0000542497"], ["542501"]])
        assert leer_lista_facturas(crudo) == ["542497", "542501"]

    def test_se_conserva_el_orden_del_auditor(self):
        """Es el orden con el que va a trabajar en la mesa."""
        crudo = _excel([["543084"], ["542497"], ["542501"]])
        assert leer_lista_facturas(crudo) == ["543084", "542497", "542501"]

    def test_las_columnas_de_la_eps_se_buscan_por_nombre(self):
        """Cada EPS manda el consolidado en otro orden; un índice fijo lee
        todo corrido en cuanto agregan una columna al principio."""
        filas, idx = leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "TA0201", 6685)]))
        assert len(filas) == 1
        assert idx["factura"] == 9 and idx["valor_objetado"] == 20
        assert filas[0]["valor_objetado"] == 6685

    def test_valor_factura_no_le_roba_la_columna_a_factura(self):
        """«FACTURA» aparece dentro de «VALOR FACTURA»: si el emparejado no
        es exacto, el número de factura sale siendo un valor en pesos."""
        filas, _ = leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "TA0201", 100)]))
        assert clave_factura(filas[0]["factura"]) == "542497"

    def test_un_archivo_sin_encabezado_reconocible_no_revienta(self):
        filas, idx = leer_archivo_eps(_excel([["hola"], ["mundo"]]))
        assert filas == [] and idx == {}


# ══════════════════════════════════════════════════════════════════════════
class TestLaTipificacionQueSeDeduce:
    @pytest.mark.parametrize(
        "cod,tipificacion,tipo",
        [
            ("FA0301", "FACTURACION", "ADMINISTRATIVA"),
            ("SO3601", "SOPORTES", "ADMINISTRATIVA"),
            ("TA0201", "TARIFAS", "ADMINISTRATIVA"),
        ],
    )
    def test_las_tres_deterministas_salen_completas(self, cod, tipificacion, tipo):
        r = armar(
            ["542497"],
            leer_archivo_eps(_archivo_eps([_glosa_eps("542497", cod, 100)]))[0],
            Encabezado(),
        )
        linea = r.acta.lineas[0]
        assert (linea.tipificacion, linea.tipo_glosa) == (tipificacion, tipo)
        assert r.avisos == []

    def test_pertinencia_se_tipifica_pero_NO_se_reparte_sola(self):
        """Mixta o médica lo decide un médico auditor. Rellenarlo con la más
        común manda la glosa al abogado equivocado."""
        r = armar(
            ["542497"],
            leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "CL0301", 100)]))[0],
            Encabezado(),
        )
        linea = r.acta.lineas[0]
        assert linea.tipificacion == "PERTINENCIA"
        assert linea.tipo_glosa == "", "se rellenó una decisión clínica"
        assert len(r.avisos) == 1 and "MIXTA" in r.avisos[0].motivo

    def test_una_familia_que_el_acta_modelo_no_usa_se_avisa(self):
        """SA (seguimiento a acuerdos) no está en el acta. No se le inventa una
        tipificación: se avisa para que la escriba una persona."""
        r = armar(
            ["542497"],
            leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "SA0101", 100)]))[0],
            Encabezado(),
        )
        assert r.acta.lineas[0].tipificacion == ""
        assert len(r.avisos) == 1 and "SA" in r.avisos[0].motivo

    @pytest.mark.parametrize(
        ("cod", "tipificacion"), [("CO4601", "COBERTURA"), ("AU0201", "AUTORIZACION")]
    )
    def test_cobertura_y_autorizacion_son_administrativas(self, cod, tipificacion):
        """Decisión de Yesid (05-10-2026), con la hoja de trabajo de S.O.S.:
        CO y AU son ADMINISTRATIVA, la misma regla del archivo de OBJECIONES
        para DGH. Antes salían marcadas para que las definiera una persona."""
        r = armar(
            ["542497"],
            leer_archivo_eps(_archivo_eps([_glosa_eps("542497", cod, 100)]))[0],
            Encabezado(),
        )
        linea = r.acta.lineas[0]
        assert linea.tipificacion == tipificacion
        assert linea.tipo_glosa == "ADMINISTRATIVA"
        assert r.avisos == []


# ══════════════════════════════════════════════════════════════════════════
class TestElCruce:
    def _dos_facturas(self):
        return _archivo_eps(
            [
                _glosa_eps("542497", "TA0201", 6685),
                _glosa_eps("542497", "SO3601", 12000),
                _glosa_eps("999999", "FA0301", 50000),
            ]
        )

    def test_solo_entran_las_facturas_de_la_lista(self):
        r = armar(["542497"], leer_archivo_eps(self._dos_facturas())[0], Encabezado())
        assert len(r.acta.lineas) == 2
        assert r.fuera_de_lista == ["999999"]

    def test_una_factura_de_la_lista_sin_glosas_se_dice(self):
        r = armar(["542497", "542501"], leer_archivo_eps(self._dos_facturas())[0], Encabezado())
        assert r.sin_glosas == ["542501"]

    def test_el_acta_sigue_el_orden_de_la_lista_no_el_de_la_eps(self):
        eps = _archivo_eps([_glosa_eps("111111", "TA0201", 10), _glosa_eps("222222", "TA0201", 20)])
        r = armar(["222222", "111111"], leer_archivo_eps(eps)[0], Encabezado())
        assert [x.factura for x in r.acta.lineas] == ["HUS0000222222", "HUS0000111111"]

    def test_los_totales_los_calcula_el_motor(self):
        r = armar(["542497"], leer_archivo_eps(self._dos_facturas())[0], Encabezado())
        assert r.acta.cantidad_facturas_declarada == 1
        assert r.acta.valor_a_conciliar_declarado == 18685

    def test_nada_llega_repartido_a_la_mesa(self):
        """Aceptar, levantar y ratificar se escriben EN la audiencia."""
        r = armar(["542497"], leer_archivo_eps(self._dos_facturas())[0], Encabezado())
        for x in r.acta.lineas:
            assert (x.acepta_ips, x.levanta_entidad, x.ratificado) == (0.0, 0.0, 0.0)
            assert x.pendiente == x.glosa_inicial


# ══════════════════════════════════════════════════════════════════════════
class TestLaMemoria:
    """«Son las mismas cuentas de siempre»: lo que se decidió una vez no se
    vuelve a preguntar."""

    def test_lo_que_decidio_una_persona_llena_la_proxima_acta(self, db):
        eps = leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "CL0301", 100)]))[0]

        primera = armar(["542497"], eps, Encabezado())
        assert primera.acta.lineas[0].tipo_glosa == ""
        assert len(primera.avisos) == 1

        # El médico auditor la reparte en la mesa y se guarda.
        primera.acta.lineas[0].tipo_glosa = "MEDICO"
        parte = armador.aprender(
            db, primera.acta.lineas, numero_acta="710", usuario="med@hus.gov.co"
        )
        assert parte["nuevas"] == 1

        segunda = armar(["542497"], eps, Encabezado(), memoria=armador.memoria_de(db, ["542497"]))
        assert segunda.acta.lineas[0].tipo_glosa == "MEDICO"
        assert segunda.avisos == [], "volvió a preguntar algo que ya sabía"

    def test_no_se_aprende_de_una_casilla_sin_resolver(self, db):
        eps = leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "CL0301", 100)]))[0]
        r = armar(["542497"], eps, Encabezado())
        parte = armador.aprender(db, r.acta.lineas)
        assert parte["nuevas"] == 0 and parte["sin_dato"] == 1

    def test_tampoco_de_la_marca_de_pendiente(self, db):
        eps = leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "CL0301", 100)]))[0]
        r = armar(["542497"], eps, Encabezado())
        r.acta.lineas[0].tipo_glosa = armador._MARCA_FALTA_HUMANO
        assert armador.aprender(db, r.acta.lineas)["nuevas"] == 0

    def test_cambiar_de_opinion_actualiza_en_vez_de_duplicar(self, db):
        eps = leer_archivo_eps(_archivo_eps([_glosa_eps("542497", "CL0301", 100)]))[0]
        r = armar(["542497"], eps, Encabezado())
        r.acta.lineas[0].tipo_glosa = "MIXTA"
        armador.aprender(db, r.acta.lineas)
        r.acta.lineas[0].tipo_glosa = "MEDICO"
        parte = armador.aprender(db, r.acta.lineas)
        assert parte["actualizadas"] == 1
        assert armador.memoria_de(db, ["542497"])[("542497", "CL0301")] == "MEDICO"

    def test_sin_facturas_no_consulta_la_base(self, db):
        assert armador.memoria_de(db, []) == {}


# ══════════════════════════════════════════════════════════════════════════
@pytest.mark.skipif(not MODELO.is_file(), reason="falta plantillas/ACTA_SINAC_2026.xlsx")
class TestElArchivoQueSaleAlaMesa:
    def _acta(self):
        eps = leer_archivo_eps(
            _archivo_eps(
                [
                    _glosa_eps("542497", "TA0201", 6685, valor_factura=82085),
                    _glosa_eps("542501", "SO3601", 12000, valor_factura=50000),
                    _glosa_eps("542627", "CL0301", 79407, valor_factura=3757260),
                ]
            )
        )[0]
        enc = Encabezado(
            nit="901541137",
            razon_social="DISPENSARIO MEDICO",
            fecha_conciliacion=date(2026, 9, 8),
            numero_acta="710",
            periodo="SEP 2026",
        )
        r = armar(["542497", "542501", "542627"], eps, enc)
        return armador.escribir_en_modelo(r, MODELO.read_bytes(), enc), r

    def test_sale_en_xlsx_sin_macros(self):
        """Pedido de Yesid (06-10-2026): «es mejor que salga en .xlsx». La
        macro del modelo revisaba el cuadre y sacaba el PDF: las dos cosas
        las hace el motor en «Acta de la mesa (Excel)»."""
        import zipfile

        libro, _ = self._acta()
        z = zipfile.ZipFile(BytesIO(libro))
        assert not any("vbaProject" in n for n in z.namelist())
        assert "spreadsheetml.sheet.main+xml" in z.read("[Content_Types].xml").decode()

    def test_el_modulo_que_ya_existia_la_puede_leer(self):
        libro, _ = self._acta()
        acta = leer_acta(libro)
        assert len(acta.lineas) == 3
        assert acta.nit == "901541137"
        assert acta.lineas[0].factura == "HUS0000542497"
        assert acta.lineas[0].cod_glosa == "TA0201"
        assert acta.lineas[0].glosa_inicial == 6685

    def test_y_cuadra_sin_un_solo_hallazgo(self):
        """No basta con llenarla: tiene que salir cuadrada."""
        libro, _ = self._acta()
        assert revisar(leer_acta(libro))["hallazgos"] == []

    def test_lo_que_falta_decidir_queda_a_la_vista(self):
        """Una celda vacía en un acta de cien renglones se pasa por alto."""
        libro, _ = self._acta()
        acta = leer_acta(libro)
        pertinencia = next(x for x in acta.lineas if x.cod_glosa == "CL0301")
        assert armador._MARCA_FALTA_HUMANO in pertinencia.tipo_glosa

    def test_la_cantidad_de_facturas_no_sale_en_pesos(self):
        """El acta 14 de FAMISANAR (27-11-2026) decía «CANTIDAD FACTURAS: $ 14», y la de
        EMSSANAR del 03-12-2026, «$ 10»: la casilla del modelo trae formato de plata."""
        libro, _ = self._acta()
        ws = openpyxl.load_workbook(BytesIO(libro))["ACTA"]
        rotulo = next(
            c for fila in ws.iter_rows(max_row=12) for c in fila if c.value == "CANTIDAD FACTURAS"
        )
        casilla = next(
            ws.cell(rotulo.row, col)
            for col in range(rotulo.column + 1, rotulo.column + 6)
            if ws.cell(rotulo.row, col).value not in (None, "")
        )
        assert casilla.value == 3
        assert "$" not in casilla.number_format, casilla.number_format
        # Las de plata siguen en pesos: solo cambia la cuenta de facturas.
        assert "$" in ws.cell(rotulo.row, casilla.column + 2).number_format

    def test_el_encabezado_se_escribe_pese_a_las_celdas_combinadas(self):
        """El formato trae casi todo el encabezado combinado, y openpyxl solo
        deja escribir en la celda de arriba a la izquierda del grupo."""
        libro, r = self._acta()
        acta = leer_acta(libro)
        assert acta.razon_social and "DISPENSARIO" in acta.razon_social.upper()
        assert acta.cantidad_facturas_declarada == 3
        # En el modelo 2026, «VALOR A CONCILIAR» es la suma de la columna
        # PENDIENTE POR CONCILIAR (M9 = M13): una fórmula, que Excel calcula.
        ws = openpyxl.load_workbook(BytesIO(libro))["ACTA"]
        assert ws["M9"].value == f"=M{acta.fila_total}"


# ══════════════════════════════════════════════════════════════════════════
def _generar(n_lineas: int = 3) -> bytes:
    glosas = [_glosa_eps(f"5{i:05d}", "TA0201", 1000 + i) for i in range(n_lineas)]
    eps = leer_archivo_eps(_archivo_eps(glosas))[0]
    enc = Encabezado(nit="901541137", razon_social="DISPENSARIO MEDICO", numero_acta="710")
    r = armar([armador.clave_factura(g[9]) for g in glosas], eps, enc)
    return armador.escribir_en_modelo(r, MODELO.read_bytes(), enc)


def _problemas_del_paquete(crudo: bytes) -> list[str]:
    """Lo que hace que Excel abra un libro diciendo «[Reparado]», revisado
    sin Excel: piezas sin tipo, enlaces a piezas que no están, piezas que
    nadie usa, nombres que apuntan a una hoja equivocada y selecciones en un
    panel que la hoja no tiene (el aviso de «recuperar contenido» del
    06-10-2026)."""
    import posixpath
    import re
    import zipfile
    from xml.etree import ElementTree

    z = zipfile.ZipFile(BytesIO(crudo))
    partes = set(z.namelist())
    tipos = z.read("[Content_Types].xml").decode("utf-8")
    por_extension = set(re.findall(r'Default Extension="([^"]+)"', tipos))
    por_nombre = {n.lstrip("/") for n in re.findall(r'Override PartName="([^"]+)"', tipos)}
    problemas = []
    usadas = {"[Content_Types].xml"}
    for rels in (n for n in partes if n.endswith(".rels")):
        usadas.add(rels)
        carpeta = posixpath.dirname(posixpath.dirname(rels))
        for destino, modo in re.findall(
            r'Target="([^"]+)"(?:\s+TargetMode="([^"]+)")?', z.read(rels).decode("utf-8")
        ):
            if modo == "External":
                problemas.append(f"{rels} enlaza un archivo de afuera: {destino}")
                continue
            ruta = posixpath.normpath(
                destino.lstrip("/") if destino.startswith("/") else posixpath.join(carpeta, destino)
            )
            usadas.add(ruta)
            if ruta not in partes:
                problemas.append(f"{rels} apunta a {ruta}, que no está")
    for n in partes:
        if n.endswith("/"):
            continue
        if n not in usadas:
            problemas.append(f"{n} quedó suelta: ninguna relación la usa")
        if n not in por_nombre and n.rsplit(".", 1)[-1] not in por_extension:
            problemas.append(f"{n} no tiene tipo declarado")
        if n.endswith(".xml"):
            ElementTree.fromstring(z.read(n))  # que sea XML bien formado
    for n in sorted(partes):
        if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n):
            hoja = z.read(n).decode("utf-8")
            if re.search(r'<selection [^>]*pane="', hoja) and "<pane " not in hoja:
                problemas.append(f"{n} tiene una selección en un panel que no existe")
    libro = z.read("xl/workbook.xml").decode("utf-8")
    hojas = re.findall(r'<sheet [^>]*name="([^"]+)"', libro)
    for nombre, local, ref in re.findall(
        r'<definedName name="([^"]+)"[^>]*?(?:localSheetId="(\d+)")?[^>]*>([^<]*)<', libro
    ):
        if local and int(local) >= len(hojas):
            problemas.append(f"el nombre {nombre} apunta a una hoja que no existe")
        elif local and "!" in ref and ref.split("!")[0].strip("'") != hojas[int(local)]:
            problemas.append(f"el nombre {nombre} de {hojas[int(local)]} apunta a {ref}")
    return problemas


@pytest.mark.skipif(not MODELO.is_file(), reason="falta plantillas/ACTA_SINAC_2026.xlsx")
class TestElActaNoSaleReparada:
    """CASO REAL (06-10-2026): Yesid abrió «ACTA_SINAC_6.xlsm» y Excel dijo
    «[Reparado]». Ya había pasado el 07-09: openpyxl no edita el .xlsm, lo
    RECONSTRUYE, y no sabe guardar el botón de la macro. El arreglo de
    entonces —reponer a mano las piezas que se llevaba— dejaba piezas sueltas
    (el control del botón y la configuración de la impresora, sin nadie que
    las usara). Desde el 06-10 el acta sale en .xlsx, sin macros.

    Un acta que Excel tiene que reparar es un acta que el auditor no sabe si
    puede firmar."""

    @pytest.mark.parametrize("n", [1, 9, 300])
    def test_el_paquete_no_tiene_nada_que_reparar(self, n):
        assert _problemas_del_paquete(_generar(n)) == []

    def test_el_acta_real_que_salio_reparada_si_tenia_piezas_sueltas(self):
        """El revisor de arriba sí ve lo que tenía el acta reparada: armada
        como antes (con las macros y las piezas repuestas a mano)."""
        import zipfile

        viejo = BytesIO()
        with zipfile.ZipFile(BytesIO(_generar(3))) as nuevo, zipfile.ZipFile(viejo, "w") as z:
            for n in nuevo.namelist():
                z.writestr(n, nuevo.read(n))
            z.writestr(
                "xl/ctrlProps/ctrlProp1.xml",
                '<formControlPr xmlns="http://schemas.microsoft.com/office/spreadsheetml'
                '/2009/9/main" objectType="Button" lockText="1"/>',
            )
        assert any("suelta" in p for p in _problemas_del_paquete(viejo.getvalue()))

    def test_el_acta_que_pedia_recuperar_contenido_si_tenia_la_seleccion_huerfana(self):
        """CASO REAL (06-10-2026), ACTA_SINAC_10_OPTIMIZADA.xlsx: «siempre
        que descargo me sale eso de arreglar». El revisor ve la causa: una
        selección en el panel «bottomLeft» de una hoja sin paneles."""
        wb = openpyxl.load_workbook(BytesIO(_generar(3)))
        wb["ACTA"].freeze_panes = None  # lo que hacía el acta desde el #874
        buf = BytesIO()
        wb.save(buf)
        assert any("panel" in p for p in _problemas_del_paquete(buf.getvalue()))

    @pytest.mark.parametrize("n", [1, 9])
    def test_el_excel_optimizado_tampoco_tiene_nada_que_reparar(self, n):
        from app.services.acta_conciliacion_excel import optimizar

        optimizado, _ = optimizar(_generar(n), es_xlsm=False)
        assert _problemas_del_paquete(optimizado) == []

    def test_no_trae_el_vinculo_al_libro_de_otro_pc(self):
        """Hoja2 del modelo viejo tenía 260 fórmulas contra un libro del
        disco D:; Excel preguntaba «¿actualizar vínculos?» en cada acta."""
        libro = openpyxl.load_workbook(BytesIO(_generar(3)))
        assert libro.sheetnames == ["ACTA"]
        assert libro._external_links == []

    def test_el_area_de_impresion_termina_en_el_pie(self):
        """El acta se imprime para firmarla: el área llega hasta el pie del
        modelo (sus cuatro firmas, si nadie las escribió)."""
        ws = openpyxl.load_workbook(BytesIO(_generar(3)))["ACTA"]
        pie = TestElActaSaleDelTamanoExacto._pie(ws)
        assert str(ws.print_area).endswith(f"$X${pie + 32}")


@pytest.mark.skipif(not MODELO.is_file(), reason="falta plantillas/ACTA_SINAC_2026.xlsx")
class TestElActaSaleDelTamanoExacto:
    """CASO REAL (06-10-2026, mesa con S.O.S.). Yesid: «corregir todos estos
    espacios». El modelo trae 260 renglones fijos: el acta de 9 salía con
    251 filas en blanco antes de los totales y la firma. Ahora el pie sube
    hasta el último renglón, como en el acta de FAMISANAR del área."""

    def _ws(self, n: int):
        return openpyxl.load_workbook(BytesIO(_generar(n)))["ACTA"]

    @staticmethod
    def _pie(ws) -> int:
        return next(
            r
            for r in range(12, ws.max_row + 1)
            if str(ws.cell(r, 9).value or "").strip().startswith("TOTAL")
        )

    @pytest.mark.parametrize("n", [1, 9, 260, 300])
    def test_los_totales_van_justo_debajo_del_ultimo_renglon(self, n):
        ws = self._ws(n)
        assert self._pie(ws) == 12 + n
        assert ws.cell(11 + n, 5).value  # el último renglón tiene su factura
        assert ws.cell(12 + n + 1, 3).value == "Observaciones:"

    @pytest.mark.parametrize("n", [1, 9, 300])
    def test_el_pie_sube_o_baja_entero_con_su_combinacion(self, n):
        """Lo que la regla vieja temía: mover el pie partía sus celdas
        combinadas. La combinación del texto de mérito ejecutivo y la de la
        barra de totales se mueven con él."""
        ws = self._ws(n)
        pie = self._pie(ws)
        combinadas = {str(r) for r in ws.merged_cells.ranges if r.min_row >= 12}
        assert combinadas == {
            f"I{pie}:J{pie}",
            f"C{pie + 2}:W{pie + 4}",
            # los rótulos encima de las cuatro firmas
            f"E{pie + 15}:K{pie + 15}",
            f"O{pie + 15}:U{pie + 15}",
            f"E{pie + 23}:K{pie + 23}",
            f"O{pie + 23}:U{pie + 23}",
        }
        assert ws.cell(pie + 2, 3).value.startswith("Esta acta presta merito ejecutivo")
        assert ws.row_dimensions[pie].height == 48.75

    def test_no_queda_nada_debajo_de_la_firma(self):
        """Lo último con letra es el CORREO de la última firma."""
        ws = self._ws(9)
        ultima = max(
            r for r in range(1, ws.max_row + 1) if any(c.value not in (None, "") for c in ws[r])
        )
        assert ultima == self._pie(ws) + 26
        assert str(ws.cell(ultima, 5).value).strip().startswith("CORREO")

    def test_mas_de_260_renglones_no_se_escriben_encima_de_los_totales(self):
        """Antes, el renglón 261 caía sobre la barra de totales."""
        ws = self._ws(300)
        assert ws.cell(311, 5).value == "HUS0000500299"
        assert ws.cell(311, 5).border.left.style  # con el formato de la tabla

    def test_la_fila_totales_suma_la_plata_menos_el_valor_de_la_factura(self):
        """Una factura con nueve glosas trae su valor repetido nueve veces:
        sumarlo daría nueve veces la factura."""
        ws = self._ws(9)
        assert ws["L21"].value == "=SUM(L12:L20)"  # glosa inicial
        for col in "MNOP":
            assert ws[f"{col}21"].value == f"=SUM({col}12:{col}20)"
        assert ws["K21"].value in (None, "")  # VALOR FACTURA
        assert ws["AJ21"].value in (None, "")  # columnas de apoyo, fuera del acta

    def test_el_encabezado_muestra_los_totales(self):
        """«Deberían salir la cantidad de los valores»: VALOR ACEPTA IPS y
        VALOR LEVANTA EPS no tenían número, y los otros dos apuntaban a la
        fila de totales vacía."""
        ws = self._ws(9)
        assert ws["M9"].value == "=M21"  # VALOR A CONCILIAR = pendiente por conciliar
        assert ws["P9"].value == "=N21"  # VALOR ACEPTA IPS
        assert ws["R9"].value == "=O21"  # VALOR LEVANTA EPS
        assert ws["T9"].value == "=P21"  # VALOR A REFACTURAR = ratificado
        assert ws["W9"].value == "=W21"  # VALOR REFACTURAR

    def test_excel_calcula_los_totales_al_abrir(self):
        libro = openpyxl.load_workbook(BytesIO(_generar(3)))
        assert libro.calculation.fullCalcOnLoad

    def test_los_paneles_quedan_bajo_el_encabezado_de_la_tabla(self):
        """El modelo viejo los traía en la fila 268 y se quitaban. El 2026
        los trae en A12, bajo los títulos de la tabla: en un acta de 300
        renglones, los títulos siguen a la vista. Esos se respetan, y desde el
        06-10-2026 también quedan fijas las columnas hasta la factura."""
        assert self._ws(9).freeze_panes == "F12"

    def test_ninguna_fila_del_acta_vuelve_a_la_fila_268(self):
        """Si un modelo trae los paneles más abajo de la tabla, se quitan, y
        sin dejar la selección huérfana (ver TestElActaNoSaleReparada)."""
        wb = openpyxl.load_workbook(MODELO)
        wb["ACTA"].freeze_panes = "A268"
        buf = BytesIO()
        wb.save(buf)
        glosas = [_glosa_eps("500001", "TA0201", 1000)]
        eps = leer_archivo_eps(_archivo_eps(glosas))[0]
        r = armar(["500001"], eps, Encabezado())
        libro = armador.escribir_en_modelo(r, buf.getvalue(), Encabezado())
        ws = openpyxl.load_workbook(BytesIO(libro))["ACTA"]
        assert ws.freeze_panes is None
        assert all(s.pane is None for s in ws.sheet_view.selection)

    def test_las_lineas_conservan_su_formato(self):
        ws = self._ws(3)
        assert all(ws.cell(f, 5).border.left.style for f in range(12, 15))

    def test_el_modulo_de_lectura_la_sigue_leyendo_y_cuadra(self):
        acta = leer_acta(_generar(9))
        assert len(acta.lineas) == 9
        assert revisar(acta)["hallazgos"] == []
