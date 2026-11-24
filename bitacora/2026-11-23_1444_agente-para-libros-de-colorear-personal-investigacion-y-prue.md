### Agente para libros de colorear (proyecto personal): investigación y pruebas (23-11)

**Qué pidió Yesid (23-11).** Mandó pantallazos de «Color Koala», un agente de capafy.ai, y
escribió: «quiero que revises este agente y me ayudes creando uno mil veces mejor (...) investiga
en internet todo lo que haya sobre este agente en GITH en todos lados y vamos hacer uno mucho
mejor porque la verdad esos dibujos que me genero es como si fueran palos y circulos no se ven
con vida ni nada». Al ver la prueba hecha con un modelo de imagen: «esa imagen generada ya es otra
cosa ya no son palos y circulos».

**Lo que se encontró de Color Koala** (su página en Capafy, colorkoala.cc y el README de Capafy en
GitHub):
- **Qué es:** un agente de Capafy de la publicadora Irene561 que dibuja con ChatGPT Images 2.6, de
  OpenAI. La clave la pone la publicadora.
- **Cifras:** 3.386 ventas y 4,7 de valoración con 557 reseñas. Las reseñas casi todas son de una
  palabra («excelente», «rápido»).
- **Precios:** USD 12,99 a la semana (9 solicitudes), 25,99 al mes (27) y 149,99 al año (156).
  Su modo cuento gasta 6 o más solicitudes: con el plan semanal sale más o menos un cuento.
- **Tiene tres modos:**
  - estándar;
  - publicación: interior y cubierta con lomo para KDP, revisiones de impresión, ficha de venta
    con 7 palabras clave, lista para subir y constancia de uso comercial;
  - cuento: personajes que se repiten y textos cortos dentro del dibujo.
- **Su propio aviso dice** que el contenido «puede contener errores o inconsistencias».
- **Su código no se encontró.** En Capafy los agentes corren cerrados.
- **En GitHub hay proyectos abiertos parecidos,** pero ninguno con control de calidad ni enfoque
  didáctico: `lyven81/ai-project` (con Gemini) y `NateDevIO/color-book`.

**Cómo funciona Capafy** (README de `Capafy/Capafy-skills`):
- Un «agente» es una habilidad de Claude Code (instrucciones, programas y referencias) que se
  publica con la habilidad `capafy-publisher` y corre cerrada en los servidores de Capafy.
- Se cobra por suscripción o por hora, o se vende para descargar, y en ese caso el comprador ve
  el código.
- Las claves de los servicios las pone la publicadora. Por eso cada uso de un suscriptor le
  cuesta a ella las imágenes.

**Otros datos:**
- **KDP pide declarar el contenido hecho con IA,** las imágenes del interior y de la cubierta.
  Según terceros, limita a 3 títulos nuevos por día.
- **GPT Image 2.6 cobra por tokens:** entre USD 0,025 y 0,21 por imagen, según la calidad. Es un
  cálculo de terceros, no de OpenAI.

**Las pruebas, con el generador de imágenes de Canva de su cuenta** (2 imágenes, 2 créditos):
1. **Pío con 3 flores:** dibujo con vida (ojos expresivos, alas con plumas, movimiento), línea
   negra limpia y exactamente 3 flores.
2. **Pío con 4 mariposas,** usando la primera imagen como referencia:
   - salió el mismo personaje y exactamente 4 mariposas;
   - el modelo puso 4 flores que no se pidieron. Es el tipo de error que el control de calidad
     tiene que atrapar.
- **Lo que concluyó Claude:** los dibujos de «palos y círculos» eran los hechos con código. Para
  dibujos con vida hace falta un modelo de imagen.

**Lo que propuso Claude para el agente nuevo** (es una propuesta, no una decisión de Yesid):
- **Libros didácticos en español latino,** con lo nuestro: fauna, comida y costumbres.
- **Cantidades exactas y comprobadas** en cada página.
- **El texto fuera del dibujo,** con letra para niños que empiezan a leer.
- **Una ficha del personaje,** aprobada por el usuario y usada como referencia en todas las
  páginas.
