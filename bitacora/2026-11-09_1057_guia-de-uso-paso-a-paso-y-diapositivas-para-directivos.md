### La guía de uso paso a paso y las diapositivas para directivos (09-11)

**Lo que pidió Yesid el 09-11-2026:** «hazme la versión de 20 diapositivas para
directivos, y una version completa de una guia paso a paso de como usar el motor y
que hace cada boton y como funciona».

**1. Las 20 diapositivas para directivos:**
`docs/exposicion/GUION_DIAPOSITIVAS_GAMMA_DIRECTIVOS.md`.
- Están separadas por `---`, para pegarlas en Gamma igual que las 10 del guion
  anterior. En el plan gratis de Gamma se pegan en dos tandas: de la 1 a la 10 y de
  la 11 a la 20.
- Todo sale de la exposición, sin agregar nada. Al cotejarlas se corrigieron tres
  frases que decían más de lo comprobado:
  - «más de 1.000 cambios aprobados»: la cuenta real es que la numeración de los
    cambios llega al #1100;
  - «27 usuarios»: son cuentas creadas, no usuarios activos;
  - MUTUAL SER factura por factura ya está construido, pero le falta su primera
    corrida en el PC.
- Llevan la medición del 28-10 (73 %), lo que falta validar, los riesgos y lo que se
  recomienda decidir.

**2. La guía de uso:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y su Word con el
membrete SINAC, `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx`.
- Son 1.249 renglones y 29 capturas, en siete capítulos:
  1. cómo entrar y moverse;
  2. el día a día, paso a paso;
  3. las 12 pantallas del menú;
  4. las 24 de «Más herramientas»;
  5. las que se abren desde otras;
  6. preguntas y mensajes del motor;
  7. palabras que conviene conocer.
- Cada pantalla dice para qué sirve, quién la ve según el rol y qué hace cada botón.
- **Cómo se hizo, para no inventar ningún botón:**
  - se arrancó una copia del motor aquí, con una base ficticia;
  - un programa entró como administración y recorrió las 43 pantallas, sacando los
    títulos, los botones con sus ayudas y los campos tal como aparecen;
  - se abrieron la ficha de una glosa en la bandeja y «Subir Excel» con un libro de
    Cartera ficticio;
  - se analizó una glosa ratificada ficticia: el texto fijo no usa IA y deja ver el
    resultado con sus botones.
- **Lo que se verificó en el código:**
  - quién ve cada pantalla (`V2.veLaHerramienta`);
  - qué botón sale en la ficha según el rol (`accionesDe` de `v2-bandeja.js`);
  - los permisos de lanzar bots y de subir lotes (`get_auditor_o_superior`);
  - el freno de 5 entradas por minuto;
  - qué borra «Borrar todo»;
  - los textos de los avisos.
- Quedó en Word con el mismo generador de la exposición
  (`docs/exposicion/md_a_docx_sinac.py`), que ahora acepta imágenes con la forma
  normal de Markdown. La exposición se volvió a armar con él y su documento salió
  idéntico.
- En PDF con LibreOffice son 66 hojas, con el membrete sin tapar y cada figura con su
  pie. En Word, con Bookman, salen algunas más.

**Lo que se cuidó en las capturas:**
- **Datos.** Al arrancar en una base vacía, el motor crea solo las 24 cuentas reales
  del equipo, con nombre y correo (`app/main.py`, `USUARIOS_CORPORATIVOS`). En la
  base de prueba se cambiaron por «Gestor ficticio 01…24» antes de tomar las
  capturas finales.
- **Contratos.** Los números de contrato de la tabla de contratos se cambiaron por
  números de ejemplo. El del resultado del análisis sale de los archivos de datos del
  código, así que en esa captura se tapó.
- **Pantallas que van solo con texto:**
  - Contratos, Malla contractual y Radicación ante entidades: muestran contratos
    reales, una ruta del servidor y enlaces a los portales;
  - Soportes y Mis glosas: traen una ruta del servidor y un nombre real escritos en
    la propia pantalla;
  - Diagnóstico y Radicar en portales: aquí salen en rojo por falta de claves, lo
    que en el PC no pasa.
- Las capturas se redujeron a 1.366 px y 128 colores: 3 MB en total.
- Los archivos que dejó el motor de prueba en `data/` se borraron. Nada de eso se
  sube.

**Lo que se vio de paso, para Yesid:**
- **Las claves iniciales.** Las cuentas que crea el motor llevan como clave inicial
  la parte del correo antes de la @, y en el primer ingreso piden cambiarla. Una
  cuenta que nunca ha entrado conserva esa clave, que se adivina fácil.
  `tools/revisar_claves_iniciales.py` dice cuáles siguen así. Conviene correrlo en
  el PC.
- Al recorrer la pantalla «Inteligencia» la página dio el error `INTEL is not
  defined`. Fue en la copia de prueba y no se investigó.

#### PENDIENTE

- **De Yesid:** leer la guía y decir qué no coincide con lo que ve en el PC. Se
  corrige ahí mismo.
- **Correr `tools/revisar_claves_iniciales.py` en el PC**, para ver si alguna cuenta
  sigue con la clave inicial.
- El error `INTEL is not defined` de «Inteligencia» en la copia de prueba: mirar si
  también sale en el PC.

#### LO QUE SIGUE

- **Si cambia una pantalla**, se actualiza su parte en la guía y se vuelve a armar el
  Word con:

  ```
  python docs/exposicion/md_a_docx_sinac.py --md docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md --salida docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx
  ```

- **Para volver a tomar las capturas,** el método está en `docs/guia/README.md`.
  Antes de tomarlas, siempre se cambian las cuentas y los contratos de la base de
  prueba.

#### CHANGELOG

- **Nuevo:**
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y `.docx`;
  - `docs/guia/img/` (29 capturas) y `docs/guia/README.md`;
  - `docs/exposicion/GUION_DIAPOSITIVAS_GAMMA_DIRECTIVOS.md`.
- **Cambia:** `docs/exposicion/md_a_docx_sinac.py`.
  - Acepta imágenes `![pie](ruta)`, con la ruta relativa al `.md`.
  - La portada se reconoce por el título `#`, no por su texto.
  - El título del Word sale del documento.
  - La exposición armada con el cambio da el mismo `document.xml`.
- No se tocó la lógica del motor, sus pruebas ni la configuración.
