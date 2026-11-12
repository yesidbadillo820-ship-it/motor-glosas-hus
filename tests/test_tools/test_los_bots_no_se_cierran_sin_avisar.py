"""Un bot de doble clic nunca se cierra sin dejar ver qué pasó (06-10-2026).

Tres bots del ciclo COOSALUD («CORREGIR ERRORES DGH.bat», «RESPUESTA TRAMITES
DGH.bat» y «HACER TODO COOSALUD.bat») no tenían pausa al final. Si faltaba
Python, si faltaba openpyxl o si el programa fallaba con un error inesperado,
la ventana se cerraba sola y el auditor no alcanzaba a leer nada. Además, los
tres usan openpyxl y ninguno lo instalaba (CLAUDE.md: los bots de doble clic
autoinstalan sus dependencias).

Lo que queda:
- El .bat dice si falta Python y espera; instala openpyxl la primera vez y
  dice con qué permisos se corre.
- El .py, ante un error inesperado, lo muestra entero y espera Enter.
- Todo bot de doble clic de `tools/` espera antes de cerrarse, salvo los que
  corren solos en segundo plano (lista de abajo, con el porqué).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TOOLS = RAIZ / "tools"

BATS_DEL_CICLO_COOSALUD = [
    "CORREGIR ERRORES DGH.bat",
    "HACER TODO COOSALUD.bat",
    "RESPUESTA TRAMITES DGH.bat",
]

# Corren solos (tarea programada, arranque del PC o llamados por otro bot): una
# pausa los dejaría colgados esperando una tecla que nadie va a oprimir.
CORREN_SOLOS = {
    "autodeploy_motor_glosas.cmd": "lo corre la tarea programada del autodespliegue",
    "autodeploy_motor_local.cmd": "lo corre la tarea programada del autodespliegue",
    "copiar_backup_motor_glosas.cmd": "lo corre la tarea programada de la copia",
    "organizador_tarea.bat": "lo corre la tarea programada del organizador de correos",
    "servidor_motor_local.cmd": "lo arranca arrancar_motor_glosas.cmd al prender el PC",
    "tunel_motor_local.cmd": "lo arranca arrancar_motor_glosas.cmd al prender el PC",
    "PROBAR_IA_NUEVA.cmd": "llama a PROBAR_IA.cmd, que sí espera",
    "PROBAR_IA_DIFICILES.cmd": "llama a PROBAR_IA.cmd, que sí espera",
    "PROBAR_IA_500.cmd": "llama a PROBAR_IA.cmd, que sí espera",
    "PROBAR_IA_LIMITE.cmd": "llama a PROBAR_IA.cmd, que sí espera",
}


def _texto(ruta: Path) -> str:
    return ruta.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n")


def _correr(script: str, args: list[str], tmp_path: Path) -> subprocess.CompletedProcess:
    entorno = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, str(TOOLS / script), *args],
        input="\n\n\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=tmp_path,
        env=entorno,
        timeout=120,
    )


class TestElErrorInesperadoSeVeYLaVentanaEspera:
    """Se corre el programa de verdad con un Excel dañado: antes salía la
    traza de Python y el proceso terminaba sin esperar Enter, así que la
    ventana del .bat (sin pausa) se cerraba en el acto."""

    @pytest.fixture
    def excel_danado(self, tmp_path):
        def crear(nombre: str) -> Path:
            ruta = tmp_path / nombre
            ruta.write_bytes(b"esto no es un archivo de Excel")
            return ruta

        return crear

    def test_corregir_errores_dgh(self, tmp_path, excel_danado):
        r = _correr(
            "corregir_errores_dgh.py",
            [
                "--errores",
                str(excel_danado("ERRORES.xlsx")),
                "--objeciones",
                str(excel_danado("OBJECIONES.xlsx")),
            ],
            tmp_path,
        )
        salida = r.stdout + r.stderr
        assert "ERROR INESPERADO" in salida
        assert "Presiona Enter para salir" in salida
        assert r.returncode == 1

    def test_respuesta_tramites_dgh(self, tmp_path, excel_danado):
        # Las radicaciones y las glosas van bien (la hoja BASE de un CONSOLIDADO
        # RESPUESTAS trae las dos); lo que viene dañado es el export de DGH.
        import openpyxl

        wb = openpyxl.Workbook()
        wb.active.append(
            [
                "numero_factura",
                "FECHA RADICACION",
                "codigo_glosa",
                "justificacion_glosa",
                "valor_total_glosa",
                "fecha_glosa",
            ]
        )
        wb.active.append(
            ["HUS0000550094", "01/09/2026", "TA2901", "MAYOR VALOR", 1000, "12/09/2026"]
        )
        radicaciones = tmp_path / "CONSOLIDADO FACTURAS.xlsx"
        wb.save(radicaciones)
        r = _correr(
            "respuesta_tramites_dgh.py",
            [
                "--plantilla",
                str(excel_danado("PARA CARGUE DE TRAMITES.xlsx")),
                "--radicaciones",
                str(radicaciones),
                "--fecha-cargue",
                "01/10/2026",
            ],
            tmp_path,
        )
        salida = r.stdout + r.stderr
        assert "ERROR INESPERADO" in salida
        assert "Presiona Enter para salir" in salida
        assert r.returncode == 1


class TestLosBatDelCicloCoosalud:
    @pytest.mark.parametrize("nombre", BATS_DEL_CICLO_COOSALUD)
    def test_sin_python_lo_dice_y_espera(self, nombre):
        renglones = [r.strip() for r in _texto(TOOLS / nombre).splitlines()]
        assert "if not defined PYEXE (" in renglones, "falta la revisión de Python"
        inicio = renglones.index("if not defined PYEXE (")
        aviso = renglones[inicio : renglones.index(")", inicio)]
        assert any("No encuentro Python" in r for r in aviso)
        assert "pause" in aviso and "exit /b 1" in aviso

    @pytest.mark.parametrize("nombre", BATS_DEL_CICLO_COOSALUD)
    def test_instala_openpyxl_antes_de_correr(self, nombre):
        texto = _texto(TOOLS / nombre)
        instala = texto.find("-m pip install")
        corre = texto.rfind('.py"')
        assert "import openpyxl" in texto
        assert 0 <= instala < corre, "openpyxl se instala antes de correr el programa"

    @pytest.mark.parametrize("nombre", BATS_DEL_CICLO_COOSALUD)
    def test_dice_con_que_permisos_se_corre(self, nombre):
        assert "sesion normal" in _texto(TOOLS / nombre).lower()


class TestTodoBotDeDobleClicEsperaAntesDeCerrarse:
    def test_cada_cmd_y_bat_tiene_pausa(self):
        bots = sorted(p for p in TOOLS.rglob("*") if p.suffix.lower() in (".cmd", ".bat"))
        assert len(bots) > 50
        sin_pausa = [
            str(p.relative_to(TOOLS))
            for p in bots
            if p.name not in CORREN_SOLOS and "pause" not in _texto(p).lower()
        ]
        assert not sin_pausa, (
            f"Estos bots se cierran sin dejar leer qué pasó: {sin_pausa}. Si corren "
            "solos (tarea programada), agréguelos a CORREN_SOLOS con el porqué."
        )

    def test_los_que_corren_solos_existen(self):
        # Si uno se borra o cambia de nombre, que no quede la excepción colgada.
        for nombre in CORREN_SOLOS:
            assert (TOOLS / nombre).is_file(), nombre
