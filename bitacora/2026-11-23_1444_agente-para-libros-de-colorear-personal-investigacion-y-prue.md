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

#### PENDIENTE

- **Que Yesid decida:**
  - si el agente es para vender en Capafy o solo para sus libros;
  - qué modelo de imagen usar, con su propia clave y nunca con las del motor del hospital;
  - dónde se guarda el código. Claude propuso un repositorio privado aparte: no va en este
    repositorio del motor.
- **Antes de vender en Capafy,** poner topes por suscriptor, porque las imágenes de cada uso las
  paga quien publica.

#### LO QUE SIGUE

- Con esas tres decisiones, armar la primera versión de la habilidad y probarla con el libro de
  Pío completo. Claude calculó de 1 a 2 días de trabajo en el chat.
