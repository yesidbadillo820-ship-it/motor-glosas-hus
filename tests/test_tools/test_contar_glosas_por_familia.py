"""La herramienta de la fase 0 del plan sin IA de pago (30-09-2026).

`tools/contar_glosas_por_familia.py` dice dónde está el volumen y la plata
de las glosas —por familia, entidad y quién escribió el escrito— para
escoger por qué familia empezar el generador sin IA. Solo cuenta y suma:
ningún dato del paciente sale del PC.
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import contar_glosas_por_familia as cgf  # noqa: E402


class TestLosGrupos:
    @pytest.mark.parametrize(
        "codigo, esperado",
        [
            ("TA0801", "TA"),
            ("cl0101", "CL"),
            (" SO0601", "SO"),
            ("", "SIN CÓDIGO"),
            (None, "SIN CÓDIGO"),
            ("RATIFICADA", "SIN CÓDIGO"),
        ],
    )
    def test_familia(self, codigo, esperado):
        assert cgf.familia(codigo) == esperado

    @pytest.mark.parametrize(
        "modelo, esperado",
        [
            ("groq/openai/gpt-oss-120b", "Groq"),
            ("claude-sonnet-5", "Anthropic"),
            ("gemini-2.5-flash", "Gemini"),
            ("texto_fijo", "Sin IA (texto fijo o plantilla)"),
            ("plantilla", "Sin IA (texto fijo o plantilla)"),
            ("directo_auditor", "Sin IA (texto fijo o plantilla)"),
            ("desconocido", "Sin dato"),
            (None, "Sin dato"),
        ],
    )
    def test_quien_escribio(self, modelo, esperado):
        assert cgf.quien_escribio(modelo) == esperado


def test_cuenta_y_suma_por_grupo():
    filas = [
        ("TA0801", "FAMISANAR EPS", 96000, "groq/openai/gpt-oss-120b"),
        ("TA5801", "famisanar eps", 4000, "texto_fijo"),
        ("SO0101", "DISPENSARIO MEDICO", 384000, "groq/openai/gpt-oss-120b"),
        ("", None, None, None),
    ]
    r = cgf.resumir(filas)
    assert r["familia"]["TA"] == [2, 100000.0]
    assert r["familia"]["SO"] == [1, 384000.0]
    assert r["familia"]["SIN CÓDIGO"] == [1, 0.0]
    # La misma entidad escrita distinto cuenta una vez.
    assert r["entidad"]["FAMISANAR EPS"] == [2, 100000.0]
    assert r["entidad"]["SIN ENTIDAD"] == [1, 0.0]
    assert r["quien"]["Groq"] == [2, 480000.0]
    assert r["quien"]["Sin IA (texto fijo o plantilla)"] == [1, 4000.0]


def test_corre_contra_la_base_y_no_saca_datos_del_paciente(tmp_path, monkeypatch, capsys):
    """De punta a punta con una base SQLite de prueba, como en el PC."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import app.database as database
    from app.database import Base
    from app.models.db import GlosaRecord

    eng = create_engine(f"sqlite:///{tmp_path / 'motor.db'}")
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)
    s = Sesion()
    ahora = datetime.now(timezone.utc)
    s.add_all(
        [
            GlosaRecord(
                eps="FAMISANAR EPS",
                paciente="PACIENTE DE PRUEBA NO REAL",
                factura="HUS0000999902",
                codigo_glosa="TA0801",
                valor_objetado=96000,
                modelo_ia="groq/openai/gpt-oss-120b",
                creado_en=ahora,
            ),
            GlosaRecord(
                eps="DISPENSARIO MEDICO",
                paciente="PACIENTE DE PRUEBA NO REAL",
                factura="HUS0000999901",
                codigo_glosa="CL0101",
                valor_objetado=1380000,
                modelo_ia="texto_fijo",
                creado_en=ahora,
            ),
            GlosaRecord(
                eps="VIEJA EPS",
                codigo_glosa="SO0101",
                valor_objetado=1,
                creado_en=ahora - timedelta(days=200),
            ),
        ]
    )
    s.commit()
    s.close()
    monkeypatch.setattr(database, "SessionLocal", Sesion)
    monkeypatch.setattr(database, "engine", eng)
    monkeypatch.setattr(cgf, "RAIZ", tmp_path)

    assert cgf.main(["--dias", "90"]) == 0
    salida = capsys.readouterr().out
    # Dice qué base leyó, para que se sepa de dónde salen las cifras.
    assert f"Base que se lee: {tmp_path / 'motor.db'}" in salida
    assert "2 conceptos" in salida  # la de hace 200 días no cuenta
    assert "CL" in salida and "TA" in salida and "VIEJA EPS" not in salida
    (archivo,) = (tmp_path / "data" / "conteos").glob("conteo_glosas_*.csv")
    texto = archivo.read_text(encoding="utf-8-sig")
    for dato_del_caso in ("PACIENTE", "HUS0000999901", "HUS0000999902"):
        assert dato_del_caso not in salida and dato_del_caso not in texto
    filas = list(csv.reader(texto.splitlines(), delimiter=";"))
    assert ["familia", "CL", "1", "1380000"] in filas


def test_el_bot_de_doble_clic_dice_con_que_permisos_y_va_con_crlf():
    cmd = RAIZ / "tools" / "CONTAR_GLOSAS_POR_FAMILIA.cmd"
    crudo = cmd.read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\contar_glosas_por_familia.py" in texto


def test_en_una_carpeta_sin_la_base_avisa_y_no_crea_nada(tmp_path, monkeypatch, capsys):
    """30-09-2026: Yesid la corrió desde otra copia del repositorio. Sin la
    base, SQLite habría creado un archivo vacío y contado cero."""
    from sqlalchemy import create_engine

    import app.database as database

    no_existe = tmp_path / "glosas.db"
    monkeypatch.setattr(database, "engine", create_engine(f"sqlite:///{no_existe}"))
    monkeypatch.setattr(cgf, "RAIZ", tmp_path)

    assert cgf.main([]) == 2
    salida = capsys.readouterr().out
    assert "En esta carpeta no está la base del motor" in salida
    assert "C:\\motor-glosas\\repo" in salida
    assert not no_existe.exists()


def test_el_bot_dice_desde_donde_y_como_en_powershell():
    texto = (RAIZ / "tools" / "CONTAR_GLOSAS_POR_FAMILIA.cmd").read_bytes().decode("ascii")
    assert "C:\\motor-glosas\\repo" in texto
    assert ".\\tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd" in texto


def test_una_base_de_0_bytes_tampoco_sirve(tmp_path, monkeypatch, capsys):
    """En el PC hay un glosas.db de 0 bytes al lado de la base buena."""
    from sqlalchemy import create_engine

    import app.database as database

    vacia = tmp_path / "glosas.db"
    vacia.write_bytes(b"")
    monkeypatch.setattr(database, "engine", create_engine(f"sqlite:///{vacia}"))
    monkeypatch.setattr(cgf, "RAIZ", tmp_path)

    assert cgf.main([]) == 2
    assert "En esta carpeta no está la base del motor" in capsys.readouterr().out
