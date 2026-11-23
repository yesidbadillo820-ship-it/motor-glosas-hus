### Glosín, el robotcito del motor (PN-68) (20-11)

Yesid mandó la captura de una mascota sentada sobre la caja de escribir de otro
programa, y la de «Analizar»: «como haria para tener una mascota interactiva en la
pagina de motor de glosas».

**Cómo se decidió:**
- Se armó un prototipo con tres personajes originales (una hoja de glosa, un
  robotcito y la «S» de SINAC).
- Escogió el robot: «hazlo mas bonito mas cariñoso que de ternura no miedo».
- Lo quiso «encendida» para todos, le puso nombre («Glosín - ese me gusta») y
  pidió los colores del logo («que sus colores sean verde y azul como el logo de
  sinac»).
- Quedó en el registro como PN-68.

**Lo que se hizo.**
- **Glosín**: cabeza redondita azul cielo, cuerpo y bracitos verdes, ojos grandes
  con brillitos, mejillas rosadas y corazones en la antena y el pecho. Los colores
  salen del archivo del logo de SINAC. En Navidad lleva gorro.
- **Dónde está:** en «Analizar», sentado sobre la caja de la glosa, como en la
  captura. En las demás pantallas, su carita va en la barra de arriba, al lado del
  bombillo: en una esquina fija tapaba los avisos y los botones.
- **Tocarlo** da corazones y lo de hoy (el saludo de «Capa de Vida»):
  - lo vencido y lo que vence, con un botón que lleva a esas glosas;
  - un consejo;
  - lo recuperado y la racha.
- **Solo:**
  - saluda al entrar;
  - piensa mientras se analiza;
  - se alegra cuando sale el escrito;
  - se preocupa si el análisis falla;
  - celebra lo radicado en la Bandeja;
  - se duerme a los 5 minutos sin uso.
- **«Esconder a Glosín»** lo quita de las dos páginas; «Mi cuenta» lo trae de vuelta.
  Con «reducir el movimiento» se queda quieto. Se maneja con el teclado y no sale al
  imprimir.

**Cómo se comprobó.**
- 23 pruebas en `tests/test_frontend/test_glosin_el_robotcito.py`: 12 en el
  navegador contra el motor de verdad, con glosas inventadas, y 11 sobre el código.
- En vivo, salieron y se arreglaron dos defectos del propio Glosín:
  - el globo que abría la persona se cerraba solo a los 2 segundos;
  - Escape no lo cerraba después de «Otra cosa».
- Una prueba vieja de «Mi cuenta» fijaba el renglón que ahora pinta la casilla de
  Glosín: se puso al día.
- La batería completa: el resultado va en el PR.

