"""Los robots y las herramientas de `tools/` dicen lo que se saltan.

POR QUÉ EXISTE (28-11-2026). La guardia de los errores callados (A5, plan del fin de
semana) dejó en `tools/` 87 sitios que podían tocar una radicación, el estado de algo
o un valor de plata, y que se tragaban el error sin decir nada. A 67 se les escribió
su razón (`# adorno:`): probar la codificación siguiente, cerrar el navegador. Los de
este archivo daban un resultado malo sin avisar, y ahora avisan:

- el total de la factura en el robot de radicación salía más bajo;
- la clasificación de COOSALUD daba la factura «sin RIPS» o «no aparece en el share»
  cuando el archivo estaba pero no se dejaba leer, y la carpeta del cargue quedaba sin
  su RIPS;
- SIIFA: un renglón sin id podía responderse dos veces, o no verificarse, o no salir en
  el informe;
- la guardia de nombres del 14-09 (sanear veredictos) dejaba de correr;
- el bot de estados del ADRES seguía desde un avance viejo;
- un ZIP de COOSALUD dejaba una base DGH vieja con la fecha de hoy;
- la verificación del Dispensario no cruzaba un RIPS que estaba;
- el buscador de GI decía «no figura» sin haber mirado todo;
- la auditoría de devoluciones perdía lo ya leído;
- la auditoría documental decía «no se encontró» la lista que sí estaba;
- la revisión del catálogo de tarifas decía «no está» de cada código.

Cada prueba arma el caso con datos inventados (nada de pacientes) y mira el aviso.
Con el código de antes, todas fallaban: no había aviso.
"""

from __future__ import annotations

import csv
import gzip
import importlib
import json
import logging
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TOOLS = RAIZ / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "auditoria_documental"))

import buscar_gi_facturas as bg  # noqa: E402
import clasificar_regimen_coosalud as cr  # noqa: E402
import generar_tarifas_propias_hus_json as gen  # noqa: E402
import motor_verificacion_dispensario as mv  # noqa: E402
import radicar_facturacion as rad  # noqa: E402
import relacionar as rl  # noqa: E402
import responder_glosas_siifa as siifa  # noqa: E402
import siifa_informe_del_cargue as inf  # noqa: E402
import siifa_verificar_cargue as ver  # noqa: E402

ROTO = "{esto no es un json"


def _modulo(nombre: str):
    return importlib.import_module(nombre)


# ── Plata: el total de la factura ───────────────────────────────────────────


def test_el_total_del_rips_avisa_el_valor_que_no_es_numero(monkeypatch, caplog):
    monkeypatch.setattr(rad, "_ADRES_OK", False)
    data = {
        "numFactura": "HUS0000000001",
        "usuarios": [{"servicios": {"consultas": [{"vrServicio": 100}, {"vrServicio": "x"}]}}],
    }
    with caplog.at_level(logging.WARNING):
        assert rad._valor_total(data) == 100.0
    assert "[VALOR]" in caplog.text and "HUS0000000001" in caplog.text and "'x'" in caplog.text


def test_el_total_sin_valores_raros_no_avisa(caplog):
    with caplog.at_level(logging.WARNING):
        assert rad._sumar_valores([100, "50", None, 0], "HUS1") == 150.0
    assert "[VALOR]" not in caplog.text


# ── COOSALUD: régimen y carpeta del cargue ──────────────────────────────────


def test_el_rips_que_no_se_deja_leer_queda_en_observaciones(tmp_path):
    (tmp_path / "HUS0000000001.json").write_text(ROTO, encoding="utf-8")
    datos = cr.leer_rips_carpeta(tmp_path)
    assert any("no se pudo leer HUS0000000001.json" in o for o in datos.obs), datos.obs


def test_la_carpeta_del_cargue_dice_el_rips_que_no_copio(tmp_path):
    fe = tmp_path / "fe"
    fe.mkdir()
    (fe / "HUS0000000001.json").write_text(ROTO, encoding="utf-8")
    copiados, obs = cr.armar_radicacion("HUS0000000001", fe, [], tmp_path / "lote")
    assert copiados == 0
    assert any("NO se pudo leer HUS0000000001.json (no se copió)" in o for o in obs), obs


def test_la_carpeta_del_share_que_no_se_deja_leer_avisa(tmp_path, monkeypatch, caplog):
    cont = tmp_path / "202611" / "FACTURAS_SALUD"
    (cont / "HUS0000000001").mkdir(parents=True)
    original = Path.iterdir

    def iterdir(self):
        if self.name == "FACTURAS_SALUD":
            raise PermissionError("sin permiso")
        return original(self)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    with caplog.at_level(logging.WARNING):
        assert cr.indexar_share(tmp_path) == {}
    assert "No pude leer la carpeta" in caplog.text and "FACTURAS_SALUD" in caplog.text


# ── SIIFA ───────────────────────────────────────────────────────────────────


def _csv(ruta: Path, filas: list[dict]) -> Path:
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    return ruta


