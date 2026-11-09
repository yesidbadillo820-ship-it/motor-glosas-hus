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

**La revisión de las claves del primer día (09-11).** Yesid corrió
`tools/revisar_claves_iniciales.py` en el PC:
- **Resultado:** 27 usuarios revisados; 6 con la clave vieja y ya marcados; 0 con la
  clave vieja sin marcar. La herramienta terminó con «No hay nadie en riesgo».
- **Eso no era cierto.** La marca solo obliga a cambiar la clave, y
  `/auth/cambiar-password` pide nada más que la clave actual, que es la de la regla
  vieja (`app/api/deps.py`, `app/api/routers/auth_router.py`). Quien sepa uno de esos
  6 correos entra, pone una clave suya y se queda con la cuenta.
- **Arreglo de la herramienta:**
  - ahora nombra las cuentas marcadas que siguen con la clave del primer día, con su
    rol, y explica cómo cerrarlas: Configuración → Usuarios registrados → **Pass**,
    con una clave nueva que solo conozca administración;
  - con cuentas así termina en 1, no en 0.
- **Arreglo de sus pruebas:**
  - una prueba nueva lo comprueba;
  - el archivo de pruebas fallaba corrido solo («no such table: usuarios»), porque
    las tablas las creaba otra prueba. Ahora las crea él.

#### PENDIENTE

- **De Yesid:** leer la guía y decir qué no coincide con lo que ve en el PC. Se
  corrige ahí mismo.
- **De Yesid: cerrar las 6 cuentas.** Ya se sabe cuáles son: el 09-11, después de
  fusionar el #1103, Yesid corrió la herramienta nueva en el PC. Las 6 son de gestor
  (AUDITOR) y están activas; **ninguna es de administración**. Los correos no se
  anotan aquí, para no publicar cuáles tienen la clave fácil: los da la herramienta.
  Falta que él:
  1. le ponga a cada una una clave nueva con **Pass**, distinta para cada cuenta. Si
     la persona usa el motor, se la da en privado y al entrar debe cambiarla. Si no la
     usa, basta con la clave nueva sin entregarla;
  2. vuelva a correr la herramienta, que debe decir «No hay nadie en riesgo».

  Qué cuentas quedan activas lo decide él.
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
- **Lo propuso Claude, falta que Yesid decida:**
  - que las cuentas que el motor crea al arrancar (`USUARIOS_CORPORATIVOS`, en
    `app/main.py`) reciban una clave temporal al azar, no la parte del correo;
  - que el primer cambio de clave pida algo más que la clave del primer día.

  Hoy eso solo afecta a una base nueva, pero es la causa de raíz.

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
- **Cambia:** `tools/revisar_claves_iniciales.py`.
  - Nombra las cuentas marcadas que siguen con la clave del primer día y dice cómo
    cerrarlas.
  - Ya no dice «el motor ya los frena».
  - Con cuentas así, sale con 1.
- **Cambia:** `tests/test_tools/test_revisar_claves_iniciales.py`. Lleva una prueba
  nueva, y el archivo crea las tablas que usa.
- No se tocó la lógica del motor ni la configuración.
