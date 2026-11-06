"""Tests del backup automático de SQLite + pragmas (migración a volumen Fly).

Importante: NO se recarga app.database (eso rompería la identidad de
Base.metadata y contaminaría el resto de la suite). En su lugar:
  • los PRAGMAs se prueban con la función pública registrar_pragmas_sqlite
    sobre un engine aislado;
  • el backup se prueba monkeypatcheando _ruta_sqlite a una DB temporal.
"""

from __future__ import annotations

import glob
import os
import sqlite3

import pytest
from sqlalchemy import create_engine, text


# ── PRAGMAs sobre engine aislado ─────────────────────────────────────
def test_registrar_pragmas_aplica_wal(tmp_path):
    from app.database import registrar_pragmas_sqlite

    ruta = tmp_path / "x.db"
    eng = create_engine(f"sqlite:///{ruta}", connect_args={"check_same_thread": False})
    registrar_pragmas_sqlite(eng)
    with eng.connect() as c:
        assert c.execute(text("PRAGMA journal_mode")).scalar().lower() == "wal"
        assert c.execute(text("PRAGMA busy_timeout")).scalar() == 30000
        assert c.execute(text("PRAGMA foreign_keys")).scalar() == 1
    eng.dispose()


# ── Backup ───────────────────────────────────────────────────────────
@pytest.fixture
def db_temporal(tmp_path, monkeypatch):
    """Crea una DB SQLite temporal con una tabla y apunta _ruta_sqlite a ella."""
    ruta = tmp_path / "prod.db"
    conn = sqlite3.connect(ruta)
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO t (v) VALUES ('hola')")
    conn.commit()
    conn.close()
    import app.services.backup_sqlite as bk

    monkeypatch.setattr(bk, "_ruta_sqlite", lambda: str(ruta))
    return bk, ruta


def test_crear_backup_genera_archivo(db_temporal):
    bk, ruta = db_temporal
    r = bk.crear_backup(retener=5)
    assert "ruta" in r, f"backup no se creó: {r}"
    assert os.path.exists(r["ruta"])
    dir_bk = os.path.join(os.path.dirname(str(ruta)), "backups")
    assert len(glob.glob(os.path.join(dir_bk, "*.db"))) == 1
    # El backup es una copia consistente y legible
    c = sqlite3.connect(r["ruta"])
    assert c.execute("SELECT v FROM t").fetchone()[0] == "hola"
    c.close()


def test_rotacion_conserva_solo_n(db_temporal):
    import time

    bk, ruta = db_temporal
    for _ in range(4):
        bk.crear_backup(retener=2)
        time.sleep(1.05)  # timestamps distintos (resolución de 1s)
    dir_bk = os.path.join(os.path.dirname(str(ruta)), "backups")
    assert len(glob.glob(os.path.join(dir_bk, "*.db"))) == 2


def test_backup_noop_si_no_sqlite(monkeypatch):
    """Si la DB no es SQLite de archivo, el backup es no-op (no revienta)."""
    import app.services.backup_sqlite as bk

    monkeypatch.setattr(bk, "_ruta_sqlite", lambda: None)
    r = bk.crear_backup()
    assert "skip" in r


# ── Cuántas se quedan junto a la base (Yesid, 20-10-2026: «si» a 3) ──
def _viejas(dir_bk, n):
    """Copias diarias de enero, más viejas que la que se hace hoy."""
    os.makedirs(dir_bk, exist_ok=True)
    nombres = [f"motorglosas-202601{d:02d}-030000.db" for d in range(1, n + 1)]
    for nombre in nombres:
        with open(os.path.join(dir_bk, nombre), "wb") as f:
            f.write(b"x")
    return nombres


def _diarias(dir_bk):
    return sorted(f for f in os.listdir(dir_bk) if f.startswith("motorglosas-2"))


def test_por_defecto_se_quedan_las_3_mas_recientes(db_temporal, monkeypatch):
    bk, ruta = db_temporal
    monkeypatch.delenv("BACKUPS_CONSERVAR", raising=False)
    dir_bk = os.path.join(os.path.dirname(str(ruta)), "backups")
    _viejas(dir_bk, 5)
    r = bk.crear_backup()
    quedan = _diarias(dir_bk)
    assert len(quedan) == 3 and r["borrados"] == 3
    assert os.path.basename(r["ruta"]) in quedan  # la de hoy nunca se va
    assert "motorglosas-20260105-030000.db" in quedan
    assert "motorglosas-20260101-030000.db" not in quedan


def test_la_copia_antes_de_fusionar_ni_se_borra_ni_ocupa_cupo(db_temporal):
    """En el PC del motor está `motorglosas-antes-fusion-20260813-094858.db`.
    Por nombre quedaba primera: con 3 cupos, se habría comido uno."""
    bk, ruta = db_temporal
    dir_bk = os.path.join(os.path.dirname(str(ruta)), "backups")
    _viejas(dir_bk, 4)
    especial = os.path.join(dir_bk, "motorglosas-antes-fusion-20260813-094858.db")
    otro = os.path.join(dir_bk, "notas del auditor.txt")
    for f in (especial, otro):
        with open(f, "wb") as h:
            h.write(b"x")
    bk.crear_backup(retener=3)
    assert os.path.exists(especial) and os.path.exists(otro)
    assert len(_diarias(dir_bk)) == 3