def test_lo_ya_procesado_sin_id_avisa(tmp_path, caplog):
    ruta = _csv(
        tmp_path / "rep.csv",
        [
            {"estado": "OK", "id_seguimiento_factura_glosa": "17"},
            {"estado": "OK", "id_seguimiento_factura_glosa": ""},
        ],
    )
    with caplog.at_level(logging.WARNING):
        assert siifa.ids_ya_procesados([str(ruta)]) == {17}
    assert "no se sabe cuál glosa es" in caplog.text and "rep.csv" in caplog.text


def test_el_ok_sin_id_avisa_que_no_se_verifica(tmp_path, caplog):
    ruta = _csv(
        tmp_path / "rep.csv",
        [
            {"estado": "OK", "id_seguimiento_factura_glosa": "abc"},
            {"estado": "OK", "id_seguimiento_factura_glosa": "9"},
        ],
    )
    with caplog.at_level(logging.WARNING):
        assert ver.ids_del_reporte(ruta) == {9}
    assert "no se verifica en SIIFA" in caplog.text


def test_el_informe_dice_los_renglones_sin_id(tmp_path, capsys):
    ruta = _csv(
        tmp_path / "rep.csv",
        [
            {"estado": "OK", "id_seguimiento_factura_glosa": "5", "detalle": "", "fecha_hora": ""},
            {
                "estado": "ERROR",
                "id_seguimiento_factura_glosa": "",
                "detalle": "",
                "fecha_hora": "",
            },
        ],
    )
    assert list(inf.leer_reportes([ruta])) == [5]
    assert "1 renglón(es) de rep.csv" in capsys.readouterr().out


# ── La guardia de nombres de sanear_veredictos ──────────────────────────────


def test_la_guardia_de_nombres_dice_lo_que_no_pudo_leer(monkeypatch, capsys):
    san = _modulo("sanear_veredictos")
    monkeypatch.setitem(sys.modules, "app.services.recepcion_service", None)
    monkeypatch.setitem(sys.modules, "app.main", None)
    assert san.nombres_canonicos() == set()
    salida = capsys.readouterr().out
    assert "nombres del importador" in salida and "contratos que siembra el motor" in salida


# ── El bot de estados del ADRES ─────────────────────────────────────────────


def test_el_avance_que_no_se_deja_borrar_avisa(tmp_path, capsys):
    adres = _modulo("estado_reclamaciones_adres")
    carpeta = tmp_path / "avance.json"
    carpeta.mkdir()  # una carpeta no se deja borrar como archivo
    adres.borrar_avance(carpeta)
    assert "--empezar-de-cero" in capsys.readouterr().out
    adres.borrar_avance(tmp_path / "no_existe.json")  # ya no está: no hay nada que decir
    assert capsys.readouterr().out == ""


# ── El ZIP de COOSALUD y la fecha de los archivos ───────────────────────────


def test_el_zip_avisa_si_no_pudo_poner_la_fecha(tmp_path, monkeypatch, caplog):
    sys.path.insert(0, str(TOOLS / "suite_cartera_hus"))
    try:
        org = _modulo("organizar_cargue_masivo_coosalud")
    finally:
        sys.path.remove(str(TOOLS / "suite_cartera_hus"))
    zip_path = tmp_path / "masivo.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr(zipfile.ZipInfo("HUS0000000001.xlsx", (2026, 9, 15, 10, 30, 0)), b"x")

    def utime(*_a, **_k):
        raise PermissionError("sin permiso")

    monkeypatch.setattr(org.os, "utime", utime)
    with caplog.at_level(logging.WARNING):
        org.organizar_zip(zip_path, tmp_path / "salida", "CARGUE")
    assert "no pude ponerle la fecha que trae el ZIP" in caplog.text


# ── La verificación del Dispensario ─────────────────────────────────────────


def test_el_rips_ilegible_queda_en_las_alertas(tmp_path):
    rips = tmp_path / "RIPS.json"
    rips.write_text(ROTO, encoding="utf-8")
    exp = {"factura_corta": "1", "soportes": [{"tipo": "RIPS", "ruta": str(rips)}]}
    assert any("no se dejó leer" in a for a in mv.detectar_contradicciones(exp))


def test_el_rips_sin_ruta_no_da_esa_alerta():
    """Path("") es la carpeta actual, y «existe»: sin ruta no hay archivo que leer."""
    exp = {"factura_corta": "1", "soportes": [{"tipo": "RIPS"}]}
    assert not any("no se dejó leer" in a for a in mv.detectar_contradicciones(exp))


# ── El buscador de GI ───────────────────────────────────────────────────────


def test_el_buscador_de_gi_dice_la_carpeta_que_no_abrio(tmp_path, monkeypatch, capsys):
    cerrada = tmp_path / "GI-33-0001-2026"
    cerrada.mkdir()
    original = bg.os.scandir

    def scandir(ruta):
        if Path(ruta) == cerrada:
            raise PermissionError("sin permiso")
        return original(ruta)

    monkeypatch.setattr(bg.os, "scandir", scandir)
    bg.archivos_a_leer([tmp_path])
    assert f"no pude abrir la carpeta {cerrada}" in capsys.readouterr().out


