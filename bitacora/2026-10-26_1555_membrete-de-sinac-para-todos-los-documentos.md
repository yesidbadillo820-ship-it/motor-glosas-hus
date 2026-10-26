### El membrete de SINAC para todos los documentos que haga Claude (26-10)

**Qué pidió Yesid (26-10-2026).** Mandó `FORMATO_OFICIOS_SINAC.docx`, la hoja
membreteada de SINAC SC SAS:
- tamaño carta;
- logo arriba y la «S» gris de fondo;
- el pie con dirección, NIT, celulares y correo, en Verdana 10.

Preguntó: «como dejar configurado este formato para cada cosa que se pida en
el chat de claude salga con este mismo formato».

**Lo que quedó hecho.**
- **Una habilidad de Claude, `oficios-sinac`**, en
  `.claude/skills/oficios-sinac/`. La usan solas las sesiones de Claude Code
  que trabajan en este repositorio. Lleva:
  - la plantilla tal cual (solo se cambió el autor de las propiedades del
    archivo, que traía el nombre de una persona, por «SINAC SC SAS»);
  - `scripts/armar_oficio.py`, que pone el texto en el cuerpo sin tocar el
    membrete y no necesita instalar nada;
  - `SKILL.md`: cuándo se usa, lo que lleva un oficio y el formato del texto.
    Dice que no se inventa nada: lo que falte va entre corchetes.
- **La misma habilidad empaquetada en un zip** para subirla a claude.ai, para
  que también la usen los chats normales. Se entregó por el chat
  (`oficios-sinac.zip`). Hay que subirla en el apartado de habilidades
  (Skills) de la configuración, con «Ejecución de código y creación de
  archivos» activado.
- **Un arreglo del espacio de arriba.** La plantilla trae 1,74 cm de margen
  superior y el logo va detrás del texto, así que el primer renglón caía
  encima del logo. En el documento que se arma, el texto empieza a 4,2 cm. La
  plantilla no cambia.
- **Decisión anotada:** G-36 en `docs/DECISIONES_DEL_AUDITOR.md`. Lo de a qué
  documentos aplica (escritos formales, no Excel) quedó marcado como «lo
  propuso Claude».

**La letra: Bookman Old Style (26-10, después del PR #1011).** Yesid pidió
cambiar la letra: «como cambiarle aca para que el tipo de letra sea Bookman Old
Style».
- El script ahora la pone en cada renglón del cuerpo: párrafos, viñetas,
  tablas, negrita y cursiva.
- El pie del membrete sigue en Verdana, como viene en la plantilla.
- Una prueba nueva revisa que ningún pedazo de texto quede con otra letra.
- Se entregó el zip nuevo para reemplazar el que ya estaba subido en claude.ai.
- **Ojo:** Word en Windows trae Bookman Old Style, pero el PDF que sale con
  LibreOffice, en un equipo sin esa letra, la cambia por otra parecida. Para
  un PDF fiel, se guarda como PDF desde Word.

**Cómo se comprobó.**
- Se armó un oficio de prueba con destinatario, asunto, tabla, viñetas,
  puntos numerados, cita, firma y una hoja de anexo.
- También se armó un texto de 4 hojas.
- Se vieron convertidos a PDF:
  - el texto no tapa el logo ni el pie;
  - el membrete sale en cada hoja;
  - el salto de hoja no deja hojas en blanco.
- Se abrió también con otro lector de Word (python-docx), sin errores.
- 12 pruebas en `tests/test_tools/test_oficios_sinac.py`. Lo que prueban:
  - el membrete queda idéntico, byte por byte;
  - la plantilla no se modifica;
  - el texto entra completo, con la tabla y el salto de hoja;
  - los demás márgenes no cambian;
  - el contenido vacío y la plantilla perdida dan error;
  - todo el texto va en Bookman Old Style.

#### PENDIENTE
- La primera versión ya quedó subida en claude.ai. Falta que Yesid la reemplace con
  el zip nuevo, el de Bookman Old Style.
- Que confirme si el membrete también aplica a lo que no es un escrito formal.
- El oficio de devolución de la Pre-auditoría (`app/services/oficio_devolucion_pdf.py`)
  tiene su propio encabezado con el logo y no usa esta hoja membreteada.
  Cambiarlo es otro trabajo, y no se hizo.
- Probarlo con un oficio de verdad abierto en Word (aquí se vio con
  LibreOffice).

#### LO QUE SIGUE
- Con el primer oficio real que pida, revisar en Word que el texto caiga bien
  debajo del logo.

#### CHANGELOG
- `.claude/skills/oficios-sinac/` (nuevo): `SKILL.md`,
  `plantilla/FORMATO_OFICIOS_SINAC.docx` y `scripts/armar_oficio.py`.
- `tests/test_tools/test_oficios_sinac.py` (nuevo, 11 pruebas).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-36.