- **Control de calidad página por página,** que repite sola la página que falle: grises, letras
  basura, objetos de más y bordes.
- **Actividades hechas por programa:** repasar números y letras script y ligada, unir,
  laberintos, unir los puntos y encontrar las diferencias.
- **Nivel por edad.**
- **Paquete para docentes y guía para el adulto.**
- **Archivos para KDP y Etsy,** como Color Koala.

**Lo que decidió Yesid (23-11, más tarde):**
- A la pregunta de si el agente era para vender en Capafy o para sus libros: «para vender
  libros». La herramienta es para hacer libros y venderlos en Amazon KDP o Etsy, no para vender
  el agente.
- **Con la tarjeta de preguntas escogió:**
  - los dibujos, con Canva, su cuenta;
  - el código, «solo en este chat por ahora»;
  - el primer libro, la colección de los 5 cuentos. Claude la propone como un solo libro,
    porque cada cuento solo no llega a las 24 páginas que pide Amazon.

**El piloto del cuento de Pío con Canva (23-11):**
- **Se generaron 6 dibujos con Pío como referencia:**
  - 1 sol, 2 nubes, 3 flores, 4 mariposas, 5 gotas y el nido de la abuela;
  - cada página tiene la cantidad exacta. Las mariposas y las gotas las contó el programa:
    salieron como piezas separadas.
- **El paso a alta resolución:** se pone el dibujo en un diseño carta de Canva y se exporta en
  PNG de 2550 × 3300. Dentro del PDF quedan entre 350 y 386 puntos por pulgada.
- **La limpieza:** pasa la línea a negro puro (0 % de gris) y borra las manchitas.
- **El texto, el número para colorear y los números para repasar** los pone el programa.
- **La página de unir** repite por programa un objeto recortado de cada dibujo, así que las
  cantidades son exactas.
- **Se entregaron:** `PIO_PILOTO_vista_previa.pdf`, de 10 páginas, y
  `PIO_PILOTO_para_imprimir_KDP.pdf`, de 20 con los reversos en blanco.
- **Lo que no cuadró: se acabaron los créditos de IA del plan gratis de Canva.** Según la ayuda
  oficial de Canva, se renuevan el 1 de cada mes y Pro trae 10 veces más.
  - Generar dibujos siguió funcionando, más despacio: así salió el del nido.
  - Ponerlos en un diseño para sacarlos en alta resolución quedó bloqueado. Por eso el dibujo
    del nido (`MAHbxPe9NXA` en su Canva) falta en el piloto.

**Cómo seguir sin los créditos de Canva (23-11, más tarde).**
- Se le ofrecieron tres caminos para los otros 30 dibujos: Canva Pro, su propia clave de OpenAI
  (nunca las del motor) o esperar al 1 de diciembre.
- Yesid preguntó qué se usó en el manga. Fue Animagine XL 4.0, un modelo gratuito que corre en
  el contenedor (`bitacora/2026-10-05_1816_manga-arte-real-con-animagine.md`). Se le ofrecieron
  más opciones:
  - **el modelo gratuito aquí mismo:** SDXL con un complemento para páginas de colorear
    (ColoringBookRedmond), con licencia que permite vender. Son unos 5 minutos por dibujo en esta
    máquina, que tiene el acelerador AMX;
  - **el sitio gratis de Hugging Face,** a mano;
  - **la app de Gemini,** a mano, que pone una marca de agua.

  La API de Gemini no tiene cupo gratis para imágenes. Ojo: en el manga, el contenedor se
  mantenía vivo con un agente vigilante, y desde la G-38 eso no se permite.
- Siguió con Gemini Pro, que ya tiene.

