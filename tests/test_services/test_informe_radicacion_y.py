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
from app.services import evidencia_radicacion as ev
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
        assert u.mes_texto == "SEPTIEMBRE (sin año)"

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
        # P-227 (PN-73, 23-11-2026; Yesid: «Como glosas, en todo»): la «S» con una
        # causal de glosa (SO0101) ya no es devolución: es glosa, y se suma.
        assert f3["devuelta"] == "" and f3["devolucion_fuera_2284"] == ""
        assert f3["glosado"] == 30_000
        assert _fila(datos, "HUS900005")["glosado_adres"] == 12_345
        assert datos["resumen"]["devueltas"] == 1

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
        assert wb.sheetnames == [
            "RESUMEN",
            "RADICADAS",
            "PENDIENTES",  # 04-11-2026: lo que está para radicar y si está listo
            "GLOSADAS",
            "RATIFICADAS",
            "DEVUELTAS",
            "POR_ENTIDAD",
            "POR_QUIEN",
            "POR_MES",
            "SOPORTES_MAL_NOMBRADOS",
            "ENVIOS_SIN_EVIDENCIA",  # 09-11-2026 (RF-13): la evidencia de que se subió
            "ENVIOS_CON_ERROR",
            "PARA_REVISAR",
            "NORMA_Y_FUENTES",
        ]
        filas = list(wb["RADICADAS"].iter_rows(values_only=True))
        assert len(filas) == 7  # título + encabezado + 5 facturas
        quienes = {r[0] for r in list(wb["POR_QUIEN"].iter_rows(values_only=True))[2:]}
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
                    "DEV RATIFICADA-2",
                    "",
                ],
            ],
            # La causal de la devolución solo viene en el detalle D (archivos reales).
            "D": [
                _ENC_DETALLE
                + [
                    "ListadoConceptos.ConceptoObjecion.Codigo",
                    "ListadoConceptos.ConceptoObjecion.Nombre",
                ],
                [
                    "Factura_Devuelta",
                    "",
                    "",
                    "HUS0000900003",
                    "190020",
                    88_000,
                    88_000,
                    "DE5601",
                    "SOPORTES FUERA DE TERMINO",
                ],
            ],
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
        assert por["900003"]["referencia"] == {"DEV RATIFICADA-2"}
        assert any(c.startswith("DE5601") for c in por["900003"]["causales"])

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


# ── Lo que encontró la revisión adversarial del 08-10-2026 ──────────────────
#
# Cada prueba nombra el hallazgo y usa la forma real de las carpetas o de los
# Excel donde apareció (listados que corrió el auditor), con números inventados.


@pytest.fixture
def db_vacia():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    yield s
    s.close()


def _mini(tmp_path, rutas, db, carpeta_notif=None, hoy=None, **mas):
    raiz = tmp_path / "radicacion_2026"
    for r in rutas:
        _archivo(raiz, r)
    idx = SoportesIndexer(raiz=str(raiz))
    idx.rebuild()
    extra = {"hoy": hoy} if hoy else {}
    return inf.armar_informe(
        db,
        list(idx.todas_las_entradas()),
        str(raiz),
        idx.stats(),
        True,
        carpeta_notif=carpeta_notif,
        **extra,
        **mas,
    )


class TestLoQueEncontroLaRevision:
    def test_certificado_en_la_raiz_del_envio_no_es_soporte(self, tmp_path, db_vacia):
        # SANITAS\VANESSA\ENV-226939-C: certificado del portal y PDF numérico en
        # la raíz del envío, la factura en su propia subcarpeta.
        env = "5. MAYO 2026 - SOPORTES RADICACION/SANITAS/VANESSA/ENV-226939-C"
        datos = _mini(
            tmp_path,
            [
                f"{env}/Certificado_06052026_11_20.pdf",
                f"{env}/238762653.pdf",
                f"{env}/Rips_HUS900050.json",
                f"{env}/HUS900050/HEV_900006037_HUS900050.pdf",
                f"{env}/HUS900050/HUS900050.xml",
            ],
            db_vacia,
        )
        assert not any(x["factura"] == "HUS900050" for x in datos["tipificacion"])
        assert datos["resumen"]["archivos_sueltos_del_envio"] == 2
        assert _fila(datos, "HUS900050")["quien"] == "VANESSA"

    def test_thumbs_db_no_es_soporte(self, tmp_path, db_vacia):
        c = "3. MARZO 2026 - SOPORTES RADICACION/FAMISANAR/04-03-2026/ENV-223002/HUS900051"
        datos = _mini(
            tmp_path,
            [
                f"{c}/HEV_900006037_HUS900051.pdf",
                f"{c}/Thumbs.db",
                f"{c}/~$HEV_900006037_HUS900051.docx",
            ],
            db_vacia,
        )
        f = _fila(datos, "HUS900051")
        assert f["n_archivos"] == 1 and f["n_no_cumple"] == 0

    def test_septiembre_sin_ano_es_posterior_a_febrero(self, tmp_path, db_vacia):
        datos = _mini(
            tmp_path,
            [
                "2. FEBRERO 2026 - SOPORTES RADICACION CARPETA 2/1.DD FACTURACION/ESCANEO/NUEVA EPS/ENV-100001/HUS900052/HEV_900006037_HUS900052.pdf",
                "9.SEPTIEMBRE - SOPORTES RADICACION/NUEVA EPS/SOFIA/ENV-100002-okdgh/HUS900052/EPI_900006037_HUS900052.pdf",
            ],
            db_vacia,
        )
        f = _fila(datos, "HUS900052")
        assert (
            f["quien"] == "SOFIA" and f["mes"].startswith("SEPTIEMBRE") and "100002" in f["carpeta"]
        )
        desde, hasta = datos["resumen"]["periodo"]
        assert desde.month == 2 and hasta.month == 9

    def test_con_inconvenientes_va_aparte_y_no_se_suma(self, tmp_path, db_vacia):
        datos = _mini(
            tmp_path,
            [
                "8. AGOSTO 2026 - SOPORTES RADICACION/COOSALUD/SOFIA/ENV-1/HUS900053/HEV_900006037_HUS900053.pdf",
                "Con inconvenientes/COOSALUD/HUS900054/HEV_900006037_HUS900054.pdf",
                "Con inconvenientes/HUS900055.pdf",
                "Con inconvenientes/dusakawi.pdf",
            ],
            db_vacia,
        )
        assert [x["factura"] for x in datos["facturas"]] == ["HUS900053"]
        assert {x["factura"] for x in datos["fuera_del_periodo"]} == {"HUS900054", "HUS900055"}
        assert datos["resumen"]["facturas"] == 1 and datos["resumen"]["fuera_del_periodo"] == 2
        # dusakawi.pdf no es de la factura suelta de la raíz.
        assert not any(x["archivo"] == "dusakawi.pdf" for x in datos["tipificacion"])
        assert all(x["quien"] == "(NO CONSTA EN LA CARPETA)" for x in datos["fuera_del_periodo"])

    def test_una_entidad_no_es_quien_radico(self, tmp_path, db_vacia):
        datos = _mini(
            tmp_path,
            [
                "9.SEPTIEMBRE - SOPORTES RADICACION/SOLICITUD CARTERA/ECOPETROL/ENV-10/HUS900056/HEV_900006037_HUS900056.pdf",
                "8. AGOSTO 2026 - SOPORTES RADICACION/SOS/ENV-11/HUS900057/HEV_900006037_HUS900057.pdf",
                "8. AGOSTO 2026 - SOPORTES RADICACION/DEPARTAMENTO/SOS/ENV-12/HUS900058/HEV_900006037_HUS900058.pdf",
            ],
            db_vacia,
        )
        f = _fila(datos, "HUS900056")
        assert f["entidad_carpeta"] == "ECOPETROL" and f["quien"] == "(NO CONSTA EN LA CARPETA)"
        assert _fila(datos, "HUS900058")["quien"] == "(NO CONSTA EN LA CARPETA)"  # SOS es entidad

    def test_la_misma_entidad_escrita_distinto_se_junta(self, tmp_path, db_vacia):
        datos = _mini(
            tmp_path,
            [
                "7. JULIO 2026 - SOPORTES RADICACION/ASMET SALUD/KARIN/ENV-20/HUS900059/HEV_900006037_HUS900059.pdf",
                "7. JULIO 2026 - SOPORTES RADICACION/ASMET SALUD/KARIN/ENV-21/HUS900060/HEV_900006037_HUS900060.pdf",
                "8. AGOSTO 2026 - SOPORTES RADICACION/1. COMPARTIDA FACTURACION/ASMETSALUD/ENV-22/HUS900061/HEV_900006037_HUS900061.pdf",
            ],
            db_vacia,
        )
        assert {x["entidad"] for x in inf.agrupar(datos["facturas"], "entidad")} == {"ASMET SALUD"}

    def test_archivo_sin_numero_de_la_carpeta_de_la_factura_no_queda_suelto(
        self, tmp_path, db_vacia
    ):
        c = "10. OCTUBRE 2026 - SOPORTES RADICACION/1. COMPARTIDA/AXA SOAT/ENV-30/HUS900062"
        datos = _mini(
            tmp_path,
            [f"{c}/FACTURA.pdf", f"{c}/HUS900062.xml", f"{c}/EPI_900006037_HUS900063.pdf"],
            db_vacia,
        )
        assert _fila(datos, "HUS900062")["n_archivos"] == 2
        assert datos["resumen"]["archivos_sueltos_del_envio"] == 0


