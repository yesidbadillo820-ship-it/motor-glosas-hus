"""Dónde guarda el Validador FURIPS su informe — 20-10-2026.

Caso real: el auditor corrió 75 facturas durante unos 25 minutos y el bot se
cayó AL FINAL, al guardar el Excel, con «PermissionError: Permission denied»:
en «--salida» había escrito una CARPETA que ya existía
(…\\10. OCTUBRE\\FHUS-AS-I01655-26), y openpyxl intentó abrirla como archivo.
Se perdió todo el trabajo. Antes, dos corridas con «--raiz W:\\…» fallaron
porque el agente de bots no ve la unidad W:; con \\\\Prime\\… sí corrió.

Estas pruebas fijan lo que hace el bot desde ese día:

  1. «--salida» puede ser una carpeta (o una ruta sin extensión): el informe
     va adentro; otra extensión se cambia a .xlsx;
  2. si en la carpeta destino no se puede escribir, se avisa ANTES de leer una
     sola factura y el informe va a la carpeta de respaldo;
  3. si el guardado final falla igual, el informe queda en el respaldo (con la
     hora en el nombre si ya había uno) y se dice dónde;
  4. una letra de unidad que el programa no ve se cambia por su ruta de red.
"""

from __future__ import annotations

import logging
import re
import sys
from datetime import date
from pathlib import Path

import openpyxl
import pytest

_ADRES = str(Path(__file__).resolve().parent.parent.parent / "tools" / "adres")
if _ADRES not in sys.path:
    sys.path.insert(0, _ADRES)

import validar_furips as vf  # noqa: E402

from tests.test_tools.test_validar_furips_extremo_a_extremo import _paquete  # noqa: E402

_FECHA = date.today()
HOY = f"INFORME_VALIDACION_FURIPS_{_FECHA:%Y%m%d}.xlsx"


@pytest.fixture(autouse=True)
def _el_mismo_dia(monkeypatch):
    """HOY se calcula al cargar este archivo. El 10-12-2026 la batería lo cargó antes de la
    medianoche y corrió estas pruebas después: el bot ya nombraba el informe con el día
    siguiente y fallaron 11. Aquí el bot usa el día de HOY."""
    original = vf.nombre_informe
    monkeypatch.setattr(vf, "nombre_informe", lambda hoy=None: original(hoy or _FECHA))


@pytest.fixture
def casa(tmp_path, monkeypatch):
    """La carpeta del usuario, para que el respaldo no caiga en la de verdad."""
    carpeta = tmp_path / "casa"
    carpeta.mkdir()
    monkeypatch.setattr(Path, "home", lambda: carpeta)
    return carpeta


def _respaldo(casa: Path) -> Path:
    return casa / "Documents" / "INFORMES_FURIPS"


def _resultados(tmp_path: Path):
    carpeta = tmp_path / "paquete"
    carpeta.mkdir(exist_ok=True)
    _paquete(carpeta)
    return vf.procesar(raiz=None, carpeta=carpeta, furips1=None, furips2=None, sin_pdf=True)


def _correr_main(monkeypatch, *argumentos: str) -> int:
    monkeypatch.setattr(sys, "argv", ["validar_furips.py", *argumentos])
    return vf.main()


def _mensajes(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records]


@pytest.fixture(autouse=True)
def _logs(caplog):
    caplog.set_level(logging.INFO, logger="validar_furips")


@pytest.fixture
def paquete(tmp_path):
    carpeta = tmp_path / "paquete"
    carpeta.mkdir()
    return _paquete(carpeta)


