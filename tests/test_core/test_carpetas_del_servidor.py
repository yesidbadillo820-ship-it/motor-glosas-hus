"""Preguntar por una carpeta del servidor sin que el motor se caiga (18-11-2026).

Lo que pasó en el PC del motor: perdió la entrada a `\\\\Prime` y Windows le
contestaba «El nombre de la cuenta destino es incorrecto» (error 1396) a todo lo
que pedía de allá. «Soportes» mostró «El motor tuvo un error inesperado» y la
ficha de la bandeja, el error crudo con su código y la ruta.

La causa: `Path.exists()` no contesta «no» con un error así. Lanza. Aquí se
cuida la forma única de preguntar (`mirar`) y de decir por qué (`motivo`).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.core import carpetas_del_servidor as cds
from tests._servidor_caido import MENSAJE, SERVIDOR, error_de_windows, tumbar_el_servidor


class TestElDefecto:
    """Por qué hizo falta: lo que hace Python con ese error."""

    @pytest.mark.skipif(sys.version_info >= (3, 13), reason="desde Python 3.13 ya contesta «no»")
    def test_path_exists_no_dice_que_no_lanza(self, tmp_path, monkeypatch):
        """El motor del PC corre con Python 3.12. Ahí `Path.exists()` solo calla
        ante «no existe»: con un error de red o de cuenta, lanza."""
        tumbar_el_servidor(monkeypatch, tmp_path)
        with pytest.raises(OSError, match=MENSAJE):
            (tmp_path / "radicacion_2026").exists()
        with pytest.raises(OSError):
            (tmp_path / "radicacion_2026").is_dir()
        with pytest.raises(OSError):
            (tmp_path / "radicacion_2026" / "HEV.pdf").is_file()

    def test_el_error_crudo_trae_el_codigo_y_la_ruta(self):
        """Lo que salió tal cual en la ficha de la bandeja."""
        crudo = str(error_de_windows(SERVIDOR))
        assert MENSAJE in crudo and "Prime" in crudo and "radicacion_2026" in crudo


class TestMirar:
    def test_una_carpeta_que_esta(self, tmp_path):
        m = cds.mirar(tmp_path)
        assert (m.existe, m.es_carpeta, m.es_archivo, m.error) == (True, True, False, None)
        assert m.motivo == ""

    def test_un_archivo_que_esta(self, tmp_path):
        archivo = tmp_path / "HEV_900006037_HUS1.pdf"
        archivo.write_bytes(b"%PDF")
        m = cds.mirar(archivo)
        assert (m.existe, m.es_carpeta, m.es_archivo) == (True, False, True)

    def test_lo_que_no_existe_no_trae_motivo(self, tmp_path):
        m = cds.mirar(tmp_path / "no_esta")
        assert (m.existe, m.es_carpeta, m.es_archivo) == (False, False, False)
        assert isinstance(m.error, FileNotFoundError) and m.motivo == ""

    def test_con_el_servidor_caido_no_lanza_y_dice_por_que(self, tmp_path, monkeypatch):
        tumbar_el_servidor(monkeypatch, tmp_path)
        m = cds.mirar(tmp_path / "radicacion_2026")
        assert (m.existe, m.es_carpeta, m.es_archivo) == (False, False, False)
        assert m.motivo == f"Windows contestó: {MENSAJE}."

    def test_acepta_texto_y_path(self, tmp_path):
        assert cds.mirar(str(tmp_path)).es_carpeta and cds.mirar(Path(tmp_path)).es_carpeta

    @pytest.mark.parametrize("ruta", ["", None, "con\x00nulo"])
    def test_una_ruta_vacia_o_imposible_no_lanza(self, ruta):
        assert cds.mirar(ruta).existe is False


class TestElMotivo:
    def test_sin_error_no_hay_motivo(self):
        assert cds.motivo(None) == ""

    def test_lo_que_no_existe_no_se_repite(self):
        """Quien llama ya dijo «no alcanza la carpeta»: no hace falta más."""
        assert cds.motivo(FileNotFoundError(2, "No such file or directory", "/x")) == ""
        assert cds.motivo(error_de_windows("C:\\x", 3, "ruta", FileNotFoundError, 2)) == ""

    def test_sin_permiso_lo_dice_en_claro(self):
        dicho = cds.motivo(PermissionError(13, "Acceso denegado", SERVIDOR))
        assert dicho == "La cuenta con la que corre el motor no tiene permiso sobre esa carpeta."

    def test_lo_de_red_o_de_cuenta_dice_lo_que_contesto_windows(self):
        assert cds.motivo(error_de_windows(SERVIDOR)) == f"Windows contestó: {MENSAJE}."

    @pytest.mark.parametrize(
        "codigo, mensaje",
        [
            (53, "No se ha encontrado la ruta de acceso de la red"),
            (67, "No se encuentra el nombre de red"),
        ],
    )
    def test_el_no_encontrado_de_red_si_se_dice(self, codigo, mensaje):
        """Para Python también son «no encontrado», pero son de red: a sistemas
        le sirve oírlo."""
        e = error_de_windows(SERVIDOR, codigo, mensaje, FileNotFoundError, 2)
        assert cds.motivo(e) == f"Windows contestó: {mensaje}."

    def test_no_trae_el_codigo_ni_la_ruta(self):
        dicho = cds.motivo(error_de_windows(SERVIDOR))
        assert "1396" not in dicho and "WinError" not in dicho and "Prime" not in dicho

    def test_no_queda_con_dos_puntos_al_final(self):
        e = error_de_windows(SERVIDOR, mensaje=MENSAJE + ".")
        assert cds.motivo(e).endswith("incorrecto.") and ".." not in cds.motivo(e)

    def test_lo_que_no_es_del_sistema_no_dice_nada(self):
        assert cds.motivo(ValueError("otra cosa")) == ""


class TestCualEsDelServidor:
    @pytest.mark.parametrize(
        "ruta",
        [
            "\\\\Prime\\radicacion_2026",
            "\\\\Prime\\radicacion_2026\\11. NOVIEMBRE 2026\\HEV.pdf",
            "\\\\?\\UNC\\Prime\\servidor_cartera_glosas\\contrato.pdf",
            "//Prime/radicacion_2026",
        ],
    )
    def test_las_de_la_red(self, ruta):
        assert cds.es_del_servidor(ruta) is True
        assert cds.es_del_servidor(Path(ruta)) in (True, False)  # en Linux Path las cambia

    @pytest.mark.parametrize(
        "ruta",
        [
            "C:\\motor-glosas\\repo\\data\\soportes",
            "\\\\?\\C:\\motor-glosas\\repo",
            "/tmp/motor-soportes",
            "data/soportes_indice.json",
            "\\\\",
            "",
            None,
            8,
        ],
    )
    def test_las_del_disco_del_pc(self, ruta):
        assert cds.es_del_servidor(ruta) is False


class TestElAvisoDeUnErrorSinAtajar:
    def test_dice_que_es_el_servidor_y_lo_que_contesto_windows(self):
        aviso = cds.aviso_de(error_de_windows(SERVIDOR))
        assert aviso.startswith("El motor no pudo abrir una carpeta o un archivo del servidor")
        assert f"Windows contestó: {MENSAJE}." in aviso
        assert "No es algo que usted haya hecho mal" in aviso and "avise a sistemas" in aviso

    def test_no_nombra_la_ruta(self):
        """Puede salir en una dirección que contesta sin sesión (11-11-2026: el
        `healthz` dejó de decirle a cualquiera la ruta del servidor)."""
        aviso = cds.aviso_de(error_de_windows(SERVIDOR + "ENTIDAD\\HUS123\\HEV_HUS123.pdf"))
        for dato in ("Prime", "radicacion_2026", "ENTIDAD", "HUS123", "1396"):
            assert dato not in aviso

    def test_sin_permiso(self):
        aviso = cds.aviso_de(PermissionError(13, "Acceso denegado", SERVIDOR))
        assert "no tiene permiso sobre esa carpeta" in aviso and "Acceso denegado" not in aviso

    def test_tambien_si_la_ruta_de_red_es_la_segunda(self):
        e = OSError(22, MENSAJE, "C:\\motor-glosas\\tmp\\x.pdf", None, SERVIDOR + "x.pdf")
        assert cds.aviso_de(e) is not None

    @pytest.mark.parametrize(
        "error",
        [
            OSError(28, "No queda espacio", "C:\\motor-glosas\\repo\\data\\x.json"),
            FileNotFoundError(2, "No such file", "/tmp/x"),
            OSError("sin archivo"),
            RuntimeError("database is locked"),
            ValueError("x"),
        ],
    )
    def test_lo_demas_sigue_siendo_un_error_inesperado(self, error):
        assert cds.aviso_de(error) is None

    def test_si_windows_no_dijo_nada_no_se_inventa(self):
        e = OSError()
        e.filename = SERVIDOR
        assert "Windows no dijo por qué." in cds.aviso_de(e)


class TestNoSePudoMirarNoEsNoHay:
    """Lo que salió al seguir revisando ese mismo día: sin el servidor, el motor
    llegó a decir «le falta el XML, el RIPS y el CUV» y a armar un paquete vacío
    encima del bueno. Quien concluye algo de una carpeta pregunta primero."""

    def test_lo_que_impide_mirar_es_lo_que_contesto_windows(self, tmp_path, monkeypatch):
        (tmp_path / "ENV-1" / "HUS1").mkdir(parents=True)
        (tmp_path / "ENV-1" / "HUS2").mkdir()
        carpetas = [tmp_path / "ENV-1" / "HUS1", tmp_path / "ENV-1" / "HUS2"]
        assert cds.lo_que_impide_mirar(carpetas) == ""
        tumbar_el_servidor(monkeypatch, tmp_path / "ENV-1" / "HUS2")
        assert cds.lo_que_impide_mirar(carpetas) == f"Windows contestó: {MENSAJE}."

    def test_una_carpeta_que_no_existe_no_impide_nada(self, tmp_path):
        """Eso lo dice cada archivo: «no se pudo copiar», «ya no existe»."""
        assert cds.lo_que_impide_mirar([tmp_path / "no_esta", "", None]) == ""

    def test_se_detiene_en_la_primera_que_no_deja(self, tmp_path, monkeypatch):
        """Con la red caída cada pregunta puede tardar: no se hacen de más."""
        tumbar_el_servidor(monkeypatch, tmp_path)
        preguntadas = []
        real = cds.mirar
        monkeypatch.setattr(cds, "mirar", lambda r: preguntadas.append(r) or real(r))
        assert cds.lo_que_impide_mirar([tmp_path / "a", tmp_path / "b", tmp_path / "c"])
        assert preguntadas == [tmp_path / "a"]

    def test_sin_servidor_es_un_error_de_archivos_con_el_aviso_listo(self):
        e = cds.SinServidor("El motor no alcanza la carpeta.", "Windows contestó: X.")
        assert isinstance(e, OSError)
        assert str(e) == "El motor no alcanza la carpeta." and e.dicho == "Windows contestó: X."
        # No se le vuelve a poner «Windows contestó» ni «error inesperado» encima.
        assert cds.motivo(e) == "El motor no alcanza la carpeta."
        assert cds.aviso_de(e) == "El motor no alcanza la carpeta."

    def test_sin_servidor_llega_a_la_pantalla_como_que_no_alcanza_el_servidor(self):
        from app.core.errores_para_el_auditor import (
            CODIGO_SIN_SERVIDOR,
            respuesta_de_error_no_previsto,
        )

        codigo, texto = respuesta_de_error_no_previsto(
            "POST", "/radicacion-y/generar", cds.SinServidor("El motor no alcanza la carpeta.")
        )
        assert codigo == CODIGO_SIN_SERVIDOR and texto.startswith("El motor no alcanza la carpeta.")

    @pytest.mark.parametrize(
        ("codigo", "dijo"),
        [
            (53, "No se ha encontrado la ruta de acceso de la red"),
            (67, "No se encuentra el nombre de red"),
        ],
    )
    def test_la_red_que_no_se_encuentra_no_es_una_carpeta_borrada(self, codigo, dijo):
        """Windows contesta «no encontrado» a las dos cosas. Antes las dos
        salían como «ya no existe: la renombraron o la movieron»."""
        e = error_de_windows(SERVIDOR, codigo, dijo, FileNotFoundError, 2)
        assert cds.por_que_no_se_lee(e, "Ya no existe.") == (
            f"El motor no la alcanza en este momento. Windows contestó: {dijo}."
        )

    def test_la_que_de_verdad_no_existe_dice_lo_que_diga_quien_llama(self):
        e = error_de_windows("C:\\x\\HUS1", 3, "No se encuentra la ruta", FileNotFoundError, 2)
        assert cds.por_que_no_se_lee(e, "Ya no existe.") == "Ya no existe."
        assert cds.por_que_no_se_lee(FileNotFoundError(2, "No such file"), "Ya no.") == "Ya no."

    def test_sin_permiso_y_el_error_del_dia(self):
        assert cds.por_que_no_se_lee(PermissionError(13, "Acceso denegado"), "x") == (
            "El motor no tiene permiso para abrirla."
        )
        assert cds.por_que_no_se_lee(error_de_windows(SERVIDOR), "x") == (
            f"El motor no la alcanza en este momento. Windows contestó: {MENSAJE}."
        )