class TestLasNotificacionesSegunLaRevision:
    def _por(self, tmp_path, hojas, nombre="GLOSAS 1 JULIO.xlsx"):
        d = tmp_path / "notif"
        _libro(d / "07 JULIO" / "01" / nombre, hojas)
        return inf.leer_notificaciones(str(d))

    def test_varias_rondas_de_ratificacion_no_se_suman(self, tmp_path):
        por, _m = self._por(
            tmp_path,
            {
                "RATIFICADA": [
                    ["ENTREGA GLOSA RATIFICADA"],
                    _ENC_RATIF,
                    [
                        "E",
                        datetime(2026, 6, 1),
                        datetime(2026, 6, 1),
                        "X",
                        "HUS0000900070",
                        "193100",
                        5_000_000,
                        None,
                        "",
                    ],
                    [
                        "E",
                        datetime(2026, 7, 1),
                        datetime(2026, 7, 1),
                        "X",
                        "HUS0000900070",
                        "193850",
                        4_000_000,
                        None,
                        "",
                    ],
                ]
            },
        )
        assert por["900070"]["ratificado"] == 4_000_000 and por["900070"]["n_ratificada"] == 2

    def test_hoja_sin_titulo_se_clasifica_por_sus_columnas(self, tmp_path):
        fila = [
            "K",
            None,
            None,
            None,
            datetime(2026, 7, 1),
            "E",
            "HUS0000900071",
            "1",
            250_000,
            None,
            "N",
            3,
        ]
        por, meta = self._por(tmp_path, {"Hoja1": [_ENC_INICIAL, fila]}, "GLOSA 7 JULIO.xlsx")
        assert por["900071"]["glosado"] == 250_000 and not por["900071"]["devuelta"]
        rat = [
            "E",
            datetime(2026, 6, 1),
            datetime(2026, 6, 1),
            "X",
            "HUS0000900072",
            "2",
            700_000,
            None,
            "",
        ]
        por, _m = self._por(
            tmp_path, {"Hoja2": [_ENC_RATIF, rat]}, "GLOSAS Y DEVOLUCIONES 4 AGOSTO.xlsx"
        )
        assert por["900072"]["ratificado"] == 700_000 and not por["900072"]["devuelta"]

    def test_inicial_que_dice_glosa_ratificada_es_ratificada(self, tmp_path):
        enc = _ENC_INICIAL + ["RADICADO", "REFERENCIA"]
        fila = [
            "K",
            None,
            None,
            None,
            datetime(2026, 1, 6),
            "E",
            "HUS0000900073",
            "156864",
            1_689_585,
            None,
            "N",
            14,
            "",
            "GLOSA RATIFICADA",
        ]
        por, _m = self._por(tmp_path, {"INICIAL": [["ENTREGA GLOSA INICIAL"], enc, fila]})
        assert por["900073"]["glosado"] == 0 and por["900073"]["ratificado"] == 1_689_585

    def test_lo_que_no_se_pudo_leer_deja_rastro(self, tmp_path):
        mal = ["GESTOR", "FACTURA", "VALOR DE LA GLOSA", "VENCE"]
        sin_hus = ["K", None, None, None, None, "E", "900074", "3", 100, None, "N", 0]
        _por, meta = self._por(
            tmp_path,
            {
                "INICIAL": [["ENTREGA GLOSA INICIAL"], mal, ["K", "HUS900074", 1, None]],
                "OTRA": [_ENC_INICIAL, sin_hus],
            },
        )
        assert any("INICIAL" in h for h in meta["hojas_sin_encabezado"])
        assert meta["renglones_sin_factura"] == 1 and meta["archivos_sin_renglones"]


class TestLasCifrasSegunLaRevision:
    def test_motor_padre_y_conceptos_no_se_suman_dos_veces(self, db_vacia):
        db_vacia.add_all(
            [
                GlosaRecord(
                    eps="E",
                    factura="HUS900080",
                    valor_objetado=1_000_000,
                    estado="RADICADA",
                    consecutivo_dgh="190001",
                ),
                GlosaRecord(
                    eps="E",
                    factura="HUS900080",
                    valor_objetado=600_000,
                    estado="RESPONDIDA",
                    codigo_glosa="TA0201",
                ),
                GlosaRecord(
                    eps="E",
                    factura="HUS900080",
                    valor_objetado=400_000,
                    estado="RESPONDIDA",
                    codigo_glosa="SO0101",
                ),
            ]
        )
        db_vacia.commit()
        g, _m = inf.leer_glosas(db_vacia)
        assert g["900080"]["glosado"] == 1_000_000 and g["900080"]["n_glosas"] == 1

    def test_ratificada_respondida_sigue_siendo_ratificada(self, db_vacia):
        db_vacia.add_all(
            [
                GlosaRecord(
                    eps="E",
                    factura="HUS900081",
                    valor_objetado=1_000_000,
                    estado="RESPONDIDA",
                    consecutivo_dgh="1",
                ),
                GlosaRecord(
                    eps="E",
                    factura="HUS900081",
                    valor_objetado=1_000_000,
                    estado="RESPONDIDA",
                    consecutivo_dgh="2",
                    dictamen="<h4>RESPUESTA A GLOSA RATIFICADA</h4>",
                ),
                # P-227 (PN-73): la devolución se reconoce por su causal (DE…).
                GlosaRecord(
                    eps="E",
                    factura="HUS900082",
                    valor_objetado=500_000,
                    estado="RADICADA",
                    es_devolucion="S",
                    codigo_glosa="DE5601",
                    consecutivo_dgh="3",
                ),
                GlosaRecord(
                    eps="E",
                    factura="HUS900082",
                    valor_objetado=500_000,
                    estado="RADICADA",
                    es_devolucion="S",
                    codigo_glosa="DE5601",
                    consecutivo_dgh="4",
                ),
            ]
        )
        db_vacia.commit()
        g, _m = inf.leer_glosas(db_vacia)
        assert (g["900081"]["glosado"], g["900081"]["ratificado"]) == (1_000_000, 1_000_000)
        assert (
            g["900082"]["valor_devuelto"] == 500_000
        )  # devuelta dos veces, vale la factura una vez

    def test_fechas_al_reves_y_notificacion_de_otra_radicacion(self, tmp_path, db_vacia):
        db_vacia.add(
            RadicacionCuentaRecord(
                factura="HUS0000900083",
                envio="40",
                valor=1.0,
                f_factura=datetime(2026, 9, 20),
                f_recibido=datetime(2026, 9, 10),
                entidad="E",
            )
        )
        db_vacia.commit()
        d = tmp_path / "notif"
        _libro(
            d / "08 AGOSTO" / "25" / "DEVOLUCIONES 25 AGOSTO.xlsx",
            {
                "DEVOLUCIONES": [
                    _ENC_DEV,
                    [
                        "L",
                        None,
                        None,
                        None,
                        None,
                        datetime(2026, 8, 25),
                        "E",
                        "HUS0000900083",
                        "9",
                        1.0,
                        None,
                        "",
                        "",
                    ],
                ]
            },
        )
        datos = _mini(
            tmp_path,
            [
                "8. AGOSTO 2026 - SOPORTES RADICACION/E/KARIN/ENV-40/HUS900083/HEV_900006037_HUS900083.pdf"
            ],
            db_vacia,
            str(d),
        )
        f = _fila(datos, "HUS900083")
        assert f["fuera_de_plazo"] == "REVISAR: FECHAS AL REVÉS" and f["dias_habiles"] is None
        assert f["dias_rad_notif"] is None and f["notif_antes_de_radicacion"] == "SÍ"

    def test_notificada_sin_carpeta_sale_en_no_cruzan(self, tmp_path, db_vacia, notificaciones):
        datos = _mini(
            tmp_path,
            [
                "8. AGOSTO 2026 - SOPORTES RADICACION/E/KARIN/ENV-1/HUS900099/HEV_900006037_HUS900099.pdf"
            ],
            db_vacia,
            str(notificaciones),
        )
        assert {x["factura"] for x in datos["notif_sin_carpeta"]} == {
            "HUS900001",
            "HUS900002",
            "HUS900003",
        }
        assert datos["resumen"]["notif_sin_carpeta_ratificado"] == 40_000
        ruta = tmp_path / "x.xlsx"
        inf.escribir_excel(datos, ruta)
        lados = {
            r[0]
            for r in load_workbook(ruta, read_only=True)["PARA_REVISAR"].iter_rows(values_only=True)
        }
        assert "Notificada en Z:, sin carpeta de mes en Y:" in lados


