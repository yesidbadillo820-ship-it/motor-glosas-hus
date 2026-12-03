"""El medidor de errores tragados (A1 del plan del fin de semana, 27-11-2026).

`tools/radiografia_errores.py` lista, con archivo y línea, los `except` que atrapan un
error y no hacen nada que se vea. Se lee con `ast`: un `pass` de un `if` no cuenta.
"""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radiografia_errores as rx  # noqa: E402

CODIGO = """
import logging
logger = logging.getLogger(__name__)


def subir_el_pdf(pagina):
    try:
        pagina.subir()
    except Exception:
        pass


def actualizar_estado(glosa):
    for x in glosa:
        try:
            x.cambiar()
        except ValueError:
            continue


def calcular_valor(a):
    try:
        return int(a)
    except Exception:
        "si no se puede, cero"


def cerrar_archivo(f):
    try:
        f.close()
    except OSError:
        ...


def con_aviso(a):
    try:
        return int(a)
    except Exception as e:
        logger.warning(f"no se pudo: {e}")
        return 0


def un_if(a):
    if a:
        pass
    return a
"""


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "app").mkdir()
    (tmp_path / "tools").mkdir()
    (tmp_path / "app" / "modulo.py").write_text(CODIGO, encoding="utf-8")
    (tmp_path / "tools" / "vacio.py").write_text("x = 1\n", encoding="utf-8")
    return tmp_path


def test_cuenta_solo_los_except_que_callan(tmp_path):
    hallados = rx.radiografia(_repo(tmp_path))
    assert [(t.funcion, t.cuerpo) for t in hallados] == [
        ("subir_el_pdf", "pass"),
        ("actualizar_estado", "continue"),
        ("calcular_valor", "..."),
        ("cerrar_archivo", "..."),
    ]
    # El que avisa y el `pass` del `if` no cuentan.
    assert all(t.funcion not in ("con_aviso", "un_if") for t in hallados)


def test_la_clase_sale_del_nombre_de_la_funcion(tmp_path):
    clases = {t.funcion: t.clase for t in rx.radiografia(_repo(tmp_path))}
    assert clases == {
        "subir_el_pdf": "radicacion",
        "actualizar_estado": "estado",
        "calcular_valor": "plata",
        "cerrar_archivo": "adorno",
    }


def test_deja_el_csv_con_archivo_linea_y_clase(tmp_path):
    raiz = _repo(tmp_path)
    salida = tmp_path / "artifacts" / "revisar" / "errores_tragados.csv"
    assert rx.main(["--raiz", str(raiz), "--salida", str(salida)]) == 0
    filas = list(csv.DictReader(salida.open(encoding="utf-8")))
    assert len(filas) == 4
    assert filas[0]["archivo"] == "app/modulo.py" and filas[0]["clase"] == "radicacion"
    assert filas[0]["linea"].isdigit() and filas[0]["revisado"] == ""


def test_el_repositorio_entero_en_menos_de_20_segundos_de_procesador():
    # Se mide el tiempo de procesador de la radiografía, no el reloj (02-12-2026). Con el
    # reloj, la prueba medía qué tan ocupado estaba el equipo: en la batería completa,
    # con las demás pruebas y los navegadores en los mismos 4 núcleos, se cayó dos veces
    # ese día (12,4 s y más de 10 s), y sola tardaba de 5 a 6,5 s de procesador.
    # 03-12-2026: el tiempo de procesador también se estira con el equipo lleno (los
    # procesos se pelean la memoria del procesador). Sola gastó de 4,7 a 5,6 s; en la
    # batería completa, 11,4 s, y la batería salió ROJA sin que la radiografía cambiara.
    # El tope de 20 s deja ese margen y sigue atrapando una radiografía el triple de lenta.
    inicio = time.process_time()
    hallados = rx.radiografia(RAIZ)
    assert time.process_time() - inicio < 20
    assert hallados, "el repositorio tiene errores tragados que medir"
    assert {t.clase for t in hallados} <= set(rx.CLASES)


def test_la_razon_se_lee_aunque_el_formateador_parta_el_except(tmp_path):
    """28-11-2026: ruff partió en tres renglones los except con la razón larga, y la razón
    quedó en el renglón del paréntesis. 13 except con su razón contaban como sin revisar."""
    (tmp_path / "app").mkdir()
    (tmp_path / "tools").mkdir()
    (tmp_path / "app" / "partido.py").write_text(
        "def leer_fecha(s):\n"
        "    try:\n"
        "        return int(s)\n"
        "    except (\n"
        "        ValueError\n"
        "    ):  # adorno: se prueba el formato siguiente; si ninguno sirve, devuelve None\n"
        "        pass\n"
        "    return None\n",
        encoding="utf-8",
    )
    (t,) = rx.radiografia(tmp_path)
    assert t.razon == "se prueba el formato siguiente; si ninguno sirve, devuelve None"
