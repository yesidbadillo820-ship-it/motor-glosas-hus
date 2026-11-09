### La exposición integral del Motor de Glosas (09-11)

**Lo que pidió Yesid el 09-11-2026.** Una exposición completa y fácil de entender de
todo el proyecto, para alguien que nunca lo vio:
- qué es, qué problema resuelve, cómo funciona, qué puede hacer y qué valor aporta;
- vista desde el negocio, el auditor, el usuario y la tecnología;
- separando lo verificado, lo que falta validar, lo experimental y lo propuesto;
- sin tocar la lógica del motor ni abrir frentes de desarrollo.

**Lo que se entregó:** `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`, de unos 2.900
renglones.
- Lleva los 13 capítulos que pidió, más el glosario y seis anexos.
- Sirve como manual general, presentación institucional, guía para auditores nuevos,
  base para desarrolladores e inventario funcional.

**Cómo se hizo:**
- Se leyeron el código, las pruebas, la bitácora, el registro de decisiones, los
  documentos de `docs/` y el historial de PR.
  - Las cifras se contaron sobre el código del commit `b0f85a00`: 969 rutas en 90
    grupos, 214 servicios, 180 herramientas, 62 lanzadores y 39 bots en el catálogo.
  - Las pruebas son las de la batería del 06-11: 25.451.
- Cada funcionalidad lleva su marca de madurez y su respaldo:
  - ✅ en uso con casos reales;
  - 🟡 probada, pero sin uso real suficiente;
  - 🧪 experimental;
  - 📝 propuesta.
- Ante la duda se puso la marca más prudente.
- Los anexos A a D (rutas, servicios, herramientas y bots) salen de la descripción que
  trae cada archivo. Ningún renglón se escribió de memoria.
- Se comprobó que los 335 archivos citados existen y que los 17 enlaces del índice
  llevan a su capítulo.
- No lleva claves, direcciones internas, correos ni números de factura reales: los
  escenarios son ficticios y lo dicen.

**Lo que el documento dice con todas las letras:**
- **El escrito de la IA todavía necesita revisión humana.** La última calificación a
  mano es del 28-10: 73 de 100 puntos y 18 % radicable sin tocar. No hay otra
  calificada después de los arreglos de noviembre.
- **Lo construido el 06-11 espera su prueba en el PC:** la entrada única, el buzón y
  MUTUAL SER factura por factura.
- Los riesgos de la auditoría del 06-11 siguen abiertos.
- Lo experimental no se presenta como capacidad actual.

**Lo que confirmó la foto de la pantalla de Diagnóstico del PC** (la mandó Yesid el
09-11, con el mensaje «antropic me sale que estas ok configurada»):
- el PC corre el código `b0f85a0`, el de la fusión del PR #1099, con un solo motor en
  el puerto 8080;
- Groq es el principal (`gpt-oss-120b` y de respaldo `gpt-oss-20b`);
- Anthropic dio «API key OK · ping exitoso»: Claude responde por la ruta configurada;
- **Gemini dio HTTP 402: se le acabó el crédito prepagado**;
- en la base hay 7.738 glosas, 27 usuarios y 14 contratos, y el índice de soportes
  tiene 124.652 facturas;
- solo 1 contrato tiene su PDF subido (86 cláusulas sacadas).

Todo eso quedó en el Anexo F, en una tabla. Los trozos de las claves que enseña la
pantalla no se copiaron.

**Lo que esa foto corrigió del documento.** Decía que el PDF escaneado lo leían
Gemini o Tesseract. Según el código (`pdf_service.py`, `extraer_con_ocr`), el motor
lo lee primero con Claude y, si Claude falla, con Gemini. Tesseract solo lo usan
programas del PC, como `tools/auditar_devoluciones_eps.py`. Ya está corregido en A4,
en el capítulo 5 y en los riesgos del capítulo 11.

**Lo que sigue sin verificar:**
- cuántas glosas se contestaron con el motor, la plata recuperada y cuántos usuarios
  lo usan cada día;
- si `SECRET_KEY` es propia, y cómo están las banderas `AUTO_PILOT_ENABLED`,
  `QUALITY_GATE_ENABLED` e `IA_RUTA_CLAUDE`, porque la foto no las muestra;
- cuántas respuestas del motor terminaron levantadas.

