"""Lo que el motor guarda en disco para no perderlo al reiniciar avisa si no lo pudo guardar.

POR QUÉ EXISTE (28-11-2026, los errores callados que quedaban en la lista de la guardia,
`tests/test_calidad/test_sin_errores_tragados.py`). Dos guardados se callaban:

- el resultado del análisis (`resultados_analisis`): seguía en memoria, pero se perdía si
  el motor se reiniciaba, y nadie se enteraba;
- cómo va el informe de radicación de Y: (`informe_radicacion_y`): igual.

Ahora cada uno deja una línea de aviso en el registro, con su etiqueta, y el motor sigue.
"""

from __future__ import annotations

from app.services import informe_radicacion_y as iry
from app.services import resultados_analisis as ra


def _ruta_imposible(tmp_path):
    """Una ruta cuya carpeta es un archivo: no se puede crear ni escribir."""
    estorbo = tmp_path / "soy_un_archivo"
    estorbo.write_text("x", encoding="utf-8")
    return estorbo / "adentro" / "guardado.json"


def test_el_resultado_del_analisis_que_no_se_guarda_avisa(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(ra, "_archivo", lambda trace_id: _ruta_imposible(tmp_path))
    monkeypatch.setattr(ra, "_purgar_disco", lambda: None)
    caplog.set_level("WARNING")
    ra._guardar_en_disco("traza-1", {"estado": "terminado"})  # no se cae
    assert "[ANALISIS] No pude guardar en disco el resultado del análisis" in caplog.text


def test_el_estado_del_informe_que_no_se_guarda_avisa(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(iry, "_ruta_estado", lambda: _ruta_imposible(tmp_path))
    caplog.set_level("WARNING")
    iry._guardar_estado()  # no se cae
    assert "[INFORME-Y] No pude guardar en disco cómo va el informe" in caplog.text


def test_cuando_si_se_guarda_no_avisa(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(ra, "_archivo", lambda trace_id: tmp_path / "bien" / "r.json")
    monkeypatch.setattr(ra, "_purgar_disco", lambda: None)
    caplog.set_level("WARNING")
    ra._guardar_en_disco("traza-2", {"estado": "terminado"})
    assert (tmp_path / "bien" / "r.json").is_file()
    assert "[ANALISIS]" not in caplog.text
