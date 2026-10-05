"""GitHub no corre la batería cuando el cambio solo toca documentos (05-10-2026).

Lo preguntó Yesid el 05-10: «¿usted cree justo abrir un PR y gastar minutos en
GitHub por esto?». El #868 traía 13 renglones de bitácora, y GitHub le corrió la
batería completa (unos 24 minutos cobrados) y otra vez al fusionarse.

Dos piezas, que solo sirven juntas:

1. `.github/workflows/ci.yml` no corre cuando todos los archivos del cambio son
   documentos (`paths-ignore`: `**.md` y `docs/**`), ni en el PR ni al fusionar.
2. `tools/estado_revision.ps1`, la puerta del autodespliegue. Un commit sin
   ninguna revisión era «CORRIENDO», y el PC lo habría esperado para siempre, y
   con él todo el código que hubiera entrado justo antes. Ahora, si el commit
   solo toca documentos, hereda el veredicto del último commit de código que
   tiene debajo, siguiendo el primer padre. Si ese está en ROJO, no se aplica.

Los patrones de las dos piezas tienen que ser los mismos: si GitHub se saltara
algo que el script no reconoce como documento, el PC se quedaría esperando.

Las pruebas de comportamiento corren el script de verdad con PowerShell, un
repositorio git de mentiras y un GitHub simulado. Donde no hay PowerShell se
saltan; en el PC de cartera corren con el de Windows.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
CI = RAIZ / ".github" / "workflows" / "ci.yml"
PS1 = RAIZ / "tools" / "estado_revision.ps1"
DOCUMENTOS = ["**.md", "docs/**"]


def _disparadores() -> dict:
    datos = yaml.safe_load(CI.read_text(encoding="utf-8"))
    # YAML 1.1 lee la clave `on` como el booleano True.
    return datos.get("on") or datos.get(True)


class TestElCI:
    @pytest.mark.parametrize("evento", ["push", "pull_request"])
    def test_no_corre_si_solo_cambian_documentos(self, evento):
        assert _disparadores()[evento].get("paths-ignore") == DOCUMENTOS

    def test_la_rama_del_hospital_se_sigue_revisando(self):
        """Lo que sí es código se sigue revisando al fusionar (regla del 21-08)."""
        assert "motor-glosas" in _disparadores()["push"]["branches"]


class TestLosPatronesSonLosMismos:
    def test_el_script_reconoce_lo_mismo_que_salta_github(self):
        texto = PS1.read_text(encoding="utf-8")
        m = re.search(r"\$SoloDocs\s*=\s*@\(([^)]*)\)", texto)
        assert m, "el script tiene que declarar sus patrones de documentos en $SoloDocs"
        del_script = sorted(re.findall(r"'([^']+)'", m.group(1)))
        # `**` de GitHub y `*` de -clike cruzan carpetas igual.
        de_github = sorted(p.replace("**", "*") for p in DOCUMENTOS)
        assert del_script == de_github


# ── El script de verdad, con un GitHub de mentiras ─────────────────────

_ENVOLTURA = r"""
param([string]$Escenario, [string]$Script, [string]$Sha, [string]$Repo)
$ErrorActionPreference = "Stop"
$datos = Get-Content -Raw -Encoding UTF8 -Path $Escenario | ConvertFrom-Json
function Invoke-RestMethod {
  param([string]$Uri, $Headers, [int]$TimeoutSec, [string]$Method)
  foreach ($r in $datos.respuestas) {
    if ($Uri -like "*$($r.contiene)*") { return $r.cuerpo }
  }
  throw "sin respuesta simulada para $Uri"
}
& $Script -Sha $Sha -Repo $Repo -Proyecto "dueno/repo"
"""


def _powershell() -> str | None:
    en_windows = shutil.which("powershell") if os.name == "nt" else None
    return (
        os.environ.get("PWSH") or en_windows or shutil.which("pwsh") or shutil.which("powershell")
    )


def _git(repo: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return p.stdout.strip()


def _commit(repo: Path, archivos: dict[str, str], mensaje: str) -> str:
    for nombre, contenido in archivos.items():
        ruta = repo / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.email=p@p", "-c", "user.name=p", "commit", "-q", "-m", mensaje)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> dict:
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q")
    shas = {
        "base": _commit(r, {"app.py": "x = 1\n", "BITACORA.md": "# B\n"}, "base"),
    }
    shas["codigo"] = _commit(r, {"app.py": "x = 2\n"}, "codigo")
    shas["bitacora"] = _commit(r, {"BITACORA.md": "# B\nuna nota\n"}, "bitacora")
    shas["docs"] = _commit(r, {"docs/guia.md": "guia\n"}, "docs")
    shas["mixto"] = _commit(r, {"BITACORA.md": "# B\notra\n", "app.py": "x = 3\n"}, "mixto")
    return {"ruta": r, **shas}


def _revisiones(sha: str, *revs: dict) -> dict:
    return {"contiene": f"/commits/{sha}/check-runs", "cuerpo": {"check_runs": list(revs)}}


def _revision(conclusion: str = "success", estado: str = "completed", id_: int = 7) -> dict:
    return {
        "id": id_,
        "name": "Tests",
        "status": estado,
        "conclusion": conclusion if estado == "completed" else None,
        "details_url": f"https://github.com/dueno/repo/actions/runs/111/job/{id_}",
    }


_CORRIO_CON_MAQUINA = {
    "contiene": "/actions/runs/111/jobs",
    "cuerpo": {
        "jobs": [
            {
                "id": 7,
                "runner_id": 1000007746,
                "runner_name": "GitHub Actions 1000007746",
                "steps": [{"name": "Set up job", "status": "completed"}],
            }
        ]
    },
}


def _correr(tmp_path: Path, sha: str, repo: str, respuestas: list[dict]) -> str:
    ps = _powershell()
    if not ps:
        pytest.skip("no hay PowerShell en este equipo")
    escenario = tmp_path / "escenario.json"
    escenario.write_text(json.dumps({"respuestas": respuestas}), encoding="utf-8")
    envoltura = tmp_path / "envoltura.ps1"
    envoltura.write_text(_ENVOLTURA, encoding="utf-8")
    salida = subprocess.run(
        [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(envoltura)]
        + ["-Escenario", str(escenario), "-Script", str(PS1), "-Sha", sha, "-Repo", repo],
        capture_output=True,
        text=True,
        timeout=120,
    )
    lineas = [x.strip() for x in salida.stdout.splitlines() if x.strip()]
    assert lineas, f"el script no contestó nada.\nstderr: {salida.stderr}"
    return lineas[-1]


class TestUnCommitDeSoloDocumentos:
    def test_hereda_el_verde_del_codigo_que_tiene_debajo(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["bitacora"],
            str(repo["ruta"]),
            [_revisiones(repo["bitacora"]), _revisiones(repo["codigo"], _revision())],
        )
        assert r == "VERDE"

    def test_baja_varios_commits_de_documentos_seguidos(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["docs"],
            str(repo["ruta"]),
            [
                _revisiones(repo["docs"]),
                _revisiones(repo["bitacora"]),
                _revisiones(repo["codigo"], _revision()),
            ],
        )
        assert r == "VERDE"

    def test_si_el_codigo_de_abajo_esta_en_rojo_no_se_aplica(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["bitacora"],
            str(repo["ruta"]),
            [
                _revisiones(repo["bitacora"]),
                _revisiones(repo["codigo"], _revision("failure")),
                _CORRIO_CON_MAQUINA,
            ],
        )
        assert r == "ROJO"

    def test_si_el_codigo_de_abajo_sigue_corriendo_se_espera(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["bitacora"],
            str(repo["ruta"]),
            [
                _revisiones(repo["bitacora"]),
                _revisiones(repo["codigo"], _revision(estado="in_progress")),
            ],
        )
        assert r == "CORRIENDO"


class TestLoQueNoEsSoloDocumentosSigueIgual:
    def test_codigo_sin_revisiones_todavia_es_corriendo(self, tmp_path, repo):
        """Un commit de código recién llegado: GitHub aún no crea sus revisiones."""
        r = _correr(
            tmp_path,
            repo["codigo"],
            str(repo["ruta"]),
            [_revisiones(repo["codigo"]), _revisiones(repo["base"], _revision())],
        )
        assert r == "CORRIENDO"

    def test_un_commit_mixto_no_hereda(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["mixto"],
            str(repo["ruta"]),
            [_revisiones(repo["mixto"]), _revisiones(repo["docs"], _revision())],
        )
        assert r == "CORRIENDO"

    def test_sin_el_repositorio_no_se_adivina(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["bitacora"],
            "",
            [_revisiones(repo["bitacora"]), _revisiones(repo["codigo"], _revision())],
        )
        assert r == "CORRIENDO"

    def test_el_primer_commit_no_revienta(self, tmp_path, repo):
        """Sin padre, git falla: se contesta como antes, sin romper la puerta."""
        r = _correr(
            tmp_path,
            repo["base"],
            str(repo["ruta"]),
            [_revisiones(repo["base"])],
        )
        assert r == "CORRIENDO"

    def test_un_commit_de_documentos_con_revisiones_propias_usa_las_suyas(self, tmp_path, repo):
        r = _correr(
            tmp_path,
            repo["bitacora"],
            str(repo["ruta"]),
            [
                _revisiones(repo["bitacora"], _revision("failure")),
                _revisiones(repo["codigo"], _revision()),
                _CORRIO_CON_MAQUINA,
            ],
        )
        assert r == "ROJO"