class TestElTrabajoSegunLaRevision:
    def test_el_temporal_no_se_ve_como_el_ultimo_excel(self, tmp_path, monkeypatch):
        import fnmatch

        monkeypatch.setattr(inf, "carpeta_informes", lambda: tmp_path)
        visto = {}

        def corte(origen, destino):
            # Justo antes de renombrar: el temporal existe y no es «el último».
            visto["temporal"] = Path(origen).name
            visto["ultimo"] = inf.ultimo_archivo()
            raise OSError("se cortó")

        monkeypatch.setattr(inf.os, "replace", corte)
        with pytest.raises(OSError):
            inf.escribir_excel(
                _datos_minimos(), tmp_path / "INFORME_RADICACION_Y_20261008_1500.xlsx"
            )
        assert not fnmatch.fnmatch(visto["temporal"], "INFORME_RADICACION_Y_*.xlsx")
        assert visto["ultimo"] is None
        assert not list(tmp_path.iterdir())  # el temporal se borra

    def test_un_informe_cortado_por_un_reinicio_se_avisa(self, tmp_path, monkeypatch):
        monkeypatch.setattr(inf, "carpeta_informes", lambda: tmp_path)
        (tmp_path / "estado.json").write_text(
            '{"estado": "GENERANDO", "inicio": "2026-10-08T15:00", "pedido_por": "auditor@hus"}'
        )
        monkeypatch.setitem(inf._ESTADO, "estado", "LIBRE")
        inf._estado_de_antes()
        assert inf._ESTADO["estado"] == "INTERRUMPIDO" and "auditor@hus" in inf._ESTADO["error"]
        inf._ESTADO.update(estado="LIBRE", error=None)


def _datos_minimos():
    return {
        "facturas": [],
        "tipificacion": [],
        "sin_carpeta": [],
        "notif_sin_carpeta": [],
        "fuera_del_periodo": [],
        "ilegibles": [],
        "resumen": {
            **{
                k: 0
                for k in (
                    "facturas",
                    "valor_radicado",
                    "sin_dgh",
                    "fuera_de_plazo",
                    "dgh_sin_carpeta",
                    "fuera_del_periodo",
                    "fuera_del_periodo_valor",
                    "con_glosa",
                    "glosado",
                    "ratificado",
                    "aceptado",
                    "glosado_adres",
                    "devueltas",
                    "valor_devuelto",
                    "archivos_revisados",
                    "con_nombres_malos",
                    "con_faltantes",
                    "archivos_sueltos_del_envio",
                    "carpetas_ilegibles",
                    "con_glosa_notif",
                    "glosado_notif",
                    "ratificado_notif",
                    "devueltas_notif",
                    "valor_devuelto_notif",
                    "notif_sin_carpeta",
                    "notif_sin_carpeta_glosado",
                    "notif_sin_carpeta_ratificado",
                    "notif_sin_carpeta_devuelto",
                )
            },
            "periodo": (None, None),
            "por_estado_nombre": {},
            "por_codigo": {},
            "indice": {"raiz": "x"},
            "dgh": {"filas": 0},
            "glosas": {"filas": 0},
            "notificaciones": {"leida": False, "motivo": "No se pidió."},
            "revisar_carpetas": True,
        },
    }


class TestElIndiceSegunLaRevision:
    def test_la_carpeta_compartida_no_es_la_eps(self, tmp_path):
        raiz = tmp_path / "r"
        _archivo(
            raiz,
            "9.SEPTIEMBRE - SOPORTES RADICACION/1.COMPARTIDA FACTURACION/ALIANZA MEDELLIN/ENV-1/HUS900090/HEV_900006037_HUS900090.pdf",
        )
        _archivo(
            raiz,
            "10. OCTUBRE 2026 - SOPORTES RADICACION/1. COMPARTIDA/AXA SOAT/ENV-2/HUS900091/HEV_900006037_HUS900091.pdf",
        )
        idx = SoportesIndexer(raiz=str(raiz))
        idx.rebuild()
        assert idx.lookup("HUS900090")[0]["eps"] == "ALIANZA MEDELLIN"
        assert idx.lookup("HUS900091")[0]["eps"] == "AXA SOAT"

    def test_el_indice_guardado_viejo_se_recalcula_al_cargar(self, tmp_path):
        import json

        raiz = tmp_path / "r"
        _archivo(
            raiz,
            "9.SEPTIEMBRE - SOPORTES RADICACION/DISPENSARIO/LILIANA/ENV-1/HUS900092/HEV_900006037_HUS900092.pdf",
        )
        idx = SoportesIndexer(raiz=str(raiz))
        idx.rebuild()
        cache = idx._ruta_cache()
        datos = json.loads(cache.read_text(encoding="utf-8"))
        datos.pop("version_metadatos", None)  # como lo dejó la versión anterior
        for filas in datos["indice"].values():
            for e in filas:
                e["mes"], e["eps"] = None, None
        cache.write_text(json.dumps(datos), encoding="utf-8")
        otro = SoportesIndexer(raiz=str(raiz))
        e = otro.lookup("HUS900092", auto_rebuild=False)[0]
        assert (e["mes"], e["eps"]) == ("SEPTIEMBRE", "DISPENSARIO")


# ── El Excel más claro (08-10-2026) ─────────────────────────────────────────
#
# Yesid, con el primer informe real en la mano: «ayúdame a que sea más
# entendible sin tanto ruido visual». Estas pruebas cuidan lo que se le quitó.


def _excel_con_z(servidor, db, notificaciones, tmp_path):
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
    ruta = tmp_path / "claro.xlsx"
    inf.escribir_excel(datos, ruta)
    return datos, ruta


def _hoja(ruta, nombre):
    """(título de la fila 1, encabezado de la fila 2, renglones de datos)."""
    filas = list(load_workbook(ruta, read_only=True)[nombre].iter_rows(values_only=True))
    return filas[0][0], list(filas[1]), filas[2:]


class TestElExcelClaro:
    def test_una_sola_cifra_de_glosa_a_la_vista(self, servidor, db, notificaciones, tmp_path):
        """Con Z: leída, la columna «Glosado» es la notificada (150.000), no la
        del motor (200.000); la del motor queda plegada con su propio nombre."""
        _, ruta = _excel_con_z(servidor, db, notificaciones, tmp_path)
        ws = load_workbook(ruta)["RADICADAS"]
        enc = [c.value for c in ws[2]]
        assert enc.count("Glosado") == 1
        fila = next(r for r in ws.iter_rows(min_row=3, values_only=True) if r[0] == "HUS900001")
        assert fila[enc.index("Glosado")] == 150_000
        col_motor = enc.index("Glosado (motor)") + 1
        plegadas = [
            d
            for d in ws.column_dimensions.values()
            if d.hidden and d.min and d.min <= col_motor <= d.max
        ]
        assert plegadas and plegadas[0].outline_level == 1

    def test_sin_z_las_cifras_son_las_del_motor_y_se_dice(self, servidor, db, tmp_path):
        datos = _informe(servidor, db)
        ruta = tmp_path / "sin_z.xlsx"
        inf.escribir_excel(datos, ruta)
        textos = [
            str(c)
            for r in load_workbook(ruta, read_only=True)["RESUMEN"].iter_rows(values_only=True)
            for c in r
            if c
        ]
        assert any("Z: no se leyó" in t for t in textos)
        _t, enc, cuerpo = _hoja(ruta, "RADICADAS")
        fila = next(r for r in cuerpo if r[0] == "HUS900001")
        assert fila[enc.index("Glosado")] == 200_000

    def test_mal_nombrados_solo_trae_lo_que_no_cumple(self, servidor, db, tmp_path):
        """Las observaciones (el .PDF en mayúscula, el FEV con un espacio) no
        van en la lista; FACTURA.pdf sí, con un motivo corto."""
        datos = _informe(servidor, db)
        ruta = tmp_path / "malos.xlsx"
        inf.escribir_excel(datos, ruta)
        titulo, enc, cuerpo = _hoja(ruta, "SOPORTES_MAL_NOMBRADOS")
        archivos = {r[enc.index("Archivo")] for r in cuerpo}
        assert "CRC_900006037_HUS900002.PDF" not in archivos
        assert "FEV_900006037_ HUS900005.pdf" not in archivos
        fac = next(r for r in cuerpo if r[enc.index("Archivo")] == "FACTURA.pdf")
        assert fac[enc.index("Qué tiene")] == "Sin abreviatura del Anexo 2"
        no_cumple = sum(1 for t in datos["tipificacion"] if t["estado"] == inf.ESTADO_NO_CUMPLE)
        assert len(cuerpo) == no_cumple
        assert titulo.startswith(f"SOPORTES MAL NOMBRADOS: {no_cumple} archivos")

    def test_los_numeros_de_las_notas_van_como_en_colombia(self):
        assert inf._es(2676) == "2.676"
        assert inf._es(112_321) == "112.321"
        assert inf._es(10.04, 1) == "10,0"
        assert inf._es(0) == "0"
        assert inf._pesos(42_516_082_922.3) == "$ 42.516.082.922"
        assert inf._pct(1, 3) == "33,3 %" and inf._pct(1, 0) == "0 %"

    def test_se_imprime_horizontal_y_a_una_pagina_de_ancho(self, servidor, db, tmp_path):
        datos = _informe(servidor, db)
        ruta = tmp_path / "imprimir.xlsx"
        inf.escribir_excel(datos, ruta)
        wb = load_workbook(ruta)
        for nombre in ("RESUMEN", "POR_ENTIDAD", "RADICADAS", "GLOSADAS"):
            ws = wb[nombre]
            assert ws.page_setup.orientation == "landscape", nombre
            assert ws.sheet_properties.pageSetUpPr.fitToPage, nombre
            assert ws.page_setup.fitToWidth == 1, nombre
        assert wb["RADICADAS"].print_title_rows.replace("$", "") == "1:2"

    def test_por_entidad_empieza_por_el_total(self, servidor, db, tmp_path):
        datos = _informe(servidor, db)
        ruta = tmp_path / "total.xlsx"
        inf.escribir_excel(datos, ruta)
        _t, enc, cuerpo = _hoja(ruta, "POR_ENTIDAD")
        assert cuerpo[0][0] == "TOTAL" and cuerpo[0][1] == len(datos["facturas"])
        assert sum(r[1] for r in cuerpo[1:]) == cuerpo[0][1]
        assert enc[1:4] == ["Radicadas", "Valor radicado", "Glosadas"]

    def test_sin_datos_tambien_sale(self, tmp_path):
        ruta = tmp_path / "vacio.xlsx"
        inf.escribir_excel(_datos_minimos(), ruta)
        wb = load_workbook(ruta, read_only=True)
        assert "RESUMEN" in wb.sheetnames
        assert len(list(wb["RADICADAS"].iter_rows(values_only=True))) == 2  # título y encabezado