def test_el_reporte_cortado_lo_dice(tmp_path, capsys):
    ruta = tmp_path / "reporte.csv"
    ruta.write_text("factura,estado\nHUS1,OK\nHUS2," + "x" * 3000 + "\n", encoding="utf-8")
    antes = csv.field_size_limit()
    csv.field_size_limit(1000)
    try:
        estados = bg.estados_del_reporte(ruta)
    finally:
        csv.field_size_limit(antes)
    assert "1" in estados
    assert "se leyó solo hasta un renglón dañado" in capsys.readouterr().out


# ── La auditoría de devoluciones ────────────────────────────────────────────


def test_el_cache_que_no_se_guarda_avisa(tmp_path, capsys):
    spec = importlib.util.spec_from_file_location(
        "auditar_devoluciones_eps_prueba", TOOLS / "auditar_devoluciones_eps.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cache = mod._Cache(tmp_path / "no_existe" / "cache.json")
    cache.datos["X"] = {"texto": "algo"}
    cache.guardar()
    assert "[CACHE] No pude guardar" in capsys.readouterr().out


# ── La auditoría documental ─────────────────────────────────────────────────


def test_la_lista_que_no_se_deja_leer_no_se_vuelve_no_se_encontro(tmp_path):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE archivos (origen INTEGER, ruta_relativa TEXT, extension TEXT)")
    con.execute("INSERT INTO archivos VALUES (1, 'falta/facturas.csv', 'csv')")
    respuesta = rl.buscar_lista_de_facturas(con, {1: tmp_path}, None)
    assert isinstance(respuesta, str)
    assert "no se encontró" in respuesta
    assert "1 CSV no se dejaron leer" in respuesta and "falta/facturas.csv" in respuesta


# ── La revisión del catálogo de tarifas propias ─────────────────────────────


def test_el_catalogo_ilegible_no_dice_no_esta(tmp_path, monkeypatch, capsys):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TARIFAS PROPIAS"
    ws.append(["CUPS", "DESCRIPCION", "CODIGO IPS", "FACTOR", "TARIFA 2026"])
    ws.append(["890302", "CONSULTA", "890302H", 1, 254500])
    excel = tmp_path / "TARIFAS.xlsx"
    wb.save(excel)
    roto = tmp_path / "cat.json.gz"
    with gzip.open(roto, "wt", encoding="utf-8") as f:
        f.write(ROTO)
    monkeypatch.setattr(gen, "_OUT", str(roto))
    rev = gen.revisar(str(excel), ["890302"])
    assert rev["catalogo_ilegible"].startswith("JSONDecodeError")
    gen._imprimir_revision(rev)
    salida = capsys.readouterr().out
    assert "HOY en el catálogo: no se pudo leer" in salida
    assert "HOY en el catálogo: no está" not in salida


def test_el_catalogo_bueno_sigue_igual(tmp_path, monkeypatch):
    bueno = tmp_path / "cat.json.gz"
    with gzip.open(bueno, "wt", encoding="utf-8") as f:
        json.dump({"tarifas": {}}, f)
    monkeypatch.setattr(gen, "_OUT", str(bueno))
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TARIFAS PROPIAS"
    ws.append(["CUPS", "DESCRIPCION", "CODIGO IPS", "FACTOR", "TARIFA 2026"])
    ws.append(["890302", "CONSULTA", "890302H", 1, 254500])
    excel = tmp_path / "TARIFAS.xlsx"
    wb.save(excel)
    assert gen.revisar(str(excel), ["890302"])["catalogo_ilegible"] == ""


@pytest.mark.parametrize(
    "archivo",
    [
        "tools/radicar_facturacion.py",
        "tools/clasificar_regimen_coosalud.py",
        "tools/responder_glosas_siifa.py",
        "tools/siifa_verificar_cargue.py",
        "tools/siifa_informe_del_cargue.py",
        "tools/sanear_veredictos.py",
        "tools/estado_reclamaciones_adres.py",
        "tools/organizar_cargue_masivo_coosalud.py",
        "tools/motor_verificacion_dispensario.py",
        "tools/buscar_gi_facturas.py",
        "tools/auditar_devoluciones_eps.py",
        "tools/auditoria_documental/relacionar.py",
        "tools/generar_tarifas_propias_hus_json.py",
        "tools/cargar_soportes_simed.py",
    ],
)
def test_ninguno_queda_callado_sin_su_razon(archivo):
    """La guardia (A5) deja que la lista baje de a poco; estos archivos ya quedaron
    limpios: ningún error de radicación, estado o plata callado y sin su razón."""
    import ast

    import radiografia_errores as rx

    fuente = (RAIZ / archivo).read_text(encoding="utf-8")
    lector = rx._Lector(archivo, fuente.splitlines())
    lector.visit(ast.parse(fuente))
    sin_razon = [h for h in lector.hallados if not h.razon and h.clase != "adorno"]
    assert sin_razon == [], [(h.linea, h.funcion) for h in sin_razon]
