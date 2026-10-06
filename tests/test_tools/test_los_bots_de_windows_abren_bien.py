"""Los bots de doble clic de `tools/` tienen que abrir bien en Windows.

Son dos fallas que no se ven desde Linux ni desde las pruebas de Python. En el
PC del hospital dejan al auditor con una ventana que se cierra o con letras
raras.

1. **Finales de línea.** cmd.exe lee los `.cmd` y `.bat` con los finales de
   Windows (CRLF). Con los de Linux puede perder etiquetas y saltos (GOTO,
   CALL) en archivos largos. La regla vive en `.gitattributes`. El 06-10-2026
   los 12 `.bat` del repositorio no la tenían, y uno («GLOSAS ACEPTADAS.bat»)
   estaba guardado distinto a los demás.

2. **Codificación de los `.ps1`.** Windows PowerShell 5.1 es el que trae
   Windows y el que abre «Ejecutar con PowerShell». Ese lee un `.ps1` SIN BOM
   como ANSI (página 1252). Una raya larga «—» dentro de un texto se vuelve
   «â€”», y ese último carácter (”) PowerShell lo toma como la comilla que
   cierra el texto: el script entero no corre. Le pasaba a
   `EXPLORAR_RIPS_ADRES.ps1`. Se comprobó el 06-10-2026 con el analizador de
   PowerShell 7.4: «The string is missing the terminator» en la línea 91. A
   `organizar_trabajos_bots.ps1` le pasaba lo mismo en pequeño: los LEEME.txt
   que escribe salían con «espaÃ±ol» y «ðŸ“„» en vez de «español» y 📄.
   Con BOM, PowerShell 5.1 lo lee como UTF-8 y todo sale bien.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TOOLS = RAIZ / "tools"
BOM = b"\xef\xbb\xbf"

# Los caracteres que PowerShell acepta como comillas, además de " y '.
COMILLAS_DE_POWERSHELL = "‘’‚‛“”„"


def _git(*args: str) -> str | None:
    if shutil.which("git") is None or not (RAIZ / ".git").exists():
        return None
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def _bots_de_doble_clic() -> list[str]:
    salida = _git("ls-files", "-z", "--", "tools")
    if salida is None:
        pytest.skip("sin git: no se puede leer cómo guarda git los archivos")
    return [f for f in salida.split("\0") if f.lower().endswith((".cmd", ".bat"))]


def _codigo_sin_comentarios(texto: str) -> list[tuple[int, str]]:
    """Los renglones de un .ps1 que no son comentario (los que PowerShell lee
    como código o como texto), con su número de renglón."""
    renglones: list[tuple[int, str]] = []
    en_bloque = False
    for n, renglon in enumerate(texto.splitlines(), start=1):
        limpio = renglon.strip()
        if en_bloque:
            if "#>" in limpio:
                en_bloque = False
            continue
        if limpio.startswith("<#"):
            en_bloque = "#>" not in limpio
            continue
        if limpio.startswith("#"):
            continue
        renglones.append((n, renglon))
    return renglones


def _ps1_del_repositorio() -> list[Path]:
    salida = _git("ls-files", "-z", "--", "*.ps1")
    if salida is None:
        return sorted(TOOLS.rglob("*.ps1"))
    return [RAIZ / f for f in salida.split("\0") if f]


class TestFinalesDeLineaDeWindows:
    def test_cada_cmd_y_bat_sale_con_finales_de_windows(self):
        bots = _bots_de_doble_clic()
        assert len(bots) > 50, "no se encontraron los bots de tools/"
        salida = _git("check-attr", "eol", "--", *bots) or ""
        sin_regla = [
            renglon.split(": eol:")[0]
            for renglon in salida.splitlines()
            if not renglon.endswith(": eol: crlf")
        ]
        assert not sin_regla, (
            "Estos bots de doble clic saldrían con finales de línea de Linux en "
            f"el PC del hospital: {sin_regla}. Falta su regla en .gitattributes."
        )

    def test_git_los_guarda_todos_igual(self):
        # Con la regla puesta, git guarda LF y entrega CRLF. Si uno queda
        # guardado con CRLF, git lo ve «modificado» para siempre y puede trabar
        # el `git pull` del autodespliegue.
        salida = _git("ls-files", "--eol", "--", "tools")
        if salida is None:
            pytest.skip("sin git")
        guardados_con_crlf = [
            renglon.split("\t", 1)[-1]
            for renglon in salida.splitlines()
            if renglon.split("\t", 1)[-1].lower().endswith((".cmd", ".bat", ".ps1"))
            and renglon.startswith("i/crlf")
        ]
        assert not guardados_con_crlf, (
            f"Guardados con CRLF dentro de git: {guardados_con_crlf}. "
            "Se arregla con: git add --renormalize <archivo>"
        )


class TestLosPs1ConTildesLlevanBom:
    def test_el_mecanismo_de_la_falla(self):
        # Así ve PowerShell 5.1 una raya larga de un archivo sin BOM: el último
        # carácter es una comilla que cierra el texto antes de tiempo.
        visto = "—".encode("utf-8").decode("cp1252")
        assert visto == "â€”"
        assert visto[-1] in COMILLAS_DE_POWERSHELL
        # Con la Ñ y la Ó pasa igual: su segundo byte es una comilla en 1252.
        assert "Ñ".encode("utf-8").decode("cp1252")[-1] in COMILLAS_DE_POWERSHELL
        assert "Ó".encode("utf-8").decode("cp1252")[-1] in COMILLAS_DE_POWERSHELL

    def test_cada_ps1_con_caracteres_especiales_en_su_codigo_lleva_bom(self):
        sin_bom: list[str] = []
        for ruta in _ps1_del_repositorio():
            crudo = ruta.read_bytes()
            if crudo.startswith(BOM):
                continue
            texto = crudo.decode("utf-8")
            especiales = [
                f"L{n}"
                for n, renglon in _codigo_sin_comentarios(texto)
                if any(ord(c) > 127 for c in renglon)
            ]
            if especiales:
                sin_bom.append(f"{ruta.relative_to(RAIZ)} ({', '.join(especiales[:5])})")
        assert not sin_bom, (
            "Windows PowerShell 5.1 leería estos .ps1 como ANSI y dañaría las "
            f"tildes, o no los dejaría correr: {sin_bom}. Guárdelos en UTF-8 con BOM."
        )

    @pytest.mark.parametrize("nombre", ["EXPLORAR_RIPS_ADRES.ps1", "organizar_trabajos_bots.ps1"])
    def test_los_dos_que_fallaban_llevan_bom(self, nombre):
        assert (TOOLS / nombre).read_bytes().startswith(BOM)

    def test_el_que_no_corria_ya_no_tiene_comillas_falsas(self):
        # Lo que lee PowerShell 5.1 con el BOM es el texto UTF-8 tal cual: la
        # raya larga sigue siendo raya, no una comilla.
        texto = (TOOLS / "EXPLORAR_RIPS_ADRES.ps1").read_bytes()[len(BOM) :].decode("utf-8")
        for _n, renglon in _codigo_sin_comentarios(texto):
            assert not any(c in COMILLAS_DE_POWERSHELL for c in renglon), renglon