class TestElRecorridoDeLasFacturas:
    """Yesid, 08-10-2026: «no me dice se radicaron 10.000 facturas y de estas
    se glosaron 5000 que son tales y se ratifican 200 que son tales, que es lo
    que yo realmente necesito»."""

    def test_el_resumen_arranca_con_el_recorrido(self, servidor, db, notificaciones, tmp_path):
        datos, ruta = _excel_con_z(servidor, db, notificaciones, tmp_path)
        xs = datos["facturas"]
        glosadas = {x["factura"] for x in xs if x["glosado_notif"]}
        ratificadas = {x["factura"] for x in xs if x["ratificado_notif"]}
        devueltas = {x["factura"] for x in xs if x["devuelta_notif"]}
        assert "HUS900001" in glosadas & ratificadas
        filas = list(load_workbook(ruta, read_only=True)["RESUMEN"].iter_rows(values_only=True))
        paso = {r[0].strip(): r for r in filas if r and isinstance(r[0], str)}
        assert paso["Radicadas"][1] == len(xs)
        assert paso["de ellas, glosadas (glosa inicial)"][1] == len(glosadas)
        assert paso["de ellas, glosadas (glosa inicial)"][4] == sum(x["glosado_notif"] for x in xs)
        assert paso["de ellas, ratificadas"][1] == len(ratificadas)
        assert paso["de ellas, devueltas"][1] == len(devueltas)

    def test_cada_paso_tiene_la_lista_de_cuales(self, servidor, db, notificaciones, tmp_path):
        datos, ruta = _excel_con_z(servidor, db, notificaciones, tmp_path)
        xs = datos["facturas"]
        for hoja, campo in (
            ("GLOSADAS", "glosado_notif"),
            ("RATIFICADAS", "ratificado_notif"),
            ("DEVUELTAS", "devuelta_notif"),
        ):
            titulo, _enc, cuerpo = _hoja(ruta, hoja)
            esperadas = {x["factura"] for x in xs if x[campo]}
            assert {r[0] for r in cuerpo} == esperadas, hoja
            assert titulo.startswith(f"{hoja}: {len(esperadas)} de las {len(xs)} facturas"), hoja

    def test_el_resumen_lleva_a_cada_lista(self, servidor, db, notificaciones, tmp_path):
        _d, ruta = _excel_con_z(servidor, db, notificaciones, tmp_path)
        ws = load_workbook(ruta)["RESUMEN"]
        destinos = {
            c.hyperlink.location for fila in ws.iter_rows() for c in fila if c.hyperlink is not None
        }
        for hoja in ("RADICADAS", "GLOSADAS", "RATIFICADAS", "DEVUELTAS", "POR_ENTIDAD"):
            assert f"'{hoja}'!A1" in destinos, hoja

    def test_por_entidad_cuenta_facturas_glosadas_y_ratificadas(
        self, servidor, db, notificaciones, tmp_path
    ):
        datos, ruta = _excel_con_z(servidor, db, notificaciones, tmp_path)
        _t, enc, cuerpo = _hoja(ruta, "POR_ENTIDAD")
        total = cuerpo[0]
        xs = datos["facturas"]
        assert total[enc.index("Glosadas")] == sum(1 for x in xs if x["glosado_notif"])
        assert total[enc.index("Ratificadas")] == sum(1 for x in xs if x["ratificado_notif"])


# ── Lo que mostró la primera corrida real (08-10-2026, 15:59) ───────────────
#
# Tres agentes revisaron el Excel real (112.321 facturas) contra los listados
# de Y:. Rutas y nombres copiados de lo que encontraron; números inventados.


class TestLoQueMostroLaCorridaReal:
    C1 = f"{AGO}/COOSALUD/VANESSA/ENV-226689-R-C/IMG/HUS900001"

    def test_numero_mal_escrito_no_crea_otra_factura(self, tmp_path, db):
        """«CRC_900006037_HUS90001.PDF» y «HUS90001.xml» dentro de la carpeta
        HUS900001: antes salían como la factura HUS90001 (sin DGH) y HUS900001
        quedaba «sin XML»."""
        datos = _mini(
            tmp_path,
            [
                f"{self.C1}/HEV_900006037_HUS900001.pdf",
                f"{self.C1}/CRC_900006037_HUS90001.PDF",
                f"{self.C1}/HUS90001.xml",
            ],
            db,
        )
        assert [x["factura"] for x in datos["facturas"]] == ["HUS900001"]
        f1 = _fila(datos, "HUS900001")
        assert f1["n_archivos"] == 3
        assert "XML" not in f1["faltan"]
        assert f1["otros_numeros"] == "HUS90001"
        crc = next(t for t in datos["tipificacion"] if t["archivo"].startswith("CRC"))
        assert crc["estado"] == inf.ESTADO_NO_CUMPLE and "no es el de la carpeta" in crc["detalle"]
        assert datos["resumen"]["numeros_mal_escritos"] == 1

    def test_si_el_otro_numero_esta_en_el_dgh_no_se_junta_pero_se_marca(self, tmp_path, db):
        """HUS900002 sí está en el DGH: su archivo dentro de la carpeta de la
        HUS900001 no se mueve (no se adivina), pero sale NO CUMPLE."""
        datos = _mini(
            tmp_path,
            [f"{self.C1}/HEV_900006037_HUS900001.pdf", f"{self.C1}/EPI_900006037_HUS900002.pdf"],
            db,
        )
        assert {x["factura"] for x in datos["facturas"]} == {"HUS900001", "HUS900002"}
        epi = next(t for t in datos["tipificacion"] if t["archivo"].startswith("EPI"))
        assert epi["estado"] == inf.ESTADO_NO_CUMPLE

    def test_sin_dgh_no_se_junta_nada(self, tmp_path, db_vacia):
        datos = _mini(
            tmp_path,
            [f"{self.C1}/HEV_900006037_HUS900001.pdf", f"{self.C1}/CRC_900006037_HUS90001.PDF"],
            db_vacia,
        )
        assert {x["factura"] for x in datos["facturas"]} == {"HUS900001", "HUS90001"}

    @pytest.mark.parametrize(
        "rel",
        [
            rf"{ABR}\ADRES\8.PAQUETE ADRES ADRES ENE-ABR 2025 -305 FACTURAS Devueltas\CUV-JSON\HUS900001_CUV.json",
            rf"{ABR}\ADRES\8.PAQUETE ADRES ADRES ENE-ABR 2025 -305 FACTURAS Devueltas\XML\HUS900001.xml",
            rf"{ABR}\ADRES\6.PAQUETE ADRES FEB-MAR 24-04-2026 Facturas 40 OK\EXTEMPORANEAS\ENV-1\HUS900001.pdf",
            r"5. MAYO 2026 - SOPORTES RADICACION\UT NORSALUD PPL\Pendt Abril\ENV-2\HUS900001.pdf",
            r"3. MARZO 2026 - SOPORTES RADICACION\FAMISANAR\JSON\HUS900001.json",
        ],
    )
    def test_subcarpetas_de_paquete_no_son_quien_radico(self, rel):
        raiz = r"\\Prime\radicacion_2026"
        assert inf.ubicar(raiz + "\\" + rel, raiz).persona is None

    def test_radicar_en_la_compartida_es_de_facturacion(self):
        raiz = r"\\Prime\radicacion_2026"
        rel = r"6. JUNIO 2026 - SOPORTES RADICACION\1. COMPARTIDA FACTURACION\ESCANEO\PREVISORA\RADICAR\ENV-3\HUS900001.pdf"
        u = inf.ubicar(raiz + "\\" + rel, raiz)
        assert u.persona is None and u.quien == "CARPETA COMPARTIDA DE FACTURACIÓN"

    def test_las_personas_de_verdad_siguen(self):
        for nombre in ("KARIN", "LILIANA", "VANESSA", "SOFIA", "CRISTHIAN", "OSCAR", "DIANA"):
            assert inf.es_persona(nombre), nombre

    def test_el_ano_al_final_no_es_parte_de_la_entidad(self):
        assert inf.limpiar_entidad("DISPENSARIO 2024") == "DISPENSARIO"
        assert inf.limpiar_entidad("8.PAQUETE ADRES 2025 OK") == "8.PAQUETE ADRES 2025 OK"

    def test_la_carpeta_ilegible_dice_por_que(self, tmp_path):
        existe = tmp_path / "HUS900001"
        existe.mkdir()
        (existe / "HEV_900006037_HUS900001.pdf").write_text("x")
        no_existe = str(tmp_path / "ENV-236599" / "HUS568276")
        archivos, ilegibles = inf.listar_carpetas([str(existe), no_existe])
        assert len(archivos[str(existe)]) == 1
        assert "Ya no existe" in ilegibles[no_existe]


