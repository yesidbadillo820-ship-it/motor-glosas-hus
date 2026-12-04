"""El vigía del bucle solo anuncia trabadas recientes; las viejas se archivan.

POR QUÉ EXISTE (C2 del plan del fin de semana, 27-11-2026). Al arrancar, el vigía
(`app/services/vigia_del_bucle.py`) mira si quedó el registro de una trabada y lo
anuncia como la causa de la caída: «El motor anterior se cerró porque estuvo trabado».
Pero el registro puede ser de días atrás (en el PC salió el de un bucle del 23-11),
y entonces el aviso culpa a una trabada vieja de lo que pase hoy.

Ahora:
- una trabada de las últimas 24 horas se anuncia como siempre;
- una más vieja se archiva en `data/bucle_trabado_viejos/`, con un renglón informativo
  y sin el aviso;
- los registros con fecha que ya estaban (`bucle_trabado_AAAAMMDD_HHMMSS.log`) y tienen
  más de 24 horas también pasan a esa carpeta. No se borra nada.
"""

from __future__ import annotations

import os
import time

from app.services import vigia_del_bucle as vb

AVISO = "se cerró porque estuvo trabado"


def _registro(ruta, horas_atras: float) -> None:
    ruta.write_text(
        "Thread 0x01 (most recent call first):\n  File app/x.py, line 1\n", encoding="utf-8"
    )
    cuando = time.time() - horas_atras * 3600
    os.utime(ruta, (cuando, cuando))


def test_una_trabada_reciente_se_anuncia(tmp_path, caplog):
    archivo = tmp_path / "bucle_trabado.log"
    _registro(archivo, horas_atras=1)
    caplog.set_level("INFO")
    destino = vb.guardar_la_trabada_anterior(archivo)
    assert destino is not None and destino.parent == tmp_path
    assert AVISO in caplog.text


def test_una_trabada_vieja_se_archiva_sin_anunciarla(tmp_path, caplog):
    archivo = tmp_path / "bucle_trabado.log"
    _registro(archivo, horas_atras=72)
    caplog.set_level("INFO")
    destino = vb.guardar_la_trabada_anterior(archivo)
    assert destino is not None and destino.parent.name == "bucle_trabado_viejos"
    assert destino.read_text(encoding="utf-8").startswith("Thread"), "se archiva, no se borra"
    assert AVISO not in caplog.text
    assert not archivo.exists()


def test_los_registros_viejos_con_fecha_pasan_a_la_carpeta_de_los_viejos(tmp_path):
    viejo = tmp_path / "bucle_trabado_20261123_101010.log"
    nuevo = tmp_path / "bucle_trabado_20261127_090000.log"
    _registro(viejo, horas_atras=96)
    _registro(nuevo, horas_atras=2)
    movidos = vb.archivar_volcados_viejos(tmp_path)
    assert [m.name for m in movidos] == [viejo.name]
    assert (tmp_path / "bucle_trabado_viejos" / viejo.name).exists()
    assert nuevo.exists()


def test_un_registro_vacio_no_dice_nada(tmp_path, caplog):
    archivo = tmp_path / "bucle_trabado.log"
    archivo.write_text("", encoding="utf-8")
    caplog.set_level("INFO")
    assert vb.guardar_la_trabada_anterior(archivo) is None
    assert AVISO not in caplog.text
