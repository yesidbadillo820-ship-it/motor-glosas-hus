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

import argparse
import csv
import gzip
import importlib
import json
import logging
import os
import re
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


def _auditar_devoluciones():
    spec = importlib.util.spec_from_file_location(
        "auditar_devoluciones_eps_prueba", TOOLS / "auditar_devoluciones_eps.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_el_cache_que_no_se_guarda_avisa(tmp_path, capsys):
    mod = _auditar_devoluciones()
    cache = mod._Cache(tmp_path / "no_existe" / "cache.json")
    cache.datos["X"] = {"texto": "algo"}
    cache.guardar()
    assert "[CACHE] No pude guardar" in capsys.readouterr().out


def test_la_subcarpeta_que_no_se_deja_leer_se_dice(tmp_path, monkeypatch, capsys):
    """Antes la factura salía sin RIPS ni soportes, con su carpeta ahí."""
    mod = _auditar_devoluciones()
    carpeta = tmp_path / "HUS0000000001"
    (carpeta / "RIPS").mkdir(parents=True)
    real = os.scandir

    def scandir(ruta):
        if Path(ruta).name == "RIPS":
            raise PermissionError("acceso denegado")
        return real(ruta)

    monkeypatch.setattr(mod.os, "scandir", scandir)
    mod._recolectar_carpeta(carpeta, re.compile("HUS0000000001"), {})
    assert "[!] No pude leer" in capsys.readouterr().out


# ── Segunda tanda del 28-11: lo que quedaba en tools/ ───────────────────────


def test_el_buscador_de_evidencia_del_gi_dice_la_carpeta_que_no_abre(tmp_path, capsys):
    """Antes la evidencia salía «no encontrada» sin haber mirado todo."""
    gi = _modulo("armar_gi_notificacion")
    idx = gi.indexar([tmp_path / "no_existe"])
    assert idx == {"COOSALUD": {}, "DISPENSARIO": {}}
    assert "no pude abrir" in capsys.readouterr().out


def test_el_permiso_de_la_cuenta_equivocada_que_no_se_retira_se_dice(capsys):
    """El permiso sigue vivo en Google hasta que se retire a mano: se dice dónde."""
    from tools import autorizar_correo_glosas as bot

    class Cliente:
        def post(self, url, data):
            raise OSError("sin red")

    bot._revocar(Cliente(), "permiso-de-prueba")
    salida = capsys.readouterr().out
    assert "No se pudo retirar" in salida
    assert "https://myaccount.google.com/permissions" in salida


def test_el_lote_del_dispensario_dice_la_carpeta_que_no_revisa(tmp_path, monkeypatch, capsys):
    """Sin el aviso, «ninguna carpeta fuera de la lista» podía ser falso."""
    monkeypatch.syspath_prepend(str(TOOLS / "glosas_dispensario"))
    lote = importlib.import_module("bot_lote_dispensario")
    madre = tmp_path / "no_existe"
    assert lote.carpetas_fuera_de_la_lista([str(madre / "SOPORTES RADICACION OCTUBRE")]) == []
    assert f"no pude revisar {madre}" in capsys.readouterr().out


def test_el_correo_con_la_fecha_ilegible_lo_dice(caplog):
    """Como el de la fecha fuera de rango: el correo queda archivado con la de hoy."""
    import email.message

    from tools import organizar_correos_glosas as org

    msg = email.message.Message()
    msg["Date"] = "esto no es una fecha"
    with caplog.at_level(logging.WARNING, logger="organizar_correos"):
        fecha = org.fecha_local_correo(msg)
    assert fecha.date() == org.datetime.now(org.TZ_COLOMBIA).date()
    assert "Fecha de correo ilegible ('esto no es una fecha')" in caplog.text


def test_siifa_dice_el_renglon_ok_que_no_trae_su_id(tmp_path, caplog):
    """Sin el id no se sabe cuál glosa ya subió: antes se saltaba callado."""
    cor = _modulo("siifa_corregir_rechazadas")
    ruta = tmp_path / "REPORTE_CARGUE.csv"
    ruta.write_text("estado,id_seguimiento_factura_glosa\nOK,101\nOK,\nERROR,\n", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="siifa_corregir"):
        assert cor.ids_subidos([str(ruta)]) == {101}
    avisos = [r.getMessage() for r in caplog.records if r.name == "siifa_corregir"]
    assert len(avisos) == 1
    assert "REPORTE_CARGUE.csv" in avisos[0] and "no se sabe cuál glosa ya subió" in avisos[0]


def test_el_zip_que_no_deja_ponerle_su_fecha_lo_dice(tmp_path, monkeypatch):
    """Lo extraído queda con la fecha de hoy: una base DGH vieja parecería la más nueva."""
    monkeypatch.syspath_prepend(str(TOOLS / "suite_cartera_hus"))
    archivos = importlib.import_module("nucleo.archivos")
    ruta_zip = tmp_path / "masivo.zip"
    with zipfile.ZipFile(ruta_zip, "w") as z:
        z.writestr(zipfile.ZipInfo("BASE_DGH.xlsx", date_time=(2026, 9, 15, 10, 30, 0)), b"x")

    def utime(*_a, **_k):
        raise PermissionError("acceso denegado")

    monkeypatch.setattr(archivos.os, "utime", utime)
    avisos: list[str] = []
    archivos.extraer_zip_recursivo(str(ruta_zip), str(tmp_path / "salida"), log=avisos.append)
    assert any("BASE_DGH.xlsx: no pude ponerle la fecha que trae el ZIP" in a for a in avisos)


def test_el_agente_dice_cuando_no_pudo_avisar_que_el_lote_fallo(tmp_path, monkeypatch, capsys):
    """Si no, el motor seguía mostrando el lote «en curso» sin que nadie supiera por qué."""
    ag = _modulo("agente_bots_hus")

    class Lotes:
        @staticmethod
        def procesar_tarea(api, tarea, opciones):
            raise RuntimeError("el portal no abrió")

    class Api:
        def completar(self, *_a):
            raise ConnectionError("el motor no contesta")

    monkeypatch.setattr(ag, "_modulo_lotes", lambda: Lotes)
    monkeypatch.setattr(ag, "_opciones_lotes", lambda: argparse.Namespace(workdir=tmp_path))
    monkeypatch.setattr(ag, "_llamar", lambda *_a, **_k: None)
    tarea = {"tarea_id": 1, "lote_id": 7, "tipo": "SIMED", "total_facturas": 3}
    ag._atender_lote("http://motor", "llave", "PC-PRUEBA", Api(), tarea)
    salida = capsys.readouterr().out
    assert "lote #7: RuntimeError: el portal no abrió" in salida
    assert "No se pudo avisarle al motor que el lote falló: el motor no contesta" in salida


def _notas_de_juguete(rn, monkeypatch):
    datos = {
        "nota_electronica": "NE100",
        "nota_credito": "NC1",
        "factura": "HUS0000000001",
        "facturas_todas": ["HUS0000000001"],
    }
    monkeypatch.setattr(rn, "extraer_texto_pdf", lambda _pdf: "texto de la nota")
    monkeypatch.setattr(rn, "extraer_datos", lambda _texto: datos)
    monkeypatch.setattr(rn, "nombre_destino", lambda _d, formato_corto=False: "NE100.pdf")


def test_las_notas_dicen_cuando_no_pueden_comparar_con_el_pdf_del_destino(
    tmp_path, monkeypatch, caplog
):
    """Sin poder comparar, el 28-11 la nota seguía como si fuera otro PDF y se decía.
    Desde el 09-12-2026 (P-268) queda en CONFLICTO y no se reemplaza nada."""
    rn = _modulo("renombrar_y_organizar_notas")
    _notas_de_juguete(rn, monkeypatch)
    destino = tmp_path / "NOTAS"
    (destino / "NE100").mkdir(parents=True)
    (destino / "NE100" / "NE100.pdf").write_bytes(b"%PDF-otro")
    # El PDF de origen se fue del share entre la lectura y la comparación.
    pdf = tmp_path / "entrada" / "nota.pdf"
    with caplog.at_level(logging.WARNING, logger="renombrar_notas"):
        r = rn.procesar_pdf(pdf, destino, mover=False, crear_carpetas=False, dry_run=True)
    assert r["estado"] == "CONFLICTO"
    assert r["detalle"].startswith("No se pudo comparar con el PDF que ya está en el destino")
    assert "nota.pdf: CONFLICTO en NE100/" in caplog.text


@pytest.mark.parametrize("mover", [False, True], ids=["copiar", "mover"])
def test_la_nota_con_otro_tamano_queda_en_conflicto_sin_reemplazar(tmp_path, monkeypatch, mover):
    """09-12-2026 (P-268, G-73: «B: confirmo todas»). Antes se reemplazaba: el PDF de
    antes se perdía y el reporte decía «OK». Ahora, como su hermano
    (`reorganizar_pdfs_renombrados.py`): «CONFLICTO» y no se toca ninguno de los dos."""
    rn = _modulo("renombrar_y_organizar_notas")
    _notas_de_juguete(rn, monkeypatch)
    destino = tmp_path / "NOTAS"
    (destino / "NE100").mkdir(parents=True)
    (destino / "NE100" / "NE100.pdf").write_bytes(b"%PDF-el-que-ya-estaba")
    pdf = tmp_path / "entrada" / "nota.pdf"
    pdf.parent.mkdir()
    pdf.write_bytes(b"%PDF-otro-de-otro-tamano")
    r = rn.procesar_pdf(pdf, destino, mover=mover, crear_carpetas=False, dry_run=False)
    assert r["estado"] == "CONFLICTO"
    assert r["detalle"] == "Destino existe con tamaño distinto; no se reemplazó"
    assert (destino / "NE100" / "NE100.pdf").read_bytes() == b"%PDF-el-que-ya-estaba"
    assert pdf.read_bytes() == b"%PDF-otro-de-otro-tamano", "el de origen sigue donde estaba"


def test_la_nota_identica_sigue_como_ya_existe(tmp_path, monkeypatch):
    rn = _modulo("renombrar_y_organizar_notas")
    _notas_de_juguete(rn, monkeypatch)
    destino = tmp_path / "NOTAS"
    (destino / "NE100").mkdir(parents=True)
    (destino / "NE100" / "NE100.pdf").write_bytes(b"%PDF-igual")
    pdf = tmp_path / "entrada" / "nota.pdf"
    pdf.parent.mkdir()
    pdf.write_bytes(b"%PDF-igual")
    r = rn.procesar_pdf(pdf, destino, mover=False, crear_carpetas=False, dry_run=False)
    assert r["estado"] == "YA_EXISTE"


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
