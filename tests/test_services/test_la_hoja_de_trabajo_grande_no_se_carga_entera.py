"""La hoja de trabajo grande ya no tumba la conciliación con «error 524».

23-10-2026, hoja de trabajo de Yesid («HOJA_DE_TRABAJO_OCT_22_2026.xlsx»):
11 MB, 24 hojas (22 ocultas y pesadas, con tablas dinámicas), 11.239 renglones
de glosa en la hoja visible. Al subirla salía «error 524» porque:

1. Para saber si el archivo era un acta, el motor cargaba el libro ENTERO
   —las 24 hojas, unos 2,2 millones de celdas— solo para buscar «ITEM» en la
   primera. Pasaba de 11 minutos y 2 GB. Ahora se mira en modo de solo lectura
   y solo las hojas visibles (Yesid: «hay que quitar esa hojas que estan
   ocultas solo las que esta visible que es la que necesitamos»).
2. Al escribir el acta, `ws.max_column` (que recorre toda la hoja cada vez que
   se pregunta) se preguntaba por cada renglón nuevo: casi 5 minutos.
3. Cada celda copiaba su letra (caro en openpyxl); ahora se arma una vez por
   letra del modelo.

Con el archivo real: «Ver qué sale» 4 s, «Armar y descargar» 25 s, «Abrir
mesa» 26 s (antes, más de 11 minutos sin terminar y 298 s). El acta sale
idéntica: comparada celda por celda contra la del código anterior, 0
diferencias en 106.881 celdas.
"""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest
from openpyxl.worksheet.worksheet import Worksheet

from app.services import acta_conciliacion_armar as armador
from app.services.acta_conciliacion_excel import _hoja_del_acta_sin_cargar
from tests.test_services.test_acta_un_solo_archivo import SOS, _hoja_de_trabajo, _renglon

RAIZ = Path(__file__).resolve().parents[2]
MODELO = RAIZ / "plantillas" / "ACTA_SINAC_2026.xlsx"


def _con_hojas_ocultas(contenido: bytes, *nombres: str) -> bytes:
    """El mismo libro con hojas OCULTAS de relleno, como el de Yesid."""
    wb = openpyxl.load_workbook(BytesIO(contenido))
    for nombre in nombres:
        ws = wb.create_sheet(nombre)
        ws.append(["FACTURA", "VALOR GLOSA INICIAL", "ITEM"])
        for i in range(50):
            ws.append([f"HUS{i:010d}", 1000 + i, i])
        ws.sheet_state = "hidden"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ══════════════════════════════════════════════════════════════════════════
class TestNoSeCargaElLibroEntero:
    def test_un_libro_que_no_es_acta_nunca_se_carga_completo(self, monkeypatch):
        """La causa del 524: probar «¿es un acta?» cargaba el libro completo."""
        libro = _con_hojas_ocultas(_hoja_de_trabajo(*SOS), "GLOSA INICIAL", "TRAMITES")
        modos: list[bool] = []
        original = openpyxl.load_workbook

        def espia(*args, **kwargs):
            modos.append(bool(kwargs.get("read_only", False)))
            return original(*args, **kwargs)

        monkeypatch.setattr(openpyxl, "load_workbook", espia)
        entrada = armador.preparar_un_archivo(libro, armador.Encabezado())

        assert entrada.forma == armador.FORMA_HOJA_DE_TRABAJO
        assert modos, "no se abrió el libro"
        assert all(modos), "una hoja de trabajo se cargó completa (read_only=False)"

    def test_un_acta_de_verdad_se_sigue_leyendo(self):
        """El atajo no puede perder las actas: un acta armada por el motor se
        vuelve a reconocer como acta."""
        entrada = armador.preparar_un_archivo(_hoja_de_trabajo(*SOS), armador.Encabezado())
        acta = armador.escribir_en_modelo(
            entrada.resultado, MODELO.read_bytes(), armador.Encabezado(numero_acta="900")
        )
        otra = armador.preparar_un_archivo(acta, armador.Encabezado())
        assert otra.forma == armador.FORMA_ACTA
        assert len(otra.resultado.acta.lineas) == len(SOS)