**Gemini Pro (23-11, más tarde).** Yesid dijo: «tengo gemini pro se podrian hacer con ese y
como lo hariamos para que todas las imagenes concuerde la una de la otra».
- **Lo que se le contestó:** sí, en la app de Gemini.
  - Según terceros, con ese plan salen unas 100 imágenes al día, de hasta 2K. Alcanza para la
    colección en un día.
  - No es automático desde el chat, porque el plan no trae la API: él genera, descarga y sube
    las imágenes, y Claude las limpia, revisa las cantidades y arma el libro.
- **Para que todo concuerde:**
  - una imagen de estilo adjunta siempre: la página de Pío con las 3 flores, limpia;
  - una ficha por personaje, que se aprueba primero y se adjunta en cada página;
  - un chat por cuento;
  - revisar cada dibujo antes de seguir y pedir «corrige solo esto».
- **Se le entregaron:**
  - `1_ESTILO_referencia_para_Gemini.png`;
  - `2_PIO_personaje.png`;
  - `3_INDICACIONES_GEMINI_colección.txt`: 33 indicaciones completas en español (4 fichas, 24
    páginas, 4 hojas de objetos sueltos y la portada), cada una con el texto de estilo incluido.
- **Lo que no está claro:**
  - si la app de Gemini con el plan Pro pone la estrellita visible: las fuentes se
    contradicen. Se le pidió avisar si sale;
  - los términos de Google no prohíben vender las imágenes, pero tampoco lo autorizan de forma
    expresa.

**Los primeros dibujos de Gemini (23-11, noche):**
- **La ficha de Paco quedó bien:** mismo estilo de Pío, cuatro poses, 2000 × 1500, sin
  estrellita a la vista.
- **La página 1 salió con tres alas:** las dos levantadas más una doblada en el cuerpo. Yesid lo
  vio solo: «saque la segunda pero salio con tres alas».
  - Se le dio la frase para corregirla en el mismo chat.
  - Se le mandó `3_INDICACIONES_GEMINI_colección_v2.txt`: las 28 indicaciones con personaje
    ahora dicen cuántas alas, patas y colas tiene cada uno.
- **Lo que no cuadra (mandamiento 8):** el pantallazo dice «Tus conversaciones de Hospital
  Universitario de Santander». Está usando el Gemini de la cuenta del hospital para un negocio
  personal. Se le avisó que conviene una cuenta personal: las cuentas de trabajo suelen
  prohibir el uso para fines propios, y lo creado ahí puede quedar como del hospital. La
  decisión es de él.
- **La página 1 ya salió bien con la corrección.** Yesid pidió: «ahora que le digo desde este
  chat no me mande txt que no leere». Desde ahí, las indicaciones van en el chat, en recuadros
  para copiar, y nunca en un .txt. Quedó como G-54 en `docs/DECISIONES_DEL_AUDITOR.md`.
- **El dibujo del nido en alta resolución:** se puede hacer copiando un diseño y cambiándole el
  dibujo, pero guardar el cambio necesita su aprobación. Si no, que lo descargue él de Canva.

**El cuento de Paco armado (23-11, noche).**
- **Lo que subió:** un ZIP, sin texto, con 5 páginas (1, 2, 3, 5 y 6), la ficha de Paco y la
  hoja de objetos sueltos (tomate, sol, gota y hoja). Falta la página 4, la del sol.
- **La revisión, dibujo por dibujo:**
  - Paco tiene dos alas, dos patas y una cola en las cinco páginas;
  - en la 3 hay un solo tomate, y en la 5, las dos piedras del río;
  - no se ve la estrellita de Gemini en ninguna esquina.
- **Lo que no cuadra (mandamiento 8):** en las páginas 5 y 6 Paco está en la misma pose. Gemini
  tomó el dibujo del río y le agregó la hoja, el sol y el tomate. Se le dio la frase para
  cambiar la 6, si quiere. La decisión es de él.
- **La resolución:** Gemini entrega 1792 × 2400. A tamaño de página quedaba en unos 280 puntos
  por pulgada, menos de los 300 que pide KDP. La limpieza ahora agranda el dibujo 1,5 veces antes
  de pasarlo a negro puro, y así la línea sale suave. En el PDF los dibujos quedan entre 422 y
  439 puntos por pulgada.
