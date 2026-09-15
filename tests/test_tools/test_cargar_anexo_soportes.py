"""El anexo de soportes se carga desde el PDF oficial, no desde la memoria.

15-09-2026. El motor no tiene cargado ningún anexo técnico de soportes, y ese es
el documento que decide una glosa de soportes. Este bot lo carga desde el
listado que arme el área a partir del PDF oficial.

Lo que estas pruebas cuidan es lo de siempre en este repositorio: que **nada se
invente**. Un archivo vacío no carga nada; sin `--aplicar` no se escribe; y lo
que queda guardado es exactamente lo que traía el archivo, ni una línea más.
"""

from __future__ import annotations

import csv
import importlib
import json
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture
def bot():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("cargar_anexo_soportes")
    finally:
        sys.path.remove(str(_TOOLS))


def _csv(tmp_path: Path, filas: list[tuple[str, str]]) -> Path:
    ruta = tmp_path / "anexo.csv"
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["SERVICIO", "SOPORTE"])
        w.writerows(filas)
    return ruta


class TestLoQueSeCargaEsLoQueTraeElArchivo:
    def test_agrupa_los_soportes_por_servicio(self, bot, tmp_path):
        ruta = _csv(
            tmp_path,
            [
                ("internación", "Epicrisis"),
                ("internación", "Factura electrónica de venta"),
                ("urgencias", "Hoja de atención de urgencias"),
            ],
        )
        datos = bot.armar(bot._filas(ruta), "1885-2024-A1", "PDF", "área", "2026-09-16")
        servicios = datos["anexos"]["1885-2024-A1"]["servicios"]
        assert servicios["internación"] == ["Epicrisis", "Factura electrónica de venta"]
        assert servicios["urgencias"] == ["Hoja de atención de urgencias"]

    def test_no_repite_un_soporte_que_venga_dos_veces(self, bot, tmp_path):
        ruta = _csv(tmp_path, [("internación", "Epicrisis"), ("internación", "Epicrisis")])
        datos = bot.armar(bot._filas(ruta), "1885-2024-A1", "", "", "")
        assert datos["anexos"]["1885-2024-A1"]["servicios"]["internación"] == ["Epicrisis"]

    def test_las_filas_a_medias_no_entran(self, bot, tmp_path):
        ruta = _csv(tmp_path, [("internación", "Epicrisis"), ("", "Suelto"), ("urgencias", "")])
        assert bot._filas(ruta) == [("internación", "Epicrisis")]

    def test_deja_constancia_de_donde_salio(self, bot, tmp_path):
        datos = bot.armar(
            [("internación", "Epicrisis")], "1885-2024-A1", "PDF MinSalud", "Yesid", "2026-09-16"
        )
        assert datos["_meta"] == {
            "fuente": "PDF MinSalud",
            "transcrito_por": "Yesid",
            "fecha": "2026-09-16",
        }


class TestNoSeEscribeNadaSinQuerer:
    def test_en_seco_no_guarda(self, bot, tmp_path, monkeypatch):
        import app.services.anexos_soportes as anx

        destino = tmp_path / "anexos_soportes.json"
        monkeypatch.setattr(anx, "_RUTA", str(destino))
        ruta = _csv(tmp_path, [("internación", "Epicrisis")])

        assert bot.main(["--entrada", str(ruta)]) == 0
        assert not destino.exists()

    def test_con_aplicar_si_guarda_y_el_motor_lo_lee(self, bot, tmp_path, monkeypatch):
        import app.services.anexos_soportes as anx

        destino = tmp_path / "anexos_soportes.json"
        monkeypatch.setattr(anx, "_RUTA", str(destino))
        ruta = _csv(tmp_path, [("internación", "Epicrisis"), ("internación", "RIPS")])

        assert bot.main(["--entrada", str(ruta), "--aplicar", "--fuente", "PDF"]) == 0
        assert destino.exists()
        assert anx.hay_algun_anexo_cargado()
        assert anx.soportes_exigidos("internación") == ["Epicrisis", "RIPS"]

    def test_un_archivo_vacio_no_carga_nada(self, bot, tmp_path, monkeypatch):
        import app.services.anexos_soportes as anx

        destino = tmp_path / "anexos_soportes.json"
        monkeypatch.setattr(anx, "_RUTA", str(destino))
        ruta = _csv(tmp_path, [])

        assert bot.main(["--entrada", str(ruta), "--aplicar"]) == 2
        assert not destino.exists(), "un anexo vacío se vería cargado y es peor que ninguno"

    def test_un_archivo_que_no_existe_avisa_y_no_revienta(self, bot, tmp_path):
        assert bot.main(["--entrada", str(tmp_path / "no_existe.csv")]) == 2


class TestElEfectoEnElMotor:
    def test_al_cargarlo_se_levanta_la_prohibicion(self, bot, tmp_path, monkeypatch):
        """Antes de cargarlo, el motor no puede jurar que cumple el anexo.
        Después, sí — porque ya se puede comprobar."""
        import app.services.anexos_soportes as anx
        from app.services.glosa_service import (
            _afirma_cumplir_un_anexo_que_no_se_puede_leer as detectar,
        )

        jura = (
            "LOS RIPS SE ENCUENTRAN INTEGRADOS EN EL EXPEDIENTE, CUMPLIENDO CON EL "
            "ANEXO TÉCNICO 1 DE LA RESOLUCIÓN 2284/2023."
        )
        destino = tmp_path / "anexos_soportes.json"
        monkeypatch.setattr(anx, "_RUTA", str(destino))
        assert detectar(jura), "sin el anexo cargado tiene que frenar"

        bot.main(["--entrada", str(_csv(tmp_path, [("internación", "Epicrisis")])), "--aplicar"])

        assert json.loads(destino.read_text(encoding="utf-8"))["anexos"]
        assert not detectar(jura), "con el anexo cargado ya no hay nada que frenar"