**Ojo con los diagramas:** los tres diagramas Mermaid se revisaron a mano. No se
pudieron dibujar aquí, porque no se permitió bajar la librería de internet. GitHub
los dibuja, y los dos principales llevan además su versión en texto.

**La versión en Word (09-11).** Yesid la pidió «para presentarlo»:
`docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.docx`.
- Va con el membrete de SINAC (habilidad oficios-sinac, plantilla sin tocar) y en
  Bookman Old Style: 11 puntos el texto y 10 las tablas.
- Trae el índice con enlaces a cada capítulo. Los títulos aparecen en el panel de
  navegación de Word.
- Las tablas repiten su encabezado en cada hoja.
- Lleva seis figuras dibujadas aparte, con un HTML propio y sin bajar nada de
  internet:
  - los tres diagramas Mermaid; el recorrido de una factura va partido en dos, para
    que la letra se lea en hoja carta;
  - los dos dibujos en texto que no caben a lo ancho de la hoja: la integración en
    el hospital y cómo se lanza un bot.
- No repite la versión en texto de los dibujos, porque en Word el dibujo sí se ve.
- Se revisó pasándolo a PDF con LibreOffice: 142 hojas, el membrete sin tapar y cada
  figura con su pie en la misma hoja. Aquí no hay Bookman Old Style, así que en Word
  saldrán algunas hojas más.
- Las piezas para volver a generarlo están en `docs/exposicion/`: el programa, el
  dibujo de las figuras y las imágenes.

**Las diapositivas en Gamma (09-11).** Yesid preguntó «como usar este word en
gamma para que me haga unas diapositivas».
- Gamma importa el .docx, pero lo resume y reescribe, y en el plan gratis hace unas
  10 diapositivas por vez. Así se perderían las marcas de madurez y las cifras
  honestas.
- Por eso se armó `docs/exposicion/GUION_DIAPOSITIVAS_GAMMA.md`: 10 diapositivas
  sacadas de la exposición sin agregar nada, para pegar en Gamma con «Pegar
  texto».
- Lleva la medición del 28-10 (73 %) y lo que falta validar, para que la
  presentación no venda lo experimental como capacidad actual.
- Los pasos están en `docs/exposicion/README.md`.

#### PENDIENTE

- **De Yesid:** leer el documento y decir qué no corresponde con la operación real. Se
  corrige ahí mismo.
- Las mismas decisiones abiertas de antes: P-176 y si la glosa ratificada es «cerrada»
  o «abierta».
- **Comprobar en el PC:** si `SECRET_KEY` es la propia.
- **Decide Yesid: Gemini sin crédito.** Hoy el OCR de los PDF escaneados depende solo
  de Claude: si Claude falla, el soporte escaneado queda sin leer. Volver a tener
  respaldo es decisión suya, porque por G-24 no hay gasto nuevo. Mientras tanto, el
  soporte escaneado que el escrito no cite se revisa a mano.

#### LO QUE SIGUE

- **Abrir el Word en el PC** y mirar que la letra y las figuras se vean bien. Si se
  necesita en PDF, se saca desde Word con «Guardar como PDF», para que conserve la
  letra Bookman.
- **Si cambia el .md:** se corre `python docs/exposicion/md_a_docx_sinac.py` y se sube
  el .docx nuevo junto con el .md.
- **Si cambia un dibujo:** se edita `docs/exposicion/diagramas.html` y se corre
  `node docs/exposicion/dibujar_diagramas.js`.
- Actualizar las cifras y las marcas de madurez cuando:
  - se corra una batería calificada a mano;
  - se pruebe en el PC lo del 06-11.

#### CHANGELOG

- **Nuevo:** `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`.
- **Nuevo:** `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.docx`, la versión en Word.
- **Nuevo:** `docs/exposicion/`, con lo necesario para volver a generar el Word:
  - `md_a_docx_sinac.py`: arma el Word sobre la plantilla, solo con la biblioteca
    estándar de Python;
  - `diagramas.html` y `dibujar_diagramas.js`: las figuras, que se sacan con
    Playwright;
  - `img/`: las seis figuras en PNG, reducidas a 96 colores (427 KB);
  - `GUION_DIAPOSITIVAS_GAMMA.md`: el guion de 10 diapositivas para Gamma.
- No se tocó la lógica del motor, sus pruebas ni la configuración.