- **El cuento enseña colores, no números:**
  - cada página lleva un crayón dibujado para pintarlo del color que pide, con el nombre del
    color debajo;
  - la actividad «Colorea cada cosa con su color»: el dibujo, la palabra y el crayón;
  - la actividad «Une cada amigo con su color»: los dibujos a la izquierda y las palabras a la
    derecha, en otro orden;
  - una página para el adulto, con un experimento: amarillo y azul hacen verde.
- **Se entregaron:** `PACO_vista_previa.pdf`, de 10 páginas, y `PACO_para_imprimir_KDP.pdf`, de
  20 con los reversos en blanco. Donde va la página 4 hay un recuadro que dice qué dibujo falta.
- **El código sigue solo en la carpeta temporal del chat** (lo decidió así). Si el chat se
  reinicia, se pierde. Son `limpiar_linea.py`, `recortar_objeto.py`, `armar_piloto_ia.py` y, de
  esta noche:
  - `partir_cuadricula.py`, que corta una hoja de dibujos sueltos en sus piezas. Busca las calles
    blancas entre los dibujos; si no las hay, agrupa las piezas alrededor de cada dibujo. En la
    ficha de Paco no había calle, porque un ala se mete debajo de la pata de otra pose;
  - `armar_paco.py`, que arma el cuento. Si falta un dibujo, deja el recuadro en vez de
    detenerse;
  - la opción `--escala` de `limpiar_linea.py`.

**Paco completo (23-11, noche).**
- **Lo que mandó:** pegó en el chat, sin texto, la página 4 (el sol) y una página 6 nueva, con
  Paco en otra pose. Es la frase que se le dio para que la 6 no repitiera la pose de la 5.
- **La revisión:** Paco tiene dos alas en las dos, la 4 tiene un solo sol y ninguna trae la
  estrellita de Gemini.
- **El tamaño:** las imágenes pegadas en el chat llegan de 1493 × 2000, más pequeñas que las del
  ZIP. Se agrandaron 1,8 veces antes de limpiarlas, y comparadas a tamaño de impresión la línea
  quedó igual de nítida que la de las páginas del ZIP.
- **La página 6 anterior** quedó guardada aparte (`c2_p6_anterior.png`), sin usar.
- **Se entregaron otra vez** `PACO_vista_previa.pdf` (10 páginas) y `PACO_para_imprimir_KDP.pdf`
  (20), ya sin recuadros. Los dibujos quedan entre 423 y 439 puntos por pulgada.
- **Lo que no cuadra (mandamiento 8):** los dibujos de Paco llevan el doble de tinta que los de
  Pío: entre el 22 % y el 25 % de la página, contra el 7 % al 14 % (medido sobre los dibujos
  limpios). Gemini llena el fondo de selva y Canva lo dejaba sencillo. En un mismo libro se nota,
  y para niños de 3 a 6 años un fondo sencillo es más fácil de colorear.
  - Lo propuso Claude: de Tito en adelante, agregar a las indicaciones de las páginas «fondo
    sencillo, con pocas cosas grandes y mucho espacio blanco».
  - La decisión es de él.

**La cubierta para Amazon (23-11, noche).**
- **Lo que pidió:** «para el primer libro necesitamos las portadas que vamos a colocar en
  amazon y una a color». El primer libro es la colección de los 5 cuentos.
  - Mientras se armaba, mandó a Paco a color: Gemini coloreó la página 1.
  - Preguntó por el recuadro del código de barras: «y eso de donde lo saco?». Se le
    contestó que lo pone Amazon, gratis.
  - Después escribió: «el nombre del autor sera Daniela Vega» y «vamos a sacar de una vez
    esos personajes para dejar la portada con sentido».
