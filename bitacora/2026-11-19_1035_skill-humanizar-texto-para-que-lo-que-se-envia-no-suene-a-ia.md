### Skill «humanizar-texto»: que lo que Yesid envía o firma no suene a IA (19-11)

**Qué pidió Yesid:** mandó un video de Instagram («Le pedí a Claude que humanice mis
textos y me montó su propia skill "humanizar"…») y escribió: «necesito que me ayudes
hacer esto para crear el skill y que empiece a funcionar ya».

**Qué muestra el video** (se leyó cuadro por cuadro; el audio no se pudo pasar a
texto):
1. pedirle a Claude que humanice todo lo que se escriba de ahí en adelante;
2. que vaya a la página de Wikipedia «Signs of AI writing» y saque cada patrón que
   delata a una IA;
3. con `/skill-creator`, armar la skill «humanizar-texto» y guardarla.

**Lo que se hizo:**
- `docs/skills_claude_ai/humanizar-texto/`, junto a `contexto-cartera-hus`, porque
  es para los chats de claude.ai:
  - `SKILL.md`: cuándo se usa (también cuando se pide redactar un correo o un
    mensaje para enviar), el proceso, la voz de Yesid, lo que nunca se toca, la
    lista de chequeo y dos ejemplos de su trabajo;
  - `references/patrones-ia.md`: el catálogo de la página de Wikipedia, leído el
    19-11-2026 (versión 1386452058, editada el 18-11-2026), pasado al español.
- **La voz** sale del registro de decisiones:
  - G-15: primero la respuesta;
  - G-16: español claro, de usted;
  - G-19: los datos se copian tal cual.

  Con la regla del proyecto, lo que falte va entre [corchetes] y no se inventa
  nada. Si él pega textos suyos de ejemplo, la skill los imita por encima de esas
  reglas.
- **Lo que trae la página y el video no muestra:**
  - desde septiembre de 2026 algunas IA dejaron el guion largo y llenan el texto de
    comas, con todas las frases del mismo largo;
  - cambiar la palabra por sinónimos («la glosa», «la objeción», «dicho reparo») es
    otra señal;
  - y, según la misma página, un texto formal o con buena ortografía no delata a
    nadie, así que la skill no lo vuelve informal.
- **Las frases en español del catálogo son propuestas**, y van marcadas
  «(propuesto)»: la página está en inglés. Lo que dice cada señal sí sale de la
  página.
- `tools/empaquetar_skills_claude.py` ahora arma tres zip: `humanizar-texto.zip`
  junto a los otros dos. `EMPAQUETAR_SKILLS_CLAUDE.cmd` lo dice.
- **Un defecto que se encontró al empaquetar:** la primera descripción traía «: »,
  que no es YAML válido, y el validador oficial de skills la rechazó. claude.ai la
  habría rechazado igual.
  - La prueba del empaquetador partía el encabezado en el primer «: » y no lo veía.
  - Ahora también lo lee como YAML, para las tres skills.
- Se le entregó `humanizar-texto.skill`, armado con el empaquetador oficial de
  skill-creator, que lo validó.

**Comprobado:**
- Las 12 pruebas del empaquetador pasan.
- Un agente aparte, que solo tenía la skill, hizo dos pedidos de prueba: un correo
  «de IA» para Nueva EPS y un WhatsApp a los gestores. El resultado está en LO QUE
  SIGUE.

#### PENDIENTE

- Que Yesid guarde la skill en claude.ai y la use en un caso real.
- Si pega 2 o 3 correos escritos por él, ajustar la sección «La voz de Yesid» a
  esos ejemplos.

#### LO QUE SIGUE

- Con su primer uso real: ver si sale algo que no le guste y corregir la skill.

#### CHANGELOG

- Nuevo `docs/skills_claude_ai/humanizar-texto/SKILL.md` y
  `references/patrones-ia.md`.
- `tools/empaquetar_skills_claude.py`: `zip_humanizar()` y la salida con los tres
  zip.
- `tests/test_tools/test_empaquetar_skills_claude.py`:
  - la lista `SKILLS`;
  - `test_el_encabezado_se_lee_como_yaml` (salta si no está PyYAML);
  - `test_el_zip_de_humanizar_lleva_la_skill_y_su_catalogo`;
  - `test_la_consola_deja_los_tres_zip`.
- `tools/EMPAQUETAR_SKILLS_CLAUDE.cmd`: el comentario de los tres zip, con CRLF.
