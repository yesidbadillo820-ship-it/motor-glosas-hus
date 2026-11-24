"""El permiso del trabajo diario de Claude, solo en la nube (G-55, 24-11-2026).

Yesid escogió «Lo del trabajo diario» para que el sistema no frene a Claude, como
pasó tres veces con el commit de la bitácora. Lo hace el gancho
`.claude/hooks/permitir_en_la_nube.py`, que solo actúa en la nube: en el PC de
cartera la sesión local sigue pidiendo permiso, y los robots de los portales no
corren sin la orden de Yesid.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
GANCHO = RAIZ / ".claude" / "hooks" / "permitir_en_la_nube.py"
AJUSTES = RAIZ / ".claude" / "settings.json"

_spec = importlib.util.spec_from_file_location("permitir_en_la_nube", GANCHO)
gancho = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gancho)

NUBE = {"CLAUDE_CODE_REMOTE": "true"}


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}}


class TestLoDelTrabajoDiario:
    @pytest.mark.parametrize(
        "comando",
        [
            'git add bitacora/x.md && git commit -m "Bitácora: las 15 facturas"',
            "git commit -q -F - <<'EOF'\nBitácora: x\n\nCo-Authored-By: Claude\nEOF",
            "git push -u origin claude/fix-import-audit-issues-xRJw7",
            "git fetch -q origin motor-glosas && git merge --ff-only -q origin/motor-glosas",
            "cd /home/user/motor-glosas-hus && git status --short",
            'PATH=/x/.venv/bin:$PATH bash scripts/verificar.sh > /tmp/g.log 2>&1; echo "FIN $?"',
            "timeout 900 .venv/bin/python -m pytest -q tests/test_x.py -p no:cacheprovider",
            ".venv/bin/ruff format app/x.py && .venv/bin/ruff check --select F,W6 app/x.py",
            '.venv/bin/python tools/juntar_bitacora.py --nueva "tema corto"',
            "python3 -I tools/verificar_cuv_notas.py --solo-leer",
        ],
    )
    def test_corre_sin_preguntar(self, comando):
        assert gancho.es_trabajo_diario(comando), comando
        r = gancho.decision(_bash(comando), NUBE)
        assert r["hookSpecificOutput"]["permissionDecision"] == "allow"


class TestLoProhibido:
    @pytest.mark.parametrize(
        "comando",
        [
            "git push --force origin claude/x",
            "git push -f origin claude/x",
            "git push origin claude/x --force-with-lease",
            "git push -uf origin claude/x",
            "git push origin +claude/x",
            "git push origin :claude/x",
            "git push --delete origin claude/x",
            "git push origin motor-glosas",
            "git push origin HEAD:motor-glosas",
            "cat .env",
            "git add config/entidades.credenciales.json && git commit -m x",
            "python3 tools/x.py data/github_token.txt",
        ],
    )
    def test_no_lo_permite(self, comando):
        assert not gancho.es_trabajo_diario(comando), comando
        assert gancho.decision(_bash(comando), NUBE) is None


class TestLoQueNoEsDelTrabajoDiario:
    """No lo permite ni lo prohíbe: decide el modo de permisos de siempre."""

    @pytest.mark.parametrize(
        "comando",
        [
            "rm -rf build",
            "git reset --hard origin/motor-glosas",
            "git checkout -B otra",
            "curl https://example.com",
            'python3 -c "print(1)"',
            "git status && rm -rf build",
            "",
            "   ",
        ],
    )
    def test_no_contesta(self, comando):
        assert gancho.decision(_bash(comando), NUBE) is None


class TestSoloEnLaNube:
    def test_en_el_pc_no_hace_nada(self):
        """Sin CLAUDE_CODE_REMOTE (el PC de cartera), ni siquiera un git status."""
        assert gancho.decision(_bash("git status"), {}) is None
        assert gancho.decision(_bash("git status"), {"CLAUDE_CODE_REMOTE": "false"}) is None

    def test_solo_mira_bash(self):
        assert gancho.decision({"tool_name": "Edit", "tool_input": {}}, NUBE) is None

    def test_entrada_rota_no_revienta(self):
        p = subprocess.run(
            [sys.executable, str(GANCHO)],
            input="esto no es json",
            capture_output=True,
            text=True,
            env={"CLAUDE_CODE_REMOTE": "true"},
            timeout=30,
        )
        assert p.returncode == 0 and p.stdout == ""

    def test_lo_que_contesta_es_lo_que_lee_claude_code(self):
        p = subprocess.run(
            [sys.executable, str(GANCHO)],
            input=json.dumps(_bash("git status --short")),
            capture_output=True,
            text=True,
            env={"CLAUDE_CODE_REMOTE": "true"},
            timeout=30,
        )
        r = json.loads(p.stdout)["hookSpecificOutput"]
        assert (r["hookEventName"], r["permissionDecision"]) == ("PreToolUse", "allow")


class TestLaConfiguracion:
    @pytest.fixture(scope="class")
    def ajustes(self):
        return json.loads(AJUSTES.read_text(encoding="utf-8"))

    def test_el_gancho_solo_corre_en_la_nube(self, ajustes):
        (h,) = ajustes["hooks"]["PreToolUse"][0]["hooks"]
        assert ajustes["hooks"]["PreToolUse"][0]["matcher"] == "Bash"
        assert h["command"].startswith('[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0;')
        assert ".claude/hooks/permitir_en_la_nube.py" in h["command"]
        assert GANCHO.is_file()

    def test_lo_prohibido_vale_en_todas_partes(self, ajustes):
        deny = set(ajustes["permissions"]["deny"])
        assert {
            "Bash(git push --force*)",
            "Bash(git push * motor-glosas)",
            "mcp__github__merge_pull_request",
            "Read(./.env)",
            "Read(./config/entidades.credenciales.json)",
            "Read(./data/github_token.txt)",
            "Agent",
            "Workflow",
        } <= deny

    def test_no_permite_nada_para_todas_las_sesiones(self, ajustes):
        """Un `allow` aquí valdría también en el PC: ahí la sesión local pide
        permiso antes de cada comando (CLAUDE.md)."""
        assert not ajustes["permissions"].get("allow")
