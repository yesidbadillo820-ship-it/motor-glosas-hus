"""Cuando el Ministerio valida una nota varias veces, manda la MÁS NUEVA.

09-11-2026, acta 910 del Dispensario. SISTEMAS revalidó las cinco notas de
octubre el 05-11 y el 09-11, y el robot seguía diciendo CUV_RECHAZADO con el
timeout del 30-10. La causa: el nombre del archivo lleva la fecha DÍA-MES-AÑO
(`ResultadosDoker_HUS523846_051126122828000.json`), y se ordenaba por nombre.
«301026…» (30-10) queda «después» de «051126…» (05-11), así que ganaba la vieja.

Eso pasaba en cuatro sitios:
  - el veredicto del CUV (`verificar_cuv_notas._resultados_json`);
  - el CUV que se copia al paquete (`notas_acta_dispensario.cuv_de_la_nota`) —
    el peor, porque el SIMED acepta un CUV rechazado y deja la nota mal
    radicada (DS-23);
  - el consolidador viejo (`consolidar_carpetas_notas.buscar_json_origen`),
    que tomaba la primera que diera el disco;
  - el bot de renombrar (`renombrar_rips_cuv._mas_nueva`), que comparaba el
    número tal cual.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import consolidar_carpetas_notas as ccn  # noqa: E402
import notas_acta_dispensario as nad  # noqa: E402
import renombrar_rips_cuv as rrc  # noqa: E402
import verificar_cuv_notas as vcn  # noqa: E402

#: El caso real: el timeout del 30-10 y la revalidación del 05-11.
VIEJA = "ResultadosDoker_HUS523846_301026082428000.json"
NUEVA = "ResultadosDoker_HUS523846_051126122828000.json"


def _validacion(carpeta: Path, nombre: str, ok: bool) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / nombre
    datos = {
        "ResultState": ok,
        "NumFactura": "HUS523846",
        "CodigoUnicoValidacion": "c" * 96 if ok else None,
        "ResultadosValidacion": []
        if ok
        else [
            {
                "Clase": "RECHAZADO",
                "Codigo": "RVG01",
                "Descripcion": "Los RIPS no cumplen con la estructura establecida.",
                "Observaciones": "Execution Timeout Expired.",
            }
        ],
    }
    p.write_text(json.dumps(datos), encoding="utf-8")
    return p


# ─── La fecha sale del nombre, día-mes-año ───────────────────────────────────


def test_la_marca_del_nombre_es_dia_mes_anio():
    """El archivo real que subió Yesid: su FechaRadicacion dice 13:47:42 UTC."""
    p = Path("ResultadosDoker_HUS576137_141026084742091.json")
    assert vcn.fecha_de_la_validacion(p) == datetime(2026, 10, 14, 8, 47, 42)


def test_el_caso_real_gana_la_del_cinco_de_noviembre():
    gana = vcn.la_validacion_mas_nueva([Path(VIEJA), Path(NUEVA)])
    assert gana == Path(NUEVA)


def test_ordenar_por_nombre_era_justo_el_error():
    """Deja escrito por qué no se puede volver a ordenar por nombre."""
    assert sorted([VIEJA, NUEVA])[-1] == VIEJA, "por nombre, la vieja parece la última"


def test_si_el_nombre_no_trae_marca_se_usa_la_fecha_del_archivo(tmp_path):
    vieja = tmp_path / "ResultadosDoker_sin_marca_a.json"
    nueva = tmp_path / "ResultadosDoker_sin_marca_b.json"
    vieja.write_text("{}")
    nueva.write_text("{}")
    antes = time.time() - 86400
    os.utime(vieja, (antes, antes))
    assert vcn.la_validacion_mas_nueva([nueva, vieja]) == nueva


def test_una_marca_que_no_es_fecha_no_revienta(tmp_path):
    p = tmp_path / "ResultadosDoker_HUS1_999999999999.json"
    p.write_text("{}")
    assert isinstance(vcn.fecha_de_la_validacion(p), datetime)


def test_sin_validaciones_no_hay_ganadora():
    assert vcn.la_validacion_mas_nueva([]) is None


# ─── El veredicto del CUV ────────────────────────────────────────────────────


def test_el_veredicto_lee_la_revalidacion_y_no_el_timeout(tmp_path):
    _validacion(tmp_path / "RIPS", VIEJA, ok=False)
    _validacion(tmp_path / "RIPS", NUEVA, ok=True)
    datos = vcn._resultados_json(tmp_path)
    assert datos is not None and datos["ResultState"] is True


def test_si_la_nueva_tambien_fallo_dice_rechazada(tmp_path):
    """El arreglo no inventa un OK: si la revalidación también falló, falló."""
    _validacion(tmp_path / "RIPS", VIEJA, ok=True)
    _validacion(tmp_path / "RIPS", NUEVA, ok=False)
    assert vcn._resultados_json(tmp_path)["ResultState"] is False


# ─── El CUV que se copia al paquete ──────────────────────────────────────────


def test_el_paquete_del_acta_lleva_el_cuv_nuevo(tmp_path):
    _validacion(tmp_path / "RIPS", VIEJA, ok=False)
    nueva = _validacion(tmp_path / "RIPS", NUEVA, ok=True)
    assert nad.cuv_de_la_nota(tmp_path) == nueva


def test_el_consolidador_viejo_tambien_lleva_el_nuevo(tmp_path):
    _validacion(tmp_path / "RIPS", VIEJA, ok=False)
    nueva = _validacion(tmp_path / "RIPS", NUEVA, ok=True)
    assert ccn.buscar_json_origen(tmp_path) == nueva


def test_el_consolidador_sin_carpeta_rips_no_encuentra_nada(tmp_path):
    assert ccn.buscar_json_origen(tmp_path) is None


# ─── El bot de renombrar, que va suelto con su propia copia de la regla ──────


def test_el_bot_de_renombrar_escoge_la_del_cinco_de_noviembre():
    gana, _ = rrc._mas_nueva([(Path(VIEJA), "301026082428000"), (Path(NUEVA), "051126122828000")])
    assert gana == Path(NUEVA)


def test_las_dos_copias_de_la_regla_dicen_lo_mismo():
    """`renombrar_rips_cuv` repite la regla porque se usa sin el repositorio:
    esta prueba vigila que nunca se separen."""
    marcas = [
        "301026082428000",
        "051126122828000",
        "091126092301000",
        "311225235959999",
        "010126000000000",
        "141026084742091",
    ]
    por_bot = sorted(marcas, key=rrc._fecha_de_la_marca)
    por_verificador = sorted(
        marcas,
        key=lambda m: vcn.fecha_de_la_validacion(Path(f"ResultadosDoker_HUS1_{m}.json")),
    )
    assert por_bot == por_verificador
