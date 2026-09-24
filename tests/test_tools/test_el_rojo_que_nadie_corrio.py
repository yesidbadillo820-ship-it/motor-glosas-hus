"""Un "fallo" de GitHub que nadie corrió no frena el autodespliegue.

24-09-2026. Desde el 15-09 la cuenta de GitHub no tiene minutos de Actions, y
desde entonces cada commit sale con TODAS sus revisiones en "failure". Ninguna
corrió: GitHub las da por falladas en tres segundos sin prestarles una máquina.
El autodespliegue del PC de cartera contestaba ROJO a eso y no bajaba nada, así
que los arreglos fusionados no le llegaban al hospital salvo que alguien los
bajara a mano — y bajarlos a mano no reinicia el motor.

Lo decidió Yesid el 24-09: mientras no haya minutos, que el autodespliegue no
crea en ese rojo. El control de verdad ya se hace antes, en local
(tools/VERIFICAR.cmd).

LO QUE ESTAS PRUEBAS CUIDAN:

1. Se perdona solo lo que se PUEDE PROBAR que nadie corrió: trabajo de GitHub
   Actions sin máquina asignada (runner_id 0, sin nombre) y sin pasos. Es el
   dato que se comparó ese día contra el API real:
       corrió y pasó   (15-09, PR #741): runner_id 1000007746, con pasos
       nadie lo corrió (24-09, PR #809): runner_id 0, sin máquina, sin pasos
2. Una revisión que corrió y falló sigue siendo ROJO.
3. Si no se logra averiguar (la consulta de los trabajos falla, el trabajo no
   aparece, o la revisión no es de GitHub Actions), también es ROJO: ya se sabe
   que dice "failure", y eso no se perdona a ciegas.
4. Queda anotado en el registro con su propia palabra (NOCORRIO), para que
   quien lo lea sepa POR QUÉ se aplicó.

Las pruebas de comportamiento ejecutan el script de verdad con PowerShell y un
GitHub simulado. En el PC de cartera usan el mismo `powershell` de Windows que
usa el autodespliegue; donde no hay PowerShell, se saltan y quedan las de texto.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PS1 = RAIZ / "tools" / "estado_revision.ps1"
CMD = RAIZ / "tools" / "autodeploy_motor_local.cmd"


def _texto(ruta: Path) -> str:
    return ruta.read_bytes().decode("utf-8", errors="replace")


def _powershell() -> str | None:
    # En Windows, primero el PowerShell 5.1 de Windows: es el que llama el
    # autodespliegue. Si se prefiriera pwsh 7, estas pruebas nunca verían la 5.1.
    en_windows = shutil.which("powershell") if os.name == "nt" else None
    return (
        os.environ.get("PWSH") or en_windows or shutil.which("pwsh") or shutil.which("powershell")
    )


# ── Un GitHub de mentiras ───────────────────────────────────────────

_ENVOLTURA = r"""
param([string]$Escenario, [string]$Script)
$ErrorActionPreference = "Stop"
$datos = Get-Content -Raw -Encoding UTF8 -Path $Escenario | ConvertFrom-Json
function Invoke-RestMethod {
  param([string]$Uri, $Headers, [int]$TimeoutSec, [string]$Method)
  foreach ($r in $datos.respuestas) {
    if ($Uri -like "*$($r.contiene)*") {
      if ($r.falla) { throw "simulado: $($r.falla)" }
      return $r.cuerpo
    }
  }
  throw "sin respuesta simulada para $Uri"
}
& $Script -Sha "abc1234" -Proyecto "dueno/repo"
"""


def _revision(
    id_: int,
    conclusion: str = "failure",
    estado: str = "completed",
    corrida: int = 111,
    de_actions: bool = True,
) -> dict:
    url = (
        f"https://github.com/dueno/repo/actions/runs/{corrida}/job/{id_}"
        if de_actions
        else "https://ci.otra-app.example/build/9"
    )
    return {
        "id": id_,
        "name": f"trabajo {id_}",
        "status": estado,
        "conclusion": conclusion if estado == "completed" else None,
        "details_url": url,
    }


def _sin_maquina(id_: int, con_campo_pasos: bool = True) -> dict:
    trabajo = {"id": id_, "runner_id": 0, "runner_name": ""}
    if con_campo_pasos:
        trabajo["steps"] = []
    return trabajo


def _con_maquina(id_: int) -> dict:
    return {
        "id": id_,
        "runner_id": 1000007746,
        "runner_name": "GitHub Actions 1000007746",
        "steps": [{"name": "Set up job", "status": "completed", "conclusion": "success"}],
    }


def _correr(tmp_path: Path, respuestas: list[dict]) -> str:
    ps = _powershell()
    if not ps:
        pytest.skip("no hay PowerShell en este equipo")
    escenario = tmp_path / "escenario.json"
    escenario.write_text(json.dumps({"respuestas": respuestas}), encoding="utf-8")
    envoltura = tmp_path / "envoltura.ps1"
    envoltura.write_text(_ENVOLTURA, encoding="utf-8")
    salida = subprocess.run(
        [
            ps,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(envoltura),
            "-Escenario",
            str(escenario),
            "-Script",
            str(PS1),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    lineas = [x.strip() for x in salida.stdout.splitlines() if x.strip()]
    assert lineas, f"el script no contestó nada.\nstderr: {salida.stderr}"
    return lineas[-1]


def _revisiones(*revs: dict) -> dict:
    return {"contiene": "/check-runs", "cuerpo": {"check_runs": list(revs)}}


def _trabajos(corrida: int, *trabajos: dict) -> dict:
    return {"contiene": f"/actions/runs/{corrida}/jobs", "cuerpo": {"jobs": list(trabajos)}}


IDS = [107719258352 + i for i in range(8)]


class TestElRojoQueNadieCorrio:
    def test_sin_minutos_no_es_rojo(self, tmp_path: Path):
        """El caso real del 24-09: ocho revisiones «failure», ninguna corrió."""
        r = _correr(
            tmp_path,
            [
                _revisiones(*[_revision(i) for i in IDS]),
                _trabajos(111, *[_sin_maquina(i) for i in IDS]),
            ],
        )
        assert r == "NOCORRIO"

    def test_aunque_github_no_mande_el_campo_de_pasos(self, tmp_path: Path):
        r = _correr(
            tmp_path,
            [
                _revisiones(*[_revision(i) for i in IDS]),
                _trabajos(111, *[_sin_maquina(i, con_campo_pasos=False) for i in IDS]),
            ],
        )
        assert r == "NOCORRIO"

    def test_trabajos_repartidos_en_dos_corridas(self, tmp_path: Path):
        r = _correr(
            tmp_path,
            [
                _revisiones(_revision(1, corrida=111), _revision(2, corrida=222)),
                _trabajos(111, _sin_maquina(1)),
                _trabajos(222, _sin_maquina(2)),
            ],
        )
        assert r == "NOCORRIO"

    def test_uno_verde_y_los_demas_sin_correr_no_es_verde(self, tmp_path: Path):
        """Faltó parte del veredicto: se aplica, pero no se llama verde."""
        r = _correr(
            tmp_path,
            [
                _revisiones(_revision(1, conclusion="success"), _revision(2), _revision(3)),
                _trabajos(111, _con_maquina(1), _sin_maquina(2), _sin_maquina(3)),
            ],
        )
        assert r == "NOCORRIO"


class TestElRojoDeVerdadSigueFrenando:
    def test_uno_que_corrio_y_fallo_basta(self, tmp_path: Path):
        trabajos = [_sin_maquina(i) for i in IDS[:-1]] + [_con_maquina(IDS[-1])]
        r = _correr(
            tmp_path,
            [_revisiones(*[_revision(i) for i in IDS]), _trabajos(111, *trabajos)],
        )
        assert r == "ROJO"

    def test_si_no_se_pueden_consultar_los_trabajos_es_rojo(self, tmp_path: Path):
        r = _correr(
            tmp_path,
            [
                _revisiones(*[_revision(i) for i in IDS]),
                {"contiene": "/jobs", "falla": "sin red"},
            ],
        )
        assert r == "ROJO", "no saber si corrió no es permiso para perdonar un «failure»"

    def test_si_el_trabajo_no_aparece_es_rojo(self, tmp_path: Path):
        r = _correr(
            tmp_path,
            [_revisiones(_revision(1), _revision(2)), _trabajos(111, _sin_maquina(1))],
        )
        assert r == "ROJO"

    def test_una_revision_que_no_es_de_github_actions_es_rojo(self, tmp_path: Path):
        r = _correr(
            tmp_path,
            [
                _revisiones(_revision(1), _revision(2, de_actions=False)),
                _trabajos(111, _sin_maquina(1)),
            ],
        )
        assert r == "ROJO"

    def test_maquina_con_nombre_no_se_perdona(self, tmp_path: Path):
        raro = {"id": 1, "runner_id": 0, "runner_name": "mi-maquina", "steps": []}
        r = _correr(tmp_path, [_revisiones(_revision(1)), _trabajos(111, raro)])
        assert r == "ROJO"

    def test_numero_de_maquina_sin_nombre_no_se_perdona(self, tmp_path: Path):
        raro = {"id": 1, "runner_id": 5, "runner_name": "", "steps": []}
        r = _correr(tmp_path, [_revisiones(_revision(1)), _trabajos(111, raro)])
        assert r == "ROJO"

    def test_sin_maquina_pero_con_pasos_no_se_perdona(self, tmp_path: Path):
        raro = {"id": 1, "runner_id": 0, "runner_name": "", "steps": [{"name": "Set up job"}]}
        r = _correr(tmp_path, [_revisiones(_revision(1)), _trabajos(111, raro)])
        assert r == "ROJO"


class TestLoQueYaHacia:
    """Las cuatro respuestas de antes no cambian."""

    def test_todo_verde(self, tmp_path: Path):
        r = _correr(tmp_path, [_revisiones(_revision(1, "success"), _revision(2, "success"))])
        assert r == "VERDE"

    def test_si_la_consulta_principal_falla_no_se_sabe(self, tmp_path: Path):
        r = _correr(tmp_path, [{"contiene": "/check-runs", "falla": "sin red"}])
        assert r == "NOSESABE"

    def test_sin_revisiones_todavia(self, tmp_path: Path):
        r = _correr(tmp_path, [_revisiones()])
        assert r == "CORRIENDO"

    def test_si_una_sigue_corriendo_se_espera(self, tmp_path: Path):
        r = _correr(
            tmp_path,
            [
                _revisiones(_revision(1), _revision(2, estado="in_progress")),
                _trabajos(111, _sin_maquina(1)),
            ],
        )
        assert r == "CORRIENDO"

    def test_solo_cancelada_no_es_verde(self, tmp_path: Path):
        r = _correr(tmp_path, [_revisiones(_revision(1, "cancelled"))])
        assert r == "NOSESABE"


class TestElTexto:
    """Lo que se ve leyendo los archivos, sin ejecutar nada."""

    def test_el_script_mira_la_maquina_y_los_pasos(self):
        ps1 = _texto(PS1)
        assert "runner_id" in ps1 and "runner_name" in ps1 and "steps" in ps1

    def test_si_el_trabajo_no_aparece_no_se_perdona(self):
        ps1 = _texto(PS1)
        i = ps1.find("function NadieLaCorrio")
        assert i > 0
        assert "if ($null -eq $j) { return $false }" in ps1[i : i + 300]

    def test_el_autodespliegue_lo_anota_y_aplica(self):
        cmd = _texto(CMD)
        ini = cmd.find('if "%REVISION%"=="NOCORRIO"')
        assert ini > 0, "el autodespliegue no reconoce la respuesta NOCORRIO"
        bloque = cmd[ini : cmd.find("\n)", ini)]
        assert '>> "%LOG%"' in bloque, "tiene que quedar anotado en el registro"
        assert "Se aplica igual" in bloque
        assert "goto :asegurar" not in bloque, "NOCORRIO no debe frenar el despliegue"

    def test_se_decide_antes_de_bajar_el_codigo(self):
        cmd = _texto(CMD)
        assert cmd.find('if "%REVISION%"=="NOCORRIO"') < cmd.find("git reset --hard origin")