- **Las medidas, revisadas el 23-11 en las páginas oficiales de KDP** (la de la cubierta, la
  del tamaño, la del código de barras y la del ISBN):
  - la cubierta es un solo PDF con la contraportada, el lomo y la portada;
  - lleva 0,125 pulgadas de sangrado;
  - el lomo mide las páginas × 0,002252 pulgadas en papel blanco (× 0,0025 en crema);
  - el lomo solo lleva letras si el libro pasa de 79 páginas, y las letras van a 0,0625
    pulgadas de cada borde;
  - el código de barras mide 2 × 1,2 pulgadas y va a 0,25 pulgadas del lomo y del borde.
    Si la cubierta no trae uno, Amazon lo pone gratis;
  - KDP solo dice en qué esquina va para los libros que se leen de derecha a izquierda: la
    de abajo que da al lomo. En el nuestro eso es abajo a la derecha de la contraportada, y
    esa esquina quedó libre;
  - KDP da gratis el ISBN de la tapa blanda; con ese ISBN el libro sale como «Independently
    published».
- **Lo que se hizo:**
  - la imagen a color llegó del chat en 1493 × 2000. Se agrandó al doble con un programa
    nuevo (`agrandar_color.py`) que agranda por separado el color y la línea. Así la línea
    queda nítida y del mismo grosor;
  - la cubierta la arma un programa (`armar_cubierta.py`) a 300 puntos por pulgada:
    - en la portada: franja crema con el título y el autor, Paco a color, el círculo
      «3 a 6 años» y los nombres de los cinco amigos;
    - en la contraportada: qué enseña cada cuento, cuatro páginas de muestra, lo que trae el
      libro y un «antes y después» de colorear;
    - en el lomo: el título y el autor, sobre azul.
- **Se entregaron:**
  - `CUBIERTA_KDP_borrador_108_paginas.pdf`, de 17,493 × 11,25 pulgadas;
  - `PORTADA_frente.jpg`, la portada sola, de 2550 × 3300;
  - `CUBIERTA_con_guias_NO_SUBIR.jpg`, que marca el corte, el lomo, el margen y el código de
    barras.
- **Lo propuso Claude, y falta que Yesid lo confirme:**
  - el título, «Cuentos para colorear», con el subtítulo «5 cuentos para leer, colorear y
    aprender»;
  - la edad del círculo, «3 a 6 años», que sale del plan de los cuentos.
- **El número de páginas es provisional:** se calculó con 108. Cuando el libro esté completo,
  se saca otra vez la cubierta con el número real, porque el lomo cambia.
- **Lo que se decidió:** el nombre del autor, «Daniela Vega», quedó como LC-01 en
  `docs/DECISIONES_DEL_AUDITOR.md` (sección 5.14).
- **Lo que no cuadra (mandamiento 8):** en el cuento, Paco termina con la cabeza roja, el
  pecho amarillo, las alas azules y la cola verde. En la imagen a color de Gemini quedó como
  una guacamaya roja de verdad. Se le avisó.
- **Lo que viene, por pedido de Yesid:** sacar las fichas de Tito, Chiga y Sami y una portada
  a color con los cinco juntos, que reemplaza la de Paco solo. Las cuatro indicaciones se le
  dieron en el chat (G-54).
- **El código nuevo también quedó solo en la carpeta temporal del chat:**
  - `agrandar_color.py` y `armar_cubierta.py`;
  - `a_pdf_kdp.py`, que vuelve la imagen un PDF del tamaño exacto;
  - `imprimir_cubierta.js`;
  - `colorear_plano.py`, que colorea por zonas un dibujo de línea. Quedó a medio usar,
    porque la imagen de Gemini era mejor.

**Los cinco en la portada (23-11, noche).**
- **Lo que mandó:** un ZIP, sin texto, con las fichas de Tito, Chiga y Sami (2400 × 1792) y la
  portada con los cinco a color (1792 × 2400). La portada venía dos veces, idéntica.
