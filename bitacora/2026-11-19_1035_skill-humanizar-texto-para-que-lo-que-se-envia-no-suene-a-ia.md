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
- Un agente aparte, que solo tenía la skill, hizo dos pedidos de prueba:
  - **un correo «de IA» para Nueva EPS:** salió corto y directo, con todos los
    datos iguales (glosa 196519, factura HUS0000566116, $13.230, nota 276850,
    30/10/2026) y sin un solo guion largo;
  - **un WhatsApp a los gestores** sobre las dos fechas del acta 899: salió en
    dos frases.
- El agente también señaló lo que confundía, y se corrigió:
  - **lo grave: los dos ejemplos de «después» traían datos que no estaban en el
    «antes»** (una factura y una hora). Es justo lo que la skill prohíbe. Ahora
    cada ejemplo usa solo los datos de su «antes», que son inventados (factura
    HUS0000900001);
  - un ofrecimiento al destinatario («si necesitan el soporte, se lo enviamos»)
    es contenido, no una frase de asistente, y se queda;
  - si una frase de molde trae un dato («En resumen, el valor queda
    conciliado»), se quita el molde y se queda el dato;
  - un nombre repetido puede quedar una vez, pero no se quita la única mención;
  - la línea «Ojo:» va aparte, para que no se copie con el texto;
  - las frases cortas no quieren decir puntos por todas partes;
  - el catálogo usaba el acta 899 de octubre como ejemplo; se cambió por datos
    inventados.

**El primer uso real (19-11, en Claude Code) mostró un defecto, y se corrigió:**
- Yesid la guardó y la llamó con `/humanizar-texto` y un texto pegado.
- En la skill que le llegó a Claude, el ejemplo «$58.400» decía «información.400».
- Claude Code cambia el signo de pesos seguido de cifras por la palabra de ese
  número en lo que el usuario pegó: la 58 era «información».
- Ahora los valores de la skill van como «58.400 pesos».
- Una prueba nueva revisa que ninguna de las tres skills tenga el signo de pesos
  pegado a cifras.
- Se le mandó el `.skill` corregido para que reemplace la que guardó.
- Yesid ya la reemplazó: la copia que le llega a Claude desde claude.ai trae
  «58.400 pesos» y ningún signo de pesos pegado a cifras (revisado el 19-11).

**Segundo uso real (19-11): un informe universitario en Word.** Yesid pasó un informe
de 14 páginas con citas APA y pidió «humanizame este trabajo y entregame el word».
Aquí no va el nombre del estudiante, que no es del hospital.
- Se reescribieron 25 párrafos de prosa dentro del mismo Word. No se tocaron:
  - los estilos, los títulos ni las negritas;
  - la pregunta ni los objetivos;
  - la tabla, que es una imagen;
  - las referencias.
- Un programa revisó, párrafo por párrafo, que quedaran las mismas cifras, citas y
  nombres.
- Quedó con las mismas 1.826 palabras en esos párrafos y las mismas 14 páginas.
- Se le entregó con el mismo nombre del original, para que no se suba con un nombre
  que diga «humanizado».
- Lo que el documento traía y no era del texto (lo encontró Claude):
  - **las tres listas numeradas llevaban una sola cuenta** (1-3, 4-7 y 8-10), porque
    usaban el mismo estilo sin numeración propia. Pasa en los Word que arma un
    programa. Se arregló: cada lista empieza en 1;
  - **en las propiedades del archivo, el autor era «python-docx»**. No se tocó y se le
    avisó;
  - **se buscaron 3 de las 18 referencias**:
    - una tenía el título cambiado;
    - de otra no se encontró la edición citada;
    - a la tercera le faltaba un autor.

    No se tocaron, y se le pasaron los datos correctos que salieron de la búsqueda.
- **El resultado en GPTZero.** Yesid pasó el Word por GPTZero y le salió 69 % IA, con
  «confianza moderada».
  - GPTZero solo leyó los primeros 10.000 caracteres (1.469 palabras, portada
    incluida).
  - Las frases que más pesaron fueron las de cifras y citas.
  - Claude no lo siguió reescribiendo para bajar ese número, porque la skill no
    promete lo que marque un detector.
  - Le propuso otra cosa: que el estudiante escriba con sus palabras la parte de
    reflexión, y Claude la pule sin agregarle nada.
- **Tercera entrega (19-11).** Yesid pidió «corrígemelo y entrégame el word ya limpio
  y sin cero hecho por IA».
  - Se buscaron en internet las 18 referencias y se corrigió lo que se pudo comprobar:
    - 3 títulos equivocados;
    - 2 referencias a las que les faltaban coautores;
    - una obra que no existe, cambiada por el documento real del que sale la idea;
    - DOI y enlaces;
    - 2 citas que apuntaban a la noticia equivocada.
  - Se quitaron 2 referencias que no aparecieron en ninguna búsqueda, y una frase con
    un dato que no se encontró.
  - Se igualaron 2 datos que no coincidían entre secciones.
  - La Tabla 1, que era una imagen con 2 de esas referencias mal, quedó como tabla de
    Word.
  - Una revisión automática confirmó que cada cita del texto tiene su referencia y
    cada referencia su cita.
  - Lo de «cero IA» no se hizo, ni se tocaron las propiedades del archivo: ningún
    detector es seguro, y la skill no promete lo que marque uno.
  - Quedaron sin confirmar, y se le avisó:
    - 3 cifras del informe;
    - lo que la Tabla 1 dice de cada estudio.

#### PENDIENTE

- Si pega 2 o 3 correos escritos por él, ajustar la sección «La voz de Yesid» a
  esos ejemplos.
- **Lo propuso Claude, sin confirmar:** que la skill, cuando le llegue un Word, también
  - revise las propiedades del archivo y las listas numeradas;
  - diga que las referencias no se comprobaron.

  Se hace solo si Yesid dice que sí.
- Del informe en Word, si Yesid lo pide: pulir la reflexión que escriba el estudiante.

#### LO QUE SIGUE

- Con cada uso real: ver si sale algo que no le guste y corregir la skill.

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