# ─────────────────────────────────────────────────────────────────────────────
# 1. «--salida» puede ser una carpeta
# ─────────────────────────────────────────────────────────────────────────────
class TestResolverSalida:
    def test_sin_salida_va_en_la_base(self, tmp_path):
        assert vf.resolver_salida(None, tmp_path) == tmp_path / HOY

    def test_carpeta_que_existe_el_informe_va_adentro(self, tmp_path):
        """El caso real: una carpeta que ya existía, sin extensión."""
        carpeta = tmp_path / "10. OCTUBRE" / "FHUS-AS-I01655-26"
        carpeta.mkdir(parents=True)
        assert vf.resolver_salida(carpeta, tmp_path) == carpeta / HOY

    def test_carpeta_que_existe_aunque_parezca_tener_extension(self, tmp_path):
        carpeta = tmp_path / "INFORME.xlsx"
        carpeta.mkdir()
        assert vf.resolver_salida(carpeta, tmp_path) == carpeta / HOY

    def test_ruta_sin_extension_se_toma_como_carpeta(self, tmp_path):
        nueva = tmp_path / "INFORMES NUEVOS"
        assert vf.resolver_salida(nueva, tmp_path) == nueva / HOY

    def test_un_punto_con_espacio_no_es_extension(self, tmp_path):
        """«10. OCTUBRE» es el nombre real de una carpeta del share, no «.OCTUBRE»."""
        nueva = tmp_path / "10. OCTUBRE"
        assert vf.resolver_salida(nueva, tmp_path) == nueva / HOY

    def test_xls_se_cambia_a_xlsx(self, tmp_path):
        assert vf.resolver_salida(tmp_path / "INFORME.xls", tmp_path) == tmp_path / "INFORME.xlsx"

    def test_xlsx_queda_igual(self, tmp_path):
        assert vf.resolver_salida(tmp_path / "MIO.xlsx", tmp_path) == tmp_path / "MIO.xlsx"


class TestPuedeEscribir:
    def test_carpeta_normal(self, tmp_path):
        assert vf.puede_escribir(tmp_path) is True
        assert list(tmp_path.iterdir()) == [], "dejó el archivo de prueba"

    def test_crea_la_carpeta_si_falta(self, tmp_path):
        assert vf.puede_escribir(tmp_path / "a" / "b") is True
        assert (tmp_path / "a" / "b").is_dir()

    def test_donde_hay_un_archivo_no_se_puede(self, tmp_path):
        (tmp_path / "soy_archivo.txt").write_text("x")
        assert vf.puede_escribir(tmp_path / "soy_archivo.txt" / "sub") is False

    def test_unidad_que_no_se_ve(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)  # que no cree nada raro en el repositorio
        assert vf.puede_escribir(Path("W:\\NO\\EXISTE")) is False
        assert list(tmp_path.iterdir()) == []


# ─────────────────────────────────────────────────────────────────────────────
# 3. Guardar con respaldo
# ─────────────────────────────────────────────────────────────────────────────
class TestGuardarConRespaldo:
    def test_todo_bien_devuelve_la_misma_ruta(self, tmp_path, casa):
        resultados, obs = _resultados(tmp_path)
        salida = tmp_path / "informe.xlsx"
        assert vf.generar_excel(resultados, obs, salida) == salida
        assert salida.is_file()
        assert not _respaldo(casa).exists()

    def test_una_carpeta_como_salida_no_tumba_el_bot(self, tmp_path, casa):
        """El error del 20-10 tal cual: wb.save sobre una carpeta que existe."""
        resultados, obs = _resultados(tmp_path)
        carpeta = tmp_path / "FHUS-AS-I01655-26"
        carpeta.mkdir()
        quedo = vf.generar_excel(resultados, obs, carpeta)
        assert quedo == _respaldo(casa) / HOY
        assert quedo.is_file()

    def test_permission_error_queda_en_el_respaldo(self, tmp_path, casa, monkeypatch, caplog):
        resultados, obs = _resultados(tmp_path)
        salida = tmp_path / "abierto_en_excel.xlsx"
        guardar = openpyxl.Workbook.save

        def falla_en_la_salida(self, filename):
            if Path(filename) == salida:
                raise PermissionError(13, "Permission denied", str(filename))
            return guardar(self, filename)

        monkeypatch.setattr(openpyxl.Workbook, "save", falla_en_la_salida)
        quedo = vf.generar_excel(resultados, obs, salida)
        assert quedo == _respaldo(casa) / "abierto_en_excel.xlsx"
        assert quedo.is_file()
        assert not salida.exists()
        assert any(str(quedo) in m for m in _mensajes(caplog)), "no dijo dónde quedó"

    def test_si_ya_hay_uno_en_el_respaldo_se_le_agrega_la_hora(self, tmp_path, casa, monkeypatch):
        resultados, obs = _resultados(tmp_path)
        salida = tmp_path / "informe.xlsx"
        viejo = _respaldo(casa) / "informe.xlsx"
        viejo.parent.mkdir(parents=True)
        viejo.write_bytes(b"de otra corrida")
        guardar = openpyxl.Workbook.save

        def falla_en_la_salida(self, filename):
            if Path(filename) == salida:
                raise PermissionError(13, "Permission denied", str(filename))
            return guardar(self, filename)

        monkeypatch.setattr(openpyxl.Workbook, "save", falla_en_la_salida)
        quedo = vf.generar_excel(resultados, obs, salida)
        assert quedo.parent == _respaldo(casa)
        assert re.fullmatch(r"informe_\d{6}\.xlsx", quedo.name), quedo.name
        assert quedo.is_file()
        assert viejo.read_bytes() == b"de otra corrida", "pisó el informe de otra corrida"


