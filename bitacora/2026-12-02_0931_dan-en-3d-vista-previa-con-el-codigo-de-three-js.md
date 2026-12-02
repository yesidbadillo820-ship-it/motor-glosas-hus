### DAN en 3D: vista previa con el código de Three.js (02-12)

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

#### PENDIENTE

- Que Yesid diga si DAN en 3D va al motor, con qué traje (muñeco de nieve, robot o los dos
  según la época), y si reemplaza al DAN plano o va junto a él.

#### LO QUE SIGUE

- Si dice que sí, pasarlo al motor:
  - Three.js copiado dentro del motor, para no depender de internet;
  - DAN en 3D en el lugar del de hoy, con los mismos estados y el mismo «Esconder a DAN»;
  - su prueba;
  - verlo primero en el PC de cartera.