- **La revisión:**
  - Tito tiene dos brazos y dos patas en las cuatro poses, y los anteojos son manchas del
    pelo, no gafas de verdad;
  - Chiga tiene cuatro patas, y Sami cuatro patas y una cola;
  - ninguna trae la estrellita de Gemini.
- **La cubierta nueva:**
  - la portada lleva a los cinco: Pío y Paco volando, y Tito, Sami y Chiga abajo. La imagen se
    agrandó al doble con `agrandar_color.py`;
  - lo más alto de los personajes quedó justo debajo de la franja del título;
  - el círculo «3 a 6 años» subió a la franja del título, a la derecha;
  - los nombres salieron de la portada, porque ya se ven los cinco;
  - en la contraportada, cada nombre lleva la carita del personaje, recortada de la misma
    imagen;
  - se entregaron otra vez los tres archivos: el PDF para KDP, la portada sola y la copia con
    guías.
- **Lo que no cuadra (mandamiento 8):** el Pío de la portada (verde y de pico recto) no es igual
  al Pío del cuento 1, que se hizo en Canva y tiene el pico curvo. Se le avisó, y la decisión
  es de él. Lo propuso Claude: si quiere que el libro quede parejo, hacer de nuevo en Gemini
  las 6 páginas de Pío con el Pío de la portada. De paso sale el dibujo del nido que falta.

**El fondo de los cuentos 3, 4 y 5 (23-11, noche).** A la pregunta de si el fondo de Tito iba
sencillo, como en Pío, o con mucho paisaje, como en Paco, Yesid contestó: «sencillo, como en
Pío». Quedó como LC-02 en `docs/DECISIONES_DEL_AUDITOR.md`.
- **Se le dieron en el chat las 7 indicaciones de Tito:** 6 páginas y la hoja de objetos.
  Todas llevan el fondo sencillo, la frase «dibujo nuevo» y la edad de 3 a 6 años, la misma
  de la cubierta.
- **Cambios que hizo Claude** a las indicaciones del 23-11:
  - en la hoja de objetos va un banano en vez de una manzana, porque en el cuento Tito come
    banano, mango y fresas;
  - en la página 4, el espejo va sin reflejo, para que no salgan dos Titos.

**El cuento de Tito armado (23-11, noche).**
- **Lo que mandó:** un ZIP, sin texto, con las 6 páginas y la hoja de objetos, en tamaño
  completo.
- **La revisión:**
  - Tito tiene dos brazos y dos patas en todas;
  - en la página 3 hay un banano, un mango y tres fresas;
  - en la 4 hay un solo Tito y el espejo no tiene reflejo;
  - ninguna trae la estrellita de Gemini.
- **El fondo sencillo funcionó:** la línea cubre entre el 10 % y el 14 % de la página, como en
  Pío. En Paco cubría entre el 22 % y el 25 %.
- **El cuento:**
  - cada página lleva, para colorear, el dibujo del objeto del hábito: la toalla, el jabón,
    el banano, el cepillo, el vaso y la almohada;
  - la actividad «Mis buenos hábitos» es una tabla de la semana, de lunes a domingo, para
    marcar cada hábito cumplido;
  - en la actividad «Une cada cosa con lo que hace Tito» se une un dibujo con otro dibujo,
    para los niños que todavía no leen;
  - la página para el adulto trae un dato del oso de anteojos.
- **Cambio que hizo Claude al texto de la página 5:** decía «juega en el parque con sus
  amigos», pero en el dibujo Tito está solo con su pelota. Quedó «juega en el parque con su
  pelota».
- **Se entregaron** `TITO_vista_previa.pdf`, de 10 páginas, y `TITO_para_imprimir_KDP.pdf`, de
  20. Los dibujos quedan entre 395 y 432 puntos por pulgada.
- **Código nuevo, en la carpeta temporal del chat:** `armar_tito.py`.
- **Se le dieron en el chat las 7 indicaciones de Chiga**, con el fondo sencillo (LC-02).