# ══════════════════════════════════════════════════════════════════════════
class TestSoloLasHojasVisibles:
    def test_las_ocultas_no_salen_en_otras_hojas(self):
        libro = _con_hojas_ocultas(_hoja_de_trabajo(*SOS), "GLOSA INICIAL", "NOTAS")
        entrada = armador.preparar_un_archivo(libro, armador.Encabezado())
        assert "GLOSA INICIAL" not in entrada.otras_hojas
        assert "NOTAS" not in entrada.otras_hojas

    def test_una_hoja_oculta_con_item_no_vuelve_acta_al_libro(self):
        """«ITEM» en una hoja OCULTA no cuenta: solo se miran las visibles."""
        wb = openpyxl.Workbook()
        oculta = wb.active
        oculta.title = "VIEJA"
        oculta.append(["ITEM", "NUMERO FACTURA", "VALOR GLOSA INICIAL"])
        oculta.sheet_state = "hidden"
        wb.create_sheet("HOJA").append(["FACTURA", "VALOR GLOSA INICIAL"])
        buf = BytesIO()
        wb.save(buf)
        with pytest.raises(ValueError, match="ITEM"):
            _hoja_del_acta_sin_cargar(buf.getvalue())

    def test_la_hoja_acta_visible_manda(self):
        wb = openpyxl.Workbook()
        wb.active.title = "PORTADA"
        wb.create_sheet("ACTA").append(["ITEM", "NUMERO FACTURA"])
        buf = BytesIO()
        wb.save(buf)
        assert _hoja_del_acta_sin_cargar(buf.getvalue()) == "ACTA"


# ══════════════════════════════════════════════════════════════════════════
class TestArmarElActaNoRecorreLaHojaPorRenglon:
    def _consultas_de_max_column(self, monkeypatch, n: int) -> int:
        filas = [
            _renglon(f"HUS{i:010d}", "CO0801", "COBERTURA", f"SERVICIO {i}", 1000 + i)
            for i in range(n)
        ]
        entrada = armador.preparar_un_archivo(_hoja_de_trabajo(*filas), armador.Encabezado())
        cuenta = {"n": 0}
        original = Worksheet.max_column

        def contada(self):
            cuenta["n"] += 1
            return original.fget(self)

        monkeypatch.setattr(Worksheet, "max_column", property(contada))
        armador.escribir_en_modelo(entrada.resultado, MODELO.read_bytes(), armador.Encabezado())
        monkeypatch.setattr(Worksheet, "max_column", original)
        return cuenta["n"]

    def test_las_consultas_no_crecen_con_los_renglones(self, monkeypatch):
        """Antes eran una por renglón nuevo: con 11.239 renglones, casi 5
        minutos. Ahora son las mismas con 300 renglones que con 30."""
        pocos = self._consultas_de_max_column(monkeypatch, 30)
        muchos = self._consultas_de_max_column(monkeypatch, 300)
        assert muchos - pocos < 10, (pocos, muchos)

    def test_los_renglones_quedan_en_arial_10(self):
        """La letra se arma una vez por letra del modelo y se reusa: el
        resultado tiene que ser el mismo de siempre."""
        filas = [
            _renglon(f"HUS{i:010d}", "CO0801", "COBERTURA", f"SERVICIO {i}", 1000 + i)
            for i in range(40)
        ]
        entrada = armador.preparar_un_archivo(_hoja_de_trabajo(*filas), armador.Encabezado())
        libro = armador.escribir_en_modelo(
            entrada.resultado, MODELO.read_bytes(), armador.Encabezado()
        )
        ws = openpyxl.load_workbook(BytesIO(libro))["ACTA"]
        fila_item = next(
            c.row for fila in ws.iter_rows(max_row=40) for c in fila if c.value == "ITEM"
        )
        for fila in range(fila_item + 1, fila_item + 41):
            celda = ws.cell(fila, 3)
            assert celda.font.name == armador.LETRA_DE_LOS_RENGLONES
            assert float(celda.font.sz) == float(armador.TAMANO_DE_LOS_RENGLONES)


# ══════════════════════════════════════════════════════════════════════════
def test_el_524_no_dice_que_el_motor_estaba_caido():
    """El 524 es que tardó más de lo que aguanta el túnel, no que esté caído."""
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    funcion = re.search(r"function _respuestaSinExplicacion\(estado\)\{.*?\n\}", html, re.S)
    assert funcion, "no se encontró _respuestaSinExplicacion"
    cuerpo = funcion.group(0)
    rama = re.search(r"estado === 524.*?\}", cuerpo, re.S)
    assert rama and "tardó" in rama.group(0)
    assert "caído o reiniciándose" not in rama.group(0)
