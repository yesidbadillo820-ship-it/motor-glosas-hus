"""F7 · probar un respaldo de la base del motor (plan único, 02-12-2026).

El plan: «Un campo a la vez, con respaldo probado antes de empezar […]. Si no hay respaldo
probado, no empiezas.» Lo que se cuida:
  · una copia sacada como la saca el motor (la API de copia de SQLite) da PROBADO;
  · si la base creció después de la copia, se dice y no se da por probado;
  · una copia dañada, o sin una tabla, o con renglones que la base no tiene, NO SIRVE;
  · la copia y la base quedan iguales: el programa no escribe;
  · sin la copia, o con la base misma como copia, se dice en claro.
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_respaldo as pr  # noqa: E402


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


@pytest.fixture
def base(tmp_path) -> Path:
    ruta = tmp_path / "motor.db"
    con = sqlite3.connect(ruta)
    con.execute("CREATE TABLE historial (id INTEGER PRIMARY KEY, factura TEXT)")
    con.execute("CREATE TABLE uso_rutas (id INTEGER PRIMARY KEY, veces INTEGER)")
    con.executemany("INSERT INTO historial (factura) VALUES (?)", [(f"F{i}",) for i in range(50)])
    con.execute("INSERT INTO uso_rutas (veces) VALUES (3)")
    con.commit()
    con.close()
    return ruta


def _copiar(base: Path, destino: Path) -> Path:
    """Como la saca el motor (app/services/backup_sqlite.py): la API de copia de SQLite."""
    origen, dest = sqlite3.connect(base), sqlite3.connect(destino)
    try:
        origen.backup(dest)
    finally:
        dest.close()
        origen.close()
    return destino


def _main(copia: Path, base: Path) -> int:
    return pr.main(["--copia", str(copia)], url=f"sqlite:///{base.as_posix()}")


def test_una_copia_del_motor_queda_probada_y_nada_cambia(base, tmp_path, capsys):
    copia = _copiar(base, tmp_path / "motorglosas-20261202-030000.db")
    antes = (_huella(base), _huella(copia))
    assert _main(copia, base) == pr.SALE_PROBADO
    salida = capsys.readouterr().out
    assert "PROBADO" in salida and "sana" in salida
    assert "Tablas: 2 en la copia y 2 en la base" in salida
    assert (_huella(base), _huella(copia)) == antes


def test_si_la_base_crecio_despues_de_la_copia_no_se_da_por_probado(base, tmp_path, capsys):
    copia = _copiar(base, tmp_path / "copia.db")
    con = sqlite3.connect(base)
    con.execute("INSERT INTO historial (factura) VALUES ('NUEVA')")
    con.commit()
    con.close()
    assert _main(copia, base) == pr.SALE_LA_BASE_CAMBIO
    salida = capsys.readouterr().out
    assert "historial: copia 50 · base 51" in salida
    assert "PROBADO" not in salida


def test_una_copia_danada_no_sirve(base, tmp_path, capsys):
    copia = _copiar(base, tmp_path / "copia.db")
    datos = bytearray(copia.read_bytes())
    datos[0:16] = b"esto no es sqlit"  # la cabecera del archivo, dañada
    copia.write_bytes(bytes(datos))
    assert _main(copia, base) == pr.SALE_NO_SIRVE
    assert "NO sirve" in capsys.readouterr().out


def test_una_copia_danada_por_dentro_no_sirve_aunque_los_conteos_cuadren(tmp_path, capsys):
    """El daño que no se ve contando: un índice roto. Los renglones dan iguales, y aun
    así la copia no sirve; solo la revisión completa de SQLite lo encuentra."""
    base = tmp_path / "motor_con_indice.db"
    con = sqlite3.connect(base)
    con.execute("CREATE TABLE historial (id INTEGER PRIMARY KEY, factura TEXT)")
    con.execute("CREATE INDEX ix_factura ON historial(factura)")
    con.executemany("INSERT INTO historial (factura) VALUES (?)", [(f"F{i}",) for i in range(50)])
    con.commit()
    pagina = con.execute("PRAGMA page_size").fetchone()[0]
    raiz = con.execute("SELECT rootpage FROM sqlite_master WHERE name='ix_factura'").fetchone()[0]
    con.close()
    copia = _copiar(base, tmp_path / "copia.db")
    datos = bytearray(copia.read_bytes())
    inicio = (raiz - 1) * pagina + 8  # los punteros de las celdas del índice
    datos[inicio : inicio + 40] = b"\xff" * 40
    copia.write_bytes(bytes(datos))

    prueba = pr.probar(copia, base)
    assert not prueba.sana and prueba.problemas_de_sqlite
    assert prueba.veredicto() == pr.SALE_NO_SIRVE
    assert _main(copia, base) == pr.SALE_NO_SIRVE
    assert "NO sirve" in capsys.readouterr().out


class _ConexionDeMentira:
    def __init__(self, filas: list[str]):
        self.filas = filas

    def execute(self, sql: str):
        assert sql == "PRAGMA integrity_check"
        return iter([(f,) for f in self.filas])


def test_lo_que_sqlite_encuentra_mal_no_se_calla():
    """Con un daño así, SQLite a veces lanza el error y a veces lo devuelve en renglones.
    Los dos caminos tienen que terminar en «no sirve»: este cuida el de los renglones."""
    assert pr.revisar(_ConexionDeMentira(["ok"])) == []
    malos = ["*** in database main ***", "row 1 missing from index ix_factura"]
    assert pr.revisar(_ConexionDeMentira(malos)) == malos


def test_una_copia_sin_una_tabla_o_con_renglones_de_mas_no_sirve(base, tmp_path):
    sin_tabla = _copiar(base, tmp_path / "sin_tabla.db")
    con = sqlite3.connect(sin_tabla)
    con.execute("DROP TABLE uso_rutas")
    con.commit()
    con.close()
    assert _main(sin_tabla, base) == pr.SALE_NO_SIRVE

    de_mas = _copiar(base, tmp_path / "de_mas.db")
    con = sqlite3.connect(de_mas)
    con.execute("INSERT INTO historial (factura) VALUES ('QUE LA BASE NO TIENE')")
    con.commit()
    con.close()
    prueba = pr.probar(de_mas, base)
    assert prueba.de_mas_en_la_copia == ["historial"]
    assert prueba.veredicto() == pr.SALE_NO_SIRVE


def test_sin_la_copia_o_con_la_base_como_copia_lo_dice(base, tmp_path, capsys):
    assert _main(tmp_path / "no_existe.db", base) == pr.SALE_SIN_ARCHIVO
    assert _main(base, base) == pr.SALE_NO_SIRVE
    salida = capsys.readouterr().out
    assert "No está la copia" in salida
    assert "el mismo archivo" in salida
