"""OBJECIONES DGH, 10-12-2026: «error inesperado» con un export que solo traía otro nombre.

Yesid subió un lote a la pantalla de OBJECIONES y le salió: «No se armó el
archivo de OBJECIONES: el motor tuvo un error inesperado con estos archivos».
La traza del registro mostró dos fallas, una encima de la otra:

1. **El nombre de la columna.** El export del DGH traía la columna del código
   como «SERVICIOS DE FACTURAS DGH», un nombre que el lector no conocía. Las
   otras ocho columnas eran las de siempre. El lector se paró, como debe, con
   el aviso de DGH-13 («no trae la columna del código del DGH…»).
2. **El aviso no llegó.** En Windows, la carpeta temporal no se pudo borrar
   (WinError 32: «el archivo está siendo utilizado por otro proceso»). El
   lector cierra el libro, pero el lector de filas quedó a medio camino con el
   archivo abierto, y el error que iba saliendo lo mantenía vivo. Ese segundo
   error tapó el primero y la pantalla dijo «error inesperado».

Las facturas son inventadas. No hay datos de pacientes.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

F1 = "HUS0000900041"

# Los encabezados del export que subió Yesid el 10-12-2026, tal como los leyó
# el motor (los nueve, en su orden).
_DEL_10_12 = ["SERVICIOS DE FACTURAS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
              "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
              "Vr_SERVICIO", "SALDO_FACT"]  # fmt: skip


def _export(ruta: Path, primera: str, filas: int = 3) -> Path:
    """Un export con las columnas del 10-12, y la primera con el nombre dado."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([primera, *_DEL_10_12[1:]])
    renglones = (
        ("897011S1", "MONITORIA FETAL ANTEPARTO - SESION", "897011", None, 39000),
        ("19177G", "HEMOGRAMA", "903603", None, 25000),
        ("FMQ0178-2", "JERINGA DESECHABLE 10 ML", "FMQ0178-2", "FMQ0178-2", 2000),
    )
    for n in range(filas):
        codigo, nombre, cups, med, valor = renglones[n % len(renglones)]
        ws.append([codigo, nombre, cups, nombre, med, F1, "X", valor, 66000])
    wb.save(str(ruta))
    return ruta


def _glosa_famisanar() -> bytes:
    wb = openpyxl.Workbook()
    wb.active.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
    wb.active.append([F1, "CO0801", 39000, "SERVICIO SIN COBERTURA MONITORIA FETAL ANTEPARTO "
                      "CÓDIGO 897011 VALOR UNITARIO FACTURADO POR IPS $ 39,000"])  # fmt: skip
    datos = io.BytesIO()
    wb.save(datos)
    return datos.getvalue()


class TestElNombreNuevoDeLaColumna:
    def test_servicios_de_facturas_dgh_es_la_columna_del_codigo(self, tmp_path):
        avisos: list[str] = []
        servicios = cd.leer_servicios_dgh(
            _export(tmp_path / "d.xlsx", "SERVICIOS DE FACTURAS DGH"),
            avisos.append,
            exigir_codigo=True,
        )
        assert [x.codigo for x in servicios[F1]] == ["897011S1", "19177G", "FMQ0178-2"]
        assert avisos == []

    def test_los_nombres_viejos_siguen(self):
        """DGH-13: se agregan los nombres nuevos sin quitar los viejos."""
        for viejo in ("SERVICIOS DGH", "SERVICIOS FACTURADOS DGH", "SERVICIOS SGH", "SERVICIO DGH"):
            assert viejo in cd.COLUMNAS_DGH_SERVICIOS["codigo"]

    def test_el_boton_ya_no_se_para_con_ese_export(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        dgh = _export(tmp_path / "d.xlsx", "SERVICIOS DE FACTURAS DGH").read_bytes()
        resultado = svc.procesar(
            [_glosa_famisanar()], dgh, entidad_id="famisanar", fecha="2026-12-10"
        )
        assert resultado.objeciones == 1


class TestElAvisoClaroLlegaAunqueWindowsNoDejeBorrar:
    @pytest.mark.skipif(not Path("/proc/self/fd").is_dir(), reason="solo se mide en Linux")
    def test_cuando_se_para_no_deja_el_export_abierto(self, tmp_path):
        """En Windows, un archivo abierto no se deja borrar: la carpeta temporal
        fallaba y tapaba el aviso. Aquí se mide igual, contando los archivos que
        el proceso tiene abiertos mientras el error sigue vivo."""
        ruta = _export(tmp_path / "servicios_dgh.xlsx", "SERVICIOS QUE NO EXISTE", filas=3000)
        with pytest.raises(ValueError, match="DGH-13") as error:
            cd.leer_servicios_dgh(ruta, exigir_codigo=True)
        abiertos = []
        for fd in os.listdir("/proc/self/fd"):
            try:
                destino = os.readlink(f"/proc/self/fd/{fd}")
            except OSError:
                continue
            if destino == str(ruta):
                abiertos.append(destino)
        assert error.value is not None  # el error sigue vivo, como al salir
        assert abiertos == [], "el export quedó abierto: en Windows no se deja borrar"

    def test_si_la_carpeta_temporal_no_se_deja_borrar_igual_llega_el_aviso(
        self, tmp_path, monkeypatch
    ):
        """Como en Windows el 10-12: borrar la carpeta falla con WinError 32. El
        auditor tiene que ver el aviso del encabezado, no «error inesperado»."""
        from app.services import objeciones_dgh_service as svc

        original = tempfile.TemporaryDirectory._rmtree

        def como_windows(cls, name, ignore_errors=False, **otros):
            if not ignore_errors:
                raise PermissionError(
                    32,
                    "El proceso no tiene acceso al archivo porque está siendo utilizado "
                    "por otro proceso",
                    name,
                )
            original(name, ignore_errors=True)

        monkeypatch.setattr(tempfile.TemporaryDirectory, "_rmtree", classmethod(como_windows))
        dgh = _export(tmp_path / "d.xlsx", "SERVICIOS QUE NO EXISTE").read_bytes()
        with pytest.raises(svc.ErrorObjeciones, match="no trae la columna del código del DGH"):
            svc.procesar([_glosa_famisanar()], dgh, entidad_id="famisanar", fecha="2026-12-10")