# ─────────────────────────────────────────────────────────────────────────────
# 4. La unidad que no se ve
# ─────────────────────────────────────────────────────────────────────────────
class TestRutaDeRed:
    def test_traduce_la_unidad(self):
        assert str(vf.ruta_de_red("W:\\A\\B", {"W": "\\\\Prime\\x"})) == "\\\\Prime\\x\\A\\B"

    def test_acepta_la_letra_con_dos_puntos_y_en_minuscula(self):
        assert str(vf.ruta_de_red("w:\\A", {"W:": "\\\\Prime\\x\\"})) == "\\\\Prime\\x\\A"

    def test_solo_la_letra(self):
        assert str(vf.ruta_de_red("W:", {"W": "\\\\Prime\\x"})) == "\\\\Prime\\x"

    def test_deja_igual_una_ruta_que_existe(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "W:\\A").mkdir()  # en Linux, un nombre que existe tal cual
        assert vf.ruta_de_red("W:\\A", {"W": "\\\\Prime\\x"}) == Path("W:\\A")

    def test_deja_igual_sin_mapa(self):
        assert vf.ruta_de_red("W:\\A\\B", {}) == Path("W:\\A\\B")

    def test_deja_igual_sin_registro(self):
        """Fuera de Windows no hay registro que leer: no inventa nada."""
        assert vf.ruta_de_red("W:\\A\\B") == Path("W:\\A\\B")

    def test_deja_igual_una_ruta_sin_letra(self, tmp_path):
        assert vf.ruta_de_red(tmp_path / "x", {"W": "\\\\Prime\\x"}) == tmp_path / "x"


