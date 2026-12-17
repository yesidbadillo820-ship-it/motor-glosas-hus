### El PR solo al 100 % (G-77, 17-12)

**Qué pidió Yesid.** El 17-12-2026: «vamos hacer una cosa y dejalo como regla solo enviame
un PR cuando ya este al 100% para fusionarlo nunca antes de eso». Y sobre el CI de GitHub:
«todos los pr van a salir rojo cuando sea de billing porque eso se agoto hace rato gracias a
que tu me haces un pr por solo tocar un boton entonces no me da lo free que da githud».

Tiene razón. Según `.github/workflows/ci.yml`, cada subida a un PR abierto corre el CI
completo, y otra vez al fusionarse. Con tantos PR pequeños se acabaron los minutos gratis
del mes.

**Lo que quedó escrito.**
- `docs/DECISIONES_DEL_AUDITOR.md`, **G-77**, con sus dos frases y qué es «al 100 %». Esto
  último lo propuso Claude:
  - la batería completa dio VERDE sobre el último código;
  - adentro van las pruebas, la documentación y la bitácora;
  - la rama está al día con `motor-glosas` y no tiene conflictos;
  - la descripción ya trae el resultado y los pasos del PC.
- `CLAUDE.md`, «Reglas del repo»: la regla. Además, que un PR ya abierto no recibe más
  subidas, salvo un arreglo que pida la batería.
- `AGENTS.md`, paso 5, y `.opencode/commands/cerrar.md`, paso 7: OpenCode ya abría el PR
  solo con el gate en VERDE. Ahora también pide que todo esté listo para fusionar.

**Cómo se aplicó el mismo día.**
- El PR #1551 ya estaba abierto, con la batería corriendo. No se le subió nada más: esta
  regla y la bitácora de las 11 facturas van en la rama del #241, que todavía no tiene PR.
- El PR del #241 se abre solo cuando esté al 100 %.

#### PENDIENTE
- Nada de esta regla. Se cumple en cada PR desde hoy.

#### LO QUE SIGUE
- El PR del #241, cuando esté al 100 %, con esta regla adentro.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: G-77.
- `CLAUDE.md`: la regla en «Reglas del repo».
- `AGENTS.md` (paso 5) y `.opencode/commands/cerrar.md` (paso 7): «al 100 %, nunca antes».
