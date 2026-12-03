"""Lo suelto de COOSALUD, como fichas de Robots (03-12-2026, CO-32, Parte 6).

Yesid: «que todo esto no sea aparte que se integre bien con lo que ya tenemos hoy en el
motor». Lo que se corría en la consola —las facturas por régimen, buscar en qué GI quedó
una factura y el índice de soportes del robot de VCO— queda como ficha de Robots, con sus
casillas. El MASIVO de facturas sueltas ya tenía la suya («dgh-tramites»).

La propuesta pedía probar «una factura de cada una». Cada prueba llena la ficha como la
llenaría el auditor, arma la orden con el catálogo (`armar_argumentos`) y corre el robot
de verdad, como lo corre el agente del PC (`_correr_bot`), sobre un disco armado a
propósito. Lo que se ve en «Ver registros» es el `registro` que devuelve.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.services import bots_hus

RAIZ = Path(__file__).resolve().parents[2]


def _agente():
    sys.path.insert(0, str(RAIZ / "tools"))
    try:
        import agente_bots_hus

        return agente_bots_hus
    finally:
        sys.path.remove(str(RAIZ / "tools"))


def _correr(bot_id: str, datos: dict, url: str = "", token: str = "") -> tuple[bool, str, str]:
    """La ficha llena → la orden del catálogo → el robot, como lo corre el agente."""
    bot = bots_hus.obtener(bot_id)
    assert bot is not None and bot.disparo == "cola"
    argumentos = bots_hus.armar_argumentos(bot, datos)
    return _agente()._correr_bot(
        bot.comando_pc, {}, argumentos, limite_segundos=180, url=url, token=token
    )


def test_las_fichas_estan_y_el_masivo_suelto_ya_tenia_la_suya():
    ids = {b.id for b in bots_hus.CATALOGO_BOTS}
    for nuevo in (
        "coosalud-regimen",
        "buscar-gi",
        "coosalud-indice-armar",
        "coosalud-indice-revisar",
        "coosalud-paquete-al-pc",  # «Guardar en el PC», CO-02
    ):
        assert nuevo in ids
    assert "dgh-tramites" in ids


def test_el_regimen_de_una_factura(tmp_path):
    from tests.test_tools.test_clasificar_regimen_coosalud import _armar_share

    share = _armar_share(tmp_path)
    destino = tmp_path / "CLASIFICADO"
    ok, registro, error = _correr(
        "coosalud-regimen",
        {
            "solo": "HUS0000349680",
            "share": str(share),
            "destino": str(destino),
            "sin_soportes": True,
        },
    )
    assert ok, f"{error}\n{registro[-3000:]}"
    ws = load_workbook(destino / "AUDITORIA_FECHAS_REGIMEN.xlsx")["AUDITORIA"]
    filas = {str(f[0]): f for f in ws.iter_rows(min_row=2, values_only=True)}
    assert list(filas) == ["HUS0000349680"]
    assert filas["HUS0000349680"][1] == "Subsidiado"
    # La carpeta completa de la factura, copiada en su régimen.
    assert (destino / "Subsidiado" / "HUS349680" / "RIPS" / "HUS349680.json").is_file()
    assert "Subsidiado: 1" in registro


def test_en_que_gi_quedo_una_factura(tmp_path):
    pytest.importorskip("PIL", reason="hace falta Pillow para fabricar el pantallazo")
    from PIL import Image

    docs = tmp_path / "Documents"
    png = docs / "GI-33-5701-2026" / "SOPORTES" / "HUS0000560001_cierre.png"
    png.parent.mkdir(parents=True)
    Image.new("RGB", (300, 200), (240, 240, 250)).save(png)
    ts = datetime(2026, 12, 5, 10).timestamp()
    import os

    os.utime(png, (ts, ts))
    ok, registro, error = _correr("buscar-gi", {"facturas": "HUS0000560001", "raiz": str(docs)})
    assert ok, f"{error}\n{registro[-3000:]}"
    assert "Facturas a buscar: 1" in registro
    assert "=> SUBIDA: pantallazo de cierre del 05/12/2026 (GI-33-5701-2026)" in registro


def test_el_indice_de_una_factura_se_arma_y_se_revisa(tmp_path):
    mes = tmp_path / "Y" / "12. DICIEMBRE 2026 - SOPORTES RADICACION"
    carpeta = mes / "COOSALUD" / "ENV-1-OK" / "HUS560001"
    carpeta.mkdir(parents=True)
    (carpeta / "PDX_HUS560001.pdf").write_bytes(b"%PDF-1.4 soporte")
    indice = tmp_path / "BUSCADOR_HUS" / "indice_facturas_HUS.txt"
    indice.parent.mkdir()
    # Lo que ya estaba en el índice se conserva (la ficha siempre va con --actualizar).
    viejo = tmp_path / "Y" / "11. NOVIEMBRE" / "HUS550000"
    viejo.mkdir(parents=True)
    (viejo / "PDX_HUS550000.pdf").write_bytes(b"%PDF-1.4 viejo")
    ok, registro, error = _correr(
        "coosalud-indice-armar", {"raiz": str(viejo.parent), "salida": str(indice)}
    )
    assert ok, f"{error}\n{registro[-3000:]}"
    ok, registro, error = _correr(
        "coosalud-indice-armar", {"raiz": str(mes), "salida": str(indice)}
    )
    assert ok, f"{error}\n{registro[-3000:]}"
    texto = indice.read_text(encoding="utf-8")
    assert "HUS560001" in texto and "HUS550000" in texto

    lista = tmp_path / "FACTURAS_SOPORTES.txt"
    lista.write_text("HUS0000560001\n", encoding="utf-8")
    ok, registro, error = _correr(
        "coosalud-indice-revisar", {"indice": str(indice), "lista": str(lista)}
    )
    assert ok, f"{error}\n{registro[-3000:]}"
    assert "LISTAS PARA SUBIR (1)" in registro and "PDX_HUS560001.pdf" in registro
    assert "Todas tienen su soporte. Puede correr el portal." in registro

    # La que no está en el índice: el trabajo termina con error y dice cuál y por qué.
    lista.write_text("HUS0000560001\nHUS0000569999\n", encoding="utf-8")
    ok, registro, error = _correr(
        "coosalud-indice-revisar", {"indice": str(indice), "lista": str(lista)}
    )
    assert not ok and "código 1" in error
    assert "LE FALTA ALGO (1)" in registro and "HUS569999" in registro


def test_guardar_el_paquete_en_el_pc_como_lo_corre_el_agente(tmp_path):
    """«Guardar en el PC» (CO-02): el agente corre el robot con la dirección y la llave del
    motor; el robot baja el paquete y lo deja en «COOSALUD <fecha>», dentro del destino."""
    import http.server
    import io
    import threading
    import zipfile

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as zf:
        zf.writestr("COOSALUD 26-11-2026/PAQUETE DEL MOTOR.txt", "PAQUETE PRC-7\r\n")
        zf.writestr("COOSALUD 26-11-2026/LEEME.txt", "lo que se entrega")
        zf.writestr("COOSALUD 26-11-2026/BASE DGH/DGReport.xlsx", "base")
    paquete = b.getvalue()
    pedido: dict = {}

    class Motor(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencio
            pass

        def do_GET(self):
            pedido["ruta"] = self.path
            pedido["llave"] = self.headers.get("X-Agente-Token")
            self.send_response(200)
            self.send_header("Content-Length", str(len(paquete)))
            self.end_headers()
            self.wfile.write(paquete)

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Motor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        ok, registro, error = _correr(
            "coosalud-paquete-al-pc",
            {"proceso": "7", "destino": str(tmp_path / "Documents")},
            url=f"http://127.0.0.1:{servidor.server_port}",
            token="llave",
        )
    finally:
        servidor.shutdown()
    assert ok, f"{error}\n{registro[-3000:]}"
    assert pedido == {"ruta": "/entrada-unica/agente/procesos/7/al-pc", "llave": "llave"}
    carpeta = tmp_path / "Documents" / "COOSALUD 26-11-2026"
    assert (carpeta / "LEEME.txt").read_text(encoding="utf-8") == "lo que se entrega"
    assert (carpeta / "BASE DGH" / "DGReport.xlsx").is_file()
    # La última línea es lo que muestra la página: la carpeta, sin la ruta (PRI-02).
    ultima = [x for x in registro.splitlines() if x.strip()][-1]
    assert ultima == (
        "Quedó en «COOSALUD 26-11-2026», dentro de «Documents»: 3 archivo(s) nuevo(s), "
        "0 igual(es) y 0 cambiado(s)."
    )
