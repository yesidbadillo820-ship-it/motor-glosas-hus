"""El informe de lo radicado en el servidor de radicación (Y:).

08-10-2026, pedido de Yesid. Las carpetas de prueba copian la FORMA de las
rutas reales que se vieron ese día en dos listados del servidor (mes →
entidad → quién → envío → factura, y la carpeta compartida de Facturación),
con números de factura inventados y sin datos de pacientes.

Lo que se cuida:
  · quién radicó sale de la carpeta (KARIN, LILIANA…), y la carpeta compartida
    de Facturación no inventa persona;
  · el nombre de cada soporte se juzga con el Anexo Técnico 2 de la Res. 2284,
    y la factura, el RIPS y el CUV no se cuentan como error por no llevar
    abreviatura;
  · el valor sale del DGH, la glosa ratificada no se suma con la inicial, y una
    devolución con causal que no es de la Res. 2284 se señala;
  · lo que no cruza se lista, no se esconde.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.db import Base, FacturaAdresRecord, GlosaRecord, RadicacionCuentaRecord
from app.services import informe_radicacion_y as inf
from app.services.soportes_autodiscovery_service import SoportesIndexer

AGO = "8. AGOSTO 2026 - SOPORTES RADICACION"
SEP = "9.SEPTIEMBRE - SOPORTES RADICACION"
OCT = "10. OCTUBRE 2026 - SOPORTES RADICACION"
ABR = "4. ABRIL 2026 - SOPORTES RADICACION"


# ── La ruta ─────────────────────────────────────────────────────────────────


class TestLaRuta:
    RAIZ = r"\\Prime\radicacion_2026"

    def _u(self, rel):
        return inf.ubicar(self.RAIZ + "\\" + rel, self.RAIZ)

    def test_entidad_persona_y_envio(self):
        u = self._u(rf"{AGO}\NUEVA EPS\KARIN\ENV-231356-OK-C-DGH\RIPS\Rips_HUS900001.json")
        assert (u.mes, u.anio, u.entidad, u.persona, u.envio_num) == (
            "AGOSTO",
            2026,
            "NUEVA EPS",
            "KARIN",
            "231356",
        )
        assert u.quien == "KARIN"

    def test_coosalud_con_img_y_sufijo_raro(self):
        u = self._u(
            rf"{AGO}\COOSALUD\SOFIA\ENV-231014-okc-dgh\IMG\HUS900010\HEV_900006037_HUS900010.pdf"
        )
        assert (u.entidad, u.persona, u.envio_num) == ("COOSALUD", "SOFIA", "231014")

    def test_carpeta_compartida_de_facturacion_no_inventa_persona(self):
        u = self._u(
            rf"{AGO}\1. COMPARTIDA FACTURACION\ASMETSALUD\ENV-233507\HUS900002\HEV_900006037_HUS900002.pdf"
        )
        assert u.zona == "FACTURACION" and u.entidad == "ASMETSALUD" and u.persona is None
        assert u.quien == "CARPETA COMPARTIDA DE FACTURACIÓN"

    def test_escaneo_y_rips_de_facturacion(self):
        u = self._u(rf"{ABR}\1. DD FACTURACION\ESCANEO\ASEGURADORA SOLIDARIA\ENV-225060-OK\x.pdf")
        assert (u.zona, u.entidad, u.envio_num) == (
            "FACTURACION",
            "ASEGURADORA SOLIDARIA",
            "225060",
        )
        u = self._u(rf"{AGO}\1.COMPARTIDA FACTURACION\1. RIPS\POLICIA\ENV-234197-OK\x.TXT")
        assert u.entidad == "POLICIA"

    def test_septiembre_no_trae_el_ano(self):
        u = self._u(rf"{SEP}\DISPENSARIO\LILIANA\ENV-233845-OKDGH\HOSPITALARIO\HUS900003\x.pdf")
        assert (u.mes, u.anio, u.persona) == ("SEPTIEMBRE", None, "LILIANA")
        assert "no dice el año" in u.mes_texto

    def test_carpetas_por_fecha_no_son_persona(self):
        u = self._u(
            r"3. MARZO 2026 - SOPORTES RADICACION\FAMISANAR\04-03-2026\ENV-223002\HUS900020\x.pdf"
        )
        assert (u.entidad, u.persona) == ("FAMISANAR", None)

    def test_paquetes_del_adres_no_son_persona(self):
        for rel in (
            rf"{OCT}\ADRES\FHUS-AS-I01551-26\ENV-235602-OK\HUS900030\x.pdf",
            r"5. MAYO 2026 - SOPORTES RADICACION\ADRES\PAQUETE DIEGO 15-05-2026\SOPORTES\x.pdf",
            r"6. JUNIO 2026 - SOPORTES RADICACION\ADRES\FACTURAS SIA\ENV-228256\HUS900031\x.pdf",
        ):
            u = self._u(rel)
            assert u.entidad == "ADRES" and u.persona is None, rel

    def test_fuera_de_las_carpetas_de_mes(self):
        u = self._u(r"Con inconvenientes\COOSALUD\HUS900040\x.pdf")
        assert u.mes is None and u.entidad == "COOSALUD"
        assert "Con inconvenientes" in u.mes_texto

    def test_marcas_de_trabajo_no_parten_la_entidad(self):
        assert inf.clave_entidad("SALUD TOTAL") == inf.clave_entidad("SALUDTOTAL")
        assert inf.limpiar_entidad("ANAS WAYUU-OK") == "ANAS WAYUU"
        assert inf.limpiar_entidad("ALIANZA MEDELLIN-OK") == "ALIANZA MEDELLIN"


# ── El nombre de cada soporte ───────────────────────────────────────────────


class TestElNombre:
    def _r(self, nombre, fac="900001", tam=0):
        return inf.revisar_nombre(nombre, fac, tam)

    def test_bien_nombrado(self):
        r = self._r("HEV_900006037_HUS900001.pdf")
        assert (r.codigo, r.estado) == ("HEV", inf.ESTADO_CUMPLE)

    def test_extension_en_mayuscula_es_observacion(self):
        assert self._r("CRC_900006037_HUS900001.PDF").estado == inf.ESTADO_OBSERVACION

    def test_sin_abreviatura(self):
        for n in (
            "FACTURA.pdf",
            "HISTORIA CLINICA.pdf",
            "OTROS.pdf",
            "238762653.pdf",
            "Conexiones Savia.pdf",
        ):
            r = self._r(n)
            assert r.estado == inf.ESTADO_NO_CUMPLE and r.codigo == "SIN CÓDIGO", n

    def test_espacio_y_numero_ajeno(self):
        r = self._r("HEV_900006037_ HUS900001.pdf")
        assert r.estado == inf.ESTADO_NO_CUMPLE and "espacios" in r.detalle
        r = self._r("HEV_900006037_HUS900777.pdf")
        assert r.estado == inf.ESTADO_NO_CUMPLE and "no es el de la carpeta" in r.detalle
        r = self._r("HEV_680010079201_HUS900001.pdf")
        assert r.estado == inf.ESTADO_NO_CUMPLE and "NIT" in r.detalle

    def test_soporte_que_no_es_pdf(self):
        assert self._r("HEV_900006037_HUS900001.docx").estado == inf.ESTADO_NO_CUMPLE

    def test_mas_de_un_giga(self):
        r = self._r("HEV_900006037_HUS900001.pdf", tam=inf.UN_GB + 1)
        assert r.estado == inf.ESTADO_NO_CUMPLE and "1 GB" in r.detalle

    def test_factura_rips_y_cuv_no_son_error(self):
        for n, cod in (
            ("HUS900001.xml", "XML"),
            ("ad09000060370002600484921.xml", "XML"),
            ("XML_900006037_HUS900001.xml", "XML"),
            ("HUS900001.json", "RIPS"),
            ("Rips_HUS900001.json", "RIPS"),
            ("RIP_900006037_HUS900001.json", "RIPS"),
            ("HUS900001_CUV.json", "CUV"),
            ("CUV_HUS900001.txt", "CUV"),
            ("ResultadosMSPS_HUS900001_ID1_A_CUV.json", "CUV"),
            ("ResultadosDoker_HUS900001_120726.json", "CUV"),
            ("FUR_900006037.json", "FUR"),
            ("FURIPS168001007920127072026.txt", "FURIPS"),
            ("900006037_20260818_01.zip", "COMPRIMIDO"),
            ("680010079201_HUS900001_EPICRIS.pdf", "ADRES"),
            ("FAC_900006037_HUS900001.pdf", "FAC"),
            ("FEV_900006037_HUS900001.pdf", "FEV"),
        ):
            r = self._r(n)
            assert (r.codigo, r.estado) == (cod, inf.ESTADO_NO_REGULADO), n

    def test_fev_con_espacio_se_avisa_aunque_no_lo_regule_el_anexo(self):
        r = self._r("FEV_900006037_ HUS900001.pdf")
        assert r.estado == inf.ESTADO_OBSERVACION and "espacios" in r.detalle

    def test_rips_viejo_en_txt(self):
        r = self._r("AC234197.TXT")
        assert r.codigo == "RIPS TXT" and r.estado == inf.ESTADO_NO_CUMPLE

    def test_las_16_abreviaturas(self):
        assert len(inf.CODIGOS_ANEXO_2) == 16
        for cod in inf.CODIGOS_ANEXO_2:
            assert self._r(f"{cod}_900006037_HUS900001.pdf").estado == inf.ESTADO_CUMPLE


# ── El informe completo ─────────────────────────────────────────────────────


def _archivo(raiz: Path, rel: str, contenido: str = "x"):
    p = raiz / Path(rel.replace("\\", "/"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(contenido)


@pytest.fixture
def servidor(tmp_path):
    raiz = tmp_path / "radicacion_2026"
    # 900001: NUEVA EPS, KARIN, RIPS y soportes en subcarpetas del envío.
    env = f"{AGO}/NUEVA EPS/KARIN/ENV-231356-OK-C-DGH"
    _archivo(raiz, f"{env}/RIPS/Rips_HUS900001.json")
    _archivo(raiz, f"{env}/RIPS/ResultadosDoker_HUS900001_1207.json")
    for cod in ("FEV", "HEV", "EPI", "OPF"):
        _archivo(raiz, f"{env}/SOPORTES/HUS900001/{cod}_900006037_HUS900001.pdf")
    _archivo(raiz, f"{env}/SOPORTES/HUS900001/HUS900001.xml")
    _archivo(raiz, f"{env}/231356.pdf")  # constancia del envío, sin número de factura
    # 900002: carpeta compartida de Facturación, un nombre con extensión en mayúscula.
    c = f"{AGO}/1. COMPARTIDA FACTURACION/ASMETSALUD/ENV-233507/HUS900002"
    _archivo(raiz, f"{c}/CRC_900006037_HUS900002.PDF")
    _archivo(raiz, f"{c}/HEV_900006037_HUS900002.pdf")
    _archivo(raiz, f"{c}/HUS900002.xml")
    _archivo(raiz, f"{c}/HUS900002.json")
    _archivo(raiz, f"{c}/HUS900002_CUV.json")
    # 900003: septiembre sin año, LILIANA, le falta el CUV.
    c = f"{SEP}/DISPENSARIO/LILIANA/ENV-233845-OKDGH/HOSPITALARIO/HUS900003"
    _archivo(raiz, f"{c}/HEV_900006037_HUS900003.pdf")
    _archivo(raiz, f"{c}/HUS900003.xml")
    _archivo(raiz, f"{c}/Rips_HUS900003.json")
    # 900004: SOAT de octubre con archivos sin abreviatura (se ven solo listando).
    c = f"{OCT}/1. COMPARTIDA/AXA SOAT/ENV-235326-OK/HUS900004"
    for n in (
        "FACTURA.pdf",
        "HISTORIA CLINICA.pdf",
        "OTROS.pdf",
        "CUV_HUS900004.txt",
        "HUS900004.xml",
        "RIPS_HUS900004.json",
    ):
        _archivo(raiz, f"{c}/{n}")
    # 900005: abril, todo suelto en el envío, una sola factura (el XML ad… es de ella).
    c = f"{ABR}/1. DD FACTURACION/ESCANEO/ASEGURADORA SOLIDARIA/ENV-225060-OK"
    _archivo(raiz, f"{c}/ad09000060370002600484921.xml")
    _archivo(raiz, f"{c}/FEV_900006037_ HUS900005.pdf")
    _archivo(raiz, f"{c}/HEV_900006037_HUS900005.pdf")
    _archivo(raiz, f"{c}/Rips_HUS900005.json")
    _archivo(raiz, f"{c}/ResultadosMSPS_HUS900005_ID1_A_CUV.json")
    # 900001 otra vez, en «Con inconvenientes»: una factura, dos lugares.
    _archivo(raiz, "Con inconvenientes/NUEVA EPS/HUS900001/HUS900001.pdf")
    return raiz


@pytest.fixture
def db():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            # Factura del 1-jul, radicada el 20-ago: pasa de 22 días hábiles.
            RadicacionCuentaRecord(
                factura="HUS0000900001",
                envio="231356",
                valor=1_000_000.0,
                f_factura=datetime(2026, 7, 1),
                f_recibido=datetime(2026, 8, 20),
                entidad="NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
            ),
            RadicacionCuentaRecord(
                factura="HUS0000900002",
                envio="999999",
                valor=500_000.0,
                f_factura=datetime(2026, 8, 3),
                f_recibido=datetime(2026, 8, 10),
                entidad="ASMET SALUD EPS SAS",
            ),
            # Radicada en el periodo y sin carpeta en el servidor.
            RadicacionCuentaRecord(
                factura="HUS0000900099",
                envio="1",
                valor=77_000.0,
                f_factura=datetime(2026, 8, 1),
                f_recibido=datetime(2026, 8, 15),
                entidad="OTRA EPS",
            ),
            # Fuera del periodo de las carpetas: no se lista.
            RadicacionCuentaRecord(
                factura="HUS0000100000",
                envio="1",
                valor=1.0,
                f_factura=datetime(2025, 1, 1),
                f_recibido=datetime(2025, 1, 5),
                entidad="VIEJA",
            ),
            GlosaRecord(
                eps="NUEVA EPS",
                factura="HUS900001",
                valor_objetado=200_000,
                valor_aceptado=20_000,
                estado="RESPONDIDA",
                codigo_glosa="TA0201",
            ),
            GlosaRecord(
                eps="NUEVA EPS",
                factura="HUS0000900001",
                valor_objetado=50_000,
                estado="RATIFICADA",
                codigo_glosa="TA0201",
            ),
            GlosaRecord(
                eps="ASMET",
                factura="HUS900002",
                valor_objetado=500_000,
                estado="RADICADA",
                es_devolucion="S",
                codigo_glosa="DE5601",
            ),
            GlosaRecord(
                eps="DISPENSARIO",
                factura="HUS900003",
                valor_objetado=30_000,
                estado="RADICADA",
                es_devolucion="S",
                codigo_glosa="SO0101",
            ),
            FacturaAdresRecord(
                paquete_id=1,
                factura_clave="900005",
                factura="HUS900005",
                valor_glosado_oficial=12_345.0,
            ),
        ]
    )
    s.commit()
    try:
        yield s
    finally:
        s.close()


def _informe(servidor, db, revisar=True):
    idx = SoportesIndexer(raiz=str(servidor))
    idx.rebuild()
    return inf.armar_informe(
        db, list(idx.todas_las_entradas()), str(servidor), idx.stats(), revisar
    )


def _fila(datos, numero):
    return next(x for x in datos["facturas"] if x["factura"] == numero)


class TestElInforme:
    def test_cada_factura_una_vez_con_su_quien_y_su_entidad(self, servidor, db):
        datos = _informe(servidor, db)
        assert sorted(x["factura"] for x in datos["facturas"]) == [
            f"HUS90000{i}" for i in range(1, 6)
        ]
        f1 = _fila(datos, "HUS900001")
        assert f1["quien"] == "KARIN" and f1["mes"] == "AGOSTO 2026"
        assert f1["entidad"] == "NUEVA EMPRESA PROMOTORA DE SALUD S.A."  # la del DGH manda
        assert f1["entidad_carpeta"] == "NUEVA EPS"
        assert "Con inconvenientes" in f1["meses"]
        assert _fila(datos, "HUS900002")["quien"] == "CARPETA COMPARTIDA DE FACTURACIÓN"
        assert _fila(datos, "HUS900003")["quien"] == "LILIANA"

    def test_valor_plazo_y_envio_del_dgh(self, servidor, db):
        datos = _informe(servidor, db)
        f1, f2 = _fila(datos, "HUS900001"), _fila(datos, "HUS900002")
        assert f1["valor"] == 1_000_000 and f1["fuera_de_plazo"] == "SÍ" and f1["dias_habiles"] > 22
        assert f1["envio_coincide"] == "SÍ"
        assert f2["fuera_de_plazo"] == "NO" and f2["envio_coincide"] == "NO"
        assert _fila(datos, "HUS900004")["valor"] is None
        r = datos["resumen"]
        assert r["valor_radicado"] == 1_500_000 and r["sin_dgh"] == 3

    def test_glosa_ratificada_aparte_y_devoluciones(self, servidor, db):
        datos = _informe(servidor, db)
        f1, f2, f3 = (_fila(datos, f"HUS90000{i}") for i in (1, 2, 3))
        assert (f1["glosado"], f1["ratificado"], f1["aceptado"]) == (200_000, 50_000, 20_000)
        assert (
            f2["devuelta"] == "SÍ"
            and f2["valor_devuelto"] == 500_000
            and f2["devolucion_fuera_2284"] == ""
        )
        assert f2["glosado"] == 0  # la devolución no se suma como glosa
        assert f3["devolucion_fuera_2284"] == "SO0101"
        assert _fila(datos, "HUS900005")["glosado_adres"] == 12_345
        assert datos["resumen"]["devueltas"] == 2

    def test_los_nombres_malos_salen_solo_listando_la_carpeta(self, servidor, db):
        con = _informe(servidor, db, revisar=True)
        sin = _informe(servidor, db, revisar=False)
        malos = {
            (x["factura"], x["archivo"])
            for x in con["tipificacion"]
            if x["estado"] == inf.ESTADO_NO_CUMPLE
        }
        assert ("HUS900004", "FACTURA.pdf") in malos and (
            "HUS900004",
            "HISTORIA CLINICA.pdf",
        ) in malos
        assert not any(
            f == "HUS900004" and a == "FACTURA.pdf"
            for f, a in {(x["factura"], x["archivo"]) for x in sin["tipificacion"]}
        )

    def test_obligatorios(self, servidor, db):
        datos = _informe(servidor, db)
        assert _fila(datos, "HUS900001")["faltan"] == ""
        assert _fila(datos, "HUS900002")["faltan"] == ""
        assert _fila(datos, "HUS900003")["faltan"] == "CUV"
        # El XML «ad…» suelto en un envío de una sola factura es de esa factura.
        assert _fila(datos, "HUS900005")["faltan"] == ""

    def test_lo_que_no_cruza(self, servidor, db):
        datos = _informe(servidor, db)
        assert [d["factura"] for d in datos["sin_carpeta"]] == ["HUS0000900099"]
        assert (
            datos["resumen"]["archivos_sueltos_del_envio"] == 0
        )  # 231356.pdf es de la única factura

    def test_el_excel(self, servidor, db, tmp_path):
        datos = _informe(servidor, db)
        ruta = tmp_path / "salida" / "INFORME.xlsx"
        inf.escribir_excel(datos, ruta)
        wb = load_workbook(ruta, read_only=True)
        assert wb.sheetnames[:4] == ["RESUMEN", "POR_ENTIDAD", "POR_QUIEN", "POR_MES"]
        assert {"FACTURAS", "TIPIFICACION", "GLOSADAS_Y_DEVUELTAS", "NO_CRUZAN", "NORMA"} <= set(
            wb.sheetnames
        )
        filas = list(wb["FACTURAS"].iter_rows(values_only=True))
        assert len(filas) == 6  # encabezado + 5 facturas
        quienes = {r[0] for r in list(wb["POR_QUIEN"].iter_rows(values_only=True))[1:]}
        assert {"KARIN", "LILIANA", "CARPETA COMPARTIDA DE FACTURACIÓN"} <= quienes

    def test_indice_vacio_dice_por_que(self, tmp_path, db):
        idx = SoportesIndexer(raiz=str(tmp_path))
        with pytest.raises(RuntimeError, match="vacío"):
            inf.generar(db, idx)


class TestElIndiceDelMotor:
    def test_septiembre_sin_ano_ya_tiene_mes_y_eps(self, servidor):
        idx = SoportesIndexer(raiz=str(servidor))
        idx.rebuild()
        e = next(x for x in idx.lookup("HUS900003") if x["nombre_archivo"].startswith("HEV"))
        assert e["mes"] == "SEPTIEMBRE" and e["eps"] == "DISPENSARIO" and e["anio"] is None

    def test_las_pruebas_no_tocan_el_indice_del_repositorio(self):
        idx = SoportesIndexer(raiz="/no/existe")
        repo = Path(inf.__file__).resolve().parents[2] / "data" / "soportes_indice.json"
        assert idx._ruta_cache() != repo


# ── Las notificaciones de glosas y devoluciones (Z:) ────────────────────────
#
# Encabezados copiados de los archivos reales de entrega a los gestores (vistos
# el 08-10-2026 en el listado que corrió el auditor); datos inventados.


def _libro(ruta: Path, hojas: dict[str, list[list]]):
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    for nombre, filas in hojas.items():
        ws = wb.create_sheet(nombre)
        for f in filas:
            ws.append(f)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)


_ENC_INICIAL = [
    "GESTOR",
    "FECHA DE ENTREGA",
    "FECHA RADICACION",
    "FECHA DOCUMENTO DGH",
    "FECHA RECEPCION",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "VENCE",
    "DEVOLUCION \nS/N",
    "DIAS \nRADICACION VS RECEPCION",
]
_ENC_RATIF = [
    "GESTOR",
    "FechaDocumento",
    "FechaObjecion",
    "FacturaCartera.PlanBeneficio.CodigoNombrePlanBeneficios",
    "FacturaCartera.Factura",
    "Consecutivo",
    "VALOR GLOSA",
    "VENCE",
    "Observaciones",
]
_ENC_DEV = [
    "RESPONSABLE",
    "FECHA ENTREGA",
    "FECHA DE RADICACION",
    "FECHA DE DOCUMENTO (DGH)",
    "FECHA DE FACTURA",
    "FECHA NOTIFICACION DEVOLUCION",
    "EMPRESA",
    "NUMERO DE FACTURA",
    "CONSECUTIVO DGH",
    "VALOR FACTURA",
    "FECHA DE VENCIMIENTO",
    "REFERENCIA",
    "OBSERVACIONES",
]
_ENC_DETALLE = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "Referencia",
    "FacturaCartera.Factura",
    "Consecutivo",
    "FacturaCartera.Valor",
    "VALOR GLOSA",
]


@pytest.fixture
def notificaciones(tmp_path):
    d = tmp_path / "2026"
    _libro(
        d / "08 AGOSTO" / "31" / "GLOSAS 31 AGOSTO.xlsx",
        {
            "INICIAL": [
                ["ENTREGA GLOSA INICIAL"],
                _ENC_INICIAL,
                [
                    "KAREN",
                    datetime(2026, 8, 31),
                    datetime(2026, 8, 20),
                    datetime(2026, 8, 28),
                    datetime(2026, 8, 28),
                    "U220221 - NUEVA EPS",
                    "HUS0000900001",
                    "190001",
                    150_000,
                    datetime(2026, 9, 10),
                    "N",
                    6,
                ],
                [
                    "KAREN",
                    datetime(2026, 8, 31),
                    datetime(2026, 8, 10),
                    datetime(2026, 8, 29),
                    datetime(2026, 8, 29),
                    "U220330 - ASMET SALUD",
                    "HUS0000900002",
                    "190002",
                    500_000,
                    datetime(2026, 9, 10),
                    "S",
                    13,
                ],
            ],
            "RATIFICADA": [
                ["ENTREGA GLOSA RATIFICADA"],
                _ENC_RATIF,
                [
                    "EDWIN",
                    datetime(2026, 8, 30),
                    datetime(2026, 8, 30),
                    "U220221 - NUEVA EPS",
                    "HUS0000900001",
                    "190010",
                    40_000,
                    datetime(2026, 9, 9),
                    "",
                ],
            ],
            # El detalle por concepto NO se suma: repetiría la plata.
            "I": [
                _ENC_DETALLE,
                [
                    "Glosa_Inicial",
                    "Administrativo",
                    "X",
                    "HUS0000900001",
                    "190001",
                    1_000_000,
                    150_000,
                ],
            ],
        },
    )
    _libro(
        d / "09 SEPTIEMBRE" / "30" / "GLOSAS Y DEVOLUCIONES  30 SEPTIEMBRE.xlsx",
        {
            # La misma glosa (consecutivo 190001) entregada otra vez: una sola.
            "INICIAL": [
                ["ENTREGA GLOSA INICIAL"],
                _ENC_INICIAL,
                [
                    "KAREN",
                    datetime(2026, 9, 30),
                    None,
                    None,
                    datetime(2026, 8, 28),
                    "U220221 - NUEVA EPS",
                    "HUS0000900001",
                    "190001",
                    150_000,
                    None,
                    "N",
                    6,
                ],
            ],
            "DEVOLUCIONES": [
                _ENC_DEV,
                [
                    "LUZ",
                    datetime(2026, 9, 30),
                    None,
                    None,
                    None,
                    datetime(2026, 9, 25),
                    "SURA",
                    "HUS0000900003",
                    "190020",
                    88_000,
                    None,
                    "DE5601 SOPORTES FUERA DE TERMINO",
                    "",
                ],
            ],
            "D": [_ENC_DETALLE, ["Devolucion", "", "", "HUS0000900003", "190020", 88_000, 88_000]],
        },
    )
    # Una reasignación entre gestores no es una notificación nueva.
    _libro(
        d / "08 AGOSTO" / "04" / "REASIGNACION GLOSAS 4 AGOSTO.xlsx",
        {
            "INICIAL": [
                ["ENTREGA GLOSA INICIAL"],
                _ENC_INICIAL,
                [
                    "X",
                    None,
                    None,
                    None,
                    None,
                    "E",
                    "HUS0000900001",
                    "999999",
                    1_000_000,
                    None,
                    "N",
                    0,
                ],
            ]
        },
    )
    return d


class TestLasNotificaciones:
    def test_lee_inicial_ratificada_y_devoluciones_sin_contar_dos_veces(self, notificaciones):
        por, meta = inf.leer_notificaciones(str(notificaciones))
        assert meta["leida"] and meta["archivos"] == 2 and len(meta["saltados"]) == 1
        assert (por["900001"]["glosado"], por["900001"]["ratificado"]) == (150_000, 40_000)
        assert por["900001"]["n_inicial"] == 1  # entregada dos veces, contada una
        assert por["900002"]["devuelta"] and por["900002"]["glosado"] == 0  # DEVOLUCION S/N = S
        assert por["900003"]["devuelta"] and por["900003"]["valor_devuelto"] == 88_000
        assert "DE5601" in " ".join(por["900003"]["referencia"])

    def test_sin_carpeta_lo_dice(self, tmp_path):
        por, meta = inf.leer_notificaciones(str(tmp_path / "no_esta"))
        assert por == {} and not meta["leida"] and "acceso" in meta["motivo"]

    def test_entra_al_informe_junto_a_lo_del_motor(self, servidor, db, notificaciones):
        idx = SoportesIndexer(raiz=str(servidor))
        idx.rebuild()
        datos = inf.armar_informe(
            db,
            list(idx.todas_las_entradas()),
            str(servidor),
            idx.stats(),
            True,
            carpeta_notif=str(notificaciones),
        )
        f1 = _fila(datos, "HUS900001")
        assert (f1["glosado_notif"], f1["ratificado_notif"]) == (150_000, 40_000)
        assert f1["glosado"] == 200_000  # lo del motor va en su propia columna
        assert f1["dias_rad_notif"] is not None  # del 20-ago (DGH) al 28-ago
        r = datos["resumen"]
        assert r["devueltas_notif"] == 2 and r["notif_sin_carpeta"] == 0
        assert r["notificaciones"]["leida"]