def _inicial(factura, consecutivo, valor, fecha):
    return [
        "KAREN",
        fecha,
        datetime(2026, 2, 20),
        fecha,
        fecha,
        "U1 - FIDEICOMISOS",
        factura,
        consecutivo,
        valor,
        datetime(2026, 4, 1),
        "N",
        6,
    ]


class TestLaGlosaRepetida:
    """Corrida real: 182 facturas con la glosa inicial al doble exacto. La
    misma glosa llegó en dos entregas (13-feb y 5-mar) con otro consecutivo."""

    def _leer(self, tmp_path, entregas):
        d = tmp_path / "notif"
        for carpeta, filas in entregas.items():
            _libro(
                d / carpeta / "GLOSAS.xlsx",
                {"INICIAL": [["ENTREGA GLOSA INICIAL"], _ENC_INICIAL, *filas]},
            )
        return inf.leer_notificaciones(str(d))[0]

    def test_en_otra_entrega_con_el_mismo_valor_se_cuenta_una_vez(self, tmp_path):
        por = self._leer(
            tmp_path,
            {
                "02 FEBRERO/13": [
                    _inicial("HUS0000465749", "150001", 2_000_000, datetime(2026, 2, 13))
                ],
                "03 MARZO/05": [
                    _inicial("HUS0000465749", "160002", 2_000_000, datetime(2026, 3, 5))
                ],
            },
        )
        d = por["465749"]
        assert d["glosado"] == 2_000_000 and d["n_inicial"] == 2
        assert d["repetidas"] == [f"cons. 160002 en {Path('03 MARZO', '05', 'GLOSAS.xlsx')}"]

    def test_en_la_misma_entrega_se_suman(self, tmp_path):
        f = datetime(2026, 2, 13)
        por = self._leer(
            tmp_path,
            {
                "02 FEBRERO/13": [
                    _inicial("HUS0000465749", "150001", 300_000, f),
                    _inicial("HUS0000465749", "150002", 300_000, f),
                ]
            },
        )
        assert por["465749"]["glosado"] == 600_000 and not por["465749"]["repetidas"]

    def test_con_otro_valor_se_suman(self, tmp_path):
        por = self._leer(
            tmp_path,
            {
                "02 FEBRERO/13": [
                    _inicial("HUS0000465749", "150001", 300_000, datetime(2026, 2, 13))
                ],
                "03 MARZO/05": [_inicial("HUS0000465749", "160002", 200_000, datetime(2026, 3, 5))],
            },
        )
        assert por["465749"]["glosado"] == 500_000 and not por["465749"]["repetidas"]

    def test_glosado_mayor_que_la_factura_se_avisa_y_no_se_recorta(self, tmp_path, db):
        """HUS900002 vale 500.000 en el DGH; dos glosas de valor distinto suman
        700.000. No se recorta (lo decide el auditor): se avisa."""
        d = tmp_path / "notif"
        _libro(
            d / "08 AGOSTO" / "20" / "GLOSAS.xlsx",
            {
                "INICIAL": [
                    ["ENTREGA GLOSA INICIAL"],
                    _ENC_INICIAL,
                    _inicial("HUS0000900002", "190010", 400_000, datetime(2026, 8, 20)),
                    _inicial("HUS0000900002", "190011", 300_000, datetime(2026, 8, 20)),
                ]
            },
        )
        c = f"{AGO}/ASMETSALUD/KARIN/ENV-233507/HUS900002"
        datos = _mini(tmp_path, [f"{c}/HEV_900006037_HUS900002.pdf"], db, str(d))
        f2 = _fila(datos, "HUS900002")
        assert f2["glosado_notif"] == 700_000 and f2["glosado_mayor"] == "SÍ"
        assert datos["resumen"]["glosado_mayor"] == 1
        ruta = tmp_path / "mayor.xlsx"
        inf.escribir_excel(datos, ruta)
        _t, _e, cuerpo = _hoja(ruta, "PARA_REVISAR")
        assert any(r[0] == "Glosado mayor que el valor de la factura" for r in cuerpo)


class TestLoObligatorioSegunLaCorridaReal:
    """«Sin XML, RIPS o CUV» salía en 56.778 facturas del período. La mayoría
    tenía el XML adentro de un .zip, el RIPS en TXT en la carpeta del envío, o
    eran de NUEVA EPS con el RIPS y la validación pero sin el XML en Y:."""

    def _zip(self, raiz, rel, adentro):
        import zipfile

        p = raiz / Path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(p, "w") as z:
            for n in adentro:
                z.writestr(n, "x")

    def test_lo_que_esta_dentro_del_zip_no_falta(self, tmp_path, db_vacia):
        c = f"{OCT}/POSITIVA/KARIN/ENV-235598-OK-C-DGH/HUS900040"
        raiz = tmp_path / "radicacion_2026"
        self._zip(
            raiz,
            f"{c}/HUS900040.zip",
            ["HUS900040.xml", "Rips_HUS900040.json", "ResultadosMSPS_HUS900040_CUV.json"],
        )
        datos = _mini(tmp_path, [f"{c}/HEV_900006037_HUS900040.pdf"], db_vacia)
        f = _fila(datos, "HUS900040")
        assert f["faltan"] == ""
        assert "XML dentro del .zip" in f["obligatorios_nota"]
        assert datos["resumen"]["dentro_del_zip"] == 1

    def test_un_zip_que_no_abre_no_se_da_por_faltante_sin_decirlo(self, tmp_path, db_vacia):
        c = f"{OCT}/POSITIVA/KARIN/ENV-235598-OK-C-DGH/HUS900041"
        datos = _mini(
            tmp_path,
            [f"{c}/HEV_900006037_HUS900041.pdf", f"{c}/encrypted_HUS900041.zip"],
            db_vacia,
        )
        f = _fila(datos, "HUS900041")
        assert "XML de la factura" in f["faltan"]  # no se pudo ver: sigue faltando en Y:
        assert "No se pudo abrir" in f["obligatorios_nota"]
        assert datos["resumen"]["zip_sin_abrir"] == 1

    def test_el_rips_en_txt_del_envio_se_encuentra(self, tmp_path, db_vacia):
        rips = f"{SEP}/1.COMPARTIDA FACTURACION/1. RIPS/POLICIA/ENV-234197-OK"
        c = f"{SEP}/1.COMPARTIDA FACTURACION/ESCANEO/POLICIA/ENV-234197-OK/HUS900042"
        datos = _mini(
            tmp_path,
            [
                f"{c}/HEV_900006037_HUS900042.pdf",
                f"{rips}/AF234197.TXT",
                f"{rips}/US234197.TXT",
                f"{rips}/CT234197.TXT",
            ],
            db_vacia,
        )
        f = _fila(datos, "HUS900042")
        assert f["faltan"] == "XML de la factura"  # el XML sí falta de verdad
        assert "RIPS en TXT del envío" in f["obligatorios_nota"]
        assert "Sin CUV" in f["obligatorios_nota"]
        assert datos["resumen"]["rips_txt_del_envio"] == 1

    def test_nueva_eps_solo_sin_el_xml_lo_dice_claro(self, tmp_path, db_vacia):
        env = f"{AGO}/NUEVA EPS/KARIN/ENV-231356-OK-C-DGH"
        datos = _mini(
            tmp_path,
            [
                f"{env}/SOPORTES/HUS900043/HEV_900006037_HUS900043.pdf",
                f"{env}/RIPS/Rips_HUS900043.json",
                f"{env}/RIPS/ResultadosDoker_HUS900043_1207.json",
            ],
            db_vacia,
        )
        f = _fila(datos, "HUS900043")
        assert f["faltan"] == "XML de la factura"
        assert "el XML no está guardado en Y:" in f["obligatorios_nota"]
        assert datos["resumen"]["solo_falta_xml"] == 1

    def test_sin_revisar_carpetas_no_se_abre_nada(self, tmp_path, db_vacia, monkeypatch):
        llamado = []
        monkeypatch.setattr(inf, "mirar_comprimido", lambda r: llamado.append(r) or set())
        monkeypatch.setattr(inf, "rips_txt_por_envio", lambda *a, **k: llamado.append(a) or {})
        raiz = tmp_path / "radicacion_2026"
        c = f"{OCT}/POSITIVA/KARIN/ENV-1/HUS900044"
        for r in (f"{c}/HEV_900006037_HUS900044.pdf", f"{c}/HUS900044.zip"):
            _archivo(raiz, r)
        idx = SoportesIndexer(raiz=str(raiz))
        idx.rebuild()
        inf.armar_informe(db_vacia, list(idx.todas_las_entradas()), str(raiz), idx.stats(), False)
        assert llamado == []

    def test_mirar_comprimido_casos_borde(self, tmp_path):
        vacio = tmp_path / "vacio.zip"
        vacio.write_bytes(b"")
        assert inf.mirar_comprimido(str(vacio)) is None
        assert inf.mirar_comprimido(str(tmp_path / "no_existe.zip")) is None
        assert inf.mirar_comprimido(str(tmp_path / "x.rar")) is None
        self._zip(tmp_path, "solo_txt.zip", ["AF1.TXT", "carpeta/US1.TXT"])
        assert inf.mirar_comprimido(str(tmp_path / "solo_txt.zip")) == {"RIPS"}


