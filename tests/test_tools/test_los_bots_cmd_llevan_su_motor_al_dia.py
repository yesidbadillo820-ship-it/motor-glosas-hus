"""Cada bot de doble clic lleva dentro su motor (.py) al día (28-11-2026).

POR QUÉ EXISTE. Los bots `tools/*.cmd` llevan su motor de Python después del renglón
`#PYSTART#`, porque el auditor copia solo el .cmd al PC. El 28-11 se cambiaron cuatro
.py (las razones de los errores callados) y sus .cmd quedaron con el código viejo. La
batería lo vio en tres. El cuarto, ANEXAR_NOTAS_CREDITO.cmd, no: su prueba se salta en
un equipo sin pypdf. Esta prueba mira todos los bots, sin necesitar nada aparte, y no
deja que un bot nuevo con motor adentro se quede por fuera de la tabla.

Si falla: `python tools/embeber_py_en_cmd.py --escribir` (en el repositorio de trabajo,
no en C:\\motor-glosas\\repo).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import embeber_py_en_cmd as emb  # noqa: E402


@pytest.mark.parametrize("cmd", sorted(emb.PARES))
def test_cada_bot_lleva_su_py_al_dia(cmd):
    texto_cmd = (RAIZ / "tools" / cmd).read_text(encoding="utf-8")
    texto_py = (RAIZ / "tools" / emb.PARES[cmd]).read_text(encoding="utf-8")
    assert emb.embebido(texto_cmd) == texto_py.replace("\r\n", "\n").strip("\n"), (
        f"{cmd} no lleva el {emb.PARES[cmd]} de hoy: python tools/embeber_py_en_cmd.py --escribir"
    )


def test_ningun_bot_con_motor_queda_fuera_de_la_tabla():
    assert emb.sin_tabla() == []


def test_los_que_solo_viven_en_el_cmd_siguen_ahi():
    for cmd in emb.SOLO_DENTRO_DEL_CMD:
        assert emb.MARCA in (RAIZ / "tools" / cmd).read_text(encoding="utf-8")


@pytest.mark.parametrize("cmd", sorted(emb.PARES))
def test_armar_deja_el_bot_igual_byte_por_byte(cmd):
    """Con el bot al día, armarlo otra vez no cambia ni un byte: la parte de arriba (el
    batch) queda intacta, y la de abajo, igual al .py."""
    original = (RAIZ / "tools" / cmd).read_bytes()
    texto_py = (RAIZ / "tools" / emb.PARES[cmd]).read_text(encoding="utf-8")
    assert emb.armar(original, texto_py) == original


def test_escribir_pone_al_dia_y_deja_crlf(tmp_path):
    (tmp_path / "tools").mkdir()
    for cmd, py in emb.PARES.items():
        shutil.copy(RAIZ / "tools" / cmd, tmp_path / "tools" / cmd)
        shutil.copy(RAIZ / "tools" / py, tmp_path / "tools" / py)
    py = tmp_path / "tools" / emb.PARES["BUSCAR_FACTURA.cmd"]
    py.write_text(
        py.read_text(encoding="utf-8") + "\n# renglón nuevo, con tilde\n", encoding="utf-8"
    )
    assert emb.desfasados(tmp_path) == ["BUSCAR_FACTURA.cmd"]
    assert emb.escribir(tmp_path) == ["BUSCAR_FACTURA.cmd"]
    assert emb.desfasados(tmp_path) == []
    crudo = (tmp_path / "tools" / "BUSCAR_FACTURA.cmd").read_bytes()
    assert crudo.count(b"\n") == crudo.count(b"\r\n"), "el bot tiene que quedar con CRLF"
    assert b"# rengl\xc3\xb3n nuevo, con tilde\r\n" in crudo
    # La parte de arriba (el batch) no cambió.
    antes = (RAIZ / "tools" / "BUSCAR_FACTURA.cmd").read_bytes()
    marca = emb.MARCA.encode("ascii")
    assert crudo[: crudo.index(marca)] == antes[: antes.index(marca)]


def test_el_comando_solo_lee_si_no_se_le_pide(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(emb, "desfasados", lambda raiz=None: ["UNIR_PDFS.cmd"])
    monkeypatch.setattr(emb, "sin_tabla", lambda raiz=None: [])
    llamado = []
    monkeypatch.setattr(emb, "escribir", lambda *a, **k: llamado.append(1) or [])
    assert emb.main([]) == 1
    assert "Solo se leyó" in capsys.readouterr().out and not llamado