**Cómo publicar en KDP (23-11, noche).** Yesid preguntó «y ahora como publicar estos libro en
kdp». Se le dio el paso a paso. Lo que se revisó ese día en las páginas oficiales:
- **Regalías en Amazon.com** (página G201834330 de la ayuda de KDP): 50 % si el precio es de
  9,98 dólares o menos, y 60 % desde 9,99. A eso se le resta lo que cuesta imprimirlo.
- **Lo que cuesta imprimirlo** (G201834340): en tinta negra, de 24 a 110 páginas se paga solo
  un valor fijo. En tamaño grande, como el carta, son 2,84 dólares por libro en Amazon.com.
  - A 9,99 dólares quedan unos 3,15 dólares por libro, antes de impuestos.
  - A 8,99 dólares quedan unos 1,66.
  - Esas dos cuentas las hizo Claude con las tarifas de KDP.
- **Impuestos** (G201274690 y la lista de tratados del IRS): las ventas de libros impresos en
  Amazon.com tienen una retención del 30 % en Estados Unidos, salvo que el país tenga tratado.
  Colombia no aparece en la lista de tratados del IRS, así que se le retiene el 30 %.
- **Cómo pagan** (GJD7DFFX6X88AK46): Colombia no está en la lista de países de KDP. Para los
  países que no están, KDP dice que «probablemente» no hace depósito ni transferencia, y que
  paga con cheque de papel por correo.
  - Lo propuso Claude, sin comprobar: hay autores que usan una cuenta en dólares a su nombre
    en un país que sí tiene depósito. Hay que revisar las condiciones antes.
- **Contenido hecho con IA** (G200672390): KDP pide declararlo. En este libro las dos cosas son
  de IA: los textos los escribió Claude y los dibujos los hicieron Gemini y Canva.
- **ISBN:** gratis para la tapa blanda (G201834170).
- **Lo que falta del lado de Claude antes de publicar:**
  - los cuentos de Chiga y Sami y el dibujo del nido de Pío;
  - el PDF del interior completo, con las primeras páginas y los reversos en blanco;
  - la cubierta con el número real de páginas.

**La descripción en KDP no entraba (23-11, noche).** Yesid: «EN LA DESCRIPCION ME SALE QUE
CONTIENEN UNA ETIQUETA HTML NO COMPATIBLE».
- **La causa** (página G201189630 de la ayuda de KDP): al copiar de otro lado se pega también
  código escondido. Esta vez se pegó desde el chat, y KDP solo acepta unas pocas etiquetas:
  `br`, `p`, `b`, `em`, `i`, `u`, de `h4` a `h6`, `ol`, `ul` y `li`.
- **El arreglo:** en la casilla Descripción se hace clic en el botón «Fuente», se borra todo y
  se pega la descripción ya escrita con esas etiquetas. Se le dio así en el chat.
- **Cambio que hizo Claude:** el «×» de la medida quedó como «x», para no meter caracteres
  raros.

#### PENDIENTE

- **Que Yesid confirme** el título y la edad del círculo, que propuso Claude.
- **Pío:** el dibujo del nido en alta resolución, o hacer de nuevo sus 6 páginas en Gemini con
  el Pío de la portada (lo propuso Claude).
- **Que Yesid decida** si sigue con el Gemini de la cuenta del hospital o pasa a una cuenta
  personal.
- **Las páginas de los cuentos 4 y 5** (Chiga y Sami): las fichas ya están. Al final, la
  cubierta con el número real de páginas.

#### LO QUE SIGUE

- Las 6 páginas de Chiga y su hoja de objetos: las indicaciones ya se le dieron en el chat.
  Cuando lleguen, se revisan, se limpian y se arma el cuento 4. Después, Sami.
- Al final, sacar la cubierta con el número real de páginas.
- Cuando estén los cinco cuentos: armar el PDF del interior completo para KDP (portadilla,
  página de derechos con la nota de IA, «Este libro pertenece a», índice, los 5 cuentos y los
  reversos en blanco), y sacar la cubierta con ese número de páginas.