# ─────────────────────────────────────────────────────────────────────────────
# El bot completo (main)
# ─────────────────────────────────────────────────────────────────────────────
class TestMain:
    def test_con_todo_bien_sigue_igual(self, paquete, casa, monkeypatch, caplog):
        assert _correr_main(monkeypatch, "--carpeta", str(paquete), "--sin-pdf") == 0
        informe = paquete / HOY
        assert informe.is_file()
        assert f"INFORME:   {informe}" in _mensajes(caplog)
        assert not _respaldo(casa).exists()
        assert not any("⚠" in m and "escribir" in m for m in _mensajes(caplog))

    def test_salida_carpeta_existente_caso_real(self, paquete, tmp_path, casa, monkeypatch):
        destino = tmp_path / "10. OCTUBRE" / "FHUS-AS-I01655-26"
        destino.mkdir(parents=True)
        codigo = _correr_main(
            monkeypatch, "--carpeta", str(paquete), "--salida", str(destino), "--sin-pdf"
        )
        assert codigo == 0
        assert (destino / HOY).is_file()

    def test_salida_xls_queda_en_xlsx(self, paquete, tmp_path, casa, monkeypatch):
        pedido = tmp_path / "MIO.xls"
        codigo = _correr_main(
            monkeypatch, "--carpeta", str(paquete), "--salida", str(pedido), "--sin-pdf"
        )
        assert codigo == 0
        assert (tmp_path / "MIO.xlsx").is_file()
        assert not pedido.exists()

    def test_sin_permiso_avisa_antes_de_procesar(
        self, paquete, tmp_path, casa, monkeypatch, caplog
    ):
        destino = tmp_path / "SIN PERMISO"
        real_puede = vf.puede_escribir
        monkeypatch.setattr(vf, "puede_escribir", lambda c: c != destino and real_puede(c))

        avisos_al_empezar: list[list[str]] = []
        real_procesar = vf.procesar

        def espia(*a, **k):
            avisos_al_empezar.append(_mensajes(caplog))
            return real_procesar(*a, **k)

        monkeypatch.setattr(vf, "procesar", espia)
        codigo = _correr_main(
            monkeypatch, "--carpeta", str(paquete), "--salida", str(destino), "--sin-pdf"
        )
        assert codigo == 0
        assert avisos_al_empezar, "no llegó a procesar"
        antes = "\n".join(avisos_al_empezar[0])
        assert f"No se puede escribir en {destino}" in antes
        assert str(_respaldo(casa)) in antes
        assert (_respaldo(casa) / HOY).is_file()

    def test_unidad_que_no_se_ve_pide_la_ruta_de_red(self, tmp_path, monkeypatch, caplog):
        monkeypatch.chdir(tmp_path)
        assert _correr_main(monkeypatch, "--raiz", "W:\\SERVIDOR GLOSAS\\ADRES") == 1
        texto = "\n".join(_mensajes(caplog))
        assert "No existe la carpeta: W:\\SERVIDOR GLOSAS\\ADRES" in texto
        assert "La unidad W: no está conectada para este programa" in texto
        assert "ruta de red completa" in texto and "\\\\" in texto

    def test_unidad_que_no_se_ve_usa_la_ruta_de_red(self, tmp_path, casa, monkeypatch, caplog):
        """Con la unidad registrada, corre sobre la ruta de red y lo dice."""
        red = tmp_path / "red"
        red.mkdir()
        # En Linux, «<red>\PAQUETE» es un nombre que existe tal cual: hace de \\Prime\...
        carpeta = tmp_path / "red\\PAQUETE"
        carpeta.mkdir()
        _paquete(carpeta)
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(vf, "_ruta_remota_registrada", lambda letra: str(red))
        assert _correr_main(monkeypatch, "--carpeta", "W:\\PAQUETE", "--sin-pdf") == 0
        texto = "\n".join(_mensajes(caplog))
        assert (
            f"La unidad W: no está conectada para este programa; uso su ruta de red: {carpeta}"
            in texto
        )
        assert (carpeta / HOY).is_file()

    def test_sin_ninguna_carpeta_escribible_no_procesa(self, paquete, casa, monkeypatch, caplog):
        """Mejor un error al primer segundo que 25 minutos perdidos."""
        monkeypatch.setattr(vf, "puede_escribir", lambda c: False)
        llamadas: list[int] = []
        monkeypatch.setattr(vf, "procesar", lambda *a, **k: llamadas.append(1))
        assert _correr_main(monkeypatch, "--carpeta", str(paquete), "--sin-pdf") == 1
        assert llamadas == [], "procesó sin tener dónde guardar"
        assert any("ni en la carpeta de respaldo" in m for m in _mensajes(caplog))

    def test_salida_en_una_unidad_que_no_se_ve_va_al_respaldo(
        self, paquete, tmp_path, casa, monkeypatch, caplog
    ):
        monkeypatch.chdir(tmp_path)
        codigo = _correr_main(
            monkeypatch, "--carpeta", str(paquete), "--salida", "W:\\INFORMES", "--sin-pdf"
        )
        assert codigo == 0
        assert (_respaldo(casa) / HOY).is_file()
        texto = "\n".join(_mensajes(caplog))
        assert "No se puede escribir en W:\\INFORMES: el informe se guardará en" in texto
        assert "La unidad W: no está conectada para este programa" in texto
