### D.A.N.Y (antes DAN) en 3D: vista previa con el código de Three.js (02-12)

**El pedido.** Yesid mandó el código de un robot guía en 3D (RoboNieve, hecho con
Three.js) y preguntó: «antes de seguir como se veria DAN el robot que tenemos en el MOTOR
DE GLOSAS IA con estos codigos».

**Qué se hizo.** Una vista previa, aparte del motor. Es una página privada de Claude
(https://claude.ai/artifact/YDaFGbhwEr2HAtjxbmSDup), con una pantalla de muestra de
«Analizar glosa» y DAN en 3D en la esquina.

- **El robot es el DAN de hoy (PN-88):**
  - casco blanco, visor negro y ojos ámbar;
  - azul noche en los audífonos, el cuello, el corazón, las mangas y la pantaloneta;
  - gorro de Navidad. Con un interruptor se ve con las antenas del resto del año.

  Las medidas salen del dibujo de `static/glosin.js`.
- **Lo que viene del código de Yesid:**
  - sigue el cursor con la mirada;
  - hace un recorrido guiado de 6 pasos con su globo, y resalta la parte de la pantalla
    de la que habla;
  - lee los pasos en voz alta;
  - cae nieve.
- **Los seis estados del DAN de hoy, en 3D:** reposo, saluda, piensa, celebra, preocupado
  y duerme.
- Se maneja con el teclado y respeta «menos movimiento». Si el equipo no puede mostrar
  3D, lo dice en lugar de quedarse en blanco.
- No se tocó el motor ni el repositorio. La página queda guardada en el enlace: de ahí se
  saca el código si se decide pasarlo al motor.

**Lo que se le avisó a Yesid.**

- Three.js pesa unos 600 KB y su código lo trae de internet. Si la red del hospital lo
  bloquea, DAN no aparece: para el motor habría que copiarlo dentro.
- El 3D necesita aceleración de video (WebGL). En un PC sin ella se pone lento.
- En su código, la lista `btnColors` no se usa y trae un número errado. No hace daño.

**La versión muñeco de nieve.** Yesid la vio y pidió: «me gusta como se ve ahora hazlo en
version muñeco de nieve». Quedó en el mismo enlace, y arriba se escoge el traje: «Muñeco de
nieve» o «Robot».

- **La misma cabeza, que es la que le gustó:** casco, visor negro, ojos ámbar, audífonos y
  gorro. Se le agregó la nariz de zanahoria.
- **El cuerpo es de muñeco de nieve:**
  - dos bolas de nieve con grano y dos botones de carbón;
  - el corazón de DAN en el pecho;
  - bufanda azul noche con franjas ámbar;
  - brazos de rama con mitones azules;
  - un montoncito de nieve en el piso.
- **Los seis estados** son los mismos. En «Preocupado», la gota parece que se derrite.

**D.A.N.Y, el muñeco de nieve de la foto.** Yesid mandó la foto de un muñeco de nieve
clásico y pidió: «el robot se llame D.A.N.Y y me gustaria que tenga un diseño asi como el
de la foto por esta fecha de navidad». Quedó en el mismo enlace (PN-97):

- Se llama D.A.N.Y en todo lo que se ve. En voz alta dice «Dani», porque la voz del
  navegador deletrea las letras con puntos.
- El traje «Navidad» es el muñeco de la foto:
  - tres bolas de nieve;
  - el sombrero café de fieltro, con el ala doblada y nieve encima;
  - la bufanda tejida de rayas rojas y verdes, con su cola y flecos;
  - ojos grandes con cejas, nariz de zanahoria, la sonrisa abierta y los cachetes
    rosados;
  - tres botones de carbón y los brazos de rama.
- El traje «Robot» es el DAN de hoy (PN-88), para el resto del año.
- Siguen los seis estados:
  - saluda con una rama;
  - celebra saltando, con las dos ramas arriba;
  - piensa mirando hacia arriba;
  - se preocupa con las cejas arrugadas y una gota;
  - duerme con los ojos cerrados.
- La boca y los cachetes van pegados a la cabeza. En la primera prueba se veía el blanco
  de la cabeza por dentro de la boca. Ya se corrigió.

**El visor 3D de su segundo código.** Después mandó, sin texto, el código de una «guía
interactiva: muñeco de nieve 3D», con la imagen de cómo debía verse. La vista previa ahora
arranca en ese visor:

- Las tres vistas van a la vez, como en la imagen: de lado (con la malla), en perspectiva
  y de frente. En el celular y en pantallas angostas va una a la vez.
- La perspectiva se gira arrastrando y se acerca con la rueda o con + y −. Con «Rotar
  360°» da vueltas sola.
- Tiene botones de «Malla», «Animación» y «Ejes X·Y·Z», y abajo el conteo de polígonos y
  la escala.
- Si se toca a D.A.N.Y, saluda. Abajo da cuatro consejos.
- «Verlo en el motor» lo pone en la esquina de la pantalla de muestra, y «Volver al visor
  3D» regresa.
- Al muñeco se le acercó a la imagen: los botones son terrones de carbón, el ala del
  sombrero se dobla a los lados y cada brazo tiene dos ramitas.

**Lo que se le avisó a Yesid de ese código.**

- La imagen es una ilustración. El código arma el muñeco con figuras sencillas, sin esa
  nieve de foto, y muestra una sola vista a la vez.
- Al parpadear, los ojos bajaban hasta la nariz, porque se encogían desde el centro de
  la cabeza.
- Los consejos nombran una vista «Superior» que no existe, y el botón de los ejes dice
  «axes».
- La escala empieza diciendo 1.0x, y con su propia cuenta es 0,8.
- Como el anterior, trae Three.js de internet.

**El muñeco «de verdad».** Yesid pidió: «quiero que se vea como este muñeco no como un
muñeco echo en paint de circulos y palos». Se rehízo con código:

- bolas de nieve con grumos y grano, con luz de estudio y sombras;
- sombrero de fieltro con la copa hundida y bufanda tejida;
- ramas con nudos y ojos con iris.

Mejoró, pero no quedó igual a su imagen. De los primeros ojos dijo «parece drogado»: el
iris se hundía en la curva del ojo y reflejaba la luz. Ya se corrigió. Después insistió:
«quiero este muñeco tal cual literal osea el mismo no quiero otro». Esa versión no se
publicó.

- Con figuras de código nunca va a quedar el mismo, porque su imagen es una ilustración
  hecha con IA.
- Para tener el mismo hay que convertir su imagen en un modelo 3D, con una IA que pasa de
  imagen a 3D: Hunyuan3D o TRELLIS, gratis en Hugging Face, o Meshy y Tripo, de pago.
- Lo que la imagen no muestra (la espalda) lo inventa la IA. El modelo trae una sola
  cara: las de cada estado no salen solas.
- Faltan dos cosas:
  - la imagen como archivo, porque pegada en el chat no llega como archivo;
  - el visto bueno de Yesid para subirla a Hugging Face.

**Su muñeco, en 3D.** Mandó la imagen con las cuatro vistas (frente, derecha, atrás,
izquierda) y dijo «sí, súbala a Hugging Face». Desde aquí no se pudo: sin cuenta, este
servidor ya no tenía cupo de GPU, y el formulario del token no abrió en este chat. Desde el
PC del hospital tampoco, porque la red bloquea Hugging Face. Lo hizo él desde el celular:
subió a TRELLIS la vista de frente (recortada y limpia) y mandó el modelo (`sample.glb`).

- Es su muñeco: el sombrero, la bufanda con su cola, la cara, los botones y las ramas.
- Es una sola pieza de 23.757 triángulos, con su textura. Se mueve entero:
  - respira y se mece;
  - salta al celebrar;
  - se inclina al pensar y al dormir;
  - tiembla si está preocupado;
  - gira hacia el cursor.
- «Malla» muestra sus triángulos de verdad.
- El modelo va dentro de la página publicada, en texto, porque las páginas de Claude no
  sirven archivos `.glb`. Si se pierde, se saca de ahí o se vuelve a generar con la imagen.
- La rama del lado derecho salió oscura y la del otro lado corta. Así lo hizo TRELLIS, con
  una sola vista.

**Los temas animados.** Yesid preguntó «que paso con los temas animados para el MOTOR DE
GLOSAS?». Respuesta:

- Están en el Plan Único como F11 a F13: 16 temas con movimiento (PU-06).
- Él decidió el 01-12 (PU-08) que van en la semana 4, después del reloj y la ficha. No se
  han empezado.
- Hoy el motor tiene:
  - los 17 temas de color (PN-88);
  - los disfraces de temporada: Navidad, del 1 de noviembre al 31 de diciembre, y
    Halloween. Cada uno trae 4 animaciones.

#### PENDIENTE

- Que Yesid diga si D.A.N.Y va al motor en 3D o con el dibujo plano de hoy vestido de
  muñeco de nieve (P-291).
- Que se fusione el PR del nombre D.A.N.Y en el motor (PN-97).
- Que Yesid vea su muñeco en 3D en la vista previa y diga si así entra al motor (P-291).

#### LO QUE SIGUE

- Si las ramas molestan: repetir en TRELLIS con la vista de frente sin el menú encima,
  o con las cuatro vistas.
- Según lo que escoja en la P-291:
  - **en 3D:**
    - Three.js copiado dentro del motor, para no depender de internet;
    - D.A.N.Y en el lugar del de hoy, con los mismos estados y el mismo «Esconder»;
    - el dibujo plano, donde el PC no tenga aceleración de video;
    - su prueba, y verlo primero en el PC de cartera;
  - **en plano:** el traje de muñeco de nieve en `static/glosin.js`, para la temporada de
    Navidad.

#### CHANGELOG

- `static/glosin.js` y `static/index.html`: lo que se ve dice D.A.N.Y y no DAN (PN-97):
  - el globo y «Esconder a D.A.N.Y»;
  - los avisos y la casilla de «Mi cuenta»;
  - el `aria-label` y el `title` del botón.

  El código sigue diciendo Glosin.
- `tests/test_frontend/test_glosin_el_robotcito.py`: comprueba el nombre nuevo, en el
  código y en el navegador, y que el viejo no quede en nada de lo que se ve.