# ── Lo pendiente de radicar y el veredicto antes de radicar (04-11-2026) ──
# Yesid, con «Radicación y plazos» en pantalla: «la idea es que se lean las
# rutas para ver lo que están pendientes como se tipificaron como esta […] y
# necesito es un informe completo». Las carpetas, según sus listados del 08-10:
# «1. COMPARTIDA» es lo que deja Facturación; la carpeta de la entidad, con la
# de quién radicó debajo, es lo radicado. Los envíos radicados llevan «OK»
# («ENV-231356-OK-C-DGH», «ENV-235326-OK»). Datos inventados.
NOV = "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
HOY = datetime(2026, 11, 4).date()


def _completa(carpeta: str, numero: str) -> list[str]:
    return [
        f"{carpeta}/HEV_900006037_HUS{numero}.pdf",
        f"{carpeta}/HUS{numero}.xml",
        f"{carpeta}/HUS{numero}.json",
        f"{carpeta}/HUS{numero}_CUV.json",
    ]


@pytest.fixture
def pendientes(tmp_path, db_vacia):
    comp = f"{NOV}/1. COMPARTIDA/NUEVA EPS/ENV-240001"
    rutas = (
        _completa(f"{comp}/HUS910001", "910001")
        + _completa(f"{comp}/HUS910002", "910002")
        + [x for x in _completa(f"{comp}/HUS910003", "910003") if not x.endswith(".xml")]
        + _completa(f"{NOV}/1. COMPARTIDA/AXA SOAT/ENV-240002-OK/HUS910004", "910004")
        + _completa(f"{NOV}/SANITAS/VANESSA/ENV-240003/HUS910005", "910005")
        + ["Con inconvenientes/NUEVA EPS/HUS910006/HUS910006.pdf"]
        + _completa(f"{NOV}/1. COMPARTIDA/NUEVA EPS/ENV-240004/HUS910007", "910007")
    )
    db_vacia.add_all(
        [
            # Expedida el 30-10: le quedan días para radicar.
            RadicacionCuentaRecord(
                factura="HUS0000910001",
                envio="240001",
                valor=100_000.0,
                f_factura=datetime(2026, 10, 30),
                entidad="NUEVA EPS",
            ),
            # Expedida el 1-09: ya pasaron los 22 días hábiles (DE56).
            RadicacionCuentaRecord(
                factura="HUS0000910002",
                envio="240001",
                valor=200_000.0,
                f_factura=datetime(2026, 9, 1),
                entidad="NUEVA EPS",
            ),
            # En la carpeta de Facturación, pero el DGH ya la tiene radicada.
            RadicacionCuentaRecord(
                factura="HUS0000910007",
                envio="240004",
                valor=50_000.0,
                f_factura=datetime(2026, 10, 1),
                f_recibido=datetime(2026, 10, 20),
                entidad="NUEVA EPS",
            ),
        ]
    )
    db_vacia.commit()
    return _mini(tmp_path, rutas, db_vacia, hoy=HOY)


class TestLoPendienteDeRadicar:
    @pytest.mark.parametrize(
        "numero,estado",
        [
            ("HUS910001", "PENDIENTE"),
            ("HUS910002", "PENDIENTE"),
            ("HUS910003", "PENDIENTE"),
            ("HUS910004", "RADICADA"),  # el envío dice «OK»
            ("HUS910005", "RADICADA"),  # está en la carpeta de la entidad
            # RF-11 (04-11-2026): «Con inconvenientes» = le falta un soporte médico.
            ("HUS910006", "CON INCONVENIENTES"),
            ("HUS910007", "RADICADA"),  # el DGH tiene la fecha de radicación
        ],
    )
    def test_el_estado_de_cada_factura(self, pendientes, numero, estado):
        # La de «Con inconvenientes» va aparte, con las de fuera de las carpetas de mes.
        todas = pendientes["facturas"] + pendientes["fuera_del_periodo"]
        assert next(x for x in todas if x["factura"] == numero)["estado_radicacion"] == estado

    def test_cada_estado_dice_por_que(self, pendientes):
        assert "OK" in _fila(pendientes, "HUS910004")["por_que_estado"]
        assert "DGH" in _fila(pendientes, "HUS910007")["por_que_estado"]

    def test_con_inconvenientes_le_falta_un_soporte_medico(self, pendientes):
        """RF-11, Yesid 04-11-2026: «"Con inconvenientes" significa que le falta
        un soporte médico, NO cambia el estado a radicada»."""
        fila = next(x for x in pendientes["fuera_del_periodo"] if x["factura"] == "HUS910006")
        assert "soporte médico" in fila["por_que_estado"]
        assert fila["veredicto"].startswith("LE FALTA UN SOPORTE MÉDICO")
        assert "LISTA PARA RADICAR" not in fila["veredicto"]

    def test_la_que_esta_completa_y_a_tiempo_esta_lista(self, pendientes):
        fila = _fila(pendientes, "HUS910001")
        assert fila["veredicto"] == "LISTA PARA RADICAR"
        # Del 30-10 (viernes) al 4-11: el 2-11 es festivo (Todos los Santos).
        assert fila["dias_desde_factura"] == 2

    def test_la_que_paso_los_22_dias_la_pueden_devolver_por_de56(self, pendientes):
        veredicto = _fila(pendientes, "HUS910002")["veredicto"]
        assert "DE56" in veredicto
        assert "22" in veredicto

    def test_la_que_no_tiene_el_xml_no_esta_lista(self, pendientes):
        veredicto = _fila(pendientes, "HUS910003")["veredicto"]
        assert "LE FALTA" in veredicto and "XML" in veredicto
        assert "LISTA PARA RADICAR" not in veredicto

    def test_las_radicadas_no_llevan_veredicto(self, pendientes):
        assert _fila(pendientes, "HUS910005")["veredicto"] == ""

    def test_la_pantalla_las_cuenta_por_entidad(self, pendientes):
        p = inf.para_la_pantalla(pendientes)["pendientes"]
        assert p["facturas"] == 3
        assert p["listas"] == 1
        assert p["fuera_de_plazo"] == 1
        assert p["con_faltantes"] == 1
        # La de «Con inconvenientes» ya no se cuenta como «fuera de las
        # carpetas»: va en su renglón (RF-11, 04-11-2026).
        assert p["fuera_de_las_carpetas"] == 0
        assert p["con_inconvenientes"] == 1
        nueva = next(e for e in p["por_entidad"] if e["nombre"] == "NUEVA EPS")
        assert (nueva["facturas"], nueva["listas"]) == (3, 1)


