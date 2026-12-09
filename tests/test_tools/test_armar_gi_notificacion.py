"""Pruebas del bot que pone el GI a las glosas ya subidas y arma su paquete.

28-09-2026. El auditor pidió, con los números escritos: «GI-33-5531-2026 PARA
DISPENSARIO Y GI-33-5532-2026 PARA COOSALUD», sólo en sus filas con el GI
vacío, con la fecha y el medio de notificación sacados de lo ya subido, y la
carpeta de cada GI con SOPORTES y el PDF. La primera entrega le cambió los
números por otros «recuperados» de las carpetas viejas (5486, 5434) y dejó el
5531 sin usar. Lo que se cuida acá, antes que nada: el GI que da el auditor
se pone tal cual, aunque el pantallazo viva en la carpeta de otro GI.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import armar_gi_notificacion as bot  # noqa: E402

pytest.importorskip("PIL", reason="hace falta Pillow para fabricar los PNG de prueba")

GI_DISP = "GI-33-5531-2026"
GI_COO = "GI-33-5532-2026"
COO = "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. SUBSIDIADO"
DISP = "U220311 - DIRECCION DE SANIDAD EJERCITO NACIONAL"
VALOR_17_CIFRAS = 13166821.620000001

# Los encabezados como vienen en el consolidado real: con espacios de sobra y
# con tilde en OBJECIÓN.
ENCABEZADOS = [
    "RESPONSABLE",
    "FECHA DE RADICACION",
    "FECHA NOTIFICACION OBJECIÓN",
    "EMPRESA",
    "NUMERO DE FACTURA",
    "CONSECUTIVO DGH",
    "VALOR ",
    "CONSECUTIVO GI",
    "FECHA NOTIFICACION ENTIDAD ",
    "MEDIO DE NOTIFICACION ",
    "ESTADO",
]
C_GI, C_FNO, C_MED = 8, 9, 10


def d(dia: int, mes: int = 9) -> datetime:
    return datetime(2026, mes, dia)


# (clave, responsable, empresa, factura, radicacion, glosa, gi, fecha, medio)
FILAS = [
    ("simple", "YESID PEREZ", COO, "HUS0000531113", d(4, 8), d(7), None, None, None),
    ("dos_fechas", "YESID PEREZ", COO, "HUS0000534420", d(4, 8), d(7), None, None, None),
    ("antes_glosa", "YESID PEREZ", COO, "HUS0000547282", d(1), d(16), None, None, None),
    ("solo_debug", "YESID PEREZ", COO, "HUS0000534805", d(4, 8), d(7), None, None, None),
    ("disp_otro_gi", "YESID PEREZ", DISP, "HUS0000549217", d(10, 8), d(8), None, None, None),
    ("disp_viejo", "YESID PEREZ", DISP, "HUS0000549078", d(10, 8), d(8), None, None, None),
    ("disp_extra", "YESID PEREZ", DISP, "HUS0000548922", d(10, 8), d(8), None, None, None),
    ("na", "YESID PEREZ", DISP, "HUS0000541223", d(1, 8), d(8), "#N/A", None, None),
    ("con_gi", "YESID PEREZ", COO, "HUS0000500001", d(4, 8), d(7), "GI-33-5434-2026", None, None),
    ("otra_persona", "ZULAY GONZALEZ", COO, "HUS0000500002", d(4, 8), d(7), None, None, None),
    ("otra_eps", "YESID PEREZ", "FAMISANAR", "HUS0000500003", d(4, 8), d(7), None, None, None),
    (
        "ya_notificada",
        "YESID PEREZ",
        COO,
        "HUS0000500004",
        d(4, 8),
        d(7),
        None,
        d(30),
        "CORREO",
    ),
    ("manual", "YESID PEREZ", COO, "HUS0000500005", d(4, 8), d(7), None, None, None),
]
FILA = {f[0]: i + 2 for i, f in enumerate(FILAS)}


def _png(ruta: Path, fecha: datetime | None = None) -> Path:
    from PIL import Image

    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (300, 200), (240, 240, 250)).save(ruta)
    if fecha is not None:
        ts = fecha.replace(hour=10).timestamp()
        os.utime(ruta, (ts, ts))
    return ruta


def _md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def _paginas(pdf: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))


@pytest.fixture
def caso(tmp_path, monkeypatch):
    """Un consolidado chico y el disco del auditor con sus pantallazos."""
    monkeypatch.setattr(bot, "EVIDENCIAS_ROBOT", [])
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(ENCABEZADOS)
    for clave, resp, emp, fac, rad, glo, gi, fno, med in FILAS:
        valor = VALOR_17_CIFRAS if clave == "simple" else 35136
        ws.append([resp, rad, glo, emp, fac, 190000 + len(ws["A"]), valor, gi, fno, med, "OK DGH"])
    ws.cell(FILA["ya_notificada"], C_FNO).number_format = "mm-dd-yy"
    rat = wb.create_sheet("RATIFICADA")
    rat.append(["NUMERO DE FACTURA", "VALOR"])
    rat.append(["HUS0000531113", 1234.5])
    excel = tmp_path / "Descargas" / "09_SEPTIEMBRE.xlsx"
    excel.parent.mkdir()
    with bot.numeros_exactos():  # que el original traiga las 17 cifras, como lo guarda Excel
        wb.save(excel)

    docs = tmp_path / "Documents"
    ev07 = docs / "COOSALUD 07-09-2026" / "PORTAL COOSALUD 0709 doble clic"
    _png(ev07 / "EVIDENCIA" / "HUS531113_cierre.png", d(7))
    _png(docs / "COOSALUD AGOSTO" / "EVIDENCIA" / "HUS534420_cierre.png", d(20, 8))
    _png(docs / "COOSALUD 07-09-2026" / "SOPORTES" / "EVIDENCIA" / "HUS534420_cierre.png", d(11))
    _png(docs / "COOSALUD 15-09-2026" / "EVIDENCIAS VCO" / "HUS547282_cierre.png", d(15))
    _png(ev07 / "debug_screenshots" / "HUS534805_cierre.png", d(7))
    _png(ev07 / "EVIDENCIA" / "HUS0000500002_cierre.png", d(7))
    _png(ev07 / "EVIDENCIA" / "HUS500004_cierre.png", d(7))
    _png(docs / GI_COO / "SOPORTES" / "HUS500005_cierre.png", d(8))
    # El pantallazo del Dispensario vive en la carpeta de OTRO GI: el bot no
    # puede sacar de ahí el número; el GI es el que da el auditor.
    _png(docs / "GI-33-5486-2026" / "HUS549217_20260917_110000.png")
    _png(docs / "GI-33-5486-2026" / "HUS549078_20260101_000000.png")
    extra = tmp_path / "evidencias_glosa"
    _png(extra / "HUS548922_20260917_111000_sin_dialogo.png")
    (docs / GI_COO / f"{GI_COO}.pdf").write_bytes(b"%PDF-1.4 el viejo, incompleto")

    args = [
        "--excel",
        str(excel),
        "--gi-dispensario",
        GI_DISP,
        "--gi-coosalud",
        GI_COO,
        "--raiz",
        str(docs),
        "--buscar-tambien",
        str(extra),
    ]
    return excel, docs, args


def _correr(caso):
    excel, docs, args = caso
    antes = _md5(excel)
    assert bot.main(args) == 0
    assert _md5(excel) == antes, "el Excel original no se toca"
    salida = excel.with_name("09_SEPTIEMBRE_GI.xlsx")
    return openpyxl.load_workbook(salida)["INICIAL"], salida, docs


class TestElGiEsElDelAuditor:
    def test_cada_fila_vacia_lleva_el_gi_de_su_entidad(self, caso):
        ws, _, _ = _correr(caso)
        for clave in ("simple", "dos_fechas", "antes_glosa", "solo_debug", "manual"):
            assert ws.cell(FILA[clave], C_GI).value == GI_COO, clave
        for clave in ("disp_otro_gi", "disp_viejo", "disp_extra"):
            assert ws.cell(FILA[clave], C_GI).value == GI_DISP, clave

    def test_el_gi_no_sale_de_la_carpeta_donde_esta_el_pantallazo(self, caso):
        ws, _, _ = _correr(caso)
        assert ws.cell(FILA["disp_otro_gi"], C_GI).value == GI_DISP
        assert ws.cell(FILA["disp_otro_gi"], C_FNO).value == d(17)

    def test_no_toca_lo_que_no_es_suyo(self, caso):
        ws, _, _ = _correr(caso)
        assert ws.cell(FILA["na"], C_GI).value == "#N/A"
        assert ws.cell(FILA["con_gi"], C_GI).value == "GI-33-5434-2026"
        for clave in ("otra_persona", "otra_eps"):
            fila = FILA[clave]
            assert ws.cell(fila, C_GI).value is None, clave
            assert ws.cell(fila, C_FNO).value is None, clave
            assert ws.cell(fila, C_MED).value is None, clave


class TestLaFechaSaleDeLaEvidencia:
    def test_con_pantallazo_pone_su_fecha_y_plataforma(self, caso):
        ws, _, _ = _correr(caso)
        assert ws.cell(FILA["simple"], C_FNO).value == d(7)
        assert ws.cell(FILA["simple"], C_MED).value == "PLATAFORMA"
        assert ws.cell(FILA["disp_extra"], C_FNO).value == d(17)

    def test_sin_pantallazo_no_se_inventa_fecha(self, caso):
        ws, _, _ = _correr(caso)
        for clave in ("solo_debug", "disp_viejo"):
            assert ws.cell(FILA[clave], C_FNO).value is None, clave
            assert ws.cell(FILA[clave], C_MED).value is None, clave

    def test_un_pantallazo_de_otra_ronda_no_gana(self, caso):
        ws, _, _ = _correr(caso)
        assert ws.cell(FILA["dos_fechas"], C_FNO).value == d(11), (
            "el del 20-08 es anterior a la glosa del 07-09: no es la respuesta a esta glosa"
        )

    def test_el_de_antes_de_la_glosa_se_toma_pero_queda_para_revisar(self, caso):
        ws, salida, _ = _correr(caso)
        assert ws.cell(FILA["antes_glosa"], C_FNO).value == d(15)
        control = openpyxl.load_workbook(salida.with_name("09_SEPTIEMBRE_GI_CONTROL.xlsx"))
        hoja = control[GI_COO]
        fila = next(r for r in hoja.iter_rows(values_only=True) if r[1] == "HUS0000547282")
        assert "REVISAR" in fila[8]

    def test_no_sobrescribe_lo_que_el_auditor_ya_lleno(self, caso):
        ws, salida, _ = _correr(caso)
        assert ws.cell(FILA["ya_notificada"], C_GI).value == GI_COO
        assert ws.cell(FILA["ya_notificada"], C_FNO).value == d(30)
        assert ws.cell(FILA["ya_notificada"], C_MED).value == "CORREO"
        control = openpyxl.load_workbook(salida.with_name("09_SEPTIEMBRE_GI_CONTROL.xlsx"))
        fila = next(
            r for r in control[GI_COO].iter_rows(values_only=True) if r[1] == "HUS0000500004"
        )
        assert "YA TENIA" in fila[8]

    def test_lo_puesto_a_mano_en_soportes_cuenta(self, caso):
        ws, _, _ = _correr(caso)
        assert ws.cell(FILA["manual"], C_FNO).value == d(8)


class TestElPaquete:
    def test_la_carpeta_lleva_soportes_y_el_pdf_con_el_nombre_del_gi(self, caso):
        _, _, docs = _correr(caso)
        for gi, n in ((GI_DISP, 2), (GI_COO, 5)):
            carpeta = docs / gi
            assert {p.name for p in carpeta.iterdir()} == {"SOPORTES", f"{gi}.pdf"}
            assert len(list((carpeta / "SOPORTES").iterdir())) == n, gi
            assert _paginas(carpeta / f"{gi}.pdf") == n + 1, "los pantallazos + la caratula"

    def test_el_pdf_viejo_se_reemplaza(self, caso):
        _, _, docs = _correr(caso)
        assert b"el viejo" not in (docs / GI_COO / f"{GI_COO}.pdf").read_bytes()

    def test_el_control_pone_primero_lo_que_falta(self, caso):
        _, salida, _ = _correr(caso)
        control = openpyxl.load_workbook(salida.with_name("09_SEPTIEMBRE_GI_CONTROL.xlsx"))
        assert control.sheetnames == [GI_DISP, GI_COO]
        estados = [r[5] for r in control[GI_DISP].iter_rows(min_row=2, values_only=True)]
        assert estados == ["SIN EVIDENCIA", "CON EVIDENCIA", "CON EVIDENCIA"]

    def test_correr_dos_veces_da_lo_mismo(self, caso):
        excel, docs, args = caso
        assert bot.main(args) == 0
        assert bot.main(args) == 0
        assert len(list((docs / GI_COO / "SOPORTES").iterdir())) == 5


class TestElNombreCortoEnSoportes:
    """P-242 (Yesid, 23-11-2026, con el GI-33-5738-2026; para todos los GI desde el
    09-12, G-73): «necesito de estas quitarles el numero al final que solo quede el
    prefijo y numero de factura». HUS570247.png, no HUS570247_20261123_102904.png."""

    def test_los_pantallazos_van_con_el_prefijo_y_el_numero(self, caso):
        _, _, docs = _correr(caso)
        assert {p.name for p in (docs / GI_DISP / "SOPORTES").iterdir()} == {
            "HUS549217.png",
            "HUS548922.png",
        }
        assert {p.name for p in (docs / GI_COO / "SOPORTES").iterdir()} == {
            "HUS531113.png",
            "HUS534420.png",
            "HUS547282.png",
            "HUS500004.png",
            "HUS500005.png",
        }

    def test_el_puesto_a_mano_en_soportes_cambia_de_nombre_y_no_se_duplica(self, caso):
        _, salida, docs = _correr(caso)
        soportes = docs / GI_COO / "SOPORTES"
        assert not (soportes / "HUS500005_cierre.png").exists()
        assert (soportes / "HUS500005.png").is_file()
        control = openpyxl.load_workbook(salida.with_name("09_SEPTIEMBRE_GI_CONTROL.xlsx"))
        fila = next(
            r for r in control[GI_COO].iter_rows(values_only=True) if r[1] == "HUS0000500005"
        )
        assert fila[9] == str(soportes / "HUS500005.png"), "el control dice dónde quedó"

    def test_el_original_del_robot_no_se_toca(self, caso):
        _, _, docs = _correr(caso)
        assert (docs / "GI-33-5486-2026" / "HUS549217_20260917_110000.png").is_file()

    def test_otra_vez_sigue_hallando_el_pantallazo_que_solo_estaba_en_soportes(self, caso):
        excel, docs, args = caso
        assert bot.main(args) == 0
        assert bot.main(args) == 0
        ws = openpyxl.load_workbook(excel.with_name("09_SEPTIEMBRE_GI.xlsx"))["INICIAL"]
        assert ws.cell(FILA["manual"], C_FNO).value == d(8)
        assert _paginas(docs / GI_COO / f"{GI_COO}.pdf") == 5 + 1

    def test_dos_pantallazos_distintos_de_la_misma_factura_no_se_pisan(self, tmp_path, monkeypatch):
        monkeypatch.setattr(bot, "EVIDENCIAS_ROBOT", [])
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "INICIAL"
        ws.append(ENCABEZADOS)
        for glosa in (d(7), d(20)):  # dos glosas de la misma factura, dos respuestas
            ws.append(["YESID", d(1), glosa, COO, "HUS0000531113", 1, 10, None, None, None, ""])
        excel = tmp_path / "09_SEPTIEMBRE.xlsx"
        wb.save(excel)
        docs = tmp_path / "Documents"
        _png(docs / "A" / "HUS531113_cierre.png", d(8))
        _png(docs / "B" / "HUS531113_cierre (1).png", d(21))
        assert bot.main(["--excel", str(excel), "--gi-coosalud", GI_COO, "--raiz", str(docs)]) == 0
        nombres = {p.name for p in (docs / GI_COO / "SOPORTES").iterdir()}
        assert nombres == {"HUS531113.png", "HUS531113 (2).png"}


class TestNoPisaElPaqueteDeOtraEntidad:
    """P-11 (G-73, «Sí, se arregla»): el 07-10, con el GI-33-5531-2026 para las de
    COOSALUD, el bot casi reemplaza el GI-33-5531-2026.pdf del Dispensario."""

    def _paquete_del_dispensario(self, docs: Path) -> tuple[Path, str]:
        carpeta = docs / GI_COO
        for viejo in carpeta.rglob("*"):
            if viejo.is_file():
                viejo.unlink()
        _png(carpeta / "SOPORTES" / "HUS551596_20261001_090000.png")
        pdf = carpeta / f"{GI_COO}.pdf"
        pdf.write_bytes(b"%PDF-1.4 el del Dispensario")
        return pdf, _md5(pdf)

    def test_no_se_arma_y_no_se_cambia_nada(self, caso, capsys):
        excel, docs, args = caso
        pdf, antes = self._paquete_del_dispensario(docs)
        assert bot.main(args) == 2
        assert _md5(pdf) == antes
        assert {p.name for p in (docs / GI_COO / "SOPORTES").iterdir()} == {
            "HUS551596_20261001_090000.png"
        }
        assert not (docs / GI_DISP).exists(), "tampoco arma el otro GI a medias"
        assert not excel.with_name("09_SEPTIEMBRE_GI.xlsx").exists()
        salida = capsys.readouterr().out
        assert f"NO SE ARMA {GI_COO} (COOSALUD)" in salida
        assert "del Dispensario" in salida and "HUS551596" in salida
        assert "--buscar-tambien" in salida
        assert "No se creo ni se cambio nada." in salida

    def test_con_otra_raiz_se_arma_aparte_y_el_del_dispensario_queda(self, caso):
        excel, docs, args = caso
        pdf, antes = self._paquete_del_dispensario(docs)
        otra = docs / "GI COOSALUD 07-10-2026"
        i = args.index("--raiz")
        nuevos = args[:i] + ["--raiz", str(otra), "--buscar-tambien", str(docs)] + args[i + 2 :]
        nuevos = [a for a in nuevos]
        j = nuevos.index("--gi-dispensario")
        del nuevos[j : j + 2]
        assert bot.main(nuevos) == 0
        assert _md5(pdf) == antes
        assert (otra / GI_COO / f"{GI_COO}.pdf").is_file()
        assert (otra / GI_COO / "SOPORTES" / "HUS531113.png").is_file()

    def test_un_pdf_del_gi_sin_pantallazos_no_se_sabe_de_quien_es(self, caso, capsys):
        excel, docs, args = caso
        (docs / GI_COO / "SOPORTES" / "HUS500005_cierre.png").unlink()
        assert bot.main(args) == 2
        assert b"el viejo" in (docs / GI_COO / f"{GI_COO}.pdf").read_bytes()
        assert "no se sabe de quién es" in capsys.readouterr().out

    def test_el_mismo_gi_para_las_dos_entidades_no_corre(self, caso):
        excel, docs, args = caso
        i = args.index("--gi-coosalud")
        args = args[: i + 1] + [GI_DISP] + args[i + 2 :]
        with pytest.raises(SystemExit) as e:
            bot.main(args)
        assert e.value.code == 2
        assert not (docs / GI_DISP).exists()


class TestLaRedSeLeeLarga:
    """P-12 (G-73): escrita \\\\Prime\\..., la ruta de un pantallazo dentro de SOPORTES
    de un GI de octubre llega a 261 letras; Windows no pasa de 259 y el bot no lo ve."""

    def test_la_red_va_con_su_forma_larga(self):
        assert str(bot.forma_larga("\\\\Prime\\x\\GI", es_windows=True)) == (
            "\\\\?\\UNC\\Prime\\x\\GI"
        )

    def test_la_z_y_lo_que_ya_es_largo_quedan_igual(self):
        for ruta in ("Z:\\SERVIDOR GLOSAS", "\\\\?\\UNC\\Prime\\x", "D:\\USUARIO CARTERA"):
            assert str(bot.forma_larga(ruta, es_windows=True)) == ruta

    def test_fuera_de_windows_no_cambia(self):
        assert str(bot.forma_larga("\\\\Prime\\x", es_windows=False)) == "\\\\Prime\\x"

    def test_dice_lo_mismo_que_el_motor_para_la_red(self):
        from app.services.respuestas_glosa_enviadas import ruta_larga

        for ruta in ("\\\\Prime\\servidor_cartera_glosas\\A B", "\\\\?\\UNC\\Prime\\y"):
            assert str(bot.forma_larga(ruta, es_windows=True)) == ruta_larga(ruta, es_windows=True)


class TestNoSeCambiaNiUnDigito:
    def test_los_valores_quedan_con_todas_sus_cifras(self, caso):
        _, salida, _ = _correr(caso)
        with zipfile.ZipFile(salida) as z:
            xml = z.read("xl/worksheets/sheet1.xml").decode()
        assert f"<v>{VALOR_17_CIFRAS!r}</v>" in xml

    def test_las_otras_hojas_quedan_igual(self, caso):
        _, salida, _ = _correr(caso)
        rat = openpyxl.load_workbook(salida)["RATIFICADA"]
        assert [list(r) for r in rat.iter_rows(values_only=True)] == [
            ["NUMERO DE FACTURA", "VALOR"],
            ["HUS0000531113", 1234.5],
        ]


class TestCasosBorde:
    def test_sin_filas_vacias_no_crea_nada(self, caso):
        excel, docs, args = caso
        wb = openpyxl.load_workbook(excel)
        for fila in wb["INICIAL"].iter_rows(min_row=2):
            fila[C_GI - 1].value = fila[C_GI - 1].value or "GI-33-0000-2026"
        wb.save(excel)
        assert bot.main(args) == 0
        assert not (docs / GI_DISP).exists()
        assert not excel.with_name("09_SEPTIEMBRE_GI.xlsx").exists()

    def test_hoja_sin_la_columna_del_gi_se_niega(self, caso):
        excel, _, args = caso
        wb = openpyxl.load_workbook(excel)
        wb["INICIAL"].cell(1, C_GI).value = "OTRA COSA"
        wb.save(excel)
        with pytest.raises(SystemExit):
            bot.main(args)

    def test_sin_gi_se_niega(self, caso):
        excel, docs, _ = caso
        with pytest.raises(SystemExit):
            bot.main(["--excel", str(excel), "--raiz", str(docs)])

    def test_excel_abierto_avisa_en_vez_de_reventar(self, caso, monkeypatch, capsys):
        def abierto(self, ruta):
            raise PermissionError(ruta)

        monkeypatch.setattr(openpyxl.Workbook, "save", abierto)
        excel, _, args = caso
        assert bot.main(args) == 1
        assert "abierto en Excel" in capsys.readouterr().out


class TestQueExcelToma:
    """28-09, primera corrida en el PC: sin --excel el bot tomo el
    09_SEPTIEMBRE mas reciente de Descargas, que era otro archivo
    (09_SEPTIEMBRE_COMPLETO.xlsx). No cambio nada, pero tampoco hizo el
    trabajo. Con varios candidatos, ahora pregunta."""

    def _sin_excel(self, caso):
        excel, docs, args = caso
        i = args.index("--excel")
        return excel, docs, args[:i] + args[i + 2 :]

    def test_con_varios_candidatos_no_escoge(self, caso, monkeypatch, capsys):
        excel, docs, args = self._sin_excel(caso)
        otro = excel.with_name("09_SEPTIEMBRE_COMPLETO.xlsx")
        otro.write_bytes(excel.read_bytes())
        monkeypatch.setattr(bot, "sitios_excel", lambda: [excel.parent])
        assert bot.main(args) == 2
        salida = capsys.readouterr().out
        assert "09_SEPTIEMBRE.xlsx" in salida and "09_SEPTIEMBRE_COMPLETO.xlsx" in salida
        assert not (docs / GI_DISP).exists()
        assert not excel.with_name("09_SEPTIEMBRE_GI.xlsx").exists()

    def test_con_uno_solo_lo_usa_y_no_cuenta_las_salidas(self, caso, monkeypatch):
        excel, docs, args = self._sin_excel(caso)
        monkeypatch.setattr(bot, "sitios_excel", lambda: [excel.parent])
        assert bot.main(args) == 0
        assert excel.with_name("09_SEPTIEMBRE_GI.xlsx").exists()
        # Segunda corrida: _GI y _GI_CONTROL no cuentan como candidatos.
        assert bot.main(args) == 0

    def test_reconoce_el_nombre_con_espacio(self, caso, monkeypatch, capsys):
        """El archivo real se llamaba «09 SEPTIEMBRE.xlsx», con espacio: el bot
        solo buscaba «09_SEPTIEMBRE» y ni lo veia."""
        excel, docs, args = self._sin_excel(caso)
        real = excel.rename(excel.with_name("09 SEPTIEMBRE.xlsx"))
        real.with_name("09_SEPTIEMBRE_COMPLETO.xlsx").write_bytes(real.read_bytes())
        monkeypatch.setattr(bot, "sitios_excel", lambda: [real.parent])
        assert bot.main(args) == 2
        salida = capsys.readouterr().out
        assert "09 SEPTIEMBRE.xlsx" in salida and "09_SEPTIEMBRE_COMPLETO.xlsx" in salida


# ── Desde el motor: --proceso (03-12-2026, CO-31 y CO-32, Parte 5) ──────────

GI_PAQ = "GI-33-5701-2026"


def _excel_del_motor() -> bytes:
    """El Excel de entrada como lo arma el motor para un paquete (excel_del_gi)."""
    import io

    from app.services.paquete_coosalud import COLS_GI, RESPONSABLE_GI

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(COLS_GI)
    for fac, valor, cod in (("HUS0000560001", 1500, "RE9502"), ("HUS0000560002", 700, "RE9901")):
        fila = dict.fromkeys(COLS_GI)
        fila.update(
            {
                "RESPONSABLE": RESPONSABLE_GI,
                "EMPRESA": "COOSALUD EPS",
                "NUMERO DE FACTURA": fac,
                "FECHA DE RADICACION": d(20, 10),
                "FECHA NOTIFICACION OBJECION": d(18, 11),
                "VALOR": valor,
                "CODIGO RESPUESTA": cod,
                "GLOSAS": 1,
                "LISTA VCO": "LISTA 1",
            }
        )
        ws.append([fila[c] for c in COLS_GI])
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _motor_de_mentiras(recibido: dict, *, codigo_post: int = 200):
    import http.server
    import threading

    excel = _excel_del_motor()

    class Motor(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencio
            pass

        def do_GET(self):
            recibido["ruta_get"] = self.path
            recibido["llave_get"] = self.headers.get("X-Agente-Token")
            self.send_response(200)
            self.send_header("Content-Length", str(len(excel)))
            self.end_headers()
            self.wfile.write(excel)

        def do_POST(self):
            recibido["ruta_post"] = self.path
            recibido["llave_post"] = self.headers.get("X-Agente-Token")
            recibido["tipo"] = self.headers.get("Content-Type", "")
            n = int(self.headers.get("Content-Length", "0"))
            recibido["cuerpo"] = self.rfile.read(n)
            self.send_response(codigo_post)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Motor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor


def _con_motor(monkeypatch, tmp_path, servidor):
    monkeypatch.setenv("MOTOR_URL", f"http://127.0.0.1:{servidor.server_port}")
    monkeypatch.setenv("AGENTE_LOTES_TOKEN", "llave")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LOCAL"))


def _campo(cuerpo: bytes, nombre: str) -> str:
    m = re.search(rb'name="' + nombre.encode() + rb'"\r\n\r\n(.*?)\r\n--', cuerpo, re.S)
    assert m, f"no vino el campo {nombre}"
    return m.group(1).decode("utf-8")


def test_con_proceso_baja_el_excel_del_motor_arma_la_carpeta_y_le_avisa(tmp_path, monkeypatch):
    """«Armar la carpeta del GI en el PC» del paquete: el robot baja el Excel que armó
    el motor, pone el GI tal cual (G-19), arma la carpeta como siempre y le sube al
    motor el control, para que la página diga qué factura quedó sin pantallazo."""
    raiz = tmp_path / "PC"
    # Pantallazo de cierre de la HUS560001, después de la glosa; la HUS560002 no tiene.
    _png(raiz / "EVIDENCIA" / "HUS0000560001_cierre.png", d(5, 12))
    recibido: dict = {}
    servidor = _motor_de_mentiras(recibido)
    try:
        _con_motor(monkeypatch, tmp_path, servidor)
        codigo = bot.main(["--proceso", "7", "--gi-coosalud", GI_PAQ, "--raiz", str(raiz)])
    finally:
        servidor.shutdown()
    assert codigo == 0
    assert recibido["ruta_get"] == "/entrada-unica/agente/procesos/7/excel-gi"
    assert recibido["ruta_post"] == "/entrada-unica/agente/procesos/7/gi"
    assert recibido["llave_get"] == recibido["llave_post"] == "llave"
    assert recibido["tipo"].startswith("multipart/form-data; boundary=")
    # En el PC queda lo de siempre: la carpeta del GI, con el soporte y el PDF.
    carpeta = raiz / GI_PAQ
    # P-242: en SOPORTES va con el prefijo y el número de la factura, nada más.
    assert (carpeta / "SOPORTES" / "HUS560001.png").is_file()
    assert (carpeta / f"{GI_PAQ}.pdf").is_file()
    local = tmp_path / "LOCAL" / "MotorGlosas" / "paquetes" / "proceso 7"
    con_gi = local / "FACTURAS DEL PROCESO 7_GI.xlsx"
    control = local / "FACTURAS DEL PROCESO 7_GI_CONTROL.xlsx"
    ws = openpyxl.load_workbook(con_gi)["INICIAL"]
    enc = [c.value for c in ws[1]]
    gis = {
        f[enc.index("NUMERO DE FACTURA")]: f[enc.index("CONSECUTIVO GI")]
        for f in ws.iter_rows(min_row=2, values_only=True)
    }
    assert gis == {"HUS0000560001": GI_PAQ, "HUS0000560002": GI_PAQ}
    # Al motor sube el control y el Excel con el GI, y le dice dónde quedó la carpeta.
    cuerpo = recibido["cuerpo"]
    assert control.read_bytes() in cuerpo and con_gi.read_bytes() in cuerpo
    assert _campo(cuerpo, "gi") == GI_PAQ
    assert _campo(cuerpo, "carpeta") == str(carpeta)
    assert _campo(cuerpo, "pdf") == f"{GI_PAQ}.pdf"


def test_con_proceso_si_el_motor_no_recibe_la_carpeta_queda_y_lo_dice(
    tmp_path, monkeypatch, capsys
):
    raiz = tmp_path / "PC"
    _png(raiz / "EVIDENCIA" / "HUS0000560001_cierre.png", d(5, 12))
    servidor = _motor_de_mentiras({}, codigo_post=500)
    try:
        _con_motor(monkeypatch, tmp_path, servidor)
        codigo = bot.main(["--proceso", "7", "--gi-coosalud", GI_PAQ, "--raiz", str(raiz)])
    finally:
        servidor.shutdown()
    assert codigo == 3
    assert (raiz / GI_PAQ / "SOPORTES" / "HUS560001.png").is_file()
    assert "pero no pude avisarle al motor" in capsys.readouterr().out


def test_con_proceso_va_con_el_gi_de_coosalud_y_sin_excel(tmp_path):
    for malo in (
        ["--proceso", "7"],
        ["--proceso", "7", "--gi-coosalud", GI_PAQ, "--excel", str(tmp_path / "x.xlsx")],
        ["--proceso", "7", "--gi-coosalud", GI_PAQ, "--gi-dispensario", GI_DISP],
    ):
        with pytest.raises(SystemExit) as e:
            bot.main(malo)
        assert e.value.code == 2


def test_con_proceso_sin_el_agente_no_hay_motor_y_lo_dice(tmp_path, monkeypatch, capsys):
    for var in ("MOTOR_URL", "MOTOR_GLOSAS_URL", "AGENTE_LOTES_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LOCAL"))
    assert bot.main(["--proceso", "7", "--gi-coosalud", GI_PAQ, "--raiz", str(tmp_path)]) == 2
    assert "Desde la consola, use --excel." in capsys.readouterr().out
    assert not (tmp_path / GI_PAQ).exists()