**Arreglo del mismo día (después de fusionar el #1232).** Yesid mandó capturas
del PC: «no sale glosin cuando estan leyendo una glosa».
- **Por qué:** con una glosa abierta, el saludo de arriba se esconde y la caja queda
  pegada al borde de la pantalla, que recorta lo que se sale. Solo se le veían los
  pies.
- **El arreglo:** Glosín mide el sitio y se acomoda:
  - encima de la caja, si cabe;
  - si no, al lado, a la izquierda;
  - si tampoco cabe al lado, la caja baja lo justo.
- **La prueba:** se probó con la glosa abierta en pantalla ancha y en angosta; con el
  código de antes esas pruebas fallan.

**Ahora se llama DAN (PN-72).** Yesid, el mismo 20-11: «quiero que glosin se llame
DAN».
- Va tal cual, en mayúsculas, en todo lo que se ve y se oye:
  - el globo («Soy DAN.», «Esconder a DAN»);
  - los avisos;
  - la casilla de «Mi cuenta»;
  - lo que lee el lector de pantalla.
- El código sigue diciendo Glosin. Así, quien ya lo escondió no lo ve volver.
- Una prueba nueva revisa que ningún texto que se ve diga ya «Glosín». Con las
  páginas de antes falla.

**Arreglo del 23-11: DAN piensa mientras se analiza.** Yesid mandó la captura de
«Analizando la glosa… 0:04» con DAN quieto: «esta analizando la glosa pero no sale
DAN pensando ni nada».
- **Por qué:** pensaba con el clic en la flecha. Pero la flecha muchas veces no
  analiza de una: primero abre la guía que pide los datos que faltan (la factura,
  las fechas). El análisis arranca después, desde la guía, con Ctrl+Enter o con
  «Analizar todos», sin ese clic.
- **El arreglo:** piensa mientras está a la vista una espera del motor y deja de
  pensar cuando se cierra. Vale para analizar, regenerar y preguntarle a los
  soportes. Si el escrito sale, se alegra; si algo falla, se preocupa.
- **De paso, dos cosas que se habían escapado:**
  - el globo todavía decía «GLOSÍN» arriba; ya dice DAN;
  - una prueba del saludo solo aceptaba «¡Buenas…»: en la mañana («¡Buenos
    días») la batería habría salido ROJO.
- **Cómo se comprobó:** en el navegador se lanza un análisis sin tocar la flecha,
  con el motor demorado 2,5 segundos y contestando un error. DAN piensa durante
  la espera y al final se preocupa. Con el código de antes, esa prueba y otras 9
  fallan.

#### PENDIENTE
- **En el PC:** que los gestores lo vean y digan si acompaña o estorba. Se esconde
  a un clic, y el navegador recuerda esa elección.
- **Lo propuso Claude** y espera que Yesid lo vea: las mejillas rosadas y el gorro
  rojo de Navidad, fuera de la paleta de SINAC, y la carita en la barra en vez de
  una esquina fija.

#### LO QUE SIGUE
- Lo que falta de F3 (la selección múltiple, los botones repetidos de la ficha,
  «Eliminar» con confirmación) y F4. F-10 espera P-238.

#### CHANGELOG
- `static/glosin.js` (nuevo): el dibujo, los estados, el globo, los corazones, el
  sueño, la preferencia guardada (`hus_glosin_escondido`, con el aviso `storage`) y
  `window.Glosin` (`montar`, `estado`, `celebrar`, `pausar`, `esconder`,
  `mostrar`).
- `static/v2.html` (su lugar en la barra y el archivo), `static/v2/v2-base.js`
  (lo monta en la barra y lo aparta en «Analizar»), `static/v2/v2-bandeja.js`
  (celebra al marcar radicada) y `static/v2/v2.css`.
- `static/index.html`:
  - lo sienta sobre `#pa-caja`;
  - piensa con la flecha, se alegra con el escrito y se preocupa en
    `mostrarErrorAnalisis`;
  - la casilla de «Mi cuenta» (`toggleGlosin`, `pintarToggleGlosin`).
- `tests/test_frontend/test_glosin_el_robotcito.py` (nuevo) y la prueba de «Mi
  cuenta» en `test_configuracion_los_arreglos_en_la_pantalla.py`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (4.26 y la tabla) y
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-68).
- El nombre (PN-72): los textos de `static/glosin.js` y `static/index.html`, la
  guía (4.26) y `test_glosin_el_robotcito.py` (que se llama DAN y que ningún texto
  que se ve dice «Glosín»).
- 23-11 (piensa al analizar):
  - `static/index.html`: `glosinPiensa(si)`, llamada en `iniciarNarracion`,
    `_esperaEnResultado` y `paPreguntarALosSoportes` (al abrir y al cerrar la
    espera); el clic de la flecha ya no lo pone a pensar;
  - `static/glosin.js`: `Glosin.dejarDePensar()`, que vuelve al reposo solo si
    sigue pensando; el encabezado del globo dice DAN;
  - `static/v2/v2-base.js`: el paso de arranque se llama `DAN`;
  - `test_glosin_el_robotcito.py`: las tres esperas, el análisis sin clic en el
    navegador, el nombre sin mirar mayúsculas y el saludo de cualquier hora.