@pytest.mark.parametrize(
    "valor, esperado",
    [("5", 5), ("1", 1), ("0", 1), ("-2", 1), ("tres", 3), ("", 3)],
)
def test_otra_instalacion_lo_cambia_con_la_variable(monkeypatch, valor, esperado):
    import app.services.backup_sqlite as bk

    monkeypatch.setenv("BACKUPS_CONSERVAR", valor)
    assert bk._cuantas_conservar() == esperado


def test_retener_cero_no_borra_la_que_se_acaba_de_hacer(db_temporal):
    bk, ruta = db_temporal
    dir_bk = os.path.join(os.path.dirname(str(ruta)), "backups")
    _viejas(dir_bk, 2)
    r = bk.crear_backup(retener=0)
    assert _diarias(dir_bk) == [os.path.basename(r["ruta"])]


# ── BACKUPS_DIR: los respaldos nacen en otro disco ───────────────────
# Lo pidió Yesid el 06-11-2026 («sí, que los respaldos nazcan en D:»), con el
# disco C: del PC de cartera en 5,74 GB libres de 110 GB.


def test_sin_la_variable_nacen_donde_siempre(db_temporal, monkeypatch):
    bk, ruta = db_temporal
    monkeypatch.delenv("BACKUPS_DIR", raising=False)
    r = bk.crear_backup(retener=5)
    assert os.path.dirname(r["ruta"]) == os.path.join(os.path.dirname(str(ruta)), "backups")


def test_con_la_variable_nacen_en_el_otro_disco(db_temporal, monkeypatch, tmp_path):
    bk, ruta = db_temporal
    otro = tmp_path / "otro_disco" / "RESPALDOS MOTOR"
    monkeypatch.setenv("BACKUPS_DIR", str(otro))
    r = bk.crear_backup(retener=5)
    assert os.path.dirname(r["ruta"]) == str(otro)
    assert not os.path.exists(os.path.join(os.path.dirname(str(ruta)), "backups"))
    # Y sigue siendo una copia legible de la base.
    c = sqlite3.connect(r["ruta"])
    assert c.execute("SELECT v FROM t").fetchone()[0] == "hola"
    c.close()


def test_la_carpeta_se_crea_sola_si_no_existe(db_temporal, monkeypatch, tmp_path):
    bk, _ = db_temporal
    otro = tmp_path / "no" / "existe" / "todavia"
    monkeypatch.setenv("BACKUPS_DIR", str(otro))
    assert "ruta" in bk.crear_backup(retener=5)
    assert otro.is_dir()


def test_si_el_otro_disco_no_responde_igual_se_respalda(db_temporal, monkeypatch, caplog):
    """El disco desconectado no puede dejar al hospital sin respaldo.

    Un respaldo que se detiene en silencio es peor que uno que ocupa espacio:
    se vuelve a la carpeta de siempre y se dice en el registro.
    """
    bk, ruta = db_temporal
    monkeypatch.setenv("BACKUPS_DIR", str(ruta.parent / "destino"))

    def no_se_puede(*_a, **_k):
        raise OSError("el disco no responde")

    monkeypatch.setattr(bk.os, "makedirs", no_se_puede)
    carpeta, aviso = bk._dir_backups(str(ruta))
    assert carpeta == os.path.join(os.path.dirname(str(ruta)), "backups")
    assert aviso is not None and "no se puede escribir" in aviso


def test_la_variable_vacia_o_con_comillas_no_estorba(db_temporal, monkeypatch, tmp_path):
    """En Windows la ruta suele pegarse con comillas: no deben llegar al disco."""
    bk, ruta = db_temporal
    por_defecto = os.path.join(os.path.dirname(str(ruta)), "backups")
    for valor in ("", "   "):
        monkeypatch.setenv("BACKUPS_DIR", valor)
        assert bk._dir_backups(str(ruta)) == (por_defecto, None)
    otro = tmp_path / "con comillas"
    monkeypatch.setenv("BACKUPS_DIR", f'"{otro}"')
    carpeta, aviso = bk._dir_backups(str(ruta))
    assert (carpeta, aviso) == (str(otro), None)


def test_la_rotacion_corre_en_la_carpeta_nueva(db_temporal, monkeypatch, tmp_path):
    """Si se conservan 2, se conservan 2 allá, no acá."""
    bk, ruta = db_temporal
    otro = tmp_path / "otro_disco"
    monkeypatch.setenv("BACKUPS_DIR", str(otro))
    for _ in range(4):
        bk.crear_backup(retener=2)
    assert len(glob.glob(os.path.join(str(otro), "motorglosas-*.db"))) <= 2


def test_el_registro_dice_en_que_carpeta_quedo(db_temporal, monkeypatch, tmp_path, caplog):
    """Mandamiento 10: cada entrega se puede rastrear hasta su fuente."""
    import logging

    bk, _ = db_temporal
    otro = tmp_path / "otro_disco"
    monkeypatch.setenv("BACKUPS_DIR", str(otro))
    with caplog.at_level(logging.INFO):
        bk.crear_backup(retener=5)
    assert f"carpeta={otro}" in caplog.text
