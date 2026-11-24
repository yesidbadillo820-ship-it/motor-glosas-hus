"""Permiso para el trabajo diario de Claude, solo en la nube (G-55, 24-11-2026).

Yesid, 24-11-2026. Se le preguntó qué dejar permitido para que el sistema no
frene a Claude, como pasó tres veces con el commit de la bitácora, y escogió
«Lo del trabajo diario»:
- git add, commit y push normales;
- la batería (`scripts/verificar.sh`, pytest, ruff);
- los scripts de `tools/`.

**Solo en la nube** (`CLAUDE_CODE_REMOTE=true`). En el PC de cartera este gancho
no hace nada, porque allí:
- la sesión local pide permiso antes de cada comando (CLAUDE.md);
- no se corre git en `C:\\motor-glosas\\repo`;
- los robots que suben a portales o a DGH solo corren con su piloto y con la
  orden de Yesid (AGENTS.md, secciones 3 y 4).

Una regla de `permissions.allow` en `.claude/settings.json` no distingue el PC
de la nube: habría dejado correr esos robots sin preguntar. Por eso es un gancho.

Cómo funciona. Claude Code le pasa a este gancho (PreToolUse, Bash) el comando
que Claude va a correr.
- Si TODAS sus partes son del trabajo diario y ninguna toca lo prohibido,
  contesta «allow» y el comando corre sin preguntar.
- Si no, no contesta nada, y decide el modo de permisos de siempre.

Ante la duda no permite, y nunca bloquea nada: un comando que antes corría sigue
corriendo igual. Lo prohibido también está en `permissions.deny`, que vale en la
nube y en el PC.
"""

from __future__ import annotations

import json
import os
import re
import sys

MOTIVO = "Trabajo diario de Claude en la nube (G-55, decisión de Yesid del 24-11-2026)"

# Lo que Claude corre cada día. Cada parte del comando tiene que ser una de estas.
_PERMITIDO = tuple(
    re.compile(p, re.DOTALL)
    for p in (
        r"cd(?:\s+\S+)?",
        r"(?:echo|printf|true)\b.*",
        r"git\s+(?:status|diff|log|show|fetch|add|commit|push|rev-parse|rev-list"
        r"|merge-tree|merge\s+--ff-only|branch\s+--show-current)\b.*",
        r"(?:bash\s+)?scripts/verificar\.sh\b.*",
        r"(?:\S*/)?python3?\s+(?:-I\s+)?(?:-m\s+(?:pytest|ruff)\b|tools/\S+\.py\b).*",
        r"(?:\S*/)?(?:ruff|pytest)\b.*",
    )
)

# Lo prohibido, en cualquier parte del comando: las claves. CLAUDE.md: «las
# claves no se leen».
_CLAVES = re.compile(r"\.env\b|entidades\.credenciales|github_token", re.IGNORECASE)

# Lo prohibido en un push: forzarlo, borrar una rama o tocar la rama principal.
_PUSH_PROHIBIDO = re.compile(
    r"--force|--delete|--mirror|(?:^|\s)-[a-zA-Z]*f[a-zA-Z]*(?:\s|$)"
    r"|(?:^|\s)\+\S|(?:^|\s):\S|\bmotor-glosas(?:\s|$|:)"
)

_SEPARADORES = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")
_VARIABLE_DELANTE = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)+")
_TIMEOUT_DELANTE = re.compile(r"^timeout\s+\d+[smh]?\s+")


def _parte_permitida(parte: str) -> bool:
    parte = _TIMEOUT_DELANTE.sub("", _VARIABLE_DELANTE.sub("", parte.strip()))
    if not parte:
        return True
    if re.match(r"git\s+push\b", parte) and _PUSH_PROHIBIDO.search(parte[len("git push") :]):
        return False
    return any(p.fullmatch(parte) for p in _PERMITIDO)


def es_trabajo_diario(comando: str) -> bool:
    """¿Todas las partes del comando son del trabajo diario y ninguna toca lo
    prohibido? Ante la duda, no."""
    if not comando or not comando.strip() or _CLAVES.search(comando):
        return False
    return all(_parte_permitida(p) for p in _SEPARADORES.split(comando.strip()))


def decision(datos: dict, entorno: dict) -> dict | None:
    """Lo que contesta el gancho, o None si no contesta (decide el modo de siempre)."""
    if entorno.get("CLAUDE_CODE_REMOTE") != "true":
        return None
    if datos.get("tool_name") != "Bash":
        return None
    comando = str((datos.get("tool_input") or {}).get("command") or "")
    if not es_trabajo_diario(comando):
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": MOTIVO,
        }
    }


def main() -> int:
    try:
        datos = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    respuesta = decision(datos if isinstance(datos, dict) else {}, dict(os.environ))
    if respuesta:
        print(json.dumps(respuesta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
