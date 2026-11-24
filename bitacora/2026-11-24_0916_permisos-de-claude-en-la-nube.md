### Permisos de Claude en la nube: el trabajo diario corre sin preguntar (24-11) (Claude Code)

**De dónde salió.** En este chat, el sistema frenó tres veces el commit de la nota
de la bitácora («Destructive or Unwanted Actions»). Yesid: «permitir a todo». Se
le preguntó qué dejar permitido y escogió «Lo del trabajo diario
(Recomendado)»: git add, commit y push normales, la batería (verificar.sh,
pytest, ruff) y los scripts de `tools/`. Quedó como G-55: el número G-54 ya lo
había tomado otra sesión ese mismo día.

**Lo que se encontró antes de hacerlo.** La forma corriente es una regla
`allow` en `.claude/settings.json`, pero esa regla la lee también una sesión
local en el PC de cartera (el autodespliegue deja `C:\motor-glosas\repo` igual a
GitHub). Allí:
- la sesión local pide permiso antes de cada comando (CLAUDE.md);
- no se corre git en `C:\motor-glosas\repo`;
- los robots que suben a portales o a DGH solo corren con su piloto y con la
  orden de Yesid.

Con la regla, un robot de `tools/` habría corrido allí sin preguntar.

**Cómo quedó:**
- `.claude/hooks/permitir_en_la_nube.py` (nuevo) es un gancho que Claude Code
  corre antes de cada comando de Bash.
  - **Solo actúa en la nube**, donde existe `CLAUDE_CODE_REMOTE=true`. En el PC no
    hace nada.
  - Si todas las partes del comando son del trabajo diario, contesta «allow» y el
    comando corre sin preguntar. Si no, no contesta, y decide el modo de siempre.
    Nunca bloquea nada.
- `.claude/settings.json` (nuevo):
  - el gancho;
  - lo prohibido, que vale en la nube y en el PC: push --force o a `motor-glosas`,
    borrar ramas, fusionar un PR o dejarle la fusión automática, leer `.env`,
    `config/entidades.credenciales.json` y `data/github_token.txt`, y los
    agentes y flujos (G-38).

**Comprobado:**
- El gancho se dispara en esta misma sesión: se le puso un centinela, se corrió
  un comando y el centinela quedó escrito. Después se quitó.
- Con el mismo JSON que le pasa Claude Code:
  - deja pasar el commit, el push a la rama de trabajo y la batería;
  - no contesta ante push --force, push a `motor-glosas`, `cat .env` ni `rm -rf`;
  - sin la variable de la nube no hace nada.
- Lo prohibido ya rige en esta sesión: las herramientas de fusionar un PR
  desaparecieron apenas se guardó el archivo.
- `tests/test_tools/test_permitir_en_la_nube.py`: 37 pruebas.

#### PENDIENTE
- Qué tan seguido evita el freno del commit en una sesión nueva: se ve en el
  próximo chat.

#### LO QUE SIGUE
- Que Yesid fusione el PR. Desde la siguiente sesión en la nube, el trabajo
  diario corre sin preguntar.

#### CHANGELOG
- `.claude/hooks/permitir_en_la_nube.py` (nuevo): `es_trabajo_diario(comando)`,
  `decision(datos, entorno)` y `main()`.
- `.claude/settings.json` (nuevo): `permissions.deny` y el gancho `PreToolUse`
  de Bash.
- `tests/test_tools/test_permitir_en_la_nube.py` (nuevo).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-55.
