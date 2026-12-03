### consejos del video 6 para usar Claude (02-12)

Yesid preguntó de qué se trataba el video 6 del 01-12 y después pidió:
«implementa todo lo que trae el video 6 para tener estos consejos claros».

El video (unos 41 minutos, de Andrés, un divulgador de finanzas personales de
México) enseña a usar Claude en ocho pasos:

1. pedir con cuatro partes (rol, contexto, tarea y formato);
2. escoger el modelo (Haiku, Sonnet u Opus);
3. subir documentos e imágenes con contexto;
4. pedir herramientas (artefactos);
5. pedir archivos de Word, Excel y PowerPoint;
6. no creerle todo y pedir la fuente (el modo Investigación);
7. los proyectos;
8. las instrucciones personales y la memoria.

**Lo que se hizo:**

- **La guía** `docs/GUIA_USAR_CLAUDE.md`. Cada consejo trae lo que dice el
  video, lo que ya está hecho en este trabajo y lo que le toca a Yesid, con
  plantillas para copiar: glosa suelta, analizar un archivo, explicar una
  captura, pedir un Excel, un oficio y una presentación, investigar con fuentes
  y pedir una herramienta.
- **La misma guía en Word,** con el membrete de SINAC (habilidad
  `oficios-sinac`): `GUIA_CONSEJOS_CLAUDE_02122026.docx`, 10 hojas. Se revisó
  en PDF hoja por hoja.
- **El constructor de instrucciones** (el consejo 4, aplicado): una página
  privada que arma la instrucción de cuatro partes con 9 plantillas, cuenta los
  [corchetes] que faltan llenar, sugiere el modelo y la copia con un botón.
  También trae la lista para revisar una respuesta y los 8 consejos.
  - Está en https://claude.ai/artifact/EVjcLMVK6H9GdsiGaRB8aB.
  - Se probó en un navegador sin pantalla, a 1280 y a 400 px: sin errores y sin
    desbordarse a lo ancho.
- **Los textos para pegar en claude.ai,** dados en el chat en recuadros (G-54):
  - sus instrucciones personales (consejo 8). Salen de sus decisiones G-15 a
    G-22, G-35, G-36, G-47 y G-54; cada renglón dice de cuál;
  - las instrucciones de un proyecto «Oro (personal)» (consejo 7). Hace falta
    porque la habilidad `contexto-cartera-hus` deja por fuera los frentes
    personales, y el oro es uno.
- **Lo que ya estaba hecho y se conectó en la guía:**
  - en Claude Code: `CLAUDE.md`, el registro de decisiones y la bitácora;
  - en claude.ai: las habilidades de G-37;
  - la regla de la fuente: los mandamientos 2, 3 y 10.

#### PENDIENTE

- Que Yesid pegue sus instrucciones personales en claude.ai, en Configuración →
  Tu Claude → Instrucciones, y diga si les cambia algo. El 02-12 mandó la
  captura de su Configuración: no tiene «General» como la del video. La ruta la
  da la ayuda de Anthropic.
- Que confirme dónde le aparece la memoria. Guías de otras páginas la ponen en
  Configuración → Capacidades → Memoria.
- En su perfil, Claude lo llama «AUD SINAC SC» y el trabajo dice «Ingeniero de
  software». Si la cuenta es solo suya, conviene cambiarlos.
- Que cree el proyecto «Oro (personal)» y suba `GUIA_BOT_ORO.md`. En la última
  línea de sus instrucciones escoge si los informes del oro van con o sin
  membrete: es la P-272, que sigue sin decidir.

#### LO QUE SIGUE

- Si cambia el texto de sus instrucciones personales, anotar en el registro de
  decisiones lo que él decida (con su frase y la fecha).
- Cuando cambien las decisiones, volver a armar las habilidades de claude.ai con
  `tools\EMPAQUETAR_SKILLS_CLAUDE.cmd` (G-37).

#### CHANGELOG

- Nuevo `docs/GUIA_USAR_CLAUDE.md`. Cambio solo de documentación: no toca
  código ni pruebas.
- Fuera del repositorio, en la carpeta temporal del chat (`guia_claude/`):
  - el Word, armado con `.claude/skills/oficios-sinac/scripts/armar_oficio.py`;
  - `a_contenido.py`, que pasa la guía al formato de la habilidad, y
    `constructor.html`, la página publicada.
