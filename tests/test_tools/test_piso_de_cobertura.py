"""El piso de cobertura de `glosa_service.py` (Fase 1.3 de la auditoría, 07-12-2026).

Yesid auditó el motor el 07-12-2026. El punto 1.3 de su plan: «Medir cobertura real de
glosa_service.py y fijar un umbral que no baje», y se comprueba así: «El CI falla si la
cobertura del módulo baja». Aquí el CI es el gate, `bash scripts/verificar.sh`: mide el
archivo en la batería y `tools/piso_de_cobertura.py` compara con el piso guardado en
`tests/golden/piso_de_cobertura.json`.

Estas pruebas no corren la cobertura de verdad (eso lo hace el gate): arman una medición
de juguete con la librería de cobertura y comprueban la cuenta, el mensaje y que el piso
solo suba.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import piso_de_cobertura as pc  # noqa: E402


@pytest.fixture
def modulo(tmp_path):
    """Un archivo de diez renglones de código."""
    archivo = tmp_path / "modulo_de_juguete.py"
    archivo.write_text("".join(f"x{i} = {i}\n" for i in range(1, 11)), encoding="utf-8")
    return archivo


def _medicion(tmp_path, modulo, recorridos):
    """Una medición como la que deja la batería, con esos renglones recorridos."""
    from coverage import CoverageData

    datos = CoverageData(basename=str(tmp_path / ".coverage"))
    datos.add_lines({str(modulo): list(recorridos)})
    datos.write()
    return tmp_path / ".coverage"


def _piso(tmp_path, piso, **medido):
    archivo = tmp_path / "piso.json"
    archivo.write_text(
        json.dumps({"piso": piso, "medido": medido or None}, ensure_ascii=False),
        encoding="utf-8",
    )
    return archivo


class TestLaCuenta:
    def test_lee_los_renglones_de_la_medicion(self, tmp_path, modulo):
        medicion = _medicion(tmp_path, modulo, range(1, 10))  # 9 de 10
        m = pc.medir(medicion, str(modulo))
        assert (m.renglones, m.sin_recorrer) == (10, 1)
        assert m.porcentaje == pytest.approx(90.0)

    def test_sin_medicion_no_hay_medida(self, tmp_path, modulo):
        assert pc.medir(tmp_path / "no_existe", str(modulo)) is None

    def test_una_medicion_de_otro_archivo_no_sirve(self, tmp_path, modulo):
        otro = tmp_path / "otro.py"
        otro.write_text("y = 1\n", encoding="utf-8")
        medicion = _medicion(tmp_path, otro, [1])
        assert pc.medir(medicion, str(modulo)) is None

    def test_el_piso_queda_un_poco_por_debajo_de_lo_medido(self):
        """La línea base del 07-12: 1.000 sin recorrer de 8.129 (87,70 %). Menos el
        margen de 0,3 puntos, hacia abajo y con un decimal: 87,3 %."""
        assert pc.piso_para(pc.Medida(renglones=8129, sin_recorrer=1000)) == 87.3


class TestElVeredicto:
    def test_en_el_piso_pasa(self):
        pasa, mensaje = pc.veredicto(pc.Medida(1000, 127), {"piso": 87.3})
        assert pasa and "87,30 %" in mensaje

    def test_debajo_del_piso_no_pasa_y_dice_por_que(self):
        guardado = {
            "piso": 87.3,
            "medido": {"sin_recorrer": 1000, "renglones": 8129, "fecha": "07-12-2026"},
        }
        pasa, mensaje = pc.veredicto(pc.Medida(8129, 1100), guardado)
        assert not pasa
        assert "BAJÓ" in mensaje
        assert "1100 renglones" in mensaje and "eran 1000 de 8129" in mensaje
        assert "escriba la prueba que falta" in mensaje
        assert "no se baja" in mensaje

    def test_si_subio_dice_como_subir_el_piso(self):
        pasa, mensaje = pc.veredicto(pc.Medida(1000, 50), {"piso": 87.3})
        assert pasa
        assert "--subir" in mensaje and "94,70 %" in mensaje  # 95 % menos el margen

    def test_sin_medicion_no_pasa(self):
        pasa, mensaje = pc.veredicto(None, {"piso": 87.3})
        assert not pasa and "No hay medición" in mensaje


class TestElPisoSoloSube:
    def _correr(self, monkeypatch, tmp_path, modulo, recorridos, piso, *args):
        monkeypatch.setattr(pc, "MEDICION", _medicion(tmp_path, modulo, recorridos))
        monkeypatch.setattr(pc, "MODULO", str(modulo))
        archivo = _piso(tmp_path, piso, sin_recorrer=3, renglones=10)
        monkeypatch.setattr(pc, "ARCHIVO_DEL_PISO", archivo)
        monkeypatch.setattr(pc, "_commit", lambda: "abc123")
        return pc.main(list(args)), json.loads(archivo.read_text(encoding="utf-8"))

    def test_sube(self, monkeypatch, tmp_path, modulo):
        salida, guardado = self._correr(
            monkeypatch, tmp_path, modulo, range(1, 11), 70.0, "--subir"
        )
        assert salida == 0
        assert guardado["piso"] == 99.7  # 100 % menos el margen
        assert guardado["medido"]["sin_recorrer"] == 0
        assert guardado["_que_es"].startswith("El piso de cobertura")

    def test_no_baja(self, monkeypatch, tmp_path, modulo):
        salida, guardado = self._correr(monkeypatch, tmp_path, modulo, range(1, 6), 70.0, "--subir")
        assert salida == 0
        assert guardado["piso"] == 70.0, "con 50 % medido, el piso se queda en 70 %"

    def test_el_gate_sale_rojo_si_bajo(self, monkeypatch, tmp_path, modulo, capsys):
        salida, _ = self._correr(monkeypatch, tmp_path, modulo, range(1, 6), 70.0)
        assert salida == 1
        assert "BAJÓ" in capsys.readouterr().out

    def test_el_gate_sigue_si_no_bajo(self, monkeypatch, tmp_path, modulo, capsys):
        salida, _ = self._correr(monkeypatch, tmp_path, modulo, range(1, 9), 70.0)
        assert salida == 0
        assert "Piso: 70,00 %" in capsys.readouterr().out


class TestElPisoGuardado:
    def test_explica_que_es_y_es_de_glosa_service(self):
        g = pc.leer_piso()
        assert g["archivo"] == "app/services/glosa_service.py" == pc.MODULO
        assert "Fase 1.3" in g["_que_es"]

    def test_queda_por_debajo_de_lo_medido(self):
        g = pc.leer_piso()
        assert g["piso"] <= g["medido"]["porcentaje"]
        assert g["piso"] >= 87.3, "la línea base del 07-12-2026 (87,7 %) menos el margen"


class TestElGateLoCorre:
    def test_la_bateria_mide_glosa_service_y_compara_con_el_piso(self):
        """`scripts/verificar.sh` corre la batería midiendo el archivo, y después la
        herramienta. Si alguien quita una de las dos cosas, el piso deja de mirarse."""
        gate = (RAIZ / "scripts" / "verificar.sh").read_text(encoding="utf-8")
        assert "--cov=app.services.glosa_service" in gate
        assert "python3 tools/piso_de_cobertura.py" in gate
        assert gate.index("--cov=app.services.glosa_service") < gate.index(
            "python3 tools/piso_de_cobertura.py"
        )

    def test_el_gate_del_pc_dice_por_que_no_la_mide(self):
        """El gate del PC no mide la cobertura (20 minutos de OpenCode, otras pruebas
        que se saltan en Windows). Lo dice en el mismo archivo, para que nadie crea que
        se olvidó."""
        cmd = (RAIZ / "tools" / "VERIFICAR.cmd").read_text(encoding="utf-8", errors="ignore")
        assert "piso_de_cobertura" in cmd
        assert "--cov" not in cmd
