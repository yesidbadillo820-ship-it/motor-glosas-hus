### Plugins para Claude: cuáles sirven al proyecto y cuáles apagar (29-10)

**Qué pidió Yesid:**
- Primero, cómo instalar cinco: «playwright, omniroute, headroom, palacio
  mental, frontend desing … cmo hago para instarlos y colocartelos».
- Después: «revisa en todos los catalogos de plugins y ayudame a identificar
  para instalar los mejores que nos ayuden con todo este proyecto».

**Lo que se hizo:**
- Se le explicó dónde se instala cada cosa, según la documentación oficial
  de Claude Code:
  - en el PC, con la app de escritorio, en + → Add plugins, o con
    `claude plugin install … --scope user`. Nunca con alcance `project` ni
    `local`, porque escriben dentro de `C:\motor-glosas\repo`;
  - en la nube (claude.ai/code) **no cargan plugins**. Lo que sí llega son
    los conectores de claude.ai, las skills subidas a claude.ai y lo que el
    repositorio trae en `.claude/skills`, `.claude/agents` y `.claude/commands`.
- Activó frontend-design y playwright con la tarjeta del chat.
- Se recorrieron los catálogos con seis agentes: su cuenta (Anthropic
  Directory), el oficial `claude-plugins-official`, Knowledge Work, Claude for
  Healthcare y los de terceros que nombró. Un crítico revisó la propuesta
  contra las reglas de este archivo.

**Lo que se encontró:**
- **Su cuenta tiene unos 95 plugins activados**, la mayoría ajenos al HUS:
  videos, inversiones, ventas, anuncios, Unity, etc. Varios mandan archivos o
  textos a nubes de terceros: browser-use (nube), tinyfish, brightdata,
  nimble, zapier, box, exa, tavily, gc-ai y unstructured. Se le propuso
  apagar unos 90.
  - Se conservan: security-guidance, frontend-design y playwright.
  - Para que él decida: data, pdf-viewer, finance, cowork-plugin-management,
    canva y adobe. Canva y adobe sirven solo para los proyectos personales.
- **Las sesiones locales de Claude en el PC no arrancan.** Desde el 22-10 la
  red del HUS corta `api.anthropic.com` (nota
  `2026-10-21_1104_opencode-sigue-…`, bloque del 22-10). Hasta que arranquen,
  ningún plugin instalado en el PC hace nada. No hay nota posterior que diga
  que ya se arregló.
- **Lo que sí rinde hoy:**
  - el conector **PubMed** de Anthropic, que también llega a la nube: da
    referencias médicas comprobables para las glosas de pertinencia (CL), sin
    inventar artículos. En la búsqueda nunca van nombres ni documentos de
    pacientes;
  - **subir su skill `contexto-cartera-hus`** a claude.ai, que es la G-37 y
    sigue pendiente: le sirve más que cualquier plugin de memoria.
- **Lo que no conviene:**
  - Claude for Healthcare: es de EE. UU. (ICD-10-CM, CPT, CMS) y propondría
    códigos que no son CIE-10 ni CUPS. Su propio README dice «experimental».
  - El headroom de chopratejas: reescribe cada pedido, deja un servicio
    corriendo y tiene telemetría.
  - MemPalace y los demás plugins de memoria: guardan otra copia de las
    conversaciones, con datos de pacientes, y compiten con la bitácora. Lo
    del 09-10 fue justo una «regla» que el modelo guardó por su cuenta.
  - OmniRoute.
  - EasyPDF y GetSearchablePDF: suben los PDF completos a terceros.
  - semgrep: sube los archivos.
  - commit-commands: empujaría directo a `motor-glosas`, que se autodespliega
    al PC.
- **Lo que ningún catálogo cubre:** CIE-10 como se usa en Colombia, CUPS,
  SOAT, la Circular 022/2023, la Ley 1581 y los portales (COOSALUD, SIMED,
  DGH, Mutual Ser, FOMAG). Eso lo sigue cubriendo el motor.

**Propuestas de Claude, sin decidir** (van en «PENDIENTE»):
- Copiar dos revisores de pr-review-toolkit, silent-failure-hunter y
  pr-test-analyzer, a `.claude/agents` del repositorio. La licencia
  Apache-2.0 lo permite, con la atribución. Así llegan a todas las sesiones
  en la nube.
- `BITACORA.md` tiene 27.217 renglones y el arranque pide leerla en cada
  chat. Leer solo el «0) MAPA» y la carpeta `bitacora/` ahorraría más cupo
  que cualquier plugin. Cambia el protocolo de arranque: si lo aprueba, se
  revisan también `AGENTS.md` y `.opencode/commands/`.
- Agregar a `.gitignore` los archivos que dejan algunos plugins al correr
  dentro de una copia del repositorio: `notes/*.digest.md`, `docs/mindpowers/`,
  `.duckdb-skills/`, `session-report-*.html` y `.claude/hookify.*.local.md`.
  El autodespliegue hace `git reset --hard` sin `git clean`, así que no los
  borra.

#### PENDIENTE

- Que Yesid apague los plugins que no sirven, en
  claude.ai/customize/plugins. Desde aquí no hay herramienta para hacerlo.
- Que decida las tres propuestas de arriba.
- Que active el conector PubMed, si lo quiere.
- Subir la skill `contexto-cartera-hus`
  (`tools\EMPAQUETAR_SKILLS_CLAUDE.cmd`, sesión normal). Es la G-37.
- Si algún día arrancan las sesiones locales en el PC, mirar los opcionales:
  - session-report: muestra en qué se va el cupo, pero cuesta tokens cada vez
    que se corre;
  - el Headroom del catálogo, de Stefan Petrovici, para archivos grandes;
  - security-guidance con un modelo más barato
    (`SECURITY_REVIEW_MODEL`, en alcance user).
- Sin comprobar en el PC: Node, Git Bash y si `python3` responde.

#### LO QUE SIGUE

- Lo que Yesid escoja entra a `docs/DECISIONES_DEL_AUDITOR.md` con su frase y
  la fecha. Lo de `.claude/agents` y lo del `.gitignore` viajan con el
  siguiente cambio de código.
