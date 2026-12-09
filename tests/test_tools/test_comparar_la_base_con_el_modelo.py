"""`tools/comparar_la_base_con_el_modelo.py` (Fase 4.1 de la auditoría, 08-12-2026).

Al arrancar, el motor sella la base del PC en la migración base: anota que ya tiene
todo lo del modelo. La herramienta lo comprueba con la base de verdad, sin tocarla.
Aquí se cuida que:

  · una base igual al modelo salga «IGUAL AL MODELO», con 0;
  · lo que falta (una columna o un índice de expresión) salga en FALTAN, con 1;
  · lo que sobra (las columnas viejas de `usuarios`) salga aparte, sin dar 1;
  · diga si Alembic ya selló la base;
  · no escriba nada: ni sella, ni crea `alembic_version`, ni crea una base que no
    existe (sale con 2).
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

RAIZ = Path(__file__).resolve().parents[2]


def _herramienta():
    ruta = RAIZ / "tools" / "comparar_la_base_con_el_modelo.py"
    spec = importlib.util.spec_from_file_location("comparar_la_base_con_el_modelo", ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def _base_como_el_modelo(ruta: Path):
    from app.database import Base
    import app.models.db  # noqa: F401

    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    return motor


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def test_una_base_igual_al_modelo_sale_igual_y_sin_tocarla(tmp_path, capsys):
    herramienta = _herramienta()
    ruta = tmp_path / "motor.db"
    _base_como_el_modelo(ruta).dispose()
    antes = _huella(ruta)

    codigo = herramienta.main(["--base", str(ruta)])

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert "VEREDICTO: IGUAL AL MODELO" in salida
    assert "No falta nada" in salida
    assert "todavía NO está sellada" in salida
    # 09-12-2026: si el motor no se reinició, el comparador dice con qué se reinicia.
    assert "tools\\ACTUALIZAR_PAGINA.cmd" in salida
    assert _huella(ruta) == antes, "la base se abre en solo lectura"
    assert "alembic_version" not in inspect(create_engine(f"sqlite:///{ruta}")).get_table_names()


def test_lo_que_falta_sale_en_faltan_y_da_uno(tmp_path, capsys):
    herramienta = _herramienta()
    ruta = tmp_path / "motor.db"
    motor = _base_como_el_modelo(ruta)
    with motor.begin() as c:
        c.execute(text("DROP INDEX ix_historial_factura_norm"))
        c.execute(text("ALTER TABLE usuarios DROP COLUMN vacaciones_motivo"))
    motor.dispose()

    codigo = herramienta.main(["--base", str(ruta)])

    salida = capsys.readouterr().out
    assert codigo == 1
    assert "la columna usuarios.vacaciones_motivo" in salida
    assert "el índice ix_historial_factura_norm (historial)" in salida
    assert "VEREDICTO: FALTAN COSAS EN LA BASE" in salida


def test_las_columnas_viejas_sobran_pero_no_dan_uno(tmp_path, capsys):
    """Así está la base del PC: el arranque le agregaba `usuarios.workload` y
    `usuarios.nota_workflow` aunque el modelo ya no las tenía."""
    herramienta = _herramienta()
    ruta = tmp_path / "motor.db"
    motor = _base_como_el_modelo(ruta)
    with motor.begin() as c:
        c.execute(text("ALTER TABLE usuarios ADD COLUMN workload INTEGER DEFAULT 100"))
        c.execute(text("ALTER TABLE usuarios ADD COLUMN nota_workflow TEXT"))
    motor.dispose()

    codigo = herramienta.main(["--base", str(ruta)])

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert "la columna usuarios.workload" in salida
    assert "la columna usuarios.nota_workflow" in salida
    assert "no estorban" in salida
    assert "VEREDICTO: IGUAL AL MODELO" in salida


def test_dice_cuando_la_base_ya_esta_sellada(tmp_path, capsys):
    from app.arranque.esquema_alembic import poner_la_base_al_dia, revision_mas_nueva

    herramienta = _herramienta()
    ruta = tmp_path / "motor.db"
    motor = _base_como_el_modelo(ruta)
    poner_la_base_al_dia(motor)
    motor.dispose()

    assert herramienta.main(["--base", str(ruta)]) == 0
    assert f"sellada y al día ({revision_mas_nueva()})" in capsys.readouterr().out


def test_una_base_que_no_existe_no_se_crea(tmp_path, capsys):
    herramienta = _herramienta()
    ruta = tmp_path / "no_existe.db"

    assert herramienta.main(["--base", str(ruta)]) == 2
    assert "[ERROR]" in capsys.readouterr().out
    assert not ruta.exists()


def test_sin_base_explicita_usa_la_del_motor(monkeypatch):
    herramienta = _herramienta()
    import linea_base_glosas as lb

    monkeypatch.setattr(lb, "url_de_la_base", lambda: "sqlite:///la-del-motor.db")
    assert herramienta._url_del_motor() == "sqlite:///la-del-motor.db"


@pytest.mark.parametrize("nombre", ["COMPARAR_LA_BASE.cmd"])
def test_el_lanzador_es_de_sesion_normal_y_crlf(nombre):
    crudo = (RAIZ / "tools" / nombre).read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\comparar_la_base_con_el_modelo.py %*" in texto
