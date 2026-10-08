"""Bot del estado de las reclamaciones en el SIA de la ADRES (08-10-2026).

El 05-10 se entregó por chat un bot igual, que no se guardó en el repositorio
y se perdió: el 08-10 Yesid lo volvió a necesitar y hubo que rehacerlo. Este
vive en el repo y corre desde el motor.

Dos clases de pruebas:

- La lógica pura (fechas, repetidos, último estado por factura, páginas que
  faltan, el avance guardado, el Excel). Corre en cualquier equipo.
- Contra una réplica del portal con un Chrome de verdad
  (`replica_sia_adres.py`), con las fallas que un portal real puede tener.
  Se salta si el equipo no tiene playwright y un Chrome (en el PC del HUS sí
  los hay: los usan los robots). Se puede apuntar a otro Python y otro Chrome
  con PYTHON_CON_PLAYWRIGHT y CHROME_PARA_PRUEBAS.

Datos inventados: ninguno real.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
TOOLS = RAIZ / "tools"


def _bot():
    if "estado_reclamaciones_adres" in sys.modules:
        return sys.modules["estado_reclamaciones_adres"]
    spec = importlib.util.spec_from_file_location(
        "estado_reclamaciones_adres", TOOLS / "estado_reclamaciones_adres.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["estado_reclamaciones_adres"] = mod
    spec.loader.exec_module(mod)
    return mod


ENC = ["N° Solicitud", "Radicado", "Factura", "Fecha Radicación", "Estado", "Fecha Estado"]


def _avance(paginas: dict[int, list[list[str]]], total=None, registros=None):
    a = _bot().Avance()
    a.encabezados = list(ENC)
    a.paginas = paginas
    a.firmas = {k: f"f{k}" for k in paginas}
    a.total_paginas = total
    a.total_registros = registros
    return a


def _fila(n, factura, estado, fecha_estado):
    return [str(n), f"900006037_20260901_{n:02d}.zip", factura, "01/09/2026", estado, fecha_estado]


# ─── La lógica pura ────────────────────────────────────────────────────


class TestFechas:
    @pytest.mark.parametrize(
        "texto, esperado",
        [
            ("12/10/2026", datetime(2026, 10, 12)),
            ("12/10/2026 15:15", datetime(2026, 10, 12, 15, 15)),
            ("12/10/2026 15:15:09", datetime(2026, 10, 12, 15, 15, 9)),
            ("12/10/2026 3:15 p. m.", datetime(2026, 10, 12, 15, 15)),
            ("12/10/2026 3:15 a.m.", datetime(2026, 10, 12, 3, 15)),
            ("2026-10-12", datetime(2026, 10, 12)),
            ("2026-10-12T15:15:00", datetime(2026, 10, 12, 15, 15)),
            ("12-10-2026", datetime(2026, 10, 12)),
        ],
    )
    def test_lee_las_formas_de_fecha(self, texto, esperado):
        assert _bot().leer_fecha(texto) == esperado

    @pytest.mark.parametrize("texto", ["", None, "pendiente", "31/02/2026"])
    def test_lo_que_no_es_fecha_no_se_inventa(self, texto):
        assert _bot().leer_fecha(texto) is None


class TestConsolidar:
    def test_un_renglon_en_dos_paginas_queda_una_vez(self):
        """Radicaciones nuevas a mitad del recorrido corren la lista: el último
        renglón de una página sale otra vez arriba en la siguiente."""
        a = _avance(
            {
                1: [
                    _fila(1, "HUS1", "RADICADA", "01/10/2026"),
                    _fila(2, "HUS2", "PAGADA", "02/10/2026"),
                ],
                2: [
                    _fila(2, "HUS2", "PAGADA", "02/10/2026"),
                    _fila(3, "HUS3", "VERIFICACION", "03/10/2026"),
                ],
            }
        )
        filas, repetidos = _bot().consolidar(a)
        assert [f[0] for f in filas] == ["1", "2", "3"]
        assert [f[-1] for f in filas] == [1, 1, 2]  # la página de donde salió
        assert repetidos == 1

    def test_en_orden_de_pagina_aunque_se_hayan_leido_desordenadas(self):
        a = _avance({3: [_fila(3, "HUS3", "X", "")], 1: [_fila(1, "HUS1", "X", "")]})
        filas, _ = _bot().consolidar(a)
        assert [f[-1] for f in filas] == [1, 3]


class TestUltimoEstado:
    def test_gana_la_fecha_de_estado_mas_reciente(self):
        filas = [
            _fila(1, "HUS0000555006", "DEVUELTA", "05/10/2026 08:00"),
            _fila(2, "HUS0000555006", "RADICADA", "07/10/2026 09:30"),
            _fila(3, "HUS0000555010", "PAGADA", "01/10/2026"),
        ]
        ult = _bot().ultimo_estado(ENC, filas)
        por_factura = {f[2]: f[4] for f in ult}
        assert por_factura == {"HUS0000555006": "RADICADA", "HUS0000555010": "PAGADA"}

    def test_sin_fecha_gana_la_que_sale_primero(self):
        enc = ["Solicitud", "Factura", "Estado"]
        ult = _bot().ultimo_estado(enc, [["1", "HUS1", "RADICADA"], ["2", "HUS1", "DEVUELTA"]])
        assert ult == [["1", "HUS1", "RADICADA"]]

    def test_sin_columna_factura_no_se_inventa_el_agrupado(self):
        assert _bot().ultimo_estado(["Solicitud", "Estado"], [["1", "X"]]) == []

    def test_la_fecha_en_la_primera_columna_tambien_cuenta(self):
        cols = _bot().columnas_clave(["Fecha", "Factura", "Estado"])
        assert cols["fecha"] == 0

    def test_reconoce_las_columnas_sin_tildes_ni_mayusculas(self):
        cols = _bot().columnas_clave(
            ["NUMERO SOLICITUD", "No. Factura", "ESTADO ACTUAL", "Fecha de radicación"]
        )
        assert cols == {"factura": 1, "estado": 2, "fecha": 3}


class TestPaginasQueFaltan:
    def test_con_el_total_del_portal(self):
        a = _avance({1: [], 2: [], 4: []}, total=5)
        assert a.faltantes() == [3, 5]

    def test_sin_el_total_los_huecos(self):
        a = _avance({1: [], 3: []})
        assert a.faltantes() == [2]

    def test_completo(self):
        assert _avance({1: [], 2: []}, total=2).faltantes() == []


class TestElAvanceGuardado:
    def test_ida_y_vuelta(self, tmp_path):
        a = _avance({1: [_fila(1, "HUS1", "RADICADA", "")], 2: []}, total=7, registros=61)
        ruta = tmp_path / "avance.json"
        a.guardar(ruta)
        b = _bot().Avance.cargar(ruta)
        assert b.paginas == a.paginas and b.firmas == a.firmas
        assert (b.total_paginas, b.total_registros, b.encabezados) == (7, 61, ENC)
        assert not list(tmp_path.glob("*.tmp"))  # nunca queda a medio escribir

    def test_un_avance_danado_no_tumba_al_bot(self, tmp_path):
        ruta = tmp_path / "avance.json"
        ruta.write_text("{esto no es", encoding="utf-8")
        assert _bot().Avance.cargar(ruta) is None
        assert _bot().Avance.cargar(tmp_path / "no-existe.json") is None

    def test_reconoce_una_pagina_ya_leida_por_su_huella(self):
        a = _avance({1: [], 2: []})
        assert a.pagina_de("f2") == 2
        assert a.pagina_de("otra") is None


class TestElExcel:
    def _leer(self, ruta):
        from openpyxl import load_workbook

        wb = load_workbook(ruta)
        return {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb}

    def test_las_tres_hojas(self, tmp_path):
        a = _avance(
            {
                1: [
                    _fila(1, "HUS6", "DEVUELTA", "05/10/2026"),
                    _fila(2, "HUS7", "PAGADA", "06/10/2026"),
                ],
                2: [_fila(3, "HUS6", "RADICADA", "07/10/2026")],
            },
            total=2,
            registros=3,
        )
        hojas = self._leer(_bot().escribir_excel(tmp_path / "x.xlsx", a))
        assert list(hojas) == ["RECLAMACIONES", "ULTIMO_ESTADO", "RESUMEN"]
        assert hojas["RECLAMACIONES"][0] == ENC + ["Página"]
        assert [r[-1] for r in hojas["RECLAMACIONES"][1:]] == [1, 1, 2]
        assert {r[2]: r[4] for r in hojas["ULTIMO_ESTADO"][1:]} == {
            "HUS6": "RADICADA",
            "HUS7": "PAGADA",
        }
        resumen = dict((r[0], r[1]) for r in hojas["RESUMEN"] if r[0])
        assert resumen["¿Completo?"] == "SÍ"
        assert resumen["Páginas que faltan"] == "ninguna"
        assert resumen["DEVUELTA"] == 1 and resumen["RADICADA"] == 1 and resumen["PAGADA"] == 1

    def test_incompleto_lo_dice_en_el_resumen(self, tmp_path):
        a = _avance({1: [_fila(1, "HUS1", "RADICADA", "")], 3: []}, total=4, registros=40)
        hojas = self._leer(_bot().escribir_excel(tmp_path / "x.xlsx", a))
        resumen = dict((r[0], r[1]) for r in hojas["RESUMEN"] if r[0])
        assert resumen["¿Completo?"].startswith("NO")
        assert resumen["Páginas que faltan"] == "2, 4"
        assert "40" in resumen["Ojo"]  # el portal dice 40 y se leyó 1


class TestLaFichaDelMotor:
    def test_esta_en_el_catalogo_y_explica_el_captcha(self):
        from app.services import bots_hus

        b = bots_hus.obtener("adres-estado-sia")
        assert b and b.disparo == "cola" and b.archivo == "tools/estado_reclamaciones_adres.py"
        assert "ABRIR_CHROME_ADRES.cmd" in b.riesgo and "sin administrador" in b.riesgo
        assert "piloto" in b.riesgo.lower()

    def test_el_cmd_abre_un_chrome_aparte_con_el_puerto_del_bot(self):
        texto = (TOOLS / "ABRIR_CHROME_ADRES.cmd").read_text(encoding="utf-8")
        assert "--remote-debugging-port=9222" in texto
        assert "--user-data-dir=" in texto  # Chrome no abre el puerto con el perfil normal
        assert "Sesion normal, sin administrador" in texto
        assert "pause" in texto.lower()
        # «Program Files (x86)» dentro de un bloque ( ) rompe el .cmd.
        assert "%ProgramFiles(x86)%\\" not in texto.split('set "PF86=')[1]

    def test_el_js_es_valido(self):
        if not shutil.which("node"):
            pytest.skip("no hay node")
        r = subprocess.run(["node", "--check", str(TOOLS / "estado_reclamaciones_adres.js")])
        assert r.returncode == 0

    def test_sin_playwright_lo_dice_en_vez_de_reventar(self, tmp_path, monkeypatch):
        import builtins

        real = builtins.__import__

        def sin(nombre, *a, **k):
            if nombre.startswith("playwright"):
                raise ImportError("no hay")
            return real(nombre, *a, **k)

        monkeypatch.setattr(builtins, "__import__", sin)
        assert _bot().main(["--salida", str(tmp_path)]) == 2


# ─── Contra la réplica, con un Chrome de verdad ────────────────────────


def _python_y_chrome() -> tuple[str, str]:
    python = os.environ.get("PYTHON_CON_PLAYWRIGHT") or sys.executable
    chrome = os.environ.get("CHROME_PARA_PRUEBAS", "")
    if not chrome:
        try:
            r = subprocess.run(
                [
                    python,
                    "-c",
                    "from playwright.sync_api import sync_playwright as s\n"
                    "with s() as p: print(p.chromium.executable_path)",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
        except Exception:
            pytest.skip("no hay playwright en este equipo")
        chrome = (r.stdout.strip().splitlines() or [""])[-1] if r.returncode == 0 else ""
    if not chrome or not Path(chrome).exists():
        pytest.skip("no hay playwright con un Chrome en este equipo")
    return python, chrome


def _puerto() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _Escenario:
    """Réplica + Chrome con puerto de depuración + el bot como programa aparte."""

    def __init__(self, tmp_path: Path, **cfg) -> None:
        from tests.test_tools.replica_sia_adres import Replica

        self.python, self.chrome = _python_y_chrome()
        self.replica = Replica(**cfg).__enter__()
        self.salida = tmp_path / "salida"
        self.perfil = tempfile.mkdtemp(prefix="perfil_chrome_")
        self.puerto = _puerto()
        self.proc = subprocess.Popen(
            [
                self.chrome,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                f"--remote-debugging-port={self.puerto}",
                f"--user-data-dir={self.perfil}",
                self.replica.url + "/consulta",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        limite = time.time() + 30
        while time.time() < limite:
            try:
                socket.create_connection(("127.0.0.1", self.puerto), 0.3).close()
                break
            except OSError:
                time.sleep(0.2)
        time.sleep(1.5)

    def correr(self, *extra: str) -> tuple[int, str]:
        orden = [
            self.python,
            str(TOOLS / "estado_reclamaciones_adres.py"),
            "--cdp",
            f"http://127.0.0.1:{self.puerto}",
            "--salida",
            str(self.salida),
            "--portal",
            self.replica.url + "/portada",
            "--segundos-por-pagina",
            "20",
            "--espera-minutos",
            "1",
            *extra,
        ]
        r = subprocess.run(orden, capture_output=True, text=True, timeout=600)
        return r.returncode, r.stdout + r.stderr

    def excel(self) -> list[tuple]:
        from openpyxl import load_workbook

        ultimo = sorted(self.salida.glob("ESTADO_RECLAMACIONES_ADRES_*.xlsx"))[-1]
        ws = load_workbook(ultimo, read_only=True)["RECLAMACIONES"]
        return [tuple(str(c) for c in r[:-1]) for r in ws.iter_rows(min_row=2, values_only=True)]

    def cerrar(self) -> None:
        self.proc.kill()
        self.proc.wait(timeout=10)
        self.replica.__exit__()
        shutil.rmtree(self.perfil, ignore_errors=True)


@pytest.fixture
def escenario(tmp_path):
    abiertos = []

    def crear(**cfg):
        e = _Escenario(tmp_path, **cfg)
        abiertos.append(e)
        return e

    yield crear
    for e in abiertos:
        e.cerrar()


class TestContraLaReplica:
    def test_lee_todas_las_paginas_sin_perder_ni_repetir(self, escenario):
        e = escenario(total=95)
        codigo, salida = e.correr()
        assert codigo == 0, salida
        assert "LISTO: 10 páginas, 95 reclamaciones" in salida
        assert sorted(e.excel()) == sorted(tuple(f) for f in e.replica.todas())

    def test_piloto_y_despues_sigue_donde_quedo(self, escenario):
        e = escenario(total=45)
        codigo, salida = e.correr("--max-paginas", "2")
        assert codigo == 0 and "PILOTO LISTO: 2 página(s)" in salida, salida
        assert len(e.excel()) == 20
        codigo, salida = e.correr()
        assert codigo == 0, salida
        assert "Sigo donde quedó: ya hay 2 página(s)" in salida
        assert sorted(e.excel()) == sorted(tuple(f) for f in e.replica.todas())

    def test_un_clic_perdido_no_pierde_la_pagina(self, escenario):
        e = escenario(total=50, clic_perdido=2)
        codigo, salida = e.correr()
        assert codigo == 0, salida
        assert sorted(e.excel()) == sorted(tuple(f) for f in e.replica.todas())

    def test_un_marcador_roto_no_deja_leer_solo_la_pagina_1(self, escenario):
        e = escenario(total=50, marcador="roto")
        codigo, salida = e.correr()
        assert codigo == 0, salida
        assert sorted(e.excel()) == sorted(tuple(f) for f in e.replica.todas())

    def test_si_la_sesion_se_cae_espera_y_sigue(self, escenario):
        e = escenario(total=60, sesion_cae=4, auto_login=3)
        codigo, salida = e.correr()
        assert codigo == 0, salida
        assert sorted(e.excel()) == sorted(tuple(f) for f in e.replica.todas())

    def test_rejilla_de_angular_y_paginador_material(self, escenario):
        e = escenario(total=33, tabla="aria", paginador="material")
        codigo, salida = e.correr()
        assert codigo == 0, salida
        assert sorted(e.excel()) == sorted(tuple(f) for f in e.replica.todas())