def test_las_carpetas_de_manejo_interno_no_la_vuelven_radicada(tmp_path, db_vacia):
    """RF-11, Yesid 04-11-2026: las demás («Radicacion Digital - Carpeta 2»,
    «recepcion», «Ruta_Hacia», «soportes_mesa») «son de manejo interno y
    tampoco cambian el estado de la factura a radicada»."""
    datos = _mini(
        tmp_path,
        [
            "Radicacion Digital - Carpeta 2/NUEVA EPS/HUS910020/HUS910020.pdf",
            "recepcion/HUS910021/HUS910021.pdf",
            "Ruta_Hacia/HUS910022/HUS910022.pdf",
            "soportes_mesa/HUS910023/HUS910023.pdf",
        ],
        db_vacia,
        hoy=HOY,
    )
    filas = {x["factura"]: x for x in datos["fuera_del_periodo"]}
    assert set(filas) == {"HUS910020", "HUS910021", "HUS910022", "HUS910023"}
    for fila in filas.values():
        assert fila["estado_radicacion"] == "FUERA DE LAS CARPETAS DE MES"
        assert "manejo interno" in fila["por_que_estado"]

    def test_el_excel_trae_la_hoja_de_pendientes(self, pendientes, tmp_path):
        ruta = tmp_path / "informe.xlsx"
        inf.escribir_excel(pendientes, ruta)
        libro = load_workbook(ruta, read_only=True)
        assert "PENDIENTES" in libro.sheetnames
        filas = [list(f) for f in libro["PENDIENTES"].iter_rows(values_only=True)]
        facturas = {f[0] for f in filas[2:]}
        assert facturas == {"HUS910001", "HUS910002", "HUS910003"}
        assert any("LISTA PARA RADICAR" in str(c) for f in filas for c in f)


class TestLasDevolucionesEnLaPantalla:
    """Por el Anexo Técnico No. 3 de la Res. 2284, las causales de devolución
    son taxativas (DE16, DE44, DE50, DE56). En la pantalla salían TA2901, TA0201
    y TA0801 en la lista de devoluciones."""

    def test_solo_las_causales_de_devolucion_con_su_texto_oficial(self, servidor, db):
        p = inf.para_la_pantalla(_informe(servidor, db))
        causales = [c["causal"] for c in p["causales_devolucion"]]
        assert any(c.startswith("DE5601 ") for c in causales)
        assert not any(c.startswith("SO0101") for c in causales)
        de5601 = next(c for c in causales if c.startswith("DE5601 "))
        assert "veintidós (22) días hábiles" in de5601

    def test_la_s_con_causal_de_glosa_ya_es_glosa(self, servidor, db):
        """P-227 (PN-73, 23-11-2026; Yesid: «Como glosas, en todo»). Antes, la fila
        marcada «S» con una causal de glosa (SO0101) salía aparte, como devolución
        con causal de glosa. Ahora es glosa: el aparte queda vacío y la pantalla no
        lo muestra (`devolucionesDeGlosa`)."""
        p = inf.para_la_pantalla(_informe(servidor, db))
        aparte = p["devoluciones_con_causal_de_glosa"]
        assert aparte["facturas"] == 0 and aparte["codigos"] == []


# ── El recorrido entero con net22 (04-11-2026, RF-01) ─────────────────────
# Yesid: «unifica el recorrido completo de la factura (expedida, en Y:,
# radicada, glosada/devuelta/ratificada)». net22 inventado con la forma real
# (revisión de octubre del 04-11). Los NIT son los de la ficha de entidades.
@pytest.fixture
def recorrido(tmp_path, db_vacia):
    from tests.test_services.test_net22_facturas import _armar, factura_xml

    net22 = tmp_path / "net22"
    for numero, fecha, nit, rips in (
        ("HUS910001", "2026-09-01", "900156264", True),  # pendiente en Y:, vieja
        ("HUS910005", "2026-11-02", "800251440", True),  # radicada en Y:
        # No llegó a Y: y no tiene RIPS. Del 1-10 al 4-11 serían exactamente 22 días
        # hábiles (festivos del 12-10 y del 2-11): dentro del plazo. Del 15-09, no.
        ("HUS910009", "2026-09-15", "900226715", False),
        ("HUS910010", "2026-10-02", "900156264", True),  # radicada en el DGH sin Y:
    ):
        _armar(net22, "202611", numero, rips=rips, xml=factura_xml(numero, fecha, nit, "X", "1000"))
    db_vacia.add(
        RadicacionCuentaRecord(
            factura="HUS0000910010",
            envio="1",
            valor=1000.0,
            f_factura=datetime(2026, 10, 2),
            f_recibido=datetime(2026, 10, 15),
            entidad="NUEVA EPS",
        )
    )
    db_vacia.commit()
    rutas = _completa(f"{NOV}/1. COMPARTIDA/NUEVA EPS/ENV-240001/HUS910001", "910001") + _completa(
        f"{NOV}/SANITAS/VANESSA/ENV-240003/HUS910005", "910005"
    )
    return _mini(
        tmp_path,
        rutas,
        db_vacia,
        hoy=HOY,
        raiz_net22=str(net22),
        cache_net22=tmp_path / "cache_net22.json",
    )


class TestElRecorridoConNet22:
    def test_la_fila_de_y_trae_lo_de_net22(self, recorrido):
        fila = _fila(recorrido, "HUS910001")
        assert fila["en_net22"] == "SÍ"
        assert fila["entidad_xml"] == "NUEVA EMPRESA PROMOTORA DE SALUD S.A."
        assert fila["f_expedicion"] == datetime(2026, 9, 1).date()

    def test_la_pendiente_sin_fecha_del_dgh_usa_la_del_xml(self, recorrido):
        fila = _fila(recorrido, "HUS910001")
        assert fila["dias_desde_factura"] > 22
        assert "DE56" in fila["veredicto"]

    def test_la_que_no_llego_a_y(self, recorrido):
        x = next(f for f in recorrido["sin_llegar_a_y"] if f["factura"] == "HUS910009")
        assert x["estado"] == "EXPEDIDA, NO HA LLEGADO A Y:"
        assert x["entidad"] == "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."
        assert "FACTURACIÓN NO HA DEJADO SUS SOPORTES EN Y:" in x["veredicto"]
        assert "DE56" in x["veredicto"]
        assert "el RIPS" in x["veredicto"]

    def test_la_radicada_en_el_dgh_sin_carpeta_no_se_cuenta_como_pendiente(self, recorrido):
        x = next(f for f in recorrido["sin_llegar_a_y"] if f["factura"] == "HUS910010")
        assert x["estado"] == "RADICADA (sin carpeta en Y:)"
        assert x["veredicto"] == ""

    def test_la_pantalla_cuenta_el_recorrido(self, recorrido):
        r = inf.para_la_pantalla(recorrido)["recorrido"]
        assert r["leida"] is True
        assert (
            r["expedidas"],
            r["llegaron_a_y"],
            r["radicadas"],
            r["pendientes"],
            r["sin_llegar"],
        ) == (
            4,
            2,
            2,
            1,
            1,
        )
        assert {"que": "el RIPS", "facturas": 1} in r["faltan_en_net22"]
        nombres = {e["nombre"] for e in r["por_entidad"]}
        assert "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A." in nombres

    def test_el_excel_trae_el_recorrido(self, recorrido, tmp_path):
        ruta = tmp_path / "informe.xlsx"
        inf.escribir_excel(recorrido, ruta)
        libro = load_workbook(ruta, read_only=True)
        assert "RECORRIDO" in libro.sheetnames
        filas = list(libro["RECORRIDO"].iter_rows(values_only=True))[2:]
        assert {f[0] for f in filas} == {"HUS910001", "HUS910005", "HUS910009", "HUS910010"}

    def test_sin_net22_la_pantalla_lo_dice(self, servidor, db):
        r = inf.para_la_pantalla(_informe(servidor, db))["recorrido"]
        assert r["leida"] is False and r["motivo"]


# ── La evidencia de que se subió (09-11-2026, RF-13) ───────────────────────
#
# Yesid, 09-11-2026: que el motor diga «si todo tiene su soporte de que se subio
# a la plataforma»; la evidencia son «pantallazos, pdf y imagenes». Las carpetas
# copian la forma del listado real que mandó ese día (ALIANZA MEDELLIN\KARIN\
# ENV-237885-OK-C: el certificado suelto en el envío, la factura en su
# subcarpeta) y los nombres que salieron en la medición de febrero a noviembre.
NOV = "11. NOVIEMBRE 2026 - SOPORTES RADICACION"


