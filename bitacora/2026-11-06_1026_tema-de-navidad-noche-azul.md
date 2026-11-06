### Tema de Navidad: «noche azul», como el video que mandó Yesid (06-11)

**Qué pidió.** Yesid mandó un video de un tema navideño de WordPress («Jingle
Bells», de una tienda de plantillas): «mira este video ese diseño de tema de esa
pagina algo asi es lo que me gustaria para el motor, ve dandome un visto bueno
mientras le envio lo de famisanar».
- Se le mandaron cuatro capturas del motor con ese estilo: la entrada, «Analizar
  glosa», el Tablero y el antes y después.
- Era una vista previa, sin tocar el motor.
- Contestó: «Si visto bueno AL TEMA». Quedó anotado en MP-12.

**Lo que cambió** (en `static/tema-navidad.css`; no se movió ningún selector):
- **La noche:** pasa del verde pino al azul, en la cabecera, el menú y la
  entrada. El azul SINAC y las demás variables cambian tono por tono y con la
  misma luz, así que todo lo que se leía se sigue leyendo. Las variables
  conservan su nombre (`--nv-verde…`), aunque ya no sean verdes.
- **La cabecera:**
  - una corona verde menta con moño rojo, en vez de la estrella;
  - pinitos y un regalo blancos al pie del cielo;
  - una franja de nieve, en vez de los bombillos de colores;
  - sin ramas en las esquinas.
- **El menú:** la opción elegida va en rojo (antes en dorado).
- **La página:** blanca con copos azul noche al 6 % (antes crema con bastones).
  El 6 % es el tope que cuida que la letra se lea encima. Los títulos de cada
  pantalla y «Mi día» van en azul noche; el rojo queda en botones y detalles.
- **El saludo** («Buen día») va en letra manuscrita, Dancing Script, que se
  carga de Google Fonts junto con las demás letras en `static/index.html`. Sin
  conexión sale la cursiva del equipo.
- **La entrada:**
  - arriba, la corona;
  - copos solo a la derecha y arriba, lejos de la letra;
  - «¡Feliz Navidad!» en letra manuscrita, encima de «Motor de Glosas IA»;
  - al pie, a todo lo ancho, colinas de nieve con pinos, regalos y estelas de
    estrellas en blanco.
- **En el celular:** la franja de arriba lleva solo la corona. El pie de la
  entrada lleva el mismo paisaje, pero con pinos azul noche y nieve gris
  azulada, porque el blanco no se vería.
- **Lo que no cambió:**
  - el papel para la EPS, que no se disfraza;
  - al imprimir no sale nada del tema;
  - «Quitar tema»;
  - las fechas: del 1 de noviembre al 31 de diciembre;
  - los botones principales, en rojo.

Los dibujos (la corona, los pinos, los regalos, las colinas y los copos) son
propios: se tomó el estilo del video, no sus imágenes.

**Pruebas.**
- Las del tema de Navidad, las de Halloween, las de la Pre-auditoría y las de
  los temas festivos: 385 pruebas, todas pasan.
- Ocho de ellas se ajustaron porque pedían a propósito lo de antes (la
  estrella, la guirnalda, las ramas, el verde y el paisaje viejo). Siguen
  cuidando lo mismo:
  - que nada tape un botón, de 768 a 1920 px;
  - que el paisaje no se vea cortado y que los regalos se apoyen en la nieve;
  - que en el celular el paisaje solo salga si cabe;
  - que lo elegido y los botones tengan el color del tema.
- Las capturas finales se tomaron con el motor de verdad (sin la base de datos)
  en 1440 × 900 y en un celular de 390 × 844.

**Lo que se vio y no se tocó.**
- En Vencimientos, los títulos de las columnas de la tabla casi no se leen:
  letra gris oscuro sobre fondo oscuro.
- Pasa con cualquier tema, por cómo están escritas `thead th` y
  `.tbl-modern th` en `static/index.html` (renglones 1687 y 1870).
- Se le ofreció a Yesid arreglarlo de una vez; no lo ha aprobado.

#### PENDIENTE

- Que Yesid diga si se arregla lo de los títulos de la tabla de Vencimientos.
- El modo oscuro en azul noche no lo ha visto Yesid.

#### LO QUE SIGUE

- Al fusionarse, el autodespliegue lo deja en el PC.

#### CHANGELOG

- `static/tema-navidad.css`:
  - la paleta y los modos claro y oscuro, en azul noche (con la misma luz);
  - en la cabecera, la corona, los pinitos y la franja de nieve; `.dz-luces` y
    `.dz-rama` con `display: none`;
  - el menú, con lo elegido en rojo;
  - los copos de la página;
  - los títulos y «Mi día» en `--nv-verde-noche`, y `#pa-saludo-texto` en
    Dancing Script;
  - en la entrada, la corona, los copos, `--nv-paisaje` (de noche, a todo lo
    ancho) y `--nv-paisaje-dia` (para el pie del celular), y
    `.login-hero-claim::before` con «¡Feliz Navidad!»;
  - en el celular, solo la corona en la franja de arriba.
- `static/index.html`: Dancing Script en el enlace de Google Fonts.
- `tests/test_frontend/test_el_tema_de_navidad_se_nota.py`: ocho pruebas
  ajustadas al diseño nuevo, cuidando lo mismo.
- `docs/DECISIONES_DEL_AUDITOR.md`: MP-12, la «noche azul» del 06-11.