@pytest.fixture
def envios(tmp_path, db_vacia):
    rutas = []
    # 1. El ejemplo de Yesid: el certificado de la plataforma, suelto en el envío.
    e = f"{NOV}/ALIANZA MEDELLIN/KARIN/ENV-237885-OK-C"
    rutas += [f"{e}/Certificado_Carga_Soporte_20261105161338782_900006037.pdf"]
    rutas += [f"{e}/HUS920001/{c}_900006037_HUS920001.pdf" for c in ("FEV", "HEV", "EPI", "CRC")]
    rutas += [f"{e}/HUS920001/HUS920001.zip"]
    # 2. SOAT con los soportes sin el nombre de la norma y nada más.
    e = f"{NOV}/AXA SOAT/LAURA/ENV-237900-OK"
    rutas += [
        f"{e}/HUS920002/{n}"
        for n in ("FURIPS.pdf", "HISTORIA CLINICA.pdf", "FACTURA.pdf", "OTROS.pdf", "HUS920002.xml")
    ]
    # 3. Solo un pantallazo de error.
    e = f"{NOV}/FOMAG/KARIN/ENV-237910-OK-C"
    rutas += [f"{e}/ERROR-1-CUV FALSE.png", f"{e}/HUS920003/FEV_900006037_HUS920003.pdf"]
    # 4. Un error y después el cargue bueno.
    e = f"{NOV}/FOMAG/KARIN/ENV-237911-OK-C"
    rutas += [f"{e}/ERROR-2.png", f"{e}/Captura de pantalla 2026-11-06 101010.png"]
    rutas += [f"{e}/HUS920004/FEV_900006037_HUS920004.pdf"]
    # 5. Un PDF con solo el número del envío: por aclarar.
    e = f"{NOV}/NUEVA EPS/KARIN/ENV-237920-OK"
    rutas += [f"{e}/237920.pdf", f"{e}/HUS920005/FEV_900006037_HUS920005.pdf"]
    # 6. En la carpeta de Facturación, sin «OK»: pendiente, no se le pide evidencia.
    rutas += [f"{NOV}/1. COMPARTIDA/COOSALUD/ENV-237930/HUS920006/FEV_900006037_HUS920006.pdf"]
    # 7. Radicada en la carpeta de la entidad, sin carpeta de envío (FAMISANAR va por fecha).
    rutas += [f"{NOV}/FAMISANAR/KARIN/04-11-2026/HUS920007/FEV_900006037_HUS920007.pdf"]
    return tmp_path, rutas, db_vacia


class TestLaEvidenciaDeQueSeSubio:
    def test_cada_factura_radicada_dice_si_hay_evidencia(self, envios):
        tmp, rutas, db = envios
        datos = _mini(tmp, rutas, db)
        f = _fila(datos, "HUS920001")
        assert f["evidencia"] == ev.CON_EVIDENCIA
        assert f["evidencia_archivo"] == (
            "Certificado_Carga_Soporte_20261105161338782_900006037.pdf"
        )
        assert f["envio_carpeta"] == "ENV-237885-OK-C"
        assert _fila(datos, "HUS920002")["evidencia"] == ev.SIN_EVIDENCIA
        assert _fila(datos, "HUS920003")["evidencia"] == ev.SOLO_ERROR
        assert _fila(datos, "HUS920004")["evidencia"] == ev.CON_EVIDENCIA
        assert _fila(datos, "HUS920005")["evidencia"] == ev.POR_ACLARAR
        assert _fila(datos, "HUS920006")["evidencia"] == ""  # pendiente
        assert _fila(datos, "HUS920007")["evidencia"] == ev.SIN_CARPETA_DE_ENVIO

    def test_los_envios_con_ok_sin_evidencia_y_con_error(self, envios):
        tmp, rutas, db = envios
        datos = _mini(tmp, rutas, db)
        sin = {x["envio"]: x for x in datos["envios_sin_evidencia"]}
        assert set(sin) == {"ENV-237900-OK", "ENV-237910-OK-C", "ENV-237920-OK"}
        assert sin["ENV-237900-OK"]["soportes_sin_norma"] == 4
        assert sin["ENV-237900-OK"]["quien"] == "LAURA"
        assert sin["ENV-237900-OK"]["lista_facturas"] == "HUS920002"
        assert sin["ENV-237920-OK"]["dudosos"] == "237920.pdf"
        assert {x["envio"] for x in datos["envios_con_error"]} == {
            "ENV-237910-OK-C",
            "ENV-237911-OK-C",
        }
        e = datos["resumen"]["evidencia"]
        assert (e["envios_con_ok"], e["con_evidencia"], e["sin_evidencia"]) == (5, 2, 1)
        assert (e["por_aclarar"], e["solo_error"], e["con_error_adentro"]) == (1, 1, 2)

    def test_sin_revisar_las_carpetas_no_se_inventa(self, envios):
        tmp, rutas, db = envios
        raiz = tmp / "radicacion_2026"
        for r in rutas:
            _archivo(raiz, r)
        idx = SoportesIndexer(raiz=str(raiz))
        idx.rebuild()
        datos = inf.armar_informe(db, list(idx.todas_las_entradas()), str(raiz), idx.stats(), False)
        assert _fila(datos, "HUS920001")["evidencia"] == ev.NO_SE_REVISO
        assert datos["resumen"]["evidencia"]["revisada"] is False
        assert datos["envios_sin_evidencia"] == []

    def test_la_entidad_del_envio_sale_del_dgh(self, envios):
        """«POLICIA» y «PONAL» son la misma entidad: el envío lleva la del DGH."""
        tmp, rutas, db = envios
        rutas = rutas + [
            f"{NOV}/PONAL/ANA/ENV-237940-OK/HUS920008/FEV_900006037_HUS920008.pdf",
        ]
        db.add(
            RadicacionCuentaRecord(
                factura="HUS0000920008",
                envio="237940",
                valor=10_000.0,
                f_factura=datetime(2026, 11, 2),
                f_recibido=datetime(2026, 11, 4),
                entidad="POLICIA NACIONAL - DISAN",
            )
        )
        db.commit()
        datos = _mini(tmp, rutas, db)
        x = next(e for e in datos["envios_sin_evidencia"] if e["envio"] == "ENV-237940-OK")
        assert x["entidad"] == "POLICIA NACIONAL - DISAN" and x["valor"] == 10_000.0

    def test_el_excel_trae_la_evidencia(self, envios):
        tmp, rutas, db = envios
        datos = _mini(tmp, rutas, db)
        ruta = tmp / "informe.xlsx"
        inf.escribir_excel(datos, ruta)
        titulo, enc, cuerpo = _hoja(ruta, "ENVIOS_SIN_EVIDENCIA")
        assert "3 de 5" in titulo
        assert {r[enc.index("Envío")] for r in cuerpo} == {
            "ENV-237900-OK",
            "ENV-237910-OK-C",
            "ENV-237920-OK",
        }
        _t, enc, cuerpo = _hoja(ruta, "ENVIOS_CON_ERROR")
        assert len(cuerpo) == 2
        _t, enc, cuerpo = _hoja(ruta, "RADICADAS")
        fila = next(r for r in cuerpo if r[0] == "HUS920001")
        assert fila[enc.index("Evidencia de que se subió")] == ev.CON_EVIDENCIA
        textos = [
            str(c)
            for r in load_workbook(ruta, read_only=True)["RESUMEN"].iter_rows(values_only=True)
            for c in r
            if c
        ]
        assert any("LA EVIDENCIA DE QUE SE SUBIÓ" in t for t in textos)

    def test_el_mismo_destacado_de_los_22_dias(self, envios):
        """La columna de la evidencia corrió una a la derecha la de los 22 días:
        el rojo de «SÍ» sigue en la suya."""
        tmp, rutas, db = envios
        datos = _mini(tmp, rutas, db)
        ruta = tmp / "informe.xlsx"
        inf.escribir_excel(datos, ruta)
        ws = load_workbook(ruta)["RADICADAS"]
        enc = [c.value for c in ws[2]]
        letra = chr(ord("A") + enc.index("¿Después de 22 días?"))
        rangos = [str(rango.sqref) for rango in ws.conditional_formatting]
        assert any(r.startswith(f"{letra}3:") for r in rangos)

    def test_la_pantalla_solo_trae_cuentas(self, envios):
        tmp, rutas, db = envios
        p = inf.para_la_pantalla(_mini(tmp, rutas, db))["evidencia"]
        assert p["revisada"] is True and p["envios_con_ok"] == 5
        assert p["sin_evidencia"] == 1 and p["por_aclarar"] == 1 and p["solo_error"] == 1
        nombres = {e["nombre"] for e in p["por_quien"]}
        assert nombres == {"KARIN", "LAURA"}
        # Ni rutas ni facturas en la pantalla: van en el Excel.
        texto = str(p)
        assert "HUS92" not in texto and "SOPORTES RADICACION" not in texto

    def test_el_servidor_de_siempre(self, servidor, db):
        """ENV-231356-OK-C-DGH trae el «231356.pdf» con el número del envío: por
        aclarar hasta que Yesid diga qué es."""
        datos = _informe(servidor, db)
        assert _fila(datos, "HUS900001")["evidencia"] == ev.POR_ACLARAR
        assert _fila(datos, "HUS900004")["evidencia"] == ev.SIN_EVIDENCIA
